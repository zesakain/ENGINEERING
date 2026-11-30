# Milestone 02: Network Fundamentals & Linux Packet Inspection

## A. Learning Objective

By the end of this milestone, you will be able to:

1. Calculate IPv4 network addresses, broadcast addresses, usable host ranges, and subnet masks using binary arithmetic and CIDR notation.
2. Trace Layer 2 (Ethernet, MAC, ARP) and Layer 3/4 (IPv4, ICMP, TCP, UDP, ports, sockets) encapsulation and Linux kernel packet flow.
3. Explain how Linux network interfaces (`ens18`–`ens21`), ARP neighbor caches, routing tables (`FIB`), and DNS stub resolution (`/etc/resolv.conf`, `/etc/hosts`) operate across the `vmbr1`–`vmbr4` bridges.
4. Perform full 10-part diagnostic analysis using `ip`, `ss`, `ping`, `tcpdump`, and `traceroute`.

---

## B. Prerequisites

- Completion of **Milestone 00** and **Milestone 01** (6 Debian 12 VMs attached to `vmbr1` `INT-MGMT`, `vmbr2` `NET-WAN`, `vmbr3` `NET-INT`, and `vmbr4` `NET-DMZ`).
- Basic understanding of binary and hexadecimal numbers.

---

## C. Conceptual Foundation

### The TCP/IP Encapsulation Stack

Data sent by an application is wrapped in headers at each layer as it descends the kernel network stack:

```text
+-------------------------------------------------------------------+
| L7 Application : HTTP / DNS / SSH Payload                         |
+-------------------------------------------------------------------+
| L4 Transport   : TCP (Src/Dst Port, Seq, Ack, Flags) or UDP       |
+-------------------------------------------------------------------+
| L3 Network     : IPv4 (Src IP, Dst IP, TTL, Protocol=6/17/1)      |
+-------------------------------------------------------------------+
| L2 Data Link   : Ethernet II (Dst MAC, Src MAC, EtherType=0x0800) |
+-------------------------------------------------------------------+
```

### Binary Subnetting & CIDR

An IPv4 address is a **32-bit unsigned integer** written as four octets (`a.b.c.d`, 8 bits each). A **CIDR prefix** (`/24`, `/26`, `/30`) specifies how many leading bits form the **Network ID**; the remaining `32 - prefix` bits form the **Host ID**.

Example: `10.0.1.10/24` (`int-mail.nusantara.id` on `vmbr3` / `NET-INT`)
- **Address**: `00001010.00000000.00000001.00001010` (`10.0.1.10`)
- **Netmask (`/24`)**: `11111111.11111111.11111111.00000000` (`255.255.255.0`)
- **Network ID** (`IP AND Mask`): `10.0.1.0` (host bits all `0`)
- **Broadcast** (`IP OR ~Mask`): `10.0.1.255` (host bits all `1`)
- **Usable Hosts**: `2^(32-24) - 2 = 254` (`10.0.1.1` – `10.0.1.254`)

| CIDR | Subnet Mask | Host Bits | Total IPs | Usable Hosts | LKS 2026 Use |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `/24` | `255.255.255.0` | 8 | 256 | 254 | `INT-MGMT` (`vmbr1`: `172.20.0.0/24`), `NET-WAN` (`vmbr2`: `200.200.200.0/24`), `NET-INT` (`vmbr3`: `10.0.1.0/24`), `NET-DMZ` (`vmbr4`: `10.0.2.0/24`), `VPN` (`10.0.10.0/24`) |
| `/25` | `255.255.255.128` | 7 | 128 | 126 | Split department subnet |
| `/26` | `255.255.255.192` | 6 | 64 | 62 | Small server VLAN |
| `/30` | `255.255.255.252` | 2 | 4 | 2 | Point-to-point router uplink |

### L2 vs. L3 Forwarding & The Default Gateway

- **Same subnet**: If `(DstIP AND Mask) == (SrcIP AND Mask)`, the host resolves `DstIP`'s MAC directly via **ARP** (`EtherType 0x0806`) and sends the Ethernet frame straight to `DstMAC` (e.g., `web-lb` `10.0.2.10` talking to `web-01` `10.0.2.11` on `vmbr4` `NET-DMZ`).
- **Different subnet**: The host checks its routing table, selects the **default gateway** (`0.0.0.0/0 via 10.0.1.254`), resolves the **gateway's MAC** via ARP, and sends the frame with `DstMAC = Gateway_MAC` and `DstIP = Remote_IP`. **IP addresses stay end-to-end; MAC addresses change at every Layer 3 hop.**

### TCP vs. UDP & Sockets

- **TCP (Protocol 6)**: Connection-oriented (3-way handshake: `SYN` -> `SYN-ACK` -> `ACK`), reliable, ordered byte stream, flow/congestion control.
- **UDP (Protocol 17)**: Connectionless datagrams, minimal 8-byte header, low latency (used by DNS, NTP, OpenVPN).
- **Socket**: Kernel endpoint identified by the 5-tuple `(proto, src_ip, src_port, dst_ip, dst_port)` (or `(proto, local_ip, local_port)` for `LISTEN` sockets).

---

## D. Internal Mechanism

### 1. Linux Kernel Packet Flow (`sk_buff`)

