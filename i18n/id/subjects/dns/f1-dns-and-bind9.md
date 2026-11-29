---
i18n:
  source: subjects/dns/f1-dns-and-bind9.md
  source_hash: 4b4271b556a4
  status: translated
---

# F1: Sistem Nama Domain (DNS) dan BIND9

**Domain:** F — DNS, DHCP, Sinkronisasi Waktu, Kriptografi & PKI  
**Status:** Selesai  
**Prasyarat:** Pengalamatan jaringan (IPv4/IPv6), transport UDP/TCP, manajemen layanan systemd, firewall Linux dasar (`nftables`).

---

## 1. Pendahuluan dan Definisi Masalah

### Apa itu DNS
**Sistem Nama Domain (DNS)** adalah basis data nilai kunci yang hierarkis, terdistribusi, dan pada akhirnya konsisten yang memetakan nama domain yang dapat dibaca manusia (seperti `db01.prod.example.com`) ke pengidentifikasi jaringan yang dapat dirutekan mesin (alamat IPv4/IPv6) dan metadata layanan (penukar email, titik akhir layanan, kunci kriptografi, dan catatan kebijakan).

### Masalah yang Dipecahkan
Jaringan IP merutekan paket menggunakan alamat numerik dengan panjang tetap (`192.0.2.10`, `2001:db8::10`), yang tidak tembus pandang bagi operator manusia dan terkait erat dengan topologi jaringan. Tanpa lapisan tipuan penamaan:
1. **Penggabungan topologi:** Memberi nomor ulang pada alamat IP host akan merusak setiap konfigurasi klien, aturan firewall, atau string aplikasi yang mereferensikan IP tersebut.
2. **Batas kognitif:** Manusia tidak dapat menghafal, mengetik, atau mengaudit ratusan alamat IPv6 128-bit dengan andal.
3. **Pertentangan administratif:** Memusatkan semua pemetaan host-ke-IP dalam satu file datar (`/etc/hosts`) gagal dalam skala besar karena perselisihan pembaruan, latensi distribusi, dan kurangnya kepemilikan yang didelegasikan di seluruh organisasi independen.

### Mengapa Alternatif Gagal dalam Skala Besar
- **File `HOSTS.TXT` datar (era ARPANET):** Diperlukan otoritas pusat (SRI-NIC) untuk memelihara satu file teks yang diunduh secara berkala oleh setiap host melalui FTP. Bandwidth, ukuran file, dan hambatan administratif membuatnya tidak bisa dijalankan setelah ARPANET melampaui beberapa ribu host.
- **Resolusi nama siaran (NetBIOS/mDNS/LLMNR):** Hanya beroperasi dalam satu domain siaran Layer 2 (`224.0.0.251` / `ff02::fb` untuk mDNS); router membuang paket multicast/broadcast link-lokal, sehingga tidak dapat menentukan nama di WAN perusahaan atau internet.
- **Database relasional terpusat:** Menghasilkan satu titik kegagalan, tidak dapat menoleransi laju kueri berskala internet (miliar kueri per detik) tanpa cache edge yang besar, dan tidak memiliki batasan administratif yang didelegasikan.

---

## 2. Sejarah dan Terminologi

### Evolusi Sejarah
- **1970an–1983 (`HOSTS.TXT`):** Dikelola oleh tim Elizabeth Feinler di Stanford Research Institute (SRI-NIC). Setiap host menarik pembaruan melalui FTP.
- **1983 (RFC 882 & RFC 883):** Paul Mockapetris merancang DNS untuk menggantikan `HOSTS.TXT` dengan pohon terdistribusi dari zona yang didelegasikan dan cache berbasis TTL.
- **1987 (RFC 1034 & RFC 1035):** Konsep DNS, format pesan, dan catatan sumber daya yang disempurnakan dan distandarisasi—masih menjadi spesifikasi inti hingga saat ini.
- **1984–Sekarang (BIND):** Awalnya ditulis oleh empat mahasiswa pascasarjana UC Berkeley (Douglas Terry, Mark Painter, David Riggle, Songnian Zhou) sebagai daemon *Berkeley Internet Name Domain*. Sekarang dikelola oleh Internet Systems Consortium (ISC) sebagai **BIND 9**.
- **1997–2005 (DNSSEC, RFC 2065 → RFC 4033/4034/4035):** Menambahkan autentikasi asal kriptografi dan integritas data untuk mengatasi keracunan cache.

### Arsitektur DNS dan Mekanisme Delegasi Namespace

Daripada menghafal akronim yang terisolasi, selidikilah bagaimana Domain Name System mengatur identitas global ke dalam pohon terdesentralisasi yang toleran terhadap kesalahan:
- **Pohon Namespace Terbalik & `FQDN`**: Namespace DNS dimulai dari zona akar tanpa nama yang ditandai dengan titik penutup (`.`). Nama Domain yang Sepenuhnya Memenuhi Syarat (`FQDN`, misalnya, `www.example.com.`) secara jelas menentukan jalur lengkap dari daun hingga ke akar, mencegah ambiguitas domain pencarian lokal.
- **Segitiga Resolusi (Stub, Rekursif, Otoritatif)**: Sebuah **stub resolver** (seperti `glibc` `libresolv` atau `systemd-resolved`) mengirimkan kueri rekursif dengan bit Recursion Desired aktif (`RD=1`) ke **resolver rekursif** di hulu. Resolver rekursif melintasi hierarki secara iteratif (`RD=0`), menanyakan petunjuk akar (root hints), server Top-Level Domain (TLD), dan akhirnya **server nama otoritatif** yang menyetel bit Authoritative Answer (`AA=1`).
- **Zona dan Delegasi**: Zona adalah sub-pohon yang berkesinambungan dari ruang domain yang dikelola oleh satu organisasi. Otoritas ditransfer ke subdomain melalui catatan delegasi Nameserver (`NS`).
- **Memutus Ketergantungan Melingkar melalui Glue Records**: Ketika nama host server nama zona anak berada di dalam zona anak itu sendiri (misalnya, server nama `ns1.example.com` melayani zona `example.com`), resolver rekursif tidak dapat menyelesaikan IP server nama tersebut tanpa terlebih dahulu mengetahui IP-nya! Untuk memutus siklus ayam-dan-telur yang fatal ini, zona induk (`.com`) harus menyediakan **glue records**—catatan tambahan `A` atau `AAAA` yang secara langsung menyediakan IP dari `ns1.example.com`.
- **Resource Records dan Himpunan Atomik (`RR` & `RRset`)**: Data DNS disimpan dalam Resource Records (`RR`). Semua catatan yang memiliki nama pemilik, kelas, dan tipe yang identik membentuk Resource Record Set (`RRset`) yang atomik. Caching diatur oleh penghitung Time To Live (`TTL`) dalam detik.
- **Replikasi dan Integritas Transport (`AXFR`, `IXFR`, `TSIG`, `EDNS0`)**: Server nama primer dan sekunder menyinkronkan status zona melalui Full Zone Transfers (`AXFR`, RFC 5936) atau Incremental Zone Transfers (`IXFR`, RFC 1995), diautentikasi dan dilindungi dari manipulasi dengan kunci kriptografi HMAC bersama (`TSIG`, RFC 8945). Extension Mechanisms for DNS (`EDNS0`, RFC 6891) memperluas ukuran buffer UDP melampaui 512 byte untuk memfasilitasi respons kriptografi DNSSEC.

---

## 3. Dasar-dasar

### 3.1 Ruang Nama Hierarki & Pengkodean Kawat
DNS membentuk pohon terbalik yang berakar pada label akar tanpa nama `.` (dikodekan sebagai byte `0x00` dengan panjang nol pada kabel). Setiap node memiliki label hingga **63 oktet**, dan nama domain lengkap dalam format kawat (termasuk byte awalan panjang dan `0x00` di belakangnya) tidak boleh melebihi **255 oktet**.

Di kabel, `www.example.com.` tidak disimpan dengan titik ASCII; itu dikodekan sebagai label dengan awalan panjang:
`[3]www[7]example[3]com[0]`

```
                      . (Root)
          /-----------+-----------\
        com          org          arpa
         |            |            |
      example       iana        in-addr
       /   \                       |
     www   mail                   192 (192.0.2.x -> 2.0.192.in-addr.arpa.)
```


