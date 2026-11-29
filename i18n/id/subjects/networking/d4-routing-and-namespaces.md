---
i18n:
  source: subjects/networking/d4-routing-and-namespaces.md
  source_hash: 1534d20fe83e
  status: translated
---

# D4: Subsistem Perutean Linux, Perutean Kebijakan, dan Ruang Nama Jaringan

**Domain:** D — Rekayasa Jaringan  
**Modul:** D4  
**Status:** Selesai  
**Prasyarat:** D1 (Ethernet), D2 (Pengalamatan IP & Subnetting), D3 (Transportasi & Analisis)  

---

## 1. Pendahuluan dan Definisi Masalah

Sebuah host dengan beberapa antarmuka jaringan—atau router Linux yang meneruskan lalu lintas antar subnet—harus memutuskan *yang mana* antarmuka keluar dan *yang mana* alamat IP/MAC hop berikutnya yang harus menerima setiap paket keluar atau diteruskan. Selain itu, host multi-penyewa, container, dan gateway VPN modern memerlukan **tumpukan jaringan terisolasi** pada satu kernel.

### Model Mental: Kantor Penyortiran Pos vs. Aturan VIP
- **tabel perutean (FIB)** seperti rak penyortiran pos yang diatur berdasarkan kekhususan kode pos: jika Anda memiliki nampan untuk `10.1.2.130/32` (gedung tertentu), nampan untuk `10.1.2.128/25` (blok), nampan untuk `10.1.2.0/24` (lingkungan), dan nampan untuk `0.0.0.0/0` (yang lainnya), Anda *selalu* meletakkan surat itu di **tempat yang paling cocok dan spesifik** (**Pertandingan Awalan Terpanjang**).
- **Perutean Berbasis Kebijakan (RPDB / `ip rule`)** adalah resepsionis *sebelum* rak penyortiran: *"Jika surat berasal dari VIP Sender A (`from 198.51.100.10`), abaikan rak utama dan gunakan Rak 100 (ISP 2)!"*
- **Network Namespaces (`ip netns`)** memberi setiap penyewa seluruh kantor pos pribadi—antarmukanya sendiri, rak penyortiran, tabel ARP, dan firewall—hanya berbagi kernel Linux yang mendasarinya.

### Masalah Terpecahkan
1. **Penerusan Pencocokan Awalan Terpanjang (LPM):** Ketika beberapa rute cocok dengan IP tujuan, Basis Informasi Penerusan (FIB) harus secara deterministik memilih awalan paling spesifik dalam $O(\log N)$ atau waktu yang lebih baik.
2. **Perutean Multi-Homing & Berbasis Kebijakan (PBR):** Perutean standar khusus tujuan gagal ketika host ISP ganda harus merutekan lalu lintas berdasarkan *IP sumber*, *antarmuka ingress*, atau *tanda firewall (`fwmark`)*. Beberapa tabel perutean + `ip rule` menyelesaikan masalah ini.
3. **Visibilitas Jalur (`traceroute`):** Operator memerlukan mekanisme untuk menemukan setiap lompatan L3 di sepanjang jalur end-to-end dan mengisolasi tempat terjadinya latensi atau penurunan.
4. **Virtualisasi Tumpukan Jaringan (`ip netns` & `veth`):** Namespace jaringan Linux mengisolasi antarmuka, tabel perutean, cache tetangga, soket, dan aturan firewall per grup proses—membentuk fondasi kernel untuk Docker, Kubernetes, dan lab jaringan ringan.

---

## 2. Sejarah dan Terminologi

### Evolusi
- **1995 (RFC 1812):** Persyaratan router IPv4 yang diformalkan, penerusan LPM, dan penanganan TTL.
- **Linux 2.2–2.6 (`iproute2`):** Alexei Kuznetsov mengganti alat `route` lama dan antarmuka `ioctl` tabel tunggal dengan **Netlink** dan **Perutean Kebijakan** (`CONFIG_IP_MULTIPLE_TABLES`), memperkenalkan `ip route` dan `ip rule`.
- **Linux 2.6.20+ (`fib_trie`):** Mengganti cache perutean berbasis hash (dihapus sepenuhnya di Linux 3.6 karena DoS yang membanjiri hash) dengan **LC-Trie (Level-Compressed Trie)** untuk pencarian LPM yang cepat dan dapat diprediksi.
- **Linux 2.6.24 (`CLONE_NEWNET`):** Memperkenalkan **Network Namespaces**, mengaktifkan jaringan container dan `ip netns`.

### Mekanisme Perutean dan Isolasi Namespace

