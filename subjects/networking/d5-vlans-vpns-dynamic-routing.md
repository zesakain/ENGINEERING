# D5: VLANs, Bridges, Link Aggregation, Tunnels, VPNs, and Dynamic Routing (OSPF/BGP)

**Domain:** D — Network Engineering  
**Module:** D5  
**Status:** Complete  
**Prerequisites:** D1–D4 (Ethernet, IP/Subnetting, Transport/Analysis, Routing/Namespaces)  

---

## 1. Introduction and Problem Definition

Enterprise, datacenter, and cloud networks cannot scale using flat Layer 2 broadcast domains, single physical links, or manually maintained static routes. Production infrastructure requires **logical L2 segmentation**, **link-level redundancy**, **encrypted or encapsulated overlays across untrusted underlays**, and **automated dynamic routing** across failures.

### Mental Model: Virtual Wires, Armored Couriers, and Live Maps
- **802.1Q VLANs** paint colored tags onto Ethernet frames so one physical switch cable can carry dozens of isolated virtual LANs without mixing broadcast traffic.
- **LACP Bonding** bundles multiple physical cables into one fat, fault-tolerant logical pipe.
- **Overlays & VPNs (VXLAN, GRE, WireGuard, OpenVPN, IPsec)** wrap an entire inner packet inside an outer packet—like putting a sealed letter inside an armored courier truck—allowing private L2/L3 networks to traverse untrusted L3 networks.
- **OSPF & BGP** replace brittle static routes with live topology maps: **OSPF** builds a complete graph inside your organization and runs Dijkstra's shortest-path algorithm, while **BGP** exchanges reachability policies between independent organizations (Autonomous Systems).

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

### Advanced Link Layer, Overlay, and Routing Mechanics

Rather than memorizing isolated acronyms, investigate how enterprise infrastructure scales beyond single physical broadcast domains:
- **VLAN Segmentation (`VID`, `PVID`, Trunk vs. Access)**: IEEE 802.1Q inserts a 4-byte tag into Ethernet headers containing a 12-bit VLAN Identifier (`VID`, `1–4094`). An access port strips this tag on egress, serving an untagged native network (`PVID`), while a trunk port preserves tags across switches to multiplex hundreds of isolated broadcast domains over a single cable.
- **Link Aggregation Control (`LACP`)**: IEEE 802.3ad/802.1AX dynamically bundles physical Ethernet links into a unified logical interface (`bond0`). Switches and hosts exchange Link Aggregation Control Protocol Data Units (`LACPDU`) to verify bidirectional cabling and balance flows via hash policies (`layer3+4`).
- **Encapsulated Overlays (`GRE`, `VXLAN`, `VTEP`)**: Generic Routing Encapsulation (`GRE`, IP protocol 47) encapsulates arbitrary Layer 3 protocols inside IP datagrams. In cloud datacenters, Virtual Extensible LAN (`VXLAN`, UDP port 4789) encapsulates Layer 2 Ethernet frames inside UDP packets across VXLAN Tunnel Endpoints (`VTEP`), expanding segment limits from 4,094 to 16.7 million using a 24-bit Virtual Network Identifier (VNI).
- **Kernel Cryptographic Tunnels (`WireGuard` & `XFRM`)**: WireGuard replaces sprawling legacy IPsec code with ~4,000 lines of verified kernel code utilizing modern ChaCha20-Poly1305 and Curve25519 primitives, binding cryptographic public keys directly to IP routes (`AllowedIPs`). The Linux kernel also maintains the `XFRM` framework to transform raw packets into encrypted IPsec Encapsulating Security Payload (ESP) packets.
- **Dynamic Routing Convergence (`OSPF` & `BGP`)**: Within an enterprise campus, Open Shortest Path First (`OSPF`) floods Link-State Advertisements (`LSA`) so all routers compile an identical Link-State Database (`LSDB`), executing Dijkstra's SPF algorithm to converge around link failures in milliseconds. At edge boundaries, Border Gateway Protocol (`BGP`, TCP port 179) coordinates path vectors across global Autonomous Systems (`AS` / `ASN`).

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
- **TPID (`0x8100`):** Tag Protocol Identifier signaling an 802.1Q header follows (`0x88a8` for 802.1ad QinQ double-tagging).
- **PCP (3 bits):** 802.1p Class of Service priority (`0–7`).
- **DEI (1 bit):** Drop Eligible Indicator.
- **VID (12 bits):** $2^{12} = 4096$ values: `0` (priority-only), `4095` (reserved), **`1–4094`** usable VLANs.
- **MTU Impact:** Adds 4 bytes (1518 $\to$ 1522-byte Ethernet frame). Modern NICs/switches handle this transparently, though nested tunnels (VXLAN + 802.1Q) require Jumbo MTU on the underlay.

