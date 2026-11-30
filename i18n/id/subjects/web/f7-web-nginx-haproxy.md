---
i18n:
  source: subjects/web/f7-web-nginx-haproxy.md
  source_hash: 101408b5c37a
  status: translated
---

# F7: Infrastruktur Web, Protokol HTTP, Nginx, dan HAProxy

> **Domain**: F — Identitas, Email, dan Infrastruktur Web  
> **Modul**: F7  
> **Status**: Selesai  
> **Prasyarat**: A1 (Arsitektur & Kernel Linux), B1 (TCP/IP & Perutean), B2 (DNS & Resolusi Nama), D1 (TLS/PKI & Kriptografi)

---

## 1. Pendahuluan dan Definisi Masalah

### 1.1 Apa itu Infrastruktur Web?
Infrastruktur web modern adalah lapisan edge dan transport—terdiri dari tumpukan protokol HTTP, proksi terbalik, server aset statis, dan penyeimbang beban Lapisan 4/Layer 7—yang berada di antara klien Internet yang tidak tepercaya dan runtime aplikasi backend (PHP-FPM, Gunicorn, Node.js, Go, JVM).

### 1.2 Masalah Terpecahkan
Mengekspos runtime aplikasi secara langsung ke Internet publik gagal dalam model lalu lintas dan ancaman dunia nyata karena empat alasan:
1. **Konkurensi & Masalah C10K**: Server aplikasi proses atau thread per koneksi menghabiskan anggaran RAM dan penjadwal kernel ketika ribuan klien seluler membuka koneksi yang lambat atau tidak aktif. Proksi berbasis peristiwa (**Nginx**, **HAProxy**) menyerap klien lambat di dalam loop peristiwa `epoll(7)` proses tunggal dan memberi umpan pada kumpulan backend melalui koneksi lokal yang cepat dan persisten.
2. **Penghentian TLS & Siklus Hidup Sertifikat**: Memusatkan jabat tangan TLS 1.2/1.3, ALPN (`h2`/`http/1.1`), stapel OCSP, dan pembaruan sertifikat ACME di edge menghilangkan duplikat material kunci dan mengeluarkan kripto asimetris dari server aplikasi.
3. **Ketersediaan Tinggi & Penskalaan Horizontal**: Server aplikasi tunggal—atau penyeimbang beban tunggal—adalah satu titik kegagalan. Penyeimbang beban mendistribusikan permintaan ke seluruh backend yang sehat menggunakan health check aktif dan memasangkannya dengan **VRRP (Keepalived)** untuk menghilangkan satu titik kegagalan di tingkat edge.
4. **Pembentukan Keamanan & Lalu Lintas**: Proksi terbalik menerapkan batas kecepatan, menormalkan pembingkaian HTTP (mencegah penyelundupan permintaan), menghapus header palsu, dan memblokir klien yang melakukan pelanggaran sebelum permintaan mencapai kode aplikasi.

---

## 2. Sejarah dan Terminologi

### 2.1 Evolusi
- **1991–1999**: HTTP/0.9 → HTTP/1.0 (RFC 1945) → **HTTP/1.1** (RFC 2616, kemudian RFC 7230–7235, sekarang **RFC 9110 / 9112**). Memperkenalkan header `Host` wajib (mengaktifkan hosting virtual berbasis nama), koneksi `Keep-Alive` yang persisten, dan pengkodean transfer terpotong.
- **2004**: Igor Sysoev merilis **Nginx** untuk menyelesaikan masalah **C10K** (10.000+ koneksi bersamaan) yang dihadapi oleh Apache `prefork`/`worker` berbasis proses/thread.
- **2000–Sekarang**: Willy Tarreau membuat **HAProxy** untuk penyeimbangan beban L4/L7 dengan latensi sangat rendah, tabel stick, dan pemuatan ulang tanpa waktu henti tanpa hit.
- **2015**: **HTTP/2** (RFC 7540 → **RFC 9113**) menggantikan pembingkaian ASCII teks biasa dengan aliran multipleks biner melalui koneksi TCP tunggal dan kompresi header **HPACK**.
- **2022**: **HTTP/3** (**RFC 9114**) menggantikan TCP dengan **QUIC** (**RFC 9000**) melalui UDP/443, menghilangkan pemblokiran head-of-line tingkat TCP.

### 2.2 Arsitektur Edge dan Proksi
Infrastruktur edge beroperasi pada perbatasan tempat lalu lintas jaringan eksternal yang tidak tepercaya bertransisi menuju kluster aplikasi internal yang terorkestrasikan:
- **Reverse Proxy**: Perantara sisi server yang mengakhiri koneksi klien eksternal, melindungi topologi jaringan internal, menormalkan pembingkaian HTTP, dan meneruskan permintaan yang tervalidasi ke backend upstream internal.
- **Penyeimbangan Beban Layer 4 vs. Layer 7**: Penyeimbangan beban **L4** beroperasi secara ketat pada batas transport (TCP/UDP), meneruskan paket berdasarkan alamat IP dan port tanpa menghentikan TLS atau mem-parsing payload HTTP. Penyeimbangan beban **L7** menghentikan TCP dan TLS, mendekripsi aliran permintaan, memeriksa header HTTP, cookie, dan URI, serta membuat keputusan perutean terperinci sebelum memproksikannya ke upstream.
- **Server Name Indication (`SNI`)**: Ekstensi TLS (`RFC 6066`) tempat klien menyertakan nama host target yang diminta di dalam pesan `ClientHello` yang tidak terenkripsi. Hal ini memungkinkan satu soket IP:443 memilih sertifikat X.509 yang sesuai sebelum jabat tangan TLS selesai.
- **Application-Layer Protocol Negotiation (`ALPN`)**: Ekstensi TLS (`RFC 7301`) yang memungkinkan klien dan server menegosiasikan protokol aplikasi (seperti `h2` untuk HTTP/2 atau `http/1.1`) selama jabat tangan TLS tanpa memerlukan perjalanan bolak-balik (round trip) jaringan tambahan.
- **Head-of-Line (`HoL`) Blocking**: Penundaan throughput di mana satu paket yang tertunda atau permintaan yang terhalang menahan transaksi independen berikutnya yang berbagi antrean FIFO atau aliran TCP tunggal yang sama.
- **Virtual Router Redundancy Protocol (`VRRP`)**: Protokol pemilihan (`RFC 5798`) yang diimplementasikan oleh daemon seperti `keepalived`, memungkinkan node load balancer aktif dan cadangan berbagi Virtual IP (`VIP`) mengambang dengan failover milidetik.

---

## 3. Dasar-dasar

