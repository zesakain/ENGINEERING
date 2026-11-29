# D1: Physical Layer, Data Link Layer, and Ethernet

**Domain:** D — Network Engineering  
**Module:** D1  
**Status:** Complete  
**Prerequisites:** Basic Linux CLI navigation, binary/hexadecimal representation  

---

## 1. Introduction and Problem Definition

Every network communication—from a kernel `sendmsg()` syscall to an HTTP/3 request—must ultimately traverse a physical medium as electrical voltage pulses, optical light pulses, or radio frequency waves. The **Physical Layer (Layer 1)** and **Data Link Layer (Layer 2)** solve the foundational engineering problem of transforming raw bits on a shared or point-to-point medium into reliable, framed, addressable hop-by-hop delivery between directly connected nodes.

### Why This Layer Exists
1. **Signal-to-Bit Conversion:** Physical media distort signals through attenuation, crosstalk, and electromagnetic interference (EMI). Layer 1 defines line coding, modulation, and clock recovery so a receiver can unambiguously sample `0` and `1` bits.
2. **Frame Delimitation:** A continuous stream of bits has no inherent boundaries. Layer 2 inserts preambles, start-of-frame delimiters, and length/type fields to mark where one Protocol Data Unit (PDU) ends and the next begins.
3. **Local Addressing & Media Access:** Multiple hosts on a shared broadcast domain (or switched fabric) need hardware identifiers (MAC addresses) and collision/loop avoidance mechanisms (CSMA/CD historically, full-duplex switching + STP today).
4. **Error Detection:** Bit flips occur on physical links. Layer 2 appends a Frame Check Sequence (FCS) using CRC-32 so corrupted frames are discarded before reaching the kernel's IP stack.
5. **Layer 2-to-Layer 3 Binding & MTU:** IPv4 and IPv6 operate on logical addresses, whereas Ethernet switches forward on MAC addresses. ARP (IPv4) and NDP (IPv6) bridge this gap, while Maximum Transmission Unit (MTU) and Path MTU Discovery (PMTUD) govern the largest payload a link can carry without fragmentation or silent drops.

### Alternatives and Historical Motivation
Before IEEE 802.3 Ethernet achieved dominance, competing Layer 2 technologies included **Token Ring (IEEE 802.5)**, **FDDI**, **ATM (Asynchronous Transfer Mode)**, and **Frame Relay**. Ethernet won because of its low hardware cost, simple frame format, backward-compatible speed scaling (10 Mbps → 100 Mbps → 1 GbE → 10/25/40/100/400 GbE), and transition from shared coaxial buses to full-duplex switched fabrics.

---

## 2. History and Terminology

### Evolution
- **1973–1980:** Bob Metcalfe and David Boggs at Xerox PARC invented Ethernet (2.94 Mbps over thick coaxial cable), later standardized by DEC, Intel, and Xerox as **DIX Ethernet II** (10 Mbps).
- **1983:** IEEE standardized **802.3** (10BASE5), introducing the Length field where Ethernet II used EtherType. Today's networks predominantly carry **Ethernet II** frames (EtherType $\ge 0x0600$).
- **1984:** ISO published the **OSI Reference Model** (ISO/IEC 7498) as a 7-layer conceptual framework, while the DoD/IETF **TCP/IP (4-layer) model** (RFC 1122) guided practical Internet implementation.
- **1990s:** Transition from shared hubs (half-duplex, CSMA/CD) to **microsegmented full-duplex switches**, eliminating collisions and enabling wire-speed forwarding via ASICs.
- **1990–2001:** **Spanning Tree Protocol (IEEE 802.1D)** solved Layer 2 switching loops; **Rapid STP (802.1w)** reduced convergence from 30–50 seconds to sub-second/few-second timescales.

