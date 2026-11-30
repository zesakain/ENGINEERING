---
i18n:
  source: lks-2026/milestones/m13-roundcube-webmail.md
  source_hash: a00e56011025
  status: translated
---

# Milestone 13: Roundcube Webmail dengan Nginx, PHP-FPM & TLS

- **Host Sasaran:** `int-mail.nusantara.id` (`vmbr3=INT`)
- **OS Lab Utama:** Debian 12 (Bookworm)
- **URL:** `https://int-mail.nusantara.id`
- **Pencapaian Prasyarat:** M11 (Port Pengiriman SMTP Postfix 587), M12 (Port IMAPS Dovecot 993 + autentikasi LDAP untuk `boaz` dan `budi`), TLS `mail.pem`

---

## A. Tujuan Pembelajaran

Pada akhir pencapaian ini, Anda akan menerapkan **Roundcube Webmail** di `int-mail.nusantara.id` di belakang **Nginx + PHP-FPM** dengan **HTTPS (`mail.pem`)**, menghubungkan dengan aman ke **Dovecot IMAPS** dan **Postfix Submission** lokal. Secara khusus, Anda akan:

1. Memahami pemisahan arsitektur antara klien webmail (Roundcube), database metadatanya (MariaDB atau SQLite), penyimpanan IMAP (Dovecot), dan server pengiriman SMTP (Postfix).
2. Konfigurasikan **Nginx** dan **PHP-FPM (PHP 8.2 di Debian 12)** untuk melayani Roundcube melalui HTTPS (`https://int-mail.nusantara.id`) menggunakan `mail.pem`, mengalihkan port HTTP 80 ke port HTTPS 443.
3. Konfigurasikan Roundcube 1.6 (`config.inc.php`) untuk mengautentikasi terhadap Dovecot IMAPS (`ssl://int-mail.nusantara.id:993`) dan mengirim email melalui Postfix Submission (`tls://int-mail.nusantara.id:587`).
4. Verifikasi login webmail end-to-end, rendering kotak masuk, dan komposisi pesan sebagai `boaz` (`boaz@nusantara.id`).

---

## B. Prasyarat & Konteks Lab

| Komponen | Keadaan yang Diharapkan | Verifikasi |
| :--- | :--- | :--- |
| **Postfix (M11)** | Mendengarkan di port `587` (`submission`) dengan `STARTTLS` + Dovecot SASL | `ss -tlpn \| grep :587` |
| **Tempat Tidur Merpati (M12)** | Mendengarkan pada port `993` (`imaps`) dengan autentikasi LDAP untuk `boaz` dan `budi` | `sudo doveadm auth test boaz 'PASS'` |
| **Resolusi DNS** | `int-mail.nusantara.id` memutuskan IP host ini di `vmbr3=INT` | `dig +short int-mail.nusantara.id` |
| **Sertifikat TLS** | `/etc/ssl/mail/mail.pem` (berisi sertifikat + kunci, atau dipasangkan dengan kunci) | `openssl x509 -in /etc/ssl/mail/mail.pem -noout -subject` |

---

## C. Konsep Inti & Dasar-Dasar Protokol

### Model Mental Progresif: Webmail sebagai Penerjemah Protokol Tanpa Kewarganegaraan
1. **Level 1 (Browser $\neq$ Mail Protocol):** Browser web hanya menggunakan HTTP/HTTPS—mereka tidak dapat membuka soket IMAPS (993) atau SMTP Submission (587) mentah. Roundcube adalah **klien IMAP/SMTP berbasis PHP** yang menerjemahkan klik browser menjadi perintah IMAP dan pengiriman SMTP di sisi server.
2. **Level 2 (Tidak Ada Penyimpanan Email di SQL):** Roundcube **tidak** menyimpan isi email di MariaDB atau SQLite. Email tetap berada di `/var/mail/vhosts/nusantara.id/<user>/Maildir` yang dikelola oleh Dovecot. Database SQL hanya menyimpan **metadata aplikasi** (sesi, preferensi pengguna, identitas, kontak, dan cache header opsional).
3. **Level 3 (Isolasi Proses):** Nginx menghentikan TLS (`mail.pem`), melayani aset JS/CSS statis secara langsung, dan meneruskan permintaan `.php` melalui soket FastCGI UNIX (`/run/php/php8.2-fpm.sock`) ke proses pekerja PHP-FPM yang berjalan sebagai `www-data`.

### 1. Pengorbanan Rekayasa: Backend Basis Data Roundcube (MariaDB vs. SQLite3)
| Bagian Belakang Basis Data | Paket Debian 12 | Terbaik Untuk | Pengorbanan |
| :--- | :--- | :--- | :--- |
| **SQLite3** | `roundcube-sqlite3` | Lab server tunggal, tidak ada overhead daemon | Penguncian tulis tingkat file (`SQLITE_BUSY` dalam login bersamaan); hanya host tunggal; tidak ada replikasi jaringan |
| **MariaDB / MySQL** (**Terpilih**) | `roundcube-mysql` + `mariadb-server` | Produksi, pengguna bersamaan, penguncian InnoDB tingkat baris, pencadangan panas (`mysqldump`) | Daemon ekstra (`mariadb.service`) dan manajemen pengguna/hibah DB (diotomatiskan oleh Debian `dbconfig-common`) |

