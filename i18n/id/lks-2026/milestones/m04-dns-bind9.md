---
i18n:
  source: lks-2026/milestones/m04-dns-bind9.md
  source_hash: 42b3bc225482
  status: translated
---

# Milestone 04: DNS Resmi & Rekursif dengan BIND 9 (`bind9`)

**Target Host**: `int-mail.nusantara.id` (`10.0.1.10/24`, `NET-INT` `vmbr3`)  
**OS Utama**: Debian 12 (Bookworm) — dengan catatan setara RHEL 9 / Rocky 9  
**Layanan**: `named` (paket `bind9`) di `UDP/TCP 53` dan `TCP 953` (`rndc`)

---

## A. Tujuan Pembelajaran

Pada akhir pencapaian ini, Anda akan dapat merancang, menerapkan, memvalidasi, dan memecahkan masalah server DNS **BIND 9** yang otoritatif dan penerusan rekursif di Debian 12 (`int-mail.nusantara.id`, `10.0.1.10/24`) untuk domain `nusantara.id` dan zona pembalikan IPv4 terkait (`1.0.10.in-addr.arpa` dan `2.0.10.in-addr.arpa`). Anda akan menguasai tata bahasa file zona RFC 1035, sintaks blok gaya C `named.conf`, validasi pra-penerbangan `named-checkconf` dan `named-checkzone`, analisis kueri tingkat kabel `dig`, dan diagnosis kegagalan terstruktur.

---

## B. Prasyarat & Konteks Topologi

### Prasyarat
- Selesai **Pencapaian 00–03**: Perutean multi-homed di `fw.nusantara.id` (`vmbr1`–`vmbr4`), jaringan Linux (`ip`, `ss`), dan kemampuan jangkauan antar zona di `NET-INT`, `NET-DMZ`, dan `NET-WAN`.
- Pemahaman subnetting CIDR IPv4 (`/24`), semantik transport UDP vs. TCP, dan urutan resolusi `/etc/resolv.conf` / `/etc/nsswitch.conf`.

### LKS 2026 Jaringan & Topologi DNS

```text
                   [ NET-WAN (vmbr2: 200.200.200.0/24) ]
                    client (200.200.200.100)  |  fw WAN (200.200.200.254 = www.nusantara.id)
                                              |
                                       +------+------+
                                       |     fw      | (VM 100)
                                       +------+------+
             +--------------------------------+--------------------------------+
             | NET-INT (vmbr3: 10.0.1.0/24)                                    | NET-DMZ (vmbr4: 10.0.2.0/24)
             | gw: 10.0.1.254                                                  | gw: 10.0.2.254
   +---------+---------+                                             +---------+---------+
   | int-mail (VM 101) |                                             | web-lb (VM 102)   | 10.0.2.10
   | 10.0.1.10         |                                             +-------------------+
   | Roles:            |                                             | web-01 (VM 103)   | 10.0.2.11
   | - BIND9 (DNS)     |                                             +-------------------+
   | - OpenLDAP        |                                             | web-02 (VM 104)   | 10.0.2.12
   | - Root CA         |                                             +-------------------+
   | - Postfix/Dovecot |
   +-------------------+
```


Semua host internal di `NET-INT` (`10.0.1.0/24`) dan `NET-DMZ` (`10.0.2.0/24`) menanyakan `10.0.1.10` (`int-mail.nusantara.id`) untuk resolusi resmi `nusantara.id` dan pencarian terbalik.

---

## C. Sejarah, Terminologi & Standar

### Sejarah Singkat
Sistem Nama Domain (DNS) dirancang oleh Paul Mockapetris pada tahun 1983 (RFC 882, RFC 883) dan distandarisasi pada tahun 1987 dalam **RFC 1034** (konsep/fasilitas) dan **RFC 1035** (implementasi/spesifikasi) untuk menggantikan file `HOSTS.TXT` monolitik yang didistribusikan secara terpusat yang dikelola oleh SRI-NIC. **BIND** (Berkeley Internet Name Domain) berasal dari UC Berkeley pada awal tahun 1980an dan sekarang dikelola oleh Internet Systems Consortium (ISC). BIND 9 (dirilis pada tahun 2000) adalah penulisan ulang arsitektur lengkap yang mendukung DNSSEC, IPv6, tampilan, dan I/O multithread.

### Primitif Arsitektur dan Hierarki
Menyelesaikan identitas jaringan secara andal menuntut pemahaman tentang bagaimana BIND 9 menavigasi namespace DNS terdistribusi global:
- **Otoritas Terdelegasi (`Zone`)**: Cabang dari pohon domain global yang dibatasi secara administratif yang catatannya disimpan dan dikelola secara otoritatif pada server nama primer dan sekunder yang ditunjuk.
- **Fully Qualified Domain Names (`FQDN`)**: Pengidentifikasi domain yang jelas dan tegas yang diakhiri dengan titik akar (`int-mail.nusantara.id.`). Titik di akhir memberi tahu penyelesai bahwa kueri bersifat absolut, melewati daftar pencarian penyelesai lokal (`/etc/resolv.conf`).
- **Resource Records (`RR`)**: Tupel data atom dari basis data DNS, yang diformat secara ketat sebagai: `owner TTL class type RDATA`.
- **Flag Jawaban Otoritatif (`aa`)**: Flag biner yang dikembalikan dalam header respons DNS yang mengonfirmasi bahwa server nama yang menjawab secara langsung meng-host file zona alih-alih mengembalikan respons yang di-cache atau ditebak.
- **Mode Kueri Rekursif vs. Iteratif**: Dalam mode **Rekursif** (flag `rd`), klien stub mendelegasikan tanggung jawab resolusi penuh ke penyelesai caching lokal. Dalam mode **Iteratif**, penyelesai menanyakan server nama root, TLD, dan otoritatif langkah demi langkah, mengikuti rujukan delegasi (catatan `NS`) hingga mencapai jawaban otoritatif.
- **Glue Records**: Catatan alamat `A` atau `AAAA` bootstrap yang sangat penting untuk server nama yang berada di dalam zona domain yang sama dengan yang dikelolanya, mencegah loop ketergantungan melingkar yang tidak dapat diselesaikan selama pencarian delegasi.
- **Hierarki Pemetaan Terbalik (`in-addr.arpa`)**: Pohon domain khusus yang membalik oktet IPv4 (`10.1.0.10.in-addr.arpa`) untuk memetakan alamat jaringan mentah kembali ke nama host FQDN melalui catatan `PTR`.
- **Caching Negatif (`RFC 2308`)**: Caching kegagalan resolusi negatif (`NXDOMAIN` atau `NODATA`) oleh resolver selama interval yang ditentukan oleh bidang TTL minimum catatan SOA zona.

### Standar yang Mengatur
- **RFC 1034 / RFC 1035**: Arsitektur DNS inti, format kabel, dan format file zona master.
- **RFC 1912**: Kesalahan Operasional dan Konfigurasi DNS Umum (pengatur waktu SOA, aturan `CNAME`, konvensi `PTR`).
- **RFC 2181**: Klarifikasi Spesifikasi DNS (aturan label, eksklusivitas `CNAME`).
- **RFC 2308**: Caching Negatif Kueri DNS (mendefinisikan ulang kolom terakhir SOA sebagai TTL cache negatif).

---

## D. Konsep Inti & Fundamental

### 1. Pohon Namespace DNS
DNS adalah pohon terbalik yang berakar pada `.` (zona akar). Setiap label memiliki hingga 63 oktet, dan nama domain lengkap hingga 255 oktet.
- Hirarki maju: `.` → `id.` → `nusantara.id.` → `int-mail.nusantara.id.`
- Hierarki IPv4 terbalik: `.` → `arpa.` → `in-addr.arpa.` → `10.in-addr.arpa.` → `1.0.10.in-addr.arpa.` → `10.1.0.10.in-addr.arpa.`

### 2. Jenis Resource Record (RR) yang Digunakan pada LKS 2026
| Ketik | Tujuan | Aturan Utama |
| :--- | :--- | :--- |
| **`SOA`** | Mulainya Otoritas | Tepat satu per zona, selalu RR pertama. Mendefinisikan NS primer, email admin, serial, dan pengatur waktu. |
| **`NS`** | Server Nama | Mendelegasikan atau mendeklarasikan server nama resmi untuk zona tersebut. Target **harus** berupa nama host `A`/`AAAA`, bukan IP atau `CNAME`. |
| **`A`** | Alamat IPv4 | Memetakan nama host ke alamat IPv4 32-bit. |
| **`CNAME`** | Nama Kanonik | Membuat alias yang menunjuk ke nama domain lain. **Aturan RFC 1912/2181**: Nama pemilik `CNAME` tidak dapat hidup berdampingan dengan jenis RR lainnya (kecuali DNSSEC `RRSIG`/`NSEC`) di node yang sama. |
| **`MX`** | Penukar Surat | Menentukan prioritas server email (bilangan bulat lebih rendah = preferensi lebih tinggi) dan nama host target (harus ditetapkan ke `A`/`AAAA`, bukan `CNAME`). |
| **`PTR`** | Penunjuk | Memetakan nama DNS terbalik (`<octet>.<zone>.in-addr.arpa.`) kembali ke FQDN kanonik. |

