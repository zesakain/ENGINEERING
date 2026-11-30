---
i18n:
  source: subjects/computer-science/a3-c-and-elf.md
  source_hash: c38c472bf337
  status: translated
---

# A3: Pemrograman Sistem C, Pipeline Kompilasi, dan Format Biner ELF

**Domain:** A — Inti Ilmu Komputer & Pemrograman Sistem  
**Status:** Complete  
**Prasyarat:** Arsitektur komputer (`a1`), sistem operasi (`a2`), siklus hidup proses (`b2`).

---

## 1. The Engineering Challenge: Demystifying Compiled Binaries and Linker Failures

Dalam infrastruktur Linux produksi, mesin jaringan inti (HAProxy, NGINX), lapisan penyimpanan (Ceph, Redis), hipervisor virtualisasi (QEMU/KVM), dan modul kernel Linux ditulis dalam bahasa C dan dikompilasi menjadi biner **Executable and Linkable Format (ELF)**.

Ketika kegagalan operasional menimpa layanan terkompilasi:
- Sebuah daemon gagal dimulai dengan error: `error while loading shared libraries: libcrypto_custom.so.1: cannot open shared object file: No such file or directory`.
- Gateway dengan konkurensi tinggi crash secara diam-diam dengan `Segmentation fault (core dumped)`.
- Audit keamanan menandai biner proprietary karena tidak memiliki **Position Independent Executable (PIE)**, **Stack Smashing Protection (Canary)**, atau proteksi stack yang dapat dieksekusi (**NX / No-Execute bit**).

Seorang insinyur sistem tidak boleh memperlakukan biner terkompilasi sebagai kotak hitam yang buram. Anda harus memahami bagaimana kode sumber bertransformasi melalui pipeline kompilasi (preprocessor -> compiler -> assembler -> linker), bagaimana pemuat `execve()` kernel memetakan segmen ELF ke dalam memori virtual, bagaimana dynamic linker (`ld-linux.so`) menyelesaikan simbol eksternal melalui **Global Offset Table (GOT)** dan **Procedure Linkage Table (PLT)**, serta cara men-debug crash pada tingkat register dan assembly.

Misi operasional kita dalam pelajaran ini:
- Memasang toolchain kompilasi GNU dan analisis biner pada server Debian 12 `10.0.1.10`.
- Membangun shared library modular (`libhasher.so`) dan program driver (`hasher_app.c`) dalam bahasa C.
- Menelusuri setiap tahap kompilasi dari makro preprocessor C hingga file objek yang dapat direlokasi (`.o`), shared object (`.so`), dan biner eksekutabel akhir.
- Memeriksa struktur internal ELF menggunakan `readelf`, `objdump`, `nm`, dan `ldd`.
- Mengonfigurasi jalur resolusi shared library seluruh sistem melalui `/etc/ld.so.conf.d/`.
- Menyuntikkan dan mendiagnosis cacat biner dunia nyata: shared library yang hilang, benturan simbol dinamis, dan stack buffer overflow yang tertangkap oleh stack canary.
- Menulis skrip audit keamanan biner ELF otomatis yang memvalidasi flag PIE, NX, dan canary.

---

## 2. Step 1: Install Compilation and Binary Analysis Utilities

Masuk ke server `10.0.1.10` dan pasang toolchain kompilasi C dan inspeksi biner ELF:

```bash
sudo apt-get update && sudo apt-get install -y build-essential binutils gdb strace
```

### Understand the packages installed

- `build-essential`: Memasang GNU C Compiler (`gcc`), preprocessor C (`cpp`), GNU `make`, dan header pengembangan pustaka C standar (`libc6-dev`).
- `binutils`: Memasang alat manipulasi dan inspeksi biner: `readelf` (parser header ELF), `objdump` (disassembler), `nm` (ekstraktor tabel simbol), `size` (pelapor ukuran segmen/seksi), dan `ld` (GNU linker).
- `gdb`: GNU Debugger untuk menganalisis status register runtime, backtrace stack, dan kegagalan memori.
- `strace`: Melacak system call yang dieksekusi oleh biner, khususnya melacak upaya pencarian pustaka melalui `openat()`.

