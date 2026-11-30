---
i18n:
  source: subjects/computer-science/a1-computer-architecture.md
  source_hash: 0e3f1888b503
  status: translated
---

# A1: Arsitektur Komputer, Mikroarsitektur CPU, dan Hierarki Memori

**Domain:** A — Inti Ilmu Komputer & Pemrograman Sistem  
**Status:** Complete  
**Prasyarat:** Penggunaan terminal dasar, bilangan biner, konsep memori.

---

## 1. Tantangan Rekayasa: Menjembatani Instruksi Perangkat Lunak dan Silikon Fisik

Ketika seorang engineer perangkat lunak infrastruktur menulis perulangan (loop), mengalokasikan memori, atau mengonfigurasi server proxy ber-throughput tinggi, pada hakikatnya mereka sedang memanipulasi sirkuit silikon fisik. Sebuah CPU tidak memahami Python, Go, atau abstraksi tingkat tinggi secara langsung: ia mengeksekusi miliaran instruksi kode mesin diskrit per detik yang digerakkan oleh jam osilator, mengambil byte opcode dari dynamic random-access memory (DRAM), mendekodenya melalui pipeline eksekusi, dan menyimpan hasilnya dalam file register mikroarsitektur.

Tanpa memahami arsitektur perangkat keras, engineer dapat melakukan kesalahan desain operasional yang fatal:
- Mengabaikan **hierarki cache CPU** (L1, L2, L3) menyebabkan penalti latensi memori melebihi 200 siklus clock per cache miss.
- Mengabaikan **Branch Prediction** menyebabkan pengosongan pipeline (pipeline flush) yang dalam.
- Mengabaikan **Non-Uniform Memory Access (NUMA)** pada server multi-socket menurunkan throughput bus memori lintas-node hingga 60%.
- Mengabaikan **Translasi Page Table dan Translation Lookaside Buffers (TLB)** memicu page fault berlebihan pada konkurensi tinggi.

Misi operasional kita dalam modul ini:
- Memprofilkan dan menginterogasi mikroarsitektur CPU, topologi, tata letak cache, dan set instruksi pada server Debian 12 di `10.0.1.10`.
- Mengukur perbedaan latensi antara cache L1/L2/L3 dan DRAM utama menggunakan alat profiling perangkat keras.
- Mengonfigurasi governor frekuensi CPU dan parameter penyeimbangan NUMA via `/sys/devices/system/cpu/`.
- Merakit (assemble), membongkar (disassemble), dan mengeksekusi program assembly x86_64 murni secara langsung untuk mengamati dekode instruksi, status register, dan syscall exit.
- Menyuntikkan hambatan mikroarsitektur (cache-line bouncing, kesalahan prediksi cabang, NUMA thrashing), mendiagnosisnya dengan `perf`, dan mengoptimalkannya.

---

## 2. Langkah 1: Menginstal Toolchain Profiling Arsitektur dan Assembly

Masuk ke server `10.0.1.10` dan instal toolchain arsitektur:

```bash
sudo apt-get update && sudo apt-get install -y util-linux cpufrequtils numactl hwloc nasm binutils linux-perf
```

### Memahami paket-paket yang diinstal

- `util-linux`: Menyediakan `lscpu` untuk mengkueri topologi CPU, flag virtualisasi, dan deskriptor cache.
- `cpufrequtils`: Mengelola dan memantau governor penskalaan frekuensi CPU dinamis (`cpufreq-info`).
- `numactl`: Mengontrol afinitas NUMA proses, kebijakan alokasi memori, dan matriks latensi antar-node.
- `hwloc`: Alat Hardware Locality (`lstopo`) yang menyediakan hierarki grafis dan teks dari core prosesor, cache, dan node memori.
- `nasm`: Netwide Assembler untuk pemrograman bahasa assembly x86_64.
- `binutils`: Utilitas biner termasuk `objdump` (disassembler), `readelf` (inspektor ELF), `ld` (linker), dan `as`.
- `linux-perf`: CLI subsistem penghitung performa kernel Linux (`perf`).