### 3.2 Server Root dan TLD
- **Server Root:** 13 identitas server root logis (`a.root-servers.net` hingga `m.root-servers.net`)—terbatas hingga 13 secara historis sehingga respons priming root cocok dengan satu paket DNS UDP 512 byte. Saat ini mereka didistribusikan secara global melalui **IP Anycast** di ratusan mesin virtual. Bootstrap penyelesai rekursif menggunakan file **petunjuk root** (`named.ca` / `db.root`).
- **Domain Tingkat Atas (TLD):** Tepat di bawah root: TLD generik (`.com`, `.org`, `.net`), TLD kode negara (`.uk`, `.jp`, `.id`), dan TLD infrastruktur (`.arpa`).

### 3.3 Delegasi dan Catatan Lem (In-Bailiwick vs. Out-of-Bailiwick)
Saat `com.` mendelegasikan `example.com.` ke `ns1.example.com.`, penyelesai yang meminta `com.` untuk `www.example.com.` menerima **rujukan** (`NS example.com. -> ns1.example.com.`). Karena `ns1.example.com.` adalah **in-bailiwick** (namanya terletak di dalam `example.com.`), penyelesai tidak dapat menyelesaikan `ns1.example.com.` tanpa mengetahui IP-nya—ketergantungan melingkar. Oleh karena itu, zona `com.` menyertakan **catatan lem** (`ns1.example.com. IN A 192.0.2.53`) di bagian `ADDITIONAL` pada rujukan. Jika `example.com.` malah menggunakan `ns1.cloudflare.net.` (**out-of-bailiwick**), lem tidak diperlukan di `.com` karena penyelesai dapat menyelesaikan `.net` secara mandiri.

### 3.4 Zona Maju vs. Mundur
- **Zona Maju:** Memetakan nama ke alamat/metadata (mis., `example.com.`).
- **Zona Terbalik:** Memetakan alamat IP kembali ke nama menggunakan data `PTR`:
  - **IPv4 (`in-addr.arpa`):** Oktet dibalik sehingga hierarki jaringan berubah dari yang paling tidak spesifik (di sebelah kiri `.in-addr.arpa`) menjadi paling spesifik. `192.0.2.10` menjadi `10.2.0.192.in-addr.arpa.`.
  - **IPv6 (`ip6.arpa`, RFC 3596):** Nibbles (4-bit hex digit) dari alamat lengkap 128-bit yang diperluas dibalik. `2001:db8::1` (`2001:0db8:0000:0000:0000:0000:0000:0001`) menjadi `1.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.8.b.d.0.1.0.0.2.ip6.arpa.`.

### 3.5 Catatan Sumber Daya Inti (RR)
Setiap RR memiliki tupel `(Owner Name, TTL, Class, Type, RDATA)`. Kelas hampir secara universal adalah `IN` (Internet).

| Ketik | Kode | Tujuan & Semantik Kawat |
| :--- | :--- | :--- |
| **SOA** | 6 | Mulai Otoritas: NS utama (`MNAME`), email kontak (`RNAME` di mana `.` pertama = `@`), `serial`, `refresh`, `retry`, `expire`, `minimum` (tTL cache negatif). |
| **NS** | 2 | Nama host server nama resmi untuk zona atau titik delegasi. |
| **SEBUAH** | 1 | Alamat IPv4 32-bit. |
| **AAAA** | 28 | Alamat IPv6 128-bit. |
| **PTR** | 12 | Penunjuk ke nama host kanonik (digunakan dalam DNS terbalik). |
| **CNAME** | 5 | Alias ​​Nama Kanonik. **Peraturan Ketat (RFC 1034 §3.6.2):** Nama pemilik `CNAME` tidak dapat hidup berdampingan dengan RRset lainnya (kecuali DNSSEC `RRSIG`/`NSEC`) di node yang sama. Oleh karena itu, Anda tidak dapat menempatkan `CNAME` di puncak zona (`example.com.`), karena puncak selalu memiliki catatan `SOA` dan `NS`. |
| **MX** | 15 | Mail Exchanger: preferensi 16-bit (prioritas lebih rendah = lebih tinggi) + nama host target (harus mengarah ke `A`/`AAAA`, tidak pernah `CNAME`). |
| **TXT** | 16 | String teks sewenang-wenang (SPF, DKIM, DMARC, verifikasi domain). String >255 byte dipecah menjadi beberapa bagian yang dikutip yang digabungkan oleh penerima. |
| **SRV** | 33 | Pencari lokasi layanan (RFC 2782): `_service._proto.name` -> `priority weight port target`. |

### 3.6 Caching, TTL, dan Caching Negatif
- **Caching Positif:** Cache Resolver mengembalikan RRset selama `TTL` detik, mengurangi TTL pada setiap respons berikutnya ke klien hingga mencapai `0` dan dikeluarkan.
- **Caching Negatif (RFC 2308):** `NXDOMAIN` (domain tidak ada) dan `NODATA` (nama ada, jenis yang diminta tidak) di-cache menggunakan **minimum** bidang `MINIMUM` zona SOA dan TTL rekaman SOA sendiri. Tanpa caching negatif, kesalahan ketik atau aplikasi yang salah dikonfigurasi akan membanjiri server root dan TLD dengan kueri yang tidak dapat di-cache.

---

## 4. Arsitektur

### 4.1 Alur Resolusi: Stub vs. Rekursif vs. Otoritatif
Perhatikan bit **Recursion Desired (`RD`)** pada diagram di bawah ini: stub mengirimkan `RD=1` (meminta server rekursif untuk melakukan semua pekerjaan), sedangkan server rekursif mengirimkan `RD=0` (kueri berulang) ke server Root, TLD, dan Authoritative.

```mermaid
sequenceDiagram
    participant Stub as Stub Resolver (Client)
    participant Rec as Recursive Resolver (BIND9)
    participant Root as Root NS (.)
    participant TLD as TLD NS (.com)
    participant Auth as Auth NS (example.com)

    Stub->>Rec: Query: www.example.com A? (RD=1)
    Note over Rec: Cache miss
    Rec->>Root: Query: www.example.com A? (RD=0)
    Root-->>Rec: Referral: NS a.gtld-servers.net + Glue
    Rec->>TLD: Query: www.example.com A? (RD=0)
    TLD-->>Rec: Referral: NS ns1.example.com + Glue
    Rec->>Auth: Query: www.example.com A? (RD=0)
    Auth-->>Rec: Answer: 192.0.2.10 (AA=1, TTL=300)
    Note over Rec: Cache RRset for 300s
    Rec-->>Stub: Answer: 192.0.2.10 (RA=1)
```


### 4.2 Arsitektur Internal BIND9 (`named`).
BIND9 berjalan sebagai daemon multi-thread tunggal (`named`) dengan empat subsistem utama:
- **Manajer Jaringan (`isc_nm`):** I/O soket UDP/TCP/DoT/DoH berbasis peristiwa asinkron menggunakan thread pekerja yang disematkan per inti CPU (thread `-n`).
- **Mesin Tugas & Kueri:** Mesin status yang mengelola resolusi rekursif, penerusan, minimalisasi QNAME, dan pencarian otoritatif.
- **Zone Database (`dns_db`):** Pohon merah-hitam (RBT) dalam memori menyimpan zona otoritatif yang dimuat dan cache penyelesai, mengaktifkan pencarian $O(\log N)$ dengan awalan terpanjang/label tepat.
- **Saluran Kontrol (`rndc`):** Antarmuka manajemen TCP (`127.0.0.1:953`) yang diautentikasi menggunakan HMAC-SHA256 untuk memuat ulang zona, membersihkan cache, mengubah pencatatan kueri, dan membuang statistik tanpa memulai ulang `named`.

### 4.3 Penerusan vs. Rekursi
- **Rekursi Penuh:** `named` menanyakan Root -> TLD -> Resmi secara langsung. Terbaik untuk independensi dan akurasi DNSSEC, asalkan UDP/TCP 53 keluar terbuka.
- **Penerusan (`forwarders`):** `named` mendelegasikan resolusi ke penyelesai rekursif hulu (misalnya, DNS perusahaan atau `9.9.9.9`):
  - `forward first` (default): Mencoba forwarder; jatuh kembali ke rekursi berulang jika gagal atau habis waktu.
  - `forward only`: Segera gagal (`SERVFAIL`) jika penerus tidak merespons—diperlukan di DMZ dengan celah udara di mana akses root langsung dilindungi firewall.

