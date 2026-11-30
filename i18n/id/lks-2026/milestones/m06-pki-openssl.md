---
i18n:
  source: lks-2026/milestones/m06-pki-openssl.md
  source_hash: 7680b56de018
  status: translated
---

# Milestone 06: Infrastruktur Kunci Publik Internal (PKI) dengan OpenSSL

**Host Target**: `int-mail.nusantara.id` (`10.0.1.10/24`, Root CA) + OS Trust Store di semua 6 host LKS  
**OS Utama**: Debian 12 (Bookworm) — setara dengan RHEL 9 / Rocky 9 di toko terpercaya  
**Artefak**: `/opt/grading/ca/ca.pem`, `/opt/grading/ca/web.pem`, `/opt/grading/ca/mail.pem`

---

## A. Tujuan Pembelajaran

Pada akhir pencapaian ini, Anda akan dapat merancang dan mengoperasikan **Infrastruktur Kunci Publik (PKI)** internal X.509 menggunakan **OpenSSL** di Debian 12. Anda akan membuat **Nusantara Root CA** yang ditandatangani sendiri (`CA:TRUE`, `keyCertSign`, `cRLSign`), menerbitkan sertifikat server berkemampuan SAN untuk tingkat web (`web.pem`) dan tingkat mail/LDAP (`mail.pem`), distribusikan dan instal `ca.pem` ke penyimpanan kepercayaan OS di seluruh 6 host, dan membedah tata bahasa `openssl req`, `openssl x509`, `openssl verify`, `openssl s_client`, dan `openssl.cnf`.

---

## B. Prasyarat & Konteks Topologi

### Prasyarat
- Selesai **Tonggak Pencapaian 04 (`bind9`)**: `www.nusantara.id`, `www.int.nusantara.id`, dan `int-mail.nusantara.id` diselesaikan melalui DNS.
- Pemahaman tentang kriptografi asimetris (pasangan kunci RSA/ECDSA) dan otentikasi server TLS.

### Topologi Distribusi PKI LKS 2026
`int-mail.nusantara.id` bertindak sebagai **Root CA** offline/internal, menyimpan kunci pribadi dengan aman di bawah `/opt/grading/ca/private/` (`chmod 700`). Sertifikat Root CA publik (`/opt/grading/ca/ca.pem`) didistribusikan ke **semua 6 host** dalam topologi LKS (Gateway/Router, `int-mail`, `web-lb`, `web-01`, `web-02`/`ansible`, dan klien internal) sehingga setiap klien TLS tingkat OS (`curl`, `openssl`, `apt`, Postfix, Dovecot, Nginx/HAProxy) mempercayai sertifikat internal tanpa peringatan.

---

## C. Sejarah, Terminologi & Standar

### Sejarah Singkat
Infrastruktur Kunci Publik berevolusi dari terobosan kriptografi kunci publik Whitfield Diffie dan Martin Hellman pada tahun 1976 dan standar **ITU-T X.509** (1988) untuk mengikat kunci publik ke identitas melalui tanda tangan digital. Di internet, **RFC 5280** mendefinisikan profil sertifikat dan CRL X.509 v3, sedangkan **OpenSSL** (bercabang dari SSLeay pada tahun 1998) adalah pustaka TLS/kripto dasar dan toolkit CLI di Linux.

### Identitas Kriptografi dan Ekstensi X.509
Mengamankan saluran transport di seluruh layanan enterprise menuntut penguasaan infrastruktur kunci publik dan validasi sertifikat X.509:
- **Arsitektur Sertifikat Standar X.509 v3**: Profil data ASN.1 terstruktur (`RFC 5280`) yang mengikat kunci publik subjek ke identitas otoritatif melalui tanda tangan digital kriptografi, diverifikasi melalui batasan ekstensi kritis.
- **Otoritas Sertifikat (`CA`)**: Otoritas penandatangan tepercaya yang kunci privatnya mengesahkan intermediate tingkat bawah atau sertifikat daun (leaf) entitas akhir. Sertifikat CA secara eksplisit ditandai oleh ekstensi kritis `Basic Constraints: CA:TRUE`.
- **Permintaan Penandatanganan Sertifikat (`CSR`)**: Dokumen standar PKCS #10 (`RFC 2986`) yang menggabungkan kunci publik pemohon, Subject DN, dan ekstensi yang diminta, ditandatangani dengan kunci privat pemohon untuk membuktikan bukti kepemilikan (proof-of-possession).
- **Subject Alternative Names (`SAN`)**: Ekstensi wajib X.509 (`subjectAltName`) yang menentukan nama host DNS dan alamat IP yang valid. Dalam TLS modern (diatur oleh RFC 6125 dan CA/Browser Forum), mesin klien **sepenuhnya mengabaikan** bidang lama `Common Name` (`CN`) dan memvalidasi identitas secara eksklusif terhadap entri SAN.
- **Privacy-Enhanced Mail (`PEM`)**: Format kontainer ASCII standar yang membungkus struktur ASN.1 biner DER mentah dalam string Base64 yang dibatasi oleh pembatas enkapsulasi eksplisit (`-----BEGIN CERTIFICATE-----`).
- **Batasan Basic Constraints**: Ekstensi X.509 kritis yang menyatakan apakah suatu sertifikat milik Otoritas Sertifikat (`CA:TRUE`) atau server daun (`CA:FALSE`), mencegah pelaku berbahaya menggunakan sertifikat server untuk menandatangani sertifikat palsu.
- **Bendera Penggunaan Kunci (`keyUsage`)**: Bitmask kriptografi yang memberlakukan operasi yang diizinkan untuk pasangan kunci (misalnya, membatasi CA ke `keyCertSign` dan `cRLSign`, sementara server TLS menerima `digitalSignature` dan `keyEncipherment`).
- **Penyimpanan Kepercayaan Sistem Operasi (Trust Store)**: Repositori terpusat dari sertifikat jangkar (`/etc/ssl/certs/ca-certificates.crt` di Debian) di mana semua utilitas sistem (`curl`, `openssl`, Postfix, Dovecot, Nginx) mengevaluasi jalur sertifikasi X.509.

### Standar yang Mengatur
- **RFC 5280**: Sertifikat Infrastruktur Kunci Publik Internet X.509 dan Profil Daftar Pencabutan Sertifikat (CRL).
- **RFC 2986**: PKCS #10: Spesifikasi Sintaks Permintaan Sertifikasi (format CSR).
- **RFC 6125 / RFC 2818**: Representasi dan Verifikasi Identitas Layanan Aplikasi Berbasis Domain (validasi SAN).
- **RFC 8410**: Pengidentifikasi Algoritma untuk Ed25519, Ed448, X25519, dan X448 untuk Digunakan dalam Sertifikat X.509.

---

## D. Konsep Inti & Fundamental

