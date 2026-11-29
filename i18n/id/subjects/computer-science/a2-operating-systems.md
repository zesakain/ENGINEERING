---
i18n:
  source: subjects/computer-science/a2-operating-systems.md
  source_hash: 0a0ee4d16fca
  status: translated
---

# A2: Sistem Operasi, Internal Kernel, dan Manajemen Sumber Daya

**Metadata**:
- **Domain**: A — Ilmu Komputer dan Sistem Komputer
- **Modul**: A2
- **Status**: Selesai
- **Prasyarat**: A1 (Arsitektur Komputer, Sistem Perangkat Keras, dan Firmware)
- **Kompetensi Target**: Level 1–5 (Operator hingga Arsitek Sistem Utama)

---

## 1. Pendahuluan dan Definisi Masalah

### Anarki pada Bare Metal
Bayangkan enam puluh program komputer terpisah dieksekusi langsung pada perangkat keras tanpa perantara. Sebuah editor teks menulis variabel ke alamat RAM fisik `0x0010_0000`. Satu mikrodetik kemudian, proses latar belakang basis data menulis buffer disk langsung ke alamat RAM fisik `0x0010_0000`. Kondisi memori editor teks seketika rusak dan kalkulasinya runtuh. Sementara itu, aplikasi ketiga yang bermasalah masuk ke loop tak terbatas: `while (1) {}`. Karena tidak ada entitas yang memiliki otoritas untuk mencabut akses CPU, inti prosesor tersebut membeku bagi semua program lain di mesin. Lebih buruk lagi, setiap pengembang perangkat lunak yang ingin menyimpan satu bita di hard drive harus menulis driver perangkat tingkat rendah mereka sendiri untuk setiap pengontrol NVMe, adaptor SATA, dan chip flash yang ada.

Perangkat keras bare-metal adalah medan pertempuran anarkis dari register fisik, bus listrik mentah, dan pengontrol tanpa arbitrase.

Sebuah **Sistem Operasi (OS)**—khususnya bagian intinya yang memiliki hak istimewa, **kernel**—diciptakan untuk menegakkan ketertiban atas kekacauan fisik ini. Kernel memecahkan tiga krisis rekayasa mendasar:
1. **Virtualisasi / Abstraksi**: Memberikan ilusi kepada setiap proses yang berjalan seolah-olah memiliki seluruh CPU untuk dirinya sendiri dan memiliki ruang memori virtual privat yang berkesinambungan tanpa cela, sambil menyajikan abstraksi file dan soket yang bersih dan seragam (`open`, `read`, `write`).
2. **Multiplexing**: Mengarbitrase akses ke perangkat keras fisik yang terbatas. Membagi waktu inti CPU di antara ribuan thread yang siap berjalan dan membagi ruang RAM fisik serta saluran I/O sesuai dengan keadilan matematis dan kebijakan penjadwalan yang ketat.
3. **Isolasi dan Perlindungan**: Menegakkan batasan hak istimewa yang didukung perangkat keras sehingga aplikasi pengguna tanpa hak istimewa tidak dapat menimpa memori kernel, membajak interupsi perangkat, melewati kendali akses sistem file, atau memonopoli sumber daya fisik.

### Pendekatan Arsitektur untuk Desain Kernel
Ilmuwan komputer dan insinyur sistem telah mengeksplorasi tiga topologi utama untuk menyusun supervisor ini:
- **Kernel Monolitik** (Linux, FreeBSD): Semua subsistem dasar—penjadwal proses, pengelola memori virtual, Virtual File System (`VFS`), tumpukan jaringan, dan driver perangkat keras—berjalan di dalam satu ruang alamat terpadu dengan hak istimewa tinggi (`Ring 0`). Komunikasi antar-subsistem terjadi secepat panggilan fungsi CPU langsung, dengan modularitas runtime dicapai melalui Loadable Kernel Modules.
- **Microkernel** (seL4, QNX, Mach): Memangkas `Ring 0` hingga ke batas minimum matematis: komunikasi antar-proses (IPC), penjadwalan thread, dan manajemen tabel halaman tingkat rendah. Driver perangkat, protokol jaringan, dan sistem file berjalan sebagai proses ruang pengguna terisolasi (`Ring 3`). Kerusakan pada driver sistem file tidak meruntuhkan seluruh kernel, meskipun IPC berbasis pengiriman pesan menambah overhead performa.
- **Kernel Hibrid** (Windows NT, macOS XNU): Menggabungkan modularitas konseptual mikrokernel dengan eksekusi performa tinggi dari desain monolitik, memetakan komponen yang peka terhadap performa (seperti driver tampilan grafis dan cache sistem file) langsung ke ruang kernel.

---

## 2. Sejarah dan Evolusi

### Dari Kartu Batch ke Time-Sharing dan Unix
Pada masa-masa awal komputasi, mesin memproses pekerjaan secara berurutan dalam batch: operator memasukkan kartu plong (punch card), prosesor menjalankan satu program sampai selesai, dan waktu menganggur (idle) sangat tinggi. Pada tahun 1960-an, pembagian waktu (time-sharing) interaktif mulai muncul. Proyek ambisius **Multics** (Multiplexed Information and Computing Service, 1965) berupaya menciptakan utilitas komputasi yang berkesinambungan, memperkenalkan pohon file hierarkis, penautan dinamis, dan memori virtual.

Meskipun Multics terbukti terlalu rumit, dua insinyur Bell Labs yang mengerjakannya—Ken Thompson dan Dennis Ritchie—menyaring konsep-konsep paling ampuhnya menjadi sistem operasi yang ringan dan elegan pada tahun 1969 di atas komputer PDP-7 bekas: **Unix**. Unix memperkenalkan konsep-konsep fundamental yang mendefinisikan rekayasa sistem hingga hari ini:
1. **"Segalanya adalah aliran bita / Segalanya adalah file"**: Antarmuka seragam di mana disk, terminal, periferal perangkat keras, dan proses diakses melalui deskriptor file.
2. **Fork dan Exec**: Memisahkan pembuatan konteks eksekusi (`fork()`) dari pemuatan citra biner baru yang dapat dieksekusi (`exec()`).
3. **Pipa dan Komposisi**: Menyusun alat-alat kecil yang terfokus melalui aliran teks.

Pada tahun 1991, seorang mahasiswa Finlandia bernama Linus Torvalds mencari sistem operasi mirip-Unix yang mematuhi standar POSIX untuk PC Intel 80386 miliknya. Ia mengembangkan Linux 0.01, mengadopsi arsitektur monolitik yang dapat sepenuhnya memanfaatkan paging mode terlindungi 32-bit dan ring perangkat keras 386. Selama tiga dekade, Linux berkembang dari hobi PC berinti tunggal menjadi tulang punggung planet bagi superkomputer, infrastruktur cloud, ponsel pintar Android, dan router kelas operator telekomunikasi.