### 4.4 DNS Split-Horizon (Tampilan)
Blok BIND9 `view` menyajikan data zona berbeda untuk domain yang sama bergantung pada ACL `match-clients` (misalnya, mengembalikan IP pribadi RFC 1918 `10.10.2.10` ke subnet internal dan IP publik `203.0.113.10` ke klien eksternal). **Kendala arsitektur:** Setelah `view` ditentukan di `named.conf`, *setiap* pernyataan `zone` harus berada di dalam `view` (termasuk petunjuk root dan zona localhost), dan blok `view` dievaluasi dari atas ke bawah (kemenangan pertandingan pertama).

---

## 5. Mekanisme Internal

### 5.1 Format Paket DNS (RFC 1035 Bagian 4.1)
DNS menggunakan port UDP 53 (kueri standar; batas 512 byte tanpa EDNS0) dan kembali ke port TCP 53 ketika bit `TC` (Terpotong) diatur, atau untuk transfer zona (`AXFR`/`IXFR`).

```
 0  1  2  3  4  5  6  7  8  9 10 11 12 13 14 15
+--+--+--+--+--+--+--+--+--+--+--+--+--+--+--+--+
|                      ID                       |  Transaction ID (16-bit)
+--+--+--+--+--+--+--+--+--+--+--+--+--+--+--+--+
|QR|   Opcode  |AA|TC|RD|RA| Z|AD|CD|   RCODE   |  Flags
+--+--+--+--+--+--+--+--+--+--+--+--+--+--+--+--+
|                    QDCOUNT                    |  Questions
+--+--+--+--+--+--+--+--+--+--+--+--+--+--+--+--+
|                    ANCOUNT                    |  Answer RRs
+--+--+--+--+--+--+--+--+--+--+--+--+--+--+--+--+
|                    NSCOUNT                    |  Authority RRs
+--+--+--+--+--+--+--+--+--+--+--+--+--+--+--+--+
|                    ARCOUNT                    |  Additional RRs
+--+--+--+--+--+--+--+--+--+--+--+--+--+--+--+--+
```


- **Tanda Kunci:** `QR` (0=Kueri, 1=Respon), `AA` (Jawaban Resmi), `TC` (Terpotong — klien harus mencoba lagi melalui TCP), `RD` (Diinginkan Rekursi), `RA` (Rekursi Tersedia), `AD` (Data Asli — DNSSEC divalidasi oleh penyelesai), `CD` (Memeriksa Dinonaktifkan — melewati validasi DNSSEC).
- **RCODE Utama:** `0` (`NOERROR`), `1` (`FORMERR` — paket salah format), `2` (`SERVFAIL` — upstream/DNSSEC/kegagalan lumpuh), `3` (`NXDOMAIN` — nama tidak ada), `5` (`REFUSED` — kebijakan/blok ACL).

### 5.2 Transfer Zona (AXFR / IXFR) dan PEMBERITAHUAN
1. Ketika primer memperbarui suatu zona, ia menambah SOA `serial` (biasanya `YYYYMMDDnn`, misalnya `2026112901`) dan mengirimkan paket UDP `DNS NOTIFY` (RFC 1996) ke sekunder.
2. Sekunder memeriksa serial SOA. Jika serial utama benar-benar lebih besar (menggunakan aritmatika nomor seri RFC 1982), mereka memulai koneksi TCP/53:
   - **IXFR (RFC 1995):** Hanya meminta delta sejak serial sekunder saat ini (memerlukan file jurnal `.jnl` di primer).
   - **AXFR (RFC 5936):** Mentransfer seluruh zona jika IXFR tidak didukung atau riwayat serial tidak tersedia.
3. **TSIG (RFC 8945):** Menambahkan pseudo-RR `TSIG` di bagian `ADDITIONAL` yang berisi intisari HMAC-SHA256 pada pesan + stempel waktu (jendela pemutaran ulang ±300 detik), yang mengautentikasi primer dan sekunder.

### 5.3 Rantai Kepercayaan DNSSEC
DNSSEC menyediakan **autentikasi asal** dan **integritas data** (bukan kerahasiaan) menggunakan tanda tangan kunci publik:
- **RRSIG:** Tanda tangan kriptografi pada RRset, yang memuat stempel waktu awal dan kedaluwarsa.
- **DNSKEY:** Public key(s) of the zone — typically split into **ZSK** (Zone Signing Key, signs RRsets) and **KSK** (Key Signing Key, signs the `DNSKEY` RRset).
- **DS (Penandatangan Delegasi):** Ditempatkan di zona **induk**; berisi hash kriptografi (SHA-256) dari KSK `DNSKEY` anak.
- **NSEC / NSEC3:** Authenticated denial of existence (proves `NXDOMAIN` or `NODATA` cryptographically; `NSEC3` hashes owner names to mitigate zone enumeration).

```mermaid
flowchart TD
    RootAnchor["Root Trust Anchor (KSK Hash hardcoded in resolver)"] --> RootDNSKEY["Root DNSKEY RRset (signed by Root KSK)"]
    RootDNSKEY --> ComDS["DS record for .com in Root zone (signed by Root ZSK)"]
    ComDS --> ComDNSKEY[".com DNSKEY RRset (KSK matches DS)"]
    ComDNSKEY --> ExDS["DS record for example.com in .com zone"]
    ExDS --> ExDNSKEY["example.com DNSKEY RRset"]
    ExDNSKEY --> ExA["www.example.com A record + RRSIG"]
```


### 5.4 Interaksi Kernel Linux & OS
- **Socket binding:** Binding UDP/TCP port 53 (< 1024) requires `CAP_NET_BIND_SERVICE` (granted via systemd `AmbientCapabilities=CAP_NET_BIND_SERVICE` or initial root bind before dropping privileges to `bind`/`named` user).
- **Resolusi rintisan di Linux:** Aplikasi memanggil `getaddrinfo()` di `glibc`, yang berbunyi `/etc/nsswitch.conf` (`hosts: files dns ...`). Jika `dns` tercapai, `libresolv` membaca `/etc/resolv.conf` (arahan `nameserver`) atau menanyakan `systemd-resolved` (`127.0.0.53`). Perhatikan bahwa `glibc` `libresolv` hanya membaca `/etc/resolv.conf` hingga 3 baris `nameserver` dan defaultnya adalah batas waktu 5 detik per server.

---

## 6. Ketergantungan

| Ketergantungan | Alasan Diperlukan |
| :--- | :--- |
| **Tumpukan jaringan (UDP/TCP 53, TCP 953)** | Transportasi DNS standar dan saluran kontrol lokal `rndc`. |
| **Sinkronisasi waktu sistem (Chrony/NTP)** | Stempel waktu awal/kedaluwarsa DNSSEC `RRSIG` dan pemeriksaan jendela ulang TSIG (±300 detik) gagal jika jam sistem menyimpang. |
| **Petunjuk root (`named.ca` / `db.root`)** | Diperlukan oleh penyelesai rekursif untuk mem-bootstrap kueri berulang dari `.`. |
| **Izin sistem file** | `named` harus membaca file konfigurasi/zona dan menulis file `.jnl`/zona sekunder dan file PID/soket. |
| **Perpustakaan kriptografi (`OpenSSL`)** | Diperlukan oleh BIND9 untuk penandatanganan/validasi DNSSEC dan operasi TSIG HMAC. |

---

## 7. Antarmuka Baris Perintah

### Referensi Cepat (Ringkasan 13 Dimensi)

