---
i18n:
  source: laboratories/experiments/lab-09-nginx-haproxy-load-balancing.md
  source_hash: 950c623b57e4
  status: translated
---

# Lab 09: Penghentian TLS HAProxy, Pemeriksaan Kesehatan, dan Backend Nginx Reverse-Proxy / FastCGI

## 1. Tujuan

Rancang tumpukan pengiriman web dua tingkat dengan **HAProxy** yang melakukan penghentian TLS (`443/tcp`), pengalihan HTTP-ke-HTTPS (`80/tcp`), pemeriksaan kesehatan Layer-7 aktif, dan injeksi header `X-Forwarded-For` di dua node backend **Nginx + PHP-FPM** (`web01`, `web02`). Konfigurasikan Nginx di backend untuk mempercayai `X-Forwarded-For` melalui `ngx_http_realip_module`, melayani aset statis secara langsung, dan memproksi permintaan dinamis ke PHP-FPM melalui soket domain Unix. Terakhir, masukkan dan diagnosis kegagalan pemeriksaan kesehatan backend, kesalahan soket/izin FastCGI, dan kondisi `502 Bad Gateway` / `503 Service Unavailable`.

---

## 2. Pengetahuan yang Dibutuhkan

- **HTTP & Reverse Proxy**: HTTP/1.1 vs HTTP/2, `X-Forwarded-For`, `X-Forwarded-Proto`, pelestarian header `Host`, semantik status `502`/`503`/`504`.
- **Load Balancing Algorithms**: Round-robin, koneksi paling sedikit, sesi melekat vs backend tanpa kewarganegaraan, health check aktif vs pasif.
- **Arsitektur FastCGI**: Nginx `fastcgi_pass` ke soket PHP-FPM Unix vs soket TCP, `SCRIPT_FILENAME`, izin soket.
- **Penghentian TLS**: Paket PEM gabungan (`cert + chain + key`) yang dibutuhkan oleh HAProxy.

---

## 3. Prasyarat

- Tiga VM (atau host LXC/namespace jaringan): `lb01.sea.lab`, `web01.sea.lab`, dan `web02.sea.lab`.
- Gabungan bundel PEM `/etc/haproxy/certs/app.sea.lab.pem` (berisi sertifikat server, rantai perantara/CA, dan kunci pribadi) dengan SAN `DNS:app.sea.lab`.
- CA internal dipercaya pada klien pengujian (`app01.sea.lab` atau `lb01` itu sendiri).

---

## 4. Lingkungan

| Komponen | Spesifikasi |
| :--- | :--- |
| **Virtualisasi** | KVM/QEMU + libvirt |
| **OS** | Debian 12 (Kutu Buku) / Ubuntu 24.04 LTS |
| **Penyeimbang Beban** | `haproxy` 2.6+ (`lb01.sea.lab`) |
| **Backend Web** | `nginx` + `php-fpm` (`web01.sea.lab`, `web02.sea.lab`) |
| **Hitung** | 1 vCPU, 1 GB RAM per VM |

> [!CATATAN]
> **Perbedaan Distribusi**: Debian/Ubuntu menjalankan Nginx dan PHP-FPM sebagai `www-data` dengan soket PHP-FPM di bawah `/run/php/php8.2-fpm.sock` (tergantung versi). RHEL/Rocky 9 menjalankan Nginx sebagai `nginx`, PHP-FPM sebagai `apache` (atau `nginx` jika dikonfigurasi di `/etc/php-fpm.d/www.conf`), dan menerapkan boolean SELinux `httpd_can_network_connect`.

---

## 5. Topologi Jaringan

```mermaid
flowchart LR
    CLI["Client<br/>10.20.20.10<br/>app01.sea.lab"]
    LB["lb01.sea.lab<br/>10.20.10.40<br/>HAProxy :80 / :443 (TLS) / :8404 (Stats)"]
    W1["web01.sea.lab<br/>10.20.10.41<br/>Nginx :80 <-> PHP-FPM Unix Socket"]
    W2["web02.sea.lab<br/>10.20.10.42<br/>Nginx :80 <-> PHP-FPM Unix Socket"]

    CLI -->|"HTTPS :443 (TLS 1.2/1.3)"| LB
    LB -->|"HTTP :80 + X-Forwarded-For"| W1
    LB -->|"HTTP :80 + X-Forwarded-For"| W2
    LB -.->|"GET /healthz every 3s"| W1
    LB -.->|"GET /healthz every 3s"| W2
```

