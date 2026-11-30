---
i18n:
  source: lks-2026/milestones/m12-dovecot-imap-ldap.md
  source_hash: 2e4017977c54
  status: translated
---

# Tonggak sejarah 12: IMAPS Dovecot, LDAP `passdb`/`userdb`, SASL & LMTP

- **Host Sasaran:** `int-mail.nusantara.id` (`vmbr3=INT`)
- **OS Lab Utama:** Debian 12 (Bookworm)
- **Domain:** `nusantara.id`
- **Pencapaian Prasyarat:** M11 (MTA Postfix dengan `vmail` UID/GID `5000` dan `/var/mail/vhosts/nusantara.id/`, OpenLDAP `dc=nusantara,dc=id`, `mail.pem`)

---

## A. Tujuan Pembelajaran

Pada akhir pencapaian ini, Anda akan menerapkan dan memverifikasi **Dovecot** di `int-mail.nusantara.id` untuk melayani **IMAPS (port 993)** terenkripsi, mengautentikasi pengguna terhadap **OpenLDAP**, mengelola penyimpanan virtual **Maildir** dengan identitas `vmail`, dan mengekspos soket UNIX **SASL** dan **LMTP** untuk Postfix. Secara khusus, Anda akan:

1. Konfigurasikan IMAPS Dovecot pada **port 993** dengan TLS wajib menggunakan `mail.pem`.
2. Menerapkan pencarian LDAP **`passdb`** dan **`userdb`** menggunakan `uid=svc-mail,ou=services,dc=nusantara,dc=id`, mengizinkan login dengan atribut `uid` (`boaz`, `budi`) atau `mail` (`boaz@nusantara.id`), sekaligus membatasi akses hanya untuk anggota grup `mail`.
3. Petakan semua pengguna virtual ke UID/GID `5000` (`vmail`) dan jalur Maildir `/var/mail/vhosts/%d/%n/Maildir`.
4. Ekspos `/var/spool/postfix/private/auth` (SASL) dan `/var/spool/postfix/private/dovecot-lmtp` (LMTP) sehingga Postfix (M11) menyelesaikan pengiriman terautentikasi end-to-end dan pengiriman lokal.
5. Validasi otentikasi, atribut pengguna, dan isi kotak surat menggunakan `doveadm`, `doveconf`, dan `openssl s_client`.

---

## B. Prasyarat & Konteks Lab

| Komponen | Keadaan yang Diharapkan | Verifikasi |
| :--- | :--- | :--- |
| **`vmail` Pengguna & Grup** | UID `5000`, GID `5000`, memiliki `/var/mail/vhosts/nusantara.id` di `int-mail` (`vmbr3=INT`) | `id vmail` |
| **MTA pasca-perbaikan (M11)** | Dikonfigurasi untuk `virtual_transport = lmtp:unix:private/dovecot-lmtp` dan `smtpd_sasl_path = private/auth` | `postconf -n \| grep -E 'virtual_transport\|sasl'` |
| **BukaLDAP** | `uid=svc-mail,ou=services,dc=nusantara,dc=id` dapat mencari `ou=users,dc=nusantara,dc=id`; `boaz` dan `budi` memiliki atribut `mail` (`boaz@nusantara.id`, `budi@nusantara.id`) dan termasuk dalam `cn=mail,ou=groups,dc=nusantara,dc=id` | `ldapsearch -x -H ldap://ldap.nusantara.id -D "uid=svc-mail,ou=services,dc=nusantara,dc=id" -W -b "ou=users,dc=nusantara,dc=id" "(uid=boaz)" mail memberOf` |
| **Sertifikat TLS** | `/etc/ssl/mail/mail.pem` hadir | `ls -l /etc/ssl/mail/mail.pem` |

---

## C. Konsep Inti & Dasar-Dasar Protokol

### Model Mental Progresif: Otentikasi vs. Penyimpanan vs. IPC
1. **Level 1 (Dua Pertanyaan Berbeda saat Login):** Ketika `boaz` terhubung ke port IMAPS 993, Dovecot harus menjawab dua pertanyaan terpisah: *Apakah kata sandi ini valid?* (`passdb`) dan *Di mana kotak surat pengguna ini berada di disk, dan di OS UID/GID mana saya harus membaca/menulisnya?* (`userdb`).
2. **Level 2 (Broker Auth Terpusat):** Postfix (port 587) juga perlu memverifikasi kata sandi `boaz` untuk SMTP AUTH, dan perlu mengirimkan pesan yang diterima ke Maildir `boaz`. Daripada menduplikasi logika pengikatan kata sandi LDAP di dalam Postfix, Dovecot memperlihatkan dua soket domain UNIX di dalam chroot Postfix (`/var/spool/postfix/private/auth` untuk SASL dan `private/dovecot-lmtp` untuk LMTP).
3. **Level 3 (Isolasi Sistem File dengan Hak Istimewa Terkecil):** Semua kotak surat virtual berada di bawah `/var/mail/vhosts/nusantara.id/` yang dimiliki oleh `vmail:vmail` (`5000:5000`). Meskipun proses master Dovecot dimulai sebagai `root`, masing-masing proses pekerja `imap` dan `lmtp` memberikan hak istimewa ke UID/GID `5000` sebelum menyentuh file email apa pun.

### 1. Pengorbanan Rekayasa: LDAP Auth (`auth-ldap.conf.ext`) vs. `/etc/passwd` Lokal (`auth-system.conf.ext`)
| Dimensi | Otentikasi Sistem Lokal (`/etc/passwd` + PAM) | OpenLDAP (`auth_bind = yes` — **Terpilih**) |
| :--- | :--- | :--- |
| **Sumber Identitas** | Per host `/etc/passwd` & `/etc/shadow` | Direktori `dc=nusantara,dc=id` terpusat |
| **Kontrol Akses** | Setiap pengguna lokal dengan shell/kata sandi | Dibatasi melalui LDAP `memberOf=cn=mail,ou=groups,...` |
| **Verifikasi Kata Sandi** | Pemeriksaan hash lokal | Dovecot mengikat kembali ke OpenLDAP sebagai DN pengguna (`auth_bind = yes`), sehingga hash kata sandi tidak pernah meninggalkan OpenLDAP |
| **Penskalaan** | Tidak berskala di beberapa server | Satu-satunya sumber kebenaran untuk email, webmail, dan layanan lainnya |

