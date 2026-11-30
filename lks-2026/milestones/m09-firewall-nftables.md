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

`fw.nusantara.id` is the central L3 router and security boundary connecting four Proxmox bridge interfaces (`vmbr1`–`vmbr4`) plus the `tun0` VPN interface (configured in Milestone 10).

| Zone | Proxmox Bridge | Interface Variable (Example) | Subnet | `fw` IPv4 | Key Hosts |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **MGMT** | `vmbr1` | `IF_MGMT` (e.g., `eth3` / `ens6`) | `172.20.0.0/24` | `172.20.0.12` | Lab orchestration / TCP `9000` across all servers |
| **WAN** | `vmbr2` | `IF_WAN` (e.g., `eth0` / `ens3`) | `200.200.200.0/24` | `200.200.200.254` | External / WAN clients |
| **INT** | `vmbr3` | `IF_INT` (e.g., `eth1` / `ens4`) | `10.0.1.0/24` | `10.0.1.254` | `dns` (`10.0.1.10`), internal hosts |
| **DMZ** | `vmbr4` | `IF_DMZ` (e.g., `eth2` / `ens5`) | `10.0.2.0/24` | `10.0.2.254` | `web-lb` (`10.0.2.10`), `web-01` (`10.0.2.11`), `web-02` (`10.0.2.12`) |
| **VPN** | — | `IF_VPN` (`tun0`) | `10.0.10.0/24` | `10.0.10.1` | OpenVPN road-warrior clients (`boaz`) |

---

## D. Architecture & Design Reasoning

### Progressive Mental Model
1. **Level 1 — Intuitive Analogy (Security Guard + Mailroom Address Stamper)**: Imagine `fw` as a building with a front desk (`prerouting` DNAT) that re-addresses incoming mail from `200.200.200.254:443` to `10.0.2.10:443`, a security guard (`forward`) who checks if the destination is allowed, and an outgoing mailroom (`postrouting` masquerade) that stamps the building's public return address (`200.200.200.254`) on outbound letters.
2. **Level 2 — Netfilter Hook Pipeline**: Packets never skip hooks. Transit traffic traverses `prerouting` (priority `-100`) → **Kernel Routing Decision** → `forward` (priority `0`) → `postrouting` (priority `100`). Because routing happens *after* `prerouting`, `forward` always sees the **post-DNAT** destination IP (`10.0.2.10`, not `200.200.200.254`).
3. **Level 3 — `nf_tables` Bytecode VM + `nf_conntrack`**: Rules in `/etc/nftables.conf` compile into kernel bytecode evaluated per packet. `nf_conntrack` tracks 5-tuples in a hash table so `nat` only runs on the **first (`NEW`)** packet of a flow, and `ct state established,related accept` fast-paths all return packets.

### Engineering Trade-Offs
| Decision Axis | Option A | Option B | LKS 2026 Engineering Choice |
| :--- | :--- | :--- | :--- |
| **Stateful vs. Stateless Filtering** | **Stateful (`ct state established,related`)**: Tracks connections in `nf_conntrack`; automatically permits valid return traffic without exposing ephemeral ports (`1024–65535`). | **Stateless (`notrack`)**: Zero `conntrack` memory/CPU overhead at extreme PPS, but requires manual bidirectional rules and cannot perform NAT. | **Stateful (`inet filter` + `nf_conntrack`)** — required for NAT and clean default-deny `forward` policies. |
| **SNAT vs. `masquerade`** | **`snat to 200.200.200.254`**: Static source IP rewrite; slightly faster and preserves `conntrack` entries across link flaps. | **`masquerade`**: Dynamically reads the egress interface's primary IP; portable across DHCP/lab topologies and auto-purges stale flows on IP change. | **`masquerade`** on `oifname $IF_WAN` for portability across student `fw` VMs. |
| **`nftables` vs. Legacy `iptables`** | **`nftables` (`inet` family)**: Dual-stack `IPv4+IPv6` tables, inline sets `{ 80, 443 }`, atomic `flush ruleset` swaps. | **`iptables` / `ip6tables`**: Separate tools for v4/v6, linear rule chains, non-atomic reloads. | **`nftables`** — Debian 12 native backend. |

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

The two primary commands in this milestone (`nft` and `conntrack`) are analyzed below using the **10-part Command Pedagogy (A–J)**.

### 1. `nft`

