---
i18n:
  source: subjects/mail/f6-mail-infrastructure.md
  source_hash: 789e2ce16a4f
  status: translated
---

# F6: Infrastruktur Surat Elektronik (Postfix, Dovecot, dan Pengiriman Surat)

**Domain:** F — Identitas, Email, dan Infrastruktur Web  
**Status:** Selesai  
**Prasyarat:** Resolusi DNS (MX/A/PTR), manajemen layanan systemd, sertifikat TLS/PKI, direktori identitas LDAP.

---

## 1. Tantangan Rekayasa: Tumpukan Transportasi Surat Enterprise dan Pengiriman Kotak Surat (Mailbox Delivery Stack)

Surat elektronik adalah **sistem pengiriman pesan terdistribusi simpan-dan-teruskan (store-and-forward) yang asinkron**. Tidak seperti API respons permintaan web sinkron—di mana klien dan server harus online secara bersamaan—email menjamin pengiriman yang andal melintasi jaringan yang terhubung secara berkala menggunakan spooling perantara, antrean disk persisten, serta protokol pengiriman dan pengambilan standar.

Dalam jaringan enterprise yang mengoperasikan domain `nusantara.id`:
- Host `int-mail.nusantara.id` (`10.0.1.10`) harus menerima surat masuk dari MTA eksternal pada port TCP 25.
- Karyawan internal harus mengirimkan surat keluar melalui saluran terenkripsi dan terotentikasi pada port TCP 587 (Submission dengan STARTTLS).
- Pesan masuk tidak boleh dimasukkan ke dalam file datar lama `/var/mail/username`. Sebagai gantinya, pesan harus dikirimkan ke dalam struktur **Maildir** multi-domain yang modern dan tanpa kunci (`/var/mail/vhosts/nusantara.id/<user>/Maildir/`).
- Pengguna harus mengakses kotak surat mereka dari jarak jauh melalui IMAP aman (port 993) menggunakan kredensial LDAP terpusat mereka (`dc=nusantara,dc=id`).
- Server email tidak boleh menjadi **open relay**, yang memungkinkan pengirim spam mengirim pesan tidak sah melalui infrastruktur kita dan menyebabkan domain kita masuk daftar hitam global.

Misi operasional kita dalam pembelajaran ini:
- Menginstal dan mengonfigurasi **Postfix** sebagai Mail Transfer Agent (MTA) dan Mail Submission Agent (MSA) pada Debian 12 di `10.0.1.10`.
- Mengonfigurasi `/etc/postfix/main.cf` untuk domain kotak surat virtual `nusantara.id`, merutekan pengiriman langsung ke Dovecot melalui socket domain UNIX Local Mail Transfer Protocol (**LMTP**).
- Mengonfigurasi Submission terotentikasi pada port 587 di `/etc/postfix/master.cf`.
- Menginstal dan mengonfigurasi **Dovecot** sebagai Mail Delivery Agent (MDA) dan server IMAP, mengikat socket otentikasi LMTP dan SASL di dalam spool chroot Postfix.
- Menghubungkan otentikasi Dovecot ke OpenLDAP (`/etc/dovecot/dovecot-ldap.conf.ext`).
- Mengamankan semua lapisan transportasi dengan sertifikat TLS 1.3 yang diterbitkan oleh CA privat kita.
- Memverifikasi pengiriman ujung-ke-ujung: menyuntikkan pesan melalui SMTP, mengamati pengiriman LMTP ke disk, dan mengambil pesan melalui IMAP.
- Merusak, mendiagnosis, dan memperbaiki kegagalan infrastruktur email nyata.

---

## 2. Langkah 1: Instalasi Postfix, Dovecot, dan Plugin Otentikasi

Masuk ke server email `10.0.1.10` sebagai administrator:

```bash
sudo apt-get update && sudo apt-get install -y postfix postfix-ldap dovecot-core dovecot-imapd dovecot-lmtpd dovecot-ldap
```

### Pahami perintah dan paket yang diinstal

