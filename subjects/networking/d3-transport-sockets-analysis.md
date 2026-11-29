# D3: Transport Layer (TCP/UDP), BSD Sockets, and Packet Analysis

**Domain:** D — Network Engineering  
**Module:** D3  
**Status:** Complete  
**Prerequisites:** D1 (Ethernet), D2 (IP Addressing & ICMP)  

---

## 1. Introduction and Problem Definition

Layer 3 (IP) provides best-effort, connectionless, host-to-host packet delivery: packets may arrive out of order, be duplicated, be dropped under congestion, or arrive faster than an application can `read()` them. Furthermore, a single host runs dozens of concurrent network processes (`sshd`, `nginx`, `postgres`, `curl`) all sharing one IP address.

### Mental Model: Multiplexed Pipes vs. Postcards
- **UDP** is like sending numbered postcards: minimal overhead (8-byte header), no handshake, no delivery guarantee, no ordering. If postcard #2 is lost, postcard #3 is still delivered immediately to the application (**no head-of-line blocking**).
- **TCP** is like a bidirectional, ordered byte-stream pipe built on top of unreliable postcards: the sender and receiver kernels negotiate sequence numbers, buffer out-of-order segments, acknowledge received bytes, throttle speed when the receiver's buffer fills (**flow control**), and back off when network queues congest (**congestion control**).

### Problems Solved by Layer 4 (Transport Layer)
1. **Process-to-Process Multiplexing:** 16-bit source and destination **ports** (`0–65535`) combined with L3 IPs and L4 protocol form a **5-tuple** `(proto, src_ip, src_port, dst_ip, dst_port)` identifying each communication channel.
2. **Reliable, Ordered Byte-Stream Delivery (TCP):** Sequence numbers, cumulative/selective acknowledgments, timers, and retransmissions recover from packet loss and reordering.
3. **Flow Control & Congestion Control (TCP):** **Sliding Window** prevents a fast sender from overflowing a slow receiver's kernel buffer (`rwnd`), while **Congestion Control** (`cwnd`) prevents senders from collapsing intermediate router queues.
4. **Low-Overhead, Unordered Datagram Delivery (UDP):** Real-time media, DNS, and QUIC/WireGuard require minimal framing without handshake latency.
5. **Userspace-to-Kernel Abstraction (BSD Sockets):** Standardizes how applications allocate buffers, bind ports, listen for connections, and inspect kernel socket state (`ss`) or wire captures (`tcpdump`).

---

## 2. History and Terminology

### Evolution
- **1974–1981 (RFC 793, RFC 768):** Vint Cerf and Bob Kahn split the original NCP/TCP into IP (network) and **TCP** (reliable stream) / **UDP** (datagrams). **RFC 9293 (2022)** consolidated decades of TCP updates into the modern specification.
- **1983 (4.2BSD):** Introduced the **BSD Socket API** (`socket()`, `bind()`, `listen()`, `accept()`, `connect()`, `send()`, `recv()`), adopted universally by Linux and POSIX systems.
- **1988–Present (TCP Congestion Control):** Van Jacobson's Tahoe/Reno algorithms saved the Internet from congestion collapse; Linux later adopted **CUBIC** (RFC 8312/9438, default since 2.6.19) and **BBR** (Bottleneck Bandwidth and RTT, Google, kernel 4.9+).
- **1992–1993 (`libpcap` / BPF):** Lawrence Berkeley National Laboratory created **BSD Packet Filter (BPF)** and `tcpdump`, enabling zero-copy in-kernel packet filtering.

### Layer 4 State Machines and Flow Identification

