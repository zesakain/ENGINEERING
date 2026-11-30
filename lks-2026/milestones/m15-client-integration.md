# Milestone 15 — Client Integration (`client.nusantara.id`)

> **Target Host:** `client.nusantara.id`  
> **Primary OS:** Debian 12 (Bookworm)  
> **Interfaces:** WAN `200.200.200.100/24` (`eth0` / `ens3` on `vmbr2=WAN`), MGMT `172.20.0.16/24` (`eth1` / `ens4` on `vmbr1=MGMT`)  
> **Primary User:** `boaz` (Boaz Salossa)  

---

## A. Learning Objective

By completing this milestone, you will integrate an external road-warrior Linux workstation (`client.nusantara.id`) into the Nusantara enterprise infrastructure from the untrusted WAN segment (`200.200.200.0/24` on `vmbr2=WAN`). Specifically, you will:

1. Provision a local administrative user (`boaz`) with passwordless `sudo` privileges validated via `visudo`.
2. Establish cryptographic trust by installing the Nusantara Internal Root CA (`ca.pem`) into the Debian 12 system trust store (`ca-certificates`) and verifying TLS chains without bypassing validation.
3. Configure an OpenVPN TUN client (`/etc/openvpn/client/client.ovpn`) with file-based credential authentication (`/etc/openvpn/auth/user.txt`) and strict filesystem permissions.
4. Implement dynamic post-VPN DNS resolution so that internal zones (`nusantara.id` split-horizon and `int.nusantara.id`) resolve via `int-mail.nusantara.id` (`10.0.1.10`) only while the tunnel is active, and revert cleanly on disconnect.
5. Verify end-to-end reachability, TLS validation, and application functionality across DMZ (`www.nusantara.id`, `vmbr4=DMZ`) and INT (`www.int.nusantara.id`, `int-mail.nusantara.id`, Roundcube webmail, `vmbr3=INT`).

---

## B. Prerequisites

Before starting Milestone 15, the following upstream milestones must be operational and verified:

| Milestone | Required Component | Host / IP | Bridge / Plane | Verification Dependency |
| :--- | :--- | :--- | :--- | :--- |
| **M01–M02** | Base OS, Static Networking, `nftables` WAN/DMZ/INT zones | `fw.nusantara.id` (`200.200.200.254`) | `vmbr1=MGMT`, `vmbr2=WAN`, `vmbr3=INT`, `vmbr4=DMZ` | WAN-to-DMZ DNAT and VPN-to-INT forwarding |
| **M03** | Authoritative DNS (`nusantara.id`, `int.nusantara.id`, PTR) | `int-mail.nusantara.id` (`10.0.1.10`) | `vmbr4=DMZ` | Internal A/AAAA/MX/PTR records |
| **M04** | Internal PKI / Root CA (`ca.pem`) | `int-mail.nusantara.id` (`172.20.0.11`) | `vmbr1=MGMT` | Signed server certs for HAProxy, OpenVPN, Mail |
| **M05–M06** | OpenLDAP directory (`dc=nusantara,dc=id`) | `int-mail.nusantara.id` (`10.0.1.10`) | `vmbr3=INT` | `uid=boaz` credentials for VPN and Mail |
| **M07–M08** | HAProxy TLS termination & Nginx backends | `web-lb.nusantara.id` (`10.0.2.10`) | `vmbr4=DMZ` | `www.nusantara.id`, `www.int.nusantara.id` |
| **M09–M10** | OpenVPN Server (`tun0` `10.0.10.1/24`, UDP 1194) | `fw.nusantara.id` (`200.200.200.254`) | `vmbr2=WAN` -> `tun0` | Pushed routes (`10.0.1.0/24`, `10.0.2.0/24`) & DNS |
| **M11–M12** | Postfix, Dovecot, Roundcube | `int-mail.nusantara.id` (`10.0.1.10`) | `vmbr3=INT` | `int-mail.nusantara.id` HTTPS webmail |

---

## C. Problem Statement & Real-World Context

An enterprise infrastructure is incomplete until an external client on an untrusted network can securely authenticate, establish an encrypted tunnel, resolve private internal names, trust internal TLS certificates without browser warnings, and consume internal applications.

In production environments, road-warrior endpoints face four distinct engineering challenges:

1. **Privilege Separation:** Operating as `root` for daily tasks violates least privilege and eliminates auditability. A dedicated user account (`boaz`) must be provisioned with syntax-checked `sudo` elevation.
2. **Private PKI Trust:** Public browsers and CLI tools (`curl`, `openssl`, `git`) reject certificates signed by an internal CA (`SEC_ERROR_UNKNOWN_ISSUER` / `unable to get local issuer certificate`). The internal CA must be explicitly anchored in the OS trust bundle (`/etc/ssl/certs/ca-certificates.crt`) rather than bypassed with insecure flags like `curl -k`.
3. **Split-Tunnel Routing & Authentication:** The client sits on `200.200.200.100/24` (`vmbr2=WAN`) and must reach `10.0.1.0/24` (`vmbr3=INT`) and `10.0.2.0/24` (`vmbr4=DMZ`) through an encrypted Layer 3 `tun0` interface (`10.0.10.0/24`) authenticated against OpenLDAP.
4. **Split-Horizon DNS Leak Prevention:** Before VPN connection, `client.nusantara.id` cannot reach `10.0.1.10`. Once connected, if `/etc/resolv.conf` still points to a public/WAN resolver, queries for `www.int.nusantara.id` or `int-mail.nusantara.id` will fail with `NXDOMAIN`. OpenVPN must dynamically update the local resolver using `dhcp-option DNS` pushed by the server and restore the original resolver on disconnect.

---

## D. Core Concepts & Theory

### 1. Linux Trust Store Architecture (Debian 12 vs. RHEL-Family)
TLS clients validate a server's certificate chain back to a locally trusted root certificate (RFC 5280). On Debian 12 (Bookworm):
- **System Trust Anchor Directory:** `/usr/local/share/ca-certificates/` stores administrator-added PEM certificates with a **mandatory `.crt` extension** (even if the source file is named `ca.pem`).
- **Bundle Generation:** `update-ca-certificates` reads `/etc/ca-certificates.conf`, `/usr/share/ca-certificates/`, and `/usr/local/share/ca-certificates/*.crt`, creates subject-hash symlinks in `/etc/ssl/certs/` (`openssl x509 -hash`), and concatenates all trusted roots into `/etc/ssl/certs/ca-certificates.crt`.
- **NSS Database Exception:** GUI browsers (Firefox, Chromium) use the **Network Security Services (NSS)** SQLite database (`~/.pki/nssdb` or Firefox profile `cert9.db`) rather than `/etc/ssl/certs/ca-certificates.crt` unless `p11-kit-trust` is bridged or `certutil` is used.
- *RHEL-Family Comparison:* On RHEL/Rocky/AlmaLinux, custom roots are placed in `/etc/pki/ca-trust/source/anchors/` (accepting `.pem` or `.crt`) and compiled via `update-ca-trust extract` into `/etc/pki/tls/certs/ca-bundle.crt`.

