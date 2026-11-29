---
i18n:
  source: subjects/networking/d1-physical-link-ethernet.md
  source_hash: 3e6b25d83940
  status: translated
---

# D1: Lapisan Fisik, Lapisan Data Link, dan Ethernet

**Domain:** D — Rekayasa Jaringan  
**Modul:** D1  
**Status:** Selesai  
**Prasyarat:** Navigasi CLI Linux dasar, representasi biner/heksadesimal  

---

## 1. Pendahuluan dan Definisi Masalah

Setiap komunikasi jaringan—dari syscall kernel `sendmsg()` hingga permintaan HTTP/3—pada akhirnya harus melintasi media fisik sebagai pulsa tegangan listrik, pulsa cahaya optik, atau gelombang frekuensi radio. Namun fisika mentah tidak mendukung komputasi: kabel melemahkan tegangan, pasangan kabel yang berdekatan menyebabkan crosstalk, jam melayang antara pengirim dan penerima, dan beberapa mesin berbagi media siaran.

**Lapisan Fisik (Layer 1)** dan **Lapisan Data Link (Layer 2)** memecahkan masalah teknik dasar dalam mengubah sinyal fisik mentah dan berisik menjadi **pengiriman hop-by-hop yang andal, berbingkai, dan dapat dialamatkan** antara node yang terhubung langsung.

### Model Mental: Amplop Pos vs. Kawat Telegraf
Bayangkan dua insinyur berkomunikasi melalui kabel telegraf yang berisik:
- **Lapisan 1 (Fisik)** adalah kabel dan kunci Morse: lapisan ini mendefinisikan arti tegangan "titik" vs. "tanda hubung", seberapa cepat pulsa tiba, dan bagaimana jam penerima tetap tersinkronisasi sehingga keheningan yang lama tidak salah dibaca sebagai bit nol.
- **Lapisan 2 (Data Link)** adalah amplop lokal: ia menandai awal dan akhir pesan (**pembingkaian**), menulis alamat perangkat keras *Dari* dan *Ke* di bagian luar (**pengalamatan MAC**), menempelkan segel kerusakan/korupsi (**FCS / CRC-32**), dan menyerahkan amplop tersebut ke switch atau host berikutnya yang terhubung langsung—tanpa mengetahui apa pun tentang Internet global di luar kabel lokal.

### Mengapa Lapisan Ini Ada (Lima Masalah Inti)
1. **Konversi Sinyal-ke-Bit & Pemulihan Jam:** Media fisik mendistorsi sinyal melalui atenuasi, crosstalk, dan interferensi elektromagnetik (EMI). Lapisan 1 mendefinisikan pengkodean garis, modulasi, dan pemulihan jam sehingga penerima dapat mengambil sampel bit `0` dan `1` dengan jelas.
2. **Pembatasan Bingkai:** Aliran bit yang berkelanjutan tidak memiliki batasan bawaan. Lapisan 2 menyisipkan pembukaan, pembatas awal bingkai, dan bidang panjang/jenis untuk menandai di mana satu Unit Data Protokol (PDU) berakhir dan yang berikutnya dimulai.
3. **Pengalamatan Lokal & Akses Media:** Beberapa host di domain siaran bersama (atau switch fabric) memerlukan pengidentifikasi perangkat keras (alamat MAC) dan mekanisme penghindaran tabrakan/loop (secara historis CSMA/CD, peralihan dupleks penuh + STP saat ini).
4. **Deteksi Kesalahan:** Pembalikan bit terjadi pada tautan fisik. Lapisan 2 menambahkan Frame Check Sequence (FCS) menggunakan CRC-32 sehingga frame yang rusak dibuang di perangkat keras NIC sebelum mencapai tumpukan IP kernel.
5. **Pengikatan Lapisan 2 ke Lapisan 3 & MTU:** IPv4 dan IPv6 beroperasi pada alamat logis, sedangkan Ethernet meneruskan penerusan pada alamat MAC. ARP (IPv4) dan NDP (IPv6) menjembatani kesenjangan ini, sementara Unit Transmisi Maksimum (MTU) dan Path MTU Discovery (PMTUD) mengatur muatan terbesar yang dapat dibawa oleh sebuah link tanpa fragmentasi atau silent drop.

### Alternatif dan Motivasi Sejarah
Sebelum IEEE 802.3 Ethernet mencapai dominasi, teknologi Lapisan 2 yang bersaing mencakup **Token Ring (IEEE 802.5)** (penerusan token deterministik, pemulihan cincin kompleks), **FDDI** (serat cincin ganda), **ATM (Mode Transfer Asinkron)** (sel 53-byte tetap, pajak header tinggi), dan **Frame Relay**. Ethernet menang karena biaya perangkat kerasnya yang rendah, format bingkai dengan panjang variabel yang sederhana, penskalaan kecepatan yang kompatibel dengan versi sebelumnya (10 Mbps → 100 Mbps → 1 GbE → 10/25/40/100/400 GbE), dan transisi dari bus koaksial bersama ke jaringan switch dupleks penuh.

---

## 2. Sejarah dan Terminologi

### Evolusi
- **1973–1980:** Bob Metcalfe dan David Boggs di Xerox PARC menemukan Ethernet (2,94 Mbps melalui kabel koaksial tebal), yang kemudian distandarisasi oleh DEC, Intel, dan Xerox sebagai **DIX Ethernet II** (10 Mbps).
- **1983:** Standar IEEE **802.3** (10BASE5), memperkenalkan bidang *Panjang* di mana Ethernet II menggunakan *EtherType*. Jaringan saat ini sebagian besar membawa frame **Ethernet II** ($\text{EtherType} \ge 0x0600$).
- **1984:** ISO menerbitkan **Model Referensi OSI** (ISO/IEC 7498) sebagai kerangka konseptual 7 lapis, sedangkan model DoD/IETF **TCP/IP (4 lapis)** (RFC 1122) memandu implementasi Internet praktis.
- **1990an:** Transisi dari hub bersama (half-duplex, CSMA/CD) ke **saklar dupleks penuh mikrosegmentasi**, menghilangkan tabrakan dan memungkinkan penerusan kecepatan kabel melalui ASIC.
- **1990–2001:** **Spanning Tree Protocol (IEEE 802.1D)** menyelesaikan loop peralihan Lapisan 2; **Rapid STP (802.1w)** mengurangi konvergensi dari rentang waktu 30–50 detik menjadi sub-detik/beberapa detik.

### Arsitektur Fisik Lapisan 2 dan Mekanisme Bingkai

