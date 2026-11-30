---
i18n:
  source: subjects/networking/d1-physical-link-ethernet.md
  source_hash: 684fc461b5d5
  status: translated
---

# D1: Lapisan Fisik, Lapisan Data Link, dan Ethernet

**Domain:** D — Rekayasa Jaringan (Network Engineering)  
**Status:** Selesai  
**Prasyarat:** Navigasi CLI Linux, representasi biner/heksadesimal, dasar model OSI/TCP-IP.

---

## 1. Tantangan Rekayasa: Negosiasi Tautan Fisik, Pembingkaian (Framing), dan Diagnostik Layer 2

Setiap paket jaringan—dari syscall kernel `sendmsg()` hingga pertukaran HTTP/3—pada akhirnya harus melintasi media fisik sebagai tegangan listrik, pulsa cahaya optik, atau gelombang radio.

Namun media fisik secara inheren tidak sempurna:
- Kabel tembaga mengalami atenuasi, interferensi elektromagnetik (EMI), dan crosstalk antar-pasangan kawat terpilin.
- Transceiver serat optik mengalami dispersi modal dan konektor yang kotor.
- Pengirim dan penerima memiliki osilator kristal fisik terpisah yang jamnya terus bergeser.

**Lapisan Fisik (Layer 1)** dan **Lapisan Data Link (Layer 2)** memecahkan tantangan rekayasa dalam mengubah sinyal fisik mentah yang bising menjadi **pengiriman hop-ke-hop yang andal, berbingkai, diperiksa kesalahannya, dan dapat dialamatkan** antara node yang terhubung langsung:
- **Layer 1 (Physical):** Mendefinisikan pinout konektor (misalnya, RJ45, SFP+), tingkat tegangan pensinyalan, pengodean baris (seperti Manchester, 4D-PAM5, atau PAM4), dan pemulihan jam.
- **Layer 2 (Data Link):** Membatasi aliran byte menjadi **frame Ethernet II** terpisah, mengikat alamat IP logis ke alamat perangkat keras 48-bit **Media Access Control (MAC)**, mendeteksi bit yang rusak menggunakan Cyclic Redundancy Check 32-bit (**CRC-32** Frame Check Sequence), dan mengatur Maximum Transmission Unit (**MTU**).

Ketika antarmuka jaringan mengalami ketidakcocokan duplex, divergensi MTU, atau kehabisan buffer cincin (ring buffer), paket akan dibuang secara diam-diam di Layer 2 sebelum tumpukan IP kernel Linux menerimanya. Diagnostik aplikasi standar (`ping`, `curl`) gagal tanpa menjelaskan alasannya.

Misi operasional kita dalam pembelajaran ini:
- Memasang dan mengonfigurasi utilitas diagnostik Layer 2 dan kontrol tautan (`ethtool`, `iproute2`, `tcpdump`).
- Mengonfigurasi pengaturan antarmuka jaringan persisten di `/etc/network/interfaces`.
- Memeriksa dan menyesuaikan kecepatan tautan, mode duplex, negosiasi otomatis, ukuran ring buffer, dan mesin offload perangkat keras menggunakan `ethtool`.
- Menangkap dan mendekode frame Ethernet II mentah pada kabel menggunakan `tcpdump -e -xx`.
- Memeriksa penghitung kesalahan perangkat keras kernel (`rx_crc_errors`, `rx_missed_errors`).
- Merusak, mendiagnosis, dan memperbaiki kegagalan tautan fisik Layer 1 dan Layer 2 yang sebenarnya.

---

## 2. Langkah 1: Instalasi Alat Diagnostik Perangkat Keras dan Lapisan Tautan (Link-Layer)

Masuk ke node Linux sebagai administrator:

```bash
sudo apt-get update && sudo apt-get install -y ethtool iproute2 tcpdump pciutils
```

### Pahami perintah dan paket yang diinstal

- `sudo`: Meningkatkan hak eksekusi ke root, diperlukan untuk mengueri dan memodifikasi transceiver NIC fisik dan ring buffer kernel.
- `apt-get update`: Menyegarkan metadata repositori paket dari cermin Debian.
- `apt-get install -y`: Menginstal paket yang ditentukan secara non-interaktif (`-y`).
- `ethtool`: Utilitas definitif Linux untuk mengueri dan mengontrol driver perangkat jaringan, parameter perangkat keras, kecepatan tautan, mode duplex, dan mesin offload.
- `iproute2`: Toolkit jaringan Linux modern yang menyediakan `ip link`, `ip addr`, dan `ip route`.
- `tcpdump`: Utilitas penangkap paket yang mampu mendekode header Ethernet Layer 2, EtherType, dan aliran byte heksadesimal mentah.
- `pciutils`: Alat diagnostik perangkat keras (termasuk `lspci`) untuk memeriksa chipset NIC fisik dan kecepatan bus PCIe.

