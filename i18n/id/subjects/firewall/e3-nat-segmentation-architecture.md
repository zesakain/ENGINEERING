---
i18n:
  source: subjects/firewall/e3-nat-segmentation-architecture.md
  source_hash: 40d2cdb79067
  status: translated
---

# E3: NAT, Segmentasi Multi-Zona, dan Arsitektur Firewall Produksi

**Domain:** E — Firewall, Penyaringan Lalu Lintas & Network Address Translation  
**Status:** Selesai  
**Prasyarat:** E1 Netfilter & Conntrack, E2 Pemfilteran Paket dengan `nftables`, Routing & Namespaces Linux.

---

## 1. Tantangan Rekayasa: Segmentasi Jaringan Multi-Zona dan Penerjemahan Alamat (Address Translation)

Dalam infrastruktur edge enterprise, router firewall Linux harus mengelola beberapa zona keamanan jaringan yang berbeda secara bersamaan:
- **Zona WAN (`eth0`):** Jaringan publik yang tidak tepercaya (`200.200.200.0/24`, IP gateway `200.200.200.254`).
- **Zona DMZ (`eth1`):** Zona demiliterisasi semi-tepercaya yang menghosting layanan publik (`10.0.2.0/24`, load balancer web `10.0.2.10`).
- **Zona LAN Internal (`eth2`):** Subnet privat tepercaya yang menghosting database internal, server identitas, dan workstation (`10.0.1.0/24`).

Tanpa segmentasi firewall dan arsitektur penerjemahan yang tepat:
1. **Ketidakcocokan Pengalamatan Privat:** Host pada LAN internal menggunakan alamat IP privat RFC 1918 (`10.0.1.0/24`) yang tidak dapat dirutekan di internet publik. Lalu lintas keluar harus diterjemahkan secara dinamis melalui **Source NAT (SNAT / MASQUERADE)**.
2. **Eksposur Layanan Publik:** Klien eksternal di internet harus mengakses server web DMZ melalui IP gateway publik (`200.200.200.254:80`), yang memerlukan **Destination NAT (DNAT / Penerusan Port)** di `PREROUTING`.
3. **Risiko Gerakan Lateral (Lateral Movement):** Jika penyerang menyusupi server web publik di DMZ, firewall harus secara ketat memblokir semua lalu lintas lateral dari DMZ ke LAN internal (`10.0.1.0/24`). DMZ **tidak boleh** diizinkan memulai koneksi ke jaringan internal.
4. **Perangkap Urutan Evaluasi DNAT:** Karena Netfilter mengeksekusi DNAT di hook `PREROUTING` *sebelum* paket mencapai hook filter `FORWARD`, aturan penerusan firewall harus mencocokkan terhadap **alamat IP internal pasca-terjemahan** (`10.0.2.10`), bukan alamat IP publik!

Misi operasional kita dalam pembelajaran ini:
- Mengaktifkan penerusan IP kernel (`net.ipv4.ip_forward = 1`) di `/etc/sysctl.d/99-router.conf`.
- Menyusun ruleset firewall produksi multi-zona di `/etc/nftables.conf` yang mengimplementasikan `table inet filter` dan `table ip nat`.
- Mengonfigurasi Destination NAT untuk meneruskan lalu lintas HTTP/HTTPS eksternal ke load balancer DMZ (`10.0.2.10`).
- Mengonfigurasi Source NAT (Masquerading) untuk akses internet LAN keluar.
- Menegakkan kebijakan penerusan antar-zona yang ketat untuk memblokir pivot lateral DMZ-ke-LAN.
- Mengimplementasikan TCP MSS clamping untuk mencegah lubang hitam Path MTU.
- Merusak, mendiagnosis, dan memperbaiki kegagalan NAT dan routing nyata.

---

## 2. Langkah 1: Aktifkan Penerusan IP Kernel dan Instal Alat Diagnostik

Masuk ke host edge gateway sebagai administrator:

```bash
sudo apt-get update && sudo apt-get install -y nftables conntrack tcpdump
```

