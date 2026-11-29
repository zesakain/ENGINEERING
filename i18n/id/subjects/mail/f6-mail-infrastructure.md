---
i18n:
  source: subjects/mail/f6-mail-infrastructure.md
  source_hash: 6f326bfb1214
  status: translated
---

# F6: Infrastruktur Surat Elektronik (Postfix, Dovecot, Roundcube, dan Otentikasi Surat)

> **Domain**: F — Identitas, Email, dan Infrastruktur Web  
> **Modul**: F6  
> **Status**: Selesai  
> **Prasyarat**: B2 (DNS & Resolusi Nama), C1 (Systemd & Manajemen Layanan), D1 (TLS/PKI & Kriptografi), F5 (LDAP & Identitas)

---

## 1. Pendahuluan dan Definisi Masalah

### 1.1 Apa itu Infrastruktur Surat Elektronik?
Surat elektronik adalah **sistem pesan terdistribusi asinkron, simpan dan teruskan** yang dibangun berdasarkan standar Internet terbuka. Tidak seperti API respons permintaan HTTP sinkron—di mana klien dan server harus online secara bersamaan—email memisahkan ketersediaan pengirim dan ketersediaan penerima menggunakan relai perantara, antrean disk persisten, dan protokol pengambilan kotak surat standar.

### 1.2 Masalah Terpecahkan
Menyampaikan pesan secara andal di seluruh domain administratif yang tidak tepercaya dan terkadang terhubung memerlukan penyelesaian empat masalah teknis yang berbeda:
1. **Perutean simpan dan teruskan**: Jika server email tujuan di-boot ulang atau tidak dapat dijangkau, server pengirim harus menyimpan pesan ke disk dan mencoba lagi dengan backoff eksponensial daripada membuangnya.
2. **Pemisahan peran**: Tumpukan email modern harus memisahkan **pengiriman pengguna akhir** (diautentikasi, wajib TLS), **relai server antar-domain** (tidak diautentikasi pada port 25), **pengiriman lokal** (menulis ke kotak surat pengguna), dan **pengambilan kotak surat** (IMAP/Webmail).
3. **Pencegahan penyalahgunaan dan spoofing**: SMTP Dasar (RFC 821) tidak memiliki autentikasi pengirim—siapa pun dapat mengklaim `MAIL FROM:<ceo@example.org>`. Infrastruktur email modern memerlukan verifikasi kriptografi dan dukungan DNS (**SPF**, **DKIM**, **DMARC**) ditambah pemfilteran konten real-time (**Rspamd**).
4. **Hosting virtual multi-domain**: Menghosting ribuan domain dan kotak surat tanpa membuat akun login `/etc/passwd` tingkat OS untuk setiap alamat email.

---

## 2. Sejarah dan Terminologi

### 2.1 Evolusi
- **1971–1982**: Email ARPANET awal berevolusi menjadi **RFC 821** (SMTP) dan **RFC 822** (format header/body pesan).
- **1980an–1990an**: Monolitik **Sendmail** mendominasi Unix, namun desain monolitik dengan hak istimewa root dan bahasa makro `sendmail.cf` yang samar menyebabkan kerentanan keamanan berulang. Penggantian modular yang dipisahkan hak istimewanya: **qmail**, **Exim**, dan **Postfix** (dibuat oleh Wietse Venema di IBM pada tahun 1998).
- **1990an–2000an**: **POP3** (RFC 1939, unduh-dan-hapus) digantikan oleh **IMAP4rev1** (RFC 3501) dan **IMAP4rev2** (RFC 9051) untuk sinkronisasi folder sisi server di beberapa perangkat.
- **2000an–Sekarang**: **ESMTP** (RFC 5321), **Submission** khusus pada port 587 (RFC 6409), TLS implisit **SMTPS/IMAPS** (RFC 8314), **SPF** (RFC 7208), **DKIM** (RFC 6376), **DMARC** (RFC 7489), dan **Rspamd** pipa milter.

### 2.2 Arsitektur Relai dan Pengiriman Email
Daripada memperlakukan email sebagai satu aplikasi monolitik, sistem Unix membagi transmisi pesan menjadi peran-peran fungsional terspesialisasi yang terhubung secara longgar sesuai standar internet:
- **Mail User Agent (`MUA`)**: Perangkat lunak klien interaktif (`Thunderbird`, `Roundcube`, `Apple Mail`, atau `neomutt`) tempat pengguna menyusun pesan, membaca surat masuk, dan mengelola folder. MUA tidak pernah berbicara langsung dengan server email tujuan di seluruh internet.
- **Mail Submission Agent (`MSA`)**: Gerbang masuk khusus (biasanya berjalan pada port `587` dengan `STARTTLS` wajib atau port `465` dengan `TLS` implisit) yang menerima pesan keluar *hanya* dari pengguna terotentikasi sebelum mengantrekannya untuk pengiriman eksternal.
- **Mail Transfer Agent (`MTA`)**: Mesin perutean inti (`Postfix`, `Exim`, `Sendmail`) yang merelai email melintasi batas domain administratif melalui port TCP `25` menggunakan `SMTP` atau `ESMTP` (`RFC 5321`). MTA menemukan host tujuan dengan menanyakan record `MX` ke DNS.
- **Mail Delivery Agent (`MDA` / `LDA`)**: Subsistem lokal (seperti Dovecot `lmtp` atau `dovecot-lda`) yang bertugas mengambil pesan yang diterima dari antrean MTA dan menulisnya dengan aman ke penyimpanan persisten pengguna (seperti `Maildir/` atau `sdbox`).
- **Local Mail Transfer Protocol (`LMTP`)**: Varian ringan dari SMTP (`RFC 2033`) yang dioptimalkan untuk serah terima antar-proses lokal tanpa buffering antara MTA dan MDA tanpa menduplikasi mekanisme antrean.
- **Envelope vs. Message Headers**: Dikotomi arsitektur paling mendasar dalam email. **Envelope** (`MAIL FROM` dan `RCPT TO` yang dikirimkan dalam dialog SMTP) menentukan perutean pesan sebenarnya, tujuan pantulan (bounce), dan otorisasi relai. **Headers** (`From:`, `To:`, `Subject:` yang diformat di dalam badan pesan menurut `RFC 5322`) murni merupakan metadata presentasi yang ditampilkan kepada manusia.
- **Milter (Mail Filter Interface)**: Protokol streaming biner yang memungkinkan daemon eksternal (seperti `Rspamd` atau `OpenDKIM`) memeriksa, mengevaluasi, menandatangani, memodifikasi, atau menolak pesan selama transaksi TCP SMTP aktif sebelum komitmen akhir ke disk.

---

## 3. Dasar-dasar

### 3.1 Arsitektur Alur Surat End-to-End

```mermaid
flowchart LR
    MUA1["Sender MUA<br/>(Thunderbird / Roundcube)"]
    MSA["Sender MSA/MTA<br/>(Postfix :587 / :465)"]
    MTA2["Recipient MTA<br/>(Postfix :25)"]
    Milter["Rspamd / ClamAV<br/>(Milter)"]
    MDA["Recipient MDA<br/>(Dovecot LMTP)"]
    Store["Maildir Storage<br/>(/var/mail/vhosts/...)"]
    MUA2["Recipient MUA<br/>(IMAP :993 / Webmail)"]

    MUA1 -->|"ESMTP AUTH + TLS"| MSA
    MSA -->|"DNS MX Lookup + SMTP :25"| MTA2
    MTA2 <-->|"Milter Check / DKIM"| Milter
    MTA2 -->|"LMTP (Unix socket)"| MDA
    MDA --> Store
    Store -->|"IMAPS :993"| MUA2
```


### 3.2 Pemisahan Port & Protokol
Jangan pernah menggabungkan kebijakan pengiriman pengguna dan relai server-ke-server pada pendengar yang sama:

