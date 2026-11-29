# D5: VLANs, Bridges, Link Aggregation, Tunnels, VPNs, and Dynamic Routing (OSPF/BGP)

**Domain:** D — Network Engineering  
**Module:** D5  
**Status:** Complete  
**Prerequisites:** D1–D4 (Ethernet, IP/Subnetting, Transport/Analysis, Routing/Namespaces)  

---

## 1. Introduction and Problem Definition

Enterprise, datacenter, and cloud networks cannot scale using flat Layer 2 broadcast domains, single physical links, or manually maintained static routes. Production infrastructure requires **logical L2 segmentation**, **link-level redundancy**, **encrypted or encapsulated overlays across untrusted underlays**, and **automated dynamic routing** across failures.

### Problems Solved
1. **Logical L2 Segmentation (IEEE 802.1Q VLANs & Linux Bridges):** Isolates broadcast domains across shared switch fabrics without dedicating separate physical switches per subnet.
2. **Link Redundancy & Bandwidth Scaling (LACP 802.3ad):** Bonds multiple physical NICs into a single logical interface with automatic link-failure detection and flow-based load distribution.
3. **Overlay Networking Across L3 Boundaries (GRE & VXLAN):** Stretches L2/L3 tenant networks across routed L3 underlays (essential for multi-tenant clouds and leaf-spine datacenters).
4. **Cryptographic Transport Across Untrusted Networks (WireGuard, OpenVPN, IPsec):** Authenticates endpoints and encrypts traffic over the public Internet or hybrid WANs.
5. **Automated Topology Convergence (OSPF & BGP):** Replaces brittle static routes with **IGP (OSPF)** inside an Autonomous System and **EGP (BGP)** between Autonomous Systems and cloud gateways.

---

## 2. History and Terminology

### Evolution
- **1998 (IEEE 802.1Q):** Standardized 4-byte VLAN tagging inside Ethernet frames.
- **1998 (RFC 2328):** **OSPFv2** standardized link-state interior routing using Dijkstra's Shortest Path First (SPF) algorithm.
- **2000 (IEEE 802.3ad $\to$ 802.1AX):** Standardized **LACP** for dynamic link aggregation negotiation.
- **2006 (RFC 4271):** **BGP-4** became the universal inter-domain routing protocol of the Internet.
- **2014 (RFC 7348):** **VXLAN** solved the 4094-VLAN limit in multi-tenant datacenters using 24-bit VNIs (16.7 million segments) over UDP.
- **2015–2020 (WireGuard, Linux 5.6):** Jason Donenfeld's **WireGuard** replaced complex IPsec/OpenVPN state machines with a ~4,000-line kernel module using modern fixed cryptography and **Cryptokey Routing**.

### Canonical Vocabulary
| Term | Definition |
| :--- | :--- |
| **VID / PVID** | VLAN Identifier (12-bit, `1–4094`) / Port VLAN ID (untagged/native VLAN on a port) |
| **Trunk vs. Access** | Access port carries 1 untagged VLAN; Trunk port carries multiple tagged VLANs |
| **LACP** | Link Aggregation Control Protocol (IEEE 802.3ad/802.1AX; exchanges LACPDUs) |
| **GRE** | Generic Routing Encapsulation (IP Protocol `47`, stateless L3-in-L3 tunnel) |
| **VXLAN / VTEP** | Virtual Extensible LAN (UDP port `4789`, MAC-in-UDP) / VXLAN Tunnel Endpoint |
| **XFRM** | Linux kernel's IPsec transform framework (handles ESP encryption/decryption in-kernel) |
| **AS / ASN** | Autonomous System / Number (16-bit or 32-bit identifier for BGP administrative domain) |
| **LSA / LSDB** | Link-State Advertisement / Database (flooded by OSPF routers to build identical topology maps) |

---

## 3. Fundamentals

