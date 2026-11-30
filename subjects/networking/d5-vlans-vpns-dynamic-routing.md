# D5: VLANs, Bridges, Overlay VPNs, and Dynamic Routing (OSPF)

**Domain:** D — Network Engineering  
**Status:** Complete  
**Prerequisites:** D1 (Ethernet), D2 (IP Subnetting), D3 (Transport Sockets), D4 (Routing Subsystem).

---

## 1. The Engineering Challenge: Enterprise Overlay Networks, VLAN Segmentation, and Dynamic Convergence

Enterprise, datacenter, and multi-tenant networks cannot scale using flat broadcast domains, single physical cables, or manually maintained static routing tables.

In a modern production infrastructure:
1. **Physical Cable Consolidation:** A physical server or hypervisor with two 10 GbE uplinks must carry traffic for dozens of isolated subnets (e.g., Management, Internal LAN, and DMZ). Dedicating separate physical switch ports and cables for each subnet is financially and operationally impossible. We solve this using **IEEE 802.1Q Virtual LAN (VLAN)** trunking.
2. **Encrypted Cross-Site Overlays:** Remote branch offices and cloud VPCs must connect securely across the untrusted public internet. We encapsulate and encrypt private Layer 3 traffic inside authenticated UDP tunnels using **WireGuard**.
3. **Automated Fault Convergence:** In a redundant network topology with multiple routers and uplinks, manually managing static routes fails during outages. If an uplink fiber is cut, administrators cannot manually edit routing tables on 50 servers. We deploy the **Open Shortest Path First (OSPFv2)** link-state dynamic routing protocol to automatically detect failures and reconverge traffic in milliseconds.

Our operational mission in this lesson:
- Install and configure Layer 2 VLAN tagging (`vlan`), Linux software bridging (`bridge-utils`), kernel VPN tunnels (`wireguard`), and dynamic routing daemons (**FRRouting**).
- Configure persistent 802.1Q VLAN trunk sub-interfaces (`eth0.10`, `eth0.20`) and an STP-protected Linux software bridge (`br-dmz`) in `/etc/network/interfaces`.
- Build an encrypted, high-performance WireGuard VPN tunnel (`wg0`) using modern Cryptokey Routing in `/etc/wireguard/wg0.conf`.
- Configure OSPFv2 dynamic routing with **FRR** (`ospfd`) in `/etc/frr/frr.conf` to automatically advertise internal prefixes across the VPN overlay.
- Break, diagnose, and fix real-world VLAN, MTU, VPN handshake, and OSPF adjacency failures.

---

## 2. Step 1: Install VLAN, Bridge, WireGuard, and FRRouting Utilities

Log in to the router/gateway node as an administrator:

```bash
sudo apt-get update && sudo apt-get install -y vlan bridge-utils wireguard frr tcpdump
```

### Understand the command and packages

- `sudo`: Elevates execution privileges to root.
- `apt-get update`: Refreshes package repository metadata from Debian mirrors.
- `apt-get install -y`: Installs designated packages non-interactively (`-y`).
- `vlan`: Utility package providing the `8021q` kernel module for IEEE 802.1Q VLAN frame tagging.
- `bridge-utils`: Administration tools (`brctl`) and kernel support for Linux software Ethernet bridges.
- `wireguard`: The high-performance, in-kernel cryptographic VPN suite developed by Jason Donenfeld. Operates over UDP with ChaCha20-Poly1305 and Curve25519.
- `frr`: The FRRouting suite (fork of Quagga), providing production-grade BGP, OSPF, and IS-IS dynamic routing daemons.
- `tcpdump`: Packet analysis tool capable of decoding 802.1Q VLAN tags, WireGuard handshakes, and OSPF Link-State Advertisements (LSAs).

Ensure the `8021q` kernel module is loaded:

```bash
sudo modprobe 8021q
sudo sh -c 'echo "8021q" >> /etc/modules'
```

---

## 3. Step 2: Configure 802.1Q VLANs and Software Bridge (/etc/network/interfaces)

We will configure physical interface `eth0` as an **802.1Q Trunk**:
- `eth0.10`: VLAN 10 (Internal LAN, `10.0.1.10/24`).
- `eth0.20`: VLAN 20 (DMZ network), attached to a local software bridge (`br-dmz`).

Open `/etc/network/interfaces`:

```bash
sudo nano /etc/network/interfaces
```

Put this configuration into the file:

```conf
# Loopback interface
auto lo
iface lo inet loopback

# Physical parent interface (Trunk carrier - No IP address)
auto eth0
iface eth0 inet manual

# 802.1Q VLAN 10 (Internal LAN)
auto eth0.10
iface eth0.10 inet static
    address 10.0.1.10/24
    vlan-raw-device eth0

# 802.1Q VLAN 20 (DMZ Trunk Sub-Interface)
auto eth0.20
iface eth0.20 inet manual
    vlan-raw-device eth0

# Linux Software Bridge for DMZ
auto br-dmz
iface br-dmz inet static
    address 10.0.2.1/24
    bridge_ports eth0.20
    bridge_stp on
    bridge_fd 2
```

