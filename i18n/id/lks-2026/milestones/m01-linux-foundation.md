---
i18n:
  source: lks-2026/milestones/m01-linux-foundation.md
  source_hash: 0fada5dcfb96
  status: translated
---

# Tonggak Pencapaian 01: Landasan Linux di Seluruh Armada 6 VM

## A. Tujuan Pembelajaran

Pada akhir pencapaian ini, Anda akan dapat:

1. Jelaskan batasan kernel/ruang pengguna Linux, panggilan sistem (instruksi `syscall`), sistem file virtual (`/proc`, `/sys`, `/dev`), dan Filesystem Hierarchy Standard (FHS).
2. Kelola proses, unit `systemd`, dependensi layanan, dan log `journald` terpusat di seluruh sistem Debian 12 (Bookworm).
3. Konfigurasikan pengguna POSIX, grup, kepemilikan file (`chown`), dan izin oktal/simbolis (`chmod`, `umask`, setuid/setgid/sticky bit) mengikuti prinsip hak istimewa paling rendah.
4. Mengelola paket Debian (`apt`, `dpkg`), variabel lingkungan Bash dan aturan kutipan/penguraian, autentikasi berbasis kunci OpenSSH, nama host (`hostnamectl`), dan sinkronisasi waktu `Asia/Jakarta` (`timedatectl`) di keenam VM (`100`–`105`).

---

## B.Prasyarat

- Penyelesaian **Milestone 00**: Semua 6 VM Debian 12 Bookworm (`100`–`105`: `fw`, `int-mail`, `web-lb`, `web-01`, `web-02`, `client`) di-boot dengan snapshot `baseline-clean` dan dilampirkan ke `vmbr1` (`INT-MGMT`) di `ens18`.
- Konsol Proxmox atau akses root sementara ke setiap VM.
- Keakraban dasar dengan menavigasi direktori di shell.

---

## C. Landasan Konseptual

### Ruang Kernel vs. Ruang Pengguna

CPU x86_64 modern menerapkan cincin hak istimewa perangkat keras:
- **Ring 0 (Kernel Space)**: Menjalankan kernel Linux (`vmlinuz`), driver perangkat, manajemen memori, tumpukan jaringan, dan penjadwal dengan akses perangkat keras tidak terbatas.
- **Ring 3 (Userspace)**: Menjalankan program pengguna (`bash`, `sshd`, `systemd`, `nginx`, `python3`) di dalam ruang alamat virtual yang terisolasi.

Proses ruang pengguna **tidak dapat** secara langsung membaca sektor disk, mengirim paket jaringan, atau membuka file. Itu harus meminta kernel untuk melakukan tindakan melalui **Panggilan Sistem (syscall)** — misalnya, `openat()`, `read()`, `write()`, `execve()`, `socket()`, `fork()`/`clone()`.

### Standar Hierarki Sistem File (FHS) di Debian 12

| Jalur | Tujuan | Contoh Utama |
| :--- | :--- | :--- |
| `/` | Akar pohon VFS terpadu | Semuanya dipasang di bawah `/` |
| `/bin`, `/sbin` | Symlink ke `/usr/bin`, `/usr/sbin` (digabung-usr di Debian 12) | Biner pengguna & admin penting (`ip`, `ls`, `systemctl`) |
| `/etc` | File konfigurasi statis khusus host | `/etc/hostname`, `/etc/ssh/sshd_config`, `/etc/apt/sources.list` |
| `/var` | Data runtime variabel (log, cache, database, spool) | `/var/log/journal/`, `/var/lib/apt/`, `/var/cache/` |
| `/proc` | `procfs` — antarmuka kernel virtual/status proses | `/proc/cpuinfo`, `/proc/sys/net/ipv4/ip_forward`, `/proc/<pid>/fd/` |
| `/sys` | `sysfs` — hierarki perangkat kernel, driver, dan antarmuka jaringan | `/sys/class/net/ens18/address` |
| `/dev` | `devtmpfs` — node perangkat untuk perangkat keras blok/char | `/dev/sda`, `/dev/null`, `/dev/urandom` |
| `/run` | `tmpfs` — PID runtime yang mudah menguap, soket, dan file kunci | `/run/sshd.pid`, `/run/systemd/journal/socket` |

### `systemd` (PID 1) & Siklus Hidup Proses

Ketika kernel selesai melakukan booting, kernel akan mengeksekusi `/sbin/init` (dihubungkan dengan `/lib/systemd/systemd`) sebagai **PID 1**. `systemd` memasang sistem file virtual, memulai target (`multi-user.target`), mengelola unit layanan (`ssh.service`, `systemd-journald.service`, `systemd-hostnamed.service`, `systemd-timedated.service`), memulai ulang daemon yang gagal, dan menuai proses zombie yang tidak ada lagi.

---

## D. Mekanisme Internal

### 1. Bagaimana Perintah Dieksekusi (`fork` + `execve` + `wait4`)

Saat Anda mengetik `ls -la /etc` di Bash:
1. **Tokenisasi & Ekspansi**: Bash membagi kata pada `IFS`, menghapus tanda kutip, memperluas `$VAR` dan gumpalan (`*`), dan menyiapkan pipa/pengalihan.
2. **`clone()` / `fork()`**: Bash meminta kernel untuk membuat proses anak dengan tabel halaman copy-on-write (CoW).
3. **`execve("/usr/bin/ls", ["ls", "-la", "/etc"], envp)`**: Anak mengganti ruang alamatnya dengan biner ELF `/usr/bin/ls` dan linker dinamis `/lib64/ld-linux-x86-64.so.2`.
4. **Syscall di dalam `ls`**: `openat("/etc")`, `getdents64()` (membaca entri direktori), `statx()` (membaca metadata inode: UID, GID, mode, ukuran), `write(1, ...)` (menulis ke deskriptor file 1 / stdout), dan `exit_group(0)`.
5. **`wait4()`**: Parent Bash menerima `SIGCHLD`, mengumpulkan status keluar `0` ke `$?`, dan mencetak perintah berikutnya.