### 2. OpenVPN `tun` Mode vs. `tap` Mode
- **`dev tun` (Layer 3 IP Tunnel):** Encapsulates IP packets inside UDP (default port `1194`) or TCP payloads. No Ethernet broadcast/ARP overhead; scales cleanly for routed enterprise subnets (`10.0.1.0/24`, `10.0.2.0/24`).
- **`dev tap` (Layer 2 Ethernet Tunnel):** Emulates a virtual Ethernet switch, carrying ARP/broadcast frames. Unnecessary and bandwidth-wasteful for routed L3 access.
- **Control Channel vs. Data Channel:** OpenVPN separates TLS control-plane negotiation (certificates, `auth-user-pass`, pushed options) from symmetric data-plane encryption (`AES-256-GCM` / `CHACHA20-POLY1305` via `data-ciphers`).

### 3. Dynamic DNS Hook Mechanism
OpenVPN itself does not rewrite `/etc/resolv.conf`. Instead, when the server pushes `push "dhcp-option DNS 10.0.1.10"` and `push "dhcp-option DOMAIN nusantara.id"`, the client invokes external hook scripts (`up` and `down`) enabled by `script-security 2`:
- With `openresolv` / `resolvconf`: `/etc/openvpn/update-resolv-conf` parses `foreign_option_*` environment variables and prepends `nameserver 10.0.1.10` to `/etc/resolv.conf`.
- With `systemd-resolved`: `/etc/openvpn/update-systemd-resolved` (from `openvpn-systemd-resolved`) configures per-link split DNS on `tun0` via D-Bus (`resolvectl`).

### 4. Privilege Escalation & Fail-Closed `sudoers`
`sudo` evaluates `/etc/sudoers` and `/etc/sudoers.d/*` on every invocation. Because a syntax error in any sudoers file locks out all `sudo` escalation on the host, `visudo` acquires a file lock, writes to a temporary buffer, parses the grammar, and refuses to install malformed rules.

---

## E. Architecture & Data Flow

```mermaid
flowchart LR
    subgraph WAN["vmbr2=WAN (200.200.200.0/24)"]
        C["client.nusantara.id<br/>eth0: 200.200.200.100<br/>tun0: 10.0.10.x<br/>User: boaz"]
    end

    subgraph GW["Gateway (fw.nusantara.id)"]
        OVPN["OpenVPN Server<br/>UDP 1194 | tun0: 10.0.10.1"]
        NFT["nftables<br/>DNAT / Forward / Masquerade"]
    end

    subgraph DMZ["vmbr4=DMZ (10.0.2.0/24)"]
        PROXY["web-lb.nusantara.id<br/>HAProxy 443<br/>10.0.2.10"]
        WEB1["web-01.nusantara.id<br/>Nginx 8080<br/>10.0.2.11"]
        WEB2["web-02.nusantara.id<br/>Nginx 8080<br/>10.0.2.12"]
    end

    subgraph INT["vmbr3=INT (10.0.1.0/24)"]
        INTMAIL["int-mail.nusantara.id<br/>10.0.1.10<br/>DNS / LDAP / CA / Mail"]
    end

    C -- "1. UDP 1194 (TLS + LDAP Auth)" --> OVPN
    OVPN -- "2. Verify user" --> INTMAIL
    OVPN -- "3. Push routes + DNS 10.0.1.10" --> C
    C -- "4. DNS Query (tun0)" --> INTMAIL
    C -- "5. HTTPS 443 (via WAN DNAT or tun0)" --> PROXY
    PROXY --> WEB1
    PROXY --> WEB2
    PROXY --> INTMAIL
```

**Packet Path Summary:**
1. **Pre-VPN:** `client.nusantara.id` (`200.200.200.100`, `vmbr2=WAN`) can reach `www.nusantara.id` only if WAN DNAT (`200.200.200.254:443 -> 10.0.2.10:443`) is active and public/hosts DNS resolves `www.nusantara.id` to `200.200.200.254`. `10.0.1.0/24` (`vmbr3=INT`) is completely unreachable.
2. **VPN Establishment:** `openvpn` opens UDP `1194` to `200.200.200.254`, verifies the server certificate against `nusantara-ca.crt`, sends `boaz` / `Skill39!` from `/etc/openvpn/auth/user.txt`, and receives `tun0` (`10.0.10.x/24`), routes for `10.0.2.0/24` (`vmbr4=DMZ`) and `10.0.1.0/24` (`vmbr3=INT`), and `DNS 10.0.1.10`.
3. **Post-VPN:** `up` hook updates DNS; `curl https://www.int.nusantara.id` resolves to `10.0.2.10`, traverses `tun0 -> fw.nusantara.id -> web-lb.nusantara.id -> web-lb.nusantara.id`, and validates the server certificate against `/etc/ssl/certs/ca-certificates.crt`.

---

## F. Step-by-Step Implementation

### Step 1: Create Local User `boaz` with Passwordless `sudo`
Execute as `root` (or via existing admin account) on `client.nusantara.id`:

```bash
# 1. Create user boaz with home directory and bash shell
sudo useradd -m -s /bin/bash -c "Boaz Salossa" boaz

# 2. Set lab-only password (Skill39!)
echo "boaz:Skill39!" | sudo chpasswd

# 3. Add boaz to sudo group
sudo usermod -aG sudo boaz

# 4. Configure passwordless sudo in drop-in file
echo "boaz ALL=(ALL) NOPASSWD: ALL" | sudo tee /etc/sudoers.d/boaz
sudo chmod 0440 /etc/sudoers.d/boaz

# 5. Validate sudoers syntax (CRITICAL: prevents locking out sudo)
sudo visudo -c -f /etc/sudoers.d/boaz
```

Switch to `boaz` for all subsequent steps:
```bash
su - boaz
sudo -n id   # Must print uid=0(root) without prompting for a password
```

### Step 2: Install Required Client Packages
```bash
sudo apt-get update
sudo apt-get install -y openvpn openresolv ca-certificates curl dnsutils openssl iputils-ping
```