### Linux Bonding Modes (`bonding` Driver)
| Mode | Name | Switch Support Required? | Behavior |
| :--- | :--- | :--- | :--- |
| `0` | `balance-rr` | Static EtherChannel | Round-robin per packet (can cause TCP out-of-order) |
| `1` | `active-backup` | **No** | One active NIC, one standby; safest for unrelated switches |
| `4` | **`802.3ad` (LACP)** | **Yes (LACP)** | Dynamic LACPDU negotiation + `xmit_hash_policy` (`layer3+4` recommended) |
| `6` | `balance-alb` | No | Adaptive load balancing via ARP manipulation |

### Tunnels & VPNs Comparison (Encapsulation Overhead Math)
| Technology | Encapsulation | Overhead (IPv4 Underlay) | Key Mechanism |
| :--- | :--- | :--- | :--- |
| **GRE** | IP (`20B`, proto `47`) + GRE (`4B`) | **24 bytes** | Stateless; supports multicast/routing protocols (OSPF over GRE); **unencrypted** |
| **VXLAN** | IP (`20B`) + UDP (`8B`, `4789`) + VXLAN (`8B`) + Inner Eth (`14B`) | **50 bytes** | 24-bit VNI; encapsulates L2 frames over L3; requires underlay MTU $\ge 1550$ |
| **WireGuard** | IP (`20B`) + UDP (`8B`) + WG (`32B` + AEAD tag + pad) | **60–80 bytes** | Kernel-space; `Noise_IKpsk2`, Curve25519, ChaCha20-Poly1305; `AllowedIPs` ACL+routing |
| **OpenVPN** | IP (`20B`) + UDP/TCP (`8/20B`, `1194`) + TLS/HMAC/IV | **~45–69 bytes** | Userspace daemon via `/dev/net/tun`; X.509 PKI + TLS control channel |
| **IPsec (IKEv2+ESP)** | IP (`20B`) + [UDP `4500` NAT-T (`8B`)] + ESP (`8B`+IV+ICV+pad) | **~56–73 bytes** | IKEv2 (`UDP 500/4500`, e.g., `strongSwan`) negotiates SAs; kernel **XFRM** encrypts ESP |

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
  - **Link-State & Dijkstra SPF:** Every router in an Area floods **LSAs** to build an identical **LSDB** (graph of routers and link costs, where $\text{Cost} = \text{Reference BW} / \text{Interface BW}$). Each router independently runs **Dijkstra's Shortest Path First (SPF)** algorithm on that LSDB to compute a loop-free shortest-path tree rooted at itself.
  - **Areas:** Hierarchical design; **Area 0 (Backbone)** must connect all non-backbone areas via **ABRs** (Area Border Routers) to prevent inter-area loops.
  - **Key LSAs:** Type 1 (Router), Type 2 (Network, from DR), Type 3 (Summary, ABR), Type 5 (AS-External, ASBR).
  - **Adjacency States:** `Down -> Init -> 2-Way (DR/BDR election on broadcast) -> ExStart -> Exchange -> Loading -> Full`. **Critical Rule:** Both sides must agree on **Area ID, Subnet Mask, Hello/Dead timers, Authentication, and Interface MTU** (MTU mismatch stalls in `ExStart`!).
