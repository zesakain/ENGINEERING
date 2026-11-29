# Assessment Battery: Levels 1–2 (Foundational Understanding & Operational Competence)

**Target Competency:** Levels 1–2 across Domains A–M (see [Competency Matrix](../curriculum/competency-matrix.md))  
**Modalities Covered:**
- Modality 1: Oral / Conceptual Defense (Level 1)
- Modality 2: Written Technical Analysis (Levels 1–2)
- Modality 3: CLI & Man-Page Discovery (Level 2)
- Modality 4: Configuration Language Audit (Level 2)

---

## Grading Policy & Automatic Fail Criteria

Per the [Assessment Framework](../curriculum/assessment-framework.md):
- **Pass Threshold:** $\ge 80\%$ overall, with **no single section below 70%** and **zero automatic-fail violations**.
- **No Partial Credit for Fragile Hacks:** Disabling `nftables`/`ufw`, setting `chmod 777`, disabling SELinux/AppArmor, or bypassing TLS verification (`-k`) results in an immediate **0** on the relevant section.
- **Closed-Reference Rule (Modalities 1–3):** No internet search or AI assistants. Modality 1 is closed-book; Modality 3 permits only local `man`, `apropos`, `--help`, and `/usr/share/doc`.
- **Evidence-Based Verification:** Every CLI or config task requires captured command output (`ip`, `ss`, `journalctl`, `sshd -t`, `nft -c -f`) demonstrating both the defect and the verified fix.

---

## Part 1: Oral / Conceptual Defenses (Modality 1 — Level 1)

**Format:** 30-minute live oral examination (4 prompts, ~7 minutes each). No notes or terminal access.

### Prompt 1.1: Process Execution, Virtual Memory, and System Calls (Domains A, B)
> *"When you type `ls -la /var/log` in a bash shell, trace what happens from the shell parsing the command to the directory entries appearing on your terminal. Distinguish user space from kernel space, and explain how virtual memory isolates the `ls` process from `bash`."*

**Expected Mechanistic Key:**
1. **Shell Parsing & `fork()`/`execve()`:** `bash` tokenizes the line, searches `$PATH` for `ls`, calls `fork()` (or `clone()`) to create a child process with Copy-on-Write (CoW) page tables, then the child calls `execve("/usr/bin/ls", argv, envp)`.
2. **ELF Loading:** The kernel ELF loader maps `/usr/bin/ls` and the dynamic linker (`ld-linux.so`) into the child's virtual address space; `ld-linux.so` resolves shared libraries (e.g., `libc.so.6`).
3. **User vs. Kernel Space:** `ls` executes in unprivileged user mode (Ring 3 on x86_64) until it needs OS services (`openat()`, `getdents64()`, `write()`), which transition to kernel mode (Ring 0) via the `syscall` instruction.
4. **Virtual Memory Isolation:** Each process has its own virtual address space mapped to physical frames via per-process page tables (managed by the MMU and TLB). A pointer in `ls` cannot dereference `bash`'s memory because the page tables map different physical pages.
5. **Standard Streams:** `write(1, ...)` writes to file descriptor `1` (`stdout`), which is inherited from `bash` and points to the terminal/pty device.

### Prompt 1.2: Packet Encapsulation, ARP, and TCP 3-Way Handshake (Domain D)
> *"Host A (`10.10.1.10/24`) wants to open a TCP connection to Host B (`10.10.2.20/24`) through Router R (`10.10.1.1/24` and `10.10.2.1/24`). Trace the L2/L3 headers and ARP resolution before and during the TCP 3-way handshake."*

