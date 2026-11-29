---
i18n:
  source: subjects/cryptography-pki/f4-pki-x509-tls.md
  source_hash: 95897f40bedc
  status: translated
---

# F4: Infrastruktur Kunci Publik (PKI), X.509v3, dan TLS

**Domain:** F — DNS, DHCP, Sinkronisasi Waktu, Kriptografi & PKI  
**Status:** Selesai  
**Prasyarat:** Yayasan Kriptografi F3 (RSA/ECC, hash, tanda tangan digital, ECDHE, AEAD), jaringan TCP/IP, DNS.

---

## 1. Pendahuluan dan Definisi Masalah

### Apa Itu PKI, X.509, dan TLS
1. **PKI (Infrastruktur Kunci Publik):** Kerangka kerja organisasi, kriptografi, dan operasional yang mengikat kunci publik ke identitas terverifikasi (nama host, pengguna, layanan) melalui sertifikat digital yang diterbitkan oleh otoritas tepercaya.
2. **X.509v3 (RFC 5280):** Format sertifikat biner/teks standar yang menyandikan identitas entitas, kunci publik, masa berlaku, batasan, dan tanda tangan kriptografi penerbit.
3. **TLS (Transport Layer Security, RFC 8446):** Protokol kriptografi yang menggunakan PKI/X.509 untuk mengautentikasi titik akhir dan membangun saluran terenkripsi dan dilindungi integritas melalui TCP.

### Masalah yang Mereka Selesaikan
Enkripsi simetris dan pertukaran kunci Diffie-Hellman saja tidak dapat memberi tahu Anda *siapa* yang berada di ujung lain soket TCP. Penyerang Man-in-the-Middle (MITM) yang aktif dapat mencegat pertukaran ECDHE mentah, menegosiasikan kunci terpisah dengan klien dan server, dan menyamar sebagai `api.bank.com`. PKI memecahkan **pengikatan identitas pada skala internet**: alih-alih setiap klien menyimpan jutaan kunci publik server terlebih dahulu, klien memercayai sekumpulan kecil **Root Certificate Authorities (CA)** (~100–150 di penyimpanan kepercayaan OS/browser) dan secara kriptografis memverifikasi rantai tanda tangan hingga sertifikat daun mana pun.

---

## 2. Sejarah dan Terminologi

### Evolusi Sejarah
- **1988 (X.509v1) → 1996 (X.509v3):** Menambahkan kolom yang dapat diperluas (`SAN`, `Basic Constraints`, `Key Usage`) yang diperlukan untuk HTTPS skala internet.
- **1995 (SSL 3.0) → 1999 (TLS 1.0) → 2008 (TLS 1.2, RFC 5246):** Keamanan transportasi internet standar; SSL 2.0/3.0 dan TLS 1.0/1.1 kini tidak digunakan lagi/dilarang (RFC 8996).
- **2018 (TLS 1.3, RFC 8446):** Menghapus warisan/primitif yang rusak (transportasi kunci RSA statis, CBC, SHA-1, RC4), memotong latensi jabat tangan ke **1-RTT** (0-RTT opsional dengan PSK), dan mengenkripsi semua pesan jabat tangan setelah `ServerHello` (termasuk sertifikat server).

### Arsitektur Public Key Infrastructure dan Delegasi Kepercayaan