- **BGP-4 (RFC 4271, TCP Port `179`):**
  - **Path-Vector:** Advertises prefixes with an ordered `AS_PATH` (loop prevention: a router rejects any update containing its own ASN in `AS_PATH`).
  - **eBGP vs. iBGP:** **eBGP** peers are in *different* ASNs (default TTL `1`, updates `NEXT_HOP` to self and prepends ASN); **iBGP** peers are in the *same* ASN (requires full mesh or **Route Reflectors** because iBGP split-horizon forbids re-advertising iBGP-learned routes to other iBGP peers).
  - **BGP Best-Path Selection Order:**
    1. Highest `Weight` (Cisco/FRR local-only)
    2. Highest `LOCAL_PREF` (outbound preference across entire AS)
    3. Locally originated (`network` / `redistribute`)
    4. Shortest `AS_PATH`
    5. Lowest `ORIGIN` (`IGP < EGP < Incomplete`)
    6. Lowest `MED` (Multi-Exit Discriminator, inbound hint)
    7. `eBGP` over `iBGP`
    8. Lowest IGP cost to `NEXT_HOP`
    9. Lowest Router ID (tie-breaker)

---

## 4. Architecture

### Linux VLAN-Aware Bridge vs. Legacy Subinterfaces
- **Legacy (`eth0.10` + `br10`):** Requires a separate kernel bridge per VLAN—scales poorly when managing dozens of VLANs.
- **Modern VLAN-Aware Bridge (`br0` with `vlan_filtering 1`):** A single Linux bridge acts like a managed L2 switch: ports are assigned `PVID` (`untagged`) for access or `tagged` VLAN lists for trunks, with optional `SVI` (`br0.10` interface on `br0`) for L3 routing.

### Cloud & Hybrid Networking Architecture
Cloud VPCs (AWS/GCP/Azure) implement **software-defined VXLAN/Geneve overlays** over physical datacenter underlays. Hybrid connectivity combines **BGP over IPsec VPNs** (for encrypted Internet backup) with dedicated circuits (**AWS Direct Connect / Azure ExpressRoute**) terminating on customer BGP routers or **Transit Gateways**.

---

## 5. Internal Mechanisms

- **WireGuard Cryptokey Routing (Deep Mechanism):**
  Every peer is bound to a `PublicKey` and an `AllowedIPs` list inside a kernel LPM trie attached to `wg0`:
  - *Outbound:* Kernel `ip route` directs a packet for `192.168.50.10` to `wg0` $\to$ WireGuard looks up `Dst IP` (`192.168.50.10`) in its `AllowedIPs` trie $\to$ selects the single peer whose `AllowedIPs` matches longest, encrypts with that peer's `PublicKey`, and sends UDP to that peer's `Endpoint`.
  - *Inbound:* WireGuard decrypts the UDP packet using the sender's `PublicKey` $\to$ verifies that the inner packet's `Src IP` is inside *that exact peer's* `AllowedIPs` (built-in cryptographic anti-spoofing!). If not, the packet is silently dropped.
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

### Quick Reference (13-Dimension Summary)

