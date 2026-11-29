# Milestone 03: Multi-Homed Topology & Linux Kernel Routing

## A. Learning Objective

By the end of this milestone, you will be able to:

1. Configure `fw.nusantara.id` (VM 100) as a multi-homed Linux router bridging the `INT`, `DMZ`, and `WAN` data planes while strictly isolating the `MGMT` control plane.
2. Enable and persist kernel IPv4 packet forwarding (`net.ipv4.ip_forward=1`) via `sysctl` and explain how the Linux Forwarding Information Base (FIB) performs longest-prefix match route lookups.
3. Diagnose and prevent **asymmetric routing** and **management-plane leakage** across multi-homed hosts.
4. Trace the complete end-to-end Layer 2 + Layer 3 packet path (TTL decrements, MAC rewrites, unchanged IP headers) from `INT` (`int-mail`) through `fw.nusantara.id` to `DMZ` (`web-lb`, `web-01`, `web-02`) and `WAN` (`client`).

---

## B. Prerequisites

- Completion of **Milestones 00–02**: All 6 VMs (`100`–`105`) configured with static `MGMT` (`ens18`) and data-plane (`ens19`) interfaces.
- Understanding of CIDR, ARP, ICMP, `ip route`, and `tcpdump`.

---

## C. Conceptual Foundation

### Management Plane vs. Data Plane Separation

In production enterprise networks, **control/management traffic** (SSH admin sessions, monitoring, automated `TCP 9000` assessment checks) is separated from **data-plane traffic** (user HTTP requests, mail/DNS queries, VPN tunnels):
- **Management Plane (`vmbr0`: `172.20.0.0/24`)**: Attached to `ens18` on all 6 VMs (`172.20.0.11`–`.16/24`). **No default gateway** is configured on `ens18`, and `fw.nusantara.id` must **never** forward packets between `MGMT` and `INT`/`DMZ`/`WAN`. Even if `DMZ` or `WAN` is compromised or misconfigured, administrators and the assessment engine (`TCP 9000`) retain out-of-band reachability via `MGMT`.
- **Data Plane (`vmbr1` `INT`, `vmbr2` `DMZ`, `vmbr3` `WAN`)**: All inter-zone traffic must traverse `fw.nusantara.id`, which owns the `.254` gateway IP for `INT` (`10.0.1.254`), `DMZ` (`10.0.2.254`), and `WAN` (`200.200.200.254`), and will later terminate OpenVPN (`10.0.10.0/24`).

### Multi-Homed Router & Gateway Placement

`fw.nusantara.id` (VM 100) has four interfaces:
- `ens18` (`vmbr0` `MGMT`): `172.20.0.12/24` (local management only)
- `ens19` (`vmbr1` `INT`): `10.0.1.254/24` (gateway for `int-mail` `10.0.1.10`)
- `ens20` (`vmbr2` `DMZ`): `10.0.2.254/24` (gateway for `web-lb` `.10`, `web-01` `.11`, `web-02` `.12`)
- `ens21` (`vmbr3` `WAN`): `200.200.200.254/24` (peers with `client` `200.200.200.100/24`)

### Asymmetric Routing

**Asymmetric routing** occurs when forward packets (`A -> B`) take one path (e.g., `ens19 -> fw -> ens20`) while return packets (`B -> A`) take a different path (e.g., `B` replies directly via `MGMT` `ens18` or an alternate gateway). Stateful firewalls (`conntrack` / `nftables` in later milestones) **drop** asymmetric return packets because they never saw the `SYN` on that path, and `rp_filter` (Reverse Path Filtering) drops packets arriving on an unexpected interface.

---

## D. Internal Mechanism

### 1. Kernel IP Forwarding (`ip_forward`)

