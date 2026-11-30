---
i18n:
  source: subjects/networking/d4-routing-and-namespaces.md
  source_hash: 60c971a634d0
  status: translated
---

# D4: Subsistem Perutean Linux, Policy Routing, dan Network Namespaces

**Domain:** D — Rekayasa Jaringan (Network Engineering)  
**Status:** Selesai  
**Prasyarat:** D1 (Lapisan Fisik, Lapisan Data Link, dan Ethernet), D2 (Pengalamatan IP & Subnetting), D3 (Lapisan Transport & Socket).

---

## 1. Tantangan Rekayasa: Penerusan Paket Kernel, Policy Routing Multi-Tabel, dan Isolasi Namespace

Ketika sebuah host Linux memiliki beberapa antarmuka jaringan atau bertindak sebagai gateway multi-homed yang menghubungkan subnet berbeda (`10.0.1.0/24` LAN Internal, `10.0.2.0/24` DMZ, dan uplink publik), kernel harus memutuskan untuk setiap paket:
- Antarmuka jaringan mana yang harus mentransmisikan paket?
- Alamat IP atau MAC next-hop mana yang harus menerimanya?
- Tabel routing mana yang harus membuat keputusan?

Perutean standar Linux menggunakan **Penerusan Berbasis Tujuan (Destination-Based Forwarding)** melalui tabel tunggal (`main`). Kernel memeriksa IP tujuan paket dan menerapkan **Longest-Prefix Match (LPM)**: rute host `/32` yang spesifik mengalahkan rute subnet `/24`, yang pada gilirannya mengalahkan gateway default `/0`.

Namun, perutean tabel tunggal standar gagal dalam skenario produksi kritis:
1. **Perutean Asimetris Multi-Homed:** Ketika server memiliki dua koneksi jaringan (misalnya dua ISP atau jalur data Manajemen vs Publik), lalu lintas yang tiba di Antarmuka 2 akan mencoba membalas menggunakan gateway default di Antarmuka 1! Klien jarak jauh menolak paket karena ketidakcocokan IP, dan firewall membuangnya karena desinkronisasi status.
2. **Paket Dibuang Karena Reverse Path Filtering (`rp_filter`):** Ketika Linux menerima paket pada antarmuka A, RFC 3704 Reverse Path Filtering memeriksa apakah kernel akan merutekan balasan kembali keluar dari antarmuka A. Dalam topologi perutean asimetris, pemfilteran ketat (`rp_filter = 1`) secara diam-diam membuang lalu lintas yang valid!
3. **Tabrakan Tumpukan Jaringan Multi-Tenant:** Menjalankan beberapa lingkungan kontainer yang terisolasi pada satu host memerlukan tabel routing yang terisolasi, antarmuka loopback independen, aturan firewall privat, dan namespace socket terpisah.

**Routing Policy Database (RPDB / `ip rule`)** dan **Network Namespaces (`ip netns`)** Linux memecahkan tantangan ini:
- **Policy-Based Routing (PBR):** Mengirimkan paket ke tabel routing independen khusus berdasarkan IP sumber, antarmuka masuk, atau firewall mark (`fwmark`).
- **Network Namespaces:** Memvirtualisasikan seluruh tumpukan protokol jaringan Linux (antarmuka, tabel routing, cache tetangga, socket, dan rantai Netfilter) per grup proses.

Misi operasional kita dalam pembelajaran ini:
- Mengaktifkan penerusan IP kernel dan menyesuaikan Reverse Path Filtering (`rp_filter = 2`) di `/etc/sysctl.d/99-routing.conf`.
- Mengueri dan mensimulasikan keputusan Forwarding Information Base (FIB) kernel menggunakan `ip route get`.
- Menerapkan Policy-Based Routing dengan tabel routing kustom di `/etc/iproute2/rt_tables` dan `ip rule`.
- Membangun network namespace yang terisolasi (`ns-prod`), menghubungkannya ke host melalui pasangan virtual Ethernet (`veth`), dan memverifikasi isolasi tumpukan.
- Merusak, mendiagnosis, dan memperbaiki kegagalan perutean dan namespace yang sebenarnya.

---

## 2. Langkah 1: Instalasi Alat Perutean dan Konfigurasi Penerusan Kernel

Masuk ke node Linux sebagai administrator:

