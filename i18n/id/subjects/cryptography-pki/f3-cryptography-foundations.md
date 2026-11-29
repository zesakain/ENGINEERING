---
i18n:
  source: subjects/cryptography-pki/f3-cryptography-foundations.md
  source_hash: 3e33d7bc8ea0
  status: translated
---

# F3: Landasan Kriptografi

**Domain:** F — DNS, DHCP, Sinkronisasi Waktu, Kriptografi & PKI  
**Status:** Selesai  
**Prasyarat:** Aritmatika biner/heksadesimal, dasar-dasar aritmatika modular, panggilan sistem Linux, dan sistem file `/dev` / `/proc`.

---

## 1. Pendahuluan dan Definisi Masalah

### Apa Itu Kriptografi Terapan
Kriptografi terapan adalah disiplin matematika dan rekayasa sistem yang mentransformasikan data sehingga **kerahasiaan**, **integritas**, **keaslian**, dan **non-penyangkalan** tetap berlaku bahkan ketika musuh aktif mengendalikan seluruh saluran komunikasi (**model ancaman Dolev-Yao**, di mana penyerang dapat membaca, menjatuhkan, memutar ulang, menunda, dan menyuntikkan paket sewenang-wenang).

### Masalah yang Dipecahkan
Protokol jaringan standar (IP, TCP, UDP, HTTP, DNS) mengirimkan paket teks jelas melalui router, sakelar, dan tautan nirkabel yang tidak tepercaya. Tanpa primitif kriptografi:
1. **Menguping secara pasif** memperlihatkan kredensial, token sesi, dan payload ke ketukan mana pun di sepanjang jalur.
2. **Perubahan aktif (MITM)** mengubah paket dalam perjalanan tanpa terdeteksi.
3. **Spoofing** memungkinkan host mana pun meniru identitas server atau klien.
4. **Paradoks distribusi kunci:** Dua pihak yang belum pernah bertemu tidak dapat menyepakati rahasia bersama melalui kabel publik hanya dengan menggunakan enkripsi simetris.

### Mengapa Pendekatan Naif Gagal
- **Keamanan melalui ketidakjelasan/sandi XOR khusus:** Rusak dalam hitungan milidetik melalui analisis frekuensi atau serangan teks biasa (XOR header HTTP yang dikenal dengan teks sandi segera memulihkan aliran kunci).
- **Enkripsi yang tidak diautentikasi (misalnya, AES-CBC tanpa MAC):** Rentan terhadap teks sandi yang dipilih dan **serangan oracle padding**—penyerang dapat membalik bit dalam teks sandi untuk mengubah teks biasa yang didekripsi atau memulihkan teks biasa byte demi byte dari respons kesalahan.
- **PRNG statis atau lemah (misalnya, `rand()` yang diunggulkan dengan `time(NULL)`):** Output yang dapat diprediksi memungkinkan penyerang melakukan brute force pada ruang seed dan memulihkan kunci sesi dan kunci pribadi.

---

## 2. Sejarah dan Terminologi

### Evolusi Sejarah
- **1976 (Diffie-Hellman, *Arah Baru dalam Kriptografi*):** Memecahkan masalah distribusi kunci melalui eksponen modular asimetris.
- **1977 (RSA):** Enkripsi kunci publik praktis pertama dan skema tanda tangan digital.
- **1997–2001 (AES / Rijndael, NIST FIPS 197):** Mengganti DES 56-bit yang sudah tua dengan cipher blok 128-bit yang mendukung kunci 128/192/256-bit.
- **2005–2015 (ECC & AEAD):** Kriptografi Kurva Elliptic (Curve25519/Ed25519) dan Enkripsi yang Diautentikasi dengan Data Terkait (AES-GCM, ChaCha20-Poly1305) menjadi standar modern wajib, menghilangkan padding oracle dan kunci RSA yang terlalu besar.

### Primitif Inti dan Landasan Keamanan

