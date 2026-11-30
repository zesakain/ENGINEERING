---
i18n:
  source: projects/project-04-secure-mail.md
  source_hash: 55240c492ce6
  status: translated
---

# Proyek 04: Amankan Email Perusahaan

**Tahap**: Tahap 4 — Jaringan Inti & Layanan Infrastruktur  
**Prasyarat**: `F6`, `F1`, `F3`–`F5`, Proyek 02–03  
**Tingkat Kompetensi Target**: Tingkat 3–4 (Pipa Email Multi-Daemon, Delegasi Auth, & DNS Anti-Spoofing)

---

## 1. Persyaratan

### 1.1 Persyaratan Fungsional
- **FR-1 (MTA — Postfiks)**:
  - Terapkan Postfix pada `mail.example.com` (`10.20.1.132` di `VLAN 30 DMZ`) yang menangani domain `example.com`.
  - Ekspos **SMTP** (TCP/25) untuk pengiriman MX masuk dengan TLS oportunistik (`smtpd_tls_security_level = may`).
  - Ekspos **Submission** (TCP/587, wajib `STARTTLS`) dan **SMTPS** (TCP/465, TLS implisit) untuk MUA yang diautentikasi, menolak relai yang tidak diautentikasi.
  - Delegasikan otentikasi SASL ke Dovecot (`smtpd_sasl_type = dovecot`) melalui soket UNIX di dalam chroot Postfix (`/var/spool/postfix/private/auth`).
  - Kirim surat lokal ke Dovecot melalui **LMTP** (`/var/spool/postfix/private/dovecot-lmtp`).
- **FR-2 (MDA/IMAP — Tempat Perlindungan Merpati)**:
  - Deploy Dovecot yang menyediakan **IMAPS** (TCP/993, TLS implisit) dan **IMAP** (TCP/143 dengan `STARTTLS` diperlukan, `disable_plaintext_auth = yes`).
  - Otentikasi pengguna terhadap **OpenLDAP** (`ldap.corp.example.internal:636` melalui LDAPS dengan `tls_require_cert = hard`) menggunakan atribut `mail` dan `uid`.
  - Simpan kotak surat dalam format `Maildir` di bawah `/var/vmail/%d/%n/` yang dimiliki oleh pengguna sistem `vmail` khusus (`uid/gid 5000`).
- **FR-3 (Webmail — Roundcube)**:
  - Terapkan Roundcube di belakang Nginx + PHP-FPM di `webmail.example.com` (HTTPS/443), sambungkan ke Dovecot IMAPS (993) dan Postfix Submission (587) menggunakan sertifikat PKI terverifikasi.
- **FR-4 (Otentikasi Email & DNS)**:
  - Publikasikan `MX`, `A` otoritatif, dan balikkan catatan `PTR` di BIND9 (tampilan eksternal dan internal `example.com`).
  - Konfigurasikan **SPF** (`v=spf1 mx -all`), **DKIM** (`opendkim` atau `rspamd` menandatangani email keluar dengan kunci RSA 2048-bit, pemilih `mail2026`), dan **DMARC** (`v=DMARC1; p=reject; rua=mailto:dmarc@example.com`).

### 1.2 Persyaratan Non-Fungsional
- **NFR-1 (Tanpa Relai Terbuka)**: Klien eksternal yang tidak diautentikasi yang mencoba menyampaikan ke domain pihak ketiga harus menerima `554 5.7.1 Relay access denied`.
- **NFR-2 (Integritas Kriptografi)**: Menonaktifkan SSLv3, TLS 1.0, dan TLS 1.1 di semua pemroses email; menerapkan TLS 1.2+ dengan sandi AEAD.

---

## 2. Kendala

