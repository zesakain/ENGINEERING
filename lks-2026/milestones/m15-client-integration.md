# Milestone 15 — Client Integration (`client.nusantara.id`)

> **Target Host:** `client.nusantara.id`  
> **Primary OS:** Debian 12 (Bookworm)  
> **Interfaces:** WAN `200.200.200.100/24` (`eth0` / `ens3`), MGMT `172.20.0.16/24` (`eth1` / `ens4`)  
> **Primary User:** `boaz` (Boaz Salossa)  

---

## A. Learning Objective

By completing this milestone, you will integrate an external road-warrior Linux workstation (`client.nusantara.id`) into the Nusantara enterprise infrastructure from the untrusted WAN segment (`200.200.200.0/24`). Specifically, you will:

1. Provision a local administrative user (`boaz`) with passwordless `sudo` privileges validated via `visudo`.
2. Establish cryptographic trust by installing the Nusantara Internal Root CA (`ca.pem`) into the Debian 12 system trust store (`ca-certificates`) and verifying TLS chains.
3. Configure an OpenVPN TUN client (`/etc/openvpn/client/client.ovpn`) with file-based credential authentication (`/etc/openvpn/auth/user.txt`) and strict filesystem permissions.
4. Implement dynamic post-VPN DNS resolution so that internal zones (`nusantara.id` split-horizon and `int.nusantara.id`) resolve via `ns1.nusantara.id` (`10.10.10.10`) only while the tunnel is active, and revert cleanly on disconnect.
5. Verify end-to-end reachability, TLS validation, and application functionality across DMZ (`www.nusantara.id`) and INT (`www.int.nusantara.id`, `int-mail.nusantara.id`, Roundcube webmail).

---

## B. Prerequisites

Before starting Milestone 15, the following upstream milestones must be operational and verified:

| Milestone | Required Component | Host / IP | Verification Dependency |
| :--- | :--- | :--- | :--- |
| **M01–M02** | Base OS, Static Networking, `nftables` WAN/DMZ/INT zones | `gw.nusantara.id` (`200.200.200.1`) | WAN-to-DMZ DNAT and VPN-to-INT forwarding |
| **M03** | Authoritative DNS (`nusantara.id`, `int.nusantara.id`, PTR) | `ns1.nusantara.id` (`10.10.10.10`) | Internal A/AAAA/MX/PTR records |
| **M04** | Internal PKI / Root CA (`ca.pem`) | `ca.int.nusantara.id` (`172.20.0.14`) | Signed server certs for HAProxy, OpenVPN, Mail |
| **M05–M06** | OpenLDAP directory (`dc=nusantara,dc=id`) | `ldap.int.nusantara.id` (`10.20.20.10`) | `uid=boaz` credentials for VPN and Mail |
| **M07–M08** | HAProxy TLS termination & Nginx backends | `proxy.nusantara.id` (`10.10.10.20`) | `www.nusantara.id`, `www.int.nusantara.id` |
| **M09–M10** | OpenVPN Server (`tun0` `10.8.0.1/24`, UDP 1194) | `gw.nusantara.id` (`200.200.200.1`) | Pushed routes (`10.10.10.0/24`, `10.20.20.0/24`) & DNS |
| **M11–M12** | Postfix, Dovecot, Roundcube | `mail.int.nusantara.id` (`10.20.20.30`) | `int-mail.nusantara.id` HTTPS webmail |

---

## C. Problem Statement & Real-World Context

An enterprise infrastructure is incomplete until an external client on an untrusted network can securely authenticate, establish an encrypted tunnel, resolve private internal names, trust internal TLS certificates without browser warnings, and consume internal applications.

In production environments, road-warrior endpoints face four distinct engineering challenges:

1. **Privilege Separation:** Operating as `root` for daily tasks violates least privilege. A dedicated user account (`boaz`) must be provisioned with auditable `sudo` elevation.
2. **Private PKI Trust:** Public browsers and CLI tools (`curl`, `openssl`, `git`) reject certificates signed by an internal CA (`SEC_ERROR_UNKNOWN_ISSUER` / `unable to get local issuer certificate`). The internal CA must be explicitly anchored in the OS trust bundle (`/etc/ssl/certs/ca-certificates.crt`).
3. **Split-Tunnel Routing & Authentication:** The client sits on `200.200.200.100/24` and must reach `10.20.20.0/24` (INT) and `10.10.10.0/24` (DMZ) through an encrypted Layer 3 `tun0` interface (`10.8.0.0/24`) authenticated against OpenLDAP.
4. **Split-Horizon DNS Leak Prevention:** Before VPN connection, `client.nusantara.id` cannot reach `10.10.10.10`. Once connected, if `/etc/resolv.conf` still points to a public/WAN resolver, queries for `www.int.nusantara.id` or `int-mail.nusantara.id` will fail with `NXDOMAIN`. OpenVPN must dynamically update the local resolver using `dhcp-option DNS` pushed by the server.

---

## D. Core Concepts & Theory

### 1. Linux Trust Store Architecture (Debian 12 vs. RHEL-Family)
TLS clients validate a server's certificate chain back to a locally trusted root certificate. On Debian 12 (Bookworm):
- **System Trust Anchor Directory:** `/usr/local/share/ca-certificates/` stores administrator-added PEM certificates with a **mandatory `.crt` extension** (even if the source file is named `ca.pem`).
- **Bundle Generation:** `update-ca-certificates` reads `/usr/share/ca-certificates/` and `/usr/local/share/ca-certificates/`, creates symlinks in `/etc/ssl/certs/` hashed by subject (`openssl x509 -hash`), and concatenates all trusted roots into `/etc/ssl/certs/ca-certificates.crt`.
- **NSS Database Exception:** GUI browsers (Firefox, Chromium) use the **Network Security Services (NSS)** SQLite database (`~/.pki/nssdb` or Firefox profile `cert9.db`) rather than `/etc/ssl/certs/ca-certificates.crt` unless `p11-kit-trust` is bridged.
- *RHEL-Family Comparison:* On RHEL/Rocky/AlmaLinux, custom roots are placed in `/etc/pki/ca-trust/source/anchors/` and compiled via `update-ca-trust extract` into `/etc/pki/tls/certs/ca-bundle.crt`.

### 2. OpenVPN `tun` Mode vs. `tap` Mode
- **`dev tun` (Layer 3 IP Tunnel):** Encapsulates IP packets inside UDP (default port `1194`) or TCP payloads. No Ethernet broadcast/ARP overhead; scales cleanly for routed enterprise subnets (`10.10.10.0/24`, `10.20.20.0/24`).
- **Control Channel vs. Data Channel:** OpenVPN separates TLS control-plane negotiation (certificates, `auth-user-pass`, pushed options) from symmetric data-plane encryption (`AES-256-GCM` / `CHACHA20-POLY1305` via `data-ciphers`).

### 3. Dynamic DNS Hook Mechanism
OpenVPN itself does not rewrite `/etc/resolv.conf`. Instead, when the server pushes `push "dhcp-option DNS 10.10.10.10"` and `push "dhcp-option DOMAIN int.nusantara.id"`, the client invokes external hook scripts (`up` and `down`) enabled by `script-security 2`:
- With `resolvconf` / `openresolv`: `/etc/openvpn/update-resolv-conf` parses `foreign_option_*` environment variables and prepends `nameserver 10.10.10.10` to `/etc/resolv.conf`.
- With `systemd-resolved`: `/etc/openvpn/update-systemd-resolved` (from `openvpn-systemd-resolved`) configures per-link split DNS on `tun0` via D-Bus (`resolvectl`).

---

## E. Architecture & Data Flow

