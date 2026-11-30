---
i18n:
  source: subjects/networking/d2-ip-addressing-subnetting.md
  source_hash: ea42fe46386c
  status: translated
---

# D2: Pengalamatan IP, Subnetting, dan Resolusi Alamat (ARP / ICMP)

**Domain:** D — Rekayasa Jaringan (Network Engineering)  
**Status:** Selesai  
**Prasyarat:** D1 (Lapisan Fisik, Lapisan Data Link, dan Ethernet), dasar aritmatika biner.

---

## 1. Tantangan Rekayasa: Pengalamatan Logis, Subnetting Hierarkis, dan Resolusi

Pengiriman Ethernet Layer 2 beroperasi secara eksklusif dalam satu broadcast domain menggunakan alamat MAC 48-bit. Jika setiap mesin di internet global berbagi satu jaringan Ethernet datar, setiap paket siaran (broadcast) akan mengganggu setiap CPU di Bumi, dan switch akan memerlukan miliaran alamat MAC dalam memori perangkat keras mereka.

Untuk menskalakan jutaan jaringan heterogen, **Lapisan Jaringan (Layer 3)** memperkenalkan abstraksi pengalamatan hierarkis universal: **Internet Protocol (IPv4 dan IPv6)**.

Alamat IP pada dasarnya bersifat topologis:
- Alamat ini dibagi menjadi **Prefiks Jaringan (Network Prefix)** (mengidentifikasi subnet atau "jalan") dan **Pengidentifikasi Host (Host Identifier)** (mengidentifikasi node atau "rumah" tertentu).
- Router meneruskan lalu lintas secara ketat berdasarkan prefiks jaringan, menggabungkan jutaan perangkat ke dalam tabel routing yang dapat dikelola.

Dalam infrastruktur enterprise yang mengoperasikan prefiks privat `10.0.0.0/16`:
- Beberapa subnet fungsional harus dipartisi secara bersih tanpa tumpang tindih:
  - LAN Internal: `10.0.1.0/24` (Gateway: `10.0.1.254`, Layanan Inti: `10.0.1.10`)
  - DMZ: `10.0.2.0/24` (Gateway: `10.0.2.254`, Load Balancer: `10.0.2.10`)
  - Kolam VPN: `10.0.10.0/24`
- Ketika sebuah host mentransmisikan paket, kernel harus menentukan secara matematis apakah tujuan tersebut **on-link** (dapat dijangkau langsung melalui siaran ARP Layer 2) atau **off-link** (memerlukan transmisi ke alamat MAC default gateway).
- Jika seorang administrator mengonfigurasi subnet mask yang salah, IP duplikat, atau gateway yang tidak dapat dijangkau, host menjadi tidak dapat dijangkau atau mulai salah merutekan lalu lintas lokal.

Misi operasional kita dalam pembelajaran ini:
- Memasang dan mengoperasikan utilitas perhitungan subnet dan diagnostik jaringan (`ipcalc`, `iproute2`, `traceroute`, `iputils-ping`).
- Menghitung batas jaringan, alamat siaran (broadcast), dan rentang host yang dapat digunakan menggunakan aritmatika bitwise CIDR.
- Mengonfigurasi pengalamatan statis persisten IPv4 dan IPv6 di `/etc/network/interfaces`.
- Memeriksa dan memanipulasi cache Address Resolution Protocol (**ARP**) kernel menggunakan `ip neigh`.
- Melacak jalur paket Layer 3 dan menganalisis mekanisme Time to Live (**TTL**).
- Merusak, mendiagnosis, dan memperbaiki kegagalan pengalamatan IP dan resolusi ARP yang sebenarnya.

---

## 2. Langkah 1: Instalasi Subnetting dan Utilitas Diagnostik Jaringan

Masuk ke node Linux sebagai administrator:

```bash
sudo apt-get update && sudo apt-get install -y ipcalc iproute2 traceroute iputils-ping arping
```

### Pahami perintah dan paket yang diinstal

- `sudo`: Meningkatkan hak eksekusi ke root.
- `apt-get update`: Menyegarkan metadata repositori paket dari cermin Debian.
- `apt-get install -y`: Menginstal paket yang ditentukan secara non-interaktif (`-y`).
- `ipcalc`: Kalkulator jaringan IP praktis yang menghitung alamat broadcast, ID jaringan, netmask, dan rentang host dari notasi prefiks CIDR.
- `iproute2`: Toolkit jaringan Linux modern yang menyediakan `ip addr`, `ip neigh`, dan `ip route`.
- `traceroute`: Alat diagnostik jalur yang mengidentifikasi setiap hop Layer 3 antara sumber dan tujuan menggunakan paket TTL yang meningkat.
- `iputils-ping`: Utilitas echo ICMP standar untuk mengukur latensi bolak-balik dan kehilangan paket.
- `arping`: Mengirimkan permintaan ARP Layer 2 untuk memeriksa alamat IP pada segmen Ethernet lokal, penting untuk mendeteksi tabrakan IP.

