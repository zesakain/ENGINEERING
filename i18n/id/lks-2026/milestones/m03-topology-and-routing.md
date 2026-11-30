---
i18n:
  source: lks-2026/milestones/m03-topology-and-routing.md
  source_hash: e93945b88616
  status: translated
---

# Milestone 03: Topologi Multi-Homed & Perutean Kernel Linux

## A. Tujuan Pembelajaran

Pada akhir pencapaian ini, Anda akan dapat:

1. Konfigurasikan `fw.nusantara.id` (VM 100) sebagai router Linux multi-home yang menjembatani bidang data `NET-INT` (`vmbr3`), `NET-DMZ` (`vmbr4`), dan `NET-WAN` (`vmbr2`) sambil mengisolasi `INT-MGMT` secara ketat (`vmbr1`) bidang kendali.
2. Aktifkan dan pertahankan penerusan paket IPv4 kernel (`net.ipv4.ip_forward=1`) melalui `sysctl` dan jelaskan bagaimana Linux Forwarding Information Base (FIB) melakukan pencarian rute pencocokan awalan terpanjang.
3. Mendiagnosis dan mencegah **perutean asimetris** dan **kebocoran bidang manajemen** di host multi-home.
4. Telusuri jalur paket Layer 2 + Layer 3 end-to-end lengkap (pengurangan TTL, penulisan ulang MAC, header IP tidak berubah) dari `NET-INT` (`int-mail`) melalui `fw.nusantara.id` ke `NET-DMZ` (`web-lb`, `web-01`, `web-02`) dan `NET-WAN` (`client`).

---

## B.Prasyarat

- Penyelesaian **Pencapaian 00–02**: Seluruh 6 VM (`100`–`105`) yang terpasang pada `vmbr1`–`vmbr4` dengan antarmuka `INT-MGMT` (`ens18`) dan bidang data (`ens19`) statis yang dikonfigurasi pada `101`–`105`.
- Pengertian CIDR, ARP, ICMP, `ip route`, dan `tcpdump`.

---

## C. Landasan Konseptual

### Bidang Manajemen vs. Pemisahan Bidang Data

Di jaringan perusahaan produksi, **lalu lintas kontrol/manajemen** (sesi admin SSH, pemantauan, pemeriksaan penilaian `TCP 9000` otomatis) dipisahkan dari **lalu lintas bidang data** (permintaan HTTP pengguna, kueri email/DNS, terowongan VPN):
- **Management Plane (`vmbr1` / `INT-MGMT`: `172.20.0.0/24`)**: Terlampir ke `ens18` di seluruh 6 VM (`172.20.0.11`–`.16/24`, host Proxmox di `172.20.0.1/24`). **Tidak ada gateway default** yang dikonfigurasi pada `ens18`, dan `fw.nusantara.id` harus **tidak pernah** meneruskan paket antara `INT-MGMT` dan `NET-INT`/`NET-DMZ`/`NET-WAN`. Bahkan jika `DMZ` atau `WAN` disusupi atau salah dikonfigurasi, administrator dan mesin penilaian (`TCP 9000`) mempertahankan jangkauan out-of-band melalui `vmbr1`.
- **Data Plane (`vmbr3` `NET-INT`, `vmbr4` `NET-DMZ`, `vmbr2` `NET-WAN`)**: Semua lalu lintas antar zona harus melintasi `fw.nusantara.id`, yang memiliki IP gateway `.254` untuk `NET-INT` (`10.0.1.254`), `NET-DMZ` (`10.0.2.254`), dan `NET-WAN` (`200.200.200.254`), dan nantinya akan menghentikan OpenVPN (`10.0.10.0/24`).

### Penempatan Router & Gateway Multi-Rumah

`fw.nusantara.id` (VM 100) memiliki empat antarmuka yang dipetakan ke jembatan Proxmox `vmbr1`–`vmbr4`:
- `ens18` (`net0` -> `vmbr1` `INT-MGMT`): `172.20.0.12/24` (hanya manajemen lokal; tidak ada gateway)
- `ens19` (`net1` -> `vmbr3` `NET-INT`): `10.0.1.254/24` (gerbang untuk `int-mail` `10.0.1.10`)
- `ens20` (`net2` -> `vmbr4` `NET-DMZ`): `10.0.2.254/24` (gerbang untuk `web-lb` `.10`, `web-01` `.11`, `web-02` `.12`)
- `ens21` (`net3` -> `vmbr2` `NET-WAN`): `200.200.200.254/24` (rekan dengan `client` `200.200.200.100/24` dan host Proxmox `200.200.200.1/24`)

### Perutean Asimetris

