# D4: Linux Routing Subsystem, Policy Routing, and Network Namespaces

**Domain:** D — Network Engineering  
**Module:** D4  
**Status:** Complete  
**Prerequisites:** D1 (Ethernet), D2 (IP Addressing & Subnetting), D3 (Transport & Analysis)  

---

## 1. Introduction and Problem Definition

A host with multiple network interfaces—or a Linux router forwarding traffic between subnets—must decide *which* egress interface and *which* next-hop IP/MAC address should receive every outbound or forwarded packet. Furthermore, modern multi-tenant hosts, containers, and VPN gateways require **isolated network stacks** on a single kernel.

### Mental Model: The Postal Sorting Office vs. VIP Rules
- A **routing table (FIB)** is like a postal sorting rack organized by ZIP code specificity: if you have a bin for `10.1.2.130/32` (specific building), a bin for `10.1.2.128/25` (block), a bin for `10.1.2.0/24` (neighborhood), and a bin for `0.0.0.0/0` (everything else), you *always* drop the letter in the **most specific matching bin** (**Longest-Prefix Match**).
- **Policy-Based Routing (RPDB / `ip rule`)** is the receptionist *before* the sorting rack: *"If the letter came from VIP Sender A (`from 198.51.100.10`), ignore the main rack and use Rack 100 (ISP 2)!"*
- **Network Namespaces (`ip netns`)** give each tenant an entire private post office—its own interfaces, sorting racks, ARP tables, and firewall—sharing only the underlying Linux kernel.

### Problems Solved
1. **Longest-Prefix Match (LPM) Forwarding:** When multiple routes match a destination IP, the Forwarding Information Base (FIB) must deterministically select the most specific prefix in $O(\log N)$ or better time.
2. **Multi-Homing & Policy-Based Routing (PBR):** Standard destination-only routing fails when a dual-ISP host must route traffic based on *source IP*, *ingress interface*, or *firewall mark (`fwmark`)*. Multiple routing tables + `ip rule` solve this.
3. **Path Visibility (`traceroute`):** Operators need a mechanism to discover every L3 hop along an end-to-end path and isolate where latency or drops occur.
4. **Network Stack Virtualization (`ip netns` & `veth`):** Linux network namespaces isolate interfaces, routing tables, neighbor caches, sockets, and firewall rules per process group—forming the kernel foundation for Docker, Kubernetes, and lightweight network labs.

---

## 2. History and Terminology

### Evolution
- **1995 (RFC 1812):** Formalized IPv4 router requirements, LPM forwarding, and TTL handling.
- **Linux 2.2–2.6 (`iproute2`):** Alexey Kuznetsov replaced the legacy `route` tool and single-table `ioctl` interface with **Netlink** and **Policy Routing** (`CONFIG_IP_MULTIPLE_TABLES`), introducing `ip route` and `ip rule`.
- **Linux 2.6.20+ (`fib_trie`):** Replaced hash-based routing caches (removed completely in Linux 3.6 due to hash-flooding DoS) with an **LC-Trie (Level-Compressed Trie)** for fast, predictable LPM lookups.
- **Linux 2.6.24 (`CLONE_NEWNET`):** Introduced **Network Namespaces**, enabling container networking and `ip netns`.

### Routing Mechanics and Namespace Isolation

Rather than memorizing isolated acronyms, investigate how the Linux kernel routes transit traffic and isolates network stacks:
- **Forwarding Decision Engine (`FIB` & `LPM`)**: The kernel organizes IP routes inside the Forwarding Information Base (`FIB`) using a Level-Compressed Trie (`fib_trie`). When forwarding packets, the kernel applies Longest-Prefix Match (`LPM`), where a specific `/32` host route beats a `/24` subnet route, which in turn beats the default `/0` gateway.
- **Route Tie-Breaking (`Metric`)**: When multiple routes offer identical prefix lengths to the same destination, the kernel selects the route with the lowest numerical administrative metric.
- **Policy-Based Routing (`PBR` & `RPDB`)**: Linux does not force all traffic through a single monolithic routing table. The Routing Policy Database (`RPDB`) evaluates rules top-down by priority number (`ip rule`), dispatching packets to custom routing tables based on source IP, incoming interface, or firewall mark (`fwmark`).
- **Ingress Spoofing Defense (`rp_filter`)**: RFC 3704 Reverse Path Filtering validates whether a packet arriving on an interface matches the route the kernel would use to send a reply back. Setting `rp_filter=1` enforces strict reverse-path checks, while `rp_filter=2` allows loose checks for asymmetric routing topologies.
- **Network Virtualization (`netns`)**: Using `CLONE_NEWNET`, the Linux kernel can instantiate isolated network namespaces (`netns`). Each namespace owns its own private loopback interface, routing tables, firewall rulesets, and socket tables.
- **Inter-Namespace Wiring (`veth`)**: Virtual Ethernet pairs (`veth`) act as a bi-directional software patch cable. Packets transmitted into one peer appear instantly at the opposite peer in another namespace or software bridge.

