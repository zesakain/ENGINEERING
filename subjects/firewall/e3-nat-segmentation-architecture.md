# E3: NAT, Segmentation, IPv6 Firewalling, and Production Architecture

> **Module Metadata**  
> **Domain**: E — Linux Firewall and Packet Processing  
> **Prerequisites**: E1 (Netfilter & Conntrack), E2 (`nftables` & `iptables`)  
> **Target Systems**: Linux Kernel 5.15+ / 6.x; Debian 12/13, Ubuntu 22.04/24.04, RHEL 9 / Rocky Linux 9  
> **Status**: Complete

---

## 1. Introduction and Problem Definition

Understanding Netfilter hooks and `nftables` syntax is only half of firewall engineering. Production edge routers and multi-zone Linux gateways must solve four interconnected architectural problems:

1. **Address Translation & Port Forwarding (NAT)**: Translating private RFC 1918 addresses (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`) to public IPs, exposing DMZ services via DNAT, and handling internal clients reaching public VIPs (**hairpin NAT**).
2. **Multi-Network Segmentation**: Enforcing least-privilege traffic matrices across **WAN**, **DMZ**, **LAN**, and **MGMT** zones—including **egress filtering** to contain lateral movement and C2 exfiltration.
3. **Dual-Stack Correctness (IPv6 & ICMPv6)**: Blocking all ICMP on IPv6 breaks Neighbor Discovery Protocol (NDP) and Path MTU Discovery (PMTUD), silently blackholing connectivity.
4. **Operational Safety & Persistence**: Preventing remote management lock-out during live rule changes, and persisting policies cleanly across Debian/Ubuntu and RHEL-family distributions.

---

## 2. History and Terminology

- **SNAT (Source NAT)**: Rewrites the source IP (and optionally source port) of outbound packets in `POSTROUTING`. Used when the gateway has a **static** public IP.
- **MASQUERADE**: A specialized form of SNAT in `POSTROUTING` that dynamically reads the egress interface's primary IP address. Essential for DHCP/PPPoE WAN links; slightly higher CPU overhead than static SNAT, and flushes associated conntrack entries if the interface goes down.
- **DNAT (Destination NAT) / Port Forwarding**: Rewrites the destination IP (and/or port) in `PREROUTING` (for transit/inbound) or `OUTPUT` (for locally generated packets) *before* routing.
- **REDIRECT**: A special case of DNAT that rewrites the destination IP to the primary IP of the *incoming* interface (or `127.0.0.1` for `OUTPUT`), used for transparent proxies.
- **Hairpin NAT (NAT Reflection)**: Translating both destination (DNAT) and source (SNAT) when an internal LAN host accesses a DMZ/LAN server via the firewall's external WAN IP.
- **`fwmark` (Firewall Mark)**: A 32-bit integer (`skb->mark`) attached to a packet in memory (not on the wire) used by Linux policy routing (`ip rule add fwmark`) or Traffic Control (`tc`).
- **NDP (Neighbor Discovery Protocol)**: IPv6's replacement for ARP (RFC 4861), operating over ICMPv6 types 133–137.

---

## 3. Fundamentals

### 3.1 NAT Mechanics and Conntrack Coupling

NAT in Linux is **strictly stateful** and depends on `nf_conntrack`:
1. Only the **first packet** (`ct state new`) of a flow traverses the `nat` base chain (`dstnat` at `-100` in `PREROUTING`, `srcnat` at `100` in `POSTROUTING`).
2. `nf_nat` records the translation in the `nf_conn` tuple (original tuple vs. reply tuple).
3. All subsequent packets in both directions are automatically translated in `nf_conntrack` without re-evaluating the `nat` chain.
4. **Critical Rule**: In `filter` chains (`input`, `forward`), **DNAT has already occurred** (in `PREROUTING`), so `forward` rules match the **post-DNAT** internal destination IP and port! Conversely, **SNAT has not yet occurred** in `forward` (it happens later in `POSTROUTING`), so `forward` rules match the **pre-SNAT** internal source IP.

### 3.2 Hairpin NAT Explained

Suppose LAN client `10.10.20.50` connects to WAN VIP `203.0.113.10:443`, which is DNAT'd to DMZ/LAN server `10.10.20.10:443` (on the same subnet or behind the same router):
- Without Hairpin SNAT: Server `10.10.20.10` receives a packet from `10.10.20.50` and replies *directly* over L2 to `10.10.20.50` with source `10.10.20.10`. The client drops it because it expected a reply from `203.0.113.10`!
- **Fix**: Apply SNAT/Masquerade in `POSTROUTING` for traffic entering and leaving the internal/DMZ interface (`iifname "eth_lan" oifname "eth_lan" ip saddr 10.10.20.0/24 ip daddr 10.10.20.10 masquerade`), forcing the server's reply back through the firewall so `nf_conntrack` can un-NAT both addresses.

### 3.3 IPv6 & Mandatory ICMPv6 Rules

Unlike IPv4 (where ARP is L2 and non-routable), IPv6 relies on ICMPv6 for L2 address resolution and MTU discovery. Dropping these breaks IPv6 completely:

| ICMPv6 Type | Name | Scope / Purpose | Firewall Action |
| :--- | :--- | :--- | :--- |
| **1, 2, 3, 4** | Dest Unreach, **Packet Too Big (2)**, Time Exceeded, Param Problem | Global / PMTUD (RFC 4890) | **Accept** (`established,related` or explicit) |
| **128, 129** | Echo Request / Reply | Diagnostics | Rate-limit / Accept |
| **133, 134** | Router Solicitation (RS) / Advertisement (RA) | Link-local (`fe80::/10`, hop limit 255) | **Accept** on `input` |
| **135, 136** | Neighbor Solicitation (NS) / Advertisement (NA) | Link-local / `ff02::/16` (replaces ARP) | **Accept** on `input` |
| **137** | Redirect | Link-local | Drop (unless router redirect needed) |

*(Note: RFC 4890 recommends checking `ip6 hoplimit 255` for NDP types 133–136 to prevent off-link spoofing.)*

---

## 4. Architecture: Multi-Zone Segmentation & Traffic Matrix

Consider a standard 4-zone enterprise gateway:

```mermaid
flowchart LR
    WAN["WAN (eth0)<br/>203.0.113.10/29"] <--> FW(("Linux nftables<br/>Gateway"))
    FW <--> DMZ["DMZ (eth1)<br/>10.10.10.0/24<br/>Web: 10.10.10.10"]
    FW <--> LAN["LAN (eth2)<br/>10.10.20.0/24<br/>Workstations"]
    FW <--> MGMT["MGMT (eth3)<br/>10.10.99.0/24<br/>Bastion: 10.10.99.5"]
```

### Traffic Matrix

| Source Zone | Dest Zone | Allowed Services | NAT | Logging / Action |
| :--- | :--- | :--- | :--- | :--- |
| **WAN** | **DMZ** | `80/tcp`, `443/tcp` → `10.10.10.10` | DNAT `203.0.113.10` → `10.10.10.10` | Accept |
| **LAN** | **WAN** | `80/tcp`, `443/tcp`, `53/udp,tcp`, `123/udp` | SNAT `203.0.113.10` | Accept (egress policy) |
| **LAN** | **DMZ** | `80/tcp`, `443/tcp` (via VIP or direct) | Hairpin SNAT if via VIP | Accept |
| **MGMT** | **FW / DMZ / LAN** | `22/tcp` (SSH), `9100/tcp` (Prometheus) | None | Accept + Audit Log |
| **DMZ** | **LAN / MGMT** | **NONE** (except established replies) | None | **Drop + Rate-Limited Log** |
| **Any** | **Any** (default) | Everything else | None | **Drop + Rate-Limited Log** |

---

## 5. Internal Mechanisms

### 5.1 Interface Matching: `iif` vs. `iifname`
- `iif "eth0"` resolves the interface name to its kernel **`ifindex` integer** at rule-load time. It is $O(1)$ integer comparison, **but fails to load** if `eth0` does not exist yet at boot (e.g., PPPoE/WireGuard `wg0` or dynamic `veth`).
- `iifname "eth0"` performs a string comparison (supports wildcards like `"eth*"`) at runtime—works for dynamic interfaces that appear after `nftables.service` starts.

### 5.2 Packet Marking (`fwmark`) & Policy Routing
1. In `nftables`, attach a mark in `prerouting` (`mangle` priority `-150`) or `output` (`route` chain):
   ```nft
   ip saddr 10.10.20.0/24 tcp dport 443 meta mark set 0x10
   ```
2. Linux routing policy database (`ip rule`) selects an alternate routing table based on `fwmark`:
   ```bash
   ip rule add fwmark 0x10 table 100
   ip route add default via 198.51.100.1 dev eth0_isp2 table 100
   ```
3. For **local-out** traffic, the `nftables` chain *must* have `type route hook output priority mangle;` so the kernel re-runs `ip_route_output` after `meta mark set`.
4. To persist marks across replies/conntrack, save to `ct mark`: `ct mark set meta mark` and restore on reply `meta mark set ct mark`.

### 5.3 Rate Limiting & Logging
- **Rate Limiting**: `limit rate 10/second burst 20 packets` (token bucket) prevents log flooding or SYN/ICMP floods.
- **Per-IP Dynamic Metering**:
  ```nft
  add rule inet filter input tcp dport 22 ct state new meter ssh_limit { ip saddr limit rate 4/minute burst 6 packets } accept
  ```
- **Logging**: `log prefix "NFT-DROP-FWD: " level warn flags all` writes to `kmsg`/`journald`. For high-volume logging, use `log group 0` (`nfnetlink_log`) consumed by `ulogd2` in user space.

---

## 6. Dependencies

- **Kernel Modules**: `nf_nat`, `nft_nat`, `nft_masq`, `nft_redir`, `nft_limit`, `nft_log`, `nf_reject_ipv4/6`.
- **Kernel Sysctls**: `net.ipv4.ip_forward = 1`, `net.ipv6.conf.all.forwarding = 1` (note: enabling IPv6 forwarding disables SLAAC RA acceptance on interfaces unless `accept_ra = 2`).
- **Persistence Services**:
  - Debian/Ubuntu: `nftables.service` (`/etc/nftables.conf`), or `netfilter-persistent` + `iptables-persistent` (`/etc/iptables/rules.v4`, `/etc/iptables/rules.v6`).
  - RHEL 9 / Rocky 9: `firewalld.service` (default, wraps `nftables`) **OR** `nftables.service` (`/etc/sysconfig/nftables.conf`). Never enable both.

---

## 7. Command-Line Interface: `firewall-cmd` (13-Dimension Analysis)

1. **Binary identity**: `/usr/bin/firewall-cmd`, from the `firewalld` package (Python client talking over D-Bus to `firewalld`).
2. **Purpose & problem solved**: Manages dynamic, zone-based `nftables` policies on RHEL-family (and optionally Debian/Ubuntu) systems without dropping active connections on reload.
3. **Syntax grammar**: `firewall-cmd [--permanent] [--zone=<zone>] <ACTION>`
4. **Options & modifiers**: `--permanent` (writes `/etc/firewalld/zones/*.xml`; requires `--reload` to activate), `--runtime-to-permanent`, `--add-service=https`, `--add-port=8443/tcp`, `--add-rich-rule='...'`, `--add-masquerade`, `--add-forward-port=...`.
5. **Input**: CLI flags; `firewalld` reads `/etc/firewalld/firewalld.conf` and XML zone/service definitions.
6. **Output**: `stdout` (`success`, zone listings); errors to `stderr`.
7. **Side effects**: Without `--permanent`, modifies live `nftables` (`table inet firewalld`) immediately and is lost on reboot. With `--permanent`, modifies XML on disk only.
8. **Permissions**: `root` or PolicyKit (`polkit`) authorized user.
9. **Exit status**: `0` success; non-zero (e.g., `2` invalid option, `11` INVALID_ZONE, `254` not running).
10. **Verification**: `firewall-cmd --list-all --zone=public` and `sudo nft list table inet firewalld`.
11. **Error diagnosis**: `FirewallD is not running` → `systemctl status firewalld`; `ALREADY_ENABLED` → benign warning (exit 0).
12. **Discovery**: `man 1 firewall-cmd`, `man 5 firewalld.richlanguage`, `firewall-cmd --get-services`.
13. **Distribution/version notes**: Default on RHEL 8/9, Rocky, Fedora (uses `nftables` backend since RHEL 8). On Debian/Ubuntu, `ufw` or native `nftables.service` is more common.

---

## 8. Configuration Language: Complete Production `/etc/nftables.conf`

Below is a complete, validated `nftables.conf` implementing the Section 4 topology and traffic matrix (with IPv6 NDP, Hairpin NAT, and rate-limited logging):

```nft
#!/usr/sbin/nft -f
flush ruleset

define WAN_IF  = "eth0"
define DMZ_IF  = "eth1"
define LAN_IF  = "eth2"
define MGMT_IF = "eth3"

define WAN_IP  = 203.0.113.10
define DMZ_NET = 10.10.10.0/24
define LAN_NET = 10.10.20.0/24
define MGMT_NET = 10.10.99.0/24
define WEB_SRV = 10.10.10.10

table inet filter {
    chain input {
        type filter hook input priority filter; policy drop;

        iif "lo" accept
        ct state invalid drop
        ct state established,related accept

        # Mandatory IPv6 NDP & PMTUD (RFC 4890)
        ip6 nexthdr icmpv6 icmpv6 type { nd-router-solicit, nd-router-advert, nd-neighbor-solicit, nd-neighbor-advert } ip6 hoplimit 255 accept
        ip6 nexthdr icmpv6 icmpv6 type { destination-unreachable, packet-too-big, time-exceeded, parameter-problem } accept
        icmp type echo-request limit rate 5/second accept
        icmpv6 type echo-request limit rate 5/second accept

        # Management plane access (SSH only from MGMT zone)
        iifname $MGMT_IF ip saddr $MGMT_NET tcp dport 22 ct state new accept

        limit rate 10/minute burst 20 packets log prefix "NFT-DROP-IN: " level warn
        counter drop
    }

    chain forward {
        type filter hook forward priority filter; policy drop;

        ct state invalid drop
        ct state established,related accept

        # WAN/LAN -> DMZ Web Server (matches post-DNAT destination!)
        iifname { $WAN_IF, $LAN_IF } oifname $DMZ_IF ip daddr $WEB_SRV tcp dport { 80, 443 } ct state new accept

        # LAN -> WAN Egress Policy (least privilege)
        iifname $LAN_IF oifname $WAN_IF ip saddr $LAN_NET tcp dport { 80, 443 } ct state new accept
        iifname $LAN_IF oifname $WAN_IF ip saddr $LAN_NET meta l4proto { tcp, udp } th dport 53 ct state new accept
        iifname $LAN_IF oifname $WAN_IF ip saddr $LAN_NET udp dport 123 ct state new accept

        # MGMT -> DMZ/LAN Administration
        iifname $MGMT_IF oifname { $DMZ_IF, $LAN_IF } ip saddr $MGMT_NET tcp dport { 22, 9100 } ct state new accept

        limit rate 10/minute burst 20 packets log prefix "NFT-DROP-FWD: " level warn
        counter drop
    }

    chain output {
        type filter hook output priority filter; policy accept;
    }
}

table ip nat {
    chain prerouting {
        type nat hook prerouting priority dstnat; policy accept;
        # Port Forward WAN VIP -> DMZ Web Server (for both WAN and LAN hairpin)
        iifname { $WAN_IF, $LAN_IF } ip daddr $WAN_IP tcp dport { 80, 443 } dnat to $WEB_SRV
    }

    chain postrouting {
        type nat hook postrouting priority srcnat; policy accept;
        # WAN SNAT
        oifname $WAN_IF ip saddr { $LAN_NET, $DMZ_NET } snat to $WAN_IP
        # Hairpin NAT (LAN client -> DMZ via WAN VIP, or same-subnet reflection)
        iifname $LAN_IF oifname $DMZ_IF ip saddr $LAN_NET ip daddr $WEB_SRV snat to 10.10.10.1
    }
}
```

---

## 9. Installation and Implementation

### Persistence Across Distributions

| Distribution | Primary Method | Config Path | Enable & Reload |
| :--- | :--- | :--- | :--- |
| **Debian / Ubuntu** | `nftables.service` | `/etc/nftables.conf` | `systemctl enable --now nftables` / `nft -f /etc/nftables.conf` |
| **Debian / Ubuntu (iptables)** | `netfilter-persistent` | `/etc/iptables/rules.v4`, `rules.v6` | `netfilter-persistent save` |
| **RHEL 9 / Rocky 9** | `firewalld.service` (default) | `/etc/firewalld/zones/*.xml` | `firewall-cmd --reload` |
| **RHEL 9 (pure nft)** | `nftables.service` | `/etc/sysconfig/nftables.conf` | `systemctl disable --now firewalld && systemctl enable --now nftables` |

### Management-Plane Lock-In Prevention
When applying firewall changes over SSH:
1. Always validate first: `sudo nft -c -f /etc/nftables.conf`.
2. Schedule an automatic rollback **before** loading:
   ```bash
   sudo systemd-run --on-active=120s --unit=fw-rollback /bin/sh -c 'nft flush ruleset'
   sudo nft -f /etc/nftables.conf
   # Test new SSH session in another terminal! If working, cancel rollback:
   sudo systemctl stop fw-rollback.timer
   ```
3. Maintain out-of-band console access (IPMI/iLO/serial/libvirt `virsh console`).

---

## 10. Verification

1. **Validate syntax**: `sudo nft -c -f /etc/nftables.conf`.
2. **Verify NAT mappings**: `sudo conntrack -L -n` (shows `src=10.10.20.50 ... [ASSURED]` with translated reply tuple).
3. **Verify IPv6 NDP**: `ip -6 neigh show` (neighbors must reach `REACHABLE` state, not `FAILED`).
4. **Verify egress policy**: From LAN, `curl -I https://example.com` succeeds; `nc -zv 1.1.1.1 25` is dropped and logged (`journalctl -k | grep NFT-DROP-FWD`).

---

## 11. Troubleshooting

- **Symptom: Port forward (DNAT) configured, but packets never reach DMZ server**:
  - *Cause 1*: Missing `forward` rule allowing post-DNAT `ip daddr $WEB_SRV`.
  - *Cause 2*: DMZ server's default gateway is not the firewall (asymmetric return path).
- **Symptom: IPv6 `ping6` fails immediately after enabling `nftables` `policy drop`**:
  - *Cause*: ICMPv6 NDP (`nd-neighbor-solicit` / `nd-neighbor-advert`) was blocked. Check `ip -6 neigh show` for `INCOMPLETE`/`FAILED`.
- **Symptom: Hairpin NAT fails (LAN client times out hitting WAN VIP)**:
  - *Cause*: DNAT ran in `prerouting`, but missing `postrouting` SNAT allowed the server to reply directly to the LAN client's private IP.

---

## 12. Security

- **Rule Ordering**: Always place (1) `iif "lo" accept`, (2) `ct state invalid drop`, (3) `ct state established,related accept`, (4) ICMPv6 NDP, (5) explicit `new` service rules, (6) rate-limited `log`, (7) `drop`. Putting `established,related` first ensures 99%+ of packets hit a single rule.
- **Anti-Spoofing (uRPF / Ingress Filtering)**: Enable `net.ipv4.conf.all.rp_filter = 1` (strict mode) on single-homed interfaces or `2` (loose mode) on multi-homed routers, and drop bogons/RFC 1918 arriving on `WAN_IF`.
- **Egress Filtering**: Restrict `LAN -> WAN` to required ports (`80`, `443`, `53`, `123`) rather than `accept all` to block unauthorized outbound protocols and malware C2.

---

## 13. Advanced Engineering

- **ECMP / Multi-WAN Failover**: Combine `fwmark` + `ct mark` + `ip rule` with health-checked routing tables so returning packets always exit the same WAN interface they entered (preventing asymmetric NAT).
- **Large-Scale NAT (CGNAT)**: Use `snat to 203.0.113.0/24 persistent` or `random` port allocation, and tune `nf_conntrack_max` and port ranges (`net.ipv4.ip_local_port_range`).

---

## 14. Laboratory: Multi-Zone WAN/DMZ/LAN Router with NAT & IPv6 NDP

1. **Learning objective**: Implement and verify a 3-zone (`WAN`, `DMZ`, `LAN`) `nftables` router with SNAT, DNAT, Hairpin NAT, and IPv6 NDP, then diagnose injected faults.
2. **Required knowledge**: E1, E2, `ip netns`, `nft`.
3. **Required environment**: Linux host with `iproute2`, `nftables`, `conntrack-tools`, `curl`, `python3`.
4. **Topology**:
   ```
   [ns_wan: 203.0.113.2/24] <--- veth_w --- [ns_fw: WAN .10, DMZ 10.10.10.1, LAN 10.10.20.1] ---> [ns_dmz: 10.10.10.10]
                                                               |
                                                               +---> [ns_lan: 10.10.20.50]
   ```
5. **Addressing**: `ns_wan` (`203.0.113.2/24`), `ns_fw` (`203.0.113.10/24`, `10.10.10.1/24`, `10.10.20.1/24`), `ns_dmz` (`10.10.10.10/24`), `ns_lan` (`10.10.20.50/24`).
6. **Initial conditions**: `ip_forward=1` in `ns_fw`, HTTP server running on `ns_dmz:80`.
7. **Tasks**:
   - Build the 4 namespaces and `veth` links.
   - Load the Section 8 `nftables` policy inside `ns_fw`.
   - Test `ns_wan` → `http://203.0.113.10` (DNAT) and `ns_lan` → `http://203.0.113.10` (Hairpin NAT).
8. **Expected behavior**: Both `curl` requests return HTTP 200; `ns_lan` → `ns_wan:25` is dropped and logged.
9. **Verification**: `ip netns exec ns_fw conntrack -L` shows SNAT and DNAT tuples; `nft list ruleset` shows non-zero packet counters.
10. **Fault Injection**:
    - **Fault A (Broken Hairpin)**: Delete the hairpin `snat` rule in `postrouting` and test `ns_lan` → `203.0.113.10`. Observe timeout.
    - **Fault B (Broken IPv6 NDP)**: Assign `fd00:10::1/64` and `fd00:10::10/64`, remove the `nd-neighbor-solicit` rule from `input`, flush `ip -6 neigh`, and observe `ping6` failing.
    - **Fault C (Wrong Forward Rule)**: Change the `forward` rule from `ip daddr $WEB_SRV` to `ip daddr $WAN_IP`. Observe DNAT traffic failing because `forward` sees the post-DNAT IP!
11. **Troubleshooting guide**: Use `nft monitor trace`, `conntrack -L`, and `tcpdump` on `veth_dmz`.
12. **Cleanup**: `for ns in ns_wan ns_fw ns_dmz ns_lan; do ip netns del $ns; done`.
13. **Further experiments**: Implement `fwmark` policy routing splitting HTTP (`0x10`) and SSH (`0x20`) across two WAN links.

---

## 15. Assessment

- **Level 1**: Distinguish SNAT, MASQUERADE, DNAT, and REDIRECT, and state which Netfilter hook each uses.
- **Level 2**: Explain why an `nftables` `forward` rule filtering a port-forwarded service must match the internal DMZ IP rather than the external WAN VIP.
- **Level 3**: Write an `nftables` `input` rule allowing mandatory IPv6 Neighbor Discovery (RFC 4890) with `hoplimit 255`.
- **Level 4**: Diagnose why a LAN client connecting to a WAN VIP that DNATs to a LAN server hangs on SYN-ACK, and write the exact `postrouting` rule to fix it.
- **Level 5**: Given a 4-zone enterprise network diagram (WAN/DMZ/LAN/MGMT) and a zero-trust egress requirement, author a complete, atomic `/etc/nftables.conf` with management-plane lock-in protection and rate-limited logging.

---

## 16. References

1. RFC 4861 — *Neighbor Discovery for IP version 6 (IPv6)*
2. RFC 4890 — *Recommendations for Filtering ICMPv6 Messages in Firewalls*
3. Netfilter Project — *nftables NAT & Sets Documentation*: https://wiki.nftables.org/
4. `nft(8)`, `conntrack(8)`, `ip-rule(8)`, `firewall-cmd(1)` Linux Manuals
5. Red Hat Enterprise Linux 9 — *Securing Networks: Using and Configuring firewalld*
6. Debian Administrator's Handbook — *Network Security and Firewalls*
