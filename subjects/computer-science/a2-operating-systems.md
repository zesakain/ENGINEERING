# A2: Operating Systems, Kernel Internals, and Resource Management

**Metadata**:
- **Domain**: A — Computer Science and Computer Systems
- **Module**: A2
- **Status**: Complete
- **Prerequisites**: A1 (Computer Architecture, Hardware Systems, and Firmware)
- **Target Competency**: Levels 1–5 (Operator to Principal Systems Architect)

---

## 1. Introduction and Problem Definition

### The Anarchy of Bare Metal
Imagine sixty separate computer programs executing on bare hardware without an intermediary. A text editor writes a variable to physical RAM address `0x0010_0000`. A microsecond later, a database background worker writes a disk buffer directly to physical RAM address `0x0010_0000`. The text editor's state is instantly corrupted, and its calculations collapse. Meanwhile, a buggy third application enters an infinite loop: `while (1) {}`. Because no entity has the authority to revoke access to the CPU, that processor core freezes for every other program on the machine. To make matters worse, every software developer wishing to store a single byte on a hard drive must write their own low-level device driver for every proprietary NVMe controller, SATA host adapter, and flash chip in existence.

Bare-metal hardware is an anarchic battleground of physical registers, raw electrical buses, and unarbitrated controllers.

An **Operating System (OS)**—specifically its privileged core, the **kernel**—was born to establish order over this physical chaos. The kernel solves three fundamental engineering crises:
1. **Virtualization / Abstraction**: It illudes every running process into believing it possesses the entire CPU to itself and owns a private, contiguous, unbroken virtual memory space, while presenting clean, uniform file and socket abstractions (`open`, `read`, `write`).
2. **Multiplexing**: It arbitrates access to scarce physical hardware. It time-shares CPU cores across thousands of runnable threads and space-shares physical RAM and I/O channels according to strict mathematical fairness and scheduling policies.
3. **Isolation and Protection**: It enforces hardware-backed privilege boundaries so that an unprivileged user application cannot overwrite kernel memory, hijack device interrupts, bypass filesystem access controls, or monopolize physical resources.

### Architectural Approaches to Kernel Design
Computer scientists and systems engineers have explored three primary topologies for structuring this supervisor:
- **Monolithic Kernel** (Linux, FreeBSD): All foundational subsystems—the process scheduler, virtual memory manager, Virtual File System (`VFS`), networking stack, and hardware drivers—run within a single unified, highly privileged address space (`Ring 0`). Communication between subsystems occurs at the speed of direct CPU function calls, with runtime modularity achieved through Loadable Kernel Modules.
- **Microkernel** (seL4, QNX, Mach): Strips `Ring 0` down to the bare mathematical minimum: inter-process communication (IPC), thread scheduling, and low-level page-table management. Device drivers, network protocols, and filesystems run as isolated userspace processes (`Ring 3`). A crash in a filesystem driver does not take down the entire kernel, though message-passing IPC adds performance overhead.
- **Hybrid Kernel** (Windows NT, macOS XNU): Combines the conceptual modularity of a microkernel with the high-performance execution of a monolithic design, mapping performance-sensitive components (such as display drivers and filesystem caches) directly into kernel space.

---

## 2. History and Evolution

### From Batch Cards to Time-Sharing and Unix
In the earliest days of computing, machines processed jobs sequentially in batches: operators loaded punch cards, the processor ran a single program to completion, and idle time was rampant. By the 1960s, interactive time-sharing emerged. The ambitious **Multics** (Multiplexed Information and Computing Service, 1965) project attempted to create a continuous computing utility, introducing hierarchical file trees, dynamic linking, and virtual memory.

While Multics proved unwieldy, two Bell Labs engineers who worked on it—Ken Thompson and Dennis Ritchie—distilled its most powerful concepts into a lightweight, elegant operating system in 1969 on a discarded PDP-7: **Unix**. Unix introduced foundational concepts that define systems engineering to this day:
1. **"Everything is a stream of bytes / Everything is a file"**: Uniform interfaces where disks, terminals, hardware peripherals, and processes are accessed via file descriptors.
2. **Fork and Exec**: Decoupling the creation of an execution context (`fork()`) from the loading of a new executable image (`exec()`).
3. **Pipes and Composition**: Composing small, focused tools through text streams.

In 1991, Finnish university student Linus Torvalds sought a POSIX-compliant Unix-like operating system for his Intel 80386 PC. He developed Linux 0.01, adopting a monolithic architecture that could fully exploit the 386's 32-bit protected-mode paging and hardware rings. Over three decades, Linux scaled from a single-core PC hobby into the planetary backbone of supercomputers, cloud infrastructure, Android smartphones, and carrier-grade routers.