- `sudo`: Meningkatkan hak eksekusi ke root, diperlukan untuk menginstal daemon surat dan mengonfigurasi `/etc/postfix` serta `/etc/dovecot`.
- `apt-get update`: Menyegarkan cache indeks paket dari repositori cermin Debian.
- `apt-get install -y`: Menginstal paket secara non-interaktif (`-y`).
- `postfix`: Mail Transfer Agent modular berkinerja tinggi yang dikembangkan oleh Wietse Venema. Menangani perutean SMTP, antrean masuk/keluar, dan kebijakan akses relai.
- `postfix-ldap`: Plugin dinamis yang memungkinkan Postfix melakukan pencarian alias dan perutean terhadap OpenLDAP.
- `dovecot-core`: Pustaka inti dan daemon supervisor master untuk server aman Dovecot IMAP/POP3/LMTP.
- `dovecot-imapd`: Daemon yang mengimplementasikan protokol IMAP4rev1 untuk sinkronisasi kotak surat jarak jauh.
- `dovecot-lmtpd`: Daemon yang mengimplementasikan Local Mail Transfer Protocol (RFC 2033), mengirimkan pesan langsung dari Postfix ke penyimpanan Maildir pengguna tanpa memunculkan proses shell.
- `dovecot-ldap`: Plugin yang memungkinkan Dovecot mengotentikasi pengguna secara langsung terhadap pohon direktori OpenLDAP.

---

## 3. Langkah 2: Konfigurasi Postfix Core dan Virtual Domains (/etc/postfix/main.cf)

Buka `/etc/postfix/main.cf` di editor teks Anda:

```bash
sudo nano /etc/postfix/main.cf
```

Ganti isi file dengan konfigurasi produksi lengkap ini:

```conf
myhostname = int-mail.nusantara.id
mydomain = nusantara.id
myorigin = $mydomain
inet_interfaces = all
inet_protocols = ipv4
mydestination = localhost.$mydomain, localhost

# Virtual Mailbox Domains and LMTP Delivery
virtual_mailbox_domains = nusantara.id
virtual_transport = lmtp:unix:private/dovecot-lmtp

# TLS Encryption Parameters
smtpd_tls_cert_file = /etc/ssl/nusantara-ca/certs/int-mail-fullchain.pem
smtpd_tls_key_file = /etc/ssl/nusantara-ca/private/int-mail.key
smtpd_tls_security_level = may
smtpd_tls_auth_only = yes
smtpd_tls_protocols = >=TLSv1.2

# SASL Authentication via Dovecot Socket
smtpd_sasl_type = dovecot
smtpd_sasl_path = private/auth
smtpd_sasl_auth_enable = yes

# Anti-Relay Access Controls
smtpd_recipient_restrictions =
    permit_mynetworks,
    permit_sasl_authenticated,
    reject_unauth_destination
```

### Pahami apa yang baru saja Anda konfigurasikan baris demi baris

**Pertama: Identitas Host dan Pendengar Jaringan**

```conf
myhostname = int-mail.nusantara.id
mydomain = nusantara.id
myorigin = $mydomain
inet_interfaces = all
inet_protocols = ipv4
mydestination = localhost.$mydomain, localhost
```

- `myhostname`: Nama Domain Berkualifikasi Penuh (FQDN) dari server email. Ditransmisikan dalam sapaan SMTP awal (`220 int-mail.nusantara.id ESMTP Postfix`).
- `mydomain`: Domain organisasi utama.
- `myorigin`: Ditambahkan ke alamat penerima yang tidak memenuhi syarat (misalnya, surat yang dikirim ke `root` menjadi `root@nusantara.id`).
- `inet_interfaces = all`: Mengikat Postfix untuk mendengarkan di semua antarmuka jaringan IPv4.
- `inet_protocols = ipv4`: Membatasi jaringan ke IPv4, mencegah latensi pencarian IPv6 dan kesalahan socket yang tidak perlu.
- `mydestination`: **Batas konfigurasi kritis.** Menentukan domain yang dikirimkan ke akun sistem lokal Linux `/etc/passwd`. Perhatikan bahwa `nusantara.id` **TIDAK** tercantum di `mydestination`. Jika Anda menempatkan domain virtual di `mydestination`, Postfix mencoba pengiriman UNIX lokal alih-alih mendelegasikan ke Dovecot, yang merusak kotak surat virtual.

