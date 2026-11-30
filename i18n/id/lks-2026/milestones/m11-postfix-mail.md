---
i18n:
  source: lks-2026/milestones/m11-postfix-mail.md
  source_hash: f8b137acbaeb
  status: translated
---

# Milestone 11: Postfix Mail Transfer Agent (MTA) dengan LDAP & Dovecot LMTP

- **Host Sasaran:** `int-mail.nusantara.id` (`vmbr3=INT`)
- **OS Lab Utama:** Debian 12 (Bookworm)
- **Domain:** `nusantara.id`
- **Pencapaian Prasyarat:** M01–M10 (Jaringan pada `vmbr3=INT`, data DNS `MX`/`A`, TLS PKI `mail.pem`, direktori OpenLDAP `dc=nusantara,dc=id` dengan akun layanan `uid=svc-mail,ou=services,dc=nusantara,dc=id` dan grup `mail` yang berisi `boaz` dan `budi`)

---

## A. Tujuan Pembelajaran

Pada akhir pencapaian ini, Anda akan merekayasa, mengamankan, dan memvalidasi **Agen Transfer Surat Postfix (MTA)** tingkat produksi di `int-mail.nusantara.id` untuk domain `nusantara.id`. Secara khusus, Anda akan:

1. Konfigurasikan Postfix untuk menerima email untuk domain virtual `nusantara.id` tanpa memerlukan akun UNIX `/etc/passwd` lokal.
2. Integrasikan Postfix dengan OpenLDAP (`uid=svc-mail,ou=services,dc=nusantara,dc=id`) sehingga hanya anggota grup `mail` (`boaz`, `budi`) yang dikenali sebagai penerima virtual yang valid.
3. Aktifkan Pengiriman SMTP yang diautentikasi pada **port 587** (`submission`) dengan enkripsi wajib **STARTTLS** menggunakan `mail.pem` dan autentikasi **Dovecot SASL**.
4. Rutekan email masuk dan yang dikirimkan secara lokal ke penyimpanan virtual **Maildir** melalui **Dovecot LMTP** melalui soket domain UNIX lokal.
5. Verifikasi negosiasi TLS, SMTP AUTH, dan pengiriman end-to-end menggunakan `openssl s_client`, `postmap`, `postqueue`, dan `swaks`.

---

## B. Prasyarat & Konteks Lab

Sebelum memulai, verifikasi bahwa dependensi dari pencapaian sebelumnya ini sudah beroperasi:

| Komponen | Status yang Diharapkan pada `nusantara.id` | Perintah Verifikasi |
| :--- | :--- | :--- |
| **Nama Host & FQDN** | `int-mail.nusantara.id` memutuskan ke IP server email di `vmbr3=INT` | `hostnamectl` dan `hostname -f` |
| **Catatan DNS** | `A int-mail.nusantara.id` dan `MX nusantara.id -> int-mail.nusantara.id` | `dig +short MX nusantara.id` |
| **Sertifikat TLS** | `mail.pem` (sertifikat + kunci pribadi atau sertifikat/pasangan kunci) dapat dibaca oleh daemon root/mail | `openssl x509 -in /etc/ssl/mail/mail.pem -noout -subject -dates` |
| **Direktori OpenLDAP** | `dc=nusantara,dc=id` dapat dijangkau; `uid=svc-mail,ou=services,dc=nusantara,dc=id` dapat mengikat; `cn=mail,ou=groups,dc=nusantara,dc=id` berisi `boaz` dan `budi` | `ldapwhoami -x -H ldap://ldap.nusantara.id -D "uid=svc-mail,ou=services,dc=nusantara,dc=id" -W` |

> [!CATATAN]
> Di lab ini, `mail.pem` ditempatkan di `/etc/ssl/mail/mail.pem` (berisi sertifikat server, CA perantara, dan kunci pribadi, atau dipasangkan dengan `/etc/ssl/mail/mail.key`—Postfix mendukung penunjukan `smtpd_tls_cert_file` dan `smtpd_tls_key_file` ke file gabungan PEM yang sama). Sesuaikan jalur jika pencapaian PKI Anda menempatkan `mail.pem` di tempat lain.

---

## C. Konsep Inti & Dasar-Dasar Protokol

### Model Mental Progresif: Saluran Email sebagai Perlombaan Estafet
1. **Level 1 (Pemisahan Peran):** Tidak ada daemon tunggal yang menghadapi lalu lintas SMTP internet yang tidak tepercaya dan menulis langsung ke kotak surat pengguna sebagai `root`. Email modern membagi alur menjadi tiga peran berbeda: **MSA** (menerima email dari pengguna yang diautentikasi pada port 587), **MTA** (merutekan/mengantri pesan antar domain pada port 25), dan **MDA** (menulis pesan yang diterima dengan aman ke kotak surat pengguna melalui LMTP).
2. **Level 2 (Pemisahan Identitas):** Di perusahaan yang didukung direktori (`dc=nusantara,dc=id`), `boaz@nusantara.id` adalah entri LDAP, *bukan* pengguna login Linux `/etc/passwd` di `int-mail`. Postfix memverifikasi keberadaan penerima melalui peta `ldap:` (`virtual_mailbox_maps`) dan mendelegasikan I/O disk ke Dovecot LMTP yang berjalan sebagai identitas tunggal `vmail:vmail` (`5000:5000`) yang tidak memiliki hak istimewa.
3. **Level 3 (Antrian yang Dipisahkan Hak Istimewa):** Postfix sendiri adalah supervisor (`master`) yang mengoordinasikan pekerja dengan tujuan tunggal yang terisolasi (`smtpd`, `cleanup`, `qmgr`, `lmtp`). Bahkan jika `smtpd` disusupi di jaringan, ia berjalan dalam chroot dan tidak memiliki hak istimewa (`postfix`), tidak dapat menyentuh `/etc/shadow` atau `/var/mail/vhosts/`.

### 1. Peran SMTP: MSA vs. MTA vs. MDA
- **MTA (Agen Transfer Surat) — Port 25 (SMTP):** Relai email server-ke-server. Menerima email dari domain eksternal untuk `nusantara.id` dan meneruskan email keluar. Port 25 **tidak boleh** memerlukan autentikasi untuk email masuk dari MTA eksternal, dan **tidak boleh** bertindak sebagai relai terbuka.
- **MSA (Mail Submission Agent) — Port 587 (Submission):** Injeksi email klien-ke-server (misalnya, Thunderbird, Roundcube). **Memerlukan** TLS (`STARTTLS`) dan autentikasi (`SMTP AUTH`) sebelum menerima email untuk diteruskan.
- **MDA (Mail Delivery Agent) — LMTP (Local Mail Transfer Protocol):** Mentransfer email yang diterima dari Postfix ke penyimpanan kotak surat pengguna. Di sini, **Dovecot LMTP** bertindak sebagai MDA, menulis pesan ke dalam format Maildir dan memperbarui indeks/kuota Dovecot secara atom.

### 2. Pengorbanan Rekayasa: `Maildir` vs. `mbox`
| Karakteristik | `mbox` | `Maildir` (**Terpilih**) |
| :--- | :--- | :--- |
| **Struktur Penyimpanan** | File datar tunggal per folder (semua pesan digabungkan dengan pembatas `From `) | Pohon direktori (`cur/`, `new/`, `tmp/`) dengan satu file per pesan |
| **Konkurensi / Penguncian** | Memerlukan kunci `flock`/`fcntl` tingkat file; rentan terhadap korupsi pada NFS atau akses IMAP/MDA secara bersamaan | Pengiriman atom bebas kunci (`tmp/` $\rightarrow$ `new/` melalui POSIX `rename()`) |
| **Cadangan & Penghapusan** | Menghapus satu pesan akan menulis ulang seluruh file multi-GB (`O(N)` I/O) | Pencadangan tambahan dan penghapusan `O(1)` `unlink()` |
| **Penggunaan Postfix / Dovecot** | Warisan | **Standar untuk kotak surat virtual** |

