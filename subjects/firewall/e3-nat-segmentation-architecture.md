# E3: NAT, Multi-Zone Segmentation, and Production Firewall Architecture

**Domain:** E — Firewalls, Traffic Filtering & Network Address Translation  
**Status:** Complete  
**Prerequisites:** E1 Netfilter & Conntrack, E2 Packet Filtering with `nftables`, Linux Routing & Namespaces.

---

## 1. The Engineering Challenge: Multi-Zone Network Segmentation and Address Translation

In an enterprise edge infrastructure, a Linux firewall router must manage multiple distinct network security zones simultaneously:
- **WAN Zone (`eth0`):** Untrusted public network (`200.200.200.0/24`, gateway IP `200.200.200.254`).
- **DMZ Zone (`eth1`):** Semi-trusted demilitarized zone hosting public-facing services (`10.0.2.0/24`, web load balancer `10.0.2.10`).
- **Internal LAN Zone (`eth2`):** Trusted private subnet hosting internal databases, identity servers, and workstations (`10.0.1.0/24`).

Without proper firewall segmentation and translation architecture:
1. **Private Addressing Incompatibility:** Hosts on the internal LAN use private RFC 1918 IP addresses (`10.0.1.0/24`) that are not routable on the public internet. Outbound traffic must be translated dynamically via **Source NAT (SNAT / MASQUERADE)**.
2. **Public Service Exposure:** External clients on the internet must access the DMZ web server via the public gateway IP (`200.200.200.254:80`), requiring **Destination NAT (DNAT / Port Forwarding)** in `PREROUTING`.
3. **Lateral Movement Risk:** If an attacker compromises a public web server in the DMZ, the firewall must strictly block all lateral traffic from DMZ to the internal LAN (`10.0.1.0/24`). The DMZ must **never** be permitted to initiate connections into the internal network.
4. **The DNAT Evaluation Order Trap:** Because Netfilter executes DNAT in the `PREROUTING` hook *before* the packet reaches the `FORWARD` filter hook, firewall forward rules must match against the **post-translation internal IP address** (`10.0.2.10`), not the public IP address!

Our operational mission in this lesson:
- Enable kernel IP forwarding (`net.ipv4.ip_forward = 1`) in `/etc/sysctl.d/99-router.conf`.
- Author a multi-zone production firewall ruleset in `/etc/nftables.conf` implementing `table inet filter` and `table ip nat`.
- Configure Destination NAT to forward external HTTP/HTTPS traffic to the DMZ load balancer (`10.0.2.10`).
- Configure Source NAT (Masquerading) for outbound LAN internet access.
- Enforce strict inter-zone forwarding policies blocking DMZ-to-LAN lateral pivots.
- Implement TCP MSS clamping to prevent Path MTU black holes.
- Break, diagnose, and fix real NAT and routing failures.

---

## 2. Step 1: Enable Kernel IP Forwarding and Install Diagnostic Tools

Log in to the edge gateway host as an administrator:

```bash
sudo apt-get update && sudo apt-get install -y nftables conntrack tcpdump
```

By default, the Linux kernel acts as an isolated endpoint and drops packets destined for other IP subnets. Configure the kernel to act as an IPv4 router:

```bash
sudo sh -c 'echo "net.ipv4.ip_forward = 1" > /etc/sysctl.d/99-router.conf'
sudo sysctl -p /etc/sysctl.d/99-router.conf
```

### Understand the forwarding command

- `net.ipv4.ip_forward = 1`: Instructs the Linux kernel Forwarding Information Base (FIB) to route packets received on one network interface out another interface according to the host routing table.
- `sysctl -p`: Applies the kernel parameter immediately and ensures it persists across reboots.

Verify that IP forwarding is enabled:

```bash
cat /proc/sys/net/ipv4/ip_forward
```

The output must be `1`.

---

## 3. Step 2: Author the Multi-Zone Firewall Ruleset (/etc/nftables.conf)

Open `/etc/nftables.conf`:

```bash
sudo nano /etc/nftables.conf
```

Replace the file contents with this complete production ruleset:

```nft
#!/usr/sbin/nft -f

flush ruleset

table inet filter {
    chain input {
        type filter hook input priority filter; policy drop;

        # 1. Local loopback
        iifname "lo" accept

        # 2. Stateful return path
        ct state established,related accept
        ct state invalid drop

        # 3. Allow SSH management strictly from internal LAN
        iifname "eth2" ip saddr 10.0.1.0/24 tcp dport 22 accept

        # 4. Rate-limited ICMP ping
        ip protocol icmp icmp type echo-request limit rate 5/second accept
    }

    chain forward {
        type filter hook forward priority filter; policy drop;

        # 1. Stateful return traffic
        ct state established,related accept
        ct state invalid drop

        # 2. TCP MSS clamping to PMTU
        tcp flags syn tcp option max-seg-size set rt mtu

        # 3. Outbound LAN to WAN internet access
        iifname "eth2" oifname "eth0" ip saddr 10.0.1.0/24 accept

        # 4. Outbound LAN to DMZ web access
        iifname "eth2" oifname "eth1" ip saddr 10.0.1.0/24 ip daddr 10.0.2.0/24 tcp dport { 80, 443 } accept

        # 5. Inbound WAN to DMZ port forwarding (Post-DNAT destination)
        iifname "eth0" oifname "eth1" ip daddr 10.0.2.10 tcp dport { 80, 443 } accept

        # Note: DMZ to LAN traffic has NO permit rule and is dropped by chain policy drop
    }

    chain output {
        type filter hook output priority filter; policy accept;
    }
}

table ip nat {
    chain prerouting {
        type nat hook prerouting priority dstnat; policy accept;

        # DNAT: Forward incoming web traffic on WAN to DMZ Load Balancer
        iifname "eth0" ip daddr 200.200.200.254 tcp dport { 80, 443 } dnat to 10.0.2.10
    }

    chain postrouting {
        type nat hook postrouting priority srcnat; policy accept;

        # SNAT: Masquerade outbound LAN traffic leaving via WAN
        oifname "eth0" ip saddr 10.0.1.0/24 masquerade
    }
}
```

### Understand what you just configured line by line

**First: Ruleset Reset and Table Declarations**

```nft
flush ruleset
table inet filter { ... }
table ip nat { ... }
```

- `flush ruleset`: Atomically removes all existing tables, chains, and rules in kernel memory before loading the new file, preventing duplicate or dangling rules.
- `table inet filter`: The unified IPv4/IPv6 packet filtering table.
- `table ip nat`: Dedicated IPv4 Network Address Translation table.

**Second: The Forward Filter Chain**

```nft
    chain forward {
        type filter hook forward priority filter; policy drop;
```

- `hook forward`: Attaches this chain to Netfilter's `FORWARD` hook. Only packets routed *through* this machine (transit traffic) enter this chain.
- `priority filter`: Standard filter priority (`0`).
- `policy drop`: **Zero-Trust Default.** Any transit packet not explicitly permitted by a subsequent rule is dropped.

```nft
        tcp flags syn tcp option max-seg-size set rt mtu
```

- `tcp option max-seg-size set rt mtu`: **TCP MSS Clamping.** Automatically rewrites the Maximum Segment Size (MSS) option in outgoing TCP SYN packets to match the outgoing route MTU minus 40 bytes (TCP/IP headers). This permanently prevents Path MTU discovery black holes caused by tunnels, VPNs, or PPPoE framing.

```nft
        # Inbound WAN to DMZ port forwarding (Post-DNAT destination)
        iifname "eth0" oifname "eth1" ip daddr 10.0.2.10 tcp dport { 80, 443 } accept
```

- **The DNAT Evaluation Order Rule:** Notice that the destination IP matched here is `10.0.2.10`, **NOT** `200.200.200.254`! Because DNAT runs in `PREROUTING` (`priority dstnat = -100`) *before* the routing decision, when the packet reaches the `FORWARD` chain (`priority 0`), its destination IP has already been rewritten to the internal DMZ load balancer IP.

```nft
        # Outbound LAN to WAN internet access
        iifname "eth2" oifname "eth0" ip saddr 10.0.1.0/24 accept
```