### Model Mental Progresif
1. **Level 1 — Analogi Intuitif (Paspor & Kedutaan Besar)**: **Root CA** yang ditandatangani sendiri seperti kantor paspor negara yang stempelnya dipercaya semua orang sebelumnya (dipasang di `/etc/ssl/certs/`). **CSR** adalah permohonan paspor Anda yang berisi foto (kunci publik) dan identitas Anda, yang ditandatangani oleh Anda. **Sertifikat Daun** (`web.pem`) adalah paspor berstempel yang dikeluarkan oleh CA, mencantumkan penyeberangan perbatasan yang tepat (nama host di **SAN**) yang valid.
2. **Level 2 — Struktur & Batasan X.509 v3**: Setiap sertifikat adalah struktur DER ASN.1 yang mengikat `Subject` + `Public Key` + `Validity` + `Extensions` (`basicConstraints`, `keyUsage`, `extendedKeyUsage`, `subjectAltName`), ditandatangani secara kriptografis oleh kunci pribadi `Issuer`.
3. **Level 3 — Jalur Verifikasi Kernel & Pustaka**: Saat `curl` atau `openssl s_client` terhubung, server mengirimkan sertifikat daunnya (dan perantara apa pun) dalam pesan TLS `Certificate`. Klien mengarahkan rantai ke Trust Anchor lokal menggunakan symlink hash subjek $O(1)$ (`<hash>.0`) di `/etc/ssl/certs/`, memverifikasi setiap tanda tangan RSA/ECDSA, memeriksa `Not Before`/`Not After` dengan jam sistem, dan mencocokkan nama host TLS SNI dengan `subjectAltName`.

### 1. Rantai Kepercayaan
Klien TLS memvalidasi sertifikat server dengan menjalankan rantai tanda tangan hingga **Trust Anchor** (Root CA di `/etc/ssl/certs/`):
1. Verifikasi tanda tangan sertifikat daun (`web.pem`) menggunakan kunci publik Root CA (`ca.pem`).
2. Pastikan `ca.pem` memiliki `Basic Constraints: CA:TRUE` (kritis) dan `Key Usage: Certificate Sign`.
3. Pastikan waktu saat ini berada dalam `Not Before` dan `Not After`.
4. Verifikasi nama host yang diminta (misalnya, `www.int.nusantara.id`) cocok dengan entri di **SAN** (`DNS:www.int.nusantara.id`) daun.

### 2. Mengapa `critical` Penting pada Ekstensi CA
Di RFC 5280, penandaan `basicConstraints = critical, CA:TRUE` dan `keyUsage = critical, keyCertSign, cRLSign` menginstruksikan validator X.509 mana pun yang **harus** memahami batasan ini untuk menolak sertifikat jika tidak dapat menerapkannya—mencegah sertifikat daun menyamar sebagai CA.

### 3. PEM vs. DER vs. Kumpulan Kunci
- **`.pem` / `.crt`**: Sertifikat atau kunci X.509 berkode Base64.
- **`.key`**: Kunci pribadi PKCS #8 / RSA yang tidak terenkripsi atau terenkripsi dengan frasa sandi (`chmod 600`).
- **`.csr`**: Permintaan Penandatanganan Sertifikat PKCS #10.

### 4. Pengorbanan Rekayasa
| Sumbu Keputusan | Opsi A | Opsi B | Pilihan Teknik LKS 2026 |
| :--- | :--- | :--- | :--- |
| **Algoritma Asimetris** | **RSA (`2048`/`4096`-bit)**: Kompatibilitas universal di semua klien TLS lama, Postfix, Dovecot, dan OpenLDAP; kunci yang lebih besar dan penandatanganan yang lebih lambat. | **ECDSA (`P-256`) / Ed25519**: kunci 256-bit dengan keamanan ~128-bit, sertifikat kecil, dan jabat tangan TLS yang cepat; kesenjangan kompatibilitas sesekali pada peralatan lama. | **RSA-4096** (Root CA) + **RSA-2048** (sertifikat daun) untuk kompatibilitas 100% di seluruh tumpukan email/web/LDAP Debian 12, dihasilkan melalui `openssl genpkey` modern. |
| **Model Kepercayaan** | **Sertifikat Daun yang Ditandatangani Sendiri**: Cepat dibuat, tetapi setiap klien harus menyematkan setiap sertifikat layanan individual. | **CA Root Internal + Sertifikat Daun**: Percayai 1 Root CA (`ca.pem`) di seluruh 6 host; putar atau tambahkan sertifikat daun kapan saja tanpa perubahan klien. | **Root CA Internal** (`Nusantara Root CA`) didistribusikan ke semua penyimpanan kepercayaan OS 6 host. |
| **Validitas Daun** | **10 tahun (`3650` hari)**: Jarang habis masa berlakunya, namun radius ledakan sangat besar jika kunci bocor. | **~27 bulan (`825` hari) atau 398 hari**: Sesuai dengan batas klien TLS modern (sertifikat Apple/Chrome/NSS >825d/398d ditolak). | **`3650` hari** untuk Root CA; **`825` hari** untuk `web.pem` dan `mail.pem`. |

---

## E. Arsitektur Sistem & Aliran Data

```mermaid
flowchart TD
    CAKey["ca.key (4096-bit RSA, chmod 600)"] -->|"Self-sign (openssl req -x509)"| CACert["/opt/grading/ca/ca.pem (CN=Nusantara Root CA)"]
    WebKey["web.key (2048-bit RSA)"] -->|"openssl req -new"| WebCSR["web.csr"]
    MailKey["mail.key (2048-bit RSA)"] -->|"openssl req -new"| MailCSR["mail.csr"]
    WebCSR -->|"Signed by ca.key + web_ext"| WebCert["/opt/grading/ca/web.pem (SAN: www.nusantara.id, www.int.nusantara.id)"]
    MailCSR -->|"Signed by ca.key + mail_ext"| MailCert["/opt/grading/ca/mail.pem (SAN: int-mail.nusantara.id)"]
    CACert -->|"Copied to all 6 hosts"| TrustStore["/usr/local/share/ca-certificates/nusantara-ca.crt -> update-ca-certificates"]
```


### Debian 12 vs. RHEL-Family Trust Store
| Aspek | Debian 12 (Bookworm) | RHEL 9 / Rocky 9 |
| :--- | :--- | :--- |
| **Masuk ke direktori CA** | `/usr/local/share/ca-certificates/` | `/etc/pki/ca-trust/source/anchors/` |
| **Ekstensi file yang diperlukan** | **`.crt`** (wajib! `.pem` diabaikan oleh `update-ca-certificates`) | `.crt` atau `.pem` |
| **Perintah bangun kembali** | `sudo update-ca-certificates` | `sudo update-ca-trust extract` |
| **Paket sistem gabungan** | `/etc/ssl/certs/ca-certificates.crt` | `/etc/pki/tls/certs/ca-bundle.crt` |

---

## F. Mekanisme Internal & Interaksi Kernel/Daemon

1. **CSPRNG (`/dev/urandom` / `getrandom(2)`)**: OpenSSL menyemai PRNG-nya dari syscall `getrandom()` kernel Linux saat membuat `ca.key`, `web.key`, dan `mail.key`.
2. **`/etc/ssl/certs/` Tertaut Hash**: `update-ca-certificates` melakukan dua hal:
   - Menambahkan setiap `.crt` di `/usr/local/share/ca-certificates/` ke `/etc/ssl/certs/ca-certificates.crt`.
   - Membuat symlink `c_rehash` (misalnya `<8-hex-hash>.0 -> nusantara-ca.pem`) di `/etc/ssl/certs/` sehingga `SSL_CTX_set_default_verify_paths()` OpenSSL dapat menemukan CA berdasarkan hash subjek dalam waktu $O(1)$.
3. **Izin File Kunci Pribadi**: Daemon seperti `slapd`, `dovecot`, dan `nginx` menghilangkan hak istimewa setelah membaca kunci atau membaca kunci sebagai pengguna layanannya. Kunci harus berupa `chmod 600` (dimiliki oleh `root` atau pengguna layanan, tidak pernah dapat dibaca oleh dunia).

---

## G. Anatomi Komando

Setiap subperintah OpenSSL di bawah mengikuti **10 bagian Pedagogi Perintah (A–J)**.

### 1. `openssl genpkey` (Buat Kunci Pribadi)