| Pelabuhan | Protokol | Tujuan | Otentikasi & Model TLS |
| :--- | :--- | :--- | :--- |
| **25** | SMTP | Relai server-ke-server (MX) | **Tidak diautentikasi**; `STARTTLS` oportunistik |
| **587** | Penyerahan | Surat keluar MUA-ke-MSA | Wajib `STARTTLS` + **SMTP AUTH** |
| **465** | SMTPS | Pengiriman Implisit-TLS (RFC 8314) | Wajib **TLS dari byte 0** + **SMTP AUTH** |
| **143** | IMAP | Pengambilan & sinkronisasi kotak surat | `STARTTLS` diperlukan sebelum `LOGIN` |
| **993** | IMAP | IMAP TLS implisit | Wajib **TLS dari byte 0** |
| **110/995** | POP3 / POP3S | Unduh-dan-hapus lama | `STARTTLS` / TLS Implisit |

### 3.3 Catatan DNS untuk Email
Perutean dan kepercayaan email sepenuhnya bergantung pada enam jenis data DNS:
1. **MX (`Mail Exchanger`)**: Mengarahkan domain (`example.org`) ke nama host MTA (`10 mail.example.org.`). Data MX **tidak boleh** menunjuk ke `CNAME` atau alamat IP mentah.
2. **A / AAAA**: Menyelesaikan `mail.example.org` ke alamat IPv4/IPv6-nya.
3. **PTR (Reverse DNS)**: Memetakan IP keluar MTA kembali ke `mail.example.org.` (**FCrDNS** — Forward-Confirmed Reverse DNS). Penyedia besar menolak atau mengkarantina email dari IP yang tidak memiliki catatan PTR/A yang cocok.
4. **SPF (`TXT` di domain)**: Mencantumkan IP/host pengirim resmi (`v=spf1 mx ip4:203.0.113.10 -all`).
5. **DKIM (`TXT` di `<selector>._domainkey.example.org`)**: Memublikasikan kunci publik RSA/Ed25519 yang digunakan oleh penerima untuk memverifikasi header `DKIM-Signature`.
6. **DMARC (`TXT` di `_dmarc.example.org`)**: Menentukan aturan kebijakan (`p=none|quarantine|reject`) dan **penyelarasan** antara header RFC 5322 `From:` yang terlihat dan domain yang diautentikasi SPF/DKIM.

### 3.4 Penyimpanan Kotak Surat: `Maildir` vs. `mbox`
| Fitur | `mbox` | `Maildir` |
| :--- | :--- | :--- |
| Tata Letak Disk | File teks gabungan tunggal per folder (pembatas `From `) | Pohon direktori (`cur/`, `new/`, `tmp/`), **satu file per pesan** |
| Konkurensi & Penguncian | Membutuhkan `flock`/`fcntl`/dotlock; rawan korupsi di NFS | **Pengiriman atom tanpa kunci** (`tmp/` → `new/` melalui `rename(2)`) |
| Penghapusan & Pencadangan | Menghapus satu email akan menulis ulang seluruh file multi-GB | berkas tunggal `unlink(2)`; pencadangan tambahan cepat |
| Pilihan Produksi | Hanya warisan | **Standar** (atau Dovecot `mdbox` / `sdbox` untuk IOPS tinggi) |

### 3.5 Peran Basis Data (PostgreSQL / MariaDB / SQLite)
> **Klarifikasi Arsitektur**: **SQLite (dan RDBMS apa pun) TIDAK diperlukan secara universal untuk server email.**
- **Postfix + Dovecot** dapat beroperasi 100% dengan **LDAP** (tabel pencarian `ldap:` + `auth-ldap.conf.ext`) atau file **hash/CDB/LMDB** statis—tidak memerlukan database SQL.
- **Saat RDBMS digunakan**:
  1. **Pencarian pengguna/domain virtual** (sebagai *alternatif* untuk LDAP): `postfix-pgsql` / `postfix-mysql` dan Dovecot `sql` passdb/userdb.
  2. **Roundcube Webmail**: Roundcube adalah MUA web PHP stateful yang *memerlukan* RDBMS (**PostgreSQL**, **MariaDB/MySQL**, atau **SQLite** untuk penyiapan node tunggal) untuk mempertahankan preferensi pengguna webmail, kontak, dan status sesi.
  3. **Rspamd**: Menggunakan **Redis** (penyimpanan nilai kunci dalam memori) untuk token Bayes, daftar abu-abu, dan batas kecepatan—bukan SQLite atau PostgreSQL.

---

## 4. Arsitektur

### 4.1 Arsitektur Modular Postfix
Postfix menggunakan arsitektur **multi-proses dengan hak istimewa** yang diatur oleh `master(8)`. Tidak ada satu pun daemon yang terhubung ke jaringan yang berjalan dengan hak istimewa tidak terbatas di seluruh antrean:
- **`smtpd(8)`**: Server SMTP yang terhubung ke jaringan (pengguna `postfix` yang tidak memiliki hak istimewa, dapat di-chroot secara opsional). Memvalidasi sintaksis SMTP, TLS, SASL (didelegasikan ke Dovecot), dan milter.
- **`cleanup(8)`**: Mengkanonikalisasi alamat, menambahkan header `Date:`/`Message-ID:` yang hilang, menjalankan `header_checks`/`body_checks`, dan menulis file antrean ke `incoming/`.
- **`qmgr(8)`**: Manajer antrian (jantung Postfix). Menjadwalkan pengiriman dari `incoming/` dan `active/` ke agen pengiriman, memindahkan kegagalan sementara `4xx` ke `deferred/`.
- **`trivial-rewrite(8)`**: Menyelesaikan alamat menjadi tiga kali lipat `(transport, nexthop, recipient)` (`local`, `virtual`, `lmtp`, `smtp`).
- **Agen Pengiriman**: `smtp(8)` (jarak jauh keluar), `lmtp(8)` (serah terima Dovecot lokal), `local(8)` (Unix `/var/mail`), `virtual(8)`, `pipe(8)`.

### 4.2 Arsitektur Tempat Perlindungan Merpati
Dovecot menggunakan desain **terisolasi dengan hak istimewa multi-proses** yang dikontrol oleh proses master `dovecot`:
- **`auth`**: Menangani `passdb` (verifikasi kredensial terhadap LDAP/SQL/PAM) dan `userdb` (UID/GID, home, pencarian kuota), dan mengekspos soket SASL Unix (`/var/spool/postfix/private/auth`) ke Postfix.
- **`imap-login` / `pop3-login`**: Sandbox pra-login tidak tepercaya yang menangani penghentian TLS sebelum menyerahkan soket yang diautentikasi ke pekerja `imap` yang berjalan sebagai `vmail`.
- **`lmtp`**: Menerima email dari Postfix melalui `/var/spool/postfix/private/dovecot-lmtp`, menjalankan skrip pemfilteran pengguna **Sieve**, dan menulis secara atom ke dalam `Maildir`.

### 4.3 Arsitektur Webmail Roundcube
Roundcube berjalan di bawah Nginx + PHP-FPM (atau Apache). Itu **tidak** menyentuh `/var/mail` secara langsung; ini bertindak sebagai standar MUA yang berbicara **IMAP** (143/993) ke Dovecot dan **SMTP Submission** (587) ke Postfix, sambil menyimpan status UI dan buku alamat di PostgreSQL/MariaDB (atau SQLite).

---

## 5. Mekanisme Internal

### 5.1 Siklus Hidup Transaksi SMTP (RFC 5321)

