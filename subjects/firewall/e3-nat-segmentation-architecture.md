# E3: NAT, Segmentation, IPv6 Firewalling, and Production Architecture

> **Module Metadata**  
> **Domain**: E — Linux Firewall and Packet Processing  
> **Prerequisites**: E1 (Netfilter & Conntrack), E2 (`nftables` & `iptables`)  
> **Target Systems**: Linux Kernel 5.15+ / 6.x; Debian 12/13, Ubuntu 22.04/24.04, RHEL 9 / Rocky Linux 9  
> **Status**: Complete

---

## 1. Introduction and Problem Definition

Understanding Netfilter hooks (E1) and `nftables` syntax (E2) is only half of firewall engineering. Production Linux edge routers and multi-zone gateways must solve four interconnected architectural problems simultaneously:

1. **Address Translation & Port Forwarding (NAT)**: Private RFC 1918 networks (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`) cannot be routed on the public internet, and inbound DMZ services must be exposed behind public Virtual IPs (VIPs). When internal clients reach those same public VIPs, naive DNAT breaks unless **Hairpin NAT** is engineered correctly.
2. **Multi-Zone Segmentation & Egress Filtering**: A compromised DMZ web server must never be allowed to pivot into the internal LAN or Management (MGMT) plane. Furthermore, permitting unrestricted outbound (`LAN -> WAN`) traffic allows malware to establish Command-and-Control (C2) channels or exfiltrate data over arbitrary ports.
3. **Dual-Stack Correctness (IPv6 & ICMPv6)**: In IPv4, ARP operates at Layer 2 and is unaffected by IP firewalls. In IPv6, Neighbor Discovery Protocol (NDP) and Path MTU Discovery (PMTUD) run **inside ICMPv6**. A naive `policy drop` that blocks all ICMPv6 silently blackholes IPv6 connectivity.
4. **Operational Safety & Persistence**: A single syntax error or misordered rule applied over SSH can sever management access to a remote gateway, and distribution differences (`nftables.service` vs. `firewalld.service`) must be respected so policies survive reboots cleanly.

---

## 2. History and Terminology

- **SNAT (Source NAT)**: Rewrites the **source IP** (and optionally source port) of outbound packets in `POSTROUTING` (`priority srcnat` = `100`). Used when the gateway has a **static** public IP address.
- **MASQUERADE**: A dynamic specialization of SNAT in `POSTROUTING` that reads the egress interface's primary IP address at packet time. Essential for DHCP or PPPoE WAN links whose IP can change; incurs slightly higher CPU overhead than static `snat` and flushes associated `nf_conntrack` entries if the interface goes down.
- **DNAT (Destination NAT) / Port Forwarding**: Rewrites the **destination IP** (and/or destination port) in `PREROUTING` (`priority dstnat` = `-100`) for transit/inbound traffic, or `OUTPUT` for locally generated traffic, *before* the routing decision.
- **REDIRECT**: A special case of DNAT that rewrites the destination IP to the primary IP of the *incoming* interface (or `127.0.0.1` in `OUTPUT`), commonly used for transparent proxies (e.g., Squid or Envoy).
- **Hairpin NAT (NAT Reflection)**: Applying both DNAT (`prerouting`) and SNAT (`postrouting`) when an internal LAN host accesses a DMZ or LAN server via the firewall's external WAN VIP.
- **`fwmark` (Firewall Mark)**: A 32-bit kernel-memory integer (`skb->mark`, never transmitted on the wire) used to couple `nftables` classification with Linux policy routing (`ip rule add fwmark`) or Traffic Control (`tc`).
- **NDP (Neighbor Discovery Protocol)**: IPv6's replacement for ARP and ICMP Router Discovery (RFC 4861), carried over ICMPv6 types 133–137.

---

## 3. Fundamentals

### 3.1 NAT Mechanics and `nf_conntrack` Coupling

Linux NAT is **strictly stateful** and cannot function without `nf_conntrack`:

1. **First Packet Only (`ct state new`)**: Only the initial packet of a flow traverses the `nat` base chain (`dstnat` at `-100` in `prerouting`, or `srcnat` at `100` in `postrouting`).
2. **Tuple Rewriting in `nf_conn`**: `nf_nat` records the translation by modifying the **reply tuple** inside the flow's `struct nf_conn` entry.
   - Example (SNAT): Client `10.10.20.50:51234` → `1.1.1.1:443` is SNAT'd to `203.0.113.10`.
   - Original tuple: `src=10.10.20.50 dst=1.1.1.1 sport=51234 dport=443`
   - Reply tuple: `src=1.1.1.1 dst=203.0.113.10 sport=443 dport=51234`
3. **Automatic Reverse Translation**: Every subsequent packet in *either* direction matches the `nf_conntrack` hash table at `-200` and is translated automatically without ever re-entering the `nat` chain.
4. **Critical `filter` Matching Rule**:
   - Because **DNAT** runs in `PRE_ROUTING` (`-100`) *before* `FORWARD` (`0`), `forward` rules **always see the post-DNAT internal destination IP** (e.g., `10.10.10.10`, *not* `203.0.113.10`).
   - Because **SNAT** runs in `POST_ROUTING` (`+100`) *after* `FORWARD` (`0`), `forward` rules **always see the pre-SNAT internal source IP** (e.g., `10.10.20.50`).

### 3.2 Hairpin NAT Explained

Suppose LAN client `10.10.20.50` connects to public WAN VIP `203.0.113.10:443`, which is DNAT'd to DMZ/LAN server `10.10.10.10:443`:

- **Without Hairpin SNAT (Broken)**:
  1. `10.10.20.50` sends `SYN` to `203.0.113.10:443`.
  2. Firewall DNATs destination to `10.10.10.10:443` (source remains `10.10.20.50`).
  3. If `10.10.10.10` is on the *same* subnet (or routes directly to `10.10.20.50` bypassing the firewall), the server replies `SYN-ACK` with source `10.10.10.10` directly to `10.10.20.50`.
  4. The client drops the `SYN-ACK` because it opened a socket to `203.0.113.10`, not `10.10.10.10`!
- **With Hairpin SNAT (Fixed)**:
  - Add an SNAT rule in `postrouting` rewriting the source IP to the firewall's DMZ/LAN interface IP (`10.10.10.1`) for traffic hairpinning back out. The server replies to `10.10.10.1`, forcing the `SYN-ACK` back through the firewall so `nf_conntrack` un-NATs both addresses cleanly.

### 3.3 IPv6 & Mandatory ICMPv6 Rules (RFC 4890)

Blocking all ICMPv6 breaks IPv6 at Layer 2 and Layer 3. Firewalls **must** permit specific ICMPv6 types:

| ICMPv6 Type | Name | Scope / Purpose | Firewall Action |
| :--- | :--- | :--- | :--- |
| **1, 2, 3, 4** | Dest Unreach, **Packet Too Big (2)**, Time Exceeded, Param Problem | Global / PMTUD (RFC 4890) | **Accept** (`established,related` + explicit) |
| **128, 129** | Echo Request / Reply | Diagnostics (`ping6`) | Rate-limit / Accept |
| **133, 134** | Router Solicitation (RS) / Advertisement (RA) | Link-local (`fe80::/10`, `hoplimit 255`) | **Accept** on `input` |
| **135, 136** | Neighbor Solicitation (NS) / Advertisement (NA) | Link-local / `ff02::/16` (replaces ARP) | **Accept** on `input` |
| **137** | Redirect | Link-local | **Drop** (unless router redirect needed) |

*(Security check: RFC 4890 mandates `ip6 hoplimit 255` on NDP types 133–136. Because routers decrement Hop Limit by 1 on every L3 hop, a Hop Limit of `255` proves the packet originated on the local link and was not spoofed from off-link.)*

---

## 4. Architecture: Multi-Zone Segmentation & Traffic Matrix

Consider a 4-zone enterprise Linux gateway:

```mermaid
flowchart LR
    WAN["WAN (eth0)<br/>203.0.113.10/29"] <--> FW(("Linux nftables<br/>Gateway"))
    FW <--> DMZ["DMZ (eth1)<br/>10.10.10.0/24<br/>Web: 10.10.10.10"]
    FW <--> LAN["LAN (eth2)<br/>10.10.20.0/24<br/>Workstations"]
    FW <--> MGMT["MGMT (eth3)<br/>10.10.99.0/24<br/>Bastion: 10.10.99.5"]
```

### Zone Traffic Matrix

| Source Zone | Dest Zone | Allowed Services | NAT | Action & Security Rationale |
| :--- | :--- | :--- | :--- | :--- |
| **WAN** | **DMZ** | `80/tcp`, `443/tcp` → `10.10.10.10` | DNAT `203.0.113.10` → `10.10.10.10` | Accept (public web ingress) |
| **LAN** | **WAN** | `80/tcp`, `443/tcp`, `53/udp,tcp`, `123/udp` | SNAT `203.0.113.10` | Accept (least-privilege egress blocks C2/SMTP spam) |
| **LAN** | **DMZ** | `80/tcp`, `443/tcp` | Hairpin SNAT if via VIP | Accept |
| **MGMT** | **FW / DMZ / LAN** | `22/tcp` (SSH), `9100/tcp` (Metrics) | None | Accept + Audit |
| **DMZ** | **LAN / MGMT** | **NONE** (established replies only) | None | **Drop + Rate-Limited Log** (prevents lateral movement) |
| **Any** | **Any** (default) | Everything else | None | **Drop + Rate-Limited Log** |

---

## 5. Internal Mechanisms

### 5.1 Interface Matching: `iif` vs. `iifname`
- **`iif "eth0"`**: Resolves `"eth0"` to its numeric kernel `ifindex` at rule-load time. Execution is an $O(1)$ integer comparison, **but `nft -f` will fail to load at boot** if the interface does not yet exist (e.g., WireGuard `wg0`, PPPoE `ppp0`, or dynamic `veth`).
- **`iifname "eth0"`**: Performs a string comparison at runtime (and supports wildcards like `"eth*"` or `"wg*"`). Safe for dynamic interfaces and recommended in zone-based templates.

### 5.2 Packet Marking (`fwmark`) & Policy Routing
1. Mark packets in `prerouting` (`priority mangle` = `-150`) or `output` (`type route hook output priority mangle`):
   ```nft
   ip saddr 10.10.20.0/24 tcp dport 443 meta mark set 0x10
   ```
2. Route marked packets via an alternate FIB table (`ip rule`):
   ```bash
   ip rule add fwmark 0x10 table 100
   ip route add default via 198.51.100.1 dev eth0_isp2 table 100
   ```
3. For **locally generated** packets (`output`), the chain **must** have `type route` so the kernel re-runs `ip_route_output` after `meta mark set`.
4. Persist marks across bidirectional flows via `ct mark`: `ct mark set meta mark` on outbound, `meta mark set ct mark` on reply.

### 5.3 Rate Limiting, Per-IP Metering, and Logging
- **Token-bucket rate limit**: `limit rate 10/minute burst 20 packets log prefix "NFT-DROP-FWD: " level warn` prevents attackers from filling `/var/log/kern.log` via log-flood DoS.
- **Per-IP Dynamic Metering**:
  ```nft
  tcp dport 22 ct state new meter ssh_limit { ip saddr limit rate 4/minute burst 6 packets } accept
  ```
- **High-volume logging**: Use `log group 0` (`nfnetlink_log`) consumed by `ulogd2` in user space instead of synchronous `kmsg` ring-buffer writes.

---

## 6. Dependencies

- **Kernel Modules**: `nf_nat`, `nft_nat`, `nft_masq`, `nft_redir`, `nft_limit`, `nft_log`, `nf_reject_ipv4`, `nf_reject_ipv6`.
- **Kernel Sysctls**: `net.ipv4.ip_forward = 1`, `net.ipv6.conf.all.forwarding = 1`.
  - *IPv6 Pitfall*: Enabling `net.ipv6.conf.all.forwarding = 1` causes the kernel to **stop accepting Router Advertisements (SLAAC)** on WAN interfaces unless `net.ipv6.conf.<wan>.accept_ra = 2` is explicitly set!
- **Persistence Services**:
  - Debian/Ubuntu: `nftables.service` (`/etc/nftables.conf`), or `netfilter-persistent` (`/etc/iptables/rules.v4`).
  - RHEL 9 / Rocky 9: `firewalld.service` (default, manages `table inet firewalld`) **OR** `nftables.service` (`/etc/sysconfig/nftables.conf`). Never enable both.

---

## 7. Command-Line Interface: `firewall-cmd`

### 7.1 13-Dimension Quick Reference (`firewall-cmd`)

1. **Binary identity**: `/usr/bin/firewall-cmd`, from `firewalld` (Python client talking over D-Bus to `firewalld`).
2. **Purpose & problem solved**: Manages dynamic, zone-based `nftables` policies on RHEL-family (and optionally Debian/Ubuntu) systems without dropping active connections on reload.
3. **Syntax grammar**: `firewall-cmd [--permanent] [--zone=<zone>] <ACTION>`
4. **Options & modifiers**: `--permanent`, `--reload`, `--runtime-to-permanent`, `--add-service=<svc>`, `--add-port=<port/proto>`, `--add-rich-rule='<rule>'`, `--add-masquerade`, `--add-forward-port=<spec>`.
5. **Input**: CLI flags; `firewalld` reads `/etc/firewalld/firewalld.conf` and XML zone/service definitions.
6. **Output**: `stdout` (`success`, zone listings); errors to `stderr`.
7. **Side effects**: Without `--permanent`, mutates live `table inet firewalld` immediately (lost on reboot). With `--permanent`, writes XML on disk only (inactive until `--reload`).
8. **Permissions**: `root` or PolicyKit (`polkit`) authorized user.
9. **Exit status**: `0` success; non-zero (`2` invalid option, `11` `INVALID_ZONE`, `254` daemon not running).
10. **Verification**: `firewall-cmd --list-all --zone=public` and `sudo nft list table inet firewalld`.
11. **Error diagnosis**: `FirewallD is not running` → `systemctl status firewalld`; `ALREADY_ENABLED` → benign warning.
12. **Discovery**: `man 1 firewall-cmd`, `man 5 firewalld.richlanguage`, `firewall-cmd --get-services`.
13. **Distribution/version notes**: Default on RHEL 8/9, Rocky, Fedora (uses `nftables` backend since RHEL 8).

### 7.2 Full 10-Part Command Pedagogy (`firewall-cmd`)

#### A. Problem & Motivation
On enterprise RHEL/Fedora hosts with dynamic interfaces (VPNs, VMs, NetworkManager profiles), editing raw `/etc/nftables.conf` by hand for every temporary port opening is error-prone. `firewalld` abstracts interfaces into **trust zones** (`public`, `dmz`, `internal`, `trusted`) and applies atomic `nftables` updates over D-Bus without disrupting existing `nf_conntrack` sessions.

#### B. Command Identity
`/usr/bin/firewall-cmd` is a D-Bus client communicating with `firewalld.service` (which itself generates and manages `table inet firewalld` inside `nf_tables`).

#### C. Syntax Grammar
```text
firewall-cmd [--permanent] [--zone=<ZONE>] <OPERATION>
firewall-cmd --reload | --runtime-to-permanent | --state | --get-active-zones
```

#### D. Token-by-Token Explanation

**Example 1 — Persistent Port Forwarding (DNAT):**
```bash
sudo firewall-cmd --permanent --zone=dmz --add-forward-port=port=443:proto=tcp:toport=443:toaddr=10.10.10.10
```
- `--permanent`: Writes the rule to `/etc/firewalld/zones/dmz.xml` rather than live runtime memory.
- `--zone=dmz`: Targets the `dmz` zone (must have the ingress interface bound to it).
- `--add-forward-port=...`: Configures DNAT:
  - `port=443`: External destination port matched.
  - `proto=tcp`: L4 protocol.
  - `toport=443`: Internal destination port after DNAT.
  - `toaddr=10.10.10.10`: Internal target IP.

**Example 2 — Rich Rule for Source-Restricted Management Access:**
```bash
sudo firewall-cmd --permanent --zone=public --add-rich-rule='rule family="ipv4" source address="10.10.99.0/24" service name="ssh" accept'
```
- `--add-rich-rule='...'`: Expresses granular source/destination/logging rules beyond basic `--add-service`.
- `family="ipv4"`: Restricts rule to IPv4.
- `source address="10.10.99.0/24"`: Matches MGMT subnet only.
- `service name="ssh" accept`: Resolves `/usr/lib/firewalld/services/ssh.xml` (`22/tcp`) and accepts it.

#### E. Engineering Decision Analysis

1. **`SNAT` vs. `MASQUERADE`**:
   | Criterion | Static `snat to <IP>` | Dynamic `masquerade` |
   | :--- | :--- | :--- |
   | **IP Assignment** | Static WAN IP(s) | DHCP / PPPoE / dynamic WAN IP |
   | **CPU Overhead** | Lower (constant IP) | Slightly higher (reads interface primary IP per new flow) |
   | **Link-Flap Behavior** | Preserves conntrack entries | Flushes conntrack entries on interface down |
   | **Recommendation** | **Always use `snat` on servers/gateways with static IPs** | Use `masquerade` only when WAN IP is dynamic |

2. **`firewalld` vs. Native `nftables` vs. `ufw`**:
   - Use **native `nftables`** for dedicated Linux routers, multi-zone gateways, Hairpin NAT, and `vmap`/`flowtable` performance.
   - Use **`firewalld`** on RHEL/Rocky application hosts integrated with NetworkManager zones.
   - Use **`ufw`** only for simple single-host Ubuntu workstations/servers.

#### F. Input/Output Semantics
`firewall-cmd --list-all --zone=public` prints the active zone's target policy (`default`, `ACCEPT`, `DROP`), bound interfaces, allowed services, ports, masquerade state, forward-ports, and rich rules.

#### G. Reproducible Execution & Observation
```bash
sudo firewall-cmd --zone=public --add-service=https            # Immediate runtime test
sudo firewall-cmd --runtime-to-permanent                       # Persist if test succeeds
sudo nft list table inet firewalld | grep -A 5 "public"        # Inspect generated nftables rules
```

#### H. Variations & Counterexamples
- **Counterexample 1 (Forgetting `--reload`)**: Running `firewall-cmd --permanent --add-service=https` writes XML to disk, **but port 443 remains blocked** until `firewall-cmd --reload` is executed!
- **Counterexample 2 (Forgetting `--permanent`)**: Running `firewall-cmd --add-service=https` opens port 443 immediately, **but it vanishes on reboot** (or on `--reload`).
- **Counterexample 3 (Dual-daemon conflict)**: Enabling `nftables.service` alongside `firewalld.service` causes both to fight over Netfilter hooks at boot.

#### I. Verification & Troubleshooting
Run `sudo firewall-cmd --state` (`running`), `sudo firewall-cmd --get-active-zones`, and inspect the actual kernel bytecode generated by `firewalld` with `sudo nft list table inet firewalld`.

#### J. Discovery & Transfer
`man 1 firewall-cmd`, `man 5 firewalld.richlanguage`, `firewall-cmd --get-services`, and `/usr/lib/firewalld/services/*.xml`.

---

## 8. Configuration Language: Complete Production `/etc/nftables.conf`

Below is a complete, validated `/etc/nftables.conf` implementing the Section 4 4-zone topology and traffic matrix (with IPv6 NDP/PMTUD, DNAT, WAN SNAT, Hairpin NAT, and rate-limited logging):

```nft
#!/usr/sbin/nft -f
flush ruleset

define WAN_IF   = "eth0"
define DMZ_IF   = "eth1"
define LAN_IF   = "eth2"
define MGMT_IF  = "eth3"

define WAN_IP   = 203.0.113.10
define DMZ_NET  = 10.10.10.0/24
define LAN_NET  = 10.10.20.0/24
define MGMT_NET = 10.10.99.0/24
define WEB_SRV  = 10.10.10.10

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

        # WAN/LAN -> DMZ Web Server (matches post-DNAT internal IP $WEB_SRV!)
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
        # Hairpin NAT (LAN client -> DMZ via WAN VIP)
        iifname $LAN_IF oifname $DMZ_IF ip saddr $LAN_NET ip daddr $WEB_SRV snat to 10.10.10.1
    }
}
```

### Character-Level & Semantic-Level Dissection

- **Character-Level Grammar**:
  - `#!/usr/sbin/nft -f` + `flush ruleset`: Shebang + atomic wipe inside the same Netlink batch so reloads are idempotent and never leave an unprotected gap.
  - `define WAN_IP = 203.0.113.10` / `$WAN_IP`: Compile-time macro definition and dereference.
  - `{ $WAN_IF, $LAN_IF }`, `{ 80, 443 }`: Anonymous inline sets—`, ` separates elements; `{` and `}` delimit the set.
  - `meta l4proto { tcp, udp } th dport 53`: `th dport` (*transport header destination port*) matches offset 2 of *either* TCP or UDP in a single rule without duplicating the rule!
  - `type filter hook forward priority filter; policy drop;`: `;` separates the chain signature statement from the default `policy` statement on the same line.
- **Semantic-Level Execution Order**:
  1. `nf_conntrack` (`-200`) classifies the packet in `prerouting`.
  2. `table ip nat` `prerouting` (`priority dstnat` = `-100`) rewrites `203.0.113.10` → `10.10.10.10` *before* routing.
  3. Kernel routing sees destination `10.10.10.10` (`DMZ_IF`) and sends the packet to `forward`.
  4. `table inet filter` `forward` (`priority filter` = `0`) matches `ip daddr $WEB_SRV` (post-DNAT!) and `ip saddr $LAN_NET` (pre-SNAT!).
  5. `table ip nat` `postrouting` (`priority srcnat` = `100`) applies WAN SNAT or Hairpin SNAT.
  6. `nf_conntrack_confirm()` (`INT_MAX`) commits the flow.

---

## 9. Installation and Implementation

### Persistence Across Distributions

| Distribution | Primary Method | Config Path | Enable & Reload |
| :--- | :--- | :--- | :--- |
| **Debian / Ubuntu** | `nftables.service` | `/etc/nftables.conf` | `systemctl enable --now nftables` / `nft -f /etc/nftables.conf` |
| **Debian / Ubuntu (iptables)** | `netfilter-persistent` | `/etc/iptables/rules.v4`, `rules.v6` | `netfilter-persistent save` |
| **RHEL 9 / Rocky 9** | `firewalld.service` (default) | `/etc/firewalld/zones/*.xml` | `firewall-cmd --reload` |
| **RHEL 9 (pure nft)** | `nftables.service` | `/etc/sysconfig/nftables.conf` | `systemctl disable --now firewalld && systemctl enable --now nftables` |

### Management-Plane Lock-In Prevention (Dead-Man's Switch)
Never apply a new remote firewall policy over SSH without an automatic rollback timer:
```bash
# 1. Dry-run validate syntax and kernel compatibility
sudo nft -c -f /etc/nftables.conf

# 2. Arm a 120-second automatic rollback
sudo systemd-run --on-active=120s --unit=fw-rollback /bin/sh -c 'nft flush ruleset'

# 3. Load the new policy
sudo nft -f /etc/nftables.conf

# 4. Open a NEW SSH session in a second terminal to verify connectivity!
#    If successful, disarm the rollback:
sudo systemctl stop fw-rollback.timer
```
Always maintain out-of-band console access (IPMI/iLO/serial/`virsh console`) for production gateways.

---

## 10. Verification

1. **Validate syntax**: `sudo nft -c -f /etc/nftables.conf` (exit `0`).
2. **Verify NAT mappings**: `sudo conntrack -L -n` (shows `src=10.10.20.50 ... [ASSURED]` with translated reply tuple `dst=203.0.113.10`).
3. **Verify IPv6 NDP**: `ip -6 neigh show` (neighbors reach `REACHABLE`, not `INCOMPLETE`/`FAILED`).
4. **Verify egress policy**: From LAN, `curl -I https://example.com` succeeds; `nc -zv 1.1.1.1 25` times out and logs `NFT-DROP-FWD:` in `journalctl -k`.

---

## 11. Troubleshooting

### Structured 10-Step Diagnostic Method (NAT & Multi-Zone)
1. Confirm `sysctl net.ipv4.ip_forward` (`1`) and `net.ipv6.conf.all.forwarding` (`1`).
2. Verify `nft -c -f /etc/nftables.conf` passes cleanly.
3. Check `nft list ruleset` for rule order and non-zero packet counters.
4. Confirm `forward` rules match **post-DNAT** destination IPs and **pre-SNAT** source IPs.
5. Inspect `sudo conntrack -L` to verify original vs. reply NAT tuples.
6. Check `ip -6 neigh show` for `FAILED` NDP entries if IPv6 stalls.
7. Run `tcpdump -ni <ingress_iface>` and `tcpdump -ni <egress_iface>` simultaneously to isolate whether packets are dropped in routing, `forward`, or asymmetric return.
8. Verify return routing on DMZ/LAN servers (default gateway must point back to the firewall).
9. Enable `meta nftrace set 1` + `sudo nft monitor trace` on the test flow.
10. Check `journalctl -k | grep NFT-DROP` for explicit drop logs.

### Common Failure Modes
- **Port forward (DNAT) configured, but packets never reach DMZ server**: Missing `forward` rule allowing post-DNAT `ip daddr $WEB_SRV`, or DMZ server's default gateway bypasses the firewall (asymmetric return path).
- **IPv6 `ping6` fails immediately after enabling `policy drop`**: ICMPv6 NDP (`nd-neighbor-solicit` / `nd-neighbor-advert`) was dropped in `inet filter input`.
- **Hairpin NAT hangs on `SYN-ACK`**: DNAT ran in `prerouting`, but missing `postrouting` SNAT allowed the server to reply directly to the LAN client's private IP.

---

## 12. Security

- **Optimal Rule Ordering**: Always place (1) `iif "lo" accept`, (2) `ct state invalid drop`, (3) `ct state established,related accept`, (4) ICMPv6 NDP/PMTUD, (5) explicit `ct state new` service rules, (6) rate-limited `log`, (7) `counter drop`. Putting `established,related` near the top ensures >99% of packets match in $O(1)$ time.
- **Anti-Spoofing (uRPF)**: Enable `net.ipv4.conf.all.rp_filter = 1` (strict mode) on single-homed interfaces or `2` (loose mode) on multi-homed routers, and drop bogons/RFC 1918 arriving on `WAN_IF`.
- **Least-Privilege Egress Filtering**: Restrict `LAN -> WAN` to required ports (`80`, `443`, `53`, `123`) to block unauthorized outbound protocols and malware C2.

---

## 13. Advanced Engineering

- **ECMP / Multi-WAN Failover**: Combine `fwmark` + `ct mark` + `ip rule` with health-checked routing tables so returning packets always exit the same WAN interface they entered (preventing asymmetric NAT).
- **Large-Scale NAT (CGNAT)**: Use `snat to 203.0.113.0/24 persistent` or `random` port allocation, tune `nf_conntrack_max` and `hashsize`, and expand `net.ipv4.ip_local_port_range`.

---

## 14. Laboratory: Multi-Zone WAN/DMZ/LAN Router with NAT & IPv6 NDP

1. **Learning objective**: Implement and verify a 3-zone (`WAN`, `DMZ`, `LAN`) `nftables` router with SNAT, DNAT, Hairpin NAT, and IPv6 NDP, then diagnose three injected faults.
2. **Required knowledge**: E1, E2, `ip netns`, `nft`.
3. **Required environment**: Linux host with `iproute2`, `nftables`, `conntrack-tools`, `curl`, `python3`.
4. **Topology**:
   ```text
   [ns_wan: 203.0.113.2/24] <--- veth_w --- [ns_fw: WAN .10, DMZ 10.10.10.1, LAN 10.10.20.1] ---> [ns_dmz: 10.10.10.10]
                                                              |
                                                              +---> [ns_lan: 10.10.20.50]
   ```
5. **Addressing**: `ns_wan` (`203.0.113.2/24`), `ns_fw` (`203.0.113.10/24`, `10.10.10.1/24`, `10.10.20.1/24`), `ns_dmz` (`10.10.10.10/24`), `ns_lan` (`10.10.20.50/24`).
6. **Initial conditions**: `ip_forward=1` in `ns_fw`, HTTP server running on `ns_dmz:80`.
7. **Tasks**:
   - Create the 4 namespaces and `veth` pairs, assign IPs and default routes pointing to `ns_fw`.
   - Load the Section 8 `nftables` policy inside `ns_fw` (adapting interface names to `veth_w`, `veth_d`, `veth_l`).
   - Test `ip netns exec ns_wan curl -s http://203.0.113.10` (DNAT) and `ip netns exec ns_lan curl -s http://203.0.113.10` (Hairpin NAT).
8. **Expected behavior**: Both `curl` requests return HTTP 200; `ns_lan` → `203.0.113.2:25` is dropped and logged.
9. **Verification**: `ip netns exec ns_fw conntrack -L` shows SNAT and DNAT tuples; `nft list ruleset` shows non-zero counters.
10. **Failure Scenarios (Fault Injection)**:
    - **Fault A (Broken Hairpin)**: Delete the hairpin `snat` rule in `postrouting` and test `ns_lan` → `203.0.113.10`. Observe timeout.
    - **Fault B (Broken IPv6 NDP)**: Assign `fd00:10::1/64` and `fd00:10::10/64`, remove the `nd-neighbor-solicit` rule from `input`, flush `ip -6 neigh`, and observe `ping6` failing.
    - **Fault C (Wrong Forward Rule)**: Change the `forward` rule from `ip daddr $WEB_SRV` to `ip daddr $WAN_IP`. Observe DNAT traffic failing because `forward` sees the post-DNAT IP.
11. **Troubleshooting guide**: Use `nft monitor trace`, `conntrack -L`, and `tcpdump` on `veth_d`.
12. **Cleanup**: `for ns in ns_wan ns_fw ns_dmz ns_lan; do ip netns del $ns; done`.
13. **Further experiments**: Implement `fwmark` policy routing splitting HTTP (`0x10`) and SSH (`0x20`) across two WAN links.

---

## 15. Assessment

- **Level 1 (Recall)**: Distinguish SNAT, MASQUERADE, DNAT, and REDIRECT, and state which Netfilter hook each uses.
- **Level 2 (Comprehension)**: Explain why an `nftables` `forward` rule filtering a port-forwarded service must match the internal DMZ IP rather than the external WAN VIP.
- **Level 3 (Application)**: Write an `nftables` `input` rule allowing mandatory IPv6 Neighbor Discovery (RFC 4890) with `ip6 hoplimit 255`.
- **Level 4 (Analysis)**: Diagnose why a LAN client connecting to a WAN VIP that DNATs to a DMZ server hangs on `SYN-ACK`, and write the exact `postrouting` rule to fix it.
- **Level 5 (Synthesis)**: Given a 4-zone enterprise network diagram (`WAN`/`DMZ`/`LAN`/`MGMT`) and a zero-trust egress requirement, author a complete, atomic `/etc/nftables.conf` with management-plane lock-in protection and rate-limited logging.

---

## 16. References

1. RFC 4861 — *Neighbor Discovery for IP version 6 (IPv6)*
2. RFC 4890 — *Recommendations for Filtering ICMPv6 Messages in Firewalls*
3. Netfilter Project — *nftables NAT & Sets Documentation*: https://wiki.nftables.org/
4. `nft(8)`, `conntrack(8)`, `ip-rule(8)`, `firewall-cmd(1)` Linux Manuals
5. Red Hat Enterprise Linux 9 — *Securing Networks: Using and Configuring firewalld*
6. Debian Administrator's Handbook — *Network Security and Firewalls*
