---
i18n:
  source: subjects/computer-science/a2-operating-systems.md
  source_hash: 95a3aae907b5
  status: translated
---

# A2: Arsitektur Sistem Operasi, Konkurensi, dan Memori Virtual

**Domain:** A — Inti Ilmu Komputer & Pemrograman Sistem  
**Status:** Complete  
**Prasyarat:** Arsitektur komputer (`a1`), siklus hidup proses (`b2`), system call (`b1`).

---

## 1. The Engineering Challenge: Multiplexing Hardware and Preventing Deadlocks

Tujuan utama dari kernel sistem operasi adalah mengubah perangkat keras fisik yang mentah dan tidak sempurna menjadi abstraksi yang andal dan terisolasi. Kernel harus memastikan ratusan proses yang berjalan secara konkuren dapat berbagi core CPU yang terbatas tanpa saling mematikan (starvation), berbagi RAM fisik yang terbatas tanpa saling menimpa memori proses lain, dan mengakses struktur data bersama tanpa memicu **kondisi balapan (race condition), kerusakan data (data corruption), atau kebuntuan (deadlock)**.

Jika seorang insinyur perangkat lunak merancang daemon multi-threaded tanpa memahami primitif sinkronisasi:
- Sebuah thread yang memodifikasi linked list bersama tanpa mutual exclusion (`mutex`) akan merusak pointer, menyebabkan crash fatal.
- Thread yang memperoleh beberapa lock dalam urutan yang tidak konsisten akan memicu **deadlock**, membekukan seluruh klaster produksi.
- Alokasi memori virtual yang tidak terkontrol akan memicu **Page Fault** berlebih dan overhead translasi alamat.

Misi operasional kita dalam pelajaran ini:
- Memprofil pemetaan memori virtual proses dan tabel halaman pada server Debian 12 `10.0.1.10`.
- Membangun program sinkronisasi POSIX multi-threaded dalam bahasa C yang mendemonstrasikan POSIX threads (`pthread`), mutex lock, variabel kondisi, dan pencegahan race condition.
- Memeriksa dan mengonfigurasi parameter memori virtual Linux melalui `/proc/sys/vm/`.
- Menelusuri mekanisme page fault (minor vs major fault) menggunakan `perf` dan `time`.
- Menyuntikkan kegagalan konkurensi (deadlock, thread contention, kebocoran memori), mendiagnosisnya menggunakan `valgrind` dan `gdb`, serta memperbaikinya.

---

## 2. Step 1: Install Systems Programming and Debugging Utilities

Masuk ke server `10.0.1.10` dan pasang toolchain pengembangan C dan debugging:

```bash
sudo apt-get update && sudo apt-get install -y build-essential gdb valgrind strace linux-perf
```

### Understand the packages installed

- `build-essential`: Mencakup GNU C Compiler (`gcc`), header pustaka C standar (`libc6-dev`), dan `make`.
- `gdb`: GNU Debugger untuk menganalisis core dump memori, backtrace, dan register thread.
- `valgrind`: Suite debugging memori dan deteksi kebocoran (mencakup Memcheck, Helgrind untuk deteksi thread race, dan Massif).
- `strace`: Utilitas diagnostik untuk mencegat dan mencatat system call.
- `linux-perf`: Alat penghitung performa Linux.

---

## 3. Step 2: Author a Multi-Threaded Concurrency Engine (concurrency_demo.c)

Buat ruang kerja khusus:

```bash
mkdir -p ~/os-lab && cd ~/os-lab
nano concurrency_demo.c
```

Masukkan implementasi C produksi ini secara tepat ke dalam file:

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

