---
i18n:
  source: subjects/dhcp/f2-dhcp-and-time-sync.md
  source_hash: 3893eab0195a
  status: translated
---

# F2: Protokol Konfigurasi Host Dinamis (DHCP) dan Sinkronisasi Waktu (NTP/Chrony)

**Domain:** F — DNS, DHCP, Sinkronisasi Waktu, Kriptografi & PKI  
**Status:** Selesai  
**Prasyarat:** Pengalamatan Ethernet/MAC, subnet IPv4/IPv6, siaran UDP/unicast, layanan systemd.

---

## 1. Pendahuluan dan Definisi Masalah

### Apa itu DHCP dan Sinkronisasi Waktu
1. **DHCP (Protokol Konfigurasi Host Dinamis):** Protokol bootstrap jaringan otomatis yang secara dinamis menetapkan alamat IPv4/IPv6, subnet mask, gateway default, pemecah masalah DNS, dan parameter boot (seperti server PXE/TFTP) ke host yang bergabung dalam jaringan.
2. **Sinkronisasi Waktu (NTP / Chrony):** Rangkaian protokol terdistribusi yang menyinkronkan jam sistem operasi di seluruh host jaringan ke Waktu Universal Terkoordinasi (UTC) dalam milidetik (LAN/WAN) atau sub-mikrodetik (PTP/stamping waktu perangkat keras).

### Masalah yang Mereka Selesaikan
- **Tanpa DHCP:** Setiap host memerlukan konfigurasi IP statis manual. Memindahkan laptop antar VLAN, menskalakan VM/kontainer sementara, atau memberi nomor ulang pada subnet menjadi tidak mungkin dilakukan secara operasional, dan kesalahan ketik yang dilakukan manusia menyebabkan konflik alamat IP senyap.
- **Tanpa Sinkronisasi Waktu:** Osilator kristal kuarsa yang berjalan bebas pada motherboard server mengalami perubahan sebesar 10–100 bagian per juta (ppm)—kira-kira 1 hingga 9 detik per hari. Jam yang tidak disinkronkan rusak:
  - **Kriptografi & Auth:** Kerberos (batas kemiringan 5 menit), jendela validitas TLS/X.509 `notBefore`/`notAfter`, pemeriksaan DNSSEC `RRSIG`, dan TOTP/MFA.
  - **Sistem Terdistribusi:** Pengatur waktu penyewaan Raft/Paxos, pemesanan transaksi MVCC database (misalnya, CockroachDB/Spanner), penelusuran terdistribusi, dan korelasi log keamanan di seluruh SIEM.

### Alternatif dan Motivasi Sejarah
- **RARP (RFC 903) & BOOTP (RFC 951):** RARP hanya beroperasi pada Layer 2 (tidak dapat melintasi router atau menyuplai subnet mask/gateway); BOOTP menambahkan bidang transportasi dan gateway UDP/IP (`giaddr`) tetapi tidak memiliki kumpulan alamat dinamis dan masa berlaku sewa. DHCPv4 (RFC 2131) memperluas BOOTP dengan sewa berbatas waktu dan opsi TLV yang dapat diperluas.
- **IPv6 SLAAC (RFC 4862):** Memungkinkan konfigurasi otomatis tanpa kewarganegaraan melalui Iklan Router (RA), namun tidak dapat memberikan opsi perusahaan lengkap (domain pencarian DNS, server NTP, PXE) atau pelacakan alamat terpusat tanpa **DHCPv6** (RFC 8415).
- **`ntpd` lama vs. `chronyd`:** `ntpd` adalah referensi implementasi NTPv4 selama beberapa dekade, namun `chronyd` (sekarang default pada RHEL 8/9 dan Debian/Ubuntu modern) menyatu dalam hitungan detik, bukan menit, menangani jaringan yang terputus-putus dan penangguhan/pelanjutan VM dengan baik, dan mendukung **Keamanan Waktu Jaringan (NTS, RFC 8915)**.

---

## 2. Sejarah dan Terminologi

### Evolusi Sejarah
- **1985 (NTPv0, RFC 958) → 2010 (NTPv4, RFC 5905):** David L. Mills merancang NTP untuk mendisiplinkan osilator lokal menggunakan pemfilteran statistik penundaan bolak-balik jaringan.
- **1993 (RFC 1531) → 1997 (RFC 2131):** Ralph Droms menstandardisasi DHCPv4.
- **2003 (RFC 3315) → 2018 (RFC 8415):** DHCPv6 distandarisasi dan dikonsolidasikan.
- **2022 (ISC DHCP EOL):** ISC mengakhiri pemeliharaan untuk `isc-dhcp-server` (`dhcpd`), menetapkan **ISC Kea** sebagai pengganti modularnya yang modern.

### Mekanisme Konfigurasi Dinamis dan Pendisiplinan Waktu