### 2. Inode POSIX, Bit Kepemilikan & Izin

Setiap file diwakili oleh **inode** yang berisi metadata (`uid`, `gid`, `mode`, stempel waktu, penunjuk blok data) — *bukan* nama file (nama file ada di entri direktori). Mode izin 12-bit terdiri dari:
- **Bit khusus (3 bit)**: `4` (setuid), `2` (setgid), `1` (bit lengket `/tmp` = `1777`).
- **Pemilik / Grup / Lainnya (9 bit)**: `r=4`, `w=2`, `x=1`. Untuk direktori, `x` berarti *lintas/pencarian*, bukan mengeksekusi.

### 3. `dpkg` vs.`apt`

- **`dpkg`** adalah alat paket tingkat rendah yang membongkar `.deb` (arsip `ar` berisi `control.tar` dan `data.tar`), menjalankan skrip pengelola `preinst`/`postinst`, dan pembaruan `/var/lib/dpkg/status`. Ini **tidak** menyelesaikan ketergantungan jarak jauh.
- **`apt`** (`apt-get` / `apt-cache`) mengambil file indeks `Packages` dari repositori, menghitung grafik ketergantungan menggunakan pemecah ketergantungan, mengunduh file `.deb` ke `/var/cache/apt/archives/`, dan memanggil `dpkg` dalam topologi memesan.

---

## E. Arsitektur

```mermaid
flowchart TB
    subgraph US["Userspace (Ring 3)"]
        BASH["Bash Shell"]
        SSHD["sshd.service"]
        APT["apt / dpkg"]
        SYSD["systemd (PID 1)"]
        DBUS["D-Bus (hostnamed / timedated)"]
        JRNL["systemd-journald"]
    end

    subgraph SCI["System Call Interface (syscall)"]
        SC["openat() | read() | write() | execve() | clone() | sethostname() | clock_settime()"]
    end

    subgraph KS["Linux Kernel Space (Ring 0)"]
        VFS["VFS Layer (ext4, procfs, sysfs, tmpfs)"]
        SCHED["EEVDF / CFS Process Scheduler"]
        MM["Virtual Memory Manager (Page Tables)"]
        NET["Network Stack (TCP/IP, Netfilter)"]
    end

    BASH --> SC
    SSHD --> SC
    APT --> SC
    SYSD --> SC
    DBUS --> SC
    JRNL --> SC
    SC --> VFS
    SC --> SCHED
    SC --> MM
    SC --> NET
```


---

## F. Primitif Sistem Operasi dan Proses
Mengadministrasikan armada server produksi menuntut pemahaman mendalam tentang bagaimana kernel Linux memediasi eksekusi userspace dan akses perangkat keras:
- **Gerbang Panggilan Sistem (`Syscall`)**: Trap CPU yang diberlakukan perangkat keras yang mentransisikan eksekusi kode dari userspace Ring 3 tanpa hak istimewa ke mode supervisor Ring 0 dengan hak istimewa penuh. Setiap akses file, pembuatan proses, operasi soket jaringan, dan pemetaan memori wajib melewati gerbang syscall (`read`, `write`, `clone`, `execve`).
- **Init dan Pengawasan Proses (`PID 1`)**: Proses userspace primordial yang dilahirkan langsung oleh kernel setelah me-mount root filesystem (`systemd`). PID 1 menginisialisasi daemon sistem, mengadopsi dan membersihkan (reap) proses yatim (orphan) untuk mencegah kehabisan tabel proses akibat zombie, dan mengawasi layanan yang crash.
- **Inode Sistem File (`Inode`)**: Struktur indeks metadata tingkat rendah pada disk (`ext4`, `xfs`). Inode menyimpan tipe file, kepemilikan UID/GID, izin akses, triplet stempel waktu (`atime`, `mtime`, `ctime`), dan pointer extent blok data, yang sepenuhnya terpisah dari nama file direktori yang dibaca manusia.
- **Deskriptor File (`FD`)**: Handle integer per proses yang dialokasikan secara monoton dan dikelola dalam tabel proses kernel (`0` untuk `stdin`, `1` untuk `stdout`, `2` untuk `stderr`). Deskriptor mengindeks representasi file terbuka, soket domain Unix, pipa (pipe), dan aliran jaringan TCP/UDP.
- **Berkas Unit Deklaratif (`Unit File`)**: File konfigurasi deklaratif bergaya INI yang berlokasi di `/lib/systemd/system/` (default vendor) dan `/etc/systemd/system/` (penimpaan admin) yang menentukan ketergantungan daemon, batas cgroup, perilaku restart, dan pemicu soket.
- **Logging Biner Terstruktur (`Journald`)**: Subsistem logging (`systemd-journald`) yang mencegat aliran stdout/stderr dari unit terkelola, ring buffer log kernel, dan soket syslog, menyimpannya ke dalam file biner terindeks yang tahan manipulasi di `/var/log/journal/`.
- **System Message Bus (`D-Bus`)**: Bus komunikasi antar-proses yang menghubungkan alat administrasi (`hostnamectl`, `timedatectl`, `systemctl`) ke daemon sistem berhak istimewa (`systemd-hostnamed`, `systemd-timedated`) melalui soket domain Unix.

---

## G. Anatomi Komando

