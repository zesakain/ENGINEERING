# Milestone 02: Network Fundamentals & Linux Packet Inspection

## A. Learning Objective

By the end of this milestone, you will be able to:

1. Calculate IPv4 network addresses, broadcast addresses, usable host ranges, and subnet masks using binary arithmetic and CIDR notation.
2. Trace Layer 2 (Ethernet, MAC, ARP) and Layer 3/4 (IPv4, ICMP, TCP, UDP, ports, sockets) encapsulation and Linux kernel packet flow.
3. Explain how Linux network interfaces (`ens18`–`ens21`), ARP neighbor caches, routing tables (`FIB`), and DNS stub resolution (`/etc/resolv.conf`, `/etc/hosts`) operate.
4. Perform full token-by-token diagnostic analysis using `ip`, `ss`, `ping`, `tcpdump`, and `traceroute`.

---

## B. Prerequisites

- Completion of **Milestone 00** and **Milestone 01** (6 Debian 12 VMs on `vmbr0`–`vmbr3`).
- Basic understanding of binary and hexadecimal numbers.

---

## C. Conceptual Foundation

### The TCP/IP Encapsulation Stack

Data sent by an application is wrapped in headers at each layer as it descends the kernel network stack:

```text
+-------------------------------------------------------------------+
| L7 Application : HTTP / DNS / SSH Payload                         |
+-------------------------------------------------------------------+
| L4 Transport   : TCP (Src/Dst Port, Seq, Ack, Flags) or UDP       |
+-------------------------------------------------------------------+
| L3 Network     : IPv4 (Src IP, Dst IP, TTL, Protocol=6/17/1)      |
+-------------------------------------------------------------------+
| L2 Data Link   : Ethernet II (Dst MAC, Src MAC, EtherType=0x0800) |
+-------------------------------------------------------------------+
```

### Binary Subnetting & CIDR

An IPv4 address is a **32-bit unsigned integer** written as four octets (`a.b.c.d`, 8 bits each). A **CIDR prefix** (`/24`, `/26`, `/30`) specifies how many leading bits form the **Network ID**; the remaining `32 - prefix` bits form the **Host ID**.

Example: `10.0.1.10/24` (`int-mail.nusantara.id` on `INT`)
- **Address**: `00001010.00000000.00000001.00001010` (`10.0.1.10`)
- **Netmask (`/24`)**: `11111111.11111111.11111111.00000000` (`255.255.255.0`)
- **Network ID** (`IP AND Mask`): `10.0.1.0` (host bits all `0`)
- **Broadcast** (`IP OR ~Mask`): `10.0.1.255` (host bits all `1`)
- **Usable Hosts**: `2^(32-24) - 2 = 254` (`10.0.1.1` – `10.0.1.254`)

| CIDR | Subnet Mask | Host Bits | Total IPs | Usable Hosts | LKS 2026 Use |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `/24` | `255.255.255.0` | 8 | 256 | 254 | `INT` (`10.0.1.0/24`), `DMZ` (`10.0.2.0/24`), `MGMT` (`172.20.0.0/24`), `WAN` (`200.200.200.0/24`), `VPN` (`10.0.10.0/24`) |
| `/25` | `255.255.255.128` | 7 | 128 | 126 | Split department subnet |
| `/26` | `255.255.255.192` | 6 | 64 | 62 | Small server VLAN |
| `/30` | `255.255.255.252` | 2 | 4 | 2 | Point-to-point router uplink |

### L2 vs. L3 Forwarding & The Default Gateway

- **Same subnet**: If `(DstIP AND Mask) == (SrcIP AND Mask)`, the host resolves `DstIP`'s MAC directly via **ARP** (`EtherType 0x0806`) and sends the Ethernet frame straight to `DstMAC` (e.g., `web-lb` `10.0.2.10` talking to `web-01` `10.0.2.11` on `vmbr2` `DMZ`).
- **Different subnet**: The host checks its routing table, selects the **default gateway** (`0.0.0.0/0 via 10.0.1.254`), resolves the **gateway's MAC** via ARP, and sends the frame with `DstMAC = Gateway_MAC` and `DstIP = Remote_IP`. **IP addresses stay end-to-end; MAC addresses change at every Layer 3 hop.**