### The Mechanism of Kernel Order
Rather than memorizing isolated vocabulary, modern operating system mechanics become crystal clear when viewed as answers to specific physical problems:
- **Hardware Privilege Rings (`Ring 0` vs `Ring 3`)**: Modern x86 processors enforce privilege in silicon. The kernel runs in `Ring 0` (Supervisor Mode), where it has unrestricted access to CPU control registers and physical memory. User applications run in `Ring 3` (User Mode), where privileged instructions trigger a hardware fault if attempted.
- **Process Control Block (`struct task_struct`)**: The kernel must remember everything about every running task: its identifier (PID), execution state, CPU registers, virtual memory map, and open files. In Linux, this living ledger is `struct task_struct`.
- **Copy-on-Write (`fork()`)**: When a 16 GB database duplicates itself with `fork()`, copying all physical RAM immediately would halt the system. Instead, the kernel shares the physical pages as read-only. Only when parent or child writes to a page does the CPU raise a Page Fault, prompting the kernel to allocate and copy that single 4 KB page lazily.
- **Schedulers (`CFS` and `EEVDF`)**: To distribute CPU time without bias, Linux tracked virtual runtime (`vruntime`) in the Completely Fair Scheduler (`CFS`). Linux 6.6 advanced this to Earliest Eligible Virtual Deadline First (`EEVDF`), treating scheduling as a mathematical deadline problem that guarantees low latency to interactive tasks without complex heuristics.
- **Virtual File System (`VFS`)**: Applications do not speak ext4, XFS, or NFS directly; they speak to the `VFS`, an abstraction layer translating generic calls into filesystem-specific inode and dentry operations.
- **Kernel Synchronization (`futex`, `RCU`)**: On high-core servers, locks can paralyze the CPU. Linux uses Fast Userspace Mutexes (`futex`) to avoid entering the kernel when locks are uncontended, and Read-Copy-Update (`RCU`) to allow millions of readers to traverse kernel structures concurrently with zero lock overhead.
- **Memory Reclamation and Survival (`SLUB`, `OOM`)**: The kernel caches small data structures using the `SLUB` allocator. When physical RAM is completely exhausted and reclamation fails, the Out-of-Memory (`OOM`) killer executes a calculated intervention, terminating sacrificial processes to protect the operating system from catastrophic hardware lockup.

---

## 3. Fundamentals

### 3.1 Privilege Separation: Kernel Space vs. User Space
**Problem & Prerequisites**: If user code could write to `CR3` (the page table root from A1) or execute `HLT`, any process could read another process's secrets or halt the machine.

**Mechanism**: Modern CPUs enforce privilege rings in hardware:
- **x86_64**: Uses **Ring 0** (Kernel) and **Ring 3** (Userspace); Rings 1 and 2 are unused by Linux. Instructions like `HLT`, `LGDT`, `WRMSR`, and `MOV CR3` trigger a **General Protection Fault (`#GP`)** if executed in Ring 3.
- **ARM64 (AArch64)**: Uses **EL0** (Userspace), **EL1** (OS Kernel), **EL2** (Hypervisor), and **EL3** (Secure Monitor).

A userspace program transitions into Ring 0 only via controlled hardware gates:
1. **System Calls** (`SYSCALL` instruction on x86_64, `SVC` on ARM64): `SYSCALL` reads the kernel entry address from `IA32_LSTAR` MSR, saves `RIP` into `RCX` and `RFLAGS` into `R11`, switches privilege to Ring 0, and enters the kernel syscall dispatcher.
2. **Hardware Interrupts** (APIC timer, NVMe/NIC MSI-X): Asynchronous preemption of userspace via the Interrupt Descriptor Table (IDT).
3. **CPU Exceptions** (Page Fault `#PF`, Divide-by-Zero `#DE`): Synchronous hardware traps.

