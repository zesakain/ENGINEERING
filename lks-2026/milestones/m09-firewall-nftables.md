# Milestone 09: Perimeter Firewall & NAT with `nftables` (`fw`)

**Track:** LKS 2026 Linear Engineering Learning Path  
**Primary OS:** Debian 12 (Bookworm)  
**Target Host:** `fw.nusantara.id` (`INT 10.0.1.254`, `DMZ 10.0.2.254`, `WAN 200.200.200.254`, `MGMT 172.20.0.12`)  
**Prerequisites:** Milestones 01–08 (IP forwarding, zone addressing, DNS `10.0.1.10`, HAProxy `10.0.2.10`)

---

## A. Learning Objective

By the end of this milestone, you will be able to:

1. Architect and implement a stateful multi-zone perimeter firewall on `fw.nusantara.id` using **nftables** (`inet` and `ip` families).
2. Enforce a **default-deny (`policy drop`)** security posture on the `forward` chain while preserving stateful return traffic (`ct state established,related`).
3. Configure outbound **masquerade** (Source NAT) for `INT` (`10.0.1.0/24`) and `DMZ` (`10.0.2.0/24`) toward `WAN` (`200.200.200.254`).
4. Implement **DNAT port forwarding** from `WAN` for HTTP/HTTPS (`TCP 80, 443` → `10.0.2.10`) and DNS (`TCP/UDP 53` → `10.0.1.10`), including the corresponding `forward` allow rules.
5. Permit **VPN** (`10.0.10.0/24` via `tun0`) access into `INT` and `DMZ`, and guarantee **MGMT TCP `9000`** preservation across all servers so out-of-band management/agents are never severed.

---

## B. Prerequisites

| Requirement | Verification Command | Expected State |
| :--- | :--- | :--- |
| IPv4 forwarding enabled | `sysctl net.ipv4.ip_forward` | `net.ipv4.ip_forward = 1` |
| Four NICs addressed | `ip -4 -br addr show` | `WAN 200.200.200.254`, `INT 10.0.1.254`, `DMZ 10.0.2.254`, `MGMT 172.20.0.12` |
| No conflicting `iptables` rules | `sudo iptables -L -n` | Empty or `iptables-nft` unused |
| `nftables` installed | `nft --version` | `nftables v1.0.6` (Debian 12) |
| Upstream services running | `curl -skI https://10.0.2.10/; dig @10.0.1.10 nusantara.id` | HAProxy (`10.0.2.10`) and DNS (`10.0.1.10`) reachable from `fw` |

---

## C. Topology & Addressing Scope

`fw.nusantara.id` is the central L3 router and security boundary connecting four physical/virtual interfaces plus the `tun0` VPN interface (configured in Milestone 10).

| Zone | Interface Variable (Example) | Subnet | `fw` IPv4 | Key Hosts |
| :--- | :--- | :--- | :--- | :--- |
| **WAN** | `IF_WAN` (e.g., `eth0` / `ens3`) | `200.200.200.0/24` | `200.200.200.254` | External / WAN clients |
| **INT** | `IF_INT` (e.g., `eth1` / `ens4`) | `10.0.1.0/24` | `10.0.1.254` | `dns` (`10.0.1.10`), internal hosts |
| **DMZ** | `IF_DMZ` (e.g., `eth2` / `ens5`) | `10.0.2.0/24` | `10.0.2.254` | `web-lb` (`10.0.2.10`), `web-01` (`10.0.2.11`), `web-02` (`10.0.2.12`) |
| **MGMT** | `IF_MGMT` (e.g., `eth3` / `ens6`) | `172.20.0.0/24` | `172.20.0.12` | Lab orchestration / TCP `9000` across all servers |
| **VPN** | `IF_VPN` (`tun0`) | `10.0.10.0/24` | `10.0.10.1` | OpenVPN road-warrior clients (`boaz`) |

---

## D. Architecture & Design Reasoning

### Netfilter Hook Traversal Overview
Understanding the order in which Linux Netfilter hooks fire is essential because **DNAT happens in `prerouting` (before routing)**, whereas **filtering happens in `forward` (after routing)**, and **SNAT/Masquerade happens in `postrouting` (after routing)**.