Daripada menghafal akronim yang terisolasi, selidikilah bagaimana impuls listrik menjadi frame yang terstruktur dan diperiksa kesalahannya pada tautan fisik:
- **Unit Data Protokol (`PDU`) Lintas Lapisan**: Lapisan 1 membawa bit fisik mentah; Lapisan 2 merangkum bit-bit tersebut menjadi **frame** Ethernet; Lapisan 3 merangkum sebuah **packet** IP; Lapisan 4 merangkum sebuah **segment** TCP atau **datagram** UDP.
- **Antarmuka Fisik (`NIC` & `PHY`)**: Kartu Antarmuka Jaringan (NIC) menggabungkan pengontrol silikon Media Access Control (`MAC`) dengan transceiver Lapisan Fisik (`PHY`). PHY menerjemahkan tingkat voltase, panjang gelombang optik, atau pulsa RF menjadi aliran simbol digital yang dilewatkan melalui bus internal MII/GMII.
- **Pengalamatan Perangkat Keras dan Identitas (`MAC` & `OUI`)**: Setiap perangkat Ethernet memiliki alamat Media Access Control (`MAC`) 48-bit. 24 bit teratas mewakili Organizationally Unique Identifier (`OUI`) yang ditetapkan oleh IEEE kepada produsen perangkat keras, sedangkan 24 bit terbawah mengidentifikasi antarmuka jaringan tertentu.
- **Batasan Frame Ethernet (`SFD`, `FCS`, `MTU`)**: Sebuah frame dimulai dengan pembukaan (preamble) 7-byte dan Start Frame Delimiter 1-byte (`SFD`, `0xAB`), menyinkronkan jam penerima. Muatan membentang hingga Maximum Transmission Unit (`MTU`, standar 1500 byte). Setiap frame diakhiri dengan 4-byte Frame Check Sequence (`FCS`), yang dihitung menggunakan Cyclic Redundancy Check 32-bit (CRC-32) di perangkat keras untuk langsung membuang bit yang rusak sebelum pemrosesan perangkat lunak.
- **Resolusi Tetangga (`ARP` & `NDP`)**: Router dan sistem operasi tidak dapat mengirimkan paket IP melintasi kabel lokal tanpa mengetahui alamat perangkat keras tujuan. Di IPv4, Address Resolution Protocol (`ARP`, RFC 826) menyiarkan permintaan (broadcast) untuk menyelesaikan alamat IP ke MAC. Di IPv6, Neighbor Discovery Protocol (`NDP`, RFC 4861) mengeksekusi ini secara bersih melalui permintaan multicast ICMPv6.
- **Topologi Beralih dan Pencegahan Loop (`BPDU`, `PMTUD`)**: Ketika kabel fisik redundan menghubungkan sakelar (switch), frame broadcast berlipat ganda secara eksponensial dalam badai broadcast yang fatal. Sakelar bertukar Bridge Protocol Data Units (`BPDU`) yang menjalankan Spanning Tree Protocol untuk menonaktifkan jalur redundan hingga terjadi kegagalan link. Path MTU Discovery (`PMTUD`) menyelidiki tautan perantara untuk menemukan bottleneck MTU terendah di sepanjang jalur yang dirutekan.

---

## 3. Dasar-dasar

### OSI 7 Lapis vs. Model 4 Lapis TCP/IP

```
+-----------------------------------+     +-----------------------------------+
|           OSI Model               |     |          TCP/IP Model             |
+-----------------------------------+     +-----------------------------------+
| 7. Application  (HTTP, DNS, SSH)  |     |                                   |
| 6. Presentation (TLS, ASN.1)      | --> | 4. Application                    |
| 5. Session      (RPC, NetBIOS)    |     |                                   |
+-----------------------------------+     +-----------------------------------+
| 4. Transport    (TCP, UDP, QUIC)  | --> | 3. Transport                      |
+-----------------------------------+     +-----------------------------------+
| 3. Network      (IPv4, IPv6, ICMP)| --> | 2. Internet                       |
+-----------------------------------+     +-----------------------------------+
| 2. Data Link    (Ethernet, 802.1Q)|     |                                   |
| 1. Physical     (1000BASE-T, SFP+)| --> | 1. Link / Network Access          |
+-----------------------------------+     +-----------------------------------+
```


### Media Lapisan Fisik dan Pengkodean Garis

**Masalah:** Jika pengirim mengirimkan 1.000 bit `0` berturut-turut sebagai `0 V`, jam penerima akan melayang dan tidak dapat menentukan apakah 999, 1.000, atau 1.001 `0` telah dikirim. Selain itu, `0`s atau `1`s jangka panjang menciptakan bias DC yang menjenuhkan transformator.

**Mekanisme (Pengodean Garis):** Kode garis menyematkan transisi jam dan menjaga keseimbangan DC dengan mengorbankan overhead simbol:

| Standar | Media | Kode Baris | Bit/Simbol | Efisiensi Pengkodean | Baud / Jangkauan Efektif |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **10BASE-T** | UTP Cat3/5 | Manchester | 1 bit / 2 setengah periode | **50,0%** | 20 MBaud, 100 m |
| **100BASE-TX** | UTP Cat5 | 4B/5B + MLT-3 | 4 bit data $\to$ 5 bit baris | **80,0%** | 125 MBaud, 100 m |
| **1000BASE-X** | Serat (SX/LX) | 8B/10B | 8 bit data $\to$ 10 bit baris | **80,0%** | 1,25 GBaud, 550 m / 10 km |
| **1000BASE-T** | Cat5e/6 UTP | 4D-PAM5 (4 pasang) | 2 bit/pasangan/baud (8 bit/baud) | **~100%** (FEC) | 125 MBaud $\times$ 4 pasang, 100 m |
| **10GBASE-R / 25G** | SMF/MMF/DAC | 64B/66B + pengacak | 64 bit data $\to$ 66 bit baris | **96,97%** ($64/66$) | 10.3125 GBaud (10G), 300 m–40 km |
| **100G/400GBASE** | SMF/MMF/DAC | PAM4 + KP4 FEC | 2 bit/simbol (4 level tegangan) | **200%** kepadatan simbol | Menggandakan throughput tanpa menggandakan baud |

- **Tembaga (Twisted Pair — UTP/STP):** Cat5e/Cat6/Cat6a/Cat8 menggunakan RJ45 (8P8C). Pensinyalan diferensial (kabel `+` dan `-` dipilin menjadi satu) memastikan EMI eksternal memengaruhi kedua kabel secara merata dan dibatalkan pada penerima.
- **Twinax / DAC (Direct Attach Copper):** Kabel SFP+/SFP28 pasif/aktif untuk sambungan switch-to-server bagian atas rak dengan jangkauan pendek (1–7 m) dengan latensi dan biaya minimal.
- **Serat Optik:**
  - **Serat Mode Tunggal (SMF, inti/kelongsong 9/125 µm, jaket kuning):** Sinar laser (1310 nm / 1550 nm), mode propagasi tunggal menghilangkan dispersi modal, 10 km–80+ km (`10GBASE-LR`).
  - **Serat Multi-Mode (MMF, 50/125 µm OM3/OM4, jaket aqua):** Laser VCSEL (850 nm), beberapa jalur cahaya menyebabkan dispersi modal, membatasi jangkauan hingga 300–400 m (`10GBASE-SR`).
  - **Mode Kegagalan:** Transceiver/kabel patch SMF dan MMF yang tidak cocok (misalnya, SFP LR 1310 nm yang dicolokkan ke OM3 MMF) menyebabkan atenuasi parah dan penutup tautan.

### Pembingkaian Ethernet II (IEEE 802.3)

```
 0               7       8               14      20      22              22+N           26+N
+---------------+-------+---------------+-------+-------+---------------+---------------+
|   Preamble    |  SFD  | Destination   |Source |Ether- |   Payload     |      FCS      |
|  (7 bytes)    |(1 B)  | MAC (6 bytes) |MAC(6B)|Type(2)| (46-1500 B)   |   (4 bytes)   |
+---------------+-------+---------------+-------+-------+---------------+---------------+
|<------ L1 Physical ------>|<--------------------- L2 Ethernet Frame --------------------->|
                                                (64 to 1518 bytes without 802.1Q)
```


**Dekonstruksi Setiap Bidang:**
1. **Pembukaan (7 byte `0xAA` = `10101010`) + SFD (`0xAB` = `10101011`):** Membuat gelombang persegi bolak-balik 62-bit untuk kunci jam PLL penerima, diakhiri dengan `11` (`SFD`) untuk memberi sinyal "bit berikutnya adalah byte 0 dari MAC Tujuan". Dilucuti oleh perangkat keras NIC sebelum DMA ke memori kernel.
2. **MAC Tujuan & Sumber (masing-masing 6 byte):** Alamat perangkat keras.
3. **EtherType / Panjang (2 byte):**
   - Nilai $\ge 0x0600$ (1536): **Ethernet II EtherType** mengidentifikasi protokol L3 (`0x0800` = IPv4, `0x0806` = ARP, `0x86DD` = IPv6, `0x8100` = 802.1Q VLAN tag).
   - Nilai $\le 0x05DC$ (1500): **IEEE 802.3 Panjang Muatan** (digunakan dengan 802.2 LLC, misalnya, STP BPDU).