Rather than reciting an acronym table, examine how the Linux kernel orchestrates reliable data streams and packet inspection across Layer 4:
- **Flow Disambiguation via the 5-Tuple**: The kernel tracks every transport conversation through five immutable coordinates: `(Protocol, Src IP, Src Port, Dst IP, Dst Port)`. This tuple hashes directly into the kernel's socket lookup tables.
- **Segment Sizing (`MSS`)**: The Maximum Segment Size (`MSS`) dictates the largest contiguous block of application data a TCP segment can carry, dynamically calculated as link `MTU - 40` bytes (for IPv4) or `MTU - 60` bytes (for IPv6).
- **Sequence Protection (`ISN` & `SACK`)**: During the 3-way handshake (`SYN`), the kernel generates a cryptographically randomized Initial Sequence Number (`ISN`) to neutralize connection hijacking. If packets drop in transit, Selective Acknowledgment (`SACK`, RFC 2018) allows the receiver to acknowledge non-contiguous received blocks, preventing wasteful retransmission of already received data.
- **Dynamic Transmission Windows (`cwnd` & `rwnd`)**: TCP throughput is governed by the minimum of two independent limits: the sender-calculated Congestion Window (`cwnd`, reflecting available network bandwidth) and the receiver-advertised Receive Window (`rwnd`, reflecting available socket buffer space).
- **Graceful Termination and Stray Packets (`TIME_WAIT` & `2MSL`)**: When a local endpoint initiates an active close (`FIN`), it lingers in the `TIME_WAIT` state for Twice Maximum Segment Lifetime (`2MSL`, 60 seconds on Linux), guaranteeing delayed in-flight duplicate packets dissipate before a new socket reuses the same 5-tuple.
- **Kernel Packet Pipelines (`sk_buff` & `BPF`)**: In Linux, packets are represented by `struct sk_buff` (`skb`). When running network diagnostics via `tcpdump`, the kernel compiles capture filter expressions into sandboxed Berkeley Packet Filter (`BPF`) bytecode, evaluating packet headers directly inside the driver before copying memory to userspace.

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
- **Sequence Arithmetic Rule:** `SYN` and `FIN` each consume **1 sequence number** even with `Len=0`. Data segments advance `Seq` by `Len`. `Ack` always equals the *next expected byte* (`1001 + 100 = 1101`).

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
- **`CLOSE_WAIT` Leak (Failure Mode):** Indicates the *local application* received `FIN` from the peer (kernel ACKed it) but forgot to call `close()` on the file descriptor—an application bug, not a network issue!
- **`TIME_WAIT` Accumulation:** Normal on the side that initiates active `close()` (e.g., HTTP clients or reverse proxies). Exists for $2\text{MSL}$ (60 s on Linux) so delayed duplicate packets from the old connection die in the network instead of corrupting a new connection on the same 4-tuple.

---

## 4. Architecture

### Linux Socket Buffers, Queues, and Congestion Control
1. **Server `listen(fd, backlog)` Queues:**
   - **SYN Queue (`tcp_max_syn_backlog`):** Holds half-open `SYN_RCVD` sockets awaiting final `ACK`. Protected against SYN floods by **SYN Cookies** (`net.ipv4.tcp_syncookies = 1`).
   - **Accept Queue (`min(backlog, net.core.somaxconn)`):** Holds fully `ESTABLISHED` sockets waiting for the application to call `accept()`. **Failure Mode:** If the application accepts too slowly, the Accept Queue overflows and new `ACK`s are dropped (`ListenOverflows` / `ListenDrops` in `nstat -az`), making clients hang after `SYN-ACK`.
2. **Sliding Window & Window Scaling (RFC 7323):**
   - Effective send window = $\min(\text{cwnd}, \text{rwnd})$ bytes in flight unacknowledged.
   - The 16-bit TCP `Window` header field caps at `65,535` bytes (~64 KB). **Window Scaling** negotiates a shift count $S \in [0, 14]$ in `SYN`/`SYN-ACK` so $\text{Effective Window} = \text{Window} \times 2^S$ (up to $65535 \times 2^{14} \approx 1\text{ GiB}$) for high-BDP links.
3. **Congestion Control Algorithms (CUBIC vs. BBR):**
   - **Slow Start $\to$ Congestion Avoidance:** `cwnd` starts at `IW10` (10 MSS $\approx 14.6$ KB) and grows by 1 MSS per ACK (doubling every RTT) until reaching `ssthresh` or packet loss.
   - **CUBIC (Loss-Based, RFC 9438):** Grows `cwnd` via a cubic function $W_{\text{cubic}}(t) = C(t - K)^3 + W_{\max}$ and reduces `cwnd` by $\beta_{\text{cubic}} = 0.7$ on packet loss. **Weakness:** On lossy WAN/wireless links, CUBIC mistakes random noise loss for congestion and throttles prematurely; on deep-buffered links, it fills queues until drop (**bufferbloat**).
   - **BBR (Model-Based):** Continuously estimates **Bottleneck Bandwidth ($\text{BtlBw}$)** and **Minimum RTT ($\text{RTprop}$)**, pacing packets at $\text{BtlBw}$ without waiting for buffer-fill packet loss. Requires `fq` (`net.core.default_qdisc = fq`) for accurate kernel packet pacing.

