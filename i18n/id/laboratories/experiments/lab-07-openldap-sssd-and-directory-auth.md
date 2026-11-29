---
i18n:
  source: laboratories/experiments/lab-07-openldap-sssd-and-directory-auth.md
  source_hash: 240f10a559d8
  status: translated
---

# Lab 07: OpenLDAP (`cn=config`), Direktori DIT, StartTLS/LDAPS, dan Otentikasi SSSD/PAM

## 1. Tujuan

Rancang, terapkan, dan perkuat direktori identitas terpusat menggunakan OpenLDAP (`slapd`) dengan `cn=config` (`OLC`) dinamis, Pohon Informasi Direktori hierarki (DIT), hamparan `memberOf` dan `refint`, dan enkripsi transportasi StartTLS/LDAPS. Integrasikan host klien Linux menggunakan SSSD (`sssd-ldap`), NSS (`nsswitch.conf`), dan PAM (`pam_sss.so`, `pam_mkhomedir.so`) sehingga pengguna direktori dapat mengautentikasi melalui SSH dan `su` dengan pembuatan direktori home otomatis dan kontrol akses berbasis grup. Terakhir, masukkan dan diagnosis kegagalan kepercayaan LDAP ACL, skema, dan TLS secara sistematis.

---

## 2. Pengetahuan yang Dibutuhkan

- **Dasar-Dasar & Identitas Linux**: POSIX UID/GID, `/etc/passwd`, `/etc/group`, `/etc/nsswitch.conf`, pemesanan tumpukan PAM (`auth`, `account`, `password`, `session`).
- **X.509 & TLS**: Kunci pribadi, Permintaan Penandatanganan Sertifikat (CSR), penandatanganan CA internal, Nama Alternatif Subjek (SAN), dan verifikasi penyimpanan kepercayaan.
- **Teori Layanan Direktori**: Model data X.500/LDAPv3 (RFC 4510–4519), Nama Terhormat (DN), Nama Terbedakan Relatif (RDN), Kelas objek (`structural`, `auxiliary`), atribut, sintaksis LDIF, dan Daftar Kontrol Akses (ACL).
- **Jaringan**: Port TCP `389` (LDAP + StartTLS) dan `636` (LDAPS), resolusi maju/mundur DNS.

---

## 3. Prasyarat

- Penyelesaian DNS internal fungsional `sea.lab` (atau entri `/etc/hosts` jika berjalan mandiri).
- Sertifikat CA Root/Perantara internal (`ca.crt`) dan keypair server bertanda tangan (`ldap01.sea.lab.crt`, `ldap01.sea.lab.key`) dengan SAN `DNS:ldap01.sea.lab` dan `IP:10.20.10.20`.
- Hak istimewa root atau `sudo` di kedua mesin virtual lab.

---

## 4. Lingkungan

| Komponen | Spesifikasi |
| :--- | :--- |
| **Virtualisasi** | KVM/QEMU + libvirt (atau VirtualBox/Vagrant) |
| **OS Utama (Server)** | Debian 12 (Kutu Buku) atau Ubuntu 24.04 LTS — `slapd` 2.5+ |
| **OS Utama (Klien)** | Debian 12 / Ubuntu 24.04 LTS (catatan RHEL 9 / Rocky 9 disediakan) |
| **Hitung** | 2 vCPU, RAM 2 GB per VM |
| **Domain** | `sea.lab` (`dc=sea,dc=lab`) |

> [!CATATAN]
> **Perbedaan Distribusi**: Debian/Ubuntu mengemas OpenLDAP sebagai `slapd` dengan `ldap-utils`, menyimpan `cn=config` di `/etc/ldap/slapd.d` dan data di `/var/lib/ldap` di bawah pengguna `openldap`. RHEL/Rocky 9 menghapus `openldap-servers` dari repositori dasar (tersedia melalui EPEL/Symas), menggunakan `/etc/openldap/slapd.d` di bawah pengguna `ldap`, dan mengonfigurasi SSSD melalui `authselect select sssd with-mkhomedir`.