```text
S: 220 mail.example.org ESMTP Postfix
C: EHLO client.example.net
S: 250-mail.example.org
S: 250-STARTTLS
S: 250-SIZE 52428800
C: STARTTLS
S: 220 2.0.0 Ready to start TLS
[TLS Handshake]
C: EHLO client.example.net
S: 250-AUTH PLAIN LOGIN
C: AUTH PLAIN <base64(\0user\0pass)>
S: 235 2.7.0 Authentication successful
C: MAIL FROM:<alice@example.org>
S: 250 2.1.5 Ok
C: RCPT TO:<bob@example.com>
S: 250 2.1.5 Ok
C: DATA
S: 354 End data with <CR><LF>.<CR><LF>
C: From: Alice <alice@example.org>
C: To: Bob <bob@example.com>
C: Subject: Test
C: 
C: Hello Bob.
C: .
S: 250 2.0.0 Ok: queued as 4X9abc123z
C: QUIT
S: 221 2.0.0 Bye
```

Perhatikan bagaimana `EHLO` dikirim **dua kali**: sekali dalam teks jelas untuk menemukan `STARTTLS`, dan sekali lagi *di dalam* terowongan TLS sehingga `AUTH PLAIN` tidak pernah diiklankan melalui teks biasa.

### 5.2 Direktori Antrian Postfix (`/var/spool/postfix/`)
- `maildrop/`: Pengiriman `sendmail(1)` lokal sebelum `pickup` membacanya.
- `incoming/`: Surat yang baru tiba dari `smtpd`/`pickup` menunggu `qmgr`.
- `active/`: Pesan yang saat ini dikirimkan oleh `smtp`/`lmtp`.
- `deferred/`: Pesan mengalami kegagalan `4xx` sementara (dicoba ulang dengan backoff eksponensial hingga `maximal_queue_lifetime`, `5d` default).
- `hold/`: Pesan yang dikarantina dijeda oleh `postsuper -h`.
- `corrupt/`: File antrian rusak.

### 5.3 Domain Virtual, Pengguna Virtual, dan Integrasi LDAP
- **Domain Kotak Surat Virtual (`virtual_mailbox_domains`)**: Domain disajikan tanpa entri `/etc/passwd` lokal.
- **Postfix + LDAP**: Menggunakan `ldap:/etc/postfix/ldap-users.cf` di `virtual_mailbox_maps` dan `virtual_alias_maps` untuk memvalidasi penerima selama `RCPT TO` (segera menolak penerima yang tidak dikenal dengan `550 5.1.1` alih-alih menghasilkan pantulan hamburan balik).
- **Dovecot + LDAP**: `passdb { driver = ldap }` memverifikasi kredensial, dan `userdb { driver = ldap }` mengembalikan `mail`, `home`, `uid=vmail`, `gid=vmail`, dan `quota_rule`.

### 5.4 Mekanisme SPF, DKIM, dan DMARC
- **SPF (RFC 7208)**: Mengevaluasi **amplop** `MAIL FROM` (dan `EHLO`) terhadap IP pengirim. Berhenti pada penerusan naif kecuali SRS (Sender Rewriting Scheme) digunakan.
- **DKIM (RFC 6376)**: Postfix/Rspamd melakukan hash pada header + isi dan tanda yang dipilih dengan kunci pribadi, memasukkan `DKIM-Signature: v=1; a=rsa-sha256; d=example.org; s=s2026; ...`. Bertahan dalam penerusan jika header/isi tidak diubah.
- **DMARC (RFC 7489)**: Memerlukan **penyelarasan**—SPF atau DKIM harus lolos *dan* domain yang diautentikasinya harus cocok (santai atau ketat) dengan domain header RFC 5322 `From:`.

---

## 6. Ketergantungan

| Ketergantungan | Tujuan | Dampak Kegagalan |
| :--- | :--- | :--- |
| **DNS (Rekursif + Otoritatif)** | Pencarian MX, pemeriksaan PTR, validasi SPF/DKIM/DMARC | Surat keluar terhenti di `deferred/`; pemfilteran spam masuk gagal |
| **Sertifikat TLS (Mari Enkripsi / CA Internal)** | MULAI, SMTPS (465), IMAPS (993) | MUA menolak login; rekan MTA menurunkan atau menolak |
| **BukaLDAP/SQL** | Resolusi pengguna/domain/alias virtual | `User unknown in virtual mailbox table (550 5.1.1)` |
| **Redis (untuk Rspamd)** | Pengklasifikasi Bayes, daftar abu-abu, batas tarif | Rspamd menurun atau gagal sementara (`451`) |
| **NTP / Kroni** | Header `Date:` yang akurat, validitas stempel waktu DKIM, validitas sertifikat TLS | Tanda tangan DKIM ditolak karena sudah habis masa berlakunya |

---

## 7. Antarmuka Baris Perintah

### 7.1 `postconf`

#### Referensi Cepat (Ringkasan 13 Dimensi)
1. **Identitas biner**: `/usr/sbin/postconf`; paket `postfix`.
2. **Tujuan**: Memeriksa, memvalidasi, dan mengedit parameter Postfix `main.cf` dan `master.cf` dengan aman.
3. **Tata bahasa sintaksis**: `postconf [options] [parameter ...]`
4. **Opsi utama**: `-n` (`main.cf` non-default), `-d` (default), `-e "k = v"` (edit), `-M` (layanan `master.cf`), `-P` (`master.cf` `-o` menimpa), `-m` (tipe peta pencarian yang didukung).
5. **Masukan**: `/etc/postfix/main.cf` dan `/etc/postfix/master.cf`.
6. **Output**: baris nilai kunci `stdout`; `stderr` memperingatkan parameter yang tidak digunakan/tidak diketahui.
7. **Efek samping**: Hanya baca kecuali tanda mutasi `-e`, `-X`, atau `-M` diteruskan.
8. **Izin**: Setiap pengguna dapat membaca; `root` diperlukan untuk pengeditan `-e`.
9. **Status keluar**: `0` jika berhasil; bukan nol pada kesalahan sintaksis/file.
10. **Verifikasi**: `postfix check` + `postconf -n`.
11. **Diagnosis kesalahan**: Peringatan `unused parameter` → salah ketik pada nama direktif.
12. **Penemuan**: `man 1 postconf`, `man 5 postconf`.
13. **Catatan distribusi**: Identik di Debian dan RHEL; `postconf -m` mengonfirmasi ketersediaan plugin `postfix-ldap`/`postfix-pgsql`.

#### Pedagogi Perintah Penuh (A–J)

**SEBUAH. Masalah & Motivasi**  
Postfix memiliki lebih dari 1.000 parameter konfigurasi dengan default yang dikompilasi. Membaca `main.cf` dengan `cat` atau `grep` gagal menampilkan default yang diwarisi, ekspansi `$variable` yang lambat, kunci duplikat (di mana baris terakhir menang), atau penggantian `master.cf` `-o`. `postconf` menanyakan parser Postfix sendiri sehingga Anda melihat konfigurasi efektif yang tepat.

**B. Identitas Perintah**  
`/usr/sbin/postconf` (paket `postfix`). Bekerja secara identik di Debian/Ubuntu dan keluarga RHEL.

**C. Tata Bahasa Sintaks**

```text
postconf [-ndmMPX] [-c config_dir] [parameter ...]
postconf -e "parameter = value"
```


**D. Penjelasan Token demi Token**

```bash
postconf -n smtpd_tls_security_level virtual_transport
```

- `postconf`: Memanggil alat konfigurasi Postfix.
- `-n`: Mencetak parameter **hanya** yang secara eksplisit diganti di `main.cf` (menghilangkan 900+ default yang dikompilasi).
- `smtpd_tls_security_level virtual_transport`: Memfilter keluaran ke parameter spesifik tersebut.

**E. Analisis Keputusan Rekayasa**
- **`postconf -e` vs. Pengeditan Teks Manual**: Gunakan `postconf -e "virtual_transport = lmtp:unix:private/dovecot-lmtp"` dalam skrip otomatisasi karena skrip ini memperbarui kunci yang ada secara atomik atau menambahkan kunci baru tanpa membuat entri duplikat atau merusak kelanjutan multi-baris.

**F. Semantik Input/Output**
- Membaca `/etc/postfix/main.cf` dan `master.cf` (atau `-c <dir>`).
- Mencetak `key = value` ke `stdout`; memancarkan `postconf: warning: ... unused parameter` ke `stderr` jika Anda salah mengeja arahan.

