---
i18n:
  source: subjects/networking/d3-transport-sockets-analysis.md
  source_hash: a417f1b442f9
  status: translated
---

# D3: Lapisan Transport (TCP/UDP), BSD Sockets, dan Analisis Paket

**Domain:** D — Rekayasa Jaringan (Network Engineering)  
**Status:** Selesai  
**Prasyarat:** D1 (Lapisan Fisik, Lapisan Data Link, dan Ethernet), D2 (Pengalamatan IP & Subnetting).

---

## 1. Tantangan Rekayasa: Multipleksing Transport, Status Socket, dan Diagnostik Aliran

Lapisan Jaringan (Layer 3 IP) menyediakan pengiriman paket host-ke-host terbaik (best-effort): paket dapat tiba tidak berurutan, diduplikasi, mengalami fluktuasi penundaan (delay jitter), atau dibuang saat terjadi kemacetan jaringan. Selain itu, satu host Linux menjalankan lusinan proses jaringan bersamaan (`sshd`, `nginx`, `named`, `postgres`) yang berbagi satu alamat IP.

**Lapisan Transport (Layer 4)** memecahkan tantangan ini dengan menyediakan komunikasi proses-ke-proses melalui dua protokol berbeda:
1. **User Datagram Protocol (UDP):** Protokol berorientasi pesan yang ringan dan connectionless dengan overhead minimal (header 8-byte). UDP menyediakan multipleksing proses melalui port 16-bit, tetapi tidak menawarkan jabat tangan, tidak ada jaminan pengurutan, dan tidak ada retransmisi. Ini adalah dasar untuk DNS, DHCP, WireGuard, dan streaming real-time.
2. **Transmission Control Protocol (TCP):** Protokol aliran bita (byte-stream) dua arah yang andal dan berorientasi koneksi. TCP membuat koneksi melalui jabat tangan 3 arah (3-way handshake), menjamin pengiriman berurutan menggunakan nomor urut dan pengakuan kumulatif, mengatur laju transmisi pengirim agar sesuai dengan kapasitas buffer penerima (**Flow Control** melalui `rwnd`), dan melambat ketika antrean jaringan perantara macet (**Congestion Control** melalui `cwnd`).

Sistem operasi mengekspos komunikasi transport melalui **BSD Socket API**. Jika seorang administrator atau pengembang salah memahami siklus hidup socket:
- Aplikasi yang gagal memanggil `close()` membocorkan ribuan socket dalam status `CLOSE_WAIT`, yang pada akhirnya menghabiskan deskriptor file sistem.
- Lonjakan koneksi masuk meluapkan antrean backlog socket kernel, yang secara diam-diam membuang koneksi klien.
- Klien API keluar yang membuka ribuan koneksi efemeral menghabiskan port lokal, membekukan panggilan jaringan baru.

Misi operasional kita dalam pembelajaran ini:
- Memasang dan menguasai utilitas inspeksi socket dan analisis jaringan (`ss`, `lsof`, `tcpdump`, `nc`).
- Memeriksa status socket listening dan established, kedalaman antrean, dan pengikatan proses menggunakan `ss -lntup`.
- Menyesuaikan autoscaling buffer TCP kernel Linux dan batas port efemeral di `/etc/sysctl.d/99-tcp-tuning.conf`.
- Menangkap, merekonstruksi, dan menganalisis jabat tangan 3 arah TCP dan pembongkaran koneksi pada kabel menggunakan `tcpdump`.
- Merusak, mendiagnosis, dan memperbaiki kegagalan lapisan transport yang sebenarnya: kehabisan socket, reset koneksi ditolak (`RST`), dan luapan backlog.

---

## 2. Langkah 1: Instalasi Alat Inspeksi Socket dan Penangkap Paket

Masuk ke node Linux sebagai administrator:

```bash
sudo apt-get update && sudo apt-get install -y iproute2 lsof tcpdump netcat-openbsd
```

### Pahami perintah dan paket yang diinstal

- `sudo`: Meningkatkan hak eksekusi ke root, diperlukan untuk memeriksa PID proses yang memiliki socket jaringan dan menangkap paket secara promiscuous.
- `apt-get update`: Menyegarkan metadata repositori paket dari cermin Debian.
- `apt-get install -y`: Menginstal paket yang ditentukan secara non-interaktif (`-y`).
- `iproute2`: Menyediakan utilitas modern `ss` (Socket Statistics), yang mengueri tabel socket Netlink kernel secara langsung, menggantikan `netstat` yang usang.
- `lsof`: Mencantumkan file dan deskriptor file yang terbuka, memetakan socket jaringan aktif langsung ke biner proses yang dieksekusi dan PID.
- `tcpdump`: Utilitas sniffer paket yang digunakan untuk menangkap flag TCP mentah, nomor urut, dan header transport pada kabel.
- `netcat-openbsd`: Utilitas jaringan serbaguna (`nc`) yang digunakan untuk membuat pendengar TCP/UDP arbitrer dan koneksi klien untuk pengujian.