#### A. Masalah & Motivasi
Setiap sertifikat X.509 mengikat **kunci publik** ke identitas, sedangkan **kunci pribadi** yang terkait membuktikan kepemilikan selama jabat tangan TLS atau menandatangani sertifikat turunan. Anda memerlukan perintah modern dan terpadu yang berasal dari kernel CSPRNG (`getrandom(2)`) dan menghasilkan kunci pribadi PKCS #8 di RSA, ECDSA, dan Ed25519 tanpa alat khusus algoritme lama (`genrsa`, `ecparam`).

#### B. Identitas Perintah
- **Biner**: `/usr/bin/openssl` (subperintah `genpkey`, paket `openssl`).
- **Format Output**: PKCS #8 PEM (`-----BEGIN PRIVATE KEY-----`) secara default (tidak seperti `genrsa` lama yang menghasilkan PKCS #1 `-----BEGIN RSA PRIVATE KEY-----`).

#### C. Tata Bahasa Sintaks

```text
openssl genpkey -algorithm ALG [-pkeyopt opt:val ...] [-aes-256-cbc] [-out file.key]
```


#### D. Penjelasan Token demi Token

```bash
sudo openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:4096 -out /opt/grading/ca/private/ca.key
```

| Tanda | Peran | Mekanik & Detail |
| :--- | :--- | :--- |
| `openssl genpkey` | Sub-perintah | Generator kunci pribadi terpadu (menggantikan `genrsa` dan `gendsa` yang tidak digunakan lagi). |
| `-algorithm RSA` | Algoritma kunci | Pilih `RSA`, `EC`, atau `ED25519`. |
| `-pkeyopt rsa_keygen_bits:4096` | Parameter algoritma | Menetapkan modulus 4096-bit untuk Root CA (gunakan `2048` untuk kunci daun, atau `ec_paramgen_curve:P-256` untuk ECDSA). |
| `-out ...ca.key` | Jalur keluaran | Menulis kunci PKCS #8 yang dikodekan PEM (jika dihilangkan, akan dicetak ke `stdout`). |

#### E. Analisis Keputusan Rekayasa
- **`genpkey` vs `genrsa`**: `genpkey` adalah antarmuka OpenSSL 1.1+/3.x modern resmi yang mendukung semua algoritme dan PKCS #8; `genrsa` masih berfungsi untuk skrip RSA saja tetapi merupakan versi lama.
- **Frase Sandi (`-aes-256-cbc`) vs Tidak Terenkripsi**: Mengenkripsi `ca.key` menambah pertahanan mendalam untuk CA offline; kunci server (`web.key`, `mail.key`) harus tidak terenkripsi sehingga daemon systemd (`nginx`, `slapd`, `dovecot`) dapat melakukan booting tanpa pengawasan.

#### F. Semantik I/O
- **Input**: Membaca entropi dari kernel `getrandom(2)` / `/dev/urandom`.
- **Output**: Menulis kunci pribadi PEM ke `-out` (atau `stdout`); mencetak titik kemajuan (`.`/`+`) ke `stderr` untuk generasi perdana RSA.
- **Jebakan Izin**: OpenSSL menghormati shell Anda `umask` (`0022` → `0644`!). Selalu jalankan `umask 077` atau `chmod 600` segera setelah membuat kunci.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
sudo openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out /opt/grading/ca/private/web.key
sudo chmod 600 /opt/grading/ca/private/web.key
head -n 1 /opt/grading/ca/private/web.key
# Expected: -----BEGIN PRIVATE KEY-----
```


#### H. Variasi & Contoh Kontra
- **ECDSA P-256**: `openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out ec.key`
- **Ed25519**: `openssl genpkey -algorithm ED25519 -out ed.key`
- **Contoh tandingan**: Membuat kunci ke `/opt/grading/ca/private/` tanpa `chmod 600` membuat kunci dapat dibaca oleh `root` hanya jika direktori induknya adalah `chmod 700`, namun jika dipindahkan ke `/etc/ssl/private/` dengan `0644`, pengguna lokal mana pun dapat mencuri kunci pribadi.

#### I. Verifikasi & Pemecahan Masalah
- Verifikasi integritas kunci: `openssl pkey -in web.key -check -noout` (output `Key is valid`).

#### J. Penemuan & Transfer
- `man 1 openssl-genpkey`, `man 1 openssl-pkey`.

---

### 2. `openssl req` (Hasilkan Root CA atau CSR)

#### A. Masalah & Motivasi
Untuk mendapatkan sertifikat yang ditandatangani dari CA—atau untuk mem-bootstrap Root CA yang ditandatangani sendiri—Anda harus mengemas kunci publik, Nama Terbedakan Subjek (`/C=ID/O=Nusantara/CN=...`), dan meminta ekstensi X.509 ke dalam CSR PKCS #10 standar atau sertifikat X.509 v3 yang ditandatangani sendiri.

#### B. Identitas Perintah
- **Biner**: `/usr/bin/openssl` (sub-perintah `req`).
- **Standar**: RFC 2986 (PKCS #10 CSR) dan RFC 5280 (bila `-x509` ditentukan).

#### C. Tata Bahasa Sintaks

```text
openssl req [-x509] [-new] [-nodes] -key keyfile [-sha256] [-days N]
            [-config cnf] [-extensions sec] [-subj "/C=../O=../CN=.."] -out outfile
```


#### D. Penjelasan Token demi Token

```bash
openssl req -x509 -new -nodes -key ca.key -sha256 -days 3650 -config openssl-ca.cnf -extensions v3_ca -out /opt/grading/ca/ca.pem
```

| Tanda | Peran | Mekanik & Detail |
| :--- | :--- | :--- |
| `openssl req` | Sub-perintah | CSR PKCS #10 dan pembuat sertifikat X.509 yang ditandatangani sendiri. |
| `-x509` | Mode tanda tangan mandiri | Menghasilkan sertifikat X.509 yang ditandatangani sendiri, bukan CSR. |
| `-new` | Permintaan baru | Membaca `[ dn ]` / meminta bidang DN Subjek. |
| `-nodes` | Tidak ada enkripsi DES | Menyimpan kunci apa pun yang baru dibuat tanpa terenkripsi (tidak boleh dijalankan jika `-key` sudah disediakan). |
| `-key ca.key` | Masukkan kunci pribadi | Menandatangani CSR atau sertifikat yang ditandatangani sendiri menggunakan `ca.key`. |
| `-sha256` | Algoritma intisari | Menggunakan SHA-256 untuk tanda tangan (jangan pernah menggunakan SHA-1/MD5 yang tidak digunakan lagi). |
| `-days 3650` | Masa berlaku | Menyetel `Not After` ke 10 tahun dari sekarang (hanya valid dengan `-x509`). |
| `-config openssl-ca.cnf` | File konfigurasi | Membaca bidang DN (`prompt = no`) dan bagian ekstensi. |
| `-extensions v3_ca` | Bagian ekstensi | Menyematkan `[ v3_ca ]` (`basicConstraints`, `keyUsage`) ke dalam sertifikat X.509 v3. |
| `-out /opt/grading/ca/ca.pem` | Berkas keluaran | Menulis sertifikat berkode PEM. |

#### E. Analisis Keputusan Rekayasa
- **`-subj` vs `-config` dengan `prompt = no`**: `-subj "/C=ID/O=Nusantara/CN=www.nusantara.id"` ideal untuk CSR daun satu baris; `-config openssl-ca.cnf` lebih bersih untuk Root CA yang memerlukan ekstensi `v3_ca` yang kompleks.

#### F. Semantik I/O
- **Masukan**: Kunci pribadi (`-key`) + konfigurasi (`-config`).
- **Output (`-out`)**: PEM `CERTIFICATE` (dengan `-x509`) atau `CERTIFICATE REQUEST` (tanpa `-x509`).

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
openssl req -new -key /opt/grading/ca/private/web.key -subj "/C=ID/O=Nusantara/CN=www.nusantara.id" -out /opt/grading/ca/web.csr
openssl req -in /opt/grading/ca/web.csr -noout -subject
# Expected: subject=C = ID, O = Nusantara, CN = www.nusantara.id
```