#### `dig` (Penggerek Informasi Domain)
1. **Identitas biner:** `/usr/bin/dig` — paket `dnsutils` / `bind9-dnsutils` (Debian/Ubuntu), `bind-utils` (keluarga RHEL).
2. **Tujuan & masalah terpecahkan:** Membuat kueri DNS mentah, mengirimkannya ke server nama tertentu, dan menampilkan bagian protokol lengkap (`HEADER`, `OPT PSEUDOSECTION`, `QUESTION`, `ANSWER`, `AUTHORITY`, `ADDITIONAL`) untuk debugging.
3. **Tata bahasa sintaksis:** `dig [@server] [-b address] [-p port] [-t type] [-x addr] [+queryopt...] [name] [type] [class]`
4. **Opsi & pengubah:** `@server`, `+trace`, `+dnssec`, `+short`, `+tcp` / `+notcp`, `-x <ip>`.
5. **Input:** Argumen CLI, `/etc/resolv.conf` (jika `@server` dihilangkan), `~/.digrc` (bendera default).
6. **Output:** `stdout` dump pesan DNS yang diformat; `stderr` untuk kesalahan jaringan/soket.
7. **Efek samping:** Tanpa kewarganegaraan; hanya mengirim paket jaringan (tidak ada mutasi keadaan lokal).
8. **Izin:** Pengguna yang tidak memiliki hak istimewa (menggunakan port sumber sementara).
9. **Status keluar:** `0` = kueri selesai (meskipun `NXDOMAIN` atau `SERVFAIL`!); `1` = kesalahan penggunaan; `8` = tidak dapat membuka file batch; `9` = tidak ada balasan dari server; `10` = kesalahan internal.
10. **Verifikasi:** Periksa silang dengan `tcpdump -ni any port 53` untuk memverifikasi paket kabel yang tepat.
11. **Diagnosis kesalahan:** `connection timed out` -> firewall/daemon mati; `SERVFAIL` -> DNSSEC/hulu rusak; `NXDOMAIN` -> catatan hilang.
12. **Penemuan:** `man 1 dig`, `dig -h`, `apropos dns`.
13. **Catatan distribusi/versi:** BIND 9.16+ defaultnya adalah ukuran buffer EDNS0 1232 byte (`+bufsize=1232`) untuk menghindari fragmentasi IPv6/UDP (DNS Flag Day 2020).

#### `named-checkconf` & `named-checkzone`
1. **Identitas biner:** `/usr/sbin/named-checkconf` & `/usr/sbin/named-checkzone` (atau `/usr/bin/`) — `bind9-utils` (Debian), `bind-utils` (RHEL).
2. **Tujuan & masalah terselesaikan:** Validasi sintaks/semantik `named.conf` (`named-checkconf`) dan catatan/semantik file zona RFC 1035 (`named-checkzone`) secara offline sebelum memuat ulang `named`.
3. **Tata bahasa sintaksis:** `named-checkconf [-chjlvz] [-t dir] [file]` | `named-checkzone [-dq] [-i mode] [-D] zonename filename`
4. **Opsi & pengubah:** `-z` (periksa zona utama), `-p` (cetak konfigurasi kanonik), `-x` (rahasia TSIG yang tidak jelas), `-D` (zona kanonik buang), `-i full` (pemeriksaan integritas mendalam).
5. **Input:** `/etc/bind/named.conf` (Debian) atau `/etc/named.conf` (RHEL), atau jalur file eksplisit.
6. **Output:** Diam saat sukses (`named-checkconf`) atau `OK` dengan serial (`named-checkzone`); Diagnostik `filename:line:` pada kesalahan.
7. **Efek samping:** Hanya baca.
8. **Izin:** Akses baca ke file konfigurasi, kunci, dan zona.
9. **Status keluar:** `0` = valid; `1` = kesalahan sintaksis atau semantik.
10. **Verifikasi:** Jalankan sebelum setiap `rndc reload` atau `systemctl restart named`.
11. **Diagnosis kesalahan:** `missing ';' before '}'` -> terminator pernyataan hilang; `out of zone data` -> `$ORIGIN` salah atau titik akhir hilang.
12. **Penemuan:** `man 8 named-checkconf`, `man 8 named-checkzone`.
13. **Catatan distribusi/versi:** Jalur `named.conf` default berbeda antara Debian (`/etc/bind/named.conf`) dan RHEL (`/etc/named.conf`).

---

### Pedagogi Perintah Mendalam (Analisis 10 Bagian)

#### 7.1 `dig` — Alat Diagnostik & Kueri DNS Tingkat Protokol

**A. Masalah & Motivasi**  
Alat tingkat tinggi seperti `ping` atau `curl` menyembunyikan resolusi DNS di belakang `glibc` `getaddrinfo()`, yang menciutkan semua kegagalan ke dalam `Name or service not known`, menyembunyikan TTL, menutupi server nama yang menjawab, dan menyembunyikan DNSSEC/metadata rujukan. Saat mendiagnosis apakah kegagalan disebabkan oleh cache yang basi, catatan lem yang hilang, firewall yang memblokir UDP/53, atau tanda tangan DNSSEC yang rusak, para insinyur memerlukan alat yang menggunakan protokol kabel DNS mentah dan mencetak setiap flag header dan bagian kata demi kata.

**B. Identitas Perintah**  
`/usr/bin/dig` (bagian dari utilitas ISC BIND: `bind9-dnsutils` di Debian/Ubuntu, `bind-utils` di RHEL/Rocky/AlmaLinux).

**C. Tata Bahasa Sintaks**  

```
dig [@server] [-b address] [-p port] [-k keyfile] [-x addr] [+queryopt...] [name] [type] [class]
```


**D. Penjelasan Token demi Token**  
Pertimbangkan perintah diagnostik:

```bash
dig @10.0.1.10 +dnssec +tcp www.nusantara.id A
```

- `dig`: Memanggil klien kueri DNS.
- `@10.0.1.10`: **Server nama target.** Mengarahkan kueri ke `10.0.1.10` alih-alih membaca `/etc/resolv.conf`. *Jika dihilangkan:* `dig` menanyakan `nameserver` pertama yang dapat dijangkau di `/etc/resolv.conf` (seringkali `127.0.0.53` pada host yang diselesaikan sistemd), yang mencegah Anda menguji pemecah masalah otoritatif atau jarak jauh tertentu secara langsung.
- `+dnssec`: **EDNS0 `DO` (DNSSEC OK) bit.** Menginstruksikan `dig` untuk menyertakan rekaman semu `OPT` dengan `DO=1`, meminta server untuk mengembalikan `RRSIG` dan Catatan `NSEC`/`NSEC3` di samping jawaban, dan mengizinkan penyelesai yang memvalidasi untuk menyetel tanda `AD` (Data Asli). *Jika dihilangkan:* Server menghapus catatan DNSSEC dari respons (bahkan jika zona ditandatangani), sehingga tidak mungkin melihat stempel waktu `RRSIG` atau validasi diagnosis.
- `+tcp`: **Transport override.** Memaksa kueri melalui port TCP 53, bukan UDP port 53. *Jika dihilangkan:* `dig` menggunakan port UDP 53 secara default dan hanya mencoba ulang melalui TCP jika server menyetel tanda `TC=1` (Terpotong). Gunakan `+tcp` untuk mengisolasi masalah fragmentasi/firewall UDP atau menguji `AXFR`.
- `www.nusantara.id`: **QNAME (Nama Kueri).** Nama domain yang ditanyakan. Perhatikan bahwa `dig` secara otomatis menambahkan root `.` jika dihilangkan (kecuali `+search` ditentukan).
- `A`: **QTYPE (Jenis Kueri).** Meminta catatan alamat IPv4. *Jika dihilangkan:* `dig` defaultnya adalah `A` (kecuali `-x` digunakan, yang defaultnya adalah `PTR`).

**E. Analisis Keputusan Rekayasa: Penyelidikan Otoritatif vs. Rekursif**  
- **Meminta Server Resmi (`dig @ns1.example.com www.example.com A`):** Gunakan saat Anda perlu memverifikasi *sumber kebenaran kanonik* (cari `aa` di `flags:`). Pemberitahuan `ra` (Tersedia Rekursi) biasanya tidak ada.
- **Mengajukan Kueri pada Resolver Rekursif (`dig @10.0.1.10 www.example.com A`):** Gunakan saat menguji apa yang *klien sebenarnya alami* (caching, hitung mundur TTL, tanda `ad` validasi DNSSEC).
- **`+trace` vs. `@server` langsung:** `+trace` memaksa `dig` sendiri untuk bertindak sebagai penyelesai berulang mulai dari petunjuk akar lokal Anda, mencetak setiap lompatan rujukan (`Root -> TLD -> Auth`). Gunakan `+trace` untuk menemukan *di mana* dalam rantai delegasi rujukan atau rekor DS dipecahkan.

**F. Semantik Input/Output**  
- **Input:** Argumen CLI, `~/.digrc` (opsi default persisten), `/etc/resolv.conf` (daftar server cadangan).
- **Keluaran (`stdout`):**
  -`HEADER`: `opcode`, `status` (`NOERROR`, `NXDOMAIN`, `SERVFAIL`, `REFUSED`), `id`, `flags` (`qr aa tc rd ra ad cd`).
  - `OPT PSEUDOSECTION`: versi EDNS, `flags: do`, ukuran muatan UDP (`udp: 1232`).
  - Bagian `ANSWER` / `AUTHORITY` / `ADDITIONAL`.
  - Catatan kaki: `Query time`, `SERVER` IP#port, `MSG SIZE rcvd`.