Daripada menghafal akronim yang terisolasi, selidikilah bagaimana kernel Linux merutekan lalu lintas transit dan mengisolasi tumpukan jaringan:
- **Mesin Keputusan Penerusan (`FIB` & `LPM`)**: Kernel mengatur rute IP di dalam Forwarding Information Base (`FIB`) menggunakan Level-Compressed Trie (`fib_trie`). Saat meneruskan paket, kernel menerapkan Longest-Prefix Match (`LPM`), di mana rute host `/32` yang spesifik mengalahkan rute subnet `/24`, yang pada gilirannya mengalahkan gateway default `/0`.
- **Pemecah Ikatan Rute (`Metric`)**: Ketika beberapa rute menawarkan panjang awalan yang identik ke tujuan yang sama, kernel memilih rute dengan metrik administratif numerik terendah.
- **Perutean Berbasis Kebijakan (`PBR` & `RPDB`)**: Linux tidak memaksa semua lalu lintas melalui satu tabel perutean monolitik. Routing Policy Database (`RPDB`) mengevaluasi aturan dari atas ke bawah berdasarkan nomor prioritas (`ip rule`), mengirimkan paket ke tabel perutean kustom berdasarkan IP sumber, antarmuka masuk, atau tanda firewall (`fwmark`).
- **Pertahanan Anti-Spoofing Masuk (`rp_filter`)**: RFC 3704 Reverse Path Filtering memvalidasi apakah paket yang tiba pada suatu antarmuka cocok dengan rute yang akan digunakan kernel untuk mengirim balasan kembali. Menyetel `rp_filter=1` menerapkan pemeriksaan jalur balik yang ketat, sedangkan `rp_filter=2` memungkinkan pemeriksaan longgar untuk topologi perutean asimetris.
- **Virtualisasi Jaringan (`netns`)**: Menggunakan `CLONE_NEWNET`, kernel Linux dapat membuat instance namespace jaringan terisolasi (`netns`). Setiap namespace memiliki antarmuka loopback privat, tabel perutean, aturan firewall, dan tabel soketnya sendiri.
- **Pengkabelan Antar-Namespace (`veth`)**: Pasangan Virtual Ethernet (`veth`) bertindak sebagai kabel patch perangkat lunak dua arah. Paket yang dikirimkan ke satu ujung akan muncul seketika di ujung pasangannya di namespace lain atau jembatan perangkat lunak.

---

## 3. Dasar-dasar

### Pertandingan Awalan Terpanjang (LPM) & Pemecahan Seri dalam Satu Meja

**Contoh yang Berhasil:** Misalkan tabel perutean berisi empat rute, dan sebuah paket tiba dengan tujuan `10.1.2.150`:
1. `0.0.0.0/0 via 192.0.2.1` (cocok dengan 0 bit)
2. `10.1.2.0/24 via 10.0.0.1` (cocok dengan 24 bit)
3. `10.1.2.128/25 via 10.0.0.2` (cocok dengan 25 bit: `10.1.2.128–255`)
4. `10.1.2.150/32 via 10.0.0.3` (cocok dengan semua 32 bit)

**Perintah Keputusan Kernel:**
1. **Panjang Awalan Terpanjang (`/N`):** `/32` menang! Meskipun `0.0.0.0/0` memiliki `metric 10` dan `10.1.2.128/25` memiliki `metric 500`, **panjang awalan SELALU mengalahkan metrik**.
2. **Metrik Terendah (`metric`):** Hanya jika dua rute memiliki awalan `/N` yang *sama persis* (misalnya, dua rute `default`, `metric 100` vs `metric 200`), metrik yang lebih rendah akan menang.
3. **ECMP (Equal-Cost Multi-Path):** Beberapa `nexthop` dengan awalan dan aliran hash metrik yang sama di seluruh link (`L3` atau `L4` 5-tupel melalui `net.ipv4.fib_multipath_hash_policy`).

### Tabel Perutean Linux Default (`/etc/iproute2/rt_tables`)
| ID Tabel | Nama | Tujuan |
| :--- | :--- | :--- |
| `255` | `local` | Dikelola kernel: IP antarmuka lokal (`local`), alamat siaran, loopback |
| `254` | `main` | Tabel perutean standar (subnet terhubung, rute statis, gateway `default`) |
| `253` | `default` | Kosong secara default; tabel cadangan |
| `0` | `unspec` | Wildcard mewakili semua tabel |

### Jenis Antarmuka Virtual Linux
- **`veth`:** Selalu dibuat berpasangan (`veth0 <-> veth1`). Sebuah paket yang dikirimkan ke satu ujung segera muncul sebagai paket yang diterima di ujung lainnya.
- **`dummy`:** Antarmuka virtual yang selalu aktif (seperti loopback) yang digunakan untuk ID router Anycast VIP atau BGP tanpa mengikat NIC fisik.
- **`tun` / `tap`:** Perangkat karakter ruang pengguna-ke-kernel (`/dev/net/tun`). `TUN` membawa paket IP L3 (rute WireGuard/OpenVPN); `TAP` membawa frame Ethernet L2.
- **`macvlan` / `ipvlan`:** Melampirkan beberapa sub-antarmuka virtual dengan MAC berbeda (`macvlan`) atau MAC bersama (`ipvlan`) ke satu NIC fisik.

---

## 4. Arsitektur

### Alur Perutean & Pencarian Kebijakan Linux

```mermaid
flowchart LR
    Pkt["Packet (Dst IP, Src IP, iif, fwmark)"] --> RPDB["RPDB (ip rule priority 0..32767)"]
    RPDB -->|"Rule 0: from all lookup local"| T255["Table 255 (local)"]
    T255 -->|Match?| Local["Local Delivery (INPUT)"]
    T255 -->|No Match| R32766["Rule 32766: lookup main (or custom PBR table 100)"]
    R32766 --> FIB["FIB LC-Trie LPM Lookup"]
    FIB -->|No Route| Unreach["ICMP Net/Host Unreachable"]
    FIB -->|Match| Fwd{"Forwarding? (ip_forward=1)"}
    Fwd -->|Yes| Out["OUTPUT / POSTROUTING -> Neighbour/ARP -> TX"]
```