Inside the Linux kernel, every packet is wrapped in a `struct sk_buff` (`skb`):
1. **Ingress**: VirtIO NIC receives frame into RX ring buffer -> raises NAPI softirq (`NET_RX_SOFTIRQ`) -> driver allocates `skb`.
2. **L2/L3 Demux**: Kernel checks `EtherType` (`0x0800` IPv4, `0x0806` ARP). IPv4 packets enter `ip_rcv()` -> Netfilter `PREROUTING` -> **Routing Decision** (`ip_route_input_noref()`).
3. **Local Delivery vs. Forward**:
   - If `DstIP` belongs to a local interface -> `ip_local_deliver()` -> `INPUT` -> TCP/UDP socket receive buffer -> userspace `recv()`/`read()`.
   - Otherwise -> `FORWARD` (only if `ip_forward=1`) or drop.
4. **Egress**: Userspace `send()` -> TCP/UDP -> `ip_queue_xmit()` -> Routing lookup -> `OUTPUT` -> `POSTROUTING` -> **ARP Neighbor Lookup** (`neigh_resolve_output()`): if MAC is unknown, kernel queues `skb` and transmits an ARP Request broadcast (`ff:ff:ff:ff:ff:ff`) -> NIC TX ring.

### 2. DNS Resolution Order (`/etc/nsswitch.conf`)

When an application calls `getaddrinfo("web-lb.nusantara.id", ...)`, `glibc` reads `/etc/nsswitch.conf`:
`hosts: files dns`
1. `files`: Checks `/etc/hosts` first.
2. `dns`: Sends UDP port 53 query to `nameserver` entries in `/etc/resolv.conf`.

---

## E. Architecture

```mermaid
sequenceDiagram
    participant App as "Client App (int-mail: 10.0.1.10)"
    participant Kern as "Linux Kernel Stack"
    participant ARP as "ARP / Neighbor Cache"
    participant GW as "Gateway (fw: 10.0.1.254)"

    App->>Kern: connect(10.0.2.10:80)
    Kern->>Kern: FIB Lookup: 10.0.2.10 -> default via 10.0.1.254 dev ens19
    Kern->>ARP: Lookup MAC for 10.0.1.254
    alt MAC not cached
        ARP->>GW: ARP Request: Who has 10.0.1.254? (DstMAC ff:ff:ff:ff:ff:ff)
        GW-->>ARP: ARP Reply: 10.0.1.254 is at 52:54:00:aa:bb:01
    end
    Kern->>GW: TCP SYN (SrcIP=10.0.1.10, DstIP=10.0.2.10, DstMAC=fw_ens19_MAC)
```

---

## F. Packet Processing and Transport Primitives
Diagnosing network communication failures requires understanding the precise mechanisms governing frame headers and kernel socket tables:
- **Hardware Link Addressing (`MAC Address`)**: The 48-bit IEEE 802 Layer 2 hardware identifier (`52:54:00:12:34:56`). MAC addresses govern frame delivery exclusively within a single local broadcast domain (such as an Ethernet bridge or VLAN), and are replaced at every Layer 3 router hop.
- **Classless Inter-Domain Routing (`CIDR`)**: Standardized prefix notation (`/24`, `/28`) replacing rigid historical IPv4 classes. CIDR masks define the precise boundary between network routing prefixes and host identifier bits within an IP address.
- **Address Resolution Protocol (`ARP`)**: The link-layer protocol (`RFC 826`) resolving Layer 3 IPv4 addresses to Layer 2 physical MAC addresses. The kernel caches resolved pairings inside its Neighbor Table (`ip neighbor`), aging out stale entries automatically.
- **Internet Control Message Protocol (`ICMP`)**: The control and diagnostic protocol (`RFC 792`) layered above IP. ICMP delivers feedback including network reachability (`Echo Request/Reply`), hop-limit expiration (`Time Exceeded`), and MTU path discovery (`Destination Unreachable: Fragmentation Needed`).
- **Kernel Socket Endpoints (`Socket`)**: The in-kernel communication endpoint binding a 5-tuple flow key (protocol, source IP, source port, destination IP, destination port) to an allocated process file descriptor, inspected via `ss -tulpn`.
- **Ephemeral Port Allocation**: Dynamic outbound source ports assigned by the kernel IP stack (`32768`–`60999` governed by `/proc/sys/net/ipv4/ip_local_port_range`) ensuring concurrent client connections to the same remote service port avoid socket collision.

---

## G. Command Anatomy

Every primary networking diagnostic command is analyzed across the **10-Part Command Pedagogy (A–J)**.

### Command 1: `ip` (Netlink Interface, Address, Neighbor & Route Control)

#### A. Problem & Motivation
Legacy `net-tools` (`ifconfig`, `route`, `arp`) use obsolete `ioctl()` calls that hide secondary IP addresses, policy routing tables, and VRF/namespace details. `ip` queries and mutates the Linux kernel's live Netlink network state directly and atomically.

#### B. Command Identity
- **Binary**: `/usr/sbin/ip` (part of `iproute2` package on Debian and RHEL).
- **Mechanism**: Communicates with the kernel over `AF_NETLINK` (`NETLINK_ROUTE`) sockets.
- **Privilege**: Read operations (`show`, `get`) are unprivileged; mutations (`add`, `del`, `set`) require `root` (`CAP_NET_ADMIN`).