Identifikasi antarmuka jaringan fisik dan virtual Anda:

```bash
ip link show
```

Output menampilkan nama antarmuka (seperti `eth0`, `enp3s0`), alamat MAC perangkat keras, MTU, dan status tautan administratif saat ini (`UP` atau `DOWN`).

---

## 3. Langkah 2: Periksa Status Tautan Fisik dan Kemampuan (ethtool)

Kueri properti tautan fisik dari antarmuka `eth0`:

```bash
sudo ethtool eth0
```

### Pahami output ethtool baris demi baris

Contoh output:

```
Settings for eth0:
	Supported ports: [ TP ]
	Supported link modes:   10baseT/Half 10baseT/Full
	                        100baseT/Half 100baseT/Full
	                        1000baseT/Full
	Speed: 1000Mb/s
	Duplex: Full
	Port: Twisted Pair
	PHYAD: 0
	Transceiver: internal
	Auto-negotiation: on
	Link detected: yes
```

- `Supported link modes`: Mencantumkan kecepatan pensinyalan fisik dan kombinasi duplex yang didukung oleh perangkat keras NIC. `1000baseT/Full` mewakili Gigabit Ethernet IEEE 802.3ab melalui 4 pasang tembaga Kategori 5e/6.
- `Speed: 1000Mb/s`: Kecepatan tautan yang saat ini dinegosiasikan.
- `Duplex: Full`: Antarmuka mentransmisikan dan menerima secara bersamaan pada pasangan kawat terpisah tanpa tabrakan. Dalam **Half Duplex**, media bersama memerlukan deteksi tabrakan (CSMA/CD), memotong throughput dan menimbulkan tabrakan.
- `Auto-negotiation: on`: Antarmuka secara otomatis menegosiasikan kecepatan dan duplex optimal dengan mitra tautan (misalnya, port switch) menggunakan Fast Link Pulses IEEE 802.3u.
- `Link detected: yes`: Mengonfirmasi bahwa tegangan pembawa listrik atau cahaya optik terdeteksi secara aktif dari mitra tautan. Jika `Link detected: no`, kabel fisik dicabut, putus, atau port switch jarak jauh dinonaktifkan.

### Periksa Ring Buffer Driver

Periksa buffer cincin deskriptor DMA yang dialokasikan antara NIC dan kernel Linux:

```bash
sudo ethtool -g eth0
```

- `-g` / `--show-ring`: Menampilkan ukuran maksimum dan saat ini dari buffer cincin RX (terima) dan TX (kirim).
- Jika deskriptor ring buffer RX saat ini rendah (misalnya, 256) dan server mengalami lonjakan paket, ring buffer akan meluap dan NIC membuang paket sebelum kernel dapat melayaninya.
- Sesuaikan ring buffer ke kapasitas maksimum:
  ```bash
  sudo ethtool -G eth0 rx 4096 tx 4096
  ```

### Periksa Offload Perangkat Keras

NIC modern memproses checksum dan segmentasi paket dalam silikon khusus:

```bash
sudo ethtool -k eth0 | grep -E 'checksum|segmentation'
```

- `rx-checksumming`: Perangkat keras memvalidasi checksum TCP/UDP sebelum meneruskan frame ke kernel.
- `tx-checksumming`: Perangkat keras menghitung dan menyisipkan checksum selama transmisi.
- `tcp-segmentation-offload (TSO)`: Kernel meneruskan buffer besar 64 KB ke NIC, dan perangkat keras NIC membagi buffer menjadi segmen MTU 1500 bita standar, secara drastis mengurangi overhead CPU.

---

## 4. Langkah 3: Konfigurasi Pengaturan Antarmuka Persisten (/etc/network/interfaces)

Konfigurasikan antarmuka jaringan dengan pengalamatan statis, MTU, dan parameter tautan.

Buka `/etc/network/interfaces`:

```bash
sudo nano /etc/network/interfaces
```

Masukkan konfigurasi ini ke dalam file:

```conf
# Loopback interface
auto lo
iface lo inet loopback

# Primary Ethernet interface
auto eth0
iface eth0 inet static
    address 10.0.1.10/24
    gateway 10.0.1.254
    mtu 1500
    # Enforce auto-negotiation on link up
    post-up /sbin/ethtool -s eth0 autoneg on || true
```

### Pahami apa yang baru saja Anda konfigurasikan baris demi baris

- `auto eth0`: Menginstruksikan `/etc/init.d/networking` dan `ifupdown` untuk mengaktifkan `eth0` secara otomatis selama booting sistem.
- `iface eth0 inet static`: Mengonfigurasi `eth0` dengan pengalamatan IPv4 statis.
- `address 10.0.1.10/24`: Menetapkan alamat IP `10.0.1.10` dengan subnet mask 24-bit (`255.255.255.0`).
- `gateway 10.0.1.254`: Memasang rute default gateway (`0.0.0.0/0 via 10.0.1.254`) saat aktivasi antarmuka.
- `mtu 1500`: **Maximum Transmission Unit.** Menetapkan ukuran muatan maksimum (dalam bita) yang dapat dienkapsulasi di dalam frame Ethernet II. Ethernet standar memberlakukan 1500 bita. Di lingkungan penyimpanan pusat data (SAN/NFS), nilai ini dapat ditingkatkan menjadi 9000 bita (Jumbo Frames).
- `post-up ...`: Hook yang dieksekusi segera setelah antarmuka beralih ke status administratif `UP`. Memastikan negosiasi otomatis tetap aktif.

Terapkan konfigurasi:

```bash
sudo ifdown eth0 && sudo ifup eth0
```

---

## 5. Langkah 4: Menangkap dan Mendekode Frame Ethernet II dengan tcpdump

Sekarang periksa frame Ethernet Layer 2 sebenarnya pada kabel fisik.

Tangkap 3 frame dalam detail tingkat tautan:

```bash
sudo tcpdump -ni eth0 -e -xx -c 3
```

### Pahami perintah diagnostik dan flag

- `tcpdump`: Utilitas penangkap paket.
- `-n`: Mode numerik; mencegah pencarian DNS untuk alamat IP.
- `-i eth0`: Menangkap lalu lintas pada antarmuka `eth0`.
- `-e`: **Cetak header tingkat tautan (link-level header).** Mencakup alamat MAC Layer 2, EtherType, dan panjang frame.
- `-xx`: Mencetak aliran byte heksadesimal mentah dari setiap frame, termasuk header Ethernet II 14-byte.
- `-c 3`: Menghentikan penangkapan setelah 3 paket.

Contoh output yang didekode:

```
09:00:00.123456 52:54:00:12:34:56 > 52:54:00:ab:cd:ef, ethertype IPv4 (0x0800), length 98: 10.0.1.10 > 10.0.1.254: ICMP echo request, id 1, seq 1, length 64
```

### Dekonstruksi Header Frame Ethernet II (14 Bita)

Periksa 14 bita heksadesimal pertama yang dicetak oleh `-xx`:

```
0x0000:  5254 00ab cdef 5254 0012 3456 0800 ...
```

1. **MAC Tujuan (6 Bita):** `52:54:00:ab:cd:ef`. Alamat perangkat keras fisik dari perangkat penerima (gateway `10.0.1.254`).
2. **MAC Sumber (6 Bita):** `52:54:00:12:34:56`. Alamat perangkat keras fisik dari NIC lokal kita (`eth0`).
3. **EtherType (2 Bita):** `0x0800`. Mengidentifikasi protokol Layer 3 yang dienkapsulasi:
   - `0x0800`: IPv4 (Internet Protocol version 4)
   - `0x86DD`: IPv6 (Internet Protocol version 6)
   - `0x0806`: ARP (Address Resolution Protocol)
   - `0x8100`: IEEE 802.1Q (Frame Bertag VLAN)
4. **Frame Check Sequence (FCS / CRC-32):** Ditambahkan di akhir frame (4 bita). Dihitung oleh pengirim dan divalidasi oleh perangkat keras NIC penerima untuk langsung membuang bit yang rusak.

---

## 6. Langkah 5: Memeriksa Penghitung Kesalahan Layer 2 Kernel dan Perangkat Keras

Ketika masalah lapisan fisik terjadi (kabel rusak, ketidakcocokan duplex, kebisingan listrik), NIC penerima mencatat kesalahan dalam register perangkat keras.

Periksa statistik antarmuka kernel:

```bash
ip -s link show eth0
```

Output:
```
2: eth0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 qdisc fq_codel state UP mode DEFAULT group default qlen 1000
    link/ether 52:54:00:12:34:56 brd ff:ff:ff:ff:ff:ff
    RX:  bytes packets errors dropped missed mcast
       1048576   12450      0       0      0     0
    TX:  bytes packets errors dropped carrier collsns
        524288    6210      0       0       0       0
```

- `RX errors`: Total kesalahan penerimaan.
- `dropped`: Paket dibuang karena kehabisan buffer atau sumber daya.
- `collsns`: Tabrakan terdeteksi. Dalam jaringan switch full-duplex yang sehat, tabrakan harus **selalu 0**. Jumlah tabrakan yang bukan nol menunjukkan ketidakcocokan duplex atau kegagalan perangkat keras!

Periksa penghitung perangkat keras ASIC NIC tingkat rendah:

```bash
sudo ethtool -S eth0
```

Cari secara khusus:
- `rx_crc_errors`: Frame yang diterima dengan Frame Check Sequence CRC-32 yang tidak cocok. Penghitung yang meningkat membuktikan kerusakan kabel fisik, patch panel yang buruk, atau interferensi elektromagnetik yang parah.
- `rx_missed_errors` / `rx_fifo_errors`: Paket hilang karena buffer FIFO internal NIC meluap sebelum DMA mentransfer data ke RAM host.

---

## 7. Langkah 6: Rusak, Diagnosis, Perbaiki (Break It, Diagnose It, Fix It)

### Skenario Kegagalan 1: Kehilangan Paket Parah Karena Ketidakcocokan Duplex

**Kesalahan yang Disuntikkan:**  
Seorang administrator memaksa satu sisi tautan ke Full Duplex sementara port switch jarak jauh disetel ke Auto-negotiation. Di bawah standar IEEE 802.3, ketika negosiasi otomatis gagal menerima pulsa mitra, ia default ke **Half Duplex**:

```bash
sudo ethtool -s eth0 speed 100 duplex half autoneg off
```

**Gejala yang Terlihat:**  
Tautan tampak aktif, namun transfer file merangkak pada hitungan kilobita per detik. Segera setelah lalu lintas meningkat, kehilangan paket meroket menjadi 30%–50%.

**Prosedur Diagnostik:**  
1. Kueri pengaturan tautan:
   ```bash
   sudo ethtool eth0 | grep -E 'Speed|Duplex'
   ```
   Output menampilkan `Duplex: Half` sementara port switch adalah Full Duplex.
2. Periksa penghitung tabrakan antarmuka:
   ```bash
   ip -s link show eth0
   ```
   Penghitung `collsns` meningkat pesat di bawah beban. Tabrakan terlambat (late collisions) terjadi karena satu sisi mentransmisikan dengan asumsi media didedikasikan, bertabrakan dengan frame dari mitra half-duplex.

**Solusi:**  
Pulihkan negosiasi otomatis sehingga kedua mitra tautan menyinkronkan dengan bersih ke Full Duplex:

```bash
sudo ethtool -s eth0 autoneg on
```

---

## 8. Langkah 7: Tantangan Praktis Rekayasa (Practical Engineering Challenge)

Untuk membuktikan penguasaan operasi lapisan fisik dan data link:

1. **Tulis Auditor Kesehatan Tautan Otomatis (`audit-layer2.sh`):**
   - Skrip memeriksa antarmuka `eth0`.
   - Verifikasi bahwa `Link detected:` melaporkan `yes`.
   - Verifikasi bahwa `Duplex:` melaporkan `Full`.
   - Periksa `ip -s link show eth0` dan verifikasi bahwa `RX errors`, `dropped`, dan `collsns` adalah 0.
   - Jika tautan sehat dan bebas kesalahan, cetak `[OK] Layer 2 link healthy: Speed/Duplex confirmed` dan keluar dengan kode 0.
   - Jika tautan mati, duplex adalah half, atau kesalahan CRC terdeteksi, cetak `[FAIL] Physical link defect detected` ke stderr dan keluar dengan kode 1.
2. **Kriteria Verifikasi:**
   - Jalankan skrip pada tautan yang sehat dan verifikasi kode keluar 0 yang bersih.
   - Uji deteksi dengan menyetel sementara half duplex dan verifikasi bahwa skrip mendeteksi kerusakan tersebut dan keluar dengan kode 1.