**G. Eksekusi & Pengamatan yang Dapat Direproduksi**

```bash
$ postconf -m | grep -E 'ldap|lmdb|hash'
hash
ldap
lmdb
$ postconf -P submission/inet
submission/inet/smtpd_sasl_auth_enable = yes
submission/inet/smtpd_tls_security_level = encrypt
```


**H. Variasi & Contoh Kontra**
- **Periksa default yang dikompilasi**: `postconf -d maximal_queue_lifetime` → `maximal_queue_lifetime = 5d`.
- **Contoh tandingan (lupa `postfix reload`)**: `postconf -e` memperbarui `main.cf` di disk, **tidak** menjalankan proses `smtpd`/`qmgr`. Anda harus menjalankan `sudo postfix reload` (atau `systemctl reload postfix`) agar perubahan diterapkan.

**SAYA. Verifikasi & Pemecahan Masalah**
- Jalankan `sudo postfix check && postconf -n` setelah pengeditan apa pun. Jika `postconf -m` tidak mencantumkan `ldap`, instal `postfix-ldap`.

**J. Penemuan & Transfer**
`man 1 postconf`, `man 5 postconf`, `man 5 master`.

---

### 7.2 `postqueue`

#### Referensi Cepat (Ringkasan 13 Dimensi)
1. **Identitas biner**: `/usr/sbin/postqueue`; paket `postfix`.
2. **Tujuan**: Antarmuka aman untuk memeriksa dan menghapus antrean email Postfix (dipasangkan dengan `postsuper` untuk penghapusan/penahanan).
3. **Tata bahasa sintaksis**: `postqueue [-p | -j | -f | -i queue_id | -s site]`
4. **Opsi utama**: `-p` (ringkasan manusia), `-j` (JSON yang dibatasi baris baru), `-f` (flush all), `-s <domain>` (flush satu domain).
5. **Input**: Berkomunikasi dengan `showq`/`qmgr` melalui `/var/spool/postfix/public/`.
6. **Output**: ID antrian, ukuran, waktu kedatangan, pengirim, penerima, alasan penundaan.
7. **Efek samping**: `-f` langsung memicu percobaan ulang pesan `deferred/`.
8. **Izin**: Setiap pengguna (grup `postdrop`) untuk `-p`; `root` untuk `-f`.
9. **Status keluar**: `0` jika berhasil; `69`/`75` pada kegagalan komunikasi daemon.
10. **Verifikasi**: `postqueue -p` mencetak `Mail queue is empty` saat dikuras.
11. **Diagnosis kesalahan**: `Mail system is down` → Layanan `postfix` dihentikan.
12. **Penemuan**: `man 1 postqueue`, `man 1 postsuper`.
13. **Catatan distribusi**: Konsisten di seluruh Debian dan RHEL.

#### Pedagogi Perintah Penuh (A–J)

**SEBUAH. Masalah & Motivasi**  
Jangan pernah memeriksa file `/var/spool/postfix/deferred/` dengan `ls` atau `rm`—file antrian menggunakan format biner internal dan kunci aktif yang dipegang oleh `qmgr`. `postqueue` dengan aman menanyakan `showq(8)` untuk status antrian dan alasan penundaan tanpa merusak pengiriman aktif.

**B. Identitas Perintah**  
`/usr/sbin/postqueue` (paket `postfix`, setgid `postdrop`).

**C. Tata Bahasa Sintaks**

```text
postqueue [-p | -j | -f | -i queue_id | -s domain]
```


**D. Penjelasan Token demi Token**

```bash
postqueue -j | jq -r 'select(.queue_name=="deferred") | "\(.queue_id) \(.recipients[0].delay_reason)"'
```

- `postqueue -j`: Memancarkan satu objek JSON per pesan antrian (ideal untuk pemantauan dan pembuatan skrip).
- `jq -r '...'`: Memfilter pesan `deferred` dan mencetak ID antrean beserta alasan kegagalan SMTP/LMTP yang tepat.

**E. Analisis Keputusan Rekayasa**
- **`postqueue -f` vs. `postqueue -s domain`**: Hindari menjalankan `postqueue -f` secara membabi buta ketika 10.000 pesan dimasukkan ke dalam antrean ke host jarak jauh yang mati—ini membuang-buang koneksi keluar. Perbaiki akar permasalahannya terlebih dahulu, lalu gunakan `postqueue -s example.com` untuk hanya membersihkan domain yang terpengaruh.

**F. Semantik Input/Output**
- `-p` mengeluarkan tabel `mailq` tradisional; `-j` mengeluarkan baris JSON; `-f` mengembalikan `0` secara asinkron setelah memberi sinyal `qmgr`.

**G. Eksekusi & Pengamatan yang Dapat Direproduksi**

```bash
$ postqueue -p
-Queue ID-  --Size-- ----Arrival Time---- -Sender/Recipient-------
4X9abc123z      542 Thu Nov 29 10:15:02  alice@example.org
(connect to mail.example.org[private/dovecot-lmtp]: No such file or directory)
                                         bob@example.org
-- 1 Kbytes in 1 Request.
```


**H. Variasi & Contoh Kontra**
- **Periksa isi file antrian**: `sudo postcat -q 4X9abc123z`.
- **Hapus satu pesan macet**: `sudo postsuper -d 4X9abc123z`.
- **Contoh tandingan**: Menjalankan `rm /var/spool/postfix/deferred/4/4X9abc123z` menyebabkan status dalam memori `qmgr` tidak konsisten; selalu gunakan `postsuper -d`.

**SAYA. Verifikasi & Pemecahan Masalah**
- Setelah memperbaiki masalah LMTP atau DNS dan menjalankan `sudo postqueue -f`, jalankan kembali `postqueue -p` hingga `Mail queue is empty`.

**J. Penemuan & Transfer**
`man 1 postqueue`, `man 1 postsuper`, `man 1 postcat`.

---

### 7.3 `doveadm`

#### Referensi Cepat (Ringkasan 13 Dimensi)
1. **Identitas biner**: `/usr/bin/doveadm`; paket `dovecot-core` (Debian) / `dovecot` (RHEL).
2. **Tujuan**: CLI admin Dovecot terpadu untuk menguji `passdb`/`userdb`, memeriksa kotak surat, kesalahan membaca, dan memuat ulang konfigurasi.
3. **Tata bahasa sintaksis**: `doveadm [global-opts] <command> [cmd-opts] [args]`
4. **Subperintah utama**: `auth test`, `user`, `mailbox status`, `log errors`, `reload`, `-f json`.
5. **Input**: soket `/etc/dovecot/dovecot.conf` dan Dovecot `auth`/`anvil`.
6. **Output**: tabel `stdout`/JSON; Kesalahan diagnostik `stderr`.
7. **Efek samping**: `auth test` dan `user` bersifat hanya-baca; `expunge`, `move`, `force-resync` mengubah kotak surat.
8. **Izin**: `root` untuk kueri `auth`/`user` lintas pengguna.
9. **Status keluar**: `0` = sukses; `67` (`EX_NOUSER`), `75` (`EX_TEMPFAIL`), `64` (`EX_USAGE`).
10. **Verifikasi**: `doveadm user alice@example.org` mengonfirmasi jalur `uid`, `gid`, dan `mail`.
11. **Diagnosis kesalahan**: `auth: Error: ldap(...): invalid credentials` → pengikatan DN/kata sandi salah di `dovecot-ldap.conf.ext`.
12. **Penemuan**: `man 1 doveadm`, `doveadm help`.
13. **Catatan distribusi**: Debian membagi `dovecot-core`, `dovecot-imapd`, `dovecot-lmtpd`, `dovecot-ldap`; RHEL menggabungkan inti + IMAP/LMTP di `dovecot`.

#### Pedagogi Perintah Penuh (A–J)