- **Kode Keluar:** `0` berarti balasan DNS telah diterima—**meskipun `status: SERVFAIL` atau `NXDOMAIN`!** Skrip harus mengurai keluaran daripada hanya mengandalkan `$? == 0`. `9` menunjukkan tidak ada balasan (batas waktu/jaringan tidak dapat dijangkau).

**G. Eksekusi & Pengamatan yang Dapat Direproduksi**  

```bash
$ dig @1.1.1.1 +dnssec +tcp iana.org A
; <<>> DiG 9.18.28 <<>> @1.1.1.1 +dnssec +tcp iana.org A
;; ->>HEADER<<- opcode: QUERY, status: NOERROR, id: 48210
;; flags: qr rd ra ad; QUERY: 1, ANSWER: 2, AUTHORITY: 0, ADDITIONAL: 1

;; OPT PSEUDOSECTION:
; EDNS: version: 0, flags: do; udp: 1232
;; QUESTION SECTION:
;iana.org.                      IN      A

;; ANSWER SECTION:
iana.org.               300     IN      A       192.0.43.8
iana.org.               300     IN      RRSIG   A 13 2 300 20261215000000 ...
```

Amati `flags: qr rd ra ad` (`ad` mengonfirmasi validasi DNSSEC) dan data `RRSIG` dikembalikan karena `+dnssec` menyetel `flags: do`.

**H. Variasi & Contoh Kontra**  
- **Scripting:** `dig +short www.nusantara.id A` (hanya mencetak IP; hilangkan header).
- **Pencarian terbalik:** `dig -x 192.0.43.8 +short` (secara otomatis membalikkan oktet ke `8.43.0.192.in-addr.arpa.` dan menyetel QTYPE=`PTR`).
- **Melewati DNSSEC untuk membuktikan kesalahan DNSSEC:** `dig @10.0.1.10 broken-dnssec.example A +cd`. Jika `+cd` mengembalikan `NOERROR` sementara kueri normal mengembalikan `SERVFAIL`, kegagalannya 100% merupakan kesalahan validasi DNSSEC.
- **Contoh tandingan (kesalahan umum):** `dig @10.0.1.10 www.nusantara.id +short` saat melakukan debug—`+short` menyembunyikan tanda `SERVFAIL`/`NXDOMAIN` dan `AA`/`AD`, sehingga membuat keluaran kosong menjadi ambigu!

**SAYA. Verifikasi & Pemecahan Masalah**  
Jika `dig` mengembalikan `;; connection timed out; no servers could be reached` (keluar dari `9`), verifikasi dengan `ss -tulnp | grep :53` di server dan `tcpdump -ni any port 53` untuk melihat apakah paket UDP/53 tiba atau dijatuhkan oleh `nftables`.

**J. Penemuan & Transfer**  
`man 1 dig` | `dig -h` (mencantumkan semua opsi kueri `+`). Filosofi bendera yang sama (`@server`, `+short`) ditransfer ke `kdig` (Knot DNS) dan `drill` (ldns).

---

#### 7.2 `named-checkconf` — Validator Konfigurasi BIND9

**SEBUAH. Masalah & Motivasi**  
Satu titik koma `;` yang hilang atau kurung kurawal `}` yang salah di `named.conf` atau salah satu file `include`d-nya akan menyebabkan `named` dibatalkan saat startup—menghapus DNS untuk seluruh subnet. `named-checkconf` menjalankan parser internal BIND9 secara offline sehingga operator menangkap kesalahan sebelum menyentuh daemon yang sedang berjalan.

**B. Identitas Perintah**  
`/usr/sbin/named-checkconf` (atau `/usr/bin/named-checkconf`), bagian dari `bind9-utils` (Debian) / `bind-utils` (RHEL).

**C. Tata Bahasa Sintaks**  

```
named-checkconf [-chjlvxz] [-t directory] [filename]
```


**D. Penjelasan Token demi Token**  

```bash
named-checkconf -z -p -x /etc/bind/named.conf
```

- `named-checkconf`: Memanggil parser konfigurasi.
- `-z`: **Pemeriksaan pemuatan zona.** Tanpa `-z`, `named-checkconf` *hanya* memvalidasi sintaksis `named.conf` dan sepenuhnya mengabaikan kesalahan di dalam file zona Anda! Dengan `-z`, ia memuat dan memvalidasi setiap zona `primary`/`master` yang direferensikan di `named.conf`.
- `-p`: **Cetak konfigurasi kanonik.** Membuang konfigurasi yang diratakan (termasuk semua file `include`d) ke `stdout` dengan komentar dihapus. *Jika dihilangkan:* Perintah ini sepenuhnya diam saat berhasil (keluar dari `0`).
- `-x`: **Rahasia yang tidak jelas.** Mengganti string TSIG `secret "..."` dengan `"?"` bila digunakan dengan `-p`, aman untuk berbagi konfigurasi dalam laporan bug atau tiket.
- `/etc/bind/named.conf`: Jalur konfigurasi eksplisit. *Jika dihilangkan:* Menggunakan default yang dikompilasi distro (`/etc/bind/named.conf` di Debian, `/etc/named.conf` di RHEL).

**E. Analisis Keputusan Rekayasa**  
Selalu jalankan `named-checkconf -z` sebelum `systemctl restart named` atau `rndc reload`. Meskipun `rndc reload` melindungi daemon yang sedang berjalan dengan menyimpan konfigurasi lama di memori jika ada kesalahan sintaksis, reboot berikutnya atau `systemctl restart` akan gagal ditutup jika file rusak tertinggal di disk.

**F. Semantik Input/Output**  
- **Output:** Senyap saat berhasil (kecuali `-p` diberikan); mencetak `filename:line: error` ke `stdout`/`stderr` jika gagal.
- **Kode Keluar:** `0` = valid; `1` = kesalahan sintaksis atau semantik.

**G. Eksekusi & Pengamatan yang Dapat Direproduksi**  

```bash
$ sudo named-checkconf -z /etc/bind/named.conf
zone example.internal/IN: loaded serial 2026112901
```


**H. Variasi & Contoh Kontra**  
- `named-checkconf -t /var/named/chroot /etc/named.conf` (memvalidasi di dalam penjara chroot).
- **Contoh tandingan:** Menjalankan `named-checkconf` *tanpa* `-z`, melihat kode keluar `0`, memulai ulang `named`, dan zona gagal dimuat karena catatan SOA yang buruk di file zona.

**SAYA. Verifikasi & Pemecahan Masalah**  
`missing ';' before '}'` hampir selalu berarti baris *sebelumnya* atau kurung kurawal penutup tidak memiliki `;` di belakangnya.

**J. Penemuan & Transfer**  
`man 8 named-checkconf`. Validator pra-penerbangan yang setara di daemon lain: `nginx -t`, `sshd -t`, `kea-dhcp4 -t`.

---

#### 7.3 `named-checkzone` — Validator File Zona RFC 1035

**SEBUAH. Masalah & Motivasi**  
File zona memiliki jebakan semantik yang halus—titik akhir yang hilang, `CNAME` hidup berdampingan dengan `MX`, atau `MX` menunjuk ke `CNAME`—yang tidak dapat dilihat oleh `named-checkconf` tanpa `-z`, dan itu mungkin hanya memengaruhi satu zona. `named-checkzone` memvalidasi file zona tunggal secara terpisah bahkan sebelum Anda mereferensikannya di `named.conf`.

**B. Identitas Perintah**  
`/usr/sbin/named-checkzone` (atau `/usr/bin/named-checkzone`), bagian dari `bind9-utils` / `bind-utils`.

**C. Tata Bahasa Sintaks**  

```
named-checkzone [-d] [-D] [-i mode] [-k mode] [-m mode] [-n mode] zonename filename
```


**D. Penjelasan Token demi Token**  

```bash
named-checkzone -i full -D example.internal /etc/bind/zones/db.example.internal
```