**Kedua: Domain Virtual dan Transport LMTP**

```conf
virtual_mailbox_domains = nusantara.id
virtual_transport = lmtp:unix:private/dovecot-lmtp
```

- `virtual_mailbox_domains`: Mendeklarasikan `nusantara.id` sebagai domain yang di-host secara virtual.
- `virtual_transport = lmtp:unix:private/dovecot-lmtp`: Menginstruksikan manajer antrean Postfix untuk menyerahkan pesan masuk untuk `nusantara.id` langsung ke daemon LMTP Dovecot melalui socket domain UNIX yang terletak di `/var/spool/postfix/private/dovecot-lmtp`. LMTP beroperasi tanpa overhead pemanggilan shell dan memberikan umpan balik status pengiriman secara instan.

**Ketiga: Enkripsi TLS**

```conf
smtpd_tls_cert_file = /etc/ssl/nusantara-ca/certs/int-mail-fullchain.pem
smtpd_tls_key_file = /etc/ssl/nusantara-ca/private/int-mail.key
smtpd_tls_security_level = may
smtpd_tls_auth_only = yes
smtpd_tls_protocols = >=TLSv1.2
```

- `smtpd_tls_cert_file` dan `smtpd_tls_key_file`: Menunjuk ke sertifikat fullchain dan kunci privat yang diterbitkan oleh CA privat kita.
- `smtpd_tls_security_level = may`: TLS oportunistik pada port 25. MTA eksternal yang mendukung STARTTLS mengenkripsi sesi mereka, sedangkan MTA tanpa TLS tetap dapat mengirimkan email.
- `smtpd_tls_auth_only = yes`: **Penjaga keamanan krusial.** Melarang otentikasi SASL teks biasa (cleartext) melalui koneksi yang tidak terenkripsi. Postfix tidak akan mengiklankan perintah `AUTH` kecuali TLS aktif.
- `smtpd_tls_protocols = >=TLSv1.2`: Menolak protokol SSLv2/v3 dan TLS 1.0/1.1 yang usang dan rentan.

**Keempat: Otentikasi SASL melalui Dovecot**

```conf
smtpd_sasl_type = dovecot
smtpd_sasl_path = private/auth
smtpd_sasl_auth_enable = yes
```

- `smtpd_sasl_type = dovecot`: Mendelegasikan verifikasi kredensial klien ke Dovecot alih-alih Cyrus SASL.
- `smtpd_sasl_path = private/auth`: Jalur ke socket UNIX otentikasi Dovecot relatif terhadap spool chroot Postfix (`/var/spool/postfix/private/auth`).
- `smtpd_sasl_auth_enable = yes`: Mengaktifkan otentikasi SASL untuk klien yang mengirimkan surat.

**Kelima: Kontrol Akses Anti-Relai**

```conf
smtpd_recipient_restrictions =
    permit_mynetworks,
    permit_sasl_authenticated,
    reject_unauth_destination
```

- `smtpd_recipient_restrictions`: Dievaluasi secara berurutan ketika klien SMTP mengirimkan perintah `RCPT TO`:
  1. `permit_mynetworks`: Menerima surat jika klien pengirim berada dalam subnet IP lokal yang diizinkan.
  2. `permit_sasl_authenticated`: Menerima surat untuk tujuan apa pun jika klien telah berhasil diautentikasi melalui SASL (seperti karyawan jarak jauh yang mengirim surat keluar).
  3. `reject_unauth_destination`: **Firewall Anti-Relai.** Menolak pesan apa pun di mana domain tujuan tidak tercantum dalam `mydestination` atau `virtual_mailbox_domains`. Ini mencegah penyerang eksternal menggunakan server kita untuk memantulkan spam ke seluruh internet.