By default, Linux acts as an **end host**, not a router: `/proc/sys/net/ipv4/ip_forward` is `0`. When a packet arrives whose `DstIP` does not match any local interface address, `ip_rcv_finish()` checks `IN_DEV_FORWARD(in_dev)`:
- If `0`: Kernel immediately drops the packet (`IpInAddrErrors` / silent drop).
- If `1`: Kernel invokes `ip_forward()`, which:
  1. Decrements IPv4 `TTL` by `1`. If `TTL <= 1`, drops the packet and sends `ICMP Time Exceeded` (`Type 11, Code 0`) back to `SrcIP`.
  2. Recomputes the IPv4 header checksum (since `TTL` changed).
  3. Passes the `skb` through Netfilter `FORWARD` and `POSTROUTING` hooks.
  4. Resolves the next-hop MAC on the egress interface via ARP and transmits the frame with **new Src/Dst MAC addresses** (`fw` egress MAC -> next-hop MAC) while **preserving `SrcIP` and `DstIP`**.

### 2. Kernel FIB Lookup Order (Longest-Prefix Match)

When `ip_route_input_noref()` queries the Forwarding Information Base (`main` table):
1. **Longest-Prefix Match (LPM)** wins first: `/32` > `/24` > `/16` > `/0` (`default`).
2. **Metric (AD/cost)** breaks ties between identical prefixes.
3. **Policy Routing (`ip rule`)** selects which routing table (`local`, `main`, `default`, or custom) is searched.

---

## E. Architecture

```mermaid
flowchart LR
    subgraph INT["INT Zone (vmbr1: 10.0.1.0/24)"]
        MAIL["int-mail (10.0.1.10)"]
    end

    subgraph FW["fw.nusantara.id (VM 100 - Multi-Homed Router)"]
        E19["ens19: 10.0.1.254/24"]
        KERN["Linux Kernel FIB + ip_forward=1"]
        E20["ens20: 10.0.2.254/24"]
        E21["ens21: 200.200.200.254/24"]
        E18["ens18: 172.20.0.12/24 (MGMT - Isolated)"]
        VPN["tun0 (Later): 10.0.10.0/24"]
        E19 --- KERN
        KERN --- E20
        KERN --- E21
        KERN -.- VPN
    end

    subgraph DMZ["DMZ Zone (vmbr2: 10.0.2.0/24)"]
        LB["web-lb (10.0.2.10)"]
        W1["web-01 (10.0.2.11)"]
        W2["web-02 (10.0.2.12)"]
    end

    subgraph WAN["WAN Zone (vmbr3: 200.200.200.0/24)"]
        CLI["client (200.200.200.100)"]
    end

    MAIL --- E19
    E20 --- LB
    E20 --- W1
    E20 --- W2
    E21 --- CLI
```

---

## F. Terminology

| Term | Definition |
| :--- | :--- |
| **Multi-Homed Host** | A system with multiple active network interfaces connected to distinct subnets/zones. |
| **ip_forward** | Kernel sysctl (`net.ipv4.ip_forward`) enabling Layer 3 packet forwarding between interfaces. |
| **FIB** | Forwarding Information Base; the kernel's trie-based routing table (`LC-trie`) for fast longest-prefix lookups. |
| **Asymmetric Routing** | Condition where forward and return traffic between two endpoints traverse different network paths. |
| **rp_filter** | Reverse Path Filtering (`net.ipv4.conf.*.rp_filter`); drops packets whose source IP is not reachable back out the ingress interface. |
| **Static Route** | Manually configured route (`ip route add <prefix> via <nexthop>`) used when no dynamic routing protocol (OSPF/BGP) is running. |

---

## G. Command Anatomy

### Command 1: Runtime & Persistent `sysctl` IP Forwarding

```bash
sudo sysctl -w net.ipv4.ip_forward=1 && sysctl net.ipv4.ip_forward
```