```text
                    +------------------+
                    |   lb01.sea.lab   |
Client (HTTPS :443)-+  10.20.10.40     |
                    |  HAProxy TLS     |
                    +----+--------+----+
                         |        |
          HTTP :80       |        |      HTTP :80
     +-------------------+        +-------------------+
     v                                                v
+--------------------+                       +--------------------+
|   web01.sea.lab    |                       |   web02.sea.lab    |
|   10.20.10.41      |                       |   10.20.10.42      |
| Nginx -> PHP-FPM   |                       | Nginx -> PHP-FPM   |
+--------------------+                       +--------------------+
```


---

## 6. Paket Pengalamatan & Penamaan IP

| Nama Host (FQDN) | Alamat IPv4 | Peran |
| :--- | :--- | :--- |
| `lb01.sea.lab` (`app.sea.lab`) | `10.20.10.40/24` | HAProxy TLS Terminator & L7 Load Balancer |
| `web01.sea.lab` | `10.20.10.41/24` | Nginx + PHP-FPM Backend 1 |
| `web02.sea.lab` | `10.20.10.42/24` | Nginx + PHP-FPM Backend 2 |
| `app01.sea.lab` | `10.20.20.10/24` | Client (`curl`, `ab`/`hey`) |

---

## 7. Status Sistem Awal

- Semua node memiliki konektivitas L3 dan menyelesaikan `app.sea.lab` ke `10.20.10.40`.
- `app.sea.lab.pem` dipentaskan di `lb01.sea.lab` di `/etc/haproxy/certs/app.sea.lab.pem` (`chmod 0600`, dimiliki oleh `root:root`).
- Belum ada server web yang diinstal pada `web01` atau `web02`.

---

## 8. Tugas Implementasi

### Tugas 1: Konfigurasikan Backend Nginx + PHP-FPM (`web01` dan `web02`)

Execute on **both** `web01.sea.lab` and `web02.sea.lab`:

1. Instal Nginx dan PHP-FPM:
   ``` pesta
   sudo pembaruan apt-get
   sudo apt-get install -y nginx php-fpm
   ```
2. Buat root web `/var/www/app` dengan titik akhir PHP yang melaporkan nama host backend dan IP klien (`X-Forwarded-For` diselesaikan melalui `real_ip`), ditambah titik akhir `/healthz` yang ringan:
   ``` pesta
   sudo mkdir -p /var/www/app
   ```
   Buat `/var/www/app/index.php`:
   ```php
   <?php
   header('Tipe Konten: aplikasi/json');
   gema json_encode([
       'backend' => gethostname(),
       'client_ip' => $_SERVER['REMOTE_ADDR'],
       'x_forwarded_for' => $_SERVER['HTTP_X_FORWARDED_FOR'] ?? batal,
       'x_forwarded_proto' => $_SERVER['HTTP_X_FORWARDED_PROTO'] ?? batal,
   ], JSON_PRETTY_PRINT) . "\N";
   ```
   Buat `/var/www/app/healthz`:
   ```teks
   Oke
   ```
   Tetapkan kepemilikan:
   ``` pesta
   sudo chown -R www-data:www-data /var/www/app
   ```
3. Konfigurasikan `/etc/nginx/sites-available/app.conf` (perhatikan jalur soket PHP-FPM sebenarnya di `/run/php/`):
   ```nginx.dll
   pelayan {
       dengarkan 80 default_server;
       nama_server app.sea.lab _;

       root /var/www/aplikasi;
       indeks indeks.php indeks.html;

       # Percayai HAProxy untuk IP klien nyata
       set_real_ip_dari 20.10.10.40;
       real_ip_header X-Diteruskan-Untuk;
       real_ip_recursive aktif;

       lokasi = /kesehatanz {
           access_log off;
           default_type teks/polos;
           coba_files /kesehatanz =404;
       }

       lokasi / {
           coba_files $uri $uri/ /index.php?$query_string;
       }

       lokasi ~ \.php$ {
           sertakan cuplikan/fastcgi-php.conf;
           fastcgi_pass unix:/run/php/php-fpm.sock;
       }
   }
   ```
   *(Verifikasi `ls /run/php/`—di Debian 12 dengan PHP 8.2, `/run/php/php-fpm.sock` adalah symlink ke `php8.2-fpm.sock`.)*

Aktifkan situs, validasi, dan muat ulang:
   ``` pesta
   sudo rm -f /etc/nginx/sites-enabled/default
   sudo ln -s /etc/nginx/sites-available/app.conf /etc/nginx/sites-enabled/app.conf
   sudo nginx -t
   sudo systemctl aktifkan --sekarang php*-fpm nginx
   sudo systemctl muat ulang nginx
   ```

