# K2: Performance Engineering, SRE, High Availability, and Disaster Recovery

> **Domain:** K — Monitoring, Observability, and Reliability  
> **Subject Code:** K2  
> **Prerequisites:** Linux Kernel & Storage/Networking Fundamentals, K1 (Observability, Prometheus, Grafana)

---

## 1. Introduction and Problem Definition

Monitoring tells you *that* a system is slow or down; **Performance Engineering** explains *which* hardware or kernel subsystem is saturated, and **Site Reliability Engineering (SRE)** governs *how much* unreliability a business can tolerate before shipping features must pause in favor of reliability work.

Without structured methodologies:
- Engineers tune random `sysctl` parameters without measuring whether CPU, memory bandwidth, disk I/O, or lock contention is the actual bottleneck.
- Teams aim for "100% uptime," which is economically impossible and prevents all software deployments.
- High Availability (HA) clusters suffer **split-brain** data corruption during network partitions because quorum and fencing were ignored.
- Backups exist on paper, but **Disaster Recovery (DR)** fails during a real outage because restores were never tested under realistic RTO/RPO constraints.

---

## 2. History and Terminology

### Evolution
- **1960s–1990s:** Queuing theory (Little's Law, M/M/1 queues) and Unix `vmstat`/`iostat`/`sar` (`sysstat` package) established resource-level performance analysis.
- **2003–2016:** Google formalized **SRE** ("class of operations problems solved by software engineers"), introducing SLIs, SLOs, error budgets, and blameless postmortems.
- **2010–2016:** Brendan Gregg popularized the **USE Method** and **Flame Graphs** (`perf` + stack collapsing); Linux kernel **eBPF** (extended Berkeley Packet Filter, Linux 3.18+) transformed safe, dynamic kernel tracing, culminating in `bpftrace` (2018).
- **2015–Present:** Tom Wilkie introduced the **RED Method** for microservices; Netflix's Chaos Monkey evolved into formal **Chaos Engineering** and **Game Days**.

### Canonical Vocabulary
- **USE Method:** *Utilization, Saturation, Errors*—a checklist applied to every **resource** (CPU, RAM, disk, NIC).
- **RED Method:** *Rate, Errors, Duration*—a checklist applied to every **request-driven service**.
- **SLI (Service Level Indicator):** A quantitative measure of service behavior (e.g., ratio of HTTP 2xx responses to total requests).
- **SLO (Service Level Objective):** The target reliability threshold for an SLI over a rolling window (e.g., 99.9% over 30 days).
- **SLA (Service Level Agreement):** A legal/commercial contract with financial penalties if an SLO (usually looser than the internal SLO) is breached.
- **Error Budget:** $1 - \text{SLO}$ (e.g., $0.1\%$ of 30 days $\approx 43.2\text{ minutes}$ of allowable unavailability).
- **RTO (Recovery Time Objective):** Maximum tolerable duration of an outage before recovery completes.
- **RPO (Recovery Point Objective):** Maximum tolerable data loss measured in time (e.g., 5 minutes of transactions).
- **Split-Brain:** A state where two partitioned nodes both believe they are the sole primary/active writer, causing divergent data corruption.

---

## 3. Fundamentals

### USE Method vs. RED Method

| Methodology | Target | Metrics | Primary Question Answered |
| :--- | :--- | :--- | :--- |
| **USE** (Gregg) | Infrastructure **Resources** (CPU, RAM, Disk, NIC) | **U**tilization (% busy), **S**aturation (queue length / wait), **E**rrors (hardware/driver drops) | "Is a hardware or OS resource bottlenecking the host?" |
| **RED** (Wilkie) | Microservices / **Requests** (HTTP, gRPC, Queues) | **R**ate (req/s), **E**rrors (failed req/s), **D**uration (latency histogram: p50, p95, p99) | "Are users experiencing degraded service?" |

### Queuing Theory & Capacity Planning
By **Little's Law**:
$$L = \lambda W$$
where $L$ is the average number of requests in the system (concurrency), $\lambda$ is the arrival rate, and $W$ is the average response time. As resource utilization $\rho \to 1.0$ (100%), wait time grows non-linearly ($\propto \frac{1}{1 - \rho}$), creating the **"knee of the curve"** around 70–80% utilization. Capacity planning maintains headroom below this knee (e.g., N+1 or N+2 redundancy so losing a node does not push survivors past 80% utilization).

### SLIs, SLOs, and Error Budgets
$$\text{SLI}_{\text{availability}} = \frac{\text{Good Events}}{\text{Valid Events}} \times 100\%$$
If $\text{SLO} = 99.9\%$ over 30 days ($43{,}200$ minutes):
- **Error Budget** $= 0.1\% \times 43{,}200 = 43.2\text{ minutes}$ (or $0.1\%$ of total valid requests).
- **Policy:** While budget remains $> 0$, teams ship features rapidly. When the budget is exhausted, feature releases freeze and engineering prioritizes reliability fixes.

---

## 4. Architecture

### Linux Performance Profiling & eBPF Pipeline

```mermaid
flowchart TB
    App["User-Space Process\n(uprobes, USDT)"] --> Kernel
    subgraph Kernel["Linux Kernel"]
        PMU["Hardware PMU\n(CPU cycles, cache misses)"]
        TP["Static Tracepoints & Kprobes\n(syscalls, block I/O, TCP)"]
        eBPF["eBPF VM + Verifier\n(in-kernel maps & histograms)"]
    end
    PMU -->|perf_event_open| Perf["perf\n(perf.data -> Flame Graph SVG)"]
    TP -->|BPF_PROG_TYPE_KPROBE| eBPF
    App -->|uprobe| eBPF
    eBPF -->|ringbuf / perf_event| Bpftrace["bpftrace\n(Aggregated stdout)"]
    Proc["/proc & /sysfs"] -->|periodic read| Sysstat["vmstat / iostat / sar"]
```

### High Availability: Active-Passive (VRRP) vs. Quorum-Based Active-Active

```mermaid
flowchart LR
    Client["Clients"] --> VIP["Virtual IP (VIP)\n10.0.1.100"]
    subgraph VRRP["Active-Passive (Keepalived VRRP)"]
        N1["Node 1 (MASTER, Prio 110)"] ---|VRRP Multicast 224.0.0.18\nIP Proto 112| N2["Node 2 (BACKUP, Prio 100)"]
    end
    VIP --> N1
```

In stateful distributed systems (etcd, Consul, Patroni/PostgreSQL, Ceph), VRRP alone is unsafe because a network partition causes both nodes to claim the VIP (**split-brain**). Instead, consensus protocols (**Raft**, **Paxos**) require a strict **quorum** of $\lfloor N/2 \rfloor + 1$ nodes:
- **3 nodes:** Quorum = 2 (tolerates 1 failure).
- **5 nodes:** Quorum = 3 (tolerates 2 failures).
- **2 nodes:** Quorum = 2 (tolerates *0* failures—never deploy a 2-node consensus cluster without a tie-breaker witness/arbiter).

---

## 5. Internal Mechanisms

### `perf` & Flame Graphs
`perf record -F 99 -a -g` configures the kernel **Performance Monitoring Unit (PMU)** via the `perf_event_open(2)` syscall to trigger an NMI (Non-Maskable Interrupt) 99 times per second on every CPU core, capturing the instruction pointer and kernel/user call stacks (via frame pointers `-fno-omit-frame-pointer` or DWARF unwind tables). Collapsing identical stack traces into a **Flame Graph** renders width proportional to CPU time and height as stack depth—making hot code paths immediately visible.

### eBPF & `bpftrace` Safety Model
Traditional kernel modules could panic the kernel. **eBPF** compiles scripts into eBPF bytecode, which the kernel **in-kernel verifier** statically proves before execution:
1. No unbounded loops (guaranteed termination).
2. No out-of-bounds pointer arithmetic or uninitialized stack reads.
3. All kernel memory reads go through safe helpers (`bpf_probe_read_kernel`).
Aggregations (histograms, counts) happen inside **eBPF maps** in kernel space; only summarized maps are copied to user space, keeping overhead minimal even at millions of events/sec.

### VRRP & Keepalived Failover
Keepalived opens a raw socket for IP Protocol `112` (VRRP) targeting multicast `224.0.0.18` (IPv4) or `ff02::12` (IPv6). The `MASTER` sends advertisements every `advert_int` (e.g., `1s`). If a `BACKUP` misses $3 \times \text{advert\_int} + \text{skew\_time}$ advertisements, it transitions to `MASTER`, configures the VIP on its interface via Netlink, and broadcasts **Gratuitous ARP (GARP)** frames to update upstream L2 switch MAC tables.

---

## 6. Dependencies

| Tool / Subsystem | Required Kernel / OS / Package Dependencies | Why Required |
| :--- | :--- | :--- |
| **`perf`** | `linux-tools-<kernel>` (Debian/Ubuntu) or `perf` (RHEL); `kernel.perf_event_paranoid` sysctl; debug symbols (`-dbgsym`/`-debuginfo`) | `perf` binary must match kernel version; symbol resolution requires ELF symbols or DWARF debuginfo |
| **`bpftrace`** | Linux kernel $\ge 4.19$ (BTF `CONFIG_DEBUG_INFO_BTF=y` strongly recommended), `bpftrace` package, `CAP_BPF` + `CAP_PERFMON` (or `root`) | BTF enables CO-RE (Compile Once – Run Everywhere) without kernel headers; privileged BPF syscalls |
| **`iostat` / `sar`** | `sysstat` package; `/proc/diskstats`, `/proc/stat`, `/proc/meminfo` | Parses kernel `/proc` counters; `sar` requires `sysstat` cron/systemd timer for historical logs |
| **`keepalived`** | `keepalived` package, `CAP_NET_ADMIN` + `CAP_NET_RAW`, `net.ipv4.ip_nonlocal_bind=1` (often needed), multicast/unicast IP proto `112` allowed in firewall | Netlink VIP assignment, raw VRRP socket, and allowing services to bind to the VIP before failover |

---

## 7. Command-Line Interface

### 7.1 `perf` (13-Dimension Analysis)
1. **Binary identity:** `/usr/bin/perf` (`linux-perf` / `linux-tools-common` on Debian/Ubuntu; `perf` on RHEL).
2. **Purpose & problem solved:** Hardware/software event profiling, CPU sampling, syscall counting, and stack-trace capture for latency and CPU bottleneck analysis.
3. **Syntax grammar:** `perf <subcommand> [options] [-- <command>]` (`stat`, `record`, `report`, `top`, `script`).
4. **Options & modifiers:** `-F <hz>` (sampling frequency, e.g. `99`), `-a` (all CPUs), `-g` (call-graph/stack traces), `-p <pid>` (target process), `--call-graph dwarf`.
5. **Input:** Live kernel `perf_event_open(2)` ring buffers or `perf.data` files.
6. **Output:** Terminal TUI (`perf report`), summary counters (`perf stat` on `stderr`), or folded text (`perf script`).
7. **Side effects:** `perf record` writes `perf.data` (can grow hundreds of MBs rapidly on busy hosts).
8. **Permissions:** `root` or `CAP_PERFMON` (or `kernel.perf_event_paranoid <= -1` for unprivileged profiling).
9. **Exit status:** `0` on success; non-zero on invalid flags, missing permissions, or target command failure.
10. **Verification:** `perf stat -e cycles,instructions,cache-misses -- ls` confirms PMU counters are readable (not `<not supported>` in VMs without vPMU).
11. **Error diagnosis:** `Access to performance monitoring and observability operations is limited` → `perf_event_paranoid` is `>= 2`; run as `root` or adjust sysctl.
12. **Discovery:** `man perf`, `man perf-record`, `perf list` (lists all hardware/software/tracepoint events).
13. **Distribution/version notes:** On Debian/Ubuntu, `/usr/bin/perf` is a wrapper script checking `uname -r`; you must install `linux-tools-$(uname -r)` (or `linux-perf` on Debian 12+). On RHEL, `yum install perf` matches the active kernel.

### 7.2 `bpftrace` (13-Dimension Analysis)
1. **Binary identity:** `/usr/bin/bpftrace` (package `bpftrace`, built on LLVM/Clang + `libbpf`).
2. **Purpose & problem solved:** High-level dynamic tracing language for Linux eBPF—measuring kernel/user latency histograms, syscall counts, and block I/O sizes safely in production.
3. **Syntax grammar:** `bpftrace -e '<probe> /<filter>/ { <actions> }'` or `bpftrace <script.bt>`.
4. **Options & modifiers:** `-l '<pattern>'` (list probes), `-c '<cmd>'` (trace command), `-p <pid>`, `-f json` (JSON output).
5. **Input:** Inline one-liner, `.bt` script file, or `/usr/share/bpftrace/tools/*.bt`.
6. **Output:** Real-time or exit-time `stdout` (ASCII histograms `@us = hist(...)`, maps); compiler/verifier errors on `stderr`.
7. **Side effects:** Loads eBPF programs into the kernel and attaches probes until `Ctrl+C` (automatically detached on exit).
8. **Permissions:** `root` or `CAP_BPF` + `CAP_PERFMON` + `CAP_SYS_ADMIN` (older kernels).
9. **Exit status:** `0` on clean exit; non-zero on syntax error, verifier rejection, or missing probe.
10. **Verification:** `bpftrace -l 'tracepoint:syscalls:sys_enter_read*'` verifies BTF/tracepoint availability.
11. **Error diagnosis:** `ERROR: Can't find BTF` → Kernel lacks `CONFIG_DEBUG_INFO_BTF=y` or `/sys/kernel/btf/vmlinux`; install kernel headers (`linux-headers-$(uname -r)`).
12. **Discovery:** `man bpftrace`, `bpftrace -l`, `/usr/share/bpftrace/tools/` (prebuilt tools like `biolatency.bt`, `runqlat.bt`).
13. **Distribution/version notes:** Requires modern kernels ($\ge 5.x$ recommended for BTF). RHEL 8/9 and Ubuntu 20.04+ ship BTF-enabled kernels by default.

### 7.3 `iostat` (13-Dimension Analysis)
1. **Binary identity:** `/usr/bin/iostat` (from the `sysstat` package).
2. **Purpose & problem solved:** Reports CPU utilization and block device I/O statistics (throughput, IOPS, queue depth, latency, and %utilization) to diagnose storage bottlenecks.
3. **Syntax grammar:** `iostat [options] [interval [count]]` (e.g., `iostat -xz 1 5`).
4. **Options & modifiers:** `-x` (extended stats: `r_await`, `w_await`, `aqu-sz`, `%util`), `-z` (omit zero-activity devices), `-m` (MB/s), `-d` (devices only), `-o JSON` (machine-readable JSON).
5. **Input:** Reads `/proc/diskstats` and `/proc/stat`.
6. **Output:** Tabular `stdout` (note: the *first* report is always averages since boot; subsequent `interval` reports are live deltas).
7. **Side effects:** Read-only.
8. **Permissions:** Unprivileged user.
9. **Exit status:** `0` on success; `1` on invalid device or options.
10. **Verification:** Cross-check device names against `lsblk`.
11. **Error diagnosis:** High `%util` (100%) on NVMe/RAID with low `await` (< 1ms) is normal because modern NVMe queues multiple parallel requests—check `await` and `aqu-sz` for true saturation.
12. **Discovery:** `man iostat`, `iostat --help`.
13. **Distribution/version notes:** `sysstat` v12+ (Debian 11+, RHEL 9) renamed `avgqu-sz` to `aqu-sz` and `svctm` was removed as misleading.

### 7.4 `vmstat` (13-Dimension Analysis)
1. **Binary identity:** `/usr/bin/vmstat` (from the `procps` / `procps-ng` package).
2. **Purpose & problem solved:** Displays a high-level snapshot of virtual memory, process run queues, paging/swapping, interrupts, context switches, and CPU breakdown.
3. **Syntax grammar:** `vmstat [options] [delay [count]]` (e.g., `vmstat -SM 1 10`).
4. **Options & modifiers:** `-S M` (display in MiB), `-t` (append timestamps), `-w` (wide output), `-d` (disk stats), `-a` (active/inactive memory).
5. **Input:** Reads `/proc/meminfo`, `/proc/stat`, `/proc/vmstat`.
6. **Output:** Fixed-column `stdout`: `r` (runnable threads—saturation if $> \text{vCPUs}$), `b` (uninterruptible I/O sleep), `si`/`so` (swap in/out—non-zero indicates memory pressure), `cs` (context switches), `us`/`sy`/`id`/`wa`/`st` (user, kernel, idle, iowait, steal CPU %).
7. **Side effects:** Read-only.
8. **Permissions:** Unprivileged user.
9. **Exit status:** `0` on success; non-zero on invalid flags.
10. **Verification:** Compare `free` / `buff` / `cache` against `free -m`.
11. **Error diagnosis:** High `wa` (iowait) means CPUs are idle *waiting* for disk/NFS I/O; high `st` (steal) means the hypervisor is throttling the VM's CPU.
12. **Discovery:** `man vmstat`, `vmstat --help`.
13. **Distribution/version notes:** Consistent across Debian/Ubuntu (`procps`) and RHEL (`procps-ng`); `-t` timestamp flag available in `procps-ng` 3.3+.

---

## 8. Configuration Language

### 8.1 `keepalived.conf` Grammar
- **Purpose & parser:** Parsed by `keepalived` (`/etc/keepalived/keepalived.conf`) at startup and `SIGHUP`.
- **Lexical & syntactic structure:** C-like curly-brace blocks (`{ ... }`) with whitespace-separated keywords and values. Comments use `#` or `!`.
- **Scope & precedence:** `global_defs` applies daemon-wide (`router_id`, `enable_script_security`). `vrrp_script` defines health checks; `vrrp_instance` binds a VIP to an interface with a `state` (`MASTER`/`BACKUP`), `virtual_router_id` (1–255, must match peers), `priority` (higher wins), and `track_script`.
- **Validation & error behavior:** `keepalived -t -f /etc/keepalived/keepalived.conf`. Fail-closed on syntax error.

```text
global_defs {
    router_id LB_NODE_01
    enable_script_security
}

vrrp_script chk_haproxy {
    script "/usr/bin/killall -0 haproxy"
    interval 2
    weight -20
    fall 2
    rise 2
}

vrrp_instance VI_1 {
    state MASTER
    interface eth0
    virtual_router_id 51
    priority 110
    advert_int 1
    authentication {
        auth_type PASS
        auth_pass S3cr3tP4ss   # Truncated to 8 chars by VRRPv2 spec
    }
    virtual_ipaddress {
        10.0.1.100/24 dev eth0
    }
    track_script {
        chk_haproxy
    }
}
```

### 8.2 `bpftrace` Language Grammar
- **Structure:** `probe1, probe2 /filter_predicate/ { statements }`
- **Special probes:** `BEGIN` (runs at start), `END` (runs on exit), `interval:s:1` (periodic timer).
- **Built-ins:** `pid`, `tid`, `comm`, `kstack`, `ustack`, `nsecs`, `arg0..argN`, `retval`.
- **Maps:** Associative arrays `@name[key] = count();` or histograms `@lat = hist(nsecs - @start[tid]);`. Maps are automatically printed on `END`.

---

## 9. Installation and Implementation

### Installing Profiling & HA Tools

**Debian / Ubuntu:**
```bash
sudo apt update
sudo apt install -y sysstat linux-tools-common linux-tools-$(uname -r) bpftrace keepalived
# Enable sysstat historical sar collection
sudo sed -i 's/ENABLED="false"/ENABLED="true"/' /etc/default/sysstat
sudo systemctl enable --now sysstat
```

**RHEL / Rocky / AlmaLinux:**
```bash
sudo dnf install -y sysstat perf bpftrace keepalived
sudo systemctl enable --now sysstat keepalived
```

**Required Kernel Sysctls for Keepalived VIP Binding:**
```bash
# Allow services (HAProxy/Nginx) to bind to the VIP even when node is BACKUP
echo "net.ipv4.ip_nonlocal_bind = 1" | sudo tee /etc/sysctl.d/99-keepalived.conf
sudo sysctl --system
```

---

## 10. Verification

1. **Profiling Tools:**
   ```bash
   vmstat -t 1 3
   iostat -xz 1 2
   sudo perf stat -a -- sleep 1
   sudo bpftrace -e 'tracepoint:syscalls:sys_enter_openat { @[comm] = count(); } interval:s:2 { exit(); }'
   ```
2. **Keepalived VRRP State:**
   ```bash
   sudo keepalived -t -f /etc/keepalived/keepalived.conf
   ip addr show dev eth0   # Confirm 10.0.1.100/24 is present ONLY on MASTER
   sudo tcpdump -i eth0 -n proto 112 -c 3   # Observe VRRP advertisements
   ```
3. **Backup & DR Verification:** Verify automated restore checksums and measure actual restore duration against RTO.

---

## 11. Troubleshooting

### 10-Step Performance & Reliability Diagnostic Method
1. **Classify the symptom:** Is it latency, throughput, error rate (RED), or host outage?
2. **Check RED metrics first:** Confirm whether the issue is global or isolated to one endpoint/AZ.
3. **Run the 60-second Linux USE checklist:**
   - `uptime` (load average vs vCPU count)
   - `vmstat 1` (`r` > vCPUs = CPU saturation; `si`/`so` > 0 = memory thrashing; `wa` = I/O wait)
   - `iostat -xz 1` (`await` and `aqu-sz` spikes = storage saturation)
   - `sar -n DEV,TCP 1` (NIC drops/retransmits)
4. **Check `dmesg -T`:** Look for OOM kills, NVMe/SCSI resets, or conntrack table full (`nf_conntrack: table full`).
5. **Profile CPU hotspots:** `perf record -F 99 -a -g -- sleep 15` → generate Flame Graph.
6. **Profile off-CPU / I/O latency:** Use `bpftrace` (`biolatency.bt`, `runqlat.bt`) if CPU is idle but requests are slow.
7. **For HA/VRRP issues, check interface & firewall:** Is IP protocol `112` (VRRP) allowed between peers?
8. **Check split-brain:** Run `ip addr` on *both* Keepalived nodes; if both hold the VIP, VRRP packets are blocked.
9. **Check quorum state:** For Raft/Patroni/etcd, query cluster member health (`etcdctl endpoint status`).
10. **Verify DR backups:** Ensure WAL archiving or snapshot replication is not lagging behind RPO.

### Common Failure Modes
- **Dual-MASTER Split-Brain in Keepalived:** Firewall (`nftables`/`firewalld`) drops multicast `224.0.0.18` proto `112`, or cloud VPCs block multicast entirely. *Fix:* Allow proto `112` explicitly and use `unicast_peer { <peer_ip> }` in `keepalived.conf` on cloud networks.
- **Silent Backup Rot:** Backups run daily with exit code `0`, but produce empty archives or corrupt DB dumps. *Fix:* Automated periodic restore tests into an isolated staging environment.

---

## 12. Security

1. **Profiling Least Privilege:** `perf` and `bpftrace` can read kernel memory and inspect process arguments. Restrict `kernel.perf_event_paranoid=2` (or `3` on Debian) in production and grant `CAP_BPF`/`CAP_PERFMON` only to authorized SRE tooling or break-glass `sudo`.
2. **VRRP Authentication:** VRRPv2 `PASS` authentication transmits an 8-byte plaintext password on the wire—it prevents accidental misconfiguration, *not* malicious spoofing. Isolate VRRP traffic on a dedicated management/heartbeat VLAN or use IPsec AH/ESP where supported.
3. **Immutable DR Backups:** Ransomware targets backup repositories first. Enforce **3-2-1** backups with **object-lock (WORM)** or air-gapped credentials so compromised production hosts cannot `DELETE` historical snapshots.
4. **Chaos Engineering Blast Radius:** Always run fault injection in staging first, enforce automatic abort conditions (if error budget burn exceeds threshold), and restrict chaos agents via RBAC.

---

## 13. Advanced Engineering

### Blameless Postmortems (RCA)
Human error ("engineer ran `rm -rf`") is never a root cause—it is a symptom of missing guardrails. A blameless RCA documents:
1. **Impact & SLO Burn:** Exact duration, user impact, and % of 30-day error budget consumed.
2. **Timeline (UTC):** Detection, escalation, mitigation, and resolution timestamps.
3. **Contributing Factors:** Technical, architectural, and process gaps (using "How did the system allow this?" rather than "Who did it?").
4. **Corrective Action Items:** Concrete engineering tickets with owners and due dates (e.g., add `--dry-run`, add quorum check).

### Chaos Engineering & Game Days
1. Define a **steady-state hypothesis** (e.g., "API p99 < 200ms and 5xx < 0.1%").
2. Inject a controlled real-world fault (kill primary DB, inject 150ms network latency via `tc netem`, partition 1 AZ).
3. Observe whether automated failover, circuit breakers, and alerts behave within RTO/RPO.
4. Abort immediately if steady state degrades beyond the safety threshold.

---

## 14. Practical Laboratories

### Lab K2: Linux Performance Bottleneck Diagnosis & VRRP Failover Fault Injection

1. **Learning Objective:** Diagnose simulated CPU and disk I/O saturation using `vmstat`, `iostat`, `perf`, and `bpftrace`; configure a 2-node Keepalived VIP and diagnose a split-brain fault.
2. **Required Knowledge:** Linux processes, `iproute2`, `systemd`, basic networking.
3. **Required Environment:** 2 Linux VMs on a shared L2 bridge (`10.0.1.11` and `10.0.1.12`) with `sysstat`, `perf`, `bpftrace`, `keepalived`, and `stress-ng` installed.
4. **Topology:**
   ```text
   [Node 1: 10.0.1.11 (MASTER)] <---VRRP (proto 112)---> [Node 2: 10.0.1.12 (BACKUP)]
                 |
           VIP: 10.0.1.100/24
   ```
5. **Addressing & Naming Plan:** `node1` (`10.0.1.11/24`), `node2` (`10.0.1.12/24`), VIP (`10.0.1.100/24`).
6. **Initial Conditions:** Both nodes reachable via ICMP; `keepalived` not yet configured.
7. **Tasks:**
   - **Part A (Performance):** Run `stress-ng --cpu 4 --timeout 20s` on `node1`. Simultaneously observe `vmstat 1` (`r` queue) and capture CPU profile with `perf record -F 99 -a -g -- sleep 10`.
   - **Part B (I/O):** Run `stress-ng --hdd 2 --timeout 20s` and observe `iostat -xz 1` (`aqu-sz`, `w_await`, `%util`) and `bpftrace` syscall counts.
   - **Part C (HA):** Configure `keepalived.conf` on `node1` (priority 110) and `node2` (priority 100) for VIP `10.0.1.100/24`.
8. **Expected Behavior:** `node1` holds `10.0.1.100/24`; stopping `keepalived` on `node1` moves the VIP to `node2` within ~3 seconds.
9. **Verification Commands:**
   ```bash
   ip -br addr show dev eth0   # Confirm VIP on MASTER only
   perf report --stdio | head -n 30
   ```
10. **Failure Scenarios (Deliberate Fault Injection):**
    - **Fault A (Split-Brain):** On `node2`, block VRRP protocol `112` (`sudo nft add rule inet filter input ip protocol 112 drop`). Observe *both* `node1` and `node2` claiming `10.0.1.100/24`.
    - **Fault B (Missing Non-Local Bind):** Set `net.ipv4.ip_nonlocal_bind=0` on `node2` and attempt to start a service bound explicitly to `10.0.1.100:8080` while `node2` is `BACKUP` → `Cannot assign requested address`.
11. **Systematic Troubleshooting Guide:** Run `tcpdump -i eth0 proto 112` on both nodes to see one-way/dropped VRRP packets, inspect `nft list ruleset`, and verify `sysctl net.ipv4.ip_nonlocal_bind`.
12. **Cleanup and Recovery:** Flush the injected `nft` drop rule, verify `node2` yields the VIP back to `node1`, and remove temporary `perf.data` files.
13. **Further Experiments:** Measure actual `read` latency distribution during `stress-ng --hdd 2` using `bpftrace -e 'tracepoint:syscalls:sys_enter_write { @s[tid]=nsecs; } tracepoint:syscalls:sys_exit_write /@s[tid]/ { @ns=hist(nsecs-@s[tid]); delete(@s[tid]); }'`.

---

## 15. Assessment

| Level | Focus | Assessment Prompt |
| :--- | :--- | :--- |
| **Level 1 (Recall)** | Methodologies | State what USE and RED stand for and give one concrete Linux metric for each letter. |
| **Level 2 (Comprehension)** | SRE Math | A service has a 99.95% monthly (30-day) availability SLO. Calculate the exact monthly error budget in minutes. |
| **Level 3 (Application)** | CLI Profiling | Write a `bpftrace` one-liner that counts `execve` syscalls per process name (`comm`) and prints the map on exit. |
| **Level 4 (Analysis)** | Troubleshooting | `vmstat 1` shows `r=18`, `b=0`, `us=95`, `wa=0` on a 4-vCPU host, while `iostat -xz 1` shows `%util=1.0`. Identify the saturated subsystem and which tool you will run next to isolate the offending function. |
| **Level 5 (Synthesis)** | HA & DR Design | Design an active-passive multi-AZ PostgreSQL + HAProxy architecture with RTO < 60s and RPO < 5s, explaining how you prevent split-brain and how you validate DR quarterly via a Game Day. |

---

## 16. References

- **Brendan Gregg:** *Systems Performance: Enterprise and the Cloud* (2nd Ed., Addison-Wesley, 2020) — USE Method, Flame Graphs, eBPF/bpftrace.
- **Google SRE Book:** *Site Reliability Engineering: How Google Runs Production Systems* (Beyer, Jones, Petoff, Murphy; O'Reilly, 2016) — SLIs, SLOs, Error Budgets, Blameless Postmortems.
- **RFC 5798:** *Virtual Router Redundancy Protocol (VRRP) Version 3 for IPv4 and IPv6* (IETF, March 2010).
- **Linux Kernel Documentation:** *eBPF & `perf_event_open`* (`Documentation/bpf/`, `man 2 perf_event_open`).
- **Linux Man-Pages:** `perf(1)`, `perf-record(1)`, `bpftrace(8)`, `iostat(1)`, `vmstat(8)`, `sar(1)`, `keepalived(8)`, `keepalived.conf(5)`.