---

## 3. Fundamentals

### Longest-Prefix Match (LPM) & Tie-Breaking Within a Single Table

**Worked Example:** Suppose a routing table contains four routes, and a packet arrives destined for `10.1.2.150`:
1. `0.0.0.0/0 via 192.0.2.1` (matches 0 bits)
2. `10.1.2.0/24 via 10.0.0.1` (matches 24 bits)
3. `10.1.2.128/25 via 10.0.0.2` (matches 25 bits: `10.1.2.128–255`)
4. `10.1.2.150/32 via 10.0.0.3` (matches all 32 bits)

**Kernel Decision Order:**
1. **Longest Prefix Length (`/N`):** `/32` wins! Even if `0.0.0.0/0` has `metric 10` and `10.1.2.128/25` has `metric 500`, **prefix length ALWAYS beats metric**.
2. **Lowest Metric (`metric`):** Only if two routes have the *exact same* prefix `/N` (e.g., two `default` routes, `metric 100` vs `metric 200`), the lower metric wins.
3. **ECMP (Equal-Cost Multi-Path):** Multiple `nexthop`s with equal prefix and metric hash flows across links (`L3` or `L4` 5-tuple via `net.ipv4.fib_multipath_hash_policy`).

### Default Linux Routing Tables (`/etc/iproute2/rt_tables`)
| Table ID | Name | Purpose |
| :--- | :--- | :--- |
| `255` | `local` | Kernel-managed: local interface IPs (`local`), broadcast addresses, loopback |
| `254` | `main` | Standard routing table (connected subnets, static routes, `default` gateway) |
| `253` | `default` | Empty by default; fallback table |
| `0` | `unspec` | Wildcard representing all tables |

### Linux Virtual Interface Types
- **`veth`:** Always created in pairs (`veth0 <-> veth1`). A packet transmitted into one end immediately appears as received on the other.
- **`dummy`:** Always-up virtual interface (like loopback) used for Anycast VIPs or BGP router-IDs without binding to physical NICs.
- **`tun` / `tap`:** Userspace-to-kernel character device (`/dev/net/tun`). `TUN` carries L3 IP packets (WireGuard/OpenVPN routed); `TAP` carries L2 Ethernet frames.
- **`macvlan` / `ipvlan`:** Attaches multiple virtual sub-interfaces with distinct MACs (`macvlan`) or shared MAC (`ipvlan`) to a single physical NIC.

---

## 4. Architecture

### Linux Routing & Policy Lookup Flow
```mermaid
flowchart LR
    Pkt["Packet (Dst IP, Src IP, iif, fwmark)"] --> RPDB["RPDB (ip rule priority 0..32767)"]
    RPDB -->|"Rule 0: from all lookup local"| T255["Table 255 (local)"]
    T255 -->|Match?| Local["Local Delivery (INPUT)"]
    T255 -->|No Match| R32766["Rule 32766: lookup main (or custom PBR table 100)"]
    R32766 --> FIB["FIB LC-Trie LPM Lookup"]
    FIB -->|No Route| Unreach["ICMP Net/Host Unreachable"]
    FIB -->|Match| Fwd{"Forwarding? (ip_forward=1)"}
    Fwd -->|Yes| Out["OUTPUT / POSTROUTING -> Neighbour/ARP -> TX"]
```

### Network Namespace & `veth` Topology
Each `ip netns` has its own `/proc/net`, routing tables, `ip neigh`, `ss` sockets, and `nftables` hooks, while sharing the same Linux kernel binary.

---

## 5. Internal Mechanisms

