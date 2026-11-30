---
i18n:
  source: subjects/dhcp/f2-dhcp-and-time-sync.md
  source_hash: 53b95f17d141
  status: translated
---

# F2: Dynamic Host Configuration Protocol (DHCP) dan Sinkronisasi Waktu (NTP / Chrony)

**Domain:** F — DNS, DHCP, Sinkronisasi Waktu, Kriptografi & PKI  
**Status:** Selesai  
**Prasyarat:** Pengalamatan Ethernet/MAC, subnetting IPv4, siaran broadcast/unicast UDP, manajemen layanan systemd.

---

## 1. Tantangan Rekayasa: Bootstrapping Host Otomatis dan Integritas Temporal

Dalam jaringan enterprise, host komputasi tidak dapat sepenuhnya mengandalkan konfigurasi statis manual. Ketika sebuah workstation fisik, node hypervisor, atau virtual machine baru menyala di subnet internal (`10.0.1.0/24`), perangkat tersebut bermula tanpa alamat IP, tanpa default gateway, tanpa resolver DNS, dan dengan jam perangkat keras yang belum terkalibrasi.

Mengonfigurasi setiap host secara manual menimbulkan dua mode kegagalan kritis:
1. **Penyimpangan Konfigurasi Manusia & Tabrakan IP:** Penetapan manual di lingkungan dengan puluhan atau ratusan perangkat pasti menghasilkan duplikasi IP, subnet mask yang keliru, atau pointer gateway usang yang memutuskan koneksi host.
2. **Penyimpangan Waktu (Clock Drift) dan Kerusakan Kriptografi:** Osilator kristal kuarsa pada motherboard server standar menyimpang antara 10 hingga 100 parts per million (ppm), mengakumulasi perbedaan waktu antara 1 hingga 9 detik setiap hari. Jam yang tidak tersinkronisasi akan langsung merusak:
   - **TLS / HTTPS / X.509 PKI:** Sertifikat ditolak karena jam klien atau server berada di luar jendela masa berlaku `notBefore` dan `notAfter`.
   - **Sistem Otentikasi:** Tiket Kerberos memberlakukan batas toleransi ketat 5 menit; Time-based One-Time Passwords (TOTP) gagal jika timestamp klien dan server tidak cocok.
   - **Status & Penyimpanan Terdistribusi:** Algoritma konsensus Raft dan Paxos, mesin database Multi-Version Concurrency Control (MVCC), serta agregasi log terdistribusi sangat bergantung pada stempel waktu yang konsisten.

Misi operasional kita dalam pembelajaran ini:
- Membangun server DHCP enterprise menggunakan **ISC Kea** (`kea-dhcp4`) pada Debian 12 di `10.0.1.10` untuk mengonfigurasi klien di `10.0.1.0/24` secara otomatis.
- Mengonfigurasi lease pool dinamis (`10.0.1.100` hingga `10.0.1.200`) yang menyediakan subnet mask `255.255.255.0`, default gateway `10.0.1.254`, resolver DNS `10.0.1.10`, search domain `nusantara.id`, dan server NTP `10.0.1.10`.
- Menerapkan reservasi perangkat keras statis yang memetakan MAC `52:54:00:12:34:56` langsung ke `10.0.1.50`.
- Membangun server waktu NTP enterprise menggunakan **Chrony** (`chronyd`) di `10.0.1.10` yang tersinkronisasi dengan sumber hulu (upstream), mendisiplinkan jam lokal secara monotonik, dan melayani waktu bagi klien internal.
- Memverifikasi perolehan lease, memeriksa status socket, memantau lalu lintas kabel, serta mendiagnosis kegagalan operasional dunia nyata.

---

## 2. Langkah 1: Instalasi Layanan Kea DHCPv4 dan Chrony

Masuk ke server manajemen `10.0.1.10` sebagai administrator:

```bash
sudo apt-get update && sudo apt-get install -y kea-dhcp4-server chrony
```