**SEBUAH. Masalah & Motivasi**  
Ketika login IMAP atau pengiriman LMTP gagal, pengujian melalui Thunderbird atau `openssl s_client` menggabungkan izin TLS, SASL, LDAP/SQL, dan sistem file menjadi satu kesalahan buram. `doveadm` mengisolasi lapisan indeks `passdb` (otentikasi), `userdb` (jalur kotak surat/UID) Dovecot satu per satu.

**B. Identitas Perintah**  
`/usr/bin/doveadm` (`dovecot-core` / `dovecot`).

**C. Tata Bahasa Sintaks**

```text
doveadm [-f format] <subcommand> [options] [arguments]
```


**D. Penjelasan Token demi Token**

```bash
sudo doveadm -f json user alice@example.org
```

- `sudo`: Memberikan izin untuk menanyakan soket admin Dovecot `auth-userdb`.
- `doveadm`: Memanggil alat administrasi Dovecot.
- `-f json`: Memformat keluaran sebagai JSON (alternatif: `table`, `flow`, `pager`).
- `user`: Subperintah menanyakan `userdb` Dovecot (tanpa memeriksa kata sandi).
- `alice@example.org`: Target pengguna virtual (`%u` diperluas menjadi `alice@example.org`, `%n` menjadi `alice`, `%d` hingga `example.org`).

**E. Analisis Keputusan Rekayasa**
1. **`Maildir` vs.`mbox`**:
   - Pilih **`Maildir`** (atau Dovecot `mdbox`) untuk setiap server modern. `Maildir` menyimpan satu file per email di `tmp/` → `new/` → `cur/` menggunakan atom `rename(2)`, menghilangkan kerusakan penguncian file, memungkinkan akses IMAP + LMTP serentak tanpa kunci, dan membuat pencadangan tambahan dengan cepat. `mbox` menggabungkan semua email menjadi satu file raksasa—satu kerusakan atau penguncian akan merusak seluruh kotak surat.
2. **Peran Basis Data: Roundcube vs. Postfix/Dovecot**:
   - **Postfix & Dovecot** **tidak** memerlukan RDBMS (PostgreSQL/MariaDB/SQLite) jika didukung oleh **OpenLDAP** (peta `ldap:` + `auth-ldap.conf.ext`).
   - **Roundcube** *selalu* memerlukan RDBMS (PostgreSQL, MariaDB, atau SQLite untuk node tunggal) karena ini adalah aplikasi web PHP stateful yang menyimpan preferensi pengguna, kontak, dan token sesi.

**F. Semantik Input/Output**
- `doveadm auth test <user> <pass>` mengembalikan keluar `0` (`passdb: ... auth succeeded`) atau `67`/`1` jika gagal.
- `doveadm user <user>` mencetak `uid`, `gid`, `home`, `mail` diselesaikan dari `userdb`.

**G. Eksekusi & Pengamatan yang Dapat Direproduksi**

```bash
$ sudo doveadm user alice@example.org
field   value
uid     5000
gid     5000
home    /var/mail/vhosts/example.org/alice
mail    maildir:/var/mail/vhosts/example.org/alice/Maildir

$ sudo doveadm mailbox status -u alice@example.org "messages unseen" INBOX
INBOX messages=3 unseen=1
```


**H. Variasi & Contoh Kontra**
- **Uji autentikasi tanpa menyentuh IMAP**: `sudo doveadm auth test alice@example.org 'Password123'`.
- **Contoh tandingan**: Menjalankan `doveadm mailbox status -u alice INBOX` (tanpa `@example.org`) saat `mail_location` menggunakan `%d/%n` gagal atau menyelesaikan domain kosong `%d` kecuali `auth_default_realm` disetel.

**SAYA. Verifikasi & Pemecahan Masalah**
- Jalankan `sudo doveadm log errors` untuk melihat baris fatal/kesalahan terbaru Dovecot tanpa mengambil semua `journalctl`.

**J. Penemuan & Transfer**
`man 1 doveadm`, `man 1 doveadm-auth`, `man 1 doveadm-user`, `man 1 doveconf`.

---

### 7.4 `swaks` (Pisau Tentara Swiss untuk SMTP)

#### Referensi Cepat (Ringkasan 13 Dimensi)
1. **Identitas biner**: `/usr/bin/swaks`; paket `swaks` (skrip Perl).
2. **Tujuan**: Klien SMTP/Pengajuan diagnostik yang dapat ditulis skrip dan mendukung TLS, STARTTLS, SASL AUTH, dan penelusuran protokol tingkat kabel lengkap.
3. **Tata bahasa sintaksis**: `swaks --to <addr> --from <addr> --server <host[:port]> [tls/auth opts]`
4. **Opsi utama**: `--tls` (STARTTLS), `--tlsc` (TLS 465 implisit), `--auth PLAIN|LOGIN`, `--auth-user`, `--auth-password`, `--dump`, `--header`, `--body`.
5. **Input**: tanda CLI (atau `.swaksrc`).
6. **Output**: Jejak percakapan SMTP klien `->` penuh dan server `<-` di `stdout`.
7. **Efek samping**: Mengirim email percobaan nyata melalui target MTA/MSA.
8. **Izin**: Pengguna yang tidak memiliki hak istimewa.
9. **Status keluar**: `0` pada pengiriman `250 Ok`; bukan nol pada penolakan TLS, AUTH, atau SMTP `4xx`/`5xx`.
10. **Verifikasi**: Amati output `<- 250 2.0.0 Ok: queued as ...`.
11. **Diagnosis kesalahan**: Kode `4xx`/`5xx` yang tepat menunjukkan dengan tepat apakah kegagalannya adalah TLS, AUTH, `MAIL FROM`, `RCPT TO`, atau milter `DATA`.
12. **Penemuan**: `man 1 swaks`, `swaks --help`.
13. **Catatan distribusi**: Tersedia di Debian/Ubuntu `apt` dan RHEL EPEL (`dnf install swaks`).

#### Pedagogi Perintah Penuh (A–J)

**A. Masalah & Motivasi**  
Menguji SMTP dengan `telnet` atau `openssl s_client` membosankan—Anda harus mengkodekan string `AUTH PLAIN` Base64 secara manual dan mengetik `EHLO`/`DATA`/`.` dengan tangan. `swaks` mengotomatiskan seluruh jabat tangan ESMTP + TLS + AUTH saat mencetak setiap byte yang dipertukarkan sehingga Anda dapat menentukan dengan tepat tahap SMTP yang gagal.

**B. Identitas Perintah**  
`/usr/bin/swaks` (paket `swaks`).

**C. Tata Bahasa Sintaks**

```text
swaks --to <recipient> --from <sender> --server <host:port> [--tls | --tlsc] [--auth <mech> --auth-user <u> --auth-password <p>]
```


**D. Penjelasan Token demi Token**

```bash
swaks --to bob@example.org --from alice@example.org --server mail.example.org:587 --tls --auth PLAIN --auth-user alice@example.org --auth-password 'Password123'
```

- `--to` / `--from`: Menyetel alamat SMTP **amplop** `RCPT TO` dan `MAIL FROM`.
- `--server mail.example.org:587`: Menyambungkan ke port Pengiriman MSA `587`.
- `--tls`: Bernegosiasi **STARTTLS** setelah `EHLO` awal (gunakan `--tlsc` untuk TLS implisit pada port `465`).
- `--auth PLAIN`: Mengautentikasi menggunakan SASL `PLAIN` di dalam terowongan TLS.
- `--auth-user` / `--auth-password`: Kredensial diteruskan ke Dovecot SASL melalui Postfix `smtpd`.

**E. Analisis Keputusan Rekayasa**
- **`swaks` vs. `sendmail` CLI**: `sendmail` memasukkan email secara lokal melalui `postdrop` ke `maildrop/`, sepenuhnya melewati pendengar jaringan `smtpd`, TLS, SASL, dan `master.cf` Pembatasan `submission`. Selalu gunakan `swaks` untuk memvalidasi jalur klien/relai nyata.

