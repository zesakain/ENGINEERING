---
i18n:
  source: subjects/networking/d5-vlans-vpns-dynamic-routing.md
  source_hash: 2efdf64f8475
  status: translated
---

# D5: VLAN, Bridge, VPN Overlay, dan Perutean Dinamis (OSPF)

**Domain:** D — Rekayasa Jaringan (Network Engineering)  
**Status:** Selesai  
**Prasyarat:** D1 (Ethernet), D2 (Subnetting IP), D3 (Socket Transport), D4 (Subsistem Perutean).

---

## 1. Tantangan Rekayasa: Jaringan Overlay Enterprise, Segmentasi VLAN, dan Konvergensi Dinamis

Jaringan enterprise, pusat data, dan multi-tenant tidak dapat berkembang hanya dengan menggunakan domain broadcast datar, kabel fisik tunggal, atau tabel perutean statis yang dikelola secara manual.

Dalam infrastruktur produksi modern:
1. **Konsolidasi Kabel Fisik:** Server fisik atau hypervisor dengan dua uplink 10 GbE harus membawa lalu lintas untuk puluhan subnet terisolasi (misalnya Manajemen, LAN Internal, dan DMZ). Mendedikasikan port switch dan kabel fisik terpisah untuk setiap subnet adalah hal yang mustahil secara finansial dan operasional. Kita menyelesaikan masalah ini menggunakan trunking **IEEE 802.1Q Virtual LAN (VLAN)**.
2. **Overlay Terenkripsi Lintas-Situs:** Kantor cabang jarak jauh dan VPC cloud harus terhubung secara aman melintasi internet publik yang tidak tepercaya. Kita mengenkapsulasi dan mengenkripsi lalu lintas Layer 3 privat di dalam terowongan UDP terotentikasi menggunakan **WireGuard**.
3. **Konvergensi Kesalahan Otomatis:** Dalam topologi jaringan redundan dengan banyak router dan uplink, mengelola rute statis secara manual akan gagal saat terjadi pemadaman. Jika serat optik uplink putus, administrator tidak dapat mengedit tabel perutean secara manual di 50 server. Kita menerapkan protokol perutean dinamis link-state **Open Shortest Path First (OSPFv2)** untuk secara otomatis mendeteksi kegagalan dan mengonvergensi ulang lalu lintas dalam hitungan milidetik.

Misi operasional kita dalam pembelajaran ini:
- Memasang dan mengonfigurasi penandaan VLAN Layer 2 (`vlan`), software bridge Linux (`bridge-utils`), terowongan VPN kernel (`wireguard`), dan daemon perutean dinamis (**FRRouting**).
- Mengonfigurasi sub-antarmuka trunk VLAN 802.1Q persisten (`eth0.10`, `eth0.20`) dan software bridge Linux yang dilindungi STP (`br-dmz`) di `/etc/network/interfaces`.
- Membangun terowongan VPN WireGuard (`wg0`) berkinerja tinggi dan terenkripsi menggunakan Cryptokey Routing modern di `/etc/wireguard/wg0.conf`.
- Mengonfigurasi perutean dinamis OSPFv2 dengan **FRR** (`ospfd`) di `/etc/frr/frr.conf` untuk secara otomatis mengiklankan prefiks internal melintasi overlay VPN.
- Merusak, mendiagnosis, dan memperbaiki kegagalan VLAN, MTU, jabat tangan VPN, dan kedekatan (adjacency) OSPF dunia nyata.

---

## 2. Langkah 1: Instalasi Utilitas VLAN, Bridge, WireGuard, dan FRRouting

Masuk ke node router/gateway sebagai administrator:

```bash
sudo apt-get update && sudo apt-get install -y vlan bridge-utils wireguard frr tcpdump
```

### Pahami perintah dan paket yang diinstal

- `sudo`: Meningkatkan hak eksekusi ke root.
- `apt-get update`: Menyegarkan metadata repositori paket dari cermin Debian.
- `apt-get install -y`: Menginstal paket yang ditentukan secara non-interaktif (`-y`).
- `vlan`: Paket utilitas yang menyediakan modul kernel `8021q` untuk penandaan frame VLAN IEEE 802.1Q.
- `bridge-utils`: Alat administrasi (`brctl`) dan dukungan kernel untuk software bridge Ethernet Linux.
- `wireguard`: Rangkaian VPN kriptografi in-kernel berkinerja tinggi yang dikembangkan oleh Jason Donenfeld. Beroperasi melalui UDP dengan ChaCha20-Poly1305 dan Curve25519.
- `frr`: Rangkaian FRRouting (fork dari Quagga), menyediakan daemon perutean dinamis BGP, OSPF, dan IS-IS kelas produksi.
- `tcpdump`: Alat analisis paket yang mampu mendekode tag VLAN 802.1Q, jabat tangan WireGuard, dan Link-State Advertisements (LSA) OSPF.