### 3.2 Processes, Threads, and Copy-on-Write
- **Process**: An isolated execution container owning a **virtual address space** (`mm_struct`), **file descriptor table** (`files_struct`), **signal handlers**, and **security credentials** (UID/GID/capabilities).
- **Thread**: A schedulable execution unit (program counter `RIP`, stack `RSP`, registers) within a process. Threads in the same process **share** the virtual address space, heap, and file descriptors, but each has its own **user stack** and **kernel stack**.
- **Linux Implementation (`clone()` unification)**: Linux does not distinguish processes and threads at the scheduler level—both are represented by `struct task_struct` and created via the `clone()` syscall:
  - `fork()` calls `clone()` with no sharing flags, creating a new `mm_struct` using **Copy-on-Write (CoW)**: instead of copying gigabytes of RAM, the kernel duplicates only the page tables and marks all writable PTEs **read-only** in both parent and child. When either writes to a shared page, the MMU raises `#PF`; the kernel allocates a new 4 KB frame, copies the page, and marks both PTEs writable.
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
A **deadlock** occurs when a set of threads are permanently blocked because each holds a resource and waits for another held by a thread in the same set. For example, if Thread 1 locks `Mutex A` then waits for `Mutex B`, while Thread 2 locks `Mutex B` then waits for `Mutex A`, both stall forever. All four **Coffman conditions** must hold simultaneously:
1. **Mutual Exclusion**: At least one resource cannot be shared concurrently.
2. **Hold and Wait**: A thread holds at least one resource while waiting to acquire another.
3. **No Preemption**: Resources cannot be forcibly revoked; they must be released voluntarily.
4. **Circular Wait**: A closed chain of threads $T_0 \to T_1 \to \dots \to T_n \to T_0$ exists where each waits for a resource held by the next.

**Remediation**: Break any single condition—most practically **Circular Wait** via **strict global lock ordering** (always acquire `Mutex A` before `Mutex B` across all code paths).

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

### 5.2 CPU Scheduling: CFS to EEVDF Math
**CFS (Completely Fair Scheduler)** assigned each runnable task a **virtual runtime (`vruntime`)** weighted by its `nice` value ($-20$ highest priority to $+19$ lowest; `nice=0` has weight $w_0 = 1024$, and each nice step scales weight by $\approx 1.25\times$):
$$\Delta v_i = \Delta t \times \frac{1024}{w_i}$$
A Red-Black tree ordered tasks by `vruntime`, always picking the leftmost (smallest `vruntime`) task. However, CFS struggled with latency-sensitive tasks, requiring ad-hoc `wakeup_granularity` heuristics.

**EEVDF (Earliest Eligible Virtual Deadline First, Linux 6.6+)** replaces heuristics with exact mathematical scheduling:
1. **Lag ($L_i$)**: Measures how much CPU time a task is owed relative to ideal processor sharing ($L_i = S_i - s_i$, ideal service minus actual service).
2. **Eligibility**: A task is **eligible** to run only if $L_i \ge 0$ (it has not exceeded its fair share).
3. **Virtual Deadline ($v_d$)**: Each task requests a time slice $q_i$ (default `sysctl_sched_base_slice` = 3 ms, or smaller for latency-sensitive tasks):
   $$v_d = v_e + \frac{q_i}{w_i}$$
   where $v_e$ is the task's eligible virtual time. Among all eligible tasks, EEVDF picks the one with the **earliest $v_d$** ($O(\log n)$ in an augmented Red-Black tree). A task requesting a 0.5 ms slice gets an earlier virtual deadline than a batch task requesting a 10 ms slice, guaranteeing low tail latency without sacrificing long-term fairness.

### 5.3 Synchronization Primitives
| Primitive | Behavior on Contention | Context Allowed | Typical Use Case |
| :--- | :--- | :--- | :--- |
| **Atomic (`LOCK CMPXCHG`)** | Hardware bus/cache-line lock (no sleep) | User & Kernel (incl. IRQ) | Reference counters, lock-free queues |
| **Spinlock** | Busy-waits in a tight loop burning CPU | Kernel (disables preemption/IRQs) | Very short critical sections (< context switch time) |
| **Mutex (`futex`)** | Fast-path atomic `cmpxchg` in Ring 3; sleeps via `futex(FUTEX_WAIT)` syscall only on contention | User & Kernel (sleepable context) | General-purpose mutual exclusion |
| **Semaphore** | Counting sleep lock (`wait`/`post`) | User & Kernel | Resource pools, producer-consumer signaling |
| **RCU** | Readers never lock (`rcu_read_lock()` = zero overhead); writers copy, swap pointer, and free after grace period (`synchronize_rcu()`) | Kernel (read-mostly) | Routing tables, VFS dentry cache, module lists |

### 5.4 Memory Management: Page Faults, Buddy Math, SLUB, and OOM
- **Demand Paging & Page Faults (`#PF`)**: `malloc()`/`mmap()` only reserve virtual address ranges (`vm_area_struct`). Physical frames are allocated lazily on first access when the MMU raises `#PF`:
  - **Minor Page Fault**: Page is already in RAM (e.g., in the **Page Cache** or shared zero page) or needs CoW duplication—no disk I/O required.
  - **Major Page Fault**: Page must be read from block storage (swap or file-backed `mmap`), stalling the thread for microseconds to milliseconds.