- **Tidak Ada Kotak Surat `/etc/passwd` Lokal**: Autentikasi pengguna harus dilakukan melalui OpenLDAP (`Project 03`).
- **Firewalling**: Perbarui `gw-edge-01` `nftables` untuk mengizinkan `VLAN 30 (DMZ)` $\rightarrow$ `VLAN 10 (MGMT)` **hanya** untuk TCP/636 (LDAPS) dan UDP/TCP 53 (DNS) ke `ns1`/`ldap`—tidak ada akses DMZ-ke-MGMT yang luas.
- **Kesadaran Chroot**: Di Debian/Ubuntu, layanan Postfix dijalankan dengan chroot di `/var/spool/postfix` secara default; semua soket (`auth`, `dovecot-lmtp`, `opendkim`) harus ditempatkan di dalam `/var/spool/postfix/` atau diikat ke `127.0.0.1`.

---

## 3. Arsitektur

```mermaid
flowchart LR
    MUA["MUA / Client"] -->|587 STARTTLS / 993 IMAPS| MAIL["mail.example.com (10.20.1.132)"]
    WEB["Roundcube (Nginx + PHP-FPM)"] -->|587 / 993| MAIL

    subgraph MAIL_STACK["Mail Server (VLAN 30 DMZ)"]
        POSTFIX["Postfix (25, 465, 587)"] -->|Milter| DKIM["OpenDKIM"]
        POSTFIX -->|SASL Auth Socket| DOVECOT["Dovecot (993, LMTP)"]
        POSTFIX -->|LMTP Socket| DOVECOT
        DOVECOT -->|Maildir| VMAIL["/var/vmail (vmail:5000)"]
    end

    DOVECOT -->|LDAPS :636| LDAP["ldap.corp.example.internal<br/>(VLAN 10)"]
    POSTFIX -->|MX / SPF / DKIM / PTR| DNS["ns1.corp.example.internal<br/>(VLAN 10)"]
```


---

## 4. Analisis Ketergantungan

| Komponen | Ketergantungan Hulu | Tanggungan Hilir | Dampak Kegagalan |
| :--- | :--- | :--- | :--- |
| **BIND9 (`MX`, `PTR`, `TXT`)** | `Project 03` DNS | Perutean email masuk/keluar, verifikasi SPF/DKIM | Antrian surat tanpa batas waktu (`Host or domain name not found`); MTA jarak jauh menolak email |
| **BukaLDAP (`slapd`)** | `Project 03` LDAPS + PKI | Dovecot `auth-worker`, pencarian kotak surat virtual Postfix | Semua login IMAP/Pengiriman gagal (`Temporary authentication failure`) |
| **Tempat Tidur Merpati (`dovecot.service`)** | `vmail` UID 5000, sertifikat TLS, LDAP | Postfix SASL + LMTP, Roundcube | Postfix tidak dapat mengautentikasi pengirim atau mengirimkan email lokal (`451 4.3.0`) |
| **BukaDKIM (`opendkim.service`)** | Kunci pribadi (`0600`), soket di spool Postfix | Postfiks `smtpd_milters` | Jika `milter_default_action = tempfail`, surat keluar terhenti |

---

## 5. Pedoman Pelaksanaan

### 5.1 Pengguna Email Virtual & Sertifikat TLS

```bash
groupadd -g 5000 vmail
useradd -u 5000 -g vmail -s /usr/sbin/nologin -d /var/vmail -m vmail
```

Terbitkan sertifikat dari `Example Issuing CA` (`Project 03`) dengan `SAN = DNS:mail.example.com,DNS:webmail.example.com`.

### 5.2 Postfiks (`/etc/postfix/main.cf` & `master.cf`)
Arahan utama `main.cf`:

```ini
myhostname = mail.example.com
mydomain = example.com
myorigin = $mydomain
mydestination = localhost
virtual_mailbox_domains = example.com
virtual_transport = lmtp:unix:private/dovecot-lmtp

smtpd_tls_cert_file = /etc/ssl/mail/mail-fullchain.pem
smtpd_tls_key_file = /etc/ssl/mail/mail.key
smtpd_tls_security_level = may
smtpd_tls_protocols = >=TLSv1.2

smtpd_sasl_type = dovecot
smtpd_sasl_path = private/auth
smtpd_sasl_auth_enable = yes
smtpd_relay_restrictions = permit_mynetworks, permit_sasl_authenticated, reject_unauth_destination

milter_protocol = 6
milter_default_action = accept
smtpd_milters = unix:opendkim/opendkim.sock
non_smtpd_milters = $smtpd_milters
```

