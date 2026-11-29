---
i18n:
  source: foundation/stage-04-networking-foundations.md
  source_hash: 1a2b263f6edc
  status: translated
---

# Tahap 4: Landasan Jaringan

> **Target Audiens**: Pemula yang memahami pengoperasian komputer dasar dan pemrograman/dasar-dasar CLI (Tahap 0–3) dan ingin membangun model mental yang akurat tentang bagaimana data sebenarnya berpindah dari satu mesin ke mesin lainnya di seluruh ruangan atau di seluruh planet.
>
> **Jembatan Domain D (Rekayasa Sistem Mendalam)**:
> - [Domain D1: Fisik, Tautan & Ethernet](../subjects/networking/d1-physical-link-ethernet.md)
> - [Domain D2: Pengalamatan IP & Subnetting](../subjects/networking/d2-ip-addressing-subnetting.md)
> - [Domain D3: Transportasi, Soket & Analisis](../subjects/networking/d3-transport-sockets-analysis.md)
> - [Domain D4: Perutean & Ruang Nama Jaringan](../subjects/networking/d4-routing-and-namespaces.md)
> - [Domain D5: VLAN, VPN & Perutean Dinamis](../subjects/networking/d5-vlans-vpns-dynamic-routing.md)

---

## Cara Kerja Tahap Ini: Urutan Pemula 14 Langkah

Jaringan terasa misterius hanya ketika protokol diajarkan sebagai akronim yang terisolasi. Pada kenyataannya, jaringan adalah **sistem pos berlapis** yang setiap lapisannya memecahkan satu masalah yang jelas. Ikuti 14 langkah berikut secara berurutan:

1. **Langkah 1**: Mengapa Jaringan Ada (Node, Tautan & Sumber Daya Bersama)
2. **Langkah 2**: LAN vs. WAN (Jaringan Lokal vs. Jaringan Interkoneksi)
3. **Langkah 3**: Alamat Ethernet & MAC (Identitas Perangkat Keras pada Kabel)
4. **Langkah 4**: Sakelar & Penerusan Lokal (Bagaimana Frame Menemukan Tetangganya)
5. **Langkah 5**: IPv4 & IPv6 (Pengalamatan Logis di Seluruh Dunia)
6. **Langkah 6**: Subnet Biner & CIDR (Membagi Jaringan berdasarkan Panjang Awalan)
7. **Langkah 7**: ARP & NDP (Menjembatani IP Logis ke MAC Fisik)
8. **Langkah 8**: Perutean & Gerbang Default (Melintasi Batas Jaringan)
9. **Langkah 9**: Enkapsulasi Paket (Membungkus Data Seperti Amplop Bersarang)
10. **Langkah 10**: TCP & UDP (Streaming yang Andal vs. Datagram Cepat)
11. **Langkah 11**: Port & Soket (Mengatasi Program Tertentu pada Host)
12. **Langkah 12**: DHCP & DNS (Pengalamatan Otomatis & Nama yang Dapat Dibaca Manusia)
13. **Langkah 13**: HTTP & HTTPS (Protokol Aplikasi & Lalu Lintas Web Terenkripsi)
14. **Langkah 14**: Inspeksi Paket Dasar (`ip`, `ss`, `ping`, `dig`, `tcpdump`)

---

## Langkah 1: Mengapa Jaringan Ada (Node, Tautan & Sumber Daya Bersama)

Komputer mandiri adalah sebuah pulau. Jaringan ada sehingga komputer independen dapat:
1. **Berbagi data dan layanan** (file, aplikasi web, database, email).
2. **Berbagi sumber daya fisik** (printer, susunan penyimpanan, uplink internet).
3. **Mengkoordinasikan dan bertahan dari kegagalan** (sistem terdistribusi, cadangan, cluster).

Setiap jaringan terdiri dari:
- **Node**: Perangkat yang mengirim, menerima, atau meneruskan data (laptop, server, switch, router).
- **Tautan**: Node penghubung media fisik atau nirkabel (kabel tembaga Cat6, untaian serat optik, radio Wi-Fi).

---