**Perutean asimetris** terjadi ketika paket penerusan (`A -> B`) mengambil satu jalur (misalnya, `ens19 -> fw -> ens20`) sementara paket kembali (`B -> A`) mengambil jalur yang berbeda (misalnya, `B` membalas langsung melalui `INT-MGMT` `ens18` atau gateway alternatif). Firewall stateful (`conntrack` / `nftables` di Milestone 09) **menghapus** paket pengembalian asimetris karena mereka tidak pernah melihat `SYN` di jalur tersebut, dan `rp_filter` (Reverse Path Filtering) menghapus paket yang tiba di antarmuka yang tidak diharapkan.

---

## D. Mekanisme Internal

### 1. Penerusan IP Kernel (`ip_forward`)

Secara default, Linux bertindak sebagai **host akhir**, bukan router: `/proc/sys/net/ipv4/ip_forward` adalah `0`. Ketika sebuah paket tiba yang `DstIP` tidak cocok dengan alamat antarmuka lokal mana pun, `ip_rcv_finish()` memeriksa `IN_DEV_FORWARD(in_dev)`:
- Jika `0`: Kernel segera menjatuhkan paket (`IpInAddrErrors` / silent drop).
- Jika `1`: Kernel memanggil `ip_forward()`, yang mana:
  1. Mengurangi IPv4 `TTL` sebesar `1`. Jika `TTL <= 1`, hapus paket dan kirim `ICMP Time Exceeded` (`Type 11, Code 0`) kembali ke `SrcIP`.
  2. Menghitung ulang checksum header IPv4 (sejak `TTL` berubah).
  3. Melewati `skb` melalui kait Netfilter `FORWARD` dan `POSTROUTING`.
  4. Menyelesaikan MAC hop berikutnya pada antarmuka egress melalui ARP dan mentransmisikan frame dengan **alamat MAC Src/Dst baru** (MAC egress `fw` -> MAC next-hop) sambil **mempertahankan `SrcIP` dan `DstIP`**.

### 2. Urutan Pencarian Kernel FIB (Pencocokan Awalan Terpanjang)

Ketika `ip_route_input_noref()` menanyakan Basis Informasi Penerusan (tabel `main`):
1. **Pertandingan Awalan Terpanjang (LPM)** menang pertama: `/32` > `/24` > `/16` > `/0` (`default`).
2. **Metrik (AD/biaya)** memutuskan hubungan antara awalan yang identik.
3. **Perutean Kebijakan (`ip rule`)** memilih tabel perutean mana (`local`, `main`, `default`, atau kustom) yang dicari.

---

## E. Arsitektur

```mermaid
flowchart LR
    subgraph INT["NET-INT (vmbr3: 10.0.1.0/24)"]
        MAIL["int-mail (10.0.1.10)"]
    end

    subgraph FW["fw.nusantara.id (VM 100 - Multi-Homed Router)"]
        E19["ens19 (vmbr3): 10.0.1.254/24"]
        KERN["Linux Kernel FIB + ip_forward=1"]
        E20["ens20 (vmbr4): 10.0.2.254/24"]
        E21["ens21 (vmbr2): 200.200.200.254/24"]
        E18["ens18 (vmbr1): 172.20.0.12/24 (INT-MGMT - Isolated)"]
        VPN["tun0 (M10): 10.0.10.0/24"]
        E19 --- KERN
        KERN --- E20
        KERN --- E21
        KERN -.- VPN
    end

    subgraph DMZ["NET-DMZ (vmbr4: 10.0.2.0/24)"]
        LB["web-lb (10.0.2.10)"]
        W1["web-01 (10.0.2.11)"]
        W2["web-02 (10.0.2.12)"]
    end

    subgraph WAN["NET-WAN (vmbr2: 200.200.200.0/24)"]
        CLI["client (200.200.200.100)"]
    end

    MAIL --- E19
    E20 --- LB
    E20 --- W1
    E20 --- W2
    E21 --- CLI
```


---

