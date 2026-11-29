# Stage 4: Networking Foundations

> **Target Audience**: Beginners who understand basic computer operation and programming/CLI fundamentals (Stages 0–3) and want to build an accurate mental model of how data actually moves from one machine to another across a room or across the planet.
>
> **Domain D Bridges (Deep Systems Engineering)**:
> - [Domain D1: Physical, Link & Ethernet](../subjects/networking/d1-physical-link-ethernet.md)
> - [Domain D2: IP Addressing & Subnetting](../subjects/networking/d2-ip-addressing-subnetting.md)
> - [Domain D3: Transport, Sockets & Analysis](../subjects/networking/d3-transport-sockets-analysis.md)
> - [Domain D4: Routing & Network Namespaces](../subjects/networking/d4-routing-and-namespaces.md)
> - [Domain D5: VLANs, VPNs & Dynamic Routing](../subjects/networking/d5-vlans-vpns-dynamic-routing.md)

---

## How This Stage Works: The 14-Step Beginner Sequence

Networking feels mysterious only when protocols are taught as isolated acronyms. In reality, networking is a **layered postal system** where each layer solves one clear problem. Follow these 14 steps in order:

1. **Step 1**: Why Networks Exist (Nodes, Links & Shared Resources)
2. **Step 2**: LAN vs. WAN (Local Networks vs. Interconnected Networks)
3. **Step 3**: Ethernet & MAC Addresses (Hardware Identity on a Wire)
4. **Step 4**: Switches & Local Forwarding (How Frames Find Their Neighbor)
5. **Step 5**: IPv4 & IPv6 (Logical Addressing Across the Globe)
6. **Step 6**: Binary Subnetting & CIDR (Dividing Networks by Prefix Length)
7. **Step 7**: ARP & NDP (Bridging Logical IP to Physical MAC)
8. **Step 8**: Routing & Default Gateways (Crossing Network Boundaries)
9. **Step 9**: Packet Encapsulation (Wrapping Data Like Nested Envelopes)
10. **Step 10**: TCP & UDP (Reliable Streams vs. Fast Datagrams)
11. **Step 11**: Ports & Sockets (Addressing Specific Programs on a Host)
12. **Step 12**: DHCP & DNS (Automatic Addressing & Human-Readable Names)
13. **Step 13**: HTTP & HTTPS (Application Protocols & Encrypted Web Traffic)
14. **Step 14**: Basic Packet Inspection (`ip`, `ss`, `ping`, `dig`, `tcpdump`)

---

## Step 1: Why Networks Exist (Nodes, Links & Shared Resources)

A standalone computer is an island. Networks exist so independent computers can:
1. **Share data and services** (files, web apps, databases, email).
2. **Share physical resources** (printers, storage arrays, internet uplinks).
3. **Coordinate and survive failures** (distributed systems, backups, clusters).

Every network consists of:
- **Nodes**: Devices that send, receive, or forward data (laptops, servers, switches, routers).
- **Links**: The physical or wireless medium connecting nodes (copper Cat6 cable, fiber-optic strand, Wi-Fi radio).

---

## Step 2: LAN vs. WAN

| Concept | Full Name | Scope | Typical Hardware | Key Characteristic |
| :--- | :--- | :--- | :--- | :--- |
| **LAN** | Local Area Network | A room, home, office, or data center rack | Ethernet cables, Wi-Fi APs, **Switches** | High speed, low latency, single administrative boundary |
| **WAN** | Wide Area Network | Across cities, countries, or continents | **Routers**, fiber backbones, ISP links | Connects multiple LANs together over long distances |

> **Mental Model**: Your home Wi-Fi + wired devices form a **LAN**. Your ISP connects your home LAN to millions of other LANs across the **WAN** (the Internet).

---

## Step 3: Ethernet & MAC Addresses

When two computers sit on the same LAN, they speak **Ethernet** (IEEE 802.3). To deliver a chunk of data (called a **frame**) to the right network card on a shared wire, every network interface controller (NIC) has a **MAC address** (Media Access Control address).

