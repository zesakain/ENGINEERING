---
i18n:
  source: subjects/ldap/f5-ldap-openldap-identity.md
  source_hash: 706608cf9738
  status: translated
---

# F5: Layanan Direktori, LDAP, OpenLDAP, dan Identitas Perusahaan

> **Domain**: F — Identitas, Email, dan Infrastruktur Web  
> **Modul**: F5  
> **Status**: Selesai  
> **Prasyarat**: A1 (Arsitektur & Kernel Linux), B2 (DNS & Resolusi Nama), C1 (Sistem & Manajemen Layanan), D1 (TLS/PKI & Kriptografi)

---

## 1. Pendahuluan dan Definisi Masalah

### 1.1 Apa Itu Layanan Direktori?
**Layanan direktori** adalah database terdistribusi khusus, hierarkis, dan dioptimalkan untuk dibaca yang dirancang untuk menyimpan, mengatur, dan mengambil atribut deskriptif tentang entitas—pengguna, grup, host, layanan, kunci kriptografi, printer, dan objek kebijakan—di seluruh jaringan perusahaan.

Anggaplah layanan direktori sebagai **buku telepon resmi dan bagan organisasi** dari suatu infrastruktur, kecuali setiap entri diketik secara ketat berdasarkan skema formal, diindeks untuk pencarian sub-milidetik, dan dilindungi oleh kontrol akses yang sangat ketat.

### 1.2 Masalah Terpecahkan
Pada satu host Linux yang terisolasi, identitas berada dalam file teks datar: `/etc/passwd` (akun), `/etc/group` (keanggotaan grup), dan `/etc/shadow` (hash kata sandi). Segera setelah sebuah organisasi tumbuh melampaui segelintir host, file datar gagal dalam empat sumbu:

1. **Fragmentasi identitas ($O(N \times M)$ manajemen)**: Membuat, memperbarui, atau mencabut pengguna di server $M$ memerlukan mutasi salinan independen `/etc/passwd` $M$. Ketika seorang insinyur meninggalkan perusahaan, kehilangan satu host pun akan meninggalkan pintu belakang yang aktif.
2. **Penyimpangan otorisasi**: Keanggotaan grup (`sudo`, `docker`, `developers`) dan pemetaan numerik `uidNumber`/`gidNumber` berbeda antar host, melanggar kepemilikan file NFS dan batasan hak istimewa yang konsisten.
3. **Tidak ada autentikasi terpusat atau penegakan kebijakan**: Kompleksitas kata sandi, masa berlaku, penguncian akun setelah upaya gagal, dan pencatatan audit tidak dapat diterapkan secara seragam di seluruh file `/etc/shadow` yang berdiri sendiri.
4. **Mengapa bukan RDBMS SQL untuk keperluan umum?**: Basis data relasional (PostgreSQL, MariaDB) dirancang untuk **OLTP**—gabungan multi-tabel yang kompleks, skema ad-hoc arbitrer, dan penulisan transaksional frekuensi tinggi. Beban kerja identitas perusahaan adalah kebalikannya: **rasio baca-tulis 100:1 hingga 10.000:1**, secara alami bersifat hierarkis (Organisasi → Departemen → Pengguna), dan memerlukan protokol OS/aplikasi standar, bukan skema SQL khusus per aplikasi.

### 1.3 Alternatif dan Motivasi Sejarah
| Mekanisme | Kekuatan | Kelemahan | Lingkup Khas |
| :--- | :--- | :--- | :--- |
| `/etc/passwd` + `/etc/shadow` | Ketergantungan jaringan nol; bekerja dalam pemulihan pengguna tunggal | Tidak ada sentralisasi; $O(N)$ manajemen host; tidak ada kebijakan penguncian | Host tunggal / fallback root darurat |
| NIS / YP (Halaman Kuning) | Peta datar sederhana (`passwd.byname`) | Lalu lintas jaringan Cleartext, tidak ada hierarki, keamanan lemah | Unix Lama (usang) |
| **LDAP (OpenLDAP / 389-DS / IKLAN)** | Protokol standar (RFC 4511), DIT hierarkis, skema yang dapat diperluas, ACL terperinci, TLS/SASL | Kurva pembelajaran skema/ACL; konsistensi akhir dalam replikasi asinkron | Enterprise Unix/Linux, mail, VPN, penyimpanan dukungan SSO |
| RDBMS (PostgreSQL) | Transaksi ACID, gabungan SQL yang kaya | Non-standar untuk OS NSS/PAM; tidak ada DIT asli atau model rujukan | Tabel pengguna khusus aplikasi |
| IdP Cloud (OIDC/SAML) | Federasi SSO browser di seluruh SaaS | Membutuhkan alur HTTP/browser; masih mengandalkan LDAP/AD/penyimpanan lokal untuk POSIX/SSH | Federasi SSO & SaaS Web |

---

## 2. Sejarah dan Terminologi

### 2.1 Evolusi
- **X.500 (1988, ITU-T / ISO)**: Standar direktori OSI global asli yang menggunakan **DAP** (Directory Access Protocol) melalui tumpukan jaringan OSI 7 lapis penuh. Kompleksitas ASN.1/OSI DAP membuatnya terlalu berat untuk stasiun kerja desktop dan jaringan TCP/IP.
- **D-DAP / LDAPv1 (1993, RFC 1487)**: Dibuat di Universitas Michigan (Tim Howes, Steve Kille, dkk.) sebagai gerbang TCP/IP ringan ("DAP Ringan") yang menerjemahkan permintaan klien ke server X.500.
- **LDAPv2 (1995, RFC 1777)**: Berevolusi menjadi server direktori mandiri (`slapd`) tanpa memerlukan X.500 di bawahnya. Tidak digunakan lagi oleh RFC 3494 karena tidak memiliki pengkodean UTF-8, ekstensibilitas protokol, dan StartTLS.
- **LDAPv3 (1997 / revisi 2006, RFC 4510–4519)**: Standar modern. Memperkenalkan string UTF-8 wajib, autentikasi **SASL**, **StartTLS**, rujukan, kontrol, operasi yang diperluas, dan penemuan skema yang menggambarkan dirinya sendiri melalui `cn=Subschema`.
- **OpenLDAP (1998–Sekarang)**: Implementasi referensi sumber terbuka yang diambil dari basis kode `slapd` Universitas Michigan. OpenLDAP modern (2.4/2.5/2.6) dilengkapi mesin penyimpanan **LMDB** (`back-mdb`) yang dipetakan memori dan **Konfigurasi On-Line** (`cn=config`) langsung.

### 2.2 Arsitektur Pohon Informasi Direktori dan Skema

Daripada menghafal akronim yang terisolasi, selidikilah bagaimana LDAP memodelkan identitas perusahaan sebagai basis data hierarkis berorientasi objek:
- **Pohon Informasi Direktori (`DIT`)**: Berbeda dengan basis data relasional yang menyimpan rekaman dalam tabel datar, LDAP mengatur entri ke dalam pohon hierarkis yang disebut Directory Information Tree (`DIT`), yang berakar pada sufiks komponen domain dasar (seperti `dc=example,dc=org`).
- **Pengalamatan Entri (`DN` & `RDN`)**: Setiap objek memiliki **Distinguished Name (`DN`)** yang unik secara global yang menelusuri jalur lengkapnya dari daun ke akar (`uid=alice,ou=people,dc=example,dc=org`). Elemen paling kiri adalah **Relative Distinguished Name (`RDN`)**, yang harus unik di antara entri saudara kandung dalam wadah yang sama.
- **Atribut dan Penegakan Skema**: Entri adalah kumpulan atribut bertipe yang diatur oleh definisi skema formal. Atribut terikat oleh sintaksis tertentu dan aturan pencocokan (misalnya, pencocokan string case-ignore).
- **Kelas Objek (`STRUCTURAL` vs. `AUXILIARY`)**: Setiap entri diatur oleh satu atau beberapa definisi `objectClass`. Sebuah entri **HARUS** dimiliki oleh tepat satu rantai warisan kelas **STRUCTURAL** (misalnya, `inetOrgPerson` $\to$ `organizationalPerson` $\to$ `person` $\to$ `top`), yang mendefinisikan tipe entitas fundamentalnya. Kemampuan tambahan dilampirkan melalui kelas **AUXILIARY** (seperti `posixAccount` untuk atribut Linux `uidNumber`/`gidNumber`).
- **Pertukaran Data dan Modifikasi (`LDIF`)**: Status direktori dimanipulasi dan diekspor menggunakan LDAP Data Interchange Format (`LDIF`, RFC 2849), format teks standar untuk rekaman, pembaruan skema, dan log perubahan.
- **Identifikasi Standar Global (`OID`)**: Setiap jenis atribut dan kelas objek terdaftar dengan Object Identifier (`OID`, misalnya, `1.3.6.1.4.1.1466.115.121.1.15`) desimal bertitik yang unik secara global.
- **Kekuatan Autentikasi dan Enkripsi (`SASL` & `SSF`)**: Klien mengautentikasi baik melalui bind kata sandi sederhana melalui TLS atau melalui mekanisme Simple Authentication and Security Layer (`SASL`, RFC 4422) seperti `EXTERNAL` (menggunakan kredensial peer soket UNIX) atau `GSSAPI` (Kerberos). Server mengukur perlindungan kriptografi menggunakan Security Strength Factor (`SSF`), menegakkan ambang batas minimum sebelum mengizinkan bind yang sensitif.

---

## 3. Dasar-dasar

### 3.1 Pohon Informasi Direktori (DIT)
Berbeda dengan tabel relasional yang baris-barisnya rata dan digabungkan dengan kunci asing, direktori LDAP adalah **pohon terbalik**. Setiap entri—kecuali root virtual `""`—memiliki tepat satu induk.

```text
                    [ root "" ]  (RootDSE)
                         |
                  [ dc=org ]
                         |
                  [ dc=example ]   <-- Naming Context / Base DN: dc=example,dc=org
                  /            \
       [ ou=people ]          [ ou=groups ]
        /        \                 |
[ uid=alice ] [ uid=bob ]   [ cn=admins ]
```


