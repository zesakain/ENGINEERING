# D4: Linux Routing Subsystem, Policy Routing, and Network Namespaces

**Domain:** D — Network Engineering  
**Module:** D4  
**Status:** Complete  
**Prerequisites:** D1 (Ethernet), D2 (IP Addressing & Subnetting), D3 (Transport & Analysis)  

---

## 1. Introduction and Problem Definition

A host with multiple network interfaces—or a Linux router forwarding traffic between subnets—must decide *which* egress interface and *which* next-hop MAC/IP address should receive every outbound or forwarded packet. Furthermore, modern multi-tenant hosts, containers, and VPN gateways require **isolated network stacks** on a single kernel.

### Problems Solved
1. **Longest-Prefix Match (LPM) Forwarding:** When multiple routes match a destination IP (e.g., `0.0.0.0/0`, `10.0.0.0/8`, `10.20.30.0/24`), the Forwarding Information Base (FIB) must deterministically select the most specific prefix in $O(\log N)$ or better time.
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

### Canonical Vocabulary
| Term | Definition |
| :--- | :--- |
| **FIB** | Forwarding Information Base (kernel routing table structure, `fib_trie`) |
| **LPM** | Longest-Prefix Match (most specific `/N` mask wins; `/32` beats `/24` beats `/0`) |
| **Metric** | Tie-breaker integer for identical prefixes (lowest metric wins) |
| **PBR** | Policy-Based Routing (selecting routing tables via `ip rule` criteria) |
| **RPDB** | Routing Policy Database (ordered list of `ip rule` entries evaluated top-down) |
| **`rp_filter`** | Reverse Path Filtering (RFC 3704 ingress anti-spoofing check; `0`=off, `1`=strict, `2`=loose) |
| **`netns`** | Linux Network Namespace (isolated kernel network stack instance) |
| **`veth`** | Virtual Ethernet pair (bidirectional in-kernel pipe connecting two namespaces/bridges) |

---

## 3. Fundamentals

### Route Selection Tie-Breaking Order (Within a Single Table)
1. **Longest Prefix Length (`/N`):** `10.1.2.128/25` beats `10.1.2.0/24` beats `0.0.0.0/0`.
2. **Lowest Metric (`metric`):** If two routes have the *exact same* prefix `/N` (e.g., two `default` routes), the lower metric wins.
3. **ECMP (Equal-Cost Multi-Path):** Multiple `nexthop`s with equal prefix and metric hash flows (`L3` or `L4` 5-tuple via `net.ipv4.fib_multipath_hash_policy`).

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
   - `1` (**Strict Mode**, default on many distros): When a packet arrives on `eth0` from `Src IP`, the kernel performs a reverse FIB lookup for `Src IP`. If the best route back to `Src IP` does *not* exit `eth0`, the packet is **silently dropped**! This breaks **asymmetric routing** and multi-homed PBR unless set to `2` (**Loose Mode**: accepts if `Src IP` is reachable via *any* interface) or `0`.
   - Note: Linux evaluates `max(conf.all.rp_filter, conf.<iface>.rp_filter)`.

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

### Tool 1: `ip route`, `ip rule`, `ip netns`
1. **Binary identity:** `/usr/sbin/ip`, package `iproute2`.
2. **Purpose & problem solved:** Manages the kernel FIB (`ip route`), RPDB (`ip rule`), and network namespaces (`ip netns`).
3. **Syntax grammar:**
   - `ip [-4|-6] route { show | get | add | replace | del | flush } PREFIX [ via GW ] [ dev IFACE ] [ metric N ] [ table ID ]`
   - `ip [-4|-6] rule { show | add | del } SELECTOR action [ table ID ] [ pref N ]`
   - `ip netns { list | add | del | exec NAME CMD }`
4. **Options & modifiers:**
   - `ip route get <dst> [from <src>] [iif <if>]`: Simulates exact kernel FIB + RPDB lookup without sending a packet!
   - `ip route replace`: Idempotently adds or updates a route (prefer over `add` in scripts).
   - `ip route show table all`: Displays `main`, `local`, and custom tables together.
   - `ip -n <ns> ...`: Shorthand for `ip netns exec <ns> ip ...` (works for any `ip` subcommand!).
5. **Input:** CLI arguments; `/etc/iproute2/rt_tables` for table name-to-ID mapping.
6. **Output:** Routing entries (`dst via gw dev iface proto kernel|static metric N`), rule priorities, or namespace names to `stdout`; Netlink errors to `stderr`.
7. **Side effects:** Immediate kernel FIB/RPDB/namespace creation/mutation. `ip netns add` bind-mounts `/run/netns/<name>`.
8. **Permissions:** `show`/`get` are unprivileged; `add`/`del`/`replace` and `ip netns add/exec` require `CAP_NET_ADMIN` / `root`.
9. **Exit status:** `0` success; `1` syntax error; `2` Netlink error (`Nexthop has invalid gateway` when gateway IP is not on-link).
10. **Verification:** `ip route get <target>`, `ip rule show`, `ip netns identify <pid>`.
11. **Error diagnosis:** `RTNETLINK answers: Network is unreachable` (gateway in `via` is not reachable via any connected subnet route).
12. **Discovery:** `man 8 ip-route`, `man 8 ip-rule`, `man 8 ip-netns`.
13. **Distribution/version notes:** Newer `iproute2` stores `rt_tables` in `/usr/share/iproute2/rt_tables` with `/etc/iproute2/rt_tables` as local override (Debian 12 / RHEL 9).