- Permits internal workstations and servers to reach the external internet.

**Third: Multi-Zone Segmentation Guardrail**

Notice that there is **no rule** allowing traffic where `iifname "eth1"` (DMZ) and `oifname "eth2"` (LAN).
- If a web application on `10.0.2.10` is compromised by an attacker, any attempt by the attacker to initiate a port scan or exploit against internal databases at `10.0.1.10` hits the default `policy drop` and is instantly discarded.
- Legitimate return traffic from the web server back to internal clients matches rule 1 (`ct state established,related accept`), which only permits packets belonging to connections that the LAN client initiated.

**Fourth: Network Address Translation (NAT)**

```nft
    chain prerouting {
        type nat hook prerouting priority dstnat; policy accept;
        iifname "eth0" ip daddr 200.200.200.254 tcp dport { 80, 443 } dnat to 10.0.2.10
    }
```

- `hook prerouting priority dstnat`: Runs at priority `-100`, before routing.
- `dnat to 10.0.2.10`: Rewrites the packet's destination IP from the public gateway address (`200.200.200.254`) to the internal DMZ address (`10.0.2.10`). `nf_conntrack` automatically records this translation in its state table so return packets are un-DNAT'd automatically.

```nft
    chain postrouting {
        type nat hook postrouting priority srcnat; policy accept;
        oifname "eth0" ip saddr 10.0.1.0/24 masquerade
    }
```

- `hook postrouting priority srcnat`: Runs at priority `+100`, after routing and filtering.
- `masquerade`: Rewrites the source IP of outgoing packets to match the primary IP address of the egress interface (`eth0`). All outbound LAN connections appear to the internet as originating from `200.200.200.254`.

---

## 4. Step 3: Validate and Apply the Ruleset

Before applying the ruleset, validate syntax offline:

```bash
sudo nft -c -f /etc/nftables.conf
```

- `-c`: Check mode. Parses the ruleset and verifies grammar without loading it into the kernel. Exits silently with status 0 if valid.

Apply the ruleset atomically:

```bash
sudo nft -f /etc/nftables.conf
```

- `-f`: File mode. Submits the entire ruleset to the kernel in a single atomic transaction.

Verify active tables and chains:

```bash
sudo nft list ruleset
```

---

## 5. Step 4: Verify Segmentation and NAT via Wire Traffic

### Test Outbound Masquerading (SNAT)

From an internal workstation on LAN (`10.0.1.50`), ping an external IP (e.g., `200.200.200.1`):

```bash
ping -c 2 200.200.200.1
```

On the firewall, observe wire traffic on the external interface (`eth0`):

```bash
sudo tcpdump -ni eth0 icmp
```

Output:
```
IP 200.200.200.254 > 200.200.200.1: ICMP echo request, id ...
IP 200.200.200.1 > 200.200.200.254: ICMP echo reply, id ...
```
Notice that the packet source IP on `eth0` is `200.200.200.254`, confirming `masquerade` successfully translated the private IP `10.0.1.50`.

### Test Port Forwarding (DNAT)

From an external client on WAN (`200.200.200.1`), send an HTTP request to the public gateway VIP:

```bash
curl -I http://200.200.200.254
```

Inspect the connection tracking state on the firewall:

```bash
sudo conntrack -L -p tcp --dport 80
```

Output:
```
tcp 6 ... ESTABLISHED src=200.200.200.1 dst=200.200.200.254 sport=52110 dport=80 src=10.0.2.10 dst=200.200.200.1 sport=80 dport=52110 [ASSURED]
```

Observe the translation:
- Original tuple: destination is public IP `200.200.200.254`.
- Reply tuple: source is internal DMZ IP `10.0.2.10`.

### Test DMZ to LAN Isolation

Log in to the DMZ web server (`10.0.2.10`) and attempt to ping the internal database server at `10.0.1.10`:

```bash
ping -c 2 -W 1 10.0.1.10
```

Output:
```
100% packet loss
```
The packets are dropped by the firewall's `forward` chain policy `drop`, confirming the DMZ cannot initiate connections into the internal LAN.

---

