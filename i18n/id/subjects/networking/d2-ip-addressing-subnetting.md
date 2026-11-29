---
i18n:
  source: subjects/networking/d2-ip-addressing-subnetting.md
  source_hash: 34be55f20d98
  status: translated
---

# D2 : Pengalamatan IP, Subnetting, DHCP, SLAAC, dan ICMP

**Domain:** D — Rekayasa Jaringan  
**Modul:** D2  
**Status:** Selesai  
**Prasyarat:** D1 (Lapisan Fisik, Lapisan Data Link, dan Ethernet)  

---

## 1. Pendahuluan dan Definisi Masalah

Layer 2 Ethernet menyediakan pengiriman hanya dalam satu domain siaran. Jika setiap host di Bumi berbagi satu Ethernet Layer 2 datar, setiap siaran ARP akan mengganggu setiap CPU di planet ini, dan setiap switch akan memerlukan miliaran entri MAC 48-bit datar dalam memori CAM. Penskalaan ke miliaran perangkat di seluruh jaringan heterogen memerlukan **pengalamatan logis dan penerusan abstraksi logis Lapisan 3 (Lapisan Jaringan) universal** yang dipisahkan dari perangkat keras fisik.

### Model Mental: Alamat Jalan vs. Nomor Paspor
- **Alamat MAC** (Layer 2) seperti nomor paspor: unik secara global untuk perangkat keras, tersimpan secara permanen, namun *tidak memberi tahu Anda apa pun tentang lokasi perangkat*. Anda tidak dapat mengarahkan surat ke "Paspor #52:54:00:1a:2b:3c" tanpa mencari di seluruh dunia.
- **Alamat IP** (Layer 3) seperti alamat pos (`Country / City / Street / House`): bersifat **topologis** dan **hierarki**. Router hanya perlu mengetahui cara menjangkau `192.0.2.0/24` (jalan), tidak setiap host di dalamnya—dan jika server berpindah ke pusat data lain, server akan mendapat alamat IP baru dari topologi baru.

### Masalah Inti Dipecahkan oleh IP (IPv4 & IPv6)
1. **Pengalamatan & Agregasi Hierarki:** Memisahkan alamat menjadi **Awalan Jaringan** dan **Pengidentifikasi Host/Antarmuka** memungkinkan agregasi rute **CIDR**, menjaga tabel perutean Internet global tetap mudah diatur (~950.000 awalan IPv4, bukan 4 miliar rute host).
2. **Pengiriman Paket End-to-End di Tautan Heterogen:** IP merangkum muatan ke dalam paket-paket dengan header yang seragam (TTL/Hop Limit untuk mencegah loop perutean tak terbatas, Protokol/Header Berikutnya untuk mendemultipleks transport L4).
3. **Kehabisan Alamat IPv4:** IPv4 32-bit ($\approx 4.29 \times 10^9$ alamat) telah habis karena pertumbuhan global, mendorong **CIDR**, **VLSM**, **pengalamatan pribadi RFC 1918 + NAT**, dan pada akhirnya **IPv6 128-bit** ($\approx 3.4 \times 10^{38}$ alamat).
4. **Konfigurasi Host Zero-Touch:** Penetapan IP manual tidak berskala. **DHCP (IPv4/IPv6)** dan **SLAAC (IPv6)** mengotomatiskan penyediaan alamat, awalan, gateway, dan DNS.
5. **Kontrol & Diagnostik:** **ICMP** dan **ICMPv6** melaporkan tujuan yang tidak dapat dijangkau, masa berlaku TTL, dan batas Jalur MTU kembali ke pengirim.

---

## 2. Sejarah dan Terminologi

### Evolusi
- **1981 (RFC 791, RFC 792):** Standar IPv4 dan ICMP. IPv4 awal menggunakan batasan **classful** (Kelas A `/8` = 16,7 juta host, Kelas B `/16` = 65.534 host, Kelas C `/24` = 254 host). Sebuah organisasi yang membutuhkan 300 host terpaksa menggunakan `/16`, membuang 65.200+ alamat!
- **1993 (RFC 1518 / RFC 1519, kemudian RFC 4632):** **Classless Inter-Domain Routing (CIDR)** menghilangkan batasan kelas yang kaku, memperkenalkan notasi garis miring (`/N`) dan **Variable length Subnet Masking (VLSM)** + agregasi rute.
- **1993–1997 (RFC 1541 $\to$ RFC 2131):** **DHCP** berevolusi dari BOOTP menjadi sewa alamat dan opsi IPv4 secara dinamis.
- **1998 (RFC 2460) $\to$ 2017 (RFC 8200):** **IPv6** memperkenalkan header tetap 40-byte, menghapus fragmentasi router dan checksum header, dan mengamanatkan **ICMPv6 (RFC 4443)** dan **SLAAC (RFC 4862)**.

### Mekanisme Pengalamatan Lapisan 3 dan Prinsip Protokol