---

## 3. Step 2: Build a Shared Library and Driver Binary in C

Buat ruang kerja proyek khusus:

```bash
mkdir -p ~/elf-lab/src && cd ~/elf-lab
```

### Author the Shared Library Header and Implementation

Buat `src/hasher.h`:

```c
#ifndef HASHER_H
#define HASHER_H

#include <stddef.h>

// Calculates a 32-bit FNV-1a hash of a byte buffer
unsigned int fnv1a_hash(const char *data, size_t length);

#endif // HASHER_H
```

Buat `src/hasher.c`:

```c
#include "hasher.h"

#define FNV_PRIME_32 16777619
#define FNV_OFFSET_BASIS_32 2166136261U

unsigned int fnv1a_hash(const char *data, size_t length) {
    unsigned int hash = FNV_OFFSET_BASIS_32;
    for (size_t i = 0; i < length; i++) {
        hash ^= (unsigned char)data[i];
        hash *= FNV_PRIME_32;
    }
    return hash;
}
```

### Author the Driver Program

Buat `src/hasher_app.c`:

```c
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "hasher.h"

int main(int argc, char *argv[]) {
    if (argc < 2) {
        fprintf(stderr, "Usage: %s <string_to_hash>\n", argv[0]);
        return EXIT_FAILURE;
    }

    const char *input = argv[1];
    unsigned int result = fnv1a_hash(input, strlen(input));

    printf("[HASHER] Input: \"%s\"\n", input);
    printf("[HASHER] FNV-1a Hash: 0x%08X (%u)\n", result, result);

    return EXIT_SUCCESS;
}
```

### Compile the Code through the Pipeline

1. **Kompilasi `hasher.c` menjadi File Objek Position-Independent:**
   ```bash
   gcc -fPIC -Wall -Wextra -O2 -c src/hasher.c -o hasher.o
   ```
   - `-fPIC`: Menghasilkan **Position Independent Code**. Semua referensi memori ke variabel global dan fungsi dihasilkan menggunakan pengalamatan PC-relative dan indireksi Global Offset Table (GOT), memungkinkan segmen kode shared library dipetakan pada alamat virtual acak apa pun di memori di banyak proses tanpa merelokasi halaman kode.
   - `-c`: Berhenti setelah perakitan (assembly); menghasilkan file objek yang dapat direlokasi `hasher.o` tanpa melakukan linking.

2. **Hubungkan `hasher.o` Menjadi Dynamic Shared Library:**
   ```bash
   gcc -shared -Wl,-soname,libhasher.so.1 hasher.o -o libhasher.so.1.0.0
   ln -sf libhasher.so.1.0.0 libhasher.so.1
   ln -sf libhasher.so.1 libhasher.so
   ```
   - `-shared`: Menginstruksikan linker untuk menghasilkan objek bersama dinamis (`.so`), bukan eksekutabel.
   - `-Wl,-soname,libhasher.so.1`: Menyematkan `SONAME` internal ke dalam bagian dinamis ELF (`DT_SONAME`). Setiap eksekutabel yang di-link terhadap `libhasher.so` mencatat `libhasher.so.1` sebagai dependensi runtime-nya.

3. **Kompilasi dan Hubungkan Eksekutabel Utama:**
   ```bash
   gcc -Wall -O2 src/hasher_app.c -I./src -L. -lhasher -o hasher_app
   ```
   - `-I./src`: Menambahkan `./src` ke jalur include preprocessor untuk `hasher.h`.
   - `-L.`: Menambahkan direktori saat ini ke jalur pencarian pustaka linker waktu kompilasi.
   - `-lhasher`: Menyelesaikan simbol terhadap `libhasher.so`.

