# A2: Operating Systems, Kernel Internals, and Resource Management

**Metadata**:
- **Domain**: A — Computer Science and Computer Systems
- **Module**: A2
- **Status**: Complete
- **Prerequisites**: A1 (Computer Architecture, Hardware Systems, and Firmware)
- **Target Competency**: Levels 1–5 (Operator to Principal Systems Architect)

---

## 1. Introduction and Problem Definition

### What an Operating System Solves
Bare-metal hardware exposes raw physical registers, physical RAM addresses, unarbitrated PCIe/DMA controllers, and finite CPU cores. If multiple applications ran directly on hardware without an intermediary, any buggy pointer could overwrite another program's memory, any infinite loop could monopolize the CPU forever, and every application would need bespoke drivers for every NVMe, NIC, and filesystem variant.

An **Operating System (OS)**—specifically its **kernel**—solves three fundamental problems:
1. **Virtualization / Abstraction**: Presents each process with an isolated, contiguous virtual address space, virtualized CPUs (threads), and uniform file/socket abstractions (`open`, `read`, `write`).
2. **Multiplexing**: Time-shares CPU cores across thousands of runnable threads and space-shares physical RAM and I/O bandwidth fairly or according to policy.
3. **Isolation and Protection**: Enforces hardware privilege boundaries so unprivileged user programs cannot corrupt kernel memory, bypass permissions, or monopolize hardware.

### Alternatives and Kernel Architectures
- **Monolithic Kernel** (Linux, FreeBSD): All core subsystems—scheduler, virtual memory, VFS, network stack, device drivers—execute in a single privileged address space (Ring 0) for maximum performance via direct function calls, with runtime extensibility via **Loadable Kernel Modules (LKMs)**.
- **Microkernel** (seL4, QNX, Mach): Minimizes Ring 0 to IPC, basic scheduling, and address-space mapping; filesystems and drivers run as isolated userspace servers, trading IPC overhead for fault containment.
- **Hybrid Kernel** (Windows NT, macOS XNU): Combines microkernel modularity with performance-critical subsystems (graphics, VFS, networking) mapped into kernel space.

---

## 2. History and Terminology

### Evolution
- **1960s**: Batch systems gave way to interactive time-sharing (**Multics**, 1965), introducing hierarchical filesystems and virtual memory.
- **1969–1973**: Ken Thompson and Dennis Ritchie created **Unix** at Bell Labs, introducing the "everything is a file" philosophy, `fork()`/`exec()`, and pipes.
- **1991**: Linus Torvalds released Linux 0.01, adopting POSIX interfaces and evolving into an enterprise SMP, NUMA-aware monolithic kernel.
- **2007**: Linux 2.6.23 replaced the O(1) scheduler with the **Completely Fair Scheduler (CFS)**.
- **2023**: Linux 6.6 replaced CFS with **EEVDF** (Earliest Eligible Virtual Deadline First) to improve latency fairness without heuristic tuning.

### Canonical Vocabulary
| Term / Abbreviation | Expansion | Definition |
| :--- | :--- | :--- |
| **Ring 0 / Ring 3** | CPU Privilege Levels | x86 hardware privilege rings: Ring 0 (Supervisor/Kernel, full ISA access) vs. Ring 3 (User, restricted). |
| **PCB** | Process Control Block | Kernel data structure (`struct task_struct` in Linux) tracking a task's PID, state, registers, and memory map. |
| **CoW** | Copy-on-Write | Optimization sharing physical pages read-only after `fork()` until either process writes, triggering a copy. |
| **CFS / EEVDF** | Completely Fair Scheduler / Earliest Eligible Virtual Deadline First | Linux CPU schedulers tracking `vruntime` to approximate ideal processor sharing. |
| **Futex** | Fast Userspace Mutex | Linux primitive avoiding kernel syscalls in the uncontended lock path, sleeping in-kernel only on contention. |
| **RCU** | Read-Copy-Update | Lock-free synchronization for read-heavy kernel structures; readers proceed without locks while writers defer reclamation until a grace period ends. |
| **VFS** | Virtual File System | Kernel abstraction layer providing a unified `inode`/`dentry`/`file` interface across ext4, XFS, tmpfs, and procfs. |
| **Slab / SLUB** | Kernel Object Allocator | Memory allocator caching pre-initialized kernel objects (`task_struct`, `inode`) on top of the buddy page allocator. |
| **OOM** | Out-of-Memory | Kernel state when physical RAM + swap are exhausted, invoking the OOM killer to terminate high-scoring processes. |

---

## 3. Fundamentals