Daripada memperlakukan pengalamatan IP sebagai glosarium terisolasi, telusuri bagaimana paket menavigasi jaringan logis melalui masking matematis dan protokol kontrol:
- **Perutean Antar-Domain Tanpa Kelas (`CIDR`) & Subnetting**: Masking bitwise `AND` antara alamat IPv4 32-bit dan panjang awalan (`/N`) memisahkan secara bersih awalan jaringan hierarkis dari pengenal host lokal. Variable Length Subnet Masking (`VLSM`) memungkinkan organisasi membagi awalan induk menjadi subnet-subnet anak berukuran tidak sama yang cocok dengan jumlah host yang tepat tanpa membuang ruang alamat.
- **Pencegahan Loop melalui Rentang Hidup Paket (`TTL` & Hop Limit)**: Karena topologi jaringan dapat mengalami loop perutean sementara, setiap header IP berisi penghitung—Time to Live (`TTL`) di IPv4, Hop Limit di IPv6. Setiap router yang mengurangi bidang ini akan membuang paket dan memancarkan pesan ICMP Time Exceeded ketika mencapai `0`, menjamin paket tidak pernah bersirkulasi tanpa henti.
- **Arsitektur Cakupan IPv6 (`GUA`, `ULA`, `LLA`)**: IPv6 menyusun ruang 128-bitnya ke dalam cakupan eksplisit: Alamat Unicast Global (`GUA`, `2000::/3`) yang dapat dirutekan di seluruh Internet publik; Alamat Lokal Unik (`ULA`, `fd00::/8`) untuk perutean perusahaan swasta; dan Alamat Link-Lokal (`LLA`, `fe80::/10`), yang wajib secara kernel pada setiap antarmuka IPv6 untuk komunikasi link lokal.
- **Pengidentifikasi Antarmuka dan `EUI-64`**: Antarmuka host IPv6 `/64` dapat menghasilkan bagian hostnya sendiri dengan memasukkan pola 16-bit tetap `ff:fe` ke tengah alamat MAC 48-bitnya dan membalik bit universal/lokal (`EUI-64`), atau dengan menghasilkan alamat privasi stabil yang diacak (RFC 7217).
- **Penetapan Alamat Otomatis (`DHCP` & `SLAAC`)**: Host memperoleh konfigurasi jaringan baik secara stateful melalui Dynamic Host Configuration Protocol (`DHCP` / `DHCPv6`) atau secara stateless melalui Stateless Address Autoconfiguration (`SLAAC`, RFC 4862), di mana router secara berkala menyiarkan Iklan Router ICMPv6 yang mengumumkan awalan jaringan lokal.
- **Kontrol dan Umpan Balik Jaringan (`ICMP` & `ICMPv6`)**: Pensinyalan diagnostik fundamental (echo request/reply), pelaporan kesalahan (tujuan tidak dapat dijangkau, paket terlalu besar untuk PMTUD), dan penemuan tetangga lapisan 2 berjalan di dalam `ICMP` (protokol IPv4 1) dan `ICMPv6` (header berikutnya IPv6 58). Memblokir ICMP secara membabi buta akan merusak penemuan MTU jalur dan resolusi tetangga.

---

## 3. Dasar-dasar

### Header IPv4 (RFC 791 — Minimum 20 Byte)

```
 0                   1                   2                   3
 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|Version|  IHL  |  DSCP     |ECN|          Total Length         |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|         Identification        |Flags|      Fragment Offset    |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|  Time to Live |    Protocol   |         Header Checksum       |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                       Source Address                          |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                    Destination Address                        |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                    Options (if IHL > 5)                       |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
```

- **Versi:** `4` (4 bit). **IHL:** Panjang header dalam kata 32-bit (biasanya `5` = 20 byte; maks `15` = 60 byte).
- **Bendera:** Bit 0 dicadangkan (`0`), Bit 1 **DF (Jangan Fragmen)**, Bit 2 **MF (Lebih Banyak Fragmen)**.
- **TTL:** Dikurangi oleh setiap router; memicu ICMP Time Exceeded (Tipe 11, Kode 0) ketika mencapai `0`, mencegah loop L3 tak terbatas.
- **Protokol:** Demultipleks L4 (`1` = ICMP, `6` = TCP, `17` = UDP, `47` = GRE, `50` = ESP).
- **Header Checksum:** Mencakup *hanya* header IPv4; harus dihitung ulang pada setiap hop karena TTL berubah.

### Header IPv6 (RFC 8200 — 40 Byte Tetap)

```
 0                   1                   2                   3
 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|Version| Traffic Class |           Flow Label                  |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|         Payload Length        |  Next Header  |   Hop Limit   |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                                                               |
+                         Source Address                        +
|                                                               |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                                                               |
+                      Destination Address                      +
|                                                               |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
```

- **Mengapa Lebih Sederhana & Lebih Cepat di Perangkat Keras:** Memperbaiki panjang 40 byte (tidak ada penguraian `IHL`), **tidak ada Header Checksum** (checksum pseudo-header L2 FCS dan L4 menangani integritas), dan **tidak ada bidang fragmentasi** di header dasar (router *tidak pernah* memfragmentasi paket IPv6; fragmentasi adalah opsional **Extension Header `44`** yang dibuat hanya oleh host sumber).
- **Header Berikutnya:** Mengarah ke Header Ekstensi (Hop-by-Hop `0`, Routing `43`, Fragment `44`) atau langsung ke L4 (`6` TCP, `17` UDP, `58` ICMPv6).

### Rentang IPv4 & IPv6 Tujuan Khusus
| Ruang Lingkup | Rentang IPv4 | Rentang IPv6 | Catatan |
| :--- | :--- | :--- | :--- |
| **Putaran Balik** | `127.0.0.0/8` | `::1/128` | Hanya host-lokal |
| **Tautan-Lokal** | `169.254.0.0/16` (APIPA, RFC 3927) | `fe80::/10` (RFC 4291) | Tidak dapat dirutekan; IPv6 LLA wajib ada di setiap antarmuka |
| **Pribadi / ULA** | `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` (RFC 1918) | `fc00::/7` (`fd00::/8` + ID Global acak 40-bit, RFC 4193) | Jaringan internal |
| **CGNAT** | `100.64.0.0/10` (RFC 6598) | T/A | Ruang bersama NAT Kelas Operator |
| **Unicast Global** | Unicast publik | `2000::/3` | Dapat dirutekan internet |
| **Multicast** | `224.0.0.0/4` | `ff00::/8` | `ff02::1` (semua node), `ff02::2` (semua router) |

### Subnetting Biner & Perhitungan VLSM (Langkah demi Langkah)

**Masalah:** Bagaimana kernel mengetahui apakah `192.168.10.140` berada di subnet yang sama dengan `192.168.10.130/26`?