### Canonical Vocabulary
| Term | Expansion / Definition |
| :--- | :--- |
| **OSI** | Open Systems Interconnection (7-layer reference model) |
| **PDU** | Protocol Data Unit (L1: Bit, L2: Frame, L3: Packet, L4: Segment/Datagram) |
| **NIC** | Network Interface Card (implements L1 PHY + L2 MAC) |
| **PHY** | Physical Layer transceiver (handles electrical/optical signaling) |
| **MAC** | Media Access Control (L2 sublayer + 48-bit hardware address) |
| **OUI** | Organizationally Unique Identifier (upper 24 bits of a MAC address, assigned by IEEE) |
| **SFD** | Start Frame Delimiter (`0xAB` / `10101011` ending the Ethernet preamble) |
| **FCS** | Frame Check Sequence (32-bit CRC trailer for error detection) |
| **ARP** | Address Resolution Protocol (RFC 826; maps IPv4 $\to$ MAC) |
| **NDP** | Neighbor Discovery Protocol (RFC 4861; IPv6 replacement for ARP, using ICMPv6) |
| **BPDU** | Bridge Protocol Data Unit (control frame exchanged by switches running STP) |
| **MTU** | Maximum Transmission Unit (max L3 payload size in bytes; 1500 for standard Ethernet) |
| **PMTUD** | Path MTU Discovery (mechanism to find the smallest MTU along an end-to-end path) |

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
- **Copper (Twisted Pair — UTP/STP):** Cat5e/Cat6/Cat6a/Cat8 using RJ45 (8P8C). Differential signaling across twisted pairs cancels EMI. `1000BASE-T` (1 GbE) uses all 4 pairs simultaneously with **PAM5** (5-level Pulse Amplitude Modulation) and echo cancellation up to 100 m.
- **Twinax / DAC (Direct Attach Copper):** Passive/active SFP+/SFP28 cables for short-reach (1–7 m) top-of-rack switch-to-server links.
- **Optical Fiber:**
  - **Single-Mode Fiber (SMF, 9/125 µm, yellow jacket):** Laser light (1310 nm / 1550 nm), minimal modal dispersion, 10 km–80+ km (`10GBASE-LR`).
  - **Multi-Mode Fiber (MMF, 50/125 µm OM3/OM4, aqua jacket):** VCSEL LED/laser (850 nm), shorter reach up to 300–400 m (`10GBASE-SR`).
- **Line Encoding Schemes:**
  - **Manchester (10BASE-T):** Transition in the middle of every bit period guarantees clock recovery (50% efficiency).
  - **4B/5B + MLT-3 (100BASE-TX):** Maps 4 data bits to 5 line bits to ensure sufficient transitions, then encodes with 3 voltage levels.
  - **8B/10B (1000BASE-X):** Maps 8 bits to 10 bits for DC balance and clock recovery (20% overhead).
  - **64B/66B (10GBASE-R / 25GBASE-R):** Reduces overhead to ~3.125% while guaranteeing transitions via scrambling.
  - **PAM4 (100G/400GBASE):** Encodes 2 bits per symbol using 4 amplitude levels, doubling bit rate without doubling baud rate.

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

- **Preamble (7 bytes of `0xAA`) + SFD (`0xAB`):** Synchronizes receiver clock and marks frame start. Stripped by NIC hardware before passing the frame to the OS kernel.
- **Destination & Source MAC (6 bytes each):** Hardware addresses.
- **EtherType (2 bytes):** Values $\ge 0x0600$ identify the L3 protocol (`0x0800` = IPv4, `0x0806` = ARP, `0x86DD` = IPv6, `0x8100` = 802.1Q VLAN tag). Values $\le 0x05DC$ (1500) indicate IEEE 802.3 payload length (used with 802.2 LLC).
- **Payload (46–1500 bytes):** Minimum 46 bytes (ensures minimum 64-byte frame size for CSMA/CD slot time; smaller payloads are zero-padded). Maximum 1500 bytes for standard MTU.
- **FCS (4 bytes):** CRC-32 checksum over Destination MAC through Payload. Verified and stripped by NIC hardware (unless `rx-fcs` offload is disabled/captured).

### MAC Addressing (48-bit / EUI-48)
```
Bit 0 (LSB of Byte 0): I/G (Individual = 0 [Unicast], Group = 1 [Multicast/Broadcast])
Bit 1 (2nd LSB of Byte 0): U/L (Universally Administered = 0 [Burned-in OUI], Locally Administered = 1)

|--------- Byte 0 ---------|--- Byte 1 ---|--- Byte 2 ---|--- Bytes 3..5 ---|
| b7 b6 b5 b4 b3 b2 | U/L | I/G |    OUI (24 bits)       |   NIC Specific   |
```
- **Unicast:** `I/G = 0` (e.g., `52:54:00:1a:2b:3c` — `0x52` = `01010010`, LSB is `0`, bit 1 is `1` $\to$ locally administered unicast, typical for QEMU/KVM!).
- **Broadcast:** `ff:ff:ff:ff:ff:ff` (all 48 bits `1`; delivered to all ports in the broadcast domain).
- **Multicast:** `I/G = 1` (IPv4 multicast maps to `01:00:5e:xx:xx:xx`; IPv6 multicast maps to `33:33:xx:xx:xx:xx`).

---

## 4. Architecture