4. **Muatan (46–1500 byte):** Minimum 46 byte memastikan bingkai L2 minimum 64-byte ($6+6+2+46+4 = 64$ B) yang diperlukan oleh waktu slot deteksi tabrakan CSMA/CD historis; muatan yang lebih kecil (misalnya, paket ARP 28-byte) diberi bantalan nol hingga 46 byte. Maksimum 1500 byte adalah MTU Ethernet standar.
5. **FCS (4 byte):** Checksum polinomial CRC-32 dihitung melalui MAC Tujuan melalui Payload. Diverifikasi dan dihapus oleh perangkat keras NIC (kecuali offload `rx-fcs` dinonaktifkan). **Mode Kegagalan:** Bingkai yang rusak menggagalkan CRC-32 di perangkat keras NIC, menambah `rx_crc_errors`, dan dihapus secara diam-diam sebelum mencapai `tcpdump`!

### Pengalamatan MAC (48-bit / EUI-48) — Dekonstruksi Biner

```
Bit 0 (LSB of Byte 0): I/G (Individual = 0 [Unicast], Group = 1 [Multicast/Broadcast])
Bit 1 (2nd LSB of Byte 0): U/L (Universally Administered = 0 [Burned-in OUI], Locally Administered = 1)

|--------- Byte 0 ---------|--- Byte 1 ---|--- Byte 2 ---|--- Bytes 3..5 ---|
| b7 b6 b5 b4 b3 b2 | U/L | I/G |    OUI (24 bits)       |   NIC Specific   |
```


**Contoh Pekerjaan Minimal:** Periksa QEMU/KVM MAC `52:54:00:1a:2b:3c`:
1. Ambil Byte 0: `0x52` = `0101 0010` dalam biner.
2. **Bit 0 (LSB):** `0` $\to$ `I/G = 0` (**Bingkai Unicast**).
3. **Bit 1:** `1` $\to$ `U/L = 1` (**Dikelola Secara Lokal** — tidak dibakar ke dalam ROM fisik; ditetapkan oleh perangkat lunak oleh hypervisor).
- **Siaran:** `ff:ff:ff:ff:ff:ff` (semua 48 bit `1`; dikirim ke setiap port di domain siaran).
- **Multicast (`I/G = 1`):** Multicast IPv4 dipetakan ke `01:00:5e:xx:xx:xx` (`0x01` = `0000 0001`, LSB=1); Multicast IPv6 dipetakan ke `33:33:xx:xx:xx:xx` (`0x33` = `0011 0011`, LSB=1).

---

## 4. Arsitektur

### Ethernet Beralih & Protokol Spanning Tree (STP)

**Masalah:** Satu sakelar memiliki jumlah port yang terbatas, sehingga jaringan menghubungkan sakelar dengan tautan redundan untuk toleransi kesalahan. Namun, frame Ethernet **tidak memiliki bidang TTL**. Jika dua switch memiliki dua link paralel di antara keduanya, frame siaran (`ff:ff:ff:ff:ff:ff`) membanjiri semua port lainnya, tiba kembali di link lain, dan bersirkulasi selamanya—menyebabkan **badai siaran** yang menjenuhkan 100% bandwidth link dan menyebabkan **MAC flapping** (tabel switch CAM dengan cepat menimpa `MAC -> Port 1` dan `MAC -> Port 2`).

**Mekanisme:** Sakelar Lapisan 2 mempertahankan **CAM (Content Addressable Memory) / Tabel Alamat MAC** yang memetakan `(VLAN, MAC) -> Port` (pengatur waktu penuaan 300 detik). Untuk mencegah loop sambil mempertahankan redundansi, switch menjalankan **STP (IEEE 802.1D)** atau **RSTP (IEEE 802.1w)**:

```mermaid
flowchart TD
    Root["Root Bridge (Lowest Bridge ID: Priority 4096 + MAC)"]
    SwA["Switch A (Priority 32768)"]
    SwB["Switch B (Priority 32768)"]
    Root -->|"DP (Forwarding, Cost 0)"| SwA
    Root -->|"DP (Forwarding, Cost 0)"| SwB
    SwA <-->|"SwA: DP (Cost 4) | SwB: Alternate/Blocked"| SwB
```


1. **Root Bridge Election:** Mengalihkan pertukaran **BPDU** (multicast tujuan `01:80:c2:00:00:00`) setiap 2 detik. Setiap saklar mengiklankan **Bridge ID** (`Priority [4 bits, multiple of 4096, default 32768] + Extended System ID / VLAN [12 bits] + MAC [48 bits]`). ID Jembatan Terendah menang.
2. **Peran Pelabuhan & Biaya Jalur:**
   - **Root Port (RP):** Setiap switch non-root memilih port *tunggal* dengan biaya jalur kumulatif terendah ke Root Bridge (misalnya, 10 Gbps = biaya 2, 1 Gbps = biaya 4, 100 Mbps = biaya 19 dalam 802.1t).
   - **Designated Port (DP):** Di setiap segmen jaringan, port dengan biaya terendah ke Root Bridge meneruskan lalu lintas.
   - **Port Alternatif/Diblokir:** Port yang tersisa akan membuang frame pengguna (saat masih mendengarkan BPDU) untuk memutus loop. Jika tautan aktif gagal, RSTP mentransisikan port Alternatif ke Penerusan dalam < 1 detik.
3. **Status Port (802.1D $\to$ 802.1w):** Dinonaktifkan $\to$ Memblokir/Membuang $\to$ Mendengarkan (802.1D saja, 15 dtk) $\to$ Pembelajaran (15 dtk, mengisi tabel MAC tanpa meneruskan) $\to$ Penerusan.

### ARP (IPv4) & NDP (IPv6)

**Masalah:** Aplikasi mengirimkan paket ke `192.0.2.1` (Layer 3), namun Ethernet NIC hanya dapat mengirimkan frame yang dialamatkan ke MAC Tujuan 48-bit (Layer 2).

- **ARP (RFC 826, EtherType `0x0806`):**
  1. Host A memeriksa cache ARP kernelnya; hilang `192.0.2.1`.
  2. Host A menyiarkan **Permintaan ARP** ke `ff:ff:ff:ff:ff:ff`: *"Siapa yang memiliki `192.0.2.1`? Beritahu `192.0.2.10` (`52:54:00:1a:2b:3c`)."* Setiap host di LAN harus menginterupsi CPU-nya untuk memeriksanya.
  3. Hanya `192.0.2.1` yang membalas dengan unicast **ARP Reply**: *"`192.0.2.1` ada di `aa:bb:cc:dd:ee:ff`."*
- **NDP (RFC 4861, ICMPv6 Tipe 133–137):** Menggantikan ARP tanpa siaran L2:
  - **Permintaan Tetangga (NS, Tipe 135):** Dikirim ke alamat **Solicited-Node Multicast** target (`ff02::1:ffXX:XXXX`, mengambil 24 bit terakhir dari alamat IPv6 target, dipetakan ke L2 `33:33:ff:XX:XX:XX`). Filter multicast perangkat keras NIC membuangnya untuk host yang tidak terkait, sehingga menghilangkan badai siaran.
  - **Iklan Tetangga (NA, Tipe 136):** Balasan unicast dengan alamat lapisan tautan target.
  - **Deteksi Alamat Duplikat (DAD):** Sebelum menetapkan alamat IPv6 baru, host mengirimkan NS untuk alamat tentatifnya sendiri dari `::` (tidak ditentukan). Jika NA kembali, alamatnya ditandai `dadfailed`.

---

## 5. Mekanisme Internal