**Mekanisme (Bitwise DAN):**
Masker `/26` memiliki 26 bit `1` di depan dan $32 - 26 = 6$ di belakang bit `0`:
- Masker dalam biner: `11111111.11111111.11111111.11000000` = `255.255.255.192`.
- Ukuran blok pada oktet ke-4: $2^{32-26} = 2^6 = 64$ (atau $256 - 192 = 64$).
- `192.168.10.130` (`...10000010`) `AND` `255.255.255.192` (`...11000000`) = `...10000000` = **`.128` (ID Jaringan)**.
- `192.168.10.140` (`...10001100`) `AND` `255.255.255.192` (`...11000000`) = `...10000000` = **`.128` (ID Jaringan yang Sama!)**.
- Alamat siaran = ID Jaringan `OR` topeng terbalik (`00111111` = `63`): $128 + 63 = \mathbf{.191}$.
- Host yang dapat digunakan: $2^h - 2 = 64 - 2 = 62$ (`.129`–`.190`).
  *(Kasus tepi: `/31` point-to-point RFC 3021 memiliki 2 host yang dapat digunakan dan tidak ada siaran; `/32` adalah rute host tunggal.)*

**Contoh Pekerjaan VLSM Minimal:** Mengukir `192.168.10.0/24` (selalu mengalokasikan **subnet terbesar terlebih dahulu** untuk menghindari fragmentasi penyelarasan!):
1. **Departemen A (100 host):** Membutuhkan $\ge 102$ IP $\to$ $2^7 = 128$ ($h=7 \implies /25$): `192.168.10.0/25` (`.1`–`.126` yang dapat digunakan, disiarkan `.127`).
2. **Departemen B (50 host):** Membutuhkan $\ge 52$ IP $\to$ $2^6 = 64$ ($h=6 \implies /26$): `192.168.10.128/26` (`.129`–`.190` yang dapat digunakan, disiarkan `.191`).
3. **Departemen C (20 host):** Membutuhkan $\ge 22$ IP $\to$ $2^5 = 32$ ($h=5 \implies /27$): `192.168.10.192/27` (`.193`–`.222` yang dapat digunakan, siaran `.223`).
4. **Tautan P2P (2 host):** `/30` ($2^2=4$, 2 dapat digunakan) atau `/31` (RFC 3021): `192.168.10.224/30` (`.225`–`.226` yang dapat digunakan, menyiarkan `.227`).

### Pembuatan ID Antarmuka IPv6 (IID).
1. **EUI-64 yang Dimodifikasi (Dekonstruksi Biner):**
   - Mulai dengan MAC 48-bit: `52:54:00:1a:2b:3c`.
   - Bagi menjadi dua dan masukkan `ff:fe`: `52:54:00:ff:fe:1a:2b:3c`.
   - Balik **bit ke-7** (bit `U/L` dari D1!): Byte 0 adalah `0x52` = `0101 0010`. Membalik bit 1 (`0x02`) menghasilkan `0101 0000` = `0x50`.
   - Hasil: `5054:00ff:fe1a:2b3c` (misalnya `fe80::5054:ff:fe1a:2b3c`).
2. **IID Buram Stabil (RFC 7217):** Linux Modern (`NetworkManager` / `systemd-networkd`) melakukan hash pada `SHA256(Prefix, Interface, NetID, Secret)` sehingga MAC perangkat keras tidak pernah bocor secara off-link sambil mempertahankan deterministik alamat per jaringan.
3. **Ekstensi Privasi Sementara (RFC 8981):** Menghasilkan IID acak yang berputar untuk koneksi klien keluar guna mencegah pelacakan lintas situs.

---

## 4. Arsitektur

### DHCP (DORA) vs. IPv6 SLAAC

```mermaid
sequenceDiagram
    participant C as Client (0.0.0.0)
    participant S as DHCP Server (UDP 67)
    Note over C,S: IPv4 DHCP (DORA)
    C->>S: DHCPDISCOVER (Broadcast 255.255.255.255)
    S->>C: DHCPOFFER (Unicast/Broadcast: IP, Mask, GW, DNS, Lease)
    C->>S: DHCPREQUEST (Broadcast: Accepts Offer)
    S->>C: DHCPACK (Confirms Lease)
```


- **DHCP Relay (IP Helper):** Karena `DHCPDISCOVER` adalah siaran L2, router membuangnya pada batas subnet. **DHCP Relay Agent** (`dhcrelay` / switch `ip helper-address`) mendengarkan UDP 67, menulis IP antarmukanya sendiri ke dalam kolom `giaddr` (Gateway IP) sehingga server mengetahui kumpulan mana yang akan dialokasikan, dan melakukan unicast paket ke server DHCP pusat.
- **SLAAC (RFC 4862):** Host menghasilkan `fe80::...` LLA, menjalankan DAD, dan mengirimkan **Router Solicitation (RS, ICMPv6 133)** ke `ff02::2` (semua router). Router membalas dengan **Router Advertisement (RA, ICMPv6 134)** yang berisi:
  - Awalan (misalnya, `2001:db8:1::/64`)
  - **`A=1` (Otonom):** Host menetapkan sendiri alamat IPv6 dari awalan ini melalui SLAAC.
  - **`M` (Terkelola) & `O` (Lainnya):** `M=1` memberitahu host untuk menggunakan DHCPv6 stateful untuk alamat; `O=1` memberitahu host untuk menggunakan DHCPv6 untuk DNS/NTP.
  - **RDNSS (RFC 8106):** Menyematkan IP server DNS langsung di RA, menghilangkan DHCPv6 sepenuhnya pada jaringan khusus SLAAC.

---

## 5. Mekanisme Internal