Di `master.cf`, aktifkan `submission` (587) dan `submissions`/`smtps` (465) dengan `-o smtpd_tls_security_level=encrypt` dan `-o smtpd_sasl_auth_enable=yes`.
Validasi: `postfix check`.

### 5.3 Tempat Perlindungan Merpati (`/etc/dovecot/conf.d/`)
- `10-mail.conf`: `mail_location = maildir:/var/vmail/%d/%n/Maildir`
-`10-ssl.conf`: `ssl = required`, `ssl_min_protocol = TLSv1.2`, `ssl_cert = </etc/ssl/mail/mail-fullchain.pem`, `ssl_key = </etc/ssl/mail/mail.key`
-`10-master.conf`:
  - `unix_listener /var/spool/postfix/private/auth` (`mode = 0660`, `user = postfix`, `group = postfix`)
  - `unix_listener /var/spool/postfix/private/dovecot-lmtp` (`mode = 0600`, `user = postfix`, `group = postfix`)
- `auth-ldap.conf.ext` & `/etc/dovecot/dovecot-ldap.conf.ext`:
  ``` ini
  uris = ldaps://ldap.corp.example.internal:636
  tls = yes
  tls_ca_cert_file = /etc/ssl/certs/ca-certificates.crt
  tls_require_cert = hard
  auth_bind = yes
  base = ou=People,dc=corp,dc=example,dc=internal
  user_filter = (&(objectClass=inetOrgPerson)(mail=%u))
  pass_filter = (&(objectClass=inetOrgPerson)(mail=%u))
  ```
Validasi: `doveconf -n`.

### 5.4 OpenDKIM & Catatan DNS
Hasilkan kunci DKIM:

```bash
opendkim-genkey -b 2048 -d example.com -s mail2026 -D /etc/opendkim/keys/example.com/
chown -R opendkim:opendkim /etc/opendkim/keys
```

Publikasikan di BIND9 (zona `example.com`):

```bind
@                       IN MX   10 mail.example.com.
mail                    IN A    10.20.1.132
@                       IN TXT  "v=spf1 mx -all"
mail2026._domainkey     IN TXT  ( "v=DKIM1; h=sha256; k=rsa; p=MIIBIjANBgkqh..." )
_dmarc                  IN TXT  "v=DMARC1; p=reject; rua=mailto:dmarc@example.com"
```

Publikasikan `132.1.20.10.in-addr.arpa. IN PTR mail.example.com.` di zona terbalik.

---

## 6. Desain Keamanan

- **Enkripsi Wajib untuk Auth**: Port 587 (`STARTTLS`), 465 (`SMTPS`), dan 993 (`IMAPS`) menerapkan TLS 1.2+ sebelum kredensial SASL apa pun diterima.
- **Anti-Spoofing**: SPF yang ketat (`-all`), tanda tangan DKIM 2048-bit, dan `p=reject` DMARC mencegah peniruan identitas domain.
- **Hak Istimewa Terkecil**: `vmail` memiliki semua Maildir (`0700`); Postfix hanya berkomunikasi dengan Dovecot melalui soket domain UNIX dengan cakupan ketat (`0600`/`0660`).

---

## 7. Rencana Verifikasi