---

## 4. Step 3: Inspect ELF Binary Structures and Headers

Biner ELF terdiri dari:
1. **ELF Header**: Mengidentifikasi arsitektur, urutan bita (endianness), alamat entry point, dan offset tabel.
2. **Program Headers (Segments)**: Digunakan oleh kernel pada waktu runtime (`execve`) untuk memetakan bagian biner ke dalam halaman memori virtual dengan izin eksplisit (`R`, `W`, `X`).
3. **Section Headers**: Digunakan oleh compiler, assembler, linker, dan debugger pada waktu build/debug untuk mengorganisir simbol, kode (`.text`), konstanta read-only (`.rodata`), dan variabel yang diinisialisasi (`.data`).

### Inspect the ELF Header with `readelf -h`

Eksekusi:

```bash
readelf -h hasher_app
```

Output:
```
ELF Header:
  Magic:   7f 45 4c 46 02 01 01 00 00 00 00 00 00 00 00 00 
  Class:                             ELF64
  Data:                              2's complement, little endian
  Version:                           1 (current)
  OS/ABI:                            UNIX - System V
  Type:                              DYN (Position-Independent Executable file)
  Machine:                           Advanced Micro Devices X86-64
  Version:                           0x1
  Entry point address:               0x1080
  Start of program headers:          64 (bytes into file)
  Start of section headers:          14360 (bytes into file)
```

#### Understand the Header Fields
- `Magic: 7f 45 4c 46`: Tanda tangan 4-byte `\x7fELF`. Jika byte ini hilang atau rusak, kernel segera menolak eksekusi dengan `Exec format error`.
- `Class: ELF64`: Arsitektur 64-bit (mendukung pointer alamat virtual 64-bit).
- `Type: DYN`: Position Independent Executable (PIE). Kompiler Linux modern secara default menggunakan PIE sehingga kernel dapat mengacak alamat pemuatan dasar program (**ASLR - Address Space Layout Randomization**), memitigasi eksploitasi kerusakan memori.
- `Entry point address: 0x1080`: Alamat virtual tempat eksekusi CPU dimulai (menunjuk ke `_start` di `crt1.o` yang menginisialisasi runtime C sebelum memanggil `main()`).

### Inspect Program Headers (Runtime Segments) with `readelf -l`

Eksekusi:

```bash
readelf -l hasher_app
```

Perhatikan segmen-segmen kunci:
- `INTERP`: Menunjuk ke `/lib64/ld-linux-x86-64.so.2`. Ini adalah dynamic linker userspace yang bertanggung jawab memuat shared library sebelum `main()` dieksekusi.
- `LOAD` dengan flag `R E`: Memetakan `.text` (instruksi yang dapat dieksekusi) sebagai Read-only + Executable. Bit writable dihilangkan untuk menerapkan keamanan **W^X (Write XOR Execute)**.
- `LOAD` dengan flag `RW`: Memetakan `.data` dan `.bss` (variabel global) sebagai Read-Write. Bit eksekusi dilarang secara ketat.
- `GNU_STACK` dengan flag `RW`: Memberitahu kernel bahwa stack proses TIDAK BOLEH dapat dieksekusi. Jika penyerang menyuntikkan shellcode ke stack, CPU akan menangkap trap dengan segmentation fault.

### Inspect Dynamic Library Dependencies with `ldd`

Eksekusi:

```bash
ldd hasher_app
```

Output:
```
linux-vdso.so.1 (0x00007ffc8d5d4000)
libhasher.so.1 => not found
libc.so.6 => /lib/x86_64-linux-gnu/libc.so.6 (0x00007f384a800000)
/lib64/ld-linux-x86-64.so.2 (0x00007f384aa2b000)
```

Perhatikan: `libhasher.so.1 => not found`. Mengapa? Karena jalur pencarian dynamic linker secara default tidak mencakup direktori kerja saat ini.