### 3.1 HTTP/1.1 vs. HTTP/2 vs. HTTP/3
| Fitur | HTTP/1.1 (RFC 9112) | HTTP/2 (RFC 9113) | HTTP/3 (RFC 9114) |
| :--- | :--- | :--- | :--- |
| Transportasi | TCP (pelabuhan 80/443) | TCP + TLS (pelabuhan 443, ALPN `h2`) | **QUIC melalui UDP** (port 443, `Alt-Svc`) |
| Format Kawat | Baris ASCII teks biasa | Bingkai biner & aliran multipleks | Bingkai terenkripsi QUIC & aliran independen |
| Kompresi Tajuk | Tidak ada (header verbose berulang) | **HPACK** | **QPACK** |
| Pemblokiran HoL | Aplikasi + TCP HoL (1 permintaan sekaligus per koneksi) | Aplikasi HoL terpecahkan; **TCP HoL tetap ada** (1 paket TCP yang hilang menghentikan semua streaming) | **Keduanya terselesaikan** (kehilangan paket hanya menghentikan aliran yang terpengaruh) |
| Pengaturan Koneksi | TCP (1 RTT) + TLS (1–2 RTT) | TCP + TLS 1.3 (2 RTT) | QUIC + TLS 1.3 terintegrasi (**1 RTT / 0-RTT**) |

### 3.2 Metode HTTP, Kode Status, Header, dan Cookie
- **Metode (RFC 9110)**:
  - **Aman & Idempoten**: `GET`, `HEAD`, `OPTIONS`, `TRACE` (tidak boleh mengubah status server).
  - **Idempoten (tidak aman)**: `PUT`, `DELETE` (mengulang permintaan menghasilkan keadaan akhir yang sama).
  - **Non-idempoten**: `POST`, `PATCH`, `CONNECT`.
- **Kode Status Utama**:
  - `200 OK`, `201 Created`, `204 No Content`, `206 Partial Content`.
  - `301 Moved Permanently` (dapat disimpan dalam cache; klien dapat menulis ulang `POST`→`GET`), `302 Found`, `304 Not Modified`, `307 Temporary Redirect` / `308 Permanent Redirect` (pertahankan metode HTTP dengan ketat).
  - `400 Bad Request`, `401 Unauthorized` (autentikasi hilang/tidak valid), `403 Forbidden` (diautentikasi tetapi ditolak), `404 Not Found`, `413 Content Too Large`, `429 Too Many Requests`.
  - `500 Internal Server Error`, `502 Bad Gateway` (soket upstream tertutup atau mengembalikan respons yang tidak valid), `503 Service Unavailable` (tidak ada backend yang sehat), `504 Gateway Timeout` (upstream tidak merespons sebelum batas waktu habis).
- **Proksi Penting & Header Keamanan**:
  - `Host`: Wajib di HTTP/1.1; memilih host virtual.
  - `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Real-IP`, `Forwarded` (RFC 7239): Pertahankan IP klien dan skema asli (`https`) di belakang proxy.
  - `Cache-Control`, `ETag`, `Vary`: Mengontrol cache perantara dan browser.
  -`Strict-Transport-Security` (HSTS, RFC 6797), `Content-Security-Policy`, `X-Content-Type-Options: nosniff`.
- **Cookie & Sesi (RFC 6265)**:
  - `Set-Cookie: sid=...; Path=/; HttpOnly; Secure; SameSite=Lax`: `HttpOnly` memblokir akses JavaScript `document.cookie` (mitigasi XSS); `Secure` membatasi transmisi ke HTTPS; `SameSite=Lax|Strict` memitigasi CSRF.
  - **Session Architecture**: Lebih memilih menyimpan sesi dalam kluster **Redis** bersama atau token bertanda tangan tanpa kewarganegaraan sehingga backend mana pun dapat melayani permintaan apa pun; cadangan tabel stick HAProxy untuk aplikasi stateful lama.

---

## 4. Arsitektur

### 4.1 Arsitektur Tepi Web Ketersediaan Tinggi

```mermaid
flowchart TB
    Clients["Clients<br/>(HTTP/1.1, HTTP/2, HTTP/3)"]
    VIP["Floating VIP (Keepalived VRRP)<br/>10.10.20.100"]
    HAP1["HAProxy Active<br/>(TLS Term + LB + Stick Tables)"]
    HAP2["HAProxy Backup<br/>(Standby VRRP)"]
    NGX1["Nginx Web/App Tier 1<br/>(Static + Cache + FastCGI)"]
    NGX2["Nginx Web/App Tier 2<br/>(Static + Cache + FastCGI)"]
    FPM["PHP-FPM / App Runtimes"]

    Clients -->|"443/TCP & 443/UDP"| VIP
    VIP --- HAP1
    VIP -.- HAP2
    HAP1 -->|"HTTP/1.1 + X-Forwarded-For"| NGX1
    HAP1 -->|"HTTP/1.1 + X-Forwarded-For"| NGX2
    NGX1 -->|"FastCGI / Unix Socket"| FPM
    NGX2 -->|"FastCGI / Unix Socket"| FPM
```


### 4.2 Arsitektur Proses Nginx
- **Proses Master** (`root`): Membaca `nginx.conf`, mengikat port istimewa (`80`, `443`), mengelola siklus hidup pekerja, dan menangani pemuatan ulang konfigurasi tanpa waktu henti (`HUP`) dan peningkatan biner (`USR2`/`WINCH`).
- **Proses Pekerja** (`www-data` atau `nginx`): Loop peristiwa asinkron beralur tunggal, non-pemblokiran menggunakan `epoll(7)` di Linux. Setiap pekerja menangani ribuan koneksi bersamaan (`worker_connections`) tanpa memunculkan thread per permintaan.
- **Cache Manager / Loader**: Helper memproses pengelolaan penggusuran cache disk (`proxy_cache_path`).

### 4.3 Arsitektur Proses HAProxy
- **Model Berbasis Peristiwa Multi-Threaded Master-Worker** (HAProxy 2.x/3.x): Memunculkan proses pekerja dengan thread `nbthread` (disetel otomatis ke inti CPU), masing-masing menjalankan loop `epoll` dengan tabel stick bersama.
- **Muat Ulang Tanpa Waktu Henti**: Pemuatan ulang `systemd` melewati deskriptor file yang mendengarkan melintasi batas master-pekerja (`expose-fd listeners` / `-x`) sehingga tidak ada paket `SYN` yang dibuang selama pemuatan ulang konfigurasi.

---

## 5. Mekanisme Internal