---

## 3. Langkah 2: Perhitungan Subnet dan Mekanisme CIDR (ipcalc)

Hitung parameter jaringan untuk subnet internal kita (`10.0.1.10/24`):

```bash
ipcalc 10.0.1.10/24
```

### Pahami output ipcalc dan aritmatika bitwise

Contoh output:

```
Address:   10.0.1.10            00001010.00000000.00000001. 00001010
Netmask:   255.255.255.0 = 24   11111111.11111111.11111111. 00000000
Wildcard:  0.0.0.255            00000000.00000000.00000000. 11111111
=>
Network:   10.0.1.0/24          00001010.00000000.00000001. 00000000
HostMin:   10.0.1.1             00001010.00000000.00000001. 00000001
HostMax:   10.0.1.254           00001010.00000000.00000001. 11111110
Broadcast: 10.0.1.255           00001010.00000000.00000001. 11111111
Hosts/Net: 254                  Class A, Private Internet
```

- **Logika Bitwise AND:** Kernel menentukan ID Jaringan dengan melakukan operasi `AND` bitwise antara alamat IP 32-bit dan subnet mask 32-bit:
  $$\text{Network ID} = \text{IP Address} \ \& \ \text{Subnet Mask}$$
- `Address: 10.0.1.10`: Alamat host yang ditetapkan.
- `Netmask: 255.255.255.0 = 24`: Mask 24-bit yang berdekatan dari bit `1`. 24 bit pertama mewakili prefiks jaringan; 8 bit sisanya mewakili pengidentifikasi host ($2^8 = 256$ total alamat).
- `Network: 10.0.1.0`: Alamat dasar subnet. Semua bit host disetel ke `0`. Tidak dapat ditetapkan ke host.
- `Broadcast: 10.0.1.255`: Alamat siaran Layer 3. Semua bit host disetel ke `1`. Paket yang dikirim ke alamat ini dikirimkan ke semua node pada segmen lokal.
- `HostMin / HostMax`: Rentang alamat host yang dapat digunakan (`10.0.1.1` hingga `10.0.1.254`, dengan total 254 alamat host yang dapat digunakan).

### Variable Length Subnet Masking (VLSM)

Jika suatu organisasi perlu mempartisi jaringan `/24` menjadi segmen-segmen terisolasi yang lebih kecil (misalnya memisahkan server dari manajemen):
- Mask `/25` menyediakan 2 subnet dengan masing-masing 126 host yang dapat digunakan (`10.0.1.0/25` dan `10.0.1.128/25`).
- Mask `/26` menyediakan 4 subnet dengan masing-masing 62 host yang dapat digunakan (`10.0.1.0/26`, `10.0.1.64/26`, `10.0.1.128/26`, `10.0.1.192/26`).
- Mask `/30` menyediakan 2 host yang dapat digunakan, yang secara historis digunakan untuk tautan router point-to-point.

---

## 4. Langkah 3: Konfigurasi Alamat Dual-Stack Statis (/etc/network/interfaces)

Buka `/etc/network/interfaces`:

```bash
sudo nano /etc/network/interfaces
```

Konfigurasikan `eth0` dengan alamat IPv4 dan IPv6 statis:

```conf
# Loopback interface
auto lo
iface lo inet loopback

# Primary Ethernet interface (Dual-Stack IPv4/IPv6)
auto eth0
iface eth0 inet static
    address 10.0.1.10/24
    gateway 10.0.1.254
    dns-nameservers 10.0.1.10 1.1.1.1
    dns-search nusantara.id

iface eth0 inet6 static
    address 2001:db8:1::10/64
    gateway 2001:db8:1::1
```

### Pahami apa yang baru saja Anda konfigurasikan baris demi baris

- `iface eth0 inet static`: Mendeklarasikan stanza konfigurasi statis IPv4.
- `address 10.0.1.10/24`: Menetapkan alamat IPv4 host dan panjang prefiks CIDR.
- `gateway 10.0.1.254`: Router default untuk lalu lintas off-link.
- `dns-nameservers`: Resolver DNS primer dan sekunder yang diisi ke dalam `/etc/resolv.conf`.
- `dns-search nusantara.id`: Akhiran domain default untuk pencarian nama host pendek.
- `iface eth0 inet6 static`: Mendeklarasikan stanza konfigurasi statis IPv6.
- `address 2001:db8:1::10/64`: Menetapkan Alamat Unicast Global (GUA) IPv6 128-bit. Prefiks `/64` adalah ukuran subnet standar di semua jaringan IPv6.
- `gateway 2001:db8:1::1`: Router IPv6 default.