### Mekanisme Keteraturan Kernel
Daripada menghafal kosakata yang terisolasi, mekanisme sistem operasi modern menjadi sangat jelas ketika dilihat sebagai jawaban atas masalah fisik tertentu:
- **Ring Hak Istimewa Perangkat Keras (`Ring 0` vs `Ring 3`)**: Prosesor x86 modern menegakkan hak istimewa di silikon. Kernel berjalan di `Ring 0` (Mode Supervisor), di mana ia memiliki akses tak terbatas ke register kendali CPU dan memori fisik. Aplikasi pengguna berjalan di `Ring 3` (Mode Pengguna), di mana instruksi istimewa memicu kesalahan perangkat keras (fault) jika dicoba.
- **Process Control Block (`struct task_struct`)**: Kernel harus mengingat segala hal tentang setiap tugas yang berjalan: pengenalnya (PID), status eksekusi, register CPU, peta memori virtual, dan file yang terbuka. Di Linux, buku besar hidup ini adalah `struct task_struct`.
- **Copy-on-Write (`fork()`)**: Ketika basis data 16 GB menduplikasi dirinya sendiri dengan `fork()`, menyalin semua RAM fisik seketika akan menghentikan sistem. Sebaliknya, kernel membagikan halaman fisik sebagai hanya-baca. Hanya ketika induk atau anak menulis ke suatu halaman, CPU memicu Page Fault, meminta kernel untuk mengalokasikan dan menyalin halaman 4 KB tunggal tersebut secara malas (lazily).
- **Penjadwal (`CFS` dan `EEVDF`)**: Untuk mendistribusikan waktu CPU tanpa bias, Linux melacak waktu proses virtual (`vruntime`) di Completely Fair Scheduler (`CFS`). Linux 6.6 memajukan ini ke Earliest Eligible Virtual Deadline First (`EEVDF`), memperlakukan penjadwalan sebagai masalah batas waktu matematis yang menjamin latensi rendah untuk tugas-tugas interaktif tanpa heuristik yang rumit.
- **Virtual File System (`VFS`)**: Aplikasi tidak berbicara langsung ke ext4, XFS, atau NFS; mereka berbicara ke `VFS`, lapisan abstraksi yang menerjemahkan panggilan generik ke operasi inode dan dentry khusus sistem file.
- **Sinkronisasi Kernel (`futex`, `RCU`)**: Pada server dengan banyak inti CPU, kunci dapat melumpuhkan CPU. Linux menggunakan Fast Userspace Mutex (`futex`) untuk menghindari masuk ke kernel saat kunci tidak diperebutkan, dan Read-Copy-Update (`RCU`) untuk memungkinkan jutaan pembaca melintasi struktur kernel secara bersamaan tanpa overhead penguncian.
- **Reklamasi Memori dan Kelangsungan Hidup (`SLUB`, `OOM`)**: Kernel menyimpan cache struktur data kecil menggunakan pengalokasi `SLUB`. Ketika RAM fisik benar-benar habis dan reklamasi gagal, pembunuh Out-of-Memory (`OOM`) melakukan intervensi terhitung, mematikan proses tertentu untuk melindungi sistem operasi dari penguncian perangkat keras yang fatal.

---

## 3. Dasar-dasar

### 3.1 Pemisahan Hak Istimewa: Ruang Kernel vs. Ruang Pengguna
**Masalah & Prasyarat**: Jika kode pengguna dapat menulis ke `CR3` (root tabel halaman dari A1) atau mengeksekusi `HLT`, proses apa pun dapat membaca rahasia proses lain atau menghentikan mesin.

**Mekanisme**: CPU modern menerapkan cincin hak istimewa di perangkat keras:
- **x86_64**: Menggunakan **Ring 0** (Kernel) dan **Ring 3** (Userspace); Dering 1 dan 2 tidak digunakan oleh Linux. Instruksi seperti `HLT`, `LGDT`, `WRMSR`, dan `MOV CR3` memicu **Kesalahan Perlindungan Umum (`#GP`)** jika dijalankan di Ring 3.
- **ARM64 (AArch64)**: Menggunakan **EL0** (Userspace), **EL1** (Kernel OS), **EL2** (Hypervisor), dan **EL3** (Monitor Aman).

Transisi program ruang pengguna ke Dering 0 hanya melalui gerbang perangkat keras yang dikontrol:
1. **Panggilan Sistem** (instruksi `SYSCALL` pada x86_64, `SVC` pada ARM64): `SYSCALL` membaca alamat entri kernel dari `IA32_LSTAR` MSR, menyimpan `RIP` ke dalam `RCX` dan `RFLAGS` ke dalam `R11`, mengalihkan hak istimewa ke Dering 0, dan memasuki operator panggilan sistem kernel.
2. **Interupsi Perangkat Keras** (Timer APIC, NVMe/NIC MSI-X): Preemption asinkron ruang pengguna melalui Interrupt Descriptor Table (IDT).
3. **Pengecualian CPU** (Kesalahan Halaman `#PF`, Bagi-dengan-Nol `#DE`): Perangkap perangkat keras yang sinkron.

### 3.2 Proses, Thread, dan Copy-on-Write
- **Proses**: Kontainer eksekusi terisolasi yang memiliki **ruang alamat virtual** (`mm_struct`), **tabel deskriptor file** (`files_struct`), **penangan sinyal**, dan **kredensial keamanan** (UID/GID/kemampuan).
- **Thread**: Unit eksekusi yang dapat dijadwalkan (penghitung program `RIP`, tumpukan `RSP`, register) dalam suatu proses. Thread dalam proses yang sama **berbagi** ruang alamat virtual, heap, dan deskriptor file, namun masing-masing memiliki **tumpukan pengguna** dan **tumpukan kernel** sendiri.
- **Implementasi Linux (penyatuan `clone()`)**: Linux tidak membedakan proses dan thread pada tingkat penjadwal—keduanya diwakili oleh `struct task_struct` dan dibuat melalui syscall `clone()`:
  - `fork()` memanggil `clone()` tanpa tanda berbagi, membuat `mm_struct` baru menggunakan **Copy-on-Write (CoW)**: alih-alih menyalin gigabyte RAM, kernel hanya menduplikasi tabel halaman dan menandai semua PTE yang dapat ditulis **read-only** di induk dan anak. Saat salah satu menulis ke halaman bersama, MMU memunculkan `#PF`; kernel mengalokasikan frame 4 KB baru, menyalin halaman, dan menandai kedua PTE dapat ditulis.
  - `pthread_create()` memanggil `clone(CLONE_VM | CLONE_FS | CLONE_FILES | CLONE_SIGHAND | CLONE_THREAD ...)` sehingga semua thread berbagi TGID yang sama (Thread Group ID = POSIX PID) namun memiliki TID yang berbeda.

```text
Linux 64-bit Process Virtual Address Space (x86_64):
0xFFFF_FFFF_FFFF_FFFF +---------------------------+
                      |   Kernel Space (Ring 0)   |  (Mapped in all processes,
0xFFFF_8000_0000_0000 +---------------------------+   protected by U/S=0 PTE bit)
                      |   Non-Canonical Hole      |
0x0000_7FFF_FFFF_FFFF +---------------------------+
                      |   User Stack (grows down) |  <-- RSP
                      |             |             |
                      |             v             |
                      |   mmap() / Shared Libs    |  (libc.so, anonymous mmaps)
                      |             ^             |
                      |             |             |
                      |   Heap (grows up via brk) |  <-- malloc() small chunks
                      |   BSS (zero-init globals) |
                      |   Data (init globals)     |
                      |   Text (read-only code)   |  <-- RIP
0x0000_0000_0040_0000 +---------------------------+
```


### 3.3 Kebuntuan dan Kondisi Empat Coffman
**Kebuntuan** terjadi ketika sekumpulan thread diblokir secara permanen karena masing-masing thread menyimpan sumber daya dan menunggu thread lain yang disimpan oleh thread di set yang sama. Misalnya, jika Thread 1 mengunci `Mutex A` lalu menunggu `Mutex B`, sedangkan Thread 2 mengunci `Mutex B` lalu menunggu `Mutex A`, keduanya terhenti selamanya. Keempat **kondisi Coffman** harus dipenuhi secara bersamaan:
1. **Mutual Exclusion**: Setidaknya satu sumber daya tidak dapat dibagikan secara bersamaan.
2. **Tahan dan Tunggu**: Sebuah thread menampung setidaknya satu sumber daya sambil menunggu untuk memperoleh sumber daya lainnya.
3. **Tanpa Preemption**: Sumber daya tidak dapat dicabut secara paksa; mereka harus dibebaskan secara sukarela.
4. **Penantian Melingkar**: Rantai thread tertutup $T_0 \to T_1 \to \dots \to T_n \to T_0$ ada di mana setiap thread menunggu sumber daya yang dimiliki oleh thread berikutnya.

**Remediasi**: Melanggar kondisi apa pun—paling praktis **Penantian Melingkar** melalui **pengurutan kunci global yang ketat** (selalu dapatkan `Mutex A` sebelum `Mutex B` di semua jalur kode).

---

## 4. Arsitektur

### 4.1 Interaksi Subsistem Kernel & Model Objek VFS