Daripada menghafal kosakata yang terisolasi, telusuri bagaimana primitif matematis bergabung menjadi jaminan keamanan yang tidak dapat ditembus:
- **Memanen Ketidakpastian (`Entropy` & `CSPRNG`)**: Kriptografi dimulai dengan kekacauan fisik. Kernel Linux memanen jitter waktu non-deterministik dari interupsi perangkat keras, penyimpangan jam CPU, TPM, dan instruksi perangkat keras (`RDRAND`) ke dalam kumpulan entropi. Ini menyemai Pembangkit Bilangan Acak Semu yang Aman Secara Kriptografis (`CSPRNG`, dikueri melalui `getrandom(2)`), menghasilkan kunci yang secara komputasi tidak dapat dibedakan dari keacakan matematis yang sebenarnya.
- **Perlindungan Terpadu (`AEAD`)**: Skema enkripsi historis yang memisahkan enkripsi dari autentikasi (seperti mode CBC dengan MAC terpisah) mengalami serangan padding-oracle yang menghancurkan. Rekayasa modern mewajibkan Authenticated Encryption with Associated Data (`AEAD`, misalnya, `AES-GCM` dan `ChaCha20-Poly1305`), memberikan kerahasiaan, integritas, dan verifikasi asal dalam satu primitif atomik tunggal.
- **Invarian Nonce (`Nonce` / `IV`)**: Nomor yang Digunakan Sekali (`Nonce`) atau Vektor Inisialisasi menjamin bahwa mengenkripsi pesan yang sama dua kali menghasilkan ciphertext yang sangat berbeda. **Kerentanan fatal**: Menggunakan kembali nonce dengan kunci yang sama di AES-GCM atau ChaCha20 benar-benar merusak keaslian, memungkinkan pemalsuan polinomial, dan membocorkan keystream XOR yang mendasarinya.
- **Jebakan Matematis Satu Arah (Fungsi Hash)**: Fungsi hash kriptografis (`SHA-256`, `BLAKE3`) menegakkan **Preimage Resistance** (mengingat digest $H(m)$, menemukan $m$ secara komputasi mustahil) dan **Collision Resistance** (menemukan dua pesan berbeda $m_1 \neq m_2$ yang menghasilkan $H(m_1) = H(m_2)$ tidak dapat dilakukan secara praktis).
- **Forward Secrecy Sementara (`PFS`)**: Kunci privat asimetris jangka panjang tidak boleh digunakan secara langsung untuk mengenkripsi data sesi. Protokol menegosiasikan kunci sesi sementara melalui Elliptic Curve Diffie-Hellman (`ECDHE`). Setelah sesi berakhir, kunci sementara dibuang dari RAM; lawan yang menangkap lalu lintas jaringan yang kemudian mencuri kunci privat server tidak dapat mendekripsi percakapan masa lalu secara retroaktif.
- **Peregangan dan Derivasi Kunci (`KDF`)**: Kata sandi mentah atau rahasia bersama matematis tidak memiliki entropi yang seragam. Key Derivation Functions (`HKDF`, dan `Argon2id` yang berat memori untuk kata sandi manusia) meregangkan dan meng-hash materi masukan menjadi subkunci yang seragam secara kriptografis dan terisolasi.

---

## 3. Dasar-dasar

### 3.1 Entropi dan CSPRNG
Kunci kriptografi hanya sekuat keacakan yang digunakan untuk menghasilkannya. CSPRNG mengambil sejumlah kecil bit dengan entropi tinggi (misalnya, 256 bit) dan mengembangkannya menjadi keluaran pseudorandom dengan panjang sembarang menggunakan fungsi pencampuran satu arah (ChaCha20 di kernel Linux modern). Karena fungsi pencampuran tidak dapat diubah, penyerang yang mengamati gigabyte output CSPRNG tidak dapat memprediksi byte yang lalu atau yang akan datang.

### 3.2 Kriptografi Simetris & Mode Blok
Algoritma simetris menggunakan **kunci rahasia yang sama** untuk enkripsi dan dekripsi (tingkat besarnya lebih cepat dibandingkan matematika asimetris, dan dipercepat perangkat keras melalui AES-NI):
- **ECB (Buku Kode Elektronik):** Mengenkripsi setiap blok 16-byte secara independen. **Rusak** — blok teks biasa yang identik menghasilkan blok teks tersandi yang identik, dan pola strukturalnya bocor (yang terkenal ditunjukkan oleh "penguin ECB").
- **CBC (Cipher Block Chaining):** Meng-XOR setiap blok teks biasa dengan blok teks sandi sebelumnya sebelum enkripsi. Memerlukan padding PKCS#7 dan Enkripsi-lalu-MAC yang terpisah; rentan terhadap serangan oracle padding jika kesalahan dekripsi membocorkan validitas padding.
- **CTR (Mode Penghitung):** Mengubah sandi blok menjadi sandi aliran dengan mengenkripsi `Nonce || Counter` dan meng-XOR-kan keystream yang dihasilkan dengan teks biasa. Tidak diperlukan bantalan dan dapat diparalelkan, namun **tidak memberikan integritas**—penyerang membalik bit $i$ dalam teks sandi dan membalik bit $i$ dalam teks biasa.
- **AES-GCM (Galois/Counter Mode, NIST SP 800-38D):** Menggabungkan AES-CTR dengan autentikasi polinomial GHASH melalui ciphertext dan Data Otentikasi Tambahan (AAD, seperti header paket), menghasilkan tag autentikasi 128-bit.
- **ChaCha20-Poly1305 (RFC 8439):** Sandi aliran ARX (Add-Rotate-XOR) (ChaCha20) + Wegman-Carter MAC (Poly1305). Berjalan dalam waktu yang sangat konstan dalam perangkat lunak tanpa memerlukan perangkat keras AES-NI, membuatnya kebal terhadap serangan pengaturan waktu cache pada CPU seluler/ARM/yang tertanam.