#### C. Syntax Grammar
```text
ip [OPTIONS] OBJECT { COMMAND | help }
ip [-br] [-4|-6] addr show [dev DEV]
ip route { show | get <IP> | add <PREFIX> via <GW> dev <DEV> }
ip neigh { show | flush dev <DEV> }
```

#### D. Token-by-Token Explanation
```bash
ip -br -4 addr show dev ens19 && ip route get 10.0.2.10
```

| Token / Character | Category | Meaning & Shell / Kernel Effect |
| :--- | :--- | :--- |
| `ip` | Binary | Invokes `/usr/sbin/ip`. |
| `-br` | Global Flag | Brief tabular output (interface name, operstate, addresses on one line). |
| `-4` | Family Flag | Restricts Netlink query to `AF_INET` (IPv4), suppressing IPv6 link-local clutter. |
| `addr show` | Object + Action | Queries `RTM_GETADDR` for assigned addresses. |
| `dev ens19` | Device Filter | Filters output to interface `ens19`. |
| `&&` | Shell Operator | Runs `ip route get` only if `ip addr show` exits `0`. |
| `route get 10.0.2.10` | FIB Query | Executes an actual kernel FIB lookup (`RTM_GETROUTE`) for `10.0.2.10`, printing the exact outgoing `dev`, `via` gateway, and `src` IP. |

#### E. Engineering Decision Analysis
- **Why `ip route get <IP>` instead of `ip route show`?**: `ip route show` only lists the `main` table; `ip route get` evaluates `ip rule` policy routing, longest-prefix match, and source address selection—telling you what the kernel *will actually do*.
- **Why `-4`?**: Focuses troubleshooting on IPv4 without masking `fe80::` addresses.

#### F. I/O Semantics
- **Stdout**: Formatted interface/address/route/neighbor tables.
- **Stderr**: Netlink errors (`Cannot find device "ens19"`, `RTNETLINK answers: Network is unreachable`).
- **Exit Codes**: `0` on success; `1` on syntax/argument error; `2` on kernel Netlink error.

#### G. Reproducible Execution & Observation
```bash
ip -br -4 addr show
ip route get 10.0.2.10
```
Expected on `int-mail`: `ens18 UP 172.20.0.11/24`, `ens19 UP 10.0.1.10/24`, and `10.0.2.10 via 10.0.1.254 dev ens19 src 10.0.1.10`.

#### H. Variations & Counterexamples
- **Inspect ARP cache**: `ip neigh show dev ens19` (`REACHABLE`, `STALE`, `INCOMPLETE`, `FAILED`).
- **Counterexample**: Running `ip addr add 10.0.1.10/24 dev ens19` without updating `/etc/network/interfaces` works immediately in RAM but **vanishes on reboot**.

#### I. Verification & Troubleshooting
- If `ip link show dev ens19` lacks `LOWER_UP` (shows `NO-CARRIER`), check the Proxmox bridge/TAP state (`link_down=1`).

#### J. Discovery & Transfer
- `man ip`, `man ip-address`, `man ip-route`, `ip route help`

---

### Command 2: `ss` (Socket Statistics via `NETLINK_SOCK_DIAG`)

#### A. Problem & Motivation
When a service refuses connections, you need to know *immediately* whether any process is bound to the expected IP/port (`0.0.0.0:22` vs `127.0.0.1:22`) and how full its `Recv-Q` / `Send-Q` listen backlog is. `ss` replaces deprecated `netstat`, reading kernel socket structures directly via Netlink instead of slowly parsing `/proc/net/tcp`.

#### B. Command Identity
- **Binary**: `/usr/bin/ss` (part of `iproute2`).
- **Mechanism**: Queries `AF_NETLINK` (`NETLINK_SOCK_DIAG` / `tcp_diag` / `udp_diag`).
- **Privilege**: Socket list is unprivileged; `-p` (process PID/name) requires `root` (`sudo`) to read `/proc/<pid>/fd/` of other users' processes.

#### C. Syntax Grammar
```text
ss [OPTIONS] [state STATE] [FILTER_EXPRESSION]
```

#### D. Token-by-Token Explanation
```bash
sudo ss -tulnp state listening '( sport = :22 or sport = :9000 )'
```

| Token / Character | Category | Meaning & Shell / Kernel Effect |
| :--- | :--- | :--- |
| `ss` | Binary | Invokes `/usr/bin/ss`. |
| `-t` / `-u` | Protocol Flags | Include TCP (`-t`) and UDP (`-u`) sockets. |
| `-l` | State Flag | Show `LISTEN` sockets only. |
| `-n` | Numeric Flag | Print numeric ports/IPs (skip `/etc/services` and PTR DNS lookups). |
| `-p` | Process Flag | Resolve owning process (`users:(("sshd",pid=...,fd=3))`). |
| `state listening` | State Filter | Filters sockets in the `TCP_LISTEN` state. |
| `'...'` | Single Quotes | **Protects `(`, `)`, `=`, `:`, and spaces from Bash subshell/globbing expansion.** |
| `sport = :9000` | Filter Expression | Matches local/source port `9000` (`:` prefixes port numbers in `ss` filter grammar). |

