---
i18n:
  source: subjects/linux-fundamentals/b2-kernel-interfaces-and-processes.md
  source_hash: 79a268073f6d
  status: translated
---

# B2: Antarmuka Kernel, VFS, Proses, IPC, dan Abstraksi Perangkat Keras

> **Status Modul:** `Published` | **Domain:** B — Dasar-Dasar Linux dan Internal Kernel | **Prasyarat:** B1 (Arsitektur & Shell Linux)

---

## 1. Pendahuluan dan Definisi Masalah

Kernel sistem operasi harus menyatukan media penyimpanan yang sangat berbeda (SSD NVMe, flash drive USB, sistem file jaringan, disk RAM dalam memori, dan telemetri kernel) di bawah satu API yang koheren, sekaligus menjadwalkan ribuan konteks eksekusi bersamaan (proses dan thread) dan memungkinkan mereka untuk bertukar data dengan aman. Tanpa abstraksi Sistem File Virtual (VFS), setiap aplikasi memerlukan jalur kode terpisah untuk `ext4`, `xfs`, `nfs`, dan perangkat keras. Tanpa pembuatan proses terstruktur, pengiriman sinyal, dan Komunikasi Antar-Proses (IPC), sistem multi-layanan tidak dapat berkoordinasi, memuat ulang konfigurasi, atau mematikan dengan baik.

Linux memecahkan masalah ini melalui:
1. **Sistem File Virtual (VFS):** Abstraksi berorientasi objek tingkat kernel (superblock, inode, dentries, objek file) yang menyajikan semua sistem file, perangkat (`/dev`), dan status kernel (`/proc`, `/sys`) sebagai file dan direktori.
2. **Model Tugas & Sinyal Terpadu:** Proses dan thread direpresentasikan secara seragam sebagai objek kernel `task_struct` yang dibuat melalui `clone()`/`fork()`, diganti melalui `execve()`, dan dikontrol secara asinkron melalui sinyal POSIX.
3. **Subsistem Modul & Perangkat Keras Dinamis:** `udev` + `sysfs` (`/sys`) + `devtmpfs` (`/dev`) secara dinamis mengelola node perangkat dan kejadian hotplug, sedangkan Modul Kernel yang Dapat Dimuat (LKM) memungkinkan driver dan sistem file dimuat ke ring 0 sesuai permintaan melalui `modprobe`.

---

## 2. Sejarah dan Evolusi

### Asal-Usul Antarmuka Kernel
1. **VFS (SunOS 2.0, 1985 → Linux 0.96, 1992):** Sun Microsystems memperkenalkan antarmuka VFS/vnode untuk mendukung NFS bersama UFS lokal. Linux mengadopsi lapisan VFS yang bersih sejak awal, memungkinkan dukungan untuk 50+ sistem file (`ext4`, `xfs`, `btrfs`, `tmpfs`, `procfs`, `sysfs`).
2. **`clone()` dan NPTL (Linux 2.6, 2003):** Thread Linux awal (`LinuxThreads`) memiliki masalah kepatuhan POSIX. Kernel 2.6 + Native POSIX Thread Library (NPTL) memperkenalkan grup thread (`tgid`), `CLONE_THREAD`, dan futex (`futex(2)`), membuat pembuatan thread O(1) dan sesuai dengan POSIX.
3. **`devfs` → `udev` → `devtmpfs` (2003–2010):** Direktori `/dev` statis dengan ribuan node perangkat yang dibuat sebelumnya digantikan oleh ruang pengguna `udev` yang mendengarkan pesan netlink kernel `uevent`, kemudian dipasangkan dengan yang dikelola kernel `devtmpfs` untuk ketersediaan perangkat waktu boot instan.

### Mekanisme File, Tautan, dan Proses
Daripada menghafal definisi yang terisolasi, pahami bagaimana struktur kernel ini bekerja sama dalam lingkungan produksi:
- **Virtual File System (`VFS`)**: Lapisan abstraksi kernel yang merutekan syscall generik (`openat`, `read`, `write`, `statx`) ke driver khusus sistem file tanpa aplikasi perlu mengetahui format disk fisik.
- **Inodes (`struct inode`)**: Struktur metadata fundamental sistem file yang menyimpan jenis file, izin, UID/GID pemilik, ukuran bita, stempel waktu, jumlah tautan, dan penunjuk blok penyimpanan. Yang terpenting, inode **tidak menyimpan nama file**.
- **Entri Direktori (`dentry`)**: Objek cache VFS dalam memori yang menghubungkan nama jalur yang dapat dibaca manusia ke nomor inode yang mendasarinya, mempercepat penelusuran direktori.
- **Deskriptor File (FD)**: Bilangan bulat non-negatif kecil (`0`, `1`, `2`, ...) yang mengindeks ke dalam larik `files_struct` suatu proses, menunjuk ke deskripsi file terbuka di kernel.
- **Tautan Keras vs. Tautan Simbolik**: Tautan keras (hard link) membuat entri direktori tambahan yang menunjuk langsung ke nomor inode yang sudah ada pada sistem file yang sama. Tautan simbolik (symlink) adalah inode terpisah (`S_IFLNK`) yang berisi string nama jalur yang diselesaikan secara dinamis di seluruh sistem file.
- **Kesatuan Proses dan Thread**: Keduanya direpresentasikan oleh `struct task_struct`. Thread di dalam proses yang sama berbagi ruang memori virtual (`mm_struct`) dan file terbuka (`files_struct`) melalui `CLONE_VM` dan `CLONE_FILES`, sembari mempertahankan register CPU, stack pengguna, dan ID thread (TID) yang independen.
- **Siklus Hidup Terminasi Proses**: Ketika suatu proses berhenti, memorinya dilepaskan, tetapi entrinya di tabel tugas kernel tetap ada sebagai **Zombie (`Z`)** sampai proses induk mengambil status keluarnya melalui `waitpid()`. Jika induk keluar lebih dulu, proses anak menjadi **Orphan** dan secara otomatis diadopsi oleh PID 1 (`systemd`).
- **Loadable Kernel Modules (`LKM`)**: Objek biner ELF (`.ko`) yang ditautkan langsung ke ruang alamat ring 0 dari kernel yang sedang berjalan, memperluas dukungan driver perangkat keras dan sistem file tanpa perlu me-reboot mesin.

---

## 3. Dasar-dasar

### 3.1 VFS, Inode, Deskripsi File Terbuka, dan Tautan

**Masalah:** Bagaimana dua proses bisa berbagi offset baca/tulis satu file, dan mengapa menghapus file saat daemon menulis ke file tersebut tidak mengosongkan ruang disk?

