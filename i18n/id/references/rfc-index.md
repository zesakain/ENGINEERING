---
i18n:
  source: references/rfc-index.md
  source_hash: 178b15a96d13
  status: translated
---

# Indeks RFC Terverifikasi (Domain D, E, F, J, L)

Indeks ini mengkatalogkan **Permintaan Komentar (RFC) IETF kanonik yang dipetakan ke Domain Akademi Teknik Sistem **D** (Jaringan), **E** (Firewall & Pemrosesan Paket), **F** (Layanan Inti), **J** (Teknik Keamanan), dan **L** (Sistem Terdistribusi & Cloud).

Semua tautan mengarah ke Pelacak Data IETF resmi (`https://datatracker.ietf.org/doc/html/rfcXXXX`).

---

## 1. IP, Pengalamatan, dan Subnetting (Domain D)

| RFC | Judul | Relevansi Utama |
| :--- | :--- | :--- |
| [RFC 791](https://datatracker.ietf.org/doc/html/rfc791) | Protokol Internet (IPv4) | Format header IPv4, TTL, fragmentasi, bidang protokol |
| [RFC 1918](https://datatracker.ietf.org/doc/html/rfc1918) | Alokasi Alamat untuk Internet Pribadi | `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` |
| [RFC 3021](https://datatracker.ietf.org/doc/html/rfc3021) | Menggunakan Awalan 31-Bit pada Tautan Point-to-Point IPv4 | Pengalamatan P2P `/31` tanpa pemborosan jaringan/siaran |
| [RFC 4632](https://datatracker.ietf.org/doc/html/rfc4632) | Perutean Antar-domain Tanpa Kelas (CIDR) | Perutean berbasis awalan, VLSM, agregasi rute |
| [RFC 6598](https://datatracker.ietf.org/doc/html/rfc6598) | Awalan IPv4 Cadangan IANA untuk Ruang Alamat Bersama | `100.64.0.0/10` (CGNAT) |
| [RFC 8200](https://datatracker.ietf.org/doc/html/rfc8200) | Protokol Internet, Spesifikasi Versi 6 (IPv6) | Header 40-byte tetap IPv6, header ekstensi, MTU minimum 1280-byte |
| [RFC 4291](https://datatracker.ietf.org/doc/html/rfc4291) | Arsitektur Pengalamatan IP Versi 6 | Unicast, multicast (`ff00::/8`), tautan-lokal (`fe80::/10`), loopback (`::1`) |
| [RFC 4193](https://datatracker.ietf.org/doc/html/rfc4193) | Alamat Unicast IPv6 Lokal Unik (ULA) | `fc00::/7` (`fd00::/8` ditetapkan secara lokal) |
| [RFC 5952](https://datatracker.ietf.org/doc/html/rfc5952) | Rekomendasi untuk Representasi Teks Alamat IPv6 | Aturan kompresi nol huruf kecil kanonik dan `::` |

---

## 2. ICMP, ARP, Neighbor Discovery, dan PMTUD (Domain D, E)

| RFC | Judul | Relevansi Utama |
| :--- | :--- | :--- |
| [RFC 792](https://datatracker.ietf.org/doc/html/rfc792) | Protokol Pesan Kontrol Internet (ICMPv4) | Permintaan/Balasan Gema, Tujuan Tak Terjangkau, Waktu Terlampaui |
| [RFC 4443](https://datatracker.ietf.org/doc/html/rfc4443) | Protokol Pesan Kontrol Internet (ICMPv6) | Paket Terlalu Besar (Tipe 2), Tujuan Tidak Terjangkau, Echo |
| [RFC 826](https://datatracker.ietf.org/doc/html/rfc826) | Protokol Resolusi Alamat Ethernet (ARP) | Resolusi IPv4-ke-MAC pada domain siaran L2 |
| [RFC 4861](https://datatracker.ietf.org/doc/html/rfc4861) | Neighbor Discovery untuk IP versi 6 (IPv6) | Permintaan & Iklan Router/Tetangga (menggantikan ARP) |
| [RFC 4862](https://datatracker.ietf.org/doc/html/rfc4862) | Konfigurasi Otomatis Alamat Tanpa Status IPv6 (SLAAC) | Pembuatan alamat host dari Iklan Router |
| [RFC 1191](https://datatracker.ietf.org/doc/html/rfc1191) | Jalur Penemuan MTU (IPv4) | `DF` bit + Fragmentasi ICMP Diperlukan penghindaran lubang hitam |
| [RFC 8201](https://datatracker.ietf.org/doc/html/rfc8201) | Jalur Penemuan MTU untuk IP versi 6 | Penanganan Paket ICMPv6 Terlalu Besar |

---

## 3. Lapisan Transportasi: TCP & UDP (Domain D, E)

| RFC | Judul | Relevansi Utama |
| :--- | :--- | :--- |
| [RFC 768](https://datatracker.ietf.org/doc/html/rfc768) | Protokol Datagram Pengguna (UDP) | Transportasi header 8-byte tanpa koneksi |
| [RFC 9293](https://datatracker.ietf.org/doc/html/rfc9293) | Protokol Kontrol Transmisi (TCP) | Menggabungkan mesin status TCP, jabat tangan 3 arah, kontrol aliran/kemacetan (usang RFC 793) |
| [RFC 7323](https://datatracker.ietf.org/doc/html/rfc7323) | Ekstensi TCP untuk Kinerja Tinggi | Penskalaan Jendela dan Stempel Waktu untuk tautan BDP tinggi |

---

## 4. DNS, DNSSEC, DHCP, dan NTP (Domain F)

| RFC | Judul | Relevansi Utama |
| :--- | :--- | :--- |
| [RFC 1034](https://datatracker.ietf.org/doc/html/rfc1034) | Nama Domain - Konsep dan Fasilitas | Ruang nama hierarki, delegasi, resolusi rekursif vs. iteratif |
| [RFC 1035](https://datatracker.ietf.org/doc/html/rfc1035) | Nama Domain - Implementasi dan Spesifikasi | Format kabel, tipe RR (`A`, `NS`, `CNAME`, `SOA`, `PTR`, `MX`), port UDP/TCP 53 |
| [RFC 6891](https://datatracker.ietf.org/doc/html/rfc6891) | Mekanisme Ekstensi untuk DNS (EDNS(0)) | `OPT` pseudo-RR, muatan UDP >512 byte, DNSSEC OK (`DO`) bit |
| [RFC 4033](https://datatracker.ietf.org/doc/html/rfc4033) | Pengenalan dan Persyaratan Keamanan DNS | Model ancaman DNSSEC dan validasi jangkar kepercayaan |
| [RFC 4034](https://datatracker.ietf.org/doc/html/rfc4034) | Catatan Sumber Daya untuk Ekstensi Keamanan DNS | Format rekaman `RRSIG`, `DNSKEY`, `DS`, `NSEC` |
| [RFC 4035](https://datatracker.ietf.org/doc/html/rfc4035) | Modifikasi Protokol untuk Ekstensi Keamanan DNS | Validasi pemecah masalah dan aturan penandatanganan |
| [RFC 7858](https://datatracker.ietf.org/doc/html/rfc7858) | DNS melalui Keamanan Lapisan Transportasi (DoT) | DNS terenkripsi melalui TLS (`853/tcp`) |
| [RFC 8484](https://datatracker.ietf.org/doc/html/rfc8484) | Kueri DNS melalui HTTPS (DoH) | DNS terenkripsi yang dienkapsulasi dalam HTTPS |
| [RFC 2131](https://datatracker.ietf.org/doc/html/rfc2131) | Protokol Konfigurasi Host Dinamis (DHCPv4) | Siklus hidup sewa DORA, opsi, agen relai |
| [RFC 8415](https://datatracker.ietf.org/doc/html/rfc8415) | Protokol Konfigurasi Host Dinamis untuk IPv6 (DHCPv6) | Pengalamatan IPv6 stateful dan delegasi awalan |
| [RFC 5905](https://datatracker.ietf.org/doc/html/rfc5905) | Protokol Waktu Jaringan Versi 4 (NTPv4) | Strata jam, algoritma disiplin, `123/udp` |

---

## 5. TLS, X.509 PKI, SSH, dan LDAP (Domain F, J)

| RFC | Judul | Relevansi Utama |
| :--- | :--- | :--- |
| [RFC 8446](https://datatracker.ietf.org/doc/html/rfc8446) | Protokol Keamanan Lapisan Transportasi (TLS) Versi 1.3 | Jabat tangan 1-RTT, kerahasiaan penerusan, sandi khusus AEAD |
| [RFC 5246](https://datatracker.ietf.org/doc/html/rfc5246) | Protokol Keamanan Lapisan Transportasi (TLS) Versi 1.2 | Garis dasar kompatibilitas lama |
| [RFC 5280](https://datatracker.ietf.org/doc/html/rfc5280) | Sertifikat Internet X.509 PKI dan Profil CRL | SAN, Batasan Dasar, Penggunaan Kunci, validasi jalur |
| [RFC 6960](https://datatracker.ietf.org/doc/html/rfc6960) | Protokol Status Sertifikat Online (OCSP) | Pemeriksaan pencabutan sertifikat secara real-time |
| [RFC 8555](https://datatracker.ietf.org/doc/html/rfc8555) | Lingkungan Manajemen Sertifikat Otomatis (ACME) | Penerbitan sertifikat `http-01` / `dns-01` otomatis |
| [RFC 4251](https://datatracker.ietf.org/doc/html/rfc4251) | Arsitektur Protokol Secure Shell (SSH) | Model keamanan SSH (dipasangkan dengan RFC 4252, 4253, 4254) |
| [RFC 4510](https://datatracker.ietf.org/doc/html/rfc4510) | LDAP: Peta Jalan Spesifikasi Teknis | Spesifikasi payung untuk LDAPv3 |
| [RFC 4511](https://datatracker.ietf.org/doc/html/rfc4511) | LDAP: Protokol | Ikat, Cari, Ubah, Bandingkan operasi |
| [RFC 4513](https://datatracker.ietf.org/doc/html/rfc4513) | LDAP: Metode Otentikasi dan Mekanisme Keamanan | `StartTLS` (`389/tcp`), SASL, keamanan ikatan sederhana |

---

## 6. Email: SMTP, IMAP, SPF, DKIM, dan DMARC (Domain F)

| RFC | Judul | Relevansi Utama |
| :--- | :--- | :--- |
| [RFC 5321](https://datatracker.ietf.org/doc/html/rfc5321) | Protokol Transfer Surat Sederhana (SMTP) | Amplop (`MAIL FROM`, `RCPT TO`), semantik relai MTA |
| [RFC 5322](https://datatracker.ietf.org/doc/html/rfc5322) | Format Pesan Internet | Header email (`From`, `Subject`, `Date`) dan sintaksis isi |
| [RFC 8314](https://datatracker.ietf.org/doc/html/rfc8314) | Cleartext Dianggap Usang: Penggunaan TLS untuk Email | TLS implisit pada `465/tcp` (pengiriman) dan `993/tcp` (IMAPS) |
| [RFC 9051](https://datatracker.ietf.org/doc/html/rfc9051) | Protokol Akses Pesan Internet (IMAP) - Versi 4rev2 | Akses kotak surat IMAP modern (memperbarui RFC 3501 IMAP4rev1) |
| [RFC 7208](https://datatracker.ietf.org/doc/html/rfc7208) | Kerangka Kebijakan Pengirim (SPF) | Mengotorisasi pengiriman IP MTA melalui catatan DNS `TXT` |
| [RFC 6376](https://datatracker.ietf.org/doc/html/rfc6376) | Tanda Tangan Email Teridentifikasi DomainKeys (DKIM) | Penandatanganan kriptografi header dan isi email |
| [RFC 7489](https://datatracker.ietf.org/doc/html/rfc7489) | DMARC | Kebijakan penyelarasan (`p=none/quarantine/reject`) atas SPF dan DKIM |

---

## 7. HTTP, Routing, Overlay, dan IPsec (Domain D, F, L)

| RFC | Judul | Relevansi Utama |
| :--- | :--- | :--- |
| [RFC 9110](https://datatracker.ietf.org/doc/html/rfc9110) | Semantik HTTP | Metode, kode status, header, caching, negosiasi konten |
| [RFC 9112](https://datatracker.ietf.org/doc/html/rfc9112) | HTTP/1.1 | Sintaks kawat, transfer terpotong, koneksi persisten |
| [RFC 9113](https://datatracker.ietf.org/doc/html/rfc9113) | HTTP/2 | Pembingkaian biner multipleks, kompresi header HPACK |
| [RFC 9114](https://datatracker.ietf.org/doc/html/rfc9114) | HTTP/3 | Semantik HTTP melalui QUIC |
| [RFC 4271](https://datatracker.ietf.org/doc/html/rfc4271) | Protokol Gerbang Perbatasan 4 (BGP-4) | Perutean vektor jalur antar-AS, `179/tcp` |
| [RFC 2328](https://datatracker.ietf.org/doc/html/rfc2328) | OSPF Versi 2 | IGP status tautan IPv4 (SPF / Dijkstra) |
| [RFC 5340](https://datatracker.ietf.org/doc/html/rfc5340) | OSPF untuk IPv6 (OSPFv3) | Perutean status tautan untuk IPv6 |
| [RFC 4301](https://datatracker.ietf.org/doc/html/rfc4301) | Arsitektur Keamanan untuk Protokol Internet (IPsec) | AH, ESP, Asosiasi Keamanan (SA), SPD |
| [RFC 7296](https://datatracker.ietf.org/doc/html/rfc7296) | Protokol Pertukaran Kunci Internet Versi 2 (IKEv2) | Negosiasi kunci IPSec otomatis (`500/udp`, `4500/udp`) |
| [RFC 7348](https://datatracker.ietf.org/doc/html/rfc7348) | Jaringan Area Lokal Virtual yang Dapat Diperluas (VXLAN) | Enkapsulasi UDP L2-over-L3 (`4789/udp`) |

> **Catatan tentang WireGuard:** WireGuard bukan RFC IETF; spesifikasi kanoniknya adalah makalah protokol formal oleh Jason A. Donenfeld (*"WireGuard: Next Generation Kernel Network Tunnel"*, NDSS 2017) dan implementasi kernel Linux (`net/wireguard`).