Daripada menghafal akronim yang terisolasi, selidikilah bagaimana identitas host dan koordinasi temporal dipertahankan di seluruh jaringan perusahaan:
- **Jabat Tangan DHCPv4 (`DORA`)**: Ketika host yang belum dikonfigurasi melakukan booting, ia menyiarkan paket DHCP Discover dari `0.0.0.0:68` ke `255.255.255.255:67`. Server merespons dengan Offer; klien menyiarkan Request resmi yang berkomitmen pada satu penawaran; dan server yang dipilih menyimpulkan pertukaran dengan Acknowledge (`ACK`).
- **Agen Relai dan Penerusan Lintas Subnet (`GIADDR`)**: Karena router membuang paket broadcast secara default, klien pada subnet jarak jauh tidak dapat menjangkau server DHCP pusat secara langsung. Agen Relai DHCP pada router lokal mencegat broadcast Discover, mengisi bidang Gateway IP Address (`GIADDR`) dengan IP antarmukanya sendiri pada subnet tersebut, dan mengirimkan paket secara unicast ke server DHCP sehingga server mengetahui kumpulan subnet mana yang harus diambil.
- **Siklus Hidup Sewa (`T1` & `T2`)**: Sewa mewakili hibah berbatas waktu. Pada 50% dari waktu sewa (`T1`), klien mencoba memperbarui langsung dengan server penerbit melalui Request unicast. Jika server tersebut tidak responsif, klien memasuki rebinding pada 87,5% (`T2`), menyiarkan Request ke server DHCP mana pun yang tersedia sebelum masa sewa berakhir.
- **DHCPv6 Stateful (`SARR`) & DUID**: Dalam lingkungan IPv6 yang memerlukan penetapan stateful, host menggunakan Solicit, Advertise, Request, Reply (`SARR`) melalui port UDP 546/547, mereferensikan DHCP Unique Identifiers (`DUID`) dan Identity Association Identifiers (`IAID`), bukan alamat MAC mentah.
- **Hierarki Strata Jam**: Network Time Protocol (`NTPv4`, RFC 5905) menyinkronkan osilator kuarsa lokal di seluruh hierarki terbalik: perangkat Stratum 0 (jam cesium atom, penerima GPS); server primer Stratum 1 yang terhubung langsung ke perangkat keras Stratum 0; dan server perusahaan Stratum 2–4 yang menyinkronkan melalui tautan jaringan.
- **Pendisiplinan Jam: Slewing vs. Stepping**: Ketika pergeseran jam lokal terjadi, kernel sistem operasi lebih memilih **Slewing** (secara bertahap menyesuaikan frekuensi detak jam melalui `adjtimex` atau `chronyd`) sehingga waktu maju secara monoton tanpa lompatan mundur yang merusak transaksi basis data. Lompatan jam instan (**Stepping**) hanya diizinkan selama boot awal ketika offset melebihi beberapa detik.

---

## 3. Dasar-dasar

### 3.1 Siklus Hidup & Timer DHCPv4 DORA
Karena klien booting belum memiliki alamat IP, akuisisi awal menggunakan siaran Layer 2/Layer 3 (`255.255.255.255`):
1. **DISCOVER (`0.0.0.0:68 -> 255.255.255.255:67`):** Klien menyiarkan paket penemuan dengan ID Transaksi 32-bit acak (`xid`) dan alamat MAC-nya (`chaddr`).
2. **PENAWARAN (`Server:67 -> Client:68`):** Satu atau lebih server DHCP mengusulkan IP yang tersedia (`yiaddr`), subnet mask, gateway, DNS, dan durasi sewa.
3. **PERMINTAAN (`0.0.0.0:68 -> 255.255.255.255:67`):** Klien **menyiarkan** penerimaannya atas tawaran *satu* server (diidentifikasi melalui Pengidentifikasi Server Opsi 54), secara implisit menolak semua tawaran server lain sehingga mereka mengembalikan IP mereka ke kumpulan mereka.
4. **ACK (`Server:67 -> Client:68`):** Server melakukan sewa ke penyimpanan persisten dan mengonfirmasi opsi. Klien melakukan pemeriksaan ARP serampangan (DAD) sebelum mengonfigurasi antarmuka.

**Siklus Hidup Perpanjangan Sewa:**
- **0% – 50% (`BOUND`):** Klien menggunakan IP secara normal.
- **50% (`T1`, `RENEWING`):** Klien mengirim **unicast** `DHCPREQUEST` langsung ke server penerbit (`ciaddr` = IP saat ini).
- **87,5% (`T2`, `REBINDING`):** Jika `T1` tidak menerima `DHCPACK` (misalnya, server utama sedang down), klien **menyiarkan** `DHCPREQUEST` ke server DHCP mana pun di segmen tersebut.
- **100% (Kedaluwarsa):** Klien harus segera mendekonfigurasi IP dan memulai ulang `DORA`.

### 3.2 DHCPv6: Tanpa kewarganegaraan vs. Berstatus (RFC 8415)
Iklan Router (ICMPv6 Tipe 134) yang dikirim oleh router IPv6 subnet mengontrol perilaku klien melalui dua tanda:
- **DHCPv6 Stateless (`M=0, O=1`):** Host membuat alamat IPv6-nya sendiri melalui SLAAC (menggunakan awalan RA + akhiran EUI-64/privasi), lalu mengirimkan `INFORMATION-REQUEST` ke multicast `ff02::1:2` (UDP/547) untuk mengambil opsi DNS/NTP saja.
- **Stateful DHCPv6 (`M=1`):** Host berjalan penuh **SARR** (`SOLICIT` -> `ADVERTISE` -> `REQUEST` -> `REPLY`) menggunakan port UDP 546 (klien) dan 547 (server) untuk menerima alamat IPv6 (`IA_NA`) atau awalan delegasi (`IA_PD`).

### 3.3 NTP Stratum & Jam Disiplin Matematika
NTP menukar 4 cap waktu per polling: $T_1$ (klien TX), $T_2$ (server RX), $T_3$ (server TX), $T_4$ (klien RX).
- **Penundaan pulang pergi:** $\delta = (T_4 - T_1) - (T_3 - T_2)$
- **Offset jam:** $\theta = \frac{(T_2 - T_1) + (T_3 - T_4)}{2}$

Perhatikan bahwa NTP mengasumsikan **jalur jaringan simetris** (penundaan keluar $\approx$ penundaan pengembalian). `chronyd` menerapkan regresi linier pada sampel terbaru untuk memperkirakan offset $\theta$ dan penyimpangan frekuensi osilator (ppm), lalu memanggil Linux `adjtimex(2)` untuk **mematikan** jam kernel dengan lancar (atau **melangkah** jika offset melebihi ambang batas `makestep`).

---

## 4. Arsitektur

### 4.1 Arsitektur Relai DHCP (Lintas Subnet)
Siaran (`255.255.255.255`) tidak melintasi router Layer 3. Daripada menerapkan server DHCP terpisah di dalam setiap VLAN, jaringan perusahaan menggunakan **DHCP Relay Agent** (`dhcrelay` / router `ip helper-address`):
1. Relai mendengarkan siaran `DHCPDISCOVER` pada antarmuka VLAN klien.
2. Ini mengisi kolom `giaddr` (Alamat IP Gateway) dengan IP-nya sendiri pada VLAN klien tersebut, menambah `hops`, dan meneruskan paket melalui **unicast** ke server DHCP pusat.
3. Server DHCP memeriksa `giaddr` agar cocok dengan kumpulan `subnet4` yang benar, dan unicast `DHCPOFFER` kembali ke `giaddr` (UDP/67), yang dikirimkan relai ke klien pada Lapisan 2.

