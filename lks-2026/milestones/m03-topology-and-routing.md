# Milestone 03: Multi-Homed Topology & Linux Kernel Routing

## A. Learning Objective

By the end of this milestone, you will be able to:

1. Configure `fw.nusantara.id` (VM 100) as a multi-homed Linux router bridging the `NET-INT` (`vmbr3`), `NET-DMZ` (`vmbr4`), and `NET-WAN` (`vmbr2`) data planes while strictly isolating the `INT-MGMT` (`vmbr1`) control plane.
2. Enable and persist kernel IPv4 packet forwarding (`net.ipv4.ip_forward=1`) via `sysctl` and explain how the Linux Forwarding Information Base (FIB) performs longest-prefix match route lookups.
3. Diagnose and prevent **asymmetric routing** and **management-plane leakage** across multi-homed hosts.
4. Trace the complete end-to-end Layer 2 + Layer 3 packet path (TTL decrements, MAC rewrites, unchanged IP headers) from `NET-INT` (`int-mail`) through `fw.nusantara.id` to `NET-DMZ` (`web-lb`, `web-01`, `web-02`) and `NET-WAN` (`client`).

---

## B. Prerequisites

- Completion of **Milestones 00–02**: All 6 VMs (`100`–`105`) attached to `vmbr1`–`vmbr4` with static `INT-MGMT` (`ens18`) and data-plane (`ens19`) interfaces configured on `101`–`105`.
- Understanding of CIDR, ARP, ICMP, `ip route`, and `tcpdump`.

---

## C. Conceptual Foundation

### Management Plane vs. Data Plane Separation

In production enterprise networks, **control/management traffic** (SSH admin sessions, monitoring, automated `TCP 9000` assessment checks) is separated from **data-plane traffic** (user HTTP requests, mail/DNS queries, VPN tunnels):
- **Management Plane (`vmbr1` / `INT-MGMT`: `172.20.0.0/24`)**: Attached to `ens18` on all 6 VMs (`172.20.0.11`–`.16/24`, Proxmox host at `172.20.0.1/24`). **No default gateway** is configured on `ens18`, and `fw.nusantara.id` must **never** forward packets between `INT-MGMT` and `NET-INT`/`NET-DMZ`/`NET-WAN`. Even if `DMZ` or `WAN` is compromised or misconfigured, administrators and the assessment engine (`TCP 9000`) retain out-of-band reachability via `vmbr1`.
- **Data Plane (`vmbr3` `NET-INT`, `vmbr4` `NET-DMZ`, `vmbr2` `NET-WAN`)**: All inter-zone traffic must traverse `fw.nusantara.id`, which owns the `.254` gateway IP for `NET-INT` (`10.0.1.254`), `NET-DMZ` (`10.0.2.254`), and `NET-WAN` (`200.200.200.254`), and will later terminate OpenVPN (`10.0.10.0/24`).

### Multi-Homed Router & Gateway Placement

`fw.nusantara.id` (VM 100) has four interfaces mapped to Proxmox bridges `vmbr1`–`vmbr4`:
- `ens18` (`net0` -> `vmbr1` `INT-MGMT`): `172.20.0.12/24` (local management only; no gateway)
- `ens19` (`net1` -> `vmbr3` `NET-INT`): `10.0.1.254/24` (gateway for `int-mail` `10.0.1.10`)
- `ens20` (`net2` -> `vmbr4` `NET-DMZ`): `10.0.2.254/24` (gateway for `web-lb` `.10`, `web-01` `.11`, `web-02` `.12`)
- `ens21` (`net3` -> `vmbr2` `NET-WAN`): `200.200.200.254/24` (peers with `client` `200.200.200.100/24` and Proxmox host `200.200.200.1/24`)

### Asymmetric Routing