#### H. Variasi & Contoh Kontra
- **Kunci sekali pakai + sertifikat**: `openssl req -x509 -newkey rsa:2048 -nodes -keyout k.key -out c.pem -days 365 -subj "/CN=test"`
- **Contoh tandingan**: Menghilangkan `-x509` saat membuat `ca.pem` akan menghasilkan `.csr` (`-----BEGIN CERTIFICATE REQUEST-----`), yang ditolak oleh `update-ca-certificates` dan `openssl verify`.

#### I. Verifikasi & Pemecahan Masalah
- Periksa CSR: `openssl req -in web.csr -noout -text -verify` (`verify OK` membuktikan tanda tangan CSR cocok dengan kunci publik yang tertanam).

#### J. Penemuan & Transfer
-`man 1 openssl-req`.

---

### 3. `openssl x509` (Menandatangani CSR & Memeriksa Sertifikat)

#### A. Masalah & Motivasi
CSR hanyalah *permintaan* yang tidak ditandatangani dari pemohon. Root CA harus menandatanganinya, menetapkan nomor seri unik, menetapkan tanggal validitas, dan secara eksplisit melampirkan ekstensi X.509 v3 (terutama `subjectAltName`, yang dihapus oleh `openssl x509 -req` secara default!). Anda juga perlu mendekode sertifikat biner/PEM menjadi teks yang dapat dibaca manusia selama audit.

#### B. Identitas Perintah
- **Biner**: `/usr/bin/openssl` (sub-perintah `x509`).
- **Peran**: Penandatangan sertifikat, pemeriksa, dan pengonversi format X.509 serbaguna (PEM ↔ DER).

#### C. Tata Bahasa Sintaks

```text
# Signing mode:
openssl x509 -req -in csr -CA ca.pem -CAkey ca.key [-CAcreateserial] -out cert.pem -days N -sha256 [-extfile cnf -extensions sec]
# Inspection mode:
openssl x509 -in cert.pem -noout [-text] [-subject] [-issuer] [-dates] [-ext subjectAltName]
```


#### D. Penjelasan Token demi Token

```bash
openssl x509 -req -in web.csr -CA /opt/grading/ca/ca.pem -CAkey ca.key -CAcreateserial -out /opt/grading/ca/web.pem -days 825 -sha256 -extfile web-ext.cnf -extensions v3_req
```

| Tanda | Peran | Mekanik & Detail |
| :--- | :--- | :--- |
| `openssl x509` | Sub-perintah | Utilitas penandatanganan, konversi, dan inspeksi sertifikat X.509. |
| `-req` | Mode masukan CSR | Menunjukkan `-in` adalah CSR PKCS #10 dan bukan sertifikat yang sudah ada. |
| `-in web.csr` | Masukkan CSR | Permintaan penandatanganan sertifikat untuk ditandatangani. |
| `-CA ... -CAkey ...` | Kredensial penerbit | Menentukan sertifikat CA dan kunci privat CA yang digunakan untuk menandatangani. |
| `-CAcreateserial` | Pelacak serial | Membuat `ca.srl` (jika hilang) dan memberikan nomor seri unik. |
| `-days 825` | Umur daun | Berlaku selama 825 hari (~27 bulan). |
| `-extfile web-ext.cnf` | File ekstensi | **Penting**: `openssl x509 -req` *tidak* menyalin SAN dari CSR secara default; Anda harus secara eksplisit meneruskan `-extfile` + `-extensions`. |
| `-extensions v3_req` | Nama bagian | Memilih `[ v3_req ]` yang berisi `subjectAltName`. |

#### E. Analisis Keputusan Rekayasa
- **`openssl x509 -req` vs `openssl ca`**: `openssl ca` mempertahankan database stateful `index.txt` dan arsip `newcerts/` (berlebihan untuk PKI internal kecil), sedangkan `openssl x509 -req` tidak memiliki kewarganegaraan, dapat skrip, dan deterministik untuk LKS 2026.

#### F. Semantik I/O
- **Input**: CSR (`-in`), sertifikat CA (`-CA`), kunci CA (`-CAkey`), konfigurasi ekstensi (`-extfile`).
- **Output**: Sertifikat PEM yang ditandatangani (`-out`), ditambah file efek samping `ca.srl` di direktori CA.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
openssl x509 -in /opt/grading/ca/web.pem -noout -subject -issuer -ext subjectAltName
# Expected:
# subject=C = ID, O = Nusantara, CN = www.nusantara.id
# issuer=C = ID, ST = DKI Jakarta, L = Jakarta, O = Nusantara, CN = Nusantara Root CA
# X509v3 Subject Alternative Name:
#     DNS:www.nusantara.id, DNS:www.int.nusantara.id
```


#### H. Variasi & Contoh Kontra
- **PEM ke DER**: `openssl x509 -in ca.pem -outform DER -out ca.der`
- **Contoh tandingan**: Penandatanganan tanpa `-extfile` menghasilkan sertifikat dengan **tanpa SAN**; `curl` modern, browser, dan klien TLS Go/Python menolaknya meskipun `CN` cocok.

#### I. Verifikasi & Pemecahan Masalah
- Periksa kecocokan kunci-ke-sertifikat (OpenSSL 3.x): bandingkan `openssl x509 -in web.pem -noout -pubkey | sha256sum` dengan `openssl pkey -in web.key -pubout | sha256sum`.

#### J. Penemuan & Transfer
- `man 1 openssl-x509`, `man 5 x509v3_config`.

---

### 4. `openssl verify` (Validasi Rantai Kepercayaan)

#### A. Masalah & Motivasi
Sertifikat mungkin terlihat valid di `openssl x509 -text` namun masih gagal dalam verifikasi TLS karena perantara yang hilang, `basicConstraints` yang salah, tanggal kedaluwarsa, atau penyimpanan kepercayaan OS yang tidak diperbarui. `openssl verify` menjalankan mesin validasi jalur X.509 secara offline.

#### B. Identitas Perintah
- **Biner**: `/usr/bin/openssl` (sub-perintah `verify`).

#### C. Tata Bahasa Sintaks

```text
openssl verify [-CAfile ca.pem] [-untrusted chain.pem] [-purpose sslserver] leaf.pem
```


#### D. Penjelasan Token demi Token

```bash
openssl verify -CAfile /opt/grading/ca/ca.pem /opt/grading/ca/web.pem
```

| Tanda | Peran | Mekanik & Detail |
| :--- | :--- | :--- |
| `openssl verify` | Sub-perintah | Menjalankan pembuatan jalur X.509 dan verifikasi tanda tangan. |
| `-CAfile /opt/grading/ca/ca.pem` | Jangkar Kepercayaan Eksplisit | Mengganti penyimpanan kepercayaan sistem untuk menguji `ca.pem` secara langsung (hilangkan `-CAfile` untuk menguji `/etc/ssl/certs/`!). |
| `/opt/grading/ca/web.pem` | Sertifikat daun sasaran | Sertifikat untuk divalidasi. |

#### E. Analisis Keputusan Rekayasa
- **Dengan `-CAfile` vs Tanpa `-CAfile`**: Jalankan **dengan** `-CAfile` di host CA tepat setelah penandatanganan untuk memverifikasi perhitungannya; jalankan **tanpa** `-CAfile` di semua 6 host setelah `update-ca-certificates` untuk membuktikan penyimpanan kepercayaan OS terhubung dengan benar.

#### F. Semantik I/O
- **Keluaran (`stdout`)**: `/opt/grading/ca/web.pem: OK` (keluar dari `0`).
- **Kesalahan (`stderr`)**: `error 20 at 0 depth lookup: unable to get local issuer certificate` (keluar dari `2`).

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
openssl verify /opt/grading/ca/web.pem
# Expected: /opt/grading/ca/web.pem: OK
```