Secara default, kernel Linux bertindak sebagai endpoint terisolasi dan membuang paket yang ditujukan untuk subnet IP lain. Konfigurasikan kernel untuk bertindak sebagai router IPv4:

```bash
sudo sh -c 'echo "net.ipv4.ip_forward = 1" > /etc/sysctl.d/99-router.conf'
sudo sysctl -p /etc/sysctl.d/99-router.conf
```

### Pahami perintah penerusan

- `net.ipv4.ip_forward = 1`: Menginstruksikan Forwarding Information Base (FIB) kernel Linux untuk merutekan paket yang diterima pada satu antarmuka jaringan keluar dari antarmuka lain sesuai dengan tabel routing host.
- `sysctl -p`: Menerapkan parameter kernel segera dan memastikannya bertahan melewati reboot.

Verifikasi bahwa penerusan IP diaktifkan:

```bash
cat /proc/sys/net/ipv4/ip_forward
```

Output harus berupa `1`.

---

## 3. Langkah 2: Menyusun Ruleset Firewall Multi-Zona (/etc/nftables.conf)

Buka `/etc/nftables.conf`:

```bash
sudo nano /etc/nftables.conf
```

Ganti isi file dengan ruleset produksi lengkap ini:

```nft
#!/usr/sbin/nft -f

flush ruleset

table inet filter {
    chain input {
        type filter hook input priority filter; policy drop;

        # 1. Local loopback
        iifname "lo" accept

        # 2. Stateful return path
        ct state established,related accept
        ct state invalid drop

        # 3. Allow SSH management strictly from internal LAN
        iifname "eth2" ip saddr 10.0.1.0/24 tcp dport 22 accept

        # 4. Rate-limited ICMP ping
        ip protocol icmp icmp type echo-request limit rate 5/second accept
    }

    chain forward {
        type filter hook forward priority filter; policy drop;

        # 1. Stateful return traffic
        ct state established,related accept
        ct state invalid drop

        # 2. TCP MSS clamping to PMTU
        tcp flags syn tcp option max-seg-size set rt mtu

        # 3. Outbound LAN to WAN internet access
        iifname "eth2" oifname "eth0" ip saddr 10.0.1.0/24 accept

        # 4. Outbound LAN to DMZ web access
        iifname "eth2" oifname "eth1" ip saddr 10.0.1.0/24 ip daddr 10.0.2.0/24 tcp dport { 80, 443 } accept

        # 5. Inbound WAN to DMZ port forwarding (Post-DNAT destination)
        iifname "eth0" oifname "eth1" ip daddr 10.0.2.10 tcp dport { 80, 443 } accept

        # Note: DMZ to LAN traffic has NO permit rule and is dropped by chain policy drop
    }

    chain output {
        type filter hook output priority filter; policy accept;
    }
}

table ip nat {
    chain prerouting {
        type nat hook prerouting priority dstnat; policy accept;

        # DNAT: Forward incoming web traffic on WAN to DMZ Load Balancer
        iifname "eth0" ip daddr 200.200.200.254 tcp dport { 80, 443 } dnat to 10.0.2.10
    }

    chain postrouting {
        type nat hook postrouting priority srcnat; policy accept;

        # SNAT: Masquerade outbound LAN traffic leaving via WAN
        oifname "eth0" ip saddr 10.0.1.0/24 masquerade
    }
}
```

### Pahami apa yang baru saja Anda konfigurasikan baris demi baris

**Pertama: Reset Ruleset dan Deklarasi Tabel**

```nft
flush ruleset
table inet filter { ... }
table ip nat { ... }
```

- `flush ruleset`: Menghapus semua tabel, rantai, dan aturan yang ada di memori kernel secara atomik sebelum memuat file baru, mencegah duplikasi atau aturan yang menggantung.
- `table inet filter`: Tabel pemfilteran paket IPv4/IPv6 terpadu.
- `table ip nat`: Tabel Network Address Translation khusus IPv4.

**Kedua: Rantai Filter Forward**