### Jalur Penerimaan/Pengiriman Kernel Linux (L1/L2)
1. **RX Path:** Sinyal optik/listrik $\to$ PHY $\to$ MAC strip pembukaan/SFD, memverifikasi FCS $\to$ Mesin NIC DMA menulis bingkai ke dalam pra-alokasi **RX Ring Buffer** (`sk_buff`) $\to$ NIC meningkatkan IRQ perangkat keras (atau MSI-X) $\to$ **NAPI (API Baru)** menonaktifkan IRQ lebih lanjut dan melakukan polling pada ring di softirq (`NET_RX_SOFTIRQ` / `ksoftirqd`) $\to$ `netif_receive_skb()` memeriksa EtherType $\to$ pengiriman ke `ip_rcv()` (`0x0800`), `arp_rcv()` (`0x0806`), atau `ipv6_rcv()` (`0x86DD`).
2. **ARP / Cache Tetangga (`struct neigh_table`):**
   - Dipertahankan dalam kernel (`arp_tbl` untuk IPv4, `nd_tbl` untuk IPv6).
   - **State Machine:** `INCOMPLETE` (paket masuk dalam antrian sambil menunggu balasan ARP/NDP) $\to$ `REACHABLE` (dikonfirmasi dalam `base_reachable_time_ms`, default 30 detik) $\to$ `STALE` (timer habis; masih dapat digunakan, memicu `DELAY` pada TX berikutnya) $\to$ `DELAY` (masa tenggang 5 detik untuk konfirmasi lapisan atas seperti TCP ACK) $\to$ `PROBE` (tetangga aktif probe unicast) $\to$ `FAILED` (mengembalikan `ICMP Host Unreachable` secara lokal).
   - Entri `PERMANENT` tidak pernah kedaluwarsa (ditambahkan secara manual melalui `ip neigh add ... nud permanent`).

### MTU, Fragmentasi, dan Penemuan MTU Jalur (PMTUD)

**Matematika MTU Ethernet:**
- Batas muatan Ethernet standar = **1500 byte** (MTU).
- Header IPv4 (tidak ada opsi) = **20 byte**. Header ICMP Echo = **8 byte**.
- Oleh karena itu, payload `ping` maksimum yang tidak terfragmentasi = $1500 - 20 - 8 = \mathbf{1472\text{ bytes}}$.
- Untuk IPv6 (header tetap 40-byte + header ICMPv6 8-byte): $1500 - 40 - 8 = \mathbf{1452\text{ bytes}}$.

**Mekanisme PMTUD (RFC 1191 IPv4 / RFC 8201 IPv6):**
1. Pengirim menyetel bit **DF (Jangan Fragment)** di IPv4 (router IPv6 *tidak pernah* terfragmentasi).
2. Jika MTU jalan keluar router perantara lebih kecil dari paket (misalnya, terowongan VPN 1300-byte), router akan membuang paket tersebut dan mengembalikan **ICMP Type 3 Code 4 (Fragmentation Needed)** (IPv4) atau **ICMPv6 Type 2 (Packet Too Big)** (IPv6) berisi `Next-Hop MTU = 1300`.
3. Pengirim memperbarui Path MTU yang di-cache untuk tujuan tersebut dan mengirimkan kembali paket yang lebih kecil.
4. **Mode Kegagalan (Lubang Hitam PMTUD):** Jika firewall yang salah dikonfigurasi menghapus ICMP Tipe 3 Kode 4 / ICMPv6 Tipe 2, paket kecil (jabat tangan SSH, TCP `SYN`) berhasil, sementara transfer data massal (segmen TCP 1460 byte) terhenti tanpa batas waktu.

---

## 6. Ketergantungan

| Ketergantungan | Komponen | Mengapa Diperlukan |
| :--- | :--- | :--- |
| **Driver Kernel** | Driver NIC (`e1000e`, `ixgbe`, `virtio_net`, `mlx5_core`) | Berinteraksi dengan register PCIe/MMIO dan buffer cincin DMA |
| **Subsistem Kernel** | `net/core`, `net/ethernet`, `net/ipv4/arp.c`, `net/ipv6/ndisc.c` | Mengimplementasikan `sk_buff`, NAPI, pengiriman EtherType, tabel tetangga |
| **Firmware** | `linux-firmware` (misalnya, `/lib/firmware/intel/`, `mellanox/`) | Mikrokode diperlukan oleh NIC/PHY fisik selama inisialisasi |
| **Alat Ruang Pengguna** | `iproute2` (`ip`), `ethtool`, `arping`, `ndisc6` | Konfigurasi Netlink dari tautan/tetangga dan diagnostik PHY/ioctl |
| **Kemampuan** | `CAP_NET_ADMIN` (atau UID 0) | Memodifikasi status tautan (`UP/DOWN`), MTU, MAC, atau cache tetangga |

---

## 7. Antarmuka Baris Perintah

### Referensi Cepat (Ringkasan 13 Dimensi)

#### Alat 1: `ip link` / `ip neigh` (`iproute2`)
1. **Identitas biner:** `/usr/sbin/ip`, paket `iproute2`.
2. **Tujuan:** Pengganti berbasis Netlink untuk `ifconfig`/`arp` yang tidak digunakan lagi untuk mengelola antarmuka L2, MTU, MAC, dan cache ARP/NDP.
3. **Sintaks:** `ip [OPTIONS] { link | neigh } { show | set | add | del | flush } [ARGS]`.
4. **Opsi:** `-s`/`-s -s` (statistik), `-j`/`-p` (JSON/cantik), `-br` (singkat), `-4`/`-6` (filter keluarga).
5. **Input:** Argumen CLI atau file batch (`ip -b <file>`).
6. **Output:** Teks yang dapat dibaca manusia atau JSON ke `stdout`; Kesalahan Netlink ke `stderr`.
7. **Efek samping:** Mutasi status kernel sementara (hilang saat reboot).
8. **Izin:** `show` tidak memiliki hak istimewa; `set`/`add`/`del`/`flush` memerlukan `CAP_NET_ADMIN`.
9. **Kode keluar:** `0` sukses; Kesalahan sintaksis `1`; Kesalahan kernel/Netlink `2`.
10. **Verifikasi:** `ip -s -s link show dev <if>`, `ip neigh show dev <if>`.
11. **Diagnosis kesalahan:** `Cannot find device` (centang `ip -br link`); `RTNETLINK answers: Invalid argument` (MTU > driver maks atau MAC tidak valid).
12. **Penemuan:** `ip link help`, `man 8 ip-link`, `man 8 ip-neighbour`.
13. **Catatan Distro:** Semantik `iproute2` identik pada Debian 12 / Ubuntu 24.04 dan RHEL 8/9.

#### Alat 2: `ethtool`
1. **Identitas biner:** `/usr/sbin/ethtool`, paket `ethtool`.
2. **Tujuan:** Memeriksa/mengonfigurasi L1 PHY (kecepatan, dupleks, autoneg, SFP DOM) dan pembongkaran/dering NIC.
3. **Sintaks:** `ethtool [FLAGS] DEVNAME` atau `ethtool <-s|-k|-K|-g|-G|-m|-S|-i> DEVNAME [ARGS]`.
4. **Opsi:** `-S` (statistik driver), `-k`/`-K` (offload), `-g`/`-G` (ukuran dering), `-m` (SFP EEPROM/DOM), `-i` (driver/firmware), `-s` (kecepatan/dupleks).
5. **Input:** Argumen CLI + nama perangkat melalui `ethtool` Netlink/ioctl.
6. **Output:** Teks diagnostik nilai kunci ke `stdout`; `stderr` untuk operasi NIC virtual yang tidak didukung.
7. **Efek samping:** Perubahan register NIC sementara; memaksa kecepatan/dupleks berisiko ketidakcocokan dupleks.
8. **Izin:** Kueri dasar tidak memiliki hak istimewa; `-m`, `-s`, `-K`, `-G` memerlukan `CAP_NET_ADMIN`.
9. **Kode keluar:** `0` sukses; bukan nol (`1`, `75`, `95`) pada kesalahan/operasi tidak didukung.
10. **Verifikasi:** `ethtool <dev>` (`Link detected: yes`, `Duplex: Full`).
11. **Diagnosis kesalahan:** `Link detected: no` (kabel/SFP/port sakelar); `Operation not supported` (diharapkan pada `veth`/`virtio`).
12. **Penemuan:** `ethtool --help`, `man 8 ethtool`.
13. **Catatan Distro:** Kernel 5.6+ menggunakan Netlink (`ETHTOOL_MSG_*`) di Debian 12 dan RHEL 9.