### Packet Forwarding & `rp_filter`
1. **Enabling Forwarding:** By default, Linux acts as a host and **drops** packets not destined for a local IP. Enabling `net.ipv4.ip_forward = 1` (or `net.ipv6.conf.all.forwarding = 1`) allows the kernel to pass packets from `PREROUTING` $\to$ `FORWARD` $\to$ `POSTROUTING`.
   - *Crucial IPv6 Side Effect:* Setting `net.ipv6.conf.<if>.forwarding = 1` automatically disables SLAAC Router Advertisement acceptance (`accept_ra=1` stops working) unless `accept_ra = 2` is explicitly set!
2. **Reverse Path Filtering (`net.ipv4.conf.*.rp_filter`):**
   - `1` (**Strict Mode**, default on many distros): When a packet arrives on `eth0` from `Src IP`, the kernel performs a reverse FIB lookup for `Src IP`. If the best route back to `Src IP` does *not* exit `eth0`, the packet is **silently dropped**! **Failure Mode:** This breaks **asymmetric routing** and multi-homed PBR!
   - `2` (**Loose Mode**): Accepts the packet as long as `Src IP` is reachable via *any* interface on the router (use `2` on multi-homed routers).
   - `0` (**Disabled**): No source validation.
   - **Precedence Trap:** Linux evaluates `max(conf.all.rp_filter, conf.<iface>.rp_filter)`. Setting `conf.eth0.rp_filter = 0` does *nothing* if `conf.all.rp_filter = 1`!

---

## 6. Dependencies

| Dependency | Component | Why It Is Required |
| :--- | :--- | :--- |
| **Kernel Config** | `CONFIG_IP_MULTIPLE_TABLES`, `CONFIG_NET_NS`, `CONFIG_VETH` | Policy routing (`ip rule`), network namespaces, `veth` pairs |
| **Userspace Tools** | `iproute2` (`ip`), `traceroute`, `mtr` | Netlink FIB/RPDB/netns management and hop-by-hop probing |
| **Runtime Mounts** | `/run/netns/` (bind-mounted ns descriptors) | Persists `ip netns` lifetimes even when no process is inside them |
| **Capabilities** | `CAP_NET_ADMIN`, `CAP_SYS_ADMIN` (for `setns()`) | Modifying routes, rules, and switching network namespaces |

---

## 7. Command-Line Interface

### Quick Reference (13-Dimension Summary)

#### Tool 1: `ip route`, `ip rule`, `ip netns` (`iproute2`)
1. **Binary identity:** `/usr/sbin/ip`, package `iproute2`.
2. **Purpose:** Manages kernel FIB (`ip route`), RPDB (`ip rule`), and network namespaces (`ip netns`).
3. **Syntax:** `ip [-4|-6|-n NS] { route | rule | netns } COMMAND`.
4. **Options:** `ip route get` (simulate lookup), `ip route replace` (idempotent), `table all`, `-n <ns>`.
5. **Input:** CLI arguments; `/etc/iproute2/rt_tables`.
6. **Output:** Routing entries, rule priorities, or namespace names to `stdout`.
7. **Side effects:** Mutates kernel FIB/RPDB; `ip netns add` bind-mounts `/run/netns/<name>`.
8. **Permissions:** `show`/`get` unprivileged; `add`/`del`/`replace`/`netns exec` require `CAP_NET_ADMIN`.
9. **Exit codes:** `0` success; `1` syntax; `2` Netlink error.
10. **Verification:** `ip route get <target>`, `ip rule show`, `ip netns identify <pid>`.
11. **Error diagnosis:** `Nexthop has invalid gateway` (gateway not reachable via connected subnet).
12. **Discovery:** `man 8 ip-route`, `man 8 ip-rule`, `man 8 ip-netns`.
13. **Distro notes:** Newer `iproute2` puts defaults in `/usr/share/iproute2/rt_tables` with `/etc/iproute2/rt_tables` override.

#### Tool 2: `traceroute`
1. **Binary identity:** `/usr/bin/traceroute`, package `traceroute`.
2. **Purpose:** Discovers L3 hops by incrementing `TTL` (`1, 2, 3...`) and listening for `ICMP Time Exceeded (Type 11)`.
3. **Syntax:** `traceroute [-4|-6] [-n] [-I|-T|-U] [-p port] [-m max_ttl] host`.
4. **Options:** `-n` (numeric), `-I` (ICMP), `-T` (TCP SYN `-p 443`), `-m N` (max hops).
5. **Input:** Target IP/hostname and probe flags.
6. **Output:** Per-hop IP and 3 RTT measurements (`* * *` = no ICMP reply).
7. **Side effects:** Sends probing packets (`-T` sends half-open `SYN`s).
8. **Permissions:** Default UDP unprivileged; `-I` and `-T` require `CAP_NET_RAW`.
9. **Exit codes:** `0` completion; non-zero on error.
10. **Verification:** Final hop matches destination IP.
11. **Error diagnosis:** `!H`/`!N`/`!X` (Host/Net/Admin unreachable). Single-hop `* * *` followed by normal hops is ICMP deprioritization, not loss.
12. **Discovery:** `traceroute --help`, `man 8 traceroute`.
13. **Distro notes:** `mtr -rn <host>` combines `ping` + `traceroute` continuously.