## Langkah 2: LAN vs. WAN

| Konsep | Nama Lengkap | Ruang Lingkup | Perangkat Keras Khas | Karakteristik Utama |
| :--- | :--- | :--- | :--- | :--- |
| **LAN** | Jaringan Area Lokal | Rak ruangan, rumah, kantor, atau pusat data | Kabel Ethernet, AP Wi-Fi, **Saklar** | Kecepatan tinggi, latensi rendah, batas administratif tunggal |
| **WAN** | Jaringan Area Luas | Lintas kota, negara, atau benua | **Router**, tulang punggung fiber, tautan ISP | Menghubungkan beberapa LAN secara bersamaan dalam jarak jauh |

> **Model Mental**: Wi-Fi rumah Anda + perangkat berkabel membentuk **LAN**. ISP Anda menghubungkan LAN rumah Anda ke jutaan LAN lain di **WAN** (Internet).

---

## Langkah 3: Alamat Ethernet & MAC

Saat dua komputer berada di LAN yang sama, mereka berbicara **Ethernet** (IEEE 802.3). Untuk mengirimkan sepotong data (disebut **bingkai**) ke kartu jaringan kanan pada kabel bersama, setiap pengontrol antarmuka jaringan (NIC) memiliki **alamat MAC** (alamat Kontrol Akses Media).

- **Format**: 48 bit ditulis sebagai 6 pasang digit heksadesimal, misalnya `52:54:00:1a:2b:3c`.
- **Struktur**:
  - 24 bit pertama (`52:54:00`): OUI (Pengidentifikasi Unik Organisasi—produsen).
  - 24 bit terakhir (`1a:2b:3c`): Pengidentifikasi khusus perangkat.
- **MAC Khusus**: `ff:ff:ff:ff:ff:ff` adalah **alamat siaran**—setiap NIC di LAN mendengarkannya.
- **Cakupan**: Alamat MAC **hanya bermakna di segmen LAN lokal**. Itu *tidak* memberi tahu Internet di mana Anda tinggal.

---

## Langkah 4: Sakelar & Penerusan Lokal

**Saklar Lapisan 2** menghubungkan beberapa perangkat di dalam LAN. Tidak seperti hub lama (yang secara membabi buta berteriak setiap frame keluar setiap port), switch cerdas:

1. Ketika Host A mengirimkan frame dengan Sumber MAC `AA:AA...` ke Port 1, switch mencatat `AA:AA... -> Port 1` di **tabel alamat MAC** (tabel CAM).
2. Jika MAC Tujuan `BB:BB...` ada di tabel (misalnya, `Port 4`), switch meneruskan frame *hanya* ke Port 4.
3. Jika MAC Tujuan tidak diketahui (atau disiarkan `ff:ff:ff:ff:ff:ff`), saklar **membanjiri** frame keluar semua port lain di LAN yang sama.

---

## Langkah 5: IPv4 & IPv6 (Pengalamatan Logis)

Karena alamat MAC tidak memiliki hierarki geografis/jaringan, Anda tidak dapat merutekan melintasi Internet hanya menggunakan alamat MAC. Kita memerlukan **alamat logis** yang ditetapkan berdasarkan topologi jaringan: **alamat IP**.

| Fitur | IPv4 | IPv6 |
| :--- | :--- | :--- |
| **Panjang Bit** | 32 bit (~4,3 miliar alamat) | 128 bit (~$3,4 \times 10^{38}$ alamat) |
| **Notasi** | Desimal bertitik (`192.168.10.25`) | Hex yang dipisahkan titik dua (`2001:db8::1`) |
| **Rentang Pribadi / Lokal** | `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` (RFC 1918) | `fe80::/10` (tautan-lokal), `fc00::/7` (ULA) |
| **Loopback (Mandiri)** | `127.0.0.1` (`127.0.0.0/8`) | `::1/128` |

---

## Langkah 6: Subnet Biner & CIDR

Alamat IPv4 sebenarnya **32 bit biner** yang dibagi menjadi dua bagian:
1. **Awalan Jaringan**: Di lingkungan mana (subnet) host berada.
2. **Pengidentifikasi Tuan Rumah**: Rumah (tuan rumah) mana yang ada di dalam lingkungan tersebut.