**Model Mental:** Kernel mempertahankan tiga lapisan berbeda antara proses dan blok disk:
1. **Tabel FD per proses (`files_struct`):** Memetakan bilangan bulat (`0`, `1`, `2`, `3`...) ke Deskripsi File Terbuka.
2. **Deskripsi File Terbuka Seluruh Sistem (`struct file`):** Melacak offset byte saat ini (`f_pos`), mode akses (`O_RDONLY`/`O_WRONLY`), dan menunjuk ke inode.
3. **Inode VFS (`struct inode`):** Melacak dua jumlah referensi terpisah—**jumlah tautan keras (`nlink`)** di dalam disk dan **jumlah referensi terbuka (`i_count`)** di dalam memori.

Nama file **tidak** tinggal di dalam inode; ia tinggal di dalam blok data direktori sebagai pasangan `(filename, inode_number)`. Saat Anda menjalankan `rm app.log`, kernel menghapus entri direktori dan mengurangi `nlink` menjadi `0`. Namun, selama daemon memiliki FD terbuka (`i_count > 0`), kernel **tidak dapat** mengambil kembali blok data inode hingga daemon menutup FD atau keluar!

| Properti | Tautan Keras (`ln src dst`) | Tautan Simbolik (`ln -s target link`) |
| :--- | :--- | :--- |
| **Nomor Inode** | Identik dengan target (`stat` menunjukkan `Inode:` yang sama). | Inode berbeda dari tipe `symbolic link`. |
| **Jumlah Tautan (`nlink`)** | Meningkatkan jumlah tautan inode target (`+1`). | Tidak mempengaruhi jumlah tautan target. |
| **Menghapus Asli** | Data tetap ada hingga **semua** tautan keras dibatalkan tautannya (`nlink == 0`) **dan** tidak ada FD terbuka yang tersisa. | Tautan menjadi **simlink yang menjuntai/rusak** (`ENOENT` di `open()`). |
| **Sistem Lintas File** | **Terlarang** (`EXDEV`) — nomor inode hanya unik per sistem file. | **Diizinkan** — menyimpan string jalur. |
| **Direktori** | **Dilarang** (mencegah siklus traversal VFS). | **Diizinkan**. |

### 3.2 Deskriptor File, Pengalihan, dan Urutan Operasi

Setiap proses mewarisi tiga deskriptor file standar berdasarkan konvensi: `0` (`stdin`), `1` (`stdout`), dan `2` (`stderr`). Deskriptor file terbuka untuk proses apa pun diekspos sebagai symlink di bawah `/proc/<PID>/fd/`.

**Mekanisme & Perangkap Perintah Pengalihan:** Bash memproses pengalihan secara ketat **dari kiri ke kanan**:
- **Benar (`cmd > out.txt 2>&1`):**
  1. `open("out.txt", O_WRONLY|O_CREAT|O_TRUNC, 0666)` mengembalikan FD `3`; `dup2(3, 1)` menunjuk `stdout` (`1`) ke `out.txt`.
  2. `dup2(1, 2)` menunjuk `stderr` (`2`) ke `stdout` (`1`) apa pun yang saat ini ditunjuk (`out.txt`). Kedua aliran menuju ke `out.txt`.
- **Rusak (`cmd 2>&1 > out.txt`):**
  1. `dup2(1, 2)` mengarahkan `stderr` (`2`) ke *asli* `stdout` (terminal).
  2. `dup2(3, 1)` mengalihkan `stdout` (`1`) ke `out.txt`, meninggalkan `stderr` yang masih menulis ke terminal!

### 3.3 Sinyal

| Sinyal | Nomor (x86_64/ARM64) | Tindakan Bawaan | Dapat Ditangkap / Dapat Diblokir? | Tujuan Rekayasa |
| :--- | :--- | :--- | :--- | :--- |
| **`SIGHUP`** | `1` | Hentikan | Ya | Tutup telepon; daemon (`nginx`, `sshd`, `rsyslogd`) memuat ulang konfigurasi secara konvensional. |
| **`SIGINT`** | `2` | Hentikan | Ya | Interupsi interaktif (`Ctrl+C` dari driver TTY). |
| **`SIGKILL`** | `9` | Hentikan | **Tidak** (diberlakukan kernel) | Penghentian segera; proses tidak dapat membersihkan kunci, file sementara, atau buffer flush. |
| **`SIGTERM`** | `15` | Hentikan | Ya | Permintaan mematikan dengan baik (default untuk `kill` dan `systemd` berhenti). |
| **`SIGCHLD`** | `17` | Abaikan | Ya | Dikirim oleh kernel ke orang tua ketika anak berhenti atau berakhir; memicu `waitpid()`. |
| **`SIGSTOP` / `SIGCONT`** | `19` / `18` | Hentikan / Lanjutkan | `SIGSTOP`: **Tidak** | Jeda/lanjutkan eksekusi (`Ctrl+Z` mengirimkan `SIGTSTP`, yang *dapat* ditangkap). |

**Pengorbanan Teknik (`SIGTERM` vs. `SIGKILL`):** Selalu kirim `SIGTERM` terlebih dahulu agar database dan pekerja dapat membuang halaman kotor ke disk dan menghapus file `.pid`/`.lock`. Cadangan `SIGKILL` (`kill -9`) sebagai pilihan terakhir; bahkan `SIGKILL` tidak dapat menghentikan proses yang terjebak di `D` (uninterruptible sleep) menunggu di NFS yang digantung atau I/O disk.

### 3.4 Komunikasi Antar Proses (IPC)

| Mekanisme IPC | Objek/Jalur Kernel | Karakteristik & Rekayasa Trade-off |
| :--- | :--- | :--- |
| **Pipa Anonim (`\|`)** | Buffer cincin `pipe2()` di RAM kernel (default 64 KiB) | Aliran byte searah antara proses terkait (induk/anak). Nol jejak sistem file; blok ketika buffer penuh. |
| **Pipa Bernama (FIFO)** | Inode `mkfifo` (tipe `p`) | Aliran byte searah antara proses yang tidak terkait melalui jalur sistem file. |
| **Soket Domain UNIX** | Soket `AF_UNIX` (`/run/*.sock` atau `@name` abstrak) | Dua arah (`SOCK_STREAM`/`SOCK_DGRAM`), meneruskan FD (`SCM_RIGHTS`) dan kredensial rekan (`SO_PEERCRED`). **Trade-off vs. TCP loopback (`127.0.0.1`):** ~2x latensi lebih rendah (melewati tumpukan & checksum TCP/IP) dan diatur oleh izin file VFS (`0660`), namun tidak dapat menjangkau host. |
| **Memori Bersama POSIX** | `shm_open()` -> `/dev/shm/*` (`tmpfs`) + `mmap()` | Berbagi memori tanpa penyalinan tercepat antar proses; memerlukan sinkronisasi eksplisit (semafor/futex) untuk menghindari kondisi balapan. |