### 3.3 Fungsi Hash Kriptografi
Fungsi kompresi satu arah deterministik yang memetakan masukan arbitrer ke intisari dengan panjang tetap:
- **Rusak:** MD5 (128-bit), SHA-1 (160-bit) — ada serangan tabrakan praktis (misalnya, SHAttered); **jangan pernah** gunakan untuk tanda tangan atau sertifikat.
- **SHA-2 (FIPS 180-4):** SHA-256, SHA-384, SHA-512 (konstruksi Merkle-Damgård; ketahanan benturan 128–256 bit).
- **SHA-3 (FIPS 202):** Konstruksi spons keccak (SHA3-256, SHA3-512, SHAKE128/256) — cadangan yang independen secara struktural ke SHA-2.

### 3.4 MAC dan HMAC
**Kode Otentikasi Pesan (MAC)** membuktikan integritas dan keaslian menggunakan kunci rahasia bersama. `H(K || m)` yang naif gagal pada hash Merkle-Damgård (SHA-256) karena **serangan ekstensi panjang**: penyerang yang mengetahui `H(K || m)` dan `len(K || m)` dapat menghitung `H(K || m || padding || m')` tanpa mengetahui `K`. **HMAC (RFC 2104)** mencegah hal ini dengan menyarangkan dua hash pass dengan kunci empuk dalam dan luar:
$$\text{HMAC}(K, m) = H\big((K' \oplus \text{opad}) \,\|\, H((K' \oplus \text{ipad}) \,\|\, m)\big)$$

### 3.5 Kriptografi Asimetris, Pertukaran Kunci & Tanda Tangan
- **RSA (RFC 8017):** Mengandalkan kekerasan faktorisasi bilangan bulat ($n = p \cdot q$). Memerlukan kunci 2048–4096-bit; lambat; **selalu** memerlukan padding acak yang tepat (`OAEP` untuk enkripsi, `PSS` untuk tanda tangan).
- **Kriptografi Kurva Elliptik (ECC):** Mengandalkan Masalah Logaritma Diskrit Kurva Elliptik (ECDLP). Kunci ECC 256-bit memberikan keamanan ~128-bit (setara dengan RSA 3072-bit) dengan kunci yang jauh lebih kecil dan pengoperasian yang lebih cepat:
  - **NIST P-256 (`secp256r1`) / P-384 (`secp384r1`):** Didukung secara luas di lingkungan PKI/TLS perusahaan dan FIPS 140-3.
  - **Curve25519:** Desain kurva aman modern oleh Daniel J. Bernstein: **X25519** (RFC 7748) untuk pertukaran kunci ECDH, **Ed25519** (RFC 8032) untuk tanda tangan digital deterministik.
- **Diffie-Hellman (DH) / ECDHE:** Dua pihak bertukar nilai publik sementara ($aG, bG$) untuk mendapatkan rahasia bersama yang identik $abG$ tanpa pernah mengirimkannya. Dikombinasikan dengan tanda tangan digital (untuk mencegah MITM aktif) dan dibuang setelah sesi, **ECDHE** menjamin **Kerahasiaan Teruskan**.

---

## 4. Arsitektur

### Sistem Kripto Hibrid (Cara Kerja Protokol Nyata)
Kriptografi asimetris 100x–1000x lebih lambat dibandingkan AEAD simetris dan tidak dapat mengenkripsi aliran dengan panjang sembarang secara langsung. Sistem nyata (TLS 1.3, SSH, WireGuard, Age) menyusun keempat keluarga primitif ke dalam **pipa hybrid**:

```mermaid
flowchart LR
    A["Asymmetric Signature (Ed25519/RSA-PSS)\nAuthenticates Server Identity"] --> B["Ephemeral Key Exchange (ECDHE / X25519)\nEstablishes Shared Secret with Forward Secrecy"]
    B --> C["KDF (HKDF-SHA256)\nDerives Directional AEAD Keys + Nonces"]
    C --> D["Symmetric AEAD (AES-256-GCM / ChaCha20-Poly1305)\nEncrypts & Authenticates Bulk Data"]
```


1. **Otentikasi:** Server menandatangani transkrip jabat tangan dengan kunci pribadi jangka panjangnya (Ed25519/ECDSA/RSA).
2. **Perjanjian Utama:** Klien dan server melakukan **X25519/ECDHE** sementara untuk mendapatkan rahasia bersama yang baru.
3. **Ekspansi Kunci:** **HKDF (RFC 5869)** mengekstrak entropi dari rahasia bersama dan mengembangkannya menjadi kunci enkripsi dan nonce klien-ke-server dan server-ke-klien yang terpisah.
4. **Transportasi Massal:** Semua muatan aplikasi dienkripsi dan diautentikasi dengan **AES-GCM** atau **ChaCha20-Poly1305**.

---

## 5. Mekanisme Internal