```mermaid
flowchart TB
    User["Userspace Process (Ring 3)<br/>glibc -> syscall (read/mmap/clone)"]
    SCI["System Call Interface (Ring 0 Entry)"]

    subgraph Kernel["Linux Kernel (Monolithic Ring 0)"]
        Sched["CPU Scheduler (EEVDF / CFS)<br/>task_struct runqueues"]
        MM["Memory Manager<br/>Page Tables, Page Cache, Buddy, SLUB, OOM"]
        VFS["Virtual File System (VFS)<br/>superblock -> inode -> dentry -> file"]
        FS["Filesystem Driver (ext4 / XFS / tmpfs)"]
        Block["Block Layer & I/O Scheduler<br/>bio -> blk-mq -> NVMe/AHCI"]
    end

    User -->|"SYSCALL / SYSRET"| SCI
    SCI --> Sched
    SCI --> MM
    SCI --> VFS
    VFS --> FS
    FS --> MM
    FS --> Block
```


### 4.2 Status Siklus Hidup Proses
Transisi Linux `task_struct` melalui status yang terdefinisi dengan baik terlihat di `ps` (kolom `STAT`):
- `R` (**Berjalan / Dapat Dijalankan**): Dieksekusi pada CPU atau menunggu di runqueue.
- `S` (**Interruptible Sleep**): Menunggu I/O, timer, atau futex; terbangun pada acara atau sinyal.
- `D` (**Tidur Tanpa Gangguan**): Menunggu langsung di perangkat keras/disk/NFS I/O; mengabaikan sinyal (tidak dapat dilakukan `kill -9` hingga I/O selesai atau waktu habis).
- `T` (**Dihentikan**): Ditangguhkan oleh `SIGSTOP` atau debugger (`ptrace`).
- `Z` (**Zombie**): Keluar (`_exit()`), memori dibebaskan, tetapi `task_struct` dan kode keluar tetap ada hingga orang tua memanggil `waitpid()`. Jika induknya meninggal terlebih dahulu, PID 1 (`systemd`) mengadopsi dan menuai anak yatim piatu tersebut.

---

## 5. Mekanisme Internal

### 5.1 Peralihan Konteks
**sakelar konteks** mentransfer eksekusi CPU dari Tugas A ke Tugas B:
1. **Simpan Status**: Perangkat keras/kernel menyimpan register tujuan umum Tugas A, `RIP`, `RSP`, `RFLAGS`, dan status FPU/SIMD (`XSAVE`) ke dalam tumpukan kernel Tugas A.
2. **Address Space Switch**: Jika Tugas B termasuk dalam proses yang berbeda, kernel memuat alamat fisik `PGD` Tugas B ke **`CR3`**. Pada CPU modern dengan **PCID** (Pengidentifikasi Proses-Konteks), TLB mempertahankan entri yang diberi tag alih-alih menghapus sepenuhnya, meskipun KPTI masih menambahkan overhead.
3. **Kembalikan Status**: Kernel memuat register dan penunjuk tumpukan Tugas B yang disimpan, lalu kembali ke Dering 3 melalui `SYSRET` atau `IRETQ`.
4. **Biaya Tidak Langsung**: Di luar biaya peralihan langsung ~1–3 $\mu$s, Tugas B mengalami **cache L1/L2 dingin** dan TLB meleset hingga perangkat kerjanya memanas.

### 5.2 Penjadwalan CPU: Matematika CFS ke EEVDF
**CFS (Penjadwal Sepenuhnya Adil)** menugaskan setiap tugas yang dapat dijalankan **waktu proses virtual (`vruntime`)** yang diberi bobot berdasarkan nilai `nice` ($-20$ prioritas tertinggi hingga $+19$ terendah; `nice=0` memiliki bobot $w_0 = 1024$, dan setiap langkah bagus menskalakan bobot sebesar $\approx 1.25\times$):
$$\Delta v_i = \Delta t \times \frac{1024}{w_i}$$
Pohon Merah-Hitam mengurutkan tugas berdasarkan `vruntime`, selalu memilih tugas paling kiri (`vruntime` terkecil). Namun, CFS kesulitan dengan tugas-tugas yang sensitif terhadap latensi, sehingga memerlukan heuristik `wakeup_granularity` ad-hoc.

**EEVDF (Batas Waktu Virtual Paling Awal yang Memenuhi Syarat, Linux 6.6+)** menggantikan heuristik dengan penjadwalan matematis yang tepat:
1. **Lag ($L_i$)**: Mengukur berapa banyak waktu CPU yang diperlukan untuk suatu tugas relatif terhadap pembagian prosesor yang ideal ($L_i = S_i - s_i$, layanan ideal dikurangi layanan sebenarnya).
2. **Kelayakan**: Sebuah tugas **memenuhi syarat** untuk dijalankan hanya jika $L_i \ge 0$ (belum melebihi bagian wajarnya).
3. **Batas Waktu Virtual ($v_d$)**: Setiap tugas meminta potongan waktu $q_i$ (default `sysctl_sched_base_slice` = 3 ms, atau lebih kecil untuk tugas sensitif latensi):
   $$v_d = v_e + \frac{q_i}{w_i}$$
   di mana $v_e$ adalah waktu virtual tugas yang memenuhi syarat. Di antara semua tugas yang memenuhi syarat, EEVDF memilih tugas dengan **$v_d$** paling awal ($O(\log n)$ dalam pohon Merah-Hitam yang diperbesar). Tugas yang meminta potongan 0,5 mdtk mendapatkan tenggat waktu virtual lebih awal daripada tugas batch yang meminta potongan 10 mdtk, sehingga menjamin latensi ekor rendah tanpa mengorbankan keadilan jangka panjang.

### 5.3 Sinkronisasi Primitif
| Primitif | Perilaku dalam Pertentangan | Konteks Diizinkan | Kasus Penggunaan Khas |
| :--- | :--- | :--- | :--- |
| **Atom (`LOCK CMPXCHG`)** | Kunci bus perangkat keras/jalur cache (tidak tidur) | Pengguna & Kernel (termasuk IRQ) | Penghitung referensi, antrian bebas kunci |
| **Putar kunci** | Sibuk-menunggu dalam lingkaran ketat yang membakar CPU | Kernel (menonaktifkan preemption/IRQ) | Bagian penting yang sangat singkat (< waktu peralihan konteks) |
| **Muteks (`futex`)** | `cmpxchg` atom jalur cepat di Ring 3; tidur melalui syscall `futex(FUTEX_WAIT)` hanya pada pertikaian | Pengguna & Kernel (konteks yang dapat tidur) | Pengecualian bersama untuk tujuan umum |
| **Semafor** | Menghitung kunci tidur (`wait`/`post`) | Pengguna & Kernel | Kumpulan sumber daya, sinyal produsen-konsumen |
| **RCU** | Pembaca tidak pernah mengunci (`rcu_read_lock()` = nol overhead); penulis menyalin, menukar penunjuk, dan gratis setelah masa tenggang (`synchronize_rcu()`) | Kernel (kebanyakan dibaca) | Tabel perutean, cache dentry VFS, daftar modul |

### 5.4 Manajemen Memori: Kesalahan Halaman, Sobat Matematika, SLUB, dan OOM
- **Paging Permintaan & Kesalahan Halaman (`#PF`)**: `malloc()`/`mmap()` hanya mencadangkan rentang alamat virtual (`vm_area_struct`). Frame fisik dialokasikan dengan lambat pada akses pertama ketika MMU memunculkan `#PF`:
  - **Kesalahan Halaman Kecil**: Halaman sudah ada di RAM (misalnya, di **Cache Halaman** atau halaman nol yang dibagikan) atau memerlukan duplikasi Kontrak Karya—tidak memerlukan I/O disk.
  - **Kesalahan Halaman Utama**: Halaman harus dibaca dari penyimpanan blok (`mmap` yang didukung swap atau file), sehingga menghentikan thread selama mikrodetik hingga milidetik.
