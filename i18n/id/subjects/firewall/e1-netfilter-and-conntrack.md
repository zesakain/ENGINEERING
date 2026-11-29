---
i18n:
  source: subjects/firewall/e1-netfilter-and-conntrack.md
  source_hash: 228af23abd81
  status: translated
---

# E1: Kerangka Netfilter Linux dan Pelacakan Koneksi

> **Metadata Modul**  
> **Domain**: E — Linux Firewall dan Pemrosesan Paket  
> **Prasyarat**: Dasar-Dasar Jaringan Linux (OSI/TCP-IP, `iproute2`, tabel perutean, namespace jaringan)  
> **Sistem Sasaran**: Kernel Linux 5.15+ / 6.x; Debian 13/12, Ubuntu 22.04/24.04, RHEL 9 / Rocky Linux 9  
> **Status**: Selesai

---

## 1. Pendahuluan dan Definisi Masalah

Setiap host Linux yang mengekspos layanan jaringan atau merutekan paket antar antarmuka harus membuat keputusan deterministik untuk setiap frame yang tiba di Kartu Antarmuka Jaringan (NIC) atau dihasilkan oleh soket lokal: haruskah kernel **menerima**, **menjatuhkan**, **meneruskan**, atau **menulis ulang** (misalnya, Terjemahan Alamat Jaringan) paket itu?

Untuk memahami mengapa hal ini harus ada di dalam kernel, pertimbangkan apa yang terjadi tanpa kerangka pemrosesan paket dalam kernel:

1. **Titik buta tingkat aplikasi**: Jika kontrol akses diserahkan kepada daemon ruang pengguna individual (seperti `sshd` atau `nginx` yang memeriksa `getpeername()`), soket mentah, lalu lintas kontrol ICMP, protokol yang ditangani kernel, dan port tertutup akan tetap terkena pemindaian dan spoofing.
2. **Lalu lintas transit tidak pernah mencapai ruang pengguna**: Ketika host Linux bertindak sebagai router atau gateway (`ip_forward = 1`), paket yang diteruskan masuk ke satu NIC, berkonsultasi dengan Kernel Forwarding Information Base (FIB), dan keluar dari NIC lain sepenuhnya dalam konteks kernel softirq. Tidak ada soket ruang pengguna yang memilikinya.
3. **Kemacetan peralihan konteks**: Menarik setiap paket melintasi batas kernel/ruang pengguna melalui antarmuka `AF_PACKET` atau `TUN/TAP` memaksa penyalinan memori dan peralihan konteks penjadwal per paket, sehingga menurunkan throughput jauh sebelum laju saluran multi-gigabit.

Kerangka kerja **Netfilter** memecahkan ketiga masalah tersebut dengan menyematkan lima kait intersepsi yang terdefinisi dengan baik langsung ke tumpukan protokol IPv4, IPv6, ARP, dan jembatan kernel Linux. Subsistem kernel—terutama `nf_tables` (`nftables`), `x_tables` (`iptables`), dan `nf_conntrack` (pelacakan koneksi)—mendaftarkan fungsi panggilan balik di hook ini untuk memeriksa, melacak, memotong, atau melepaskan paket di dalam kernel tanpa menyalin payload ke ruang pengguna.

### Alternatif dan Konteks Arsitektur

| Mekanisme | Lapisan Eksekusi | Kekuatan Utama | Pengorbanan Utama |
| :--- | :--- | :--- | :--- |
| **Filter Bersih (`nf_tables` + `nf_conntrack`)** | Tumpukan Kernel L3/L4 (`ip_rcv`, `ip_forward`, dll.) | Pelacakan stateful yang kaya, NAT, integrasi perutean, pembaruan kebijakan atom | Overhead alokasi `sk_buff` per paket sebesar 10 juta+ pps |
| **BSD `pf` / `ipfw`** | Tumpukan kernel FreeBSD/OpenBSD | Sintaks tabel/set bersih (terinspirasi langsung `nftables`) | Tidak tersedia di Linux |
| **eBPF / XDP (`AF_XDP`, `tc-bpf`)** | Driver NIC RX ring (XDP) atau masuk/keluar `tc` | Menghilangkan banjir DDoS *sebelum* alokasi `sk_buff` (puluhan juta pps) | Tidak memiliki status `nf_conntrack` bawaan kecuali secara eksplisit dihubungkan melalui `bpf_ct_*` kfuncs |
| **DPDK/VPP** | Driver mode polling ruang pengguna (kernel bypass) | Pemrosesan paket kecepatan saluran alat 40–400 Gbps | Melewati perutean kernel, `ss`, `tcpdump`, dan perkakas Linux standar |

---

## 2. Sejarah dan Terminologi

### 2.1 Evolusi Penyaringan Paket Linux

Pemfilteran paket Linux berevolusi dalam empat generasi arsitektur berbeda, masing-masing memecahkan hambatan struktural pendahulunya:

| Generasi | Era Kernel | Kerangka | Keterbatasan Arsitektur Terpecahkan |
| :--- | :--- | :--- | :--- |
| **1** | Linux 1.1 (1994) | `ipfwadm` | Diporting dari BSD `ipfw`; pemfilteran khusus IPv4 tanpa kewarganegaraan dengan semantik tanda yang canggung. |
| **kedua** | Linux 2.2 (1999) | `ipchains` | Memperkenalkan rantai `input`, `output`, dan `forward`, namun tetap tanpa kewarganegaraan dan melibatkan NAT/menyamar dengan aturan pemfilteran. |
| **ketiga** | Linux 2.4 (2001) | **Netfilter + `iptables`** | Rusty Russell memisahkan kait intersepsi paket (Netfilter) dari mesin kebijakan (`iptables`) dan memperkenalkan pelacakan koneksi stateful (`ip_conntrack`, kemudian `nf_conntrack`). |
| **4** | Linux 3.13+ (2014) | **Netfilter + `nftables`** | Mengganti traversal aturan $O(N)$ linier `iptables` dan penggantian blob non-atom dengan VM bytecode berbasis register dalam kernel (`nf_tables`), keluarga `inet` terpadu, set/peta asli, dan transaksi Netlink atom. |

### 2.2 Mekanisme Inti Inspeksi Paket

- **Netfilter**: Infrastruktur hook dalam kernel (`net/netfilter/`) yang memungkinkan subsistem kernel mendaftarkan callback pada titik tetap dalam traversal paket. Netfilter *bukan* `iptables` atau `nftables`; itu adalah pipa pengait yang mendasari keduanya.
- **`sk_buff` (`skb`)**: *Socket Buffer*, struktur data kernel dasar (`struct sk_buff` di `include/linux/skbuff.h`) mewakili satu paket dan metadatanya (antarmuka ingress, protokol, `skb->mark`, penunjuk conntrack `skb->_nfct`) saat bergerak melalui tumpukan.
- **NAPI (API Baru)**: Mekanisme mitigasi interupsi Linux untuk driver NIC. Saat memuat paket, driver menonaktifkan IRQ perangkat keras per paket dan melakukan polling pada cincin RX dalam batch terbatas di dalam `NET_RX_SOFTIRQ`.
- **Ring Buffer (RX/TX Ring)**: Cincin deskriptor DMA melingkar yang digunakan bersama antara perangkat keras NIC dan driver kernel, menunjuk ke buffer paket yang telah dialokasikan sebelumnya di RAM.
- **Pelacakan Koneksi (`nf_conntrack`)**: Subsistem Netfilter yang memelihara tabel hash dalam kernel dari aliran jaringan aktif sehingga firewall dapat membedakan koneksi `NEW` dari lalu lintas balik `ESTABLISHED` atau `RELATED`.
- **5-Tuple**: `(L4 Protocol, Source IP, Source Port, Destination IP, Destination Port)`—kunci utama yang mengidentifikasi aliran searah; `nf_conntrack` menyimpan tupel **asli** dan tupel **balasan** per aliran.
- **Ekspektasi (`nf_conntrack_expect`)**: Entri prediktif berumur pendek yang dibuat oleh Application Layer Gateway (ALG / conntrack helper) ketika saluran kontrol menegosiasikan port data sekunder (misalnya, FTP `PASV`), yang memungkinkan aliran sekunder tersebut diklasifikasikan sebagai `RELATED`.

