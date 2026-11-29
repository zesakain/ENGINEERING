# D2: IP Addressing, Subnetting, DHCP, SLAAC, and ICMP

**Domain:** D — Network Engineering  
**Module:** D2  
**Status:** Complete  
**Prerequisites:** D1 (Physical Layer, Data Link Layer, and Ethernet)  

---

## 1. Introduction and Problem Definition

Layer 2 Ethernet provides delivery only within a single broadcast domain. Scaling to billions of devices across heterogeneous networks requires a **universal Layer 3 (Network Layer) logical addressing and forwarding abstraction** decoupled from physical hardware.

### The Core Problems Solved by IP (IPv4 & IPv6)
1. **Hierarchical Addressing & Aggregation:** Flat 48-bit MAC addresses cannot be aggregated geographically or topologically; routers would need billions of host entries. IP addresses split into a **Network Prefix** and a **Host/Interface Identifier**, enabling hierarchical routing tables via **CIDR**.
2. **End-to-End Packet Delivery Across Heterogeneous Links:** IP encapsulates payloads into packets with uniform headers (TTL/Hop Limit to prevent infinite routing loops, Protocol/Next Header to demultiplex L4 transports).
3. **IPv4 Address Exhaustion:** 32-bit IPv4 ($\approx 4.29 \times 10^9$ addresses) was exhausted by global growth, driving **CIDR**, **VLSM**, **RFC 1918 private addressing + NAT**, and ultimately **128-bit IPv6** ($\approx 3.4 \times 10^{38}$ addresses).
4. **Zero-Touch Host Configuration:** Manual IP assignment does not scale. **DHCP (IPv4/IPv6)** and **SLAAC (IPv6)** automate address, prefix, gateway, and DNS provisioning.
5. **Control & Diagnostics:** **ICMP** and **ICMPv6** report unreachable destinations, TTL expiration, and Path MTU limits back to senders.

---

## 2. History and Terminology

### Evolution
- **1981 (RFC 791, RFC 792):** IPv4 and ICMP standardized. Early IPv4 used **classful** boundaries (Class A `/8`, B `/16`, C `/24`), which wasted massive address blocks.
- **1993 (RFC 1518 / RFC 1519, later RFC 4632):** **Classless Inter-Domain Routing (CIDR)** eliminated rigid class boundaries, introducing slash notation (`/N`) and **Variable Length Subnet Masking (VLSM)** + route aggregation.
- **1993–1997 (RFC 1541 $\to$ RFC 2131):** **DHCP** evolved from BOOTP to dynamically lease IPv4 addresses.
- **1998 (RFC 2460) $\to$ 2017 (RFC 8200):** **IPv6** introduced a fixed 40-byte header, removed router fragmentation, and mandated **ICMPv6 (RFC 4443)** and **SLAAC (RFC 4862)**.

### Canonical Vocabulary
| Term | Definition |
| :--- | :--- |
| **CIDR** | Classless Inter-Domain Routing (`A.B.C.D/N` prefix notation) |
| **VLSM** | Variable Length Subnet Masking (carving a prefix into unequal-sized subnets) |
| **TTL / Hop Limit** | 8-bit counter decremented by 1 at each L3 router; packet dropped at `0` |
| **GUA** | Global Unicast Address (IPv6 `2000::/3`, globally routable) |
| **ULA** | Unique Local Address (IPv6 `fc00::/7`, specifically `fd00::/8`, private/non-routed) |
| **LLA** | Link-Local Address (IPv6 `fe80::/10`, mandatory on every IPv6 interface, non-routable) |
| **EUI-64** | 64-bit Extended Unique Identifier derived by inserting `ff:fe` into a 48-bit MAC |
| **DHCP** | Dynamic Host Configuration Protocol (UDP 67/68 for IPv4; UDP 546/547 for IPv6) |
| **SLAAC** | Stateless Address Autoconfiguration (IPv6 hosts self-assign via Router Advertisements) |
| **ICMP / ICMPv6** | Internet Control Message Protocol (IPv4 Protocol `1`; IPv6 Next Header `58`) |