## F. Mekanisme Perutean dan Penerusan
Mengoperasikan router Linux multi-homed menuntut pemahaman bagaimana stack jaringan kernel menengahi lalu lintas transit melintasi antarmuka yang terisolasi:
- **Arsitektur Host Multi-Homed**: Sistem (seperti gateway `fw`) yang dikonfigurasi dengan beberapa antarmuka jaringan fisik atau virtual yang terhubung ke domain siaran dan subnet IP yang berbeda, bertindak sebagai choke point lalu lintas yang disengaja.
- **Penerusan Paket Kernel (`ip_forward`)**: Diatur oleh sysctl `net.ipv4.ip_forward`. Secara default, Linux beroperasi secara ketat sebagai end-host, menjatuhkan paket yang IP tujuannya tidak cocok dengan alamat antarmuka lokal; menyetel nilai boolean ini ke `1` memerintahkan lapisan IP kernel untuk meneruskan paket transit antar antarmuka.
- **Forwarding Information Base (`FIB`)**: Mesin pencarian perutean berkecepatan tinggi milik kernel Linux yang terstruktur sebagai level-compressed trie (`LC-trie`). Untuk setiap paket yang melintasi sistem, FIB mengeksekusi evaluasi Longest Prefix Match (`LPM`) untuk menentukan antarmuka keluar dan gateway lompatan berikutnya (next-hop).
- **Dinamika Perutean Asimetris**: Kondisi operasional di mana paket keluar klien melintasi satu jalur jaringan sementara paket kembali server melintasi antarmuka atau gateway yang sama sekali berbeda. Meskipun perutean IP mengizinkan ini, firewall stateful akan menjatuhkan paket kembali asimetris karena paket tersebut melewati tabel sesi conntrack.
- **Penyaringan Jalur Balik (`rp_filter`)**: Mekanisme keamanan kernel yang dikonfigurasi melalui `net.ipv4.conf.*.rp_filter`. Dalam mode ketat (`1`), kernel menjatuhkan paket masuk jika pencarian IP sumber paket dalam FIB menghasilkan antarmuka keluar yang berbeda dari antarmuka tempat paket tiba, memitigasi serangan pemalsuan IP (spoofing).
- **Entri Tabel Rute Statis**: Entri perutean deterministik yang diprogram secara manual melalui `ip route add <prefix> via <nexthop>`, menetapkan kebijakan penerusan lompatan demi lompatan yang dapat diprediksi tanpa overhead daemon protokol perutean dinamis.

---

## G. Anatomi Komando

Setiap perintah utama dalam pencapaian ini dianalisis di seluruh **10 Bagian Pedagogi Perintah (A–J)**.

### Perintah 1: `sysctl` (Kontrol Parameter Kernel Runtime & Persisten)

#### A. Masalah & Motivasi
Secara default, Linux membuang paket transit daripada meneruskannya antar antarmuka. Mengkompilasi ulang kernel atau melakukan boot ulang untuk beralih penerusan, Pemfilteran Jalur Terbalik (`rp_filter`), atau penanganan pengalihan ICMP tidak dapat diterima dalam produksi. `sysctl` menyediakan akses baca/tulis langsung ke merdu kernel yang diekspos melalui `procfs` (`/proc/sys/`) dan memuat konfigurasi drop-in yang persisten saat boot.

#### B. Identitas Perintah
- **Biner**: `/usr/sbin/sysctl` (bagian dari paket `procps` di Debian 12 dan RHEL 9).
- **Mekanisme**: Memetakan nama parameter bertitik (`net.ipv4.ip_forward`) langsung ke jalur file di bawah `/proc/sys/` (`/proc/sys/net/ipv4/ip_forward`), melakukan panggilan syscall `openat()` + `read()`/`write()`.
- **Hak Istimewa**: Membaca sebagian besar kunci tidak memiliki hak istimewa; `-w` dan `--system` memerlukan `root` (`sudo`).

#### C. Tata Bahasa Sintaks

```text
sysctl [OPTIONS] [KEY[=VALUE] ...]
sysctl -w KEY=VALUE
sysctl --system
```


#### D. Penjelasan Token demi Token

```bash
sudo sysctl -w net.ipv4.ip_forward=1 && sysctl -n net.ipv4.ip_forward
```


| Token / Karakter | Kategori | Arti & Efek Shell/Kernel |
| :--- | :--- | :--- |
| `sudo` | Pembungkus Hak Istimewa | Menaikkan EUID menjadi `0` (`root`) sehingga `/proc/sys/...` dapat dibuka `O_WRONLY`. |
| `sysctl` | Biner | Memanggil `/usr/sbin/sysctl`. |
| `-w` | Tulis Bendera | Menginstruksikan `sysctl` untuk menulis nilai baru ke kernel yang dapat disetel. |
| `net.ipv4.ip_forward=1` | Kunci=Nilai | Titik (`.`) diterjemahkan menjadi `/` di bawah `/proc/sys/` -> `/proc/sys/net/ipv4/ip_forward`. `=` menugaskan ASCII `"1\n"` dengan **tanpa spasi di sekitar `=`** (spasi akan membaginya menjadi token shell terpisah!). |
| `&&` | Operator Cangkang | Menjalankan verifikasi hanya baca jika penulisan keluar dari `0`. |
| `-n` | Bendera Numerik/Nilai | Hanya mencetak nilai (`1`) tanpa awalan `net.ipv4.ip_forward = `. |