---

## 3. Dasar-dasar

### 3.1 Penyaringan Stateless vs. Stateful

Filter paket **stateless** memeriksa setiap paket secara terpisah hanya menggunakan header yang terlihat dalam paket tunggal tersebut (IP sumber/tujuan, protokol, port, tanda TCP).

Pertimbangkan apa yang terjadi ketika stasiun kerja internal (`10.0.0.5`) membuka koneksi HTTPS ke `1.1.1.1:443` melalui firewall stateless:
1. Paket keluar: `10.0.0.5:54321 -> 1.1.1.1:443 (TCP SYN)`.
2. Paket pengembalian: `1.1.1.1:443 -> 10.0.0.5:54321 (TCP SYN-ACK)`.

Karena filter stateless tidak memiliki memori `SYN` keluar, mengizinkan pengembalian `SYN-ACK` akan memaksa administrator untuk menulis aturan masuk yang mengizinkan **semua** paket dengan `sport 443` ke `dport 1024-65535`. Seorang penyerang di internet dapat dengan mudah membuat paket dengan port sumber `443` untuk menyelidiki port internal yang tinggi. Untuk TCP, memeriksa tanda `ACK` (`!SYN && ACK`) mengurangi sebagian hal ini, namun **UDP tidak memiliki tanda jabat tangan sama sekali**—pemfilteran UDP tanpa status tidak dapat membedakan balasan DNS asli dari pemeriksaan UDP masuk yang tidak diminta ke port `54321`.

Filter paket **stateful** (`nf_conntrack`) menghilangkan titik buta ini dengan mencatat setiap aliran aktif dalam memori kernel:
1. `SYN` keluar membuat entri aliran yang belum dikonfirmasi (`NEW` / `SYN_SENT`).
2. Saat `SYN-ACK` yang kembali tiba, `nf_conntrack` melakukan hash pada 5 tupelnya, menemukan tupel balasan yang cocok, dan mentransisikan alur ke `ESTABLISHED`.
3. Aturan tunggal di bagian atas rantai (`ct state established,related accept`) mengizinkan semua lalu lintas balik yang sah, sementara paket masuk yang tidak diminta ke port sementara tidak memiliki entri yang cocok dan dibuang.

| Dimensi | Pemfilteran Tanpa Kewarganegaraan | Pemfilteran Stateful (`nf_conntrack`) |
| :--- | :--- | :--- |
| **Jejak Memori** | $O(1)$ per paket (tanpa tabel alur) | $O(N)$ sebanding dengan aliran bersamaan (~320 byte/entri dalam lempengan yang tidak dapat ditukar) |
| **Biaya CPU per Paket** | Mengevaluasi rantai aturan penuh per paket | Pencarian hash jalur cepat + kecocokan `established,related` awal tunggal |
| **Lalu Lintas Kembali UDP / ICMP** | Membutuhkan bukaan port sementara yang lebar | Secara otomatis melacak keadaan semu melalui batas waktu yang dapat dikonfigurasi |
| **Perutean Asimetris** | Bekerja dengan lancar (tidak memerlukan memori aliran) | Rusak jika `SYN` dan `SYN-ACK` melintasi firewall yang berbeda (kecuali disinkronkan melalui `conntrackd` atau dikecualikan melalui `notrack`) |
| **Ketahanan DoS** | Kebal terhadap kelelahan tabel negara | Rentan terhadap `nf_conntrack: table full` di bawah banjir SYN/UDP kecuali disetel |

### 3.2 Status Pelacakan Koneksi

Netfilter mengklasifikasikan setiap paket yang dilacak ke dalam salah satu dari lima keadaan logis (diekspos melalui `ct state` di `nftables` atau `-m conntrack --ctstate` di `iptables`):

1. **`NEW`**: Paket memulai aliran yang belum ada dalam tabel hash conntrack (misalnya, TCP `SYN` awal atau datagram UDP pertama dari kueri DNS).
   - *Kehalusan penting*: Secara default di Linux (`net.netfilter.nf_conntrack_tcp_loose = 1`), **paket TCP apa pun** tanpa entri koneksi yang ada—bahkan `ACK` atau `FIN` tunggal—membuat entri `NEW`. Firewall ketat menyetel `nf_conntrack_tcp_loose = 0` atau secara eksplisit mewajibkan `tcp flags & (fin|syn|rst|ack) == syn` di `ct state new`.
2. **`ESTABLISHED`**: Paket termasuk dalam aliran yang telah melihat lalu lintas valid di **kedua** arah (tupel asli dan tupel balasan cocok). Setelah kedua arah terlihat di TCP, `nf_conntrack` menyetel bit `[ASSURED]` sehingga entri terlindung dari penggusuran awal di bawah tekanan.
3. **`RELATED`**: Paket memulai aliran baru yang secara kriptografis atau struktural terkait dengan aliran `ESTABLISHED` yang sudah ada. Dua mekanisme menghasilkan `RELATED`:
   - **Pesan kesalahan ICMP** (`Destination Unreachable`, `Time Exceeded`, `Packet Too Big`) yang payloadnya berisi header L3/L4 asli dari entri conntrack yang aktif. Tanpa `RELATED`, Path MTU Discovery (PMTUD) rusak secara diam-diam.
   - **Entri ekspektasi** dibuat oleh conntrack helper (ALG) seperti FTP `PASV`/`PORT` atau TFTP.
4. **`INVALID`**: Paket tidak dapat dikaitkan dengan koneksi yang dikenal dan tidak dapat memulai koneksi yang valid, atau melanggar aturan status protokol (misalnya, `SYN+FIN`, TCP `RST` di luar jendela, header L4 terpotong, atau kesalahan ICMP yang merujuk pada aliran yang tidak ada). Selalu jatuhkan `INVALID` lebih awal.
5. **`UNTRACKED`**: Paket secara eksplisit dikecualikan dari pelacakan koneksi di hook `raw` (`priority -300`) melalui `notrack` (`nftables`) atau `-j CT --notrack` (`iptables`).

---

## 4. Arsitektur

### 4.1 Penerimaan Paket Linux & Siklus Hidup `sk_buff`

Sebelum Netfilter memeriksa sebuah paket, kernel Linux memindahkan frame dari perangkat keras ke tumpukan protokol L3:

1. **DMA & NIC RX Ring**: NIC menulis frame Ethernet yang masuk melalui Direct Memory Access (DMA) ke dalam buffer kernel yang ditunjuk oleh deskriptor cincin RX dan memunculkan interupsi perangkat keras (IRQ).
2. **NAPI Poll**: Pengendali IRQ pengemudi menutupi interupsi RX lebih lanjut untuk antrean tersebut dan menjadwalkan `NET_RX_SOFTIRQ`. NAPI melakukan polling hingga paket `net.core.netdev_budget` per siklus softirq.
3. **`sk_buff` Allocation**: Driver menggabungkan frame dalam `struct sk_buff`, menyetel `skb->dev` dan `skb->protocol` (`ETH_P_IP` atau `ETH_P_IPV6`), dan menghapus header Ethernet (`eth_type_trans()`).
4. **L3 Dispatch (`ip_rcv` / `ipv6_rcv`)**: `netif_receive_skb()` meneruskan `skb` ke `ip_rcv()` (IPv4) atau `ipv6_rcv()` (IPv6), yang memvalidasi panjang header L3, versi, dan checksum header IPv4 sebelum dipanggil kait Netfilter pertama.

### 4.2 Lima Kait Netfilter

Netfilter mendefinisikan lima titik kait inti dalam tumpukan IPv4/IPv6 (`include/uapi/linux/netfilter_inet.h`):

1. **`NF_INET_PRE_ROUTING` (`0`)**: Berjalan segera setelah validasi header L3 dasar, **sebelum** pencarian perutean kernel (`ip_route_input_noref`). Karena perutean belum terjadi, `oif` (antarmuka keluaran) tidak diketahui di sini. Digunakan untuk defragmentasi, pencarian `raw` (`notrack`), pencarian `nf_conntrack`, `mangle`, dan `DNAT` (menulis ulang IP tujuan *sebelum* perutean memutuskan ke mana paket akan pergi).
2. **`NF_INET_LOCAL_IN` (`1`)**: Berjalan **setelah** pencarian perutean menentukan IP tujuan milik host ini, tepat sebelum pengiriman ke soket L4 lokal (`tcp_v4_rcv`, `udp_rcv`).
3. **`NF_INET_FORWARD` (`2`)**: Berjalan **setelah** pencarian perutean menentukan IP tujuan non-lokal dan harus diteruskan ke antarmuka lain (memerlukan `net.ipv4.ip_forward = 1` untuk IPv4 atau `net.ipv6.conf.all.forwarding = 1` untuk IPv6).
4. **`NF_INET_LOCAL_OUT` (`3`)**: Berjalan segera setelah proses lokal menghasilkan paket dan pencarian perutean awal (`ip_route_output`) memilih IP sumber dan antarmuka keluaran. Digunakan untuk `raw`, `nf_conntrack`, `mangle`, `DNAT` lokal, dan `filter` keluar.
5. **`NF_INET_POST_ROUTING` (`4`)**: Berjalan **setelah** semua keputusan perutean dan penerusan, tepat sebelum paket diserahkan ke jalur L2/driver TX (`dev_queue_xmit`). Digunakan untuk `SNAT` / `MASQUERADE` dan `mangle` akhir.

*(Catatan: Linux 4.2+ juga menyediakan `NF_INET_INGRESS` dalam keluarga `netdev`, dijalankan di dalam `__netif_receive_skb_core()` sebelum `ip_rcv()`, dan Linux 5.16+ menambahkan `netdev` `egress`.)*

### 4.3 Diagram Penjelajahan Paket

```mermaid
flowchart TD
    NIC_RX["NIC RX Ring -> NAPI -> sk_buff"] --> ING["netdev: ingress (NF_INET_INGRESS)"]
    ING --> PRE["NF_INET_PRE_ROUTING<br/>(-400 defrag, -300 raw, -200 conntrack, -150 mangle, -100 dnat)"]
    PRE --> ROUTE{"Routing Decision<br/>(ip_route_input)"}
    
    ROUTE -->|"Destination = Local Host"| IN["NF_INET_LOCAL_IN<br/>(0 filter, 50 security, INT_MAX ct confirm)"]
    IN --> SOCK["Local Socket / Process<br/>(tcp_v4_rcv / udp_rcv)"]
    
    ROUTE -->|"Destination = Remote Host<br/>(ip_forward = 1)"| FWD["NF_INET_FORWARD<br/>(-150 mangle, 0 filter, 50 security)"]
    FWD --> POST
    
    SOCK_TX["Local Socket / Process<br/>(ip_queue_xmit)"] --> ROUTE_OUT{"Routing Decision<br/>(ip_route_output)"}
    ROUTE_OUT --> OUT["NF_INET_LOCAL_OUT<br/>(-300 raw, -200 conntrack, -150 mangle, -100 dnat, 0 filter)"]
    OUT -->|"Re-route if DNAT/fwmark changed"| POST["NF_INET_POST_ROUTING<br/>(-150 mangle, 100 srcnat/masquerade, INT_MAX ct confirm)"]
    POST --> NIC_TX["Driver TX Ring -> NIC TX"]
```


**Jalur Traversal Tepat**:
- **Lalu Lintas Masuk Lokal**: `NIC RX` → `PRE_ROUTING` → `Routing Decision` → `LOCAL_IN` → `Local Socket`
- **Lalu Lintas Keluar Lokal**: `Local Socket` → `Routing Decision` → `LOCAL_OUT` → `(Re-route if modified)` → `POST_ROUTING` → `NIC TX`
- **Lalu Lintas Diteruskan/Dirutekan**: `NIC RX` → `PRE_ROUTING` → `Routing Decision` → `FORWARD` → `POST_ROUTING` → `NIC TX`

---

## 5. Mekanisme Internal

### 5.1 Eksekusi Hook dan `NF_HOOK`

Di dalam kernel (misalnya, `net/ipv4/ip_input.c`), `ip_rcv()` memvalidasi header IPv4 dan memanggil:

```c
return NF_HOOK(NFPROTO_IPV4, NF_INET_PRE_ROUTING,
               net, NULL, skb, dev, NULL, ip_rcv_finish);
```

`nf_hook_slow()` melakukan iterasi melalui semua callback `struct nf_hook_ops` yang terdaftar untuk `(pf, hook)` yang diurutkan dalam **urutan numerik `priority`** (misalnya, `-400` dijalankan sebelum `-200`, yang dijalankan sebelum `0`, yang dijalankan sebelumnya `+100`). Setiap panggilan balik mengembalikan satu dari lima keputusan:

| Putusan | Nilai Numerik | Perilaku Kernel |
| :--- | :---: | :--- |
| **`NF_DROP`** | `0` | Segera membebaskan `sk_buff` (`kfree_skb`) dan menghentikan traversal kait. |
| **`NF_ACCEPT`** | `1` | Maju ke callback berikutnya pada hook ini, atau memanggil `okfn` (mis., `ip_rcv_finish`) jika tidak ada yang tersisa. |
| **`NF_STOLEN`** | `2` | Callback mengambil kepemilikan `sk_buff` (misalnya antrian defragmentasi IP); Netfilter berhenti memanggil hook lebih lanjut dan *tidak* membebaskan `skb`. |
| **`NF_QUEUE`** | `3` | Mengantrikan paket ke ruang pengguna melalui `nfnetlink_queue`. |
| **`NF_REPEAT`** | `4` | Memanggil kembali panggilan balik hook saat ini. |

