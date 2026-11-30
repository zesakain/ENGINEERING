# Milestone 10: OpenVPN Remote Access VPN (`fw`)

**Track:** LKS 2026 Linear Engineering Learning Path  
**Primary OS:** Debian 12 (Bookworm)  
**Target Host:** `fw.nusantara.id` (`vmbr2=WAN 200.200.200.254`, `vmbr3=INT 10.0.1.254`, `vmbr4=DMZ 10.0.2.254`, `VPN 10.0.10.0/24`)  
**Prerequisites:** Milestone 09 (`nftables` allowing UDP `1194` on `input` and `tun0` → `INT`/`DMZ` on `forward`), Nusantara Root CA

---

## A. Learning Objective

By the end of this milestone, you will be able to:

1. Deploy an **OpenVPN** server in L3 routed **TUN** mode (`dev tun`) listening on **UDP `1194`** on `fw.nusantara.id`.
2. Configure the VPN tunnel subnet `10.0.10.0/24` using a server certificate signed by the **Nusantara Root CA** and `tls-crypt` control-channel hardening.
3. Integrate Linux **PAM** authentication (`openvpn-plugin-auth-pam.so`) so system user `boaz` authenticates with their Linux account credentials.
4. Push split-tunnel routes for `INT` (`10.0.1.0/24`, `vmbr3`) and `DMZ` (`10.0.2.0/24`, `vmbr4`) plus internal DNS (`10.0.1.10`) to connected clients.
5. Generate a self-contained client profile (`boaz.ovpn`), connect from a WAN client, and verify end-to-end DNS resolution and HTTPS access to `web-lb.nusantara.id`.

---

## B. Prerequisites

| Requirement | Verification Command | Expected State |
| :--- | :--- | :--- |
| IPv4 forwarding enabled | `sysctl net.ipv4.ip_forward` | `net.ipv4.ip_forward = 1` |
| `nftables` allows UDP `1194` | `sudo nft list chain inet filter input \| grep 1194` | `iifname "eth0" udp dport 1194 accept` |
| `nftables` allows `tun0` → `INT`/`DMZ` | `sudo nft list chain inet filter forward \| grep tun0` | `iifname "tun0" ip saddr 10.0.10.0/24 oifname ... accept` |
| Nusantara Root CA & server cert | `openssl x509 -in /etc/openvpn/server/fw.crt -noout -issuer -subject` | Issuer = Nusantara Root CA; Subject CN = `fw.nusantara.id` |
| System user `boaz` exists | `id boaz` | User `boaz` present with valid password |

---

## C. Topology & Addressing Scope

### Progressive Mental Model: What a Routed VPN Actually Does
1. **Level 1 (Tunneling):** A remote laptop on the untrusted WAN (`200.200.200.x`) cannot route RFC 1918 addresses (`10.0.1.0/24`, `10.0.2.0/24`) over the public internet. OpenVPN wraps each private IP packet inside an encrypted UDP datagram addressed to `200.200.200.254:1194`.
2. **Level 2 (Virtual L3 Interface):** On both client and server (`fw.nusantara.id`), the kernel creates a virtual Layer 3 network interface (`tun0`) that looks just like a physical NIC to the IP routing table, except its "wire" is the user-space OpenVPN daemon.
3. **Level 3 (Firewall & Zone Integration):** `fw.nusantara.id` sits at the boundary of four Proxmox bridges: `vmbr1=MGMT`, `vmbr2=WAN`, `vmbr3=INT`, and `vmbr4=DMZ`. Traffic exiting `tun0` (`10.0.10.0/24`) enters the Linux kernel `forward` hook and is governed by the exact same `nftables` policy engine as physical interfaces—allowing `tun0` → `INT`/`DMZ` while blocking unauthorized lateral movement to `MGMT` (`vmbr1`).

Remote client `boaz` on `vmbr2=WAN` (`200.200.200.x`) establishes an encrypted UDP `1194` tunnel to `fw.nusantara.id` (`200.200.200.254`). Once authenticated, `fw` assigns `boaz` an IP from `10.0.10.0/24` (e.g., `10.0.10.2`) on `tun0` and pushes routes to `INT` (`vmbr3`) and `DMZ` (`vmbr4`).

```mermaid
flowchart LR
    BOAZ["Client: boaz<br/>vmbr2=WAN 200.200.200.x<br/>tun0: 10.0.10.2"] <-->|"Encrypted UDP :1194<br/>(TLS + tls-crypt + PAM)"| FW["fw.nusantara.id<br/>vmbr2=WAN: 200.200.200.254<br/>tun0: 10.0.10.1"]
    FW -->|"10.0.10.0/24 -> vmbr3=INT<br/>(nftables forward accept)"| INT["vmbr3=INT (10.0.1.0/24)<br/>dns: 10.0.1.10"]
    FW -->|"10.0.10.0/24 -> vmbr4=DMZ<br/>(nftables forward accept)"| DMZ["vmbr4=DMZ (10.0.2.0/24)<br/>web-lb: 10.0.2.10"]
```