1. **`bridge` (`/usr/sbin/bridge`, `iproute2`):** Manages Linux bridge FDB (`bridge fdb show`), VLAN filtering (`bridge vlan show`), and STP port states via `PF_BRIDGE` Netlink. Unprivileged `show`; `CAP_NET_ADMIN` for `add`/`del`/`set`. Error: `Operation not supported` when `vlan_filtering 0`. (`man 8 bridge`).
2. **`wg` (`/usr/bin/wg`, `wireguard-tools`):** Configures/inspects kernel WireGuard interfaces (`wg show`, `genkey`, `pubkey`, `syncconf`) via Generic Netlink. Requires `CAP_NET_ADMIN`. Exit `0` success, `1` error. (`man 8 wg`).
3. **`openvpn` (`/usr/sbin/openvpn`, `openvpn`):** Userspace TLS VPN daemon creating `tun`/`tap` via `/dev/net/tun`. Flags: `--config`, `--dev tun|tap`, `--proto udp|tcp`, `--verb N`, `--genkey`. Requires `CAP_NET_ADMIN` (drops to `nobody`). (`man 8 openvpn`).

---

### Full 10-Part Command Pedagogy: `bridge`

#### A. Problem & Motivation
Legacy `brctl` (`bridge-utils`) could not configure 802.1Q VLAN filtering on a single bridge, nor inspect VXLAN remote VTEP forwarding entries. `bridge` (part of `iproute2`) speaks `PF_BRIDGE` Netlink to manage access ports (`pvid untagged`), trunk ports (`tagged`), and MAC FDB tables.

#### B. Command Identity
- **Binary:** `/usr/sbin/bridge`
- **Package:** `iproute2` (Debian/Ubuntu), `iproute` (RHEL)
- **Subsystem:** `RTNETLINK` (`PF_BRIDGE`)

#### C. Syntax Grammar
```text
bridge [ -j | -p | -c ] { vlan | fdb | link | mdb } { show | add | del | set } dev DEV [ vid VID ] [ pvid ] [ untagged ] [ self ]
```

#### D. Token-by-Token Explanation of a Real Command
Command:
```bash
sudo bridge vlan add dev br-va vid 10 pvid untagged
```
- `sudo`: `CAP_NET_ADMIN` required to mutate bridge VLAN table.
- `bridge vlan add`: Adds a VLAN membership entry on a bridge port.
- `dev br-va`: The bridge slave port (e.g., `veth` or `eth1`).
- `vid 10`: Assigns VLAN ID `10`.
- `pvid`: Marks VLAN `10` as the **Port VLAN ID** (untagged *ingress* frames arriving from the host/namespace are tagged with VLAN 10 on entry to `br0`).
- `untagged`: Strips the 802.1Q tag on *egress* toward the host/namespace—making `br-va` a standard **access port**!

#### E. Engineering Decision Analysis
- **Always remove default VLAN 1 (`bridge vlan del dev <port> vid 1`)** on access/trunk ports unless explicitly needed, to prevent unintended VLAN 1 leakage.
- **Bridge SVI (`self` keyword):** When adding an L3 VLAN interface on the bridge itself (`ip link add link br0 name br0.10 type vlan id 10`), you must run `sudo bridge vlan add dev br0 vid 10 self` so the bridge *CPU port* allows VLAN 10!

#### F. Input / Output Semantics
- `bridge vlan show` prints port name and `VLAN ID` flags (`PVID`, `Egress Untagged`).

#### G. Reproducible Execution & Observation
```bash
$ bridge vlan show
port              vlan-id
br-va             10 PVID Egress Untagged
eth2              10
                  20
```
*(Here `br-va` is an access port in VLAN 10, and `eth2` is a trunk carrying tagged VLANs 10 and 20.)*

#### H. Variations & Counterexamples
- **Inspect learned MACs:** `bridge fdb show br br0`
- **Counterexample (Forgetting `vlan_filtering 1`):** Running `bridge vlan add` on a bridge created without `vlan_filtering 1` fails with `RTNETLINK answers: Operation not supported`.

#### I. Verification & Troubleshooting
- Verify `cat /sys/class/net/br0/bridge/vlan_filtering` returns `1`.

#### J. Discovery & Transfer
- `man 8 bridge`, `bridge vlan help`.

---

### Full 10-Part Command Pedagogy: `wg`

