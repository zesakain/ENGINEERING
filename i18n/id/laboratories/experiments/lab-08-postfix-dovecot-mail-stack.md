---
i18n:
  source: laboratories/experiments/lab-08-postfix-dovecot-mail-stack.md
  source_hash: 9fd2e8cd73e9
  status: translated
---

# Lab 08: Postfix, Dovecot, Roundcube, LDAP Auth, dan Otentikasi Mail (SPF/DKIM/DMARC)

## 1. Tujuan

Terapkan tumpukan email tingkat produksi dan sesuai standar di Linux yang menggabungkan **Postfix** (MTA/MSA), **Dovecot** (IMAP/LMTP/SASL), **Roundcube** (Webmail), dan **OpenDKIM** yang didukung oleh **OpenLDAP** (`ldap01.sea.lab` dari Lab 07) untuk autentikasi pengguna virtual/direktori dan penyimpanan Maildir. Konfigurasikan TLS saat Pengiriman (`587`) dan IMAPS (`993`), publikasikan data DNS `MX`, `SPF`, `DKIM`, dan `DMARC`, serta diagnosis kegagalan pengiriman, autentikasi, dan perutean MX yang disengaja.

---

## 2. Pengetahuan yang Dibutuhkan

- **SMTP & Arsitektur Email**: Perbedaan antara MTA (`25/tcp`), MSA/Submission (`587/tcp` dengan STARTTLS, `465/tcp` SMTPS), MDA/LMTP, dan MUA/IMAP (`993/tcp`).
- **DNS untuk Email**: `MX`, `A`/`AAAA`, `PTR` (FCrDNS), dan `TXT` untuk SPF (RFC 7208), DKIM (RFC 6376), dan DMARC (RFC 7489).
- **Integrasi LDAP**: Pencarian direktori untuk perutean kotak surat dan autentikasi SASL.
- **TLS/X.509**: SAN sertifikat server untuk `mail.sea.lab`.

---

## 3. Prasyarat

- Menyelesaikan **Lab 07** (`ldap01.sea.lab` berjalan pada `10.20.10.20` dengan `alice@sea.lab` dan `bob@sea.lab` yang memiliki atribut `mail`).
- DNS Otoritatif (`dns01.sea.lab` di `10.20.10.10`) mampu melayani catatan `MX` dan `TXT` untuk `sea.lab`.
- Sertifikat TLS `/etc/ssl/mail/mail.sea.lab.crt` yang ditandatangani dan kunci `/etc/ssl/mail/mail.sea.lab.key` dengan SAN `DNS:mail.sea.lab`.

---

## 4. Lingkungan

| Komponen | Spesifikasi |
| :--- | :--- |
| **Virtualisasi** | KVM/QEMU + libvirt |
| **OS Server Email** | Debian 12 (Kutu Buku) / Ubuntu 24.04 LTS |
| **Paket** | `postfix`, `postfix-ldap`, `dovecot-imapd`, `dovecot-lmtpd`, `dovecot-ldap`, `opendkim`, `opendkim-tools`, `roundcube`, `nginx`, `php-fpm` |
| **Hitung** | 2 vCPU, RAM 2 GB untuk `mail01.sea.lab` |

> [!CATATAN]
> **Perbedaan Distribusi**: Debian/Ubuntu menjalankan Postfix yang di-chroot secara default di `/var/spool/postfix` (memerlukan soket SASL dan LMTP Dovecot untuk ditempatkan di dalam `/var/spool/postfix/private/`). RHEL/Rocky 9 **tidak** melakukan chroot Postfix secara default dan menggunakan `alternatives --config mta`.

---

## 5. Topologi Jaringan

```mermaid
flowchart LR
    MUA["Client / MUA<br/>10.20.20.10<br/>app01.sea.lab"]
    subgraph Mail_Host["mail01.sea.lab (10.20.10.30)"]
        PF["Postfix<br/>:25 (SMTP), :587 (Submission)"]
        DKIM["OpenDKIM<br/>inet:127.0.0.1:8891"]
        DOV["Dovecot<br/>:993 (IMAPS), LMTP & SASL sockets"]
        RC["Roundcube + Nginx<br/>:443 (HTTPS)"]
        MD[("Maildir Storage<br/>/var/vmail/sea.lab/")]
    end
    LDAP["ldap01.sea.lab<br/>10.20.10.20<br/>:636 LDAPS"]
    DNS["dns01.sea.lab<br/>10.20.10.10<br/>MX / SPF / DKIM / DMARC"]

    MUA -->|"587/tcp STARTTLS + SASL"| PF
    MUA -->|"993/tcp IMAPS"| DOV
    MUA -->|"443/tcp HTTPS"| RC
    RC -->|"143/993 IMAP & 587 SMTP"| DOV
    PF <-->|"Milter :8891"| DKIM
    PF -->|"LMTP unix socket"| DOV
    PF <-->|"SASL unix socket"| DOV
    DOV --> MD
    PF -.->|"LDAPS :636"| LDAP
    DOV -.->|"LDAPS :636"| LDAP
    PF -.->|"DNS :53"| DNS
```