---

### Full 10-Part Command Pedagogy: `ip route`

#### A. Problem & Motivation
A multi-homed server or Linux router needs deterministic control over next-hop gateways, ECMP load balancing, and route inspection. Crucially, when debugging asymmetric or policy routing, reading `ip route show` alone is error-prone because you must mentally combine `ip rule` + LPM + `local` table. `ip route get` solves this by asking the kernel to execute the *exact* FIB+RPDB lookup for a hypothetical packet.

#### B. Command Identity
- **Binary:** `/usr/sbin/ip`
- **Package:** `iproute2` (Debian/Ubuntu), `iproute` (RHEL)
- **Subsystem:** `RTNETLINK` (`RTM_NEWROUTE`, `RTM_DELROUTE`, `RTM_GETROUTE`)

#### C. Syntax Grammar
```text
ip [ -4 | -6 | -n NS ] route { show [ table ID ] | get DST [ from SRC ] [ iif IFACE ] | add | replace | del } PREFIX [ via GW ] [ dev IFACE ] [ metric N ] [ table ID ]
```

#### D. Token-by-Token Explanation of a Real Command
Command:
```bash
ip route get 8.8.8.8 from 198.51.100.10 iif enp2s0
```
- `ip route get`: Queries the kernel's actual routing decision without transmitting any packet.
- `8.8.8.8`: Hypothetical destination IP.
- `from 198.51.100.10`: Supplies the source IP so `ip rule from ...` policies are evaluated accurately.
- `iif enp2s0`: Simulates a packet *arriving* on `enp2s0` (tests forwarding + `iif` rules).
- **Output:** Returns the exact `via`, `dev`, `src`, `table`, and `uid` the kernel will use.

#### E. Engineering Decision Analysis
- **Use `ip route replace` instead of `ip route add` in automation:** `ip route add` fails with `RTNETLINK answers: File exists` if the prefix already exists; `replace` atomically inserts or updates.
- **Always specify `dev` alongside `via` on multi-interface hosts** if ambiguity exists, and remember `via <GW>` must be reachable via an existing `scope link` connected route!

#### F. Input / Output Semantics
- `proto kernel`: Automatically installed by kernel when an IP is added to an interface.
- `proto static` / `proto dhcp` / `proto bgp`: Identifies who installed the route.
- `onlink`: Forces kernel to treat `via GW` as directly reachable on `dev` even if no subnet route covers `GW` (common in cloud `/32` point-to-point configs).

#### G. Reproducible Execution & Observation
```bash
$ ip route show
default via 192.0.2.1 dev enp1s0 proto dhcp src 192.0.2.10 metric 100
192.0.2.0/24 dev enp1s0 proto kernel scope link src 192.0.2.10 metric 100
```

#### H. Variations & Counterexamples
- **ECMP multi-path route:** `sudo ip route replace default nexthop via 192.0.2.1 dev eth0 weight 1 nexthop via 198.51.100.1 dev eth1 weight 1`
- **Counterexample (Unreachable Gateway):** `sudo ip route add 10.9.0.0/24 via 203.0.113.1` fails with `Error: Nexthop has invalid gateway` if the host has no route to `203.0.113.1`.

#### I. Verification & Troubleshooting
- `ip route show table all` reveals `local` and custom PBR tables that `ip route show` hides.

#### J. Discovery & Transfer
- `man 8 ip-route`; identical syntax for IPv6 (`ip -6 route ...`).

---

### Full 10-Part Command Pedagogy: `ip rule`

#### A. Problem & Motivation
With two ISPs (`eth0` = ISP1, `eth1` = ISP2), a single `main` routing table can only have one active `default` route. Inbound SSH/HTTPS arriving on ISP2 (`eth1`) will reply out ISP1 (`eth0`)—causing asymmetric routing drops! `ip rule` lets you create a second routing table (`table 100`) and match packets by source IP, ingress interface, or firewall mark.