---

## 3. Fundamentals

### IPv4 Header (RFC 791 — 20 Bytes Minimum)
```
 0                   1                   2                   3
 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|Version|  IHL  |  DSCP     |ECN|          Total Length         |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|         Identification        |Flags|      Fragment Offset    |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|  Time to Live |    Protocol   |         Header Checksum       |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                       Source Address                          |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                    Destination Address                        |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                    Options (if IHL > 5)                       |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
```
- **Version:** `4` (4 bits). **IHL:** Header length in 32-bit words (typically `5` = 20 bytes).
- **Flags:** Bit 0 reserved (`0`), Bit 1 **DF (Don't Fragment)**, Bit 2 **MF (More Fragments)**.
- **TTL:** Decremented by every router; triggers ICMP Time Exceeded (Type 11) when reaching `0`.
- **Protocol:** `1` (ICMP), `6` (TCP), `17` (UDP), `47` (GRE), `50` (ESP).
- **Header Checksum:** Covers *only* the IPv4 header; must be recomputed at every hop because TTL changes.

### IPv6 Header (RFC 8200 — 40 Bytes Fixed)
```
 0                   1                   2                   3
 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|Version| Traffic Class |           Flow Label                  |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|         Payload Length        |  Next Header  |   Hop Limit   |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                                                               |
+                         Source Address                        +
|                                                               |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                                                               |
+                      Destination Address                      +
|                                                               |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
```
- **No Header Checksum:** L2 FCS and L4 pseudo-header checksums handle integrity, eliminating per-hop recalculation.
- **No Fragmentation Fields in Base Header:** Routers *never* fragment IPv6 packets; fragmentation is an optional **Extension Header (Next Header `44`)** created only by the source host.
- **Next Header:** Points either to an Extension Header (Hop-by-Hop `0`, Routing `43`, Fragment `44`) or directly to L4 (`6` TCP, `17` UDP, `58` ICMPv6).

### Special-Purpose IPv4 & IPv6 Ranges
| Scope | IPv4 Range | IPv6 Range | Notes |
| :--- | :--- | :--- | :--- |
| **Loopback** | `127.0.0.0/8` | `::1/128` | Host-local only |
| **Link-Local** | `169.254.0.0/16` (APIPA, RFC 3927) | `fe80::/10` (RFC 4291) | Non-routable; IPv6 LLA is mandatory on every interface |
| **Private / ULA** | `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` (RFC 1918) | `fc00::/7` (`fd00::/8` + 40-bit random Global ID, RFC 4193) | Internal networks |
| **CGNAT** | `100.64.0.0/10` (RFC 6598) | N/A | Carrier-Grade NAT shared space |
| **Global Unicast** | Public unicast | `2000::/3` | Internet-routable |
| **Multicast** | `224.0.0.0/4` | `ff00::/8` | `ff02::1` (all nodes), `ff02::2` (all routers) |

### Binary Subnetting & VLSM Calculations
For an IPv4 prefix with mask `/N`:
- **Host bits:** $h = 32 - N$
- **Total addresses:** $2^h$
- **Usable host addresses:** $2^h - 2$ (subtracting Network ID and Directed Broadcast; exception: `/31` point-to-point RFC 3021 has 2 usable, `/32` is a single host).
- **Block size in the interesting octet:** $256 - \text{MaskOctet}$ (or $2^{(8 - (N \bmod 8))}$).

**VLSM Example:** Carve `192.168.10.0/24` for:
1. Dept A (100 hosts) $\to$ needs $\ge 102$ IPs $\to$ `2^7 = 128` $\to$ `/25`: `192.168.10.0/25` (usable `.1`–`.126`, broadcast `.127`).
2. Dept B (50 hosts) $\to$ needs $\ge 52$ IPs $\to$ `2^6 = 64` $\to$ `/26`: `192.168.10.128/26` (usable `.129`–`.190`, broadcast `.191`).
3. Dept C (20 hosts) $\to$ needs $\ge 22$ IPs $\to$ `2^5 = 32` $\to$ `/27`: `192.168.10.192/27` (usable `.193`–`.222`, broadcast `.223`).
4. P2P Link (2 hosts) $\to$ `/30`: `192.168.10.224/30` (usable `.225`–`.226`, broadcast `.227`).

### IPv6 Interface ID (IID) Generation
1. **Modified EUI-64:** Take 48-bit MAC `52:54:00:1a:2b:3c`, split in half, insert `ff:fe` $\to$ `52:54:00:ff:fe:1a:2b:3c`, flip the 7th bit (U/L bit: `0x52` `01010010` $\to$ `0x50` `01010000`) $\to$ `5054:00ff:fe1a:2b3c`.
2. **Stable Opaque IIDs (RFC 7217):** Modern Linux (`NetworkManager` / `systemd-networkd`) hashes `(Prefix, Interface, Secret)` to avoid leaking hardware MACs while keeping addresses stable per network.
3. **Temporary Privacy Extensions (RFC 8981):** Generates rotating random IIDs for outbound client connections.

---

## 4. Architecture

### DHCP (DORA) vs. IPv6 SLAAC
```mermaid
sequenceDiagram
    participant C as Client (0.0.0.0)
    participant S as DHCP Server (UDP 67)
    Note over C,S: IPv4 DHCP (DORA)
    C->>S: DHCPDISCOVER (Broadcast 255.255.255.255)
    S->>C: DHCPOFFER (Unicast/Broadcast: IP, Mask, GW, DNS, Lease)
    C->>S: DHCPREQUEST (Broadcast: Accepts Offer)
    S->>C: DHCPACK (Confirms Lease)
```

- **DHCP Relay (IP Helper):** Because `DHCPDISCOVER` is L2 broadcast, routers do not forward it. A **DHCP Relay Agent** (`dhcrelay` / switch `ip helper-address`) listens on UDP 67, sets the `giaddr` field to its own interface IP, and unicasts the packet to a central DHCP server.
- **SLAAC (RFC 4862):** Host generates `fe80::...` LLA, runs DAD, sends **Router Solicitation (RS, ICMPv6 133)** to `ff02::2`. Router replies with **Router Advertisement (RA, ICMPv6 134)** containing prefix (e.g., `2001:db8:1::/64`), `A=1` (Autonomous SLAAC), `M` (Managed DHCPv6), `O` (Other config/DNS via DHCPv6), and optional **RDNSS (RFC 8106)** DNS servers.

---

## 5. Internal Mechanisms

### Kernel Address & ICMP Processing
- **IPv4 Secondary Addresses & `IFA_F_SECONDARY`:** Linux allows multiple IPs per interface (`ip addr add`). The first address in a subnet is the *primary*; subsequent ones in the same subnet are *secondary*. Outbound packets use the primary address unless `src` is specified in the route.
- **IPv6 Address Scopes & Source Address Selection (RFC 6724):** Kernel evaluates `scope` (`host`, `link`, `global`) and `preferred_lft` / `valid_lft`. Deprecated addresses (`preferred_lft 0`) are not chosen for new outbound connections but still accept inbound packets.
- **ICMP Rate Limiting:** Linux rate-limits outbound ICMP errors (`net.ipv4.icmp_ratelimit = 1000` ms, `net.ipv4.icmp_ratemask`) to prevent CPU exhaustion and reflection amplification.

---

## 6. Dependencies

| Dependency | Component | Why It Is Required |
| :--- | :--- | :--- |
| **Kernel Subsystems** | `net/ipv4/`, `net/ipv6/` (`af_inet`, `af_inet6`, `icmp.c`) | IPv4/IPv6 packet processing, FIB, ICMP/ICMPv6 |
| **Userspace Tools** | `iproute2` (`ip addr`), `iputils` (`ping`), `isc-dhcp-client` / `dhcpcd` | Address assignment, ICMP probing, DHCP state machine |
| **Router Daemon (IPv6)** | `radvd` or `systemd-networkd` (`IPv6SendRA=yes`) | Emits ICMPv6 Router Advertisements for SLAAC |
| **Capabilities** | `CAP_NET_ADMIN` (for `ip addr`), `CAP_NET_RAW` (for `ping` raw sockets) | Modifying kernel IP state / sending raw ICMP packets |

---

## 7. Command-Line Interface

### Tool 1: `ip addr` (`ipaddress`)
1. **Binary identity:** `/usr/sbin/ip`, package `iproute2`.
2. **Purpose & problem solved:** Assigns, inspects, and deletes IPv4/IPv6 protocol addresses, labels, lifetimes, and broadcast addresses on network interfaces.
3. **Syntax grammar:** `ip [ -4 | -6 ] addr { show | add | del | flush } [ IFADDR ] dev STRING`.
4. **Options & modifiers:**
   - `-4` / `-6`: Restrict output to IPv4 or IPv6.
   - `-br`: Brief single-line summary (`ip -br addr`).
   - `-j`: JSON output for automation.
   - `scope { global | link | host }`: Filter or set address scope.
   - `valid_lft` / `preferred_lft`: Control IPv6 address lifetimes.
5. **Input:** CLI arguments; Netlink `RTM_NEWADDR` / `RTM_DELADDR` / `RTM_GETADDR`.
6. **Output:** Interface index, flags, addresses, scopes, and lifetimes to `stdout`; Netlink errors to `stderr`.
7. **Side effects:** Immediately adds/removes kernel IP addresses and auto-inserts/removes connected subnet routes in the `main` and `local` routing tables.
8. **Permissions:** `show` is unprivileged; `add`/`del`/`flush` require `CAP_NET_ADMIN` or `root`.
9. **Exit status:** `0` success; `1` syntax error; `2` kernel rejection (e.g., `RTNETLINK answers: File exists` on duplicate IP).
10. **Verification:** `ip -br addr show dev <iface>`, `ip route show table local`.
11. **Error diagnosis:** `RTNETLINK answers: Cannot assign requested address` (invalid prefix/syntax or IPv6 disabled via `sysctl net.ipv6.conf.<if>.disable_ipv6=1`).
12. **Discovery:** `ip addr help`, `man 8 ip-address`.
13. **Distribution/version notes:** Identical `iproute2` semantics across Debian/Ubuntu and RHEL-family.

### Tool 2: `ping`
1. **Binary identity:** `/usr/bin/ping` (modern `iputils` unifies IPv4 and IPv6 into one binary), package `iputils-ping` (Debian/Ubuntu) or `iputils` (RHEL).
2. **Purpose & problem solved:** Measures L3 reachability, round-trip time (RTT), jitter, and packet loss using ICMP Echo Request/Reply (Type 8/0 for IPv4; Type 128/129 for IPv6).
3. **Syntax grammar:** `ping [-4|-6] [-c count] [-i interval] [-I interface] [-M do|dont|want] [-s packetsize] [-W timeout] destination`.
4. **Options & modifiers:**
   - `-4` / `-6`: Force IPv4 or IPv6.
   - `-c N`: Stop after `N` packets (critical in scripts; otherwise runs infinitely).
   - `-I <iface|src_ip>`: Bind source interface or IP (mandatory for IPv6 link-local `fe80::...%eth0`).
   - `-M do`: Set IPv4 `DF` bit / disable IPv6 fragmentation for PMTUD testing.
   - `-s N`: ICMP payload size in bytes (total IPv4 packet = `N + 28`).
   - `-n`: Numeric output only (skip reverse DNS PTR lookups, which otherwise stall output when DNS is broken).
5. **Input:** Destination hostname/IP and CLI flags.
6. **Output:** Per-packet `icmp_seq`, `ttl`, `time` (ms), plus min/avg/max/mdev summary to `stdout`.
7. **Side effects:** Sends ICMP packets on the wire; triggers ARP/NDP resolution if neighbor is not cached.
8. **Permissions:** Historically `setuid root` or `CAP_NET_RAW`; modern Linux uses `net.ipv4.ping_group_range` sysctl allowing unprivileged `SOCK_DGRAM` `IPPROTO_ICMP` sockets.
9. **Exit status:** `0` if at least one reply received; `1` if zero replies received; `2` on DNS/argument/socket error.
10. **Verification:** Check `0% packet loss` and expected `ttl` (Linux default initial TTL = `64`, Windows = `128`, Cisco = `255`).
11. **Error diagnosis:** `Network is unreachable` (no route); `Destination Host Unreachable` (ARP/NDP failed at local or gateway hop); `100% packet loss` (firewall drop or missing return route).
12. **Discovery:** `ping -h`, `man 8 ping`.
13. **Distribution/version notes:** `ping6` is deprecated/symlinked to `ping` in modern `iputils` on both Debian 12 and RHEL 9.

---

## 8. Configuration Language

### `systemd-networkd` `.network` Format (`/etc/systemd/network/10-eth0.network`)
- **Parser & Reload:** `systemd-networkd` daemon; reloaded via `networkctl reload` or `systemctl restart systemd-networkd`.
- **Lexical Structure:** INI-style `[Section]` headers, `Key=Value` pairs, `#` or `;` comments.
- **Data Types:** CIDR strings (`192.0.2.10/24`), booleans (`yes`/`no`), enums (`DHCP=ipv4`, `DHCP=yes`), durations (`10s`).
- **Precedence:** Files in `/etc/systemd/network/` are processed in **lexicographical order** (`10-*.network` before `20-*.network`). The *first* `.network` file whose `[Match]` section matches an interface claims it exclusively.
- **Validation:** `networkctl status <iface>`, `systemd-analyze verify` (for units); syntax errors are logged to `journalctl -u systemd-networkd` and the malformed directive is ignored.

```ini
[Match]
Name=enp1s0

[Network]
Address=192.0.2.10/24
Address=2001:db8:1::10/64
Gateway=192.0.2.1
DNS=1.1.1.1
IPv6AcceptRA=yes
```

---

## 9. Installation and Implementation

### Debian/Ubuntu vs. RHEL-Family Addressing Implementation
1. **Debian (ifupdown):** `/etc/network/interfaces`
   ```text
   auto enp1s0
   iface enp1s0 inet static
       address 192.0.2.10/24
       gateway 192.0.2.1
       dns-nameservers 1.1.1.1
   ```
2. **Ubuntu (Netplan):** `/etc/netplan/01-static.yaml` (`addresses: [192.0.2.10/24]`, `routes: [{to: default, via: 192.0.2.1}]`), applied via `sudo netplan try`.
3. **RHEL 9 (NetworkManager):**
   ```bash
   sudo nmcli con mod "enp1s0" ipv4.addresses 192.0.2.10/24 ipv4.gateway 192.0.2.1 \
     ipv4.dns 1.1.1.1 ipv4.method manual
   sudo nmcli con up "enp1s0"
   ```
   Persisted to `/etc/NetworkManager/system-connections/enp1s0.nmconnection` (`0600`).

---

## 10. Verification

| Check | Command | Expected Output |
| :--- | :--- | :--- |
| **IPv4/IPv6 Addresses** | `ip -br addr` | `enp1s0 UP 192.0.2.10/24 2001:db8:1::10/64 fe80::.../64` |
| **DAD Status (IPv6)** | `ip -6 addr show dev enp1s0` | Absence of `tentative` or `dadfailed` flags |
| **ICMPv4 Reachability** | `ping -n -c 3 192.0.2.1` | `3 packets transmitted, 3 received, 0% packet loss` |
| **ICMPv6 Link-Local** | `ping -6 -n -c 3 fe80::1%enp1s0` | Replies using zone index `%enp1s0` |
| **DHCP Lease Info** | `networkctl status enp1s0` or `nmcli dev show enp1s0` | Shows `Address`, `Gateway`, `DNS`, and `DHCP4` lease server |

---

## 11. Troubleshooting

1. **Duplicate IP / IPv6 `dadfailed`:** Check `ip -6 addr` for `dadfailed`. Run `arping -D -I enp1s0 <ip>` (IPv4) to detect another host replying for the same IP.
2. **Wrong Subnet Mask:** Host `192.168.1.10/24` trying to reach `192.168.1.200/25` treats `.200` as on-link (sends ARP), while `.200/25` treats `.10` as off-link (sends to gateway). Fix masks to match on all hosts in the broadcast domain.
3. **SLAAC Not Working:** Verify `net.ipv6.conf.<if>.accept_ra` is `1` (or `2` if forwarding is enabled!), verify `ICMPv6` (Types 133–136) is not blocked by `nftables`, and inspect RAs with `tcpdump -ni <if> icmp6 and 'ip6[40] == 134'`.
4. **DHCP Timeout:** Capture UDP 67/68 (`tcpdump -ni <if> port 67 or port 68`) to see if `DHCPDISCOVER` leaves and whether `DHCPOFFER` returns.

---

## 12. Security

- **ICMPv6 Filtering Pitfall:** Never blindly drop all `icmpv6` in firewalls! Dropping ICMPv6 breaks **NDP** (Types 135/136), **SLAAC** (Types 133/134), and **PMTUD** (Type 2). Allow ICMPv6 Types `1, 2, 3, 4, 128, 129, 133, 134, 135, 136`.
- **ICMP Redirects (Type 5):** Attackers can spoof ICMP Redirects to alter host routing tables. Disable in sysctl: `net.ipv4.conf.all.accept_redirects = 0` and `net.ipv6.conf.all.accept_redirects = 0`.
- **DHCP Starvation & Rogue DHCP Servers:** Attackers exhaust pool leases with spoofed MACs or offer themselves as default gateway. Mitigate on switches via **DHCP Snooping** (`ip dhcp snooping`) and port MAC limits.

---

## 13. Advanced Engineering

- **IPv6 Dual-Stack & Happy Eyeballs (RFC 8305):** Modern clients race IPv6 and IPv4 `SYN`s (with a ~250 ms head start for IPv6) so broken IPv6 connectivity degrades gracefully to IPv4—which can mask broken IPv6 in production unless monitored explicitly with `ping -6` and `curl -6`.
- **IPv4 `/31` Point-to-Point Links (RFC 3021):** Saves 50% of IPv4 space on router-to-router links by eliminating network and broadcast addresses. Linux natively supports `/31` on point-to-point and Ethernet interfaces.
- **Anycast Addressing:** Assigning the *exact same* IP prefix to multiple geographically distributed servers (e.g., `1.1.1.1`, `8.8.8.8`, root DNS); BGP routes clients to the topologically nearest node.

---

## 14. Laboratory: VLSM Subnetting, IPv6 SLAAC, and Subnet Mask Mismatch Fault Injection

1. **Learning Objective:** Implement a VLSM addressing plan and IPv6 SLAAC across namespaces, then inject and diagnose a classic subnet mask mismatch and blocked ICMPv6 RA.
2. **Required Knowledge:** D1, binary subnetting, `ip addr`, `ping`.
3. **Required Environment:** Linux host with `iproute2`, `tcpdump`, `nftables`, `radvd` (optional, or manual RA/static IPv6).
4. **Topology:**
   ```
   [ns-a (va: 10.10.0.10/25)] <---> [ns-b (vb: 10.10.0.200/25)]
   ```
5. **Addressing Plan:**
   - Subnet 1 (`10.10.0.0/25`): `.1`–`.126` (Broadcast `.127`)
   - Subnet 2 (`10.10.0.128/25`): `.129`–`.254` (Broadcast `.255`)
   - IPv6 ULA: `fd00:10::/64`
6. **Initial Conditions:** No `ns-a` or `ns-b` namespaces exist.
7. **Tasks:**
   ```bash
   sudo ip netns add ns-a && sudo ip netns add ns-b
   sudo ip link add va type veth peer name vb
   sudo ip link set va netns ns-a && sudo ip link set vb netns ns-b
   sudo ip netns exec ns-a ip addr add 10.10.0.10/25 dev va
   sudo ip netns exec ns-a ip addr add fd00:10::10/64 dev va
   sudo ip netns exec ns-a ip link set va up

   sudo ip netns exec ns-b ip addr add 10.10.0.20/25 dev vb
   sudo ip netns exec ns-b ip addr add fd00:10::20/64 dev vb
   sudo ip netns exec ns-b ip link set vb up
   ```
8. **Expected Behavior:** Both `ping -c 2 10.10.0.20` and `ping -6 -c 2 fd00:10::20` from `ns-a` succeed.
9. **Verification Commands:**
   ```bash
   sudo ip netns exec ns-a ping -n -c 2 10.10.0.20
   sudo ip netns exec ns-a ping -6 -n -c 2 fd00:10::20
   ```
10. **Failure Scenario (Fault Injection — Asymmetric Subnet Mask Mismatch):**
    Change `ns-b` to `/24` while keeping `ns-a` at `/25`, and change `ns-b`'s IP to `10.10.0.200/24`:
    ```bash
    sudo ip netns exec ns-b ip addr flush dev vb
    sudo ip netns exec ns-b ip addr add 10.10.0.200/24 dev vb
    ```
    Now ping `10.10.0.200` from `ns-a`: fails with `Network is unreachable` (if no default route) or routes to GW, whereas `ns-b` pinging `10.10.0.10` sends an ARP Request on-link!
11. **Systematic Troubleshooting Guide:**
    - Inspect `ip -br addr` on both endpoints: notice `/25` vs `/24`.
    - Run `ip route get 10.10.0.200` in `ns-a` vs `ip route get 10.10.0.10` in `ns-b` to prove asymmetric forwarding decisions.
12. **Cleanup and Recovery:** `sudo ip netns del ns-a && sudo ip netns del ns-b`
13. **Further Experiments:** Inject a `nftables` drop on `icmpv6 type nd-neighbor-solicit` in `ns-b` and observe `ip -6 neigh` entering `FAILED` state.

---

## 15. Assessment

| Level | Evaluation Prompt |
| :--- | :--- |
| **Level 1 (Recall)** | State the size of the IPv4 base header vs. IPv6 base header, and list the three RFC 1918 private ranges. |
| **Level 2 (Comprehension)** | Explain why IPv6 removed the header checksum and router-side fragmentation from the base header. |
| **Level 3 (Application)** | Given `172.16.32.0/20`, calculate the network address, broadcast address, and usable range of the 3rd `/23` subnet. |
| **Level 4 (Analysis)** | Diagnose why an IPv6 host obtains an `fe80::` address but never receives a `2001:db8::` SLAAC address on a router-connected LAN. |
| **Level 5 (Architecture)** | Design an enterprise IPv4 + IPv6 dual-stack addressing plan with VLSM, ULA/GUA allocation, DHCPv4/SLAAC+RDNSS, and ICMPv6 security policy. |

---

## 16. References

- **RFC 791:** *Internet Protocol (IPv4)* (1981)
- **RFC 792:** *Internet Control Message Protocol (ICMP)* (1981)
- **RFC 1918:** *Address Allocation for Private Internets* (1996)
- **RFC 2131:** *Dynamic Host Configuration Protocol (DHCP)* (1997)
- **RFC 2460 / RFC 8200:** *Internet Protocol, Version 6 (IPv6) Specification* (1998 / 2017)
- **RFC 4291:** *IP Version 6 Addressing Architecture* (2006)
- **RFC 4443:** *Internet Control Message Protocol (ICMPv6)* (2006)
- **RFC 4632:** *Classless Inter-Domain Routing (CIDR)* (2006)
- **RFC 4862:** *IPv6 Stateless Address Autoconfiguration (SLAAC)* (2007)
- **RFC 6598:** *IANA-Reserved IPv4 Prefix for Shared Address Space (CGNAT)* (2012)
- **RFC 8415:** *Dynamic Host Configuration Protocol for IPv6 (DHCPv6)* (2018)
- **Linux man-pages:** `ip-address(8)`, `ping(8)`, `icmp(7)`, `ipv6(7)`
