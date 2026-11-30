---
i18n:
  source: projects/project-03-dns-and-identity.md
  source_hash: 125e8c42b799
  status: translated
---

# Proyek 03: DNS dan Identitas Terpusat

**Tahap**: Tahap 4 — Jaringan Inti & Layanan Infrastruktur  
**Prasyarat**: `F1`, `F3`, `F4`, `F5`, Proyek 01–02  
**Tingkat Kompetensi Target**: Tingkat 3–4 (Rantai Kepercayaan Multi-Layanan & Audit Konfigurasi Formal)

---

## 1. Persyaratan

### 1.1 Persyaratan Fungsional
- **FR-1 (DNS Resmi & Split-Horizon — BIND9)**:
  - Terapkan BIND9 (`named`) di `ns1.corp.example.internal` (`10.20.1.10` di `VLAN 10`).
  - Menerapkan **tampilan cakrawala terpisah**:
    - Tampilan `internal`: Melayani zona internal penuh `corp.example.internal`, zona PTR terbalik (`1.20.10.in-addr.arpa`, `0.20.10.in-addr.arpa`), dan resolusi rekursif untuk subnet internal (`10.20.0.0/22`) dengan validasi DNSSEC (`dnssec-validation auto`).
    - Tampilan `external`: Khusus otoritatif (`recursion no`) untuk data DMZ yang dapat dilihat publik (`www.example.com`, `mail.example.com` menunjuk ke IP WAN/DMZ) dengan data RFC1918 internal yang disembunyikan.
  - Delegasikan subdomain `lab.corp.example.internal` melalui `NS` + rekatkan catatan `A` ke server nama sekunder/lab (`ns-lab.lab.corp.example.internal`).
- **FR-2 (PKI Internal Dua Tingkat — OpenSSL)**:
  - Membangun **Root CA** offline (`Example Root CA`, RSA 4096-bit atau ECDSA P-384, validitas 10 tahun, `pathlen:1`).
  - Membangun **CA Menengah** (`Example Issuing CA`, ditandatangani oleh Root CA, validitas 5 tahun, `pathlen:0`) dengan CRL Distribution Point (`CDP`) atau ekstensi URL OCSP.
  - Menerbitkan sertifikat server dengan `subjectAltName` (`SAN`) dan `extendedKeyUsage = serverAuth` untuk `ldap.corp.example.internal`, `ns1.corp.example.internal`, dan host web/mail masa depan.
  - Distribusikan sertifikat Root CA ke penyimpanan kepercayaan OS di semua node yang dikelola (`update-ca-certificates` di Debian/Ubuntu, `update-ca-trust` di RHEL).
- **FR-3 (Direktori Terpusat — OpenLDAP)**:
  - Terapkan OpenLDAP (`slapd`) menggunakan `cn=config` (OLC) untuk akhiran `dc=corp,dc=example,dc=internal`.
  - Menerapkan **LDAPS** (TCP/636) dan **StartTLS** (TCP/389) menggunakan sertifikat Menengah yang ditandatangani CA; menolak ikatan sederhana yang tidak terenkripsi (`olcSecurity: ssf=128` atau `tls=1`).
  - Isi `ou=People`, `ou=Groups`, dan `ou=ServiceAccounts` dengan atribut POSIX (`uidNumber`, `gidNumber`, `homeDirectory`, `loginShell`) dan overlay `memberOf` diaktifkan.
  - Konfigurasikan ACL yang ketat sehingga `userPassword` hanya dapat dibaca oleh `self` (tulis) dan `anonymous` (auth), tidak pernah dapat dibaca oleh dunia.
- **FR-4 (Integrasi NSS/PAM Klien Linux — SSSD)**:
  - Konfigurasikan `sssd` di `srv-core-01` dan `srv-core-02` untuk mengautentikasi dan menyelesaikan pengguna/grup POSIX dari `ldaps://ldap.corp.example.internal:636` dengan verifikasi sertifikat TLS penuh (`ldap_tls_reqcert = demand`).
  - Aktifkan `pam_mkhomedir` (atau `oddjob-mkhomedir` di RHEL) untuk pembuatan direktori home otomatis pada login SSH pertama.

### 1.2 Persyaratan Non-Fungsional
- **NFR-1 (Zero Plaintext Credentials)**: Tidak ada pengikatan sederhana LDAP melalui TCP/389 yang tidak terenkripsi tanpa StartTLS.
- **NFR-2 (Sintaks & Integritas Zona)**: Semua konfigurasi BIND9 dan file zona harus melewati `named-checkconf` dan `named-checkzone` tanpa peringatan apa pun sebelum memuat ulang.