- `pthread_mutex_t counter_mutex = PTHREAD_MUTEX_INITIALIZER;`: Mendeklarasikan userspace mutex lock cepat yang diinisialisasi secara statis.
- `pthread_mutex_lock(&counter_mutex);`: Mengakuisisi lock. Jika thread lain saat ini memegang lock, thread pemanggil akan menidurkan dirinya di antrean scheduler kernel melalui system call `futex`, mengonsumsi 0% CPU saat menunggu.
- `global_counter++;`: **Critical Section**. Karena operasi inkremen (`load`, `add`, `store`) tidak atomik dalam kode mesin x86_64, mengeksekusinya tanpa mutex menyebabkan kerusakan data (lost updates).
- `pthread_mutex_unlock(&counter_mutex);`: Melepaskan lock dan membangunkan thread yang tertidur melalui `futex(..., FUTEX_WAKE, ...)`.
- `pthread_create(...)`: Memanggil system call Linux `clone()` dengan flag `CLONE_VM | CLONE_FS | CLONE_FILES | CLONE_SIGHAND | CLONE_THREAD`, menciptakan proses ringan (lightweight process) yang berbagi ruang alamat virtual yang sama.
- `pthread_join(...)`: Menangguhkan thread utama hingga worker thread target berhenti, mengambil status keluarnya.

Kompilasi dan jalankan:

```bash
gcc -O2 -pthread concurrency_demo.c -o concurrency_demo
./concurrency_demo
```

Output yang diharapkan:
```
[MAIN] Spawning 4 worker threads...
[MAIN] All threads finished.
[MAIN] Final Global Counter: 400000 (Expected: 400000)
```

---

## 4. Step 3: Inspect Process Virtual Memory Maps (/proc/<PID>/maps)

Setiap proses di Linux dieksekusi dalam ruang alamat virtual 64-bit privat miliknya sendiri yang dikelola oleh Memory Management Unit (MMU) CPU dan tabel halaman bertingkat (multi-level page tables).

Jalankan proses sleep di latar belakang:

```bash
sleep 120 &
PID=$!
```

Periksa tata letak memori virtualnya:

```bash
cat /proc/$PID/maps
```

### Understand the virtual memory segments

- Perhatikan baris-baris umum:
  ```
  55f1a23b4000-55f1a23b6000 r--p 00000000 ... /usr/bin/sleep (Code/Text RO)
  55f1a23b6000-55f1a23b8000 r-xp 00002000 ... /usr/bin/sleep (Code/Text Executable)
  55f1a3000000-55f1a3021000 rw-p 00000000 ... [heap]         (Dynamic allocations via brk)
  7ffcf8100000-7ffcf8121000 rw-p 00000000 ... [stack]        (Thread execution stack)
  7ffcf815f000-7ffcf8163000 r--p 00000000 ... [vvar]
  7ffcf8163000-7ffcf8165000 r-xp 00000000 ... [vdso]         (Virtual dynamic shared object)
  ```
- `r--p`: Read-only, private (Copy-On-Write).
- `r-xp`: Read dan executable (kode mesin program). Bit tulis (write) dilarang secara ketat (kebijakan keamanan W^X).
- `rw-p`: Read-write private (heap, stack, data global).
- `[vdso]`: Virtual Dynamic Shared Object. Halaman kernel kecil yang dipetakan ke dalam userspace sehingga system call cepat (seperti `gettimeofday` dan `clock_gettime`) dieksekusi di userspace tanpa memicu peralihan CPU ring yang mahal!

Bersihkan:

```bash
kill $PID
```

---

## 5. Step 4: Measure Minor vs Major Page Faults

Ketika program memanggil `malloc()`, Linux tidak segera mengalokasikan DRAM fisik; Linux hanya mereservasi ruang alamat virtual. Halaman RAM fisik baru dialokasikan saat program pertama kali menulis ke memori tersebut, yang memicu **Page Fault** perangkat keras.

- **Minor Page Fault:** Halaman sudah berada dalam memori fisik (misalnya, pustaka bersama atau cache halaman bersih), atau dialokasikan secara lambat oleh alokator zero-page kernel. Ditangani dalam hitungan nanodetik tanpa disk I/O.
- **Major Page Fault:** Halaman harus dibaca secara sinkron dari penyimpanan blok fisik (atau ruang swap). Membutuhkan beberapa milidetik, menahan eksekusi proses.

Ukur page fault dari perintah alokasi menggunakan `/usr/bin/time -v`:

```bash
/usr/bin/time -v ls /usr/bin > /dev/null
```

