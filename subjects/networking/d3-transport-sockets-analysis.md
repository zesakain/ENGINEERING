# D3: Transport Layer (TCP/UDP), BSD Sockets, and Packet Analysis

**Domain:** D — Network Engineering  
**Module:** D3  
**Status:** Complete  
**Prerequisites:** D1 (Ethernet), D2 (IP Addressing & ICMP)  

---

## 1. Introduction and Problem Definition

Layer 3 (IP) provides best-effort, connectionless, host-to-host packet delivery: packets may arrive out of order, be duplicated, be dropped under congestion, or arrive faster than an application can `read()` them. Furthermore, a single host runs dozens of concurrent network processes.

### Problems Solved by Layer 4 (Transport Layer)
1. **Process-to-Process Multiplexing:** 16-bit source and destination **ports** (`0–65535`) combined with L3 IPs and L4 protocol form a **5-tuple** `(proto, src_ip, src_port, dst_ip, dst_port)` identifying each communication channel.
2. **Reliable, Ordered Byte-Stream Delivery (TCP):** Sequence numbers, cumulative/selective acknowledgments, timers, and retransmissions recover from packet loss and reordering.
3. **Flow Control & Congestion Control (TCP):** **Sliding Window** prevents a fast sender from overflowing a slow receiver's kernel buffer (`rcvwnd`), while **Congestion Control** (`cwnd`) prevents senders from collapsing intermediate router queues.
4. **Low-Overhead, Unordered Datagram Delivery (UDP):** Real-time media, DNS, and QUIC/WireGuard require minimal framing (8 bytes) without head-of-line blocking or handshake latency.
5. **Userspace-to-Kernel Abstraction (BSD Sockets):** Standardizes how applications allocate buffers, bind ports, listen for connections, and inspect kernel socket state (`ss`) or wire captures (`tcpdump`).

---

## 2. History and Terminology

### Evolution
- **1974–1981 (RFC 793, RFC 768):** Vint Cerf and Bob Kahn split the original NCP/TCP into IP (network) and **TCP** (reliable stream) / **UDP** (datagrams). **RFC 9293 (2022)** consolidated decades of TCP updates into the modern specification.
- **1983 (4.2BSD):** Introduced the **BSD Socket API** (`socket()`, `bind()`, `listen()`, `accept()`, `connect()`, `send()`, `recv()`), adopted universally by Linux and POSIX systems.
- **1988–Present (TCP Congestion Control):** Van Jacobson's Tahoe/Reno algorithms saved the Internet from congestion collapse; Linux later adopted **CUBIC** (RFC 8312/9438, default since 2.6.19) and **BBR** (Bottleneck Bandwidth and RTT, Google, kernel 4.9+).
- **1992–1993 (`libpcap` / BPF):** Lawrence Berkeley National Laboratory created **BSD Packet Filter (BPF)** and `tcpdump`, enabling zero-copy in-kernel packet filtering.

### Canonical Vocabulary
| Term | Definition |
| :--- | :--- |
| **5-Tuple** | `(Protocol, Src IP, Src Port, Dst IP, Dst Port)` uniquely identifying a flow |
| **MSS** | Maximum Segment Size (max TCP payload in bytes; typically `MTU - 40` IPv4 / `MTU - 60` IPv6) |
| **ISN** | Initial Sequence Number (cryptographically randomized at `SYN` to prevent spoofing) |
| **SACK** | Selective Acknowledgment (RFC 2018; allows acknowledging non-contiguous received blocks) |
| **cwnd / rwnd** | Congestion Window (network-side limit) / Receive Window (receiver buffer limit) |
| **2MSL / TIME_WAIT** | Twice Maximum Segment Lifetime (60 s fixed on Linux) preventing delayed duplicate segments from corrupting new connections |
| **sk_buff (`skb`)** | Linux kernel's core packet buffer structure passed across NIC drivers and protocol stacks |
| **BPF** | Berkeley Packet Filter (in-kernel bytecode VM used by `tcpdump` capture filters) |