- **Buddy Allocator**: Manages physical page frames in power-of-2 orders ($2^k \times 4\text{ KB}$, for $k \in [0, 10]$, i.e., 4 KB up to 4 MB). When a block of order $k$ is freed, the kernel computes its buddy's Page Frame Number via bitwise XOR ($\text{buddy\_pfn} = \text{pfn} \oplus 2^k$) and coalesces them into order $k+1$ if the buddy is also free, combating external fragmentation.
- **SLUB Allocator**: Sits atop the Buddy allocator, carving 4 KB/larger slabs into fixed-size object caches (`task_struct`, `dentry`, `ext4_inode_cache`) with lock-free per-CPU partial lists, eliminating internal fragmentation.
- **Overcommit & OOM Killer**: With `vm.overcommit_memory = 2`, the kernel enforces a strict virtual commit ceiling:
  $$\text{CommitLimit} = \text{SwapTotal} + \left\lfloor \text{MemTotal} \times \frac{\text{vm.overcommit\_ratio}}{100} \right\rfloor$$
  Under memory exhaustion, `kswapd` evicts clean Page Cache pages first, then writes dirty pages (`dirty_background_ratio` async vs. `dirty_ratio` synchronous stall) or swaps anonymous pages. If reclamation fails, the **OOM Killer** scores processes (`oom_score` + `oom_score_adj` from `-1000` to `+1000`) and sends `SIGKILL` to the highest-scoring process.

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

### 13-Dimension Quick-Reference Summary Table

| Dimension | `ps` | `vmstat` | `slabtop` | `sysctl` |
| :--- | :--- | :--- | :--- | :--- |
| **1. Binary Identity** | `/usr/bin/ps` (`procps` / `procps-ng`) | `/usr/bin/vmstat` (`procps` / `procps-ng`) | `/usr/bin/slabtop` (`procps` / `procps-ng`) | `/usr/sbin/sysctl` (`procps` / `procps-ng`) |
| **2. Purpose** | Point-in-time process/thread snapshot | Real-time runqueue, VM, swap, I/O, CPU rates | Real-time kernel SLUB/SLAB cache usage | Reads/writes `/proc/sys/*` kernel tunables |
| **3. Syntax** | `ps [options]` | `vmstat [options] [delay [count]]` | `slabtop [options]` | `sysctl [options] [var[=val]] ...` |
| **4. Key Options** | `-ef`, `aux`, `-eLf`, `-eo ...`, `--forest` | `-S M`, `-s`, `-d`, `-t` | `-o`, `-s c\|o\|a\|n`, `-d <secs>` | `-a`, `-w`, `-p [file]`, `--system` |
| **5. Input** | `/proc/<pid>/{stat,status,cmdline}` | `/proc/{stat,meminfo,vmstat,diskstats}` | `/proc/slabinfo` / `/sys/kernel/slab/*` | CLI args, `/etc/sysctl.d/*.conf` |
| **6. Output** | Columnar text on `stdout`; errors `stderr` | Time-series table on `stdout` | Sorted slab table on `stdout` | `key = value` on `stdout`; errors `stderr` |
| **7. Side Effects** | Read-only | Read-only | Read-only | Mutates live kernel behavior (`/proc/sys/`) |
| **8. Permissions** | Unprivileged (unless `hidepid=2`) | Unprivileged | `root` (`/proc/slabinfo` is `0400`) | Read: unprivileged; Write: `root` |
| **9. Exit Codes** | `0` ok, `1` no match / syntax error | `0` ok, `1` invalid arg | `0` ok, `1` permission denied | `0` ok, non-zero on bad key/perm |
| **10. Verification** | `/proc/<pid>/status` | `/proc/vmstat` (`pswpin`/`pswpout`) | `SReclaimable+SUnreclaim` in `/proc/meminfo` | `cat /proc/sys/vm/swappiness` |
| **11. Error Diagnosis** | `STAT=Z` -> unreaped zombie; `STAT=D` -> check `wchan` | `r > CPUs` -> CPU sat; `si/so > 0` -> thrashing | `Permission denied` -> missing `sudo` | `No such file` -> kernel module not loaded |
| **12. Discovery** | `man 1 ps`, `ps L` | `man 8 vmstat`, `vmstat --help` | `man 1 slabtop`, `slabtop --help` | `man 8 sysctl`, `man 5 sysctl.d` |
| **13. Distro Notes** | `procps` (Deb) vs `procps-ng` (RHEL) | Identical across Debian & RHEL | Identical across Debian & RHEL | Drop-in `/etc/sysctl.d/*.conf` preferred |