Pastikan modul kernel `8021q` telah dimuat:

```bash
sudo modprobe 8021q
sudo sh -c 'echo "8021q" >> /etc/modules'
```

---

## 3. Langkah 2: Konfigurasi VLAN 802.1Q dan Software Bridge (/etc/network/interfaces)

Kita akan mengonfigurasi antarmuka fisik `eth0` sebagai **802.1Q Trunk**:
- `eth0.10`: VLAN 10 (LAN Internal, `10.0.1.10/24`).
- `eth0.20`: VLAN 20 (jaringan DMZ), dilampirkan ke software bridge lokal (`br-dmz`).

Buka `/etc/network/interfaces`:

```bash
sudo nano /etc/network/interfaces
```

Masukkan konfigurasi ini ke dalam file:

```conf
# Loopback interface
auto lo
iface lo inet loopback

# Physical parent interface (Trunk carrier - No IP address)
auto eth0
iface eth0 inet manual

# 802.1Q VLAN 10 (Internal LAN)
auto eth0.10
iface eth0.10 inet static
    address 10.0.1.10/24
    vlan-raw-device eth0

# 802.1Q VLAN 20 (DMZ Trunk Sub-Interface)
auto eth0.20
iface eth0.20 inet manual
    vlan-raw-device eth0

# Linux Software Bridge for DMZ
auto br-dmz
iface br-dmz inet static
    address 10.0.2.1/24
    bridge_ports eth0.20
    bridge_stp on
    bridge_fd 2
```

### Pahami apa yang baru saja Anda konfigurasikan baris demi baris

- `iface eth0 inet manual`: NIC fisik mentah bertindak sebagai trunk Layer 2. NIC ini **tidak** memegang alamat IP itu sendiri; ia hanya membawa frame Ethernet bertag untuk sub-antarmuka.
- `auto eth0.10`: Sub-antarmuka untuk VLAN 10. Konvensi penamaan kernel Linux `interface.VLAN_ID` secara otomatis melampirkan tag `10` ke frame keluar.
- `vlan-raw-device eth0`: Mengikat sub-antarmuka secara eksplisit ke antarmuka fisik `eth0`.
- `address 10.0.1.10/24`: Menetapkan alamat IP Layer 3 ke domain broadcast VLAN 10.
- `bridge_ports eth0.20`: Mengikat sub-antarmuka VLAN 20 sebagai port fisik dari software bridge `br-dmz`. Mesin virtual lokal atau antarmuka veth kontainer yang dicolokkan ke `br-dmz` dapat berkomunikasi langsung dengan host eksternal di VLAN 20.
- `bridge_stp on`: **Spanning Tree Protocol (STP).** Mengaktifkan deteksi loop. Jika seorang administrator secara tidak sengaja membuat loop pemasangan kabel fisik antara port switch, STP mendeteksi BPDU dan menonaktifkan port redundan, mencegah badai siaran (broadcast storm) Layer 2 yang fatal.
- `bridge_fd 2`: Waktu Forward Delay dalam detik, mempercepat transisi port bridge STP dari Listening ke Forwarding.

Terapkan konfigurasi jaringan:

```bash
sudo ifup eth0 && sudo ifup eth0.10 && sudo ifup eth0.20 && sudo ifup br-dmz
```

---

## 4. Langkah 3: Konfigurasi Terowongan Overlay Terenkripsi dengan WireGuard (/etc/wireguard/wg0.conf)

Sekarang kita akan membangun terowongan overlay Layer 3 terenkripsi (`wg0`) yang menghubungkan server kita (`10.0.10.1/24`) ke router kantor cabang jarak jauh (`10.0.10.2/24`).

### Hasilkan Kunci Kriptografi

Hasilkan kunci privat dan publik dengan izin yang ketat:

```bash
sudo mkdir -p /etc/wireguard
sudo sh -c 'umask 077 && wg genkey | tee /etc/wireguard/server.key | wg pubkey > /etc/wireguard/server.pub'
```

Tampilkan kunci:

```bash
sudo cat /etc/wireguard/server.key
sudo cat /etc/wireguard/server.pub
```

### Susun Konfigurasi WireGuard (/etc/wireguard/wg0.conf)

Buat `/etc/wireguard/wg0.conf`:

```bash
sudo nano /etc/wireguard/wg0.conf
```

Masukkan konfigurasi ini ke dalam file (ganti `<ServerPrivateKey>` dengan kunci sebenarnya):