**CIDR (Perutean Antar-Domain Tanpa Kelas)** menulis batas sebagai `/N`, dengan `N` adalah jumlah bit awal yang termasuk dalam awalan jaringan.

### Contoh: `192.168.10.25/24`
- `/24` berarti **24 bit** pertama (`192.168.10`) yang mengidentifikasi jaringan; sisa $32 - 24 = 8$ bit mengidentifikasi host.
- **Subnet Mask**: `255.255.255.0` (24 `1` diikuti oleh 8 `0` dalam biner).
- **Alamat Jaringan**: `192.168.10.0` (semua bit host `0`—mengidentifikasi subnet itu sendiri).
- **Alamat Siaran**: `192.168.10.255` (semua bit host `1`—menjangkau semua orang di subnet).
- **Alamat Host yang Dapat Digunakan**: $2^8 - 2 = 254$ (`192.168.10.1` hingga `192.168.10.254`).

### Tabel Referensi Cepat untuk Subnet IPv4 Umum
| CIDR | Subnet Masker | Jumlah Alamat | Host yang Dapat Digunakan |
| :--- | :--- | :--- | :--- |
| `/24` | `255.255.255.0` | 256 | 254 |
| `/25` | `255.255.255.128` | 128 | 126 |
| `/26` | `255.255.255.192` | 64 | 62 |
| `/28` | `255.255.255.240` | 16 | 14 |
| `/30` | `255.255.255.252` | 4 | 2 (tautan titik-ke-titik) |
| `/32` | `255.255.255.255` | 1 | 1 (rute host tunggal) |

> **Mengapa Subnetting Penting**: Dua host dapat berbicara *secara langsung* di Lapisan 2 hanya jika mereka berada di **subnet yang sama**. Jika awalan jaringannya berbeda, mereka *harus* mengirim paket ke router.

---

## Langkah 7: ARP & NDP (Menyelesaikan IP ke MAC)

Misalkan Host A (`192.168.10.10/24`) ingin mengirim paket IP ke Host B (`192.168.10.20/24`). Keduanya berada pada subnet `/24` yang sama, jadi Host A memerlukan **alamat MAC** Host B untuk membangun frame Ethernet.

- **Dalam IPv4 — ARP (Protokol Resolusi Alamat, RFC 826)**:
  1. Host A menyiarkan **Permintaan ARP**: *"Siapa yang memiliki `192.168.10.20`? Beritahu `192.168.10.10` (MAC `AA:AA...`)."*
  2. Host B membalas langsung dengan **ARP Reply**: *"`192.168.10.20` ada di `BB:BB...`"*
  3. Host A menyimpan cache ini di **tabel ARP** (`ip neigh show`).
- **Dalam IPv6 — NDP (Neighbor Discovery Protocol, RFC 4861)**:
  - Menggantikan ARP menggunakan pesan ICMPv6 Neighbor Solicitation / Neighbor Advertisement (tidak ada badai siaran).

---

## Langkah 8: Perutean & Gerbang Default

Bagaimana jika Host A (`192.168.10.10/24`) ingin menjangkau `1.1.1.1` di Internet?
`1.1.1.1` **tidak** di `192.168.10.0/24`. Host A tidak dapat melakukan ARP untuk `1.1.1.1` karena ARP tidak pernah melintasi router.

Sebaliknya, Host A berkonsultasi dengan **tabel peruteannya** (`ip route show`):
1. Tidak ada rute lokal tertentu yang cocok dengan `1.1.1.1`.
2. Ini kembali ke **rute default** (`0.0.0.0/0 via 192.168.10.1`), dengan `192.168.10.1` adalah **gateway default** (router di LAN Host A).
3. Host A menempatkan `1.1.1.1` sebagai **IP Tujuan**, namun menempatkan **alamat MAC router** sebagai **MAC Tujuan**.
4. Router menerima paket, menghapus frame Ethernet lama, memeriksa tabel routing *nya*, membungkus paket dalam frame Ethernet *baru* untuk hop berikutnya, dan mengulanginya hingga mencapai `1.1.1.1`.