---

## 3. Fundamentals

### TCP Header (RFC 793 / 9293 — 20 Bytes Minimum)
```
 0                   1                   2                   3
 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|          Source Port          |       Destination Port        |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                        Sequence Number                        |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                    Acknowledgment Number                      |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|  Data |       |C|E|U|A|P|R|S|F|                               |
| Offset| Rsrvd |W|C|R|C|S|S|Y|I|            Window             |
|       |       |R|E|G|K|H|T|N|N|                               |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|           Checksum            |         Urgent Pointer        |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                    Options (MSS, WScale, SACK, TS)            |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
```

### UDP Header (RFC 768 — 8 Bytes Fixed)
```
 0                   1                   2                   3
 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|          Source Port          |       Destination Port        |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|            Length             |           Checksum            |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
```
- **UDP Checksum:** Optional in IPv4 (`0` = disabled), **mandatory** in IPv6 (RFC 8200). Covers a pseudo-header (Src/Dst IP, Protocol `17`, UDP Length) + UDP header + payload.

### Port Ranges (RFC 6335)
- **Well-Known / System (`0–1023`):** Requires `CAP_NET_BIND_SERVICE` (or `root`) on Linux (unless `net.ipv4.ip_unprivileged_port_start` is lowered).
- **Registered (`1024–49151`):** Assigned to user services (e.g., `3306` MySQL, `5432` PostgreSQL).
- **Ephemeral / Dynamic (`49152–65535` IANA; `32768–60999` Linux default):** Read from `/proc/sys/net/ipv4/ip_local_port_range`.

### TCP 3-Way Handshake & Sequence/Ack Math
```mermaid
sequenceDiagram
    participant C as Client (CLOSED -> ESTABLISHED)
    participant S as Server (LISTEN -> ESTABLISHED)
    C->>S: SYN (Seq=1000, MSS=1460, WScale=7, SACK_PERM)
    S->>C: SYN-ACK (Seq=5000, Ack=1001, MSS=1460, WScale=7)
    C->>S: ACK (Seq=1001, Ack=5001)
    Note over C,S: Data Transfer: Client sends 100 bytes
    C->>S: PSH-ACK (Seq=1001, Ack=5001, Len=100)
    S->>C: ACK (Seq=5001, Ack=1101)
```
- **Rule:** `SYN` and `FIN` each consume **1 sequence number** even with 0 payload bytes. Data segments advance `Seq` by `Len`. `Ack` always equals the *next expected byte*.

### TCP 11-State Finite State Machine (FSM)
```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> LISTEN: passive open
    CLOSED --> SYN_SENT: active open (send SYN)
    LISTEN --> SYN_RCVD: recv SYN / send SYN+ACK
    SYN_SENT --> ESTABLISHED: recv SYN+ACK / send ACK
    SYN_RCVD --> ESTABLISHED: recv ACK
    ESTABLISHED --> FIN_WAIT_1: close() / send FIN
    FIN_WAIT_1 --> FIN_WAIT_2: recv ACK
    FIN_WAIT_2 --> TIME_WAIT: recv FIN / send ACK
    TIME_WAIT --> CLOSED: 2MSL timeout (60s)
    ESTABLISHED --> CLOSE_WAIT: recv FIN / send ACK
    CLOSE_WAIT --> LAST_ACK: close() / send FIN
    LAST_ACK --> CLOSED: recv ACK
```
- **`CLOSE_WAIT` Leak:** Indicates the *local application* received `FIN` from the peer (kernel ACKed it) but forgot to call `close()` on the socket—an application bug, not a network issue!
- **`TIME_WAIT` Accumulation:** Normal on the side that initiates active `close()` (e.g., HTTP clients or reverse proxies). Reusing connections via HTTP keep-alive or `SO_REUSEADDR` avoids ephemeral port exhaustion.

---

## 4. Architecture

