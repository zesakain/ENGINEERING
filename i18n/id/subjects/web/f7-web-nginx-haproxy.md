---
i18n:
  source: subjects/web/f7-web-nginx-haproxy.md
  source_hash: 55dd95f4ec1f
  status: translated
---

# F7: Infrastruktur Web, Protokol HTTP, Nginx, dan HAProxy

**Domain:** F — Identitas, Email, dan Infrastruktur Web  
**Status:** Complete  
**Prerequisites:** Linux networking, systemd service management, DNS resolution.

---

## 1. Tantangan Rekayasa: Pengiriman Web Edge dan Load Balancing

Mengekspos runtime aplikasi secara langsung ke Internet publik pasti gagal ketika menghadapi beban lalu lintas dunia nyata. Klien seluler dengan konkurensi tinggi, koneksi jaringan yang lambat, dan lalu lintas HTTP yang tidak terenkripsi akan dengan cepat menghabiskan sumber daya sistem.

Untuk membangun pengiriman web yang skalabel:
1. **Nginx** bertindak sebagai server web backend berkinerja tinggi, melayani aset statis dan memproksi permintaan ke runtime aplikasi lokal (`127.0.0.1:3000`).
2. **HAProxy** bertindak sebagai reverse proxy dan load balancer Layer 7 pada `10.0.2.10`, menterminasi TLS, memeriksa header HTTP, dan mendistribusikan lalu lintas ke seluruh node backend (`10.0.2.11` dan `10.0.2.12`).

Dalam pelajaran ini, Anda akan mengonfigurasi, memvalidasi, menguji, merusak, dan memperbaiki Nginx dan HAProxy langkah demi langkah.

---

## 2. Langkah 1: Instal Nginx, HAProxy, dan Alat Diagnostik

Pada server web Anda (`web-01` dan `web-02`), instal Nginx:

```bash
sudo apt-get update && sudo apt-get install -y nginx curl
```

Pada load balancer Anda (`web-lb`), instal HAProxy:

```bash
sudo apt-get update && sudo apt-get install -y haproxy curl socat
```

### Pahami perintah dan paket yang diinstal

- `sudo`: Menjalankan manajer paket dengan hak istimewa root yang diperlukan untuk menulis ke `/etc/nginx` dan `/etc/haproxy`.
- `apt-get update`: Mengunduh daftar paket dari mirror Debian untuk memastikan indeks paket terbaru.
- `apt-get install -y`: Menginstal paket tanpa meminta konfirmasi interaktif.
- `nginx`: Server web HTTP berbasis event-driven dan reverse proxy.
- `haproxy`: Load balancer TCP/HTTP Layer 4 dan Layer 7 berkinerja tinggi.
- `curl`: Alat pengujian HTTP/TLS baris perintah.
- `socat`: Utilitas transfer data dua arah yang digunakan untuk berkomunikasi dengan soket manajemen UNIX HAProxy (`/run/haproxy/admin.sock`).

---

## 3. Langkah 2: Konfigurasi Server Backend Nginx (/etc/nginx/sites-available/nusantara)

Pada `web-01` (`10.0.2.11`), buat document root dan contoh halaman indeks:

```bash
sudo mkdir -p /var/www/nusantara
echo "<h1>Hello from web-01.nusantara.id</h1>" | sudo tee /var/www/nusantara/index.html
```

Buka `/etc/nginx/sites-available/nusantara`:

```bash
sudo nano /etc/nginx/sites-available/nusantara
```

Masukkan konfigurasi berikut secara tepat ke dalam file:

```nginx
server {
    listen 80;
    server_name www.nusantara.id;

    root /var/www/nusantara;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }

    location /api/ {
        proxy_pass http://127.0.0.1:3000/;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```

### Pahami apa yang baru saja Anda konfigurasikan baris demi baris

**`server { ... }`**

Membuat blok konfigurasi server virtual HTTP. Nginx menggunakan blok server untuk menentukan bagaimana koneksi TCP masuk pada soket dan nama host tertentu harus ditangani.

**`listen 80;`**

- `listen`: Menentukan alamat IP lokal dan port tempat proses worker Nginx akan menerima koneksi TCP masuk.
- `80`: Port standar untuk lalu lintas HTTP yang tidak terenkripsi. Jika tidak ada alamat IP yang ditentukan di depannya, Nginx mengikat ke semua antarmuka (`0.0.0.0:80`).
- Titik koma (`;`) adalah terminator wajib untuk semua direktif sederhana di Nginx.

**`server_name www.nusantara.id;`**

- `server_name`: Menentukan nama domain yang dicocokkan dengan header permintaan HTTP `Host:` klien.
- Ketika beberapa virtual host mendengarkan pada port 80, Nginx memeriksa header `Host:` untuk merutekan permintaan ke blok `server` yang tepat.