### Alamat Kernel & Pemrosesan ICMP
- **Alamat Sekunder IPv4 & `IFA_F_SECONDARY`:** Linux mengizinkan beberapa IP per antarmuka (`ip addr add`). Alamat pertama dalam subnet adalah *utama*; yang berikutnya di subnet yang sama diberi tag `secondary`. Paket keluar menggunakan alamat utama kecuali `src` ditentukan dalam rute. **Mode Kegagalan:** Menghapus alamat *primer* IPv4 akan menghapus semua alamat *sekunder* di subnet tersebut kecuali `net.ipv4.conf.<if>.promote_secondaries = 1` disetel (default pada Linux modern).
- **Cakupan Alamat IPv6 & Pemilihan Alamat Sumber (RFC 6724):** Kernel mengevaluasi `scope` (`host`, `link`, `global`) dan `preferred_lft` / `valid_lft`. Alamat yang tidak digunakan lagi (`preferred_lft 0`) tidak pernah dipilih untuk koneksi keluar baru tetapi masih menerima paket masuk untuk pengurasan yang lancar.
- **Pembatasan Kecepatan ICMP:** Kesalahan ICMP keluar batas kecepatan Linux (`net.ipv4.icmp_ratelimit = 1000` ms, `net.ipv4.icmp_ratemask`) untuk mencegah kelelahan CPU dan amplifikasi refleksi. Ini menjelaskan mengapa `traceroute` terkadang melihat `*` di router Linux yang sibuk!

---

## 6. Ketergantungan

| Ketergantungan | Komponen | Mengapa Diperlukan |
| :--- | :--- | :--- |
| **Subsistem Kernel** | `net/ipv4/`, `net/ipv6/` (`af_inet`, `af_inet6`, `icmp.c`) | Pemrosesan paket IPv4/IPv6, FIB, ICMP/ICMPv6 |
| **Alat Ruang Pengguna** | `iproute2` (`ip addr`), `iputils` (`ping`), `isc-dhcp-client` / `dhcpcd` | Penetapan alamat, pemeriksaan ICMP, mesin status DHCP |
| **Daemon Router (IPv6)** | `radvd` atau `systemd-networkd` (`IPv6SendRA=yes`) | Memancarkan Iklan Router ICMPv6 untuk SLAAC |
| **Kemampuan** | `CAP_NET_ADMIN` (untuk `ip addr`), `CAP_NET_RAW` (untuk soket mentah `ping`) | Memodifikasi status IP kernel / mengirim paket ICMP mentah |

---

## 7. Antarmuka Baris Perintah

### Referensi Cepat (Ringkasan 13 Dimensi)

#### Alat 1: `ip addr` (`iproute2`)
1. **Identitas biner:** `/usr/sbin/ip`, paket `iproute2`.
2. **Tujuan:** Menetapkan, memeriksa, dan menghapus alamat, label, masa pakai, dan alamat siaran IPv4/IPv6.
3. **Sintaks:** `ip [-4|-6] addr { show | add | del | flush } [IFADDR] dev STRING`.
4. **Pilihan:** `-4`/`-6`, `-br` (singkat), `-j` (JSON), `scope {global|link|host}`, `valid_lft`/`preferred_lft`.
5. **Masukan:** argumen CLI; Netlink `RTM_NEWADDR`/`RTM_DELADDR`/`RTM_GETADDR`.
6. **Output:** Indeks antarmuka, flag, alamat, cakupan, masa pakai hingga `stdout`.
7. **Efek samping:** Menyisipkan/menghapus rute subnet yang terhubung secara otomatis di tabel `main` dan `local`.
8. **Izin:** `show` tidak memiliki hak istimewa; `add`/`del`/`flush` memerlukan `CAP_NET_ADMIN`.
9. **Kode keluar:** `0` sukses; Kesalahan sintaksis `1`; Penolakan kernel `2` (`File exists`).
10. **Verifikasi:** `ip -br addr show dev <iface>`, `ip route show table local`.
11. **Diagnosis kesalahan:** `Cannot assign requested address` (sintaks tidak valid atau `disable_ipv6=1`).
12. **Penemuan:** `ip addr help`, `man 8 ip-address`.
13. **Catatan Distro:** Identik di seluruh keluarga Debian/Ubuntu dan RHEL.

#### Alat 2: `ping` (`iputils`)
1. **Identitas biner:** `/usr/bin/ping`, paket `iputils-ping` (Debian/Ubuntu) atau `iputils` (RHEL).
2. **Tujuan:** Mengukur keterjangkauan L3, RTT, jitter, dan kehilangan melalui ICMP Echo Request/Reply.
3. **Sintaks:** `ping [-4|-6] [-c count] [-i interval] [-I iface] [-M do|dont|want] [-s size] [-n] dest`.
4. **Opsi:** `-4`/`-6`, `-c N`, `-I <iface|ip>`, `-M do` (DF bit), `-s N` (payload byte), `-n` (numerik).
5. **Input:** Nama host/IP tujuan dan tanda CLI.
6. **Output:** Per paket `icmp_seq`, `ttl`, `time` (ms), ditambah ringkasan min/avg/max/mdev ke `stdout`.
7. **Efek samping:** Mengirim paket ICMP melalui kabel; memicu ARP/NDP jika tidak di-cache.
8. **Izin:** Tidak memiliki hak istimewa melalui `net.ipv4.ping_group_range` `SOCK_DGRAM` `IPPROTO_ICMP` (atau `CAP_NET_RAW`).
9. **Kode keluar:** `0` setidaknya satu balasan; `1` tidak ada balasan; `2` Kesalahan DNS/argumen/soket.
10. **Verifikasi:** `0% packet loss`, diharapkan `ttl` (Linux `64`, Windows `128`, Cisco `255`).
11. **Diagnosis kesalahan:** `Network is unreachable` (tidak ada rute); `Destination Host Unreachable` (ARP/NDP gagal).
12. **Penemuan:** `ping -h`, `man 8 ping`.
13. **Catatan Distro:** `ping6` disinkronkan/tidak digunakan lagi dan digantikan oleh `ping -6`.

---

### Pedagogi Perintah 10 Bagian Lengkap: `ip addr`

#### A. Masalah & Motivasi
`ifconfig` lama hanya dapat menampilkan satu alamat IPv4 utama per antarmuka kecuali Anda membuat antarmuka alias `eth0:0` yang kikuk, dan memiliki visibilitas seumur hidup IPv6 yang buruk. `ip addr` secara asli mengelola beberapa alamat IPv4/IPv6, cakupan, dan masa pakai pada satu antarmuka melalui RTNETLINK.

