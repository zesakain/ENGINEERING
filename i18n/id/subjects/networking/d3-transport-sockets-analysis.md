---
i18n:
  source: subjects/networking/d3-transport-sockets-analysis.md
  source_hash: b6ae6246e471
  status: translated
---

# D3: Transport Layer (TCP/UDP), Soket BSD, dan Analisis Paket

**Domain:** D — Rekayasa Jaringan  
**Modul:** D3  
**Status:** Selesai  
**Prasyarat:** D1 (Ethernet), D2 (Pengalamatan IP & ICMP)  

---

## 1. Pendahuluan dan Definisi Masalah

Lapisan 3 (IP) menyediakan pengiriman paket host-ke-host tanpa koneksi dan upaya terbaik: paket dapat tiba tidak berurutan, diduplikasi, dijatuhkan karena kemacetan, atau tiba lebih cepat daripada yang dapat dilakukan aplikasi dengan `read()`. Selanjutnya, satu host menjalankan lusinan proses jaringan bersamaan (`sshd`, `nginx`, `postgres`, `curl`) yang semuanya berbagi satu alamat IP.

### Model Mental: Pipa Multipleks vs. Kartu Pos
- **UDP** seperti mengirim kartu pos bernomor: overhead minimal (header 8-byte), tanpa jabat tangan, tanpa jaminan pengiriman, tanpa pemesanan. Jika kartu pos #2 hilang, kartu pos #3 tetap dikirimkan langsung ke aplikasi (**tidak ada pemblokiran head-of-line**).
- **TCP** seperti pipa aliran byte terurut dua arah yang dibangun di atas kartu pos yang tidak dapat diandalkan: kernel pengirim dan penerima menegosiasikan nomor urut, buffer segmen yang tidak berurutan, mengakui byte yang diterima, kecepatan throttle ketika buffer penerima terisi (**kontrol aliran**), dan mundur ketika antrian jaringan padat (**kontrol kemacetan**).

### Masalah Dipecahkan oleh Layer 4 (Transport Layer)
1. **Multiplexing Proses-ke-Proses:** Port sumber dan tujuan 16-bit** (`0–65535`) dikombinasikan dengan IP L3 dan protokol L4 membentuk **5-tuple** `(proto, src_ip, src_port, dst_ip, dst_port)` yang mengidentifikasi setiap saluran komunikasi.
2. **Pengiriman Byte-Stream Terurut (TCP) yang Andal:** Nomor urut, pengakuan kumulatif/selektif, pengatur waktu, dan transmisi ulang pulih dari kehilangan paket dan pemesanan ulang.
3. **Kontrol Aliran & Kontrol Kemacetan (TCP):** **Jendela Geser** mencegah pengirim cepat meluapkan buffer kernel penerima lambat (`rwnd`), sementara **Kontrol Kemacetan** (`cwnd`) mencegah pengirim menciutkan antrean router perantara.
4. **Pengiriman Datagram Tidak Berurutan (UDP) dengan Overhead Rendah:** Media real-time, DNS, dan QUIC/WireGuard memerlukan pembingkaian minimal tanpa latensi jabat tangan.
5. **Abstraksi Ruang Pengguna-ke-Kernel (Soket BSD):** Menstandardisasi cara aplikasi mengalokasikan buffer, mengikat port, mendengarkan koneksi, dan memeriksa status soket kernel (`ss`) atau tangkapan kabel (`tcpdump`).

---

## 2. Sejarah dan Terminologi

### Evolusi
- **1974–1981 (RFC 793, RFC 768):** Vint Cerf dan Bob Kahn membagi NCP/TCP asli menjadi IP (jaringan) dan **TCP** (aliran andal) / **UDP** (datagram). **RFC 9293 (2022)** menggabungkan pembaruan TCP selama beberapa dekade ke dalam spesifikasi modern.
- **1983 (4.2BSD):** Memperkenalkan **BSD Socket API** (`socket()`, `bind()`, `listen()`, `accept()`, `connect()`, `send()`, `recv()`), diadopsi secara universal oleh sistem Linux dan POSIX.
- **1988–Sekarang (TCP Congestion Control):** Algoritme Tahoe/Reno Van Jacobson menyelamatkan Internet dari kemacetan kemacetan; Linux kemudian mengadopsi **CUBIC** (RFC 8312/9438, default sejak 2.6.19) dan **BBR** (Bottleneck Bandwidth dan RTT, Google, kernel 4.9+).
- **1992–1993 (`libpcap` / BPF):** Lawrence Berkeley National Laboratory membuat **BSD Packet Filter (BPF)** dan `tcpdump`, yang memungkinkan pemfilteran paket dalam kernel tanpa penyalinan.

### Mesin Status Lapisan 4 dan Identifikasi Aliran