### 3. UDP vs. TCP pada Port 53
- **UDP/53**: Default untuk kueri dan respons standar hingga 512 byte (RFC 1035) atau lebih besar dengan **EDNS0** (`OPT` pseudo-RR, RFC 6891, biasanya 1232 byte dalam BIND 9 modern untuk menghindari fragmentasi IP).
- **TCP/53**: Digunakan secara otomatis ketika respons menyetel bit **TC (Terpotong)**, dan wajib untuk transfer zona (`AXFR`/`IXFR`). Firewall harus mengizinkan **keduanya** `UDP/53` dan `TCP/53`.

---

## E. Arsitektur Sistem & Aliran Data

### BIND 9 (`named`) Aliran Internal

```mermaid
flowchart LR
    Client["Client (dig / stub resolver)"] -->|"1. Query: A www.int.nusantara.id (UDP/53)"| Socket["named Socket Listener (10.0.1.10:53)"]
    Socket --> ACL{"2. allow-query / allow-recursion ACL"}
    ACL -->|"Denied"| Refused["Return REFUSED"]
    ACL -->|"Allowed"| ZoneCheck{"3. Local Authoritative Zone?"}
    ZoneCheck -->|"Yes: nusantara.id"| ZoneDB["In-Memory Red-Black Tree (Zone RRs)"]
    ZoneDB -->|"CNAME www.int -> web-lb"| Chase["Internal CNAME Chase"]
    Chase -->|"Return CNAME + A 10.0.2.10 (aa=1)"| Client
    ZoneCheck -->|"No (External Domain)"| Cache{"4. Cache Hit?"}
    Cache -->|"Yes"| Client
    Cache -->|"No"| Forwarder["Forwarders / Root Hints"]
    Forwarder -->|"Iterative Lookup"| Client
```


### Zona & Tata Letak File di Debian 12
Pada Debian 12 (`bind9`), konfigurasi dimodulasi di bawah `/etc/bind/`:
- `/etc/bind/named.conf` — Titik masuk tingkat atas; `include`s tiga file di bawah ini.
- `/etc/bind/named.conf.options` — Blok `options { ... };` global (mendengarkan alamat, ACL, rekursi, penerus, DNSSEC).
- `/etc/bind/named.conf.local` — Deklarasi `zone "..." { ... };` otoritatif lokal (`nusantara.id`, `1.0.10.in-addr.arpa`, `2.0.10.in-addr.arpa`).
- `/etc/bind/named.conf.default-zones` — Zona petunjuk RFC 1918 / localhost / root bawaan.
- `/etc/bind/zones/` (atau `/var/lib/bind/`) — File master zona (`db.nusantara.id`, `db.10.0.1`, `db.10.0.2`).

> [!CATATAN]
> **Debian vs. keluarga RHEL**: Debian menggunakan `/etc/bind/named.conf`, dijalankan sebagai pengguna `bind`, dan AppArmor membatasi `named` untuk membaca `/etc/bind/**` dan menulis `/var/cache/bind/**` dan `/var/lib/bind/**`. RHEL 9 / Rocky 9 menggunakan `/etc/named.conf`, menyimpan file zona di `/var/named/`, dijalankan sebagai pengguna `named`, dan menerapkan SELinux (`named_t`, `named_zone_t`).

---

## F. Mekanisme Internal & Interaksi Kernel/Daemon

1. **Proses & Penurunan Hak Istimewa**: `systemd` memulai `/usr/sbin/named -f -u bind` (mode latar depan `-f` dengan `Type=exec` atau `notify`). `named` mengikat port istimewa `53` dan `127.0.0.1:953` sebagai `root` (atau melalui `CAP_NET_BIND_SERVICE`), lalu melepaskan hak istimewa ke UID/GID `bind`.
2. **Model Pekerja Multithread**: `named` memunculkan satu thread pendengar/pekerja soket UDP/TCP per inti CPU (`-n` / `nproc`) menggunakan `epoll` di Linux dan `SO_REUSEPORT` sehingga beberapa thread menerima kueri secara bersamaan tanpa pertentangan kunci.
3. **RBT Dalam Memori (Pohon Merah-Hitam)**: Saat memulai atau memuat ulang, `named` mem-parsing file zona ASCII ke dalam Pohon Merah-Hitam dalam memori untuk pencarian label $O(\log n)$. File zona pada disk **tidak pernah** dikonsultasikan per kueri.
4. **AppArmor / Kernel Socket Buffer**: Pada Debian 12, `/etc/apparmor.d/usr.sbin.named` membatasi akses sistem file. Menempatkan file zona khusus di `/etc/bind/zones/` (hanya-baca) berfungsi dengan baik; menempatkannya di jalur sewenang-wenang seperti `/opt/` akan gagal dengan `permission denied` meskipun UNIX `chmod` adalah `777`.

---

## G. Anatomi Komando

Setiap perintah utama dalam pencapaian ini dianalisis di seluruh **10 Bagian Pedagogi Perintah (A–J)**.

### Perintah 1: `named-checkconf` (Konfigurasi BIND 9 & Validator Beban Zona)

#### A. Masalah & Motivasi
Memulai ulang atau memuat ulang `named` dengan titik koma yang hilang (`;`) atau kurung kurawal tidak tertutup (`}`) di `named.conf` menyebabkan daemon membatalkan startup atau menolak memuat ulang—menghapus resolusi DNS untuk seluruh infrastruktur `NET-INT` dan `NET-DMZ`. `named-checkconf` menjalankan parser BIND sendiri *sebelum* menyentuh daemon aktif.

#### B. Identitas Perintah
- **Biner**: `/usr/sbin/named-checkconf` (bagian dari `bind9-utils` / `bind9` di Debian; `bind` di RHEL).
- **Mekanisme**: Tautan ke `libisc` / `libisccfg` / `libdns`—library parser dan kompiler zona yang sama persis dengan yang digunakan oleh `named` itu sendiri.
- **Hak Istimewa**: Memerlukan izin baca pada `/etc/bind/named.conf` dan (saat `-z` digunakan) pada semua file zona (grup `root` atau `bind`).

#### C. Tata Bahasa Sintaks

```text
named-checkconf [-h] [-j] [-p] [-t DIRECTORY] [-v] [-z] [filename]
```


#### D. Penjelasan Token demi Token

```bash
sudo named-checkconf -z /etc/bind/named.conf
```


| Token / Karakter | Kategori | Arti & Efek Shell/Kernel |
| :--- | :--- | :--- |
| `sudo` | Pembungkus Hak Istimewa | Memastikan akses baca ke file zona `root:bind` `0640`. |
| `named-checkconf` | Biner | Memanggil `/usr/sbin/named-checkconf`. |
| `-z` | Bendera Beban Zona | Memaksa `named-checkconf` untuk juga mengurai dan mengkompilasi setiap file zona `type primary` (`master`) yang direferensikan di `named.conf`. Tanpa `-z`, hanya sintaks `named.conf` yang dicentang! |
| `/etc/bind/named.conf` | Jalur File Arg | File konfigurasi root (`/` memisahkan direktori). Defaultnya adalah `/etc/bind/named.conf` di Debian (`/etc/named.conf` di RHEL) jika dihilangkan. |

#### E. Analisis Keputusan Rekayasa
- **Mengapa `-z` tidak dapat dinegosiasikan**: File `named.conf` bisa 100% valid secara sintaksis saat menunjuk ke file zona yang hilang atau rusak (`db.nusantara.id`). Tanpa `-z`, `named-checkconf` keluar dari `0`, dan `named` masih gagal melayani zona tersebut.