#### H. Variasi & Contoh Kontra
- **Verifikasi tujuan**: `openssl verify -purpose sslserver /opt/grading/ca/web.pem`
- **Contoh tandingan**: `openssl verify` **tidak** memeriksa nama host (SAN) karena tidak mengetahui URL apa yang Anda sambungkan; gunakan `openssl verify -verify_hostname www.int.nusantara.id web.pem` untuk validasi SAN!

#### I. Verifikasi & Pemecahan Masalah
- Keluar dari `0` = rantai yang valid; Keluar dari `2` = kesalahan rantai/kepercayaan/kedaluwarsa.

#### J. Penemuan & Transfer
-`man 1 openssl-verify`.

---

### 5. `openssl s_client` (Tes Jabat Tangan & Kepercayaan TLS Langsung)

#### A. Masalah & Motivasi
`openssl verify` offline membuktikan bahwa file di disk valid, tetapi tidak dapat membuktikan bahwa daemon yang berjalan (`nginx`, `haproxy`, `slapd`, `dovecot`) benar-benar memberikan sertifikat yang benar, mengirimkan respons SNI yang benar, dan lolos verifikasi kepercayaan OS melalui jaringan.

#### B. Identitas Perintah
- **Biner**: `/usr/bin/openssl` (sub-perintah `s_client`).

#### C. Tata Bahasa Sintaks

```text
openssl s_client -connect host:port [-servername sni] [-starttls smtp|imap|ldap] [-verify_return_error] </dev/null
```


#### D. Penjelasan Token demi Token

```bash
openssl s_client -connect www.int.nusantara.id:443 -servername www.int.nusantara.id -verify_return_error </dev/null
```

| Tanda | Peran | Mekanik & Detail |
| :--- | :--- | :--- |
| `openssl s_client` | Sub-perintah | Klien TLS/SSL diagnostik. |
| `-connect host:port` | sasaran TCP | Terhubung ke `www.int.nusantara.id` pada port `443`. |
| `-servername ...` | SNI (Indikasi Nama Server) | Mengirimkan ekstensi TLS SNI sehingga server yang dihosting virtual mengembalikan sertifikat yang benar. |
| `-verify_return_error` | Kode keluar yang ketat | Memaksa `s_client` untuk keluar dari angka bukan nol jika verifikasi sertifikat gagal (secara default `s_client` mencetak kesalahan tetapi keluar dari `0`!). |
| `</dev/null` | EOF stdin | Menutup input segera setelah jabat tangan sehingga `s_client` tidak hang menunggu pengetikan interaktif. |

#### E. Analisis Keputusan Rekayasa
- **Selalu tambahkan `-verify_return_error` dalam skrip**: Tanpanya, `openssl s_client` mengembalikan keluar `0` bahkan di `Verify return code: 20 (unable to get local issuer certificate)`.

#### F. Semantik I/O
- **Output (`stdout`)**: Rantai sertifikat lengkap, versi TLS yang dinegosiasikan (`TLSv1.3`), cipher suite, dan `Verify return code: 0 (ok)`.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
openssl s_client -connect int-mail.nusantara.id:389 -starttls ldap -verify_return_error </dev/null 2>/dev/null | grep "Verify return code"
```


#### H. Variasi & Contoh Kontra
- **Mulai pengujian TLS**: Tambahkan `-starttls ldap`, `-starttls smtp`, atau `-starttls imap` untuk protokol yang meningkatkan koneksi teks biasa.
- **Contoh tandingan**: Menghilangkan `-servername` saat menguji host virtual HAProxy/Nginx berbasis SNI menyebabkan server mengembalikan sertifikat defaultnya atau gagal dalam jabat tangan.

#### I. Verifikasi & Pemecahan Masalah
- Cari `Verify return code: 0 (ok)` di bagian bawah keluaran. Kode bukan nol (`18` = ditandatangani sendiri, `19` = ditandatangani sendiri dalam rantai, `20` = penerbit hilang, `62` = nama host tidak cocok) menunjukkan kesalahan sebenarnya.

#### J. Penemuan & Transfer
-`man 1 openssl-s_client`.

---

## H. Anatomi Konfigurasi: Tata Bahasa `openssl.cnf`

OpenSSL menggunakan tata bahasa konfigurasi **gaya INI** dengan tipuan penunjuk bagian.

### 1. Tata Bahasa Tingkat Karakter

```ini
# '#' starts a comment anywhere on a line
[ req ]                          # '[' and ']' delimit section headers
default_bits        = 4096       # '=' assigns key-value; surrounding spaces ignored
prompt              = no
default_md          = sha256
distinguished_name  = dn         # Value 'dn' points to section [ dn ]
x509_extensions     = v3_ca      # Value 'v3_ca' points to section [ v3_ca ]

[ v3_ca ]
subjectKeyIdentifier   = hash
authorityKeyIdentifier = keyid:always,issuer   # ':' separates option modifiers; ',' separates list items
basicConstraints       = critical, CA:TRUE    # 'critical' is a comma-separated flag
keyUsage               = critical, keyCertSign, cRLSign

[ v3_req ]
subjectAltName         = @alt_names           # '@' dereferences a named sub-section

[ alt_names ]
DNS.1 = www.nusantara.id         # '.' creates indexed keys because INI keys must be unique!
DNS.2 = www.int.nusantara.id
```


| Karakter / Token | Peran Sintaksis yang Tepat | Perangkap Umum |
| :--- | :--- | :--- |
| `[` dan `]` | **Pembatas header bagian** (`[ req ]`, `[ v3_req ]`). | Salah ketik pada nama bagian menyebabkan fallback senyap atau `error loading section`. |
| `=` | **Penetapan nilai kunci**. Spasi di sekitar `=` dihilangkan. | `=` yang hilang menyebabkan kesalahan sintaksis pada pemuatan konfigurasi. |
| `#` | **Penanda komentar**. Segala sesuatu setelah `#` di telepon diabaikan. | Menggunakan `#` di dalam nilai DN tanpa tanda kutip. |
| `@` | **Awalan referensi bagian** (`subjectAltName = @alt_names`). Memberitahu OpenSSL untuk membaca semua kunci di `[ alt_names ]`. | Menulis `subjectAltName = alt_names` (`@` hilang) memperlakukan `alt_names` sebagai string literal dan gagal! |
| `.` | **Akhiran kunci yang diindeks** (`DNS.1`, `DNS.2`, `IP.1`). Diperlukan karena parser INI menimpa kunci duplikat (`DNS = a` maka `DNS = b` hanya menyimpan `b`). | Menulis `DNS = host1` dan `DNS = host2` secara diam-diam menghapus `host1`! |
| `,` | **Pemisah daftar** untuk ekstensi multi-nilai (`critical, CA:TRUE` atau `digitalSignature, keyEncipherment`). | `,` yang hilang setelah `critical` (`critical CA:TRUE`) gagal dalam penguraian X.509v3. |
| `:` | **Pemisah jenis/pengubah** (`CA:TRUE`, `keyid:always`, `DNS:www.nusantara.id`). | Menggunakan `=` alih-alih `:` di dalam nilai ekstensi (`CA=TRUE` tidak valid). |
| `/` | **Pembatas DN subjek** di CLI `-subj "/C=ID/O=Nusantara/CN=..."`. | Harus dimulai dengan `/` dan keluar dari `/` literal sebagai `\/`. |
| `$` / `${ENV::VAR}` | **Ekspansi variabel** dari bagian saat ini, `[ default ]`, atau lingkungan. | `$VAR` yang tidak disetel akan membatalkan OpenSSL kecuali ditentukan di `[ default ]`. |