### Pahami perintah dan paket yang diinstal

- `sudo`: Meningkatkan hak eksekusi ke root, diperlukan untuk menulis file konfigurasi di `/etc/kea` dan `/etc/chrony` serta mendaftarkan unit systemd.
- `apt-get update`: Menyegarkan cache indeks paket repositori lokal terhadap repositori cermin Debian untuk memastikan rilis paket terverifikasi.
- `apt-get install -y`: Menginstal paket-paket yang ditentukan tanpa meminta konfirmasi manual di stdin (`-y`).
- `kea-dhcp4-server`: Daemon DHCP IPv4 ISC Kea modern (`kea-dhcp4`), dirancang dengan arsitektur modular, konfigurasi JSON yang ketat, dan mesin sewa (lease) berkinerja tinggi.
- `chrony`: Rangkaian sinkronisasi waktu yang terdiri dari daemon `chronyd` dan CLI kontrol `chronyc`. Chrony menyatukan jam lebih cepat daripada `ntpd` lama, menangani konektivitas terputus-putus dengan mulus, dan mendisiplinkan jam kernel Linux secara aman.

Periksa bahwa layanan yang diinstal telah terdaftar di systemd:

```bash
systemctl is-active chrony
```

`is-active` menanyakan systemd dan mencetak status runtime saat ini (`active` atau `inactive`), keluar dengan kode balik 0 jika aktif.

---

## 3. Langkah 2: Konfigurasi Server Kea DHCPv4 (/etc/kea/kea-dhcp4.conf)

ISC Kea menggunakan format konfigurasi JSON terstruktur. Buka `/etc/kea/kea-dhcp4.conf` di editor Anda:

```bash
sudo nano /etc/kea/kea-dhcp4.conf
```

Ganti isi file dengan konfigurasi lengkap berikut:

```json
{
  "Dhcp4": {
    "interfaces-config": {
      "interfaces": [ "eth0" ]
    },
    "lease-database": {
      "type": "memfile",
      "persist": true,
      "name": "/var/lib/kea/kea-leases4.csv"
    },
    "valid-lifetime": 3600,
    "renew-timer": 1800,
    "rebind-timer": 3150,
    "subnet4": [
      {
        "id": 1,
        "subnet": "10.0.1.0/24",
        "pools": [
          {
            "pool": "10.0.1.100 - 10.0.1.200"
          }
        ],
        "option-data": [
          {
            "name": "routers",
            "data": "10.0.1.254"
          },
          {
            "name": "domain-name-servers",
            "data": "10.0.1.10"
          },
          {
            "name": "domain-name",
            "data": "nusantara.id"
          },
          {
            "name": "ntp-servers",
            "data": "10.0.1.10"
          }
        ],
        "reservations": [
          {
            "hw-address": "52:54:00:12:34:56",
            "ip-address": "10.0.1.50",
            "hostname": "client01"
          }
        ]
      }
    ]
  }
}
```

### Pahami apa yang baru saja Anda konfigurasikan baris demi baris

**Pertama: Wrapper Tingkat Atas dan Pengikatan Antarmuka**

```json
{
  "Dhcp4": {
    "interfaces-config": {
      "interfaces": [ "eth0" ]
    },
```

- `"Dhcp4"`: Objek konfigurasi root yang diwajibkan oleh ISC Kea untuk membungkus semua direktif layanan DHCP IPv4.
- `"interfaces-config"`: Menentukan bagaimana daemon berinteraksi dengan antarmuka jaringan.
- `"interfaces": [ "eth0" ]`: Menentukan antarmuka jaringan yang tepat di mana Kea mendengarkan lalu lintas DHCP yang masuk. Karena klien DHCP yang belum terkonfigurasi mengirimkan frame broadcast dengan IP sumber `0.0.0.0`, Kea membuka raw packet socket (`AF_PACKET`) langsung pada antarmuka yang ditentukan untuk menangkap frame broadcast Ethernet.