```mermaid
flowchart LR
    subgraph WAN["WAN (200.200.200.0/24)"]
        C["client.nusantara.id<br/>eth0: 200.200.200.100<br/>tun0: 10.8.0.x<br/>User: boaz"]
    end

    subgraph GW["Gateway (gw.nusantara.id)"]
        OVPN["OpenVPN Server<br/>UDP 1194 | tun0: 10.8.0.1"]
        NFT["nftables<br/>DNAT / Forward / Masquerade"]
    end

    subgraph DMZ["DMZ (10.10.10.0/24)"]
        DNS["ns1.nusantara.id<br/>10.10.10.10"]
        PROXY["proxy.nusantara.id<br/>HAProxy 443<br/>10.10.10.20"]
        WEBDMZ["web-dmz.nusantara.id<br/>Nginx 80<br/>10.10.10.30"]
    end

    subgraph INT["INT (10.20.20.0/24)"]
        LDAP["ldap.int.nusantara.id<br/>10.20.20.10"]
        WEBINT["web-int.int.nusantara.id<br/>10.20.20.20"]
        MAIL["mail.int.nusantara.id<br/>Postfix/Dovecot/Roundcube<br/>10.20.20.30"]
    end

    C -- "1. UDP 1194 (TLS + LDAP Auth)" --> OVPN
    OVPN -- "2. Verify user" --> LDAP
    OVPN -- "3. Push routes + DNS 10.10.10.10" --> C
    C -- "4. DNS Query (tun0)" --> DNS
    C -- "5. HTTPS 443 (via WAN DNAT or tun0)" --> PROXY
    PROXY --> WEBDMZ
    PROXY --> WEBINT
    PROXY --> MAIL
```

**Packet Path Summary:**
1. **Pre-VPN:** `client.nusantara.id` (`200.200.200.100`) can reach `www.nusantara.id` only if WAN DNAT (`200.200.200.1:443 -> 10.10.10.20:443`) is active and public/hosts DNS resolves `www.nusantara.id` to `200.200.200.1`. `10.20.20.0/24` is completely unreachable.
2. **VPN Establishment:** `openvpn` opens UDP `1194` to `200.200.200.1`, verifies the server certificate against `ca.pem`, sends `boaz` / `Skill39!` from `/etc/openvpn/auth/user.txt`, and receives `tun0` (`10.8.0.x/24`), routes for `10.10.10.0/24` and `10.20.20.0/24`, and `DNS 10.10.10.10`.
3. **Post-VPN:** `up` hook updates DNS; `curl https://www.int.nusantara.id` resolves to `10.10.10.20` (or `10.20.20.20` via HAProxy), traverses `tun0 -> gw.nusantara.id -> target`, and validates the server certificate against `/etc/ssl/certs/ca-certificates.crt`.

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
Copy `ca.pem` from `ca.int.nusantara.id` (via MGMT network `172.20.0.14` or pre-staged media) to `/usr/local/share/ca-certificates/` with a `.crt` extension:

```bash
# Fetch ca.pem over MGMT plane (example using scp)
scp boaz@172.20.0.14:/etc/ssl/ca/ca.pem /tmp/ca.pem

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
# Import into user NSS DB if Firefox is installed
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
remote 200.200.200.1 1194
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

Look for `Initialization Sequence Completed` in the output. Once verified, you can either run it in a separate terminal/tmux session or enable it as a systemd service:
```bash
sudo systemctl enable --now openvpn-client@client.service
```

---

## G. Configuration Reference

### 1. `/etc/sudoers.d/boaz`
- **Parser & Reload:** Parsed by `sudo` on every invocation (no daemon reload required).
- **Syntax:** `<user_list> <host_list>=(<runas_list>) [<tag_spec>] <cmnd_list>`.
- **Validation:** `sudo visudo -c -f /etc/sudoers.d/boaz`. Invalid syntax causes `sudo` to fail closed.

### 2. `/etc/openvpn/client/client.ovpn`
- **Parser:** `openvpn` daemon/CLI at startup only (requires restart to apply changes).
- **Lexical Structure:** Line-oriented directives; `#` and `;` denote comments; whitespace separates directive and arguments.
- **Key Directives & Types:**