```nft
    chain forward {
        type filter hook forward priority filter; policy drop;
```

- `hook forward`: Melampirkan rantai ini ke hook `FORWARD` Netfilter. Hanya paket yang dirutekan *melalui* mesin ini (lalu lintas transit) yang masuk ke rantai ini.
- `priority filter`: Prioritas filter standar (`0`).
- `policy drop`: **Zero-Trust Default.** Paket transit apa pun yang tidak diizinkan secara eksplisit oleh aturan berikutnya akan dibuang.

```nft
        tcp flags syn tcp option max-seg-size set rt mtu
```

- `tcp option max-seg-size set rt mtu`: **TCP MSS Clamping.** Secara otomatis menulis ulang opsi Maximum Segment Size (MSS) dalam paket SYN TCP keluar agar cocok dengan MTU rute keluar dikurangi 40 bita (header TCP/IP). Ini secara permanen mencegah lubang hitam penemuan Path MTU yang disebabkan oleh terowongan, VPN, atau pembingkaian PPPoE.

```nft
        # Inbound WAN to DMZ port forwarding (Post-DNAT destination)
        iifname "eth0" oifname "eth1" ip daddr 10.0.2.10 tcp dport { 80, 443 } accept
```

- **Aturan Urutan Evaluasi DNAT:** Perhatikan bahwa IP tujuan yang cocok di sini adalah `10.0.2.10`, **BUKAN** `200.200.200.254`! Karena DNAT berjalan di `PREROUTING` (`priority dstnat = -100`) *sebelum* keputusan routing, ketika paket mencapai rantai `FORWARD` (`priority 0`), IP tujuannya telah ditulis ulang ke IP load balancer DMZ internal.

```nft
        # Outbound LAN to WAN internet access
        iifname "eth2" oifname "eth0" ip saddr 10.0.1.0/24 accept
```

- Mengizinkan workstation dan server internal untuk menjangkau internet eksternal.

**Ketiga: Pembatas Arsitektur Segmentasi Multi-Zona**

Perhatikan bahwa **tidak ada aturan** yang mengizinkan lalu lintas di mana `iifname "eth1"` (DMZ) dan `oifname "eth2"` (LAN).
- Jika aplikasi web di `10.0.2.10` disusupi oleh penyerang, upaya apa pun oleh penyerang untuk memulai pemindaian port atau eksploitasi terhadap database internal di `10.0.1.10` akan mengenai `policy drop` default dan langsung dibuang.
- Lalu lintas balasan yang sah dari server web kembali ke klien internal akan cocok dengan aturan 1 (`ct state established,related accept`), yang hanya mengizinkan paket milik koneksi yang diinisiasi oleh klien LAN.

**Keempat: Network Address Translation (NAT)**

```nft
    chain prerouting {
        type nat hook prerouting priority dstnat; policy accept;
        iifname "eth0" ip daddr 200.200.200.254 tcp dport { 80, 443 } dnat to 10.0.2.10
    }
```

- `hook prerouting priority dstnat`: Berjalan pada prioritas `-100`, sebelum routing.
- `dnat to 10.0.2.10`: Menulis ulang IP tujuan paket dari alamat gateway publik (`200.200.200.254`) ke alamat DMZ internal (`10.0.2.10`). `nf_conntrack` secara otomatis mencatat terjemahan ini dalam tabel statusnya sehingga paket balasan di-un-DNAT secara otomatis.

```nft
    chain postrouting {
        type nat hook postrouting priority srcnat; policy accept;
        oifname "eth0" ip saddr 10.0.1.0/24 masquerade
    }
```

- `hook postrouting priority srcnat`: Berjalan pada prioritas `+100`, setelah routing dan pemfilteran.
- `masquerade`: Menulis ulang IP sumber paket keluar agar cocok dengan alamat IP utama antarmuka keluar (`eth0`). Semua koneksi LAN keluar tampak di internet sebagai berasal dari `200.200.200.254`.

---

## 4. Langkah 3: Validasi dan Terapkan Ruleset