### 2. Tingkat Semantik: Siklus Hidup Parser, Cakupan & Keamanan
1. **Parser Lifecycle**: OpenSSL memuat file `-config` (atau `/etc/ssl/openssl.cnf` secara default), membaca bagian khusus perintah (`[ req ]`), mengikuti tombol penunjuk (`distinguished_name`, `x509_extensions`), dan mengkodekan setiap ekstensi ke dalam ASN.1 DER OID.
2. **Cakupan & Prioritas**: Tanda CLI (`-days`, `-sha256`, `-extensions`, `-subj`) **mengganti** nilai di `openssl.cnf`. Yang terpenting, `openssl x509 -req` **mengabaikan** ekstensi yang tertanam dalam CSR kecuali Anda secara eksplisit meneruskan `-extfile` dan `-extensions`.
3. **Validasi**: Selalu periksa artefak yang dihasilkan dengan `openssl req -text -noout` dan `openssl x509 -text -noout` untuk mengonfirmasi tanda SAN dan `critical` benar-benar masuk ke keluaran DER.
4. **Muat Ulang/Mulai Ulang**: `openssl` CLI membaca konfigurasi satu kali per pemanggilan. Namun, **daemon** (`nginx`, `haproxy`, `slapd`, `dovecot`, `postfix`) menyimpan sertifikat cache di memori saat startup—setelah merotasi file `.pem`/`.key`, Anda harus **memuat ulang atau memulai ulang** daemon.
5. **Keamanan**: Direktori kunci pribadi (`/opt/grading/ca/private`) harus berupa `chmod 700` dan kunci `chmod 600`. Sertifikat daun harus selalu memuat `basicConstraints = critical, CA:FALSE`.

##### Bedah Rekayasa Direktif Demi Direktif (Profil `openssl.cnf`)

1. **`default_bits = 4096` / `2048`**
   - **Apa yang dikontrol:** Menetapkan panjang bit modulus RSA yang dihasilkan oleh `openssl req -newkey rsa:<bits>`.
   - **Makna operasional:** 4096 bit adalah standar untuk Certificate Authority berumur panjang (root 10 tahun); 2048 bit adalah standar untuk layanan leaf guna menyeimbangkan ketahanan kriptografis dengan performa CPU selama TLS handshake.
   - **Efek kegagalan:** Panjang modulus di bawah 2048 bit ditolak mentah-mentah oleh klien TLS modern (OpenSSL 3.0, browser modern) dengan error `EE_KEY_TOO_SMALL`.

2. **`prompt = no`**
   - **Apa yang dikontrol:** Menginstruksikan OpenSSL apakah perlu meminta input bidang DN secara interaktif di terminal.
   - **Makna operasional:** Dengan `prompt = no`, OpenSSL secara ketat membaca nilai yang didefinisikan pada bagian `[ dn ]` yang dirujuk. Dalam alur otomasi dan lingkungan kompetisi LKS, ini mengeliminasi kesalahan ketik manual dan subshell yang hang.
   - **Efek kegagalan:** Jika disetel ke `no` tanpa mendefinisikan atribut DN wajib di dalam `[ dn ]`, pembuatan sertifikat dibatalkan dengan pesan `error, no objects specified in config file`.

3. **`default_md = sha256`**
   - **Apa yang dikontrol:** Algoritma fungsi hash kriptografis yang digunakan untuk menghitung tanda tangan digital sertifikat.
   - **Batasan operasional:** MD5 dan SHA-1 telah rusak secara kriptografis dan ditolak oleh daemon modern (`SEC_E_CERT_EXPIRED` atau kegagalan verifikasi tanda tangan). SHA-256 (`sha256`) adalah baseline wajib di seluruh sistem Debian 12.

4. **`basicConstraints = critical, CA:TRUE` vs `CA:FALSE`**
   - **Apa yang dikontrol:** Ekstensi mendasar X.509v3 yang menunjukkan apakah subjek sertifikat berhak menerbitkan sertifikat anak (child certificates).
   - **Flag `critical`:** Memberi sinyal kepada mesin validasi TLS bahwa ekstensi ini bersifat mutlak. Jika klien tidak mengenali atau gagal menguraikan `basicConstraints`, klien harus segera memutuskan handshake.
   - **Mekanisme keamanan:** Untuk Root CA, `CA:TRUE` mengizinkannya menandatangani sertifikat bawahan. Untuk semua sertifikat leaf (Nginx, HAProxy, Mail, LDAP), `CA:FALSE` adalah kewajiban mutlak.
   - **PELANGGARAN KEAMANAN FATAL:** Jika sertifikat leaf server secara tidak sengaja diterbitkan dengan `CA:TRUE`, penyerang yang berhasil mendapatkan private key server tersebut dapat bertindak sebagai rogue CA dan memalsukan sertifikat tepercaya untuk domain apa pun di Internet!

5. **`keyUsage = critical, digitalSignature, keyEncipherment`**
   - **Apa yang dikontrol:** Pembatasan tujuan kriptografis untuk kunci publik.
   - **Analisis klausa:**
     - `digitalSignature`: Mengotorisasi kunci untuk penandatanganan pertukaran kunci efemeral ECDHE/DHE dan autentikasi klien.
     - `keyEncipherment`: Mengotorisasi kunci publik untuk mendekripsi session key simetris secara langsung (handshake RSA klasik).
     - `keyCertSign, cRLSign` (profil CA): Mengotorisasi penandatanganan sertifikat bawahan dan Certificate Revocation Lists. Tidak boleh **pernah** diberikan ke sertifikat leaf.

6. **`extendedKeyUsage = serverAuth, clientAuth`**
   - **Apa yang dikontrol:** Pembatasan peran tingkat aplikasi modern (RFC 5280).
   - **Makna operasional:** `serverAuth` mengizinkan sertifikat untuk mengautentikasi server web/mail TLS. `clientAuth` mengizinkan kunci untuk mengautentikasi klien (digunakan pada mutual TLS dan OpenVPN).
   - **Efek kegagalan:** Jika `extendedKeyUsage` hanya menentukan `clientAuth`, browser web yang terhubung ke Nginx atau HAProxy akan langsung membatalkan koneksi dengan error `ERR_CERT_COMMON_NAME_INVALID` atau `CERT_E_ROLE_NOT_AUTHORIZED`.

7. **`subjectAltName = @alt_names`**
   - **Apa yang dikontrol:** Menunjuk ke blok definisi SAN (RFC 6125).
   - **Penghentian Common Name (CN):** Klien TLS dan browser modern sepenuhnya mengabaikan Subject `CN` lawas untuk verifikasi nama host. Verifikasi bergantung **secara eksklusif** pada entri `subjectAltName`.
   - **Aturan kunci berindeks:** Parser INI menimpa kunci yang identik. Anda harus menuliskan `DNS.1 = ...`, `DNS.2 = ...`, dan `IP.1 = ...` dengan sufiks numerik berurutan yang berbeda.