---

## 3. Langkah 2: Menginterogasi Topologi CPU dan Hierarki Cache (lscpu, hwloc)

Kueri topologi perangkat keras fisik sistem:

```bash
lscpu
```

### Memahami bidang-bidang output

- `Architecture`: Keluarga set instruksi CPU (`x86_64` / AMD64).
- `CPU(s)`: Total thread prosesor logis yang tersedia untuk penjadwal sistem operasi.
- `Thread(s) per core`: Simultaneous Multithreading (SMT / Hyper-Threading). Jika bernilai `2`, setiap core fisik menyajikan dua konteks register arsitektural virtual yang berbagi unit eksekusi.
- `Core(s) per socket`: Jumlah core pemrosesan silikon fisik per socket motherboard.
- `Socket(s)`: Jumlah paket CPU fisik yang terpasang di motherboard.
- `NUMA node(s)`: Jumlah pengontrol memori independen. Jika multi-socket, setiap socket mengontrol bank DRAM lokal.
- `Flags`: Ekstensi set instruksi perangkat keras:
  - `sse`, `sse2`, `avx`, `avx2`, `avx512`: Ekstensi matematika vektor SIMD (Single Instruction Multiple Data).
  - `aes`: Instruksi akselerasi kriptografis AES perangkat keras.
  - `vmx` / `svm`: Ekstensi virtualisasi perangkat keras (VT-x / AMD-V).
- `L1d cache`, `L1i cache`: Cache Level 1 Data (biasanya 32–48 KiB) dan Level 1 Instruksi (32 KiB). Latensi: ~4-5 siklus CPU.
- `L2 cache`: Cache terpadu Level 2 (biasanya 512 KiB–1 MiB per core). Latensi: ~12-14 siklus CPU.
- `L3 cache`: Cache Level 3 Last-Level Cache (LLC) yang dibagi bersama di semua core (16–64 MiB). Latensi: ~40-60 siklus CPU.
- DRAM Utama: Memori di luar chip prosesor. Latensi: ~150-250 siklus CPU (~60–80 nanodetik).

Visualisasikan topologi cache dalam format teks:

```bash
lstopo-no-graphics --no-io
```

---

## 4. Langkah 3: Menulis dan Merakit Biner x86_64 (entry.asm)

Untuk memahami bagaimana instruksi dieksekusi tanpa overhead runtime tingkat tinggi, tulis program assembly x86_64 mentah yang menulis pesan ke standard output menggunakan `sys_write` (syscall 1) dan keluar secara bersih via `sys_exit` (syscall 60).

Buat direktori kerja dan file sumber assembly:

```bash
mkdir -p ~/arch-lab && cd ~/arch-lab
nano entry.asm
```

Masukkan kode assembly berikut ke dalam file:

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

### Memahami kode yang baru saja ditulis baris demi baris

