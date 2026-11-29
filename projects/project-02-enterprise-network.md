# Project 02: Enterprise Network Infrastructure

**Stage**: Stage 3 — Network Engineering & Packet Processing  
**Prerequisites**: `D1`–`D5`, `E1`–`E3`, Project 01  
**Target Competency Levels**: Levels 2–4 (Packet Tracing, Firewalling, & Routing Design)

---

## 1. Requirements

### 1.1 Functional Requirements
- **FR-1 (IPAM & VLSM Addressing)**: Given a `/22` private allocation (`10.20.0.0/22`), design a non-overlapping VLSM addressing plan for:
  - `VLAN 10 — MGMT` (up to 60 hosts)
  - `VLAN 20 — CORP-LAN` (up to 250 hosts)
  - `VLAN 30 — DMZ-PUBLIC` (up to 30 hosts)
  - `VLAN 40 — DATA-TIER` (up to 60 hosts)
  - `WG-TUNNEL` (point-to-multipoint WireGuard VPN, `/24` or `/28`)
  - Reserve remaining space for future growth.
- **FR-2 (Linux Router & 802.1Q VLAN Trunking)**: Configure a dual-homed Linux gateway (`gw-edge-01`) with an external WAN interface (`eth0`, DHCP or static upstream) and an internal 802.1Q trunk (`eth1`) carrying VLANs 10, 20, 30, and 40 via `systemd-networkd` or `NetworkManager` (`nmcli`).
- **FR-3 (Routing & Kernel Forwarding)**: Enable IPv4 forwarding (`net.ipv4.ip_forward=1`), disable ICMP redirects, and configure deterministic policy/static routing across all VLANs and the VPN tunnel.
- **FR-4 (Stateful `nftables` Firewall & NAT)**:
  - Default-drop `input` and `forward` chains.
  - Allow `established,related` return traffic; drop `invalid` conntrack states.
  - Perform **SNAT/Masquerade** on outbound WAN traffic from `VLAN 20` and `WG-TUNNEL`.
  - Perform **DNAT** (port forwarding) from WAN TCP/443 to a DMZ web host in `VLAN 30`.
  - Enforce strict inter-VLAN segmentation:
    - `VLAN 20 (CORP)` $\rightarrow$ `VLAN 30 (DMZ)`: TCP 80/443 only.
    - `VLAN 20 (CORP)` $\rightarrow$ `VLAN 10 (MGMT)`: SSH (22) from designated admin jump host only.
    - `VLAN 30 (DMZ)` $\rightarrow$ `VLAN 40 (DATA)`: TCP 5432/3306 only (explicitly block DMZ $\rightarrow$ CORP and DMZ $\rightarrow$ MGMT).
- **FR-5 (Encrypted Remote Access VPN)**: Deploy a WireGuard (`wg0`) tunnel on `gw-edge-01` (UDP/51820) allowing a remote road-warrior client to reach `VLAN 10 (MGMT)` and `VLAN 20 (CORP)` with firewall-enforced access control.

### 1.2 Non-Functional Requirements
- **NFR-1 (Determinism)**: All `nftables` ruleset changes must be atomic (`nft -f /etc/nftables.conf` with `flush ruleset`).
- **NFR-2 (Observability)**: Dropped packets violating inter-VLAN policy must be rate-limit logged (`limit rate 5/minute`) with identifiable prefixes (`NFT-DROP-FWD: `) to `journald`/`syslog`.
- **NFR-3 (Persistence)**: All VLAN interfaces, sysctls, WireGuard tunnels, and `nftables` rules must persist cleanly across reboots.

---

## 2. Constraints

- **Firewall Engine**: Must use native `nftables` (`/etc/nftables.conf` or `/etc/nftables/main.nft`)—legacy `iptables` or `ufw`/`firewalld` wrappers are not permitted for the core router.
- **No Permissive Bypasses**: `accept` default policies on `forward` or `input`, or `masquerade` without `oifname` scoping, are automatic fails.
- **MTU Discipline**: WireGuard interface MTU must be explicitly tuned (`1420` bytes over 1500-byte Ethernet) to prevent silent fragmentation blackholes.

---

## 3. Architecture

### 3.1 VLSM Addressing Plan (`10.20.0.0/22`)

| Segment | VLAN ID | Subnet / Mask | Usable Host Range | Gateway IP | Purpose |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **CORP-LAN** | 20 | `10.20.0.0/24` | `.1` – `.254` (254) | `10.20.0.1` | Corporate workstations |
| **MGMT** | 10 | `10.20.1.0/26` | `.1` – `.62` (62) | `10.20.1.1` | Out-of-band / SSH / monitoring |
| **DATA-TIER** | 40 | `10.20.1.64/26` | `.65` – `.126` (62) | `10.20.1.65` | Databases & internal state |
| **DMZ-PUBLIC** | 30 | `10.20.1.128/27` | `.129` – `.158` (30) | `10.20.1.129` | Public-facing proxies/services |
| **WG-TUNNEL** | — | `10.20.1.160/28` | `.161` – `.174` (14) | `10.20.1.161` | WireGuard VPN peers |
| **Reserved** | — | `10.20.2.0/23` + `.1.176/28` | — | — | Future expansion |

