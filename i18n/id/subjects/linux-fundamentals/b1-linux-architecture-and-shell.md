---
i18n:
  source: subjects/linux-fundamentals/b1-linux-architecture-and-shell.md
  source_hash: 4a801e36610d
  status: translated
---

# B1: Arsitektur Linux, Hierarki Sistem File, dan Internal Shell

> **Status Modul:** `Published` | **Domain:** B — Dasar-Dasar Linux dan Internal Kernel | **Prasyarat:** Domain A (Dasar Komputasi & OS)

---

## 1. Pendahuluan dan Definisi Masalah

Komputer serba guna modern harus melipatgandakan perangkat keras fisik yang terbatas—CPU, RAM yang mudah menguap, penyimpanan blok, dan antarmuka jaringan—di ratusan program yang berjalan bersamaan dan saling tidak dapat dipercaya sambil menyediakan pemrograman portabel dan antarmuka operator yang stabil. Tanpa kernel sistem operasi yang menerapkan batasan hak istimewa yang didukung perangkat keras, bug aplikasi atau instruksi berbahaya apa pun dapat menimpa memori kernel, merusak blok disk, atau memonopoli inti CPU. Sebaliknya, tanpa lingkungan ruang pengguna dan penerjemah perintah yang terstruktur dengan baik, operator dan pipeline otomatisasi tidak akan memiliki mekanisme yang dapat disusun untuk memeriksa status, mengatur proses, atau mengelola konfigurasi.

Linux memecahkan masalah ganda ini melalui **kernel monolitik namun modular** yang dipasangkan dengan **ruang pengguna yang sesuai dengan POSIX** (terutama GNU Coreutils dan Bourne-Again Shell, `bash`). Kernel melakukan arbitrasi terhadap semua akses perangkat keras di ring istimewa 0 (pada x86_64) atau EL1 (pada ARM64), mengekspos ABI **panggilan sistem (syscall) sempit** ke proses ruang pengguna tanpa hak istimewa yang berjalan di ring 3/EL0. Alat dan shell ruang pengguna menerjemahkan niat manusia dan skrip otomatisasi ke dalam urutan syscall `fork()`/`clone()`, `execve()`, `openat()`, `read()`, `write()`, dan `wait4()`.

### Mengapa Masalah Ini Ada dan Rekayasa Trade-off

