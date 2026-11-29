---
i18n:
  source: subjects/linux-fundamentals/b4-boot-systemd-isolation.md
  source_hash: 8190f29ae58c
  status: translated
---

# B4: Arsitektur Boot, Systemd, Isolasi Sumber Daya, dan Keamanan Kernel

> **Status Modul:** `Published` | **Domain:** B — Dasar-Dasar Linux dan Internal Kernel | **Prasyarat:** B1, B2, B3

---

## 1. Pendahuluan dan Definisi Masalah

### Misteri Tombol Daya
Anda menekan tombol daya pada server perusahaan. Kipas berputar menderu kencang, dan listrik membanjiri jalur-jalur motherboard. Namun prosesor belum tahu cara menjalankan Linux. RAM fisik hanya berisi derau listrik acak. Drive NVMe duduk gelap dan belum terbaca. Bagaimana sebuah CPU yang buta menemukan jalannya dari satu alamat reset perangkat keras yang terpatri kaku menuju sistem operasi multi-tenant, aman, dan berkinerja tinggi—sering kali dienkripsi dengan LUKS, berakar pada LVM/RAID, dan menampung puluhan beban kerja terisolasi?

Secara historis, rantai boot sangat rapuh dan sekuensial: BIOS lawas memindai Master Boot Record 512-bita yang kaku, SysVinit mengeksekusi skrip shell satu per satu, daemon lolos dari pengawasan dengan melakukan double-fork ke latar belakang, dan proses liar meruntuhkan seluruh mesin karena kernel tidak memiliki cara terpadu untuk membatasi konsumsi sumber daya.

Linux modern mengorkestrasi transformasi ini melalui tiga pilar yang saling terhubung:
1. **Rantai Boot yang Dapat Diverifikasi Secara Kriptografis:** Serah terima bertahap dari firmware UEFI melalui bootloader GRUB2 dan ruang pengguna `initramfs` sementara menuju PID 1 (`systemd`).
2. **Pengawasan Layanan & Log Deklaratif:** Grafik dependensi unit paralel, aktivasi soket/timer, dan logging biner terstruktur `systemd-journald`.
3. **Isolasi Kernel & Primitif Perlindungan:** **Namespaces** (memvirtualisasikan visibilitas), **cgroups v2** (membatasi CPU, memori, dan I/O), **`sysctl`** (penyetelan kernel runtime), **eBPF** (pemrograman dalam-kernel yang aman), dan **Mandatory Access Control** (**SELinux** / **AppArmor**).

---

## 2. Sejarah dan Evolusi

### Evolusi Boot dan Isolasi
1. **SysVinit (1983–2010) → Upstart → `systemd` (2010):** Lennart Poettering dan Kay Sievers memperkenalkan `systemd` untuk menggantikan init skrip shell sekuensial dengan grafik unit deklaratif, pelacakan proses berbasis cgroup (sehingga daemon yang bercabang tidak dapat lepas dari pengawasan), dan aktivasi soket.
2. **cgroups v1 (2007) → cgroups v2 (Linux 4.5, 2016):** cgroups v1 memiliki hierarki per-pengontrol yang terpisah dan tidak terkoordinasi (`cpu`, `memory`, `blkio`). cgroups v2 menyatukannya menjadi satu hierarki tunggal (`/sys/fs/cgroup`), memungkinkan penghitungan stall tekanan memori/I/O yang terkoordinasi (PSI).
3. **Linux Namespaces (2002–2016):** Dimulai dengan `mnt` (`CLONE_NEWNS` di 2.4.19) hingga `pid`, `net`, `ipc`, `uts`, `user`, `cgroup`, dan `time`, namespace menjadi fondasi kernel bagi kontainer Linux (Docker, Podman, Kubernetes).
4. **BPF (1992) → eBPF (Linux 3.18, 2014):** Extended Berkeley Packet Filter berevolusi dari VM pemfilteran paket menjadi mesin bytecode dalam-kernel tujuan umum yang diverifikasi oleh verifikator untuk kemampuan observasi, jaringan (XDP/Cilium), dan keamanan (seccomp/LSM).

### Arsitektur Bootstrap Sistem
Amati bagaimana setiap komponen dalam hierarki boot dan pengurungan memecahkan keterbatasan fisik dari perangkat keras:
- **Firmware UEFI dan ESP (`vfat`)**: Firmware motherboard yang diinisialisasi pada vektor reset CPU menemukan Partisi Sistem EFI (`ESP`), mengeksekusi biner bootloader bertanda tangan (`.efi`) di bawah validasi Secure Boot.
- **Sistem File RAM Awal (`initramfs`)**: Arsip `cpio` terkompresi yang diekstrak ke dalam disk RAM sementara (`tmpfs`). Karena sistem file root `/` yang sebenarnya mungkin berada di balik kontainer LUKS terenkripsi, volume logis LVM, atau larik RAID perangkat lunak yang memerlukan driver kernel khusus, `initramfs` menyediakan alat ruang pengguna awal untuk merakit tumpukan penyimpanan sebelum mengeksekusi `switch_root`.
- **PID 1 (`systemd`)**: Proses ruang pengguna pertama yang dilahirkan oleh kernel. Ia mengadopsi proses yatim piatu, mengelola sinyal shutdown, dan membangun pohon dependensi layanan, soket, dan target.
- **Unit dan Target Deklaratif**: Unit konfigurasi modular (`.service`, `.socket`, `.timer`, `.mount`) yang disinkronkan melalui unit tonggak `.target` alih-alih runlevel yang rapuh.
- **Hierarki Kendali Sumber Daya (`cgroups v2`)**: Pohon terpadu yang dipasang di `/sys/fs/cgroup` yang menerapkan batasan ketat pada waktu prosesor (`cpu.max`), jejak memori (`memory.max`), jumlah thread (`pids.max`), dan bandwidth penyimpanan (`io.max`).
- **Namespace Kernel**: Tujuh dimensi isolasi diskret yang membungkus sumber daya kernel global ke dalam konteks privat per-proses.
- **Mandatory Access Control (`MAC`)**: Kebijakan keamanan yang ditegakkan kernel (konteks keamanan inode SELinux dan profil nama jalur AppArmor) yang membatasi bahkan proses `root` (`UID 0`).
- **Extended Berkeley Packet Filter (`eBPF`)**: Program dalam-kernel terisolasi yang diverifikasi untuk keamanan memori dan jaminan terminasi sebelum kompilasi JIT.