Daripada melafalkan tabel akronim, periksalah bagaimana kernel Linux mengorkestrasi aliran data yang andal dan inspeksi paket di Lapisan 4:
- **Disambiguasi Aliran melalui 5-Tuple**: Kernel melacak setiap percakapan transport melalui lima koordinat yang tidak dapat diubah: `(Protocol, Src IP, Src Port, Dst IP, Dst Port)`. Tupel ini melakukan hashing langsung ke dalam tabel pencarian soket kernel.
- **Ukuran Segmen (`MSS`)**: Maximum Segment Size (`MSS`) mendikte blok data aplikasi berkesinambungan terbesar yang dapat dibawa oleh sebuah segmen TCP, dihitung secara dinamis sebagai `MTU - 40` byte link (untuk IPv4) atau `MTU - 60` byte (untuk IPv6).
- **Perlindungan Urutan (`ISN` & `SACK`)**: Selama jabat tangan 3 arah (`SYN`), kernel menghasilkan Initial Sequence Number (`ISN`) yang diacak secara kriptografis untuk menetralkan pembajakan koneksi. Jika paket hilang dalam perjalanan, Selective Acknowledgment (`SACK`, RFC 2018) memungkinkan penerima mengakui blok-blok yang diterima secara tidak berurutan, mencegah pengiriman ulang yang boros untuk data yang sudah diterima.
- **Jendela Transmisi Dinamis (`cwnd` & `rwnd`)**: Throughput TCP diatur oleh nilai minimum dari dua batasan independen: Congestion Window yang dihitung pengirim (`cwnd`, mencerminkan bandwidth jaringan yang tersedia) dan Receive Window yang diiklankan penerima (`rwnd`, mencerminkan ruang buffer soket yang tersedia).
- **Terminasi Anggun dan Paket Tertunda (`TIME_WAIT` & `2MSL`)**: Ketika titik akhir lokal memulai penutupan aktif (`FIN`), ia bertahan dalam status `TIME_WAIT` selama Twice Maximum Segment Lifetime (`2MSL`, 60 detik di Linux), menjamin bahwa paket duplikat yang tertunda di jaringan menghilang sebelum soket baru menggunakan kembali 5-tuple yang sama.
- **Pipeline Paket Kernel (`sk_buff` & `BPF`)**: Di Linux, paket direpresentasikan oleh `struct sk_buff` (`skb`). Saat menjalankan diagnostik jaringan melalui `tcpdump`, kernel mengompilasi ekspresi filter penangkapan menjadi bytecode Berkeley Packet Filter (`BPF`) terisolasi, mengevaluasi header paket langsung di dalam driver sebelum menyalin memori ke ruang pengguna.

---

## 3. Dasar-dasar

### TCP Header (RFC 793/9293 — Minimum 20 Byte)

```
 0                   1                   2                   3
 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|          Source Port          |       Destination Port        |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                        Sequence Number                        |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                    Acknowledgment Number                      |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|  Data |       |C|E|U|A|P|R|S|F|                               |
| Offset| Rsrvd |W|C|R|C|S|S|Y|I|            Window             |
|       |       |R|E|G|K|H|T|N|N|                               |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|           Checksum            |         Urgent Pointer        |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                    Options (MSS, WScale, SACK, TS)            |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
```


### UDP Header (RFC 768 — 8 Byte Tetap)

```
 0                   1                   2                   3
 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|          Source Port          |       Destination Port        |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|            Length             |           Checksum            |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
```

- **UDP Checksum:** Opsional di IPv4 (`0` = dinonaktifkan), **wajib** di IPv6 (RFC 8200). Meliputi pseudo-header (Src/Dst IP, Protokol `17`, Panjang UDP) + header UDP + payload.

### Rentang Pelabuhan (RFC 6335)
- ** Terkenal / Sistem (`0–1023`): ** Membutuhkan `CAP_NET_BIND_SERVICE` (atau `root`) di Linux (kecuali `net.ipv4.ip_unprivileged_port_start` diturunkan).
- **Terdaftar (`1024–49151`):** Ditugaskan ke layanan pengguna (misalnya, `3306` MySQL, `5432` PostgreSQL).
- **Efemeral / Dinamis (`49152–65535` IANA; `32768–60999` default Linux):** Baca dari `/proc/sys/net/ipv4/ip_local_port_range`.

### TCP Jabat Tangan 3 Arah & Urutan/Ack Matematika

```mermaid
sequenceDiagram
    participant C as Client (CLOSED -> ESTABLISHED)
    participant S as Server (LISTEN -> ESTABLISHED)
    C->>S: SYN (Seq=1000, MSS=1460, WScale=7, SACK_PERM)
    S->>C: SYN-ACK (Seq=5000, Ack=1001, MSS=1460, WScale=7)
    C->>S: ACK (Seq=1001, Ack=5001)
    Note over C,S: Data Transfer: Client sends 100 bytes
    C->>S: PSH-ACK (Seq=1001, Ack=5001, Len=100)
    S->>C: ACK (Seq=5001, Ack=1101)
```

- **Aturan Aritmatika Barisan:** `SYN` dan `FIN` masing-masing menggunakan **1 nomor urut** bahkan dengan `Len=0`. Segmen data memajukan `Seq` sebesar `Len`. `Ack` selalu sama dengan *byte berikutnya yang diharapkan* (`1001 + 100 = 1101`).

### TCP 11-Status Mesin Keadaan Hingga (FSM)

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> LISTEN: passive open
    CLOSED --> SYN_SENT: active open (send SYN)
    LISTEN --> SYN_RCVD: recv SYN / send SYN+ACK
    SYN_SENT --> ESTABLISHED: recv SYN+ACK / send ACK
    SYN_RCVD --> ESTABLISHED: recv ACK
    ESTABLISHED --> FIN_WAIT_1: close() / send FIN
    FIN_WAIT_1 --> FIN_WAIT_2: recv ACK
    FIN_WAIT_2 --> TIME_WAIT: recv FIN / send ACK
    TIME_WAIT --> CLOSED: 2MSL timeout (60s)
    ESTABLISHED --> CLOSE_WAIT: recv FIN / send ACK
    CLOSE_WAIT --> LAST_ACK: close() / send FIN
    LAST_ACK --> CLOSED: recv ACK