```bash
sudo apt-get update && sudo apt-get install -y iproute2 traceroute tcpdump
```

Konfigurasikan kernel untuk mengaktifkan penerusan paket IP dan menyetel Reverse Path Filtering ke mode longgar (loose mode):

```bash
sudo nano /etc/sysctl.d/99-routing.conf
```

Masukkan konfigurasi persis ini ke dalam file:

```ini
# Enable IPv4 packet forwarding between interfaces
net.ipv4.ip_forward = 1

# Configure Loose Reverse Path Filtering (RFC 3704)
net.ipv4.conf.all.rp_filter = 2
net.ipv4.conf.default.rp_filter = 2
```

### Pahami pengaturan sysctl baris demi baris

- `net.ipv4.ip_forward = 1`: Mengaktifkan perutean paket transit antara antarmuka jaringan fisik dan virtual.
- `rp_filter = 2`: **Loose Reverse Path Filtering.**
  - `0`: Tidak ada pemeriksaan jalur balik (rentan terhadap spoofing).
  - `1`: **Mode Ketat (Strict Mode).** Paket masuk akan dibuang kecuali IP sumbernya dapat dijangkau melalui antarmuka yang tepat saat paket tiba. Ini merusak multi-homing dan perutean asimetris!
  - `2`: **Mode Longgar (Loose Mode).** Paket masuk diterima selama IP sumbernya dapat dijangkau melalui antarmuka *apa pun* di sistem. Ini memberikan pertahanan anti-spoofing sekaligus memungkinkan perutean asimetris berfungsi.

Terapkan parameter:

```bash
sudo sysctl -p /etc/sysctl.d/99-routing.conf
```

---

## 3. Langkah 2: Memeriksa Forwarding Information Base (FIB) dan Longest-Prefix Match

Periksa tabel routing utama:

```bash
ip route show table main
```

Contoh output:

```
default via 10.0.1.254 dev eth0 onlink 
10.0.1.0/24 dev eth0 proto kernel scope link src 10.0.1.10 
10.0.2.0/24 via 10.0.1.254 dev eth0 
10.0.2.10 via 10.0.1.250 dev eth0 
```

### Uji Keputusan Perutean Kernel Menggunakan ip route get

Perintah `ip route get` meminta kernel untuk mengeksekusi algoritma pencarian FIB-nya dan mengembalikan rute tepat yang akan dipilih untuk IP tujuan tertentu:

```bash
ip route get 10.0.1.50
ip route get 10.0.2.15
ip route get 10.0.2.10
ip route get 1.1.1.1
```

### Pahami Aturan Longest-Prefix Match (LPM)

Perhatikan bagaimana kernel memilih rute untuk tujuan dalam tabel contoh di atas:
1. `ip route get 10.0.1.50`: Cocok dengan `10.0.1.0/24` (24 bit). Rute menyatakan `scope link`, sehingga paket ditransmisikan langsung pada `eth0` melalui ARP.
2. `ip route get 10.0.2.15`: Cocok dengan `10.0.2.0/24` (24 bit). Rute mengarahkan lalu lintas `via 10.0.1.254`.
3. `ip route get 10.0.2.10`: Cocok dengan **keduanya** `10.0.2.0/24` (24 bit) dan `10.0.2.10/32` (32 bit). **Rute /32 menang!** Kernel meneruskan paket `via 10.0.1.250` karena **panjang prefiks selalu mengalahkan metrik dan rute default**.
4. `ip route get 1.1.1.1`: Hanya cocok dengan `0.0.0.0/0` (0 bit). Diteruskan `via 10.0.1.254`.

---

## 4. Langkah 3: Menerapkan Policy-Based Routing (PBR / ip rule)

Pertimbangkan server dengan dua antarmuka jaringan:
- `eth0`: Jaringan primer (`10.0.1.10/24`, gateway `10.0.1.254`).
- `eth1`: Jaringan sekunder (`200.200.200.254/24`, gateway `200.200.200.1`).

Jika klien eksternal terhubung ke `200.200.200.254`, balasan server harus keluar dari `eth1` melalui `200.200.200.1`. Di bawah perutean standar, balasan akan keluar dari `eth0` melalui `10.0.1.254` karena `main` hanya memiliki satu rute default, yang merusak koneksi.

### Tentukan Tabel Perutean Kustom di /etc/iproute2/rt_tables