| Token / Character | Meaning & Kernel Effect |
| :--- | :--- |
| `sysctl` | `/usr/sbin/sysctl` — reads/writes kernel parameters exposed under `/proc/sys/`. |
| `-w` | Write mode (assigns a new value to the specified sysctl key). |
| `net.ipv4.ip_forward=1` | Dots (`.`) map to directory separators under `/proc/sys/`: writes ASCII `"1\n"` to `/proc/sys/net/ipv4/ip_forward`. Equal sign (`=`) separates key and value (no spaces around `=`). |
| `&&` | Runs verification read only if write succeeds (exit code `0`). |

- **Exit Code**: `0` on success; `255` on unknown key or `EACCES` (missing `sudo`).
- **Rollback**: `sudo sysctl -w net.ipv4.ip_forward=0`.

### Command 2: Static Route Inspection & Injection (`ip route`)

```bash
sudo ip route add 10.0.1.0/24 via 200.200.200.254 dev ens19
```

| Token | Meaning & Kernel Effect |
| :--- | :--- |
| `ip route add` | Sends `RTM_NEWROUTE` Netlink message to insert a route into the `main` FIB table. |
| `10.0.1.0/24` | Destination network prefix + CIDR length (`/`). |
| `via 200.200.200.254` | Next-hop router IP (`fw.nusantara.id` WAN interface). |
| `dev ens19` | Explicitly binds the route to egress interface `ens19` (prevents accidental resolution via `MGMT` `ens18`). |

- **Rollback**: `sudo ip route del 10.0.1.0/24 via 200.200.200.254 dev ens19`.

---

## H. Configuration Anatomy

### 1. Multi-Homed Router Interfaces: `/etc/network/interfaces` on `fw.nusantara.id`

```text
auto lo
iface lo inet loopback

auto ens18
iface ens18 inet static
    address 172.20.0.12/24
# MGMT: No gateway (out-of-band management & TCP 9000 assessment only)

auto ens19
iface ens19 inet static
    address 10.0.1.254/24
# INT Gateway (10.0.1.0/24)

auto ens20
iface ens20 inet static
    address 10.0.2.254/24
# DMZ Gateway (10.0.2.0/24)

auto ens21
iface ens21 inet static
    address 200.200.200.254/24
# WAN Interface (200.200.200.0/24)
```

### 2. Persistent Kernel Routing Parameters: `/etc/sysctl.d/99-lks-router.conf`

- **Location**: `/etc/sysctl.d/99-lks-router.conf` (processed in lexicographical order by `systemd-sysctl.service` at boot; `99-` overrides earlier defaults).
- **Directives**:
  ```ini
  # Enable IPv4 forwarding across INT, DMZ, and WAN
  net.ipv4.ip_forward = 1

  # Strict Reverse Path Filtering (1 = strict, 2 = loose)
  net.ipv4.conf.all.rp_filter = 1
  net.ipv4.conf.default.rp_filter = 1

  # Disable ICMP redirects (routers should not accept/send redirects)
  net.ipv4.conf.all.accept_redirects = 0
  net.ipv4.conf.all.send_redirects = 0
  ```
- **Apply & Validate**: `sudo sysctl --system` (reloads all `/etc/sysctl.d/*.conf` files).

### 3. Return Routes on `client.nusantara.id` (Without NAT)

Because `client` (`200.200.200.100/24`) has `gateway 200.200.200.254` on `ens19`, it automatically routes `10.0.1.0/24` (`INT`) and `10.0.2.0/24` (`DMZ`) via `fw` (`200.200.200.254`). If `client` does not use a default gateway on `ens19`, add explicit static routes in `/etc/network/interfaces` on `client`:
```text
auto ens19
iface ens19 inet static
    address 200.200.200.100/24
    gateway 200.200.200.254
```

---

## I. Guided Implementation

### Lesson 1: Configure `fw.nusantara.id` Interfaces & Forwarding