---

### Pedagogi Perintah 10 Bagian Lengkap: `ip link`

#### A. Masalah & Motivasi
`ifconfig` lama menggunakan panggilan `ioctl` yang tidak dapat mewakili konsep jaringan Linux modern (beberapa IP per antarmuka, namespace, `veth`, VLAN, VRF, atau penghitung penurunan perangkat keras terperinci) dan nama antarmuka panjang yang terpotong. `ip link` berkomunikasi langsung dengan kernel melalui soket **RTNETLINK** untuk memeriksa dan memutasikan objek tautan Lapisan 2 secara atom.

#### B. Identitas Perintah
- **Biner:** `/usr/sbin/ip` (dihubungkan dengan `/sbin/ip`)
- **Paket:** `iproute2` (Debian/Ubuntu), `iproute` (RHEL/Rocky)
- **Subsistem:** `RTNETLINK` (`NETLINK_ROUTE`)

#### C. Tata Bahasa Sintaksis

```text
ip [ -br | -s | -j | -p | -n NETNS ] link { show [ dev DEV ] | set dev DEV { up | down | mtu MTU | address LLADDR | master MASTER | nomaster } | add [ link DEV ] name NAME type TYPE [ TYPE_ARGS ] | del dev DEV }
```


#### D. Penjelasan Token demi Token dari Perintah Nyata
Perintah:

```bash
sudo ip -s -s -br link show dev enp1s0
```

- `sudo`: Meningkatkan hak istimewa (opsional untuk `show`, wajib untuk `set`/`add`/`del`).
- `ip`: Memanggil biner multi-panggilan `iproute2`.
- `-s -s`: Opsi global diulang dua kali—meminta statistik Lapisan 2 yang diperluas termasuk kesalahan RX `crc`, `frame`, `fifo`, `missed`, dan kesalahan TX `aborted`, `carrier`.
- `-br`: Mode keluaran tabel singkat (1 baris per antarmuka: Nama, Negara Bagian, MAC, Bendera).
- `link`: Memilih keluarga objek tautan Lapisan 2 (`RTM_GETLINK`).
- `show`: Perintah tambahan untuk melakukan kueri, bukan bermutasi.
- `dev enp1s0`: Menyaring output ke antarmuka tunggal `enp1s0`.

#### E. Analisis Keputusan Rekayasa
- **Mengapa `-br` vs default?** `ip link` default menghasilkan 4+ baris per antarmuka, membuat server dengan 32 antarmuka/kontainer tidak dapat dibaca. `-br` memberikan gambaran operasional instan.
- **Mengapa `ip link set dev eth0 mtu 9000` alih-alih mengedit Netplan terlebih dahulu?** Pengujian runtime langsung (`ip link`) memungkinkan Anda memvalidasi dukungan switch sebelum melakukan konfigurasi persisten.
- **Keamanan:** Mengubah `mtu` atau `address` pada antarmuka SSH langsung dapat menyetel ulang operator sebentar atau menghentikan sesi; uji pada konsol out-of-band atau antarmuka sekunder terlebih dahulu.

#### F. Semantik Input/Output
- **Pembedaan bendera:** `<BROADCAST,MULTICAST,UP,LOWER_UP>`:
  - `UP` = Status administratif (kernel/admin mengaktifkan antarmuka).
  - `LOWER_UP` = Keadaan pembawa fisik (tautan L1 aktif secara elektrik/optik).
  - `NO-CARRIER` = Admin `UP`, tetapi kabel L1/SFP/port switch mati!
- **Input batch:** `ip -b commands.txt` mengeksekusi urutan atom dari sebuah file.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
$ ip -br link show
lo               UNKNOWN        00:00:00:00:00:00 <LOOPBACK,UP,LOWER_UP>
enp1s0           UP             52:54:00:1a:2b:3c <BROADCAST,MULTICAST,UP,LOWER_UP>

$ ip -s link show dev enp1s0
2: enp1s0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 qdisc fq_codel state UP mode DEFAULT group default qlen 1000
    link/ether 52:54:00:1a:2b:3c brd ff:ff:ff:ff:ff:ff
    RX:  bytes packets errors dropped  missed   mcast
       1048576    1200      0       0       0       0
    TX:  bytes packets errors dropped carrier collsns
        524288     900      0       0       0       0
```


#### H. Variasi & Contoh Kontra
- **Membawa antarmuka ke atas/bawah:** `sudo ip link set dev enp1s0 up`
- **Mengganti MAC Address (harus unicast `I/G=0`):** `sudo ip link set dev enp1s0 address 52:54:00:aa:bb:cc`
- **Contoh tandingan (MAC tidak valid):** Pengaturan `address 53:54:00:aa:bb:cc` (`0x53` memiliki LSB `1` = multicast!) gagal dengan `RTNETLINK answers: Cannot assign requested address`.

#### I. Verifikasi & Pemecahan Masalah
- Verifikasi keluaran otomatisasi JSON: `ip -j link show dev enp1s0 | jq '.[0].operstate'`
- Jika `state DOWN` dan `NO-CARRIER` : periksa kabel fisik/SFP, lalu jalankan `ethtool enp1s0`.

#### J. Penemuan & Transfer
- `ip link help` mencantumkan semua jenis tautan virtual yang didukung (`veth`, `bridge`, `vlan`, `wireguard`, `vxlan`, `dummy`, `bond`).
- `man 8 ip-link` mendokumentasikan setiap atribut Netlink.

---

### Pedagogi Perintah 10 Bagian Lengkap: `ethtool`

#### A. Masalah & Motivasi
`ip link` beroperasi pada Layer 2 dan hanya melihat apakah `LOWER_UP` benar atau salah. Ia tidak dapat memberi tahu Anda *mengapa* suatu tautan lambat (100 Mbps Half-Duplex dan bukan 10 Gbps Full-Duplex), apakah transceiver SFP optik terlalu panas atau menerima cahaya lemah `-25 dBm`, atau apakah buffer cincin NIC RX meluap karena deskriptor tidak mencukupi. `ethtool` menanyakan dan menyetel driver perangkat keras L1 PHY dan NIC secara langsung.

#### B. Identitas Perintah
- **Biner:** `/usr/sbin/ethtool`
- **Paket:** `ethtool` (Debian/Ubuntu dan RHEL)
- **Subsistem:** `ethtool` Generic Netlink (`ETHTOOL_MSG_*`) / `SIOCETHTOOL` ioctl

#### C. Tata Bahasa Sintaksis

```text
ethtool [ -i | -S | -k | -g | -m | -P ] DEVNAME
ethtool -s DEVNAME [ speed N ] [ duplex half|full ] [ autoneg on|off ]
ethtool -K DEVNAME FEATURE on|off ...
ethtool -G DEVNAME [ rx N ] [ tx N ]
```


#### D. Penjelasan Token demi Token dari Perintah Nyata
Perintah:

```bash
sudo ethtool -G enp1s0 rx 4096 tx 4096
```

- `sudo`: Realokasi buffer cincin memerlukan `CAP_NET_ADMIN`.
- `ethtool`: Memanggil utilitas kontrol NIC/PHY.
- `-G`: Mode modifikasi parameter dering (huruf kecil `-g` menanyakan arus vs. maksimum perangkat keras).
- `enp1s0`: Nama perangkat NIC target.
- `rx 4096`: Mengatur cincin deskriptor RX DMA ke 4096 paket (menyerap ledakan mikro sebelum `rx_missed_errors` terjadi).
- `tx 4096`: Mengatur cincin deskriptor TX DMA menjadi 4096 paket.

#### E. Analisis Keputusan Rekayasa
- **Negosiasi otomatis vs. Kecepatan/Dupleks yang Dipaksakan:** Untuk `1000BASE-T` (1 GbE) dan yang lebih cepat, **negosiasi otomatis wajib dilakukan** oleh IEEE 802.3. Menonaktifkan `autoneg` di satu sisi akan menyebabkan sisi lainnya kembali ke `Half-Duplex` (deteksi paralel), sehingga menimbulkan bencana **ketidakcocokan dupleks** (tabrakan terlambat, throughput <1%). Hanya nonaktifkan `autoneg` jika kedua ujungnya secara eksplisit dipaksakan secara identik pada perangkat keras 100M lama.
- **Pengorbanan Ukuran Dering:** Dering yang lebih besar (`4096`) mencegah penurunan paket selama lonjakan perangkat lunak CPU, namun meningkatkan latensi antrian dalam kasus terburuk (bufferbloat). Selalu jalankan `ethtool -g <dev>` terlebih dahulu untuk melihat perangkat keras `Pre-set maximums`.

#### F. Semantik Input/Output
- `ethtool <dev>` mencetak `Supported link modes`, `Advertised link modes`, `Speed`, `Duplex`, `Auto-negotiation`, dan `Link detected: yes|no`.
- `ethtool -m <dev>` menerjemahkan kode SFF-8472 / QSFP DOM EEPROM: Arus bias laser, daya Tx (`mW` / `dBm`), daya optik Rx (`dBm`), dan suhu modul (`C`).

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
$ ethtool enp1s0
Settings for enp1s0:
        Supported ports: [ TP ]
        Supported link modes:   1000baseT/Full 10000baseT/Full
        Supports auto-negotiation: Yes
        Speed: 10000Mb/s
        Duplex: Full
        Auto-negotiation: on
        Link detected: yes
```


