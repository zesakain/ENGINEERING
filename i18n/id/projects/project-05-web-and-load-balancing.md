---
i18n:
  source: projects/project-05-web-and-load-balancing.md
  source_hash: 5105b453770b
  status: translated
---

# Proyek 05: Infrastruktur Web dan Beban Seimbang

**Tahap**: Tahap 4 — Jaringan Inti & Layanan Infrastruktur  
**Prasyarat**: `F7`, `F4`, Proyek 02–03  
**Tingkat Kompetensi Target**: Tingkat 3–4 (Proksi Terbalik, Penghentian TLS, & Kontrol Lalu Lintas)

---

## 1. Persyaratan

### 1.1 Persyaratan Fungsional
- **FR-1 (Penyeimbang Beban — HAProxy)**:
  - Terapkan HAProxy di `lb-01.corp.example.internal` (`10.20.1.130` di `VLAN 30 DMZ`).
  - Hentikan **HTTPS** (TCP/443) menggunakan sertifikat `Example Issuing CA` (`SAN: www.example.com, app.example.com`) dan alihkan semua lalu lintas HTTP (TCP/80) ke HTTPS (`301 Moved Permanently`).
  - Permintaan keseimbangan beban di dua node web/aplikasi backend (`web-01`: `10.20.1.135`, `web-02`: `10.20.1.136`) menggunakan `roundrobin` atau `leastconn` dengan pemeriksaan kesehatan HTTP aktif (`option httpchk GET /healthz`).
  - Menyuntikkan header `X-Forwarded-For` dan `X-Forwarded-Proto: https`, dan klien yang melanggar batas tarif menggunakan HAProxy `stick-table` (`http_req_rate(10s) > 20` $\rightarrow$ `429 Too Many Requests`).
  - Mengekspos metrik atau soket statistik HAProxy Prometheus (`/run/haproxy/admin.sock`) terbatas pada `MGMT` (`VLAN 10`).
- **FR-2 (Tingkat Web & Aplikasi — Nginx + PHP-FPM)**:
  - Deploy Nginx pada layanan `web-01` dan `web-02`:
    1. Host virtual statis (`www.example.com`) dengan kompresi gzip/brotli dan header keamanan (`Strict-Transport-Security`, `X-Content-Type-Options`, `X-Frame-Options`).
    2. Aplikasi PHP dinamis (`app.example.com`) melalui **FastCGI** ke soket UNIX `php-fpm` lokal (`/run/php/php-fpm.sock`).
    3. Titik akhir `/healthz` yang ringan mengembalikan `200 OK` hanya ketika Nginx dan `php-fpm` sehat.
  - Konfigurasikan Nginx `set_real_ip_from 10.20.1.130; real_ip_header X-Forwarded-For;` sehingga log akses backend mencatat IP klien sebenarnya, bukan IP penyeimbang beban.

### 1.2 Persyaratan Non-Fungsional
- **NFR-1 (Pengurasan Backend Tanpa Waktu Henti)**: Menghentikan rotasi `web-01` (menghentikan Nginx atau menggagalkan `/healthz`) harus secara otomatis mengalirkan lalu lintas ke `web-02` dalam waktu $\le 6$ detik tanpa memutuskan koneksi klien yang aktif.
- **NFR-2 (Tingkat TLS)**: Hanya menerapkan TLS 1.2/1.3, rangkaian sandi AEAD yang kuat, dan header OCSP/HSTS.

---

## 2. Kendala

- **Isolasi Backend**: `web-01` dan `web-02` hanya boleh menerima lalu lintas HTTP/HTTPS dari `lb-01` (`10.20.1.130`), yang diterapkan melalui firewall host lokal (`nftables`) di node web.
- **Tanpa Buffer Tanpa Batas**: Batas waktu `client_max_body_size` dan FastCGI harus dibatasi secara eksplisit untuk memitigasi serangan slowloris/kehabisan sumber daya.

---

## 3. Arsitektur

```mermaid
flowchart LR
    CLIENT["External / CORP Client"] -->|HTTPS :443| GW["gw-edge-01 (DNAT :443)"]
    GW -->|TCP :443| LB["lb-01 (10.20.1.130)<br/>HAProxy TLS Termination<br/>Stick-Table Rate Limit"]

    LB -->|"HTTP/HTTPS + X-Forwarded-For<br/>httpchk GET /healthz"| WEB1["web-01 (10.20.1.135)<br/>Nginx + PHP-FPM"]
    LB -->|"HTTP/HTTPS + X-Forwarded-For<br/>httpchk GET /healthz"| WEB2["web-02 (10.20.1.136)<br/>Nginx + PHP-FPM"]
```