```text
MUA (10.20.20.10) --[587 STARTTLS]--> Postfix --[Milter]--> OpenDKIM
                                        |
                                   [LMTP/SASL]
                                        v
MUA (10.20.20.10) <--[993 IMAPS]---- Dovecot <--> /var/vmail/sea.lab/<user>/Maildir
                                        |
                                   [LDAPS :636]
                                        v
                                 ldap01.sea.lab (10.20.10.20)
```


---

## 6. Paket Pengalamatan & Penamaan IP

| Nama Host (FQDN) | Alamat IPv4 | Peran |
| :--- | :--- | :--- |
| `mail01.sea.lab` (`mail.sea.lab`) | `10.20.10.30/24` | Postfix + Tempat Perlindungan Merpati + OpenDKIM + Roundcube |
| `ldap01.sea.lab` | `10.20.10.20/24` | Direktori OpenLDAP (dari Lab 07) |
| `dns01.sea.lab` | `10.20.10.10/24` | DNS Resmi (`MX`, `TXT`) |
| `app01.sea.lab` | `10.20.20.10/24` | Tes MUA / Klien (`swaks`, `curl`, `openssl`) |

---

## 7. Status Sistem Awal

- `mail01.sea.lab` menyelesaikan `ldap01.sea.lab` dan mempercayai `sea-ca.crt` di `/etc/ssl/certs/ca-certificates.crt`.
- Pengguna sistem khusus `vmail` (`uid=5000`, `gid=5000`) memiliki `/var/vmail` untuk penyimpanan kotak surat virtual.
- Tidak ada layanan email yang terikat ke port `25`, `587`, atau `993`.

---

## 8. Tugas Implementasi

### Tugas 1: Membuat Pengguna `vmail` dan Menginstal Paket

```bash
sudo groupadd -g 5000 vmail
sudo useradd -g vmail -u 5000 -d /var/vmail -m -s /usr/sbin/nologin vmail
sudo chmod 0750 /var/vmail

sudo apt-get update
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y \
  postfix postfix-ldap dovecot-imapd dovecot-lmtpd dovecot-ldap \
  opendkim opendkim-tools swaks
```


### Tugas 2: Konfigurasikan Dovecot (LDAP Auth, Maildir, LMTP, SASL, IMAPS)

1. Konfigurasikan `/etc/dovecot/dovecot-ldap.conf.ext` (`chmod 0600`):
   ``` ini
   uris = ldaps://ldap01.sea.lab:636
   tls_ca_cert_file = /etc/ssl/certs/ca-certificates.crt
   tls_require_cert = permintaan
   dn = cn=sssd-bind,ou=ServiceAccounts,dc=laut,dc=lab
   dnpass = SSSD_BIND_PLAINTEXT_PASSWORD
   auth_bind = ya
   ldap_version = 3
   base = ou=Manusia,dc=laut,dc=lab
   cakupan = subpohon
   pengguna_attrs = =home=/var/vmail/%d/%n,=mail=maildir:/var/vmail/%d/%n/Maildir
   user_filter = (&(objectClass=inetOrgPerson)(mail=%u))
   pass_attrs = mail=pengguna,passwordpengguna=kata sandi
   pass_filter = (&(objectClass=inetOrgPerson)(mail=%u))
   ```
2. Perbarui `/etc/dovecot/conf.d/10-mail.conf`:
   ``` ini
   mail_location = maildir:/var/vmail/%d/%n/Maildir
   mail_uid = vmail
   mail_gid =vmail
   first_valid_uid = 5000
   last_valid_uid = 5000
   ```
3. Perbarui `/etc/dovecot/conf.d/10-auth.conf`:
   ``` ini
   nonaktifkan_plaintext_auth = ya
   auth_mechanisms = login biasa
   !termasuk auth-ldap.conf.ext
   ```