---

## 2. Kendala

- **Tanpa Sertifikat Daun yang Ditandatangani Sendiri**: Semua sertifikat layanan harus dirangkai dengan rapi ke `Root CA -> Intermediate CA -> Leaf Cert`.
- **Tidak ada `TLS_REQCERT never` / `ldap_tls_reqcert = allow`**: Menonaktifkan verifikasi sertifikat di `ldap.conf` atau `sssd.conf` adalah kegagalan otomatis.
- **Firewalling**: Perbarui `gw-edge-01` `nftables` untuk mengizinkan DNS (UDP/TCP 53) dan LDAPS (TCP 636) hanya dari VLAN internal resmi.

---

## 3. Arsitektur

```mermaid
flowchart TB
    subgraph PKI["Two-Tier OpenSSL PKI (Offline Root)"]
        ROOT["Example Root CA<br/>(Offline, 10y, pathlen:1)"] -->|Signs| INTER["Example Issuing CA<br/>(5y, pathlen:0)"]
        INTER -->|Signs + SAN| LDAP_CERT["ldap.corp.example.internal"]
        INTER -->|Signs + SAN| WEB_CERT["Future Web/Mail Certs"]
    end

    subgraph CORE["VLAN 10 (MGMT) — Core Services"]
        DNS["ns1.corp.example.internal (10.20.1.10)<br/>BIND9 Split-Horizon + Delegation"]
        LDAP["ldap.corp.example.internal (10.20.1.11)<br/>OpenLDAP (LDAPS :636 + StartTLS :389)"]
    end

    subgraph CLIENTS["Managed Linux Nodes (VLAN 10 / 20)"]
        SSSD["sssd + NSS + PAM<br/>(ldap_tls_reqcert = demand)"]
    end

    ROOT -.->|Trusted in OS CA Store| CLIENTS
    SSSD -->|1. SRV/A Lookup| DNS
    SSSD -->|2. LDAPS :636 + TLS Verify| LDAP
```


---

## 4. Analisis Ketergantungan

| Komponen | Ketergantungan Hulu | Tanggungan Hilir | Dampak Kegagalan |
| :--- | :--- | :--- | :--- |
| **Sinkronisasi Waktu (`chronyd`)** | Proyek 01 NTP | Validitas sertifikat PKI, jabat tangan TLS, DNSSEC | Kemiringan jam menyebabkan kesalahan `certificate is not yet valid` / `expired` |
| **BIND9 (`named`)** | `network-online.target`, `named.conf` | Penemuan SSSD LDAP, semua resolusi nama host | SSSD gagal menyelesaikan `ldap.corp.example.internal` kecuali di-cache |
| **Kepercayaan OpenSSL PKI** | Rooting CA di `/etc/ssl/certs` atau `/etc/pki/ca-trust` | OpenLDAP TLS, verifikasi SSSD `demand` | SSSD menolak sertifikat server LDAP; login terpusat gagal |
| **BukaLDAP (`slapd`)** | Sertifikat/kunci TLS (`openldap` dapat dibaca pengguna), `cn=config` | Klien SSSD, autentikasi Mail/Web masa depan | Login LDAP baru gagal (cache offline SSSD yang ada mungkin bertahan sementara) |

---

## 5. Pedoman Pelaksanaan

### 5.1 BIND9 Split-Horizon & Delegasi
- **Debian/Ubuntu**: `/etc/bind/named.conf.options`, `/etc/bind/named.conf.local` (pengguna `bind`, layanan `named` atau `bind9`)
- **RHEL/Rocky**: `/etc/named.conf`, `/var/named/` (pengguna `named`, layanan `named`)

Tentukan ACL dan tampilan:

```bind
acl "internal-nets" { 10.20.0.0/22; 127.0.0.0/8; };

view "internal" {
    match-clients { internal-nets; };
    recursion yes;
    allow-query { internal-nets; };
    zone "corp.example.internal" {
        type primary;
        file "/etc/bind/zones/db.corp.example.internal";
    };
    zone "1.20.10.in-addr.arpa" {
        type primary;
        file "/etc/bind/zones/db.10.20.1";
    };
};

view "external" {
    match-clients { any; };
    recursion no;
    zone "example.com" {
        type primary;
        file "/etc/bind/zones/db.example.com.ext";
    };
};
```