---

## 5. Internal Mechanisms

### `sk_buff` and Socket Memory Accounting
- Every packet in the Linux kernel is wrapped in a `struct sk_buff` (`skb`), containing four key pointers (`head`, `data`, `tail`, `end`). Adding a TCP, IP, or Ethernet header simply decrements `skb->data` in $O(1)$ without copying payload bytes!
- Socket receive/send buffers (`sk_rmem_alloc` / `sk_wmem_queued`) are auto-tuned between `min`, `default`, and `max` in `net.ipv4.tcp_rmem` (`4096 131072 6291456`) and bounded by `net.core.rmem_max`.
- **Zero Window (`win 0`):** When an application stops calling `recv()`, `sk_rmem_alloc` hits `rcvbuf`, and the kernel advertises `Win=0` in ACKs, pausing the sender until space frees up (`Window Update`).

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

### Quick Reference (13-Dimension Summary)

#### Tool 1: `ss` (`iproute2`)
1. **Binary identity:** `/usr/sbin/ss`, package `iproute2`.
2. **Purpose:** Fast Netlink (`SOCK_DIAG`) replacement for deprecated `netstat`.
3. **Syntax:** `ss [OPTIONS] [FILTER]`.
4. **Options:** `-t`/`-u`/`-x` (TCP/UDP/UNIX), `-l`/`-a` (listening/all), `-n` (numeric), `-p` (PID), `-i` (internal TCP metrics), `-m` (skmem), `-s` (summary).
5. **Input:** CLI flags and filter expressions (`state`, `dport`, `sport`, `src`, `dst`).
6. **Output:** Tabular socket list to `stdout`; `stderr` on invalid filter.
7. **Side effects:** Read-only (except `ss -K` which destroys sockets via `SOCK_DESTROY`).
8. **Permissions:** Unprivileged for basic listing; `root` needed for `-p` on other users' PIDs and `-K`.
9. **Exit codes:** `0` success; `1` syntax error; `2` Netlink error.
10. **Verification:** Cross-check `ss -s` against `/proc/net/sockstat` and `nstat -az`.
11. **Error diagnosis:** Empty PID column with `-p` = insufficient privileges.
12. **Discovery:** `ss --help`, `man 8 ss`.
13. **Distro notes:** Identical across Debian/Ubuntu and RHEL 8/9.

#### Tool 2: `tcpdump`
1. **Binary identity:** `/usr/bin/tcpdump`, package `tcpdump`.
2. **Purpose:** Captures, filters (in-kernel via BPF), and decodes live frames or `.pcap` files.
3. **Syntax:** `tcpdump [OPTIONS] ['BPF_EXPRESSION']`.
4. **Options:** `-i <iface|any>`, `-nn` (no DNS/port resolution), `-e` (L2 MAC/VLAN), `-v`/`-vv`, `-s 0` (full snaplen), `-w`/`-r` (pcap), `-c N`, `-X`/`-A`.
5. **Input:** Live NIC via `AF_PACKET` or `-r file.pcap`; BPF filter expression.
6. **Output:** Decoded summaries to `stdout` (or raw pcap to `-w`); capture/drop stats to `stderr`.
7. **Side effects:** Enables **promiscuous mode** (unless `-p`); unbuffered capture can drop packets or fill disk.
8. **Permissions:** `root` or `CAP_NET_RAW` + `CAP_NET_ADMIN`.
9. **Exit codes:** `0` clean exit; `1` error.
10. **Verification:** `0 packets dropped by kernel` on exit.
11. **Error diagnosis:** `Permission denied` on `-w` (check Ubuntu AppArmor `/etc/apparmor.d/usr.bin.tcpdump`).
12. **Discovery:** `tcpdump --help`, `man 8 tcpdump`, `man 7 pcap-filter`.
13. **Distro notes:** Ubuntu restricts `-w` paths via AppArmor; RHEL uses SELinux (`netutils_t`).

---

### Full 10-Part Command Pedagogy: `ss`