### 2. Pengorbanan Teknik: IMAPS (993) vs. IMAP+STARTTLS (143) vs. POP3 (110/995)
- **IMAPS (Port 993 — Terpilih):** TLS implisit dari byte nol (RFC 8314). Menghilangkan serangan downgrade teks biasa dan bekerja secara native dengan Roundcube (`ssl://int-mail.nusantara.id:993`). Menonaktifkan port 143 (`port = 0`) mengurangi permukaan serangan.
- **IMAP (Port 143):** Memulai teks biasa dan meningkatkan versi melalui `STARTTLS`. Tidak diperlukan ketika klien modern mendukung TLS implisit di 993.
- **POP3 (Port 110/995):** Protokol unduh dan hapus yang lama; tidak memiliki sinkronisasi folder sisi server yang diperlukan oleh webmail dan klien multi-perangkat.

### 3. Tempat Perlindungan Merpati `passdb` vs. `userdb` & Variabel Templat (`%u`, `%n`, `%d`)
- **`%u`:** Nama pengguna lengkap seperti yang diberikan (atau ditulis ulang oleh `passdb`/`userdb`), misalnya `boaz@nusantara.id`.
- **`%n`:** Bagian pengguna sebelum `@`, misalnya `boaz`.
- **`%d`:** Bagian domain setelah `@`, misalnya `nusantara.id`.

> [!PENTING]
> Jika pengguna masuk dengan `uid` (`boaz` — tidak ada `@nusantara.id`), `%d` kosong kecuali Anda menyetel `auth_default_realm = nusantara.id` **atau** petakan `mail=user` di `pass_attrs` / `user_attrs` sehingga Dovecot menormalkan nama pengguna menjadi `boaz@nusantara.id`! Melakukan **keduanya** menjamin `%d` selalu ditetapkan menjadi `nusantara.id` dan `%n` menjadi `boaz`.

---

## D. Arsitektur & Aliran Data

```mermaid
sequenceDiagram
    participant Client as MUA / Roundcube
    participant IMAP as Dovecot imap-login (:993 TLS)
    participant Auth as Dovecot auth
    participant LDAP as OpenLDAP (dc=nusantara,dc=id)
    participant Maildir as /var/mail/vhosts/nusantara.id/boaz/Maildir

    Client->>IMAP: TLS Handshake (mail.pem)
    Client->>IMAP: a1 LOGIN boaz <password>
    IMAP->>Auth: Verify credentials
    Auth->>LDAP: Bind as svc-mail, search (&(uid=boaz)(memberOf=cn=mail,...))
    LDAP-->>Auth: Return DN + mail=boaz@nusantara.id
    Auth->>LDAP: Re-bind as user DN with <password> (auth_bind=yes)
    LDAP-->>Auth: Bind Success
    Auth-->>IMAP: OK (user=boaz@nusantara.id, uid=5000, gid=5000)
    IMAP->>Maildir: Open INBOX as vmail (5000:5000)
    IMAP-->>Client: a1 OK Logged in
```


---

## E. Ketergantungan & Inventaris Paket

| Paket (Debian 12) | Tujuan | File Kunci / Biner |
| :--- | :--- | :--- |
| `dovecot-core` | Master Inti Dovecot, auth, LMTP, `doveadm` CLI | `/usr/sbin/dovecot`, `/usr/bin/doveadm`, `/usr/bin/doveconf` |
| `dovecot-imapd` | Daemon protokol IMAP/IMAPS (`imap-login`, `imap`) | `/etc/dovecot/conf.d/20-imap.conf` |
| `dovecot-lmtpd` | Daemon Protokol Transfer Surat Lokal untuk pengiriman Postfix | `/etc/dovecot/conf.d/20-lmtp.conf` |
| `dovecot-ldap` | Driver LDAP untuk `passdb` dan `userdb` | `/etc/dovecot/dovecot-ldap.conf.ext` |

---

## F. Tata Letak & Izin Sistem File

| Jalur | Pemilik : Grup | Modus | Tujuan |
| :--- | :--- | :--- | :--- |
| `/etc/dovecot/dovecot.conf` | `root:root` | `0644` | Titik masuk utama; termasuk `conf.d/*.conf` |
| `/etc/dovecot/conf.d/10-mail.conf` | `root:root` | `0644` | `mail_location`, `mail_uid`, `mail_gid`, `first_valid_uid` |
| `/etc/dovecot/conf.d/10-ssl.conf` | `root:root` | `0644` | `ssl = required`, `ssl_cert`, `ssl_key` (`mail.pem`) |
| `/etc/dovecot/conf.d/10-auth.conf` | `root:root` | `0644` | Mekanisme autentikasi, `auth_default_realm`, termasuk `auth-ldap.conf.ext` |
| `/etc/dovecot/conf.d/10-master.conf` | `root:root` | `0644` | Listener untuk `imaps` (993), `lmtp`, dan `auth` (Postfix SASL) |
| `/etc/dovecot/dovecot-ldap.conf.ext` | `root:dovecot` | `0640` | Kredensial pengikatan LDAP (`svc-mail`), `pass_filter`, `user_filter` |
| `/var/spool/postfix/private/auth` | `postfix:postfix` | `0660` | Soket SASL diekspos oleh Dovecot `auth` untuk Postfix `smtpd` |
| `/var/spool/postfix/private/dovecot-lmtp` | `postfix:postfix` | `0660` | Soket LMTP diekspos oleh Dovecot `lmtp` untuk Postfix `lmtp` |
| `/var/mail/vhosts/nusantara.id/{boaz,budi}/Maildir` | `vmail:vmail` | `0700` | Pohon Maildir pengguna dibuat secara otomatis pada pengiriman LMTP pertama atau login IMAP |

---

## G. Anatomi Komando

