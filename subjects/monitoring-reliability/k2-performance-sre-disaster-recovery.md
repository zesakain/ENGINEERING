# K2: Performance Engineering, SRE, High Availability, and Disaster Recovery

> **Domain:** K — Monitoring, Observability, and Reliability  
> **Subject Code:** K2  
> **Prerequisites:** Linux Kernel & Storage/Networking Fundamentals, K1 (Observability, Prometheus, Grafana)

---

## 1. Introduction and Problem Definition

### The Diagnosis and Reliability Gap
Observability (K1) tells you *that* a service is slow or violating its error budget; **Performance Engineering** isolates *which* hardware, kernel, or lock subsystem is saturated, and **Site Reliability Engineering (SRE)** governs *how much* unreliability a business can tolerate before feature velocity must pause in favor of reliability work.

Without structured performance and reliability engineering:
- **Cargo-cult tuning:** Engineers copy random `sysctl` parameters from blog posts without measuring whether CPU, memory bandwidth, disk I/O, or kernel lock contention is the actual bottleneck.
- **The 100% uptime fallacy:** Teams aim for "100% availability," which is both physically impossible and operationally paralyzing (every code deploy, kernel patch, and hardware swap introduces risk).
- **Split-brain data corruption:** High Availability (HA) clusters fail catastrophically during network partitions because quorum and fencing were omitted.
- **Untested Disaster Recovery (DR):** Backups run daily with exit code `0`, but restores fail during a real outage because RTO/RPO constraints, key dependencies, and data integrity were never tested under realistic conditions.

---

## 2. History and Terminology