> **Note:** On Debian 12 Bookworm, if `systemd-resolved` is active (`systemctl is-active systemd-resolved`), install `openvpn-systemd-resolved` instead of `openresolv`, and reference `/etc/openvpn/update-systemd-resolved` in `client.ovpn`. If standard `/etc/resolv.conf` + `resolvconf` is used, `openresolv` provides `/etc/openvpn/update-resolv-conf`.

### Step 3: Install `ca.pem` into the Debian 12 OS Trust Store
Copy `ca.pem` from `int-mail.nusantara.id` (via `vmbr1=MGMT` `172.20.0.11`) to `/usr/local/share/ca-certificates/` with a `.crt` extension:

```bash
# Fetch ca.pem over MGMT plane (example using scp)
scp boaz@172.20.0.11:/opt/grading/ca/ca.pem /tmp/ca.pem

# Verify it is a valid X.509 CA certificate before trusting
openssl x509 -in /tmp/ca.pem -noout -subject -issuer -dates -ext basicConstraints

# Install with .crt extension (mandatory for update-ca-certificates)
sudo install -m 0644 -o root -g root /tmp/ca.pem /usr/local/share/ca-certificates/nusantara-ca.crt
sudo update-ca-certificates
```

Expected output includes: `1 added, 0 removed; done.`

*(Optional for GUI Firefox testing)*:
```bash
sudo apt-get install -y libnss3-tools
certutil -A -n "Nusantara Internal CA" -t "C,," -i /usr/local/share/ca-certificates/nusantara-ca.crt -d sql:$HOME/.pki/nssdb
```

### Step 4: Configure OpenVPN Client and Credentials
Create the directory structure with least-privilege permissions:

```bash
sudo mkdir -p /etc/openvpn/client /etc/openvpn/auth
sudo chmod 0750 /etc/openvpn/auth
```

Create `/etc/openvpn/auth/user.txt` containing the username on line 1 and password on line 2:
```bash
sudo tee /etc/openvpn/auth/user.txt > /dev/null <<'EOF'
boaz
Skill39!
EOF
sudo chmod 0600 /etc/openvpn/auth/user.txt
sudo chown root:root /etc/openvpn/auth/user.txt
```

Create `/etc/openvpn/client/client.ovpn`:
```ini
client
dev tun
proto udp
remote 200.200.200.254 1194
resolv-retry infinite
nobind
persist-key
persist-tun

# TLS & PKI verification
ca /usr/local/share/ca-certificates/nusantara-ca.crt
remote-cert-tls server
tls-version-min 1.2
data-ciphers AES-256-GCM:AES-128-GCM:CHACHA20-POLY1305

# Credential authentication (verified against OpenLDAP on server)
auth-user-pass /etc/openvpn/auth/user.txt
auth-nocache

# Dynamic DNS resolution on VPN connect/disconnect
script-security 2
up /etc/openvpn/update-resolv-conf
down /etc/openvpn/update-resolv-conf

verb 3
```

> **Note:** If your OpenVPN server also enforces `tls-crypt` or `tls-auth`, place the pre-shared key at `/etc/openvpn/client/ta.key` (`0600`) and add `tls-crypt /etc/openvpn/client/ta.key`.

### Step 5: Start OpenVPN and Verify Tunnel & DNS
Run OpenVPN interactively first to observe the full TLS and `PUSH_REPLY` handshake:
```bash
sudo openvpn --config /etc/openvpn/client/client.ovpn
```

