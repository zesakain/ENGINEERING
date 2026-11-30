---
i18n:
  source: subjects/linux-fundamentals/b4-boot-systemd-isolation.md
  source_hash: 8a707c6c60a4
  status: translated
---

# B4: Urutan Boot, Arsitektur Unit Systemd, dan Isolasi Layanan

**Domain:** B — Dasar-dasar Linux & Internal Kernel  
**Status:** Complete  
**Prasyarat:** Siklus hidup proses (`b2`), hierarki file (`b1`), dasar jaringan.

---

## 1. Tantangan Rekayasa: Bootstrapping Deterministik dan Isolasi Daemon

Ketika server Linux perusahaan dinyalakan, sistem melewati beberapa tahap yang kompleks: UEFI/BIOS motherboard menginisialisasi perangkat keras, GRUB2 memuat kernel Linux terkompresi (`vmlinuz`) dan filesystem RAM awal (`initrd`), kernel me-mount filesystem virtual dan memanggil PID 1 (`/sbin/init`), dan PID 1 menginisialisasi ratusan layanan, me-mount volume penyimpanan, mengonfigurasi rute jaringan, serta mendengarkan event socket.

Pada distribusi Linux modern, PID 1 adalah **systemd**. Systemd menggantikan skrip shell SysVinit lama dengan **unit file** deklaratif yang menawarkan eksekusi layanan paralel, resolusi dependensi otomatis, pembatasan sumber daya berbasis cgroups, aktivasi socket, dan sandboxing kernel Linux. Jika seorang engineer tidak memahami cara systemd melakukan booting sistem, bagaimana unit `.service`, `.socket`, dan `.timer` berinteraksi, serta bagaimana membatasi layanan menggunakan namespace kernel dan filter seccomp, maka daemon mereka akan berjalan tanpa batas pengaman, crash tanpa pemulihan otomatis, atau menghentikan proses boot tanpa batas waktu.

Misi operasional kita dalam modul ini:
- Memeriksa dan menguasai pipeline booting Linux pada server Debian 12 di `10.0.1.10`.
- Menulis unit file layanan systemd kustom tingkat produksi dengan restart otomatis dan manajemen dependensi.
- Memperkuat daemon menggunakan direktif isolasi namespace bawaan systemd (`ProtectSystem`, `ProtectHome`, `NoNewPrivileges`, `PrivateTmp`).
- Mengimplementasikan eksekusi socket-activated melalui unit `.socket` systemd.
- Menganalisis performa boot sistem menggunakan `systemd-analyze` untuk mengidentifikasi bottleneck latensi.
- Menyuntikkan kegagalan boot dan layanan, mendiagnosisnya menggunakan `journalctl`, dan memulihkan ketersediaan sistem.

---

## 2. Langkah 1: Menginstal Utilitas Diagnostik dan Analisis Systemd

Masuk ke server `10.0.1.10` dan instal paket administrasi dan analisis systemd:

```bash
sudo apt-get update && sudo apt-get install -y systemd-container libcap2-bin curl
```

### Memahami utilitas dan perintah sistem

- `systemctl`: Utilitas CLI utama untuk memeriksa dan mengontrol manajer sistem dan layanan systemd.
- `journalctl`: Mengkueri dan menganalisis log yang dihasilkan oleh layanan jurnal systemd (`systemd-journald`).
- `systemd-analyze`: Memprofilkan dan mendiagnosis waktu boot-up, bottleneck critical-chain, dan dependensi unit.
- `systemd-container`: Menyediakan alat untuk kontainerisasi systemd-nspawn dan inspeksi namespace.

Periksa performa boot sistem segera:

```bash
systemd-analyze time && systemd-analyze critical-chain
```

- `time`: Merinci waktu yang dihabiskan di firmware, bootloader, inisialisasi kernel, dan startup layanan userspace.
- `critical-chain`: Mencetak pohon unit kritis waktu yang secara langsung menunda tercapainya target boot default (`graphical.target` atau `multi-user.target`).