### 5.2 Siklus Hidup Internal `nf_conntrack`

`nf_conntrack` terhubung ke jalur paket dengan prioritas numerik yang tepat sehingga setiap aturan `filter` dan `nat` melihat penunjuk `skb->_nfct` yang sudah diklasifikasikan:

1. **Defragmentasi IP (`-400`, `NF_IP_PRI_CONNTRACK_DEFRAG`)**: Fragmen IPv4/IPv6 tidak memiliki header port L4 di fragmen non-pertama. `nf_defrag_ipv4`/`nf_defrag_ipv6` mengantri fragmen (`NF_STOLEN`) dan menyusun kembali datagram lengkap sebelum conntrack memeriksanya.
2. **Raw / Notrack (`-300`, `NF_IP_PRI_RAW`)**: Aturan di `raw` (`prerouting`/`output`) dapat mengatur `skb->_nfct` ke penjaga `nf_ct_untracked_get()`, instruksikan koneksi di `-200` untuk melewati alokasi aliran.
3. **Ekstraksi Tuple & Pencarian Hash (`-200`, `NF_IP_PRI_CONNTRACK`)**: `nf_conntrack_in()` mengekstrak 5 tuple, menghitung hash SipHash/Jenkins ke `nf_conntrack_hash`, dan mencari bucket:
   - **Hit**: Memperbarui batas waktu entri, memvalidasi urutan TCP/batas jendela (kecuali `nf_conntrack_tcp_be_liberal=1`), dan menandai `skb` sebagai `IP_CT_ESTABLISHED` (atau `IP_CT_ESTABLISHED_REPLY`).
   - **Nona**: Mengalokasikan `struct nf_conn` baru yang **belum dikonfirmasi** dalam memori per CPU/slab, memeriksa tabel ekspektasi untuk `IP_CT_RELATED`, atau menandainya sebagai `IP_CT_NEW`.
4. **Konfirmasi (`INT_MAX`, `NF_IP_PRI_CONNTRACK_CONFIRM`)**: Terdaftar di `LOCAL_IN` dan `POST_ROUTING` di akhir hook traversal (`INT_MAX`). Hanya jika paket bertahan di setiap rantai `filter` tanpa dijatuhkan barulah `nf_conntrack_confirm()` memasukkan `nf_conn` yang belum dikonfirmasi ke dalam tabel hash global. **Paket yang dijatuhkan tidak pernah mencemari tabel koneksi.**

### 5.3 Conntrack Helper (ALG)

Protokol yang menyematkan negosiasi IP/port di dalam payload L7 (FTP `PORT`/`PASV`, TFTP, SIP, PPTP) memerlukan kernel **conntrack helper** (misalnya, `nf_conntrack_ftp`) untuk memeriksa payload dan memasukkan entri `nf_conntrack_expect`.

- **Batas Keamanan**: Sejak Linux 4.7, penetapan pembantu otomatis (`net.netfilter.nf_conntrack_helper = 0`) **dinonaktifkan secara default**. Menjalankan parser L7 secara otomatis pada lalu lintas yang tidak tepercaya memungkinkan penyerang memalsukan muatan kontrol untuk membuka lubang kecil `RELATED` melalui firewall. Selalu simpan `nf_conntrack_helper = 0` dan lampirkan pembantu secara eksplisit ke port tepercaya tertentu melalui `ct helper set` (`nftables`) atau `-j CT --helper` (`iptables`).

---

## 6. Ketergantungan

| Ketergantungan | Komponen | Mengapa Diperlukan |
| :--- | :--- | :--- |
| **Konfigurasi Kernel** | `CONFIG_NETFILTER`, `CONFIG_NF_CONNTRACK`, `CONFIG_NF_CONNTRACK_IPV4/IPV6` | Mengkompilasi mesin kait Netfilter dan tabel aliran stateful ke dalam kernel. |
| **Modul Kernel** | `nf_conntrack`, `nf_defrag_ipv4`, `nf_defrag_ipv6` | Dimuat secara dinamis ketika aturan stateful apa pun (`ct state`) ditambahkan; defragmentasi wajib untuk pemeriksaan port L4. |
| **Sysctl (`ip_forward`)** | `net.ipv4.ip_forward = 1`, `net.ipv6.conf.all.forwarding = 1` | Tanpa penerusan diaktifkan, keputusan perutean akan menghapus paket non-lokal sebelum `NF_INET_FORWARD` tercapai. |
| **Peralatan Ruang Pengguna** | `conntrack` (`conntrack-tools`) | Berkomunikasi dengan `nf_conntrack` melalui `nfnetlink` (`NETLINK_NETFILTER`) untuk memeriksa, memfilter, menghapus, atau memantau aliran. |
| **Kemampuan** | `CAP_NET_ADMIN` | Diperlukan oleh proses ruang pengguna untuk melakukan kueri atau mutasi `nf_conntrack` melalui soket Netlink. |

---

## 7. Antarmuka Baris Perintah: `conntrack`

### 7.1 Referensi Cepat 13 Dimensi (`conntrack`)

1. **Identitas biner**: `/usr/sbin/conntrack` (atau `/sbin/conntrack`), dari `conntrack` (Debian/Ubuntu) atau `conntrack-tools` (keluarga RHEL).
2. **Tujuan & masalah terpecahkan**: Memeriksa, mencari, memperbarui, menghapus, menghapus, dan mengalirkan kejadian real-time dari tabel `nf_conntrack` kernel melalui `nfnetlink`.
3. **Tata bahasa sintaksis**: `conntrack <COMMAND> [TABLE] [OPTIONS] [FILTER_EXPRESSIONS]`
   - Perintah: `-L` (daftar), `-E` (monitor acara), `-D` (hapus), `-F` (flush), `-C` (hitungan), `-S` (statistik).
   - Tabel: `conntrack` (default), `expect`, `dying`, `unconfirmed`.
4. **Opsi & pengubah**: `-p <proto>`, `-s <src_ip>`, `-d <dst_ip>`, `--sport <port>`, `--dport <port>`, `--state <STATE>`, `-f ipv6`, `-o extended,timestamp,id,xml`, `-z` (penghitung nol secara atom).
5. **Input**: Tanda CLI dan predikat filter; tidak membaca `stdin` atau file konfigurasi.
6. **Output**: `stdout` mencetak satu aliran per baris (protokol, TTL, status, tupel asli, tupel balasan, flag `[ASSURED]`/`[UNREPLIED]`, `mark=`, `use=`); kesalahan pergi ke `stderr`.
7. **Efek samping**: `-L`, `-C`, `-S`, `-E` bersifat hanya-baca; `-D` dan `-F` segera mengeluarkan entri langsung dari tabel hash kernel, sehingga memutus sesi NAT/stateful yang aktif.
8. **Izin**: Membutuhkan `CAP_NET_ADMIN` (`root` atau `sudo`).
9. **Status keluar**: `0` jika berhasil; `1` atau `2` karena sintaks tidak valid, modul kernel hilang, atau kesalahan izin.
10. **Verifikasi**: Periksa silang dengan `cat /proc/sys/net/netfilter/nf_conntrack_count` dan `conntrack -C`.
11. **Diagnosis kesalahan**: `Can't open handler` → `CAP_NET_ADMIN` hilang atau `nf_conntrack` tidak dimuat; `0 flow entries have been shown` → tidak ada aturan stateful yang dimuat, atau dihilangkan `-f ipv6`.
12. **Penemuan**: `man 8 conntrack`, `conntrack --help`, `apropos conntrack`.
13. **Catatan Distribusi/versi**: Paket adalah `conntrack` di Debian/Ubuntu dan `conntrack-tools` di RHEL/Rocky. `/proc/net/nf_conntrack` merupakan warisan/tidak digunakan lagi pada kernel modern dan mendukung Netlink (`conntrack -L`).