4. Perbarui `/etc/dovecot/conf.d/10-master.conf` sehingga Postfix dapat menjangkau soket LMTP dan SASL Dovecot di dalam chroot Postfix (`/var/spool/postfix`):
   ``` ini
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
5. Perbarui `/etc/dovecot/conf.d/10-ssl.conf`:
   ``` ini
   sl = wajib
   ssl_cert = </etc/ssl/mail/mail.sea.lab.crt
   ssl_key = </etc/ssl/mail/mail.sea.lab.key
   ssl_min_protokol = TLSv1.2
   ```

### Tugas 3: Konfigurasikan Postfix (Pencarian LDAP Kotak Surat Virtual, Pengiriman, TLS)

1. Buat `/etc/postfix/ldap-virtual-mailbox.cf` (`chmod 0640`, `chown root:postfix`):
   ``` ini
   server_host = ldaps://ldap01.sea.lab:636
   search_base = ou=Orang,dc=laut,dc=lab
   versi = 3
   mengikat = ya
   bind_dn = cn=sssd-bind,ou=ServiceAccounts,dc=laut,dc=lab
   ikat_pw = SSSD_BIND_PLAINTEXT_PASSWORD
   query_filter = (&(objectClass=inetOrgPerson)(mail=%s))
   result_attribute = email
   tls_ca_cert_file = /etc/ssl/certs/ca-certificates.crt
   tls_require_cert = ya
   ```
2. Konfigurasikan `/etc/postfix/main.cf`:
   ``` ini
   namahostsaya = mail.sea.lab
   domainku = laut.lab
   asal saya = $domain saya
   inet_interfaces = semua
   inet_protocols = ipv4
   tujuanku = localhost

   virtual_mailbox_domains = laut.lab
   virtual_mailbox_maps = ldap:/etc/postfix/ldap-virtual-mailbox.cf
   virtual_transport = lmtp:unix:private/dovecot-lmtp

   smtpd_tls_cert_file = /etc/ssl/mail/mail.sea.lab.crt
   smtpd_tls_key_file = /etc/ssl/mail/mail.sea.lab.key
   smtpd_tls_security_level = mungkin
   smtpd_tls_auth_only = ya
   smtpd_tls_protocols = >=TLSv1.2

   smtpd_sasl_type = tempat perlindungan merpati
   smtpd_sasl_path = pribadi/auth
   smtpd_sasl_auth_enable = ya
   smtpd_recipient_restrictions = izin_jaringan saya, izin_sasl_authenticated, tolak_unauth_destination

   milter_protokol = 6
   milter_default_action = terima
   smtpd_milters = inet:127.0.0.1:8891
   non_smtpd_milters = inet:127.0.0.1:8891
   ```
3. Aktifkan `submission` (`587/tcp`) di `/etc/postfix/master.cf` dengan menghapus komentar dan menerapkan TLS + SASL:
   ``` ini
   penyerahan inet n - y - - smtpd
     -o syslog_name=postfix/pengiriman
     -o smtpd_tls_security_level=enkripsi
     -o smtpd_sasl_auth_enable=ya
     -o smtpd_tls_auth_only=ya
     -o smtpd_recipient_restrictions=izin_sasl_authenticated,tolak
   ```

### Tugas 4: Konfigurasikan OpenDKIM dan Publikasikan Data DNS SPF/DKIM/DMARC

1. Hasilkan pasangan kunci DKIM 2048-bit untuk pemilih `s2026`:
   ``` pesta
   sudo mkdir -p /etc/opendkim/keys/sea.lab
   sudo opendkim-genkey -b 2048 -d sea.lab -D /etc/opendkim/keys/sea.lab -s s2026
   sudo chown -R opendkim:opendkim /etc/opendkim
   ```
2. Konfigurasikan `/etc/opendkim.conf` untuk mendengarkan di `inet:8891@localhost` dan menggunakan `KeyTable` (`/etc/opendkim/key.table`), `SigningTable` (`/etc/opendkim/signing.table`), dan `TrustedHosts` (`127.0.0.1`, `10.20.10.0/24`).
3. Pada `dns01.sea.lab`, terbitkan catatan DNS berikut di zona `sea.lab`:
   ```dn
   laut.lab.                 DI MX 10 mail.sea.lab.
   mail.sea.lab.            DALAM 20.10.10.30
   laut.lab.                 DI TXT "v=spf1 mx -semua"
   s2026._domainkey.sea.lab. DI TXT ("v=DKIM1; h=sha256; k=rsa; p=MIIBIjANBgkqh...")
   _dmarc.sea.lab.          DI TXT "v=DMARC1; p=karantina; rua=mailto:dmarc@sea.lab"
   ```

### Tugas 5: Men-deploy Webmail Roundcube

1. Instal Roundcube dengan Nginx + PHP-FPM dan SQLite/MariaDB:
   ``` pesta
   sudo apt-get install -y roundcube roundcube-sqlite3 nginx php-fpm
   ```
2. Konfigurasikan `/etc/roundcube/config.inc.php`:
   ```php
   $config['imap_host'] = 'ssl://mail.sea.lab:993';
   $config['smtp_host'] = 'tls://mail.sea.lab:587';
   $config['smtp_user'] = '%u';
   $config['smtp_pass'] = '%p';
   ```
3. Sajikan `/usr/share/roundcube` melalui Nginx melalui HTTPS (`443/tcp`) menggunakan `mail.sea.lab.crt` dan `php-fpm`.
4. Mulai ulang semua layanan:
   ``` pesta
   sudo systemctl restart opendkim dovecot postfix nginx php*-fpm
   ```

---

## 9. Perilaku yang Diharapkan

- Upaya relai yang tidak diautentikasi pada port `25` ke domain eksternal ditolak (`554 5.7.1 Relay access denied`).
- Pengiriman yang diautentikasi pada port `587` memerlukan `STARTTLS` sebelum `AUTH PLAIN/LOGIN` diiklankan.
- Postfix menandatangani pesan keluar melalui OpenDKIM (header `DKIM-Signature` ditambahkan) dan mengirimkan email `sea.lab` lokal melalui Dovecot LMTP ke `/var/vmail/sea.lab/<user>/Maildir/new/`.
- Pengguna dapat masuk ke Roundcube (`https://mail.sea.lab`) atau IMAP (`993/tcp`) sebagai `alice@sea.lab` menggunakan kata sandi OpenLDAP mereka.

