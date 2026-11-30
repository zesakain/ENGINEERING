# D3: Transport Layer (TCP/UDP), BSD Sockets, and Packet Analysis

**Domain:** D — Network Engineering  
**Status:** Complete  
**Prerequisites:** D1 (Physical Layer, Data Link Layer, and Ethernet), D2 (IP Addressing & Subnetting).

---

## 1. The Engineering Challenge: Transport Multiplexing, Socket States, and Flow Diagnostics

The Network Layer (Layer 3 IP) provides best-effort, host-to-host packet delivery: packets may arrive out of order, be duplicated, experience delay jitter, or be dropped under network congestion. Furthermore, a single Linux host runs dozens of concurrent network processes (`sshd`, `nginx`, `named`, `postgres`) sharing a single IP address.

The **Transport Layer (Layer 4)** solves these challenges by providing process-to-process communication through two distinct protocols:
1. **User Datagram Protocol (UDP):** A lightweight, connectionless, message-oriented protocol with minimal overhead (an 8-byte header). UDP provides process multiplexing via 16-bit ports, but offers no handshakes, no ordering guarantees, and no retransmissions. It is the foundation for DNS, DHCP, WireGuard, and real-time streaming.
2. **Transmission Control Protocol (TCP):** A connection-oriented, reliable, bidirectional byte-stream protocol. TCP establishes connections via a 3-way handshake, guarantees ordered delivery using sequence numbers and cumulative acknowledgments, regulates sender transmission rates to match receiver buffer capacities (**Flow Control** via `rwnd`), and slows down when intermediate network queues congest (**Congestion Control** via `cwnd`).

Operating systems expose transport communications through the **BSD Socket API**. If an administrator or developer misunderstands socket lifecycles:
- Applications that fail to call `close()` leak thousands of sockets in the `CLOSE_WAIT` state, eventually exhausting system file descriptors.
- Bursts of incoming connections overflow the kernel socket backlog queue, silently dropping client connections.
- Outbound API clients opening thousands of ephemeral connections exhaust local ports, freezing new network calls.

Our operational mission in this lesson:
- Install and master socket inspection and network analysis utilities (`ss`, `lsof`, `tcpdump`, `nc`).
- Inspect listening and established socket states, queue depths, and process bindings using `ss -lntup`.
- Tune Linux kernel TCP buffer autoscaling and ephemeral port limits in `/etc/sysctl.d/99-tcp-tuning.conf`.
- Capture, reconstruct, and analyze the TCP 3-way handshake and connection teardown on the wire using `tcpdump`.
- Break, diagnose, and fix real-world transport layer failures: socket exhaustion, connection refused resets (`RST`), and backlog overflows.

---

## 2. Step 1: Install Socket Inspection and Packet Capture Tools

Log in to the Linux node as an administrator:

```bash
sudo apt-get update && sudo apt-get install -y iproute2 lsof tcpdump netcat-openbsd
```

### Understand the command and packages

- `sudo`: Elevates execution privileges to root, required to inspect process PIDs owning network sockets and capture promiscuous packets.
- `apt-get update`: Refreshes package repository metadata from Debian mirrors.
- `apt-get install -y`: Installs designated packages non-interactively (`-y`).
- `iproute2`: Provides the modern `ss` (Socket Statistics) utility, which queries kernel Netlink socket tables directly, replacing obsolete `netstat`.
- `lsof`: Lists open files and file descriptors, mapping active network sockets directly to executing process binaries and PIDs.
- `tcpdump`: Packet sniffer utility used to capture raw TCP flags, sequence numbers, and transport headers on the wire.
- `netcat-openbsd`: Versatile networking utility (`nc`) used to generate arbitrary TCP/UDP listeners and client connections for testing.

---

## 3. Step 2: Inspect Active Sockets and Buffer Queues using ss

Inspect all listening TCP and UDP sockets on the system:

```bash
sudo ss -lntup
```

### Understand the command flags and output line by line

- `ss`: Socket Statistics utility.
- `-l`: Display only listening sockets.
- `-n`: Numeric mode; prints port numbers (e.g., `22`, `80`) instead of resolving service names. Resolving names during outages hangs on DNS lookups.
- `-t`: Display TCP sockets.
- `-u`: Display UDP sockets.
- `-p`: Display process names, PIDs, and file descriptor numbers owning each socket.

Example output:

```
Netid  State   Recv-Q  Send-Q   Local Address:Port   Peer Address:Port   Process
tcp    LISTEN  0       128            0.0.0.0:22          0.0.0.0:*       users:(("sshd",pid=621,fd=3))
tcp    LISTEN  0       511          10.0.1.10:80          0.0.0.0:*       users:(("nginx",pid=1120,fd=6))
udp    UNCONN  0       0            10.0.1.10:53          0.0.0.0:*       users:(("named",pid=840,fd=512))
```

### Understand the Recv-Q and Send-Q Semantics