#### A. Problem & Motivation
Traditional VPNs (IPsec/OpenVPN) require heavy userspace daemons, X.509 CAs, and complex negotiation state machines. `wg` configures WireGuard's in-kernel cryptographic state machine—showing live handshake timestamps, transfer bytes, and `AllowedIPs` without touching disk.

#### B. Command Identity
- **Binary:** `/usr/bin/wg` (and `/usr/bin/wg-quick` bash wrapper)
- **Package:** `wireguard-tools`
- **Subsystem:** Generic Netlink (`wireguard` family, Linux kernel $\ge 5.6$)

#### C. Syntax Grammar
```text
wg { show [ IFACE ] | set IFACE [ listen-port PORT ] [ private-key FILE ] [ peer PUBKEY [ allowed-ips CIDR,... ] [ endpoint IP:PORT ] [ persistent-keepalive SEC ] ] | syncconf IFACE FILE | genkey | pubkey }
```

#### D. Token-by-Token Explanation of a Real Command
Command:
```bash
sudo wg syncconf wg0 <(wg-quick strip wg0)
```
- `sudo`: `CAP_NET_ADMIN` required.
- `wg syncconf wg0`: Hot-reloads peers/keys on live interface `wg0` **without tearing down the interface or dropping active TCP sessions** (unlike `wg-quick down/up`).
- `<(wg-quick strip wg0)`: Bash process substitution that runs `wg-quick strip wg0` to remove `Address=`, `DNS=`, `PostUp=` directives (which `wg` kernel Netlink does not understand) and passes pure `[Interface]`/`[Peer]` config to `wg syncconf`.

#### E. Engineering Decision Analysis
- **`wg` vs `wg-quick`:** `wg` only configures keys, ports, endpoints, and `AllowedIPs`—it does *not* assign IP addresses (`ip addr`) or kernel routes (`ip route`). `wg-quick` is a convenience wrapper that runs `ip addr add` and `ip route add` for every `AllowedIPs` entry.
- **NAT Traversal:** Set `persistent-keepalive 25` on peers behind stateful NAT/firewalls so they send a tiny authenticated keepalive every 25 seconds to keep NAT mappings open.

#### F. Input / Output Semantics
- `wg show` hides `private key` (`(hidden)`) by default, showing `public key`, `listening port`, `peer`, `endpoint`, `allowed ips`, `latest handshake`, and `transfer: X MiB received, Y MiB sent`.

#### G. Reproducible Execution & Observation
```bash
$ sudo wg show wg0
interface: wg0
  public key: xTIBA5rboUvnH4htodjb6e697QjLERt1NAB4mZqp8Dg=
  private key: (hidden)
  listening port: 51820

peer: 2n3P...k9Q=
  endpoint: 203.0.113.10:51820
  allowed ips: 10.200.0.2/32, 192.168.50.0/24
  latest handshake: 14 seconds ago
  transfer: 1.42 MiB received, 3.18 MiB sent
```

#### H. Variations & Counterexamples
- **Generate keypair safely (`umask 077`):** `wg genkey | tee privatekey | wg pubkey > publickey`
- **Counterexample (No Handshake):** Note that WireGuard is **silent** until traffic is sent! If `latest handshake` is missing, send a `ping` across the tunnel first; if it still fails, check UDP 51820 firewall and mismatched public keys.

#### I. Verification & Troubleshooting
- `latest handshake: < 2 minutes ago` proves bidirectional UDP reachability and valid Curve25519 keys.

#### J. Discovery & Transfer
- `man 8 wg`, `man 8 wg-quick`.

---

### Full 10-Part Command Pedagogy: `openvpn`

#### A. Problem & Motivation
While WireGuard is ideal for UDP-capable site-to-site and modern client VPNs, restrictive corporate firewalls often block all UDP except DNS (53) and allow only TCP 443. OpenVPN provides a mature userspace TLS VPN supporting both UDP and TCP (`--proto tcp`), X.509 certificate revocation (CRL), and dynamic `push` of routes/DNS to clients.