Setiap perintah utama dalam pencapaian ini dianalisis menggunakan **10-Bagian Pedagogi Perintah (A–J)**.

### Perintah 1: `hostnamectl` (Kernel & Manajemen Nama Host Statis)

#### A. Masalah & Motivasi
Menulis `/etc/hostname` secara manual hanya mengubah file pada disk; kernel Linux yang sedang berjalan (`utsname.nodename`), `systemd`, dan `journald` terus melaporkan nama host lama hingga reboot atau panggilan manual `hostname`. `hostnamectl` secara atom memperbarui namespace UTS aktif kernel dan `/etc/hostname` persisten (ditambah `/etc/machine-info` opsional) melalui satu transaksi D-Bus.

#### B. Identitas Perintah
- **Biner**: `/usr/bin/hostnamectl` (bagian dari paket `systemd` di Debian 12 dan RHEL 9).
- **Mekanisme**: Berkomunikasi melalui sistem D-Bus (`/run/dbus/system_bus_socket`) dengan `systemd-hostnamed.service`, yang memanggil syscall `sethostname(2)` dan memperbarui `/etc/hostname`.
- **Hak Istimewa**: Kueri baca berfungsi sebagai pengguna mana pun; mutasi (`set-hostname`) memerlukan `root` (`sudo`) atau otorisasi Polkit.

#### C. Tata Bahasa Sintaksis

```text
hostnamectl [OPTIONS...] [status]
hostnamectl [OPTIONS...] set-hostname <NAME> [--static|--transient|--pretty]
hostnamectl [OPTIONS...] hostname [NAME]
```


#### D. Penjelasan Token demi Token

```bash
sudo hostnamectl set-hostname "fw.nusantara.id" && hostnamectl --static
```


| Token / Karakter | Kategori | Arti & Efek Shell/Kernel |
| :--- | :--- | :--- |
| `sudo` | Pembungkus Hak Istimewa | Meningkatkan EUID menjadi `0` (`root`) per `/etc/sudoers`. |
| `hostnamectl` | Biner | Memanggil `/usr/bin/hostnamectl`. |
| `set-hostname` | Sub-perintah | Menginstruksikan `systemd-hostnamed` untuk menyetel nama host statis, sementara, dan cantik. |
| `"fw.nusantara.id"` | String yang Dikutip Arg | Tanda kutip ganda (`"..."`) meneruskan string FQDN literal; titik (`.`) label DNS terpisah (`fw` + `nusantara` + `id`). |
| `&&` | Operator Cangkang | Menjalankan verifikasi hanya baca jika `set-hostname` keluar dari `0`. |
| `--static` | Bendera Panjang | Hanya mencetak nama host statis yang disimpan di `/etc/hostname` (berguna dalam skrip). |

#### E. Analisis Keputusan Rekayasa
- **Mengapa `hostnamectl` dan bukan `hostname <name>`?**: `hostname` hanya memanggil `sethostname(2)` di memori kernel—perubahan akan hilang saat reboot. `hostnamectl` memperbarui memori kernel dan `/etc/hostname` secara atom.
- **Mengapa FQDN (`fw.nusantara.id`) dan bukan nama pendek (`fw`)?**: Layanan dalam pencapaian selanjutnya (sertifikat BIND9, OpenLDAP, Postfix, TLS) memerlukan resolusi FQDN yang konsisten di seluruh `hostname -f` dan log.

