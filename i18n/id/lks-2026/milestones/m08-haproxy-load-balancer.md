---
i18n:
  source: lks-2026/milestones/m08-haproxy-load-balancer.md
  source_hash: 3a23a941d042
  status: translated
---

# Tonggak Pencapaian 08: Penghentian & Penyeimbangan Beban HAProxy TLS (`web-lb`)

**Lagu:** Jalur Pembelajaran Teknik Linier LKS 2026  
**OS Utama:** Debian 12 (Bookworm)  
**Host Sasaran:** `web-lb.nusantara.id` (`10.0.2.10`)  
**Prasyarat:** Milestone 07 (`web-01` & `web-02` pada `:8080`), sertifikat PKI/TLS (`web.pem` + kunci pribadi)

---

## A. Tujuan Pembelajaran

Pada akhir pencapaian ini, Anda akan dapat:

1. Terapkan **HAProxy** di `web-lb.nusantara.id` (`10.0.2.10`) sebagai proxy terbalik L7 dan penyeimbang beban pengakhiran TLS.
2. Terapkan HTTPS dengan mengalihkan permintaan HTTP teks biasa (`:80`) ke HTTPS (`:443`) dengan pengalihan `301` (atau `302`) eksplisit.
3. Hentikan TLS 1.2/1.3 di HAProxy menggunakan bundel PEM gabungan (`web.pem` berisi sertifikat + kunci pribadi + rantai) dengan izin file dengan hak istimewa paling rendah.
4. Distribusikan permintaan masuk dalam urutan **round-robin** melalui HTTP ke `10.0.2.11:8080` (`web-01`) dan `10.0.2.12:8080` (`web-02`), dengan memasukkan header respons khusus `via-proxy: web-lb.nusantara.id`.
5. Konfigurasikan health check HTTP aktif (`option httpchk`), amati transisi status backend (`UP` → `DOWN` → `UP`) selama simulasi kegagalan backend, dan validasi failover lalu lintas.

---

## B.Prasyarat

| Persyaratan | Perintah Verifikasi | Keadaan yang Diharapkan |
| :--- | :--- | :--- |
| Pengalamatan & gerbang DMZ | `ip -4 addr show; ip route show` | `10.0.2.10/24`, default melalui `10.0.2.254` |
| Backend `web-01` sehat | `curl -s http://10.0.2.11:8080/healthz` | `OK` (`200`) |
| Backend `web-02` sehat | `curl -s http://10.0.2.12:8080/healthz` | `OK` (`200`) |
| Sertifikat TLS & hadiah kunci | `ls -l /etc/ssl/nusantara/` (atau keluaran PKI) | Sertifikat server untuk `web-lb.nusantara.id` ditandatangani oleh Nusantara Root CA + kunci pribadi |
| Resolusi DNS internal | `dig +short web-lb.nusantara.id @10.0.1.10` | `10.0.2.10` |

---

## C. Topologi & Lingkup Pengalamatan

Klien dari **INT** (`vmbr3`, `10.0.1.0/24`), VPN, atau **WAN** (`vmbr2`, melalui DNAT) terhubung ke `web-lb.nusantara.id` (`10.0.2.10` di **DMZ**, `vmbr4`) di port `80` dan `443`. HAProxy mengalihkan port `80` ke `443`, mengakhiri TLS, memasukkan `via-proxy: web-lb.nusantara.id` pada respons, dan meneruskan permintaan HTTP/1.1 teks biasa ke `web-01` dan `web-02` pada port `8080`.

```mermaid
flowchart LR
    C["Client<br/>(INT vmbr3 / VPN / WAN vmbr2 DNAT)"] -->|"HTTP :80 (301/302 -> HTTPS)"| LB["web-lb.nusantara.id<br/>10.0.2.10 (DMZ / vmbr4)<br/>HAProxy :80 & :443 (TLS)"]
    C -->|"HTTPS :443 (TLS)"| LB
    LB -->|"HTTP :8080 (Round-Robin + httpchk)"| W1["web-01.nusantara.id<br/>10.0.2.11:8080 (DMZ / vmbr4)"]
    LB -->|"HTTP :8080 (Round-Robin + httpchk)"| W2["web-02.nusantara.id<br/>10.0.2.12:8080 (DMZ / vmbr4)"]
```


| Nama host | Zona (Jembatan) | IPv4 | Peran | Port Mendengarkan | Target Hulu |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `web-lb.nusantara.id` | DMZ (`vmbr4`) | `10.0.2.10/24` | Proksi Terbalik TLS / LB | `0.0.0.0:80`, `0.0.0.0:443` | `10.0.2.11:8080`, `10.0.2.12:8080` |
| `web-01.nusantara.id` | DMZ (`vmbr4`) | `10.0.2.11/24` | Asal Backend 1 | `0.0.0.0:8080` | — |
| `web-02.nusantara.id` | DMZ (`vmbr4`) | `10.0.2.12/24` | Asal Backend 2 | `0.0.0.0:8080` | — |

---

## D. Penalaran Arsitektur & Desain