**Kedua: Database Sewa (Lease) Persisten**

```json
    "lease-database": {
      "type": "memfile",
      "persist": true,
      "name": "/var/lib/kea/kea-leases4.csv"
    },
```

- `"type": "memfile"`: Memerintahkan Kea untuk menyimpan lease aktif dalam tabel hash di memori untuk pencarian berkecepatan tinggi sambil menulis perubahan status ke disk.
- `"persist": true`: Menjamin bahwa lease ditulis ke penyimpanan persisten sehingga lease aktif bertahan melewati restart daemon dan reboot host tanpa menerbitkan IP duplikat.
- `"name": "/var/lib/kea/kea-leases4.csv"`: Jalur file absolut tempat database lease CSV dikelola pada filesystem.

**Ketiga: Pewaktu Global (Timers)**

```json
    "valid-lifetime": 3600,
    "renew-timer": 1800,
    "rebind-timer": 3150,
```

- `"valid-lifetime": 3600`: Total durasi sewa dalam detik (1 jam). Setelah waktu ini berakhir, jika klien belum memperpanjang sewa, alamat IP akan diklaim kembali oleh server.
- `"renew-timer": 1800`: Timer T1 (50% dari durasi sewa). Pada 1800 detik, klien mengirimkan `DHCPREQUEST` unicast langsung ke `10.0.1.10` untuk memperpanjang lease yang ada.
- `"rebind-timer": 3150`: Timer T2 (87,5% dari durasi sewa). Jika server DHCP asli gagal merespons selama T1, klien memasuki status rebinding dan menyiarkan `DHCPREQUEST` secara broadcast ke server DHCP mana pun yang dapat dijangkau di segmen tersebut.

**Keempat: Definisi Subnet dan Kolam Dinamis**

```json
    "subnet4": [
      {
        "id": 1,
        "subnet": "10.0.1.0/24",
        "pools": [
          {
            "pool": "10.0.1.100 - 10.0.1.200"
          }
        ],
```

- `"subnet4"`: Array dari subnet IPv4 yang dikelola oleh server.
- `"id": 1`: Pengidentifikasi numerik unik wajib untuk subnet ini di seluruh konfigurasi Kea.
- `"subnet": "10.0.1.0/24"`: Prefiks jaringan yang cocok dengan permintaan klien yang masuk di `eth0` atau diteruskan oleh agen relai (`giaddr`).
- `"pools"`: Mendefinisikan rentang alokasi IP dinamis. Di sini, alamat dari `10.0.1.100` hingga `10.0.1.200` (inklusif, 101 alamat tersedia) dialokasikan secara dinamis untuk klien yang tidak direservasi.

**Kelima: Opsi Jaringan (DHCP TLVs)**

```json
        "option-data": [
          {
            "name": "routers",
            "data": "10.0.1.254"
          },
          {
            "name": "domain-name-servers",
            "data": "10.0.1.10"
          },
          {
            "name": "domain-name",
            "data": "nusantara.id"
          },
          {
            "name": "ntp-servers",
            "data": "10.0.1.10"
          }
        ],
```

- `"name": "routers"`: Opsi DHCP 3. Menentukan IP default gateway (`10.0.1.254`) yang dipasang ke dalam tabel routing klien.
- `"name": "domain-name-servers"`: Opsi DHCP 6. Menetapkan resolver rekursif DNS utama (`10.0.1.10`) untuk klien.
- `"name": "domain-name"`: Opsi DHCP 15. Menyuntikkan domain pencarian DNS default (`nusantara.id`), memungkinkan resolusi hostname pendek seperti `ping int-mail`.
- `"name": "ntp-servers"`: Opsi DHCP 42. Menginstruksikan klien untuk menyinkronkan jam sistem mereka dengan server NTP kita di `10.0.1.10`.

**Keenam: Reservasi Host Statis**

