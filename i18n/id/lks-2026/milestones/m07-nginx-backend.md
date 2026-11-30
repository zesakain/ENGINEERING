---
i18n:
  source: lks-2026/milestones/m07-nginx-backend.md
  source_hash: 940286e91bab
  status: translated
---

# Tonggak Pencapaian 07: Tingkat Web Backend Nginx (`web-01` & `web-02`)

**Lagu:** Jalur Pembelajaran Teknik Linier LKS 2026  
**OS Utama:** Debian 12 (Bookworm)  
**Host Sasaran:** `web-01.nusantara.id` (`10.0.2.11`), `web-02.nusantara.id` (`10.0.2.12`)  
**Prasyarat:** Pencapaian 01–06 (OS Dasar, IP/Routing, DNS, PKI/TLS)

---

## A. Tujuan Pembelajaran

Pada akhir pencapaian ini, Anda akan dapat:

1. Terapkan dan konfigurasikan **Nginx** sebagai server asal backend HTTP/1.1 khusus yang mendengarkan pada port TCP non-istimewa `8080` di dua host DMZ (`web-01.nusantara.id` dan `web-02.nusantara.id`).
2. Penulis mengisolasi blok `server` menggunakan tata letak `sites-available` / `sites-enabled` Debian, yang menyajikan respons berbeda yang dapat diidentifikasi oleh host (`Hello from web-01` dan `Hello from web-02`).
3. Jelaskan arsitektur berbasis peristiwa master-pekerja Nginx (`epoll`, soket non-pemblokiran, `sendfile`) dan mengapa asal backend berada di belakang proxy terbalik/penyeimbang beban pada port `8080`.
4. Verifikasi pengikatan soket, kode status HTTP, header, dan muatan respons dengan `ss` dan `curl`, dan korelasikan permintaan klien dengan entri `access.log` dan `error.log`.
5. Mendiagnosis dan memulihkan dari mode kegagalan Nginx yang umum (konflik port, kesalahan sintaksis, symlink rusak, penolakan izin sistem file).

---

## B.Prasyarat

Sebelum memulai pencapaian ini, pastikan hal-hal berikut ini berfungsi dari pencapaian sebelumnya:

| Persyaratan | Perintah Verifikasi | Keadaan yang Diharapkan |
| :--- | :--- | :--- |
| Pengalamatan jaringan DMZ | `ip -4 addr show` | `10.0.2.11/24` di `web-01`; `10.0.2.12/24` di `web-02` |
| Gerbang & perutean default | `ip route show` | Default melalui `10.0.2.254` (`fw.nusantara.id`) |
| Resolusi DNS internal | `dig +short web-01.nusantara.id @10.0.1.10` | Mengembalikan `10.0.2.11` (dan `10.0.2.12` untuk `web-02`) |
| Identitas nama host | `hostnamectl --static` | `web-01` pada `10.0.2.11`; `web-02` di `10.0.2.12` |
| Akses manajemen | `ss -tlnp \| grep :9000` | Port MGMT `9000` dipertahankan jika digunakan; SSH dapat dijangkau |

---

## C. Topologi & Lingkup Pengalamatan

Kedua server web backend berada di **DMZ** (`vmbr4`, `10.0.2.0/24`). Tidak ada server yang terekspos langsung ke WAN (`vmbr2`); sebaliknya, mereka menerima lalu lintas HTTP/1.1 pada port TCP `8080` dari penyeimbang beban HAProxy (`web-lb.nusantara.id` di `10.0.2.10`, dikonfigurasi di Milestone 08) dan pemeriksaan administratif/diagnostik dari jaringan internal (`vmbr3`, `10.0.1.0/24`) dan manajemen (`vmbr1`).

```mermaid
flowchart LR
    LB["web-lb.nusantara.id<br/>10.0.2.10 (DMZ / vmbr4)<br/>HAProxy (M08)"] -->|"HTTP :8080"| W1["web-01.nusantara.id<br/>10.0.2.11 (DMZ / vmbr4)<br/>Nginx :8080"]
    LB -->|"HTTP :8080"| W2["web-02.nusantara.id<br/>10.0.2.12 (DMZ / vmbr4)<br/>Nginx :8080"]
    DNS["dns.nusantara.id<br/>10.0.1.10 (INT / vmbr3)"] -.->|"A records"| LB
```


| Nama host | FQDN | Zona (Jembatan) | Alamat IPv4 | Gerbang | Layanan & Pelabuhan | Akar Dokumen |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `web-01` | `web-01.nusantara.id` | DMZ (`vmbr4`) | `10.0.2.11/24` | `10.0.2.254` | `nginx` (`0.0.0.0:8080`) | `/var/www/nusantara/html` |
| `web-02` | `web-02.nusantara.id` | DMZ (`vmbr4`) | `10.0.2.12/24` | `10.0.2.254` | `nginx` (`0.0.0.0:8080`) | `/var/www/nusantara/html` |

---

## D. Penalaran Arsitektur & Desain

### Model Mental Progresif
1. **Level 1 — Analogi Intuitif (Dapur Restoran di belakang Stand Host)**: `web-lb` (HAProxy) adalah stand host di pintu depan yang menyambut tamu melalui HTTPS (`443`), sedangkan `web-01` dan `web-02` adalah dapur belakang yang identik dengan `8080` yang melapisi HTML statis dengan cepat.
2. **Level 2 — Mesin Berbasis Peristiwa Master–Pekerja**: Tidak seperti server lama yang menghasilkan satu proses/utas OS per klien, Nginx menjalankan 1 `root` **master** (mengikat soket, membaca konfigurasi, mengelola sinyal) dan $N$ tanpa hak istimewa `www-data` **pekerja**, masing-masing menjalankan loop peristiwa berulir tunggal non-pemblokiran yang mampu menyulap ribuan soket tetap hidup.
3. **Level 3 — Kernel `epoll` + `sendfile(2)` Pipeline**: Pekerja tidur di `epoll_wait()` hingga soket dapat dibaca, mengurai header HTTP di ruang pengguna, dan memanggil `sendfile(2)` sehingga kernel Linux mengalirkan `index.html` langsung dari cache halaman ke buffer ring NIC tanpa menyalin byte ke memori Nginx.