### 7.2 Pedagogi Perintah 10 Bagian Penuh (`conntrack`)

#### A. Masalah & Motivasi
Alat soket standar seperti `ss -tan` hanya menampilkan soket **lokal** yang terikat ke proses di host. Ketika mesin Linux bertindak sebagai router, gateway NAT, atau host kontainer, paket yang diteruskan tidak pernah membuat soket lokal—paket tersebut **hanya** ada di dalam `nf_conntrack`. Selain itu, membaca `/proc/net/nf_conntrack` pada firewall yang sibuk akan mengunci keranjang hash kernel secara berurutan dan menurunkan throughput penerusan. `conntrack` memecahkan masalah ini dengan menanyakan `nf_conntrack` langsung melalui `NETLINK_NETFILTER` (`nfnetlink`), mengaktifkan pemfilteran terindeks, streaming peristiwa real-time, dan pengusiran bedah aliran basi.

#### B. Identitas Perintah
`conntrack` adalah biner C yang dihubungkan dengan `libnetfilter_conntrack` dan `libmnl`/`libnfnetlink`. Ini membuka soket `NETLINK_NETFILTER` (`NFNL_SUBSYS_CTNETLINK`) untuk mengirim pesan dump, penghapusan, atau langganan acara langsung ke modul kernel `nf_conntrack_netlink`.

#### C. Tata Bahasa Sintaksis

```text
conntrack <COMMAND> [TABLE] [FAMILY] [OUTPUT_OPTS] [FILTER_PREDICATES]

Commands (mutually exclusive):
  -L, --dump            List entries matching filters
  -E, --event           Stream live [NEW], [UPDATE], [DESTROY] events
  -D, --delete          Delete entries matching filters
  -F, --flush           Flush entire table (destructive!)
  -C, --count           Print total entry count in table
  -S, --stats           Print per-CPU conntrack statistics

Common Filters:
  -f, --family <ipv4|ipv6>
  -p, --proto <tcp|udp|icmp|icmpv6>
  -s, --src <IP[/CIDR]>    -d, --dst <IP[/CIDR]>
  --sport <PORT>           --dport <PORT>
  --state <NEW|ESTABLISHED|SYN_SENT|TIME_WAIT|...>
  -m, --mark <NUM>
```


#### D. Penjelasan Token demi Token

**Contoh 1 — Inspeksi yang difilter dengan metadata yang diperluas:**

```bash
sudo conntrack -L -p tcp --dport 443 --state ESTABLISHED -o extended
```

- `sudo`: Naik ke `CAP_NET_ADMIN` yang dibutuhkan oleh `NETLINK_NETFILTER`.
- `conntrack`: Memanggil CLI pelacakan koneksi Netfilter.
- `-L`: Perintah **Daftar** (membuang entri yang cocok dari tabel `conntrack`).
- `-p tcp`: Filter untuk protokol L4 `6` (TCP), membuka kunci flag khusus TCP seperti `--dport` dan `--state`.
- `--dport 443`: Mencocokkan aliran yang port tujuan **aslinya** adalah `443`.
- `--state ESTABLISHED`: Filter untuk aliran yang saat ini dalam status TCP `ESTABLISHED`.
- `-o extended`: Menambahkan keluarga protokol L3 (`ipv4` atau `ipv6`) ke setiap jalur keluaran.

**Contoh 2 — Aliran acara real-time:**

```bash
sudo conntrack -E -p tcp -o timestamp
```

- `-E`: Berlangganan ke grup acara multicast Netlink (`NFNLGRP_CONNTRACK_NEW/UPDATE/DESTROY`) dan mencetak transisi status secara langsung.
- `-o timestamp`: Menambahkan stempel waktu `[EPOCH.USEC]` ke setiap peristiwa untuk korelasi latensi.

**Contoh 3 — Pengusiran aliran bedah:**

```bash
sudo conntrack -D -s 10.10.1.2 -p tcp --dport 8080
```

- `-D`: Menghapus **hanya** entri yang cocok dengan sumber `10.10.1.2` dan port tujuan `8080/tcp`, memaksa paket berikutnya mengevaluasi ulang aturan `NEW` / `nat` tanpa mengganggu sesi lainnya.

#### E. Analisis Keputusan Rekayasa

| Pertanyaan | Pilihan A | Pilihan B | Bimbingan Teknik |
| :--- | :--- | :--- | :--- |
| **Memeriksa koneksi** | `ss -tan` | `conntrack -L` | Gunakan `ss` untuk mendengarkan lokal/soket yang terhubung; gunakan `conntrack -L` untuk aliran **diteruskan**, **pemetaan NAT**, dan status semu **ICMP/UDP**. |
| **Menghapus NAT basi setelah failover** | `conntrack -F` | `conntrack -D -s <subnet>` | Jangan pernah menjalankan `-F` di gateway yang sibuk kecuali Anda bermaksud memutuskan *semua* sesi TCP/NAT yang aktif. Gunakan predikat `-D` yang ditargetkan. |
| **Status vs. `notrack`** | `ct state established,related` | `raw` `notrack` | Pertahankan pelacakan stateful untuk lalu lintas umum; gunakan `notrack` hanya untuk layanan stateless pps ekstrem (misalnya, DNS otoritatif, BGP) atau jalur perutean asimetris. |

#### F. Semantik Input/Output
Satu baris `conntrack -L` mengkodekan dua 5 tupel lengkap (arah asli dan arah balasan yang diharapkan):

```text
tcp      6 431995 ESTABLISHED src=10.10.1.2 dst=10.10.2.2 sport=49152 dport=8080 src=10.10.2.2 dst=10.10.1.2 sport=8080 dport=49152 [ASSURED] mark=0 use=1
```

- `tcp 6`: Nama protokol dan nomor protokol IANA (`6`).
- `431995`: Sisa TTL menganggur dalam hitungan detik sebelum `nf_conntrack` mengumpulkan sampah entri.
- `ESTABLISHED`: Status mesin status protokol saat ini.
- `src=... dport=...` pertama: **Tupel asli** (paket pemrakarsa).
- `src=... dport=...` Kedua: **Tupel balasan** (apa yang diharapkan `nf_conntrack`; jika SNAT/DNAT terjadi, IP/port ini mencerminkan alamat yang *diterjemahkan*!).
- `[ASSURED]`: Lalu lintas terlihat di kedua arah; entri tidak akan diusir lebih awal. (`[UNREPLIED]` berarti hanya satu arah yang terlihat.)
- `mark=0`: Nilai `ct mark` yang persisten. `use=1`: Jumlah referensi kernel.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi
Jalankan pelacakan langsung di satu terminal sambil menggulung server HTTP lokal atau dengan namespace di terminal lain:

```bash
sudo conntrack -E -p tcp --dport 8080 -o timestamp
```

Kemajuan yang diharapkan:

```text
[1732872001.102341]    [NEW] tcp 6 120 SYN_SENT src=10.10.1.2 dst=10.10.2.2 sport=51204 dport=8080 [UNREPLIED]
[1732872001.102512] [UPDATE] tcp 6 60 SYN_RECV src=10.10.1.2 dst=10.10.2.2 sport=51204 dport=8080
[1732872001.102689] [UPDATE] tcp 6 432000 ESTABLISHED src=10.10.1.2 dst=10.10.2.2 sport=51204 dport=8080 [ASSURED]
[1732872001.115420] [UPDATE] tcp 6 120 TIME_WAIT src=10.10.1.2 dst=10.10.2.2 sport=51204 dport=8080 [ASSURED]
```


#### H. Variasi & Contoh Kontra
- **Contoh tandingan 1 (`-f ipv6` Hilang)**: Menjalankan `conntrack -L` pada host khusus IPv6 akan mencetak `0 flow entries have been shown` karena `conntrack` defaultnya adalah `ipv4`. Selalu lewati `-f ipv6` untuk aliran IPv6.
- **Contoh tandingan 2 (Tidak ada aturan stateful = tabel kosong)**: Sekalipun `nf_conntrack` dimuat (`lsmod`), jika tidak ada referensi aturan `nftables` atau `iptables` `ct state` (atau `nat`), `nf_conntrack` masih dapat melacak atau tidak melacak tergantung pada apakah kait `nf_conntrack_ipv4` terdaftar.
- **Atomic Counter Zeroing**: `conntrack -L -z` mencantumkan aliran dan menyetel ulang penghitung akuntansi byte/paket secara atom (`-o extended` dengan `nf_conntrack_acct=1`).

#### I. Verifikasi & Pemecahan Masalah
- Verifikasi paritas hitungan: `sudo conntrack -C` harus cocok dengan `cat /proc/sys/net/netfilter/nf_conntrack_count`.
- Periksa kesehatan per CPU: `sudo conntrack -S`. `insert_failed`, `drop`, atau `early_drop` yang bukan nol menunjukkan kelelahan tabel; `search_restart` yang tinggi menunjukkan pertentangan keranjang hash (meningkatkan `hashsize`).

#### J. Penemuan & Transfer
- Dokumen lokal: `man 8 conntrack`, `conntrack --help`, `/usr/share/doc/conntrack*/`.
- Transfer model mental: `conntrackd` menggunakan peristiwa `ctnetlink` yang sama persis untuk menyinkronkan status di seluruh pasangan firewall HA, dan `nftables` mengekspos `ct state`, `ct mark`, `ct direction`, dan `ct bytes` langsung dari yang sama `struct nf_conn`.

---

## 8. Bahasa Konfigurasi: `sysctl` untuk Netfilter & `nf_conntrack`

Penyetelan Kernel Netfilter dan `nf_conntrack` dinyatakan dalam file konfigurasi **sysctl** (`/etc/sysctl.d/*.conf`), diuraikan saat boot oleh `systemd-sysctl` dan saat runtime oleh `sysctl`.

### 8.1 Parser, Struktur Leksikal, dan Tipe Data
- **Parser**: `systemd-sysctl(8)` (biner C) saat boot; `sysctl(8)` (`procps-ng`) saat runtime. Keduanya menulis langsung ke `/proc/sys/<path>`.
- **Komentar & Spasi**: Baris yang diawali dengan `#` atau `;` adalah komentar. Garis kosong dan spasi di sekitar `=` diabaikan.
- **Sintaks**: `<dotted.key.path> = <value>` (satu pasangan nilai kunci per baris; tidak ada tanda kutip di sekitar nilai).
  - Contoh: `net.netfilter.nf_conntrack_max = 262144` dipetakan ke `/proc/sys/net/netfilter/nf_conntrack_max`.
- **Tipe Data**:
  - **Bilangan bulat tak bertanda**: `nf_conntrack_max`, batas waktu dalam hitungan detik (`nf_conntrack_tcp_timeout_established = 86400`).
  - **Boolean (`0` / `1`)**: `net.ipv4.ip_forward = 1`, `nf_conntrack_tcp_loose = 0`, `nf_conntrack_helper = 0`.
  - **Vektor bilangan bulat yang dipisahkan spasi**: misalnya, `net.ipv4.ip_local_port_range = 1024 65535`.

### 8.2 Cakupan, Prioritas, dan Validasi
- **Prioritas**: `sysctl --system` membaca direktori dalam urutan prioritas (`/etc/sysctl.d/`, `/run/sysctl.d/`, `/usr/lib/sysctl.d/`), mengurutkan nama file secara leksikografis (`00-` hingga `99-`). Jika kunci yang sama muncul di beberapa file, file **dengan prioritas tertinggi/leksikografis terbaru** akan menang; `/etc/sysctl.conf` dievaluasi terakhir pada sistem lama.
- **Validasi & Perilaku Kesalahan**: **Pembukaan gagal per kunci**. Jika kunci tidak ada (misalnya, modul `nf_conntrack` belum dimuat saat `systemd-sysctl` berjalan!), `sysctl` mencatat peringatan ke `journalctl` dan terus menerapkan kunci yang tersisa.
  - **Permasalahan produksi**: Jika `nf_conntrack` dimuat *setelah* `systemd-sysctl` berjalan, kunci `net.netfilter.*` di `/etc/sysctl.d/` dilewati secara diam-diam saat boot kecuali `nf_conntrack` terdaftar di `/etc/modules-load.d/nf_conntrack.conf`!

### 8.3 Petunjuk Penting Penyetelan `nf_conntrack`

```ini
# /etc/sysctl.d/90-conntrack.conf
# Maximum concurrent tracked flows (~320 bytes slab each -> 262144 * 320B ≈ 84 MB RAM)
net.netfilter.nf_conntrack_max = 262144

# Lower idle ESTABLISHED TCP timeout from 5 days (432000s) to 24 hours (86400s)
net.netfilter.nf_conntrack_tcp_timeout_established = 86400

# Reject mid-stream TCP packets without an initial SYN (prevents forged-ACK state creation)
net.netfilter.nf_conntrack_tcp_loose = 0

# Disable automatic L7 ALG helper assignment (RFC/kernel security best practice)
net.netfilter.nf_conntrack_helper = 0
```

*(Catatan: `net.netfilter.nf_conntrack_buckets` menyetel ukuran tabel hash; pada kernel modern, ukuran tersebut dapat disetel melalui opsi `/sys/module/nf_conntrack/parameters/hashsize` atau modprobe, idealnya di `nf_conntrack_max / 4`.)*

---

## 9. Instalasi dan Implementasi

`nf_conntrack` dikirimkan sebagai modul kernel standar (`nf_conntrack.ko`) di semua kernel keluarga Debian, Ubuntu, dan RHEL.

### Langkah 1: Instal Peralatan Ruang Pengguna
- **Debian 13/12 & Ubuntu 22.04/24.04**:
  ``` pesta
  sudo apt perbarui && sudo apt install -y koneksi
  ```
