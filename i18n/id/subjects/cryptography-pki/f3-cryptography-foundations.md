---
i18n:
  source: subjects/cryptography-pki/f3-cryptography-foundations.md
  source_hash: da2f0e4a4dbc
  status: translated
---

# F3: Fondasi Kriptografi (Cryptography Foundations)

**Domain:** F — DNS, DHCP, Sinkronisasi Waktu, Kriptografi & PKI  
**Status:** Selesai  
**Prasyarat:** Aritmatika biner/heksadesimal, dasar aritmatika modular, syscall Linux, izin file (`umask`).

---

## 1. Tantangan Rekayasa: Keamanan Kriptografi pada Saluran yang Tidak Tepercaya

Sistem enterprise modern berkomunikasi melalui jaringan publik yang tidak tepercaya, switch virtual cloud multi-tenant, dan kabel fisik yang rentan terhadap inspeksi paket pasif serta injeksi aktif.

Di bawah model ancaman **Dolev-Yao threat model**, penyerang di jaringan memiliki kemampuan untuk:
1. **Menguping (eavesdrop)** pada semua raw frame jaringan.
2. **Memodifikasi atau merusak (modify or corrupt)** muatan data (payload) dalam transit.
3. **Menyuntikkan paket arbitrer** yang mengklaim berasal dari host yang sah.
4. **Memutar ulang (replay) pesan valid yang ditangkap sebelumnya**.

Mengandalkan protokol teks biasa (cleartext) atau algoritma kriptografi usang (seperti MD5, SHA-1, DES, atau AES-CBC yang tidak terotentikasi) menyebabkan kegagalan keamanan katastropik:
- **Padding Oracle Attacks:** Mendekripsi ciphertext tanpa otentikasi bita demi bita dengan mengamati waktu respons kesalahan aplikasi atau respons padding.
- **Bencana Penggunaan Ulang Nonce (Nonce-Reuse Catastrophes):** Menggunakan vektor inisialisasi yang sama dengan kunci simetris yang sama akan membocorkan keystream XOR yang mendasarinya dan menghancurkan integritas otentikasi.
- **Rusaknya Kerahasiaan Maju (Broken Forward Secrecy):** Mengenkripsi sesi secara langsung dengan kunci privat server jangka panjang memungkinkan musuh yang mencuri kunci privat berbulan-bulan kemudian untuk secara retroaktif mendekripsi semua rekaman lalu lintas masa lalu.

Misi operasional kita dalam pembelajaran ini:
- Memeriksa pemanenan entropi kernel Linux (`getrandom`, `/dev/urandom`) dan akselerasi perangkat keras kriptografi CPU (`AES-NI`, `CLMUL`).
- Mengonfigurasi pengaturan provider keamanan sistem OpenSSL 3.x di `/etc/ssl/openssl.cnf` untuk menerapkan konfigurasi default yang aman.
- Menghasilkan kunci privat standar PKCS#8 menggunakan kurva eliptik modern (**Ed25519** dan **X25519**).
- Menandatangani dan memverifikasi artefak perangkat lunak serta konfigurasi secara digital menggunakan `openssl pkeyutl`.
- Melakukan enkripsi simetris terotentikasi (AEAD) dan menurunkan kunci sesi bersama (ephemeral shared keys) dengan Perfect Forward Secrecy (PFS).
- Merusak, mendiagnosis, dan memperbaiki skenario kegagalan kriptografi nyata.

---

## 2. Langkah 1: Periksa Entropi Kernel dan Akselerasi Kriptografi

Sebelum membuat kunci apa pun atau menjalankan operasi kriptografi, verifikasi bahwa lingkungan kernel Linux telah menginisialisasi Cryptographically Secure Pseudo-Random Number Generator (CSPRNG) dan mendeteksi instruksi akselerasi perangkat keras.

Jalankan perintah diagnostik berikut:

```bash
cat /proc/sys/kernel/random/entropy_avail
```

### Pahami perintah entropi dan hasilnya

