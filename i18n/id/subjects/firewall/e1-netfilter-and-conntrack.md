---
i18n:
  source: subjects/firewall/e1-netfilter-and-conntrack.md
  source_hash: cf99124e718a
  status: translated
---

# E1: Kerangka Kerja Netfilter Linux dan Pelacakan Koneksi (Connection Tracking)

**Domain:** E — Firewall, Penyaringan Lalu Lintas & Network Address Translation  
**Status:** Selesai  
**Prasyarat:** Fondasi Jaringan Linux (OSI/TCP-IP, `iproute2`, tabel routing, network namespace).

---

## 1. Tantangan Rekayasa: Pencegatan Paket di Dalam Kernel dan Pelacakan Aliran Stateful

Setiap host Linux yang berkomunikasi di jaringan atau meneruskan paket antar-antarmuka harus membuat keputusan deterministik untuk setiap frame jaringan yang tiba di Network Interface Card (NIC): apakah kernel harus **menerima (accept)**, **membuang (drop)**, **meneruskan (forward)**, atau **menulis ulang (rewrite / NAT)** paket tersebut?

Melakukan penyaringan paket dalam aplikasi user-space (seperti proxy yang membaca raw socket) menimbulkan hambatan arsitektur yang parah:
1. **Bottleneck Perpindahan Konteks (Context-Switch):** Menarik setiap paket melintasi batas kernel-ke-pengguna memerlukan salinan memori dan sakelar konteks penjadwal CPU, yang menghancurkan throughput.
2. **Titik Buta Lalu Lintas Transit:** Ketika Linux bertindak sebagai router atau gateway enterprise (`net.ipv4.ip_forward = 1`), paket yang diteruskan transit sepenuhnya di dalam konteks softirq kernel. Tidak ada socket user-space yang pernah membuka atau memilikinya.

Kerangka kerja Linux **Netfilter** memecahkan masalah ini dengan menyematkan lima hook pencegatan inti langsung ke dalam tumpukan protokol jaringan kernel:
- `PREROUTING`: Mencegat paket segera setelah masuk dari driver NIC sebelum keputusan routing kernel.
- `INPUT`: Mencegat paket yang IP tujuannya cocok dengan alamat lokal pada host.
- `FORWARD`: Mencegat paket transit yang ditujukan untuk subnet jarak jauh.
- `OUTPUT`: Mencegat paket yang dibuat secara lokal oleh proses host sebelum keluar dari perutean.
- `POSTROUTING`: Mencegat semua paket keluar segera sebelum transmisi keluar melalui NIC fisik.

Tanpa **Pelacakan Koneksi (Connection Tracking / `nf_conntrack`)**, penyaringan paket bersifat sepenuhnya stateless:
- Ketika host internal (`10.0.1.10`) mengirimkan permintaan HTTPS keluar ke `1.1.1.1:443`, server jarak jauh membalas dari port 443 ke port efemeral tinggi milik klien (misalnya, `54321`).
- Firewall stateless tidak dapat mengetahui bahwa paket masuk ke port `54321` ini adalah respons yang sah. Untuk mengizinkan balasan tersebut, administrator terpaksa membuka semua port efemeral (`1024-65535`) ke seluruh internet!
- Selain itu, **UDP tidak memiliki flag jabat tangan sama sekali**—penyaringan stateless tidak dapat membedakan respons DNS asli dari penyelidikan (probe) UDP palsu.

**Pelacakan Koneksi (`nf_conntrack`)** memelihara tabel status di dalam kernel yang melacak aliran dua arah. Ini secara otomatis mengidentifikasi lalu lintas kembali dan mengotorisasinya menggunakan satu aturan berkinerja tinggi: `ct state established,related accept`.

Misi operasional kita dalam pembelajaran ini:
- Memeriksa dan menyesuaikan batas pelacakan koneksi kernel Linux di `/etc/sysctl.d/99-conntrack.conf`.
- Memasang dan mengoperasikan alat CLI `conntrack` untuk memeriksa status aliran 5-tuple yang aktif.
- Menyusun aturan firewall host stateful menggunakan `nftables` yang secara ketat membedakan lalu lintas `NEW`, `ESTABLISHED`, `RELATED`, dan `INVALID`.
- Merusak, mendiagnosis, dan memperbaiki kegagalan pelacakan koneksi dunia nyata.