- **Format**: 48 bits written as 6 pairs of hexadecimal digits, e.g., `52:54:00:1a:2b:3c`.
- **Structure**:
  - First 24 bits (`52:54:00`): OUI (Organizationally Unique Identifier—manufacturer).
  - Last 24 bits (`1a:2b:3c`): Device-specific identifier.
- **Special MAC**: `ff:ff:ff:ff:ff:ff` is the **broadcast address**—every NIC on the LAN listens to it.
- **Scope**: A MAC address is **only meaningful on the local LAN segment**. It does *not* tell the Internet where you live.

---

## Step 4: Switches & Local Forwarding

A **Layer 2 Switch** connects multiple devices inside a LAN. Unlike an old hub (which blindly shouted every frame out every port), a switch is smart:

1. When Host A sends a frame with Source MAC `AA:AA...` into Port 1, the switch records `AA:AA... -> Port 1` in its **MAC address table** (CAM table).
2. If the Destination MAC `BB:BB...` is in the table (say, `Port 4`), the switch forwards the frame *only* to Port 4.
3. If the Destination MAC is unknown (or is broadcast `ff:ff:ff:ff:ff:ff`), the switch **floods** the frame out all other ports in the same LAN.

---

## Step 5: IPv4 & IPv6 (Logical Addressing)

Because MAC addresses have no geographic/network hierarchy, you cannot route across the Internet using MAC addresses alone. We need **logical addresses** assigned by network topology: **IP addresses**.

| Feature | IPv4 | IPv6 |
| :--- | :--- | :--- |
| **Bit Length** | 32 bits (~4.3 billion addresses) | 128 bits (~$3.4 \times 10^{38}$ addresses) |
| **Notation** | Dotted decimal (`192.168.10.25`) | Colon-separated hex (`2001:db8::1`) |
| **Private / Local Ranges** | `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` (RFC 1918) | `fe80::/10` (link-local), `fc00::/7` (ULA) |
| **Loopback (Self)** | `127.0.0.1` (`127.0.0.0/8`) | `::1/128` |

---

## Step 6: Binary Subnetting & CIDR

An IPv4 address is really **32 binary bits** split into two parts:
1. **Network Prefix**: Which neighborhood (subnet) the host belongs to.
2. **Host Identifier**: Which specific house (host) inside that neighborhood.

**CIDR (Classless Inter-Domain Routing)** writes the boundary as `/N`, where `N` is how many leading bits belong to the network prefix.

### Example: `192.168.10.25/24`
- `/24` means the first **24 bits** (`192.168.10`) identify the network; the remaining $32 - 24 = 8$ bits identify the host.
- **Subnet Mask**: `255.255.255.0` (24 `1`s followed by 8 `0`s in binary).
- **Network Address**: `192.168.10.0` (host bits all `0`—identifies the subnet itself).
- **Broadcast Address**: `192.168.10.255` (host bits all `1`—reaches everyone in the subnet).
- **Usable Host Addresses**: $2^8 - 2 = 254$ (`192.168.10.1` through `192.168.10.254`).

### Quick Reference Table for Common IPv4 Subnets
| CIDR | Subnet Mask | Total Addresses | Usable Hosts |
| :--- | :--- | :--- | :--- |
| `/24` | `255.255.255.0` | 256 | 254 |
| `/25` | `255.255.255.128` | 128 | 126 |
| `/26` | `255.255.255.192` | 64 | 62 |
| `/28` | `255.255.255.240` | 16 | 14 |
| `/30` | `255.255.255.252` | 4 | 2 (point-to-point link) |
| `/32` | `255.255.255.255` | 1 | 1 (single host route) |

> **Why Subnetting Matters**: Two hosts can talk *directly* at Layer 2 only if they are in the **same subnet**. If their network prefixes differ, they *must* send the packet to a router.

---

## Step 7: ARP & NDP (Resolving IP to MAC)

Suppose Host A (`192.168.10.10/24`) wants to send an IP packet to Host B (`192.168.10.20/24`). Both are on the same `/24` subnet, so Host A needs Host B's **MAC address** to build the Ethernet frame.