### 5.1 Kernel Linux CSPRNG (`/dev/random`, `/dev/urandom`, `getrandom(2)`)
- **Linux Modern (5.6+):** `/dev/random` dan `/dev/urandom` dibaca dari kernel CSPRNG berbasis ChaCha20 yang **sama** yang diunggulkan oleh jitter interupsi, RNG perangkat keras (`RDRAND`/`RDSEED`), dan `jitterentropy`.
- **Mitos sejarah vs. kenyataan:** Secara historis `/dev/random` diblokir setiap kali "penaksir entropi" dikurangi menjadi nol, menyebabkan server hang saat boot/keygen TLS. Saat ini, `/dev/random` hanya memblokir hingga CSPRNG **awalnya diunggulkan** satu kali setelah boot (biasanya dalam hitungan milidetik), setelah itu tidak pernah diblokir.
- **`getrandom(2)` syscall:** Lebih disukai daripada membuka `/dev/urandom` karena tidak memerlukan deskriptor file (kebal terhadap serangan kelelahan FD atau jail chroot yang kehilangan `/dev/urandom`) dan memblokir dengan rapi hingga penyemaian kernel awal selesai (`GRND_RANDOM` adalah larangan operasi lama di kernel modern).

### 5.2 Eksekusi Waktu Konstan & Saluran Samping
Jika implementasi bercabang (`if (bit == 1)`) atau mengindeks memori (`table[secret_byte]`) berdasarkan bit kunci rahasia, penyerang berada di lokasi yang sama pada CPU yang sama (atau mengukur waktu respons jaringan) dapat menggunakan **CPU cache-timing** atau **execution time** untuk mengekstrak kunci pribadi. Primitif modern (X25519, Ed25519, ChaCha20-Poly1305, AES-NI) direkayasa untuk mengeksekusi urutan instruksi dan akses memori yang sama persis terlepas dari nilai bit rahasia.

---

## 6. Ketergantungan

| Ketergantungan | Alasan Diperlukan |
| :--- | :--- |
| **Kernel CSPRNG (`getrandom(2)`)** | Menyediakan benih yang tidak dapat diprediksi untuk kunci, nonce, dan skalar ECDHE fana. |
| **Perangkat Keras RNG / Jitter (`RDRAND`, `virtio-rng`, TPM)** | Mempercepat penyemaian CSPRNG boot awal di VM/kontainer yang tidak memiliki interupsi disk/keyboard fisik. |
| **Ekstensi CPU ISA (`AES-NI`, `CLMUL`, `AVX2`, `ARMv8 Crypto`)** | Menyediakan AES-GCM dan SHA-256 dengan akselerasi perangkat keras dan waktu konstan. |
| **Perpustakaan Kriptografi (`libcrypto` / OpenSSL, `libsodium`)** | Mengimplementasikan primitif waktu konstan yang diaudit; jangan pernah menggulung kripto khusus. |

---

## 7. Antarmuka Baris Perintah

### Referensi Cepat (Ringkasan 13 Dimensi)

#### `openssl` (Primitif: `genpkey`, `pkeyutl`, `dgst`, `rand`, `enc`, `speed`)
1. **Identitas biner:** `/usr/bin/openssl` — paket `openssl` (keluarga Debian/Ubuntu dan RHEL).
2. **Tujuan & masalah terpecahkan:** Mengekspos primitif `libcrypto` OpenSSL (hashing, HMAC, enkripsi simetris, pembuatan kunci, byte CSPRNG, benchmarking) dari shell.
3. **Tata bahasa sintaksis:** `openssl <command> [options] [args]`
4. **Opsi & pengubah:** `rand -hex 32`, `dgst -sha256 -hmac ...`, `genpkey -algorithm Ed25519`, `enc -aes-256-cbc -pbkdf2 -iter 100000 -salt`, `speed -evp aes-256-gcm`.
5. **Masukan:** File (`-in`), `stdin`, frasa sandi (`-pass`), status RNG kernel.
6. **Keluaran:** `stdout` (PEM/hex/biner); `stderr` untuk kesalahan.
7. **Efek samping:** Membuat file kunci/teks sandi; verifikasi `umask 077` sebelum menulis kunci pribadi.
8. **Izin:** Pengguna yang tidak memiliki hak istimewa; izin baca/tulis file berlaku.
9. **Status keluar:** `0` = berhasil; bukan nol = argumen buruk, kesalahan file, atau kegagalan dekripsi/verifikasi.
10. **Verifikasi:** `openssl pkey -in ed.key -text -noout` memeriksa parameter utama; `sha256sum` memeriksa silang intisari.
11. **Diagnosis kesalahan:** `bad decrypt` -> kata sandi salah, sandi salah, atau `-pbkdf2` hilang; `error setting digest` -> algoritma dinonaktifkan oleh kebijakan kripto sistem.
12. **Penemuan:** `man 1 openssl`, `openssl list -cipher-algorithms`, `openssl list -digest-algorithms`.
13. **Catatan distribusi/versi:** OpenSSL 3.x (Debian 12+, RHEL 9+) menggunakan **penyedia** (`default`, `fips`, `legacy`), memindahkan algoritme lama seperti MD5/RC4/BF ke penyedia `legacy`.

---

### Pedagogi Perintah Mendalam (Analisis 10 Bagian)

#### 7.1 `openssl genpkey` — Generator Kunci Pribadi Terpadu Modern