---

## 3. Langkah 2: Membuat Biner Aplikasi Terisolasi (/usr/local/bin/micro-api)

Untuk memahami orkestrasi systemd, buat skrip daemon tiruan produksi yang menyimulasikan microservice HTTP:

```bash
sudo tee /usr/local/bin/micro-api << 'EOF' > /dev/null
#!/usr/bin/env python3
import http.server, socketserver, os, signal, sys

PORT = 8085

class APIHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(f"OK: Micro-API running on PID {os.getpid()} UID {os.getuid()}\n".encode())

print(f"[STARTUP] Starting micro-api on port {PORT}...")
with socketserver.TCPServer(("", PORT), APIHandler) as httpd:
    httpd.serve_forever()
EOF
sudo chmod 755 /usr/local/bin/micro-api
```

---

## 4. Langkah 3: Menulis Unit Layanan Systemd yang Diperkeras (/etc/systemd/system/micro-api.service)

Buat definisi unit layanan sistem khusus:

```bash
sudo nano /etc/systemd/system/micro-api.service
```

Masukkan konfigurasi berikut ke dalam file:

```ini
[Unit]
Description=Micro API Production Service
Documentation=https://internal.nusantara.id/docs/api
After=network.target network-online.target
Wants=network-online.target

[Service]
Type=simple
User=www-data
Group=www-data
WorkingDirectory=/tmp
ExecStart=/usr/local/bin/micro-api
Restart=on-failure
RestartSec=5s
TimeoutStopSec=10s

# Sandboxing and Security Isolation Directives
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectControlGroups=yes
RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX
CapabilityBoundingSet=CAP_NET_BIND_SERVICE

# Resource Throttling via cgroups v2
MemoryMax=256M
CPUQuota=50%

[Install]
WantedBy=multi-user.target
```

### Memahami konfigurasi yang baru saja dibuat baris demi baris

- `[Unit]`: Mendefinisikan metadata dan hubungan dependensi.
  - `Description=...`: Pengidentifikasi yang dapat dibaca manusia yang ditampilkan di `systemctl status` dan log jurnal.
  - `After=network.target network-online.target`: Mengatur urutan startup. Unit ini hanya akan dimulai **setelah** lapisan jaringan selesai diinisialisasi.
  - `Wants=network-online.target`: Membuat dependensi lemah yang menarik `network-online.target` ke dalam transaksi tanpa menggagalkan `micro-api` jika target tidak tersedia.
- `[Service]`: Mengonfigurasi eksekusi proses, siklus hidup, dan parameter keamanan.
  - `Type=simple`: Tipe layanan default. Systemd menganggap layanan telah dimulai segera setelah biner `ExecStart` di-fork dan dieksekusi.
  - `User=www-data` dan `Group=www-data`: Melepaskan hak istimewa root, menjalankan proses di bawah akun layanan unprivileged `www-data` (UID/GID 33).
  - `ExecStart=/usr/local/bin/micro-api`: Path absolut ke biner executable beserta argumennya. Penggunaan path relatif sangat dilarang dalam file unit systemd.
  - `Restart=on-failure`: Secara otomatis me-restart layanan jika proses keluar dengan kode keluar bukan nol, diakhiri oleh sinyal yang tidak tertangani, atau terkena batas waktu watchdog. Layanan **tidak** akan di-restart jika dihentikan secara normal dengan kode 0 (`systemctl stop`).
  - `RestartSec=5s`: Menunggu 5 detik sebelum mencoba me-restart proses yang gagal untuk mencegah perulangan crash yang membebani CPU.
  - `TimeoutStopSec=10s`: Mengirim `SIGTERM` saat stop, menunggu hingga 10 detik untuk proses pembersihan mandiri, dan mengeluarkan `SIGKILL` (sinyal 9) jika proses gagal berhenti.