Perhatikan urutan penamaan **bottom-up** dalam DN (RFC 4514):
- Jika jalur sistem file bersifat root-to-leaf (`/org/example/people/alice`), LDAP **DN** menjadi **leaf-to-root**, dipisahkan dengan koma:
  `uid=alice,ou=people,dc=example,dc=org`
- Di sini, `uid=alice` adalah **RDN** (Relative Distinguished Name), dan `ou=people,dc=example,dc=org` adalah DN induk.
- Karakter khusus di dalam nilai RDN (`, + " \ < > ;` dan spasi di depan/di belakang) harus di-escape dengan garis miring terbalik sesuai RFC 4514 (mis., `cn=Smith\, Alice`).

### 3.2 Entri, Atribut, dan Warisan `objectClass`
Setiap entri dalam DIT terdiri dari:
1. **DN** yang unik.
2. Satu atau beberapa nilai **`objectClass`**.
3. **Atribut** diizinkan (`MAY`) atau diwajibkan (`MUST`) menurut definisi `objectClass` tersebut.

Definisi `objectClass` terbagi dalam tiga kategori ketat (RFC 4512):

| Jenis | Tujuan | Aturan Instansiasi | Contoh |
| :--- | :--- | :--- | :--- |
| **ABSTRAK** | Templat dasar untuk warisan | Tidak dapat dipakai sendiri; diwarisi oleh kelas lain | `top` |
| **STRUKTURAL** | Mendefinisikan identitas inti/tipe entitas | Setiap entri HARUS memiliki **tepat satu** rantai pewarisan struktural (misalnya, `inetOrgPerson` → `organizationalPerson` → `person` → `top`) | `organization`, `organizationalUnit`, `inetOrgPerson`, `posixGroup`, `groupOfNames` |
| **BANTU** | Campurkan penambahan atribut tambahan ke entri struktural yang ada | Opsional; nol, satu, atau banyak diperbolehkan dalam satu entri | `posixAccount`, `shadowAccount`, `ldapPublicKey` |

> **Aturan Kritis (Rantai Kelas Struktural)**:
> 1. Anda **tidak dapat** mengubah struktur entri `objectClass` di tempat dengan `ldapmodify` di LDAPv3; melakukan hal ini memerlukan penghapusan dan penambahan kembali entri.
> 2. Anda **tidak dapat** menggabungkan dua kelas `STRUCTURAL` yang tidak terkait pada entri yang sama. Misalnya, dalam RFC 2307 klasik (`nis.schema`), `posixGroup` adalah `STRUCTURAL` dan `groupOfNames` juga `STRUCTURAL`—menempatkan keduanya pada satu pemicu grup `Object class violation (65)`. Penerapan modern memisahkan grup POSIX dari `groupOfNames` atau menggunakan `rfc2307bis` (dengan `posixGroup` adalah `AUXILIARY`).

### 3.3 Skema, Sintaks, dan Aturan Pencocokan
Definisi tipe atribut menentukan dua hal:
1. **SYNTAX** (OID): Berapa byte yang valid (misalnya, `DirectoryString` = UTF-8, `IA5String` = ASCII 7-bit, `Integer`, `GeneralizedTime` `YYYYMMDDHHMMSSZ`).
2. **Aturan Pencocokan (`EQUALITY`, `ORDERING`, `SUBSTR`)**: Cara server membandingkan nilai selama penelusuran dan pemeriksaan keunikan:
   - `caseIgnoreMatch` (mis., `uid`, `cn`, `mail`): `"Alice"` cocok dengan `(uid=alice)`.
   - `caseExactMatch` (misalnya `homeDirectory`, `loginShell`): `"/Home/alice"` **tidak** cocok dengan `"/home/alice"`.
   - `integerMatch` / `integerOrderingMatch` (mis., `uidNumber`): Perbandingan numerik (`uidNumber>=10000` membandingkan bilangan bulat, bukan string leksikografis).
   - `distinguishedNameMatch` (mis., `member`, `uniqueMember`): Menormalkan spasi di sekitar koma dan lolos sebelum membandingkan DN.
3. **`SINGLE-VALUE`**: Secara default, atribut LDAP adalah **multinilai** (misalnya, satu pengguna dapat memiliki tiga alamat `mail`). Atribut bertanda `SINGLE-VALUE` (mis., `uidNumber`, `gidNumber`, `homeDirectory`) menolak nilai kedua.

### 3.4 Operasi Protokol LDAP (RFC 4511)
LDAP adalah protokol klien-server **stateful, berorientasi koneksi** melalui TCP menggunakan PDU biner **ASN.1 BER** (Basic Encoding Rules). Setiap koneksi TCP dimulai dalam status **anonim** hingga `Bind` berhasil:

1. **Bind**: Mengautentikasi sesi (`Simple` DN + kata sandi, `Anonymous` DN/kata sandi kosong, atau tantangan/respons multi-langkah `SASL`).
2. **Search**: Mengkueri DIT menggunakan lima parameter:
   - `baseObject`: Memulai DN (misalnya `ou=people,dc=example,dc=org`).
   - `scope`: `base` (`0`, hanya entri target), `one` (`1`, hanya turunan langsung), atau `sub` (`2`, basis + seluruh subpohon).
   -`derefAliases`: `never`, `searching`, `finding`, `always`.
   - `sizeLimit` / `timeLimit`: Entri maksimum yang dikembalikan / detik yang dihabiskan.
   - `filter` (RFC 4515): **Notasi awalan (Polandia)** diapit tanda kurung:
     - Kesetaraan: `(uid=alice)`
     - Kehadiran: `(mail=*)`
     - Substring: `(cn=Ali*)`
     - Perkiraan: `(cn~=Alise)`
     - Lebih Besar/Kurang atau Sama: `(uidNumber>=10000)` (catatan: LDAP tidak memiliki `>` atau `<`, hanya `>=` dan `<=`)
     - Logis DAN: `(&(objectClass=posixAccount)(uidNumber>=10000))`
     - Logis ATAU: `(|(uid=alice)(uid=bob))`
     - Logis BUKAN: `(!(loginShell=/sbin/nologin))`
     - Pencocokan yang dapat diperluas: `(cn:caseExactMatch:=Alice)`
   - `attributes`: Daftar atribut yang diminta (`*` = semua atribut pengguna, `+` = semua atribut operasional seperti `entryUUID`, `memberOf`, `createTimestamp`, `1.1` = mengembalikan DN hanya dengan atribut nol).
3. **Tambahkan**: Membuat entri daun baru (DN induknya harus sudah ada).
4. **Modifikasi**: Menerapkan perubahan atribut `add`, `delete`, atau `replace` secara atomik ke satu entri yang ada.
5. **Hapus**: Menghapus entri daun (harus memiliki nol anak).
6. **ModifyDN (ModRDN)**: Mengganti nama RDN entri atau memindahkannya ke induk `newSuperior` baru.
7. **Bandingkan**: Pemeriksaan boolean sisi server (`COMPARE_TRUE` / `COMPARE_FALSE`) menguji apakah suatu atribut memiliki nilai tertentu—berguna untuk memverifikasi keanggotaan grup atau kata sandi tanpa membaca `userPassword`.
8. **Diperluas**: Ekstensi protokol yang diidentifikasi oleh OID, terutama **StartTLS** (`1.3.6.1.4.1.1466.20037`) dan **Modifikasi Kata Sandi** (RFC 3062, `1.3.6.1.4.1.4203.1.11.1`).
9. **Lepaskan Ikatan**: Menutup sesi dengan rapi.

---

## 4. Arsitektur

### 4.1 Arsitektur Komponen OpenLDAP `slapd`

```mermaid
flowchart TB
    Client["LDAP Clients<br/>(ldapsearch, SSSD, Postfix, Dovecot)"]
    Listener["Network Listeners<br/>(ldap://:389, ldaps://:636, ldapi:///)"]
    Frontend["slapd Frontend<br/>(BER Decode, TLS/SASL, Limits, RootDSE)"]
    Overlays["Overlays Stack<br/>(memberOf, refint, syncprov, ppolicy, accesslog)"]
    Backend["Database Backend<br/>(back-mdb / LMDB, back-config, back-monitor)"]
    Storage["Persistent Storage<br/>(/var/lib/ldap/*.mdb, /etc/ldap/slapd.d)"]

    Client -->|"TCP / Unix Socket"| Listener
    Listener --> Frontend
    Frontend -->|"cn=config"| Backend
    Frontend --> Overlays
    Overlays --> Backend
    Backend --> Storage
```


- **Listeners & Frontend**: Menerima koneksi TCP/Unix, mendekode PDU ASN.1 BER, menangani negosiasi TLS (OpenSSL atau GnuTLS) dan jabat tangan SASL (Cyrus SASL), menerapkan batas global, dan merutekan setiap permintaan ke konteks penamaan yang cocok (`olcSuffix`).
- **Backend Khusus**:
  - `cn=config` (`back-config`): Menyimpan konfigurasi daemon langsung sebagai LDAP DIT di `/etc/ldap/slapd.d` (Debian) atau `/etc/openldap/slapd.d` (RHEL). Perubahan melalui `ldapmodify` langsung berlaku tanpa memulai ulang `slapd`.
  - `cn=Monitor` (`back-monitor`): Telemetri runtime baca-saja (koneksi aktif, penggunaan kumpulan thread, penghitung operasi, pelayan).
  - `RootDSE` (`""`): Iklan entri metadata yang tidak diautentikasi `namingContexts`, `supportedLDAPVersion`, `supportedSASLMechanisms`, `supportedExtension`, dan `subschemaSubentry`.
- **Overlay**: Pencegat yang dapat dipasang ditumpuk di antara frontend dan backend penyimpanan. Mereka memeriksa atau menulis ulang operasi sebelum dan sesudah backend menjalankannya:
  - `memberOf`: Secara otomatis mempertahankan atribut operasional `memberOf` terbalik pada entri pengguna setiap kali atribut `groupOfNames` `member` ditambahkan atau dihapus.
  - `refint` (Integritas Referensi): Secara otomatis memperbarui atau menghapus referensi DN (misalnya, `member`, `manager`, `owner`) di seluruh DIT ketika entri yang direferensikan diganti namanya atau dihapus.
  - `syncprov`: Pelacakan status sisi penyedia (`entryCSN`, `contextCSN`, `syncUUID`) untuk replikasi `syncrepl`.
  - `ppolicy`: Menerapkan kebijakan kompleksitas kata sandi, riwayat, masa berlaku, dan penguncian akun.
