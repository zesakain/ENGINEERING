# E2: Packet Filtering with nftables

**Domain:** E — Firewalls, Traffic Filtering & Network Address Translation  
**Status:** Complete  
**Prerequisites:** Network fundamentals, TCP/UDP transport, IP addressing.

---

## 1. The Engineering Challenge: Modern Kernel Packet Filtering

A Linux server connected to a network receives packets continuously. Some packets are legitimate requests destined for running services (such as SSH on port 22 or HTTPS on port 443). Other packets are malicious port scans, spoofed packets, or unauthorized connection attempts.

Without a firewall, the Linux kernel passes every incoming packet directly to whatever local socket happens to be open, leaving internal services exposed.

In modern Linux (Debian 12+), **nftables** is the authoritative Netfilter kernel subsystem that inspects, filters, and transforms network packets.

In this lesson, you will configure, validate, test, break, and fix an enterprise host firewall ruleset using `nftables`.

---

## 2. Step 1: Install nftables and Diagnostic Tools

Install `nftables` and network inspection tools on your Debian machine:

```bash
sudo apt-get update && sudo apt-get install -y nftables conntrack tcpdump
```

### Understand the commands and packages

- `sudo`: Executes the package manager with root privileges required to configure kernel Netfilter subsystems.
- `apt-get update`: Synchronizes Debian package repository indices.
- `apt-get install -y`: Installs the packages non-interactively.
- `nftables`: The userspace CLI tool (`/usr/sbin/nft`) that compiles rulesets and submits them via Netlink sockets to the kernel `nf_tables` engine.
- `conntrack`: Administrative CLI to inspect and manipulate the Linux kernel connection-tracking table (`/proc/net/nf_conntrack`).
- `tcpdump`: Packet sniffer utility used to verify packet arrival and rejection at the wire level.

Enable and verify the systemd service:

```bash
sudo systemctl enable nftables
sudo systemctl start nftables
```

---

## 3. Step 2: Configure the Host Firewall (/etc/nftables.conf)

Open `/etc/nftables.conf`:

```bash
sudo nano /etc/nftables.conf
```

Put this exact configuration into the file:

```nft
#!/usr/sbin/nft -f

flush ruleset

table inet filter {
    chain input {
        type filter hook input priority filter;
        policy drop;

        iifname "lo" accept;

        ct state established,related accept;
        ct state invalid drop;

        tcp dport 22 accept;
        tcp dport 80 accept;
        tcp dport 443 accept;

        udp dport 53 accept;
        tcp dport 53 accept;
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

---

## 4. Step 3: Understand What You Just Configured

Let us examine every single line of this ruleset.

**The Script Header & Reset**

```nft
#!/usr/sbin/nft -f
flush ruleset
```

- `#!/usr/sbin/nft -f`: Shebang line allowing `/etc/nftables.conf` to be executed directly as an executable script.
- `flush ruleset`: Atomically removes all existing tables, chains, and rules across all address families in the kernel. This ensures that reloading the file completely replaces previous rules rather than appending duplicates.

**The Table Declaration**

```nft
table inet filter {
```

- `table`: Creates a ruleset container.
- `inet`: Specifies the dual-stack address family. An `inet` table inspects both IPv4 and IPv6 packets simultaneously with a single set of rules.
- `filter`: The user-defined name of the table.

**The Input Chain**

```nft
    chain input {
        type filter hook input priority filter;
        policy drop;
```

- `chain input`: Declares a rule chain named `input`.
- `type filter`: The standard chain type for basic packet filtering.
- `hook input`: Attaches this chain to the Netfilter `NF_INET_LOCAL_IN` hook. This hook triggers for all packets addressed to local sockets on this host.
- **Why input is different from forward and output:**
  - `input`: Packets destined for processes running on this local machine.
  - `forward`: Transit packets passing through this machine to another network (routing).
  - `output`: Packets created by local processes leaving the machine.
- `priority filter`: Sets the evaluation priority to `0` (the standard Netfilter filtering priority).
- `policy drop;`: **The Fail-Closed Default Policy.** If an incoming packet reaches the end of the chain without matching any `accept` rule, the kernel silently discards it!

**Loopback Traffic**

```nft
        iifname "lo" accept;
```

- `iifname`: Matches the incoming network interface name.
- `"lo"`: The local loopback adapter (`127.0.0.1` and `::1`).
- `accept;`: Accepts the packet. Local inter-process communication (such as applications talking to a local database or local DNS resolver) must always be accepted.

**Connection Tracking (Stateful Inspection)**

```nft
        ct state established,related accept;
        ct state invalid drop;
```