#### B. Command Identity
- **Binary:** `/usr/sbin/ip`
- **Package:** `iproute2`
- **Subsystem:** `RTNETLINK` (`RTM_NEWRULE`, `RTM_DELRULE`, `RTM_GETRULE`)

#### C. Syntax Grammar
```text
ip [ -4 | -6 ] rule { show | add | del } [ from PREFIX ] [ to PREFIX ] [ iif IFACE ] [ fwmark MARK ] [ table ID ] [ pref PRIORITY ]
```

#### D. Token-by-Token Explanation of a Real Command
Command:
```bash
sudo ip rule add from 198.51.100.10/32 table 100 priority 100
```
- `sudo ip rule add`: Inserts an entry into the RPDB.
- `from 198.51.100.10/32`: Selector matching packets whose source IP is `198.51.100.10`.
- `table 100`: Action—if matched, perform LPM lookup in routing table `100` (instead of `main`).
- `priority 100`: Evaluation order (`0` runs first, `32766` is `main`). Placing this at `100` ensures it runs *after* `local` (`0`) and *before* `main` (`32766`).

#### E. Engineering Decision Analysis
- **Always specify `priority` explicitly:** If omitted, `ip rule add` picks `32765` (just before `main`), which can collide with other rules.
- **If `table 100` has no matching route, lookup falls through** to the next rule (`32766: main`) unless `throw` or `blackhole` is used.

#### F. Input / Output Semantics
- Default RPDB:
  - `0: from all lookup local`
  - `32766: from all lookup main`
  - `32767: from all lookup default`

#### G. Reproducible Execution & Observation
```bash
$ ip rule show
0:      from all lookup local
100:    from 198.51.100.10 lookup 100
32766:  from all lookup main
32767:  from all lookup default
```

#### H. Variations & Counterexamples
- **Policy route by firewall mark:** `sudo ip rule add fwmark 0x10 table 100 priority 110`
- **Counterexample (Overriding `local`):** Adding a rule at `priority 0` (`pref 0`) can intercept local host delivery if `suppress_prefixlength` isn't used carefully. Keep custom rules $\ge 100$.

#### I. Verification & Troubleshooting
- Always pair `ip rule show` with `ip route show table 100` and `ip route get <dst> from <src>`.

#### J. Discovery & Transfer
- `man 8 ip-rule`.

---

### Full 10-Part Command Pedagogy: `ip netns`

#### A. Problem & Motivation
Testing multi-router topologies, overlapping `10.0.0.0/8` customer networks, or VPN isolation on a single Linux host without heavy VMs requires isolated kernel network stacks. `ip netns` creates, persists, and executes commands inside `CLONE_NEWNET` network namespaces.

#### B. Command Identity
- **Binary:** `/usr/sbin/ip`
- **Package:** `iproute2`
- **Subsystem:** `setns(2)` / `unshare(2)` + bind mounts in `/run/netns/`

#### C. Syntax Grammar
```text
ip netns { list | add NAME | del NAME | exec NAME COMMAND... | identify PID | pids NAME }
```

#### D. Token-by-Token Explanation of a Real Command
Command:
```bash
sudo ip netns exec ns-r1 sysctl -w net.ipv4.ip_forward=1
```
- `sudo`: `setns()` requires `CAP_SYS_ADMIN` / `root`.
- `ip netns exec ns-r1`: Opens `/run/netns/ns-r1`, calls `setns(fd, CLONE_NEWNET)`, and also remounts `/sys` (`/sys/class/net`) so tools see only `ns-r1`'s interfaces.
- `sysctl -w net.ipv4.ip_forward=1`: Sets IPv4 forwarding *only* inside `ns-r1` without affecting the host!

#### E. Engineering Decision Analysis
- **`ip -n <ns>` vs `ip netns exec <ns> ip`:** For `ip` subcommands, `sudo ip -n ns-r1 addr` is shorter and avoids spawning an extra shell/exec! Use `ip netns exec` when running non-`ip` tools (`tcpdump`, `curl`, `sysctl`, `nft`).
- **Loopback (`lo`) is DOWN by default** in every newly created namespace—run `ip -n <ns> link set lo up` if services bind to `127.0.0.1`!

#### F. Input / Output Semantics
- `ip netns add foo` creates an empty file `/run/netns/foo` and bind-mounts the kernel namespace fd onto it so the namespace survives even with zero running processes.