```

- **Kebocoran `CLOSE_WAIT` (Mode Kegagalan):** Menunjukkan *aplikasi lokal* menerima `FIN` dari rekan (kernel ACK) tetapi lupa memanggil `close()` pada deskriptor file—bug aplikasi, bukan masalah jaringan!
- **Akumulasi `TIME_WAIT`:** Normal di sisi yang memulai `close()` aktif (misalnya, klien HTTP atau proksi terbalik). Ada untuk $2\text{MSL}$ (60 detik di Linux) sehingga paket duplikat yang tertunda dari koneksi lama akan mati di jaringan alih-alih merusak koneksi baru pada 4-tuple yang sama.

---

## 4. Arsitektur

### Buffer Socket Linux, Antrian, dan Kontrol Kemacetan
1. **Antrian Server `listen(fd, backlog)`:**
   - **SYN Queue (`tcp_max_syn_backlog`):** Menampung soket `SYN_RCVD` setengah terbuka menunggu `ACK` akhir. Dilindungi dari banjir SYN oleh **SYN Cookies** (`net.ipv4.tcp_syncookies = 1`).
   - **Terima Antrean (`min(backlog, net.core.somaxconn)`):** Memegang soket `ESTABLISHED` sepenuhnya menunggu aplikasi memanggil `accept()`. **Mode Kegagalan:** Jika aplikasi menerima terlalu lambat, Antrean Terima meluap dan `ACK` baru akan dihapus (`ListenOverflows` / `ListenDrops` di `nstat -az`), membuat klien terhenti setelah `SYN-ACK`.
2. **Jendela Geser & Penskalaan Jendela (RFC 7323):**
   - Jendela pengiriman efektif = $\min(\text{cwnd}, \text{rwnd})$ byte dalam penerbangan tidak diakui.
   - Bidang header TCP `Window` 16-bit dibatasi pada `65,535` byte (~64 KB). **Penskalaan Jendela** menegosiasikan jumlah pergeseran $S \in [0, 14]$ di `SYN`/`SYN-ACK` sehingga $\text{Effective Window} = \text{Window} \times 2^S$ (hingga $65535 \times 2^{14} \approx 1\text{ GiB}$) untuk tautan BDP tinggi.
3. **Algoritma Pengendalian Kemacetan (CUBIC vs. BBR):**
   - **Mulai Lambat $\to$ Penghindaran Kemacetan:** `cwnd` dimulai pada `IW10` (10 MSS $\approx 14.6$ KB) dan bertambah 1 MSS per ACK (dua kali lipat setiap RTT) hingga mencapai `ssthresh` atau kehilangan paket.
   - **CUBIC (Loss-Based, RFC 9438):** Mengembangkan `cwnd` melalui fungsi kubik $W_{\text{cubic}}(t) = C(t - K)^3 + W_{\max}$ dan mengurangi `cwnd` sebesar $\beta_{\text{cubic}} = 0.7$ pada kehilangan paket. **Kelemahan:** Pada tautan WAN/nirkabel yang lossy, CUBIC melakukan kesalahan kesalahan kehilangan kebisingan secara acak sebagai penyebab kemacetan dan throttle sebelum waktunya; pada tautan dengan buffer dalam, ia mengisi antrean hingga terputus (**bufferbloat**).
   - **BBR (Berbasis Model):** Terus memperkirakan **Bottleneck Bandwidth ($\text{BtlBw}$)** dan **RTT Minimum ($\text{RTprop}$)**, mengatur kecepatan paket pada $\text{BtlBw}$ tanpa menunggu hilangnya paket buffer-fill. Memerlukan `fq` (`net.core.default_qdisc = fq`) untuk kecepatan paket kernel yang akurat.

---

## 5. Mekanisme Internal

### `sk_buff` dan Akuntansi Memori Socket
- Setiap paket di kernel Linux dibungkus dalam `struct sk_buff` (`skb`), berisi empat petunjuk kunci (`head`, `data`, `tail`, `end`). Menambahkan header TCP, IP, atau Ethernet cukup mengurangi `skb->data` di $O(1)$ tanpa menyalin byte payload!
- Buffer penerima/kirim soket (`sk_rmem_alloc` / `sk_wmem_queued`) disetel secara otomatis antara `min`, `default`, dan `max` di `net.ipv4.tcp_rmem` (`4096 131072 6291456`) dan dibatasi oleh `net.core.rmem_max`.
- **Zero Window (`win 0`):** Saat aplikasi berhenti memanggil `recv()`, `sk_rmem_alloc` mengenai `rcvbuf`, dan kernel menampilkan `Win=0` di ACK, menjeda pengirim hingga ruang kosong (`Window Update`).

---

## 6. Ketergantungan

| Ketergantungan | Komponen | Mengapa Diperlukan |
| :--- | :--- | :--- |
| **Subsistem Kernel** | `net/ipv4/tcp*.c`, `udp.c`, `net/core/sock.c`, `net/packet/af_packet.c` | Mesin transportasi negara, antrian soket, penangkapan mentah `AF_PACKET` |
| **Modul Diag Kernel** | `tcp_diag`, `udp_diag`, `inet_diag` | Antarmuka Netlink `SOCK_DIAG` ditanyakan oleh `ss` |
| **Perpustakaan Ruang Pengguna** | `libpcap` | Mengompilasi filter tangkapan ke bytecode BPF dan membaca cincin `AF_PACKET` |
| **Alat** | `iproute2` (`ss`), `tcpdump`, `tshark` / `wireshark` | Inspeksi soket dan pengambilan/diseksi paket |
| **Kemampuan** | `CAP_NET_RAW`, `CAP_NET_ADMIN` | Membuka soket promiscuous `AF_PACKET` di `tcpdump` |

---

## 7. Antarmuka Baris Perintah

### Referensi Cepat (Ringkasan 13 Dimensi)

#### Alat 1: `ss` (`iproute2`)
1. **Identitas biner:** `/usr/sbin/ss`, paket `iproute2`.
2. **Tujuan:** Fast Netlink (`SOCK_DIAG`) pengganti `netstat` yang sudah tidak digunakan lagi.
3. **Sintaks:** `ss [OPTIONS] [FILTER]`.
4. **Pilihan:** `-t`/`-u`/`-x` (TCP/UDP/UNIX), `-l`/`-a` (mendengarkan/semua), `-n` (numerik), `-p` (PID), `-i` (metrik TCP internal), `-m` (skmem), `-s` (ringkasan).
5. **Masukan:** Tanda CLI dan ekspresi filter (`state`, `dport`, `sport`, `src`, `dst`).
6. **Output:** Daftar soket tabel ke `stdout`; `stderr` pada filter tidak valid.
7. **Efek samping:** Hanya-baca (kecuali `ss -K` yang menghancurkan soket melalui `SOCK_DESTROY`).
8. **Izin:** Tidak memiliki hak istimewa untuk pencatatan dasar; `root` diperlukan untuk `-p` pada PID pengguna lain dan `-K`.
9. **Kode keluar:** `0` sukses; Kesalahan sintaksis `1`; Kesalahan Netlink `2`.
10. **Verifikasi:** Periksa silang `ss -s` terhadap `/proc/net/sockstat` dan `nstat -az`.
11. **Diagnosis kesalahan:** Kolom PID kosong dengan `-p` = hak istimewa tidak mencukupi.
12. **Penemuan:** `ss --help`, `man 8 ss`.
13. **Catatan Distro:** Identik dengan Debian/Ubuntu dan RHEL 8/9.

#### Alat 2: `tcpdump`
1. **Identitas biner:** `/usr/bin/tcpdump`, paket `tcpdump`.
2. **Tujuan:** Menangkap, memfilter (dalam kernel melalui BPF), dan mendekode frame langsung atau file `.pcap`.
3. **Sintaks:** `tcpdump [OPTIONS] ['BPF_EXPRESSION']`.
4. **Pilihan:** `-i <iface|any>`, `-nn` (tanpa resolusi DNS/port), `-e` (L2 MAC/VLAN), `-v`/`-vv`, `-s 0` (snalen penuh), `-w`/`-r` (pcap), `-c N`, `-X`/`-A`.
5. **Masukan:** NIC Langsung melalui `AF_PACKET` atau `-r file.pcap`; Ekspresi filter BPF.
6. **Output:** Ringkasan yang didekodekan ke `stdout` (atau pcap mentah ke `-w`); tangkap/jatuhkan statistik ke `stderr`.
7. **Efek samping:** Mengaktifkan **mode promiscuous** (kecuali `-p`); penangkapan tanpa buffer dapat menjatuhkan paket atau mengisi disk.
8. **Izin:** `root` atau `CAP_NET_RAW` + `CAP_NET_ADMIN`.
9. **Kode keluar:** `0` pintu keluar bersih; Kesalahan `1`.
10. **Verifikasi:** `0 packets dropped by kernel` saat keluar.
11. **Diagnosis kesalahan:** `Permission denied` di `-w` (periksa Ubuntu AppArmor `/etc/apparmor.d/usr.bin.tcpdump`).
12. **Penemuan:** `tcpdump --help`, `man 8 tcpdump`, `man 7 pcap-filter`.
13. **Catatan Distro:** Ubuntu membatasi jalur `-w` melalui AppArmor; RHEL menggunakan SELinux (`netutils_t`).

---

### Pedagogi Perintah 10 Bagian Lengkap: `ss`

#### A. Masalah & Motivasi
Pada server dengan 50.000 soket aktif, `netstat` lama mem-parsing file teks `/proc/net/tcp` di ruang pengguna—membutuhkan waktu beberapa detik dan terhenti saat memuat. `ss` menanyakan antarmuka Netlink `inet_diag` kernel secara langsung dalam biner, mengembalikan ribuan soket dalam milidetik bersama dengan status TCP internal (`cwnd`, `rtt`, `retrans`).

#### B. Identitas Perintah
- **Biner:** `/usr/sbin/ss`
- **Paket:** `iproute2` (Debian/Ubuntu), `iproute` (RHEL)
- **Subsistem:** `NETLINK_SOCK_DIAG` (`tcp_diag`, `udp_diag`)

#### C. Tata Bahasa Sintaksis

```text
ss [ -t | -u | -x | -w ] [ -l | -a ] [ -n ] [ -p ] [ -i ] [ -m ] [ -e ] [ -s ] [ state STATE ] [ '( FILTER )' ]
```


#### D. Penjelasan Token demi Token dari Perintah Nyata
Perintah:

```bash
sudo ss -tin state established '( dport = :443 or sport = :443 )'
```

- `sudo`: Memastikan `-p` (jika ditambahkan) dan semua diagnostik soket terlihat.
- `ss`: Memanggil Statistik Soket.
- `-t`: Batasi pada soket TCP.
- `-i`: Menampilkan info TCP internal (`cubic`/`bbr`, `rtt`, `cwnd`, `pacing_rate`, `retrans`).
- `-n`: Numerik—jangan menyelesaikan IP menjadi nama host atau `:443` ke `https`.
- `state established`: Filter dalam kernel ke soket `ESTABLISHED` saja.
- `'( dport = :443 or sport = :443 )'`: Ekspresi filter `ss` yang dikutip cocok dengan port tujuan atau sumber 443 (spasi di dalam tanda kurung dan sebelum `:` **wajib** dalam sintaksis filter `ss`!).

#### E. Analisis Keputusan Rekayasa
- **Selalu gunakan `-n` dalam produksi:** Menyelesaikan ribuan IP jarak jauh melalui DNS PTR menghentikan `ss`.
- **`ss -tulnp` vs `ss -tanp`:** Gunakan `-l` (`-tulnp`) untuk mengaudit layanan apa yang *mendengarkan* (`LISTEN` + terikat UDP), dan `-a` (`-tanp`) untuk memeriksa koneksi aktif, `CLOSE_WAIT` bocor, dan `TIME_WAIT` diperhitungkan.

#### F. Semantik Input/Output
- `Recv-Q` / `Send-Q` artinya berubah menurut negara bagian!
  - Dalam keadaan `LISTEN`: `Recv-Q` = kedalaman Antrian Terima saat ini; `Send-Q` = dikonfigurasi `backlog` (`min(backlog, somaxconn)`). Jika `Recv-Q == Send-Q`, Antrean Terima sudah penuh!
  - Dalam keadaan `ESTABLISHED`: `Recv-Q` = byte yang belum dibaca menunggu aplikasi `recv()`; `Send-Q` = byte terkirim/antrian belum di-ACK oleh rekan.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
$ sudo ss -tulnp
Netid State  Recv-Q Send-Q Local Address:Port  Peer Address:Port Process
tcp   LISTEN 0      4096   0.0.0.0:80          0.0.0.0:*         users:(("nginx",pid=1234,fd=6))
tcp   LISTEN 0      128    127.0.0.1:5432      0.0.0.0:*         users:(("postgres",pid=1400,fd=5))
```