### 3. Rekayasa Trade-Off: Domain Virtual (`virtual_mailbox_domains`) vs. Domain UNIX Lokal (`mydestination`)
- **`mydestination` (Lokal):** Memetakan penerima ke pengguna sistem `/etc/passwd` (`local(8)`). Memerlukan pembuatan akun OS untuk setiap karyawan, menggabungkan identitas shell/OS dengan identitas email.
- **`virtual_mailbox_domains` (Virtual — Terpilih):** Memisahkan alamat email (`boaz@nusantara.id`) dari akun OS. Semua kotak surat virtual berbagi satu pemilik sistem khusus yang tidak memiliki hak istimewa (`vmail:vmail`, UID/GID `5000`), sementara OpenLDAP mengontrol siapa yang ada dan termasuk dalam grup `mail`.

---

## D. Arsitektur & Aliran Data

```mermaid
flowchart LR
    Client["MUA / Roundcube / swaks"] -->|"1. TCP :587 + STARTTLS + AUTH"| PostfixSMTPD["Postfix smtpd (MSA)"]
    PostfixSMTPD -->|"2. SASL Auth Check (private/auth)"| DovecotAuth["Dovecot Auth Daemon"]
    DovecotAuth -->|"3. LDAP Bind / Group Check"| LDAP["OpenLDAP (dc=nusantara,dc=id)"]
    PostfixSMTPD -->|"4. Queue & Recipient Lookup"| PostfixQMGR["Postfix cleanup / qmgr"]
    PostfixQMGR -->|"5. LDAP virtual_mailbox_maps"| LDAP
    PostfixQMGR -->|"6. LMTP unix:private/dovecot-lmtp"| DovecotLMTP["Dovecot LMTP (MDA)"]
    DovecotLMTP -->|"7. Atomic Write (vmail:5000)"| Maildir["/var/mail/vhosts/nusantara.id/{boaz,budi}/Maildir"]
```


### Arsitektur Daemon Modular Postfix
Postfix bukanlah biner monolitik; `master` mengawasi daemon khusus yang dipisahkan hak istimewanya:
- **`master`:** PID 1 dari Postfix; memunculkan daemon pekerja sesuai permintaan per `/etc/postfix/master.cf`.
- **`smtpd`:** Mendengarkan pada port TCP (25, 587), menangani mesin status SMTP, TLS, dan delegasi SASL.
- **`cleanup`:** Memvalidasi header, menulis ulang alamat, dan menulis file antrean ke `incoming/`.
- **`qmgr`:** Manajer antrian; menjadwalkan pengiriman dari `active/` dan percobaan ulang dari `deferred/`.
- **`lmtp`:** Daemon klien yang menggunakan LMTP melalui `/var/spool/postfix/private/dovecot-lmtp` untuk menyerahkan pesan ke Dovecot.
- **`trivial-rewrite`:** Menyelesaikan kelas alamat (`local`, `virtual`, `relay`, `default`).

---

## E. Ketergantungan & Inventaris Paket

| Paket (Debian 12) | Tujuan | Biner / Perpustakaan Kunci |
| :--- | :--- | :--- |
| `postfix` | Rangkaian daemon MTA inti (`master`, `qmgr`, `smtpd`, `lmtp`) | `/usr/sbin/postfix`, `/usr/sbin/postconf`, `/usr/sbin/postmap`, `/usr/sbin/postqueue` |
| `postfix-ldap` | Pustaka bersama dinamis (`postfix-ldap.so`) untuk tabel pencarian `ldap:` | `/usr/lib/postfix/postfix-ldap.so` |
| `swaks` | Swiss Army Knife untuk SMTP — pengujian TLS, AUTH, dan header dengan skrip | `/usr/bin/swaks` |
| `openssl` | Inspeksi jabat tangan TLS dan verifikasi sertifikat | `/usr/bin/openssl` |
| `ldap-utils` | Verifikasi kueri LDAP langsung (`ldapsearch`, `ldapwhoami`) | `/usr/bin/ldapsearch` |
| `mailutils` (opsional) | Inspeksi email CLI lokal (`mailq` disediakan oleh Postfix) | `/usr/bin/mail` |

---

## F. Tata Letak & Izin Sistem File

| Jalur | Pemilik : Grup | Modus | Tujuan |
| :--- | :--- | :--- | :--- |
| `/etc/postfix/main.cf` | `root:root` | `0644` | Parameter Global Postfix |
| `/etc/postfix/master.cf` | `root:root` | `0644` | Definisi daemon (`smtp`, `submission`, `lmtp`) |
| `/etc/postfix/ldap-vmailbox.cf` | `root:postfix` | `0640` | Tabel pencarian LDAP berisi kata sandi pengikat `svc-mail` (TIDAK boleh terbaca oleh dunia) |
| `/etc/ssl/mail/mail.pem` | `root:ssl-cert` (atau `root:root`) | `0640` | Sertifikat TLS dan kunci pribadi (`master` dibaca sebagai `root` sebelum menghilangkan hak istimewa) |
| `/var/spool/postfix/` | `root:root` | `0755` | Direktori chroot dan antrian postfix (`incoming`, `active`, `deferred`) |
| `/var/spool/postfix/private/auth` | `postfix:postfix` | `0660` | Soket Dovecot SASL (dibuat oleh Dovecot di M12) |
| `/var/spool/postfix/private/dovecot-lmtp` | `postfix:postfix` | `0660` | Soket LMTP Dovecot (dibuat oleh Dovecot di M12) |
| `/var/mail/vhosts/nusantara.id/` | `vmail:vmail` | `0770` | Akar Maildir Virtual (UID/GID `5000`) |

---

## G. Anatomi Komando

Setiap perintah utama dalam pencapaian ini dianalisis menggunakan **10 bagian Pedagogi Perintah (A–J)**.

### Perintah 1: `postconf` — Periksa dan Modifikasi `main.cf` dengan Aman

#### A. Masalah & Motivasi
Mengedit `/etc/postfix/main.cf` secara manual dengan `nano`/`vi` berisiko menimbulkan kunci duplikat (yang terakhir diam-diam menang), kesalahan ketik pada nama parameter, atau kesalahan sintaksis. `postconf` mem-parsing tabel parameter internal Postfix yang tepat, mencegah penulisan parameter yang tidak valid dan memungkinkan audit pengaturan non-default.

#### B. Identitas Perintah
- **Biner:** `/usr/sbin/postconf` (paket `postfix`)
- **Peran:** Pembaca konfigurasi postfix, validator, dan editor atom untuk `main.cf` dan `master.cf`.

#### C. Tata Bahasa Sintaks

```text
postconf [-d | -n | -M | -m] [-e "parameter = value" ...]
```


#### D. Penjelasan Token demi Token

```bash
sudo postconf -e "virtual_mailbox_domains = nusantara.id"
```

| Tanda | Peran | Mekanisme / Arti |
| :--- | :--- | :--- |
| `sudo` | Pembungkus Hak Istimewa | Diperlukan untuk `-e` karena `/etc/postfix/main.cf` dimiliki oleh `root:root` (`0644`). |
| `postconf` | Biner | Memanggil `/usr/sbin/postconf`. |
| `-e` | Sunting Bendera | Memperbarui baris `parameter = value` yang ada di `/etc/postfix/main.cf` atau menambahkannya jika tidak ada. |
| `"virtual_mailbox_domains = nusantara.id"` | Argumen Nilai-Kunci | Kutipan mencegah shell terbelah pada ruang di sekitar `=`. |