---

## 3. Dasar-dasar

### 3.1 Proses Boot Linux

```mermaid
flowchart LR
    A["1. UEFI Firmware\n(POST, reads NVRAM BootOrder)"] --> B["2. ESP / GRUB2\n(/boot/efi/EFI/.../grubx64.efi)"]
    B --> C["3. Kernel + initramfs\n(Loads vmlinuz & initrd into RAM)"]
    C --> D["4. initramfs Userspace\n(udevd, LUKS/LVM/RAID, mounts real /)"]
    D --> E["5. switch_root -> PID 1\n(/usr/lib/systemd/systemd)"]
    E --> F["6. systemd Targets\n(local-fs -> sysinit -> basic -> multi-user)"]
```


- **Mengapa `initramfs` Ada:** Biner kernel Linux (`vmlinuz`) tidak dapat menyertakan setiap RAID, NVMe, LUKS, dan driver sistem file bawaan tanpa membuat RAM membengkak. `initramfs` adalah root ruang pengguna awal kecil yang hanya berisi modul dan alat (`cryptsetup`, `lvm`) yang diperlukan untuk membuka kunci dan memasang `/` yang sebenarnya, setelah itu `switch_root` menggantikannya dan mengeksekusi PID 1.
- **Generator Debian/Ubuntu vs. RHEL `initramfs`:**
  - **Debian/Ubuntu:** `update-initramfs -u -k all` (dari `initramfs-tools`), dikonfigurasi di `/etc/initramfs-tools/`.
  - **RHEL/Rocky/AlmaLinux:** `dracut -f --regenerate-all` (dari `dracut`), dikonfigurasi di `/etc/dracut.conf.d/*.conf`.

### 3.2 Namespace Linux (7 Tipe Inti)

| Ruang Nama | Bendera `clone()` | Isolat | Inspeksi / CLI |
| :--- | :--- | :--- | :--- |
| **Pasang (`mnt`)** | `CLONE_NEWNS` | Titik pemasangan & tampilan VFS | `lsns -t mnt`, `unshare -m` |
| **PID (`pid`)** | `CLONE_NEWPID` | Ruang nomor ID proses (kontainer memiliki PID 1 sendiri) | `lsns -t pid`, `unshare -p --fork` |
| **Jaringan (`net`)** | `CLONE_NEWNET` | NIC, IP, tabel perutean, `nftables`, soket | `ip netns`, `nsenter -n` |
| **IPC (`ipc`)** | `CLONE_NEWIPC` | SysV IPC, antrian pesan POSIX | `lsns -t ipc` |
| **UTS (`uts`)** | `CLONE_NEWUTS` | Nama host dan nama domain NIS | `unshare -u hostname test` |
| **Pengguna (`user`)** | `CLONE_NEWUSER` | Pemetaan UID/GID (root di dalam namespace = tidak memiliki hak istimewa di luar) | `lsns -t user` |
| **Grup (`cgroup`)** | `CLONE_NEWCGROUP` | Tampilan akar `/proc/self/cgroup` | `lsns -t cgroup` |

### 3.3 Batas Sumber Daya: `ulimit` vs. cgroups v2

- **`ulimit` (`setrlimit(2)` / `/etc/security/limits.conf`):** Batas per-**proses** yang diwarisi di `fork()` (misalnya, FD terbuka `nofile`, proses `nproc`, `memlock`, `core`). Catatan: Layanan sistem `systemd` **abaikan** `/etc/security/limits.conf`—Anda harus menyetel `LimitNOFILE=`, `LimitNPROC=` di file unit!
- **cgroups v2 (`/sys/fs/cgroup`):** Akuntansi per-**grup** (seluruh bagian layanan, termasuk semua pekerja bercabang) dan penegakan hukum yang ketat (`MemoryMax=`, `CPUQuota=`, `TasksMax=`).

### 3.4 SELinux vs. AppArmor (Pengorbanan Rekayasa)

| Dimensi | SELinux (RHEL / Rocky / AlmaLinux) | AppArmor (Debian/Ubuntu) |
| :--- | :--- | :--- |
| **Model Pelabelan** | **Berbasis inode** konteks keamanan (`user:role:type:level`, misalnya, `httpd_t` mengakses `httpd_sys_content_t`). | Profil **berbasis nama jalur** (`/etc/apparmor.d/usr.sbin.nginx`). |
| **Mode Penegakan** | `Enforcing`, `Permissive`, `Disabled` (`getenforce`, `setenforce 0`). | `Enforce`, `Complain`, `Unconfined` (`aa-status`, `aa-complain`). |
| **Pengorbanan Rekayasa** | **Kelebihan:** Bertahan pada hard link, symlink, dan penggantian nama direktori karena kebijakan terikat pada inode. **Kekurangan:** Memindahkan (`mv`) file akan mempertahankan label lamanya (menyebabkan kesalahan `403` hingga `restorecon -Rv` dijalankan); kurva pembuatan kebijakan yang lebih curam. | **Kelebihan:** Aturan jalur yang dapat dibaca manusia; mudah dipelajari dan dihasilkan (`aa-logprof`). **Kekurangan:** Tautan keras atau pengikatan di luar jalur yang diprofilkan dapat mengabaikan asumsi berbasis jalur. |