### IEEE 802.1Q VLAN Tag (4 Bytes Inserted After Source MAC)
```
+---------------+---------------+---------------+---------------+---------------+
| Dst MAC (6 B) | Src MAC (6 B) | TPID: 0x8100  | TCI (2 B):    | EtherType (2B)|
|               |               | (2 bytes)     | PCP(3)|DEI|VID| (e.g. 0x0800) |
+---------------+---------------+---------------+---------------+---------------+
                                |<--------- 4-byte 802.1Q Tag --------->|
```
- **TPID (`0x8100`):** Tag Protocol Identifier signaling an 802.1Q header follows (`0x88a8` for 802.1ad QinQ).
- **PCP (3 bits):** 802.1p Class of Service priority (`0–7`).
- **DEI (1 bit):** Drop Eligible Indicator.
- **VID (12 bits):** `0` (priority-only), `4095` (reserved), **`1–4094`** usable VLANs.
- **MTU Impact:** Adds 4 bytes (1518 $\to$ 1522-byte Ethernet frame). Modern NICs/switches handle this transparently, though nested tunnels (VXLAN + 802.1Q) require Jumbo MTU on the underlay.

### Linux Bonding Modes (`bonding` Driver)
| Mode | Name | Switch Support Required? | Behavior |
| :--- | :--- | :--- | :--- |
| `0` | `balance-rr` | Static EtherChannel | Round-robin per packet (can cause TCP out-of-order) |
| `1` | `active-backup` | **No** | One active NIC, one standby; safest for unrelated switches |
| `4` | **`802.3ad` (LACP)** | **Yes (LACP)** | Dynamic LACPDU negotiation + `xmit_hash_policy` (`layer3+4` recommended) |
| `6` | `balance-alb` | No | Adaptive load balancing via ARP manipulation |

### Tunnels & VPNs Comparison
| Technology | Encapsulation | Overhead (IPv4 Underlay) | Key Mechanism |
| :--- | :--- | :--- | :--- |
| **GRE** | IP (`47`) + GRE (`4B`) | 24 bytes | Stateless; supports multicast/routing protocols (OSPF over GRE); **unencrypted** |
| **VXLAN** | IP + UDP (`4789`) + VXLAN (`8B`) + Inner Eth (`14B`) | **50 bytes** | 24-bit VNI; encapsulates L2 frames over L3; requires underlay MTU $\ge 1550$ |
| **WireGuard** | IP + UDP + WG (`32B`+padding) | **60–80 bytes** | Kernel-space; `Noise_IKpsk2`, Curve25519, ChaCha20-Poly1305; `AllowedIPs` ACL+routing |
| **OpenVPN** | IP + UDP/TCP (`1194`) + TLS | ~45–69 bytes | Userspace daemon via `/dev/net/tun`; X.509 PKI + TLS control channel |
| **IPsec (IKEv2+ESP)** | IP + ESP (`50`) or UDP `4500` (NAT-T) | ~56–73 bytes | IKEv2 (`UDP 500/4500`, e.g., `strongSwan`) negotiates SAs; kernel **XFRM** encrypts ESP |

### Dynamic Routing: OSPF vs. BGP
```mermaid
flowchart LR
    subgraph AS65001["AS 65001 (Internal IGP: OSPF Area 0)"]
        R1["R1 (ABR)"] <-->|"OSPF LSAs (Protocol 89)"| R2["R2 (ASBR)"]
    end
    subgraph AS65002["AS 65002 (Peer / Cloud)"]
        R3["R3 (eBGP Border)"]
    end
    R2 <-->|"eBGP (TCP 179)"| R3
```

- **OSPF (RFC 2328, IP Protocol `89`):**
  - **Link-State:** Every router in an Area maintains an identical **LSDB** and runs **Dijkstra SPF** independently.
  - **Areas:** Hierarchical design; **Area 0 (Backbone)** must connect all non-backbone areas via **ABRs** (Area Border Routers).
  - **Key LSAs:** Type 1 (Router), Type 2 (Network, from DR), Type 3 (Summary, ABR), Type 5 (AS-External, ASBR).
  - **Adjacency States:** `Down -> Init -> 2-Way (DR/BDR election on broadcast) -> ExStart -> Exchange -> Loading -> Full`. **Both sides must agree on Area ID, Subnet Mask, Hello/Dead timers, Authentication, and Interface MTU!**