### 3.1 Privilege Separation: Kernel Space vs. User Space
Modern CPUs enforce privilege separation in hardware:
- **x86_64**: Uses **Ring 0** (Kernel) and **Ring 3** (Userspace); Rings 1 and 2 are unused by Linux. Instructions like `HLT`, `LGDT`, `WRMSR`, and `MOV CR3` trigger a **General Protection Fault (`#GP`)** if executed in Ring 3.
- **ARM64 (AArch64)**: Uses **EL0** (Userspace), **EL1** (OS Kernel), **EL2** (Hypervisor), and **EL3** (Secure Monitor).

A userspace program transitions into Ring 0 only via controlled gates:
1. **System Calls** (`SYSCALL` instruction on x86_64, `SVC` on ARM64): Synchronous request for kernel services (`read`, `write`, `mmap`).
2. **Hardware Interrupts** (APIC timer, NVMe/NIC MSI-X): Asynchronous preemption of userspace.
3. **CPU Exceptions** (Page Fault `#PF`, Divide-by-Zero `#DE`): Synchronous hardware traps.

### 3.2 Processes vs. Threads
- **Process**: An isolated execution container owning a **virtual address space** (`mm_struct`), **file descriptor table** (`files_struct`), **signal handlers**, and **security credentials** (UID/GID/capabilities).
- **Thread**: A schedulable execution unit (program counter `RIP`, stack `RSP`, registers) within a process. Threads in the same process **share** the virtual address space, heap, and file descriptors, but each has its own **user stack** and **kernel stack**.
- **Linux Implementation**: Linux does not distinguish processes and threads at the scheduler level—both are represented by `struct task_struct` and created via the `clone()` syscall:
  - `fork()` calls `clone()` with no sharing flags (creates a new `mm_struct` using **Copy-on-Write**).
  - `pthread_create()` calls `clone(CLONE_VM | CLONE_FS | CLONE_FILES | CLONE_SIGHAND | CLONE_THREAD ...)` so all threads share the same TGID (Thread Group ID = POSIX PID) while having distinct TIDs.

```text
Linux 64-bit Process Virtual Address Space (x86_64):
0xFFFF_FFFF_FFFF_FFFF +---------------------------+
                      |   Kernel Space (Ring 0)   |  (Mapped in all processes,
0xFFFF_8000_0000_0000 +---------------------------+   protected by U/S=0 PTE bit)
                      |   Non-Canonical Hole      |
0x0000_7FFF_FFFF_FFFF +---------------------------+
                      |   User Stack (grows down) |  <-- RSP
                      |             |             |
                      |             v             |
                      |   mmap() / Shared Libs    |  (libc.so, anonymous mmaps)
                      |             ^             |
                      |             |             |
                      |   Heap (grows up via brk) |  <-- malloc() small chunks
                      |   BSS (zero-init globals) |
                      |   Data (init globals)     |
                      |   Text (read-only code)   |  <-- RIP
0x0000_0000_0040_0000 +---------------------------+
```

### 3.3 Deadlocks and the Four Coffman Conditions
A **deadlock** occurs when a set of threads are permanently blocked because each holds a resource and waits for another held by a thread in the same set. All four **Coffman conditions** must hold simultaneously:
1. **Mutual Exclusion**: At least one resource cannot be shared concurrently.
2. **Hold and Wait**: A thread holds at least one resource while waiting to acquire another.
3. **No Preemption**: Resources cannot be forcibly revoked; they must be released voluntarily.
4. **Circular Wait**: A closed chain of threads $T_0 \to T_1 \to \dots \to T_n \to T_0$ exists where each waits for a resource held by the next.

**Remediation**: Break any single condition—most practically **Circular Wait** via **strict global lock ordering** (always acquire Mutex A before Mutex B).

---

## 4. Architecture

### 4.1 Kernel Subsystem Interaction & VFS Object Model

```mermaid
flowchart TB
    User["Userspace Process (Ring 3)<br/>glibc -> syscall (read/mmap/clone)"]
    SCI["System Call Interface (Ring 0 Entry)"]

    subgraph Kernel["Linux Kernel (Monolithic Ring 0)"]
        Sched["CPU Scheduler (EEVDF / CFS)<br/>task_struct runqueues"]
        MM["Memory Manager<br/>Page Tables, Page Cache, Buddy, SLUB, OOM"]
        VFS["Virtual File System (VFS)<br/>superblock -> inode -> dentry -> file"]
        FS["Filesystem Driver (ext4 / XFS / tmpfs)"]
        Block["Block Layer & I/O Scheduler<br/>bio -> blk-mq -> NVMe/AHCI"]
    end

    User -->|"SYSCALL / SYSRET"| SCI
    SCI --> Sched
    SCI --> MM
    SCI --> VFS
    VFS --> FS
    FS --> MM
    FS --> Block
```