---

## 4. Arsitektur

```mermaid
flowchart TB
    subgraph Userspace
        APP["Application (e.g., nginx / ps / udevd)"]
        FD["Process FD Table: 0, 1, 2, 3"]
        UDEV["systemd-udevd (Netlink Listener)"]
    end

    subgraph Kernel["Linux Kernel"]
        VFS["VFS Layer (struct file, dentry, inode, super_block)"]
        PROCFS["procfs (/proc)"]
        SYSFS["sysfs (/sys)"]
        DEVTMPFS["devtmpfs (/dev)"]
        EXT4["ext4 / xfs (Block FS)"]
        KOBJ["kobject / Driver Core & LKMs (.ko)"]
        NETLINK["kobject_uevent Netlink Socket"]
    end

    APP -->|"open/read/write/ioctl"| FD
    FD --> VFS
    VFS --> PROCFS
    VFS --> SYSFS
    VFS --> DEVTMPFS
    VFS --> EXT4
    KOBJ --> SYSFS
    KOBJ -->|"uevent"| NETLINK
    NETLINK --> UDEV
    UDEV -->|"chmod/chown/symlink"| DEVTMPFS
```


### Sistem File Pseudo: `/proc`, `/sys`, `/dev`
- **`/proc` (`procfs`):** Proses dan telemetri runtime kernel (`/proc/<PID>/status`, `/proc/<PID>/fd/`, `/proc/meminfo`, `/proc/cpuinfo`, `/proc/sys/`).
- **`/sys` (`sysfs`):** Representasi hierarki terstruktur dari kernel `kobject`—bus perangkat keras (PCI, USB), perangkat blok (`/sys/block/nvme0n1`), antarmuka jaringan (`/sys/class/net/eth0`), dan cgroup (`/sys/fs/cgroup`).
- **`/dev` (`devtmpfs`):** Node perangkat yang mengekspos perangkat karakter (`c`, aliran byte tanpa buffer seperti `/dev/null`, `/dev/ttyS0`) dan perangkat blok (`b`, blok akses acak dengan buffer seperti `/dev/nvme0n1`, `/dev/sda`).

---

## 5. Mekanisme Internal

### 5.1 Daur Hidup Proses: `fork()`, `clone()`, `execve()`, `wait4()`

```
Parent Process (PID 100)
  │
  ├──► clone(SIGCHLD, ...) [fork() wrapper in glibc]
  │      │  • Allocates new task_struct & PID 101
  │      │  • Marks page tables Copy-on-Write (COW) — no immediate RAM copy!
  │      │  • Shares open file descriptions (increments refcounts)
  │      │
  │      ▼
  │    Child Process (PID 101)
  │      │
  │      ├──► execve("/usr/bin/ls", argv, envp)
  │      │      • Replaces virtual address space (mm_struct) with new ELF binary
  │      │      • Closes FDs marked FD_CLOEXEC
  │      │      • Preserves PID 101, UID/GID (unless SUID), and open FDs 0/1/2
  │      │
  │      └──► _exit(0)
  │             • Frees mm_struct and files_struct
  │             • Enters Zombie state (EXIT_ZOMBIE), sends SIGCHLD to PID 100
  │
  └──► wait4(101, &status, ...)
         • Reaps exit status and frees PID 101's task_struct
```


### 5.2 Pemasangan & Resolusi VFS
Ketika `mount -t ext4 /dev/sdb1 /mnt/data` dijalankan:
1. Kernel membaca superblock `/dev/sdb1` dan membuat `struct vfsmount` yang melekat pada dentry `/mnt/data` di namespace mount saat ini.
2. Semua file sebelumnya di dalam `/mnt/data` **disamarkan** (tidak dihapus) hingga `umount /mnt/data` melepaskan mount.
3. Buka deskriptor file yang mereferensikan file di dalam blok `/mnt/data` `umount` dengan `EBUSY` ("target sibuk").

### 5.3 Modul Kernel & Hotplugging `udev`
1. Perangkat keras terdeteksi (misalnya, USB NIC terpasang). Driver bus PCI/USB kernel memancarkan `uevent` yang berisi `MODALIAS=usb:v...` melalui Netlink.
2. `systemd-udevd` menerima `uevent`, mengevaluasi `/usr/lib/udev/rules.d/*.rules` dan `/etc/udev/rules.d/*.rules`, dan memanggil `modprobe` di `MODALIAS` (atau menerapkan izin/symlink seperti `/dev/disk/by-uuid/...`).
3. `modprobe` menyelesaikan ketergantungan modul dari `/lib/modules/$(uname -r)/modules.dep.bin` dan memanggil `finit_module(2)` untuk memuat `.ko` ke dalam memori kernel.

---

## 6. Ketergantungan

1. **Kernel Pseudo-Filesystems Mounted:** `/proc`, `/sys`, dan `/dev` harus dipasang oleh init/initramf awal untuk `ps`, `lsof`, `udev`, dan `modprobe` berfungsi.
2. **Paket `kmod`:** Menyediakan `modprobe`, `insmod`, `rmmod`, `lsmod`, `depmod`.
3. **Paket `procps` / `procps-ng`:** Menyediakan `ps`, `top`, `free`, `vmstat`, `sysctl`.
4. **Paket `lsof`:** Tidak selalu diinstal pada image cloud minimal; harus diinstal melalui `apt` atau `dnf`.
5. **`systemd-udev` (`udev` di Debian/Ubuntu):** Mengelola node `/dev`, penamaan persisten disk/NIC, dan pemuatan otomatis modul.

---

## 7. Antarmuka Baris Perintah

### 7.0 Ringkasan Referensi Cepat 13 Dimensi