### Understand what you just configured line by line

- `iface eth0 inet manual`: The raw physical NIC acts as a Layer 2 trunk. It does **not** hold an IP address itself; it merely carries tagged Ethernet frames for sub-interfaces.
- `auto eth0.10`: The sub-interface for VLAN 10. The Linux kernel naming convention `interface.VLAN_ID` automatically attaches tag `10` to outbound frames.
- `vlan-raw-device eth0`: Explicitly binds the sub-interface to physical interface `eth0`.
- `address 10.0.1.10/24`: Assigns the Layer 3 IP address to the VLAN 10 broadcast domain.
- `bridge_ports eth0.20`: Binds the VLAN 20 sub-interface as a physical port of the software bridge `br-dmz`. Local virtual machines or container veth interfaces plugged into `br-dmz` can communicate directly with external hosts on VLAN 20.
- `bridge_stp on`: **Spanning Tree Protocol (STP).** Enables loop detection. If an administrator accidentally creates a physical cabling loop between switch ports, STP detects BPDUs and disables the redundant port, preventing fatal Layer 2 broadcast storms.
- `bridge_fd 2`: Forward Delay time in seconds, speeding up STP bridge port transition from Listening to Forwarding.

Apply the network configuration:

```bash
sudo ifup eth0 && sudo ifup eth0.10 && sudo ifup eth0.20 && sudo ifup br-dmz
```

---

## 4. Step 3: Configure Encrypted Overlay Tunnels with WireGuard (/etc/wireguard/wg0.conf)

We will now build an encrypted Layer 3 overlay tunnel (`wg0`) connecting our server (`10.0.10.1/24`) to a remote branch router (`10.0.10.2/24`).

### Generate Cryptographic Keys

Generate private and public keys with strict permissions:

```bash
sudo mkdir -p /etc/wireguard
sudo sh -c 'umask 077 && wg genkey | tee /etc/wireguard/server.key | wg pubkey > /etc/wireguard/server.pub'
```

Display the keys:

```bash
sudo cat /etc/wireguard/server.key
sudo cat /etc/wireguard/server.pub
```

### Author the WireGuard Configuration (/etc/wireguard/wg0.conf)

Create `/etc/wireguard/wg0.conf`:

```bash
sudo nano /etc/wireguard/wg0.conf
```

Put this configuration into the file (replacing `<ServerPrivateKey>` with your actual key):

```ini
[Interface]
Address = 10.0.10.1/24
ListenPort = 51820
PrivateKey = <ServerPrivateKey>

# Remote Branch Router Peer
[Peer]
PublicKey = zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz=
AllowedIPs = 10.0.10.2/32, 192.168.10.0/24
Endpoint = 200.200.200.50:51820
PersistentKeepalive = 25
```

### Understand the WireGuard directives line by line

- `[Interface]`: Defines the local tunnel endpoint parameters.
- `Address = 10.0.10.1/24`: Assigns the private overlay IP address to the `wg0` network interface.
- `ListenPort = 51820`: The UDP port where WireGuard accepts incoming encrypted handshake packets.
- `PrivateKey`: The local node's Curve25519 private key.
- `[Peer]`: Declares a remote communication partner.
- `PublicKey`: The remote peer's Curve25519 public key.
- `AllowedIPs`: **The foundational Cryptokey Routing concept.**
  - For outbound traffic: acts as a routing table. Any packet destined for `10.0.10.2` or the remote branch subnet `192.168.10.0/24` is encrypted and transmitted to this peer.
  - For inbound traffic: acts as an access control list (ACL). Only decrypted packets whose inner source IP matches `AllowedIPs` are accepted by the kernel; all spoofed source IPs are dropped.
- `Endpoint = 200.200.200.50:51820`: The public internet IP and UDP port of the remote peer.
- `PersistentKeepalive = 25`: Transmits an authenticated empty packet every 25 seconds to keep stateful NAT firewalls and conntrack tables open.

Start and verify the tunnel:

```bash
sudo wg-quick up wg0
sudo wg show
```

The output displays interface status, listen port, and peer handshake counters.

---

## 5. Step 4: Configure Dynamic Routing with OSPFv2 (FRRouting)

We will now configure OSPFv2 to automatically exchange routing information across the WireGuard tunnel and local networks.

### Enable the OSPF Daemon in FRR

Edit `/etc/frr/daemons`:

```bash
sudo sed -i 's/ospfd=no/ospfd=yes/' /etc/frr/daemons
```

### Author the OSPF Configuration (/etc/frr/frr.conf)

Create `/etc/frr/frr.conf`:

```bash
sudo nano /etc/frr/frr.conf
```

Put this configuration into the file:

```conf
frr version 8.4
frr defaults traditional
hostname edge-router01
log syslog informational

router ospf
 ospf router-id 10.0.1.10
 network 10.0.1.0/24 area 0.0.0.0
 network 10.0.10.0/24 area 0.0.0.0
 passive-interface eth0.10
```

