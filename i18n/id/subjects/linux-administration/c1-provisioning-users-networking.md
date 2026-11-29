---
i18n:
  source: subjects/linux-administration/c1-provisioning-users-networking.md
  source_hash: 51d7eb685908
  status: translated
---

# C1: Penyediaan Sistem, Identitas, Jaringan, Paket, dan Kontrol Akses

> **Kode Modul:** `SEA-C1`
> **Domain:** Administrasi Sistem Linux
> **Status:** Selesai
> **Prasyarat:** Kernel Linux & Proses Boot, Dasar-Dasar TCP/IP, Protokol DNS & DHCP

---

## 1. Pendahuluan dan Definisi Masalah

### 1.1 Masalahnya
Server bare-metal, mesin virtual, atau mesin virtual cloud yang baru dialokasikan mulai hidup sebagai kumpulan perangkat keras atau perangkat tervirtualisasi yang tidak dikonfigurasikan tanpa identitas organisasi, tanpa jam yang disinkronkan, tanpa kebijakan keterjangkauan jaringan, tanpa akun manusia atau layanan resmi, dan garis dasar perangkat lunak yang belum ditambal. **Penyediaan sistem dan administrasi dasar** adalah disiplin dalam mengubah mesin inert atau yang baru di-boot menjadi host produksi yang deterministik, dapat dijangkau, tersinkronisasi waktu, menerapkan identitas, dan dapat dipelihara.

Tanpa penyediaan standar dan manajemen siklus hidup:
- **Penyimpangan konfigurasi** menyebabkan host yang tampak identik berperilaku berbeda saat dimuat atau mengalami kegagalan.
- **Kemiringan jam** merusak tiket Kerberos, validasi sertifikat TLS, konsensus terdistribusi (Raft/Paxos), dan korelasi log.
- **Konfigurasi jaringan ad-hoc** menghasilkan perutean asimetris, resolusi DNS rusak, atau host tidak dapat dijangkau setelah reboot.
- **Manajemen pengguna dan hak istimewa yang tidak terkontrol** membuat akun menjadi yatim piatu, kredensial root bersama, dan akses `sudo` yang tidak diaudit.
- **Siklus hidup paket dan layanan yang tidak konsisten** membuat CVE yang diketahui tidak ditambal atau menyebabkan waktu henti yang tidak direncanakan selama peningkatan versi.

### 1.2 Ruang Lingkup Modul Ini
Modul ini mencakup siklus hidup administratif Hari-0 hingga Hari-2 yang lengkap dari host Linux di distribusi **Debian/Ubuntu** dan **keluarga RHEL (RHEL, Rocky, AlmaLinux, Fedora)**:
- **Penyediaan Hari-0:** Boot jaringan PXE/iPXE, penginstal tanpa pengawasan (Preseed/Autoinstall, Kickstart), dan `cloud-init`.
- **Identitas & Waktu Host:** Nama Host, `/etc/hosts`, NSS, zona waktu (`timedatectl`), dan NTP melalui `chrony`.
- **Jaringan & DNS:** Manajemen antarmuka (`Netplan` + `systemd-networkd` vs. `NetworkManager` / `nmcli`), pengalamatan statis/DHCP, perutean, dan resolusi DNS (`systemd-resolved`, `/etc/resolv.conf`).
- **Identitas & Akses:** Siklus hidup pengguna/grup lokal, SSH (`sshd_config`, autentikasi berbasis kunci, pengerasan), dan kebijakan `sudo`.
- **Siklus Hidup Perangkat Lunak & Layanan:** Manajemen paket (`apt`/`dpkg` vs. `dnf`/`rpm`), siklus hidup unit `systemd`, peningkatan tanpa pengawasan/terkendali, dan pengerasan dasar.

---

## 2. Sejarah dan Terminologi

### 2.1 Evolusi Penyediaan & Jaringan Linux
- **1990an–2000an (Manual & Kickstart/Preseed):** Administrator melakukan booting dari CD/ISO atau PXE awal (Intel Wired for Management, 1999) dan memasukkan file jawaban deklaratif—Red Hat **Kickstart** (1999) dan Debian **Preseed**—ke installer. Jaringan mengandalkan `ifupdown` (`/etc/network/interfaces`) di Debian dan `network-scripts` (`/etc/sysconfig/network-scripts/ifcfg-*`) di Red Hat.
- **2010-an (Era Cloud & systemd):** **cloud-init** (awalnya dibuat oleh Canonical untuk Ubuntu di AWS EC2) inisialisasi instans standar di seluruh penyedia cloud menggunakan layanan metadata dan `#cloud-config` YAML. `systemd` menggantikan SysVinit dan memperkenalkan `hostnamed`, `timedated`, `networkd`, dan `resolved`. Red Hat mengadopsi **NetworkManager** sebagai default; Ubuntu memperkenalkan **Netplan** (2016) sebagai abstraksi YAML melalui `systemd-networkd` dan NetworkManager.
- **2020an (Kekal & Deklaratif):** Ubuntu menggantikan Debian-Installer/Preseed dengan **Subiquity Autoinstall** (YAML); RHEL 9 tidak lagi menggunakan skrip `ifcfg-rh` dan mendukung NetworkManager **keyfiles** (`.nmconnection`); `chrony` menggantikan daemon `ntpd` lama di distribusi keluarga Debian/Ubuntu dan RHEL.

### 2.2 Mekanisme Inti Penyediaan dan Status Jaringan

Daripada menghafal singkatan yang terisolasi, periksalah bagaimana sebuah host yang baru saja di-boot membangun identitas, konektivitas jaringan, dan sinkronisasi waktu di seluruh sistem operasi modern:
- **Bootstrapping Jaringan Tingkat Firmware (`PXE` & `iPXE`)**: ROM opsi pada kartu antarmuka jaringan (NIC) menginisialisasi transaksi DHCP, memperoleh alamat IP bersama opsi `next-server` (opsi TFTP 66) dan `filename` (opsi 67). Proyek sumber terbuka `iPXE` memperluas ini dengan mengambil kernel bootloader langsung melalui HTTP, iSCSI, atau tautan terenkripsi.
- **Inisialisasi Instans (`IMDS` & `cloud-init`)**: Dalam lingkungan cloud dan virtualisasi, `cloud-init` menyelidiki Layanan Metadata Instans tautan-lokal (`169.254.169.254`) atau media NoCloud ISO lokal untuk menyerap nama host, akun pengguna, dan kunci publik SSH sebelum layanan ruang pengguna dimulai.
- **Perutean Resolusi Identitas (`NSS`)**: Name Service Switch (`/etc/nsswitch.conf`) menginstruksikan `glibc` ke mana harus merutekan pencarian pengguna, grup, dan nama host (`files`, `dns`, `systemd`, `sss`).
- **Pendisiplinan Waktu dan Keamanan Waktu Jaringan (`NTP` & `NTS`)**: Basis data terdistribusi dan jabat tangan TLS akan gagal jika penyimpangan jam melebihi beberapa milidetik. Daemon waktu seperti `chrony` melacak jarak jam dalam lompatan **Stratum** dari jam perangkat keras Stratum 0. Saat memperbaiki penyimpangan, kernel lebih memilih **Slewing** (secara bertahap menyesuaikan frekuensi detak jam melalui `adjtimex`) untuk menghindari lompatan waktu ke belakang, dan hanya menggunakan **Stepping** jika offset awal sangat ekstrem. Jaringan modern menerapkan Network Time Security (`NTS`, RFC 8915) untuk mengautentikasi paket NTP melalui TLS dan cipher AEAD.
- **Status Jaringan Deklaratif (`Keyfiles` & `Netplan`)**: NetworkManager menyimpan konfigurasi antarmuka dalam file kunci INI terstruktur di bawah `/etc/NetworkManager/system-connections/`, sementara Netplan di Ubuntu mengompilasi pohon YAML deklaratif menjadi file drop-in `/run/systemd/network/*.network`.
- **Repositori Paket Modern (`Deb822`)**: Distribusi Debian dan Ubuntu modern menggantikan entri file tunggal `.list` lawas dengan file format Deb822 terstruktur (`.sources`), mengikat URL repositori, suite, dan gantungan kunci PGP ke dalam bait multi-baris yang jelas.

---

## 3. Dasar-dasar

### 3.1 Booting Jaringan (PXE & iPXE)
Host bare-metal tanpa OS pada disk bergantung pada firmware NIC-nya (BIOS Legacy PXE atau UEFI PXE/HTTP Boot) untuk mendapatkan alamat IP dan menemukan Network Bootstrap Program (NBP).

```
Client (NIC Firmware)              DHCP Server                  TFTP / HTTP Server
        |                               |                               |
        |--- DHCPDISCOVER (Opt 93) ---->|                               |
        |<-- DHCPOFFER (Opt 66, 67) ----|                               |
        |--- DHCPREQUEST -------------->|                               |
        |<-- DHCPACK -------------------|                               |
        |                                                               |
        |--- TFTP RRQ / HTTP GET (NBP: pxelinux.0 or ipxe.efi) -------->|
        |<-- NBP Binary ------------------------------------------------|
        |--- Fetch kernel (vmlinuz), initrd, and kickstart/autoinstall->|
        |<-- Kernel + Initrd + Answer File -----------------------------|
```


- **Opsi DHCP 93 (Tipe Arsitektur Sistem Klien):** Memberi tahu server DHCP apakah kliennya adalah BIOS (`0x0000`) atau UEFI x86_64 (`0x0007` / `0x0009`), yang memungkinkan pemilihan nama file boot bersyarat.
- **Opsi DHCP 66 (`next-server` / `tftp-server-name`) & Opsi 67 (`bootfile-name`):** Tentukan IP server dan jalur ke NBP.
- **iPXE Chainloading:** PXE standar menggunakan TFTP (UDP, lambat pada WAN/link lossy). Chainloading `undionly.kpxe` atau `ipxe.efi` meningkatkan tumpukan ke HTTP/HTTPS, memotong waktu transfer kernel/initrd dari menit ke detik.

### 3.2 Teori Sinkronisasi Waktu
Linux mempertahankan dua jam:
1. **Jam Sistem (Jam Kernel):** Penghitung perangkat lunak yang digerakkan oleh interupsi CPU/HPET/TSC, mengukur detik sejak Zaman Unix (`1970-01-01T00:00:00Z`).
2. **Jam Perangkat Keras (RTC — Jam Waktu Nyata):** Chip CMOS yang didukung baterai pada motherboard yang berjalan saat dimatikan.

Osilator kristal melayang mengikuti suhu (biasanya 10–50 ppm, atau ~1–4 detik/hari). **NTP (RFC 5905)** mengukur penundaan bolak-balik $\delta$ dan offset jam $\theta$ menggunakan empat stempel waktu ($T_1, T_2, T_3, T_4$):