Di dalam `db.corp.example.internal`, delegasikan `lab.corp.example.internal`:

```bind
lab         IN NS   ns-lab.lab.corp.example.internal.
ns-lab.lab  IN A    10.20.1.50
```

Verifikasi: `named-checkconf` dan `named-checkzone corp.example.internal /etc/bind/zones/db.corp.example.internal`.

### 5.2 PKI OpenSSL Dua Tingkat
1. Buat hierarki direktori (`/opt/pki/{root,intermediate}/{certs,crl,newcerts,private}`, `index.txt`, `serial`).
2. Hasilkan kunci Root CA (`0400`) dan sertifikat yang ditandatangani sendiri dengan `basicConstraints = critical,CA:true,pathlen:1` dan `keyUsage = critical,keyCertSign,cRLSign`.
3. Hasilkan CSR Menengah, tanda tangani dengan Root CA (`v3_intermediate_ca`: `CA:true,pathlen:0`).
4. Tanda tangani sertifikat daun `ldap.corp.example.internal` menggunakan CA Menengah dengan `-extfile` yang berisi:
   ``` ini
   basicConstraints = CA:FALSE
   keyUsage = critical, digitalSignature, keyEncipherment
   extendedKeyUsage = serverAuth
   subjectAltName = DNS:ldap.corp.example.internal,IP:10.20.1.11
   ```
5. Bangun `ldap-fullchain.pem` (`leaf + intermediate`).
6. Instal `root-ca.crt`:
   - **Debian/Ubuntu**: Salin ke `/usr/local/share/ca-certificates/example-root-ca.crt` dan jalankan `update-ca-certificates`.
   - **RHEL/Rocky**: Salin ke `/etc/pki/ca-trust/source/anchors/example-root-ca.crt` dan jalankan `update-ca-trust`.

### 5.3 OpenLDAP (`slapd`) dengan `cn=config` & TLS
- **Debian/Ubuntu**: `apt install slapd ldap-utils` (menggunakan `/etc/ldap/slapd.d`, pengguna `openldap`).
- **RHEL/Rocky**: `dnf install openldap-servers openldap-clients` (atau EPEL/symas-openldap di EL9).
Terapkan TLS LDIF melalui `ldapmodify -Y EXTERNAL -H ldapi:///`:

```ldif
dn: cn=config
changetype: modify
replace: olcTLSCACertificateFile
olcTLSCACertificateFile: /etc/ldap/certs/ca-chain.pem
-
replace: olcTLSCertificateFile
olcTLSCertificateFile: /etc/ldap/certs/ldap.crt
-
replace: olcTLSCertificateKeyFile
olcTLSCertificateKeyFile: /etc/ldap/certs/ldap.key
```

Pastikan `ldap.key` dimiliki `root:openldap` (atau `root:ldap` di RHEL) dengan mode `0640`. Terapkan `olcSecurity: tls=1` pada `olcDatabase={1}mdb,cn=config`.

### 5.4 Klien SSSD (`/etc/sssd/sssd.conf`, mode `0600`)

```ini
[sssd]
services = nss, pam
domains = corp.example.internal

[domain/corp.example.internal]
id_provider = ldap
auth_provider = ldap
ldap_uri = ldaps://ldap.corp.example.internal:636
ldap_search_base = dc=corp,dc=example,dc=internal
ldap_tls_reqcert = demand
ldap_tls_cacert = /etc/ssl/certs/ca-certificates.crt
cache_credentials = true
```

Aktifkan `pam_mkhomedir`: `pam-auth-update --enable mkhomedir` (Debian/Ubuntu) atau `authselect select sssd with-mkhomedir` (RHEL).

---

## 6. Desain Keamanan

- **Kunci Root Offline**: Kunci pribadi Root CA tidak pernah disimpan di `ns1` atau `ldap`; hanya sertifikat Root CA publik yang didistribusikan.
- **Isolasi Split-Horizon**: Kueri DNS eksternal tidak dapat menghitung nama host internal (topologi `ldap.corp.example.internal`, `10.20.1.x`) atau menggunakan `ns1` sebagai penyelesai rekursif terbuka (`recursion no`).
- **Kerahasiaan Pengikatan LDAP**: `olcSecurity: tls=1` mencegah sniffing kredensial bahkan pada VLAN internal.

---

## 7. Rencana Verifikasi