#### H. Variasi & Contoh Kontra
- **Memeriksa kerusakan perangkat keras:** `ethtool -S enp1s0 | grep -E 'err|drop|miss|crc'`
- **Memeriksa offload:** `ethtool -k enp1s0` (menunjukkan `tcp-segmentation-offload: on`, `generic-receive-offload: on`).
- **Counterexample (Virtual NIC):** Menjalankan `sudo ethtool -m veth0` gagal dengan `Cannot get module EEPROM information: Operation not supported` karena antarmuka virtual tidak memiliki transceiver SFP fisik.

#### I. Verifikasi & Pemecahan Masalah
- Setelah mengubah ukuran dering (`-G`), verifikasi dengan `ethtool -g enp1s0` di bawah `Current hardware settings` dan pantau `ethtool -S enp1s0` untuk mengonfirmasi bahwa `rx_missed_errors` berhenti bertambah.

#### J. Penemuan & Transfer
- `man 8 ethtool` untuk semua bendera; `/sys/class/net/<dev>/statistics/` memperlihatkan penghitung standar tanpa `ethtool`.

---

## 8. Bahasa Konfigurasi

Pengaturan L1/L2 persisten (MTU, alamat MAC, kecepatan/dupleks) dikonfigurasi melalui manajer jaringan distribusi, bukan perintah mentah `ip`/`ethtool`.

### 1. Debian `ifupdown` (`/etc/network/interfaces`) — Karakter & Level Semantik

```text
# /etc/network/interfaces — Primary interface configuration
auto enp1s0
iface enp1s0 inet static
    address 192.0.2.10/24
    gateway 192.0.2.1
    mtu 9000
    hwaddress ether 52:54:00:1a:2b:3c
```

- **Aturan leksikal tingkat karakter:**
  - `#`: Karakter komentar (harus berada di awal baris; komentar sebaris setelah arahan *tidak* didukung secara andal).
  - Spasi / lekukan: Spasi/tab di depan sebelum `address`, `mtu`, dll., bersifat konvensional agar mudah dibaca di dalam bait `iface`, meskipun `ifupdown` mem-parsing kata kunci baris demi baris.
  - `auto <if>`: Menghadirkan antarmuka saat boot selama `networking.service` mulai (memblokir boot jika antarmuka tidak ada). Alternatif: `allow-hotplug <if>` (dipicu secara asinkron oleh `udev` saat perangkat keras muncul).
  - `iface <name> <family> <method>`: Mendeklarasikan bait (`inet` = IPv4, `inet6` = IPv6; `static`, `dhcp`, `manual`).
  - `hwaddress ether <MAC>`: MAC hex 6 byte yang dipisahkan titik dua diteruskan ke `ip link set address`.
- **Perilaku semantik:** `ifup` berjalan secara berurutan per antarmuka. Kesalahan sintaksis di `enp1s0` membatalkan `enp1s0` tanpa harus menggagalkan `lo` atau `enp2s0`. `source /etc/network/interfaces.d/*` menyertakan file drop-in.

### 2. Ubuntu `Netplan` (`/etc/netplan/*.yaml`) — Karakter & Level Semantik

```yaml
# /etc/netplan/01-netcfg.yaml (mode 0600 recommended)
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      mtu: 9000
      macaddress: "52:54:00:1a:2b:3c"
      dhcp4: true
```

- **Aturan leksikal tingkat karakter:**
  - **lekukan 2 spasi** (YAML **melarang tab** `\t` untuk lekukan—satu tab menyebabkan `Invalid YAML` dan gagal ditutup!).
  - `:` diikuti dengan spasi yang memisahkan kunci pemetaan dari nilai (`mtu: 9000`).
  - Kutipan (`"..."`): Wajib di sekitar `macaddress` atau alamat IPv6 yang mengandung titik dua (`"2001:db8::1/64"`) jika ambiguitas dengan pemetaan YAML dapat terjadi.
  - `#`: Karakter komentar di mana saja setelah spasi.
  - **Tipe Data Ketat:** `mtu: 9000` adalah bilangan bulat; `dhcp4: true` adalah boolean (`true`/`false`, bukan `"yes"`).
- **Perilaku semantik:** `netplan generate` mengkompilasi semua file `/etc/netplan/*.yaml` dalam **urutan leksikografis** (`01-*.yaml` digabungkan dengan `99-*.yaml`, kunci yang lebih baru menggantikan kunci yang lebih lama) menjadi `/run/systemd/network/*.network` (saat `renderer: networkd`) atau `/run/NetworkManager/system-connections/` (saat `renderer: NetworkManager`). Validasi melalui `sudo netplan try` menerapkan konfigurasi dan **secara otomatis kembali setelah 120 detik** jika Anda kehilangan SSH dan gagal menekan Enter!

### Perbandingan Formal Bahasa Konfigurasi Antarmuka Linux
| Fitur | Debian `ifupdown` (`/etc/network/interfaces`) | Ubuntu `Netplan` (`/etc/netplan/*.yaml`) | RHEL `NetworkManager` (`/etc/NetworkManager/system-connections/*.nmconnection`) |
| :--- | :--- | :--- | :--- |
| **Parser & Muat Ulang** | `ifup`/`ifdown` (`ifreload` jika `ifupdown2`) | `netplan generate` $\to$ `systemd-networkd` / `NM` | Daemon `NetworkManager` (`nmcli con reload`) |
| **Sintaks** | Bait berorientasi baris, komentar baris `#` | YAML ketat (hanya spasi, komentar `: `, `#`) | File kunci INI (komentar `[section]`, `key=value`, `#`) |
| **Diutamakan** | File utama + `source /etc/network/interfaces.d/*` | Penggabungan leksikografis di `/etc/netplan/*.yaml` | Kemenangan `autoconnect-priority` tertinggi per perangkat |
| **Validasi** | `ifup --no-act` | `netplan try` (pengembalian otomatis 120 detik) / `netplan generate` | `nmcli connection verify` |
| **Perilaku Kesalahan** | Gagal per antarmuka; sebagian mungkin | Gagal mengurai seluruh YAML pada kesalahan sintaksis (gagal-ditutup) | Menolak file kunci yang dapat dibaca dunia (`mode != 0600`) |