- `/proc/sys/kernel/random/entropy_avail`: File kernel virtual yang melaporkan perkiraan bit entropi yang tersedia dalam pool kernel.
- Pada kernel Linux modern (5.6 dan lebih baru), CSPRNG kernel menggunakan desain berbasis ChaCha20 yang di-seed dari fluktuasi waktu perangkat keras (timing jitter), interupsi, dan instruksi perangkat keras CPU (`RDRAND`/`RDSEED`).
- Output: Nilai `256` menunjukkan pool entropi telah di-seed sepenuhnya dan siap memasok bita acak yang aman secara kriptografis dan non-blocking melalui `getrandom(2)`.

Periksa flag akselerasi perangkat keras CPU:

```bash
lscpu | grep -E 'aes|pclmulqdq|rdrand|sha_ni'
```

- `lscpu`: Menampilkan informasi arsitektur CPU dari `/proc/cpuinfo`.
- `grep -E`: Menyaring set instruksi kriptografi kritis:
  - `aes`: Instruksi Intel/AMD AES-NI, menyediakan eksekusi putaran AES khusus pada perangkat keras dalam waktu konstan (melindungi dari serangan CPU cache-timing).
  - `pclmulqdq`: Perkalian tanpa carry (carry-less multiplication), diperlukan untuk komputasi GHASH berkecepatan tinggi dalam mode AES-GCM.
  - `rdrand`: Generator angka acak termal perangkat keras pada-chip.
  - `sha_ni`: Akselerasi perangkat keras untuk SHA-1 dan SHA-256.

Periksa versi OpenSSL dan provider yang dimuat:

```bash
openssl version -a
openssl list -providers
```

- `openssl version -a`: Mencetak versi OpenSSL, tanggal rilis, flag platform, dan direktori konfigurasi (`OPENSSLDIR: "/usr/lib/ssl"`). OpenSSL 3.x adalah standar pada Debian 12 dan distribusi Linux enterprise.
- `openssl list -providers`: Menampilkan provider algoritma kriptografi yang aktif. Provider `default` berisi algoritma modern yang aman. Algoritma usang yang tidak aman (seperti MD5, RC4, dan Blowfish) sengaja diisolasi di provider `legacy`.

---

## 3. Langkah 2: Konfigurasi Provider OpenSSL Sistem (/etc/ssl/openssl.cnf)

Buka `/etc/ssl/openssl.cnf` untuk mengonfigurasi kebijakan kriptografi di seluruh sistem:

```bash
sudo nano /etc/ssl/openssl.cnf
```

Periksa dan konfigurasikan blok inisialisasi provider tingkat atas:

```ini
openssl_conf = default_modules

[default_modules]
ssl_conf = ssl_module
providers = provider_sect

[provider_sect]
default = default_sect

[default_sect]
activate = 1

[ssl_module]
system_default = crypto_policy

[crypto_policy]
MinProtocol = TLSv1.3
CipherString = DEFAULT@SECLEVEL=2
```

### Pahami apa yang baru saja Anda konfigurasikan baris demi baris

**Pertama: Penunjuk Modul Tingkat Atas**

```ini
openssl_conf = default_modules

[default_modules]
ssl_conf = ssl_module
providers = provider_sect
```

- `openssl_conf = default_modules`: Direktif root wajib. Menginstruksikan `libcrypto` untuk mencari bagian `[default_modules]` saat inisialisasi library.
- `ssl_conf = ssl_module`: Menunjuk ke bagian konfigurasi yang mengatur nilai default klien dan server SSL/TLS.
- `providers = provider_sect`: Mendeklarasikan bagian yang menentukan provider algoritma kriptografi mana yang dimuat ke dalam memori.

**Kedua: Aktivasi Provider**

```ini
[provider_sect]
default = default_sect

[default_sect]
activate = 1
```

- `default = default_sect`: Mengaitkan nama `default` dengan bagian `[default_sect]`.
- `activate = 1`: Secara eksplisit memuat provider algoritma standar OpenSSL 3.x. Ini menyediakan implementasi waktu konstan modern dari AES, ChaCha20-Poly1305, SHA-2, SHA-3, RSA, ECDSA, Ed25519, dan X25519. Dengan menghilangkan blok provider `legacy`, algoritma usang seperti RC4 dan MD5 tidak dapat dimuat secara tidak sengaja oleh layanan.