```mermaid
sequenceDiagram
    participant C as Client (VLAN 20)
    participant R as Relay Agent (10.20.0.1)
    participant S as DHCP Server (10.10.0.50)

    C->>R: DHCPDISCOVER (Broadcast, giaddr=0.0.0.0)
    R->>S: DHCPDISCOVER (Unicast, giaddr=10.20.0.1)
    S->>R: DHCPOFFER (Unicast to 10.20.0.1, yiaddr=10.20.0.100)
    R->>C: DHCPOFFER (to Client MAC, yiaddr=10.20.0.100)
```


### 4.2 Arsitektur Kroni
- **`chronyd`:** Daemon istimewa/kotak pasir yang mengelola soket klien/server NTP UDP/123, NTS-KE (TCP/4460), dan disiplin jam kernel.
- **`chronyc`:** Klien kontrol CLI berkomunikasi dengan `chronyd` melalui soket domain Unix lokal (`/run/chrony/chronyd.sock`, root-only untuk perintah mutasi) atau UDP/323 (`127.0.0.1`, kueri read-only).

---

## 5. Mekanisme Internal

### 5.1 Struktur Paket DHCPv4 (RFC 2131 / RFC 2132)

```
 0                   1                   2                   3
 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|     op (1)    |   htype (1)   |   hlen (1)    |   hops (1)    |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                            xid (4)                            |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|           secs (2)            |           flags (2)           |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                          ciaddr (4)                           |  Client IP (if renewing)
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                          yiaddr (4)                           |  'Your' (offered) IP
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                          siaddr (4)                           |  Next server (PXE/TFTP)
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                          giaddr (4)                           |  Relay Agent IP
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                          chaddr (16)                          |  Client MAC address
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                    sname (64) & file (128)                    |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                    options (variable, TLV)                    |  Magic Cookie 0x63825363
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
```

- **Opsi Utama:** `1` (Subnet Mask), `3` (Router), `6` (DNS), `15` (Nama Domain), `42` (Server NTP), `51` (Waktu Sewa), `53` (Jenis Pesan), `54` (ID Server), `82` (Informasi Agen Relai — ID Sirkuit / ID Jarak Jauh).

### 5.2 Interaksi Kernel Linux
- **DHCP:** Klien (`dhclient`, `systemd-networkd`, `NetworkManager`) membuka soket `AF_PACKET` (`SOCK_RAW`) untuk mengirim/menerima frame Ethernet sebelum antarmuka memiliki alamat IP. Server memerlukan `CAP_NET_BIND_SERVICE` untuk UDP/67 dan `CAP_NET_RAW` untuk pemeriksaan konflik ARP/ICMP mentah.
- **Chrony:** Menggunakan syscall `adjtimex(2)` / `clock_adjtime(2)` untuk menyesuaikan kernel `tick` dan `freq` (memerlukan `CAP_SYS_TIME`), menghilangkan hak akses root ke `_chrony` (Debian) atau `chrony` (RHEL).

---

## 6. Ketergantungan

| Ketergantungan | Alasan Diperlukan |
| :--- | :--- |
| **Port UDP 67/68 (DHCPv4), 546/547 (DHCPv6)** | Transportasi protokol; firewall harus mengizinkan siaran `0.0.0.0 -> 255.255.255.255` pada UDP/67. |
| **Port UDP 123 (NTP) & Port TCP 4460 (NTS-KE)** | Pertukaran sinkronisasi waktu dan pembuatan kunci NTS berbasis TLS. |
| **Penyimpanan Persisten (`/var/lib/kea/`, `/var/lib/chrony/`)** | Menyimpan database sewa (bertahan dari reboot server tanpa mengeluarkan IP duplikat) dan `chrony.drift` (file frekuensi osilator). |
| **RTC (`/dev/rtc0`)** | Jam Waktu Nyata Perangkat Keras diunggulkan oleh `rtcsync` sehingga booting dimulai di dekat UTC. |

---

## 7. Antarmuka Baris Perintah

### Referensi Cepat (Ringkasan 13 Dimensi)

#### `chronyc`
1. **Identitas biner:** `/usr/bin/chronyc` — paket `chrony` (keluarga Debian/Ubuntu dan RHEL).
2. **Tujuan & masalah terpecahkan:** Memeriksa status sinkronisasi `chronyd`, sumber NTP, pelacakan penyimpangan, dan mengeluarkan perintah administratif runtime.
3. **Tata bahasa sintaksis:** `chronyc [-h host] [-p port] [-n] [-c] [-m] [command...]`
4. **Opsi & pengubah:** `-n` (tidak ada pencarian balik DNS), `-c` (output CSV), subperintah: `tracking`, `sources -v`, `sourcestats -v`, `makestep`, `ntsdata`, `clients`.
5. **Input:** Subperintah CLI atau `stdin` interaktif; terhubung ke `/run/chrony/chronyd.sock` (root lokal) atau `127.0.0.1:323`.
6. **Keluaran:** Tabel `stdout` (`^*` = disinkronkan, `^+` = digabungkan, `^-` = dikecualikan, `^?` = tidak dapat dijangkau); `stderr` untuk kesalahan soket/auth.
7. **Efek samping:** Hanya baca untuk subperintah kueri; memutasi jam kernel untuk `makestep` atau `burst`.
8. **Izin:** Pengguna yang tidak memiliki hak istimewa dapat menjalankan kueri hanya-baca melalui UDP/323; perintah mutasi negara memerlukan root melalui soket Unix.
9. **Status keluar:** `0` = sukses; `1` = perintah gagal atau `chronyd` tidak dapat dijangkau.
10. **Verifikasi:** `chronyc tracking` -> centang `Leap status : Normal`, `Stratum`, dan `System time`.
11. **Diagnosis kesalahan:** `506 Cannot talk to daemon` -> `chronyd` berhenti; `^?` di semua sumber -> UDP/123 diblokir atau DNS gagal.
12. **Penemuan:** `man 1 chronyc`, `chronyc help`.
13. **Catatan Distribusi/versi:** CLI upstream yang identik di Debian dan RHEL; Debian menjalankan daemon sebagai `_chrony`, RHEL sebagai `chrony`.