---

## 5. Topologi Jaringan

```mermaid
flowchart LR
    subgraph Client_Net["Management / Client Subnet (10.20.20.0/24)"]
        CLI["app01.sea.lab<br/>10.20.20.10<br/>SSSD + NSS + PAM"]
    end

    subgraph Core_Net["Identity / Core Subnet (10.20.10.0/24)"]
        RTR["gw01.sea.lab<br/>10.20.10.1 / 10.20.20.1"]
        LDAP["ldap01.sea.lab<br/>10.20.10.20<br/>slapd :389 (StartTLS) / :636 (LDAPS)"]
        DNS["dns01.sea.lab<br/>10.20.10.10<br/>Bind9 / Unbound"]
    end

    CLI <-->|"TCP/389 StartTLS, TCP/636 LDAPS"| RTR
    RTR <--> LDAP
    CLI -.->|"UDP/53 DNS"| DNS
    LDAP -.->|"UDP/53 DNS"| DNS
```

```text
+-------------------+          +-------------------+          +-------------------+
|  app01.sea.lab    |          |   gw01.sea.lab    |          |  ldap01.sea.lab   |
|  10.20.20.10/24   +--------->+ .20.1   |   .10.1 +--------->+  10.20.10.20/24   |
|  SSSD / PAM / NSS |  TCP 389 |  Router / Firewall|  TCP 636 |  slapd (cn=config)|
+-------------------+          +-------------------+          +-------------------+
```


---

## 6. Paket Pengalamatan & Penamaan IP

| Nama Host (FQDN) | Alamat IPv4 | Awalan | Gerbang | Peran |
| :--- | :--- | :--- | :--- | :--- |
| `ldap01.sea.lab` | `10.20.10.20` | `/24` | `10.20.10.1` | Server Direktori OpenLDAP |
| `app01.sea.lab` | `10.20.20.10` | `/24` | `10.20.20.1` | Klien SSSD/PAM Linux |
| `dns01.sea.lab` | `10.20.10.10` | `/24` | `10.20.10.1` | DNS Resmi (`sea.lab`) |

---

## 7. Status Sistem Awal

- Kedua VM memiliki konektivitas jaringan, jam tersinkronisasi (`chronyd` atau `systemd-timesyncd`), dan `/etc/hosts` atau resolusi DNS untuk `ldap01.sea.lab` dan `app01.sea.lab`.
- Pada `ldap01.sea.lab`, `/etc/ssl/sea-ca/ca.crt`, `/etc/ldap/tls/ldap01.sea.lab.crt`, dan `/etc/ldap/tls/ldap01.sea.lab.key` dipentaskan (atau dihasilkan selama Tugas 1).
- Tidak ada pengguna direktori di `/etc/passwd` di `app01.sea.lab` (khususnya, `alice` dan `bob` **tidak boleh** menjadi pengguna lokal).

---

## 8. Tugas Implementasi

### Tugas 1: Instal OpenLDAP (`slapd`) dan Stage TLS Material di `ldap01.sea.lab`

1. Instal paket secara non-interaktif dan atur akhiran dasar `dc=sea,dc=lab`:
   ``` pesta
   sudo pembaruan apt-get
   sudo DEBIAN_FRONTEND=apt-get install noninteraktif -y slapd ldap-utils
   sudo dpkg-reconfigure -f slapd noninteraktif || benar
   ```
   *(Jika `slapd` ditetapkan secara default ke domain lain, konfigurasikan ulang secara interaktif dengan `sudo dpkg-reconfigure slapd`, atur domain DNS `sea.lab`, organisasi `SEA Lab`, backend database `MDB`, dan kata sandi admin.)*