| ID Tes | Sasaran | Perintah / Metode | Kriteria Lulus yang Diharapkan |
| :--- | :--- | :--- | :--- |
| **V-01** | Konfigurasi BIND9 | `named-checkconf -z` | Kode keluar 0; semua zona sarat dengan serial |
| **V-02** | Split-Horizon | `dig @10.20.1.10 ldap.corp.example.internal` dari `VLAN 20` vs `external` IP | Resolusi internal `10.20.1.11`; pengembalian eksternal `REFUSED` atau `NXDOMAIN` |
| **V-03** | Delegasi Subdomain | `dig @10.20.1.10 +trace lab.corp.example.internal` | Menampilkan referral `NS` + lem `A` ke `10.20.1.50` |
| **V-04** | Rantai PKI | `openssl verify -CAfile root.crt -untrusted inter.crt ldap.crt` | `ldap.crt: OK` |
| **V-05** | Jabat Tangan LDAPS | `openssl s_client -connect ldap.corp.example.internal:636 -verify_return_error` | `Verify return code: 0 (ok)` |
| **V-06** | Penolakan Teks Biasa | `ldapwhoami -x -H ldap://10.20.1.11 -D "uid=jdoe,ou=People,dc=corp,dc=example,dc=internal" -W` | Ditolak dengan `Confidentiality required (13)` |
| **V-07** | SSSD & NSS/PAM | `getent passwd jdoe` dan `ssh jdoe@srv-core-01` | UID/GID terselesaikan; direktori home dibuat secara otomatis saat login |

---

## 8. Pengujian Kegagalan

### Kesalahan 1: Rantai Menengah PKI Rusak di OpenLDAP
- **Injeksi**: Konfigurasikan `olcTLSCertificateFile` hanya dengan sertifikat daun (tanpa CA Menengah) sementara klien hanya mempercayai CA Root.
- **Diagnostik**: `openssl s_client -connect ldap.corp.example.internal:636` mengembalikan `Verify return code: 21 (unable to verify the first certificate)` -> Log `sssd` `TLS: certificate verification failed` -> perbaiki dengan menyediakan rantai penuh atau `olcTLSCACertificateFile`.

### Kesalahan 2: Izin Kunci Pribadi Tidak Dapat Dibaca
- **Injeksi**: `chmod 0600 /etc/ldap/certs/ldap.key` dimiliki oleh `root:root`.
- **Diagnostik**: `slapd` gagal memulai atau menolak TLS -> `journalctl -u slapd` menunjukkan `main: TLS init def ctx failed: -1` -> memperbaiki kepemilikan ke mode `root:openldap` `0640`.

### Kesalahan 3: BIND9 Lihat Bug Pemesanan / Klien Pencocokan
- **Injeksi**: Tempatkan `view "external" { match-clients { any; }; }` *sebelum* `view "internal"`.
- **Diagnostik**: Klien internal menekan tampilan `external` terlebih dahulu dan mendapatkan `REFUSED` pada kueri rekursif -> periksa urutan tampilan `named.conf` (`match-clients` paling spesifik terlebih dahulu).

---

## 9. Persyaratan Dokumentasi

1. **Zona DNS & Tabel Delegasi**: Semua zona maju/mundur, konvensi serial SOA (`YYYYMMDDnn`), dan catatan NS yang didelegasikan.
2. **Inventaris Sertifikat PKI**: Subjek, SAN, nomor seri, CA penerbit, tanggal kedaluwarsa, dan kebijakan CRL/OCSP.
3. **Skema DIT LDAP & Peta ACL**: Diagram pohon aturan `dc=corp,dc=example,dc=internal` dan `olcAccess`.

---

## 10. Kriteria Evaluasi

| Kriteria | Berat | Tingkat Penilaian | Lulus Standar |
| :--- | :--- | :--- | :--- |
| BIND9 Split-Horizon, PTR, & Delegasi | 30% | Tingkat 3–4 | `named-checkconf` bersih; tampilan internal vs eksternal diverifikasi melalui `dig` |
| PKI OpenSSL Dua Tingkat & Toko Kepercayaan | 25% | Tingkat 3 | `openssl verify` lolos; Root CA tepercaya di seluruh sistem tanpa `-k` |
| Penegakan OpenLDAP `cn=config`, ACL, & TLS | 25% | Tingkat 3–4 | LDAPS/StartTLS terverifikasi; ikatan sederhana yang tidak terenkripsi ditolak |
| Integrasi SSSD & Pemulihan Kesalahan | 20% | Tingkat 3–4 | Login `getent` + SSH berfungsi; Kesalahan PKI/tampilan/izin didiagnosis |