- `ct state`: Queries the kernel's `nf_conntrack` connection tracking table.
- `established`: Matches packets that are part of a two-way connection that has already seen packets in both directions (e.g. established TCP session or UDP request/reply).
- `related`: Matches packets initiating a new connection that is related to an existing one (e.g. ICMP error messages or FTP data transfers).
- **Placement rule:** Putting `ct state established,related accept;` at the very top ensures that 99% of network packets match immediately in $O(1)$ time without evaluating subsequent rules.
- `invalid drop;`: Drops packets that cannot be identified (e.g. malformed TCP headers or out-of-window sequence numbers).

**Service Ports**

```nft
        tcp dport 22 accept;
        tcp dport 80 accept;
        tcp dport 443 accept;

        udp dport 53 accept;
        tcp dport 53 accept;
```

- `tcp dport`: Matches the TCP destination port.
- `22`: SSH remote management port.
- `80` & `443`: HTTP and HTTPS web server ports.
- `udp dport 53` & `tcp dport 53`: DNS query and zone transfer ports.

**Forward and Output Chains**

```nft
    chain forward {
        type filter hook forward priority filter;
        policy drop;
    }

    chain output {
        type filter hook output priority filter;
        policy accept;
    }
```

- `chain forward`: Transit traffic is dropped because this host is a standalone server, not a router.
- `chain output`: Locally generated outbound packets are permitted by default (`policy accept`).

---

## 5. Step 4: Validate, Load, and Inspect the Ruleset

### Validate syntax before applying

```bash
sudo nft -c -f /etc/nftables.conf
```

- `-c`: Check configuration syntax only without applying changes to the running kernel.
- `-f`: File to validate.
- **Expected result:** Silent exit with status code 0.

### Load the ruleset into the kernel

```bash
sudo nft -f /etc/nftables.conf
```

- Atomically transfers the entire ruleset into the kernel over a Netlink socket.

### Inspect the active ruleset

```bash
sudo nft list ruleset
```

- Dumps the active kernel tables and chains currently enforced by Netfilter.

---

## 6. Step 5: Test Packet Filtering Behavior

From another host on the network:

### 1. Test Permitted Port (SSH)

```bash
nc -zv 10.0.1.10 22
```

- `nc`: Netcat utility.
- `-z`: Zero-I/O mode (scans without sending data).
- `-v`: Verbose.
- **Expected result:** `Connection to 10.0.1.10 22 port [tcp/ssh] succeeded!`.

### 2. Test Blocked Port

Attempt to connect to an unlisted port (such as 8080):

```bash
nc -zv -w 3 10.0.1.10 8080
```

- `-w 3`: Timeout after 3 seconds.
- **Expected result:** Connection times out because the default policy is `drop`.

---

## 7. Step 6: Break It, Diagnose It, Fix It (Failure Scenarios)

### Failure 1: Missing Connection Tracking State (The One-Way Wall)

**Inject the fault:** In `/etc/nftables.conf`, comment out the connection-tracking rule:

```nft
        # ct state established,related accept;
```

Reload:
```bash
sudo nft -f /etc/nftables.conf
```

**Symptom:** You can no longer make outbound connections from the server! For example, running `curl https://debian.org` hangs indefinitely.

**Root cause:** Outbound packets leave through `chain output` (policy accept), but the reply packets returning from `debian.org` arrive at `chain input` on random high ports. Because `established` is missing, the replies hit `policy drop`!

**Fix:** Restore `ct state established,related accept;` and reload with `sudo nft -f /etc/nftables.conf`.

---

### Failure 2: Syntax Error (Missing Semicolon)

**Inject the fault:** Remove the semicolon after `policy drop` in `chain input`:

```nft
        type filter hook input priority filter;
        policy drop
```

**Diagnose:**
```bash
sudo nft -c -f /etc/nftables.conf
```

**Observable Output:**
```text
/etc/nftables.conf:8:9-12: Error: syntax error, unexpected drop, expecting semicolon
        policy drop
               ^^^^
```

**Fix:** Add the terminating semicolon `;` to `policy drop;`.

---

## 8. Practical Mastery Challenge & Acceptance Criteria

To complete this subject, implement the following requirements:

1. Add rate limiting to incoming ICMP ping packets so a remote attacker cannot flood the machine:
   `ip protocol icmp icmp type echo-request limit rate 5/second accept;`
2. Block incoming SSH attempts from a single malicious IP `203.0.113.50` before the general `tcp dport 22` rule:
   `ip saddr 203.0.113.50 drop;`
3. Validate with `sudo nft -c -f /etc/nftables.conf`.
4. Apply the configuration and verify with `sudo nft list ruleset`.

**Acceptance Test:**
- `sudo nft -c -f /etc/nftables.conf` exits with code 0.
- `nc -zv 10.0.1.10 22` succeeds from authorized hosts.
- Unlisted ports time out immediately under `policy drop`.
- Outbound curl and apt updates function normally via `ct state established,related accept`.