2. Pastikan sertifikat TLS memiliki kepemilikan yang ketat sehingga `openldap` dapat membaca kunci privat tanpa memaparkannya ke world-read:
   ``` pesta
   sudo mkdir -p /etc/ldap/tls
   # Dengan asumsi ca.crt, ldap01.sea.lab.crt, ldap01.sea.lab.key disalin ke /etc/ldap/tls/
   sudo chown -R root:openldap /etc/ldap/tls
   sudo chmod 0750 /etc/ldap/tls
   sudo chmod 0640 /etc/ldap/tls/ldap01.sea.lab.key
   sudo chmod 0644 /etc/ldap/tls/ldap01.sea.lab.crt /etc/ldap/tls/ca.crt
   ```

3. Konfigurasikan `cn=config` untuk TLS dan aktifkan `ldaps:///` bersama `ldap:///`:
   Buat `tls-config.ldif`:
   ```ldif
   dn: cn=konfigurasi
   tipe perubahan: modifikasi
   ganti: olcTLSCACertificateFile
   olcTLSCACertificateFile: /etc/ldap/tls/ca.crt
   -
   ganti: olcTLSCertificateFile
   olcTLSCertificateFile: /etc/ldap/tls/ldap01.sea.lab.crt
   -
   ganti: olcTLSCertificateKeyFile
   olcTLSCertificateKeyFile: /etc/ldap/tls/ldap01.sea.lab.key
   -
   ganti: olcTLSProtocolMin
   olcTLSProtocolMin: 3.3
   ```
   Terapkan melalui `LDAPI` (auth `EXTERNAL` SASL sebagai root):
   ``` pesta
   sudo ldapmodify -Y EKSTERNAL -H ldapi:/// -f tls-config.ldif
   ```
   Perbarui `/etc/default/slapd` jadi `SLAPD_SERVICES="ldap:/// ldapi:/// ldaps:///"` dan mulai ulang `slapd`:
   ``` pesta
   sudo sed -i 's|^SLAPD_SERVICES=.*|SLAPD_SERVICES="ldap:/// ldapi:/// ldaps:///"|' /etc/default/slapd
   sudo systemctl restart slapd
   ```

### Tugas 2: Mengaktifkan Overlay `memberOf` dan `refint`

Keanggotaan grup terbalik (`memberOf`) memungkinkan SSSD dan aplikasi menanyakan grup pengguna langsung dari entri pengguna, sementara `refint` mencegah DN anggota yang menggantung saat pengguna dihapus atau diganti namanya.

1. Periksa modul yang sedang dimuat:
   ``` pesta
   sudo ldapsearch -Y EKSTERNAL -H ldapi:/// -b cn=config "(objectClass=olcModuleList)"
   ```
2. Buat `overlays.ldif` (sesuaikan `cn=module{0}` jika ada daftar modul lain):
   ```ldif
   dn: cn=modul{0},cn=config
   tipe perubahan: modifikasi
   tambahkan: olcModuleLoad
   olcModuleLoad: anggotaof
   olcModuleLoad: menyempurnakan

   dn: olcOverlay=memberof,olcDatabase={1}mdb,cn=config
   kelas objek: olcOverlayConfig
   Kelas objek: olcMemberOf
   olcOverlay: memberof
   olcMemberOfDangling: abaikan
   olcMemberOfRefInt: BENAR
   olcMemberOfGroupOC: groupOfNames
   olcMemberOfMemberAD: anggota
   olcMemberOfMemberOfAD: anggota

   dn: olcOverlay=refint,olcDatabase={1}mdb,cn=config
   kelas objek: olcOverlayConfig
   kelas objek: olcRefintConfig
   olcOverlay: menyempurnakan
   olcRefintAttribute: anggota dari pemilik manajer anggota
   ```
   Terapkan:
   ``` pesta
   sudo ldapmodify -Y EKSTERNAL -H ldapi:/// -f overlay.ldif
   ```

### Tugas 3: Menerapkan ACL Aman di `olcDatabase={1}mdb,cn=config`