#### `kea-dhcp4`
1. **Identitas biner:** `/usr/sbin/kea-dhcp4` — paket `kea-dhcp4-server` (Debian/Ubuntu), `kea` (keluarga RHEL).
2. **Tujuan & masalah terpecahkan:** Daemon server DHCP ISC Kea IPv4 dan validator konfigurasi JSON offline.
3. **Tata bahasa sintaksis:** `kea-dhcp4 [-c config_file] [-t config_file] [-d] [-v] [-V]`
4. **Opsi & pengubah:** `-t <file>` (menguji sintaks/skema konfigurasi dan keluar), `-c <file>` (dijalankan dengan konfigurasi), `-d` (logging debug verbose ke stdout).
5. **Input:** Konfigurasi JSON (`/etc/kea/kea-dhcp4.conf`), sewa CSV/database (`/var/lib/kea/kea-leases4.csv`).
6. **Output:** Diagnostik validasi atau log daemon ke `stdout`/`stderr`/syslog.
7. **Efek samping:** `-t` hanya bersifat baca-saja; menjalankan daemon mengikat UDP/67 dan menulis file sewa.
8. **Izin:** `-t` memerlukan akses baca untuk konfigurasi; daemon memerlukan `CAP_NET_BIND_SERVICE` + `CAP_NET_RAW` (atau root) dan akses tulis ke `/var/lib/kea/`.
9. **Status keluar:** `0` = konfigurasi valid / keluar bersih; bukan nol = kesalahan sintaksis, skema, atau soket JSON.
10. **Verifikasi:** `kea-dhcp4 -t /etc/kea/kea-dhcp4.conf` dan `ss -ulnp | grep :67`.
11. **Diagnosis kesalahan:** `Syntax check failed` -> JSON tidak valid (sering kali di belakang koma) atau parameter Kea tidak diketahui.
12. **Penemuan:** `man 8 kea-dhcp4`, `kea-dhcp4 -h`.
13. **Catatan distribusi/versi:** Layanan Debian adalah `kea-dhcp4-server.service` (pengguna `_kea`); Layanan RHEL adalah `kea-dhcp4.service` (pengguna `kea`).

---

### Pedagogi Perintah Mendalam (Analisis 10 Bagian)

#### 7.1 `chronyc` — Inspeksi & Kontrol Waktu Proses Chrony

**A. Masalah & Motivasi**  
Jam sistem dapat melayang secara diam-diam atau kehilangan rekan NTP hulunya tanpa membuat aplikasi apa pun mogok—hingga tiket Kerberos gagal atau jabat tangan TLS menolak sertifikat yang valid. `timedatectl` hanya melaporkan boolean `synchronized: yes/no`. Insinyur memerlukan `chronyc` untuk memeriksa *server NTP mana* yang dapat dijangkau, *berapa* banyak offset/jitter yang ada, *berapa* laju penyimpangan osilator, dan untuk memaksa koreksi jam segera ketika memulihkan dari lompatan snapshot VM yang besar.

**B. Identitas Perintah**  
`/usr/bin/chronyc` — bagian dari paket `chrony` pada distribusi keluarga Debian/Ubuntu dan RHEL.

**C. Tata Bahasa Sintaks**  

```
chronyc [-4|-6] [-n] [-c] [-d] [-h host] [-p port] [-m] [command...]
```


**D. Penjelasan Token demi Token**  
Pertimbangkan perintah diagnostik utama:

```bash
chronyc -n sources -v
```

- `chronyc`: Memanggil klien kontrol Chrony.
- `-n`: **Output IP numerik (nonaktifkan DNS terbalik).** *Jika dihilangkan:* `chronyc` mencoba pencarian PTR untuk setiap IP server NTP. Jika jam sistem Anda salah parah dan validasi DNSSEC aktif, kueri DNS akan `SERVFAIL` dan `chronyc sources` akan hang selama 15–30 detik! Selalu gunakan `-n` selama pemadaman listrik.
- `sources`: **Subperintah.** Kueri `chronyd` untuk semua rekan/kumpulan NTP yang dikonfigurasi dan status sinkronisasinya.
- `-v`: **Legenda header verbose.** Mencetak legenda yang menjelaskan setiap kolom (`M`, `S`, `Name/IP address`, `Stratum`, `Poll`, `Reach`, `LastRx`, `Last sample`). *Jika dihilangkan:* Mencetak tabel tanpa legenda.

Dan pertimbangkan perintah korektif:

```bash
sudo chronyc makestep
```

- `makestep`: Memaksa `chronyd` untuk segera **melangkah** (melompat) jam sistem agar sesuai dengan offset terbaik saat ini, alih-alih menunggu berjam-jam untuk **memperlambat** offset multi-detik. Memerlukan `sudo` karena terhubung ke `/run/chrony/chronyd.sock` untuk mengubah waktu kernel.

**E. Analisis Keputusan Teknik: Chrony Slew vs. Step**  
- **Slewing (Default):** `chronyd` menyesuaikan frekuensi jam hingga ~8,3% (biasanya jauh lebih sedikit, misalnya 500 ppm) sehingga waktu tidak pernah bergerak mundur dan tidak pernah melompat maju. **Mengapa:** Database (PostgreSQL, MySQL, Dll), sistem build `make`, tugas cron, dan cache sesi TLS mengandalkan waktu yang monoton; langkah mundur dapat merusak pemesanan transaksi atau melewatkan/menggandakan pekerjaan yang dijadwalkan.
- **Melangkah (`makestep 1.0 3` atau `chronyc makestep`):** Melompati jam secara instan. **Saat aman:** Hanya selama booting awal (3 pembaruan pertama di `makestep 1.0 3`, sebelum database aplikasi dimulai) atau selama pemeliharaan darurat saat VM melanjutkan dari snapshot yang berumur beberapa jam dan mati >1 detik.

**F. Semantik Input/Output**  
- **Simbol keluaran di `sources`:**
  - `^*`: Sumber tersinkronisasi terbaik saat ini (referensi utama).
  - `^+`: Sumber gabungan (termasuk dalam rata-rata tertimbang).
  - `^-`: Dikecualikan oleh algoritma penggabungan (outlier/jitter tinggi).
  - `^?`: Tidak dapat dijangkau atau belum tersinkronisasi (`Reach = 0`).
  - Kolom `Reach`: register geser oktal 8-bit dari 8 jajak pendapat terakhir. `377` ($11111111_2$) = semua 8 berhasil; `0` = semua gagal.