### Mengapa Memisahkan Asal Backend (`web-01` & `web-02`)?
Menjalankan dua instance backend independen menghilangkan satu titik kegagalan pada tingkat aplikasi dan memungkinkan pemeliharaan tanpa waktu henti (mengosongkan satu node sementara node lainnya melayani lalu lintas). Di Milestone 08, HAProxy mendistribusikan permintaan di kedua backend dan melakukan pemeriksaan kesehatan aktif terhadap port `8080`.

### Mengapa Port `8080` Tanpa TLS di Backend?
1. **Penghentian TLS di Edge/LB:** Menghentikan TLS satu kali di `web-lb.nusantara.id` (port `443`) memusatkan manajemen siklus hidup sertifikat X.509 dan mengurangi overhead CPU pada pekerja backend.
2. **Pemisahan Arsitektur yang Jelas:** Mengikat asal ke `8080` membedakan lalu lintas backend internal dari HTTP edge standar (`80`) dan menghindari paparan langsung yang tidak disengaja jika port `80` dibiarkan dinonaktifkan atau dilindungi firewall.
3. **Respons yang Dapat Diidentifikasi Host:** Menyertakan `"Hello from web-01"` dan `"Hello from web-02"` dalam isi respons HTTP memberikan sinyal deterministik langsung saat menguji penyeimbangan beban round-robin dan failover di Milestone 08.

### Pengorbanan Rekayasa
| Sumbu Keputusan | Opsi A | Opsi B | Pilihan Teknik LKS 2026 |
| :--- | :--- | :--- | :--- |
| **Model Konkurensi** | **Berbasis Peristiwa (`nginx`)**: $O(1)$ RAM per soket tetap hidup yang menganggur; unggul dalam file statis & proksi terbalik. | **Thread/Process-per-Conn (Apache `prefork`)**: Jejak memori tinggi pada beban C10K; menyematkan `mod_php` secara langsung. | **Nginx** untuk backend statis/kesehatan DMZ yang ringan dan dapat diprediksi. |
| **Enkripsi Backend** | **Plaintext HTTP (`:8080`) di belakang LB**: Nol backend TLS CPU/overhead rotasi sertifikat; mengandalkan isolasi DMZ VLAN (`vmbr4`). | **TLS End-to-End (`:8443`)**: Melindungi dari sniffing intra-DMZ, namun menggandakan jabat tangan TLS dan distribusi sertifikat. | **Teks ​​biasa `:8080`** di dalam DMZ (`vmbr4`), dengan TLS dihentikan di `web-lb` (M08). |

---

## E. Protokol & Mekanika Kernel

1. **Jabat Tangan Tiga Arah TCP & Backlog `listen`:** Saat Nginx dimulai, proses master memanggil `socket()`, `setsockopt(SO_REUSEADDR)`, `bind(0.0.0.0:8080)`, dan `listen(fd, 511)` (backlog default di Linux/Nginx). Kernel Linux mempertahankan **antrean SYN** dan **antrean penerimaan** (`somaxconn`).
2. **Pemberitahuan Peristiwa melalui `epoll`:** Proses pekerja mewarisi deskriptor file yang mendengarkan dan mendaftarkannya dengan `epoll_create1()` / `epoll_ctl()`. Saat klien menyelesaikan jabat tangan TCP, `epoll_wait()` membangunkan pekerja, yang memanggil `accept4()` dengan `SOCK_NONBLOCK`.
3. **HTTP/1.1 Permintaan Parsing & Pengiriman File Statis:**
   - Pekerja membaca baris permintaan HTTP (`GET / HTTP/1.1`) dan header (`Host`, `User-Agent`, `Connection`).
   - Menggunakan `openat()` dan `fstat()`, Nginx menemukan `/var/www/nusantara/html/index.html`.
   - Dengan `sendfile on;` (diaktifkan secara default di `nginx.conf` Debian), kernel mentransfer halaman file langsung dari cache halaman ke buffer soket melalui syscall `sendfile(2)`—menghindari salinan `read()`/`write()` ruang pengguna.
4. **Buffering Log & Deskriptor File:** Pekerja menulis entri akses ke `/var/log/nginx/access.log` dan kesalahan ke `/var/log/nginx/error.log`. Selama rotasi log (`logrotate`), `SIGUSR1` menginstruksikan master untuk membuka kembali deskriptor file log tanpa memutuskan koneksi klien yang aktif.

---

## F. Paket, Layanan, dan Tata Letak File

Pada **Debian 12 (Bookworm)**, menginstal `nginx` menyediakan hierarki konfigurasi biner dan standar `nginx-core`.

| Jalur / Satuan | Tujuan | Pemilik / Modus |
| :--- | :--- | :--- |
| `/usr/sbin/nginx` | Nginx biner | `root:root` `0755` |
| `/lib/systemd/system/nginx.service` | File unit sistem (`ExecStartPre=/usr/sbin/nginx -t`) | `root:root` `0644` |
| `/etc/nginx/nginx.conf` | Konfigurasi utama (`user www-data;`, `events`, `http`) | `root:root` `0644` |
| `/etc/nginx/sites-available/` | Definisi calon host virtual | `root:root` `0755` |
| `/etc/nginx/sites-enabled/` | Symlink ke host virtual aktif (disertakan oleh `nginx.conf`) | `root:root` `0755` |
| `/etc/nginx/conf.d/` | Cuplikan konteks `http` tambahan (`*.conf`) | `root:root` `0755` |
| `/var/www/nusantara/html/` | Akar dokumen khusus untuk pencapaian ini | `www-data:www-data` `0755` |
| `/var/log/nginx/access.log` | Log permintaan HTTP | `www-data:adm` `0640` |
| `/var/log/nginx/error.log` | Daemon & log kesalahan permintaan | `www-data:adm` `0640` |