```ini
[Interface]
Address = 10.0.10.1/24
ListenPort = 51820
PrivateKey = <ServerPrivateKey>

# Remote Branch Router Peer
[Peer]
PublicKey = zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz=
AllowedIPs = 10.0.10.2/32, 192.168.10.0/24
Endpoint = 200.200.200.50:51820
PersistentKeepalive = 25
```

### Pahami direktif WireGuard baris demi baris

- `[Interface]`: Mendefinisikan parameter endpoint terowongan lokal.
- `Address = 10.0.10.1/24`: Menetapkan alamat IP overlay privat ke antarmuka jaringan `wg0`.
- `ListenPort = 51820`: Port UDP tempat WireGuard menerima paket jabat tangan terenkripsi yang masuk.
- `PrivateKey`: Kunci privat Curve25519 milik node lokal.
- `[Peer]`: Mendeklarasikan mitra komunikasi jarak jauh.
- `PublicKey`: Kunci publik Curve25519 milik peer jarak jauh.
- `AllowedIPs`: **Konsep dasar Cryptokey Routing.**
  - Untuk lalu lintas keluar: bertindak sebagai tabel perutean. Setiap paket yang ditujukan untuk `10.0.10.2` atau subnet cabang jarak jauh `192.168.10.0/24` dienkripsi dan ditransmisikan ke peer ini.
  - Untuk lalu lintas masuk: bertindak sebagai daftar kontrol akses (ACL). Hanya paket terdekripsi yang IP sumber internalnya cocok dengan `AllowedIPs` yang diterima oleh kernel; semua IP sumber palsu akan dibuang.
- `Endpoint = 200.200.200.50:51820`: IP internet publik dan port UDP milik peer jarak jauh.
- `PersistentKeepalive = 25`: Mentransmisikan paket kosong terotentikasi setiap 25 detik untuk menjaga pemetaan firewall NAT stateful dan tabel conntrack tetap terbuka.

Mulai dan verifikasi terowongan:

```bash
sudo wg-quick up wg0
sudo wg show
```

Output menampilkan status antarmuka, port pendengar, dan penghitung jabat tangan peer.

---

## 5. Langkah 4: Konfigurasi Perutean Dinamis dengan OSPFv2 (FRRouting)

Sekarang kita akan mengonfigurasi OSPFv2 untuk secara otomatis bertukar informasi perutean melintasi terowongan WireGuard dan jaringan lokal.

### Aktifkan Daemon OSPF di FRR

Edit `/etc/frr/daemons`:

```bash
sudo sed -i 's/ospfd=no/ospfd=yes/' /etc/frr/daemons
```

### Susun Konfigurasi OSPF (/etc/frr/frr.conf)

Buat `/etc/frr/frr.conf`:

```bash
sudo nano /etc/frr/frr.conf
```

Masukkan konfigurasi ini ke dalam file:

```conf
frr version 8.4
frr defaults traditional
hostname edge-router01
log syslog informational

router ospf
 ospf router-id 10.0.1.10
 network 10.0.1.0/24 area 0.0.0.0
 network 10.0.10.0/24 area 0.0.0.0
 passive-interface eth0.10
```

### Pahami konfigurasi OSPF baris demi baris

- `router ospf`: Masuk ke mode konfigurasi OSPF.
- `ospf router-id 10.0.1.10`: Pengidentifikasi 32-bit unik untuk router ini di seluruh domain OSPF (biasanya loopback lokal tertinggi atau IP antarmuka).
- `network 10.0.10.0/24 area 0.0.0.0`: Mengaktifkan OSPF melalui terowongan WireGuard (`10.0.10.0/24`) dan menetapkannya ke Area 0 (Backbone Area). Paket OSPF Hello (multicast `224.0.0.5`) akan dipertukarkan dengan router jarak jauh untuk membangun kedekatan dinamis.
- `network 10.0.1.0/24 area 0.0.0.0`: Mengiklankan subnet LAN internal kita ke router jarak jauh.
- `passive-interface eth0.10`: **Praktik terbaik keamanan dan stabilitas.** Mengiklankan subnet `10.0.1.0/24` ke router OSPF lain, tetapi **berhenti** mengirimkan paket OSPF Hello keluar dari `eth0.10`. Ini mencegah mesin jahat di LAN lokal membangun kedekatan OSPF palsu atau menyuntikkan rute berbahaya.

Restart dan aktifkan FRRouting:

```bash
sudo systemctl restart frr
sudo systemctl enable frr
```

### Verifikasi Status Perutean OSPF Dinamis dengan vtysh

FRRouting menyediakan `vtysh`, shell terintegrasi mirip Cisco untuk mengueri daemon perutean:

```bash
sudo vtysh -c "show ip ospf neighbor"
sudo vtysh -c "show ip route ospf"
```