| Dimensi | `ps` | `kill` | `lsof` | `modprobe` |
| :--- | :--- | :--- | :--- | :--- |
| **1. Identitas Biner** | `/usr/bin/ps`; `procps` / `procps-ng` | Pesta bawaan & `/usr/bin/kill` (`util-linux`) | `/usr/bin/lsof`; pkg `lsof` | `/usr/sbin/modprobe`; pkg `kmod` |
| **2. Tujuan** | Cuplikan proses tepat waktu dari `/proc` | Mengirimkan sinyal POSIX (`kill(2)`) ke PID/PGID | Petakan FD, soket, & peta terbuka ke PID | Memuat/membongkar LKM dengan resolusi ketergantungan |
| **3. Sintaks** | `ps [options]` (BSD, UNIX `-`, GNU `--`) | `kill [-s sig \| -num] pid \| %job...` | `lsof [options] [names]` | `modprobe [options] modname [params...]` |
| **4. Opsi Utama** | `aux`, `-ef`, `-eLf`, `-o`, `--forest` | `-15`/`-TERM`, `-9`/`-KILL`, `-1`/`-HUP`, `-0`, `-l` | `-p`, `-i`, `-n`, `-P`, `+D`, `+L1`, `-t` | `-r`, `-v`, `-n`, `--show-depends`, `-c` |
| **5. Masukan** | `/proc/<PID>/{stat,status,cmdline}` | Spesifikasi sinyal + PID atau `%job` | `/proc/<PID>/{fd,maps}` & `/proc/net/*` | Nama modul, `modules.dep.bin`, `modprobe.d` |
| **6. Keluaran** | Teks tabel ke `stdout` | Diam pada kesuksesan; `stderr` karena kesalahan | Laporan tabel (`-t` hanya untuk PID) | Diam kecuali `-v`/`-c`; kesalahan ke `stderr` |
| **7. Efek Samping** | Tidak ada (hanya baca) | Mengakhiri, menghentikan, atau memberi sinyal pada proses target | Tidak ada (hanya baca; lambat tanpa `-n -P`) | Memasukkan/menghapus kode dering 0; membuat `/sys/module` |
| **8. Izin** | Semua PID kecuali `/proc` `hidepid=1\|2` | UID/EUID atau `CAP_KILL` | PID sendiri; `root` untuk FD pengguna lain | `root` / `CAP_SYS_MODULE` (Boot Aman ditandatangani) |
| **9. Kode Keluar** | Pertandingan `0`; `1` tidak ada kecocokan/kesalahan | `0` Oke; Kegagalan `1` | `0` ditemukan; `1` tidak ada/kesalahan | `0` Oke; `1` hilang/sedang digunakan/ditolak |
| **10. Verifikasi** | `pgrep -a`, `ls /proc/[0-9]*` | `kill -0 <PID>` | `ls -l /proc/<PID>/fd`, `ss -tulpn` | `lsmod`, `modinfo`, `/sys/module/<mod>` |
| **11. Diagnosis Kesalahan** | Status `D` = I/O digantung; `Z` = zombi | `EPERM` UID berbeda; `ESRCH` keluar | Peringatan FUSE pada mount pengguna lain | `not found` = kernel ditingkatkan tanpa reboot |
| **12. Penemuan** | `man 1 ps`, `ps --help all` | `help kill`, `man 1 kill`, `man 7 signal` | `man 8 lsof`, `lsof -h` | `man 8 modprobe`, `man 5 modprobe.d` |
| **13. Catatan Distro** | `procps-ng` v4.x di Debian 12 / RHEL 9 | Bawaan mendukung `%job`; eksternal tidak | Sering absen pada gambar cloud minimal | Beban persisten: `/etc/modules-load.d/*.conf` |

---

### 7.1 Pedagogi Perintah Utama: `ps`

#### A. Masalah & Motivasi
Ketika server melambat atau layanan terhenti, operator memerlukan snapshot langsung dari proses yang sedang berjalan, hierarki induk-anaknya, jejak CPU/memori, dan status tunggu kernel yang tepat—tanpa overhead terminal interaktif `top`/`htop`.

#### B. Identitas Perintah
- **Biner:** `/usr/bin/ps`; paket `procps` (Debian/Ubuntu) atau `procps-ng` (keluarga RHEL).

#### C. Tata Bahasa Sintaksis

```text
ps [BSD_options | -UNIX_options | --GNU_long_options]
```

*(Catatan: `ps` terkenal menerima opsi BSD tanpa tanda hubung seperti `ps aux`, opsi UNIX dengan tanda hubung seperti `ps -ef`, dan opsi GNU `--long`—jangan pernah mencampur `ps -aux` karena `-u x` berarti "proses yang dimiliki oleh pengguna `x`" dalam mode UNIX!)*

#### D. Penjelasan Token demi Token dari Perintah Nyata

```bash
ps -eo pid,ppid,stat,wchan:20,comm --forest
```

- `ps`: Memanggil `/usr/bin/ps`.
- `-e`: Flag gaya UNIX yang memilih **setiap** proses pada sistem (setara dengan `-A`).
- `-o pid,ppid,stat,wchan:20,comm`: Spesifikasi kolom keluaran khusus:
  - `pid`: ID Proses.
  - `ppid`: ID Proses Induk (jejak siapa yang melahirkan siapa).
  - `stat`: Status proses multi-karakter (`R` berjalan, `S` tidur, `D` tidur I/O tak terputus, zombie `Z`, pemimpin sesi `s`, latar depan `+`).
  - `wchan:20`: Nama fungsi kernel tempat proses tidur saat ini diblokir (dipotong/diisi hingga 20 karakter)—sangat berharga untuk mendiagnosis kondisi `D` hang!
  - `comm`: Nama perintah yang dapat dieksekusi (15 karakter `task_struct->comm`; gunakan `args` untuk CLI lengkap).
- `--forest`: Menggambar pohon proses induk-anak seni ASCII.

#### E. Analisis Keputusan Rekayasa
- **Kapan menggunakan `ps -eo` vs `ps aux`:** Gunakan `ps aux` untuk tampilan interaktif cepat. Gunakan `ps -eo ... --no-headers` dalam skrip otomatisasi karena kolom khusus menjamin posisi bidang yang stabil dan mengekspos `ppid` dan `wchan`.
- **Thread:** Tambahkan `-L` (atau `-T -p <PID>`) untuk memeriksa thread kernel individual (LWP/SPID).

#### F. Semantik Input/Output
- **Input:** Membaca `/proc/<PID>/stat`, `/proc/<PID>/status`, dan `/proc/<PID>/cmdline`.
- **Output:** Teks tabel ke `stdout`; kesalahan opsi/sintaks ke `stderr`.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
$ ps -eo pid,ppid,stat,wchan:16,comm --forest | head -n 6
    PID    PPID STAT WCHAN            COMMAND
      1       0 Ss   ep_poll          systemd
    512       1 Ss   ep_poll          systemd-journald
    740       1 Ss   ep_poll          sshd
   1024     740 Ss   -                \_ sshd
   1035    1024 Ss   wait             \_ bash