### TCP vs. UDP & Sockets

- **TCP (Protocol 6)**: Connection-oriented (3-way handshake: `SYN` -> `SYN-ACK` -> `ACK`), reliable, ordered byte stream, flow/congestion control.
- **UDP (Protocol 17)**: Connectionless datagrams, minimal 8-byte header, low latency (used by DNS, NTP, OpenVPN).
- **Socket**: Kernel endpoint identified by the 5-tuple `(proto, src_ip, src_port, dst_ip, dst_port)` (or `(proto, local_ip, local_port)` for `LISTEN` sockets).

---

## D. Internal Mechanism

### 1. Linux Kernel Packet Flow (`sk_buff`)

Inside the Linux kernel, every packet is wrapped in a `struct sk_buff` (`skb`):
1. **Ingress**: VirtIO NIC receives frame into RX ring buffer -> raises NAPI softirq (`NET_RX_SOFTIRQ`) -> driver allocates `skb`.
2. **L2/L3 Demux**: Kernel checks `EtherType` (`0x0800` IPv4, `0x0806` ARP). IPv4 packets enter `ip_rcv()` -> Netfilter `PREROUTING` -> **Routing Decision** (`ip_route_input_noref()`).
3. **Local Delivery vs. Forward**:
   - If `DstIP` belongs to a local interface -> `ip_local_deliver()` -> `INPUT` -> TCP/UDP socket receive buffer -> userspace `recv()`/`read()`.
   - Otherwise -> `FORWARD` (only if `ip_forward=1`) or drop.
4. **Egress**: Userspace `send()` -> TCP/UDP -> `ip_queue_xmit()` -> Routing lookup -> `OUTPUT` -> `POSTROUTING` -> **ARP Neighbor Lookup** (`neigh_resolve_output()`): if MAC is unknown, kernel queues `skb` and transmits an ARP Request broadcast (`ff:ff:ff:ff:ff:ff`) -> NIC TX ring.

### 2. DNS Resolution Order (`/etc/nsswitch.conf`)

When an application calls `getaddrinfo("web-lb.nusantara.id", ...)`, `glibc` reads `/etc/nsswitch.conf`:
`hosts: files dns`
1. `files`: Checks `/etc/hosts` first.
2. `dns`: Sends UDP port 53 query to `nameserver` entries in `/etc/resolv.conf`.

---

## E. Architecture

```mermaid
sequenceDiagram
    participant App as "Client App (int-mail: 10.0.1.10)"
    participant Kern as "Linux Kernel Stack"
    participant ARP as "ARP / Neighbor Cache"
    participant GW as "Gateway (fw: 10.0.1.254)"

    App->>Kern: connect(10.0.2.10:80)
    Kern->>Kern: FIB Lookup: 10.0.2.10 -> default via 10.0.1.254 dev ens19
    Kern->>ARP: Lookup MAC for 10.0.1.254
    alt MAC not cached
        ARP->>GW: ARP Request: Who has 10.0.1.254? (DstMAC ff:ff:ff:ff:ff:ff)
        GW-->>ARP: ARP Reply: 10.0.1.254 is at 52:54:00:aa:bb:01
    end
    Kern->>GW: TCP SYN (SrcIP=10.0.1.10, DstIP=10.0.2.10, DstMAC=fw_ens19_MAC)
```

---

## F. Terminology