**`root /var/www/nusantara;`**

- `root`: Menetapkan direktori dasar pada sistem file lokal yang digunakan untuk menyelesaikan permintaan file statis.
- Nginx menyelesaikan jalur file dengan menambahkan URI permintaan ke jalur ini (misalnya `GET /index.html` diselesaikan menjadi `/var/www/nusantara/index.html`).

**`index index.html;`**

- `index`: Menentukan file default yang dikembalikan ketika URI permintaan menargetkan direktori yang diakhiri dengan garis miring (`/`).

**`location / { ... }`**

- `location /`: Mencocokkan setiap URI permintaan yang dimulai dengan prefiks root `/`.

**`try_files $uri $uri/ =404;`**

- `try_files`: Memeriksa keberadaan file di disk secara berurutan.
- `$uri`: Pertama memeriksa apakah ada file yang cocok dengan URI secara relatif terhadap `root`.
- `$uri/`: Jika tidak ada, memeriksa apakah ada direktori yang cocok dengan URI (memicu resolusi `index`).
- `=404`: Jika keduanya tidak ada, segera hentikan pemrosesan dan kembalikan HTTP `404 Not Found`.

**`location /api/ { ... }`**

- Membuat blok lokasi khusus yang mencocokkan semua URI permintaan yang diawali dengan `/api/`.

**`proxy_pass http://127.0.0.1:3000/;`**

- `proxy_pass`: Meneruskan permintaan HTTP yang cocok ke server aplikasi upstream yang mendengarkan pada port loopback 3000.
- **Transformasi URI Garis Miring Penutup:** Karena ada garis miring penutup (`http://127.0.0.1:3000/`), Nginx menghapus prefiks `/api/` yang cocok dari URI masuk sebelum meneruskannya ke backend! Sebagai contoh, `GET /api/users` ditulis ulang menjadi `GET /users` di backend. Jika garis miring penutup dihilangkan, Nginx akan meneruskan `GET /api/users` secara mentah.

**`proxy_set_header Host $host;`**

- Meneruskan header HTTP `Host:` asli dari klien ke aplikasi upstream, memastikan hosting virtual dan URL pengalihan tetap akurat.

**`proxy_set_header X-Real-IP $remote_addr;`**

- Menyuntikkan alamat IP langsung klien ke dalam header permintaan `X-Real-IP` sehingga log aplikasi backend mencerminkan pengunjung sebenarnya.

**`proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;`**

- Menambahkan IP klien ke rantai proxy `X-Forwarded-For` yang sudah ada, mempertahankan keterlacakan penuh melalui beberapa tingkatan proxy.

---

## 4. Langkah 3: Validasi, Terapkan, dan Uji Layanan Nginx

Aktifkan situs dengan menautkannya ke `sites-enabled`:

```bash
sudo ln -sf /etc/nginx/sites-available/nusantara /etc/nginx/sites-enabled/nusantara
sudo rm -f /etc/nginx/sites-enabled/default
```

### Validasi sintaksis konfigurasi

```bash
sudo nginx -t
```

- `nginx -t`: Mem-parsing `/etc/nginx/nginx.conf` dan semua file konfigurasi yang disertakan, memverifikasi tata bahasa direktif, sarang blok, dan memastikan document root serta sertifikat SSL yang dirujuk dapat dibuka.
- **Output yang diharapkan:**
  ```text
  nginx: the configuration file /etc/nginx/nginx.conf syntax is ok
  nginx: configuration file /etc/nginx/nginx.conf test is successful
  ```

### Terapkan konfigurasi

```bash
sudo systemctl reload nginx
```

- `reload`: Mengirimkan sinyal `SIGHUP` ke proses master. Nginx memeriksa sintaksis, memunculkan proses worker baru dengan konfigurasi baru, dan menguras koneksi dari worker lama tanpa menjatuhkan permintaan yang sedang berlangsung.

### Periksa socket yang mendengarkan

```bash
sudo ss -lntup | grep ':80'
```

- Memverifikasi bahwa Nginx mendengarkan secara aktif pada port TCP 80.

### Uji respons HTTP dengan curl

```bash
curl -i http://www.nusantara.id/ --resolve www.nusantara.id:80:127.0.0.1
```

- `curl -i`: Menyertakan status respons HTTP dan header dalam output.
- `--resolve www.nusantara.id:80:127.0.0.1`: Memaksa `curl` mengirimkan permintaan ke `127.0.0.1` sambil mempertahankan header Host `www.nusantara.id`.
- **Output yang diharapkan:**
  ```http
  HTTP/1.1 200 OK
  Server: nginx/...
  Content-Type: text/html
  Content-Length: ...

  <h1>Hello from web-01.nusantara.id</h1>
  ```

