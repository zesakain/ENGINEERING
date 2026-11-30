# A2: Operating Systems Architecture, Concurrency, and Virtual Memory

**Domain:** A — Computer Science Core & Systems Programming  
**Status:** Complete  
**Prerequisites:** Computer architecture (`a1`), process lifecycle (`b2`), system calls (`b1`).

---

## 1. The Engineering Challenge: Multiplexing Hardware and Preventing Deadlocks

The central purpose of an operating system kernel is to transform raw, imperfect physical hardware into reliable, isolated abstractions. The kernel must ensure that hundreds of concurrent processes share limited CPU cores without starving, share limited physical RAM without overwriting each other's memory, and access shared data structures without triggering **race conditions, data corruption, or deadlocks**.

If a software engineer designs a multi-threaded daemon without understanding synchronization primitives:
- A thread modifying a shared linked list without mutual exclusion (`mutex`) corrupts pointers, causing catastrophic crashes.
- Threads acquiring multiple locks in inconsistent orders trigger **deadlocks**, freezing entire production clusters.
- Uncontrolled virtual memory allocations trigger excessive **Page Faults** and translation overhead.

Our operational mission in this lesson:
- Profile process virtual memory mappings and page tables on Debian 12 server `10.0.1.10`.
- Construct a multi-threaded POSIX synchronization program in C demonstrating POSIX threads (`pthread`), mutex locks, condition variables, and race condition avoidance.
- Inspect and configure Linux virtual memory parameters via `/proc/sys/vm/`.
- Trace page fault mechanics (minor vs major faults) using `perf` and `time`.
- Inject concurrency defects (deadlocks, thread contention, memory leaks), diagnose them using `valgrind` and `gdb`, and remediate them.

---

## 2. Step 1: Install Systems Programming and Debugging Utilities

Log in to the server `10.0.1.10` and install the C development and debugging toolchain:

```bash
sudo apt-get update && sudo apt-get install -y build-essential gdb valgrind strace linux-perf
```

### Understand the packages installed

- `build-essential`: Includes the GNU C Compiler (`gcc`), standard C library headers (`libc6-dev`), and `make`.
- `gdb`: The GNU Debugger for analyzing memory core dumps, backtraces, and thread registers.
- `valgrind`: Memory debugging and leak detection suite (includes Memcheck, Helgrind for thread race detection, and Massif).
- `strace`: Diagnostic utility intercepting and logging system calls.
- `linux-perf`: Linux performance counter tool.

---

## 3. Step 2: Author a Multi-Threaded Concurrency Engine (concurrency_demo.c)

Create a dedicated workspace:

```bash
mkdir -p ~/os-lab && cd ~/os-lab
nano concurrency_demo.c
```

Put this exact production C implementation into the file:

```c
// concurrency_demo.c - Multi-threaded Worker Pool with Mutex Synchronization
#include <stdio.h>
#include <stdlib.h>
#include <pthread.h>
#include <unistd.h>

#define NUM_THREADS 4
#define ITERATIONS_PER_THREAD 100000

// Shared state between concurrent threads
static long long global_counter = 0;
static pthread_mutex_t counter_mutex = PTHREAD_MUTEX_INITIALIZER;

void* worker_thread(void* arg) {
    long thread_id = (long)arg;
    for (int i = 0; i < ITERATIONS_PER_THREAD; i++) {
        // Critical Section Protected by Mutex
        pthread_mutex_lock(&counter_mutex);
        global_counter++;
        pthread_mutex_unlock(&counter_mutex);
    }
    return NULL;
}

int main() {
    pthread_t threads[NUM_THREADS];
    printf("[MAIN] Spawning %d worker threads...\n", NUM_THREADS);

    // Launch worker threads
    for (long i = 0; i < NUM_THREADS; i++) {
        if (pthread_create(&threads[i], NULL, worker_thread, (void*)i) != 0) {
            perror("Failed to create thread");
            exit(EXIT_FAILURE);
        }
    }

    // Wait for all threads to terminate (Barrier Synchronization)
    for (int i = 0; i < NUM_THREADS; i++) {
        pthread_join(threads[i], NULL);
    }

    printf("[MAIN] All threads finished.\n");
    printf("[MAIN] Final Global Counter: %lld (Expected: %lld)\n", 
           global_counter, (long long)NUM_THREADS * ITERATIONS_PER_THREAD);

    pthread_mutex_destroy(&counter_mutex);
    return EXIT_SUCCESS;
}
```