**Ketiga: Pengerasan Default SSL/TLS**

```ini
[ssl_module]
system_default = crypto_policy

[crypto_policy]
MinProtocol = TLSv1.3
CipherString = DEFAULT@SECLEVEL=2
```

- `system_default = crypto_policy`: Menyuntikkan parameter kriptografi global ke dalam semua aplikasi yang tertaut dengan OpenSSL (seperti Nginx, Postfix, dan curl).
- `MinProtocol = TLSv1.3`: Menetapkan versi protokol TLS minimum yang dapat diterima ke TLS 1.3, mencegah serangan downgrade protokol ke TLS 1.0 atau 1.1.
- `CipherString = DEFAULT@SECLEVEL=2`: Menerapkan Tingkat Keamanan 2 (Security Level 2) di semua string cipher. Pada Tingkat 2, kunci RSA dan Diffie-Hellman yang lebih kecil dari 2048 bit akan ditolak, dan tanda tangan SHA-1 dilarang.

---

## 4. Langkah 3: Menghasilkan Kunci Kriptografi PKCS#8 (Ed25519 dan X25519)

Sekarang kita akan menghasilkan kunci asimetris modern menggunakan `openssl genpkey`.

Buat direktori terisolasi untuk laboratorium kriptografi kita:

```bash
mkdir -p ~/crypto-lab && cd ~/crypto-lab
```

Hasilkan kunci privat **Ed25519** untuk tanda tangan digital:

```bash
(umask 077 && openssl genpkey -algorithm Ed25519 -out release-sign.key)
```

Ekstrak kunci publik yang sesuai:

```bash
openssl pkey -in release-sign.key -pubout -out release-sign.pub
```

### Pahami perintah pembuatan kunci baris demi baris

- `(umask 077 && ...)`: Mengeksekusi perintah di subshell dengan mask pembuatan file yang ketat (`umask 077`). File apa pun yang dibuat di dalam subshell ini menerima izin `0600` (baca/tulis hanya oleh pemilik file, sama sekali tidak dapat diakses oleh pengguna lokal lainnya).
- `openssl genpkey`: Perintah terpadu modern OpenSSL untuk menghasilkan kunci privat asimetris dalam format standar PKCS#8. Tidak seperti `openssl genrsa` lama, `genpkey` mendukung kurva eliptik modern.
- `-algorithm Ed25519`: Memilih algoritma Edwards-curve Digital Signature Algorithm (RFC 8032) menggunakan Curve25519. Ed25519 memberikan keamanan 128-bit dengan kunci kecil 32 bita, operasi waktu konstan yang kebal terhadap serangan cache-timing, dan tanda tangan deterministik.
- `-out release-sign.key`: Menentukan file tujuan untuk PEM kunci privat.
- `openssl pkey`: Utilitas terpadu untuk memeriksa dan mengonversi kunci publik dan privat.
- `-in release-sign.key`: File kunci privat input.
- `-pubout`: Menginstruksikan OpenSSL untuk mengekstrak dan mengeluarkan hanya komponen kunci publik.
- `-out release-sign.pub`: File tujuan untuk kunci publik.

Periksa struktur kunci privat yang dihasilkan:

```bash
openssl pkey -in release-sign.key -text -noout
```

- `-text`: Mendekode dan mencetak parameter matematis kunci ke stdout.
- `-noout`: Menekan header dan footer blok Base64 PEM mentah.
- Output yang diharapkan:
  ```
  ED25519 Private-Key:
  priv:
      4a:12:ef:...
  pub:
      8c:9a:31:...
  ```

---

## 5. Langkah 4: Menandatangani dan Memverifikasi Manifest Rilis Secara Digital

Tanda tangan digital memberikan **keaslian (authenticity)** (bukti identitas pengirim) dan **integritas (integrity)** (bukti bahwa data belum dimodifikasi).