**A. Masalah & Motivasi**  
Secara historis, OpenSSL memiliki perintah terpisah dan tidak konsisten untuk setiap kriptosistem (`genrsa` untuk RSA, `ecparam -genkey` untuk ECC, `dsaparam` untuk DSA), dan `genrsa` menulis kunci dalam format PKCS#1 lama, bukan PKCS#8 standar. `openssl genpkey` menyediakan antarmuka tunggal tanpa algoritme yang menghasilkan kunci PEM PKCS#8 standar dan mendukung kurva modern seperti **Ed25519** dan **X25519** yang tidak dapat dihasilkan oleh alat lama.

**B. Identitas Perintah**  
`/usr/bin/openssl` (subperintah `genpkey`), bagian dari paket `openssl`.

**C. Tata Bahasa Sintaks**  

```
openssl genpkey -algorithm <alg> [-pkeyopt opt:val]... [-aes-256-cbc] [-out filename]
```


**D. Penjelasan Token demi Token**  
Pertimbangkan dua doa kanonik:

```bash
openssl genpkey -algorithm Ed25519 -out ed25519.key
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -aes-256-cbc -out ec.key
```

- `openssl genpkey`: Memanggil generator kunci pribadi generik.
- `-algorithm Ed25519`: Memilih algoritma tanda tangan kurva Edwards (RFC 8032). *Jika dihilangkan:* Gagal—`-algorithm` wajib dilakukan.
- `-algorithm EC`: Memilih kriptografi NIST/Kurva Elliptic standar, yang memerlukan parameter kurva.
- `-pkeyopt ec_paramgen_curve:P-256`: Melewati opsi pembuatan kunci khusus algoritme (`P-256` = `prime256v1`/`secp256r1`; atau `P-384`). *Jika dihilangkan dengan `-algorithm EC`:* Gagal dengan `missing parameters` karena `EC` tidak memiliki kurva default.
- `-aes-256-cbc`: Mengenkripsi kunci pribadi PKCS#8 yang dihasilkan pada disk menggunakan frasa sandi (diminta secara interaktif). *Jika dihilangkan:* Kunci pribadi ditulis tidak terenkripsi dalam PEM teks biasa (diperlukan untuk memulai ulang daemon tanpa pengawasan seperti Nginx, tetapi berbahaya untuk CA Root offline).
- `-out ed25519.key`: File tujuan. *Jika dihilangkan:* Mencetak kunci pribadi PEM langsung ke `stdout`.

**E. Analisis Keputusan Rekayasa**

1. **RSA vs. Ed25519 vs. ECDSA (P-256/P-384):**
   - **Ed25519:** Penandatanganan/verifikasi tercepat, kunci terkecil (pribadi/publik 32 byte), tanda tangan **deterministik** (tidak ada nonce acak per tanda tangan—menghilangkan bug kebocoran kunci pribadi nonce-reuse PS3/Sony ECDSA), waktu konstan. **Batasan:** Belum diterima secara universal oleh CA perusahaan lama atau profil FIPS 140-2/140-3.
   - **ECDSA (P-256 / P-384):** Keamanan 128-bit / 192-bit dengan kunci ringkas; didukung secara luas di browser, TLS 1.3, dan lingkungan FIPS. Membutuhkan CSPRNG yang kuat untuk setiap $k$ sementara tanda tangan.
   - **RSA (2048/3072/4096-bit):** Keygen dan penandatanganan lambat, kunci/sertifikat besar, namun kompatibilitas mundur universal dengan klien lama dan HSM. Ukuran minimum yang dapat diterima saat ini adalah **2048 bit** (3072 bit untuk paritas keamanan 128-bit).

2. **AES-GCM vs. ChaCha20-Poly1305 (AEAD Simetris):**
   - **AES-256-GCM:** Optimal pada server x86_64/ARM64 dengan instruksi perangkat keras `AES-NI` + `CLMUL` (10+ GB/dtk per inti, waktu konstan dalam silikon).
   - **ChaCha20-Poly1305:** Optimal pada perangkat *tanpa* akselerasi perangkat keras AES (ARMv7 lama, IoT, VM khusus perangkat lunak), mencapai throughput ~3x lebih tinggi daripada perangkat lunak AES namun tetap memiliki waktu yang konstan.

**F. Semantik Input/Output**  
- **Input:** Kernel CSPRNG (`getrandom(2)`), frasa sandi opsional melalui `stdin` atau `-pass`.
- **Keluaran:** PKCS#8 PEM (`-----BEGIN PRIVATE KEY-----` atau `-----BEGIN ENCRYPTED PRIVATE KEY-----`).
- **Permissions Trap:** `openssl genpkey` menggunakan `umask` shell Anda (seringkali `0022`, sehingga membuat file `0644` dapat dibaca oleh seluruh dunia!). Selalu jalankan `(umask 077; openssl genpkey ...)` atau `chmod 600` segera.

**G. Eksekusi & Pengamatan yang Dapat Direproduksi**  

```bash
$ (umask 077 && openssl genpkey -algorithm Ed25519 -out ed25519.key)
$ openssl pkey -in ed25519.key -text -noout
ED25519 Private-Key:
priv:
    4a:91:...:e2
pub:
    8c:1f:...:09
```