---

## 10. Prosedur Verifikasi

1. **Verifikasi soket pendengaran**:
   ``` pesta
   sudo ss -tlnp | grep -E ":(25|587|993|8891|443)\b"
   ```
2. **Uji Pengiriman SMTP yang diautentikasi (`587/tcp`) dari `app01.sea.lab`**:
   ``` pesta
   swaks --ke bob@sea.lab --dari alice@sea.lab --server mail.sea.lab:587 \
     --tls --auth POLOS --auth-user alice@sea.lab --auth-password 'ALICE_PASS' \
     --header "Materi: Tes Lab 08" --body "Verifikasi DKI + LMTP"
   ```
   Diharapkan: `250 2.0.0 Ok: queued as ...`
3. **Verifikasi pengiriman Maildir & tanda tangan DKIM**:
   ``` pesta
   sudo ls -la /var/vmail/sea.lab/bob/Maildir/new/
   sudo grep -E "^(DKIM-Signature|Subjek):" /var/vmail/sea.lab/bob/Maildir/new/*
   ```
4. **Verifikasi login IMAPS (`993/tcp`)**:
   ``` pesta
   openssl s_client -hubungkan mail.sea.lab:993 -tenang <<EOF
   a1 LOGIN bob@sea.lab BOB_PASS
   a2 PILIH KOTAK MASUK
   a3 KELUAR
   EOF
   # Yang diharapkan : a1 OK [KEMAMPUAN...] Login
   ```
5. **Verifikasi DNS SPF/DKIM/DMARC/MX**:
   ``` pesta
   gali + sea.lab MX pendek
   gali + TXT pendek sea.lab
   gali +TXT pendek s2026._domainkey.sea.lab
   gali +TXT pendek _dmarc.sea.lab
   ```

---

## 11. Skenario Kegagalan yang Disengaja