### 5.1 Interaksi Kernel & Kinerja Primitif
- **`epoll(7)`**: $O(1)$ Pemberitahuan kesiapan I/O menghindari pemindaian deskriptor file $O(N)$ `select`/`poll`.
- **`sendfile(2)`**: Transfer kernel tanpa salinan dari cache halaman langsung ke buffer soket—melewati salinan ruang pengguna `read()`/`write()` untuk file statis.
- **`tcp_nopush` (`TCP_CORK`) & `tcp_nodelay`**: Menggabungkan header respons HTTP dengan bingkai data pertama, lalu menonaktifkan algoritme Nagle untuk streaming latensi rendah.
- **`SO_REUSEPORT`**: Memungkinkan beberapa soket/utas pekerja untuk mengikat IP:port yang sama sehingga kernel Linux mendistribusikan panggilan masuk `accept()` tanpa pertentangan kunci.

### 5.2 Prioritas Pencocokan Nginx `location`
Mengingat URI yang dinormalisasi (misalnya, `/app/index.php`), Nginx mengevaluasi blok `location` dalam **empat fase ketat**—bukan urutan file dari atas ke bawah:
1. **`location = /exact`**: Pencocokan string yang tepat → **segera berhenti** dan menggunakan blok ini.
2. **`location ^~ /prefix`**: Awalan yang paling cocok dengan `^~` → **menghentikan pencarian regex** dan menggunakan blok ini.
3. **`location ~ regex` / `location ~* regex`**: Regex peka huruf besar-kecil (`~`) / tidak peka (`~*`) dievaluasi **dalam urutan file konfigurasi** → **regex pencocokan pertama menang**.
4. **`location /prefix`**: Pencocokan awalan standar terpanjang (diingat dari langkah 2, hanya digunakan jika tidak ada regex yang cocok).

### 5.3 Pemeriksaan Kesehatan HAProxy, Algoritma LB, dan Tabel Stick
- **Algoritma LB**: `roundrobin` (bobot dinamis), `leastconn` (terbaik untuk permintaan jangka panjang/variabel), `source` (hash IP), `uri` (afinitas cache).
- **Pemeriksaan Kesehatan Aktif**: `option httpchk GET /healthz` dengan `inter 3s fall 3 rise 2` secara otomatis menghapus backend yang gagal dari rotasi setelah 3 kegagalan berturut-turut (9 detik) dan memulihkannya setelah 2 kali berturut-turut.
- **Stick Tables**: Tabel hash berukuran tetap dalam memori (`stick-table type ip size 100k expire 30s store http_req_rate(10s)`) mendukung persistensi sesi dan pembatasan laju L7/mitigasi DDoS di seluruh thread.

---

## 6. Ketergantungan

| Ketergantungan | Tujuan | Dampak Kegagalan |
| :--- | :--- | :--- |
| **Kernel Linux (`epoll`, `sendfile`, `ip_nonlocal_bind`)** | I/O acara, penayangan statis tanpa penyalinan, pengikatan VIP VRRP | Throughput menurun atau kegagalan pengikatan VIP Keepalived |
| **OpenSSL (1.1.1 / 3.x)** | TLS 1.2/1.3, ALPN, kripto QUIC | Pendengar HTTPS/HTTP/3 gagal memulai |
| **Waktu Proses Hulu (PHP-FPM, Gunicorn, Node)** | Eksekusi konten dinamis | `502 Bad Gateway` / `504 Gateway Timeout` |
| **Tetap hidup** | VRRP manajemen VIP aktif/cadangan | Satu titik kegagalan pada penyeimbang beban |
| **DNS & NTP** | Penemuan layanan hulu, validitas OCSP/TLS | IP upstream basi atau kesalahan sertifikat TLS |

---

## 7. Antarmuka Baris Perintah

### 7.1 `nginx`

#### Referensi Cepat (Ringkasan 13 Dimensi)
1. **Identitas biner**: `/usr/sbin/nginx`; paket `nginx` (`nginx-core`/`nginx-full` di Debian).
2. **Tujuan**: Memulai, memvalidasi, memuat ulang, dan memeriksa daemon HTTP/reverse-proxy Nginx.
3. **Tata bahasa sintaksis**: `nginx [-t | -T | -s signal | -c file | -V]`
4. **Opsi utama**: `-t` (sintaks pengujian/perm), `-T` (pengujian + dump konfigurasi efektif penuh), `-s <stop|quit|reload|reopen>`, `-V` (versi + modul terkompilasi).
5. **Input**: `/etc/nginx/nginx.conf` (dan cuplikan `include`d).
6. **Output**: Hasil validasi `stdout`/`stderr`; `-T` mencetak konfigurasi efektif penuh.
7. **Efek samping**: `-t`/`-T` bersifat hanya-baca; `-s reload` melahirkan pekerja baru dan dengan baik menguras pekerja lama.
8. **Izin**: `root` diperlukan untuk mengikat port `< 1024` dan menjalankan `-t` saat membaca kunci TLS `0600`.
9. **Status keluar**: `0` = valid/berhasil; `1` = sintaksis, izin, atau kegagalan pengikatan.
10. **Verifikasi**: `nginx -t && systemctl reload nginx`, `curl -I https://...`.
11. **Diagnosis kesalahan**: `bind() failed (98: Address already in use)` → konflik port; `unknown directive` → modul hilang atau `;` hilang.
12. **Penemuan**: `man 8 nginx`, `nginx -h`, `nginx -V`.
13. **Catatan distribusi**: Debian menggunakan `/etc/nginx/sites-available/` + `sites-enabled/` dan pengguna `www-data`; RHEL menggunakan `/etc/nginx/conf.d/` dan pengguna `nginx`.

#### Pedagogi Perintah Penuh (A–J)

**SEBUAH. Masalah & Motivasi**  
Memuat ulang Nginx dengan `nginx.conf` yang rusak atau kunci TLS yang tidak dapat dibaca bisa gagal secara diam-diam jika Anda tidak mengujinya terlebih dahulu, atau membuat Anda menebak-nebak cuplikan `include`d mana yang sebenarnya memiliki `server_name`. `nginx -t` dan `nginx -T` menjalankan parser konfigurasi nyata Nginx sebelum menyentuh pekerja langsung.

**B. Identitas Perintah**  
`/usr/sbin/nginx` (paket `nginx`).

**C. Tata Bahasa Sintaks**

```text
nginx [-t | -T | -V | -s stop|quit|reload|reopen | -c conf_file]
```


**D. Penjelasan Token demi Token**

```bash
sudo nginx -T | grep -E '(# configuration file|server_name|location )'
```

- `sudo`: Diperlukan agar `nginx` dapat membaca kunci pribadi `0600` TLS selama validasi.
- `nginx -T`: Menguji sintaks konfigurasi **dan** membuang seluruh konfigurasi yang diratakan (setiap file `include`d) ke `stdout` dengan header `# configuration file /path:...`.
- `grep -E ...`: Mengaudit setiap `server_name` dan `location` yang aktif di semua file yang disertakan dalam satu pass.

