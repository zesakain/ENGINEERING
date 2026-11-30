# D4: Linux Routing Subsystem, Policy Routing, and Network Namespaces

**Domain:** D — Network Engineering  
**Status:** Complete  
**Prerequisites:** D1 (Physical Layer, Data Link Layer, and Ethernet), D2 (IP Addressing & Subnetting), D3 (Transport Layer & Sockets).

---

## 1. The Engineering Challenge: Kernel Packet Forwarding, Multi-Table Policy Routing, and Namespace Isolation

When a Linux host possesses multiple network interfaces or acts as a multi-homed gateway connecting distinct subnets (`10.0.1.0/24` Internal LAN, `10.0.2.0/24` DMZ, and public uplinks), the kernel must decide for every packet:
- Which network interface should transmit the packet?
- Which next-hop IP or MAC address should receive it?
- Which routing table should make the decision?

Standard Linux routing uses **Destination-Based Forwarding** via a single table (`main`). The kernel inspects the packet's destination IP and applies **Longest-Prefix Match (LPM)**: a specific `/32` host route beats a `/24` subnet route, which in turn beats the default `/0` gateway.

However, standard single-table routing fails in critical production scenarios:
1. **Multi-Homed Asymmetric Routing:** When a server has two network connections (e.g., two ISPs or Management vs Public data paths), traffic arriving on Interface 2 will attempt to reply using the default gateway on Interface 1! The remote client rejects the packet due to IP mismatch, and firewalls drop it due to state desynchronization.
2. **Reverse Path Filtering Drops (`rp_filter`):** When Linux receives a packet on interface A, RFC 3704 Reverse Path Filtering checks if the kernel would route a reply back out interface A. In asymmetric routing topologies, strict filtering (`rp_filter = 1`) silently drops valid traffic!
3. **Multi-Tenant Network Stack Collisions:** Running multiple isolated container environments on a single host requires isolated routing tables, independent loopback interfaces, private firewall rules, and separate socket namespaces.

The Linux **Routing Policy Database (RPDB / `ip rule`)** and **Network Namespaces (`ip netns`)** solve these challenges:
- **Policy-Based Routing (PBR):** Dispatches packets to custom, independent routing tables based on source IP, incoming interface, or firewall mark (`fwmark`).
- **Network Namespaces:** Virtualize the entire Linux network protocol stack (interfaces, routing tables, neighbor caches, sockets, and Netfilter chains) per process group.

Our operational mission in this lesson:
- Enable kernel IP forwarding and tune Reverse Path Filtering (`rp_filter = 2`) in `/etc/sysctl.d/99-routing.conf`.
- Query and simulate kernel Forwarding Information Base (FIB) decisions using `ip route get`.
- Implement Policy-Based Routing with custom routing tables in `/etc/iproute2/rt_tables` and `ip rule`.
- Build an isolated network namespace (`ns-prod`), connect it to the host via a virtual Ethernet pair (`veth`), and verify stack isolation.
- Break, diagnose, and fix real-world routing and namespace failures.

---

## 2. Step 1: Install Routing Tools and Configure Kernel Forwarding

Log in to the Linux node as an administrator:

```bash
sudo apt-get update && sudo apt-get install -y iproute2 traceroute tcpdump
```

Configure the kernel to enable IP packet forwarding and set Reverse Path Filtering to loose mode:

```bash
sudo nano /etc/sysctl.d/99-routing.conf
```

Put this exact configuration into the file:

```ini
# Enable IPv4 packet forwarding between interfaces
net.ipv4.ip_forward = 1

# Configure Loose Reverse Path Filtering (RFC 3704)
net.ipv4.conf.all.rp_filter = 2
net.ipv4.conf.default.rp_filter = 2
```

### Understand the sysctl settings line by line

- `net.ipv4.ip_forward = 1`: Enables transit packet routing between physical and virtual network interfaces.
- `rp_filter = 2`: **Loose Reverse Path Filtering.**
  - `0`: No reverse path check (vulnerable to spoofing).
  - `1`: **Strict Mode.** The incoming packet is dropped unless its source IP is reachable via the exact interface it arrived on. This breaks multi-homing and asymmetric routing!
  - `2`: **Loose Mode.** The incoming packet is accepted as long as its source IP is reachable via *any* interface on the system. This provides anti-spoofing defense while allowing asymmetric routing to function.

Apply the parameters:

```bash
sudo sysctl -p /etc/sysctl.d/99-routing.conf
```

---

## 3. Step 2: Inspect the Forwarding Information Base (FIB) and Longest-Prefix Match