$$\delta = (T_4 - T_1) - (T_3 - T_2), \qquad \theta = \frac{(T_2 - T_1) + (T_3 - T_4)}{2}$$

`chronyd` menggunakan regresi linier atas sampel terbaru untuk memperkirakan offset arus dan laju penyimpangan frekuensi, menyesuaikan jam kernel melalui `adjtimex(2)` (**slewing**) daripada melompati waktu ke belakang (**stepping**).

> **Mengapa Slewing Penting dalam Produksi:** Misalkan node utama PostgreSQL berada 4 detik lebih cepat dari UTC dan administrator memundurkan waktu sebanyak 4 detik. Stempel waktu transaksi, korelasi LSN Write-Ahead Log (WAL), interval scrape Prometheus, dan dependensi build `make` tiba-tiba tampak berjalan mundur ke masa lalu, sementara token TLS/Kerberos yang berumur pendek mungkin gagal dalam pemeriksaan pemutaran ulang. Sebaliknya, **slewing** sedikit mempercepat atau memperlambat laju detak kernel (hingga ~500 ppm, atau ~43 detik/hari) sehingga waktu tetap monoton dan berkonvergensi dengan lancar ke UTC. Stepping dicadangkan secara eksklusif untuk boot awal (`makestep 1.0 3`) sebelum daemon stateful dimulai.

### 3.3 Model Pengguna & Hak Istimewa
Linux memisahkan **autentikasi** (siapa Anda), **otorisasi** (apa yang boleh Anda lakukan), dan **akuntansi** (apa yang Anda lakukan).
- **UID 0 (`root`):** Melewati pemeriksaan DAC (Discretionary Access Control) tradisional di kernel.
- **Rentang UID:**
  - `0`: Pengguna Super (`root`).
  - `1–999` (Debian/RHEL): Akun sistem/layanan (mis., `sshd`, `chrony`, `_apt`). Debian mencadangkan `100–999` untuk pengguna sistem dinamis; RHEL mencadangkan `201–999` untuk UID sistem dinamis dan `<200` untuk statis.
  - `1000–60000`: Pengguna interaktif reguler.
  - `65534` (`nobody` / `nogroup`): UID cadangan tanpa hak istimewa.

---

## 4. Arsitektur

### 4.1 Saluran Eksekusi `cloud-init`
`cloud-init` terintegrasi ke dalam `systemd` melalui empat tahap boot yang diurutkan sehingga jaringan, penyimpanan, dan pengguna dikonfigurasikan sebelum layanan aplikasi dimulai:

```mermaid
flowchart LR
    G["1. Generator<br/>(cloud-init-generator)"] --> L["2. Local Stage<br/>(cloud-init-local.service)<br/>Pre-network, IMDS/NoCloud"]
    L --> N["3. Network Stage<br/>(cloud-init.service)<br/>Apply netplan/NM, fetch IMDS"]
    N --> C["4. Config Stage<br/>(cloud-config.service)<br/>Users, SSH, packages, write_files"]
    C --> F["5. Final Stage<br/>(cloud-final.service)<br/>runcmd, scripts, phone_home"]
```


### 4.2 Resolusi Nama Linux & Tumpukan Jaringan

```mermaid
flowchart TD
    App["Application (getaddrinfo)"] --> NSS["glibc NSS (/etc/nsswitch.conf)"]
    NSS -->|"files"| Hosts["/etc/hosts"]
    NSS -->|"resolve"| ResolvD["systemd-resolved (D-Bus / 127.0.0.53:53)"]
    NSS -->|"dns"| ResolvConf["/etc/resolv.conf"]
    ResolvD -->|"Per-link DNS + DNSSEC"| Upstream["Upstream / Split DNS Servers"]
    ResolvConf -->|"Stub symlink or direct"| Upstream
```


### 4.3 Bidang Manajemen Jaringan: Debian/Ubuntu vs. RHEL & Pengorbanan Rekayasa
- **Ubuntu (Server) / Debian Modern:** `Netplan` (`/etc/netplan/*.yaml`) bertindak sebagai antarmuka deklaratif. Saat boot (`netplan generate`), ia mengkompilasi YAML menjadi file unit asli di bawah `/run/systemd/network/` untuk `systemd-networkd` (atau `/run/NetworkManager/system-connections/` di desktop).
- **Keluarga RHEL (RHEL 8/9, Rocky, Alma):** `NetworkManager` adalah satu-satunya daemon jaringan default. `nmcli` dan `nmtui` menulis file kunci persisten ke file `/etc/NetworkManager/system-connections/*.nmconnection` (RHEL 9+) atau file `ifcfg-*` lama (RHEL 8). `systemd-networkd` tidak diinstal secara default di RHEL.

#### Pengorbanan Teknik: Netplan / `systemd-networkd` vs. `NetworkManager`

| Dimensi | Netplan + `systemd-networkd` | `NetworkManager` (`nmcli` / file kunci) |
| :--- | :--- | :--- |
| **Filosofi Desain** | Konfigurasi infrastruktur deklaratif, statis, dan tanpa kepala. | Daemon terpadu desktop dan server yang dinamis, berbasis peristiwa, dengan D-Bus API. |
| **Permukaan Konfigurasi** | YAML file tunggal atau berlapis (`/etc/netplan/*.yaml`) dikompilasi ke `/run/systemd/network/*.network`. | File kunci INI per koneksi (`/etc/NetworkManager/system-connections/*.nmconnection`). |
| **Dinamis / Hotplug / Wi-Fi / VPN** | Minimal; tidak ada ekosistem plugin Wi-Fi roaming, WWAN, atau desktop VPN asli (`wpa_supplicant` harus disambungkan secara terpisah). | Dukungan kelas satu untuk Wi-Fi, 802.1X, plugin WireGuard/OpenVPN, Bluetooth, dan hotplugging USB. |
| **Pengembalian Jarak Jauh yang Aman** | `netplan try --timeout 60` secara otomatis mengembalikan perubahan yang belum dikonfirmasi—penting untuk server tanpa kepala jarak jauh. | Tidak ada pengatur waktu pengembalian otomatis bawaan; `nmcli con mod` + `up` yang buruk melalui SSH mengunci Anda hingga pemulihan konsol/IPMI (kecuali pos pemeriksaan `nmcli`/rollback D-Bus API ditulis). |
| **Boot Jejak & Ketergantungan** | Sangat ringan, tanpa runtime Python/GLib di `networkd` itu sendiri (Netplan CLI menggunakan Python/C `libnetplan`), ideal untuk container/VM cloud. | Jejak daemon yang lebih besar (GLib, D-Bus, integrasi polkit). |
| **Kapan Memilih Yang Mana** | VM cloud Ubuntu/Debian, server bare-metal, dan gambar abadi yang dikelola oleh Ansible/cloud-init. | Semua host keluarga RHEL (jalur yang didukung vendor) dan stasiun kerja/laptop yang memerlukan Wi-Fi, VPN, atau peralihan antarmuka dinamis. |

---

## 5. Mekanisme Internal

### 5.1 Interaksi Kernel Identitas & Waktu
- **Hostname:** `systemd-hostnamed` menulis `/etc/hostname` dan mengeluarkan syscall `sethostname(2)` sehingga struktur kernel `utsname` (`uname -n`) segera diperbarui.
- **Zona Waktu:** `systemd-timedated` secara atom menggantikan `/etc/localtime` dengan symlink ke `/usr/share/zoneinfo/<Region>/<City>`. Kernel itu sendiri selalu beroperasi dalam UTC; `glibc` membaca `/etc/localtime` di ruang pengguna untuk memformat waktu lokal.
- **Chrony:** `chronyd` menghilangkan hak istimewa setelah mengikat port UDP 123 (atau beroperasi tanpa hak istimewa sebagai klien menggunakan port UDP sementara) dan memanggil `adjtimex(2)` (`ntp_adjtime`) untuk mengubah frekuensi jam kernel (penyesuaian ppm `tick` dan `freq`).

### 5.2 Otentikasi Pengguna & Peningkatan Hak Istimewa
1. **Login SSH:** `sshd` membagi turunan dengan hak istimewa yang dipisahkan (`[net]` sandbox tanpa hak istimewa + monitor `[priv]`). Setelah pertukaran kunci dan verifikasi tanda tangan `authorized_keys` (atau kata sandi PAM/2FA), `sshd` memanggil PAM (`pam_unix.so`, `pam_limits.so`, `pam_systemd.so`), memanggil `setgid(2)` / `initgroups(3)` / `setuid(2)`, dan mengeksekusi shell login pengguna.
2. **Eksekusi Sudo:** `/usr/bin/sudo` dimiliki oleh `root:root` dengan mode `4755` (setuid root). Saat dipanggil, kernel menyetel EUID=0. `sudo` mem-parsing `/etc/sudoers` (dan `/etc/sudoers.d/*`), mengautentikasi melalui PAM (`pam_unix.so`) kecuali `NOPASSWD` disetel, membersihkan lingkungan (`env_reset`, `secure_path`), mencatat perintah ke `syslog`/`journald`, dan memanggil `execve(2)` pada perintah target.

### 5.3 Manajemen Paket Internal
- **Debian/Ubuntu (`dpkg` + `apt`):** `apt` mengunduh metadata `InRelease`/`Release.gpg`, memverifikasi tanda tangan GPG terhadap gantungan kunci `/etc/apt/trusted.gpg.d/` atau `Signed-By`, memecahkan grafik SAT/ketergantungan, mengunduh arsip `.deb` ke `/var/cache/apt/archives/`, dan memanggil `dpkg` untuk membongkar file, menjalankan skrip pengelola (`preinst`, `postinst`, `prerm`, `postrm`), dan memperbarui `/var/lib/dpkg/status`.
- **RHEL-family (`rpm` + `dnf`):** `dnf` (menggunakan `libsolv` SAT solver) mengambil `repomd.xml` dan `repomd.xml.asc`, memverifikasi kunci GPG dari `/etc/pki/rpm-gpg/`, mendownload `.rpm` mengemas ke `/var/cache/dnf/`, dan mengeksekusi transaksi `rpm` menggunakan skrip `%pre`, `%post`, `%preun`, `%postun` sambil merekam status dalam database RPM SQLite (`/var/lib/rpm/rpmdb.sqlite`).

---

## 6. Ketergantungan