#### A. Problem & Motivation
Modifying a live perimeter firewall without dry-run validation risks locking out SSH, severing MGMT TCP `9000`, or leaving a half-applied ruleset between `flush` and `add`. You need a single netlink tool that validates `/etc/nftables.conf` offline (`-c`), commits the entire ruleset atomically (`-f`), and inspects live kernel tables and packet counters (`list ruleset`).

#### B. Command Identity
- **Binary**: `/usr/sbin/nft` (package `nftables` on Debian 12 and RHEL 9).
- **Privilege**: Requires `sudo` / `root` (`CAP_NET_ADMIN`) to read or modify kernel `nf_tables` state via netlink.

#### C. Syntax Grammar
```text
nft [-c] [-a] [-n] [-f filename | subcommand ...]
# Common subcommands: list ruleset | list chain inet filter forward | flush ruleset | delete rule ... handle N
```

#### D. Token-by-Token Explanation
```bash
sudo nft -c -f /etc/nftables.conf
```
| Token | Role | Mechanics & Details |
| :--- | :--- | :--- |
| `sudo` | Privilege escalation | Grants `CAP_NET_ADMIN` required for `nf_tables` netlink operations. |
| `nft` | CLI & compiler | Parses `nftables` grammar and compiles rules into kernel bytecode. |
| `-c` (`--check`) | Dry-run mode | Validates syntax, `define` substitutions, and `iif` interface lookups without modifying kernel netfilter state. |
| `-f /etc/nftables.conf` | File input | Reads the declarative ruleset (atomic swap when the file starts with `flush ruleset`). |

#### E. Engineering Decision Analysis
- **`nft -c -f` before `nft -f`**: Never load an untested firewall file directly; `-c` catches typos, missing braces, and undefined `$IF_*` variables before `flush ruleset` runs.
- **`nft -f` (atomic) vs `nft add rule` (imperative)**: Imperative CLI edits are lost on reboot unless saved; editing `/etc/nftables.conf` and applying with `nft -f` keeps disk and kernel 100% synchronized.

#### F. I/O Semantics
- **Output (`stdout` / `stderr`)**: `-c -f` prints nothing on success (`exit 0`); syntax errors print exact file, line, and caret (`^^^^`) pointer to `stderr` (`exit 1`). `nft list ruleset` prints active kernel state to `stdout`.

#### G. Reproducible Execution & Observation
```bash
sudo nft -c -f /etc/nftables.conf && sudo nft -f /etc/nftables.conf
sudo nft -a list chain inet filter forward
# '-a' prints '# handle N' at the end of each rule for targeted inspection/deletion
```

#### H. Variations & Counterexamples
- **Numeric output (`-n`)**: `sudo nft -n list ruleset` skips `/etc/services` port-name translation (shows `443` instead of `https`).
- **Counterexample**: Using `iif "tun0"` instead of `iifname "tun0"` in `/etc/nftables.conf` causes `nft -f` at boot to **fail** with `Interface does not exist` if OpenVPN has not created `tun0` yet!

#### I. Verification & Troubleshooting
- Exit `0` from `nft -c -f` + `nft list ruleset` confirms kernel rules match `/etc/nftables.conf`.

#### J. Discovery & Transfer
- `man 8 nft`, `nft -h`.

---

### 2. `conntrack`

#### A. Problem & Motivation
`nft list ruleset` shows static policy rules, but it cannot tell you *why* a specific live TCP/UDP flow is being translated or dropped—or whether a rule change affected an existing session. You need direct visibility into the kernel's `nf_conntrack` state table.

#### B. Command Identity
- **Binary**: `/usr/sbin/conntrack` (package `conntrack` on Debian 12; `conntrack-tools` on RHEL 9).
- **Privilege**: Requires `sudo` / `root` (`CAP_NET_ADMIN`) to query `/proc/net/nf_conntrack` / `nfnetlink_conntrack`.

#### C. Syntax Grammar
```text
conntrack [-L | -E | -F] [-p tcp|udp|icmp] [-s src_ip] [-d dst_ip] [--dport port]
```

#### D. Token-by-Token Explanation
```bash
sudo conntrack -L -p tcp --dport 443
```
| Token | Role | Mechanics & Details |
| :--- | :--- | :--- |
| `sudo conntrack` | Netlink tool | Queries or mutates the Linux `nf_conntrack` hash table. |
| `-L` | List mode | Dumps all active connection tracking entries (original 5-tuple + reply 5-tuple + state + TTL). |
| `-p tcp` | Protocol filter | Filters entries by `tcp`, `udp`, or `icmp`. |
| `--dport 443` | Port filter | Shows only flows targeting destination port `443`. |