**G. Eksekusi & Pengamatan yang Dapat Direproduksi**  

```bash
$ chronyc -n sources -v
MS Name/IP address         Stratum Poll Reach LastRx Last sample
===============================================================================
^* 10.10.1.10                    2   6   377    24   -112us[ -145us] +/-   12ms
^+ 162.159.200.1                 3   6   377    25   +410us[ +410us] +/-   18ms
```

`^* 10.10.1.10` dengan offset `Reach 377` dan `-112us` mengonfirmasi sinkronisasi yang sehat.

**H. Variasi & Contoh Kontra**  
- `chronyc tracking`: Menampilkan `Stratum` lokal, offset `System time`, `Frequency` (penyimpangan ppm), dan `Leap status`.
- `chronyc -N ntsdata`: Menampilkan cookie NTS aktif dan cipher suite TLS jika menggunakan RFC 8915 NTS.
- **Contoh tandingan:** Menjalankan `chronyc makestep` sebagai pengguna yang tidak memiliki hak istimewa -> gagal dengan `501 Not authorised` karena UDP/323 tidak mengizinkan perintah mutasi status.

**SAYA. Verifikasi & Pemecahan Masalah**  
`506 Cannot talk to daemon` -> `systemctl status chronyd` (atau `chrony` di Debian) dihentikan. `Reach = 0` dengan `^?` -> UDP/123 keluar diblokir oleh `nftables` atau ISP.

**J. Penemuan & Transfer**  
`man 1 chronyc`, `chronyc help`.

---

#### 7.2 `kea-dhcp4` — Validator & Daemon DHCP ISC Kea IPv4

**SEBUAH. Masalah & Motivasi**  
Berbeda dengan `dhcpd`, ISC Kea menggunakan konfigurasi JSON yang ketat. Satu koma yang menyimpang setelah elemen terakhir larik atau kunci yang salah eja seperti `"subnets4"` dan bukan `"subnet4"` akan mencegah `kea-dhcp4` dimulai, membuat setiap klien di jaringan terdampar saat masa sewa berakhir. `kea-dhcp4 -t` menjalankan parser JSON lengkap dan validator skema Kea secara offline sebelum memulai ulang layanan.

**B. Identitas Perintah**  
`/usr/sbin/kea-dhcp4` (`kea-dhcp4-server` di Debian/Ubuntu, `kea` di keluarga RHEL).

**C. Tata Bahasa Sintaks**  

```
kea-dhcp4 [-c config_file] [-t config_file] [-d] [-v] [-V]
```


**D. Penjelasan Token demi Token**  

```bash
sudo kea-dhcp4 -t /etc/kea/kea-dhcp4.conf
```

- `kea-dhcp4`: Memanggil biner DHCP Kea IPv4.
- `-t`: **Mode pengujian.** Mengurai file JSON, memvalidasi semua kunci skema `Dhcp4`, subnet CIDR, dan rentang kumpulan, lalu segera keluar tanpa mengikat UDP/67 atau mengubah sewa. *Jika dihilangkan:* Anda harus meneruskan `-c <file>` untuk benar-benar memulai daemon di latar depan.
- `/etc/kea/kea-dhcp4.conf`: Jalur ke file konfigurasi JSON.

**E. Analisis Keputusan Rekayasa**  
- **`-t` + `systemctl reload/restart` vs. `kea-ctrl-agent` pra-penerbangan:** Dalam penyiapan server tunggal, selalu jalankan `kea-dhcp4 -t` sebelum `systemctl restart kea-dhcp4-server`. Dalam pengaturan produksi HA, gunakan REST API `kea-ctrl-agent` (`config-test` diikuti oleh `config-reload`) untuk memuat ulang tanpa waktu henti.
- **Sewa backend (`memfile` vs. PostgreSQL/MySQL):** `memfile` (tabel hash dalam memori yang didukung oleh `/var/lib/kea/kea-leases4.csv`) cepat, tidak bergantung pada apa pun, dan cukup untuk sewa <100 ribu. Backend SQL hanya diperlukan untuk pelaporan multi-wilayah terpusat.

**F. Semantik Input/Output**  
- **Output:** Mencetak `INFO  KEA_CONFIG_OK` / `Syntax check successful` (atau kesalahan skema/`line:column` JSON) ke `stdout`/`stderr`.
- **Kode Keluar:** `0` = valid; bukan nol = kesalahan sintaksis atau skema.

**G. Eksekusi & Pengamatan yang Dapat Direproduksi**  

```bash
$ sudo kea-dhcp4 -t /etc/kea/kea-dhcp4.conf
2026-11-29 10:00:00.123 INFO  [kea-dhcp4.dhcp4/1234] DHCP4_CONFIG_COMPLETE ...
```

Kode keluar `0` mengonfirmasi bahwa konfigurasi aman untuk dimuat.

**H. Variasi & Contoh Kontra**  
- `sudo kea-dhcp4 -d -c /etc/kea/kea-dhcp4.conf` (berjalan di latar depan dengan log debug penuh—hentikan unit systemd terlebih dahulu).
- **Contoh tandingan:** Menghilangkan `-t` saat menguji file (`kea-dhcp4 /etc/kea/kea-dhcp4.conf`) -> gagal dengan `missing -c` atau kesalahan penggunaan.

**SAYA. Verifikasi & Pemecahan Masalah**  
Jika `-t` lolos tetapi `systemctl start` gagal, periksa `ss -ulnp | grep :67` apakah ada `dnsmasq` atau `dhcpd` yang bertentangan, dan periksa kepemilikan `/var/lib/kea/` (`_kea:_kea` di Debian, `kea:kea` di RHEL).

**J. Penemuan & Transfer**  
`man 8 kea-dhcp4`, `man 8 keactrl`, `man 8 kea-dhcp6`.

---

## 8. Bahasa Konfigurasi