| Subsistem | Paket / Daemon yang Diperlukan | Fasilitas Kernel/OS | Jaringan / Izin |
| :--- | :--- | :--- | :--- |
| **initawan** | `cloud-init`, Python 3, `systemd` | `systemd-generator` | Keterjangkauan HTTP ke `169.254.169.254` atau ISO/NoCloud lokal; akar. |
| **Kroni** | `chrony` (`chronyd`, `chronyc`) | `adjtimex(2)`, `CAP_SYS_TIME` | UDP/123 keluar (klien) atau masuk (server); TCP/4460 untuk NTS. |
| **Netplan / jaringan** | `netplan.io`, `systemd` | Tautan Net (`NETLINK_ROUTE`), `CAP_NET_ADMIN` | Root untuk diterapkan; Modus `/etc/netplan/` `0600` (rahasia). |
| **Manajer Jaringan** | `NetworkManager`, `nmcli` | Netlink, `CAP_NET_ADMIN`, D-Bus | Otorisasi root atau `polkit` (`net.reactivate`). |
| **terselesaikan** | `systemd-resolved` | Putar balik `127.0.0.53:53` | UDP/TCP 53 (atau TCP 853 untuk DoT) keluar. |
| **BukaSSH** | `openssh-server` (`sshd`), `openssh-clients` | `AF_INET`/`AF_INET6`, PAM, `/dev/ptmx` | TCP/22 (dapat dikonfigurasi); root untuk mengikat <1024 dan mengganti UID. |
| **Sudo** | `sudo` | Setuid bit (`4755`), PAM | kepemilikan `root:root`; Modus `/etc/sudoers` `0440`. |

---

## 7. Antarmuka Baris Perintah

### 7.1 Referensi Cepat 13 Dimensi

#### `nmcli` (CLI Manajer Jaringan)
1. **Identitas biner:** `/usr/bin/nmcli` (paket `NetworkManager` di RHEL, `network-manager` di Debian/Ubuntu).
2. **Tujuan:** Memeriksa dan mengontrol koneksi NetworkManager, perangkat, dan status jaringan.
3. **Tata bahasa sintaksis:** `nmcli [OPTIONS] OBJECT { COMMAND | help }` dengan `OBJECT` adalah `general`, `networking`, `radio`, `connection`, `device`, `agent`, `monitor`.
4. **Opsi & pengubah:** `-t` (singkat, dibatasi titik dua untuk skrip), `-f <fields>` (pilih kolom), `-p` (cantik), `-g <field>` (dapatkan nilai tunggal), `con mod <name> +ipv4.dns ...` (`+`/`-` untuk menambahkan/menghapus).
5. **Input:** Argumen CLI, perintah kata sandi interaktif (`--ask`), dan status D-Bus dari `NetworkManager`.
6. **Output:** Tabel yang dapat dibaca manusia hingga `stdout` (atau `:` dipisahkan dengan `-t`), kesalahan pada `stderr`.
7. **Efek samping:** `con mod` menulis file kunci `.nmconnection` yang persisten; `con up` / `dev reapply` memutasi antarmuka, IP, dan rute kernel Netlink.
8. **Izin:** Operasi baca berfungsi sebagai pengguna mana pun; mutasi memerlukan `root` atau `polkit` `org.freedesktop.NetworkManager.settings.modify.system`.
9. **Status keluar:** `0` sukses; `1` kesalahan tidak diketahui/tidak ditentukan; `2` masukan pengguna tidak valid; Batas waktu `3`; Aktivasi koneksi `4` gagal; Jaringan/perangkat `8` tidak ditemukan; Koneksi/perangkat `10` tidak ada.
10. **Verifikasi:** `ip addr show`, `ip route show`, `nmcli con show --active`.
11. **Diagnosis kesalahan:** `Error: Connection activation failed: IP configuration could not be reserved` → Batas waktu DHCP atau konflik IP statis (kegagalan ARP DAD).
12. **Penemuan:** `nmcli --help`, `man 1 nmcli`, `man 5 nm-settings-keyfile`, `nmcli con mod <id> --help`.
13. **Catatan distribusi:** Alat utama pada RHEL 8/9; opsional di Server Ubuntu (di mana Netplan + `networkd` / `networkctl` adalah default).

#### `chronyc` (Utilitas Kontrol Kroni)
1. **Identitas biner:** `/usr/bin/chronyc` (paket `chrony` di Debian/Ubuntu dan RHEL).
2. **Tujuan:** Memantau dan mengontrol daemon waktu `chronyd` secara dinamis.
3. **Tata bahasa sintaksis:** `chronyc [OPTIONS] [COMMAND]` (shell interaktif jika tidak ada perintah yang diteruskan).
4. **Opsi & pengubah:** `-n` (tidak menentukan nama host), `-v` (header verbose/kolom dalam beberapa mode), `-4`/`-6` (kelompok alamat), `-c` (output CSV).
5. **Masukan:** Subperintah CLI (`tracking`, `sources`, `sourcestats`, `makestep`, `waitsync`, `ntpdata`).
6. **Output:** Telemetri tabel atau nilai kunci ke `stdout`.
7. **Efek samping:** Perintah hanya baca tidak ada; `makestep` segera menghitung jam sistem; `add server` mengubah rekan runtime (non-persisten).
8. **Izin:** Perintah hanya-baca (`tracking`, `sources`) menggunakan UDP/323 dan bekerja tanpa hak istimewa; perintah mutasi status (`makestep`, `burst`) memerlukan soket domain Unix `/run/chrony/chronyd.sock` (root atau grup `chrony`/`_chrony`).
9. **Status keluar:** `0` sukses; Kegagalan `1` (misalnya, `506 Cannot talk to daemon` jika `chronyd` dihentikan).
10. **Verifikasi:** `timedatectl status`, `chronyc tracking` (`System time` offset < 1 ms, `Leap status : Normal`).
11. **Diagnosis kesalahan:** `^*` = sumber yang disinkronkan saat ini, `^+` = gabungan dapat diterima, `^?` = tidak dapat dijangkau/tidak dapat digunakan, `^x` = falseticker.
12. **Penemuan:** `man 1 chronyc`, `chronyc help`.
13. **Catatan distribusi:** Biner identik di seluruh distro; pengguna daemon adalah `_chrony` di Debian/Ubuntu dan `chrony` di RHEL.

#### `useradd` & `chage` (Siklus Hidup Pengguna & Penuaan Kata Sandi)
- **`useradd`** (`/usr/sbin/useradd`, pkg `passwd` di Debian / `shadow-utils` di RHEL):
  - **Sintaks:** `useradd [OPTIONS] LOGIN` (`-m` buat rumah, shell `-s`, UID `-u`, GID utama `-g`, grup tambahan `-G`, akun sistem `-r`, masa berlaku `-e` tanggal).
  - **Input/Efek samping:** Membaca `/etc/login.defs` dan `/etc/default/useradd`, menyalin `/etc/skel` ketika `-m` digunakan, memperbarui `/etc/passwd`, `/etc/shadow`, `/etc/group`, `/etc/gshadow` secara atomik menggunakan `lckpwdf(3)`.
  - **Kode Izin & Keluar:** Membutuhkan `root` (`CAP_DAC_OVERRIDE`, `CAP_CHOWN`). Keluar dari `0` sukses, `1` tidak dapat memperbarui file kata sandi, sintaks `2` tidak valid, grup yang ditentukan `6` tidak ada, nama pengguna `9` sudah digunakan.
  - **Catatan Distro:** Di Debian/Ubuntu, `-m` *bukan* default di `useradd` (gunakan `useradd -m` atau pembungkus Perl `adduser`); di RHEL, `CREATE_HOME yes` disetel di `/etc/login.defs` jadi `useradd` membuat `/home/<user>` secara default.
- **`chage`** (`/usr/bin/chage`, pkg `passwd` / `shadow-utils`):
  - **Sintaks:** `chage [OPTIONS] LOGIN` (`-l` mencantumkan info penuaan, hari maks `-M`, hari min `-m`, hari peringatan `-W`, hari tidak aktif `-I` setelah habis masa berlakunya, masa berlaku akun `-E` `YYYY-MM-DD`, `-d 0` memaksa perubahan kata sandi pada login berikutnya).
  - **Efek samping:** Memodifikasi kolom 3–8 di `/etc/shadow`.

#### `apt` / `dpkg` vs.`dnf` / `rpm`
- **`apt`** (`/usr/bin/apt`, pkg `apt` di Debian/Ubuntu):
  - **Sintaks:** `apt [OPTIONS] {update | upgrade | full-upgrade | install | remove | purge | autoremove | search | show}`
  - **Efek samping:** `update` menyegarkan `/var/lib/apt/lists/`; `install`/`upgrade` memodifikasi `/var/lib/dpkg/status` dan sistem file. `purge` juga menghapus konfigurasi `/etc/`; `remove` melestarikannya.
  - **Status keluar:** `0` sukses, kesalahan `100` (misalnya, kunci ditahan `/var/lib/dpkg/lock-frontend`, deps rusak, hash tidak cocok).
- **`dnf`** (`/usr/bin/dnf`, pkg `dnf` di RHEL 8/9):
  - **Sintaks:** `dnf [OPTIONS] {makecache | check-update | upgrade | install | remove | autoremove | provides | repoquery | history}`
  - **Efek samping:** Pembaruan `/var/cache/dnf/` dan `/var/lib/rpm/rpmdb.sqlite`. `dnf history undo <ID>` dapat mengembalikan transaksi.
  - **Status keluar:** `0` sukses, kesalahan `1`, pembaruan `100` (hanya `check-update`) tersedia.

#### `networkctl`, `resolvectl`, `hostnamectl`, `timedatectl`, `visudo`, `sshd`
- **`networkctl`:** (`/usr/bin/networkctl`, `systemd`). Memeriksa dan mengontrol tautan `systemd-networkd` (`networkctl status`, `networkctl list`, `networkctl reload`, `networkctl reconfigure <iface>`).
- **`resolvectl`:** (`/usr/bin/resolvectl`, `systemd`). `resolvectl status` memeriksa server DNS per tautan, DNSSEC, dan domain pencarian; `resolvectl query <name>` menguji resolusi melalui `systemd-resolved`; `resolvectl flush-caches` membersihkan cache DNS lokal.
- **`hostnamectl`:** (`/usr/bin/hostnamectl`, `systemd`). `hostnamectl set-hostname <fqdn>` menyetel nama host statis (`/etc/hostname`), sementara, dan cantik.
- **`timedatectl`:** (`/usr/bin/timedatectl`, `systemd`). `timedatectl set-timezone UTC`, `timedatectl set-ntp true` (mengaktifkan/memulai `chronyd` atau `systemd-timesyncd`).
- **`visudo`:** (`/usr/sbin/visudo`, `sudo`). Mengakuisisi kunci pada `/etc/sudoers.tmp`, memanggil `$EDITOR`, menjalankan pengurai sintaksis sebelum melakukan. `visudo -c -f /etc/sudoers.d/ops` memvalidasi file drop-in tanpa mengedit.
- **`sshd`:** (`/usr/sbin/sshd`, `openssh-server`). `sshd -t` memvalidasi `/etc/ssh/sshd_config` dan drop-in; `sshd -T` membuang konfigurasi komputasi yang efektif (termasuk default dan evaluasi `Match` dengan `-C user=...,addr=...`).