#### F. Semantik I/O
- **Stdout**: `status` mencetak ringkasan multi-baris (nama host statis, nama Ikon, Sasis, ID Mesin, OS, Kernel); `--static` mencetak satu baris (`fw.nusantara.id`).
- **Stderr**: Kesalahan otorisasi D-Bus atau Polkit (`Access denied`).
- **Efek Samping**: Menulis `/etc/hostname` (mode `0644`), memperbarui kernel `utsname` (`/proc/sys/kernel/hostname`), dan memberi tahu `systemd-journald`.
- **Kode Keluar**: `0` jika berhasil; bukan nol (`1`) pada karakter yang tidak valid atau hak istimewa tidak mencukupi.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
sudo hostnamectl set-hostname "fw.nusantara.id"
hostnamectl
cat /etc/hostname
```

Diharapkan: `Static hostname: fw.nusantara.id` dalam keluaran `hostnamectl` dan `fw.nusantara.id` dalam `/etc/hostname`.

#### H. Variasi & Contoh Kontra
- **Pendek vs. Cantik**: `hostnamectl set-hostname --pretty "Nusantara Edge Firewall"` memperbarui `/etc/machine-info` tanpa melanggar aturan nama host DNS/POSIX.
- **Contoh tandingan**: Menempatkan garis bawah (`fw_01.nusantara.id`) pada nama host statis melanggar RFC 1123; `hostnamectl` menghapus atau menolak karakter yang tidak valid, dan Postfix/TLS nantinya akan gagal.

#### I. Verifikasi & Pemecahan Masalah
- Verifikasi: `hostname -f` dan `cat /proc/sys/kernel/hostname`.
- Jika `hostname -f` gagal dengan `Name or service not known`: pastikan `/etc/hosts` memetakan `127.0.1.1` atau IP host ke `fw.nusantara.id fw`.
- Jika `hostnamectl` hang : centang `systemctl status systemd-hostnamed dbus`.

#### J. Penemuan & Transfer
- `man hostnamectl`, `hostnamectl --help`
- Identik di Debian 12, Ubuntu 22.04/24.04, dan RHEL 9 / Rocky 9.

---

### Perintah 2: `timedatectl` (Jam Sistem, Zona Waktu & Kontrol NTP)

#### A. Masalah & Motivasi
Di seluruh infrastruktur terdistribusi 6-VM, validasi sertifikat TLS (`notBefore`/`notAfter`), replikasi Kerberos/LDAP, header email Postfix, dan korelasi log lintas host `journald` semuanya rusak jika jam menyimpang atau VM menggunakan zona waktu yang tidak cocok (`UTC` vs `WIB`). `timedatectl` memberikan kontrol terpadu atas symlink zona waktu, RTC (jam perangkat keras), dan sinkronisasi NTP.

#### B. Identitas Perintah
- **Biner**: `/usr/bin/timedatectl` (bagian dari paket `systemd`).
- **Mekanisme**: Pembicaraan melalui D-Bus ke `systemd-timedated.service`, yang mengelola `/etc/localtime` (symlink ke `/usr/share/zoneinfo/`), `/etc/timezone` (Debian), dan status klien NTP (`systemd-timesyncd` atau `chronyd`).
- **Hak Istimewa**: Status tidak memiliki hak istimewa; `set-timezone`, `set-ntp`, dan `set-time` memerlukan `root` (`sudo`).

#### C. Tata Bahasa Sintaksis

```text
timedatectl [OPTIONS...] [status]
timedatectl [OPTIONS...] set-timezone <TIMEZONE>
timedatectl [OPTIONS...] set-ntp <BOOL>
timedatectl [OPTIONS...] show [--property=PROP] [--value]
```


#### D. Penjelasan Token demi Token

```bash
sudo timedatectl set-timezone Asia/Jakarta && timedatectl show --property=Timezone --value
```


| Token / Karakter | Kategori | Arti & Efek Shell/Kernel |
| :--- | :--- | :--- |
| `sudo` | Pembungkus Hak Istimewa | Meningkatkan EUID menjadi `0`. |
| `timedatectl` | Biner | Memanggil `/usr/bin/timedatectl`. |
| `set-timezone` | Sub-perintah | Secara atomik menunjuk ulang `/etc/localtime` ke `/usr/share/zoneinfo/Asia/Jakarta`. |
| `Asia/Jakarta` | Pengidentifikasi Olson TZ | `/` memisahkan wilayah (`Asia`) dari kota (`Jakarta`) di database tzdata IANA (`WIB`, `UTC+0700`). |
| `&&` | Operator Cangkang | Menjalankan verifikasi hanya jika `set-timezone` keluar dari `0`. |
| `show` | Sub-perintah | Output `Key=Value` yang dapat dibaca mesin (hindari `grep`/`awk` yang rapuh pada tabel manusia). |
| `--property=Timezone` | Opsi Panjang + `=` | Memfilter keluaran ke properti `Timezone`. |
| `--value` | Bendera Panjang | Menghapus awalan `Timezone=`, hanya mencetak `Asia/Jakarta`. |

#### E. Analisis Keputusan Rekayasa
- **Mengapa `timedatectl set-timezone` dan bukan `ln -sf /usr/share/zoneinfo/... /etc/localtime`?**: Di Debian 12, `timedatectl` memperbarui `/etc/localtime` dan `/etc/timezone` secara konsisten dan memvalidasi bahwa file tzdata target benar-benar ada.
- **Mengapa menyimpan RTC perangkat keras dalam UTC?**: `timedatectl` menyimpan kernel/RTC dalam UTC dan menerapkan `Asia/Jakarta` (`+0700`) hanya di ruang pengguna (`glibc` `localtime_r()`), menghindari kerusakan DST/offset.

#### F. Semantik I/O
- **Stdout**: `status` menampilkan Waktu lokal, Waktu universal, Waktu RTC, Zona waktu, Jam sistem disinkronkan, dan status layanan NTP.
- **Stderr**: `Invalid time zone '...'` jika entri tzdata tidak ada.
- **Efek Samping**: Memperbarui symlink `/etc/localtime` dan `/etc/timezone`.
- **Kode Keluar**: `0` jika berhasil; `1` pada zona waktu tidak valid atau kesalahan izin.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
sudo timedatectl set-timezone Asia/Jakarta
timedatectl
date "+%Y-%m-%d %H:%M:%S %Z (%z)"
```

Diharapkan: `Time zone: Asia/Jakarta (WIB, +0700)` dan `date` berakhiran `WIB (+0700)`.

#### H. Variasi & Contoh Kontra
- **Cantumkan zona waktu yang valid**: `timedatectl list-timezones | grep Asia`
- **Aktifkan NTP**: `sudo timedatectl set-ntp true`
- **Contoh tandingan**: Menjalankan `sudo timedatectl set-time "2026-11-29 12:00:00"` sementara `NTP service: active` gagal dengan `Failed to set time: Automatic time synchronization is enabled`.

#### I. Verifikasi & Pemecahan Masalah
- Verifikasi symlink: `ls -l /etc/localtime` (harus mengarah ke `/usr/share/zoneinfo/Asia/Jakarta`).
- Periksa sinkronisasi NTP: `timedatectl timesync-status` (jika `systemd-timesyncd` diinstal) atau `chronyc tracking`.

#### J. Penemuan & Transfer
- `man timedatectl`, `timedatectl --help`
- Identik di Debian, Ubuntu, dan RHEL 9 / Rocky 9 (catatan: RHEL 9 menggunakan `chronyd` dan bukan `systemd-timesyncd` sebagai daemon NTP yang mendasarinya).

---

### Perintah 3: `install` & `journalctl` (Izin Atom & Inspeksi Log Terstruktur)