```mermaid
sequenceDiagram
    participant A as Host A (10.10.1.10)
    participant R as Router R (10.10.1.1 / 10.10.2.1)
    participant B as Host B (10.10.2.20)
    Note over A: 10.10.2.20 not in 10.10.1.0/24 -> use default GW 10.10.1.1
    A->>R: ARP Who-has 10.10.1.1? (Broadcast FF:FF:FF:FF:FF:FF)
    R-->>A: ARP Is-at MAC_R1 (Unicast)
    A->>R: Frame [Src: MAC_A, Dst: MAC_R1] | IP [Src: 10.10.1.10, Dst: 10.10.2.20] | TCP SYN
    Note over R: Decrement TTL, L3 route lookup, ARP for 10.10.2.20
    R->>B: Frame [Src: MAC_R2, Dst: MAC_B] | IP [Src: 10.10.1.10, Dst: 10.10.2.20] | TCP SYN
    B->>R: TCP SYN-ACK (L2 Dst: MAC_R2, L3 Dst: 10.10.1.10)
    R->>A: TCP SYN-ACK (L2 Dst: MAC_A, L3 Dst: 10.10.1.10)
    A->>B: TCP ACK (via R) -> Connection ESTABLISHED
```

**Expected Mechanistic Key:**
- Host A applies its `/24` mask, sees `10.10.2.20` is remote, and selects its default gateway (`10.10.1.1`).
- **L2 vs. L3 Addressing:** IP addresses (`10.10.1.10` $\rightarrow$ `10.10.2.20`) remain constant end-to-end (absent NAT); Ethernet MAC addresses change at every L3 hop (`MAC_A -> MAC_R1`, then `MAC_R2 -> MAC_B`).
- **TTL:** Router R decrements the IPv4 TTL by 1 and recomputes the IPv4 header checksum.
- **TCP Handshake:** `SYN` (client ISN), `SYN-ACK` (server ISN, `ack = client_ISN + 1`), `ACK` (`ack = server_ISN + 1`).

### Prompt 1.3: DNS Recursive vs. Authoritative Resolution (Domain F)
> *"Explain the difference between a stub resolver, a recursive resolver, and an authoritative nameserver when resolving `www.example.org`. Why does DNS normally use UDP/53, and when does it fall back to TCP/53?"*

**Expected Mechanistic Key:**
- **Stub resolver** (e.g., `glibc` `nsswitch`/systemd-resolved) sends a recursive query (`RD=1`) to its configured recursive resolver.
- **Recursive resolver** checks cache; on miss, performs iterative queries (`RD=0`) starting from root hints (`.`) $\rightarrow$ `.org` TLD NS $\rightarrow$ `example.org` authoritative NS.
- **Authoritative nameserver** answers only for zones it hosts (`AA=1`), returning records or `NXDOMAIN`/referrals without chasing other servers.
- **UDP/53 vs. TCP/53:** UDP avoids 3-way handshake overhead for small single-packet queries/responses. TCP/53 is used when the response exceeds UDP/EDNS0 buffer limits (`TC=1` truncation bit set) and for zone transfers (`AXFR`/`IXFR`).

### Prompt 1.4: Netfilter Hooks & Connection Tracking States (Domain E)
> *"In Linux `nftables`, explain the difference between the `input` and `forward` hooks, and why a stateful firewall rule `ct state established,related accept` is placed near the top of a chain."*

**Expected Mechanistic Key:**
- `input` handles packets destined for a local IP address on the host itself; `forward` handles packets routed *through* the host from one interface to another.
- `conntrack` (`nf_conntrack`) tracks 5-tuple flows in a state table (`NEW`, `ESTABLISHED`, `RELATED`, `INVALID`). Matching `established,related` early avoids re-evaluating every subsequent packet against the full ruleset (performance + allows return traffic for outbound connections).

### Objective Rubric (Part 1 — 25 Points)

| Criterion | 0–1 (Insufficient) | 2–3 (Developing) | 4–5 (Proficient) |
| :--- | :--- | :--- | :--- |
| **Mechanism Accuracy** | Confuses L2/L3, user/kernel, or recursive/authoritative | Mostly accurate with minor terminology gaps | Precise, step-by-step causal explanation |
| **Boundary Awareness** | Cannot identify where transitions occur (syscall, router hop, hook) | Identifies boundaries when prompted | Unprompted identification of all key boundaries |
| **Follow-up Resilience** | Breaks down on "what if" probes (e.g., TTL=0, `TC=1`) | Reasons partially through edge cases | Correctly predicts edge-case behavior |