### Switched Ethernet & Spanning Tree Protocol (STP)
A Layer 2 switch maintains a **CAM (Content Addressable Memory) / MAC Address Table** mapping `(VLAN, MAC) -> Port`.

```mermaid
flowchart TD
    Root["Root Bridge (Lowest Bridge ID: Priority 4096 + MAC)"]
    SwA["Switch A (Priority 32768)"]
    SwB["Switch B (Priority 32768)"]
    Root -->|"DP (Forwarding)"| SwA
    Root -->|"DP (Forwarding)"| SwB
    SwA <-->|"Root-to-SwA: RP | SwB-to-SwA: Blocked (Alternate)"| SwB
```

1. **MAC Learning:** When a frame arrives on port $P$, the switch records `Source MAC -> P` with an aging timer (typically 300 s).
2. **Forwarding / Flooding:**
   - Known unicast Destination MAC $\to$ forward *only* out the mapped port.
   - Unknown unicast, broadcast (`ff:ff:ff:ff:ff:ff`), or multicast $\to$ **flood** out all ports in the VLAN except the ingress port.
3. **Why STP Exists:** Redundant physical links between switches create Layer 2 loops. Because Ethernet has **no TTL field**, broadcast/unknown-unicast frames circulate infinitely (broadcast storm), saturating links and causing **MAC flapping**.
4. **STP (802.1D) & RSTP (802.1w) Mechanics:**
   - **Root Bridge Election:** Switches exchange **BPDUs** (multicast `01:80:c2:00:00:00`). Lowest **Bridge ID** (`Priority [4 bits] + Ext Sys ID [12 bits] + MAC [48 bits]`) wins.
   - **Port Roles:**
     - **Root Port (RP):** Non-root switch's single best path (lowest cumulative path cost) toward the Root Bridge.
     - **Designated Port (DP):** Forwarding port on each network segment closest to the Root Bridge.
     - **Alternate / Blocked Port:** Discards user frames (still listens to BPDUs) to break the loop.
   - **Port States (802.1D $\to$ 802.1w):** Disabled $\to$ Blocking/Discarding $\to$ Listening (802.1D only) $\to$ Learning $\to$ Forwarding.

### ARP (IPv4) & NDP (IPv6)
- **ARP (RFC 826, EtherType `0x0806`):** Broadcasts `ARP Request` ("Who has `192.0.2.1`? Tell `192.0.2.10`") to `ff:ff:ff:ff:ff:ff`. Target replies with unicast `ARP Reply` ("`192.0.2.1` is at `aa:bb:cc:dd:ee:ff`").
- **NDP (RFC 4861, ICMPv6 Types 133–137):** Replaces ARP without broadcast:
  - **Neighbor Solicitation (NS, Type 135):** Sent to the target's **Solicited-Node Multicast** address (`ff02::1:ffXX:XXXX`, mapped to L2 `33:33:ff:XX:XX:XX`), minimizing interrupts to unrelated hosts.
  - **Neighbor Advertisement (NA, Type 136):** Unicast reply with target link-layer address.
  - **Duplicate Address Detection (DAD):** Host sends NS for its own tentative IPv6 address from `::` before assigning it.

---

## 5. Internal Mechanisms

### Linux Kernel Receive/Transmit Path (L1/L2)
1. **RX Path:** Optical/electrical signal $\to$ PHY $\to$ MAC strips preamble/SFD, checks FCS $\to$ DMA writes frame into **RX Ring Buffer** (`sk_buff`) $\to$ NIC raises hardware IRQ $\to$ **NAPI** polls ring in softirq (`NET_RX_SOFTIRQ`) $\to$ `netif_receive_skb()` inspects EtherType $\to$ dispatches to `ip_rcv()` (`0x0800`), `arp_rcv()` (`0x0806`), or `ipv6_rcv()` (`0x86DD`).
2. **ARP / Neighbor Cache (`struct neigh_table`):**
   - Maintained in kernel (`arp_tbl` for IPv4, `nd_tbl` for IPv6).
   - **States:** `INCOMPLETE` (queued waiting for reply) $\to$ `REACHABLE` $\to$ `STALE` $\to$ `DELAY` $\to$ `PROBE` $\to$ `FAILED`.
   - `PERMANENT` entries never expire (manually added via `ip neigh add ... nud permanent`).