---

## 9. Instalasi dan Implementasi

### Penerapan Manual & Perbandingan Distro
1.**Debian / Ubuntu:**
   - Alat inti: `sudo apt update && sudo apt install -y iproute2 ethtool arping ndisc6`
   - Konfigurasi persisten: `/etc/netplan/01-netcfg.yaml` (Ubuntu) atau `/etc/network/interfaces` (Debian). Izin: `sudo chmod 600 /etc/netplan/*.yaml` (`root:root`).
   - Terapkan: `sudo netplan try` (Ubuntu) atau `sudo systemctl restart networking` (Debian).
2.**RHEL / Rocky / AlmaLinux:**
   - Alat inti: `sudo dnf install -y iproute ethtool iputils`
   - Konfigurasi persisten: `sudo nmcli connection modify "System enp1s0" 802-3-ethernet.mtu 9000` $\to$ menulis `/etc/NetworkManager/system-connections/System enp1s0.nmconnection` (`root:root`, `0600`).
   - Terapkan: `sudo nmcli connection up "System enp1s0"`.

---

## 10. Verifikasi dan Validasi

| Periksa | Perintah | Output Sehat (Kriteria Validasi) | Indikator Kegagalan |
| :--- | :--- | :--- | :--- |
| **Admin & Negara Operator** | `ip -br link show dev enp1s0` | `enp1s0 UP 52:54:00:1a:2b:3c <BROADCAST,MULTICAST,UP,LOWER_UP>` | `NO-CARRIER` (L1 turun) atau `DOWN` (admin turun) |
| **Kecepatan & Dupleks** | `ethtool enp1s0` | `Speed: 1000Mb/s`, `Duplex: Full`, `Link detected: yes` | `Speed: 100Mb/s`, `Duplex: Half`, `Link detected: no` |
| **Penghitung Kesalahan L2** | `ip -s -s link show dev enp1s0` | `errors 0`, `dropped 0`, `crc 0`, `frame 0` | Meningkatkan `crc`/`frame` (kabel/SFP/dupleks buruk) |
| **Tembolok ARP / NDP** | `ip neigh show dev enp1s0` | `192.0.2.1 lladdr aa:bb:cc:dd:ee:ff REACHABLE` | `INCOMPLETE` atau `FAILED` (tidak ada balasan L2) |
| **Jalur Pemeriksaan MTU** | `ping -M do -s 1472 -c 3 192.0.2.1` | 3 balasan (1472 + 20 IP + 8 ICMP = 1500 B) | `Message too long` atau kerugian 100% dengan `-M do` |

---

## 11. Pemecahan masalah

### Metode Diagnostik Rekayasa Terstruktur 10 Langkah (Fokus L1/L2)
1. **Tentukan Gejalanya:** Pisahkan apakah kegagalan memengaruhi semua lalu lintas, hanya paket besar, atau tetangga L2 tertentu.
2. **Periksa Status Admin:** `ip link show` — verifikasi tanda `UP` disetel (`ip link set dev <if> up` jika tidak ada).
3. **Periksa Operator Fisik:** Cari `LOWER_UP` di `ip link` dan `Link detected: yes` di `ethtool`.
4. **Periksa Kesehatan Optik/Listrik:** `ethtool -m <if>` (periksa daya Rx terhadap sensitivitas transceiver, biasanya `-14 dBm` hingga `0 dBm`).
5. **Periksa Kecepatan/Negosiasi Dupleks:** Pastikan kedua belah pihak menggunakan `Auto-negotiation: on`, atau keduanya cocok secara manual. Half-duplex di satu sisi + full-duplex di sisi lain menyebabkan tabrakan yang terlambat dan keruntuhan throughput yang parah.
6. **Periksa Penghitung Kesalahan L2:** `ethtool -S <if>` dan `ip -s -s link` — cari `rx_crc_errors`, `rx_fcs_errors`, `rx_missed_errors` (ring buffer overflow).
7. **Verifikasi Resolusi Tetangga (ARP/NDP):** `ip neigh show` — jika `INCOMPLETE`/`FAILED`, jalankan `tcpdump -n -e -i <if> arp or icmp6` untuk melihat apakah permintaan keluar dan balasan kembali.
8. **Periksa L2 Loops / MAC Flapping:** Kecepatan paket RX yang melonjak dengan cepat, CPU yang tinggi, dan frame duplikat menunjukkan adanya switching loop (verifikasi status root/port STP pada switch).
9. **Verifikasi MTU & PMTUD:** Uji `ping -M do -s 1472` (IPv4) atau `ping -6 -M do -s 1452` (IPv6). Jika ping kecil berhasil dan ping 1500 byte gagal, periksa MTU terowongan/VLAN perantara atau ICMP yang diblokir.
10. **Isolasi & Remediasi:** Tukar kabel patch/SFP, perbaiki dupleks/MTU/STP, dan verifikasi ulang penghitung tetap datar.

---

## 12. Keamanan

- **ARP Spoofing / Cache Poisoning:** Karena ARP tidak memiliki kewarganegaraan, host mana pun di LAN dapat mengirimkan balasan ARP gratis yang tidak diminta dan mengaku memiliki IP gateway. Mitigasi: **Inspeksi ARP Dinamis (DAI)** + **DHCP Snooping** pada sakelar terkelola; entri ARP statis (`nud permanent`) untuk tautan titik-ke-titik yang penting.
- **NDP Spoofing & Rogue RA:** Serangan IPv6 yang setara di mana host jahat mengirimkan Iklan Router palsu. Mitigasi: **RA Guard (RFC 6105)** dan **SEND (RFC 3971)** / SAVI pada sakelar.
- **MAC Flooding (CAM Table Overflow):** Penyerang membanjiri MAC sumber acak untuk meluapkan tabel CAM switch, sehingga memaksa switch untuk gagal membuka dan menjadi banjir seperti hub. Mitigasi: **Keamanan Port** (MAC maks per port).
- **Manipulasi STP:** Penyerang menyuntikkan BPDU superior (`Priority 0`) untuk menjadi Root Bridge dan mencegat lalu lintas. Mitigasi: **BPDU Guard** pada port akses dan **Root Guard** pada link distribusi.

---

## 13. Rekayasa Lanjutan

- **Jumbo Frames (MTU 9000):** Mengurangi overhead interupsi CPU per paket dan rasio header-to-payload untuk penyimpanan (iSCSI, NFS, Ceph) dan lalu lintas pusat data timur-barat. **Aturan Penting:** Setiap perangkat L2 (NIC, switch, LAG) di domain siaran harus dikonfigurasi dengan MTU yang *sama persis* (misalnya, 9000 atau 9216 pada switch untuk mengakomodasi header 802.1Q/VXLAN); MTU yang tidak cocok menyebabkan penurunan bingkai senyap.
- **Pembongkaran NIC & Penyetelan Dering:**
  - **TSO/GSO (TCP/Generic Segmentation Offload)** dan **GRO (Generic Accept Offload)** mengelompokkan beberapa segmen 1500-byte ke dalam paket super 64 KB di kernel/NIC, sehingga meningkatkan throughput secara drastis.
  - **RSS (Receive Side Scaling)** melakukan hashing pada 4 tupel di beberapa antrean RX/inti CPU untuk menghindari kemacetan inti tunggal `ksoftirqd`.
  - Meningkatkan ukuran cincin (`ethtool -G eth0 rx 4096 tx 4096`) menyerap ledakan mikro dengan mengorbankan sedikit latensi bufferbloat.
- **Penjepitan MSS TCP:** Saat PMTUD rusak di Internet, router edge menjepit opsi TCP **MSS (Ukuran Segmen Maksimum)** dalam paket `SYN` (`MSS = MTU - 40` untuk IPv4, `MTU - 60` untuk IPv6) melalui `nftables` (`tcp option maxseg size set rt mtu`).