---

## 4. Langkah 3: Mengaktifkan Port Submission Terotentikasi 587 (/etc/postfix/master.cf)

Buka `/etc/postfix/master.cf` untuk mengonfigurasi daemon submission khusus:

```bash
sudo nano /etc/postfix/master.cf
```

Hapus tanda komentar dan konfigurasikan blok layanan `submission`:

```conf
submission inet n - y - - smtpd
  -o syslog_name=postfix/submission
  -o smtpd_tls_security_level=encrypt
  -o smtpd_sasl_auth_enable=yes
  -o smtpd_client_restrictions=permit_sasl_authenticated,reject
```

### Pahami direktif submission

- `submission inet n - y - - smtpd`: Memberitahu Postfix untuk mengikat socket jaringan pada port TCP 587 yang menjalankan proses `smtpd`.
- `-o syslog_name=postfix/submission`: Menandai semua entri log dari listener ini dengan `postfix/submission` untuk pemantauan audit yang terisolasi.
- `-o smtpd_tls_security_level=encrypt`: Menerapkan **TLS wajib**. Klien tidak dapat mengirimkan perintah atau kredensial apa pun tanpa terlebih dahulu mengeluarkan `STARTTLS`.
- `-o smtpd_sasl_auth_enable=yes`: Mengaktifkan otentikasi SASL pada port 587.
- `-o smtpd_client_restrictions=permit_sasl_authenticated,reject`: Mewajibkan otentikasi SASL yang berhasil secara ketat. Klien yang tidak terotentikasi akan langsung ditolak.

---

## 5. Langkah 4: Konfigurasi Dovecot IMAP, LMTP, dan Otentikasi LDAP

### Buat Pengguna dan Direktori Surat Virtual Khusus

Semua kotak surat virtual di server dimiliki oleh akun dan grup sistem khusus yang tidak memiliki hak istimewa (`vmail`):

```bash
sudo groupadd -g 5000 vmail
sudo useradd -u 5000 -g vmail -s /usr/sbin/nologin -d /var/mail/vhosts vmail
sudo mkdir -p /var/mail/vhosts/nusantara.id
sudo chown -R vmail:vmail /var/mail/vhosts
```

- `vmail:vmail` (UID 5000 / GID 5000): Memastikan bahwa semua file email pada disk dimiliki oleh satu akun layanan tanpa privilege, mencegah traversal direktori dan tabrakan izin file.

### Konfigurasi Tata Letak Penyimpanan Surat (/etc/dovecot/conf.d/10-mail.conf)

Buka `/etc/dovecot/conf.d/10-mail.conf`:

```bash
sudo nano /etc/dovecot/conf.d/10-mail.conf
```

Atur lokasi penyimpanan dan kepemilikan:

```conf
mail_location = maildir:/var/mail/vhosts/%d/%n/Maildir
mail_uid = 5000
mail_gid = 5000
```

- `mail_location = maildir:...`: Menginstruksikan Dovecot untuk menyimpan pesan dalam format **Maildir** yang atomik dan tanpa penguncian.
- `%d`: Digantikan pada saat runtime oleh domain penerima (`nusantara.id`).
- `%n`: Digantikan pada saat runtime oleh nama pengguna penerima (`boaz`).
- `mail_uid = 5000` dan `mail_gid = 5000`: Memaksa proses Dovecot berjalan di bawah UID dan GID `vmail` saat membaca dan menulis kotak surat.

### Konfigurasi Master Sockets untuk Integrasi Postfix (/etc/dovecot/conf.d/10-master.conf)

Buka `/etc/dovecot/conf.d/10-master.conf`:

```bash
sudo nano /etc/dovecot/conf.d/10-master.conf
```

Konfigurasikan socket layanan `lmtp` dan `auth` di dalam chroot spool Postfix:

```conf
service lmtp {
  unix_listener /var/spool/postfix/private/dovecot-lmtp {
    mode = 0600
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
}
```