### 3.2 Network Topology

```mermaid
flowchart LR
    WAN["WAN / Upstream ISP<br/>(eth0)"] <-->|"SNAT + DNAT (TCP/443)<br/>UDP/51820 (WG)"| GW["gw-edge-01<br/>Linux Router + nftables"]
    CLIENT["Remote Admin<br/>WireGuard Client"] <==>|"Encrypted Tunnel<br/>10.20.1.162/32"| GW

    subgraph TRUNK["eth1 (802.1Q Trunk)"]
        GW --- V10["VLAN 10: MGMT<br/>10.20.1.0/26"]
        GW --- V20["VLAN 20: CORP<br/>10.20.0.0/24"]
        GW --- V30["VLAN 30: DMZ<br/>10.20.1.128/27"]
        GW --- V40["VLAN 40: DATA<br/>10.20.1.64/26"]
    end
```

---

## 4. Dependency Analysis

| Component | Upstream Dependencies | Downstream Dependents | Failure Impact |
| :--- | :--- | :--- | :--- |
| **802.1Q Kernel Module (`8021q`)** | `eth1` physical/virtio link | `eth1.10`, `eth1.20`, `eth1.30`, `eth1.40` | Total loss of internal L2/L3 connectivity |
| **Sysctl (`ip_forward=1`)** | `/etc/sysctl.d/99-router.conf` | All inter-VLAN & WAN routing | Router drops transit packets silently before `forward` hook |
| **`nftables.service`** | `network-pre.target` | SNAT, DNAT, inter-VLAN isolation | Security exposure (if unconfigured) or total traffic drop |
| **WireGuard (`wg0`)** | `eth0` WAN IP, UDP/51820 `input` rule, keys | Remote admin access to `VLAN 10` | Remote management outage |

---

## 5. Implementation Guidelines

### 5.1 Kernel Forwarding & Hardening (`/etc/sysctl.d/99-router.conf`)
```ini
net.ipv4.ip_forward = 1
net.ipv4.conf.all.rp_filter = 1
net.ipv4.conf.default.rp_filter = 1
net.ipv4.conf.all.accept_redirects = 0
net.ipv4.conf.all.send_redirects = 0
net.ipv4.conf.all.log_martians = 1
```
Apply immediately: `sysctl --system`.

### 5.2 VLAN Interfaces
- **Debian/Ubuntu (`systemd-networkd`)**: Define `/etc/systemd/network/10-eth1.network` (`VLAN=eth1.10`, `VLAN=eth1.20`, etc.), `.netdev` files (`Kind=vlan`, `Id=10`), and per-VLAN `.network` files with static gateway IPs.
- **RHEL/Rocky (`NetworkManager`)**:
  ```bash
  nmcli con add type vlan con-name vlan10 dev eth1 id 10 ipv4.addresses 10.20.1.1/26 ipv4.method manual
  ```
  Repeat for VLANs 20, 30, and 40.

### 5.3 WireGuard (`wg0`)
Generate keys with `umask 077`:
```bash
wg genkey | tee /etc/wireguard/server.key | wg pubkey > /etc/wireguard/server.pub
```
Configure `/etc/wireguard/wg0.conf`:
```ini
[Interface]
Address = 10.20.1.161/28
ListenPort = 51820
PrivateKey = <server_private_key>
MTU = 1420

[Peer]
PublicKey = <client_public_key>
AllowedIPs = 10.20.1.162/32
```
Enable: `systemctl enable --now wg-quick@wg0`.

### 5.4 `nftables` Ruleset (`/etc/nftables.conf`)
- **Debian/Ubuntu**: `/etc/nftables.conf` (`systemctl enable --now nftables`)
- **RHEL/Rocky**: `/etc/sysconfig/nftables.conf` (includes `/etc/nftables/*.nft`)

Core structure:
```nft
#!/usr/sbin/nft -f
flush ruleset

table inet filter {
    chain input {
        type filter hook input priority filter; policy drop;
        iifname "lo" accept
        ct state established,related accept
        ct state invalid drop
        icmp type echo-request limit rate 5/second accept
        udp dport 51820 accept
        iifname { "eth1.10", "wg0" } tcp dport 22 accept
        limit rate 5/minute log prefix "NFT-DROP-IN: "
    }

    chain forward {
        type filter hook forward priority filter; policy drop;
        ct state established,related accept
        ct state invalid drop

        # WAN outbound SNAT clients
        iifname { "eth1.20", "wg0" } oifname "eth0" accept

        # DNAT inbound to DMZ web server
        iifname "eth0" oifname "eth1.30" ip daddr 10.20.1.130 tcp dport 443 accept

        # Inter-VLAN segmentation
        iifname "eth1.20" oifname "eth1.30" tcp dport { 80, 443 } accept
        iifname "eth1.30" oifname "eth1.40" tcp dport { 5432, 3306 } accept
        iifname "wg0" oifname { "eth1.10", "eth1.20" } accept

        limit rate 5/minute log prefix "NFT-DROP-FWD: "
    }
}

table ip nat {
    chain prerouting {
        type nat hook prerouting priority dstnat; policy accept;
        iifname "eth0" tcp dport 443 dnat to 10.20.1.130:443
    }
    chain postrouting {
        type nat hook postrouting priority srcnat; policy accept;
        oifname "eth0" ip saddr { 10.20.0.0/24, 10.20.1.160/28 } masquerade
    }
}
```
Validate syntax before loading: `nft -c -f /etc/nftables.conf`.