---

## 4. Analisis Ketergantungan

| Komponen | Ketergantungan Hulu | Tanggungan Hilir | Dampak Kegagalan |
| :--- | :--- | :--- | :--- |
| **Paket Sertifikat PKI** | `Project 03` Penerbitan CA (`cert + chain + key` digabungkan untuk HAProxy) | HAProksi `bind :443 ssl crt` | HAProxy gagal `haproxy -c` dan menolak untuk memulai |
| **HAProksi (`haproxy.service`)** | `network-online.target`, pemeriksaan kesehatan backend | Lalu lintas web eksternal/CORP | Pemadaman total (`503 Service Unavailable` jika backend down; koneksi ditolak jika HAProxy down) |
| **Nginx (`nginx.service`)** | Soket `php-fpm.service`, `/etc/nginx/conf.d/` | Kumpulan backend HAProxy | Node bertanda `DOWN` oleh `httpchk`; lalu lintas beralih ke node yang bertahan |
| **PHP-FPM (`php-fpm.service`)** | Izin pengguna `www-data` / `nginx` pada soket | Nginx `fastcgi_pass` | Rute dinamis mengembalikan `502 Bad Gateway` |

---

## 5. Pedoman Pelaksanaan

### 5.1 Konfigurasi HAProxy (`/etc/haproxy/haproxy.cfg`)
HAProxy memerlukan satu file PEM yang berisi `leaf_cert + intermediate_cert + private_key` (`0600`, dimiliki oleh `root:haproxy`):

```bash
cat www.crt intermediate.crt www.key > /etc/haproxy/certs/www.example.com.pem
chmod 0600 /etc/haproxy/certs/www.example.com.pem
```

Bagian depan/belakang inti `haproxy.cfg`:

```haproxy
global
    log /dev/log local0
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

frontend ft_https
    bind *:80
    bind *:443 ssl crt /etc/haproxy/certs/www.example.com.pem alpn h2,http/1.1
    http-request redirect scheme https code 301 unless { ssl_fc }

    stick-table type ip size 100k expire 30s store http_req_rate(10s)
    http-request track-sc0 src
    http-request deny deny_status 429 if { sc_http_req_rate(0) gt 20 }

    http-request set-header X-Forwarded-Proto https
    default_backend bk_web

backend bk_web
    balance roundrobin
    option httpchk GET /healthz
    http-check expect status 200
    server web01 10.20.1.135:80 check inter 2s fall 3 rise 2
    server web02 10.20.1.136:80 check inter 2s fall 3 rise 2
```

Validasi: `haproxy -c -f /etc/haproxy/haproxy.cfg`.

### 5.2 Nginx + PHP-FPM (`web-01` & `web-02`)
- **Debian/Ubuntu**: Pengguna `www-data`, soket PHP-FPM `/run/php/php8.2-fpm.sock` (tergantung versi).
- **RHEL/Rocky**: Pengguna `nginx` (perbarui `/etc/php-fpm.d/www.conf` `listen.owner = nginx`, `listen.group = nginx`), soket `/run/php-fpm/www.sock`.

Konfigurasi situs Nginx (`/etc/nginx/conf.d/app.conf`):

```nginx
server {
    listen 80;
    server_name www.example.com app.example.com;

    set_real_ip_from 10.20.1.130;
    real_ip_header X-Forwarded-For;

    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-Frame-Options "SAMEORIGIN" always;

    root /var/www/app;
    index index.php index.html;

    location = /healthz {
        access_log off;
        return 200 "ok\n";
    }

    location ~ \.php$ {
        include fastcgi_params;
        fastcgi_param SCRIPT_FILENAME $document_root$fastcgi_script_name;
        fastcgi_pass unix:/run/php/php-fpm.sock;
    }
}
```

Validasi: `nginx -t && systemctl reload nginx`.

---

## 6. Desain Keamanan

- **Pembongkaran TLS + Kebersihan Header**: HAProxy mengakhiri TLS dan menghapus/menimpa header `X-Forwarded-Proto` klien yang tidak tepercaya sebelum meneruskan.
- **Pembatasan Kecepatan**: `stick-table` memitigasi banjir HTTP L7 (`429 Too Many Requests`) di penyeimbang beban sebelum permintaan menggunakan proses pekerja PHP-FPM.
- **Host Firewall**: `web-01` dan `web-02` memutuskan sambungan langsung port 80 dari sumber mana pun selain `10.20.1.130`.