- **Backend Penyimpanan Utama (`back-mdb`)**: Dibangun di atas **LMDB** (Lightning Memory-Mapped Database)—penyimpanan nilai kunci B+tree yang dipetakan langsung ke ruang alamat virtual `slapd` melalui `mmap(2)`. Arsitektur **MVCC** (Kontrol Konkurensi Multi-Versi) berarti pembaca tidak pernah memblokir penulis dan penulis tidak pernah memblokir pembaca, memberikan pembacaan tanpa salinan langsung dari cache halaman OS.

---

## 5. Mekanisme Internal

### 5.1 Protokol Kawat & Mode Transportasi
OpenLDAP mendukung tiga URI pendengar yang berbeda:
1. **LDAP Biasa (`ldap://:389`)**: Dimulai sebagai TCP teks jelas. Dapat ditingkatkan di tempat ke TLS melalui **StartTLS** Extended Operation (`1.3.6.1.4.1.1466.20037`) sebelum mengirim kredensial.
2. **LDAPS (`ldaps://:636`)**: TLS implisit—jabat tangan TLS dijalankan segera setelah jabat tangan tiga arah TCP, sebelum PDU LDAP apa pun dipertukarkan.
3. **LDAPI (`ldapi:///run/slapd/ldapi`)**: Soket domain Unix. Mengaktifkan autentikasi **`SASL EXTERNAL`**: `slapd` menanyakan kernel Linux melalui `getsockopt(..., SO_PEERCRED, ...)` untuk mendapatkan proses penyambungan `uid` dan `gid` yang diverifikasi kernel, memetakan `root` (`uid=0,gid=0`) ke `gidNumber=0+uidNumber=0,cn=peercred,cn=external,cn=auth` tanpa kata sandi apa pun.

### 5.2 Proses `slapd` & Penyimpanan Internal LMDB
- `slapd` dijalankan sebagai **proses multi-utas tunggal** menggunakan `epoll(7)` di Linux untuk multiplexing I/O soket non-pemblokiran dan kumpulan thread pekerja (`olcThreads`, `16` default).
- Di dalam `/var/lib/ldap/`:
  - `data.mdb` (didukung oleh LMDB) menampung beberapa sub-database logis:
    - `id2entry`: Entri berseri penuh yang dikunci oleh `entryID` 64-bit.
    - `dn2id`: DN yang dinormalisasi dipetakan ke `entryID`s.
    - Sub-database indeks atribut (`uid`, `objectClass`, `mail`, `member`, dll.): Petakan nilai atribut untuk diurutkan **IDL** (Daftar ID) sehingga filter menghindari pemindaian tabel penuh.
  - `lock.mdb`: Mengkoordinasikan slot pembaca/penulis MVCC.
  - `olcDbMaxSize` (mis., `1073741824` = 1 GiB) mencadangkan **ruang alamat virtual** untuk `mmap(2)` di Linux 64-bit; ia *tidak* melakukan pra-alokasi RAM fisik atau blok disk hingga data ditulis.

### 5.3 Replikasi (`syncrepl`, RFC 4533)
`syncrepl` adalah protokol sinkronisasi **berbasis tarikan yang diprakarsai konsumen**:
1. **Penyedia** memuat `syncprov`, menandai setiap entri yang diubah dengan `entryUUID` yang unik secara global dan **CSN** yang meningkat secara monoton (`entryCSN`, format `YYYYMMDDHHMMSS.uuuuuuZ#SSSSSS#SID#counter`), dan memperbarui `contextCSN` pada akar akhiran.
2. **Konsumen** terhubung ke penyedia dengan `Sync Request Control`:
   - `refreshOnly`: Jajak pendapat berkala (`interval=dd:hh:mm:ss`).
   - `refreshAndPersist`: Melakukan sinkronisasi awal dan kemudian membuka pencarian terus-menerus sehingga penyedia mengalirkan perubahan secara real-time.
3. Pada setiap siklus sinkronisasi, konsumen mengirimkan `contextCSN` terakhir yang diketahui sebagai **cookie sinkronisasi**; penyedia hanya mengirimkan entri yang `entryCSN` lebih baru dari cookie, ditambah fase hapus/hadir sehingga entri yang dihapus dipangkas pada konsumen.

### 5.4 Mekanisme Integrasi Identitas Perusahaan
Lingkungan Linux perusahaan biasanya melapisi beberapa sistem khusus daripada memaksa LDAP melakukan semuanya:
- **NSS (`libnss_sss` / `libnss_ldap`)**: Mengaitkan panggilan perpustakaan C (`getpwnam()`, `getgrnam()`, `getent`) melalui `/etc/nsswitch.conf` untuk menyelesaikan akun dan grup POSIX dari LDAP.
- **PAM (`pam_sss` / `pam_ldap`)**: Mengaitkan autentikasi interaktif (`sshd`, `sudo`, `login`) dengan melakukan LDAP `Bind` (atau Kerberos AS-REQ) atas nama pengguna.
- **SSSD (Daemon Layanan Keamanan Sistem)**: Berada di antara NSS/PAM dan OpenLDAP/Kerberos/AD. Menyimpan entri dalam cache dalam database LDB lokal untuk **autentikasi offline**, mengumpulkan koneksi LDAP yang persisten, menonaktifkan pemindaian `enumerate` yang mahal, dan menyajikan kunci publik SSH (`AuthorizedKeysCommand /usr/bin/sss_ssh_authorizedkeys`).
- **Kerberos (MIT/Heimdal KDC)**: Menangani **Otentikasi (AuthN)** melalui tiket kriptografi tanpa mengirimkan kata sandi melalui jaringan; OpenLDAP mengautentikasi klien melalui **SASL GSSAPI** dan menyediakan atribut **Otorisasi (AuthZ)** (grup, UID, shell).
- **OIDC / SAML (Keycloak / Dex / Shibboleth)**: Penyedia identitas SSO web mengikat OpenLDAP untuk memverifikasi kredensial dan keanggotaan grup, lalu mengeluarkan JWT yang ditandatangani (OIDC) atau pernyataan XML (SAML 2.0) ke aplikasi web.
- **Sertifikat SSH (`ssh-keygen -s ca_key`)**: Menggantikan distribusi `authorized_keys` statis dan atribut `ldapPublicKey`. Sertifikat pengguna berumur pendek yang ditandatangani oleh SSH CA internal menyematkan `principals` yang berasal dari LDAP `uid`/groups.

---

## 6. Ketergantungan

| Ketergantungan | Tujuan | Dampak Kegagalan jika Hilang atau Rusak |
| :--- | :--- | :--- |
| **LMDB (`liblmdb`)** | Mesin penyimpanan B+tree `mmap` untuk `back-mdb` | `slapd` tidak dapat membuka atau menulis database direktori |
| **OpenSSL / GnuTLS** | Enkripsi TLS untuk LDAPS (636) dan StartTLS (389) | Ikatan terenkripsi gagal; `slapd` menolak startup jika jalur sertifikat/kunci tidak dapat dibaca |
| **Cyrus SASL (`libsasl2`)** | Otentikasi `EXTERNAL`, `GSSAPI`, `PLAIN`, `SCRAM` | Akses admin root `ldapi://` `EXTERNAL` dan Kerberos `GSSAPI` gagal |
| **NTP / Kroni** | Sinkronisasi jam subdetik antar node | `syncrepl` pemesanan CSN terhenti; Tiket Kerberos gagal (`KRB_AP_ERR_SKEW`) |
| **DNS (PTR Maju & Mundur)** | Resolusi nama host, catatan SRV, pencocokan TLS SAN & SPN | Verifikasi nama host TLS dan SASL GSSAPI gagal |
| **`systemd` / `nsswitch` / `PAM`** | Siklus hidup daemon dan integrasi identitas OS | Manajemen layanan atau login OS gagal |

---

## 7. Antarmuka Baris Perintah

### 7.1 `ldapsearch`

#### Referensi Cepat (Ringkasan 13 Dimensi)
1. **Identitas biner**: `/usr/bin/ldapsearch`; paket `ldap-utils` (Debian/Ubuntu) atau `openldap-clients` (keluarga RHEL).
2. **Tujuan**: Menjalankan operasi Pencarian LDAP pada server direktori dan menghasilkan entri yang cocok di LDIF.
3. **Tata bahasa sintaksis**: `ldapsearch [options] [filter [attributes...]]`
4. **Opsi utama**: `-H <URI>`, `-x` (pengikatan sederhana), `-D <binddn>`, `-W`/`-w <pw>`/`-y <file>`, `-Y <mech>`, `-Z`/`-ZZ` (MulaiTLS), `-b <base>`, `-s <base|one|sub|children>`, `-LLL` (LDIF bersih), `-o ldif-wrap=no`.
5. **Input**: flag CLI, `/etc/ldap/ldap.conf` (Debian) atau `/etc/openldap/ldap.conf` (RHEL), `~/.ldaprc`, env vars (`LDAPURI`, `LDAPBASE`).
6. **Keluaran**: `stdout` dalam format LDIFv1; `stderr` untuk diagnostik bind/TLS/SASL.
7. **Efek samping**: Kueri hanya baca (hanya menulis ke log akses server).
8. **Izin**: Setiap pengguna; `-Y EXTERNAL` melalui `ldapi:///` meneruskan kernel pemanggil `uid`/`gid`.
9. **Status keluar**: `0` = `LDAP_SUCCESS`; bukan nol = kode hasil LDAP (`32` Tidak Ada Objek Tersebut, `49` Kredensial Tidak Valid, `50` Akses Tidak Memadai, kesalahan koneksi `255`).
10. **Verifikasi**: Periksa `numEntries` (tanpa `-LLL`) atau pipa ke `grep`.
11. **Diagnosis kesalahan**: `-1` Tidak dapat menghubungi server (jaringan/TLS CA); `49` Kredensial tidak valid; `32` basis `-b` salah atau subpohon persembunyian ACL.
12. **Penemuan**: `man 1 ldapsearch`, `ldapsearch -VV`, `apropos ldap`.
13. **Catatan distribusi**: Tautan Debian ke GnuTLS dan membaca `/etc/ldap/ldap.conf`; Tautan RHEL ke OpenSSL dan membaca `/etc/openldap/ldap.conf`.