#### H. Variasi & Contoh Kontra
- **Ringkasan semua status soket:** `ss -s`
- **Menutup paksa soket yang digantung:** `sudo ss -K dst 192.0.2.50 dport = 443`
- **Contoh tandingan (Spasi Hilang di Filter):** `ss 'dport=:443'` gagal dengan `ss: bison bellows (syntax error)`—`ss` memerlukan spasi di sekitar `=` dan di dalam `( ... )`.

#### I. Verifikasi & Pemecahan Masalah
- Jika `ss -tulnp` menampilkan `127.0.0.1:5432`, klien jarak jauh tidak dapat terhubung meskipun aturan firewall terbuka—daemon hanya terikat pada loopback.

#### J. Penemuan & Transfer
- `man 8 ss` mencantumkan 11 status TCP dan operator filter (`le`, `ge`, `eq`, `ne`, `and`, `or`).

---

### Pedagogi Perintah 10 Bagian Lengkap: `tcpdump`

#### A. Masalah & Motivasi
`ss` menunjukkan status soket kernel, tetapi tidak dapat memberi tahu Anda apa yang sebenarnya terjadi (misalnya, apakah `SYN` dijatuhkan oleh firewall eksternal, apakah `RST` tiba, atau apakah `ZeroWindow` menghentikan transfer). `tcpdump` memasang soket `AF_PACKET` dengan filter **BPF** dalam kernel untuk menangkap dan mendekode frame mentah.