#### E. Analisis Keputusan Rekayasa
- **`postconf -e` vs. manual `echo >> main.cf`:** Menambahkan dengan `echo` akan membuat entri duplikat jika parameter sudah ada (sering kali disetel oleh penginstal paket `postfix` Debian, misalnya `mydestination`). `postconf -e` menggantikan di tempatnya dengan bersih.
- **Tanda inspeksi baca-saja:** `postconf -n` menunjukkan **hanya** parameter non-default; `postconf -d` menunjukkan default yang dikompilasi; `postconf -M` membuang layanan `master.cf`; `postconf -m` mencantumkan driver tabel pencarian yang didukung (`ldap`, `hash`, `lmdb`, dll.).

#### F. Semantik I/O
- **stdin:** Tidak dibaca.
- **stdout:** Mencetak parameter yang ditanyakan (untuk `-n`, `-d`, `-m`, `-M`) atau tidak sama sekali (untuk `-e`).
- **stderr:** Mencetak peringatan untuk nama parameter yang tidak diketahui (`postconf: warning: ...: unknown parameter`) atau kesalahan izin.
- **Kode Keluar:** `0` = sukses; `1` = opsi tidak valid, konfigurasi tidak terbaca, atau izin ditolak.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
postconf -m | grep -w ldap
sudo postconf -e "virtual_mailbox_domains = nusantara.id"
postconf -n | grep virtual_mailbox_domains
```

Diharapkan: `ldap` muncul di `postconf -m`, dan `postconf -n` mencetak `virtual_mailbox_domains = nusantara.id`.

#### H. Variasi & Contoh Kontra
- **Kesalahan Ekspansi Shell `$`:** Menjalankan `sudo postconf -e "myorigin = $mydomain"` (`$mydomain` yang tidak di-escape di dalam tanda kutip ganda) menyebabkan Bash memperluas `$mydomain` ke string kosong! Selalu keluar dari `\$mydomain` atau gunakan tanda kutip tunggal: `'myorigin = $mydomain'`.
- **Contoh tandingan (Lupa Muat Ulang):** `postconf -e` menulis ke disk; menjalankan daemon `master`/`smtpd` **tidak** melihat perubahan hingga `postfix reload` (atau `systemctl reload postfix`).

#### I. Verifikasi & Pemecahan Masalah
- Selalu jalankan `sudo postfix check` setelah `postconf -e` mengedit, lalu `postconf -n` untuk mengonfirmasi nilai efektif.

#### J. Penemuan & Transfer
- `man 1 postconf`, `man 5 postconf` (mencantumkan setiap parameter Postfix dan defaultnya).

---

### Perintah 2: `postmap` — Menguji Tabel Pencarian Tanpa Mengirim Email

#### A. Masalah & Motivasi
Men-debug sintaks LDAP `query_filter` dengan mengirimkan email percobaan melalui `smtpd` $\rightarrow$ `cleanup` $\rightarrow$ `qmgr` lambat dan berisik. `postmap -q` memanggil driver `postfix-ldap.so` Postfix langsung dari CLI sehingga Anda dapat menguji `boaz@nusantara.id` dan kasus negatif dalam milidetik.

#### B. Identitas Perintah
- **Biner:** `/usr/sbin/postmap` (paket `postfix`)
- **Peran:** Pembuat tabel pencarian Postfix (untuk file `hash:`/`lmdb:`) dan penguji kueri (`-q` untuk semua jenis peta termasuk `ldap:`).

#### C. Tata Bahasa Sintaks

```text
postmap -q <search-key> <map-type>:<map-file>
```


#### D. Penjelasan Token demi Token

```bash
sudo postmap -q boaz@nusantara.id ldap:/etc/postfix/ldap-vmailbox.cf
```

| Tanda | Peran | Mekanisme / Arti |
| :--- | :--- | :--- |
| `sudo` | Pembungkus Hak Istimewa | Diperlukan karena `/etc/postfix/ldap-vmailbox.cf` adalah `0640 root:postfix` (berisi `bind_pw`). |
| `postmap` | Biner | Memanggil `/usr/sbin/postmap`. |
| `-q` | Bendera Kueri | Mengkueri tabel yang ditentukan untuk kunci yang sama persis dan mencetak nilai yang dipetakan ke `stdout`. |
| `boaz@nusantara.id` | Kunci Pencarian | Diganti menjadi `%s` di dalam `query_filter` di `ldap-vmailbox.cf`. |
| `ldap:/etc/postfix/ldap-vmailbox.cf` | Penentu Peta | `ldap:` memilih `/usr/lib/postfix/postfix-ldap.so`; jalurnya menunjuk ke konfigurasi LDAP. |

#### E. Analisis Keputusan Rekayasa
- **Mengapa `postmap -q` dan bukan `ldapsearch` saja?** `ldapsearch` membuktikan OpenLDAP berfungsi, namun `postmap -q` membuktikan *pustaka `postfix-ldap.so` dari Postfix telah diinstal, dapat membaca `ldap-vmailbox.cf`, dan memformat `result_format = %s/Maildir/` dengan benar.

#### F. Semantik I/O
- **stdin:** Tidak dibaca (kecuali `-q -` digunakan untuk kueri stdin batch).
- **stdout:** Mencetak nilai yang diselesaikan (mis., `boaz/Maildir/`) jika ditemukan; kosong jika tidak ditemukan.
- **stderr:** Mencetak kesalahan pengikatan/koneksi LDAP (misalnya, `dict_ldap_connect: Unable to bind...`).
- **Kode Keluar:** `0` = kunci ditemukan; `1` = kunci tidak ditemukan (atau kesalahan pencarian).

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
sudo postmap -q boaz@nusantara.id ldap:/etc/postfix/ldap-vmailbox.cf
# Output: boaz/Maildir/ (exit 0)
sudo postmap -q nonexistent@nusantara.id ldap:/etc/postfix/ldap-vmailbox.cf
echo $?
# Output: 1 (no stdout)
```


#### H. Variasi & Contoh Kontra
- **Debug LDAP Verbose:** `sudo postmap -v -q boaz@nusantara.id ldap:/etc/postfix/ldap-vmailbox.cf` mencetak DN pengikatan LDAP yang tepat, filter pencarian, dan atribut yang dikembalikan.
- **Counterexample (Berjalan tanpa `sudo`):** Gagal dengan `open /etc/postfix/ldap-vmailbox.cf: Permission denied` karena filenya adalah `0640 root:postfix`.

#### I. Verifikasi & Pemecahan Masalah
- Kode keluar `1` dengan `stderr` kosong berarti kueri LDAP berhasil tetapi cocok dengan 0 entri (periksa atribut `memberOf` atau `mail`). Kode keluar `1` dengan output `stderr` berarti kesalahan pengikatan/jaringan/sintaks.

#### J. Penemuan & Transfer
- `man 1 postmap`, `man 5 ldap_table`.

---

### Perintah 3: `postqueue` — Periksa dan Kontrol Antrean Email Postfix

#### A. Masalah & Motivasi
Ketika Dovecot LMTP tidak aktif untuk sementara atau DNS gagal, Postfix tidak menghapus pesan yang diterima—tetapi memindahkannya ke antrian `deferred`. Teknisi memerlukan cara yang aman dan non-destruktif untuk memeriksa pesan dalam antrean, melihat *mengapa* pengiriman ditunda, dan segera melakukan percobaan ulang setelah kesalahan mendasar diperbaiki.

