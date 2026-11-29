# D1: Physical Layer, Data Link Layer, and Ethernet

**Domain:** D — Network Engineering  
**Module:** D1  
**Status:** Complete  
**Prerequisites:** Basic Linux CLI navigation, binary/hexadecimal representation  

---

## 1. Introduction and Problem Definition

Every network communication—from a kernel `sendmsg()` syscall to an HTTP/3 request—must ultimately traverse a physical medium as electrical voltage pulses, optical light pulses, or radio frequency waves. Yet raw physics is hostile to computation: wires attenuate voltage, adjacent pairs induce crosstalk, clocks drift between sender and receiver, and multiple machines share broadcast media.

The **Physical Layer (Layer 1)** and **Data Link Layer (Layer 2)** solve the foundational engineering problem of transforming raw, noisy physical signals into **reliable, framed, addressable hop-by-hop delivery** between directly connected nodes.

### Mental Model: The Postal Envelope vs. The Telegraph Wire
Imagine two engineers communicating across a noisy telegraph wire:
- **Layer 1 (Physical)** is the wire and the Morse key: it defines what voltage means "dot" vs. "dash", how fast pulses arrive, and how the receiver's clock stays synchronized so a long silence isn't misread as zero bits.
- **Layer 2 (Data Link)** is the local envelope: it marks where a message starts and ends (**framing**), writes *From* and *To* hardware addresses on the outside (**MAC addressing**), attaches a tamper/corruption seal (**FCS / CRC-32**), and hands the envelope to the next directly connected switch or host—without knowing anything about the global Internet beyond the local wire.

### Why This Layer Exists (Five Core Problems)
1. **Signal-to-Bit Conversion & Clock Recovery:** Physical media distort signals through attenuation, crosstalk, and electromagnetic interference (EMI). Layer 1 defines line coding, modulation, and clock recovery so a receiver can unambiguously sample `0` and `1` bits.
2. **Frame Delimitation:** A continuous stream of bits has no inherent boundaries. Layer 2 inserts preambles, start-of-frame delimiters, and length/type fields to mark where one Protocol Data Unit (PDU) ends and the next begins.
3. **Local Addressing & Media Access:** Multiple hosts on a shared broadcast domain (or switched fabric) need hardware identifiers (MAC addresses) and collision/loop avoidance mechanisms (CSMA/CD historically, full-duplex switching + STP today).
4. **Error Detection:** Bit flips occur on physical links. Layer 2 appends a Frame Check Sequence (FCS) using CRC-32 so corrupted frames are discarded in NIC hardware before reaching the kernel's IP stack.
5. **Layer 2-to-Layer 3 Binding & MTU:** IPv4 and IPv6 operate on logical addresses, whereas Ethernet switches forward on MAC addresses. ARP (IPv4) and NDP (IPv6) bridge this gap, while Maximum Transmission Unit (MTU) and Path MTU Discovery (PMTUD) govern the largest payload a link can carry without fragmentation or silent drops.

### Alternatives and Historical Motivation
Before IEEE 802.3 Ethernet achieved dominance, competing Layer 2 technologies included **Token Ring (IEEE 802.5)** (deterministic token-passing, complex ring recovery), **FDDI** (dual-ring fiber), **ATM (Asynchronous Transfer Mode)** (fixed 53-byte cells, high header tax), and **Frame Relay**. Ethernet won because of its low hardware cost, simple variable-length frame format, backward-compatible speed scaling (10 Mbps → 100 Mbps → 1 GbE → 10/25/40/100/400 GbE), and transition from shared coaxial buses to full-duplex switched fabrics.

---

## 2. History and Terminology

### Evolution
- **1973–1980:** Bob Metcalfe and David Boggs at Xerox PARC invented Ethernet (2.94 Mbps over thick coaxial cable), later standardized by DEC, Intel, and Xerox as **DIX Ethernet II** (10 Mbps).
- **1983:** IEEE standardized **802.3** (10BASE5), introducing a *Length* field where Ethernet II used *EtherType*. Today's networks predominantly carry **Ethernet II** frames ($\text{EtherType} \ge 0x0600$).
- **1984:** ISO published the **OSI Reference Model** (ISO/IEC 7498) as a 7-layer conceptual framework, while the DoD/IETF **TCP/IP (4-layer) model** (RFC 1122) guided practical Internet implementation.
- **1990s:** Transition from shared hubs (half-duplex, CSMA/CD) to **microsegmented full-duplex switches**, eliminating collisions and enabling wire-speed forwarding via ASICs.
- **1990–2001:** **Spanning Tree Protocol (IEEE 802.1D)** solved Layer 2 switching loops; **Rapid STP (802.1w)** reduced convergence from 30–50 seconds to sub-second/few-second timescales.

### Layer 2 Physical Architecture and Frame Mechanics

Rather than memorizing isolated acronyms, investigate how electrical impulses become structured, error-checked frames on a physical link:
- **Protocol Data Units (`PDU`) Across Layers**: Layer 1 carries raw physical bits; Layer 2 encapsulates those bits into an Ethernet **frame**; Layer 3 encapsulates an IP **packet**; Layer 4 encapsulates a TCP **segment** or UDP **datagram**.
- **The Physical Interface (`NIC` & `PHY`)**: The Network Interface Card combines a Media Access Control (`MAC`) silicon controller with a Physical Layer (`PHY`) transceiver. The PHY translates voltage levels, optical wavelengths, or RF pulses into digital symbol streams, passing them across an internal MII/GMII bus.
- **Hardware Addressing and Identity (`MAC` & `OUI`)**: Every Ethernet device possesses a 48-bit Media Access Control (`MAC`) address. The upper 24 bits represent the Organizationally Unique Identifier (`OUI`) assigned by the IEEE to hardware manufacturers, while the lower 24 bits identify the specific network interface.
- **Ethernet Frame Boundaries (`SFD`, `FCS`, `MTU`)**: A frame begins with a 7-byte preamble and a 1-byte Start Frame Delimiter (`SFD`, `0xAB`), synchronizing receiver clocks. The payload spans up to the Maximum Transmission Unit (`MTU`, standard 1500 bytes). Every frame terminates with a 4-byte Frame Check Sequence (`FCS`), calculated using a 32-bit Cyclic Redundancy Check (CRC-32) in hardware to instantly drop corrupted bits before software processing.
- **Neighbor Resolution (`ARP` & `NDP`)**: Routers and operating systems cannot deliver IP packets across a local wire without knowing the destination hardware address. In IPv4, Address Resolution Protocol (`ARP`, RFC 826) broadcasts requests to resolve IP to MAC addresses. In IPv6, Neighbor Discovery Protocol (`NDP`, RFC 4861) executes this cleanly via ICMPv6 multicast solicitations.
- **Switched Topologies and Loop Prevention (`BPDU`, `PMTUD`)**: When redundant physical cables connect switches, broadcast frames multiply exponentially in a fatal broadcast storm. Switches exchange Bridge Protocol Data Units (`BPDU`) running the Spanning Tree Protocol to deactivate redundant paths until failure occurs. Path MTU Discovery (`PMTUD`) probes intermediate links to discover the lowest bottleneck MTU across a routed path.