| Arsitektur | Mekanisme | Pengorbanan Rekayasa |
| :--- | :--- | :--- |
| **Linux (Modul Monolitik + Dapat Dimuat)** | Subsistem kernel (VFS, penjadwal, tumpukan jaringan, driver) berbagi ruang alamat ring 0; driver memuat secara dinamis sebagai modul `.ko`. | **Kelebihan:** Jalur data dalam kernel yang cepat (tidak ada overhead IPC antara VFS dan driver blok). **Kekurangan:** Bug pada driver ring 0 dapat membuat panik seluruh kernel. |
| **Mikrokernel (MINIX 3, seL4, QNX)** | Hanya IPC minimal, penjadwalan, dan primitif ruang alamat yang berjalan di ring 0; sistem file dan driver dijalankan sebagai server ruang pengguna yang tidak memiliki hak istimewa. | **Kelebihan:** Basis Komputasi Tepercaya Kecil (TCB); kerusakan driver tidak menyebabkan kerusakan pada kernel. **Kekurangan:** Peralihan konteks yang sering terjadi dan overhead penyusunan IPC pada beban kerja I/O yang berat. |
| **Firmware Unikernel / Bare-Metal** | Aplikasi dan perpustakaan minimal OS dikompilasi menjadi satu gambar ring 0. | **Kelebihan:** Latensi sangat rendah dan permukaan serangan minimal. **Kekurangan:** Tidak ada isolasi multi-proses, tidak ada shell interaktif, tidak ada inspeksi waktu proses dinamis. |
| **Windows NT / Unix Kepemilikan** | Kernel hibrid dengan API asli Win32/NT, namespace huruf drive (`C:\`), Registri biner, dan shell pipa objek (PowerShell). | **Kelebihan:** Alur objek yang kaya akan tipe. **Kekurangan:** Kurang seragam di seluruh perangkat heterogen dibandingkan aliran byte POSIX dan pohon VFS berakar tunggal. |

---

## 2. Sejarah dan Silsilah Teknologi

### Pemberontakan di Atas PDP-7: Lahirnya Unix
Pada pertengahan tahun 1960-an, MIT, General Electric, dan AT&T Bell Laboratories menggabungkan kekuatan dalam proyek kolosal bernama **Multics** (Multiplexed Information and Computing Service). Multics berambisi membangun utilitas komputasi publik raksasa—sistem bersama yang dapat diakses oleh ribuan terminal jarak jauh layaknya saluran telepon umum. Namun pada tahun 1969, Multics runtuh di bawah beban birokrasinya sendiri, kompleksitas yang mencekik, dan kinerja yang sangat lamban. Melihat proyek mengalami kebuntuan, manajemen Bell Labs memutuskan untuk menarik diri.

Dua ilmuwan komputer yang telah mencurahkan waktu bertahun-tahun untuk Multics—**Ken Thompson** dan **Dennis Ritchie**—kehilangan lingkungan pengembangan interaktif mereka. Menolak untuk kembali ke zaman kegelapan di mana pemrogram harus menyerahkan tumpukan kartu plong (*punch cards*) fisik ke komputer mainframe batch, Thompson menemukan sebuah minikomputer Digital Equipment Corporation (DEC) PDP-7 yang teronggok tak terpakai di sudut laboratorium Bell Labs. PDP-7 tersebut sangat kecil: ia hanya memiliki memori inti magnetik 18-bit sebesar 8 kilobita.

Di saat Multics mencoba melakukan segalanya di dalam satu sistem monolitik raksasa yang rumit, Thompson dan Ritchie memilih jalan sebaliknya: kesederhanaan, modularitas, dan keanggunan. Mereka merancang sistem operasi kompak yang dibangun di atas dua gagasan radikal:
1. **Semuanya adalah aliran bita**: Baik saat membaca pita magnetik, sektor diska, papan ketik, atau printer teletype, program menggunakan antarmuka I/O yang sama persis.
2. **Perkakas kecil yang tajam**: Tulislah program-program individual yang menyelesaikan satu tugas dengan sangat baik, dan biarkan mereka saling berbicara melalui aliran bita.

Brian Kernighan menjuluki ciptaan mereka sebagai **UNICS** (Uniplexed Information and Computing Service)—sebuah lelucon pelesetan atas kesederhanaan sistem satu-pengguna mereka dibandingkan ambisi multi-prosesor Multics yang membengkak. Tak lama kemudian, ejaannya disederhanakan menjadi **UNIX**.

Pada tahun 1972, demi membebaskan Unix dari belenggu perangkat keras PDP-7, Dennis Ritchie menciptakan **bahasa pemrograman C** pada mesin PDP-11 yang lebih baru. Pada tahun 1973, Thompson dan Ritchie menulis ulang kernel Unix dalam bahasa C. Ini adalah tindakan pembangkangan terhadap dogma industri saat itu: kebijaksanaan konvensional meyakini bahwa sistem operasi wajib ditulis dalam bahasa assembly spesifik-mesin demi mengejar kecepatan. Dengan menulis kernel dalam bahasa C, Unix menjelma menjadi sistem operasi pertama di dunia yang benar-benar portabel.

### Dari Unix ke GNU, POSIX, dan Linux
Ketika AT&T mulai mengomersialisasikan Unix secara agresif pada dekade 1980-an, dua gerakan besar bangkit untuk menjaga kebebasan dan portabilitas komputasi:
- Pada tahun 1983, **Richard Stallman** mendirikan **Proyek GNU** untuk membangun sistem operasi yang sepenuhnya bebas dan kompatibel dengan Unix. Sepanjang dekade tersebut, GNU melahirkan perkakas-perkakas fondasi: kompilator `gcc`, pustaka C `glibc`, rangkaian utilitas `coreutils`, dan pada tahun 1989, Brian Fox menulis Bourne-Again Shell (`bash`) sebagai pengganti bebas untuk shell klasik karya Stephen Bourne (`sh`).
- Untuk mencegah para vendor Unix terpecah menjadi dialek-dialek yang saling bertabrakan, IEEE pada tahun 1988 merumuskan standar **POSIX** (Portable Operating System Interface, IEEE Std 1003.1). POSIX menstandardisasi API pustaka C, panggilan sistem (*syscall*), tata bahasa shell, serta opsi-opsi utilitas inti agar perangkat lunak dapat dikompilasi dan dijalankan tanpa modifikasi di sistem mana pun yang patuh standar.
- Pada tahun 1991, mahasiswa ilmu komputer asal Finlandia bernama **Linus Torvalds** merilis kernel monolitik bebas untuk prosesor Intel 80386. Memadukan kernel Torvalds dengan ruang pengguna (*userland*) GNU melahirkan sistem operasi utuh yang kita kenal sebagai GNU/Linux.

### Tata Bahasa Arsitektur Sistem Operasi
Dari silsilah yang kaya ini, Linux modern mewarisi kosakata operasional yang tidak ambigu:
- **Kernel Space** vs. **Userspace**: Penegakan cincin hak istimewa di tingkat perangkat keras silikon. Kernel beroperasi di Ring 0 yang berhak penuh, mengendalikan DRAM fisik, tabel halaman memori, dan interupsi perangkat keras. Aplikasi berjalan di Ring 3 tanpa hak istimewa, terisolasi dari perangkat keras langsung dan saling terisolasi satu sama lain.
- **ABI** (Application Binary Interface): Kontrak mesin tingkat rendah yang mengatur register CPU, konvensi pemanggilan fungsi, penjajaran tumpukan (*stack alignment*), dan nomor syscall yang memungkinkan biner terkompilasi berbicara langsung dengan kernel Linux.
- **GNU Coreutils**: Rangkaian utilitas pekerja keras standar yang menyediakan perintah-perintah fondasi: `ls`, `cp`, `mv`, `rm`, `stat`, `chmod`, `cat`.
- **FHS** (Filesystem Hierarchy Standard): Kesepakatan struktural yang menstandardisasi direktori tingkat atas di seluruh distribusi Linux: `/etc`, `/var`, `/usr`, `/opt`, `/run`.
- **Perintah Builtin vs. Biner Eksternal**: Perbedaan arsitektur yang sangat krusial dalam operasi shell. Biner eksternal (seperti `/usr/bin/ls`) mewajibkan shell memanggil `fork()` dan `execve()`, melahirkan proses anak baru. Perintah **Builtin** shell (seperti `cd`, `export`, `echo`, `exec`, `exit`) dieksekusi langsung di dalam memori proses shell yang sedang berjalan tanpa menciptakan proses anak. Jika `cd` adalah biner eksternal terpisah, perubahan direktori kerjanya akan lenyap seketika begitu proses anaknya selesai!
- **Exit Status**: Mata uang komunikasi fundamental dari penyelesaian sebuah proses. Ketika sebuah proses berakhir, ia mengembalikan bilangan bulat 8-bit tanpa tanda (`0` hingga `255`) kepada induknya melalui `wait4()` atau `waitid()`. Dalam tradisi Unix, angka `0` memproklamasikan keberhasilan mutlak, sementara nilai bukan nol (`1`–`255`) menandakan kode kesalahan atau penghentian abnormal.

---

## 3. Dasar-dasar

### 3.1 Filosofi Linux (Dari Masalah ke Mekanisme)

**Masalah:** Bagaimana Anda membiarkan ribuan alat independen bekerja sama tanpa menulis kode integrasi khusus untuk setiap pasangan program?

**Model Mental:** Anggaplah program Linux sebagai perlengkapan pipa Unix yang dihubungkan dengan pipa standar yang membawa aliran byte mentah, beroperasi di dalam satu pohon direktori terpadu, dan dikonfigurasikan dengan file teks biasa.

1. **Ruang Nama Berakar Tunggal:** Tidak seperti huruf drive Windows (`C:\`, `D:\`), Linux memasang semua disk lokal, jaringan bersama, dan sistem file kernel virtual ke dalam satu pohon yang di-root di `/`. Aplikasi yang membuka `/var/log/app.log` tidak peduli apakah `/var/log` ada di partisi root NVMe, volume XFS terpisah, atau pemasangan NFS.
2. **Aliran Teks sebagai Antarmuka Universal:** Setiap proses dimulai dengan tiga deskriptor file standar: `0` (`stdin`), `1` (`stdout`), dan `2` (`stderr`). Utilitas membaca byte dari `fd 0`, menulis hasil ke `fd 1`, dan memancarkan diagnostik ke `fd 2`. Karena `stderr` terpisah dari `stdout`, Anda dapat menyalurkan `cmd1 | cmd2` tanpa pesan kesalahan yang merusak aliran data.
   - *Contoh minimal:* `cut -d: -f1 /etc/passwd | sort | head -n 5` menyusun tiga utilitas yang tidak terkait ke dalam saluran kueri.
   - *Mode kegagalan:* Parsing keluaran berformat manusia (seperti `ls -l`) dalam skrip terhenti ketika nama file mengandung spasi atau baris baru. Lebih memilih keluaran terstruktur (`stat -c`, `find -print0`) saat mengotomatisasi.
3. **Konfigurasi dalam Teks Biasa:** Status dan kebijakan sistem berada dalam file yang dapat dibaca manusia di bawah `/etc`, bukan dalam registri biner buram. Operator dapat melakukan diff, kontrol versi (`git`), dan membuat template dengan alat teks standar.
4. **Pemisahan Mekanisme dan Kebijakan:** Kernel menyediakan **mekanisme** (syscall, namespace, bit izin); distribusi ruang pengguna dan administrator menentukan **kebijakan** (unit init, profil shell, tata letak paket).

### 3.2 Batas Kernel vs. Ruang Pengguna

**Masalah:** Jika program userspace dapat langsung membaca sektor disk atau menulis ke register perangkat keras, bug apa pun akan merusak seluruh mesin. Namun program terus-menerus perlu membaca file dan mengalokasikan memori.

**Mekanisme:** Setiap program ruang pengguna—dari `bash` hingga `nginx`—terhubung dengan pustaka standar C (`glibc` di Debian/RHEL, `musl` di Alpine). Ketika sebuah program memanggil `open("/etc/passwd", O_RDONLY)`:
1. `glibc` menempatkan nomor syscall (`__NR_openat` pada x86_64) ke dalam `rax` dan argumen (`AT_FDCWD`, penunjuk ke `"/etc/passwd"`, `O_RDONLY`, `0`) ke dalam `rdi`, `rsi`, `rdx`, `r10`.
2. CPU mengeksekusi instruksi `syscall`, yang mengalihkan hak istimewa perangkat keras dari dering 3 ke dering 0 dan melompat ke pengendali `entry_SYSCALL_64` kernel.
3. Kernel memvalidasi bahwa penunjuk ruang pengguna sebenarnya ada di ruang alamat virtual proses, memeriksa izin DAC/MAC, melakukan pencarian VFS, mengalokasikan deskriptor file di `files_struct` proses, dan mengembalikan bilangan bulat FD (atau `-errno`, misalnya, `-ENOENT` / `-EACCES`) melalui `sysretq`.

**Pengorbanan Rekayasa (Syscall Overhead & Buffering):** Melintasi batas ring 3 ↔ ring 0 akan membebani siklus CPU (terutama dengan mitigasi Spectre/Meltdown yang diaktifkan). Memanggil `write(fd, &byte, 1)` satu juta kali akan menghasilkan satu juta syscall; `glibc` `stdio` (`fwrite`, `printf`) melakukan buffering 4 KiB–8 KiB di ruang pengguna sebelum mengeluarkan syscall `write()` tunggal.

### 3.3 Standar Hirarki Sistem File (FHS 3.0) dan UsrMerge

**Masalah:** Secara historis, sistem UNIX membagi biner antara `/bin` (diperlukan dalam mode pengguna tunggal sebelum `/usr` dipasang) dan `/usr/bin` (wilayah pengguna lainnya). Saat ini, `initramfs` memasang `/` dan `/usr` sebelum PID 1 dimulai, sehingga pemisahan tersebut menjadi usang dan rawan kesalahan (skrip hardcoding `/bin/python` vs `/usr/bin/python`).

**Mekanisme:** Distribusi modern (Debian 12+, Ubuntu 22.04+, RHEL 8/9, Rocky/AlmaLinux 8/9) menerapkan **UsrMerge**, dengan `/bin`, `/sbin`, `/lib`, dan `/lib64` adalah tautan simbolis yang mengarah ke `/usr/bin`, `/usr/sbin`, `/usr/lib`, dan `/usr/lib64`.

| Direktori | Tujuan & Siklus Hidup | Karakteristik Mount / Persistensi |
| :--- | :--- | :--- |
| **`/`** | Akar hierarki VFS; harus berisi semua yang diperlukan untuk mem-boot dan memasang sistem file lain. | Blok persisten/penyimpanan NVMe. |
| **`/etc`** | Konfigurasi sistem statis khusus host (file teks biasa, symlink). Tidak ada biner khusus arsitektur. | Gigih; dicadangkan dan dikelola oleh manajemen konfigurasi. |
| **`/usr`** | Userland OS yang dapat dibagikan dan hanya dapat dibaca: biner (`/usr/bin`), biner admin (`/usr/sbin`), perpustakaan (`/usr/lib`), dokumen (`/usr/share`), build lokal (`/usr/local`). | Gigih; dapat dipasang hanya-baca (`ro`) pada peralatan yang diperkeras. |
| **`/var`** | Data variabel diubah selama operasi normal: log (`/var/log`), cache paket (`/var/cache`), spool (`/var/spool`), database (`/var/lib`). | Gigih; sering ditempatkan pada partisi/LV terpisah sehingga runaway log tidak dapat mengisi `/`. |
| **`/opt`** | Paket aplikasi pihak ketiga tambahan yang diinstal di luar pohon paket distro (mis., `/opt/vendor/app`). | Gigih. |
| **`/run`** | Status runtime yang mudah menguap sejak boot terakhir: file PID, soket domain UNIX, status runtime systemd, file kunci. Menggantikan `/var/run` lama. | **`tmpfs` (didukung RAM)**; dibersihkan secara otomatis pada setiap reboot. |
| **`/tmp`** | File sementara yang dibuat oleh aplikasi dan pengguna (sticky bit `1777`). | Didukung disk atau `tmpfs` (`tmpfs` default di Fedora/RHEL 10/systemd-default; disk di Debian kecuali `tmp.mount` diaktifkan). |
| **`/boot`** | Konfigurasi bootloader (`/boot/grub`), image kernel Linux (`vmlinuz-*`), image `initramfs`. | Gigih; sering kali merupakan partisi `ext4`/`xfs` (dan `/boot/efi` `vfat`) yang terpisah. |

### 3.4 Keluarga Distribusi Linux

| Dimensi | Debian / Ubuntu (`dpkg` / `apt`) | RHEL / Rocky / AlmaLinux (`rpm` / `dnf`) |
| :--- | :--- | :--- |
| **Model Rilis** | Debian Stable (siklus 2 tahun, konservatif); Ubuntu LTS (siklus 2 tahun, dukungan standar 5 tahun). | RHEL/klon (siklus utama 3 tahun, siklus hidup 10 tahun dengan stabilitas ABI). |
| **Format & Manajer Paket** | Arsip `.deb`; `dpkg` tingkat rendah, `apt` / `apt-get` tingkat tinggi. | Arsip `.rpm`; `rpm` tingkat rendah, `dnf` tingkat tinggi (sebelumnya `yum`). |
| **Aktivasi Layanan saat Instal** | Paket biasanya **aktifkan otomatis dan mulai** layanan segera setelah instalasi (penggantian `policy-rc.d`). | Paket menginstal file unit **dinonaktifkan** secara default; administrator harus secara eksplisit menjalankan `systemctl enable --now`. |
| **Bawaan `/bin/sh`** | **`dash`** (hanya POSIX, memori minimal, startup skrip cepat). | **`bash`** (berjalan dalam mode POSIX saat dipanggil sebagai `sh`). |
| **Kontrol Akses Wajib** | **AppArmor** diaktifkan secara default (berbasis nama jalur). | **SELinux** dalam mode `enforcing` secara default (berbasis label inode). |
| **Grup Admin (`sudo`)** | Grup `sudo`. | Grup `wheel`. |

**Pengorbanan Teknik (`/bin/sh`):** Debian memilih `dash` untuk `/bin/sh` karena skrip booting berjalan ~2–3x lebih cepat dibandingkan dengan `bash`. Imbalannya adalah skrip dengan `#!/bin/sh` menggunakan Bashisms (`[[ ... ]]`, `source`, array) berhasil di RHEL dan crash dengan kesalahan sintaksis di Debian/Ubuntu.

---

## 4. Arsitektur

```mermaid
flowchart TB
    subgraph Userspace["Userspace (Ring 3 / EL0)"]
        CLI["Interactive Terminal / Script"]
        BASH["GNU Bash (Parser, Expander, Job Control)"]
        CORE["GNU Coreutils (ls, stat, cp, ...)"]
        GLIBC["C Standard Library (glibc)"]
        CLI --> BASH
        BASH -->|"fork + execve"| CORE
        BASH -->|"builtins / syscalls"| GLIBC
        CORE --> GLIBC
    end

    subgraph Kernel["Linux Kernel (Ring 0 / EL1)"]
        SYSCALL["Syscall Dispatcher (entry_SYSCALL_64)"]
        VFS["Virtual File System (VFS)"]
        PROC["Process & Scheduler (CFS/EEVDF)"]
        MM["Memory Manager (Virtual Memory / Page Cache)"]
        DRV["Device Drivers & Block/Net Subsystems"]
        GLIBC -->|"syscall instruction"| SYSCALL
        SYSCALL --> VFS
        SYSCALL --> PROC
        SYSCALL --> MM
        VFS --> DRV
    end

    HW["Physical Hardware (CPU, RAM, NVMe, NIC)"]
    DRV --> HW
```


### Arsitektur Eksekusi Shell: Empat Mode Shell

Saat Anda memulai `bash`, perilakunya berubah secara dramatis sepanjang dua sumbu independen: **Interaktif vs. Non-Interaktif** dan **Login vs. Non-Login**.

1. **Interaktif vs. Non-Interaktif:** Shell interaktif membaca dari terminal (`isatty(0) == 1` atau `-i`), mengaktifkan pengeditan baris `readline`, kontrol pekerjaan (`set -m`), dan perluasan alias. Shell non-interaktif (mis., `bash script.sh`) menonaktifkan kontrol pekerjaan dan alias secara default sehingga skrip berperilaku deterministik.
2. **Login vs. Non-Login:** Shell login dipanggil dengan tanda hubung di depan di `argv[0]` (misalnya, `-bash` di `ps -ef`, ditetapkan oleh `sshd` atau `login`) atau dengan `--login` (`-l`). Ini menginisialisasi lingkungan sesi dengan membaca `/etc/profile` dan profil login pengguna. Subkulit interaktif yang muncul di dalam emulator terminal atau dengan mengetikkan `bash` adalah **non-login interaktif** dan sebagai gantinya membaca `~/.bashrc`.

---

## 5. Mekanisme Internal

### 5.1 Urutan Parsing Baris Perintah Bash

**Masalah:** Mengapa `N=3; echo {1..$N}` mencetak `{1..3}` secara harfiah, bukan `1 2 3`, sementara `f="my file.txt"; ls $f` gagal mencari dua file terpisah `my` dan `file.txt`?

**Model Mental:** Bash tidak mengevaluasi baris perintah sekaligus. Ini mendorong teks mentah melalui **jalur perakitan 12 tahap** yang ketat dan satu arah**. Setelah suatu tahap selesai, Bash tidak pernah kembali ke tahap sebelumnya (kecuali Anda secara eksplisit memaksa evaluasi ulang dengan `eval`, yang berbahaya).

```
Raw Input Line
  │
  ▼
1. Tokenization & Quoting Removal Planning
   - Splits input on metacharacters (space, tab, |, &, ;, (, ), <, >)
   - Identifies reserved words (if, while, case) and operators
   - Respects single quotes '...' (literal), double quotes "..." (allows $, `, \), and backslash \
  │
  ▼