- **BGP-4 (RFC 4271, TCP Port `179`):**
  - **Path-Vector:** Advertises prefixes with an ordered `AS_PATH` (loop prevention: reject if own ASN appears in `AS_PATH`).
  - **eBGP vs. iBGP:** eBGP peers are in *different* ASNs (default TTL `1`, updates `NEXT_HOP` and prepends ASN); iBGP peers are in the *same* ASN (requires full mesh or Route Reflectors because iBGP does not re-advertise iBGP-learned routes to other iBGP peers).
  - **BGP Best-Path Selection Order (Top Steps):** Highest `Weight` (local) $\to$ Highest `LOCAL_PREF` (outbound preference across AS) $\to$ Locally originated $\to$ Shortest `AS_PATH` $\to$ Lowest `ORIGIN` (`IGP < EGP < ?`) $\to$ Lowest `MED` (inbound hint) $\to$ `eBGP` over `iBGP` $\to$ Lowest IGP cost to `NEXT_HOP` $\to$ Lowest Router ID.

---

## 4. Architecture

### Linux VLAN-Aware Bridge vs. Legacy Subinterfaces
- **Legacy (`eth0.10` + `br10`):** Requires a separate kernel bridge per VLAN—scales poorly.
- **Modern VLAN-Aware Bridge (`br0` with `vlan_filtering 1`):** A single Linux bridge acts like a managed L2 switch: ports are assigned `PVID` (`untagged`) for access or `tagged` VLAN lists for trunks, with optional `SVI` (`vlan10` interface on `br0`) for L3 routing.

### Cloud & Hybrid Networking Architecture
Cloud VPCs (AWS/GCP/Azure) implement **software-defined VXLAN/Geneve overlays** over physical datacenter underlays. Hybrid connectivity combines **BGP over IPsec VPNs** (for encrypted Internet backup) with dedicated circuits (**AWS Direct Connect / Azure ExpressRoute**) terminating on customer BGP routers or **Transit Gateways**.

---

## 5. Internal Mechanisms

- **WireGuard Cryptokey Routing:** Every peer is bound to a `PublicKey` and an `AllowedIPs` list.
  - *Outbound:* Kernel routing table directs packet to `wg0` $\to$ WireGuard looks up `Dst IP` in `AllowedIPs` trie to select the peer's `PublicKey` and `Endpoint`.
  - *Inbound:* WireGuard decrypts packet using sender's `PublicKey` $\to$ verifies `Src IP` is inside *that peer's* `AllowedIPs` (built-in anti-spoofing!). If not, packet is silently dropped.
- **Linux IPsec XFRM:** Userspace (`strongSwan` `charon`) speaks IKEv2 over UDP 500/4500, then installs **Security Policies (SP)** and **Security Associations (SA)** into kernel XFRM (`ip xfrm state` / `ip xfrm policy`). Data-plane encryption runs entirely in kernel space.

---

## 6. Dependencies

| Dependency | Component | Why It Is Required |
| :--- | :--- | :--- |
| **Kernel Modules** | `8021q`, `bridge`, `bonding`, `vxlan`, `ip_gre`, `wireguard`, `tun`, `xfrm_user` | In-kernel L2 tagging, switching, LACP, overlays, and crypto |
| **Userspace Tools** | `iproute2` (`bridge`, `ip`), `wireguard-tools` (`wg`), `openvpn`, `frr` (`vtysh`), `strongswan` | Netlink configuration and control-plane daemons |
| **Capabilities** | `CAP_NET_ADMIN`, `CAP_NET_BIND_SERVICE` | Creating bridges/tunnels, configuring WireGuard keys, binding BGP TCP 179 |

---

## 7. Command-Line Interface

### Tool 1: `bridge` (`iproute2`)
1. **Binary identity:** `/usr/sbin/bridge`, package `iproute2`.
2. **Purpose & problem solved:** Inspects and configures Linux bridge forwarding databases (FDB), VLAN filtering tables, and STP port states.
3. **Syntax grammar:** `bridge [OPTIONS] { link | fdb | mdb | vlan } { show | add | del | set } ...`.
4. **Options & modifiers:**
   - `bridge vlan show`: Displays allowed VLANs, `PVID`, and `Egress Untagged` flags per bridge port.
   - `bridge fdb show`: Displays learned MAC-to-port mappings (plus VXLAN remote VTEP mappings).
   - `-j` / `-c`: JSON / colorized output.