```mermaid
flowchart LR
    RX["Packet Ingress"] --> PRE["ip nat prerouting<br/>(priority dstnat / -100)<br/>DNAT rewrites dst IP"]
    PRE --> ROUTE{"Routing Decision<br/>(dst IP == local?)"}
    ROUTE -->|"Yes (for fw)"| IN["inet filter input<br/>(priority filter / 0)"]
    IN --> LOCAL["Local Process<br/>(OpenVPN, SSH, MGMT:9000)"]
    LOCAL --> OUT["inet filter output<br/>(priority filter / 0)"]
    OUT --> POST
    ROUTE -->|"No (transit)"| FWD["inet filter forward<br/>(policy drop; sees DNAT'd dst IP)"]
    FWD --> POST["ip nat postrouting<br/>(priority srcnat / 100)<br/>Masquerade rewrites src IP"]
    POST --> TX["Packet Egress"]
```

### Policy-by-Policy Packet-Flow Diagrams

#### Policy 1: Forward Default-Deny & Stateful Return Path
Every transit packet not explicitly matched by an `accept` rule is dropped by `policy drop`. Return packets for allowed flows are accepted early via `ct state established,related`.

```mermaid
flowchart TD
    P["Transit Packet enters inet filter forward"] --> CT{"ct state?"}
    CT -->|"established, related"| ACC1["ACCEPT (Stateful Return)"]
    CT -->|"invalid"| DRP1["DROP"]
    CT -->|"new / untracked"| RULES{"Matches Explicit Policy?"}
    RULES -->|"Yes"| ACC2["ACCEPT (Creates conntrack entry)"]
    RULES -->|"No"| DRP2["DROP (Default Policy)"]
```

#### Policy 2: INT & DMZ Egress to WAN + Masquerade
Internal (`10.0.1.0/24`) and DMZ (`10.0.2.0/24`) hosts initiate outbound connections to `WAN`. `forward` permits the transit, and `postrouting` masquerades the private RFC 1918 source IP to `200.200.200.254`.

```mermaid
flowchart LR
    SRC["INT (10.0.1.x) or DMZ (10.0.2.x)"] -->|"iifname {IF_INT, IF_DMZ}"| FWD["forward: oifname IF_WAN -> ACCEPT"]
    FWD --> POST["postrouting: oifname IF_WAN -> masquerade<br/>src rewritten to 200.200.200.254"]
    POST --> WAN["WAN Target (200.200.200.y)"]
```

#### Policy 3: WAN Ingress DNAT (`80/443 -> 10.0.2.10`, `53 -> 10.0.1.10`)
Because DNAT occurs in `prerouting`, the `forward` chain sees the **translated** destination IP (`10.0.2.10` or `10.0.1.10`) rather than `200.200.200.254`.

```mermaid
flowchart LR
    EXT["WAN Client"] -->|"dst 200.200.200.254:80,443"| PRE1["prerouting: dnat to 10.0.2.10"]
    EXT -->|"dst 200.200.200.254:53 (tcp/udp)"| PRE2["prerouting: dnat to 10.0.1.10"]
    PRE1 --> FWD1["forward: iifname IF_WAN oifname IF_DMZ<br/>ip daddr 10.0.2.10 tcp dport {80,443} -> ACCEPT"]
    PRE2 --> FWD2["forward: iifname IF_WAN oifname IF_INT<br/>ip daddr 10.0.1.10 th dport 53 -> ACCEPT"]
    FWD1 --> LB["web-lb (10.0.2.10)"]
    FWD2 --> DNS["dns (10.0.1.10)"]
```

#### Policy 4: VPN (`10.0.10.0/24` / `tun0`) to INT & DMZ
OpenVPN clients terminate on `fw` (`tun0`), enter routing, and traverse `forward` to `INT` and `DMZ` without NAT (routing preserves `10.0.10.x` source visibility).

```mermaid
flowchart LR
    VPN["VPN Client (10.0.10.x on tun0)"] -->|"iifname tun0 ip saddr 10.0.10.0/24"| FWD["forward: oifname {IF_INT, IF_DMZ} -> ACCEPT"]
    FWD --> INT["INT (10.0.1.0/24)"]
    FWD --> DMZ["DMZ (10.0.2.0/24)"]
```

#### Policy 5: MGMT (`172.20.0.0/24`) TCP `9000` Preservation Across All Servers
Lab orchestration, grading, or monitoring agents communicate over TCP port `9000` on the `MGMT` network (`172.20.0.0/24`). `fw` must permit TCP `9000` on `input`, `output`, and `forward` for `IF_MGMT` so management traffic is never dropped.

```mermaid
flowchart LR
    MGMT["MGMT Network (172.20.0.0/24)"] -->|"tcp dport 9000 on IF_MGMT"| IN["input / output: ACCEPT"]
    MGMT -->|"iifname IF_MGMT / oifname IF_MGMT<br/>tcp dport 9000"| FWD["forward: ACCEPT"]
    FWD --> SRV["All Nusantara Servers"]
```