- **Direktif Sandboxing (Isolasi Namespace Kernel):**
  - `NoNewPrivileges=yes`: Menyetel flag `PR_SET_NO_NEW_PRIVS` via `prctl()`. Memastikan proses maupun anak-anaknya tidak pernah bisa memperoleh hak istimewa baru (memblokir eksekusi SUID dan eskalasi capability).
  - `ProtectSystem=strict`: Me-mount seluruh hierarki filesystem (`/usr`, `/boot`, `/etc`, `/bin`, `/sbin`) sebagai **read-only** untuk mount namespace proses ini.
  - `ProtectHome=yes`: Menjadikan `/root`, `/home`, dan `/run/user` benar-benar tidak dapat diakses dan tidak terlihat oleh daemon.
  - `PrivateTmp=yes`: Me-mount direktori `/tmp` dan `/var/tmp` pribadi yang terisolasi untuk proses menggunakan namespace filesystem pribadi, mencegah pengintaian file atau serangan symlink terhadap file sementara pengguna lain.
  - `PrivateDevices=yes`: Me-mount namespace `/dev` minimal yang hanya berisi pseudodevice (`/dev/null`, `/dev/zero`, `/dev/urandom`), menyembunyikan disk fisik dan perangkat serial perangkat keras.
  - `ProtectKernelTunables=yes`: Me-mount `/proc/sys`, `/sys`, `/proc/sysrq-trigger`, dan `/proc/latency_stats` sebagai read-only.
  - `RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX`: Membatasi alokasi socket secara ketat hanya untuk IPv4, IPv6, dan socket lokal UNIX. Memblokir keluarga protokol yang tidak lazim (`AF_PACKET`, `AF_NETLINK`).
  - `CapabilityBoundingSet=CAP_NET_BIND_SERVICE`: Menghapus semua Linux capabilities kernel kecuali kemampuan untuk mengikat socket jaringan.
- **Batasan Sumber Daya (cgroups v2):**
  - `MemoryMax=256M`: Memberlakukan batas memori absolut 256 MiB. Jika proses melebihi batas ini, pengontrol memori cgroup kernel akan memicu OOM killer khusus untuk unit ini.
  - `CPUQuota=50%`: Membatasi total konsumsi CPU di semua core hingga maksimum setara dengan setengah dari satu core CPU.
- `[Install]`: Mengontrol perilaku saat menjalankan `systemctl enable`.
  - `WantedBy=multi-user.target`: Membuat symbolic link di dalam `/etc/systemd/system/multi-user.target.wants/` yang mengarah kembali ke unit ini, memastikannya berjalan otomatis saat booting normal.

---

## 5. Langkah 4: Memvalidasi Sintaks Unit, Me-reload Daemon, dan Memulai Layanan

Periksa kesalahan sintaks konfigurasi unit:

```bash
systemd-analyze verify /etc/systemd/system/micro-api.service
```

### Memahami perintah validasi

- `systemd-analyze verify`: Mem-parsing file unit, memeriksa ejaan direktif, mengonfirmasi keberadaan path target, dan memvalidasi opsi keamanan tanpa mengeksekusi daemon. Jika sintaks benar, perintah ini tidak menghasilkan output apa pun dan mengembalikan kode keluar 0.

Beri tahu systemd untuk me-reload grafik dependensi unit dari disk:

```bash
sudo systemctl daemon-reload
```

Aktifkan dan mulai layanan:

```bash
sudo systemctl enable --now micro-api.service
```

- `--now`: Mengaktifkan unit secara atomik (membuat symlink di `multi-user.target.wants`) dan langsung memulainya dalam satu perintah.

Periksa status layanan dan batasan cgroup yang aktif:

```bash
systemctl status micro-api.service
```

Output yang diharapkan:
```
● micro-api.service - Micro API Production Service
     Loaded: loaded (/etc/systemd/system/micro-api.service; enabled; preset: enabled)
     Active: active (running) since ...
   Main PID: 14210 (micro-api)
      Tasks: 1 (limit: 4652)
     Memory: 12.4M (peak: 14.1M, max: 256.0M)
        CPU: 45ms
     CGroup: /system.slice/micro-api.service
             └─14210 /usr/bin/python3 /usr/local/bin/micro-api
```