5. **Input:** CLI arguments; Netlink `PF_BRIDGE`.
6. **Output:** Tabular port/VLAN/MAC tables to `stdout`.
7. **Side effects:** Ephemeral kernel bridge table mutations.
8. **Permissions:** `show` is unprivileged; `add`/`del`/`set` require `CAP_NET_ADMIN`.
9. **Exit status:** `0` success; non-zero on Netlink/syntax error.
10. **Verification:** `bridge vlan show`, `bridge fdb show br br0`, `bridge link show`.
11. **Error diagnosis:** `RTNETLINK answers: Operation not supported` (attempted `bridge vlan` on a bridge with `vlan_filtering 0`).
12. **Discovery:** `bridge help`, `man 8 bridge`.
13. **Distribution/version notes:** Identical across Debian 12 and RHEL 9.

### Tool 2: `wg` (`wireguard-tools`)
1. **Binary identity:** `/usr/bin/wg` (and `/usr/bin/wg-quick` wrapper), package `wireguard-tools`.
2. **Purpose & problem solved:** Configures and inspects WireGuard kernel interfaces, cryptographic keys, endpoints, and peer transfer stats.
3. **Syntax grammar:** `wg { show | showconf | set | setconf | genkey | pubkey | genpsk } [INTERFACE] ...`.
4. **Options & modifiers:**
   - `wg show`: Displays public keys, listening port, peer endpoints, `allowed ips`, `latest handshake`, and `transfer` bytes.
   - `wg genkey | tee privatekey | wg pubkey > publickey`: Generates Curve25519 keypair.
   - `wg syncconf <if> <(wg-quick strip <if>)`: Hot-reloads peers without dropping existing sessions.
5. **Input:** CLI arguments, `stdin` (for `pubkey`), or stripped config files.
6. **Output:** Key material or live peer status to `stdout`.
7. **Side effects:** Modifies kernel WireGuard interface state via Generic Netlink (`wireguard` family).
8. **Permissions:** `root` / `CAP_NET_ADMIN` required for `show` (hides private key unless `show private-key`) and `set`.
9. **Exit status:** `0` success; `1` on Netlink/key format error.
10. **Verification:** `wg show` (`latest handshake: X seconds ago` confirms bidirectional crypto success!).
11. **Error diagnosis:** Missing `latest handshake` = UDP blocked, wrong public key, or wrong endpoint IP/port. Handshake succeeds but no traffic = `AllowedIPs` or `ip route` mismatch.
12. **Discovery:** `wg --help`, `man 8 wg`, `man 8 wg-quick`.
13. **Distribution/version notes:** Built into Linux kernel $\ge 5.6$ (both Debian 12 and RHEL 9); RHEL 9 ships `wireguard-tools` via EPEL/BaseOS depending on minor release.

### Tool 3: `openvpn`
1. **Binary identity:** `/usr/sbin/openvpn`, package `openvpn`.
2. **Purpose & problem solved:** Userspace TLS-based VPN daemon supporting `TUN` (routed L3) and `TAP` (bridged L2) over UDP or TCP.
3. **Syntax grammar:** `openvpn --config <file.conf> [OPTIONS]`.
4. **Options & modifiers:**
   - `--dev tun|tap`: Tunnel mode.
   - `--proto udp|tcp`: Transport protocol (prefer `udp` to avoid TCP-over-TCP meltdown).
   - `--verb N`: Log verbosity (`3` normal, `4–6` debug).
   - `--genkey secret <file>`: Generate `tls-auth` / `tls-crypt` static key.
5. **Input:** Config file (`--config`) + X.509 certs/keys.
6. **Output:** Logs to `stdout`/syslog/`journald`; creates `tun0`/`tap0` via `/dev/net/tun`.
7. **Side effects:** Opens `/dev/net/tun`, binds UDP/TCP socket, pushes routes/DNS.
8. **Permissions:** `root` (or `CAP_NET_ADMIN`) to create `tun` and modify routes; drops privileges via `user nobody` / `group nogroup` after init.
9. **Exit status:** `0` clean shutdown; `1` fatal config/TLS/socket error.
10. **Verification:** `journalctl -u openvpn-server@server`, `ip addr show dev tun0`, `Initialization Sequence Completed` in logs.
11. **Error diagnosis:** `TLS Error: TLS key negotiation failed` (firewall blocking UDP 1194, clock skew > cert validity, or `tls-crypt` key mismatch).
12. **Discovery:** `openvpn --help`, `man 8 openvpn`.
13. **Distribution/version notes:** Debian uses `openvpn-server@<name>.service` reading `/etc/openvpn/server/<name>.conf`; RHEL uses EPEL `openvpn` with identical systemd unit conventions.