#### A. Problem & Motivation
On a server with 50,000 active sockets, legacy `netstat` parses `/proc/net/tcp` text files in userspace—taking seconds and stalling under load. `ss` queries the kernel's `inet_diag` Netlink interface directly in binary, returning thousands of sockets in milliseconds along with internal TCP state (`cwnd`, `rtt`, `retrans`).

#### B. Command Identity
- **Binary:** `/usr/sbin/ss`
- **Package:** `iproute2` (Debian/Ubuntu), `iproute` (RHEL)
- **Subsystem:** `NETLINK_SOCK_DIAG` (`tcp_diag`, `udp_diag`)

#### C. Syntax Grammar
```text
ss [ -t | -u | -x | -w ] [ -l | -a ] [ -n ] [ -p ] [ -i ] [ -m ] [ -e ] [ -s ] [ state STATE ] [ '( FILTER )' ]
```

#### D. Token-by-Token Explanation of a Real Command
Command:
```bash
sudo ss -tin state established '( dport = :443 or sport = :443 )'
```
- `sudo`: Ensures `-p` (if added) and all socket diagnostics are visible.
- `ss`: Invokes Socket Statistics.
- `-t`: Restrict to TCP sockets.
- `-i`: Show internal TCP info (`cubic`/`bbr`, `rtt`, `cwnd`, `pacing_rate`, `retrans`).
- `-n`: Numeric—do not resolve IPs to hostnames or `:443` to `https`.
- `state established`: Filter in-kernel to `ESTABLISHED` sockets only.
- `'( dport = :443 or sport = :443 )'`: Quoted `ss` filter expression matching destination or source port 443 (spaces inside parentheses and before `:` are **mandatory** in `ss` filter syntax!).

#### E. Engineering Decision Analysis
- **Always use `-n` in production:** Resolving thousands of remote IPs via DNS PTR stalls `ss`.
- **`ss -tulnp` vs `ss -tanp`:** Use `-l` (`-tulnp`) to audit what services are *listening* (`LISTEN` + UDP bound), and `-a` (`-tanp`) to inspect active connections, `CLOSE_WAIT` leaks, and `TIME_WAIT` counts.

#### F. Input / Output Semantics
- `Recv-Q` / `Send-Q` meaning changes by state!
  - In `LISTEN` state: `Recv-Q` = current Accept Queue depth; `Send-Q` = configured `backlog` (`min(backlog, somaxconn)`). If `Recv-Q == Send-Q`, the Accept Queue is full!
  - In `ESTABLISHED` state: `Recv-Q` = unread bytes waiting for application `recv()`; `Send-Q` = sent/queued bytes not yet ACKed by peer.

#### G. Reproducible Execution & Observation
```bash
$ sudo ss -tulnp
Netid State  Recv-Q Send-Q Local Address:Port  Peer Address:Port Process
tcp   LISTEN 0      4096   0.0.0.0:80          0.0.0.0:*         users:(("nginx",pid=1234,fd=6))
tcp   LISTEN 0      128    127.0.0.1:5432      0.0.0.0:*         users:(("postgres",pid=1400,fd=5))
```

#### H. Variations & Counterexamples
- **Summary of all socket states:** `ss -s`
- **Force-close a hung socket:** `sudo ss -K dst 192.0.2.50 dport = 443`
- **Counterexample (Missing Spaces in Filter):** `ss 'dport=:443'` fails with `ss: bison bellows (syntax error)`—`ss` requires spaces around `=` and inside `( ... )`.

#### I. Verification & Troubleshooting
- If `ss -tulnp` shows `127.0.0.1:5432`, remote clients cannot connect even with firewall rules open—the daemon is bound only to loopback.

#### J. Discovery & Transfer
- `man 8 ss` lists all 11 TCP states and filter operators (`le`, `ge`, `eq`, `ne`, `and`, `or`).

---

### Full 10-Part Command Pedagogy: `tcpdump`

#### A. Problem & Motivation
`ss` shows kernel socket state, but cannot tell you what actually crossed the wire (e.g., whether a `SYN` was dropped by an external firewall, whether `RST` arrived, or whether `ZeroWindow` stalled a transfer). `tcpdump` attaches an `AF_PACKET` socket with an in-kernel **BPF** filter to capture and decode raw frames.