The meaning of `Recv-Q` and `Send-Q` changes completely depending on whether a socket is in the `LISTEN` state or `ESTABLISHED` state:
- **In LISTEN State:**
  - `Recv-Q`: The current number of completed 3-way handshakes waiting in the accept queue for the application to call `accept()`.
  - `Send-Q`: The maximum socket backlog limit (the second argument in `listen(sockfd, backlog)`). If `Recv-Q` equals `Send-Q`, the application is too slow, and subsequent incoming connection requests are dropped!
- **In ESTABLISHED State:**
  - `Recv-Q`: Number of bytes received by the kernel but not yet read by the application via `read()`.
  - `Send-Q`: Number of bytes queued in the kernel transmit buffer waiting for TCP acknowledgment from the remote peer.

Query all established TCP connections with detailed TCP metrics:

```bash
sudo ss -ti
```

- `-i`: Internal TCP information. Displays RTT, retransmission counters, congestion window (`cwnd`), and receiver window (`rwnd`).

---

## 4. Step 3: Tune Kernel TCP Sockets and Buffer Parameters (/etc/sysctl.d/99-tcp-tuning.conf)

High-performance servers handling thousands of concurrent connections require tuned socket queues, buffer autoscaling, and ephemeral port limits.

Create `/etc/sysctl.d/99-tcp-tuning.conf`:

```bash
sudo nano /etc/sysctl.d/99-tcp-tuning.conf
```

Put this exact configuration into the file:

```ini
# Expand local ephemeral port range
net.ipv4.ip_local_port_range = 10240 65535

# Enable safe reuse of TIME_WAIT sockets for outgoing connections
net.ipv4.tcp_tw_reuse = 1

# Protect against SYN flood attacks
net.ipv4.tcp_syncookies = 1

# Increase system-wide maximum socket listen backlog
net.core.somaxconn = 4096

# Tune TCP read and write memory buffers (min, default, max in bytes)
net.ipv4.tcp_rmem = 4096 87380 16777216
net.ipv4.tcp_wmem = 4096 65536 16777216
```

### Understand what you just configured line by line

- `net.ipv4.ip_local_port_range = 10240 65535`: Expands the pool of ephemeral ports available for outbound connections (such as proxies, reverse proxies, and database clients) to 55,296 ports, preventing `EADDRNOTAVAIL` port exhaustion errors.
- `net.ipv4.tcp_tw_reuse = 1`: Allows the kernel to safely reuse sockets in the `TIME_WAIT` state for new outbound connections when protocol timestamps confirm the new connection is safe (RFC 1323).
- `net.ipv4.tcp_syncookies = 1`: When the incoming SYN backlog queue fills up, the kernel generates cryptographic hash cookies in the initial sequence number instead of dropping incoming connections, neutralizing SYN flood DoS attacks.
- `net.core.somaxconn = 4096`: Increases the maximum socket listen backlog limit from the legacy default of 128 to 4096, allowing web and database servers to queue incoming connection bursts without dropping packets.
- `net.ipv4.tcp_rmem` and `net.ipv4.tcp_wmem`: Configures the minimum, default, and maximum memory (in bytes) allocated per TCP socket buffer. The maximum of 16 MB enables high-bandwidth transfers across long-distance links without stalling for window updates.

Apply the parameters:

```bash
sudo sysctl -p /etc/sysctl.d/99-tcp-tuning.conf
```

---

## 5. Step 4: Capture and Analyze the TCP 3-Way Handshake with tcpdump

We will now observe the exact TCP handshake sequence on the wire.

Open two terminal sessions.

### Terminal 1: Start packet capture on loopback port 9999

```bash
sudo tcpdump -ni lo port 9999 -S
```

- `-S`: Prints absolute sequence numbers instead of relative numbers, allowing us to inspect the exact 32-bit sequence arithmetic.

### Terminal 2: Create a listener and client connection

Start a temporary netcat listener:

```bash
nc -l -p 9999
```

In a third terminal (or secondary shell), connect to the listener:

```bash
nc 127.0.0.1 9999
```

Type `HELLO` and press Enter, then terminate the client with `Ctrl+C`.

### Deconstruct the Captured TCP Dialogue

Inspect the captured output in Terminal 1:

```
1. 10:00:00.100 IP 127.0.0.1.54321 > 127.0.0.1.9999: Flags [S], seq 1000000000, win 65495, options [mss 65495,sackOK,TS ...], length 0
2. 10:00:00.101 IP 127.0.0.1.9999 > 127.0.0.1.54321: Flags [S.], seq 3000000000, ack 1000000001, win 65483, options [mss 65495,sackOK,TS ...], length 0
3. 10:00:00.102 IP 127.0.0.1.54321 > 127.0.0.1.9999: Flags [.], ack 3000000001, win 512, length 0
4. 10:00:05.200 IP 127.0.0.1.54321 > 127.0.0.1.9999: Flags [P.], seq 1000000001:1000000007, ack 3000000001, win 512, length 6
5. 10:00:05.201 IP 127.0.0.1.9999 > 127.0.0.1.54321: Flags [.], ack 1000000007, win 512, length 0
6. 10:00:08.300 IP 127.0.0.1.54321 > 127.0.0.1.9999: Flags [F.], seq 1000000007, ack 3000000001, win 512, length 0
7. 10:00:08.301 IP 127.0.0.1.9999 > 127.0.0.1.54321: Flags [.], ack 1000000008, win 512, length 0
```