**F. Semantik Input/Output**
- Mencetak status koneksi `===`, perintah keluar `->`, respons terenkripsi `<~` TLS, dan kesalahan `***`.

**G. Eksekusi & Pengamatan yang Dapat Direproduksi**

```text
=== Trying mail.example.org:587...
=== Connected to mail.example.org.
<-  220 mail.example.org ESMTP Postfix
 -> EHLO workstation.example.net
<-  250-mail.example.org
<-  250-STARTTLS
 -> STARTTLS
<-  220 2.0.0 Ready to start TLS
=== TLS started with cipher TLSv1.3:TLS_AES_256_GCM_SHA384:256
 ~> EHLO workstation.example.net
<~  250-AUTH PLAIN LOGIN
 ~> AUTH PLAIN AGFsaWNlQGV4YW1wbGUub3JnAFBhc3N3b3JkMTIz
<~  235 2.7.0 Authentication successful
 ~> MAIL FROM:<alice@example.org>
<~  250 2.1.5 Ok
 ~> RCPT TO:<bob@example.org>
<~  250 2.1.5 Ok
 ~> DATA
<~  354 End data with <CR><LF>.<CR><LF>
 ~> ...
<~  250 2.0.0 Ok: queued as 4X9abc123z
```


**H. Variasi & Contoh Kontra**
- **Port uji 25 MX masuk (tidak diautentikasi)**: `swaks --to alice@example.org --from test@external.org --server mail.example.org:25 --tls`.
- **Contoh tandingan**: Menggunakan `--tls` pada port `465` hang menunggu banner `220` karena port `465` mengharapkan TLS `ClientHello` (`--tlsc`) segera.

**SAYA. Verifikasi & Pemecahan Masalah**
- Jika `swaks` keluar dengan `554 5.7.1 Relay access denied`, periksa apakah `--auth` berhasil atau apakah `submission` hilang `permit_sasl_authenticated`.

**J. Penemuan & Transfer**
`man 1 swaks`, `swaks --help`.

---

## 8. Bahasa Konfigurasi

### 8.1 Postfix `main.cf` dan `master.cf`

#### `main.cf` pada Level Karakter dan Level Semantik
- **Tingkat Karakter**:
  - `parameter = value`: Spasi di sekitar `=` bersifat opsional.
  - `#`: Karakter komentar (harus berada di awal baris atau setelah spasi; Postfix **tidak** mendukung komentar `#` sebaris di akhir baris `parameter = value`—`#` menjadi bagian dari nilai!).
  - **Kelanjutan Spasi Putih**: Setiap baris yang diawali dengan **spasi atau tab** ditambahkan ke nilai parameter sebelumnya:
    ``` ini
    smtpd_recipient_restrictions =
        izin_jaringan saya,
        izin_sasl_authenticated,
        reject_unauth_destination
    ```
  - **Ekspansi `$variable`**: `$myhostname`, `$mydomain`, `$smtpd_milters` diperluas **dengan malas** saat runtime (bukan waktu penguraian), jadi urutan definisi di `main.cf` tidak menjadi masalah untuk referensi variabel.
- **Tingkat Semantik**:
  - **Last-definition-wins**: Jika parameter muncul dua kali di `main.cf`, baris selanjutnya secara diam-diam akan menggantikan baris sebelumnya (`postconf -n` menunjukkan pemenang efektif).
  - **Tipe data**: Boolean (`yes`/`no`), ukuran (`50M`, `10240000`), durasi (`5d`, `300s`), daftar yang dipisahkan koma/spasi, dan tabel pencarian (`type:path`, misalnya, `ldap:/etc/postfix/ldap-users.cf`, `hash:/etc/aliases`).
  - **Validasi**: `postfix check` memvalidasi sintaksis, kepemilikan direktori, dan izin.

#### `master.cf` pada Level Karakter dan Level Semantik
`master.cf` mendefinisikan tabel daemon yang dikelola oleh `master(8)`. Setiap baris non-komentar memiliki **tepatnya 8 kolom yang dipisahkan spasi**:

```text
# service    type  private  unpriv  chroot  wakeup  maxproc  command + args
smtp         inet  n        -       y       -       -        smtpd
submission   inet  n        -       y       -       -        smtpd
  -o syslog_name=postfix/submission
  -o smtpd_tls_security_level=encrypt
  -o smtpd_sasl_auth_enable=yes
  -o smtpd_recipient_restrictions=permit_sasl_authenticated,reject
```


| Kolom | Arti & Nilai Valid |
| :--- | :--- |
| 1.`service` | Nama layanan (dari `/etc/services`, misalnya, `smtp` = 25, `submission` = 587, `submissions` = 465) atau nama soket (`cleanup`, `qmgr`, `lmtp`). |
| 2.`type` | `inet` (TCP), `unix` (soket domain Unix), `fifo`, atau `pass`. |
| 3.`private` | `y` (hanya dapat diakses melalui `/var/spool/postfix/private/`), `n` (`public/` atau TCP), `-` (`y` default). |
| 4.`unpriv` | `y` (berjalan sebagai pengguna `postfix`), `n` (berjalan sebagai `root`, misalnya, `local`), `-` (`y` default). |
| 5.`chroot` | `y` (di-chroot menjadi `/var/spool/postfix`), `n` (tanpa chroot; `y` default di Debian, `n` di RHEL), `-` (default). |
| 6.`wakeup` | Pengatur waktu bangun dalam hitungan detik (`60` untuk `pickup`, `300` untuk `qmgr`), `-` (tidak pernah). |
| 7.`maxproc` | Proses serentak maksimal (`-` menggunakan `default_process_limit`, biasanya `100`). |
| 8.`command + args` | Biner di `/usr/lib/postfix/sbin/` ditambah penggantian `-o param=value` opsional. |

- **Tingkat Semantik (`-o` Overrides)**: Baris yang diindentasi dengan spasi putih dimulai dengan `-o param=value` override `main.cf` **hanya untuk instans layanan tersebut**. Jangan pernah meletakkan spasi di sekitar `=` di dalam `-o param=value` (gunakan `-o smtpd_tls_security_level=encrypt`, atau membungkus nilai dengan koma/spasi tanpa merusak token `-o`).

### 8.2 Tempat Tidur Merpati `dovecot.conf` & `conf.d/10-*.conf`

#### Tingkat Karakter
- **Blok & Penugasan**: Blok `{ ... }` mirip C dengan penugasan `key = value`; `#` memulai komentar; `!include conf.d/*.conf` dan `!include_try` menarik file modular.
- **Operator Konten File (`<`)**: `ssl_cert = </etc/letsencrypt/live/mail.example.org/fullchain.pem` — `<` yang terdepan memerintahkan Dovecot untuk membaca *isi* file tersebut daripada memperlakukan string jalur itu sendiri sebagai sertifikat.
- **Substitusi Variabel**:
  - `%u`: Nama pengguna lengkap (`alice@example.org`)
  - `%n`: Bagian lokal/bagian pengguna (`alice`)
  - `%d`: Bagian domain (`example.org`)

#### Tingkat Semantik
- **File Kunci**:
  -`10-auth.conf`: `disable_plaintext_auth = yes`, `auth_mechanisms = plain login`, `!include auth-ldap.conf.ext`.
  -`10-mail.conf`: `mail_location = maildir:/var/mail/vhosts/%d/%n/Maildir`.
  - `10-master.conf`: Mendefinisikan soket Unix `service lmtp` dan `service auth` di dalam `/var/spool/postfix/private/` sehingga Postfix `smtpd` yang di-chroot dapat menjangkaunya melalui jalur relatif (`private/auth`, `private/dovecot-lmtp`).
  -`10-ssl.conf`: `ssl = required`, `ssl_cert = </etc/...`, `ssl_key = </etc/...`, `ssl_min_protocol = TLSv1.2`.