> **Catatan perbandingan keluarga RHEL:** Di RHEL/Rocky/AlmaLinux, Nginx tidak menggunakan `sites-available/` atau `sites-enabled/` secara default; host virtual ditempatkan langsung di `/etc/nginx/conf.d/*.conf`, dan pengguna yang tidak memiliki hak istimewa adalah `nginx`, bukan `www-data`.

---

## G. Anatomi Komando

Dua perintah utama dalam pencapaian ini (`nginx` dan `curl`) dianalisis di bawah ini menggunakan **10 bagian Pedagogi Perintah (A–J)**.

### 1.`nginx`

#### A. Masalah & Motivasi
Mengedit host virtual Nginx dan segera menjalankan `systemctl restart nginx` dengan kesalahan ketik sintaksis akan membuat server web langsung crash dan memutuskan setiap koneksi klien yang aktif. Anda memerlukan cara untuk mengurai, memvalidasi, dan membuang pohon konfigurasi lengkap `include` yang diperluas **sebelum** memberi sinyal pada proses master yang sedang berjalan untuk memuat ulang.

#### B. Identitas Perintah
- **Biner**: `/usr/sbin/nginx` (paket `nginx-core` / `nginx` di Debian 12 dan RHEL 9).
- **Hak Istimewa**: Membutuhkan `sudo` / `root` untuk menguji pengikatan port istimewa (`< 1024`), membaca kunci pribadi TLS (`0600`), menulis `/run/nginx.pid`, dan mengirim sinyal (`-s reload`) ke proses master.

#### C. Tata Bahasa Sintaks

```text
nginx [-t | -T] [-c filename] [-s stop|quit|reopen|reload] [-v | -V] [-g directives]
```


#### D. Penjelasan Token demi Token

```bash
sudo nginx -t
```

| Tanda | Peran | Mekanik & Detail |
| :--- | :--- | :--- |
| `sudo` | Peningkatan hak istimewa | Memberikan `UID 0` sehingga Nginx dapat membaca jalur terbatas dan menguji izin soket. |
| `nginx` | Biner | Memanggil server Nginx yang dapat dieksekusi. |
| `-t` | Modus uji | Mem-parsing `/etc/nginx/nginx.conf` dan semua file `include`d (`sites-enabled/*`, `conf.d/*.conf`), memeriksa sintaksis direktif dan kemampuan penulisan direktori log/PID, dan keluar tanpa mengubah daemon yang sedang berjalan. |

#### E. Analisis Keputusan Rekayasa
- **`nginx -t` + `systemctl reload nginx` vs `systemctl restart nginx`**: `reload` mengirimkan `SIGHUP` ke proses master, yang memvalidasi konfigurasi, memunculkan pekerja baru, dan **dengan anggun menguras** pekerja lama tanpa memutuskan koneksi TCP dalam penerbangan. `restart` langsung membunuh semua pekerja.
- **`-t` vs `-T`**: `-t` hanya melaporkan lulus/gagal; `-T` membuang **seluruh konfigurasi yang terselesaikan** ke seluruh file `include`d—sangat diperlukan saat men-debug file `sites-enabled/` mana yang benar-benar berfungsi.