Look for `Initialization Sequence Completed` in the output. Once verified, run it in a separate terminal/tmux session or enable it as a systemd service (Debian's `openvpn-client@.service` expects `.conf`, so symlink `client.conf -> client.ovpn`):
```bash
sudo ln -sf /etc/openvpn/client/client.ovpn /etc/openvpn/client/client.conf
sudo systemctl enable --now openvpn-client@client.service
```

---

## G. Command Anatomy

### 1. `sudo` / `visudo`

#### A. Problem & Motivation
Executing routine administration directly as `root` removes per-user accountability and increases the blast radius of typos. Conversely, editing `/etc/sudoers` or `/etc/sudoers.d/*` with a raw text editor risks introducing a syntax error that causes `sudo` to fail closed across the entire host, locking out all non-root administrators. `sudo` provides auditable privilege elevation, and `visudo` provides atomic syntax-checked validation.

#### B. Command Identity
- **Binaries:** `/usr/bin/sudo` (setuid-root), `/usr/sbin/visudo`
- **Packages:** `sudo` (Debian `main`; RHEL `sudo`)
- **Upstream:** Todd C. Miller (`sudo.ws`)

#### C. Syntax Grammar
```text
sudo [-n] [-u <user>] <command> [args...]
visudo [-c] [-f <sudoers_file>] [-q]
```

#### D. Token-by-Token Explanation
```bash
sudo visudo -c -f /etc/sudoers.d/boaz
sudo -n id
```

| Token | Role | Explanation |
| :--- | :--- | :--- |
| `sudo` | Setuid wrapper | Elevates EUID to `0` (`root`) after validating `/etc/sudoers` policy |
| `visudo` | Policy validator/editor | Parses sudoers grammar using the exact `sudo` parser before committing |
| `-c` | Check-only mode | Validates syntax and permissions without opening an interactive editor |
| `-f /etc/sudoers.d/boaz` | Target file | Restricts validation to the drop-in file instead of `/etc/sudoers` |
| `-n` | Non-interactive flag | Fails immediately (`exit 1`) if a password would be required; ideal for scripts |
| `id` | Probe command | Prints `uid=0(root) gid=0(root)` to prove elevation succeeded |

#### E. Engineering Decision Analysis
- **Drop-in `/etc/sudoers.d/boaz` vs. editing `/etc/sudoers`:** Editing `/etc/sudoers` directly creates merge conflicts during `apt` upgrades of the `sudo` package. Drop-in files in `/etc/sudoers.d/` are upgrade-safe and cleanly managed by Ansible (`ansible.builtin.copy` with `validate: 'visudo -cf %s'`).
- **`NOPASSWD: ALL` trade-off:** Used here for unattended lab verification and Ansible parity; in production, scope to specific binaries (e.g., `/usr/sbin/openvpn`, `/usr/sbin/update-ca-certificates`) and enable `Defaults logfile="/var/log/sudo.log"`.

#### F. I/O Semantics
- **Input:** `/etc/sudoers`, `/etc/sudoers.d/*`, PAM stack (`/etc/pam.d/sudo`), TTY/stdin for password if `NOPASSWD` is absent.
- **Output:** `visudo -c -f ...` writes `<path>: parsed OK` to `stdout` on success or `syntax error` with line number to `stderr`.
- **Side Effects:** Logs every `sudo` invocation to `journald` / `/var/log/auth.log` (Debian) or `/var/log/secure` (RHEL).
- **Exit Status:** `0` on valid syntax / successful command; `1` on syntax error, bad permissions (not `0440`), or `sudo -n` password prompt failure.

#### G. Reproducible Execution & Observation
```bash
$ sudo visudo -c -f /etc/sudoers.d/boaz
/etc/sudoers.d/boaz: parsed OK

$ sudo -n id
uid=0(root) gid=0(root) groups=0(root)
```

#### H. Variations & Counterexamples
- **Valid:** `sudo visudo -c` (validates `/etc/sudoers` and all `#includedir` files).
- **Counterexample (Broken Permissions):** `sudo chmod 0644 /etc/sudoers.d/boaz` -> `sudo` refuses to read the file (`is world/group writable` / `bad permissions, should be mode 0440`).
- **Counterexample (Filename Trap):** Naming the drop-in `/etc/sudoers.d/boaz.conf` or `boaz~`—`sudo` **silently ignores** any file in `/etc/sudoers.d/` containing a dot (`.`) or ending in `~`.

#### I. Verification & Troubleshooting
- If `sudo` prints `sudo: /etc/sudoers.d/boaz is mode 0640, should be 0440`: run `pkexec chmod 0440 /etc/sudoers.d/boaz` or fix via `root` console.
- Always test `sudo -n id` in a new `su - boaz` session before closing your `root` shell.

#### J. Discovery & Transfer
- `man 8 sudo`, `man 8 visudo`, `man 5 sudoers`
- **Distro Transfer:** Identical binary and flags on RHEL/Rocky/AlmaLinux (except default admin group is `wheel` instead of `sudo`).

---

### 2. `update-ca-certificates`

#### A. Problem & Motivation
Installing a private Root CA (`ca.pem`) into `/tmp` or `~/.ssh` does nothing for system-wide TLS clients (`curl`, `apt`, `openssl`, `python3-requests`). Those libraries read `/etc/ssl/certs/ca-certificates.crt` and subject-hash symlinks in `/etc/ssl/certs/`. Manually concatenating PEM files is error-prone and overwritten on package upgrades. `update-ca-certificates` atomically rebuilds the OS trust bundle and OpenSSL hash directory.

#### B. Command Identity
- **Binary:** `/usr/sbin/update-ca-certificates` (POSIX shell script)
- **Package:** `ca-certificates` (Debian `main`)
- **Upstream:** Debian `ca-certificates` maintainers

#### C. Syntax Grammar
```text
update-ca-certificates [--verbose] [--fresh]
```

#### D. Token-by-Token Explanation
```bash
sudo update-ca-certificates --verbose
```

| Token | Role | Explanation |
| :--- | :--- | :--- |
| `sudo` | Privilege wrapper | Required to write `/etc/ssl/certs/` and `/etc/ca-certificates.conf` state |
| `update-ca-certificates` | Trust compiler | Scans `/usr/share/ca-certificates` and `/usr/local/share/ca-certificates/*.crt` |
| `--verbose` | Diagnostic flag | Prints each symlink (`c_rehash` / `openssl rehash`) created in `/etc/ssl/certs/` |

#### E. Engineering Decision Analysis
- **`/usr/local/share/ca-certificates/*.crt` vs. `/usr/share/ca-certificates/`:** `/usr/share/ca-certificates/` is owned by the `ca-certificates` Debian package (Mozilla NSS bundle) and requires editing `/etc/ca-certificates.conf`. `/usr/local/share/ca-certificates/` is reserved for local administrator anchors and is automatically included without editing `/etc/ca-certificates.conf`.
- **`--fresh` vs. incremental:** Incremental mode preserves existing symlinks; `--fresh` wipes `/etc/ssl/certs/` and regenerates every symlink and `ca-certificates.crt` from scratch—essential when removing a compromised or renamed CA.

#### F. I/O Semantics
- **Input:** `/etc/ca-certificates.conf`, `/usr/share/ca-certificates/`, `/usr/local/share/ca-certificates/*.crt` (must be PEM-encoded X.509 with `BEGIN CERTIFICATE`).
- **Output:** Summary line `N added, M removed; done.` to `stdout`.
- **Side Effects:** Writes `/etc/ssl/certs/ca-certificates.crt`, creates `/etc/ssl/certs/<name>.pem` and `/etc/ssl/certs/<8-hex-hash>.0` symlinks.
- **Exit Status:** `0` on success; non-zero on write/permission failure.

#### G. Reproducible Execution & Observation
```bash
$ sudo update-ca-certificates
Updating certificates in /etc/ssl/certs...
1 added, 0 removed; done.
Running hooks in /etc/ca-certificates/update.d...
done.
```

#### H. Variations & Counterexamples
- **Valid:** `sudo update-ca-certificates --fresh` (clean rebuild after deleting a stale `.crt`).
- **Counterexample (`.pem` Extension Trap):** Placing `/usr/local/share/ca-certificates/ca.pem` and running `update-ca-certificates` outputs `0 added, 0 removed; done.` because the script's `find` filter strictly matches `*.crt`.
- **Counterexample (DER Encoding):** Placing a binary DER `.crt` file causes `openssl` rehash failures or corrupts `ca-certificates.crt`. Convert DER to PEM first with `openssl x509 -inform DER -in ca.der -out nusantara-ca.crt`.

#### I. Verification & Troubleshooting
- Verify symlink and hash: `ls -l /etc/ssl/certs/ | grep nusantara`
- Verify certificate in bundle: `openssl verify /etc/ssl/certs/nusantara-ca.pem` (must print `OK`).
- Verify subject hash: `openssl x509 -in /usr/local/share/ca-certificates/nusantara-ca.crt -noout -hash`.

#### J. Discovery & Transfer
- `man 8 update-ca-certificates`, `/usr/share/doc/ca-certificates/README.Debian`
- **Distro Transfer:** Debian/Ubuntu only. On RHEL/Rocky/AlmaLinux, place `.pem` or `.crt` in `/etc/pki/ca-trust/source/anchors/` and run `sudo update-ca-trust extract` (targets `/etc/pki/tls/certs/ca-bundle.crt`).

---

### 3. `openvpn`

#### A. Problem & Motivation
From `vmbr2=WAN` (`200.200.200.100/24`), `client.nusantara.id` cannot route to private RFC 1918 subnets (`10.0.2.0/24` DMZ, `10.0.1.0/24` INT). `openvpn` establishes an authenticated, encrypted Layer 3 tunnel (`tun0`) over UDP `1194`, receives dynamic IP/route/DNS configuration from `fw.nusantara.id`, and invokes DNS hook scripts.

#### B. Command Identity
- **Binary:** `/usr/sbin/openvpn`
- **Package:** `openvpn` (Debian `main`)
- **Upstream:** OpenVPN Inc. (OpenVPN 2.6 on Debian 12)

#### C. Syntax Grammar
```text
openvpn --config <file> [--daemon [<progname>]] [--verb <0-11>] [--auth-user-pass [<file>]]
```

#### D. Token-by-Token Explanation
```bash
sudo openvpn --config /etc/openvpn/client/client.ovpn
```

| Token | Role | Explanation |
| :--- | :--- | :--- |
| `sudo` | Privilege wrapper | Required for `CAP_NET_ADMIN` to create `tun0`, add kernel routes, and run `up`/`down` hooks |
| `openvpn` | VPN daemon/CLI | Executes TLS control-plane handshake and kernel TUN data-plane forwarding |
| `--config` | Config selector | Specifies the profile file containing client, TLS, auth, and hook directives |
| `/etc/openvpn/client/client.ovpn` | Profile path | Client configuration file; parsed once at process startup |

#### E. Engineering Decision Analysis
- **Interactive CLI (`openvpn --config ...`) vs. `systemd` (`openvpn-client@client`):** Interactive execution streams the full TLS handshake, `PUSH_REPLY` options, and `up` script output directly to `stdout`, making initial bring-up and debugging immediate. Once verified, `systemd` (`openvpn-client@client.service`) provides automatic restart on failure and boot persistence.
- **UDP `1194` vs. TCP `1194`:** UDP avoids TCP-over-TCP meltdown (head-of-line blocking and exponential retransmission timers stacking).

#### F. I/O Semantics
- **Input:** `.ovpn` config file, PEM CA cert, `/etc/openvpn/auth/user.txt`, kernel `/dev/net/tun` character device.
- **Output:** Timestamped control/data-channel logs to `stdout`/`stderr` (or `journald` under `systemd`).
- **Side Effects:** Creates kernel `tun0` interface, injects routes via Netlink, executes `up` (`/etc/openvpn/update-resolv-conf`) and `down` scripts modifying `/etc/resolv.conf`.
- **Exit Status:** `0` on clean `SIGTERM`/`SIGINT` shutdown; `1` on config syntax error, missing file, or fatal TLS/auth failure.

#### G. Reproducible Execution & Observation
```bash
$ sudo openvpn --config /etc/openvpn/client/client.ovpn
...
2026-11-29 10:05:12 Peer Connection Initiated with [AF_INET]200.200.200.254:1194
2026-11-29 10:05:13 SENT CONTROL [fw.nusantara.id]: 'PUSH_REQUEST' (status=1)
2026-11-29 10:05:13 PUSH: Received control message: 'PUSH_REPLY,route 10.0.1.0 255.255.255.0,route 10.0.2.0 255.255.255.0,dhcp-option DNS 10.0.1.10,tun-ipv6,route-gateway 10.0.10.1,topology subnet,ifconfig 10.0.10.2 255.255.255.0'
2026-11-29 10:05:13 TUN/TAP device tun0 opened
2026-11-29 10:05:13 /etc/openvpn/update-resolv-conf tun0 1500 0 10.0.10.2 255.255.255.0 init
2026-11-29 10:05:13 Initialization Sequence Completed
```

#### H. Variations & Counterexamples
- **Valid:** `sudo systemctl enable --now openvpn-client@client.service` (requires `client.conf` in `/etc/openvpn/client/`).
- **Counterexample (Missing `script-security 2`):** `openvpn` logs `WARNING: External program may not be called unless '--script-security 2' or higher is enabled` and skips `update-resolv-conf`, leaving DNS broken.
- **Counterexample (Running without `sudo`):** Fails with `ERROR: Cannot ioctl TUNSETIFF tun: Operation not permitted (errno=1)`.

#### I. Verification & Troubleshooting
- `ip -4 addr show tun0` (must show `10.0.10.x/24`).
- `ip route show dev tun0` (must show `10.0.2.0/24` and `10.0.1.0/24`).
- `AUTH_FAILED` -> check `/etc/openvpn/auth/user.txt` for trailing spaces/CRLF or test `ldapwhoami` on `fw.nusantara.id`.
- `TLS Error: TLS key negotiation failed to occur within 60 seconds` -> UDP `1194` blocked on `vmbr2=WAN` or `fw.nusantara.id` `nftables` `input` chain.

#### J. Discovery & Transfer
- `man 8 openvpn`, `openvpn --help`, `/usr/share/doc/openvpn/`
- **Distro Transfer:** Both Debian 12 and RHEL-family use `openvpn-client@<name>.service` reading `/etc/openvpn/client/<name>.conf` (note `.conf`, not `.ovpn`).

---

### 4. `curl`

#### A. Problem & Motivation
Opening a GUI browser obscures the exact HTTP status code, redirect `Location`, DNS IP chosen, and TLS certificate validation step. `curl` provides deterministic, scriptable, layer-by-layer HTTP/TLS verification from the CLI—allowing engineers to prove end-to-end trust without `-k` (`--insecure`).

#### B. Command Identity
- **Binary:** `/usr/bin/curl`
- **Package:** `curl` (linked against `libcurl4` + OpenSSL 3 on Debian 12)
- **Upstream:** Daniel Stenberg (`curl.se`)

#### C. Syntax Grammar
```text
curl [options] <URL>
```

#### D. Token-by-Token Explanation
```bash
curl -fsS -I --resolve www.int.nusantara.id:443:10.0.2.10 https://www.int.nusantara.id
```

| Token | Role | Explanation |
| :--- | :--- | :--- |
| `curl` | HTTP/TLS client | Performs DNS, TCP, TLS, and HTTP/1.1 or HTTP/2 exchange |
| `-f` (`--fail`) | HTTP error gate | Causes `curl` to exit `22` on HTTP `4xx`/`5xx` instead of exiting `0` |
| `-s` (`--silent`) | Quiet progress | Suppresses the progress meter so output is clean for scripts/pipes |
| `-S` (`--show-error`) | Error visibility | Re-enables error messages on `stderr` even when `-s` is active |
| `-I` (`--head`) | HTTP `HEAD` | Requests headers only without downloading the response body |
| `--resolve host:port:ip` | DNS override | Forces `host:port` to connect to `ip` while preserving SNI and HTTP `Host` header |
| `https://www.int.nusantara.id` | Target URL | Specifies TLS scheme (`443`) and SNI/Host `www.int.nusantara.id` |

#### E. Engineering Decision Analysis
- **Never use `-k` (`--insecure`):** Passing `-k` disables both CA chain verification and SAN hostname verification, masking broken PKI or rogue proxies. Always fix the trust store (`update-ca-certificates`) or test explicitly with `--cacert /tmp/ca.pem`.
- **`--resolve` vs. `/etc/hosts`:** Editing `/etc/hosts` mutates global OS state and can be forgotten; `--resolve` isolates DNS from TLS/HTTP for a single command without side effects.

#### F. I/O Semantics
- **Input:** URL, `/etc/ssl/certs/ca-certificates.crt` (default CA bundle), `/etc/resolv.conf` (unless `--resolve` is used).
- **Output:** Response headers/body to `stdout`; verbose TLS/HTTP trace (`-v`) and errors (`-S`) to `stderr`.
- **Side Effects:** None for `GET`/`HEAD`.
- **Exit Status:** `0` success; `6` could not resolve host; `7` failed to connect; `22` HTTP >= 400 (with `-f`); `60` SSL certificate problem (untrusted CA or SAN mismatch).

#### G. Reproducible Execution & Observation
```bash
$ curl -fsS -I https://www.int.nusantara.id
HTTP/2 200
server: nginx
content-type: text/html
```

#### H. Variations & Counterexamples
- **Valid (Trace TLS Handshake):** `curl -vI https://int-mail.nusantara.id 2>&1 | grep -E 'SSL|subject|issuer|HTTP/'`
- **Counterexample (Missing `-f`):** `curl -sI https://www.int.nusantara.id` exits `0` even if HAProxy returns `HTTP/1.1 503 Service Unavailable`, causing naive scripts to report false `PASS`.
- **Counterexample (Using IP in URL):** `curl https://10.0.2.10` fails with `curl: (60) SSL: no alternative certificate subject name matches target host name '10.0.2.10'` and breaks HAProxy SNI/Host ACLs. Use `--resolve` instead.

#### I. Verification & Troubleshooting
- Exit `6`: DNS broken (`cat /etc/resolv.conf`, `dig @10.0.1.10 ...`).
- Exit `7`: Routing or `nftables` drop (`ip route get 10.0.2.10`, `nc -zv 10.0.2.10 443`).
- Exit `60`: Untrusted CA (`update-ca-certificates`) or SAN mismatch (`openssl s_client -connect ...`).

#### J. Discovery & Transfer
- `man 1 curl`, `curl --help all`, `curl --version`
- **Distro Transfer:** Identical CLI across Debian and RHEL (both use OpenSSL on current releases).

---

## H. Configuration Anatomy

### 1. `/etc/sudoers` & `/etc/sudoers.d/boaz`
#### Character-Level Anatomy
```text
boaz ALL=(ALL) NOPASSWD: ALL\n
^    ^  ^^   ^ ^       ^ ^  ^
|    |  ||   | |       | |  +-- Mandatory trailing LF (\x0a)
|    |  ||   | |       | +----- Cmnd_List: ALL binaries permitted
|    |  ||   | |       +------- Space (\x20) separator
|    |  ||   | +--------------- Tag_Spec: NOPASSWD: (colon is mandatory)
|    |  ||   +----------------- Runas_List: (ALL) target users (optional :group)
|    |  |+--------------------- Assignment '=' with no spaces required
|    |  +---------------------- Host_List: ALL hostnames
|    +------------------------- Space/Tab delimiter
+------------------------------ User_List: literal username (or %group)
```
- **Line Termination:** Must end with Unix LF (`\n`, `0x0A`). Missing trailing newline or Windows CRLF (`\r\n`) causes syntax errors in strict parsers.
- **Filename Characters:** `/etc/sudoers` ends with `#includedir /etc/sudoers.d` (note: `#` here is a directive, **not** a comment!). `sudo` ignores any file in `/etc/sudoers.d/` containing `.` (e.g., `boaz.conf`) or ending in `~`.

#### Semantic-Level Anatomy
- **Evaluation:** Parsed from top to bottom on **every** `sudo` invocation (no daemon reload). Last matching rule wins.
- **Permissions:** Mode **must** be `0440` (`-r--r-----`) owned by `root:root`. Writable files cause `sudo` to fail closed.
- **Validation:** `sudo visudo -c -f /etc/sudoers.d/boaz`.

---

### 2. `/etc/openvpn/client/client.ovpn`
#### Character-Level Anatomy
- **Comments:** Lines beginning with `#` or `;` are comments. Inline `#` comments after a directive argument are **not** universally stripped by OpenVPN—always place comments on their own lines.
- **Delimiters:** Whitespace (spaces/tabs) separates directive from arguments. Paths with spaces must be double-quoted (`"..."`); standard paths have no quotes.
- **Line Endings:** Unix LF (`\n`).

#### Semantic-Level Anatomy
| Directive | Data Type | Scope & Semantic Behavior |
| :--- | :--- | :--- |
| `client` | Flag macro | Expands to `tls-client` + `pull` (accepts pushed routes and `dhcp-option` from server) |
| `dev tun` | Keyword | Opens Layer 3 IP tunnel `/dev/net/tun` |
| `proto udp` | Keyword | Selects UDP transport (avoids TCP-over-TCP congestion collapse) |
| `remote 200.200.200.254 1194` | `<IP/host> <port>` | Target `fw.nusantara.id` WAN IP (`vmbr2=WAN`) and UDP port |
| `ca /usr/local/share/ca-certificates/nusantara-ca.crt` | `<filepath>` | Anchors OpenVPN server cert verification to Nusantara Root CA |
| `remote-cert-tls server` | Keyword | Enforces X.509 `Extended Key Usage = TLS Web Server Authentication`; blocks MITM using another client's cert |
| `tls-version-min 1.2` | Version string | Rejects deprecated TLS 1.0/1.1 handshakes |
| `data-ciphers AES-256-GCM:AES-128-GCM:CHACHA20-POLY1305` | Colon-delimited list | AEAD cipher negotiation list for data-channel packets |
| `auth-user-pass /etc/openvpn/auth/user.txt` | `<filepath>` | Supplies username/password to server PAM/LDAP plugin |
| `auth-nocache` | Flag | Zeros cached password in OpenVPN RAM immediately after authentication |
| `script-security 2` | Integer (`0`–`3`) | Level `2` allows execution of built-in/user `up` and `down` shell scripts |
| `up /etc/openvpn/update-resolv-conf` | `<command>` | Invoked when `tun0` comes up; reads `foreign_option_*` env vars to inject `10.0.1.10` |
| `down /etc/openvpn/update-resolv-conf` | `<command>` | Invoked on tunnel teardown to restore pre-VPN `/etc/resolv.conf` |

- **Reload Behavior:** Parsed **only at process startup** (`systemctl restart openvpn-client@client` required after edits).

---

### 3. `/etc/openvpn/auth/user.txt`
#### Character-Level Anatomy
```text
boaz\n
Skill39!\n
```
- **Line 1:** Exact LDAP `uid` (`boaz`), followed immediately by LF (`0x0A`). No leading/trailing spaces (`0x20`).
- **Line 2:** Exact password (`Skill39!`), followed by LF (`0x0A`). **Do not quote** the password—OpenVPN treats quotes as literal password characters.
- **CRLF Trap:** If created on Windows, `\r` (`0x0D`) becomes the last character of the username/password, causing `AUTH_FAILED`. Verify with `cat -A /etc/openvpn/auth/user.txt` (must show `boaz$` and `Skill39!$` without `^M` or trailing spaces).

#### Semantic-Level Anatomy
- **Permissions:** `0600` (`-rw-------`), owned by `root:root`, inside `/etc/openvpn/auth` (`0750`). OpenVPN warns or refuses world-readable auth files.

##### Directive-by-Directive Engineering Breakdown (`client.ovpn` & `/etc/sudoers.d/boaz`)

1. **`boaz ALL=(ALL) NOPASSWD: ALL` (in `/etc/sudoers.d/boaz`)**
   - **What it controls:** Administrative privilege delegation for the client user account.
   - **Grammar breakdown:**
     - `boaz`: The local Linux user account granted sudo authority.
     - `ALL`: Permitted hostnames where this rule applies (any host).
     - `(ALL)`: Target user identities that `boaz` can impersonate.
     - `NOPASSWD:`: Disables interactive sudo password verification for this rule.
     - `ALL`: The command list permitted (unrestricted access to all binary executables).
   - **Strict Parser Rule:** The file must end with a single Unix LF newline (`\n`), must not contain a period (`.`) in its filename (`boaz`, never `boaz.conf`), and must have file mode `0440` owned by `root:root`.

2. **`client` & `dev tun` & `proto udp` (in `client.ovpn`)**
   - **What it controls:** Tunnel role, interface driver, and transport protocol.
   - **The `client` macro:** Expands to `tls-client` and `pull`, signaling that this node operates as a client and will request pushed routing and DNS options from the gateway.
   - **`proto udp`:** UDP eliminates nested TCP retransmission death spirals (TCP-over-TCP meltdown) when tunneling TCP applications over the VPN.

3. **`remote 200.200.200.254 1194`**
   - **What it controls:** Target IP address and port of the Nusantara VPN gateway (`fw.nusantara.id`).
   - **Routing requirement:** The client must reach `200.200.200.254` via its physical WAN interface (`vmbr2`), NOT through the tunnel itself.

4. **`ca /usr/local/share/ca-certificates/nusantara-ca.crt` & `remote-cert-tls server`**
   - **What it controls:** Cryptographic authentication of the gateway.
   - **The MITM defense:** `remote-cert-tls server` strictly enforces RFC 3280 TLS Web Server Authentication extended key usage (`serverAuth`) on the remote certificate. If another client tries to stage a man-in-the-middle attack using their valid client certificate, the handshake is rejected immediately!

5. **`auth-user-pass /etc/openvpn/auth/user.txt` & `auth-nocache`**
   - **What it controls:** Automated credentials for PAM/LDAP directory authentication.
   - **Security mechanism:** OpenVPN reads the username and password on startup. `auth-nocache` immediately wipes the cleartext password from memory after authentication completes.

6. **`script-security 2` & `up /etc/openvpn/update-resolv-conf`**
   - **What it controls:** Automatic internal DNS nameserver injection.
   - **Operational mechanics:** When the tunnel comes UP, OpenVPN runs the script to parse pushed `dhcp-option DNS 10.0.1.10` and `dhcp-option DOMAIN nusantara.id`, prepending them to `/etc/resolv.conf`. When the tunnel goes DOWN, the script restores the original nameservers.

---

#### Meaningful Variations & Troubleshooting

- **Testing Interactive Authentication:** If `user.txt` fails, run OpenVPN with `auth-user-pass` alone to prompt interactively on stdin.
- **Validating Sudoers Syntax:** Always test with `visudo -c -f /etc/sudoers.d/boaz`.

| Misconfiguration Pattern | Failure Type | Observable Error / Diagnostic Symptom | Root Cause & Exact Fix |
| :--- | :--- | :--- | :--- |
| Sudoers file with dot (`boaz.conf`) | Rule Ignored | `boaz is not in the sudoers file. This incident will be reported.` | Sudo ignores filenames containing dots in `/etc/sudoers.d/`. Fix: Rename to `/etc/sudoers.d/boaz`. |
| Sudoers file permissions writable (`0644`) | Sudo Lockout | `sudo: /etc/sudoers.d/boaz is world writable; no valid sudoers sources found` | Insecure permissions cause sudo to fail closed. Fix: `chmod 0440 /etc/sudoers.d/boaz`. |
| Windows CRLF in `user.txt` | Auth Failure | `AUTH_FAILED` in client logs despite typing correct password. | Hidden `\r` (carriage return) parsed as part of username/password. Fix: `dos2unix /etc/openvpn/auth/user.txt`. |
| Gateway cert lacks `serverAuth` | TLS Verification Drop | `Certificate does not have key usage extension required for serverAuth` | Leaf certificate generated without server profile. Fix: Re-issue gateway cert with `extendedKeyUsage = serverAuth`. |

---

## I. Verification Matrix

Run all checks as `boaz` on `client.nusantara.id` while OpenVPN is connected:

| Check | Command | Expected Output / Pass Criterion |
| :--- | :--- | :--- |
| **User & Sudo** | `id boaz && sudo -n whoami` | `uid=... (boaz) ... sudo` and `root` without password prompt |
| **CA Trust** | `ls -l /etc/ssl/certs/ \| grep nusantara` | Symlink `nusantara-ca.pem -> /usr/local/share/ca-certificates/nusantara-ca.crt` |
| **VPN Interface** | `ip -4 addr show tun0` | `inet 10.0.10.x/24` (or `/32` peer) state `UP` / `UNKNOWN` |
| **VPN Routes** | `ip route \| grep -E '10\.0\.(1\|2)\.0/24'` | Both `10.0.2.0/24` and `10.0.1.0/24` routed `dev tun0` |
| **Post-VPN DNS** | `cat /etc/resolv.conf` (or `resolvectl status tun0`) | `nameserver 10.0.1.10` active |
| **DNS Resolution** | `dig +short www.int.nusantara.id int-mail.nusantara.id` | Resolves to DMZ/INT IP(s) via `10.0.1.10` |
| **INT/DMZ Ping** | `ping -c 2 10.0.1.10 && ping -c 2 10.0.1.10` | `0% packet loss` to both DMZ (`vmbr4=DMZ`) and INT (`vmbr3=INT`) |
| **HTTPS DMZ** | `curl -fsS -I https://www.nusantara.id \| head -n 5` | `HTTP/2 200` (or `HTTP/1.1 200 OK`), zero `-k` flag |
| **HTTPS INT** | `curl -fsS -I https://www.int.nusantara.id \| head -n 5` | `HTTP/2 200`, valid TLS chain |
| **Roundcube HTTPS** | `curl -fsSL https://int-mail.nusantara.id \| grep -i roundcube` | Roundcube login HTML returned over valid TLS |
| **Roundcube Auth** | Browser / `curl` POST login as `boaz@nusantara.id` | Successful IMAP session, Inbox rendered |

---

## J. Common Failure Modes

1. **`ca.pem` copied without `.crt` extension:** `update-ca-certificates` silently ignores `.pem` files in `/usr/local/share/ca-certificates/`, resulting in `curl: (60)`.
2. **OpenVPN connects, but `www.int.nusantara.id` returns `NXDOMAIN`:** `script-security 2` or `up /etc/openvpn/update-resolv-conf` is missing, or `openresolv` is not installed.
3. **`AUTH_FAILED` from OpenVPN:** `/etc/openvpn/auth/user.txt` has trailing whitespace, Windows CRLF (`\r\n`), or `boaz` does not exist / has a different password in OpenLDAP.
4. **Tunnel up, `10.0.1.10` unreachable:** `fw.nusantara.id` lacks `ip_forward=1`, `nftables` `forward` chain drops `tun0 -> vmbr3=INT`, or `client.ovpn` is missing pushed routes.

---

## K. Fault-Injection & Troubleshooting Lab

### Lab Exercise: Diagnose Post-VPN DNS & Trust Failure
1. **Inject Fault:** On `client.nusantara.id`, comment out `up /etc/openvpn/update-resolv-conf` in `/etc/openvpn/client/client.ovpn` and rename `/usr/local/share/ca-certificates/nusantara-ca.crt` to `.pem`, then run `sudo update-ca-certificates --fresh` and restart OpenVPN.
2. **Observe Symptoms:**
   - `ip route` shows `10.0.1.0/24 dev tun0`, and `ping 10.0.1.10` succeeds.
   - `dig www.int.nusantara.id` returns `NXDOMAIN` (or `SERVFAIL`).
   - `curl --resolve www.nusantara.id:443:10.0.2.10 https://www.nusantara.id` fails with `curl: (60) SSL certificate problem: unable to get local issuer certificate`.
3. **Isolate & Remediate:**
   - Check `/etc/resolv.conf` -> missing `10.0.1.10`. Re-enable `up`/`down` hooks and restart OpenVPN.
   - Check `/etc/ssl/certs/ca-certificates.crt` -> missing Nusantara CA. Rename to `.crt` and run `sudo update-ca-certificates`.
4. **Verify:** Re-run the full Section I Verification Matrix.

---

## L. Security Hardening

1. **Credential File Protection:** `/etc/openvpn/auth/user.txt` must be `0600` (`root:root`). Never store credentials in world-readable `/tmp` or home directories. Use `auth-nocache` in `client.ovpn`.
2. **MITM Prevention:** Always include `remote-cert-tls server` so a compromised client certificate cannot impersonate the OpenVPN server.
3. **Sudo Auditing:** Scope `boaz` in `/etc/sudoers.d/boaz` with `Defaults logfile="/var/log/sudo.log"` in production environments; `NOPASSWD: ALL` is used here strictly for lab automation convenience.
4. **Never Use `curl -k` in Verification:** Bypassing TLS verification masks broken CA chains or rogue proxies.

---

## M. Automation Readiness

Every manual step on `client.nusantara.id` maps directly to idempotent Ansible tasks (covered in M14/M16):
- `ansible.builtin.user` (`boaz`, `groups: sudo`) + `ansible.builtin.copy` (`/etc/sudoers.d/boaz`, `mode: '0440'`, `validate: 'visudo -cf %s'`).
- `ansible.builtin.copy` (`ca.pem` -> `/usr/local/share/ca-certificates/nusantara-ca.crt`) with handler `update-ca-certificates`.
- `ansible.builtin.template` (`/etc/openvpn/client/client.conf`) + `ansible.builtin.systemd` (`openvpn-client@client`).

---

## N. Completion Criteria

Milestone 15 is complete when:
- [ ] `boaz` exists, authenticates with `Skill39!`, and has validated passwordless `sudo`.
- [ ] `nusantara-ca.crt` is installed and `update-ca-certificates` exits `0` with the CA present in `/etc/ssl/certs/ca-certificates.crt`.
- [ ] `openvpn` connects cleanly (`Initialization Sequence Completed`) using `/etc/openvpn/auth/user.txt`.
- [ ] `tun0` routes `10.0.2.0/24` and `10.0.1.0/24`, and `10.0.1.10` is the active DNS resolver.
- [ ] `https://www.nusantara.id`, `https://www.int.nusantara.id`, and `https://int-mail.nusantara.id` (Roundcube) all succeed with zero TLS warnings.

---

## O. Checkpoint Questions

1. Why does `update-ca-certificates` ignore `/usr/local/share/ca-certificates/ca.pem` on Debian 12?
2. What is the security risk of omitting `remote-cert-tls server` in `client.ovpn`?
3. Explain why `ping 10.0.1.10` can succeed over OpenVPN while `curl https://www.int.nusantara.id` still fails with `Could not resolve host`.
4. Why is `visudo -c -f /etc/sudoers.d/boaz` mandatory before ending a root session, and why would `/etc/sudoers.d/boaz.conf` be silently ignored?

---

## P. Further Reading

- OpenVPN 2.6 Reference Manual (`man 8 openvpn`, [community.openvpn.net](https://openvpn.net/community-resources/reference-manual-for-openvpn-2-6/))
- Debian `update-ca-certificates(8)` and `ca-certificates` README (`/usr/share/doc/ca-certificates/README.Debian`)
- `sudoers(5)` and `visudo(8)` Linux man-pages
- RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile
- RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3