#### E. Engineering Decision Analysis
- **`conntrack -L` vs `tcpdump`**: `tcpdump` shows packets on a single NIC; `conntrack -L` shows the **kernel's stateful NAT mapping** (both original `src`/`dst` and translated reply `src`/`dst`) in one view.
- **`conntrack -E` (Event stream)**: Streams real-time `[NEW]`, `[UPDATE]`, and `[DESTROY]` events—ideal for watching NAT flows live.

#### F. I/O Semantics
- **Output (`stdout`)**: One line per tracked flow, e.g. `tcp 6 431999 ESTABLISHED src=200.200.200.1 dst=200.200.200.254 sport=54321 dport=443 src=10.0.2.10 dst=200.200.200.1 sport=443 dport=54321 [ASSURED]`.

#### G. Reproducible Execution & Observation
```bash
sudo conntrack -L | grep 10.0.2.10
# Confirms WAN -> 200.200.200.254:443 is DNAT'd to 10.0.2.10:443
```

#### H. Variations & Counterexamples
- **Flush stale entries (`-F`)**: `sudo conntrack -F` clears all tracked flows (use if testing a new `drop` rule that would otherwise be bypassed by `ct state established`!).
- **Counterexample**: Testing a newly added `drop` rule for an already-open SSH/HTTP session without flushing `conntrack` or closing the socket will appear to "fail" because `ct state established,related accept` at the top of `forward` matches before your new `drop` rule!

#### I. Verification & Troubleshooting
- Look for `[ASSURED]` (bidirectional traffic seen) vs `[UNREPLIED]` (SYN sent, no reply returned—classic sign of missing return route or missing `forward` rule).

#### J. Discovery & Transfer
- `man 8 conntrack`.

---

## H. Configuration Anatomy

`/etc/nftables.conf` is a **declarative Netfilter script** parsed by `/usr/sbin/nft -f`.

### 1. Character-Level Grammar
```nft
#!/usr/sbin/nft -f                 # Shebang: allows direct execution (`chmod +x`) or `nft -f`

flush ruleset                       # Atomic reset of all existing tables before loading below

# '#' begins a comment to end-of-line
define IF_WAN  = "eth0"             # '=' assigns preprocessor variable; quotes wrap string literals
define IF_INT  = "eth1"
define IF_DMZ  = "eth2"
define IF_MGMT = "eth3"
define IF_VPN  = "tun0"

table inet filter {                 # '{' opens table block
    chain input {                   # '{' opens chain block
        type filter hook input priority filter; policy drop;  # ';' separates same-line statements!

        iif "lo" accept
        ct state invalid drop
        ct state established,related accept   # ',' separates multiple flags in a match

        # ICMP for diagnostics
        ip protocol icmp icmp type { echo-request, destination-unreachable, time-exceeded } accept

        # Preserve MGMT TCP 9000 & SSH
        iifname $IF_MGMT tcp dport { 22, 9000 } accept  # '$' expands define var; '{ ... }' = anonymous set!
        iifname $IF_INT tcp dport 22 accept

        # OpenVPN server (Milestone 10) on WAN
        iifname $IF_WAN udp dport 1194 accept
    }                               # '}' closes chain block

    chain forward {
        type filter hook forward priority filter; policy drop;

        ct state invalid drop
        ct state established,related accept

        # TCP MSS clamping for VPN / MTU mismatch (prevents PMTUD black hole drops)
        tcp flags syn tcp option maxseg size set rt mtu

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

| Character / Token | Exact Syntactic Role | Common Trap |
| :--- | :--- | :--- |
| `{` and `}` | **Dual role**: **1. Block delimiters** (`table ... { ... }`, `chain ... { ... }`). **2. Anonymous set delimiters** (`{ 80, 443 }`, `{ $IF_INT, $IF_DMZ }`). | Forgetting spaces inside `{ 80, 443 }` or omitting `{}` around multiple ports (`tcp dport 80, 443` fails without `{}`!). |
| `;` | **Same-line statement separator** (`type filter hook forward priority filter; policy drop;`). Optional at end of line. | Writing `type filter hook forward priority filter policy drop` without `;` fails syntax parsing. |
| `$` | **Preprocessor variable expansion** (`$IF_WAN`, `$IF_DMZ`). | Defining `IF_WAN` without quotes when it contains special chars, or mistyping `$IF_WAN`. |
| `=` | **Variable assignment** (`define IF_WAN = "eth0"`). | Using `=` inside rules (`tcp dport = 80` is invalid; `nftables` uses `tcp dport 80`). |
| `,` | **Set element / flag separator** (`{ 80, 443 }`, `established,related`). | Using spaces without `,` inside `{ 80 443 }` fails. |
| `#` | **Comment marker** (except line 1 `#!` shebang). | — |
| `"` | **String literal** (`"lo"`, `"eth0"`). | Optional for simple names in `nft`, but good practice for interface strings. |