Tetapkan pengidentifikasi yang dapat dibaca manusia ke tabel kustom `100`:

```bash
echo "100 isp2" | sudo tee -a /etc/iproute2/rt_tables
```

Periksa registri tabel:

```bash
cat /etc/iproute2/rt_tables
```

- Tabel sistem: `255` (`local`), `254` (`main`), `253` (`default`).
- Tabel kustom: `100` (`isp2`).

### Isi Tabel isp2 dan Tambahkan Aturan Kebijakan Perutean

Tambahkan rute default khusus ke dalam tabel `isp2`:

```bash
sudo ip route add 200.200.200.0/24 dev eth1 proto kernel scope link src 200.200.200.254 table isp2
sudo ip route add default via 200.200.200.1 dev eth1 table isp2
```

Tambahkan aturan kebijakan yang mengarahkan paket apa pun dengan IP sumber `200.200.200.254` untuk berkonsultasi dengan tabel `isp2`:

```bash
sudo ip rule add from 200.200.200.254/32 table isp2 priority 1000
```

Periksa Routing Policy Database (RPDB):

```bash
ip rule show
```

Output:
```
0:	from all lookup local
1000:	from 200.200.200.254 lookup isp2
32766:	from all lookup main
32767:	from all lookup default
```

### Pahami urutan evaluasi RPDB

- Kernel mengevaluasi aturan dalam urutan menaik dari **nomor prioritas** (nomor lebih rendah = prioritas lebih tinggi).
- `priority 0`: Selalu memeriksa tabel `local` (mengirimkan paket yang ditujukan untuk IP host lokal).
- `priority 1000`: Jika IP sumber paket adalah `200.200.200.254`, cari di tabel `isp2`.
- `priority 32766`: Semua lalu lintas lainnya jatuh ke tabel `main`.

Simulasikan pencarian dengan IP sumber:

```bash
ip route get 1.1.1.1 from 200.200.200.254
```

Output:
```
1.1.1.1 from 200.200.200.254 via 200.200.200.1 dev eth1 table isp2 uid 0
```
Kernel dengan bersih memilih `eth1` dan tabel `isp2`, menjamin perutean yang simetris!

---

## 5. Langkah 4: Membangun Tumpukan Jaringan Terisolasi dengan ip netns dan Pasangan veth

Sekarang kita akan membangun tumpukan jaringan yang benar-benar terisolasi menggunakan Linux Network Namespaces.

### Buat Namespace dan Pasangan Virtual Ethernet

Buat namespace bernama `ns-prod`:

```bash
sudo ip netns add ns-prod
```

Verifikasi bahwa namespace ada:

```bash
ip netns list
```

Buat pasangan Virtual Ethernet (`veth`). Pasangan `veth` berperilaku seperti kabel patch perangkat lunak dua arah:

```bash
sudo ip link add veth-host type veth peer name veth-ns
```

Pindahkan endpoint `veth-ns` ke dalam `ns-prod`:

```bash
sudo ip link set veth-ns netns ns-prod
```

### Konfigurasi Alamat IP dan Status Tautan

Konfigurasikan sisi host (`veth-host`):

```bash
sudo ip addr add 10.200.1.1/24 dev veth-host
sudo ip link set veth-host up
```

Konfigurasikan sisi namespace (`veth-ns`):

```bash
sudo ip netns exec ns-prod ip link set lo up
sudo ip netns exec ns-prod ip addr add 10.200.1.2/24 dev veth-ns
sudo ip netns exec ns-prod ip link set veth-ns up
sudo ip netns exec ns-prod ip route add default via 10.200.1.1
```

### Pahami sintaks eksekusi namespace

- `ip netns exec ns-prod <command>`: Mengeksekusi biner yang ditentukan di dalam konteks jaringan terisolasi dari `ns-prod`.
- `ip link set lo up`: **Langkah wajib.** Setiap network namespace baru dimulai dengan antarmuka loopback dalam status `DOWN`. Aplikasi yang berjalan di dalam namespace tidak dapat berkomunikasi secara lokal pada `127.0.0.1` sampai `lo` diaktifkan!

### Uji Konektivitas Antar-Namespace

Lakukan ping dari namespace ke host:

```bash
sudo ip netns exec ns-prod ping -c 2 10.200.1.1
```