Verifikasi bahwa layanan mendengarkan pada port 8085 dan merespons:

```bash
curl http://127.0.0.1:8085
```

Output:
```
OK: Micro-API running on PID 14210 UID 33
```

---

## 6. Langkah 5: Mengimplementasikan Layanan Socket-Activated (systemd.socket)

Aktivasi socket memungkinkan systemd untuk membuka dan mendengarkan port jaringan bahkan sebelum daemon dimulai. Ketika koneksi pertama tiba, systemd meneruskan file descriptor socket yang terbuka ke layanan dan memulai proses sesuai permintaan. Hal ini memungkinkan cold start tanpa latensi dan pemulihan instan saat crash tanpa memutus koneksi TCP yang sedang berlangsung.

Buat definisi socket `/etc/systemd/system/micro-api.socket`:

```bash
sudo nano /etc/systemd/system/micro-api.socket
```

Masukkan konfigurasi ini ke dalam file:

```ini
[Unit]
Description=Socket for Micro API Service

[Socket]
ListenStream=8085
Accept=no
BindIPv6Only=both

[Install]
WantedBy=sockets.target
```

### Memahami konfigurasi yang baru saja dibuat

- `ListenStream=8085`: Menginstruksikan systemd untuk segera mengikat dan mendengarkan pada TCP port 8085 di semua alamat IPv4/IPv6.
- `Accept=no`: Mengarahkan systemd untuk meneruskan listening socket ke satu instance daemon tunggal (`micro-api.service`) daripada membuat instance terpisah per koneksi.

Perbarui unit layanan untuk diasosiasikan dengan socket:

```bash
sudo systemctl stop micro-api.service
sudo systemctl daemon-reload
sudo systemctl enable --now micro-api.socket
```

Verifikasi bahwa systemd memegang socket sementara layanannya sendiri tidak aktif:

```bash
systemctl is-active micro-api.socket && systemctl is-active micro-api.service
```

Output:
```
active
inactive
```

Sekarang kirim permintaan HTTP uji:

```bash
curl http://127.0.0.1:8085
```

Systemd mencegat paket SYN yang masuk, melakukan fork `micro-api.service`, meneruskan deskriptor socket, dan melayani permintaan secara mulus!

---

## 7. Langkah 6: Break It, Diagnose It, Fix It (Rekayasa Kegagalan)

---

### Skenario Kegagalan 1: Izin Sandboxing Ditolak (ProtectSystem Memblokir Penulisan Log)

**Kesalahan yang Disuntikkan:**  
Seorang engineer memperbarui `/usr/local/bin/micro-api` untuk menulis log audit operasional langsung ke `/var/log/api.log`:

```bash
sudo sed -i 's|print(f"\[STARTUP\]|open("/var/log/api.log", "a").write("START\\n"); print(f"\[STARTUP\]|' /usr/local/bin/micro-api
sudo systemctl restart micro-api.service
```

**Gejala yang Teramati:**  
Layanan gagal dimulai:

```bash
systemctl status micro-api.service
```

Output:
```
Active: failed (Result: exit-code)
Process: 15302 ExecStart=/usr/local/bin/micro-api (code=exited, status=1/FAILURE)
```

**Prosedur Diagnostik:**  
1. Periksa jurnal systemd untuk traceback pasti:
   ```bash
   journalctl -u micro-api.service -n 20 --no-pager
   ```
   Output:
   ```
   PermissionError: [Errno 30] Read-only file system: '/var/log/api.log'
   ```
2. Pahami kegagalan isolasi: `ProtectSystem=strict` me-mount `/var` dan `/var/log` sebagai read-only. Meskipun file dimiliki oleh `www-data`, namespace mount VFS kernel memblokir penulisan dengan kode `EROFS`.

