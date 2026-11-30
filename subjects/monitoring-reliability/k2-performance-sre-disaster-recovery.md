# K2: Site Reliability Engineering, Performance Analysis, and Disaster Recovery

**Domain:** K — Observability, Reliability Engineering & SRE  
**Status:** Complete  
**Prerequisites:** Observability (`k1`), storage management (`c2`), kernel tuning (`b2`).

---

## 1. The Engineering Challenge: System Bottleneck Analysis and High-Resilience Disaster Recovery

Building an enterprise infrastructure stack is only half the battle; ensuring that services survive extreme load spikes, storage degradation, and unforeseen regional disasters is the core charter of **Site Reliability Engineering (SRE)**. When a cluster suddenly grinds to a halt under 100,000 active connections, guessing the root cause by randomly tweaking kernel parameters or rebooting servers is unacceptable.

Engineers must methodically diagnose systems using established methodologies:
1. **The USE Method (Brendan Gregg):** For every resource (CPU, memory, disk I/O, network interfaces), inspect **Utilization** (% time busy), **Saturation** (queue backlog), and **Errors** (hardware/kernel error counters).
2. **The RED Method (Tom Wilkie):** For request-driven microservices, measure **Rate** (requests per second), **Errors** (failed requests), and **Duration** (latency distribution).
3. **Disaster Recovery (DR) & Business Continuity:** Establishing concrete **Recovery Time Objectives (RTO)** and **Recovery Point Objectives (RPO)** backed by automated, tested disaster recovery runbooks.

Our operational mission in this lesson:
- Establish a performance diagnostic suite on Debian 12 server `10.0.1.10`.
- Systematically analyze CPU, memory, block storage, and network saturation using `vmstat`, `mpstat`, `iostat`, `sar`, and `perf`.
- Configure automated kernel crash dump capture (`kdump` / `crash`) to diagnose kernel panics.
- Construct and validate an automated Disaster Recovery (DR) backup and restore pipeline.
- Inject performance anomalies (CPU lock contention, memory thrashing, high I/O await), diagnose them via the USE method, and remediate them.

---

## 2. Step 1: Install SRE Performance and Benchmarking Tools

Log in to the server `10.0.1.10` and install the performance engineering toolchain:

```bash
sudo apt-get update && sudo apt-get install -y sysstat linux-perf bpfcc-tools stress-ng kexec-tools
```

### Understand the packages installed

- `sysstat`: Provides `iostat` (I/O statistics), `mpstat` (multi-processor CPU utilization), `pidstat` (per-process resource metrics), and `sar` (System Activity Reporter).
- `linux-perf`: The Linux kernel performance counters subsystem tool (`perf`), enabling hardware performance monitoring, CPU on-CPU flame graphs, and kernel tracepoints.
- `bpfcc-tools`: Extended BPF (eBPF) diagnostic tools for inspecting I/O latency distributions (`biolatency`), execution tracing (`execsnoop`), and TCP connection latencies (`tcprtt`).
- `stress-ng`: Synthetic stress testing engine to simulate CPU, memory, filesystem, and context-switch bottlenecks.
- `kexec-tools`: Fast kernel rebooting and kdump mechanism for capturing physical memory snapshots during kernel panics.

Verify system activity data collection is active:

```bash
sudo systemctl enable --now sysstat
sudo systemctl is-active sysstat
```

---

## 3. Step 2: The USE Method in Action (CPU, Memory, Storage, Network)

Execute a structured USE method audit across the four primary hardware resources.

### 1. CPU Analysis: mpstat and pidstat

Inspect per-core CPU utilization across all logical cores:

```bash
mpstat -P ALL 1 3
```

### Understand the mpstat metrics

- `%usr`: Percentage of CPU executing user-level code without nice priority.
- `%sys`: Percentage of CPU executing kernel system calls. High `%sys` (> 20%) indicates excessive context switches, lock contention, or excessive I/O syscalls.
- `%iowait`: Percentage of time CPU cores were idle while waiting on unresolved disk I/O requests.
- `%idle`: Percentage of time the CPU had zero scheduled work.

Now identify which specific processes are driving CPU consumption:

```bash
pidstat 1 3
```

- Shows exact PID, `%usr`, `%system`, and binary command name.

---

### 2. Memory & Virtual Memory: vmstat