---

### 7.1 `ps` — Deep Pedagogical Breakdown

- **A. Problem & Motivation**: When a service hangs or consumes excessive CPU/RAM, engineers need an exact, scriptable snapshot of process states (`R`, `S`, `D`, `Z`), parent-child hierarchies, and kernel wait channels (`wchan`) without the screen-clearing overhead of `top`.
- **B. Command Identity**: `/usr/bin/ps` (`procps` on Debian/Ubuntu, `procps-ng` on RHEL-family).
- **C. Syntax Grammar**: `ps [options]` — uniquely supports three option styles: UNIX (`-ef`, preceded by `-`), BSD (`aux`, no `-`), and GNU (`--forest`, `--sort`, preceded by `--`). Mixing styles carelessly (e.g., `ps -aux`) triggers a syntax warning.
- **D. Token-by-Token Explanation**:
  ```bash
  ps -eo pid,ppid,stat,wchan:32,comm --sort=-pid | head -n 15
  ```
  - `-e`: Selects **every** process on the system (equivalent to `-A`). Omitting `-e` shows only processes attached to your current terminal!
  - `-o pid,ppid,stat,wchan:32,comm`: Custom output format specifier. `wchan:32` widens the kernel wait-channel column to 32 characters (preventing truncation of long kernel function names like `nfs_wait_bit_killable`).
  - `--sort=-pid`: Sorts numerically descending (`-` prefix) by `pid`.
  - `| head -n 15`: Pipelines `stdout` to display the top 15 lines.
- **E. Engineering Decision Analysis**: Use `ps` for deterministic, parseable snapshots and `wchan`/`STAT` debugging. Use `top`/`htop` for interactive live monitoring, and `pidstat` (`sysstat`) for per-thread time-series CPU/I/O deltas.
- **F. Input & Output Semantics**: Reads `/proc/<pid>/{stat,status,cmdline}`. Outputs columnar text to `stdout`, syntax errors to `stderr`. Read-only; exits `0` on success, `1` on syntax error or no matching processes.
- **G. Execution & Observation**:
  - Command: `ps -eo pid,ppid,stat,wchan:24,comm | head -n 6`
  - Sample Output:
    ```text
        PID    PPID STAT WCHAN                    COMMAND
          1       0 Ss   ep_poll                  systemd
          2       0 S    kthreadd                 kthreadd
    ```
    Here `systemd` is in interruptible sleep (`S`), session leader (`s`), waiting in `ep_poll` (`epoll_wait`).
- **H. Variations & Counterexamples**:
  - `ps -eLf`: Adds `LWP` (thread ID) and `NLWP` (thread count) to inspect individual threads inside a multi-threaded process.
  - Counterexample: Running `ps aux | grep nginx` often matches the `grep nginx` process itself; use `ps -C nginx -o pid,stat,comm` or `pgrep -a nginx` to avoid false positives.
- **I. Verification & Troubleshooting**: If `ps` only shows your own processes, `/proc` is mounted with `hidepid=2`. Empty `wchan` (`-`) means the task is actively running (`R`).
- **J. Discovery & Transfer**: `man 1 ps`, `ps --help all`, `ps L` (prints every valid `-o` format keyword).

---

### 7.2 `vmstat` — Deep Pedagogical Breakdown

- **A. Problem & Motivation**: Instantaneous snapshots hide trends. To distinguish CPU saturation from disk I/O stalls or active swap thrashing, you need synchronized per-second deltas of runqueue depth, swap I/O, interrupts, context switches, and CPU time breakdown.
- **B. Command Identity**: `/usr/bin/vmstat` (`procps` / `procps-ng`).
- **C. Syntax Grammar**: `vmstat [options] [delay [count]]` — `delay` (seconds between samples) and `count` (number of samples) are optional positional integers. Without `delay`, `vmstat` prints one summary line since boot and exits.
- **D. Token-by-Token Explanation**:
  ```bash
  vmstat -SM -t 1 5
  ```
  - `-SM`: Displays memory columns (`swpd`, `free`, `buff`, `cache`) in **megabytes** ($1024^2$ bytes) instead of kilobytes, preventing column overflow on large-RAM servers.
  - `-t`: Appends a local wall-clock timestamp to each row (essential for correlating spikes with application logs).
  - `1`: Sampling interval in seconds.
  - `5`: Stop after 5 samples (omitting `5` runs indefinitely until `Ctrl+C`).