---

## 3. Fundamentals

### OSI 7-Layer vs. TCP/IP 4-Layer Model

```
+-----------------------------------+     +-----------------------------------+
|           OSI Model               |     |          TCP/IP Model             |
+-----------------------------------+     +-----------------------------------+
| 7. Application  (HTTP, DNS, SSH)  |     |                                   |
| 6. Presentation (TLS, ASN.1)      | --> | 4. Application                    |
| 5. Session      (RPC, NetBIOS)    |     |                                   |
+-----------------------------------+     +-----------------------------------+
| 4. Transport    (TCP, UDP, QUIC)  | --> | 3. Transport                      |
+-----------------------------------+     +-----------------------------------+
| 3. Network      (IPv4, IPv6, ICMP)| --> | 2. Internet                       |
+-----------------------------------+     +-----------------------------------+
| 2. Data Link    (Ethernet, 802.1Q)|     |                                   |
| 1. Physical     (1000BASE-T, SFP+)| --> | 1. Link / Network Access          |
+-----------------------------------+     +-----------------------------------+
```

### Physical Layer Media and Line Encoding

**Problem:** If a sender transmits 1,000 consecutive `0` bits as `0 V`, the receiver's clock drifts and cannot tell whether 999, 1,000, or 1,001 `0`s were sent. Furthermore, long runs of `0`s or `1`s create DC bias that saturates transformers.

**Mechanism (Line Coding):** Line codes embed clock transitions and maintain DC balance at the cost of symbol overhead:

| Standard | Media | Line Code | Bits/Symbol | Coding Efficiency | Effective Baud / Reach |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **10BASE-T** | Cat3/5 UTP | Manchester | 1 bit / 2 half-periods | **50.0%** | 20 MBaud, 100 m |
| **100BASE-TX** | Cat5 UTP | 4B/5B + MLT-3 | 4 data bits $\to$ 5 line bits | **80.0%** | 125 MBaud, 100 m |
| **1000BASE-X** | Fiber (SX/LX) | 8B/10B | 8 data bits $\to$ 10 line bits | **80.0%** | 1.25 GBaud, 550 m / 10 km |
| **1000BASE-T** | Cat5e/6 UTP | 4D-PAM5 (4 pairs) | 2 bits/pair/baud (8 bits/baud) | **~100%** (FEC) | 125 MBaud $\times$ 4 pairs, 100 m |
| **10GBASE-R / 25G** | SMF/MMF/DAC | 64B/66B + scrambler | 64 data bits $\to$ 66 line bits | **96.97%** ($64/66$) | 10.3125 GBaud (10G), 300 m–40 km |
| **100G/400GBASE** | SMF/MMF/DAC | PAM4 + KP4 FEC | 2 bits/symbol (4 voltage levels) | **200%** symbol density | Doubles throughput without doubling baud |

- **Copper (Twisted Pair — UTP/STP):** Cat5e/Cat6/Cat6a/Cat8 using RJ45 (8P8C). Differential signaling (`+` and `-` wires twisted together) ensures external EMI affects both wires equally and cancels out at the receiver.
- **Twinax / DAC (Direct Attach Copper):** Passive/active SFP+/SFP28 cables for short-reach (1–7 m) top-of-rack switch-to-server links with minimal latency and cost.
- **Optical Fiber:**
  - **Single-Mode Fiber (SMF, 9/125 µm core/cladding, yellow jacket):** Laser light (1310 nm / 1550 nm), single propagation mode eliminates modal dispersion, 10 km–80+ km (`10GBASE-LR`).
  - **Multi-Mode Fiber (MMF, 50/125 µm OM3/OM4, aqua jacket):** VCSEL laser (850 nm), multiple light paths cause modal dispersion, limiting reach to 300–400 m (`10GBASE-SR`).
  - **Failure Mode:** Mismatching SMF and MMF transceivers/patch cords (e.g., 1310 nm LR SFP plugged into OM3 MMF) causes severe attenuation and link flaps.

### Ethernet II Framing (IEEE 802.3)

```
 0               7       8               14      20      22              22+N           26+N
+---------------+-------+---------------+-------+-------+---------------+---------------+
|   Preamble    |  SFD  | Destination   |Source |Ether- |   Payload     |      FCS      |
|  (7 bytes)    |(1 B)  | MAC (6 bytes) |MAC(6B)|Type(2)| (46-1500 B)   |   (4 bytes)   |
+---------------+-------+---------------+-------+-------+---------------+---------------+
|<------ L1 Physical ------>|<--------------------- L2 Ethernet Frame --------------------->|
                                                (64 to 1518 bytes without 802.1Q)
```

**Deconstruction of Each Field:**
1. **Preamble (7 bytes of `0xAA` = `10101010`) + SFD (`0xAB` = `10101011`):** Creates a 62-bit alternating square wave for receiver PLL clock lock, ending with `11` (`SFD`) to signal "the next bit is byte 0 of Destination MAC". Stripped by NIC hardware before DMA to kernel memory.
2. **Destination & Source MAC (6 bytes each):** Hardware addresses.
3. **EtherType / Length (2 bytes):**
   - Values $\ge 0x0600$ (1536): **Ethernet II EtherType** identifying the L3 protocol (`0x0800` = IPv4, `0x0806` = ARP, `0x86DD` = IPv6, `0x8100` = 802.1Q VLAN tag).
   - Values $\le 0x05DC$ (1500): **IEEE 802.3 Payload Length** (used with 802.2 LLC, e.g., STP BPDUs).
4. **Payload (46–1500 bytes):** Minimum 46 bytes ensures a minimum 64-byte L2 frame ($6+6+2+46+4 = 64$ B) required by historical CSMA/CD collision detection slot time; smaller payloads (e.g., a 28-byte ARP packet) are zero-padded to 46 bytes. Maximum 1500 bytes is the standard Ethernet MTU.
5. **FCS (4 bytes):** CRC-32 polynomial checksum computed over Destination MAC through Payload. Verified and stripped by NIC hardware (unless `rx-fcs` offload is disabled). **Failure Mode:** A corrupted frame fails CRC-32 in NIC hardware, increments `rx_crc_errors`, and is silently dropped before reaching `tcpdump`!