#### G. Reproducible Execution & Observation
```bash
$ sudo ip netns add lab1
$ sudo ip -n lab1 link set lo up
$ sudo ip -n lab1 -br link
lo               UNKNOWN        00:00:00:00:00:00 <LOOPBACK,UP,LOWER_UP>
```

#### H. Variations & Counterexamples
- **Move an existing `veth` into a namespace:** `sudo ip link set veth1 netns lab1`
- **Counterexample (Docker/Containerd namespaces):** Docker does *not* bind-mount to `/run/netns/` by default, so `ip netns list` won't see Docker containers unless you symlink `/proc/<pid>/ns/net` into `/run/netns/`.

#### I. Verification & Troubleshooting
- `ip netns pids <ns>` lists processes currently inside the namespace; `ip netns del <ns>` unmounts `/run/netns/<ns>` (interfaces inside are destroyed or returned to root ns if physical).

#### J. Discovery & Transfer
- `man 8 ip-netns`, `man 7 network_namespaces`.

---

## 8. Configuration Language

### 1. `/etc/iproute2/rt_tables` — Character & Semantic Level
```text
#
# reserved values
#
255     local
254     main
253     default
0       unspec
#
# local custom tables
#
100     isp2
```
- **Character-level lexical rules:**
  - `<integer><whitespace><table_name>`: Each non-comment line maps an integer ID (`0–255` traditional, up to `2^32-1` in modern kernels) separated by spaces or tabs (`\t`) to an alphanumeric table name.
  - `#`: Comment character (beginning of line).
  - **No `=` sign!** Writing `100 = isp2` is a syntax error!
- **Semantic behavior:** Read at invocation time by `iproute2` (`ip route`, `ip rule`) to translate symbolic names (`table isp2`) into Netlink integer table IDs (`100`). Modern Debian 12 and RHEL 9 ship defaults in `/usr/share/iproute2/rt_tables` and read `/etc/iproute2/rt_tables` as local overrides.

### 2. Persistent Static & Policy Routes (Netplan vs. NetworkManager)
**Ubuntu Netplan (`/etc/netplan/01-pbr.yaml`, 2-space YAML, no tabs):**
```yaml
network:
  version: 2
  ethernets:
    enp2s0:
      addresses: [198.51.100.10/24]
      routes:
        - to: 0.0.0.0/0
          via: 198.51.100.1
          table: 100
      routing-policy:
        - from: 198.51.100.10/32
          table: 100
          priority: 100
```
- **Character/Semantic details:** `- ` introduces a YAML list item; `to: 0.0.0.0/0` (or `default`) + `table: 100` compiles to `ip route add ... table 100`, while `routing-policy:` compiles to `ip rule add ...`.

**RHEL NetworkManager (`nmcli`):**
```bash
sudo nmcli con mod enp2s0 +ipv4.routes "0.0.0.0/0 198.51.100.1 table=100"
sudo nmcli con mod enp2s0 +ipv4.routing-rules "priority 100 from 198.51.100.10/32 table 100"
```

---

## 9. Installation and Implementation

- **Debian / Ubuntu:** `sudo apt update && sudo apt install -y iproute2 traceroute mtr-tiny`
- **RHEL / Rocky / AlmaLinux:** `sudo dnf install -y iproute traceroute mtr`
- **Persistent `ip_forward` and `rp_filter`:** Write `/etc/sysctl.d/99-router.conf` (`net.ipv4.ip_forward = 1`, `net.ipv4.conf.all.rp_filter = 2`) and apply with `sudo sysctl --system`.

---

## 10. Verification and Validation

| Check | Command | Healthy Output (Validation Criteria) | Failure Indicator |
| :--- | :--- | :--- | :--- |
| **FIB LPM Decision** | `ip route get 8.8.8.8 from 198.51.100.10` | `8.8.8.8 from 198.51.100.10 via 198.51.100.1 dev enp2s0 table 100` | `Network is unreachable` or wrong `table`/`dev` |
| **RPDB Order** | `ip rule show` | Rules listed in ascending priority (`0:`, `100:`, `32766:`, `32767:`) | Missing custom rule or wrong priority |
| **Forwarding Enabled** | `sysctl net.ipv4.ip_forward` | `net.ipv4.ip_forward = 1` | `= 0` (router silently drops transit packets) |
| **Namespace Isolation** | `ip netns list` | Lists active namespaces; `ip -n ns1 -br addr` shows isolated IPs | Missing `lo` UP or missing `veth` |

---