#### B. Identitas Perintah
- **Biner:** `/usr/sbin/ip`
- **Paket:** `iproute2` (Debian/Ubuntu), `iproute` (RHEL)
- **Subsistem:** `RTNETLINK` (`RTM_NEWADDR`, `RTM_DELADDR`, `RTM_GETADDR`)

#### C. Tata Bahasa Sintaksis

```text
ip [ -4 | -6 | -br | -j ] addr { show [ dev DEV ] | add IFADDR dev DEV [ valid_lft SEC ] [ preferred_lft SEC ] | del IFADDR dev DEV | flush dev DEV }
```


#### D. Penjelasan Token demi Token dari Perintah Nyata
Perintah:

```bash
sudo ip addr add 192.0.2.10/24 brd + dev enp1s0
```

- `sudo`: Naik ke `CAP_NET_ADMIN`.
- `ip addr add`: Memanggil Netlink `RTM_NEWADDR`.
- `192.0.2.10/24`: Menetapkan IP `192.0.2.10` **dan** memberi tahu kernel bahwa subnet mask adalah `/24` (`255.255.255.0`), secara otomatis membuat rute terhubung untuk `192.0.2.0/24` di tabel `main`.
- `brd +`: Memberitahukan `ip` untuk secara otomatis menghitung alamat siaran terarah (`192.0.2.255`) dari awalan (tanpa `brd +`, `ip` membiarkan siaran tidak disetel `0.0.0.0` pada kernel/konfigurasi lama!).
- `dev enp1s0`: Antarmuka sasaran.

#### E. Analisis Keputusan Rekayasa
- **Selalu sertakan `/N` (`192.0.2.10/24`), jangan pernah menghilangkan mask:** Menghilangkan `/N` secara default adalah `/32`, yang menetapkan IP tanpa rute subnet apa pun yang terhubung—memutus komunikasi dengan gateway lokal!
- **Menguras VIP IPv6 dengan baik:** Gunakan `ip addr change 2001:db8::10/64 dev enp1s0 preferred_lft 0` sehingga koneksi yang ada terus berfungsi sementara koneksi keluar baru berhenti bersumber darinya.

#### F. Semantik Input/Output
- Tampilan `ip addr show`:
  - `scope global` (dapat dirutekan), `scope link` (`fe80::`), `scope host` (`127.0.0.1`).
  - `dynamic` (DHCP/SLAAC), `tentative` (AYAH sedang diproses), `dadfailed` (duplikat IP terdeteksi!), `deprecated` (`preferred_lft 0`).

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
$ ip -br addr show dev enp1s0
enp1s0           UP             192.0.2.10/24 2001:db8:1::10/64 fe80::5054:ff:fe1a:2b3c/64
```


#### H. Variasi & Contoh Kontra
- **Hapus semua alamat IPv4 pada antarmuka:** `sudo ip -4 addr flush dev enp1s0`
- **Contoh balasan (Topeng Hilang):** `sudo ip addr add 192.0.2.10 dev enp1s0` menugaskan `192.0.2.10/32`! Ping `192.0.2.1` kemudian gagal dengan `Network is unreachable` karena tidak ada rute terhubung `/24` yang dibuat.

#### I. Verifikasi & Pemecahan Masalah
- Selalu periksa `ip route show dev enp1s0` setelah `ip addr add` untuk mengonfirmasi rute subnet `proto kernel scope link` telah dimasukkan.

#### J. Penemuan & Transfer
-`man 8 ip-address`; bendera yang identik berfungsi di dalam ruang nama melalui `ip -n <ns> addr ...`.

---

### Pedagogi Perintah 10 Bagian Lengkap: `ping`

#### A. Masalah & Motivasi
Ketika layanan gagal tersambung, Anda harus mengisolasi keterjangkauan IP Lapisan 3 dan latensi jalur dari port TCP/UDP Lapisan 4 atau kegagalan aplikasi. `ping` mengirimkan Permintaan Gema ICMP (`Type 8` IPv4 / `Type 128` IPv6) langsung ke tumpukan IP kernel target, melewati port TCP/UDP sepenuhnya.

#### B. Identitas Perintah
- **Biner:** `/usr/bin/ping`
- **Paket:** `iputils-ping` (Debian/Ubuntu), `iputils` (RHEL)
- **Subsistem:** `IPPROTO_ICMP` (`SOCK_DGRAM`) atau `SOCK_RAW`

#### C. Tata Bahasa Sintaksis

```text
ping [ -4 | -6 ] [ -n ] [ -c COUNT ] [ -i INTERVAL ] [ -I IFACE|SRC_IP ] [ -M do|dont|want ] [ -s PAYLOAD_BYTES ] [ -W TIMEOUT ] DESTINATION
```


#### D. Penjelasan Token demi Token dari Perintah Nyata
Perintah:

```bash
ping -4 -n -c 4 -M do -s 1472 192.0.2.1
```

- `-4`: Memaksa resolusi/probing IPv4 (mencegah DNS AAAA menguji IPv6 secara tidak sengaja).
- `-n`: Output numerik saja—menonaktifkan pencarian DNS PTR terbalik (mencegah terhentinya 5 detik per baris ketika DNS rusak).
- `-c 4`: Mengirim tepat 4 Permintaan Gema dan keluar (wajib dalam skrip/otomatisasi).
- `-M do`: Menyetel bit IPv4 **DF (Jangan Fragment)** (`IP_PMTUDISC_DO`), mengubah `ping` menjadi probe Path MTU Discovery.
- `-s 1472`: Menyetel muatan ICMP menjadi 1472 byte ($1472 + 8\text{ ICMP} + 20\text{ IPv4} = 1500\text{ B}$).
- `192.0.2.1`: Alamat IPv4 target.

#### E. Analisis Keputusan Rekayasa
- **Mengapa `-n` merupakan refleks bagi teknisi senior:** Tanpa `-n`, `ping` melakukan pemblokiran pencarian DNS terbalik (`PTR`) untuk setiap hop/IP yang merespons. Jika DNS tidak aktif—yang sering kali menjadi *alasan* Anda memecahkan masalah—`ping` tampak hang.
- **Ketika `ping` gagal, apakah host sedang down?** Belum tentu! Firewall cloud dan grup keamanan sering kali menonaktifkan ICMP Echo (`Type 8`), saat TCP 443 berfungsi. Selalu menguatkan dengan `arping` (L2) atau `nc -zv` / `traceroute -T` (L4).

#### F. Semantik Input/Output
- `ttl=64` (0 hop dari host Linux), `ttl=53` (11 hop dari host Linux), `ttl=118` (10 hop dari host Windows, TTL awal 128).

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
$ ping -n -c 3 192.0.2.1
PING 192.0.2.1 (192.0.2.1) 56(84) bytes of data.
64 bytes from 192.0.2.1: icmp_seq=1 ttl=64 time=0.412 ms
64 bytes from 192.0.2.1: icmp_seq=2 ttl=64 time=0.389 ms
64 bytes from 192.0.2.1: icmp_seq=3 ttl=64 time=0.401 ms

--- 192.0.2.1 ping statistics ---
3 packets transmitted, 3 received, 0% packet loss, time 2042ms
rtt min/avg/max/mdev = 0.389/0.400/0.412/0.009 ms
```