#### B. Command Identity
- **Binary:** `/usr/sbin/openvpn`
- **Package:** `openvpn`
- **Subsystem:** `/dev/net/tun` character device + OpenSSL/mbedTLS

#### C. Syntax Grammar
```text
openvpn --config FILE [ --dev tun|tap ] [ --proto udp|tcp ] [ --verb N ] [ --genkey secret FILE ]
```

#### D. Token-by-Token Explanation of a Real Command
Command:
```bash
sudo openvpn --config /etc/openvpn/server/server.conf --verb 4
```
- `sudo`: Needed to open `/dev/net/tun`, bind ports, and add kernel routes.
- `--config /etc/openvpn/server/server.conf`: Reads directives from the configuration file.
- `--verb 4`: Temporarily overrides log verbosity to level 4 (shows TLS handshake and pushed options for debugging; normal production is `3`).

#### E. Engineering Decision Analysis
- **Always prefer `--proto udp` over `--proto tcp`:** Tunneling TCP inside a TCP VPN causes **TCP-over-TCP meltdown** (both inner and outer TCP stacks retransmit and back off exponentially on packet loss). Only use `--proto tcp --port 443` as a fallback behind strict corporate proxies.
- **`--dev tun` (L3 routed) vs `--dev tap` (L2 bridged):** Always use `tun` unless you specifically need L2 broadcast/non-IP protocols across the VPN.

#### F. Input / Output Semantics
- Outputs initialization, TLS negotiation, and `Initialization Sequence Completed` to `stdout` / `journald`.

#### G. Reproducible Execution & Observation
```bash
$ journalctl -u openvpn-server@server -n 5 --no-pager
... Initialization Sequence Completed
```

#### H. Variations & Counterexamples
- **Generate `tls-crypt` static key:** `openvpn --genkey secret /etc/openvpn/server/ta.key`
- **Counterexample (Clock Skew):** If server or client system clock is off by > certificate validity or replay window, OpenVPN fails with `TLS Error: TLS key negotiation failed to occur within 60 seconds`.

#### I. Verification & Troubleshooting
- Verify `ip addr show dev tun0` exists and `ss -ulnp | grep 1194` shows OpenVPN listening.

#### J. Discovery & Transfer
- `man 8 openvpn`.

---

## 8. Configuration Language

### 1. WireGuard `wg-quick` INI (`/etc/wireguard/wg0.conf`, `mode 0600`) — Character & Semantic Level

```ini
# /etc/wireguard/wg0.conf (chmod 600!)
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

- **Character-level lexical rules:**
  - `[Interface]` and `[Peer]`: Square-bracket INI section headers (`[Interface]` appears once; `[Peer]` repeats per peer).
  - `=` : Key-value separator (spaces around `=` are standard and trimmed).
  - `/` : Mandatory CIDR prefix separator in `Address` and `AllowedIPs` (`10.200.0.2/32`).
  - `,` : Comma-separated list delimiter for multiple CIDRs in `AllowedIPs` (`10.200.0.2/32, 192.168.50.0/24`).
  - `:` : Separates IP/hostname from UDP port in `Endpoint` (`203.0.113.10:51820`, or `[2001:db8::1]:51820` for IPv6).
  - `#` : Comment character.
- **Deep Semantic Level (`AllowedIPs` vs `ip route`):**
  - `AllowedIPs` is **NOT** just a firewall ACL—it simultaneously programs **two** distinct tables:
    1. **WireGuard's internal Cryptokey Routing table** (used by the kernel `wireguard` module to map `Dst IP -> Peer PublicKey` outbound and `Src IP -> Peer PublicKey` inbound).
    2. **The Linux kernel `main` routing table** (programmed by `wg-quick` via `ip route add 192.168.50.0/24 dev wg0`).
  - **Consequence:** Putting `0.0.0.0/0` in `AllowedIPs` tells `wg-quick` to set up a policy-routed default gateway (`fwmark` + `ip rule`) sending *all* Internet traffic through `wg0`—if you only want split-tunneling, list only the remote subnets!