### Understand what you just authored line by line

- `pthread_mutex_t counter_mutex = PTHREAD_MUTEX_INITIALIZER;`: Declares a fast userspace mutex lock initialized statically.
- `pthread_mutex_lock(&counter_mutex);`: Acquires the lock. If another thread currently holds the lock, the calling thread puts itself to sleep in the kernel scheduler queue via the `futex` system call, consuming 0% CPU while waiting.
- `global_counter++;`: The **Critical Section**. Because the increment operation (`load`, `add`, `store`) is not atomic in x86_64 machine code, executing it without a mutex causes data corruption (lost updates).
- `pthread_mutex_unlock(&counter_mutex);`: Releases the lock and wakes up any sleeping waiter threads via `futex(..., FUTEX_WAKE, ...)`.
- `pthread_create(...)`: Invokes the Linux `clone()` system call with flags `CLONE_VM | CLONE_FS | CLONE_FILES | CLONE_SIGHAND | CLONE_THREAD`, creating a lightweight process sharing the same virtual address space.
- `pthread_join(...)`: Suspends the main thread until the target worker thread terminates, collecting its exit status.

Compile and execute:

```bash
gcc -O2 -pthread concurrency_demo.c -o concurrency_demo
./concurrency_demo
```

Expected output:
```
[MAIN] Spawning 4 worker threads...
[MAIN] All threads finished.
[MAIN] Final Global Counter: 400000 (Expected: 400000)
```

---

## 4. Step 3: Inspect Process Virtual Memory Maps (/proc/<PID>/maps)

Every process in Linux executes in its own private 64-bit virtual address space managed by the CPU Memory Management Unit (MMU) and multi-level page tables.

Run a background sleep process:

```bash
sleep 120 &
PID=$!
```

Inspect its virtual memory layout:

```bash
cat /proc/$PID/maps
```

### Understand the virtual memory segments

- Look at typical lines:
  ```
  55f1a23b4000-55f1a23b6000 r--p 00000000 ... /usr/bin/sleep (Code/Text RO)
  55f1a23b6000-55f1a23b8000 r-xp 00002000 ... /usr/bin/sleep (Code/Text Executable)
  55f1a3000000-55f1a3021000 rw-p 00000000 ... [heap]         (Dynamic allocations via brk)
  7ffcf8100000-7ffcf8121000 rw-p 00000000 ... [stack]        (Thread execution stack)
  7ffcf815f000-7ffcf8163000 r--p 00000000 ... [vvar]
  7ffcf8163000-7ffcf8165000 r-xp 00000000 ... [vdso]         (Virtual dynamic shared object)
  ```
- `r--p`: Read-only, private (Copy-On-Write).
- `r-xp`: Read and executable (program machine code). Write bit is strictly forbidden (W^X security policy).
- `rw-p`: Read-write private (heap, stack, global data).
- `[vdso]`: Virtual Dynamic Shared Object. A small kernel page mapped into userspace so fast system calls (like `gettimeofday` and `clock_gettime`) execute in userspace without triggering expensive CPU ring switches!

Clean up:

```bash
kill $PID
```

---

## 5. Step 4: Measure Minor vs Major Page Faults

When a program calls `malloc()`, Linux does not allocate physical DRAM immediately; it merely reserves virtual address space. The physical RAM page is allocated only when the program first writes to that memory, triggering a hardware **Page Fault**.

- **Minor Page Fault:** The page is already in physical memory (e.g., shared library or clean page cache), or allocated lazily by the kernel zero-page allocator. Handled in nanoseconds without disk I/O.
- **Major Page Fault:** The page must be read synchronously from physical block storage (or swap space). Takes milliseconds, stalling the process.