- **RHEL 9 / Rocky Linux 9**:
  ``` pesta
  sudo dnf install -y alat penghubung
  ```

### Langkah 2: Pastikan Pemuatan Modul Awal
Untuk menjamin `nf_conntrack` dimuat *sebelum* `systemd-sysctl` berlaku `/etc/sysctl.d/90-conntrack.conf`:

```bash
echo "nf_conntrack" | sudo tee /etc/modules-load.d/nf_conntrack.conf
sudo modprobe nf_conntrack
```


### Langkah 3: Terapkan Penyetelan Sysctl Persisten
Buat `/etc/sysctl.d/90-conntrack.conf` dengan arahan dari Bagian 8.3 (dimiliki oleh `root:root`, mode `0644`), lalu segera terapkan:

```bash
sudo sysctl -p /etc/sysctl.d/90-conntrack.conf
```


---

## 10. Verifikasi

1. **Verifikasi modul kernel dan ukuran hash**:
   ``` pesta
   lsmod | grep nf_conntrack
   cat /sys/module/nf_conntrack/parameters/hashsize
   ```
   *Diharapkan*: `nf_conntrack` dimuat (bersamaan dengan `nf_defrag_ipv4`/`nf_defrag_ipv6` ketika ada aturan stateful); `hashsize` bukan nol.
2. **Verifikasi nilai sysctl yang diterapkan**:
   ``` pesta
   sysctl net.netfilter.nf_conntrack_count net.netfilter.nf_conntrack_max net.netfilter.nf_conntrack_tcp_loose
   ```
   *Diharapkan*: `nf_conntrack_max = 262144`, `nf_conntrack_tcp_loose = 0`.
3. **Verifikasi pelacakan aliran langsung**:
   ``` pesta
   sudo koneksi -L -o diperpanjang | kepala -n 5
   ```
   *Diharapkan*: Alur aktif menampilkan `[ASSURED]` untuk sesi dua arah.

---

## 11. Pemecahan masalah

### Metode Diagnostik Rekayasa 10 Langkah Terstruktur

1. **Tentukan gejala sebenarnya**: Apakah paket dihapus secara diam-diam, apakah sesi yang dibuat terhenti, atau apakah `dmesg` melaporkan kesalahan koneksi?
2. **Periksa penghitung antarmuka L1/L2**: `ip -s link show` — singkirkan kelebihan cincin NIC RX atau penurunan operator sebelum menyalahkan Netfilter.
3. **Verifikasi perutean dan penerusan**: `ip route get <dst_ip>` dan `sysctl net.ipv4.ip_forward` — jika penerusan adalah `0`, `NF_INET_FORWARD` tidak pernah dimasukkan.
4. **Konfirmasi hook Netfilter yang aktif**: `sudo nft list ruleset` dan `sudo iptables-legacy -S` — verifikasi kebijakan mana yang dilampirkan pada hook mana.
5. **Periksa buffer ring kernel**: `dmesg -T | grep -iE 'conntrack|nf_|drop'` — periksa `table full` atau peringatan pembantu.
6. **Periksa kapasitas koneksi**: Bandingkan `sudo conntrack -C` dengan `sysctl net.netfilter.nf_conntrack_max`.
7. **Periksa penghitung koneksi per CPU**: `sudo conntrack -S` — cari `insert_failed`, `drop`, `invalid`, `early_drop`, dan `search_restart`.
8. **Melacak transisi aliran langsung**: Jalankan `sudo conntrack -E` sambil mereproduksi koneksi yang gagal.
9. **Bandingkan kawat vs. pengait**: `sudo tcpdump -ni <iface>` menangkap *sebelum* `PRE_ROUTING` di RX dan *setelah* `POST_ROUTING` di TX. Jika `tcpdump` melihat paket tiba di RX tetapi tidak keluar di TX, paket tersebut dimasukkan ke dalam routing atau Netfilter.
10. **Aktifkan penelusuran aturan Netfilter**: `sudo nft add rule <family> <table> <chain> <match> meta nftrace set 1` dan jalankan `sudo nft monitor trace` untuk melihat keputusan hook dan aturan yang tepat.

### Mode Kegagalan Umum
- **`nf_conntrack: table full, dropping packet`**: `nf_conntrack_count == nf_conntrack_max`. Paket baru dijatuhkan di `PRE_ROUTING`/`LOCAL_OUT`. Perbaiki: naikkan `nf_conntrack_max` dan `hashsize`, turunkan `nf_conntrack_tcp_timeout_established`, atau lalu lintas stateless volume tinggi `notrack`.
- **Paket TCP mid-stream bertanda `INVALID`**: Disebabkan oleh `nf_conntrack_tcp_loose=0` setelah reboot/failover firewall, atau **perutean asimetris** saat `SYN` melintasi Firewall A dan `SYN-ACK` melintasi Firewall B.
- **Lalu lintas yang diteruskan menghilang tanpa penurunan firewall**: `net.ipv4.ip_forward` adalah `0`, sehingga langkah perutean kernel menghapus paket non-lokal sebelum `NF_INET_FORWARD`.

---

## 12. Keamanan

- **State-Table Exhaustion (DoS)**: Penyerang membanjiri paket `SYN` atau `UDP` palsu untuk memenuhi `nf_conntrack_max`, sehingga menolak layanan ke klien yang sah. Lakukan mitigasi dengan mengaktifkan `net.ipv4.tcp_syncookies = 1`, menyesuaikan ukuran `nf_conntrack_max` ke RAM yang tersedia (~320 byte/entri), menurunkan batas waktu `SYN_RECV` / `UNREPLIED`, dan menerapkan `notrack` ke layanan yang terkena DDoS tanpa status.
- **Nonaktifkan `nf_conntrack_tcp_loose`**: Menjaga `net.netfilter.nf_conntrack_tcp_loose = 0` mencegah penyerang menyuntikkan paket `ACK` palsu untuk membuat instance entri koneksi `NEW` dan melewati pemeriksaan khusus `SYN`.
- **Lampiran Pembantu Eksplisit**: Pertahankan `net.netfilter.nf_conntrack_helper = 0` untuk mencegah serangan pinholing firewall berbasis ALG.

---

## 13. Rekayasa Lanjutan

- **Ukuran Tabel Hash**: Pencarian hash adalah $O(1)$ hanya jika `hashsize` (`nf_conntrack_buckets`) diskalakan dengan `nf_conntrack_max`. Mempertahankan **rasio 4:1** (`nf_conntrack_max = 1048576`, `hashsize = 262144`) menjaga panjang rantai bucket rata-rata $\le 4$, meminimalkan pertentangan spinlock (`search_restart` di `conntrack -S`).
- **Melewati Conntrack (`notrack`)**: Penyelesai DNS otoritatif throughput tinggi (`53/udp`) atau router BGP (`179/tcp`) dapat mengecualikan lalu lintas di `raw` (`priority -300`) menggunakan `notrack`, menghilangkan pencarian hash conntrack dan pertikaian kunci seluruhnya.
- **Ketersediaan Tinggi (`conntrackd`)**: Pasangan firewall aktif-pasif mereplikasi status `nf_conntrack` melalui tautan detak jantung khusus melalui `conntrackd` sehingga failover tidak memutuskan sesi TCP `ESTABLISHED`.

---