### Linux Socket Buffers, Queues, and Congestion Control
1. **Server `listen(fd, backlog)` Queues:**
   - **SYN Queue (`tcp_max_syn_backlog`):** Holds half-open `SYN_RCVD` sockets awaiting final `ACK`. Protected against SYN floods by **SYN Cookies** (`net.ipv4.tcp_syncookies = 1`).
   - **Accept Queue (`min(backlog, net.core.somaxconn)`):** Holds fully `ESTABLISHED` sockets waiting for the application to call `accept()`. If full, new `ACK`s are dropped or `RST`ed (`ListenOverflows` / `ListenDrops` in `nstat -az`).
2. **Sliding Window & Congestion Control:**
   - Effective send window = `min(cwnd, rwnd)`.
   - **Window Scaling (RFC 7323):** Shifts the 16-bit window field left by `0–14` bits, scaling max window from `64 KB` to `1 GB` for high-BDP (Bandwidth-Delay Product) links.
   - **Slow Start $\to$ Congestion Avoidance:** `cwnd` doubles every RTT until reaching `ssthresh` or packet loss.
   - **CUBIC vs. BBR:** CUBIC reacts to *packet loss* (halving/reducing `cwnd` by 0.7x), which underperforms on lossy wireless/WAN links. **BBR** estimates bottleneck bandwidth and minimum RTT continuously without waiting for buffer-fill packet loss.

---

## 5. Internal Mechanisms

### `sk_buff` and Socket Memory Accounting
- Every packet in the Linux kernel is wrapped in a `struct sk_buff` (`skb`), containing pointers (`head`, `data`, `tail`, `end`) that allow headers to be pushed/pulled in $O(1)$ without copying payload bytes.
- Socket receive/send buffers (`sk_rmem_alloc` / `sk_wmem_queued`) are bounded by `net.ipv4.tcp_rmem` (`min default max`, e.g., `4096 131072 6291456`) and `net.core.rmem_max`.
- **Zero Window:** When an application stops calling `recv()`, `sk_rmem_alloc` hits `rcvbuf`, and the kernel advertises `Win=0` in ACKs, pausing the sender until space frees up (`Window Update`).

---

## 6. Dependencies

| Dependency | Component | Why It Is Required |
| :--- | :--- | :--- |
| **Kernel Subsystems** | `net/ipv4/tcp*.c`, `udp.c`, `net/core/sock.c`, `net/packet/af_packet.c` | Transport state machines, socket queues, `AF_PACKET` raw capture |
| **Kernel Diag Modules** | `tcp_diag`, `udp_diag`, `inet_diag` | Netlink `SOCK_DIAG` interface queried by `ss` |
| **Userspace Libraries** | `libpcap` | Compiles capture filters to BPF bytecode and reads `AF_PACKET` ring |
| **Tools** | `iproute2` (`ss`), `tcpdump`, `tshark` / `wireshark` | Socket inspection and packet capture/dissection |
| **Capabilities** | `CAP_NET_RAW`, `CAP_NET_ADMIN` | Opening `AF_PACKET` promiscuous sockets in `tcpdump` |

---

## 7. Command-Line Interface