```json
        "reservations": [
          {
            "hw-address": "52:54:00:12:34:56",
            "ip-address": "10.0.1.50",
            "hostname": "client01"
          }
        ]
```

- `"reservations"`: Array binding alamat tetap yang terikat pada properti perangkat keras fisik.
- `"hw-address": "52:54:00:12:34:56"`: Alamat MAC Layer 2 Ethernet milik klien.
- `"ip-address": "10.0.1.50"`: Alamat IP khusus yang diberikan setiap kali MAC ini meminta lease. Perhatikan bahwa `10.0.1.50` ditempatkan **di luar** rentang pool dinamis (`10.0.1.100 - 10.0.1.200`) untuk menjamin pemisahan deterministik antara infrastruktur statis dan host dinamis.
- `"hostname": "client01"`: Hostname opsional yang disuntikkan ke dalam konfigurasi klien.

---

## 4. Langkah 3: Validasi, Terapkan, dan Verifikasi Socket Kea

Sebelum me-restart layanan apa pun, validasi file konfigurasi secara offline menggunakan pemeriksa sintaksis bawaan Kea:

```bash
sudo kea-dhcp4 -t /etc/kea/kea-dhcp4.conf
```

### Pahami perintah verifikasi

- `kea-dhcp4`: Biner yang dapat dieksekusi untuk daemon DHCP IPv4.
- `-t`: Flag mode uji (test mode). Memerintahkan Kea untuk mem-parsing file JSON, memvalidasi tipe skema, mengonfirmasi batas CIDR, dan memastikan rentang pool valid tanpa mengikat socket atau memulai proses latar belakang.
- Output yang diharapkan: Perintah mencetak output informasi yang diakhiri dengan `DHCP4_CONFIG_COMPLETE` atau `Syntax check successful`, keluar dengan status kode 0.

Sekarang restart dan aktifkan layanan:

```bash
sudo systemctl restart kea-dhcp4-server
sudo systemctl enable kea-dhcp4-server
```

Verifikasi bahwa daemon secara aktif terikat pada port UDP 67:

```bash
sudo ss -ulnp | grep :67
```

- `ss`: Utilitas modern untuk memeriksa socket jaringan.
- `-u`: Filter untuk socket UDP.
- `-l`: Tampilkan hanya socket yang sedang mendengarkan (listening).
- `-n`: Tampilkan port dan alamat IP numerik alih-alih me-resolve nama layanan.
- `-p`: Tampilkan nama proses dan PID yang memiliki setiap socket.
- Output yang diharapkan: `UNCONN ... 0.0.0.0:67 ... users:(("kea-dhcp4",pid=...,fd=...))` mengonfirmasi Kea mendengarkan siaran penemuan DHCP yang masuk.

---

## 5. Langkah 4: Konfigurasi Server Waktu Chrony (/etc/chrony/chrony.conf)

Sekarang konfigurasikan server sinkronisasi waktu. Buka `/etc/chrony/chrony.conf`:

```bash
sudo nano /etc/chrony/chrony.conf
```

Ganti file dengan konfigurasi produksi yang bersih ini:

```conf
pool 2.debian.pool.ntp.org iburst maxsources 4

driftfile /var/lib/chrony/chrony.drift

makestep 1.0 3

rtcsync

allow 10.0.1.0/24

local stratum 10
```

### Pahami apa yang baru saja Anda konfigurasikan baris demi baris

**Pertama: Sumber NTP Hulu (Upstream)**

```conf
pool 2.debian.pool.ntp.org iburst maxsources 4
```

- `pool`: Menentukan hostname DNS pool NTP yang me-resolve ke beberapa server NTP yang beragam secara geografis.
- `2.debian.pool.ntp.org`: Pool NTP resmi Debian yang menyediakan sumber waktu publik Stratum 1 dan Stratum 2.
- `iburst`: Kata kunci optimasi krusial. Ketika `chronyd` dimulai, ia mengirimkan semburan (burst) 4 hingga 8 paket dengan jeda 2 detik alih-alih menunggu interval polling standar (biasanya 64 detik). Ini memungkinkan daemon menghitung offset jam awal dan latensi bolak-balik jaringan dalam hitungan detik setelah boot.
- `maxsources 4`: Membatasi daemon untuk mempertahankan paling banyak 4 peer aktif dari pool, mencegah pemborosan memori dan socket.