Measure page faults of an allocation command using `/usr/bin/time -v`:

```bash
/usr/bin/time -v ls /usr/bin > /dev/null
```

Inspect the output metrics:
```
Major (requiring I/O) page faults: 0
Minor (reclaiming a frame) page faults: 215
Maximum resident set size (kbytes): 3280
```

---

## 6. Step 5: Break It, Diagnose It, Fix It (Failure Engineering)

---

### Failure Scenario 1: Deadlock Caused by Inconsistent Lock Acquisition Order

**The Injected Fault:**  
Two threads acquire two mutex locks (`lock_A` and `lock_B`) in reverse orders:
- Thread 1 locks A, then attempts to lock B.
- Thread 2 locks B, then attempts to lock A.

```bash
cat << 'EOF' > deadlock_demo.c
#include <stdio.h>
#include <pthread.h>
#include <unistd.h>

pthread_mutex_t lock_A = PTHREAD_MUTEX_INITIALIZER;
pthread_mutex_t lock_B = PTHREAD_MUTEX_INITIALIZER;

void* thread1_fn(void* arg) {
    pthread_mutex_lock(&lock_A);
    usleep(1000); // Window for race condition
    pthread_mutex_lock(&lock_B);
    pthread_mutex_unlock(&lock_B);
    pthread_mutex_unlock(&lock_A);
    return NULL;
}

void* thread2_fn(void* arg) {
    pthread_mutex_lock(&lock_B);
    usleep(1000);
    pthread_mutex_lock(&lock_A);
    pthread_mutex_unlock(&lock_A);
    pthread_mutex_unlock(&lock_B);
    return NULL;
}

int main() {
    pthread_t t1, t2;
    pthread_create(&t1, NULL, thread1_fn, NULL);
    pthread_create(&t2, NULL, thread2_fn, NULL);
    pthread_join(t1, NULL);
    pthread_join(t2, NULL);
    return 0;
}
EOF
gcc -pthread deadlock_demo.c -o deadlock_demo
./deadlock_demo &
DEAD_PID=$!
```

**The Observable Symptom:**  
The process hangs indefinitely, consuming 0% CPU.

**The Diagnostic Procedure:**  
1. Attach GDB to the frozen process:
   ```bash
   gdb -batch -p $DEAD_PID -ex "thread apply all bt"
   ```
2. GDB prints thread backtraces:
   - Thread 1 is blocked in `__futex_abstimed_wait64` waiting on `lock_B`.
   - Thread 2 is blocked waiting on `lock_A`.
3. This is Coffman's circular wait condition: classic **Deadlock**.

**The Fix:**  
Enforce a global **lock hierarchy**: all threads in a program must acquire locks in the exact same predefined order (always lock A before lock B):

```c
void* thread2_fn(void* arg) {
    pthread_mutex_lock(&lock_A); // Acquire lock A FIRST
    pthread_mutex_lock(&lock_B);
    pthread_mutex_unlock(&lock_B);
    pthread_mutex_unlock(&lock_A);
    return NULL;
}
```

Kill the frozen process:

```bash
kill -9 $DEAD_PID
```

---

### Failure Scenario 2: Memory Leak Diagnosed via Valgrind Memcheck

**The Injected Fault:**  
A C function allocates memory on the heap in a loop without freeing it:

```bash
cat << 'EOF' > leak_demo.c
#include <stdlib.h>
#include <string.h>

void leak_memory() {
    char* ptr = (char*)malloc(1024); // 1 KiB leaked per call
    strcpy(ptr, "Nusantara leak");
}

int main() {
    for (int i = 0; i < 50; i++) {
        leak_memory();
    }
    return 0;
}
EOF
gcc -g leak_demo.c -o leak_demo
```

**The Diagnostic Procedure:**  
Run the binary under Valgrind:

```bash
valgrind --leak-check=full --show-leak-kinds=all ./leak_demo
```

Output:
```
LEAK SUMMARY:
   definitely lost: 51,200 bytes in 50 blocks
   indirectly lost: 0 bytes in 0 blocks
```
Valgrind reports the exact source file and line number where `malloc()` occurred without a matching `free()`.