### 2. Semantic Level: Parser Lifecycle, Scope, Precedence & Security
1. **Parser Lifecycle**: `nft -f` parses `/etc/nftables.conf` top-to-bottom, expands `define` macros, and sends an atomic Netlink batch (`flush ruleset` + table/chain/rule creation) to the kernel `nf_tables` subsystem.
2. **Scope & Precedence**:
   - **Hook Priority**: Across tables, lower `priority` integers execute first: `dstnat` (`-100`) → `filter` (`0`) → `srcnat` (`100`).
   - **Rule Evaluation**: Within a chain, rules execute **top-to-bottom**. Terminal verdicts (`accept`, `drop`, `reject`, `dnat`, `masquerade`) stop evaluation of that chain; non-terminal statements (`counter`, `log`) record metrics and continue.
   - **Chain `policy`**: Applied only if a packet reaches the end of the chain without hitting a terminal verdict.
3. **Validation & Reload**: Validate with `sudo nft -c -f /etc/nftables.conf`; apply atomically with `sudo nft -f /etc/nftables.conf` (existing `conntrack` sessions stay alive).
4. **Security**: `policy drop` on `input` and `forward`; `ct state invalid drop` before `established,related`; `iifname` for dynamic `tun0`; explicit MGMT `9000` preservation.

##### Directive-by-Directive Engineering Breakdown (`/etc/nftables.conf`)

1. **`flush ruleset`**
   - **What it controls:** Clears all existing tables, chains, and rules across all address families in kernel memory.
   - **Atomic Netlink Transaction:** In `nftables`, the entire script is validated in user space and delivered to the kernel as a single atomic batch. If a syntax error exists on line 40, the entire transaction is rejected, leaving previous running firewall rules intact without dropping active sessions.

2. **`table inet filter` vs `table ip nat`**
   - **Address family roles:**
     - `inet`: Dual-stack family inspecting both IPv4 and IPv6 packets within unified filter chains.
     - `ip`: Strictly IPv4 address family, dedicated to NAT transformations (`prerouting` DNAT, `postrouting` masquerade).
   - **Container architecture:** Tables in `nf_tables` hold no built-in filtering logic; they act strictly as namespaces organizing chains and sets.

3. **`type filter hook input priority filter; policy drop;`**
   - **Parameters:**
     - `type filter`: Standard packet filtering chain supported by the Netfilter core.
     - `hook input`: Hooks into the packet path after routing evaluation for packets addressed to the local machine (`fw.nusantara.id`).
     - `priority filter` (`0`): Evaluates at standard filtering priority, after DNAT decisions are settled.
     - `policy drop`: Fail-closed default. Any packet that does not match an explicit `accept` rule is discarded by the kernel.

4. **`ct state established,related accept` & `ct state invalid drop`**
   - **What it controls:** Stateful connection tracking (`nf_conntrack`).
   - **Operational mechanism:** Once a TCP handshake is established or an ICMP error packet matches an existing flow, subsequent packets are matched in $O(1)$ time and accepted without traversing subsequent rule checks. `invalid drop` discards malformed packets and out-of-window TCP segments before they consume firewall resources.

5. **`tcp flags syn tcp option maxseg size set rt mtu`**
   - **What it controls:** TCP Maximum Segment Size (MSS) Clamping.
   - **Kernel mechanism:** Clamps the MSS option field in TCP SYN packets traversing the router so it matches the Path MTU minus IP and TCP header overheads.
   - **The VPN MTU Trap:** OpenVPN encapsulates IP packets within UDP and adds crypto headers, reducing the usable MTU to ~1400 bytes. Without MSS clamping, clients attempt to send 1500-byte packets; intermediate routers drop them, creating an "MTU black hole" where SSH works but large HTTPS web pages hang indefinitely!