- `global _start`: Mendeklarasikan simbol titik masuk (entry point) yang diekspor ke linker (`ld`). Berbeda dengan C yang memulai eksekusi di `main()`, biner Linux ELF mentransfer kontrol eksekusi langsung ke `_start`.
- `section .rodata`: Mendefinisikan segmen data hanya-baca (read-only) di biner ELF tempat konstanta berada.
- `msg: db "...", 10`: Mendeklarasikan byte mentah (`db`), dengan nilai byte karakter ASCII diikuti oleh byte `10` (`\n`).
- `msg_len: equ $ - msg`: Perhitungan assembler. Tanda `$` mewakili alamat memori saat ini; mengurangkan `msg` akan menghitung jumlah byte string secara otomatis pada waktu perakitan (assembly time).
- `section .text`: Mendefinisikan segmen kode yang dapat dieksekusi yang dipetakan ke dalam memori dengan flag `PROT_READ | PROT_EXEC`.
- `mov rax, 1`: Memuat integer `1` ke register `rax`. Dalam ABI System V Linux x86_64, `rax` menentukan nomor system call (`__NR_write`).
- `mov rdi, 1`: File descriptor 1 (`stdout`).
- `lea rsi, [rel msg]`: Load Effective Address menggunakan pengalamatan relatif-RIP, menghitung pointer memori 64-bit ke string target.
- `mov rdx, msg_len`: Jumlah byte yang akan ditulis.
- `syscall`: Instruksi CPU yang menyimpan `rip` saat ini ke dalam `rcx`, menyimpan `rflags` ke dalam `r11`, mengalihkan hak istimewa eksekusi CPU dari user ring 3 ke kernel ring 0, dan melompat ke rutin `entry_SYSCALL_64`.
- `xor rdi, rdi`: Menyetel `rdi` (kode keluar) ke `0`. Melakukan operasi XOR pada register dengan dirinya sendiri akan mengosongkan seluruh 64 bit menjadi nol dengan hanya memakan 3 byte kode mesin, menghapus dependensi instruksi CPU sebelumnya.

Rakit (assemble) dan hubungkan (link) biner mandiri tersebut:

```bash
nasm -f elf64 entry.asm -o entry.o
ld entry.o -o entry
./entry
```

Output yang diharapkan:
```
Nusantara Bare-Metal Architecture Engine Initialized
```

Periksa instruksi kode mesin hasil pembongkaran (disassembly):

```bash
objdump -d -M intel entry
```

Output yang diharapkan:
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

Perhatikan byte hex mesin mentah: `0f 05` adalah opcode kode mesin untuk instruksi `syscall`!

---

## 5. Langkah 4: Mengonfigurasi Governor Performa CPU dan Kebijakan NUMA

Secara default, Linux menggunakan governor penskalaan frekuensi CPU `powersave` atau `ondemand`, menurunkan kecepatan clock core saat menganggur. Pada beban kerja enterprise berkinerja tinggi, latensi peningkatan frekuensi ini dapat memicu jitter latensi pada pemrosesan permintaan.

Periksa governor penskalaan CPU yang sedang aktif:

```bash
cat /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor | head -n 4
```

Setel semua core CPU logis ke mode `performance`:

```bash
for gov in /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor; do
    echo "performance" | sudo tee "$gov" > /dev/null
done
```

Verifikasi node memori NUMA dan latensi antar-node:

```bash
numactl --hardware
```

Output yang diharapkan:
```
available: 1 nodes (0)
node 0 cpus: 0 1 2 3
node 0 size: 4096 MB
node 0 free: 2150 MB
node distances:
node   0
  0:  10
```
Pada server multi-node, `node distances` menunjukkan penalti memori lintas-bus (akses lokal = 10, akses lintas-socket = 21, artinya akses remote 2,1 kali lebih lambat).

---

## 6. Langkah 5: Break It, Diagnose It, Fix It (Rekayasa Kegagalan)

---

### Skenario Kegagalan 1: Cache Miss Thrashing Akibat Pola Traversal Memori yang Tidak Efisien

**Kesalahan yang Disuntikkan:**  
Seorang pengembang menulis perulangan traversal matriks dalam bahasa C yang melakukan iterasi pada array 2D kolom-demi-kolom (stride access) alih-alih baris-demi-baris (sequential access), sepenuhnya merusak mekanisme prefetching cache L1/L2 CPU:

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

**Gejala yang Teramati:**  
Program berjalan 10 kali lebih lambat dari yang diharapkan.

**Prosedur Diagnostik:**  
1. Profilkan penghitung performa perangkat keras menggunakan `perf stat`:
   ```bash
   perf stat -e L1-dcache-loads,L1-dcache-load-misses,cycles,instructions ./cache_thrash
   ```