---

### 7.2 Pedagogi Komando Utama (10 Bagian Penyelaman Mendalam)

#### 7.2.1 `timedatectl`
- **SEBUAH. Masalah & Motivasi:** Sistem terdistribusi, validasi sertifikat TLS, dan korelasi log gagal jika host berjalan di zona waktu lokal yang tidak cocok atau menyimpang dari UTC. Mengedit `/etc/localtime` secara manual atau menjalankan `date -s` tidak berkoordinasi dengan `systemd-timedated`, jam perangkat keras RTC, atau daemon NTP. `timedatectl` menyediakan antarmuka atom tunggal untuk menanyakan dan mengonfigurasi zona waktu, pengaktifan NTP, dan kebijakan RTC.
- **B. Identitas Perintah:** `/usr/bin/timedatectl`, bagian dari paket `systemd` pada distribusi keluarga Debian/Ubuntu dan RHEL. Berkomunikasi melalui D-Bus dengan `systemd-timedated.service`.
- **C. Tata Bahasa Sintaks:**
  ```teks
  timedatectl [PILIHAN...] {PERINTAH} [ARGUMEN...]
  ```
  Subperintah utama: `status`, `show`, `set-timezone <TZ>`, `list-timezones`, `set-ntp <BOOL>`, `set-local-rtc <BOOL>`.
- **D. Penjelasan Token demi Token:**
  ``` pesta
  timedatectl set-zona waktu UTC && timedatectl set-ntp benar
  ```
  - `timedatectl`: Memanggil klien D-Bus `systemd-timedated`.
  - `set-timezone`: Subperintah yang menginstruksikan `systemd-timedated` untuk mengganti `/etc/localtime` secara atom.
  - `UTC`: Pengidentifikasi zoneinfo target relatif terhadap `/usr/share/zoneinfo/` (mis., `/usr/share/zoneinfo/UTC`).
  - `&&`: Operator bersyarat shell; menjalankan perintah kedua hanya jika perintah pertama keluar dari `0`.
  - `set-ntp`: Subperintah mengaktifkan sinkronisasi waktu jaringan.
  - `true`: Argumen Boolean mengaktifkan dan memulai unit NTP terdaftar (`chronyd.service` / `chrony.service` atau `systemd-timesyncd.service`).
- **E. Analisis Keputusan Teknik:**
  - *Mengapa `timedatectl set-timezone UTC` dan bukan `ln -sf /usr/share/zoneinfo/UTC /etc/localtime`?* `timedatectl` memvalidasi zona terhadap `zoneinfo`, memperbarui `/etc/localtime` secara atom, dan memancarkan properti D-Bus sehingga menjalankan layanan `systemd` mengamati perubahan dengan bersih.
  - *Mengapa `UTC` ada di server?* Transisi Waktu Musim Panas (DST) menciptakan jam dinding lokal yang ambigu atau dilewati dua kali setahun; menjaga semua server di UTC menghilangkan bug DST dalam pekerjaan cron dan garis waktu insiden.
- **F. Semantik Input/Output:**
  - `stdout`: Blok nilai kunci yang dapat dibaca manusia (`status`), atau baris `Key=Value` (`show` untuk penguraian mesin, misalnya `timedatectl show -p NTPSynchronized --value`).
  - `stderr`: Kesalahan izin PolicyKit/D-Bus atau kesalahan zona waktu tidak valid.
  - Kode keluar: `0` jika berhasil, bukan nol (`1`) jika zona waktu tidak valid atau D-Bus/polkit gagal.
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi:**
  ```teks
  $ status tanggal waktu
                 Waktu setempat: Minggu 29-11-2026 09:30:12 UTC
             Waktu universal: Minggu 29-11-2026 09:30:12 UTC
                   Waktu RTC: Minggu 29-11-2026 09:30:12
                  Zona waktu: UTC (UTC, +0000)
  Jam sistem disinkronkan: ya
                Layanan NTP: aktif
            RTC di TZ lokal: tidak
  ```
- **H. Variasi & Contoh Kontra:**
  - *Contoh tandingan:* Menjalankan `timedatectl set-time "2026-11-29 10:00:00"` sementara `NTP service: active` gagal dengan `Failed to set time: Automatic time synchronization is enabled`. Anda harus menonaktifkan NTP terlebih dahulu (`set-ntp false`) atau membiarkan `chronyc makestep` melakukan sinkronisasi dari NTP.
  - *Variasi yang dapat dibaca mesin:* `timedatectl show -p Timezone -p NTPSynchronized` mengeluarkan `Timezone=UTC` dan `NTPSynchronized=yes` untuk skrip Ansible/pemantauan.
- **SAYA. Verifikasi & Pemecahan Masalah:**
  - Konfirmasikan `System clock synchronized: yes` dan `RTC in local TZ: no` (host Windows dual-boot terkadang menyetel RTC ke waktu lokal; server Linux harus menyimpan RTC dalam UTC).
  - Jika `NTP service: n/a`, tidak ada daemon NTP (`chrony` atau `systemd-timesyncd`) yang diinstal atau terdaftar di `/usr/lib/systemd/ntp-units.d/`.
- **J. Penemuan & Transfer:** `man 1 timedatectl`, `timedatectl --help`, `timedatectl list-timezones | grep -i america`. Pola `systemd` `*ctl` (`hostnamectl`, `localectl`, `resolvectl`) berbagi konvensi `--no-pager` dan `show -p` yang identik.

#### 7.2.2 `chronyc`
- **SEBUAH. Masalah & Motivasi:** Mengetahui bahwa `chronyd` sedang berjalan (`systemctl is-active chrony`) tidak membuktikan bahwa jam tersebut benar-benar disinkronkan—`chronyd` dapat diisolasi dari semua rekan NTP upstream oleh firewall atau melakukan drift secara liar. `chronyc` memperlihatkan status regresi internal, strata, offset, dan jangkauan rekan `chronyd` secara real-time.
- **B. Identitas Perintah:** `/usr/bin/chronyc` (paket `chrony`). Terhubung ke `chronyd` melalui UDP/323 (`127.0.0.1`) untuk kueri hanya-baca dan `/run/chrony/chronyd.sock` untuk perintah kontrol istimewa.
- **C. Tata Bahasa Sintaks:**
  ```teks
  kronik [-4|-6] [-n] [-c] [-m] [PERINTAH [ARGS...]]
  ```
- **D. Penjelasan Token demi Token:**
  ``` pesta
  kronik -n sumber -v
  ```
  - `chronyc`: Memanggil klien kontrol Chrony.
  - `-n`: Menekan pencarian DNS terbalik pada alamat IP rekan, mencegah batas waktu DNS 5 detik saat mendiagnosis host dengan DNS yang rusak.
  - `sources`: Subperintah yang menampilkan semua server/kumpulan NTP yang dikonfigurasi, stratanya, interval polling, bitmask keterjangkauan, dan offset.
  - `-v`: mode verbose; mencetak simbol penjelasan legenda (`^`, `*`, `+`, `-`, `?`, `x`) di atas tabel.
- **E. Analisis Keputusan Teknik:**
  - *Mengapa `chronyc -n sources` dibandingkan `chronyc sources`?* Selama pemadaman di mana DNS rusak, menghilangkan `-n` menyebabkan `chronyc` memblokir pencarian PTR untuk setiap IP NTP, sehingga menutupi masalah sebenarnya.
  - *Mengapa `chronyc makestep` dibandingkan `systemctl restart chronyd`?* Memulai ulang `chronyd` akan membuang sampel regresi dalam memori; `chronyc makestep` segera menggerakkan jam satu kali sambil mempertahankan status daemon.
- **F. Semantik Input/Output:**
  - `stdout`: Tabel ASCII yang diformat atau telemetri nilai kunci; `-c` mengeluarkan CSV untuk penyerapan Prometheus/skrip.
  - `stderr`: `506 Cannot talk to daemon` jika `chronyd` tidak aktif atau izin soket menolak akses.
  - Kode keluar: `0` sukses, daemon `1` tidak dapat dijangkau atau kesalahan perintah.
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi:**
  ```teks
  $ kronik -n pelacakan
  ID Referensi : A29FC801 (162.159.200.1)
  Lapisan : 4
  Waktu referensi (UTC): Minggu 29 Nov 09:28:44 2026
  Waktu sistem : 0,000142310 detik lebih cepat dari waktu NTP
  Offset terakhir : +0,000084112 detik
  Offset RMS : 0,000215400 detik
  Frekuensi : 12,451 ppm lambat
  Kemiringan : 0,048 ppm
  Penundaan root : 0,014210 detik
  Penyebaran akar : 0,001892 detik
  Interval pembaruan : 64,2 detik
  Status lompatan : Normal
  ```
- **H. Variasi & Contoh Kontra:**
  - *Variasi:* `chronyc waitsync 10 0.01` memblokir hingga 10×10 detik hingga offset < 10 ms—ideal di `systemd` `ExecStartPre` untuk node Raft/etcd/database.
  - *Contoh balasan:* Menjalankan `chronyc makestep` sebagai pengguna yang tidak memiliki hak istimewa gagal dengan `501 Not authorised` karena `/run/chrony/chronyd.sock` memerlukan keanggotaan grup `root` atau `chrony`/`_chrony`.
- **SAYA. Verifikasi & Pemecahan Masalah:**
  - Dalam `chronyc sources`, `Reach` adalah register geser **oktal** 8-bit (`377` = `11111111` biner = 8 jajak pendapat terakhir berhasil; `0` = semua gagal).
  - `^*` menunjukkan rekan aktif yang disinkronkan; `^?` menunjukkan tidak dapat dijangkau (periksa firewall UDP/123 atau DNS); `^x` menunjukkan falseticker (jam tidak setuju dengan mayoritas).
- **J. Penemuan & Transfer:** `man 1 chronyc`, `chronyc help`. Memahami masker keterjangkauan oktal (`377`) dan metrik stratum/dispersi ditransfer langsung ke `ntpq -pn` dan PTP (`pmc`) lama.

