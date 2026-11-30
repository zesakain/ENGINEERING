# D2: IP Addressing, Subnetting, and Address Resolution (ARP / ICMP)

**Domain:** D — Network Engineering  
**Status:** Complete  
**Prerequisites:** D1 (Physical Layer, Data Link Layer, and Ethernet), binary arithmetic basics.

---

## 1. The Engineering Challenge: Logical Addressing, Hierarchical Subnetting, and Resolution

Layer 2 Ethernet delivery operates exclusively within a single broadcast domain using 48-bit MAC addresses. If every machine on the global internet shared a single flat Ethernet network, every broadcast packet would interrupt every CPU on Earth, and switches would require billions of MAC addresses in their hardware memory.

To scale across millions of heterogeneous networks, the **Network Layer (Layer 3)** introduces a universal, hierarchical addressing abstraction: the **Internet Protocol (IPv4 and IPv6)**.

An IP address is fundamentally topological:
- It divides into a **Network Prefix** (identifying the subnet or "street") and a **Host Identifier** (identifying the specific node or "house").
- Routers forward traffic based strictly on the network prefix, aggregating millions of devices into manageable routing tables.

In an enterprise infrastructure operating the private prefix `10.0.0.0/16`:
- Multiple functional subnets must be partitioned cleanly without overlapping:
  - Internal LAN: `10.0.1.0/24` (Gateway: `10.0.1.254`, Core Services: `10.0.1.10`)
  - DMZ: `10.0.2.0/24` (Gateway: `10.0.2.254`, Load Balancer: `10.0.2.10`)
  - VPN Pool: `10.0.10.0/24`