```mermaid
flowchart LR
    A["Host A\n192.168.10.10"] -- "Dst IP: 1.1.1.1\nDst MAC: Router MAC" --> SW["LAN Switch"]
    SW --> R1["Default Gateway (Router)\n192.168.10.1"]
    R1 -- "Dst IP: 1.1.1.1\nDst MAC: ISP Next-Hop MAC" --> WAN["Internet / WAN"]
    WAN --> D["Destination\n1.1.1.1"]
```

---

## Langkah 9: Enkapsulasi Paket

Data berpindah ke tumpukan jaringan dengan dibungkus dalam header di setiap lapisan—seperti menempatkan surat di dalam amplop, lalu di dalam kotak pengiriman:

```text
+-------------------------------------------------------------------+
| Ethernet Header | IP Header       | TCP Header   | HTTP Payload   |
| (Src/Dst MAC)   | (Src/Dst IP)    | (Src/Dst Port)| (GET / HTTP/1.1)
+-------------------------------------------------------------------+
  Layer 2 (Link)    Layer 3 (Net)     Layer 4 (Trans) Layer 7 (App)
```

- **Pengirim (Enkapsulasi)**: Aplikasi -> Segmen TCP/UDP -> Paket IP -> Bingkai Ethernet -> bit pada kabel.
- **Penerima (Dekapsulasi)**: Menghapus header Ethernet -> memeriksa header IP -> mengirimkan ke port TCP/UDP -> menyerahkan muatan ke aplikasi.

---

## Langkah 10: TCP & UDP

Lapisan 3 (IP) adalah **upaya terbaik**: paket dapat tiba secara tidak berurutan, terduplikasi, atau hilang secara diam-diam. Lapisan 4 memecahkan cara aplikasi menangani pengiriman:

| Protokol | Nama Lengkap | Koneksi? | Keandalan | Memesan | Kegunaan Khas |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **TCP** | Protokol Kontrol Transmisi (RFC 9293) | Ya (**jabat tangan 3 arah**: `SYN` -> `SYN-ACK` -> `ACK`) | Jaminan pengiriman ulang paket yang hilang | Urutan aliran byte terjamin | Web (HTTP/HTTPS), SSH, Email (SMTP/IMAP), Basis Data |
| **UDP** | Protokol Datagram Pengguna (RFC 768) | Tidak (tanpa koneksi) | Upaya terbaik (tidak ada transmisi ulang) | Tidak ada | Kueri DNS, DHCP, NTP, VoIP, WireGuard VPN |

---

## Langkah 11: Port & Soket

Alamat IP mengidentifikasi **mesin**. **Nomor port** (bilangan bulat 16-bit `1`–`65535`) mengidentifikasi **layanan atau program tertentu** pada mesin tersebut.

- **Port terkenal (`1`–`1023`)**: `22` (SSH), `53` (DNS), `80` (HTTP), `443` (HTTPS), `25` (SMTP).
- **Port sementara (misalnya, `32768`–`60999` di Linux)**: Port sumber sementara yang dipilih oleh OS Anda untuk koneksi klien keluar.
- **Socket**: Tupel titik akhir langsung `(Protocol, Local IP, Local Port, Remote IP, Remote Port)`—misalnya, `(TCP, 192.168.10.10, 51422, 93.184.216.34, 443)`.

---

## Langkah 12: DHCP & DNS

Dua layanan dasar membuat jaringan dapat digunakan oleh manusia tanpa konfigurasi manual:

1. **DHCP (Protokol Konfigurasi Host Dinamis, RFC 2131)**:
   - Secara otomatis menyewakan alamat IP, subnet mask, gateway default, dan server DNS ke perangkat yang baru terhubung.
   - Jabat tangan **DORA** empat langkah: **D**discover (siaran) -> **O**ffer -> **R**equest -> **A**cknowledge.