Inspect memory allocation, paging rates, and system thread states:

```bash
vmstat -w 1 5
```

### Understand the vmstat columns

- `procs`:
  - `r` (Run queue): Number of runnable threads waiting for CPU cores. If `r` consistently exceeds the number of physical CPU cores, the system is **saturated**.
  - `b` (Blocked): Number of threads placed in uninterruptible sleep (`D` state), typically waiting on block disk I/O.
- `memory`:
  - `swpd`: Amount of virtual memory swapped to disk.
  - `free`: Unallocated DRAM.
  - `buff` and `cache`: Memory used by the Linux kernel for VFS metadata and page cache.
- `swap`:
  - `si` (Swap-in) and `so` (Swap-out): **The most critical memory health metrics.** If `si` or `so` are greater than zero continuously, the machine is thrashing—swapping active process pages to disk, causing severe latency degradation!

---

### 3. Block Storage I/O: iostat

Inspect storage controller queue depth and service latency:

```bash
iostat -xz 1 3
```

### Understand the iostat metrics

- `r/s` and `w/s`: Read and write requests completed per second (IOPS).
- `r_await` and `w_await`: Average time (in milliseconds) for read/write requests to be served (including queue time and disk transfer time). Values above 15–20 ms indicate storage bottlenecks.
- `aqu-sz` (Average Queue Size): The average number of requests waiting in the device scheduler queue.
- `%util`: Percentage of elapsed time during which the device was busy servicing requests. Near 100% indicates the block device is saturated.

---

## 4. Step 4: Configure Kernel Crash Dumps (kdump / /etc/default/kdump-tools)

When a production kernel panics due to hardware corruption or a kernel driver bug, the system freezes instantly. Standard logging cannot write to disk because the filesystem layer is compromised. **Kdump** solves this by using `kexec` to boot a secondary, minimal "capture kernel" inside pre-reserved physical memory, dumping the panicked kernel's physical RAM to disk (`/var/crash/`) for post-mortem analysis.

Configure reserved memory in `/etc/default/grub.d/kdump.cfg`:

```bash
sudo mkdir -p /etc/default/grub.d
echo 'GRUB_CMDLINE_LINUX_DEFAULT="$GRUB_CMDLINE_LINUX_DEFAULT crashkernel=256M"' | sudo tee /etc/default/grub.d/kdump.cfg
sudo update-grub
```

Configure kdump tools in `/etc/default/kdump-tools`:

```bash
sudo tee /etc/default/kdump-tools << 'EOF' > /dev/null
USE_KDUMP=1
KDUMP_SYSCTL="kernel.panic_on_oops=1"
KDUMP_COREDIR="/var/crash"
EOF
```

### Understand what you just configured line by line

- `crashkernel=256M`: Instructs the primary Linux kernel at boot time to physically quarantine 256 MiB of DRAM, preventing the primary OS from touching it. This guaranteed clean memory is reserved exclusively for the capture kernel.
- `USE_KDUMP=1`: Enables the automated kdump systemd service.
- `kernel.panic_on_oops=1`: Forces the kernel to panic immediately upon encountering an unexpected kernel oops, triggering kdump rather than continuing in an unstable, corrupted state.
- `KDUMP_COREDIR="/var/crash"`: Directory where compressed crash dumps (`vmcore`) are saved.

Verify kdump status:

```bash
sudo kdump-config status
```

Expected output:
```
current state   : ready to kdump
kexec_crash loaded: yes
```

---

## 5. Step 5: Construct Automated Disaster Recovery (DR) Pipeline

An enterprise Disaster Recovery strategy requires automated, verifiable state backups satisfying:
- **RPO (Recovery Point Objective):** Maximum tolerable age of files to recover (e.g., 24 hours).
- **RTO (Recovery Time Objective):** Maximum tolerable duration to restore service availability (e.g., 30 minutes).

Create the production disaster recovery automation script `/usr/local/bin/sre-dr-backup.sh`:

```bash
sudo nano /usr/local/bin/sre-dr-backup.sh
```

Put this exact script into the file:

```bash
#!/usr/bin/env bash
# ==============================================================================
# /usr/local/bin/sre-dr-backup.sh - Enterprise Disaster Recovery Backup Engine
# ==============================================================================
set -euo pipefail

readonly BACKUP_DIR="/var/backups/disaster-recovery"
readonly TIMESTAMP="$(date +%Y%m%d_%H%M%S)"
readonly ARCHIVE_NAME="dr-manifest-${TIMESTAMP}.tar.gz"
readonly MANIFEST_FILE="${BACKUP_DIR}/manifest-${TIMESTAMP}.sha256"

mkdir -p "${BACKUP_DIR}"

echo "[$(date)] Starting automated Disaster Recovery snapshot..."

# 1. Capture Essential System Configuration and State
readonly TMP_DIR="$(mktemp -d /tmp/dr-backup.XXXXXX)"
cleanup() {
    rm -rf "${TMP_DIR}"
}
trap cleanup EXIT INT TERM

# Export network, partition, and package manifests
ip route show > "${TMP_DIR}/routes.txt"
ip addr show > "${TMP_DIR}/ip_addrs.txt"
lsblk -o NAME,UUID,FSTYPE,SIZE,MOUNTPOINT > "${TMP_DIR}/storage_layout.txt"
dpkg --get-selections > "${TMP_DIR}/dpkg_packages.txt"

# Export system configuration
cp -a /etc "${TMP_DIR}/etc_backup"

# 2. Build Compressed Archive
tar -czf "${BACKUP_DIR}/${ARCHIVE_NAME}" -C "${TMP_DIR}" .

# 3. Calculate Cryptographic Integrity Checksum
sha256sum "${BACKUP_DIR}/${ARCHIVE_NAME}" > "${MANIFEST_FILE}"

# 4. Enforce Retention Policy (Keep last 7 daily archives)
find "${BACKUP_DIR}" -type f -name "dr-manifest-*.tar.gz" -mtime +7 -delete
find "${BACKUP_DIR}" -type f -name "manifest-*.sha256" -mtime +7 -delete

echo "[$(date)] Disaster Recovery archive created: ${BACKUP_DIR}/${ARCHIVE_NAME}"
echo "[$(date)] Integrity checksum: $(cat "${MANIFEST_FILE}")"
exit 0
```

Make executable:

```bash
sudo chmod 750 /usr/local/bin/sre-dr-backup.sh
```

Execute a test disaster recovery run:

```bash
sudo /usr/local/bin/sre-dr-backup.sh
ls -lh /var/backups/disaster-recovery/
```

Verify archive integrity:

```bash
sha256sum -c /var/backups/disaster-recovery/manifest-*.sha256
```

Output: `dr-manifest-...: OK`.

---

## 6. Step 6: Break It, Diagnose It, Fix It (Failure Engineering)

---

### Failure Scenario 1: CPU Lock Contention Simulating Run Queue Saturation

**The Injected Fault:**  
An engineer runs a misconfigured multithreaded computation spawning 64 spinning workers on a 2-core system:

```bash
stress-ng --cpu 64 --cpu-method matrixprod --timeout 30s &
```

**The Observable Symptom:**  
System latency spikes instantly. SSH keystrokes lag noticeably.

**The Diagnostic Procedure:**  
1. Run `vmstat 1 3`:
   ```bash
   vmstat 1 3
   ```
   Notice column `r` (run queue) spikes to 64!
2. Understand the metric: Physical cores available is 2, but 64 threads are competing for scheduling. The CPU is severely **saturated**.
3. Run `mpstat -P ALL 1 2`:
   Notice `%usr` is 100% across all cores.

**The Fix:**  
1. Terminate or re-nice the offending workload:
   ```bash
   sudo pkill -9 stress-ng
   ```
2. In production architectures, isolate batch workloads using systemd CPU constraints (`CPUQuota=50%`) or container cgroups (`--cpus=1.0`).

---

### Failure Scenario 2: Memory Thrashing Caused by Unchecked Swap Paging

**The Injected Fault:**  
An unconstrained process allocates virtual memory exceeding physical RAM, triggering active swap thrashing:

```bash
stress-ng --vm 2 --vm-bytes 95% --timeout 30s &
```

**The Observable Symptom:**  
Disk I/O latency skyrockets. The system becomes completely unresponsive.

**The Diagnostic Procedure:**  
1. Observe `vmstat 1 5`:
   ```bash
   vmstat 1 5
   ```
   Look at columns `si` (swap-in) and `so` (swap-out):
   ```
   si   so
   1024 4096
   2048 8192
   ```
   Values in `si`/`so` are in thousands of kilobytes per second! The kernel memory subsystem is constantly paging anonymous memory to disk.