### Model Mental Progresif
1. **Level 1 — Analogi Intuitif (Pos Pemeriksaan Keamanan + Petugas Pengirim)**: `web-lb` bertindak seperti pos pemeriksaan keamanan bandara dan petugas gerbang: ia memaksa semua orang melewati jalur HTTPS terenkripsi (`:80` → `:443`), membuka amplop TLS, mencap boarding pass `via-proxy` sebagai respons, dan mengganti penumpang secara merata di antara Gerbang `web-01` dan Gerbang `web-02`.
2. **Level 2 — `frontend` / `backend` + Mesin Status Kesehatan Aktif**: Lalu lintas memasuki `frontend` (`ft_http` atau `ft_https`), melewati aturan `http-request`, dan dialihkan ke `backend` (`bk_web`). Secara independen, pemeriksa kesehatan HAProxy menyelidiki `/healthz` setiap `3s` (`inter 3s`), mengarahkan setiap server melalui `UP` → `DOWN` (`fall 3`) → `UP` (`rise 2`).
3. **Level 3 — Multi-Threaded `epoll` + FD-Passing Reloads**: HAProxy menjalankan proses pekerja tunggal dengan thread `nbthread` yang disematkan ke loop kernel `epoll`, dan meneruskan deskriptor file soket pendengaran melalui `/run/haproxy/admin.sock` (`expose-fd listeners`) selama memuat ulang sehingga tidak ada paket SYN yang dibuang.

### Mengapa HAProxy di `mode http` (L7) dan bukan `mode tcp` (L4)?
- **Penghentian & Inspeksi TLS:** Di `mode http`, HAProxy menghentikan TLS menggunakan OpenSSL, memeriksa/memodifikasi header HTTP (`X-Forwarded-For`, `via-proxy: web-lb.nusantara.id`), dan melakukan pengalihan sadar HTTP (`http-request redirect scheme https`).
- **Connection Multiplexing & Keep-Alive:** HAProxy mempertahankan koneksi TCP yang persisten ke klien sambil mengumpulkan atau menggunakan kembali koneksi ke server backend Nginx.
- **Pemeriksaan Kesehatan L7 Aktif:** Daripada hanya memeriksa apakah port TCP `8080` menerima SYN (pemeriksaan `L4`), `option httpchk` mengirimkan `GET /healthz HTTP/1.1` dan memverifikasi status HTTP `200`, menangkap pekerja aplikasi yang terjepit atau salah dikonfigurasi.

### Pengorbanan Rekayasa
| Sumbu Keputusan | Opsi A | Opsi B | Pilihan Teknik LKS 2026 |
| :--- | :--- | :--- | :--- |
| **Penghentian TLS vs. Passthrough** | **Penghentian TLS (`mode http`)**: HAProxy mendekripsi `:443`, menyuntikkan `via-proxy` / `X-Forwarded-For`, mengalihkan `:80` → `:443`, dan menjalankan pemeriksaan L7 `/healthz`. | **TLS Passthrough (`mode tcp`)**: HAProxy meneruskan byte terenkripsi secara membabi buta berdasarkan SNI (`req.ssl_sni`); backend memiliki sertifikat, tidak ada injeksi header atau pemeriksaan kesehatan L7. | **Penghentian TLS (`mode http`)** — diperlukan untuk injeksi header `via-proxy`, `:80` → pengalihan `:443`, dan manajemen `web.pem` terpusat. |
| **Algoritma Penyeimbangan Beban** | **`balance roundrobin`**: Pergantian deterministik (`web-01`, `web-02`, ...); mendukung bobot dinamis. | **`balance leastconn`**: Merutekan ke server dengan koneksi aktif paling sedikit; ideal untuk kueri DB/API yang lambat/tidak merata. | **`balance roundrobin`** untuk backend Nginx statis yang cepat dan seragam serta verifikasi deterministik. |
| **Kode Status Pengalihan** | **`301 Moved Permanently`**: Di-cache secara agresif oleh browser; standar untuk penegakan HTTPS produksi. | **`302 Found`**: Tidak di-cache oleh browser; lebih aman selama perubahan stadium/lab. | **`301`** (dengan `302` dicatat sebagai alternatif staging yang dapat dibalik). |

### Mengapa File PEM Gabungan (`web.pem`)?
Arahan `crt /etc/haproxy/certs/web.pem` HAProxy mengharapkan satu file PEM yang berisi:
1. Sertifikat server daun (`-----BEGIN CERTIFICATE-----`)
2. Sertifikat CA perantara apa pun (jika ada)
3. Kunci pribadi yang tidak terenkripsi (`-----BEGIN PRIVATE KEY-----` atau `-----BEGIN RSA PRIVATE KEY-----`)

*(Catatan: HAProxy 2.2+ modern juga mendukung `web.pem` + `web.pem.key` secara berdampingan, tetapi gabungan `web.pem` dengan izin `0640 root:haproxy` didukung secara universal dan bersih.)*

---

## E. Protokol & Mekanika Kernel

1. **Multi-Threading Proses Tunggal Berbasis Peristiwa:** Di Debian 12 (HAProxy 2.6), HAProxy berjalan sebagai proses master/pekerja tunggal (`haproxy -Ws` di bawah systemd) menggunakan thread pekerja `nbthread` yang disematkan ke loop peristiwa `epoll`.
2. **Aliran Pengalihan HTTP-ke-HTTPS:**
   - Klien mengirimkan `GET / HTTP/1.1` ke `10.0.2.10:80`.
   - HAProxy cocok dengan `frontend ft_http`, tidak menghubungi backend mana pun, dan langsung menulis `HTTP/1.1 301 Moved Permanently` dengan `Location: https://<host>/`.