2. Alias Expansion (interactive shells by default)
   - First word of simple command checked against alias table
  │
  ▼
3. Brace Expansion          {a,b} -> a b ; {1..3} -> 1 2 3
  │
  ▼
4. Tilde Expansion          ~ -> $HOME ; ~user -> /home/user
  │
  ▼
5. Parameter & Variable Expansion   $VAR, ${VAR:-default}
  │
  ▼
6. Command Substitution     $(cmd) or `cmd` (runs in subshell, strips trailing newlines)
  │
  ▼
7. Arithmetic Expansion     $((1 + 2))
  │
  ▼
8. Word Splitting           Splits unquoted results of steps 5, 6, 7 using $IFS
  │                         (Note: spaces inside "..." are NOT split!)
  ▼
9. Pathname Expansion (Globbing)    *, ?, [...] matched against filesystem
  │
  ▼
10. Quote Removal           Strips unescaped ', ", \ delimiters
  │
  ▼
11. Redirection Setup       Opens files/pipes for <, >, >>, 2>&1 (in child process)
  │
  ▼
12. Command Execution
    - Special builtin / Shell function / Regular builtin / Hash table / $PATH lookup
    - External binary: fork() -> dup2() redirections -> execve(path, argv, envp)
```


#### Dekonstruksi Dua Perangkap Klasik

1. **Perangkap 1 (`N=3; echo {1..$N}`):**
   - Pada **Langkah 3 (Ekspansi Brace)**, `$N` *belum* diperluas. Bash melihat `{1..$N}`, yang bukan merupakan rentang bilangan bulat yang valid, sehingga `{1..$N}` tidak tersentuh.
   - Pada **Langkah 5 (Ekspansi Variabel)**, `$N` berkembang menjadi `3`, menghasilkan `{1..3}`. Bash *tidak* mengulang kembali ke Langkah 3!
   - *Perbaikan:* Gunakan `seq 1 "$N"` atau loop gaya C `for ((i=1; i<=N; i++)); do ...`.
2. **Perangkap 2 (`f="my *.txt"; ls $f` vs `ls "$f"`):**
   - **`$f` tanpa tanda kutip:** Langkah 5 menggantikan `$f` dengan `my *.txt`. Langkah 8 (Pemisahan Kata) membagi spasi (`$IFS`) menjadi dua kata: `my` dan `*.txt`. Langkah 9 (Globbing) memperluas `*.txt` terhadap direktori saat ini!
   - **`"$f"` yang dikutip ganda:** Langkah 5 menggantikan `$f` di dalam tanda kutip. Langkah 8 dan 9 **lewati** string yang dikutip. Langkah 10 menghapus pembatas `"`. `ls` menerima tepat satu argumen: `my *.txt`.