#### E. Analisis Keputusan Rekayasa
- **Mengapa `sysctl -w` vs. `echo 1 > /proc/sys/net/ipv4/ip_forward`?**: `sysctl -w` memvalidasi keberadaan kunci dan bekerja dengan baik dengan `sudo` (sedangkan `sudo echo 1 > /proc/sys/...` gagal karena Bash membuka pengalihan `>` sebagai pengguna yang tidak memiliki hak istimewa *sebelum* `sudo` berjalan!).
- **Mengapa `--system` bukan `-p`?**: `sysctl -p` hanya memuat `/etc/sysctl.conf` (tidak digunakan lagi/kosong di Debian/RHEL modern); `sysctl --system` memproses semua file drop-in `/etc/sysctl.d/*.conf` dalam urutan yang sama persis seperti `systemd-sysctl.service` saat boot.

#### F. Semantik I/O
- **Stdout**: Gema `net.ipv4.ip_forward = 1` (atau `1` dengan `-n`).
- **Stderr**: `sysctl: cannot stat /proc/sys/...: No such file or directory` dengan kunci yang tidak diketahui, atau `Permission denied` tanpa `sudo`.
- **Efek Samping**: Segera membalik status penerusan kernel di RAM (`sysctl -w` **tidak** persisten saat reboot kecuali disimpan di `/etc/sysctl.d/`).
- **Kode Keluar**: `0` jika berhasil; `255` (atau `1`) pada kunci yang tidak diketahui atau `EACCES`.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
sudo sysctl -w net.ipv4.ip_forward=1
cat /proc/sys/net/ipv4/ip_forward
```

Diharapkan: `net.ipv4.ip_forward = 1` dan `1` di `/proc/sys/net/ipv4/ip_forward`.

#### H. Variasi & Contoh Kontra
- **Muat semua drop-in boot**: `sudo sysctl --system`
- **Contoh tandingan**: Penulisan `sudo sysctl -w net.ipv4.ip_forward = 1` (dengan spasi di sekitar `=`) gagal karena `sysctl` memperlakukan `=` dan `1` sebagai kunci terpisah yang tidak dikenal.

#### I. Verifikasi & Pemecahan Masalah
- Verifikasi pengaturan router yang efektif: `sysctl net.ipv4.ip_forward net.ipv4.conf.all.rp_filter`
- Jika pengaturan kembali setelah reboot: centang `systemctl status systemd-sysctl` dan pastikan file di `/etc/sysctl.d/` diakhiri dengan `.conf`.

#### J. Penemuan & Transfer
- `man sysctl`, `man sysctl.d`, `sysctl -a | grep ip_forward`

---

### Perintah 2: `ip route` (Kontrol Rute Statis Kernel FIB)

#### A. Masalah & Motivasi
Ketika host atau router perlu menjangkau subnet jarak jauh yang tidak terhubung langsung dan tidak tercakup oleh gateway default—atau ketika teknisi harus memverifikasi penimpaan awalan terpanjang—`ip route` akan segera menyisipkan, mengganti, atau menghapus entri di Basis Informasi Penerusan kernel (`FIB`).

#### B. Identitas Perintah
- **Biner**: `/usr/sbin/ip` (`iproute2`).
- **Mekanisme**: Mengirim pesan Netlink `RTM_NEWROUTE` / `RTM_DELROUTE` (`NETLINK_ROUTE`) untuk memperbarui tabel perutean `LC-trie` kernel.

#### C. Tata Bahasa Sintaks

```text
ip route { add | replace | del } <PREFIX> via <NEXTHOP_IP> [dev <IFACE>] [metric <N>]
```


#### D. Penjelasan Token demi Token

```bash
sudo ip route add 10.0.1.0/24 via 200.200.200.254 dev ens19
```


| Token / Karakter | Kategori | Arti & Efek Shell/Kernel |
| :--- | :--- | :--- |
| `sudo ip route add` | Perintah + Tindakan | Mengirim `RTM_NEWROUTE` untuk memasukkan rute ke tabel FIB `main`. |
| `10.0.1.0/24` | Awalan CIDR | Jaringan tujuan (`NET-INT`); `/` memisahkan IP jaringan dari panjang awalan. |
| `via 200.200.200.254` | Gerbang Hop Berikutnya | Alamat IPv4 antarmuka `NET-WAN` `fw.nusantara.id`. |
| `dev ens19` | Perangkat Keluar | Mengikat rute secara eksplisit ke `ens19` (`vmbr2` `NET-WAN`), mencegah resolusi yang tidak disengaja melalui `ens18` (`INT-MGMT`). |

#### E. Analisis Keputusan Rekayasa
- **Mengapa menentukan `dev ens19`?**: Pada host multi-home, pengikatan `dev` secara eksplisit memastikan kernel tidak pernah memilih antarmuka yang tidak diinginkan jika metrik perutean atau status ARP berubah.

#### F. Semantik I/O
- **Stdout**: Senyap pada kesuksesan `add`/`del`; `ip route show` mencetak tabel `main` lengkap.
- **Stderr**: `RTNETLINK answers: File exists` (jika rute sudah ada; gunakan `replace` untuk menimpa) atau `Nexthop has invalid gateway`.
- **Kode Keluar**: `0` jika berhasil; `2` pada kesalahan Netlink.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
ip route get 10.0.1.10
```