---

## E. Protocol & Kernel Mechanics

1. **`nf_tables` Kernel Subsystem:** Unlike legacy `iptables` (which replaced the entire ruleset blob on every change), `nftables` compiles rules into a lightweight bytecode VM inside the Linux kernel (`nf_tables.ko`) and supports atomic table/chain replacement via netlink (`nft -f`).
2. **Connection Tracking (`nf_conntrack`):** Stateful inspection (`ct state`) relies on `nf_conntrack`, which hashes 5-tuples `(proto, src_ip, src_port, dst_ip, dst_port)` into a kernel state table (`NEW`, `ESTABLISHED`, `RELATED`, `INVALID`). NAT (`dnat`, `masquerade`) also depends on `nf_conntrack`: only the **first** packet of a flow (`NEW`) evaluates the `nat` table; subsequent packets in the same flow are automatically translated by `conntrack`!
3. **`ct status dnat` Shortcut:** In `nftables`, `ct status dnat accept` in `forward` can match any packet that was already DNAT'd in `prerouting`, or you can write explicit `(iifname, oifname, ip daddr, dport)` rules for stricter defense-in-depth (used below).

---

## F. Package, Service, and File Layout

| Path / Unit | Purpose | Owner / Mode |
| :--- | :--- | :--- |
| `/usr/sbin/nft` | `nftables` CLI and ruleset compiler | `root:root` `0755` |
| `/lib/systemd/system/nftables.service` | Loads `/etc/nftables.conf` at boot (`ExecStart=/usr/sbin/nft -f /etc/nftables.conf`) | `root:root` `0644` |
| `/etc/nftables.conf` | Persistent declarative firewall & NAT ruleset | `root:root` `0644` |
| `/etc/sysctl.d/99-nusantara-router.conf` | Persistent `net.ipv4.ip_forward = 1` | `root:root` `0644` |

---

## G. Command Anatomy

### 1. `sudo nft -c -f /etc/nftables.conf`
- `nft`: `nftables` user-space control utility.
- `-c` (`--check`): **Dry-run** mode. Parses `/etc/nftables.conf`, validates syntax and interface/table references, and exits `0` or `1` without touching kernel netfilter state.
- `-f /etc/nftables.conf`: Reads ruleset from the specified file.

### 2. `sudo nft -f /etc/nftables.conf`
- Atomically loads `/etc/nftables.conf` into the kernel. Because the file begins with `flush ruleset`, old and new rules are swapped in a single atomic kernel transaction.

### 3. `sudo nft list ruleset`
- Queries the kernel via netlink and prints all active tables, chains, sets, and rules (add `-a` to display rule **handles** for targeted deletion/insertion).

### 4. `sudo conntrack -L` (from `conntrack` package)
- Lists live entries in `nf_conntrack`, showing original tuple, reply tuple (including NAT translations), and connection state.

---

## H. Configuration Anatomy

### `/etc/nftables.conf`

> **Important:** Run `ip -br link` on `fw.nusantara.id` and set the `define IF_*` variables at the top of `/etc/nftables.conf` to match your actual NIC names!

```nft
#!/usr/sbin/nft -f

flush ruleset

# --- Interface Definitions (adjust to match `ip -br link` on fw) ---
define IF_WAN  = "eth0"
define IF_INT  = "eth1"
define IF_DMZ  = "eth2"
define IF_MGMT = "eth3"
define IF_VPN  = "tun0"

table inet filter {
    chain input {
        type filter hook input priority filter; policy drop;

        iif "lo" accept
        ct state invalid drop
        ct state established,related accept

        # ICMP for diagnostics
        ip protocol icmp icmp type { echo-request, destination-unreachable, time-exceeded } accept

        # Preserve MGMT TCP 9000 & SSH
        iifname $IF_MGMT tcp dport { 22, 9000 } accept
        iifname $IF_INT tcp dport 22 accept

        # OpenVPN server (Milestone 10) on WAN
        iifname $IF_WAN udp dport 1194 accept
    }

    chain forward {
        type filter hook forward priority filter; policy drop;

        ct state invalid drop
        ct state established,related accept

        # Preserve MGMT TCP 9000 across all servers
        iifname $IF_MGMT tcp dport 9000 accept
        oifname $IF_MGMT tcp dport 9000 accept

        # Policy: Allow INT & DMZ to WAN
        iifname { $IF_INT, $IF_DMZ } oifname $IF_WAN accept

        # Policy: Allow WAN DNAT to DMZ (web-lb 80, 443) and INT (dns 53)
        iifname $IF_WAN oifname $IF_DMZ ip daddr 10.0.2.10 tcp dport { 80, 443 } accept
        iifname $IF_WAN oifname $IF_INT ip daddr 10.0.1.10 meta l4proto { tcp, udp } th dport 53 accept

        # Policy: Allow VPN (tun0 / 10.0.10.0/24) to INT & DMZ
        iifname $IF_VPN ip saddr 10.0.10.0/24 oifname { $IF_INT, $IF_DMZ } accept

        # Optional: Allow INT to DMZ (HTTP/HTTPS) for internal clients
        iifname $IF_INT oifname $IF_DMZ ip daddr 10.0.2.10 tcp dport { 80, 443 } accept
    }

    chain output {
        type filter hook output priority filter; policy accept;
    }
}

table ip nat {
    chain prerouting {
        type nat hook prerouting priority dstnat; policy accept;

        # DNAT WAN TCP 80 & 443 -> web-lb (10.0.2.10)
        iifname $IF_WAN tcp dport { 80, 443 } dnat to 10.0.2.10

        # DNAT WAN TCP/UDP 53 -> dns (10.0.1.10)
        iifname $IF_WAN meta l4proto { tcp, udp } th dport 53 dnat to 10.0.1.10
    }

    chain postrouting {
        type nat hook postrouting priority srcnat; policy accept;

        # Masquerade INT & DMZ outbound to WAN
        iifname { $IF_INT, $IF_DMZ } oifname $IF_WAN masquerade
    }
}
```