#### F. Semantik I/O
- **Stdout**: Diam pada kesuksesan tanpa `-z`; dengan `-z`, mencetak `zone nusantara.id/IN: loaded serial 2026010101` untuk setiap zona yang dimuat.
- **Stderr**: Diagnostik `filename:line: error` yang tepat (mis., `/etc/bind/named.conf.local:12: missing ';' before '}'`).
- **Kode Keluar**: `0` = konfigurasi yang valid (dan semua zona dimuat dengan bersih jika `-z`); `1` = sintaksis, file tidak ditemukan, atau kesalahan pemuatan zona.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
sudo named-checkconf -z /etc/bind/named.conf
```

Diharapkan: Tiga baris `loaded serial` untuk `nusantara.id`, `1.0.10.in-addr.arpa`, dan `2.0.10.in-addr.arpa` (ditambah zona default) dan kode keluar `0`.

#### H. Variasi & Contoh Kontra
- **Buang konfigurasi gabungan yang efektif**: `sudo named-checkconf -p` (mencetak seluruh konfigurasi yang diperluas `include` dengan komentar dihilangkan—bagus untuk audit).
- **Contoh tandingan**: Menjalankan `named-checkconf` *tanpa* `-z` setelah diedit `db.nusantara.id` akan keluar dari `0` meskipun `db.nusantara.id` mengalami tabrakan `CNAME` yang fatal.

#### I. Verifikasi & Pemecahan Masalah
- Selalu jalankan `sudo named-checkconf -z` sebelum `sudo rndc reload` atau `sudo systemctl reload named`.

#### J. Penemuan & Transfer
- `man named-checkconf`, `named-checkconf -h`

---

### Perintah 2: `named-checkzone` (Validator Semantik File Zona RFC 1035)

#### A. Masalah & Motivasi
File zona berisi jebakan semantik halus—titik akhir yang hilang (`.`), tabrakan `CNAME` + `A`, karakter tidak valid (`_`) di nama host, atau data `MX` yang mengarah ke IP—yang melanggar RFC 1035/1912/2181. `named-checkzone` memvalidasi file zona tunggal secara terpisah dengan penerapan RFC yang ketat sebelum `named` memuatnya.

#### B. Identitas Perintah
- **Biner**: `/usr/sbin/named-checkzone` (bagian dari `bind9-utils` di Debian; `bind` di RHEL).
- **Mekanisme**: Mengompilasi file zona ASCII ke dalam `dns_db` Pohon Merah-Hitam dalam memori menggunakan `$ORIGIN` yang disediakan dan menjalankan pemeriksaan semantik.

#### C. Tata Bahasa Sintaks

```text
named-checkzone [-d] [-k fail|warn|ignore] [-m fail|warn|ignore] [-n fail|warn|ignore] <zonename> <filename>
```


#### D. Penjelasan Token demi Token

```bash
sudo named-checkzone -k fail -m fail nusantara.id /etc/bind/zones/db.nusantara.id
```


| Token / Karakter | Kategori | Arti & Efek Shell/Kernel |
| :--- | :--- | :--- |
| `named-checkzone` | Biner | Memanggil `/usr/sbin/named-checkzone`. |
| `-k fail` | Bendera Periksa Nama | Menerapkan aturan karakter nama host RFC 1123 (`[a-zA-Z0-9-]`) pada nama pemilik `A`/`AAAA`/`MX`; `fail` mengubah pelanggaran (seperti garis bawah) menjadi kode keluar `1`, bukan peringatan. |
| `-m fail` | Periksa-Bendera MX | Memverifikasi target `MX` adalah nama host yang valid (bukan IP mentah); `fail` dibatalkan dengan keluar `1` karena pelanggaran. |
| `nusantara.id` | Arg Posisi 1 | `zonename` (`$ORIGIN`) digunakan untuk memperluas `@` dan nama relatif. **Harus cocok dengan `zone "..."` di `named.conf`.** |
| `/etc/bind/zones/db.nusantara.id` | Arg Posisi 2 | Jalur ke file zona master pada disk. |

#### E. Analisis Keputusan Rekayasa
- **Mengapa `-k fail -m fail`?**: Secara default, `named-checkzone` hanya *memperingatkan* pada masalah `check-names` / `MX` tertentu. Mengubah peringatan menjadi kegagalan besar (`fail`) menangkap nama host mail/TLS yang rusak di CI/CD atau pemeriksaan pra-muat ulang.

#### F. Semantik I/O
- **Stdout**: `zone nusantara.id/IN: loaded serial 2026010101` diikuti oleh `OK`.
- **Kesalahan Stderr / Stdout**: `dns_master_load: ...: CNAME and other data` atau `has no address records (A or AAAA)`.
- **Kode Keluar**: `0` = zona valid; `1` = kesalahan sintaksis atau semantik.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
sudo named-checkzone -k fail -m fail nusantara.id /etc/bind/zones/db.nusantara.id
```

Diharapkan: `OK` dan kode keluar `0`.

#### H. Variasi & Contoh Kontra
- **Pemeriksaan zona terbalik**: `sudo named-checkzone 1.0.10.in-addr.arpa /etc/bind/zones/db.10.0.1`
- **Contoh tandingan**: Meneruskan `int-mail.nusantara.id` dan bukan `nusantara.id` sebagai `<zonename>` menyebabkan `@` meluas ke `int-mail.nusantara.id.`, sehingga menghasilkan kesalahan di luar zona palsu untuk `web-lb`.

#### I. Verifikasi & Pemecahan Masalah
- Jika `named-checkzone` melaporkan `NS '...' has no address records (A or AAAA)`, periksa apakah ada `.` tambahan yang hilang pada target `NS` atau catatan `A` yang hilang.

#### J. Penemuan & Transfer
- `man named-checkzone`, `named-checkzone -h`

---

### Perintah 3: `dig` (Penggerek Informasi Domain)

#### A. Masalah & Motivasi
Alat seperti `ping` atau `curl` menggunakan `glibc` (`hosts: files dns`), yang menyembunyikan apakah jawaban berasal dari `/etc/hosts`, cache lama, atau BIND 9—dan menyembunyikan tanda header DNS (`aa`, Bagian `rd`, `ra`), `RCODE` (`NXDOMAIN` vs `REFUSED` vs `SERVFAIL`), dan `AUTHORITY`/`ADDITIONAL`. `dig` melewati `nsswitch.conf` dan menerjemahkan paket kabel DNS mentah.

#### B. Identitas Perintah
- **Biner**: `/usr/bin/dig` (bagian dari `bind9-dnsutils` di Debian; `bind-utils` di RHEL).
- **Mekanisme**: Membuat kueri kabel DNS mentah (`RFC 1035` + `EDNS0`), mengirimkannya melalui `UDP/53` (atau `TCP/53` dengan `+tcp`), dan mem-parsing respons biner.
- **Hak Istimewa**: Tidak Memiliki Hak Istimewa.

#### C. Tata Bahasa Sintaks

```text
dig [@server] [name] [type] [+queryopt...] [-x addr]
```


#### D. Penjelasan Token demi Token

```bash
dig @10.0.1.10 www.int.nusantara.id A +noall +answer +authority
```


| Token / Karakter | Kategori | Arti & Efek Shell/Kernel |
| :--- | :--- | :--- |
| `dig` | Biner | Memanggil `/usr/bin/dig`. |
| `@10.0.1.10` | Server Sasaran (`@`) | `@` menimpa `/etc/resolv.conf` dan mengirimkan kueri langsung ke `10.0.1.10:53`. |
| `www.int.nusantara.id` | `QNAME` | Nama domain sedang ditanyakan. |
| `A` | `QTYPE` | Meminta catatan IPv4 `A` (juga `NS`, `MX`, `CNAME`, `PTR`, `SOA`, `TXT`). |
| `+noall` | Pengubah Tampilan (`+`) | Menekan semua bagian keluaran (`HEADER`, `QUESTION`, `ANSWER`, `AUTHORITY`, `ADDITIONAL`, `STATS`). |
| `+answer` | Pengubah Tampilan | Hanya mengaktifkan kembali `ANSWER SECTION`. |
| `+authority` | Pengubah Tampilan | Mengaktifkan kembali `AUTHORITY SECTION` (mengungkapkan `NS` atau `SOA` di `NXDOMAIN`). |

#### E. Analisis Keputusan Rekayasa
- **Mengapa `dig` dan bukan `nslookup` atau `host`?**: `dig` menampilkan flag header DNS yang tepat (`qr aa rd ra`), ukuran buffer UDP `EDNS0`, `RCODE`, dan catatan SOA `AUTHORITY`, menjadikannya standar industri untuk proses debug DNS penyebab utama.
- **Mengapa `@10.0.1.10`?**: Membuktikan server BIND 9 sendiri bekerja secara independen dari `/etc/resolv.conf` di klien.