#### E. Engineering Decision Analysis
- **Why `-n`?**: Without `-n`, `ss` performs blocking DNS PTR and `/etc/services` lookups, slowing output and hiding non-standard ports behind service names.
- **Why single-quote the filter?**: Unquoted `(` triggers a Bash syntax error (`syntax error near unexpected token '('`).

#### F. I/O Semantics
- **Stdout**: Columns `Netid`, `State`, `Recv-Q`, `Send-Q`, `Local Address:Port`, `Peer Address:Port`, `Process`.
- **Exit Codes**: `0` on success; `1`–`255` on invalid filter syntax.

#### G. Reproducible Execution & Observation
```bash
sudo ss -tulnp
```
Expected: `sshd` listening on `0.0.0.0:22` and `[::]:22`.

#### H. Variations & Counterexamples
- **Established connections**: `ss -tnp state established`
- **Counterexample**: Running `ss -tlpn` *without* `sudo` as `lksadmin` omits the `users:(...)` column for `root`-owned daemons like `sshd`.

#### I. Verification & Troubleshooting
- If `Local Address:Port` shows `127.0.0.1:9000` instead of `0.0.0.0:9000`, remote hosts on `vmbr1` (`INT-MGMT`) cannot connect.

#### J. Discovery & Transfer
- `man ss`, `ss --help`

---

### Command 3: `ping` (ICMP Echo Reachability & RTT Diagnostics)

#### A. Problem & Motivation
Before debugging higher-layer protocols (DNS, HTTP, SSH), engineers must verify basic Layer 3 bidirectional IP reachability and measure round-trip latency/packet loss. `ping` sends `ICMP Echo Request` (`Type 8`) packets and measures `ICMP Echo Reply` (`Type 0`) responses.

#### B. Command Identity
- **Binary**: `/usr/bin/ping` (from `iputils-ping` on Debian and RHEL).
- **Mechanism**: Opens an ICMP socket (`SOCK_DGRAM` `IPPROTO_ICMP` or `SOCK_RAW`), sets `TTL`, and measures kernel/monotonic timestamps.

#### C. Syntax Grammar
```text
ping [-c COUNT] [-I IFACE_OR_IP] [-W TIMEOUT_SEC] [-s SIZE] <DESTINATION>
```

#### D. Token-by-Token Explanation
```bash
ping -c 4 -I ens19 -W 2 10.0.2.11
```

| Token / Character | Category | Meaning & Shell / Kernel Effect |
| :--- | :--- | :--- |
| `ping` | Binary | Invokes `/usr/bin/ping`. |
| `-c 4` | Count Flag | Sends exactly 4 Echo Requests and exits (essential in scripts/labs; default on Linux is infinite). |
| `-I ens19` | Interface Bind | Binds socket to `ens19` (`SO_BINDTODEVICE`) so traffic cannot accidentally leave `ens18` (`MGMT`). |
| `-W 2` | Timeout Flag | Waits at most 2 seconds for each reply. |
| `10.0.2.11` | Target IP | Destination IPv4 address (`web-01` in `NET-DMZ`). |

#### E. Engineering Decision Analysis
- **Why `-I ens19` on multi-homed hosts?**: Guarantees you are testing the data-plane path (`vmbr3`/`vmbr4`) rather than leaking onto `vmbr1` (`INT-MGMT`).

#### F. I/O Semantics
- **Stdout**: Per-packet `icmp_seq`, `ttl`, `time=X ms`, and summary packet-loss/RTT statistics.
- **Exit Codes**: `0` if >= 1 reply received; `1` if 0 replies received (100% loss); `2` on DNS resolution failure or invalid socket/interface.

#### G. Reproducible Execution & Observation
```bash
ping -c 2 -I ens19 10.0.2.11
```
Expected: `2 packets transmitted, 2 received, 0% packet loss`, `ttl=64` (same subnet) or `ttl=63` (routed through `fw`).

#### H. Variations & Counterexamples
- **DF-bit MTU test**: `ping -M do -s 1472 -c 2 10.0.2.11` (tests 1500-byte MTU without fragmentation: `1472 + 20 IP + 8 ICMP = 1500`).
- **Counterexample**: Omitting `-c` inside a non-interactive script hangs the script forever until killed.

#### I. Verification & Troubleshooting
- `From <local_ip> icmp_seq=1 Destination Host Unreachable` -> Local **ARP failure** (Layer 2).
- `100% packet loss` with no ICMP error -> Silent firewall drop or missing return route.

#### J. Discovery & Transfer
- `man ping`, `ping -h`

---

### Command 4: `tcpdump` (Kernel `AF_PACKET` + BPF Wire Sniffer)

#### A. Problem & Motivation
When packets disappear between two VMs, `ping` only tells you *that* they failed—not *where* or *why* (wrong MAC, wrong VLAN/bridge, missing ARP reply, or firewall drop). `tcpdump` captures raw Ethernet frames directly at the kernel NIC ring boundary.

#### B. Command Identity
- **Binary**: `/usr/bin/tcpdump` (uses `libpcap`).
- **Mechanism**: Opens an `AF_PACKET` (`SOCK_RAW`) socket and compiles the filter expression into **cBPF** bytecode attached via `setsockopt(SO_ATTACH_FILTER)` so unmatched packets are dropped inside the kernel before copying to userspace.
- **Privilege**: Requires `root` (`CAP_NET_RAW`).