---

## D. Architecture & Design Reasoning

### Engineering Trade-Off 1: `dev tun` (L3 Routed) vs. `dev tap` (L2 Bridged)
| Dimension | `dev tun` (Layer 3 Routed — **Chosen**) | `dev tap` (Layer 2 Bridged) |
| :--- | :--- | :--- |
| **Encapsulated Unit** | Raw IPv4/IPv6 packets | Full Ethernet frames (MAC headers + ARP + broadcast) |
| **WAN Overhead** | Lower (~14+ bytes saved per frame; zero broadcast chatter) | High (ARP broadcasts, NetBIOS, mDNS flood the tunnel) |
| **Firewall Enforcement** | Clean L3 routing boundary between `tun0` and `vmbr3`/`vmbr4` | Bridged clients share the LAN broadcast domain; harder to isolate |
| **Mobile OS Support** | Supported natively on Linux, Windows, macOS, Android, iOS | Blocked on iOS/Android without root |
| **When to Choose** | Remote-access and site-to-site IP routing | Legacy non-IP protocols or L2-only cluster heartbeats |

### Engineering Trade-Off 2: Split Tunneling (`push "route ..."`) vs. Full Tunnel (`redirect-gateway`)
- **Split Tunneling (Chosen):** Pushing only `10.0.1.0/24` and `10.0.2.0/24` ensures only corporate `INT`/`DMZ` traffic traverses `fw.nusantara.id`, preserving client WAN bandwidth and preventing `fw` from becoming a Hairpin NAT bottleneck for general internet browsing. Pushing `dhcp-option DNS 10.0.1.10` lets `boaz` resolve `*.nusantara.id` internal records.
- **Full Tunnel (`push "redirect-gateway def1"`):** Forces *all* client traffic (including public web browsing) through `fw.nusantara.id` and requires SNAT/masquerade on `vmbr2=WAN`. Appropriate for untrusted public Wi-Fi, not needed for corporate split-access.

### Engineering Trade-Off 3: PAM Authentication vs. Per-User Client X.509 Certificates
- **Server Cert + PAM (`verify-client-cert none` + `openvpn-plugin-auth-pam.so`) — Chosen:** Verifies server identity via the Nusantara Root CA while authenticating `boaz` against their Linux PAM account (`/etc/shadow`). Eliminates per-user certificate issuance/CRL management in small labs.
- **Mutual TLS (Client Certs + Optional PAM):** Strongest cryptographic identity (requires possession of a private key *plus* password), ideal for production zero-trust deployments where CRL revocation is automated.

### Engineering Trade-Off 4: `tls-crypt` vs. `tls-auth` vs. Plain TLS
- **`tls-crypt` (Chosen):** Both encrypts *and* HMAC-authenticates every OpenVPN control-channel packet with a 2048-bit pre-shared static key (`ta.key`). Hides TLS handshake metadata (even certificate subjects) from passive observers and drops unauthenticated UDP port scans before OpenSSL allocates state.
- **`tls-auth`:** Authenticates (HMAC) control packets without encrypting them.
- **Plain TLS:** Exposes OpenVPN to unauthenticated TLS handshake DoS and fingerprinting.

---

## E. Protocol & Kernel Mechanics

1. **Control Channel (TLS over UDP `1194`):** OpenVPN wraps a TLS 1.2/1.3 handshake inside its own reliable UDP framing layer (`P_CONTROL_HARD_RESET_CLIENT_V2`, `P_CONTROL_V1`). With `tls-crypt`, every control packet is encrypted and authenticated with `ta.key`, dropping unauthenticated UDP packets before TLS even begins.
2. **PAM Verification:** When the client sends `PUSH_REQUEST` credentials (`boaz` + password), OpenVPN invokes `openvpn-plugin-auth-pam.so`, which forks a helper process to call `pam_authenticate()` against `/etc/pam.d/login` (reading `/etc/shadow`).
3. **TUN Interface (`tun0`) Kernel Path:**
   ```text
   WAN NIC (vmbr2) -> Kernel UDP :1194 -> OpenVPN user-space decrypt
     -> write() to /dev/net/tun (IFF_TUN | IFF_NO_PI)
     -> Kernel injects IP packet as ingress on tun0
     -> Netfilter/nftables forward hook (tun0 -> vmbr3/vmbr4)
     -> Routing table lookup -> Egress to INT (10.0.1.x) or DMZ (10.0.2.x)
   ```