### Understand the OSPF configuration line by line

- `router ospf`: Enters OSPF configuration mode.
- `ospf router-id 10.0.1.10`: Unique 32-bit identifier for this router across the OSPF domain (typically the highest local loopback or interface IP).
- `network 10.0.10.0/24 area 0.0.0.0`: Activates OSPF over the WireGuard tunnel (`10.0.10.0/24`) and assigns it to Area 0 (the Backbone Area). OSPF Hello packets (multicast `224.0.0.5`) will be exchanged with remote routers to establish dynamic adjacencies.
- `network 10.0.1.0/24 area 0.0.0.0`: Advertises our internal LAN subnet to remote routers.
- `passive-interface eth0.10`: **Security and stability best practice.** Advertises the `10.0.1.0/24` subnet to other OSPF routers, but **stops** sending OSPF Hello packets out `eth0.10`. This prevents rogue machines on the local LAN from establishing fake OSPF adjacencies or injecting malicious routes.

Restart and enable FRRouting:

```bash
sudo systemctl restart frr
sudo systemctl enable frr
```

### Verify Dynamic OSPF Routing State with vtysh

FRRouting provides `vtysh`, an integrated Cisco-like shell for querying routing daemons:

```bash
sudo vtysh -c "show ip ospf neighbor"
sudo vtysh -c "show ip route ospf"
```

- `show ip ospf neighbor`: Displays neighboring routers. The neighbor state must reach **`Full`**, indicating that both routers have compiled identical Link-State Databases (LSDB).
- `show ip route ospf`: Displays dynamic routes learned from peers and injected into the Linux kernel routing table.

---

## 6. Step 5: Break It, Diagnose It, Fix It

### Failure Scenario 1: OSPF Neighbor Adjacency Stuck in ExStart / Exchange

**The Injected Fault:**  
An administrator changes the MTU on the local tunnel interface (`ip link set wg0 mtu 1420`), while the remote peer remains at MTU 1500.

**The Observable Symptom:**  
The OSPF neighbor never reaches `Full` state. Running `vtysh -c "show ip ospf neighbor"` shows:
```
Neighbor ID     Pri State           Dead Time Address         Interface
10.0.10.2         1 ExStart/DROther   00:00:34 10.0.10.2       wg0:10.0.10.1
```
The adjacency constantly flaps between `ExStart` and `Down`.

**Diagnostic Procedure:**  
1. In OSPF, routers exchange small Hello packets to reach `2-Way`.
2. Once in `ExStart`, routers negotiate master/slave roles and begin exchanging Database Description (DBD) packets.
3. If MTUs mismatch, the router with the smaller MTU rejects or drops the larger router's DBD packet. RFC 2328 mandates that OSPF must not form an adjacency if interface MTUs do not match!

**The Fix:**  
Synchronize MTUs on both ends of the link:
```bash
sudo ip link set wg0 mtu 1420
```
Or configure OSPF to ignore MTU mismatches on that specific link if necessary:
```conf
interface wg0
 ip ospf mtu-ignore
```

---

### Failure Scenario 2: WireGuard Tunnel Fails with No Handshake

**The Injected Fault:**  
A firewall drops incoming UDP traffic on port 51820, or an administrator misconfigures the remote peer's public key.

**The Observable Symptom:**  
Pinging the tunnel IP `10.0.10.2` results in 100% packet loss.

**Diagnostic Procedure:**  
Run `wg show`:
```bash
sudo wg show
```
Notice the output:
```
peer: zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz=
  endpoint: 200.200.200.50:51820
  transfer: 0 B received, 440 B sent
```
Packets are sent, but **0 bytes received**, and there is no line displaying `latest handshake: X seconds ago`. WireGuard is completely silent when keys mismatch or UDP packets are blocked.

**The Fix:**  
1. Verify firewall permits incoming UDP 51820:
   ```bash
   sudo nft add rule inet filter input udp dport 51820 accept
   ```
2. Double-check that the public key configured in `/etc/wireguard/wg0.conf` matches the output of `wg pubkey` from the remote server's private key.

---

## 7. Step 6: Practical Engineering Challenge

To prove mastery of VLANs, VPN tunnels, and dynamic routing:

1. **Deploy a Second VLAN Sub-Interface (`eth0.30`):**
   - Subnet: `10.0.30.0/24`, Gateway IP: `10.0.30.1/24`.
   - Configure in `/etc/network/interfaces`.
2. **Inject VLAN 30 into OSPF Dynamically:**
   - In `/etc/frr/frr.conf`, add `network 10.0.30.0/24 area 0.0.0.0`.
   - Set `passive-interface eth0.30`.
   - Reload FRR: `sudo systemctl reload frr`.
3. **Verification Criteria:**
   - `ip addr show dev eth0.30` confirms `10.0.30.1/24` is active.
   - Run `vtysh -c "show ip ospf route"` and verify `10.0.30.0/24` is listed as an active intra-area network route.