Inspect the main routing table:

```bash
ip route show table main
```

Example output:

```
default via 10.0.1.254 dev eth0 onlink 
10.0.1.0/24 dev eth0 proto kernel scope link src 10.0.1.10 
10.0.2.0/24 via 10.0.1.254 dev eth0 
10.0.2.10 via 10.0.1.250 dev eth0 
```

### Test Kernel Routing Decisions Using ip route get

The `ip route get` command asks the kernel to execute its FIB lookup algorithm and return the exact route that would be chosen for a given destination IP:

```bash
ip route get 10.0.1.50
ip route get 10.0.2.15
ip route get 10.0.2.10
ip route get 1.1.1.1
```

### Understand the Longest-Prefix Match (LPM) Rule

Notice how the kernel selects routes for destinations in the example table above:
1. `ip route get 10.0.1.50`: Matches `10.0.1.0/24` (24 bits). Route says `scope link`, so the packet is transmitted directly on `eth0` via ARP.
2. `ip route get 10.0.2.15`: Matches `10.0.2.0/24` (24 bits). Route directs traffic `via 10.0.1.254`.
3. `ip route get 10.0.2.10`: Matches **both** `10.0.2.0/24` (24 bits) and `10.0.2.10/32` (32 bits). **The /32 route wins!** The kernel forwards the packet `via 10.0.1.250` because **prefix length always beats metrics and default routes**.
4. `ip route get 1.1.1.1`: Matches only `0.0.0.0/0` (0 bits). Forwards `via 10.0.1.254`.

---

## 4. Step 3: Implement Policy-Based Routing (PBR / ip rule)

Consider a server with two network interfaces:
- `eth0`: Primary network (`10.0.1.10/24`, gateway `10.0.1.254`).
- `eth1`: Secondary network (`200.200.200.254/24`, gateway `200.200.200.1`).

If an external client connects to `200.200.200.254`, the server's reply must exit `eth1` via `200.200.200.1`. Under standard routing, the reply would exit `eth0` via `10.0.1.254` because `main` has only one default route, breaking the connection.

### Define a Custom Routing Table in /etc/iproute2/rt_tables

Assign a human-readable identifier to custom table `100`:

```bash
echo "100 isp2" | sudo tee -a /etc/iproute2/rt_tables
```

Inspect the table registry:

```bash
cat /etc/iproute2/rt_tables
```

- System tables: `255` (`local`), `254` (`main`), `253` (`default`).
- Custom table: `100` (`isp2`).

### Populate Table isp2 and Add Routing Policy Rules

Add the dedicated default route into table `isp2`:

```bash
sudo ip route add 200.200.200.0/24 dev eth1 proto kernel scope link src 200.200.200.254 table isp2
sudo ip route add default via 200.200.200.1 dev eth1 table isp2
```

Add a policy rule directing any packet with source IP `200.200.200.254` to consult table `isp2`:

```bash
sudo ip rule add from 200.200.200.254/32 table isp2 priority 1000
```

Inspect the Routing Policy Database (RPDB):

```bash
ip rule show
```

Output:
```
0:	from all lookup local
1000:	from 200.200.200.254 lookup isp2
32766:	from all lookup main
32767:	from all lookup default
```

### Understand the RPDB evaluation order

- The kernel evaluates rules in ascending order of **priority number** (lower number = higher priority).
- `priority 0`: Always checks table `local` (delivering packets destined for local host IPs).
- `priority 1000`: If the packet's source IP is `200.200.200.254`, look up table `isp2`.
- `priority 32766`: All other traffic falls through to table `main`.

Simulate a lookup with source IP:

```bash
ip route get 1.1.1.1 from 200.200.200.254
```

Output:
```
1.1.1.1 from 200.200.200.254 via 200.200.200.1 dev eth1 table isp2 uid 0
```
The kernel cleanly chooses `eth1` and table `isp2`, guaranteeing symmetrical routing!

---

## 5. Step 4: Build Isolated Network Stacks with ip netns and veth Pairs

We will now build a completely isolated network stack using Linux Network Namespaces.

### Create the Namespace and Virtual Ethernet Pair

Create a namespace named `ns-prod`:

```bash
sudo ip netns add ns-prod
```

Verify that the namespace exists:

```bash
ip netns list
```

Create a Virtual Ethernet (`veth`) pair. A `veth` pair behaves like a bidirectional software patch cable:

```bash
sudo ip link add veth-host type veth peer name veth-ns
```

Move the `veth-ns` endpoint inside `ns-prod`:

```bash
sudo ip link set veth-ns netns ns-prod
```

### Configure IP Addresses and Link States

Configure the host side (`veth-host`):

```bash
sudo ip addr add 10.200.1.1/24 dev veth-host
sudo ip link set veth-host up
```

Configure the namespace side (`veth-ns`):

```bash
sudo ip netns exec ns-prod ip link set lo up
sudo ip netns exec ns-prod ip addr add 10.200.1.2/24 dev veth-ns
sudo ip netns exec ns-prod ip link set veth-ns up
sudo ip netns exec ns-prod ip route add default via 10.200.1.1
```

### Understand the namespace execution syntax

- `ip netns exec ns-prod <command>`: Executes the specified binary inside the isolated network context of `ns-prod`.
- `ip link set lo up`: **Mandatory step.** Every new network namespace begins with its loopback interface in `DOWN` state. Applications running inside the namespace cannot communicate locally on `127.0.0.1` until `lo` is brought up!

### Test Inter-Namespace Connectivity

Ping from the namespace to the host:

```bash
sudo ip netns exec ns-prod ping -c 2 10.200.1.1
```

Inspect listening sockets inside the namespace:

```bash
sudo ip netns exec ns-prod ss -lntup
```

The output shows zero sockets, completely isolated from the host's listening SSH and web services!

---

## 6. Step 5: Break It, Diagnose It, Fix It

### Failure Scenario 1: Packets Dropped Due to Strict rp_filter in Asymmetric Routing

**The Injected Fault:**  
An administrator enforces strict Reverse Path Filtering on all interfaces:

```bash
sudo sysctl -w net.ipv4.conf.all.rp_filter=1
sudo sysctl -w net.ipv4.conf.eth1.rp_filter=1
```

**The Observable Symptom:**  
External clients cannot connect to `200.200.200.254` on `eth1`. Incoming packets arrive on `eth1` (visible in `tcpdump`), but the kernel silently drops them before any application receives them.

**Diagnostic Procedure:**  
1. In `tcpdump`, observe incoming `SYN` packets arriving on `eth1`.
2. Check the kernel drop counters:
   ```bash
   netstat -s | grep -i filter
   ```
   Or inspect `/proc/net/snmp`. The `IPInAddrErrors` counter increments with every incoming packet.
3. Because table `main` has its default gateway pointing out `eth0`, when a packet arrives on `eth1`, the strict `rp_filter=1` check tests: "If I replied to this sender, would my route use `eth1`?" Because table `main` says `eth0`, the test fails and the packet is dropped immediately.

**The Fix:**  
Set `rp_filter = 2` (Loose mode) on all interfaces:
```bash
sudo sysctl -w net.ipv4.conf.all.rp_filter=2
sudo sysctl -w net.ipv4.conf.eth1.rp_filter=2
```

---

### Failure Scenario 2: Network Unreachable Due to Forgotten Route in Policy Table

**The Injected Fault:**  
An administrator adds an `ip rule` pointing to custom table `100`, but forgets to add a default route inside table `100`:

```bash
sudo ip route flush table isp2
```

**The Observable Symptom:**  
Processes bound to source IP `200.200.200.254` fail to connect outbound with error:
```
connect: Network is unreachable
```

**Diagnostic Procedure:**  
Test the lookup with `ip route get`:
```bash
ip route get 1.1.1.1 from 200.200.200.254
```
Output:
```
RTNETLINK answers: Network is unreachable
```
The rule matched table `isp2`, but table `isp2` is empty! The kernel does not automatically fall back to table `main` unless an explicit `throw` rule is configured.

**The Fix:**  
Re-add the default route to table `isp2`:
```bash
sudo ip route add default via 200.200.200.1 dev eth1 table isp2
```

---

## 7. Step 6: Practical Engineering Challenge

To prove mastery of routing, policy routing, and network namespaces:

1. **Automate a Isolated Application Sandbox (`sandbox-netns.sh`):**
   - Create namespace `ns-test`.
   - Create `veth-test1` and `veth-test2`.
   - Assign `10.99.1.1/24` to the host side and `10.99.1.2/24` to the namespace side.
   - Start an HTTP server on port 8080 inside `ns-test` (`python3 -m http.server 8080`).
   - Demonstrate that `curl http://10.99.1.2:8080` succeeds from the host, but `ss -lntp` on the host does NOT show port 8080 open.
2. **Verification Criteria:**
   - Execute the test script and verify clean exit code 0.
   - Confirm complete process and socket isolation between host and namespace.