---

## 2. Langkah 1: Instalasi Conntrack dan Utilitas Diagnostik

Masuk ke host Linux sebagai administrator:

```bash
sudo apt-get update && sudo apt-get install -y conntrack net-tools tcpdump
```

### Pahami perintah dan paket yang diinstal

- `sudo`: Meningkatkan hak eksekusi ke root, diperlukan untuk memeriksa tabel status kernel dan mengonfigurasi sysctl.
- `apt-get update`: Menyegarkan cache indeks repositori paket lokal.
- `apt-get install -y`: Menginstal paket yang ditentukan secara non-interaktif (`-y`).
- `conntrack`: Utilitas baris perintah administratif yang digunakan untuk mengueri, memfilter, membuat, dan menghapus entri langsung di tabel status `nf_conntrack` kernel.
- `net-tools`: Rangkaian diagnostik jaringan lama yang menyediakan `netstat` dan statistik socket.
- `tcpdump`: Utilitas sniffer paket yang digunakan untuk memverifikasi kedatangan dan penolakan paket pada tingkat kabel.

Verifikasi bahwa modul kernel `nf_conntrack` telah dimuat:

```bash
sudo lsmod | grep conntrack
```

Jika modul belum dimuat, modul akan dimuat secara otomatis saat memanggil perintah status `conntrack` atau `nftables` apa pun.

---

## 3. Langkah 2: Konfigurasi Parameter Kernel Conntrack (/etc/sysctl.d/99-conntrack.conf)

Di lingkungan produksi, parameter pelacakan koneksi kernel default dapat menyebabkan kehabisan kapasitas tabel selama lonjakan lalu lintas atau serangan DDoS.

Buat `/etc/sysctl.d/99-conntrack.conf`:

```bash
sudo nano /etc/sysctl.d/99-conntrack.conf
```

Masukkan konfigurasi persis ini ke dalam file:

```ini
# Maximum number of concurrent tracked connections
net.netfilter.nf_conntrack_max = 262144

# Reduce established TCP timeout from 5 days to 12 hours
net.netfilter.nf_conntrack_tcp_timeout_established = 43200

# Fast cleanup of closing connections
net.netfilter.nf_conntrack_tcp_timeout_close_wait = 60
net.netfilter.nf_conntrack_tcp_timeout_fin_wait = 120
net.netfilter.nf_conntrack_tcp_timeout_time_wait = 120

# Enforce strict TCP state tracking
net.netfilter.nf_conntrack_tcp_loose = 0
```

### Pahami apa yang baru saja Anda konfigurasikan baris demi baris

**Pertama: Kapasitas Tabel Maksimum**

```ini
net.netfilter.nf_conntrack_max = 262144
```

- `nf_conntrack_max`: Jumlah maksimum entri aliran bersamaan yang diizinkan dalam tabel status kernel. Setiap entri menghabiskan sekitar 320 bita memori slab kernel yang tidak dapat di-swap (`struct nf_conn`). Nilai `262144` mengakomodasi beban kerja enterprise sambil menghabiskan sekitar 80 MB RAM.
- **Perangkap Tabel Penuh:** Jika jumlah aliran aktif melebihi `nf_conntrack_max`, kernel segera mulai membuang semua koneksi masuk dan keluar baru, mencatat `nf_conntrack: table full, dropping packet` di `dmesg`.

**Kedua: Pengatur Waktu Kedaluwarsa Aliran (Flow Expiration Timers)**

```ini
net.netfilter.nf_conntrack_tcp_timeout_established = 43200
net.netfilter.nf_conntrack_tcp_timeout_close_wait = 60
net.netfilter.nf_conntrack_tcp_timeout_fin_wait = 120
net.netfilter.nf_conntrack_tcp_timeout_time_wait = 120
```