Buat file manifest rilis contoh:

```bash
printf "commit 4bde180\nversion 1.0.0\nbuild 20261130\n" > manifest.txt
```

Tandatangani manifest menggunakan kunci privat:

```bash
openssl pkeyutl -sign -inkey release-sign.key -rawin -in manifest.txt -out manifest.sig
```

Verifikasi tanda tangan menggunakan kunci publik:

```bash
openssl pkeyutl -verify -pubin -inkey release-sign.pub -rawin -in manifest.txt -sigfile manifest.sig
```

### Pahami perintah dan argumen tanda tangan

- `openssl pkeyutl`: Utilitas kriptografi tingkat rendah yang menyediakan akses langsung ke operasi algoritma kunci publik (penandatanganan, verifikasi, enkripsi, derivasi).
- `-sign`: Menentukan operasi penandatanganan kriptografis.
- `-inkey release-sign.key`: Menentukan file kunci penandatangan (kunci privat).
- `-rawin`: Parameter kritis. Menginstruksikan `pkeyutl` bahwa file input berisi bita pesan mentah alih-alih digest yang telah di-hash sebelumnya. Ed25519 secara native melakukan hash pada pesan sebagai bagian dari algoritma penandatanganan internalnya.
- `-in manifest.txt`: File input yang akan ditandatangani.
- `-out manifest.sig`: File output tanda tangan biner (panjang 64 bita untuk Ed25519).
- `-verify`: Menentukan operasi verifikasi tanda tangan.
- `-pubin`: Menunjukkan bahwa kunci yang disediakan melalui `-inkey` adalah kunci publik, bukan kunci privat.
- `-sigfile manifest.sig`: Menentukan file tanda tangan yang akan divalidasi terhadap data di `-in`.
- Output verifikasi yang diharapkan: `Signature Verified Successfully` keluar dengan kode balik 0.

---

## 6. Langkah 5: Enkripsi Simetris Terotentikasi (AEAD) dan Benchmarking

Enkripsi simetris menggunakan satu kunci rahasia bersama untuk enkripsi dan dekripsi. Dalam rekayasa modern, kita secara ketat menggunakan **Authenticated Encryption with Associated Data (AEAD)**.

Cipher AEAD (seperti **AES-256-GCM** dan **ChaCha20-Poly1305**) menyediakan:
1. **Kerahasiaan (Confidentiality):** Data dienkripsi menjadi ciphertext.
2. **Keaslian & Integritas (Authenticity & Integrity):** Tag otentikasi 128-bit menjamin bahwa ciphertext maupun Associated Data (seperti header paket yang tidak dienkripsi) tidak mengalami perubahan.

Uji tolok ukur (benchmark) kedua cipher AEAD pada perangkat keras Anda:

```bash
openssl speed -evp aes-256-gcm chacha20-poly1305
```

- `speed`: Mesin benchmark OpenSSL.
- `-evp`: Menggunakan antarmuka tingkat tinggi EVP, memastikan akselerasi perangkat keras CPU (`AES-NI`) aktif selama pengujian.
- Bandingkan throughput pada blok 1024 bita dan 8192 bita. Pada perangkat keras dengan `AES-NI`, AES-256-GCM biasanya mencapai kecepatan melebihi 5 GB/s. Pada platform tanpa dukungan perangkat keras AES (seperti CPU ARM daya rendah), ChaCha20-Poly1305 memberikan kinerja yang lebih unggul.

Hasilkan kunci dan nonce yang aman menggunakan CSPRNG kernel:

```bash
openssl rand -hex 32 > symmetric.key
openssl rand -hex 12 > nonce.hex
```