**E. Analisis Keputusan Rekayasa**
- **`systemctl reload nginx` vs. `nginx -s quit` vs. `systemctl restart nginx`**: Jangan pernah `restart` Nginx dalam produksi—ini akan menghentikan semua koneksi TCP/HTTP yang aktif. Selalu jalankan `sudo nginx -t && sudo systemctl reload nginx` (mengirimkan `SIGHUP` ke master, yang memulai pekerja baru dan dengan baik menguras pekerja lama).

**F. Semantik Input/Output**
- `-t` menulis `syntax is ok` dan `test is successful` ke `stderr` dan keluar dari `0`, atau keluar dari `1` dengan file yang tepat dan nomor baris kesalahan.

**G. Eksekusi & Pengamatan yang Dapat Direproduksi**

```bash
$ sudo nginx -t
nginx: the configuration file /etc/nginx/nginx.conf syntax is ok
nginx: configuration file /etc/nginx/nginx.conf test is successful
```


**H. Variasi & Contoh Kontra**
- **Periksa modul yang dikompilasi (mis., HTTP/3, realip)**: `nginx -V 2>&1 | tr ' ' '\n' | grep -E 'v3|realip|ssl'`.
- **Contoh tandingan**: Menjalankan `nginx -t` sebagai pengguna yang tidak memiliki hak istimewa gagal di `open() "/etc/letsencrypt/.../privkey.pem" failed (13: Permission denied)` meskipun sintaksisnya valid.

**SAYA. Verifikasi & Pemecahan Masalah**
- Jika `nginx -t` lolos tetapi `reload` tidak menerapkan perubahan Anda, periksa `nginx -T` untuk melihat apakah blok `server` sebelumnya atau symlink `sites-enabled` membayangi `server_name` Anda.

**J. Penemuan & Transfer**
`man 8 nginx`, `nginx -V`.

---

### 7.2 `haproxy`

#### Referensi Cepat (Ringkasan 13 Dimensi)
1. **Identitas biner**: `/usr/sbin/haproxy`; paket `haproxy`.
2. **Tujuan**: Menjalankan penyeimbang beban HAProxy L4/L7 dan memvalidasi `haproxy.cfg`.
3. **Tata bahasa sintaksis**: `haproxy [-f cfgfile] [-c] [-V] [-vv] [-W]`
4. **Opsi utama**: `-c -f /etc/haproxy/haproxy.cfg` (validasi), `-V` (verbose), `-vv` (info build/OpenSSL), `-W` (mode master-pekerja).
5. **Masukan**: `/etc/haproxy/haproxy.cfg` (atau `-f /etc/haproxy/conf.d`).
6. **Keluaran**: Diagnostik `stdout`/`stderr` `[WARNING]` dan `[ALERT]`.
7. **Efek samping**: `-c` hanya bersifat baca-saja.
8. **Izin**: `root` diperlukan untuk port istimewa dan paket TLS PEM; turun ke `user haproxy` di `global`.
9. **Status keluar**: `0` = valid; `1` = `[ALERT]` kesalahan fatal.
10. **Verifikasi**: `haproxy -c -f /etc/haproxy/haproxy.cfg`, Runtime API (`echo "show stat" | socat stdio /run/haproxy/admin.sock`).
11. **Diagnosis kesalahan**: `could not resolve address` → Kegagalan DNS saat startup; `cannot bind socket` → VRRP VIP bukan lokal (`ip_nonlocal_bind = 1`).
12. **Penemuan**: `man 1 haproxy`, `/usr/share/doc/haproxy/`.
13. **Catatan distribusi**: Keduanya menggunakan `/etc/haproxy/haproxy.cfg`; RHEL SELinux sering kali memerlukan `setsebool -P haproxy_connect_any 1` untuk port backend non-standar.

#### Pedagogi Perintah Penuh (A–J)

**SEBUAH. Masalah & Motivasi**  
HAProxy menerapkan validasi semantik yang ketat (nama backend tidak diketahui, kata kunci ACL tidak valid, batas waktu hilang, bundel PEM tidak dapat dibaca). Pengujian dengan `haproxy -c` menangkap kesalahan `[ALERT]` sebelum `systemd` mencoba memuat ulang.

**B. Identitas Perintah**  
`/usr/sbin/haproxy` (paket `haproxy`).

**C. Tata Bahasa Sintaks**

```text
haproxy -c [-V] -f /etc/haproxy/haproxy.cfg
```


**D. Penjelasan Token demi Token**

```bash
sudo haproxy -c -V -f /etc/haproxy/haproxy.cfg
```

- `sudo`: Diperlukan untuk membaca file TLS PEM di `/etc/haproxy/certs/`.
- `-c`: Mode check-only (mengurai konfigurasi dan keluar tanpa mengikat soket atau forking).
- `-V`: Mode verbose (mencetak `Configuration file is valid` jika berhasil).
- `-f /etc/haproxy/haproxy.cfg`: File konfigurasi target (dapat diteruskan beberapa kali atau diarahkan ke direktori).

**E. Analisis Keputusan Rekayasa: Penghentian TLS di HAProxy vs. TLS Passthrough ke Backend**
| Model | Cara Kerja | Kelebihan | Kontra | Kapan Memilih |
| :--- | :--- | :--- | :--- | :--- |
| **Penghentian TLS di HAProxy** (`mode http`, `bind :443 ssl crt ...`) | HAProxy menghentikan TLS, memeriksa/merutekan HTTP (L7), memasukkan `X-Forwarded-For`, dan meneruskan HTTP (atau HTTPS yang dienkripsi ulang) ke backend | Mengaktifkan perutean L7, pembatasan kecepatan, tabel stick, sanitasi WAF/header, HTTP/2 ALPN, dan manajemen sertifikat terpusat | HAProxy melihat teks biasa di memori; memerlukan kepercayaan pada LAN internal (atau mengenkripsi ulang ke backend) | **Default untuk 95% arsitektur web** |
| **Lewati TLS** (`mode tcp`, `tcp-request inspect-delay`, `req.ssl_sni`) | HAProxy meneruskan byte TCP terenkripsi yang tidak tersentuh berdasarkan SNI ke backend | Enkripsi ujung-ke-ujung yang sebenarnya (tidak ada teks biasa di LB); backend menangani sertifikat mTLS klien secara langsung | **Tidak ada inspeksi L7**, tidak ada `X-Forwarded-For` (kecuali protokol PROXY `send-proxy` diaktifkan), tidak ada batasan kecepatan HTTP | Kepatuhan yang ketat (mTLS/PCI) di mana backend harus menghentikan TLS |

**F. Semantik Input/Output**
- Garis `[WARNING]` tidak fatal (keluar dari `0`); Garis `[ALERT]` berakibat fatal (keluar dari `1`).

**G. Eksekusi & Pengamatan yang Dapat Direproduksi**

