---
i18n:
  source: lks-2026/milestones/m02-network-fundamentals.md
  source_hash: 34b0af4deca7
  status: translated
---

# Milestone 02: Dasar-Dasar Jaringan & Inspeksi Paket Linux

## A. Tujuan Pembelajaran

Pada akhir pencapaian ini, Anda akan dapat:

1. Hitung alamat jaringan IPv4, alamat siaran, rentang host yang dapat digunakan, dan subnet mask menggunakan aritmatika biner dan notasi CIDR.
2. Enkapsulasi Trace Layer 2 (Ethernet, MAC, ARP) dan Layer 3/4 (IPv4, ICMP, TCP, UDP, port, soket) dan aliran paket kernel Linux.
3. Jelaskan bagaimana antarmuka jaringan Linux (`ens18`–`ens21`), cache tetangga ARP, tabel perutean (`FIB`), dan resolusi stub DNS (`/etc/resolv.conf`, `/etc/hosts`) beroperasi di jembatan `vmbr1`–`vmbr4`.
4. Lakukan analisis diagnostik 10 bagian lengkap menggunakan `ip`, `ss`, `ping`, `tcpdump`, dan `traceroute`.

---

## B.Prasyarat

- Penyelesaian **Milestone 00** dan **Milestone 01** (6 VM Debian 12 terpasang pada `vmbr1` `INT-MGMT`, `vmbr2` `NET-WAN`, `vmbr3` `NET-INT`, dan `vmbr4` `NET-DMZ`).
- Pemahaman dasar bilangan biner dan heksadesimal.

---

## C. Landasan Konseptual

### Tumpukan Enkapsulasi TCP/IP

Data yang dikirim oleh aplikasi dibungkus dalam header di setiap lapisan saat aplikasi tersebut turun ke tumpukan jaringan kernel:

```text
+-------------------------------------------------------------------+
| L7 Application : HTTP / DNS / SSH Payload                         |
+-------------------------------------------------------------------+
| L4 Transport   : TCP (Src/Dst Port, Seq, Ack, Flags) or UDP       |
+-------------------------------------------------------------------+
| L3 Network     : IPv4 (Src IP, Dst IP, TTL, Protocol=6/17/1)      |
+-------------------------------------------------------------------+
| L2 Data Link   : Ethernet II (Dst MAC, Src MAC, EtherType=0x0800) |
+-------------------------------------------------------------------+
```


### Subnet Biner & CIDR

Alamat IPv4 adalah **bilangan bulat tak bertanda tangan 32-bit** yang ditulis dalam empat oktet (`a.b.c.d`, masing-masing 8 bit). **Awalan CIDR** (`/24`, `/26`, `/30`) menentukan berapa banyak bit awal yang membentuk **ID Jaringan**; bit `32 - prefix` yang tersisa membentuk **ID Host**.

Contoh: `10.0.1.10/24` (`int-mail.nusantara.id` pada `vmbr3` / `NET-INT`)
- **Alamat**: `00001010.00000000.00000001.00001010` (`10.0.1.10`)
- **Netmask (`/24`)**: `11111111.11111111.11111111.00000000` (`255.255.255.0`)
- **ID Jaringan** (`IP AND Mask`): `10.0.1.0` (semua bit host `0`)
- **Siaran** (`IP OR ~Mask`): `10.0.1.255` (semua bit host `1`)
- **Host yang Dapat Digunakan**: `2^(32-24) - 2 = 254` (`10.0.1.1` – `10.0.1.254`)

| CIDR | Subnet Masker | Bit Tuan Rumah | Jumlah IP | Host yang Dapat Digunakan | Penggunaan LKS 2026 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `/24` | `255.255.255.0` | 8 | 256 | 254 | `INT-MGMT` (`vmbr1`: `172.20.0.0/24`), `NET-WAN` (`vmbr2`: `200.200.200.0/24`), `NET-INT` (`vmbr3`: `10.0.1.0/24`), `NET-DMZ` (`vmbr4`: `10.0.2.0/24`), `VPN` (`10.0.10.0/24`) |
| `/25` | `255.255.255.128` | 7 | 128 | 126 | Subnet departemen terpisah |
| `/26` | `255.255.255.192` | 6 | 64 | 62 | VLAN server kecil |
| `/30` | `255.255.255.252` | 2 | 4 | 2 | Uplink router titik-ke-titik |

### L2 vs. L3 Penerusan & Gerbang Default

- **Subnet yang sama**: Jika `(DstIP AND Mask) == (SrcIP AND Mask)`, host menyelesaikan MAC `DstIP` secara langsung melalui **ARP** (`EtherType 0x0806`) dan mengirimkan frame Ethernet langsung ke `DstMAC` (misalnya, `web-lb` `10.0.2.10` berbicara dengan `web-01` `10.0.2.11` dan `vmbr4` `NET-DMZ`).
- **Subnet berbeda**: Host memeriksa tabel peruteannya, memilih **gateway default** (`0.0.0.0/0 via 10.0.1.254`), menyelesaikan **MAC gateway** melalui ARP, dan mengirimkan frame dengan `DstMAC = Gateway_MAC` dan `DstIP = Remote_IP`. **Alamat IP tetap end-to-end; Alamat MAC berubah pada setiap lompatan Layer 3.**

### TCP vs. UDP & Soket

- **TCP (Protokol 6)**: Berorientasi koneksi (jabat tangan 3 arah: `SYN` -> `SYN-ACK` -> `ACK`), aliran byte terurut dan andal, kontrol aliran/kemacetan.
- **UDP (Protokol 17)**: Datagram tanpa koneksi, header minimal 8-byte, latensi rendah (digunakan oleh DNS, NTP, OpenVPN).
- **Socket**: Titik akhir kernel yang diidentifikasi oleh 5-tupel `(proto, src_ip, src_port, dst_ip, dst_port)` (atau `(proto, local_ip, local_port)` untuk soket `LISTEN`).

---

## D. Mekanisme Internal

### 1. Aliran Paket Kernel Linux (`sk_buff`)