#### F. Semantik I/O
- **Stdout**: Bagian paket DNS yang diformat (atau `RDATA` mentah dengan `+short`).
- **Stderr**: Kesalahan jaringan/soket (`;; connection timed out; no servers could be reached`).
- **Kode Keluar**: `0` = Respons DNS diterima (**meskipun `RCODE` adalah `NXDOMAIN`, `SERVFAIL`, atau `REFUSED`!**); `1` = kesalahan penggunaan; `9` = tidak ada balasan / batas waktu jaringan habis; `10` = kesalahan internal.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
dig @10.0.1.10 www.int.nusantara.id A +noall +answer +authority
```

Diharapkan: `www.int.nusantara.id. 3600 IN CNAME web-lb.nusantara.id.` diikuti oleh `web-lb.nusantara.id. 3600 IN A 10.0.2.10`.

#### H. Variasi & Contoh Kontra
- **Pencarian terbalik**: `dig @10.0.1.10 -x 10.0.2.10 +short` (menulis ulang IP menjadi `10.2.0.10.in-addr.arpa` `PTR`).
- **Paksa TCP/53**: `dig @10.0.1.10 nusantara.id AXFR +tcp`
- **Contoh tandingan**: Memeriksa `$? -eq 0` dalam skrip setelah `dig` **tidak** membuktikan bahwa domain terselesaikan—`dig` keluar dari `0` di `NXDOMAIN` dan `REFUSED`! Gunakan `dig +short` dan periksa keluaran yang tidak kosong.

#### I. Verifikasi & Pemecahan Masalah
- Selalu periksa `flags:` (`aa` = otoritatif) dan `status:` (`NOERROR`, `NXDOMAIN`, `REFUSED`, `SERVFAIL`).

#### J. Penemuan & Transfer
- `man dig`, `dig -h`

---

## H. Anatomi Konfigurasi

### 1. Tata Bahasa `named.conf` (Sintaks Blok Gaya C)

#### Anatomi Tingkat Karakter
BIND 9 menggunakan tata bahasa gaya C yang diakhiri titik koma dan dibatasi kurung kurawal:
- `{` dan `}`: Melampirkan pernyataan blok (`options { ... };`, `acl "name" { ... };`, `zone "name" { ... };`).
- `;` (titik koma): **Wajib** terminator setelah **setiap** pernyataan, setiap elemen di dalam daftar `{ 127.0.0.1; 10.0.1.0/24; }`, **dan** setelah setiap kurung kurawal penutup `};`. Melupakan `;` setelah `}` adalah kesalahan sintaksis #1!
- `"..."` (tanda kutip ganda): Mengapit string yang berisi titik, garis miring, atau spasi (`"nusantara.id"`, `"/etc/bind/zones/db.nusantara.id"`).
- `//`, `#`, `/* ... */`: Ketiga gaya komentar valid (`//` dan `#` hingga akhir baris; `/* ... */` multi-baris).
- `/` di `10.0.1.0/24`: pembatas awalan CIDR di dalam daftar pencocokan alamat `acl` dan `allow-*`.

#### Anatomi Tingkat Semantik
- **Parser Lifecycle**: `named` membaca `/etc/bind/named.conf` dan memproses arahan `include` secara rekursif saat startup dan pada `rndc reload` / `SIGHUP`.
- **Cakupan & Prioritas**: Blok `acl` tingkat atas menentukan daftar IP bernama yang dapat digunakan di mana saja di bawahnya. `options { ... };` menetapkan default global; blok `zone "..." { ... };` individual mewarisi opsi global dan dapat menimpanya secara lokal (misalnya, `allow-query { any; };` di `nusantara.id` menggantikan `allow-query { internal-nets; };` di `options`).
- **Validasi & Keamanan**: Validasi dengan `named-checkconf -z`. Membatasi `allow-recursion { internal-nets; };` mencegah serangan amplifikasi pemecah terbuka, dan `allow-transfer { none; };` mencegah pembuangan zona `AXFR` yang tidak sah.

#### `/etc/bind/named.conf.options` (Beranotasi)

```bind
acl "internal-nets" {
    127.0.0.0/8;
    10.0.1.0/24;    // NET-INT (vmbr3)
    10.0.2.0/24;    // NET-DMZ (vmbr4)
};

options {
    directory "/var/cache/bind";

    // Bind to localhost and NET-INT interface IP
    listen-on port 53 { 127.0.0.1; 10.0.1.10; };
    listen-on-v6 { none; };

    // Permit queries and recursion only from trusted internal subnets
    allow-query { internal-nets; };
    recursion yes;
    allow-recursion { internal-nets; };

    // Disable zone transfers by default (least privilege)
    allow-transfer { none; };

    // Upstream forwarder (fw WAN or lab upstream DNS)
    forwarders {
        200.200.200.254;
    };

    dnssec-validation auto;
    version "not disclosed";
};
```


#### `/etc/bind/named.conf.local` (Beranotasi)

```bind
zone "nusantara.id" {
    type primary;
    file "/etc/bind/zones/db.nusantara.id";
    allow-query { any; };
};

zone "1.0.10.in-addr.arpa" {
    type primary;
    file "/etc/bind/zones/db.10.0.1";
    allow-query { internal-nets; };
};

zone "2.0.10.in-addr.arpa" {
    type primary;
    file "/etc/bind/zones/db.10.0.2";
    allow-query { internal-nets; };
};
```

*(Catatan: Di BIND 9.16+, `type primary;` adalah alias modern untuk `type master;`.)*

##### Bedah Rekayasa Petunjuk demi Petunjuk (`named.conf.options`)

Mari kita bedah setiap arahan di dalam berkas ini agar Anda memahami apa yang sebenarnya dilakukan oleh kernel dan daemon saat memprosesnya:

1. **`acl "internal-nets" { 127.0.0.0/8; 10.0.1.0/24; 10.0.2.0/24; };`**
   - **Apa yang dikontrol:** Membuat Access Control List bernama (daftar pencocokan alamat IP di dalam memori).
   - **Nilai yang diterima:** Alamat IP, prefiks subnet CIDR, nama ACL lain, atau entri negasi (`!10.0.1.5;`).
   - **Mengapa nilai ini:** `127.0.0.0/8` mencakup proses loopback lokal pada `int-mail`. `10.0.1.0/24` adalah `NET-INT` (layanan inti). `10.0.2.0/24` adalah `NET-DMZ` (backend web dan load balancer).
   - **Wajib atau opsional:** Opsional, namun membuat ACL menghilangkan keharusan menyalin subnet berulang kali di berbagai aturan keamanan.
   - **Cakupan:** Global (dideklarasikan di luar blok `options { ... }`).
   - **Dampak jika diabaikan atau salah:** Jika diabaikan, Anda harus menuliskan subnet secara eksplisit di dalam `allow-query` dan `allow-recursion`. Jika salah mengetik `10.0.1.0/24` menjadi `10.0.1.0` (tanpa `/24`), BIND memperlakukannya sebagai host tunggal `10.0.1.0/32`, memblokir seluruh server internal lain dari resolusi DNS!

2. **`directory "/var/cache/bind";`**
   - **Apa yang dikontrol:** Direktori kerja proses `named`. Jalur berkas relatif dalam deklarasi `zone` akan diselesaikan terhadap direktori ini.
   - **Nilai yang diterima:** Jalur sistem berkas mutlak di dalam tanda kutip ganda.
   - **Perilaku bawaan:** Tergantung distro. Debian menggunakan `/var/cache/bind` (sesuai FHS Debian untuk data cache); RHEL menggunakan `/var/named`.
   - **Wajib atau opsional:** Wajib dalam konfigurasi standar `named.conf`.
   - **Dampak kegagalan:** Jika direktori tidak ada atau pengguna `bind` tidak memiliki izin tulis, `named` langsung berhenti saat booting dengan galat `isc_dir_chdir failed`.

3. **`listen-on port 53 { 127.0.0.1; 10.0.1.10; };`**
   - **Apa yang dikontrol:** Memerintahkan `named` antarmuka IPv4 mana dan port UDP/TCP apa yang harus dipanggil lewat system call `bind()`.
   - **Nilai yang diterima:** Opsi `port <number>` (bawaan `53`), diikuti daftar alamat IPv4 dalam kurung kurawal atau `{ any; }`.
   - **Perilaku bawaan:** `{ any; }` pada port 53 di seluruh antarmuka aktif.
   - **Signifikansi rekayasa:** Pada topologi 6-VM kita, `int-mail` memiliki antarmuka di MGMT (`172.20.0.11`) dan INT (`10.0.1.10`). Mengikat hanya ke `127.0.0.1` dan `10.0.1.10` menegakkan hak akses minimal (*least privilege*): soket DNS tidak pernah terekspos ke antarmuka manajemen yang tidak perlu.
   - **Dampak kegagalan:** Jika diatur ke IP yang tidak terpasang di mesin, BIND mencatat `could not listen on 10.0.1.10#53: address not available` dan mengabaikannya. Jika port 53 sudah digunakan oleh daemon lain (seperti `systemd-resolved` atau `dnsmasq`), `named` gagal dengan `address already in use`.