#### 7.2.3 `nmcli` dan `networkctl`
- **SEBUAH. Masalah & Motivasi:** Menjalankan `ip addr add` dan `ip route add` segera mengubah status kernel Netlink, **tetapi menghilang saat reboot**. Host produksi memerlukan profil jaringan yang persisten dan tervalidasi yang dapat bertahan dari reboot dan penghitungan ulang antarmuka. `nmcli` (keluarga RHEL / NetworkManager) dan `networkctl` (`systemd-networkd` / Netplan) menjembatani konfigurasi persisten dan status kernel aktif.
- **B. Identitas Perintah:**
  - `/usr/bin/nmcli` (`NetworkManager` / `network-manager`).
  - `/usr/bin/networkctl` (`systemd`, mengelola unit `systemd-networkd` yang dihasilkan oleh Netplan atau `/etc/systemd/network/`).
- **C. Tata Bahasa Sintaks:**
  ```teks
  nmcli [PILIHAN] {umum|jaringan|koneksi|perangkat} PERINTAH [ARGS...]
  networkctl [PILIHAN] {daftar|status|konfigurasi ulang|muat ulang} [PERANGKAT...]
  ```
- **D. Penjelasan Token demi Token:**
  ``` pesta
  nmcli dengan mod ens18 ipv4.metode manual ipv4.addresses 10.20.1.50/24 ipv4.gateway 10.20.1.1 +ipv4.dns 10.20.0.10
  ```
  - `nmcli`: klien CLI NetworkManager.
  - `con mod`: Singkatan dari `connection modify`—mengedit profil persisten pada disk, bukan status kernel sementara.
  - `ens18`: ID profil koneksi (catatan: nama profil mungkin berbeda dari nama antarmuka kernel `ifname`).
  - `ipv4.method manual`: Beralih dari `auto` (DHCP) ke pengalamatan statis.
  - `ipv4.addresses 10.20.1.50/24`: Mengatur alamat IPv4 dan panjang awalan CIDR.
  - `ipv4.gateway 10.20.1.1`: Mengatur gerbang IPv4 default (`0.0.0.0/0`).
  - `+ipv4.dns 10.20.0.10`: `+` terdepan **menambahkan** server DNS alih-alih menimpa entri `ipv4.dns` yang ada.
- **E. Analisis Keputusan Teknik:**
  - *Mengapa `nmcli con mod` alih-alih mengedit `/etc/NetworkManager/system-connections/*.nmconnection` secara langsung?* `nmcli` menerapkan validasi skema, konsistensi UUID, dan izin file `0600` secara otomatis, mencegah NetworkManager mengabaikan file kunci `0644` secara diam-diam.
  - *Ketika `networkctl` bukannya `nmcli`?* Di Server Ubuntu / Debian menggunakan Netplan dengan `renderer: networkd`, `NetworkManager` tidak ada; `netplan try` mengkompilasi YAML dan memanggil `networkctl reload` / `reconfigure` di bawah tenda.
- **F. Semantik Input/Output:**
  - `nmcli -t -f NAME,DEVICE,STATE con show` mengeluarkan kolom yang dibatasi titik dua (`ens18:ens18:activated`) untuk skrip.
  - Kode keluar `nmcli`: `0` sukses, input `2` tidak valid, aktivasi `4` gagal, koneksi `10` tidak ada.
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi:**
  ```teks
  $ nmcli -f GENERAL.STATE,IP4.ADDRESS,IP4.GATEWAY,IP4.DNS dev show ens18
  UMUM.STATE: 100 (terhubung)
  IP4.ALAMAT[1]: 10.20.1.50/24
  IP4.GATEWAY: 10.20.1.1
  IP4.DNS[1]: 10.20.0.10
  ```
  Dan pada host `systemd-networkd`/Netplan:
  ```teks
  $ daftar networkctl
  PENYIAPAN OPERASIONAL JENIS IDX LINK
    1 lo loopback operator tidak dikelola
    2 ens18 ether dapat dikonfigurasikan
  ```
- **H. Variasi & Contoh Kontra:**
  - *Counterexample (Critical Gotcha):* Menjalankan `nmcli con mod ens18 ipv4.addresses ...` akan menulis file kunci **tetapi tidak mengubah IP langsung** hingga Anda menjalankan `nmcli con up ens18` (atau `nmcli dev reapply ens18`).
  - *Counterexample (Netplan):* Menjalankan `networkctl reconfigure ens18` tanpa menjalankan `netplan generate` / `netplan apply` terlebih dahulu menerapkan ulang unit *lama* di `/run/systemd/network/`.
- **SAYA. Verifikasi & Pemecahan Masalah:**
  - Selalu verifikasi realitas kernel setelah aktivasi dengan `ip -br addr` dan `ip route get 8.8.8.8`.
  - Jika `networkctl list` menunjukkan `SETUP: unmanaged`, periksa izin `/etc/netplan/` (`0600`) dan `renderer: networkd`.
- **J. Penemuan & Transfer:** `man 1 nmcli`, `man 5 nm-settings-keyfile`, `man 1 networkctl`, `nmcli con mod ens18 --help`.

#### 7.2.4 `useradd`
- **SEBUAH. Masalah & Motivasi:** Membuat pengguna Linux memerlukan pembaruan atom yang disinkronkan di empat file (`/etc/passwd`, `/etc/shadow`, `/etc/group`, `/etc/gshadow`), penghindaran tabrakan UID/GID, pembuatan direktori home dengan penyemaian dotfile `/etc/skel`, dan perbaikan Kepemilikan `0700`/`0750`. Pengeditan tangan `/etc/passwd` berisiko terhadap kondisi balapan dan akun terkunci.
- **B. Identitas Perintah:** `/usr/sbin/useradd` (paket `passwd` di Debian/Ubuntu, `shadow-utils` di keluarga RHEL).
- **C. Tata Bahasa Sintaks:**
  ```teks
  tambahkan pengguna [PILIHAN] LOGIN
  ```
- **D. Penjelasan Token demi Token:**
  ``` pesta
  tambahkan pengguna -m -s /bin/bash -G wheel -c "Ops Admin" opsadmin
  ```
  - `useradd`: Memanggil biner pembuatan akun tingkat rendah.
  - `-m`: Memaksa pembuatan `/home/opsadmin` dan menyalin `/etc/skel` ke dalamnya (wajib di Debian/Ubuntu; default di RHEL).
  - `-s /bin/bash`: Menyetel shell login (tanpa `-s`, default Debian adalah `/bin/sh`!).
  - `-G wheel`: Menambahkan `opsadmin` ke grup tambahan `wheel` (gunakan `sudo` di Debian/Ubuntu; jangan pernah gunakan `-g` untuk ini, karena `-g` mengubah grup *utama*).
  - `-c "Ops Admin"`: Menyetel kolom komentar GECOS di Q`/etc/passwd`.
  - `opsadmin`: Nama login (nama pengguna POSIX).
- **E. Analisis Keputusan Teknik:**
  - *Mengapa `useradd` dan bukan `adduser` dalam otomatisasi?* Di Debian/Ubuntu, `adduser` adalah pembungkus Perl interaktif yang benderanya benar-benar berbeda dari RHEL (dengan `adduser` hanyalah sebuah symlink ke `useradd`). Penggunaan `useradd -m -s /bin/bash` bersifat portabel di setiap distribusi Linux dan aman di Ansible/cloud-init/Dockerfiles.
  - *Akun layanan:* Gunakan `useradd -r -s /usr/sbin/nologin -M svc_app` (`-r` mengalokasikan UID < 1000, `-M` melewati direktori beranda, `nologin` memblokir shell interaktif).
- **F. Semantik Input/Output:**
  - Membaca default dari `/etc/login.defs` dan `/etc/default/useradd`.
  - Diam (`0` bytes `stdout`) jika berhasil (keluar dari `0`).
  - Kode keluar: `1` tidak dapat memperbarui file kata sandi, sintaks `2` tidak valid, grup `6` tidak ada (`-G`), nama pengguna `9` sudah ada.
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi:**
  ```teks
  # useradd -m -s /bin/bash -G sudo opsadmin && id opsadmin
  uid=1001(opsadmin) gid=1001(opsadmin) grup=1001(opsadmin),27(sudo)
  ```
- **H. Variasi & Contoh Kontra:**
  - *Contoh tandingan:* Menjalankan `useradd opsadmin` di Ubuntu tanpa `-m` membuat entri `/etc/passwd` dengan `/home/opsadmin` terdaftar sebagai beranda, **tetapi direktori tidak ada**, menyebabkan SSH/login kembali ke `/`.
  - *Contoh tandingan:* Menjalankan `usermod -G docker opsadmin` (lupa `-a` sebagai tambahan) **menghapus** `opsadmin` dari `sudo`/`wheel`! Selalu gunakan `usermod -aG`.
- **SAYA. Verifikasi & Pemecahan Masalah:** Verifikasi dengan `id opsadmin`, `getent passwd opsadmin`, dan `ls -ld /home/opsadmin`. Jika keluar `6`, centang `getent group <group>`.
- **J. Penemuan & Transfer:** `man 8 useradd`, `man 5 login.defs`, `useradd -D` (mencetak default distro).

#### 7.2.5 `apt` dan `dnf`
- **SEBUAH. Masalah & Motivasi:** Menginstal perangkat lunak dari arsip `.deb` atau `.rpm` mentah melalui `dpkg -i` atau `rpm -i` tidak menyelesaikan ketergantungan transitif atau memverifikasi tanda tangan metadata repositori upstream. `apt` (Debian/Ubuntu) dan `dnf` (keluarga RHEL) menyediakan resolusi ketergantungan berbasis SAT, verifikasi repositori kriptografi, dan siklus hidup paket transaksional.
- **B. Identitas Perintah:**
  - `/usr/bin/apt` (paket `apt`, frontend ke `libapt-pkg` dan `/usr/bin/dpkg`).
  - `/usr/bin/dnf` (paket `dnf`, frontend ke `libsolv` dan `/usr/bin/rpm`).
- **C. Tata Bahasa Sintaks:**
  ```teks
  tepat [PILIHAN] {perbarui | meningkatkan | peningkatan penuh | instal | hapus | pembersihan | hapus otomatis} [PKG...]
  dnf [PILIHAN] {makecache | periksa-perbarui | meningkatkan | instal | hapus | sejarah} [PKG...]
  ```
- **D. Penjelasan Token demi Token:**
  ``` pesta
  DEBIAN_FRONTEND=pembaruan apt-get noninteraktif && apt-get install -y --no-install-recommends chrony
  ```
  - `DEBIAN_FRONTEND=noninteractive`: Menekan perintah TUI interaktif `debconf` (penting dalam CI/cloud-init).
  - `apt-get`: CLI pipa yang stabil (lebih disukai daripada `apt` dalam skrip).
  - `update`: Mengunduh metadata `InRelease` dan memverifikasi tanda tangan GPG ke `/var/lib/apt/lists/`.
  - `install -y`: Konfirmasi instalasi paket secara non-interaktif.
  - `--no-install-recommends`: Hanya menginstal `Depends` keras, melewatkan `Recommends` untuk meminimalkan ukuran gambar dan permukaan serangan.
  - `chrony`: Nama paket target.
  Setara dengan RHEL: `dnf install -y --setopt=install_weak_deps=False chrony`.