| ID Tes | Sasaran | Perintah / Metode | Kriteria Lulus yang Diharapkan |
| :--- | :--- | :--- | :--- |
| **V-01** | Sintaks Konfigurasi | `postfix check` dan `doveconf -n > /dev/null` | Tidak ada kesalahan atau peringatan |
| **V-02** | Catatan Email DNS | `dig MX example.com`, `dig TXT mail2026._domainkey.example.com`, `dig -x 10.20.1.132` | MX, SPF, DKIM, DMARC, dan PTR semuanya diselesaikan secara akurat |
| **V-03** | Jabat Tangan TLS | `openssl s_client -starttls smtp -connect mail.example.com:587 -verify_return_error` | `Verify return code: 0 (ok)` |
| **V-04** | Buka Relai Negatif | `swaks --to external@other.org --from spoof@other.org --server mail.example.com:25` | `554 5.7.1 Relay access denied` |
| **V-05** | Kirim yang Diautentikasi | `swaks --to alice@example.com --from bob@example.com --server mail.example.com:587 -tls --auth-user bob@example.com` | Header `250 2.0.0 Ok: queued` + `DKIM-Signature:` hadir |
| **V-06** | IMAPS & Roundcube | `openssl s_client -connect mail.example.com:993` + login web Roundcube | Pesan terkirim terlihat di `INBOX` |

---

## 8. Pengujian Kegagalan

### Kesalahan 1: Ketidakcocokan Jalur Soket Chroot Postfix
- **Injeksi**: Pindahkan soket `auth` Dovecot ke `/run/dovecot/auth` sementara Postfix `smtpd` berjalan dengan chroot di `/var/spool/postfix`.
- **Diagnostik**: `mail.log` / `maillog` melaporkan `warning: SASL: Connect to private/auth failed: No such file or directory` -> verifikasi kolom chroot `master.cf` (`y` vs `n`) dan pindahkan soket kembali ke dalam `/var/spool/postfix/private/auth`.

### Kesalahan 2: Izin Kunci DKIM Rusak
- **Injeksi**: `chmod 0644` atau `chown root:root` pada `mail2026.private`.
- **Diagnostik**: `opendkim` menolak untuk menandatangani (`can't read key` / `insecure permissions`) -> email keluar tidak memiliki header `DKIM-Signature` -> memulihkan `opendkim:opendkim` `0600`.

### Kesalahan 3: PTR Hilang atau `myhostname` Salah
- **Injeksi**: Ubah `myhostname` menjadi `localhost.localdomain`.
- **Diagnostik**: MTA jarak jauh/penerima menolak atau menandai ketidakcocokan `HELO` -> periksa `postconf myhostname` dan `dig -x 10.20.1.132`.

---

## 9. Persyaratan Dokumentasi

1. **Diagram Alur & Soket Email**: Jejak langkah demi langkah MX $\rightarrow$ LMTP $\rightarrow$ Maildir dan Pengiriman keluar $\rightarrow$ OpenDKIM $\rightarrow$ SMTP.
2. **Lembar Catatan Anti-Spoofing DNS**: Catatan `MX`, `PTR`, `SPF`, `DKIM`, dan `DMARC` yang tepat.
3. **Bukti Header**: Header email mentah lengkap dari pesan pengujian yang dikirimkan menunjukkan `Received`, `Authentication-Results`, dan `DKIM-Signature`.

---

## 10. Kriteria Evaluasi

| Kriteria | Berat | Tingkat Penilaian | Lulus Standar |
| :--- | :--- | :--- | :--- |
| Postfix + Dovecot SASL/LMTP & LDAP Auth | 30% | Tingkat 3–4 | Pengiriman terotentikasi & pengambilan IMAPS menggunakan pengguna LDAP |
| Penegakan TLS & Pencegahan Relai Terbuka | 25% | Tingkat 3 | Rantai PKI terverifikasi pada 465/587/993; Tes relai `swaks` ditolak (`554`) |
| DNS (`MX`/`PTR`), SPF, DKIM, & DMARC | 25% | Tingkat 3–4 | `DKIM-Signature` valid di header; semua catatan DNS diselesaikan dengan bersih |
| Roundcube Webmail & Pemulihan Kesalahan | 20% | Tingkat 3–4 | Pengiriman/penerimaan email web ujung ke ujung; kesalahan chroot/DKIM didiagnosis |