### 2. OpenVPN Server Configuration (`/etc/openvpn/server/server.conf`) — Character & Semantic Level
```text
# /etc/openvpn/server/server.conf
port 1194
proto udp
dev tun
ca ca.crt
cert server.crt
key server.key
dh none
tls-crypt ta.key
server 10.8.0.0 255.255.255.0
push "route 192.168.50.0 255.255.255.0"
keepalive 10 120
user nobody
group nogroup
persist-key
persist-tun
```
- **Character-level lexical rules:**
  - **Space-delimited** directives (no `=` sign!): `directive arg1 arg2`.
  - `#` or `;`: Comment characters.
  - `"..."`: Double quotes group multi-word arguments inside `push "route 192.168.50.0 255.255.255.0"`.
- **Semantic behavior:** `server 10.8.0.0 255.255.255.0` is a **macro directive** that automatically expands into `mode server`, `tls-server`, `ifconfig 10.8.0.1 10.8.0.2`, `ifconfig-pool 10.8.0.4 10.8.0.251`, and `route 10.8.0.0 255.255.255.0`. `dh none` disables legacy Diffie-Hellman in favor of ECDHE.

### 3. FRRouting (`frr.conf` / `vtysh`) for OSPF & BGP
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
- **Character-level:** `!` is the stanza separator/comment; 1-space/2-space indentation denotes sub-contexts (`address-family` closed by `exit-address-family`).

---

## 9. Installation and Implementation

- **Debian / Ubuntu:**
  - `sudo apt update && sudo apt install -y iproute2 wireguard-tools openvpn frr`
  - Enable daemons in `/etc/frr/daemons` (`ospfd=yes`, `bgpd=yes`), then `sudo systemctl restart frr`.
  - WireGuard systemd: `sudo chmod 600 /etc/wireguard/wg0.conf && sudo systemctl enable --now wg-quick@wg0`.
- **RHEL / Rocky / AlmaLinux:**
  - `sudo dnf install -y iproute frr` (and `epel-release` $\to$ `wireguard-tools openvpn`).
  - Note **SELinux** on RHEL: OpenVPN certs should live in `/etc/openvpn/` (`openvpn_etc_t`) or run `sudo restorecon -Rv /etc/openvpn`.

---

## 10. Verification and Validation

| Technology | Command | Healthy Indicator (Validation Criteria) | Failure Indicator |
| :--- | :--- | :--- | :--- |
| **802.1Q / Bridge** | `bridge vlan show` | Expected VIDs listed (`PVID Egress Untagged` on access, tagged on trunk) | Missing VID or `vlan_filtering 0` |
| **LACP Bond** | `cat /proc/net/bonding/bond0` | `MII Status: up`, `Partner Oper Key` non-zero, all slaves `up` | `Partner Mac Address: 00:00:00:00:00:00` |
| **WireGuard** | `sudo wg show` | `latest handshake: < 2 minutes ago`, `transfer` counters incrementing | No `latest handshake` or `0 B received` |
| **OSPF** | `sudo vtysh -c "show ip ospf neighbor"` | State `Full/DR` or `Full/BDR` or `Full/-` (point-to-point) | Stuck in `Init`, `2-Way`, or `ExStart` |
| **BGP** | `sudo vtysh -c "show bgp summary"` | State shows received prefix count (e.g., `10`) | Stuck in `Active`, `Connect`, or `Idle` |

---

## 11. Troubleshooting