- **E. Analisis Keputusan Teknik:**
  - *Mengapa `apt-get` dalam skrip dan bukan `apt`?* `apt` mencetak `WARNING: apt does not have a stable CLI interface` ketika stdout disalurkan dan menggunakan bilah kemajuan; `apt-get` menjamin perilaku ramah mesin yang stabil.
  - *`apt remove` vs `apt purge`:* `remove` meninggalkan file konfigurasi `/etc/` (berguna jika menginstal ulang); `purge` juga menghapus file konfigurasi.
  - *`dnf history undo`:* `dnf` mencatat setiap transaksi di `/var/lib/dnf/history.sqlite`, memungkinkan rollback (`dnf history undo <ID>`), sedangkan `apt` tidak memiliki pembatalan transaksi bawaan.
- **F. Semantik Input/Output:**
  - `apt`: Keluar dari `0` sukses, kesalahan `100` (kunci ditahan `/var/lib/dpkg/lock-frontend`, deps rusak, kegagalan GPG).
  - `dnf`: Keluar dari `0` sukses, kesalahan `1`, **`100` di `dnf check-update` ketika pembaruan tersedia** (bukan kesalahan!).
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi:**
  ```teks
  # dnf install -y kronis
  Ketergantungan teratasi.
  --------------------------------------------------------------------------------
   Ukuran Repositori Versi Arsitektur Paket
  --------------------------------------------------------------------------------
  Menginstal:
   kronik x86_64 4.5-1.el9 baseos 333 k
  ...
  Selesai!
  ```
- **H. Variasi & Contoh Kontra:**
  - *Contoh tandingan:* Menjalankan `apt install -y pkg` tanpa `apt update` pada container baru gagal dengan `E: Unable to locate package pkg` karena `/var/lib/apt/lists/` kosong.
  - *Contoh tandingan:* Menjalankan `apt upgrade` ketika kernel ABI memerlukan nama paket baru (`linux-image-6.8...`) menghambat kernel; `apt full-upgrade` (atau `dist-upgrade`) diperlukan untuk menginstal dependensi baru/menghapus dependensi lama.
- **SAYA. Verifikasi & Pemecahan Masalah:**
  - Debian/Ubuntu: `apt-get check`, `dpkg -l <pkg>`, `dpkg --configure -a` (memulihkan instalasi yang terputus).
  - RHEL: `dnf check`, `rpm -q <pkg>`, `rpm -V <pkg>` (memverifikasi checksum/izin file terhadap RPM DB).
- **J. Penemuan & Transfer:** `man 8 apt-get`, `man 8 dnf`, `apt-cache policy <pkg>`, `dnf provides /usr/sbin/sshd`.

---

## 8. Bahasa Konfigurasi

### 8.1 `cloud-init` (`#cloud-config` YAML)
- **Tujuan & Parser:** Dibaca oleh `cloud-init` (Validator Python `PyYAML` + JSONSchema) selama tahapan `config` dan `final`.
- **Anatomi Tingkat Karakter:**
  1. **Header Ajaib (Baris 1, Kolom 1):** Harus dimulai dengan urutan 13 karakter persis `#cloud-config` diikuti dengan baris baru—spasi apa pun di awal atau baris kosong sebelumnya menyebabkan `cloud-init` mengabaikan file sebagai skrip data pengguna non-cloud-config.
  2. **Lekukan:** Spasi ketat (2 spasi per tingkat adalah standar); karakter tab literal (`\t`, ASCII `0x09`) **ilegal** di YAML dan memunculkan `ScannerError`.
  3. **Token Urutan & Pemetaan:** Pemetaan menggunakan `key: value` (perhatikan spasi wajib setelah `:`). Urutan menggunakan `- ` (tanda hubung + spasi).
  4. **Kutipan & Perangkap Oktal:** String yang berisi `: `, `#`, atau angka nol di depan (misalnya, izin file di `write_files`) **harus** diberi tanda kutip: `permissions: '0640'` (`0640` yang tidak diberi tanda kutip dapat diurai sebagai desimal atau oktal bergantung pada YAML 1.1 vs 1.2).
  5. **Block Scalars:** `|` mempertahankan baris baru secara harfiah (untuk skrip/file); `>` melipat baris baru menjadi spasi.
- **Evaluasi Tingkat Semantik:**
  - **Cakupan & Prioritas:** Cloud-init menggabungkan data pengguna, data vendor, dan `/etc/cloud/cloud.cfg.d/*.cfg` dalam urutan leksikografis (`99_*` menggantikan `00_*`). Secara default, daftar menggantikan daripada menambahkan kecuali `merge_how` ditentukan.
  - **Eksekusi Tahap:** `users`, `ssh_authorized_keys`, dan `write_files` dijalankan di `cloud-config.service`; `packages` dan `runcmd` dijalankan di `cloud-final.service`.
  - **Validasi & Perilaku Kesalahan:** `cloud-init schema --config-file user-data.yaml` (atau `cloud-init schema --system` pada host yang di-boot). Sintaks YAML yang tidak valid menyebabkan `cloud-init` mencatat penelusuran balik ke `/var/log/cloud-init.log` dan melewatkan eksekusi modul (gagal dibuka untuk boot, gagal ditutup untuk modul tertentu).

```yaml
#cloud-config
hostname: web-01
fqdn: web-01.prod.internal
manage_etc_hosts: true
timezone: UTC
users:
  - name: opsadmin
    groups: sudo
    shell: /bin/bash
    sudo: ALL=(ALL) NOPASSWD:ALL
    ssh_authorized_keys:
      - ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAI... opsadmin@bastion
write_files:
  - path: /etc/sysctl.d/99-custom.conf
    permissions: '0644'          # Quoted so YAML passes exact string '0644'
    content: |
      net.ipv4.ip_forward = 0
package_update: true
packages:
  - chrony
  - curl
```


### 8.2 `chrony.conf` (`/etc/chrony/chrony.conf` atau `/etc/chrony.conf`)
- **Tujuan & Parser:** Dibaca oleh `chronyd` saat startup (dan dievaluasi ulang sebagian melalui `chronyc reload sources`).
- **Anatomi Tingkat Karakter:**
  1. **Pembatasan Spasi Berorientasi Garis:** Setiap arahan menempati satu baris; token dipisahkan oleh satu atau lebih spasi atau tab (`0x20`/`0x09`). Tidak ada tanda kutip, titik koma, atau kurung kurawal yang digunakan.
  2. **Komentar:** Baris apa pun yang karakter pertamanya yang bukan spasi adalah `#` atau `!` (konvensi `ntpd` lama) adalah komentar. Komentar `#` sebaris setelah arahan *tidak* didukung secara universal—simpan komentar pada barisnya masing-masing.
  3. **Tipe Data:** Nama host/IP, floating-point atau detik integer (`1.0`, `3`), jaringan CIDR (`allow 10.0.0.0/8`), jalur sistem file (`/var/lib/chrony/chrony.drift`), dan tanda kata kunci (`iburst`, `nts`, `offline`).
- **Evaluasi Tingkat Semantik:**
  - `pool 2.pool.ntp.org iburst` — Mengkueri DNS untuk beberapa catatan A/AAAA (tidak seperti `server`, yang mengambil satu) dan mengirimkan ledakan awal 4–8 paket dengan interval 2 detik untuk konvergensi startup yang cepat.
  - `makestep 1.0 3` — Mengizinkan loncatan (bukannya slewing) hanya jika offset jam melebihi `1.0` detik selama pembaruan jam `3` pertama setelah `chronyd` dimulai.
  - `driftfile /var/lib/chrony/chrony.drift` — Mempertahankan penyimpangan osilator kristal terukur (dalam ppm) saat reboot sehingga `chronyd` segera melakukan kompensasi sebelum mencapai rekan NTP.
  - `rtcsync` — Mengaktifkan sinkronisasi kernel RTC perangkat keras setiap 11 menit.
  - `sourcedir /etc/chrony/sources.d` — Direktori drop-in modular untuk file `.sources` (dievaluasi pada `chronyc reload sources`).
- **Validasi & Perilaku Kesalahan:** `chronyd -p` mem-parsing dan mencetak konfigurasi efektif tanpa memulai; sintaks yang tidak valid menyebabkan `chronyd` keluar dari angka bukan nol (gagal-ditutup).

### 8.3 `sshd_config` (`/etc/ssh/sshd_config` & `/etc/ssh/sshd_config.d/*.conf`)
- **Tujuan & Parser:** Dibaca oleh `sshd` saat startup dan di `SIGHUP` (`systemctl reload sshd`).
- **Anatomi Tingkat Karakter:**
  1. **Sintaks:** `Keyword Argument1 [Argument2 ...]` dipisahkan dengan spasi (spasi/tab) atau satu `=` (`Port 22` dan `Port=22` keduanya valid, meskipun spasi bersifat kanonis).
  2. **Sensitivitas Huruf Besar:** Kata kunci direktif (`PermitRootLogin`, `permitrootlogin`) **tidak peka huruf besar-kecil**; jalur file, nama pengguna, dan nama grup (`AllowGroups wheel`) **peka huruf besar-kecil**.
  3. **Kutipan & Spasi:** Kutipan (`"..."`) **hanya** diperlukan jika argumen berisi spasi (misalnya, `AuthorizedKeysFile ".ssh/authorized_keys .ssh/authorized_keys2"`). `#` yang tidak dikutip memulai komentar; `#` di dalam tanda kutip bersifat literal.
- **Evaluasi Tingkat Semantik (Aturan Kritis):**
  1. **Kemenangan Pertandingan Pertama (Cakupan Global):** Tidak seperti hampir semua file konfigurasi Unix lainnya, `sshd` mengikat kemunculan **pertama** dari arahan global dan secara diam-diam mengabaikan duplikat selanjutnya!
  2. **`Include` Berposisi:** `Include /etc/ssh/sshd_config.d/*.conf` diperluas **tepat pada baris yang muncul** di `/etc/ssh/sshd_config`. Di Ubuntu 22.04+/24.04 dan RHEL 9, `Include` muncul di dekat garis 1—jadi `01-hardening.conf` menang atas `50-cloud-init.conf`, dan keduanya memenangkan garis di bagian bawah `/etc/ssh/sshd_config`.
  3. **Blok `Match` (Cakupan Bersyarat):** Baris `Match` (`Match User`, `Match Group`, `Match Address`) memulai blok bersyarat yang **berakhir hanya pada baris `Match` berikutnya atau EOF**. Blok `Match` **harus** ditempatkan di bagian bawah file (setelah semua arahan global), karena arahan apa pun setelah baris `Match` termasuk dalam blok `Match` tersebut! Dalam koneksi yang cocok, arahan `Match` mengesampingkan default global (masih memenangkan pertandingan pertama di beberapa blok `Match`).