- **In IPv4 — ARP (Address Resolution Protocol, RFC 826)**:
  1. Host A broadcasts an **ARP Request**: *"Who has `192.168.10.20`? Tell `192.168.10.10` (MAC `AA:AA...`)."*
  2. Host B replies directly with an **ARP Reply**: *"`192.168.10.20` is at `BB:BB...`"*
  3. Host A caches this in its **ARP table** (`ip neigh show`).
- **In IPv6 — NDP (Neighbor Discovery Protocol, RFC 4861)**:
  - Replaces ARP using ICMPv6 Neighbor Solicitation / Neighbor Advertisement messages (no broadcast storms).

---

## Step 8: Routing & Default Gateways

What if Host A (`192.168.10.10/24`) wants to reach `1.1.1.1` on the Internet?
`1.1.1.1` is **not** in `192.168.10.0/24`. Host A cannot ARP for `1.1.1.1` because ARP never crosses a router.

Instead, Host A consults its **routing table** (`ip route show`):
1. No specific local route matches `1.1.1.1`.
2. It falls back to the **default route** (`0.0.0.0/0 via 192.168.10.1`), where `192.168.10.1` is the **default gateway** (the router on Host A's LAN).
3. Host A puts `1.1.1.1` as the **Destination IP**, but puts the **router's MAC address** as the **Destination MAC**.
4. The router receives the packet, strips the old Ethernet frame, checks *its* routing table, wraps the packet in a *new* Ethernet frame for the next hop, and repeats until it reaches `1.1.1.1`.

```mermaid
flowchart LR
    A["Host A\n192.168.10.10"] -- "Dst IP: 1.1.1.1\nDst MAC: Router MAC" --> SW["LAN Switch"]
    SW --> R1["Default Gateway (Router)\n192.168.10.1"]
    R1 -- "Dst IP: 1.1.1.1\nDst MAC: ISP Next-Hop MAC" --> WAN["Internet / WAN"]
    WAN --> D["Destination\n1.1.1.1"]
```

---

## Step 9: Packet Encapsulation

Data travels down the network stack by being wrapped in headers at each layer—like placing a letter inside an envelope, then inside a shipping box:

```text
+-------------------------------------------------------------------+
| Ethernet Header | IP Header       | TCP Header   | HTTP Payload   |
| (Src/Dst MAC)   | (Src/Dst IP)    | (Src/Dst Port)| (GET / HTTP/1.1)
+-------------------------------------------------------------------+
  Layer 2 (Link)    Layer 3 (Net)     Layer 4 (Trans) Layer 7 (App)
```

- **Sender (Encapsulation)**: Application -> TCP/UDP segment -> IP packet -> Ethernet frame -> bits on wire.
- **Receiver (Decapsulation)**: Strips Ethernet header -> checks IP header -> delivers to TCP/UDP port -> hands payload to application.

---

## Step 10: TCP & UDP

Layer 3 (IP) is **best-effort**: packets can arrive out of order, get duplicated, or vanish silently. Layer 4 solves how applications handle delivery:

| Protocol | Full Name | Connection? | Reliability | Ordering | Typical Uses |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **TCP** | Transmission Control Protocol (RFC 9293) | Yes (**3-way handshake**: `SYN` -> `SYN-ACK` -> `ACK`) | Guaranteed retransmission of lost packets | Guaranteed byte stream order | Web (HTTP/HTTPS), SSH, Email (SMTP/IMAP), Databases |
| **UDP** | User Datagram Protocol (RFC 768) | No (connectionless) | Best-effort (no retransmission) | None | DNS queries, DHCP, NTP, VoIP, WireGuard VPN |

---

## Step 11: Ports & Sockets

An IP address identifies a **machine**. A **port number** (16-bit integer `1`–`65535`) identifies a **specific service or program** on that machine.

- **Well-known ports (`1`–`1023`)**: `22` (SSH), `53` (DNS), `80` (HTTP), `443` (HTTPS), `25` (SMTP).
- **Ephemeral ports (e.g., `32768`–`60999` on Linux)**: Temporary source ports chosen by your OS for outgoing client connections.
- **Socket**: The live endpoint tuple `(Protocol, Local IP, Local Port, Remote IP, Remote Port)`—e.g., `(TCP, 192.168.10.10, 51422, 93.184.216.34, 443)`.

---

## Step 12: DHCP & DNS

Two foundational services make networks usable by humans without manual configuration:

1. **DHCP (Dynamic Host Configuration Protocol, RFC 2131)**:
   - Automatically leases an IP address, subnet mask, default gateway, and DNS server to a newly connected device.
   - Four-step **DORA** handshake: **D**iscover (broadcast) -> **O**ffer -> **R**equest -> **A**cknowledge.
2. **DNS (Domain Name System, RFC 1034 / RFC 1035)**:
   - Translates human-readable names (`example.com`) into IP addresses (`93.184.216.34`, `A` record for IPv4, `AAAA` record for IPv6).
   - Without working DNS, the Internet *appears* broken even when IP routing works (`ping 1.1.1.1` succeeds, `ping example.com` fails).

---

## Step 13: HTTP & HTTPS

- **HTTP (Hypertext Transfer Protocol)**: Request/response protocol on TCP port `80` used by browsers and APIs (`GET /index.html`, `200 OK`, `404 Not Found`). Sent in **plaintext**—anyone on the path can read or modify it.
- **HTTPS (HTTP over TLS)**: Wraps HTTP inside **TLS (Transport Layer Security)** on TCP port `443`. Provides:
  1. **Encryption** (confidentiality—no eavesdropping),
  2. **Integrity** (no tampering in transit),
  3. **Authentication** (X.509 certificate proves the server is genuinely `example.com`).

---

## Step 14: Basic Packet Inspection & Diagnostic Toolkit

Never guess why a network fails—**measure layer by layer** using standard Linux tools:

| Layer | Question to Ask | Command |
| :--- | :--- | :--- |
| **L1/L2 (Link)** | Is the NIC up? Does it have a link and MAC? | `ip link show` |
| **L2/L3 (Neighbor)** | Did ARP/NDP resolve the gateway's MAC? | `ip neigh show` |
| **L3 (IP & Routes)** | Do I have an IP, subnet mask, and default route? | `ip addr show` and `ip route show` |
| **L3 (Reachability)** | Can packets reach an IP and return? | `ping -c 4 1.1.1.1` |
| **L4 (Sockets)** | Is a service actually listening on that port? | `ss -tulnp` |
| **L7 (DNS)** | Does name resolution return the right IP? | `dig example.com A` |
| **Wire Capture** | What packets are *actually* arriving/leaving the NIC? | `sudo tcpdump -ni eth0 host 192.168.10.1` |

### Stage 4 Exit Checklist
Before entering Domain D, confirm you can:
- [ ] Explain why both MAC addresses and IP addresses are necessary.
- [ ] Calculate the network address, broadcast address, and usable host count of a `/24`, `/25`, and `/26` subnet.
- [ ] Trace a packet from a browser through ARP, the default gateway, routing, and DNS resolution.
- [ ] Distinguish TCP from UDP and explain why DNS uses UDP (mostly) while HTTPS uses TCP.
- [ ] Use `ip addr`, `ip route`, `ip neigh`, `ss -tulnp`, `ping`, and `dig` to isolate where a connection fails.

---

## Where to Go Next
Proceed to **Domain D (Networking)** for kernel-level mastery:
- [D1: Physical, Link & Ethernet](../subjects/networking/d1-physical-link-ethernet.md)
- [D2: IP Addressing & Subnetting](../subjects/networking/d2-ip-addressing-subnetting.md)
- [D3: Transport, Sockets & Analysis](../subjects/networking/d3-transport-sockets-analysis.md)
- [D4: Routing & Network Namespaces](../subjects/networking/d4-routing-and-namespaces.md)
- [D5: VLANs, VPNs & Dynamic Routing](../subjects/networking/d5-vlans-vpns-dynamic-routing.md)