#### C. Syntax Grammar
```text
tcpdump [-i IFACE] [-nn] [-e] [-c COUNT] [-w FILE.pcap] ['BPF_FILTER']
```

#### D. Token-by-Token Explanation
```bash
sudo tcpdump -i ens19 -nn -e -c 10 'icmp or (tcp port 9000)'
```

| Token / Character | Category | Meaning & Shell / Kernel Effect |
| :--- | :--- | :--- |
| `sudo tcpdump` | Binary + Priv | Opens `AF_PACKET` raw socket with `CAP_NET_RAW`. |
| `-i ens19` | Interface | Captures on `ens19` (use `-i any` on multi-homed `fw` to watch all interfaces via Linux cooked capture). |
| `-nn` | Numeric Flag | Disables **both** IP-to-DNS (`-n`) and port-to-service-name (`-nn`) resolution. |
| `-e` | Link-Layer Flag | Prints Layer 2 Ethernet header (Source MAC, Dest MAC, EtherType `0x0800`/`0x0806`). |
| `-c 10` | Count Limit | Stops cleanly after capturing 10 matching packets. |
| `'icmp or (tcp port 9000)'` | Quoted BPF Filter | Single quotes protect `(` `)` and spaces from Bash; `libpcap` compiles this into kernel BPF instructions. |

#### E. Engineering Decision Analysis
- **Why `-nn`?**: Prevents `tcpdump` from generating its own DNS PTR queries on port 53 while you are trying to debug network traffic!
- **Why `-e`?**: Essential for proving whether a frame was sent to `ff:ff:ff:ff:ff:ff` (broadcast), a peer MAC (L2), or `fw`'s gateway MAC (L3).

#### F. I/O Semantics
- **Stdout**: Timestamped decoded packet summaries (or binary `.pcap` file when `-w` is used).
- **Stderr**: Capture header (`listening on ens19, link-type EN10MB...`) and final `packets captured / received by filter / dropped by kernel` summary.
- **Exit Codes**: `0` on clean capture completion; non-zero on invalid BPF syntax or missing interface.

#### G. Reproducible Execution & Observation
```bash
sudo tcpdump -i ens19 -nn -e -c 4 'arp or icmp'
```
Expected: Shows `ARP, Request who-has ...` / `ARP, Reply ...` and `ICMP echo request` / `ICMP echo reply` with exact MACs.

#### H. Variations & Counterexamples
- **Save and replay**: `sudo tcpdump -i ens19 -w /tmp/cap.pcap` then `tcpdump -r /tmp/cap.pcap -nn -e`.
- **Counterexample**: Running `tcpdump -i any -e` uses Linux `SLL` cooked headers (no full Ethernet Src/Dst MAC pair like `-i ens19` provides).

#### I. Verification & Troubleshooting
- Check `dropped by kernel` count on exit; if non-zero, tighten the BPF filter or write raw packets with `-w`.

#### J. Discovery & Transfer
- `man tcpdump`, `man pcap-filter`

---

### Command 5: `traceroute` (TTL-Expiry Hop-by-Hop Path Discovery)

#### A. Problem & Motivation
In a multi-homed topology (`INT` -> `fw` -> `DMZ` / `WAN`), a packet might leave a host but get routed onto the wrong plane (`MGMT` `172.20.0.0/24` instead of `NET-INT` `10.0.1.0/24`). `traceroute` reveals every Layer 3 router hop along the path.

#### B. Command Identity
- **Binary**: `/usr/bin/traceroute` (`traceroute` package on Debian/RHEL).
- **Mechanism**: Sends probes starting with IPv4 `TTL=1`, incrementing `TTL` by `1` for each hop. Every Layer 3 router decrements `TTL`; when `TTL` hits `0`, the router drops the packet and returns `ICMP Time Exceeded` (`Type 11, Code 0`).

#### C. Syntax Grammar
```text
traceroute [-n] [-I|-T] [-m MAX_HOPS] [-w WAIT_SEC] <DESTINATION>
```

#### D. Token-by-Token Explanation
```bash
traceroute -n -I -m 15 200.200.200.100
```

| Token / Character | Category | Meaning & Shell / Kernel Effect |
| :--- | :--- | :--- |
| `traceroute` | Binary | Invokes `/usr/bin/traceroute`. |
| `-n` | Numeric Flag | Prints raw IP addresses instead of slow PTR DNS lookups. |
| `-I` | ICMP Probe Flag | Uses `ICMP Echo Request` probes instead of default high UDP ports (`33434+`), which firewalls often drop silently. |
| `-m 15` | Max TTL | Stops after 15 hops instead of 30. |
| `200.200.200.100` | Target IP | Destination (`client.nusantara.id` on `vmbr2` `NET-WAN`). |

#### E. Engineering Decision Analysis
- **Why `-I` or `-T -p 443`?**: Default UDP probes (`33434+`) are frequently blocked by `nftables` default-drop policies, producing `* * *` stars even when the path works. `-I` (ICMP) or `-T` (TCP SYN) matches permitted traffic.

#### F. I/O Semantics
- **Stdout**: Hop number, router IP, and 3 RTT measurements in milliseconds (`1 10.0.1.254 0.312 ms ...`).
- **Exit Codes**: `0` on completion; non-zero on invalid options or DNS/socket error.