- `service lmtp`: Membuat socket domain UNIX tempat Postfix mengirimkan pesan ke Dovecot.
- `service auth`: Membuat socket domain UNIX tempat Postfix memverifikasi kredensial klien.
- `mode = 0660` dan `user = postfix`: Memastikan Postfix memiliki izin baca dan tulis untuk berkomunikasi dengan daemon otentikasi Dovecot.

### Konfigurasi Enkripsi SSL/TLS (/etc/dovecot/conf.d/10-ssl.conf)

Buka `/etc/dovecot/conf.d/10-ssl.conf`:

```bash
sudo nano /etc/dovecot/conf.d/10-ssl.conf
```

Konfigurasikan sertifikat:

```conf
ssl = required
ssl_cert = </etc/ssl/nusantara-ca/certs/int-mail-fullchain.pem
ssl_key = </etc/ssl/nusantara-ca/private/int-mail.key
ssl_min_protocol = TLSv1.2
```

- `ssl = required`: Mewajibkan enkripsi TLS untuk semua koneksi IMAP sebelum otentikasi.
- **Aturan Sintaks Penyertaan File (`<`):** Dalam konfigurasi Dovecot, karakter `<` di awal adalah **wajib**. Ini memerintahkan Dovecot untuk membaca isi file sertifikat dari filesystem. Jika dihilangkan, Dovecot memperlakukan string jalur sebagai data mentah PEM dan mogok saat startup!

### Konfigurasi Backend Otentikasi LDAP (/etc/dovecot/dovecot-ldap.conf.ext)

Buka `/etc/dovecot/dovecot-ldap.conf.ext`:

```bash
sudo nano /etc/dovecot/dovecot-ldap.conf.ext
```

Masukkan konfigurasi ini ke dalam file:

```conf
hosts = 10.0.1.10
auth_bind = yes
base = ou=people,dc=nusantara,dc=id
scope = subtree
user_filter = (&(objectClass=posixAccount)(mail=%u))
pass_filter = (&(objectClass=posixAccount)(mail=%u))
```

- `hosts = 10.0.1.10`: Menunjuk ke server direktori OpenLDAP kita.
- `auth_bind = yes`: Menginstruksikan Dovecot untuk mengotentikasi pengguna dengan mencoba bind langsung ke LDAP menggunakan kata sandi yang mereka masukkan, menghilangkan kebutuhan untuk menyimpan kredensial administratif atau hash teks biasa di Dovecot.
- `base = ou=people,dc=nusantara,dc=id`: Kontainer yang dicari untuk akun pengguna.
- `user_filter` dan `pass_filter`: Mencocokkan pengguna berdasarkan alamat email lengkap mereka (`mail=boaz@nusantara.id`).

Aktifkan otentikasi LDAP di `/etc/dovecot/conf.d/10-auth.conf`:

```bash
sudo sed -i 's/#!include auth-ldap.conf.ext/!include auth-ldap.conf.ext/' /etc/dovecot/conf.d/10-auth.conf
```

---

## 6. Langkah 5: Validasi, Mulai Layanan, dan Verifikasi Socket yang Mendengarkan

Validasi konfigurasi kedua layanan sebelum me-restart daemon:

```bash
sudo postfix check
sudo dovecot -n > /dev/null
```

- `postfix check`: Memeriksa file konfigurasi Postfix, struktur direktori, dan izin file. Keluar tanpa output dengan kode 0 jika valid.
- `dovecot -n`: Mem-parsing konfigurasi Dovecot dan melaporkan kesalahan sintaksis.

Restart dan aktifkan kedua layanan:

```bash
sudo systemctl restart dovecot
sudo systemctl enable dovecot
sudo systemctl restart postfix
sudo systemctl enable postfix
```

Verifikasi bahwa keempat port email yang diperlukan aktif mendengarkan:

```bash
sudo ss -lntup | grep -E ':(25|587|143|993)\b'
```

- Output yang diharapkan menampilkan:
  - Port 25 (`postfix`): Relai SMTP antar-server.
  - Port 587 (`postfix`): Pengiriman terotentikasi (Submission).
  - Port 143 (`dovecot`): IMAP dengan STARTTLS.
  - Port 993 (`dovecot`): IMAPS aman.