| Directive | Data Type | Scope & Behavior |
| :--- | :--- | :--- |
| `remote` | `<host/IP> <port>` | Target VPN gateway (`200.200.200.1 1194`). |
| `ca` | `<filepath>` | Path to trusted Root CA PEM (`nusantara-ca.crt`). |
| `remote-cert-tls` | `server` | Enforces `Extended Key Usage = TLS Web Server Authentication` (prevents client-cert MITM). |
| `auth-user-pass` | `<filepath>` | Reads 2-line credential file; `auth-nocache` purges credentials from RAM after auth. |
| `script-security` | `integer (0-3)` | Level `2` permits built-in/user `up` and `down` shell scripts. |
| `up` / `down` | `<command>` | Executed on `tun0` up/down to inject/remove `10.10.10.10` in `/etc/resolv.conf`. |

### 3. `/etc/openvpn/auth/user.txt`
- **Format:** Exactly two lines (Line 1: username, Line 2: password), no trailing spaces or quotes.
- **Security:** Must be `0600` owned by `root:root`.

---

## H. CLI & Tool Deep-Dive

### Tool 1: `openvpn`
1. **Binary identity:** `/usr/sbin/openvpn` (package `openvpn`, upstream OpenVPN Inc.).
2. **Purpose:** Establishes encrypted Layer 2/3 VPN tunnels over UDP/TCP using OpenSSL/mbedTLS.
3. **Syntax:** `openvpn --config <file> [options]`
4. **Options & modifiers:** `--config` (load profile), `--daemon` (background), `--verb <0-11>` (verbosity), `--auth-user-pass <file>`.
5. **Input:** `.ovpn` config file, PEM certificates, credential file, kernel `/dev/net/tun`.
6. **Output:** `stdout`/`stderr` handshake logs (or `journald` under `openvpn-client@.service`).
7. **Side effects:** Creates kernel `tun0` interface, injects routes via `ip`/`netlink`, runs `up`/`down` scripts modifying DNS.
8. **Permissions:** Requires `root` or `CAP_NET_ADMIN` + `/dev/net/tun` access.
9. **Exit status:** `0` on clean `SIGTERM`/`SIGINT` shutdown; non-zero on config/socket/auth fatal error.
10. **Verification:** `ip addr show tun0`, `ip route show dev tun0`.
11. **Error diagnosis:** `AUTH_FAILED` (bad LDAP password/user), `TLS Error: TLS key negotiation failed` (firewall/UDP 1194 blocked), `Cannot open TUN/TAP dev` (missing `tun` kernel module).
12. **Discovery:** `man 8 openvpn`, `openvpn --help`, `/usr/share/doc/openvpn/`.
13. **Distro notes:** Debian 12 uses `openvpn-client@<name>.service` reading `/etc/openvpn/client/<name>.conf` (note `.conf` vs `.ovpn`—symlink `client.conf -> client.ovpn` if using systemd). RHEL uses the same unit naming convention.

### Tool 2: `update-ca-certificates`
1. **Binary identity:** `/usr/sbin/update-ca-certificates` (package `ca-certificates`).
2. **Purpose:** Compiles individual PEM `.crt` anchors into the system-wide `/etc/ssl/certs/ca-certificates.crt` bundle and OpenSSL hash symlinks.
3. **Syntax:** `update-ca-certificates [--fresh] [--verbose]`
4. **Options & modifiers:** `--fresh` (rebuilds `/etc/ssl/certs` from scratch), `--verbose` (prints each processed cert).
5. **Input:** `/etc/ca-certificates.conf`, `/usr/share/ca-certificates/`, `/usr/local/share/ca-certificates/*.crt`.
6. **Output:** Summary line `N added, M removed; done.` to `stdout`.
7. **Side effects:** Writes `/etc/ssl/certs/ca-certificates.crt` and `/etc/ssl/certs/*.0` symlinks.
8. **Permissions:** `root` (`sudo`).
9. **Exit status:** `0` on success; non-zero on write/permission failure.
10. **Verification:** `openssl verify /etc/ssl/certs/nusantara-ca.pem` or `grep -i nusantara /etc/ssl/certs/ca-certificates.crt`.
11. **Error diagnosis:** `0 added` usually means the file in `/usr/local/share/ca-certificates/` lacks the `.crt` extension or is DER-encoded instead of PEM.
12. **Discovery:** `man 8 update-ca-certificates`, `/usr/share/doc/ca-certificates/README.Debian`.
13. **Distro notes:** Debian/Ubuntu specific; RHEL-family uses `update-ca-trust`.

