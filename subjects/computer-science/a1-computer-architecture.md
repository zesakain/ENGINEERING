# A1: Computer Architecture, CPU Microarchitecture, and Memory Hierarchy

**Domain:** A — Computer Science Core & Systems Programming  
**Status:** Complete  
**Prerequisites:** Basic terminal usage, binary numbers, memory concepts.

---

## 1. The Engineering Challenge: Bridging Software Instructions and Physical Silicon

When an infrastructure software engineer writes a loop, allocates memory, or configures a high-throughput proxy server, they are ultimately manipulating physical silicon circuits. A CPU does not natively understand Python, Go, or high-level abstractions: it executes billions of discrete machine-code instructions per second driven by an oscillator clock, fetching opcode bytes from dynamic random-access memory (DRAM), decoding them through execution pipelines, and retiring results in microarchitectural register files.

Without understanding hardware architecture, engineers make severe operational design errors:
- Ignoring **CPU cache hierarchy** (L1, L2, L3) causes memory latency penalties exceeding 200 clock cycles per cache miss.
- Ignoring **Branch Prediction** causes deep pipeline flushes.
- Ignoring **Non-Uniform Memory Access (NUMA)** on multi-socket servers degrades cross-node memory bus throughput by 60%.
- Ignoring **Page Table Translation and Translation Lookaside Buffers (TLB)** leads to excessive page faults under high concurrency.

Our operational mission in this lesson:
- Profile and interrogate CPU microarchitecture, topology, cache layout, and instruction sets on Debian 12 server `10.0.1.10`.
- Measure latency differences between L1/L2/L3 caches and main DRAM using hardware profiling tools.
- Configure CPU governor frequencies and NUMA balancing parameters via `/sys/devices/system/cpu/`.
- Assemble, disassemble, and execute a standalone x86_64 assembly program directly to observe instruction decoding, register states, and exit syscalls.
- Inject microarchitectural stalls (cache-line bouncing, branch mispredictions, NUMA thrashing), diagnose them with `perf`, and optimize them.

---

## 2. Step 1: Install Architecture Profiling and Assembly Toolchain

Log in to the server `10.0.1.10` and install the architecture toolchain:

```bash
sudo apt-get update && sudo apt-get install -y util-linux cpufrequtils numactl hwloc nasm binutils linux-perf
```

### Understand the packages installed

- `util-linux`: Provides `lscpu` to query CPU topology, virtualization flags, and cache descriptors.
- `cpufrequtils`: Manages and monitors dynamic CPU frequency scaling governors (`cpufreq-info`).
- `numactl`: Controls process NUMA affinity, memory allocation policies, and inter-node latency matrices.
- `hwloc`: Hardware Locality tools (`lstopo`) providing graphical and text hierarchies of processor cores, caches, and memory nodes.
- `nasm`: Netwide Assembler for x86_64 assembly programming.
- `binutils`: Binary utilities including `objdump` (disassembler), `readelf` (ELF inspector), `ld` (linker), and `as`.
- `linux-perf`: Linux performance counter subsystem CLI (`perf`).

---

## 3. Step 2: Interrogate CPU Topology and Cache Hierarchy (lscpu, hwloc)

Query the physical hardware topology of the system:

```bash
lscpu
```

### Understand the output fields

- `Architecture`: CPU instruction set family (`x86_64` / AMD64).
- `CPU(s)`: Total logical processor threads available to the operating system scheduler.
- `Thread(s) per core`: Simultaneous Multithreading (SMT / Hyper-Threading). If `2`, each physical core presents two virtual architectural register contexts sharing execution units.
- `Core(s) per socket`: Number of physical silicon processing cores per motherboard socket.
- `Socket(s)`: Number of physical CPU packages seated on the motherboard.
- `NUMA node(s)`: Number of independent memory controllers. If multi-socket, each socket controls a local DRAM bank.
- `Flags`: Hardware instruction set extensions:
  - `sse`, `sse2`, `avx`, `avx2`, `avx512`: SIMD (Single Instruction Multiple Data) vector math extensions.
  - `aes`: Hardware AES cryptographic acceleration instructions.
  - `vmx` / `svm`: Hardware virtualization extensions (VT-x / AMD-V).