#### B. Identitas Perintah
- **Biner:** `/usr/bin/tcpdump`
- **Paket:** `tcpdump`
- **Subsistem:** `AF_PACKET` + `libpcap` + eBPF/cBPF JIT dalam kernel

#### C. Tata Bahasa Sintaksis

```text
tcpdump [ -i IFACE|any ] [ -nn ] [ -e ] [ -v|-vv ] [ -c COUNT ] [ -w FILE.pcap | -r FILE.pcap ] [ 'BPF_FILTER' ]
```


#### D. Penjelasan Token demi Token dari Perintah Nyata
Perintah:

```bash
sudo tcpdump -nn -e -i eth0 -c 50 -w /tmp/cap.pcap 'host 192.0.2.10 and (tcp port 443 or icmp)'
```

- `sudo`: Memberikan `CAP_NET_RAW` + `CAP_NET_ADMIN`.
- `-nn`: Menonaktifkan *keduanya* resolusi nama host DNS dan resolusi nama port `/etc/services`.
- `-e`: Termasuk header MAC Ethernet Layer 2 dan tag VLAN 802.1Q dalam output.
- `-i eth0`: Mengikat ke `eth0` (gunakan `-i any` saat melakukan debug perutean di beberapa antarmuka).
- `-c 50`: Secara otomatis keluar setelah 50 paket yang cocok (mencegah pengisian disk yang tidak terkendali).
- `-w /tmp/cap.pcap`: Menulis frame biner mentah ke disk tanpa decoding ASCII yang mahal (tidak ada overhead packet-drop).
- `'host 192.0.2.10 and (tcp port 443 or icmp)'`: Filter BPF kutipan tunggal dikompilasi ke bytecode kernel.

#### E. Analisis Keputusan Rekayasa
- **Selalu gunakan `-w` pada server produksi yang sibuk:** Decoding paket ke `stdout` melalui SSH lambat dan menyebabkan `packets dropped by kernel`; lebih buruk lagi, menangkap lalu lintas SSH *melalui* sesi SSH yang Anda lihat menciptakan putaran umpan balik tanpa batas kecuali jika disaring (`not port 22`)!
- **Rotasi ring-buffer untuk pengambilan yang lama:** Gunakan `-C 100 -W 10` (10 file berputar masing-masing 100 MB) sehingga disk tidak pernah terisi.

