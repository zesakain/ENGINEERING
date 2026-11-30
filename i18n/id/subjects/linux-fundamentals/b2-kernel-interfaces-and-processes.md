---
i18n:
  source: subjects/linux-fundamentals/b2-kernel-interfaces-and-processes.md
  source_hash: e24bd57d38f1
  status: translated
---

# B2: Antarmuka Kernel, Siklus Hidup Proses, dan System Calls

**Domain:** B — Dasar-dasar Linux & Internal Kernel  
**Status:** Complete  
**Prasyarat:** Navigasi shell, pemahaman dasar C/POSIX, utilitas inspeksi sistem.

---

## 1. Tantangan Rekayasa: Menguak Eksekusi Proses dan Komunikasi Kernel

Setiap aplikasi yang berjalan pada sistem Linux—mulai dari perintah sederhana `ls` hingga server web dengan konkurensi tinggi—merupakan proses userspace yang dikelola oleh kernel Linux. Sebuah proses tidak dapat secara langsung menulis ke sektor disk fisik, mengalokasikan memori perangkat keras, atau memancarkan paket jaringan. Perangkat keras prosesor memberlakukan pembatasan ini melalui execution rings CPU (Ring 3 untuk userspace tanpa hak istimewa, Ring 0 untuk kernel).

Untuk melakukan input atau output apa pun, aplikasi harus melintasi batas hak istimewa melalui **system call (syscall)**. Ketika proses membeku (hang), kehabisan file descriptor, memunculkan proses anak zombie yang tidak dapat di-kill, atau memonopoli core CPU, administrator tidak boleh mengandalkan tebakan di permukaan. Mereka harus mengamati antarmuka kernel secara tepat: memeriksa filesystem virtual `/proc`, melacak system call secara real-time dengan `strace`, memantau status proses (`R`, `S`, `D`, `Z`), dan mengelola pengiriman sinyal (`SIGTERM`, `SIGKILL`, `SIGHUP`).

Misi operasional kita dalam modul ini:
- Memeriksa mekanisme eksekusi proses, peta memori, dan file descriptor pada server Debian 12 di `10.0.1.10`.
- Menginterogasi filesystem virtual `/proc` secara langsung untuk memahami tabel proses kernel.
- Melacak eksekusi proses langsung dan system call dengan `strace` untuk mengidentifikasi kegagalan runtime yang tersembunyi.
- Mengonfigurasi batasan proses Linux dan parameter kernel melalui `/etc/security/limits.d/` dan `/etc/sysctl.d/`.
- Menguasai manajemen siklus hidup proses, propagasi sinyal, dan penanganan proses orphan/zombie.
- Menyuntikkan kegagalan berupa kelaparan sumber daya (resource starvation) dan unhandled signals pada proses yang berjalan, mendiagnosisnya, dan memulihkan stabilitas sistem.

---

## 2. Langkah 1: Menginstal Alat Pelacakan Proses dan Inspeksi Kernel

Masuk ke server `10.0.1.10` dan instal perangkat alat diagnostik:

```bash
sudo apt-get update && sudo apt-get install -y strace ltrace htop sysstat stress-ng
```

### Memahami paket dan utilitas

- `strace`: Tracer diagnostik yang mencegat dan menampilkan semua system call yang dieksekusi oleh suatu proses serta semua sinyal yang diterimanya.
- `ltrace`: Tracer panggilan library yang mencegat pemanggilan dynamic library yang ditautkan (seperti fungsi `glibc` `malloc`, `free`, `printf`).
- `htop`: Penampil proses interaktif yang menampilkan pemanfaatan CPU per-core, alokasi memori, dan hierarki pohon proses.
- `sysstat`: Menyediakan alat pemantauan aktivitas kernel termasuk `pidstat`, `mpstat`, dan `sar`.
- `stress-ng`: Alat uji beban yang mampu membebani core CPU, subsistem memori, dan saluran I/O untuk menguji penjadwalan proses di bawah tekanan.

---

## 3. Langkah 2: Mengonfigurasi Batas Proses Seluruh Sistem (/etc/security/limits.d/99-sysops.conf)

Proses yang tidak terkendali dapat menghabiskan semua thread sistem atau file descriptor yang tersedia, menyebabkan denial of service di seluruh sistem (fork bomb atau kehabisan deskriptor). Linux memberlakukan batasan sumber daya proses melalui PAM (Pluggable Authentication Modules) menggunakan `limits.conf`.

Buka `/etc/security/limits.d/99-sysops.conf` di editor Anda:

```bash
sudo nano /etc/security/limits.d/99-sysops.conf
```

Masukkan konfigurasi berikut ke dalam file:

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