---

## 4. Arsitektur

```mermaid
flowchart TB
    PID1["systemd (PID 1)"]
    PID1 --> SLICE["system.slice (cgroup v2)"]
    SLICE --> SVC1["nginx.service\n(PIDs, MemoryMax, CPUQuota)"]
    SLICE --> SVC2["sshd.service"]
    PID1 --> JRN["systemd-journald\n(/dev/log, /run/systemd/journal/socket, /dev/kmsg)"]
    JRN --> DISK["/var/log/journal/<machine-id>/ (Binary Structured Logs)"]
    PID1 --> TIM["systemd-udevd / timers / sockets"]
```


---

## 5. Mekanisme Internal

### 5.1 Ketergantungan `systemd`, Aktivasi, dan Siklus Hidup Mulai Ulang
- **Pemesanan (`Before=`, `After=`) vs. Persyaratan (`Requires=`, `Wants=`, `BindsTo=`):**
  - `Wants=network-online.target` menarik target, **tanpa** gagal jika gagal; `Requires=` menggagalkan unit dependen jika ketergantungan gagal.
  - **Peraturan penting:** `Wants=`/`Requires=` **tidak** menyiratkan pemesanan! Tanpa `After=`, `systemd` memulai kedua unit secara paralel.
- **Aktivasi Soket:** `systemd` mengikat soket pendengar (misalnya `0.0.0.0:80`) saat boot melalui `.socket`, menahan koneksi masuk di backlog kernel, dan memunculkan `.service` sesuai permintaan ketika paket pertama tiba—melewati soket FD (`SD_LISTEN_FDS_START = 3`) yang telah dibuka sebelumnya.
- **Pengorbanan Rekayasa (`Restart=always` vs. `Restart=on-failure`):**
  - `Restart=on-failure` memulai ulang daemon pada kode keluar bukan nol, sinyal tidak tertangkap (`SIGKILL`/`SIGSEGV`), atau waktu tunggu pengawas—dengan tetap memperhatikan `exit 0` bersih dan `systemctl stop` manual.
  - `Restart=always` restart bahkan pada `exit 0`. Gunakan `always` hanya untuk supervisor tanpa kewarganegaraan yang tidak boleh keluar; jika tidak, pasangkan dengan `StartLimitIntervalSec=` / `StartLimitBurst=` untuk mencegah crash loop yang membakar CPU.

### 5.2 Verifikasi & Eksekusi eBPF
1. Pemuat ruang pengguna mengkompilasi bytecode C → eBPF dan memanggil `bpf(BPF_PROG_LOAD, ...)`.
2. **Pemverifikasi eBPF dalam kernel** menelusuri semua jalur aliran kontrol melalui interpretasi abstrak untuk membuktikan: tidak ada loop tak terbatas, tidak ada aritmatika penunjuk di luar batas, tidak ada pembacaan yang tidak diinisialisasi, dan panggilan pembantu yang valid.
3. **JIT Compiler** menerjemahkan bytecode eBPF terverifikasi ke dalam instruksi mesin x86_64/ARM64 asli yang terpasang pada hook (`kprobes`, `tracepoints`, `XDP`, `tc`, `LSM`).

---

## 6. Ketergantungan

1. **Konfigurasi Kernel:** `CONFIG_CGROUPS=y`, `CONFIG_NAMESPACES=y`, `CONFIG_BPF_SYSCALL=y`, `CONFIG_DEVTMPFS=y`.
2. **Paket:** `systemd`, `systemd-sysv` (Debian), `grub2`/`grub-efi-amd64`, `dracut` (RHEL) atau `initramfs-tools` (Debian), `policycoreutils` (RHEL SELinux) atau `apparmor-utils` (Debian/Ubuntu).

---

## 7. Antarmuka Baris Perintah

### 7.0 Ringkasan Referensi Cepat 13 Dimensi

| Dimensi | `systemctl` | `journalctl` | `sysctl` |
| :--- | :--- | :--- | :--- |
| **1. Identitas Biner** | `/usr/bin/systemctl`; pkg `systemd` | `/usr/bin/journalctl`; pkg `systemd` | `/usr/sbin/sysctl`; `procps`/`procps-ng` |
| **2. Tujuan** | Kelola unit, target, & grup `systemd` | Log biner yang diindeks kueri dari `journald` | Baca/tulis merdu runtime kernel (`/proc/sys`) |
| **3. Sintaks** | `systemctl [OPTIONS...] COMMAND [UNIT...]` | `journalctl [OPTIONS...] [MATCHES...]` | `sysctl [options] [key[=value]] ...` |
| **4. Opsi Utama** | `start`, `stop`, `enable --now`, `mask`, `edit`, `cat` | `-u`, `-b [0\|-1]`, `-p err`, `-f`, `-k`, `-o json` | `-a`, `-w key=val`, `-p [file]`, `--system` |
| **5. Masukan** | Nama unit (`.service` opsional), D-Bus | Jurnal biner + kecocokan (`_PID=`, `_UID=`) | Tombol bertitik (`net.ipv4.ip_forward`) |
| **6. Keluaran** | Status manusia + ekor jurnal, atau `key=value` | Teks paginasi atau JSON ke `stdout` | `key = value` hingga `stdout`; `stderr` karena kesalahan |
| **7. Efek Samping** | Memulai/menghentikan cgroup, membuat/menghapus symlink | Hanya baca (kecuali `--vacuum-*`, `--rotate`) | Segera mengubah perilaku subsistem kernel |
| **8. Izin** | Pertanyaan: pengguna mana pun; mutasi: `root`/`polkit` | `root` atau `systemd-journal`/`adm` untuk semua log | Dibaca: pengguna mana pun; menulis: `root` (`CAP_SYS_ADMIN`) |
| **9. Kode Keluar** | `0` aktif/OK; `3` tidak aktif; `4` tidak ditemukan | `0` Oke; Kesalahan `1` | `0` Oke; bukan nol jika kunci hilang/ditolak |
| **10. Verifikasi** | `is-active`, `is-enabled`, `systemd-analyze verify` | `journalctl --disk-usage`, `--verify` | `sysctl <key>`, `cat /proc/sys/<path>` |
| **11. Diagnosis Kesalahan** | `masked` = tautan simbolis `/dev/null`; `203/EXEC` | `No entries` untuk `-b -1` = penyimpanan yang mudah menguap | `No such file` = modul kernel belum dimuat |
| **12. Penemuan** | `man 1 systemctl`, `man 5 systemd.unit` | `man 1 journalctl`, `man 7 systemd.journal-fields` | `man 8 sysctl`, `man 5 sysctl.d` |
| **13. Catatan Distro** | Alat upstream yang identik di Debian dan RHEL | Debian/RHEL 9 bertahan `/var/log/journal` | `/etc/sysctl.conf` tidak digunakan lagi karena `/etc/sysctl.d/` |