Di dalam kernel Linux, setiap paket dibungkus dalam `struct sk_buff` (`skb`):
1. **Ingress**: VirtIO NIC menerima frame ke dalam buffer ring RX -> memunculkan softirq NAPI (`NET_RX_SOFTIRQ`) -> driver mengalokasikan `skb`.
2. **L2/L3 Demux**: Kernel memeriksa `EtherType` (`0x0800` IPv4, `0x0806` ARP). Paket IPv4 masukkan `ip_rcv()` -> Netfilter `PREROUTING` -> **Keputusan Perutean** (`ip_route_input_noref()`).
3. **Pengiriman Lokal vs. Pengiriman Depan**:
   - Jika `DstIP` milik antarmuka lokal -> `ip_local_deliver()` -> `INPUT` -> soket TCP/UDP menerima buffer -> userspace `recv()`/`read()`.
   - Jika tidak -> `FORWARD` (hanya jika `ip_forward=1`) atau drop.
4. **Egress**: Userspace `send()` -> TCP/UDP -> `ip_queue_xmit()` -> Pencarian perutean -> `OUTPUT` -> `POSTROUTING` -> **ARP Neighbor Lookup** (`neigh_resolve_output()`): jika MAC tidak diketahui, kernel mengantri `skb` dan mengirimkan siaran Permintaan ARP (`ff:ff:ff:ff:ff:ff`) -> cincin NIC TX.

### 2. Urutan Resolusi DNS (`/etc/nsswitch.conf`)

Saat aplikasi memanggil `getaddrinfo("web-lb.nusantara.id", ...)`, `glibc` membaca `/etc/nsswitch.conf`:
`hosts: files dns`
1. `files` : Cek `/etc/hosts` terlebih dahulu.
2. `dns`: Mengirim kueri UDP port 53 ke entri `nameserver` di `/etc/resolv.conf`.

---

## E. Arsitektur

```mermaid
sequenceDiagram
    participant App as "Client App (int-mail: 10.0.1.10)"
    participant Kern as "Linux Kernel Stack"
    participant ARP as "ARP / Neighbor Cache"
    participant GW as "Gateway (fw: 10.0.1.254)"

    App->>Kern: connect(10.0.2.10:80)
    Kern->>Kern: FIB Lookup: 10.0.2.10 -> default via 10.0.1.254 dev ens19
    Kern->>ARP: Lookup MAC for 10.0.1.254
    alt MAC not cached
        ARP->>GW: ARP Request: Who has 10.0.1.254? (DstMAC ff:ff:ff:ff:ff:ff)
        GW-->>ARP: ARP Reply: 10.0.1.254 is at 52:54:00:aa:bb:01
    end
    Kern->>GW: TCP SYN (SrcIP=10.0.1.10, DstIP=10.0.2.10, DstMAC=fw_ens19_MAC)
```


---

## F. Primitif Pemrosesan Paket dan Transport
Mendiagnosis kegagalan komunikasi jaringan menuntut pemahaman mekanisme yang mengatur header frame dan tabel soket kernel:
- **Pengalamatan Link Perangkat Keras (`MAC Address`)**: Pengidentifikasi perangkat keras Layer 2 IEEE 802 48-bit (`52:54:00:12:34:56`). Alamat MAC mengatur pengiriman frame secara eksklusif di dalam satu domain siaran lokal (seperti bridge Ethernet atau VLAN), dan diganti pada setiap lompatan router Layer 3.
- **Classless Inter-Domain Routing (`CIDR`)**: Notasi awalan standar (`/24`, `/28`) yang menggantikan kelas IPv4 historis yang kaku. Mask CIDR menentukan batas yang tepat antara awalan perutean jaringan dan bit pengidentifikasi host di dalam alamat IP.
- **Address Resolution Protocol (`ARP`)**: Protokol link-layer (`RFC 826`) yang menyelesaikan alamat IPv4 Layer 3 menjadi alamat MAC fisik Layer 2. Kernel menyimpan cache pasangan yang diselesaikan di dalam Tabel Tetangga (`ip neighbor`), membuang entri basi secara otomatis.
- **Internet Control Message Protocol (`ICMP`)**: Protokol kontrol dan diagnostik (`RFC 792`) yang berlapis di atas IP. ICMP menyampaikan umpan balik termasuk keterjangkauan jaringan (`Echo Request/Reply`), batas hop habis (`Time Exceeded`), dan penemuan jalur MTU (`Destination Unreachable: Fragmentation Needed`).
- **Endpoint Soket Kernel (`Socket`)**: Titik akhir komunikasi dalam kernel yang mengikat kunci aliran 5-tuple (protokol, IP sumber, port sumber, IP tujuan, port tujuan) ke deskriptor file proses yang dialokasikan, diperiksa via `ss -tulpn`.
- **Alokasi Port Ephemeral**: Port sumber keluar dinamis yang ditetapkan oleh stack IP kernel (`32768`–`60999` yang diatur oleh `/proc/sys/net/ipv4/ip_local_port_range`) memastikan koneksi klien simultan ke port layanan jarak jauh yang sama tidak mengalami tabrakan soket.

---

## G. Anatomi Komando

Setiap perintah diagnostik jaringan utama dianalisis di **10 Bagian Pedagogi Perintah (A–J)**.

### Perintah 1: `ip` (Antarmuka Netlink, Alamat, Tetangga & Kontrol Rute)

#### A. Masalah & Motivasi
`net-tools` lama (`ifconfig`, `route`, `arp`) menggunakan panggilan `ioctl()` usang yang menyembunyikan alamat IP sekunder, tabel perutean kebijakan, dan detail VRF/namespace. `ip` menanyakan dan mengubah status jaringan Netlink aktif kernel Linux secara langsung dan atom.

#### B. Identitas Perintah
- **Biner**: `/usr/sbin/ip` (bagian dari paket `iproute2` di Debian dan RHEL).
- **Mekanisme**: Berkomunikasi dengan kernel melalui soket `AF_NETLINK` (`NETLINK_ROUTE`).
- **Hak Istimewa**: Operasi baca (`show`, `get`) tidak memiliki hak istimewa; mutasi (`add`, `del`, `set`) memerlukan `root` (`CAP_NET_ADMIN`).

#### C. Tata Bahasa Sintaksis

```text
ip [OPTIONS] OBJECT { COMMAND | help }
ip [-br] [-4|-6] addr show [dev DEV]
ip route { show | get <IP> | add <PREFIX> via <GW> dev <DEV> }
ip neigh { show | flush dev <DEV> }
```