- **Buddy Allocator**: Mengelola bingkai halaman fisik dalam urutan pangkat 2 ($2^k \times 4\text{ KB}$, untuk $k \in [0, 10]$, yakni 4 KB hingga 4 MB). Ketika blok pesanan $k$ dibebaskan, kernel menghitung Nomor Bingkai Halaman temannya melalui XOR bitwise ($\text{buddy\_pfn} = \text{pfn} \oplus 2^k$) dan menggabungkannya ke dalam pesanan $k+1$ jika teman juga bebas, melawan fragmentasi eksternal.
- **SLUB Allocator**: Berada di atas Buddy allocator, mengukir 4 KB/slab yang lebih besar ke dalam cache objek berukuran tetap (`task_struct`, `dentry`, `ext4_inode_cache`) dengan daftar parsial per CPU bebas kunci, menghilangkan fragmentasi internal.
- **Overcommit & OOM Killer**: Dengan `vm.overcommit_memory = 2`, kernel menerapkan batas atas penerapan virtual yang ketat:
  $$\text{CommitLimit} = \text{SwapTotal} + \left\lfloor \text{MemTotal} \times \frac{\text{vm.overcommit\_ratio}}{100} \right\rfloor$$
  Di bawah kehabisan memori, `kswapd` mengeluarkan halaman Cache Halaman yang bersih terlebih dahulu, kemudian menulis halaman kotor (`dirty_background_ratio` async vs. `dirty_ratio` terhenti sinkron) atau menukar halaman anonim. Jika reklamasi gagal, proses penilaian **OOM Killer** (`oom_score` + `oom_score_adj` dari `-1000` ke `+1000`) dan mengirimkan `SIGKILL` ke proses dengan skor tertinggi.

---

## 6. Ketergantungan

Inspeksi dan penyetelan OS bergantung pada:
- **Subsistem Kernel**: `procfs` (`/proc`), `sysfs` (`/sys`), `cgroups v2` (`/sys/fs/cgroup`), `debugfs`.
- **Paket**:
  - `procps` / `procps-ng` (`ps`, `vmstat`, `slabtop`, `sysctl`, `free`, `top`, `pmap`)
  - `util-linux` (`taskset`, `chrt`, `ionice`, `lsns`)
  - `sysstat` (`pidstat`, `iostat`, `sar`)
- **Izin**: Melihat proses sendiri dan `/proc/meminfo` tidak memiliki hak istimewa; melihat `slabtop`, `/proc/sched_debug`, `/proc/<other_pid>/maps`, dan menulis `/proc/sys/*` (`sysctl -w`) memerlukan `root` (`CAP_SYS_ADMIN` / `CAP_DAC_READ_SEARCH`).

---

## 7. Antarmuka Baris Perintah

### Tabel Ringkasan Referensi Cepat 13 Dimensi

| Dimensi | `ps` | `vmstat` | `slabtop` | `sysctl` |
| :--- | :--- | :--- | :--- | :--- |
| **1. Identitas Biner** | `/usr/bin/ps` (`procps` / `procps-ng`) | `/usr/bin/vmstat` (`procps` / `procps-ng`) | `/usr/bin/slabtop` (`procps` / `procps-ng`) | `/usr/sbin/sysctl` (`procps` / `procps-ng`) |
| **2. Tujuan** | Snapshot proses/utas waktu tertentu | Runqueue real-time, VM, swap, I/O, kecepatan CPU | Penggunaan cache SLUB/SLAB kernel waktu nyata | Membaca/menulis merdu kernel `/proc/sys/*` |
| **3. Sintaks** | `ps [options]` | `vmstat [options] [delay [count]]` | `slabtop [options]` | `sysctl [options] [var[=val]] ...` |
| **4. Opsi Utama** | `-ef`, `aux`, `-eLf`, `-eo ...`, `--forest` | `-S M`, `-s`, `-d`, `-t` | `-o`, `-s c\|o\|a\|n`, `-d <secs>` | `-a`, `-w`, `-p [file]`, `--system` |
| **5. Masukan** | `/proc/<pid>/{stat,status,cmdline}` | `/proc/{stat,meminfo,vmstat,diskstats}` | `/proc/slabinfo` / `/sys/kernel/slab/*` | CLI args, `/etc/sysctl.d/*.conf` |
| **6. Keluaran** | Teks kolom pada `stdout`; kesalahan `stderr` | Tabel deret waktu di `stdout` | Tabel pelat yang diurutkan pada `stdout` | `key = value` pada `stdout`; kesalahan `stderr` |
| **7. Efek Samping** | Hanya baca | Hanya baca | Hanya baca | Memutasi perilaku kernel langsung (`/proc/sys/`) |
| **8. Izin** | Tidak memiliki hak istimewa (kecuali `hidepid=2`) | Tidak memiliki hak istimewa | `root` (`/proc/slabinfo` adalah `0400`) | Baca: tidak memiliki hak istimewa; Tulis: `root` |
| **9. Kode Keluar** | `0` oke, `1` tidak ada kesalahan kecocokan/sintaks | `0` oke, argumen `1` tidak valid | `0` oke, izin `1` ditolak | `0` oke, bukan nol pada kunci/perm buruk |
| **10. Verifikasi** | `/proc/<pid>/status` | `/proc/vmstat` (`pswpin`/`pswpout`) | `SReclaimable+SUnreclaim` di `/proc/meminfo` | `cat /proc/sys/vm/swappiness` |
| **11. Diagnosis Kesalahan** | `STAT=Z` -> zombie yang belum dipanen; `STAT=D` -> centang `wchan` | `r > CPUs` -> CPU duduk; `si/so > 0` -> meronta-ronta | `Permission denied` -> hilang `sudo` | `No such file` -> modul kernel tidak dimuat |
| **12. Penemuan** | `man 1 ps`, `ps L` | `man 8 vmstat`, `vmstat --help` | `man 1 slabtop`, `slabtop --help` | `man 8 sysctl`, `man 5 sysctl.d` |
| **13. Catatan Distro** | `procps` (Deb) vs `procps-ng` (RHEL) | Identik di Debian & RHEL | Identik di Debian & RHEL | Drop-in `/etc/sysctl.d/*.conf` lebih disukai |

---

### 7.1 `ps` — Perincian Pedagogis Mendalam

- **A. Masalah & Motivasi**: Saat layanan terhenti atau menggunakan CPU/RAM secara berlebihan, teknisi memerlukan cuplikan status proses yang tepat dan dapat dituliskan (`R`, `S`, `D`, `Z`), hierarki induk-anak, dan saluran tunggu kernel (`wchan`) tanpa overhead pembersihan layar `top`.
- **B. Identitas Perintah**: `/usr/bin/ps` (`procps` di Debian/Ubuntu, `procps-ng` di keluarga RHEL).
- **C. Tata Bahasa Sintaks**: `ps [options]` — secara unik mendukung tiga gaya opsi: UNIX (`-ef`, didahului oleh `-`), BSD (`aux`, tanpa `-`), dan GNU (`--forest`, `--sort`, didahului oleh `--`). Mencampur gaya secara sembarangan (mis., `ps -aux`) memicu peringatan sintaksis.
- **D. Penjelasan Token demi Token**:
  ``` pesta
  ps -eo pid,ppid,stat,wchan:32,comm --sort=-pid | kepala -n 15
  ```
  - `-e`: Memilih **setiap** proses pada sistem (setara dengan `-A`). Menghilangkan `-e` hanya menampilkan proses yang terpasang pada terminal Anda saat ini!
  - `-o pid,ppid,stat,wchan:32,comm`: Penentu format keluaran khusus. `wchan:32` memperluas kolom saluran tunggu kernel menjadi 32 karakter (mencegah pemotongan nama fungsi kernel yang panjang seperti `nfs_wait_bit_killable`).
  - `--sort=-pid`: Mengurutkan menurun secara numerik (awalan `-`) berdasarkan `pid`.
  - `| head -n 15`: Saluran pipa `stdout` untuk menampilkan 15 baris teratas.