- `nf_conntrack_tcp_timeout_established = 43200`: Waktu dalam detik (12 jam) di mana koneksi `ESTABLISHED` yang menganggur (idle) tetap berada dalam tabel sebelum dibersihkan. Nilai default Linux adalah 432.000 detik (5 hari!), yang menyebabkan socket yang ditinggalkan atau terputus secara tidak wajar bertahan dalam memori selama berhari-hari, membuang-buang kapasitas tabel.
- `close_wait`, `fin_wait`, `time_wait`: Mempercepat reklamasi socket yang sedang menutup setelah pertukaran FIN/ACK dimulai, membebaskan slot tabel dengan cepat.

**Ketiga: Penegakan Jabat Tangan TCP yang Ketat**

```ini
net.netfilter.nf_conntrack_tcp_loose = 0
```

- `nf_conntrack_tcp_loose`: Bila disetel ke `1` (default), Linux mengizinkan paket `ACK` TCP di tengah aliran yang tidak berurutan untuk membuat entri conntrack `NEW` bahkan jika kernel tidak pernah melihat jabat tangan tiga arah `SYN` awal. Menyetel `loose = 0` memberlakukan validasi status yang ketat: hanya paket dengan flag `SYN` yang dapat memulai koneksi TCP baru, memblokir serangan injeksi di tengah aliran.

---

## 4. Langkah 3: Terapkan dan Periksa Parameter Aliran Kernel

Terapkan konfigurasi sysctl segera tanpa me-reboot sistem:

```bash
sudo sysctl -p /etc/sysctl.d/99-conntrack.conf
```

- `sysctl -p`: Memuat dan menerapkan pengaturan langsung dari file yang ditentukan.

Periksa jumlah koneksi aktif saat ini yang dilacak oleh kernel:

```bash
cat /proc/sys/net/netfilter/nf_conntrack_count
```

- Mencetak jumlah integer saat ini dari aliran yang dilacak. Bandingkan nilai ini dengan `net.netfilter.nf_conntrack_max`.

Periksa ukuran bucket tabel hash:

```bash
cat /sys/module/nf_conntrack/parameters/hashsize
```

- Untuk kinerja optimal, ukuran tabel hash kernel (`hashsize`) harus disesuaikan sehingga panjang rata-rata rantai bucket adalah antara 4 dan 8 entri:
  $$\text{hashsize} = \frac{\text{nf\_conntrack\_max}}{4}$$
- Untuk `max` sebesar 262.144, `hashsize` biasanya adalah 65.536 bucket.

---

## 5. Langkah 4: Memeriksa Aliran Langsung Menggunakan CLI conntrack

Perintah `conntrack` menyediakan akses real-time ke tabel aliran kernel.

Tampilkan semua entri pelacakan koneksi yang aktif:

```bash
sudo conntrack -L
```

Filter entri berdasarkan protokol:

```bash
sudo conntrack -L -p tcp
```

### Pahami format rekaman conntrack baris demi baris

Entri pelacakan koneksi aktif ditampilkan sebagai:

```
tcp 6 431999 ESTABLISHED src=10.0.1.10 dst=1.1.1.1 sport=54321 dport=443 src=1.1.1.1 dst=10.0.1.10 sport=443 dport=54321 [ASSURED] mark=0 use=1
```

- `tcp`: Nama protokol Layer 4.
- `6`: Nomor protokol (protokol IANA 6 = TCP).
- `431999`: Time-to-live (sisa detik sebelum entri menganggur ini kedaluwarsa).
- `ESTABLISHED`: Status protokol aktif.
- **5-Tuple Arah Asli (Original Direction):**
  - `src=10.0.1.10`: IP sumber klien pemula.
  - `dst=1.1.1.1`: IP tujuan server.
  - `sport=54321`: Port sumber.
  - `dport=443`: Port tujuan.
- **5-Tuple Arah Balasan (Reply Direction):**
  - `src=1.1.1.1`: IP sumber balasan yang diharapkan.
  - `dst=10.0.1.10`: IP tujuan balasan yang diharapkan.
  - `sport=443`: Port sumber balasan yang diharapkan.
  - `dport=54321`: Port tujuan balasan yang diharapkan.
