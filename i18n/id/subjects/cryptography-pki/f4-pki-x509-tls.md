---
i18n:
  source: subjects/cryptography-pki/f4-pki-x509-tls.md
  source_hash: 6d9f152afaf3
  status: translated
---

# F4: Public Key Infrastructure (PKI), X.509v3, dan TLS

**Domain:** F — DNS, DHCP, Sinkronisasi Waktu, Kriptografi & PKI  
**Status:** Selesai  
**Prasyarat:** F3 Fondasi Kriptografi (RSA/ECC, hash, tanda tangan digital, ECDHE, AEAD), jaringan TCP/IP, DNS.

---

## 1. Tantangan Rekayasa: Certificate Authority Enterprise dan Arsitektur Rantai Kepercayaan (Chain-of-Trust)

Dalam jaringan enterprise, enkripsi saja tidak memadai jika klien tidak dapat mengotentikasi identitas server di ujung lain dari koneksi TCP. Tanpa verifikasi identitas kriptografis, penyerang Man-in-the-Middle (MITM) aktif pada switch jaringan atau gateway dapat mencegat koneksi klien, menegosiasikan saluran terenkripsi terpisah dengan kedua belah pihak, serta memeriksa atau memodifikasi seluruh lalu lintas teks biasa (cleartext).

Untuk menyelesaikan masalah ini, infrastruktur modern mengandalkan **Public Key Infrastructure (PKI)** menggunakan sertifikat digital **X.509v3**:
- Sebuah **Certificate Authority (CA)** tepercaya menjamin identitas server dengan menandatangani kunci publik dan Subject Alternative Names (SAN) mereka secara digital.
- Browser, klien API, dan sistem operasi menyimpan kunci publik Root CA di dalam trust store lokal mereka.
- Ketika aplikasi terhubung ke `https://web-lb.nusantara.id`, server menyajikan rantai sertifikatnya. Klien memvalidasi tanda tangan matematis di sepanjang rantai kembali ke Root CA tepercayanya.