---

## 5. Langkah 4: Konfigurasi Load Balancer HAProxy (/etc/haproxy/haproxy.cfg)

Sekarang masuk ke server `web-lb` (`10.0.2.10`).

Buka `/etc/haproxy/haproxy.cfg`:

```bash
sudo nano /etc/haproxy/haproxy.cfg
```

Masukkan konfigurasi berikut secara tepat ke dalam file:

```haproxy
global
    log /dev/log local0
    log /dev/log local1 notice
    chroot /var/lib/haproxy
    stats socket /run/haproxy/admin.sock mode 660 level admin expose-fd listeners
    stats timeout 30s
    user haproxy
    group haproxy
    daemon

defaults
    log     global
    mode    http
    option  httplog
    option  dontlognull
    timeout connect 5s
    timeout client  50s
    timeout server  50s

frontend ft_web
    bind *:80
    mode http
    default_backend bk_web

backend bk_web
    mode http
    balance roundrobin
    option httpchk GET / HTTP/1.1\r\nHost:\ www.nusantara.id
    http-check expect status 200
    server web-01 10.0.2.11:80 check inter 3s fall 3 rise 2
    server web-02 10.0.2.12:80 check inter 3s fall 3 rise 2
```

### Pahami apa yang baru saja Anda konfigurasikan baris demi baris

**Bagian `global`**

- `log /dev/log local0`: Mengirim log daemon umum ke socket syslog lokal.
- `chroot /var/lib/haproxy`: Mengisolasi proses HAProxy ke dalam direktori kosong, mencegah penelusuran sistem file jika terjadi kompromi keamanan.
- `stats socket /run/haproxy/admin.sock mode 660 level admin expose-fd listeners`: Membuat soket UNIX administratif. `expose-fd listeners` meneruskan file descriptor listening antara proses lama dan baru selama muat ulang, memungkinkan reload tanpa downtime sama sekali!
- `user haproxy` & `group haproxy`: Menurunkan hak istimewa ke akun sistem tanpa hak istimewa setelah mengikat port 80.

**Bagian `defaults`**

- `mode http`: Beroperasi dalam mode HTTP Layer 7, mem-parsing baris permintaan dan header.
- `timeout connect 5s`: Waktu tunggu maksimum untuk membangun koneksi TCP ke server backend.
- `timeout client 50s`: Batas waktu ketidakaktifan pada koneksi klien-ke-proxy.
- `timeout server 50s`: Batas waktu ketidakaktifan pada koneksi proxy-ke-backend.

**Bagian `frontend ft_web`**

- `frontend ft_web`: Menentukan antarmuka listener yang menerima permintaan klien.
- `bind *:80`: Mengikat port 80 di seluruh antarmuka IPv4.
- `default_backend bk_web`: Merutekan semua permintaan yang cocok ke pool server `bk_web`.

**Bagian `backend bk_web`**

- `backend bk_web`: Mendefinisikan kumpulan server aplikasi.
- `balance roundrobin`: Mendistribusikan permintaan masuk secara berurutan ke seluruh server backend sehat yang tersedia.
- `option httpchk GET / HTTP/1.1\r\nHost:\ www.nusantara.id`: Pemantauan kesehatan Layer 7 aktif. Mengirimkan baris permintaan eksplisit HTTP/1.1 dan header Host. Perhatikan spasi ber-escape (`\ `)—HAProxy memisahkan token berdasarkan spasi, sehingga `Host:\ ` wajib digunakan untuk mengirimkan spasi literal!
- `http-check expect status 200`: Menyatakan bahwa server backend sehat hanya jika merespons dengan status HTTP 200.
- `server web-01 10.0.2.11:80 check inter 3s fall 3 rise 2`:
  - `check`: Mengaktifkan pemeriksaan kesehatan aktif.
  - `inter 3s`: Mengirim pemeriksaan kesehatan setiap 3 detik.
  - `fall 3`: Menandai server DOWN hanya setelah 3 kegagalan probe berturut-turut.
  - `rise 2`: Membutuhkan 2 respons sukses berturut-turut sebelum mengembalikan server yang pulih ke rotasi aktif.

---

## 6. Langkah 5: Validasi, Terapkan, dan Uji Load Balancer HAProxy

### Validasi sintaksis konfigurasi HAProxy

```bash
sudo haproxy -c -f /etc/haproxy/haproxy.cfg
```

- `-c`: Memeriksa sintaksis konfigurasi saja tanpa memulai daemon.
- `-f`: Jalur ke file konfigurasi.
- **Output yang diharapkan:**
  ```text
  Configuration file is valid
  ```

### Terapkan konfigurasi

```bash
sudo systemctl reload haproxy
```