3. **Penghentian TLS & Alur Penerusan Backend:**
   - Klien terhubung ke `10.0.2.10:443`, menyelesaikan jabat tangan TCP, dan memulai TLS `ClientHello` (SNI: `web-lb.nusantara.id`).
   - HAProxy menghadirkan `web.pem`, menyelesaikan jabat tangan TLS 1.2/1.3 melalui OpenSSL, mendekripsi permintaan HTTP ke buffer memori, menambahkan `X-Forwarded-For`, dan memilih server sehat berikutnya (`web-01` atau `web-02`) melalui `balance roundrobin`.
   - HAProxy membuka/menggunakan kembali soket TCP teks biasa ke `10.0.2.11:8080` atau `10.0.2.12:8080`, meneruskan permintaan HTTP, menerima respons, memasukkan `via-proxy: web-lb.nusantara.id`, mengenkripsi respons ke dalam catatan TLS, dan menulisnya kembali ke klien.
4. **Zero-Downtime Reload (`-sf` / Socket Passing):** Pada `systemctl reload haproxy`, pembungkus systemd memunculkan proses HAProxy baru, meneruskan FD soket pendengaran melalui soket domain Unix (`-x /run/haproxy/admin.sock`), dan memberi sinyal pada proses lama untuk menyelesaikan koneksi aktif sebelum keluar.

---

## F. Paket, Layanan, dan Tata Letak File

| Jalur / Satuan | Tujuan | Pemilik / Modus |
| :--- | :--- | :--- |
| `/usr/sbin/haproxy` | Biner HAProxy (v2.6.x di Debian 12) | `root:root` `0755` |
| `/lib/systemd/system/haproxy.service` | Layanan Systemd (`ExecStartPre=/usr/sbin/haproxy -f $CONFIG -c -q`) | `root:root` `0644` |
| `/etc/haproxy/haproxy.cfg` | Konfigurasi utama (`global`, `defaults`, `frontend`, `backend`) | `root:root` `0644` |
| `/etc/haproxy/certs/web.pem` | Gabungan sertifikat + kunci pribadi untuk penghentian TLS | `root:haproxy` `0640` |
| `/etc/haproxy/errors/*.http` | Templat kesalahan HTTP default (502, 503, dll.) | `root:root` `0644` |
| `/run/haproxy/admin.sock` | Statistik runtime & kontrol soket Unix | `haproxy:haproxy` `0660` |
| `/var/log/haproxy.log` | Log HAProxy melalui `rsyslog` (fasilitas `local0`) | `root:adm` `0640` |

---

## G. Anatomi Komando

Perintah daemon utama (`haproxy`) dianalisis di bawah ini menggunakan **10 bagian Pedagogi Perintah (A–J)**, diikuti dengan utilitas verifikasi pendukung.

### 1.`haproxy`

#### A. Masalah & Motivasi
Konfigurasi HAProxy menggabungkan pengikatan soket L4, bundel TLS PEM, ekspresi ACL, dan sintaksis pemeriksaan kesehatan backend. Memuat ulang `haproxy.service` dengan `haproxy.cfg` yang rusak atau `web.pem` yang tidak dapat dibaca akan menggagalkan `ExecStartPre` atau membuat proxy crash. Anda memerlukan validator pra-penerbangan khusus yang mengurai seluruh konfigurasi, memuat dan memverifikasi sertifikat/kunci TLS, dan menyelesaikan nama host backend **sebelum** menyentuh daemon yang sedang berjalan.

#### B. Identitas Perintah
- **Biner**: `/usr/sbin/haproxy` (paket `haproxy` di Debian 12 dan RHEL 9).
- **Hak Istimewa**: Membutuhkan `sudo` / `root` untuk membaca `/etc/haproxy/certs/web.pem` (`0640 root:haproxy`) dan menguji pengikatan port istimewa (`:80`, `:443`).

#### C. Tata Bahasa Sintaks

```text
haproxy -f <cfgfile|dir> [-c] [-q] [-V] [-db] [-Ws] [-x <unix_socket>] [-sf <pids...>]
```


#### D. Penjelasan Token demi Token

```bash
sudo haproxy -c -f /etc/haproxy/haproxy.cfg
```

| Tanda | Peran | Mekanik & Detail |
| :--- | :--- | :--- |
| `sudo` | Peningkatan hak istimewa | Memberikan `root` sehingga `haproxy` dapat membaca file PEM `0640 root:haproxy` dan jalur chroot. |
| `haproxy` | Biner daemon | Memanggil HAProxy 2.6 yang dapat dieksekusi. |
| `-c` | Modus periksa | Mengurai konfigurasi, memvalidasi semua kata kunci, memuat file PEM `crt`, dan keluar dari `0` (valid) atau `1` (kesalahan) tanpa mengikat soket atau forking. |
| `-f /etc/haproxy/haproxy.cfg` | Jalur konfigurasi | Menentukan file konfigurasi (atau direktori file `*.cfg`) yang akan diurai. |

#### E. Analisis Keputusan Rekayasa
- **`haproxy -c -f ...` vs `systemctl reload haproxy` secara langsung**: `haproxy -c` mencetak diagnostik file/baris `[ALERT]` yang tepat (misalnya, kunci pribadi yang hilang di `web.pem` atau `timeout` yang hilang di `defaults`) langsung ke terminal Anda, sedangkan `systemctl reload` hanya mengatakan `Job for haproxy.service failed`.
- **`-Ws` (systemd master-worker) vs `-D` (legacy daemon)**: `haproxy.service` Debian 12 menggunakan `-Ws` sehingga systemd dapat melacak PID master secara langsung dan meneruskan FD yang mendengarkan melalui `-x /run/haproxy/admin.sock` saat memuat ulang.