```


#### H. Variasi & Contoh Kontra
- **Urutkan berdasarkan memori atau CPU:** `ps -eo pid,ppid,%mem,%cpu,comm --sort=-%mem | head -n 10`.
- **Counterexample (`ps aux | grep nginx`):** `grep nginx` sering kali cocok dengan *itu sendiri* dalam daftar proses. Gunakan `pgrep -a nginx` atau `ps -C nginx -o pid,args`.

#### I. Verifikasi & Pemecahan Masalah
- Jika suatu proses menunjukkan `STAT` = `D`, centang `wchan` (misalnya, `nfs_wait_bit_killable` menunjuk langsung ke dudukan NFS yang digantung).
- Jika `ps` menghilangkan proses pengguna lain, `/proc` dipasang dengan `hidepid=1` atau `hidepid=2` (`findmnt /proc`).

#### J. Penemuan & Transfer
- `man 1 ps`, `ps --help all` (mencantumkan setiap penentu format `-o` yang valid), `ps L`.

---

### 7.2 Pedagogi Perintah Utama: `lsof`

#### A. Masalah & Motivasi
Tiga insiden produksi klasik tidak dapat diselesaikan hanya dengan `ps` atau `df`: (1) `umount` gagal dengan `target is busy`; (2) `df -h` menunjukkan 100% disk penuh sedangkan `du -sh` menunjukkan 40% digunakan; (3) proses yang tidak diketahui menahan port TCP `8080`. `lsof` menjembatani kesenjangan antara VFS/tumpukan jaringan dan kepemilikan PID.

#### B. Identitas Perintah
- **Biner:** `/usr/bin/lsof`; paket `lsof`.

#### C. Tata Bahasa Sintaksis

```text
lsof [options] [names]
```


#### D. Penjelasan Token demi Token dari Perintah Nyata

```bash
lsof -n -P -i TCP:8080
```

- `lsof`: Memanggil `/usr/bin/lsof`.
- `-n`: Menonaktifkan pencarian DNS terbalik pada alamat IP (mencegah hang beberapa detik ketika DNS lambat/tidak dapat dijangkau).
- `-P`: Menonaktifkan terjemahan nama port `/etc/services` (mencetak `8080` dan bukan `http-alt`).
- `-i TCP:8080`: Filter untuk soket Internet menggunakan protokol `TCP` pada port `8080`.

#### E. Analisis Keputusan Rekayasa
- **Kapan menggunakan `lsof` vs `ss`:** Untuk soket jaringan saja, `ss -tulpn` jauh lebih cepat (menanyakan netlink secara langsung tanpa memindai setiap `/proc/<PID>/fd`). Gunakan `lsof` ketika Anda memerlukan file VFS, inode yang dihapus tetapi terbuka (`+L1`), atau titik pemasangan yang sibuk (`+D`).

#### F. Semantik Input/Output
- **Masukan:** Memindai `/proc/<PID>/fd/`, `/proc/<PID>/maps`, `/proc/<PID>/cwd`, dan `/proc/net/*`.
- **Output:** Kolom `COMMAND PID USER FD TYPE DEVICE SIZE/OFF NODE NAME` hingga `stdout`. Catatan Sufiks `FD`: `cwd` (direksi yang berfungsi), `txt` (dapat dieksekusi), `mem` (perpustakaan mmap'd), `3u` (FD 3 buka baca/tulis), `4r` (baca), `5w` (tulis).

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
$ sudo lsof +L1
COMMAND   PID USER   FD   TYPE DEVICE SIZE/OFF NLINK NODE NAME
python3  4120 root    1w   REG  259,1  1048576     0 9912 /var/log/app.log (deleted)
```


#### H. Variasi & Contoh Kontra
- **Cari blok apa `umount /mnt/data`:** `sudo lsof +D /mnt/data` (atau `fuser -vm /mnt/data`).
- **Output PID singkat untuk pembuatan skrip:** `lsof -t -i TCP:8080` hanya mencetak PID.
- **Contoh tandingan (lupa `-n -P`):** Menjalankan `sudo lsof -i` di server dengan celah udara dengan DNS yang rusak dapat terhenti selama 30+ detik per soket menunggu batas waktu PTR.

#### I. Verifikasi & Pemecahan Masalah
- `lsof: WARNING: can't stat() fuse.gvfsd-fuse`: Peringatan tidak berbahaya ketika root memindai mount FUSE pengguna desktop; tekan dengan `-e /run/user/...`.
- Selalu dijalankan dengan `sudo` saat menyelidiki daemon sistem; `lsof` yang tidak memiliki hak istimewa secara diam-diam melewati `/proc/<PID>/fd` pengguna lain.

#### J. Penemuan & Transfer
-`man 8 lsof`, `lsof -h`, `ss(8)`, `fuser(1)`.

---

### 7.3 Pedagogi Perintah Utama: `modprobe`

#### A. Masalah & Motivasi
Kernel Linux mendukung ribuan driver dan subsistem sebagai Modul Kernel yang Dapat Dimuat (`.ko`). Memuat modul dengan `insmod /path/to/foo.ko` mentah gagal jika modul prasyaratnya belum dimuat, mengabaikan daftar hitam `/etc/modprobe.d/`, dan memerlukan mengetahui jalur sistem file yang tepat. `modprobe` mengotomatiskan resolusi ketergantungan, injeksi parameter, dan daftar hitam.

#### B. Identitas Perintah
- **Biner:** `/usr/sbin/modprobe`; paket `kmod`.

#### C. Tata Bahasa Sintaksis

```text
modprobe [options] modulename [module_parameters...]
```


#### D. Penjelasan Token demi Token dari Perintah Nyata

```bash
sudo modprobe -v br_netfilter
```

- `sudo`: Naik ke `root` (`CAP_SYS_MODULE` diperlukan untuk mengubah kode kernel ring 0).
- `modprobe`: Memanggil `/usr/sbin/modprobe`.
- `-v` (`--verbose`): Mencetak perintah `insmod` persis yang dijalankan dalam urutan ketergantungan (misalnya, memuat `bridge` / `stp` / `llc` jika diperlukan sebelum `br_netfilter`).
- `br_netfilter`: Nama modul logis (bukan jalur file; `modprobe` menyelesaikannya melalui `/lib/modules/$(uname -r)/modules.dep.bin`).

#### E. Analisis Keputusan Rekayasa
- **`modprobe` vs `insmod`:** Selalu gunakan `modprobe` dalam produksi. Gunakan `insmod` hanya ketika menguji file `.ko` out-of-tree selama pengembangan driver kernel sebelum menjalankan `depmod -a`.

#### F. Semantik Input/Output
- **Masukan:** Nama modul, `/lib/modules/$(uname -r)/modules.dep.bin`, `/etc/modprobe.d/*.conf`, `/proc/cmdline`.
- **Output:** Diam jika berhasil kecuali `-v` atau `-c` dilewati; kesalahan pergi ke `stderr`.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
$ modprobe --show-depends br_netfilter
insmod /lib/modules/6.8.0-45-generic/kernel/net/llc/llc.ko.zst
insmod /lib/modules/6.8.0-45-generic/kernel/net/802/stp.ko.zst
insmod /lib/modules/6.8.0-45-generic/kernel/net/bridge/bridge.ko.zst
insmod /lib/modules/6.8.0-45-generic/kernel/net/bridge/br_netfilter.ko.zst
```


#### H. Variasi & Contoh Kontra
- **Pembongkaran uji coba:** `sudo modprobe -r -n -v br_netfilter`.
- **Buang konfigurasi efektif:** `modprobe -c | grep -E 'blacklist|options'`.
- **Counterexample (upgrade kernel tanpa reboot):** Menjalankan `modprobe` setelah `apt upgrade` / `dnf update` menginstal kernel baru gagal dengan `Module foo not found in directory /lib/modules/<old-uname-r>` karena pohon modul lama telah dihapus sementara kernel lama masih berjalan di RAM.

#### I. Verifikasi & Pemecahan Masalah
- Verifikasi modul yang dimuat: `lsmod | grep br_netfilter`.
- Periksa metadata & parameter modul: `modinfo br_netfilter` dan `cat /sys/module/<mod>/parameters/*`.
- `Key was rejected by service`: UEFI Secure Boot diaktifkan dan `.ko` tidak ditandatangani.

#### J. Penemuan & Transfer
-`man 8 modprobe`, `man 5 modprobe.d`, `man 8 depmod`, `man 8 lsmod`.

---

## 8. Bahasa Konfigurasi

### 8.1 Aturan `udev` (`/etc/udev/rules.d/*.rules`)

**Masalah:** Nama perangkat kernel seperti `/dev/sda`, `/dev/sdb`, atau `eth0` ditetapkan dalam urutan pemeriksaan non-deterministik saat boot. Aturan `udev` mencocokkan atribut perangkat keras dari `sysfs` dan menerapkan symlink deterministik, izin, dan tindakan modul.

#### Tata Bahasa Tingkat Karakter & Tingkat Semantik
Setiap baris yang tidak kosong dan tanpa komentar (`#`) adalah daftar token `KEY<operator>"VALUE"` yang **dipisahkan koma**:

```udev
SUBSYSTEM=="block", ENV{ID_SERIAL_SHORT}=="S4ENNX0N123456", SYMLINK+="app_data", OWNER="root", GROUP="disk", MODE="0660"
```


- **Pembatas & Kutipan:**
  - Token dipisahkan dengan `,` (koma + spasi opsional).
  - Setiap `VALUE` **harus** diapit tanda kutip ganda `"..."`.
  - Gunakan `\` di akhir baris untuk aturan multi-baris.
- **Operator Pencocokan (dievaluasi sebagai kondisi DAN):**
  - `==`: Equal (mendukung gumpalan gaya shell `*`, `?`, `[a-z]`).
  - `!=`: Tidak setara.
- **Operator Penugasan (dieksekusi jika semua kondisi kecocokan berhasil):**
  - `=`: Tetapkan (menimpa nilai sebelumnya).
  - `+=`: Tambahkan ke daftar (penting untuk `SYMLINK+=` dan `TAG+=` sehingga Anda tidak menghapus symlink yang ada!).
  - `:=`: Tetapkan nilai **final** (mengunci kunci sehingga aturan selanjutnya tidak dapat menimpanya).
- **Perangkap `ATTR{}` vs `ATTRS{}`:**
  - `ATTR{file}` membaca atribut `sysfs` pada **perangkat yang tepat** yang menghasilkan peristiwa.
  - `ATTRS{file}` berjalan **naik** pohon induk `sysfs` (mis., hub/pengontrol USB). **Aturan:** Semua kunci `ATTRS{}` dalam satu aturan harus cocok dengan perangkat induk yang *sama*—jangan pernah mencampur `ATTRS{}` dari dua level leluhur yang berbeda dalam satu baris!
- **Cakupan & Prioritas:** Dievaluasi berdasarkan urutan nama file leksikal (`10-*.rules` sebelum `99-*.rules`). `/etc/udev/rules.d/` (admin) menggantikan `/usr/lib/udev/rules.d/` (vendor) dengan nama file yang sama; `/run/udev/rules.d/` memegang aturan runtime.
- **Validasi & Perilaku Kesalahan:** Uji dengan `udevadm test /sys/class/net/eth0` (atau `udevadm verify` di systemd v254+). Baris yang tidak valid dicatat ke `journald` dan dilewati (gagal dibuka untuk aturan lainnya).

### 8.2 `/etc/fstab` & `/etc/modprobe.d/*.conf`

- **`/etc/fstab`:** Diurai oleh `mount -a` dan `systemd-fstab-generator` saat boot. Enam bidang yang dibatasi spasi:
  `<fs_spec> <mount_point> <type> <options> <dump> <pass>`
  - *Selalu* gunakan `UUID=...` atau `PARTUUID=...` sebagai pengganti `/dev/sdb1`.
  - Tambahkan `nofail` untuk pemasangan eksternal/data yang tidak kritis—entri non-`nofail` yang tidak valid akan menjatuhkan server ke `emergency.target` saat reboot!
  - **Validasi:** `sudo findmnt --verify --verbose` (wajib sebelum melakukan boot ulang).
- **`/etc/modprobe.d/*.conf`:** Diurai oleh `modprobe`.
  - `options <mod> <param=val>`: Melewati parameter modul kernel.
  - `blacklist <mod>`: Mencegah pemuatan otomatis alias perangkat keras, **tetapi** *tidak* menghentikan `modprobe <mod>` eksplisit atau modul lain yang menariknya sebagai ketergantungan!
  - `install <mod> /bin/false`: Menonaktifkan pemuatan secara paksa bahkan melalui dependensi (mengganti perintah muat dengan `/bin/false`).

---

## 9. Instalasi dan Implementasi

```bash
# 1. Install lsof and verify procps/kmod (Debian/Ubuntu vs RHEL)
# Debian/Ubuntu:
sudo apt-get update && sudo apt-get install -y lsof procps kmod udev
# RHEL / Rocky / AlmaLinux:
sudo dnf install -y lsof procps-ng kmod systemd-udev

# 2. Persist a kernel module load at boot (e.g., br_netfilter for bridge netfilter)
echo "br_netfilter" | sudo tee /etc/modules-load.d/br_netfilter.conf
sudo modprobe br_netfilter

# 3. Hard-disable an unwanted kernel module (e.g., cramfs) cleanly
sudo tee /etc/modprobe.d/disable-cramfs.conf >/dev/null <<'EOF'
blacklist cramfs
install cramfs /bin/false
EOF
```


---

## 10. Verifikasi dan Validasi

```bash
# 1. Verify kernel module state and parameters
lsmod | grep br_netfilter
modinfo br_netfilter | head -n 10

# 2. Verify /etc/fstab syntax before reboot
sudo findmnt --verify --verbose

# 3. Reload udev rules and trigger device event without reboot
sudo udevadm control --reload-rules
sudo udevadm trigger --subsystem-match=block

# 4. Inspect process FDs and open sockets
lsof -n -P -p $$ | head -n 15
```


---

## 11. Pemecahan masalah

### Alur Kerja Diagnostik 10 Langkah
1. Identifikasi apakah kesalahannya adalah **VFS/mount**, **process/signal**, **IPC/FD**, atau **kernel module/udev**.
2. Periksa buffer ring kernel untuk kesalahan perangkat keras/driver/VFS: `dmesg -T -l err,warn | tail -n 30`.
3. Periksa status proses (`ps -eo pid,ppid,stat,wchan:20,comm` — `wchan` menunjukkan fungsi kernel yang tepat di mana proses status `D` diblokir).
4. Periksa FD terbuka: `ls -l /proc/<PID>/fd` atau `lsof -p <PID>`.
5. Periksa tabel pemasangan dan opsi: `findmnt -a`.
6. Periksa file yang terhapus tapi terbuka jika disk penuh: `lsof +L1`.
7. Periksa pencocokan aturan `udev`: `udevadm info -q all -n /dev/sda` dan `udevadm test /sys/block/sda`.
8. Periksa dependensi modul dan daftar hitam: `modprobe -n -v <mod>` dan `modprobe -c | grep <mod>`.
9. Lacak panggilan sistem pada proses yang gagal: `strace -f -p <PID>` atau `strace -e trace=file <cmd>`.
10. Verifikasi `/etc/fstab` dengan `findmnt --verify` sebelum reboot.

### Mode Kegagalan Umum

| Modus Kegagalan | Akar Penyebab | Resolusi |
| :--- | :--- | :--- |
| **`umount: /mnt: target is busy`** | Suatu proses memiliki FD terbuka atau `cwd` di dalam `/mnt`. | `lsof +D /mnt` atau `fuser -vm /mnt`; hentikan proses atau `cd /` keluar dari `/mnt`. |
| **Disk 100% penuh di `df -h`, tetapi `du -sh` menunjukkan separuh terpakai** | Daemon yang sedang berjalan menghapus file log besar tanpa menutup FD-nya. | `lsof +L1`; muat ulang daemon (`SIGHUP` atau `systemctl reload`) atau potong melalui `/proc/<PID>/fd/<FD>` (`: > /proc/1234/fd/5`). |
| **Banyak proses `<defunct>` (`Z`)** | Proses induk masih hidup tetapi gagal memanggil `wait()` di `SIGCHLD`. | Tidak bisa `kill -9` menjadi zombie (sudah mati). Beri sinyal `SIGCHLD` untuk menjadi orang tua atau memulai ulang proses induk yang bermasalah. |
| **Proses dalam status `D` mengabaikan `kill -9`** | Proses dalam keadaan tidur tanpa gangguan menunggu pada NFS/disk I/O yang digantung. | Perbaiki konektivitas penyimpanan/NFS yang mendasarinya atau reboot; `SIGKILL` dimasukkan ke dalam antrian hingga syscall kernel kembali. |

---

## 12. Keamanan

- **Pengerasan Pemuatan Modul Kernel:** Di lingkungan dengan keamanan tinggi, nonaktifkan pemuatan modul runtime setelah boot melalui `sysctl -w kernel.modules_disabled=1` (pengunci satu arah hingga reboot), atau memerlukan tanda tangan kriptografi (`CONFIG_MODULE_SIG_FORCE=y` + UEFI Secure Boot).
- **Menyembunyikan `/proc` dari Pengguna Lain:** Pasang `/proc` dengan `hidepid=2` (dan `gid=proc` jika alat pemantauan memerlukan akses) sehingga pengguna yang tidak memiliki hak istimewa tidak dapat membaca `/proc/<PID>/cmdline` atau `/proc/<PID>/environ` pengguna lain.
- **Izin Soket UNIX:** Selalu tetapkan izin eksplisit `0660` dan kepemilikan grup pada file `/run/*.sock`; Akses soket `AF_UNIX` diatur oleh izin VFS pada file soket (tidak seperti loopback TCP).
- **Kondisi Balapan di `/tmp` & Serangan Symlink:** Jangan pernah membuat nama file yang dapat diprediksi di Q`/tmp`; gunakan `mktemp`. Kernel `fs.protected_symlinks=1` dan `fs.protected_hardlinks=1` (diaktifkan secara default pada Debian/RHEL modern) mencegah pembajakan symlink/hardlink di direktori tempel yang dapat ditulis dunia.

---

## 13. Rekayasa Lanjutan

- **Zero-Copy & Skalabilitas `epoll`:** Proksi berkinerja tinggi (`nginx`, `haproxy`) menghindari salinan kernel pengguna `read()`/`write()` menggunakan `sendfile(2)` / `splice(2)` dan memantau puluhan ribu FD di O(1) melalui `epoll(7)` daripada O(N) `select()`/`poll()`.
- **Opsi Pemasangan Sistem File untuk Performa:** Memasang sistem file dengan churn tinggi dengan `noatime` atau `relatime` menghindari penulisan metadata yang sinkron di setiap `read()`.
- **Batas FD:** Satu proses defaultnya adalah FD terbuka lunak `1024` / FD terbuka keras `1048576` (`ulimit -n`); server konkurensi tinggi memerlukan peningkatan `LimitNOFILE=` dalam unit systemd.

---

## 14. Laboratorium Praktek

### Lab B2.1: Inode, File yang Dihapus Tapi Terbuka, Sinyal, dan Injeksi Kesalahan `lsof`

1. **Tujuan pembelajaran:** Mengamati persistensi inode dengan FD terbuka, membedakan hard link vs. symlink, dan mendiagnosis simulasi "disk penuh dengan file yang hilang" dan kesalahan sibuk `umount`.
2. **Pengetahuan yang dibutuhkan:** Bagian 3, 5, 7, dan 11.
3. **Lingkungan yang diperlukan:** Linux VM/container dengan `lsof`, `ps`, `kill`, `coreutils`.
4. **Topologi sistem:** VFS kernel Linux host tunggal + ruang pengguna `bash`/`tail`.
5. **Rencana penamaan:** Ruang kerja `/tmp/sea-lab-b2/`.
6. **Kondisi awal:** Pengguna standar dengan `sudo`.
7. **Tugas:**
   - **Tugas A (Tautan):** Buat `/tmp/sea-lab-b2/a.txt`, buat tautan keras `b.txt` dan symlink `c.txt`. Bandingkan `stat -c '%i %h %F' a.txt b.txt c.txt`. Hapus `a.txt` dan uji `cat b.txt` vs `cat c.txt`.
   - **Tugas B (FD Dihapus-tapi-terbuka):** Memulai penulis latar belakang sambil menahan FD terbuka: `(while true; do echo "data"; sleep 1; done) > /tmp/sea-lab-b2/stream.log &`, rekam `$PID`, lalu `rm /tmp/sea-lab-b2/stream.log`.
   - **Tugas C (Memulihkan melalui `/proc/PID/fd`):** Jalankan `lsof +L1` untuk menemukan file yang terhapus, periksa `/proc/$PID/fd/1`, dan baca streaming langsung dari `/proc/$PID/fd/1`.
8. **Perilaku yang diharapkan:** `b.txt` tetap dapat dibaca setelah `a.txt` dihapus; `c.txt` rusak. `stream.log` menghilang dari `ls`, namun `lsof +L1` menunjukkan `(deleted)` dan `/proc/$PID/fd/1` masih menerima data.
9. **Perintah verifikasi & keluaran yang diharapkan:**
   - `lsof +L1 | grep stream.log` -> menampilkan `deleted` dengan `nlink=0`.
   - `kill -0 "$PID"` -> keluar dari `0` saat berjalan; `kill -TERM "$PID"` menghentikannya dan membebaskan inode.
10. **Skenario kegagalan (Injeksi Kesalahan):**
    - Kesalahan 1 (Pemasangan sibuk): Pasang `tmpfs` di `/tmp/sea-lab-b2/mnt` (`sudo mount -t tmpfs tmpfs /tmp/sea-lab-b2/mnt`), buka shell atau `sleep 300 < /tmp/sea-lab-b2/mnt/lock &` di dalamnya, dan jalankan `sudo umount /tmp/sea-lab-b2/mnt` -> amati `target is busy`.
    - Kesalahan 2 (Sinyal tidak responsif): Jebak `SIGTERM` di subkulit (`bash -c 'trap "" TERM; sleep 60' &`), kirim `kill -TERM`, amati mengabaikan `SIGTERM`, lalu akhiri dengan `kill -KILL`.
11. **Panduan pemecahan masalah sistematis:** Gunakan `lsof +D /tmp/sea-lab-b2/mnt` untuk mengidentifikasi PID pemblokiran, periksa `/proc/<PID>/fd`, dan akhiri dengan bersih.
12. **Pembersihan dan pemulihan:** Matikan pekerjaan latar belakang, `sudo umount /tmp/sea-lab-b2/mnt 2>/dev/null || true`, `rm -rf /tmp/sea-lab-b2`.
13. **Eksperimen lebih lanjut:** Buat pipa bernama (`mkfifo p`), tulis ke pipa tersebut di satu terminal, baca di terminal lain, dan periksa `ls -l p` dan `/proc/<PID>/fd/`.

---

## 15. Penilaian

| Tingkat | Soal/Tugas Kompetensi | Jawaban yang Diharapkan/Kriteria Verifikasi |
| :--- | :--- | :--- |
| **Level 1 (Ingat)** | Apa saja tiga deskriptor file standar dan ID numeriknya? | `0` (`stdin`), `1` (`stdout`), `2` (`stderr`). |
| **Level 2 (Pemahaman)** | Mengapa hard link tidak dapat menjangkau dua sistem file mount yang berbeda, sedangkan symlink bisa? | Tautan keras mereferensikan nomor inode secara langsung, yang hanya unik dalam satu sistem file; symlinks menyimpan string nama jalur yang diselesaikan oleh VFS. |
| **Tingkat 3 (Aplikasi)** | Tulis satu baris untuk menemukan proses mana yang mendengarkan pada port TCP `8080` tanpa DNS atau resolusi nama port. | `lsof -n -P -i TCP:8080` (atau `ss -tulpn 'sport = :8080'`). |
| **Level 4 (Analisis)** | `df -h /var` menunjukkan 100% penuh, tetapi `du -sh /var/*` hanya berjumlah 40% dari disk. Jelaskan mekanisme kernel yang sebenarnya dan cara mengatasinya tanpa me-reboot. | Proses yang berjalan membatalkan tautan (`rm`) file sambil tetap memegang FD terbuka (`nlink == 0`, refcount > 0). Temukan dengan `lsof +L1` dan potong `/proc/<PID>/fd/<FD>` atau muat ulang/mulai ulang prosesnya. |
| **Level 5 (Sintesis)** | Rancang konfigurasi udev + modprobe yang memastikan adaptor USB-ke-serial tertentu selalu muncul di `/dev/ttyConsole` dengan grup `dialout` (`0660`) dan mencegah modul `usb_storage` dimuat. | `/etc/udev/rules.d/99-console.rules` cocok dengan `SUBSYSTEM=="tty", ATTRS{idVendor}=="...", SYMLINK+="ttyConsole", GROUP="dialout", MODE="0660"`; `/etc/modprobe.d/no-usb-storage.conf` dengan `blacklist usb_storage` dan `install usb_storage /bin/false`. |

---

## 16. Referensi

1. **Linux `man-pages`**: `proc(5)`, `sysfs(5)`, `inode(7)`, `signal(7)`, `unix(7)`, `epoll(7)`, `clone(2)`, `fork(2)`, `execve(2)`, `lsof(8)`, `ps(1)`, `kill(1)`, `modprobe(8)`, `udev(7)`, `fstab(5)`
2. **Dokumentasi Kernel Linux**: *Sistem File Virtual (VFS)* (`Documentation/filesystems/vfs.rst`) — https://docs.kernel.org/filesystems/vfs.html
3. **dokumentasi Hulu systemd / udev**: `udev(7)` dan `systemd-udevd.service(8)` — https://www.freedesktop.org/software/systemd/man/udev.html
4. **POSIX.1-2017 / IEEE Std 1003.1**: *Antarmuka Sistem* (`fork`, `exec`, `pipe`, `kill`)