### The Sequence Arithmetic Rules

1. **Packet 1 (SYN):** Client generates a random Initial Sequence Number (ISN `1000000000`) and advertises its options (`mss`, `sackOK`). `Flags [S]` indicates SYN.
2. **Packet 2 (SYN-ACK):** Server acknowledges the SYN by sending `ack 1000000001` (ISN + 1) and sends its own ISN (`3000000000`). `Flags [S.]` indicates SYN + ACK.
3. **Packet 3 (ACK):** Client acknowledges server's SYN by sending `ack 3000000001`. The connection transitions to `ESTABLISHED`.
4. **Packet 4 (PSH-ACK):** Client transmits the 6-byte string `HELLO\n`. The sequence spans `1000000001:1000000007` (length 6).
5. **Packet 5 (ACK):** Server acknowledges receipt of all 6 bytes with `ack 1000000007`.
6. **Packets 6 & 7 (FIN-ACK):** Client initiates teardown (`Flags [F.]`). Like SYN, the FIN flag consumes exactly **1 sequence number** (`1000000007 + 1 = 1000000008`).

---

## 6. Step 5: Inspect Process File Descriptors with lsof

Every active network socket is registered in the Linux kernel as an open file descriptor under `/proc/<pid>/fd/`.

Inspect open sockets for a specific port (e.g., SSH port 22):

```bash
sudo lsof -i TCP:22
```

Output:
```
COMMAND PID USER   FD   TYPE DEVICE SIZE/OFF NODE NAME
sshd    621 root    3u  IPv4  14520      0t0  TCP *:22 (LISTEN)
sshd    945 root    4u  IPv4  23150      0t0  TCP 10.0.1.10:22->10.0.1.50:52134 (ESTABLISHED)
```

- `COMMAND` and `PID`: The process name and process ID managing the connection.
- `FD 3u`: File descriptor 3 opened for reading and writing (`u`).
- `NAME`: The active 5-tuple socket endpoint and current state (`LISTEN` vs `ESTABLISHED`).

---

## 7. Step 6: Break It, Diagnose It, Fix It

### Failure Scenario 1: Sockets Stuck in CLOSE_WAIT Leaking File Descriptors

**The Injected Fault:**  
A custom application receives a TCP `FIN` from a client indicating the client closed the connection, but the application code forgets to call `close(sockfd)`.

**The Observable Symptom:**  
Over time, the number of open sockets increases until the application crashes with `Too many open files (EMFILE)`.

**Diagnostic Procedure:**  
Query sockets stuck in the `CLOSE_WAIT` state:
```bash
sudo ss -tan state close-wait
```
If hundreds of sockets appear with `State: CLOSE-WAIT`, the local application is broken.
- `CLOSE_WAIT` indicates that the remote peer initiated teardown, but the **local process** has not yet closed its end of the socket.

**The Fix:**  
Restart the offending service to immediately reclaim file descriptors:
```bash
sudo systemctl restart nginx
```
Fix the underlying application source code to ensure `socket.close()` is invoked inside an exception handler or `finally` block when `read()` returns 0 (EOF).

---

### Failure Scenario 2: Connection Refused (TCP RST) on Target Port

**The Injected Fault:**  
A client attempts to connect to port 8080 on `10.0.1.10`, where no service is listening:

```bash
curl http://10.0.1.10:8080
```

**The Observable Symptom:**  
The command fails immediately:
```
curl: (7) Failed to connect to 10.0.1.10 port 8080: Connection refused
```

**Diagnostic Procedure:**  
1. Check if any process is listening on port 8080:
   ```bash
   sudo ss -lntp '( sport = :8080 )'
   ```
   If output is empty, no socket is bound to that port.
2. In `tcpdump`, observe what happens when the client transmits a `SYN`:
   ```
   Client > Server: Flags [S], seq 1000 ...
   Server > Client: Flags [R.], seq 0, ack 1001 ...
   ```
   Because no socket matched the incoming port, the Linux kernel network stack automatically generated a **Reset (`Flags [R.]`)** packet, terminating the connection instantly.

**The Fix:**  
Start the required service on port 8080, or update the client configuration to target the correct listening port.

---

## 8. Step 7: Practical Engineering Challenge

To prove mastery of Layer 4 transport and socket management:

1. **Write an Automated Socket Health Auditor (`audit-sockets.sh`):**
   - The script queries the system using `ss`.
   - Count the total number of sockets in `TIME_WAIT` and `CLOSE_WAIT`.
   - Inspect listening sockets and verify that no listening socket has `Recv-Q > 0` (which would indicate a backlog bottleneck).
   - If total `CLOSE_WAIT` sockets exceed 50, log an alert naming the owning process PID and exit with code 1.
   - If socket states are normal, print `[OK] Socket health optimal` and exit with code 0.
2. **Verification Criteria:**
   - Run the script under normal conditions and observe clean exit code 0.
   - Simulate a backlog condition or socket leak and verify that the script detects the condition and exits with code 1.