#### Pedagogi Perintah Penuh (A–J)

**A. Masalah & Motivasi**  
Sebelum Anda dapat men-debug login SSSD, pencarian kotak surat virtual Postfix, atau ACL `olcAccess`, Anda memerlukan cara deterministik untuk mengucapkan LDAP mentah langsung ke `slapd`—melewati cache klien dan lapisan aplikasi. `ldapsearch` adalah mikroskop diagnostik untuk LDAP: memungkinkan Anda menguji identitas ikatan yang tepat, keamanan transportasi (StartTLS vs. LDAPS vs. LDAPI), cakupan pencarian, sintaksis filter, dan visibilitas ACL dari baris perintah.

**B. Identitas Perintah**  
`/usr/bin/ldapsearch` adalah bagian dari utilitas klien OpenLDAP (`ldap-utils` di Debian/Ubuntu, `openldap-clients` di RHEL/Rocky/Alma). Ini adalah klien protokol LDAPv3 murni (bukan pembaca database lokal) dan bekerja melawan OpenLDAP, 389 Directory Server, dan Microsoft Active Directory.

**C. Tata Bahasa Sintaks**

```text
ldapsearch [connection-opts] [auth-opts] [search-opts] [output-opts] [filter [attributes...]]
```

Perhatikan urutan posisi di akhir: **filter LDAP** muncul *pertama*, diikuti dengan nol atau lebih **nama atribut** untuk diproyeksikan.

**D. Penjelasan Token demi Token**  
Pertimbangkan kueri akun layanan produksi:

```bash
ldapsearch -x -H ldaps://ldap1.example.org -D "uid=sssd-bind,ou=services,dc=example,dc=org" -W -b "ou=people,dc=example,dc=org" -s sub "(objectClass=inetOrgPerson)" uid cn mail memberOf
```

- `ldapsearch`: Memanggil klien pencarian OpenLDAP.
- `-x`: Memilih **Otentikasi Sederhana** (DN + kata sandi). Tanpa `-x`, `ldapsearch` defaultnya adalah **SASL** dan akan gagal jika tidak ada mekanisme SASL yang dikonfigurasi.
- `-H ldaps://ldap1.example.org`: URI server target. Penggunaan nama host DNS (bukan IP) sangat penting agar validasi SAN sertifikat TLS berhasil.
- `-D "uid=sssd-bind,ou=services,dc=example,dc=org"`: **Bind DN** mengautentikasi sesi.
- `-W`: Meminta secara interaktif pada `/dev/tty` untuk kata sandi yang diikat (menyimpan rahasia dari riwayat shell dan `ps aux`).
- `-b "ou=people,dc=example,dc=org"`: Menyetel `baseObject`—di mana pencarian dimulai di DIT.
- `-s sub`: Menyetel cakupan ke **subpohon** (menelusuri `baseObject` dan semua turunannya; alternatifnya adalah `base` dan `one`).
- `"(objectClass=inetOrgPerson)"`: filter pencarian RFC 4515. Selalu kutip filter di shell sehingga tanda kurung `(` `)` dan `*` tidak ditafsirkan oleh `bash`.
- `uid cn mail memberOf`: Daftar proyeksi atribut. Perhatikan bahwa `memberOf` adalah **atribut operasional**—jika Anda menghilangkan daftar atribut (atau meneruskan `*`), `slapd` hanya mengembalikan atribut pengguna kecuali Anda secara eksplisit memberi nama `memberOf` atau meneruskan `+`.

**E. Analisis Keputusan Rekayasa**
1. **MulaiTLS (`ldap://:389` + `-ZZ`) vs. LDAPS (`ldaps://:636`)**:
   - *StartTLS (389)* menggunakan port LDAP berstandar IANA dan meningkatkan koneksi TCP teks biasa melalui Extended Operation `1.3.6.1.4.1.1466.20037`. Namun, jika klien lupa `-ZZ` (atau salah mengonfigurasi `-Z`), klien dapat melakukan fallback secara diam-diam atau membocorkan metadata sebelum TLS dimulai.
   - *LDAPS (636)* menetapkan TLS dari byte 0 (TLS implisit). Tidak ada kemungkinan penurunan versi protokol teks biasa secara langsung, dan aturan firewall tidak ambigu (blok 389, izinkan 636). **Rekomendasi produksi**: Pilih **LDAPS (636)** untuk semua klien jaringan, atau terapkan `olcSecurity: ssf=128` jika port 389 terbuka.
2. **Otentikasi Lokal (`/etc/passwd`) vs. LDAP Terpusat**:
   - Simpan daemon root darurat dan layanan lokal (`postfix`, `www-data`, `openldap`) di `/etc/passwd` sehingga host dapat melakukan booting dan memulihkan jika jaringan atau server LDAP tidak aktif.
   - Menyimpan pengguna manusia dan grup perusahaan bersama di **LDAP** (digunakan melalui SSSD dengan `cache_credentials = True`) untuk pencabutan satu titik, kebijakan kata sandi terpusat, dan UID yang konsisten di seluruh host.
3. **Pengikatan Sederhana (`-x -D`) vs. SASL (`-Y EXTERNAL` / `-Y GSSAPI`)**:
   - Gunakan `-Y EXTERNAL -H ldapi:///` untuk administrasi `root` lokal dari `cn=config` (tidak diperlukan kata sandi; kernel `SO_PEERCRED` mengautentikasi). Gunakan `-x -D` melalui TLS untuk akun layanan (`sssd-bind`, `postfix-bind`), atau `-Y GSSAPI` saat Kerberos diterapkan.

**F. Semantik Input/Output**
- **Input**: Tanda menggantikan variabel lingkungan (`LDAPURI`, `LDAPBASE`), yang menggantikan `~/.ldaprc` dan `/etc/ldap/ldap.conf` (Debian) atau `/etc/openldap/ldap.conf` (RHEL).
- **Output**: `stdout` mengeluarkan data LDIFv1 yang dipisahkan oleh baris kosong; `stderr` mengeluarkan pesan TLS/SASL/kesalahan.
- **Kode keluar**: `0` = sukses; `32` (`No such object`) = basis `-b` hilang atau disembunyikan oleh ACL; `49` (`Invalid credentials`) = kata sandi/DN buruk; `50` (`Insufficient access`) = ACL ditolak; `255` (`-1`) = kegagalan koneksi TCP/TLS.

**G. Eksekusi & Pengamatan yang Dapat Direproduksi**

```bash
$ ldapsearch -LLL -x -H ldaps://ldap1.example.org \
  -D "uid=sssd-bind,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" "(uid=alice)" uid cn mail memberOf
Enter LDAP Password:
dn: uid=alice,ou=people,dc=example,dc=org
cn: Alice Smith
uid: alice
mail: alice@example.org
memberOf: cn=admins,ou=groups,dc=example,dc=org
```


**H. Variasi & Contoh Kontra**
- **Kueri RootDSE secara anonim** (temukan konteks dan ekstensi penamaan):
  `ldapsearch -x -H ldaps://ldap1.example.org -b "" -s base +`
- **Membuat skrip tanpa pembungkusan baris**:
  `ldapsearch -LLL -o ldif-wrap=no -x -H ldapi:/// -b dc=example,dc=org "(uid=alice)"`
- **Contoh tandingan (lupa `-x` atau mengutip)**:
  Menjalankan `ldapsearch -H ldaps://ldap1.example.org (uid=alice)` gagal dua kali: `bash` memunculkan kesalahan sintaksis pada `(uid=alice)`, dan tanpa `-x` `ldapsearch` mencoba negosiasi SASL dan mencetak `ldap_sasl_interactive_bind_s: Unknown authentication method (-6)`.

**SAYA. Verifikasi & Pemecahan Masalah**
- Jika TLS gagal dengan `-1`: jalankan `LDAPTLS_CACERT=/etc/ldap/certs/ca.crt ldapsearch -d 1 ...` untuk melacak verifikasi sertifikat TLS.
- Jika pencarian menghasilkan entri `0` secara tidak terduga: uji kueri yang sama dengan `sudo ldapsearch -Y EXTERNAL -H ldapi:/// ...` untuk membedakan "entri tidak ada" dari "ACL menyembunyikan entri dari DN pengikat Anda".

**J. Penemuan & Transfer**
`man 1 ldapsearch`, `man 5 ldap.conf`, `ldapsearch -VV` (menampilkan pustaka TLS tertaut—GnuTLS vs OpenSSL). Flag `-H`, `-D`, `-W`, `-x`, `-Y`, `-ZZ` yang sama ditransfer langsung ke `ldapmodify`, `ldapdelete`, `ldapwhoami`, dan `ldappasswd`.

---

### 7.2 `ldapmodify`

#### Referensi Cepat (Ringkasan 13 Dimensi)
1. **Identitas biner**: `/usr/bin/ldapmodify` (dipasangkan dengan `ldapadd`); `ldap-utils` (Debian) / `openldap-clients` (RHEL).
2. **Tujuan**: Menerapkan mutasi `add`, `modify`, `delete`, dan `modrdn` online ke `slapd` yang sedang berjalan melalui protokol LDAP (termasuk pembaruan langsung `cn=config`).
3. **Tata bahasa sintaksis**: `ldapmodify [options] [-f ldif_file]`
4. **Opsi utama**: `-a` (default pada mode `add`), `-c` (mode kontinu—jangan berhenti pada kesalahan pertama), `-n` (uji coba), plus `-H`, `-x`, `-D`, `-W`, `-Y`, `-ZZ`.
5. **Input**: Ubah LDIF dari `-f <file>` atau `stdin`.
6. **Keluaran**: `stdout` mencetak `modifying entry "..."` / `adding new entry "..."`; `stderr` mencetak kesalahan LDAP.
7. **Efek samping**: Langsung bermutasi DIT atau `cn=config`; memicu overlay (`memberOf`, `refint`, `syncprov`).
8. **Izin**: Memerlukan izin menulis ACL `slapd` (`olcAccess`) atau pengikatan `olcRootDN`.
9. **Status keluar**: `0` jika berhasil; Kode kesalahan LDAP (`20` Jenis/nilai ada, `65` Pelanggaran kelas objek, `50` Akses tidak mencukupi, `80` Lainnya).
10. **Verifikasi**: Kueri entri yang diubah dengan `ldapsearch`.
11. **Diagnosis kesalahan**: `65` = `MUST` hilang atau atribut ilegal; `50` = ACL ditolak; `20` = nilai atribut duplikat.
12. **Penemuan**: `man 1 ldapmodify`, `man 5 ldif`.
13. **Catatan distribusi**: Jalur soket `ldapi:///` adalah `/var/run/slapd/ldapi` (Debian) vs `/var/run/ldapi` atau `/run/openldap/slapd.sock` (RHEL/Symas).