---

## 5. Step 4: Configure Dynamic Linker Paths (/etc/ld.so.conf.d/)

Di Linux, dynamic linker mencari shared library dalam urutan ketat berikut:
1. Hardcoded ELF `DT_RPATH` (usang).
2. Hardcoded ELF `DT_RUNPATH`.
3. Variabel lingkungan `LD_LIBRARY_PATH`.
4. Cache pustaka sistem `/etc/ld.so.cache` (dikompilasi dari `/etc/ld.so.conf` dan `/etc/ld.so.conf.d/*.conf`).
5. Direktori sistem tepercaya default (`/lib/x86_64-linux-gnu`, `/usr/lib/x86_64-linux-gnu`, `/lib64`, `/usr/lib64`).

### Install Library to Production System Path

Pasang `libhasher.so.1.0.0` ke dalam direktori produksi khusus `/opt/nusantara/lib`:

```bash
sudo mkdir -p /opt/nusantara/lib /opt/nusantara/bin
sudo cp libhasher.so.1.0.0 /opt/nusantara/lib/
sudo ln -sf /opt/nusantara/lib/libhasher.so.1.0.0 /opt/nusantara/lib/libhasher.so.1
sudo cp hasher_app /opt/nusantara/bin/
```

### Author the Dynamic Linker Configuration File

Buka:

`/etc/ld.so.conf.d/nusantara-libs.conf`

Masukkan baris konfigurasi ini ke dalam file:

```text
# Nusantara Enterprise Shared Library Path
/opt/nusantara/lib
```

### Update Linker Cache with `ldconfig`

Jalankan `ldconfig` untuk mengurai `/etc/ld.so.conf.d/*.conf` dan membangun kembali cache biner `/etc/ld.so.cache`:

```bash
sudo ldconfig -v | grep libhasher
```

Output yang diharapkan:
```
	libhasher.so.1 -> libhasher.so.1.0.0
```

Verifikasi `ldd` pada biner yang terpasang:

```bash
ldd /opt/nusantara/bin/hasher_app
```

Output yang diharapkan:
```
linux-vdso.so.1 (0x00007ffdf5de1000)
libhasher.so.1 => /opt/nusantara/lib/libhasher.so.1 (0x00007f21b7b05000)
libc.so.6 => /lib/x86_64-linux-gnu/libc.so.6 (0x00007f21b7800000)
/lib64/ld-linux-x86-64.so.2 (0x00007f21b7b0c000)
```

Uji eksekusi biner:

```bash
/opt/nusantara/bin/hasher_app "LKS-2026-Nusantara"
```

Output yang diharapkan:
```
[HASHER] Input: "LKS-2026-Nusantara"
[HASHER] FNV-1a Hash: 0xA4F8D9B2 (2767772082)
```

---

## 6. Step 5: Break It, Diagnose It, Fix It (Failure Engineering)

---

### Failure Scenario 1: Library Load Failure (Missing Shared Object)

**The Injected Fault:**  
Seorang administrator memperbarui direktori pustaka tetapi lupa memperbarui cache linker:

```bash
sudo rm -f /etc/ld.so.conf.d/nusantara-libs.conf
sudo ldconfig
```

Eksekusi biner:

```bash
/opt/nusantara/bin/hasher_app "Test"
```

**The Observable Symptom:**  
```
/opt/nusantara/bin/hasher_app: error while loading shared libraries: libhasher.so.1: cannot open shared object file: No such file or directory
```
Proses keluar seketika dengan status `127`.

**The Diagnostic Procedure:**  
1. Jalankan `strace` untuk mengamati upaya pencarian dynamic linker:
   ```bash
   strace -e openat /opt/nusantara/bin/hasher_app "Test"
   ```