**Kedua: Penyimpangan Osilator dan Pendisiplinan Jam**

```conf
driftfile /var/lib/chrony/chrony.drift

makestep 1.0 3

rtcsync
```

- `driftfile`: Menentukan lokasi tempat `chronyd` menulis tingkat penyimpangan terukur (dalam parts per million, ppm) dari osilator perangkat keras lokal. Pada reboot berikutnya, Chrony membaca file ini secara instan untuk mengompensasi cacat kristal bahkan sebelum menjangkau peer jaringan.
- `makestep 1.0 3`: Mengontrol **stepping** versus **slewing**.
  - Dalam operasi normal, `chronyd` **slews** jam: ia menyesuaikan kecepatan tick kernel secara mulus sehingga waktu bergerak lebih cepat atau lebih lambat tanpa pernah melompat mundur. Slewing menjaga sifat monotonik yang diwajibkan oleh database dan pengelola kunci (lock managers).
  - Parameter `1.0 3` menetapkan: Jika penyimpangan jam melebihi `1.0` detik selama `3` pembaruan jam pertama setelah startup, lakukan step (lompatkan) jam secara instan agar cocok dengan waktu referensi. Setelah 3 pembaruan, Chrony sepenuhnya melakukan slew, mencegah lompatan mundur waktu yang merusak saat sistem sedang melayani lalu lintas langsung.
- `rtcsync`: Mengaktifkan sinkronisasi otomatis kernel terhadap Hardware Real-Time Clock (`/dev/rtc0`) setiap 11 menit ketika waktu terkunci.

**Ketiga: Melayani Waktu untuk Klien Internal**

```conf
allow 10.0.1.0/24

local stratum 10
```

- `allow 10.0.1.0/24`: Membuka socket pendengar NTP (port UDP 123) untuk menerima kueri klien yang berasal dari subnet LAN internal kita. Secara default, `chronyd` bertindak murni sebagai klien NTP. Menentukan `allow` mengaktifkan mode server untuk subnet yang diotorisasi. Jangan pernah menentukan `allow all` pada node internet yang menghadap publik untuk mencegah serangan amplifikasi NTP.
- `local stratum 10`: Menetapkan server kita sebagai sumber waktu otoritatif terisolasi pada Stratum 10 jika semua koneksi internet hulu terputus. Ini memastikan klien internal di `10.0.1.0/24` tetap tersinkronisasi satu sama lain bahkan selama pemadaman jaringan area luas hulu.

---

## 6. Langkah 5: Validasi dan Terapkan Konfigurasi Chrony

Validasi sintaksis file konfigurasi dan restart daemon:

```bash
sudo chronyd -p
```

- `chronyd -p`: Mem-parsing `/etc/chrony/chrony.conf` dan mencetak konfigurasi aktif ke stdout, keluar dengan status kesalahan jika sintaksis atau nama direktif tidak valid.

Restart dan aktifkan daemon Chrony:

```bash
sudo systemctl restart chrony
sudo systemctl enable chrony
```

Verifikasi bahwa Chrony telah mengikat port UDP 123:

```bash
sudo ss -ulnp | grep :123
```

Periksa status sinkronisasi waktu aktif menggunakan `chronyc`:

```bash
chronyc -n sources -v
```

### Pahami output diagnostik