Diharapkan dari `client` (`200.200.200.100`): `10.0.1.10 via 200.200.200.254 dev ens19 src 200.200.200.100`.

#### H. Variasi & Contoh Kontra
- **Pembaruan idempoten**: `sudo ip route replace 10.0.1.0/24 via 200.200.200.254 dev ens19`
- **Kembalikan**: `sudo ip route del 10.0.1.0/24 via 200.200.200.254 dev ens19`
- **Contoh tandingan**: Menambahkan rute `via 10.0.1.254` dari host yang tidak memiliki antarmuka yang terhubung langsung di `10.0.1.0/24` gagal dengan `RTNETLINK answers: Network is unreachable`.

#### I. Verifikasi & Pemecahan Masalah
- Selalu uji dengan `ip route get <target_ip>` setelah mengubah rute.

#### J. Penemuan & Transfer
- `man ip-route`, `ip route help`

---

## H. Anatomi Konfigurasi

### 1. Antarmuka Router Multi-Rumah: `/etc/network/interfaces` di `fw.nusantara.id`

#### Anatomi Tingkat Karakter

```text
auto lo
iface lo inet loopback

auto ens18
iface ens18 inet static
    address 172.20.0.12/24
# INT-MGMT (vmbr1): No gateway (out-of-band management & TCP 9000 assessment only)

auto ens19
iface ens19 inet static
    address 10.0.1.254/24
# NET-INT Gateway (vmbr3: 10.0.1.0/24)

auto ens20
iface ens20 inet static
    address 10.0.2.254/24
# NET-DMZ Gateway (vmbr4: 10.0.2.0/24)

auto ens21
iface ens21 inet static
    address 200.200.200.254/24
# NET-WAN Interface (vmbr2: 200.200.200.0/24)
```


- **Aturan Leksikal**: `#` memulai komentar; Lekukan 4 spasi mengikat `address` ke bait `iface`-nya; `/` memisahkan alamat IPv4 dari awalan CIDR `/24`.
- **Aturan Semantik**: `fw.nusantara.id` berada langsung di ketiga subnet bidang data (`10.0.1.0/24`, `10.0.2.0/24`, `200.200.200.0/24`), sehingga rute kernel yang terhubung diinstal secara otomatis tanpa memerlukan baris `gateway` di `ens18`–`ens21`.

### 2. Parameter Perutean Kernel Persisten: `/etc/sysctl.d/99-lks-router.conf`

#### Anatomi Tingkat Karakter

```ini
# Enable IPv4 forwarding across NET-INT, NET-DMZ, and NET-WAN
net.ipv4.ip_forward = 1

# Strict Reverse Path Filtering (1 = strict, 2 = loose)
net.ipv4.conf.all.rp_filter = 1
net.ipv4.conf.default.rp_filter = 1

# Disable ICMP redirects (routers should not accept/send redirects)
net.ipv4.conf.all.accept_redirects = 0
net.ipv4.conf.all.send_redirects = 0
```


| Karakter / Token | Peran Leksikal | Aturan & Jebakan yang Tepat |
| :--- | :--- | :--- |
| `#` atau `;` | Komentar | Komentar baris (hanya di awal baris). |
| `.` | Pemisah Jalur Sysctl | Memetakan langsung ke `/` di bawah `/proc/sys/` (`net.ipv4.ip_forward` -> `/proc/sys/net/ipv4/ip_forward`). |
| `=` | Tugas | Berbeda dengan `sysctl -w` di CLI, spasi di sekitar `=` (` = `) **diizinkan** di file `.conf`. |
| `99-` (nama file) | Urutkan Awalan | File di `/etc/sysctl.d/` dibaca dalam urutan leksikografis ASCII; `99-` memastikan kebijakan router kami mengesampingkan default vendor (`10-*`, `50-*`). |

#### Anatomi Tingkat Semantik
- **Parser Lifecycle**: `systemd-sysctl.service` berjalan lebih awal saat boot, memindai `/usr/lib/sysctl.d/*.conf`, `/run/sysctl.d/*.conf`, dan `/etc/sysctl.d/*.conf` (file selanjutnya menggantikan file sebelumnya untuk kunci yang sama—**kemenangan pertandingan terakhir**).
- **Trade-off (`rp_filter=1` vs `rp_filter=2`)**: Mode ketat (`1`) menghapus paket apa pun yang IP sumbernya tidak dapat dijangkau kembali ke antarmuka masuk yang sebenarnya—ideal untuk topologi jalur tunggal kami (`INT`/`DMZ`/`WAN`). Mode longgar (`2`) hanya diperlukan dalam topologi BGP multi-ISP asimetris.
- **Keamanan**: Menonaktifkan `accept_redirects` dan `send_redirects` mencegah penyerang di `NET-DMZ` atau `NET-WAN` memasukkan rute Pengalihan ICMP berbahaya ke FIB `fw`.