- `-i full`: **Mode pemeriksaan integritas.** Melakukan pemeriksaan catatan silang pasca-muat (misalnya, memverifikasi bahwa setiap target `NS` dan `MX` di dalam zona benar-benar memiliki catatan `A`/`AAAA` yang sesuai, dan bukan `CNAME`). *Jika dihilangkan:* Defaultnya adalah `full` di BIND modern, atau `local` di versi lama.
- `-D`: **Buang zona kanonik.** Mencetak zona yang diperluas sepenuhnya (dengan `$ORIGIN` ditambahkan ke setiap nama relatif!) ke `stdout`. Ini adalah satu-satunya cara terbaik untuk menemukan titik akhir yang hilang! *Jika dihilangkan:* Hanya mencetak `OK` dan serial SOA.
- `example.internal`: **Nama zona (seed `$ORIGIN`).** Argumen posisi wajib karena file zona sering menggunakan `@` dan nama relatif; `named-checkzone` perlu mengetahui `$ORIGIN` apa yang harus diganti.
- `/etc/bind/zones/db.example.internal`: Jalur ke file zona pada disk.

**E. Analisis Keputusan Rekayasa**  
Gunakan `named-checkzone -D` setiap kali membuat zona baru atau mengedit catatan `PTR`. Melihat `web01.example.internal.example.internal.` di tempat pembuangan `-D` segera menunjukkan titik akhir yang hilang sebelum mencapai produksi.

**F. Semantik Input/Output**  
- **Output:** `zone example.internal/IN: loaded serial 2026112901` + `OK` di `stdout` (ditambah catatan yang diperluas jika `-D`).
- **Kode Keluar:** `0` = valid; `1` = kesalahan.

**G. Eksekusi & Pengamatan yang Dapat Direproduksi**  

```bash
$ named-checkzone example.internal /etc/bind/zones/db.example.internal
zone example.internal/IN: loaded serial 2026112901
OK
```


**H. Variasi & Contoh Kontra**  
- `named-checkzone -i none ...` melewati pemeriksaan keberadaan target `NS`/`MX` (berguna untuk zona parsial/cakrawala terpisah di mana target berada di tempat lain).

**SAYA. Verifikasi & Pemecahan Masalah**  
`dns_master_load: ... ignoring out-of-zone data (foo.other.com)` -> Anda menentukan argumen `zonename` yang salah atau lupa `$ORIGIN`.

**J. Penemuan & Transfer**  
`man 8 named-checkzone` (disimbolkan sebagai `named-compilezone` saat mengonversi antara format zona biner teks dan mentah).

---

## 8. Bahasa Konfigurasi

BIND9 menggunakan **dua bahasa konfigurasi yang sangat berbeda**: `named.conf` (kebijakan daemon) dan File Zona Master RFC 1035 (data DNS). Membingungkan karakter komentar atau terminatornya adalah kesalahan klasik bagi pemula.

### 8.1 Tata Bahasa `named.conf` (Karakter & Tingkat Semantik)
- **Parser & Muat Ulang:** `named` membaca `/etc/bind/named.conf` (Debian) atau `/etc/named.conf` (RHEL) saat startup dan di `rndc reload` / `SIGHUP`.
- **Aturan Leksikal Tingkat Karakter:**
  - `{` dan `}`: Batasi cakupan blok (`options { ... };`, `acl "name" { ... };`, `zone "name" IN { ... };`).
  - `;`: **Terminator pernyataan wajib.** Setiap direktif *dan* setiap kurung kurawal penutup `}` harus diikuti oleh `;`. Menghilangkan `;` setelah `}` adalah kesalahan sintaksis #1.
  - Komentar: Mendukung tiga gaya: `// C++ single-line`, `# shell single-line`, dan `/* C multi-line */`. (**Jangan pernah** gunakan `;` untuk komentar di `named.conf`!)
  - Tipe data: String yang dikutip (`"/var/cache/bind"`), alamat IPv4/IPv6, awalan CIDR (`10.10.0.0/16`), boolean (`yes`/`no`, `true`/`false`), durasi (`1h`, `300`), ACL bawaan (`any`, `none`, `localhost`, `localnets`).
- **Cakupan & Prioritas:** `options {}` menetapkan default global; `view {}` menggantikan `options` untuk klien yang cocok; `zone {}` menggantikan `view`/`options` untuk zona spesifik tersebut.
- **Perilaku Kesalahan:** Gagal ditutup saat startup (`named` menolak untuk memulai jika `named.conf` memiliki kesalahan sintaksis). Pada `rndc reload`, kesalahan sintaksis membatalkan pemuatan ulang dan menyimpan konfigurasi yang berjalan sebelumnya di memori, masuk ke syslog/jurnal.

```hcl
acl "internal-nets" {
    127.0.0.0/8;
    10.10.0.0/16;
};

options {
    directory "/var/cache/bind";          // Debian; RHEL uses "/var/named"
    listen-on port 53 { 127.0.0.1; 10.10.1.53; };
    listen-on-v6 { ::1; };
    recursion yes;
    allow-recursion { internal-nets; };
    allow-query { internal-nets; };
    dnssec-validation auto;
    forwarders { 9.9.9.9; 1.1.1.1; };
    forward first;
};

key "tsig-prod" {
    algorithm hmac-sha256;
    secret "base64encodedkey==";
};

zone "example.internal" IN {
    type primary;                         // "master" is legacy synonym
    file "/etc/bind/zones/db.example.internal";
    allow-transfer { key "tsig-prod"; };
    also-notify { 10.10.1.54 key "tsig-prod"; };
};
```


#### Penyelaman Mendalam Semantik: `recursion yes;`, Risiko Amplifikasi, dan Interaksi ACL
1. **Apa yang sebenarnya dilakukan `recursion yes;`:** Ini mengaktifkan mesin kueri berulang dan cache `named` untuk klien. Jika `recursion no;` disetel, `named` berperilaku murni sebagai server otoritatif: untuk domain non-lokal apa pun, ia menolak untuk mengulang dan mengembalikan `REFUSED` atau rujukan root.
2. **Mengapa rekursi terbuka merupakan risiko amplifikasi DDoS:** Jika `recursion yes;` digabungkan dengan `allow-recursion { any; };` (atau menghilangkan `allow-recursion`, yang defaultnya adalah `{ localnets; localhost; }` di BIND modern, meskipun konfigurasi lama memiliki `{ any; }`) pada host yang terhubung ke internet, penyerang mana pun dapat mengirimkan pesan kecil Kueri UDP 60 byte (`ANY` atau `DNSKEY`) dengan **IP sumber palsu** (IP korban). Server Anda dengan patuh menyelesaikannya dan memberikan respons 1.200–4.000 byte pada korban (amplifikasi 20x–60x).
3. **Bagaimana ACL berinteraksi (`allow-query` vs. `allow-recursion` vs. `allow-query-cache`):**
   - `allow-query`: Mengontrol siapa yang dapat menanyakan *apa saja* (baik zona otoritatif maupun data cache/rekursif).
   - `allow-recursion`: Mengontrol siapa yang dapat memicu resolusi berulang.
   - `allow-query-cache`: Mengontrol siapa yang dapat membaca cache penyelesai. Secara default di BIND 9, `allow-query-cache` mewarisi dari `allow-recursion` jika disetel. Jika Anda menghosting zona otoritatif publik *dan* rekursi internal di server yang sama, atur `allow-query { any; };` secara global (atau per zona) dan `allow-recursion { internal-nets; };` sehingga klien eksternal dapat menanyakan zona otoritatif Anda tanpa dapat menyalahgunakan cache rekursif Anda.

### 8.2 Format File Master Zone RFC 1035 (Tingkat Karakter & Semantik)
- **Aturan Leksikal Tingkat Karakter:**
  - `;` (Titik koma): **Karakter komentar** hingga akhir baris (kebalikan dari `named.conf`!).
  - `.` (Titik belakang): Menandai **FQDN absolut**. Nama domain apa pun *tanpa* titik tambahan adalah **relatif**—BIND secara otomatis menambahkan `$ORIGIN` saat ini! (misalnya, `ns1` menjadi `ns1.example.internal.`, sedangkan `ns1.example.internal` tanpa titik tambahan menjadi `ns1.example.internal.example.internal.`!).
  - `@` (At-sign): Meluas secara harfiah ke `$ORIGIN` saat ini (mis., `example.internal.`).
  - `(` dan `)`: **Tanda kurung** memungkinkan satu Catatan Sumber Daya (umumnya `SOA` atau `TXT`/`DNSKEY` panjang) untuk mencakup beberapa baris; baris baru di dalam `(...)` diperlakukan sebagai spasi.
  - **Spasi putih di depan** (spasi atau tab) di awal baris rekaman: Mewarisi **nama pemilik** dari baris rekaman sebelumnya.
  - `$TTL <seconds>`: Menetapkan TTL default untuk semua rekaman berikutnya yang menghilangkan TTL eksplisit.
  - `$ORIGIN <fqdn>`: Menyetel domain dasar yang ditambahkan ke nama relatif dan menggantikan `@`. Defaultnya adalah nama zona di `named.conf` jika dihilangkan.