- `[ASSURED]`: **Flag kritis.** Menunjukkan bahwa paket yang valid telah berpindah dalam **kedua** arah (asli dan balasan cocok). Di bawah tekanan memori, kernel tidak akan mengusir aliran `[ASSURED]` lebih awal.
- `mark=0`: Tanda firewall internal 32-bit (`skb->mark`).
- `use=1`: Jumlah referensi internal kernel.

### Pantau Peristiwa Aliran Secara Real-Time

Buka terminal kedua dan pantau peristiwa siklus hidup koneksi secara real time:

```bash
sudo conntrack -E
```

- `-E`: Mode peristiwa (event mode). Mengalirkan peristiwa `[NEW]`, `[UPDATE]`, dan `[DESTROY]` saat koneksi terbuka, berpindah status, dan berakhir.

---

## 6. Langkah 5: Menerapkan Pemfilteran Stateful di nftables

Sekarang gabungkan pelacakan koneksi dengan pemfilteran paket. Buka `/etc/nftables.conf`:

```bash
sudo nano /etc/nftables.conf
```

Masukkan ruleset stateful persis ini ke dalam file:

```nft
#!/usr/sbin/nft -f

flush ruleset

table inet filter {
    chain input {
        type filter hook input priority filter;
        policy drop;

        # 1. Accept local loopback
        iifname "lo" accept

        # 2. Stateful return path
        ct state established,related accept

        # 3. Drop invalid packets
        ct state invalid drop

        # 4. Explicit new service connections
        tcp dport 22 ct state new accept
    }

    chain forward {
        type filter hook forward priority filter;
        policy drop;
    }

    chain output {
        type filter hook output priority filter;
        policy accept;
    }
}
```

### Pahami apa yang baru saja Anda konfigurasikan baris demi baris

**Pertama: Jalur Pengembalian Stateful**

```nft
ct state established,related accept
```

- `ct state`: Menanyakan status `nf_conntrack` yang ditetapkan untuk paket saat ini.
- `established`: Mencocokkan paket milik aliran dua arah yang telah disetujui dan dicatat dalam tabel status.
- `related`: Mencocokkan paket yang memulai aliran baru yang secara struktural terhubung ke koneksi yang ada. Terutama, ini mencakup **pesan kesalahan ICMP** (`Destination Unreachable`, `Fragmentation Needed` / PMTUD). Tanpa `related`, Path MTU Discovery akan rusak secara diam-diam!
- `accept`: Mengizinkan paket lewat.
- **Kunci Kinerja:** Karena 99% dari semua paket jaringan milik koneksi yang sudah ada, menempatkan `ct state established,related accept` di bagian atas rantai memastikan hampir semua paket keluar dari firewall setelah evaluasi aturan tunggal.

**Kedua: Membuang Paket yang Rusak**

```nft
ct state invalid drop
```

- `invalid`: Mencocokkan paket yang tidak sesuai dengan koneksi yang diketahui, melanggar batas urutan status TCP (seperti FIN di tengah aliran tanpa sesi aktif), atau berisi checksum yang rusak. Membuangnya lebih awal melindungi aplikasi dari serangan injeksi paket.

**Ketiga: Masuk Baru Eksplisit**

```nft
tcp dport 22 ct state new accept
```

- `ct state new`: Membatasi aturan untuk mencocokkan hanya paket pengaturan koneksi awal (TCP SYN). Setelah jabat tangan selesai, paket berikutnya akan cocok dengan aturan 2 (`established`).

Terapkan ruleset:

```bash
sudo nft -f /etc/nftables.conf
```

---

## 7. Langkah 6: Rusak, Diagnosis, Perbaiki (Break It, Diagnose It, Fix It)

### Skenario Kegagalan 1: Kehabisan Kapasitas Tabel Status di Bawah Lonjakan Lalu Lintas

**Kesalahan yang Disuntikkan:**  
Seorang administrator mensimulasikan banjir koneksi agresif atau menyetel `nf_conntrack_max` terlalu rendah:

```bash
sudo sysctl -w net.netfilter.nf_conntrack_max=10
```