**H. Variasi & Contoh Kontra**  
- **RSA 3072-bit:** `openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:3072 -out rsa.key`
- **X25519 (penukaran kunci):** `openssl genpkey -algorithm X25519 -out x25519.key`
- **Contoh tandingan (tidak aman):** Meneruskan `-pass pass:MySecret123` di baris perintah—pengguna lokal mana pun yang menjalankan `ps aux` atau membaca `/proc/<pid>/cmdline` dapat mencuri frasa sandi Anda. Gunakan `-pass file:/root/pass.txt` atau prompt interaktif.

**SAYA. Verifikasi & Pemecahan Masalah**  
`openssl pkey -in <key> -check -noout` memverifikasi konsistensi kunci matematika. Jika `genpkey` gagal dengan `algorithm "Ed25519" not found`, periksa `openssl version` (harus 1.1.1+ atau 3.x) atau batasan penyedia FIPS.

**J. Penemuan & Transfer**  
`man 1 openssl-genpkey`, `openssl list -public-key-algorithms`.

---

## 8. Bahasa Konfigurasi (Kebijakan Kripto Sistem & Penyedia OpenSSL)

### 8.1 Konfigurasi Penyedia OpenSSL 3.x `openssl.cnf` (Karakter & Tingkat Semantik)
- **Parser:** `libcrypto` membaca `/etc/ssl/openssl.cnf` (Debian) atau `/etc/pki/tls/openssl.cnf` (RHEL) pada inisialisasi perpustakaan (atau jalur di `$OPENSSL_CONF`).
- **Aturan Leksikal Tingkat Karakter:**
  - `[section_name]`: Mendeklarasikan header bagian bergaya INI.
  - `key = value`: Menetapkan parameter di dalam bagian aktif.
  - `#`: Komentar di akhir baris.
  - `$ENV::VAR`: Memperluas variabel lingkungan.

```ini
# Top-level bootstrap directive read before any section
openssl_conf = openssl_init

[openssl_init]
providers = provider_sect

[provider_sect]
default = default_sect
# fips = fips_sect   # Uncomment when FIPS 140-3 module is installed and configured

[default_sect]
activate = 1
```


#### Penyelaman Mendalam Semantik: Cara Kerja Penyedia OpenSSL 3.x
- **`openssl_conf = openssl_init`:** Memberi tahu `libcrypto` bagian mana yang akan dijalankan secara otomatis ketika biner tertaut OpenSSL (`curl`, `nginx`, `sshd`, `openssl`) diinisialisasi.
- **`providers = provider_sect`:** Mengarahkan OpenSSL 3.x untuk memuat hanya penyedia yang terdaftar di `[provider_sect]`.
- **`activate = 1`:** Secara eksplisit mengaktifkan penyedia `default` (AES, ChaCha20, SHA-2, RSA, ECDSA, Ed25519). Jika Anda menghilangkan `default` atau menyetel `activate = 0`, semua algoritme standar akan hilang. Algoritme lama yang rusak (MD5, RC4, Blowfish, DES) dipindahkan dari `default` ke penyedia `legacy` sehingga aplikasi tidak dapat menegosiasikannya secara tidak sengaja kecuali administrator secara eksplisit mengaktifkan `[legacy_sect]`.

### 8.2 Kebijakan Kripto Seluruh Sistem Keluarga RHEL (`/etc/crypto-policies/`)
RHEL 8/9/Fedora memusatkan minimum kriptografi di OpenSSL, GnuTLS, NSS, dan OpenSSH di `/etc/crypto-policies/config`:
- **Level:** `DEFAULT` (TLS 1.2+, >= RSA 2048-bit, SHA-256+), `FUTURE` (simetris 256-bit / RSA+ 3072-bit / tanpa SHA-1 di mana pun), `LEGACY` (mengaktifkan kembali SHA-1/TLS 1.0/1.1 untuk peralatan lama), `FIPS`.
- **Alat:** `update-crypto-policies --show` / `sudo update-crypto-policies --set FUTURE` (membuat kembali konfigurasi backend pada `/etc/crypto-policies/back-ends/`).

---

## 9. Instalasi dan Implementasi

### Perbandingan Debian / Ubuntu vs. RHEL-Keluarga
| Aspek | Debian / Ubuntu | RHEL / Rocky / AlmaLinux |
| :--- | :--- | :--- |
| **Konfigurasi OpenSSL** | `/etc/ssl/openssl.cnf` | `/etc/pki/tls/openssl.cnf` |
| **Kebijakan Kripto Sistem** | Dikonfigurasi per aplikasi (`/etc/ssl/openssl.cnf` `MinProtocol`/`CipherString`) | `/etc/crypto-policies/` terpusat (`update-crypto-policies`) |
| **Daemon RNG Perangkat Keras** | `rng-tools-debian` (opsional pada kernel 5.6+) | `rngd` (opsional pada kernel 5.6+) |

### Memeriksa Entropi Kernel & Akselerasi CPU

```bash
cat /proc/sys/kernel/random/entropy_avail   # Reports 256 in modern 5.10+ kernels (full pool)
lscpu | grep -oE 'aes|pclmulqdq|rdrand|sha_ni'
openssl speed -evp aes-256-gcm chacha20-poly1305
```