### 2. Pengorbanan Teknik: Nginx + PHP-FPM vs. Apache2 + `mod_php`
- **Nginx + PHP-FPM (`php8.2-fpm`) — Terpilih:** Nginx berbasis peristiwa menangani ribuan koneksi TLS keepalive yang menganggur dengan RAM minimal, sementara PHP-FPM mengisolasi eksekusi PHP di kumpulan pekerja khusus (`www-data`) melalui `/run/php/php8.2-fpm.sock`. Memberikan kontrol eksplisit atas parameter FastCGI dan pemblokiran dotfile/config.
- **Apache2 + `mod_php`:** Menyematkan juru bahasa PHP ke dalam setiap proses pekerja Apache, meningkatkan jejak memori per koneksi bahkan saat menyajikan file CSS/PNG statis.

---

## D. Arsitektur & Aliran Data

```mermaid
flowchart LR
    Browser["Browser (HTTPS :443)"] -->|"TLS (mail.pem)"| Nginx["Nginx Reverse Proxy / Static"]
    Nginx -->|"FastCGI (/run/php/php8.2-fpm.sock)"| PHPFPM["PHP-FPM 8.2 (Roundcube)"]
    PHPFPM -->|"SQL (Sessions, Contacts, Prefs)"| DB["MariaDB / SQLite3"]
    PHPFPM -->|"IMAPS :993 (Read/List Mail)"| Dovecot["Dovecot (M12)"]
    PHPFPM -->|"SMTP :587 STARTTLS (Send Mail)"| Postfix["Postfix MSA (M11)"]
```


---

## E. Ketergantungan & Inventaris Paket

| Paket (Debian 12) | Tujuan | Jalur Utama |
| :--- | :--- | :--- |
| `nginx` | Server web HTTP/HTTPS dan proksi FastCGI | `/etc/nginx/sites-available/`, `/usr/sbin/nginx` |
| `php-fpm` (`php8.2-fpm`) | Manajer Proses FastCGI menjalankan Roundcube PHP | `/run/php/php8.2-fpm.sock`, `/etc/php/8.2/fpm/` |
| `roundcube` + `roundcube-core` | Aplikasi email web Roundcube 1.6 | `/usr/share/roundcube/`, `/etc/roundcube/config.inc.php` |
| `roundcube-mysql` + `mariadb-server` *(atau `roundcube-sqlite3`)* | Driver database dan backend untuk metadata Roundcube | `/etc/roundcube/debian-db.php` |
| `php-ldap`, `php-intl`, `php-mbstring`, `php-xml` | Ekstensi PHP yang diperlukan (ditarik oleh `roundcube-core`) | `/etc/php/8.2/mods-available/` |

---

## F. Tata Letak & Izin Sistem File

| Jalur | Pemilik : Grup | Modus | Tujuan |
| :--- | :--- | :--- | :--- |
| `/usr/share/roundcube/` | `root:root` | `0755` | Root aplikasi Roundcube (`index.php`, `skins/`, `plugins/`) |
| `/etc/roundcube/config.inc.php` | `root:www-data` | `0640` | Konfigurasi Roundcube utama (berisi `des_key`; harus dapat dibaca oleh `www-data`, bukan dunia!) |
| `/etc/roundcube/debian-db.php` | `root:www-data` | `0640` | Koneksi DB yang dibuat secara otomatis DSN (`dbconfig-common`) |
| `/var/lib/roundcube/temp/` | `www-data:www-data` | `0750` | Unggahan lampiran sementara |
| `/var/log/roundcube/` | `www-data:adm` | `0750` | Kubus Bulat `errors.log`, `imap.log`, `smtp.log` |
| `/etc/nginx/sites-available/roundcube.conf` | `root:root` | `0644` | Host virtual Nginx untuk `int-mail.nusantara.id` |
| `/run/php/php8.2-fpm.sock` | `www-data:www-data` | `0660` | Soket FastCGI antara Nginx dan PHP-FPM |

---

## G. Anatomi Komando

Perintah utama untuk memvalidasi Nginx dan PHP-FPM dianalisis di bawah ini menggunakan **10 bagian Pedagogi Perintah (A–J)**.

### Perintah 1: `nginx -t` — Validasi Sintaks Konfigurasi Nginx & Jalur TLS

#### A. Masalah & Motivasi
Memuat ulang Nginx dengan titik koma `;` yang hilang, `{` yang tidak ditutup, atau jalur `ssl_certificate` yang tidak dapat dibaca dapat menyebabkan server web yang berjalan dalam keadaan rusak atau tidak dapat dimuat ulang. `nginx -t` menjalankan kering seluruh pohon konfigurasi dan memverifikasi keterbacaan file sebelum menyentuh proses master/pekerja langsung.

#### B. Identitas Perintah
- **Biner:** `/usr/sbin/nginx` (paket `nginx`)
- **Peran:** Biner daemon Nginx HTTP/HTTPS dipanggil dalam mode pengujian konfigurasi.

#### C. Tata Bahasa Sintaks

```text
nginx [-t | -T] [-c <config-file>]
```


#### D. Penjelasan Token demi Token

```bash
sudo nginx -t
```