#### B. Identitas Perintah
- **Biner:** `/usr/sbin/postqueue` (paket `postfix`; `mailq` adalah symlink/alias ke `postqueue -p`)
- **Peran:** Antarmuka pengguna tanpa hak istimewa ke manajer antrian Postfix (`qmgr` / `showq`).

#### C. Tata Bahasa Sintaks

```text
postqueue -p | -f | -i <queue-id> | -j
```


#### D. Penjelasan Token demi Token

```bash
postqueue -p
```

| Tanda | Peran | Mekanisme / Arti |
| :--- | :--- | :--- |
| `postqueue` | Biner | Memanggil `/usr/sbin/postqueue` (terhubung ke soket `showq` / `qmgr`). |
| `-p` | Cetak Bendera | Mencetak ringkasan gaya `mailq` tradisional dari semua pesan di antrean `active`, `deferred`, dan `hold`, termasuk pengirim, penerima, dan alasan penangguhan. |

#### E. Analisis Keputusan Rekayasa
- **`postqueue -p` vs. `ls /var/spool/postfix/deferred`:** File antrian adalah catatan terstruktur biner (format internal `qmgr`) yang tersebar di subdirektori hash. `postqueue -p` (atau `postqueue -j` untuk keluaran JSON) dengan aman mendekode pengirim, ukuran, ID antrean, dan alasan kesalahan melalui daemon `showq`.