### Memahami konfigurasi yang baru saja dibuat baris demi baris

- `* soft nofile 65535`: Menyetel batas lunak untuk file descriptor terbuka menjadi 65.535 untuk semua pengguna standar. Proses dimulai dengan batas ini, tetapi dapat meningkatkannya hingga batas keras menggunakan `setrlimit()`. Batas default distribusi (seringkali 1024) dengan cepat mencekik server web atau proksi basis data yang menangani ribuan socket bersamaan.
- `* hard nofile 65535`: Menetapkan batas tertinggi mutlak yang tidak dapat dilewati untuk file descriptor terbuka. Hanya `root` yang dapat menaikkan batas keras ini.
- `* soft nproc 4096`: Membatasi setiap akun pengguna tunggal hingga maksimum 4.096 proses/thread bersamaan. Ini mencegah fork-bomb yang tidak disengaja (`:(){ :|:& };:`) membekukan seluruh sistem operasi.
- `* hard nproc 8192`: Batas keras plafon untuk jumlah proses pengguna.
- `* soft core 0` dan `* hard core 0`: Melarang pembuatan file core dump saat proses crash, melindungi ruang disk sistem dan mencegah kredensial sensitif dalam memori tertulis ke penyimpanan.
- `root soft nproc unlimited`: Memastikan superuser administratif `root` tidak pernah diblokir saat membuat shell pemulihan darurat selama insiden beban tinggi.

---

## 4. Langkah 3: Menyesuaikan Parameter Proses Kernel dan Memori Virtual (/etc/sysctl.d/99-kernel-proc.conf)

Kernel Linux mengekspos ratusan parameter penyesuaian runtime melalui direktori virtual `/proc/sys/`. Agar penyesuaian bersifat permanen saat reboot, tentukan dalam `/etc/sysctl.d/`.

Buka `/etc/sysctl.d/99-kernel-proc.conf`:

```bash
sudo nano /etc/sysctl.d/99-kernel-proc.conf
```

Masukkan konfigurasi ini ke dalam file:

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

### Memahami konfigurasi yang baru saja dibuat baris demi baris

- `fs.file-max = 2097152`: Menetapkan batas absolut di seluruh sistem pada file handle yang dialokasikan di semua proses. Jika total socket dan file yang terbuka melebihi nilai ini, kernel mengembalikan `ENFILE` (Too many open files in system). Angka 2.097.152 memberikan kelonggaran yang cukup untuk node perusahaan ber-throughput tinggi.
- `kernel.pid_max = 65536`: Meningkatkan penghitung PID maksimum dari angka tradisional 32.768 menjadi 65.536. Pada server multi-threaded yang menjalankan beban container, ruang 32K PID dapat habis dengan cepat, menyebabkan rollover PID dan kegagalan alokasi.
- `vm.overcommit_memory = 0`: Mengonfigurasi algoritma overcommit heuristik memori virtual kernel. Kernel mengizinkan proses mengalokasikan memori virtual (`malloc`) melebihi RAM fisik berdasarkan probabilitas bahwa sebagian besar proses tidak pernah menyentuh semua halaman yang dialokasikan.
- `vm.swappiness = 10`: Menginstruksikan manajer memori kernel untuk sangat memilih merebut kembali halaman cache yang tidak aktif sebelum memindahkan memori anonim proses ke swap disk. Nilai rendah (10) mencegah lonjakan latensi yang disebabkan oleh pemindahan layanan aktif ke disk sambil mempertahankan swap sebagai katup pengaman darurat.
- `vm.panic_on_oom = 0`: Ketika RAM fisik dan swap habis total, menyetel nilai ini ke `0` menginstruksikan kernel untuk mengaktifkan **Out-Of-Memory (OOM) Killer**. OOM killer memeriksa proses, menghitung skor keburukan (`oom_score`), dan mengirimkan `SIGKILL` ke satu proses tanpa hak istimewa yang paling haus memori untuk menyelamatkan sisa sistem yang sedang berjalan.

---

## 5. Langkah 4: Memvalidasi dan Menerapkan Parameter Sysctl

Verifikasi sintaks dan muat parameter ke dalam kernel yang sedang berjalan:

```bash
sudo sysctl -p /etc/sysctl.d/99-kernel-proc.conf
```

### Memahami perintah validasi

- `sysctl`: Utilitas CLI yang digunakan untuk memeriksa dan memodifikasi atribut kernel saat runtime.
- `-p <path>`: Mem-parsing file konfigurasi yang ditentukan dan menerapkan pasangan kunci-nilai langsung ke `/proc/sys/`. Jika sintaks mengandung kesalahan atau kunci tidak dikenal, utilitas ini mengeluarkan pesan kesalahan dan kode keluar bukan nol.

