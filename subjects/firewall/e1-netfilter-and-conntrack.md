# E1: Linux Netfilter Framework and Connection Tracking

**Domain:** E — Firewalls, Traffic Filtering & Network Address Translation  
**Status:** Complete  
**Prerequisites:** Linux Networking Fundamentals (OSI/TCP-IP, `iproute2`, routing tables, network namespaces).

---

## 1. The Engineering Challenge: In-Kernel Packet Interception and Stateful Flow Tracking

Every Linux host that communicates on a network or forwards packets between interfaces must make deterministic decisions for every network frame arriving on a Network Interface Card (NIC): should the kernel **accept**, **drop**, **forward**, or **rewrite** (NAT) that packet?

Performing packet filtering in user-space applications (such as a proxy reading raw sockets) introduces severe architectural bottlenecks:
1. **Context-Switch Bottleneck:** Pulling every packet across the kernel-to-user boundary incurs memory copies and CPU scheduler context switches, collapsing throughput.
2. **Transit Traffic Blind Spot:** When Linux acts as an enterprise router or gateway (`net.ipv4.ip_forward = 1`), forwarded packets transit entirely inside kernel softirq context. No user-space socket ever opens or owns them.

The Linux **Netfilter** framework solves this by embedding five core interception hooks directly into the kernel network protocol stack:
- `PREROUTING`: Intercepts packets immediately after NIC driver ingress before the kernel routing decision.
- `INPUT`: Intercepts packets whose destination IP matches a local address on the host.
- `FORWARD`: Intercepts transit packets destined for remote subnets.
- `OUTPUT`: Intercepts packets generated locally by host processes before routing egress.
- `POSTROUTING`: Intercepts all outgoing packets immediately before transmission out the physical NIC.

Without **Connection Tracking** (`nf_conntrack`), packet filtering is strictly stateless:
- When an internal host (`10.0.1.10`) sends an outbound HTTPS request to `1.1.1.1:443`, the remote server replies from port 443 to the client's high ephemeral port (e.g., `54321`).
- A stateless firewall cannot know that this incoming packet to port `54321` is an authorized response. To permit the reply, an administrator would be forced to open all ephemeral ports (`1024-65535`) to the entire internet!
- Furthermore, **UDP has no handshake flags at all**—stateless filtering cannot distinguish an authentic DNS response from a spoofed UDP probe.

**Connection Tracking (`nf_conntrack`)** maintains an in-kernel state table that tracks bidirectional flows. It automatically identifies return traffic and authorizes it using a single high-performance rule: `ct state established,related accept`.

Our operational mission in this lesson:
- Inspect and tune Linux kernel connection tracking limits in `/etc/sysctl.d/99-conntrack.conf`.
- Install and operate the `conntrack` CLI tool to inspect active 5-tuple flow states.
- Author a stateful host firewall ruleset using `nftables` that strictly distinguishes `NEW`, `ESTABLISHED`, `RELATED`, and `INVALID` traffic.
- Break, diagnose, and fix real-world connection tracking failures.

---

## 2. Step 1: Install Conntrack and Diagnostic Tools

Log in to the Linux host as an administrator:

```bash
sudo apt-get update && sudo apt-get install -y conntrack net-tools tcpdump
```

### Understand the command and packages

- `sudo`: Elevates execution privileges to root, required to inspect kernel state tables and configure sysctls.
- `apt-get update`: Refreshes local package repository index caches.
- `apt-get install -y`: Installs designated packages non-interactively (`-y`).
- `conntrack`: Administrative command-line utility used to query, filter, create, and delete entries directly in the kernel's `nf_conntrack` state table.
- `net-tools`: Legacy networking diagnostic suite providing `netstat` and socket statistics.
- `tcpdump`: Packet sniffer utility used to verify packet arrival and rejection at the wire level.

Verify that the `nf_conntrack` kernel module is loaded:

```bash
sudo lsmod | grep conntrack
```