1. **Understand**: `fw` must sit on all 4 bridges (`vmbr0`–`vmbr3`) with `ip_forward=1`.
2. **Implement**: Edit `/etc/network/interfaces` on `fw` (Section H.1), create `/etc/sysctl.d/99-lks-router.conf` (Section H.2), and apply:
   ```bash
   sudo systemctl restart networking
   sudo sysctl --system
   ```
3. **Verify**:
   ```bash
   ip -br -4 addr show
   sysctl net.ipv4.ip_forward
   ```

### Lesson 2: Test End-to-End Routing Across `INT`, `DMZ`, and `WAN`

1. **Observe & Verify** from `int-mail` (`10.0.1.10`):
   ```bash
   traceroute -n -I 10.0.2.10       # INT -> fw -> DMZ (web-lb, 2 hops)
   traceroute -n -I 200.200.200.100 # INT -> fw -> WAN (client, 2 hops)
   ```
2. **Inspect Packet Rewrite**: Capture simultaneously on `fw` `ens19` and `ens20` (`tcpdump -i any -nn -e icmp`) while pinging `10.0.2.10` from `10.0.1.10`. Observe `TTL` drop from `64` to `63`, MAC addresses change at `fw`, and `SrcIP=10.0.1.10` / `DstIP=10.0.2.10` remain unchanged.

---

## J. Verification

Run from `int-mail.nusantara.id` (`10.0.1.10`):
```bash
ping -c 2 10.0.1.254       # INT gateway (fw)
ping -c 2 10.0.2.10        # DMZ host (web-lb) across fw
ping -c 2 200.200.200.100  # WAN host (client) across fw
traceroute -n -I 200.200.200.100
```
**Expected**: All pings succeed; `traceroute` shows Hop 1 = `10.0.1.254`, Hop 2 = `200.200.200.100` (and **never** `172.20.0.x`!).

---

## K. Failure Injection

1. **Fault 1 (Disabled Forwarding)**: On `fw`, run `sudo sysctl -w net.ipv4.ip_forward=0`. Observe that `int-mail` can still ping `10.0.1.254` (`fw` local interface), but pings to `10.0.2.10` (`web-lb`) and `200.200.200.100` (`client`) silently fail.
2. **Fault 2 (Asymmetric Return Path / Missing Gateway)**: On `client`, delete the default route (`sudo ip route del default`). Run `tcpdump -i ens21 -nn icmp` on `fw` and `tcpdump -i ens19 -nn icmp` on `client` while `int-mail` pings `client`. Observe Echo Requests arrive at `client`, but Echo Replies never return via `200.200.200.254`.

---

## L. Troubleshooting

1. **Define symptom**: Inter-zone traffic (`INT -> DMZ` or `INT -> WAN`) fails while intra-zone ping works.
2. **Verify `ip_forward`**: `cat /proc/sys/net/ipv4/ip_forward` on `fw` (must be `1`).
3. **Check `fw` routing table**: `ip route show` (are `10.0.1.0/24`, `10.0.2.0/24`, `200.200.200.0/24` connected on `ens19`, `ens20`, `ens21`?).
4. **Check client default gateway**: `ip route get <remote_ip>` on `int-mail`/`web-lb` (must show `via 10.0.1.254 dev ens19` or `via 10.0.2.254 dev ens19`, NOT `ens18`).
5. **Check return route**: `ip route get <client_ip>` on destination (`client` or `web-lb`).
6. **Trace hop-by-hop**: `traceroute -n -I <dst_ip>` (identifies exact hop where packets stop).
7. **Dual-interface `tcpdump` on `fw`**: `sudo tcpdump -i any -nn 'icmp and host <dst_ip>'` (shows whether packet enters `ens19` and exits `ens20`).
8. **Check `rp_filter` drops**: `nstat -az TcpExt* IpExt*` or `sysctl -a | grep rp_filter`.
9. **Check `MGMT` leakage**: Ensure `172.20.0.0/24` has no `gateway` line on any VM.
10. **Remediate & verify**: Fix route/sysctl, re-run `traceroute` and `ping`, then snapshot `m03-routing-verified` on all 6 VMs.