Pastikan `userPassword` tidak pernah dapat dibaca secara anonim, pengguna dapat memperbarui kata sandi mereka sendiri, dan akun pengikat SSSD khusus (`cn=sssd-bind,ou=ServiceAccounts,dc=sea,dc=lab`) dapat membaca atribut direktori (tidak termasuk `userPassword`).

Buat `acls.ldif`:

```ldif
dn: olcDatabase={1}mdb,cn=config
changetype: modify
replace: olcAccess
olcAccess: {0}to attrs=userPassword,shadowLastChange
  by self write
  by dn="cn=admin,dc=sea,dc=lab" write
  by anonymous auth
  by * none
olcAccess: {1}to dn.base=""
  by * read
olcAccess: {2}to *
  by dn="cn=admin,dc=sea,dc=lab" write
  by dn="cn=sssd-bind,ou=ServiceAccounts,dc=sea,dc=lab" read
  by self read
  by users read
  by * none
```

Terapkan:

```bash
sudo ldapmodify -Y EXTERNAL -H ldapi:/// -f acls.ldif
```


### Tugas 4: Mengisi Pohon Informasi Direktori (DIT)

Buat `dit-base.ldif` yang berisi OU, akun pengikat SSSD, pengguna POSIX (`inetOrgPerson` + `posixAccount` + `shadowAccount`), dan `groupOfNames` + `posixGroup` (atau grup yang kompatibel dengan RFC2307bis; perhatikan bahwa standar Debian `nis.schema` mendefinisikan `posixGroup` sebagai `STRUCTURAL`, yang bertentangan dengan `groupOfNames` kecuali skema `rfc2307bis` dimuat—oleh karena itu gunakan `posixGroup` untuk POSIX GID dan `groupOfNames` di bawah `ou=Roles` untuk `memberOf`, ATAU gunakan `gidNumber` pada pengguna + `groupOfNames` dengan `memberOf`).

Buat `dit-base.ldif`:

```ldif
dn: ou=People,dc=sea,dc=lab
objectClass: organizationalUnit
ou: People

dn: ou=Groups,dc=sea,dc=lab
objectClass: organizationalUnit
ou: Groups

dn: ou=Roles,dc=sea,dc=lab
objectClass: organizationalUnit
ou: Roles

dn: ou=ServiceAccounts,dc=sea,dc=lab
objectClass: organizationalUnit
ou: ServiceAccounts

dn: cn=sssd-bind,ou=ServiceAccounts,dc=sea,dc=lab
objectClass: simpleSecurityObject
objectClass: organizationalRole
cn: sssd-bind
userPassword: {SSHA}REPLACE_WITH_SLAPPASSWD_HASH
description: Read-only bind account for SSSD clients

dn: cn=devs,ou=Groups,dc=sea,dc=lab
objectClass: posixGroup
cn: devs
gidNumber: 10000

dn: uid=alice,ou=People,dc=sea,dc=lab
objectClass: inetOrgPerson
objectClass: posixAccount
objectClass: shadowAccount
cn: Alice Engineer
sn: Engineer
givenName: Alice
uid: alice
uidNumber: 10001
gidNumber: 10000
homeDirectory: /home/alice
loginShell: /bin/bash
mail: alice@sea.lab
userPassword: {SSHA}REPLACE_WITH_SLAPPASSWD_HASH

dn: uid=bob,ou=People,dc=sea,dc=lab
objectClass: inetOrgPerson
objectClass: posixAccount
objectClass: shadowAccount
cn: Bob Operator
sn: Operator
givenName: Bob
uid: bob
uidNumber: 10002
gidNumber: 10000
homeDirectory: /home/bob
loginShell: /bin/bash
mail: bob@sea.lab
userPassword: {SSHA}REPLACE_WITH_SLAPPASSWD_HASH

dn: cn=ssh-allowed,ou=Roles,dc=sea,dc=lab
objectClass: groupOfNames
cn: ssh-allowed
member: uid=alice,ou=People,dc=sea,dc=lab
```

Hasilkan hash `{SSHA}` menggunakan `slappasswd`, ganti placeholder, dan muat LDIF melalui StartTLS:

```bash
ldapadd -ZZ -H ldap://ldap01.sea.lab -D "cn=admin,dc=sea,dc=lab" -W -f dit-base.ldif
```


### Tugas 5: Konfigurasi SSSD, NSS, dan PAM di `app01.sea.lab`

1. Instal utilitas klien SSSD dan LDAP:
   ``` pesta
   sudo pembaruan apt-get
   sudo apt-get install -y sssd sssd-ldap libnss-sss libpam-sss ldap-utils
   ```
2. Instal sertifikat CA internal ke dalam penyimpanan kepercayaan sistem:
   ``` pesta
   sudo cp ca.crt /usr/local/share/ca-certificates/sea-ca.crt
   sudo perbarui-ca-sertifikat
   ```
   *(RHEL/Rocky: salin ke `/etc/pki/ca-trust/source/anchors/sea-ca.crt` dan jalankan `sudo update-ca-trust`.)*

3. Buat `/etc/sssd/sssd.conf` dengan izin `0600` yang ketat (SSSD menolak untuk memulai jika dapat dibaca oleh dunia/grup):
   ``` ini
   [sssd]
   config_file_version = 2
   jasa = nss, pam
   domain = sea.lab

   [tidak]
   filter_groups = akar
   filter_users = akar

   [pam]

   [domain/sea.lab]
   id_provider = ldap
   auth_provider = ldap
   chpass_provider = ldap
   access_provider = ldap

   ldap_uri = ldaps://ldap01.sea.lab:636
   ldap_search_base = dc=laut,dc=lab
   ldap_user_search_base = ou=Orang,dc=laut,dc=lab
   ldap_group_search_base = ou=Grup,dc=laut,dc=lab

ldap_default_bind_dn = cn=sssd-bind,ou=Akun Layanan,dc=laut,dc=lab
   ldap_default_authtok_type = kata sandi
   ldap_default_authtok = SSSD_BIND_PLAINTEXT_PASSWORD

   ldap_id_use_start_tls = salah
   ldap_tls_reqcert = permintaan
   ldap_tls_cacert = /etc/ssl/certs/ca-certificates.crt

   ldap_access_filter = (memberOf=cn=ssh-diizinkan,ou=Peran,dc=laut,dc=lab)
   cache_credentials = benar
   menghitung = salah
   ```
   Tetapkan izin dan aktifkan `pam_mkhomedir`:
   ``` pesta
   sudo chmod 0600 /etc/sssd/sssd.conf
   sudo chown root:root /etc/sssd/sssd.conf
   sudo pam-auth-update --aktifkan mkhomedir
   sudo systemctl aktifkan --sekarang sssd
   ```

---

## 9. Perilaku yang Diharapkan

- `slapd` mendengarkan di `0.0.0.0:389` (StartTLS) dan `0.0.0.0:636` (LDAPS).
- `ldapsearch` anonim tidak dapat membaca `userPassword` atau entri pengguna di bawah `ou=People,dc=sea,dc=lab`.
- Meminta `uid=alice,ou=People,dc=sea,dc=lab` mengembalikan atribut operasional `memberOf: cn=ssh-allowed,ou=Roles,dc=sea,dc=lab`.
- Pada `app01.sea.lab`, `getent passwd alice` dan `id alice` diselesaikan melalui SSSD tanpa entri `/etc/passwd` lokal.
- `alice` dapat melakukan SSH ke `app01.sea.lab` dan `/home/alice` secara otomatis dibuat pada login pertama; `bob` ditolak oleh `ldap_access_filter` karena `bob` tidak ada di `cn=ssh-allowed,ou=Roles,dc=sea,dc=lab`.

---

## 10. Prosedur Verifikasi

Jalankan pemeriksaan ini dari `app01.sea.lab`:

1. **Verifikasi sertifikat TLS & StartTLS / LDAPS**:
   ``` pesta
   openssl s_client -hubungkan ldap01.sea.lab:636 -CAfile /etc/ssl/certs/ca-certificates.crt </dev/null | grep -E "Verifikasi kode pengembalian|subjek="
   # Diharapkan: Verifikasi kode pengembalian: 0 (ok)
   ```
2. **Verifikasi atribut operasional `memberOf`**:
   ``` pesta
   ldapsearch -H ldaps://ldap01.sea.lab -D "cn=sssd-bind,ou=ServiceAccounts,dc=sea,dc=lab" -W \
     -b "uid=alice,ou=Orang,dc=laut,dc=lab" "(objectClass=*)" uid memberOf
   ```
   Output yang diharapkan meliputi:
   ```teks
   uid: alice
   memberOf: cn=ssh-diizinkan,ou=Peran,dc=laut,dc=lab
   ```
3. **Verifikasi resolusi NSS melalui SSSD**:
   ``` pesta
   dapatkan sandi alice
   # Diharapkan: alice:*:10001:10000:Alice Engineer:/home/alice:/bin/bash
   nama alice
   # Diharapkan: uid=10001(alice) gid=10000(devs) groups=10000(devs)
   ```
4. **Verifikasi autentikasi PAM & kontrol akses**:
   ``` pesta
   ssh alice@app01.sea.lab 'pwd && ls -ld /home/alice'
   # Diharapkan: /home/alice dibuat secara otomatis
   ssh bob@app01.sea.lab
   # Diharapkan: Koneksi ditutup / Izin ditolak (fase akun PAM gagal)
   ```

---

## 11. Skenario Kegagalan yang Disengaja

### Kegagalan 1: Akses Baca SSSD Pemblokiran ACL yang Membatasi
- **Injeksi**: Pada `ldap01.sea.lab`, ubah `olcAccess: {2}` pada `olcDatabase={1}mdb,cn=config` untuk menghapus `by dn="cn=sssd-bind,ou=ServiceAccounts,dc=sea,dc=lab" read`, sehingga hanya menyisakan `by self read by * none`.
- **Gejala**: `getent passwd alice` tidak mengembalikan apa pun (setelah `sss_cache -E`), dan `ssh alice@app01.sea.lab` gagal dengan `Invalid user alice` di `/var/log/auth.log`.
- **Alur Kerja Diagnostik**:
  1. Hapus cache SSSD: `sudo sss_cache -E` dan uji `getent passwd alice`.
  2. Aktifkan `debug_level = 6` di `[domain/sea.lab]` di `/etc/sssd/sssd.conf`, mulai ulang `sssd`, dan periksa `/var/log/sssd/sssd_sea.lab.log` (mengungkapkan `0 entries found` untuk basis pencarian).
  3. Uji DN pengikatan yang tepat secara manual dengan `ldapsearch -H ldaps://ldap01.sea.lab -D "cn=sssd-bind,..." -W -b "ou=People,dc=sea,dc=lab"` — mengembalikan hasil kosong (`result: 0 Success`, `numEntries: 0`).
  4. Periksa `olcAccess` pada `ldap01.sea.lab` (`slapcat -n 0 | grep -A10 olcAccess`) dan pulihkan aturan baca `sssd-bind`.

### Kegagalan 2: Pelanggaran Skema (Konflik `structuralObjectClass`)
- **Injeksi**: Mencoba menambahkan entri grup yang menggabungkan `objectClass: groupOfNames` dan `objectClass: posixGroup` saat menggunakan `nis.schema` standar.
- **Gejala**: `ldapadd` gagal dengan `ldap_add: Object class violation (65) additional info: invalid structural object class chain (groupOfNames/posixGroup)`.
- **Alur Kerja Diagnostik**:
  1. Baca kode hasil LDAP `65 (Object class violation)` dan `additional info`.
  2. Kueri `cn=subschema` (`ldapsearch -x -s base -b cn=subschema objectClasses`) untuk mengonfirmasi bahwa `groupOfNames` dan `posixGroup` didefinisikan sebagai `STRUCTURAL`.
  3. Pisahkan grup POSIX (`ou=Groups`) dari grup peran `groupOfNames` (`ou=Roles`), atau muat skema `rfc2307bis` di mana `posixGroup` adalah `AUXILIARY`.