| Construct | Meaning & Behavior |
| :--- | :--- |
| `define IF_WAN = "eth0"` | Preprocessor variable substituted at parse time. |
| `table inet filter` | Dual-stack (`IPv4` + `IPv6`) filter table. |
| `policy drop;` | Default verdict if a packet reaches the end of the chain without matching a terminal statement (`accept`/`drop`/`reject`). |
| `meta l4proto { tcp, udp } th dport 53` | Transport-header (`th`) port match across both TCP and UDP in a single rule. |
| `table ip nat` | IPv4 NAT table containing `prerouting` (`dstnat` = `-100`) and `postrouting` (`srcnat` = `100`). |
| `iifname` vs `iif` | `iifname` matches interface name string dynamically (required for `tun0`, which may not exist at boot); `iif` resolves interface index at load time. |

---

## I. Guided Implementation

Perform all steps on **`fw.nusantara.id`**.

### Lesson 1: Install `nftables` and `conntrack`
```bash
sudo apt-get update
sudo apt-get install -y nftables conntrack tcpdump
```

### Lesson 2: Verify Interface Names and Enable IPv4 Forwarding
Identify which interface holds each IP:
```bash
ip -4 -br addr show
```
Ensure IPv4 forwarding is persistent:
```bash
echo "net.ipv4.ip_forward = 1" | sudo tee /etc/sysctl.d/99-nusantara-router.conf
sudo sysctl -p /etc/sysctl.d/99-nusantara-router.conf
```

### Lesson 3: Author `/etc/nftables.conf`
Write `/etc/nftables.conf` from **Section H**, updating `IF_WAN`, `IF_INT`, `IF_DMZ`, and `IF_MGMT` to match your `ip -4 -br addr show` output.

### Lesson 4: Dry-Run, Load, and Enable at Boot
```bash
sudo nft -c -f /etc/nftables.conf
sudo nft -f /etc/nftables.conf
sudo systemctl enable --now nftables
```

---

## J. Verification

### 1. Inspect Active Ruleset
```bash
sudo nft list ruleset
```

### 2. Verify MGMT TCP `9000` Preservation
From a MGMT host (or `fw` via MGMT), verify TCP `9000` is reachable and not dropped by `input` or `forward`.

### 3. Verify INT & DMZ → WAN Masquerade
From an INT or DMZ host (e.g., `web-01`), send traffic toward a WAN IP (`200.200.200.1`), and capture on `fw`'s `IF_WAN` with `tcpdump`:
```bash
sudo tcpdump -i eth0 -n -c 4
```
Confirm the source IP on the wire is `200.200.200.254` (masqueraded), not `10.0.2.11`.

### 4. Verify WAN DNAT Port Forwarding (`80`, `443`, `53`)
From a WAN host (`200.200.200.x`):
```bash
curl -I http://200.200.200.254/
curl -sk -i https://200.200.200.254/ | grep -E "HTTP/|via-proxy|Hello from"
dig @200.200.200.254 web-lb.nusantara.id +short
dig +tcp @200.200.200.254 web-lb.nusantara.id +short
```
Expected: HTTP redirects to HTTPS, HTTPS returns `via-proxy: web-lb.nusantara.id` and `Hello from web-01`/`web-02`, and DNS resolves `10.0.2.10` over both UDP and TCP.