### 5.2 Variabel Lingkungan vs. Variabel Shell

- **Variabel shell** (`FOO=bar`) hanya ada di memori heap proses shell saat ini.
- **Variabel lingkungan yang diekspor** (`export FOO=bar`) disalin ke dalam array `char *envp[]` yang diteruskan ke `execve(pathname, argv, envp)` setiap kali shell bercabang dan menjalankan proses anak.
- **Mengapa `cd` dan `export` harus bawaan:** Jika `/usr/bin/cd` adalah biner eksternal, `bash` akan menjadi `fork()` anak, anak tersebut akan memanggil `chdir("/tmp")` pada *miliknya* `task_struct`, lalu keluar—meninggalkan induknya direktori kerja shell sama sekali tidak berubah.
- **Memeriksa lingkungan proses langsung:** Setiap proses yang berjalan memperlihatkan lingkungan awalnya di `/proc/<PID>/environ` (dibatasi null-byte `\0`; periksa dengan `tr '\0' '\n' < /proc/<PID>/environ`).

### 5.3 Kode Keluar dan Penghentian Sinyal

Ketika suatu proses dihentikan melalui `exit(status)` atau dimatikan oleh sinyal, kernel menyimpan status tunggu 16-bit di `task_struct` hingga induknya memanggil `wait4()`. Bash menerjemahkan ini menjadi `$?` (`0`–`255`):

- **`0`**: Sukses.
- **`1`–`125`**: Kegagalan khusus perintah (kesalahan umum `1`, `2` penyalahgunaan bawaan shell/kesalahan sintaksis CLI).
- **`126`**: Perintah ditemukan di `$PATH`, tetapi tidak dapat dieksekusi (`EACCES` atau `ENOEXEC`).
- **`127`**: Perintah tidak ditemukan (`ENOENT`).
- **`128 + N`**: Proses dihentikan oleh sinyal `N` (misalnya, `130` = `128 + 2` untuk `SIGINT`/Ctrl+C; `137` = `128 + 9` untuk `SIGKILL`; `143` = `128 + 15` untuk `SIGTERM`).

**Status Keluar Saluran:** Secara default, `cmd1 | cmd2` mengembalikan kode keluar `cmd2` saja—menutupi kerusakan di `cmd1`. Mengaktifkan `set -o pipefail` membuat alur mengembalikan status keluar dari perintah gagal paling kanan, dan `${PIPESTATUS[@]}` mempertahankan kode keluar setiap tahap sebagai array.

---

## 6. Ketergantungan

CLI Linux yang berfungsi dan lingkungan ruang pengguna bergantung pada:
1. **Kernel Linux (`vmlinuz`)**: Menyediakan `execve`, `fork`/`clone`, `pipe2`, `openat`, `statx`, dan namespace pemasangan VFS.
2. **Dynamic Linker & C Library (`ld-linux-x86-64.so.2`, `libc.so.6` dari `glibc`)**: Biner yang ditautkan secara dinamis (`bash`, `ls`, `stat`) gagal dengan `ENOENT` dari `execve` jika penerjemah ELF (`PT_INTERP`) tidak ada—meskipun binernya sendiri ada!
3. **Paket GNU `coreutils` & `bash`**: Menyediakan utilitas POSIX dan penerjemah interaktif/skrip default.
4. **Terminal Database (`ncurses-base` / `terminfo`)**: Diperlukan untuk kontrol kursor `TERM=xterm-256color`, `clear`, dan pengeditan baris `readline`.
5. **Data Lokal (`locales` / `glibc-langpack-en`)**: Mengatur urutan pengurutan (`LC_COLLATE`), pengkodean karakter (`UTF-8`), dan terjemahan pesan kesalahan.

---

## 7. Antarmuka Baris Perintah

### 7.0 Ringkasan Referensi Cepat 13 Dimensi