- `openssl rand`: Mengueri CSPRNG Linux melalui `getrandom(2)` untuk menghasilkan bita acak yang tidak dapat diprediksi.
- `-hex 32`: Menghasilkan 32 bita acak (256 bit) yang direpresentasikan sebagai 64 karakter heksadesimal, cocok untuk kunci AES-256 atau ChaCha20.
- `-hex 12`: Menghasilkan 12 bita acak (96 bit), panjang standar nonce (Initialization Vector) untuk AES-GCM dan ChaCha20-Poly1305.
- **Invariant Keamanan Nonce:** Dalam AES-GCM dan ChaCha20-Poly1305, **jangan pernah menggunakan kembali nonce dengan kunci yang sama**. Menggunakan kembali nonce memungkinkan penyerang menghitung XOR dari dua teks biasa dan secara matematis memulihkan kunci tag otentikasi!

---

## 7. Langkah 6: Derivasi Kunci Diffie-Hellman (X25519) dan Kerahasian Maju (Forward Secrecy)

Ketika dua node jaringan berkomunikasi, mereka harus menetapkan kunci sesi simetris bersama tanpa mengirimkan kunci tersebut melalui kabel. Hal ini dicapai menggunakan **Elliptic Curve Diffie-Hellman (ECDH)** melalui Curve25519 (**X25519**, RFC 7748).

Simulasikan dua host yang berkomunikasi: Node 1 (klien) dan Node 2 (server).

Hasilkan pasangan kunci untuk kedua node:

```bash
(umask 077 && openssl genpkey -algorithm X25519 -out node1.key)
openssl pkey -in node1.key -pubout -out node1.pub

(umask 077 && openssl genpkey -algorithm X25519 -out node2.key)
openssl pkey -in node2.key -pubout -out node2.pub
```

Sekarang turunkan rahasia bersama pada Node 1 menggunakan kunci privatnya dan kunci publik Node 2:

```bash
openssl pkeyutl -derive -inkey node1.key -peerkey node2.pub -out secret1.bin
```

Turunkan rahasia bersama pada Node 2 menggunakan kunci privatnya dan kunci publik Node 1:

```bash
openssl pkeyutl -derive -inkey node2.key -peerkey node1.pub -out secret2.bin
```

### Pahami parameter derivasi

- `-derive`: Menginstruksikan OpenSSL untuk melakukan kesepakatan kunci (perkalian skalar Diffie-Hellman).
- `-inkey <private-key>`: Skalar kunci privat milik node lokal.
- `-peerkey <public-key>`: Titik kunci publik milik peer jarak jauh yang diterima melalui jaringan.
- `-out <file>`: Titik rahasia bersama 32 bita yang dihasilkan pada kurva eliptik.

Verifikasi bahwa kedua node menurunkan rahasia bersama yang persis sama:

```bash
cmp secret1.bin secret2.bin
```

- `cmp`: Utilitas perbandingan file bita demi bita.
- Jika file identik, `cmp` tidak mengeluarkan output apa pun dan keluar dengan status 0.

### Mengapa ini mencapai Perfect Forward Secrecy (PFS)

Node 1 dan Node 2 menghasilkan pasangan `node1.key` dan `node2.key` baru untuk setiap sesi baru. Segera setelah `secret1.bin` diturunkan dan dimasukkan ke dalam Key Derivation Function (HKDF), kunci privat sementara (ephemeral) tersebut dihapus dari RAM. Sekalipun musuh menangkap semua lalu lintas jaringan dan kemudian mencuri kunci identitas jangka panjang server, sesi masa lalu tidak dapat didekripsi karena kunci privat sementara tersebut sudah tidak ada lagi di dunia.

---

## 8. Langkah 7: Rusak, Diagnosis, Perbaiki (Break It, Diagnose It, Fix It)

### Skenario Kegagalan 1: Verifikasi Tanda Tangan Digital Gagal Karena Perubahan Data

**Kesalahan yang Disuntikkan:**  
Musuh atau transmisi yang rusak mengubah satu bita dalam `manifest.txt`:

```bash
echo "# corrupted" >> manifest.txt
```

**Gejala yang Terlihat:**  
Verifikasi langsung gagal:

```bash
openssl pkeyutl -verify -pubin -inkey release-sign.pub -rawin -in manifest.txt -sigfile manifest.sig
```

Output:
```
Signature Verification Failure
```
Perintah keluar dengan kode balik 1.