### Tugas 2: Konfigurasi HAProxy di `lb01.sea.lab`

1. Instal HAProxy:
   ``` pesta
   sudo pembaruan apt-get
   sudo apt-get install -y haproxy
   ```
2. Konfigurasikan `/etc/haproxy/haproxy.cfg`:
   ```haproksi
   global
       log /dev/log lokal0
       log /dev/log pemberitahuan local1
       chroot /var/lib/haproxy
       statistik soket /run/haproxy/admin.sock mode 660 level admin mengekspos-fd pendengar
       batas waktu statistik 30 detik
       haproksi pengguna
       haproksi kelompok
       daemon
       ssl-default-bind-options ssl-min-ver TLSv1.2 no-tls-tiket
       ssl-default-bind-ciphersuites TLS_AES_128_GCM_SHA256:TLS_AES_256_GCM_SHA384:TLS_CHACHA20_POLY1305_SHA256

   default
       mencatat global
       modus http
       pilihan httplog
       opsi jangan lognull
       opsi meneruskan kecuali 127.0.0.0/8
       batas waktu koneksi 5 detik
       klien batas waktu 30 detik
       server batas waktu 30 detik

   bagian depan http_in
       ikat *:80
       skema pengalihan permintaan http kode https 301 kecuali { ssl_fc }

   bagian depan https_in
       ikat *:443 ssl crt /etc/haproxy/certs/app.sea.lab.pem alpn h2,http/1.1
       http-permintaan set-header X-Forwarded-Proto https
       default_backend web_backends

   web_backends.backend
       keseimbangan roundrobin
       opsi httpchk DAPATKAN /healthz HTTP/1.1
       http-periksa kirim hdr Host app.sea.lab
       http-periksa mengharapkan status 200
       server web01 10.20.10.41:80 periksa antar 3s musim gugur 2 naik 2
       server web02 10.20.10.42:80 periksa antar 3s musim gugur 2 naik 2

dengarkan statistik
       ikat 10.20.10.40:8404
       modus http
       statistik diaktifkan
       statistik uri /statistik
       penyegaran statistik 5 detik
   ```
3. Validasi dan mulai HAProxy:
   ``` pesta
   sudo haproxy -c -f /etc/haproxy/haproxy.cfg
   sudo systemctl aktifkan --sekarang haproxy
   ```

---

## 9. Perilaku yang Diharapkan

- Permintaan HTTP ke `http://app.sea.lab` menerima pengalihan `301 Moved Permanently` ke `https://app.sea.lab`.
- Permintaan HTTPS ke `https://app.sea.lab` bergantian antara `web01` dan `web02` (`roundrobin`), dan `client_ip` dalam respons JSON mencerminkan IP klien sebenarnya (`10.20.20.10`) dan bukan `10.20.10.40`.
- Menghentikan Nginx di `web01` menyebabkan HAProxy menandai `web01` `DOWN` dalam ~6 detik (`inter 3s` × `fall 2`) dan merutekan 100% lalu lintas ke `web02` tanpa membatalkan permintaan.

---

## 10. Prosedur Verifikasi

Dari `app01.sea.lab`:

1. **Verifikasi pengalihan HTTP-ke-HTTPS**:
   ``` pesta
   ikal -I http://app.sea.lab
   # Diharapkan: HTTP/1.1 301 Dipindahkan Secara Permanen, Lokasi: https://app.sea.lab/
   ```
2. **Verifikasi penyeimbangan beban dan pelestarian `X-Forwarded-For`**:
   ``` pesta
   untuk saya dalam 1 2 3 4; lakukan curl -s https://app.sea.lab/; selesai
   ```
   Output bergantian yang diharapkan:
   ``` json
   {
       "bagian belakang": "web01",
       "client_ip": "10.20.20.10",
       "x_forwarded_for": "20.10.20.10",
       "x_forwarded_proto": "https"
   }
   {
       "bagian belakang": "web02",
       "client_ip": "10.20.20.10",
       "x_forwarded_for": "20.10.20.10",
       "x_forwarded_proto": "https"
   }
   ```
3. **Verifikasi statistik HAProxy & soket runtime**:
   ``` pesta
   gema "tampilkan status" | sudo socat stdio /run/haproxy/admin.sock | potong -d, -f1,2,18
   # Diharapkan: web_backends,web01,UP dan web_backends,web02,UP
   ```

---

## 11. Skenario Kegagalan yang Disengaja