### 8.1 Tata Bahasa `chrony.conf` (Karakter & Tingkat Semantik)
- **Parser:** `chronyd` membaca `/etc/chrony/chrony.conf` (Debian) atau `/etc/chrony.conf` (RHEL) saat startup.
- **Aturan Leksikal Tingkat Karakter:**
  - Arahan berorientasi garis dengan token yang dipisahkan spasi (`pool 2.pool.ntp.org iburst maxsources 4`).
  - Komentar dimulai dengan `#`, `!`, `;`, atau `%` di awal baris (`#` bersifat kanonik).
  - `confdir /etc/chrony/conf.d` dan `sourcedir /etc/chrony/sources.d` menyertakan file drop-in modular `.conf`/`.sources`.
  - **Perilaku Kesalahan:** Gagal ditutup pada arahan yang tidak valid saat startup (`chronyd` menolak untuk memulai).

```ini
# Upstream NTP pools
# iburst: sends 4-8 rapid packets (2s apart) at startup for fast initial sync
pool 2.pool.ntp.org iburst maxsources 4
server 10.10.1.10 iburst nts

# Drift file (records oscillator ppm error across reboots) & hardware RTC sync
driftfile /var/lib/chrony/chrony.drift
rtcsync

# Step clock if offset > 1.0s during first 3 updates; otherwise slew smoothly
makestep 1.0 3

# Act as NTP server for internal LAN only
allow 10.10.0.0/16
local stratum 10
```


#### Penyelaman Mendalam Semantik: Petunjuk `chrony.conf`
- **`makestep 1.0 3`:** Angka pertama (`1.0`) adalah ambang offset dalam hitungan detik; yang kedua (`3`) adalah jumlah pembaruan jam dari startup yang mana loncatannya diperbolehkan. Setelah 3 kali pembaruan, `chronyd` **tidak pernah** mempercepat waktu—hanya berputar, melindungi database yang berjalan dari lompatan waktu.
- **`allow 10.10.0.0/16`:** Secara default, `chronyd` adalah daemon **khusus klien** (tidak menjawab pertanyaan NTP yang masuk). Menambahkan `allow <CIDR>` akan membuka UDP/123 ke subnet tersebut. Jangan pernah menulis `allow all` pada host yang dapat dilihat publik (risiko amplifikasi NTP).
- **`local stratum 10`:** Memungkinkan `chronyd` untuk terus melayani waktu ke klien LAN `allow` di Stratum 10 bahkan jika semua server NTP internet upstream menjadi tidak dapat dijangkau, menjaga node cluster internal tetap tersinkronisasi *satu sama lain*.

---

### 8.2 `kea-dhcp4.conf` Tata Bahasa JSON (Karakter & Tingkat Semantik)
- **Parser:** `kea-dhcp4` membaca `/etc/kea/kea-dhcp4.conf` saat startup.
- **Aturan Leksikal Tingkat Karakter:**
  - **JSON** yang ketat (objek `{ ... }`, array `[ ... ]`, pasangan `"key": value`, boolean `true`/`false`, bilangan bulat tanpa tanda kutip, string dalam tanda kutip ganda `"..."`).
  - **Perangkap koma tambahan:** JSON standar **melarang** koma tambahan `,` setelah item terakhir dalam objek atau larik (`"eth0", ]` adalah kesalahan sintaksis yang fatal).
  - **Ekstensi komentar Kea:** Tidak seperti JSON standar, parser Kea mengizinkan komentar satu baris `#` dan `//` serta komentar multibaris `/* ... */`.
- **Cakupan & Warisan:** Setelan global pada `Dhcp4` (mis., `valid-lifetime`, `option-data`) diwarisi oleh setiap objek di `subnet4[]`, dan diganti jika didefinisikan ulang di dalam entri `subnet4` atau `reservations` tertentu.

```json
{
  "Dhcp4": {
    "interfaces-config": { "interfaces": [ "eth0" ] },
    "lease-database": {
      "type": "memfile",
      "persist": true,
      "name": "/var/lib/kea/kea-leases4.csv"
    },
    "valid-lifetime": 3600,
    "renew-timer": 900,
    "rebind-timer": 1800,
    "option-data": [
      { "name": "domain-name-servers", "data": "10.10.1.53" },
      { "name": "domain-name", "data": "lab.internal" }
    ],
    "subnet4": [
      {
        "id": 1,
        "subnet": "10.10.1.0/24",
        "pools": [ { "pool": "10.10.1.100 - 10.10.1.200" } ],
        "option-data": [ { "name": "routers", "data": "10.10.1.1" } ],
        "reservations": [
          { "hw-address": "52:54:00:12:34:56", "ip-address": "10.10.1.50", "hostname": "db01" }
        ]
      }
    ]
  }
}
```


#### Penyelaman Mendalam Semantik: `kea-dhcp4.conf`
- **`renew-timer` (T1) & `rebind-timer` (T2) vs. `valid-lifetime`:** Jika dihilangkan, default klien adalah 50% dan 87,5% dari `valid-lifetime`. Menetapkannya secara eksplisit (di sini `900s` dan `1800s` pada sewa `3600s`) memaksa klien untuk memperbarui dengan lebih agresif.
- **`reservations` vs. `pools`:** `ip-address` (`10.10.1.50`) yang dicadangkan harus berada **di luar** rentang `pools` dinamis (`10.10.1.100 - 10.10.1.200`) untuk menghindari pemeriksaan konflik yang tidak perlu, meskipun Kea 2.x menangani reservasi dalam kumpulan dengan aman dengan melewatkan IP yang dicadangkan selama dinamis alokasi.

---

## 9. Instalasi dan Implementasi

### Perbandingan Debian / Ubuntu vs. RHEL-Keluarga
| Komponen | Debian / Ubuntu | RHEL / Rocky / AlmaLinux |
| :--- | :--- | :--- |
| **Paket & Unit Kroni** | `chrony` / `chrony.service` | `chrony` / `chronyd.service` |
| **Konfigurasi & Pengguna Chrony** | `/etc/chrony/chrony.conf` (`_chrony`) | `/etc/chrony.conf` (`chrony`) |
| **Paket & Unit Kea** | `kea-dhcp4-server` / `kea-dhcp4-server.service` | `kea` / `kea-dhcp4.service` |
| **Konfigurasi & Pengguna Kea** | `/etc/kea/kea-dhcp4.conf` (`_kea`) | `/etc/kea/kea-dhcp4.conf` (`kea`) |