---

## 8. Configuration Language

### 1. WireGuard `wg-quick` INI (`/etc/wireguard/wg0.conf`, `mode 0600`)
- **Parser:** `wg-quick` bash wrapper strips `Address`, `DNS`, `PostUp`/`PostDown` (executed via `ip`/`resolvconf`) and passes `[Interface]`/`[Peer]` crypto keys to `wg setconf`.
```ini
[Interface]
PrivateKey = <base64_32B_key>
Address = 10.200.0.1/24
ListenPort = 51820

[Peer]
PublicKey = <peer_base64_pub_key>
AllowedIPs = 10.200.0.2/32, 192.168.50.0/24
Endpoint = 203.0.113.10:51820
PersistentKeepalive = 25
```

### 2. FRRouting (`frr.conf` / `vtysh`) for OSPF & BGP
- **Parser:** `frr` unified daemon (`bgpd`, `ospfd`, `zebra`); interactive Cisco-like CLI (`vtysh`) writes `/etc/frr/frr.conf`.
- **Syntax:** Indented hierarchical stanzas (`router ospf`, `router bgp 65001`), `!` comments.
```text
router ospf
 ospf router-id 10.255.0.1
 network 10.0.0.0/24 area 0
!
router bgp 65001
 bgp router-id 10.255.0.1
 neighbor 198.51.100.2 remote-as 65002
 !
 address-family ipv4 unicast
  network 203.0.113.0/24
 exit-address-family
```

---

## 9. Installation and Implementation

- **Debian / Ubuntu:**
  - `sudo apt install iproute2 wireguard-tools openvpn frr`
  - Enable daemons in `/etc/frr/daemons` (`ospfd=yes`, `bgpd=yes`), then `sudo systemctl restart frr`.
  - WireGuard systemd: `sudo systemctl enable --now wg-quick@wg0`.
- **RHEL / Rocky / AlmaLinux:**
  - `sudo dnf install iproute frr` (and `epel-release` $\to$ `wireguard-tools openvpn`).
  - Note **SELinux** on RHEL: OpenVPN certs should live in `/etc/openvpn/` (`openvpn_etc_t`) or run `restorecon -Rv /etc/openvpn`.

---

## 10. Verification

| Technology | Command | Healthy Indicator |
| :--- | :--- | :--- |
| **802.1Q / Bridge** | `bridge vlan show` | Expected VIDs listed (`PVID Egress Untagged` on access, tagged on trunk) |
| **LACP Bond** | `cat /proc/net/bonding/bond0` | `MII Status: up`, `Partner Oper Key` non-zero, all slaves `up` |
| **WireGuard** | `sudo wg show` | `latest handshake: < 2 minutes ago`, `transfer` counters incrementing |
| **OSPF** | `sudo vtysh -c "show ip ospf neighbor"` | State `Full/DR` or `Full/BDR` or `Full/-` (point-to-point) |
| **BGP** | `sudo vtysh -c "show bgp summary"` | State shows received prefix count (e.g., `10`), **not** `Active` or `Connect` |

---

## 11. Troubleshooting

1. **VLAN Traffic Dropped on Trunk:** Verify both switch and Linux `bridge vlan` agree on tagged vs. native/PVID VLANs, and check underlay MTU if packets > 1496 bytes drop.
2. **LACP Bond Stuck in Fallback / Single Link:** Check `/proc/net/bonding/bond0`—if `Partner Mac Address` is `00:00:00:00:00:00`, the switch port is not configured for LACP (`mode active`).
3. **WireGuard Handshake Works, No Ping:** Check `AllowedIPs` on *both* sides (must include the remote tunnel IP and routed subnets), verify `ip route` points the subnet to `wg0`, and check `ip_forward=1` if routing through a gateway.
4. **OSPF Stuck in `ExStart` / `Exchange`:** Classic **MTU mismatch** between OSPF neighbors! Both interfaces must have identical MTU (or `ip ospf mtu-ignore` as temporary workaround).
5. **BGP Stuck in `Active` / `Idle`:** Verify TCP 179 reachability (`nc -zv <peer> 179`), matching ASN (`remote-as`), and `ebgp-multihop` if eBGP peers are not directly connected.