4. **`listen-on-v6 { none; };`**
   - **Apa yang dikontrol:** Soket pendengaran IPv6.
   - **Nilai yang diterima:** `{ any; }`, `{ none; }`, atau daftar alamat IPv6.
   - **Perilaku bawaan:** `{ any; }`.
   - **Alasan disetel ke `none;`:** Di lingkungan lab atau kompetisi IPv4 murni, menonaktifkan IPv6 mencegah `named` membuka soket IPv6 yang sia-sia dan menghentikan log peringatan `socket(PF_INET6) failed: Address family not supported`.

5. **`allow-query { internal-nets; };`**
   - **Apa yang dikontrol:** Siapa yang diizinkan mengirim kueri DNS biasa ke server ini.
   - **Nilai yang diterima:** Daftar kecocokan alamat atau nama ACL.
   - **Perilaku bawaan:** `{ localhost; localnets; }` pada BIND 9 modern.
   - **Hubungan dengan zona:** Ini adalah bawaan global. Jika zona otoritatif (seperti `nusantara.id`) menetapkan `allow-query { any; };`, pengaturan tingkat zona tersebut menimpa pembatasan global ini khusus untuk zona itu.
   - **Dampak kegagalan:** Jika klien di `10.0.2.11` meminta data dan tidak cocok dengan ACL ini (tanpa override zona), `named` mengembalikan rcode `REFUSED` (`status: REFUSED`), menolak kueri tersebut.

6. **`recursion yes;`**
   - **Apa yang dikontrol:** Mengaktifkan atau menonaktifkan mesin resolusi rekursif BIND.
   - **Nilai yang diterima:** `yes` atau `no`.
   - **Perilaku bawaan:** `yes`.
   - **Mekanisme:** Jika `yes`, saat klien meminta `google.com` (domain di luar kewenangan server ini), `named` akan bertanya ke forwarder atau root hints, melakukan resolusi iteratif, menyimpan hasilnya di cache, dan mengembalikannya ke klien. Jika `no`, `named` murni bertindak sebagai nameserver otoritatif; ia langsung merespons dengan kosong atau `REFUSED` untuk kueri domain luar.

7. **`allow-recursion { internal-nets; };`**
   - **Apa yang dikontrol:** Membatasi klien *mana saja* yang boleh memicu proses rekursif.
   - **Nilai yang diterima:** Daftar alamat atau nama ACL.
   - **HUBUNGAN KEAMANAN KRITIS (`recursion` vs `allow-recursion`):**
     - Mengaktifkan `recursion yes;` tanpa membatasi `allow-recursion` menciptakan **Open Resolver** yang berbahaya. Jika port 53 terekspos ke internet publik, penyerang mengirim paket UDP 60 bita dengan IP sumber palsu milik korban untuk memantulkan respons DNS 4.000 bita ke target (serangan DNS Amplification DDoS).
     - Menggabungkan `recursion yes;` dengan `allow-recursion { internal-nets; };` memastikan hanya host internal yang berhak yang dapat menyelesaikan domain luar, sementara pihak luar hanya bisa mengakses zona otoritatif lokal.

8. **`allow-transfer { none; };`**
   - **What it controls:** Mengatur siapa yang boleh meminta transfer zona DNS (`AXFR` / `IXFR` melalui TCP port 53).
   - **Nilai yang diterima:** `{ none; }`, `{ any; }`, daftar IP nameserver sekunder, atau kunci TSIG (`{ key "tsig-key"; }`).
   - **Perilaku bawaan:** `{ any; }` pada BIND lama; dibatasi pada versi modern.
   - **Risiko keamanan:** Transfer zona tanpa batasan mengizinkan siapa pun menjalankan `dig @10.0.1.10 nusantara.id AXFR` untuk mengunduh seluruh peta jaringan internal, nama host, alokasi IP, dan fungsi layanan Anda dalam satu perintah. Mengisinya dengan `{ none; }` menutup celah ini.

9. **`forwarders { 200.200.200.254; };`**
   - **Apa yang dikontrol:** Konfigurasi `forwarders` menentukan server DNS hulu tempat kueri rekursif diteruskan daripada bertanya langsung ke root server internet.
   - **Nilai yang diterima:** Daftar IP IPv4/IPv6 dipisahkan titik koma.
   - **Peran di LKS 2026:** Pada lingkungan kompetisi, `int-mail` tidak memiliki koneksi internet langsung. Semua lalu lintas WAN melewati router firewall `fw.nusantara.id` di `200.200.200.254`. Meneruskan kueri ke firewall memungkinkan VM internal menyelesaikan domain simulasi luar tanpa memerlukan akses langsung ke root hints internet.
   - **Dampak kegagalan:** Jika forwarder mati atau tidak dapat dijangkau dan firewall memblokir root server, kueri rekursif akan timeout setelah ~10–15 detik, mengembalikan `SERVFAIL` ke klien internal.

10. **`dnssec-validation auto;`**
    - **Apa yang dikontrol:** Validasi kriptografi atas respons DNS menggunakan jangkar kepercayaan root DNSSEC (`/etc/bind/bind.keys`).
    - **Nilai yang diterima:** `auto`, `yes`, atau `no`.
    - **Nuansa operasional:** Di dalam jaringan lab tertutup atau kompetisi offline tanpa internet, forwarder hulu atau TLD kustom lokal (`.id`, `.local`) tidak memiliki rantai validasi kriptografi dari root ICANN. Jika kueri gagal dengan status `SERVFAIL`, memeriksa apakah `dnssec-validation` menolak respons tak terjangkar adalah langkah diagnosis krusial.

11. **`version "not disclosed";`**
    - **Apa yang dikontrol:** Teks yang dikembalikan BIND saat klien menanyakan `version.bind` di kelas `CHAOS` (`dig @10.0.1.10 version.bind txt chaos`).
    - **Nilai yang diterima:** String teks dalam tanda kutip, atau `none`.
    - **Manfaat keamanan:** Menyembunyikan versi persis paket BIND dari pemindai kerentanan otomatis dan pengintaian penyerang.

---

##### Bedah Rekayasa Petunjuk demi Petunjuk (`named.conf.local`)

1. **`zone "nusantara.id" { ... };`**
   - **Apa yang dikontrol:** Mendeklarasikan bahwa server ini mengelola basis data zona otoritatif untuk domain `nusantara.id`.
   - **Nama:** Nama domain persis tanpa titik akhir (parser menambahkannya secara implisit di deklarasi `zone`).
   - **Cakupan:** Menentukan batas otoritas. Kueri apa pun yang berakhiran `.nusantara.id` diselesaikan langsung dari berkas lokal, bukan diteruskan ke server luar.

2. **`type primary;` (Warisan: `type master;`)**
   - **Apa yang dikontrol:** Peran server ini untuk zona yang dimaksud.
   - **Nilai yang diterima:** `primary` (master), `secondary` (slave), `forward`, `hint`.
   - **Arti operasional:** `primary` berarti server ini memegang sumber kebenaran data yang dapat diedit di diska lokal. Ia memuat berkas zona dari arahan `file` lokal dan menjawab dengan flag Authoritative Answer (`aa`). `secondary` berarti ia mengambil zona melalui soket jaringan dari server primer.

3. **`file "/etc/bind/zones/db.nusantara.id";`**
   - **Apa yang dikontrol:** Jalur sistem berkas mutlak ke berkas zona RFC 1035.
   - **Persyaratan:** Harus dapat dibaca oleh pengguna `bind`. Di Debian 12 dengan AppArmor aktif, jalur harus diizinkan di dalam `/etc/apparmor.d/usr.sbin.named`.

4. **`allow-query { any; };` vs `allow-query { internal-nets; };`**
   - **Mengapa `nusantara.id` memakai `any;`:** Zona maju `nusantara.id` memuat layanan publik (seperti `www.nusantara.id` di `200.200.200.254`). Klien eksternal di WAN dan VPN harus bisa menyelesaikan nama host `www.nusantara.id`. Menimpa aturan global di tingkat zona mengizinkan kueri terbuka khusus untuk domain ini tanpa membuka rekursi.
   - **Mengapa zona terbalik memakai `internal-nets;`:** Pemetaan terbalik untuk alamat privat RFC 1918 (`10.0.1.0/24`, `10.0.2.0/24`) adalah data infrastruktur internal. Pihak luar di internet WAN tidak memiliki alasan sah untuk mencari nama host server DMZ privat kita.

5. **`zone "1.0.10.in-addr.arpa"` dan `"2.0.10.in-addr.arpa"`**
   - **Mengapa oktet IP dibalik:** Namespace DNS disusun dari yang paling luas (kanan) ke yang paling spesifik (kiri). Pada alamat IP seperti `10.0.1.10`, angka `10` di depan adalah jaringan besar dan angka `10` di ujung adalah host individual. Agar pas dengan pohon hierarki di bawah domain root `.arpa.`, urutan oktet jaringan dibalik: subnet `10.0.1.0/24` menjadi `1.0.10.in-addr.arpa`.