##### Bedah Rekayasa Parameter demi Parameter (`99-lks-router.conf`)

1. **`net.ipv4.ip_forward = 1`**
   - **Apa yang dikontrol:** Memerintahkan kernel Linux untuk bertindak sebagai router (Forwarding Information Base / FIB router).
   - **Mekanisme kernel:** Jika bernilai `0`, ketika kernel menerima paket IPv4 yang alamat IP tujuannya bukan milik interface lokal mana pun di mesin ini, kernel langsung membuang paket tersebut (`PREROUTING` $\to$ drop). Jika bernilai `1`, kernel memeriksa tabel routingnya dan meneruskan paket keluar interface yang tepat melalui hook netfilter `FORWARD`.
   - **Mengapa ini wajib:** Di `fw.nusantara.id`, satu baris ini menentukan perbedaan antara firewall mati dan router yang berfungsi. Tanpanya, tidak ada satu pun paket yang dapat melintas dari `10.0.1.0/24` ke `10.0.2.0/24` atau `200.200.200.0/24`.

2. **`net.ipv4.conf.all.rp_filter = 1` dan `default.rp_filter = 1`**
   - **Apa yang dikontrol:** Reverse Path Forwarding ketat (RFC 3704).
   - **Mekanisme kernel:** Saat paket tiba di sebuah antarmuka (misalnya `ens19` di INT), kernel melakukan pencarian rute balik untuk *IP sumber* paket tersebut. Jika rute terbaik kembali ke IP sumber itu TIDAK keluar lewat interface `ens19` yang sama, paket tersebut langsung dibuang sebagai paket IP spoofing palsu.
   - **Mengapa mode ketat (`1`):** Pada topologi 6-VM kita, semua jalur subnet bersifat simetris. Mode ketat memastikan paket jahat yang mengaku berasal dari server internal `10.0.1.10` tetapi masuk lewat WAN `ens21` langsung dibunuh di tingkat kernel sebelum mencapai server mana pun.

3. **`net.ipv4.conf.all.accept_redirects = 0` dan `send_redirects = 0`**
   - **Apa yang dikontrol:** Pesan ICMP Redirect (RFC 792).
   - **Risiko keamanan:** Penyerang di jaringan lokal dapat mengirim frame ICMP Redirect palsu yang memberi tahu router atau host bahwa IP tertentu harus dilewatkan melalui mesin penyerang, menjalankan serangan pembajakan Man-In-The-Middle (MITM). Mematikan redirect mencegah modifikasi tabel routing ilegal secara dinamis.

---

#### Variasi Bermakna & Pemecahan Masalah

- **Pengujian sementara:** Jalankan `sudo sysctl -w net.ipv4.ip_forward=1` untuk menguji forwarding di memori tanpa reboot.
- **Reload seketika:** Terapkan berkas konfigurasi dengan `sudo sysctl -p /etc/sysctl.d/99-lks-router.conf`.

| Cuplikan Konfigurasi Rusak | Jenis Kegagalan Persis | Gejala Diagnostik / Pesan Galat yang Teramati | Akar Masalah & Perbaikan Tepat |
| :--- | :--- | :--- | :--- |
| `net.ipv4.ip_forward = 0` | Black Hole Routing | Host dapat melakukan ping ke `10.0.1.254`, tetapi tidak bisa ping ke `10.0.2.10` atau WAN. | Forwarding paket dinonaktifkan. Solusi: Ubah ke `1` di `99-lks-router.conf` dan jalankan `sysctl -p`. |
| `rp_filter = 1` pada topologi asimetris | Paket Balasan Sah Dibuang | Paket sampai di tujuan tetapi balasan hilang (`martian source` dicatat di `dmesg`). | Pemeriksaan reverse path gagal. Solusi: Gunakan mode longgar (`rp_filter = 2`) hanya jika ada jalur asimetris sah. |

### 3. Rute Kembali di `client.nusantara.id` (`vmbr2` `NET-WAN`)

Karena `client` (`200.200.200.100/24` di `ens19` -> `vmbr2`) memiliki `gateway 200.200.200.254`, maka secara otomatis merutekan `10.0.1.0/24` (`NET-INT`) dan `10.0.2.0/24` (`NET-DMZ`) melalui `fw` (`200.200.200.254`):

```text
auto ens19
iface ens19 inet static
    address 200.200.200.100/24
    gateway 200.200.200.254
```


---

## I. Implementasi Terpandu

### Pelajaran 1: Konfigurasikan Antarmuka & Penerusan `fw.nusantara.id`