- `show ip ospf neighbor`: Menampilkan router tetangga. Status tetangga harus mencapai **`Full`**, menunjukkan bahwa kedua router telah menyusun Link-State Databases (LSDB) yang identik.
- `show ip route ospf`: Menampilkan rute dinamis yang dipelajari dari peer dan disuntikkan ke dalam tabel routing kernel Linux.

---

## 6. Langkah 5: Rusak, Diagnosis, Perbaiki (Break It, Diagnose It, Fix It)

### Skenario Kegagalan 1: Kedekatan Tetangga OSPF Terjebak dalam ExStart / Exchange

**Kesalahan yang Disuntikkan:**  
Seorang administrator mengubah MTU pada antarmuka terowongan lokal (`ip link set wg0 mtu 1420`), sementara peer jarak jauh tetap pada MTU 1500.

**Gejala yang Terlihat:**  
Tetangga OSPF tidak pernah mencapai status `Full`. Menjalankan `vtysh -c "show ip ospf neighbor"` menampilkan:
```
Neighbor ID     Pri State           Dead Time Address         Interface
10.0.10.2         1 ExStart/DROther   00:00:34 10.0.10.2       wg0:10.0.10.1
```
Kedekatan terus-menerus berganti (flapping) antara `ExStart` dan `Down`.

**Prosedur Diagnostik:**  
1. Dalam OSPF, router bertukar paket Hello kecil untuk mencapai `2-Way`.
2. Setelah berada di `ExStart`, router menegosiasikan peran master/slave dan mulai bertukar paket Database Description (DBD).
3. Jika MTU tidak cocok, router dengan MTU yang lebih kecil akan menolak atau membuang paket DBD router yang lebih besar. RFC 2328 mengamanatkan bahwa OSPF tidak boleh membentuk kedekatan jika MTU antarmuka tidak cocok!

**Solusi:**  
Sinkronkan MTU pada kedua ujung tautan:
```bash
sudo ip link set wg0 mtu 1420
```
Atau konfigurasikan OSPF untuk mengabaikan ketidakcocokan MTU pada tautan spesifik tersebut jika diperlukan:
```conf
interface wg0
 ip ospf mtu-ignore
```

---

### Skenario Kegagalan 2: Terowongan WireGuard Gagal Tanpa Ada Jabat Tangan (Handshake)

**Kesalahan yang Disuntikkan:**  
Firewall membuang lalu lintas UDP yang masuk pada port 51820, atau seorang administrator salah mengonfigurasi kunci publik peer jarak jauh.

**Gejala yang Terlihat:**  
Melakukan ping ke IP terowongan `10.0.10.2` menghasilkan 100% kehilangan paket.

**Prosedur Diagnostik:**  
Jalankan `wg show`:
```bash
sudo wg show
```
Perhatikan outputnya:
```
peer: zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz=
  endpoint: 200.200.200.50:51820
  transfer: 0 B received, 440 B sent
```
Paket dikirim, tetapi **0 bita diterima**, dan tidak ada baris yang menampilkan `latest handshake: X seconds ago`. WireGuard benar-benar diam (silent) ketika kunci tidak cocok atau paket UDP diblokir.

**Solusi:**  
1. Verifikasi firewall mengizinkan port UDP 51820 yang masuk:
   ```bash
   sudo nft add rule inet filter input udp dport 51820 accept
   ```
2. Periksa kembali apakah kunci publik yang dikonfigurasi di `/etc/wireguard/wg0.conf` cocok dengan output `wg pubkey` dari kunci privat server jarak jauh.

---

## 7. Langkah 6: Tantangan Praktis Rekayasa (Practical Engineering Challenge)

Untuk membuktikan penguasaan VLAN, terowongan VPN, dan perutean dinamis:

1. **Terapkan Sub-Antarmuka VLAN Kedua (`eth0.30`):**
   - Subnet: `10.0.30.0/24`, IP Gateway: `10.0.30.1/24`.
   - Konfigurasikan di `/etc/network/interfaces`.
2. **Suntikkan VLAN 30 ke dalam OSPF Secara Dinamis:**
   - Di `/etc/frr/frr.conf`, tambahkan `network 10.0.30.0/24 area 0.0.0.0`.
   - Setel `passive-interface eth0.30`.
   - Muat ulang FRR: `sudo systemctl reload frr`.
3. **Kriteria Verifikasi:**
   - `ip addr show dev eth0.30` mengonfirmasi `10.0.30.1/24` aktif.
   - Jalankan `vtysh -c "show ip ospf route"` dan verifikasi bahwa `10.0.30.0/24` tercantum sebagai rute jaringan intra-area yang aktif.
