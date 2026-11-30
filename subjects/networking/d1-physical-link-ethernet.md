# D1: Physical Layer, Data Link Layer, and Ethernet

**Domain:** D — Network Engineering  
**Status:** Complete  
**Prerequisites:** Linux CLI navigation, binary/hexadecimal representation, OSI/TCP-IP model fundamentals.

---

## 1. The Engineering Challenge: Physical Link Negotiation, Framing, and Layer 2 Diagnostics

Every network packet—from a kernel `sendmsg()` syscall to an HTTP/3 exchange—must ultimately traverse a physical medium as electrical voltages, optical light pulses, or radio waves.

Yet physical media are inherently imperfect:
- Copper cables suffer from attenuation, electromagnetic interference (EMI), and crosstalk between twisted pairs.
- Optical fiber transceivers suffer from modal dispersion and dirty connectors.
- Senders and receivers possess separate physical crystal oscillators whose clocks drift continuously.

The **Physical Layer (Layer 1)** and **Data Link Layer (Layer 2)** solve the engineering challenge of transforming raw, noisy physical signals into **reliable, framed, error-checked, addressable hop-by-hop delivery** between directly connected nodes:
- **Layer 1 (Physical):** Defines the connector pinout (e.g., RJ45, SFP+), signaling voltage levels, line coding (such as Manchester, 4D-PAM5, or PAM4), and clock recovery.
- **Layer 2 (Data Link):** Delimits byte streams into discrete **Ethernet II frames**, binds logical IP addresses to 48-bit **Media Access Control (MAC)** hardware addresses, detects corrupt bits using a 32-bit Cyclic Redundancy Check (**CRC-32** Frame Check Sequence), and governs the Maximum Transmission Unit (**MTU**).

When a network interface experiences duplex mismatches, MTU divergence, or ring buffer exhaustion, packets are silently discarded at Layer 2 before the Linux kernel IP stack ever receives them. Standard application diagnostics (`ping`, `curl`) fail without explaining why.

Our operational mission in this lesson:
- Install and configure Layer 2 diagnostic and link-control utilities (`ethtool`, `iproute2`, `tcpdump`).
- Configure persistent network interface settings in `/etc/network/interfaces`.
- Inspect and tune link speed, duplex mode, auto-negotiation, ring buffer sizes, and hardware offload engines using `ethtool`.
- Capture and decode raw Ethernet II frames on the wire using `tcpdump -e -xx`.
- Inspect kernel hardware error counters (`rx_crc_errors`, `rx_missed_errors`).
- Break, diagnose, and fix real Layer 1 and Layer 2 physical link failures.

---

## 2. Step 1: Install Link-Layer and Hardware Diagnostic Tools

Log in to the Linux node as an administrator:

```bash
sudo apt-get update && sudo apt-get install -y ethtool iproute2 tcpdump pciutils
```

### Understand the command and packages

- `sudo`: Elevates execution privileges to root, required to query and modify physical NIC transceivers and kernel ring buffers.
- `apt-get update`: Refreshes package repository metadata from Debian mirrors.
- `apt-get install -y`: Installs designated packages non-interactively (`-y`).
- `ethtool`: The definitive Linux utility for querying and controlling network device drivers, hardware parameters, link speed, duplex mode, and offload engines.
- `iproute2`: Modern Linux networking toolkit providing `ip link`, `ip addr`, and `ip route`.
- `tcpdump`: Packet capture utility capable of decoding Layer 2 Ethernet headers, EtherTypes, and raw hex byte streams.
- `pciutils`: Hardware diagnostic tools (including `lspci`) to inspect physical NIC chipsets and PCIe bus speeds.

Identify your physical and virtual network interfaces:

```bash
ip link show
```

The output displays interface names (such as `eth0`, `enp3s0`), hardware MAC addresses, MTU, and current administrative link state (`UP` or `DOWN`).

---

## 3. Step 2: Inspect Physical Link State and Capabilities (ethtool)

Query the physical link properties of interface `eth0`:

```bash
sudo ethtool eth0
```

### Understand the ethtool output line by line

Example output:

```
Settings for eth0:
	Supported ports: [ TP ]
	Supported link modes:   10baseT/Half 10baseT/Full
	                        100baseT/Half 100baseT/Full
	                        1000baseT/Full
	Speed: 1000Mb/s
	Duplex: Full
	Port: Twisted Pair
	PHYAD: 0
	Transceiver: internal
	Auto-negotiation: on
	Link detected: yes
```