- **Validasi & Muat Ulang**: `doveconf -n` mencetak konfigurasi non-default yang digabungkan dan keluar dari angka bukan nol pada kesalahan sintaksis. `doveadm reload` memuat ulang dengan bersih tanpa menghentikan sesi IMAP aktif.

---

## 9. Instalasi dan Implementasi

### 9.1 Perbandingan Debian/Ubuntu vs. RHEL-Keluarga
| Aspek | Debian / Ubuntu | RHEL 8/9 / Rocky / Alma |
| :--- | :--- | :--- |
| Paket Postfix | `postfix postfix-ldap` | `postfix postfix-ldap` |
| Paket Tempat Tidur Merpati | `dovecot-core dovecot-imapd dovecot-lmtpd dovecot-ldap` | `dovecot` (termasuk dukungan LDAP) |
| Chroot Default | `smtpd` di-chroot di `/var/spool/postfix` (`chroot = y`) | `chroot = n` secara default |
| File Log Surat | `/var/log/mail.log` (+ `journalctl -u postfix`) | `/var/log/maillog` (+ `journalctl -u postfix`) |
| Jalur Bundel CA | `/etc/ssl/certs/ca-certificates.crt` | `/etc/pki/tls/certs/ca-bundle.crt` |
| Kerangka MAC | AppArmor (opsional) | SELinux Enforcing (`setsebool` untuk jalur non-standar/LDAP) |

### 9.2 Langkah Implementasi Inti
1. **Buat pengguna sistem `vmail`** (UID/GID `5000`) untuk memiliki semua pohon `Maildir` virtual:
   ``` pesta
   sudo groupadd -g 5000vmail
   sudo useradd -g vmail -u 5000 -d /var/mail/vhosts -s /usr/sbin/nologin -m vmail
   ```
2. **Konfigurasi Postfix `main.cf`**:
   ``` ini
   namahostsaya = mail.example.org
   domainku = contoh.org
   asal saya = $domain saya
   tujuanku = localhost
   virtual_mailbox_domains = contoh.org
   virtual_mailbox_maps = ldap:/etc/postfix/ldap-users.cf
   virtual_transport = lmtp:unix:private/dovecot-lmtp
   smtpd_sasl_type = tempat perlindungan merpati
   smtpd_sasl_path = pribadi/auth
   smtpd_tls_security_level = mungkin
   smtp_tls_security_level = mungkin
   ```
3. **Konfigurasi Postfix `master.cf` (`submission` 587)**:
   ```teks
   penyerahan inet n - y - - smtpd
     -o syslog_name=postfix/pengiriman
     -o smtpd_tls_security_level=enkripsi
     -o smtpd_sasl_auth_enable=ya
     -o smtpd_recipient_restrictions=izin_sasl_authenticated,tolak
   ```
4. **Konfigurasi soket Dovecot `10-master.conf`** di dalam `/var/spool/postfix/private/`:
   ```hcl
   layanan lmtp {
     unix_listener /var/spool/postfix/private/dovecot-lmtp {
       modus = 0600
       pengguna = postfix
       grup = postfix
     }
   }
   autentikasi layanan {
     unix_listener /var/spool/postfix/private/auth {
       modus = 0660
       pengguna = postfix
       grup = postfix
     }
   }
   ```
5. **Integrasikan milter Rspamd** di Postfix `main.cf`:
   ``` ini
   smtpd_milters = inet:127.0.0.1:11332
   non_smtpd_milters = $smtpd_milters
   milter_default_action = kegagalan sementara
   ```

---

## 10. Verifikasi dan Validasi

1. **Pemeriksaan Sintaks & Konfigurasi**:
   ``` pesta
   pemeriksaan sudo postfix
   sudo doveconf -n >/dev/null
   ```
2. **Otentikasi Dovecot & UserDB**:
   ``` pesta
   sudo doveadm pengguna alice@example.org
   sudo doveadm auth test alice@example.org 'Password123'
   ```
3. **Pengiriman SMTP + TLS + Pemeriksaan Otentikasi (`swaks`)**:
   ``` pesta
   swaks --ke bob@example.org --dari alice@example.org \
     --server mail.example.org:587 --tls --auth POLOS \
     --auth-user alice@example.org --auth-password 'Password123'
   ```
4. **Pemeriksaan TLS IMAPS**:
   ``` pesta
   openssl s_client -hubungkan mail.example.org:993 -tenang
   # Kirim: a1 LOGIN alice@example.org Kata sandi123
   # Kirim : a2 PILIH INBOX
   ```
5. **DNS & Catatan Otentikasi**:
   ``` pesta
   gali +contoh MX pendek.org
   gali +contoh TXT pendek.org
   gali +TXT pendek _dmarc.example.org
   ```

---

## 11. Pemecahan masalah

### 11.1 Metode Diagnostik Terstruktur 10 Langkah
1. **Lapisan isolasi**: Penyerahan (587), Relai (25), Pengiriman Lokal (LMTP), atau Pengambilan (993).
2. **Periksa daemon & soket**: `systemctl status postfix dovecot rspamd`, `ss -tlnp | grep -E '25|587|993'`.
3. **Periksa sintaks konfigurasi**: `postfix check`, `doveconf -n`.
4. **Periksa log**: `journalctl -u postfix -u dovecot -f` atau `/var/log/mail.log` (`/var/log/maillog` di RHEL).
5. **Periksa antrian**: `postqueue -p` (cari alasan penundaan seperti `Connection timed out`, `Host not found`, `Temporary lookup failure`).
6. **Uji DNS**: Verifikasi MX, A, PTR, SPF, DKIM, DMARC melalui `dig`.
7. **Tabel pencarian pengujian**: `postmap -q alice@example.org ldap:/etc/postfix/ldap-users.cf` dan `doveadm user alice@example.org`.
8. **Uji TLS**: `openssl s_client -starttls smtp -connect mail.example.org:587`.
9. **Uji SMTP end-to-end**: `swaks` dengan jejak protokol lengkap.
10. **Periksa izin & chroot**: Verifikasi kepemilikan `/var/spool/postfix/private/{auth,dovecot-lmtp}` dan kepemilikan `/var/mail/vhosts` (`vmail:vmail`).

### 11.2 Mode Kegagalan Umum
| Gejala | Akar Penyebab | Resolusi |
| :--- | :--- | :--- |
| `554 5.7.1 Relay access denied` di 587 | Klien tidak mengautentikasi atau `submission` tidak memiliki `permit_sasl_authenticated` | Centang `master.cf` `-o smtpd_sasl_auth_enable=yes` |
| `550 5.1.1 User unknown in virtual mailbox table` | Pencarian `virtual_mailbox_maps` gagal atau filter LDAP tidak cocok | Uji dengan `postmap -q` |
| `451 4.3.0 Temporary lookup failure` | LDAP/SQL tidak dapat dijangkau atau Rspamd mati dengan `milter_default_action = tempfail` | Periksa status `slapd` / `rspamd` |
| `warning: SASL: Connect to private/auth failed: Permission denied` | Izin soket Dovecot `service auth`/ketidakcocokan grup | Setel `user = postfix`, `group = postfix`, `mode = 0660` |
| Email keluar masuk ke Gmail/Spam M365 | PTR tidak ada/tidak cocok, SPF/DKIM/DMARC tidak ada, atau `From:` | Verifikasi FCrDNS PTR, publikasikan SPF+DKIM+DMARC |

---

## 12. Keamanan