*(4 prompts $\times$ 5 pts + 5 pts overall clarity/terminology = 25 pts)*

---

## Part 2: Written Technical Analysis (Modality 2 — Levels 1–2)

**Format:** 45-minute written exam. Calculator disallowed (binary/mental math only).

### Scenario 2.1: VLSM Subnetting Design (Domain D)
You are allocated the IPv4 block **`172.24.0.0/20`**. Design a Variable Length Subnet Mask (VLSM) addressing plan for the following networks with **zero overlapping ranges**, allocating largest subnets first:

| Segment | Host Requirement |
| :--- | :--- |
| `LAN-Engineering` | 900 hosts |
| `LAN-Operations` | 450 hosts |
| `LAN-DMZ` | 100 hosts |
| `LAN-Management` | 28 hosts |
| `WAN-Link-A` (P2P) | 2 hosts |
| `WAN-Link-B` (P2P) | 2 hosts |

**Deliverables:**
1. For each segment, state: **Network Address**, **CIDR Prefix**, **Subnet Mask**, **First Usable Host**, **Last Usable Host**, **Broadcast Address**.
2. State the **remaining unallocated address space** in CIDR notation.
3. Verify whether `172.24.0.0/21` can summarize `LAN-Engineering` and `LAN-Operations` without including any other subnet.

**Worked Answer Key:**
- `172.24.0.0/20` spans `172.24.0.0` – `172.24.15.255` (4,096 addresses).
1. `LAN-Engineering` (900 hosts $\rightarrow$ need $2^{10}-2 = 1022 \rightarrow /22$):
   - Network: `172.24.0.0/22` (`255.255.252.0`), Usable: `172.24.0.1` – `172.24.3.254`, Broadcast: `172.24.3.255`
2. `LAN-Operations` (450 hosts $\rightarrow$ need $2^9-2 = 510 \rightarrow /23$):
   - Network: `172.24.4.0/23` (`255.255.254.0`), Usable: `172.24.4.1` – `172.24.5.254`, Broadcast: `172.24.5.255`
3. `LAN-DMZ` (100 hosts $\rightarrow$ need $2^7-2 = 126 \rightarrow /25$):
   - Network: `172.24.6.0/25` (`255.255.255.128`), Usable: `172.24.6.1` – `172.24.6.126`, Broadcast: `172.24.6.127`
4. `LAN-Management` (28 hosts $\rightarrow$ need $2^5-2 = 30 \rightarrow /27$):
   - Network: `172.24.6.128/27` (`255.255.255.224`), Usable: `172.24.6.129` – `172.24.6.158`, Broadcast: `172.24.6.159`
5. `WAN-Link-A` (2 hosts $\rightarrow$ `/30` or `/31` per RFC 3021; if `/30`):
   - Network: `172.24.6.160/30` (`255.255.255.252`), Usable: `172.24.6.161` – `172.24.6.162`, Broadcast: `172.24.6.163`
6. `WAN-Link-B`:
   - Network: `172.24.6.164/30` (`255.255.255.252`), Usable: `172.24.6.165` – `172.24.6.166`, Broadcast: `172.24.6.167`
- **Remaining Space:** `172.24.6.168/29` (`168`–`175`), `172.24.6.176/28` (`176`–`191`), `172.24.6.192/26` (`192`–`255`), `172.24.7.0/24`, `172.24.8.0/21`.
- **Summarization Check:** `172.24.0.0/21` covers `172.24.0.0` – `172.24.7.255`, which **also includes** `LAN-DMZ`, `LAN-Management`, and the WAN links—so it is **not** an exact summary of only Engineering + Operations.