```dns
$TTL 300
$ORIGIN example.internal.
@       IN SOA  ns1.example.internal. hostmaster.example.internal. (
                2026112901 ; Serial (YYYYMMDDnn) — must increment on every edit!
                3600       ; Refresh (how often secondary polls SOA)
                900        ; Retry (retry interval if refresh fails)
                604800     ; Expire (secondary stops answering if primary unreachable)
                300 )      ; Minimum (RFC 2308 negative cache TTL)

        IN NS   ns1.example.internal.   ; Leading whitespace inherits '@'
        IN NS   ns2.example.internal.
ns1     IN A    10.10.1.53              ; Relative name -> ns1.example.internal.
ns2     IN A    10.10.1.54
app01   IN A    10.10.2.10
```


---

## 9. Instalasi dan Implementasi

### Perbandingan Debian / Ubuntu vs. RHEL-Keluarga
| Aspek | Debian / Ubuntu | RHEL / Rocky / AlmaLinux |
| :--- | :--- | :--- |
| **Paket** | `bind9`, `bind9-utils`, `bind9-dnsutils` | `bind`, `bind-utils` |
| **Unit Sistem** | `named.service` (alias `bind9.service`) | `named.service` |
| **Pengguna Layanan** | `bind` | `named` |
| **Konfigurasi Utama** | `/etc/bind/named.conf` (termasuk `.options`, `.local`, `.default-zones`) | `/etc/named.conf` |
| **Zona / Dir Kerja** | `/var/cache/bind` (dan `/etc/bind/zones`) | `/var/named` |
| **Kerangka MAC** | AppArmor (`/etc/apparmor.d/usr.sbin.named`) | SELinux (`named_t`, `named_zone_t`, `named_cache_t`) |

### Langkah Penerapan Manual (Server Otoritatif Utama + Rekursif)
1. **Instal paket:**
   -Debian: `apt update && apt install -y bind9 bind9-utils bind9-dnsutils`
   - RHEL: `dnf install -y bind bind-utils`
2. **Buat direktori zona & tetapkan kepemilikan:**
   - Debian: `mkdir -p /etc/bind/zones && chown root:bind /etc/bind/zones && chmod 750 /etc/bind/zones` (Catatan: AppArmor mengizinkan membaca `/etc/bind/**` dan menulis `/var/cache/bind/**`).
   - RHEL: Tempatkan zona di `/var/named/` dengan `chown root:named` dan `chmod 640`, memastikan konteks SELinux `named_zone_t` (`restorecon -Rv /var/named`). Jika `named` bertindak sebagai file zona penulisan sekunder, verifikasi `setsebool -P named_write_master_zones 1` jika diperlukan atau tempatkan zona sekunder di `/var/named/slaves/` (`named_cache_t`).
3. **Penulis `named.conf` dan file zona**, memastikan `dnssec-validation auto;` dan ACL `allow-recursion` eksplisit.
4. **Validasi sebelum memulai:**
   ``` pesta
   bernama-checkconf -z
   bernama-checkzone example.internal /etc/bind/zones/db.example.internal
   ```
5. **Buka firewall:**
   ``` pesta
   nft tambahkan aturan filter inet masukan udp dport 53 terima
   nft tambahkan aturan filter inet masukan tcp dport 53 terima
   ```
6. **Aktifkan dan mulai:** `systemctl enable --now named`.

---

## 10. Verifikasi

1. **Kesehatan layanan:** `systemctl status named` dan `journalctl -u named -n 50 --no-pager` (konfirmasi `running` dan `all zones loaded`).
2. **Pengikatan soket:** `ss -tulnp | grep :53` (konfirmasi pendengar `udp` dan `tcp` pada antarmuka yang diharapkan, bukan hanya `127.0.0.1` jika melayani LAN).
3. **Resolusi resmi:** `dig @127.0.0.1 app01.example.internal A` -> verifikasi `flags: qr aa rd ra`, `status: NOERROR`, dan `10.10.2.10` di `ANSWER SECTION`.
4. **Resolusi terbalik:** `dig @127.0.0.1 -x 10.10.2.10` -> verifikasi rekaman `PTR` mengembalikan `app01.example.internal.`.
5. **Validasi DNSSEC:**
   - `dig @127.0.0.1 dnssec-failed.org A` -> harus mengembalikan `status: SERVFAIL` (membuktikan tanda tangan yang rusak ditolak).
   - `dig @127.0.0.1 iana.org A +dnssec` -> harus menampilkan `ad` di `flags:` (membuktikan tanda tangan yang valid diautentikasi).
6. **Saluran kontrol:** `rndc status` -> menunjukkan versi yang berjalan, jumlah zona yang dimuat, dan klien rekursif yang aktif.

---

## 11. Pemecahan masalah

### Metode Diagnostik Rekayasa 10 Langkah
1. **Verifikasi konfigurasi stub lokal:** Periksa `/etc/resolv.conf` dan `/etc/nsswitch.conf` (`hosts: files dns`).
2. **Verifikasi keaktifan daemon:** `systemctl is-active named` dan `journalctl -u named -n 50`.
3. **Verifikasi pengikatan soket & port:** `ss -tulnp | grep :53` (periksa apakah `systemd-resolved` di `127.0.0.53` bertentangan atau apakah `listen-on` melewatkan IP NIC).
4. **Uji loopback secara langsung:** `dig @127.0.0.1 <name>` (mengisolasi jaringan/firewall dari daemon).
5. **Uji keterjangkauan jaringan & firewall:** Dari klien, `dig @<server-ip> <name>`; periksa `tcpdump -ni any port 53` di server untuk mengonfirmasi paket tiba dan balasan keluar.
6. **Periksa RCODE & bendera:** Bedakan `REFUSED` (ACL diblokir), `NXDOMAIN` (catatan hilang/`$ORIGIN` salah), `SERVFAIL` (DNSSEC/hulu/delegasi lumpuh).
7. **Validasi konfigurasi & sintaks zona:** `named-checkconf -z` dan `named-checkzone -D <zone> <file>`.
8. **Verifikasi transfer zona & serial:** Bandingkan `dig @primary <zone> SOA +short` vs `dig @secondary <zone> SOA +short`.
9. **Periksa jam sistem:** `timedatectl status` (kemiringan jam >300 detik merusak TSIG; kemiringan yang lebih besar merusak DNSSEC `RRSIG`).
10. **Periksa log MAC:** `aa-status` / `dmesg | grep apparmor` (Debian) atau `ausearch -m avc -ts recent` (RHEL).

### Mode Kegagalan Umum
- **Titik tambahan yang hilang di file zona:** Menulis `ns1.example.internal` tanpa `.` menyebabkan BIND menambahkan `$ORIGIN`, menghasilkan `ns1.example.internal.example.internal.`.
- **Peningkatan serial SOA yang Terlupakan:** Sekunder tidak pernah menarik catatan yang diperbarui hingga serial benar-benar lebih besar dari serial saat ini.
- **Penolakan AppArmor/SELinux:** Menempatkan file zona di jalur non-standar (misalnya, `/etc/bind/custom/` atau `/opt/zones/`) memicu `permission denied` di `journalctl` meskipun `chmod 644`.

---

## 12. Keamanan

- **Mencegah Open Resolver (Amplifikasi DNS):** Jangan pernah izinkan `recursion yes;` dengan `allow-recursion { any; };` di server yang terhubung ke internet. Batasi rekursi hanya pada ACL internal tepercaya, atau pisahkan peran otoritatif dan rekursif ke server/IP berbeda.
- **Batasi Transfer Zona:** Tetapkan `allow-transfer { none; };` secara global di `options {}` dan izinkan hanya IP sekunder eksplisit yang diautentikasi melalui **TSIG (`hmac-sha256`)** per zona.
- **Nonaktifkan Pengungkapan Versi:** Atur `version "not disclosed";` di `options {}` untuk mencegah sidik jari melalui `dig @server version.bind CHAOS TXT`.
- **Pembatasan Nilai (RRL):** Konfigurasikan `rate-limit { responses-per-second 10; };` di server resmi untuk mengurangi refleksi DDoS.
- **Hak Istimewa & Isolasi Terkecil:** Dijalankan sebagai pengguna `bind`/`named` yang tidak memiliki hak istimewa; menerapkan profil AppArmor/SELinux; batasi `rndc` ke `127.0.0.1` dengan kunci HMAC 256-bit (`chmod 640 /etc/bind/rndc.key`).
- **DNSSEC:** Aktifkan `dnssec-validation auto;` di solver dan `dnssec-policy default;` di zona otoritatif.

