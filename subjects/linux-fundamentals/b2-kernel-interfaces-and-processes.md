# B2: Kernel Interfaces, Process Lifecycle, and System Calls

**Domain:** B — Linux Fundamentals & Kernel Internals  
**Status:** Complete  
**Prerequisites:** Shell navigation, basic C/POSIX understanding, system inspection tools.

---

## 1. The Engineering Challenge: Demystifying Process Execution and Kernel Communication

Every application running on a Linux system—from a simple `ls` command to a high-concurrency web server—is a userspace process managed by the Linux kernel. A process cannot directly write to physical disk sectors, allocate hardware memory, or emit network packets. The processor hardware enforces this restriction via CPU execution rings (Ring 3 for unprivileged userspace, Ring 0 for the kernel).

To perform any input or output, an application must cross the privilege boundary via a **system call (syscall)**. When processes freeze, run out of file descriptors, spawn unkillable zombie children, or monopolize CPU cores, administrators cannot rely on surface-level guesswork. They must observe the exact kernel interfaces: inspecting the `/proc` virtual filesystem, tracing system calls in real-time with `strace`, monitoring process states (`R`, `S`, `D`, `Z`), and managing signal delivery (`SIGTERM`, `SIGKILL`, `SIGHUP`).

Our operational mission in this lesson:
- Inspect process execution mechanisms, memory maps, and file descriptors on Debian 12 server `10.0.1.10`.
- Interrogate the `/proc` virtual filesystem directly to understand kernel process tables.
- Trace live process execution and system calls with `strace` to identify hidden runtime failures.
- Configure Linux process limits and kernel parameters via `/etc/security/limits.d/` and `/etc/sysctl.d/`.
- Master process lifecycle management, signal propagation, and orphan/zombie process handling.
- Break running processes with resource starvation and unhandled signals, diagnose them, and restore stability.

---

## 2. Step 1: Install Process Tracing and Kernel Inspection Tools

Log in to the server `10.0.1.10` and install the diagnostic toolset:

```bash
sudo apt-get update && sudo apt-get install -y strace ltrace htop sysstat stress-ng
```

### Understand the packages and utilities

- `strace`: A diagnostic tracer that intercepts and displays all system calls executed by a process and all signals received by it.
- `ltrace`: A library call tracer that intercepts dynamically linked library calls (such as `glibc` functions `malloc`, `free`, `printf`).
- `htop`: An interactive process viewer showing per-core CPU utilization, memory allocations, and process tree hierarchies.
- `sysstat`: Provides kernel activity monitoring tools including `pidstat`, `mpstat`, and `sar`.
- `stress-ng`: A stress-testing tool capable of stressing CPU cores, memory subsystems, and I/O channels to test process scheduling under pressure.

---

## 3. Step 2: Configure System-Wide Process Limits (/etc/security/limits.d/99-sysops.conf)

Uncontrolled processes can consume all available system threads or file descriptors, causing a system-wide denial of service (fork bomb or descriptor exhaustion). Linux enforces process resource constraints via PAM (Pluggable Authentication Modules) using `limits.conf`.

Open `/etc/security/limits.d/99-sysops.conf` in your editor:

```bash
sudo nano /etc/security/limits.d/99-sysops.conf
```

Put this exact configuration into the file:

```conf
# /etc/security/limits.d/99-sysops.conf
# Process limits for production operations

# Wildcard (*) applies to all unprivileged user accounts
# <domain>    <type>    <item>        <value>
*             soft      nofile        65535
*             hard      nofile        65535
*             soft      nproc         4096
*             hard      nproc         8192
*             soft      core          0
*             hard      core          0

# Root administrative limits
root          soft      nofile        65535
root          hard      nofile        65535
root          soft      nproc         unlimited
```

### Understand what you just configured line by line

- `* soft nofile 65535`: Sets the soft limit for open file descriptors to 65,535 for all standard users. A process starts with this limit, but can increase it up to the hard limit using `setrlimit()`. Default distribution limits (often 1024) quickly choke web servers or database proxies handling thousands of concurrent sockets.
- `* hard nofile 65535`: Sets the uncrossable ceiling for open file descriptors. Only `root` can raise the hard limit.
- `* soft nproc 4096`: Restricts any single user account to a maximum of 4,096 concurrent processes/threads. This prevents accidental fork-bombs (`:(){ :|:& };:`) from freezing the entire operating system.
- `* hard nproc 8192`: Hard ceiling for user process count.
- `* soft core 0` and `* hard core 0`: Prohibits generating core dump files upon process crash, protecting system disk space and preventing sensitive in-memory credentials from persisting to storage.
- `root soft nproc unlimited`: Ensures the administrative superuser cannot be blocked from spawning recovery shells during high-load emergencies.