### Langkah Penerapan Manual
1. **Instal paket:**
   -Debian: `apt update && apt install -y chrony kea-dhcp4-server`
   - RHEL: `dnf install -y chrony kea`
2. **Konfigurasi Chrony:** Edit `chrony.conf`, tambahkan `pool` / `server` + `allow <LAN-CIDR>` jika melayani LAN, lalu `systemctl enable --now chronyd` (atau `chrony`).
3. **Konfigurasi Kea:** Penulis `/etc/kea/kea-dhcp4.conf`, atur kepemilikan (`chown root:_kea /etc/kea/kea-dhcp4.conf && chmod 640 /etc/kea/kea-dhcp4.conf` di Debian), dan validasi dengan `kea-dhcp4 -t /etc/kea/kea-dhcp4.conf`.
4. **Firewall:** Izinkan UDP/67 (DHCP) dan UDP/123 (NTP jika bertindak sebagai server):
   ``` pesta
   nft tambahkan aturan filter inet masukan udp dport { 67, 123 } terima
   ```
5. **Aktifkan & Mulai:** `systemctl enable --now kea-dhcp4-server` (Debian) atau `kea-dhcp4` (RHEL).

---

## 10. Verifikasi

- **Kroni:**
  - `chronyc tracking` -> `System time : 0.000123 seconds fast of NTP time`, `Stratum : 3`, `Leap status : Normal`.
  - `chronyc -n sources -v` -> Setidaknya satu sumber bertanda `^*` dengan `Reach = 377`.
  - `timedatectl status` -> `System clock synchronized: yes`, `NTP service: active`.
- **DHCP:**
  - `ss -ulnp | grep -E '67|547'` -> Konfirmasikan `kea-dhcp4` terikat ke UDP/67.
  - Periksa `/var/lib/kea/kea-leases4.csv` setelah klien `dhclient -v eth0` atau `nmcli con up` untuk memverifikasi `address,hwaddr,client_id,valid_lifetime,expire,subnet_id`.
  - Pengambilan paket: `tcpdump -ni eth0 port 67 or port 68 -vv` menampilkan `Discover -> Offer -> Request -> ACK` lengkap.

---

## 11. Pemecahan masalah

### Metode Diagnostik 10 Langkah
1. Verifikasi tautan fisik/VLAN (`ip link show`).
2. Verifikasi status daemon (`systemctl status kea-dhcp4-server` / `chronyd`).
3. Verifikasi pengikatan soket UDP (`ss -ulnp | grep -E '67|123'`).
4. Periksa sintaks konfigurasi (`kea-dhcp4 -t /etc/kea/kea-dhcp4.conf`, `chronyd -p`).
5. Menangkap lalu lintas kabel (`tcpdump -ni any port 67 or port 68` / `port 123`).
6. Untuk DHCP lintas subnet, pastikan `giaddr` bukan nol di `DISCOVER` yang masuk (jika `0.0.0.0`, agen relai hilang atau salah dikonfigurasi).
7. Periksa habisnya kumpulan sewa (`/var/lib/kea/kea-leases4.csv` dan `journalctl -u kea-dhcp4-server`).
8. Untuk Chrony, jalankan `chronyc -n sources` untuk memeriksa `Reach` (`0` = blok jaringan/firewall; `377` = sehat).
9. Periksa daemon waktu yang bersaing (`systemctl status systemd-timesyncd` — hanya satu daemon yang dapat mengatur jam kernel).
10. Periksa log AppArmor/SELinux jika file sewa/drift gagal ditulis (`ausearch -m avc -ts recent`).

### Mode Kegagalan Umum
- **Server DHCP nakal di segmen L2:** Klien menerima gateway/DNS yang salah; `tcpdump` menunjukkan dua `Server-ID` (Opsi 54) `DHCPOFFER` yang berbeda.
- **Kolam renang habis:** Server mencatat `ALLOC_ENGINE_V4_ALLOC_FAIL`; `valid-lifetime` yang terlalu panjang di jaringan Wi-Fi/kontainer dengan kecepatan tinggi akan menghabiskan jangkauan.
- **Chrony `Reach = 0`:** UDP/123 keluar diblokir oleh firewall stateful atau ISP upstream.

---

## 12. Keamanan

- **DHCP Snooping (Switch Layer 2):** Konfigurasikan switch untuk mempercayai respons server DHCP (`Offer`/`ACK`) **hanya** pada port uplink yang ditentukan; hapus pesan server dari port akses yang tidak tepercaya untuk memblokir server DHCP jahat dan injeksi gateway MITM.
- **Inspeksi ARP Dinamis (DAI) & Penjaga Sumber IP:** Pasangkan tabel pengikatan pengintaian DHCP dengan DAI untuk mencegah spoofing ARP dan pembajakan IP statis.
- **Validasi Opsi DHCP 82:** Mengautentikasi metadata agen relai sehingga paket `giaddr` palsu tidak dapat menghabiskan kumpulan jarak jauh.
- **Mitigasi Amplifikasi NTP:** Jangan pernah mengekspos server NTP terbuka ke internet (hanya `deny all` atau `allow <internal-CIDR>`; `chronyd` menonaktifkan `monlist` lama secara default).
- **Keamanan Waktu Jaringan (NTS, RFC 8915):** Gunakan `server <host> iburst nts` di `chrony.conf` untuk mengautentikasi respons NTP dengan cookie TLS 1.3 + AEAD, mencegah serangan peralihan waktu di luar jalur terhadap Kerberos/DNSSEC/TLS.

---

## 13. Rekayasa Lanjutan

- **Ketersediaan Tinggi DHCP (Kea HA):** Jalankan pasangan aktif-pasif (`hot-standby`) atau aktif-aktif (`load-balancing`) melalui hook `libdhcp_ha.so` Kea, menyinkronkan sewa secara real-time melalui HTTPS/TLS REST API (`kea-ctrl-agent`).
- **Sinkronisasi Waktu Skala Besar:** Menyebarkan peralatan lokal Stratum 1 (perangkat keras GPS/GNSS + PPS) di dalam setiap pusat data, di-peering dengan server internal Stratum 2 `chronyd`, dan menggunakan **PTP (IEEE 1588)** dengan stempel waktu perangkat keras NIC ketika akurasi sub-mikrodetik diperlukan (HFT, penyimpanan terdistribusi).

