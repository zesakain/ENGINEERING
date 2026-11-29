# Milestone 10: OpenVPN Remote Access VPN (`fw`)

**Track:** LKS 2026 Linear Engineering Learning Path  
**Primary OS:** Debian 12 (Bookworm)  
**Target Host:** `fw.nusantara.id` (`WAN 200.200.200.254`, `VPN 10.0.10.0/24`)  
**Prerequisites:** Milestone 09 (`nftables` allowing UDP `1194` on `input` and `tun0` → `INT`/`DMZ` on `forward`), Nusantara Root CA

---

## A. Learning Objective

By the end of this milestone, you will be able to:

1. Deploy an **OpenVPN** server in L3 routed **TUN** mode (`dev tun`) listening on **UDP `1194`** on `fw.nusantara.id`.
2. Configure the VPN tunnel subnet `10.0.10.0/24` using a server certificate signed by the **Nusantara Root CA** and `tls-crypt` control-channel hardening.
3. Integrate Linux **PAM** authentication (`openvpn-plugin-auth-pam.so`) so system user `boaz` authenticates with their Linux account credentials.
4. Push split-tunnel routes for `INT` (`10.0.1.0/24`) and `DMZ` (`10.0.2.0/24`) plus internal DNS (`10.0.1.10`) to connected clients.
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

Remote client `boaz` on the WAN (`200.200.200.x`) establishes an encrypted UDP `1194` tunnel to `fw.nusantara.id` (`200.200.200.254`). Once authenticated, `fw` assigns `boaz` an IP from `10.0.10.0/24` (e.g., `10.0.10.2`) on `tun0` and pushes routes to `INT` and `DMZ`.

```mermaid
flowchart LR
    BOAZ["Client: boaz<br/>WAN 200.200.200.x<br/>tun0: 10.0.10.2"] <-->|"Encrypted UDP :1194<br/>(TLS + PAM Auth)"| FW["fw.nusantara.id<br/>WAN: 200.200.200.254<br/>tun0: 10.0.10.1"]
    FW -->|"10.0.10.0/24 -> 10.0.1.0/24"| INT["INT (10.0.1.0/24)<br/>dns: 10.0.1.10"]
    FW -->|"10.0.10.0/24 -> 10.0.2.0/24"| DMZ["DMZ (10.0.2.0/24)<br/>web-lb: 10.0.2.10"]
```

---

## D. Architecture & Design Reasoning

### Why `dev tun` (L3 Routed) Instead of `dev tap` (L2 Bridged)?
- **Scalability & Broadcast Isolation:** `tun` carries pure IP packets, avoiding ARP/broadcast chatter over the WAN tunnel.
- **Explicit Firewalling:** `fw.nusantara.id` enforces `nftables` L3/L4 policies on `tun0` → `INT`/`DMZ`.

### Why Split Tunneling (`push "route ..."`)?
Instead of forcing all client internet traffic through `fw` (`redirect-gateway`), pushing only `10.0.1.0/24` and `10.0.2.0/24` ensures only corporate traffic traverses the VPN while preserving client WAN reachability. Pushing `dhcp-option DNS 10.0.1.10` lets `boaz` resolve `*.nusantara.id` internal records.

### Why PAM Authentication (`openvpn-plugin-auth-pam.so`)?
In this milestone, `boaz` authenticates using their Linux account on `fw.nusantara.id`. Combining `plugin .../openvpn-plugin-auth-pam.so login` with `verify-client-cert none` and `username-as-common-name` verifies the server's identity via the Nusantara Root CA while authenticating the user via PAM (`pam_unix.so`).

---

## E. Protocol & Kernel Mechanics

1. **Control Channel (TLS over UDP `1194`):** OpenVPN wraps a TLS 1.2/1.3 handshake inside its own reliable UDP framing layer (`P_CONTROL_HARD_RESET_CLIENT_V2`, `P_CONTROL_V1`). With `tls-crypt`, every control packet is encrypted and authenticated with a pre-shared 2048-bit static key (`ta.key`), dropping unauthenticated UDP scanners before TLS even begins.
2. **PAM Verification:** When the client sends `PUSH_REQUEST` credentials (`boaz` + password), OpenVPN invokes `openvpn-plugin-auth-pam.so`, which forks a helper process to call `pam_authenticate()` against `/etc/pam.d/login` (reading `/etc/shadow`).
3. **TUN Interface (`tun0`):** OpenVPN opens `/dev/net/tun` with `IFF_TUN | IFF_NO_PI`, creating `tun0` (`10.0.10.1/24` in `topology subnet`). Incoming packets from `boaz` are decrypted in user space, written to `/dev/net/tun`, injected into the kernel network stack as ingress on `tun0`, evaluated by `nftables` `forward`, and routed to `INT` or `DMZ`.
4. **Data Channel Offload / Cipher:** OpenVPN 2.6 on Debian 12 negotiates `AES-256-GCM` or `CHACHA20-POLY1305` via `data-ciphers`.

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

### 1. `sudo openvpn --genkey secret /etc/openvpn/server/ta.key`
- `openvpn`: OpenVPN binary.
- `--genkey secret <file>`: Generates a 2048-bit random OpenVPN static key used by `tls-crypt` to encrypt and HMAC-authenticate control-channel packets.

### 2. `sudo systemctl enable --now openvpn-server@server`
- `systemctl`: Systemd control utility.
- `openvpn-server@server`: Instantiates the `openvpn-server@.service` template with instance name `%i = server`, which reads `/etc/openvpn/server/server.conf` and sets working directory to `/etc/openvpn/server`.

### 3. `sudo openvpn --config /etc/openvpn/client/boaz.ovpn`
- Runs OpenVPN in client mode (on a WAN client machine), parsing the unified `.ovpn` profile (with inline `<ca>` and `<tls-crypt>` blocks) and prompting for `boaz`'s username and PAM password.

---

## H. Configuration Anatomy

### Server Configuration: `/etc/openvpn/server/server.conf`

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

# Push INT & DMZ routes and internal DNS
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
| `push "route ..."` | Instructs the client OS to install routes to `10.0.1.0/24` and `10.0.2.0/24` via `tun0`. |

---

## I. Guided Implementation

Perform all steps on **`fw.nusantara.id`**.

### Lesson 1: Install OpenVPN and Create Log/Client Directories
```bash
sudo apt-get update
sudo apt-get install -y openvpn
sudo mkdir -p /var/log/openvpn /etc/openvpn/client
```

### Lesson 2: Create System User `boaz` (If Not Already Present)
```bash
sudo useradd -m -s /bin/bash boaz
echo "boaz:Nusantara2026!" | sudo chpasswd
```
*(Use a strong password in production; `chpasswd` sets the PAM password.)*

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
Copy `boaz.ovpn` to a WAN client (`200.200.200.x`) and connect:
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
2. **UDP `1194` Reachability:** On `fw`, run `sudo tcpdump -ni eth0 udp port 1194` while the client connects to confirm packets arrive and aren't blocked upstream.
3. **PAM Test:** Verify `boaz` can authenticate locally (`su - boaz`) and check `/var/log/auth.log` for PAM errors.
4. **Routing & Firewall Isolation:** Run `sudo tcpdump -ni tun0` on `fw` to confirm decrypted client packets enter `tun0`, then check `IF_INT`/`IF_DMZ` to see if `nftables` forwards them.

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