### Evolution
- **1960s–1990s:** Queuing theory (John Little's 1961 proof of $L = \lambda W$, M/M/1 queues) and Unix `vmstat`/`iostat`/`sar` (`sysstat` package) established quantitative resource-level performance analysis.
- **2003–2016:** Google formalized **SRE** ("what happens when you ask a software engineer to design an operations team"), introducing SLIs, SLOs, error budgets, and blameless postmortems.
- **2010–2016:** Brendan Gregg popularized the **USE Method** and **Flame Graphs** (`perf` + stack collapsing); Linux kernel **eBPF** (extended Berkeley Packet Filter, Linux 3.18+) transformed safe, dynamic kernel tracing, culminating in `bpftrace` (2018).
- **2015–Present:** Tom Wilkie introduced the **RED Method** for microservices; Netflix's Chaos Monkey evolved into formal **Chaos Engineering** and **Game Days**.

### SRE Principles and System Diagnostics Mechanics
Engineering resilient production operations balances rigorous performance profiling with quantitative reliability contracts:
- **Resource Profiling (`USE` Method)**: Brendan Gregg's methodology evaluating physical and kernel subsystems. For every resource (CPU, memory, disk, network), engineers inspect **Utilization** (percent of time busy), **Saturation** (queue backlog or throttled work), and **Errors** (hardware failures or driver drops).
- **Service Request Profiling (`RED` Method)**: Tom Wilkie's request-driven architecture framework evaluating service endpoints by **Rate** (requests processed per second), **Errors** (failed transactions per second), and **Duration** (latency distribution and percentiles).
- **Reliability Framework (`SLI`, `SLO`, `SLA`)**: Quantitative measurement of service dependability. A **Service Level Indicator** measures real-time performance (e.g., ratio of successful HTTP responses). A **Service Level Objective** establishes the target reliability contract over a sliding window (`99.9%` over 30 days). A **Service Level Agreement** is the business contract defining financial liabilities if external terms are breached.
- **Error Budget Management**: The calculated reliability margin defined by $1 - \text{SLO}$ (e.g., $0.1\%$ over 30 days $\approx 43.2\text{ minutes}$ of tolerable disruption). Error budgets govern development velocity: when exhausted, feature deployments halt in favor of reliability engineering.
- **Disaster Bounds (`RTO` & `RPO`)**: The operational recovery boundaries. **Recovery Time Objective** dictates the maximum duration a service may remain unavailable during an incident; **Recovery Point Objective** specifies the maximum tolerable data loss window measured backwards in time.
- **Split-Brain Anomaly**: A catastrophic distributed state failure occurring when network partitions sever communication between cluster peers. If multiple nodes simultaneously assume primary write authority without quorum verification, divergent mutations irreparably corrupt shared data.

---

## 3. Fundamentals

### USE Method vs. RED Method
These two methodologies are complementary: **RED** diagnoses *user-facing symptoms* at the service boundary; **USE** diagnoses *resource-level causes* inside the host.

| Methodology | Target | Metrics | Primary Question Answered |
| :--- | :--- | :--- | :--- |
| **USE** (Gregg) | Infrastructure **Resources** (CPU, RAM, Disk, NIC) | **U**tilization (% busy), **S**aturation (queue length / wait), **E**rrors (hardware/driver drops) | "Is a hardware or OS resource bottlenecking the host?" |
| **RED** (Wilkie) | Microservices / **Requests** (HTTP, gRPC, Queues) | **R**ate (req/s), **E**rrors (failed req/s), **D**uration (latency histogram: p50, p95, p99) | "Are users experiencing degraded service?" |

### Queuing Theory, Little's Law, and Capacity Planning
**Little's Law** (1961) holds for *any* stable queuing system regardless of arrival distribution:
$$L = \lambda W$$
where $L$ is the average number of requests in the system (concurrency), $\lambda$ is the average arrival rate (req/s), and $W$ is the average time a request spends in the system (latency).

For a single-server Markovian queue (**M/M/1**) with service rate $\mu$ (mean service time $S = 1/\mu$) and utilization $\rho = \lambda / \mu$ (for $\rho < 1$):
$$W = \frac{1}{\mu - \lambda} = \frac{S}{1 - \rho}$$

**Why 70–80% Utilization Is the "Knee of the Curve":**
- At $\rho = 0.50$ (50% busy): $W = \frac{S}{1 - 0.50} = 2S$ (latency is $2\times$ bare service time).
- At $\rho = 0.80$ (80% busy): $W = \frac{S}{1 - 0.80} = 5S$.
- At $\rho = 0.95$ (95% busy): $W = \frac{S}{1 - 0.95} = 20S$ (queues explode asymptotically as $\rho \to 1$).

*Worked Capacity Example:* Suppose a database handles $\lambda = 400\text{ req/s}$ across $N = 2$ replicas ($200\text{ req/s}$ each), and each replica has $\mu = 400\text{ req/s}$ ($\rho = 0.50$). If one replica fails, the survivor absorbs all $400\text{ req/s}$ ($\rho = 1.0 \implies W \to \infty$, total outage). **N+1 / N+2 redundancy** ensures that losing a node keeps surviving nodes below $\rho \le 0.75$.

### SLIs, SLOs, Composite Availability, and Error Budgets
$$\text{SLI}_{\text{availability}} = \frac{\text{Good Events}}{\text{Valid Events}} \times 100\%$$
If $\text{SLO} = 99.9\%$ over 30 days ($43{,}200$ minutes), the **Error Budget** is $0.1\% \times 43{,}200 = 43.2\text{ minutes}$. While budget remains $> 0$, teams ship features rapidly; when exhausted, feature releases freeze until reliability work restores margin.

**Composite Availability Math:**
- **Serial Dependencies** ($k$ required services in the critical path):
  $$A_{\text{serial}} = \prod_{i=1}^{k} A_i$$
  If a checkout flow depends on 3 serial services each at $99.9\%$ ($0.999$), total availability is $0.999^3 \approx 99.7\%$—already breaching a $99.9\%$ product SLO!
- **Parallel Redundancy** ($k$ independent active-active replicas):
  $$A_{\text{parallel}} = 1 - \prod_{i=1}^{k} (1 - A_i)$$
  Two independent $99.9\%$ ($0.001$ failure) paths yield $1 - 0.001^2 = 99.9999\%$ ("six nines")—provided they share **no common-mode failure** (same AZ, same power, same bad config push).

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

In stateless load balancers (HAProxy/Nginx), VRRP provides sub-3-second VIP failover. In **stateful** distributed systems (etcd, Consul, Patroni/PostgreSQL, Ceph), VRRP alone is unsafe because a network partition causes both nodes to claim the VIP (**split-brain**). Instead, consensus protocols (**Raft**, **Paxos**) require a strict **quorum** of $\lfloor N/2 \rfloor + 1$ nodes:
- **3 nodes:** Quorum = 2 (tolerates 1 failure).
- **5 nodes:** Quorum = 3 (tolerates 2 failures).
- **2 nodes:** Quorum = 2 (tolerates *0* failures—never deploy a 2-node consensus cluster without a tie-breaker witness/arbiter).

---

## 5. Internal Mechanisms

### `perf` & Flame Graphs
`perf record -F 99 -a -g` configures the kernel **Performance Monitoring Unit (PMU)** via the `perf_event_open(2)` syscall to trigger an NMI (Non-Maskable Interrupt) 99 times per second on every CPU core (99 Hz avoids lockstep sampling with 100 Hz kernel timer ticks). On each sample, the kernel captures the instruction pointer and kernel/user call stacks (via frame pointers `-fno-omit-frame-pointer` or DWARF unwind tables). Collapsing identical stack traces into a **Flame Graph** renders horizontal width proportional to CPU time and vertical height as stack depth—making hot code paths immediately visible.

### eBPF & `bpftrace` Safety Model
Traditional kernel modules could dereference null pointers or loop infinitely, panicking the entire OS. **eBPF** compiles `bpftrace` scripts into eBPF bytecode, which the kernel **in-kernel verifier** statically proves safe before execution:
1. **Bounded execution:** No unbounded loops (guaranteed termination).
2. **Memory safety:** No out-of-bounds pointer arithmetic or uninitialized stack reads.
3. **Controlled kernel reads:** All kernel memory reads go through safe helpers (`bpf_probe_read_kernel`).
Aggregations (counts, `hist()`, `lhist()`) occur inside **eBPF maps** in kernel space; only summarized maps are copied to user space, keeping overhead minimal even at millions of events/sec.

### VRRP & Keepalived Failover Timing
Keepalived opens a raw socket for IP Protocol `112` (VRRP) targeting multicast `224.0.0.18` (IPv4) or `ff02::12` (IPv6). The `MASTER` transmits advertisements every `advert_int` seconds (e.g., `1s`). A `BACKUP` transitions to `MASTER` after missing $3$ advertisements plus a priority-dependent skew time:
$$\text{Master\_Down\_Interval} = 3 \times \text{advert\_int} + \text{skew\_time}, \quad \text{skew\_time} = \frac{256 - \text{priority}}{256} \times \text{advert\_int}$$
For `advert_int = 1s` and `priority = 100`: $\text{Master\_Down\_Interval} = 3 + \frac{156}{256} \approx 3.61\text{ seconds}$. Upon promotion, Keepalived adds the VIP via Netlink and broadcasts **Gratuitous ARP (GARP)** frames to update upstream L2 switch MAC tables.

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

### 7.1 `perf` — Full 10-Part Command Pedagogy

- **A. Problem & Motivation:** When `vmstat` shows 95% user CPU (`us=95`), you know *which* resource is saturated, but not *which function* is burning CPU. `perf` samples the hardware PMU and kernel events to pinpoint exact hot functions and call stacks.
- **B. Command Identity:** `/usr/bin/perf` (`linux-perf` / `linux-tools-common` on Debian/Ubuntu; `perf` on RHEL).
- **C. Syntax Grammar:** `perf <subcommand> [options] [-- <command>]` (`stat`, `record`, `report`, `top`, `script`).
- **D. Token-by-Token Explanation:**
  ```bash
  sudo perf record -F 99 -a -g -- sleep 15
  ```
  - `perf`: Invokes the Linux performance counter CLI.
  - `record`: Captures samples into `perf.data` for offline analysis.
  - `-F 99`: Samples at `99 Hz` (avoids lockstep aliasing with 100 Hz kernel timer interrupts).
  - `-a`: System-wide profiling across **all** CPU cores.
  - `-g`: Captures call-graph (stack traces) so you see *who called* the hot function.
  - `--`: Separates `perf` flags from the target command.
  - `sleep 15`: Bounds profiling duration to exactly 15 seconds.
- **E. Engineering Decision Analysis (`perf` vs. `bpftrace`):**
  - Use **`perf`** for **on-CPU profiling**, hardware PMU counters (IPC, L3 cache misses, branch mispredictions), and **Flame Graphs**.
  - Use **`bpftrace`** for **off-CPU / latency distributions** (block I/O latency, scheduler run-queue latency, syscall duration histograms) and ad-hoc kernel/user event filtering without writing huge `perf.data` files.
- **F. Input/Output Semantics:** Reads `perf_event_open(2)` kernel ring buffers; `perf record` writes `./perf.data`; `perf report --stdio` prints percentage-sorted call trees to `stdout`.
- **G. Reproducible Execution & Observation:**
  ```bash
  sudo perf stat -e cycles,instructions,cache-misses -- ls /usr/bin > /dev/null
  # Observe IPC (instructions per cycle) and cache-miss % on stderr
  ```
- **H. Variations & Counterexamples:**
  - *Variation:* `perf record -F 99 -p $(pgrep nginx | head -1) --call-graph dwarf -- sleep 10` (uses DWARF unwinding when binaries lack frame pointers).
  - *Counterexample:* Running `perf record -a` indefinitely without `sleep` or timeout fills disk with multi-GB `perf.data`.
- **I. Verification & Troubleshooting:** `Access to performance monitoring and observability operations is limited` → `kernel.perf_event_paranoid >= 2`; run as `root` or grant `CAP_PERFMON`. In VMs without vPMU, `perf stat` shows `<not supported>` for hardware events—use software/tracepoint events (`-e task-clock,context-switches`).
- **J. Discovery & Transfer:** `man perf`, `man perf-record`, `perf list`.

### 7.2 `bpftrace` — Full 10-Part Command Pedagogy

- **A. Problem & Motivation:** `perf` excels at "what is running on CPU," but cannot easily answer "how long did `write()` syscalls take?" or "which process is issuing 4KB random reads?" `bpftrace` safely attaches eBPF probes to kernel tracepoints, kprobes, and user uprobes with in-kernel histograms.
- **B. Command Identity:** `/usr/bin/bpftrace` (package `bpftrace`, built on LLVM/Clang + `libbpf`).
- **C. Syntax Grammar:** `bpftrace -e '<probe> /<filter>/ { <actions> }'` or `bpftrace <script.bt>`.
- **D. Token-by-Token Explanation:**
  ```bash
  sudo bpftrace -e 'tracepoint:syscalls:sys_enter_openat { @[comm] = count(); } interval:s:5 { exit(); }'
  ```
  - `-e '...'`: Executes an inline `bpftrace` program.
  - `tracepoint:syscalls:sys_enter_openat`: Attaches to the stable kernel syscall entry tracepoint for `openat(2)`.
  - `{ @[comm] = count(); }`: Increments an in-kernel eBPF map `@` keyed by process name (`comm`).
  - `interval:s:5 { exit(); }`: Fires after 5 seconds and cleanly exits, printing the map to `stdout`.
- **E. Engineering Decision Analysis (Tracepoints vs. Kprobes vs. Uprobes):**
  - Prefer **static `tracepoint:`** probes whenever available—their ABI is stable across kernel versions. Use **`kprobe:`** only when no tracepoint exists (internal kernel function names/args can change across kernel releases). Use **`uprobe:`** for user-space functions (e.g., `ssl_write`), mindful of higher overhead on ultra-hot functions.
- **F. Input/Output Semantics:** Compiles script to eBPF bytecode; prints ASCII histograms (`hist()`) and associative maps to `stdout` on exit (or `Ctrl+C`); compiler/verifier errors go to `stderr`.
- **G. Reproducible Execution & Observation:**
  ```bash
  sudo bpftrace -l 'tracepoint:block:block_rq_*'
  ```
- **H. Variations & Counterexamples:**
  - *Variation:* `/usr/share/bpftrace/tools/biolatency.bt` (prebuilt block I/O latency histogram).
  - *Counterexample:* Tracing `kprobe:tcp_sendmsg` without filtering on a 100Gbps host without aggregation (printing every packet with `printf()`) floods the ring buffer and drops events. Always aggregate in `@maps`.
- **I. Verification & Troubleshooting:** `ERROR: Can't find BTF` → Kernel lacks `CONFIG_DEBUG_INFO_BTF=y` (`/sys/kernel/btf/vmlinux`); install `linux-headers-$(uname -r)` or upgrade kernel.
- **J. Discovery & Transfer:** `man bpftrace`, `bpftrace -l`, `/usr/share/bpftrace/tools/*.bt`.

### 7.3 `iostat` — Full 10-Part Command Pedagogy

- **A. Problem & Motivation:** When application latency spikes while CPU is mostly idle (`wa` high in `vmstat`), you need to know *which* block device (`nvme0n1`, `sda`, `dm-0`) is saturated, its IOPS, throughput, queue depth, and average I/O wait time.
- **B. Command Identity:** `/usr/bin/iostat` (from the `sysstat` package).
- **C. Syntax Grammar:** `iostat [options] [interval [count]]`
- **D. Token-by-Token Explanation:**
  ```bash
  iostat -xz 1 5
  ```
  - `-x`: Extended statistics (`r_await`, `w_await`, `aqu-sz`, `%util`).
  - `-z`: Suppresses devices with zero activity during the interval (reduces noise from `loop*` devices).
  - `1`: Sampling interval of 1 second.
  - `5`: Print 5 reports and exit.
- **E. Engineering Decision Analysis (`%util` vs. `await` & `aqu-sz`):**
  - On single-spindle HDDs, `%util = 100%` meant complete saturation. On modern **NVMe SSDs and hardware RAID**, devices process dozens of parallel queues; `%util` can hit `100%` even when the device is only 10% busy. Always judge saturation by **`r_await` / `w_await`** (latency in ms) and **`aqu-sz`** (average queue length), not `%util` alone.
- **F. Input/Output Semantics:** Reads `/proc/diskstats` and `/proc/stat`. **Critical quirk:** The *first* report is always cumulative averages since boot; only reports $2 \dots N$ show live 1-second deltas!
- **G. Reproducible Execution & Observation:** `iostat -xz -o JSON 1 2` (machine-readable JSON).
- **H. Variations & Counterexamples:** *Counterexample:* Running `iostat -x` with no `interval` argument—you only get the boot-time average, which completely hides a 10-second I/O storm.
- **I. Verification & Troubleshooting:** Cross-check device names against `lsblk` or `/dev/mapper/`.
- **J. Discovery & Transfer:** `man iostat`, `iostat --help`.

### 7.4 `vmstat` — Full 10-Part Command Pedagogy

- **A. Problem & Motivation:** During an incident, you need a 5-second "single pane of glass" across CPU run queues, memory paging/swapping, context switches, and I/O wait before diving into specialized profilers.
- **B. Command Identity:** `/usr/bin/vmstat` (`procps` / `procps-ng`).
- **C. Syntax Grammar:** `vmstat [options] [delay [count]]`
- **D. Token-by-Token Explanation:**
  ```bash
  vmstat -SM -t 1 5
  ```
  - `-SM`: Displays memory columns (`swpd`, `free`, `buff`, `cache`) in MiB (`1048576` bytes).
  - `-t`: Appends wall-clock timestamp to every row (vital for correlating with logs).
  - `1`: 1-second sampling interval.
  - `5`: 5 iterations.
- **E. Engineering Decision Analysis (`vmstat` vs. `iostat`):**
  - Start with `vmstat 1` to triage **CPU (`r`, `us`, `sy`, `wa`, `st`) vs. Memory (`si`, `so`)**. If `wa` is high, pivot to `iostat -xz 1`. If `us`/`sy` is high or `r > vCPUs`, pivot to `perf`.
- **F. Input/Output Semantics:** Reads `/proc/meminfo`, `/proc/stat`, `/proc/vmstat`. Like `iostat`, row 1 is since-boot average; rows $2+$ are live deltas.
- **G. Reproducible Execution & Observation:** `vmstat -w -t 1 3` (`-w` wide output prevents column misalignment on large-RAM hosts).
- **H. Variations & Counterexamples:** *Counterexample:* Treating low `free` memory in `vmstat` as a memory leak—Linux uses unused RAM for `cache` (page cache), which is immediately reclaimable. Watch `si`/`so` (swap in/out) and `free -m` (`available`), not `free`.
- **I. Verification & Troubleshooting:** `st` (steal time) $> 5\%$ indicates hypervisor CPU contention on a noisy-neighbor VM.
- **J. Discovery & Transfer:** `man vmstat`, `vmstat --help`.

---

### Quick Reference (13-Dimension Summaries)
- **`perf`:** `/usr/bin/perf` (`linux-perf`/`perf`); `perf <subcmd> [opts]`; `-F`, `-a`, `-g`, `-p`; reads `perf_event_open(2)`; writes `perf.data`; needs `root`/`CAP_PERFMON`; exit `0` ok; `man perf`, `perf list`.
- **`bpftrace`:** `/usr/bin/bpftrace`; `bpftrace -e '<probe> /<filter>/ { <act> }'`; `-l`, `-p`, `-f json`; reads eBPF maps; `stdout` histograms; needs `root`/`CAP_BPF`+`CAP_PERFMON` + BTF; `man bpftrace`.
- **`iostat`:** `/usr/bin/iostat` (`sysstat`); `iostat -xz 1 5`; reads `/proc/diskstats`; unprivileged; `sysstat` v12+ uses `aqu-sz` (removed `svctm`); `man iostat`.
- **`vmstat`:** `/usr/bin/vmstat` (`procps-ng`); `vmstat -SM -t 1 5`; reads `/proc/meminfo`,`/proc/stat`; unprivileged; `man vmstat`.

---

## 8. Configuration Language

### 8.1 `keepalived.conf` (Character-Level & Semantic Analysis)
- **Parser:** Custom C parser in `keepalived` (`/etc/keepalived/keepalived.conf`), read on startup and `SIGHUP`.
- **Character-Level Rules:**
  - **Blocks & Delimiters:** Nested C-style curly braces `{ ... }`. Opening brace `{` must be separated from the block keyword by whitespace (`vrrp_instance VI_1 {`). No trailing semicolons `;` are used.
  - **Comments:** Both `#` and `!` start single-line comments anywhere on a line.
  - **Quoting:** Strings with spaces (like script commands) are double-quoted: `script "/usr/bin/killall -0 haproxy"`.
  - **VRRPv2 Password Truncation:** In `auth_pass`, the VRRPv2 RFC/Keepalived implementation silently **truncates passwords to 8 characters** (`S3cr3tP4ss` becomes `S3cr3tP4`).
- **Semantic Rules (`vrrp_script`, `vrrp_instance`, `virtual_ipaddress`, `track_script`):**
  - `global_defs`: Sets `router_id` and `enable_script_security` (refuses to run `vrrp_script` as root if the script is writable by non-root users).
  - `vrrp_script`: Runs an external health check every `interval` seconds. After `fall` consecutive failures, it applies `weight` (e.g., `-20`) to the instance's `priority`. After `rise` consecutive successes, it restores the priority.
  - `vrrp_instance`: Binds a Virtual Router ID (`virtual_router_id 51`, `1–255`, must match across peers) to `interface`. Highest effective `priority` wins `MASTER`.
  - `virtual_ipaddress`: List of CIDR IPs (`10.0.1.100/24 dev eth0`) added via Netlink only when in `MASTER` state.
  - **Validation:** `keepalived -t -f /etc/keepalived/keepalived.conf`. **Fail-closed** on syntax error.

```text
! /etc/keepalived/keepalived.conf ('!' or '#' are comments)
global_defs {
    router_id LB_NODE_01          ! Unique identifier in VRRP logs/SMTP
    enable_script_security        ! Drops script privileges; blocks world-writable scripts
}

vrrp_script chk_haproxy {
    script "/usr/bin/killall -0 haproxy"
    interval 2                    ! Run check every 2 seconds
    weight -20                    ! Subtract 20 from priority on failure (110 -> 90 < 100)
    fall 2                        ! Require 2 consecutive failures before weight applies
    rise 2                        ! Require 2 consecutive successes to recover
}

vrrp_instance VI_1 {
    state MASTER                  ! Initial state; election still decided by priority
    interface eth0
    virtual_router_id 51          ! 1..255; must match peer exactly
    priority 110                  ! Node 2 uses 100; 110 - 20 = 90 triggers failover
    advert_int 1                  ! Heartbeat interval in seconds
    authentication {
        auth_type PASS
        auth_pass S3cr3tP4        ! Keep <= 8 chars (VRRPv2 truncates beyond 8)
    }
    virtual_ipaddress {
        10.0.1.100/24 dev eth0    ! VIP managed via Netlink + GARP
    }
    track_script {
        chk_haproxy               ! Links vrrp_script to this instance
    }
}
```

### 8.2 `bpftrace` Language Grammar
- **Structure:** `probe1, probe2 /filter_predicate/ { statements }`
- **Special probes:** `BEGIN` (runs at start), `END` (runs on exit), `interval:s:1` (periodic timer).
- **Built-ins:** `pid`, `tid`, `comm`, `kstack`, `ustack`, `nsecs`, `arg0..argN`, `retval`.
- **Maps:** Associative arrays `@name[key] = count();` or power-of-2 histograms `@lat = hist(nsecs - @start[tid]);`. Maps are automatically printed on `END`.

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
   - `vmstat -t 1` (`r` > vCPUs = CPU saturation; `si`/`so` > 0 = memory thrashing; `wa` = I/O wait)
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
   - **Part A (Performance):** Run `stress-ng --cpu 4 --timeout 20s` on `node1`. Simultaneously observe `vmstat -t 1` (`r` queue) and capture CPU profile with `perf record -F 99 -a -g -- sleep 10`.
   - **Part B (I/O):** Run `stress-ng --hdd 2 --timeout 20s` and observe `iostat -xz 1` (`aqu-sz`, `w_await`, `%util`) and `bpftrace` syscall counts.
   - **Part C (HA):** Configure `keepalived.conf` on `node1` (priority 110) and `node2` (priority 100) for VIP `10.0.1.100/24`.
8. **Expected Behavior:** `node1` holds `10.0.1.100/24`; stopping `keepalived` on `node1` moves the VIP to `node2` within ~3.6 seconds.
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
13. **Further Experiments:** Measure actual `write` latency distribution during `stress-ng --hdd 2` using `bpftrace -e 'tracepoint:syscalls:sys_enter_write { @s[tid]=nsecs; } tracepoint:syscalls:sys_exit_write /@s[tid]/ { @ns=hist(nsecs-@s[tid]); delete(@s[tid]); }'`.

---

## 15. Assessment

| Level | Focus | Assessment Prompt |
| :--- | :--- | :--- |
| **Level 1 (Recall)** | Methodologies | State what USE and RED stand for and give one concrete Linux metric for each letter. |
| **Level 2 (Comprehension)** | SRE & Queuing Math | A service has a 99.95% monthly (30-day) availability SLO. Calculate the exact monthly error budget in minutes. Using M/M/1 queuing, explain why latency triples when utilization rises from 50% to 83.3%. |
| **Level 3 (Application)** | CLI Profiling | Write a `bpftrace` one-liner that counts `execve` syscalls per process name (`comm`) and prints the map on exit. |
| **Level 4 (Analysis)** | Troubleshooting | `vmstat 1` shows `r=18`, `b=0`, `us=95`, `wa=0` on a 4-vCPU host, while `iostat -xz 1` shows `%util=1.0`. Identify the saturated subsystem and which tool you will run next to isolate the offending function. |
| **Level 5 (Synthesis)** | HA & DR Design | Design an active-passive multi-AZ PostgreSQL + HAProxy architecture with RTO < 60s and RPO < 5s, explaining how you prevent split-brain and how you validate DR quarterly via a Game Day. |

---

## 16. References

- **Brendan Gregg:** *Systems Performance: Enterprise and the Cloud* (2nd Ed., Addison-Wesley, 2020) — USE Method, Flame Graphs, eBPF/bpftrace.
- **Google SRE Book:** *Site Reliability Engineering: How Google Runs Production Systems* (Beyer, Jones, Petoff, Murphy; O'Reilly, 2016) — SLIs, SLOs, Error Budgets, Blameless Postmortems.
- **Little, J. D. C. (1961):** *A Proof for the Queuing Formula: $L = \lambda W$*. Operations Research, 9(3), 383–387.
- **RFC 5798:** *Virtual Router Redundancy Protocol (VRRP) Version 3 for IPv4 and IPv6* (IETF, March 2010).
- **Linux Kernel Documentation:** *eBPF & `perf_event_open`* (`Documentation/bpf/`, `man 2 perf_event_open`).
- **Linux Man-Pages:** `perf(1)`, `perf-record(1)`, `bpftrace(8)`, `iostat(1)`, `vmstat(8)`, `sar(1)`, `keepalived(8)`, `keepalived.conf(5)`.