---

## 3. Langkah 2: Memeriksa Socket Aktif dan Antrean Buffer Menggunakan ss

Periksa semua socket listening TCP dan UDP pada sistem:

```bash
sudo ss -lntup
```

### Pahami flag perintah dan output baris demi baris

- `ss`: Utilitas Statistik Socket.
- `-l`: Tampilkan hanya socket yang mendengarkan (listening).
- `-n`: Mode numerik; mencetak nomor port (misalnya, `22`, `80`) alih-alih me-resolve nama layanan. Me-resolve nama selama pemadaman akan hang pada pencarian DNS.
- `-t`: Tampilkan socket TCP.
- `-u`: Tampilkan socket UDP.
- `-p`: Tampilkan nama proses, PID, dan nomor deskriptor file yang memiliki setiap socket.

Contoh output:

```
Netid  State   Recv-Q  Send-Q   Local Address:Port   Peer Address:Port   Process
tcp    LISTEN  0       128            0.0.0.0:22          0.0.0.0:*       users:(("sshd",pid=621,fd=3))
tcp    LISTEN  0       511          10.0.1.10:80          0.0.0.0:*       users:(("nginx",pid=1120,fd=6))
udp    UNCONN  0       0            10.0.1.10:53          0.0.0.0:*       users:(("named",pid=840,fd=512))
```

### Pahami Semantik Recv-Q dan Send-Q

Arti dari `Recv-Q` dan `Send-Q` berubah total tergantung pada apakah socket berada dalam status `LISTEN` atau `ESTABLISHED`:
- **Dalam Status LISTEN:**
  - `Recv-Q`: Jumlah jabat tangan 3 arah yang telah selesai saat ini yang menunggu di antrean accept untuk dipanggil oleh aplikasi melalui `accept()`.
  - `Send-Q`: Batas backlog socket maksimum (argumen kedua dalam `listen(sockfd, backlog)`). Jika `Recv-Q` sama dengan `Send-Q`, aplikasi terlalu lambat, dan permintaan koneksi masuk berikutnya akan dibuang!
- **Dalam Status ESTABLISHED:**
  - `Recv-Q`: Jumlah bita yang diterima oleh kernel tetapi belum dibaca oleh aplikasi melalui `read()`.
  - `Send-Q`: Jumlah bita yang diantrekan dalam buffer transmisi kernel yang menunggu pengakuan TCP dari peer jarak jauh.

Kueri semua koneksi TCP yang dibuat dengan metrik TCP terperinci:

```bash
sudo ss -ti
```

- `-i`: Informasi internal TCP. Menampilkan RTT, penghitung retransmisi, jendela kemacetan (`cwnd`), dan jendela penerima (`rwnd`).

---

## 4. Langkah 3: Menyesuaikan Socket TCP Kernel dan Parameter Buffer (/etc/sysctl.d/99-tcp-tuning.conf)

Server berkinerja tinggi yang menangani ribuan koneksi bersamaan memerlukan antrean socket yang disesuaikan, autoscaling buffer, dan batas port efemeral.

Buat `/etc/sysctl.d/99-tcp-tuning.conf`:

```bash
sudo nano /etc/sysctl.d/99-tcp-tuning.conf
```

Masukkan konfigurasi persis ini ke dalam file:

```ini
# Expand local ephemeral port range
net.ipv4.ip_local_port_range = 10240 65535

# Enable safe reuse of TIME_WAIT sockets for outgoing connections
net.ipv4.tcp_tw_reuse = 1

# Protect against SYN flood attacks
net.ipv4.tcp_syncookies = 1

# Increase system-wide maximum socket listen backlog
net.core.somaxconn = 4096

# Tune TCP read and write memory buffers (min, default, max in bytes)
net.ipv4.tcp_rmem = 4096 87380 16777216
net.ipv4.tcp_wmem = 4096 65536 16777216
```

### Pahami apa yang baru saja Anda konfigurasikan baris demi baris