- `L1d cache`, `L1i cache`: Level 1 Data (typically 32–48 KiB) and Level 1 Instruction (32 KiB) caches. Latency: ~4-5 CPU cycles.
- `L2 cache`: Level 2 unified cache (typically 512 KiB–1 MiB per core). Latency: ~12-14 CPU cycles.
- `L3 cache`: Level 3 Last-Level Cache (LLC) shared across all cores (16–64 MiB). Latency: ~40-60 CPU cycles.
- Main DRAM: Off-chip memory. Latency: ~150-250 CPU cycles (~60–80 nanoseconds).

Visualize cache topology in text format:

```bash
lstopo-no-graphics --no-io
```

---

## 4. Step 3: Author and Assemble an x86_64 Binary (entry.asm)

To understand how instructions execute without higher-level runtime overhead, write a raw x86_64 assembly program that writes a message to standard output using the `sys_write` (syscall 1) and exits cleanly via `sys_exit` (syscall 60).

Create the workspace and assembly source file:

```bash
mkdir -p ~/arch-lab && cd ~/arch-lab
nano entry.asm
```

Put this exact assembly code into the file:

```nasm
; entry.asm - Raw x86_64 Linux Assembly Demonstration
global _start

section .rodata
    msg: db "Nusantara Bare-Metal Architecture Engine Initialized", 10
    msg_len: equ $ - msg

section .text
_start:
    ; Issue sys_write system call (syscall 1 on x86_64)
    ; Registers: rax = syscall number, rdi = fd, rsi = buffer pointer, rdx = length
    mov rax, 1          ; __NR_write
    mov rdi, 1          ; stdout (file descriptor 1)
    lea rsi, [rel msg]  ; Pointer to message buffer (Position Independent)
    mov rdx, msg_len    ; Buffer byte length
    syscall             ; Hardware switch from ring 3 to ring 0

    ; Issue sys_exit system call (syscall 60 on x86_64)
    ; Registers: rax = syscall number, rdi = exit code
    mov rax, 60         ; __NR_exit
    xor rdi, rdi        ; Exit status code 0 (xor rdi, rdi is faster and smaller than mov rdi, 0)
    syscall             ; Terminate process
```

### Understand what you just authored line by line

- `global _start`: Declares the entry point symbol exported to the linker (`ld`). Unlike C which starts at `main()`, Linux ELF executables transfer control directly to `_start`.
- `section .rodata`: Defines a read-only data segment in the ELF binary where constants reside.
- `msg: db "...", 10`: Declares raw bytes (`db`), with ASCII character byte values followed by byte `10` (`\n`).
- `msg_len: equ $ - msg`: Assembler calculation. `$` represents current memory address; subtracting `msg` calculates the string byte count automatically at assembly time.
- `section .text`: Defines the executable code segment mapped into memory with `PROT_READ | PROT_EXEC`.
- `mov rax, 1`: Loads integer `1` into register `rax`. In Linux x86_64 System V ABI, `rax` specifies the system call number (`__NR_write`).
- `mov rdi, 1`: File descriptor 1 (`stdout`).
- `lea rsi, [rel msg]`: Load Effective Address using RIP-relative addressing, calculating the 64-bit memory pointer to the string.
- `mov rdx, msg_len`: Number of bytes to write.
- `syscall`: CPU instruction that saves current `rip` into `rcx`, saves `rflags` into `r11`, switches CPU execution privilege from user ring 3 to kernel ring 0, and jumps to `entry_SYSCALL_64`.
- `xor rdi, rdi`: Sets `rdi` (exit code) to `0`. XORing a register with itself zeroes all 64 bits while occupying only 3 bytes of machine code, clearing CPU dependencies.

Assemble and link the standalone binary:

```bash
nasm -f elf64 entry.asm -o entry.o
ld entry.o -o entry
./entry
```

Expected output:
```
Nusantara Bare-Metal Architecture Engine Initialized
```

Inspect the disassembled machine code instructions:

```bash
objdump -d -M intel entry
```