#### Pedagogi Perintah Penuh (A–J)

**A. Masalah & Motivasi**  
Karena OpenLDAP menyimpan data direktori (`back-mdb`) dan konfigurasi server (`cn=config`) di database langsung, Anda tidak boleh mengedit file `slapd.d/*.ldif` langsung di disk (hal ini akan merusak checksum CRC32 dan mengabaikan validasi skema/ACL). `ldapmodify` mengirimkan PDU Tambah/Ubah/Hapus/ModifikasiDN LDAP atomik ke `slapd` yang sedang berjalan, memastikan pemeriksaan skema, aturan `olcAccess`, dan overlay (`memberOf`, `refint`, `syncprov`) diaktifkan dengan benar.

**B. Identitas Perintah**  
`/usr/bin/ldapmodify` (`ldap-utils` / `openldap-clients`). `ldapadd` hanyalah `ldapmodify -a` (menambahkan entri ketika `changetype:` dihilangkan).

**C. Tata Bahasa Sintaks**

```text
ldapmodify [connection-opts] [auth-opts] [-a] [-c] [-n] [-v] [-f ldif_file]
```


**D. Penjelasan Token demi Token**

```bash
sudo ldapmodify -Y EXTERNAL -H ldapi:/// -f /tmp/enable-tls.ldif
```

- `sudo`: Naik ke `uid=0,gid=0` sehingga pemeriksaan kernel `SO_PEERCRED` pada soket Unix mengidentifikasi pemanggil sebagai `root` lokal.
- `ldapmodify`: Memanggil klien modifikasi online.
- `-Y EXTERNAL`: Memilih mekanisme SASL `EXTERNAL` (kredensial berasal dari lapisan transport—di sini, kredensial rekan soket Unix—bukan kata sandi).
- `-H ldapi:///`: Menghubungkan melalui soket domain Unix lokal.
- `-f /tmp/enable-tls.ldif`: Membaca catatan perubahan dari `/tmp/enable-tls.ldif` (jika `-f` dihilangkan, `ldapmodify` membaca dari `stdin`, berguna untuk dokumen di sini `<<'EOF'`).

**E. Analisis Keputusan Rekayasa**
- **`ldapmodify` Daring vs. `slapadd` Offline**:
  - Gunakan `ldapmodify` untuk semua penyediaan rutin, pembaruan kata sandi, pengeditan grup, dan perubahan `cn=config` sementara `slapd` tetap online melayani klien.
  - Cadangan `slapadd` untuk pemulihan bencana massal awal (memuat 100.000+ entri dari cadangan `slapcat` dengan `slapd` dihentikan), karena `slapadd` melewati overhead jaringan/PDU dan menulis atribut operasional `entryUUID`/`entryCSN` secara langsung.

**F. Semantik Input/Output**
- **Input**: Mengharapkan **Ubah LDIF** (dengan `changetype: modify`, `add`, `delete`, atau `modrdn`) kecuali `-a` diteruskan, dalam hal ini **LDIF Konten** diperlakukan sebagai `changetype: add`.
- **Output**: Mencetak satu baris konfirmasi per DN yang diproses ke `stdout`. Jika terjadi kesalahan, segera batalkan (kecuali `-c` diberikan) dan mengembalikan kode hasil LDAP sebagai status keluarnya.

**G. Eksekusi & Pengamatan yang Dapat Direproduksi**

```bash
$ ldapmodify -x -H ldaps://ldap1.example.org -D "cn=admin,dc=example,dc=org" -W <<'EOF'
dn: uid=alice,ou=people,dc=example,dc=org
changetype: modify
replace: loginShell
loginShell: /bin/zsh
-
add: mail
mail: alice.smith@example.org
EOF
Enter LDAP Password:
modifying entry "uid=alice,ou=people,dc=example,dc=org"
```


**H. Variasi & Contoh Kontra**
- **Validasi uji coba**: `ldapmodify -n -Y EXTERNAL -H ldapi:/// -f change.ldif` memeriksa penguraian LDIF lokal tanpa mengirimkan PDU tulis.
- **Contoh tandingan (pemisah `-` tidak ada)**: Menghilangkan baris `-` antara `replace: loginShell` dan `add: mail` menyebabkan `ldapmodify: invalid format (line 6)` karena parser mengharapkan nilai atribut lain untuk `loginShell`.
- **Contoh tandingan (`changetype: modify` tanpa tanda kutip pada LDIF Konten tanpa `-a`)**: Memasukkan ekspor LDIF biasa (tanpa `changetype:`) ke `ldapmodify` tanpa `-a` gagal dengan `missing changetype`.

**SAYA. Verifikasi & Pemecahan Masalah**
- Selalu verifikasi mutasi dengan `ldapsearch` yang menargetkan DN yang dimodifikasi.
- Kesalahan `80 (Other)` saat memodifikasi `cn=config` biasanya berarti jalur file yang buruk (misalnya, kunci TLS tidak dapat dibaca) atau sintaksis `olcAccess` tidak valid; periksa `journalctl -u slapd` untuk pesan parser yang tepat.

**J. Penemuan & Transfer**
`man 1 ldapmodify`, `man 5 ldif`. Alur kerja yang identik untuk `ldapadd` dan `ldapdelete`.

---

### 7.3 `slapcat`

#### Referensi Cepat (Ringkasan 13 Dimensi)
1. **Identitas biner**: `/usr/sbin/slapcat`; paket `slapd` (Debian) / `openldap-servers` (RHEL).
2. **Tujuan**: Mengekspor tingkat database langsung dari seluruh backend `slapd` (`cn=config` atau DIT pengguna) ke LDIF, melewati ACL dan pendengar jaringan.
3. **Tata bahasa sintaksis**: `slapcat [-n dbnum | -b suffix] [-F configdir] [-l out.ldif]`
4. **Opsi utama**: `-n 0` (`cn=config`), `-n 1` / `-b <suffix>` (pengguna DIT), `-F <confdir>`, `-l <outfile>`.
5. **Input**: Membaca file `/etc/ldap/slapd.d` (atau `/etc/openldap/slapd.d`) dan LMDB langsung dari disk.
6. **Output**: LDIF lengkap termasuk atribut operasional (`entryUUID`, `entryCSN`, `creatorsName`, `createTimestamp`).
7. **Efek samping**: Hanya baca di `back-mdb` (LMDB MVCC memungkinkan pembacaan online yang aman; menghentikan `slapd` menjamin konsistensi titik waktu diam).
8. **Izin**: Harus dijalankan sebagai `root` atau pengguna layanan `slapd` (`openldap` / `ldap`) untuk membaca file database.
9. **Status keluar**: `0` jika berhasil; `1` pada kesalahan terbuka config/DB.
10. **Verifikasi**: Periksa `contextCSN` dan jumlah entri (`grep -c '^dn: ' backup.ldif`).
11. **Diagnosis kesalahan**: `slap_startup failed` → jalur `-F` salah atau LDIF `cn=config` rusak.
12. **Penemuan**: `man 8 slapcat`, `man 8 slapadd`, `man 8 slaptest`.
13. **Catatan distribusi**: Konfigurasi Debian `/etc/ldap/slapd.d`, DB `/var/lib/ldap`; Konfigurasi RHEL `/etc/openldap/slapd.d`, DB `/var/lib/ldap`.

#### Pedagogi Perintah Penuh (A–J)

**SEBUAH. Masalah & Motivasi**  
`ldapsearch` tunduk pada `olcSizeLimit` (default 500 entri), `olcAccess` ACL, dan menghilangkan atribut operasional (`entryUUID`, `entryCSN`, `creatorsName`, `pwdChangedTime`) kecuali diminta secara eksplisit. Untuk **pencadangan, pemulihan bencana, dan audit `cn=config`**, Anda memerlukan dump database mentah yang lengkap dan tanpa filter—yang disediakan oleh `slapcat`.

**B. Identitas Perintah**  
`/usr/sbin/slapcat` (`slapd` / `openldap-servers`). Bagian dari perangkat `slap*` offline/direct-DB sisi server (`slapcat`, `slapadd`, `slapindex`, `slaptest`, `slappasswd`).

**C. Tata Bahasa Sintaks**

```text
slapcat [-n dbnum | -b suffix] [-F slapd_d_dir] [-l output.ldif]
```


**D. Penjelasan Token demi Token**

```bash
sudo slapcat -n 1 -F /etc/ldap/slapd.d -l /var/backups/ldap-data.ldif
```

- `sudo`: Membaca file LMDB milik root/openldap di `/var/lib/ldap`.
- `slapcat`: Memanggil eksportir backend langsung.
- `-n 1`: Memilih indeks database `1` (dalam pengaturan OpenLDAP standar, `-n 0` adalah `cn=config` dan `-n 1` adalah DIT pengguna `mdb` utama). Alternatifnya, gunakan `-b dc=example,dc=org` untuk memilih berdasarkan akhiran.
- `-F /etc/ldap/slapd.d`: Mengarahkan `slapcat` ke direktori `cn=config` sehingga mengetahui di mana database berada (opsional jika jalur default cocok).
- `-l /var/backups/ldap-data.ldif`: Menulis output LDIF langsung ke `/var/backups/ldap-data.ldif`, bukan `stdout`.