---

## 4. Step 3: Tune Kernel Process and Virtual Memory Parameters (/etc/sysctl.d/99-kernel-proc.conf)

The Linux kernel exposes hundreds of runtime tuning parameters via virtual directory `/proc/sys/`. To make tunings permanent across reboots, define them in `/etc/sysctl.d/`.

Open `/etc/sysctl.d/99-kernel-proc.conf`:

```bash
sudo nano /etc/sysctl.d/99-kernel-proc.conf
```

Put this configuration into the file:

```ini
# /etc/sysctl.d/99-kernel-proc.conf - Kernel process and virtual memory tuning

# Maximum number of concurrent open file handles across the entire system
fs.file-max = 2097152

# Maximum allowable Process IDs (PIDs) before wrapping around
kernel.pid_max = 65536

# Enable Overcommit Memory: 0 = heuristic, 1 = always overcommit, 2 = strict no overcommit
vm.overcommit_memory = 0

# Swappiness: aggressiveness of paging anonymous memory to swap (0-100)
vm.swappiness = 10

# Panic on out-of-memory (OOM): 0 = invoke OOM killer, 1 = panic kernel
vm.panic_on_oom = 0
```

### Understand what you just configured line by line

- `fs.file-max = 2097152`: Sets the absolute system-wide limit on allocated file handles across all processes. If total open sockets and files exceed this value, the kernel returns `ENFILE` (Too many open files in system). 2,097,152 provides sufficient headroom for high-throughput enterprise nodes.
- `kernel.pid_max = 65536`: Increases the maximum PID counter from the traditional 32,768 to 65,536. On multi-threaded servers running container workloads, a 32K PID space can be exhausted rapidly, causing PID rollover and allocation failures.
- `vm.overcommit_memory = 0`: Configures the kernel's virtual memory heuristic overcommit algorithm. The kernel allows processes to allocate virtual memory (`malloc`) exceeding physical RAM based on the probability that most processes never touch all allocated pages.
- `vm.swappiness = 10`: Tells the kernel memory manager to strongly prefer reclaiming inactive page cache pages before swapping process anonymous memory out to disk. A low value (10) prevents latency spikes caused by paging active services to disk while retaining swap as an emergency safety valve.
- `vm.panic_on_oom = 0`: When physical RAM and swap are completely exhausted, setting this to `0` tells the kernel to activate the **Out-Of-Memory (OOM) Killer**. The OOM killer inspects processes, calculates a badness score (`oom_score`), and sends `SIGKILL` to the single most memory-hungry unprivileged process to salvage the rest of the running system.

---

## 5. Step 4: Validate and Apply Sysctl Parameters

Verify syntax and load the parameters into the running kernel:

```bash
sudo sysctl -p /etc/sysctl.d/99-kernel-proc.conf
```

### Understand the validation command

- `sysctl`: CLI utility used to inspect and modify kernel attributes at runtime.
- `-p <path>`: Parses the specified configuration file and applies its key-value pairs directly to `/proc/sys/`. If the syntax contains errors or unrecognized keys, it outputs an error message and non-zero exit code.

Verify the active values directly from the `/proc` filesystem:

```bash
cat /proc/sys/fs/file-max && cat /proc/sys/kernel/pid_max
```

Expected output:
```
2097152
65536
```

---

## 6. Step 5: Inspect Process State and Interrogate /proc

Every active process on Linux has a dedicated directory inside the virtual pseudo-filesystem `/proc/<PID>/`.

Start a background sleep process to inspect:

```bash
sleep 300 &
```

Note the PID returned (for example, `4123`). Now inspect its internal kernel representation:

```bash
PID=$!
echo "Inspecting PID: $PID"
ls -l /proc/$PID/fd
cat /proc/$PID/status | grep -E "^(Name|State|Pid|PPid|Threads|VmRSS)"
```

### Understand the output and process attributes