---

## 7. Langkah 6: Uji Aliran Surat: Injeksi SMTP, Pengiriman LMTP, dan Pengambilan IMAP

### Langkah 6.1: Suntikkan Pesan melalui SMTP Lokal (Port 25)

Suntikkan pesan uji ke pengguna `boaz@nusantara.id` menggunakan netcat:

```bash
printf "HELO test.nusantara.id\r\nMAIL FROM:<ops@nusantara.id>\r\nRCPT TO:<boaz@nusantara.id>\r\nDATA\r\nSubject: Production Deployment Test\r\n\r\nOperational email delivery confirmed.\r\n.\r\nQUIT\r\n" | nc 127.0.0.1 25
```

Amati kode respons dialog SMTP:
- `220 int-mail.nusantara.id ESMTP Postfix`
- `250 2.1.0 Ok` (Pengirim diterima)
- `250 2.1.5 Ok` (Penerima diterima)
- `354 End data with <CR><LF>.<CR><LF>`
- `250 2.0.0 Ok: queued as ...` (Pesan diantrekan untuk pengiriman)

### Langkah 6.2: Periksa Log Postfix dan Penyimpanan Maildir

Periksa log surat untuk mengonfirmasi pengiriman melalui Dovecot LMTP:

```bash
sudo tail -n 15 /var/log/mail.log
```

Cari konfirmasi log:
```
postfix/lmtp[...]: ... to=<boaz@nusantara.id>, relay=int-mail.nusantara.id[private/dovecot-lmtp], status=sent (250 2.0.0 <boaz@nusantara.id> Saved)
```

Verifikasi bahwa pesan telah ditulis ke dalam Maildir milik `boaz` pada filesystem:

```bash
sudo ls -la /var/mail/vhosts/nusantara.id/boaz/Maildir/new/
```

Lihat isi pesan mentah RFC 5322:

```bash
sudo cat /var/mail/vhosts/nusantara.id/boaz/Maildir/new/*
```

### Langkah 6.3: Ambil Pesan melalui Secure IMAP (Port 993)

Uji otentikasi IMAP dan pengambilan pesan melalui TLS:

```bash
openssl s_client -connect 127.0.0.1:993 -quiet
```

Setelah terhubung, jalankan perintah IMAP standar:

```
a LOGIN boaz@nusantara.id UserPass2026!
b SELECT INBOX
c FETCH 1 BODY[]
d LOGOUT
```

- `a OK Logged in`: Membuktikan Dovecot berhasil memverifikasi kredensial terhadap OpenLDAP.
- `b SELECT INBOX`: Memilih kotak masuk utama.
- `c FETCH 1 BODY[]`: Mengambil seluruh badan pesan yang dikirimkan oleh Postfix melalui LMTP.

---

## 8. Langkah 7: Rusak, Diagnosis, Perbaiki (Break It, Diagnose It, Fix It)

### Skenario Kegagalan 1: Postfix Mencatat "Connect to private/auth failed: Permission denied"

**Kesalahan yang Disuntikkan:**  
Seorang administrator salah mengonfigurasi `/etc/dovecot/conf.d/10-master.conf` dan menyetel izin socket ke `mode = 0600` yang dimiliki oleh `root`.

**Gejala yang Terlihat:**  
Ketika klien eksternal mencoba mengotentikasi pada port 587, otentikasi gagal dan Postfix mencatat:
```
postfix/smtpd[...]: warning: SASL: Connect to private/auth failed: Permission denied
postfix/smtpd[...]: fatal: no SASL authentication mechanisms
```

**Prosedur Diagnostik:**  
Periksa izin socket di spool chroot Postfix:

```bash
ls -l /var/spool/postfix/private/auth
```

Jika socket menampilkan `-rw------- 1 root root`, proses `postfix` yang tidak memiliki hak istimewa tidak dapat membaca atau menulis ke socket tersebut.