```bash
$ sudo haproxy -c -V -f /etc/haproxy/haproxy.cfg
Configuration file is valid
```


**H. Variasi & Contoh Kontra**
- **Periksa dukungan OpenSSL & QUIC**: `haproxy -vv | grep -E 'HAProxy version|OpenSSL|USE_QUIC'`.
- **Contoh tandingan**: `timeout connect`/`timeout client`/`timeout server` yang hilang di `defaults` memicu `[WARNING]` dan dapat menyebabkan soket idle yang digantung membuang `maxconn`.

**SAYA. Verifikasi & Pemecahan Masalah**
- Kueri kesehatan backend langsung melalui Runtime API: `echo "show stat" | sudo socat stdio /run/haproxy/admin.sock | cut -d, -f1,2,18`.

**J. Penemuan & Transfer**
`man 1 haproxy`, `man 5 haproxy` (atau `docs.haproxy.org` online).

---

### 7.3 `curl`

#### Referensi Cepat (Ringkasan 13 Dimensi)
1. **Identitas biner**: `/usr/bin/curl`; paket `curl`.
2. **Tujuan**: CLI HTTP/1.1, HTTP/2, HTTP/3, dan klien transfer/diagnostik TLS.
3. **Tata bahasa sintaksis**: `curl [options] <URL>`
4. **Opsi utama**: `-I` (HEAD), `-i` (termasuk header), `-v` (verbose TLS/HTTP trace), `-H "Key: Val"` (header), `-k` (lewati verifikasi TLS), `--resolve host:port:ip`, `--http2`, `--http3`, `-sS` (diam + tampilkan kesalahan).
5. **Masukan**: Bendera CLI, `-d`/`--data`, `-T` (unggah), `~/.curlrc`.
6. **Output**: Isi respons pada `stdout`; Jejak protokol `-v` di `stderr`.
7. **Efek samping**: Tergantung pada metode HTTP (`GET` hanya baca; `POST`/`PUT`/`DELETE` bermutasi).
8. **Izin**: Pengguna yang tidak memiliki hak istimewa.
9. **Status keluar**: `0` = transfer berhasil (bahkan pada HTTP `404`/`500` kecuali `-f`/`--fail` disetel!); `6` = DNS, `7` = Koneksi TCP ditolak, `28` = batas waktu, `60` = kesalahan sertifikat TLS.
10. **Verifikasi**: `curl -fsS -o /dev/null -w "%{http_code} %{time_total}\n" https://...`.
11. **Diagnosis kesalahan**: Keluar dari `60` = sertifikat TLS tidak tepercaya/kedaluwarsa; HTTP `502`/`503`/`504` = kegagalan proxy/upstream.
12. **Penemuan**: `man 1 curl`, `curl --help all`.
13. **Catatan distribusi**: Identik di Debian dan RHEL; HTTP/3 (`--http3`) memerlukan curl yang dibuat dengan `nghttp3`/`quiche`/OpenSSL 3.5+.

#### Pedagogi Perintah Penuh (A–J)

**SEBUAH. Masalah & Motivasi**  
Pengalihan cache browser, DNS, dan HSTS secara agresif, menyembunyikan apa yang sebenarnya dikirim server melalui kabel. `curl` memberi Anda tampilan resolusi DNS, koneksi TCP, negosiasi TLS/SNI/ALPN, header permintaan/respons HTTP, dan pengaturan waktu yang tidak di-cache, dapat ditulis dalam skrip, dan akurat byte.

**B. Identitas Perintah**  
`/usr/bin/curl` (paket `curl`, didukung oleh `libcurl`).

**C. Tata Bahasa Sintaks**

```text
curl [protocol/tls-opts] [header/method-opts] [output-opts] <URL>
```


**D. Penjelasan Token demi Token**

```bash
curl -v --http2 --resolve app.example.org:443:10.10.20.100 -I https://app.example.org/healthz
```

- `curl`: Memanggil klien HTTP.
- `-v`: Mode verbose—mencetak koneksi TCP, jabat tangan TLS (`ALPN`, `subject`, `issuer`), header `>` keluar, dan header `<` masuk ke `stderr`.
- `--http2`: Meminta HTTP/2 melalui ALPN (`h2`).
- `--resolve app.example.org:443:10.10.20.100`: Mengganti DNS secara lokal sehingga `curl` terhubung ke `10.10.20.100` sambil tetap mengirim `SNI=app.example.org` dan `Host: app.example.org` (penting untuk menguji VIP sebelum peralihan DNS publik!).
- `-I`: Mengirim permintaan HTTP `HEAD` dan mencetak header respons.
- `https://app.example.org/healthz`: URL sasaran.

**E. Analisis Keputusan Rekayasa**
- **`--resolve host:port:ip` vs. `curl -H "Host: ..." https://10.10.20.100`**: Menggunakan `-H "Host: ..."` terhadap IP mentah akan mengirimkan IP dalam TLS `SNI`, menyebabkan ketidakcocokan sertifikat TLS SAN! Selalu gunakan `--resolve` sehingga TLS `SNI` dan HTTP `Host:` cocok dengan nama host produksi.

**F. Semantik Input/Output**
- **Gotcha**: Secara default, `curl` keluar dari `0` melalui HTTP `404` atau `500` karena transfer HTTP itu sendiri berhasil. Tambahkan `-f` (`--fail`) dalam skrip pemeriksaan kesehatan sehingga `4xx`/`5xx` mengembalikan kode keluar `22`.

**G. Eksekusi & Pengamatan yang Dapat Direproduksi**

```bash
$ curl -sS -o /dev/null -w "code=%{http_code} proto=%{http_version} ttfb=%{time_starttransfer}s\n" https://app.example.org/healthz
code=200 proto=2 ttfb=0.004120s
```


**H. Variasi & Contoh Kontra**
- **Pembatasan kecepatan pengujian (429)**: `for i in {1..120}; do curl -s -o /dev/null -w "%{http_code}\n" https://app.example.org/healthz; done | sort | uniq -c`.
- **Contoh tandingan**: Menggunakan `-I` (`HEAD`) terhadap titik akhir API yang hanya menerima `GET` atau `POST` dapat mengembalikan `405 Method Not Allowed` meskipun `GET` berfungsi.

**SAYA. Verifikasi & Pemecahan Masalah**
- Keluar dari `60` (`SSL certificate problem`) → periksa output `-v` untuk `subject:` / `expire date:` / `CAfile:`.

**J. Penemuan & Transfer**
`man 1 curl`, `curl --version`.

---

## 8. Bahasa Konfigurasi

### 8.1 `nginx.conf` pada Level Karakter dan Level Semantik