### Tool 1: `ss` (Socket Statistics)
1. **Binary identity:** `/usr/sbin/ss`, package `iproute2`.
2. **Purpose & problem solved:** Fast Netlink-based replacement for deprecated `netstat` (which parsed `/proc/net/tcp` slowly on busy servers).
3. **Syntax grammar:** `ss [ OPTIONS ] [ FILTER ]` (e.g., `ss -tulnp`, `ss -tin state established '( dport = :443 )'`).
4. **Options & modifiers:**
   - `-t` / `-u` / `-x` / `-w`: TCP / UDP / UNIX domain / RAW sockets.
   - `-l` / `-a`: Listening only (`-l`) vs. all (`-a`, listening + established + time-wait).
   - `-n`: Numeric ports/IPs (skip DNS & `/etc/services` lookups).
   - `-p`: Show owning PID and process name (requires `root` for other users' processes).
   - `-i`: Internal TCP info (`cwnd`, `rtt`, `retrans`, `pacing_rate`, `cubic`/`bbr`).
   - `-m` / `-e`: Socket memory (`skmem:(r...,rb...,t...,tb...)`) and extended UID/inode info.
   - `-s`: Summary counts across all states.
5. **Input:** CLI flags and `ss` filter expressions (`state`, `dport`, `sport`, `src`, `dst`).
6. **Output:** Tabular socket list to `stdout`; `stderr` on invalid filter syntax.
7. **Side effects:** Read-only (except `ss -K` which forcefully destroys matching sockets via `SOCK_DESTROY`).
8. **Permissions:** Unprivileged for basic listing; `root` / `CAP_DAC_READ_SEARCH` + `CAP_SYS_PTRACE` needed to resolve `-p` PIDs of other users, `CAP_NET_ADMIN` for `-K`.
9. **Exit status:** `0` success; `1` syntax error; `2` Netlink error.
10. **Verification:** Cross-check `ss -s` against `/proc/net/sockstat` and `nstat -az`.
11. **Error diagnosis:** Empty PID column with `-p` means insufficient privileges (`sudo ss -tulnp`).
12. **Discovery:** `ss --help`, `man 8 ss`.
13. **Distribution/version notes:** Identical `iproute2` behavior on Debian/Ubuntu and RHEL 8/9.

### Tool 2: `tcpdump`
1. **Binary identity:** `/usr/bin/tcpdump` (or `/usr/sbin/tcpdump`), package `tcpdump`.
2. **Purpose & problem solved:** Captures, filters (in-kernel via BPF), and decodes live network frames or `.pcap` files.
3. **Syntax grammar:** `tcpdump [ OPTIONS ] [ 'BPF_EXPRESSION' ]`.
4. **Options & modifiers:**
   - `-i <iface|any>`: Interface to capture on (`any` uses Linux cooked SLL2 header).
   - `-nn`: Do not resolve hostnames OR port names (critical for speed and accuracy).
   - `-e`: Print L2 Ethernet MAC headers and 802.1Q VLAN tags.
   - `-v` / `-vv` / `-vvv`: Increase protocol decode verbosity (TTL, IP ID, TCP options).
   - `-s 0` (default in modern versions = `262144`): Snaplen (capture full packet, no truncation).
   - `-w <file.pcap>` / `-r <file.pcap>`: Write raw binary pcap (zero-decode overhead) / read pcap.
   - `-c N`: Exit after capturing `N` packets.
   - `-X` / `-A`: Hex+ASCII / ASCII-only payload dump.
5. **Input:** Live NIC via `AF_PACKET` or `-r file.pcap`; BPF filter expression as trailing argument.
6. **Output:** Decoded packet summaries to `stdout` (or raw pcap to `-w` file); capture stats (`packets captured`, `packets received by filter`, `packets dropped by kernel`) to `stderr`.
7. **Side effects:** Puts NIC into **promiscuous mode** (unless `-p` is passed); heavy captures without BPF filters can drop packets or fill disk.
8. **Permissions:** Requires `root` or `CAP_NET_RAW` + `CAP_NET_ADMIN` (on Debian/Ubuntu, members of `pcap` or `wireshark` group can be granted dumpcap access).
9. **Exit status:** `0` clean exit; `1` error (invalid BPF, missing interface, permission denied).
10. **Verification:** Check `0 packets dropped by kernel` on exit; verify `-r out.pcap` opens cleanly in `tshark`/`wireshark`.
11. **Error diagnosis:** `SIOCETHTOOL(ETHTOOL_GET_TS_INFO)` warnings or `Permission denied` (check AppArmor on Ubuntu when writing `-w /tmp/...` or reading outside `/home`).
12. **Discovery:** `tcpdump --help`, `man 8 tcpdump`, `man 7 pcap-filter`.
13. **Distribution/version notes:** Ubuntu enforces an AppArmor profile (`/etc/apparmor.d/usr.bin.tcpdump`) restricting file paths; RHEL uses standard DAC + SELinux (`netutils_t`).

---

## 8. Configuration Language

### 1. Kernel Transport Tuning: `/etc/sysctl.d/*.conf`
- **Parser & Reload:** `systemd-sysctl` at boot; `sysctl --system` or `sysctl -p <file>` at runtime.
- **Syntax:** `key = value`, `#` or `;` comments, lexicographical precedence (`99-custom.conf` overrides `10-*.conf`).
- **Validation:** `sysctl -p --dry-run` (or test key existence in `/proc/sys/`). Unknown keys fail with `sysctl: cannot stat /proc/sys/...: No such file or directory`.

```ini
# /etc/sysctl.d/99-tcp-tuning.conf
net.core.somaxconn = 4096
net.ipv4.tcp_max_syn_backlog = 8192
net.ipv4.tcp_congestion_control = bbr
net.core.default_qdisc = fq
net.ipv4.tcp_tw_reuse = 1
```

### 2. BPF Capture Filters (`tcpdump`) vs. Wireshark Display Filters
| Aspect | Capture Filter (`libpcap` / BPF) | Display Filter (`Wireshark` / `tshark`) |
| :--- | :--- | :--- |
| **When Applied** | In-kernel *before* copying to userspace | Userspace *after* capture, during dissection |
| **Syntax** | `host 10.0.0.1 and (tcp port 443 or udp port 53)` | `ip.addr == 10.0.0.1 && (tcp.port == 443 || udp.port == 53)` |
| **Capabilities** | Fast; L2–L4 offsets (`tcp[tcpflags] & tcp-syn != 0`) | Deep L7 dissection (`http.request.method == "POST"`, `tls.handshake.type == 1`, `tcp.analysis.retransmission`) |

---

## 9. Installation and Implementation

- **Debian / Ubuntu:** `sudo apt install iproute2 tcpdump tshark` (`ss` is in `iproute2`).
- **RHEL / Rocky / AlmaLinux:** `sudo dnf install iproute tcpdump wireshark-cli`.
- **Non-root Capture (Best Practice):** Instead of running GUI Wireshark as `root`, add your user to the `wireshark` group (`sudo usermod -aG wireshark $USER`) so `dumpcap` runs with minimal `CAP_NET_RAW,CAP_NET_ADMIN` file capabilities.

---

## 10. Verification

| Check | Command | Healthy Indicator |
| :--- | :--- | :--- |
| **Listening Services** | `ss -tulnp` | Expected daemon bound to `0.0.0.0:port` or `[::]:port` (not `127.0.0.1` if remote access needed) |
| **TCP Congestion & RTT** | `ss -tin dst 192.0.2.10` | `bbr` or `cubic`, low `rtt`, `retrans:0/0` |
| **Accept Queue Drops** | `nstat -az TcpExtListenOverflows TcpExtListenDrops` | Both counters `0` |
| **3-Way Handshake** | `tcpdump -ni any -c 3 'tcp[tcpflags] & tcp-syn != 0'` | `[S]`, `[S.]`, `[.]` sequence completes |

---

## 11. Troubleshooting

### Systematic Packet Analysis Workflow
1. **Verify Socket Exists (`ss -tulnp`):** Is the server actually listening on the right IP/port? (`127.0.0.1` vs `0.0.0.0`).
2. **Capture on Both Sides (`tcpdump -nn -i <if>`):**
   - `SYN` sent, no reply $\to$ Firewall drop, routing issue, or host down.
   - `SYN` sent, `RST` (`[R.]`) received immediately $\to$ Port closed (no listener) or active firewall `REJECT`.
   - `SYN` sent, `SYN-ACK` received, no final `ACK` $\to$ Asymmetric routing or client firewall.
3. **Diagnose Mid-Connection Stalls:**
   - **Zero Window (`win 0`):** Receiver application is blocked (CPU/disk/lock contention) and not calling `read()`.
   - **Duplicate ACKs (`3 dup ACKs`) + Fast Retransmit:** Packet loss on the path.
   - **RTO (Retransmission Timeout, exponential backoff 0.2s $\to$ 0.4s $\to$ 0.8s):** Severe blackhole or tail loss.
   - **High `CLOSE_WAIT` count in `ss -s`:** Application failing to close sockets.

---

## 12. Security

- **SYN Flood Mitigation:** Enable `net.ipv4.tcp_syncookies = 1` (encodes connection state into the `SYN-ACK` ISN so no memory is allocated until the client returns a valid `ACK`).
- **Ephemeral Port Randomization & Sequence Randomization:** Linux uses SipHash for ISN generation (RFC 6528) to prevent blind TCP spoofing/hijacking.
- **Least-Privilege Packet Capture:** Never run `wireshark` as `root`; capture to `.pcap` on production servers using `tcpdump -w` (with `-C` file rotation and `-W` max files) and analyze offline on a workstation.

---

## 13. Advanced Engineering

- **BDP (Bandwidth-Delay Product) Sizing:** On a `10 Gbps` link with `50 ms` RTT, $\text{BDP} = 10 \times 10^9 \text{ bps} \times 0.05 \text{ s} / 8 = 62.5 \text{ MB}$. Default Linux `tcp_rmem` max (`6 MB`) caps single-stream throughput to $6 \text{ MB} / 0.05 \text{ s} = 960 \text{ Mbps}$! Raising `net.ipv4.tcp_rmem` and `tcp_wmem` max to `67108864` (64 MB) + `rmem_max`/`wmem_max` unlocks full 10 Gbps single-flow speed.
- **Ephemeral Port Exhaustion on Proxies:** A reverse proxy connecting to one backend `IP:port` is limited by `ip_local_port_range` (~28,000 ports) if all connections share one source IP. Mitigate with HTTP connection pooling, multiple backend ports/IPs, or `IP_BIND_ADDRESS_NO_PORT` (`SO_REUSEADDR`).

---

## 14. Laboratory: Socket State Inspection, `tcpdump` Capture, and `RST` / `Zero-Window` Fault Injection

1. **Learning Objective:** Capture a TCP 3-way handshake and data transfer in namespaces, inspect `ss -tin`, and diagnose a closed-port `RST` and an `Accept Queue` / firewall drop.
2. **Required Knowledge:** D1, D2, `ss`, `tcpdump`.
3. **Required Environment:** Linux host with `iproute2`, `tcpdump`, `python3` (or `nc`), `nftables`.
4. **Topology:** `[ns-cli (10.3.0.10/24)] <---> [ns-srv (10.3.0.20/24)]`
5. **Addressing Plan:** `ns-cli`: `10.3.0.10/24`; `ns-srv`: `10.3.0.20/24`.
6. **Initial Conditions:** Clean namespaces.
7. **Tasks:**
   ```bash
   sudo ip netns add ns-cli && sudo ip netns add ns-srv
   sudo ip link add v-cli type veth peer name v-srv
   sudo ip link set v-cli netns ns-cli && sudo ip link set v-srv netns ns-srv
   sudo ip netns exec ns-cli ip addr add 10.3.0.10/24 dev v-cli
   sudo ip netns exec ns-cli ip link set v-cli up
   sudo ip netns exec ns-srv ip addr add 10.3.0.20/24 dev v-srv
   sudo ip netns exec ns-srv ip link set v-srv up

   # Start TCP listener on port 8080 in ns-srv
   sudo ip netns exec ns-srv python3 -m http.server 8080 &
   # Start tcpdump in background
   sudo ip netns exec ns-srv tcpdump -nn -i v-srv -w /tmp/d3_lab.pcap &
   TCPDUMP_PID=$!
   sleep 1
   sudo ip netns exec ns-cli curl -s http://10.3.0.20:8080 >/dev/null
   sudo kill $TCPDUMP_PID
   ```
8. **Expected Behavior:** `tcpdump -nn -r /tmp/d3_lab.pcap` displays `[S]`, `[S.]`, `[.]`, `HTTP GET`, `[F.]`, `[F.]`, `[.]`.
9. **Verification Commands:**
   ```bash
   sudo ip netns exec ns-srv ss -tulnp
   tcpdump -nn -r /tmp/d3_lab.pcap
   ```
10. **Failure Scenario (Fault Injection — Closed Port `RST` vs. Silent Firewall Drop):**
    - Test 1 (Closed Port): `sudo ip netns exec ns-cli curl -v http://10.3.0.20:9999` $\to$ immediate `Connection refused` (`[R.]` returned by `ns-srv` kernel).
    - Test 2 (Silent Drop): Block port 8080 in `ns-srv`:
      `sudo ip netns exec ns-srv nft add table inet f && sudo ip netns exec ns-srv nft add chain inet f in '{ type filter hook input priority 0; }' && sudo ip netns exec ns-srv nft add rule inet f in tcp dport 8080 drop`
      Run `curl --connect-timeout 5 http://10.3.0.20:8080` $\to$ hangs with `SYN` retransmissions (`[S]` at 0s, 1s, 3s) until timeout!
11. **Systematic Troubleshooting Guide:** Compare `tcpdump` output of Test 1 (instant `RST, ACK`) vs Test 2 (repeated `SYN` with exponential backoff and zero reply).
12. **Cleanup and Recovery:**
    ```bash
    sudo pkill -f "http.server 8080" || true
    sudo ip netns del ns-cli && sudo ip netns del ns-srv
    rm -f /tmp/d3_lab.pcap
    ```
13. **Further Experiments:** Use `ss -tin` during a large `iperf3` or `dd | nc` transfer between `ns-cli` and `ns-srv` to watch `cwnd` and `rtt` evolve in real time.

---

## 15. Assessment

| Level | Evaluation Prompt |
| :--- | :--- |
| **Level 1 (Recall)** | State the sizes of the minimum TCP and UDP headers and list the 3 packets of a TCP handshake. |
| **Level 2 (Comprehension)** | Explain the difference between `CLOSE_WAIT` and `TIME_WAIT`, and which side of a connection enters each. |
| **Level 3 (Application)** | Write an `ss` command to show all `ESTABLISHED` TCP sockets to port 443 with internal congestion/RTT metrics, and a `tcpdump` command to capture only TCP `SYN` or `RST` packets on `eth0`. |
| **Level 4 (Analysis)** | Given a capture showing repeated `TCP ZeroWindow` packets from a database server, isolate whether the bottleneck is the network, the kernel, or the database process. |
| **Level 5 (Architecture)** | Calculate the required `tcp_rmem`/`tcp_wmem` buffer sizes for a 40 Gbps WAN link with 80 ms RTT and justify choosing BBR over CUBIC. |

---

## 16. References

- **RFC 768:** *User Datagram Protocol (UDP)* (1980)
- **RFC 793 / RFC 9293:** *Transmission Control Protocol (TCP)* (1981 / 2022)
- **RFC 2018:** *TCP Selective Acknowledgment Options (SACK)* (1996)
- **RFC 5681:** *TCP Congestion Control* (2009)
- **RFC 6335:** *Internet Assigned Numbers Authority (IANA) Procedures for Port Numbers* (2011)
- **RFC 7323:** *TCP Extensions for High Performance (Window Scaling & Timestamps)* (2014)
- **Linux man-pages:** `ss(8)`, `tcpdump(8)`, `pcap-filter(7)`, `tcp(7)`, `socket(7)`
- **Linux Kernel Documentation:** `Documentation/networking/ip-sysctl.rst`