---

#### Variasi Konfigurasi yang Bermakna & Dampak Operasionalnya

1. **Variasi A: Menonaktifkan rekursi sepenuhnya (`recursion no;`)**
   - **Konfigurasi:** Ubah `recursion yes;` menjadi `recursion no;` di `named.conf.options`.
   - **Pengujian operasional:** Jalankan `dig @10.0.1.10 google.com A`.
   - **Hasil:** Status respons berubah menjadi `REFUSED`. Kueri otoritatif untuk `int-mail.nusantara.id` tetap berfungsi normal dengan status `NOERROR` dan flag `aa`.
   - **Kapan digunakan:** Pada server nameserver otoritatif publik murni yang tidak boleh membuang siklus CPU atau memori untuk mencache domain pihak ketiga.

2. **Variasi B: Membatasi BIND ke satu antarmuka saat pemeliharaan**
   - **Konfigurasi:** Ubah `listen-on port 53 { 127.0.0.1; 10.0.1.10; };` menjadi `listen-on port 53 { 127.0.0.1; };`.
   - **Pengujian operasional:** Jalankan `dig @10.0.1.10 www.nusantara.id` dari `web-01`.
   - **Hasil:** Kueri mengalami timeout (`;; connection timed out; no servers could be reached`). Pada `int-mail`, jalankan `sudo ss -tulnp | grep :53` dan amati bahwa soket `10.0.1.10:53` telah tertutup.

3. **Variasi C: Forwarding Ketat Tanpa Fallback (`forward only;`)**
   - **Konfigurasi:** Tambahkan `forward only;` di dalam blok `options { ... }`.
   - **Hasil:** BIND *hanya* menanyakan forwarder (`200.200.200.254`). Jika forwarder mati, BIND tidak mencoba mencari ke root hints internet, langsung mengembalikan `SERVFAIL`.

---

#### Kesalahan Konfigurasi Representatif dan Diagnosis Runtime

| Cuplikan Konfigurasi Rusak | Jenis Kegagalan Persis | Gejala Diagnostik / Pesan Galat yang Teramati | Akar Masalah & Perbaikan Tepat |
| :--- | :--- | :--- | :--- |
| `listen-on port 53 { 127.0.0.1; 10.0.1.10 }` *(tanpa titik koma sebelum `}`)* | Galat Sintaks / Parser | `sudo named-checkconf` menghasilkan:<br>`/etc/bind/named.conf.options:8: missing ';' before '}'` | BIND mewajibkan titik koma di setiap elemen daftar **dan** setelah setiap kurung kurawal tutup. Solusi: Tambahkan `;` sebelum `}`. |
| `allow-query { 10.0.1.0; };` *(tanpa CIDR `/24`)* | Galat Semantik / Penolakan Akses | `named` berjalan normal, tetapi klien di `10.0.1.10` menerima `status: REFUSED`. | `10.0.1.0` tanpa prefiks diparsing sebagai host tunggal `10.0.1.0/32`. Solusi: Tuliskan subnet lengkap `10.0.1.0/24;`. |
| `file "/etc/bind/zones/db.nusantara.id"` *(tanpa titik koma setelah jalur)* | Galat Sintaks | `named-checkconf` menghasilkan:<br>`named.conf.local:4: unexpected token near 'allow-query'` | Ketiadaan tanda pemutus baris menyebabkan parser menggabungkan kata berikutnya sebagai argumen. Solusi: Akhiri dengan `;`. |
| `recursion no;` saat klien internal membutuhkan akses web | Kegagalan Operasional | Klien gagal membuka domain luar dengan `status: REFUSED` atau `SERVFAIL`. | `recursion no;` mematikan mesin cache resolusi. Solusi: Pasang `recursion yes;` dan lindungi dengan `allow-recursion { internal-nets; };`. |

### 2. Tata Bahasa File Zona RFC 1035 (`db.nusantara.id`, `db.10.0.1`, `db.10.0.2`)

#### Anatomi Tingkat Karakter
| Karakter / Token | Peran Leksikal | Aturan & Jebakan yang Tepat |
| :--- | :--- | :--- |
| `$` (`$TTL`, `$ORIGIN`) | Awalan Petunjuk | Memulai arahan parser file zona (harus dimulai di kolom 1). |
| `@` | Makro Asal | Memperluas ke `$ORIGIN` saat ini (mis., `nusantara.id.`). |
| `.` (titik akhir) | Jangkar Zona Akar | Menandai nama sebagai **mutlak (FQDN)**. **Perangkap kritis**: Menghilangkan `.` di belakang `int-mail.nusantara.id` di dalam `nusantara.id` menyebabkan BIND menambahkan `$ORIGIN`, menghasilkan `int-mail.nusantara.id.nusantara.id.`! |
| Spasi putih terdepan (` ` / `\t`) | Warisan Pemilik | Catatan yang dimulai dengan spasi/tab mewarisi nama pemilik dari RR sebelumnya. |
| `;` | Komentar | **Tidak seperti `named.conf`**, dalam file zona `;` memulai komentar hingga akhir baris! |
| `(` dan `)` | Pengelompokan Multi-Baris | Mengizinkan rekaman `SOA` (atau `TXT`) menjangkau beberapa baris hingga penutupan `)`. |

#### Anatomi Tingkat Semantik
- **Parser Lifecycle**: Dimuat ke Pohon Merah-Hitam dalam memori saat startup atau `rndc reload`.
- **Bidang Catatan SOA**:
  ```bind
  @   IN  SOA int-mail.nusantara.id. hostmaster.nusantara.id. (
              2026010101  ; Serial (YYYYMMDDnn — HARUS bertambah pada setiap pengeditan)
              3600        ; Segarkan (seberapa sering jajak pendapat sekunder)
              900         ; Coba lagi (tunggu setelah penyegaran gagal)
              604800      ; Kedaluwarsa (sekunder berhenti melayani jika primer tidak dapat dijangkau)
              300 )       ; TTL Cache Minimum / Negatif (RFC 2308)
  ```
  *(Catatan: Di `RNAME`, `hostmaster.nusantara.id.` mewakili `hostmaster@nusantara.id` karena `@` dicadangkan untuk `$ORIGIN`.)*

##### Bedah Rekayasa Kolom demi Kolom (Format Catatan Zona RFC 1035)

Setiap baris rekaman di dalam berkas zona master terdiri dari empat atau lima kolom:  
$$\text{[Nama]}\quad\text{[TTL]}\quad\text{[Kelas]}\quad\text{Tipe}\quad\text{RDATA...}$$

Mari kita bedah makna operasional persis dari setiap rekaman di dalam `db.nusantara.id`:

1. **`$TTL 3600`**
   - **Apa yang dikontrol:** Nilai Time-To-Live bawaan (dalam detik) untuk semua catatan berikutnya yang tidak menuliskan TTL secara eksplisit.
   - **Arti operasional:** 3600 detik = 1 jam. Resolver rekursif hilir mana pun (seperti Google `8.8.8.8` atau resolver klien) yang mencache data kita hanya akan menyimpannya selama 1 jam sebelum meminta pembaruan ke server ini.
   - **Kompromi rekayasa:** TTL rendah (misal `300` / 5 menit) mempercepat perambatan perubahan saat migrasi darurat, namun meningkatkan beban kueri server. TTL tinggi (misal `86400` / 24 jam) menghemat beban, namun memperlambat propagasi perubahan IP baru.

2. **`@ IN SOA int-mail.nusantara.id. hostmaster.nusantara.id. ( ... )`**
   - **`@` (Nama):** Mengembang menjadi asal zona (`nusantara.id.`).
   - **`IN` (Kelas):** Kelas Internet (RFC 1035). Selalu `IN` untuk jaringan IP.
   - **`SOA` (Tipe):** Start of Authority. Catatan pertama yang wajib ada di setiap zona DNS.
   - **`MNAME` (`int-mail.nusantara.id.`):** Server primer master untuk zona ini. **Wajib diakhiri tanda titik (`.`)**, jika tidak BIND menambahkan `$ORIGIN`, menjadi `int-mail.nusantara.id.nusantara.id.`!
   - **`RNAME` (`hostmaster.nusantara.id.`):** Alamat email penanggung jawab zona. Karena `@` dicadangkan untuk macro origin, simbol `@` pada `hostmaster@nusantara.id` diganti dengan titik `.`.
   - **`Serial` (`2026010101`):** Bilangan bulat 32-bit `YYYYMMDDnn`. Server sekunder memeriksa angka ini saat polling refresh. Jika serial di primer lebih besar dari sekunder, transfer zona dijalankan. Jika Anda mengubah zona tetapi lupa menaikkan serial, server sekunder dan cache **tidak akan pernah** memuat rekaman baru Anda!
   - **`Refresh` (`3600`):** Berapa detik nameserver sekunder menunggu sebelum memeriksa pembaruan serial ke primer (1 jam).
   - **`Retry` (`900`):** Waktu tunggu sekunder sebelum mencoba kembali jika kontak ke primer gagal (15 menit).
   - **`Expire` (`604800`):** Waktu sekunder tetap melayani zona ini jika primer mati total (7 hari = 604.800 detik). Setelah kedaluwarsa, sekunder berhenti melayani dan mengembalikan `SERVFAIL` agar tidak menyajikan data basi selamanya.
   - **`Negative Cache TTL` (`300`):** Standar RFC 2308. Jika server kita menjawab bahwa suatu nama tidak ada (`NXDOMAIN`), resolver hilir akan mencache jawaban *negatif* tersebut selama durasi ini (5 menit). Ini mencegah klien yang rusak membanjiri server dengan kueri berulang-ulang tanpa henti.