---

## 10. Verifikasi

- **Kesehatan CSPRNG:** `openssl rand -hex 32` (mengembalikan 64 karakter hex = 256 bit acak).
- **Perjalanan Pulang Pergi Ed25519 Signature:**
  ``` pesta
  (umask 077 && openssl genpkey -algoritma Ed25519 -out sign.key)
  openssl pkey -in sign.key -pubout -out sign.pub
  printf "rilis-v1.0\n" > pesan.txt
  openssl pkeyutl -tanda -inkey tanda.kunci -rawin -in msg.txt -out msg.sig
  openssl pkeyutl -verifikasi -pubin -inkey sign.pub -rawin -in msg.txt -sigfile msg.sig
  # Diharapkan: Tanda Tangan Berhasil Diverifikasi (keluar 0)
  ```

---

## 11. Pemecahan masalah

### Metode Diagnostik 10 Langkah
1. Periksa versi OpenSSL dan penyedia aktif (`openssl version -a` dan `openssl list -providers`).
2. Periksa kebijakan kripto seluruh sistem (`update-crypto-policies --show` di RHEL).
3. Pastikan variabel lingkungan `OPENSSL_CONF` tidak menunjuk ke file konfigurasi yang basi/rusak.
4. Pastikan `/dev/urandom` dan `getrandom()` beroperasi (`cat /proc/sys/kernel/random/entropy_avail`).
5. Pada VM yang mengalami startup TLS/SSH boot lambat, verifikasi keberadaan perangkat `virtio-rng` (`/dev/hwrng`).
6. Verifikasi nama algoritma yang tepat (`openssl list -public-key-algorithms`).
7. Periksa izin file dan `umask` pada kunci pribadi (`ls -l *.key` — harus `0600`).
8. Untuk kegagalan verifikasi tanda tangan, konfirmasikan input byte demi byte yang tepat (perbedaan baris baru di akhir akan merusak hash).
9. Untuk kegagalan `openssl enc` di seluruh host, konfirmasikan pencocokan flag `-pbkdf2` dan `-iter`.
10. Periksa `strace -e getrandom` jika daemon hang menunggu entropi pada boot awal.

---

## 12. Keamanan

- **Zeroisasi & Izin Kunci:** Kunci pribadi harus `0600` yang dimiliki oleh pengguna layanan; jangan pernah meneruskan rahasia pada argumen CLI (`-pass pass:secret` terlihat di `ps aux` dan `/proc/<pid>/cmdline`).
- **Keunikan Nonce:** Menggunakan kembali pasangan `(key, nonce)` di AES-GCM atau ChaCha20-Poly1305 sepenuhnya merusak kerahasiaan (XOR teks biasa bocor) dan keaslian (kunci autentikasi GHASH/Poly1305 dipulihkan).
- **Penghentian Algoritma Lemah:** Larangan MD5, SHA-1, DES/3DES, RC4, mode ECB, dan RSA <2048 bit.
- **Pencirian Kata Sandi:** Jangan pernah menggunakan hash cepat (`SHA-256`) untuk kata sandi; gunakan KDF dengan memori keras (**Argon2id**, `scrypt`, atau `bcrypt`) yang tahan terhadap brute force GPU/ASIC.

---

## 13. Rekayasa Lanjutan

- **Transisi Kriptografi Pasca-Kuantum (PQC):** Algoritma Shor pada komputer kuantum yang toleran terhadap kesalahan di masa depan mematahkan RSA, ECDH, dan ECDSA. Industri menerapkan **pertukaran kunci hibrid** (`X25519MLKEM768` — menggabungkan X25519 klasik dengan NIST FIPS 203 ML-KEM) sehingga keamanan tetap terjaga jika *salah satu* primitif tetap tidak terganggu.
- **Modul Keamanan Perangkat Keras (HSM) & TPM 2.0:** Menjaga kunci pribadi jangka panjang tidak dapat diekspor di dalam perangkat keras (antarmuka `PKCS#11`), melakukan operasi penandatanganan di dalam silikon yang tahan terhadap kerusakan sehingga bahkan kompromi root pada OS host tidak dapat mengekstrak kunci pribadi mentah.

---

## 14. Laboratorium Praktek (Fault-Injected)