#### Aturan Leksikal Tingkat Karakter
- **Blok Konteks `{ ... }`**: Cakupan yang dibatasi kurung kurawal (`events { ... }`, `http { ... }`, `server { ... }`, `location / { ... }`).
- **Simple Directives (`;`)**: Setiap direktif sederhana **harus** diakhiri dengan titik koma `;` (misalnya, `worker_processes auto;`). Melupakan `;` menyebabkan Nginx mengurai baris berikutnya sebagai argumen terhadap arahan saat ini, menghasilkan kesalahan `unexpected "}"` yang membingungkan!
- **Komentar (`#`)**: `#` sampai akhir baris.
- **Variabel (`$`)**: `$remote_addr`, `$binary_remote_addr`, `$uri`, `$document_root`, `$fastcgi_script_name`.

#### Aturan Tingkat Semantik: Konteks, Warisan, dan Prioritas `location`
- **Hierarki Konteks**:
  -`main`: `user`, `worker_processes`, `error_log`, `pid`.
  -`events`: `worker_connections`, `use epoll;`.
  - `http`: Pengaturan HTTP global, kumpulan `upstream`, `limit_req_zone`, `proxy_cache_path`.
  - `server`: Host virtual (`listen`, `server_name`, `ssl_certificate`).
  - `location`: perutean cakupan URI (`root`, `alias`, `try_files`, `proxy_pass`, `fastcgi_pass`).
- **Array-Directive Inheritance Gotcha**: Directive seperti `add_header` dan `proxy_set_header` mewarisi dari blok luar **hanya jika tidak ada arahan dengan nama yang sama di blok dalam**. Mendefinisikan satu `add_header Cache-Control ...;` di dalam `location` **secara diam-diam menghapus** semua header keamanan `add_header` (HSTS, CSP) yang dideklarasikan di `server` atau `http`!
- **Jejak Prioritas `location`**:
  Misalkan blok `server` memiliki:
  ```nginx
  location = /app        { ... }   # (1) Tepat
  location ^~ /static/   { ... }   # (2) Awalan stop-regex
  location ~ \.php$      { ... }   # (3) Regex (peka huruf besar-kecil)
  location /app          { ... }   # (4) Awalan standar
  ```
  - Minta `/app` → segera cocokkan `(1) = /app`.
  - Permintaan `/static/logo.php` → cocok dengan `(2) ^~ /static/`, **berhenti** sebelum `(3) ~ \.php$` (pertahanan keamanan penting: mencegah file yang diunggah di `/static/` dieksekusi sebagai PHP!).
  - Permintaan `/app/index.php` → `(1)` gagal; `(4) /app` diingat sebagai awalan terpanjang; Pertandingan `(3) ~ \.php$` → **`(3)` menang**.
- **Validasi & Muat Ulang**: `nginx -t` memvalidasi sintaks/izin; `systemctl reload nginx` gagal ditutup (konfigurasi yang tidak valid membuat pekerja lama tetap melayani).

### 8.2 `haproxy.cfg` pada Level Karakter dan Level Semantik

#### Aturan Leksikal Tingkat Karakter
- **Header Bagian Datar**: `global`, `defaults [name]`, `frontend <name>`, `backend <name>`, `listen <name>`. Tidak seperti Nginx, HAProxy menggunakan **tanpa kurung kurawal `{ }`** untuk bagian—kata kunci bagian baru mengakhiri bagian sebelumnya. Indentasi hanyalah konvensi visual.
- **Komentar (`#`)**: `#` sampai akhir baris.
- **ACL Anonim Sebaris (`{ ... }`)**: Kurung kurawal *digunakan* sebaris untuk ekspresi ACL anonim: `unless { ssl_fc }` atau `if { sc_http_req_rate(0) gt 100 }`.

#### Aturan Tingkat Semantik: Warisan Bagian & `http-request` / `http-response`
- **Warisan Bagian (`defaults`)**:
  - `global`: Parameter seluruh proses (`maxconn`, `nbthread`, `stats socket`, `ssl-default-bind-options`)—tidak pernah diwariskan.
  - `defaults`: Setiap arahan di `defaults` (`mode http`, `timeout connect 5s`, `timeout client 30s`, `timeout server 30s`, `option httplog`, `option forwardfor`) **secara otomatis diwarisi** oleh setiap `frontend`, `backend`, dan `listen` ditentukan *setelah*, hingga diganti secara lokal atau digantikan oleh bagian `defaults` berikutnya.
- **Evaluasi `http-request` / `http-response`**:
  - Aturan di dalam `frontend` (dan kemudian `backend`) dievaluasi **dari atas ke bawah dalam urutan file yang ketat**.
  - Tindakan penghentian (`redirect`, `deny`, `return`) segera menghentikan evaluasi; tindakan non-penghentian (`set-header`, `del-header`, `track-sc0`) mengubah status dan melanjutkan ke aturan berikutnya.
  - **Praktik terbaik untuk keamanan header**: Letakkan `http-request del-header X-Forwarded-For` sebelum `option forwardfor` (atau `http-request set-header X-Forwarded-For %[src]`) sehingga klien tidak dapat memalsukan IP mereka.
- **Validasi**: `haproxy -c -f /etc/haproxy/haproxy.cfg` (gagal-ditutup).

---

## 9. Instalasi dan Implementasi

### 9.1 Perbandingan Debian/Ubuntu vs. RHEL-Keluarga
| Aspek | Debian / Ubuntu | RHEL 8/9 / Rocky / Alma |
| :--- | :--- | :--- |
| Pengguna Nginx | `www-data` | `nginx` |
| Tata Letak Konfigurasi Nginx | `/etc/nginx/sites-available/` + `sites-enabled/` | `/etc/nginx/conf.d/*.conf` |
| Soket Admin HAProxy | `/run/haproxy/admin.sock` | `/var/lib/haproxy/stats` |
| Kerangka MAC | AppArmor (opsional) | SELinux (`httpd_can_network_connect`, `haproxy_connect_any`) |

### 9.2 Implementasi Referensi HAProxy + Keepalived + Nginx

**1. Sysctl untuk pengikatan VIP Keepalive (`/etc/sysctl.d/99-haproxy-vip.conf`)**:
Izinkan HAProxy pada node siaga ke `bind()` ke VIP mengambang sebelum Keepalive menugaskannya:

```ini
net.ipv4.ip_nonlocal_bind = 1
```


**2. Tetap hidup (`/etc/keepalived/keepalived.conf`)**:

```text
vrrp_script chk_haproxy {
    script "/usr/bin/killall -0 haproxy"
    interval 2
    weight 20
}
vrrp_instance VI_WEB {
    state MASTER
    interface eth0
    virtual_router_id 51
    priority 101
    advert_int 1
    authentication { auth_type PASS; auth_pass S3cr3tVIP }
    virtual_ipaddress { 10.10.20.100/24 }
    track_script { chk_haproxy }
}
```