| Term | Definition |
| :--- | :--- |
| **MAC Address** | 48-bit Layer 2 hardware identifier (e.g., `52:54:00:12:34:56`) burned into or assigned to a NIC. |
| **CIDR** | Classless Inter-Domain Routing; `/` notation (e.g., `/24`) defining network prefix length. |
| **ARP** | Address Resolution Protocol (RFC 826); maps IPv4 addresses to Layer 2 MAC addresses on a broadcast domain. |
| **ICMP** | Internet Control Message Protocol (RFC 792); carries diagnostics (`Echo Request/Reply`, `Time Exceeded`, `Destination Unreachable`). |
| **Socket** | Kernel communication endpoint (`ss` / `netstat`) binding an IP, protocol, and port to a process FD. |
| **Ephemeral Port** | Dynamically allocated client source port (`32768–60999` on Linux via `/proc/sys/net/ipv4/ip_local_port_range`). |

---

## G. Command Anatomy

Every token, flag, path, and special character of the 5 core Linux networking tools is dissected below.

### 1. `ip` (Netlink Interface, Address, Neighbor & Route Control)

```bash
ip -br -4 addr show dev ens19 && ip route get 10.0.2.10
```

| Token / Character | Meaning & Kernel Effect |
| :--- | :--- |
| `ip` | `/usr/sbin/ip` (`iproute2`); communicates with the kernel over `AF_NETLINK` (`NETLINK_ROUTE`) sockets. |
| `-br` | Brief output mode (one line per interface: name, state, addresses). |
| `-4` | Restricts Netlink query to `AF_INET` (IPv4) only. |
| `addr` | Object (`address`); `show` = action; `dev ens19` = filter to interface `ens19`. |
| `route get 10.0.2.10` | Queries the kernel FIB directly to show the **exact** route, next-hop gateway, outgoing `dev`, and `src` IP the kernel will pick for `10.0.2.10`. |

- **Exit Code**: `0` on success; `1` on invalid device/syntax; `2` on Netlink error (`RTNETLINK answers: Network is unreachable`).

### 2. `ss` (Socket Statistics via `NETLINK_SOCK_DIAG`)

```bash
ss -tulnp state listening '( sport = :22 or sport = :9000 )'
```