#### G. Reproducible Execution & Observation
```bash
traceroute -n -I -m 5 10.0.2.10
```
Expected (after Milestone 03): Hop 1 = `10.0.1.254` (`fw`), Hop 2 = `10.0.2.10` (`web-lb`).

#### H. Variations & Counterexamples
- **TCP traceroute**: `sudo traceroute -n -T -p 80 10.0.2.10` (tests path through stateful firewalls allowing HTTP).
- **Counterexample**: Seeing `* * *` at a hop does not always mean packet loss—it can mean the router drops `ICMP Time Exceeded` generation or a firewall blocks the probe protocol.

#### I. Verification & Troubleshooting
- If Hop 1 shows `172.20.0.x`, traffic is leaking onto `vmbr1` (`INT-MGMT`) due to a misconfigured default gateway on `ens18`.

#### J. Discovery & Transfer
- `man traceroute`, `mtr` (continuous combined `ping` + `traceroute`).

---

## H. Configuration Anatomy

### 1. Debian Static Network Config: `/etc/network/interfaces`

#### Character-Level Anatomy
On Debian 12 VMs (`int-mail` example), `ifupdown` reads `/etc/network/interfaces`:

```text
auto lo
iface lo inet loopback

auto ens18
iface ens18 inet static
    address 172.20.0.11/24
# INT-MGMT plane (no default gateway here; data plane owns default gw)

auto ens19
iface ens19 inet static
    address 10.0.1.10/24
    gateway 10.0.1.254
    dns-nameservers 10.0.1.10
    dns-search nusantara.id
```

| Character / Token | Lexical Role | Exact Rule & Pitfall |
| :--- | :--- | :--- |
| `#` | Comment | Line comment; ignored to `\n`. |
| Indentation (4 spaces / `\t`) | Stanza Scope | Attaches `address`, `gateway`, `dns-*` to the preceding `iface` block. |
| `/` in `10.0.1.10/24` | CIDR Prefix | Separates IPv4 address from subnet mask bit-length (`24` = `255.255.255.0`). |
| `-` in `dns-nameservers` | Option Hyphen | Passed as `IF_DNS_NAMESERVERS` environment variable to `/etc/network/if-up.d/` hooks. |

#### Semantic-Level Anatomy
- **Parser Lifecycle**: `networking.service` invokes `ifup -a` at boot. `ifup` parses stanzas, calls `ip addr add` / `ip link set up` / `ip route add default via ...`, and runs hook scripts in `/etc/network/if-up.d/`.
- **Scope & Precedence**: Each `iface` stanza configures one interface. **Critical rule**: Only **one** `gateway` directive should exist across the entire file (`ens19`, never `ens18` `INT-MGMT`).
- **Validation & Runtime**: Test syntax with `sudo ifup --no-act ens19`; apply changes with `sudo ifdown ens19 && sudo ifup ens19` (avoid `systemctl restart networking` over SSH if `ens18` is in use).
- **Security**: Keeping `ens18` (`INT-MGMT`) gateway-less prevents data-plane traffic from leaking onto the management/assessment network.

##### Directive-by-Directive Engineering Breakdown (`/etc/network/interfaces`)

1. **`auto ens18` and `auto ens19`**
   - **What it controls:** Signals `ifup -a` to bring up both interfaces on boot.
   - **Why two interfaces:** In our 6-VM architecture, every VM separates management from data plane traffic. `ens18` connects to `vmbr1` (`172.20.0.0/24`), while `ens19` connects to data plane `vmbr3` (`10.0.1.0/24`) or `vmbr4` (`10.0.2.0/24`).

2. **`address 172.20.0.11/24` (ens18) vs `address 10.0.1.10/24` (ens19)**
   - **What it controls:** Assigns the static IP address and network prefix length.
   - **Subnet calculation:** `/24` gives netmask `255.255.255.0` (256 IP addresses, 254 usable host addresses).
   - **Subnet boundaries:** On `172.20.0.0/24`, network is `172.20.0.0`, broadcast is `172.20.0.255`. On `10.0.1.0/24`, network is `10.0.1.0`, broadcast is `10.0.1.255`.

3. **`gateway 10.0.1.254` (ens19 only!)**
   - **What it controls:** Installs the default route `0.0.0.0/0 via 10.0.1.254 dev ens19` in the kernel.
   - **CRITICAL ASYMMETRIC ROUTING RULE:** Never put a `gateway` on `ens18`! If you set `gateway 172.20.0.1` on `ens18` and `gateway 10.0.1.254` on `ens19`, the kernel creates duplicate or conflicting default routes. Traffic heading out to WAN or returning to external clients would be routed out `ens18` into the management network, breaking TCP state tracking on `fw.nusantara.id`!

4. **`dns-nameservers 10.0.1.10` and `dns-search nusantara.id`**
   - **What it controls:** When `resolvconf` or `ifupdown` hooks execute, these values populate `/etc/resolv.conf`.
   - **Operational meaning:** All DNS queries are directed to our local authoritative/recursive DNS server `int-mail` at `10.0.1.10`. `search nusantara.id` allows short hostname resolution (e.g., `ping web-lb` automatically attempts `web-lb.nusantara.id`).

---

#### Meaningful Variations & Troubleshooting