**3. HAProxy (kutipan `/etc/haproxy/haproxy.cfg`)**:

```haproxy
global
    log /dev/log local0
    user haproxy
    group haproxy
    daemon
    stats socket /run/haproxy/admin.sock mode 660 level admin expose-fd listeners
    ssl-default-bind-options ssl-min-ver TLSv1.2 no-tls-tickets

defaults
    mode http
    log global
    option httplog
    option forwardfor
    timeout connect 5s
    timeout client  30s
    timeout server  30s

frontend https_in
    bind 10.10.20.100:443 ssl crt /etc/haproxy/certs/site.pem alpn h2,http/1.1
    bind 10.10.20.100:80
    http-request redirect scheme https unless { ssl_fc }
    stick-table type ip size 100k expire 30s store http_req_rate(10s)
    http-request track-sc0 src
    http-request deny deny_status 429 if { sc_http_req_rate(0) gt 100 }
    default_backend nginx_web

backend nginx_web
    balance roundrobin
    option httpchk GET /healthz
    http-check expect status 200
    server web1 10.10.20.21:8080 check inter 3s fall 3 rise 2
    server web2 10.10.20.22:8080 check inter 3s fall 3 rise 2
```


**4. Server Web/Aplikasi Nginx Upstream (`/etc/nginx/conf.d/app.conf`)**:

```nginx
limit_req_zone $binary_remote_addr zone=api_limit:10m rate=10r/s;
proxy_cache_path /var/cache/nginx levels=1:2 keys_zone=app_cache:10m max_size=1g inactive=60m;

server {
    listen 8080;
    server_name app.example.org;
    root /var/www/app/public;

    set_real_ip_from 10.10.20.0/24;
    real_ip_header X-Forwarded-For;

    location = /healthz {
        access_log off;
        return 200 "ok\n";
    }

    location /static/ {
        expires 30d;
        add_header Cache-Control "public, immutable";
        try_files $uri =404;
    }

    location ~ \.php$ {
        limit_req zone=api_limit burst=20 nodelay;
        try_files $uri =404;
        include fastcgi_params;
        fastcgi_param SCRIPT_FILENAME $document_root$fastcgi_script_name;
        fastcgi_pass unix:/run/php/php-fpm.sock;
    }

    location / {
        try_files $uri $uri/ /index.php?$query_string;
    }
}
```


---

## 10. Verifikasi dan Validasi

1. **Validasi Konfigurasi**:
   ```bash
   sudo haproxy -c -f /etc/haproxy/haproxy.cfg
   sudo nginx -t
   ```
2. **Kepemilikan VIP VRRP**:
   ```bash
   ip -br addr show dev eth0   # Konfirmasi 10.10.20.100/24 aktif MASTER
   ```
3. **TLS, ALPN (`h2`), dan Pemeriksaan Perutean**:
   ```bash
   curl -v --http2 -I https://app.example.org/healthz
   ```
4. **Status Waktu Proses HAProxy**:
   ```bash
   echo "show stat" | sudo socat stdio /run/haproxy/admin.sock | cut -d, -f1,2,18
   ```
5. **Uji Pembatasan Kecepatan & Failover**:
   Hentikan `nginx` di `web1` dan verifikasi HAProxy menandai `web1` `DOWN` dalam waktu 9 detik (`3s * 3`) sementara `curl` terus mengembalikan `200 OK` dari `web2`.

---

## 11. Pemecahan masalah

### 11.1 Metode Diagnostik Terstruktur 10 Langkah
1. **Isolate hop**: Klien → VIP/HAProxy → Nginx → FastCGI/Upstream.
2. **Periksa VIP & Keepalive**: `ip addr`, `journalctl -u keepalived`.
3. **Periksa soket**: `ss -tlnp | grep -E '80|443|8080'`.
4. **Validasi konfigurasi**: `haproxy -c -f ...`, `nginx -t`.
5. **Periksa status backend HAProxy**: `echo "show stat" | socat stdio /run/haproxy/admin.sock`.
6. **Periksa log**: `/var/log/haproxy.log`, `/var/log/nginx/error.log`.
7. **Uji TLS/SNI**: `openssl s_client -connect 10.10.20.100:443 -servername app.example.org -alpn h2`.
8. **Bypass LB**: `curl -i http://10.10.20.21:8080/healthz` langsung melawan Nginx.
9. **Periksa soket FastCGI/upstream**: Izin pada `/run/php/php-fpm.sock` (`www-data` vs `nginx`).
10. **Periksa SELinux/Firewall**: `ausearch -m avc`, `nft list ruleset`.

### 11.2 Mode Kegagalan Umum
| Gejala | Akar Penyebab | Resolusi |
| :--- | :--- | :--- |
| `502 Bad Gateway` (Nginx) | PHP-FPM berhenti, izin soket tidak cocok, atau upstream mogok | Periksa status `php-fpm` dan pemilik/mode soket |
| `504 Gateway Timeout` | Hulu lambat melampaui `proxy_read_timeout` / `timeout server` | Optimalkan kueri lambat atau naikkan `timeout server` / `fastcgi_read_timeout` |
| `503 Service Unavailable` (HAProksi) | Semua server backend gagal dalam pemeriksaan kesehatan | Cek `show stat` dan tes langsung `/healthz` |
| `413 Content Too Large` | Isi permintaan melebihi Nginx `client_max_body_size` (default `1m`) | Naikkan `client_max_body_size` di `server`/`location` |
| IP klien dicatat sebagai HAProxy IP | `set_real_ip_from` / `real_ip_header X-Forwarded-For` | Konfigurasikan `ngx_http_realip_module` |

---

## 12. Keamanan

1. **Pengerasan TLS**: Menerapkan TLS 1.2/1.3, sandi AEAD yang kuat, HSTS (`max-age=31536000; includeSubDomains`), dan `server_tokens off;` (Nginx) untuk menyembunyikan spanduk versi.
2. **Penyelundupan Permintaan & Spoofing Header**: HAProxy dan Nginx menormalkan `Content-Length` / `Transfer-Encoding`; hapus header `X-Forwarded-*` yang tidak tepercaya di tepinya sebelum menetapkan nilai otoritatif.
3. **Pembatasan Kecepatan & Mitigasi Slowloris**: Gunakan tabel stick HAProxy + Nginx `limit_req_zone` dan `client_body_timeout`/`client_header_timeout` yang ketat.
4. **Hak Istimewa Terkecil**: Menjalankan pekerja tanpa hak istimewa (`haproxy`, `www-data`/`nginx`), menyimpan kunci pribadi TLS `0600 root:root` (dibaca oleh master sebelum hak istimewa diturunkan).

---

## 13. Rekayasa Lanjutan