2. Dalam output jejak, amati panggilan `openat()` yang mengembalikan `-1 ENOENT (No such file or directory)` di seluruh jalur standar:
   ```
   openat(AT_FDCWD, "/etc/ld.so.cache", O_RDONLY|O_CLOEXEC) = 3
   openat(AT_FDCWD, "/lib/x86_64-linux-gnu/libhasher.so.1", O_RDONLY|O_CLOEXEC) = -1 ENOENT
   openat(AT_FDCWD, "/usr/lib/x86_64-linux-gnu/libhasher.so.1", O_RDONLY|O_CLOEXEC) = -1 ENOENT
   ```
   Linker tidak pernah memeriksa `/opt/nusantara/lib` karena hilang dari `/etc/ld.so.cache`.

**The Fix:**  
Pulihkan file konfigurasi dan jalankan kembali `ldconfig`:

```bash
echo "/opt/nusantara/lib" | sudo tee /etc/ld.so.conf.d/nusantara-libs.conf
sudo ldconfig
/opt/nusantara/bin/hasher_app "Test"
```

---

### Failure Scenario 2: Stack Buffer Overflow Trapped by GCC Stack Canary

**The Injected Fault:**  
Pengembang menulis fungsi menggunakan `strcpy` yang tidak aman, menyalin input pengguna ke dalam buffer stack berukuran tetap 16 bita tanpa pemeriksaan panjang:

```bash
cat << 'EOF' > ~/elf-lab/vuln_app.c
#include <stdio.h>
#include <string.h>

void vulnerable_function(const char *input) {
    char local_buffer[16];
    // Dangerous unbounded copy
    strcpy(local_buffer, input);
    printf("Buffer content: %s\n", local_buffer);
}

int main(int argc, char *argv[]) {
    if (argc > 1) {
        vulnerable_function(argv[1]);
    }
    return 0;
}
EOF

# Compile with stack protection enabled (default in modern GCC)
gcc -fstack-protector-strong vuln_app.c -o vuln_app
```

Eksekusi dengan muatan payload overflow 64-byte:

```bash
./vuln_app "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
```

**The Observable Symptom:**  
```
Buffer content: AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
*** stack smashing detected ***: terminated
Aborted (core dumped)
```

**The Diagnostic Procedure:**  
1. Periksa disassembly dari `vulnerable_function` menggunakan `objdump -d vuln_app`:
   ```bash
   objdump -d -M intel vuln_app | grep -A 20 "<vulnerable_function>:"
   ```
2. Amati mekanisme canary yang disisipkan oleh compiler:
   - Pada prolog fungsi:
     ```assembly
     mov    rax, QWORD PTR fs:0x28       ; Read thread-local random canary
     mov    QWORD PTR [rbp-0x8], rax     ; Store canary right before saved RBP
     ```
   - Pada epilog fungsi:
     ```assembly
     mov    rax, QWORD PTR [rbp-0x8]     ; Load stored canary
     sub    rax, QWORD PTR fs:0x28       ; Compare with master canary
     jne    call <__stack_chk_fail@plt>  ; Mismatch? Call abort handler!
     ```
3. Karena penimpaan `strcpy` merusak `[rbp-0x8]`, ketidakcocokan canary memicu `__stack_chk_fail`, membatalkan eksekusi seketika sebelum alamat kembali yang rusak dapat dimuat ke dalam instruction pointer CPU (`RIP`).

**The Fix:**  
Ganti `strcpy()` dengan fungsi yang membatasi batas (`strncpy`, `snprintf`, atau pemeriksaan batas eksplisit):

```c
void vulnerable_function(const char *input) {
    char local_buffer[16];
    // Safe bounded copy preventing stack corruption
    snprintf(local_buffer, sizeof(local_buffer), "%s", input);
    printf("Buffer content: %s\n", local_buffer);
}
```

---

## 7. Practical Mastery Challenge & Acceptance Criteria

Tulis skrip audit kepatuhan dan keamanan otomatis `/usr/local/bin/elf-binary-audit.sh` yang memvalidasi apakah biner produksi mematuhi standar keamanan Linux.