- **Testing without tearing down connection:** Run `sudo ip addr add 10.0.1.99/24 dev ens19` to test an alternate secondary IP without modifying `/etc/network/interfaces`.
- **Default Gateway Verification:** Run `ip route show | grep default` to verify that only a single default route exists and it points to `10.0.1.254` or `10.0.2.254`.

| Bad Configuration Snippet | Exact Type of Failure | Observable Error / Diagnostic Symptom | Root Cause & Exact Fix |
| :--- | :--- | :--- | :--- |
| `gateway 172.20.0.1` on `ens18` | Asymmetric Routing / Packet Drop | Return packets sent to WAN or DMZ fail; firewall drops packets as `ct state invalid`. | Dual default gateway. Fix: Delete `gateway` line from `ens18`. |
| Missing `/24` on `address 10.0.1.10` | Netmask Defaults to `/32` | Cannot reach gateway `10.0.1.254` (`Network is unreachable`). | Modern `iproute2` defaults missing CIDR to `/32` (host-only). Fix: Always append `/24`. |

### 2. Static Hostname Mapping: `/etc/hosts`

#### Character-Level Anatomy
```text
127.0.0.1       localhost
172.20.0.12     fw.nusantara.id fw
172.20.0.11     int-mail.nusantara.id int-mail
172.20.0.13     web-lb.nusantara.id web-lb
172.20.0.14     web-01.nusantara.id web-01
172.20.0.15     web-02.nusantara.id web-02
172.20.0.16     client.nusantara.id client
```

| Character / Token | Lexical Role | Meaning |
| :--- | :--- | :--- |
| Whitespace (` ` / `\t`) | Column Delimiter | Separates `<IP>`, `<canonical-FQDN>`, and optional `<aliases...>`. |
| `.` | DNS Label Separator | Forms FQDN (`fw.nusantara.id`). |
| `#` | Comment | Everything after `#` on a line is ignored. |

#### Semantic-Level Anatomy
- **Precedence**: Controlled by `/etc/nsswitch.conf` (`hosts: files dns`). `files` (`/etc/hosts`) is consulted **before** DNS (`bind9`), making it ideal for `INT-MGMT` bootstrap names—and a classic trap if stale entries override updated DNS records later!

---

## I. Guided Implementation

### Lesson 1: Assign Static `INT-MGMT` & Data-Plane IPs Across VMs `101`–`105`

1. **Understand**: Keep `ens18` (`vmbr1` `INT-MGMT`: `172.20.0.11`–`.16/24`) without a default gateway so data-plane traffic uses `ens19` (`NET-INT`/`NET-DMZ`/`NET-WAN`).
2. **Implement**: Configure `/etc/network/interfaces` on:
   - `int-mail` (`101`): `ens18` (`vmbr1`) `172.20.0.11/24`, `ens19` (`vmbr3` `NET-INT`) `10.0.1.10/24` (gw `10.0.1.254`)
   - `web-lb` (`102`): `ens18` (`vmbr1`) `172.20.0.13/24`, `ens19` (`vmbr4` `NET-DMZ`) `10.0.2.10/24` (gw `10.0.2.254`)
   - `web-01` (`103`): `ens18` (`vmbr1`) `172.20.0.14/24`, `ens19` (`vmbr4` `NET-DMZ`) `10.0.2.11/24` (gw `10.0.2.254`)
   - `web-02` (`104`): `ens18` (`vmbr1`) `172.20.0.15/24`, `ens19` (`vmbr4` `NET-DMZ`) `10.0.2.12/24` (gw `10.0.2.254`)
   - `client` (`105`): `ens18` (`vmbr1`) `172.20.0.16/24`, `ens19` (`vmbr2` `NET-WAN`) `200.200.200.100/24` (gw `200.200.200.254`)
   *(Note: `fw.nusantara.id` (`100`) is configured in Milestone 03.)*
3. **Verify**:
   ```bash
   ip -br -4 addr show
   ip route show
   ```

### Lesson 2: Observe ARP & ICMP on the Wire with `tcpdump`

1. **Implement**: On `web-lb` (`10.0.2.10`), flush ARP cache and capture ARP + ICMP while pinging `web-01` (`10.0.2.11`):
   ```bash
   sudo ip neigh flush dev ens19
   sudo tcpdump -i ens19 -nn -e -c 6 'arp or icmp' &
   ping -c 2 -I ens19 10.0.2.11
   ```
2. **Observe**: First two frames are `ARP, Request who-has 10.0.2.11 tell 10.0.2.10` (broadcast `ff:ff:ff:ff:ff:ff`) and `ARP, Reply 10.0.2.11 is-at <MAC>`, followed by 4 ICMP Echo Request/Reply frames.
3. **Verify**: `ip neigh show dev ens19` shows `10.0.2.11 lladdr <MAC> REACHABLE`.

### Lesson 3: Inspect Listening Sockets with `ss`

1. **Implement**: On `web-01`, start a temporary TCP listener with `nc -l -p 9000 &` and inspect:
   ```bash
   sudo ss -tlpn '( sport = :22 or sport = :9000 )'
   ```
2. **Observe**: `LISTEN 0 1 0.0.0.0:9000 0.0.0.0:* users:(("nc",pid=...,fd=3))`. Kill `nc` afterward (`pkill nc`).

---

## J. Verification