- **Validasi & Perilaku Kesalahan:** `sshd -t` memvalidasi sintaksis; `sshd -T -C user=opsadmin,addr=10.0.0.5` membuang parameter efektif yang tepat untuk koneksi yang disimulasikan. `sshd` menolak untuk memulai atau memuat ulang jika sintaksisnya tidak valid (ditutup secara gagal, mempertahankan sesi aktif yang ada).

```text
# /etc/ssh/sshd_config.d/01-hardening.conf
PermitRootLogin no
PasswordAuthentication no
KbdInteractiveAuthentication no

# Conditional override at bottom of /etc/ssh/sshd_config:
Match Address 10.20.0.0/24 User backup_svc
    AuthenticationMethods publickey
    AllowTcpForwarding no
```


### 8.4 `/etc/sudoers` & `/etc/sudoers.d/*`
- **Tujuan & Parser:** Membaca secara dinamis pada setiap pemanggilan `sudo` oleh `sudoers.so`.
- **Struktur Leksikal & Sintaksis:** Bahasa kebijakan mirip EBNF. Garis yang berakhiran `\` berlanjut. `#include` / `#includedir` adalah **arahan**, bukan komentar!
- **Tata Bahasa:** `USER_SPEC HOST_LIST = (RUNAS_USER:RUNAS_GROUP) [TAG_SPEC:] CMND_LIST`
  - Contoh: `%ops ALL=(ALL:ALL) NOPASSWD: /usr/bin/systemctl restart nginx`
- **Cakupan & Prioritas:** **Kemenangan pertandingan terakhir** untuk pasangan pengguna/perintah tertentu. File di `/etc/sudoers.d/` dibaca dalam urutan leksikal (file yang berisi `.` atau diakhiri dengan `~` diabaikan).
- **Perilaku Validasi & Kesalahan:** `visudo -c`. Kesalahan sintaks menyebabkan `sudo` gagal ditutup dan menolak peningkatan hak istimewa.

### 8.5 Netplan YAML (`/etc/netplan/*.yaml`) vs. File Kunci NetworkManager (`.nmconnection`)
- **Netplan YAML:** YAML ketat pada `network:` (`version: 2`, `renderer: networkd | NetworkManager`, `ethernets:`, `bonds:`, `vlans:`). File harus `0600` yang dimiliki oleh `root:root`. Divalidasi dengan `netplan try` (kembali otomatis setelah 120 detik jika belum dikonfirmasi) atau `netplan generate`.
- **File Kunci Manajer Jaringan:** Format INI (`[connection]`, `[ipv4]`, `[ipv6]`, `[ethernet]`). Harus mode `0600` yang dimiliki oleh `root:root`, jika tidak, NetworkManager akan mengabaikan file demi keamanan. Dimuat ulang melalui `nmcli con reload` + `nmcli con up <id>`.

---

## 9. Instalasi dan Implementasi (Debian/Ubuntu vs. RHEL-Family)

| Subsistem | Debian / Ubuntu | RHEL / Rocky / AlmaLinux |
| :--- | :--- | :--- |
| **Konfigurasi Jaringan** | `/etc/netplan/01-netcfg.yaml` (`netplan apply`) | `/etc/NetworkManager/system-connections/eth0.nmconnection` (`nmcli con reload`) |
| **Konfigurasi Kroni** | `/etc/chrony/chrony.conf` (layanan `chrony`) | `/etc/chrony.conf` (layanan `chronyd`) |
| **Layanan SSH** | `ssh.service` (`openssh-server`) | `sshd.service` (`openssh-server`) |
| **Grup Admin** | `sudo` (GID 27) | `wheel` (GID 10) |
| **Manajer Paket** | `apt` / `dpkg` (`/etc/apt/sources.list.d/*.sources`) | `dnf` / `rpm` (`/etc/yum.repos.d/*.repo`) |
| **Peningkatan Tanpa Pengawasan** | `unattended-upgrades` (`/etc/apt/apt.conf.d/50unattended-upgrades`) | `dnf-automatic` (`/etc/dnf/automatic.conf`) |
| **Pembuatan Pengguna** | `adduser` (interaktif) atau `useradd -m` | `useradd` (membuat rumah secara default) |

### Alur Kerja Penerapan Dasar Manual
1. **Nama Host & Waktu:**
   ``` pesta
   nama hostectl set-nama host aplikasi-01.prod.internal
   tanggal waktu setel zona waktu UTC
   tanggal waktuctl set-ntp benar
   ```
2. **Jaringan Statis (contoh Netplan di Ubuntu):**
   ``` yaml
   # /etc/netplan/01-static.yaml (chmod 600)
   jaringan:
     versi: 2
     penyaji: jaringand
     ethernet:
       ens18:
         alamat: [10.20.1.50/24]
         rute:
           - ke: bawaan
             melalui: 10.20.1.1
         server nama:
           alamat: [10.20.0.10, 10.20.0.11]
           pencarian: [prod.internal]
   ```
   Terapkan dengan aman dengan `netplan try --timeout 60`.
3. **Jaringan Statis (contoh nmcli di RHEL 9):**
   ``` pesta
   nmcli dengan mod ens18 ipv4.metode manual ipv4.alamat 10.20.1.50/24 \
     ipv4.gateway 10.20.1.1 ipv4.dns "10.20.0.10 10.20.0.11" ipv4.dns-pencarian "prod.internal"
   nmcli konfigurasi ens18
   ```
4. **Pengguna Admin & SSH yang Dikeraskan:**
   ``` pesta
   useradd -m -s /bin/bash -G wheel opsadmin # gunakan grup 'sudo' di Debian/Ubuntu
   instal -d -m 700 -o opsadmin -g opsadmin /home/opsadmin/.ssh
   # Tempatkan kunci publik di /home/opsadmin/.ssh/authorized_keys dengan mode 0600
   ```
   Jatuhkan `/etc/ssh/sshd_config.d/99-hardening.conf`:
   ```teks
   IzinRootLogin no
   Otentikasi Kata Sandi no
   KbdInteractiveAuthentication no
   Roda Izinkan Grup
   ```
   Validasi dengan `sshd -t && systemctl reload sshd` (atau `ssh` di Debian/Ubuntu).

---

## 10. Verifikasi dan Validasi

| Komponen | Perintah Verifikasi | Indikator Harapan Sehat |
| :--- | :--- | :--- |
| **Nama Host** | `hostnamectl` | `Static hostname` cocok dengan FQDN; `/etc/hosts` menyelesaikannya. |
| **Waktu / NTP** | `chronyc tracking` | `Leap status : Normal`, offset `System time` < 5 ms, Stratum valid (2–4). |
| **IP Jaringan/Rute** | `ip -br addr; ip route` | Antarmuka `UP`, CIDR yang diharapkan, `default via <gw>` hadir. |
| **DNS** | `resolvectl query google.com` / `dig @10.20.0.10 ...` | `NOERROR`, IP yang diharapkan dikembalikan, rintisan `systemd-resolved` aktif. |
| **SSH** | `sshd -t && sshd -T \| grep -E 'permitroot\|passwordauth'` | Keluar dari `0`; `permitrootlogin no`, `passwordauthentication no`. |
| **Sudo** | `visudo -c && sudo -l -U opsadmin` | `parsed OK`; mencantumkan perintah yang diizinkan yang diharapkan. |
| **Paket** | `apt-get check` / `dnf check` | Keluar dari `0` tanpa ketergantungan yang rusak. |
| **Layanan** | `systemctl --failed` | `0 loaded units listed.` |

---

## 11. Pemecahan masalah

### 11.1 Metode Diagnostik Rekayasa Terstruktur 10 Langkah
1. **Tentukan gejalanya dengan tepat** (misalnya, "SSH hang setelah banner" vs. "Koneksi ditolak").
2. **Periksa cakupan** (pengguna tunggal, host tunggal, atau seluruh subnet?).
3. **Verifikasi perubahan terkini** (`journalctl -u <unit> --since "1 hour ago"`, `/etc/ssh/sshd_config.d/`, `dnf history` / `/var/log/apt/history.log`).
4. **Periksa Lapisan 1/2 (Link/MAC):** `ip -s link show dev ens18` (carrier `UP`, kesalahan RX/TX = 0).
5. **Periksa Lapisan 3 (IP/Routing):** `ip addr`, `ip route get <dest>`, `ping -c 2 <gateway>`.
6. **Periksa Lapisan 4 (Port/Firewall):** `ss -tulpn`, `nft list ruleset` / `firewall-cmd --list-all`.
7. **Periksa Lapisan 7 (DNS/Resolusi Nama):** `resolvectl status`, `dig +trace` atau `getent hosts <name>`.
8. **Periksa Sintaks Layanan & Konfigurasi:** `systemctl status <unit>`, `sshd -t`, `visudo -c`, `chronyd -p`.
9. **Periksa Kerangka Keamanan:** `ausearch -m avc -ts recent` (SELinux di RHEL) atau `aa-status` / `dmesg | grep DENIED` (AppArmor di Ubuntu).
10. **Bentuk hipotesis, uji perbaikan minimal, verifikasi, dan dokumentasikan.**

### 11.2 Mode Kegagalan Umum
- **Izin Netplan terlalu terbuka:** `Permissions for /etc/netplan/01-netcfg.yaml are too open` → `chmod 600 /etc/netplan/*.yaml`.
- **Symlink `/etc/resolv.conf` rusak:** Ditimpa oleh file statis atau hook `dhclient`, melewati `systemd-resolved`. Perbaiki: `ln -sf /run/systemd/resolve/stub-resolv.conf /etc/resolv.conf`.
- **SSH `PasswordAuthentication no` diganti:** `50-cloud-init.conf` di `/etc/ssh/sshd_config.d/` memiliki `PasswordAuthentication yes` dan disertakan *sebelum* pengaturan `sshd_config` (kemenangan pertandingan pertama). Cara mengatasinya: buat `01-hardening.conf` atau hapus `50-cloud-init.conf`.
- **Chrony terjebak di `^?` (tidak dapat dijangkau):** UDP/123 keluar diblokir oleh firewall atau kegagalan DNS saat boot. Periksa `ss -uapn | grep chrony` dan `tcpdump -ni any port 123`.

---

## 12. Keamanan