### Scenario 2.2: IPv6 Prefix Allocation & Permission Bitmasks (Domains B, D)
1. Given `2001:db8:42::/48`, allocate `/64` subnets for 4 sites, each with 3 VLANs (VLAN 10, 20, 30), using nibble-aligned site IDs (`0x1`–`0x4`) and VLAN IDs. Write the exact compressed IPv6 prefix for Site 3, VLAN 20 (`2001:db8:42:320::/64` or `2001:db8:42:0320::/64` $\rightarrow$ `2001:db8:42:320::/64`).
2. A process creates a file with mode `0666` and a directory with mode `0777` under `umask 0027`. What are the resulting octal permissions and symbolic strings?
   - File: `0666 & ~0027 = 0640` (`-rw-r-----`)
   - Directory: `0777 & ~0027 = 0750` (`drwxr-x---`)
3. Explain what the **SGID (`2000`)** bit and **Sticky (`1000`)** bit do on a directory `/srv/shared` with mode `3770`.
   - SGID (`2`): New files/subdirs inherit the directory's group owner instead of the creator's primary group.
   - Sticky (`1`): Users with write access to `/srv/shared` can only delete/rename files they own (or if they own the directory, or are `root`).

### Objective Rubric (Part 2 — 25 Points)
- VLSM table accuracy & zero overlap: **12 pts** (2 pts per subnet; 0 pts for any overlapping subnet)
- Remaining space & summarization analysis: **5 pts**
- IPv6 allocation: **3 pts**
- `umask` & special permission bits: **5 pts**

---

## Part 3: CLI & Man-Page Discovery Challenges (Modality 3 — Level 2)

**Format:** 45-minute practical lab on a live Linux VM with **no internet access**. Only `man`, `apropos`, `--help`, and local docs are permitted.

| Task | Target Tool | Challenge Prompt | Required Discovery & Verification |
| :--- | :--- | :--- | :--- |
| **3.1** | `ip(8)` | Determine which source IP and egress interface the kernel selects to reach `198.51.100.42`, and dump interface packet drop counters in JSON. | `ip route get 198.51.100.42`<br>`ip -j -s link show` (via `man ip`, `man ip-route`) |
| **3.2** | `ss(8)` | List all listening and established TCP sockets on port `22` or `443` with numeric ports, owning process names, and TCP timer info. | `ss -ntapo '( sport = :22 or sport = :443 or dport = :22 or dport = :443 )'` |
| **3.3** | `journalctl(1)` | Extract all `ssh.service` / `sshd.service` logs from the last 2 hours in `short-iso` format, and check journal disk usage. | `journalctl -u ssh -S "2 hours ago" -o short-iso --no-pager`<br>`journalctl --disk-usage` |
| **3.4** | `find(1)` & `tar(1)` | Locate all regular files under `/etc` modified in the last 24 hours with mode `0600`, and archive them into `/tmp/etc-audit.tar.gz` preserving extended attributes and numeric IDs. | `find /etc -type f -mtime -1 -perm 0600`<br>`tar --xattrs --numeric-owner -czf /tmp/etc-audit.tar.gz ...` |
| **3.5** | `openssl-x509(1ssl)` | Without `grep`, extract the Subject, Issuer, NotBefore/NotAfter, SHA-256 fingerprint, and Subject Alternative Names from `/etc/ssl/certs/lab.crt`. | `openssl x509 -in /etc/ssl/certs/lab.crt -noout -subject -issuer -dates -fingerprint -sha256 -ext subjectAltName` |

**Evidence Requirements:** Candidate must submit a transcript (`script` or command log) showing:
1. The `man` / `apropos` section used to locate the flags.
2. The exact command executed and its full output.

### Objective Rubric (Part 3 — 25 Points)
- **5 points per task** (3 pts for correct flags & execution, 2 pts for citing the exact `man` page/option documentation and clean verification output).

---