#### H. Variasi & Contoh Kontra
- **IPv6 Link-Local Ping (membutuhkan indeks zona `%iface`):** `ping -6 -n -c 2 fe80::1%enp1s0`
- **Contoh tandingan (Menghilangkan `%iface` pada Link-Lokal):** `ping -6 fe80::1` gagal dengan `ping: connect: Invalid argument` karena `fe80::/10` bersifat ambigu di semua antarmuka pada host.

#### I. Verifikasi & Pemecahan Masalah
- Kode keluar `0` = minimal 1 balasan; kode keluar `1` = rugi 100%. Dalam pemeriksaan kesehatan shell, gunakan `ping -n -c 1 -W 2 192.0.2.1 >/dev/null`.

#### J. Penemuan & Transfer
-`man 8 ping`; `fping` memungkinkan penyapuan paralel seluruh subnet (`fping -g 192.0.2.0/24`).

---

## 8. Bahasa Konfigurasi

### `systemd-networkd` `.network` Format (`/etc/systemd/network/10-eth0.network`) — Karakter & Tingkat Semantik

```ini
# /etc/systemd/network/10-eth0.network
[Match]
Name=enp1s0

[Network]
Address=192.0.2.10/24
Address=2001:db8:1::10/64
Gateway=192.0.2.1
DNS=1.1.1.1
IPv6AcceptRA=yes
```


- **Aturan leksikal tingkat karakter:**
  - `[Section]`: Tanda kurung siku menunjukkan header bagian (`[Match]`, `[Network]`, `[Address]`, `[Route]`).
  - `=`: Pembatas nilai kunci; **tidak ada spasi** di sekitar `=` berdasarkan konvensi (meskipun `systemd` memangkas spasi di sekitar `=`).
  - `/`: Pemisah awalan CIDR wajib di `Address=` (`192.0.2.10/24`); menghilangkan default `/N` menjadi `/32` atau `/128`!
  - `#` atau `;`: Karakter komentar (harus mengawali baris).
  - **Kunci multinilai:** Pengulangan `Address=` atau `DNS=` ditambahkan ke daftar; tugas kosong (`DNS=`) mengatur ulang daftar.
- **Perilaku & prioritas semantik:**
  - File di `/etc/systemd/network/` dievaluasi dalam **urutan leksikografis** (`10-*.network` sebelum `20-*.network`).
  - **Kemenangan Pertandingan Pertama:** File `.network` *pertama* yang bagian `[Match]`-nya cocok dengan antarmuka mengklaim bahwa antarmuka tersebut secara eksklusif—file `.network` berikutnya diabaikan untuk antarmuka tersebut!
  - **Validasi:** `networkctl status <iface>`, `journalctl -u systemd-networkd`. Muat ulang tanpa melepaskan tautan melalui `sudo networkctl reload`.

---

## 9. Instalasi dan Implementasi

### Implementasi Pengalamatan Keluarga Debian/Ubuntu vs. RHEL
1.**Debian (`ifupdown`):** `/etc/network/interfaces`
   ```teks
   enp1s0 otomatis
   iface enp1s0 inet statis
       alamat 192.0.2.10/24
       gerbang 192.0.2.1
       server nama dns 1.1.1.1
   ```
   Terapkan: `sudo systemctl restart networking` (atau `sudo ifreload -a` dengan `ifupdown2`).
2. **Ubuntu (`Netplan`):** `/etc/netplan/01-static.yaml` (`mode 0600`), menggunakan `addresses: [192.0.2.10/24]` dan `routes: [{to: default, via: 192.0.2.1}]` (catatan `gateway4:` tidak digunakan lagi di Netplan modern dan digantikan oleh `routes:`). Terapkan: `sudo netplan try`.
3.**RHEL 9 (`NetworkManager`):**
   ``` pesta
   sudo nmcli dengan mod "enp1s0" ipv4.addresses 192.0.2.10/24 ipv4.gateway 192.0.2.1 \
     ipv4.dns 1.1.1.1 ipv4.metode manual
   sudo nmcli mengkonfigurasi "enp1s0"
   ```
   Bertahan hingga `/etc/NetworkManager/system-connections/enp1s0.nmconnection` (`root:root`, `0600`).

---

## 10. Verifikasi dan Validasi