6. **`iifname $IF_WAN tcp dport { 80, 443 } dnat to 10.0.2.10`**
   - **What it controls:** Destination Network Address Translation (Port Forwarding).
   - **Execution Hook:** Runs in `hook prerouting` with `priority dstnat` (`-100`), which executes **before** the kernel routing decision.
   - **Header rewrite:** Changes the destination IP address from the public WAN IP (`200.200.200.254`) to the internal DMZ load balancer IP (`10.0.2.10`).
   - **Routing & Filtering Interdependence:** Because DNAT alters the destination IP before routing, the subsequent `chain forward` sees `ip daddr 10.0.2.10`, NOT the external WAN IP!

7. **`iifname { $IF_INT, $IF_DMZ } oifname $IF_WAN masquerade`**
   - **What it controls:** Source NAT (SNAT) for outbound Internet access.
   - **Execution Hook:** Runs in `hook postrouting` with `priority srcnat` (`100`), executing **after** routing decisions.
   - **Dynamic source rewriting:** Automatically rewrites the source IP of packets exiting `IF_WAN` to match the current IP assigned to `eth0`.

---

#### Meaningful Variations & Troubleshooting

- **`iif` (Index) vs `iifname` (String):** Use `iif` for static interfaces existing at boot. Always use `iifname` for dynamic virtual interfaces like `tun0` because `iif tun0` causes `nft -f` to fail if OpenVPN has not yet spawned the tunnel interface.
- **Auditing Dropped Packets:** Add `log prefix "NFT_DROP: " limit rate 3/minute` before `drop` statements to inspect blocked flows via `dmesg`.

| Misconfiguration Pattern | Failure Type | Observable Error / Diagnostic Symptom | Root Cause & Exact Fix |
| :--- | :--- | :--- | :--- |
| DNAT configured but forward chain filters on WAN IP | Forwarding Black Hole | `curl https://200.200.200.254` hangs; `conntrack` shows SYN sent but 0 replies. | `forward` rule matched on WAN IP instead of DMZ IP. Fix: Allow `oifname $IF_DMZ ip daddr 10.0.2.10 tcp dport { 80, 443 } accept`. |
| Missing TCP MSS clamping rule | MTU Black Hole | Ping and DNS work over OpenVPN, but HTTPS web pages hang at TLS Client Hello. | Path MTU exceeded by VPN encapsulation. Fix: Add `tcp flags syn tcp option maxseg size set rt mtu` in `chain forward`. |
| Interface matching with `iif "tun0"` | Boot Failure | `nftables.service: Main process exited, code=exited, status=1/FAILURE` | Interface `tun0` does not exist when firewall starts. Fix: Change `iif "tun0"` to `iifname "tun0"`. |
| Missing `flush ruleset` at top | Rule Accumulation | Old rules linger after reload; conflicting NAT rules produce erratic routing. | Rules appended to existing chains instead of replacing them. Fix: Always place `flush ruleset` as the first line of `/etc/nftables.conf`. |

---

## I. Guided Implementation

Perform all steps on **`fw.nusantara.id`**.

### Lesson 1: Install `nftables` and `conntrack`
```bash
sudo apt-get update
sudo apt-get install -y nftables conntrack tcpdump
```

### Lesson 2: Verify Interface Names and Enable IPv4 Forwarding
> [!NOTE]
> **Design Choice**: Linux will not route packets between `vmbr1` (MGMT), `vmbr2` (WAN), `vmbr3` (INT), and `vmbr4` (DMZ) unless `net.ipv4.ip_forward = 1` is enabled in the kernel. Persisting it under `/etc/sysctl.d/` ensures it survives reboots.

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
Write `/etc/nftables.conf` from **Section H**, updating `IF_WAN` (`vmbr2`), `IF_INT` (`vmbr3`), `IF_DMZ` (`vmbr4`), and `IF_MGMT` (`vmbr1`) to match your `ip -4 -br addr show` output.

### Lesson 4: Dry-Run, Load, and Enable at Boot
> [!IMPORTANT]
> **Safety Gate**: Always run `sudo nft -c -f /etc/nftables.conf` before `sudo nft -f /etc/nftables.conf`. Because `/etc/nftables.conf` starts with `flush ruleset`, running `nft -f` with a broken rule mid-file would leave the firewall flushed or aborted!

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