| Dimensi | `bash` | `ls` | `stat` |
| :--- | :--- | :--- | :--- |
| **1. Identitas Biner** | `/usr/bin/bash` (`/bin/bash`); pkg `bash` | `/usr/bin/ls`; pkg `coreutils` | `/usr/bin/stat`; pkg `coreutils` |
| **2. Tujuan** | Penerjemah & skrip perintah superset POSIX | Daftar entri direktori & metadata dasar | Tampilkan metadata inode yang tepat (`statx`) atau FS (`statfs`) |
| **3. Sintaks** | `bash [options] [cmd_string \| file] [arg...]` | `ls [OPTION]... [FILE]...` | `stat [OPTION]... FILE...` |
| **4. Opsi Utama** | `-c`, `-l`, `-i`, `-x`, `-e`, `-u`, `-o pipefail` | `-l`, `-a`/`-A`, `-i`, `-d`, `-h`, `-t`, `-Z` | `-L` (deref), `-f` (FS), `-c FORMAT`, `--printf` |
| **5. Masukan** | TTY, file skrip, `stdin`, env vars (`PATH`, `IFS`) | Argumen jalur (`.` default), `LS_COLORS` | Argumen jalur (tanpa `stdin` tanpa `xargs`) |
| **6. Keluaran** | `stdout` (perintah); `stderr` (kesalahan, jejak `-x`) | Kolom/baris diformat menjadi `stdout` | Metadata multi-baris atau string yang diformat ke `stdout` |
| **7. Efek Samping** | Forks anak-anak, bermutasi `cwd`/FDs, menulis sejarah | Tidak ada (hanya baca) | Tidak ada (hanya baca) |
| **8. Izin** | Memanggil UID/GID; mengabaikan `BASH_ENV` jika `euid != uid` | `r` di direktori untuk mencantumkan nama; `x` pada direktori untuk `-l` | `x` pada semua direktori leluhur (`r` pada target tidak diperlukan) |
| **9. Kode Keluar** | Status cmd terakhir; Sintaks `2`; Eksekutif `126`/`127` gagal | `0` Oke; `1` kecil; `2` serius | `0` Oke; Kesalahan `1` (`ENOENT`, `EACCES`) |
| **10. Verifikasi** | `echo "$BASH_VERSION"`, `echo $-`, `type -a` | `stat <file>`, `find -maxdepth 1 -ls` | `ls -li --full-time` |
| **11. Diagnosis Kesalahan** | `127` hilang; `126` tidak ada `+x`/`noexec`; `^M` CRLF | `?????????` = `r` tanpa `x` pada direktori induk | `Permission denied` = `x` hilang pada direktori leluhur |
| **12. Penemuan** | `help <builtin>`, `man bash`, `type <cmd>` | `ls --help`, `man 1 ls` | `stat --help`, `man 1 stat`, `man 2 statx` |
| **13. Catatan Distro** | `/bin/sh` adalah `dash` (Debian) vs `bash` (RHEL) | RHEL alias `ls --color=auto` secara default | Format GNU `-c` vs format BSD/macOS `-f` |

---

### 7.1 Pedagogi Perintah Utama: `bash`

#### A. Masalah & Motivasi
Operator dan jalur otomatisasi memerlukan penerjemah deterministik untuk menyusun utilitas, mengelola pekerjaan, mengalihkan deskriptor file, dan menerapkan penanganan kesalahan cepat—tanpa menulis dan mengompilasi program C untuk setiap tugas administratif.

#### B. Identitas Perintah
- **Biner:** `/usr/bin/bash` (disinkronkan dari `/bin/bash` melalui UsrMerge); paket `bash`.
- **Konteks eksekusi:** Berjalan sebagai proses ruang pengguna normal; mengimplementasikan ~60 bawaan (`cd`, `export`, `set`, `declare`, `type`, `exec`) secara internal.

#### C. Tata Bahasa Sintaksis

```text
bash [GNU long options] [short options] [-c command_string [command_name [arg ...]] | script_file [arg ...]]
```


#### D. Penjelasan Token demi Token dari Perintah Nyata
Pertimbangkan doa yang aman untuk produksi ini:

```bash
bash -euo pipefail -c 'stat -- "$1"' _ "/var/log/syslog"
```

- `bash`: Memanggil `/usr/bin/bash` melalui pencarian `$PATH`.
- `-euo pipefail`: Menggabungkan tiga tanda keselamatan:
  - `-e` (`errexit`): Segera keluar jika perintah sederhana keluar bukan nol.
  - `-u` (`nounset`): Perlakukan variabel yang tidak disetel sebagai kesalahan alih-alih memperluas ke `""`.
  - `-o pipefail`: Membuat saluran pipa mengembalikan kode keluar dari perintah gagal paling kanan.
- `-c`: Menginstruksikan `bash` untuk membaca perintah dari argumen string berikutnya, bukan `stdin` atau file.
- `'stat -- "$1"'`: String perintah dengan tanda kutip tunggal sehingga kulit *luar* tidak mengembang `$1` sebelum waktunya. Di dalam `bash` bagian dalam, `--` mengakhiri penguraian opsi dan `"$1"` dengan aman mengutip parameter posisi pertama.
- `_`: Ditugaskan ke `$0` (nama skrip/perintah yang digunakan dalam pesan kesalahan). *Perangkap:* Jika Anda menghilangkan `_`, `"/var/log/syslog"` menjadi `$0` dan `$1` kosong!
- `"/var/log/syslog"`: Ditugaskan ke `$1`.

#### E. Analisis Keputusan Rekayasa
- **Kapan menggunakan `bash` vs `/bin/sh` (`dash`):** Gunakan `#!/usr/bin/env bash` saat Anda membutuhkan array, `[[ ... ]]`, `set -o pipefail`, atau proses substitusi `<(...)`. Gunakan `#!/bin/sh` hanya ketika portabilitas POSIX yang ketat (misalnya, container Alpine/BusyBox minimal tanpa `bash`) diperlukan.
- **Builtin vs Eksternal:** Selalu lebih memilih Bash bawaan (`[[ ]]`, `${var##*/}`) dibandingkan fork eksternal (`[`, `basename`) di dalam loop.

#### F. Semantik Input/Output
- **Input:** Membaca perintah dari `script_file`, `-c string`, atau `stdin` (TTY atau pipa interaktif). Perilaku dimodulasi oleh `$PATH`, `$IFS`, `$BASH_ENV` (non-interaktif), dan `$PS4` (awalan `set -x`).
- **Output:** Output perintah menuju ke `stdout` (`fd 1`); kesalahan sintaksis, jejak `set -x`, dan pemberitahuan kontrol pekerjaan masuk ke `stderr` (`fd 2`).

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
$ bash -euo pipefail -c 'echo "shell=$0 arg1=$1"' my_runner "hello world"
shell=my_runner arg1=hello world
$ echo $?
0
```


#### H. Variasi & Contoh Kontra
- **Jejak debug:** `PS4='+${LINENO}: ' bash -x ./deploy.sh` mencetak setiap perintah setelah perluasan dengan nomor barisnya.
- **Contoh balasan (melupakan placeholder `$0` dengan `-c`):**
  ``` pesta
  $ bash -eu -c 'echo "$1"' "halo"
  bash: baris 1: $1: variabel tidak terikat # "halo" ditugaskan ke $0, membiarkan $1 tidak disetel!
  ```

#### I. Verifikasi & Pemecahan Masalah
- Centang opsi aktif: `echo $-` (misalnya, `himBHs` berarti interaktif, kontrol pekerjaan, ekspansi penahan, hashall).
- Periksa urutan resolusi perintah: `type -a ls` menunjukkan apakah ada alias atau fungsi yang membayangi `/usr/bin/ls`.
- Pemeriksaan sintaksis tanpa mengeksekusi: `bash -n script.sh`.

#### J. Penemuan & Transfer
- `help set` (dokumen bawaan—jauh lebih cepat daripada menelusuri `man bash`), `man 1 bash`, `info bash`.

---

### 7.2 Pedagogi Komando Utama: `stat`

#### A. Masalah & Motivasi
`ls -l` membulatkan ukuran file, memotong stempel waktu, mengaburkan target symlink vs. metadata target, dan memadukan format ramah manusia yang merusak skrip. Insinyur memerlukan alat yang memperlihatkan struktur inode `statx(2)` kernel dan metadata sistem file `statfs(2)` secara deterministik.

#### B. Identitas Perintah
- **Biner:** `/usr/bin/stat`; paket `coreutils` (GNU Coreutils).

#### C. Tata Bahasa Sintaksis

```text
stat [OPTION]... FILE...
```


#### D. Penjelasan Token demi Token dari Perintah Nyata

```bash
stat -L -c '%a %U:%G %i %F %n' /bin/sh
```

- `stat`: Memanggil `/usr/bin/stat`.
- `-L` (`--dereference`): Mengikuti tautan simbolis dan melaporkan metadata file *target*, bukan symlink itu sendiri (tanpa `-L`, `/bin/sh` melaporkan `symbolic link`).
- `-c '%a %U:%G %i %F %n'`: String format kustom yang dapat diurai mesin:
  - `%a`: Hak akses oktal (misalnya `755`).
  - `%U:%G`: Nama pengguna pemilik dan nama grup.
  - `%i`: Nomor inode.
  - `%F`: Jenis berkas (`regular file`, `directory`, `symbolic link`).
  - `%n`: Nama file.
- `/bin/sh`: Argumen jalur target.

#### E. Analisis Keputusan Rekayasa
- **Kapan menggunakan `stat` vs `ls -l`:** Selalu gunakan `stat -c` dalam skrip dan forensik insiden saat Anda memerlukan mode oktal, nomor inode, jumlah tautan (`%h`), atau stempel waktu nanodetik yang tepat (`%y`, `%z`). Gunakan `stat -f` untuk memeriksa ukuran blok sistem file dan inode gratis (`%c`, `%d`) pada titik pemasangan.

#### F. Semantik Input/Output
- **Input:** Satu atau lebih jalur file/direktori posisi (tidak membaca jalur dari `stdin` kecuali dipasangkan dengan `xargs`).
- **Output:** Tanpa `-c`, mencetak laporan manusia multi-baris (`Size`, `Blocks`, `IO Block`, `Device`, `Inode`, `Links`, `Access`, cap waktu `Uid`, `Gid`, `Access/Modify/Change/Birth`) hingga `stdout`. Kesalahan masuk ke `stderr`.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
$ stat -c '%a %U:%G %i %F %n' /bin/sh
777 root:root 12345 symbolic link /bin/sh
$ stat -L -c '%a %U:%G %i %F %n' /bin/sh
755 root:root 67890 regular file /bin/sh
```