- **E. Engineering Decision Analysis**: `vmstat` is the fastest first-response triage tool for overall system saturation. For per-device block latency (`await`, `aqu-sz`), switch to `iostat -xz 1`; for historical data across days, use `sar`.
- **F. Input & Output Semantics**: Reads `/proc/stat`, `/proc/meminfo`, `/proc/vmstat`, `/proc/diskstats`. Writes tabular rows to `stdout`. Read-only; exits `0` on success, `1` on invalid arguments.
- **G. Execution & Observation**:
  - Command: `vmstat -SM -t 1 3`
  - Sample Output:
    ```text
    procs -----------memory---------- ---swap-- -----io---- -system-- ------cpu----- -----timestamp-----
     r  b   swpd   free   buff  cache   si   so    bi    bo   in   cs us sy id wa st                 UTC
     1  0      0   4210    180   3120    0    0     2    14  320  540  2  1 97  0  0 2026-11-29 09:00:01
     0  0      0   4210    180   3120    0    0     0     0  210  410  0  0 100 0 0 2026-11-29 09:00:02
    ```
    **Critical rule**: Line 1 is **always the average since boot**; only lines 2+ reflect the 1-second interval!
- **H. Variations & Counterexamples**:
  - `vmstat -s`: Prints cumulative event counters (total minor/major page faults, context switches, boot time).
  - Counterexample: Treating line 1 of `vmstat 1` as current load causes false alarms if a spike occurred hours earlier after boot.
- **I. Verification & Troubleshooting**: `r > vCPU count` = CPU saturation; `b > 0` + high `wa` = storage/NFS stall; `si`/`so > 0` = active swap thrashing; `st > 0` = noisy-neighbor CPU steal on a VM hypervisor.
- **J. Discovery & Transfer**: `man 8 vmstat`, `vmstat --help`.

---

### 7.3 `slabtop` — Deep Pedagogical Breakdown

- **A. Problem & Motivation**: When `/proc/meminfo` shows `MemAvailable` dropping toward zero while userspace `ps` RSS totals remain small, memory is trapped inside the kernel's **SLUB** object allocator. `slabtop` identifies which exact kernel cache (`dentry`, `inode_cache`, `kmalloc-1k`) is consuming RAM.
- **B. Command Identity**: `/usr/bin/slabtop` (`procps` / `procps-ng`).
- **C. Syntax Grammar**: `slabtop [options]` — defaults to an interactive full-screen `ncurses` loop unless `-o` is passed.
- **D. Token-by-Token Explanation**:
  ```bash
  sudo slabtop -o -s c | head -n 12
  ```
  - `sudo`: Mandatory because `/proc/slabinfo` has `0400` root-only permissions (hiding kernel slab addresses/counts from unprivileged users to mitigate KASLR/heap side channels).
  - `-o` (`--once`): Prints one snapshot to `stdout` and exits immediately, making it safe to pipe into `head` or save in incident logs.
  - `-s c` (`--sort=c`): Sorts descending by **cache size** (`c`). Alternatives: `o` (object count), `a` (active objects), `n` (alphabetical name).
- **E. Engineering Decision Analysis**: Use `slabtop` when `Slab` (`SReclaimable + SUnreclaim`) in `/proc/meminfo` is abnormally large. For userspace heap leaks, use `pmap -x <pid>` or Valgrind/ASan instead.
- **F. Input & Output Semantics**: Reads `/proc/slabinfo` (or `/sys/kernel/slab/*`). Outputs formatted table to `stdout`, errors to `stderr`. Read-only; exits `0` on success, `1` on permission denied.
- **G. Execution & Observation**:
  - Command: `sudo slabtop -o -s c | head -n 10`
  - Sample Output:
    ```text
     Active / Total Objects (% used)    : 1420100 / 1510200 (94.0%)
     Active / Total Slabs (% used)      : 42100 / 42100 (100.0%)
     Active / Total Caches (% used)     : 112 / 145 (77.2%)
     Active / Total Size (% used)       : 384.20M / 412.50M (93.1%)

      OBJS ACTIVE  USE OBJ SIZE  SLABS OBJ/SLAB CACHE SIZE NAME
    512000 508120  99%    0.19K  24380       21     97520K dentry
    180400 179100  99%    0.59K  13876       13     111008K inode_cache
    ```