---

## 6. Security Design

- **Zone Isolation**: DMZ (`VLAN 30`) cannot initiate connections to `MGMT` (`VLAN 10`) or `CORP` (`VLAN 20`), limiting lateral movement if a public-facing service is compromised.
- **Anti-Spoofing**: Strict `rp_filter=1` on all interfaces drops packets arriving on an interface that does not match the best reverse-path route.
- **Private Key Protection**: `/etc/wireguard/server.key` must be owned by `root:root` with mode `0600`.
- **Conntrack Hygiene**: Dropping `ct state invalid` prevents malformed or out-of-window TCP packets from bypassing stateful rules.

---

## 7. Verification Plan

| Test ID | Target | Command / Method | Expected Pass Criteria |
| :--- | :--- | :--- | :--- |
| **V-01** | VLSM & VLANs | `ip -br addr` and `ip -d link show eth1.10` | All 4 VLAN subinterfaces `UP` with exact 802.1Q IDs and VLSM IPs |
| **V-02** | Routing Table | `ip route show` | Connected routes for all 4 VLANs + `wg0` + default via `eth0` |
| **V-03** | SNAT & Conntrack | Curl from `VLAN 20` host; run `conntrack -L` on `gw-edge-01` | Shows translated `src=<WAN_IP>` in `postrouting` |
| **V-04** | DNAT | Curl `https://<WAN_IP>` from external host + `tcpdump -i eth1.30 host 10.20.1.130 and port 443` | SYN arrives at `10.20.1.130:443` |
| **V-05** | Segmentation Negative | Attempt `nc -zv 10.20.1.10 22` from `VLAN 30` (DMZ) | Times out; `journalctl -k \| grep NFT-DROP-FWD` logs the drop |
| **V-06** | WireGuard Tunnel | `wg show` on `gw-edge-01` + `ping 10.20.1.1` from remote client | Handshake timestamp recent; bidirectional transfer bytes increment |

---

## 8. Failure Testing

### Fault 1: Asymmetric Routing / `rp_filter` Drop
- **Injection**: Add a secondary path or misconfigured static route on a VLAN host so packets arrive on `eth1.20` with a source IP belonging to `VLAN 40`.
- **Diagnostic**: `nstat -az TcpExt*` / `sysctl net.ipv4.conf.all.log_martians=1` -> `journalctl -k` shows `martian source` -> trace with `ip route get <src_ip> from <dst_ip> iif eth1.20`.

### Fault 2: Missing `postrouting` Masquerade Scope
- **Injection**: Remove `10.20.1.160/28` from the `masquerade` rule.
- **Diagnostic**: `tcpdump -i eth0 icmp` on `gw-edge-01` shows packets leaving `eth0` with un-natted RFC1918 source `10.20.1.162` and no replies returning.

### Fault 3: WireGuard MTU Blackhole
- **Injection**: Set `MTU = 1500` on `wg0` over a 1500-byte WAN link and transfer a large payload (`ssh` or `curl`).
- **Diagnostic**: Small `ping` succeeds, large TCP transfers stall after handshake -> `ping -M do -s 1400 10.20.1.1` fails -> fix `MTU = 1420`.

---

## 9. Documentation Requirements

1. **VLSM IPAM Table**: Complete subnet allocation, broadcast addresses, and reserved blocks.
2. **Firewall Policy Matrix**: Source zone, destination zone, protocol/port, NAT behavior, and justification.
3. **Packet Trace Walkthrough**: Written trace of a packet from `WAN` $\rightarrow$ `DNAT` $\rightarrow$ `eth1.30` $\rightarrow$ `eth1.40` (DB), naming every Netfilter hook traversed.

---

## 10. Evaluation Criteria

| Criterion | Weight | Assessment Level | Pass Standard |
| :--- | :--- | :--- | :--- |
| VLSM Design & 802.1Q VLAN Configuration | 25% | Level 2–3 | Zero overlapping subnets; persistent VLANs on both `ip addr` and reboot |
| `nftables` Segmentation, SNAT, & DNAT | 30% | Level 3–4 | Default-drop policy, working SNAT/DNAT, verified negative tests with log entries |
| WireGuard VPN & MTU Tuning | 20% | Level 3 | Active handshake, scoped firewall access, `MTU = 1420` |
| Verification & Packet Capture Evidence | 15% | Level 3 | `tcpdump` and `conntrack -L` outputs proving translation and drops |
| Fault Injection & Root-Cause Analysis | 10% | Level 3–4 | Accurate diagnosis of martian/NAT/MTU faults without disabling firewall |