- `net.ipv4.ip_local_port_range = 10240 65535`: Memperluas kumpulan port efemeral yang tersedia untuk koneksi keluar (seperti proxy, reverse proxy, dan klien database) menjadi 55.296 port, mencegah kesalahan kehabisan port `EADDRNOTAVAIL`.
- `net.ipv4.tcp_tw_reuse = 1`: Memungkinkan kernel untuk menggunakan kembali socket dalam status `TIME_WAIT` secara aman untuk koneksi keluar baru ketika timestamp protokol mengonfirmasi koneksi baru aman (RFC 1323).
- `net.ipv4.tcp_syncookies = 1`: Ketika antrean backlog SYN yang masuk terisi, kernel menghasilkan cookie hash kriptografi dalam nomor urut awal alih-alih membuang koneksi masuk, menetralkan serangan DoS SYN flood.
- `net.core.somaxconn = 4096`: Meningkatkan batas backlog listen socket maksimum di seluruh sistem dari nilai default lama 128 menjadi 4096, memungkinkan server web dan database mengantrekan lonjakan koneksi masuk tanpa menjatuhkan paket.
- `net.ipv4.tcp_rmem` dan `net.ipv4.tcp_wmem`: Mengonfigurasi memori minimum, default, dan maksimum (dalam bita) yang dialokasikan per buffer socket TCP. Maksimum 16 MB memungkinkan transfer bandwidth tinggi melintasi tautan jarak jauh tanpa terhenti untuk pembaruan jendela.

Terapkan parameter:

```bash
sudo sysctl -p /etc/sysctl.d/99-tcp-tuning.conf
```

---

## 5. Langkah 4: Menangkap dan Menganalisis Jabat Tangan 3 Arah TCP dengan tcpdump

Sekarang kita akan mengamati urutan jabat tangan TCP yang tepat pada kabel.

Buka dua sesi terminal.

### Terminal 1: Mulai penangkapan paket pada port loopback 9999

```bash
sudo tcpdump -ni lo port 9999 -S
```

- `-S`: Mencetak nomor urut absolut alih-alih nomor relatif, memungkinkan kita memeriksa aritmatika urutan 32-bit yang tepat.

### Terminal 2: Buat listener dan koneksi klien

Mulai listener netcat sementara:

```bash
nc -l -p 9999
```

Di terminal ketiga (atau shell sekunder), sambungkan ke listener:

```bash
nc 127.0.0.1 9999
```

Ketik `HELLO` dan tekan Enter, lalu hentikan klien dengan `Ctrl+C`.

### Dekonstruksi Dialog TCP yang Ditangkap

Periksa output yang ditangkap di Terminal 1:

```
1. 10:00:00.100 IP 127.0.0.1.54321 > 127.0.0.1.9999: Flags [S], seq 1000000000, win 65495, options [mss 65495,sackOK,TS ...], length 0
2. 10:00:00.101 IP 127.0.0.1.9999 > 127.0.0.1.54321: Flags [S.], seq 3000000000, ack 1000000001, win 65483, options [mss 65495,sackOK,TS ...], length 0
3. 10:00:00.102 IP 127.0.0.1.54321 > 127.0.0.1.9999: Flags [.], ack 3000000001, win 512, length 0
4. 10:00:05.200 IP 127.0.0.1.54321 > 127.0.0.1.9999: Flags [P.], seq 1000000001:1000000007, ack 3000000001, win 512, length 6
5. 10:00:05.201 IP 127.0.0.1.9999 > 127.0.0.1.54321: Flags [.], ack 1000000007, win 512, length 0
6. 10:00:08.300 IP 127.0.0.1.54321 > 127.0.0.1.9999: Flags [F.], seq 1000000007, ack 3000000001, win 512, length 0
7. 10:00:08.301 IP 127.0.0.1.9999 > 127.0.0.1.54321: Flags [.], ack 1000000008, win 512, length 0
```

### Aturan Aritmatika Urutan (Sequence Arithmetic)

1. **Paket 1 (SYN):** Klien menghasilkan Initial Sequence Number acak (ISN `1000000000`) dan mengiklankan opsinya (`mss`, `sackOK`). `Flags [S]` menunjukkan SYN.
2. **Paket 2 (SYN-ACK):** Server mengakui SYN dengan mengirimkan `ack 1000000001` (ISN + 1) dan mengirimkan ISN-nya sendiri (`3000000000`). `Flags [S.]` menunjukkan SYN + ACK.
3. **Paket 3 (ACK):** Klien mengakui SYN server dengan mengirimkan `ack 3000000001`. Koneksi bertransisi ke `ESTABLISHED`.
4. **Paket 4 (PSH-ACK):** Klien mentransmisikan string 6-bita `HELLO\n`. Urutan mencakup `1000000001:1000000007` (panjang 6).
5. **Paket 5 (ACK):** Server mengakui penerimaan semua 6 bita dengan `ack 1000000007`.
6. **Paket 6 & 7 (FIN-ACK):** Klien memulai pembongkaran koneksi (`Flags [F.]`). Seperti SYN, flag FIN menghabiskan tepat **1 nomor urut** (`1000000007 + 1 = 1000000008`).

---

## 6. Langkah 5: Memeriksa Deskriptor File Proses dengan lsof

Setiap socket jaringan aktif didaftarkan di kernel Linux sebagai deskriptor file terbuka di bawah `/proc/<pid>/fd/`.

Periksa socket terbuka untuk port tertentu (misalnya, port SSH 22):