Terapkan konfigurasi:

```bash
sudo ifdown eth0 && sudo ifup eth0
```

---

## 5. Langkah 4: Memeriksa Alamat Antarmuka dan Cache ARP Kernel

Verifikasi bahwa alamat IPv4 dan IPv6 telah ditetapkan ke antarmuka:

```bash
ip -4 addr show eth0
ip -6 addr show eth0
```

- Perhatikan bahwa `eth0` sekarang memiliki Alamat Unicast Global yang dikonfigurasi (`2001:db8:1::10/64`) dan **Link-Local Address** yang dibuat secara otomatis (`fe80::.../64 scope link`). Alamat link-local adalah wajib dalam IPv6 untuk penemuan router dan permintaan tetangga (neighbor solicitations).

Periksa tabel routing kernel:

```bash
ip route show
```

Output:
```
default via 10.0.1.254 dev eth0 onlink 
10.0.1.0/24 dev eth0 proto kernel scope link src 10.0.1.10
```

- `10.0.1.0/24 dev eth0 ... scope link`: Setiap paket yang ditujukan untuk `10.0.1.0/24` adalah **on-link**. Kernel mengetahui bahwa ia dapat mencapai tujuan secara langsung pada segmen Ethernet lokal tanpa menggunakan gateway.
- `default via 10.0.1.254 dev eth0`: Setiap paket yang ditujukan untuk subnet jarak jauh (seperti `10.0.2.10` atau `1.1.1.1`) adalah **off-link**. Kernel meneruskan paket ke alamat MAC milik default gateway `10.0.1.254`.

### Periksa Tabel Tetangga (Cache ARP)

Sebelum kernel dapat mentransmisikan frame IPv4 ke IP on-link, kernel harus menyelesaikan IP tujuan ke alamat MAC Ethernet menggunakan **Address Resolution Protocol (ARP)**.

Periksa cache tetangga kernel:

```bash
ip neigh show
```

Output:
```
10.0.1.254 dev eth0 lladdr 52:54:00:ab:cd:ef REACHABLE
10.0.1.50 dev eth0 lladdr 52:54:00:12:34:56 STALE
```

- `10.0.1.254`: Alamat IP yang telah diselesaikan.
- `dev eth0`: Antarmuka jaringan tempat tetangga berada.
- `lladdr 52:54:00:ab:cd:ef`: Alamat Lapisan Tautan (alamat MAC Ethernet) yang diselesaikan melalui ARP.
- `REACHABLE`: Tetangga telah merespons penyelidikan ARP dalam pengatur waktu keterjangkauan (biasanya 30 detik).
- `STALE`: Entri valid, tetapi belum mengirim lalu lintas baru-baru ini. Kernel akan memverifikasi ulang keterjangkauan sebelum mengirim paket berikutnya.

---

## 6. Langkah 5: Diagnosis Pengiriman Ujung-ke-Ujung dan TTL dengan ping dan traceroute

Uji konektivitas ICMP ke default gateway:

```bash
ping -c 3 10.0.1.254
```

### Pahami output ping

Output:
```
64 bytes from 10.0.1.254: icmp_seq=1 ttl=64 time=0.452 ms
```

- `icmp_seq=1`: Nomor urut Permintaan Echo ICMP.
- `ttl=64`: Time to Live di header Balasan Echo ICMP yang dikembalikan.
- `time=0.452 ms`: Waktu bolak-balik (RTT) yang diukur dari transmisi lokal hingga kedatangan balasan.

### Lacak Jalur Jaringan dan Analisis Penurunan TTL

Lacak jalur yang dirutekan ke IP eksternal:

```bash
traceroute -n 200.200.200.1
```

### Pahami cara kerja traceroute

1. `traceroute` mentransmisikan paket dengan `TTL=1`.
2. Router pertama (`10.0.1.254`) menerima paket dan mengurangi TTL:
   $$\text{TTL} = 1 - 1 = 0$$
3. Karena TTL mencapai 0, router membuang paket dan mengirimkan paket **ICMP Type 11 Code 0 (Time Exceeded)** kembali ke pengirim.
4. `traceroute` mencatat alamat IP router dan menghitung latensi.
5. `traceroute` kemudian mentransmisikan paket dengan `TTL=2`, mencapai hop berikutnya sebelum kedaluwarsa. Proses ini berulang hop-demi-hop hingga mencapai tujuan akhir, memetakan jalur Layer 3 yang lengkap.

---

## 7. Langkah 6: Rusak, Diagnosis, Perbaiki (Break It, Diagnose It, Fix It)