Suite `doveadm` adalah CLI administrasi terpadu Dovecot. Di bawah ini, sub-perintah `doveadm` dan `doveconf` dianalisis menggunakan **10 bagian Pedagogi Perintah (A–J)**.

### Perintah 1: `doveadm auth test` — Uji Otentikasi `passdb` Secara Langsung

#### A. Masalah & Motivasi
Saat Roundcube atau Thunderbird melaporkan `Login failed`, kesalahannya mungkin ada di TLS, Nginx, PHP-FPM, penguraian protokol IMAP, atau LDAP `passdb`. `doveadm auth test` melewati jaringan dan lapisan IMAP sepenuhnya, berbicara langsung dengan pekerja `auth` Dovecot melalui soket UNIX internalnya untuk memverifikasi ikatan `passdb` + LDAP.

#### B. Identitas Perintah
- **Biner:** `/usr/bin/doveadm` (paket `dovecot-core`)
- **Subperintah:** `auth test`
- **Peran:** Alat verifikasi kredensial `passdb` langsung.

#### C. Tata Bahasa Sintaks

```text
doveadm auth test [-x <auth_info>] <user> [<password>]
```


#### D. Penjelasan Token demi Token

```bash
sudo doveadm auth test boaz 'UserPassword'
```

| Tanda | Peran | Mekanisme / Arti |
| :--- | :--- | :--- |
| `sudo` | Pembungkus Hak Istimewa | Naik ke `root` untuk terhubung ke soket `/run/dovecot/auth-client` atau `doveadm` istimewa Dovecot. |
| `doveadm` | Biner | Memanggil `/usr/bin/doveadm`. |
| `auth test` | Sub-perintah | Latihan daemon `auth` Dovecot (pencarian `passdb` + pemeriksaan kredensial `auth_bind`). |
| `boaz` | Nama pengguna | Masukkan nama pengguna (`%n` = `boaz`; dengan `auth_default_realm = nusantara.id`, `%d` = `nusantara.id`). |
| `'UserPassword'` | Kata Sandi | Kata sandi Cleartext diuji terhadap pengikatan LDAP (tanda kutip tunggal untuk melindungi metakarakter shell seperti `!` atau `$`). |

#### E. Analisis Keputusan Rekayasa
- **Mengapa `doveadm auth test` sebelum `openssl s_client`?** Mengisolasi masalah LDAP `pass_filter` dan `dnpass` sebelum memperkenalkan framing protokol TLS atau IMAP. Jika `doveadm auth test` gagal, IMAPS dan Postfix SASL akan gagal.

#### F. Semantik I/O
- **stdin:** Meminta kata sandi secara interaktif jika dihilangkan pada baris perintah (lebih aman untuk menghindari paparan riwayat shell).
- **stdout:** Mencetak `passdb: boaz auth succeeded` + `extra fields: user=boaz@nusantara.id`.
- **stderr:** Mencetak `passdb: boaz auth failed` jika kata sandi buruk atau keanggotaan grup `mail` hilang.
- **Kode Keluar:** `0` = autentikasi berhasil; `67` (`EX_NOUSER` / kegagalan autentikasi) atau `75` (`EX_TEMPFAIL` jika LDAP tidak dapat dijangkau).

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
sudo doveadm auth test boaz 'BOAZ_PASSWORD'
sudo doveadm auth test budi@nusantara.id 'BUDI_PASSWORD'
```

Diharapkan: `passdb: boaz auth succeeded` dan `extra fields: user=boaz@nusantara.id` (membuktikan `pass_attrs = mail=user` menormalisasi `boaz` menjadi `boaz@nusantara.id`).

#### H. Variasi & Contoh Kontra
- **Permintaan Kata Sandi Interaktif:** `sudo doveadm auth test boaz` (menghilangkan kata sandi dari `ps` dan `~/.bash_history`).
- **Contoh tandingan (Menguji pengguna grup non-`mail`):** Bahkan dengan sandi LDAP yang tepat, `doveadm auth test` mengembalikan `auth failed` karena `pass_filter` memerlukan `(memberOf=cn=mail,ou=groups,dc=nusantara,dc=id)`.

#### I. Verifikasi & Pemecahan Masalah
- Jika gagal, aktifkan `auth_debug = yes` dan `auth_verbose = yes` sementara di `/etc/dovecot/conf.d/10-logging.conf`, muat ulang Dovecot, jalankan kembali `doveadm auth test`, dan baca `journalctl -u dovecot -n 30`.

#### J. Penemuan & Transfer
- `man 1 doveadm-auth`, `doveadm auth --help`.

---

### Perintah 2: `doveadm user` — Uji Resolusi `userdb`

#### A. Masalah & Motivasi
Meskipun `passdb` berhasil, pengiriman email melalui LMTP (yang tidak diautentikasi dengan kata sandi!) dan pembukaan folder IMAP bergantung pada `userdb` yang mengembalikan lokasi `uid`, `gid`, `home`, dan `mail` yang tepat. `doveadm user` menguji `userdb` secara terpisah.

#### B. Identitas Perintah
- **Biner:** `/usr/bin/doveadm`
- **Subperintah:** `user`
- **Peran:** Kueri `userdb` Dovecot (`user_filter` dan `user_attrs` di `dovecot-ldap.conf.ext`).

#### C. Tata Bahasa Sintaks

```text
doveadm user [-f <field>] [-u] <user-mask>
```


#### D. Penjelasan Token demi Token

```bash
sudo doveadm user boaz
```

| Tanda | Peran | Mekanisme / Arti |
| :--- | :--- | :--- |
| `sudo` | Pembungkus Hak Istimewa | Terhubung ke soket Dovecot `auth-userdb`. |
| `doveadm user` | Sub-perintah | Kueri `userdb` tanpa melakukan verifikasi kata sandi. |
| `boaz` | Masker Pengguna | Kunci pencarian diteruskan ke `user_filter`. |

#### E. Analisis Keputusan Rekayasa
- **Mengapa menguji `doveadm user` secara terpisah dari `doveadm auth test`?** Postfix LMTP hanya memanggil `userdb` (bukan `passdb`) saat mengirimkan email masuk ke `budi@nusantara.id`. Jika `user_filter` atau `user_attrs` rusak, `auth test` dapat lolos sementara pengiriman LMTP gagal dengan `User doesn't exist`.