#### F. Semantik I/O
- **Output (`stdout` / `stderr`)**: Mencetak `[NOTICE]`, `[WARNING]` (misalnya, batas waktu hilang), dan `[ALERT]` (kesalahan parse/PEM fatal) ke `stderr`, diikuti oleh `Configuration file is valid` aktif `stdout` jika keluar `0`.
- **Kode Keluar**: `0` = valid; `1` = kesalahan fatal `[ALERT]` (kesalahan sintaksis, sertifikat/kunci hilang, nama host backend tidak dapat diselesaikan).

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
sudo haproxy -c -f /etc/haproxy/haproxy.cfg
# Expected output:
# Configuration file is valid
```


#### H. Variasi & Contoh Kontra
- **Cek + senyap (`-c -q`)**: Digunakan di `ExecStartPre=/usr/sbin/haproxy -f $CONFIG -c -q` di dalam `haproxy.service`.
- **Periksa versi & build OpenSSL (`-vv`)**: `haproxy -vv` menampilkan versi OpenSSL yang dikompilasi, dukungan `epoll`, dan mesin regex PCRE2.
- **Contoh tandingan**: Menjalankan `haproxy -c -f /etc/haproxy/haproxy.cfg` tanpa `sudo` gagal dengan `unable to load SSL private key from PEM file '/etc/haproxy/certs/web.pem'` jika `web.pem` adalah `0640 root:haproxy`!

#### I. Verifikasi & Pemecahan Masalah
- Selalu jalankan `sudo haproxy -c -f /etc/haproxy/haproxy.cfg` sebelum `sudo systemctl reload haproxy`. Peringatan (`[WARNING]`) masih keluar dari `0`—selalu baca!

#### J. Penemuan & Transfer
- `man 1 haproxy`, `haproxy -h`, `haproxy -vv`.

---

### Utilitas Pendukung
- **`sudo install -d -o root -g haproxy -m 0750 /etc/haproxy/certs`**: Secara atomik membuat direktori sertifikat dengan kepemilikan `root:haproxy` dan mode `0750` (`rwxr-x---`) sehingga hanya `root` dan `haproxy` yang dapat masuk.
- **`curl -k -i -L https://10.0.2.10/`**: `-k` melewati pemeriksaan CA saat menguji IP mentah (gunakan `--cacert` atau penyimpanan kepercayaan OS dengan FQDN `https://web-lb.nusantara.id/`), `-i` mencetak header respons (`via-proxy`), `-L` mengikuti Pengalihan `301`/`302`.
- **`echo "show stat" | sudo socat stdio /run/haproxy/admin.sock | cut -d, -f1,2,18`**: Mengkueri API Runtime HAProxy melalui soket Unix dan mengekstrak kolom CSV 1 (`pxname`), 2 (`svname`), dan 18 (`status`: `UP`/`DOWN`).

---

## H. Anatomi Konfigurasi

HAProxy menggunakan **tata bahasa berorientasi baris bagian dan kata kunci** di `/etc/haproxy/haproxy.cfg`—benar-benar berbeda dari sintaksis `{};` Nginx!

### 1. Tata Bahasa Tingkat Karakter

```haproxy
# '#' begins a comment (valid at start of line or after whitespace).
global
    log /dev/log local0
    log /dev/log local1 notice
    chroot /var/lib/haproxy
    stats socket /run/haproxy/admin.sock mode 660 level admin expose-fd listeners
    stats timeout 30s
    user haproxy
    group haproxy
    daemon

    # ':' separates TLS 1.3 ciphersuites in OpenSSL format
    ssl-default-bind-ciphersuites TLS_AES_128_GCM_SHA256:TLS_AES_256_GCM_SHA384:TLS_CHACHA20_POLY1305_SHA256
    ssl-default-bind-options ssl-min-ver TLSv1.2 no-tls-tickets

defaults
    log     global
    mode    http
    option  httplog
    option  dontlognull
    timeout connect 5s
    timeout client  50s
    timeout server  50s
    errorfile 400 /etc/haproxy/errors/400.http
    errorfile 403 /etc/haproxy/errors/403.http
    errorfile 408 /etc/haproxy/errors/408.http
    errorfile 500 /etc/haproxy/errors/500.http
    errorfile 502 /etc/haproxy/errors/502.http
    errorfile 503 /etc/haproxy/errors/503.http
    errorfile 504 /etc/haproxy/errors/504.http

frontend ft_http
    bind *:80                                           # '*:' binds all IPv4 interfaces on port 80
    mode http
    http-request redirect scheme https code 301 unless { ssl_fc }  # '{ ... }' = inline anonymous ACL!

frontend ft_https
    bind *:443 ssl crt /etc/haproxy/certs/web.pem
    mode http
    http-request set-header X-Forwarded-Proto https
    http-request set-header X-Forwarded-For %[src]      # '%[...]' = sample fetch expression
    http-response set-header via-proxy web-lb.nusantara.id
    default_backend bk_web

backend bk_web
    mode http
    balance roundrobin
    option httpchk GET /healthz HTTP/1.1\r\nHost:\ web-lb.nusantara.id   # '\r\n' = CRLF; '\ ' = escaped space!
    http-check expect status 200
    server web-01 10.0.2.11:8080 check inter 3s fall 3 rise 2
    server web-02 10.0.2.12:8080 check inter 3s fall 3 rise 2
```