**Solusi:**  
Edit `/etc/dovecot/conf.d/10-master.conf` dan pastikan socket dikonfigurasi dengan:
```conf
service auth {
  unix_listener /var/spool/postfix/private/auth {
    mode = 0660
    user = postfix
    group = postfix
  }
}
```
Restart Dovecot dengan `sudo systemctl restart dovecot`.

---

### Skenario Kegagalan 2: Dovecot Mogok dengan "Could not parse certificate"

**Kesalahan yang Disuntikkan:**  
Seorang administrator menulis `ssl_cert = /etc/ssl/...` di `/etc/dovecot/conf.d/10-ssl.conf` tanpa karakter `<` di awal.

**Gejala yang Terlihat:**  
Me-restart Dovecot gagal:
```
systemctl restart dovecot
Job for dovecot.service failed because the control process exited with error code.
```

`journalctl -u dovecot` melaporkan:
```
dovecot[...]: ssl-params: Fatal: Could not parse certificate: There is no valid PEM data
```

**Prosedur Diagnostik:**  
Parser konfigurasi Dovecot menginterpretasikan string biasa sebagai data PEM sertifikat inline mentah. Tanda `<` di awal memberitahu Dovecot untuk membaca sertifikat dari jalur sistem file.

**Solusi:**  
Tambahkan karakter `<` di awal:
```conf
ssl_cert = </etc/ssl/nusantara-ca/certs/int-mail-fullchain.pem
ssl_key = </etc/ssl/nusantara-ca/private/int-mail.key
```
Restart Dovecot.

---

### Skenario Kegagalan 3: Kerentanan Open Relay (Relay Access Denied)

**Kesalahan yang Disuntikkan:**  
Seorang administrator menghapus `reject_unauth_destination` dari `smtpd_recipient_restrictions` di `/etc/postfix/main.cf`.

**Gejala yang Terlihat:**  
Penyerang eksternal pada jaringan yang tidak tepercaya dapat mengirim surat melalui server kita ke domain internet arbitrer (`gmail.com`, `yahoo.com`), menyebabkan server kita bertindak sebagai relai spam terbuka.

**Prosedur Diagnostik:**  
Uji pengiriman surat ke domain eksternal dari IP yang tidak sah tanpa otentikasi:
```bash
printf "HELO evil.com\r\nMAIL FROM:<spammer@evil.com>\r\nRCPT TO:<victim@external.com>\r\nQUIT\r\n" | nc 10.0.1.10 25
```
Jika Postfix merespons dengan `250 2.1.5 Ok`, server adalah open relay!

**Solusi:**  
Pastikan `smtpd_recipient_restrictions` diakhiri secara ketat dengan `reject_unauth_destination`. Uji ulang upaya relai yang tidak sah dan verifikasi respons Postfix:
```
554 5.7.1 <victim@external.com>: Relay access denied
```

---

## 9. Langkah 8: Tantangan Praktis Rekayasa (Practical Engineering Challenge)

Untuk membuktikan penguasaan infrastruktur email enterprise:

1. **Konfigurasikan Alias Virtual Postfix:**
   - Di `/etc/postfix/main.cf`, tambahkan `virtual_alias_maps = hash:/etc/postfix/virtual_aliases`.
   - Buat `/etc/postfix/virtual_aliases` dengan pemetaan:
     ```
     admin@nusantara.id boaz@nusantara.id
     support@nusantara.id boaz@nusantara.id
     ```
   - Kompilasi database: `sudo postmap /etc/postfix/virtual_aliases`.
   - Muat ulang Postfix: `sudo systemctl reload postfix`.
2. **Kriteria Verifikasi:**
   - Suntikkan pesan yang ditujukan ke `admin@nusantara.id` melalui port 25.
   - Periksa `/var/log/mail.log` untuk mengonfirmasi bahwa Postfix memetakan alias dan mengirimkannya ke `boaz@nusantara.id` melalui LMTP.
   - Verifikasi bahwa pesan muncul di `/var/mail/vhosts/nusantara.id/boaz/Maildir/new/`.