- **H. Variations & Counterexamples**:
  - Counterexample: Running `slabtop` inside a pipe without `-o` (e.g., `sudo slabtop | head`) hangs or garbles terminal escape sequences because it enters interactive `ncurses` mode.
- **I. Verification & Troubleshooting**: Huge `dentry`/`inode_cache` is reclaimable (`SReclaimable`, often caused by scanning millions of tiny files); huge `kmalloc-*` or `skbuff_head_cache` (`SUnreclaim`) points to a kernel driver leak or network buffer buildup.
- **J. Discovery & Transfer**: `man 1 slabtop`, `slabtop --help`.

---

### 7.4 `sysctl` — Deep Pedagogical Breakdown

- **A. Problem & Motivation**: Tuning kernel subsystems (virtual memory, TCP buffers, security restrictions) at runtime requires writing to hundreds of `/proc/sys/*` paths. `sysctl` provides a standardized dotted-key interface to query, validate, and atomically reload persistent `.conf` drop-ins.
- **B. Command Identity**: `/usr/sbin/sysctl` (`procps` / `procps-ng`).
- **C. Syntax Grammar**: `sysctl [options] [variable[=value]] ...` — dotted keys map directly to `/proc/sys/` paths (`vm.swappiness` $\leftrightarrow$ `/proc/sys/vm/swappiness`).
- **D. Token-by-Token Explanation**:
  ```bash
  sudo sysctl -w vm.swappiness=10
  ```
  - `sudo`: Required for writing any `/proc/sys/*` parameter.
  - `-w`: Explicitly marks a write operation (optional in modern `sysctl` when `=` is present, but good practice for clarity). Note: `-w` is **ephemeral**—it does not survive a reboot!
  - `vm.swappiness=10`: Sets `/proc/sys/vm/swappiness` to `10`. Do not put spaces around `=` on the CLI (unlike inside `.conf` files), or the shell will split them into separate tokens!
- **E. Engineering Decision Analysis**: Use `sysctl --system` to apply persistent configuration from `/etc/sysctl.d/*.conf` cleanly. Avoid `echo 10 > /proc/sys/vm/swappiness` in scripts when `sysctl -w` provides clearer error reporting and logging, and avoid editing `/etc/sysctl.conf` directly on systemd distros.
- **F. Input & Output Semantics**: Reads/writes `/proc/sys/*` and `.conf` files. Prints `key = value` to `stdout`, errors to `stderr`. **Side effects**: Mutates live kernel behavior immediately. Exit code `0` on success, non-zero on unknown key or permission failure.
- **G. Execution & Observation**:
  - Command: `sysctl vm.swappiness && sudo sysctl -w vm.swappiness=10`
  - Sample Output:
    ```text
    vm.swappiness = 60
    vm.swappiness = 10
    ```
- **H. Variations & Counterexamples**:
  - `sysctl --system`: Loads all `.conf` files across `/etc/sysctl.d/`, `/run/sysctl.d/`, `/usr/lib/sysctl.d/` in strict systemd precedence order.
  - Counterexample: Running `sudo sysctl -w vm.swappiness = 10` (with spaces around `=`) fails because the shell passes `vm.swappiness`, `=`, and `10` as three separate arguments.
- **I. Verification & Troubleshooting**: `sysctl: cannot stat /proc/sys/net/bridge/...: No such file or directory` means the kernel module (`br_netfilter`) is not loaded yet. Cross-check with `cat /proc/sys/vm/swappiness`.
- **J. Discovery & Transfer**: `man 8 sysctl`, `man 5 sysctl.conf`, `man 5 sysctl.d`.

---

## 8. Configuration Language (`sysctl.d(5)` and `/proc/*` Inspection)