### Skenario Kegagalan 1: Kesalahan Konfigurasi Subnet Mask Menyebabkan Kegagalan Komunikasi Off-Link

**Kesalahan yang Disuntikkan:**  
Seorang administrator secara keliru mengonfigurasi `10.0.1.10` dengan mask `/16` (`255.255.0.0`) alih-alih `/24` (`255.255.255.0`):

```bash
sudo ip addr add 10.0.1.10/16 dev eth0
```

**Gejala yang Terlihat:**  
Host berkomunikasi secara normal dengan node di `10.0.1.0/24`, namun gagal total mencapai server di DMZ (`10.0.2.10`), meskipun gateway `10.0.1.254` dapat dijangkau.

**Prosedur Diagnostik:**  
1. Periksa tabel routing:
   ```bash
   ip route show
   ```
   Output menampilkan:
   ```
   10.0.0.0/16 dev eth0 proto kernel scope link src 10.0.1.10
   ```
2. Ketika host mengirimkan paket ke `10.0.2.10`, kernel memeriksa tabel routing-nya. Karena `10.0.2.10` berada di dalam `10.0.0.0/16`, kernel mengasumsikan `10.0.2.10` adalah **on-link** pada segmen switch lokal!
3. Host menyiarkan permintaan ARP (`Who has 10.0.2.10? Tell 10.0.1.10`). Karena `10.0.2.10` berada pada subnet DMZ terpisah di belakang router, tidak ada perangkat yang menjawab permintaan ARP. Paket tersebut tidak pernah dikirim ke gateway.

**Solusi:**  
Perbaiki subnet mask ke `/24`:
```bash
sudo ip addr del 10.0.1.10/16 dev eth0
sudo ip addr add 10.0.1.10/24 dev eth0
```
Dengan mask `/24`, `10.0.2.10` diidentifikasi dengan benar sebagai off-link dan diteruskan ke `10.0.1.254`.

---

### Skenario Kegagalan 2: Konflik Tabrakan Alamat IP Duplikat pada Segmen

**Kesalahan yang Disuntikkan:**  
Mesin pengujian yang baru di-boot ditetapkan secara manual dengan `10.0.1.10`, alamat IP yang sama yang sudah digunakan oleh server kita.

**Gejala yang Terlihat:**  
Koneksi ke `10.0.1.10` menjadi tidak menentu. Sesi SSH terputus secara acak, dan kehilangan paket berfluktuasi antara 0% dan 100%.

**Prosedur Diagnostik:**  
Jalankan `arping` dari mesin ketiga pada segmen tersebut:
```bash
sudo arping -I eth0 -c 3 10.0.1.10
```
Output:
```
Unicast reply from 10.0.1.10 [52:54:00:12:34:56]  0.421ms
Unicast reply from 10.0.1.10 [52:54:00:99:88:77]  0.512ms
```
**Dua alamat MAC berbeda** merespons permintaan ARP untuk alamat IP yang sama! Tabel CAM switch lokal terus-menerus membalik bolak-balik antar-port, menyebabkan pengiriman paket menjadi tidak stabil (flapping).

**Solusi:**  
Temukan mesin yang melanggar menggunakan alamat MAC-nya (`52:54:00:99:88:77`) dan konfigurasi ulang dengan alamat IP yang belum ditetapkan. Bersihkan cache ARP lokal:
```bash
sudo ip neigh flush dev eth0
```

---

## 8. Langkah 7: Tantangan Praktis Rekayasa (Practical Engineering Challenge)

Untuk membuktikan penguasaan pengalamatan IP, subnetting, dan resolusi tetangga:

1. **Rancang dan Terapkan Skema VLSM 3-Subnet dari `10.0.100.0/24`:**
   - Subnet A (Engineering): Membutuhkan 60 host yang dapat digunakan. Hitung panjang prefiks: `/26` (`10.0.100.0/26`).
   - Subnet B (Server): Membutuhkan 30 host yang dapat digunakan. Hitung panjang prefiks: `/27` (`10.0.100.64/27`).
   - Subnet C (Tautan Point-to-Point): Membutuhkan 2 host yang dapat digunakan. Hitung panjang prefiks: `/30` (`10.0.100.96/30`).
2. **Kriteria Verifikasi:**
   - Gunakan `ipcalc` untuk memverifikasi ID Jaringan, ID Broadcast, dan rentang host yang dapat digunakan untuk ketiga subnet.
   - Konfirmasikan bahwa tidak ada satu pun dari ketiga blok alamat yang tumpang tindih.
   - Konfigurasikan Subnet A pada antarmuka virtual (`dummy0`) dan verifikasi dengan `ip addr show dev dummy0`.