- **Pengerasan SSH:** Nonaktifkan login root (`PermitRootLogin no`), nonaktifkan autentikasi sandi/keyboard-interaktif (`PasswordAuthentication no`), batasi pada kunci `ssh-ed25519` atau ECDSA, terapkan `MaxAuthTries 3`, `LoginGraceTime 30`, dan `AllowUsers`/`AllowGroups`.
- **Sudo Least Privilege:** Jangan pernah memberikan `ALL=(ALL) NOPASSWD: ALL` ke akun aplikasi atau junior. Hindari memberikan `sudo` kepada editor (`vim`, `less`, `nano`) atau juru bahasa (`python3`) tanpa `NOEXEC:`—mereka mengizinkan pelolosan shell sepele (`:!bash`).
- **Integritas Paket:** Jangan pernah menggunakan `--nogpgcheck` (`dnf`) atau `--allow-unauthenticated` (`apt`) dalam produksi. Sematkan repositori menggunakan `Signed-By` di file deb822 `.sources`, bukan `/etc/apt/trusted.gpg` global.
- **Keamanan Waktu:** Gunakan NTP yang diautentikasi (NTS melalui kata kunci `nts` di `chrony.conf`) atau server Stratum 2 redundan internal untuk mencegah serangan peralihan waktu MITM yang melewati masa berlaku sertifikat TLS atau perlindungan pemutaran ulang.

---

## 13. Rekayasa Lanjutan

- **Network Bonding & LACP (802.3ad):** Gabungkan dua NIC fisik ke dalam satu antarmuka yang tahan terhadap kesalahan dan beban seimbang (`mode: 802.3ad`, `lacp-rate: fast`, `mii-monitor-interval: 100` di Netplan; `nmcli con add type bond bond.options "mode=802.3ad,miimon=100"` di RHEL).
- **Perutean Berbasis Kebijakan (Host Multi-Home):** Saat sebuah host memiliki dua NIC pada subnet berbeda, perutean tabel tunggal standar menyebabkan lalu lintas kembali asimetris. Buat tabel perutean khusus di `/etc/iproute2/rt_tables` dan ikat aturan IP sumber (`ip rule add from 10.30.1.50/32 table 100`).
- **Sertifikat SSH (Ditandatangani CA):** Ganti distribusi `authorized_keys` statis dengan SSH CA internal (`ssh-keygen -s ca_key -I user_id -n opsadmin -V +8h id_ed25519.pub`). Host hanya mempercayai `TrustedUserCAKeys /etc/ssh/ca.pub`, menghilangkan penyebaran rotasi kunci.
- **Peningkatan & Livepatching Tanpa Pengawasan:** Konfigurasikan `unattended-upgrades` (Debian/Ubuntu) atau `dnf-automatic` (RHEL) untuk pembaruan khusus keamanan, dipasangkan dengan `needrestart` / `needs-restarting -r` untuk mendeteksi pembaruan kernel/glibc yang memerlukan reboot, atau Canonical Livepatch / RHEL `kpatch` untuk mitigasi CVE tanpa reboot.

---

## 14. Laboratorium Praktek

### Lab C1-A: Penyediaan, Jaringan Statis, Chrony, dan Pengerasan SSH (dengan Injeksi Kesalahan)

1. **Tujuan Pembelajaran:** Mengonfigurasi VM Linux baru dengan identitas deterministik, sinkronisasi NTP, jaringan statis, `sudo` dengan hak istimewa paling rendah, dan SSH yang diperkuat; kemudian mendiagnosis kesalahan yang disuntikkan.
2. **Pengetahuan yang Diperlukan:** Bagian 3–12 modul ini.
3. **Lingkungan yang Diperlukan:** 1 VM KVM/QEMU (Ubuntu 24.04 LTS atau Rocky Linux 9) dengan akses konsol (virsh/serial) dan 1 NIC virtual (`ens18` / `enp1s0`).
4. **Topologi:**
   ```
   [Host: lab-c1 (192.168.122.50/24)] ---> [Gateway/DNS: 192.168.122.1] ---> [NTP Pool]
   ```
5. **Paket Pengalamatan:** IP `192.168.122.50/24`, Gateway `192.168.122.1`, DNS `192.168.122.1`, Nama Host `lab-c1.sea.internal`.
6. **Kondisi Awal:** VM baru dengan sewa DHCP dan akses kata sandi `root` melalui konsol.
7. **Tugas:**
   1. Tetapkan nama host ke `lab-c1.sea.internal` dan zona waktu ke `UTC`.
   2. Konfigurasikan IP statis `192.168.122.50/24` menggunakan Netplan (Ubuntu) atau `nmcli` (Rocky).
   3. Konfigurasikan `chrony` dengan `makestep 1.0 3` dan verifikasi sinkronisasi.
   4. Buat pengguna `sysops`, tambahkan ke `sudo`/`wheel`, konfigurasikan autentikasi kunci SSH Ed25519, dan buat aturan `sudoers.d/sysops` yang hanya mengizinkan `/usr/bin/systemctl restart chrony*` tanpa kata sandi.
   5. Mengeraskan `sshd` (`PermitRootLogin no`, `PasswordAuthentication no`).
8. **Perilaku yang Diharapkan:** Login kunci SSH saat `sysops` berhasil; `root` dan login kata sandi ditolak; `chronyc tracking` menunjukkan `Normal`.
9. **Perintah Verifikasi:**
   - `hostnamectl --static` → `lab-c1.sea.internal`
   - `chronyc tracking` → `Leap status : Normal`
   - `sudo -l -U sysops` → `(root) NOPASSWD: /usr/bin/systemctl restart chrony*`
10. **Skenario Kegagalan (Injeksi Kesalahan):**
    - *Kesalahan 1 (Pengabaian SSH):* Buat `/etc/ssh/sshd_config.d/00-break.conf` dengan `PasswordAuthentication yes` dan muat ulang `sshd`. Amati mengapa `99-hardening.conf` diabaikan (kemenangan pertandingan pertama).
    - *Kesalahan 2 (Kerusakan DNS):* Ganti `/etc/resolv.conf` dengan `nameserver 192.0.2.1` (lubang hitam TEST-NET-1) dan amati resolusi kumpulan `chrony` dan kegagalan `apt`/`dnf`.
    - *Kesalahan 3 (Kesalahan Sintaks Sudoers):* Tulis `sysops ALL=(ALL) NOPASSWD /bin/ls` (titik dua yang hilang) ke dalam `/etc/sudoers.d/broken` menggunakan `tee` (melewati `visudo`). Amati `sudo` gagal ditutup.
11. **Panduan Mengatasi Masalah Sistematis:**
    - Untuk Kesalahan 1: Jalankan `sshd -T | grep passwordauthentication` untuk melihat nilai efektif; periksa termasuk pesanan di `/etc/ssh/sshd_config`.
    - Untuk Kesalahan 2: Jalankan `resolvectl status` dan `ls -l /etc/resolv.conf` untuk mendeteksi symlink yang ditimpa; pulihkan symlink ke `/run/systemd/resolve/stub-resolv.conf` (atau file yang dikelola NM).
    - Untuk Kesalahan 3: Masuk melalui konsol/root (atau `pkexec` jika tersedia), jalankan `visudo -c` untuk menentukan nomor baris yang tepat di `/etc/sudoers.d/broken`, dan perbaiki atau hapus.
12. **Pembersihan & Pemulihan:** Hapus file drop-in pengujian, pulihkan `sshd_config`, verifikasi `systemctl --failed` kosong.
13. **Eksperimen Lebih Lanjut:** Konfigurasikan ISO `NoCloud` lokal (label volume `cidata`) dengan `user-data` dan `meta-data` untuk mengotomatiskan seluruh lab melalui `cloud-init`.

---

## 15. Penilaian

| Tingkat | Soal/Tugas Kompetensi |
| :--- | :--- |
| **Level 1 (Ingat)** | Apa perbedaan antara `/etc/chrony/chrony.conf` dan `/etc/chrony.conf`, dan apa fungsi direktif `iburst`? |
| **Level 2 (Pemahaman)** | Jelaskan mengapa `sshd_config` menggunakan semantik kemenangan pertandingan pertama sementara `/etc/sudoers` menggunakan semantik kemenangan pertandingan terakhir, dan bagaimana penempatan `Include` memengaruhi `sshd`. |
| **Tingkat 3 (Aplikasi)** | Tulis file Netplan YAML dan urutan perintah `nmcli` yang setara untuk mengonfigurasi `eth0` dengan `10.10.5.20/24`, gateway `10.10.5.1`, dan DNS `10.10.5.2`. |
| **Level 4 (Analisis)** | Host melakukan booting tanpa konektivitas jaringan setelah pengeditan Netplan. `ip link` menunjukkan `eth0` adalah `DOWN` dan `journalctl -u systemd-networkd` menunjukkan tidak ada konfigurasi yang diterapkan. Diagnosis penyebabnya (misalnya, izin file `0644` atau kesalahan sintaksis YAML). |
| **Level 5 (Arsitektur)** | Rancang pipeline penyediaan bare-metal tanpa sentuhan menggunakan sertifikat iPXE, Kickstart/Autoinstall, `cloud-init`, dan SSH CA untuk armada 500 node. Membenarkan setiap protokol dan batasan keamanan. |

---

## 16. Referensi

- **RFC 2131:** *Protokol Konfigurasi Host Dinamis* (DHCP) — IETF.
- **RFC 4578:** *Opsi Protokol Konfigurasi Host Dinamis (DHCP) untuk Intel Preboot Execution Environment (PXE)* — IETF.
- **RFC 5905:** *Protokol Waktu Jaringan Versi 4: Spesifikasi Protokol dan Algoritma* — IETF.
- **RFC 8915:** *Keamanan Waktu Jaringan untuk Protokol Waktu Jaringan* — IETF.
- **RFC 4251/4252/4253:** *Arsitektur Protokol Secure Shell (SSH), Otentikasi, dan Lapisan Transportasi* — IETF.
- **Halaman manual Linux:** `useradd(8)`, `chage(1)`, `passwd(5)`, `shadow(5)`, `sshd_config(5)`, `sudoers(5)`, `visudo(8)`, `chrony.conf(5)`, `chronyc(1)`, `nsswitch.conf(5)`.
- **Dokumentasi sistemd:** `systemd-resolved.service(8)`, `systemd-networkd.service(8)`, `hostnamectl(1)`, `timedatectl(1)`, `systemctl(1)`.
- **Pedoman Hulu:**
  - Dokumentasi cloud-init: `https://cloudinit.readthedocs.io/`
  - Dokumentasi Netplan: `https://netplan.readthedocs.io/`
  - Dokumentasi Manajer Jaringan: `https://networkmanager.dev/docs/`
  - Dokumentasi Kroni: `https://chrony-project.org/documentation.html`
  - Buku Panduan Administrator Debian & Panduan Red Hat Enterprise Linux 9 Mengonfigurasi dan Mengelola Jaringan.