## 14. Laboratorium : Tracing Packet Traversal dan Conntrack States

1. **Tujuan pembelajaran**: Amati traversal kait Netfilter yang tepat dan transisi status `nf_conntrack` (`NEW`, `ESTABLISHED`, `INVALID`, `UNTRACKED`) dalam topologi namespace jaringan terisolasi.
2. **Pengetahuan yang diperlukan**: Linux `ip netns`, pasangan `veth`, dasar-dasar `nft`.
3. **Lingkungan yang diperlukan**: Host Linux dengan hak akses root, `iproute2`, `nftables`, `conntrack-tools`, `curl`, `python3`.
4. **Topologi**:
   ```teks
   [ns_client: 10.10.1.2/24] <-- veth_c -- veth_r1 --> [ns_router: 10.10.1.1 & 10.10.2.1] <-- veth_r2 -- veth_s --> [ns_server: 10.10.2.2/24]
   ```
5. **Pengalamatan**:
   - `ns_client`: `10.10.1.2/24`, defaultnya gw `10.10.1.1`
   -`ns_router`: `veth_r1` `10.10.1.1/24`, `veth_r2` `10.10.2.1/24`
   - `ns_server`: `10.10.2.2/24`, defaultnya gw `10.10.2.1`
6. **Kondisi awal**: Bersihkan namespace dengan `ip_forward=1` di `ns_router`.
7. **Tugas**:
   ``` pesta
   # 1. Bangun topologi
   untuk ns di ns_client ns_router ns_server; lakukan ip netns tambahkan $ns; ip netns exec $ns ip link diatur; selesai
   tautan ip tambahkan veth_c ketik nama rekan veth veth_r1
   tautan ip tambahkan veth_r2 ketik nama rekan veth veth_s
   set tautan ip veth_c netns ns_client; tautan ip disetel veth_r1 netns ns_router
   set tautan ip veth_r2 netns ns_router; tautan ip disetel ke veth_s netns ns_server

ip netns exec ns_client ip addr tambahkan 10.10.1.2/24 dev veth_c && ip netns exec ns_client ip link atur veth_c up
   ip netns exec ns_client ip rute tambahkan default melalui 10.10.1.1
   ip netns exec ns_router ip addr tambahkan 10.10.1.1/24 dev veth_r1 && ip netns exec ns_router ip link atur veth_r1 ke atas
   ip netns exec ns_router ip addr tambahkan 10.10.2.1/24 dev veth_r2 && ip netns exec ns_router ip link atur veth_r2 ke atas
   ip netns exec ns_router sysctl -w net.ipv4.ip_forward=1
   ip netns exec ns_server ip addr tambahkan 10.10.2.2/24 dev veth_s && ip netns exec ns_server ip link atur veth_s up
   ip netns exec ns_server ip rute tambahkan default melalui 10.10.2.1

   # 2. Muat kebijakan penerusan stateful di ns_router
   ip netns exec ns_router nft -f - << 'EOF'
   aturan siram
   filter inet tabel {
       rantai ke depan {
           tipe filter kait filter prioritas maju; penurunan kebijakan;
           ct menyatakan penurunan tidak valid
           ct negara didirikan, terkait menerima
           tcp dport 8080 ct status baru diterima
       }
   }
   EOF

# 3. Mulai server HTTP di ns_server & pantau koneksi di ns_router
   ip netns exec ns_server python3 -m http.server 8080 &
   # Di terminal 2: ip netns exec ns_router conntrack -E -p tcp
   # Di terminal 1:
   ip netns exec ns_client curl -s http://10.10.2.2:8080 >/dev/null && echo "HTTP OK"
   ```
8. **Perilaku yang diharapkan**: `curl` mencetak `HTTP OK`; `conntrack -E` mencatat `[NEW] SYN_SENT` → `[UPDATE] SYN_RECV` → `[UPDATE] ESTABLISHED` → `TIME_WAIT`.
9. **Verifikasi**: `ip netns exec ns_router conntrack -L` menampilkan 5 tupel dengan `[ASSURED]`.
10. **Skenario Kegagalan (Injeksi Kesalahan)**:
    - **Kesalahan A (`ip_forward=0`)**: Jalankan `ip netns exec ns_router sysctl -w net.ipv4.ip_forward=0`. Amati `curl` hang meskipun aturan `nft` mengizinkan port `8080`.
    - **Kesalahan B (Kelelahan Tabel)**: Aktifkan kembali `ip_forward=1`, atur `ip netns exec ns_router sysctl -w net.netfilter.nf_conntrack_max=1`, dan jalankan dua permintaan `curl` secara bersamaan. Amati kenaikan `conntrack -S` `insert_failed`/`drop` dan pencatatan `dmesg` `nf_conntrack: table full`.
11. **Panduan mengatasi masalah**: Periksa `ip_forward`, `conntrack -C`, `conntrack -S`, dan `nft monitor trace`.
12. **Pembersihan**: `pkill -f "http.server 8080"; for ns in ns_client ns_router ns_server; do ip netns del $ns; done`.
13. **Eksperimen lebih lanjut**: Tambahkan rantai `raw` `prerouting` (`priority raw`) dengan `tcp dport 8080 notrack` dan `tcp sport 8080 notrack`, ditambah `ct state untracked accept` di `forward`, dan pastikan `conntrack -L` tetap kosong selama `curl`.

---

## 15. Penilaian

- **Level 1 (Recall)**: Sebutkan lima hook Netfilter dan daftarkan hook persis yang dilintasi oleh paket yang diteruskan vs. paket yang dihasilkan secara lokal.
- **Level 2 (Pemahaman)**: Jelaskan mengapa `nf_conntrack` harus dijalankan *setelah* defragmentasi IP (`-400`) dan *sebelum* `filter` (`0`), dan mengapa `nf_conntrack_confirm()` berjalan di `INT_MAX`.
- **Level 3 (Aplikasi)**: Mengingat keluaran `conntrack -L` dan `conntrack -S`, diagnosis apakah penurunan paket berasal dari kelelahan tabel conntrack (`insert_failed`/`drop`), pertentangan hash (`search_restart`), atau transisi status TCP `INVALID`.
- **Level 4 (Analisis)**: Bandingkan memori, CPU, dan trade-off keamanan `notrack` vs. pelacakan stateful untuk server DNS otoritatif yang menangani 200 ribu kueri/dtk.
- **Level 5 (Sintesis)**: Rancang arsitektur `sysctl` + `nftables` `raw`/conntrack yang mencegah kelelahan `nf_conntrack` selama banjir TCP SYN sambil mempertahankan pemeriksaan stateful yang ketat untuk klien internal.

---

## 16. Referensi

1. Dokumentasi Kernel Linux — *Netfilter*: `Documentation/networking/netfilter.rst` (kernel.org)
2. Dokumentasi Kernel Linux — *Sistem Pelacakan Koneksi Netfilter*: `Documentation/networking/nf_conntrack-sysctl.rst`
3. Proyek Netfilter — *Sistem Pelacakan Koneksi*: https://www.netfilter.org/documentation/
4. Panduan Pemrogram Linux `conntrack(8)` dan `sysctl.conf(5)`
5. Pablo Neira Ayuso, *Sistem Pelacakan Koneksi Netfilter*, ;login: Majalah USENIX, 2006