2. **DNS (Sistem Nama Domain, RFC 1034 / RFC 1035)**:
   - Menerjemahkan nama yang dapat dibaca manusia (`example.com`) menjadi alamat IP (catatan `93.184.216.34`, catatan `A` untuk IPv4, catatan `AAAA` untuk IPv6).
   - Tanpa DNS yang berfungsi, Internet *tampak* rusak bahkan ketika perutean IP berfungsi (`ping 1.1.1.1` berhasil, `ping example.com` gagal).

---

## Langkah 13: HTTP & HTTPS

- **HTTP (Hypertext Transfer Protocol)**: Protokol permintaan/respons pada port TCP `80` yang digunakan oleh browser dan API (`GET /index.html`, `200 OK`, `404 Not Found`). Dikirim dalam **teks biasa**—siapa pun di jalur dapat membaca atau memodifikasinya.
- **HTTPS (HTTP over TLS)**: Membungkus HTTP di dalam **TLS (Transport Layer Security)** pada port TCP `443`. Menyediakan:
  1. **Enkripsi** (kerahasiaan—tidak ada penyadapan),
  2. **Integritas** (tidak ada gangguan dalam perjalanan),
  3. **Otentikasi** (Sertifikat X.509 membuktikan bahwa server tersebut benar-benar `example.com`).

---

## Langkah 14: Perangkat Inspeksi & Diagnostik Paket Dasar

Jangan pernah menebak mengapa jaringan gagal—**ukur lapis demi lapis** menggunakan alat standar Linux:

| Lapisan | Pertanyaan untuk Ditanyakan | Perintah |
| :--- | :--- | :--- |
| **L1/L2 (Tautan)** | Apakah NICnya aktif? Apakah ada tautan dan MAC? | `ip link show` |
| **L2/L3 (Tetangga)** | Apakah ARP/NDP menyelesaikan MAC gateway? | `ip neigh show` |
| **L3 (IP & Rute)** | Apakah saya memiliki IP, subnet mask, dan rute default? | `ip addr show` dan `ip route show` |
| **L3 (Keterjangkauan)** | Bisakah paket mencapai IP dan kembali? | `ping -c 4 1.1.1.1` |
| **L4 (Soket)** | Apakah suatu layanan benar-benar mendengarkan pada port itu? | `ss -tulnp` |
| **L7 (DNS)** | Apakah resolusi nama mengembalikan IP yang benar? | `dig example.com A` |
| **Penangkapan Kawat** | Paket apa yang *sebenarnya* tiba/meninggalkan NIC? | `sudo tcpdump -ni eth0 host 192.168.10.1` |

### Daftar Periksa Keluar Tahap 4
Sebelum masuk ke Domain D, konfirmasikan bahwa Anda dapat:
- [ ] Jelaskan mengapa alamat MAC dan alamat IP diperlukan.
- [ ] Hitung alamat jaringan, alamat siaran, dan jumlah host yang dapat digunakan dari subnet `/24`, `/25`, dan `/26`.
- [ ] Melacak paket dari browser melalui ARP, gateway default, perutean, dan resolusi DNS.
- [ ] Bedakan TCP dari UDP dan jelaskan mengapa DNS menggunakan UDP (kebanyakan) sedangkan HTTPS menggunakan TCP.
- [ ] Gunakan `ip addr`, `ip route`, `ip neigh`, `ss -tulnp`, `ping`, dan `dig` untuk mengisolasi jika koneksi gagal.

---

## Kemana Tujuan Selanjutnya
Lanjutkan ke **Domain D (Jaringan)** untuk penguasaan tingkat kernel:
- [D1: Fisik, Tautan & Ethernet](../subjects/networking/d1-physical-link-ethernet.md)
- [D2: Pengalamatan IP & Subnetting](../subjects/networking/d2-ip-addressing-subnetting.md)
- [D3: Transportasi, Soket & Analisis](../subjects/networking/d3-transport-sockets-analysis.md)
- [D4: Perutean & Ruang Nama Jaringan](../subjects/networking/d4-routing-and-namespaces.md)
- [D5: VLAN, VPN & Perutean Dinamis](../subjects/networking/d5-vlans-vpns-dynamic-routing.md)