| Tanda | Peran | Mekanisme / Arti |
| :--- | :--- | :--- |
| `sudo` | Pembungkus Hak Istimewa | Diperlukan karena `nginx -t` membaca `/etc/ssl/mail/mail.pem` (`0640 root:ssl-cert`) dan menguji pembukaan file PID. |
| `nginx` | Biner | Memanggil `/usr/sbin/nginx`. |
| `-t` | Bendera Uji | Parsing `/etc/nginx/nginx.conf` dan semua file `include`d (`sites-enabled/*`), periksa sintaksis dan keterbacaan sertifikat/kunci SSL, lalu keluar tanpa mengikat port. |

#### E. Analisis Keputusan Rekayasa
- **Mengapa `nginx -t && sudo systemctl reload nginx`?** Rangkaian dengan `&&` menjamin `systemctl reload` tidak pernah dieksekusi jika `nginx -t` mengembalikan bukan nol.
- **`-t` vs. `-T`:** `-t` hanya mencetak lulus/gagal; `-T` membuang seluruh konfigurasi gabungan ke semua file `include`—sangat berharga saat men-debug blok `server_name` yang konflik.

#### F. Semantik I/O
- **stdin:** Tidak dibaca.
- **stdout / stderr:** Nginx menulis baris diagnostik (`nginx: the configuration file /etc/nginx/nginx.conf syntax is ok`, `nginx: configuration file /etc/nginx/nginx.conf test is successful`) ke **`stderr`**.
- **Kode Keluar:** `0` = sintaksis dan file TLS valid; `1` = kesalahan sintaksis, penyertaan hilang, atau sertifikat/kunci tidak dapat dibaca.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
sudo nginx -t
```

Hasil yang diharapkan:

```text
nginx: the configuration file /etc/nginx/nginx.conf syntax is ok
nginx: configuration file /etc/nginx/nginx.conf test is successful
```


#### H. Variasi & Contoh Kontra
- **Buang Konfigurasi Efektif Penuh:** `sudo nginx -T | grep -A 5 server_name`.
- **Contoh tandingan (Mengaktifkan situs melalui `ln -s` tanpa menghapus `default`):** Jika `/etc/nginx/sites-enabled/default` tetap ada, `nginx -t` mungkin lolos, namun permintaan tanpa pencocokan `Host` atau permintaan khusus IP akan masuk ke situs default, bukan Roundcube.

#### I. Verifikasi & Pemecahan Masalah
- Jika `nginx -t` melaporkan `emerg` `unknown directive` atau `unexpected "}"`, periksa file persisnya dan nomor baris yang tercetak di `stderr` untuk mencari `;` yang hilang pada baris sebelumnya.

#### J. Penemuan & Transfer
- `man 8 nginx`, `nginx -h`.

---

### Perintah 2: `php -m` (dan `php-fpm8.2 -t`) — Verifikasi Modul PHP & Konfigurasi Kumpulan FPM

#### A. Masalah & Motivasi
Roundcube 1.6 diam-diam gagal atau melempar `500 Internal Server Error` (`Call to undefined function mb_internal_encoding()`) jika diperlukan ekstensi PHP (`pdo_mysql`, `mbstring`, `intl`, `xml`, `openssl`) hilang, atau jika konfigurasi kumpulan PHP-FPM telah kesalahan sintaksis.

#### B. Identitas Perintah
- **Binari:** `/usr/bin/php` (CLI, paket `php8.2-cli`) dan `/usr/sbin/php-fpm8.2` (daemon FPM, paket `php8.2-fpm`).
- **Peran:** Pemeriksa modul runtime (`php -m`) dan validator sintaks kumpulan FPM (`php-fpm8.2 -t`).

#### C. Tata Bahasa Sintaks

```text
php -m
php-fpm8.2 -t
```


#### D. Penjelasan Token demi Token

```bash
php -m | grep -E 'pdo|mbstring|intl|xml|openssl'
```

| Tanda | Peran | Mekanisme / Arti |
| :--- | :--- | :--- |
| `php` | Biner | Memanggil juru bahasa PHP 8.2 CLI. |
| `-m` | Bendera Modul | Mencetak semua ekstensi `.so` yang dikompilasi dan dimuat secara dinamis (`[PHP Modules]` dan `[Zend Modules]`). |
| `\| grep -E '...'` | Filter Saluran Pipa | Memfilter keluaran menggunakan Ekspresi Reguler yang Diperluas untuk ekstensi wajib Roundcube. |

#### E. Analisis Keputusan Rekayasa
- **CLI (`php -m`) vs. FPM (`php-fpm8.2`):** Di Debian 12, ekstensi yang diaktifkan melalui `phpenmod` disinkronkan ke `/etc/php/8.2/cli/conf.d/` dan `/etc/php/8.2/fpm/conf.d/`, jadi `php -m` adalah pemeriksaan kewarasan yang cepat. Namun, jika seseorang mengedit `fpm/php.ini` secara khusus, verifikasi kesehatan kumpulan FPM dengan `sudo php-fpm8.2 -t`.

#### F. Semantik I/O
- **stdin:** Tidak dibaca.
- **stdout:** Daftar nama modul aktif (satu per baris).
- **stderr:** Mencetak peringatan jika file `.ini` merujuk pada ekstensi `.so` yang hilang.
- **Kode Keluar:** `0` = sukses (atau `grep` cocok dengan setidaknya satu modul); `1` = `grep` tidak menemukan kecocokan atau `php-fpm8.2 -t` gagal.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
php -m | grep -E 'pdo|mbstring|intl|xml|openssl'
sudo php-fpm8.2 -t
```