Periksa socket listening di dalam namespace:

```bash
sudo ip netns exec ns-prod ss -lntup
```

Output menampilkan nol socket, benar-benar terisolasi dari layanan SSH dan web yang mendengarkan pada host!

---

## 6. Langkah 5: Rusak, Diagnosis, Perbaiki (Break It, Diagnose It, Fix It)

### Skenario Kegagalan 1: Paket Dibuang Karena rp_filter Ketat dalam Perutean Asimetris

**Kesalahan yang Disuntikkan:**  
Seorang administrator memberlakukan Reverse Path Filtering yang ketat pada semua antarmuka:

```bash
sudo sysctl -w net.ipv4.conf.all.rp_filter=1
sudo sysctl -w net.ipv4.conf.eth1.rp_filter=1
```

**Gejala yang Terlihat:**  
Klien eksternal tidak dapat terhubung ke `200.200.200.254` pada `eth1`. Paket masuk tiba di `eth1` (terlihat di `tcpdump`), namun kernel membuangnya secara diam-diam sebelum aplikasi apa pun menerimanya.

**Prosedur Diagnostik:**  
1. Di `tcpdump`, amati paket `SYN` masuk yang tiba di `eth1`.
2. Periksa penghitung buangan kernel:
   ```bash
   netstat -s | grep -i filter
   ```
   Atau periksa `/proc/net/snmp`. Penghitung `IPInAddrErrors` meningkat dengan setiap paket masuk.
3. Karena tabel `main` memiliki gateway default yang mengarah ke luar `eth0`, ketika paket tiba di `eth1`, pemeriksaan ketat `rp_filter=1` menguji: "Jika saya membalas pengirim ini, apakah rute saya akan menggunakan `eth1`?" Karena tabel `main` menyatakan `eth0`, tes gagal dan paket langsung dibuang.

**Solusi:**  
Setel `rp_filter = 2` (Mode longgar) pada semua antarmuka:
```bash
sudo sysctl -w net.ipv4.conf.all.rp_filter=2
sudo sysctl -w net.ipv4.conf.eth1.rp_filter=2
```

---

### Skenario Kegagalan 2: Jaringan Tidak Dapat Dijangkau Karena Rute Terlupakan di Tabel Kebijakan

**Kesalahan yang Disuntikkan:**  
Seorang administrator menambahkan `ip rule` yang mengarah ke tabel kustom `100`, tetapi lupa menambahkan rute default di dalam tabel `100`:

```bash
sudo ip route flush table isp2
```

**Gejala yang Terlihat:**  
Proses yang terikat pada IP sumber `200.200.200.254` gagal terhubung keluar dengan pesan kesalahan:
```
connect: Network is unreachable
```

**Prosedur Diagnostik:**  
Uji pencarian dengan `ip route get`:
```bash
ip route get 1.1.1.1 from 200.200.200.254
```
Output:
```
RTNETLINK answers: Network is unreachable
```
Aturan mencocokkan tabel `isp2`, tetapi tabel `isp2` kosong! Kernel tidak secara otomatis beralih kembali ke tabel `main` kecuali aturan `throw` eksplisit dikonfigurasi.

**Solusi:**  
Tambahkan kembali rute default ke tabel `isp2`:
```bash
sudo ip route add default via 200.200.200.1 dev eth1 table isp2
```

---

## 7. Langkah 6: Tantangan Praktis Rekayasa (Practical Engineering Challenge)

Untuk membuktikan penguasaan perutean, policy routing, dan network namespace:

1. **Otomatiskan Sandbox Aplikasi Terisolasi (`sandbox-netns.sh`):**
   - Buat namespace `ns-test`.
   - Buat `veth-test1` dan `veth-test2`.
   - Tetapkan `10.99.1.1/24` ke sisi host dan `10.99.1.2/24` ke sisi namespace.
   - Mulai server HTTP pada port 8080 di dalam `ns-test` (`python3 -m http.server 8080`).
   - Tunjukkan bahwa `curl http://10.99.1.2:8080` berhasil dari host, namun `ss -lntp` pada host TIDAK menampilkan port 8080 terbuka.
2. **Kriteria Verifikasi:**
   - Jalankan skrip pengujian dan verifikasi kode keluar 0 yang bersih.
   - Konfirmasikan isolasi proses dan socket lengkap antara host dan namespace.