- **Penerapan HTTP/3 (QUIC)**: Nginx 1.25+ (`listen 443 quic reuseport; add_header Alt-Svc 'h3=":443"; ma=86400';`) dan HAProxy 2.6+ (`bind :443 quic ssl crt ...`) memerlukan UDP/443 yang dibuka di firewall dan `SO_REUSEPORT` untuk perutean paket QUIC multi-pekerja.
- **Muat Ulang Tanpa Waktu Henti & Pengurasan Koneksi**: Gunakan HAProxy `graceful` / `hard-stop-after` dan Nginx `worker_shutdown_timeout` sehingga aliran WebSockets/gRPC yang berumur panjang terkuras dengan baik selama penerapan.
- **Caching & Kompresi**: Sajikan aset `.gz`/`.br` yang telah dikompresi sebelumnya (`gzip_static on; brotli_static on;`) dan gunakan `proxy_cache_use_stale updating error timeout;` di Nginx untuk bertahan dari pemadaman upstream singkat.

---

## 14. Laboratorium Praktek

### Lab F7.1: HAProxy + Keepalived + Nginx + PHP-FPM dengan Injeksi Kesalahan
1. **Tujuan Pembelajaran**: Menerapkan tepi web HA L7 dengan failover VRRP, penghentian TLS, pembatasan kecepatan, dan backend Nginx+PHP-FPM, lalu mendiagnosis kegagalan yang disuntikkan.
2. **Pengetahuan yang Diperlukan**: F7 Bagian 1–13, B1 (TCP/IP), D1 (TLS).
3. **Lingkungan yang Diperlukan**: 4 VM/kontainer Linux (`lb1`, `lb2`, `web1`, `web2`).
4. **Topologi**:
   ```text
   [Klien] --> [VIP 10.10.20.100 (lb1 MASTER / lb2 BACKUP)] --> [web1 / web2 (Nginx :8080 + PHP-FPM)]
   ```
5. **Pengalamatan & Penamaan**: `10.10.20.11` (`lb1`), `10.10.20.12` (`lb2`), `10.10.20.100` (VIP), `10.10.20.21` (`web1`), `10.10.20.22` (`web2`).
6. **Kondisi Awal**: Node Linux baru, bundel PEM sertifikat/kunci TLS di `lb1`/`lb2`.
7. **Tugas**:
   - Konfigurasikan `ip_nonlocal_bind = 1`, Keepalived, dan HAProxy pada `lb1` (prioritas 101) dan `lb2` (prioritas 100).
   - Konfigurasikan Nginx (`8080`) + PHP-FPM + `/healthz` pada `web1` dan `web2`.
   - Verifikasi pengalihan HTTP→HTTPS, HTTP/2 ALPN, dan distribusi round-robin.
8. **Perilaku yang Diharapkan**: Permintaan ke `https://10.10.20.100` bergantian antara `web1` dan `web2`; menghentikan `lb1` memindahkan VIP ke `lb2` dalam waktu 3 detik.
9. **Perintah Verifikasi**:
   -`curl -sk --http2 https://10.10.20.100/healthz`
   -`echo "show stat" | sudo socat stdio /run/haproxy/admin.sock`
10. **Skenario Kegagalan (Injeksi Kesalahan)**:
    - **Kesalahan A**: Hapus `net.ipv4.ip_nonlocal_bind = 1` di `lb2` dan mulai ulang HAProxy. Amati kegagalan pengikatan soket.
    - **Kesalahan B**: Ubah `/healthz` menjadi `web1` untuk mengembalikan `500`. Amati tanda HAProxy `web1` `DOWN` (`503` jika keduanya gagal).
    - **Kesalahan C**: `chmod 000 /run/php/php-fpm.sock` pada `web2`. Amati Nginx `502 Bad Gateway` pada permintaan PHP.
11. **Pemecahan Masalah Sistematis**: Terapkan Bagian 11.1 langkah 1–10 untuk mengisolasi setiap kesalahan.
12. **Pembersihan & Pemulihan**: Pulihkan `ip_nonlocal_bind`, pulihkan `/healthz` `200`, perbaiki izin soket PHP-FPM.
13. **Eksperimen Lebih Lanjut**: Aktifkan HTTP/3 (`quic`) di HAProxy/Nginx dan verifikasi `Alt-Svc: h3=":443"` melalui `curl --http3`.

---

## 15. Penilaian

| Tingkat | Kompetensi | Perintah Penilaian |
| :--- | :--- | :--- |
| **Level 1 (Ingat)** | Protokol | Bandingkan HTTP/1.1, HTTP/2, dan HTTP/3 sehubungan dengan protokol transport, multiplexing, dan pemblokiran head-of-line. |
| **Level 2 (Pemahaman)** | Nginx internal | Diberikan empat blok `location` (`= /app`, `^~ /app`, `~ \.php$`, `/`), lacak blok mana yang dipilih Nginx untuk `/app/index.php` dan `/app`. |
| **Tingkat 3 (Aplikasi)** | Konfigurasi | Tulis pasangan HAProxy `frontend`/`backend` yang mengakhiri TLS dengan `h2,http/1.1` ALPN, menolak klien yang melebihi 50 req/10s dengan `429`, dan pemeriksaan kesehatan `/healthz`. |
| **Level 4 (Analisis)** | Pemecahan Masalah | Klien menerima `502 Bad Gateway` dari Nginx di belakang HAProxy. Detail cara menentukan apakah kegagalan terjadi antara Client↔HAProxy, HAProxy↔Nginx, atau Nginx↔PHP-FPM. |
| **Level 5 (Arsitektur)** | Desain sistem | Rancang tepi web multi-node tanpa waktu henti menggunakan Keepalived VRRP, HAProxy, dan Nginx, yang menjelaskan handoff soket, pelestarian IP asli, dan manajemen status sesi. |

---

## 16. Referensi

- **RFC 9110**: *Semantik HTTP*
- **RFC 9112**: *HTTP/1.1*
- **RFC 9113**: *HTTP/2*
- **RFC 9114**: *HTTP/3*
- **RFC 9000**: *QUIC: Transportasi Multipleks dan Aman Berbasis UDP*
- **RFC 6265**: *Mekanisme Pengelolaan Status HTTP (Cookie)*
- **RFC 7239**: *Ekstensi HTTP yang Diteruskan*
- **RFC 6797**: *Keamanan Transportasi Ketat HTTP (HSTS)*
- **RFC 5798**: *Protokol Redundansi Router Virtual (VRRP) Versi 3*
- **Dokumentasi Resmi Nginx**: https://nginx.org/en/docs/
- **Manual Konfigurasi HAProxy**: https://docs.haproxy.org/
- **Halaman Manual Linux**: `nginx(8)`, `haproxy(1)`, `keepalived.conf(5)`, `epoll(7)`, `sendfile(2)`