---

## 12. Security

- **VLAN Hopping:** Disable unused switch ports, never use VLAN 1 as native/user VLAN, and explicitly tag native VLANs on trunks.
- **VPN Hardening:**
  - WireGuard: `chmod 600 /etc/wireguard/*.conf`, use `PresharedKey` for post-quantum symmetric resistance.
  - OpenVPN: Enforce `tls-crypt` (encrypts + authenticates control channel) and TLS 1.3 (`tls-version-min 1.2`).
- **Dynamic Routing Security:**
  - **OSPF:** Authenticate adjacencies (`ip ospf message-digest-key` / SHA-256).
  - **BGP:** Always apply **prefix-lists** (inbound/outbound max-prefix limits), **TTL Security (GTSM, RFC 5082)**, and **RPKI ROA validation** to prevent route hijacks and leaks.

---

## 13. Advanced Engineering

- **TCP-over-TCP Meltdown:** Never run OpenVPN over `--proto tcp` when carrying TCP traffic inside—double congestion-control timers cause exponential throughput collapse under slight packet loss. Always use UDP for tunnels (GRE, VXLAN, WireGuard, OpenVPN UDP).
- **BGP EVPN + VXLAN:** Modern datacenters replace flood-and-learn VXLAN with **MP-BGP EVPN** as the control plane, distributing MAC/IP bindings (`Type-2` routes) and suppressing ARP/BUM flooding.
- **Graceful Restart & BFD (Bidirectional Forwarding Detection):** OSPF/BGP default hold timers (40 s / 180 s) are too slow for HA. **BFD (RFC 5880)** detects link failures in < 50 ms and triggers immediate OSPF/BGP rerouting.

---

## 14. Laboratory: VLAN-Aware Bridge + WireGuard Tunnel with Fault Injection

1. **Learning Objective:** Build a VLAN-aware Linux bridge (`br0`) connecting two namespaces on VLAN 10, and interconnect two router namespaces via a WireGuard tunnel, then inject VLAN tag and `AllowedIPs` faults.
2. **Required Knowledge:** D1–D4, `bridge`, `wg`.
3. **Required Environment:** Linux host with `iproute2`, `wireguard-tools`, `wireguard` kernel module.
4. **Topology:**
   ```
   [ns-a (VLAN 10: 10.10.0.2/24)] --(access pvid 10)-- [br0 (Host)] --(wg0: 10.99.0.1/30)<===> [ns-wg (wg1: 10.99.0.2/30)]
   ```
5. **Addressing Plan:** VLAN 10: `10.10.0.0/24`; WireGuard Tunnel: `10.99.0.0/30`.
6. **Initial Conditions:** Load module `sudo modprobe wireguard`.
7. **Tasks:**
   ```bash
   # Part A: VLAN-aware Bridge + Namespace
   sudo ip netns add ns-a
   sudo ip link add va type veth peer name br-va
   sudo ip link set va netns ns-a
   sudo ip link add br0 type bridge vlan_filtering 1
   sudo ip link set br-va master br0
   sudo ip link set br0 up && sudo ip link set br-va up
   sudo bridge vlan del dev br-va vid 1
   sudo bridge vlan add dev br-va vid 10 pvid untagged
   sudo ip -n ns-a addr add 10.10.0.2/24 dev va && sudo ip -n ns-a link set va up

   # Part B: WireGuard between root netns and ns-wg
   sudo ip netns add ns-wg
   sudo ip link add v-root type veth peer name v-wg
   sudo ip link set v-wg netns ns-wg
   sudo ip addr add 172.30.0.1/30 dev v-root && sudo ip link set v-root up
   sudo ip -n ns-wg addr add 172.30.0.2/30 dev v-wg && sudo ip -n ns-wg link set v-wg up

   K1=$(wg genkey) && P1=$(echo "$K1" | wg pubkey)
   K2=$(wg genkey) && P2=$(echo "$K2" | wg pubkey)

   sudo ip link add wg0 type wireguard
   sudo ip addr add 10.99.0.1/30 dev wg0
   echo "$K1" | sudo wg set wg0 listen-port 51820 private-key /dev/stdin \
     peer "$P2" allowed-ips 10.99.0.2/32 endpoint 172.30.0.2:51820
   sudo ip link set wg0 up

   sudo ip -n ns-wg link add wg1 type wireguard
   sudo ip -n ns-wg addr add 10.99.0.2/30 dev wg1
   echo "$K2" | sudo ip netns exec ns-wg wg set wg1 listen-port 51820 private-key /dev/stdin \
     peer "$P1" allowed-ips 10.99.0.1/32 endpoint 172.30.0.1:51820
   sudo ip -n ns-wg link set wg1 up
   ```