### Ruang Nama Jaringan & Topologi `veth`
Setiap `ip netns` memiliki `/proc/net` sendiri, tabel routing, `ip neigh`, soket `ss`, dan hook `nftables`, sekaligus berbagi biner kernel Linux yang sama.

---

## 5. Mekanisme Internal

### Penerusan Paket & `rp_filter`
1. **Mengaktifkan Penerusan:** Secara default, Linux bertindak sebagai host dan **melepaskan** paket yang tidak ditujukan untuk IP lokal. Mengaktifkan `net.ipv4.ip_forward = 1` (atau `net.ipv6.conf.all.forwarding = 1`) memungkinkan kernel meneruskan paket dari `PREROUTING` $\to$ `FORWARD` $\to$ `POSTROUTING`.
   - *Efek Samping IPv6 Penting:* Pengaturan `net.ipv6.conf.<if>.forwarding = 1` secara otomatis menonaktifkan penerimaan Iklan Router SLAAC (`accept_ra=1` berhenti bekerja) kecuali `accept_ra = 2` diatur secara eksplisit!
2. **Pemfilteran Jalur Terbalik (`net.ipv4.conf.*.rp_filter`):**
   - `1` (**Mode Ketat**, default di banyak distro): Ketika sebuah paket tiba di `eth0` dari `Src IP`, kernel melakukan pencarian FIB terbalik untuk `Src IP`. Jika rute terbaik kembali ke `Src IP` *tidak* keluar dari `eth0`, paket tersebut **diam-diam dijatuhkan**! **Mode Kegagalan:** Ini merusak **perutean asimetris** dan PBR multi-home!
   - `2` (**Loose Mode**): Menerima paket selama `Src IP` dapat dijangkau melalui antarmuka *apa pun* pada router (gunakan `2` pada router multi-homed).
   - `0` (**Dinonaktifkan**): Tidak ada validasi sumber.
   - **Perangkap Prioritas:** Linux mengevaluasi `max(conf.all.rp_filter, conf.<iface>.rp_filter)`. Menyetel `conf.eth0.rp_filter = 0` *tidak menghasilkan apa-apa* jika `conf.all.rp_filter = 1`!

---

## 6. Ketergantungan

| Ketergantungan | Komponen | Mengapa Diperlukan |
| :--- | :--- | :--- |
| **Konfigurasi Kernel** | `CONFIG_IP_MULTIPLE_TABLES`, `CONFIG_NET_NS`, `CONFIG_VETH` | Perutean kebijakan (`ip rule`), namespace jaringan, pasangan `veth` |
| **Alat Ruang Pengguna** | `iproute2` (`ip`), `traceroute`, `mtr` | Manajemen Netlink FIB/RPDB/netns dan penyelidikan hop-by-hop |
| **Pemasangan Runtime** | `/run/netns/` (deskriptor ns yang dipasang di bind) | Bertahan seumur hidup `ip netns` bahkan ketika tidak ada proses di dalamnya |
| **Kemampuan** | `CAP_NET_ADMIN`, `CAP_SYS_ADMIN` (untuk `setns()`) | Memodifikasi rute, aturan, dan berpindah namespace jaringan |

---

## 7. Antarmuka Baris Perintah

### Referensi Cepat (Ringkasan 13 Dimensi)

#### Alat 1: `ip route`, `ip rule`, `ip netns` (`iproute2`)
1. **Identitas biner:** `/usr/sbin/ip`, paket `iproute2`.
2. **Tujuan:** Mengelola FIB kernel (`ip route`), RPDB (`ip rule`), dan namespace jaringan (`ip netns`).
3. **Sintaks:** `ip [-4|-6|-n NS] { route | rule | netns } COMMAND`.
4. **Opsi:** `ip route get` (mensimulasikan pencarian), `ip route replace` (idempoten), `table all`, `-n <ns>`.
5. **Masukan:** argumen CLI; `/etc/iproute2/rt_tables`.
6. **Output:** Merutekan entri, prioritas aturan, atau nama namespace ke `stdout`.
7. **Efek samping:** Memutasi FIB/RPDB kernel; `ip netns add` mengikat-mount `/run/netns/<name>`.
8. **Izin:** `show`/`get` tidak memiliki hak istimewa; `add`/`del`/`replace`/`netns exec` memerlukan `CAP_NET_ADMIN`.
9. **Kode keluar:** `0` sukses; Sintaks `1`; Kesalahan Netlink `2`.
10. **Verifikasi:** `ip route get <target>`, `ip rule show`, `ip netns identify <pid>`.
11. **Diagnosis kesalahan:** `Nexthop has invalid gateway` (gateway tidak dapat dijangkau melalui subnet yang terhubung).
12. **Penemuan:** `man 8 ip-route`, `man 8 ip-rule`, `man 8 ip-netns`.
13. **Catatan Distro:** `iproute2` yang lebih baru menempatkan default di `/usr/share/iproute2/rt_tables` dengan penggantian `/etc/iproute2/rt_tables`.