### 10-Step Structured Engineering Diagnostic Method (Overlays, VPNs & Dynamic Routing)
1. **Define the Symptom:** Is the **underlay** broken (no UDP/TCP reachability) or is the **overlay/control plane** misconfigured?
2. **Verify Underlay Connectivity First:** `ping -n <peer_underlay_ip>` and `nc -zv <peer> 179` (for BGP). Never debug an overlay on a broken underlay!
3. **Check 802.1Q / Bridge VLANs:** `bridge vlan show` — ensure switch and Linux agree on tagged vs. PVID untagged VLANs, and check `vlan_filtering`.
4. **Check LACP Partner State:** `cat /proc/net/bonding/bond0` — if `Partner Mac` is all-zeros, switch port lacks LACP `mode active`.
5. **Diagnose WireGuard Handshake vs. Routing:**
   - Missing `latest handshake` $\to$ UDP 51820 blocked, wrong `PublicKey`, or wrong `Endpoint`.
   - Handshake succeeds, ping fails $\to$ `AllowedIPs` missing target IP on *either* side, or `ip route` missing `dev wg0`, or `ip_forward=0`.
6. **Diagnose OpenVPN TLS Failures:** `journalctl -u openvpn-server@server` — check `tls-crypt` key match, clock skew, and firewall on UDP 1194.
7. **Diagnose OSPF Stuck in `ExStart` / `Exchange`:** Classic **MTU mismatch** between OSPF neighbors! Verify `ip link` MTU matches on both sides.
8. **Diagnose OSPF Stuck in `Init` / `2-Way`:** Area ID mismatch, subnet mask mismatch, Hello/Dead timer mismatch, or multicast `224.0.0.5` blocked.
9. **Diagnose BGP Stuck in `Active` / `Idle`:** Verify TCP 179 reachability, matching `remote-as`, and `ebgp-multihop` if peers are not directly connected.
10. **Remediate & Validate:** Fix MTU/keys/ASN/routes and re-verify `wg show`, `show ip ospf neighbor`, or `show bgp summary`.

---

## 12. Security

- **VLAN Hopping:** Disable unused switch ports, never use VLAN 1 as native/user VLAN, and explicitly tag native VLANs on trunks.
- **VPN Hardening:**
  - WireGuard: `chmod 600 /etc/wireguard/*.conf`, use `PresharedKey` for post-quantum symmetric resistance.
  - OpenVPN: Enforce `tls-crypt` (encrypts + authenticates control channel) and TLS 1.2/1.3 (`tls-version-min 1.2`).
- **Dynamic Routing Security:**
  - **OSPF:** Authenticate adjacencies (`ip ospf message-digest-key` / SHA-256).
  - **BGP:** Always apply **prefix-lists** (inbound/outbound max-prefix limits), **TTL Security (GTSM, RFC 5082)**, and **RPKI ROA validation** to prevent route hijacks and leaks.

---

## 13. Advanced Engineering

- **TCP-over-TCP Meltdown:** Never run OpenVPN over `--proto tcp` when carrying TCP traffic inside—double congestion-control timers cause exponential throughput collapse under slight packet loss. Always use UDP for tunnels (GRE, VXLAN, WireGuard, OpenVPN UDP).
- **BGP EVPN + VXLAN:** Modern datacenters replace flood-and-learn VXLAN with **MP-BGP EVPN** as the control plane, distributing MAC/IP bindings (`Type-2` routes) and suppressing ARP/BUM flooding.
- **Graceful Restart & BFD (Bidirectional Forwarding Detection):** OSPF/BGP default hold timers (40 s / 180 s) are too slow for HA. **BFD (RFC 5880)** detects link failures in < 50 ms and triggers immediate OSPF/BGP rerouting.

---

## 14. Practical Laboratories: VLAN-Aware Bridge + WireGuard Tunnel with Fault Injection

1. **Learning Objective:** Build a VLAN-aware Linux bridge (`br0`) connecting a namespace on VLAN 10, interconnect two namespaces via WireGuard, and inject `AllowedIPs` Cryptokey Routing faults.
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