#### D. Penjelasan Token demi Token

```bash
ip -br -4 addr show dev ens19 && ip route get 10.0.2.10
```


| Token / Karakter | Kategori | Arti & Efek Shell/Kernel |
| :--- | :--- | :--- |
| `ip` | Biner | Memanggil `/usr/sbin/ip`. |
| `-br` | Bendera Sedunia | Output tabel singkat (nama antarmuka, status operasi, alamat dalam satu baris). |
| `-4` | Bendera Keluarga | Membatasi kueri Netlink ke `AF_INET` (IPv4), menekan kekacauan tautan-lokal IPv6. |
| `addr show` | Objek + Aksi | Kueri `RTM_GETADDR` untuk alamat yang ditetapkan. |
| `dev ens19` | Filter Perangkat | Memfilter keluaran ke antarmuka `ens19`. |
| `&&` | Operator Cangkang | Menjalankan `ip route get` hanya jika `ip addr show` keluar dari `0`. |
| `route get 10.0.2.10` | Permintaan FIB | Menjalankan pencarian FIB kernel aktual (`RTM_GETROUTE`) untuk `10.0.2.10`, mencetak `dev` keluar yang tepat, gateway `via`, dan IP `src`. |

#### E. Analisis Keputusan Rekayasa
- **Mengapa `ip route get <IP>` dan bukan `ip route show`?**: `ip route show` hanya mencantumkan tabel `main`; `ip route get` mengevaluasi perutean kebijakan `ip rule`, kecocokan awalan terpanjang, dan pemilihan alamat sumber—memberi tahu Anda apa yang *sebenarnya akan dilakukan* oleh kernel.
- **Mengapa `-4`?**: Memfokuskan pemecahan masalah pada IPv4 tanpa menutupi alamat `fe80::`.