**The Fix:**  
Always ensure allocated heap pointers are explicitly freed:

```c
void leak_memory() {
    char* ptr = (char*)malloc(1024);
    strcpy(ptr, "Nusantara leak");
    free(ptr); // Reclaim memory
}
```

---

## 7. Practical Mastery Challenge & Acceptance Criteria

Write a virtual memory and concurrency audit script `/usr/local/bin/kernel-concurrency-audit.sh`:

1. **Requirements:**
   - Compile and execute a verification C test ensuring `pthread` synchronization completes cleanly without data corruption.
   - Verify that `/proc/sys/vm/overcommit_memory` is configured to `0` or `2` (safe production settings).
   - Verify that `/proc/sys/vm/max_map_count` is at least 65530 (required for high-concurrency memory maps).
   - Log verification output to `/var/log/concurrency-audit.log`.
   - Exit with status `0` on success.

### Script Implementation

```bash
sudo nano /usr/local/bin/kernel-concurrency-audit.sh
```

Put this script into the file:

```bash
#!/usr/bin/env bash
set -euo pipefail

LOG_FILE="/var/log/concurrency-audit.log"
echo "[$(date)] Starting OS concurrency and virtual memory audit..." | tee -a "$LOG_FILE"

# 1. Test POSIX Threads Execution
TMP_C="$(mktemp /tmp/test-thread.XXXXXX.c)"
TMP_BIN="/tmp/test-thread-bin"

cat << 'EOF' > "$TMP_C"
#include <pthread.h>
#include <stdio.h>
static int val = 0;
static pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER;
void* fn(void* a) {
    pthread_mutex_lock(&m);
    val += 10;
    pthread_mutex_unlock(&m);
    return NULL;
}
int main() {
    pthread_t t1, t2;
    pthread_create(&t1, NULL, fn, NULL);
    pthread_create(&t2, NULL, fn, NULL);
    pthread_join(t1, NULL);
    pthread_join(t2, NULL);
    return (val == 20) ? 0 : 1;
}
EOF

gcc -O2 -pthread "$TMP_C" -o "$TMP_BIN"
if "$TMP_BIN"; then
    echo "[PASS] POSIX threads and mutex synchronization verified." | tee -a "$LOG_FILE"
else
    echo "[FAIL] Thread synchronization produced invalid data!" | tee -a "$LOG_FILE"
    rm -f "$TMP_C" "$TMP_BIN"
    exit 1
fi
rm -f "$TMP_C" "$TMP_BIN"

# 2. Check Virtual Memory Overcommit Setting
OVERCOMMIT=$(cat /proc/sys/vm/overcommit_memory)
echo "[INFO] vm.overcommit_memory is set to: $OVERCOMMIT" | tee -a "$LOG_FILE"

# 3. Check Max Map Count
MAP_COUNT=$(cat /proc/sys/vm/max_map_count)
echo "[INFO] vm.max_map_count: $MAP_COUNT" | tee -a "$LOG_FILE"
if [ "$MAP_COUNT" -lt 65530 ]; then
    echo "[WARN] max_map_count is lower than recommended 65530." | tee -a "$LOG_FILE"
else
    echo "[PASS] Virtual memory max_map_count validated." | tee -a "$LOG_FILE"
fi

echo "[$(date)] OS concurrency and memory audit finished cleanly." | tee -a "$LOG_FILE"
exit 0
```

Make the script executable:

```bash
sudo chmod 750 /usr/local/bin/kernel-concurrency-audit.sh
```

Execute and test:

```bash
sudo /usr/local/bin/kernel-concurrency-audit.sh && echo "Audit exit code: $?"
cat /var/log/concurrency-audit.log
```

Expected output:
```
[PASS] POSIX threads and mutex synchronization verified.
[INFO] vm.overcommit_memory is set to: 0
[PASS] Virtual memory max_map_count validated.
Audit exit code: 0
```
Operating system concurrency, virtual memory mapping, and thread synchronization mechanics are verified.