| Periksa | Perintah | Output yang Diharapkan (Kriteria Validasi) | Indikator Kegagalan |
| :--- | :--- | :--- | :--- |
| **Alamat IPv4/IPv6** | `ip -br addr` | `enp1s0 UP 192.0.2.10/24 2001:db8:1::10/64 fe80::.../64` | IP atau topeng `/32` tidak ada, bukan `/24` |
| **Status AYAH (IPv6)** | `ip -6 addr show dev enp1s0` | Tidak adanya bendera `tentative` atau `dadfailed` | `dadfailed` (tabrakan alamat IPv6 di LAN) |
| **Kemampuan Jangkauan ICMPv4** | `ping -n -c 3 192.0.2.1` | `3 packets transmitted, 3 received, 0% packet loss` | `Network is unreachable` atau `100% packet loss` |
| **Tautan ICMPv6-Lokal** | `ping -6 -n -c 3 fe80::1%enp1s0` | Balasan menggunakan indeks zona `%enp1s0` | `Invalid argument` (`%iface` hilang) |
| **Info Sewa DHCP** | `networkctl status enp1s0` atau `nmcli dev show enp1s0` | Menampilkan server sewa `Address`, `Gateway`, `DNS`, dan `DHCP4` | APIPA `169.254.x.x` (server DHCP tidak dapat dijangkau) |

---

## 11. Pemecahan masalah

### Metode Diagnostik Rekayasa Terstruktur 10 Langkah (Fokus Pengalamatan & IP)
1. **Tentukan Gejalanya:** Bedakan kegagalan host tunggal, kegagalan seluruh subnet, atau kegagalan khusus IPv4 vs. kegagalan IPv6 saja.
2. **Verifikasi Antarmuka & Operator:** `ip -br link` (`UP,LOWER_UP`).
3. **Periksa IP & Masker yang Ditugaskan:** `ip -br addr` — verifikasi panjang awalan (`/24` vs `/25` vs `/32`) cocok dengan gateway dan rekannya.
4. **Periksa Tabrakan IPv4/IPv6:** Cari `dadfailed` di `ip -6 addr`; jalankan `arping -D -I <if> <ip>` untuk deteksi duplikat IPv4.
5. **Verifikasi Rute Terhubung Kernel:** `ip route get <target_ip>` — mengonfirmasi apakah kernel memperlakukan target sebagai on-link atau melalui gateway.
6. **Uji Keterjangkauan Gateway Lokal:** `ping -n -c 3 <gateway_ip>`. Jika gagal, periksa `ip neigh` (masalah `INCOMPLETE` = L2/ARP).
7. **Diagnosis DHCP Timeout:** Jalankan `tcpdump -ni <if> port 67 or port 68` untuk melihat apakah `DHCPDISCOVER` keluar dan apakah `DHCPOFFER` kembali (periksa DHCP Relay `giaddr` jika server jauh).
8. **Diagnosis Kegagalan SLAAC:** Verifikasi `sysctl net.ipv6.conf.<if>.accept_ra` (`1` untuk host, `2` jika penerusan diaktifkan!), dan tangkap RA dengan `tcpdump -ni <if> icmp6 and 'ip6[40] == 134'`.
9. **Periksa Firewall ICMP Filtering:** Pastikan `nftables` tidak menjatuhkan `icmpv6` Tipe `133–136` (NDP/SLAAC) atau Tipe `2` (PMTUD).
10. **Remediasi & Validasi:** Perbaiki relai mask/RA/DHCP, perbarui sewa (`networkctl renew <if>`), dan validasi dengan `ping -n -c 3`.

---

## 12. Keamanan

- **Kesalahan Penyaringan ICMPv6:** Jangan pernah membuang semua `icmpv6` ke dalam firewall! Menghapus ICMPv6 akan merusak **NDP** (Tipe 135/136), **SLAAC** (Tipe 133/134), dan **PMTUD** (Tipe 2). Izinkan Tipe ICMPv6 `1, 2, 3, 4, 128, 129, 133, 134, 135, 136`.
- **Pengalihan ICMP (Tipe 5):** Penyerang dapat memalsukan Pengalihan ICMP untuk mengubah tabel perutean host. Nonaktifkan di sysctl: `net.ipv4.conf.all.accept_redirects = 0` dan `net.ipv6.conf.all.accept_redirects = 0`.
- **DHCP Starvation & Rogue DHCP Server:** Penyerang menghabiskan sewa kumpulan dengan MAC palsu atau menawarkan diri mereka sebagai gateway default. Mitigasi sakelar melalui **DHCP Snooping** (`ip dhcp snooping`) dan batas port MAC.

---

## 13. Rekayasa Lanjutan

- **IPv6 Dual-Stack & Happy Eyeballs (RFC 8305):** Klien modern menggunakan IPv6 dan IPv4 `SYN`s (dengan head start ~250 ms untuk IPv6) sehingga konektivitas IPv6 yang rusak terdegradasi dengan baik ke IPv4—yang dapat menutupi IPv6 yang rusak dalam produksi kecuali dipantau secara eksplisit dengan `ping -6` dan `curl -6`.
- **Tautan Titik-ke-Titik IPv4 `/31` (RFC 3021):** Menghemat 50% ruang IPv4 pada tautan router-ke-router dengan menghilangkan alamat jaringan dan siaran. Linux secara asli mendukung `/31` pada antarmuka point-to-point dan Ethernet.
- **Pengalamatan Anycast:** Menetapkan awalan IP yang *sama persis* ke beberapa server yang terdistribusi secara geografis (misalnya, `1.1.1.1`, `8.8.8.8`, root DNS); BGP merutekan klien ke node terdekat secara topologi.

---

## 14. Laboratorium Praktik: Subnetting VLSM, SLAAC IPv6, dan Injeksi Kesalahan Ketidakcocokan Subnet Mask