#### B. Command Identity
- **Binary:** `/usr/bin/tcpdump`
- **Package:** `tcpdump`
- **Subsystem:** `AF_PACKET` + `libpcap` + in-kernel eBPF/cBPF JIT

#### C. Syntax Grammar
```text
tcpdump [ -i IFACE|any ] [ -nn ] [ -e ] [ -v|-vv ] [ -c COUNT ] [ -w FILE.pcap | -r FILE.pcap ] [ 'BPF_FILTER' ]
```

#### D. Token-by-Token Explanation of a Real Command
Command:
```bash
sudo tcpdump -nn -e -i eth0 -c 50 -w /tmp/cap.pcap 'host 192.0.2.10 and (tcp port 443 or icmp)'
```
- `sudo`: Grants `CAP_NET_RAW` + `CAP_NET_ADMIN`.
- `-nn`: Disables *both* DNS hostname resolution and `/etc/services` port name resolution.
- `-e`: Includes Layer 2 Ethernet MAC headers and 802.1Q VLAN tags in output.
- `-i eth0`: Binds to `eth0` (use `-i any` when debugging routing across multiple interfaces).
- `-c 50`: Automatically exits after 50 matching packets (prevents runaway disk fill).
- `-w /tmp/cap.pcap`: Writes raw binary frames to disk without expensive ASCII decoding (zero packet-drop overhead).
- `'host 192.0.2.10 and (tcp port 443 or icmp)'`: Single-quoted BPF filter compiled to kernel bytecode.

#### E. Engineering Decision Analysis
- **Always use `-w` on busy production servers:** Decoding packets to `stdout` over SSH is slow and causes `packets dropped by kernel`; worse, capturing SSH traffic *over* the SSH session you are viewing creates an infinite feedback loop unless filtered out (`not port 22`)!
- **Ring-buffer rotation for long captures:** Use `-C 100 -W 10` (10 rotating files of 100 MB each) so disk never fills.

#### F. Input / Output Semantics
- TCP flags in `tcpdump` output: `[S]` (`SYN`), `[S.]` (`SYN-ACK`), `[.]` (`ACK`), `[P.]` (`PSH-ACK`), `[F.]` (`FIN-ACK`), `[R]` / `[R.]` (`RST`).

#### G. Reproducible Execution & Observation
```bash
$ tcpdump -nn -r /tmp/cap.pcap
12:00:01.000100 IP 10.3.0.10.54322 > 10.3.0.20.8080: Flags [S], seq 1000, win 64240, options [mss 1460,sackOK,TS val 123 ecr 0,nop,wscale 7], length 0
12:00:01.000145 IP 10.3.0.20.8080 > 10.3.0.10.54322: Flags [S.], seq 5000, ack 1001, win 65160, options [mss 1460,sackOK,TS val 456 ecr 123,nop,wscale 7], length 0
12:00:01.000160 IP 10.3.0.10.54322 > 10.3.0.20.8080: Flags [.], ack 1, win 502, length 0
```
*(Note: By default `tcpdump` prints relative sequence/ack numbers after the handshake unless `-S` is passed!)*

#### H. Variations & Counterexamples
- **Capture only TCP SYN or RST packets:** `sudo tcpdump -nn -i any 'tcp[tcpflags] & (tcp-syn|tcp-rst) != 0'`
- **Counterexample (Unquoted Parentheses in Bash):** Running `tcpdump host 10.0.0.1 and (port 80 or port 443)` without quotes triggers `bash: syntax error near unexpected token '('`. Always single-quote BPF expressions.

#### I. Verification & Troubleshooting
- Always inspect the exit summary: `50 packets captured / 0 packets dropped by kernel`. Non-zero drops mean you must use `-w` or tighten the BPF filter.

#### J. Discovery & Transfer
- `man 7 pcap-filter` for complete BPF grammar; `tshark -r cap.pcap -Y 'tcp.analysis.retransmission'` for deep L4/L7 analysis.

---

## 8. Configuration Language