#### Alat 2: `traceroute`
1. **Identitas biner:** `/usr/bin/traceroute`, paket `traceroute`.
2. **Tujuan:** Menemukan lompatan L3 dengan menambahkan `TTL` (`1, 2, 3...`) dan mendengarkan `ICMP Time Exceeded (Type 11)`.
3. **Sintaks:** `traceroute [-4|-6] [-n] [-I|-T|-U] [-p port] [-m max_ttl] host`.
4. **Opsi:** `-n` (numerik), `-I` (ICMP), `-T` (TCP SYN `-p 443`), `-m N` (hop maks).
5. **Input:** IP target/nama host dan tanda pemeriksaan.
6. **Output:** IP per hop dan 3 pengukuran RTT (`* * *` = tidak ada balasan ICMP).
7. **Efek samping:** Mengirim paket probing (`-T` mengirimkan `SYN` setengah terbuka).
8. **Izin:** UDP default tidak memiliki hak istimewa; `-I` dan `-T` memerlukan `CAP_NET_RAW`.
9. **Kode keluar:** penyelesaian `0`; bukan nol pada kesalahan.
10. **Verifikasi:** Hop terakhir cocok dengan IP tujuan.
11. **Diagnosis kesalahan:** `!H`/`!N`/`!X` (Host/Net/Admin tidak dapat dijangkau). Single-hop `* * *` yang diikuti dengan hop normal merupakan deprioritisasi ICMP, bukan loss.
12. **Penemuan:** `traceroute --help`, `man 8 traceroute`.
13. **Catatan Distro:** `mtr -rn <host>` menggabungkan `ping` + `traceroute` secara terus menerus.

---

### Pedagogi Perintah 10 Bagian Lengkap: `ip route`

#### A. Masalah & Motivasi
Server multi-homed atau router Linux memerlukan kontrol deterministik atas gateway next-hop, penyeimbangan beban ECMP, dan inspeksi rute. Yang terpenting, saat men-debug perutean asimetris atau kebijakan, membaca `ip route show` saja rawan kesalahan karena Anda harus menggabungkan tabel `ip rule` + LPM + `local` secara mental. `ip route get` memecahkan masalah ini dengan meminta kernel untuk mengeksekusi pencarian FIB+RPDB *tepat* untuk paket hipotetis.

#### B. Identitas Perintah
- **Biner:** `/usr/sbin/ip`
- **Paket:** `iproute2` (Debian/Ubuntu), `iproute` (RHEL)
- **Subsistem:** `RTNETLINK` (`RTM_NEWROUTE`, `RTM_DELROUTE`, `RTM_GETROUTE`)

#### C. Tata Bahasa Sintaksis

```text
ip [ -4 | -6 | -n NS ] route { show [ table ID ] | get DST [ from SRC ] [ iif IFACE ] | add | replace | del } PREFIX [ via GW ] [ dev IFACE ] [ metric N ] [ table ID ]
```


#### D. Penjelasan Token demi Token dari Perintah Nyata
Perintah:

```bash
ip route get 8.8.8.8 from 198.51.100.10 iif enp2s0
```

- `ip route get`: Menanyakan keputusan perutean aktual kernel tanpa mengirimkan paket apa pun.
- `8.8.8.8`: IP tujuan hipotetis.
- `from 198.51.100.10`: Menyediakan IP sumber sehingga kebijakan `ip rule from ...` dievaluasi secara akurat.
- `iif enp2s0`: Mensimulasikan paket *tiba* di `enp2s0` (pengujian penerusan + aturan `iif`).
- **Output:** Mengembalikan `via`, `dev`, `src`, `table`, dan `uid` yang akan digunakan kernel.

#### E. Analisis Keputusan Rekayasa
- **Gunakan `ip route replace` alih-alih `ip route add` dalam otomatisasi:** `ip route add` gagal dengan `RTNETLINK answers: File exists` jika awalan sudah ada; `replace` menyisipkan atau memperbarui secara atom.
- **Selalu tentukan `dev` bersama `via` pada host multi-antarmuka** jika ada ambiguitas, dan ingat `via <GW>` harus dapat dijangkau melalui rute terhubung `scope link` yang ada!

