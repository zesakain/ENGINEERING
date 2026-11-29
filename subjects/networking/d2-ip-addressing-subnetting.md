# D2: IP Addressing, Subnetting, DHCP, SLAAC, and ICMP

**Domain:** D — Network Engineering  
**Module:** D2  
**Status:** Complete  
**Prerequisites:** D1 (Physical Layer, Data Link Layer, and Ethernet)  

---

## 1. Introduction and Problem Definition

Layer 2 Ethernet provides delivery only within a single broadcast domain. If every host on Earth shared one flat Layer 2 Ethernet, every ARP broadcast would interrupt every CPU on the planet, and every switch would need billions of flat 48-bit MAC entries in CAM memory. Scaling to billions of devices across heterogeneous networks requires a **universal Layer 3 (Network Layer) logical addressing and forwarding abstraction** decoupled from physical hardware.

### Mental Model: Street Addresses vs. Passport Numbers
- A **MAC address** (Layer 2) is like a passport number: globally unique to the hardware, permanently burned in, but *tells you nothing about where the device is located*. You cannot route a letter to "Passport #52:54:00:1a:2b:3c" without searching the whole world.
- An **IP address** (Layer 3) is like a postal address (`Country / City / Street / House`): it is **topological** and **hierarchical**. Routers only need to know how to reach `192.0.2.0/24` (the street), not every individual host on it—and if a server moves to a different datacenter, it gets a new IP address from the new topology.

### The Core Problems Solved by IP (IPv4 & IPv6)
1. **Hierarchical Addressing & Aggregation:** Splitting an address into a **Network Prefix** and a **Host/Interface Identifier** enables **CIDR** route aggregation, keeping global Internet routing tables tractable (~950,000 IPv4 prefixes instead of 4 billion host routes).
2. **End-to-End Packet Delivery Across Heterogeneous Links:** IP encapsulates payloads into packets with uniform headers (TTL/Hop Limit to prevent infinite routing loops, Protocol/Next Header to demultiplex L4 transports).
3. **IPv4 Address Exhaustion:** 32-bit IPv4 ($\approx 4.29 \times 10^9$ addresses) was exhausted by global growth, driving **CIDR**, **VLSM**, **RFC 1918 private addressing + NAT**, and ultimately **128-bit IPv6** ($\approx 3.4 \times 10^{38}$ addresses).
4. **Zero-Touch Host Configuration:** Manual IP assignment does not scale. **DHCP (IPv4/IPv6)** and **SLAAC (IPv6)** automate address, prefix, gateway, and DNS provisioning.
5. **Control & Diagnostics:** **ICMP** and **ICMPv6** report unreachable destinations, TTL expiration, and Path MTU limits back to senders.

---

## 2. History and Terminology

### Evolution
- **1981 (RFC 791, RFC 792):** IPv4 and ICMP standardized. Early IPv4 used **classful** boundaries (Class A `/8` = 16.7M hosts, Class B `/16` = 65,534 hosts, Class C `/24` = 254 hosts). An organization needing 300 hosts was forced to take a `/16`, wasting 65,200+ addresses!
- **1993 (RFC 1518 / RFC 1519, later RFC 4632):** **Classless Inter-Domain Routing (CIDR)** eliminated rigid class boundaries, introducing slash notation (`/N`) and **Variable Length Subnet Masking (VLSM)** + route aggregation.
- **1993–1997 (RFC 1541 $\to$ RFC 2131):** **DHCP** evolved from BOOTP to dynamically lease IPv4 addresses and options.
- **1998 (RFC 2460) $\to$ 2017 (RFC 8200):** **IPv6** introduced a fixed 40-byte header, removed router fragmentation and header checksums, and mandated **ICMPv6 (RFC 4443)** and **SLAAC (RFC 4862)**.

### Layer 3 Addressing Mechanics and Protocol Principles