| Karakter / Token | Peran Sintaksis yang Tepat | Perangkap Umum |
| :--- | :--- | :--- |
| Baris Baru (`\n`) | **Terminator direktif** (HAProxy menggunakan **tanpa `;`**). | Menambahkan `;` di akhir baris menyebabkan kesalahan sintaksis (`unknown keyword` atau `invalid argument`)! |
| `{` dan `}` | **Pembatas ACL anonim sebaris** (`unless { ssl_fc }`). Harus ada spasi di dalam `{` dan `}`! | Menulis `{ssl_fc}` tanpa spasi di dalam kurung kurawal gagal menguraikan ACL; menggunakan `{}` di sekitar blok `frontend`/`backend` tidak valid. |
| `%[...]` | **Contoh pengambilan/ekspresi format log** (`%[src]` mengekstrak IPv4 klien). | Menulis `$remote_addr` (sintaks Nginx) mengirimkan teks literal `$remote_addr`! |
| `\r\n` dan `\ ` | **Lolos dari CRLF dan lolos dari ruang literal** di dalam `option httpchk`. | HAProxy memberi token pada ruang yang tidak lolos—melupakan `\ ` di `Host:\ web-lb.nusantara.id` akan membagi `Host:` dan `web-lb.nusantara.id` menjadi argumen terpisah! |
| `*:` | **Pengikatan IPv4 wildcard** (`*:80`, `*:443`). | Penulisan `listen 80;` (sintaks Nginx) tidak valid; HAProxy menggunakan `bind *:80`. |
| `:` | **1. pemisah `IP:port`** (`10.0.2.11:8080`). **2. Pembatas sandi OpenSSL** (`TLS_AES_128_...:TLS_AES_256_...`). | Menempatkan spasi di sekitar `:` dalam daftar sandi akan merusak konfigurasi TLS. |
| `#` | **Penanda komentar** (awal baris atau setelah spasi). | `#` sebaris di dalam regex atau string tanpa keluar dapat memotong baris. |
| Indentasi | **Hanya konvensi visual**; kata kunci bagian (`global`, `defaults`, `frontend`, `backend`) memulai cakupan baru tanpa memperhatikan spasi di depannya. | Indentasi yang menyesatkan dapat mengelabui manusia agar berpikir bahwa arahan tersebut termasuk dalam bagian sebelumnya. |

### 2. Tingkat Semantik: Siklus Hidup Parser, Cakupan, Prioritas & Keamanan
1. **Parser Lifecycle**: HAProxy mem-parsing `/etc/haproxy/haproxy.cfg` **dari atas ke bawah dalam sekali jalan**.
2. **Cakupan & Prioritas**:
   - `global`: Pengaturan seluruh proses (`user`, `chroot`, `stats socket`, TLS default).
   - `defaults`: Diwarisi **hanya oleh bagian `frontend`/`backend`/`listen` yang muncul *dibawah* itu** hingga blok `defaults` berikutnya. Menempatkan `frontend` *di atas* `defaults` melewatkan semua batas waktu!
   - Aturan `http-request` / `http-response`: Dievaluasi **dari atas ke bawah**; tindakan penghentian (`redirect`, `deny`) menghentikan evaluasi aturan lebih lanjut.
3. **Validasi & Muat Ulang/Mulai Ulang**:
   - Validasi dengan `sudo haproxy -c -f /etc/haproxy/haproxy.cfg`.
   - Muat ulang dengan `sudo systemctl reload haproxy` (`-Ws` + `-x /run/haproxy/admin.sock` `expose-fd listeners`) untuk handoff FD tanpa waktu henti.
4. **Keamanan**:
   - `chroot /var/lib/haproxy` + `user haproxy` membatasi proses pekerja.
   - `/etc/haproxy/certs/web.pem` harus `0640 root:haproxy` (jangan pernah `0644`).
   - `ssl-min-ver TLSv1.2 no-tls-tickets` menonaktifkan SSLv3/TLS 1.0/1.1 lama dan kunci tiket sesi statis.

##### Bedah Rekayasa Direktif Demi Direktif (`haproxy.cfg`)

1. **`stats socket /run/haproxy/admin.sock mode 660 level admin expose-fd listeners`**
   - **Apa yang dikontrol:** Membuat socket domain UNIX lokal untuk HAProxy Runtime API.
   - **Rincian parameter:**
     - `mode 660`: Menetapkan izin socket sehingga grup `haproxy` dapat berinteraksi dengannya tanpa akses root penuh.
     - `level admin`: Memberikan kontrol administratif penuh (mengaktifkan/menonaktifkan server backend, mengosongkan tabel state).
     - `expose-fd listeners`: Memungkinkan muat ulang tanpa waktu henti (zero-downtime reload via `systemctl reload haproxy`) dengan meneruskan file descriptor listening yang terbuka dari worker lama ke proses baru tanpa menjatuhkan paket TCP SYN klien.

2. **`mode http` (vs `mode tcp`)**
   - **Apa yang dikontrol:** Menentukan apakah HAProxy beroperasi sebagai proxy stream Layer 4 TCP atau reverse proxy Layer 7 HTTP.
   - **Makna operasional:** Dalam `mode http`, HAProxy melakukan buffering dan mem-parsing baris permintaan serta header HTTP. Ini memungkinkan perutean URL Layer 7, manipulasi header (`X-Forwarded-For`), pemeriksaan kesehatan HTTP, dan terminasi TLS.
   - **Efek kegagalan:** Jika disetel ke `mode tcp`, direktif seperti `http-request`, `http-response`, dan `httpchk` memicu error sintaksis fatal saat validasi konfigurasi.