```bash
sudo lsof -i TCP:22
```

Output:
```
COMMAND PID USER   FD   TYPE DEVICE SIZE/OFF NODE NAME
sshd    621 root    3u  IPv4  14520      0t0  TCP *:22 (LISTEN)
sshd    945 root    4u  IPv4  23150      0t0  TCP 10.0.1.10:22->10.0.1.50:52134 (ESTABLISHED)
```

- `COMMAND` dan `PID`: Nama proses dan ID proses yang mengelola koneksi.
- `FD 3u`: Deskriptor file 3 dibuka untuk membaca dan menulis (`u`).
- `NAME`: Endpoint socket 5-tuple aktif dan status saat ini (`LISTEN` vs `ESTABLISHED`).

---

## 7. Langkah 6: Rusak, Diagnosis, Perbaiki (Break It, Diagnose It, Fix It)

### Skenario Kegagalan 1: Socket Terjebak dalam CLOSE_WAIT Membocorkan Deskriptor File

**Kesalahan yang Disuntikkan:**  
Aplikasi kustom menerima `FIN` TCP dari klien yang menunjukkan klien menutup koneksi, tetapi kode aplikasi lupa memanggil `close(sockfd)`.

**Gejala yang Terlihat:**  
Seiring berjalannya waktu, jumlah socket terbuka meningkat hingga aplikasi mogok dengan `Too many open files (EMFILE)`.

**Prosedur Diagnostik:**  
Kueri socket yang terjebak dalam status `CLOSE_WAIT`:
```bash
sudo ss -tan state close-wait
```
Jika ratusan socket muncul dengan `State: CLOSE-WAIT`, aplikasi lokal rusak.
- `CLOSE_WAIT` menunjukkan bahwa peer jarak jauh memulai penutupan, tetapi **proses lokal** belum menutup ujung socket-nya.

**Solusi:**  
Restart layanan yang bermasalah untuk segera mengklaim kembali deskriptor file:
```bash
sudo systemctl restart nginx
```
Perbaiki kode sumber aplikasi yang mendasarinya untuk memastikan `socket.close()` dipanggil di dalam blok penanganan eksepsi atau `finally` ketika `read()` mengembalikan 0 (EOF).

---

### Skenario Kegagalan 2: Koneksi Ditolak (TCP RST) pada Port Target

**Kesalahan yang Disuntikkan:**  
Klien mencoba menyambung ke port 8080 pada `10.0.1.10`, di mana tidak ada layanan yang mendengarkan:

```bash
curl http://10.0.1.10:8080
```

**Gejala yang Terlihat:**  
Perintah langsung gagal:
```
curl: (7) Failed to connect to 10.0.1.10 port 8080: Connection refused
```

**Prosedur Diagnostik:**  
1. Periksa apakah ada proses yang mendengarkan pada port 8080:
   ```bash
   sudo ss -lntp '( sport = :8080 )'
   ```
   Jika output kosong, tidak ada socket yang terikat ke port tersebut.
2. Di `tcpdump`, amati apa yang terjadi ketika klien mentransmisikan `SYN`:
   ```
   Client > Server: Flags [S], seq 1000 ...
   Server > Client: Flags [R.], seq 0, ack 1001 ...
   ```
   Karena tidak ada socket yang cocok dengan port masuk, tumpukan jaringan kernel Linux secara otomatis menghasilkan paket **Reset (`Flags [R.]`)**, yang mengakhiri koneksi secara instan.

**Solusi:**  
Mulai layanan yang diperlukan pada port 8080, atau perbarui konfigurasi klien untuk menargetkan port pendengar yang benar.

---

## 8. Langkah 7: Tantangan Praktis Rekayasa (Practical Engineering Challenge)

Untuk membuktikan penguasaan transport Layer 4 dan manajemen socket:

1. **Tulis Auditor Kesehatan Socket Otomatis (`audit-sockets.sh`):**
   - Skrip mengueri sistem menggunakan `ss`.
   - Hitung jumlah total socket dalam status `TIME_WAIT` dan `CLOSE_WAIT`.
   - Periksa socket listening dan verifikasi bahwa tidak ada socket listening yang memiliki `Recv-Q > 0` (yang menunjukkan adanya bottleneck backlog).
   - Jika total socket `CLOSE_WAIT` melebihi 50, catat peringatan yang menyebutkan PID proses pemilik dan keluar dengan kode 1.
   - Jika status socket normal, cetak `[OK] Socket health optimal` dan keluar dengan kode 0.
2. **Kriteria Verifikasi:**
   - Jalankan skrip dalam kondisi normal dan amati kode keluar 0 yang bersih.
   - Simulasikan kondisi backlog atau kebocoran socket dan verifikasi bahwa skrip mendeteksi kondisi tersebut dan keluar dengan kode 1.