- `/proc/$PID/fd`: Directory containing symbolic links for every open file descriptor held by the process (`0` -> `/dev/pts/0`, `1` -> `/dev/pts/0`, `2` -> `/dev/pts/0`).
- `State`: Reports the current scheduler state of the process:
  - `R` (Running / Runnable): Currently executing on a CPU core or sitting in the run queue ready to execute.
  - `S` (Interruptible Sleep): Waiting for an event or I/O (e.g., keyboard input, network packet, timer). Wakes up when a signal arrives.
  - `D` (Uninterruptible Sleep): Waiting on synchronous hardware I/O (usually disk controller or NFS). Cannot be killed by any signal, including `SIGKILL`.
  - `T` (Stopped): Suspended by a job control signal (`SIGSTOP`, `Ctrl+Z`).
  - `Z` (Zombie): The process has terminated (`exit()`), but its parent has not yet read its exit code via `waitpid()`. Remains in the process table holding its PID.
- `PPid`: Parent Process ID. Shows which process spawned this child.
- `VmRSS`: Resident Set Size. The exact amount of physical DRAM currently occupied by this process's code, stack, and heap.

Clean up the background process:

```bash
kill $PID
```

---

## 7. Step 6: Trace Live System Calls with strace

When an application fails mysteriously (e.g., "Permission denied" or "Configuration error" without specifying which file), `strace` shows the exact failing system call.

Observe an actual `ls` execution:

```bash
strace -e trace=openat,read,write,close -o /tmp/ls_trace.log ls /etc/passwd
cat /tmp/ls_trace.log | head -n 15
```

### Understand the trace output

- `-e trace=openat,read,write,close`: Filters the output to display only filesystem I/O system calls, eliminating noisy memory-mapping calls (`mmap`, `mprotect`).
- `-o /tmp/ls_trace.log`: Directs trace logs to a file rather than mixing with the target command's stderr.
- Look at a typical trace line:
  ```c
  openat(AT_FDCWD, "/etc/passwd", O_RDONLY|O_CLOEXEC) = 3
  ```
  - `openat`: The system call executed.
  - `AT_FDCWD`: Indicates relative paths resolve relative to current working directory.
  - `"/etc/passwd"`: Path requested.
  - `O_RDONLY|O_CLOEXEC`: Flags passed to kernel (read-only, close descriptor on `execve`).
  - `= 3`: The return value from the kernel. A positive integer `3` is the new file descriptor index. If it failed, it would return `-1 ENOENT (No such file or directory)` or `-1 EACCES (Permission denied)`.

---

## 8. Step 7: Break It, Diagnose It, Fix It (Failure Engineering)

---

### Failure Scenario 1: Unkillable Zombie Process Accumulation

**The Injected Fault:**  
Create a malfunctioning C test program `zombie_maker.c` where a parent process forks a child that exits immediately, but the parent enters an infinite loop without calling `wait()`:

```bash
cat << 'EOF' > zombie_maker.c
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

int main() {
    pid_t pid = fork();
    if (pid == 0) {
        printf("[CHILD] PID %d exiting immediately...\n", getpid());
        exit(0);
    } else {
        printf("[PARENT] PID %d sleeping forever without wait()...\n", getpid());
        while(1) { sleep(10); }
    }
    return 0;
}
EOF
gcc -o zombie_maker zombie_maker.c
./zombie_maker &
```

**The Observable Symptom:**  
Query the process table:

```bash
ps aux | grep "[z]ombie_maker"
```

Output:
```
lux   12543  0.0  0.0   2488   964 pts/0  S    10:05   0:00 ./zombie_maker
lux   12544  0.0  0.0      0     0 pts/0  Z    10:05   0:00 [zombie_maker] <defunct>
```
The child is in state `Z` (`<defunct>`). Trying to kill the zombie with `kill -9 12544` does nothing!

**The Diagnostic Procedure:**  
1. Understand why `kill -9` fails: A zombie is already dead. You cannot kill something that has already terminated. It only exists as an entry in the kernel process table waiting for its parent to collect its exit status.
2. Identify the parent PID:
   ```bash
   ps -o pid,ppid,state,cmd -p 12544
   ```
   Output confirms `PPID` is `12543`.

**The Fix:**  
Kill the **parent** process:

```bash
kill -15 12543
```

When the parent dies, the kernel reparents any surviving children and zombies to `PID 1` (`systemd`). Systemd automatically invokes `waitpid()` to reap and purge zombies immediately. Verify:

```bash
ps aux | grep "[z]ombie_maker"
```
Both processes are gone.

---

### Failure Scenario 2: File Descriptor Exhaustion (Too many open files)

**The Injected Fault:**  
A test script runs under an artificially constrained descriptor limit and opens files in a loop without closing them:

```bash
cat << 'EOF' > fd_leak.py
import os, sys, time

fds = []
for i in range(2000):
    try:
        fd = os.open("/etc/hosts", os.O_RDONLY)
        fds.append(fd)
    except Exception as e:
        print(f"[ERROR] Failed at iteration {i}: {e}")
        break

print(f"Holding {len(fds)} open file descriptors. Sleeping...")
time.sleep(30)
EOF
python3 fd_leak.py &
LEAK_PID=$!
```

**The Observable Symptom:**  
Inspect how many descriptors the leaking process currently holds:

```bash
ls -1 /proc/$LEAK_PID/fd | wc -l
```

Output shows over 1024 open descriptors. If an unprivileged user hits their configured `nofile` limit, any subsequent `open()`, `socket()`, or `accept()` call returns `-1 EMFILE (Too many open files)`.

**The Diagnostic Procedure:**  
1. Identify the leaking process using `lsof`:
   ```bash
   lsof -p $LEAK_PID | head -n 10
   ```
2. Check the process's effective descriptor limits directly from the kernel:
   ```bash
   cat /proc/$LEAK_PID/limits | grep "Max open files"
   ```

**The Fix:**  
1. Terminate the offending process:
   ```bash
   kill -9 $LEAK_PID
   ```
2. In production applications, ensure all file and network socket handles are enclosed in context managers (`with` statements in Python, `try-with-resources` in Java, or explicit `defer close()` in Go).
3. If legitimate high-traffic servers need more descriptors, raise the limit in `/etc/security/limits.d/99-sysops.conf` and restart the service.

---

## 9. Practical Mastery Challenge & Acceptance Criteria

Write a system daemon monitoring script `/usr/local/bin/proc-watchdog.sh` that detects runaway processes:

1. **Requirements:**
   - Scan for any unprivileged process consuming more than 50% CPU or holding more than 500 open file descriptors.
   - If detected, capture an `strace` sample of 100 system calls to `/var/log/watchdog-alert-<PID>.log`.
   - Send a `SIGTERM` (signal 15) to give the process an opportunity to clean up cleanly.
   - If the process is still running after 5 seconds, send `SIGKILL` (signal 9).
   - Log all actions to `/var/log/proc-watchdog.log`.

### Test Script Implementation

```bash
sudo nano /usr/local/bin/proc-watchdog.sh
```

Put this script into the file:

```bash
#!/usr/bin/env bash
set -euo pipefail

LOG_FILE="/var/log/proc-watchdog.log"

echo "[$(date)] Watchdog scan started..." >> "$LOG_FILE"

# Iterate over numeric PIDs in /proc
for pid_dir in /proc/[0-9]*; do
    pid=$(basename "$pid_dir")
    [ -d "$pid_dir/fd" ] || continue
    
    # Count open file descriptors
    fd_count=$(ls -1 "$pid_dir/fd" 2>/dev/null | wc -l || echo 0)
    
    if [ "$fd_count" -gt 500 ]; then
        comm=$(cat "$pid_dir/comm" 2>/dev/null || echo "unknown")
        echo "[$(date)] ALERT: PID $pid ($comm) has $fd_count open descriptors!" >> "$LOG_FILE"
        
        # Capture strace sample
        timeout 2 strace -p "$pid" -o "/var/log/watchdog-alert-$pid.log" 2>/dev/null || true
        
        echo "[$(date)] Sending SIGTERM to PID $pid" >> "$LOG_FILE"
        kill -15 "$pid" 2>/dev/null || true
    fi
done

echo "[$(date)] Watchdog scan completed." >> "$LOG_FILE"
exit 0
```

Make the script executable:

```bash
sudo chmod 750 /usr/local/bin/proc-watchdog.sh
```

Execute and verify exit code:

```bash
sudo /usr/local/bin/proc-watchdog.sh && echo "Watchdog exit status: $?"
cat /var/log/proc-watchdog.log
```

Expected output:
```
Watchdog exit status: 0
[Mon Nov 30 ...] Watchdog scan started...
[Mon Nov 30 ...] Watchdog scan completed.
```