### Kegagalan 1: Auth Pengiriman Rusak (`smtpd_sasl_path` / Izin Socket Tidak Cocok)
- **Injeksi**: Ubah `group = postfix` menjadi `group = root` dan `mode = 0600` di `unix_listener /var/spool/postfix/private/auth` di `/etc/dovecot/conf.d/10-master.conf`, lalu mulai ulang Dovecot.
- **Gejala**: `swaks` pada port `587` gagal dengan `535 5.7.8 Error: authentication failed` atau `fatal: no SASL authentication mechanisms`; `/var/log/mail.log` mencatat `warning: SASL: Connect to private/auth failed: Permission denied`.
- **Alur Kerja Diagnostik**:
  1. Periksa `/var/log/mail.log` (`journalctl -u postfix -n 50`).
  2. Periksa jalur soket dan izin: `ls -l /var/spool/postfix/private/auth`.
  3. Pulihkan `user = postfix`, `group = postfix`, `mode = 0660` di `10-master.conf` dan mulai ulang Dovecot.

### Kegagalan 2: Pemetaan Kotak Surat Postfix-Dovecot / Kegagalan LMTP
- **Injeksi**: Tetapkan `virtual_mailbox_domains = invalid.lab` atau putuskan kepemilikan UID `mail_location` (`/var/vmail` dimiliki oleh `root:root`).
- **Gejala**: Postfix memantulkan email dengan `550 5.1.1 <bob@sea.lab>: User unknown in virtual mailbox table`, atau Dovecot LMTP gagal dengan `451 4.2.0 Temporary internal error` (`mkdir(/var/vmail/sea.lab/bob) failed: Permission denied` di `/var/log/mail.log`).
- **Alur Kerja Diagnostik**:
  1. Uji pencarian LDAP Postfix secara langsung: `postmap -q bob@sea.lab ldap:/etc/postfix/ldap-virtual-mailbox.cf`.
  2. Periksa `doveadm user bob@sea.lab` untuk memverifikasi atribut `home` dan `mail` Dovecot.
  3. Periksa `/var/log/mail.log` untuk kesalahan izin LMTP dan verifikasi `chown -R vmail:vmail /var/vmail`.

### Kegagalan 3: Delegasi MX Rusak / DNS Terbalik Hilang
- **Injeksi**: Arahkan `sea.lab. IN MX 10 nonexistent.sea.lab.` atau hapus catatan `A` untuk `mail.sea.lab`.
- **Gejala**: `swaks` atau MTA eksternal menunda pengiriman dengan `Host or domain name not found. Name service error for name=nonexistent.sea.lab type=A: Host not found`.
- **Alur Kerja Diagnostik**:
  1. Kueri `dig MX sea.lab` dan `dig A mail.sea.lab` dari `mail01.sea.lab` dan `app01.sea.lab`.
  2. Hapus antrian Postfix (`postqueue -f`) setelah memperbaiki zona DNS dan menambah serial SOA.

---

## 12. Pemecahan masalah

1. **Pemeriksaan Antrian Email**: `postqueue -p` (menunjukkan pesan yang ditangguhkan/terpental dan alasan sebenarnya).
2. **Log**: `/var/log/mail.log` (Debian/Ubuntu) atau `/var/log/maillog` (RHEL); `journalctl -u postfix -u dovecot -u opendkim`.
3. **Config Dump**: `postconf -n` (pengaturan Postfix non-default), `doveconf -n` (pengaturan Dovecot non-default).
4. **Tes Pencarian LDAP**: `postmap -q alice@sea.lab ldap:/etc/postfix/ldap-virtual-mailbox.cf` dan `doveadm auth test alice@sea.lab`.

---

## 13. Bersihkan dan Reset

```bash
sudo systemctl stop postfix dovecot opendkim nginx
sudo apt-get purge -y postfix postfix-ldap dovecot-imapd dovecot-lmtpd dovecot-ldap opendkim opendkim-tools roundcube
sudo rm -rf /var/vmail /etc/postfix /etc/dovecot /etc/opendkim /etc/roundcube
sudo userdel -r vmail || true
```


---

## 14. Tantangan Penyuluhan

1. **MTA-STS & TLS-RPT**: Publikasikan `_mta-sts.sea.lab` TXT dan `https://mta-sts.sea.lab/.well-known/mta-sts.txt` untuk menerapkan TLS untuk pengiriman MTA-ke-MTA masuk.
2. **Pemfilteran Sisi Server Saringan**: Aktifkan `dovecot-sieve` dan `dovecot-managesieved` (`4190/tcp`) dan integrasikan plugin `managesieve` Roundcube.
3. **Penegakan DMARC**: Tingkatkan `_dmarc.sea.lab` dari `p=quarantine` ke `p=reject` dan terapkan `opendmarc` di Postfix untuk memverifikasi penyelarasan SPF/DKIM/DMARC yang masuk.