### 1. Kernel Transport Tuning: `/etc/sysctl.d/*.conf` — Character & Semantic Level
```ini
# /etc/sysctl.d/99-tcp-tuning.conf
net.core.somaxconn = 4096
net.ipv4.tcp_max_syn_backlog = 8192
net.ipv4.tcp_congestion_control = bbr
net.core.default_qdisc = fq
net.ipv4.tcp_tw_reuse = 1
```
- **Character-level lexical rules:**
  - `.` (dot): Maps directly to `/proc/sys/` directory hierarchy (`net.core.somaxconn` $\to$ `/proc/sys/net/core/somaxconn`).
  - `=` : Key-value separator (spaces around `=` are optional and trimmed).
  - `#` or `;`: Line comments.
  - **Multi-value keys:** Space-separated integers (`net.ipv4.tcp_rmem = 4096 131072 6291456`).
- **Semantic behavior & precedence:**
  - `systemd-sysctl` reads `/usr/lib/sysctl.d/*.conf`, `/run/sysctl.d/*.conf`, and `/etc/sysctl.d/*.conf` in **lexicographical order** (`99-*.conf` overrides `10-*.conf`).
  - Apply at runtime via `sudo sysctl --system` or `sudo sysctl -p /etc/sysctl.d/99-tcp-tuning.conf`.
  - **Failure Mode:** Setting `tcp_congestion_control = bbr` before `tcp_bbr` kernel module is loaded fails if `CONFIG_TCP_CONG_BBR` is modular (`modprobe tcp_bbr` first).

### 2. BPF Capture Filters (`tcpdump`) vs. Wireshark Display Filters
| Aspect | Capture Filter (`libpcap` / BPF) | Display Filter (`Wireshark` / `tshark`) |
| :--- | :--- | :--- |
| **When Applied** | In-kernel *before* copying to userspace | Userspace *after* capture, during dissection |
| **Syntax** | `host 10.0.0.1 and (tcp port 443 or udp port 53)` | `ip.addr == 10.0.0.1 && (tcp.port == 443 || udp.port == 53)` |
| **Byte-Offset Bitmask** | `tcp[tcpflags] & tcp-syn != 0` (`&` bitwise AND, `!=` comparison) | `tcp.flags.syn == 1` |
| **Capabilities** | Fast; L2–L4 offsets only | Deep L7 dissection (`http.request.method == "POST"`, `tls.handshake.type == 1`, `tcp.analysis.retransmission`) |

---

## 9. Installation and Implementation

- **Debian / Ubuntu:** `sudo apt update && sudo apt install -y iproute2 tcpdump tshark` (`ss` is in `iproute2`).
- **RHEL / Rocky / AlmaLinux:** `sudo dnf install -y iproute tcpdump wireshark-cli`.
- **Non-root Capture (Best Practice):** Instead of running GUI Wireshark as `root`, add your user to the `wireshark` group (`sudo usermod -aG wireshark $USER`) so `dumpcap` runs with minimal `CAP_NET_RAW,CAP_NET_ADMIN` file capabilities.

---

## 10. Verification and Validation

| Check | Command | Healthy Indicator (Validation Criteria) | Failure Indicator |
| :--- | :--- | :--- | :--- |
| **Listening Services** | `ss -tulnp` | Daemon bound to `0.0.0.0:port` or `[::]:port` | Bound to `127.0.0.1` (unreachable remotely) |
| **TCP Congestion & RTT** | `ss -tin dst 192.0.2.10` | `bbr` or `cubic`, low `rtt`, `retrans:0/0` | High `retrans` or `cwnd` collapsed to `1–2` |
| **Accept Queue Drops** | `nstat -az TcpExtListenOverflows TcpExtListenDrops` | Both counters `0` | Non-zero incrementing (increase `somaxconn` / app workers) |
| **3-Way Handshake** | `tcpdump -ni any -c 3 'tcp[tcpflags] & tcp-syn != 0'` | `[S]`, `[S.]`, `[.]` sequence completes | Repeated `[S]` with no `[S.]`, or immediate `[R.]` |

---

## 11. Troubleshooting