4. **Data Channel Cipher:** OpenVPN 2.6 on Debian 12 negotiates `AES-256-GCM` or `CHACHA20-POLY1305` via `data-ciphers` (AEAD provides confidentiality + integrity in one pass, replacing legacy `AES-256-CBC` + `SHA1`).

---

## F. Package, Service, and File Layout

| Path / Unit | Purpose | Owner / Mode |
| :--- | :--- | :--- |
| `/usr/sbin/openvpn` | OpenVPN 2.6 daemon binary | `root:root` `0755` |
| `/lib/systemd/system/openvpn-server@.service` | Template systemd unit (`openvpn-server@server.service`) | `root:root` `0644` |
| `/etc/openvpn/server/server.conf` | Server configuration for `openvpn-server@server` | `root:root` `0640` |
| `/etc/openvpn/server/ca.crt` | Nusantara Root CA certificate | `root:root` `0644` |
| `/etc/openvpn/server/fw.crt` | `fw.nusantara.id` server certificate (signed by Nusantara Root CA) | `root:root` `0644` |
| `/etc/openvpn/server/fw.key` | `fw.nusantara.id` server private key | `root:root` `0600` |
| `/etc/openvpn/server/ta.key` | `tls-crypt` static key | `root:root` `0600` |
| `/usr/lib/x86_64-linux-gnu/openvpn/plugins/openvpn-plugin-auth-pam.so` | PAM authentication plugin (Debian 12 `amd64` path) | `root:root` `0644` |
| `/var/log/openvpn/openvpn-status.log` | Connected clients & virtual IP table | `root:adm` `0640` |
| `/etc/openvpn/client/boaz.ovpn` | Generated client profile for `boaz` | `root:root` `0600` |

---

## G. Command Anatomy

This section dissects the primary OpenVPN CLI workflows using the **10-part Command Pedagogy (A–J)**.

### Command 1: `openvpn --genkey secret /etc/openvpn/server/ta.key`

#### A. Problem & Motivation
Exposing UDP port `1194` on `vmbr2=WAN` invites unauthenticated port scanners and TLS handshake DoS floods. Before OpenVPN even begins a TLS handshake, we need a shared 2048-bit symmetric key (`ta.key`) so `fw.nusantara.id` can cryptographically drop any UDP packet that lacks a valid `tls-crypt` HMAC tag.

#### B. Command Identity
- **Binary:** `/usr/sbin/openvpn` (package `openvpn` 2.6.x on Debian 12)
- **Role:** Key-generation mode of the OpenVPN binary (exits immediately after writing the key; does not start a tunnel daemon).

#### C. Syntax Grammar
```text
openvpn --genkey <key-type> <output-file>
```
In OpenVPN 2.6, `--genkey` requires the explicit key-type positional keyword `secret` (or `tls-crypt-v2-server` / `tls-crypt-v2-client`) followed by the target file path.

#### D. Token-by-Token Explanation
| Token | Role | Mechanism / Meaning |
| :--- | :--- | :--- |
| `sudo` | Privilege Wrapper | Elevates EUID to `0` (`root`) so the command can write into `/etc/openvpn/server/` (`0750 root:root`). |
| `openvpn` | Binary | Invokes `/usr/sbin/openvpn`. |
| `--genkey` | Mode Option | Switches OpenVPN from tunnel-daemon mode into cryptographic key generator mode. |
| `secret` | Key Type Argument | Instructs OpenVPN to generate a 2048-bit (256-byte) random static key formatted as a hex PEM block (`-----BEGIN OpenVPN Static key V1-----`). |
| `/etc/openvpn/server/ta.key` | Output Path | Destination file path; created with default `umask` permissions (must be hardened to `0600` immediately). |

#### E. Engineering Decision Analysis
- **Why `secret` (2048-bit static key) vs. `tls-crypt-v2`?** A single `secret` key works uniformly for all clients in a lab without per-client key wrapping, and is supported in both `tls-crypt` and legacy `tls-auth` modes.
- **Why not `openssl rand`?** OpenVPN expects its specific header (`-----BEGIN OpenVPN Static key V1-----`) and 16-line hex structure; `--genkey secret` guarantees exact format compatibility.

#### F. I/O Semantics
- **stdin:** Not read.
- **stdout:** Silent on success.
- **stderr:** Prints error diagnostics (e.g., `Cannot open /etc/openvpn/server/ta.key for writing: Permission denied`) on failure.
- **File Side Effect:** Writes `/etc/openvpn/server/ta.key` (~636 bytes).
- **Exit Codes:** `0` = key written successfully; `1` = invalid argument, insufficient entropy, or filesystem write failure.