If the module is not loaded, it will load automatically upon invoking any `conntrack` or `nftables` state command.

---

## 3. Step 2: Configure Kernel Conntrack Parameters (/etc/sysctl.d/99-conntrack.conf)

In production environments, default kernel connection tracking parameters can lead to table exhaustion during traffic spikes or DDoS attacks.

Create `/etc/sysctl.d/99-conntrack.conf`:

```bash
sudo nano /etc/sysctl.d/99-conntrack.conf
```

Put this exact configuration into the file:

```ini
# Maximum number of concurrent tracked connections
net.netfilter.nf_conntrack_max = 262144

# Reduce established TCP timeout from 5 days to 12 hours
net.netfilter.nf_conntrack_tcp_timeout_established = 43200

# Fast cleanup of closing connections
net.netfilter.nf_conntrack_tcp_timeout_close_wait = 60
net.netfilter.nf_conntrack_tcp_timeout_fin_wait = 120
net.netfilter.nf_conntrack_tcp_timeout_time_wait = 120

# Enforce strict TCP state tracking
net.netfilter.nf_conntrack_tcp_loose = 0
```

### Understand what you just configured line by line

**First: Maximum Table Capacity**

```ini
net.netfilter.nf_conntrack_max = 262144
```

- `nf_conntrack_max`: The maximum number of concurrent flow entries permitted in the kernel state table. Each entry consumes approximately 320 bytes of non-swappable kernel slab memory (`struct nf_conn`). A value of `262144` accommodates enterprise workloads while consuming roughly 80 MB of RAM.
- **The Table Full Trap:** If the number of active flows exceeds `nf_conntrack_max`, the kernel immediately begins dropping all new incoming and outgoing connections, logging `nf_conntrack: table full, dropping packet` in `dmesg`.

**Second: Flow Expiration Timers**

```ini
net.netfilter.nf_conntrack_tcp_timeout_established = 43200
net.netfilter.nf_conntrack_tcp_timeout_close_wait = 60
net.netfilter.nf_conntrack_tcp_timeout_fin_wait = 120
net.netfilter.nf_conntrack_tcp_timeout_time_wait = 120
```

- `nf_conntrack_tcp_timeout_established = 43200`: The time in seconds (12 hours) that an idle `ESTABLISHED` connection remains in the table before being purged. The Linux default is 432,000 seconds (5 days!), which causes abandoned or ungracefully disconnected sockets to linger in memory for days, wasting table capacity.
- `close_wait`, `fin_wait`, `time_wait`: Accelerates reclamation of closing sockets once FIN/ACK exchanges commence, freeing table slots rapidly.

**Third: Strict TCP Handshake Enforcement**

```ini
net.netfilter.nf_conntrack_tcp_loose = 0
```

- `nf_conntrack_tcp_loose`: When set to `1` (the default), Linux permits an out-of-order mid-stream TCP `ACK` to create a `NEW` conntrack entry even if the kernel never saw the initial three-way `SYN` handshake. Setting `loose = 0` enforces strict state validation: only packets with the `SYN` flag set can initiate a new TCP connection, blocking mid-stream injection attacks.

---

## 4. Step 3: Apply and Inspect Kernel Flow Parameters

Apply the sysctl configuration immediately without rebooting:

```bash
sudo sysctl -p /etc/sysctl.d/99-conntrack.conf
```

- `sysctl -p`: Loads and applies settings directly from the specified file.

Inspect the current number of active connections tracked by the kernel:

```bash
cat /proc/sys/net/netfilter/nf_conntrack_count
```

- Prints the current integer count of tracked flows. Compare this value against `net.netfilter.nf_conntrack_max`.

Inspect the hash table bucket size:

```bash
cat /sys/module/nf_conntrack/parameters/hashsize
```

- For optimal performance, the kernel hash table size (`hashsize`) should be sized so that average bucket chain length is between 4 and 8 entries:
  $$\text{hashsize} = \frac{\text{nf\_conntrack\_max}}{4}$$