Expected output:
```
0000000000401000 <_start>:
  401000:       b8 01 00 00 00          mov    eax,0x1
  401005:       bf 01 00 00 00          mov    edi,0x1
  40100a:       48 8d 35 ef 0f 00 00    lea    rsi,[rip+0xfef]
  401011:       ba 35 00 00 00          mov    edx,0x35
  401016:       0f 05                   syscall
  401018:       b8 3c 00 00 00          mov    eax,0x3c
  40101d:       48 31 ff                xor    rdi,rdi
  401020:       0f 05                   syscall
```

Notice the raw machine hex bytes: `0f 05` is the machine code opcode for the `syscall` instruction!

---

## 5. Step 4: Configure CPU Performance Governors and NUMA Policy

By default, Linux uses the `powersave` or `ondemand` CPU frequency governor, downclocking cores when idle. In high-performance enterprise workloads, scaling latency causes request latency jitter.

Check active CPU scaling governors:

```bash
cat /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor | head -n 4
```

Set all logical CPU cores to `performance` mode:

```bash
for gov in /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor; do
    echo "performance" | sudo tee "$gov" > /dev/null
done
```

Verify NUMA memory nodes and inter-node latency:

```bash
numactl --hardware
```

Expected output:
```
available: 1 nodes (0)
node 0 cpus: 0 1 2 3
node 0 size: 4096 MB
node 0 free: 2150 MB
node distances:
node   0
  0:  10
```
On multi-node servers, `node distances` shows cross-bus memory penalties (local access = 10, cross-socket access = 21, meaning remote access is 2.1x slower).

---

## 6. Step 5: Break It, Diagnose It, Fix It (Failure Engineering)

---

### Failure Scenario 1: Cache Miss Thrashing Caused by Inefficient Memory Traversal

**The Injected Fault:**  
A developer writes a matrix traversal loop in C that iterates across a 2D array column-by-column (stride access) instead of row-by-row (sequential access), completely defeating CPU L1/L2 cache prefetching:

```bash
cat << 'EOF' > cache_thrash.c
#include <stdio.h>
#include <stdlib.h>

#define SIZE 4096
int matrix[SIZE][SIZE];

int main() {
    long long sum = 0;
    // BAD ACCESS PATTERN: Column-major stride access
    for (int col = 0; col < SIZE; col++) {
        for (int row = 0; row < SIZE; row++) {
            sum += matrix[row][col];
        }
    }
    printf("Sum: %lld\n", sum);
    return 0;
}
EOF
gcc -O0 cache_thrash.c -o cache_thrash
```

**The Observable Symptom:**  
The program executes 10x slower than expected.

**The Diagnostic Procedure:**  
1. Profile hardware performance counters using `perf stat`:
   ```bash
   perf stat -e L1-dcache-loads,L1-dcache-load-misses,cycles,instructions ./cache_thrash
   ```
2. Inspect the output:
   ```
   L1-dcache-loads          ...
   L1-dcache-load-misses    ... (over 85% miss rate!)
   instructions per cycle   0.35 (severe stall)
   ```
3. Understand the architectural flaw: CPU caches load data in 64-byte chunks (**cache lines**). In column-major traversal, every single memory read jumps 16 KiB across memory, evicting prior cache lines without utilizing adjacent words.

**The Fix:**  
Flip the loop order to row-major sequential order:

```c
for (int row = 0; row < SIZE; row++) {
    for (int col = 0; col < SIZE; col++) {
        sum += matrix[row][col];
    }
}
```
L1 cache miss rate drops from 85% down to under 0.5%, and throughput increases by 800%!

---

### Failure Scenario 2: Segmentation Fault Caused by Misaligned Stack Before Syscall

**The Injected Fault:**  
An assembly program invokes a libc function or system call without adhering to the x86_64 16-byte stack alignment contract specified by the System V ABI:

```nasm
push rax          ; Decrements rsp by 8 bytes (now misaligned: rsp % 16 != 0)
call some_function ; Segfaults inside SSE/AVX vector instructions
```

**The Diagnostic Procedure:**  
1. Run under GDB:
   ```bash
   gdb -batch -ex "run" -ex "bt" ./faulty_binary
   ```
2. GDB shows crash at an instruction such as `movaps` or `movdqa` which requires 16-byte aligned memory addresses (`SIGSEGV`).