1. **Tujuan Pembelajaran:** Membandingkan sandi AEAD, melakukan penandatanganan/verifikasi Ed25519 dan derivasi kunci X25519, serta mendiagnosis kegagalan kriptografi.
2. **Pengetahuan yang Diperlukan:** Skrip shell, OpenSSL CLI, konsep hex/Base64.
3. **Lingkungan yang Diperlukan:** Semua host Linux dengan OpenSSL 3.x.
4. **Topologi:** Ruang kerja kriptografi lokal host tunggal (`~/crypto-lab/`).
5. **Rencana Pengalamatan & Penamaan:** N/A (artefak file lokal: `alice.key`, `bob.key`, `msg.txt`, `msg.sig`).
6. **Kondisi Awal:** Bersihkan direktori `mkdir -p ~/crypto-lab && cd ~/crypto-lab`.
7. **Tugas:**
   - Patokan `aes-256-gcm` vs `chacha20-poly1305` menggunakan `openssl speed -evp aes-256-gcm chacha20-poly1305`.
   - Hasilkan dua pasangan kunci X25519 (Alice dan Bob) dengan `openssl genpkey -algorithm X25519`, ekstrak kunci publik (`openssl pkey -pubout`), dan dapatkan rahasia bersama yang identik di kedua sisi melalui `openssl pkeyutl -derive -inkey alice.key -peerkey bob.pub` dan sebaliknya.
   - Hasilkan pasangan kunci Ed25519, tanda tangani `msg.txt`, dan verifikasi dengan `openssl pkeyutl -verify`.
8. **Perilaku yang Diharapkan:** Alice dan Bob memperoleh rahasia bersama 32-byte yang identik setiap byte (`cmp` keluar dari `0`); Verifikasi Ed25519 mencetak `Signature Verified Successfully`.
9. **Perintah Verifikasi:**
   - `diff <(openssl pkeyutl -derive -inkey alice.key -peerkey bob.pub | xxd) <(openssl pkeyutl -derive -inkey bob.key -peerkey alice.pub | xxd)` (beda kosong).
10. **Skenario Kegagalan (Injeksi Kesalahan):**
    - *Kesalahan A:* Tambahkan satu spasi ke `msg.txt` setelah penandatanganan dan jalankan kembali `openssl pkeyutl -verify`.
    - *Kesalahan B:* Mencoba menggunakan sandi RC4 lama (`openssl enc -rc4 -in msg.txt -out msg.rc4`) di bawah penyedia `default` OpenSSL 3 tanpa `-provider legacy`.
11. **Panduan Mengatasi Masalah Sistematis:**
    - Kesalahan A mengembalikan `Signature Verification Failure` (keluar `1`)—membuktikan perlindungan integritas menolak bahkan tamper 1 byte.
    - Kesalahan B gagal dengan `unsupported` / `Error setting cipher RC4`—periksa `openssl list -providers` untuk memastikan `legacy` tidak dimuat secara default.
12. **Pembersihan & Pemulihan:** `rm -rf ~/crypto-lab`.
13. **Eksperimen Lebih Lanjut:** Hitung tag HMAC-SHA256 dengan `openssl dgst -sha256 -hmac "k1"` dan uji apa yang terjadi jika Anda mengubah 1 bit kunci.

---

## 15. Penilaian

| Tingkat | Tugas Penilaian |
| :--- | :--- |
| **Level 1 (Ingat)** | Bandingkan AEAD simetris, fungsi hash kriptografi, HMAC, dan tanda tangan asimetris berdasarkan tujuan dan persyaratan utama. |
| **Level 2 (Pemahaman)** | Jelaskan mengapa AES-GCM gagal total saat digunakan kembali, dan mengapa HMAC mencegah serangan ekstensi panjang. |
| **Tingkat 3 (Aplikasi)** | Hasilkan pasangan kunci Ed25519 dengan `openssl genpkey`, tanda tangani file, dan verifikasi tanda tangan menggunakan `openssl pkeyutl`. |
| **Level 4 (Analisis)** | Jelaskan bagaimana `ECDHE` mencapai Kerahasiaan Teruskan dan mengapa pengangkutan kunci RSA statis di TLS 1.2 tidak. |
| **Level 5 (Sintesis)** | Rancang skema manajemen kunci hibrid yang menggabungkan penyegelan TPM 2.0, pemisahan kunci HKDF, dan AES-256-GCM dengan rotasi nonce yang aman. |

---

## 16. Referensi

- NIST **FIPS 197**: *Standar Enkripsi Lanjutan (AES)*, 2001.
- NIST **SP 800-38D**: *Rekomendasi Mode Operasi Block Cipher: Galois/Counter Mode (GCM)*, 2007.
- Nir, Y., & Langley, A., **RFC 8439**: *ChaCha20 dan Poly1305 untuk Protokol IETF*, IETF, 2018.
- NIST **FIPS 180-4** (*Standar Hash Aman*) & **FIPS 202** (*Standar SHA-3*).
- Krawczyk, H., dkk., **RFC 2104**: *HMAC: Keyed-Hashing untuk Otentikasi Pesan*, IETF, 1997.
- Krawczyk, H., & Eronen, P., **RFC 5869**: *Fungsi Derivasi Kunci Ekstrak-dan-Perluasan (HKDF) berbasis HMAC*, IETF, 2010.
- Langley, A., dkk., **RFC 7748**: *Kurva Elips untuk Keamanan (X25519/X448)*, IETF, 2016.
- Josefsson, S., & Liusvaara, I., **RFC 8032**: *Algoritma Tanda Tangan Digital Edwards-Curve (EdDSA)*, IETF, 2017.
- Halaman manual Linux: `random(4)`, `urandom(4)`, `getrandom(2)`, `openssl(1)`, `openssl-genpkey(1)`.