3. **`timeout connect 5s`, `timeout client 50s`, `timeout server 50s`**
   - **Apa yang dikontrol:** Waktu tunggu batas siklus hidup koneksi.
   - **Makna operasional:**
     - `timeout connect 5s`: Durasi maksimum yang diizinkan untuk membangun 3-way handshake TCP dengan node backend (`web-01`, `web-02`).
     - `timeout client 50s`: Batas waktu ketidakaktifan saat menunggu transmisi data dari klien.
     - `timeout server 50s`: Batas waktu ketidakaktifan saat menunggu byte respons dari server backend.
   - **Efek kegagalan:** Menghilangkan timeout menghasilkan error validasi fatal pada HAProxy modern: `parsing [/etc/haproxy/haproxy.cfg:...]: 'timeout connect' missing in defaults/proxy`.

4. **`http-request redirect scheme https code 301 unless { ssl_fc }`**
   - **Apa yang dikontrol:** Aturan peningkatan HTTPS otomatis pada frontend port 80.
   - **Mekanisme:** Memeriksa sampel fetch `ssl_fc` (koneksi depan menggunakan SSL). Jika bernilai salah, HAProxy segera mengembalikan respons HTTP `301 Moved Permanently` yang mengarahkan klien ke skema URI `https://`.

5. **`bind *:443 ssl crt /etc/haproxy/certs/web.pem`**
   - **Apa yang dikontrol:** Socket listening TLS pada port 443 di seluruh antarmuka IPv4.
   - **Persyaratan bundel PEM:** HAProxy mengharuskan sertifikat server, intermediate chain, dan private key digabungkan menjadi satu file `.pem` (`cat server.crt intermediate.crt server.key > web.pem`).
   - **Perangkap izin:** Izin file harus mengizinkan pengguna non-privilege `haproxy` untuk membaca bundel tersebut (`0640 root:haproxy`).

6. **`balance roundrobin`**
   - **Apa yang dikontrol:** Algoritma distribusi beban lalu lintas di seluruh server backend.
   - **Mekanisme operasional:** Mendistribusikan permintaan HTTP masuk secara berurutan ke seluruh server UP yang tersedia sebanding dengan nilainya `weight` (default `1`). State bersifat dinamis dan mendukung penyesuaian bobot secara real-time tanpa perlu me-restart proses.

7. **`option httpchk GET /healthz HTTP/1.1\r\nHost:\ web-lb.nusantara.id`**
   - **Apa yang dikontrol:** Pemantauan kesehatan aktif Layer 7.
   - **Batasan operasional:** Mengirimkan baris permintaan eksplisit HTTP/1.1 dan header `Host:` yang diakhiri dengan CRLF (`\r\n`). Perhatikan spasi literal yang lolos (`\ `) antara `Host:` dan nama host—tanpa karakter escape ini, parser baris HAProxy memecah argumen dan gagal.

8. **`server web-01 10.0.2.11:8080 check inter 3s fall 3 rise 2`**
   - **Apa yang dikontrol:** Pendaftaran anggota pool server backend dan parameter pemeriksaan kesehatan.
   - **Rincian parameter:**
     - `check`: Mengaktifkan pemeriksaan kesehatan aktif menggunakan `option httpchk`.
     - `inter 3s`: Mengirim pemeriksaan kesehatan setiap 3 detik.
     - `fall 3`: Menandai server DOWN hanya setelah 3 kegagalan berturut-turut (9 detik), menghindari failover prematur saat gangguan sesaat.
     - `rise 2`: Membutuhkan 2 respons sukses berturut-turut sebelum mengembalikan server yang pulih ke rotasi aktif.

---

#### Variasi Bermakna & Pemecahan Masalah

- **Session Stickiness:** Untuk mengunci sesi klien ke server backend yang sama, tambahkan `cookie SERVERID insert indirect nocache` pada backend dan `cookie web-01` pada setiap baris server.
- **Failover / Server Cadangan:** Menambahkan `backup` ke `server web-02 ... backup` menetapkannya sebagai server siaga yang hanya menerima lalu lintas jika `web-01` berstatus DOWN.

| Pola Kesalahan Konfigurasi | Jenis Kegagalan | Error / Gejala Diagnostik yang Teramati | Akar Masalah & Perbaikan Tepat |
| :--- | :--- | :--- | :--- |
| Tanda titik koma di akhir baris (`bind *:80;`) | Error Sintaksis | `[ALERT] ...: error detected while parsing : unknown keyword 'bind *:80;'` | Kebiasaan sintaksis titik koma Nginx. Perbaikan: Hapus semua tanda `;` di akhir baris pada konfigurasi HAProxy. |
| Private key hilang dalam bundel `.pem` | Kegagalan Pemuatan TLS | `cannot load certificate ... unable to load SSL private key` | Hanya sertifikat yang disalin ke `web.pem`. Perbaikan: Tambahkan private key: `cat server.key >> /etc/haproxy/certs/web.pem`. |
| Spasi tanpa escape dalam `option httpchk` | Kegagalan Probe (400) | Backend ditandai DOWN (`Layer7 wrong status: 400`); log error menunjukkan permintaan HTTP tidak valid. | Parser baris memecah argumen `Host:`. Perbaikan: Gunakan spasi ber-escape: `Host:\ web-lb.nusantara.id`. |
| `frontend` ditempatkan sebelum `defaults` | Kehilangan Nilai Default | Warning: `no timeout set in frontend/backend; connections will never expire` | Hierarki parsing satu arah atas ke bawah. Perbaikan: Pindahkan blok `defaults` di atas semua blok `frontend` dan `backend`. |