### MAC Addressing (48-bit / EUI-48) — Binary Deconstruction

```
Bit 0 (LSB of Byte 0): I/G (Individual = 0 [Unicast], Group = 1 [Multicast/Broadcast])
Bit 1 (2nd LSB of Byte 0): U/L (Universally Administered = 0 [Burned-in OUI], Locally Administered = 1)

|--------- Byte 0 ---------|--- Byte 1 ---|--- Byte 2 ---|--- Bytes 3..5 ---|
| b7 b6 b5 b4 b3 b2 | U/L | I/G |    OUI (24 bits)       |   NIC Specific   |
```

**Minimal Worked Example:** Inspect the QEMU/KVM MAC `52:54:00:1a:2b:3c`:
1. Take Byte 0: `0x52` = `0101 0010` in binary.
2. **Bit 0 (LSB):** `0` $\to$ `I/G = 0` (**Unicast** frame).
3. **Bit 1:** `1` $\to$ `U/L = 1` (**Locally Administered** — not burned into physical ROM; software-assigned by hypervisor).
- **Broadcast:** `ff:ff:ff:ff:ff:ff` (all 48 bits `1`; delivered to every port in the broadcast domain).
- **Multicast (`I/G = 1`):** IPv4 multicast maps to `01:00:5e:xx:xx:xx` (`0x01` = `0000 0001`, LSB=1); IPv6 multicast maps to `33:33:xx:xx:xx:xx` (`0x33` = `0011 0011`, LSB=1).

---

## 4. Architecture

### Switched Ethernet & Spanning Tree Protocol (STP)

**Problem:** A single switch has a limited port count, so networks interconnect switches with redundant links for fault tolerance. However, Ethernet frames have **no TTL field**. If two switches have two parallel links between them, a broadcast frame (`ff:ff:ff:ff:ff:ff`) is flooded out all other ports, arrives back on the other link, and circulates forever—causing a **broadcast storm** that saturates 100% of link bandwidth and causes **MAC flapping** (the switch CAM table rapidly overwrites `MAC -> Port 1` and `MAC -> Port 2`).

**Mechanism:** A Layer 2 switch maintains a **CAM (Content Addressable Memory) / MAC Address Table** mapping `(VLAN, MAC) -> Port` (300 s aging timer). To prevent loops while preserving redundancy, switches run **STP (IEEE 802.1D)** or **RSTP (IEEE 802.1w)**:

```mermaid
flowchart TD
    Root["Root Bridge (Lowest Bridge ID: Priority 4096 + MAC)"]
    SwA["Switch A (Priority 32768)"]
    SwB["Switch B (Priority 32768)"]
    Root -->|"DP (Forwarding, Cost 0)"| SwA
    Root -->|"DP (Forwarding, Cost 0)"| SwB
    SwA <-->|"SwA: DP (Cost 4) | SwB: Alternate/Blocked"| SwB
```

1. **Root Bridge Election:** Switches exchange **BPDUs** (destination multicast `01:80:c2:00:00:00`) every 2 seconds. Each switch advertises its **Bridge ID** (`Priority [4 bits, multiple of 4096, default 32768] + Extended System ID / VLAN [12 bits] + MAC [48 bits]`). Lowest Bridge ID wins.
2. **Port Roles & Path Cost:**
   - **Root Port (RP):** Each non-root switch selects its *single* port with the lowest cumulative path cost to the Root Bridge (e.g., 10 Gbps = cost 2, 1 Gbps = cost 4, 100 Mbps = cost 19 in 802.1t).
   - **Designated Port (DP):** On every network segment, the port with the lowest cost to the Root Bridge forwards traffic.
   - **Alternate / Blocked Port:** Any remaining port discards user frames (while still listening to BPDUs) to break the loop. If the active link fails, RSTP transitions the Alternate port to Forwarding in < 1 second.
3. **Port States (802.1D $\to$ 802.1w):** Disabled $\to$ Blocking/Discarding $\to$ Listening (802.1D only, 15 s) $\to$ Learning (15 s, populates MAC table without forwarding) $\to$ Forwarding.

### ARP (IPv4) & NDP (IPv6)

**Problem:** An application sends a packet to `192.0.2.1` (Layer 3), but the Ethernet NIC can only transmit frames addressed to a 48-bit Destination MAC (Layer 2).

- **ARP (RFC 826, EtherType `0x0806`):**
  1. Host A checks its kernel ARP cache; missing `192.0.2.1`.
  2. Host A broadcasts an **ARP Request** to `ff:ff:ff:ff:ff:ff`: *"Who has `192.0.2.1`? Tell `192.0.2.10` (`52:54:00:1a:2b:3c`)."* Every host on the LAN must interrupt its CPU to inspect it.
  3. Only `192.0.2.1` replies with a unicast **ARP Reply**: *"`192.0.2.1` is at `aa:bb:cc:dd:ee:ff`."*
- **NDP (RFC 4861, ICMPv6 Types 133–137):** Replaces ARP without L2 broadcast:
  - **Neighbor Solicitation (NS, Type 135):** Sent to the target's **Solicited-Node Multicast** address (`ff02::1:ffXX:XXXX`, taking the last 24 bits of the target IPv6 address, mapped to L2 `33:33:ff:XX:XX:XX`). NIC hardware multicast filters drop it for unrelated hosts, eliminating broadcast storms.
  - **Neighbor Advertisement (NA, Type 136):** Unicast reply with target link-layer address.
  - **Duplicate Address Detection (DAD):** Before assigning a new IPv6 address, the host sends an NS for its own tentative address from `::` (unspecified). If an NA returns, the address is marked `dadfailed`.

---

## 5. Internal Mechanisms

### Linux Kernel Receive/Transmit Path (L1/L2)
1. **RX Path:** Optical/electrical signal $\to$ PHY $\to$ MAC strips preamble/SFD, verifies FCS $\to$ NIC DMA engine writes frame into pre-allocated **RX Ring Buffer** (`sk_buff`) $\to$ NIC raises hardware IRQ (or MSI-X) $\to$ **NAPI (New API)** disables further IRQs and polls the ring in softirq (`NET_RX_SOFTIRQ` / `ksoftirqd`) $\to$ `netif_receive_skb()` inspects EtherType $\to$ dispatches to `ip_rcv()` (`0x0800`), `arp_rcv()` (`0x0806`), or `ipv6_rcv()` (`0x86DD`).
2. **ARP / Neighbor Cache (`struct neigh_table`):**
   - Maintained in kernel (`arp_tbl` for IPv4, `nd_tbl` for IPv6).
   - **State Machine:** `INCOMPLETE` (packets queued while waiting for ARP/NDP reply) $\to$ `REACHABLE` (confirmed within `base_reachable_time_ms`, default 30 s) $\to$ `STALE` (timer expired; still usable, triggers `DELAY` on next TX) $\to$ `DELAY` (5 s grace period for upper-layer confirmation like TCP ACK) $\to$ `PROBE` (actively unicast-probes neighbor) $\to$ `FAILED` (returns `ICMP Host Unreachable` locally).
   - `PERMANENT` entries never expire (manually added via `ip neigh add ... nud permanent`).