### Verifikasi kesehatan backend melalui Runtime API

Kueri soket administratif menggunakan `socat`:

```bash
echo "show stat" | sudo socat stdio /run/haproxy/admin.sock | grep bk_web
```

- Mengonfirmasi bahwa kedua backend `web-01` dan `web-02` melaporkan status `UP`.

### Uji perilaku load balancing

Kirim beberapa permintaan dari klien ke load balancer pada `10.0.2.10`:

```bash
for i in {1..4}; do curl -s http://10.0.2.10/ -H "Host: www.nusantara.id"; done
```

- **Output yang diharapkan:** Respons bergantian antara `web-01` dan `web-02`, membuktikan bahwa load balancing Layer 7 round-robin berfungsi dengan benar.

---

## 7. Langkah 6: Rusak, Diagnosis, dan Perbaiki (Rekayasa Kegagalan)

### Kegagalan 1: Titik Koma Hilang di Nginx

**Suntikkan kesalahan:** Di `/etc/nginx/sites-available/nusantara`, hapus tanda titik koma setelah `index index.html`:

```nginx
    index index.html
```

**Diagnosis:**
```bash
sudo nginx -t
```

**Output yang Teramati:**
```text
nginx: [emerg] unexpected "}" in /etc/nginx/sites-available/nusantara:10
```
Perhatikan bahwa Nginx melaporkan kesalahan pada baris 10 (blok lokasi atau kurung kurawal penutup) karena mengharapkan titik koma untuk mengakhiri arahan sebelumnya.

**Perbaikan:** Tambahkan tanda titik koma `;` di akhir baris `index index.html;` dan verifikasi ulang dengan `sudo nginx -t`.

---

### Kegagalan 2: Spasi Tanpa Escape dalam `option httpchk` HAProxy

**Suntikkan kesalahan:** Di `/etc/haproxy/haproxy.cfg`, hapus garis miring terbalik (backslash escape) sebelum spasi pada `Host:\ `:

```haproxy
option httpchk GET / HTTP/1.1\r\nHost: www.nusantara.id
```

**Diagnosis:**
```bash
sudo haproxy -c -f /etc/haproxy/haproxy.cfg
```

**Output yang Teramati:**
```text
[ALERT] ... : backend 'bk_web' : 'option httpchk' takes at most 3 arguments.
```
**Akar masalah:** HAProxy mem-parsing `Host:` dan `www.nusantara.id` sebagai argumen terpisah karena spasi tidak di-escape.

**Perbaikan:** Kembalikan spasi ber-escape `Host:\ www.nusantara.id`.

---

### Kegagalan 3: Semua Backend Mati (503 Service Unavailable)

**Suntikkan kesalahan:** Hentikan Nginx pada kedua backend `web-01` dan `web-02`:

```bash
sudo systemctl stop nginx
```

**Uji respons klien:**
```bash
curl -i http://10.0.2.10/ -H "Host: www.nusantara.id"
```

**Output yang Teramati:**
```http
HTTP/1.0 503 Service Unavailable
No server is available to handle this request.
```

**Diagnosis:**
```bash
echo "show stat" | sudo socat stdio /run/haproxy/admin.sock | grep bk_web
```
Output menunjukkan kedua backend berstatus `DOWN`.

**Perbaikan:** Mulai ulang Nginx pada node backend (`sudo systemctl start nginx`). Dalam waktu 6 detik (`rise 2` $\times$ `inter 3s`), HAProxy mendeteksi pemulihan dan memulihkan lalu lintas secara otomatis.

---

## 8. Tantangan Penguasaan Praktis & Kriteria Penerimaan

Untuk menyelesaikan materi pelajaran ini, terapkan persyaratan berikut secara mandiri:

1. Tambahkan blok lokasi pemeriksaan kesehatan tepat `location = /healthz { return 200 "OK\n"; }` di Nginx pada kedua backend.
2. Perbarui `option httpchk` HAProxy untuk memeriksa `GET /healthz HTTP/1.1\r\nHost:\ www.nusantara.id`.
3. Validasi kedua konfigurasi dengan `nginx -t` dan `haproxy -c -f /etc/haproxy/haproxy.cfg`.
4. Terapkan perubahan tanpa downtime (`systemctl reload`).

**Kriteria Penerimaan:**
- `nginx -t` dan `haproxy -c -f /etc/haproxy/haproxy.cfg` melaporkan 0 kesalahan sintaksis.
- HAProxy merutekan permintaan secara merata antara `web-01` dan `web-02`.
- Mematikan satu backend menghasilkan 0 permintaan klien yang gagal; HAProxy merutekan 100% lalu lintas ke backend yang masih hidup.
- Menghidupkan kembali backend yang gagal memulihkan distribusi round-robin dalam waktu 6 detik.