1. **Tujuan Pembelajaran:** Mengimplementasikan rencana pengalamatan VLSM dan ULA IPv6 di seluruh namespace, lalu memasukkan dan mendiagnosis ketidakcocokan subnet mask asimetris klasik.
2. **Pengetahuan yang Diperlukan:** D1, subnet biner, `ip addr`, `ping`.
3. **Lingkungan yang Diperlukan:** Host Linux dengan `iproute2`, `tcpdump`, `nftables`.
4. **Topologi:**
   ```
   [ns-a (va: 10.10.0.10/25)] <---> [ns-b (vb: 10.10.0.20/25)]
   ```
5. **Rencana Pengalamatan:**
   - Subnet 1 (`10.10.0.0/25`): `.1`–`.126` (Siaran `.127`)
   - Subnet 2 (`10.10.0.128/25`): `.129`–`.254` (Siaran `.255`)
   - ULA IPv6: `fd00:10::/64`
6. **Kondisi Awal:** Tidak ada namespace `ns-a` atau `ns-b`.
7. **Tugas:**
   ``` pesta
   sudo ip netns tambahkan ns-a && sudo ip netns tambahkan ns-b
   sudo ip link tambahkan va ketik dan nama rekan vb
   sudo ip link set va netns ns-a && sudo ip link set vb netns ns-b
   sudo ip netns exec ns-a ip addr tambahkan 10.10.0.10/25 dev va
   sudo ip netns exec ns-a ip addr tambahkan fd00:10::10/64 dev va
   sudo ip netns exec ns-tautan ip mengatur va up

sudo ip netns exec ns-b ip addr tambahkan 10.10.0.20/25 dev vb
   sudo ip netns exec ns-b ip addr tambahkan fd00:10::20/64 dev vb
   sudo ip netns exec ns-b tautan ip mengatur vb up
   ```
8. **Perilaku yang Diharapkan:** `ping -c 2 10.10.0.20` dan `ping -6 -c 2 fd00:10::20` dari `ns-a` berhasil.
9. **Perintah Verifikasi:**
   ``` pesta
   sudo ip netns exec ns-a ping -n -c 2 10.10.0.20
   sudo ip netns exec ns-a ping -6 -n -c 2 fd00:10::20
   ```
10. **Skenario Kegagalan (Injeksi Kesalahan — Ketidakcocokan Subnet Mask Asimetris):**
    Ubah `ns-b` menjadi `/24` sambil mempertahankan `ns-a` di `/25`, dan ubah IP `ns-b` menjadi `10.10.0.200/24`:
    ``` pesta
    sudo ip netns exec ns-b ip addr flush dev vb
    sudo ip netns exec ns-b ip addr tambahkan 10.10.0.200/24 dev vb
    ```
    Sekarang ping `10.10.0.200` dari `ns-a`: gagal dengan `Network is unreachable` (jika tidak ada rute default) atau rute ke GW, sedangkan `ns-b` melakukan ping ke `10.10.0.10` mengirimkan Permintaan ARP on-link!
11. **Panduan Mengatasi Masalah Sistematis:**
    - Periksa `ip -br addr` di kedua titik akhir: perhatikan `/25` vs `/24`.
    - Jalankan `ip route get 10.10.0.200` di `ns-a` vs `ip route get 10.10.0.10` di `ns-b` untuk membuktikan keputusan penerusan asimetris.
12. **Pembersihan dan Pemulihan:** `sudo ip netns del ns-a && sudo ip netns del ns-b`
13. **Eksperimen Lebih Lanjut:** Suntikkan tetesan `nftables` pada `icmpv6 type nd-neighbor-solicit` di `ns-b` dan amati `ip -6 neigh` memasuki status `FAILED`.

---

## 15. Penilaian

| Tingkat | Perintah Evaluasi |
| :--- | :--- |
| **Level 1 (Ingat)** | Nyatakan ukuran header dasar IPv4 vs. header dasar IPv6, dan daftarkan tiga rentang pribadi RFC 1918. |
| **Level 2 (Pemahaman)** | Jelaskan mengapa IPv6 menghapus checksum header dan fragmentasi sisi router dari header dasar. |
| **Tingkat 3 (Aplikasi)** | Mengingat `172.16.32.0/20`, hitung alamat jaringan, alamat siaran, dan jangkauan subnet `/23` ke-3 yang dapat digunakan. |
| **Level 4 (Analisis)** | Diagnosis mengapa host IPv6 memperoleh alamat `fe80::` tetapi tidak pernah menerima alamat SLAAC `2001:db8::` pada LAN yang terhubung ke router. |
| **Level 5 (Arsitektur)** | Rancang rencana pengalamatan dual-stack IPv4 + IPv6 perusahaan dengan VLSM, alokasi ULA/GUA, DHCPv4/SLAAC+RDNSS, dan kebijakan keamanan ICMPv6. |

---

## 16. Referensi

- **RFC 791:** *Protokol Internet (IPv4)* (1981)
- **RFC 792:** *Protokol Pesan Kontrol Internet (ICMP)* (1981)
- **RFC 1918:** *Alokasi Alamat untuk Internet Pribadi* (1996)
- **RFC 2131:** *Protokol Konfigurasi Host Dinamis (DHCP)* (1997)
- **RFC 2460 / RFC 8200:** *Protokol Internet, Spesifikasi Versi 6 (IPv6)* (1998/2017)
- **RFC 4291:** *Arsitektur Pengalamatan IP Versi 6* (2006)
- **RFC 4443:** *Protokol Pesan Kontrol Internet (ICMPv6)* (2006)
- **RFC 4632:** *Perutean Antar-Domain Tanpa Kelas (CIDR)* (2006)
- **RFC 4862:** *Konfigurasi Otomatis Alamat Tanpa Status IPv6 (SLAAC)* (2007)
- **RFC 6598:** *Awalan IPv4 Cadangan IANA untuk Ruang Alamat Bersama (CGNAT)* (2012)
- **RFC 8415:** *Protokol Konfigurasi Host Dinamis untuk IPv6 (DHCPv6)* (2018)
- **Halaman manual Linux:** `ip-address(8)`, `ping(8)`, `icmp(7)`, `ipv6(7)`