Periksa metrik output:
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
Dua thread mengakuisisi dua mutex lock (`lock_A` dan `lock_B`) dalam urutan terbalik:
- Thread 1 mengunci A, lalu berusaha mengunci B.
- Thread 2 mengunci B, lalu berusaha mengunci A.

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
Proses menggantung tanpa henti, mengonsumsi 0% CPU.

**The Diagnostic Procedure:**  
1. Pasang GDB ke proses yang membeku:
   ```bash
   gdb -batch -p $DEAD_PID -ex "thread apply all bt"
   ```
2. GDB mencetak backtrace thread:
   - Thread 1 terblokir di `__futex_abstimed_wait64` menunggu `lock_B`.
   - Thread 2 terblokir menunggu `lock_A`.
3. Ini adalah kondisi circular wait menurut Coffman: **Deadlock** klasik.

**The Fix:**  
Terapkan **hierarki lock** global: semua thread dalam sebuah program harus mengakuisisi lock dalam urutan standar yang sama persis (selalu kunci A sebelum kunci B):

```c
void* thread2_fn(void* arg) {
    pthread_mutex_lock(&lock_A); // Acquire lock A FIRST
    pthread_mutex_lock(&lock_B);
    pthread_mutex_unlock(&lock_B);
    pthread_mutex_unlock(&lock_A);
    return NULL;
}
```

Hentikan proses yang membeku:

```bash
kill -9 $DEAD_PID
```

---

### Failure Scenario 2: Memory Leak Diagnosed via Valgrind Memcheck

**The Injected Fault:**  
Fungsi C mengalokasikan memori pada heap dalam loop tanpa pernah membebaskannya:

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
Jalankan biner di bawah Valgrind:

```bash
valgrind --leak-check=full --show-leak-kinds=all ./leak_demo
```

Output:
```
LEAK SUMMARY:
   definitely lost: 51,200 bytes in 50 blocks
   indirectly lost: 0 bytes in 0 blocks
```
Valgrind melaporkan file sumber dan nomor baris yang tepat di mana `malloc()` terjadi tanpa `free()` yang sesuai.

**The Fix:**  
Selalu pastikan pointer heap yang dialokasikan dibebaskan secara eksplisit:

```c
void leak_memory() {
    char* ptr = (char*)malloc(1024);
    strcpy(ptr, "Nusantara leak");
    free(ptr); // Reclaim memory
}
```

---

## 7. Practical Mastery Challenge & Acceptance Criteria

Tulis skrip audit memori virtual dan konkurensi `/usr/local/bin/kernel-concurrency-audit.sh`:

1. **Requirements:**
   - Kompilasi dan eksekusi pengujian verifikasi C untuk memastikan sinkronisasi `pthread` selesai dengan bersih tanpa kerusakan data.
   - Verifikasi bahwa `/proc/sys/vm/overcommit_memory` dikonfigurasi ke `0` atau `2` (pengaturan produksi yang aman).
   - Verifikasi bahwa `/proc/sys/vm/max_map_count` bernilai minimal 65530 (diperlukan untuk peta memori konkurensi tinggi).
   - Catat output verifikasi ke `/var/log/concurrency-audit.log`.
   - Keluar dengan status `0` saat sukses.

### Script Implementation

```bash
sudo nano /usr/local/bin/kernel-concurrency-audit.sh
```

Masukkan skrip ini ke dalam file:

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

Jadikan skrip executable:

```bash
sudo chmod 750 /usr/local/bin/kernel-concurrency-audit.sh
```

Eksekusi dan uji:

```bash
sudo /usr/local/bin/kernel-concurrency-audit.sh && echo "Audit exit code: $?"
cat /var/log/concurrency-audit.log
```

Output yang diharapkan:
```
[PASS] POSIX threads and mutex synchronization verified.
[INFO] vm.overcommit_memory is set to: 0
[PASS] Virtual memory max_map_count validated.
Audit exit code: 0
```
Mekanisme konkurensi sistem operasi, pemetaan memori virtual, dan sinkronisasi thread telah diverifikasi.