**E. Analisis Keputusan Rekayasa**
- **`slapcat` vs. `ldapsearch` untuk Cadangan**:
  - Selalu gunakan **`slapcat`** (untuk `-n 0` dan `-n 1`) untuk cadangan. `slapcat` mempertahankan hash `entryUUID`, `entryCSN`, `structuralObjectClass`, dan `userPassword` apa pun ACLnya, sehingga memungkinkan restorasi `slapadd` yang tepat tanpa merusak status replikasi `syncrepl`.
  - Gunakan `ldapsearch` untuk kueri tingkat aplikasi atau ekspor selektif jika Anda *ingin* menerapkan ACL dan pemfilteran operasional.

**F. Semantik Input/Output**
- Membaca `slapd.d` dan `data.mdb` langsung melalui `liblmdb`.
- Menghasilkan Konten LDIFv1 ke `stdout` atau `-l <file>`, termasuk semua atribut operasional.
- Keluar dari `0` pada ekspor bersih; `1` jika config atau LMDB gagal dibuka.

**G. Eksekusi & Pengamatan yang Dapat Direproduksi**

```bash
$ sudo slapcat -n 0 | grep -E '^(dn:|olcSuffix:|olcAccess:)'
dn: cn=config
dn: olcDatabase={1}mdb,cn=config
olcSuffix: dc=example,dc=org
olcAccess: {0}to attrs=userPassword,shadowLastChange by self write by anonymous auth by * none
```


**H. Variasi & Contoh Kontra**
- **Cadangkan konfigurasi dan data**:
  `sudo slapcat -n 0 -l /var/backups/cn-config.ldif && sudo slapcat -n 1 -l /var/backups/dit-data.ldif`
- **Contoh tandingan (pulihkan jebakan kepemilikan)**: Memulihkan dengan `sudo slapadd -n 1 -l dit-data.ldif` sebagai `root` akan menghasilkan `data.mdb` yang dimiliki oleh `root:root`. Ketika `systemd` memulai `slapd` sebagai `openldap` (atau `ldap`), `slapd` mogok dengan `Permission denied`. Selalu jalankan `sudo -u openldap slapadd ...` atau `chown -R openldap:openldap /var/lib/ldap` sesudahnya.

**SAYA. Verifikasi & Pemecahan Masalah**
- Verifikasi kelengkapan backup: `grep -c '^dn: ' /var/backups/dit-data.ldif` dan centang `contextCSN:` di akhiran root.
- Jika `slapcat` melaporkan `bdb/mdb_db_open: database ... cannot be opened`, verifikasi bahwa `-F` menunjuk ke direktori konfigurasi distribusi yang benar (`/etc/ldap/slapd.d` vs `/etc/openldap/slapd.d`).

**J. Penemuan & Transfer**
`man 8 slapcat`, `man 8 slapadd`, `man 8 slaptest`, `man 8 slapindex`.

---

## 8. Bahasa Konfigurasi

OpenLDAP menggunakan dua bahasa teks yang berkaitan erat: **LDIF (RFC 2849)** untuk data dan mutasi, dan **OLC (`cn=config`)** yang menyimpan konfigurasi server sebagai entri LDIF di dalam `slapd.d/`.

### 8.1 LDIF pada Level Karakter dan Level Semantik

#### Aturan Leksikal Tingkat Karakter (RFC 2849)
1. **Pemisah Nilai-Atribut (`:` vs `::` vs `:<`)**:
   - `attr: value` (titik dua + spasi tunggal opsional): ASCII 7-bit biasa yang dapat dicetak (`SAFE-STRING`). Spasi awal setelah `: ` dihilangkan; spasi tambahan dipertahankan!
   - `attr:: base64` (titik dua): Nilainya **dikodekan Base64**. Wajib setiap kali nilai berisi karakter UTF-8 non-ASCII (misalnya, `cn:: TcO8bGxlcg==` untuk `Müller`), dimulai dengan spasi/titik dua/`<`, atau biner (`jpegPhoto`).
   - `attr:< file:///path/to/blob`: Memuat byte atribut dari URI file lokal.
2. **Komentar (`#`)**:
   - `#` di **kolom 0** memulai baris komentar. `#` di tempat lain (mis., `description: Ticket #42`) adalah data literal.
3. **Pelipatan Spasi Putih (Kelanjutan Garis)**:
   - Baris yang melebihi 76 kolom dilipat dengan menyisipkan **baris baru diikuti tepat satu spasi ASCII (`0x20`)**:
     ```ldif
     deskripsi: Ini adalah deskripsi yang sangat panjang yang telah dilipat
      dua garis menggunakan satu spasi terdepan.
     ```
   - Parser LDIF **dibuka** dengan menghapus `\n ` (baris baru dan spasi tunggal tersebut). Jika Anda secara tidak sengaja menempatkan *dua* spasi pada baris lanjutan, spasi kedua menjadi bagian dari nilai atribut!
4. **Batas Masuk Jalur Kosong**:
   - Catatan dipisahkan oleh **satu atau lebih baris yang benar-benar kosong** (`\n\n`). Baris yang berisi spasi atau tab **tidak** kosong dan akan menyebabkan kesalahan penguraian (`Invalid format`).

#### Aturan Tingkat Semantik
1. **LDIF Konten vs. Ubah LDIF**:
   - *LDIF Konten* (digunakan oleh keluaran `ldapsearch`, `slapcat`, dan `ldapadd`) mencantumkan `dn:` diikuti oleh pasangan `attr: value`.
   - *Mengubah LDIF* (digunakan oleh `ldapmodify`) memerlukan `changetype: add | modify | delete | modrdn` segera setelah `dn:`.
2. **Pemisah `-` di `changetype: modify`**:
   - Satu data `changetype: modify` dapat menggabungkan beberapa sub-operasi `add:`, `delete:`, atau `replace:` pada DN yang sama, dipisahkan oleh satu tanda hubung `-` pada barisnya sendiri:
     ```ldif
     dn: uid=alice,ou=orang,dc=contoh,dc=org
     tipe perubahan: modifikasi
     ganti: loginShell
     loginShell: /bin/zsh
     -
     hapus: deskripsi
     -
     tambahkan: surat
     surat: alice.ops@example.org
     ```
   - **Atomicity**: Semua sub-operasi di antara baris kosong diterapkan sebagai **transaksi atom tunggal**—jika `add: mail` gagal dalam validasi skema, `replace: loginShell` dibatalkan.

### 8.2 `cn=config` (OLC) & `olcAccess` ACL

#### Tingkat Karakter & Aturan Struktural `slapd.d/`
- `slapd` membaca `/etc/ldap/slapd.d/cn=config.ldif` saat startup. Setiap file di dalam `slapd.d/` dimulai dengan `# AUTO-GENERATED FILE - DO NOT EDIT` dan checksum `# CRC32 ...`. **Jangan pernah mengedit file ini dengan `vi`/`nano`**—selalu gunakan `ldapmodify -Y EXTERNAL -H ldapi:///`.
- Arahan menggunakan awalan `olc` (`olcLogLevel`, `olcSuffix`, `olcRootDN`, `olcAccess`, `olcTLSCertificateFile`).
- **Atribut Multinilai Terurut (`{N}`)**: `olcAccess` dan `olcDatabase` menggunakan awalan `{0}`, `{1}`, `{2}` untuk menerapkan urutan evaluasi deterministik. Saat menambahkan aturan baru melalui `ldapmodify`, Anda dapat menargetkan slot tertentu (misalnya, `olcAccess: {0}...` menyisipkan pada indeks 0 dan menggeser aturan yang ada ke bawah).

#### Evaluasi Tingkat Semantik `olcAccess` (`man 5 slapd.access`)

```text
olcAccess: {<n>}to <what>
  [ by <who> [<accesslevel>] [<control>] ]+
```

- **Cakupan & Prioritas**: Aturan pada `olcDatabase={1}mdb,cn=config` berlaku untuk database tersebut; jika tidak ada yang cocok, aturan `olcAccess` global `olcAccess` dicentang.
- **Kemenangan Pertandingan Pertama Top-Down**:
  1. `slapd` mengevaluasi `{0}`, `{1}`, `{2}` dalam urutan numerik. Klausa `to <what>` pertama yang cocok dengan entri/atribut target dipilih.
  2. Dalam aturan tersebut, `slapd` mengevaluasi klausa `by <who>` dari atas ke bawah. **Klausul `by` pertama yang cocok menang** dan menghentikan evaluasi (kecuali `<control>` adalah `continue` atau `break`).
  3. **Aturan akhir implisit**: Setiap blok `to` diakhiri dengan `by * none` implisit, dan setiap daftar ACL diakhiri dengan `to * by * none` implisit (default-deny).
- **Tingkat Akses Kumulatif**:
  `none` < `disclose` < `auth` < `compare` < `search` < `read` < `write` < `manage`
  *(Setiap level memberikan semua izin di bawahnya: `read` mencakup `search`, `compare`, `auth`, `disclose`.)*
- **Contoh Produksi Beranotasi**:
  ```ldif
  olcAccess: {0}ke attrs=userPassword,shadowLastChange
    dengan menulis sendiri
    oleh autentikasi anonim
    oleh dn.exact="uid=sssd-bind,ou=services,dc=example,dc=org" tidak ada
    oleh * tidak ada
  olcAccess: {1}ke *
    oleh dn.exact="gidNumber=0+uidNumber=0,cn=peercred,cn=external,cn=auth" kelola
    oleh pengguna membaca
    oleh * tidak ada
  ```
  - Mengapa `by anonymous auth` di `{0}`? Selama Simple Bind, klien bersifat **anonim** hingga `userPassword` diverifikasi. Tanpa `by anonymous auth`, setiap login pengguna gagal dengan `Invalid credentials (49)`!
  - Mengapa `by self write` sebelum `by * none`? Pengguna dapat mengubah kata sandinya sendiri, tetapi tidak dapat membaca hash `userPassword` orang lain.