- `ip -br -4 addr` shows expected `ens18` (`172.20.0.x/24`) and `ens19` on every VM.
- `ping -c 2 -I ens19 10.0.2.11` from `web-lb` (`10.0.2.10`) succeeds with `< 1 ms` RTT.
- `ip neigh show` confirms `REACHABLE` MAC entries on the same Layer 2 segment (`vmbr4` `NET-DMZ`).
- `sudo ss -tulnp` shows `sshd` listening on `0.0.0.0:22` and `[::]:22`.

---

## K. Failure Injection

1. **Fault 1 (Wrong Subnet Mask)**: Change `web-02` (`10.0.2.12`) mask from `/24` to `/30` (`255.255.255.252`, covering `10.0.2.12`–`10.0.2.15`). Observe that `10.0.2.10` (`web-lb`) is now outside `web-02`'s `/30` subnet, so `web-02` stops ARPing for `web-lb` directly and attempts to route via the gateway (`10.0.2.254`).
2. **Fault 2 (Duplicate IP)**: Temporarily assign `10.0.2.11/24` to `web-02` (`sudo ip addr add 10.0.2.11/24 dev ens19`) and observe ARP oscillation / packet loss with `sudo tcpdump -i ens19 -nn arp`.

---

## L. Troubleshooting

1. **Define symptom**: Host A cannot reach Host B.
2. **Check link state**: `ip link show dev ens19` (`LOWER_UP` present? `NO-CARRIER`?).
3. **Check IP & mask**: `ip -4 addr show dev ens19` (verify CIDR `/24` matches peer).
4. **Check routing table**: `ip route get <dst_ip>` (is it using `ens19` or `ens18`?).
5. **Check ARP**: `ip neigh show` (`INCOMPLETE` or `FAILED` indicates L2/bridge mismatch).
6. **Sniff wire**: `sudo tcpdump -i ens19 -nn -e 'host <dst_ip>'` (do packets leave? do replies return?).
7. **Check local sockets**: `sudo ss -tulnp` (is the service actually listening on `0.0.0.0` vs `127.0.0.1`?).
8. **Check DNS**: `dig +short web-lb.nusantara.id` vs `ping <raw-IP>` (isolates DNS vs IP failure).
9. **Check firewall**: `sudo nft list ruleset` (ensure no local drop rule).
10. **Remediate & verify**: Fix mask/bridge/gateway, re-test `ping` and `ss`.

---

## M. Knowledge Check

1. **Level 1**: What is the network address and broadcast address of `10.0.2.75/26`?
   - *Answer*: Network `10.0.2.64`, Broadcast `10.0.2.127` (block size 64, usable `.65`–`.126`).
2. **Level 2**: Why does `ip route get` provide a more reliable answer than manually reading `ip route show`?
   - *Answer*: `ip route get` executes the actual kernel FIB lookup including policy routing rules (`ip rule`), longest-prefix match, and source IP selection.
3. **Level 3**: In `sudo tcpdump -i ens19 -nn -e 'icmp'`, what does `-e` reveal that is omitted by default?
   - *Answer*: Layer 2 Ethernet source/destination MAC addresses and EtherType (`0x0800`/`0x0806`).
4. **Level 4**: `ping 10.0.2.11` fails with `Destination Host Unreachable` from your *own* local IP (`From 10.0.2.10 icmp_seq=1 Destination Host Unreachable`). What layer failed?
   - *Answer*: Layer 2 / ARP! The local kernel sent an ARP Request on the local subnet and received no ARP Reply.
5. **Level 5**: Why is a host with **two** `default` gateways (`0.0.0.0/0` on both `ens18` `INT-MGMT` `172.20.0.0/24` and `ens19` `NET-DMZ` `10.0.2.0/24`) a critical engineering error?
   - *Answer*: Either one route shadows the other or ECMP/metric selection sends data-plane traffic out the management interface, causing asymmetric routing and bypassing `fw.nusantara.id`.

---

## N. Practical Challenge

Given the `/24` block `10.0.50.0/24`, subnet it into 4 equal subnets (`/26`):
1. List the Network ID, first usable IP, last usable IP, and Broadcast address for all 4 subnets.
2. On `web-lb` (`10.0.2.10`), capture a `ping` to `10.0.2.11` (`web-01`) using `tcpdump -w /tmp/icmp.pcap`, then read it back with `tcpdump -r /tmp/icmp.pcap -nn -e` and identify the exact source/destination MACs and IP TTL.

---

## O. Acceptance Criteria

- [ ] `ens18` (`vmbr1` `INT-MGMT` `172.20.0.x/24`) and `ens19` (`NET-INT`/`NET-DMZ`/`NET-WAN`) are configured statically on VMs `101`–`105` with zero duplicate default gateways.
- [ ] `ip neigh` shows `REACHABLE` L2 neighbors within `NET-DMZ` (`web-lb`, `web-01`, `web-02`).
- [ ] You can capture and decode ARP, ICMP, and TCP packets using `tcpdump -nn -e`.

---

## P. Further Reading

- RFC 791 (IPv4), RFC 792 (ICMP), RFC 826 (ARP), RFC 4632 (CIDR)
- Linux `man` pages: `ip(8)`, `ip-route(8)`, `ss(8)`, `tcpdump(1)`, `ping(8)`, `traceroute(8)`, `interfaces(5)`
- Linux Kernel Networking Documentation: `https://docs.kernel.org/networking/`