#### F. Semantik I/O
- **Stdout**: Tabel antarmuka/alamat/rute/tetangga yang diformat.
- **Stderr**: Kesalahan Netlink (`Cannot find device "ens19"`, `RTNETLINK answers: Network is unreachable`).
- **Kode Keluar**: `0` jika berhasil; `1` pada kesalahan sintaksis/argumen; `2` pada kesalahan kernel Netlink.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
ip -br -4 addr show
ip route get 10.0.2.10
```

Diharapkan pada `int-mail`: `ens18 UP 172.20.0.11/24`, `ens19 UP 10.0.1.10/24`, dan `10.0.2.10 via 10.0.1.254 dev ens19 src 10.0.1.10`.

#### H. Variasi & Contoh Kontra
- **Periksa cache ARP**: `ip neigh show dev ens19` (`REACHABLE`, `STALE`, `INCOMPLETE`, `FAILED`).
- **Contoh tandingan**: Menjalankan `ip addr add 10.0.1.10/24 dev ens19` tanpa memperbarui `/etc/network/interfaces` langsung berfungsi di RAM tetapi **hilang saat reboot**.

#### I. Verifikasi & Pemecahan Masalah
- Jika `ip link show dev ens19` kekurangan `LOWER_UP` (menunjukkan `NO-CARRIER`), periksa status jembatan Proxmox/TAP (`link_down=1`).

#### J. Penemuan & Transfer
-`man ip`, `man ip-address`, `man ip-route`, `ip route help`

---

### Perintah 2: `ss` (Statistik Soket melalui `NETLINK_SOCK_DIAG`)

#### A. Masalah & Motivasi
Ketika layanan menolak koneksi, Anda perlu mengetahui *segera* apakah suatu proses terikat ke IP/port yang diharapkan (`0.0.0.0:22` vs `127.0.0.1:22`) dan seberapa penuh simpanan pendengaran `Recv-Q` / `Send-Q`-nya. `ss` menggantikan `netstat` yang tidak digunakan lagi, membaca struktur soket kernel secara langsung melalui Netlink alih-alih menguraikan `/proc/net/tcp` secara perlahan.

#### B. Identitas Perintah
- **Biner**: `/usr/bin/ss` (bagian dari `iproute2`).
- **Mekanisme**: Kueri `AF_NETLINK` (`NETLINK_SOCK_DIAG` / `tcp_diag` / `udp_diag`).
- **Hak Istimewa**: Daftar soket tidak memiliki hak istimewa; `-p` (PID/nama proses) memerlukan `root` (`sudo`) untuk membaca `/proc/<pid>/fd/` dari proses pengguna lain.

#### C. Tata Bahasa Sintaksis

```text
ss [OPTIONS] [state STATE] [FILTER_EXPRESSION]
```


#### D. Penjelasan Token demi Token

```bash
sudo ss -tulnp state listening '( sport = :22 or sport = :9000 )'
```


| Token / Karakter | Kategori | Arti & Efek Shell/Kernel |
| :--- | :--- | :--- |
| `ss` | Biner | Memanggil `/usr/bin/ss`. |
| `-t` / `-u` | Bendera Protokol | Sertakan soket TCP (`-t`) dan UDP (`-u`). |
| `-l` | Bendera Negara | Tampilkan soket `LISTEN` saja. |
| `-n` | Bendera Numerik | Cetak port/IP numerik (lewati pencarian `/etc/services` dan PTR DNS). |
| `-p` | Bendera Proses | Selesaikan proses kepemilikan (`users:(("sshd",pid=...,fd=3))`). |
| `state listening` | Filter Negara | Memfilter soket dalam status `TCP_LISTEN`. |
| `'...'` | Kutipan Tunggal | **Melindungi `(`, `)`, `=`, `:`, dan spasi dari ekspansi subkulit/globbing Bash.** |
| `sport = :9000` | Filter Ekspresi | Cocok dengan port lokal/sumber `9000` (`:` mengawali nomor port dalam tata bahasa filter `ss`). |

#### E. Analisis Keputusan Rekayasa
- **Mengapa `-n`?**: Tanpa `-n`, `ss` melakukan pemblokiran pencarian DNS PTR dan `/etc/services`, memperlambat output dan menyembunyikan port non-standar di belakang nama layanan.
- **Mengapa filternya diberi tanda kutip tunggal?**: `(` yang tidak diberi tanda kutip memicu kesalahan sintaksis Bash (`syntax error near unexpected token '('`).

#### F. Semantik I/O
- **Stdout**: Kolom `Netid`, `State`, `Recv-Q`, `Send-Q`, `Local Address:Port`, `Peer Address:Port`, `Process`.
- **Kode Keluar**: `0` jika berhasil; `1`–`255` pada sintaks filter tidak valid.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
sudo ss -tulnp
```

Diharapkan: `sshd` mendengarkan di `0.0.0.0:22` dan `[::]:22`.

#### H. Variasi & Contoh Kontra
- **Koneksi yang terjalin**: `ss -tnp state established`
- **Contoh tandingan**: Menjalankan `ss -tlpn` *tanpa* `sudo` karena `lksadmin` menghilangkan kolom `users:(...)` untuk daemon milik `root` seperti `sshd`.

#### I. Verifikasi & Pemecahan Masalah
- Jika `Local Address:Port` menunjukkan `127.0.0.1:9000` dan bukan `0.0.0.0:9000`, host jarak jauh di `vmbr1` (`INT-MGMT`) tidak dapat terhubung.

#### J. Penemuan & Transfer
- `man ss`, `ss --help`

---

### Perintah 3: `ping` (Kemampuan Jangkauan Gema ICMP & Diagnostik RTT)

#### A. Masalah & Motivasi
Sebelum melakukan debug pada protokol lapisan yang lebih tinggi (DNS, HTTP, SSH), teknisi harus memverifikasi kemampuan jangkauan IP dua arah Lapisan 3 dasar dan mengukur latensi bolak-balik/kehilangan paket. `ping` mengirimkan paket `ICMP Echo Request` (`Type 8`) dan mengukur respons `ICMP Echo Reply` (`Type 0`).

#### B. Identitas Perintah
- **Biner**: `/usr/bin/ping` (dari `iputils-ping` di Debian dan RHEL).
- **Mekanisme**: Membuka soket ICMP (`SOCK_DGRAM` `IPPROTO_ICMP` atau `SOCK_RAW`), menyetel `TTL`, dan mengukur cap waktu kernel/monotonik.

#### C. Tata Bahasa Sintaksis

```text
ping [-c COUNT] [-I IFACE_OR_IP] [-W TIMEOUT_SEC] [-s SIZE] <DESTINATION>
```


#### D. Penjelasan Token demi Token

```bash
ping -c 4 -I ens19 -W 2 10.0.2.11
```


| Token / Karakter | Kategori | Arti & Efek Shell/Kernel |
| :--- | :--- | :--- |
| `ping` | Biner | Memanggil `/usr/bin/ping`. |
| `-c 4` | Hitung Bendera | Mengirimkan tepat 4 Permintaan Gema dan keluar (penting dalam skrip/lab; default di Linux tidak terbatas). |
| `-I ens19` | Ikatan Antarmuka | Mengikat soket ke `ens19` (`SO_BINDTODEVICE`) sehingga lalu lintas tidak dapat meninggalkan `ens18` (`MGMT`) secara tidak sengaja. |
| `-W 2` | Bendera Batas Waktu | Menunggu paling lama 2 detik untuk setiap balasan. |
| `10.0.2.11` | IP sasaran | Alamat IPv4 tujuan (`web-01` di `NET-DMZ`). |

#### E. Analisis Keputusan Rekayasa
- **Mengapa `-I ens19` pada host multi-home?**: Menjamin Anda menguji jalur bidang data (`vmbr3`/`vmbr4`) daripada membocorkannya ke `vmbr1` (`INT-MGMT`).

#### F. Semantik I/O
- **Stdout**: `icmp_seq` per paket, `ttl`, `time=X ms`, dan ringkasan statistik packet-loss/RTT.
- **Kode Keluar**: `0` jika >= 1 balasan diterima; `1` jika 0 balasan diterima (kerugian 100%); `2` pada kegagalan resolusi DNS atau soket/antarmuka tidak valid.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
ping -c 2 -I ens19 10.0.2.11
```

Yang diharapkan: `2 packets transmitted, 2 received, 0% packet loss`, `ttl=64` (subnet yang sama) atau `ttl=63` (dirutekan melalui `fw`).

#### H. Variasi & Contoh Kontra
- **Pengujian MTU DF-bit**: `ping -M do -s 1472 -c 2 10.0.2.11` (menguji MTU 1500 byte tanpa fragmentasi: `1472 + 20 IP + 8 ICMP = 1500`).
- **Contoh tandingan**: Menghilangkan `-c` di dalam skrip non-interaktif akan membuat skrip hang selamanya hingga dimatikan.

#### I. Verifikasi & Pemecahan Masalah
- `From <local_ip> icmp_seq=1 Destination Host Unreachable` -> Lokal **Kegagalan ARP** (Layer 2).
- `100% packet loss` tanpa kesalahan ICMP -> Firewall senyap terjatuh atau rute kembali hilang.

#### J. Penemuan & Transfer
- `man ping`, `ping -h`

---

### Perintah 4: `tcpdump` (Kernel `AF_PACKET` + BPF Wire Sniffer)

#### A. Masalah & Motivasi
Ketika paket menghilang di antara dua VM, `ping` hanya memberi tahu Anda *bahwa* paket tersebut gagal—bukan *di mana* atau *mengapa* (MAC salah, VLAN/jembatan salah, balasan ARP hilang, atau firewall drop). `tcpdump` menangkap frame Ethernet mentah langsung di batas cincin NIC kernel.

#### B. Identitas Perintah
- **Biner**: `/usr/bin/tcpdump` (menggunakan `libpcap`).
- **Mekanisme**: Membuka soket `AF_PACKET` (`SOCK_RAW`) dan mengkompilasi ekspresi filter ke dalam bytecode **cBPF** yang dilampirkan melalui `setsockopt(SO_ATTACH_FILTER)` sehingga paket yang tidak cocok dibuang ke dalam kernel sebelum disalin ke ruang pengguna.
- **Hak Istimewa**: Membutuhkan `root` (`CAP_NET_RAW`).

#### C. Tata Bahasa Sintaks

```text
tcpdump [-i IFACE] [-nn] [-e] [-c COUNT] [-w FILE.pcap] ['BPF_FILTER']
```


#### D. Penjelasan Token demi Token

```bash
sudo tcpdump -i ens19 -nn -e -c 10 'icmp or (tcp port 9000)'
```


| Token / Karakter | Kategori | Arti & Efek Shell/Kernel |
| :--- | :--- | :--- |
| `sudo tcpdump` | Biner + Priv | Membuka soket mentah `AF_PACKET` dengan `CAP_NET_RAW`. |
| `-i ens19` | Antarmuka | Menangkap di `ens19` (gunakan `-i any` pada `fw` multi-homed untuk menonton semua antarmuka melalui tangkapan matang Linux). |
| `-nn` | Bendera Numerik | Menonaktifkan resolusi **keduanya** IP-ke-DNS (`-n`) dan port-ke-nama layanan (`-nn`). |
| `-e` | Bendera Lapisan Tautan | Mencetak header Ethernet Lapisan 2 (Source MAC, Dest MAC, EtherType `0x0800`/`0x0806`). |
| `-c 10` | Batas Hitung | Berhenti dengan bersih setelah menangkap 10 paket yang cocok. |
| `'icmp or (tcp port 9000)'` | Filter BPF yang dikutip | Tanda kutip tunggal melindungi `(` `)` dan spasi dari Bash; `libpcap` mengkompilasi ini ke dalam instruksi kernel BPF. |

#### E. Analisis Keputusan Rekayasa
- **Mengapa `-nn`?**: Mencegah `tcpdump` membuat kueri DNS PTR sendiri pada port 53 saat Anda mencoba men-debug lalu lintas jaringan!
- **Mengapa `-e`?**: Penting untuk membuktikan apakah bingkai dikirim ke `ff:ff:ff:ff:ff:ff` (siaran), MAC rekan (L2), atau MAC gateway `fw` (L3).

#### F. Semantik I/O
- **Stdout**: Ringkasan paket yang didekodekan dengan stempel waktu (atau file biner `.pcap` saat `-w` digunakan).
- **Stderr**: Mengambil header (`listening on ens19, link-type EN10MB...`) dan ringkasan akhir `packets captured / received by filter / dropped by kernel`.
- **Kode Keluar**: `0` pada penyelesaian pengambilan bersih; bukan nol pada sintaks BPF yang tidak valid atau antarmuka yang hilang.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
sudo tcpdump -i ens19 -nn -e -c 4 'arp or icmp'
```

Diharapkan: Menampilkan `ARP, Request who-has ...` / `ARP, Reply ...` dan `ICMP echo request` / `ICMP echo reply` dengan MAC yang tepat.

#### H. Variasi & Contoh Kontra
- **Simpan dan putar ulang**: `sudo tcpdump -i ens19 -w /tmp/cap.pcap` lalu `tcpdump -r /tmp/cap.pcap -nn -e`.
- **Contoh tandingan**: Menjalankan `tcpdump -i any -e` menggunakan header matang Linux `SLL` (tidak ada pasangan Ethernet Src/Dst MAC lengkap seperti yang disediakan `-i ens19`).

#### I. Verifikasi & Pemecahan Masalah
- Periksa hitungan `dropped by kernel` saat keluar; jika bukan nol, kencangkan filter BPF atau tulis paket mentah dengan `-w`.

#### J. Penemuan & Transfer
-`man tcpdump`, `man pcap-filter`

---

### Perintah 5: `traceroute` (Penemuan Jalur Hop-by-Hop TTL-Kedaluwarsa)

#### A. Masalah & Motivasi
Dalam topologi multi-homed (`INT` -> `fw` -> `DMZ` / `WAN`), sebuah paket mungkin meninggalkan host tetapi dialihkan ke bidang yang salah (`MGMT` `172.20.0.0/24` bukannya `NET-INT` `10.0.1.0/24`). `traceroute` mengungkapkan setiap lompatan router Layer 3 di sepanjang jalurnya.

#### B. Identitas Perintah
- **Biner**: `/usr/bin/traceroute` (paket `traceroute` di Debian/RHEL).
- **Mekanisme**: Mengirim probe yang dimulai dengan IPv4 `TTL=1`, menambahkan `TTL` sebesar `1` untuk setiap hop. Setiap router Layer 3 mengurangi `TTL`; ketika `TTL` mencapai `0`, router menjatuhkan paket dan mengembalikan `ICMP Time Exceeded` (`Type 11, Code 0`).

#### C. Tata Bahasa Sintaks

```text
traceroute [-n] [-I|-T] [-m MAX_HOPS] [-w WAIT_SEC] <DESTINATION>
```


#### D. Penjelasan Token demi Token

```bash
traceroute -n -I -m 15 200.200.200.100
```


| Token / Karakter | Kategori | Arti & Efek Shell/Kernel |
| :--- | :--- | :--- |
| `traceroute` | Biner | Memanggil `/usr/bin/traceroute`. |
| `-n` | Bendera Numerik | Mencetak alamat IP mentah alih-alih pencarian DNS PTR yang lambat. |
| `-I` | Bendera Penyelidikan ICMP | Menggunakan probe `ICMP Echo Request` alih-alih port UDP tinggi default (`33434+`), yang sering kali dijatuhkan oleh firewall secara diam-diam. |
| `-m 15` | TTL Maks | Berhenti setelah 15 lompatan, bukan 30. |
| `200.200.200.100` | IP sasaran | Tujuan (`client.nusantara.id` pada `vmbr2` `NET-WAN`). |

#### E. Analisis Keputusan Rekayasa
- **Mengapa `-I` atau `-T -p 443`?**: Probe UDP default (`33434+`) sering diblokir oleh kebijakan pelepasan default `nftables`, sehingga menghasilkan bintang `* * *` bahkan ketika jalurnya berfungsi. `-I` (ICMP) atau `-T` (TCP SYN) cocok dengan lalu lintas yang diizinkan.

#### F. Semantik I/O
- **Stdout**: Nomor hop, IP router, dan 3 pengukuran RTT dalam milidetik (`1 10.0.1.254 0.312 ms ...`).
- **Kode Keluar**: `0` setelah selesai; bukan nol pada opsi yang tidak valid atau kesalahan DNS/soket.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
traceroute -n -I -m 5 10.0.2.10
```

Diharapkan (setelah Milestone 03): Hop 1 = `10.0.1.254` (`fw`), Hop 2 = `10.0.2.10` (`web-lb`).

#### H. Variasi & Contoh Kontra
- **Traceroute TCP**: `sudo traceroute -n -T -p 80 10.0.2.10` (menguji jalur melalui firewall stateful yang mengizinkan HTTP).
- **Contoh tandingan**: Melihat `* * *` dalam satu hop tidak selalu berarti hilangnya paket—ini bisa berarti router menghentikan pembuatan `ICMP Time Exceeded` atau firewall memblokir protokol probe.

#### I. Verifikasi & Pemecahan Masalah
- Jika Hop 1 menunjukkan `172.20.0.x`, lalu lintas bocor ke `vmbr1` (`INT-MGMT`) karena gateway default yang salah dikonfigurasi pada `ens18`.

#### J. Penemuan & Transfer
- `man traceroute`, `mtr` (gabungan terus menerus `ping` + `traceroute`).

---

## H. Anatomi Konfigurasi

### 1. Konfigurasi Jaringan Statis Debian: `/etc/network/interfaces`

#### Anatomi Tingkat Karakter
Pada VM Debian 12 (contoh `int-mail`), `ifupdown` membaca `/etc/network/interfaces`:

```text
auto lo
iface lo inet loopback

auto ens18
iface ens18 inet static
    address 172.20.0.11/24
# INT-MGMT plane (no default gateway here; data plane owns default gw)

auto ens19
iface ens19 inet static
    address 10.0.1.10/24
    gateway 10.0.1.254
    dns-nameservers 10.0.1.10
    dns-search nusantara.id
```


| Karakter / Token | Peran Leksikal | Aturan & Jebakan yang Tepat |
| :--- | :--- | :--- |
| `#` | Komentar | Komentar baris; diabaikan ke `\n`. |
| Indentasi (4 spasi / `\t`) | Lingkup Stanza | Melampirkan `address`, `gateway`, `dns-*` ke blok `iface` sebelumnya. |
| `/` di `10.0.1.10/24` | Awalan CIDR | Memisahkan alamat IPv4 dari panjang bit subnet mask (`24` = `255.255.255.0`). |
| `-` di `dns-nameservers` | Opsi Tanda Hubung | Diteruskan sebagai variabel lingkungan `IF_DNS_NAMESERVERS` ke kait `/etc/network/if-up.d/`. |

#### Anatomi Tingkat Semantik
- **Parser Lifecycle**: `networking.service` memanggil `ifup -a` saat boot. `ifup` mem-parsing bait, memanggil `ip addr add` / `ip link set up` / `ip route add default via ...`, dan menjalankan skrip kait di `/etc/network/if-up.d/`.
- **Cakupan & Prioritas**: Setiap bait `iface` mengonfigurasi satu antarmuka. **Aturan penting**: Hanya **satu** perintah `gateway` yang boleh ada di seluruh file (`ens19`, jangan pernah `ens18` `INT-MGMT`).
- **Validasi & Waktu Proses**: Uji sintaksis dengan `sudo ifup --no-act ens19`; terapkan perubahan dengan `sudo ifdown ens19 && sudo ifup ens19` (hindari `systemctl restart networking` melalui SSH jika `ens18` sedang digunakan).
- **Keamanan**: Menjaga `ens18` (`INT-MGMT`) tanpa gateway mencegah kebocoran lalu lintas data plane ke jaringan manajemen/penilaian.

##### Bedah Rekayasa Petunjuk demi Petunjuk (`/etc/network/interfaces`)

1. **`auto ens18` dan `auto ens19`**
   - **Apa yang dikontrol:** Memberi tahu `ifup -a` untuk mengaktifkan kedua antarmuka secara otomatis saat boot.
   - **Mengapa dua antarmuka:** Pada arsitektur 6-VM kita, setiap VM memisahkan lalu lintas manajemen dari data plane. `ens18` tersambung ke `vmbr1` (`172.20.0.0/24`), sedangkan `ens19` tersambung ke data plane `vmbr3` (`10.0.1.0/24`) atau `vmbr4` (`10.0.2.0/24`).

2. **`address 172.20.0.11/24` (ens18) vs `address 10.0.1.10/24` (ens19)**
   - **Apa yang dikontrol:** Menetapkan alamat IP statis dan panjang prefiks jaringan.
   - **Perhitungan subnet:** `/24` menghasilkan netmask `255.255.255.0` (256 alamat IP total, 254 alamat host yang dapat dipakai).
   - **Batas subnet:** Pada `172.20.0.0/24`, alamat jaringan adalah `172.20.0.0`, broadcast adalah `172.20.0.255`. Pada `10.0.1.0/24`, alamat jaringan adalah `10.0.1.0`, broadcast adalah `10.0.1.255`.

3. **`gateway 10.0.1.254` (hanya di ens19!)**
   - **Apa yang dikontrol:** Memasang rute default `0.0.0.0/0 via 10.0.1.254 dev ens19` ke dalam kernel.
   - **ATURAN ROUTING ASIMETRIS KRITIS:** Jangan pernah menaruh `gateway` pada `ens18`! Jika Anda menulis `gateway 172.20.0.1` di `ens18` dan `gateway 10.0.1.254` di `ens19`, kernel akan membuat dua rute default yang bertentangan. Lalu lintas menuju WAN atau kembali ke klien eksternal akan keluar lewat `ens18` ke jaringan manajemen, merusak pelacakan status koneksi TCP di firewall `fw.nusantara.id`!

4. **`dns-nameservers 10.0.1.10` dan `dns-search nusantara.id`**
   - **Apa yang dikontrol:** Saat hook `resolvconf` atau `ifupdown` dijalankan, nilai-nilai ini mengisi berkas `/etc/resolv.conf`.
   - **Makna operasional:** Semua kueri DNS diarahkan ke server DNS lokal `int-mail` di `10.0.1.10`. Pengaturan `search nusantara.id` memungkinkan resolusi nama pendek (misalnya, `ping web-lb` otomatis mencari `web-lb.nusantara.id`).

---

#### Variasi Bermakna & Pemecahan Masalah

- **Pengujian tanpa memutus koneksi:** Jalankan `sudo ip addr add 10.0.1.99/24 dev ens19` untuk menguji alamat IP sekunder alternatif tanpa mengedit `/etc/network/interfaces`.
- **Verifikasi Default Gateway:** Jalankan `ip route show | grep default` untuk memastikan hanya ada satu rute default dan rute tersebut mengarah ke `10.0.1.254` atau `10.0.2.254`.

| Cuplikan Konfigurasi Rusak | Jenis Kegagalan Persis | Gejala Diagnostik / Pesan Galat yang Teramati | Akar Masalah & Perbaikan Tepat |
| :--- | :--- | :--- | :--- |
| `gateway 172.20.0.1` pada `ens18` | Routing Asimetris / Pembuangan Paket | Paket balasan ke WAN atau DMZ gagal; firewall membuang paket sebagai `ct state invalid`. | Adanya dual default gateway. Solusi: Hapus baris `gateway` dari `ens18`. |
| Awalan `/24` hilang pada `address 10.0.1.10` | Netmask Menjadi Bawaan `/32` | Tidak dapat menjangkau gateway `10.0.1.254` (`Network is unreachable`). | Perintah `iproute2` modern menganggap IP tanpa CIDR sebagai host tunggal `/32`. Solusi: Selalu sertakan `/24`. |

### 2. Pemetaan Nama Host Statis: `/etc/hosts`

#### Anatomi Tingkat Karakter

```text
127.0.0.1       localhost
172.20.0.12     fw.nusantara.id fw
172.20.0.11     int-mail.nusantara.id int-mail
172.20.0.13     web-lb.nusantara.id web-lb
172.20.0.14     web-01.nusantara.id web-01
172.20.0.15     web-02.nusantara.id web-02
172.20.0.16     client.nusantara.id client
```


| Karakter / Token | Peran Leksikal | Arti |
| :--- | :--- | :--- |
| Spasi Putih (` ` / `\t`) | Pembatas Kolom | Memisahkan `<IP>`, `<canonical-FQDN>`, dan `<aliases...>` opsional. |
| `.` | Pemisah Label DNS | Bentuk FQDN (`fw.nusantara.id`). |
| `#` | Komentar | Segala sesuatu setelah `#` pada satu baris diabaikan. |

#### Anatomi Tingkat Semantik
- **Diutamakan**: Dikendalikan oleh `/etc/nsswitch.conf` (`hosts: files dns`). `files` (`/etc/hosts`) dikonsultasikan **sebelum** DNS (`bind9`), menjadikannya ideal untuk nama bootstrap `INT-MGMT`—dan jebakan klasik jika entri lama menimpa data DNS yang diperbarui nanti!

---

## I. Implementasi Terpandu

### Pelajaran 1: Menetapkan `INT-MGMT` Statis & IP Data-Plane di VM `101`–`105`

1. **Memahami**: Pertahankan `ens18` (`vmbr1` `INT-MGMT`: `172.20.0.11`–`.16/24`) tanpa gateway default sehingga lalu lintas pesawat data menggunakan `ens19` (`NET-INT`/`NET-DMZ`/`NET-WAN`).
2. **Implementasikan**: Konfigurasikan `/etc/network/interfaces` di:
   - `int-mail` (`101`): `ens18` (`vmbr1`) `172.20.0.11/24`, `ens19` (`vmbr3` `NET-INT`) `10.0.1.10/24` (gw `10.0.1.254`)
   - `web-lb` (`102`): `ens18` (`vmbr1`) `172.20.0.13/24`, `ens19` (`vmbr4` `NET-DMZ`) `10.0.2.10/24` (gw `10.0.2.254`)
   - `web-01` (`103`): `ens18` (`vmbr1`) `172.20.0.14/24`, `ens19` (`vmbr4` `NET-DMZ`) `10.0.2.11/24` (gw `10.0.2.254`)
   - `web-02` (`104`): `ens18` (`vmbr1`) `172.20.0.15/24`, `ens19` (`vmbr4` `NET-DMZ`) `10.0.2.12/24` (gw `10.0.2.254`)
   - `client` (`105`): `ens18` (`vmbr1`) `172.20.0.16/24`, `ens19` (`vmbr2` `NET-WAN`) `200.200.200.100/24` (gw `200.200.200.254`)
   *(Catatan: `fw.nusantara.id` (`100`) dikonfigurasi di Milestone 03.)*
3. **Verifikasi**:
   ```bash
   ip -br -4 addr show
   ip route show
   ```

### Pelajaran 2: Amati ARP & ICMP pada Wire dengan `tcpdump`

1. **Implementasi**: Pada `web-lb` (`10.0.2.10`), bersihkan cache ARP dan ambil ARP + ICMP sambil melakukan ping ke `web-01` (`10.0.2.11`):
   ```bash
   sudo ip neigh flush dev ens19
   sudo tcpdump -i ens19 -nn -e -c 6 'arp or icmp' &
   ping -c 2 -I ens19 10.0.2.11
   ```
2. **Amati**: Dua frame pertama adalah `ARP, Request who-has 10.0.2.11 tell 10.0.2.10` (siaran `ff:ff:ff:ff:ff:ff`) dan `ARP, Reply 10.0.2.11 is-at <MAC>`, diikuti oleh 4 frame Permintaan/Balasan Gema ICMP.
3. **Verifikasi**: `ip neigh show dev ens19` menunjukkan `10.0.2.11 lladdr <MAC> REACHABLE`.

### Pelajaran 3: Periksa Soket Mendengarkan dengan `ss`

1. **Implementasikan**: Di `web-01`, mulai pendengar TCP sementara dengan `nc -l -p 9000 &` dan periksa:
   ```bash
   sudo ss -tlpn '( sport = :22 or sport = :9000 )'
   ```
2. **Perhatikan**: `LISTEN 0 1 0.0.0.0:9000 0.0.0.0:* users:(("nc",pid=...,fd=3))`. Bunuh `nc` sesudahnya (`pkill nc`).

---

## J. Verifikasi

- `ip -br -4 addr` menunjukkan `ens18` (`172.20.0.x/24`) dan `ens19` yang diharapkan di setiap VM.
- `ping -c 2 -I ens19 10.0.2.11` dari `web-lb` (`10.0.2.10`) berhasil dengan `< 1 ms` RTT.
- `ip neigh show` mengonfirmasi entri MAC `REACHABLE` pada segmen Layer 2 yang sama (`vmbr4` `NET-DMZ`).
- `sudo ss -tulnp` menunjukkan `sshd` mendengarkan di `0.0.0.0:22` dan `[::]:22`.

---

## K. Injeksi Kegagalan

1. **Kesalahan 1 (Subnet Mask Salah)**: Ubah mask `web-02` (`10.0.2.12`) dari `/24` menjadi `/30` (`255.255.255.252`, mencakup `10.0.2.12`–`10.0.2.15`). Perhatikan bahwa `10.0.2.10` (`web-lb`) sekarang berada di luar subnet `web-02` `/30`, jadi `web-02` menghentikan ARPing untuk `web-lb` secara langsung dan mencoba merutekan melalui gateway (`10.0.2.254`).
2. **Kesalahan 2 (IP Duplikat)**: Tetapkan sementara `10.0.2.11/24` ke `web-02` (`sudo ip addr add 10.0.2.11/24 dev ens19`) dan amati osilasi ARP / kehilangan paket dengan `sudo tcpdump -i ens19 -nn arp`.

---

## L. Pemecahan Masalah

1. **Tentukan gejala**: Host A tidak dapat menghubungi Host B.
2. **Periksa status tautan**: `ip link show dev ens19` (`LOWER_UP` ada? `NO-CARRIER`?).
3. **Periksa IP & mask**: `ip -4 addr show dev ens19` (verifikasi CIDR `/24` cocok dengan rekannya).
4. **Periksa tabel perutean**: `ip route get <dst_ip>` (apakah menggunakan `ens19` atau `ens18`?).
5. **Periksa ARP**: `ip neigh show` (`INCOMPLETE` atau `FAILED` menunjukkan ketidakcocokan L2/bridge).
6. **Sniff wire**: `sudo tcpdump -i ens19 -nn -e 'host <dst_ip>'` (apakah paket keluar? apakah balasan kembali?).
7. **Periksa soket lokal**: `sudo ss -tulnp` (apakah layanan benar-benar mendengarkan di `0.0.0.0` vs `127.0.0.1`?).
8. **Periksa DNS**: `dig +short web-lb.nusantara.id` vs `ping <raw-IP>` (mengisolasi kegagalan DNS vs IP).
9. **Periksa firewall**: `sudo nft list ruleset` (pastikan tidak ada aturan drop lokal).
10. **Remediasi & verifikasi**: Perbaiki mask/bridge/gateway, uji ulang `ping` dan `ss`.

---

## M. Periksa Pengetahuan

1. **Level 1**: Apa alamat jaringan dan alamat siaran `10.0.2.75/26`?
   - *Jawab*: Jaringan `10.0.2.64`, Siaran `10.0.2.127` (ukuran blok 64, `.65`–`.126` dapat digunakan).
2. **Level 2**: Mengapa `ip route get` memberikan jawaban yang lebih andal dibandingkan membaca `ip route show` secara manual?
   - *Jawaban*: `ip route get` mengeksekusi pencarian FIB kernel aktual termasuk aturan perutean kebijakan (`ip rule`), pencocokan awalan terpanjang, dan pemilihan IP sumber.
3. **Level 3**: Di `sudo tcpdump -i ens19 -nn -e 'icmp'`, apa yang diungkapkan `-e` yang dihilangkan secara default?
   - *Jawaban*: Alamat MAC sumber/tujuan Lapisan 2 Ethernet dan EtherType (`0x0800`/`0x0806`).
4. **Level 4**: `ping 10.0.2.11` gagal dengan `Destination Host Unreachable` dari IP lokal *sendiri* Anda (`From 10.0.2.10 icmp_seq=1 Destination Host Unreachable`). Lapisan apa yang gagal?
   - *Jawaban*: Lapisan 2 / ARP! Kernel lokal mengirimkan Permintaan ARP pada subnet lokal dan tidak menerima Balasan ARP.
5. **Level 5**: Mengapa host dengan **dua** gateway `default` (`0.0.0.0/0` pada `ens18` `INT-MGMT` `172.20.0.0/24` dan `ens19` `NET-DMZ` `10.0.2.0/24`) merupakan rekayasa kritis kesalahan?
   - *Jawaban*: Salah satu rute membayangi rute lainnya atau pemilihan ECMP/metrik mengirimkan lalu lintas bidang data keluar antarmuka manajemen, menyebabkan perutean asimetris dan melewati `fw.nusantara.id`.

---

## N. Tantangan Praktis

Mengingat blok `/24` `10.0.50.0/24`, subnet menjadi 4 subnet yang sama (`/26`):
1. Cantumkan ID Jaringan, IP pertama yang dapat digunakan, IP terakhir yang dapat digunakan, dan alamat Siaran untuk keempat subnet.
2. Pada `web-lb` (`10.0.2.10`), ambil `ping` ke `10.0.2.11` (`web-01`) menggunakan `tcpdump -w /tmp/icmp.pcap`, lalu baca kembali dengan `tcpdump -r /tmp/icmp.pcap -nn -e` dan identifikasi MAC sumber/tujuan dan TTL IP yang tepat.

---

## O. Kriteria Penerimaan

- [ ] `ens18` (`vmbr1` `INT-MGMT` `172.20.0.x/24`) dan `ens19` (`NET-INT`/`NET-DMZ`/`NET-WAN`) dikonfigurasi secara statis pada VM `101`–`105` tanpa gateway default duplikat.
- [ ] `ip neigh` menunjukkan tetangga `REACHABLE` L2 dalam `NET-DMZ` (`web-lb`, `web-01`, `web-02`).
- [ ] Anda dapat menangkap dan mendekode paket ARP, ICMP, dan TCP menggunakan `tcpdump -nn -e`.

---

## P. Bacaan Lebih Lanjut

- RFC 791 (IPv4), RFC 792 (ICMP), RFC 826 (ARP), RFC 4632 (CIDR)
- Halaman Linux `man`: `ip(8)`, `ip-route(8)`, `ss(8)`, `tcpdump(1)`, `ping(8)`, `traceroute(8)`, `interfaces(5)`
- Dokumentasi Jaringan Kernel Linux: `https://docs.kernel.org/networking/`