#### F. Semantik Input/Output
- `proto kernel`: Secara otomatis diinstal oleh kernel ketika IP ditambahkan ke antarmuka.
- `proto static` / `proto dhcp` / `proto bgp`: Mengidentifikasi siapa yang memasang rute.
- `onlink`: Memaksa kernel untuk memperlakukan `via GW` sebagai dapat dijangkau langsung di `dev` meskipun tidak ada rute subnet yang mencakup `GW` (umum di konfigurasi point-to-point cloud `/32`).

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
$ ip route show
default via 192.0.2.1 dev enp1s0 proto dhcp src 192.0.2.10 metric 100
192.0.2.0/24 dev enp1s0 proto kernel scope link src 192.0.2.10 metric 100
```


#### H. Variasi & Contoh Kontra
- **Rute multijalur ECMP:** `sudo ip route replace default nexthop via 192.0.2.1 dev eth0 weight 1 nexthop via 198.51.100.1 dev eth1 weight 1`
- **Counterexample (Unreachable Gateway):** `sudo ip route add 10.9.0.0/24 via 203.0.113.1` gagal dengan `Error: Nexthop has invalid gateway` jika host tidak memiliki rute ke `203.0.113.1`.

#### I. Verifikasi & Pemecahan Masalah
- `ip route show table all` mengungkapkan `local` dan tabel PBR khusus yang disembunyikan `ip route show`.

#### J. Penemuan & Transfer
-`man 8 ip-route`; sintaks yang identik untuk IPv6 (`ip -6 route ...`).

---

### Pedagogi Perintah 10 Bagian Lengkap: `ip rule`

#### A. Masalah & Motivasi
Dengan dua ISP (`eth0` = ISP1, `eth1` = ISP2), satu tabel perutean `main` hanya dapat memiliki satu rute `default` yang aktif. SSH/HTTPS masuk yang tiba di ISP2 (`eth1`) akan membalas ISP1 (`eth0`)—menyebabkan penurunan perutean asimetris! `ip rule` memungkinkan Anda membuat tabel perutean kedua (`table 100`) dan mencocokkan paket berdasarkan IP sumber, antarmuka masuk, atau tanda firewall.

#### B. Identitas Perintah
- **Biner:** `/usr/sbin/ip`
- **Paket:** `iproute2`
- **Subsistem:** `RTNETLINK` (`RTM_NEWRULE`, `RTM_DELRULE`, `RTM_GETRULE`)

#### C. Tata Bahasa Sintaksis

```text
ip [ -4 | -6 ] rule { show | add | del } [ from PREFIX ] [ to PREFIX ] [ iif IFACE ] [ fwmark MARK ] [ table ID ] [ pref PRIORITY ]
```


#### D. Penjelasan Token demi Token dari Perintah Nyata
Perintah:

```bash
sudo ip rule add from 198.51.100.10/32 table 100 priority 100
```

- `sudo ip rule add`: Memasukkan entri ke dalam RPDB.
- `from 198.51.100.10/32`: Pemilih paket yang cocok dengan IP sumbernya adalah `198.51.100.10`.
- `table 100`: Tindakan—jika cocok, lakukan pencarian LPM di tabel perutean `100` (bukan `main`).
- `priority 100`: Urutan evaluasi (`0` dijalankan terlebih dahulu, `32766` adalah `main`). Menempatkan ini di `100` memastikannya berjalan *setelah* `local` (`0`) dan *sebelum* `main` (`32766`).

#### E. Analisis Keputusan Rekayasa
- **Selalu tentukan `priority` secara eksplisit:** Jika dihilangkan, `ip rule add` akan memilih `32765` (tepat sebelum `main`), yang dapat bertabrakan dengan aturan lain.
- **Jika `table 100` tidak memiliki rute yang cocok, pencarian akan dialihkan** ke aturan berikutnya (`32766: main`) kecuali `throw` atau `blackhole` digunakan.

#### F. Semantik Input/Output
- RPDB bawaan:
  -`0: from all lookup local`
  -`32766: from all lookup main`
  -`32767: from all lookup default`

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
$ ip rule show
0:      from all lookup local
100:    from 198.51.100.10 lookup 100
32766:  from all lookup main
32767:  from all lookup default
```


#### H. Variasi & Contoh Kontra
- **Rute kebijakan berdasarkan tanda firewall:** `sudo ip rule add fwmark 0x10 table 100 priority 110`
- **Contoh balasan (Mengganti `local`):** Menambahkan aturan di `priority 0` (`pref 0`) dapat mencegat pengiriman host lokal jika `suppress_prefixlength` tidak digunakan dengan hati-hati. Pertahankan aturan khusus $\ge 100$.

#### I. Verifikasi & Pemecahan Masalah
- Selalu pasangkan `ip rule show` dengan `ip route show table 100` dan `ip route get <dst> from <src>`.

#### J. Penemuan & Transfer
-`man 8 ip-rule`.

---

### Pedagogi Perintah 10 Bagian Lengkap: `ip netns`

#### A. Masalah & Motivasi
Menguji topologi multi-router, jaringan pelanggan `10.0.0.0/8` yang tumpang tindih, atau isolasi VPN pada satu host Linux tanpa VM berat memerlukan tumpukan jaringan kernel yang terisolasi. `ip netns` membuat, mempertahankan, dan menjalankan perintah di dalam namespace jaringan `CLONE_NEWNET`.

#### B. Identitas Perintah
- **Biner:** `/usr/sbin/ip`
- **Paket:** `iproute2`
- **Subsistem:** `setns(2)` / `unshare(2)` + pengikatan pengikat di `/run/netns/`

#### C. Tata Bahasa Sintaksis

```text
ip netns { list | add NAME | del NAME | exec NAME COMMAND... | identify PID | pids NAME }
```


#### D. Penjelasan Token demi Token dari Perintah Nyata
Perintah:

```bash
sudo ip netns exec ns-r1 sysctl -w net.ipv4.ip_forward=1
```

- `sudo`: `setns()` memerlukan `CAP_SYS_ADMIN` / `root`.
- `ip netns exec ns-r1`: Membuka `/run/netns/ns-r1`, memanggil `setns(fd, CLONE_NEWNET)`, dan juga melakukan remount `/sys` (`/sys/class/net`) sehingga alat hanya melihat antarmuka `ns-r1`.
- `sysctl -w net.ipv4.ip_forward=1`: Menyetel penerusan IPv4 *hanya* di dalam `ns-r1` tanpa mempengaruhi host!

#### E. Analisis Keputusan Rekayasa
- **`ip -n <ns>` vs `ip netns exec <ns> ip`:** Untuk subperintah `ip`, `sudo ip -n ns-r1 addr` lebih pendek dan menghindari pembuatan shell/exec tambahan! Gunakan `ip netns exec` saat menjalankan alat non-`ip` (`tcpdump`, `curl`, `sysctl`, `nft`).
- **Loopback (`lo`) TURUN secara default** di setiap namespace yang baru dibuat—jalankan `ip -n <ns> link set lo up` jika layanan terikat ke `127.0.0.1`!