### Kegagalan 3: Ketidakcocokan CA / Nama Host SAN Tidak Tepercaya
- **Injeksi**: Ubah `ldap_uri = ldaps://10.20.10.20:636` ketika sertifikat tidak memiliki IP SAN, atau hapus `sea-ca.crt` dan jalankan `update-ca-certificates`.
- **Gejala**: SSSD memasuki mode offline (`Backend is currently offline`), `id alice` gagal, dan `/var/log/sssd/sssd_sea.lab.log` mencatat `TLS: hostname does not match CN in peer certificate` atau `self-signed certificate in certificate chain`.
- **Alur Kerja Diagnostik**:
  1. Uji langsung dengan `LDAPTLS_CACERT=/etc/ssl/certs/ca-certificates.crt ldapwhoami -H ldaps://10.20.10.20:636 -d 1`.
  2. Periksa SAN sertifikat melalui `openssl s_client -connect 10.20.10.20:636 </dev/null 2>/dev/null | openssl x509 -noout -text | grep -A1 "Subject Alternative Name"`.
  3. Pulihkan FQDN di `ldap_uri` atau tambahkan kembali sertifikat CA.

---

## 12. Pemecahan masalah

Ikuti urutan diagnostik berlapis:
1. **Jaringan & DNS**: `getent hosts ldap01.sea.lab`, `nc -zv ldap01.sea.lab 636`.
2. **Jabat Tangan TLS**: `openssl s_client -connect ldap01.sea.lab:636 -CAfile /etc/ssl/certs/ca-certificates.crt`.
3. **Pengikatan & Pencarian LDAP**: `ldapsearch -H ldaps://ldap01.sea.lab -D "cn=sssd-bind,..." -W -b "ou=People,dc=sea,dc=lab" "(uid=alice)"`.
4. **SSSD Daemon & Cache**: `sudo sssctl domain-status sea.lab`, `sudo sssctl user-checks alice`, periksa `/var/log/sssd/sssd_sea.lab.log`.
5. **NSS & PAM**: Verifikasi `passwd: files systemd sss` di `/etc/nsswitch.conf` dan `pam_sss.so` di `/etc/pam.d/common-auth` / `common-account`.

---

## 13. Bersihkan dan Reset

- **Pada `app01.sea.lab`**:
  ``` pesta
  sudo systemctl menghentikan sssd
  sudo rm -rf /var/lib/sss/db/* /etc/sssd/sssd.conf /home/alice
  ```
- **Pada `ldap01.sea.lab`**:
  ``` pesta
  sudo systemctl berhenti menampar
  sudo apt-get purge -y slapd ldap-utils
  sudo rm -rf /etc/ldap/slapd.d /var/lib/ldap /etc/ldap/tls
  ```

---

## 14. Tantangan Penyuluhan

1. **Replikasi Multi-Penyedia (`syncrepl`)**: Terapkan `ldap02.sea.lab` (`10.20.10.21`) dengan `olcSyncRepl` dalam mode `refreshAndPersist` dan konfigurasikan SSSD `ldap_uri = ldaps://ldap01.sea.lab, ldaps://ldap02.sea.lab` untuk failover.
2. **Hamparan Kebijakan Kata Sandi (`ppolicy`)**: Aktifkan `ppolicy` di `cn=config` untuk menerapkan panjang kata sandi minimum, riwayat, dan penguncian akun setelah 5 pengikatan gagal.
3. **Penyimpanan Kunci Publik SSH**: Tambahkan skema `openssh-lpk` (`ldapPublicKey`) sehingga OpenSSH mengambil `sshPublicKey` melalui `AuthorizedKeysCommand /usr/bin/sss_ssh_authorizedkeys`.