**The Fix:**  
1. Kill the memory-hogging process:
   ```bash
   sudo pkill -9 stress-ng
   ```
2. Verify `si` and `so` return to zero:
   ```bash
   vmstat 1 2
   ```
3. Set aggressive cgroups memory ceilings (`MemoryMax=`) to ensure runaway processes are terminated by the OOM killer before they degrade system-wide interactive performance.

---

## 7. Practical Mastery Challenge & Acceptance Criteria

Write an automated SRE performance triage script `/usr/local/bin/sre-triage.sh`:

1. **Requirements:**
   - Evaluates CPU run queue saturation (`vmstat` `r` > physical CPU core count).
   - Evaluates memory thrashing (`si` or `so` > 0).
   - Evaluates disk latency (`iostat` `await` > 20 ms).
   - If any resource breaches operational thresholds, output: `SRE WARNING: Resource <resource> saturated!`.
   - Record comprehensive performance snapshots to `/var/log/sre-triage.log`.
   - Exit with status `0` if healthy, or `1` if saturation detected.

### Script Implementation

```bash
sudo nano /usr/local/bin/sre-triage.sh
```

Put this script into the file:

```bash
#!/usr/bin/env bash
set -euo pipefail

LOG_FILE="/var/log/sre-triage.log"
CPU_CORES=$(nproc)
SATURATED=0

echo "[$(date)] Starting SRE USE method performance triage..." | tee -a "$LOG_FILE"

# 1. Check CPU Saturation
RUN_QUEUE=$(vmstat 1 2 | tail -n 1 | awk '{print $1}')
if [ "$RUN_QUEUE" -gt "$CPU_CORES" ]; then
    echo "[WARNING] CPU Saturation detected! Run queue: $RUN_QUEUE (Physical cores: $CPU_CORES)" | tee -a "$LOG_FILE"
    SATURATED=1
else
    echo "[OK] CPU run queue healthy: $RUN_QUEUE / $CPU_CORES cores." | tee -a "$LOG_FILE"
fi

# 2. Check Memory Thrashing
SWAP_ACTIVITY=$(vmstat 1 2 | tail -n 1 | awk '{print $7 + $8}')
if [ "$SWAP_ACTIVITY" -gt 0 ]; then
    echo "[WARNING] Memory Thrashing detected! Active swap paging (si+so): $SWAP_ACTIVITY KB/s" | tee -a "$LOG_FILE"
    SATURATED=1
else
    echo "[OK] Memory paging healthy. Swap activity: 0 KB/s." | tee -a "$LOG_FILE"
fi

# 3. Check Disk Latency
DISK_AWAIT=$(iostat -x 1 2 | awk '/^(sd|vd|nvme)/ {print $10}' | head -n 1 || echo "0")
DISK_AWAIT_INT=${DISK_AWAIT%.*}
if [ "${DISK_AWAIT_INT:-0}" -gt 20 ]; then
    echo "[WARNING] Disk I/O Saturation detected! Await latency: ${DISK_AWAIT}ms" | tee -a "$LOG_FILE"
    SATURATED=1
else
    echo "[OK] Disk latency healthy: ${DISK_AWAIT:-0}ms." | tee -a "$LOG_FILE"
fi

echo "[$(date)] SRE performance triage completed." | tee -a "$LOG_FILE"

if [ "$SATURATED" -gt 0 ]; then
    echo "Performance saturation detected." >&2
    exit 1
fi

echo "All system resources within operational SRE bounds."
exit 0
```

Make the script executable:

```bash
sudo chmod 750 /usr/local/bin/sre-triage.sh
```

Execute and test:

```bash
sudo /usr/local/bin/sre-triage.sh && echo "Triage exit code: $?"
cat /var/log/sre-triage.log
```

Expected output:
```
[OK] CPU run queue healthy: ... / ... cores.
[OK] Memory paging healthy. Swap activity: 0 KB/s.
[OK] Disk latency healthy: ...ms.
All system resources within operational SRE bounds.
Triage exit code: 0
```
SRE performance diagnostics, kernel crash dump instrumentation, and disaster recovery automation are fully operational.