## 11. Troubleshooting

### 10-Step Structured Engineering Diagnostic Method (Routing & Namespaces)
1. **Define the Symptom:** Local host outbound failure, transit router forwarding failure, or asymmetric multi-homed drop?
2. **Simulate Kernel Decision (`ip route get`):** Run `ip route get <dst> [from <src>] [iif <if>]` on *both* source and destination hosts.
3. **Inspect RPDB (`ip rule show`):** Verify custom PBR rules sit at priorities $< 32766$ and point to the intended table ID.
4. **Inspect Custom & `local` Tables:** `ip route show table all` — verify the target table actually has a default/prefix route.
5. **Check IP Forwarding:** `sysctl net.ipv4.ip_forward` (`1` required for transit routing) and `net.ipv6.conf.all.forwarding`.
6. **Check `rp_filter` Asymmetric Drops:** Check `sysctl net.ipv4.conf.all.rp_filter` and per-interface values (`1` drops asymmetric traffic; use `2` on multi-homed routers). Enable `log_martians = 1` temporarily to confirm drops in `dmesg`.
7. **Check Firewall `forward` Chain:** `sudo nft list ruleset` — `FORWARD` policy `drop` blocks routed traffic even when `ip_forward=1`.
8. **Capture Ingress vs. Egress (`tcpdump -nn -i any`):** Watch if packets enter `eth0` and exit `eth1`. If they exit `eth1` with no reply, check the return route on the destination!
9. **Trace Hop-by-Hop (`traceroute -n` / `mtr -rn`):** Use `-T -p 443` if ICMP/UDP probes are firewalled.
10. **Remediate & Validate:** Fix rule/route/`rp_filter`, then re-run `ip route get` and `traceroute -n`.

---

## 12. Security

- **Ingress Anti-Spoofing (`rp_filter`):** Keep `rp_filter = 1` (strict) on single-homed edge hosts to block spoofed source IPs; use `rp_filter = 2` (loose) on multi-homed routers with asymmetric paths.
- **Namespace Isolation:** Network namespaces isolate the network stack, *not* the filesystem or PIDs—combine with user/mount/PID namespaces (containers) for full workload isolation.
- **Martian Packet Logging:** Enable `net.ipv4.conf.all.log_martians = 1` temporarily during audits to log packets with impossible/spoofed source addresses to `dmesg`.

---

## 13. Advanced Engineering

- **VRF (Virtual Routing and Forwarding) vs. `ip rule`:** While `ip rule` + multiple tables handles PBR, Linux **VRF devices** (`ip link add vrf-blue type vrf table 10`) bind interfaces directly to isolated routing tables *within* the same namespace—allowing overlapping IP space (`10.0.0.0/8`) across tenant VRFs without full namespace separation.
- **ECMP L4 Hashing:** By default, Linux IPv4 ECMP hashes only L3 (`src_ip, dst_ip`), causing all TCP flows between two servers to use a single link. Set `net.ipv4.fib_multipath_hash_policy = 1` to include L4 ports (`5-tuple` hashing).

---

## 14. Practical Laboratories: Multi-Router Namespaces, Policy Routing, and `rp_filter` Fault Injection

1. **Learning Objective:** Build a 2-router namespace lab, configure Policy-Based Routing (`ip rule`), and diagnose `ip_forward=0` and missing return route failures.
2. **Required Knowledge:** D1–D3, `ip route`, `ip rule`, `ip netns`.
3. **Required Environment:** Linux host with `iproute2`, `tcpdump`, `traceroute`.
4. **Topology:**
   ```
   [ns-host (v1: 10.1.0.10/24)] <---> [ns-r1 (r1a: 10.1.0.1/24 | r1b: 10.2.0.1/24)] <---> [ns-dst (v2: 10.2.0.20/24)]
   ```