### Tool 2: `traceroute`
1. **Binary identity:** `/usr/bin/traceroute`, package `traceroute`.
2. **Purpose & problem solved:** Discovers each L3 hop along a path by sending probes with incrementing `TTL` (`1, 2, 3...`) and listening for `ICMP Time Exceeded (Type 11)`.
3. **Syntax grammar:** `traceroute [-4|-6] [-n] [-I|-T|-U] [-p port] [-m max_ttl] host`.
4. **Options & modifiers:**
   - `-n`: Skip DNS PTR lookups (essential for fast output).
   - `-I`: Use ICMP Echo probes instead of default UDP.
   - `-T`: Use TCP SYN probes (`-p 443` or `-p 80` to bypass ICMP/UDP-blocking firewalls).
   - `-m N`: Max TTL hops (default `30`).
5. **Input:** Target IP/hostname and probe flags.
6. **Output:** Per-hop IP and 3 RTT measurements in ms (`* * *` = hop did not return ICMP Time Exceeded, either rate-limited or firewalled).
7. **Side effects:** Sends probing packets; TCP `-T` sends half-open `SYN`s.
8. **Permissions:** Default UDP probes work unprivileged; `-I` (ICMP) and `-T` (TCP SYN raw socket) require `root` / `CAP_NET_RAW`.
9. **Exit status:** `0` on completion; non-zero on DNS/socket error.
10. **Verification:** Final hop matches destination IP; RTT increases monotonically (unless asymmetric return path).
11. **Error diagnosis:** `!H` / `!N` / `!P` (Host/Network/Protocol Unreachable), `!X` (Admin prohibited / firewall). Single-hop `* * *` followed by normal hops indicates an intermediate router that deprioritizes ICMP generation—*not* packet loss!
12. **Discovery:** `traceroute --help`, `man 8 traceroute`.
13. **Distribution/version notes:** `mtr` (`mtr -rn <host>`) combines `ping` and `traceroute` continuously and is preferred for diagnosing intermittent packet loss.

---

## 8. Configuration Language

### 1. `/etc/iproute2/rt_tables`
- **Parser:** Read by `iproute2` (`ip route`, `ip rule`) at invocation time to map symbolic names to integers (`0–255` reserved/custom, up to `2^32-1`).
- **Syntax:** `<integer>\t<table_name>`, `#` comments.
```text
# /etc/iproute2/rt_tables
100     isp2
```

### 2. Persistent Static & Policy Routes (Netplan vs. NetworkManager)
**Ubuntu Netplan (`/etc/netplan/01-pbr.yaml`):**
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
**RHEL NetworkManager (`nmcli`):**
```bash
nmcli con mod enp2s0 +ipv4.routes "0.0.0.0/0 198.51.100.1 table=100"
nmcli con mod enp2s0 +ipv4.routing-rules "priority 100 from 198.51.100.10/32 table 100"
```

---

## 9. Installation and Implementation

- **Debian / Ubuntu:** `sudo apt install iproute2 traceroute mtr-tiny`
- **RHEL / Rocky / AlmaLinux:** `sudo dnf install iproute traceroute mtr`
- **Persistent `ip_forward` and `rp_filter`:** Write `/etc/sysctl.d/99-router.conf` (`net.ipv4.ip_forward = 1`, `net.ipv4.conf.all.rp_filter = 2`) and apply with `sudo sysctl --system`.

---

## 10. Verification

| Check | Command | Healthy Output |
| :--- | :--- | :--- |
| **FIB LPM Decision** | `ip route get 8.8.8.8 from 198.51.100.10` | `8.8.8.8 from 198.51.100.10 via 198.51.100.1 dev enp2s0 table 100` |
| **RPDB Order** | `ip rule show` | Rules listed in ascending priority (`0:`, `100:`, `32766:`, `32767:`) |
| **Forwarding Enabled** | `sysctl net.ipv4.ip_forward` | `net.ipv4.ip_forward = 1` |
| **Namespace Isolation** | `ip netns list` | Lists active namespaces; `ip -n ns1 -br addr` shows isolated IPs |

---

## 11. Troubleshooting

1. **Packets Arrive at Router (`tcpdump` on `eth0`) but Never Leave `eth1`:**
   - Check `sysctl net.ipv4.ip_forward` (`0` = dropped silently).
   - Check `sysctl net.ipv4.conf.all.rp_filter` and `net.ipv4.conf.eth0.rp_filter` (`1` = strict mode drops asymmetric traffic).
   - Check `nft list ruleset` `forward` chain policy.
2. **Asymmetric Routing / Missing Return Route:** Host A reaches Host B via Router 1, but Host B's default gateway is Router 2 (or Host B lacks a route back to Host A's subnet). Always run `ip route get <src_ip>` on the *destination* host!
3. **`Nexthop has invalid gateway`:** You tried `ip route add 10.9.0.0/24 via 192.168.5.1` when the local host has no connected route to `192.168.5.1`.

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

## 14. Laboratory: Multi-Router Namespaces, Policy Routing, and `rp_filter` Fault Injection

1. **Learning Objective:** Build a 2-router asymmetric/multi-homed namespace lab, configure Policy-Based Routing (`ip rule`), and diagnose strict `rp_filter` and `ip_forward=0` failures.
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