---

## 14. Laboratorium Praktek (Fault-Injected)

1. **Tujuan Pembelajaran:** Menerapkan Kea DHCPv4 dengan kumpulan dinamis + reservasi MAC dan Chrony dengan layanan LAN internal, lalu mendiagnosis kesalahan yang disuntikkan.
2. **Pengetahuan yang Diperlukan:** Subnetting, `tcpdump`, `systemd`, sintaksis JSON, `chronyc`.
3. **Lingkungan yang Diperlukan:** Dua VM/kontainer pada jembatan terisolasi (`10.10.1.0/24`): `srv01` (`10.10.1.50/24`) dan `client01` (klien DHCP).
4. **Topologi:**
   ```
   [srv01: 10.10.1.50 (Kea + Chrony)] <--- L2 Bridge ---> [client01 (DHCP + klien Chrony)]
   ```
5. **Paket Pengalamatan & Penamaan:** Subnet `10.10.1.0/24`, kumpulan `10.10.1.100–10.10.1.150`, reservasi `10.10.1.75` untuk `client01`, gateway `10.10.1.1`, DNS `10.10.1.53`.
6. **Kondisi Awal:** Nonaktifkan DHCP `dnsmasq` default hypervisor/libvirt apa pun di bridge sehingga tidak menjalankan `srv01`.
7. **Tugas:**
   - Konfigurasikan `/etc/kea/kea-dhcp4.conf` dengan kumpulan dan reservasi statis untuk MAC `client01` (`10.10.1.75`), validasi dengan `kea-dhcp4 -t /etc/kea/kea-dhcp4.conf`, dan mulai `kea-dhcp4-server`.
   - Konfigurasikan `chrony.conf` di `srv01` dengan `allow 10.10.1.0/24` dan `local stratum 10`; arahkan `client01` ke `server 10.10.1.50 iburst`.
8. **Perilaku yang Diharapkan:** `client01` memperoleh `10.10.1.75/24` melalui DORA dan menyinkronkan waktu ke `srv01`.
9. **Perintah Verifikasi:**
   - Pada `client01`: `ip -4 addr show eth0` mengonfirmasi `10.10.1.75/24`; `chronyc -n sources` menunjukkan `^* 10.10.1.50` dengan `Reach 377`.
   - Pada `srv01`: `cat /var/lib/kea/kea-leases4.csv` menunjukkan sewa `client01`.
10. **Skenario Kegagalan (Injeksi Kesalahan):**
    - *Kesalahan A:* Mulai `dnsmasq --interface=eth0 --dhcp-range=10.10.1.200,10.10.1.220` nakal kedua di jembatan yang sama.
    - *Kesalahan B:* Blokir UDP/123 pada `srv01` dengan `nft add rule inet filter input udp dport 123 drop`.
11. **Panduan Mengatasi Masalah Sistematis:**
    - Jalankan `tcpdump -ni any port 67 or port 68 -vv` selama `dhclient -r && dhclient` untuk mengamati `DHCPOFFER` yang bersaing dan mengidentifikasi Opsi nakal 54 `Server-ID` (Kesalahan A).
    - Jalankan `chronyc -n sources` pada `client01` untuk mengamati `^? 10.10.1.50` dengan `Reach = 0` (Fault B).
12. **Pembersihan & Pemulihan:** Bunuh `dnsmasq` nakal, hapus aturan pelepasan UDP/123, perbarui sewa, dan verifikasi `chronyc tracking`.
13. **Eksperimen Lebih Lanjut:** Tambahkan `nts` ke server NTS publik upstream (mis., `time.cloudflare.com iburst nts`) dan periksa `chronyc -N ntsdata`; konfigurasikan kait Kea `high-availability` antara dua server.

---

## 15. Penilaian

| Tingkat | Tugas Penilaian |
| :--- | :--- |
| **Level 1 (Ingat)** | Buat daftar 4 pesan DORA dan nyatakan mana yang disiarkan vs. unicast selama akuisisi awal dan pembaruan `T1`. |
| **Level 2 (Pemahaman)** | Jelaskan mengapa `chronyd` lebih memilih slewing daripada melangkah, dan kapan `makestep` aman. |
| **Tingkat 3 (Aplikasi)** | Tulis cuplikan `kea-dhcp4.conf` yang mendefinisikan subnet `/24`, kumpulan, opsi gateway, dan satu reservasi MAC, lalu validasi dengan `kea-dhcp4 -t`. |
| **Level 4 (Analisis)** | Mengingat tangkapan `tcpdump` di mana `giaddr` adalah `0.0.0.0` untuk klien VLAN jarak jauh, jelaskan mengapa server menghentikan atau salah mengalokasikan permintaan. |
| **Level 5 (Sintesis)** | Rancang penerapan multi-VLAN DHCPv4/v6 HA dengan pengintaian Opsi 82 ​​dan hierarki waktu Stratum 1/2 yang diautentikasi NTS. |

---

## 16. Referensi

- Droms, R., **RFC 2131**: *Protokol Konfigurasi Host Dinamis*, IETF, 1997.
- Alexander, S., & Droms, R., **RFC 2132**: *Opsi DHCP dan Ekstensi Vendor BOOTP*, IETF, 1997.
- Patrick, M., **RFC 3046**: *Opsi Informasi Agen Relai DHCP*, IETF, 2001.
- Mrugalski, T., dkk., **RFC 8415**: *Protokol Konfigurasi Host Dinamis untuk IPv6 (DHCPv6)*, IETF, 2018.
- Mills, D., dkk., **RFC 5905**: *Protokol Waktu Jaringan Versi 4: Spesifikasi Protokol dan Algoritma*, IETF, 2010.
- Franke, D., dkk., **RFC 8915**: *Keamanan Waktu Jaringan untuk Protokol Waktu Jaringan*, IETF, 2020.
- Manual Referensi Administrator ISC Kea: `https://kea.readthedocs.io/`
- Dokumentasi Chrony & halaman manual: `chronyd(8)`, `chronyc(1)`, `chrony.conf(5)`.