- **E. Analisis Keputusan Rekayasa**: Gunakan `ps` untuk snapshot deterministik dan dapat diurai serta proses debug `wchan`/`STAT`. Gunakan `top`/`htop` untuk pemantauan langsung interaktif, dan `pidstat` (`sysstat`) untuk delta CPU/I/O deret waktu per thread.
- **F. Semantik Input & Output**: Membaca `/proc/<pid>/{stat,status,cmdline}`. Menghasilkan teks kolom ke `stdout`, kesalahan sintaksis ke `stderr`. Hanya baca; keluar dari `0` jika berhasil, `1` karena kesalahan sintaksis atau tidak ada proses yang cocok.
- **G. Eksekusi & Pengamatan**:
  - Perintah: `ps -eo pid,ppid,stat,wchan:24,comm | head -n 6`
  - Contoh Keluaran:
    ```teks
        PERINTAH WCHAN STATUS PID PPID
          1 0 Ss sistem ep_polld
          2 0 S kthreadd kthreadd
    ```
    Di sini `systemd` berada dalam mode tidur interupsi (`S`), pemimpin sesi (`s`), menunggu di `ep_poll` (`epoll_wait`).
- **H. Variasi & Contoh Kontra**:
  - `ps -eLf`: Menambahkan `LWP` (ID thread) dan `NLWP` (jumlah thread) untuk memeriksa masing-masing thread dalam proses multi-thread.
  - Contoh balasan: Menjalankan `ps aux | grep nginx` sering kali cocok dengan proses `grep nginx` itu sendiri; gunakan `ps -C nginx -o pid,stat,comm` atau `pgrep -a nginx` untuk menghindari positif palsu.
- **SAYA. Verifikasi & Pemecahan Masalah**: Jika `ps` hanya menampilkan proses Anda sendiri, `/proc` dipasang dengan `hidepid=2`. `wchan` kosong (`-`) berarti tugas sedang aktif berjalan (`R`).
- **J. Discovery & Transfer**: `man 1 ps`, `ps --help all`, `ps L` (mencetak setiap kata kunci format `-o` yang valid).

---

### 7.2 `vmstat` — Perincian Pedagogis Mendalam

- **A. Masalah & Motivasi**: Cuplikan seketika menyembunyikan tren. Untuk membedakan saturasi CPU dari disk I/O terhenti atau swap aktif, Anda memerlukan delta kedalaman runqueue per detik yang tersinkronisasi, pertukaran I/O, interupsi, peralihan konteks, dan perincian waktu CPU.
- **B. Identitas Perintah**: `/usr/bin/vmstat` (`procps` / `procps-ng`).
- **C. Tata Bahasa Sintaks**: `vmstat [options] [delay [count]]` — `delay` (detik antar sampel) dan `count` (jumlah sampel) adalah bilangan bulat posisi opsional. Tanpa `delay`, `vmstat` mencetak satu baris ringkasan sejak boot dan keluar.
- **D. Penjelasan Token demi Token**:
  ``` pesta
  vmstat -SM -t 1 5
  ```
  - `-SM`: Menampilkan kolom memori (`swpd`, `free`, `buff`, `cache`) dalam **megabyte** ($1024^2$ bytes) alih-alih kilobyte, mencegah kelebihan kolom pada server RAM besar.
  - `-t`: Menambahkan stempel waktu jam dinding lokal ke setiap baris (penting untuk menghubungkan lonjakan dengan log aplikasi).
  - `1`: Interval pengambilan sampel dalam hitungan detik.
  - `5`: Berhenti setelah 5 sampel (menghilangkan `5` berjalan tanpa batas hingga `Ctrl+C`).
- **E. Analisis Keputusan Rekayasa**: `vmstat` adalah alat triase respons pertama tercepat untuk saturasi sistem secara keseluruhan. Untuk latensi blok per perangkat (`await`, `aqu-sz`), beralihlah ke `iostat -xz 1`; untuk data historis sepanjang hari, gunakan `sar`.
- **F. Semantik Input & Output**: Membaca `/proc/stat`, `/proc/meminfo`, `/proc/vmstat`, `/proc/diskstats`. Menulis baris tabel ke `stdout`. Hanya baca; keluar dari `0` jika berhasil, `1` jika argumen tidak valid.
- **G. Eksekusi & Pengamatan**:
  - Perintah: `vmstat -SM -t 1 3`
  - Contoh Keluaran:
    ```teks
    proses -----------memori---------- ---swap-- -----io---- -sistem-- ------cpu----- -----cap waktu-----
     rb swpd free buff cache si so bi bo in cs us sy id wa st UTC
     1 0 0 4210 180 3120 0 0 2 14 320 540 2 1 97 0 0 29-11-2026 09:00:01
     0 0 0 4210 180 3120 0 0 0 0 210 410 0 0 100 0 0 29-11-2026 09:00:02
    ```
    **Aturan penting**: Baris 1 **selalu merupakan rata-rata sejak boot**; hanya baris 2+ yang mencerminkan interval 1 detik!
- **H. Variasi & Contoh Kontra**:
  - `vmstat -s`: Mencetak penghitung peristiwa kumulatif (total kesalahan halaman kecil/utama, peralihan konteks, waktu booting).
  - Contoh tandingan: Memperlakukan baris 1 `vmstat 1` sebagai beban saat ini menyebabkan alarm palsu jika lonjakan terjadi beberapa jam lebih awal setelah booting.
- **SAYA. Verifikasi & Pemecahan Masalah**: `r > vCPU count` = saturasi CPU; `b > 0` + `wa` tinggi = penyimpanan/kios NFS; `si`/`so > 0` = pemukulan swap aktif; `st > 0` = CPU tetangga yang berisik mencuri pada hypervisor VM.
- **J. Penemuan & Transfer**: `man 8 vmstat`, `vmstat --help`.

---

### 7.3 `slabtop` — Perincian Pedagogis Mendalam

- **A. Masalah & Motivasi**: Ketika `/proc/meminfo` menunjukkan `MemAvailable` turun menuju nol sementara total RSS `ps` userspace tetap kecil, memori terjebak di dalam pengalokasi objek **SLUB** kernel. `slabtop` mengidentifikasi cache kernel mana (`dentry`, `inode_cache`, `kmalloc-1k`) yang menggunakan RAM.
- **B. Identitas Perintah**: `/usr/bin/slabtop` (`procps` / `procps-ng`).
- **C. Tata Bahasa Sintaks**: `slabtop [options]` — defaultnya adalah loop `ncurses` layar penuh interaktif kecuali `-o` diteruskan.
- **D. Penjelasan Token demi Token**:
  ``` pesta
  sudo lempengan -o -s c | kepala -n 12
  ```
  - `sudo`: Wajib karena `/proc/slabinfo` memiliki izin root-only `0400` (menyembunyikan alamat/jumlah kernel slab dari pengguna yang tidak memiliki hak istimewa untuk memitigasi saluran samping KASLR/heap).
  - `-o` (`--once`): Mencetak satu snapshot ke `stdout` dan segera keluar, sehingga aman untuk disalurkan ke `head` atau disimpan dalam log insiden.
  - `-s c` (`--sort=c`): Mengurutkan secara menurun berdasarkan **ukuran cache** (`c`). Alternatif: `o` (jumlah objek), `a` (objek aktif), `n` (nama alfabet).
- **E. Analisis Keputusan Rekayasa**: Gunakan `slabtop` ketika `Slab` (`SReclaimable + SUnreclaim`) di `/proc/meminfo` berukuran sangat besar. Untuk kebocoran heap ruang pengguna, gunakan `pmap -x <pid>` atau Valgrind/ASan sebagai gantinya.
- **F. Semantik Input & Output**: Membaca `/proc/slabinfo` (atau `/sys/kernel/slab/*`). Menghasilkan tabel yang diformat ke `stdout`, kesalahan ke `stderr`. Hanya baca; keluar dari `0` jika berhasil, `1` jika izin ditolak.
- **G. Eksekusi & Pengamatan**:
  - Perintah: `sudo slabtop -o -s c | head -n 10`
  - Contoh Keluaran:
    ```teks
     Objek Aktif / Total (% terpakai): 1420100 / 1510200 (94.0%)
     Lembaran Aktif / Total (% terpakai): 42100 / 42100 (100,0%)
     Aktif / Total Cache (% digunakan): 112/145 (77,2%)
     Aktif / Ukuran Total (% digunakan): 384,20M / 412,50M (93,1%)

OBJS AKTIF GUNAKAN OBJ UKURAN SLABS OBJ/SLAB CACHE UKURAN NAMA
    512000 508120 99% 0,19K 24380 21 97520K gigi gigi
    180400 179100 99% 0,59K 13876 13 111008K inode_cache
    ```