#### F. Semantik I/O
- **Output (`stderr`!)**: Perhatikan bahwa `nginx -t` menulis statusnya (`syntax is ok`, `test is successful`) ke **`stderr`**, bukan `stdout`! (`nginx -T` menulis konfigurasi ke `stdout` dan status ke `stderr`.)
- **Kode Keluar**: `0` = konfigurasi yang valid; `1` = kesalahan sintaksis, target `include` hilang, atau jalur log/PID tidak dapat ditulis.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
sudo nginx -t
# Expected stderr:
# nginx: the configuration file /etc/nginx/nginx.conf syntax is ok
# nginx: configuration file /etc/nginx/nginx.conf test is successful
```


#### H. Variasi & Contoh Kontra
- **Buang konfigurasi efektif**: `sudo nginx -T | grep -E "server_name|listen"`
- **Rotasi log dibuka kembali**: `sudo nginx -s reopen` (mengirimkan `SIGUSR1` sehingga pekerja membuka kembali `/var/log/nginx/*.log` setelah `logrotate` mengganti namanya).
- **Contoh tandingan**: Menjalankan `nginx -t` sebagai pengguna non-root gagal dengan `[alert] could not open error log file: open() "/var/log/nginx/error.log" failed (13: Permission denied)` dan `[emerg] open() "/run/nginx.pid" failed`, meskipun sintaksnya valid!

#### I. Verifikasi & Pemecahan Masalah
- Selalu pasangkan `sudo nginx -t && sudo systemctl reload nginx`. Jika `reload` gagal, `journalctl -u nginx -n 20` menampilkan file dan nomor baris yang tepat.

#### J. Penemuan & Transfer
- `man 8 nginx`, `nginx -h`, `nginx -V` (menampilkan modul yang dikompilasi dan `--conf-path`).

---

### 2.`curl`

#### A. Masalah & Motivasi
Soket pendengaran di `ss -tlnp` hanya membuktikan bahwa kernel menerima `bind()`/`listen()`; itu tidak membuktikan Nginx mengembalikan `200 OK`, melayani host virtual `Host` yang tepat, atau mengirimkan muatan `Content-Type` dan HTML yang diharapkan. Anda memerlukan klien HTTP non-interaktif yang dapat skrip dan menampilkan baris status, header, dan isi secara deterministik.

#### B. Identitas Perintah
- **Biner**: `/usr/bin/curl` (paket `curl`, didukung oleh `libcurl`).
- **Hak Istimewa**: Klien jaringan ruang pengguna tanpa hak istimewa.

#### C. Tata Bahasa Sintaks

```text
curl [-i | -I] [-s] [-S] [-v] [-H "Header: Value"] [--resolve host:port:ip] [-o file] [-w fmt] URL
```


#### D. Penjelasan Token demi Token

```bash
curl -i http://10.0.2.11:8080/
```

| Tanda | Peran | Mekanik & Detail |
| :--- | :--- | :--- |
| `curl` | Biner | Mentransfer data menggunakan URL (HTTP/HTTPS/dll.). |
| `-i` (`--include`) | Sertakan header | Mencetak baris status HTTP (`HTTP/1.1 200 OK`) dan header respons di atas isi respons. |
| `http://10.0.2.11:8080/` | URL Sasaran | Skema (`http`), IP tujuan (`10.0.2.11`), port eksplisit (`8080`), dan URI (`/`). |

#### E. Analisis Keputusan Rekayasa
- **`-i` vs `-I` vs `-v`**: `-i` mengeluarkan `GET` dan menampilkan header + isi respons; `-I` mengeluarkan `HEAD` (tanpa isi—berhati-hatilah karena beberapa aplikasi menangani `HEAD` secara berbeda dari `GET`!); `-v` menampilkan **jabat tangan TLS lengkap + header permintaan + header respons**.
- **`-sS` dalam skrip**: `-s` menyembunyikan pengukur kemajuan; `-S` memastikan kesalahan (seperti `Connection refused`) masih dicetak ke `stderr`.

#### F. Semantik I/O
- **Output (`stdout`)**: Header respons (dengan `-i`) dan isi.
- **Diagnostik (`stderr`)**: Bilah kemajuan (kecuali `-s`), jejak verbose (`-v`), dan kesalahan koneksi.
- **Kode Keluar**: `0` = pengangkutan berhasil (bahkan pada HTTP `404`/`500` kecuali `-f` dilewati!); `7` = `Failed to connect` (port tertutup/firewall); `28` = batas waktu; `60` = Verifikasi TLS CA gagal.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
curl -i http://10.0.2.11:8080/healthz
# Expected stdout:
# HTTP/1.1 200 OK
# Server: nginx/...
# Content-Type: text/plain
# ...
# OK
```


#### H. Variasi & Contoh Kontra
- **Uji header host virtual `Host` tanpa DNS**: `curl -i -H "Host: web-01.nusantara.id" http://10.0.2.11:8080/`
- **Gagal pada HTTP 4xx/5xx (`-f`)**: `curl -fsS http://10.0.2.11:8080/healthz` (keluar dari `22` pada HTTP 404/500).
- **Contoh tandingan**: Menjalankan `curl http://10.0.2.11:8080/missing` tanpa keluar dari `-f` **`0`** meskipun Nginx mengembalikan `404 Not Found`!

#### I. Verifikasi & Pemecahan Masalah
- Gunakan `curl -s -o /dev/null -w "%{http_code}\n" http://10.0.2.11:8080/` dalam pemeriksaan kesehatan otomatis untuk mengekstrak kode status numerik saja.

#### J. Penemuan & Transfer
- `man 1 curl`, `curl --help all`.

---

## H. Anatomi Konfigurasi

Nginx menggunakan **tata bahasa blok-dan-direktif mirip-C** yang didefinisikan dalam `/etc/nginx/nginx.conf` dan menyertakan file host virtual (`/etc/nginx/sites-available/*.conf`).

### 1. Tata Bahasa Tingkat Karakter

```nginx
# '#' begins a single-line comment; everything after '#' on the line is ignored.
server {                                    # '{' opens a block context
    listen 8080 default_server;             # ';' MUST terminate every simple directive!
    listen [::]:8080 default_server;        # '[::]' wraps IPv6 addresses so ':' doesn't clash with ':8080'

    server_name web-01.nusantara.id _;      # '_' is a valid catch-all invalid-hostname token

    root /var/www/nusantara/html;           # No trailing '/' on root; Nginx appends $uri directly
    index index.html;

    access_log /var/log/nginx/nusantara-access.log combined;
    error_log  /var/log/nginx/nusantara-error.log warn;

    location / {                            # '/' prefix matches all URIs
        try_files $uri $uri/ =404;          # '$' dereferences runtime variables; '=404' returns status 404
    }

    location = /healthz {                   # '=' enforces exact URI match (fastest O(1) lookup)
        access_log off;
        return 200 "OK\n";                  # Quotes preserve spaces and '\n' escape sequences
        add_header Content-Type text/plain;
    }
}                                           # '}' closes the block context
```


| Karakter / Token | Peran Sintaksis yang Tepat | Perangkap Umum |
| :--- | :--- | :--- |
| `{` dan `}` | **Blokir pembatas konteks** (`http { ... }`, `server { ... }`, `location / { ... }`). | `{` atau `}` yang tidak cocok menyebabkan `[emerg] unexpected end of file`. |
| `;` | **Terminator direktif sederhana**. Setiap arahan non-blok harus diakhiri dengan `;`. | Hilangnya `;` online $N$ menyebabkan Nginx melaporkan `unexpected "}"` atau `invalid number of arguments` online **$N+1$**! |
| `#` | **Penanda komentar** (berlaku di mana pun di luar tanda kutip). | Menempatkan `#` di dalam string yang tidak diberi tanda kutip akan memotong arahan. |
| `$` | **Awalan variabel waktu proses** (`$uri`, `$host`, `$remote_addr`). | Melarikan diri dari `$` di `cat <<EOF` tanpa mengutip `'EOF'` menyebabkan Bash memperluas `$uri` ke string kosong! Selalu gunakan `cat <<'EOF'`. |
| `=` | **1. Pengubah `location = /path` yang tepat.** **2. Penggantian status** (`=404` di `try_files`). | Membingungkan `location /healthz` (awalan) dengan `location = /healthz` (tepat). |
| `"` dan `'` | **Pembatas string** untuk nilai yang mengandung spasi, `;`, atau `\n` (`"OK\n"`). | `return 200 OK\n;` yang tidak dikutip gagal menguraikan argumen. |
| `[` dan `]` | **Pembungkus literal IPv6** (`[::]:8080`) sehingga titik dua port tidak ambigu. | Penulisan `listen :::8080;` gagal dalam validasi sintaksis. |
| Spasi | Spasi/baris baru hanya memisahkan token; lekukan memiliki makna semantik **nol**. | Tidak seperti YAML/Python, indentasi tidak pernah mendefinisikan sarang—hanya `{}` yang mendefinisikannya. |

### 2. Tingkat Semantik: Siklus Hidup Parser, Cakupan, Prioritas & Keamanan
1. **Parser Lifecycle**: Saat memulai/memuat ulang, proses master membaca `/etc/nginx/nginx.conf`, memperluas `include /etc/nginx/conf.d/*.conf;` dan `include /etc/nginx/sites-enabled/*;` dalam urutan leksikal, dan mengkompilasi tabel hash `server_name` dan pohon radix `location` di memori.
2. **Cakupan & Prioritas**:
   - **Hierarki Konteks**: `main` (`user`, `worker_processes`) → `events` (`worker_connections`) → `http` → `server` → `location`.
   - **Perangkap Warisan**: Blok anak mewarisi arahan skalar (`root`, `access_log`) dari induknya, **tetapi arahan array** (`add_header`, `proxy_set_header`) **sepenuhnya diganti** jika Anda mendefinisikan bahkan satu `add_header` di dalam blok `location`!
   - **Urutan Pencocokan Lokasi**: Tepat (`=`) → Awalan Preferensi (`^~`) → Regex (`~` / `~*`, kecocokan pertama dalam file menang) → Awalan Terpanjang (`/`).
3. **Validasi & Muat Ulang/Mulai Ulang**:
   - Validasi dengan `sudo nginx -t` (atau `sudo nginx -T`).
   - Muat ulang dengan baik dengan `sudo systemctl reload nginx` (`SIGHUP`). Jika konfigurasi tidak valid, `reload` gagal dengan aman dan pekerja yang ada **terus menyajikan konfigurasi lama**.
4. **Keamanan**:
   - Pekerja dijalankan sebagai `www-data` yang tidak memiliki hak istimewa (`user www-data;` di `nginx.conf`).
   - Menghapus `/etc/nginx/sites-enabled/default` memastikan port `80` tidak dibiarkan terbuka secara tidak sengaja pada node backend.

##### Bedah Rekayasa Direktif Demi Direktif (`nusantara-backend.conf`)

1. **`listen 8080 default_server;` / `listen [::]:8080 default_server;`**
   - **Apa yang dikontrol:** Mengikat socket worker Nginx ke TCP port 8080 pada semua antarmuka IPv4 (`0.0.0.0`) dan IPv6 (`::`).
   - **Makna operasional:** `default_server` menetapkan blok server ini sebagai virtual host penampung (catch-all) untuk setiap permintaan HTTP yang tiba pada port 8080 yang header `Host`-nya tidak cocok dengan `server_name` lain yang dikonfigurasi.
   - **Konteks arsitektur:** Di LKS 2026, node backend (`web-01`, `web-02`) mendengarkan pada `8080` sehingga port `80` tetap tidak digunakan, mencegah bypass HTTP eksternal langsung dan menegakkan routing reverse-proxy melalui `web-lb`.
   - **Efek kegagalan:** Jika proses lain (atau default site Nginx) sedang mendengarkan port 8080, `nginx -t` lolos tetapi `systemctl start nginx` gagal dengan error `[emerg] bind() to 0.0.0.0:8080 failed (98: Address already in use)`.

2. **`server_name web-01.nusantara.id _;`**
   - **Apa yang dikontrol:** Menentukan aturan pencocokan virtual host terhadap header permintaan HTTP `Host:` klien.
   - **Urutan evaluasi pencocokan:** Kecocokan string tepat (`web-01.nusantara.id`) $\to$ Wildcard awalan (`*.nusantara.id`) $\to$ Wildcard akhiran $\to$ Regular expression $\to$ `default_server`.
   - **Token dummy `_`:** Garis bawah adalah nama domain yang tidak valid menurut RFC 1034, digunakan sebagai placeholder yang disengaja untuk menjamin blok ini menangkap header Host arbitrer tanpa bertentangan dengan domain yang sah.

3. **`root /var/www/nusantara/html;`**
   - **Apa yang dikontrol:** Direktori basis absolut pada sistem file lokal tempat aset statis berada.
   - **Resolusi jalur:** Nginx menghitung file target dengan langsung menambahkan `$uri` yang dinormalisasi ke `root` (misalnya, permintaan `GET /index.html` diselesaikan menjadi `/var/www/nusantara/html/index.html`).
   - **Aturan sintaksis:** Garis miring penutup tidak boleh disertakan pada `root`.

4. **`index index.html;`**
   - **Apa yang dikontrol:** Menentukan daftar file yang diperiksa oleh Nginx ketika URI permintaan berakhiran garis miring (`/`).
   - **Mekanisme internal:** Jika `/var/www/nusantara/html/index.html` ada, Nginx melakukan pengalihan internal ke `/index.html`. Jika dihilangkan dan daftar direktori (`autoindex`) nonaktif, permintaan ke `/` memicu HTTP `403 Forbidden`.

5. **`access_log` & `error_log`**
   - **Apa yang dikontrol:** Jalur tujuan dan tingkat keparahan pencatatan untuk log akses HTTP dan log diagnostik daemon.
   - **Signifikansi operasional:** Mengisolasi log backend ke `/var/log/nginx/nusantara-access.log` memastikan permintaan pemeriksaan kesehatan berfrekuensi tinggi dan log lalu lintas tidak mencemari journal sistem global. Mengatur `error_log` ke `warn` menangkap anomali routing tanpa overhead disk yang berlebihan.

6. **`location / { try_files $uri $uri/ =404; }`**
   - **Apa yang dikontrol:** Perutean lokasi awalan dan perilaku fallback sistem file untuk semua URI umum.
   - **Alur eksekusi:**
     1. `$uri`: Memeriksa apakah ada file bernama `$uri` relatif terhadap `root`.
     2. `$uri/`: Memeriksa apakah ada direktori bernama `$uri/` (dan memicu resolusi `index`).
     3. `=404`: Jika keduanya tidak ada, segera hentikan pemrosesan permintaan dengan HTTP `404 Not Found`.

7. **`location = /healthz { ... return 200 "OK\n"; }`**
   - **Apa yang dikontrol:** Titik akhir khusus untuk pemantauan kesehatan Layer 7 HAProxy.
   - **Optimasi performa:** Operator kecocokan tepat `=` menghentikan evaluasi pencarian seketika dengan kompleksitas $O(1)$. `access_log off;` mencegah pemeriksaan kesehatan dengan interval 2 detik memenuhi partisi disk.
   - **Generasi dalam memori:** `return 200 "OK\n";` merespons langsung dari memori worker Nginx tanpa operasi I/O sistem file apa pun.

---

#### Variasi Bermakna & Pemecahan Masalah

- **Mengikat secara ketat ke antarmuka DMZ:** Untuk mencegah listening pada MGMT `172.20.0.0/24`, konfigurasikan `listen 10.0.2.11:8080;` alih-alih `listen 8080;`.
- **Halaman error kustom:** Menambahkan `error_page 404 /404.html;` memungkinkan rendering pesan kesalahan yang rapi dan terstandardisasi.

| Pola Kesalahan Konfigurasi | Jenis Kegagalan | Error / Gejala Diagnostik yang Teramati | Akar Masalah & Perbaikan Tepat |
| :--- | :--- | :--- | :--- |
| Default site aktif pada port 80 | Konflik Port / Bypass | `curl http://10.0.2.11/` mengembalikan halaman selamat datang Debian. | `/etc/nginx/sites-enabled/default` masih tertaut symlink. Perbaikan: `rm /etc/nginx/sites-enabled/default && nginx -t && systemctl reload nginx`. |
| Kehilangan tanda `;` pada direktif | Error Sintaksis | `nginx: [emerg] unexpected "}" in /etc/nginx/sites-available/...:18` | Titik koma dihilangkan pada baris sebelumnya. Perbaikan: Tambahkan `;` di setiap akhir direktif sederhana. |
| Heredoc tanpa kutip memperluas `$uri` | Penghapusan Variabel | `try_files   =404;` dalam conf yang dihasilkan; setiap permintaan menghasilkan 404. | `cat <<EOF` memperluas `$uri` menjadi string kosong. Perbaikan: Gunakan `cat <<'EOF'` untuk menonaktifkan ekspansi shell. |
| Izin document root yang salah | Akses Ditolak (403) | HTTP `403 Forbidden`, log error: `open() ... failed (13: Permission denied)` | `www-data` tidak dapat melintasi direktori. Perbaikan: `chmod 755 /var/www/nusantara/html` dan `chown -R www-data:www-data /var/www/nusantara`. |

---

## I. Implementasi Terpandu

Lakukan pelajaran berikut pada **keduanya** `web-01` (`10.0.2.11`) dan `web-02` (`10.0.2.12`), dengan mengganti nama host yang disebutkan.

### Pelajaran 1: Instal Nginx dan `curl`

```bash
sudo apt-get update
sudo apt-get install -y nginx curl
```

Pastikan layanan aktif:

```bash
systemctl status nginx --no-pager
```


### Pelajaran 2: Membuat Root Dokumen dan Halaman Backend yang Berbeda
> [!CATATAN]
> **Pilihan Desain**: Menggunakan `cat <<'EOF'` (`'EOF'` dengan tanda kutip tunggal) mencegah Bash memperluas `$uri` di dalam konfigurasi Nginx, dan menyetel `chown -R www-data:www-data` + `0755` memastikan pekerja dapat melintasi `/var/www/nusantara/html` dan membaca `index.html` (`0644`).

Buat `/var/www/nusantara/html`:

```bash
sudo mkdir -p /var/www/nusantara/html
```

Pada **`web-01` (`10.0.2.11`)**:

```bash
cat <<'EOF' | sudo tee /var/www/nusantara/html/index.html
<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>web-01</title></head>
<body>
  <h1>Hello from web-01</h1>
  <p>Host: web-01.nusantara.id (10.0.2.11:8080)</p>
</body>
</html>
EOF
```

Pada **`web-02` (`10.0.2.12`)**:

```bash
cat <<'EOF' | sudo tee /var/www/nusantara/html/index.html
<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>web-02</title></head>
<body>
  <h1>Hello from web-02</h1>
  <p>Host: web-02.nusantara.id (10.0.2.12:8080)</p>
</body>
</html>
EOF
```

Tetapkan kepemilikan dan izin pada **kedua** host:

```bash
sudo chown -R www-data:www-data /var/www/nusantara
sudo chmod -R 0755 /var/www/nusantara
```


### Pelajaran 3: Konfigurasikan Host Virtual Port `8080`
Buat `/etc/nginx/sites-available/nusantara-backend.conf` (ganti `web-01` dengan `web-02` di `web-02`):

```bash
cat <<'EOF' | sudo tee /etc/nginx/sites-available/nusantara-backend.conf
server {
    listen 8080 default_server;
    listen [::]:8080 default_server;

    server_name web-01.nusantara.id _;

    root /var/www/nusantara/html;
    index index.html;

    access_log /var/log/nginx/nusantara-access.log combined;
    error_log  /var/log/nginx/nusantara-error.log warn;

    location / {
        try_files $uri $uri/ =404;
    }

    location /healthz {
        access_log off;
        return 200 "OK\n";
        add_header Content-Type text/plain;
    }
}
EOF
```


### Pelajaran 4: Nonaktifkan Situs Default, Aktifkan Situs Backend, Validasi, dan Muat Ulang
> [!TIPS]
> **Pengorbanan Operasional**: Selalu jalankan `sudo nginx -t` sebelum `sudo systemctl reload nginx`—dan lebih memilih `reload` (`SIGHUP`) daripada `restart` sehingga koneksi tetap aktif HTTP dalam penerbangan dari `web-lb` dikuras dengan baik daripada direset.

Hapus symlink port default `80` sehingga backend hanya mendengarkan di `8080`, aktifkan situs baru, uji sintaksis, dan muat ulang:

```bash
sudo rm -f /etc/nginx/sites-enabled/default
sudo ln -sf /etc/nginx/sites-available/nusantara-backend.conf /etc/nginx/sites-enabled/nusantara-backend.conf
sudo nginx -t
sudo systemctl reload nginx
sudo systemctl enable nginx
```


---

## J. Verifikasi

### 1. Pemeriksaan Pengikatan Soket
Jalankan di `web-01` dan `web-02`:

```bash
sudo ss -tlnp | grep nginx
```

Hasil yang diharapkan:

```text
LISTEN 0      511          0.0.0.0:8080       0.0.0.0:*    users:(("nginx",pid=...,fd=6),("nginx",pid=...,fd=7))
LISTEN 0      511             [::]:8080          [::]:*    users:(("nginx",pid=...,fd=8),("nginx",pid=...,fd=9))
```

Konfirmasikan port `80` **tidak** mendengarkan.

### 2. Verifikasi Respon HTTP dengan `curl`
Jalankan dari `web-lb` (`10.0.2.10`) atau host internal:

```bash
curl -i http://10.0.2.11:8080/
curl -i http://10.0.2.12:8080/
curl -s http://10.0.2.11:8080/healthz
```

Output yang diharapkan untuk `10.0.2.11:8080`:

```http
HTTP/1.1 200 OK
Server: nginx/1.22.1
Date: ...
Content-Type: text/html
Content-Length: 175
Last-Modified: ...
Connection: keep-alive
Accept-Ranges: bytes

<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>web-01</title></head>
<body>
  <h1>Hello from web-01</h1>
  <p>Host: web-01.nusantara.id (10.0.2.11:8080)</p>
</body>
</html>
```

Dan `"Hello from web-02"` dari `10.0.2.12:8080`.

### 3. Analisis `access.log` dan `error.log`
Hasilkan permintaan `200` dan permintaan `404` yang disengaja:

```bash
curl -s -o /dev/null http://10.0.2.11:8080/
curl -s -o /dev/null http://10.0.2.11:8080/does-not-exist
```

Periksa `/var/log/nginx/nusantara-access.log`:

```bash
sudo tail -n 5 /var/log/nginx/nusantara-access.log
```

Baris log yang diharapkan:

```text
10.0.2.10 - - [29/Nov/2026:09:15:01 +0700] "GET / HTTP/1.1" 200 175 "-" "curl/7.88.1"
10.0.2.10 - - [29/Nov/2026:09:15:05 +0700] "GET /does-not-exist HTTP/1.1" 404 153 "-" "curl/7.88.1"
```

Periksa `/var/log/nginx/nusantara-error.log`:

```bash
sudo tail -n 5 /var/log/nginx/nusantara-error.log
```

Perhatikan bahwa `404` dicatat di `error.log` hanya jika `log_not_found on;` (default) dan level `error_log` adalah `error` atau lebih rendah (misalnya, `warn` menangkap pesan level `error` seperti `open() "/var/www/nusantara/html/does-not-exist" failed (2: No such file or directory)`).

---

## K. Injeksi Kegagalan

Berlatihlah mendiagnosis kesalahan yang disengaja sebelum melanjutkan ke Milestone 08. Selalu pulihkan sistem setelah setiap latihan.

### Kesalahan 1: Kesalahan Sintaks Titik Koma Hilang
1. **Injeksi:** Edit `/etc/nginx/sites-available/nusantara-backend.conf` pada `web-01` dan hapus sisa `;` pada `index index.html;`.
2. **Perhatikan:** Jalankan `sudo systemctl reload nginx` (gagal) dan `sudo nginx -t`:
   ```text
   nginx: [emerg] "}" tak terduga di /etc/nginx/sites-enabled/nusantara-backend.conf:8
   nginx: file konfigurasi /etc/nginx/nginx.conf tes gagal
   ```
   Perhatikan bahwa pekerja Nginx yang berjalan **begadang** menyajikan konfigurasi lama (pemuatan ulang yang aman dari kegagalan), sementara `systemctl reload` mengembalikan bukan nol.
3. **Pulihkan:** Pulihkan `;`, jalankan `sudo nginx -t`, lalu `sudo systemctl reload nginx`.

### Kesalahan 2: Penolakan Izin File (`403 Forbidden`)
1. **Suntikkan:** Jalankan `sudo chmod 0700 /var/www/nusantara/html && sudo chown root:root /var/www/nusantara/html/index.html && sudo chmod 0600 /var/www/nusantara/html/index.html`.
2. **Perhatikan:** `curl -i http://10.0.2.11:8080/` mengembalikan `HTTP/1.1 403 Forbidden`. Periksa `error.log`:
   ```text
   [kesalahan] ... open() "/var/www/nusantara/html/index.html" gagal (13: Izin ditolak)
   ```
3. **Pulihkan:** Pulihkan `sudo chown -R www-data:www-data /var/www/nusantara && sudo chmod 0755 /var/www/nusantara/html && sudo chmod 0644 /var/www/nusantara/html/index.html`.

### Kesalahan 3: Konflik Port `8080`
1. **Suntikkan:** Mulai pendengar sementara di `8080`: `python3 -m http.server 8080 &` lalu `sudo systemctl restart nginx`.
2. **Perhatikan:** `nginx` gagal memulai; `journalctl -u nginx -n 10` menunjukkan `bind() to 0.0.0.0:8080 failed (98: Address already in use)`.
3. **Pulihkan:** Hentikan proses Python (`kill %1`), verifikasi `ss -tlnp | grep 8080` kosong, dan `sudo systemctl start nginx`.

---

## L. Pemecahan Masalah

Ikuti urutan diagnostik terstruktur ini ketika backend gagal:

1. **Status Layanan & Proses:** `systemctl status nginx` dan `ps aux | grep nginx` (konfirmasi 1 master + N pekerja).
2. **Sintaks Konfigurasi:** `sudo nginx -t` (jangan pernah memulai ulang secara membabi buta tanpa `-t`).
3. **Pengikatan Soket:** `sudo ss -tlnp | grep 8080` (konfirmasi `0.0.0.0:8080` dimiliki oleh `nginx`).
4. **Tes Loopback Lokal:** `curl -i http://127.0.0.1:8080/` pada host itu sendiri (mengisolasi Nginx dari masalah jaringan/firewall).
5. **Uji Keterjangkauan DMZ:** `curl -i http://10.0.2.11:8080/` dari `web-lb` (`10.0.2.10`).
6. **Pemeriksaan Log:** Periksa `/var/log/nginx/nusantara-error.log` dan `journalctl -u nginx --since "10 minutes ago"`.

---

## M. Periksa Pengetahuan

1. *(Level 1)* Siapa pengguna yang memiliki proses pekerja Nginx di Debian 12, dan mengapa berbeda dengan pemilik proses master?
2. *(Level 2)* Mengapa `sudo nginx -t` lolos meskipun `/var/www/nusantara/html/index.html` memiliki izin `0600 root:root`?
3. *(Level 3)* Apa yang terjadi pada koneksi klien aktif saat Anda menjalankan `sudo systemctl reload nginx` versus `sudo systemctl restart nginx`?
4. *(Level 4)* Jika `curl http://10.0.2.11:8080/` mengembalikan `403 Forbidden`, dua log/perintah mana yang langsung menunjukkan dengan tepat apakah penyebabnya adalah izin sistem file versus `index.html` yang hilang?
5. *(Level 5)* Jelaskan bagaimana `sendfile on;` mengurangi overhead penyalinan CPU dan memori dibandingkan dengan loop `read()`/`write()` ruang pengguna standar.

---

## N. Tantangan Praktis

Tanpa melihat Bagian I:
1. Tambahkan titik akhir JSON `/status` di `web-01` dan `web-02` (menggunakan `return 200 '{"host":"web-01","status":"healthy"}\n';` dengan `default_type application/json;`) yang **tidak** menulis ke `nusantara-access.log`.
2. Verifikasi dengan `curl -i http://10.0.2.11:8080/status` dan `curl -i http://10.0.2.12:8080/status` bahwa `Content-Type: application/json` dikembalikan dan `nusantara-access.log` tidak bertambah.

---

## O. Kriteria Penerimaan

- [ ] `nginx` diinstal dan diaktifkan melalui `systemd` pada `web-01` (`10.0.2.11`) dan `web-02` (`10.0.2.12`).
- [ ] `ss -tlnp` menunjukkan `nginx` mendengarkan di `0.0.0.0:8080` (dan `[::]:8080`) di kedua host, dengan port `80` ditutup.
- [ ] `curl -s http://10.0.2.11:8080/` berisi `Hello from web-01`.
- [ ] `curl -s http://10.0.2.12:8080/` berisi `Hello from web-02`.
- [ ] `curl -s http://10.0.2.11:8080/healthz` dan `http://10.0.2.12:8080/healthz` mengembalikan `200 OK`.
- [ ] `sudo nginx -t` keluar dari `0` di kedua host.
- [ ] Permintaan dicatat di `/var/log/nginx/nusantara-access.log`.

---

## P. Bacaan Lebih Lanjut

- Dokumentasi Resmi Nginx — Panduan Pemula & Petunjuk Inti: <https://nginx.org/en/docs/beginners_guide.html>
- Referensi Nginx `ngx_http_core_module` (`listen`, `server_name`, `root`, `try_files`, `sendfile`): <https://nginx.org/en/docs/http/ngx_http_core_module.html>
-Linux `man-pages`: `epoll(7)`, `sendfile(2)`, `ss(8)`
- Buku Panduan Administrator Debian — Server Web (Nginx): <https://debian-handbook.info/>