#### A. Masalah & Motivasi
Membuat direktori dengan `mkdir` diikuti oleh `chmod` dan `chown` meninggalkan jendela kondisi balapan dengan izin default yang terlalu permisif (`umask`). Sementara itu, membaca teks biasa `/var/log/syslog` mempersulit pemfilteran berdasarkan unit `systemd`, tingkat keparahan, atau rentang waktu. `install` membuat file/direktori secara atom dengan mode/pemilik yang tepat, dan `journalctl` menanyakan log biner terindeks `systemd-journald`.

#### B. Identitas Perintah
- `install`: `/usr/bin/install` (GNU `coreutils`).
- `journalctl`: `/usr/bin/journalctl` (`systemd`, dibaca `/var/log/journal/` atau `/run/log/journal/` melalui `libsystemd`).

#### C. Tata Bahasa Sintaksis

```text
install -d -m <OCTAL_MODE> -o <USER> -g <GROUP> <DIRECTORY>...
journalctl [-u UNIT] [-n LINES] [-p PRIO_MIN..PRIO_MAX] [--no-pager] [-f]
```


#### D. Penjelasan Token demi Token

```bash
sudo install -d -m 0750 -o root -g adm /var/log/nusantara && journalctl -u ssh.service -n 20 --no-pager -p warning..emerg
```


| Token / Karakter | Kategori | Arti & Efek Shell/Kernel |
| :--- | :--- | :--- |
| `install -d` | Biner + Bendera | Mode pembuatan direktori (`mkdir` + `chown` + `chmod` dalam satu alat). |
| `-m 0750` | Bendera + Oktal | `0` (tanpa bit khusus), `7` (pemilik `rwx`), `5` (grup `r-x`), `0` (`---` lainnya). |
| `-o root -g adm` | Pemilik + Grup | Menyetel UID `0` (`root`) dan GID `4` (`adm`, grup pembaca log Debian). |
| `/var/log/nusantara` | Jalur Arg | `/` memisahkan komponen direktori dari root `/`. |
| `&&` | Operator Cangkang | Menjalankan `journalctl` hanya jika `install` keluar dari `0`. |
| `-u ssh.service` | Filter Satuan | Memfilter entri jurnal di mana `_SYSTEMD_UNIT=ssh.service`. |
| `-n 20` | Batas Garis | Menampilkan 20 entri terbaru yang cocok. |
| `--no-pager` | Bendera Keluaran | Menulis langsung ke stdout alih-alih memunculkan `less`. |
| `-p warning..emerg` | Rentang Prioritas | `..` menentukan rentang tingkat keparahan inklusif dari `4` (`warning`) hingga `0` (`emerg`). |

#### E. Analisis Keputusan Rekayasa
- **Mengapa grup `adm`?**: Memungkinkan administrator non-root di `adm` (seperti `lksadmin`) memeriksa log tanpa akses root penuh `sudo`.
- **Mengapa `--no-pager` di saluran/skrip?**: Mencegah `journalctl` memblokir input `less` interaktif.