Sebelum menerapkan ruleset, validasi sintaksis secara offline:

```bash
sudo nft -c -f /etc/nftables.conf
```

- `-c`: Mode periksa (check mode). Mem-parsing ruleset dan memverifikasi tata bahasa tanpa memuatnya ke dalam kernel. Keluar tanpa output dengan status 0 jika valid.

Terapkan ruleset secara atomik:

```bash
sudo nft -f /etc/nftables.conf
```

- `-f`: Mode file. Mengirimkan seluruh ruleset ke kernel dalam satu transaksi atomik.

Verifikasi tabel dan rantai aktif:

```bash
sudo nft list ruleset
```

---

## 5. Langkah 4: Verifikasi Segmentasi dan NAT melalui Lalu Lintas Kabel

### Uji Masquerading Keluar (SNAT)

Dari workstation internal pada LAN (`10.0.1.50`), ping IP eksternal (misalnya, `200.200.200.1`):

```bash
ping -c 2 200.200.200.1
```

Pada firewall, amati lalu lintas kabel pada antarmuka eksternal (`eth0`):

```bash
sudo tcpdump -ni eth0 icmp
```

Output:
```
IP 200.200.200.254 > 200.200.200.1: ICMP echo request, id ...
IP 200.200.200.1 > 200.200.200.254: ICMP echo reply, id ...
```
Perhatikan bahwa IP sumber paket pada `eth0` adalah `200.200.200.254`, mengonfirmasi `masquerade` berhasil menerjemahkan IP privat `10.0.1.50`.

### Uji Penerusan Port (DNAT)

Dari klien eksternal pada WAN (`200.200.200.1`), kirim permintaan HTTP ke VIP gateway publik:

```bash
curl -I http://200.200.200.254
```

Periksa status pelacakan koneksi pada firewall:

```bash
sudo conntrack -L -p tcp --dport 80
```

Output:
```
tcp 6 ... ESTABLISHED src=200.200.200.1 dst=200.200.200.254 sport=52110 dport=80 src=10.0.2.10 dst=200.200.200.1 sport=80 dport=52110 [ASSURED]
```

Amati terjemahannya:
- Tuple asli: tujuannya adalah IP publik `200.200.200.254`.
- Tuple balasan: sumbernya adalah IP DMZ internal `10.0.2.10`.

### Uji Isolasi DMZ ke LAN

Masuk ke server web DMZ (`10.0.2.10`) dan coba lakukan ping ke server database internal di `10.0.1.10`:

```bash
ping -c 2 -W 1 10.0.1.10
```

Output:
```
100% packet loss
```
Paket dibuang oleh kebijakan rantai `forward` firewall `drop`, mengonfirmasi bahwa DMZ tidak dapat memulai koneksi ke LAN internal.

---

## 6. Langkah 5: Rusak, Diagnosis, Perbaiki (Break It, Diagnose It, Fix It)

### Skenario Kegagalan 1: Penerusan Port Gagal Karena Pencocokan IP Publik di Rantai Forward

**Kesalahan yang Disuntikkan:**  
Seorang administrator menulis aturan 5 dalam rantai `forward` menggunakan IP gateway publik:

```nft
iifname "eth0" oifname "eth1" ip daddr 200.200.200.254 tcp dport 80 accept
```

**Gejala yang Terlihat:**  
Pengguna eksternal tidak dapat menjangkau server web. `curl http://200.200.200.254` mengalami timeout, tetapi `tcpdump -ni eth0` menunjukkan paket SYN masuk tiba di gateway.

**Prosedur Diagnostik:**  
Tambahkan pencatatan paket ke rantai forward:
```bash
sudo nft insert rule inet filter forward log prefix \"FORWARD-DROP: \"
```
Ketika klien eksternal melakukan curl, `dmesg` menampilkan:
```
FORWARD-DROP: IN=eth0 OUT=eth1 SRC=200.200.200.1 DST=10.0.2.10 PROTO=TCP ...
```
Perhatikan `DST=10.0.2.10`! Karena DNAT terjadi di `PREROUTING`, pada saat paket mengenai hook `FORWARD`, IP tujuannya telah berubah menjadi `10.0.2.10`. Aturan yang mencocokkan `200.200.200.254` tidak pernah cocok.