3. **`@ IN NS int-mail.nusantara.id.`**
   - **Apa yang dikontrol:** Menyatakan bahwa `int-mail.nusantara.id.` adalah nameserver otoritatif sah untuk `nusantara.id`.
   - **Aturan ketat:** Target harus merupakan nama host kanonikal yang memiliki catatan `A`, **tidak boleh** alamat IP mentah dan **tidak boleh** berupa `CNAME` (RFC 2181 Bagian 10.3).

4. **`@ IN MX 10 int-mail.nusantara.id.`**
   - **Apa yang dikontrol:** Mail Exchanger untuk domain `@` (`nusantara.id`).
   - **Kolom:** Angka `10` adalah preferensi/prioritas (angka lebih kecil = prioritas lebih tinggi). String `int-mail.nusantara.id.` adalah host server email.
   - **Mekanisme:** Saat seseorang mengirim email ke `boaz@nusantara.id`, Postfix menanyakan `MX nusantara.id`. Jawabannya mengarahkan koneksi SMTP port 25 masuk ke `int-mail.nusantara.id.` (`10.0.1.10`).
   - **Jebakan:** Menyetel `MX` ke IP mentah (`@ IN MX 10 10.0.1.10`) atau ke `CNAME` melanggar RFC 2181 dan membuat MTA penolak pengiriman email!

5. **`www IN A 200.200.200.254`**
   - **Apa yang dikontrol:** Memetakan nama host `www` (menjadi `www.nusantara.id.`) ke alamat IP WAN eksternal publik pada firewall (`200.200.200.254`).
   - **Alasan alamat ini:** Klien publik eksternal mengakses web via interface publik firewall, tempat aturan nftables DNAT meneruskannya ke load balancer internal `web-lb` (`10.0.2.10`).

6. **`int-mail IN A 10.0.1.10` dan `web-lb IN A 10.0.2.10`**
   - **Apa yang dikontrol:** Pemetaan IPv4 langsung untuk server inti.
   - **Peta jaringan:** `int-mail` berada di `NET-INT` (`10.0.1.0/24`); `web-lb`, `web-01`, dan `web-02` berada di `NET-DMZ` (`10.0.2.0/24`).

7. **`ldap IN CNAME int-mail.nusantara.id.` dan `www.int IN CNAME web-lb.nusantara.id.`**
   - **Apa yang dikontrol:** Canonical Name (alias). Memetakan nama alias ke nama domain kanonikal yang sudah ada.
   - **Cara resolusi:** Saat klien menanyakan `ldap.nusantara.id`, BIND mengembalikan CNAME yang mengarah ke `int-mail.nusantara.id.`.
   - **JEBAKAN FATAL CNAME:** RFC 1034 Bagian 3.6.2 menegaskan: **Jika catatan CNAME ada untuk suatu nama, tidak boleh ada catatan lain untuk nama tersebut.** Jika Anda menulis `ldap IN CNAME int-mail.nusantara.id.` lalu menambahkan `ldap IN TXT "info"` atau `ldap IN MX 10 ...`, BIND langsung menolak memuat zona dengan galat fatal `CNAME and other data`!

8. **Catatan Penunjuk Terbalik: `10 IN PTR int-mail.nusantara.id.`**
   - **Pada zona `1.0.10.in-addr.arpa`:** Nama `10` mengembang menjadi `10.1.0.10.in-addr.arpa.`.
   - **Arti operasional:** Memetakan balik IP `10.0.1.10` ke nama host kanonikalnya `int-mail.nusantara.id.`.
   - **Mengapa `rDNS` wajib:** Server email (Postfix), logging sistem, SSH, dan OpenLDAP melakukan verifikasi Forward-Confirmed reverse DNS (FCrDNS). Jika PTR hilang atau tidak cocok dengan catatan `A`, koneksi email masuk langsung dibuang atau ditandai sebagai spam.
- **Perilaku Runtime Reload**: Mengedit file zona pada disk memiliki **efek nol** hingga `sudo rndc reload` (atau `sudo systemctl reload named`) dijalankan **dan** SOA `Serial` bertambah untuk konsistensi cache/sekunder.

---

## I. Implementasi Terpandu

Jalankan pelajaran progresif ini di `int-mail.nusantara.id` (`10.0.1.10`).

### Pelajaran 1: Instal BIND 9 dan Utilitas

```bash
sudo apt-get update
sudo apt-get install -y bind9 bind9-utils bind9-dnsutils
```

*(setara RHEL 9: `sudo dnf install -y bind bind-utils`)*

### Pelajaran 2: Konfigurasikan `named.conf.options` dan `named.conf.local`
Buat `/etc/bind/named.conf.options` dan `/etc/bind/named.conf.local` menggunakan konfigurasi yang tepat dari **Bagian H**. Buat direktori zona:

```bash
sudo mkdir -p /etc/bind/zones
```


### Pelajaran 3: Penulisan Zona Maju (`/etc/bind/zones/db.nusantara.id`)

```bind
$TTL 3600
@   IN  SOA int-mail.nusantara.id. hostmaster.nusantara.id. (
            2026010101  ; Serial
            3600        ; Refresh
            900         ; Retry
            604800      ; Expire
            300 )       ; Negative Cache TTL

; Name Server & Mail Exchanger
@           IN  NS      int-mail.nusantara.id.
@           IN  MX  10  int-mail.nusantara.id.

; A Records
www         IN  A       200.200.200.254
int-mail    IN  A       10.0.1.10
web-lb      IN  A       10.0.2.10
web-01      IN  A       10.0.2.11
web-02      IN  A       10.0.2.12
ansible     IN  A       10.0.2.12

; CNAME Aliases
ldap        IN  CNAME   int-mail.nusantara.id.
www.int     IN  CNAME   web-lb.nusantara.id.
```


### Pelajaran 4: Penulisan Zona Terbalik (`db.10.0.1` dan `db.10.0.2`)

`/etc/bind/zones/db.10.0.1` (untuk `1.0.10.in-addr.arpa`):

```bind
$TTL 3600
@   IN  SOA int-mail.nusantara.id. hostmaster.nusantara.id. (
            2026010101  ; Serial
            3600        ; Refresh
            900         ; Retry
            604800      ; Expire
            300 )       ; Negative Cache TTL

@   IN  NS  int-mail.nusantara.id.

10  IN  PTR int-mail.nusantara.id.
```


`/etc/bind/zones/db.10.0.2` (untuk `2.0.10.in-addr.arpa`):

```bind
$TTL 3600
@   IN  SOA int-mail.nusantara.id. hostmaster.nusantara.id. (
            2026010101  ; Serial
            3600        ; Refresh
            900         ; Retry
            604800      ; Expire
            300 )       ; Negative Cache TTL

@   IN  NS  int-mail.nusantara.id.

10  IN  PTR web-lb.nusantara.id.
11  IN  PTR web-01.nusantara.id.
12  IN  PTR web-02.nusantara.id.
```


### Pelajaran 5: Validasi, Tetapkan Izin, dan Mulai `named`

```bash
sudo chown -R root:bind /etc/bind/zones
sudo chmod 640 /etc/bind/zones/db.*
sudo named-checkconf -z /etc/bind/named.conf
sudo named-checkzone -k fail -m fail nusantara.id /etc/bind/zones/db.nusantara.id
sudo named-checkzone 1.0.10.in-addr.arpa /etc/bind/zones/db.10.0.1
sudo named-checkzone 2.0.10.in-addr.arpa /etc/bind/zones/db.10.0.2
sudo systemctl enable --now named
sudo systemctl status named --no-pager
```


### Pelajaran 6: Arahkan Resolver Lokal ke `10.0.1.10`
Pastikan `/etc/resolv.conf` (atau `/etc/network/interfaces` `dns-nameservers 10.0.1.10` + `dns-search nusantara.id`) di `int-mail` dan semua host internal menggunakan `nameserver 10.0.1.10` dan `search nusantara.id`.