---

## M. Knowledge Check

1. **Level 1**: Which kernel parameter enables Layer 3 routing between interfaces on Linux?
   - *Answer*: `net.ipv4.ip_forward = 1` (`/proc/sys/net/ipv4/ip_forward`).
2. **Level 2**: When `fw.nusantara.id` forwards a packet from `int-mail` (`10.0.1.10`) to `web-lb` (`10.0.2.10`), which header fields change and which stay identical?
   - *Answer*: Source/Destination MACs are rewritten to `fw` `ens20` -> `web-lb` `ens19`, IPv4 `TTL` is decremented by 1, and IPv4 Header Checksum is recalculated. `SrcIP` and `DstIP` stay identical (without NAT).
3. **Level 3**: Why must `ens18` (`MGMT` `172.20.0.0/24`) have no `gateway` directive in `/etc/network/interfaces`?
   - *Answer*: A default gateway on `ens18` would conflict with the data-plane default gateway on `ens19`, causing data-plane traffic to leak onto the management/assessment network and inducing asymmetric routing.
4. **Level 4**: A packet arrives on `fw` `ens19` (`INT`) with `SrcIP=10.0.2.10` (a `DMZ` IP). With `rp_filter=1`, what does the Linux kernel do and why?
   - *Answer*: Drops it immediately as a spoofed/asymmetric packet, because the kernel's reverse-path route lookup for `10.0.2.10` points to `ens20` (`DMZ`), not `ens19` (`INT`).
5. **Level 5**: Why does `int-mail` (`10.0.1.10`) fail to receive replies from `client` (`200.200.200.100`) if `client` lacks a route to `10.0.1.0/24`, even though `fw` can reach `client`?
   - *Answer*: Routing is **stateless and directional**. `fw` knows how to reach `200.200.200.100`, and `client` receives `SrcIP=10.0.1.10`, but without NAT or a return route (`default` or `10.0.1.0/24 via 200.200.200.254`), `client` has no route back to `10.0.1.10`.

---

## N. Practical Challenge

1. Temporarily inject a `/25` more-specific route on `fw` or `client` to demonstrate **longest-prefix match** overriding a `/24` route, verify with `ip route get`, and then remove it.
2. Capture a full `INT -> fw -> DMZ` TCP connection (`nc -l -p 8080` on `web-01` `10.0.2.11`, `nc 10.0.2.11 8080` from `int-mail` `10.0.1.10`) using `tcpdump -i any -nn -e 'port 8080'` on `fw`, and annotate the 3-way handshake (`SYN`, `SYN-ACK`, `ACK`) showing both ingress (`ens19`) and egress (`ens20`) frames.

---

## O. Acceptance Criteria

- [ ] `fw.nusantara.id` has `net.ipv4.ip_forward = 1` persisted in `/etc/sysctl.d/99-lks-router.conf`.
- [ ] `int-mail` (`INT` `10.0.1.10`) can `ping` and `traceroute` to `web-lb`/`web-01`/`web-02` (`DMZ` `10.0.2.10`–`.12`) and `client` (`WAN` `200.200.200.100`) through `fw.nusantara.id` (`10.0.1.254`).
- [ ] Zero data-plane packets traverse `vmbr0` (`MGMT`: `172.20.0.0/24`).
- [ ] All 6 VMs have a verified `m03-routing-verified` Proxmox snapshot.

---

## P. Further Reading

- Linux Kernel Documentation — *IP Sysctl* (`Documentation/networking/ip-sysctl.rst`): `https://docs.kernel.org/networking/ip-sysctl.html`
- RFC 1812 — *Requirements for IP Version 4 Routers*
- Linux `man` pages: `sysctl(8)`, `sysctl.conf(5)`, `ip-route(8)`, `ip-rule(8)`