#### F. Semantik I/O
- **stdin:** Tidak dibaca.
- **stdout:** Baris nilai kunci: `field`, `uid 5000`, `gid 5000`, `home /var/mail/vhosts/nusantara.id/boaz`, `mail maildir:/var/mail/vhosts/nusantara.id/boaz/Maildir`.
- **stderr:** `userdb lookup: user boaz doesn't exist` jika tidak ditemukan.
- **Kode Keluar:** `0` = pengguna ditemukan; `67` = pengguna tidak ditemukan.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
sudo doveadm user boaz
```

Konfirmasikan `home` adalah `/var/mail/vhosts/nusantara.id/boaz` (dengan **tidak** garis miring ganda `//`!).

#### H. Variasi & Contoh Kontra
- **Kueri Bidang Tunggal:** `sudo doveadm user -f mail boaz` hanya mencetak `maildir:/var/mail/vhosts/nusantara.id/boaz/Maildir`.
- **Contoh balasan (bug garis miring ganda):** Melihat `/var/mail/vhosts//boaz` berarti `%d` diperluas ke string kosong karena `auth_default_realm` atau `mail=user` tidak ada.

#### I. Verifikasi & Pemecahan Masalah
- Bandingkan keluaran `doveadm user boaz` dengan `doveadm user boaz@nusantara.id`—keduanya harus menyelesaikan jalur `home` dan `mail` yang sama persis.

#### J. Penemuan & Transfer
-`man 1 doveadm-user`.

---

### Perintah 3: `doveadm mailbox list` — Periksa Kotak Surat Virtual dengan Aman

#### A. Masalah & Motivasi
Memeriksa folder Maildir secara langsung dengan `ls` tidak menunjukkan status folder berlangganan Dovecot atau memverifikasi bahwa Dovecot dapat membuka kotak surat sebagai `vmail` (`5000:5000`). `doveadm mailbox list` menanyakan mesin penyimpanan email Dovecot secara langsung.

#### B. Identitas Perintah
- **Biner:** `/usr/bin/doveadm`
- **Subperintah:** `mailbox list`
- **Peran:** Menghitung folder IMAP di kotak surat pengguna virtual.

#### C. Tata Bahasa Sintaks

```text
doveadm mailbox list -u <user> [<mailbox-mask>]
```


#### D. Penjelasan Token demi Token

```bash
sudo doveadm mailbox list -u boaz@nusantara.id
```

| Tanda | Peran | Mekanisme / Arti |
| :--- | :--- | :--- |
| `sudo` | Pembungkus Hak Istimewa | Memungkinkan `doveadm` untuk melepaskan hak istimewa ke `vmail` (`5000`) dan mengakses `/var/mail/vhosts/...`. |
| `doveadm mailbox list` | Sub-perintah | Mencantumkan semua folder di namespace Maildir pengguna. |
| `-u boaz@nusantara.id` | Sasaran Pengguna | Menentukan kotak surat pengguna virtual mana yang akan dibuka. |

#### E. Analisis Keputusan Rekayasa
- **`doveadm mailbox list` vs. `ls -la /var/mail/vhosts/...`:** `doveadm` menggunakan logika `mail_uid`/`mail_gid` dan `mail_location` dari Dovecot, yang membuktikan izin penyimpanan end-to-end dan kesehatan indeks, bukan hanya keberadaan direktori mentah.