1. **Memahami**: `fw` harus duduk di `vmbr1` (`INT-MGMT`), `vmbr3` (`NET-INT`), `vmbr4` (`NET-DMZ`), dan `vmbr2` (`NET-WAN`) dengan `ip_forward=1`.
2. **Implementasikan**: Edit `/etc/network/interfaces` di `fw` (Bagian H.1), buat `/etc/sysctl.d/99-lks-router.conf` (Bagian H.2), dan terapkan:
   ```bash
   sudo ifup ens19 ens20 ens21
   sudo sysctl --system
   ```
3. **Verifikasi**:
   ```bash
   ip -br -4 addr show
   sysctl -n net.ipv4.ip_forward
   ```

### Pelajaran 2: Menguji Perutean End-to-End di `NET-INT`, `NET-DMZ`, dan `NET-WAN`

1. **Amati & Verifikasi** dari `int-mail` (`10.0.1.10`):
   ```bash
   traceroute -n -I 10.0.2.10       # NET-INT -> fw -> NET-DMZ (web-lb, 2 hop)
   traceroute -n -I 200.200.200.100 # NET-INT -> fw -> NET-WAN (klien, 2 hop)
   ```
2. **Periksa Penulisan Ulang Paket**: Menangkap secara bersamaan di `fw` `ens19` dan `ens20` (`sudo tcpdump -i any -nn -e icmp`) sambil melakukan ping ke `10.0.2.10` dari `10.0.1.10`. Amati penurunan `TTL` dari `64` ke `63`, alamat MAC berubah di `fw`, dan `SrcIP=10.0.1.10` / `DstIP=10.0.2.10` tetap tidak berubah.

---

## J. Verifikasi

Jalankan dari `int-mail.nusantara.id` (`10.0.1.10`):

```bash
ping -c 2 10.0.1.254       # NET-INT gateway (fw)
ping -c 2 10.0.2.10        # NET-DMZ host (web-lb) across fw
ping -c 2 200.200.200.100  # NET-WAN host (client) across fw
traceroute -n -I 200.200.200.100
```

**Diharapkan**: Semua ping berhasil; `traceroute` menunjukkan Hop 1 = `10.0.1.254`, Hop 2 = `200.200.200.100` (dan **tidak pernah** `172.20.0.x`!).

---

## K. Injeksi Kegagalan

1. **Kesalahan 1 (Penerusan Dinonaktifkan)**: Pada `fw`, jalankan `sudo sysctl -w net.ipv4.ip_forward=0`. Perhatikan bahwa `int-mail` masih dapat melakukan ping ke `10.0.1.254` (antarmuka lokal `fw`), tetapi melakukan ping ke `10.0.2.10` (`web-lb`) dan `200.200.200.100` (`client`) diam-diam gagal.
2. **Kesalahan 2 (Jalur Kembali Asimetris / Gerbang Hilang)**: Pada `client`, hapus rute default (`sudo ip route del default`). Jalankan `sudo tcpdump -i ens21 -nn icmp` di `fw` dan `sudo tcpdump -i ens19 -nn icmp` di `client` sementara `int-mail` melakukan ping ke `client`. Amati Permintaan Gema tiba di `client`, tetapi Balasan Gema tidak pernah kembali melalui `200.200.200.254`.

---

## L. Pemecahan Masalah

1. **Tentukan gejala**: Lalu lintas antar zona (`NET-INT -> NET-DMZ` atau `NET-INT -> NET-WAN`) gagal saat ping intra-zona berfungsi.
2. **Verifikasi `ip_forward`**: `cat /proc/sys/net/ipv4/ip_forward` di `fw` (harus `1`).
3. **Periksa tabel perutean `fw`**: `ip route show` (apakah `10.0.1.0/24`, `10.0.2.0/24`, `200.200.200.0/24` terhubung pada `ens19`, `ens20`, `ens21`?).
4. **Periksa gateway default klien**: `ip route get <remote_ip>` di `int-mail`/`web-lb` (harus menampilkan `via 10.0.1.254 dev ens19` atau `via 10.0.2.254 dev ens19`, BUKAN `ens18`).
5. **Periksa rute pulang**: `ip route get <client_ip>` di tujuan (`client` atau `web-lb`).
6. **Trace hop-by-hop**: `traceroute -n -I <dst_ip>` (mengidentifikasi hop yang tepat di mana paket berhenti).
7. **Antarmuka ganda `tcpdump` pada `fw`**: `sudo tcpdump -i any -nn 'icmp and host <dst_ip>'` (menunjukkan apakah paket masuk ke `ens19` dan keluar dari `ens20`).
8. **Periksa tetesan `rp_filter`**: `nstat -az TcpExt* IpExt*` atau `sysctl -a | grep rp_filter`.
9. **Periksa kebocoran `INT-MGMT`**: Pastikan `172.20.0.0/24` tidak memiliki baris `gateway` di VM mana pun.
10. **Remediasi & verifikasi**: Perbaiki rute/sysctl, jalankan kembali `traceroute` dan `ping`, lalu ambil snapshot `m03-routing-verified` di seluruh 6 VM.