#### H. Variasi & Contoh Kontra
- **Pemeriksaan sistem file:** `stat -f -c '%T %b %f %c %d' /var` menunjukkan tipe FS (`ext2/ext3` untuk ext4), total blok, blok bebas, total inode, dan inode gratis.
- **Contoh tandingan (perangkap BSD/macOS):** Di macOS/FreeBSD, `stat -f` menyetel *format string* dan `-c` tidak ada. Skrip lintas OS portabel harus mendeteksi OS atau menghindari `stat -c`.

#### I. Verifikasi & Pemecahan Masalah
- `stat: cannot statx '/dir/file': Permission denied` → Anda memiliki atau tidak memiliki izin `r`, tetapi tidak memiliki `x` (melintasi) di salah satu direktori leluhur. Verifikasi dengan `namei -l /dir/file`.
- Bandingkan `Modify` (`mtime` — data file diubah) vs `Change` (`ctime` — metadata/izin/tautan inode diubah).

#### J. Penemuan & Transfer
-`stat --help`, `man 1 stat`, `man 2 statx`, `info coreutils 'stat invocation'`.

---

## 8. Bahasa Konfigurasi: File Startup & Lingkungan Shell

### 8.1 Masalah & Model Mental

Saat pengguna masuk melalui SSH, membuka terminal GUI, atau menjalankan tugas cron, `bash` perlu mengetahui di mana menemukan binari (`$PATH`), perintah apa yang akan ditampilkan (`$PS1`), dan alias atau variabel lingkungan apa yang akan disetel. Karena konteks pemanggilan yang berbeda memiliki kebutuhan yang berbeda (misalnya, sesi `scp` non-interaktif akan rusak jika file startup mencetak `"Welcome!"` ke `stdout`), Bash membagi konfigurasi startup ke beberapa file berdasarkan apakah shellnya **login** atau **interaktif**.

### 8.2 Prioritas Startup & Alur Eksekusi

```mermaid
flowchart LR
    A["Login Shell (-bash / bash -l)"] --> B["/etc/profile"]
    B --> C["/etc/profile.d/*.sh"]
    C --> D{"First found in ~:"}
    D --> E["~/.bash_profile"]
    D --> F["~/.bash_login"]
    D --> G["~/.profile"]
    E -->|"usually sources"| H["~/.bashrc"]
    H -->|"usually sources"| I["/etc/bashrc or /etc/bash.bashrc"]

    J["Interactive Non-Login Shell (bash)"] --> H
```


- **Shell non-interaktif** (`bash script.sh`): Membaca **tidak ada** file di atas; hanya membaca file bernama `$BASH_ENV` jika disetel.
- **Prioritas:** File yang bersumber kemudian menimpa variabel yang ditetapkan sebelumnya. File pengguna (`~/.bashrc`) menggantikan file seluruh sistem (`/etc/profile`).

### 8.3 Tata Bahasa Tingkat Karakter & Tingkat Semantik

#### 1. File Startup Shell POSIX (`/etc/profile`, `/etc/profile.d/*.sh`, `~/.bashrc`, `~/.bash_profile`)
Diurai langsung oleh `bash` (atau `dash` untuk `/etc/profile` di beberapa pengelola login minimal—jadi `/etc/profile.d/*.sh` harus tetap menggunakan sintaks POSIX!).

```bash
# Character-level rules:
# 1. Comments: '#' starts a comment ONLY at the start of a word (after whitespace/newline).
# 2. Variable assignment: NAME=VALUE — NO spaces permitted around '='!
#    Wrong: PATH = "/opt/bin:$PATH"   -> Bash tries to run command 'PATH' with arg '='!
#    Right: export PATH="/opt/bin:${PATH}"
# 3. Quoting:
#    '...' -> literal (no $ expansion)
#    "..." -> expands $VAR and $(cmd), prevents word splitting
# 4. Idempotent PATH guard (prevents duplicate entries on nested login shells):
case ":${PATH}:" in
    *:"/opt/sea-tools/bin":*) ;;
    *) export PATH="/opt/sea-tools/bin:${PATH}" ;;
esac
```


- **Dekonstruksi `case ":${PATH}:" in *:"/opt/sea-tools/bin":*)`:**
  - Membungkus `${PATH}` dalam titik dua (`:${PATH}:`) memastikan bahwa direktori di awal atau akhir `$PATH` masih memiliki titik dua di kedua sisinya, mencegah kecocokan yang salah (misalnya, `/opt/sea-tools/bin2` cocok dengan `/opt/sea-tools/bin`).
  - `;;` mengakhiri cabang yang cocok (tidak ada operasi jika sudah ada).
  - `*)` adalah pengganti wildcard yang mengawali direktori dan `export`-nya.

#### 2. File Lingkungan PAM (`/etc/environment`)
Diurai oleh `pam_env.so` selama pengaturan sesi PAM—**TIDAK** oleh `bash`.

```text
# Character-level rules for /etc/environment:
# - Strictly KEY=VALUE or KEY="VALUE" (one per line).
# - NO 'export' keyword.
# - NO variable expansion ($PATH is treated as literal characters '$PATH'!).
# - NO shell conditionals (if/case) or command substitution.
LANG="en_US.UTF-8"
HTTP_PROXY="http://proxy.internal:3128"
```


### 8.4 Validasi, Alternatif, dan Mode Kegagalan

- **Validasi:** Jalankan `bash -n /etc/profile.d/sea-tools.sh` untuk memeriksa sintaksis tanpa mengeksekusi.
- **Alternatif:** Untuk layanan pengguna/sistem systemd, `/etc/profile` dan `/etc/environment` **tidak** dibaca oleh layanan sistem—gunakan `Environment=` atau `EnvironmentFile=` di unit systemd.
- **Mode Kegagalan:**
  1. **`exit 1` yang tersesat di `~/.bashrc`:** Menghentikan sesi login SSH segera setelah autentikasi.
  2. **Mencetak ke `stdout` di `~/.bashrc`:** Merusak `scp`, `sftp`, dan `rsync` melalui SSH karena mereka mengharapkan bingkai protokol biner pada `stdout`, bukan `"Welcome to server!"`. Selalu jaga keluaran interaktif saja dengan `[[ $- == *i* ]] || return`.