- **H. Variasi & Contoh Kontra**:
  - Contoh tandingan: Menjalankan `slabtop` di dalam pipa tanpa `-o` (misalnya, `sudo slabtop | head`) hang atau mengacaukan rangkaian escape terminal karena memasuki mode interaktif `ncurses`.
- **SAYA. Verifikasi & Pemecahan Masalah**: `dentry`/`inode_cache` berukuran besar dapat diklaim kembali (`SReclaimable`, sering kali disebabkan oleh pemindaian jutaan file kecil); `kmalloc-*` atau `skbuff_head_cache` (`SUnreclaim`) yang besar menunjukkan kebocoran driver kernel atau penumpukan buffer jaringan.
- **J. Penemuan & Transfer**: `man 1 slabtop`, `slabtop --help`.

---

### 7.4 `sysctl` — Perincian Pedagogis Mendalam

- **A. Masalah & Motivasi**: Menyetel subsistem kernel (memori virtual, buffer TCP, batasan keamanan) saat runtime memerlukan penulisan ke ratusan jalur `/proc/sys/*`. `sysctl` menyediakan antarmuka kunci bertitik standar untuk menanyakan, memvalidasi, dan memuat ulang drop-in `.conf` yang persisten secara atom.
- **B. Identitas Perintah**: `/usr/sbin/sysctl` (`procps` / `procps-ng`).
- **C. Tata Bahasa Sintaks**: `sysctl [options] [variable[=value]] ...` — tombol bertitik dipetakan langsung ke jalur `/proc/sys/` (`vm.swappiness` $\leftrightarrow$ `/proc/sys/vm/swappiness`).
- **D. Penjelasan Token demi Token**:
  ``` pesta
  sudo sysctl -w vm.swappiness=10
  ```
  - `sudo`: Diperlukan untuk menulis parameter `/proc/sys/*` apa pun.
  - `-w`: Secara eksplisit menandai operasi penulisan (opsional di `sysctl` modern ketika `=` ada, tetapi praktik yang baik untuk kejelasan). Catatan: `-w` bersifat **sementara**—tidak dapat bertahan jika di-boot ulang!
  - `vm.swappiness=10`: Menyetel `/proc/sys/vm/swappiness` ke `10`. Jangan letakkan spasi di sekitar `=` di CLI (tidak seperti di dalam file `.conf`), atau shell akan membaginya menjadi token terpisah!
- **E. Analisis Keputusan Rekayasa**: Gunakan `sysctl --system` untuk menerapkan konfigurasi persisten dari `/etc/sysctl.d/*.conf` dengan bersih. Hindari `echo 10 > /proc/sys/vm/swappiness` dalam skrip ketika `sysctl -w` memberikan pelaporan kesalahan dan logging yang lebih jelas, dan hindari mengedit `/etc/sysctl.conf` langsung di distro systemd.
- **F. Semantik Input & Output**: Membaca/menulis file `/proc/sys/*` dan `.conf`. Mencetak `key = value` ke `stdout`, kesalahan ke `stderr`. **Efek samping**: Segera mengubah perilaku kernel aktif. Kode keluar `0` jika berhasil, bukan nol jika kunci tidak dikenal atau kegagalan izin.
- **G. Eksekusi & Pengamatan**:
  - Perintah: `sysctl vm.swappiness && sudo sysctl -w vm.swappiness=10`
  - Contoh Keluaran:
    ```teks
    vm.swappiness = 60
    vm.swappiness = 10
    ```
- **H. Variasi & Contoh Kontra**:
  - `sysctl --system`: Memuat semua file `.conf` di `/etc/sysctl.d/`, `/run/sysctl.d/`, `/usr/lib/sysctl.d/` dalam urutan prioritas sistem yang ketat.
  - Contoh tandingan: Menjalankan `sudo sysctl -w vm.swappiness = 10` (dengan spasi di sekitar `=`) gagal karena shell meneruskan `vm.swappiness`, `=`, dan `10` sebagai tiga argumen terpisah.
- **SAYA. Verifikasi & Pemecahan Masalah**: `sysctl: cannot stat /proc/sys/net/bridge/...: No such file or directory` berarti modul kernel (`br_netfilter`) belum dimuat. Periksa silang dengan `cat /proc/sys/vm/swappiness`.
- **J. Penemuan & Transfer**: `man 8 sysctl`, `man 5 sysctl.conf`, `man 5 sysctl.d`.

---

## 8. Bahasa Konfigurasi (Inspeksi `sysctl.d(5)` dan `/proc/*`)