**Solusi:**  
Berikan izin tulis eksplisit ke direktori spesifik tersebut menggunakan `ReadWritePaths=`:

Buka `/etc/systemd/system/micro-api.service` dan tambahkan di bawah `[Service]`:

```ini
ReadWritePaths=/var/log
```

Muat ulang konfigurasi dan restart layanan:

```bash
sudo systemctl daemon-reload && sudo systemctl restart micro-api.service
systemctl is-active micro-api.service
```
Output: `active`.

---

### Skenario Kegagalan 2: Batas Memori Terlampaui (cgroups OOM Killer Terpicu)

**Kesalahan yang Disuntikkan:**  
Seorang engineer menulis skrip yang mengalokasikan array masif sebesar 500 MiB di memori, melebihi batasan `MemoryMax=256M`.

**Gejala yang Teramati:**  
Layanan tiba-tiba berhenti:

```bash
journalctl -u micro-api.service -e --no-pager | grep -i oom
```

Output:
```
systemd[1]: micro-api.service: A process of this unit was killed by the OOM killer.
systemd[1]: micro-api.service: Main process exited, code=killed, status=9/KILL
systemd[1]: micro-api.service: Consumed 255.8M CPU time...
```

**Prosedur Diagnostik:**  
1. Periksa event memory cgroup:
   ```bash
   systemctl show micro-api.service -p MemoryCurrent -p MemoryMax
   ```
2. Konfirmasikan bahwa proses dihentikan paksa oleh pengontrol cgroup kernel alih-alih sinyal proses normal.

**Solusi:**  
1. Profilkan dan optimalkan penggunaan memori aplikasi agar tetap berada dalam batas wajar.
2. Jika beban sah membutuhkan lebih banyak RAM, sesuaikan `MemoryMax=512M` dalam file `/etc/systemd/system/micro-api.service`, jalankan `sudo systemctl daemon-reload`, dan restart layanan.

---

## 8. Langkah 7: Tantangan Penguasaan Praktis & Kriteria Penerimaan

Tulis pemeriksa kesehatan sistem dan timer pencadangan menggunakan unit `.timer` systemd:

1. **Persyaratan:**
   - Buat skrip `/usr/local/bin/sys-snapshot.sh` yang menulis beban sistem dan statistik memori ke `/var/log/sys-snapshot.log`.
   - Buat layanan systemd one-shot `/etc/systemd/system/sys-snapshot.service` (`Type=oneshot`).
   - Buat timer systemd berkala `/etc/systemd/system/sys-snapshot.timer` yang dijadwalkan untuk terpicu setiap 15 menit.
   - Verifikasi status timer dengan `systemctl list-timers`.

### Implementasi

Buat skrip snapshot:

```bash
sudo tee /usr/local/bin/sys-snapshot.sh << 'EOF' > /dev/null
#!/usr/bin/env bash
set -euo pipefail
echo "[$(date)] LOAD: $(cat /proc/loadavg) | MEM: $(free -h | awk '/Mem:/ {print $3 "/" $2}')" >> /var/log/sys-snapshot.log
EOF
sudo chmod 750 /usr/local/bin/sys-snapshot.sh
```

Buat `/etc/systemd/system/sys-snapshot.service`:

```ini
[Unit]
Description=Take System Performance Snapshot

[Service]
Type=oneshot
ExecStart=/usr/local/bin/sys-snapshot.sh
```

Buat `/etc/systemd/system/sys-snapshot.timer`:

```ini
[Unit]
Description=Trigger System Snapshot Every 15 Minutes

[Timer]
OnBootSec=2min
OnUnitActiveSec=15min
Persistent=true

[Install]
WantedBy=timers.target
```

Aktifkan dan jalankan timer:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now sys-snapshot.timer
systemctl list-timers --all | grep sys-snapshot
```

Output yang diharapkan:
```
sys-snapshot.timer sys-snapshot.service ...
```
Timer kini siap dan akan terpicu secara andal sesuai jadwal.