### 8.3 Validasi & Perilaku Muat Ulang Waktu Proses
- **Validasi**: `slaptest -u -F /etc/ldap/slapd.d` memeriksa sintaks LDIF, CRC32, skema, dan konfigurasi database tanpa membuka soket.
- **Perilaku Runtime**: `ldapmodify` terhadap `cn=config` bersifat **atomik dan gagal ditutup**: sintaksis ACL tidak valid atau file sertifikat hilang mengembalikan kesalahan LDAP `80` (`Other`) atau `65` dan membiarkan daemon yang sedang berjalan tidak tersentuh.

---

## 9. Instalasi dan Implementasi

### 9.1 Perbandingan Debian/Ubuntu vs. RHEL-Keluarga
| Aspek | Debian / Ubuntu | RHEL 8/9 / Rocky / Alma |
| :--- | :--- | :--- |
| Paket Server | `slapd` | `openldap-servers` (repo EPEL atau Symas OpenLDAP) |
| Paket Klien | `ldap-utils` | `openldap-clients` |
| Pengguna Layanan/Grup | `openldap:openldap` | `ldap:ldap` |
| Direktori Konfigurasi | `/etc/ldap/slapd.d` | `/etc/openldap/slapd.d` |
| Konfigurasi Klien | `/etc/ldap/ldap.conf` | `/etc/openldap/ldap.conf` |
| Direktori Basis Data | `/var/lib/ldap` | `/var/lib/ldap` |
| Soket LDAPI | `/var/run/slapd/ldapi` | `/var/run/ldapi` (atau `/run/openldap/slapd.sock`) |
| Perpustakaan TLS | GnuTLS (bawaan) | OpenSSL |

### 9.2 Implementasi Manual Langkah-demi-Langkah (Debian 12 / Ubuntu 24.04)

```bash
# 1. Install packages
sudo apt-get update && sudo apt-get install -y slapd ldap-utils

# 2. Configure base suffix & admin password (e.g., dc=example,dc=org, backend MDB)
sudo dpkg-reconfigure slapd

# 3. Verify LDAPI local root access & running databases
sudo ldapsearch -Y EXTERNAL -H ldapi:/// -b cn=config -LLL "(olcDatabase=*)" dn olcSuffix
```


#### Mengonfigurasi TLS (LDAPS + StartTLS)
Tempatkan CA, sertifikat server, dan kunci pribadi Anda di `/etc/ldap/certs/`, yang dimiliki oleh `openldap:openldap` dengan `0640` di `ldap.key` (dapat dibaca oleh `slapd`, tidak dapat dibaca oleh dunia):

```ldif
# tls.ldif
dn: cn=config
changetype: modify
replace: olcTLSCACertificateFile
olcTLSCACertificateFile: /etc/ldap/certs/ca.crt
-
replace: olcTLSCertificateFile
olcTLSCertificateFile: /etc/ldap/certs/ldap.crt
-
replace: olcTLSCertificateKeyFile
olcTLSCertificateKeyFile: /etc/ldap/certs/ldap.key
```

Terapkan dengan `sudo ldapmodify -Y EXTERNAL -H ldapi:/// -f tls.ldif`, aktifkan `ldaps:///` di `/etc/default/slapd` (`SLAPD_SERVICES="ldap:/// ldaps:/// ldapi:///"`), dan jalankan `sudo systemctl restart slapd`.

#### Mengaktifkan Hamparan `memberOf` dan `refint`

```ldif
# overlays.ldif
dn: cn=module{0},cn=config
changetype: modify
add: olcModuleLoad
olcModuleLoad: memberof
olcModuleLoad: refint

dn: olcOverlay=memberof,olcDatabase={1}mdb,cn=config
changetype: add
objectClass: olcOverlayConfig
objectClass: olcMemberOf
olcOverlay: memberof
olcMemberOfDangling: ignore
olcMemberOfRefInt: TRUE
olcMemberOfGroupOC: groupOfNames
olcMemberOfMemberAD: member
olcMemberOfMemberOfAD: memberOf

dn: olcOverlay=refint,olcDatabase={1}mdb,cn=config
changetype: add
objectClass: olcOverlayConfig
objectClass: olcRefintConfig
olcOverlay: refint
olcRefintAttribute: memberof member manager owner
```


#### Konfigurasi `syncrepl` (Penyedia + Konsumen)
Pada **Penyedia**: muat modul `syncprov` dan tambahkan `olcOverlay=syncprov,olcDatabase={1}mdb,cn=config` dengan `olcSpCheckpoint: 100 10`.  
Pada **Konsumen**: tambahkan `olcSyncrepl` ke `olcDatabase={1}mdb,cn=config`:

```ldif
olcSyncrepl: rid=001 provider=ldaps://ldap1.example.org
  bindmethod=simple binddn="uid=repl,ou=services,dc=example,dc=org"
  credentials="StrongReplSecret" searchbase="dc=example,dc=org"
  type=refreshAndPersist retry="5 5 300 +" tls_reqcert=demand
```


#### Integrasi Klien melalui SSSD (`/etc/sssd/sssd.conf`, mode `0600`)

```ini
[sssd]
services = nss, pam, ssh
domains = example.org

[domain/example.org]
id_provider = ldap
auth_provider = ldap
ldap_uri = ldaps://ldap1.example.org,ldaps://ldap2.example.org
ldap_search_base = dc=example,dc=org
ldap_id_use_start_tls = False
ldap_tls_reqcert = demand
ldap_tls_cacert = /etc/ssl/certs/example-ca.crt
cache_credentials = True
enumerate = False
```


---

## 10. Verifikasi dan Validasi

1. **Pemeriksaan Layanan & Soket**: Konfirmasikan `slapd` mendengarkan di `389`, `636`, dan `ldapi`:
   ``` pesta
   status sistemctl menampar
   ss -tlnp | grep -E '389|636'
   ss -xl | ambil ldapi
   ```
2. **Integritas Konfigurasi**:
   ``` pesta
   sudo slaptest -u -F /etc/ldap/slapd.d
   ```
3. **TLS & StartTLS Probe**: Verifikasi rantai sertifikat dan nama host SAN yang cocok:
   ``` pesta
   openssl s_client -hubungkan ldap1.example.org:636 -CAfile /etc/ldap/certs/ca.crt </dev/null
   ldapsearch -ZZ -H ldap://ldap1.example.org -x -b dc=example,dc=org -s base "(objectClass=*)"
   ```
4. **Verifikasi Overlay (`memberOf`)**: Konfirmasikan keanggotaan grup terbalik telah diisi:
   ``` pesta
   ldapsearch -H ldaps://ldap1.example.org -x -b uid=alice,ou=people,dc=example,dc=org memberOf
   ```
5. **Pemeriksaan Sinkronisasi Replikasi (paritas `contextCSN`)**: Penyedia dan konsumen harus melaporkan stempel waktu `contextCSN` yang identik:
   ``` pesta
   ldapsearch -H ldaps://ldap1.example.org -x -b dc=example,dc=org -s konteks dasarCSN
   ldapsearch -H ldaps://ldap2.example.org -x -b dc=example,dc=org -s konteks dasarCSN
   ```
6. **Verifikasi SSSD / NSS / PAM**:
   ``` pesta
   dapatkan sandi alice
   nama alice
   ```

---

## 11. Pemecahan masalah

### 11.1 Metode Diagnostik Terstruktur 10 Langkah
1. **Tentukan gejala**: Catat perintah persisnya, host klien, URI target, dan kode hasil LDAP.
2. **Verifikasi layanan & soket OS**: `systemctl status slapd`, `ss -tlnp | grep slapd`, `ss -xl | grep ldapi`.
3. **Verifikasi DNS & NTP**: `dig +short ldap1.example.org`, `chronyc tracking` (kemiringan jam merusak `syncrepl` dan Kerberos).
4. **Uji TCP & TLS mentah**: `nc -vz ldap1.example.org 636`, `openssl s_client -connect ldap1.example.org:636 -CAfile ...`.
5. **Uji RootDSE anonim**: `ldapsearch -H ldaps://ldap1.example.org -x -b "" -s base +`.
6. **Uji isolasi Bind**: Pisahkan autentikasi pengikatan (`ldapwhoami -x -H ldaps://... -D "..." -W`) dari otorisasi pencarian.
7. **Periksa log debug `slapd`**: Setel `olcLogLevel: stats` (`256`), `acl` (`128`), atau `sync` (`16384`) dan tonton `journalctl -u slapd -f`.
8. **Periksa ACL & skema `cn=config`**: `sudo slapcat -n 0 | grep -A 10 olcAccess`.
9. **Periksa izin sistem file & AppArmor/SELinux**: `ls -la /var/lib/ldap /etc/ldap/certs`, `aa-status` / `ausearch -m avc`.
10. **Verifikasi tumpukan klien (SSSD)**: `sssctl domain-status example.org`, `sss_cache -E` (menghapus cache basi), `/var/log/sssd/sssd_example.org.log`.

### 11.2 Mode Kegagalan Umum
| Gejala/Kesalahan | Akar Penyebab | Resolusi |
| :--- | :--- | :--- |
| `Can't contact LDAP server (-1)` melalui `ldaps://` | CA tidak tepercaya, sertifikat kedaluwarsa, atau nama host SAN tidak cocok | Tetapkan `TLS_CACERT` di `ldap.conf`; verifikasi SAN cocok dengan nama host URI |
| `Invalid credentials (49)` | Kata sandi salah, Bind DN salah, atau `userPassword` ACL kurang `by anonymous auth` | Periksa aturan `olcAccess` `{0}` untuk izin `auth` |
| `Insufficient access (50)` | `write` atau `read` ACL untuk identitas terikat | Periksa pemesanan `olcAccess`; ingat kemenangan pertandingan pertama |
| `Object class violation (65)` | Atribut `MUST` tidak ada atau tercampurnya dua kelas `STRUCTURAL` | Periksa skema (`cn=Subschema`); gunakan kelas `AUXILIARY` |
| `syncrepl` konsumen tidak sinkron | Jam miring, kredensial repl salah, atau tabrakan `olcServerID` | Sinkronkan NTP, verifikasi `contextCSN` di keduanya, centang `journalctl -u slapd` |
| `slapd` gagal memulai setelah `slapadd` | `slapadd` dijalankan sebagai `root`, meninggalkan file `.mdb` milik `root:root` | `chown -R openldap:openldap /var/lib/ldap` (atau `ldap:ldap` di RHEL) |