### Tool 3: `curl` (TLS & HTTP Verification)
1. **Binary identity:** `/usr/bin/curl` (package `curl`).
2. **Purpose:** Multi-protocol transfer tool used here to verify DNS resolution, TCP connect, TLS handshake, HTTP redirects, and application responses.
3. **Syntax:** `curl [options] <URL>`
4. **Key options:** `-I` (HEAD request), `-L` (follow redirects), `-v` (verbose TLS/HTTP trace), `--resolve host:port:ip` (bypass DNS for isolation), `--cacert <file>` (test explicit CA).
5. **Input:** URL, optional `-b`/`-c` cookie jar, `/etc/ssl/certs/ca-certificates.crt`.
6. **Output:** Response body to `stdout`; verbose TLS/header trace to `stderr`.
7. **Side effects:** None (read-only `GET`/`HEAD` unless `-X POST` or `-o` used).
8. **Permissions:** Unprivileged user (`boaz`).
9. **Exit status:** `0` success; `6` could not resolve host; `7` failed to connect; `60` SSL certificate problem (untrusted CA/SAN mismatch).
10. **Verification:** Inspect HTTP status code (`200 OK`, `301 Moved Permanently`) and `SSL certificate verify ok` in `-v` output.
11. **Error diagnosis:** `curl: (60) SSL certificate problem: unable to get local issuer certificate` -> `ca.pem` not trusted; `no alternative certificate subject name matches` -> SAN mismatch.
12. **Discovery:** `man 1 curl`, `curl --help all`.
13. **Distro notes:** Identical across Debian and RHEL (note RHEL `curl` uses OpenSSL, while older Debian/Ubuntu variants occasionally used GnuTLS; Debian 12 `curl` uses OpenSSL 3).

---

## I. Verification Matrix

Run all checks as `boaz` on `client.nusantara.id` while OpenVPN is connected:

| Check | Command | Expected Output / Pass Criterion |
| :--- | :--- | :--- |
| **User & Sudo** | `id boaz && sudo -n whoami` | `uid=... (boaz) ... sudo` and `root` without password prompt |
| **CA Trust** | `ls -l /etc/ssl/certs/ \| grep nusantara` | Symlink `nusantara-ca.pem -> /usr/local/share/ca-certificates/nusantara-ca.crt` |
| **VPN Interface** | `ip -4 addr show tun0` | `inet 10.8.0.x/24` (or `/32` peer) state `UP` / `UNKNOWN` |
| **VPN Routes** | `ip route \| grep -E '10\.(10\.10\|20\.20)\.0/24'` | Both `10.10.10.0/24` and `10.20.20.0/24` routed `dev tun0` |
| **Post-VPN DNS** | `cat /etc/resolv.conf` (or `resolvectl status tun0`) | `nameserver 10.10.10.10` active |
| **DNS Resolution** | `dig +short www.int.nusantara.id int-mail.nusantara.id` | Resolves to DMZ/INT IP(s) via `10.10.10.10` |
| **INT/DMZ Ping** | `ping -c 2 10.10.10.10 && ping -c 2 10.20.20.30` | `0% packet loss` to both DMZ and INT |
| **HTTPS DMZ** | `curl -sI https://www.nusantara.id \| head -n 5` | `HTTP/2 200` (or `HTTP/1.1 200 OK`), zero `-k` flag |
| **HTTPS INT** | `curl -sI https://www.int.nusantara.id \| head -n 5` | `HTTP/2 200`, valid TLS chain |
| **Roundcube HTTPS** | `curl -sL https://int-mail.nusantara.id \| grep -i roundcube` | Roundcube login HTML returned over valid TLS |
| **Roundcube Auth** | Browser / `curl` POST login as `boaz@nusantara.id` | Successful IMAP session, Inbox rendered |

---

## J. Common Failure Modes