---

## I. Implementasi Terpandu

Lakukan semua langkah pada **`web-lb.nusantara.id` (`10.0.2.10`, `vmbr4` DMZ)**.

### Pelajaran 1: Instal HAProxy dan `socat`

```bash
sudo apt-get update
sudo apt-get install -y haproxy socat curl
```


### Pelajaran 2: Mempersiapkan `web.pem` untuk Penghentian TLS
> [!PENTING]
> **Pemesanan & Izin PEM**: HAProxy mengharapkan sertifikat daun **pertama** dan kunci pribadi tidak terenkripsi **kedua** di dalam `/etc/haproxy/certs/web.pem`. Lindungi dengan `0640 root:haproxy` sehingga pengguna `haproxy` yang tidak mempunyai hak istimewa dapat membacanya sementara pengguna lokal lainnya tidak bisa.

Buat direktori sertifikat terbatas:

```bash
sudo install -d -o root -g haproxy -m 0750 /etc/haproxy/certs
```

Gabungkan sertifikat `web-lb.nusantara.id` (ditandatangani oleh Nusantara Root CA) dan kunci pribadinya ke dalam `/etc/haproxy/certs/web.pem`:

```bash
# Replace source paths with your actual PKI artifact paths from earlier milestones
sudo sh -c 'cat /etc/ssl/nusantara/web.crt /etc/ssl/nusantara/web.key > /etc/haproxy/certs/web.pem'
sudo chown root:haproxy /etc/haproxy/certs/web.pem
sudo chmod 0640 /etc/haproxy/certs/web.pem
```

*(Jika Anda belum memiliki `web.crt`/`web.key` yang di-stage pada `web-lb`, salin dari host CA Anda terlebih dahulu, atau buat sementara sertifikat pengujian yang ditandatangani sendiri untuk validasi lab dan ganti dengan sertifikat yang ditandatangani CA Nusantara.)*

### Pelajaran 3: Menulis `/etc/haproxy/haproxy.cfg`
Cadangkan konfigurasi stok dan terapkan konfigurasi baru:

```bash
sudo cp /etc/haproxy/haproxy.cfg /etc/haproxy/haproxy.cfg.bak
```

Tulis `/etc/haproxy/haproxy.cfg` menggunakan konfigurasi persis dari **Bagian H**.

### Pelajaran 4: Validasi, Aktifkan, dan Mulai HAProxy

```bash
sudo haproxy -c -f /etc/haproxy/haproxy.cfg
sudo systemctl enable --now haproxy
sudo systemctl reload haproxy
```


---

## J. Verifikasi

### 1. Port Mendengarkan (`:80` dan `:443`)

```bash
sudo ss -tlnp | grep haproxy
```

Diharapkan: `0.0.0.0:80` dan `0.0.0.0:443` dimiliki oleh `haproxy`.

### 2. Pemeriksaan Pengalihan HTTP-ke-HTTPS (`:80` → `:443`)

```bash
curl -I http://10.0.2.10/
```

Diharapkan:

```http
HTTP/1.1 301 Moved Permanently
content-length: 0
location: https://10.0.2.10/
```


### 3. Penghentian TLS, Header `via-proxy`, dan Verifikasi Round-Robin
Jalankan beberapa permintaan terhadap `https://web-lb.nusantara.id/` (menggunakan `--cacert` dengan Nusantara Root CA, atau `-k` jika pengujian dengan IP):

```bash
for i in 1 2 3 4; do
  echo "=== Request $i ==="
  curl -sk -i https://10.0.2.10/ | grep -E "HTTP/|via-proxy|Hello from"
done
```

Output bergantian yang diharapkan:

```text
=== Request 1 ===
HTTP/1.1 200 OK
via-proxy: web-lb.nusantara.id
  <h1>Hello from web-01</h1>
=== Request 2 ===
HTTP/1.1 200 OK
via-proxy: web-lb.nusantara.id
  <h1>Hello from web-02</h1>
=== Request 3 ===
HTTP/1.1 200 OK
via-proxy: web-lb.nusantara.id
  <h1>Hello from web-01</h1>
=== Request 4 ===
HTTP/1.1 200 OK
via-proxy: web-lb.nusantara.id
  <h1>Hello from web-02</h1>
```


### 4. Status Cek Kesehatan Aktif

```bash
echo "show stat" | sudo socat stdio /run/haproxy/admin.sock | cut -d, -f1,2,18
```

Diharapkan:

```text
bk_web,web-01,UP
bk_web,web-02,UP
bk_web,BACKEND,UP
```


---

## K. Injeksi Kegagalan

### Kesalahan 1: Simulasi Kegagalan Node Backend (`web-02` Turun)
1. **Injeksi:** Pada **`web-02` (`10.0.2.12`)**, hentikan Nginx:
   ```bash
   sudo systemctl stop nginx
   ```
2. **Amati (dalam ~9 detik, `3s * 3` memeriksa):** Di `web-lb`, periksa statistik dan log HAProxy:
   ```bash
   echo "show stat" | sudo socat stdio /run/haproxy/admin.sock | grep bk_web | cut -d, -f1,2,18
   sudo tail -n 10 /var/log/haproxy.log
   ```
   `web-02` bertransisi ke `DOWN`. Jalankan 4 permintaan `curl`:
   ```bash
   for i in 1 2 3 4; do curl -sk https://10.0.2.10/ | grep "Hello from"; done
   ```
   Semua 4 permintaan mengembalikan `Hello from web-01` tanpa kesalahan klien.