---

## 7. Rencana Verifikasi

| ID Tes | Sasaran | Perintah / Metode | Kriteria Lulus yang Diharapkan |
| :--- | :--- | :--- | :--- |
| **V-01** | Validasi Konfigurasi | `haproxy -c -f /etc/haproxy/haproxy.cfg` dan `nginx -t` | Keduanya keluar 0 |
| **V-02** | HTTPS & Pengalihan | `curl -I http://www.example.com` dan `curl -I https://www.example.com` | `301` dialihkan ke HTTPS; `200 OK` dengan sertifikat PKI terverifikasi (tanpa `-k`) |
| **V-03** | Distribusi Beban | Ulangi 10 permintaan `curl` yang mengembalikan nama host backend | Permintaan bergantian antara `web-01` dan `web-02` |
| **V-04** | Pencatatan IP Asli | Periksa `/var/log/nginx/access.log` di `web-01` | Mencatat IP klien sebenarnya, bukan `10.20.1.130` |
| **V-05** | Pembatasan Tarif | Kirim 30 permintaan cepat dalam <10 detik (`seq 1 30 \| xargs -P5 -I{} curl -s -o /dev/null -w "%{http_code}\n" https://www.example.com`) | Permintaan >20 pengembalian `429` |

---

## 8. Pengujian Kegagalan

### Kesalahan 1: Kegagalan Node Backend (`web-01`)
- **Injeksi**: `systemctl stop nginx` pada `web-01` sambil menjalankan loop `curl` secara terus menerus.
- **Diagnostik**: HAProxy menandai `web01` `DOWN` setelah 3 kali pemeriksaan `/healthz` gagal (6 detik) dan merutekan 100% lalu lintas ke `web-02`; periksa `echo "show stat" | socat stdio /run/haproxy/admin.sock`.

### Kesalahan 2: Izin Soket PHP-FPM Tidak Cocok (`502 Bad Gateway`)
- **Injeksi**: Ubah konfigurasi `listen.owner` di kumpulan `php-fpm` menjadi `root` (`0660`).
- **Diagnostik**: `/healthz` statis mengembalikan `200 OK` (jadi HAProxy mempertahankan node `UP`!), sedangkan rute `.php` mengembalikan `502 Bad Gateway` -> `/var/log/nginx/error.log` menunjukkan `Permission denied while connecting to upstream` -> fix `listen.owner`/`listen.group` dan perbarui `/healthz` untuk menjalankan pemeriksaan PHP ringan jika diperlukan.

### Kesalahan 3: Sertifikat Menengah tidak ada di HAProxy PEM
- **Injeksi**: Hilangkan CA perantara dari `www.example.com.pem`.
- **Diagnostik**: `curl` gagal dengan `SSL certificate problem: unable to get local issuer certificate` -> membangun kembali PEM gabungan dalam urutan `leaf -> intermediate -> key`.

---

## 9. Persyaratan Dokumentasi

1. **Arsitektur Konfigurasi HAProxy & Nginx**: Alur frontend/backend/FastCGI yang dianotasi.
2. **Pemeriksaan Kesehatan & Perhitungan Waktu Failover**: Justifikasi untuk nilai `inter`, `fall`, `rise`.
3. **Log Verifikasi & Failover**: Output `curl`, output statistik `socat`, dan Nginx `access.log` menampilkan IP klien sebenarnya.

---

## 10. Kriteria Evaluasi

| Kriteria | Berat | Tingkat Penilaian | Lulus Standar |
| :--- | :--- | :--- | :--- |
| Penghentian, Pengalihan, & Pembatasan Nilai HAProxy TLS | 30% | Tingkat 3–4 | HTTPS terverifikasi, HTTP->HTTPS 301, `429` dipicu dengan bersih |
| Nginx + PHP-FPM FastCGI & Propagasi IP Nyata | 30% | Tingkat 3 | PHP dinamis berfungsi; log backend menunjukkan IP klien yang sebenarnya |
| Pemeriksaan Kesehatan & Failover Otomatis | 20% | Tingkat 3–4 | Pemberhentian `web-01` mengalihkan lalu lintas ke `web-02` dengan rapi |
| Injeksi Kesalahan (`502` & Rantai PKI) | 20% | Tingkat 4 | Akar penyebab diidentifikasi melalui log dan statistik `socat` |