#### F. Semantik Input/Output
- Bendera TCP dalam keluaran `tcpdump`: `[S]` (`SYN`), `[S.]` (`SYN-ACK`), `[.]` (`ACK`), `[P.]` (`PSH-ACK`), `[F.]` (`FIN-ACK`), `[R]` / `[R.]` (`RST`).

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
$ tcpdump -nn -r /tmp/cap.pcap
12:00:01.000100 IP 10.3.0.10.54322 > 10.3.0.20.8080: Flags [S], seq 1000, win 64240, options [mss 1460,sackOK,TS val 123 ecr 0,nop,wscale 7], length 0
12:00:01.000145 IP 10.3.0.20.8080 > 10.3.0.10.54322: Flags [S.], seq 5000, ack 1001, win 65160, options [mss 1460,sackOK,TS val 456 ecr 123,nop,wscale 7], length 0
12:00:01.000160 IP 10.3.0.10.54322 > 10.3.0.20.8080: Flags [.], ack 1, win 502, length 0
```

*(Catatan: Secara default `tcpdump` mencetak nomor urut/ack relatif setelah jabat tangan kecuali `-S` dilewati!)*

#### H. Variasi & Contoh Kontra
- **Hanya menangkap paket TCP SYN atau RST:** `sudo tcpdump -nn -i any 'tcp[tcpflags] & (tcp-syn|tcp-rst) != 0'`
- **Contoh tandingan (Tanda kurung tanpa tanda kutip di Bash):** Menjalankan `tcpdump host 10.0.0.1 and (port 80 or port 443)` tanpa tanda kutip akan memicu `bash: syntax error near unexpected token '('`. Selalu ekspresi BPF kutipan tunggal.

#### I. Verifikasi & Pemecahan Masalah
- Selalu periksa ringkasan keluar: `50 packets captured / 0 packets dropped by kernel`. Tetesan yang bukan nol berarti Anda harus menggunakan `-w` atau mengencangkan filter BPF.

#### J. Penemuan & Transfer
- `man 7 pcap-filter` untuk tata bahasa BPF lengkap; `tshark -r cap.pcap -Y 'tcp.analysis.retransmission'` untuk analisis L4/L7 yang mendalam.

---

## 8. Bahasa Konfigurasi

### 1. Kernel Transport Tuning: `/etc/sysctl.d/*.conf` — Karakter & Level Semantik

```ini
# /etc/sysctl.d/99-tcp-tuning.conf
net.core.somaxconn = 4096
net.ipv4.tcp_max_syn_backlog = 8192
net.ipv4.tcp_congestion_control = bbr
net.core.default_qdisc = fq
net.ipv4.tcp_tw_reuse = 1
```

- **Aturan leksikal tingkat karakter:**
  - `.` (titik): Memetakan langsung ke hierarki direktori `/proc/sys/` (`net.core.somaxconn` $\to$ `/proc/sys/net/core/somaxconn`).
  - `=` : Pemisah nilai kunci (spasi di sekitar `=` bersifat opsional dan dipangkas).
  - `#` atau `;`: Komentar baris.
  - **Kunci multinilai:** Bilangan bulat yang dipisahkan spasi (`net.ipv4.tcp_rmem = 4096 131072 6291456`).
- **Perilaku & prioritas semantik:**
  - `systemd-sysctl` membaca `/usr/lib/sysctl.d/*.conf`, `/run/sysctl.d/*.conf`, dan `/etc/sysctl.d/*.conf` dalam **urutan leksikografis** (`99-*.conf` menggantikan `10-*.conf`).
  - Terapkan saat runtime melalui `sudo sysctl --system` atau `sudo sysctl -p /etc/sysctl.d/99-tcp-tuning.conf`.
  - **Mode Kegagalan:** Pengaturan `tcp_congestion_control = bbr` sebelum modul kernel `tcp_bbr` dimuat gagal jika `CONFIG_TCP_CONG_BBR` bersifat modular (`modprobe tcp_bbr` terlebih dahulu).

### 2. Filter Penangkap BPF (`tcpdump`) vs. Filter Tampilan Wireshark
| Aspek | Filter Tangkap (`libpcap` / BPF) | Filter Tampilan (`Wireshark` / `tshark`) |
| :--- | :--- | :--- |
| **Saat Diterapkan** | Di dalam kernel *sebelum* menyalin ke ruang pengguna | Ruang pengguna *setelah* penangkapan, selama pembedahan |
| **Sintaks** | `host 10.0.0.1 and (tcp port 443 or udp port 53)` | `ip.addr == 10.0.0.1 && (tcp.port == 443 || udp.port == 53)` |
| **Bitmask Offset Byte** | `tcp[tcpflags] & tcp-syn != 0` (`&` bitwise DAN, perbandingan `!=`) | `tcp.flags.syn == 1` |
| **Kemampuan** | Cepat; Hanya offset L2–L4 | Diseksi L7 dalam (`http.request.method == "POST"`, `tls.handshake.type == 1`, `tcp.analysis.retransmission`) |

---

## 9. Instalasi dan Implementasi

- **Debian / Ubuntu:** `sudo apt update && sudo apt install -y iproute2 tcpdump tshark` (`ss` ada di `iproute2`).
- **RHEL / Rocky / AlmaLinux:** `sudo dnf install -y iproute tcpdump wireshark-cli`.
- **Pengambilan Non-root (Praktik Terbaik):** Daripada menjalankan GUI Wireshark sebagai `root`, tambahkan pengguna Anda ke grup `wireshark` (`sudo usermod -aG wireshark $USER`) sehingga `dumpcap` berjalan dengan kemampuan file `CAP_NET_RAW,CAP_NET_ADMIN` minimal.

---

## 10. Verifikasi dan Validasi

| Periksa | Perintah | Indikator Sehat (Kriteria Validasi) | Indikator Kegagalan |
| :--- | :--- | :--- | :--- |
| **Layanan Mendengarkan** | `ss -tulnp` | Daemon terikat pada `0.0.0.0:port` atau `[::]:port` | Terikat ke `127.0.0.1` (tidak dapat dijangkau dari jarak jauh) |
| **Kemacetan TCP & RTT** | `ss -tin dst 192.0.2.10` | `bbr` atau `cubic`, `rtt` rendah, `retrans:0/0` | `retrans` tinggi atau `cwnd` diciutkan menjadi `1–2` |
| **Terima Penurunan Antrian** | `nstat -az TcpExtListenOverflows TcpExtListenDrops` | Keduanya counter `0` | Peningkatan bukan nol (meningkatkan `somaxconn` / pekerja aplikasi) |
| **Jabat Tangan 3 Arah** | `tcpdump -ni any -c 3 'tcp[tcpflags] & tcp-syn != 0'` | Urutan `[S]`, `[S.]`, `[.]` selesai | `[S]` berulang tanpa `[S.]`, atau `[R.]` langsung |

---

## 11. Pemecahan masalah

### Metode Diagnostik Rekayasa Terstruktur 10 Langkah (Transportasi & Soket)
1. **Tentukan Gejalanya:** Koneksi ditolak (instan), koneksi habis (hang), atau terhenti di tengah streaming/throughput lambat?
2. **Verifikasi Pendengar Lokal (`ss -tulnp`):** Konfirmasikan bahwa daemon adalah `LISTEN` pada IP yang diharapkan (`0.0.0.0` vs `127.0.0.1`) dan port.
3. **Centang Saturasi Antrean Terima:** Di `ss -ltn`, bandingkan `Recv-Q` vs `Send-Q` dan centang `nstat -az TcpExtListenOverflows`.
4. **Tangkap Jabat Tangan (`tcpdump -nn -i <if>`):**
   - `SYN` terkirim, langsung `RST-ACK` (`[R.]`) $\to$ Port ditutup (tidak ada pendengar) atau firewall aktif `REJECT`.
   - `SYN` terkirim, percobaan ulang `SYN` berulang (`0s, 1s, 3s, 7s`) tanpa balasan $\to$ Firewall senyap `DROP` atau lubang hitam perutean.
   - `SYN` $\to$ `SYN-ACK` $\to$ tidak ada `ACK` $\to$ Perutean asimetris atau firewall klien.
5. **Diagnosis Stall Mid-Connection (`ZeroWindow`):** Cari `win 0` di `tcpdump` atau `Recv-Q` tinggi di `ss -tn`; menunjukkan aplikasi penerima diblokir (kunci disk/DB/CPU) dan tidak memanggil `recv()`.
6. **Diagnosis Kehilangan Paket:** Cari `3 dup ACKs` + Fast Retransmit atau `RTO` backoff eksponensial di `tcpdump`, dan `retrans` di `ss -tin`.
7. **Periksa Kebocoran `CLOSE_WAIT`:** `ss -s` atau `ss -tan state close-wait` — jumlah yang bertambah menunjukkan aplikasi lupa `close()`.
8. **Periksa `TIME_WAIT` / Kehabisan Port Ephemeral:** Jika koneksi keluar gagal dengan `EADDRNOTAVAIL`, periksa jumlah `ss -s` `timewait` vs `sysctl net.ipv4.ip_local_port_range`.
9. **Periksa BDP & Batas Buffer:** Pada link bandwidth tinggi RTT tinggi, periksa `ss -tin` untuk `cwnd` dan `wscale`, dan verifikasi `net.ipv4.tcp_rmem` maks.
10. **Remediasi & Validasi:** Perbaiki pengikatan pendengar/firewall/aplikasi `close()`/buffer, lalu verifikasi ulang jabat tangan yang bersih dan tidak ada transmisi ulang.

---

## 12. Keamanan

- **Mitigasi Banjir SYN:** Aktifkan `net.ipv4.tcp_syncookies = 1` (mengkodekan status koneksi ke `SYN-ACK` ISN menggunakan SipHash sehingga memori kernel nol dialokasikan hingga klien mengembalikan `ACK` yang valid).
- **Pengacakan Port & Urutan Ephemeral:** Linux menggunakan SipHash untuk pembuatan ISN (RFC 6528) untuk mencegah spoofing/pembajakan TCP buta.
- **Pengambilan Paket dengan Hak Istimewa Terkecil:** Jangan pernah menjalankan `wireshark` sebagai `root`; menangkap ke `.pcap` di server produksi menggunakan `tcpdump -w` (dengan rotasi file `-C` dan file maks `-W`) dan menganalisis secara offline di stasiun kerja.

---

## 13. Rekayasa Lanjutan

- **Ukuran BDP (Produk Penundaan Bandwidth):** Pada tautan `10 Gbps` dengan `50 ms` RTT:
  $$\text{BDP} = \frac{10 \times 10^9\text{ bps} \times 0.05\text{ s}}{8\text{ bits/byte}} = 62.5\text{ MB}$$
  Linux default `tcp_rmem` max (`6 MB`) membatasi throughput aliran tunggal menjadi $6\text{ MB} / 0.05\text{ s} = 960\text{ Mbps}$! Menaikkan `net.ipv4.tcp_rmem` dan `tcp_wmem` maks ke `67108864` (64 MB) + `net.core.rmem_max`/`wmem_max` membuka kecepatan aliran tunggal penuh 10 Gbps.
- **Kelelahan Port Singkat pada Proksi:** Proksi terbalik yang terhubung ke satu backend `IP:port` dibatasi oleh `ip_local_port_range` (~28.000 port) jika semua koneksi berbagi satu IP sumber. Mitigasi dengan pengumpulan koneksi HTTP, beberapa port/IP backend, atau `IP_BIND_ADDRESS_NO_PORT` (`SO_REUSEADDR`).

---

## 14. Laboratorium Praktik: Pemeriksaan Status Soket, Pengambilan `tcpdump`, dan Injeksi Kesalahan `RST` / `Drop`

1. **Tujuan Pembelajaran:** Menangkap jabat tangan 3 arah TCP dan transfer data di namespace, memeriksa `ss -tin`, dan mendiagnosis port tertutup `RST` vs. firewall senyap `DROP`.
2. **Pengetahuan yang Diperlukan:** D1, D2, `ss`, `tcpdump`.
3. **Lingkungan yang Diperlukan:** Host Linux dengan `iproute2`, `tcpdump`, `python3` (atau `nc`), `nftables`.
4. **Topologi:** `[ns-cli (10.3.0.10/24)] <---> [ns-srv (10.3.0.20/24)]`
5. **Rencana Pengalamatan:** `ns-cli`: `10.3.0.10/24`; `ns-srv`: `10.3.0.20/24`.
6. **Kondisi Awal:** Bersihkan namespace.
7. **Tugas:**
   ``` pesta
   sudo ip netns tambahkan ns-cli && sudo ip netns tambahkan ns-srv
   sudo ip link tambahkan v-cli ketik dan nama rekan v-srv
   sudo ip link set v-cli netns ns-cli && sudo ip link set v-srv netns ns-srv
   sudo ip netns exec ns-cli ip addr tambahkan 10.3.0.10/24 dev v-cli
   sudo ip netns exec ns-cli ip link atur v-cli up
   sudo ip netns exec ns-srv ip addr tambahkan 10.3.0.20/24 dev v-srv
   sudo ip netns exec ns-srv ip link set v-srv up

# Mulai pendengar TCP pada port 8080 di ns-srv
   sudo ip netns exec ns-srv python3 -m http.server 8080 &
   # Mulai tcpdump di latar belakang
   sudo ip netns exec ns-srv tcpdump -nn -i v-srv -w /tmp/d3_lab.pcap &
   TCPDUMP_PID=$!
   tidur 1
   sudo ip netns exec ns-cli curl -s http://10.3.0.20:8080 >/dev/null
   sudo bunuh $TCPDUMP_PID
   ```
8. **Perilaku yang Diharapkan:** `tcpdump -nn -r /tmp/d3_lab.pcap` menampilkan `[S]`, `[S.]`, `[.]`, `HTTP GET`, `[F.]`, `[F.]`, `[.]`.
9. **Perintah Verifikasi:**
   ``` pesta
   sudo ip netns exec ns-srv ss -tulnp
   tcpdump -nn -r /tmp/d3_lab.pcap
   ```
10. **Skenario Kegagalan (Injeksi Kesalahan — Port Tertutup `RST` vs. Silent Firewall Drop):**
    - Tes 1 (Port Tertutup): `sudo ip netns exec ns-cli curl -v http://10.3.0.20:9999` $\to$ langsung `Connection refused` (`[R.]` dikembalikan oleh kernel `ns-srv`).
    - Tes 2 (Silent Drop): Blokir port 8080 di `ns-srv`:
      `sudo ip netns exec ns-srv nft add table inet f && sudo ip netns exec ns-srv nft add chain inet f in '{ type filter hook input priority 0; }' && sudo ip netns exec ns-srv nft add rule inet f in tcp dport 8080 drop`
      Jalankan `curl --connect-timeout 5 http://10.3.0.20:8080` $\to$ hang dengan transmisi ulang `SYN` (`[S]` pada 0s, 1s, 3s) hingga batas waktu habis!
11. **Panduan Mengatasi Masalah Sistematis:** Bandingkan output `tcpdump` dari Tes 1 (`RST, ACK` instan) vs Tes 2 (`SYN` berulang dengan backoff eksponensial dan balasan nol).
12. **Pembersihan dan Pemulihan:**
    ``` pesta
    sudo pkill -f "http.server 8080" || benar
    sudo ip netns del ns-cli && sudo ip netns del ns-srv
    rm -f /tmp/d3_lab.pcap
    ```
13. **Eksperimen Lebih Lanjut:** Gunakan `ss -tin` selama transfer besar `iperf3` atau `dd | nc` antara `ns-cli` dan `ns-srv` untuk melihat `cwnd` dan `rtt` berevolusi secara real time.

---

## 15. Penilaian

| Tingkat | Perintah Evaluasi |
| :--- | :--- |
| **Level 1 (Ingat)** | Nyatakan ukuran header TCP dan UDP minimum dan daftar 3 paket jabat tangan TCP. |
| **Level 2 (Pemahaman)** | Jelaskan perbedaan antara `CLOSE_WAIT` dan `TIME_WAIT`, dan sisi koneksi mana yang masuk ke masing-masingnya. |
| **Tingkat 3 (Aplikasi)** | Tulis perintah `ss` untuk menampilkan semua soket TCP `ESTABLISHED` ke port 443 dengan metrik kemacetan internal/RTT, dan perintah `tcpdump` untuk menangkap hanya paket TCP `SYN` atau `RST` di `eth0`. |
| **Level 4 (Analisis)** | Dengan adanya tangkapan yang menunjukkan paket `TCP ZeroWindow` berulang dari server database, isolasikan apakah yang menjadi penghambat adalah jaringan, kernel, atau proses database. |
| **Level 5 (Arsitektur)** | Hitung ukuran buffer `tcp_rmem`/`tcp_wmem` yang diperlukan untuk tautan WAN 40 Gbps dengan RTT 80 ms dan berikan alasan untuk memilih BBR dibandingkan CUBIC. |

---

## 16. Referensi

- **RFC 768:** *Protokol Datagram Pengguna (UDP)* (1980)
- **RFC 793 / RFC 9293:** *Protokol Kontrol Transmisi (TCP)* (1981/2022)
- **RFC 2018:** *Opsi Pengakuan Selektif TCP (SACK)* (1996)
- **RFC 5681:** *Kontrol Kemacetan TCP* (2009)
- **RFC 6335:** *Prosedur IANA untuk Nomor Port* (2011)
- **RFC 7323:** *Ekstensi TCP untuk Kinerja Tinggi (Penskalaan Jendela & Stempel Waktu)* (2014)
- **RFC 9438:** *CUBIC untuk Jaringan Cepat dan Jarak Jauh* (2023)
- **Halaman manual Linux:** `ss(8)`, `tcpdump(8)`, `pcap-filter(7)`, `tcp(7)`, `socket(7)`
- **Dokumentasi Kernel Linux:** `Documentation/networking/ip-sysctl.rst`