---

### 7.1 Pedagogi Perintah Utama: `systemctl`

#### A. Masalah & Motivasi
Mengelola daemon latar belakang secara manual dengan file PID dan skrip shell SysV menyebabkan proses pekerja tidak berfungsi, kondisi balapan saat boot, dan penggantian yang tidak konsisten ketika pemutakhiran paket menimpa skrip vendor. `systemctl` mengontrol PID 1 (`systemd`) melalui D-Bus (`/run/systemd/private`) untuk mengelola siklus hidup unit, irisan cgroup, dan penggantian drop-in yang tidak merusak.

#### B. Identitas Perintah
- **Biner:** `/usr/bin/systemctl`; paket `systemd`.

#### C. Tata Bahasa Sintaksis

```text
systemctl [OPTIONS...] COMMAND [UNIT...]
```


#### D. Penjelasan Token demi Token dari Perintah Nyata

```bash
sudo systemctl enable --now sea-worker.service
```

- `sudo`: Naik ke `root` untuk mengubah status PID 1 dan membuat symlink `/etc/systemd/system/`.
- `systemctl`: Memanggil `/usr/bin/systemctl`.
- `enable`: Membaca bagian `[Install]` unit (`WantedBy=multi-user.target`) dan membuat symlink di `/etc/systemd/system/multi-user.target.wants/sea-worker.service` sehingga dimulai pada boot berikutnya.
- `--now`: Segera memulai unit di sesi saat ini (menggabungkan `enable` + `start` menjadi satu tindakan operator atom).
- `sea-worker.service`: Nama unit target (akhiran `.service` bersifat opsional untuk unit layanan, diperlukan untuk `.socket`/`.timer`).

#### E. Analisis Keputusan Rekayasa
- **`systemctl edit` vs. pengeditan `/usr/lib/systemd/system/`:** Jangan pernah mengedit file unit vendor di `/usr/lib/systemd/system/`—pembaruan paket akan menimpanya secara diam-diam. Gunakan `sudo systemctl edit <unit>` untuk membuat `/etc/systemd/system/<unit>.d/override.conf` drop-in yang bertahan dalam peningkatan.
- **`disable` vs. `mask`:** `disable` hanya menghapus symlink boot `[Install]`; `Wants=`/`Requires=` unit lain masih dapat memulainya. `mask` menghubungkan unit ke `/dev/null`, memblokir *semua* startup manual dan ketergantungan.