8. **Expected Behavior:** `ping -c 2 10.99.0.2` succeeds; `sudo wg show wg0` displays `latest handshake` and incrementing bytes.
9. **Verification Commands:**
   ```bash
   sudo bridge vlan show
   sudo wg show wg0
   ping -c 2 10.99.0.2
   ```
10. **Failure Scenario (Fault Injection — WireGuard Cryptokey Routing Drop):**
    Change `wg0`'s peer `allowed-ips` to `10.99.0.99/32`:
    `sudo wg set wg0 peer "$P2" allowed-ips 10.99.0.99/32`
    Now `ping -c 2 10.99.0.2` fails immediately with `ping: sendmsg: Required key not available` (or `Destination Host Unreachable`)!
11. **Systematic Troubleshooting Guide:**
    - Run `sudo wg show wg0`: notice `allowed ips: 10.99.0.99/32` does not match `10.99.0.2`.
    - Restore `allowed-ips 10.99.0.2/32` and verify ping recovers.
12. **Cleanup and Recovery:**
    ```bash
    sudo ip link del wg0 || true
    sudo ip link del br0 || true
    sudo ip link del v-root || true
    sudo ip netns del ns-a || true
    sudo ip netns del ns-wg || true
    ```
13. **Further Experiments:** Add an SVI (`ip link add link br0 name br0.10 type vlan id 10`) on `br0` (`bridge vlan add dev br0 vid 10 self`) and route `10.10.0.0/24` across `wg0` to `ns-wg`.

---

## 15. Assessment

| Level | Evaluation Prompt |
| :--- | :--- |
| **Level 1 (Recall)** | State the EtherType of 802.1Q, the UDP port of VXLAN, and the TCP port of BGP. |
| **Level 2 (Comprehension)** | Explain how WireGuard's `AllowedIPs` enforces both outbound peer selection and inbound anti-spoofing. |
| **Level 3 (Application)** | Write `bridge vlan` commands to configure `eth1` as an access port in VLAN 20 and `eth2` as a trunk carrying VLANs 10 and 20. |
| **Level 4 (Analysis)** | Diagnose an OSPF adjacency stuck in `ExStart` and a BGP session stuck in `Active`, detailing the exact verification commands for each. |
| **Level 5 (Architecture)** | Design a dual-region hybrid cloud network combining AWS Direct Connect + BGP, IPsec/WireGuard failover, LACP edge bonds, and VXLAN/EVPN leaf-spine datacenters. |

---

## 16. References

- **RFC 2328:** *OSPF Version 2* (1998)
- **RFC 2784 / RFC 2890:** *Generic Routing Encapsulation (GRE)* (2000)
- **RFC 4271:** *A Border Gateway Protocol 4 (BGP-4)* (2006)
- **RFC 4303:** *IP Encapsulating Security Payload (ESP)* (2005)
- **RFC 5340:** *OSPF for IPv6 (OSPFv3)* (2008)
- **RFC 7296:** *Internet Key Exchange Protocol Version 2 (IKEv2)* (2014)
- **RFC 7348:** *Virtual eXtensible Local Area Network (VXLAN)* (2014)
- **IEEE 802.1Q / 802.1AX:** *VLANs / Link Aggregation (LACP)*
- **Linux man-pages:** `bridge(8)`, `wg(8)`, `wg-quick(8)`, `openvpn(8)`, `ip-xfrm(8)`
- **Linux Kernel Documentation:** `Documentation/networking/bonding.rst`, `Documentation/networking/vxlan.rst`