Diharapkan: `intl`, `mbstring`, `openssl`, `PDO`, `pdo_mysql`, `xml` muncul, dan `php-fpm8.2 -t` mencetak `test is successful`.

#### H. Variasi & Contoh Kontra
- **Periksa sintaks PHP `config.inc.php` secara langsung:** `sudo php -l /etc/roundcube/config.inc.php` menangkap `;` yang hilang atau tanda kutip yang tidak ditutup sebelum browser membuka Nginx!
- **Alat CLI yang mendukung:** `sudo ln -s /etc/nginx/sites-available/roundcube.conf /etc/nginx/sites-enabled/roundcube.conf` (mengaktifkan vhost dengan bersih) dan `curl -Ik https://int-mail.nusantara.id/` (memverifikasi pengalihan HTTP `301` dan header HTTPS `200`).

#### I. Verifikasi & Pemecahan Masalah
- Jika `pdo_mysql` hilang, instal `php-mysql` (`roundcube-mysql` menariknya) dan restart `php8.2-fpm`.

#### J. Penemuan & Transfer
- `man 1 php`, `man 8 php-fpm8.2`.

---

## H. Anatomi Konfigurasi

Pencapaian ini menggabungkan dua bahasa konfigurasi yang berbeda: **PHP** (`/etc/roundcube/config.inc.php`) dan **Nginx** (`/etc/nginx/sites-available/roundcube.conf`).

### 1. Tata Bahasa Tingkat Karakter

#### A. Roundcube `/etc/roundcube/config.inc.php` (Sintaks Array PHP)
| Karakter / Token | Peran Sintaks | Perilaku & Kesalahan Umum |
| :--- | :--- | :--- |
| `<?php` | Tag Terbuka PHP | Baris pertama wajib; tanpanya, PHP mengeluarkan file sebagai teks mentah (mengekspos `des_key`!). |
| `$config['key']` | Kunci Array Asosiatif | `$` menunjukkan variabel PHP; `['key']` mengindeks array `$config` global. |
| `=` | Tugas | Menetapkan skalar, array, atau boolean ke `$config['key']`. |
| `;` | Terminator Pernyataan | **Wajib** di akhir setiap pernyataan PHP. `;` hilang menyebabkan `500 Internal Server Error` (`ParseError`). |
| `'...'` vs.`"..."` | Kutipan Tali | Tanda kutip tunggal `'...'` bersifat **literal** (terbaik untuk `des_key` dan `'%u'`/`'%p'` sehingga `$` tidak pernah diinterpolasi). Tanda kutip ganda `"..."` menginterpolasi `$variables` dan `\n`. |
| `[...]` | Susunan Harfiah | Digunakan untuk `$config['plugins'] = ['archive', 'zipdownload'];` (sintaks array pendek PHP 5.4+). |
| `//` atau `/* */` | Komentar | Komentar satu baris (`//`) atau blok (`/* ... */`). |
| `%u`, `%p` | Placeholder Roundcube | Diperluas saat runtime di dalam `smtp_user`/`smtp_pass` ke nama pengguna dan kata sandi pengguna yang masuk. |