2. Periksa hasilnya:
   ```
   L1-dcache-loads          ...
   L1-dcache-load-misses    ... (miss rate di atas 85%!)
   instructions per cycle   0.35 (stall parah)
   ```
3. Pahami cacat arsitektur: Cache CPU memuat data dalam potongan 64-byte (**cache lines**). Dalam traversal column-major, setiap pembacaan memori melompat 16 KiB melintasi memori, menggusur baris cache sebelumnya tanpa memanfaatkan kata (words) yang berdekatan.

**Solusi:**  
Balik urutan perulangan menjadi berurutan secara baris (row-major):

```c
for (int row = 0; row < SIZE; row++) {
    for (int col = 0; col < SIZE; col++) {
        sum += matrix[row][col];
    }
}
```
Tingkat L1 cache miss turun drastis dari 85% menjadi di bawah 0,5%, dan throughput meningkat sebesar 800%!

---

### Skenario Kegagalan 2: Segmentation Fault Akibat Stack yang Tidak Selaras Sebelum Syscall

**Kesalahan yang Disuntikkan:**  
Program assembly memanggil fungsi libc atau system call tanpa mematuhi aturan keselarasan stack 16-byte (16-byte stack alignment) x86_64 yang ditentukan oleh System V ABI:

```nasm
push rax          ; Decrements rsp by 8 bytes (now misaligned: rsp % 16 != 0)
call some_function ; Segfaults inside SSE/AVX vector instructions
```

**Prosedur Diagnostik:**  
1. Jalankan di bawah GDB:
   ```bash
   gdb -batch -ex "run" -ex "bt" ./faulty_binary
   ```
2. GDB menunjukkan crash pada instruksi seperti `movaps` atau `movdqa` yang membutuhkan alamat memori selaras 16-byte (`SIGSEGV`).

**Solusi:**  
Pastikan stack pointer `rsp` selaras 16-byte sebelum memanggil fungsi eksternal apa pun:

```nasm
sub rsp, 8        ; Re-aligns stack pointer to multiple of 16 bytes
call some_function
add rsp, 8        ; Restore stack balance
```

---

## 7. Langkah 6: Tantangan Penguasaan Praktis & Kriteria Penerimaan

Tulis skrip audit telemetri perangkat keras `/usr/local/bin/cpu-hardware-audit.sh`:

1. **Persyaratan:**
   - Mendeteksi dan melaporkan:
     - Vendor dan Keluarga CPU.
     - Core Fisik vs Thread Logis.
     - Ukuran cache L1d, L1i, L2, dan L3 dalam KiB/MiB.
     - Ketersediaan akselerasi kriptografi AES perangkat keras (flag `aes`).
     - Ketersediaan ekstensi akselerasi Virtualisasi perangkat keras (`vmx` atau `svm`).
     - Governor penskalaan frekuensi CPU yang aktif.
   - Jika governor CPU bukan `performance`, beri tanda peringatan: `AUDIT WARNING: CPU scaling governor is not set to performance`.
   - Mencatat hasil ke `/var/log/cpu-audit.log`.
   - Keluar dengan status `0`.

### Implementasi Skrip

```bash
sudo nano /usr/local/bin/cpu-hardware-audit.sh
```

Masukkan skrip berikut ke dalam file:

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

Buat skrip dapat dieksekusi:

```bash
sudo chmod 750 /usr/local/bin/cpu-hardware-audit.sh
```

Jalankan dan uji skrip:

```bash
sudo /usr/local/bin/cpu-hardware-audit.sh && echo "Exit code: $?"
cat /var/log/cpu-audit.log
```

Output yang diharapkan:
```
[INFO] Processor: ...
[INFO] Cache Architecture: L1d=... | L2=... | L3=...
[PASS] Hardware AES cryptographic acceleration is present.
[PASS] Hardware Virtualization extensions present.
Exit code: 0
```
Dasar-dasar arsitektur komputer, dinamika cache CPU, dan mekanika mesin x86_64 telah tervalidasi secara komprehensif.