---

## M. Periksa Pengetahuan

1. **Level 1**: Parameter kernel manakah yang mengaktifkan perutean Lapisan 3 antar antarmuka di Linux?
   - *Jawab*: `net.ipv4.ip_forward = 1` (`/proc/sys/net/ipv4/ip_forward`).
2. **Level 2**: Saat `fw.nusantara.id` meneruskan paket dari `int-mail` (`10.0.1.10`) ke `web-lb` (`10.0.2.10`), kolom header mana yang berubah dan mana yang tetap sama?
   - *Jawab*: MAC Sumber/Tujuan ditulis ulang menjadi `fw` `ens20` -> `web-lb` `ens19`, IPv4 `TTL` dikurangi 1, dan Checksum Header IPv4 dihitung ulang. `SrcIP` dan `DstIP` tetap sama (tanpa NAT).
3. **Level 3**: Mengapa `ens18` (`vmbr1` `INT-MGMT` `172.20.0.0/24`) tidak memiliki direktif `gateway` di `/etc/network/interfaces`?
   - *Jawaban*: Gateway default di `ens18` akan bertentangan dengan gateway default bidang data di `ens19`, menyebabkan lalu lintas bidang data bocor ke jaringan manajemen/penilaian dan menyebabkan perutean asimetris.
4. **Level 4**: Paket tiba di `fw` `ens19` (`NET-INT`) dengan `SrcIP=10.0.2.10` (IP `NET-DMZ`). Dengan `rp_filter=1`, apa yang dilakukan kernel Linux dan mengapa?
   - *Jawaban*: Segera membuangnya sebagai paket palsu/asimetris, karena pencarian rute jalur balik kernel untuk `10.0.2.10` menunjuk ke `ens20` (`NET-DMZ`), bukan `ens19` (`NET-INT`).
5. **Level 5**: Mengapa `int-mail` (`10.0.1.10`) gagal menerima balasan dari `client` (`200.200.200.100`) jika `client` tidak memiliki rute ke `10.0.1.0/24`, padahal `fw` dapat mencapai `client`?
   - *Jawab*: Perutean **tanpa kewarganegaraan dan terarah**. `fw` mengetahui cara mencapai `200.200.200.100`, dan `client` menerima `SrcIP=10.0.1.10`, tetapi tanpa NAT atau rute kembali (`default` atau `10.0.1.0/24 via 200.200.200.254`), `client` tidak memiliki rute kembali ke `10.0.1.10`.

---

## N. Tantangan Praktis

1. Untuk sementara memasukkan rute `/25` yang lebih spesifik pada `fw` atau `client` untuk mendemonstrasikan **pencocokan awalan terpanjang** yang menggantikan rute `/24`, verifikasi dengan `ip route get`, lalu hapus.
2. Ambil koneksi TCP `NET-INT -> fw -> NET-DMZ` penuh (`nc -l -p 8080` di `web-01` `10.0.2.11`, `nc 10.0.2.11 8080` dari `int-mail` `10.0.1.10`) menggunakan `sudo tcpdump -i any -nn -e 'port 8080'` di `fw`, dan beri anotasi pada jabat tangan 3 arah (`SYN`, `SYN-ACK`, `ACK`) yang menunjukkan frame masuk (`ens19`) dan keluar (`ens20`).

---

## O. Kriteria Penerimaan

- [ ] `fw.nusantara.id` memiliki `net.ipv4.ip_forward = 1` yang bertahan di `/etc/sysctl.d/99-lks-router.conf`.
- [ ] `int-mail` (`NET-INT` `10.0.1.10`) bisa `ping` dan `traceroute` ke `web-lb`/`web-01`/`web-02` (`NET-DMZ` `10.0.2.10`–`.12`) dan `client` (`NET-WAN` `200.200.200.100`) hingga `fw.nusantara.id` (`10.0.1.254`).
- [ ] Nol paket bidang data melintasi `vmbr1` (`INT-MGMT`: `172.20.0.0/24`).
- [ ] Keenam VM memiliki snapshot `m03-routing-verified` Proxmox yang terverifikasi.

---

## P. Bacaan Lebih Lanjut

- Dokumentasi Kernel Linux — *Sistem IP* (`Documentation/networking/ip-sysctl.rst`): `https://docs.kernel.org/networking/ip-sysctl.html`
- RFC 1812 — *Persyaratan untuk Router IP Versi 4*
- Halaman Linux `man`: `sysctl(8)`, `sysctl.conf(5)`, `ip-route(8)`, `ip-rule(8)`