#### B.Nginx `/etc/nginx/sites-available/roundcube.conf`
| Karakter / Token | Peran Sintaks | Perilaku & Kesalahan Umum |
| :--- | :--- | :--- |
| `{` dan `}` | Blok Konteks | Arahan grup (`server { ... }`, `location / { ... }`). |
| `;` | Terminator Petunjuk | **Setiap** perintah sederhana (`listen 80;`, `root /usr/share/roundcube;`) harus diakhiri dengan `;`. |
| `~` | Pengubah Lokasi Regex | `location ~ \.php$` melakukan pencocokan regex PCRE yang peka huruf besar/kecil (`\` lolos dari `.`, `$` jangkar di akhir URI). |
| `$` | Variabel Waktu Proses Nginx | `$host`, `$request_uri`, `$document_root`, `$fastcgi_script_name`. |
| `#` | Komentar | Abaikan baris lainnya. |

### 2. Level Semantik: Roundcube 1.6 Perubahan, Prioritas & Muat Ulang
> [!PENTING]
> Debian 12 Bookworm dikirimkan **Roundcube 1.6.x**. Di Roundcube 1.6, arahan lama diubah namanya menjadi:
> - `$config['default_host']` $\rightarrow$ **`$config['imap_host']`**
> - `$config['smtp_server']` $\rightarrow$ **`$config['smtp_host']`**
> Menggunakan nama 1.4 yang lama memicu peringatan penghentian atau kegagalan koneksi!

- **Nginx `location` Diutamakan:** Tepat (`=`) > Awalan terpanjang dengan `^~` > Regex pertama yang cocok (`~` / `~*` dalam urutan file) > Awalan standar terpanjang (`location /`). Itu sebabnya `location ~ \.php$` dievaluasi sebelum `location /`.
- **Perilaku Muat Ulang:**
  - `sudo nginx -t && sudo systemctl reload nginx` memuat ulang host virtual dengan baik tanpa menghentikan sesi TLS yang aktif.
  - Perubahan pada `/etc/roundcube/config.inc.php` berlaku **segera** pada permintaan HTTP berikutnya (jalankan `sudo php -l /etc/roundcube/config.inc.php` untuk memverifikasi sintaksis; `systemctl reload php8.2-fpm` menghapus OPcache jika diaktifkan).
- **Keamanan:** `/etc/roundcube/config.inc.php` dan `/etc/roundcube/debian-db.php` harus `0640 root:www-data` (dapat dibaca oleh `php8.2-fpm`, disembunyikan dari pengguna lokal yang tidak memiliki hak istimewa), dan Nginx `location ~ ^/(config|temp|logs)/ { deny all; }` mencegah pengunduhan web.

### 3. Petunjuk Inti
| Petunjuk | Ketik | Nilai Lab | Tujuan |
| :--- | :--- | :--- | :--- |
| `$config['imap_host']` | String/Array | `'ssl://int-mail.nusantara.id:993'` | Terhubung ke Dovecot IMAPS pada port 993 |
| `$config['smtp_host']` | Tali | `'tls://int-mail.nusantara.id:587'` | Terhubung ke Postfix Submission pada port 587 dengan STARTTLS |
| `$config['smtp_user']` | Tali | `'%u'` | Menggunakan kembali nama pengguna yang masuk untuk SMTP AUTH |
| `$config['smtp_pass']` | Tali | `'%p'` | Menggunakan kembali kata sandi login untuk SMTP AUTH |
| `$config['mail_domain']` | Tali | `'nusantara.id'` | Ditambahkan ketika pengguna login sebagai `boaz` tanpa `@nusantara.id` |
| `$config['des_key']` | String (24 byte) | Rahasia acak 24 karakter | Mengenkripsi kata sandi IMAP di dalam sesi pengguna |
| `$config['username_domain']` | Tali | `'nusantara.id'` | Menormalkan `boaz` $\rightarrow$ `boaz@nusantara.id` jika diperlukan |

##### Bedah Rekayasa Direktif Demi Direktif (`config.inc.php` & `roundcube.conf`)

1. **`$config['imap_host'] = 'ssl://int-mail.nusantara.id:993';`**
   - **Apa yang dikontrol:** Menetapkan endpoint penyimpanan IMAP Dovecot upstream.
   - **Mekanika protokol:** Awalan `ssl://` menginstruksikan pembungkus stream PHP untuk segera memulai jabat tangan TLS saat koneksi soket TCP ke port 993 (IMAPS) terbentuk.
   - **Aturan Validasi Host:** Menggunakan nama host `int-mail.nusantara.id` (alih-alih `localhost` atau `127.0.0.1`) memastikan bahwa verifikasi sertifikat dan OpenSSL SNI PHP cocok dengan Subject Alternative Name (SAN) di dalam `/etc/ssl/mail/mail.pem`.
   - **Perubahan Roundcube 1.6:** Diubah dari parameter warisan `$config['default_host']`.

2. **`$config['smtp_host'] = 'tls://int-mail.nusantara.id:587';`**
   - **Apa yang dikontrol:** Menentukan gateway pengiriman email keluar (submission).
   - **Mekanika protokol:** Awalan `tls://` menginstruksikan Roundcube untuk terhubung pada port 587, menerbitkan banner `EHLO`, dan mengirim perintah `STARTTLS` untuk meningkatkan koneksi teks biasa ke TLS sebelum mengirimkan kredensial.
   - **Perubahan Roundcube 1.6:** Diubah dari parameter warisan `$config['smtp_server']`.

3. **`$config['smtp_user'] = '%u';` & `$config['smtp_pass'] = '%p';`**
   - **Apa yang dikontrol:** Penerusan kredensial otomatis untuk autentikasi SMTP keluar.
   - **Makna operasional:** Roundcube mengganti `%u` dengan nama pengguna IMAP yang diautentikasi dan `%p` dengan kata sandi sesi yang didekripsi, memastikan bahwa semua email keluar dikirimkan di bawah identitas SASL autentik pengguna.

4. **`$config['des_key'] = 'rcmail-Lks2026!SecretKey';`**
   - **Apa yang dikontrol:** Kunci enkripsi simetris (harus tepat 24 byte).
   - **Peran kriptografis:** Klien webmail harus mempertahankan kata sandi IMAP pengguna di seluruh pemuatan halaman HTTP untuk melakukan polling folder dan pengambilan pesan. Roundcube mengenkripsi kata sandi dengan 3DES/AES menggunakan `des_key` sebelum menyimpannya di `$_SESSION`.
   - **Persyaratan keamanan:** Harus berupa string rahasia yang acak secara kriptografis. Mengekspos kunci ini memungkinkan penyerang dengan akses database sesi mendekripsi semua kata sandi pengguna yang tersimpan!

5. **Integrasi FastCGI Nginx: `fastcgi_pass unix:/run/php/php8.2-fpm.sock;`**
   - **Apa yang dikontrol:** Meneruskan permintaan HTTP masuk untuk skrip `.php` ke soket domain UNIX PHP-FPM.
   - **Model hak istimewa:** Soket dimiliki oleh `www-data:www-data`, cocok dengan identitas proses worker tanpa hak istimewa milik Nginx.

6. **Perlindungan Direktori Nginx: `location ~ ^/(config|temp|logs)/ { deny all; }`**
   - **Apa yang dikontrol:** Membatasi akses browser web langsung ke direktori aplikasi yang sensitif.
   - **Mekanisme pertahanan:** Mencegah pengunjung jahat mengunduh cadangan konfigurasi atau membaca jejak log aplikasi melalui permintaan HTTP `GET /config/config.inc.php` langsung.

---

#### Variasi Bermakna & Pemecahan Masalah

- **Mengaktifkan Plugin Inti:** Untuk mengaktifkan pengunduhan zip lampiran dan pengarsipan folder, tambahkan `$config['plugins'] = ['archive', 'zipdownload'];` di `config.inc.php`.
- **Pemeriksaan Sintaksis PHP Pra-Peluncuran:** Selalu periksa sintaksis konfigurasi sebelum me-restart daemon:
  `sudo php -l /etc/roundcube/config.inc.php`

| Pola Kesalahan Konfigurasi | Jenis Kegagalan | Error / Gejala Diagnostik yang Teramati | Akar Masalah & Perbaikan Tepat |
| :--- | :--- | :--- | :--- |
| Menggunakan `default_host` yang sudah usang | Kegagalan Koneksi | Halaman login Roundcube menampilkan input server kosong; log melaporkan error koneksi IMAP. | Roundcube 1.6 mengabaikan parameter konfigurasi versi 1.4 lama. Perbaikan: Gunakan `$config['imap_host']`. |
| Ketidakcocokan nama host di `imap_host` | Kegagalan Validasi TLS | Error Webmail: `Connection to storage server failed`; Log PHP: `peer certificate CN does not match`. | Terhubung melalui `localhost` alih-alih FQDN. Perbaikan: Setel `$config['imap_host'] = 'ssl://int-mail.nusantara.id:993'`. |
| Jalur soket PHP-FPM salah | 502 Bad Gateway | Browser mengembalikan `502 Bad Gateway`; Log error Nginx: `connect() to unix:/... failed (2: No such file or directory)`. | Ketidakcocokan versi PHP pada `fastcgi_pass`. Perbaikan: Verifikasi jalur soket yang tepat: `ls -la /run/php/php*-fpm.sock`. |
| Error sintaksis (titik koma `;` hilang) di `config.inc.php` | 500 Internal Server Error | Halaman kosong atau HTTP 500; Log error PHP: `Parse error: syntax error, unexpected ...`. | Pelanggaran sintaksis parser PHP. Perbaikan: Jalankan `php -l /etc/roundcube/config.inc.php` dan tambahkan titik koma yang hilang. |

---

## I. Implementasi Terpandu

### Pelajaran 1: Instal MariaDB, Nginx, PHP-FPM, dan Roundcube

```bash
sudo apt-get update
sudo apt-get install -y mariadb-server nginx php-fpm roundcube roundcube-mysql
```

Selama perintah `dbconfig-common` (atau jika dijalankan secara non-interaktif, konfigurasikan setelahnya dengan `dpkg-reconfigure roundcube-core`):
- Konfigurasi database untuk `roundcube` dengan `dbconfig-common`: **Ya**
- Jenis basis data: **mysql** (MariaDB)
- Biarkan `dbconfig-common` menghasilkan `/etc/roundcube/debian-db.php` dan menginisialisasi skema `roundcube` secara otomatis.

Verifikasi tabel database `roundcube` ada:

```bash
sudo mariadb -e "SHOW TABLES FROM roundcube;"
```

*(Anda akan melihat `users`, `session`, `contacts`, `identities`, `cache`, dll.)*

### Pelajaran 2: Konfigurasikan Roundcube (`/etc/roundcube/config.inc.php`)
Edit `/etc/roundcube/config.inc.php` (pertahankan baris `include_once("/etc/roundcube/debian-db.php");` di atas):

```php
<?php
$config = [];
include_once("/etc/roundcube/debian-db.php");

$config['imap_host'] = 'ssl://int-mail.nusantara.id:993';
$config['smtp_host'] = 'tls://int-mail.nusantara.id:587';
$config['smtp_user'] = '%u';
$config['smtp_pass'] = '%p';

$config['mail_domain'] = 'nusantara.id';
$config['username_domain'] = 'nusantara.id';
$config['support_url'] = '';
$config['product_name'] = 'Nusantara Webmail';

// Generate a 24-character key with: openssl rand -base64 18
$config['des_key'] = 'REPLACE_WITH_24_CHAR_KEY';

$config['plugins'] = ['archive', 'zipdownload'];
$config['language'] = 'en_US';
```

Segera validasi sintaks PHP:

```bash
sudo php -l /etc/roundcube/config.inc.php
```

*(Jika `mail.pem` menggunakan CA lab internal yang belum dipercaya oleh PHP di seluruh sistem, instal CA lab Anda ke `/usr/local/share/ca-certificates/nusantara-ca.crt` dan jalankan `sudo update-ca-certificates` — **praktik terbaik!**)*

### Pelajaran 3: Konfigurasikan Nginx Virtual Host (`/etc/nginx/sites-available/roundcube.conf`)
Buat `/etc/nginx/sites-available/roundcube.conf`:

```nginx
server {
    listen 80;
    server_name int-mail.nusantara.id;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl http2;
    server_name int-mail.nusantara.id;

    root /usr/share/roundcube;
    index index.php;

    ssl_certificate     /etc/ssl/mail/mail.pem;
    ssl_certificate_key /etc/ssl/mail/mail.pem;
    ssl_protocols       TLSv1.2 TLSv1.3;

    access_log /var/log/nginx/roundcube_access.log;
    error_log  /var/log/nginx/roundcube_error.log;

    location / {
        try_files $uri $uri/ /index.php?$args;
    }

    location ~ \.php$ {
        include snippets/fastcgi-php.conf;
        fastcgi_pass unix:/run/php/php8.2-fpm.sock;
        fastcgi_param SCRIPT_FILENAME $document_root$fastcgi_script_name;
    }

    location ~ ^/(config|temp|logs)/ {
        deny all;
    }

    location ~ /\. {
        deny all;
    }
}
```

Aktifkan situs dan nonaktifkan situs Nginx default jika terjadi konflik:

```bash
sudo rm -f /etc/nginx/sites-enabled/default
sudo ln -s /etc/nginx/sites-available/roundcube.conf /etc/nginx/sites-enabled/roundcube.conf
sudo nginx -t
sudo systemctl enable --now php8.2-fpm nginx
sudo systemctl reload nginx
```


---

## J. Verifikasi & Validasi

1. **Port Mendengarkan & Soket FPM:**
   ```bash
   ss -tlpn | grep -E ':80|:443'
   ls -l /run/php/php8.2-fpm.sock
   ```
2. **HTTP $\rightarrow$ Pengalihan HTTPS & Pemeriksaan TLS:**
   ```bash
   curl -I http://int-mail.nusantara.id/
   # Harapkan: HTTP/1.1 301 Dipindahkan Secara Permanen -> Lokasi: https://int-mail.nusantara.id/
   curl -Ik https://int-mail.nusantara.id/
   # Harapkan: HTTP/2 200 dan halaman login Roundcube HTML
   ```
3. **Pemeriksaan Konektivitas Basis Data:**
   ```bash
   sudo mariadb -e "SELECT user_id, username, mail_host FROM roundcube.users;"
   ```
4. **Login Browser & Verifikasi Kotak Masuk (`boaz`):**
   - Buka `https://int-mail.nusantara.id` di browser (atau melalui `curl`/headless check).
   - Masuk dengan Nama Pengguna: `boaz` dan kata sandi LDAP `boaz`.
   - Verifikasi **INBOX** memuat dan menampilkan pesan pengujian apa pun yang sebelumnya dikirim ke `boaz@nusantara.id`.
   - Tulis dan kirim email baru dari `boaz@nusantara.id` ke `budi@nusantara.id`.
   - Verifikasi pengiriman di kotak surat `budi` melalui `sudo doveadm mailbox list -u budi@nusantara.id` dan `sudo ls -la /var/mail/vhosts/nusantara.id/budi/Maildir/new/`, atau masuk ke Roundcube sebagai `budi` untuk mengonfirmasi penerimaan.

---

## K. Injeksi Kegagalan

1. **Kesalahan 1 — Menghentikan Layanan PHP-FPM:**
   Jalankan `sudo systemctl stop php8.2-fpm` dan minta `https://int-mail.nusantara.id/`. Amati Nginx yang mengembalikan **502 Bad Gateway** dan `/var/log/nginx/roundcube_error.log` melaporkan `connect() to unix:/run/php/php8.2-fpm.sock failed (111: Connection refused)`. Mulai `php8.2-fpm` lagi.
2. **Kesalahan 2 — `imap_host` Tidak Tepercaya / Tidak Cocok:**
   Ubah `$config['imap_host']` menjadi `'ssl://127.0.0.1:993'` (bila `mail.pem` SAN hanya mencantumkan `int-mail.nusantara.id`). Coba masuk sebagai `boaz`. Amati `Login failed` dan `/var/log/roundcube/errors.log` yang menunjukkan `Peer certificate CN='int-mail.nusantara.id' did not match expected CN='127.0.0.1'`. Pulihkan `'ssl://int-mail.nusantara.id:993'`.
3. **Kesalahan 3 — Layanan Basis Data Tidak Aktif:**
   Hentikan `mariadb` (`sudo systemctl stop mariadb`) dan muat ulang Roundcube. Perhatikan `DATABASE ERROR: CONNECTION FAILED!`. Mulai `mariadb`.

---

## L. Pemecahan Masalah

### Metode Diagnostik Rekayasa 10 Langkah Terstruktur
1. **Tentukan Gejala:** `502 Bad Gateway`, `500 Internal Server Error`, `Login failed`, atau `SMTP Error (-1)`.
2. **Periksa Layanan Web & FPM:** `systemctl status nginx php8.2-fpm mariadb`.
3. **Periksa Port Mendengarkan:** `ss -tlpn | grep -E ':80|:443|:993|:587'`.
4. **Periksa Log Nginx:** `/var/log/nginx/roundcube_error.log`.
5. **Periksa Log PHP-FPM:** `/var/log/php8.2-fpm.log`.
6. **Periksa Log Roundcube:** `/var/log/roundcube/errors.log`.
7. **Periksa Log Surat (Dovecot/Postfix):** `journalctl -u dovecot -u postfix -n 40`.
8. **Verifikasi TLS Trust:** Konfirmasikan PHP/OpenSSL memercayai CA yang menandatangani `mail.pem` (`/etc/ssl/certs/`).
9. **Verifikasi Izin File:** `/etc/roundcube/config.inc.php` dapat dibaca oleh `www-data`.
10. **Verifikasi DNS di dalam Host:** `getent hosts int-mail.nusantara.id`.

### Mode Kegagalan Umum
| Gejala | Akar Penyebab | Resolusi |
| :--- | :--- | :--- |
| `502 Bad Gateway` | `php8.2-fpm` terhenti atau jalur soket salah di Nginx | `systemctl start php8.2-fpm`; cocokkan `fastcgi_pass` dengan `/run/php/php8.2-fpm.sock` |
| `Connection to storage server failed` | Dovecot IMAPS turun, atau PHP OpenSSL menolak `mail.pem` CA | Percayai lab CA melalui `update-ca-certificates` dan uji `openssl s_client` |
| `SMTP Error (-1): Connection to server failed` | Port postfix 587 down atau `smtp_host` salah | Verifikasi `ss -tlpn \| grep 587` dan `$config['smtp_host']` |
| `403 Forbidden` di `/` | Nginx `index index.php;` hilang atau `root` salah | Setel `root /usr/share/roundcube; index index.php;` |

---

## M. Periksa Pengetahuan

1. *(Level 1 — Ingat)* Apakah Roundcube menyimpan email pengguna di MariaDB/SQLite? Jika tidak, data apa yang *tidak* disimpan Roundcube dalam databasenya?
2. *(Level 2 — Pemahaman)* Mengapa Roundcube 1.6 di Debian 12 menggantikan `$config['default_host']` dan `$config['smtp_server']` dengan `$config['imap_host']` dan `$config['smtp_host']`?
3. *(Level 3 — Aplikasi)* Tulis blok Nginx `location ~ \.php$` yang diperlukan untuk meneruskan permintaan PHP ke PHP-FPM 8.2 di Debian 12.
4. *(Level 4 — Analisis)* Roundcube menampilkan halaman login melalui HTTPS, tetapi mengirimkan kredensial `boaz` akan mengembalikan `Connection to storage server failed` sementara `doveadm auth test boaz` berhasil. Sebutkan dua kemungkinan penyebab antara PHP-FPM dan Dovecot IMAPS.
5. *(Level 5 — Sintesis)* Lacak siklus hidup permintaan lengkap ketika `boaz` mengklik **Kirim** di Roundcube ke email `budi@nusantara.id`, beri nama setiap komponen (Browser, Nginx, PHP-FPM, MariaDB, Postfix `smtpd`, Dovecot `auth`, Postfix `qmgr`, Tempat Tidur Merpati `lmtp`, Maildir).

---

## N. Tantangan Praktis

1. Masuk ke `https://int-mail.nusantara.id` sebagai `boaz`.
2. Di **Pengaturan $\rightarrow$ Identities**, verifikasi `boaz@nusantara.id` dikonfigurasi dan tambahkan nama tampilan `Boaz Nusantara`.
3. Kirim email ke `budi@nusantara.id` dengan subject `Roundcube Webmail Verified`.
4. Verifikasi di `roundcube.users` (MariaDB) bahwa baris pengguna `boaz` telah dibuat, dan verifikasi di Maildir `budi` (`doveadm fetch`) bahwa pesan tiba dengan `From: Boaz Nusantara <boaz@nusantara.id>`.

---

## O. Kriteria Penerimaan

- [ ] `http://int-mail.nusantara.id` dialihkan (`301`) ke `https://int-mail.nusantara.id`.
- [ ] `https://int-mail.nusantara.id` menyajikan Roundcube melalui TLSv1.2+ menggunakan `mail.pem`.
- [ ] `nginx -t` keluar dengan status `0` dan `php8.2-fpm` aktif.
- [ ] `/etc/roundcube/config.inc.php` menggunakan `imap_host = 'ssl://int-mail.nusantara.id:993'` dan `smtp_host = 'tls://int-mail.nusantara.id:587'`.
- [ ] `boaz` dapat login melalui Roundcube, melihat `INBOX` miliknya, dan berhasil mengirim email ke `budi@nusantara.id`.

---

## P. Bacaan Lebih Lanjut

- **Dokumentasi Resmi Roundcube:** *Konfigurasi & Instalasi* — [https://github.com/roundcube/roundcubemail/wiki](https://github.com/roundcube/roundcubemail/wiki)
- **Dokumentasi Nginx:** *ngx_http_fastcgi_module & Penghentian SSL* — [https://nginx.org/en/docs/http/ngx_http_fastcgi_module.html](https://nginx.org/en/docs/http/ngx_http_fastcgi_module.html)
- **Dokumentasi PHP:** *FastCGI Process Manager (FPM)* — [https://www.php.net/manual/en/install.fpm.php](https://www.php.net/manual/en/install.fpm.php)
- **Halaman Manual Debian 12:** `man 8 nginx`, `man 8 php-fpm8.2`, `man 1 mariadb`