## 6. Step 5: Break It, Diagnose It, Fix It

### Failure Scenario 1: Port Forwarding Fails Due to Matching Public IP in Forward Chain

**The Injected Fault:**  
An administrator authors rule 5 in the `forward` chain using the public gateway IP:

```nft
iifname "eth0" oifname "eth1" ip daddr 200.200.200.254 tcp dport 80 accept
```

**The Observable Symptom:**  
External users cannot reach the web server. `curl http://200.200.200.254` times out, but `tcpdump -ni eth0` shows incoming SYN packets arriving on the gateway.

**Diagnostic Procedure:**  
Add packet logging to the forward chain:
```bash
sudo nft insert rule inet filter forward log prefix \"FORWARD-DROP: \"
```
When external clients curl, `dmesg` displays:
```
FORWARD-DROP: IN=eth0 OUT=eth1 SRC=200.200.200.1 DST=10.0.2.10 PROTO=TCP ...
```
Notice `DST=10.0.2.10`! Because DNAT occurred in `PREROUTING`, by the time the packet hits the `FORWARD` hook, its destination IP has already changed to `10.0.2.10`. The rule matching `200.200.200.254` never matches.

**The Fix:**  
Update the forward rule to match the post-DNAT destination address:
```nft
iifname "eth0" oifname "eth1" ip daddr 10.0.2.10 tcp dport 80 accept
```

---

### Failure Scenario 2: Packets Dropped Because Kernel IP Forwarding is Disabled

**The Injected Fault:**  
An administrator reboots the server without creating `/etc/sysctl.d/99-router.conf`, resetting `net.ipv4.ip_forward` to `0`.

**The Observable Symptom:**  
All transit traffic between LAN, DMZ, and WAN stops completely. Local traffic to the gateway host continues working, but no host can route through it.

**Diagnostic Procedure:**  
Check the kernel routing flag:
```bash
cat /proc/sys/net/ipv4/ip_forward
```
If the output is `0`, the kernel drops all transit frames immediately after `PREROUTING`.

**The Fix:**  
Re-enable forwarding:
```bash
sudo sysctl -w net.ipv4.ip_forward=1
```
Ensure the setting is written to `/etc/sysctl.d/99-router.conf` so it persists across reboots.

---

### Failure Scenario 3: Hairpin NAT Failure for Internal Clients Accessing the Public VIP

**The Injected Fault:**  
An internal client on LAN (`10.0.1.50`) curls the public VIP `http://200.200.200.254`.

**The Observable Symptom:**  
The connection hangs or fails with `Connection reset by peer`.

**Diagnostic Procedure:**  
When `10.0.1.50` connects to `200.200.200.254`, the gateway DNATs the destination to `10.0.2.10`.
If the server's reply routes directly back to `10.0.1.50` without traversing the firewall, the client receives a packet from `10.0.2.10` when it expected a reply from `200.200.200.254`. The client TCP stack drops the unexpected packet!

**The Fix:**  
Add a hairpin SNAT rule in `table ip nat postrouting`:
```nft
oifname "eth1" ip saddr 10.0.1.0/24 ip daddr 10.0.2.10 masquerade
```
This forces the DMZ server to reply through the gateway, allowing `nf_conntrack` to un-NAT both addresses symmetrically.

---

## 7. Step 6: Practical Engineering Challenge

To prove mastery of multi-zone firewall architecture and NAT:

1. **Add Port Forwarding for OpenVPN Gateway:**
   - External WAN traffic destined for UDP port 1194 on the public IP (`200.200.200.254`) must be forwarded to the internal VPN server at `10.0.1.10:1194`.
   - Update `table ip nat prerouting` with the matching DNAT rule.
   - Update `table inet filter forward` to permit the post-DNAT traffic from `eth0` to `eth2`.
2. **Verification Criteria:**
   - `sudo nft -c -f /etc/nftables.conf` passes with zero errors.
   - Reload ruleset with `sudo nft -f /etc/nftables.conf`.
   - Inject a UDP probe to `200.200.200.254:1194` and verify via `tcpdump -ni eth2 udp port 1194` that the packet arrives at `10.0.1.10`.