#### F. Semantik Input/Output
- `ip netns add foo` membuat file kosong `/run/netns/foo` dan mengikat namespace kernel fd ke dalamnya sehingga namespace tersebut bertahan bahkan tanpa proses yang berjalan.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
$ sudo ip netns add lab1
$ sudo ip -n lab1 link set lo up
$ sudo ip -n lab1 -br link
lo               UNKNOWN        00:00:00:00:00:00 <LOOPBACK,UP,LOWER_UP>
```


#### H. Variasi & Contoh Kontra
- **Pindahkan `veth` yang ada ke dalam namespace:** `sudo ip link set veth1 netns lab1`
- **Counterexample (namespace Docker/Containerd):** Docker *tidak* mengikat ke `/run/netns/` secara default, jadi `ip netns list` tidak akan melihat container Docker kecuali Anda menghubungkan `/proc/<pid>/ns/net` ke `/run/netns/`.

#### I. Verifikasi & Pemecahan Masalah
- `ip netns pids <ns>` mencantumkan proses yang saat ini berada di dalam namespace; `ip netns del <ns>` melepas `/run/netns/<ns>` (antarmuka di dalamnya dihancurkan atau dikembalikan ke root ns jika fisik).

#### J. Penemuan & Transfer
- `man 8 ip-netns`, `man 7 network_namespaces`.

---

## 8. Bahasa Konfigurasi

### 1. `/etc/iproute2/rt_tables` — Karakter & Tingkat Semantik

```text
#
# reserved values
#
255     local
254     main
253     default
0       unspec
#
# local custom tables
#
100     isp2
```

- **Aturan leksikal tingkat karakter:**
  - `<integer><whitespace><table_name>`: Setiap baris non-komentar memetakan ID bilangan bulat (`0–255` tradisional, hingga `2^32-1` dalam kernel modern) dipisahkan oleh spasi atau tab (`\t`) ke nama tabel alfanumerik.
  - `#`: Karakter komentar (awal baris).
  - **Tidak ada tanda `=`!** Penulisan `100 = isp2` adalah kesalahan sintaksis!
- **Perilaku semantik:** Baca pada waktu pemanggilan oleh `iproute2` (`ip route`, `ip rule`) untuk menerjemahkan nama simbolik (`table isp2`) ke dalam ID tabel integer Netlink (`100`). Debian 12 dan RHEL 9 modern mengirimkan default di `/usr/share/iproute2/rt_tables` dan membaca `/etc/iproute2/rt_tables` sebagai penggantian lokal.

### 2. Rute Statis & Kebijakan Persisten (Netplan vs. NetworkManager)
**Ubuntu Netplan (`/etc/netplan/01-pbr.yaml`, YAML 2 spasi, tanpa tab):**

```yaml
network:
  version: 2
  ethernets:
    enp2s0:
      addresses: [198.51.100.10/24]
      routes:
        - to: 0.0.0.0/0
          via: 198.51.100.1
          table: 100
      routing-policy:
        - from: 198.51.100.10/32
          table: 100
          priority: 100
```

- **Detail Karakter/Semantik:** `- ` memperkenalkan item daftar YAML; `to: 0.0.0.0/0` (atau `default`) + `table: 100` dikompilasi menjadi `ip route add ... table 100`, sedangkan `routing-policy:` dikompilasi menjadi `ip rule add ...`.

**Manajer Jaringan RHEL (`nmcli`):**

```bash
sudo nmcli con mod enp2s0 +ipv4.routes "0.0.0.0/0 198.51.100.1 table=100"
sudo nmcli con mod enp2s0 +ipv4.routing-rules "priority 100 from 198.51.100.10/32 table 100"
```


---

## 9. Instalasi dan Implementasi

- **Debian / Ubuntu:** `sudo apt update && sudo apt install -y iproute2 traceroute mtr-tiny`
- **RHEL / Rocky / AlmaLinux:** `sudo dnf install -y iproute traceroute mtr`
- **`ip_forward` dan `rp_filter` yang persisten:** Tulis `/etc/sysctl.d/99-router.conf` (`net.ipv4.ip_forward = 1`, `net.ipv4.conf.all.rp_filter = 2`) dan terapkan dengan `sudo sysctl --system`.

---

## 10. Verifikasi dan Validasi

| Periksa | Perintah | Output Sehat (Kriteria Validasi) | Indikator Kegagalan |
| :--- | :--- | :--- | :--- |
| **Keputusan LPM FIB** | `ip route get 8.8.8.8 from 198.51.100.10` | `8.8.8.8 from 198.51.100.10 via 198.51.100.1 dev enp2s0 table 100` | `Network is unreachable` atau `table`/`dev` yang salah |
| **Pesanan RPDB** | `ip rule show` | Aturan tercantum dalam prioritas menaik (`0:`, `100:`, `32766:`, `32767:`) | Aturan khusus tidak ada atau prioritas salah |
| **Penerusan Diaktifkan** | `sysctl net.ipv4.ip_forward` | `net.ipv4.ip_forward = 1` | `= 0` (router secara diam-diam menjatuhkan paket transit) |
| **Isolasi Namespace** | `ip netns list` | Mencantumkan namespace yang aktif; `ip -n ns1 -br addr` menunjukkan IP terisolasi | `lo` UP hilang atau `veth` |

---

## 11. Pemecahan masalah