- When a host transmits a packet, the kernel must mathematically determine whether the destination is **on-link** (reachable directly via Layer 2 ARP broadcast) or **off-link** (requiring transmission to the default gateway's MAC address).
- If an administrator configures an incorrect subnet mask, a duplicate IP, or an unreachable gateway, the host becomes unreachable or begins misrouting local traffic.

Our operational mission in this lesson:
- Install and operate subnet calculation and network diagnostic utilities (`ipcalc`, `iproute2`, `traceroute`, `iputils-ping`).
- Calculate network boundaries, broadcast addresses, and usable host ranges using CIDR bitwise arithmetic.
- Configure persistent static IPv4 and IPv6 addressing in `/etc/network/interfaces`.
- Inspect and manipulate the kernel Address Resolution Protocol (**ARP**) cache using `ip neigh`.
- Trace Layer 3 packet paths and analyze Time to Live (**TTL**) mechanics.
- Break, diagnose, and fix real IP addressing and ARP resolution failures.

---

## 2. Step 1: Install Subnetting and Network Diagnostic Utilities

Log in to the Linux node as an administrator:

```bash
sudo apt-get update && sudo apt-get install -y ipcalc iproute2 traceroute iputils-ping arping
```

### Understand the command and packages

- `sudo`: Elevates execution privileges to root.
- `apt-get update`: Refreshes package repository metadata from Debian mirrors.
- `apt-get install -y`: Installs designated packages non-interactively (`-y`).
- `ipcalc`: Practical IP network calculator that computes broadcast addresses, network IDs, netmasks, and host ranges from CIDR prefix notations.
- `iproute2`: Modern Linux networking toolkit providing `ip addr`, `ip neigh`, and `ip route`.
- `traceroute`: Path diagnostic tool that identifies each Layer 3 hop between source and destination using incrementing TTL packets.
- `iputils-ping`: Standard ICMP echo utility for measuring round-trip latency and packet loss.
- `arping`: Sends Layer 2 ARP requests to probe IP addresses on the local Ethernet segment, essential for detecting IP collisions.

---

## 3. Step 2: Subnet Calculation and CIDR Mechanics (ipcalc)

Calculate the network parameters for our internal subnet (`10.0.1.10/24`):

```bash
ipcalc 10.0.1.10/24
```

### Understand the ipcalc output and bitwise arithmetic

Example output:

```
Address:   10.0.1.10            00001010.00000000.00000001. 00001010
Netmask:   255.255.255.0 = 24   11111111.11111111.11111111. 00000000
Wildcard:  0.0.0.255            00000000.00000000.00000000. 11111111
=>
Network:   10.0.1.0/24          00001010.00000000.00000001. 00000000
HostMin:   10.0.1.1             00001010.00000000.00000001. 00000001
HostMax:   10.0.1.254           00001010.00000000.00000001. 11111110
Broadcast: 10.0.1.255           00001010.00000000.00000001. 11111111
Hosts/Net: 254                  Class A, Private Internet
```

- **Bitwise AND Logic:** The kernel determines the Network ID by performing a bitwise `AND` between the 32-bit IP address and the 32-bit subnet mask:
  $$\text{Network ID} = \text{IP Address} \ \& \ \text{Subnet Mask}$$
- `Address: 10.0.1.10`: The assigned host address.
- `Netmask: 255.255.255.0 = 24`: The 24-bit contiguous mask of `1` bits. The first 24 bits represent the network prefix; the remaining 8 bits represent host identifiers ($2^8 = 256$ total addresses).
- `Network: 10.0.1.0`: The base address of the subnet. All host bits are set to `0`. Cannot be assigned to a host.
- `Broadcast: 10.0.1.255`: The Layer 3 broadcast address. All host bits are set to `1`. Packets sent to this address are delivered to all nodes on the local segment.
- `HostMin / HostMax`: The usable host address range (`10.0.1.1` to `10.0.1.254`, totaling 254 usable host addresses).

### Variable Length Subnet Masking (VLSM)

If an organization needs to partition a `/24` network into smaller isolated segments (e.g., separating servers from management):
- A `/25` mask provides 2 subnets of 126 usable hosts each (`10.0.1.0/25` and `10.0.1.128/25`).
- A `/26` mask provides 4 subnets of 62 usable hosts each (`10.0.1.0/26`, `10.0.1.64/26`, `10.0.1.128/26`, `10.0.1.192/26`).
- A `/30` mask provides 2 usable hosts, historically used for point-to-point router links.

---

## 4. Step 3: Configure Static Dual-Stack Addresses (/etc/network/interfaces)

Open `/etc/network/interfaces`:

```bash
sudo nano /etc/network/interfaces
```

Configure `eth0` with static IPv4 and IPv6 addresses:

```conf
# Loopback interface
auto lo
iface lo inet loopback

# Primary Ethernet interface (Dual-Stack IPv4/IPv6)
auto eth0
iface eth0 inet static
    address 10.0.1.10/24
    gateway 10.0.1.254
    dns-nameservers 10.0.1.10 1.1.1.1
    dns-search nusantara.id

iface eth0 inet6 static
    address 2001:db8:1::10/64
    gateway 2001:db8:1::1
```

### Understand what you just configured line by line

- `iface eth0 inet static`: Declares the IPv4 static configuration stanza.
- `address 10.0.1.10/24`: Assigns the host IPv4 address and CIDR prefix length.
- `gateway 10.0.1.254`: The default router for off-link traffic.
- `dns-nameservers`: Primary and secondary DNS resolvers populated into `/etc/resolv.conf`.
- `dns-search nusantara.id`: Default domain suffix for short hostname lookups.
- `iface eth0 inet6 static`: Declares the IPv6 static configuration stanza.
- `address 2001:db8:1::10/64`: Assigns a 128-bit IPv6 Global Unicast Address (GUA). The `/64` prefix is the standard subnet size across all IPv6 networks.
- `gateway 2001:db8:1::1`: The default IPv6 router.

Apply the configuration:

```bash
sudo ifdown eth0 && sudo ifup eth0
```

---

## 5. Step 4: Inspect Interface Addresses and the Kernel ARP Cache

Verify that both IPv4 and IPv6 addresses are assigned to the interface:

```bash
ip -4 addr show eth0
ip -6 addr show eth0
```

- Notice that `eth0` now has both its configured Global Unicast Address (`2001:db8:1::10/64`) and an automatically generated **Link-Local Address** (`fe80::.../64 scope link`). Link-local addresses are mandatory in IPv6 for router discovery and neighbor solicitations.

Inspect the kernel routing table:

```bash
ip route show
```

Output:
```
default via 10.0.1.254 dev eth0 onlink 
10.0.1.0/24 dev eth0 proto kernel scope link src 10.0.1.10
```

- `10.0.1.0/24 dev eth0 ... scope link`: Any packet destined for `10.0.1.0/24` is **on-link**. The kernel knows it can reach the destination directly on the local Ethernet segment without using a gateway.
- `default via 10.0.1.254 dev eth0`: Any packet destined for a remote subnet (such as `10.0.2.10` or `1.1.1.1`) is **off-link**. The kernel forwards the packet to the MAC address of the default gateway `10.0.1.254`.

### Inspect the Neighbor Table (ARP Cache)

Before the kernel can transmit an IPv4 frame to an on-link IP, it must resolve the destination IP to an Ethernet MAC address using the **Address Resolution Protocol (ARP)**.

Inspect the kernel neighbor cache:

```bash
ip neigh show
```

Output:
```
10.0.1.254 dev eth0 lladdr 52:54:00:ab:cd:ef REACHABLE
10.0.1.50 dev eth0 lladdr 52:54:00:12:34:56 STALE
```

- `10.0.1.254`: The resolved IP address.
- `dev eth0`: Network interface where the neighbor resides.
- `lladdr 52:54:00:ab:cd:ef`: Link-Layer address (Ethernet MAC address) resolved via ARP.
- `REACHABLE`: The neighbor has responded to an ARP probe within the reachability timer (typically 30 seconds).
- `STALE`: The entry is valid, but has not sent traffic recently. The kernel will re-verify reachability before sending subsequent packets.

---

## 6. Step 5: Diagnose End-to-End Delivery and TTL with ping and traceroute

Test ICMP connectivity to the default gateway:

```bash
ping -c 3 10.0.1.254
```

### Understand the ping output

Output:
```
64 bytes from 10.0.1.254: icmp_seq=1 ttl=64 time=0.452 ms
```

- `icmp_seq=1`: Sequence number of the ICMP Echo Request.
- `ttl=64`: Time to Live in the returned ICMP Echo Reply header.
- `time=0.452 ms`: Round-trip time (RTT) measured from local transmission to reply arrival.

### Trace Network Paths and Analyze TTL Decrementing

Trace the routed path to an external IP:

```bash
traceroute -n 200.200.200.1
```

### Understand how traceroute works

1. `traceroute` transmits a packet with `TTL=1`.
2. The first router (`10.0.1.254`) receives the packet and decrements the TTL:
   $$\text{TTL} = 1 - 1 = 0$$
3. Because the TTL reached 0, the router drops the packet and sends an **ICMP Type 11 Code 0 (Time Exceeded)** packet back to the sender.
4. `traceroute` records the router's IP address and calculates latency.
5. `traceroute` then transmits a packet with `TTL=2`, reaching the next hop before expiring. This process repeats hop-by-hop until reaching the final destination, mapping the complete Layer 3 path.

---

## 7. Step 6: Break It, Diagnose It, Fix It

### Failure Scenario 1: Subnet Mask Misconfiguration Causing Off-Link Communication Failure

**The Injected Fault:**  
An administrator mistakenly configures `10.0.1.10` with a `/16` mask (`255.255.0.0`) instead of `/24` (`255.255.255.0`):

```bash
sudo ip addr add 10.0.1.10/16 dev eth0
```

**The Observable Symptom:**  
The host communicates normally with nodes in `10.0.1.0/24`, but completely fails to reach servers in the DMZ (`10.0.2.10`), even though the gateway `10.0.1.254` is reachable.

**Diagnostic Procedure:**  
1. Inspect the routing table:
   ```bash
   ip route show
   ```
   Output displays:
   ```
   10.0.0.0/16 dev eth0 proto kernel scope link src 10.0.1.10
   ```
2. When the host sends a packet to `10.0.2.10`, the kernel checks its routing table. Because `10.0.2.10` falls inside `10.0.0.0/16`, the kernel assumes `10.0.2.10` is **on-link** on the local switch segment!
3. The host broadcasts ARP requests (`Who has 10.0.2.10? Tell 10.0.1.10`). Because `10.0.2.10` is on a separate DMZ subnet behind the router, no device ever answers the ARP request. The packet is never sent to the gateway.

**The Fix:**  
Correct the subnet mask to `/24`:
```bash
sudo ip addr del 10.0.1.10/16 dev eth0
sudo ip addr add 10.0.1.10/24 dev eth0
```
With the `/24` mask, `10.0.2.10` is correctly identified as off-link and forwarded to `10.0.1.254`.

---

### Failure Scenario 2: Duplicate IP Address Conflict on the Segment

**The Injected Fault:**  
A newly booted test machine is manually assigned `10.0.1.10`, the same IP address already used by our server.

**The Observable Symptom:**  
Connections to `10.0.1.10` become erratic. SSH sessions disconnect randomly, and packet loss fluctuates between 0% and 100%.

**Diagnostic Procedure:**  
Run `arping` from a third machine on the segment:
```bash
sudo arping -I eth0 -c 3 10.0.1.10
```
Output:
```
Unicast reply from 10.0.1.10 [52:54:00:12:34:56]  0.421ms
Unicast reply from 10.0.1.10 [52:54:00:99:88:77]  0.512ms
```
**Two distinct MAC addresses** responded to ARP requests for the same IP address! The local switch's CAM table continuously flips back and forth between ports, causing packet delivery to flap.

**The Fix:**  
Locate the offending machine using its MAC address (`52:54:00:99:88:77`) and reconfigure it with an unassigned IP address. Flush the local ARP cache:
```bash
sudo ip neigh flush dev eth0
```

---

## 8. Step 7: Practical Engineering Challenge

To prove mastery of IP addressing, subnetting, and neighbor resolution:

1. **Design and Implement a 3-Subnet VLSM Scheme from `10.0.100.0/24`:**
   - Subnet A (Engineering): Needs 60 usable hosts. Calculate prefix length: `/26` (`10.0.100.0/26`).
   - Subnet B (Servers): Needs 30 usable hosts. Calculate prefix length: `/27` (`10.0.100.64/27`).
   - Subnet C (Point-to-Point Link): Needs 2 usable hosts. Calculate prefix length: `/30` (`10.0.100.96/30`).
2. **Verification Criteria:**
   - Use `ipcalc` to verify Network ID, Broadcast ID, and usable host ranges for all 3 subnets.
   - Confirm that none of the three address blocks overlap.
   - Configure Subnet A on a virtual interface (`dummy0`) and verify with `ip addr show dev dummy0`.