### 8.1 Bahasa Konfigurasi Formal `sysctl.d(5)`
- **Parser**: `systemd-sysctl` (saat boot melalui `systemd-sysctl.service`) dan `sysctl --system` (saat runtime).
- **Sintaks Tingkat Karakter**:
  - **Pasangan Nilai-Kunci**: `key = value` (spasi putih di sekitar `=` diperbolehkan dan dihilangkan dalam file `.conf`).
  - **Pemetaan Pemisah Jalur**: Titik (`.`) dan garis miring (`/`) dapat dipertukarkan dalam kunci (`net.ipv4.ip_forward` $\equiv$ `net/ipv4/ip_forward`). Jika nama antarmuka jaringan itu sendiri berisi titik (misalnya, VLAN `eth0.100`), gunakan `/` sebagai pemisah jalur dan `.` di dalam nama antarmuka: `net/ipv4/conf/eth0.100/rp_filter = 1` (atau `net.ipv4.conf.eth0/100.rp_filter = 1`).
  - **Komentar**: Baris yang karakter pertamanya bukan spasi adalah `#` atau `;` adalah komentar. Baris kosong diabaikan.
  - **Awalan Penekanan Kesalahan (`-`)**: Mengawali kunci dengan `-` (misalnya, `-net.ipv4.conf.all.rp_filter = 1`) memerintahkan `systemd-sysctl` / `sysctl` untuk mengabaikan kesalahan jika kunci tidak ada (misalnya, modul tidak dimuat).
  - **Kelanjutan Baris**: Baris yang diakhiri dengan `\` berlanjut ke baris berikutnya.
- **Tipe Data**:
  - Bilangan bulat skalar (`vm.swappiness = 10`), boolean (`0`/`1`), tupel bilangan bulat yang dipisahkan spasi (`kernel.printk = 3 4 1 3`), string (`kernel.core_pattern = |/usr/lib/systemd/systemd-coredump ...`).
- **Cakupan & Prioritas**:
  - Direktori yang dicari: `/etc/sysctl.d/*.conf`, `/run/sysctl.d/*.conf`, `/usr/local/lib/sysctl.d/*.conf`, `/usr/lib/sysctl.d/*.conf`.
  - **Ganti Aturan 1 (Nama File Sama)**: `/etc/sysctl.d/50-default.conf` sepenuhnya membayangi `/usr/lib/sysctl.d/50-default.conf`.
  - **Override Rule 2 (Urutan Leksikografis)**: File di semua direktori diurutkan secara leksikografis berdasarkan nama file; file selanjutnya (`99-custom.conf`) menimpa file sebelumnya (`10-defaults.conf`).
- **Validasi & Muat Ulang**: Periksa konfigurasi gabungan yang efektif dengan `/usr/lib/systemd/systemd-sysctl --cat-config`; terapkan langsung tanpa reboot melalui `sudo sysctl --system`.

### 8.2 Memori Kernel Kunci & Tunable Penjadwal
| Parameter | Bawaan (Khas) | Arti Rekayasa |
| :--- | :--- | :--- |
| `vm.swappiness` | `60` | Kecenderungan (`0–200`) untuk menukar halaman anonim vs. mendapatkan kembali Cache Halaman. `1–10` lebih disukai untuk database. |
| `vm.overcommit_memory` | `0` (heuristik) | `0`: pemeriksaan heuristik; `1`: selalu izinkan (Redis `BGSAVE`); `2`: batas penerapan yang ketat (`Swap + RAM * overcommit_ratio`). |
| `vm.dirty_background_ratio` | `10` (%) | Cache halaman kotor % memicu penulisan balik latar belakang asinkron (utas `flusher`). |
| `vm.dirty_ratio` | `20` (%) | Cache halaman kotor % memblokir proses penulisan secara sinkron hingga I/O terkuras. |
| `vm.panic_on_oom` | `0` | `0`: aktifkan pembunuh OOM; `1`: kepanikan kernel pada OOM (digunakan dalam cluster HA untuk memicu failover langsung). |

### 8.3 Antarmuka Inspeksi Formal `/proc/*`
- `/proc/<pid>/status`: Bait `Key:\tValue` yang dapat dibaca manusia (`VmRSS`, `VmSwap`, `Threads`, `voluntary_ctxt_switches`).
- `/proc/<pid>/maps`: Wilayah memori virtual yang dipisahkan spasi (`start-end perms offset dev inode pathname`).
- `/proc/pressure/{cpu,memory,io}`: Metrik PSI diformat sebagai `some avg10=0.00 avg60=0.00 avg300=0.00 total=0` dan `full ...`.

---

## 9. Instalasi dan Implementasi

### Inspeksi Manual & Kontrol Sumber Daya Cgroups v2
Instal alat diagnostik OS:
- **Debian/Ubuntu**: `sudo apt-get install -y procps sysstat util-linux`
- **Keluarga RHEL**: `sudo dnf install -y procps-ng sysstat util-linux`

Pastikan **cgroups v2** (hierarki terpadu) aktif:

```bash
stat -fc %T /sys/fs/cgroup/
# Expected output: cgroup2fs
```

Pertahankan merdu kernel khusus dengan bersih melalui `/etc/sysctl.d/99-systems-tuning.conf`:

```ini
# /etc/sysctl.d/99-systems-tuning.conf
vm.swappiness = 10
vm.dirty_background_ratio = 5
vm.dirty_ratio = 15
```

Terapkan tanpa reboot: `sudo sysctl --system`.

---

## 10. Verifikasi dan Validasi

1. **Kesehatan Penjadwal & Runqueue**:
   `vmstat 1 5` -> Verifikasi `r` < total vCPU, `b` = `0`, `si`/`so` = `0`.
2. **Peta Memori Per Proses**:
   `cat /proc/$$/status | grep -E "VmRSS|VmSwap|Threads|voluntary_ctxt_switches"` -> Mengonfirmasi ukuran set tetap, penggunaan swap, jumlah thread, dan tingkat peralihan konteks.
3. **VFS & Akuntansi Cache Halaman**:
   `free -h` -> Bandingkan `buff/cache` dengan `Cached + Buffers + SReclaimable` di `/proc/meminfo`.
4. **Kesehatan Kernel Slab**:
   `sudo slabtop -o -s c | head -n 15` -> Mengonfirmasi tidak ada cache lempengan tunggal yang memakan sebagian kecil RAM.

---

## 11. Pemecahan masalah

### Metode Diagnostik OS Terstruktur 10 Langkah
1. **Identifikasi kelas kemacetan**: CPU, Memori, Disk I/O, atau pertikaian Kunci/IPC.
2. **Jalankan `vmstat 1 5`**: Periksa `r` (antrean CPU), `b` (D-state I/O), `si/so` (swap thrashing), `cs` (sakelar konteks), `us/sy/wa/st` (kerusakan CPU, termasuk waktu mencuri hypervisor `st`).
3. **Periksa proses status `D` atau status `Z`**: `ps -eo pid,ppid,stat,wchan:32,comm | grep -E "^ *[0-9]+ +[0-9]+ +[DZ]"`.
4. **Periksa log kernel untuk OOM atau tugas yang terhenti**: `dmesg -T | grep -iE "oom|killed process|blocked for more than"`.
5. **Periksa tekanan memori**: Periksa `/proc/meminfo` (`MemAvailable`, `Dirty`, `Writeback`, `Slab`, `SUnreclaim`).
6. **Periksa PSI (Informasi Kios Tekanan)**: `cat /proc/pressure/cpu /proc/pressure/memory /proc/pressure/io` (menunjukkan % waktu tugas yang terhenti menunggu di setiap sumber daya).
7. **Periksa peta dan batas per proses**: `cat /proc/<pid>/limits` dan `pmap -x <pid>`.
8. **Periksa CPU & I/O tingkat thread**: `pidstat -t -p <pid> 1` dan `pidstat -d 1`.
9. **Periksa pelambatan cgroup**: Periksa `/sys/fs/cgroup/<slice>/cpu.stat` (`nr_throttled`, `throttled_usec`).
10. **Verifikasi status sysctl/kernel**: Konfirmasikan `sysctl -a` cocok dengan konfigurasi yang diinginkan.

### Mode Kegagalan Umum
- **Kebocoran Slab yang Tidak Dapat Diklaim Kembali**: `SUnreclaim` terus bertambah hingga OOM, namun total RSS `ps aux` kecil. Diagnosis dengan `sudo slabtop -o -s c` untuk menentukan cache kernel yang bocor.
- **Uninterruptible Sleep (`D`-State) Storm**: Proses hang dan mengabaikan `kill -9` karena diblokir di dalam fungsi kernel `wchan` seperti `nfs_wait_bit_killable` atau `blk_mq_get_tag` karena server NFS mati atau pengontrol NVMe gagal.
- **Pembatasan Cgroup CFS/EEVDF**: Sebuah container memiliki penggunaan CPU host yang rendah namun latensi ekor yang tinggi karena kontainer tersebut menghabiskan kuota `cpu.max` dalam periode 100 ms (`nr_throttled` naik di `cpu.stat`).

---

## 12. Keamanan

- **Permukaan Eskalasi Hak Istimewa**: Setiap syscall adalah batas Ring 3 → Ring 0. Pengerasan kernel mengurangi permukaan serangan melalui **KASLR** (Pengacakan Tata Letak Ruang Alamat Kernel), **SMEP** (Pencegahan Eksekusi Mode Supervisor—memblokir Ring 0 agar tidak mengeksekusi halaman Ring 3), **SMAP** (Pencegahan Akses Mode Supervisor—memblokir Ring 0 dari membaca/menulis halaman Ring 3 secara langsung), dan **seccomp-bpf** (membatasi panggilan syscall yang diizinkan per proses).
- **Pengerasan `/proc`**: Memasang `/proc` dengan `hidepid=2` mencegah pengguna yang tidak memiliki hak istimewa memeriksa baris perintah dan variabel lingkungan pengguna lain.
- **Pengerasan Sistem**:
  - `kernel.kptr_restrict = 2` (menyembunyikan alamat simbol kernel di `/proc/kallsyms`).
  - `kernel.dmesg_restrict = 1` (membatasi `dmesg` hingga `CAP_SYSLOG`).
  - `kernel.unprivileged_bpf_disabled = 1` (mencegah eksploitasi eBPF JIT yang tidak memiliki hak istimewa).
  - `fs.protected_symlinks = 1` dan `fs.protected_hardlinks = 1` (mencegah serangan symlink TOCTOU `/tmp`).

---

## 13. Rekayasa Lanjutan

- **Pengorbanan Halaman Besar Transparan (THP)**: THP secara otomatis mendukung memori anonim dengan halaman 2 MB untuk mengurangi kesalahan TLB, namun **pemadatan memori** yang sinkron (`khugepaged` / reclaim langsung) dapat menyebabkan lonjakan latensi multi-milidetik dalam database (Redis, PostgreSQL). Basis data produksi sering kali menyetel `/sys/kernel/mm/transparent_hugepage/enabled` ke `madvise` atau `never` dan menggunakan `hugetlbfs` eksplisit.
- **PSI (Informasi Kios Tekanan)**: Menggantikan dugaan di sekitar `load average` (yang menggabungkan tugas CPU yang dapat dijalankan dengan tugas I/O status `D`) dengan persentase terhenti yang diukur secara kernel (`some` vs. `full`) di `/proc/pressure/{cpu,memory,io}`, memungkinkan penskalaan otomatis proaktif dan `systemd-oomd` terpicu sebelum OOM keras terjadi.
- **Penskalaan Kernel Tanpa Kunci (RCU & `blk-mq`)**: Pada 128+ server inti, spinlock global merusak throughput. Linux modern menggantikan kunci global dengan struktur data per CPU, antrian pengiriman per inti `blk-mq`, dan RCU untuk jalur sebagian besar baca.

---

## 14. Laboratorium Praktek

### Lab A2-1: Peralihan Konteks, Kesalahan Halaman, dan Injeksi Kesalahan OOM/Cgroup

1. **Tujuan Pembelajaran**: Mengamati proses vs. pembuatan thread, kesalahan halaman kecil vs. besar, penegakan CPU/memori cgroup v2, dan perilaku mematikan OOM.
2. **Pengetahuan yang Diperlukan**: Bagian 3–8 modul ini.
3. **Lingkungan yang Diperlukan**: VM Linux dengan cgroups v2 (`systemd`), `procps`, dan `python3` atau `stress-ng`.
4. **Topologi Sistem**:
   ```teks
   [systemd-run --scope] -> [irisan cgroup v2: MemoryMax=64M, CPUQuota=25%] -> [Uji Beban Kerja]
   ```
5. **Rencana Pengalamatan & Penamaan**: Cakupan cgroup sementara `lab-a2-memtest.scope`.
6. **Kondisi Awal**: Bersihkan lingkungan Linux dengan `stat -fc %T /sys/fs/cgroup/` yang mengembalikan `cgroup2fs`.
7. **Tugas**:
   - **Tugas 1**: Jalankan `vmstat 1 5` saat idle, lalu jalankan loop terikat CPU (`yes > /dev/null &`) dan amati perubahan `r`, `us`, `sy`, dan `cs`; matikan pekerjaan latar belakang (`kill %1`).
   - **Tugas 2**: Mengukur kesalahan halaman kecil vs. besar dari sebuah perintah menggunakan `/usr/bin/time -v ls /usr/bin` (lihat `Minor (reclaiming a frame) page faults` vs. `Major (requiring I/O) page faults`).
   - **Tugas 3**: Meluncurkan shell sementara yang dibatasi cgroup atau proses Python yang mengalokasikan memori di bawah batas ketat 64 MB:
     `sudo systemd-run --scope -p MemoryMax=64M -p MemorySwapMax=0 python3 -c "a = bytearray(80*1024*1024)"`
8. **Perilaku yang Diharapkan**: Tugas 3 mengalokasikan halaman dengan lambat hingga mencapai 64 MB, yang mana pada saat itu kernel cgroup OOM killer menghentikan `python3` dengan kode keluar `137` (`SIGKILL`).
9. **Perintah Verifikasi & Hasil yang Diharapkan**:
   - `dmesg -T | tail -n 15` -> Menampilkan `Memory cgroup out of memory: Killed process ... (python3)`.
10. **Skenario Kegagalan (Injeksi Kesalahan yang Disengaja)**:
    - *Skenario A (Pembatasan CPU)*: Jalankan `sudo systemd-run --scope -p CPUQuota=10% python3 -c "while True: pass"` dan periksa `/sys/fs/cgroup/system.slice/run-*.scope/cpu.stat` untuk mengamati `nr_throttled` naik dengan cepat saat CPU host tampak menganggur.
    - *Skenario B (Proses Zombie)*: Memunculkan anak yang segera keluar saat orang tua tidur tanpa `wait()`:
      `python3 -c "import os, time; os.fork() == 0 and os._exit(0); time.sleep(15)" &`
      Amati status `Z` di `ps -eo pid,ppid,stat,comm`.
11. **Panduan Mengatasi Masalah Sistematis**:
    - Untuk OOM: Centang `dmesg -T` -> centang cgroup `memory.events` (`oom_kill`) vs.host `/proc/meminfo`.
    - Untuk Zombie: Identifikasi `PPID` melalui `ps`, periksa mengapa orang tua tidak memanggil `waitpid()` (catatan: Anda tidak dapat melakukan proses `kill -9` `Z`; Anda harus memperbaiki atau memberi sinyal pada orang tua).
12. **Pembersihan dan Pemulihan**: Hentikan semua pekerjaan pengujian latar belakang (`pkill -f "time.sleep(15)"`).
13. **Eksperimen Lebih Lanjut**: Uji `MemoryHigh=48M` bersama `MemoryMax=64M` untuk mengamati pembatasan/reclaim cgroup v2 sebelum OOM.

---

## 15. Penilaian

| Tingkat | Kompetensi | Pertanyaan / Perintah Praktis | Jawaban/Verifikasi yang Diharapkan |
| :--- | :--- | :--- | :--- |
| **Tingkat 1** | **Operator** | Apa perbedaan antara status proses `R`, `S`, `D`, dan `Z` di `ps`? | `R`: dapat dijalankan/berjalan; `S`: tidur yang dapat diinterupsi; `D`: tidur tanpa gangguan (biasanya I/O, abaikan `SIGKILL`); `Z`: zombie (keluar, menunggu orang tua `waitpid()`). |
| **Tingkat 2** | **Administrator** | Bagaimana Anda membuat `vm.swappiness=10` segera aktif dan persisten saat reboot? | Buat `/etc/sysctl.d/99-swap.conf` dengan `vm.swappiness = 10` dan jalankan `sudo sysctl --system`. |
| **Tingkat 3** | **Insinyur** | Jelaskan mengapa proses `fork()` dari 16 GB berhasil hampir secara instan tanpa menyalin RAM 16 GB. | `fork()` menggunakan Copy-on-Write (CoW): hanya menduplikasi tabel halaman dan menandai halaman fisik bersama sebagai hanya-baca; halaman fisik disalin dengan malas hanya ketika salah satu proses menulis dan memicu `#PF`. |
| **Tingkat 4** | **Insinyur Senior** | Server memiliki RAM 128 GB, `ps` menunjukkan proses hanya menggunakan RSS 20 GB, namun `MemAvailable` mendekati 0 dan terjadi pembunuhan OOM. Diagnosis penyebabnya dan perintah yang tepat untuk mengisolasinya. | Kebocoran memori kernel atau alokasi kernel besar-besaran yang tidak dapat diklaim kembali (`SUnreclaim` di `/proc/meminfo`). Jalankan `sudo slabtop -o -s c` untuk mengidentifikasi kebocoran cache SLUB tertentu (misalnya, `kmalloc-*` atau `skbuff_*`). |
| **Tingkat 5** | **Arsitek** | Bandingkan CFS vs. EEVDF dan spinlocks vs. futex vs. RCU untuk daemon pemfilteran/perutean paket 64 inti. | EEVDF menggunakan tenggat waktu virtual ($v_d = v_e + \text{slice}/w_i$) dan lag ($L_i \ge 0$) untuk keadilan latensi ekor yang lebih baik daripada CFS. Gunakan RCU untuk pencarian tabel perutean yang sebagian besar dibaca (tidak ada overhead kunci pembaca), spinlock hanya untuk pembaruan singkat aman IRQ per CPU, dan futex untuk koordinasi bidang kontrol yang dapat tidur. |

---

## 16. Referensi

1. **Dokumentasi Kernel Linux**, `Documentation/scheduler/sched-eevdf.rst`, `Documentation/admin-guide/mm/concepts.rst`, `Documentation/filesystems/vfs.rst`, `Documentation/admin-guide/cgroup-v2.rst`.
2. **Linux `man-pages`**, `clone(2)`, `fork(2)`, `execve(2)`, `futex(2)`, `mmap(2)`, `ps(1)`, `vmstat(8)`, `slabtop(1)`, `sysctl(8)`, `sysctl.d(5)`, `proc(5)`.
3. **Arpaci-Dusseau, R.H., & Arpaci-Dusseau, A.C.**, *Sistem Operasi: Tiga Bagian Mudah (OSTEP)* (Virtualisasi, Konkurensi, Persistensi).
4. **Love, R.**, *Pengembangan Kernel Linux* (Edisi ke-3rd, Addison-Wesley).
5. **Gregg, B.**, *Kinerja Sistem: Perusahaan dan Cloud* (edisi ke-2, Addison-Wesley).