- `Supported link modes`: Lists the physical signaling speeds and duplex combinations supported by the NIC hardware. `1000baseT/Full` represents IEEE 802.3ab Gigabit Ethernet over 4-pair Category 5e/6 copper.
- `Speed: 1000Mb/s`: The currently negotiated link rate.
- `Duplex: Full`: The interface transmits and receives simultaneously on separate wire pairs without collisions. In **Half Duplex**, a shared medium requires collision detection (CSMA/CD), cutting throughput and introducing collisions.
- `Auto-negotiation: on`: The interface automatically negotiates optimal speed and duplex with the link partner (e.g., the switch port) using IEEE 802.3u Fast Link Pulses.
- `Link detected: yes`: Confirms that electrical carrier voltage or optical light is actively detected from the link partner. If `Link detected: no`, the physical cable is unplugged, cut, or the remote switch port is disabled.

### Inspect Driver Ring Buffers

Inspect the DMA descriptor ring buffers allocated between the NIC and the Linux kernel:

```bash
sudo ethtool -g eth0
```

- `-g` / `--show-ring`: Displays the maximum and current sizes of the RX (receive) and TX (transmit) ring buffers.
- If current RX ring descriptors are low (e.g., 256) and the server experiences packet bursts, the ring buffer overflows and the NIC drops packets before the kernel can service them.
- Tune ring buffer to maximum capacity:
  ```bash
  sudo ethtool -G eth0 rx 4096 tx 4096
  ```

### Inspect Hardware Offloads

Modern NICs process checksums and packet segmentation in dedicated silicon:

```bash
sudo ethtool -k eth0 | grep -E 'checksum|segmentation'
```

- `rx-checksumming`: Hardware validates TCP/UDP checksums before passing frames to the kernel.
- `tx-checksumming`: Hardware calculates and inserts checksums during transmission.
- `tcp-segmentation-offload (TSO)`: The kernel passes large 64 KB buffers to the NIC, and the NIC hardware divides the buffer into standard 1500-byte MTU segments, drastically reducing CPU overhead.

---

## 4. Step 3: Configure Persistent Interface Settings (/etc/network/interfaces)

Configure the network interface with static addressing, MTU, and link parameters.

Open `/etc/network/interfaces`:

```bash
sudo nano /etc/network/interfaces
```

Put this configuration into the file:

```conf
# Loopback interface
auto lo
iface lo inet loopback

# Primary Ethernet interface
auto eth0
iface eth0 inet static
    address 10.0.1.10/24
    gateway 10.0.1.254
    mtu 1500
    # Enforce auto-negotiation on link up
    post-up /sbin/ethtool -s eth0 autoneg on || true
```

### Understand what you just configured line by line

- `auto eth0`: Instructs `/etc/init.d/networking` and `ifupdown` to bring up `eth0` automatically during system boot.
- `iface eth0 inet static`: Configures `eth0` with static IPv4 addressing.
- `address 10.0.1.10/24`: Assigns IP address `10.0.1.10` with a 24-bit subnet mask (`255.255.255.0`).
- `gateway 10.0.1.254`: Installs the default gateway route (`0.0.0.0/0 via 10.0.1.254`) upon interface activation.
- `mtu 1500`: **Maximum Transmission Unit.** Sets the maximum payload size (in bytes) that can be encapsulated inside an Ethernet II frame. Standard Ethernet enforces 1500 bytes. In datacenter storage environments (SAN/NFS), this may be increased to 9000 bytes (Jumbo Frames).
- `post-up ...`: Hook executing immediately after the interface transitions to administrative `UP` state. Ensures auto-negotiation remains active.

Apply the configuration:

```bash
sudo ifdown eth0 && sudo ifup eth0
```

---

## 5. Step 4: Capture and Decode Ethernet II Frames with tcpdump

Now inspect actual Layer 2 Ethernet frames on the physical wire.

Capture 3 frames in link-level detail:

```bash
sudo tcpdump -ni eth0 -e -xx -c 3
```

### Understand the diagnostic command and flags

- `tcpdump`: Packet sniffer utility.
- `-n`: Numeric mode; prevents DNS lookups for IP addresses.
- `-i eth0`: Captures traffic on interface `eth0`.
- `-e`: **Print the link-level header.** Includes Layer 2 MAC addresses, EtherType, and frame lengths.
- `-xx`: Prints the raw hexadecimal byte stream of each frame, including the 14-byte Ethernet II header.
- `-c 3`: Stops capture after 3 packets.

Example decoded output:

```
09:00:00.123456 52:54:00:12:34:56 > 52:54:00:ab:cd:ef, ethertype IPv4 (0x0800), length 98: 10.0.1.10 > 10.0.1.254: ICMP echo request, id 1, seq 1, length 64
```

### Deconstruct the Ethernet II Frame Header (14 Bytes)