5. **Addressing Plan:** `10.1.0.0/24` (left), `10.2.0.0/24` (right).
6. **Initial Conditions:** Clean namespaces.
7. **Tasks:**
   ```bash
   sudo ip netns add ns-host && sudo ip netns add ns-r1 && sudo ip netns add ns-dst
   sudo ip link add v1 type veth peer name r1a
   sudo ip link add r1b type veth peer name v2
   sudo ip link set v1 netns ns-host
   sudo ip link set r1a netns ns-r1 && sudo ip link set r1b netns ns-r1
   sudo ip link set v2 netns ns-dst

   sudo ip -n ns-host addr add 10.1.0.10/24 dev v1 && sudo ip -n ns-host link set v1 up
   sudo ip -n ns-host route add default via 10.1.0.1

   sudo ip -n ns-r1 addr add 10.1.0.1/24 dev r1a && sudo ip -n ns-r1 link set r1a up
   sudo ip -n ns-r1 addr add 10.2.0.1/24 dev r1b && sudo ip -n ns-r1 link set r1b up
   sudo ip netns exec ns-r1 sysctl -w net.ipv4.ip_forward=1

   sudo ip -n ns-dst addr add 10.2.0.20/24 dev v2 && sudo ip -n ns-dst link set v2 up
   sudo ip -n ns-dst route add default via 10.2.0.1

   # Configure Policy Routing table 100 in ns-host for 10.2.0.0/24
   sudo ip -n ns-host route add 10.2.0.0/24 via 10.1.0.1 table 100
   sudo ip -n ns-host rule add from 10.1.0.10/32 table 100 priority 100
   ```
8. **Expected Behavior:** `ip -n ns-host route get 10.2.0.20 from 10.1.0.10` resolves via `table 100`, and `ping` + `traceroute -n 10.2.0.20` succeed in 2 hops (`10.1.0.1`, `10.2.0.20`).
9. **Verification Commands:**
   ```bash
   sudo ip -n ns-host route get 10.2.0.20 from 10.1.0.10
   sudo ip netns exec ns-host traceroute -n 10.2.0.20
   ```
10. **Failure Scenario (Fault Injection — Missing Return Route + Disabled Forwarding):**
    - Disable forwarding on `ns-r1`: `sudo ip netns exec ns-r1 sysctl -w net.ipv4.ip_forward=0`.
    - Run `ping -c 2 10.2.0.20` from `ns-host` $\to$ 100% packet loss.
    - Re-enable `ip_forward=1`, then delete `ns-dst`'s default route (`sudo ip -n ns-dst route del default`). Notice `tcpdump -ni v2` in `ns-dst` shows Echo Requests arriving, but zero Echo Replies leaving!
11. **Systematic Troubleshooting Guide:**
    - Capture on `r1a` and `r1b` simultaneously: if packets enter `r1a` and never exit `r1b`, check `ip_forward` and `rp_filter`. If they exit `r1b` and reach `v2` without reply, run `ip -n ns-dst route get 10.1.0.10`.
12. **Cleanup and Recovery:**
    ```bash
    sudo ip netns del ns-host && sudo ip netns del ns-r1 && sudo ip netns del ns-dst
    ```
13. **Further Experiments:** Add a second router `ns-r2` between `ns-host` and `ns-dst` to create an asymmetric path, then set `rp_filter=1` vs `rp_filter=2` on `ns-dst` to observe strict reverse-path drops.

---

## 15. Assessment

| Level | Evaluation Prompt |
| :--- | :--- |
| **Level 1 (Recall)** | List the three default Linux routing tables (`255`, `254`, `253`) and explain what Longest-Prefix Match means. |
| **Level 2 (Comprehension)** | Explain why `rp_filter=1` breaks asymmetric multi-homed routing and how `rp_filter=2` differs. |
| **Level 3 (Application)** | Write `ip route` and `ip rule` commands to route all traffic sourced from `192.0.2.50` out `eth1` via `192.0.2.1` using routing table `200`. |
| **Level 4 (Analysis)** | A Linux router receives packets on `eth0` (visible in `tcpdump`), has `ip_forward=1` and a valid route out `eth1`, yet `tcpdump -i eth1` shows nothing. List and test the 3 most likely kernel causes. |
| **Level 5 (Architecture)** | Design a multi-tenant Linux edge node using VRFs or `ip netns` + `veth` + ECMP (`fib_multipath_hash_policy=1`) with dual-ISP failover. |

---

## 16. References

- **RFC 791:** *Internet Protocol (IPv4)* (1981)
- **RFC 1812:** *Requirements for IP Version 4 Routers* (1995)
- **RFC 3704:** *Ingress Filtering for Multihomed Networks (uRPF)* (2004)
- **RFC 4632:** *Classless Inter-Domain Routing (CIDR)* (2006)
- **Linux man-pages:** `ip-route(8)`, `ip-rule(8)`, `ip-netns(8)`, `ip-vrf(8)`, `traceroute(8)`
- **Linux Kernel Documentation:** `Documentation/networking/ip-sysctl.rst`, `Documentation/networking/vrf.rst`