- For a `max` of 262,144, `hashsize` is typically 65,536 buckets.

---

## 5. Step 4: Inspect Live Flows Using the conntrack CLI

The `conntrack` command provides real-time access to the kernel flow table.

Display all active connection tracking entries:

```bash
sudo conntrack -L
```

Filter entries by protocol:

```bash
sudo conntrack -L -p tcp
```

### Understand the conntrack record format line by line

An active connection tracking entry displays as:

```
tcp 6 431999 ESTABLISHED src=10.0.1.10 dst=1.1.1.1 sport=54321 dport=443 src=1.1.1.1 dst=10.0.1.10 sport=443 dport=54321 [ASSURED] mark=0 use=1
```

- `tcp`: Layer 4 protocol name.
- `6`: Protocol number (IANA protocol 6 = TCP).
- `431999`: Time-to-live (seconds remaining before this idle entry expires).
- `ESTABLISHED`: The active protocol state.
- **Original Direction 5-Tuple:**
  - `src=10.0.1.10`: Source IP of the initiating client.
  - `dst=1.1.1.1`: Destination IP of the server.
  - `sport=54321`: Source port.
  - `dport=443`: Destination port.
- **Reply Direction 5-Tuple:**
  - `src=1.1.1.1`: Expected reply source IP.
  - `dst=10.0.1.10`: Expected reply destination IP.
  - `sport=443`: Expected reply source port.
  - `dport=54321`: Expected reply destination port.
- `[ASSURED]`: **Critical flag.** Indicates that valid packets have traveled in **both** directions (original and reply matched). Under memory pressure, the kernel will not evict `[ASSURED]` flows early.
- `mark=0`: Internal 32-bit firewall mark (`skb->mark`).
- `use=1`: Internal kernel reference count.

### Monitor Real-Time Flow Events

Open a secondary terminal and monitor connection lifecycle events in real time:

```bash
sudo conntrack -E
```

- `-E`: Event mode. Streams `[NEW]`, `[UPDATE]`, and `[DESTROY]` events as connections open, transition states, and terminate.

---

## 6. Step 5: Implement Stateful Filtering in nftables

Now combine connection tracking with packet filtering. Open `/etc/nftables.conf`:

```bash
sudo nano /etc/nftables.conf
```

Put this exact stateful ruleset into the file:

```nft
#!/usr/sbin/nft -f

flush ruleset

table inet filter {
    chain input {
        type filter hook input priority filter;
        policy drop;

        # 1. Accept local loopback
        iifname "lo" accept

        # 2. Stateful return path
        ct state established,related accept

        # 3. Drop invalid packets
        ct state invalid drop

        # 4. Explicit new service connections
        tcp dport 22 ct state new accept
    }

    chain forward {
        type filter hook forward priority filter;
        policy drop;
    }

    chain output {
        type filter hook output priority filter;
        policy accept;
    }
}
```

### Understand what you just configured line by line

**First: The Stateful Return Path**

```nft
ct state established,related accept
```

- `ct state`: Queries the `nf_conntrack` state assigned to the current packet.
- `established`: Matches packets belonging to a two-way flow that has already been approved and recorded in the state table.
- `related`: Matches packets starting a new flow that is structurally linked to an existing connection. Most notably, this includes **ICMP error messages** (`Destination Unreachable`, `Fragmentation Needed` / PMTUD). Without `related`, Path MTU Discovery breaks silently!
- `accept`: Permits the packet to pass.
- **Performance Keystone:** Because 99% of all network packets belong to existing connections, placing `ct state established,related accept` at the top of the chain ensures nearly all packets exit the firewall after a single rule evaluation.

**Second: Dropping Corrupted Packets**

```nft
ct state invalid drop
```

- `invalid`: Matches packets that do not correspond to any known connection, violate TCP state sequence boundaries (such as a random mid-stream FIN without an active session), or contain malformed checksums. Dropping them early protects applications from packet injection attacks.