Daripada menghafal akronim yang terisolasi, selidikilah bagaimana tanda tangan matematis membangun rantai kepercayaan global:
- **Jangkar Kepercayaan Hierarkis (Root dan Intermediate CA)**: Kepercayaan dimulai dengan **Root Certificate Authority (CA)** yang ditandatangani sendiri (self-signed) yang kunci publiknya telah terpasang sebelumnya di penyimpanan kepercayaan (trust store) sistem operasi dan browser. Untuk mencegah kompromi katastropik, Root CA disimpan sepenuhnya **offline** (air-gapped atau terkunci dalam hardware security module). Root CA menandatangani **Intermediate CA** operasional, yang menerbitkan sertifikat entitas akhir (leaf) berumur pendek ke server web dan gateway email, sehingga membatasi radius ledakan jika server operasional disusupi.
- **Bukti Kepemilikan melalui Certificate Signing Requests (`CSR`)**: Ketika seorang administrator meminta sertifikat, mereka menghasilkan kunci privat secara lokal dan membuat Certificate Signing Request yang belum ditandatangani (`CSR`, PKCS #10, RFC 2986). CSR membungkus kunci publik pemohon, atribut Subjek, Subject Alternative Names yang diminta, dan tanda tangan digital yang dibuat dengan kunci privat yang membuktikan kepemilikan tanpa mengekspos kunci tersebut.
- **Serialisasi Data (`ASN.1`, `DER`, `PEM`)**: Struktur X.509 didefinisikan secara formal menggunakan Abstract Syntax Notation One (`ASN.1`). Ketika diserialkan ke biner untuk penyimpanan atau transmisi jaringan, mereka menggunakan Distinguished Encoding Rules (`DER`). Untuk membuat gumpalan biner ini aman untuk transmisi melintasi protokol teks dan file konfigurasi, DER dienkode ke Base64 dan dibungkus dengan header pelindung ASCII yang dapat dibaca manusia (`-----BEGIN CERTIFICATE-----`), yang dikenal sebagai Privacy-Enhanced Mail (`PEM`, RFC 7468).
- **Validasi Identitas Modern (`SAN` vs. `CN`)**: Secara historis, sertifikat mengikat identitas ke Subject Common Name (`CN`). Browser web modern dan implementasi TLS secara ketat menegakkan RFC 6125: **mereka sepenuhnya mengabaikan bidang `CN`** dan memvalidasi nama host server secara eksklusif terhadap ekstensi Subject Alternative Name (`SAN`).
- **Pencabutan dan Bukti Pencabutan (`CRL` & `OCSP Stapling`)**: Ketika kunci privat disusupi, CA penerbit menerbitkan Certificate Revocation Lists (`CRL`) atau merespons kueri Online Certificate Status Protocol real-time (`OCSP`, RFC 6960). Karena pencarian OCSP di sisi klien menimbulkan latensi dan kebocoran privasi, server produksi menerapkan **OCSP Stapling** (RFC 6066), menyimpan respons OCSP bertanda tangan dan berstempel waktu dari CA dalam cache dan melampirkannya langsung ke jabat tangan TLS.
- **Pengiriman Server Multi-Penyewa (`SNI`)**: Dalam hosting cloud modern di mana puluhan domain berbagi satu alamat IPv4 tunggal, klien menyertakan nama domain yang diminta dalam TLS `ClientHello` melalui ekstensi Server Name Indication (`SNI`). Ini memungkinkan reverse proxy seperti Nginx dan HAProxy untuk menyajikan sertifikat leaf yang cocok sebelum saluran terenkripsi dibuat.

---

## 3. Dasar-dasar

### 3.1 Struktur Sertifikat & Ekstensi Kunci X.509v3 (RFC 5280)
Setiap sertifikat X.509v3 berisi tiga bidang ASN.1 tingkat atas: `tbsCertificate` (payload yang akan ditandatangani), `signatureAlgorithm`, dan `signatureValue` (tanda tangan penerbit di atas `tbsCertificate`):
- **Kolom Inti:** Versi (`v3` = bilangan bulat `2`), Nomor Seri (unik per CA), Algoritma Tanda Tangan (`ecdsa-with-SHA256`, `sha256WithRSAEncryption`), DN Penerbit, Validitas (`notBefore`, `notAfter`), DN Subjek, `SubjectPublicKeyInfo`.
- **Ekstensi Penting:**
  - **Kendala Dasar:** `CA:TRUE` (dengan `pathlen:0` opsional yang mencegah sub-CA) vs `CA:FALSE` untuk sertifikat daun. **Harus ditandai `critical`** sehingga penyerang tidak dapat menggunakan sertifikat daun untuk menandatangani sub-sertifikat jahat.
  - **Penggunaan Kunci (KU):** Tujuan kriptografi kunci (`digitalSignature`, `keyEncipherment` untuk server; `keyCertSign`, `cRLSign` untuk CA).
  - **Penggunaan Kunci yang Diperluas (EKU):** Tujuan tingkat aplikasi (`serverAuth`, `clientAuth`, `codeSigning`, `emailProtection`).
  - **Nama Alternatif Subjek (SAN):** `DNS:app.example.com, IP:10.10.1.20`. Wajib untuk validasi server TLS sesuai Persyaratan Dasar Forum RFC 6125 / CA/Browser.
  - **Pengidentifikasi Kunci Otoritas (AKI) & Pengidentifikasi Kunci Subjek (SKI):** Hash kunci yang menghubungkan sertifikat anak ke kunci CA induknya selama pembuatan jalur.

### 3.2 Verifikasi Rantai Kepercayaan
Klien TLS memvalidasi rantai sertifikat server dari leaf -> perantara -> Root CA yang dipercaya secara lokal:
1. **Pemeriksaan tanda tangan:** Verifikasi `signatureValue` setiap sertifikat menggunakan kunci publik penerbitnya.
2. **Jendela validitas:** Waktu UTC saat ini adalah antara `notBefore` dan `notAfter`.
3. **Kendala & Tujuan:** Produk perantara memiliki `CA:TRUE` dan `keyCertSign`; daun memiliki `CA:FALSE` dan `EKU=serverAuth`.
4. **Nama host yang cocok:** Nama host target cocok dengan entri di daun `SAN` (mendukung wildcard label tunggal `*.example.com`).
5. **Pencabutan:** Sertifikat tidak tercantum dalam CRL atau ditandai `revoked` melalui OCSP.

---

## 4. Arsitektur

### 4.1 Hierarki CA Dua Tingkat

```mermaid
flowchart TD
    Root["Offline Root CA\n(CA:TRUE, Self-Signed, Air-Gapped)"] -->|"Signs"| Int["Intermediate CA\n(CA:TRUE, pathlen:0)"]
    Int -->|"Issues Leaf Certs"| Web["web01.example.com\n(CA:FALSE, EKU:serverAuth)"]
    Int -->|"Issues Leaf Certs"| Client["svc-api (mTLS)\n(CA:FALSE, EKU:clientAuth)"]
```

Mengapa dua tingkat? Jika CA Perantara online disusupi, Anda *hanya* mencabut CA Perantara tersebut dari CA Root dan menjalankan CA Perantara baru—setiap klien masih memercayai CA Root offline.

### 4.2 TLS 1.2 vs. TLS 1.3 Jabat tangan

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server

    Note over C,S: TLS 1.3 (1-RTT Handshake)
    C->>S: ClientHello (TLS 1.3, CipherSuites, KeyShare[X25519], SNI)
    S-->>C: ServerHello (Selected Cipher, KeyShare[X25519])
    Note over C,S: Both derive Handshake Keys (ECDHE)
    S-->>C: {EncryptedExtensions, Certificate, CertificateVerify, Finished}
    C->>S: {Finished}
    Note over C,S: Application Data (AES-256-GCM / ChaCha20-Poly1305)
```


| Fitur | TLS 1.2 (RFC 5246) | TLS 1.3 (RFC 8446) |
| :--- | :--- | :--- |
| **Latensi Jabat Tangan** | 2-RTT | **1-RTT** (0-RTT opsional dengan PSK) |
| **Pertukaran Kunci** | RSA (tanpa FS), DHE, ECDHE | **Hanya sementara** (`ECDHE` / `DHE` — Kerahasiaan Penerusan wajib) |
| **Sertifikat Privasi** | Dikirim dalam bentuk teks jelas | **Terenkripsi** di dalam jabat tangan |
| **Suite Cipher** | Menentukan KEX + Auth + Massal + Hash (`TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384`) | Menentukan **Hanya Hash AEAD + HKDF** (`TLS_AES_256_GCM_SHA384`, `TLS_CHACHA20_POLY1305_SHA256`, `TLS_AES_128_GCM_SHA256`) |

---

## 5. Mekanisme Internal

### 5.1 Pengkodean PEM vs. DER
- **DER:** Struktur biner ASN.1 TLV (Tag-Length-Value) mentah (`.der`, `.crt`). Digunakan secara asli dalam protokol kabel (jabat tangan TLS).
- **PEM:** DER berkode Base64 yang dibungkus dengan `-----BEGIN CERTIFICATE-----` / `-----END CERTIFICATE-----` (`.pem`, `.crt`, `.key`). **File PEM rantai penuh** menggabungkan `Leaf` diikuti dengan `Intermediate(s)` dalam urutan dari bawah ke atas (jangan pernah menyertakan Root CA dalam rantai server—klien sudah memiliki Roots secara lokal, sehingga mengirimkan Root akan membuang-buang byte jabat tangan).

### 5.2 Mekanisme Penyimpanan Kepercayaan OS Linux
Aplikasi (`curl`, `apt`, `dnf`, `openssl`, Go, Python) membaca bundel CA seluruh sistem yang dikompilasi dari jangkar kepercayaan yang ditempatkan oleh administrator:
- **Debian/Ubuntu:** Tempatkan `.crt` (**format PEM**, meskipun memiliki ekstensi `.crt`!) di `/usr/local/share/ca-certificates/`, jalankan `update-ca-certificates` -> buat ulang simbol hash `/etc/ssl/certs/ca-certificates.crt` dan `/etc/ssl/certs/` (`c_rehash`).
- **RHEL/Rocky/AlmaLinux:** Tempatkan `.crt`/`.pem` di `/etc/pki/ca-trust/source/anchors/`, jalankan `update-ca-trust extract` -> buat kembali `/etc/pki/tls/certs/ca-bundle.crt` dan `/etc/pki/ca-trust/extracted/`.

---

## 6. Ketergantungan

| Ketergantungan | Alasan Diperlukan |
| :--- | :--- |
| **Waktu Sistem Akurat (`chronyd`)** | X.509 `notBefore`/`notAfter` dan OCSP `thisUpdate`/`nextUpdate` langsung gagal pada jam yang miring. |
| **DNS/SNI** | Validasi nama host mencocokkan `SAN` dengan nama DNS yang diminta oleh klien. |
| **Toko Kepercayaan OS (`ca-certificates`)** | Menyediakan CA Root tepercaya untuk memvalidasi sertifikat rekan. |
| **Perlindungan Kunci Pribadi (`0600` / HSM)** | Kompromi CA atau kunci pribadi daun membatalkan seluruh jaminan kepercayaan. |

---

## 7. Antarmuka Baris Perintah

### Referensi Cepat (Ringkasan 13 Dimensi)

#### `openssl` (Subperintah PKI & TLS: `req`, `x509`, `verify`, `s_client`)
1. **Identitas biner:** `/usr/bin/openssl` — paket `openssl` (keluarga Debian/Ubuntu dan RHEL).
2. **Tujuan & masalah terpecahkan:** Menghasilkan kunci/CSR, menandatangani dan memeriksa sertifikat X.509, memverifikasi rantai kepercayaan, dan menyelidiki titik akhir TLS langsung.
3. **Tata bahasa sintaksis:** `openssl <subcommand> [options]`
4. **Opsi & pengubah:** `req -new`, `x509 -in ... -noout -text`, `verify -CAfile ... -untrusted ...`, `s_client -connect ... -servername ... -showcerts -status`.
5. **Masukan:** File PEM/DER, `openssl.cnf`, soket TCP (`s_client`).
6. **Output:** `stdout` mendekode sertifikat/sesi TLS; `stderr` TLS memperingatkan dan memverifikasi kesalahan.
7. **Efek samping:** `req`/`x509` menulis file ketika `-out` diberikan; `s_client` aktif dalam jaringan, hanya baca.
8. **Izin:** Pengguna yang tidak memiliki hak istimewa (hanya root jika membaca `/etc/ssl/private/*.key`).
9. **Status keluar:** `0` = sukses (catatan: `s_client` mengembalikan `0` meskipun verifikasi sertifikat gagal—selalu periksa `Verify return code:`!).
10. **Verifikasi:** Periksa `Verify return code: 0 (ok)` di output `openssl s_client` dan `OK` di `openssl verify`.
11. **Diagnosis kesalahan:** `unable to get local issuer certificate` -> CA Menengah tidak ada; `certificate has expired` -> melewati `notAfter` atau jam salah; `self-signed certificate in certificate chain` -> Root tidak tepercaya.
12. **Penemuan:** `man 1 openssl-req`, `man 1 openssl-x509`, `man 1 openssl-verify`, `man 1 openssl-s_client`.
13. **Catatan distribusi/versi:** OpenSSL 3.x defaultnya adalah `SHA-256`; `-addext "subjectAltName=DNS:..."` bekerja dengan baik di OpenSSL 1.1.1+ tanpa memerlukan file konfigurasi terpisah untuk CSR sederhana.

---

### Pedagogi Perintah Mendalam (Analisis 10 Bagian)

#### 7.1 `openssl req` — CSR dan Generator Sertifikat Root yang Ditandatangani Sendiri

**A. Masalah & Motivasi**  
Server tidak pernah mengirimkan kunci pribadinya ke CA. Sebaliknya, ia membuat **Permintaan Penandatanganan Sertifikat (CSR) PKCS #10** yang berisi kunci publiknya, Subjek/SAN yang diminta, dan tanda tangan mandiri yang membuktikan bahwa ia memiliki kunci pribadi yang sesuai. `openssl req` menghasilkan CSR (atau Root CA `-x509` yang ditandatangani sendiri).

**B. Identitas Perintah**  
`/usr/bin/openssl` (subperintah `req`), paket `openssl`.

**C. Tata Bahasa Sintaks**  

```
openssl req [-new] [-x509] -key keyfile [-config file] [-subj arg] [-addext ext] [-days n] -out file
```


**D. Penjelasan Token demi Token**  

```bash
openssl req -new -key app01.key -out app01.csr -config app01-csr.cnf
```

- `-new`: Membuat CSR baru (meminta kolom DN kecuali `prompt = no` di konfigurasi atau `-subj` dilewati). *Jika dihilangkan:* `req` mengharapkan `-in existing.csr` memeriksa atau mengonversi CSR yang ada.
- `-key app01.key`: Kunci pribadi yang digunakan untuk mengekstrak kunci publik dan menandatangani bukti kepemilikan CSR.
- `-out app01.csr`: Keluaran file CSR dalam format PEM. *Jika dihilangkan:* Mencetak CSR ke `stdout`.
- `-config app01-csr.cnf`: Membaca `[req]`, `[dn]`, dan `[v3_req]` (termasuk SAN). *Jika dihilangkan:* Kembali ke `/etc/ssl/openssl.cnf` (yang tidak memiliki SAN!).

**E. Analisis Keputusan Rekayasa**  
Untuk CSR SAN tunggal sederhana, `-subj "/CN=app01.lab.internal" -addext "subjectAltName=DNS:app01.lab.internal"` menghindari pembuatan file `.cnf` sementara. Untuk sertifikat multi-SAN (DNS + IP + EKU), selalu gunakan file `-config` eksplisit agar dapat direproduksi di Git/IaC.

**F. Semantik Input/Output**  
Output `-----BEGIN CERTIFICATE REQUEST-----` (CSR) atau `-----BEGIN CERTIFICATE-----` (dengan `-x509`).

**G. Eksekusi & Pengamatan yang Dapat Direproduksi**  
Periksa CSR yang dihasilkan sebelum mengirimkannya ke CA: `openssl req -in app01.csr -noout -text` (verifikasi `Requested Extensions: X509v3 Subject Alternative Name`).

**H. Variasi & Contoh Kontra**  
- **Contoh tandingan:** Membuat CSR tanpa `-addext` atau `req_extensions`—sebagian besar CA modern menolak CSR yang tidak memiliki SAN, atau mengeluarkan sertifikat yang ditolak oleh browser modern dengan `NET::ERR_CERT_COMMON_NAME_INVALID`.

**SAYA. Verifikasi & Pemecahan Masalah**  
`openssl req -in app01.csr -verify -noout` mengonfirmasi bahwa tanda tangan mandiri CSR adalah valid (`Certificate request self-signature verify OK`).

**J. Penemuan & Transfer**  
`man 1 openssl-req`.

---

#### 7.2 `openssl x509` — Pemeriksa & Penandatangan Sertifikat X.509

**SEBUAH. Masalah & Motivasi**  
Sertifikat X.509 adalah struktur biner ASN.1 DER yang dibungkus dengan pelindung PEM Base64—benar-benar buram terhadap `cat` atau `less`. Ketika jabat tangan TLS gagal, teknisi harus memeriksa `Issuer`, `Subject`, `notBefore`/`notAfter`, `Basic Constraints`, `Key Usage`, dan `SAN` di dalam a Berkas `.pem`/`.crt`.

**B. Identitas Perintah**  
`/usr/bin/openssl` (subperintah `x509`), paket `openssl`.

**C. Tata Bahasa Sintaks**  

```
openssl x509 [-in file] [-inform PEM|DER] [-noout] [-text] [-dates] [-subject] [-issuer] [-ext name]
```


**D. Penjelasan Token demi Token**  
Pertimbangkan perintah inspeksi universal:

```bash
openssl x509 -in web.pem -noout -text
```

- `openssl x509`: Memanggil utilitas sertifikat X.509.
- `-in web.pem`: Menentukan file sertifikat masukan (catatan: jika `web.pem` adalah bundel rantai penuh, `x509` membaca **hanya sertifikat pertama** dalam file). *Jika dihilangkan:* Dibaca dari `stdin`.
- `-noout`: **Menekan output PEM Base64.** *Jika dihilangkan:* `openssl x509` mencetak teks dekode yang dapat dibaca manusia **diikuti oleh** blok `-----BEGIN CERTIFICATE----- ... -----END CERTIFICATE-----` Base64 mentah, sehingga mengacaukan terminal Anda.
- `-text`: **Mendekode dan mencetak semua bidang dan ekstensi X.509v3** (Versi, Nomor Seri, Algoritma Tanda Tangan, Penerbit, Validitas, Subjek, Info Kunci Publik, Batasan Dasar, Penggunaan Kunci, EKU, SAN, AKI/SKI) dalam bentuk yang dapat dibaca manusia. *Jika dihilangkan (bersama dengan `-noout`):* Ini hanya menggemakan blok PEM mentah tanpa perubahan.

**E. Analisis Keputusan Rekayasa**  
Saat membuat skrip atau melakukan triase cepat, `-text` bertele-tele; gunakan bendera yang ditargetkan sebagai gantinya: `-noout -dates -subject -issuer -ext subjectAltName`. Saat membaca sertifikat biner `.der` (umum dalam ekspor Windows/Java), tambahkan `-inform DER`.

**F. Semantik Input/Output**  
Membaca PEM (default) atau DER (`-inform DER`); menulis teks yang didekodekan ke `stdout`. Keluar dari `0` pada parse yang valid, `1` pada format ASN.1/PEM yang salah.

**G. Eksekusi & Pengamatan yang Dapat Direproduksi**  

```bash
$ openssl x509 -in app01.crt -noout -dates -ext subjectAltName
notBefore=Nov 29 09:00:00 2026 GMT
notAfter=Feb 27 09:00:00 2027 GMT
X509v3 Subject Alternative Name:
    DNS:app01.lab.internal, DNS:app01, IP Address:10.10.1.20
```


**H. Variasi & Contoh Kontra**  
- **Mode Penandatanganan CA:** `openssl x509 -req -in app01.csr -CA intCA.crt -CAkey intCA.key -CAcreateserial -out app01.crt -days 90 -sha256 -copy_extensions copyall` (Catatan: tanpa `-copy_extensions copyall` di OpenSSL 3.x, ekstensi CSR seperti SAN **dihapus** secara default!).
- **Contoh tandingan:** Menjalankan `openssl x509 -in fullchain.pem -noout -text` dan bertanya-tanya mengapa CA Menengah tidak ditampilkan—`x509` hanya mem-parsing blok `-----BEGIN CERTIFICATE-----` *pertama*. Gunakan `openssl crl2pkcs7 -nocrl -certfile fullchain.pem | openssl pkcs7 -print_certs -noout` untuk mencantumkan semua sertifikat dalam satu bundel.

**SAYA. Verifikasi & Pemecahan Masalah**  
`unable to load certificate` -> file berkode DER (coba lagi dengan `-inform DER`) atau berisi CSR/Kunci Pribadi, bukan Sertifikat.

**J. Penemuan & Transfer**  
`man 1 openssl-x509`.

---

#### 7.3 `openssl verify` — Validator Rantai Kepercayaan Offline

**SEBUAH. Masalah & Motivasi**  
Sebelum menerapkan bundel sertifikat baru ke Nginx, HAProxy, atau Postfix, Anda harus membuktikan secara matematis bahwa `Leaf -> Intermediate -> Root` memvalidasi dengan bersih tanpa menunggu penghentian klien langsung.

**B. Identitas Perintah**  
`/usr/bin/openssl` (subperintah `verify`), paket `openssl`.

**C. Tata Bahasa Sintaks**  

```
openssl verify [-CAfile root.pem] [-untrusted int.pem] [-purpose sslserver] leaf.pem
```


**D. Penjelasan Token demi Token**  

```bash
openssl verify -CAfile rootCA.crt -untrusted intCA.crt app01.crt
```

- `-CAfile rootCA.crt`: Memasok jangkar CA Root **tepercaya**. *Jika dihilangkan:* Menggunakan penyimpanan kepercayaan sistem OS (`/etc/ssl/certs/`).
- `-untrusted intCA.crt`: Memasok sertifikat CA Menengah yang diperlukan untuk menjembatani dari `app01.crt` hingga `rootCA.crt`, tanpa menandainya sebagai akar tepercaya. *Jika dihilangkan:* Verifikasi gagal dengan `unable to get local issuer certificate` kecuali `intCA.crt` sudah ada di `-CAfile` atau penyimpanan OS.
- `app01.crt`: Sertifikat daun untuk divalidasi.

**E. Analisis Keputusan Rekayasa**  
Jangan pernah memasukkan CA Perantara di `-CAfile` untuk "meluluskannya"—yang menutupi bug yang akan dialami klien jika server Anda lupa mengirim Perantara di `fullchain.pem`. Selalu pisahkan `-CAfile` (Root) dan `-untrusted` (Intermediate).

**F. Semantik Input/Output**  
Mencetak `app01.crt: OK` (keluar dari `0`) atau `error 20 at 0 depth lookup: unable to get local issuer certificate` (keluar dari `2`).

**G. Eksekusi & Pengamatan yang Dapat Direproduksi**  

```bash
$ openssl verify -CAfile rootCA.crt -untrusted intCA.crt app01.crt
app01.crt: OK
```


**H. Variasi & Contoh Kontra**  
- `-purpose sslserver`: Juga memvalidasi batasan `EKU=serverAuth` dan `CA:FALSE`.

**SAYA. Verifikasi & Pemecahan Masalah**  
`depth=0` = kesalahan daun; `depth=1` = kesalahan menengah. `error 10` = kadaluwarsa; `error 20` = penerbit tidak ada.

**J. Penemuan & Transfer**  
`man 1 openssl-verify`.

---

#### 7.4 `openssl s_client` — Jabat Tangan & Pemeriksaan Rantai TLS Langsung

**SEBUAH. Masalah & Motivasi**  
`curl` atau browser sering melaporkan kegagalan TLS umum tanpa menunjukkan *rantai sertifikat mana* yang sebenarnya dikirim server melalui kabel, apakah SNI memilih vhost yang tepat, atau versi/sandi TLS apa yang dinegosiasikan. `openssl s_client` bertindak sebagai klien TLS diagnostik yang membuang seluruh jabat tangan.

**B. Identitas Perintah**  
`/usr/bin/openssl` (subperintah `s_client`), paket `openssl`.

**C. Tata Bahasa Sintaks**  

```
openssl s_client -connect host:port [-servername sni_host] [-showcerts] [-status] [-tls1_3]
```


**D. Penjelasan Token demi Token**  

```bash
openssl s_client -connect 10.10.1.20:443 -servername app01.lab.internal -showcerts -status </dev/null
```

- `-connect 10.10.1.20:443`: IP target/nama host dan port TCP.
- `-servername app01.lab.internal`: Mengirim ekstensi **SNI (Indikasi Nama Server)** di `ClientHello`. *Jika dihilangkan saat menyambung ke IP:* Server tidak menerima SNI dan mungkin mengembalikan sertifikat host virtual default/salah!
- `-showcerts`: Mencetak blok PEM lengkap dari *setiap* sertifikat yang dikirim oleh server (daun `0 s:...`, perantara `1 s:...`). *Jika dihilangkan:* Hanya mencetak ringkasan Subjek/Penerbit daun.
- `-status`: Meminta Stapel OCSP (ekstensi `status_request`) dan mencetak respons OCSP yang distaples jika didukung.
- `</dev/null`: Mengirim EOF pada `stdin` segera setelah jabat tangan sehingga `s_client` keluar alih-alih menunggu terbuka untuk input HTTP interaktif.

**E. Analisis Keputusan Rekayasa**  
Gunakan `s_client` untuk mengisolasi masalah rantai sisi server (tidak ada sertifikat SNI tingkat menengah, salah, sertifikat kedaluwarsa, sandi TLS 1.2 lemah) dari masalah HTTP tingkat aplikasi.

**F. Semantik Input/Output**  
Mencetak `Certificate chain`, `Server certificate`, `SSL-Session:` (`Protocol`, `Cipher`), dan `Verify return code: 0 (ok)`. **Perangkap kritis:** `s_client` keluar dengan kode shell `0` meskipun `Verify return code` bukan nol (misalnya `20` atau `21`)! Selalu periksa `Verify return code:` di `stdout`.

**G. Eksekusi & Pengamatan yang Dapat Direproduksi**  

```bash
$ openssl s_client -connect 10.10.1.20:443 -servername app01.lab.internal </dev/null 2>/dev/null | grep -E 'Protocol|Cipher|Verify return code'
    Protocol  : TLSv1.3
    Cipher    : TLS_AES_256_GCM_SHA384
    Verify return code: 0 (ok)
```


**H. Variasi & Contoh Kontra**  
- **Pemeriksaan STARTTLS:** `openssl s_client -connect mail.example.com:587 -starttls smtp` (atau `imap`, `ldap`, `postgres`).
- **pengujian mTLS:** Tambahkan `-cert client.crt -key client.key`.

**SAYA. Verifikasi & Pemecahan Masalah**  
`Verify return code: 21 (unable to verify the first certificate)` -> Server hanya mengirim sertifikat daun tanpa CA perantara (`fullchain.pem` tidak memiliki perantara).

**J. Penemuan & Transfer**  
`man 1 openssl-s_client`.

---

## 8. Bahasa Konfigurasi (`openssl.cnf`)

- **Parser:** Dibaca dengan inisialisasi `openssl req`, `openssl ca`, dan `libcrypto`.
- **Aturan Leksikal Tingkat Karakter:**
  - `[section_name]`: Mendeklarasikan blok bagian bergaya INI.
  - `key = value`: Menetapkan arahan di dalam bagian aktif.
  - `#`: Komentar di akhir baris.
  - `@section_name`: **Penunjuk bagian.** Memberi tahu OpenSSL untuk membaca seluruh subbagian pasangan nilai kunci (misalnya, `subjectAltName = @alt_names` melompat ke `[alt_names]`).
  - Daftar yang dipisahkan koma: `critical, digitalSignature, keyEncipherment` (spasi putih setelah koma diabaikan).
  - Kunci yang diindeks (`DNS.1`, `DNS.2`, `IP.1`): Diperlukan di `[alt_names]` karena kunci INI dalam suatu bagian harus unik.

```ini
[req]
default_bits       = 2048
prompt             = no                # Read [dn] directly without interactive stdin prompts
default_md         = sha256
req_extensions     = v3_req            # Attach [v3_req] extensions to generated CSR
distinguished_name = dn

[dn]
O  = Example Corp
CN = app01.lab.internal

[v3_req]
basicConstraints = critical, CA:FALSE
keyUsage         = critical, digitalSignature, keyEncipherment
extendedKeyUsage = serverAuth
subjectAltName   = @alt_names

[alt_names]
DNS.1 = app01.lab.internal
DNS.2 = app01
IP.1  = 10.10.1.20
```


#### Penyelaman Mendalam Semantik: `CA:TRUE`, `critical`, dan `@alt_names`
- **`critical`:** Di X.509v3 (RFC 5280 §4.2), ekstensi bertanda `critical` *harus* dipahami dan diterapkan oleh setiap validator pihak yang mengandalkan; jika validator tidak mengenali ekstensi penting, validator harus menolak sertifikat. `basicConstraints` dan `keyUsage` harus selalu `critical` sehingga tidak ada klien yang dapat mengabaikan `CA:FALSE`.
- **`CA:TRUE` vs. `CA:FALSE`:** `CA:TRUE` memberikan izin untuk menandatangani sertifikat lainnya. Menyetel `CA:TRUE, pathlen:0` pada CA Perantara hanya mengizinkannya untuk menandatangani sertifikat daun (`CA:FALSE`)—tidak dapat menandatangani CA sub-Perantara.
- **`@alt_names`:** Menjaga daftar SAN tetap bersih dan terukur; `DNS.1` mengkodekan tag `dNSName` ASN.1, sedangkan `IP.1` mengkodekan tag `iPAddress` ASN.1 (jangan pernah memasukkan alamat IP di `DNS.1`, atau validasi TLS IP akan gagal).

---

## 9. Instalasi dan Implementasi

### Perbandingan Debian / Ubuntu vs. RHEL-Keluarga
| Aspek | Debian / Ubuntu | RHEL / Rocky / AlmaLinux |
| :--- | :--- | :--- |
| **Direktori Sertifikat Sistem** | `/etc/ssl/certs/` & `/etc/ssl/private/` (grup `ssl-cert`) | `/etc/pki/tls/certs/` & `/etc/pki/tls/private/` |
| **Jangkar Kepercayaan Lokal** | `/usr/local/share/ca-certificates/*.crt` | `/etc/pki/ca-trust/source/anchors/*.crt` |
| **Perintah Pembaruan Percaya** | `update-ca-certificates` | `update-ca-trust extract` |
| **Konfigurasi OpenSSL** | `/etc/ssl/openssl.cnf` | `/etc/pki/tls/openssl.cnf` |

### Alur Kerja Penerbitan CA & Leaf Dua Tingkat Manual
1. **Buat CA Root Offline (ECDSA P-384):**
   ``` pesta
   (umask 077 && openssl genpkey -algoritma EC -pkeyopt ec_paramgen_curve:P-384 -out rootCA.key)
   openssl req -x509 -baru -kunci rootCA.key -sha384 -hari 3650 -keluar rootCA.crt \
     -subj "/O=Akar Lab CA/CN=Akar Lab CA" \
     -tambahkan "basicConstraints=kritis,CA:TRUE" \
     -tambahkan "keyUsage=kritis,keyCertSign,cRLSign"
   ```
2. **Buat & Tandatangani CA Menengah (`pathlen:0`):**
   ``` pesta
   (umask 077 && openssl genpkey -algoritma EC -pkeyopt ec_paramgen_curve:P-256 -out intCA.key)
   openssl req -new -key intCA.key -out intCA.csr -subj "/O=Lab Intermediate CA/CN=Lab Int CA"
   openssl x509 -req -in intCA.csr -CA rootCA.crt -CAkey rootCA.key -CAcreateserial \
     -keluar intCA.crt -hari 1825 -sha384 \
     -extfile <(printf "basicConstraints=kritis,CA:TRUE,pathlen:0\nkeyUsage=kritis,keyCertSign,cRLSign\nsubjectKeyIdentifier=hash\nauthorityKeyIdentifier=keyid:selalu, penerbit")
   ```
3. **Buat Kunci Daun, CSR, dan Tanda Tangan dengan SAN:**
   ``` pesta
   (umask 077 && openssl genpkey -algoritma EC -pkeyopt ec_paramgen_curve:P-256 -out app01.key)
   openssl req -baru -kunci app01.key -out app01.csr -config app01-csr.cnf
   openssl x509 -req -di app01.csr -CA intCA.crt -CAkey intCA.key -CAcreateserial \
     -out app01.crt -hari 90 -sha256 -copy_extensions salin semua
   kucing app01.crt intCA.crt > app01-fullchain.pem
   ```
4. **Instal Root CA ke OS Trust Store:** Salin `rootCA.crt` ke `/usr/local/share/ca-certificates/lab-root.crt` dan jalankan `update-ca-certificates` (Debian), atau `/etc/pki/ca-trust/source/anchors/lab-root.crt` dan `update-ca-trust extract` (RHEL).

---

## 10. Verifikasi

- **Pemeriksaan rantai offline:** `openssl verify -CAfile rootCA.crt -untrusted intCA.crt app01.crt` -> `app01.crt: OK`.
- **Kecocokan kunci publik kunci-untuk-sertifikasi:**
  `diff <(openssl pkey -in app01.key -pubout) <(openssl x509 -in app01.crt -pubkey -noout)` (diff kosong = kunci cocok dengan sertifikat).
- **Pemeriksaan TLS langsung:**
  `openssl s_client -connect 10.10.1.20:443 -servername app01.lab.internal </dev/null` -> verifikasi `Protocol : TLSv1.3`, `Cipher : TLS_AES_256_GCM_SHA384`, dan `Verify return code: 0 (ok)`.

---

## 11. Pemecahan masalah

### Metode Diagnostik 10 Langkah
1. Verifikasi keterjangkauan TCP (`nc -vz host 443`).
2. Probe jabat tangan TLS dengan SNI (`openssl s_client -connect host:443 -servername host </dev/null`).
3. Periksa urutan rantai `Verify return code` dan `depth=`.
4. Periksa daun `SAN` (`openssl x509 -in cert.pem -noout -ext subjectAltName`)—jangan pernah mengandalkan `CN`.
5. Periksa `notBefore`/`notAfter` terhadap `date -u`.
6. Verifikasi server mengirimkan `Leaf + Intermediate` (bukan Leaf saja, dan bukan Root).
7. Verifikasi penyimpanan kepercayaan OS berisi Root CA (`trust list` di RHEL atau `/etc/ssl/certs/` di Debian).
8. Periksa `Basic Constraints` (`CA:TRUE` pada perantara, `CA:FALSE` pada daun) dan `EKU` (`serverAuth` / `clientAuth`).
9. Periksa keterjangkauan OCSP/CRL jika klien menerapkan pencabutan yang ketat.
10. Verifikasi izin kunci pribadi (`0600`) dan konteks SELinux/AppArmor (`httpd_t` / `ssl_cert_t`).

---

## 12. Keamanan

- **Root CA Offline:** Jangan pernah menyimpan `rootCA.key` di server jaringan. Tetap terenkripsi pada HSM/kartu pintar dengan celah udara.
- **Masa Pakai & Otomatisasi Daun Pendek:** Menerbitkan sertifikat daun 47–90 hari dan mengotomatisasi rotasi melalui **ACME (RFC 8555)** (`certbot`, `step-ca`, HashiCorp Vault PKI) sehingga pencabutan jarang diperlukan.
- **Pengerasan TLS:** Nonaktifkan TLS 1.0/1.1/1.2-RSA-key-transport; menerapkan TLS 1.3 + rangkaian TLS 1.2 ECDHE-AEAD yang kuat; aktifkan **Stapling OCSP** dan **HSTS**.
- **Mutual TLS (mTLS):** Memerlukan sertifikat `clientAuth` untuk autentikasi layanan-ke-layanan tanpa kepercayaan.

---

## 13. Rekayasa Lanjutan

- **PKI Internal Otomatis:** Terapkan **Smallstep `step-ca`** atau **HashiCorp Vault PKI** sebagai CA Menengah yang mengekspos titik akhir ACME internal, memungkinkan server dan Kubernetes (`cert-manager`) memperbarui sertifikat mTLS/TLS yang berumur pendek (24 jam–7 hari) secara otomatis tanpa campur tangan manusia.
- **Transparansi Sertifikat (CT, RFC 9162):** CA WebPKI Publik mencatat semua sertifikat yang diterbitkan ke log CT pohon Merkle yang hanya ditambahkan, sehingga pemilik domain dapat mendeteksi sertifikat yang tidak sah/salah diterbitkan secara real-time.

---

## 14. Laboratorium Praktek (Fault-Injected)

1. **Tujuan Pembelajaran:** Membangun CA dua tingkat (`Root -> Intermediate -> Leaf`), melayani TLS melalui `openssl s_server`, memercayai Root di penyimpanan OS, dan mendiagnosis kesalahan PKI yang disuntikkan.
2. **Pengetahuan yang Diperlukan:** `openssl` CLI, format PEM, soket TCP, `curl`.
3. **Lingkungan yang Diperlukan:** Satu VM/container Linux dengan `openssl` dan `curl`.
4. **Topologi:** Pemroses TLS host tunggal (`127.0.0.1:8443`) diuji secara lokal melalui `curl --resolve` dan `openssl s_client`.
5. **Rencana Pengalamatan & Penamaan:** Nama Host `app01.lab.internal`, IP `127.0.0.1:8443`.
6. **Kondisi Awal:** Bersihkan direktori kerja `mkdir -p ~/pki-lab && cd ~/pki-lab`.
7. **Tugas:**
   - Buat sertifikat daun `rootCA`, `intCA`, dan `app01` (`SAN=DNS:app01.lab.internal`) menggunakan alur kerja Bagian 9.
   - Instal `rootCA.crt` ke toko kepercayaan OS (`update-ca-certificates` / `update-ca-trust extract`).
   - Mulai uji pendengar TLS: `openssl s_server -accept 8443 -cert app01-fullchain.pem -key app01.key -WWW`.
8. **Perilaku yang Diharapkan:** `curl` dan `s_client` memvalidasi rantai penuh secara bersih dengan keluar dari `0`.
9. **Perintah Verifikasi:**
   -`curl -v --resolve app01.lab.internal:8443:127.0.0.1 https://app01.lab.internal:8443/`
   - `openssl s_client -connect 127.0.0.1:8443 -servername app01.lab.internal </dev/null | grep "Verify return code"` -> `Verify return code: 0 (ok)`.
10. **Skenario Kegagalan (Injeksi Kesalahan):**
    - *Kesalahan A (Hilang Menengah):* Mulai ulang `s_server` hanya menggunakan `-cert app01.crt`, bukan `app01-fullchain.pem`.
    - *Kesalahan B (Ketidakcocokan SAN):* Hubungkan dengan `curl --resolve wrongname.lab.internal:8443:127.0.0.1 https://wrongname.lab.internal:8443/`.
    - *Kesalahan C (EKU Salah):* Tanda tangan ulang daun dengan `extendedKeyUsage = codeSigning` (menghilangkan `serverAuth`).
11. **Panduan Mengatasi Masalah Sistematis:**
    - Jalankan `openssl s_client` untuk setiap kesalahan: amati `Verify return code: 21 (unable to verify the first certificate)` (Kesalahan A), `curl: (60) SSL: no alternative certificate subject name matches` (Kesalahan B), dan `Verify return code: 26 (unsupported certificate purpose)` (Kesalahan C).
12. **Pembersihan & Pemulihan:** Pulihkan `app01-fullchain.pem` dan daun `serverAuth` yang valid, hapus `lab-root.crt` dari penyimpanan kepercayaan OS setelah selesai, dan jalankan kembali `update-ca-certificates` / `update-ca-trust extract`.
13. **Eksperimen Lebih Lanjut:** Memerlukan mTLS di `s_server` menggunakan `-Verify 2 -CAfile rootCA.crt` dan menguji koneksi dengan dan tanpa sertifikat `clientAuth`.

---

## 15. Penilaian

| Tingkat | Tugas Penilaian |
| :--- | :--- |
| **Level 1 (Ingat)** | Bedakan DER dengan PEM, dan jelaskan peran `Basic Constraints`, `SAN`, dan `EKU`. |
| **Level 2 (Pemahaman)** | Bandingkan jabat tangan TLS 1.2 dan TLS 1.3 dalam hal perjalanan pulang pergi, privasi sertifikat, dan Kerahasiaan Penerusan. |
| **Tingkat 3 (Aplikasi)** | Hasilkan CSR dengan beberapa SAN menggunakan `openssl.cnf` dan tanda tangani dengan CA Menengah menggunakan `openssl x509`. |
| **Level 4 (Analisis)** | Diagnosis mengapa `curl` gagal dengan `SSL certificate problem: unable to get local issuer certificate` ketika Root CA sudah ada di penyimpanan kepercayaan OS. |
| **Level 5 (Sintesis)** | Rancang PKI mTLS internal otomatis menggunakan Root CA offline, Vault/step-ca Intermediate, pembaruan ACME, dan stapel OCSP. |

---

## 16. Referensi

- Cooper, D., dkk., **RFC 5280**: *Sertifikat Infrastruktur Kunci Publik Internet X.509 dan Profil Daftar Pencabutan Sertifikat (CRL)*, IETF, 2008.
- Nystrom, M., & Kaliski, B., **RFC 2986**: *PKCS #10: Spesifikasi Sintaks Permintaan Sertifikasi Versi 1.7*, IETF, 2000.
- Josefsson, S., & Leonard, S., **RFC 7468**: *Pengkodean Tekstual Struktur PKIX, PKCS, dan CMS*, IETF, 2015.
- Santesson, S., dkk., **RFC 6960**: *X.509 Protokol Status Sertifikat Online Infrastruktur Kunci Publik Internet - OCSP*, IETF, 2013.
- Eastlake, D., **RFC 6066**: *Ekstensi Keamanan Lapisan Transportasi (TLS): Definisi Ekstensi*, IETF, 2011.
- Dierks, T., & Rescorla, E., **RFC 5246**: *Protokol Keamanan Lapisan Transportasi (TLS) Versi 1.2*, IETF, 2008.
- Rescorla, E., **RFC 8446**: *Protokol Keamanan Lapisan Transportasi (TLS) Versi 1.3*, IETF, 2018.
- Barnes, R., dkk., **RFC 8555**: *Lingkungan Manajemen Sertifikat Otomatis (ACME)*, IETF, 2019.
- Halaman manual Linux & dokumen OpenSSL: `openssl(1)`, `openssl-req(1)`, `openssl-x509(1)`, `openssl-verify(1)`, `openssl-s_client(1)`, `update-ca-certificates(8)`, `update-ca-trust(8)`.