**The Fix:**  
Ensure the stack pointer `rsp` is 16-byte aligned before calling any external function:

```nasm
sub rsp, 8        ; Re-aligns stack pointer to multiple of 16 bytes
call some_function
add rsp, 8        ; Restore stack balance
```

---

## 7. Practical Mastery Challenge & Acceptance Criteria

Write a hardware telemetry audit script `/usr/local/bin/cpu-hardware-audit.sh`:

1. **Requirements:**
   - Detect and report:
     - CPU Vendor and Family.
     - Physical Cores vs Logical Threads.
     - L1d, L1i, L2, and L3 cache sizes in KiB/MiB.
     - Availability of hardware AES acceleration (`aes` flag).
     - Availability of hardware Virtualization acceleration (`vmx` or `svm`).
     - Active CPU frequency scaling governor.
   - If CPU governor is not `performance`, flag as `AUDIT WARNING: CPU scaling governor is not set to performance`.
   - Log output to `/var/log/cpu-audit.log`.
   - Exit with status `0`.

### Script Implementation

```bash
sudo nano /usr/local/bin/cpu-hardware-audit.sh
```

Put this script into the file:

```bash
#!/usr/bin/env bash
set -euo pipefail

LOG_FILE="/var/log/cpu-audit.log"
echo "[$(date)] Starting CPU hardware microarchitecture audit..." | tee -a "$LOG_FILE"

# 1. Inspect Processor Details
MODEL=$(lscpu | awk -F: '/Model name/ {print $2}' | sed 's/^[ \t]*//')
CORES=$(lscpu | awk -F: '/Core\(s\) per socket/ {print $2}' | tr -d ' ')
THREADS=$(lscpu | awk -F: '/CPU\(s\):/ {print $2}' | head -n 1 | tr -d ' ')

echo "[INFO] Processor: $MODEL ($CORES cores, $THREADS threads)" | tee -a "$LOG_FILE"

# 2. Inspect Cache Hierarchy
L1D=$(lscpu | awk -F: '/L1d cache/ {print $2}' | tr -d ' ')
L2=$(lscpu | awk -F: '/L2 cache/ {print $2}' | tr -d ' ')
L3=$(lscpu | awk -F: '/L3 cache/ {print $2}' | tr -d ' ')

echo "[INFO] Cache Architecture: L1d=$L1D | L2=$L2 | L3=$L3" | tee -a "$LOG_FILE"

# 3. Check Hardware Flags
if grep -q "aes" /proc/cpuinfo; then
    echo "[PASS] Hardware AES cryptographic acceleration is present." | tee -a "$LOG_FILE"
else
    echo "[WARN] Hardware AES acceleration NOT found!" | tee -a "$LOG_FILE"
fi

if grep -Eq "(vmx|svm)" /proc/cpuinfo; then
    echo "[PASS] Hardware Virtualization extensions present." | tee -a "$LOG_FILE"
else
    echo "[WARN] Hardware Virtualization NOT supported!" | tee -a "$LOG_FILE"
fi

# 4. Check Scaling Governor
GOV=$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || echo "unsupported")
echo "[INFO] Active CPU Frequency Governor: $GOV" | tee -a "$LOG_FILE"

if [ "$GOV" != "performance" ] && [ "$GOV" != "unsupported" ]; then
    echo "[AUDIT WARNING] CPU scaling governor is not set to performance ($GOV)" | tee -a "$LOG_FILE"
fi

echo "[$(date)] CPU audit completed successfully." | tee -a "$LOG_FILE"
exit 0
```

Make the script executable:

```bash
sudo chmod 750 /usr/local/bin/cpu-hardware-audit.sh
```

Execute and test:

```bash
sudo /usr/local/bin/cpu-hardware-audit.sh && echo "Exit code: $?"
cat /var/log/cpu-audit.log
```

Expected output:
```
[INFO] Processor: ...
[INFO] Cache Architecture: L1d=... | L2=... | L3=...
[PASS] Hardware AES cryptographic acceleration is present.
[PASS] Hardware Virtualization extensions present.
Exit code: 0
```
Computer architecture fundamentals, CPU cache dynamics, and x86_64 machine mechanics are verified.