- `chronyc`: Antarmuka baris perintah administratif untuk daemon Chrony.
- `-n`: Menonaktifkan pencarian reverse DNS untuk alamat IP. Jika server DNS Anda mengalami masalah atau perbedaan waktu Anda besar, kueri reverse DNS akan hang. Selalu gunakan `-n` selama pengujian dan pemecahan masalah.
- `sources`: Menanyakan `chronyd` untuk daftar peer dan server NTP yang aktif.
- `-v`: Flag verbose yang mencetak legenda tajuk kolom yang menjelaskan bidang output.

Contoh output yang diharapkan:

```
MS Name/IP address         Stratum Poll Reach LastRx Last sample
===============================================================================
^* 162.159.200.1                 3   6   377    12   -85us[ -120us] +/-   14ms
^+ 103.111.45.6                  2   6   377    14   +420us[ +420us] +/-   22ms
```

- `M` (Mode): `^` menunjukkan peer server NTP.
- `S` (State):
  - `*`: Sumber tersinkronisasi utama saat ini yang digunakan untuk mendisiplinkan jam lokal.
  - `+`: Sumber gabungan yang disertakan dalam perhitungan matematis berbobot.
  - `-`: Sumber yang dikecualikan (outlier atau jitter jaringan tinggi).
  - `?`: Sumber yang tidak dapat dijangkau atau belum tervalidasi.
- `Stratum`: Jarak dari jam referensi (Stratum 1 = jam atom/GPS langsung).
- `Reach`: Register geser oktal 8-bit yang mencatat hasil dari 8 polling terakhir. `377` dalam oktal adalah biner `11111111`, yang berarti semua 8 upaya polling terbaru berhasil tanpa kehilangan paket.
- `Last sample`: Penyimpangan terukur saat ini dan margin kesalahan.

Periksa status keseluruhan jam sistem:

```bash
chronyc tracking
```

Verifikasi bahwa `Leap status` melaporkan `Normal` dan `System time` melaporkan offset di bawah beberapa milidetik.

---

## 7. Langkah 6: Uji Bootstrapping Jaringan Klien dan Sinkronisasi Waktu

Sekarang beralihlah ke mesin klien (`client01`) yang terhubung ke segmen Layer 2 yang sama (`10.0.1.0/24`).

### Tangkap lalu lintas DHCP di server

Sebelum menjalankan permintaan klien, buka terminal kedua di server `10.0.1.10` dan pantau aliran paket:

```bash
sudo tcpdump -ni eth0 port 67 or port 68 -vv
```

- `tcpdump`: Utilitas analisis paket.
- `-n`: Jangan me-resolve alamat IP ke hostname.
- `-i eth0`: Mendengarkan pada antarmuka jaringan yang terhubung ke LAN klien.
- `port 67 or port 68`: Menangkap port UDP standar klien dan server BOOTP/DHCP.
- `-vv`: Output verbositas tinggi yang menampilkan jenis pesan DHCP, ID transaksi (`xid`), dan nilai opsi.

### Picu DHCP pada klien

Pada `client01`, picu permintaan sewa baru:

```bash
sudo dhclient -v eth0
```

- `dhclient`: Utilitas klien DHCP standar ISC.
- `-v`: Mode verbose, mencetak setiap tahap jabat tangan akuisisi ke stdout.

Amati jabat tangan 4 langkah **DORA** yang tercetak di `tcpdump` dan `dhclient`:
1. `DHCPDISCOVER`: Klien menyiarkan broadcast dari `0.0.0.0:68` ke `255.255.255.255:67` untuk meminta parameter konfigurasi.
2. `DHCPOFFER`: Server `10.0.1.10` merespons menawarkan alamat IP dan opsi yang dikonfigurasi.
3. `DHCPREQUEST`: Klien menyiarkan broadcast mengonfirmasi penerimaan tawaran `10.0.1.10`.
4. `DHCPACK`: Server mengakui sewa, menyimpannya ke penyimpanan persisten.

Verifikasi bahwa klien menerima konfigurasi jaringan yang diharapkan:

```bash
ip -4 addr show eth0
ip route show
cat /etc/resolv.conf
```