#### G. Reproducible Execution & Observation
```bash
sudo openvpn --genkey secret /etc/openvpn/server/ta.key
sudo chmod 0600 /etc/openvpn/server/ta.key
sudo head -n 5 /etc/openvpn/server/ta.key
```
Expected output:
```text
#
# 2048 bit OpenVPN static key
#
-----BEGIN OpenVPN Static key V1-----
<32-hex-char line>
```

#### H. Variations & Counterexamples
- **Deprecated Syntax (OpenVPN 2.4):** `openvpn --genkey --secret ta.key` (with `--` before `secret`) triggers a deprecation warning or error in OpenVPN 2.6. Always use `secret` without `--`.
- **Counterexample (Wrong Permissions):** Leaving `ta.key` at `0644` allows any local user on `fw` to steal the `tls-crypt` key, defeating control-channel obfuscation.

#### I. Verification & Troubleshooting
- Verify file exists, is non-empty, and has `0600` permissions: `sudo ls -l /etc/openvpn/server/ta.key`.
- Confirm the exact same `<tls-crypt>` block appears in `/etc/openvpn/client/boaz.ovpn` (`diff` or `sha256sum` comparison).

#### J. Discovery & Transfer
- `man 8 openvpn` (search `/--genkey`).
- `openvpn --help | grep -A 3 genkey`.

---

### Command 2: `openvpn --config /etc/openvpn/client/boaz.ovpn`

#### A. Problem & Motivation
Once `fw.nusantara.id` is listening on `200.200.200.254:1194`, an engineer on a WAN client must initiate the tunnel, verify the server's certificate against Nusantara Root CA, supply `boaz`'s PAM credentials, and install the pushed `10.0.1.0/24` and `10.0.2.0/24` kernel routes.