---

#### Variasi Bermakna & Pemecahan Masalah

- **Konfigurasi SAN multi-domain:** Satu sertifikat dapat mengamankan layanan publik dan internal sekaligus dengan mencantumkan `DNS.1 = www.nusantara.id`, `DNS.2 = mail.nusantara.id`, dan `IP.1 = 10.0.1.10`.
- **Verifikasi Sertifikat Pra-Penerapan:** Selalu verifikasi sertifikat yang diterbitkan terhadap rantai CA sebelum diterapkan ke layanan:
  `openssl verify -CAfile /opt/grading/ca/ca.pem /opt/grading/ca/certs/web-lb.cert.pem`

| Pola Kesalahan Konfigurasi | Jenis Kegagalan | Error / Gejala yang Teramati | Akar Masalah & Perbaikan Tepat |
| :--- | :--- | :--- | :--- |
| Kehilangan `@alt_names` saat penandatanganan | Kehilangan SAN | Browser: `NET::ERR_CERT_COMMON_NAME_INVALID` | `openssl x509 -req` dijalankan tanpa `-extfile` dan `-extensions`. Perbaikan: Selalu berikan `-extfile openssl-ca.cnf -extensions v3_req`. |
| Ketidakcocokan Modulus Private Key / Sertifikat | Kerusakan TLS Handshake | `error:0B080074:x509 certificate routines:X509_check_private_key:key values mismatch` | File `.crt` ditandatangani menggunakan file `.key` yang berbeda. Perbaikan: Verifikasi hash md5 yang cocok: `openssl rsa -noout -modulus -in server.key \| md5sum` vs `openssl x509 -noout -modulus -in server.crt \| md5sum`. |
| Sertifikat self-signed pada posisi leaf | Authority Tidak Tepercaya | `Verify return code: 18 (self-signed certificate)` | Layanan menyajikan root CA atau cert uji yang dibuat sendiri. Perbaikan: Terbitkan cert leaf yang ditandatangani oleh `ca.key` dan percayai `ca.pem`. |
| Root CA tidak ada di trust store sistem | Issuer Tidak Tepercaya | `Verify return code: 20 (unable to get local issuer certificate)` | Direktori `/usr/local/share/ca-certificates/` kehilangan `ca.pem`. Perbaikan: Salin `ca.pem` ke `/usr/local/share/ca-certificates/nusantara-ca.crt` dan jalankan `update-ca-certificates`. |

---

## I. Implementasi Terpandu

### Pelajaran 1: Siapkan Direktori CA di `int-mail.nusantara.id`

```bash
sudo mkdir -p /opt/grading/ca/private
sudo chmod 700 /opt/grading/ca/private
```


### Pelajaran 2: Menghasilkan Root CA Nusantara (`/opt/grading/ca/ca.pem`)
> [!CATATAN]
> **Pilihan Desain**: Kami menggunakan `openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:4096` untuk Root CA (10 tahun `3650`-hari seumur hidup) dan `2048`-bit RSA untuk sertifikat daun (`825`-hari seumur hidup). RSA memastikan kompatibilitas 100% di Postfix, Dovecot, OpenLDAP, Nginx, dan HAProxy di Debian 12.

Buat `/opt/grading/ca/openssl-ca.cnf` (dari Bagian H), lalu buat kunci 4096-bit dan Root CA yang ditandatangani sendiri:

```bash
sudo openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:4096 -out /opt/grading/ca/private/ca.key
sudo chmod 600 /opt/grading/ca/private/ca.key

sudo openssl req -x509 -new -nodes \
  -key /opt/grading/ca/private/ca.key \
  -sha256 -days 3650 \
  -config /opt/grading/ca/openssl-ca.cnf \
  -extensions v3_ca \
  -out /opt/grading/ca/ca.pem
```


### Pelajaran 3: Menerbitkan Sertifikat Web (`/opt/grading/ca/web.pem`)
Buat `/opt/grading/ca/web-ext.cnf` (dari Bagian H), lalu buat kunci, CSR, dan sertifikat yang ditandatangani:

```bash
sudo openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out /opt/grading/ca/private/web.key
sudo chmod 600 /opt/grading/ca/private/web.key

sudo openssl req -new \
  -key /opt/grading/ca/private/web.key \
  -subj "/C=ID/O=Nusantara/CN=www.nusantara.id" \
  -out /opt/grading/ca/web.csr

sudo openssl x509 -req \
  -in /opt/grading/ca/web.csr \
  -CA /opt/grading/ca/ca.pem \
  -CAkey /opt/grading/ca/private/ca.key \
  -CAcreateserial \
  -out /opt/grading/ca/web.pem \
  -days 825 -sha256 \
  -extfile /opt/grading/ca/web-ext.cnf \
  -extensions v3_req
```


### Pelajaran 4: Menerbitkan Sertifikat Surat (`/opt/grading/ca/mail.pem`)
Buat `/opt/grading/ca/mail-ext.cnf` (dari Bagian H), lalu buat kunci, CSR, dan sertifikat yang ditandatangani:

```bash
sudo openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out /opt/grading/ca/private/mail.key
sudo chmod 600 /opt/grading/ca/private/mail.key

sudo openssl req -new \
  -key /opt/grading/ca/private/mail.key \
  -subj "/C=ID/O=Nusantara/CN=int-mail.nusantara.id" \
  -out /opt/grading/ca/mail.csr

sudo openssl x509 -req \
  -in /opt/grading/ca/mail.csr \
  -CA /opt/grading/ca/ca.pem \
  -CAkey /opt/grading/ca/private/ca.key \
  -CAcreateserial \
  -out /opt/grading/ca/mail.pem \
  -days 825 -sha256 \
  -extfile /opt/grading/ca/mail-ext.cnf \
  -extensions v3_req
```


### Pelajaran 5: Instal `ca.pem` ke OS Trust Store di Semua 6 Host
> [!PENTING]
> **Perangkap Debian 12**: `update-ca-certificates` **abaikan secara tegas** file tanpa ekstensi `.crt` di `/usr/local/share/ca-certificates/`. Selalu ganti nama `ca.pem` → `nusantara-ca.crt`.

Salin `/opt/grading/ca/ca.pem` ke setiap host dalam topologi (Gateway, `int-mail`, `web-lb`, `web-01`, `web-02`, dan klien internal) menggunakan `scp` atau Ansible, simpan dengan ekstensi **`.crt`** di Debian:

```bash
# On each Debian 12 host:
sudo cp ca.pem /usr/local/share/ca-certificates/nusantara-ca.crt
sudo chmod 644 /usr/local/share/ca-certificates/nusantara-ca.crt
sudo update-ca-certificates
```

Output yang diharapkan meliputi: `1 added, 0 removed; done.`

*(Setara dengan RHEL 9 / Rocky 9: `sudo cp ca.pem /etc/pki/ca-trust/source/anchors/nusantara-ca.crt && sudo update-ca-trust extract`.)*

---

## J. Verifikasi & Validasi

1. **Periksa Kendala Root CA**:
   ```bash
   openssl x509 -in /opt/grading/ca/ca.pem -noout -subject -issuer -text | grep -A3 -E "Basic Constraints|Key Usage"
   ```
   Konfirmasikan `CA:TRUE` (kritis) dan `Certificate Sign, CRL Sign` (kritis), `CN = Nusantara Root CA`.