#### F. Semantik I/O
- **stdin:** Tidak dibaca.
- **stdout:** Mencetak `Mail queue is empty` atau tabel ID Antrean, ukuran, stempel waktu, dan `(reason)`.
- **stderr:** Kesalahan jika Postfix `master` dihentikan (`postqueue: warning: Mail system is down`).
- **Kode Keluar:** `0` = antrian yang ditanyakan/dihapus; bukan nol pada kesalahan soket fatal.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
postqueue -p
# If deferred messages exist after fixing Dovecot LMTP:
sudo postqueue -f
```


#### H. Variasi & Contoh Kontra
- **`postqueue -j`:** Menghasilkan satu objek JSON per pesan yang antri—ideal untuk pembuatan skrip/pemantauan.
- **`sudo postqueue -f`:** Menghapus seluruh antrean (meminta `qmgr` untuk segera mencoba kembali semua email yang ditangguhkan).
- **Counterexample (`rm -rf /var/spool/postfix/deferred/*`):** Jangan pernah memasukkan file antrian `rm` secara manual saat Postfix sedang berjalan; gunakan `sudo postsuper -d <QUEUE_ID>` untuk menghapus pesan yang macet dengan aman.

#### I. Verifikasi & Pemecahan Masalah
- Setelah `sudo postqueue -f`, jalankan kembali `postqueue -p` dan ikuti `journalctl -u postfix` untuk mengonfirmasi `status=sent (250 2.0.0 ...)` melalui LMTP.

#### J. Penemuan & Transfer
- `man 1 postqueue`, `man 1 postsuper`.

---

### Perintah 4: `swaks` — Tes Pengiriman Terotentikasi Ujung-ke-Ujung

#### A. Masalah & Motivasi
Menguji port SMTP 587 dengan `telnet` atau `openssl s_client` mentah memerlukan pengkodean string `AUTH PLAIN` base64 secara manual dan mengetikkan perintah SMTP dalam batas waktu yang ketat. `swaks` (*Pisau Swiss Army untuk SMTP*) mengotomatiskan `EHLO` $\rightarrow$ `STARTTLS` $\rightarrow$ `AUTH PLAIN` $\rightarrow$ `MAIL FROM` $\rightarrow$ `RCPT TO` $\rightarrow$ `DATA` dalam satu perintah yang dapat direproduksi dan mencetak transkrip protokol yang tepat.

#### B. Identitas Perintah
- **Biner:** `/usr/bin/swaks` (paket `swaks`, berbasis Perl)
- **Peran:** Klien diagnostik SMTP/ESMTP yang dapat dituliskan.

#### C. Tata Bahasa Sintaks

```text
swaks --to <addr> --from <addr> --server <host> --port <port> [--tls] [--auth <mech> --auth-user <user> --auth-password <pass>]
```


#### D. Penjelasan Token demi Token

```bash
swaks --to budi@nusantara.id --from boaz@nusantara.id \
  --server int-mail.nusantara.id --port 587 --tls \
  --auth PLAIN --auth-user boaz --auth-password 'LabPassword'
```

| Tanda | Peran | Mekanisme / Arti |
| :--- | :--- | :--- |
| `swaks` | Biner | Memanggil `/usr/bin/swaks`. |
| `--to budi@nusantara.id` | Amplop & Tajuk | Menyetel header SMTP `RCPT TO:<budi@nusantara.id>` dan `To:`. |
| `--from boaz@nusantara.id` | Amplop & Tajuk | Menyetel header SMTP `MAIL FROM:<boaz@nusantara.id>` dan `From:`. |
| `--server int-mail.nusantara.id` | Tuan Rumah Sasaran | Nama host/IP tujuan TCP. |
| `--port 587` | Pelabuhan Sasaran | Menyambungkan ke Pengiriman MSA (587) dan bukan port default 25. |
| `--tls` | Tingkatkan Bendera | Terbitkan `STARTTLS` setelah `EHLO`, lakukan jabat tangan TLS, lalu terbitkan ulang `EHLO`. |
| `--auth PLAIN` | Mekanisme SASL | Mengirim `AUTH PLAIN <base64(\0user\0pass)>` melalui aliran TLS terenkripsi. |
| `--auth-user boaz` | Kredensial | Nama pengguna diteruskan oleh Postfix ke Dovecot SASL (`private/auth`). |
| `--auth-password '...'` | Kredensial | Kata sandi untuk `boaz` (tanda kutip tunggal untuk melindungi karakter khusus seperti `!` dari Bash). |

#### E. Analisis Keputusan Rekayasa
- **Mengapa `--tls` dan bukan `--tlsc`?** Port 587 (`submission`, RFC 6409) menggunakan **TLS eksplisit** (peningkatan `STARTTLS` setelah `EHLO` teks biasa), sedangkan port 465 (`submissions`, RFC 8314) menggunakan TLS implisit (`--tlsc`). Menggunakan `--tlsc` pada port 587 hang menunggu ServerHello sementara Postfix menunggu `EHLO`.

#### F. Semantik I/O
- **stdin:** Tidak dibaca (kecuali `--body -` dilewati).
- **stdout:** Mencetak transkrip SMTP dua arah penuh (`=== Trying...`, `<- 220`, `-> EHLO`, `-> STARTTLS`, `TLS started`, `-> AUTH PLAIN`, `<- 235 2.7.0 Authentication successful`, `<- 250 2.0.0 Ok: queued as ...`).
- **Kode Keluar:** `0` = pesan diterima (`250 Ok`); bukan nol (misalnya, autentikasi `24` gagal, `27` RCPT ditolak, kesalahan TLS `29`) pada kegagalan protokol.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
swaks --to budi@nusantara.id --from boaz@nusantara.id \
  --server int-mail.nusantara.id --port 587 --tls \
  --auth PLAIN --auth-user boaz --auth-password 'LabPassword' \
  --header "Subject: LKS M11 Test" --body "Postfix -> Dovecot LMTP OK"
```

Amati `235 2.7.0 Authentication successful` dan `250 2.0.0 Ok: queued as <QUEUE_ID>`.

#### H. Variasi & Contoh Kontra
- **Pemeriksaan Sertifikat TLS:** `openssl s_client -connect int-mail.nusantara.id:587 -starttls smtp -servername int-mail.nusantara.id </dev/null` memverifikasi rantai sertifikat dan SNI secara independen dari `swaks`.
- **Contoh tandingan (Menghilangkan `--tls` pada port 587):** Postfix menolak `AUTH` sebelum `STARTTLS` karena `master.cf` menyetel `-o smtpd_tls_auth_only=yes` dan `-o smtpd_tls_security_level=encrypt` (`530 5.7.0 Must issue a STARTTLS command first`).

#### I. Verifikasi & Pemecahan Masalah
- Jika `swaks` gagal di `AUTH PLAIN` dengan `535 5.7.8 Error: authentication failed`, periksa izin Dovecot `auth` (`doveadm auth test`) dan `/var/spool/postfix/private/auth`.

#### J. Penemuan & Transfer
- `man 1 swaks`, `swaks --help`.

---

## H. Anatomi Konfigurasi

Konfigurasi postfix mencakup tiga file dengan tata bahasa berbeda: `/etc/postfix/main.cf`, `/etc/postfix/master.cf`, dan `/etc/postfix/ldap-vmailbox.cf`.

### 1. Tata Bahasa Tingkat Karakter

#### A.`/etc/postfix/main.cf` & `/etc/postfix/ldap-vmailbox.cf` (format `key = value`)
| Karakter / Token | Peran Sintaks | Perilaku & Kesalahan Umum |
| :--- | :--- | :--- |
| `#` | Komentar | Harus berada di **awal baris** (`# comment`). `#` sebaris di akhir baris nilai diperlakukan sebagai **bagian dari nilai**, BUKAN komentar! |
| `=` | Tugas | Memisahkan nama parameter dari nilai (`key = value`). Spasi di sekitar `=` bersifat opsional. |
| ` ` atau `\t` terkemuka | Kelanjutan Garis | Setiap baris yang dimulai dengan spasi ditambahkan ke nilai parameter **sebelumnya**. Jangan pernah membuat indentasi parameter mandiri! |
| `$` | Ekspansi Variabel | `$mydomain` diperluas ke nilai `mydomain` (evaluasi malas). Dalam perintah shell (`postconf -e`), keluar sebagai `\$mydomain`. |
| `,` atau ` ` | Pemisah Daftar | Parameter multinilai (`smtpd_recipient_restrictions`) menerima koma atau spasi. |
| `%s` | Placeholder Kueri LDAP | Di `ldap-vmailbox.cf`, `%s` digantikan oleh kunci pencarian lengkap (`boaz@nusantara.id`) di `query_filter`, dan oleh `result_attribute` (`boaz`) di `result_format`. |

#### B.`/etc/postfix/master.cf` (Tabel Posisi Tetap 8 Kolom)
Setiap baris layanan memiliki **tepatnya 8 kolom yang dipisahkan spasi**:

```text
# service   type  private  unpriv  chroot  wakeup  maxproc  command + args
submission  inet  n        -       y       -       -        smtpd
  -o syslog_name=postfix/submission
  -o smtpd_tls_security_level=encrypt
```

| Karakter / Token | Peran Sintaks | Perilaku & Kesalahan Umum |
| :--- | :--- | :--- |
| `-` | Tempat Penampung Bawaan | Menggunakan default Postfix yang dikompilasi untuk kolom tersebut (`private=y`, `unpriv=y`, `chroot=y`, `wakeup=never`, `maxproc=100`). |
| `y` / `n` | Bendera Boolean | `n` di `private` diperlukan untuk layanan `inet`; `y` di `chroot` membatasi `smtpd` ke `/var/spool/postfix/`. |
| Spasi terdepan + `-o` | Penggantian Per Layanan | Baris berindentasi meneruskan `-o param=value` ke daemon itu saja. **Tidak ada spasi** yang diperbolehkan di sekitar `=` di dalam `-o param=value` (gunakan koma atau `${var}` jika suatu nilai memerlukan spasi). |

### 2. Tingkat Semantik: Siklus Hidup Parser, Cakupan, Prioritas & Muat Ulang
1. **Hierarki Prioritas (Tertinggi ke Terendah):**
   - Penggantian `master.cf` `-o param=value` (dicakup pada layanan tersebut, misalnya, `submission` menyetel `smtpd_tls_security_level=encrypt` sedangkan port 25 menggunakan `may`).
   - `/etc/postfix/main.cf` (global; jika parameter muncul dua kali, kejadian **terakhir** menang).
   - Default Postfix yang dikompilasi (`postconf -d`).
2. **Validasi:** `sudo postfix check` memvalidasi sintaksis, jumlah kolom `master.cf`, dan izin direktori antrean tanpa menyentuh daemon yang sedang berjalan.
3. **Muat Ulang vs. Mulai Ulang:**
   - `systemctl reload postfix` (`postfix reload`): Memberi sinyal kepada `master` untuk membaca ulang `main.cf` dan `master.cf` dengan baik. Pekerja aktif `smtpd` menyelesaikan sesi mereka saat ini; koneksi baru dapatkan konfigurasi baru.
   - Mengubah `inet_interfaces`, `inet_protocols`, atau menambah/menghapus pengikatan port `master.cf` memerlukan `systemctl restart postfix`.
4. **Keamanan:** `/etc/postfix/ldap-vmailbox.cf` berisi `bind_pw` dalam teks biasa dan **harus** berupa `0640 root:postfix` sehingga `proxymap`/`trivial-rewrite` dapat membacanya sementara pengguna lokal yang tidak memiliki hak istimewa tidak dapat membacanya.

### 3. Petunjuk Inti `/etc/postfix/main.cf`
| Petunjuk | Tipe Data | Nilai Lab | Tujuan |
| :--- | :--- | :--- | :--- |
| `myhostname` | Tali (FQDN) | `int-mail.nusantara.id` | Identitas server di banner SMTP dan `HELO` |
| `mydomain` | Tali | `nusantara.id` | Nama domain bawaan |
| `myorigin` | Tali | `$mydomain` | Domain ditambahkan ke alamat lokal yang tidak memenuhi syarat |
| `mydestination` | Daftar | `localhost` | Domain UNIX lokal (**jangan** sertakan `nusantara.id` di sini saat menggunakan `virtual_mailbox_domains`!) |
| `virtual_mailbox_domains` | Daftar / Peta | `nusantara.id` | Domain dikirim melalui `virtual_transport` |
| `virtual_mailbox_maps` | Tabel Pencarian | `ldap:/etc/postfix/ldap-vmailbox.cf` | Memverifikasi penerima ada dan termasuk dalam grup `mail` |
| `virtual_transport` | Transportasi | `lmtp:unix:private/dovecot-lmtp` | Menyerahkan surat virtual ke Dovecot LMTP |
| `smtpd_tls_cert_file` | Jalur | `/etc/ssl/mail/mail.pem` | Rantai sertifikat server |
| `smtpd_tls_key_file` | Jalur | `/etc/ssl/mail/mail.pem` | Kunci pribadi (file yang sama jika `mail.pem` digabungkan) |
| `smtpd_tls_security_level` | Jumlah | `may` | TLS oportunistik pada port 25; ditimpa ke `encrypt` pada 587 |
| `smtpd_sasl_type` | Jumlah | `dovecot` | Mendelegasikan verifikasi SASL ke Dovecot |
| `smtpd_sasl_path` | Jalur Soket | `private/auth` | Relatif terhadap `/var/spool/postfix/` |
| `smtpd_recipient_restrictions` | Daftar | `permit_sasl_authenticated, permit_mynetworks, reject_unauth_destination` | Mencegah relai terbuka |

##### Bedah Rekayasa Direktif Demi Direktif (`main.cf` & `master.cf`)

1. **`myhostname = int-mail.nusantara.id` & `mydomain = nusantara.id`**
   - **Apa yang dikontrol:** Menetapkan nama domain yang sepenuhnya memenuhi syarat (FQDN) dan domain internet default dari server email.
   - **Makna operasional:** `myhostname` menentukan identitas host yang diumumkan dalam banner pembuka SMTP (`220 int-mail.nusantara.id ESMTP Postfix`) dan perintah keluar `HELO`/`EHLO`. MTA jarak jauh memverifikasi nama ini terhadap rekaman DNS PTR (RFC 5321).
   - **Perilaku bawaan:** Jika tidak disetel, defaultnya adalah `gethostname()`.

2. **`mydestination` vs `virtual_mailbox_domains`**
   - **Konflik Namespace Kritis Postfix:**
     - `mydestination = localhost`: Mendefinisikan domain yang dikirimkan ke akun lokal UNIX `/etc/passwd` melalui agen pengiriman `local(8)`.
     - `virtual_mailbox_domains = nusantara.id`: Mendefinisikan domain yang penggunanya dicari melalui tabel virtual (`virtual_mailbox_maps`) dan dikirimkan melalui `virtual_transport`.
   - **PERANGKAP FATAL:** Jika `nusantara.id` secara tidak sengaja ditambahkan ke `mydestination`, Postfix akan melewati LDAP dan mencoba mencari pengguna Linux lokal bernama `boaz` di `/etc/passwd`. Ketika tidak ditemukan, Postfix segera menolak email dengan status `550 5.1.1 User unknown in local recipient table`!

3. **`virtual_transport = lmtp:unix:private/dovecot-lmtp`**
   - **Apa yang dikontrol:** Agen pengiriman yang didelegasikan untuk menyimpan email masuk ke dalam kotak surat pengguna.
   - **Mengapa LMTP melalui soket UNIX:** Local Mail Transfer Protocol (RFC 2033) melalui domain socket lokal menghindari overhead forking proses yang berat dari program `deliver` warisan, memungkinkan Dovecot memperbarui cache indeks Maildir seketika, dan menyediakan kode status pengembalian per-penerima selama pengiriman multi-penerima.

4. **`virtual_mailbox_maps = ldap:/etc/postfix/ldap-vmailbox.cf`**
   - **Apa yang dikontrol:** Tabel pencarian validasi penerima.
   - **Batasan operasional:** Postfix melakukan kueri ke OpenLDAP selama fase SMTP `RCPT TO`. Jika email penerima tidak ada di LDAP, Postfix langsung menolak transaksi (`550 5.1.1 User unknown in virtual mailbox table`), yang secara total mencegah spam backscatter.

5. **`smtpd_sasl_type = dovecot` & `smtpd_sasl_path = private/auth`**
   - **Apa yang dikontrol:** Backend autentikasi SASL.
   - **Mekanika jalur soket:** Postfix secara default menjalankan daemon dalam lingkungan chroot di `/var/spool/postfix/`. Jalur relatif `private/auth` mengacu pada `/var/spool/postfix/private/auth`, yang terhubung langsung ke listener autentikasi Dovecot tanpa melintasi soket jaringan.

6. **`smtpd_recipient_restrictions`**
   - **Jalur evaluasi:** `permit_sasl_authenticated, permit_mynetworks, reject_unauth_destination`
   - **Urutan operasi:**
     1. `permit_sasl_authenticated`: Mengizinkan klien yang telah membuktikan identitasnya melalui SASL (misalnya webmail Roundcube).
     2. `permit_mynetworks`: Mengizinkan subnet IP tepercaya (`127.0.0.0/8`, `10.0.1.0/24`).
     3. `reject_unauth_destination`: Aturan pertahanan mutlak. Menolak email apa pun yang domain tujuannya tidak terdaftar di `virtual_mailbox_domains` atau `mydestination`.
   - **KEBOCORAN RELAY FATAL:** Menghilangkan `reject_unauth_destination` mengubah server menjadi Open Relay, memungkinkan host eksternal mana pun merutekan spam ke seluruh Internet melalui server Anda!

7. **`master.cf`: `submission inet n - y - - smtpd`**
   - **Apa yang dikontrol:** Layanan penyerahan khusus port 587 untuk klien mail user agent.
   - **Penggantian parameter:**
     - `-o smtpd_tls_security_level=encrypt`: Mewajibkan enkripsi STARTTLS sebelum kredensial apa pun dapat dikirimkan.
     - `-o smtpd_sasl_auth_enable=yes`: Mengharuskan pengguna mengautentikasi diri sebelum mengirimkan email.

---

#### Variasi Bermakna & Pemecahan Masalah

- **Submission vs SMTPS:** Port 587 menggunakan STARTTLS (dimulai dengan teks biasa, ditingkatkan melalui jabat tangan TLS). Port 465 (SMTPS) langsung membangun TLS pada saat koneksi TCP terbentuk (`smtpd_tls_wrappermode=yes`).
- **Memverifikasi Peta LDAP dari CLI:** Selalu verifikasi pencarian mailbox virtual menggunakan `postmap`:
  `postmap -q "boaz.salossa@nusantara.id" ldap:/etc/postfix/ldap-vmailbox.cf`

| Pola Kesalahan Konfigurasi | Jenis Kegagalan | Error / Gejala Diagnostik yang Teramati | Akar Masalah & Perbaikan Tepat |
| :--- | :--- | :--- | :--- |
| `nusantara.id` ada di `mydestination` | Penolakan Pengiriman | `550 5.1.1 <boaz.salossa@nusantara.id>: Recipient address rejected: User unknown in local recipient table` | Postfix merutekan penerima virtual ke pengiriman Unix lokal. Perbaikan: Atur `mydestination = localhost` dan cantumkan `nusantara.id` hanya di `virtual_mailbox_domains`. |
| Soket `private/auth` tidak terjangkau | Kegagalan Autentikasi SASL | Klien mail: `535 5.7.8 Error: authentication failed`; Log Postfix: `warning: SASL: Connect to private/auth failed` | Soket auth Dovecot hilang atau izin akses salah. Perbaikan: Verifikasi bahwa `service auth` Dovecot membuat `/var/spool/postfix/private/auth` dengan mode `0660`. |
| Kehilangan `reject_unauth_destination` | Kerentanan Open Relay | Server menerima dan merelai email yang ditujukan ke domain eksternal (`@gmail.com`) dari klien yang tidak berwenang. | Pembatasan penerima tidak lengkap. Perbaikan: Tambahkan `reject_unauth_destination` di akhir daftar `smtpd_recipient_restrictions`. |
| Izin file `ldap-vmailbox.cf` tidak terlindungi | Kredensial Terekspos | Peringatan audit keamanan: Kata sandi akun layanan LDAP terbaca oleh pengguna lokal biasa. | File konfigurasi dapat dibaca semua pengguna. Perbaikan: `chmod 640 /etc/postfix/ldap-vmailbox.cf && chown root:postfix /etc/postfix/ldap-vmailbox.cf`. |

---

## I. Implementasi Terpandu

### Pelajaran 1: Instal Paket & Buat Identitas Sistem `vmail`

```bash
sudo apt-get update
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y postfix postfix-ldap swaks openssl ldap-utils
```

Pastikan dukungan peta `ldap` dimuat:

```bash
postconf -m | grep -w ldap
```

Buat pemilik email virtual khusus tanpa hak istimewa (`vmail`, UID/GID `5000`) dan root Maildir:

```bash
sudo groupadd -g 5000 vmail
sudo useradd -g vmail -u 5000 -d /var/mail/vhosts -m -s /usr/sbin/nologin vmail
sudo mkdir -p /var/mail/vhosts/nusantara.id
sudo chown -R vmail:vmail /var/mail/vhosts
sudo chmod 0770 /var/mail/vhosts /var/mail/vhosts/nusantara.id
```


### Pelajaran 2: Konfigurasikan Peta Kotak Surat Virtual LDAP (`/etc/postfix/ldap-vmailbox.cf`)
Buat `/etc/postfix/ldap-vmailbox.cf` sehingga Postfix terikat sebagai `uid=svc-mail,ou=services,dc=nusantara,dc=id` dan hanya cocok dengan pengguna yang memiliki atribut `mail` **dan** milik `cn=mail,ou=groups,dc=nusantara,dc=id`:

```ini
server_host = ldap://ldap.nusantara.id
search_base = ou=users,dc=nusantara,dc=id
version = 3
bind = yes
bind_dn = uid=svc-mail,ou=services,dc=nusantara,dc=id
bind_pw = REPLACE_WITH_SVC_MAIL_PASSWORD
query_filter = (&(objectClass=inetOrgPerson)(mail=%s)(memberOf=cn=mail,ou=groups,dc=nusantara,dc=id))
result_attribute = uid
result_format = %s/Maildir/
```

> [!PENTING]
> Jika server OpenLDAP Anda menggunakan `posixGroup` (`memberUid`) dan bukan `groupOfNames` dengan overlay `memberOf`, sesuaikan `query_filter` atau terapkan keanggotaan grup di Dovecot `passdb`/`userdb` (M12) saat mencocokkan `(&(objectClass=inetOrgPerson)(mail=%s))` di sini. Selalu uji dengan `postmap -q`!

Kunci izin karena `bind_pw` dalam teks biasa:

```bash
sudo chown root:postfix /etc/postfix/ldap-vmailbox.cf
sudo chmod 0640 /etc/postfix/ldap-vmailbox.cf
```

Uji segera:

```bash
sudo postmap -q boaz@nusantara.id ldap:/etc/postfix/ldap-vmailbox.cf
# Expected output: boaz/Maildir/
sudo postmap -q budi@nusantara.id ldap:/etc/postfix/ldap-vmailbox.cf
# Expected output: budi/Maildir/
sudo postmap -q nonexistent@nusantara.id ldap:/etc/postfix/ldap-vmailbox.cf
# Expected: no output, exit code 1
```


### Pelajaran 3: Konfigurasikan `/etc/postfix/main.cf`
Terapkan pengaturan identitas inti, domain virtual, TLS, dan Dovecot SASL/LMTP:

```bash
sudo postconf -e "myhostname = int-mail.nusantara.id"
sudo postconf -e "mydomain = nusantara.id"
sudo postconf -e "myorigin = \$mydomain"
sudo postconf -e "mydestination = localhost"
sudo postconf -e "inet_interfaces = all"
sudo postconf -e "inet_protocols = ipv4"

# Virtual mailbox domain & LMTP delivery
sudo postconf -e "virtual_mailbox_domains = nusantara.id"
sudo postconf -e "virtual_mailbox_maps = ldap:/etc/postfix/ldap-vmailbox.cf"
sudo postconf -e "virtual_transport = lmtp:unix:private/dovecot-lmtp"

# TLS configuration using mail.pem
sudo postconf -e "smtpd_tls_cert_file = /etc/ssl/mail/mail.pem"
sudo postconf -e "smtpd_tls_key_file = /etc/ssl/mail/mail.pem"
sudo postconf -e "smtpd_tls_security_level = may"
sudo postconf -e "smtpd_tls_protocols = >=TLSv1.2"
sudo postconf -e "smtp_tls_security_level = may"

# Dovecot SASL & anti-relay restrictions
sudo postconf -e "smtpd_sasl_type = dovecot"
sudo postconf -e "smtpd_sasl_path = private/auth"
sudo postconf -e "smtpd_sasl_auth_enable = yes"
sudo postconf -e "smtpd_sasl_security_options = noanonymous"
sudo postconf -e "smtpd_recipient_restrictions = permit_sasl_authenticated, permit_mynetworks, reject_unauth_destination"
```


### Pelajaran 4: Aktifkan Pengiriman yang Diautentikasi (Port 587) di `/etc/postfix/master.cf`
Batalkan komentar atau tambahkan blok layanan `submission` di `/etc/postfix/master.cf`:

```text
submission inet n       -       y       -       -       smtpd
  -o syslog_name=postfix/submission
  -o smtpd_tls_security_level=encrypt
  -o smtpd_sasl_auth_enable=yes
  -o smtpd_tls_auth_only=yes
  -o smtpd_reject_unlisted_recipient=no
  -o smtpd_recipient_restrictions=permit_sasl_authenticated,reject
  -o milter_macro_daemon_name=ORIGINATING
```

Validasi dan mulai ulang:

```bash
sudo postfix check
sudo systemctl enable --now postfix
sudo systemctl restart postfix
```


---

## J. Verifikasi & Validasi

1. **Soket Pendengar:** Pastikan port 25 dan 587 terikat oleh `master`:
   ```bash
   ss -tlpn | grep -E ':25|:587'
   ```
2. **Audit Konfigurasi:**
   ```bash
   postconf -n
   ```
3. **Jabat Tangan STARTTLS di Port 587:**
   ```bash
   openssl s_client -connect int-mail.nusantara.id:587 -starttls smtp -servername int-mail.nusantara.id </dev/null
   ```
   Verifikasi `Verify return code: 0 (ok)` (jika CA dipercaya) dan `250 STARTTLS` / `250 AUTH PLAIN LOGIN` setelah peningkatan TLS.
4. **Uji Pengiriman & Pengiriman yang Diautentikasi (setelah M12 Dovecot SASL/LMTP berjalan):**
   ```bash
   swaks --to budi@nusantara.id --from boaz@nusantara.id \
     --server int-mail.nusantara.id --port 587 --tls \
     --auth PLAIN --auth-user boaz --auth-password 'USER_PASSWORD' \
     --header "Subject: LKS M11 Postfix Test" --body "Postfix -> Dovecot LMTP OK"
   ```
5. **Pemeriksaan Antrian & Log:**
   ```bash
   postqueue -p
   journalctl -u postfix -n 30 --no-pager
   ```

---

## K. Injeksi Kegagalan

Lakukan injeksi kesalahan terkontrol ini untuk mengamati bagaimana Postfix gagal dan mencatat kesalahan:

1. **Kesalahan 1 — Kredensial Pengikatan LDAP Rusak:**
   Ubah sementara `bind_pw` di `/etc/postfix/ldap-vmailbox.cf` menjadi `wrongpass`. Jalankan `postmap -q boaz@nusantara.id ldap:/etc/postfix/ldap-vmailbox.cf` dan periksa `journalctl -u postfix`. Perhatikan `dict_ldap_connect: Unable to bind to server ... Invalid credentials (49)`. Pulihkan `bind_pw`.
2. **Kesalahan 2 — Keterbacaan `mail.pem` Hilang/Kesalahan Jalur:**
   Setel `smtpd_tls_cert_file = /etc/ssl/mail/nonexistent.pem` dan muat ulang Postfix. Terhubung melalui `swaks --port 587 --tls`. Amati `warning: cannot get RSA certificate` dan `454 4.7.0 TLS not available due to local problem` pada port 587 (karena `smtpd_tls_security_level=encrypt` menolak fallback teks biasa). Pulihkan jalurnya.
3. **Kesalahan 3 — Domain Terdaftar di `mydestination` dan `virtual_mailbox_domains`:**
   Tambahkan `nusantara.id` ke `mydestination` dan muat ulang. Amati peringatan Postfix: `do not list domain nusantara.id in BOTH mydestination and virtual_mailbox_domains` dan pengiriman lokal gagal (`unknown user: "budi"`). Pulihkan `mydestination = localhost`.

---

## L. Pemecahan Masalah

### Metode Diagnostik Rekayasa 10 Langkah Terstruktur
1. **Tentukan Gejala:** Pengiriman ditolak, relai ditolak (`554 5.7.1`), kegagalan TLS (`454 4.7.0`), atau email macet di `deferred`.
2. **Periksa Status Layanan:** `systemctl status postfix` dan `postfix check`.
3. **Periksa Soket Mendengarkan:** `ss -tlpn | grep -E ':25|:587'`.
4. **Periksa Log:** `journalctl -u postfix -n 50 --no-pager` (atau `/var/log/mail.log` jika `rsyslog` diinstal).
5. **Periksa Antrean Surat:** `postqueue -p` (`mailq`) untuk alasan yang ditangguhkan.
6. **Verifikasi Nilai Efektif Konfigurasi:** `postconf -n` dan `postconf -M submission/inet`.
7. **Tabel Pencarian Uji:** `postmap -q boaz@nusantara.id ldap:/etc/postfix/ldap-vmailbox.cf`.
8. **Uji TLS Secara Mandiri:** `openssl s_client -connect int-mail.nusantara.id:587 -starttls smtp`.
9. **Uji Soket IPC:** Pastikan `/var/spool/postfix/private/auth` dan `private/dovecot-lmtp` ada dan merupakan `postfix:postfix` `0660`.
10. **Verifikasi DNS & Firewall:** `dig +short MX nusantara.id` dan `nft list ruleset` / `ufw status`.

### Mode Kegagalan Umum
| Pesan Kesalahan | Akar Penyebab | Resolusi |
| :--- | :--- | :--- |
| `554 5.7.1 <user@ext>: Relay access denied` | Klien tidak mengautentikasi pada port 587 atau `permit_sasl_authenticated` hilang | Gunakan port 587 dengan `--tls --auth`; periksa `smtpd_recipient_restrictions` |
| `warning: SASL: Connect to private/auth failed: No such file or directory` | Tempat perlindungan merpati belum dikonfigurasi atau jalur soket tidak cocok | Lengkapi pendengar M12 Dovecot `service auth` di `/var/spool/postfix/private/auth` |
| `status=deferred (connect to ...[private/dovecot-lmtp]: No such file)` | Pendengar LMTP Dovecot hilang | Lengkapi pendengar M12 Dovecot `service lmtp` |
| `User unknown in virtual mailbox table` | Penerima tidak tergabung dalam `ldap-vmailbox.cf` atau tidak tergabung dalam grup `mail` | Verifikasi keanggotaan grup `postmap -q` dan LDAP |

---

## M. Periksa Pengetahuan

1. *(Level 1 — Ingat)* Port TCP mana yang didedikasikan untuk Pengiriman Surat yang diautentikasi (MSA), dan mengapa port 25 tidak menerapkan `smtpd_tls_security_level = encrypt`?
2. *(Level 2 — Pemahaman)* Mengapa `nusantara.id` harus muncul di `virtual_mailbox_domains` dan **tidak pernah** di `mydestination` secara bersamaan?
3. *(Level 3 — Aplikasi)* Tulis perintah `postmap` yang tepat untuk memverifikasi apakah `budi@nusantara.id` memutuskan ke jalur Maildir melalui `/etc/postfix/ldap-vmailbox.cf`.
4. *(Level 4 — Analisis)* Klien terhubung ke port 587 dan segera menerima `454 4.7.0 TLS not available due to local problem`. Parameter Postfix dan izin file manakah yang pertama kali Anda periksa?
5. *(Level 5 — Sintesis)* Jelaskan rantai handoff lengkap ketika `boaz@nusantara.id` mengirim email ke `budi@nusantara.id` melalui port 587, memberi nama setiap daemon (`smtpd`, Dovecot `auth`, `cleanup`, `qmgr`, `lmtp`, Dovecot `lmtp`) dan mekanisme IPC terlibat.

---

## N. Tantangan Praktis

Konfigurasikan **pengguna grup non-`mail`** di OpenLDAP (atau uji dengan pengguna di luar `cn=mail,ou=groups,dc=nusantara,dc=id`) dan buktikan bahwa:
1. `postmap -q <non_mail_user>@nusantara.id ldap:/etc/postfix/ldap-vmailbox.cf` mengembalikan **kode keluar 1** (ditolak).
2. Upaya mengirim email **ke** pengguna tersebut melalui `swaks` ditolak selama `RCPT TO` dengan `550 5.1.1 User unknown in virtual mailbox table`.
3. Mengirim email dari `boaz@nusantara.id` ke `budi@nusantara.id` melalui port 587 dengan TLS + AUTH berhasil dan mengantri dengan rapi untuk Dovecot LMTP.

---

## O. Kriteria Penerimaan

- [ ] `postconf -n` menampilkan `virtual_mailbox_domains = nusantara.id`, `virtual_transport = lmtp:unix:private/dovecot-lmtp`, dan `smtpd_sasl_type = dovecot`.
- [ ] `postfix check` keluar dengan status `0` dan tidak ada peringatan.
- [ ] `ss -tlpn` mengonfirmasi Postfix mendengarkan di `:25` dan `:587`.
- [ ] `/etc/postfix/ldap-vmailbox.cf` memiliki mode `0640` (`root:postfix`) dan `postmap -q` menyelesaikan `boaz@nusantara.id` dan `budi@nusantara.id`.
- [ ] `openssl s_client -connect int-mail.nusantara.id:587 -starttls smtp` menyelesaikan jabat tangan TLSv1.2+ menggunakan `mail.pem`.
- [ ] Pengiriman terotentikasi `swaks` pada port 587 berhasil (diverifikasi end-to-end setelah M12 Dovecot SASL/LMTP aktif).

---

## P. Bacaan Lebih Lanjut

- **RFC 5321:** *Protokol Transfer Surat Sederhana (SMTP)* — [https://datatracker.ietf.org/doc/html/rfc5321](https://datatracker.ietf.org/doc/html/rfc5321)
- **RFC 6409:** *Pengiriman Pesan untuk Email (Port 587)* — [https://datatracker.ietf.org/doc/html/rfc6409](https://datatracker.ietf.org/doc/html/rfc6409)
- **RFC 3207:** *Ekstensi Layanan SMTP untuk SMTP Aman melalui Keamanan Lapisan Transportasi (STARTTLS)* — [https://datatracker.ietf.org/doc/html/rfc3207](https://datatracker.ietf.org/doc/html/rfc3207)
- **RFC 2033:** *Protokol Transfer Surat Lokal (LMTP)* — [https://datatracker.ietf.org/doc/html/rfc2033](https://datatracker.ietf.org/doc/html/rfc2033)
- **Dokumentasi Resmi Postfix:** `postconf(5)`, `master(5)`, `ldap_table(5)`, `VIRTUAL_README` — [https://www.postfix.org/documentation.html](https://www.postfix.org/documentation.html)
- **Halaman Manual Debian 12:** `man 5 postconf`, `man 8 master`, `man 1 postmap`, `man 1 postqueue`, `man 1 swaks`