---

## J. Verifikasi & Validasi

Jalankan semua pemeriksaan dari `int-mail` dan dari host `NET-DMZ` (mis., `web-01`):

1. **Pengikatan Soket**:
   ```bash
   sudo ss -tulnp | grep :53
   ```
   Diharapkan: `named` mendengarkan di `10.0.1.10:53` dan `127.0.0.1:53` untuk `udp` dan `tcp`.

2. **Pencarian Teruskan `A` dan `CNAME`**:
   ```bash
   dig @10.0.1.10 www.nusantara.id A +short          # 200.200.200.254
   dig @10.0.1.10 int-mail.nusantara.id A +short     # 10.0.1.10
   dig @10.0.1.10 web-lb.nusantara.id A +short       # 10.0.2.10
   dig @10.0.1.10 web-01.nusantara.id A +short       # 10.0.2.11
   dig @10.0.1.10 web-02.nusantara.id A +short       # 10.0.2.12
   dig @10.0.1.10 ansible.nusantara.id A +short      # 10.0.2.12
   dig @10.0.1.10 ldap.nusantara.id +noall +answer    # CNAME int-mail.nusantara.id. + A 10.0.1.10
   dig @10.0.1.10 www.int.nusantara.id +noall +answer # CNAME web-lb.nusantara.id. + A 10.0.2.10
   ```

3. **Pencarian `NS` dan `MX`**:
   ```bash
   dig @10.0.1.10 nusantara.id NS +short             # int-mail.nusantara.id.
   dig @10.0.1.10 nusantara.id MX +short             # 10 int-mail.nusantara.id.
   ```

4. **Pencarian `PTR` Terbalik**:
   ```bash
   dig @10.0.1.10 -x 10.0.1.10 +short                # int-mail.nusantara.id.
   dig @10.0.1.10 -x 10.0.2.10 +short                # web-lb.nusantara.id.
   dig @10.0.1.10 -x 10.0.2.11 +short                # web-01.nusantara.id.
   dig @10.0.1.10 -x 10.0.2.12 +short                # web-02.nusantara.id.
   ```

5. **Pemeriksaan Bendera Resmi**:
   Konfirmasikan `flags: qr aa rd ra;` muncul di `dig @10.0.1.10 nusantara.id SOA` (`aa` = jawaban resmi).

---

## K. Injeksi Kegagalan

Berlatihlah mendiagnosis kesalahan realistis ini di laboratorium terkontrol:

1. **Kesalahan 1 — Titik Akhir Hilang**: Hapus jejak `.` pada `int-mail.nusantara.id` di catatan `NS` dari `db.nusantara.id` dan muat ulang. Amati `dig @10.0.1.10 nusantara.id NS` mengembalikan `int-mail.nusantara.id.nusantara.id.`.
2. **Kesalahan 2 — CNAME + A Tabrakan**: Tambahkan `ldap IN A 10.0.1.10` di samping `ldap IN CNAME int-mail.nusantara.id.`. Jalankan `named-checkzone` dan amati kesalahan fatal `CNAME and other data`.
3. **Kesalahan 3 — Penguncian ACL**: Hapus `10.0.2.0/24;` dari `acl "internal-nets"` dan muat ulang. Kueri dari `web-01` (`10.0.2.11`) dan amati `status: REFUSED` di `dig`.

---

## L. Pemecahan Masalah

### Metode Diagnostik Rekayasa Terstruktur 10 Langkah
1. **Tentukan Gejalanya**: Bedakan antara batas waktu (jaringan/firewall), `REFUSED` (ACL), `SERVFAIL` (zona rusak/DNSSEC/forwarder), dan `NXDOMAIN` (catatan hilang).
2. **Verifikasi Status Proses**: `systemctl status named` dan `journalctl -u named -n 50 --no-pager`.
3. **Validasi Konfigurasi & Zona**: `sudo named-checkconf -z /etc/bind/named.conf`.
4. **Verifikasi Socket Listener**: `sudo ss -tulnp | grep :53` (pastikan `named` terikat ke `10.0.1.10`, bukan hanya `127.0.0.1`).
5. **Uji Loopback Localhost**: `dig @127.0.0.1 nusantara.id SOA`.
6. **Uji IP Antarmuka Secara Lokal**: `dig @10.0.1.10 nusantara.id SOA`.
7. **Uji dari Subnet Jarak Jauh**: `dig @10.0.1.10 nusantara.id SOA` dari `NET-DMZ` (`10.0.2.11`).
8. **Periksa Firewall / ACL**: `sudo nft list ruleset` (pastikan `UDP/53` dan `TCP/53` diizinkan) dan `allow-query` di `named.conf.options`.
9. **Periksa Izin AppArmor / File**: `dmesg | grep -i apparmor` atau `sudo aa-status`, ditambah `ls -l /etc/bind/zones/`.
10. **Menangkap Lalu Lintas Kawat**: `sudo tcpdump -ni ens19 port 53` untuk mengonfirmasi paket tiba dan tanggapan keluar.

---

## M. Periksa Pengetahuan

1. *(Level 1 — Ingat)* Jenis data DNS manakah yang memetakan alamat IPv4 di `in-addr.arpa` kembali ke nama host?
2. *(Level 2 — Pemahaman)* Mengapa BIND 9 memerlukan titik tambahan (`.`) pada `int-mail.nusantara.id.` di dalam `/etc/bind/zones/db.nusantara.id`?
3. *(Level 3 — Aplikasi)* Tulis perintah `dig` yang tepat untuk menanyakan `10.0.1.10` untuk catatan `MX` dari `nusantara.id` melalui TCP, hanya menampilkan bagian jawabannya.
4. *(Level 4 — Analisis)* `dig @10.0.1.10 web-01.nusantara.id` berhasil dari `int-mail` (`10.0.1.10`), namun mengembalikan `status: REFUSED` dari `web-01` (`10.0.2.11`). Apa penyebab sebenarnya?
5. *(Level 5 — Sintesis)* Jelaskan mengapa `ldap IN CNAME int-mail.nusantara.id.` dan `ldap IN TXT "service=ldap"` tidak dapat hidup berdampingan di node pemilik yang sama, dan bagaimana RFC 2181 mendefinisikan batasan ini.

---

## N. Tantangan Praktis

**Skenario**: Host pemantauan `NET-DMZ` baru `monitor.nusantara.id` diterapkan di `10.0.2.20`, dan alias `prom.nusantara.id` harus mengarah ke `monitor.nusantara.id`.
1. Tambahkan catatan `A`, `CNAME`, dan `PTR` ke file zona yang sesuai.
2. Tingkatkan serial SOA dengan benar (`YYYYMMDDnn`).
3. Validasi dengan `named-checkconf -z` dan `named-checkzone`, muat ulang `named` tanpa memulai ulang daemon (`sudo rndc reload`), dan verifikasi resolusi maju dan mundur dengan `dig`.

---

## O. Kriteria Penerimaan

- [ ] `named.service` adalah `active (running)` dan diaktifkan saat boot pada `int-mail.nusantara.id`.
- [ ] `named-checkconf -z /etc/bind/named.conf` keluar dari `0` dengan ketiga zona (`nusantara.id`, `1.0.10.in-addr.arpa`, `2.0.10.in-addr.arpa`) dimuat.
- [ ] Semua 6 catatan `A`, `NS`, `MX`, 2 catatan `CNAME`, dan 4 catatan `PTR` diselesaikan secara akurat dengan kumpulan tanda `aa` (otoritatif).
- [ ] Kueri dari `NET-INT` (`10.0.1.0/24`) dan `NET-DMZ` (`10.0.2.0/24`) berhasil melalui UDP dan TCP port 53.

---

## P. Bacaan Lebih Lanjut

- **RFC 1034** — *Nama Domain - Konsep dan Fasilitas* (Mockapetris, 1987)
- **RFC 1035** — *Nama Domain - Implementasi dan Spesifikasi* (Mockapetris, 1987)
- **RFC 1912** — *Kesalahan Operasional dan Konfigurasi DNS Umum* (Barr, 1996)
- **RFC 2181** — *Klarifikasi Spesifikasi DNS* (Elz & Bush, 1997)
- **RFC 2308** — *Caching Negatif Kueri DNS (DNS NCACHE)* (Andrews, 1998)
- **Manual Referensi Administrator BIND 9** — Dokumentasi Resmi ISC (`https://bind9.readthedocs.io/`)
- **Halaman Manual Linux**: `named(8)`, `named.conf(5)`, `named-checkconf(8)`, `named-checkzone(8)`, `dig(1)`, `rndc(8)`