#### B. Command Identity
- **Binary:** `/usr/sbin/openvpn`
- **Role:** Foreground/interactive VPN client process (creates `tun0` and modifies the client's kernel routing table, hence requiring `root` / `CAP_NET_ADMIN`).

#### C. Syntax Grammar
```text
openvpn --config <profile-path> [--verb <0-11>] [--auth-user-pass [<credentials-file>]]
```

#### D. Token-by-Token Explanation
| Token | Role | Mechanism / Meaning |
| :--- | :--- | :--- |
| `sudo` | Privilege Wrapper | Grants `CAP_NET_ADMIN` required to open `/dev/net/tun` and invoke `ip route` / `netlink` for pushed routes. |
| `openvpn` | Binary | Invokes `/usr/sbin/openvpn`. |
| `--config` | Option | Specifies the path to the unified `.ovpn` configuration file. |
| `/etc/openvpn/client/boaz.ovpn` | Config Path | Profile containing `client`, `remote`, `tls-crypt`, inline `<ca>`, and `<tls-crypt>` blocks. |

#### E. Engineering Decision Analysis
- **CLI Foreground (`sudo openvpn --config ...`) vs. `systemd` (`openvpn-client@boaz`):** Running in the foreground during lab testing streams real-time TLS, cipher negotiation, and `PUSH_REPLY` route logs directly to the terminal, making fault isolation immediate. In production, `openvpn-client@boaz` runs it as a background service.

#### F. I/O Semantics
- **stdin:** Prompts interactively for `Enter Auth Username:` and `Enter Auth Password:` (because `auth-user-pass` is set in `boaz.ovpn`).
- **stdout / stderr:** Streams timestamped connection events (`TLS: Initial packet`, `VERIFY OK`, `PUSH: Received control message: 'PUSH_REPLY...'`, `Initialization Sequence Completed`).
- **Kernel Side Effects:** Creates `tun0` (`10.0.10.2/24`) and inserts routes for `10.0.1.0/24` and `10.0.2.0/24` via `tun0`.
- **Exit Codes:** Runs until `SIGINT`/`SIGTERM` (Ctrl+C), cleanly tearing down `tun0` and exiting `0`; exits `1` on fatal config parse error or missing `CAP_NET_ADMIN`.

#### G. Reproducible Execution & Observation
```bash
sudo openvpn --config boaz.ovpn
```
Observe the key milestone lines:
1. `VERIFY OK: depth=1, CN=Nusantara Root CA`
2. `VERIFY OK: depth=0, CN=fw.nusantara.id`
3. `PUSH: Received control message: 'PUSH_REPLY,route 10.0.1.0 255.255.255.0,route 10.0.2.0 255.255.255.0,dhcp-option DNS 10.0.1.10,...'`
4. `Initialization Sequence Completed`

#### H. Variations & Counterexamples
- **Diagnostic Verbosity Override:** `sudo openvpn --config boaz.ovpn --verb 5` overrides `verb 3` from the file on the command line (CLI flags always override config file directives).
- **Counterexample (Running Without `sudo`):** Fails with `ERROR: Cannot ioctl TUNSETIFF tun: Operation not permitted (errno=1)`.

#### I. Verification & Troubleshooting
- After `Initialization Sequence Completed`, open a second terminal and run `ip -4 addr show tun0` and `ip route | grep 10.0.`.
- If it hangs at `TLS Error: TLS key negotiation failed to occur within 60 seconds`, check UDP `1194` reachability and `ta.key` parity.

#### J. Discovery & Transfer
- `man 8 openvpn`
- Systemd server equivalent on `fw`: `sudo systemctl enable --now openvpn-server@server` (where `@server` maps `%i = server` to `/etc/openvpn/server/server.conf` with working directory `/etc/openvpn/server`).

---

## H. Configuration Anatomy

OpenVPN uses two related configuration formats: the server config (`/etc/openvpn/server/server.conf`) and the unified client profile (`/etc/openvpn/client/boaz.ovpn`).

### 1. Character-Level Grammar
| Character / Token | Syntax Role | Behavior & Common Pitfalls |
| :--- | :--- | :--- |
| `#` or `;` | Comment Delimiter | Everything from `#` or `;` at the start of a line (or after whitespace) to EOL is ignored. |
| Whitespace (` `, `\t`) | Token Separator | Separates directive name from arguments (e.g., `port 1194`). OpenVPN does **not** use `=`! Writing `port = 1194` is a syntax error. |
| `"..."` | Double Quotes | Groups an argument containing spaces into a single token. **Mandatory** for `push "route 10.0.1.0 255.255.255.0"` so the entire pushed directive is sent as one string. |
| `\` | Escape Character | Escapes quotes or backslashes inside quoted strings. |
| `:` | List Separator | Used inside `data-ciphers AES-256-GCM:AES-128-GCM:CHACHA20-POLY1305` to separate cipher preference order. |
| `<tag>...</tag>` | Inline Block Tags | XML-like delimiters (`<ca>...</ca>`, `<tls-crypt>...</tls-crypt>`) in `.ovpn` files that embed PEM data directly instead of referencing external file paths. |
| `/` | Path Separator | Absolute or relative to systemd's `WorkingDirectory=/etc/openvpn/server`. |

### 2. Semantic Level: Parser Lifecycle, Scope, Precedence & Security
- **Parser Lifecycle:** OpenVPN parses the config file sequentially top-to-bottom once at startup. If the same single-value directive appears twice, the **last** occurrence wins. Multi-value directives like `push "..."` accumulate into a push list.
- **CLI Precedence:** Command-line flags (`--verb 5`, `--port 1194`) always override directives in the config file.
- **Validation:** OpenVPN has no separate `--test` flag that skips opening keys, but running `sudo openvpn --config /etc/openvpn/server/server.conf --verb 3` manually (while the service is stopped) immediately prints any directive or file-path error.
- **Reload vs. Restart:** Sending `SIGHUP` (`systemctl reload openvpn-server@server`) restarts the TLS/TUN state machine; changing `port`, `proto`, or `dev` or dropping privileges (`user nobody`) requires a full `systemctl restart openvpn-server@server`.
- **Security:** `fw.key` and `ta.key` **must** be `0600 root:root`. `server.conf` should be `0640 root:root`.

### 3. Annotated Server Configuration: `/etc/openvpn/server/server.conf`

```ini
port 1194
proto udp
dev tun

topology subnet
server 10.0.10.0 255.255.255.0

ca /etc/openvpn/server/ca.crt
cert /etc/openvpn/server/fw.crt
key /etc/openvpn/server/fw.key
dh none
tls-crypt /etc/openvpn/server/ta.key

# Modern AEAD ciphers (OpenVPN 2.6)
data-ciphers AES-256-GCM:AES-128-GCM:CHACHA20-POLY1305
tls-version-min 1.2

# PAM authentication for system users (e.g., boaz)
plugin /usr/lib/x86_64-linux-gnu/openvpn/plugins/openvpn-plugin-auth-pam.so login
verify-client-cert none
username-as-common-name

# Push INT (vmbr3) & DMZ (vmbr4) routes and internal DNS
push "route 10.0.1.0 255.255.255.0"
push "route 10.0.2.0 255.255.255.0"
push "dhcp-option DNS 10.0.1.10"
push "dhcp-option DOMAIN nusantara.id"

keepalive 10 120
persist-key
persist-tun

status /var/log/openvpn/openvpn-status.log
log-append /var/log/openvpn/openvpn.log
verb 3
```

| Directive | Meaning & Behavior |
| :--- | :--- |
| `topology subnet` | Assigns each client a single IP in `10.0.10.0/24` (e.g., `10.0.10.2/24`, gateway `10.0.10.1`) rather than legacy `/30` point-to-point pairs. |
| `dh none` | Disables legacy FFDHE Diffie-Hellman parameters in favor of modern ECDHE (`secp384r1`/`prime256v1`). |
| `plugin ... login` | Authenticates clients against `/etc/pam.d/login`. |
| `verify-client-cert none` | Allows clients to connect with server-cert verification + PAM username/password without requiring per-user client X.509 certs. |
| `username-as-common-name` | Uses the authenticated PAM username (`boaz`) as the client's Common Name in logs and `openvpn-status.log`. |
| `push "route ..."` | Instructs the client OS to install routes to `10.0.1.0/24` (`vmbr3=INT`) and `10.0.2.0/24` (`vmbr4=DMZ`) via `tun0`. |

##### Directive-by-Directive Engineering Breakdown (`server.conf`)

1. **`port 1194` & `proto udp`**
   - **What it controls:** Listening transport protocol and socket port.
   - **Protocol mechanics:** OpenVPN defaults to UDP. Using UDP eliminates the "TCP-over-TCP meltdown" phenomenon, where packet loss in the encrypted stream triggers cascading retransmissions in both the tunnel TCP layer and the payload TCP connection, causing severe throughput collapse.

2. **`dev tun`**
   - **What it controls:** Creates a virtual Layer 3 (TUN) point-to-point network adapter.
   - **Contrast with `dev tap`:** `tun` operates purely at the IP layer (no Ethernet header overhead, no broadcast forwarding). `tap` creates a virtual Layer 2 Ethernet bridge (passes ARP and broadcasts, but introduces massive framing overhead). For enterprise subnet-to-subnet routing, `tun` is strictly required.

3. **`topology subnet` & `server 10.0.10.0 255.255.255.0`**
   - **What it controls:** Subnet IP allocation architecture for VPN clients.
   - **Operational meaning:** The VPN server assigns `10.0.10.1` to its own `tun0` interface and leases client addresses sequentially (`10.0.10.2`, `10.0.10.3`).
   - **Legacy comparison:** Older OpenVPN setups defaulted to `topology net30`, carving out artificial `/30` subnets (4 IPs each) per connected client, wasting addresses and confusing routing tables.

4. **`tls-crypt /etc/openvpn/server/ta.key`**
   - **What it controls:** Pre-shared cryptographic wrapper around the TLS control channel.
   - **Security mechanism:** Encrypts and HMAC-signs all TLS handshake packets. If an external scanner or DoS attacker probes port 1194, packets lacking a valid HMAC are dropped immediately in user space without allocating memory or invoking OpenSSL TLS handshake routines.

5. **`push "route 10.0.1.0 255.255.255.0"` & `push "route 10.0.2.0 255.255.255.0"`**
   - **What it controls:** Dynamic routing instruction delivered to the client during tunnel negotiation.
   - **Split-Tunnel Architecture:** Directs traffic for internal corporate subnets (INT `10.0.1.0/24` and DMZ `10.0.2.0/24`) through the `tun0` tunnel, while all client Internet traffic continues through the client's local physical default gateway.
   - **Syntax requirement:** The entire argument must be enclosed in double quotes so the push-list parser treats it as a single directive payload.

6. **`push "dhcp-option DNS 10.0.1.10"` & `push "dhcp-option DOMAIN nusantara.id"`**
   - **What it controls:** Injects company DNS nameservers and domain search suffixes into client network managers (`systemd-resolved` or `resolvconf`), allowing instant resolution of internal records like `int-mail.nusantara.id`.

7. **`persist-key` & `persist-tun`**
   - **What it controls:** State persistence across SIGUSR1 soft reconnects.
   - **Operational significance:** Prevents OpenVPN from re-opening the `/dev/net/tun` interface or re-reading private key files from disk when a connection resets, enabling OpenVPN to drop root privileges safely.

---

#### Meaningful Variations & Troubleshooting

- **Full-Tunnel Mode:** To route 100% of client Internet traffic through Nusantara firewall, replace split-tunnel routes with `push "redirect-gateway def1 bypass-dhcp"`.
- **Pre-flight Configuration Verification:** Test configuration validity before launching systemd:
  `sudo openvpn --config /etc/openvpn/server/server.conf --verb 3`

| Misconfiguration Pattern | Failure Type | Observable Error / Diagnostic Symptom | Root Cause & Exact Fix |
| :--- | :--- | :--- | :--- |
| Missing quotes on push route (`push route 10.0.1.0 ...`) | Syntax Parsing Error | Client ignores route; internal subnets unreachable over VPN. | Parameter split on whitespace. Fix: Enclose in double quotes: `push "route 10.0.1.0 255.255.255.0"`. |
| Protocol mismatch (`proto tcp` on server, `udp` on client) | Handshake Timeout | Client log: `TLS Error: TLS key negotiation failed to occur within 60 seconds`. | Mismatched transport protocol. Fix: Match `proto udp` on both server and client profiles. |
| Missing or mismatched `ta.key` | Cryptographic Drop | Server log: `Authenticate/Decrypt packet error: packet HMAC authentication failed`. | `tls-crypt` key does not match or client used `tls-auth`. Fix: Ensure exact `ta.key` is shared and configured with `tls-crypt` on both sides. |
| Inadequate key file permissions | Security Warning / Abort | `private key ... has group or others access; openvpn may refuse to start`. | Private key file world-readable. Fix: Restrict permissions: `chmod 600 /etc/openvpn/server/fw.key /etc/openvpn/server/ta.key`. |

---

## I. Guided Implementation

Perform all steps on **`fw.nusantara.id`**.

### Lesson 1: Install OpenVPN and Create Log/Client Directories
```bash
sudo apt-get update
sudo apt-get install -y openvpn
sudo mkdir -p /var/log/openvpn /etc/openvpn/client
```
*Mental Check:* Debian's `openvpn` package installs `/lib/systemd/system/openvpn-server@.service`, which expects server configs inside `/etc/openvpn/server/<name>.conf`.

### Lesson 2: Create System User `boaz` (If Not Already Present)
```bash
sudo useradd -m -s /bin/bash boaz
echo "boaz:Nusantara2026!" | sudo chpasswd
```
*(Because `openvpn-plugin-auth-pam.so login` invokes `/etc/pam.d/login`, `boaz` must have a valid `/etc/shadow` password and a valid shell listed in `/etc/shells`.)*

### Lesson 3: Stage Certificates and Generate `ta.key`
Copy your Nusantara Root CA cert (`ca.crt`) and the `fw.nusantara.id` server cert/key (`fw.crt`, `fw.key`) signed by Nusantara Root CA into `/etc/openvpn/server/`, then generate `ta.key`:
```bash
sudo openvpn --genkey secret /etc/openvpn/server/ta.key
sudo chmod 0600 /etc/openvpn/server/fw.key /etc/openvpn/server/ta.key
sudo chmod 0644 /etc/openvpn/server/ca.crt /etc/openvpn/server/fw.crt
```

### Lesson 4: Write `/etc/openvpn/server/server.conf` and Start the Service
Write `/etc/openvpn/server/server.conf` from **Section H**, then start and enable OpenVPN:
```bash
sudo systemctl enable --now openvpn-server@server
sudo systemctl status openvpn-server@server --no-pager
```

### Lesson 5: Generate the Client Profile (`/etc/openvpn/client/boaz.ovpn`)
Build a self-contained `.ovpn` profile embedding `ca.crt` and `ta.key`:
```bash
sudo bash -c 'cat > /etc/openvpn/client/boaz.ovpn <<EOF
client
dev tun
proto udp
remote 200.200.200.254 1194
resolv-retry infinite
nobind
persist-key
persist-tun
remote-cert-tls server
auth-user-pass
data-ciphers AES-256-GCM:AES-128-GCM:CHACHA20-POLY1305
verb 3

<ca>
$(cat /etc/openvpn/server/ca.crt)
</ca>

<tls-crypt>
$(cat /etc/openvpn/server/ta.key)
</tls-crypt>
EOF'
sudo chmod 0600 /etc/openvpn/client/boaz.ovpn
```

---

## J. Verification

### 1. Server Socket & `tun0` Interface on `fw`
```bash
sudo ss -ulnp | grep 1194
ip -4 addr show tun0
```
Expected: `udp UNCONN 0 0 0.0.0.0:1194` owned by `openvpn`, and `tun0` with `inet 10.0.10.1/24`.

### 2. Connect from a WAN Client Using `boaz.ovpn`
Copy `boaz.ovpn` to a WAN client (`200.200.200.x` on `vmbr2=WAN`) and connect:
```bash
sudo openvpn --config boaz.ovpn
```
Enter `boaz` and the PAM password when prompted. Look for `Initialization Sequence Completed`.

### 3. Verify Pushed Routes, DNS, and End-to-End Reachability
On the connected client:
```bash
ip -4 addr show tun0
ip route | grep 10.0.
dig @10.0.1.10 web-lb.nusantara.id +short
curl -sk -i https://10.0.2.10/ | grep -E "HTTP/|via-proxy|Hello from"
```
Expected: `tun0` has `10.0.10.2/24`, routes for `10.0.1.0/24` and `10.0.2.0/24` point via `tun0`, DNS returns `10.0.2.10`, and HTTPS returns `via-proxy: web-lb.nusantara.id` with alternating `Hello from web-01` / `web-02`.

### 4. Inspect Server Status Log on `fw`
```bash
sudo cat /var/log/openvpn/openvpn-status.log
```
Confirm `boaz` appears under `CLIENT_LIST` with virtual address `10.0.10.2`.

---

## K. Failure Injection

### Fault 1: Wrong `openvpn-plugin-auth-pam.so` Path or Wrong Password
1. **Inject:** Enter an incorrect password for `boaz` during client connection.
2. **Observe:** `/var/log/openvpn/openvpn.log` shows `PLUGIN_CALL: plugin function PLUGIN_AUTH_USER_PASS_VERIFY failed with status 1` and client receives `AUTH_FAILED`.
3. **Recover:** Reconnect with the correct password for `boaz`.

### Fault 2: Missing `nftables` `tun0` Forward Rule
1. **Inject:** Temporarily remove the `iifname $IF_VPN` rule from `fw`'s `forward` chain.
2. **Observe:** `boaz` connects and receives `10.0.10.2` (UDP `1194` `input` still works), but `curl https://10.0.2.10/` and `dig @10.0.1.10` time out.
3. **Recover:** Restore the `tun0` → `INT`/`DMZ` `forward` rule in `/etc/nftables.conf` and reload `nft`.

### Fault 3: Mismatched `tls-crypt` Key (`ta.key`)
1. **Inject:** Modify one character in `<tls-crypt>` inside `boaz.ovpn`.
2. **Observe:** Client hangs at `TLS Error: TLS key negotiation failed to occur within 60 seconds`; server logs `Authenticate/Decrypt packet error: packet HMAC authentication failed`.
3. **Recover:** Restore the exact `ta.key` block from `/etc/openvpn/server/ta.key`.

---

## L. Troubleshooting

1. **Daemon State:** `systemctl status openvpn-server@server` and `tail -n 40 /var/log/openvpn/openvpn.log`.
2. **UDP `1194` Reachability:** On `fw`, run `sudo tcpdump -ni eth0 udp port 1194` while the client connects to confirm packets arrive on `vmbr2=WAN` and aren't blocked upstream.
3. **PAM Test:** Verify `boaz` can authenticate locally (`su - boaz`) and check `/var/log/auth.log` for PAM errors.
4. **Routing & Firewall Isolation:** Run `sudo tcpdump -ni tun0` on `fw` to confirm decrypted client packets enter `tun0`, then check `vmbr3=INT`/`vmbr4=DMZ` interfaces to see if `nftables` forwards them.

---

## M. Knowledge Check

1. *(Level 1)* Why does OpenVPN use `dev tun` instead of `dev tap` for routed site/remote-access VPNs?
2. *(Level 2)* What is the difference between `remote-cert-tls server` in `boaz.ovpn` and `verify-client-cert none` in `server.conf`?
3. *(Level 3)* What security benefit does `tls-crypt` provide over plain TLS on UDP `1194`?
4. *(Level 4)* A client connects as `boaz`, gets `10.0.10.2`, and can ping `10.0.10.1`, but cannot reach `10.0.1.10` or `10.0.2.10`. List three distinct causes and how to isolate each.
5. *(Level 5)* Explain what happens at the Linux kernel level when OpenVPN writes a decrypted IP packet to `/dev/net/tun`.

---

## N. Practical Challenge

1. Create a second system user `auditor` on `fw` with a restricted shell (`/usr/sbin/nologin`)—test whether `openvpn-plugin-auth-pam.so login` allows or denies `/usr/sbin/nologin` (hint: check `/etc/pam.d/login` for `pam_shells.so`!).
2. Configure a client-config-dir (`client-config-dir /etc/openvpn/ccd`) so `boaz` always receives static VPN IP `10.0.10.50`.

---

## O. Acceptance Criteria

- [ ] `openvpn-server@server.service` is active and enabled on `fw.nusantara.id`.
- [ ] `tun0` is up with `10.0.10.1/24` and OpenVPN listens on `UDP 1194`.
- [ ] Server certificate is signed by Nusantara Root CA.
- [ ] User `boaz` authenticates via PAM (`openvpn-plugin-auth-pam.so`) using `/etc/openvpn/client/boaz.ovpn`.
- [ ] Connected client receives pushed routes `10.0.1.0/24` and `10.0.2.0/24` plus DNS `10.0.1.10`.
- [ ] Connected client resolves `web-lb.nusantara.id` via `10.0.1.10` and receives `Hello from web-01`/`web-02` with `via-proxy: web-lb.nusantara.id` from `https://10.0.2.10/`.

---

## P. Further Reading

- OpenVPN 2.6 Reference Manual: <https://build.openvpn.net/man/openvpn-2.6/openvpn.8.html>
- Linux Kernel TUN/TAP Documentation: <https://docs.kernel.org/networking/tuntap.html>
- Debian Wiki — OpenVPN: <https://wiki.debian.org/OpenVPN>
- Linux `man-pages`: `pam(7)`, `ss(8)`, `tcpdump(8)`