---

## 14. Laboratorium Praktek: L2 Switching, ARP/NDP, dan PMTUD Blackhole Injection

1. **Tujuan Pembelajaran:** Membangun topologi L2/L3 terisolasi menggunakan namespace jaringan Linux dan pasangan `veth`, mengamati resolusi ARP/NDP, dan mendiagnosis lubang hitam MTU/PMTUD yang disengaja.
2. **Pengetahuan yang Diperlukan:** Dasar-dasar namespace Linux, `ip link`, `ip addr`, `ping`.
3. **Lingkungan yang Diperlukan:** Semua host Linux (kernel $\ge 5.4$) dengan `iproute2`, `tcpdump`, `nftables` (atau `iptables`), dan `sudo`.
4. **Topologi:**
   ```
   [ns-host1 (veth1: 10.0.1.10/24)] <--- MTU 1500 ---> [ns-rtr (r-eth1: 10.0.1.1/24 | r-eth2: 10.0.2.1/24)] <--- MTU 1300 ---> [ns-host2 (veth2: 10.0.2.20/24)]
   ```
5. **Rencana Pengalamatan:**
   -`ns-host1`: `10.0.1.10/24`, GW `10.0.1.1`
   -`ns-rtr`: `10.0.1.1/24` (MTU 1500), `10.0.2.1/24` (MTU 1300)
   -`ns-host2`: `10.0.2.20/24`, GW `10.0.2.1` (MTU 1300)
6. **Kondisi Awal:** Bersihkan host tanpa namespace yang bertentangan (`ns-host1`, `ns-rtr`, `ns-host2`).
7. **Tugas:**
   ``` pesta
   sudo ip netns tambahkan ns-host1
   sudo ip netns tambahkan ns-rtr
   sudo ip netns tambahkan ns-host2

   sudo ip link tambahkan veth1 ketik nama rekan veth r-eth1
   sudo ip link tambahkan veth2 ketik nama rekan veth r-eth2

   sudo ip link set veth1 netns ns-host1
   sudo ip link set r-eth1 netns ns-rtr
   sudo ip link set r-eth2 netns ns-rtr
   sudo ip link set veth2 netns ns-host2

   sudo ip netns exec ns-host1 ip addr tambahkan 10.0.1.10/24 dev veth1
   sudo ip netns exec ns-host1 tautan ip atur veth1 ke atas
   sudo ip netns exec ns-host1 rute ip tambahkan default melalui 10.0.1.1

   sudo ip netns exec ns-rtr ip addr tambahkan 10.0.1.1/24 dev r-eth1
   sudo ip netns exec ns-rtr ip addr tambahkan 10.0.2.1/24 dev r-eth2
   sudo ip netns exec ns-rtr ip link atur r-eth1 up
   sudo ip netns exec ns-rtr ip link set r-eth2 mtu 1300 ke atas
   sudo ip netns exec ns-rtr sysctl -w net.ipv4.ip_forward=1

sudo ip netns exec ns-host2 ip addr tambahkan 10.0.2.20/24 dev veth2
   sudo ip netns exec ns-host2 ip link set veth2 mtu 1300 ke atas
   sudo ip netns exec ns-host2 rute ip tambahkan default melalui 10.0.2.1
   ```
8. **Perilaku yang Diharapkan:**
   - Ping normal (`ping -c 2 10.0.2.20`) berhasil.
   - `ip netns exec ns-host1 ip neigh` menunjukkan `10.0.1.1` `REACHABLE`.
   - `ping -M do -s 1400 10.0.2.20` memicu `Frag needed and DF set (mtu = 1300)` dari `10.0.1.1`.
9. **Perintah Verifikasi:**
   ``` pesta
   sudo ip netns exec ns-host1 ping -c 2 -M lakukan -s 1400 10.0.2.20
   sudo ip netns exec ns-host1 ip neigh show
   ```
10. **Skenario Kegagalan (Injeksi Kesalahan — Lubang Hitam PMTUD):**
    Blokir ICMP di `ns-rtr` sehingga `Frag needed` tidak pernah mencapai `ns-host1`:
    ``` pesta
    sudo ip netns exec ns-rtr nft tambahkan tabel filter inet
    sudo ip netns exec ns-rtr nft tambahkan rantai inet filter output '{ ketik prioritas output kait filter 0; }'
    sudo ip netns exec ns-rtr nft tambahkan aturan inet filter output tipe icmp tujuan-tidak dapat dijangkau drop
    ```
    Sekarang jalankan `sudo ip netns exec ns-host1 ping -c 3 -M do -s 1400 10.0.2.20`. Perhatikan 100% paket hilang dengan **tidak ada pesan kesalahan** (silent blackhole), sedangkan `-s 1000` masih berhasil!
11. **Panduan Mengatasi Masalah Sistematis:**
    - Tangkap pada `ns-rtr` (`r-eth1`) dengan `tcpdump -ni r-eth1`: amati paket 1428 byte yang tiba dengan set `DF`, dan tidak ada balasan yang keluar dari `r-eth2`.
    - Periksa `nft list ruleset` di dalam `ns-rtr` untuk mengidentifikasi paket ICMP `destination-unreachable` yang dijatuhkan.
12. **Pembersihan dan Pemulihan:**
    ``` pesta
    sudo ip netns del ns-host1
    sudo ip netns del ns-rtr
    sudo ip netns del ns-host2
    ```
13. **Eksperimen Lebih Lanjut:** Ulangi menggunakan IPv6 (`fc00:1::/64`, `fc00:2::/64`) dan amati `ICMPv6 Packet Too Big` dan `ip -6 neigh` Solicited-Node Multicast.

---

## 15. Penilaian

| Tingkat | Perintah Evaluasi |
| :--- | :--- |
| **Level 1 (Ingat)** | Identifikasi offset byte dan ukuran MAC Tujuan, MAC Sumber, EtherType, dan FCS dalam bingkai Ethernet II. |
| **Level 2 (Pemahaman)** | Jelaskan mengapa switch Ethernet memerlukan STP pada topologi redundan, sedangkan router IP tidak mengalami loop L3 tak terbatas. |
| **Tingkat 3 (Aplikasi)** | Menggunakan `ip link` dan `ethtool`, diagnosis server yang melaporkan kehilangan paket terputus-putus dan throughput yang lambat pada `enp3s0`. |
| **Level 4 (Analisis)** | Mengingat tangkapan `tcpdump` yang menunjukkan TCP `SYN` berhasil tetapi respons `HTTP GET` terhenti setelah segmen 1460 byte, isolasi kegagalan PMTUD dan buktikan secara eksperimental. |
| **Level 5 (Arsitektur)** | Rancang batas rak atas L2/L3 dengan dua rumah dengan Jumbo Frames (MTU 9000), penempatan root RSTP, dan DAI/BPDU Guard, yang mendokumentasikan mode kegagalan selama failover link. |

---

## 16. Referensi

- **RFC 826:** *Protokol Resolusi Alamat Ethernet (ARP)* (1982)
- **RFC 1122:** *Persyaratan untuk Host Internet — Lapisan Komunikasi* (1989)
- **RFC 1191:** *Jalur Penemuan MTU* (1990)
- **RFC 4861:** *Neighbor Discovery untuk IP versi 6 (IPv6)* (2007)
- **RFC 8201:** *Jalur MTU Discovery untuk IP versi 6* (2017)
- **IEEE 802.3:** *Standar IEEE untuk Ethernet*
- **IEEE 802.1D / 802.1w:** *Jembatan Kontrol Akses Media (MAC) / Protokol Pohon Rentang Cepat*
- **Halaman manual Linux:** `ip-link(8)`, `ip-neighbour(8)`, `ethtool(8)`, `arp(7)`
- **Dokumentasi Kernel Linux:** `Documentation/networking/netdevices.rst`, `Documentation/networking/scaling.rst`