Periksa database sewa aktif di server `10.0.1.10`:

```bash
cat /var/lib/kea/kea-leases4.csv
```

File CSV akan mencantumkan `address,hwaddr,client_id,valid_lifetime,expire,subnet_id`, mengonfirmasi bahwa sewa tersimpan dengan aman di disk.

### Verifikasi Sinkronisasi Waktu Klien

Pada `client01`, verifikasi bahwa Chrony atau `timedatectl` mengarah ke server NTP kita `10.0.1.10`:

```bash
chronyc -n sources -v
```

Output harus menampilkan `^* 10.0.1.10` dengan status `*` dan `Reach` mendekati `377`.

---

## 8. Langkah 7: Rusak, Diagnosis, Perbaiki (Break It, Diagnose It, Fix It)

### Skenario Kegagalan 1: Kea Gagal Berjalan Karena Koma Berlebih (Trailing Comma) pada JSON

**Kesalahan yang Disuntikkan:**  
Seorang administrator mengedit `/etc/kea/kea-dhcp4.conf` dan meninggalkan koma di akhir item terakhir pada array opsi:

```json
        "option-data": [
          {
            "name": "routers",
            "data": "10.0.1.254"
          },
        ]
```

**Gejala yang Terlihat:**  
Me-restart layanan langsung gagal:

```
systemctl restart kea-dhcp4-server
Job for kea-dhcp4-server.service failed because the control process exited with error code.
```

**Prosedur Diagnostik:**  
Jalankan mode uji Kea untuk menemukan kesalahan sintaksis yang tepat:

```bash
sudo kea-dhcp4 -t /etc/kea/kea-dhcp4.conf
```

Kea mencetak baris kegagalan dan kolom karakter yang tepat:
```
ERROR [kea-dhcp4.dhcp4/...] DHCP4_CONFIG_SYNTAX_ERROR: JSON syntax error: /etc/kea/kea-dhcp4.conf:24:9: Extra comma or missing closing bracket
```

**Solusi:**  
Hapus tanda koma di akhir baris 23. JSON dengan ketat melarang tanda koma setelah elemen terakhir dari sebuah array atau objek. Uji ulang dengan `kea-dhcp4 -t` dan restart layanan.

---

### Skenario Kegagalan 2: Klien Chrony Melaporkan Sumber Tidak Terjangkau (^? dan Reach 0)

**Kesalahan yang Disuntikkan:**  
Aturan firewall membuang lalu lintas UDP yang masuk pada port 123, atau `chrony.conf` server menghilangkan direktif `allow 10.0.1.0/24`.

**Gejala yang Terlihat:**  
Pada `client01`, `chronyc -n sources` menampilkan:

```
MS Name/IP address         Stratum Poll Reach LastRx Last sample
===============================================================================
^? 10.0.1.10                     0   6     0      -     +0ns[   +0ns] +/-    0ns
```

`^?` berarti tidak dapat dijangkau atau tidak tersinkronisasi, dan `Reach = 0` menunjukkan nol paket yang diterima dari server.

**Prosedur Diagnostik:**  
1. Pada server `10.0.1.10`, uji apakah `chrony.conf` mengizinkan subnet klien:
   ```bash
   grep allow /etc/chrony/chrony.conf
   ```
2. Verifikasi bahwa firewall mengizinkan port UDP 123 yang masuk:
   ```bash
   sudo nft list ruleset | grep 123
   ```
3. Uji penerimaan paket di server menggunakan tcpdump saat klien mengirimkan kueri:
   ```bash
   sudo tcpdump -ni eth0 udp port 123
   ```
   Jika paket klien tiba tetapi server tidak pernah merespons, daemon membuang kueri karena aturan `allow` yang hilang.

**Solusi:**  
Tambahkan `allow 10.0.1.0/24` ke `/etc/chrony/chrony.conf` pada `10.0.1.10` dan muat ulang layanan:

```bash
sudo systemctl reload chrony
```