Verifikasi nilai aktif langsung dari filesystem `/proc`:

```bash
cat /proc/sys/fs/file-max && cat /proc/sys/kernel/pid_max
```

Output yang diharapkan:
```
2097152
65536
```

---

## 6. Langkah 5: Memeriksa Status Proses dan Menginterogasi /proc

Setiap proses aktif di Linux memiliki direktori khusus di dalam pseudo-filesystem virtual `/proc/<PID>/`.

Mulai proses sleep latar belakang untuk diinspeksi:

```bash
sleep 300 &
```

Catat PID yang dikembalikan (misalnya `4123`). Sekarang periksa representasi kernel internalnya:

```bash
PID=$!
echo "Inspecting PID: $PID"
ls -l /proc/$PID/fd
cat /proc/$PID/status | grep -E "^(Name|State|Pid|PPid|Threads|VmRSS)"
```

### Memahami output dan atribut proses

- `/proc/$PID/fd`: Direktori yang berisi symbolic link untuk setiap file descriptor terbuka yang dimiliki oleh proses (`0` -> `/dev/pts/0`, `1` -> `/dev/pts/0`, `2` -> `/dev/pts/0`).
- `State`: Melaporkan status penjadwal proses saat ini:
  - `R` (Running / Runnable): Sedang dieksekusi pada core CPU atau berada dalam antrean run queue siap untuk dieksekusi.
  - `S` (Interruptible Sleep): Menunggu suatu event atau I/O (misalnya input keyboard, paket jaringan, timer). Terbangun saat sinyal tiba.
  - `D` (Uninterruptible Sleep): Menunggu I/O perangkat keras yang sinkron (biasanya pengontrol disk atau NFS). Tidak dapat di-kill oleh sinyal apa pun, termasuk `SIGKILL`.
  - `T` (Stopped): Ditangguhkan oleh sinyal kontrol job (`SIGSTOP`, `Ctrl+Z`).
  - `Z` (Zombie): Proses telah diakhiri (`exit()`), tetapi proses induknya belum membaca kode keluarnya melalui `waitpid()`. Tetap berada di tabel proses untuk menahan PID-nya.
- `PPid`: Parent Process ID. Menunjukkan proses mana yang men-spawn proses anak ini.
- `VmRSS`: Resident Set Size. Jumlah pasti DRAM fisik yang saat ini ditempati oleh kode, stack, dan heap proses ini.

Bersihkan proses latar belakang:

```bash
kill $PID
```

---

## 7. Langkah 6: Melacak System Calls Langsung dengan strace

Ketika aplikasi gagal secara misterius (misalnya "Permission denied" atau "Configuration error" tanpa menentukan file mana yang gagal), `strace` menunjukkan system call pasti yang gagal.

Amati eksekusi `ls` yang sebenarnya:

```bash
strace -e trace=openat,read,write,close -o /tmp/ls_trace.log ls /etc/passwd
cat /tmp/ls_trace.log | head -n 15
```

### Memahami output jejak (trace)

- `-e trace=openat,read,write,close`: Memfilter output untuk hanya menampilkan system call I/O filesystem, menghilangkan panggilan pemetaan memori yang bising (`mmap`, `mprotect`).
- `-o /tmp/ls_trace.log`: Mengarahkan log jejak ke file alih-alih mencampurnya dengan stderr perintah target.
- Perhatikan baris jejak tipikal:
  ```c
  openat(AT_FDCWD, "/etc/passwd", O_RDONLY|O_CLOEXEC) = 3
  ```
  - `openat`: System call yang dieksekusi.
  - `AT_FDCWD`: Menunjukkan path relatif diselesaikan relatif terhadap direktori kerja saat ini.
  - `"/etc/passwd"`: Path yang diminta.
  - `O_RDONLY|O_CLOEXEC`: Flag yang diteruskan ke kernel (read-only, tutup deskriptor saat `execve`).
  - `= 3`: Nilai balik dari kernel. Integer positif `3` adalah indeks file descriptor baru. Jika gagal, ia akan mengembalikan `-1 ENOENT (No such file or directory)` atau `-1 EACCES (Permission denied)`.

---

## 8. Langkah 7: Break It, Diagnose It, Fix It (Rekayasa Kegagalan)

---

### Skenario Kegagalan 1: Akumulasi Proses Zombie yang Tidak Dapat Di-kill

**Kesalahan yang Disuntikkan:**  
Buat program uji C yang rusak `zombie_maker.c` di mana proses induk mem-fork proses anak yang langsung keluar, tetapi proses induk memasuki infinite loop tanpa memanggil `wait()`:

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

**Gejala yang Teramati:**  
Kueri tabel proses:

```bash
ps aux | grep "[z]ombie_maker"
```

Output:
```
lux   12543  0.0  0.0   2488   964 pts/0  S    10:05   0:00 ./zombie_maker
lux   12544  0.0  0.0      0     0 pts/0  Z    10:05   0:00 [zombie_maker] <defunct>
```
Proses anak berada dalam status `Z` (`<defunct>`). Mencoba membunuh zombie dengan `kill -9 12544` tidak memberikan efek apa pun!

**Prosedur Diagnostik:**  
1. Pahami mengapa `kill -9` gagal: Zombie sebenarnya sudah mati. Anda tidak dapat membunuh sesuatu yang sudah berakhir. Ia hanya ada sebagai entri dalam tabel proses kernel yang menunggu induknya mengambil status keluarnya.
2. Identifikasi PID induk:
   ```bash
   ps -o pid,ppid,state,cmd -p 12544
   ```
   Output mengonfirmasi `PPID` adalah `12543`.

**Solusi:**  
Bunuh proses **induk** (parent):

```bash
kill -15 12543
```

Ketika proses induk mati, kernel mengadopsi anak-anak dan zombie yang tersisa ke `PID 1` (`systemd`). Systemd secara otomatis memanggil `waitpid()` untuk membersihkan dan menghapus zombie seketika. Verifikasi:

```bash
ps aux | grep "[z]ombie_maker"
```
Kedua proses telah lenyap.

---

### Skenario Kegagalan 2: Kehabisan File Descriptor (Too many open files)

**Kesalahan yang Disuntikkan:**  
Skrip uji berjalan di bawah batas deskriptor yang dibatasi secara artifisial dan membuka file dalam perulangan tanpa pernah menutupnya:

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

**Gejala yang Teramati:**  
Periksa berapa banyak deskriptor yang saat ini ditahan oleh proses yang bocor:

```bash
ls -1 /proc/$LEAK_PID/fd | wc -l
```

Output menunjukkan lebih dari 1024 deskriptor terbuka. Jika pengguna yang tidak memiliki hak istimewa mencapai batas `nofile` yang dikonfigurasi, setiap pemanggilan `open()`, `socket()`, atau `accept()` berikutnya mengembalikan `-1 EMFILE (Too many open files)`.

**Prosedur Diagnostik:**  
1. Identifikasi proses yang bocor menggunakan `lsof`:
   ```bash
   lsof -p $LEAK_PID | head -n 10
   ```
2. Periksa batas deskriptor efektif proses langsung dari kernel:
   ```bash
   cat /proc/$LEAK_PID/limits | grep "Max open files"
   ```

**Solusi:**  
1. Hentikan proses yang bermasalah:
   ```bash
   kill -9 $LEAK_PID
   ```
2. Dalam aplikasi produksi, pastikan semua handle file dan socket jaringan dibungkus dalam context manager (pernyataan `with` di Python, `try-with-resources` di Java, atau eksplisit `defer close()` di Go).
3. Jika server lalu lintas tinggi yang sah memerlukan lebih banyak deskriptor, naikkan batas dalam `/etc/security/limits.d/99-sysops.conf` dan restart layanan.

---

## 9. Tantangan Penguasaan Praktis & Kriteria Penerimaan

Tulis skrip pemantauan daemon sistem `/usr/local/bin/proc-watchdog.sh` yang mendeteksi proses yang lepas kendali:

1. **Persyaratan:**
   - Pindai setiap proses non-root yang mengonsumsi lebih dari 50% CPU atau menahan lebih dari 500 file descriptor terbuka.
   - Jika terdeteksi, tangkap sampel `strace` dari 100 system call ke `/var/log/watchdog-alert-<PID>.log`.
   - Kirim `SIGTERM` (sinyal 15) untuk memberikan kesempatan proses melakukan pembersihan secara baik-baik.
   - Jika proses masih berjalan setelah 5 detik, kirim `SIGKILL` (sinyal 9).
   - Catat semua tindakan ke `/var/log/proc-watchdog.log`.

### Implementasi Skrip Uji

```bash
sudo nano /usr/local/bin/proc-watchdog.sh
```

Masukkan skrip berikut ke dalam file:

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

Buat skrip dapat dieksekusi:

```bash
sudo chmod 750 /usr/local/bin/proc-watchdog.sh
```

Jalankan dan verifikasi kode keluar:

```bash
sudo /usr/local/bin/proc-watchdog.sh && echo "Watchdog exit status: $?"
cat /var/log/proc-watchdog.log
```

Output yang diharapkan:
```
Watchdog exit status: 0
[Mon Nov 30 ...] Watchdog scan started...
[Mon Nov 30 ...] Watchdog scan completed.
```