3. **MTU, Fragmentation, and Path MTU Discovery (PMTUD):**
   - Interface MTU limits the largest L3 packet (`1500` bytes standard, `9000` bytes Jumbo Frames).
   - **PMTUD (RFC 1191 IPv4 / RFC 8201 IPv6):** Sender sets the **DF (Don't Fragment)** bit in IPv4 (IPv6 routers *never* fragment). If an intermediate router's egress MTU is smaller than the packet, it drops the packet and returns **ICMP Type 3 Code 4 (Fragmentation Needed)** (IPv4) or **ICMPv6 Type 2 (Packet Too Big)** (IPv6) containing the Next-Hop MTU. The sender lowers its cached Path MTU and retransmits.
   - **PMTUD Blackhole:** If a misconfigured firewall drops ICMP Type 3 Code 4 / ICMPv6 Type 2, small packets (SSH handshake, TCP SYN) succeed, while bulk data transfers stall indefinitely.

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

### Tool 1: `ip` (`ip link` and `ip neigh`)
1. **Binary identity:** `/usr/sbin/ip` (or `/sbin/ip`), provided by package `iproute2` (Debian/Ubuntu and RHEL-family).
2. **Purpose & problem solved:** Unified Netlink-based replacement for deprecated `net-tools` (`ifconfig`, `arp`, `mii-tool`), managing L2 interfaces, MTUs, MACs, and ARP/NDP neighbor caches.
3. **Syntax grammar:** `ip [OPTIONS] OBJECT { COMMAND | help }` (e.g., `ip -s -j link show dev eth0`, `ip neigh flush dev eth0`).
4. **Options & modifiers:**
   - `-s` / `-stats`: Show RX/TX packet, byte, error, and drop counters (repeat `-s -s` for detailed breakdown).
   - `-j` / `-p`: JSON output (`-j`) and pretty-printed JSON (`-p`).
   - `-4` / `-6`: Filter ARP (IPv4) or NDP (IPv6) in `ip neigh`.
   - `-br`: Brief tabular output (`ip -br link`).
5. **Input:** Command-line arguments; batch mode (`ip -b <file>` or `stdin`).
6. **Output:** Human-readable text or structured JSON to `stdout`; Netlink errors to `stderr`.
7. **Side effects:** Mutates kernel network stack state immediately in memory (ephemeral across reboots unless persisted by network manager).
8. **Permissions:** Read operations (`show`) work as unprivileged user; write operations (`set`, `add`, `del`, `flush`) require `CAP_NET_ADMIN` or `root`.
9. **Exit status:** `0` on success; `1` syntax/argument error; `2` kernel/Netlink error (e.g., `RTNETLINK answers: Operation not permitted`).
10. **Verification:** `ip -s link show dev <iface>`, `ip neigh show dev <iface>`, `/sys/class/net/<iface>/statistics/`.
11. **Error diagnosis:** `Cannot find device "eth0"` (check `ip -br link` for predictable names like `enp1s0`); `RTNETLINK answers: Invalid argument` (MTU exceeds driver max or invalid MAC).
12. **Discovery:** `ip link help`, `ip neigh help`, `man 8 ip-link`, `man 8 ip-neighbour`, `apropos iproute`.
13. **Distribution/version notes:** `iproute2` versions differ slightly in JSON field names; RHEL 8/9 and Ubuntu 22.04/24.04 both ship modern `iproute2` with `-j` and `-br` support.

### Tool 2: `ethtool`
1. **Binary identity:** `/usr/sbin/ethtool`, package `ethtool`.
2. **Purpose & problem solved:** Inspects and configures Layer 1 PHY parameters (link speed, duplex, auto-negotiation, SFP/optical DOM diagnostics) and NIC hardware offloads (TSO, GSO, GRO, LRO, checksums, ring sizes).
3. **Syntax grammar:** `ethtool [FLAGS] DEVNAME` (query) or `ethtool <-s|-K|-G|-m|-S> DEVNAME [ARGS]`.
4. **Options & modifiers:**
   - `-S`: Driver-specific hardware/ring statistics (CRC errors, `rx_missed_errors`).
   - `-k` / `-K`: Query / change offloads (`tx`, `rx`, `tso`, `gro`).
   - `-g` / `-G`: Query / change RX/TX ring buffer sizes.
   - `-m`: Dump SFP+/QSFP EEPROM & Digital Optical Monitoring (temperature, Tx/Rx optical power in dBm).
   - `-i`: Driver name, version, firmware, PCI bus-info.
   - `-s`: Force speed/duplex/autoneg (`autoneg off speed 1000 duplex full`).
5. **Input:** CLI arguments + device name; interacts with kernel via `ETHTOOL_GSET` ioctl / `ethtool` Netlink interface.
6. **Output:** Key-value diagnostic text to `stdout`; `stderr` for unsupported features (`Operation not supported` on virtual NICs like `virtio_net`).
7. **Side effects:** Ephemeral kernel/NIC register changes (reset on reboot). Forcing speed/duplex without matching the switch side causes **duplex mismatch**.
8. **Permissions:** Basic query works unprivileged; `-m`, `-s`, `-K`, `-G` require `CAP_NET_ADMIN` / `root`.
9. **Exit status:** `0` success; non-zero (`1`, `75`, `95`) on invalid args, permissions, or unsupported driver ops.
10. **Verification:** `ethtool <dev>` (`Link detected: yes`, `Speed: 10000Mb/s`, `Duplex: Full`), `ethtool -S <dev>`.
11. **Error diagnosis:** `Link detected: no` (check cable, SFP transceiver, switch port admin state); `Operation not supported` (expected on `veth` or `virtio` for PHY-specific flags).
12. **Discovery:** `ethtool --help`, `man 8 ethtool`.
13. **Distribution/version notes:** Kernel 5.6+ migrated `ethtool` from ioctl to Netlink (`ETHTOOL_MSG_*`); both Debian 12 and RHEL 9 ship Netlink-capable `ethtool`.

---

## 8. Configuration Language

Persistent L1/L2 settings (MTU, MAC address, speed/duplex) are configured via distribution network managers rather than raw `ip`/`ethtool` commands.

### Formal Comparison of Linux Interface Configuration Languages
| Feature | Debian `ifupdown` (`/etc/network/interfaces`) | Ubuntu `Netplan` (`/etc/netplan/*.yaml`) | RHEL `NetworkManager` (`/etc/NetworkManager/system-connections/*.nmconnection`) |
| :--- | :--- | :--- | :--- |
| **Parser & Reload** | `ifup`/`ifdown` shell/C binary (`ifreload` if `ifupdown2`) | `netplan generate` $\to$ renders to `systemd-networkd` or `NetworkManager` | `NetworkManager` daemon (`nmcli connection reload`) |
| **Syntax** | Line-oriented stanza (`iface eth0 inet static`) | YAML (2-space indentation, strict types, `#` comments) | INI keyfile (`[section]`, `key=value`, `#` comments) |
| **Data Types** | Strings, integers (`mtu 9000`), `hwaddress ether ...` | Booleans, integers (`mtu: 9000`), lists, mappings | INI strings, integers (`mtu=9000`), booleans |
| **Precedence** | Main file + `source /etc/network/interfaces.d/*` | Lexicographical merge across `/etc/netplan/*.yaml` | Highest `autoconnect-priority` wins per device |
| **Validation** | `ifup --no-act` | `netplan try` (auto-reverts in 120 s) / `netplan generate` | `nmcli connection verify` / `chmod 600` required |
| **Error Behavior** | Fails per interface; partial up possible | Fails entire YAML parse on syntax error (fail-closed) | Refuses world-readable keyfiles (`mode != 0600`) |

Example **Netplan YAML** setting Jumbo Frames (MTU 9000) and static MAC:
```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      mtu: 9000
      macaddress: "52:54:00:1a:2b:3c"
      dhcp4: true
```

---

## 9. Installation and Implementation

### Manual Deployment & Distro Comparison
1. **Debian / Ubuntu:**
   - Core tools: `apt install iproute2 ethtool arping ndisc6`
   - Persistent config: `/etc/netplan/01-netcfg.yaml` (Ubuntu) or `/etc/network/interfaces` (Debian). Permissions: `0600` recommended for Netplan (required if Wi-Fi/keys exist).
   - Apply: `sudo netplan try` (Ubuntu) or `sudo systemctl restart networking` (Debian).
2. **RHEL / Rocky / AlmaLinux:**
   - Core tools: `dnf install iproute ethtool iputils`
   - Persistent config: `nmcli connection modify "System enp1s0" 802-3-ethernet.mtu 9000` $\to$ writes `/etc/NetworkManager/system-connections/System enp1s0.nmconnection` (`root:root`, `0600`).
   - Apply: `sudo nmcli connection up "System enp1s0"`.

---

## 10. Verification

| Check | Command | Healthy Output | Failure Indicator |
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
- **TCP MSS Clamping:** When PMTUD is broken on the Internet, edge routers clamp the TCP **MSS (Maximum Segment Size)** option in `SYN` packets (e.g., `MSS = MTU - 40` for IPv4, `MTU - 60` for IPv6) via `nftables` (`tcp option maxseg size set rt mtu`).

---

## 14. Laboratory: L2 Switching, ARP/NDP, and PMTUD Blackhole Injection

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