1. **Mencegah Relai Terbuka**: `smtpd_relay_restrictions = permit_mynetworks, permit_sasl_authenticated, defer_unauth_destination`. Jangan pernah menyertakan CIDR publik sembarangan di `mynetworks`.
2. **Nonaktifkan Auth Teks Biasa**: Terapkan `smtpd_tls_auth_only = yes` (Postfix) dan `disable_plaintext_auth = yes` (Dovecot).
3. **Pengerasan TLS**: Nonaktifkan SSLv3/TLSv1.0/TLSv1.1; atur `smtpd_tls_mandatory_protocols = >=TLSv1.2`.
4. **Anti-Spoofing**: Aktifkan `smtpd_sender_login_maps` dengan `reject_authenticated_sender_login_mismatch` sehingga pengguna terautentikasi `alice` tidak dapat memalsukan `MAIL FROM:<ceo@example.org>`.
5. **Malware & Phishing**: Gabungkan **Rspamd** (pemfilteran DKIM/DMARC/SPF/Bayes/URL) dengan **ClamAV** melalui milter untuk menolak lampiran berbahaya pada waktu SMTP (`550`) daripada menghasilkan pentalan.

---

## 13. Rekayasa Lanjutan

- **MTA-STS & DANE**: Mencegah serangan penurunan versi TLS aktif pada port 25 dengan menerbitkan kebijakan TLS yang ketat melalui HTTPS (`_mta-sts.example.org` + `https://mta-sts.example.org/.well-known/mta-sts.txt`) atau catatan TLSA yang ditandatangani DNSSEC (`_25._tcp.mail.example.org`).
- **Dovecot `mdbox` & Replikasi (`dsync`)**: Untuk kotak surat IOPS tinggi, `mdbox` mengemas beberapa pesan per file dengan indeks, dan `doveadm sync` (`dsync`) mereplikasi kotak surat di seluruh node Dovecot yang aktif/aktif.
- **Reputasi IP Keluar & Pembatasan Nilai**: Pisahkan email transaksional dari email massal, gunakan batas kecepatan `anvil(8)` (`smtpd_client_message_rate_limit`), dan pantau antrean pentalan.

---

## 14. Laboratorium Praktek

### Lab F6.1: Tumpukan Surat Virtual (Postfix + Dovecot + LDAP + Rspamd) dengan Injeksi Kesalahan
1. **Tujuan Pembelajaran**: Membangun server email domain virtual fungsional yang didukung oleh OpenLDAP, memverifikasi aliran SMTP/IMAPS, dan mendiagnosis kesalahan soket, DNS, dan autentikasi yang disuntikkan.
2. **Pengetahuan yang Diperlukan**: F5 (LDAP), F6 Bagian 1–13.
3. **Lingkungan yang Diperlukan**: 2 VM Linux (`mail1.lab.local`, `ldap1.lab.local` dari F5) + DNS lokal (`dnsmasq`/`bind9`) dengan data MX/PTR/SPF.
4. **Topologi**:
   ```teks
   [MUA (swaks/openssl)] --(:587/:993)--> [mail1 (Postfix + Dovecot + Rspamd)] --(ldaps:636)--> [ldap1]
   ```
5. **Pengalamatan & Penamaan**: `10.10.20.15` (`mail1.lab.local`), domain `lab.local`, `MX 10 mail1.lab.local`.
6. **Kondisi Awal**: `ldap1` berjalan dengan `uid=alice,ou=people,dc=lab,dc=local` (`mail: alice@lab.local`).
7. **Tugas**:
   - Buat pengguna `vmail` (`5000:5000`).
   - Instal `postfix`, `postfix-ldap`, `dovecot-core`, `dovecot-imapd`, `dovecot-lmtpd`, `dovecot-ldap`, `swaks`.
   - Konfigurasikan Postfix `ldap-users.cf`, `main.cf`, dan `master.cf` (`submission`).
   - Konfigurasikan Dovecot `auth-ldap.conf.ext`, `10-mail.conf`, `10-master.conf`, `10-ssl.conf`.
   - Kirim email percobaan melalui `swaks` pada port 587 dan ambil melalui `openssl s_client` pada port 993.
8. **Perilaku yang Diharapkan**: Pesan dimasukkan dalam antrean oleh `smtpd`/`cleanup`, dikirim melalui `lmtp` ke `/var/mail/vhosts/lab.local/alice/Maildir/new/`, dan terlihat melalui IMAPS `SELECT INBOX`.
9. **Perintah Verifikasi**:
   - `postqueue -p` (kosong)
   -`ls -la /var/mail/vhosts/lab.local/alice/Maildir/new/`
   -`doveadm mailbox status -u alice@lab.local messages INBOX`
10. **Skenario Kegagalan (Injeksi Kesalahan)**:
    - **Kesalahan A**: `chmod 000 /var/spool/postfix/private/auth`. Amati kegagalan SASL pada port 587.
    - **Kesalahan B**: Pecahkan `virtual_transport` menjadi `lmtp:unix:private/wrong-socket`. Amati pesan yang tersangkut di `postqueue -p` (`deferred`).
    - **Kesalahan C**: Ubah kepemilikan direktori `vmail` menjadi `root:root`. Amati pengiriman LMTP `Permission denied` di `journalctl -u dovecot`.
11. **Pemecahan Masalah Sistematis**: Gunakan Bagian 11.1 langkah 1–10 untuk mengisolasi setiap kesalahan.
12. **Pembersihan & Pemulihan**: Pulihkan izin soket (`0660 postfix:postfix`), perbaiki `virtual_transport`, `chown -R vmail:vmail /var/mail/vhosts`, dan jalankan `postqueue -f`.
13. **Eksperimen Lebih Lanjut**: Tambahkan Roundcube dengan penandatanganan PostgreSQL dan Rspamd DKIM.

---

## 15. Penilaian

| Tingkat | Kompetensi | Perintah Penilaian |
| :--- | :--- | :--- |
| **Level 1 (Ingat)** | Arsitektur | Tentukan MUA, MSA, MTA, dan MDA, serta nyatakan port standar dan model TLS untuk masing-masingnya. |
| **Level 2 (Pemahaman)** | Protokol | Jelaskan perbedaan antara amplop SMTP (`MAIL FROM`) dan header RFC 5322 (`From:`), dan mengapa SPF/DKIM/DMARC memperhatikan keduanya. |
| **Tingkat 3 (Aplikasi)** | Konfigurasi | Tulis blok Postfix `master.cf` `submission` yang menerapkan TLS dan Dovecot SASL sambil membiarkan port 25 tidak diautentikasi untuk lalu lintas MX masuk. |
| **Level 4 (Analisis)** | Pemecahan Masalah | `postqueue -p` menunjukkan 500 pesan terjebak di `deferred` dengan `status=deferred (connect to mail.example.org[private/dovecot-lmtp]: No such file or directory)`. Identifikasi akar permasalahan dan perbaiki. |
| **Level 5 (Arsitektur)** | Desain sistem | Jelaskan kapan RDBMS (PostgreSQL/MariaDB/SQLite) diperlukan vs. tidak diperlukan dalam arsitektur Postfix + Dovecot + Roundcube + LDAP. |

---

## 16. Referensi

- **RFC 5321**: *Protokol Transfer Surat Sederhana (SMTP)*
- **RFC 5322**: *Format Pesan Internet*
- **RFC 6409**: *Pengiriman Pesan melalui Surat*
- **RFC 8314**: *Cleartext Dianggap Usang: Penggunaan TLS untuk Pengiriman dan Akses Email*
- **RFC 9051**: *Protokol Akses Pesan Internet (IMAP) - Versi 4rev2*
- **RFC 2033**: *Protokol Transfer Surat Lokal (LMTP)*
- **RFC 7208**: *Kerangka Kebijakan Pengirim (SPF)*
- **RFC 6376**: *Tanda Tangan DomainKeys Identified Mail (DKIM)*
- **RFC 7489**: *Otentikasi, Pelaporan, dan Kesesuaian Pesan Berbasis Domain (DMARC)*
- **Dokumentasi Resmi Postfix**: https://www.postfix.org/documentation.html
- **Dokumentasi Resmi Dovecot**: https://doc.dovecot.org/
- **Halaman Manual Linux**: `postfix(1)`, `postconf(1)`, `postqueue(1)`, `postsuper(1)`, `master(5)`, `doveadm(1)`, `swaks(1)`