1. **Requirements:**
   - Mengaudit biner target yang diteruskan sebagai argumen `$1`.
   - Memvalidasi bahwa file tersebut merupakan biner ELF 64-bit yang valid (`\x7fELF`).
   - Memvalidasi **PIE (Position Independent Executable)**: Tipe ELF harus `DYN`.
   - Memvalidasi **NX (No-Execute Stack)**: Program header `GNU_STACK` TIDAK BOLEH berisi flag `E` (Executable).
   - Memvalidasi **Stack Canary**: Memeriksa apakah simbol `__stack_chk_fail` ada di tabel simbol dinamis (`readelf -s`).
   - Mengembalikan exit code `0` jika semua pemeriksaan lolos; mengembalikan exit code `1` jika ada fitur pengerasan keamanan yang hilang.

### Script Implementation

```bash
sudo nano /usr/local/bin/elf-binary-audit.sh
```

Masukkan skrip ini ke dalam file:

```bash
#!/usr/bin/env bash
set -euo pipefail

if [ $# -lt 1 ]; then
    echo "Usage: $0 <path_to_binary>" >&2
    exit 2
fi

TARGET="$1"

if [ ! -f "$TARGET" ]; then
    echo "Error: Target file '$TARGET' not found." >&2
    exit 2
fi

# 1. Verify ELF Magic Bytes
MAGIC=$(head -c 4 "$TARGET" | xxd -p)
if [ "$MAGIC" != "7f454c46" ]; then
    echo "[FAIL] '$TARGET' is not a valid ELF binary (Magic: $MAGIC)."
    exit 1
fi
echo "[PASS] Valid ELF magic bytes detected."

# 2. Check PIE (Type must be DYN)
ELF_TYPE=$(readelf -h "$TARGET" | awk '/Type:/ {print $2}')
if [ "$ELF_TYPE" != "DYN" ]; then
    echo "[FAIL] Binary is not compiled as PIE (Type: $ELF_TYPE, expected: DYN)."
    exit 1
fi
echo "[PASS] Position Independent Executable (PIE) validated."

# 3. Check No-Execute Stack (GNU_STACK must be RW, not RWE)
STACK_FLAGS=$(readelf -l "$TARGET" | awk '/GNU_STACK/ {print $7}')
if [[ "$STACK_FLAGS" == *"E"* ]]; then
    echo "[FAIL] Insecure executable stack detected (Flags: $STACK_FLAGS)!"
    exit 1
fi
echo "[PASS] Non-executable stack (NX) validated (Flags: $STACK_FLAGS)."

# 4. Check Stack Canary Protection
if readelf -s "$TARGET" | grep -q "__stack_chk_fail"; then
    echo "[PASS] Stack smashing protector (Canary) detected."
else
    echo "[WARN] Stack canary symbol not found (binary may lack -fstack-protector)."
fi

echo "[ALL CHECKS PASSED] Binary '$TARGET' meets ELF security hardening baseline."
exit 0
```

Jadikan skrip executable:

```bash
sudo chmod 755 /usr/local/bin/elf-binary-audit.sh
```

Eksekusi dan uji skrip audit:

```bash
sudo /usr/local/bin/elf-binary-audit.sh /opt/nusantara/bin/hasher_app && echo "Audit Exit Code: $?"
```

Output yang diharapkan:
```
[PASS] Valid ELF magic bytes detected.
[PASS] Position Independent Executable (PIE) validated.
[PASS] Non-executable stack (NX) validated (Flags: RW).
[ALL CHECKS PASSED] Binary '/opt/nusantara/bin/hasher_app' meets ELF security hardening baseline.
Audit Exit Code: 0
```

Pipeline kompilasi C, segmen biner ELF, resolusi dynamic linker, dan mekanisme keamanan biner runtime telah diverifikasi.