### 5. Verify Default Deny on `forward`
From a WAN host, attempt to connect directly to `200.200.200.254:8080` or `10.0.2.11:8080` (routed via `fw`): it must time out / be dropped.

---

## K. Failure Injection

### Fault 1: DNAT Without Matching `forward` Rule
1. **Inject:** Comment out `iifname $IF_WAN oifname $IF_DMZ ip daddr 10.0.2.10 tcp dport { 80, 443 } accept` and reload `nft`.
2. **Observe:** `curl -sk https://200.200.200.254/` hangs/times out. `tcpdump` on `IF_WAN` shows incoming `SYN`, while `tcpdump` on `IF_DMZ` shows **nothing** (dropped in `forward` after `prerouting` DNAT).
3. **Recover:** Uncomment the `forward` rule, run `nft -c -f /etc/nftables.conf && nft -f /etc/nftables.conf`.

### Fault 2: Missing `masquerade` on `postrouting`
1. **Inject:** Comment out `masquerade` in `postrouting` and reload `nft`.
2. **Observe:** Outbound traffic from `10.0.1.x` leaves `IF_WAN` with private source `10.0.1.x`; WAN hosts cannot route replies back.
3. **Recover:** Restore `masquerade` and reload.

---

## L. Troubleshooting

1. **Check IP Forwarding:** `sysctl net.ipv4.ip_forward` (must be `1`).
2. **Check Syntax & Active Rules:** `sudo nft -c -f /etc/nftables.conf` and `sudo nft list ruleset`.
3. **Add Temporary Counter/Log Rules:** Add `log prefix "NFT-DROP: " counter` right before the end of `forward` to see exact `IN=`, `OUT=`, `SRC=`, `DST=`, `DPT=` in `dmesg` / `journalctl -k`.
4. **Dual-Interface `tcpdump`:** Run `tcpdump -ni <IF_WAN>` and `tcpdump -ni <IF_DMZ>` simultaneously to prove whether packets enter `fw`, get DNAT'd, and exit `fw`.
5. **Inspect `conntrack`:** `sudo conntrack -L | grep 200.200.200.254` to verify NAT translation pairs.

---

## M. Knowledge Check

1. *(Level 1)* Why is `iifname` preferred over `iif` for `tun0` in `/etc/nftables.conf`?
2. *(Level 2)* In which Netfilter hook does DNAT occur, and what destination IP does the `forward` chain see for a DNAT'd packet?
3. *(Level 3)* Why is `ct state established,related accept` placed at the top of `input` and `forward`?
4. *(Level 4)* A WAN client queries `dig @200.200.200.254 nusantara.id`, and `tcpdump` on `IF_INT` shows the query reaching `10.0.1.10`, but no reply returns to the WAN client. What are the two most likely causes?
5. *(Level 5)* Explain why `nft -f /etc/nftables.conf` with `flush ruleset` does not drop existing TCP connections on reload.

---

## N. Practical Challenge

1. Add explicit `counter` statements to every `accept` rule in `chain forward` and a `counter log prefix "FWD-DROP: "` rule as the last rule of `chain forward`.
2. Reload `nftables`, send one HTTPS request from WAN and one blocked port `2222` probe from WAN, then run `sudo nft list chain inet filter forward` to prove packet/byte counters incremented on the exact expected rules.

---

## O. Acceptance Criteria

- [ ] `net.ipv4.ip_forward = 1` is active and persistent.
- [ ] `inet filter forward` has `policy drop`.
- [ ] `INT` and `DMZ` can reach `WAN` and are masqueraded to `200.200.200.254`.
- [ ] WAN TCP `80`/`443` forwards to `10.0.2.10` (`web-lb`) and WAN TCP/UDP `53` forwards to `10.0.1.10` (`dns`).
- [ ] VPN (`10.0.10.0/24` on `tun0`) is permitted to `INT` and `DMZ`.
- [ ] TCP `9000` on `MGMT` is preserved across `input` and `forward`.
- [ ] `nftables.service` is enabled and `sudo nft -c -f /etc/nftables.conf` exits `0`.

---

## P. Further Reading

- nftables Official Wiki: <https://wiki.nftables.org/>
- Netfilter Packet Flow Diagram & Hook Priorities: <https://wiki.nftables.org/wiki-nftables/index.php/Netfilter_hooks>
- Linux `man-pages`: `nft(8)`, `conntrack(8)`, `sysctl.conf(5)`