Examine the first 14 hex bytes printed by `-xx`:

```
0x0000:  5254 00ab cdef 5254 0012 3456 0800 ...
```

1. **Destination MAC (6 Bytes):** `52:54:00:ab:cd:ef`. The physical hardware address of the receiving device (the gateway `10.0.1.254`).
2. **Source MAC (6 Bytes):** `52:54:00:12:34:56`. The physical hardware address of our local NIC (`eth0`).
3. **EtherType (2 Bytes):** `0x0800`. Identifies the encapsulated Layer 3 protocol:
   - `0x0800`: IPv4 (Internet Protocol version 4)
   - `0x86DD`: IPv6 (Internet Protocol version 6)
   - `0x0806`: ARP (Address Resolution Protocol)
   - `0x8100`: IEEE 802.1Q (VLAN Tagged Frame)
4. **Frame Check Sequence (FCS / CRC-32):** Appended at the end of the frame (4 bytes). Calculated by the sender and validated by the receiving NIC hardware to instantly drop corrupted bits.

---

## 6. Step 5: Inspect Kernel and Hardware Layer 2 Error Counters

When physical layer problems occur (faulty cables, duplex mismatches, electrical noise), the receiving NIC records errors in hardware registers.

Inspect kernel interface statistics:

```bash
ip -s link show eth0
```

Output:
```
2: eth0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 qdisc fq_codel state UP mode DEFAULT group default qlen 1000
    link/ether 52:54:00:12:34:56 brd ff:ff:ff:ff:ff:ff
    RX:  bytes packets errors dropped missed mcast
       1048576   12450      0       0      0     0
    TX:  bytes packets errors dropped carrier collsns
        524288    6210      0       0       0       0
```

- `RX errors`: Total receive errors.
- `dropped`: Packets dropped due to buffer or resource exhaustion.
- `collsns`: Collisions detected. In a healthy full-duplex switched network, collisions must **always be 0**. Any non-zero collision count indicates a duplex mismatch or failing hardware!

Inspect low-level NIC ASIC hardware counters:

```bash
sudo ethtool -S eth0
```

Look specifically for:
- `rx_crc_errors`: Frames received with a mismatched CRC-32 Frame Check Sequence. A rising counter proves physical cable damage, bad patch panels, or severe electromagnetic interference.
- `rx_missed_errors` / `rx_fifo_errors`: Packets lost because the NIC's internal FIFO buffer overflowed before DMA transferred the data to host RAM.

---

## 7. Step 6: Break It, Diagnose It, Fix It

### Failure Scenario 1: Severe Packet Loss Due to Duplex Mismatch

**The Injected Fault:**  
An administrator forces one side of a link to Full Duplex while the remote switch port is set to Auto-negotiation. Under IEEE 802.3 standards, when auto-negotiation fails to receive partner pulses, it defaults to **Half Duplex**:

```bash
sudo ethtool -s eth0 speed 100 duplex half autoneg off
```

**The Observable Symptom:**  
The link appears up, but file transfers crawl at kilobytes per second. As soon as traffic increases, packet loss skyrockets to 30%–50%.

**Diagnostic Procedure:**  
1. Query link settings:
   ```bash
   sudo ethtool eth0 | grep -E 'Speed|Duplex'
   ```
   Output displays `Duplex: Half` while the switch port is Full Duplex.
2. Check interface collision counters:
   ```bash
   ip -s link show eth0
   ```
   The `collsns` counter increases rapidly under load. Late collisions occur because one side transmits while assuming the medium is dedicated, colliding with frames from the half-duplex partner.

**The Fix:**  
Restore auto-negotiation so both link partners synchronize cleanly to Full Duplex:

```bash
sudo ethtool -s eth0 autoneg on
```

---

## 8. Step 7: Practical Engineering Challenge

To prove mastery of physical layer and data link operations:

1. **Write an Automated Link Health Auditor (`audit-layer2.sh`):**
   - The script inspects interface `eth0`.
   - Verify that `Link detected:` reports `yes`.
   - Verify that `Duplex:` reports `Full`.
   - Inspect `ip -s link show eth0` and verify that `RX errors`, `dropped`, and `collsns` are 0.
   - If link is healthy and error-free, print `[OK] Layer 2 link healthy: Speed/Duplex confirmed` and exit with code 0.
   - If link is down, duplex is half, or CRC errors are detected, print `[FAIL] Physical link defect detected` to stderr and exit with code 1.
2. **Verification Criteria:**
   - Execute the script on a healthy link and verify clean exit code 0.
   - Test detection by temporarily setting half duplex and verify the script catches the defect and exits with code 1.