**Third: Explicit New Ingress**

```nft
tcp dport 22 ct state new accept
```

- `ct state new`: Restricts the rule to matching only initial connection setup packets (TCP SYN). Once the handshake completes, subsequent packets match rule 2 (`established`) instead.

Apply the ruleset:

```bash
sudo nft -f /etc/nftables.conf
```

---

## 7. Step 6: Break It, Diagnose It, Fix It

### Failure Scenario 1: State Table Exhaustion Under Traffic Spike

**The Injected Fault:**  
An administrator simulates an aggressive connection flood or sets `nf_conntrack_max` too low:

```bash
sudo sysctl -w net.netfilter.nf_conntrack_max=10
```

**The Observable Symptom:**  
After opening 10 sockets, all subsequent connections fail instantly. Outgoing `curl` or `ping` requests hang, and `dmesg` displays:
```
[  123.456] nf_conntrack: table full, dropping packet
[  123.457] net_ratelimit: 45 callbacks suppressed
```

**Diagnostic Procedure:**  
1. Check the ratio between current count and maximum limit:
   ```bash
   cat /proc/sys/net/netfilter/nf_conntrack_count
   cat /proc/sys/net/netfilter/nf_conntrack_max
   ```
   If `count` equals `max`, the table is saturated.

**The Fix:**  
Restore production capacity and verify timeout parameters:
```bash
sudo sysctl -w net.netfilter.nf_conntrack_max=262144
```

---

### Failure Scenario 2: Path MTU Discovery Broken by Omitting the "related" State

**The Injected Fault:**  
An administrator writes `ct state established accept` instead of `ct state established,related accept`:

```nft
ct state established accept
```

**The Observable Symptom:**  
Small HTTP responses and pings work normally, but large file transfers or TLS downloads over VPN/PPPoE links freeze indefinitely after transferring a few kilobytes.

**Diagnostic Procedure:**  
When a packet exceeds an intermediate router's MTU, the router drops the packet and generates an **ICMP Type 3 Code 4 (Fragmentation Needed)** message containing the original TCP header in its payload.
Because the ICMP packet arrives from an intermediate router's IP (not the destination server's IP), it does not match `ct state established`. It is classified by Netfilter as `ct state related`. Omitting `related` causes the firewall to drop the ICMP message, creating an **MTU Black Hole**.

**The Fix:**  
Always include `related` alongside `established`:
```nft
ct state established,related accept
```

---

### Failure Scenario 3: Manually Evicting a Rogue or Stalled Connection

**The Operational Requirement:**  
A compromised client or hung database session is holding open an unwanted connection and consuming resources.

**Diagnostic and Eviction Procedure:**  
Find the offending connection in the table:
```bash
sudo conntrack -L -s 10.0.1.50
```

Evict the flow immediately from the kernel state table using `conntrack -D`:
```bash
sudo conntrack -D -s 10.0.1.50 -p tcp --dport 5432
```

- `-D`: Deletes matching entries from the kernel connection tracking table.
- When subsequent packets from that IP arrive, they no longer match `established` and are dropped by the firewall.

---

## 8. Step 7: Practical Engineering Challenge

To prove mastery of Netfilter and connection tracking:

1. **Write an Automated State Table Health Check Script (`check-conntrack.sh`):**
   - The script reads `/proc/sys/net/netfilter/nf_conntrack_count` and `nf_conntrack_max`.
   - Calculate percentage utilization:
     $$\text{utilization} = \frac{\text{count}}{\text{max}} \times 100$$
   - If utilization exceeds 80%, print `[ALERT] Conntrack table utilization critical: X%` to stderr and exit with code 2.
   - If utilization is normal, print `[OK] Conntrack healthy: count/max (X%)` and exit with code 0.
2. **Verification Criteria:**
   - Run the script in normal state and observe exit code 0.
   - Temporarily lower `nf_conntrack_max` below current count and verify the script triggers the `[ALERT]` message and exits with code 2.