#### F. Semantik I/O
- `install`: Diam saat sukses (keluar dari `0`); mencetak `EACCES`/`ENOENT` ke stderr jika gagal (keluar dari `1`).
- `journalctl`: Menulis baris log yang diformat ke stdout; keluar dari `0` meskipun ada 0 baris yang cocok.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
stat /var/log/nusantara
journalctl -u ssh.service -n 5 --no-pager
```

Diharapkan: `Access: (0750/drwxr-x---) Uid: ( 0/ root) Gid: ( 4/ adm)`.

#### H. Variasi & Contoh Kontra
- **Ikuti log langsung**: `journalctl -u ssh.service -f`
- **Contoh tandingan**: Menjalankan `journalctl` sebagai pengguna yang tidak memiliki hak istimewa, bukan di `adm` atau `systemd-journal` hanya menampilkan log sesi milik pengguna tersebut, yang secara diam-diam menyembunyikan kesalahan daemon sistem.

#### I. Verifikasi & Pemecahan Masalah
- Verifikasi jurnal persisten: `journalctl --disk-usage` (harus menunjukkan `/var/log/journal/`, bukan `/run/log/journal/`).
- Verifikasi izin: `namei -l /var/log/nusantara`.

#### J. Penemuan & Transfer
- `man install`, `man journalctl`, `man 7 systemd.journal-fields`

---

## H. Anatomi Konfigurasi

### 1. Daemon OpenSSH: `/etc/ssh/sshd_config` & `/etc/ssh/sshd_config.d/*.conf`

#### Anatomi Tingkat Karakter

```text
# /etc/ssh/sshd_config.d/10-lks-hardening.conf
PermitRootLogin no
PasswordAuthentication no
PubkeyAuthentication yes
AllowGroups adm sudo
MaxAuthTries 3
```


| Karakter / Token | Peran Leksikal | Aturan & Jebakan yang Tepat |
| :--- | :--- | :--- |
| `#` | Komentar | Harus berupa karakter non-spasi pertama pada sebuah baris; semuanya ke `\n` diabaikan. |
| Spasi Putih (` ` atau `\t`) | Pembatas | Pisahkan kata kunci arahan dari argumennya, dan pisahkan beberapa nilai dalam arahan daftar (`AllowGroups adm sudo`). |
| `=` (opsional) | Pemisah Alternatif | OpenSSH menerima `Key Value` atau `Key=Value`, tetapi `Key Value` yang dipisahkan spasi adalah standar kanoniknya. |
| Kunci Tidak Peka Huruf | Aturan Kata Kunci | `PermitRootLogin` dan `permitrootlogin` diurai secara identik, meskipun CamelCase adalah standar. |
| Tidak ada `;` atau `{}` | Tata Bahasa Berorientasi Garis | Setiap arahan menempati satu baris yang diakhiri oleh `\n`. |

#### Anatomi Tingkat Semantik
- **Parser Lifecycle**: `sshd` membaca `/etc/ssh/sshd_config` dari atas ke bawah saat startup dan di `SIGHUP` (`systemctl reload ssh`).
- **Cakupan & Prioritas (KRITIS — Kemenangan Pertandingan Pertama)**: Tidak seperti kebanyakan konfigurasi Linux (di mana baris terakhir menang), `sshd_config` menggunakan **kemenangan pertandingan pertama**! Karena `/etc/ssh/sshd_config` Debian 12 memiliki `Include /etc/ssh/sshd_config.d/*.conf` di **atas** file, file di `sshd_config.d/` dievaluasi secara leksikografis (`10-` sebelum `50-`) *sebelum* file utama.
- **Validasi**: `sudo sshd -t` mem-parsing seluruh pohon konfigurasi tanpa memulai daemon (keluar dari `0` = valid; bukan nol dengan nama file/baris yang tepat jika ada kesalahan). `sudo sshd -T` membuang konfigurasi yang diselesaikan **efektif** setelah penggabungan kemenangan pertandingan pertama.
- **Runtime Effect**: `systemctl reload ssh.service` mengirimkan `SIGHUP` ke PID pendengar utama sehingga koneksi baru menggunakan aturan yang diperkeras sementara sesi SSH admin yang ada tetap aktif.
- **Keamanan**: Menonaktifkan `PermitRootLogin` dan `PasswordAuthentication` menghilangkan pemaksaan kata sandi dan memaksa jejak audit `lksadmin` -> `sudo` yang bertanggung jawab.

##### Bedah Rekayasa Petunjuk demi Petunjuk (`10-lks-hardening.conf`)

1. **`PermitRootLogin no`**
   - **Apa yang dikontrol:** Mencegah pengguna masuk langsung sebagai akun administrator `root` melalui SSH.
   - **Nilai yang diterima:** `yes`, `prohibit-password` (atau `without-password`), `forced-commands-only`, `no`.
   - **Mengapa nilai `no` wajib:** Login root langsung menghancurkan akuntabilitas—Anda tidak bisa mengetahui siapa yang menjalankan suatu perintah karena nama penggunanya selalu `root`. Mematikan login root memaksa insinyur masuk menggunakan akun pribadi atau akun admin khusus (`lksadmin`), mencatat jejak audit di `/var/log/auth.log` sebelum menaikkan hak akses lewat `sudo`.

2. **`PasswordAuthentication no`**
   - **Apa yang dikontrol:** Menonaktifkan verifikasi kata sandi teks polos melalui protokol SSH.
   - **Nilai yang diterima:** `yes` atau `no`.
   - **Perilaku bawaan:** `yes` pada instalasi Debian standar.
   - **PERINGATAN TERKUNCI KRITIS:** Jangan pernah menyetel `PasswordAuthentication no` sebelum memverifikasi bahwa kunci publik Anda (`~/.ssh/authorized_keys`) sudah terpasang dan berfungsi! Jika Anda mereload `sshd` tanpa kunci SSH yang siap, Anda akan terkunci permanen dari jaringan dan terpaksa memulihkannya lewat konsol fisik hypervisor.

3. **`PubkeyAuthentication yes`**
   - **Apa yang dikontrol:** Mengaktifkan autentikasi kunci kriptografi asimetris (RSA, ECDSA, Ed25519).
   - **Nilai yang diterima:** `yes` atau `no`.
   - **Perilaku bawaan:** `yes`.
   - **Mekanisme keamanan:** Klien menandatangani tantangan sesi menggunakan kunci privat; server memvalidasi tanda tangan tersebut terhadap kunci publik di `~/.ssh/authorized_keys`. Kunci privat tidak pernah dikirimkan melalui kabel jaringan.

4. **`AllowGroups adm sudo`**
   - **Apa yang dikontrol:** Menegakkan daftar putih grup UNIX yang diizinkan memulai sesi SSH.
   - **Nilai yang diterima:** Daftar nama grup yang dipisahkan spasi.
   - **Dampak operasional:** Pengguna mana pun yang daftar grupnya tidak memuat `adm` atau `sudo` akan langsung ditolak saat jabat tangan protokol, bahkan jika mereka memiliki kunci atau kata sandi yang sah.

5. **`MaxAuthTries 3`**
   - **Apa yang dikontrol:** Jumlah maksimum percobaan autentikasi yang gagal per koneksi SSH sebelum `sshd` memutus soket TCP secara paksa.
   - **Nilai yang diterima:** Bilangan bulat (bawaan adalah `6`).
   - **Manfaat keamanan:** Menggagalkan pemindai kamus otomatis dengan memutus serangan brute-force setelah 3 kali salah.

---

#### Variasi Bermakna & Pemecahan Masalah

- **Audit Konfigurasi Efektif:** Jalankan `sudo sshd -T | grep -E '(permitrootlogin|passwordauthentication|pubkeyauthentication)'` untuk melihat nilai sebenarnya yang diterapkan `sshd` setelah memproses seluruh berkas konfigurasi.
- **Validasi Sintaks:** Selalu uji dengan `sudo sshd -t` sebelum merestart `sshd`.

| Cuplikan Konfigurasi Rusak | Jenis Kegagalan Persis | Gejala Diagnostik / Pesan Galat yang Teramati | Akar Masalah & Perbaikan Tepat |
| :--- | :--- | :--- | :--- |
| `PasswordAuthentication no` sebelum menyalin kunci | Terkunci Total dari Jaringan | Muncul pesan `Permission denied (publickey)` saat mencoba login SSH. | Kunci publik belum disalin. Solusi: Masuk via konsol Proxmox (`qm terminal <vmid>`), pasang kunci dengan `ssh-copy-id`, baru aktifkan aturan. |
| `AllowGroups sudo` tanpa memasukkan `lksadmin` ke grup | Akses Ditolak | `Permission denied` meskipun kunci SSH valid. | Pengguna bukan anggota grup `sudo`. Solusi: Jalankan `usermod -aG sudo lksadmin`. |
| Menaruh konfigurasi di baris terbawah `/etc/ssh/sshd_config` | Arahan Diabaikan Diam-diam | Perubahan konfigurasi tampak tidak berpengaruh apa pun. | Aturan `sshd_config` menganut **First-Match-Wins**. Solusi: Letakkan berkas drop-in di `/etc/ssh/sshd_config.d/10-*.conf`. |

### 2. Sumber Paket APT: `/etc/apt/sources.list`

#### Anatomi Tingkat Karakter

```text
deb http://deb.debian.org/debian bookworm main non-free-firmware
deb http://security.debian.org/debian-security bookworm-security main non-free-firmware
```


| Karakter / Token | Peran Leksikal | Arti |
| :--- | :--- | :--- |
| `#` | Komentar | Menonaktifkan baris repositori. |
| ` ` (spasi) | Pemisah Bidang | Memisahkan `<type>` (biner `deb` vs sumber `deb-src`), `<uri>`, `<suite>`, dan `<components...>`. |
| `/` di URI & suite | Pemisah Jalur / Suite | `bookworm-security` atau `bookworm/updates` di URI keamanan. |

#### Anatomi Tingkat Semantik
- **Parser Lifecycle**: `apt-get update` membaca `/etc/apt/sources.list` dan `/etc/apt/sources.list.d/*.list` (atau file DEB822 `.sources` di Debian 12), mengunduh manifes `InRelease`, dan memverifikasi tanda tangan GPG terhadap `/etc/apt/trusted.gpg.d/` dan `/usr/share/keyrings/`.
- **Keamanan**: Jangan pernah menambahkan `trusted=yes` untuk melewati verifikasi tanda tangan GPG; APT akan menolak repositori yang tidak ditandatangani atau dirusak secara default.

---

## I. Implementasi Terpandu

Lakukan pelajaran ini di **semua 6 VM (`100`–`105`)** melalui `vmbr1` (`INT-MGMT`) atau konsol Proxmox:

### Pelajaran 1: Nama Host Standar, Zona Waktu & Peralatan Penting

1. **Memahami**: Log terdistribusi dan TLS/DNSSEC gagal saat jam menyimpang atau nama host bertabrakan.
2. **Implementasikan** (ganti `<host>` dengan `fw`, `int-mail`, `web-lb`, `web-01`, `web-02`, `client` di setiap VM):
   ```bash
   sudo hostnamectl set-hostname <host>.nusantara.id
   sudo timedatectl set-timezone Asia/Jakarta
   sudo apt-get update && sudo apt-get install -y sudo vim curl tcpdump dnsutils iproute2 netcat-openbsd strace
   ```
3. **Amati & Verifikasi**:
   ```bash
   hostnamectl --static
   date "+%Y-%m-%d %H:%M:%S %Z (%z)"
   ```
   Konfirmasikan `Asia/Jakarta` (`WIB (+0700)`).

### Pelajaran 2: Pengguna Admin dengan Hak Istimewa Terkecil & Otentikasi Kunci SSH

1. **Implementasikan** pada setiap VM:
   ```bash
   sudo adduser --gecos "" lksadmin
   sudo usermod -aG sudo,adm lksadmin
   ```
2. **Menerapkan Kunci SSH**: Dari workstation/host Proxmox Anda (`172.20.0.1`), salin kunci publik Ed25519 Anda (`ssh-keygen -t ed25519`) ke `/home/lksadmin/.ssh/authorized_keys` (`0700` di `.ssh`, `0600` di `authorized_keys`, dimiliki oleh `lksadmin:lksadmin`).
3. **Perkuat SSH**: Buat `/etc/ssh/sshd_config.d/10-lks-hardening.conf` (Bagian H), validasi dengan `sudo sshd -t`, dan muat ulang `sudo systemctl reload ssh`.
4. **Verifikasi**: Buka terminal *baru* dan masuk melalui `ssh lksadmin@<mgmt-ip>` sebelum menutup sesi konsol Anda.

### Pelajaran 3: Pencatatan `journald` yang Persisten

1. **Implementasikan**: Debian 12 defaultnya adalah `/var/log/journal` persisten jika direktorinya ada:
   ```bash
   sudo mkdir -p /var/log/journal
   sudo systemd-tmpfiles --create --prefix /var/log/journal
   sudo systemctl restart systemd-journald
   ```
2. **Verifikasi**: `journalctl --disk-usage` menunjukkan `/var/log/journal/` aktif.

---

## J. Verifikasi

Jalankan di masing-masing dari 6 VM:

```bash
hostname -f
timedatectl show --property=Timezone --value
id lksadmin
sudo sshd -t && systemctl is-active ssh systemd-journald
```


**Diharapkan**:
- FQDN: `fw.nusantara.id`, `int-mail.nusantara.id`, `web-lb.nusantara.id`, `web-01.nusantara.id`, `web-02.nusantara.id`, `client.nusantara.id`.
- Zona Waktu: `Asia/Jakarta`.
- `lksadmin` ada di grup `sudo` dan `adm`.
- `sshd -t` keluar dari `0`; `ssh` dan `systemd-journald` adalah `active`.

---

## K. Injeksi Kegagalan

1. **Kesalahan 1 (Izin Kunci SSH)**: Jalankan `chmod 0777 /home/lksadmin/.ssh` pada satu VM. Perhatikan bahwa `sshd` (`StrictModes yes`) secara diam-diam menolak autentikasi kunci publik dan mencatat `Authentication refused: bad ownership or modes for directory` di `journalctl -u ssh`.
2. **Kesalahan 2 (Drop-in `sshd_config` Rusak)**: Tambahkan direktif `InvalidOption yes` yang tidak valid ke `/etc/ssh/sshd_config.d/99-test.conf` dan jalankan `sshd -t` untuk mengamati penangkapan sintaksis sebelum memuat ulang.

---

## L. Pemecahan Masalah

1. **Tentukan gejala**: misalnya, `Permission denied (publickey)` di SSH.
2. **Periksa status layanan**: `systemctl status ssh`.
3. **Periksa log**: `journalctl -u ssh -n 50 --no-pager`.
4. **Verifikasi sintaks konfigurasi**: `sshd -T | grep -E 'permitroot|passwordauth|allowgroups|pubkey'` (menunjukkan konfigurasi gabungan *efektif*).
5. **Periksa izin file/dir**: `namei -l /home/lksadmin/.ssh/authorized_keys` (verifikasi setiap direktori induk dari `/` ke bawah!).
6. **Periksa kunci/grup pengguna**: `passwd -S lksadmin` dan `groups lksadmin`.
7. **Periksa ruang disk**: `df -h /var/log` (`/var` penuh memecah `journald` dan `apt`).
8. **Periksa integritas paket**: `dpkg --audit`.
9. **Uji dengan klien verbose**: `ssh -vvv lksadmin@<ip>`.
10. **Perbaiki & verifikasi**: Pulihkan `chmod 0700 ~/.ssh && chmod 0600 ~/.ssh/authorized_keys`, uji ulang login.

---

## M. Periksa Pengetahuan

1. **Level 1**: Apa itu PID 1 di Debian 12, dan apa yang terjadi jika PID 1 keluar?
   - *Jawab*: `systemd`; jika PID 1 keluar, kernel Linux langsung memicu kepanikan kernel (`Attempted to kill init!`).
2. **Level 2**: Mengapa `chmod 0644` pada direktori mencegah `cd` masuk meskipun baca (`r`) diaktifkan?
   - *Jawaban*: Melintasi direktori untuk menyelesaikan inode memerlukan bit eksekusi/pencarian (`x`); `r` hanya mengizinkan daftar nama file (`getdents64`).
3. **Level 3**: Mengapa `echo '$HOSTNAME'` mencetak `$HOSTNAME` secara literal sedangkan `echo "$HOSTNAME"` mencetak `fw.nusantara.id`?
   - *Jawaban*: Tanda kutip tunggal menekan semua ekspansi shell; tanda kutip ganda memungkinkan perluasan parameter `$` dan substitusi perintah `$(...)`.
4. **Level 4**: Anda menambahkan `PasswordAuthentication no` di bagian bawah `/etc/ssh/sshd_config`, namun login kata sandi masih berfungsi. Mengapa?
   - *Jawab*: `sshd_config` menggunakan semantik **kemenangan pertandingan pertama**, dan Debian 12 menempatkan `Include /etc/ssh/sshd_config.d/*.conf` di dekat bagian atas; drop-in sebelumnya (misalnya, `50-cloud-init.conf` cloud-init) menetapkan `PasswordAuthentication yes` terlebih dahulu.
5. **Level 5**: Bagaimana Anda dapat membuktikan dengan menggunakan `strace` file konfigurasi atau pustaka mana yang coba dibuka oleh biner yang gagal?
   - *Jawab*: `strace -f -e trace=openat <command>` menelusuri setiap panggilan sistem `openat()` dan nilai kembaliannya (`ENOENT` atau `EACCES`).

---

## N. Tantangan Praktis

Tulis skrip Bash yang sesuai dengan POSIX `/usr/local/sbin/fleet-health.sh` (dimiliki oleh `root:adm`, mode `0750`, diinstal dengan `install`) yang menghasilkan:
- FQDN (`hostnamectl --static`), versi kernel (`uname -r`), zona waktu (`timedatectl show --property=Timezone --value`), uptime, % penggunaan sistem file root, dan status aktif `ssh` dan `systemd-journald`.
Pastikan itu berjalan dengan bersih tanpa kesalahan dan ambil snapshot Proxmox `m01-foundation` di semua 6 VM.

---

## O. Kriteria Penerimaan

- [ ] Keenam VM memiliki FQDN unik (`fw`, `int-mail`, `web-lb`, `web-01`, `web-02`, `client` `.nusantara.id`) dan zona waktu `Asia/Jakarta`.
- [ ] `lksadmin` ada di seluruh 6 VM dengan keanggotaan `sudo` + `adm` dan login kunci Ed25519 terverifikasi.
- [ ] `PermitRootLogin no` dan `PasswordAuthentication no` aktif dan diverifikasi melalui `sshd -T`.
- [ ] `/var/log/journal` persisten aktif di semua 6 VM.

---

## P. Bacaan Lebih Lanjut

- Buku Panduan Administrator Debian — *Sistem Manajemen Paket Debian*: `https://debian-handbook.info/`
- Halaman Linux `man`: `syscalls(2)`, `systemd.unit(5)`, `sshd_config(5)`, `journalctl(1)`, `hostnamectl(1)`, `timedatectl(1)`, `bash(1)`, `chmod(1)`
- Standar Hierarki Sistem File (FHS 3.0): `https://refspecs.linuxfoundation.org/FHS_3.0/fhs/index.html`