### 10-Step Structured Engineering Diagnostic Method (Transport & Sockets)
1. **Define the Symptom:** Connection refused (instant), connection timeout (hang), or mid-stream stall/slow throughput?
2. **Verify Local Listener (`ss -tulnp`):** Confirm daemon is `LISTEN`ing on the expected IP (`0.0.0.0` vs `127.0.0.1`) and port.
3. **Check Accept Queue Saturation:** In `ss -ltn`, compare `Recv-Q` vs `Send-Q` and check `nstat -az TcpExtListenOverflows`.
4. **Capture the Handshake (`tcpdump -nn -i <if>`):**
   - `SYN` sent, immediate `RST-ACK` (`[R.]`) $\to$ Port closed (no listener) or active firewall `REJECT`.
   - `SYN` sent, repeated `SYN` retries (`0s, 1s, 3s, 7s`) with zero reply $\to$ Silent firewall `DROP` or routing blackhole.
   - `SYN` $\to$ `SYN-ACK` $\to$ no final `ACK` $\to$ Asymmetric routing or client firewall.
5. **Diagnose Mid-Connection Stalls (`ZeroWindow`):** Look for `win 0` in `tcpdump` or high `Recv-Q` in `ss -tn`; indicates receiver app is blocked (disk/DB lock/CPU) and not calling `recv()`.
6. **Diagnose Packet Loss:** Look for `3 dup ACKs` + Fast Retransmit or `RTO` exponential backoff in `tcpdump`, and `retrans` in `ss -tin`.
7. **Check `CLOSE_WAIT` Leaks:** `ss -s` or `ss -tan state close-wait` — growing count indicates application forgot `close()`.
8. **Check `TIME_WAIT` / Ephemeral Port Exhaustion:** If outbound connections fail with `EADDRNOTAVAIL`, check `ss -s` `timewait` count vs `sysctl net.ipv4.ip_local_port_range`.
9. **Check BDP & Buffer Limits:** On high-RTT high-bandwidth links, inspect `ss -tin` for `cwnd` and `wscale`, and verify `net.ipv4.tcp_rmem` max.
10. **Remediate & Validate:** Fix listener bind/firewall/app `close()`/buffers, then re-verify clean handshake and zero retransmissions.

---

## 12. Security

- **SYN Flood Mitigation:** Enable `net.ipv4.tcp_syncookies = 1` (encodes connection state into the `SYN-ACK` ISN using SipHash so zero kernel memory is allocated until the client returns a valid `ACK`).
- **Ephemeral Port & Sequence Randomization:** Linux uses SipHash for ISN generation (RFC 6528) to prevent blind TCP spoofing/hijacking.
- **Least-Privilege Packet Capture:** Never run `wireshark` as `root`; capture to `.pcap` on production servers using `tcpdump -w` (with `-C` file rotation and `-W` max files) and analyze offline on a workstation.

---

## 13. Advanced Engineering

- **BDP (Bandwidth-Delay Product) Sizing:** On a `10 Gbps` link with `50 ms` RTT:
  $$\text{BDP} = \frac{10 \times 10^9\text{ bps} \times 0.05\text{ s}}{8\text{ bits/byte}} = 62.5\text{ MB}$$
  Default Linux `tcp_rmem` max (`6 MB`) caps single-stream throughput to $6\text{ MB} / 0.05\text{ s} = 960\text{ Mbps}$! Raising `net.ipv4.tcp_rmem` and `tcp_wmem` max to `67108864` (64 MB) + `net.core.rmem_max`/`wmem_max` unlocks full 10 Gbps single-flow speed.
- **Ephemeral Port Exhaustion on Proxies:** A reverse proxy connecting to one backend `IP:port` is limited by `ip_local_port_range` (~28,000 ports) if all connections share one source IP. Mitigate with HTTP connection pooling, multiple backend ports/IPs, or `IP_BIND_ADDRESS_NO_PORT` (`SO_REUSEADDR`).

---

## 14. Practical Laboratories: Socket State Inspection, `tcpdump` Capture, and `RST` / `Drop` Fault Injection

1. **Learning Objective:** Capture a TCP 3-way handshake and data transfer in namespaces, inspect `ss -tin`, and diagnose a closed-port `RST` vs. a silent firewall `DROP`.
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
- **RFC 6335:** *IANA Procedures for Port Numbers* (2011)
- **RFC 7323:** *TCP Extensions for High Performance (Window Scaling & Timestamps)* (2014)
- **RFC 9438:** *CUBIC for Fast and Long-Distance Networks* (2023)
- **Linux man-pages:** `ss(8)`, `tcpdump(8)`, `pcap-filter(7)`, `tcp(7)`, `socket(7)`
- **Linux Kernel Documentation:** `Documentation/networking/ip-sysctl.rst`