**Asymmetric routing** occurs when forward packets (`A -> B`) take one path (e.g., `ens19 -> fw -> ens20`) while return packets (`B -> A`) take a different path (e.g., `B` replies directly via `INT-MGMT` `ens18` or an alternate gateway). Stateful firewalls (`conntrack` / `nftables` in Milestone 09) **drop** asymmetric return packets because they never saw the `SYN` on that path, and `rp_filter` (Reverse Path Filtering) drops packets arriving on an unexpected interface.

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
    subgraph INT["NET-INT (vmbr3: 10.0.1.0/24)"]
        MAIL["int-mail (10.0.1.10)"]
    end

    subgraph FW["fw.nusantara.id (VM 100 - Multi-Homed Router)"]
        E19["ens19 (vmbr3): 10.0.1.254/24"]
        KERN["Linux Kernel FIB + ip_forward=1"]
        E20["ens20 (vmbr4): 10.0.2.254/24"]
        E21["ens21 (vmbr2): 200.200.200.254/24"]
        E18["ens18 (vmbr1): 172.20.0.12/24 (INT-MGMT - Isolated)"]
        VPN["tun0 (M10): 10.0.10.0/24"]
        E19 --- KERN
        KERN --- E20
        KERN --- E21
        KERN -.- VPN
    end

    subgraph DMZ["NET-DMZ (vmbr4: 10.0.2.0/24)"]
        LB["web-lb (10.0.2.10)"]
        W1["web-01 (10.0.2.11)"]
        W2["web-02 (10.0.2.12)"]
    end

    subgraph WAN["NET-WAN (vmbr2: 200.200.200.0/24)"]
        CLI["client (200.200.200.100)"]
    end

    MAIL --- E19
    E20 --- LB
    E20 --- W1
    E20 --- W2
    E21 --- CLI