### Kegagalan 1: Kegagalan Pemeriksaan Kesehatan Backend (`503 Service Unavailable`)
- **Injeksi**: Pada `web01` dan `web02`, ganti nama `/var/www/app/healthz` menjadi `/var/www/app/healthz.disabled` (atau ubah `http-check expect status 204` menjadi `haproxy.cfg`).
- **Gejala**: Dalam 6 detik, HAProxy menandai kedua backend `DOWN (L7STS/404)`. Klien menerima `HTTP/1.1 503 Service Unavailable` (`No server is available to handle this request.`).
- **Alur Kerja Diagnostik**:
  1. Periksa status backend HAProxy: `echo "show stat" | sudo socat stdio /run/haproxy/admin.sock | cut -d, -f1,2,18,37`.
  2. Periksa `/var/log/haproxy.log` (`Server web_backends/web01 is DOWN, reason: Layer7 wrong status, code: 404`).
  3. Lakukan pemeriksaan kesehatan backend langsung dari `lb01`: `curl -i -H "Host: app.sea.lab" http://10.20.10.41/healthz`.
  4. Pulihkan `/var/www/app/healthz` dan verifikasi status `UP` setelah `rise 2` (6 detik).

### Kegagalan 2: Soket Nginx FastCGI / Kesalahan Izin (`502 Bad Gateway`)
- **Injeksi**: Pada `web01`, hentikan `php*-fpm` ATAU ubah `fastcgi_pass unix:/run/php/php-fpm.sock;` ke jalur yang tidak ada `/run/php/wrong.sock;`, ATAU `chmod 0600 /run/php/php*-fpm.sock` milik `root:root`.
- **Gejala**: Permintaan yang dialihkan ke `web01` menghasilkan `502 Bad Gateway` sementara `/healthz` masih mengembalikan `200 OK` (sehingga HAProxy mempertahankan `web01` `UP`!). Setengah dari semua permintaan klien gagal dengan `502`.
- **Alur Kerja Diagnostik**:
  1. Perhatikan lolosnya `/healthz` karena Nginx menyajikan file statis secara langsung tanpa PHP-FPM.
  2. Periksa `/var/log/nginx/error.log` di `web01`:
     `connect() to unix:/run/php/php-fpm.sock failed (13: Permission denied)` atau `(2: No such file or directory) while connecting to upstream`.
  3. Verifikasi `ls -l /run/php/` dan `systemctl status php*-fpm`.
  4. Perbaiki jalur/izin soket (`listen.owner = www-data`, `listen.group = www-data`, `listen.mode = 0660` di `/etc/php/*/fpm/pool.d/www.conf`) dan muat ulang.

---

## 12. Pemecahan masalah

1. **Konfigurasi & Log HAProxy**: `sudo haproxy -c -f /etc/haproxy/haproxy.cfg`, `journalctl -u haproxy -f`, `/var/log/haproxy.log`.
2. **Soket Waktu Proses HAProxy**: `echo "show servers state" | sudo socat stdio /run/haproxy/admin.sock`.
3. **Log & Konfigurasi Nginx**: `sudo nginx -T`, `/var/log/nginx/error.log`, `/var/log/nginx/access.log`.
4.**PHP-FPM**: `sudo systemctl status php*-fpm`, `/var/log/php*-fpm.log`, `ss -xlnp | grep php`.

---

## 13. Bersihkan dan Reset

- **Pada `lb01.sea.lab`**: `sudo systemctl stop haproxy && sudo apt-get purge -y haproxy && sudo rm -rf /etc/haproxy`
- **Pada `web01` & `web02`**: `sudo systemctl stop nginx php*-fpm && sudo apt-get purge -y nginx php*-fpm && sudo rm -rf /var/www/app /etc/nginx/sites-available/app.conf`

---

## 14. Tantangan Penyuluhan

1. **Pemeriksaan Kesehatan Mendalam**: Ubah `/healthz` menjadi skrip PHP (`/healthz.php`) yang memverifikasi PHP-FPM aktif sehingga HAProxy secara otomatis menguras `web01` jika FastCGI gagal.
2. **VIP Ketersediaan Tinggi (`keepalived`)**: Terapkan `lb02.sea.lab` dengan VRRP (`keepalived`) berbagi VIP `10.20.10.45` di seluruh `lb01` dan `lb02`.
3. **Pembatasan Tarif & Header Keamanan**: Tambahkan pembatas tarif tabel stick HAProxy (`http-request deny deny_status 429 if { sc_http_req_rate(0) gt 50 }`) dan header HSTS.