#### F. Semantik I/O
- **stdout:** Satu nama folder per baris (`INBOX`, `Sent`, `Trash`, `Projects`, dll.).
- **stderr:** Izin atau kesalahan jalur jika `vmail` tidak memiliki kepemilikan.
- **Kode Keluar:** `0` = sukses; bukan nol pada pengguna yang tidak dikenal atau kesalahan I/O penyimpanan.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
sudo doveadm mailbox list -u budi@nusantara.id
```

Juga berguna bersama `doveconf -n` (yang mengaudit konfigurasi non-default aktif) dan `openssl s_client -connect int-mail.nusantara.id:993 -servername int-mail.nusantara.id -crlf` (yang menguji IMAPS TLS implisit dengan akhiran baris `\r\n`).

#### H. Variasi & Contoh Kontra
- **Ambil Header Pesan:** `sudo doveadm fetch -u budi@nusantara.id "hdr.subject text" mailbox INBOX ALL` memeriksa pesan yang dikirim tanpa klien GUI.
- **Contoh tandingan (Menghilangkan `-u`):** Tanpa `-u`, `doveadm` mencari pengguna shell saat ini (`root`), yang tidak ada dalam LDAP dan gagal.

#### I. Verifikasi & Pemecahan Masalah
- Jika `doveadm mailbox list` melaporkan `mkdir(/var/mail/vhosts/...) failed: Permission denied`, centang `ls -ld /var/mail/vhosts/nusantara.id` (`vmail:vmail`).

#### J. Penemuan & Transfer
- `man 1 doveadm-mailbox`, `man 1 doveadm-fetch`, `man 1 doveconf`.

---

## H. Anatomi Konfigurasi

Dovecot membagi konfigurasi menjadi `/etc/dovecot/dovecot.conf`, `/etc/dovecot/conf.d/10-*.conf`, dan `/etc/dovecot/dovecot-ldap.conf.ext`.

### 1. Tata Bahasa Tingkat Karakter
| Karakter / Token | Peran Sintaks | Perilaku & Kesalahan Umum |
| :--- | :--- | :--- |
| `{` dan `}` | Pembatas Blok | Cakupan konfigurasi bersarang grup (`service auth { unix_listener ... { ... } }`). Pembukaan `{` harus diawali dengan spasi; setiap `{` harus memiliki `}` yang cocok. |
| `=` | Operator Penugasan | Menetapkan nilai (`mail_uid = 5000`). Dalam `dovecot-ldap.conf.ext` `user_attrs`, **`=` terkemuka** (`=uid=5000`) berarti *penugasan literal statis* daripada membaca atribut LDAP, sedangkan `mail=user` memetakan atribut LDAP `mail` ke bidang `user` Dovecot! |
| `<` | Penyertaan Konten File | `ssl_cert = </etc/ssl/mail/mail.pem` memberitahu Dovecot untuk **membaca konten file**. Menghilangkan `<` membuat Dovecot mencoba mengurai string literal `"/etc/ssl/mail/mail.pem"` sebagai sertifikat PEM dan crash! |
| `!include` / `!include_try` | Penyertaan File | `!include conf.d/*.conf` memuat file yang cocok sebaris; `!include_try` mengabaikan file yang hilang. |
| `#` | Pembatas Komentar | Komentari sisa barisnya (`#!include auth-system.conf.ext`). |
| `%u`, `%n`, `%d` | Variabel Templat | Diperluas saat runtime dari nama pengguna login (`%u` = lengkap, `%n` = bagian lokal, `%d` = domain). |
| `,` | Pemisah Daftar Atribut | Memisahkan pemetaan atribut di `user_attrs` (`=home=...,=uid=5000,=gid=5000,mail=user`). |

### 2. Tingkat Semantik: Siklus Hidup Parser, Cakupan, Prioritas & Muat Ulang
1. **Urutan Penggabungan Leksikografis:** `/etc/dovecot/dovecot.conf` menjalankan `!include conf.d/*.conf` dalam **urutan leksikografis** (`10-auth.conf`, `10-mail.conf`, `10-master.conf`, `10-ssl.conf`, `20-imap.conf`, `20-lmtp.conf`, ...). Tugas selanjutnya akan menggantikan tugas sebelumnya.
2. **Protokol/Cakupan Layanan:** Pengaturan di dalam `protocol imap { ... }` atau `service lmtp { ... }` menggantikan pengaturan global untuk daemon tersebut saja.
3. **Validasi:** `sudo doveconf -n >/dev/null` mengurai seluruh pohon gabungan dan keluar dari angka bukan nol jika terjadi kesalahan sintaksis atau file `<` hilang.
4. **Muat Ulang vs. Mulai Ulang:**
   - `systemctl reload dovecot` memuat ulang pengaturan untuk koneksi baru.
   - Memodifikasi pendengar soket di `10-master.conf` (port, jalur soket UNIX, `mode`/`user`/`group`) memerlukan `systemctl restart dovecot`.
5. **Keamanan:** `/etc/dovecot/dovecot-ldap.conf.ext` memuat `dnpass` dalam teks biasa dan **harus** berupa `0640 root:dovecot`.

### 3. Petunjuk Konfigurasi Kunci
| Berkas | Petunjuk | Nilai Lab | Tujuan |
| :--- | :--- | :--- | :--- |
| `10-mail.conf` | `mail_location` | `maildir:/var/mail/vhosts/%d/%n/Maildir` | Format penyimpanan dan templat jalur |
| `10-mail.conf` | `mail_uid` / `mail_gid` | `5000` / `5000` | OS UID/GID (`vmail`) digunakan untuk semua I/O kotak surat |
| `10-mail.conf` | `first_valid_uid` | `5000` | Memungkinkan Dovecot menjalankan proses email sebagai UID 5000 |
| `10-ssl.conf` | `ssl` | `required` | Menolak koneksi IMAP teks biasa |
| `10-ssl.conf` | `ssl_cert` / `ssl_key` | `</etc/ssl/mail/mail.pem` | Sertifikat server dan kunci pribadi |
| `10-auth.conf` | `auth_mechanisms` | `plain login` | Mekanisme SASL (aman karena TLS diperlukan) |
| `10-auth.conf` | `auth_default_realm` | `nusantara.id` | Menambahkan `@nusantara.id` ketika pengguna masuk sebagai `boaz` |
| `dovecot-ldap.conf.ext` | `auth_bind` | `yes` | Dovecot mengikat LDAP sebagai pengguna untuk memverifikasi kata sandi |
| `dovecot-ldap.conf.ext` | `pass_filter` | `(&(objectClass=inetOrgPerson)(|(uid=%n)(mail=%u))(memberOf=cn=mail,ou=groups,dc=nusantara,dc=id))` | Memungkinkan login `uid` atau `mail`, terbatas pada grup `mail` |

##### Bedah Rekayasa Direktif Demi Direktif (Stack Dovecot)

1. **`mail_location = maildir:/var/mail/vhosts/%d/%n/Maildir`**
   - **Apa yang dikontrol:** Menetapkan format mesin penyimpanan dan templat jalur untuk mailbox virtual.
   - **Mekanika format:** `maildir:` membuat struktur direktori yang sesuai dengan standar RFC yang berisi subdirektori `cur/`, `new/`, dan `tmp/`. Berbeda dengan file monolitik `mbox` warisan di mana pembacaan/penulisan bersamaan berisiko merusak file dan mengalami perebutan kunci (lock contention), Maildir menyimpan setiap pesan sebagai file independen yang tidak dapat diubah (immutable).
   - **Parameter templat:** `%d` diperluas secara dinamis ke domain (`nusantara.id`) dan `%n` diperluas ke nama pengguna lokal (`boaz`).

2. **`mail_uid = 5000` & `mail_gid = 5000` & `first_valid_uid = 5000`**
   - **Apa yang dikontrol:** Menegakkan identitas pengguna dan grup OS statis untuk pembuatan file kotak surat virtual.
   - **Mekanisme keamanan:** Memetakan semua I/O penyimpanan surat virtual ke akun sistem tanpa hak istimewa `vmail:vmail` (UID/GID 5000).
   - **Ambang batas keamanan:** Dovecot menolak untuk menjalankan operasi penyimpanan surat di bawah UID sistem yang lebih rendah dari `first_valid_uid` (default `1000`), mencegah proses email yang disusupi menulis ke file sistem penting.

3. **`ssl = required` & `ssl_cert = </etc/ssl/mail/mail.pem`**
   - **Apa yang dikontrol:** Penegakan TLS wajib dan pemuatan sertifikat.
   - **Perangkap Operator `<`:** Dovecot membedakan antara string PEM inline dan jalur sistem file menggunakan awalan `<`. Jika tanda `<` tidak sengaja dihilangkan (`ssl_cert = /etc/ssl/...`), Dovecot mencoba menguraikan string jalur itu sendiri sebagai data ASN.1 yang dikodekan base64 dan mengalami crash dengan pesan `Can't parse certificate`.

4. **`auth_bind = yes` (dalam `dovecot-ldap.conf.ext`)**
   - **Apa yang dikontrol:** Strategi autentikasi direct bind terhadap OpenLDAP.
   - **Keuntungan operasional:** Dovecot mengautentikasi pengguna dengan mencoba simple bind langsung (`ldap_bind`) menggunakan DN yang ditemukan oleh `pass_filter` dan kata sandi yang diberikan oleh klien. OpenLDAP memverifikasi kata sandi terhadap salted hash (`{SSHA}`) secara internal. Dovecot tidak pernah memerlukan izin baca administratif untuk melihat hash kata sandi pengguna.

5. **`pass_filter` & `user_attrs`**
   - **Gerbang Keanggotaan Grup:** Filter LDAP `(&(objectClass=inetOrgPerson)(|(uid=%n)(mail=%u))(memberOf=cn=mail,ou=groups,dc=nusantara,dc=id))` memastikan hanya pengguna yang ditugaskan ke grup `mail` yang dapat diautentikasi.
   - **Pemetaan Literal:** Pada `user_attrs`, tanda awal `=` (`=home=/var/mail/vhosts/%d/%n`) menetapkan jalur statis tanpa perlu menanyakan atribut LDAP.

6. **Listener Domain UNIX `service auth` & `service lmtp`**
   - **Apa yang dikontrol:** Soket komunikasi antar-proses lokal (IPC) untuk Postfix.
   - **Integrasi SASL Postfix:** `unix_listener /var/spool/postfix/private/auth { mode = 0660; user = postfix; group = postfix; }` menyediakan autentikasi pengiriman SMTP.
   - **Pengiriman LMTP Postfix:** `unix_listener /var/spool/postfix/private/dovecot-lmtp { mode = 0600; user = postfix; group = postfix; }` menerima surat langsung dari antrean pengiriman virtual Postfix.

---

#### Variasi Bermakna & Pemecahan Masalah

- **Menonaktifkan Autentikasi Sistem:** Pastikan `!include auth-system.conf.ext` dikomentari di `10-auth.conf`; jika tidak, Dovecot akan kembali ke PAM dan gagal saat pengguna virtual LDAP mencoba melakukan autentikasi.
- **Memvalidasi Konfigurasi Gabungan:** Selalu periksa konfigurasi efektif Dovecot dengan `doveconf -n` (menampilkan pengaturan non-default) atau `doveconf -a` (menampilkan semua pengaturan).

| Pola Kesalahan Konfigurasi | Jenis Kegagalan | Error / Gejala Diagnostik yang Teramati | Akar Masalah & Perbaikan Tepat |
| :--- | :--- | :--- | :--- |
| Menghilangkan tanda `<` pada `ssl_cert` | Daemon Crash | `dovecot: fatal: Can't parse certificate: ...` | Operator pembaca file `<` dihilangkan. Perbaikan: Tuliskan `ssl_cert = </etc/ssl/mail/mail.pem`. |
| `auth-system.conf.ext` tetap aktif | Error Fallback PAM | `dovecot: auth: passwd-file(boaz): unknown user` | Dovecot mencoba auth PAM/sistem untuk pengguna virtual. Perbaikan: Beri komentar `#!include auth-system.conf.ext` di `10-auth.conf`. |
| `first_valid_uid` lebih tinggi dari `5000` | Penghentian Izin | `Mail access for user boaz denied: user UID 5000 is lower than first_valid_uid 10000` | Ambang keamanan UID memblokir pembuatan kotak surat. Perbaikan: Setel `first_valid_uid = 5000` di `10-mail.conf`. |
| Kehilangan izin pada `/var/mail/vhosts` | Pengabaian Pengiriman LMTP | Log Postfix: `status=deferred (temporary failure. Command output: lmtp(...): Maildir ... Permission denied)` | Direktori dimiliki oleh root alih-alih vmail. Perbaikan: `chown -R vmail:vmail /var/mail/vhosts && chmod 770 /var/mail/vhosts`. |

---

## I. Implementasi Terpandu

### Pelajaran 1: Instal Paket Dovecot

```bash
sudo apt-get update
sudo apt-get install -y dovecot-core dovecot-imapd dovecot-lmtpd dovecot-ldap
```


### Pelajaran 2: Konfigurasi Pemetaan Maildir & `vmail` (`/etc/dovecot/conf.d/10-mail.conf`)
Sunting `/etc/dovecot/conf.d/10-mail.conf`:

```ini
mail_location = maildir:/var/mail/vhosts/%d/%n/Maildir
mail_uid = 5000
mail_gid = 5000
first_valid_uid = 5000
namespace inbox {
  inbox = yes
}
```


### Pelajaran 3: Konfigurasikan TLS dengan `mail.pem` (`/etc/dovecot/conf.d/10-ssl.conf`)
Sunting `/etc/dovecot/conf.d/10-ssl.conf`:

```ini
ssl = required
ssl_cert = </etc/ssl/mail/mail.pem
ssl_key = </etc/ssl/mail/mail.pem
ssl_min_protocol = TLSv1.2
```


### Pelajaran 4: Konfigurasikan LDAP `passdb` & `userdb`
1. Di `/etc/dovecot/conf.d/10-auth.conf`:
   ``` ini
   disable_plaintext_auth = yes
   auth_mechanisms = plain login
   auth_default_realm = nusantara.id
   #!sertakan auth-system.conf.ext
   !include auth-ldap.conf.ext
   ```
   *(Komentar `auth-system.conf.ext` sehingga pengguna `/etc/passwd` lokal tidak dapat mengautentikasi.)*

2. Verifikasi titik `/etc/dovecot/conf.d/auth-ldap.conf.ext` baik `passdb` maupun `userdb` ke `/etc/dovecot/dovecot-ldap.conf.ext`:
   ``` ini
   passdb {
     driver = ldap
     args = /etc/dovecot/dovecot-ldap.conf.ext
   }
   userdb {
     driver = ldap
     args = /etc/dovecot/dovecot-ldap.conf.ext
   }
   ```

3. Konfigurasikan `/etc/dovecot/dovecot-ldap.conf.ext`:
   ``` ini
   uris = ldap://ldap.nusantara.id
   dn = uid=svc-mail,ou=services,dc=nusantara,dc=id
   dnpass = REPLACE_WITH_SVC_MAIL_PASSWORD
   tls = no
   auth_bind = yes
   ldap_version = 3
   base = ou=users,dc=nusantara,dc=id
   scope = subtree

   # Izinkan login melalui uid (boaz) atau mail (boaz@nusantara.id), terbatas pada grup email
   pass_filter = (&(objectClass=inetOrgPerson)(|(uid=%n)(mail=%u))(memberOf=cn=mail,ou=groups,dc=nusantara,dc=id))
   pass_attrs = mail=user

   user_filter = (&(objectClass=inetOrgPerson)(|(uid=%n)(mail=%u))(memberOf=cn=mail,ou=groups,dc=nusantara,dc=id))
   user_attrs = =home=/var/mail/vhosts/%d/%n,=mail=maildir:/var/mail/vhosts/%d/%n/Maildir,=uid=5000,=gid=5000,mail=user
   ```
   Izin aman:
   ```bash
   sudo chown root:dovecot /etc/dovecot/dovecot-ldap.conf.ext
   sudo chmod 0640 /etc/dovecot/dovecot-ldap.conf.ext
   ```

### Pelajaran 5: Ekspos IMAPS (993), Postfix SASL, dan LMTP (`/etc/dovecot/conf.d/10-master.conf`)
Perbarui `/etc/dovecot/conf.d/10-master.conf`:

```ini
service imap-login {
  inet_listener imap {
    port = 0
  }
  inet_listener imaps {
    port = 993
    ssl = yes
  }
}

service lmtp {
  unix_listener /var/spool/postfix/private/dovecot-lmtp {
    mode = 0660
    user = postfix
    group = postfix
  }
}

service auth {
  unix_listener /var/spool/postfix/private/auth {
    mode = 0660
    user = postfix
    group = postfix
  }
  user = dovecot
}
```

*(Mengatur `port = 0` di `inet_listener imap` menonaktifkan port 143 yang tidak terenkripsi sehingga hanya IMAPS 993 yang diekspos secara eksternal. Jika Roundcube di M13 terhubung secara lokal melalui `ssl://int-mail.nusantara.id:993`, port 993 saja sudah cukup.)*

Aktifkan dan mulai ulang Dovecot:

```bash
sudo doveconf -n >/dev/null
sudo systemctl enable --now dovecot
sudo systemctl restart dovecot
```


---

## J. Verifikasi & Validasi

1. **Soket Pendengaran & Soket UNIX:**
   ```bash
   ss -tlpn | grep 993
   ls -l /var/spool/postfix/private/auth /var/spool/postfix/private/dovecot-lmtp
   ```
   Konfirmasikan kedua soket ada dan dimiliki oleh `postfix:postfix` dengan mode `srw-rw----` (`0660`).

2. **Tes Auth & UserDB `doveadm`:**
   ```bash
   sudo doveadm auth test boaz 'BOAZ_PASSWORD'
   sudo doveadm auth test budi@nusantara.id 'BUDI_PASSWORD'
   sudo doveadm user boaz
   ```
   Konfirmasikan `passdb` mengembalikan `auth succeeded` dan `userdb` menunjukkan `uid 5000`, `gid 5000`, `home /var/mail/vhosts/nusantara.id/boaz`.

3. **IMAPS TLS & Tes Masuk:**
   ```bash
   openssl s_client -connect int-mail.nusantara.id:993 -servername int-mail.nusantara.id -crlf
   ```
   Pada prompt `* OK ... Dovecot ready.`, ketik:
   ```text
   a1 LOGIN boaz BOAZ_PASSWORD
   a2 DAFTAR "" "*"
   a3 KELUAR
   ```

4. **Tes Postfix End-to-End + Pengiriman Dovecot:**
   Kirim pesan dengan `swaks` (dari M11) dari `boaz@nusantara.id` ke `budi@nusantara.id`, lalu verifikasi pengiriman di Maildir `budi`:
   ```bash
   sudo doveadm mailbox list -u budi@nusantara.id
   sudo ls -la /var/mail/vhosts/nusantara.id/budi/Maildir/new/
   ```

---

## K. Injeksi Kegagalan

1. **Kesalahan 1 — `<` tidak ada di `ssl_cert`:**
   Ubah `ssl_cert = </etc/ssl/mail/mail.pem` menjadi `ssl_cert = /etc/ssl/mail/mail.pem` dan mulai ulang Dovecot. Amati kesalahan `doveconf` / `journalctl -u dovecot`: `ssl_cert: Can't open file ...` atau kesalahan penguraian PEM tidak valid. Pulihkan `<`.
2. **Kesalahan 2 — Kepemilikan Soket Salah pada `private/auth`:**
   Ubah `user = root` / `mode = 0600` di `unix_listener /var/spool/postfix/private/auth` dan mulai ulang Dovecot. Jalankan `swaks` pada port 587; amati Postfix `warning: SASL: Connect to private/auth failed: Permission denied`. Pulihkan `postfix:postfix` `0660`.
3. **Kesalahan 3 — Pengguna di Luar Grup `mail`:**
   Uji `doveadm auth test <non_mail_user> <password>` dan konfirmasikan `auth failed` bahkan dengan kata sandi LDAP yang valid, membuktikan bahwa pembatasan grup berhasil.

---

## L. Pemecahan Masalah

### Metode Diagnostik Rekayasa 10 Langkah Terstruktur
1. **Tentukan Gejala:** Koneksi IMAPS ditolak, kegagalan autentikasi, jalur Maildir salah, atau kesalahan SASL/LMTP Postfix.
2. **Periksa Status Layanan:** `systemctl status dovecot`.
3. **Validasi Sintaks:** `doveconf -n`.
4. **Periksa Soket:** `ss -tlpn | grep 993` dan `ls -l /var/spool/postfix/private/`.
5. **Periksa Log:** `journalctl -u dovecot -n 50 --no-pager` (aktifkan `auth_debug = yes` dan `auth_verbose = yes` untuk sementara di `10-logging.conf` untuk penelusuran filter LDAP).
6. **Uji `passdb` Secara Langsung:** `doveadm auth test <user> <pass>`.
7. **Uji `userdb` Secara Langsung:** `doveadm user <user>`.
8. **Uji LDAP Secara Langsung:** `ldapsearch` dengan kredensial `pass_filter` dan `svc-mail` yang tepat.
9. **Periksa Izin Maildir:** `ls -ld /var/mail/vhosts/nusantara.id/*` (harus `vmail:vmail`).
10. **Verifikasi TLS:** `openssl s_client -connect int-mail.nusantara.id:993`.

### Mode Kegagalan Umum
| Kesalahan | Akar Penyebab | Resolusi |
| :--- | :--- | :--- |
| `mail_location` memutuskan menjadi `/var/mail/vhosts//boaz/Maildir` (domain hilang) | Pengguna masuk sebagai `boaz` tanpa `auth_default_realm = nusantara.id` atau `mail=user` | Atur `auth_default_realm = nusantara.id` dan `mail=user` di attrs LDAP |
| `mkdir(/var/mail/vhosts/...) failed: Permission denied` | `/var/mail/vhosts` tidak dimiliki oleh `vmail:vmail` (5000:5000) | `chown -R vmail:vmail /var/mail/vhosts` |
| `auth: Error: ldap: Connection failed` | `uris` atau `dnpass` salah di `dovecot-ldap.conf.ext` | Uji `ldapwhoami` dengan kredensial `svc-mail` |

---

## M. Periksa Pengetahuan

1. *(Level 1 — Recall)* Apa perbedaan antara `passdb` dan `userdb` di Dovecot?
2. *(Level 2 — Pemahaman)* Mengapa `ssl_cert = </etc/ssl/mail/mail.pem` memerlukan karakter `<` dalam konfigurasi Dovecot?
3. *(Level 3 — Aplikasi)* Tulis perintah `doveadm` untuk memverifikasi resolusi `userdb` untuk `budi` dan mengonfirmasi jalur UID, GID, dan Maildir yang telah diselesaikan.
4. *(Level 4 — Analisis)* `boaz` dapat mengautentikasi melalui `doveadm auth test boaz`, tetapi Maildirnya dibuat di `/var/mail/vhosts//boaz/Maildir`, bukan `/var/mail/vhosts/nusantara.id/boaz/Maildir`. Apa yang menyebabkan variabel `%d` kosong dan bagaimana cara memperbaikinya?
5. *(Level 5 — Sintesis)* Jelaskan mengapa Dovecot membuat `/var/spool/postfix/private/auth` dan `/var/spool/postfix/private/dovecot-lmtp` dengan `user = postfix` dan `mode = 0660` meskipun daemon Dovecot sendiri dijalankan sebagai `dovecot`/`root`.

---

## N. Tantangan Praktis

Aktifkan `mail_debug = yes` untuk sementara, lalu:
1. Buat folder IMAP baru `Projects` untuk `boaz@nusantara.id` menggunakan `doveadm mailbox create -u boaz@nusantara.id Projects` (atau melalui IMAP `openssl s_client` `CREATE Projects`).
2. Kirim email dari `budi@nusantara.id` ke `boaz@nusantara.id` menggunakan `swaks` pada port 587.
3. Verifikasi pesan muncul di `INBOX` menggunakan `doveadm fetch -u boaz@nusantara.id "hdr.subject text" mailbox INBOX ALL`.
4. Nonaktifkan `mail_debug` setelah selesai.

---

## O. Kriteria Penerimaan

- [ ] `ss -tlpn` menunjukkan Dovecot mendengarkan pada port `993` (IMAPS).
- [ ] `/var/spool/postfix/private/auth` dan `/var/spool/postfix/private/dovecot-lmtp` ada dengan `postfix:postfix` `0660`.
- [ ] `doveadm auth test` berhasil untuk `boaz` dan `budi` (format `uid` dan `mail`) dan gagal untuk pengguna di luar grup `mail`.
- [ ] `doveadm user boaz` mengembalikan `uid=5000`, `gid=5000`, dan `mail=maildir:/var/mail/vhosts/nusantara.id/boaz/Maildir`.
- [ ] `openssl s_client -connect int-mail.nusantara.id:993` menegosiasikan TLSv1.2+ dengan `mail.pem` dan menerima `a1 LOGIN boaz <password>`.
- [ ] `swaks` (M11) mengirimkan email ke `/var/mail/vhosts/nusantara.id/budi/Maildir/new/` melalui Dovecot LMTP.

---

## P. Bacaan Lebih Lanjut

- **RFC 9051:** *Protokol Akses Pesan Internet (IMAP) - Versi 4rev2* — [https://datatracker.ietf.org/doc/html/rfc9051](https://datatracker.ietf.org/doc/html/rfc9051)
- **RFC 8314:** *Cleartext Dianggap Usang: Penggunaan TLS untuk Pengiriman dan Akses Email* — [https://datatracker.ietf.org/doc/html/rfc8314](https://datatracker.ietf.org/doc/html/rfc8314)
- **Dokumentasi Resmi Dovecot:** *Otentikasi LDAP, Pengguna Virtual, SASL & LMTP Postfix* — [https://doc.dovecot.org/](https://doc.dovecot.org/)
- **Halaman Manual Debian 12:** `man 1 doveadm`, `man 1 doveconf`, `man 1 doveadm-auth`, `man 1 doveadm-user`