3. **Pulihkan:** Pada `web-02`, jalankan `sudo systemctl start nginx`. Dalam ~6 detik (pemeriksaan `3s * 2`), `web-02` bertransisi kembali ke `UP` dan round-robin dilanjutkan.

### Kesalahan 2: Semua Backend Turun (`503 Service Unavailable`)
1. **Injeksi:** Hentikan `nginx` pada `web-01` dan `web-02`.
2. **Perhatikan:** `curl -sk -i https://10.0.2.10/` mengembalikan `HTTP/1.1 503 Service Unavailable` (dilayani oleh `errorfile 503` HAProxy).
3. **Pulihkan:** Mulai `nginx` di `web-01` dan `web-02`.

### Kesalahan 3: Urutan Salah atau Kunci Hilang di `web.pem`
1. **Inject:** Hilangkan kunci pribadi dari `web.pem` dan jalankan `sudo haproxy -c -f /etc/haproxy/haproxy.cfg`.
2. **Perhatikan:** `[ALERT] ... parsing [/etc/haproxy/haproxy.cfg:32] : 'bind *:443' : unable to load SSL private key from PEM file '/etc/haproxy/certs/web.pem'.`
3. **Pulihkan:** Bangun kembali `web.pem` dengan sertifikat dan kunci, lalu verifikasi `0640 root:haproxy`.

---

## L. Pemecahan Masalah

1. **Pemeriksaan Konfigurasi:** `sudo haproxy -c -f /etc/haproxy/haproxy.cfg`
2. **Layanan & Jurnal:** `systemctl status haproxy` dan `journalctl -u haproxy -n 30 --no-pager`
3. **Status Soket:** `sudo ss -tlnp | grep -E ':80|:443'`
4. **Kesehatan Backend:** `echo "show stat" | sudo socat stdio /run/haproxy/admin.sock | cut -d, -f1,2,18,37` (bidang 37 menunjukkan `check_status` seperti `L7OK` atau `L4CON`)
5. **Isolasi Backend Langsung:** Uji `curl -i http://10.0.2.11:8080/healthz` langsung dari `web-lb` untuk memisahkan kegagalan jaringan/backend dari masalah konfigurasi HAProxy.
6. **Pemeriksaan Jabat Tangan TLS:** `openssl s_client -connect 10.0.2.10:443 -servername web-lb.nusantara.id`

---

## M. Periksa Pengetahuan

1. *(Level 1)* Apa saja tiga arahan batas waktu wajib di bagian `defaults` HAProxy, dan mengapa HAProxy memperingatkan atau gagal tanpa arahan tersebut?
2. *(Level 2)* Mengapa `/etc/haproxy/certs/web.pem` harus berisi sertifikat dan kunci pribadi, dan izin apa yang harus dimilikinya?
3. *(Level 3)* Dengan `inter 3s fall 3 rise 2`, berapa detik yang diperlukan agar backend yang gagal ditandai `DOWN`, dan berapa detik untuk kembali ke `UP`?
4. *(Level 4)* Mengapa `curl -I http://10.0.2.10/` mengembalikan `301` meskipun `web-01` dan `web-02` dihentikan?
5. *(Level 5)* Jelaskan bagaimana `expose-fd listeners` di `stats socket` memungkinkan pemuatan ulang tanpa waktu henti selama `systemctl reload haproxy`.

---

## N. Tantangan Praktis

1. Alihkan pengalihan HTTP-ke-HTTPS ke `302` untuk sementara, verifikasi dengan `curl -I http://10.0.2.10/`, lalu pulihkan `301`.
2. Konfigurasikan HAProxy sehingga `https://web-lb.nusantara.id/haproxy-stats` (atau port internal saja `:8404`) memperlihatkan dasbor statistik HTML bawaan (`stats enable`, `stats uri /haproxy-stats`), dan pastikan kedua backend tampak hijau (`UP`).

---

## O. Kriteria Penerimaan

- [ ] `haproxy` aktif dan diaktifkan pada `web-lb.nusantara.id` (`10.0.2.10`).
- [ ] `http://10.0.2.10/` mengembalikan `301` (atau `302`) yang dialihkan ke `https://10.0.2.10/`.
- [ ] `https://10.0.2.10/` mengakhiri TLS menggunakan `/etc/haproxy/certs/web.pem` (`0640 root:haproxy`).
- [ ] Tanggapan dari `https://10.0.2.10/` menyertakan header `via-proxy: web-lb.nusantara.id`.
- [ ] Permintaan berulang bergantian antara `Hello from web-01` dan `Hello from web-02`.
- [ ] Menghentikan `nginx` di `web-02` menyebabkan HAProxy menandai `web-02` `DOWN` dan merutekan 100% permintaan ke `web-01` tanpa kesalahan.

---

## P. Bacaan Lebih Lanjut

- Panduan Konfigurasi HAProxy 2.6: <https://docs.haproxy.org/2.6/configuration.html>
- API Waktu Proses HAProxy (`show stat`, `set server`): <https://docs.haproxy.org/2.6/management.html>
- Generator Konfigurasi SSL Mozilla (HAProxy): <https://ssl-config.mozilla.org/>
- RFC 9110 — Semantik HTTP (Kode Status 301, 302, 503): <https://www.rfc-editor.org/rfc/rfc9110>