| Token / Character | Meaning & Kernel Effect |
| :--- | :--- |
| `ss` | `/usr/bin/ss`; reads kernel socket tables directly via `AF_NETLINK` (`tcp_diag`/`udp_diag`), orders of magnitude faster than parsing `/proc/net/tcp`. |
| `-t` / `-u` | Filter TCP (`-t`) and UDP (`-u`) sockets. |
| `-l` | Show `LISTEN` sockets only (omit established connections). |
| `-n` | Numeric ports/IPs (do not resolve `/etc/services` or DNS). |
| `-p` | Show owning process (`pid`, `fd`) by scanning `/proc/<pid>/fd/` (requires `root` for other users' processes). |
| `'...'` | Single quotes protect `(`, `=`, `:`, and spaces from Bash subshell/globbing interpretation! |
| `sport = :9000` | `ss` filter expression matching source port `9000` (e.g., MGMT assessment listener); colon (`:`) prefixes port number. |

### 3. `ping` (ICMP Echo Diagnostics)

```bash
ping -c 4 -I ens19 -W 2 10.0.2.11
```

| Token / Character | Meaning & Kernel Effect |
| :--- | :--- |
| `ping` | Opens an `ICMP` raw/dgram socket (`SOCK_RAW` or `SOCK_DGRAM` `IPPROTO_ICMP`), sends `ICMP Type 8` (Echo Request), waits for `Type 0` (Echo Reply). |
| `-c 4` | Count: stops after 4 packets instead of looping infinitely. |
| `-I ens19` | Binds source interface (`SO_BINDTODEVICE` / source IP) to `ens19`. |
| `-W 2` | Timeout in seconds to wait for each reply. |

- **Exit Code**: `0` if at least one reply received; `1` if no replies; `2` on DNS/socket error.

### 4. `tcpdump` (Libpcap / `AF_PACKET` Sniffer)

```bash
sudo tcpdump -i ens19 -nn -e -c 10 'icmp or (tcp port 9000)'
```

| Token / Character | Meaning & Kernel Effect |
| :--- | :--- |
| `tcpdump` | Opens `AF_PACKET` (`SOCK_RAW`) socket, attaches a compiled **eBPF/cBPF** filter to the kernel socket (`SO_ATTACH_FILTER`) so unmatched packets are dropped in-kernel. |
| `-i ens19` | Capture on interface `ens19` (use `any` for all interfaces). |
| `-nn` | Disable *both* DNS host resolution and port-to-service-name translation. |
| `-e` | Print Layer 2 link-level header (Source MAC, Dest MAC, EtherType). |
| `-c 10` | Exit after capturing 10 matching packets. |
| `'icmp or (tcp port 9000)'` | Single-quoted BPF filter expression passed to `libpcap` compiler. |

### 5. `traceroute` (TTL-Expiry Path Discovery)

```bash
traceroute -n -I -m 15 200.200.200.100
```

| Token | Meaning & Kernel Effect |
| :--- | :--- |
| `traceroute` | Sends probes starting with IP `TTL=1`, incrementing by 1 per hop. Each router decrements `TTL`; when `TTL==0`, the router drops the packet and returns `ICMP Type 11` (Time Exceeded). |
| `-n` | Numeric IP output (skips slow PTR DNS lookups). |
| `-I` | Uses ICMP Echo probes instead of default high-numbered UDP ports (`33434+`). |
| `-m 15` | Max hops (`TTL` ceiling) = 15. |

---

## H. Configuration Anatomy

### 1. Debian Static Network Config: `/etc/network/interfaces`

On Debian 12 VMs (`int-mail` example), `ifupdown` reads `/etc/network/interfaces`:

```text
auto lo
iface lo inet loopback

auto ens18
iface ens18 inet static
    address 172.20.0.11/24
# MGMT plane (no default gateway here; data plane owns default gw)

auto ens19
iface ens19 inet static
    address 10.0.1.10/24
    gateway 10.0.1.254
    dns-nameservers 10.0.1.10
    dns-search nusantara.id
```

| Directive | Scope | Meaning & Validation |
| :--- | :--- | :--- |
| `address 10.0.1.10/24` | `iface` | Assigns IPv4 + prefix length (modern CIDR syntax replaces separate `netmask`). |
| `gateway 10.0.1.254` | `iface` | Installs `default via 10.0.1.254 dev ens19` in main routing table. **Only one** default gateway should exist per host! |
| `dns-nameservers` | `iface` | Used by `resolvconf` (if installed) to populate `/etc/resolv.conf`. |

- **Apply**: `sudo systemctl restart networking` (or `sudo ifdown ens19 && sudo ifup ens19`).
- **Verify**: `ip -4 addr show` and `ip route show`.

### 2. Static Hostname Mapping: `/etc/hosts`

- **Location**: `/etc/hosts`
- **Format**: `<IP> <FQDN> <short-alias>`
  ```text
  127.0.0.1       localhost
  172.20.0.12     fw.nusantara.id fw
  172.20.0.11     int-mail.nusantara.id int-mail
  172.20.0.13     web-lb.nusantara.id web-lb
  172.20.0.14     web-01.nusantara.id web-01
  172.20.0.15     web-02.nusantara.id web-02
  172.20.0.16     client.nusantara.id client
  ```

---

## I. Guided Implementation

### Lesson 1: Assign Static MGMT & Data-Plane IPs Across VMs `101`–`105`

1. **Understand**: Keep `ens18` (`vmbr0` `MGMT`: `172.20.0.11`–`.16/24`) without a default gateway so data-plane traffic uses `ens19` (`INT`/`DMZ`/`WAN`).
2. **Implement**: Configure `/etc/network/interfaces` on:
   - `int-mail` (`101`): `ens18` `172.20.0.11/24`, `ens19` `10.0.1.10/24` (gw `10.0.1.254`)
   - `web-lb` (`102`): `ens18` `172.20.0.13/24`, `ens19` `10.0.2.10/24` (gw `10.0.2.254`)
   - `web-01` (`103`): `ens18` `172.20.0.14/24`, `ens19` `10.0.2.11/24` (gw `10.0.2.254`)
   - `web-02` (`104`): `ens18` `172.20.0.15/24`, `ens19` `10.0.2.12/24` (gw `10.0.2.254`)
   - `client` (`105`): `ens18` `172.20.0.16/24`, `ens19` `200.200.200.100/24` (gw `200.200.200.254`)
   *(Note: `fw.nusantara.id` (`100`) is configured in Milestone 03.)*
3. **Verify**:
   ```bash
   ip -br -4 addr show
   ip route show
   ```

### Lesson 2: Observe ARP & ICMP on the Wire with `tcpdump`

1. **Implement**: On `web-lb` (`10.0.2.10`), flush ARP cache and capture ARP + ICMP while pinging `web-01` (`10.0.2.11`):
   ```bash
   sudo ip neigh flush dev ens19
   sudo tcpdump -i ens19 -nn -e -c 6 'arp or icmp' &
   ping -c 2 10.0.2.11
   ```
2. **Observe**: First two frames are `ARP, Request who-has 10.0.2.11 tell 10.0.2.10` (broadcast `ff:ff:ff:ff:ff:ff`) and `ARP, Reply 10.0.2.11 is-at <MAC>`, followed by 4 ICMP Echo Request/Reply frames.
3. **Verify**: `ip neigh show dev ens19` shows `10.0.2.11 lladdr <MAC> REACHABLE`.

### Lesson 3: Inspect Listening Sockets with `ss`

1. **Implement**: On `web-01`, start a temporary TCP listener with `nc -l -p 9000 &` and inspect:
   ```bash
   sudo ss -tlpn
   ```
2. **Observe**: `LISTEN 0 1 0.0.0.0:9000 0.0.0.0:* users:(("nc",pid=...,fd=3))`. Kill `nc` afterward (`pkill nc`).

---

## J. Verification

- `ip -br -4 addr` shows expected `ens18` (`172.20.0.x/24`) and `ens19` on every VM.
- `ping -c 2 10.0.2.11` from `web-lb` (`10.0.2.10`) succeeds with `< 1 ms` RTT.
- `ip neigh show` confirms `REACHABLE` MAC entries on the same Layer 2 segment.
- `sudo ss -tulnp` shows `sshd` listening on `0.0.0.0:22` and `[::]:22`.

---

## K. Failure Injection

1. **Fault 1 (Wrong Subnet Mask)**: Change `web-01` (`10.0.2.11`) mask from `/24` to `/29` (`255.255.255.248`). Observe that `10.0.2.10` (`web-lb` is in `10.0.2.8–15`, wait: `.10` and `.11` are both in `10.0.2.8/29`; change `web-02` `10.0.2.12` or `fw` `10.0.2.254` or use `/30` so `10.0.2.10` is outside `10.0.2.11/30`!). With `/30` (`10.0.2.8–11` -> wait `.10` and `.11` are in `.8/30`; with `/30` on `10.0.2.12/30` vs `.10` -> `10.0.2.12` is outside `.8/30`!), `web-01` cannot ARP `web-02` directly and attempts to route via the gateway.
2. **Fault 2 (Duplicate IP)**: Temporarily assign `10.0.2.11/24` to `web-02` (`ip addr add 10.0.2.11/24 dev ens19`) and observe ARP oscillation / packet loss with `tcpdump -i ens19 arp`.

---

## L. Troubleshooting

1. **Define symptom**: Host A cannot reach Host B.
2. **Check link state**: `ip link show dev ens19` (`LOWER_UP` present? `NO-CARRIER`?).
3. **Check IP & mask**: `ip -4 addr show dev ens19` (verify CIDR `/24` matches peer).
4. **Check routing table**: `ip route get <dst_ip>` (is it using `ens19` or `ens18`?).
5. **Check ARP**: `ip neigh show` (`INCOMPLETE` or `FAILED` indicates L2/bridge mismatch).
6. **Sniff wire**: `sudo tcpdump -i ens19 -nn -e 'host <dst_ip>'` (do packets leave? do replies return?).
7. **Check local sockets**: `sudo ss -tulnp` (is the service actually listening on `0.0.0.0` vs `127.0.0.1`?).
8. **Check DNS**: `dig +short web-lb.nusantara.id` vs `ping <raw-IP>` (isolates DNS vs IP failure).
9. **Check firewall**: `sudo nft list ruleset` (ensure no local drop rule).
10. **Remediate & verify**: Fix mask/bridge/gateway, re-test `ping` and `ss`.

---

## M. Knowledge Check

1. **Level 1**: What is the network address and broadcast address of `10.0.2.75/26`?
   - *Answer*: Network `10.0.2.64`, Broadcast `10.0.2.127` (block size 64, usable `.65`–`.126`).
2. **Level 2**: Why does `ip route get` provide a more reliable answer than manually reading `ip route show`?
   - *Answer*: `ip route get` executes the actual kernel FIB lookup including policy routing rules (`ip rule`), longest-prefix match, and source IP selection.
3. **Level 3**: In `sudo tcpdump -i ens19 -nn -e 'icmp'`, what does `-e` reveal that is omitted by default?
   - *Answer*: Layer 2 Ethernet source/destination MAC addresses and EtherType (`0x0800`/`0x0806`).
4. **Level 4**: `ping 10.0.2.11` fails with `Destination Host Unreachable` from your *own* local IP (`From 10.0.2.10 icmp_seq=1 Destination Host Unreachable`). What layer failed?
   - *Answer*: Layer 2 / ARP! The local kernel sent an ARP Request on the local subnet and received no ARP Reply.
5. **Level 5**: Why is a host with **two** `default` gateways (`0.0.0.0/0` on both `ens18` MGMT `172.20.0.0/24` and `ens19` DMZ `10.0.2.0/24`) a critical engineering error?
   - *Answer*: Either one route shadows the other or ECMP/metric selection sends data-plane traffic out the management interface, causing asymmetric routing and bypassing `fw.nusantara.id`.

---

## N. Practical Challenge

Given the `/24` block `10.0.50.0/24`, subnet it into 4 equal subnets (`/26`):
1. List the Network ID, first usable IP, last usable IP, and Broadcast address for all 4 subnets.
2. On `web-lb` (`10.0.2.10`), capture a `ping` to `10.0.2.11` (`web-01`) using `tcpdump -w /tmp/icmp.pcap`, then read it back with `tcpdump -r /tmp/icmp.pcap -nn -e` and identify the exact source/destination MACs and IP TTL.

---

## O. Acceptance Criteria

- [ ] `ens18` (`MGMT` `172.20.0.x/24`) and `ens19` (`INT`/`DMZ`/`WAN`) are configured statically on VMs `101`–`105` with zero duplicate default gateways.
- [ ] `ip neigh` shows `REACHABLE` L2 neighbors within `DMZ` (`web-lb`, `web-01`, `web-02`).
- [ ] You can capture and decode ARP, ICMP, and TCP packets using `tcpdump -nn -e`.

---

## P. Further Reading

- RFC 791 (IPv4), RFC 792 (ICMP), RFC 826 (ARP), RFC 4632 (CIDR)
- Linux `man` pages: `ip(8)`, `ip-route(8)`, `ss(8)`, `tcpdump(1)`, `ping(8)`, `traceroute(8)`, `interfaces(5)`
- Linux Kernel Networking Documentation: `https://docs.kernel.org/networking/`