---

## 9. Instalasi dan Implementasi

Pada sistem Linux minimal apa pun, `bash` dan `coreutils` adalah bagian dari image OS dasar (`Essential: yes` di Debian; grup `@core` di RHEL). Menyiapkan lingkungan yang deterministik dan sesuai dengan FHS untuk alat kustom menggambarkan implementasi manual:

```bash
# 1. Create FHS-compliant directories for a custom tool
sudo mkdir -p /opt/sea-tools/bin /etc/sea-tools /var/log/sea-tools
sudo chown root:root /opt/sea-tools /etc/sea-tools
sudo chmod 0755 /opt/sea-tools /opt/sea-tools/bin /etc/sea-tools
sudo chmod 0750 /var/log/sea-tools

# 2. Deploy a system-wide PATH extension via /etc/profile.d/ (works on both Debian and RHEL)
sudo tee /etc/profile.d/sea-tools.sh >/dev/null <<'EOF'
# Add SEA custom tools to PATH if not already present
case ":${PATH}:" in
    *:"/opt/sea-tools/bin":*) ;;
    *) export PATH="/opt/sea-tools/bin:${PATH}" ;;
esac
EOF
sudo chmod 0644 /etc/profile.d/sea-tools.sh
```


**Perbedaan Distribusi:**
- **Debian/Ubuntu:** Default bash interaktif seluruh sistem ada di `/etc/bash.bashrc`. Instalasi paket menggunakan `apt-get update && apt-get install -y coreutils bash`.
- **RHEL/Rocky/AlmaLinux:** Default bash interaktif seluruh sistem ada di `/etc/bashrc`. Instalasi paket menggunakan `dnf install -y coreutils bash`.

---

## 10. Verifikasi dan Validasi

Buktikan bahwa shell, tata letak FHS, dan konfigurasi lingkungan berfungsi seperti yang diharapkan:

```bash
# 1. Verify shell identity and POSIX/Bash mode
readlink -f /bin/sh          # /usr/bin/dash (Debian) or /usr/bin/bash (RHEL)
bash --version | head -n 1

# 2. Validate shell configuration syntax before sourcing
bash -n /etc/profile.d/sea-tools.sh

# 3. Verify login shell environment propagation
bash -l -c 'echo "$PATH" | tr ":" "\n" | grep -x "/opt/sea-tools/bin"'

# 4. Verify FHS /run is tmpfs-backed
findmnt -n -o FSTYPE,OPTIONS /run
# Expected: tmpfs rw,nosuid,nodev,noexec,...
```


---

## 11. Pemecahan masalah

### Metode Diagnostik Rekayasa Terstruktur 10 Langkah

1. **Tentukan gejala sebenarnya:** Bedakan "perintah tidak ditemukan" (`127`) dari "izin ditolak" (`126`) atau perilaku yang salah.
2. **Periksa kode keluar:** Segera periksa `$?` (`echo $?` atau `PIPESTATUS[@]` untuk saluran pipa).
3. **Verifikasi resolusi perintah:** Jalankan `type -a <cmd>` untuk melihat apakah alias, fungsi, bawaan, atau biner tak terduga di `$PATH` membayangi executable yang diharapkan.
4. **Periksa lingkungan:** Periksa `env`, `$PATH`, `$IFS`, dan `$LANG`/`$LC_ALL`.
5. **Ekspansi Trace Bash:** Jalankan kembali dengan `bash -x script.sh` (atau `PS4='+${BASH_SOURCE}:${LINENO}: ' bash -x`) untuk mengamati argumen pasca-ekspansi.
6. **Verifikasi metadata file & direktori:** Gunakan `stat <file>` dan `namei -l <path>` untuk memeriksa izin (`+x`), kepemilikan, dan target symlink di sepanjang jalur.
7. **Periksa linker dinamis & juru bahasa ELF:** Jalankan `ldd $(command -v <cmd>)` dan `file $(command -v <cmd>)` untuk menyingkirkan pustaka bersama yang hilang atau arsitektur CPU yang salah.
8. **Periksa opsi pemasangan:** Jalankan `findmnt -T <path>` untuk memeriksa tanda pemasangan `noexec` atau `ro`.
9. **Periksa `/etc/profile` dan file rc pengguna:** Uji dengan lingkungan yang bersih (`env -i PATH=/usr/bin:/bin bash --norc --noprofile`) untuk mengisolasi skrip startup yang rusak.
10. **Lacak panggilan sistem jika masih buram:** Gunakan `strace -f -e trace=execve,openat,statx <cmd>` untuk melihat kesalahan kernel yang sebenarnya (`ENOENT`, `EACCES`, `ENOEXEC`).

### Mode Kegagalan Umum

| Gejala | Akar Penyebab | Diagnostik & Perbaikan |
| :--- | :--- | :--- |
| `bash: foo: command not found` | Biner hilang atau direktori tidak ada di `$PATH`. | `type -a foo`; tambahkan direktori ke `$PATH` atau instal paket. |
| `bad interpreter: No such file or directory` pada skrip yang valid | Skrip memiliki akhiran baris Windows CRLF (`\r\n`); kernel mencari `/bin/bash\r`. | `file script.sh` menunjukkan `CRLF`; perbaiki dengan `sed -i 's/\r$//' script.sh` atau `dos2unix`. |
| Loop `for f in $(ls *.txt)` terputus pada nama file dengan spasi | Pemisahan kata (`$IFS`) terbagi menjadi spasi setelah substitusi perintah. | Jangan pernah menguraikan `ls`; gunakan globbing secara langsung: `for f in ./*.txt; do ... "$f" ...; done`. |
| `No space left on device` ketika `df -h` menunjukkan ruang kosong | Sistem file kehabisan **inode** (`df -i` pada 100%) atau file yang terhapus namun terbuka. | Periksa `df -i` dan `lsof +L1`. |

---

## 12. Keamanan

- **Injeksi Perintah melalui Variabel Tanpa Kutipan & `eval`:** `$input` tanpa tanda kutip mengalami pemisahan kata dan penggumpalan; meneruskan masukan yang tidak tepercaya ke `eval`, `bash -c "$input"`, atau `[ $a = $b ]` yang tidak diberi tanda kutip memungkinkan eksekusi kode arbitrer. Selalu gunakan `"$var"` dan `[[ ... ]]` di Bash.
- **Entri `$PATH` yang Tidak Aman:** Jangan pernah menyertakan `.` (direktori saat ini) atau direktori yang dapat ditulis dunia (`/tmp`) di `$PATH`, terutama untuk `root`. Penyerang dapat menjatuhkan biner `ls` berbahaya di Q`/tmp`.
- **Shebang & Pengerasan Skrip:** Skrip Bash Produksi harus dimulai dengan `#!/usr/bin/env bash` (atau `#!/bin/bash`) dan `set -euo pipefail` (dengan `IFS=$'\n\t'` jika sesuai), dan menggunakan `--` sebelum argumen nama file posisi (`rm -- "$file"`) sehingga nama file dimulai dengan `-` tidak diuraikan sebagai opsi.
- **Rahasia dalam Variabel Lingkungan & Argumen CLI:** Meneruskan kata sandi melalui tanda CLI (`curl -u user:pass`) akan memaparkannya di `ps aux` dan `/proc/<PID>/cmdline` ke pengguna lokal mana pun (kecuali `hidepid=2` dipasang di `/proc`). Mengekspor rahasia ke `env` memaparkannya di `/proc/<PID>/environ` ke proses dengan UID yang sama. Lebih suka deskriptor file atau file `0600`.

---

## 13. Rekayasa Lanjutan