1. **`ca.pem` copied without `.crt` extension:** `update-ca-certificates` silently ignores `.pem` files in `/usr/local/share/ca-certificates/`, resulting in `curl: (60)`.
2. **OpenVPN connects, but `www.int.nusantara.id` returns `NXDOMAIN`:** `script-security 2` or `up /etc/openvpn/update-resolv-conf` is missing, or `openresolv` is not installed.
3. **`AUTH_FAILED` from OpenVPN:** `/etc/openvpn/auth/user.txt` has trailing whitespace, Windows CRLF (`\r\n`), or `boaz` does not exist / has a different password in OpenLDAP.
4. **Tunnel up, `10.20.20.30` unreachable:** `gw.nusantara.id` lacks `ip_forward=1`, `nftables` `forward` chain drops `tun0 -> int`, or `client.ovpn` is missing pushed routes.

---

## K. Fault-Injection & Troubleshooting Lab

### Lab Exercise: Diagnose Post-VPN DNS & Trust Failure
1. **Inject Fault:** On `client.nusantara.id`, comment out `up /etc/openvpn/update-resolv-conf` in `/etc/openvpn/client/client.ovpn` and rename `/usr/local/share/ca-certificates/nusantara-ca.crt` to `.pem`, then run `sudo update-ca-certificates --fresh` and restart OpenVPN.
2. **Observe Symptoms:**
   - `ip route` shows `10.20.20.0/24 dev tun0`, and `ping 10.20.20.30` succeeds.
   - `dig www.int.nusantara.id` returns `NXDOMAIN` (or `SERVFAIL`).
   - `curl https://10.10.10.20` (with `--resolve www.nusantara.id:443:10.10.10.20`) fails with `curl: (60) SSL certificate problem: unable to get local issuer certificate`.
3. **Isolate & Remediate:**
   - Check `/etc/resolv.conf` -> missing `10.10.10.10`. Re-enable `up`/`down` hooks and restart OpenVPN.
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
- `ansible.builtin.user` (`boaz`, `groups: sudo`) + `ansible.builtin.copy` (`/etc/sudoers.d/boaz`, `validate: 'visudo -cf %s'`).
- `ansible.builtin.copy` (`ca.pem` -> `/usr/local/share/ca-certificates/nusantara-ca.crt`) with handler `update-ca-certificates`.
- `ansible.builtin.template` (`/etc/openvpn/client/client.conf`) + `ansible.builtin.systemd` (`openvpn-client@client`).

---

## N. Completion Criteria

Milestone 15 is complete when:
- [ ] `boaz` exists, authenticates with `Skill39!`, and has validated passwordless `sudo`.
- [ ] `nusantara-ca.crt` is installed and `update-ca-certificates` exits `0` with the CA present in `/etc/ssl/certs/ca-certificates.crt`.
- [ ] `openvpn` connects cleanly (`Initialization Sequence Completed`) using `/etc/openvpn/auth/user.txt`.
- [ ] `tun0` routes `10.10.10.0/24` and `10.20.20.0/24`, and `10.10.10.10` is the active DNS resolver.
- [ ] `https://www.nusantara.id`, `https://www.int.nusantara.id`, and `https://int-mail.nusantara.id` (Roundcube) all succeed with zero TLS warnings.

---

## O. Checkpoint Questions

1. Why does `update-ca-certificates` ignore `/usr/local/share/ca-certificates/ca.pem` on Debian 12?
2. What is the security risk of omitting `remote-cert-tls server` in `client.ovpn`?
3. Explain why `ping 10.20.20.30` can succeed over OpenVPN while `curl https://www.int.nusantara.id` still fails with `Could not resolve host`.
4. Why is `visudo -c -f /etc/sudoers.d/boaz` mandatory before ending a root session?

---

## P. Further Reading

- OpenVPN 2.6 Reference Manual (`man 8 openvpn`, [community.openvpn.net](https://openvpn.net/community-resources/reference-manual-for-openvpn-2-6/))
- Debian `update-ca-certificates(8)` and `ca-certificates` README (`/usr/share/doc/ca-certificates/README.Debian`)
- `sudoers(5)` and `visudo(8)` Linux man-pages
- RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile
- RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3