```

---

## F. Routing and Forwarding Mechanics
Operating a multi-homed Linux router requires understanding how the kernel's network stack arbitrates transit traffic across isolated interfaces:
- **Multi-Homed Host Architecture**: A system (such as the `fw` gateway) configured with multiple physical or virtual network interfaces attached to distinct broadcast domains and IP subnets, acting as an intentional traffic choke point.
- **Kernel Packet Forwarding (`ip_forward`)**: Governed by the `net.ipv4.ip_forward` sysctl. By default, Linux operates strictly as an end-host, dropping packets whose destination IP does not match a locally bound interface address; setting this boolean to `1` instructs the kernel IP layer to forward transit packets across interfaces.
- **Forwarding Information Base (`FIB`)**: The Linux kernel's high-speed routing lookup engine structured as a level-compressed trie (`LC-trie`). For every packet traversing the system, the FIB executes Longest Prefix Match (`LPM`) evaluation to determine the outgoing interface and next-hop gateway.
- **Asymmetric Routing Dynamics**: An operational condition where outgoing client packets traverse one network path while return server packets traverse a completely different interface or gateway. While IP routing permits this, stateful firewalls drop asymmetric return packets because they bypass the conntrack session table.
- **Reverse Path Filtering (`rp_filter`)**: A kernel security mechanism configured via `net.ipv4.conf.*.rp_filter`. In strict mode (`1`), the kernel drops incoming packets if looking up the packet's source IP in the FIB yields an outgoing interface different from the interface where the packet arrived, mitigating spoofing attacks.
- **Static Route Table Entries**: Deterministic routing entries programmed manually via `ip route add <prefix> via <nexthop>`, establishing predictable hop-by-hop forwarding policies without dynamic routing protocol daemon overhead.

---

## G. Command Anatomy

Every primary command in this milestone is analyzed across the **10-Part Command Pedagogy (A–J)**.

### Command 1: `sysctl` (Runtime & Persistent Kernel Parameter Control)

#### A. Problem & Motivation
By default, Linux drops transit packets rather than forwarding them between interfaces. Recompiling the kernel or rebooting to toggle forwarding, Reverse Path Filtering (`rp_filter`), or ICMP redirect handling is unacceptable in production. `sysctl` provides live read/write access to kernel tunables exposed via `procfs` (`/proc/sys/`) and loads persistent drop-in configurations at boot.

#### B. Command Identity
- **Binary**: `/usr/sbin/sysctl` (part of `procps` package on Debian 12 and RHEL 9).
- **Mechanism**: Maps dotted parameter names (`net.ipv4.ip_forward`) directly to file paths under `/proc/sys/` (`/proc/sys/net/ipv4/ip_forward`), performing `openat()` + `read()`/`write()` syscalls.
- **Privilege**: Reading most keys is unprivileged; `-w` and `--system` require `root` (`sudo`).

#### C. Syntax Grammar
```text
sysctl [OPTIONS] [KEY[=VALUE] ...]
sysctl -w KEY=VALUE
sysctl --system
```

#### D. Token-by-Token Explanation
```bash
sudo sysctl -w net.ipv4.ip_forward=1 && sysctl -n net.ipv4.ip_forward
```

| Token / Character | Category | Meaning & Shell / Kernel Effect |
| :--- | :--- | :--- |
| `sudo` | Privilege Wrapper | Elevates EUID to `0` (`root`) so `/proc/sys/...` can be opened `O_WRONLY`. |
| `sysctl` | Binary | Invokes `/usr/sbin/sysctl`. |
| `-w` | Write Flag | Instructs `sysctl` to write a new value to the specified kernel tunable. |
| `net.ipv4.ip_forward=1` | Key=Value | Dots (`.`) translate to `/` under `/proc/sys/` -> `/proc/sys/net/ipv4/ip_forward`. `=` assigns ASCII `"1\n"` with **no spaces around `=`** (spaces would split it into separate shell tokens!). |
| `&&` | Shell Operator | Runs verification read only if the write exits `0`. |
| `-n` | Numeric/Value Flag | Prints only the value (`1`) without the `net.ipv4.ip_forward = ` prefix. |

#### E. Engineering Decision Analysis
- **Why `sysctl -w` vs. `echo 1 > /proc/sys/net/ipv4/ip_forward`?**: `sysctl -w` validates key existence and works cleanly with `sudo` (whereas `sudo echo 1 > /proc/sys/...` fails because Bash opens the redirection `>` as the unprivileged user *before* `sudo` runs!).
- **Why `--system` instead of `-p`?**: `sysctl -p` only loads `/etc/sysctl.conf` (deprecated/empty on modern Debian/RHEL); `sysctl --system` processes all `/etc/sysctl.d/*.conf` drop-in files in the exact same order as `systemd-sysctl.service` at boot.

#### F. I/O Semantics
- **Stdout**: Echoes `net.ipv4.ip_forward = 1` (or `1` with `-n`).
- **Stderr**: `sysctl: cannot stat /proc/sys/...: No such file or directory` on unknown key, or `Permission denied` without `sudo`.
- **Side Effects**: Immediately flips kernel forwarding state in RAM (`sysctl -w` is **not** persistent across reboot unless saved in `/etc/sysctl.d/`).
- **Exit Codes**: `0` on success; `255` (or `1`) on unknown key or `EACCES`.

#### G. Reproducible Execution & Observation
```bash
sudo sysctl -w net.ipv4.ip_forward=1
cat /proc/sys/net/ipv4/ip_forward
```
Expected: `net.ipv4.ip_forward = 1` and `1` in `/proc/sys/net/ipv4/ip_forward`.

#### H. Variations & Counterexamples
- **Load all boot drop-ins**: `sudo sysctl --system`
- **Counterexample**: Writing `sudo sysctl -w net.ipv4.ip_forward = 1` (with spaces around `=`) fails because `sysctl` treats `=` and `1` as separate unknown keys.

#### I. Verification & Troubleshooting
- Verify effective router settings: `sysctl net.ipv4.ip_forward net.ipv4.conf.all.rp_filter`
- If a setting reverts after reboot: check `systemctl status systemd-sysctl` and ensure the file in `/etc/sysctl.d/` ends with `.conf`.

#### J. Discovery & Transfer
- `man sysctl`, `man sysctl.d`, `sysctl -a | grep ip_forward`

---

### Command 2: `ip route` (Kernel FIB Static Route Control)

#### A. Problem & Motivation
When a host or router needs to reach a remote subnet that is not directly connected and not covered by the default gateway—or when an engineer must verify longest-prefix match overrides—`ip route` inserts, replaces, or deletes entries in the kernel's Forwarding Information Base (`FIB`) immediately.

#### B. Command Identity
- **Binary**: `/usr/sbin/ip` (`iproute2`).
- **Mechanism**: Sends `RTM_NEWROUTE` / `RTM_DELROUTE` Netlink messages (`NETLINK_ROUTE`) to update the kernel's `LC-trie` routing table.

#### C. Syntax Grammar
```text
ip route { add | replace | del } <PREFIX> via <NEXTHOP_IP> [dev <IFACE>] [metric <N>]
```

#### D. Token-by-Token Explanation
```bash
sudo ip route add 10.0.1.0/24 via 200.200.200.254 dev ens19
```

| Token / Character | Category | Meaning & Shell / Kernel Effect |
| :--- | :--- | :--- |
| `sudo ip route add` | Command + Action | Sends `RTM_NEWROUTE` to insert a route into the `main` FIB table. |
| `10.0.1.0/24` | CIDR Prefix | Destination network (`NET-INT`); `/` separates network IP from prefix length. |
| `via 200.200.200.254` | Next-Hop Gateway | IPv4 address of `fw.nusantara.id`'s `NET-WAN` interface. |
| `dev ens19` | Egress Device | Explicitly binds the route to `ens19` (`vmbr2` `NET-WAN`), preventing accidental resolution via `ens18` (`INT-MGMT`). |

#### E. Engineering Decision Analysis
- **Why specify `dev ens19`?**: On multi-homed hosts, explicitly binding `dev` ensures the kernel never picks an unintended interface if routing metrics or ARP states change.

#### F. I/O Semantics
- **Stdout**: Silent on `add`/`del` success; `ip route show` prints the full `main` table.
- **Stderr**: `RTNETLINK answers: File exists` (if route already exists; use `replace` to overwrite) or `Nexthop has invalid gateway`.
- **Exit Codes**: `0` on success; `2` on Netlink error.

#### G. Reproducible Execution & Observation
```bash
ip route get 10.0.1.10
```
Expected from `client` (`200.200.200.100`): `10.0.1.10 via 200.200.200.254 dev ens19 src 200.200.200.100`.

#### H. Variations & Counterexamples
- **Idempotent update**: `sudo ip route replace 10.0.1.0/24 via 200.200.200.254 dev ens19`
- **Rollback**: `sudo ip route del 10.0.1.0/24 via 200.200.200.254 dev ens19`
- **Counterexample**: Adding a route `via 10.0.1.254` from a host that has no directly connected interface in `10.0.1.0/24` fails with `RTNETLINK answers: Network is unreachable`.

#### I. Verification & Troubleshooting
- Always test with `ip route get <target_ip>` after modifying routes.

#### J. Discovery & Transfer
- `man ip-route`, `ip route help`

---

## H. Configuration Anatomy

### 1. Multi-Homed Router Interfaces: `/etc/network/interfaces` on `fw.nusantara.id`

#### Character-Level Anatomy
```text
auto lo
iface lo inet loopback

auto ens18
iface ens18 inet static
    address 172.20.0.12/24
# INT-MGMT (vmbr1): No gateway (out-of-band management & TCP 9000 assessment only)

auto ens19
iface ens19 inet static
    address 10.0.1.254/24
# NET-INT Gateway (vmbr3: 10.0.1.0/24)

auto ens20
iface ens20 inet static
    address 10.0.2.254/24
# NET-DMZ Gateway (vmbr4: 10.0.2.0/24)

auto ens21
iface ens21 inet static
    address 200.200.200.254/24
# NET-WAN Interface (vmbr2: 200.200.200.0/24)
```

- **Lexical Rules**: `#` begins comments; 4-space indentation binds `address` to its `iface` stanza; `/` separates IPv4 address from `/24` CIDR prefix.
- **Semantic Rules**: `fw.nusantara.id` sits directly on all three data-plane subnets (`10.0.1.0/24`, `10.0.2.0/24`, `200.200.200.0/24`), so connected kernel routes are installed automatically without needing a `gateway` line on `ens18`–`ens21`.

### 2. Persistent Kernel Routing Parameters: `/etc/sysctl.d/99-lks-router.conf`

#### Character-Level Anatomy
```ini
# Enable IPv4 forwarding across NET-INT, NET-DMZ, and NET-WAN
net.ipv4.ip_forward = 1

# Strict Reverse Path Filtering (1 = strict, 2 = loose)
net.ipv4.conf.all.rp_filter = 1
net.ipv4.conf.default.rp_filter = 1

# Disable ICMP redirects (routers should not accept/send redirects)
net.ipv4.conf.all.accept_redirects = 0
net.ipv4.conf.all.send_redirects = 0
```

| Character / Token | Lexical Role | Exact Rule & Pitfall |
| :--- | :--- | :--- |
| `#` or `;` | Comment | Line comment (only at start of line). |
| `.` | Sysctl Path Separator | Maps directly to `/` under `/proc/sys/` (`net.ipv4.ip_forward` -> `/proc/sys/net/ipv4/ip_forward`). |
| `=` | Assignment | Unlike `sysctl -w` on the CLI, spaces around `=` (` = `) **are allowed** in `.conf` files. |
| `99-` (filename) | Sort Prefix | Files in `/etc/sysctl.d/` are read in ASCII lexicographical order; `99-` ensures our router policy overrides vendor defaults (`10-*`, `50-*`). |

#### Semantic-Level Anatomy
- **Parser Lifecycle**: `systemd-sysctl.service` runs early at boot, scanning `/usr/lib/sysctl.d/*.conf`, `/run/sysctl.d/*.conf`, and `/etc/sysctl.d/*.conf` (later files override earlier files for the same key—**last-match-wins**).
- **Trade-off (`rp_filter=1` vs `rp_filter=2`)**: Strict mode (`1`) drops any packet whose source IP is not reachable back out the exact ingress interface—ideal for our single-path topology (`INT`/`DMZ`/`WAN`). Loose mode (`2`) is only needed in asymmetric multi-ISP BGP topologies.
- **Security**: Disabling `accept_redirects` and `send_redirects` prevents attackers on `NET-DMZ` or `NET-WAN` from injecting malicious ICMP Redirect routes into `fw`'s FIB.

##### Parameter-by-Parameter Engineering Breakdown (`99-lks-router.conf`)

1. **`net.ipv4.ip_forward = 1`**
   - **What it controls:** Instructs the Linux kernel to act as a router (Forwarding Information Base / FIB router).
   - **Kernel mechanism:** When set to `0`, if the Linux kernel receives an IPv4 packet whose destination IP does not match any local interface IP on the machine, the kernel immediately drops the packet (`PREROUTING` $\to$ drop). When set to `1`, the kernel checks its routing table and forwards the packet out the appropriate egress interface via the `FORWARD` netfilter hook.
   - **Why this parameter is mandatory:** On `fw.nusantara.id`, this single line makes the difference between a dead firewall and a functioning router. Without it, zero packets will ever cross from `10.0.1.0/24` to `10.0.2.0/24` or `200.200.200.0/24`.

2. **`net.ipv4.conf.all.rp_filter = 1` and `default.rp_filter = 1`**
   - **What it controls:** Strict Reverse Path Forwarding (RFC 3704).
   - **Kernel mechanism:** When a packet enters an interface (e.g. `ens19` on INT), the kernel performs a reverse lookup in its routing table for the packet's *source IP*. If the best route back to that source IP would NOT go out the very same interface `ens19`, the packet is dropped immediately as IP spoofing.
   - **Why strict mode (`1`):** In our 6-VM topology, all subnets are symmetric and non-overlapping. Strict mode guarantees that a rogue packet claiming to come from internal server `10.0.1.10` entering via WAN `ens21` is killed in hardware/kernel before reaching any server.

3. **`net.ipv4.conf.all.accept_redirects = 0` and `send_redirects = 0`**
   - **What it controls:** ICMP Redirect messages (RFC 792).
   - **Security risk:** An attacker on the local network can send fake ICMP Redirect frames telling a router or host that a specific IP should be reached via the attacker's machine instead, performing a stealthy Man-In-The-Middle (MITM) hijacking attack. Disabling redirects prevents dynamic, unauthorized routing table modifications.

---

#### Meaningful Variations & Troubleshooting

- **Temporary testing:** Run `sudo sysctl -w net.ipv4.ip_forward=1` to test forwarding in memory without rebooting.
- **Immediate reload:** Apply persistent file changes with `sudo sysctl -p /etc/sysctl.d/99-lks-router.conf`.

| Bad Configuration Snippet | Exact Type of Failure | Observable Error / Diagnostic Symptom | Root Cause & Exact Fix |
| :--- | :--- | :--- | :--- |
| `net.ipv4.ip_forward = 0` | Routing Black Hole | Hosts can ping `10.0.1.254`, but cannot ping `10.0.2.10` or WAN. | Packet forwarding disabled. Fix: Change to `1` in `99-lks-router.conf` and run `sysctl -p`. |
| `rp_filter = 1` in asymmetric routing topology | Valid Return Traffic Dropped | Packets reach destination but return packets disappear (`martian source` logged in `dmesg`). | Strict reverse path check fails. Fix: Use loose mode (`rp_filter = 2`) only if asymmetric paths exist. |

### 3. Return Routes on `client.nusantara.id` (`vmbr2` `NET-WAN`)

Because `client` (`200.200.200.100/24` on `ens19` -> `vmbr2`) has `gateway 200.200.200.254`, it automatically routes `10.0.1.0/24` (`NET-INT`) and `10.0.2.0/24` (`NET-DMZ`) via `fw` (`200.200.200.254`):
```text
auto ens19
iface ens19 inet static
    address 200.200.200.100/24
    gateway 200.200.200.254
```

---

## I. Guided Implementation

### Lesson 1: Configure `fw.nusantara.id` Interfaces & Forwarding

1. **Understand**: `fw` must sit on `vmbr1` (`INT-MGMT`), `vmbr3` (`NET-INT`), `vmbr4` (`NET-DMZ`), and `vmbr2` (`NET-WAN`) with `ip_forward=1`.
2. **Implement**: Edit `/etc/network/interfaces` on `fw` (Section H.1), create `/etc/sysctl.d/99-lks-router.conf` (Section H.2), and apply:
   ```bash
   sudo ifup ens19 ens20 ens21
   sudo sysctl --system
   ```
3. **Verify**:
   ```bash
   ip -br -4 addr show
   sysctl -n net.ipv4.ip_forward
   ```

### Lesson 2: Test End-to-End Routing Across `NET-INT`, `NET-DMZ`, and `NET-WAN`

1. **Observe & Verify** from `int-mail` (`10.0.1.10`):
   ```bash
   traceroute -n -I 10.0.2.10       # NET-INT -> fw -> NET-DMZ (web-lb, 2 hops)
   traceroute -n -I 200.200.200.100 # NET-INT -> fw -> NET-WAN (client, 2 hops)
   ```
2. **Inspect Packet Rewrite**: Capture simultaneously on `fw` `ens19` and `ens20` (`sudo tcpdump -i any -nn -e icmp`) while pinging `10.0.2.10` from `10.0.1.10`. Observe `TTL` drop from `64` to `63`, MAC addresses change at `fw`, and `SrcIP=10.0.1.10` / `DstIP=10.0.2.10` remain unchanged.

---

## J. Verification

Run from `int-mail.nusantara.id` (`10.0.1.10`):
```bash
ping -c 2 10.0.1.254       # NET-INT gateway (fw)
ping -c 2 10.0.2.10        # NET-DMZ host (web-lb) across fw
ping -c 2 200.200.200.100  # NET-WAN host (client) across fw
traceroute -n -I 200.200.200.100
```
**Expected**: All pings succeed; `traceroute` shows Hop 1 = `10.0.1.254`, Hop 2 = `200.200.200.100` (and **never** `172.20.0.x`!).

---

## K. Failure Injection

1. **Fault 1 (Disabled Forwarding)**: On `fw`, run `sudo sysctl -w net.ipv4.ip_forward=0`. Observe that `int-mail` can still ping `10.0.1.254` (`fw` local interface), but pings to `10.0.2.10` (`web-lb`) and `200.200.200.100` (`client`) silently fail.
2. **Fault 2 (Asymmetric Return Path / Missing Gateway)**: On `client`, delete the default route (`sudo ip route del default`). Run `sudo tcpdump -i ens21 -nn icmp` on `fw` and `sudo tcpdump -i ens19 -nn icmp` on `client` while `int-mail` pings `client`. Observe Echo Requests arrive at `client`, but Echo Replies never return via `200.200.200.254`.

---

## L. Troubleshooting

1. **Define symptom**: Inter-zone traffic (`NET-INT -> NET-DMZ` or `NET-INT -> NET-WAN`) fails while intra-zone ping works.
2. **Verify `ip_forward`**: `cat /proc/sys/net/ipv4/ip_forward` on `fw` (must be `1`).
3. **Check `fw` routing table**: `ip route show` (are `10.0.1.0/24`, `10.0.2.0/24`, `200.200.200.0/24` connected on `ens19`, `ens20`, `ens21`?).
4. **Check client default gateway**: `ip route get <remote_ip>` on `int-mail`/`web-lb` (must show `via 10.0.1.254 dev ens19` or `via 10.0.2.254 dev ens19`, NOT `ens18`).
5. **Check return route**: `ip route get <client_ip>` on destination (`client` or `web-lb`).
6. **Trace hop-by-hop**: `traceroute -n -I <dst_ip>` (identifies exact hop where packets stop).
7. **Dual-interface `tcpdump` on `fw`**: `sudo tcpdump -i any -nn 'icmp and host <dst_ip>'` (shows whether packet enters `ens19` and exits `ens20`).
8. **Check `rp_filter` drops**: `nstat -az TcpExt* IpExt*` or `sysctl -a | grep rp_filter`.
9. **Check `INT-MGMT` leakage**: Ensure `172.20.0.0/24` has no `gateway` line on any VM.
10. **Remediate & verify**: Fix route/sysctl, re-run `traceroute` and `ping`, then snapshot `m03-routing-verified` on all 6 VMs.

---

## M. Knowledge Check

1. **Level 1**: Which kernel parameter enables Layer 3 routing between interfaces on Linux?
   - *Answer*: `net.ipv4.ip_forward = 1` (`/proc/sys/net/ipv4/ip_forward`).
2. **Level 2**: When `fw.nusantara.id` forwards a packet from `int-mail` (`10.0.1.10`) to `web-lb` (`10.0.2.10`), which header fields change and which stay identical?
   - *Answer*: Source/Destination MACs are rewritten to `fw` `ens20` -> `web-lb` `ens19`, IPv4 `TTL` is decremented by 1, and IPv4 Header Checksum is recalculated. `SrcIP` and `DstIP` stay identical (without NAT).
3. **Level 3**: Why must `ens18` (`vmbr1` `INT-MGMT` `172.20.0.0/24`) have no `gateway` directive in `/etc/network/interfaces`?
   - *Answer*: A default gateway on `ens18` would conflict with the data-plane default gateway on `ens19`, causing data-plane traffic to leak onto the management/assessment network and inducing asymmetric routing.
4. **Level 4**: A packet arrives on `fw` `ens19` (`NET-INT`) with `SrcIP=10.0.2.10` (a `NET-DMZ` IP). With `rp_filter=1`, what does the Linux kernel do and why?
   - *Answer*: Drops it immediately as a spoofed/asymmetric packet, because the kernel's reverse-path route lookup for `10.0.2.10` points to `ens20` (`NET-DMZ`), not `ens19` (`NET-INT`).
5. **Level 5**: Why does `int-mail` (`10.0.1.10`) fail to receive replies from `client` (`200.200.200.100`) if `client` lacks a route to `10.0.1.0/24`, even though `fw` can reach `client`?
   - *Answer*: Routing is **stateless and directional**. `fw` knows how to reach `200.200.200.100`, and `client` receives `SrcIP=10.0.1.10`, but without NAT or a return route (`default` or `10.0.1.0/24 via 200.200.200.254`), `client` has no route back to `10.0.1.10`.

---

## N. Practical Challenge

1. Temporarily inject a `/25` more-specific route on `fw` or `client` to demonstrate **longest-prefix match** overriding a `/24` route, verify with `ip route get`, and then remove it.
2. Capture a full `NET-INT -> fw -> NET-DMZ` TCP connection (`nc -l -p 8080` on `web-01` `10.0.2.11`, `nc 10.0.2.11 8080` from `int-mail` `10.0.1.10`) using `sudo tcpdump -i any -nn -e 'port 8080'` on `fw`, and annotate the 3-way handshake (`SYN`, `SYN-ACK`, `ACK`) showing both ingress (`ens19`) and egress (`ens20`) frames.

---

## O. Acceptance Criteria

- [ ] `fw.nusantara.id` has `net.ipv4.ip_forward = 1` persisted in `/etc/sysctl.d/99-lks-router.conf`.
- [ ] `int-mail` (`NET-INT` `10.0.1.10`) can `ping` and `traceroute` to `web-lb`/`web-01`/`web-02` (`NET-DMZ` `10.0.2.10`–`.12`) and `client` (`NET-WAN` `200.200.200.100`) through `fw.nusantara.id` (`10.0.1.254`).
- [ ] Zero data-plane packets traverse `vmbr1` (`INT-MGMT`: `172.20.0.0/24`).
- [ ] All 6 VMs have a verified `m03-routing-verified` Proxmox snapshot.

---

## P. Further Reading

- Linux Kernel Documentation — *IP Sysctl* (`Documentation/networking/ip-sysctl.rst`): `https://docs.kernel.org/networking/ip-sysctl.html`
- RFC 1812 — *Requirements for IP Version 4 Routers*
- Linux `man` pages: `sysctl(8)`, `sysctl.conf(5)`, `ip-route(8)`, `ip-rule(8)`