### MTU, Fragmentation, and Path MTU Discovery (PMTUD)

**Math of an Ethernet MTU:**
- Standard Ethernet payload limit = **1500 bytes** (MTU).
- IPv4 header (no options) = **20 bytes**. ICMP Echo header = **8 bytes**.
- Therefore, maximum unfragmented `ping` payload = $1500 - 20 - 8 = \mathbf{1472\text{ bytes}}$.
- For IPv6 (40-byte fixed header + 8-byte ICMPv6 header): $1500 - 40 - 8 = \mathbf{1452\text{ bytes}}$.

**PMTUD Mechanism (RFC 1191 IPv4 / RFC 8201 IPv6):**
1. Sender sets the **DF (Don't Fragment)** bit in IPv4 (IPv6 routers *never* fragment).
2. If an intermediate router's egress MTU is smaller than the packet (e.g., a 1300-byte VPN tunnel), the router drops the packet and returns **ICMP Type 3 Code 4 (Fragmentation Needed)** (IPv4) or **ICMPv6 Type 2 (Packet Too Big)** (IPv6) containing `Next-Hop MTU = 1300`.
3. Sender updates its cached Path MTU for that destination and retransmits smaller packets.
4. **Failure Mode (PMTUD Blackhole):** If a misconfigured firewall drops ICMP Type 3 Code 4 / ICMPv6 Type 2, small packets (SSH handshake, TCP `SYN`) succeed, while bulk data transfers (1460-byte TCP segments) stall indefinitely.

---

## 6. Dependencies

| Dependency | Component | Why It Is Required |
| :--- | :--- | :--- |
| **Kernel Drivers** | NIC driver (`e1000e`, `ixgbe`, `virtio_net`, `mlx5_core`) | Interacts with PCIe/MMIO registers and DMA ring buffers |
| **Kernel Subsystems** | `net/core`, `net/ethernet`, `net/ipv4/arp.c`, `net/ipv6/ndisc.c` | Implements `sk_buff`, NAPI, EtherType dispatch, neighbor tables |
| **Firmware** | `linux-firmware` (e.g., `/lib/firmware/intel/`, `mellanox/`) | Microcode required by physical NICs/PHYs during initialization |
| **Userspace Tools** | `iproute2` (`ip`), `ethtool`, `arping`, `ndisc6` | Netlink configuration of links/neighbors and PHY/ioctl diagnostics |
| **Capabilities** | `CAP_NET_ADMIN` (or UID 0) | Modifying link state (`UP/DOWN`), MTU, MAC, or neighbor cache |

---

## 7. Command-Line Interface

### Quick Reference (13-Dimension Summary)

#### Tool 1: `ip link` / `ip neigh` (`iproute2`)
1. **Binary identity:** `/usr/sbin/ip`, package `iproute2`.
2. **Purpose:** Netlink-based replacement for deprecated `ifconfig`/`arp` to manage L2 interfaces, MTUs, MACs, and ARP/NDP caches.
3. **Syntax:** `ip [OPTIONS] { link | neigh } { show | set | add | del | flush } [ARGS]`.
4. **Options:** `-s`/`-s -s` (stats), `-j`/`-p` (JSON/pretty), `-br` (brief), `-4`/`-6` (family filter).
5. **Input:** CLI arguments or batch file (`ip -b <file>`).
6. **Output:** Human-readable text or JSON to `stdout`; Netlink errors to `stderr`.
7. **Side effects:** Ephemeral kernel state mutation (lost on reboot).
8. **Permissions:** `show` unprivileged; `set`/`add`/`del`/`flush` require `CAP_NET_ADMIN`.
9. **Exit codes:** `0` success; `1` syntax error; `2` kernel/Netlink error.
10. **Verification:** `ip -s -s link show dev <if>`, `ip neigh show dev <if>`.
11. **Error diagnosis:** `Cannot find device` (check `ip -br link`); `RTNETLINK answers: Invalid argument` (MTU > driver max or invalid MAC).
12. **Discovery:** `ip link help`, `man 8 ip-link`, `man 8 ip-neighbour`.
13. **Distro notes:** Identical `iproute2` semantics on Debian 12 / Ubuntu 24.04 and RHEL 8/9.

#### Tool 2: `ethtool`
1. **Binary identity:** `/usr/sbin/ethtool`, package `ethtool`.
2. **Purpose:** Inspects/configures L1 PHY (speed, duplex, autoneg, SFP DOM) and NIC offloads/rings.
3. **Syntax:** `ethtool [FLAGS] DEVNAME` or `ethtool <-s|-k|-K|-g|-G|-m|-S|-i> DEVNAME [ARGS]`.
4. **Options:** `-S` (driver stats), `-k`/`-K` (offloads), `-g`/`-G` (ring sizes), `-m` (SFP EEPROM/DOM), `-i` (driver/firmware), `-s` (speed/duplex).
5. **Input:** CLI arguments + device name via `ethtool` Netlink/ioctl.
6. **Output:** Key-value diagnostic text to `stdout`; `stderr` for unsupported virtual NIC ops.
7. **Side effects:** Ephemeral NIC register changes; forcing speed/duplex risks duplex mismatch.
8. **Permissions:** Basic query unprivileged; `-m`, `-s`, `-K`, `-G` require `CAP_NET_ADMIN`.
9. **Exit codes:** `0` success; non-zero (`1`, `75`, `95`) on error/unsupported op.
10. **Verification:** `ethtool <dev>` (`Link detected: yes`, `Duplex: Full`).
11. **Error diagnosis:** `Link detected: no` (cable/SFP/switch port); `Operation not supported` (expected on `veth`/`virtio`).
12. **Discovery:** `ethtool --help`, `man 8 ethtool`.
13. **Distro notes:** Kernel 5.6+ uses Netlink (`ETHTOOL_MSG_*`) on both Debian 12 and RHEL 9.

---

### Full 10-Part Command Pedagogy: `ip link`

#### A. Problem & Motivation
Legacy `ifconfig` used `ioctl` calls that could not represent modern Linux networking concepts (multiple IPs per interface, namespaces, `veth`, VLANs, VRFs, or detailed hardware drop counters) and truncated long interface names. `ip link` communicates directly with the kernel over **RTNETLINK** sockets to atomically inspect and mutate Layer 2 link objects.

#### B. Command Identity
- **Binary:** `/usr/sbin/ip` (symlinked to `/sbin/ip`)
- **Package:** `iproute2` (Debian/Ubuntu), `iproute` (RHEL/Rocky)
- **Subsystem:** `RTNETLINK` (`NETLINK_ROUTE`)

#### C. Syntax Grammar
```text
ip [ -br | -s | -j | -p | -n NETNS ] link { show [ dev DEV ] | set dev DEV { up | down | mtu MTU | address LLADDR | master MASTER | nomaster } | add [ link DEV ] name NAME type TYPE [ TYPE_ARGS ] | del dev DEV }
```

#### D. Token-by-Token Explanation of a Real Command
Command:
```bash
sudo ip -s -s -br link show dev enp1s0
```
- `sudo`: Elevates privileges (optional for `show`, mandatory for `set`/`add`/`del`).
- `ip`: Invokes the `iproute2` multi-call binary.
- `-s -s`: Global option repeated twice—requests extended Layer 2 statistics including RX `crc`, `frame`, `fifo`, `missed` errors, and TX `aborted`, `carrier` errors.
- `-br`: Brief tabular output mode (1 line per interface: Name, State, MAC, Flags).
- `link`: Selects the Layer 2 link object family (`RTM_GETLINK`).
- `show`: Subcommand to query rather than mutate.
- `dev enp1s0`: Filters output to the single interface `enp1s0`.

#### E. Engineering Decision Analysis
- **Why `-br` vs default?** Default `ip link` outputs 4+ lines per interface, making servers with 32 interfaces/containers unreadable. `-br` gives an instant operational overview.
- **Why `ip link set dev eth0 mtu 9000` instead of editing Netplan first?** Immediate runtime testing (`ip link`) lets you validate switch support before committing persistent configuration.
- **Safety:** Changing `mtu` or `address` on a live SSH interface can briefly reset the carrier or drop the session; test on out-of-band console or secondary interfaces first.

#### F. Input / Output Semantics
- **Flags distinction:** `<BROADCAST,MULTICAST,UP,LOWER_UP>`:
  - `UP` = Administrative state (kernel/admin enabled the interface).
  - `LOWER_UP` = Physical carrier state (L1 link is electrically/optically active).
  - `NO-CARRIER` = Admin `UP`, but L1 cable/SFP/switch port is down!
- **Batch input:** `ip -b commands.txt` executes atomic sequences from a file.

#### G. Reproducible Execution & Observation
```bash
$ ip -br link show
lo               UNKNOWN        00:00:00:00:00:00 <LOOPBACK,UP,LOWER_UP>
enp1s0           UP             52:54:00:1a:2b:3c <BROADCAST,MULTICAST,UP,LOWER_UP>

$ ip -s link show dev enp1s0
2: enp1s0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 qdisc fq_codel state UP mode DEFAULT group default qlen 1000
    link/ether 52:54:00:1a:2b:3c brd ff:ff:ff:ff:ff:ff
    RX:  bytes packets errors dropped  missed   mcast
       1048576    1200      0       0       0       0
    TX:  bytes packets errors dropped carrier collsns
        524288     900      0       0       0       0
```

#### H. Variations & Counterexamples
- **Bringing interface up/down:** `sudo ip link set dev enp1s0 up`
- **Changing MAC address (must be unicast `I/G=0`):** `sudo ip link set dev enp1s0 address 52:54:00:aa:bb:cc`
- **Counterexample (Invalid MAC):** Setting `address 53:54:00:aa:bb:cc` (`0x53` has LSB `1` = multicast!) fails with `RTNETLINK answers: Cannot assign requested address`.

#### I. Verification & Troubleshooting
- Verify JSON automation output: `ip -j link show dev enp1s0 | jq '.[0].operstate'`
- If `state DOWN` and `NO-CARRIER`: check physical cable/SFP, then run `ethtool enp1s0`.

#### J. Discovery & Transfer
- `ip link help` lists all supported virtual link types (`veth`, `bridge`, `vlan`, `wireguard`, `vxlan`, `dummy`, `bond`).
- `man 8 ip-link` documents every Netlink attribute.

---

### Full 10-Part Command Pedagogy: `ethtool`

#### A. Problem & Motivation
`ip link` operates at Layer 2 and only sees whether `LOWER_UP` is true or false. It cannot tell you *why* a link is slow (100 Mbps Half-Duplex instead of 10 Gbps Full-Duplex), whether an optical SFP transceiver is overheating or receiving `-25 dBm` weak light, or whether the NIC RX ring buffer is overflowing due to insufficient descriptors. `ethtool` queries and tunes the L1 PHY and NIC hardware driver directly.

#### B. Command Identity
- **Binary:** `/usr/sbin/ethtool`
- **Package:** `ethtool` (Debian/Ubuntu and RHEL)
- **Subsystem:** `ethtool` Generic Netlink (`ETHTOOL_MSG_*`) / `SIOCETHTOOL` ioctl

#### C. Syntax Grammar
```text
ethtool [ -i | -S | -k | -g | -m | -P ] DEVNAME
ethtool -s DEVNAME [ speed N ] [ duplex half|full ] [ autoneg on|off ]
ethtool -K DEVNAME FEATURE on|off ...
ethtool -G DEVNAME [ rx N ] [ tx N ]
```

#### D. Token-by-Token Explanation of a Real Command
Command:
```bash
sudo ethtool -G enp1s0 rx 4096 tx 4096
```
- `sudo`: Ring buffer reallocation requires `CAP_NET_ADMIN`.
- `ethtool`: Invokes the NIC/PHY control utility.
- `-G`: Ring parameter modification mode (lowercase `-g` queries current vs. hardware maximums).
- `enp1s0`: Target NIC device name.
- `rx 4096`: Sets the RX DMA descriptor ring to 4096 packets (absorbs microbursts before `rx_missed_errors` occur).
- `tx 4096`: Sets the TX DMA descriptor ring to 4096 packets.

#### E. Engineering Decision Analysis
- **Auto-negotiation vs. Forced Speed/Duplex:** For `1000BASE-T` (1 GbE) and faster, **auto-negotiation is mandatory** by IEEE 802.3. Disabling `autoneg` on one side causes the other side to fall back to `Half-Duplex` (parallel detection), creating a catastrophic **duplex mismatch** (late collisions, < 1% throughput). Only disable `autoneg` if both ends are explicitly forced identically on legacy 100M hardware.
- **Ring Sizing Tradeoff:** Larger rings (`4096`) prevent packet drops during CPU softirq spikes, but increase worst-case queueing latency (bufferbloat). Always run `ethtool -g <dev>` first to see the hardware `Pre-set maximums`.

#### F. Input / Output Semantics
- `ethtool <dev>` prints `Supported link modes`, `Advertised link modes`, `Speed`, `Duplex`, `Auto-negotiation`, and `Link detected: yes|no`.
- `ethtool -m <dev>` decodes SFF-8472 / QSFP DOM EEPROMs: Laser bias current, Tx power (`mW` / `dBm`), Rx optical power (`dBm`), and module temperature (`C`).

#### G. Reproducible Execution & Observation
```bash
$ ethtool enp1s0
Settings for enp1s0:
        Supported ports: [ TP ]
        Supported link modes:   1000baseT/Full 10000baseT/Full
        Supports auto-negotiation: Yes
        Speed: 10000Mb/s
        Duplex: Full
        Auto-negotiation: on
        Link detected: yes
```

#### H. Variations & Counterexamples
- **Inspecting hardware drops:** `ethtool -S enp1s0 | grep -E 'err|drop|miss|crc'`
- **Inspecting offloads:** `ethtool -k enp1s0` (shows `tcp-segmentation-offload: on`, `generic-receive-offload: on`).
- **Counterexample (Virtual NIC):** Running `sudo ethtool -m veth0` fails with `Cannot get module EEPROM information: Operation not supported` because virtual interfaces have no physical SFP transceiver.

#### I. Verification & Troubleshooting
- After changing ring sizes (`-G`), verify with `ethtool -g enp1s0` under `Current hardware settings` and monitor `ethtool -S enp1s0` to confirm `rx_missed_errors` stops incrementing.

#### J. Discovery & Transfer
- `man 8 ethtool` for all flags; `/sys/class/net/<dev>/statistics/` exposes standard counters without `ethtool`.

---

## 8. Configuration Language

Persistent L1/L2 settings (MTU, MAC address, speed/duplex) are configured via distribution network managers rather than raw `ip`/`ethtool` commands.

### 1. Debian `ifupdown` (`/etc/network/interfaces`) — Character & Semantic Level
```text
# /etc/network/interfaces — Primary interface configuration
auto enp1s0
iface enp1s0 inet static
    address 192.0.2.10/24
    gateway 192.0.2.1
    mtu 9000
    hwaddress ether 52:54:00:1a:2b:3c
```
- **Character-level lexical rules:**
  - `#`: Comment character (must be at the start of a line; inline comments after directives are *not* reliably supported).
  - Whitespace / indentation: Leading spaces/tabs before `address`, `mtu`, etc., are conventional for readability inside an `iface` stanza, though `ifupdown` parses line-by-line keywords.
  - `auto <if>`: Brings interface up at boot during `networking.service` start (blocks boot if interface is missing). Alternative: `allow-hotplug <if>` (triggered asynchronously by `udev` when hardware appears).
  - `iface <name> <family> <method>`: Declares a stanza (`inet` = IPv4, `inet6` = IPv6; `static`, `dhcp`, `manual`).
  - `hwaddress ether <MAC>`: Colon-separated 6-byte hex MAC passed to `ip link set address`.
- **Semantic behavior:** `ifup` runs sequentially per interface. A syntax error in `enp1s0` aborts `enp1s0` without necessarily failing `lo` or `enp2s0`. `source /etc/network/interfaces.d/*` includes drop-in files.

### 2. Ubuntu `Netplan` (`/etc/netplan/*.yaml`) — Character & Semantic Level
```yaml
# /etc/netplan/01-netcfg.yaml (mode 0600 recommended)
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      mtu: 9000
      macaddress: "52:54:00:1a:2b:3c"
      dhcp4: true
```
- **Character-level lexical rules:**
  - **2-space indentation** (YAML **forbids tabs** `\t` for indentation—a single tab causes `Invalid YAML` and fails closed!).
  - `:` followed by a space separates mapping keys from values (`mtu: 9000`).
  - Quotes (`"..."`): Mandatory around `macaddress` or IPv6 addresses containing colons (`"2001:db8::1/64"`) if ambiguity with YAML mappings could occur.
  - `#`: Comment character anywhere after whitespace.
  - **Strict Data Types:** `mtu: 9000` is an integer; `dhcp4: true` is a boolean (`true`/`false`, not `"yes"`).
- **Semantic behavior:** `netplan generate` compiles all `/etc/netplan/*.yaml` files in **lexicographical order** (`01-*.yaml` merged with `99-*.yaml`, later keys override earlier keys) into `/run/systemd/network/*.network` (when `renderer: networkd`) or `/run/NetworkManager/system-connections/` (when `renderer: NetworkManager`). Validation via `sudo netplan try` applies the config and **automatically reverts after 120 seconds** if you lose SSH and fail to press Enter!

### Formal Comparison of Linux Interface Configuration Languages
| Feature | Debian `ifupdown` (`/etc/network/interfaces`) | Ubuntu `Netplan` (`/etc/netplan/*.yaml`) | RHEL `NetworkManager` (`/etc/NetworkManager/system-connections/*.nmconnection`) |
| :--- | :--- | :--- | :--- |
| **Parser & Reload** | `ifup`/`ifdown` (`ifreload` if `ifupdown2`) | `netplan generate` $\to$ `systemd-networkd` / `NM` | `NetworkManager` daemon (`nmcli con reload`) |
| **Syntax** | Line-oriented stanza, `#` line comments | Strict YAML (spaces only, `: `, `#` comments) | INI keyfile (`[section]`, `key=value`, `#` comments) |
| **Precedence** | Main file + `source /etc/network/interfaces.d/*` | Lexicographical merge across `/etc/netplan/*.yaml` | Highest `autoconnect-priority` wins per device |
| **Validation** | `ifup --no-act` | `netplan try` (120 s auto-revert) / `netplan generate` | `nmcli connection verify` |
| **Error Behavior** | Fails per interface; partial up possible | Fails entire YAML parse on syntax error (fail-closed) | Refuses world-readable keyfiles (`mode != 0600`) |

---

## 9. Installation and Implementation

### Manual Deployment & Distro Comparison
1. **Debian / Ubuntu:**
   - Core tools: `sudo apt update && sudo apt install -y iproute2 ethtool arping ndisc6`
   - Persistent config: `/etc/netplan/01-netcfg.yaml` (Ubuntu) or `/etc/network/interfaces` (Debian). Permissions: `sudo chmod 600 /etc/netplan/*.yaml` (`root:root`).
   - Apply: `sudo netplan try` (Ubuntu) or `sudo systemctl restart networking` (Debian).
2. **RHEL / Rocky / AlmaLinux:**
   - Core tools: `sudo dnf install -y iproute ethtool iputils`
   - Persistent config: `sudo nmcli connection modify "System enp1s0" 802-3-ethernet.mtu 9000` $\to$ writes `/etc/NetworkManager/system-connections/System enp1s0.nmconnection` (`root:root`, `0600`).
   - Apply: `sudo nmcli connection up "System enp1s0"`.

---

## 10. Verification and Validation

| Check | Command | Healthy Output (Validation Criteria) | Failure Indicator |
| :--- | :--- | :--- | :--- |
| **Admin & Carrier State** | `ip -br link show dev enp1s0` | `enp1s0 UP 52:54:00:1a:2b:3c <BROADCAST,MULTICAST,UP,LOWER_UP>` | `NO-CARRIER` (L1 down) or `DOWN` (admin down) |
| **Speed & Duplex** | `ethtool enp1s0` | `Speed: 1000Mb/s`, `Duplex: Full`, `Link detected: yes` | `Speed: 100Mb/s`, `Duplex: Half`, `Link detected: no` |
| **L2 Error Counters** | `ip -s -s link show dev enp1s0` | `errors 0`, `dropped 0`, `crc 0`, `frame 0` | Incrementing `crc`/`frame` (bad cable/SFP/duplex) |
| **ARP / NDP Cache** | `ip neigh show dev enp1s0` | `192.0.2.1 lladdr aa:bb:cc:dd:ee:ff REACHABLE` | `INCOMPLETE` or `FAILED` (no L2 reply) |
| **Path MTU Probe** | `ping -M do -s 1472 -c 3 192.0.2.1` | 3 replies (1472 + 20 IP + 8 ICMP = 1500 B) | `Message too long` or 100% loss with `-M do` |

---

## 11. Troubleshooting

### 10-Step Structured Engineering Diagnostic Method (L1/L2 Focus)
1. **Define the Symptom:** Isolate whether failure affects all traffic, only large packets, or specific L2 neighbors.
2. **Check Admin State:** `ip link show` — verify `UP` flag is set (`ip link set dev <if> up` if missing).
3. **Check Physical Carrier:** Look for `LOWER_UP` in `ip link` and `Link detected: yes` in `ethtool`.
4. **Inspect Optical/Electrical Health:** `ethtool -m <if>` (check Rx power against transceiver sensitivity, typically `-14 dBm` to `0 dBm`).
5. **Check Speed/Duplex Negotiation:** Ensure both sides use `Auto-negotiation: on`, or both match manually. Half-duplex on one side + full-duplex on the other causes late collisions and severe throughput collapse.
6. **Inspect L2 Error Counters:** `ethtool -S <if>` and `ip -s -s link` — look for `rx_crc_errors`, `rx_fcs_errors`, `rx_missed_errors` (ring buffer overflow).
7. **Verify Neighbor Resolution (ARP/NDP):** `ip neigh show` — if `INCOMPLETE`/`FAILED`, run `tcpdump -n -e -i <if> arp or icmp6` to see if requests leave and replies return.
8. **Check for L2 Loops / MAC Flapping:** Rapidly spiking RX packet rates, high CPU, and duplicate frames indicate a switching loop (verify STP root/port states on switches).
9. **Verify MTU & PMTUD:** Test `ping -M do -s 1472` (IPv4) or `ping -6 -M do -s 1452` (IPv6). If small pings work and 1500-byte pings fail, inspect intermediate tunnel/VLAN MTUs or blocked ICMP.
10. **Isolate & Remediate:** Swap patch cable/SFP, fix duplex/MTU/STP, and re-verify counters remain flat.

---

## 12. Security

- **ARP Spoofing / Cache Poisoning:** Because ARP is stateless, any host on the LAN can send unsolicited gratuitous ARP replies claiming to own the gateway IP. Mitigations: **Dynamic ARP Inspection (DAI)** + **DHCP Snooping** on managed switches; static ARP entries (`nud permanent`) for critical point-to-point links.
- **NDP Spoofing & Rogue RA:** Equivalent IPv6 attack where a rogue host sends spoofed Router Advertisements. Mitigations: **RA Guard (RFC 6105)** and **SEND (RFC 3971)** / SAVI on switches.
- **MAC Flooding (CAM Table Overflow):** Attackers flood random source MACs to overflow the switch CAM table, forcing the switch to fail-open into hub-like flooding. Mitigation: **Port Security** (max MACs per port).
- **STP Manipulation:** Attackers inject superior BPDUs (`Priority 0`) to become Root Bridge and intercept traffic. Mitigations: **BPDU Guard** on access ports and **Root Guard** on distribution links.

---

## 13. Advanced Engineering

- **Jumbo Frames (MTU 9000):** Reduces per-packet CPU interrupt overhead and header-to-payload ratio for storage (iSCSI, NFS, Ceph) and east-west datacenter traffic. **Critical Rule:** Every L2 device (NICs, switches, LAGs) in the broadcast domain must be configured with the *exact same* MTU (e.g., 9000 or 9216 on switches to accommodate 802.1Q/VXLAN headers); mismatched MTUs cause silent frame drops.
- **NIC Offloads & Ring Tuning:**
  - **TSO/GSO (TCP/Generic Segmentation Offload)** and **GRO (Generic Receive Offload)** batch multiple 1500-byte segments into 64 KB super-packets in the kernel/NIC, dramatically increasing throughput.
  - **RSS (Receive Side Scaling)** hashes the 4-tuple across multiple RX queues/CPU cores to avoid single-core `ksoftirqd` bottlenecks.
  - Increasing ring size (`ethtool -G eth0 rx 4096 tx 4096`) absorbs microbursts at the cost of slight bufferbloat latency.
- **TCP MSS Clamping:** When PMTUD is broken on the Internet, edge routers clamp the TCP **MSS (Maximum Segment Size)** option in `SYN` packets (`MSS = MTU - 40` for IPv4, `MTU - 60` for IPv6) via `nftables` (`tcp option maxseg size set rt mtu`).

---

## 14. Practical Laboratories: L2 Switching, ARP/NDP, and PMTUD Blackhole Injection

1. **Learning Objective:** Build an isolated L2/L3 topology using Linux network namespaces and `veth` pairs, observe ARP/NDP resolution, and diagnose a deliberate MTU/PMTUD blackhole.
2. **Required Knowledge:** Linux namespaces basics, `ip link`, `ip addr`, `ping`.
3. **Required Environment:** Any Linux host (kernel $\ge 5.4$) with `iproute2`, `tcpdump`, `nftables` (or `iptables`), and `sudo`.
4. **Topology:**
   ```
   [ns-host1 (veth1: 10.0.1.10/24)] <--- MTU 1500 ---> [ns-rtr (r-eth1: 10.0.1.1/24 | r-eth2: 10.0.2.1/24)] <--- MTU 1300 ---> [ns-host2 (veth2: 10.0.2.20/24)]
   ```
5. **Addressing Plan:**
   - `ns-host1`: `10.0.1.10/24`, GW `10.0.1.1`
   - `ns-rtr`: `10.0.1.1/24` (MTU 1500), `10.0.2.1/24` (MTU 1300)
   - `ns-host2`: `10.0.2.20/24`, GW `10.0.2.1` (MTU 1300)
6. **Initial Conditions:** Clean host without conflicting namespaces (`ns-host1`, `ns-rtr`, `ns-host2`).
7. **Tasks:**
   ```bash
   sudo ip netns add ns-host1
   sudo ip netns add ns-rtr
   sudo ip netns add ns-host2

   sudo ip link add veth1 type veth peer name r-eth1
   sudo ip link add veth2 type veth peer name r-eth2

   sudo ip link set veth1 netns ns-host1
   sudo ip link set r-eth1 netns ns-rtr
   sudo ip link set r-eth2 netns ns-rtr
   sudo ip link set veth2 netns ns-host2

   sudo ip netns exec ns-host1 ip addr add 10.0.1.10/24 dev veth1
   sudo ip netns exec ns-host1 ip link set veth1 up
   sudo ip netns exec ns-host1 ip route add default via 10.0.1.1

   sudo ip netns exec ns-rtr ip addr add 10.0.1.1/24 dev r-eth1
   sudo ip netns exec ns-rtr ip addr add 10.0.2.1/24 dev r-eth2
   sudo ip netns exec ns-rtr ip link set r-eth1 up
   sudo ip netns exec ns-rtr ip link set r-eth2 mtu 1300 up
   sudo ip netns exec ns-rtr sysctl -w net.ipv4.ip_forward=1

   sudo ip netns exec ns-host2 ip addr add 10.0.2.20/24 dev veth2
   sudo ip netns exec ns-host2 ip link set veth2 mtu 1300 up
   sudo ip netns exec ns-host2 ip route add default via 10.0.2.1
   ```
8. **Expected Behavior:**
   - Normal ping (`ping -c 2 10.0.2.20`) succeeds.
   - `ip netns exec ns-host1 ip neigh` shows `10.0.1.1` `REACHABLE`.
   - `ping -M do -s 1400 10.0.2.20` triggers `Frag needed and DF set (mtu = 1300)` from `10.0.1.1`.
9. **Verification Commands:**
   ```bash
   sudo ip netns exec ns-host1 ping -c 2 -M do -s 1400 10.0.2.20
   sudo ip netns exec ns-host1 ip neigh show
   ```
10. **Failure Scenario (Fault Injection — PMTUD Blackhole):**
    Block ICMP on `ns-rtr` so `Frag needed` never reaches `ns-host1`:
    ```bash
    sudo ip netns exec ns-rtr nft add table inet filter
    sudo ip netns exec ns-rtr nft add chain inet filter output '{ type filter hook output priority 0; }'
    sudo ip netns exec ns-rtr nft add rule inet filter output icmp type destination-unreachable drop
    ```
    Now run `sudo ip netns exec ns-host1 ping -c 3 -M do -s 1400 10.0.2.20`. Notice 100% packet loss with **no error message** (silent blackhole), whereas `-s 1000` still succeeds!
11. **Systematic Troubleshooting Guide:**
    - Capture on `ns-rtr` (`r-eth1`) with `tcpdump -ni r-eth1`: observe 1428-byte packets arriving with `DF` set, and no reply leaving `r-eth2`.
    - Check `nft list ruleset` inside `ns-rtr` to identify the dropped `destination-unreachable` ICMP packets.
12. **Cleanup and Recovery:**
    ```bash
    sudo ip netns del ns-host1
    sudo ip netns del ns-rtr
    sudo ip netns del ns-host2
    ```
13. **Further Experiments:** Repeat using IPv6 (`fc00:1::/64`, `fc00:2::/64`) and observe `ICMPv6 Packet Too Big` and `ip -6 neigh` Solicited-Node Multicast.

---

## 15. Assessment

| Level | Evaluation Prompt |
| :--- | :--- |
| **Level 1 (Recall)** | Identify the byte offsets and sizes of Destination MAC, Source MAC, EtherType, and FCS in an Ethernet II frame. |
| **Level 2 (Comprehension)** | Explain why Ethernet switches require STP on redundant topologies, whereas IP routers do not suffer infinite L3 loops. |
| **Level 3 (Application)** | Using `ip link` and `ethtool`, diagnose a server reporting intermittent packet loss and slow throughput on `enp3s0`. |
| **Level 4 (Analysis)** | Given a `tcpdump` capture showing TCP `SYN` succeeding but `HTTP GET` responses stalling after 1460-byte segments, isolate the PMTUD failure and prove it experimentally. |
| **Level 5 (Architecture)** | Design a dual-homed top-of-rack L2/L3 boundary with Jumbo Frames (MTU 9000), RSTP root placement, and DAI/BPDU Guard, documenting failure modes during link failover. |

---

## 16. References

- **RFC 826:** *An Ethernet Address Resolution Protocol (ARP)* (1982)
- **RFC 1122:** *Requirements for Internet Hosts — Communication Layers* (1989)
- **RFC 1191:** *Path MTU Discovery* (1990)
- **RFC 4861:** *Neighbor Discovery for IP version 6 (IPv6)* (2007)
- **RFC 8201:** *Path MTU Discovery for IP version 6* (2017)
- **IEEE 802.3:** *IEEE Standard for Ethernet*
- **IEEE 802.1D / 802.1w:** *Media Access Control (MAC) Bridges / Rapid Spanning Tree Protocol*
- **Linux man-pages:** `ip-link(8)`, `ip-neighbour(8)`, `ethtool(8)`, `arp(7)`
- **Linux Kernel Documentation:** `Documentation/networking/netdevices.rst`, `Documentation/networking/scaling.rst`