---

## 13. Rekayasa Lanjutan

- **Ketersediaan Tinggi:**
  - **Resmi:** Primer tersembunyi + beberapa sekunder publik di belakang **IP Anycast** (BGP/OSPF ECMP), menggunakan `IXFR` + `NOTIFY` untuk konvergensi sub-detik.
  - **Rekursif:** Pasangan penyelesai aktif-aktif diumumkan melalui Anycast VIP atau VRRP (`keepalived`), menghindari penyeimbang beban stateful yang menghabiskan tabel koneksi pada UDP tingkat tinggi.
- **Penyetelan Performa:**
  - `max-cache-size` (default 90% RAM pada host khusus; turunkan misalnya `512M` pada host bersama untuk mencegah OOM).
  - `prefetch 2 9;` menyegarkan entri cache panas ketika TTL yang tersisa turun di bawah 10% (untuk TTL >= 9 detik), menghilangkan lonjakan latensi ekor yang hilang dari cache.
  - **Zona Kebijakan Respons (RPZ):** Menerapkan sinkholing DNS intelijen ancaman (`CNAME .` untuk `NXDOMAIN` atau mengalihkan ke taman bertembok) langsung di dalam `named` tanpa proxy eksternal.

---

## 14. Laboratorium Praktek (Fault-Injected)

1. **Tujuan Pembelajaran:** Menerapkan pasangan otoritatif BIND9 primer dan sekunder dengan zona maju/mundur, AXFR/IXFR yang diautentikasi TSIG, dan mendiagnosis kesalahan yang disuntikkan.
2. **Pengetahuan yang Diperlukan:** Jaringan Linux, `systemd`, `ss`, `dig`, sintaksis zona RFC 1035.
3. **Lingkungan yang Diperlukan:** Dua VM/kontainer Debian 12 atau Rocky 9 (`ns1`: `10.10.1.53/24`, `ns2`: `10.10.1.54/24`) plus klien (`10.10.1.10/24`).
4. **Topologi:**
   ```
   [Klien 10.10.1.10] --- (10.10.1.0/24) --- [ns1 10.10.1.53 (Utama)]
                                                  | (AXFR/IXFR + TSIG)
                                              [ns2 10.10.1.54 (Sekunder)]
   ```
5. **Rencana Pengalamatan & Penamaan:** Domain `lab.internal.`, kebalikan dari `1.10.10.in-addr.arpa.`.
6. **Kondisi Awal:** Kedua host telah menginstal `bind9`/`bind`, firewall mengizinkan TCP/UDP 53, jam disinkronkan (`chronyc tracking`).
7. **Tugas:**
   - Hasilkan kunci TSIG di `ns1`: `tsig-keygen -a hmac-sha256 xfer-key > /etc/bind/xfer.key` (salin dengan aman ke `ns2`).
   - Konfigurasikan `ns1` sebagai `primary` untuk `lab.internal` dan `1.10.10.in-addr.arpa` dengan `allow-transfer { key "xfer-key"; };` dan `also-notify { 10.10.1.54 key "xfer-key"; };`.
   - Konfigurasikan `ns2` sebagai `secondary` dengan `primaries { 10.10.1.53 key "xfer-key"; };`.
   - Tambahkan `web01 IN A 10.10.1.20` dan `20 IN PTR web01.lab.internal.`, tambahkan serial SOA, validasi dengan `named-checkconf -z`, dan jalankan `rndc reload`.
8. **Perilaku yang Diharapkan:** `ns2` menerima `NOTIFY`, menarik zona melalui IXFR/AXFR, menulis file sekunder, dan menjawab `dig @10.10.1.54 web01.lab.internal` dengan `flags: qr aa`.
9. **Perintah Verifikasi:**
   - `dig @10.10.1.53 lab.internal AXFR -k /etc/bind/xfer.key` (mengembalikan zona penuh).
   - `dig @10.10.1.54 -x 10.10.1.20 +short` -> `web01.lab.internal.`.
10. **Skenario Kegagalan (Injeksi Kesalahan):**
    - *Fault A:* Edit IP `web01` pada `ns1` tanpa menambah serial SOA, lalu `rndc reload`.
    - *Kesalahan B:* Hilangkan titik akhir pada `web01.lab.internal` di catatan `PTR` (`20 IN PTR web01.lab.internal`).
    - *Kesalahan C:* Rusak satu karakter dalam rahasia TSIG di `ns2`.
11. **Panduan Mengatasi Masalah Sistematis:**
    - Periksa `journalctl -u named -n 30` di `ns2` untuk kesalahan verifikasi `TSIG` (`BADSIG` -> Kesalahan C).
    - Bandingkan `dig @10.10.1.53 lab.internal SOA +short` vs `dig @10.10.1.54 lab.internal SOA +short` (serial identik meskipun telah diedit -> Kesalahan A).
    - Jalankan `dig @10.10.1.54 -x 10.10.1.20 +short` dan amati `web01.lab.internal.1.10.10.in-addr.arpa.` (dua kali lipat `$ORIGIN` -> Fault B).
12. **Pembersihan & Pemulihan:** Memulihkan serial yang valid, titik akhir, dan kunci TSIG yang cocok; jalankan `named-checkconf -z && rndc reload` di kedua node.
13. **Eksperimen Lebih Lanjut:** Konfigurasikan `view` yang memisahkan `10.10.1.10` dari `10.10.2.0/24`, dan aktifkan `dnssec-policy default;` di `lab.internal`.

---

## 15. Penilaian

| Tingkat | Tugas Penilaian |
| :--- | :--- |
| **Level 1 (Ingat)** | Jelaskan perbedaan antara flag `AA`, `RD`, dan `RA`, dan mengapa `CNAME` tidak dapat hidup berdampingan dengan `MX` di puncak zona. |
| **Level 2 (Pemahaman)** | Lacak pencarian berulang untuk `mail.example.org` dari `.` ke server resmi, yang mengidentifikasi di mana catatan lem diperlukan. |
| **Tingkat 3 (Aplikasi)** | Tulis cuplikan `named.conf` yang valid yang mendefinisikan `view` cakrawala terpisah dan zona primer/sekunder yang diautentikasi TSIG, dan validasi dengan `named-checkconf`. |
| **Level 4 (Analisis)** | Mengingat `dig` mengembalikan `SERVFAIL` dengan `+dnssec` dan `NOERROR` dengan `+cd`, diagnosis akar permasalahan dan verifikasi rantai DS/DNSKEY. |
| **Level 5 (Sintesis)** | Rancang arsitektur DNS otoritatif + rekursif Anycast multi-wilayah dengan pemfilteran RPZ, rollover kunci DNSSEC otomatis, dan pembaruan zona waktu henti nol. |

---

## 16. Referensi

- Mockapetris, P., **RFC 1034**: *Nama Domain - Konsep dan Fasilitas*, IETF, 1987.
- Mockapetris, P., **RFC 1035**: *Nama Domain - Implementasi dan Spesifikasi*, IETF, 1987.
- Ohta, M., **RFC 1995**: *Transfer Zona Tambahan dalam DNS*, IETF, 1996.
- Vixie, P., **RFC 1996**: *Mekanisme untuk Pemberitahuan Segera Perubahan Zona (DNS NOTIFY)*, IETF, 1996.
- Andrews, M., **RFC 2308**: *Caching Negatif Kueri DNS (DNS NCACHE)*, IETF, 1998.
- Arends, R., dkk., **RFC 4033/4034/4035**: *Pengenalan Keamanan DNS, Catatan Sumber Daya, dan Modifikasi Protokol*, IETF, 2005.
- Andrews, M., **RFC 5936**: *Protokol Transfer Zona DNS (AXFR)*, IETF, 2010.
- Dupont, F., dkk., **RFC 8945**: *Otentikasi Transaksi Kunci Rahasia untuk DNS (TSIG)*, IETF, 2020.
- Manual Referensi Administrator ISC BIND 9: `https://bind9.readthedocs.io/`
- Halaman manual Linux: `dig(1)`, `named(8)`, `named.conf(5)`, `named-checkconf(8)`, `named-checkzone(8)`, `rndc(8)`.