**Gejala yang Terlihat:**  
Setelah membuka 10 socket, semua koneksi berikutnya langsung gagal. Permintaan `curl` atau `ping` keluar hang, dan `dmesg` menampilkan:
```
[  123.456] nf_conntrack: table full, dropping packet
[  123.457] net_ratelimit: 45 callbacks suppressed
```

**Prosedur Diagnostik:**  
1. Periksa rasio antara jumlah saat ini dan batas maksimum:
   ```bash
   cat /proc/sys/net/netfilter/nf_conntrack_count
   cat /proc/sys/net/netfilter/nf_conntrack_max
   ```
   Jika `count` sama dengan `max`, tabel telah jenuh.

**Solusi:**  
Pulihkan kapasitas produksi dan verifikasi parameter batas waktu:
```bash
sudo sysctl -w net.netfilter.nf_conntrack_max=262144
```

---

### Skenario Kegagalan 2: Path MTU Discovery Rusak Karena Menghilangkan Status "related"

**Kesalahan yang Disuntikkan:**  
Seorang administrator menulis `ct state established accept` alih-alih `ct state established,related accept`:

```nft
ct state established accept
```

**Gejala yang Terlihat:**  
Respons HTTP kecil dan ping berfungsi normal, namun transfer file besar atau unduhan TLS melalui tautan VPN/PPPoE berhenti tanpa batas setelah mentransfer beberapa kilobita.

**Prosedur Diagnostik:**  
Ketika sebuah paket melebihi MTU router perantara, router membuang paket tersebut dan menghasilkan pesan **ICMP Type 3 Code 4 (Fragmentation Needed)** yang berisi header TCP asli dalam muatannya.
Karena paket ICMP tiba dari IP router perantara (bukan IP server tujuan), paket tersebut tidak cocok dengan `ct state established`. Paket tersebut diklasifikasikan oleh Netfilter sebagai `ct state related`. Menghilangkan `related` menyebabkan firewall membuang pesan ICMP, menciptakan **Lubang Hitam MTU (MTU Black Hole)**.

**Solusi:**  
Selalu sertakan `related` bersama dengan `established`:
```nft
ct state established,related accept
```

---

### Skenario Kegagalan 3: Mengusir Koneksi Liar atau Macet Secara Manual

**Kebutuhan Operasional:**  
Klien yang disusupi atau sesi database yang macet menahan koneksi yang tidak diinginkan dan menghabiskan sumber daya.

**Prosedur Diagnostik dan Pengusiran:**  
Temukan koneksi yang melanggar di tabel:
```bash
sudo conntrack -L -s 10.0.1.50
```

Keluarkan aliran segera dari tabel status kernel menggunakan `conntrack -D`:
```bash
sudo conntrack -D -s 10.0.1.50 -p tcp --dport 5432
```

- `-D`: Menghapus entri yang cocok dari tabel pelacakan koneksi kernel.
- Ketika paket berikutnya dari IP tersebut tiba, paket tersebut tidak lagi cocok dengan `established` dan akan dibuang oleh firewall.

---

## 8. Langkah 7: Tantangan Praktis Rekayasa (Practical Engineering Challenge)

Untuk membuktikan penguasaan Netfilter dan pelacakan koneksi:

1. **Tulis Skrip Pemeriksaan Kesehatan Tabel Status Otomatis (`check-conntrack.sh`):**
   - Skrip membaca `/proc/sys/net/netfilter/nf_conntrack_count` dan `nf_conntrack_max`.
   - Hitung persentase pemanfaatan:
     $$\text{utilization} = \frac{\text{count}}{\text{max}} \times 100$$
   - Jika pemanfaatan melebihi 80%, cetak `[ALERT] Conntrack table utilization critical: X%` ke stderr dan keluar dengan kode 2.
   - Jika pemanfaatan normal, cetak `[OK] Conntrack healthy: count/max (X%)` dan keluar dengan kode 0.
2. **Kriteria Verifikasi:**
   - Jalankan skrip dalam kondisi normal dan amati kode keluar 0.
   - Turunkan sementara `nf_conntrack_max` di bawah jumlah saat ini dan verifikasi bahwa skrip memicu pesan `[ALERT]` dan keluar dengan kode 2.