2. **Memeriksa SAN Daun**:
   ```bash
   openssl x509 -in /opt/grading/ca/web.pem -noout -text | grep -A1 "Subject Alternative Name"
   # Diharapkan: DNS:www.nusantara.id, DNS:www.int.nusantara.id
   openssl x509 -in /opt/grading/ca/mail.pem -noout -text | grep -A1 "Subject Alternative Name"
   # Yang diharapkan: DNS:int-mail.nusantara.id
   ```

3. **Verifikasi Terhadap System Trust Store (Semua 6 Host)**:
   Salin `web.pem` dan `mail.pem` (atau uji dari `int-mail`) **tanpa** `-CAfile` untuk membuktikan bahwa penyimpanan kepercayaan OS itu sendiri memercayainya:
   ```bash
   openssl verify /opt/grading/ca/web.pem
   openssl verify /opt/grading/ca/mail.pem
   # Keduanya harus menampilkan: OK
   ```

---

## K. Injeksi Kegagalan

1. **Kesalahan 1 — Ekstensi `.crt` Hilang di Debian**: Salin `ca.pem` ke `/usr/local/share/ca-certificates/nusantara-ca.pem` (tanpa `.crt`) dan jalankan `sudo update-ca-certificates`. Amati `0 added, 0 removed` dan `openssl verify` gagal dengan `unable to get local issuer certificate`.
2. **Kesalahan 2 — `-extfile` Hilang Saat Penandatanganan**: Menandatangani CSR dengan `openssl x509 -req` tanpa `-extfile`. Periksa sertifikat yang dihasilkan dengan `openssl x509 -text` dan amati ekstensi `Subject Alternative Name` sama sekali tidak ada.
3. **Kesalahan 3 — `CA:FALSE` pada Root CA**: Buat CA pengujian dengan `basicConstraints = critical, CA:FALSE` dan coba verifikasi daun yang ditandatangani olehnya. Perhatikan `error 24 at 1 depth lookup: invalid CA certificate`.

---

## L. Pemecahan Masalah

### Metode Diagnostik Rekayasa Terstruktur 10 Langkah
1. **Baca Kesalahan OpenSSL yang Tepat**: `unable to get local issuer certificate` (CA tidak ada di penyimpanan tepercaya), `self-signed certificate in certificate chain` (CA tidak tepercaya), `Hostname mismatch` (SAN tidak ada).
2. **Periksa Sertifikat Daun**: `openssl x509 -in cert.pem -noout -subject -issuer -dates`.
3. **Verifikasi Kehadiran SAN**: `openssl x509 -in cert.pem -noout -ext subjectAltName`.
4. **Verifikasi Kecocokan Modulus Key-to-Cert**: Bandingkan `openssl x509 -noout -modulus -in web.pem | sha256sum` dengan `openssl rsa -noout -modulus -in web.key | sha256sum` (harus sama).
5. **Uji Rantai Eksplisit**: `openssl verify -CAfile ca.pem web.pem`.
6. **Toko Kepercayaan Sistem Uji**: `openssl verify web.pem` (tidak ada `-CAfile`).
7. **Periksa Nama File Drop-in Debian**: `ls -l /usr/local/share/ca-certificates/*.crt` (harus diakhiri dengan format `.crt`, `chmod 644`, PEM).
8. **Periksa Paket Gabungan**: `grep -c "Nusantara Root CA" /etc/ssl/certs/ca-certificates.crt` (atau periksa subjek).
9. **Uji Titik Akhir TLS Langsung**: `openssl s_client -connect host:port -servername fqdn -verify_return_error </dev/null`.
10. **Periksa Jam Sistem**: `timedatectl` — jam yang miring sebelum `Not Before` atau setelah `Not After` merusak semua validasi TLS.

---

## M. Periksa Pengetahuan

1. *(Level 1 — Ingat)* Di Debian 12, direktori dan ekstensi file apa yang diperlukan agar `update-ca-certificates` dapat mengimpor Root CA khusus?
2. *(Level 2 — Pemahaman)* Mengapa `openssl x509 -req` harus dilewati `-extfile` dan `-extensions` meskipun CSR sudah berisi `subjectAltName`?
3. *(Level 3 — Aplikasi)* Tulis perintah `openssl` untuk memverifikasi `mail.pem` secara eksplisit terhadap `ca.pem`, dan perintah kedua untuk memverifikasi `mail.pem` terhadap penyimpanan kepercayaan default OS.
4. *(Level 4 — Analisis)* Klien TLS tersambung ke `https://www.int.nusantara.id` dan gagal dengan `certificate is valid for www.nusantara.id, not www.int.nusantara.id`, meskipun `ca.pem` tepercaya. Ekstensi apa yang salah dikonfigurasi?
5. *(Level 5 — Sintesis)* Jelaskan mengapa `basicConstraints = critical, CA:TRUE` dan `keyUsage = critical, keyCertSign, cRLSign` diperlukan pada `ca.pem`, dan risiko keamanan apa yang timbul jika sertifikat daun secara tidak sengaja memiliki `CA:TRUE`.

---

## N. Tantangan Praktis

**Skenario**: Layanan pemantauan internal `monitor.nusantara.id` (`10.0.2.20`) memerlukan sertifikat TLS yang valid untuk `monitor.nusantara.id` dan `prom.nusantara.id` yang ditandatangani oleh Nusantara Root CA.
1. Hasilkan kunci RSA 2048-bit (`monitor.key`) dan CSR.
2. Penulis `monitor-ext.cnf` dengan `basicConstraints = critical, CA:FALSE`, `extendedKeyUsage = serverAuth`, dan kedua DNS SAN.
3. Tanda tangani `/opt/grading/ca/monitor.pem`, verifikasi terhadap penyimpanan kepercayaan sistem (`openssl verify /opt/grading/ca/monitor.pem`), dan konfirmasikan modulus `monitor.key` cocok dengan `monitor.pem`.

---

## O. Kriteria Penerimaan

- [ ] `/opt/grading/ca/ca.pem` ada dengan `CN = Nusantara Root CA`, `Basic Constraints: critical, CA:TRUE`, dan `Key Usage: critical, Certificate Sign, CRL Sign`.
- [ ] `/opt/grading/ca/web.pem` ada dengan SAN `DNS:www.nusantara.id` dan `DNS:www.int.nusantara.id`.
- [ ] `/opt/grading/ca/mail.pem` ada dengan SAN `DNS:int-mail.nusantara.id`.
- [ ] `ca.pem` diinstal sebagai `/usr/local/share/ca-certificates/nusantara-ca.crt` dan `update-ca-certificates` telah dieksekusi di semua 6 host.
- [ ] `openssl verify /opt/grading/ca/web.pem` dan `openssl verify /opt/grading/ca/mail.pem` mengembalikan `OK` tanpa `-CAfile` di keenam host.

---

## P. Bacaan Lebih Lanjut

- **RFC 5280** — *Sertifikat Infrastruktur Kunci Publik Internet X.509 dan Profil CRL* (Cooper et al., 2008)
- **RFC 2986** — *PKCS #10: Spesifikasi Sintaks Permintaan Sertifikasi*
- **RFC 6125** — *Representasi dan Verifikasi Identitas Layanan Aplikasi Berbasis Domain*
- **Dokumentasi OpenSSL** — `https://docs.openssl.org/`
- **Halaman Manual Linux**: `openssl(1ssl)`, `openssl-req(1ssl)`, `openssl-x509(1ssl)`, `openssl-verify(1ssl)`, `openssl-s_client(1ssl)`, `x509v3_config(5ssl)`, `update-ca-certificates(8)`