## Part 4: Basic Configuration Language Audits (Modality 4 — Level 2)

**Format:** 40-minute offline/VM audit. Identify every defect, explain its operational or security impact, provide the corrected configuration, and verify with the service's native syntax checker.

### Audit 4.1: Broken `/etc/ssh/sshd_config` (Domain C, J)
```text
Port 22
PermitRootLogin yes
PasswordAuthentication yes
PubkeyAuthentication no
AllowUsers deploy admin
DenyUsers admin
ClientAliveInterval 0
X11Forwarding yes
Subsystem sftp /usr/lib/openssh/sftp-server
```
**Defects to Identify:**
1. `PermitRootLogin yes` and `PasswordAuthentication yes` + `PubkeyAuthentication no` violate basic SSH hardening (forces password auth, disables keys, exposes root).
2. `DenyUsers admin` overrides `AllowUsers admin` (`DenyUsers` is processed before `AllowUsers` in OpenSSH), locking out `admin` despite being listed in `AllowUsers`.
3. `ClientAliveInterval 0` disables dead-client keepalive timeouts.
4. `X11Forwarding yes` increases attack surface unnecessarily on a headless server.
- **Verification:** `sshd -t -f /etc/ssh/sshd_config` (exit code 0).

### Audit 4.2: Broken `/etc/systemd/system/webapp.service` (Domain B)
```ini
[Unit]
Description=Internal Web App
After=network.target

[Service]
Type=forking
ExecStart=python3 /opt/webapp/app.py
Restart=always

[Install]
WantedBy=multi-user.target
```
**Defects to Identify:**
1. `ExecStart=python3 ...` uses a relative binary name instead of an absolute path (`/usr/bin/python3`), which `systemd` rejects.
2. `Type=forking` for a foreground Python process causes `systemd` to wait until `TimeoutStartSec` expires and kill the service. Should be `Type=simple` (or `exec`).
3. Runs as `root` by default (missing `User=`/`Group=` least-privilege directive).
4. `After=network.target` only waits for network stack initialization, not routable IP addresses (use `Wants=network-online.target` and `After=network-online.target` if binding to a specific IP).
5. `Restart=always` without `RestartSec=` can hit `StartLimitBurst` rapidly on crash loops.
- **Verification:** `systemd-analyze verify /etc/systemd/system/webapp.service`.

### Audit 4.3: Broken `/etc/nftables.conf` (Domain E)
```nft
#!/usr/sbin/nft -f
flush ruleset

table inet filter {
    chain input {
        type filter hook input priority 0; policy drop;
        tcp dport 22 accept
        iifname "lo" accept
    }
    chain forward {
        type filter hook forward priority 0; policy accept;
    }
}
```
**Defects to Identify:**
1. Missing `ct state established,related accept` (and `ct state invalid drop`) in `input`: outbound connections from the host (DNS, `apt`/`dnf`, `chrony`) will fail because return packets are dropped by `policy drop;`.
2. Missing ICMP/ICMPv6 allow rules: breaks Path MTU Discovery (`icmpv6 type nd-neighbor-solicit`, `nd-router-advert`, `packet-too-big`, `icmp type destination-unreachable`), causing IPv6 Neighbor Discovery and PMTU to fail.
3. `chain forward` has `policy accept;` on a non-router host—violates default-deny principle.
- **Verification:** `nft -c -f /etc/nftables.conf` (dry-run syntax check) + `nft list ruleset`.

### Objective Rubric (Part 4 — 25 Points)
- Audit 4.1 (`sshd_config`): **8 pts** (2 pts per defect + `sshd -t` proof)
- Audit 4.2 (`systemd` unit): **9 pts** (1.5 pts per defect + `systemd-analyze verify` proof)
- Audit 4.3 (`nftables.conf`): **8 pts** (2 pts per defect + `nft -c -f` proof)
- **Automatic Fail:** Recommending `policy accept;` on `input` or disabling `nftables`/`sshd` auth.