**Prosedur Diagnostik:**  
1. Periksa ukuran file dan jumlah baris terhadap metadata manifest asli:
   ```bash
   wc -l manifest.txt
   ```
2. Verifikasi digest hash dari file yang diterima terhadap checksum yang diketahui baik:
   ```bash
   sha256sum manifest.txt
   ```

**Solusi:**  
Pulihkan file manifest yang autentik dan belum diubah. Tanda tangan digital secara matematis menjamin bahwa perubahan satu bit muatan pun tidak dapat lolos dari deteksi.

---

### Skenario Kegagalan 2: Izin File Tidak Aman pada Kunci Privat

**Kesalahan yang Disuntikkan:**  
Pengembang atau skrip otomasi membuat kunci privat tanpa menyetel `umask`, meninggalkan izin sebagai `0644`:

```bash
chmod 644 release-sign.key
```

**Gejala yang Terlihat:**  
Pengguna non-privilege atau akun layanan yang disusupi yang berjalan pada host Linux multi-pengguna yang sama dapat membaca `release-sign.key` dan memalsukan tanda tangan rilis.

**Prosedur Diagnostik:**  
Audit izin file di seluruh direktori kriptografi:

```bash
ls -l *.key
```

Jika izin menampilkan `-rw-r--r--`, kunci privat dapat dibaca oleh publik!

**Solusi:**  
Segera kunci izin file:

```bash
chmod 600 *.key
```

Pastikan skrip otomasi menggunakan `(umask 077 && openssl genpkey ...)` untuk mencegah kondisi perlombaan (race condition) selama pembuatan file.

---

### Skenario Kegagalan 3: Cipher Usang yang Tidak Aman Diblokir oleh Tingkat Keamanan Sistem

**Kesalahan yang Disuntikkan:**  
Skrip lama mencoba mengenkripsi data menggunakan DES atau RC4 di bawah konfigurasi default OpenSSL modern:

```bash
openssl enc -rc4 -in manifest.txt -out manifest.enc
```

**Gejala yang Terlihat:**  
Perintah gagal dengan pesan kesalahan:
```
Error setting cipher
0030...:error:0308010C:digital envelope routines:inner_evp_generic_fetch:unsupported:...
```

**Prosedur Diagnostik:**  
1. Periksa provider algoritma yang aktif:
   ```bash
   openssl list -providers
   ```
2. Periksa apakah algoritma tersebut termasuk dalam provider legacy:
   ```bash
   openssl list -cipher-algorithms -provider legacy
   ```
   RC4, DES, dan Blowfish hanya tercantum di bawah `legacy`.

**Solusi:**  
Jangan mencoba mengaktifkan provider legacy di lingkungan produksi. Modernisasi aplikasi untuk menggunakan AES-256-GCM atau ChaCha20-Poly1305. Cipher usang memiliki kelemahan kriptanalisis praktis yang diketahui dan harus tetap dinonaktifkan.

---

## 9. Langkah 8: Tantangan Praktis Rekayasa (Practical Engineering Challenge)

Untuk membuktikan penguasaan fondasi kriptografi, tulis skrip verifikasi shell otomatis bernama `verify-artifact.sh`:

1. **Persyaratan Skrip:**
   - Skrip menerima dua argumen: `<artifact-file>` dan `<signature-file>`.
   - Skrip memverifikasi tanda tangan terhadap `/etc/ssl/certs/release-signer.pub` menggunakan `openssl pkeyutl`.
   - Jika tanda tangan valid, cetak `[OK] Artifact integrity and authenticity verified` dan keluar dengan kode 0.
   - Jika file telah diubah atau tanda tangan tidak valid, cetak `[FAIL] Security violation: signature mismatch` ke stderr dan keluar dengan kode 1.
2. **Kriteria Verifikasi:**
   - Uji skrip Anda dengan file konfigurasi yang baru ditandatangani dan amati keluar dengan bersih 0.
   - Tambahkan spasi ke file dan verifikasi bahwa skrip secara andal mendeteksi perubahan tersebut, mengeluarkan pesan kesalahan ke stderr, dan keluar dengan kode 1.