### 8.1 `sysctl.d(5)` Formal Configuration Language
- **Parsers**: `systemd-sysctl` (at boot via `systemd-sysctl.service`) and `sysctl --system` (at runtime).
- **Character-Level Syntax**:
  - **Key-Value Pairs**: `key = value` (whitespace around `=` is allowed and stripped in `.conf` files).
  - **Path Separator Mapping**: Dots (`.`) and slashes (`/`) are interchangeable in keys (`net.ipv4.ip_forward` $\equiv$ `net/ipv4/ip_forward`). If a network interface name itself contains a dot (e.g., VLAN `eth0.100`), use `/` as the path separator and `.` inside the interface name: `net/ipv4/conf/eth0.100/rp_filter = 1` (or `net.ipv4.conf.eth0/100.rp_filter = 1`).
  - **Comments**: Lines whose first non-whitespace character is `#` or `;` are comments. Blank lines are ignored.
  - **Error-Suppression Prefix (`-`)**: Prefixing a key with `-` (e.g., `-net.ipv4.conf.all.rp_filter = 1`) instructs `systemd-sysctl` / `sysctl` to ignore errors if the key does not exist (e.g., module not loaded).
  - **Line Continuation**: Lines ending with `\` continue onto the next line.
- **Data Types**:
  - Scalar integers (`vm.swappiness = 10`), booleans (`0`/`1`), space-separated integer tuples (`kernel.printk = 3 4 1 3`), strings (`kernel.core_pattern = |/usr/lib/systemd/systemd-coredump ...`).
- **Scope & Precedence**:
  - Directories searched: `/etc/sysctl.d/*.conf`, `/run/sysctl.d/*.conf`, `/usr/local/lib/sysctl.d/*.conf`, `/usr/lib/sysctl.d/*.conf`.
  - **Override Rule 1 (Same Filename)**: `/etc/sysctl.d/50-default.conf` completely shadows `/usr/lib/sysctl.d/50-default.conf`.
  - **Override Rule 2 (Lexicographical Order)**: Files across all directories are sorted lexicographically by filename; later files (`99-custom.conf`) override earlier files (`10-defaults.conf`).
- **Validation & Reload**: Inspect effective merged configuration with `/usr/lib/systemd/systemd-sysctl --cat-config`; apply live without reboot via `sudo sysctl --system`.

### 8.2 Key Kernel Memory & Scheduler Tunables
| Parameter | Default (Typical) | Engineering Meaning |
| :--- | :--- | :--- |
| `vm.swappiness` | `60` | Tendency (`0–200`) to swap anonymous pages vs. reclaim Page Cache. `1–10` preferred for databases. |
| `vm.overcommit_memory` | `0` (heuristic) | `0`: heuristic check; `1`: always allow (Redis `BGSAVE`); `2`: strict commit limit (`Swap + RAM * overcommit_ratio`). |
| `vm.dirty_background_ratio` | `10` (%) | Dirty page cache % triggering asynchronous background writeback (`flusher` threads). |
| `vm.dirty_ratio` | `20` (%) | Dirty page cache % blocking writing processes synchronously until I/O drains. |
| `vm.panic_on_oom` | `0` | `0`: invoke OOM killer; `1`: kernel panic on OOM (used in HA clusters to trigger immediate failover). |

### 8.3 `/proc/*` Formal Inspection Interfaces
- `/proc/<pid>/status`: Human-readable `Key:\tValue` stanzas (`VmRSS`, `VmSwap`, `Threads`, `voluntary_ctxt_switches`).
- `/proc/<pid>/maps`: Space-separated virtual memory regions (`start-end perms offset dev inode pathname`).
- `/proc/pressure/{cpu,memory,io}`: PSI metrics formatted as `some avg10=0.00 avg60=0.00 avg300=0.00 total=0` and `full ...`.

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
# /etc/sysctl.d/99-systems-tuning.conf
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
| **Level 5** | **Architect** | Compare CFS vs. EEVDF and spinlocks vs. futexes vs. RCU for a 64-core packet-filtering/routing daemon. | EEVDF uses virtual deadlines ($v_d = v_e + \text{slice}/w_i$) and lag ($L_i \ge 0$) for better tail-latency fairness than CFS. Use RCU for read-mostly routing table lookups (zero reader lock overhead), spinlocks only for brief per-CPU IRQ-safe updates, and futexes for sleepable control-plane coordination. |

---

## 16. References

1. **Linux Kernel Documentation**, `Documentation/scheduler/sched-eevdf.rst`, `Documentation/admin-guide/mm/concepts.rst`, `Documentation/filesystems/vfs.rst`, `Documentation/admin-guide/cgroup-v2.rst`.
2. **Linux `man-pages`**, `clone(2)`, `fork(2)`, `execve(2)`, `futex(2)`, `mmap(2)`, `ps(1)`, `vmstat(8)`, `slabtop(1)`, `sysctl(8)`, `sysctl.d(5)`, `proc(5)`.
3. **Arpaci-Dusseau, R. H., & Arpaci-Dusseau, A. C.**, *Operating Systems: Three Easy Pieces (OSTEP)* (Virtualization, Concurrency, Persistence).
4. **Love, R.**, *Linux Kernel Development* (3rd ed., Addison-Wesley).
5. **Gregg, B.**, *Systems Performance: Enterprise and the Cloud* (2nd ed., Addison-Wesley).