- **Kinerja & Bawaan Zero-Fork:** Dalam loop ketat pada jutaan baris, memunculkan biner eksternal (`grep`, `sed`, `awk`, `basename`) per iterasi menimbulkan overhead `fork()` + `execve()` (~0,5–2 ms per bertelur). Menggunakan ekspansi parameter Bash (`${path##*/}` alih-alih `basename`, `${var//old/new}` alih-alih `sed`) mempertahankan eksekusi di dalam proses shell.
- **Proses Substitusi (`<(cmd)`):** Menggunakan `/dev/fd/N` (pipa bernama atau pipa anonim yang diekspos melalui `/proc/self/fd/`) untuk meneruskan output beberapa perintah sebagai argumen file tanpa file disk sementara: `diff -u <(sort a.txt) <(sort b.txt)`.
- **Peralatan `/usr` Hanya-Baca:** Merancang sistem tempat `/usr` dipasang `ro` (misalnya, melalui `systemd` `ProtectSystem=strict`) menerapkan kekekalan biner OS sementara `/etc` dan `/var` tetap ada dapat ditulisi.

---

## 14. Laboratorium Praktek

### Lab B1.1: Perintah Ekspansi Bash, Inspeksi FHS, dan Injeksi Kesalahan

1. **Tujuan pembelajaran:** Mengamati urutan penguraian/ekspansi Bash yang tepat, memeriksa batas pemasangan FHS, dan mendiagnosis kesalahan shell/PATH/CRLF yang sengaja dimasukkan.
2. **Pengetahuan yang diperlukan:** Bagian 3, 5, 7, 8, dan 11 modul ini.
3. **Lingkungan yang diperlukan:** VM atau container Debian 12 / Ubuntu 24.04 atau RHEL 9 / Rocky 9 apa pun dengan `bash`, `coreutils`, dan `strace`.
4. **Topologi sistem:** Ruang pengguna Linux host tunggal (`bash` -> `glibc` -> Kernel Linux VFS).
5. **Rencana penamaan:** Direktori kerja `/tmp/sea-lab-b1` (goresan tidak persisten) dan `/opt/sea-tools/bin` (dari Bagian 9).
6. **Kondisi awal:** Akun pengguna standar tanpa hak istimewa dengan akses `sudo`.
7. **Tugas:**
   - **Tugas A (Urutan ekspansi):** Jalankan `N=3; echo {1..$N}` vs `seq 1 "$N"`. Dokumentasikan mengapa `{1..$N}` mencetak secara harfiah.
   - **Tugas B (Pemisahan & kutipan kata):** Membuat file bernama `my report.txt` (`mkdir -p /tmp/sea-lab-b1 && touch "/tmp/sea-lab-b1/my report.txt"`). Jalankan `f="/tmp/sea-lab-b1/my report.txt"; ls -l $f` vs `ls -l "$f"`.
   - **Tugas C (Inode & stat inspeksi):** Buat `/tmp/sea-lab-b1/orig` dan symlink `link -> orig`. Bandingkan `stat link` vs `stat -L link`.
   - **Tugas D (Injeksi kesalahan):** Buat `/tmp/sea-lab-b1/broken.sh` dengan akhiran CRLF (`printf '#!/bin/bash\r\necho ok\r\n' > /tmp/sea-lab-b1/broken.sh && chmod +x /tmp/sea-lab-b1/broken.sh`) dan jalankan `/tmp/sea-lab-b1/broken.sh`.
8. **Perilaku yang diharapkan:** Tugas A mencetak `{1..3}` secara harfiah pada perintah pertama. Tugas B gagal pada `$f` yang tidak dikutip dengan dua kesalahan `No such file`. Tugas C menunjukkan `symbolic link` untuk `stat link` dan `regular file` untuk `stat -L link`. Tugas D gagal dengan `bad interpreter`.
9. **Perintah verifikasi & keluaran yang diharapkan:**
   - `stat -c '%F %i' /tmp/sea-lab-b1/link` -> `symbolic link <inode1>`
   - `stat -L -c '%F %i' /tmp/sea-lab-b1/link` -> `regular file <inode2>`
10. **Skenario kegagalan (Injeksi Kesalahan):**
    - Kesalahan 1: `chmod -x /tmp/sea-lab-b1/broken.sh` -> amati kode keluar `126`.
    - Kesalahan 2: Jalankan `(PATH="/nonexistent"; ls)` -> amati kode keluar `127`.
    - Kesalahan 3: Hapus bit `x` dari `/tmp/sea-lab-b1` (`chmod 644 /tmp/sea-lab-b1`) sambil mempertahankan `r`, lalu jalankan `ls -l /tmp/sea-lab-b1` -> amati kegagalan metadata `?????????`.
11. **Panduan pemecahan masalah sistematik:** Terapkan metode 10 langkah (Bagian 11): centang `$?`, jalankan `file` / `od -c`, jalankan `stat` di direktori induk, periksa `$PATH`.
12. **Pembersihan dan pemulihan:** `chmod 755 /tmp/sea-lab-b1 && rm -rf /tmp/sea-lab-b1`.
13. **Eksperimen lebih lanjut:** Uji `bash -x` dengan `PS4='+${LINENO}: '` pada pipeline dengan `set -o pipefail` diaktifkan vs dinonaktifkan.

---

## 15. Penilaian

| Tingkat | Soal/Tugas Kompetensi | Jawaban yang Diharapkan/Kriteria Verifikasi |
| :--- | :--- | :--- |
| **Level 1 (Ingat)** | Direktori FHS mana yang menyimpan file dan soket PID runtime yang mudah menguap, dan jenis sistem file apa yang mendukungnya? | `/run`, didukung oleh `tmpfs` (didukung RAM, dihapus saat reboot). |
| **Level 2 (Pemahaman)** | Mengapa `cd` dan `export` harus diimplementasikan sebagai shell bawaan daripada biner eksternal di `/usr/bin`? | Biner eksternal dijalankan dalam proses anak bercabang; seorang anak tidak dapat mengubah direktori kerja shell induknya atau `environ`. |
| **Tingkat 3 (Aplikasi)** | Tulis loop Bash aman di semua file `.log` di `/var/log` yang menangani nama file yang berisi spasi dan tanda hubung di depannya. | `for f in /var/log/*.log; do [ -e "$f" ] || continue; stat -- "$f"; done` |
| **Level 4 (Analisis)** | Skrip gagal dengan `126` ketika dipanggil sebagai `./deploy.sh`, meskipun `ls -l` memperlihatkan `-rwxr-xr-x`. Apa dua kemungkinan penyebab utama? | (1) Sistem file dipasang `noexec` (`findmnt -T .`); (2) Penerjemah ELF atau target shebang tidak dapat diakses/rusak, atau akhiran CRLF. |
| **Level 5 (Sintesis)** | Rancang startup shell dan tata letak penerapan `/opt` untuk armada Debian + RHEL multi-penyewa yang menjamin skrip bekerja secara identik terlepas dari perbedaan `/bin/sh`. | Shebang `#!/usr/bin/env bash` eksplisit, `set -euo pipefail`, drop-in `/etc/profile.d/*.sh` (aman POSIX dengan pelindung PATH `case` idempoten, tidak mengedit `/etc/profile` secara langsung), dan `/opt/<app>` + `/etc/<app>` + Pemisahan `/var/log/<app>` FHS. |

---

## 16. Referensi

1. **POSIX.1-2017 / IEEE Std 1003.1** — *Bahasa Perintah Shell*: https://pubs.opengroup.org/onlinepubs/9699919799/utilities/V3_chap02.html
2. **Manual Referensi GNU Bash** (Upstream Resmi): https://www.gnu.org/software/bash/manual/bash.html
3. **Manual GNU Coreutils** (`ls`, `stat`, `test`): https://www.gnu.org/software/coreutils/manual/coreutils.html
4. **Standar Hirarki Sistem File (FHS) 3.0** (Linux Foundation): https://refspecs.linuxfoundation.org/FHS_3.0/fhs/index.html
5. **Linux `man-pages`**: `bash(1)`, `ls(1)`, `stat(1)`, `execve(2)`, `statx(2)`, `hier(7)`, `environ(7)`
6. **Buku Panduan Administrator Debian** & **Dokumentasi Red Hat Enterprise Linux 9** (Panduan Pengemasan & Administrasi Sistem)