Dalam lingkungan enterprise privat, CA komersial publik (seperti Let's Encrypt atau DigiCert) tidak dapat menerbitkan sertifikat untuk zona DNS privat internal (`nusantara.id`, `10.0.2.10`) tanpa mengekspos rekaman DNS privat atau endpoint validasi web publik. Mengandalkan sertifikat self-signed ad-hoc pada setiap server akan memicu peringatan keamanan browser (`SEC_ERROR_UNKNOWN_ISSUER`), memaksa teknisi untuk menonaktifkan validasi TLS dalam skrip (`curl -k`), dan menghancurkan postur keamanan.

Misi operasional kita dalam pembelajaran ini:
- Membangun Certificate Authority privat dua tingkat (sebuah **Root CA** offline dan sebuah **Intermediate Issuing CA** aktif) pada Debian 12 menggunakan OpenSSL 3.x.
- Menyusun file otoritatif `/etc/ssl/ca.cnf` yang mendefinisikan profil ekstensi X.509v3 yang tepat: `[ v3_ca ]`, `[ v3_intermediate_ca ]`, dan `[ server_cert ]`.
- Menerapkan standar keamanan modern: Subject Alternative Names (SAN) wajib, `basicConstraints` yang ketat (`CA:FALSE` pada sertifikat leaf), dan `keyUsage` yang presisi.
- Menghasilkan dan menandatangani sertifikat leaf untuk `web-lb.nusantara.id` (`10.0.2.10`), menyusun `web-lb-fullchain.pem`, dan memverifikasi rantai secara matematis secara offline.
- Memasang Root CA ke dalam trust store OS Debian (`/usr/local/share/ca-certificates/`) dan menguji jabat tangan TLS 1.3 menggunakan `openssl s_client`.
- Merusak, mendiagnosis, dan memperbaiki kegagalan PKI nyata.

---

## 2. Langkah 1: Instalasi OpenSSL dan Utilitas Manajemen CA

Masuk ke server manajemen sebagai administrator:

```bash
sudo apt-get update && sudo apt-get install -y openssl ca-certificates
```

### Pahami perintah dan paket yang diinstal

- `sudo`: Meningkatkan hak eksekusi ke root, diperlukan untuk menulis file konfigurasi di `/etc/ssl` dan memperbarui trust store CA di seluruh sistem.
- `apt-get update`: Menyegarkan cache indeks paket dari repositori cermin Debian.
- `apt-get install -y`: Menginstal paket-paket yang ditentukan tanpa meminta konfirmasi manual di stdin (`-y`).
- `openssl`: Alat CLI kriptografi inti OpenSSL 3.x dan pustaka `libcrypto`/`libssl`.
- `ca-certificates`: Paket yang menyediakan penyimpanan seluruh sistem dari Root CA tepercaya (`/etc/ssl/certs/ca-certificates.crt`) dan utilitas `update-ca-certificates`.

Verifikasi versi OpenSSL yang diinstal:

```bash
openssl version
```

Output harus menampilkan OpenSSL 3.x.x (standar pada Debian 12).

---

## 3. Langkah 2: Menulis File Konfigurasi OpenSSL CA (/etc/ssl/ca.cnf)

Manajemen OpenSSL CA memerlukan file konfigurasi otoritatif yang mendefinisikan lokasi database, kebijakan penandatanganan, dan profil ekstensi X.509.

Buat `/etc/ssl/ca.cnf`:

```bash
sudo nano /etc/ssl/ca.cnf
```

Masukkan konfigurasi persis ini ke dalam file:

```ini
[ ca ]
default_ca = CA_default

[ CA_default ]
dir               = /etc/ssl/nusantara-ca
certs             = $dir/certs
crl_dir           = $dir/crl
new_certs_dir     = $dir/newcerts
database          = $dir/index.txt
serial            = $dir/serial
RANDFILE          = $dir/private/.rand

private_key       = $dir/private/ca.key
certificate       = $dir/certs/ca.crt

default_md        = sha256
name_opt          = ca_default
cert_opt          = ca_default
default_days      = 375
preserve          = no
policy            = policy_loose

[ policy_loose ]
countryName             = optional
stateOrProvinceName     = optional
localityName            = optional
organizationName        = optional
organizationalUnitName  = optional
commonName              = supplied
emailAddress            = optional

[ req ]
default_bits        = 2048
distinguished_name  = req_distinguished_name
string_mask         = utf8only
default_md          = sha256

[ req_distinguished_name ]
commonName                      = Common Name (CN)

[ v3_ca ]
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid:always,issuer
basicConstraints = critical, CA:true
keyUsage = critical, digitalSignature, cRLSign, keyCertSign

[ v3_intermediate_ca ]
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid:always,issuer
basicConstraints = critical, CA:true, pathlen:0
keyUsage = critical, digitalSignature, cRLSign, keyCertSign

[ server_cert ]
basicConstraints = critical, CA:false
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid:always,issuer
keyUsage = critical, digitalSignature, keyEncipherment
extendedKeyUsage = serverAuth
```

### Pahami apa yang baru saja Anda konfigurasikan baris demi baris

**Pertama: Jalur Database CA dan Nilai Default**

```ini
[ ca ]
default_ca = CA_default

[ CA_default ]
dir               = /etc/ssl/nusantara-ca
certs             = $dir/certs
crl_dir           = $dir/crl
new_certs_dir     = $dir/newcerts
database          = $dir/index.txt
serial            = $dir/serial
```

- `[ ca ]` dan `default_ca = CA_default`: Mendeklarasikan profil CA default yang akan dieksekusi saat menjalankan `openssl ca`.
- `dir = /etc/ssl/nusantara-ca`: Direktori root yang menampung semua status CA, sertifikat, dan kunci privat.
- `database = $dir/index.txt`: Database file teks biasa yang melacak semua sertifikat yang diterbitkan, valid, dan dicabut.
- `serial = $dir/serial`: File yang berisi nomor seri heksadesimal berikutnya yang akan diberikan ke sertifikat yang diterbitkan. RFC 5280 mengamanatkan bahwa nomor seri harus positif dan unik untuk setiap CA.

**Kedua: Kebijakan Penandatanganan dan Nilai Default**

```ini
default_md        = sha256
default_days      = 375
policy            = policy_loose
```

- `default_md = sha256`: Menentukan SHA-256 sebagai algoritma hash kriptografi yang digunakan untuk menandatangani sertifikat, mencegah kerentanan tabrakan (collision) yang ada pada MD5 dan SHA-1.
- `default_days = 375`: Masa berlaku sertifikat standar (kira-kira 1 tahun ditambah masa tenggang perpanjangan 10 hari).
- `policy = policy_loose`: Menentukan bidang Subject Distinguished Name (DN) mana yang harus cocok dengan CA. Di bawah `policy_loose`, hanya `commonName` yang wajib (`supplied`), memungkinkan penamaan host internal yang fleksibel.

**Ketiga: Profil Root CA ([ v3_ca ])**

```ini
[ v3_ca ]
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid:always,issuer
basicConstraints = critical, CA:true
keyUsage = critical, digitalSignature, cRLSign, keyCertSign
```

- `basicConstraints = critical, CA:true`: Batasan keamanan PKI yang mendasar. `CA:true` menunjukkan bahwa sertifikat ini milik Certificate Authority yang berwenang menandatangani sertifikat subordinat. `critical` mewajibkan klien TLS apa pun yang tidak memahami ekstensi ini untuk segera menolak sertifikat.
- `keyUsage = critical, digitalSignature, cRLSign, keyCertSign`: Membatasi kunci privat hanya untuk menandatangani sertifikat lain (`keyCertSign`), menandatangani daftar pencabutan (`cRLSign`), dan menghasilkan tanda tangan digital.

**Keempat: Profil Intermediate CA ([ v3_intermediate_ca ])**

```ini
[ v3_intermediate_ca ]
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid:always,issuer
basicConstraints = critical, CA:true, pathlen:0
keyUsage = critical, digitalSignature, cRLSign, keyCertSign
```

- `pathlen:0`: Pembatas arsitektur (guardrail). Menentukan bahwa Intermediate CA ini dapat menerbitkan sertifikat leaf, namun **tidak dapat** menerbitkan CA subordinat lebih lanjut di bawahnya (panjang jalur maksimum adalah 0). Jika penyerang mencuri kunci privat Intermediate CA, mereka tidak dapat membuat hierarki sub-CA liar.

**Kelima: Profil Sertifikat Server Leaf ([ server_cert ])**

```ini
[ server_cert ]
basicConstraints = critical, CA:false
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid:always,issuer
keyUsage = critical, digitalSignature, keyEncipherment
extendedKeyUsage = serverAuth
```

- `basicConstraints = critical, CA:false`: Secara eksplisit melarang sertifikat leaf ini menandatangani sertifikat lain.
- `extendedKeyUsage = serverAuth`: Diperlukan oleh tumpukan TLS modern (Nginx, HAProxy, OpenSSL, browser web). Mengotorisasi sertifikat ini secara khusus untuk Otentikasi Server Web TLS.

---

## 4. Langkah 3: Inisialisasi Struktur Database CA

Buat direktori yang diperlukan dan inisialisasi file database:

```bash
sudo mkdir -p /etc/ssl/nusantara-ca/{certs,crl,newcerts,private}
sudo chmod 700 /etc/ssl/nusantara-ca/private
sudo touch /etc/ssl/nusantara-ca/index.txt
sudo sh -c 'echo 1000 > /etc/ssl/nusantara-ca/serial'
```

### Pahami perintah pengaturan

- `mkdir -p /etc/ssl/nusantara-ca/...`: Membuat hierarki direktori khusus.
- `chmod 700 .../private`: Memastikan bahwa hanya pengguna root yang dapat mengakses direktori yang berisi kunci privat CA.
- `touch .../index.txt`: Menginisialisasi database teks kosong yang melacak status sertifikat.
- `echo 1000 > .../serial`: Mengisi nomor seri sertifikat awal ke `1000` (heksadesimal).

---

## 5. Langkah 4: Menghasilkan Root CA dan Intermediate CA

### Hasilkan Root CA

Hasilkan kunci privat RSA 4096-bit untuk Root CA:

```bash
sudo sh -c 'umask 077 && openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:4096 -out /etc/ssl/nusantara-ca/private/root-ca.key'
```

Buat sertifikat Root CA self-signed dengan masa berlaku 10 tahun (3650 hari):

```bash
sudo openssl req -config /etc/ssl/ca.cnf \
  -key /etc/ssl/nusantara-ca/private/root-ca.key \
  -new -x509 -days 3650 -sha256 \
  -extensions v3_ca \
  -out /etc/ssl/nusantara-ca/certs/root-ca.crt \
  -subj "/CN=Nusantara Root CA"
```

### Hasilkan dan Tandatangani Intermediate CA

Hasilkan kunci privat RSA 2048-bit untuk Intermediate CA:

```bash
sudo sh -c 'umask 077 && openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out /etc/ssl/nusantara-ca/private/intermediate-ca.key'
```

Hasilkan Certificate Signing Request (CSR) untuk Intermediate CA:

```bash
sudo openssl req -config /etc/ssl/ca.cnf \
  -key /etc/ssl/nusantara-ca/private/intermediate-ca.key \
  -new -sha256 \
  -out /etc/ssl/nusantara-ca/certs/intermediate-ca.csr \
  -subj "/CN=Nusantara Intermediate CA"
```

Tandatangani CSR Intermediate CA menggunakan Root CA dengan masa berlaku 5 tahun (1825 hari):

```bash
sudo openssl ca -config /etc/ssl/ca.cnf \
  -keyfile /etc/ssl/nusantara-ca/private/root-ca.key \
  -cert /etc/ssl/nusantara-ca/certs/root-ca.crt \
  -extensions v3_intermediate_ca \
  -days 1825 -notext -batch \
  -in /etc/ssl/nusantara-ca/certs/intermediate-ca.csr \
  -out /etc/ssl/nusantara-ca/certs/intermediate-ca.crt
```

### Pahami argumen penandatanganan

- `openssl ca`: Memanggil mesin penandatanganan certificate authority OpenSSL.
- `-keyfile .../root-ca.key`: Menentukan kunci privat otoritas penandatangan.
- `-cert .../root-ca.crt`: Menentukan sertifikat otoritas penandatangan.
- `-extensions v3_intermediate_ca`: Menerapkan profil intermediate CA (termasuk `CA:true` dan `pathlen:0`).
- `-days 1825`: Menetapkan masa berlaku sertifikat menjadi 5 tahun.
- `-notext`: Menghilangkan decoding teks lengkap dari file output, hanya menyimpan blok sertifikat PEM mentah.
- `-batch`: Mode batch non-interaktif, menekan konfirmasi pada stdin.

---

## 6. Langkah 5: Menerbitkan Sertifikat TLS Leaf dengan Subject Alternative Names (SAN)

Sekarang kita akan menerbitkan sertifikat leaf untuk load balancer `web-lb.nusantara.id` pada IP `10.0.2.10`.

Hasilkan kunci privat server:

```bash
sudo sh -c 'umask 077 && openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out /etc/ssl/nusantara-ca/private/web-lb.key'
```

Hasilkan CSR dengan **Subject Alternative Names (SAN)** wajib:

```bash
sudo openssl req -new \
  -key /etc/ssl/nusantara-ca/private/web-lb.key \
  -out /etc/ssl/nusantara-ca/certs/web-lb.csr \
  -subj "/CN=web-lb.nusantara.id" \
  -addext "subjectAltName = DNS:web-lb.nusantara.id, DNS:web.nusantara.id, IP:10.0.2.10"
```

- `-addext`: Menyuntikkan ekstensi X.509 langsung ke dalam CSR. Browser modern dan implementasi TLS secara ketat memerlukan ekstensi `subjectAltName` dan mengabaikan `CN`.

Tandatangani sertifikat leaf menggunakan Intermediate CA:

```bash
sudo openssl ca -config /etc/ssl/ca.cnf \
  -keyfile /etc/ssl/nusantara-ca/private/intermediate-ca.key \
  -cert /etc/ssl/nusantara-ca/certs/intermediate-ca.crt \
  -extensions server_cert \
  -copy_extensions copyall \
  -days 375 -notext -batch \
  -in /etc/ssl/nusantara-ca/certs/web-lb.csr \
  -out /etc/ssl/nusantara-ca/certs/web-lb.crt
```

- `-copy_extensions copyall`: Memerintahkan OpenSSL untuk menyalin ekstensi `subjectAltName` yang diminta dalam CSR ke dalam sertifikat akhir yang ditandatangani.

### Susun Bundel Fullchain

Dalam penerapan server TLS, server harus menyajikan sertifikat leaf diikuti oleh sertifikat perantara apa pun hingga, namun tidak termasuk, Root CA tepercaya:

```bash
sudo sh -c 'cat /etc/ssl/nusantara-ca/certs/web-lb.crt /etc/ssl/nusantara-ca/certs/intermediate-ca.crt > /etc/ssl/nusantara-ca/certs/web-lb-fullchain.pem'
```

**Mengapa Root CA dikecualikan dari fullchain.pem:**  
Klien telah menyimpan Root CA di dalam trust store lokal mereka. Mentransmisikan Root CA dalam jabat tangan TLS server membuang-buang bandwidth dan paket jaringan tanpa menambahkan verifikasi keamanan apa pun.

---

## 7. Langkah 6: Validasi Rantai Kepercayaan dan Pasang Root CA di Trust Store Sistem

Sebelum menerapkan sertifikat ke layanan, verifikasi seluruh rantai kepercayaan secara offline:

```bash
openssl verify -CAfile /etc/ssl/nusantara-ca/certs/root-ca.crt \
  -untrusted /etc/ssl/nusantara-ca/certs/intermediate-ca.crt \
  /etc/ssl/nusantara-ca/certs/web-lb.crt
```

### Pahami perintah verifikasi

- `openssl verify`: Memvalidasi rantai kepercayaan sertifikat X.509.
- `-CAfile .../root-ca.crt`: Menentukan jangkar root yang tepercaya.
- `-untrusted .../intermediate-ca.crt`: Memasok sertifikat perantara yang diperlukan untuk membangun jembatan dari leaf ke root.
- Output yang diharapkan: `/etc/ssl/nusantara-ca/certs/web-lb.crt: OK` keluar dengan status 0.

### Pasang Root CA ke Trust Store Sistem Debian

Pasang Root CA sehingga utilitas sistem (`curl`, `wget`, Python, Go) secara otomatis memercayai sertifikat yang diterbitkan oleh CA privat kita:

```bash
sudo cp /etc/ssl/nusantara-ca/certs/root-ca.crt /usr/local/share/ca-certificates/nusantara-root-ca.crt
sudo update-ca-certificates
```

- `cp ... /usr/local/share/ca-certificates/`: Lokasi standar Debian untuk jangkar CA yang disediakan administrator (file harus berakhiran `.crt`).
- `update-ca-certificates`: Membangun kembali `/etc/ssl/certs/ca-certificates.crt` dan membuat symlink hash OpenSSL (`c_rehash`).
- Output: `1 added, 0 removed; done.` mengonfirmasi Root CA kita terdaftar di seluruh sistem.

### Uji Jabat Tangan TLS Langsung dengan openssl s_client

Uji koneksi ke endpoint TLS (seperti server Nginx atau HAProxy yang dikonfigurasi dengan `web-lb-fullchain.pem`):

```bash
openssl s_client -connect 10.0.2.10:443 -servername web-lb.nusantara.id -brief
```

- `openssl s_client`: Klien koneksi TLS diagnostik.
- `-connect 10.0.2.10:443`: IP dan port target.
- `-servername web-lb.nusantara.id`: Menyuntikkan ekstensi Server Name Indication (SNI) ke dalam `ClientHello`.
- `-brief`: Mencetak ringkasan singkat dari jabat tangan (versi protokol, cipher suite yang dinegosiasikan, dan hasil verifikasi sertifikat).
- Pemeriksaan verifikasi: Verifikasi bahwa output menampilkan `Verification: OK` dan `Verify return code: 0 (ok)`.

---

## 8. Langkah 7: Rusak, Diagnosis, Perbaiki (Break It, Diagnose It, Fix It)

### Skenario Kegagalan 1: Intermediate CA Hilang dari Rantai Sertifikat Server

**Kesalahan yang Disuntikkan:**  
Seorang administrator mengonfigurasi Nginx atau HAProxy hanya dengan `web-lb.crt` alih-alih `web-lb-fullchain.pem`:

```nginx
ssl_certificate /etc/ssl/nusantara-ca/certs/web-lb.crt;
```

**Gejala yang Terlihat:**  
Klien yang belum memiliki Intermediate CA di dalam cache lokalnya akan gagal dengan kesalahan verifikasi:

```bash
curl https://web-lb.nusantara.id
```

Output:
```
curl: (60) SSL certificate problem: unable to get local issuer certificate
```

**Prosedur Diagnostik:**  
Jalankan `openssl s_client` tanpa memasok sertifikat perantara:

```bash
openssl s_client -connect 10.0.2.10:443 -servername web-lb.nusantara.id
```

Amati kedalaman rantai sertifikat:
```
Certificate chain
 0 s:CN = web-lb.nusantara.id
   i:CN = Nusantara Intermediate CA
Verify return code: 21 (unable to verify the first certificate)
```
Hanya sertifikat `0` yang dikirim oleh server! Klien tidak dapat membangun rantai ke `Nusantara Root CA`.

**Solusi:**  
Konfigurasi ulang layanan web untuk menyajikan bundel lengkap yang berisi sertifikat leaf dan intermediate:

```nginx
ssl_certificate /etc/ssl/nusantara-ca/certs/web-lb-fullchain.pem;
```

Muat ulang layanan dan verifikasi bahwa `s_client` menampilkan sertifikat `0` dan sertifikat `1`.

---

## 9. Langkah 8: Tantangan Praktis Rekayasa (Practical Engineering Challenge)

Untuk membuktikan penguasaan penuh atas PKI enterprise dan manajemen siklus hidup sertifikat:

1. **Terbitkan Sertifikat Server Email Internal:**
   - Hostname server: `int-mail.nusantara.id` (`10.0.1.10`).
   - Kunci privat: Hasilkan kunci RSA 2048-bit di `/etc/ssl/nusantara-ca/private/int-mail.key`.
   - Persyaratan SAN: `DNS:int-mail.nusantara.id, DNS:mail.nusantara.id, IP:10.0.1.10`.
   - Tandatangani menggunakan `intermediate-ca.crt` dengan profil `server_cert`.
   - Susun `int-mail-fullchain.pem`.
2. **Kriteria Verifikasi:**
   - `openssl verify -CAfile /etc/ssl/nusantara-ca/certs/root-ca.crt -untrusted /etc/ssl/nusantara-ca/certs/intermediate-ca.crt /etc/ssl/nusantara-ca/certs/int-mail.crt` keluar dengan status 0 (`OK`).
   - `openssl x509 -in /etc/ssl/nusantara-ca/certs/int-mail.crt -noout -ext subjectAltName` mengonfirmasi ketiga pengidentifikasi SAN ada.
   - Izin kunci privat diverifikasi sebagai `0600`.