**Solusi:**  
Perbarui aturan forward untuk mencocokkan alamat tujuan pasca-DNAT:
```nft
iifname "eth0" oifname "eth1" ip daddr 10.0.2.10 tcp dport 80 accept
```

---

### Skenario Kegagalan 2: Paket Dibuang Karena Penerusan IP Kernel Dinonaktifkan

**Kesalahan yang Disuntikkan:**  
Seorang administrator me-reboot server tanpa membuat `/etc/sysctl.d/99-router.conf`, yang menyetel ulang `net.ipv4.ip_forward` ke `0`.

**Gejala yang Terlihat:**  
Semua lalu lintas transit antara LAN, DMZ, dan WAN berhenti total. Lalu lintas lokal ke host gateway tetap berfungsi, tetapi tidak ada host yang dapat merutekan melaluinya.

**Prosedur Diagnostik:**  
Periksa flag routing kernel:
```bash
cat /proc/sys/net/ipv4/ip_forward
```
Jika outputnya adalah `0`, kernel membuang semua frame transit segera setelah `PREROUTING`.

**Solusi:**  
Aktifkan kembali penerusan:
```bash
sudo sysctl -w net.ipv4.ip_forward=1
```
Pastikan pengaturan ditulis ke `/etc/sysctl.d/99-router.conf` sehingga tetap bertahan melewati reboot.

---

### Skenario Kegagalan 3: Kegagalan Hairpin NAT untuk Klien Internal yang Mengakses VIP Publik

**Kesalahan yang Disuntikkan:**  
Klien internal pada LAN (`10.0.1.50`) melakukan curl ke VIP publik `http://200.200.200.254`.

**Gejala yang Terlihat:**  
Koneksi hang atau gagal dengan `Connection reset by peer`.

**Prosedur Diagnostik:**  
Ketika `10.0.1.50` terhubung ke `200.200.200.254`, gateway melakukan DNAT pada tujuan ke `10.0.2.10`.
Jika balasan server merutekan langsung kembali ke `10.0.1.50` tanpa melintasi firewall, klien menerima paket dari `10.0.2.10` padahal ia mengharapkan balasan dari `200.200.200.254`. Tumpukan TCP klien membuang paket yang tidak terduga tersebut!

**Solusi:**  
Tambahkan aturan hairpin SNAT di `table ip nat postrouting`:
```nft
oifname "eth1" ip saddr 10.0.1.0/24 ip daddr 10.0.2.10 masquerade
```
Ini memaksa server DMZ untuk membalas melalui gateway, memungkinkan `nf_conntrack` untuk membatalkan NAT (un-NAT) kedua alamat secara simetris.

---

## 7. Langkah 6: Tantangan Praktis Rekayasa (Practical Engineering Challenge)

Untuk membuktikan penguasaan arsitektur firewall multi-zona dan NAT:

1. **Tambahkan Penerusan Port untuk Gateway OpenVPN:**
   - Lalu lintas WAN eksternal yang ditujukan untuk port UDP 1194 pada IP publik (`200.200.200.254`) harus diteruskan ke server VPN internal di `10.0.1.10:1194`.
   - Perbarui `table ip nat prerouting` dengan aturan DNAT yang cocok.
   - Perbarui `table inet filter forward` untuk mengizinkan lalu lintas pasca-DNAT dari `eth0` ke `eth2`.
2. **Kriteria Verifikasi:**
   - `sudo nft -c -f /etc/nftables.conf` lolos tanpa kesalahan.
   - Muat ulang ruleset dengan `sudo nft -f /etc/nftables.conf`.
   - Suntikkan probe UDP ke `200.200.200.254:1194` dan verifikasi melalui `tcpdump -ni eth2 udp port 1194` bahwa paket tiba di `10.0.1.10`.