#### F. Semantik Input/Output
- **Input:** Nama unit dan pesan D-Bus dari `systemd`.
- **Output:** `status` mencetak PID cgroup, penggunaan memori/CPU, dan baris `journald` terbaru; `show` mencetak properti `Key=Value` yang dapat diurai mesin.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
$ systemctl is-enabled sea-worker.service
enabled
$ systemctl is-active sea-worker.service
active
```


#### H. Variasi & Contoh Kontra
- **Periksa unit efektif gabungan:** `systemctl cat sea-worker.service`.
- **Temukan unit yang gagal:** `systemctl --failed`.
- **Contoh tandingan (lupa `daemon-reload`):** Mengedit file `.service` di disk tanpa menjalankan `sudo systemctl daemon-reload` menyebabkan `systemctl restart` tetap menjalankan definisi unit dalam memori *lama* (`Warning: The unit file... changed on disk`).

#### I. Verifikasi & Pemecahan Masalah
- Validasi sintaks unit sebelum memulai: `sudo systemd-analyze verify /etc/systemd/system/sea-worker.service`.
- `status=203/EXEC`: Biner di `ExecStart=` hilang, tidak memiliki `+x`, memiliki shebang yang buruk, atau diblokir oleh SELinux/AppArmor.

#### J. Penemuan & Transfer
-`man 1 systemctl`, `man 5 systemd.unit`, `man 5 systemd.service`, `man 5 systemd.exec`.

---

### 7.2 Pedagogi Komando Utama: `journalctl`

#### A. Masalah & Motivasi
Log teks `/var/log/messages` tradisional kehilangan metadata terstruktur (PID, UID, unit cgroup, ID booting yang tepat) dan memerlukan pipeline `grep`/`awk` yang rapuh di seluruh file `.gz` yang diputar. `journalctl` menanyakan log biner terindeks `systemd-journald` berdasarkan bidang unit, boot, prioritas, dan kernel dalam milidetik.

#### B. Identitas Perintah
- **Biner:** `/usr/bin/journalctl`; paket `systemd`.

#### C. Tata Bahasa Sintaksis

```text
journalctl [OPTIONS...] [MATCHES...]
```


#### D. Penjelasan Token demi Token dari Perintah Nyata

```bash
journalctl -u sshd.service -b -1 -p err -o json-pretty
```

- `journalctl`: Memanggil `/usr/bin/journalctl`.
- `-u sshd.service`: Filter untuk `_SYSTEMD_UNIT=sshd.service` (termasuk log kernel/cgroup yang diatribusikan ke unit tersebut).
- `-b -1`: Membatasi output ke **boot sebelumnya** (`0` = boot saat ini, `-1` = boot sebelumnya; memerlukan `/var/log/journal/` yang persisten).
- `-p err`: Filter berdasarkan prioritas syslog `err` (`3`) dan lebih tinggi (`emerg` `0`, `alert` `1`, `crit` `2`, `err` `3`).
- `-o json-pretty`: Memformat setiap entri log sebagai JSON yang tercetak cantik, memperlihatkan bidang tersembunyi seperti `_PID`, `_UID`, `_COMM`, dan `_BOOT_ID`.

#### E. Analisis Keputusan Rekayasa
- **Kapan menggunakan `journalctl` vs `/var/log/*`:** Gunakan `journalctl` untuk pemecahan masalah cakupan unit, forensik cakupan boot (`-b -1`), dan korelasi buffer ring kernel (`-k`). Ekspor ke `rsyslog` atau pengirim SIEM/log ketika retensi off-host terpusat diperlukan.

#### F. Semantik Input/Output
- **Input:** File biner yang diindeks dalam `/run/log/journal/` (volatile) dan `/var/log/journal/` (persisten).
- **Output:** Teks paginasi atau JSON ke `stdout` (tambahkan `--no-pager` dalam skrip).

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
$ journalctl -u systemd-journald -n 2 --no-pager -o short-iso
2026-11-29T09:00:01+0700 host systemd-journald[512]: Runtime Journal (/run/log/journal/...) is 8.0M, max 128.0M.
```


#### H. Variasi & Contoh Kontra
- **Ekor hidup:** `journalctl -u nginx -f`.
- **Hanya pesan kernel (menggantikan `dmesg`):** `journalctl -k -b 0`.
- **Contoh tandingan (`-b -1` mengembalikan `No entries`):** `/var/log/journal` tidak ada (log hanya disimpan di `/run/log/journal` `tmpfs` dan hilang saat reboot). Buat `/var/log/journal` atau atur `Storage=persistent` di `journald.conf`.

#### I. Verifikasi & Pemecahan Masalah
- Periksa penggunaan dan integritas disk: `journalctl --disk-usage` dan `sudo journalctl --verify`.
- Pangkas log berukuran besar dengan aman: `sudo journalctl --vacuum-size=500M`.

#### J. Penemuan & Transfer
- `man 1 journalctl`, `man 7 systemd.journal-fields`, `man 5 journald.conf`.

---

### 7.3 Pedagogi Perintah Utama: `sysctl`

#### A. Masalah & Motivasi
Administrator sering kali perlu menyesuaikan jaringan kernel, memori virtual, dan perilaku keamanan (misalnya, mengaktifkan penerusan IP untuk router/host container atau membatasi kebocoran penunjuk kernel) tanpa mengkompilasi ulang kernel atau melakukan boot ulang. `sysctl` membaca dan menulis merdu `/proc/sys/` saat runtime dan menerapkan profil `/etc/sysctl.d/*.conf` yang persisten.

#### B. Identitas Perintah
- **Biner:** `/usr/sbin/sysctl`; paket `procps` (Debian/Ubuntu) atau `procps-ng` (keluarga RHEL).

#### C. Tata Bahasa Sintaksis

```text
sysctl [options] [variable[=value]] ...
```


#### D. Penjelasan Token demi Token dari Perintah Nyata

```bash
sudo sysctl --system
```

- `sudo`: Naik ke `root` (`CAP_SYS_ADMIN`/`CAP_NET_ADMIN` diperlukan untuk menulis `/proc/sys/`).
- `sysctl`: Memanggil `/usr/sbin/sysctl`.
- `--system`: Memuat dan menerapkan semua file `.conf` di `/etc/sysctl.d/*.conf`, `/run/sysctl.d/*.conf`, `/usr/local/lib/sysctl.d/*.conf`, `/usr/lib/sysctl.d/*.conf`, dan `/etc/sysctl.conf` dalam urutan prioritas leksikal standar (cocok dengan `systemd-sysctl.service` saat boot).

#### E. Analisis Keputusan Rekayasa
- **`sysctl -w` vs `/etc/sysctl.d/99-*.conf` + `--system`:** `sysctl -w key=val` langsung berlaku tetapi **hilang saat reboot**. Selalu uji dengan `-w`, lalu pertahankan di `/etc/sysctl.d/99-custom.conf` dan terapkan dengan `sysctl --system` sehingga perilaku booting segera diverifikasi.

#### F. Semantik Input/Output
- **Masukan:** Nama kunci bertitik (`net.ipv4.ip_forward` dipetakan langsung ke `/proc/sys/net/ipv4/ip_forward`).
- **Keluaran:** `key = value` ke `stdout`; `stderr` pada kunci yang tidak diketahui atau kesalahan izin.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
$ sysctl vm.swappiness
vm.swappiness = 60
$ sudo sysctl -w vm.swappiness=10
vm.swappiness = 10
```


#### H. Variasi & Contoh Kontra
- **Cari semua kunci:** `sysctl -a | grep rp_filter`.
- **Contoh tandingan (`No such file or directory` untuk `net.bridge.bridge-nf-call-iptables`):** Modul kernel `br_netfilter` belum dimuat, jadi `/proc/sys/net/bridge/` tidak ada. Load dulu lewat `/etc/modules-load.d/br_netfilter.conf`.

#### I. Verifikasi & Pemecahan Masalah
- Verifikasi pengaturan langsung di `procfs`: `cat /proc/sys/vm/swappiness`.
- Abaikan kunci yang hilang dalam skrip jika opsional: `sysctl -e`.

#### J. Penemuan & Transfer
- `man 8 sysctl`, `man 5 sysctl.d`, inti `Documentation/admin-guide/sysctl/`.

---

## 8. Bahasa Konfigurasi

### 8.1 File Unit `systemd` (`/etc/systemd/system/*.service`)

**Tata Bahasa Tingkat Karakter & Tingkat Semantik:**
Header `[Section]` bergaya INI (`[Unit]`, `[Service]`, `[Install]`) berisi arahan `Key=Value`; `#` atau `;` di awal baris menunjukkan komentar.

```ini
[Unit]
Description=SEA Worker Instance %i
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
ExecStart=
ExecStart=/usr/bin/python3 -m http.server 8080 --bind 127.0.0.1
Restart=on-failure
MemoryMax=128M

[Install]
WantedBy=multi-user.target
```


- **Jenis & Kutipan Data:** Boolean (`yes`/`no`/`true`/`false`), durasi (`5s`, `10min`), ukuran byte (`128M`, `2G`), persentase (`50%`). `ExecStart=` memerlukan **jalur absolut** (tidak ada pencarian `$PATH`, tidak ada pipa shell `|` kecuali dipanggil melalui `/bin/sh -c '...'`).
- **Reset Daftar Nilai Kosong (`ExecStart=`):** Perintah yang menerima daftar (`ExecStart=`, `CapabilityBoundingSet=`, `ReadWritePaths=`) **tambahkan** di seluruh drop-in. Menetapkan nilai kosong (`ExecStart=`) pada barisnya sendiri di drop-in `/etc/systemd/system/foo.service.d/override.conf` **menghapus** vendor `ExecStart=` sebelum menyetel perintah baru!
- **Penentu (`%`):**
  - `%i`: Nama instance yang di-escape dalam unit templat (`sea-worker@8080.service` → `8080`).
  - `%I`: Nama instance yang tidak lolos.
  - `%n`: Nama unit lengkap (`sea-worker@8080.service`).
  - `%u`: Nama `User=` yang dikonfigurasi.
- **Cakupan & Prioritas:** `/etc/systemd/system/` (admin, tertinggi) > `/run/systemd/system/` (runtime) > `/usr/lib/systemd/system/` (paket vendor). Drop-in di `<unit>.d/*.conf` digabungkan dalam urutan leksikal di atas unit dasar.
- **Perilaku Validasi & Kesalahan:** `sudo systemd-analyze verify /etc/systemd/system/myapp.service`. Arahan yang tidak valid dicatat ke `journald` dan diabaikan; `ExecStart=` yang hilang membuat unit gagal.

### 8.2 `sysctl.d` (`/etc/sysctl.d/*.conf`) & `journald.conf`

- **`sysctl.d`:** `key = value` berorientasi garis (spasi di sekitar `=` opsional; komentar `#` atau `;`). Tombol bertitik memetakan `/` ke `.` di bawah `/proc/sys/`. File di `/etc/sysctl.d/`, `/run/sysctl.d/`, dan `/usr/lib/sysctl.d/` digabungkan dalam **urutan nama file leksikal** (`99-custom.conf` menggantikan `10-default.conf`). Divalidasi melalui `sudo sysctl --system`.
- **`journald.conf` (`/etc/systemd/journald.conf`):** INI bagian `[Journal]` (`Storage=persistent`, `SystemMaxUse=1G`, `MaxRetentionSec=1month`, `Compress=yes`). Dimuat ulang melalui `sudo systemctl restart systemd-journald`.

---

## 9. Instalasi dan Implementasi

```bash
# 1. Create a hardened systemd service unit with cgroup v2 limits & sandboxing
sudo tee /etc/systemd/system/sea-worker.service >/dev/null <<'EOF'
[Unit]
Description=SEA Isolated Worker Service
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
DynamicUser=yes
ExecStart=/usr/bin/python3 -m http.server 8080 --bind 127.0.0.1
Restart=on-failure
RestartSec=3s

# cgroups v2 Resource Limits
MemoryMax=128M
CPUQuota=50%
TasksMax=32

# Namespace & Capability Hardening
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
CapabilityBoundingSet=

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now sea-worker.service

# 2. Persistent sysctl tuning
sudo tee /etc/sysctl.d/99-sea-tuning.conf >/dev/null <<'EOF'
net.ipv4.ip_forward = 0
vm.swappiness = 10
EOF
sudo sysctl --system
```


---

## 10. Verifikasi dan Validasi

```bash
# 1. Validate unit syntax and security posture
sudo systemd-analyze verify /etc/systemd/system/sea-worker.service
systemd-analyze security sea-worker.service | tail -n 5

# 2. Verify cgroup v2 hierarchy & active limits
systemctl status sea-worker.service
cat /sys/fs/cgroup/system.slice/sea-worker.service/memory.max

# 3. Verify journald logs and sysctl state
journalctl -u sea-worker.service -n 10 --no-pager
sysctl vm.swappiness
```


---

## 11. Pemecahan masalah

### Alur Kerja Diagnostik 10 Langkah
1. Periksa kesehatan boot/sistem secara keseluruhan: `systemctl is-system-running` dan `systemctl --failed`.
2. Periksa status unit yang gagal: `systemctl status <unit> -l --no-pager`.
3. Baca log terstruktur untuk unit: `journalctl -u <unit> -b -p err..info`.
4. Verifikasi konfigurasi gabungan file unit (termasuk drop-in): `systemctl cat <unit>`.
5. Validasi sintaks unit: `systemd-analyze verify <unit>`.
6. Periksa waktu booting & kemacetan: `systemd-analyze blame` dan `systemd-analyze critical-chain`.
7. Periksa cgroup OOM kill: `journalctl -k | grep -i -E 'oom|killed process'` atau `cat /sys/fs/cgroup/system.slice/<unit>/memory.events`.
8. Periksa penolakan MAC:
   - **RHEL (SELinux):** `ausearch -m avc -ts recent` atau `grep AVC /var/log/audit/audit.log`.
   - **Debian/Ubuntu (AppArmor):** `aa-status` dan `journalctl -k | grep apparmor`.
9. Periksa nilai `sysctl`: `sysctl -a | grep <key>`.
10. Pemulihan boot: Jika `fstab` atau `initramfs` gagal, boot ke `systemd.unit=rescue.target` atau `rd.break` (RHEL) / `init=/bin/bash` (GRUB) untuk memperbaikinya.

### Mode Kegagalan Umum

| Modus Kegagalan | Akar Penyebab | Resolusi |
| :--- | :--- | :--- |
| **Layanan `systemd` gagal dengan `203/EXEC`** | Biner `ExecStart=` hilang, tidak dapat dieksekusi, kesalahan buruk, atau diblokir oleh SELinux/AppArmor. | Verifikasi jalur, `+x`, dan `restorecon` / `aa-status`. |
| **Layanan dimatikan dengan `OOMKilled` (`Result=oom-kill`)** | Melebihi `MemoryMax=` di cgroup v2 atau RAM host habis. | Periksa `memory.events` (`oom_kill`), naikkan `MemoryMax=`, atau perbaiki kebocoran memori aplikasi. |
| **Docroot `nginx` khusus `/srv/web` mengembalikan `403 Forbidden` di RHEL** | Konteks SELinux adalah `var_t`, bukan `httpd_sys_content_t`. | `semanage fcontext -a -t httpd_sys_content_t "/srv/web(/.*)?" && restorecon -Rv /srv/web`. |
| **`sysctl --system` gagal saat boot untuk `net.bridge.*`** | Modul `br_netfilter` dimuat *setelah* `systemd-sysctl.service`. | Tambahkan `br_netfilter` ke `/etc/modules-load.d/` sehingga dimuat sebelum `sysctl`. |

---

## 12. Keamanan

- **`systemd` Unit Sandboxing:** Selalu aktifkan `NoNewPrivileges=yes`, `ProtectSystem=strict`, `ProtectHome=yes`, `PrivateTmp=yes`, `ProtectKernelTunables=yes`, `ProtectKernelModules=yes`, dan kosongkan `CapabilityBoundingSet=` untuk layanan yang tidak memiliki hak istimewa.
- **Jangan Pernah Menonaktifkan SELinux/AppArmor Secara Permanen:** Pengaturan `SELINUX=disabled` menghapus perlindungan MAC kernel dan memaksa pelabelan ulang sistem file penuh jika diaktifkan kembali. Gunakan `setenforce 0` (Permisif) sementara *hanya* untuk menangkap penolakan AVC dan memperbaiki kebijakan/konteks.
- **`sysctl` Kernel Hardening:** Aktifkan `kernel.kptr_restrict=2`, `kernel.dmesg_restrict=1`, `net.ipv4.conf.all.rp_filter=1`, dan `fs.suid_dumpable=0`.

---

## 13. Rekayasa Lanjutan

- **Observabilitas eBPF (`bpftrace` / BCC):** Teknisi produksi memasang probe eBPF ke titik jejak kernel (`syscalls:sys_enter_openat`, `tcp:tcp_retransmit_skb`) dengan overhead mendekati nol (<1% CPU) tanpa memuat modul kernel `.ko` pihak ketiga yang tidak aman.
- **Informasi Kios Tekanan (PSI):** cgroups v2 mengekspos `/sys/fs/cgroup/.../cpu.pressure`, `memory.pressure`, dan `io.pressure`, sehingga memungkinkan `systemd-oomd` untuk secara proaktif membunuh cgroup yang melarikan diri *sebelum* seluruh host membeku karena serangan.

---

## 14. Laboratorium Praktek

### Lab B4.1: Namespace, Batas cgroups v2, Drop-In `systemd`, dan Injeksi Kesalahan

1. **Tujuan pembelajaran:** Membuat namespace Linux terisolasi secara manual dengan `unshare`, menerapkan batas memori cgroup v2 melalui `systemd-run`, dan mendiagnosis unit yang sengaja rusak + kesalahan `sysctl`.
2. **Pengetahuan yang dibutuhkan:** Bagian 3, 5, 7, 8, dan 11.
3. **Lingkungan yang diperlukan:** Linux VM (kernel 5.x/6.x dengan hierarki terpadu cgroups v2) dan `systemd`.
4. **Topologi sistem:** Host tunggal `systemd` + cgroups v2 + namespace `unshare`.
5. **Rencana penamaan:** `sea-worker.service` (dari Bagian 9) dan unit sementara `sea-memtest`.
6. **Kondisi awal:** Akses root/sudo.
7. **Tugas:**
   - **Tugas A (Isolasi Namespace Manual):** Jalankan `sudo unshare --pid --fork --mount-proc --uts bash` -> di dalam shell, jalankan `hostname isolated-box && ps aux`. Amati PID 1 adalah `bash` dan nama host diubah tanpa mempengaruhi host. KELUAR.
   - **Tugas B (Batas Memori cgroups v2):** Jalankan `sudo systemd-run --unit=sea-memtest -p MemoryMax=32M python3 -c "a = 'x' * (64 * 1024 * 1024)"` dan periksa `systemctl status sea-memtest` dan `journalctl -u sea-memtest`.
   - **Tugas C (Systemd Drop-in):** Jalankan `sudo systemctl edit sea-worker.service` (atau buat `/etc/systemd/system/sea-worker.service.d/override.conf`) untuk menyetel `MemoryMax=256M`, lalu `systemctl daemon-reload && systemctl show sea-worker.service -p MemoryMax`.
8. **Perilaku yang diharapkan:** Tugas A mengisolasi PID dan nama host. Tugas B memicu cgroup v2 OOM killer (`oom-kill`). Tugas C memperbarui `MemoryMax` ke `268435456` tanpa mengedit file vendor/unit dasar.
9. **Perintah verifikasi & keluaran yang diharapkan:**
   - `systemctl show sea-worker.service -p MemoryMax` -> `MemoryMax=268435456`.
   - `journalctl -u sea-memtest -n 10` -> menampilkan `oom-kill` / `Main process exited`.
10. **Skenario kegagalan (Injeksi Kesalahan):**
    - Kesalahan 1: Di `sea-worker.service`, ubah `ExecStart=` menjadi `/usr/bin/nonexistent`, jalankan `systemctl daemon-reload && systemctl restart sea-worker.service` -> diagnosis `status=203/EXEC` melalui `systemctl status` dan `journalctl -u sea-worker`.
    - Kesalahan 2: Mask `sea-worker.service` (`sudo systemctl mask sea-worker`), coba `sudo systemctl start sea-worker` -> amati `Unit sea-worker.service is masked`.
11. **Panduan pemecahan masalah sistematis:** Ikuti Bagian 11 langkah 2–5 (`systemctl status`, `journalctl -u`, `systemctl cat`, `systemd-analyze verify`).
12. **Pembersihan dan pemulihan:** `sudo systemctl unmask sea-worker.service && sudo systemctl disable --now sea-worker.service`, `sudo rm -rf /etc/systemd/system/sea-worker.service* /etc/sysctl.d/99-sea-tuning.conf`, `sudo systemctl daemon-reload && sudo sysctl --system`.
13. **Eksperimen lebih lanjut:** Jalankan `systemd-analyze plot > boot.svg` atau `systemd-analyze critical-chain` untuk membuat profil latensi booting host.

---

## 15. Penilaian

| Tingkat | Soal/Tugas Kompetensi | Jawaban yang Diharapkan/Kriteria Verifikasi |
| :--- | :--- | :--- |
| **Level 1 (Ingat)** | Apa peran `initramfs` selama urutan boot Linux? | Menyediakan driver ruang pengguna awal (NVMe, RAID, LVM, LUKS) dan skrip yang diperlukan untuk mencari dan memasang sistem file `/` yang sebenarnya sebelum `switch_root` ke PID 1. |
| **Level 2 (Pemahaman)** | Mengapa `Wants=` dan `Requires=` dalam file unit `systemd` tidak menjamin pesanan startup, dan arahan mana yang mengontrol pemesanan? | `Wants=`/`Requires=` hanya menentukan *persyaratan* dependensi; Kontrol `Before=` dan `After=` *pemesanan*. Tanpa mereka, `systemd` memulai unit secara paralel. |
| **Tingkat 3 (Aplikasi)** | Tulis perintah `journalctl` untuk hanya menampilkan log tingkat `err` atau lebih tinggi dari `sshd.service` sejak boot sebelumnya dalam format JSON. | `journalctl -u sshd.service -b -1 -p err -o json-pretty` |
| **Level 4 (Analisis)** | Seorang insinyur menyetel `nofile 65536` di `/etc/security/limits.conf`, namun `nginx.service` masih gagal dengan `Too many open files` di `1024`. Mengapa? | `/etc/security/limits.conf` diterapkan oleh `pam_limits.so` hanya untuk sesi login PAM, bukan layanan sistem `systemd`. Setel `LimitNOFILE=65536` di drop-in `systemd`. |
| **Level 5 (Sintesis)** | Rancang cetak biru isolasi produksi dan observabilitas untuk host Linux multi-layanan yang menjalankan daemon pekerja tidak tepercaya. | Gunakan unit `systemd` dengan `DynamicUser=yes`, `ProtectSystem=strict`, `PrivateTmp=yes`, `CapabilityBoundingSet=` kosong, cgroups v2 `MemoryMax=`/`CPUQuota=`/`TasksMax=`, penegakan SELinux/AppArmor, persisten `journald` dengan batasan ukuran, dan pemantauan titik jejak eBPF. |

---

## 16. Referensi

1. **Linux `man-pages`**: `systemd(1)`, `systemctl(1)`, `journalctl(1)`, `systemd.unit(5)`, `systemd.service(5)`, `systemd.exec(5)`, `sysctl(8)`, `sysctl.d(5)`, `cgroups(7)`, `namespaces(7)`, `unshare(1)`, `bpf(2)`
2. **Dokumentasi Kernel Linux**: *Grup Kontrol v2* (`Documentation/admin-guide/cgroup-v2.rst`) — https://docs.kernel.org/admin-guide/cgroup-v2.html
3. **Dokumentasi Hulu systemd**: https://systemd.io/
4. **Dokumentasi Resmi eBPF**: https://ebpf.io/what-is-ebpf/
5. **Dokumentasi Red Hat Enterprise Linux 9**: *Menggunakan SELinux* & *Mengelola Layanan Systemd*
6. **Dokumentasi Ubuntu / Debian**: *AppArmor* (`man 7 apparmor`) & `initramfs-tools(8)`