Rather than treating IP addressing as an isolated glossary, trace how packets navigate logical networks through mathematical masking and control protocols:
- **Classless Inter-Domain Routing (`CIDR`) & Subnetting**: Bitwise `AND` masking between a 32-bit IPv4 address and a prefix length (`/N`) cleanly separates the hierarchical network prefix from the local host identifier. Variable Length Subnet Masking (`VLSM`) enables organizations to divide a parent prefix into unequal child subnets matching precise host counts without wasting address space.
- **Loop Prevention via Packet Lifespans (`TTL` & Hop Limit)**: Because network topologies can suffer transient routing loops, every IP header contains a counter—Time to Live (`TTL`) in IPv4, Hop Limit in IPv6. Every router decrementing this field drops the packet and emits an ICMP Time Exceeded message when it reaches `0`, guaranteeing packets never circulate indefinitely.
- **IPv6 Scope Architecture (`GUA`, `ULA`, `LLA`)**: IPv6 structures its 128-bit space into explicit scopes: Global Unicast Addresses (`GUA`, `2000::/3`) routable across the public Internet; Unique Local Addresses (`ULA`, `fd00::/8`) for private enterprise routing; and Link-Local Addresses (`LLA`, `fe80::/10`), which are kernel-mandatory on every IPv6 interface for local link communication.
- **Interface Identifiers and `EUI-64`**: An IPv6 `/64` host interface can self-generate its host portion by inserting the fixed 16-bit pattern `ff:fe` into the middle of its 48-bit MAC address and flipping the universal/local bit (`EUI-64`), or by generating randomized stable privacy addresses (RFC 7217).
- **Automated Address Assignment (`DHCP` & `SLAAC`)**: Hosts acquire network configuration either statefully through Dynamic Host Configuration Protocol (`DHCP` / `DHCPv6`) or statelessly through Stateless Address Autoconfiguration (`SLAAC`, RFC 4862), where routers periodically broadcast ICMPv6 Router Advertisements announcing local network prefixes.
- **Network Control and Feedback (`ICMP` & `ICMPv6`)**: Fundamental diagnostic signaling (echo request/reply), error reporting (destination unreachable, packet too big for PMTUD), and layer 2 neighbor discovery run inside `ICMP` (IPv4 protocol 1) and `ICMPv6` (IPv6 next header 58). Blocking ICMP blindly breaks path MTU discovery and neighbor resolution.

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
- **Version:** `4` (4 bits). **IHL:** Header length in 32-bit words (typically `5` = 20 bytes; max `15` = 60 bytes).
- **Flags:** Bit 0 reserved (`0`), Bit 1 **DF (Don't Fragment)**, Bit 2 **MF (More Fragments)**.
- **TTL:** Decremented by every router; triggers ICMP Time Exceeded (Type 11, Code 0) when reaching `0`, preventing infinite L3 loops.
- **Protocol:** Demultiplexes L4 (`1` = ICMP, `6` = TCP, `17` = UDP, `47` = GRE, `50` = ESP).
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
- **Why Simpler & Faster in Hardware:** Fixed 40-byte length (no `IHL` parsing), **no Header Checksum** (L2 FCS and L4 pseudo-header checksums handle integrity), and **no fragmentation fields** in the base header (routers *never* fragment IPv6 packets; fragmentation is an optional **Extension Header `44`** created only by the source host).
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

### Binary Subnetting & VLSM Calculations (Step-by-Step)

**Problem:** How does a kernel know whether `192.168.10.140` is in the same subnet as `192.168.10.130/26`?

**Mechanism (Bitwise AND):**
A `/26` mask has 26 leading `1` bits and $32 - 26 = 6$ trailing `0` bits:
- Mask in binary: `11111111.11111111.11111111.11000000` = `255.255.255.192`.
- Block size in the 4th octet: $2^{32-26} = 2^6 = 64$ (or $256 - 192 = 64$).
- `192.168.10.130` (`...10000010`) `AND` `255.255.255.192` (`...11000000`) = `...10000000` = **`.128` (Network ID)**.
- `192.168.10.140` (`...10001100`) `AND` `255.255.255.192` (`...11000000`) = `...10000000` = **`.128` (Same Network ID!)**.
- Broadcast address = Network ID `OR` inverted mask (`00111111` = `63`): $128 + 63 = \mathbf{.191}$.
- Usable hosts: $2^h - 2 = 64 - 2 = 62$ (`.129`–`.190`).
  *(Edge cases: `/31` point-to-point RFC 3021 has 2 usable hosts and no broadcast; `/32` is a single host route.)*

**Minimal VLSM Worked Example:** Carve `192.168.10.0/24` (always allocate **largest subnet first** to avoid alignment fragmentation!):
1. **Dept A (100 hosts):** Needs $\ge 102$ IPs $\to$ $2^7 = 128$ ($h=7 \implies /25$): `192.168.10.0/25` (usable `.1`–`.126`, broadcast `.127`).
2. **Dept B (50 hosts):** Needs $\ge 52$ IPs $\to$ $2^6 = 64$ ($h=6 \implies /26$): `192.168.10.128/26` (usable `.129`–`.190`, broadcast `.191`).
3. **Dept C (20 hosts):** Needs $\ge 22$ IPs $\to$ $2^5 = 32$ ($h=5 \implies /27$): `192.168.10.192/27` (usable `.193`–`.222`, broadcast `.223`).
4. **P2P Link (2 hosts):** `/30` ($2^2=4$, 2 usable) or `/31` (RFC 3021): `192.168.10.224/30` (usable `.225`–`.226`, broadcast `.227`).

### IPv6 Interface ID (IID) Generation
1. **Modified EUI-64 (Binary Deconstruction):**
   - Start with 48-bit MAC: `52:54:00:1a:2b:3c`.
   - Split in half and insert `ff:fe`: `52:54:00:ff:fe:1a:2b:3c`.
   - Flip the **7th bit** (the `U/L` bit from D1!): Byte 0 is `0x52` = `0101 0010`. Flipping bit 1 (`0x02`) yields `0101 0000` = `0x50`.
   - Result: `5054:00ff:fe1a:2b3c` (e.g., `fe80::5054:ff:fe1a:2b3c`).
2. **Stable Opaque IIDs (RFC 7217):** Modern Linux (`NetworkManager` / `systemd-networkd`) hashes `SHA256(Prefix, Interface, NetID, Secret)` so hardware MACs are never leaked off-link while keeping addresses deterministic per network.
3. **Temporary Privacy Extensions (RFC 8981):** Generates rotating random IIDs for outbound client connections to prevent cross-site tracking.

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

- **DHCP Relay (IP Helper):** Because `DHCPDISCOVER` is an L2 broadcast, routers drop it at subnet boundaries. A **DHCP Relay Agent** (`dhcrelay` / switch `ip helper-address`) listens on UDP 67, writes its own interface IP into the `giaddr` (Gateway IP) field so the server knows which pool to allocate from, and unicasts the packet to a central DHCP server.
- **SLAAC (RFC 4862):** Host generates `fe80::...` LLA, runs DAD, and sends **Router Solicitation (RS, ICMPv6 133)** to `ff02::2` (all routers). Router replies with **Router Advertisement (RA, ICMPv6 134)** containing:
  - Prefix (e.g., `2001:db8:1::/64`)
  - **`A=1` (Autonomous):** Host self-assigns an IPv6 address from this prefix via SLAAC.
  - **`M` (Managed) & `O` (Other):** `M=1` tells host to use stateful DHCPv6 for addresses; `O=1` tells host to use DHCPv6 for DNS/NTP.
  - **RDNSS (RFC 8106):** Embeds DNS server IPs directly in the RA, eliminating DHCPv6 entirely on SLAAC-only networks.

---

## 5. Internal Mechanisms

### Kernel Address & ICMP Processing
- **IPv4 Secondary Addresses & `IFA_F_SECONDARY`:** Linux allows multiple IPs per interface (`ip addr add`). The first address in a subnet is the *primary*; subsequent ones in the same subnet are tagged `secondary`. Outbound packets use the primary address unless `src` is specified in the route. **Failure Mode:** Deleting the *primary* IPv4 address deletes all *secondary* addresses in that subnet unless `net.ipv4.conf.<if>.promote_secondaries = 1` is set (default on modern Linux).
- **IPv6 Address Scopes & Source Address Selection (RFC 6724):** Kernel evaluates `scope` (`host`, `link`, `global`) and `preferred_lft` / `valid_lft`. Deprecated addresses (`preferred_lft 0`) are never chosen for new outbound connections but still accept inbound packets for graceful draining.
- **ICMP Rate Limiting:** Linux rate-limits outbound ICMP errors (`net.ipv4.icmp_ratelimit = 1000` ms, `net.ipv4.icmp_ratemask`) to prevent CPU exhaustion and reflection amplification. This explains why `traceroute` sometimes sees `*` at a busy Linux router!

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

### Quick Reference (13-Dimension Summary)

#### Tool 1: `ip addr` (`iproute2`)
1. **Binary identity:** `/usr/sbin/ip`, package `iproute2`.
2. **Purpose:** Assigns, inspects, and deletes IPv4/IPv6 addresses, labels, lifetimes, and broadcast addresses.
3. **Syntax:** `ip [-4|-6] addr { show | add | del | flush } [IFADDR] dev STRING`.
4. **Options:** `-4`/`-6`, `-br` (brief), `-j` (JSON), `scope {global|link|host}`, `valid_lft`/`preferred_lft`.
5. **Input:** CLI arguments; Netlink `RTM_NEWADDR`/`RTM_DELADDR`/`RTM_GETADDR`.
6. **Output:** Interface index, flags, addresses, scopes, lifetimes to `stdout`.
7. **Side effects:** Auto-inserts/removes connected subnet routes in `main` and `local` tables.
8. **Permissions:** `show` unprivileged; `add`/`del`/`flush` require `CAP_NET_ADMIN`.
9. **Exit codes:** `0` success; `1` syntax error; `2` kernel rejection (`File exists`).
10. **Verification:** `ip -br addr show dev <iface>`, `ip route show table local`.
11. **Error diagnosis:** `Cannot assign requested address` (invalid syntax or `disable_ipv6=1`).
12. **Discovery:** `ip addr help`, `man 8 ip-address`.
13. **Distro notes:** Identical across Debian/Ubuntu and RHEL-family.

#### Tool 2: `ping` (`iputils`)
1. **Binary identity:** `/usr/bin/ping`, package `iputils-ping` (Debian/Ubuntu) or `iputils` (RHEL).
2. **Purpose:** Measures L3 reachability, RTT, jitter, and loss via ICMP Echo Request/Reply.
3. **Syntax:** `ping [-4|-6] [-c count] [-i interval] [-I iface] [-M do|dont|want] [-s size] [-n] dest`.
4. **Options:** `-4`/`-6`, `-c N`, `-I <iface|ip>`, `-M do` (DF bit), `-s N` (payload bytes), `-n` (numeric).
5. **Input:** Destination hostname/IP and CLI flags.
6. **Output:** Per-packet `icmp_seq`, `ttl`, `time` (ms), plus min/avg/max/mdev summary to `stdout`.
7. **Side effects:** Sends ICMP packets on the wire; triggers ARP/NDP if uncached.
8. **Permissions:** Unprivileged via `net.ipv4.ping_group_range` `SOCK_DGRAM` `IPPROTO_ICMP` (or `CAP_NET_RAW`).
9. **Exit codes:** `0` at least one reply; `1` zero replies; `2` DNS/argument/socket error.
10. **Verification:** `0% packet loss`, expected `ttl` (Linux `64`, Windows `128`, Cisco `255`).
11. **Error diagnosis:** `Network is unreachable` (no route); `Destination Host Unreachable` (ARP/NDP failed).
12. **Discovery:** `ping -h`, `man 8 ping`.
13. **Distro notes:** `ping6` is symlinked/deprecated in favor of `ping -6`.

---

### Full 10-Part Command Pedagogy: `ip addr`

#### A. Problem & Motivation
Legacy `ifconfig` could only show one primary IPv4 address per interface unless you created clunky `eth0:0` alias interfaces, and it had poor IPv6 lifetime visibility. `ip addr` natively manages multiple IPv4/IPv6 addresses, scopes, and lifetimes on a single interface via RTNETLINK.

#### B. Command Identity
- **Binary:** `/usr/sbin/ip`
- **Package:** `iproute2` (Debian/Ubuntu), `iproute` (RHEL)
- **Subsystem:** `RTNETLINK` (`RTM_NEWADDR`, `RTM_DELADDR`, `RTM_GETADDR`)

#### C. Syntax Grammar
```text
ip [ -4 | -6 | -br | -j ] addr { show [ dev DEV ] | add IFADDR dev DEV [ valid_lft SEC ] [ preferred_lft SEC ] | del IFADDR dev DEV | flush dev DEV }
```

#### D. Token-by-Token Explanation of a Real Command
Command:
```bash
sudo ip addr add 192.0.2.10/24 brd + dev enp1s0
```
- `sudo`: Elevates to `CAP_NET_ADMIN`.
- `ip addr add`: Invokes Netlink `RTM_NEWADDR`.
- `192.0.2.10/24`: Assigns IP `192.0.2.10` **and** tells the kernel the subnet mask is `/24` (`255.255.255.0`), automatically creating a connected route for `192.0.2.0/24` in the `main` table.
- `brd +`: Tells `ip` to automatically calculate the directed broadcast address (`192.0.2.255`) from the prefix (without `brd +`, `ip` leaves broadcast unset `0.0.0.0` on older kernels/configs!).
- `dev enp1s0`: Target interface.

#### E. Engineering Decision Analysis
- **Always include `/N` (`192.0.2.10/24`), never omit the mask:** Omitting `/N` defaults to `/32`, which assigns the IP without any connected subnet route—breaking communication with the local gateway!
- **Draining an IPv6 VIP gracefully:** Use `ip addr change 2001:db8::10/64 dev enp1s0 preferred_lft 0` so existing connections continue working while new outbound connections stop sourcing from it.

#### F. Input / Output Semantics
- `ip addr show` displays:
  - `scope global` (routable), `scope link` (`fe80::`), `scope host` (`127.0.0.1`).
  - `dynamic` (DHCP/SLAAC), `tentative` (DAD in progress), `dadfailed` (duplicate IP detected!), `deprecated` (`preferred_lft 0`).

#### G. Reproducible Execution & Observation
```bash
$ ip -br addr show dev enp1s0
enp1s0           UP             192.0.2.10/24 2001:db8:1::10/64 fe80::5054:ff:fe1a:2b3c/64
```

#### H. Variations & Counterexamples
- **Flush all IPv4 addresses on an interface:** `sudo ip -4 addr flush dev enp1s0`
- **Counterexample (Missing Mask):** `sudo ip addr add 192.0.2.10 dev enp1s0` assigns `192.0.2.10/32`! Pinging `192.0.2.1` then fails with `Network is unreachable` because no `/24` connected route was created.

#### I. Verification & Troubleshooting
- Always check `ip route show dev enp1s0` after `ip addr add` to confirm the `proto kernel scope link` subnet route was inserted.

#### J. Discovery & Transfer
- `man 8 ip-address`; identical flags work inside namespaces via `ip -n <ns> addr ...`.

---

### Full 10-Part Command Pedagogy: `ping`

#### A. Problem & Motivation
When a service fails to connect, you must isolate Layer 3 IP reachability and path latency from Layer 4 TCP/UDP port or application failures. `ping` sends ICMP Echo Requests (`Type 8` IPv4 / `Type 128` IPv6) directly to the kernel IP stack of the target, bypassing TCP/UDP ports entirely.

#### B. Command Identity
- **Binary:** `/usr/bin/ping`
- **Package:** `iputils-ping` (Debian/Ubuntu), `iputils` (RHEL)
- **Subsystem:** `IPPROTO_ICMP` (`SOCK_DGRAM`) or `SOCK_RAW`

#### C. Syntax Grammar
```text
ping [ -4 | -6 ] [ -n ] [ -c COUNT ] [ -i INTERVAL ] [ -I IFACE|SRC_IP ] [ -M do|dont|want ] [ -s PAYLOAD_BYTES ] [ -W TIMEOUT ] DESTINATION
```

#### D. Token-by-Token Explanation of a Real Command
Command:
```bash
ping -4 -n -c 4 -M do -s 1472 192.0.2.1
```
- `-4`: Forces IPv4 resolution/probing (prevents DNS AAAA from testing IPv6 unintentionally).
- `-n`: Numeric output only—disables reverse PTR DNS lookups (prevents 5-second stalls per line when DNS is broken).
- `-c 4`: Sends exactly 4 Echo Requests and exits (mandatory in scripts/automation).
- `-M do`: Sets the IPv4 **DF (Don't Fragment)** bit (`IP_PMTUDISC_DO`), turning `ping` into a Path MTU Discovery probe.
- `-s 1472`: Sets ICMP payload to 1472 bytes ($1472 + 8\text{ ICMP} + 20\text{ IPv4} = 1500\text{ B}$).
- `192.0.2.1`: Target IPv4 address.

#### E. Engineering Decision Analysis
- **Why `-n` is a reflex for senior engineers:** Without `-n`, `ping` performs a blocking reverse DNS lookup (`PTR`) for every responding hop/IP. If DNS is down—which is often *why* you are troubleshooting—`ping` appears to hang.
- **When `ping` fails, is the host down?** Not necessarily! Cloud firewalls and security groups often drop ICMP Echo (`Type 8`), while TCP 443 works. Always corroborate with `arping` (L2) or `nc -zv` / `traceroute -T` (L4).

#### F. Input / Output Semantics
- `ttl=64` (0 hops away from a Linux host), `ttl=53` (11 hops away from a Linux host), `ttl=118` (10 hops away from a Windows host, initial TTL 128).

#### G. Reproducible Execution & Observation
```bash
$ ping -n -c 3 192.0.2.1
PING 192.0.2.1 (192.0.2.1) 56(84) bytes of data.
64 bytes from 192.0.2.1: icmp_seq=1 ttl=64 time=0.412 ms
64 bytes from 192.0.2.1: icmp_seq=2 ttl=64 time=0.389 ms
64 bytes from 192.0.2.1: icmp_seq=3 ttl=64 time=0.401 ms

--- 192.0.2.1 ping statistics ---
3 packets transmitted, 3 received, 0% packet loss, time 2042ms
rtt min/avg/max/mdev = 0.389/0.400/0.412/0.009 ms
```

#### H. Variations & Counterexamples
- **IPv6 Link-Local Ping (requires `%iface` zone index):** `ping -6 -n -c 2 fe80::1%enp1s0`
- **Counterexample (Omitting `%iface` on Link-Local):** `ping -6 fe80::1` fails with `ping: connect: Invalid argument` because `fe80::/10` is ambiguous across all interfaces on the host.

#### I. Verification & Troubleshooting
- Exit code `0` = at least 1 reply; exit code `1` = 100% loss. In shell healthchecks, use `ping -n -c 1 -W 2 192.0.2.1 >/dev/null`.

#### J. Discovery & Transfer
- `man 8 ping`; `fping` allows parallel sweeping of entire subnets (`fping -g 192.0.2.0/24`).

---

## 8. Configuration Language

### `systemd-networkd` `.network` Format (`/etc/systemd/network/10-eth0.network`) — Character & Semantic Level

```ini
# /etc/systemd/network/10-eth0.network
[Match]
Name=enp1s0

[Network]
Address=192.0.2.10/24
Address=2001:db8:1::10/64
Gateway=192.0.2.1
DNS=1.1.1.1
IPv6AcceptRA=yes
```

- **Character-level lexical rules:**
  - `[Section]`: Square brackets denote section headers (`[Match]`, `[Network]`, `[Address]`, `[Route]`).
  - `=`: Key-value delimiter; **no spaces** around `=` by convention (though `systemd` trims whitespace around `=`).
  - `/`: Mandatory CIDR prefix separator in `Address=` (`192.0.2.10/24`); omitting `/N` defaults to `/32` or `/128`!
  - `#` or `;`: Comment characters (must start the line).
  - **Multi-value keys:** Repeating `Address=` or `DNS=` appends to a list; an empty assignment (`DNS=`) resets the list.
- **Semantic behavior & precedence:**
  - Files in `/etc/systemd/network/` are evaluated in **lexicographical order** (`10-*.network` before `20-*.network`).
  - **First-Match-Wins:** The *first* `.network` file whose `[Match]` section matches an interface claims that interface exclusively—subsequent `.network` files are ignored for that interface!
  - **Validation:** `networkctl status <iface>`, `journalctl -u systemd-networkd`. Reload without dropping links via `sudo networkctl reload`.

---

## 9. Installation and Implementation

### Debian/Ubuntu vs. RHEL-Family Addressing Implementation
1. **Debian (`ifupdown`):** `/etc/network/interfaces`
   ```text
   auto enp1s0
   iface enp1s0 inet static
       address 192.0.2.10/24
       gateway 192.0.2.1
       dns-nameservers 1.1.1.1
   ```
   Apply: `sudo systemctl restart networking` (or `sudo ifreload -a` with `ifupdown2`).
2. **Ubuntu (`Netplan`):** `/etc/netplan/01-static.yaml` (`mode 0600`), using `addresses: [192.0.2.10/24]` and `routes: [{to: default, via: 192.0.2.1}]` (note `gateway4:` is deprecated in modern Netplan in favor of `routes:`). Apply: `sudo netplan try`.
3. **RHEL 9 (`NetworkManager`):**
   ```bash
   sudo nmcli con mod "enp1s0" ipv4.addresses 192.0.2.10/24 ipv4.gateway 192.0.2.1 \
     ipv4.dns 1.1.1.1 ipv4.method manual
   sudo nmcli con up "enp1s0"
   ```
   Persisted to `/etc/NetworkManager/system-connections/enp1s0.nmconnection` (`root:root`, `0600`).

---

## 10. Verification and Validation

| Check | Command | Expected Output (Validation Criteria) | Failure Indicator |
| :--- | :--- | :--- | :--- |
| **IPv4/IPv6 Addresses** | `ip -br addr` | `enp1s0 UP 192.0.2.10/24 2001:db8:1::10/64 fe80::.../64` | Missing IP or `/32` mask instead of `/24` |
| **DAD Status (IPv6)** | `ip -6 addr show dev enp1s0` | Absence of `tentative` or `dadfailed` flags | `dadfailed` (IPv6 address collision on LAN) |
| **ICMPv4 Reachability** | `ping -n -c 3 192.0.2.1` | `3 packets transmitted, 3 received, 0% packet loss` | `Network is unreachable` or `100% packet loss` |
| **ICMPv6 Link-Local** | `ping -6 -n -c 3 fe80::1%enp1s0` | Replies using zone index `%enp1s0` | `Invalid argument` (missing `%iface`) |
| **DHCP Lease Info** | `networkctl status enp1s0` or `nmcli dev show enp1s0` | Shows `Address`, `Gateway`, `DNS`, and `DHCP4` lease server | APIPA `169.254.x.x` (DHCP server unreachable) |

---

## 11. Troubleshooting

### 10-Step Structured Engineering Diagnostic Method (IP & Addressing Focus)
1. **Define the Symptom:** Distinguish single-host failure, subnet-wide failure, or IPv4-only vs. IPv6-only failure.
2. **Verify Interface & Carrier:** `ip -br link` (`UP,LOWER_UP`).
3. **Inspect Assigned IPs & Masks:** `ip -br addr` — verify the prefix length (`/24` vs `/25` vs `/32`) matches the gateway and peers.
4. **Check for IPv4/IPv6 Collisions:** Look for `dadfailed` in `ip -6 addr`; run `arping -D -I <if> <ip>` for IPv4 duplicate detection.
5. **Verify Kernel Connected Route:** `ip route get <target_ip>` — confirms whether the kernel treats the target as on-link or via gateway.
6. **Test Local Gateway Reachability:** `ping -n -c 3 <gateway_ip>`. If it fails, inspect `ip neigh` (`INCOMPLETE` = L2/ARP issue).
7. **Diagnose DHCP Timeouts:** Run `tcpdump -ni <if> port 67 or port 68` to see if `DHCPDISCOVER` leaves and whether `DHCPOFFER` returns (check DHCP Relay `giaddr` if server is remote).
8. **Diagnose SLAAC Failures:** Verify `sysctl net.ipv6.conf.<if>.accept_ra` (`1` for hosts, `2` if forwarding is enabled!), and capture RAs with `tcpdump -ni <if> icmp6 and 'ip6[40] == 134'`.
9. **Check Firewall ICMP Filtering:** Ensure `nftables` does not drop `icmpv6` Types `133–136` (NDP/SLAAC) or Type `2` (PMTUD).
10. **Remediate & Validate:** Fix mask/RA/DHCP relay, renew lease (`networkctl renew <if>`), and validate with `ping -n -c 3`.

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

## 14. Practical Laboratories: VLSM Subnetting, IPv6 SLAAC, and Subnet Mask Mismatch Fault Injection

1. **Learning Objective:** Implement a VLSM addressing plan and IPv6 ULA across namespaces, then inject and diagnose a classic asymmetric subnet mask mismatch.
2. **Required Knowledge:** D1, binary subnetting, `ip addr`, `ping`.
3. **Required Environment:** Linux host with `iproute2`, `tcpdump`, `nftables`.
4. **Topology:**
   ```
   [ns-a (va: 10.10.0.10/25)] <---> [ns-b (vb: 10.10.0.20/25)]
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