---

## 12. Keamanan

1. **Terapkan Enkripsi Transportasi (`olcSecurity`)**: Setel `olcSecurity: ssf=128` (atau `simple_bind=128`) di `olcDatabase={1}mdb,cn=config` sehingga `slapd` menolak Pengikatan Sederhana teks jelas melalui `ldap://` yang tidak terenkripsi.
2. **`olcAccess` dengan Hak Istimewa Terkecil**: Jangan pernah memberikan `by * read` pada `userPassword` atau PII sensitif. Batasi pengelolaan `olcRootDN` ke `ldapi:///` `EXTERNAL` jika memungkinkan.
3. **Akun Bind Khusus**: Membuat akun layanan dengan hak istimewa rendah (`uid=postfix-bind`, `uid=sssd-bind`) dengan ACL hanya-baca yang mencakup subpohon dan atribut yang diperlukan.
4. **Pencirian Kata Sandi**: Hindari `{CLEARTEXT}` atau `{MD5}`/`{SHA}` tanpa garam. Gunakan `{SSHA}` atau muat `pw-sha2` (`{SSHA512}`) / `pw-argon2` (`{ARGON2}`).
5. **Perlindungan Kunci Pribadi**: Kunci pribadi TLS (`0640`, `root:openldap`) dan pengekangan AppArmor/SELinux mencegah penyelundupan kredensial.

---

## 13. Rekayasa Lanjutan

### 13.1 Ketersediaan Tinggi: Multi-Penyedia `syncrepl` (N-Way Multi-Master)
- Tetapkan nilai `olcServerID` unik (`1 ldaps://ldap1.example.org`, `2 ldaps://ldap2.example.org`).
- Muat `syncprov` di kedua node dan konfigurasikan `olcSyncrepl` + `olcMirrorMode: TRUE` dua arah.
- Tempatkan **HAProxy** (mode TCP dengan pemeriksaan kesehatan LDAP) atau catatan **DNS SRV** di depan konsumen; menulis langsung ke satu penyedia aktif bila memungkinkan untuk menghindari konflik otak-split `entryCSN`.

### 13.2 Pengindeksan & Penyetelan LMDB
- Filter pencarian yang tidak diindeks memaksa pemindaian berurutan penuh pada `id2entry`. Tambahkan indeks ke `olcDbIndex`:
  ```ldif
  olcDbIndex: persamaan kelas objek
  olcDbIndex: uid,mail,cn eq,pres,sub
  olcDbIndex: anggota, memberOf eq
  olcDbIndex: entriUUID, entriCSN eq
  ```
  Jalankan `slapindex` (offline, sebagai `openldap`) setelah menambahkan indeks baru ke data yang ada.
- Atur `olcDbMaxSize` dengan nyaman di atas ukuran data yang diproyeksikan (misalnya, `4294967296` untuk 4 GiB) dan `olcDbCheckpoint: 1024 5` untuk ketahanan tulis.

### 13.3 Pencadangan & Pemulihan Bencana
- Selalu buat cadangan **keduanya** `cn=config` (`slapcat -n 0 -l config.ldif`) dan DIT pengguna (`slapcat -n 1 -l data.ldif`).
- **Pulihkan**: Hentikan `slapd`, hapus `/var/lib/ldap/*`, jalankan `sudo -u openldap slapadd -n 1 -l data.ldif`, dan mulai `slapd`.

---

## 14. Laboratorium Praktek

### Lab F5.1: OpenLDAP yang diperkeras dengan TLS, `memberOf`, `syncrepl`, dan Injeksi Kesalahan
1. **Tujuan Pembelajaran**: Menerapkan direktori OpenLDAP yang direplikasi dua node dengan TLS, `memberOf`/`refint`, dan integrasi klien SSSD, lalu mendiagnosis kesalahan ACL, TLS, dan replikasi yang disuntikkan.
2. **Pengetahuan yang Diperlukan**: F5 Bagian 1–13, D1 (X.509 PKI).
3. **Lingkungan yang Diperlukan**: 3 VM atau container Linux (`ldap1`, `ldap2`, `client1`) di Debian 12 atau Rocky 9.
4. **Topologi**:
   ```teks
   [client1 (SSSD)] --(ldaps:636)--> [ldap1 (Penyedia, SID=1)] <--(syncrepl/ldaps)--> [ldap2 (Konsumen, SID=2)]
   ```
5. **Pengalamatan & Penamaan**: `10.10.20.11` (`ldap1.lab.local`), `10.10.20.12` (`ldap2.lab.local`), `10.10.20.20` (`client1.lab.local`), Basis DN `dc=lab,dc=local`.
6. **Kondisi Awal**: Penginstalan OS baru, `/etc/hosts` atau DNS terisi, sertifikat CA internal didistribusikan.
7. **Tugas**:
   - Instal `slapd` dan `ldap-utils` di `ldap1` dan `ldap2`.
   - Konfigurasikan TLS (`ldaps:///`) di kedua node.
   - Muat `memberof`, `refint`, dan `syncprov` di `ldap1`.
   - Buat `ou=people`, `ou=groups`, pengguna `uid=jdoe` (`inetOrgPerson` + `posixAccount`), dan grup `cn=devs` (`groupOfNames`).
   - Konfigurasikan `refreshAndPersist` `syncrepl` di `ldap2`.
   - Konfigurasikan SSSD di `client1` dan verifikasi `getent passwd jdoe`.
8. **Perilaku yang Diharapkan**: Menambahkan `jdoe` ke `cn=devs` di `ldap1` secara otomatis mengisi `memberOf` di `jdoe` dan mereplikasi ke `ldap2` dalam waktu 1 detik.
9. **Perintah Verifikasi**:
   -`ldapsearch -H ldaps://ldap2.lab.local -x -b dc=lab,dc=local "(uid=jdoe)" memberOf`
   - `getent passwd jdoe` di `client1`.
10. **Skenario Kegagalan (Injeksi Kesalahan)**:
    - **Fault A** : Ubah `olcAccess` menjadi `ldap1` jadi `userPassword` kekurangan `by anonymous auth`. Amati `Invalid credentials (49)` pada login klien.
    - **Kesalahan B**: Arahkan `ldap2` `olcSyncrepl` ke `ldaps://10.10.20.11` (IP bukan nama host SAN) dengan `tls_reqcert=demand`. Amati kegagalan verifikasi TLS di `journalctl -u slapd`.
    - **Kesalahan C**: Jalankan `slapadd` sebagai `root` di `ldap2`, lalu coba `systemctl start slapd`. Amati izin LMDB ditolak.
11. **Pemecahan Masalah Sistematis**: Ikuti Bagian 11.1 langkah 1–10 untuk mengisolasi setiap kesalahan yang disuntikkan tanpa memulai ulang secara buta.
12. **Pembersihan & Pemulihan**: Pulihkan `olcAccess`, kembalikan `provider=ldaps://ldap1.lab.local`, `chown -R openldap:openldap /var/lib/ldap`.
13. **Eksperimen Lebih Lanjut**: Promosikan `ldap2` ke multi-penyedia (`olcMirrorMode: TRUE`) dan uji penulisan serentak.

---

## 15. Penilaian

| Tingkat | Kompetensi | Perintah Penilaian |
| :--- | :--- | :--- |
| **Level 1 (Ingat)** | Konsep inti | Jelaskan perbedaan antara `DN` dan `RDN`, dan antara `STRUCTURAL` dan `AUXILIARY` `objectClass`es. |
| **Level 2 (Pemahaman)** | Protokol & alat | Tulis perintah `ldapsearch` menggunakan StartTLS (`-ZZ`) dan filter yang menemukan semua pengguna `posixAccount` aktif yang `loginShell`-nya bukan `/sbin/nologin`. |
| **Tingkat 3 (Aplikasi)** | Implementasi | Buat kumpulan aturan `olcAccess` yang memungkinkan pengguna memperbarui `userPassword` dan `mail` mereka sendiri, pengguna anonim untuk mengautentikasi, dan akun layanan `sssd-bind` untuk membaca semua atribut kecuali `userPassword`. |
| **Level 4 (Analisis)** | Pemecahan Masalah | Seorang klien menerima `ldap_bind: Invalid credentials (49)` bahkan dengan kata sandi yang benar dan terverifikasi. Sebutkan tiga penyebab sisi server yang berbeda dan cara mengisolasi masing-masing penyebab. |
| **Level 5 (Arsitektur)** | Desain sistem | Rancang arsitektur identitas perusahaan yang toleran terhadap kesalahan yang mengintegrasikan sertifikat OpenLDAP, Kerberos, SSSD, OIDC, dan SSH, yang menjelaskan komponen mana yang menangani AuthN vs. AuthZ di setiap lapisan. |

---

## 16. Referensi

- **RFC 4510**: *Protokol Akses Direktori Ringan (LDAP): Peta Jalan Spesifikasi Teknis*
- **RFC 4511**: *Protokol Akses Direktori Ringan (LDAP): Protokol*
- **RFC 4512**: *Protokol Akses Direktori Ringan (LDAP): Model Informasi Direktori*
- **RFC 4513**: *Protokol Akses Direktori Ringan (LDAP): Metode Otentikasi dan Mekanisme Keamanan*
- **RFC 4514**: *Protokol Akses Direktori Ringan (LDAP): Representasi String dari Nama Terhormat*
- **RFC 4515**: *Protokol Akses Direktori Ringan (LDAP): Representasi String Filter Pencarian*
- **RFC 4533**: *Operasi Sinkronisasi Konten Protokol Akses Direktori Ringan (LDAP) (`syncrepl`)*
- **RFC 2849**: *Format Pertukaran Data LDAP (LDIF) - Spesifikasi Teknis*
- **RFC 4120**: *Layanan Otentikasi Jaringan Kerberos (V5)*
- **Panduan Administrator OpenLDAP 2.6**: https://www.openldap.org/doc/admin26/
- **Halaman Manual Linux**: `slapd(8)`, `slapd-config(5)`, `slapd.access(5)`, `slapd-mdb(5)`, `ldapsearch(1)`, `ldapmodify(1)`, `slapcat(8)`, `sssd-ldap(5)`