### 4.2 Process Lifecycle States
A Linux `task_struct` transitions through well-defined states visible in `ps` (`STAT` column):
- `R` (**Running / Runnable**): Executing on a CPU or waiting in a runqueue.
- `S` (**Interruptible Sleep**): Waiting on I/O, timer, or futex; wakes on event or signal.
- `D` (**Uninterruptible Sleep**): Waiting directly on hardware/disk/NFS I/O; ignores signals (cannot be `kill -9`'d until I/O completes or times out).
- `T` (**Stopped**): Suspended by `SIGSTOP` or debugger (`ptrace`).
- `Z` (**Zombie**): Exited (`_exit()`), memory freed, but `task_struct` and exit code remain until parent calls `waitpid()`. If the parent dies first, PID 1 (`systemd`) adopts and reaps the orphan.

---

## 5. Internal Mechanisms

### 5.1 Context Switching
A **context switch** transfers CPU execution from Task A to Task B:
1. **Save State**: Hardware/kernel saves Task A's general-purpose registers, `RIP`, `RSP`, `RFLAGS`, and FPU/SIMD state (`XSAVE`) onto Task A's kernel stack.
2. **Address Space Switch**: If Task B belongs to a different process, the kernel loads Task B's `PGD` physical address into **`CR3`**. On modern CPUs with **PCID** (Process-Context Identifiers), the TLB retains tagged entries instead of flushing completely, though KPTI still adds overhead.
3. **Restore State**: Kernel loads Task B's saved registers and stack pointer, then returns to Ring 3 via `SYSRET` or `IRETQ`.
4. **Indirect Cost**: Beyond the ~1–3 $\mu$s direct switch cost, Task B suffers **cold L1/L2 caches** and TLB misses until its working set warms up.

### 5.2 CPU Scheduling: CFS to EEVDF
- **CFS** assigned each runnable task a **virtual runtime (`vruntime`)** weighted by its `nice` value ($-20$ highest priority to $+19$ lowest). A Red-Black tree ordered tasks by `vruntime`, always picking the leftmost (smallest `vruntime`) task.
- **EEVDF** (Linux 6.6+) refines this using **lag** (how much CPU time a task is owed relative to its fair share) and **virtual deadline** ($v_d = v_e + \frac{\text{slice}}{\text{weight}}$). A task is **eligible** only if its lag $\ge 0$, and among eligible tasks, EEVDF picks the one with the **earliest virtual deadline**, giving latency-sensitive tasks (small time slices) deterministic responsiveness without CFS's ad-hoc `wakeup_granularity` heuristics.

### 5.3 Synchronization Primitives
| Primitive | Behavior on Contention | Context Allowed | Typical Use Case |
| :--- | :--- | :--- | :--- |
| **Atomic (`LOCK CMPXCHG`)** | Hardware bus/cache-line lock (no sleep) | User & Kernel (incl. IRQ) | Reference counters, lock-free queues |
| **Spinlock** | Busy-waits in a tight loop burning CPU | Kernel (disables preemption/IRQs) | Very short critical sections (< context switch time) |
| **Mutex (`futex`)** | Sleeps in kernel waitqueue, yields CPU | User & Kernel (sleepable context) | General-purpose mutual exclusion |
| **Semaphore** | Counting sleep lock (`wait`/`post`) | User & Kernel | Resource pools, producer-consumer signaling |
| **RCU** | Readers never lock; writers copy, swap pointer, and free after grace period | Kernel (read-mostly) | Routing tables, VFS dentry cache, module lists |

### 5.4 Memory Management: Page Faults, Buddy, SLUB, and OOM
- **Demand Paging & Page Faults (`#PF`)**: `malloc()`/`mmap()` only reserve virtual address ranges (`vm_area_struct`). Physical frames are allocated lazily on first access when the MMU raises `#PF`:
  - **Minor Page Fault**: Page is already in RAM (e.g., in the **Page Cache** or shared zero page) or needs CoW duplication—no disk I/O required.
  - **Major Page Fault**: Page must be read from block storage (swap or file-backed `mmap`), stalling the thread for microseconds to milliseconds.
- **Buddy Allocator**: Manages physical page frames in power-of-2 orders ($2^0 = 4\text{ KB}$ up to $2^{10} = 4\text{ MB}$), coalescing adjacent free blocks to combat external fragmentation.
- **SLUB Allocator**: Sits atop the Buddy allocator, carving 4 KB/larger slabs into fixed-size object caches (`task_struct`, `dentry`, `ext4_inode_cache`) to eliminate internal fragmentation and constructor overhead.
- **Page Cache & Reclamation**: Unused RAM is used as **Page Cache** for disk files. Under memory pressure, `kswapd` evicts clean page cache pages first, then writes dirty pages (`pdflush`/writeback) or swaps anonymous pages. If reclamation fails, the **OOM Killer** scores processes (`oom_score` + `oom_score_adj` from `-1000` to `+1000`) and sends `SIGKILL` to the highest-scoring process.

---

## 6. Dependencies

OS inspection and tuning rely on:
- **Kernel Subsystems**: `procfs` (`/proc`), `sysfs` (`/sys`), `cgroups v2` (`/sys/fs/cgroup`), `debugfs`.
- **Packages**:
  - `procps` / `procps-ng` (`ps`, `vmstat`, `slabtop`, `sysctl`, `free`, `top`, `pmap`)
  - `util-linux` (`taskset`, `chrt`, `ionice`, `lsns`)
  - `sysstat` (`pidstat`, `iostat`, `sar`)
- **Permissions**: Viewing own processes and `/proc/meminfo` is unprivileged; viewing `slabtop`, `/proc/sched_debug`, `/proc/<other_pid>/maps`, and writing `/proc/sys/*` (`sysctl -w`) requires `root` (`CAP_SYS_ADMIN` / `CAP_DAC_READ_SEARCH`).

---

## 7. Command-Line Interface

### 7.1 `ps`
1. **Binary identity**: `/usr/bin/ps` (package: `procps` on Debian/Ubuntu, `procps-ng` on RHEL-family).
2. **Purpose & problem solved**: Captures a point-in-time snapshot of active processes and threads from `/proc`.
3. **Syntax grammar**: `ps [options]` (supports UNIX `-ef`, BSD `aux`, and GNU `--sort` styles).
4. **Options & modifiers**:
   - `-ef` / `aux`: Full process listing with UID, PID, PPID, CPU%, MEM%, VSZ, RSS, STAT, COMMAND.
   - `-eLf` / `axms`: Show individual kernel threads (LWP/TID).
   - `-eo pid,ppid,stat,wchan:32,comm`: Custom columns including kernel wait channel (`wchan`, critical for diagnosing `D`-state hangs).
   - `--forest` / `axjf`: ASCII process hierarchy tree.
5. **Input**: Reads `/proc/<pid>/stat`, `/proc/<pid>/status`, `/proc/<pid>/cmdline`.
6. **Output**: Columnar text on `stdout`; syntax errors on `stderr`.
7. **Side effects**: Read-only.
8. **Permissions**: Unprivileged (though `hidepid=2` mount option on `/proc` restricts visibility to own UID).
9. **Exit status**: `0` on success; `1` on no matching processes or syntax error.
10. **Verification**: Cross-check `PID` and `VmRSS` against `/proc/<pid>/status`.
11. **Error diagnosis**: Empty `wchan` (`-`) means the task is currently running (`R`); `Z` in `STAT` with `<defunct>` means an unreaped zombie whose parent (`PPID`) should be inspected.
12. **Discovery**: `man 1 ps`, `ps --help all`, `ps L` (lists all format specifiers).
13. **Distribution/version notes**: Package is named `procps` on Debian/Ubuntu and `procps-ng` on RHEL-family; flags are identical.

### 7.2 `vmstat`
1. **Binary identity**: `/usr/bin/vmstat` (package: `procps` / `procps-ng`).
2. **Purpose & problem solved**: Reports real-time virtual memory, process runqueue, swap I/O, block I/O, interrupt/context-switch rates, and CPU breakdown.
3. **Syntax grammar**: `vmstat [options] [delay [count]]`
4. **Options & modifiers**:
   - `-S M`: Display memory in megabytes.
   - `-s`: Cumulative event counters (total page faults, context switches).
   - `-d`: Disk I/O statistics.
   - `-t`: Append timestamps to each sample line.
5. **Input**: Reads `/proc/stat`, `/proc/meminfo`, `/proc/vmstat`, `/proc/diskstats`.
6. **Output**: Tabular time-series on `stdout`. Note: the **first line** is always the average since boot; subsequent lines (`vmstat 1`) show per-interval deltas.
7. **Side effects**: Read-only.
8. **Permissions**: Unprivileged.
9. **Exit status**: `0` on success; `1` on invalid arguments.
10. **Verification**: Cross-check `si`/`so` (swap in/out) against `/proc/vmstat` `pswpin`/`pswpout`.
11. **Error diagnosis**: High `r` (runnable > CPU count) = CPU saturation; high `b` (uninterruptible sleep) + high `wa` (iowait) = storage/NFS bottleneck; sustained `si`/`so > 0` = active memory thrashing.
12. **Discovery**: `man 8 vmstat`, `vmstat --help`.
13. **Distribution/version notes**: Consistent across Debian/Ubuntu and RHEL-family.

### 7.3 `slabtop`
1. **Binary identity**: `/usr/bin/slabtop` (package: `procps` / `procps-ng`).
2. **Purpose & problem solved**: Displays real-time kernel SLUB/SLAB cache usage, identifying kernel memory leaks (e.g., unbounded `dentry` or `kmalloc-*` growth).
3. **Syntax grammar**: `slabtop [options]`
4. **Options & modifiers**:
   - `-o`: Once mode (print once and exit, ideal for scripts/logs).
   - `-s <sort>`: Sort by `c` (cache size), `o` (number of objects), `a` (active objects), `n` (name).
   - `-d <secs>`: Refresh interval.
5. **Input**: Reads `/proc/slabinfo` (or `/sys/kernel/slab/*`).
6. **Output**: Sorted table of `OBJS`, `ACTIVE`, `USE%`, `OBJ SIZE`, `SLABS`, `OBJ/SLAB`, `CACHE SIZE`, `NAME`.
7. **Side effects**: Read-only.
8. **Permissions**: Requires `root` (`/proc/slabinfo` is `0400` root-only on modern kernels to prevent KASLR/heap side-channel leaks).
9. **Exit status**: `0` on success; `1` on permission denied.
10. **Verification**: Sum of `CACHE SIZE` approximates `SReclaimable + SUnreclaim` (`Slab`) in `/proc/meminfo`.
11. **Error diagnosis**: `fopen /proc/slabinfo: Permission denied` means missing `sudo`. Huge `dentry` or `inode_cache` is reclaimable (`SReclaimable`); huge `kmalloc-1k` or `skbuff_head_cache` (`SUnreclaim`) indicates a kernel/driver memory leak or socket buffer buildup.
12. **Discovery**: `man 1 slabtop`, `slabtop --help`.
13. **Distribution/version notes**: Identical on Debian/Ubuntu and RHEL-family.

### 7.4 `sysctl`
1. **Binary identity**: `/usr/sbin/sysctl` (package: `procps` / `procps-ng`).
2. **Purpose & problem solved**: Reads and modifies kernel runtime parameters exposed under `/proc/sys/`.
3. **Syntax grammar**: `sysctl [options] [variable[=value]] ...`
4. **Options & modifiers**:
   - `-a`: Dump all readable kernel parameters.
   - `-w key=value`: Write a runtime parameter immediately (non-persistent).
   - `-p [file]`: Load settings from `/etc/sysctl.conf` or a specified file.
   - `--system`: Load all `.conf` files from `/etc/sysctl.d/`, `/run/sysctl.d/`, `/usr/lib/sysctl.d/` in precedence order.
5. **Input**: CLI key-value pairs and `.conf` files.
6. **Output**: `key = value` on `stdout`; unknown key or permission errors on `stderr`.
7. **Side effects**: Mutates live kernel subsystem behavior immediately in `/proc/sys/`.
8. **Permissions**: Reading most keys is unprivileged; writing (`-w`, `-p`, `--system`) requires `root`.
9. **Exit status**: `0` on success; non-zero on invalid key, read-only key, or permission failure.
10. **Verification**: `cat /proc/sys/vm/swappiness` or `sysctl vm.swappiness`.
11. **Error diagnosis**: `sysctl: cannot stat /proc/sys/...: No such file or directory` indicates the relevant kernel module (e.g., `br_netfilter` or `nf_conntrack`) is not loaded.
12. **Discovery**: `man 8 sysctl`, `man 5 sysctl.conf`, `man 5 sysctl.d`.
13. **Distribution/version notes**: Modern Debian/Ubuntu and RHEL-family both deprecate monolithic `/etc/sysctl.conf` in favor of drop-in `/etc/sysctl.d/*.conf` applied by `systemd-sysctl.service`.

---

## 8. Configuration Language (`sysctl.d` and `/proc` Inspection)

### 8.1 `sysctl.d(5)` Configuration Language
- **Parser**: `systemd-sysctl` at boot and `sysctl --system` at runtime.
- **Syntax**: Line-oriented `key = value` pairs. Lines starting with `#` or `;` are comments. Blank lines are ignored.
- **Data Types**: Integers (`vm.swappiness = 10`), space-separated integer tuples (`kernel.printk = 3 4 1 3`), booleans (`0`/`1`), strings (`kernel.core_pattern`).
- **Scope & Precedence**: Files are read in lexicographical order across `/etc/sysctl.d/*.conf`, `/run/sysctl.d/*.conf`, `/usr/lib/sysctl.d/*.conf`. If two files exist with the **same filename**, `/etc/sysctl.d/` overrides `/usr/lib/sysctl.d/`. Later lexicographical files (`99-custom.conf`) override earlier ones (`10-defaults.conf`).
- **Error Behavior**: By default, `sysctl --system` logs invalid keys and continues; prefixing a line with `-` (e.g., `-net.ipv4.conf.all.rp_filter = 1`) suppresses errors if a key/module is absent.

### 8.2 Key Kernel Memory & Scheduler Tunables
| Parameter | Default (Typical) | Engineering Meaning |
| :--- | :--- | :--- |
| `vm.swappiness` | `60` | Tendency (`0–200`) to swap anonymous pages vs. reclaim Page Cache. `1–10` preferred for databases. |
| `vm.overcommit_memory` | `0` (heuristic) | `0`: heuristic check; `1`: always allow (Redis `BGSAVE`); `2`: strict commit limit (`Swap + RAM * overcommit_ratio`). |
| `vm.dirty_background_ratio` | `10` (%) | Dirty page cache % triggering asynchronous background writeback (`flusher` threads). |
| `vm.dirty_ratio` | `20` (%) | Dirty page cache % blocking writing processes synchronously until I/O drains. |
| `vm.panic_on_oom` | `0` | `0`: invoke OOM killer; `1`: kernel panic on OOM (used in HA clusters to trigger immediate failover). |

---

## 9. Installation and Implementation

### Manual Inspection & Cgroups v2 Resource Control
Install OS diagnostic tools:
- **Debian/Ubuntu**: `sudo apt-get install -y procps sysstat util-linux`
- **RHEL-family**: `sudo dnf install -y procps-ng sysstat util-linux`

Verify **cgroups v2** (unified hierarchy) is active:
```bash
stat -fc %T /sys/fs/cgroup/
# Expected output: cgroup2fs
```
Persist custom kernel tunables cleanly via `/etc/sysctl.d/99-systems-tuning.conf`:
```ini
vm.swappiness = 10
vm.dirty_background_ratio = 5
vm.dirty_ratio = 15
```
Apply without reboot: `sudo sysctl --system`.

---

## 10. Verification and Validation

1. **Scheduler & Runqueue Health**:
   `vmstat 1 5` -> Verify `r` < total vCPUs, `b` = `0`, `si`/`so` = `0`.
2. **Per-Process Memory Map**:
   `cat /proc/$$/status | grep -E "VmRSS|VmSwap|Threads|voluntary_ctxt_switches"` -> Confirms resident set size, swap usage, thread count, and context-switch rate.
3. **VFS & Page Cache Accounting**:
   `free -h` -> Compare `buff/cache` against `Cached + Buffers + SReclaimable` in `/proc/meminfo`.
4. **Kernel Slab Health**:
   `sudo slabtop -o -s c | head -n 15` -> Confirms no single slab cache is consuming an anomalous fraction of RAM.

---

## 11. Troubleshooting

### 10-Step Structured OS Diagnostic Method
1. **Identify the bottleneck class**: CPU, Memory, Disk I/O, or Lock/IPC contention.
2. **Run `vmstat 1 5`**: Check `r` (CPU queue), `b` (D-state I/O), `si/so` (swap thrashing), `cs` (context switches), `us/sy/wa/st` (CPU breakdown, including hypervisor steal time `st`).
3. **Inspect `D`-state or `Z`-state processes**: `ps -eo pid,ppid,stat,wchan:32,comm | grep -E "^ *[0-9]+ +[0-9]+ +[DZ]"`.
4. **Check kernel logs for OOM or hung tasks**: `dmesg -T | grep -iE "oom|killed process|blocked for more than"`.
5. **Inspect memory pressure**: Check `/proc/meminfo` (`MemAvailable`, `Dirty`, `Writeback`, `Slab`, `SUnreclaim`).
6. **Check PSI (Pressure Stall Information)**: `cat /proc/pressure/cpu /proc/pressure/memory /proc/pressure/io` (shows exact % of time tasks are stalled waiting on each resource).
7. **Inspect per-process maps and limits**: `cat /proc/<pid>/limits` and `pmap -x <pid>`.
8. **Check thread-level CPU & I/O**: `pidstat -t -p <pid> 1` and `pidstat -d 1`.
9. **Check cgroup throttling**: Inspect `/sys/fs/cgroup/<slice>/cpu.stat` (`nr_throttled`, `throttled_usec`).
10. **Verify sysctl/kernel state**: Confirm `sysctl -a` matches intended configuration.

### Common Failure Modes
- **Unreclaimable Slab Leak**: `SUnreclaim` grows continuously until OOM, yet `ps aux` RSS totals are small. Diagnose with `sudo slabtop -o -s c` to pinpoint the leaking kernel cache.
- **Uninterruptible Sleep (`D`-State) Storm**: Processes hang and ignore `kill -9` because they are blocked inside kernel `wchan` functions like `nfs_wait_bit_killable` or `blk_mq_get_tag` due to a dead NFS server or failing NVMe controller.
- **CFS/EEVDF Cgroup Throttling**: A container has low host CPU usage but high tail latency because it exhausts its `cpu.max` quota within the 100 ms period (`nr_throttled` climbs in `cpu.stat`).

---

## 12. Security

- **Privilege Escalation Surface**: Every syscall is a Ring 3 → Ring 0 boundary. Kernel hardening reduces attack surface via **KASLR** (Kernel Address Space Layout Randomization), **SMEP** (Supervisor Mode Execution Prevention—blocks Ring 0 from executing Ring 3 pages), **SMAP** (Supervisor Mode Access Prevention—blocks Ring 0 from reading/writing Ring 3 pages directly), and **seccomp-bpf** (restricting allowed syscalls per process).
- **`/proc` Hardening**: Mounting `/proc` with `hidepid=2` prevents unprivileged users from inspecting other users' command lines and environment variables.
- **Sysctl Hardening**:
  - `kernel.kptr_restrict = 2` (hides kernel symbol addresses in `/proc/kallsyms`).
  - `kernel.dmesg_restrict = 1` (restricts `dmesg` to `CAP_SYSLOG`).
  - `kernel.unprivileged_bpf_disabled = 1` (prevents unprivileged eBPF JIT exploits).
  - `fs.protected_symlinks = 1` and `fs.protected_hardlinks = 1` (prevents TOCTOU `/tmp` symlink attacks).

---

## 13. Advanced Engineering

- **Transparent Huge Pages (THP) Trade-offs**: THP automatically backs anonymous memory with 2 MB pages to reduce TLB misses, but synchronous **memory compaction** (`khugepaged` / direct reclaim) can cause multi-millisecond latency spikes in databases (Redis, PostgreSQL). Production databases often set `/sys/kernel/mm/transparent_hugepage/enabled` to `madvise` or `never` and use explicit `hugetlbfs`.
- **PSI (Pressure Stall Information)**: Replaces guesswork around `load average` (which conflates runnable CPU tasks with `D`-state I/O tasks) with exact kernel-measured stall percentages (`some` vs. `full`) in `/proc/pressure/{cpu,memory,io}`, enabling proactive autoscaling and `systemd-oomd` triggers before a hard OOM occurs.
- **Lockless Kernel Scaling (RCU & `blk-mq`)**: On 128+ core servers, global spinlocks destroy throughput. Modern Linux replaces global locks with per-CPU data structures, `blk-mq` per-core submission queues, and RCU for read-mostly paths.

---

## 14. Practical Laboratories

### Lab A2-1: Context Switches, Page Faults, and OOM/Cgroup Fault Injection

1. **Learning Objective**: Observe process vs. thread creation, minor vs. major page faults, cgroup v2 CPU/memory enforcement, and OOM killer behavior.
2. **Required Knowledge**: Sections 3–8 of this module.
3. **Required Environment**: Linux VM with cgroups v2 (`systemd`), `procps`, and `python3` or `stress-ng`.
4. **System Topology**:
   ```text
   [systemd-run --scope] -> [cgroup v2 slice: MemoryMax=64M, CPUQuota=25%] -> [Test Workload]
   ```
5. **Addressing & Naming Plan**: Transient cgroup scope `lab-a2-memtest.scope`.
6. **Initial Conditions**: Clean Linux environment with `stat -fc %T /sys/fs/cgroup/` returning `cgroup2fs`.
7. **Tasks**:
   - **Task 1**: Run `vmstat 1 5` during idle, then run a CPU-bound loop (`yes > /dev/null &`) and observe `r`, `us`, `sy`, and `cs` changes; kill the background job (`kill %1`).
   - **Task 2**: Measure minor vs. major page faults of a command using `/usr/bin/time -v ls /usr/bin` (look at `Minor (reclaiming a frame) page faults` vs. `Major (requiring I/O) page faults`).
   - **Task 3**: Launch a transient cgroup-constrained shell or Python process allocating memory under a strict 64 MB limit:
     `sudo systemd-run --scope -p MemoryMax=64M -p MemorySwapMax=0 python3 -c "a = bytearray(80*1024*1024)"`
8. **Expected Behavior**: Task 3 allocates pages lazily until hitting 64 MB, at which point the kernel cgroup OOM killer terminates `python3` with exit code `137` (`SIGKILL`).
9. **Verification Commands & Expected Outputs**:
   - `dmesg -T | tail -n 15` -> Shows `Memory cgroup out of memory: Killed process ... (python3)`.
10. **Failure Scenarios (Deliberate Fault Injection)**:
    - *Scenario A (CPU Throttling)*: Run `sudo systemd-run --scope -p CPUQuota=10% python3 -c "while True: pass"` and inspect `/sys/fs/cgroup/system.slice/run-*.scope/cpu.stat` to observe `nr_throttled` climbing rapidly while host CPU appears idle.
    - *Scenario B (Zombie Process)*: Spawn a child that exits immediately while parent sleeps without `wait()`:
      `python3 -c "import os, time; os.fork() == 0 and os._exit(0); time.sleep(15)" &`
      Observe `Z` state in `ps -eo pid,ppid,stat,comm`.
11. **Systematic Troubleshooting Guide**:
    - For OOM: Check `dmesg -T` -> check cgroup `memory.events` (`oom_kill`) vs. host `/proc/meminfo`.
    - For Zombie: Identify `PPID` via `ps`, inspect why parent isn't calling `waitpid()` (note: you cannot `kill -9` a `Z` process; you must fix or signal the parent).
12. **Cleanup and Recovery**: Terminate any background test jobs (`pkill -f "time.sleep(15)"`).
13. **Further Experiments**: Test `MemoryHigh=48M` alongside `MemoryMax=64M` to observe cgroup v2 throttling/reclaim before OOM.

---

## 15. Assessment

| Level | Competency | Question / Practical Prompt | Expected Answer / Verification |
| :--- | :--- | :--- | :--- |
| **Level 1** | **Operator** | What is the difference between `R`, `S`, `D`, and `Z` process states in `ps`? | `R`: runnable/running; `S`: interruptible sleep; `D`: uninterruptible sleep (usually I/O, ignores `SIGKILL`); `Z`: zombie (exited, waiting for parent `waitpid()`). |
| **Level 2** | **Administrator** | How do you make `vm.swappiness=10` active immediately and persistent across reboots? | Create `/etc/sysctl.d/99-swap.conf` with `vm.swappiness = 10` and run `sudo sysctl --system`. |
| **Level 3** | **Engineer** | Explain why `fork()` of a 16 GB process succeeds almost instantaneously without copying 16 GB of RAM. | `fork()` uses Copy-on-Write (CoW): it duplicates only the page tables and marks shared physical pages read-only; physical pages are copied lazily only when either process writes and triggers `#PF`. |
| **Level 4** | **Senior Engineer** | A server has 128 GB RAM, `ps` shows processes using only 20 GB RSS, yet `MemAvailable` is near 0 and OOM kills occur. Diagnose the cause and the exact command to isolate it. | Kernel memory leak or massive un-reclaimable kernel allocation (`SUnreclaim` in `/proc/meminfo`). Run `sudo slabtop -o -s c` to identify the specific leaking SLUB cache (e.g., `kmalloc-*` or `skbuff_*`). |
| **Level 5** | **Architect** | Compare CFS vs. EEVDF and spinlocks vs. futexes vs. RCU for a 64-core packet-filtering/routing daemon. | EEVDF uses virtual deadlines and lag for better tail-latency fairness than CFS. Use RCU for read-mostly routing table lookups (zero reader lock overhead), spinlocks only for brief per-CPU IRQ-safe updates, and futexes for sleepable control-plane coordination. |

---

## 16. References

1. **Linux Kernel Documentation**, `Documentation/scheduler/sched-eevdf.rst`, `Documentation/admin-guide/mm/concepts.rst`, `Documentation/filesystems/vfs.rst`, `Documentation/admin-guide/cgroup-v2.rst`.
2. **Linux `man-pages`**, `clone(2)`, `fork(2)`, `execve(2)`, `futex(2)`, `mmap(2)`, `ps(1)`, `vmstat(8)`, `slabtop(1)`, `sysctl(8)`, `sysctl.d(5)`, `proc(5)`.
3. **Arpaci-Dusseau, R. H., & Arpaci-Dusseau, A. C.**, *Operating Systems: Three Easy Pieces (OSTEP)* (Virtualization, Concurrency, Persistence).
4. **Love, R.**, *Linux Kernel Development* (3rd ed., Addison-Wesley).
5. **Gregg, B.**, *Systems Performance: Enterprise and the Cloud* (2nd ed., Addison-Wesley).