---

### Skenario Kegagalan 3: Upaya makestep Tanpa Hak Akses oleh Pengguna Non-Privilege

**Kesalahan yang Disuntikkan:**  
Skrip unprivileged menjalankan `chronyc makestep` tanpa `sudo`:

```bash
chronyc makestep
```

**Gejala yang Terlihat:**  
Perintah gagal dengan pesan kesalahan:
```
501 Not authorised
```

**Prosedur Diagnostik:**  
Periksa bagaimana `chronyc` berkomunikasi dengan `chronyd`:
- Perintah read-only (seperti `sources` dan `tracking`) dapat mengueri `127.0.0.1:323` melalui UDP.
- Perintah yang mengubah status (seperti `makestep` atau `burst`) memodifikasi jam kernel Linux dan harus berkomunikasi melalui socket domain Unix `/run/chrony/chronyd.sock`. Socket ini dilindungi dengan izin root saja (`0660` dimiliki oleh root).

**Solusi:**  
Selalu jalankan perintah administratif Chrony yang memodifikasi status dengan hak istimewa root:

```bash
sudo chronyc makestep
```

---

### Skenario Kegagalan 4: Server DHCP Liar (Rogue) Menyebabkan Tabrakan Alamat IP

**Kesalahan yang Disuntikkan:**  
VM pengujian yang salah konfigurasi pada bridge yang sama menjalankan instance `dnsmasq` tidak sah yang membagikan alamat dari `192.168.1.0/24`.

**Gejala yang Terlihat:**  
Klien terkadang menerima gateway yang salah (`192.168.1.1`) dan kehilangan konektivitas internet serta DNS.

**Prosedur Diagnostik:**  
Jalankan `tcpdump` selama proses penemuan klien:

```bash
sudo tcpdump -ni eth0 port 67 or port 68 -vv
```

Cari paket `DHCPOFFER`. Dua penawaran terpisah akan muncul dengan nilai `Server-ID` berbeda:
- Tawaran 1: `Server-ID: 10.0.1.10`
- Tawaran 2: `Server-ID: 192.168.1.5` (Server liar teridentifikasi!)

**Solusi:**  
Temukan mesin yang bermasalah menggunakan alamat MAC Layer 2 dari header Ethernet pada penawaran liar tersebut, hentikan daemon yang tidak sah, dan konfigurasikan DHCP Snooping pada switch terkelola untuk membuang pesan server DHCP dari port akses yang tidak tepercaya.

---

## 9. Langkah 8: Tantangan Praktis Rekayasa (Practical Engineering Challenge)

Untuk membuktikan penguasaan penuh atas DHCP enterprise dan sinkronisasi waktu, terapkan konfigurasi ini secara mandiri:

1. **Perluas Kea DHCPv4 untuk Mendukung Subnet DMZ (`10.0.2.0/24`):**
   - Di `/etc/kea/kea-dhcp4.conf`, tambahkan objek subnet kedua di bawah `subnet4` dengan `id: 2`.
   - Subnet: `10.0.2.0/24`.
   - Kolam alokasi dinamis: `10.0.2.100 - 10.0.2.150`.
   - Default router: `10.0.2.254`.
   - Resolver DNS: `10.0.1.10`.
   - Search domain: `nusantara.id`.
   - Server NTP: `10.0.1.10`.
2. **Otorisasi DMZ di Chrony:**
   - Di `/etc/chrony/chrony.conf`, tambahkan `allow 10.0.2.0/24`.
3. **Kriteria Verifikasi:**
   - `sudo kea-dhcp4 -t /etc/kea/kea-dhcp4.conf` lolos tanpa kesalahan.
   - `systemctl reload kea-dhcp4-server` dan `systemctl reload chrony` berhasil dengan bersih.
   - Host di DMZ menerima alamat dari kolam `10.0.2.100 - 10.0.2.150` dan menyinkronkan waktu dengan `10.0.1.10`.