### Metode Diagnostik Rekayasa Terstruktur 10 Langkah (Rute & Namespace)
1. **Tentukan Gejala:** Kegagalan keluar host lokal, kegagalan penerusan router transit, atau penurunan multi-homed asimetris?
2. **Simulasi Keputusan Kernel (`ip route get`):** Jalankan `ip route get <dst> [from <src>] [iif <if>]` pada *kedua* host sumber dan tujuan.
3. **Periksa RPDB (`ip rule show`):** Verifikasi aturan PBR khusus sesuai prioritas $< 32766$ dan arahkan ke ID tabel yang dimaksud.
4. **Periksa Tabel Kustom & `local`:** `ip route show table all` — verifikasi tabel target benar-benar memiliki rute default/awalan.
5. **Periksa Penerusan IP:** `sysctl net.ipv4.ip_forward` (`1` diperlukan untuk perutean transit) dan `net.ipv6.conf.all.forwarding`.
6. **Periksa `rp_filter` Asymmetric Drops:** Periksa `sysctl net.ipv4.conf.all.rp_filter` dan nilai per antarmuka (`1` menghilangkan lalu lintas asimetris; gunakan `2` pada router multi-homed). Aktifkan `log_martians = 1` sementara untuk mengonfirmasi penurunan di `dmesg`.
7. **Periksa Firewall `forward` Rantai:** `sudo nft list ruleset` — Kebijakan `FORWARD` `drop` memblokir lalu lintas yang dirutekan bahkan ketika `ip_forward=1`.
8. **Capture Ingress vs. Egress (`tcpdump -nn -i any`):** Perhatikan apakah paket masuk ke `eth0` dan keluar dari `eth1`. Jika mereka keluar dari `eth1` tanpa balasan, periksa rute kembali di tempat tujuan!
9. **Trace Hop-by-Hop (`traceroute -n` / `mtr -rn`):** Gunakan `-T -p 443` jika probe ICMP/UDP dilindungi firewall.
10. **Remediasi & Validasi:** Perbaiki aturan/rute/`rp_filter`, lalu jalankan kembali `ip route get` dan `traceroute -n`.

---

## 12. Keamanan

- **Ingress Anti-Spoofing (`rp_filter`):** Pertahankan `rp_filter = 1` (ketat) pada host edge berrumah tunggal untuk memblokir IP sumber palsu; gunakan `rp_filter = 2` (longgar) pada router multi-homed dengan jalur asimetris.
- **Isolasi Namespace:** Namespace jaringan mengisolasi tumpukan jaringan, *bukan* sistem file atau PID—gabungkan dengan namespace pengguna/mount/PID (kontainer) untuk isolasi beban kerja penuh.
- **Martian Packet Logging:** Aktifkan `net.ipv4.conf.all.log_martians = 1` sementara selama audit untuk mencatat paket dengan alamat sumber yang tidak mungkin/dipalsukan ke `dmesg`.

---

## 13. Rekayasa Lanjutan

- **VRF (Perutean dan Penerusan Virtual) vs. `ip rule`:** Meskipun `ip rule` + beberapa tabel menangani PBR, Linux **perangkat VRF** (`ip link add vrf-blue type vrf table 10`) mengikat antarmuka langsung ke tabel perutean terisolasi *dalam* namespace yang sama—memungkinkan ruang IP yang tumpang tindih (`10.0.0.0/8`) di seluruh VRF penyewa tanpa pemisahan namespace penuh.
- **ECMP L4 Hashing:** Secara default, ECMP Linux IPv4 hanya melakukan hashing pada L3 (`src_ip, dst_ip`), menyebabkan semua aliran TCP antara dua server menggunakan satu tautan. Atur `net.ipv4.fib_multipath_hash_policy = 1` untuk menyertakan port L4 (hashing `5-tuple`).

---

## 14. Laboratorium Praktis: Ruang Nama Multi-Router, Perutean Kebijakan, dan Injeksi Kesalahan `rp_filter`

1. **Tujuan Pembelajaran:** Membangun lab namespace 2 router, mengonfigurasi Perutean Berbasis Kebijakan (`ip rule`), dan mendiagnosis `ip_forward=0` serta kegagalan rute kembali yang hilang.
2. **Pengetahuan yang Diperlukan:** D1–D3, `ip route`, `ip rule`, `ip netns`.
3. **Lingkungan yang Diperlukan:** Host Linux dengan `iproute2`, `tcpdump`, `traceroute`.
4. **Topologi:**
   ```
   [ns-host (v1: 10.1.0.10/24)] <---> [ns-r1 (r1a: 10.1.0.1/24 | r1b: 10.2.0.1/24)] <---> [ns-dst (v2: 10.2.0.20/24)]
   ```
5. **Rencana Pengalamatan:** `10.1.0.0/24` (kiri), `10.2.0.0/24` (kanan).
6. **Kondisi Awal:** Bersihkan namespace.
7. **Tugas:**
   ``` pesta
   sudo ip netns tambahkan ns-host && sudo ip netns tambahkan ns-r1 && sudo ip netns tambahkan ns-dst
   sudo ip link tambahkan tipe v1 dan nama rekan r1a
   sudo ip link tambahkan r1b ketik nama rekan veth v2
   sudo ip link set v1 netns ns-host
   sudo ip link set r1a netns ns-r1 && sudo ip link set r1b netns ns-r1
   sudo ip link set v2 netns ns-dst

   sudo ip -n ns-host addr tambahkan 10.1.0.10/24 dev v1 && sudo ip -n ns-host link set v1 up
   sudo ip -n rute ns-host tambahkan default melalui 10.1.0.1

   sudo ip -n ns-r1 addr tambahkan 10.1.0.1/24 dev r1a && sudo ip -n ns-r1 tautan atur r1a up
   sudo ip -n ns-r1 addr tambahkan 10.2.0.1/24 dev r1b && sudo ip -n ns-r1 tautan atur r1b up
   sudo ip netns exec ns-r1 sysctl -w net.ipv4.ip_forward=1

   sudo ip -n ns-dst addr tambahkan 10.2.0.20/24 dev v2 && sudo ip -n ns-dst tautan set v2 up
   sudo ip -n rute ns-dst tambahkan default melalui 10.2.0.1

# Konfigurasikan tabel Perutean Kebijakan 100 di ns-host untuk 10.2.0.0/24
   sudo ip -n rute ns-host tambahkan 10.2.0.0/24 melalui 10.1.0.1 tabel 100
   sudo ip -n aturan ns-host tambahkan dari 10.1.0.10/32 tabel 100 prioritas 100
   ```
8. **Perilaku yang Diharapkan:** `ip -n ns-host route get 10.2.0.20 from 10.1.0.10` diselesaikan melalui `table 100`, dan `ping` + `traceroute -n 10.2.0.20` berhasil dalam 2 lompatan (`10.1.0.1`, `10.2.0.20`).
9. **Perintah Verifikasi:**
   ``` pesta
   sudo ip -n rute ns-host dapatkan 10.2.0.20 dari 10.1.0.10
   sudo ip netns exec ns-host traceroute -n 10.2.0.20
   ```
10. **Skenario Kegagalan (Injeksi Kesalahan — Rute Kembali Hilang + Penerusan Dinonaktifkan):**
    - Nonaktifkan penerusan pada `ns-r1`: `sudo ip netns exec ns-r1 sysctl -w net.ipv4.ip_forward=0`.
    - Jalankan `ping -c 2 10.2.0.20` dari `ns-host` $\to$100% paket hilang.
    - Aktifkan kembali `ip_forward=1`, lalu hapus rute default `ns-dst` (`sudo ip -n ns-dst route del default`). Pemberitahuan `tcpdump -ni v2` di `ns-dst` menunjukkan Permintaan Gema tiba, tetapi tidak ada Balasan Gema yang keluar!
11. **Panduan Mengatasi Masalah Sistematis:**
    - Capture pada `r1a` dan `r1b` secara bersamaan: jika paket masuk ke `r1a` dan tidak pernah keluar dari `r1b`, centang `ip_forward` dan `rp_filter`. Jika mereka keluar dari `r1b` dan mencapai `v2` tanpa balasan, jalankan `ip -n ns-dst route get 10.1.0.10`.
12. **Pembersihan dan Pemulihan:**
    ``` pesta
    sudo ip netns del ns-host && sudo ip netns del ns-r1 && sudo ip netns del ns-dst
    ```
13. **Eksperimen Lebih Lanjut:** Tambahkan router kedua `ns-r2` antara `ns-host` dan `ns-dst` untuk membuat jalur asimetris, lalu atur `rp_filter=1` vs `rp_filter=2` pada `ns-dst` untuk mengamati penurunan jalur balik yang ketat.

---

## 15. Penilaian

| Tingkat | Perintah Evaluasi |
| :--- | :--- |
| **Level 1 (Ingat)** | Buat daftar tiga tabel perutean Linux default (`255`, `254`, `253`) dan jelaskan apa yang dimaksud dengan Pencocokan Awalan Terpanjang. |
| **Level 2 (Pemahaman)** | Jelaskan mengapa `rp_filter=1` merusak perutean multi-homed asimetris dan perbedaan `rp_filter=2`. |
| **Tingkat 3 (Aplikasi)** | Tulis perintah `ip route` dan `ip rule` untuk merutekan semua lalu lintas yang bersumber dari `192.0.2.50` keluar `eth1` melalui `192.0.2.1` menggunakan tabel perutean `200`. |
| **Level 4 (Analisis)** | Router Linux menerima paket di `eth0` (terlihat di `tcpdump`), memiliki `ip_forward=1` dan rute keluar yang valid `eth1`, namun `tcpdump -i eth1` tidak menunjukkan apa pun. Buat daftar dan uji 3 penyebab kernel yang paling mungkin. |
| **Level 5 (Arsitektur)** | Rancang node edge Linux multi-penyewa menggunakan VRF atau `ip netns` + `veth` + ECMP (`fib_multipath_hash_policy=1`) dengan failover ISP ganda. |

---

## 16. Referensi

- **RFC 791:** *Protokol Internet (IPv4)* (1981)
- **RFC 1812:** *Persyaratan untuk Router IP Versi 4* (1995)
- **RFC 3704:** *Pemfilteran Ingress untuk Jaringan Multihomed (uRPF)* (2004)
- **RFC 4632:** *Perutean Antar-Domain Tanpa Kelas (CIDR)* (2006)
- **Halaman manual Linux:** `ip-route(8)`, `ip-rule(8)`, `ip-netns(8)`, `ip-vrf(8)`, `traceroute(8)`
- **Dokumentasi Kernel Linux:** `Documentation/networking/ip-sysctl.rst`, `Documentation/networking/vrf.rst`
