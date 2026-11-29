---
i18n:
  source: subjects/networking/d5-vlans-vpns-dynamic-routing.md
  source_hash: c9e729c33568
  status: translated
---

# D5: VLAN, Bridge, Agregasi Tautan, Terowongan, VPN, dan Perutean Dinamis (OSPF/BGP)

**Domain:** D — Rekayasa Jaringan  
**Modul:** D5  
**Status:** Selesai  
**Prasyarat:** D1–D4 (Ethernet, IP/Subnetting, Transportasi/Analisis, Perutean/Ruang Nama)  

---

## 1. Pendahuluan dan Definisi Masalah

Jaringan perusahaan, pusat data, dan cloud tidak dapat diskalakan menggunakan domain siaran Lapisan 2 datar, tautan fisik tunggal, atau rute statis yang dikelola secara manual. Infrastruktur produksi memerlukan **segmentasi L2 logis**, **redundansi tingkat tautan**, **hamparan terenkripsi atau terenkapsulasi di seluruh lapisan bawah yang tidak tepercaya**, dan **perutean dinamis otomatis** di seluruh kegagalan.

### Model Mental: Kabel Virtual, Kurir Lapis Baja, dan Peta Langsung
- **802.1Q VLAN** mengecat tag berwarna ke frame Ethernet sehingga satu kabel switch fisik dapat membawa lusinan LAN virtual yang terisolasi tanpa mencampurkan lalu lintas siaran.
- **LACP Bonding** menggabungkan beberapa kabel fisik ke dalam satu pipa logis yang gemuk dan tahan terhadap kesalahan.
- **Overlay & VPN (VXLAN, GRE, WireGuard, OpenVPN, IPsec)** membungkus seluruh paket dalam di dalam paket luar—seperti memasukkan surat tersegel ke dalam truk kurir lapis baja—memungkinkan jaringan L2/L3 pribadi melintasi jaringan L3 yang tidak tepercaya.
- **OSPF & BGP** mengganti rute statis yang rapuh dengan peta topologi langsung: **OSPF** membuat grafik lengkap di dalam organisasi Anda dan menjalankan algoritme jalur terpendek Dijkstra, sementara **BGP** menukar kebijakan keterjangkauan antara organisasi independen (Sistem Otonomi).

### Masalah Terpecahkan
1. **Segmentasi L2 Logis (VLAN IEEE 802.1Q & Jembatan Linux):** Mengisolasi domain siaran di seluruh switch fabric bersama tanpa mendedikasikan switch fisik terpisah per subnet.
2. **Link Redundancy & Bandwidth Scaling (LACP 802.3ad):** Mengikat beberapa NIC fisik ke dalam satu antarmuka logis dengan deteksi kegagalan link otomatis dan distribusi beban berbasis aliran.
3. **Jaringan Overlay di Seluruh Batas L3 (GRE & VXLAN):** Meluaskan jaringan penyewa L2/L3 di seluruh lapisan bawah L3 yang dirutekan (penting untuk cloud multi-penyewa dan pusat data tulang daun).
4. **Transportasi Kriptografis di Jaringan Tidak Tepercaya (WireGuard, OpenVPN, IPsec):** Mengautentikasi titik akhir dan mengenkripsi lalu lintas melalui Internet publik atau WAN hibrid.
5. **Konvergensi Topologi Otomatis (OSPF & BGP):** Menggantikan rute statis yang rapuh dengan **IGP (OSPF)** di dalam Sistem Otonom dan **EGP (BGP)** antara Sistem Otonom dan gateway cloud.

---

## 2. Sejarah dan Terminologi

### Evolusi
- **1998 (IEEE 802.1Q):** Penandaan VLAN 4-byte standar di dalam frame Ethernet.
- **1998 (RFC 2328):** **OSPFv2** perutean interior link-state terstandarisasi menggunakan algoritma Shortest Path First (SPF) Dijkstra.
- **2000 (IEEE 802.3ad $\to$ 802.1AX):** **LACP** terstandarisasi untuk negosiasi agregasi tautan dinamis.
- **2006 (RFC 4271):** **BGP-4** menjadi protokol perutean antar-domain universal di Internet.
- **2014 (RFC 7348):** **VXLAN** memecahkan batas 4094-VLAN di pusat data multi-penyewa menggunakan VNI 24-bit (16,7 juta segmen) melalui UDP.
- **2015–2020 (WireGuard, Linux 5.6):** **WireGuard** Jason Donenfeld menggantikan mesin status IPsec/OpenVPN yang kompleks dengan modul kernel ~4.000 baris menggunakan kriptografi tetap modern dan **Perutean Cryptokey**.

### Lapisan Tautan Tingkat Lanjut, Hamparan, dan Mekanisme Perutean

Daripada menghafal akronim yang terisolasi, selidikilah bagaimana infrastruktur perusahaan diskalakan melampaui domain broadcast fisik tunggal:
- **Segmentasi VLAN (`VID`, `PVID`, Trunk vs. Access)**: IEEE 802.1Q memasukkan tag 4-byte ke dalam header Ethernet yang berisi Pengenal VLAN 12-bit (`VID`, `1–4094`). Port akses melepaskan tag ini pada saat egress, melayani jaringan asli tanpa tag (`PVID`), sedangkan port trunk mempertahankan tag di seluruh switch untuk memultipleks ratusan domain broadcast yang terisolasi melalui satu kabel tunggal.
- **Kendali Agregasi Tautan (`LACP`)**: IEEE 802.3ad/802.1AX secara dinamis menggabungkan beberapa tautan Ethernet fisik menjadi satu antarmuka logis terpadu (`bond0`). Switch dan host bertukar Link Aggregation Control Protocol Data Units (`LACPDU`) untuk memverifikasi pemasangan kabel dua arah dan menyeimbangkan aliran melalui kebijakan hash (`layer3+4`).
- **Hamparan Terenkapsulasi (`GRE`, `VXLAN`, `VTEP`)**: Generic Routing Encapsulation (`GRE`, protokol IP 47) mengenkapsulasi protokol Lapisan 3 arbitrer di dalam datagram IP. Di pusat data cloud, Virtual Extensible LAN (`VXLAN`, port UDP 4789) mengenkapsulasi frame Ethernet Lapisan 2 di dalam paket UDP melintasi VXLAN Tunnel Endpoints (`VTEP`), memperluas batas segmen dari 4.094 menjadi 16,7 juta menggunakan Pengenal Jaringan Virtual 24-bit (VNI).
- **Terowongan Kriptografi Kernel (`WireGuard` & `XFRM`)**: WireGuard menggantikan kode IPsec lawas yang luas dengan ~4.000 baris kode kernel terverifikasi yang memanfaatkan primitif modern ChaCha20-Poly1305 dan Curve25519, mengikat kunci publik kriptografi langsung ke rute IP (`AllowedIPs`). Kernel Linux juga mempertahankan kerangka kerja `XFRM` untuk mengubah paket mentah menjadi paket terenkripsi IPsec Encapsulating Security Payload (ESP).
- **Konvergensi Perutean Dinamis (`OSPF` & `BGP`)**: Di dalam kampus perusahaan, Open Shortest Path First (`OSPF`) membanjiri Link-State Advertisements (`LSA`) sehingga semua router menyusun Link-State Database (`LSDB`) yang identik, mengeksekusi algoritma SPF Dijkstra untuk berkonvergensi di sekitar kegagalan tautan dalam hitungan milidetik. Di batas tepi, Border Gateway Protocol (`BGP`, port TCP 179) mengoordinasikan vektor jalur di seluruh Sistem Otonom global (`AS` / `ASN`).

---

## 3. Dasar-dasar

### Tag VLAN IEEE 802.1Q (4 Byte Dimasukkan Setelah MAC Sumber)

```
+---------------+---------------+---------------+---------------+---------------+
| Dst MAC (6 B) | Src MAC (6 B) | TPID: 0x8100  | TCI (2 B):    | EtherType (2B)|
|               |               | (2 bytes)     | PCP(3)|DEI|VID| (e.g. 0x0800) |
+---------------+---------------+---------------+---------------+---------------+
                                |<--------- 4-byte 802.1Q Tag --------->|
```

- **TPID (`0x8100`):** Pengenal Protokol Tag yang menandakan header 802.1Q mengikuti (`0x88a8` untuk pemberian tag ganda 802.1ad QinQ).
- **PCP (3 bit):** Prioritas Kelas Layanan 802.1p (`0–7`).
- **DEI (1 bit):** Hapus Indikator yang Memenuhi Syarat.
- **VID (12 bit):** $2^{12} = 4096$ nilai: `0` (khusus prioritas), `4095` (dicadangkan), **`1–4094`** VLAN yang dapat digunakan.
- **Dampak MTU:** Menambahkan 4 byte (frame Ethernet 1518 $\to$ 1522 byte). NIC/switch modern menangani hal ini secara transparan, meskipun terowongan bersarang (VXLAN + 802.1Q) memerlukan Jumbo MTU pada lapisan bawahnya.

### Mode Ikatan Linux (Driver `bonding`)
| Modus | Nama | Perlukah Beralih Dukungan? | Perilaku |
| :--- | :--- | :--- | :--- |
| `0` | `balance-rr` | Saluran Ether Statis | Round-robin per paket (dapat menyebabkan TCP out-of-order) |
| `1` | `active-backup` | **Tidak** | Satu NIC aktif, satu siaga; paling aman untuk sakelar yang tidak terkait |
| `4` | **`802.3ad` (LACP)** | **Ya (LACP)** | Negosiasi LACPDU dinamis + `xmit_hash_policy` (disarankan `layer3+4`) |
| `6` | `balance-alb` | Tidak | Penyeimbangan beban adaptif melalui manipulasi ARP |

### Perbandingan Terowongan & VPN (Matematika Overhead Enkapsulasi)
| Teknologi | Enkapsulasi | Overhead (Lapisan Bawah IPv4) | Mekanisme Kunci |
| :--- | :--- | :--- | :--- |
| **BAIK** | IP (`20B`, proto `47`) + GRE (`4B`) | **24 byte** | Tanpa kewarganegaraan; mendukung protokol multicast/routing (OSPF melalui GRE); **tidak terenkripsi** |
| **VXLAN** | IP (`20B`) + UDP (`8B`, `4789`) + VXLAN (`8B`) + Eth Dalam (`14B`) | **50 byte** | VNI 24-bit; merangkum frame L2 di atas L3; membutuhkan lapisan bawah MTU $\ge 1550$ |
| **Penjaga Kawat** | IP (`20B`) + UDP (`8B`) + WG (`32B` + tag AEAD + bantalan) | **60–80 byte** | Ruang kernel; `Noise_IKpsk2`, Kurva25519, ChaCha20-Poly1305; Perutean `AllowedIPs` ACL+ |
| **OpenVPN** | IP (`20B`) + UDP/TCP (`8/20B`, `1194`) + TLS/HMAC/IV | **~45–69 byte** | Daemon ruang pengguna melalui `/dev/net/tun`; Saluran kontrol X.509 PKI + TLS |
| **IPsec (IKEv2+ESP)** | IP (`20B`) + [UDP `4500` NAT-T (`8B`)] + ESP (`8B`+IV+ICV+pad) | **~56–73 byte** | IKEv2 (`UDP 500/4500`, misalnya, `strongSwan`) menegosiasikan SA; kernel **XFRM** mengenkripsi ESP |

### Perutean Dinamis: OSPF vs. BGP

```mermaid
flowchart LR
    subgraph AS65001["AS 65001 (Internal IGP: OSPF Area 0)"]
        R1["R1 (ABR)"] <-->|"OSPF LSAs (Protocol 89)"| R2["R2 (ASBR)"]
    end
    subgraph AS65002["AS 65002 (Peer / Cloud)"]
        R3["R3 (eBGP Border)"]
    end
    R2 <-->|"eBGP (TCP 179)"| R3
```


- **OSPF (RFC 2328, Protokol IP `89`):**
  - **Link-State & Dijkstra SPF:** Setiap router di suatu Area membanjiri **LSA** untuk membangun **LSDB** yang identik (grafik router dan biaya tautan, dengan $\text{Cost} = \text{Reference BW} / \text{Interface BW}$). Setiap router secara independen menjalankan algoritma **Dijkstra's Shortest Path First (SPF)** pada LSDB tersebut untuk menghitung pohon jalur terpendek bebas loop yang berakar pada dirinya sendiri.
  - **Area:** Desain hierarki; **Area 0 (Backbone)** harus menghubungkan semua area non-backbone melalui **ABRs** (Area Border Routers) untuk mencegah loop antar-area.
  - **LSA Utama:** Tipe 1 (Router), Tipe 2 (Jaringan, dari DR), Tipe 3 (Ringkasan, ABR), Tipe 5 (AS-Eksternal, ASBR).
  - **Negara Berdekatan:** `Down -> Init -> 2-Way (DR/BDR election on broadcast) -> ExStart -> Exchange -> Loading -> Full`. **Aturan Penting:** Kedua belah pihak harus menyetujui **ID Area, Subnet Mask, Pengatur Waktu Halo/Mati, Otentikasi, dan MTU Antarmuka** (ketidakcocokan MTU terhenti di `ExStart`!).
- **BGP-4 (RFC 4271, Port TCP `179`):**
  - **Path-Vector:** Mengiklankan awalan dengan `AS_PATH` yang dipesan (pencegahan loop: router menolak pembaruan apa pun yang berisi ASN-nya sendiri di `AS_PATH`).
  - **eBGP vs. iBGP:** **eBGP** rekan berada di ASN *berbeda* (TTL default `1`, memperbarui `NEXT_HOP` ke mandiri dan menambahkan ASN); **iBGP** rekan berada di ASN yang *sama* (memerlukan mesh penuh atau **Reflektor Rute** karena cakrawala terpisah iBGP melarang mengiklankan ulang rute yang dipelajari iBGP ke rekan iBGP lainnya).
  - **Urutan Pemilihan Jalur Terbaik BGP:**
    1. `Weight` tertinggi (khusus lokal Cisco/FRR)
    2. `LOCAL_PREF` tertinggi (preferensi keluar di seluruh AS)
    3. Berasal secara lokal (`network` / `redistribute`)
    4. `AS_PATH` terpendek
    5. `ORIGIN` Terendah (`IGP < EGP < Incomplete`)
    6. `MED` Terendah (Diskriminator Multi-Keluar, petunjuk masuk)
    7. `eBGP` melalui `iBGP`
    8. Biaya IGP terendah hingga `NEXT_HOP`
    9. ID Router Terendah (tie-breaker)

---

## 4. Arsitektur

### Linux VLAN-Aware Bridge vs. Subantarmuka Lama
- **Legacy (`eth0.10` + `br10`):** Memerlukan jembatan kernel terpisah per VLAN—skalanya buruk saat mengelola lusinan VLAN.
- **VLAN-Aware Bridge Modern (`br0` dengan `vlan_filtering 1`):** Sebuah jembatan Linux bertindak seperti saklar L2 yang dikelola: port ditetapkan `PVID` (`untagged`) untuk akses atau daftar VLAN `tagged` untuk trunk, dengan `SVI` opsional (antarmuka `br0.10` aktif `br0`) untuk perutean L3.

### Arsitektur Jaringan Cloud & Hibrid
Cloud VPC (AWS/GCP/Azure) mengimplementasikan **VXLAN/Geneve overlay yang ditentukan perangkat lunak** pada underlay pusat data fisik. Konektivitas hibrid menggabungkan **BGP melalui VPN IPsec** (untuk cadangan Internet terenkripsi) dengan sirkuit khusus (**AWS Direct Connect / Azure ExpressRoute**) yang diakhiri pada router BGP pelanggan atau **Transit Gateway**.

---

## 5. Mekanisme Internal

- **Perutean Cryptokey WireGuard (Mekanisme Mendalam):**
  Setiap rekan terikat pada daftar `PublicKey` dan `AllowedIPs` di dalam percobaan LPM kernel yang dilampirkan ke `wg0`:
  - *Keluar:* Kernel `ip route` mengarahkan paket untuk `192.168.50.10` ke `wg0` $\to$ WireGuard mencari `Dst IP` (`192.168.50.10`) dalam percobaan `AllowedIPs` $\to$ memilih rekan tunggal yang `AllowedIPs`-nya cocok paling lama, mengenkripsi dengan itu `PublicKey` rekan, dan mengirimkan UDP ke `Endpoint` rekan tersebut.
  - *Masuk:* WireGuard mendekripsi paket UDP menggunakan `PublicKey` pengirim $\to$ memverifikasi bahwa `Src IP` paket dalam ada di dalam *peer yang sama* `AllowedIPs` (anti-spoofing kriptografi bawaan!). Jika tidak, paket tersebut akan dibuang secara diam-diam.
- **Linux IPsec XFRM:** Userspace (`strongSwan` `charon`) menggunakan IKEv2 melalui UDP 500/4500, lalu menginstal **Kebijakan Keamanan (SP)** dan **Asosiasi Keamanan (SA)** ke dalam kernel XFRM (`ip xfrm state` / `ip xfrm policy`). Enkripsi bidang data berjalan sepenuhnya di ruang kernel.

---

## 6. Ketergantungan

| Ketergantungan | Komponen | Mengapa Diperlukan |
| :--- | :--- | :--- |
| **Modul Kernel** | `8021q`, `bridge`, `bonding`, `vxlan`, `ip_gre`, `wireguard`, `tun`, `xfrm_user` | Penandaan L2 dalam kernel, peralihan, LACP, overlay, dan kripto |
| **Alat Ruang Pengguna** | `iproute2` (`bridge`, `ip`), `wireguard-tools` (`wg`), `openvpn`, `frr` (`vtysh`), `strongswan` | Konfigurasi Netlink dan daemon bidang kontrol |
| **Kemampuan** | `CAP_NET_ADMIN`, `CAP_NET_BIND_SERVICE` | Membuat jembatan/terowongan, mengonfigurasi kunci WireGuard, mengikat BGP TCP 179 |

---

## 7. Antarmuka Baris Perintah

### Referensi Cepat (Ringkasan 13 Dimensi)

1. **`bridge` (`/usr/sbin/bridge`, `iproute2`):** Mengelola jembatan Linux FDB (`bridge fdb show`), pemfilteran VLAN (`bridge vlan show`), dan status port STP melalui `PF_BRIDGE` Netlink. `show` tanpa hak istimewa; `CAP_NET_ADMIN` untuk `add`/`del`/`set`. Kesalahan: `Operation not supported` saat `vlan_filtering 0`. (`man 8 bridge`).
2. **`wg` (`/usr/bin/wg`, `wireguard-tools`):** Mengonfigurasi/memeriksa antarmuka kernel WireGuard (`wg show`, `genkey`, `pubkey`, `syncconf`) melalui Generic Netlink. Membutuhkan `CAP_NET_ADMIN`. Keluar dari `0` sukses, kesalahan `1`. (`man 8 wg`).
3. **`openvpn` (`/usr/sbin/openvpn`, `openvpn`):** Daemon TLS VPN ruang pengguna membuat `tun`/`tap` melalui `/dev/net/tun`. Bendera: `--config`, `--dev tun|tap`, `--proto udp|tcp`, `--verb N`, `--genkey`. Membutuhkan `CAP_NET_ADMIN` (turun menjadi `nobody`). (`man 8 openvpn`).

---

### Pedagogi Perintah 10 Bagian Lengkap: `bridge`

#### A. Masalah & Motivasi
`brctl` lama (`bridge-utils`) tidak dapat mengonfigurasi pemfilteran VLAN 802.1Q pada satu jembatan, atau memeriksa entri penerusan VTEP jarak jauh VXLAN. `bridge` (bagian dari `iproute2`) menggunakan `PF_BRIDGE` Netlink untuk mengelola port akses (`pvid untagged`), port trunk (`tagged`), dan tabel MAC FDB.

#### B. Identitas Perintah
- **Biner:** `/usr/sbin/bridge`
- **Paket:** `iproute2` (Debian/Ubuntu), `iproute` (RHEL)
- **Subsistem:** `RTNETLINK` (`PF_BRIDGE`)

#### C. Tata Bahasa Sintaksis

```text
bridge [ -j | -p | -c ] { vlan | fdb | link | mdb } { show | add | del | set } dev DEV [ vid VID ] [ pvid ] [ untagged ] [ self ]
```


#### D. Penjelasan Token demi Token dari Perintah Nyata
Perintah:

```bash
sudo bridge vlan add dev br-va vid 10 pvid untagged
```

- `sudo`: `CAP_NET_ADMIN` diperlukan untuk mengubah tabel VLAN jembatan.
- `bridge vlan add`: Menambahkan entri keanggotaan VLAN pada port jembatan.
- `dev br-va`: Port budak jembatan (mis., `veth` atau `eth1`).
- `vid 10`: Menetapkan ID VLAN `10`.
- `pvid`: Menandai VLAN `10` sebagai **Port VLAN ID** (frame *ingress* yang tidak diberi tag yang datang dari host/namespace ditandai dengan VLAN 10 saat masuk ke `br0`).
- `untagged`: Menghapus tag 802.1Q pada *egress* menuju host/namespace—menjadikan `br-va` sebagai **port akses** standar!

#### E. Analisis Keputusan Rekayasa
- **Selalu hapus VLAN 1 default (`bridge vlan del dev <port> vid 1`)** pada port akses/trunk kecuali diperlukan secara eksplisit, untuk mencegah kebocoran VLAN 1 yang tidak diinginkan.
- **Bridge SVI (kata kunci `self`):** Saat menambahkan antarmuka VLAN L3 pada bridge itu sendiri (`ip link add link br0 name br0.10 type vlan id 10`), Anda harus menjalankan `sudo bridge vlan add dev br0 vid 10 self` agar bridge *port CPU* mengizinkan VLAN 10!

#### F. Semantik Input/Output
- `bridge vlan show` mencetak nama port dan flag `VLAN ID` (`PVID`, `Egress Untagged`).

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
$ bridge vlan show
port              vlan-id
br-va             10 PVID Egress Untagged
eth2              10
                  20
```

*(Di sini `br-va` adalah port akses di VLAN 10, dan `eth2` adalah trunk yang membawa VLAN 10 dan 20 yang diberi tag.)*

#### H. Variasi & Contoh Kontra
- **Periksa MAC yang dipelajari:** `bridge fdb show br br0`
- **Contoh tandingan (Melupakan `vlan_filtering 1`):** Menjalankan `bridge vlan add` di jembatan yang dibuat tanpa `vlan_filtering 1` gagal dengan `RTNETLINK answers: Operation not supported`.

#### I. Verifikasi & Pemecahan Masalah
- Verifikasi `cat /sys/class/net/br0/bridge/vlan_filtering` mengembalikan `1`.

#### J. Penemuan & Transfer
- `man 8 bridge`, `bridge vlan help`.

---

### Pedagogi Perintah 10 Bagian Lengkap: `wg`

#### A. Masalah & Motivasi
VPN tradisional (IPsec/OpenVPN) memerlukan daemon ruang pengguna yang berat, CA X.509, dan mesin status negosiasi yang kompleks. `wg` mengonfigurasi mesin status kriptografi dalam kernel WireGuard—menampilkan stempel waktu jabat tangan langsung, byte transfer, dan `AllowedIPs` tanpa menyentuh disk.

#### B. Identitas Perintah
- **Biner:** `/usr/bin/wg` (dan pembungkus bash `/usr/bin/wg-quick`)
- **Paket:** `wireguard-tools`
- **Subsistem:** Generic Netlink (keluarga `wireguard`, kernel Linux $\ge 5.6$)

#### C. Tata Bahasa Sintaksis

```text
wg { show [ IFACE ] | set IFACE [ listen-port PORT ] [ private-key FILE ] [ peer PUBKEY [ allowed-ips CIDR,... ] [ endpoint IP:PORT ] [ persistent-keepalive SEC ] ] | syncconf IFACE FILE | genkey | pubkey }
```


#### D. Penjelasan Token demi Token dari Perintah Nyata
Perintah:

```bash
sudo wg syncconf wg0 <(wg-quick strip wg0)
```

- `sudo`: Diperlukan `CAP_NET_ADMIN`.
- `wg syncconf wg0`: Hot-reload rekan/kunci pada antarmuka langsung `wg0` **tanpa merusak antarmuka atau menghentikan sesi TCP aktif** (tidak seperti `wg-quick down/up`).
- `<(wg-quick strip wg0)`: Substitusi proses Bash yang menjalankan `wg-quick strip wg0` untuk menghapus arahan `Address=`, `DNS=`, `PostUp=` (yang tidak dimengerti oleh kernel `wg` Netlink) dan meneruskan `[Interface]`/`[Peer]` murni konfigurasi ke `wg syncconf`.

#### E. Analisis Keputusan Rekayasa
- **`wg` vs `wg-quick`:** `wg` hanya mengonfigurasi kunci, port, titik akhir, dan `AllowedIPs`—itu *tidak* menetapkan alamat IP (`ip addr`) atau rute kernel (`ip route`). `wg-quick` adalah pembungkus praktis yang menjalankan `ip addr add` dan `ip route add` untuk setiap entri `AllowedIPs`.
- **NAT Traversal:** Tetapkan `persistent-keepalive 25` pada rekan-rekan di belakang NAT/firewall stateful sehingga mereka mengirimkan keepalive kecil yang diautentikasi setiap 25 detik agar pemetaan NAT tetap terbuka.

#### F. Semantik Input/Output
- `wg show` menyembunyikan `private key` (`(hidden)`) secara default, menampilkan `public key`, `listening port`, `peer`, `endpoint`, `allowed ips`, `latest handshake`, dan `transfer: X MiB received, Y MiB sent`.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
$ sudo wg show wg0
interface: wg0
  public key: xTIBA5rboUvnH4htodjb6e697QjLERt1NAB4mZqp8Dg=
  private key: (hidden)
  listening port: 51820

peer: 2n3P...k9Q=
  endpoint: 203.0.113.10:51820
  allowed ips: 10.200.0.2/32, 192.168.50.0/24
  latest handshake: 14 seconds ago
  transfer: 1.42 MiB received, 3.18 MiB sent
```


#### H. Variasi & Contoh Kontra
- **Buat pasangan kunci dengan aman (`umask 077`):** `wg genkey | tee privatekey | wg pubkey > publickey`
- **Contoh balasan (Tanpa Jabat Tangan):** Perhatikan bahwa WireGuard **senyap** hingga lalu lintas dikirim! Jika `latest handshake` tidak ada, kirim `ping` melintasi terowongan terlebih dahulu; jika masih gagal, periksa firewall UDP 51820 dan kunci publik yang tidak cocok.

#### I. Verifikasi & Pemecahan Masalah
- `latest handshake: < 2 minutes ago` membuktikan kemampuan jangkauan UDP dua arah dan kunci Curve25519 yang valid.

#### J. Penemuan & Transfer
- `man 8 wg`, `man 8 wg-quick`.

---

### Pedagogi Perintah 10 Bagian Lengkap: `openvpn`

#### A. Masalah & Motivasi
Meskipun WireGuard ideal untuk VPN situs-ke-situs dan klien modern berkemampuan UDP, firewall perusahaan yang membatasi sering kali memblokir semua UDP kecuali DNS (53) dan hanya mengizinkan TCP 443. OpenVPN menyediakan ruang pengguna TLS VPN yang matang yang mendukung UDP dan TCP (`--proto tcp`), pencabutan sertifikat (CRL) X.509, dan rute/DNS `push` dinamis ke klien.

#### B. Identitas Perintah
- **Biner:** `/usr/sbin/openvpn`
- **Paket:** `openvpn`
- **Subsistem:** Perangkat karakter `/dev/net/tun` + OpenSSL/mbedTLS

#### C. Tata Bahasa Sintaksis

```text
openvpn --config FILE [ --dev tun|tap ] [ --proto udp|tcp ] [ --verb N ] [ --genkey secret FILE ]
```


#### D. Penjelasan Token demi Token dari Perintah Nyata
Perintah:

```bash
sudo openvpn --config /etc/openvpn/server/server.conf --verb 4
```

- `sudo`: Diperlukan untuk membuka `/dev/net/tun`, mengikat port, dan menambahkan rute kernel.
- `--config /etc/openvpn/server/server.conf`: Membaca arahan dari file konfigurasi.
- `--verb 4`: Untuk sementara mengesampingkan verbositas log ke level 4 (menunjukkan jabat tangan TLS dan opsi yang didorong untuk debugging; produksi normal adalah `3`).

#### E. Analisis Keputusan Rekayasa
- **Selalu pilih `--proto udp` daripada `--proto tcp`:** Tunneling TCP di dalam TCP VPN menyebabkan **kehancuran TCP-over-TCP** (tumpukan TCP dalam dan luar mengirim ulang dan mundur secara eksponensial saat paket hilang). Hanya gunakan `--proto tcp --port 443` sebagai pengganti proxy perusahaan yang ketat.
- **`--dev tun` (rute L3) vs `--dev tap` (jembatan L2):** Selalu gunakan `tun` kecuali Anda secara khusus memerlukan protokol siaran L2/non-IP di seluruh VPN.

#### F. Semantik Input/Output
- Inisialisasi keluaran, negosiasi TLS, dan `Initialization Sequence Completed` ke `stdout` / `journald`.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
$ journalctl -u openvpn-server@server -n 5 --no-pager
... Initialization Sequence Completed
```


#### H. Variasi & Contoh Kontra
- **Buat kunci statis `tls-crypt`:** `openvpn --genkey secret /etc/openvpn/server/ta.key`
- **Contoh balasan (Kemiringan Jam):** Jika jam sistem server atau klien mati karena > validitas sertifikat atau jendela pemutaran ulang, OpenVPN gagal dengan `TLS Error: TLS key negotiation failed to occur within 60 seconds`.

#### I. Verifikasi & Pemecahan Masalah
- Verifikasi `ip addr show dev tun0` ada dan `ss -ulnp | grep 1194` menunjukkan OpenVPN mendengarkan.

#### J. Penemuan & Transfer
-`man 8 openvpn`.

---

## 8. Bahasa Konfigurasi

### 1. WireGuard `wg-quick` INI (`/etc/wireguard/wg0.conf`, `mode 0600`) — Karakter & Level Semantik

```ini
# /etc/wireguard/wg0.conf (chmod 600!)
[Interface]
PrivateKey = <base64_32B_key>
Address = 10.200.0.1/24
ListenPort = 51820

[Peer]
PublicKey = <peer_base64_pub_key>
AllowedIPs = 10.200.0.2/32, 192.168.50.0/24
Endpoint = 203.0.113.10:51820
PersistentKeepalive = 25
```


- **Aturan leksikal tingkat karakter:**
  - `[Interface]` dan `[Peer]`: Header bagian INI dengan braket persegi (`[Interface]` muncul satu kali; `[Peer]` berulang per rekan).
  - `=` : Pemisah nilai kunci (spasi di sekitar `=` adalah standar dan dipangkas).
  - `/` : Pemisah awalan CIDR wajib di `Address` dan `AllowedIPs` (`10.200.0.2/32`).
  - `,` : Pembatas daftar yang dipisahkan koma untuk beberapa CIDR di `AllowedIPs` (`10.200.0.2/32, 192.168.50.0/24`).
  - `:` : Memisahkan IP/nama host dari port UDP di `Endpoint` (`203.0.113.10:51820`, atau `[2001:db8::1]:51820` untuk IPv6).
  - `#` : Karakter komentar.
- **Level Semantik Dalam (`AllowedIPs` vs `ip route`):**
  - `AllowedIPs` **BUKAN** hanya firewall ACL—ia memprogram **dua** tabel berbeda secara bersamaan:
    1. **Tabel Perutean Cryptokey internal WireGuard** (digunakan oleh modul kernel `wireguard` untuk memetakan keluar `Dst IP -> Peer PublicKey` dan masuk `Src IP -> Peer PublicKey`).
    2. **Tabel perutean kernel Linux `main`** (diprogram oleh `wg-quick` melalui `ip route add 192.168.50.0/24 dev wg0`).
  - **Konsekuensi:** Menempatkan `0.0.0.0/0` di `AllowedIPs` memberitahu `wg-quick` untuk menyiapkan gateway default yang dirutekan kebijakan (`fwmark` + `ip rule`) yang mengirimkan *semua* lalu lintas Internet melalui `wg0`—jika Anda hanya ingin kanalisasi terbagi, cantumkan subnet jarak jauh saja!

### 2. Konfigurasi Server OpenVPN (`/etc/openvpn/server/server.conf`) — Tingkat Karakter & Semantik

```text
# /etc/openvpn/server/server.conf
port 1194
proto udp
dev tun
ca ca.crt
cert server.crt
key server.key
dh none
tls-crypt ta.key
server 10.8.0.0 255.255.255.0
push "route 192.168.50.0 255.255.255.0"
keepalive 10 120
user nobody
group nogroup
persist-key
persist-tun
```

- **Aturan leksikal tingkat karakter:**
  - Perintah **dibatasi spasi** (tidak ada tanda `=`!): `directive arg1 arg2`.
  - `#` atau `;`: Karakter komentar.
  - `"..."`: Kutipan ganda mengelompokkan argumen multi-kata di dalam `push "route 192.168.50.0 255.255.255.0"`.
- **Perilaku semantik:** `server 10.8.0.0 255.255.255.0` adalah **perintah makro** yang secara otomatis diperluas menjadi `mode server`, `tls-server`, `ifconfig 10.8.0.1 10.8.0.2`, `ifconfig-pool 10.8.0.4 10.8.0.251`, dan `route 10.8.0.0 255.255.255.0`. `dh none` menonaktifkan Diffie-Hellman lama dan mendukung ECDHE.

### 3. Perutean FRR (`frr.conf` / `vtysh`) untuk OSPF & BGP

```text
router ospf
 ospf router-id 10.255.0.1
 network 10.0.0.0/24 area 0
!
router bgp 65001
 bgp router-id 10.255.0.1
 neighbor 198.51.100.2 remote-as 65002
 !
 address-family ipv4 unicast
  network 203.0.113.0/24
 exit-address-family
```

- **Tingkat karakter:** `!` adalah pemisah bait/komentar; Indentasi 1 spasi/2 spasi menunjukkan subkonteks (`address-family` ditutup oleh `exit-address-family`).

---

## 9. Instalasi dan Implementasi

- **Debian / Ubuntu:**
  -`sudo apt update && sudo apt install -y iproute2 wireguard-tools openvpn frr`
  - Aktifkan daemon di `/etc/frr/daemons` (`ospfd=yes`, `bgpd=yes`), lalu `sudo systemctl restart frr`.
  - Sistem WireGuard: `sudo chmod 600 /etc/wireguard/wg0.conf && sudo systemctl enable --now wg-quick@wg0`.
- **RHEL / Rocky / AlmaLinux:**
  - `sudo dnf install -y iproute frr` (dan `epel-release` $\to$ `wireguard-tools openvpn`).
  - Catatan **SELinux** di RHEL: Sertifikat OpenVPN harus berada di `/etc/openvpn/` (`openvpn_etc_t`) atau dijalankan `sudo restorecon -Rv /etc/openvpn`.

---

## 10. Verifikasi dan Validasi

| Teknologi | Perintah | Indikator Sehat (Kriteria Validasi) | Indikator Kegagalan |
| :--- | :--- | :--- | :--- |
| **802.1Q / Jembatan** | `bridge vlan show` | VID yang diharapkan terdaftar (`PVID Egress Untagged` pada akses, ditandai pada trunk) | VID atau `vlan_filtering 0` |
| **Obligasi LACP** | `cat /proc/net/bonding/bond0` | `MII Status: up`, `Partner Oper Key` bukan nol, semua budak `up` | `Partner Mac Address: 00:00:00:00:00:00` |
| **Penjaga Kawat** | `sudo wg show` | `latest handshake: < 2 minutes ago`, penghitung `transfer` bertambah | Tidak ada `latest handshake` atau `0 B received` |
| **OSPF** | `sudo vtysh -c "show ip ospf neighbor"` | Nyatakan `Full/DR` atau `Full/BDR` atau `Full/-` (titik-ke-titik) | Terjebak di `Init`, `2-Way`, atau `ExStart` |
| **BGP** | `sudo vtysh -c "show bgp summary"` | Status menunjukkan jumlah awalan yang diterima (mis., `10`) | Terjebak di `Active`, `Connect`, atau `Idle` |

---

## 11. Pemecahan masalah

### Metode Diagnostik Rekayasa Terstruktur 10 Langkah (Hamparan, VPN & Perutean Dinamis)
1. **Tentukan Gejala:** Apakah **underlay** rusak (tidak ada jangkauan UDP/TCP) atau **overlay/bidang kontrol** salah dikonfigurasi?
2. **Verifikasi Konektivitas Underlay Terlebih Dahulu:** `ping -n <peer_underlay_ip>` dan `nc -zv <peer> 179` (untuk BGP). Jangan pernah men-debug overlay pada lapisan bawah yang rusak!
3. **Periksa 802.1Q / Bridge VLANs:** `bridge vlan show` — pastikan switch dan Linux menyetujui VLAN yang diberi tag vs. PVID yang tidak diberi tag, dan centang `vlan_filtering`.
4. **Periksa Status Mitra LACP:** `cat /proc/net/bonding/bond0` — jika `Partner Mac` semuanya nol, port switch tidak memiliki LACP `mode active`.
5. **Mendiagnosis Jabat Tangan WireGuard vs. Perutean:**
   - `latest handshake` $\to$ UDP 51820 tidak ada yang diblokir, `PublicKey` salah, atau `Endpoint` salah.
   - Jabat tangan berhasil, ping gagal $\to$ `AllowedIPs` kehilangan IP target di *kedua sisi*, atau `ip route` kehilangan `dev wg0`, atau `ip_forward=0`.
6. **Diagnosis Kegagalan TLS OpenVPN:** `journalctl -u openvpn-server@server` — periksa kecocokan kunci `tls-crypt`, kemiringan jam, dan firewall pada UDP 1194.
7. **Diagnosis OSPF Terjebak di `ExStart` / `Exchange`:** Klasik **Ketidakcocokan MTU** antar tetangga OSPF! Verifikasi kecocokan `ip link` MTU di kedua sisi.
8. **Diagnosis OSPF Terjebak di `Init` / `2-Way`:** Ketidakcocokan ID Area, ketidakcocokan subnet mask, ketidakcocokan Hello/Dead timer, atau multicast `224.0.0.5` diblokir.
9. **Diagnosis BGP Terjebak di `Active` / `Idle`:** Verifikasi keterjangkauan TCP 179, pencocokan `remote-as`, dan `ebgp-multihop` jika rekan tidak terhubung langsung.
10. **Remediasi & Validasi:** Perbaiki MTU/kunci/ASN/rute dan verifikasi ulang `wg show`, `show ip ospf neighbor`, atau `show bgp summary`.

---

## 12. Keamanan

- **VLAN Hopping:** Nonaktifkan port switch yang tidak digunakan, jangan pernah menggunakan VLAN 1 sebagai VLAN asli/pengguna, dan secara eksplisit memberi tag VLAN asli pada trunk.
- **Pengerasan VPN:**
  - WireGuard: `chmod 600 /etc/wireguard/*.conf`, gunakan `PresharedKey` untuk resistensi simetris pasca-kuantum.
  - OpenVPN: Menerapkan `tls-crypt` (mengenkripsi + mengautentikasi saluran kontrol) dan TLS 1.2/1.3 (`tls-version-min 1.2`).
- **Keamanan Perutean Dinamis:**
  - **OSPF:** Mengautentikasi kedekatan (`ip ospf message-digest-key` / SHA-256).
  - **BGP:** Selalu terapkan **daftar awalan** (batas awalan maksimal masuk/keluar), **Keamanan TTL (GTSM, RFC 5082)**, dan **validasi ROA RPKI** untuk mencegah pembajakan dan kebocoran rute.

---

## 13. Rekayasa Lanjutan

- **Kehancuran TCP-over-TCP:** Jangan pernah menjalankan OpenVPN melalui `--proto tcp` saat membawa lalu lintas TCP di dalam—pengatur waktu kontrol kemacetan ganda menyebabkan penurunan throughput secara eksponensial karena sedikit kehilangan paket. Selalu gunakan UDP untuk terowongan (GRE, VXLAN, WireGuard, OpenVPN UDP).
- **BGP EVPN + VXLAN:** ​​Pusat data modern menggantikan VXLAN banjir dan belajar dengan **MP-BGP EVPN** sebagai bidang kontrol, mendistribusikan pengikatan MAC/IP (rute `Type-2`) dan menekan banjir ARP/BUM.
- **Restart yang Anggun & BFD (Deteksi Penerusan Dua Arah):** Timer penahan default OSPF/BGP (40 dtk / 180 dtk) terlalu lambat untuk HA. **BFD (RFC 5880)** mendeteksi kegagalan tautan dalam waktu < 50 ms dan langsung memicu perutean ulang OSPF/BGP.

---

## 14. Laboratorium Praktis: Jembatan Sadar VLAN + Terowongan WireGuard dengan Injeksi Kesalahan

1. **Tujuan Pembelajaran:** Membangun jembatan Linux yang mendukung VLAN (`br0`) yang menghubungkan namespace di VLAN 10, menghubungkan dua namespace melalui WireGuard, dan memasukkan kesalahan Perutean Cryptokey `AllowedIPs`.
2. **Pengetahuan yang Diperlukan:** D1–D4, `bridge`, `wg`.
3. **Lingkungan yang Diperlukan:** Host Linux dengan modul kernel `iproute2`, `wireguard-tools`, `wireguard`.
4. **Topologi:**
   ```
   [ns-a (VLAN 10: 10.10.0.2/24)] --(akses pvid 10)-- [br0 (Host)] --(wg0: 10.99.0.1/30)<===> [ns-wg (wg1: 10.99.0.2/30)]
   ```
5. **Rencana Pengalamatan:** VLAN 10: `10.10.0.0/24`; Terowongan WireGuard: `10.99.0.0/30`.
6. **Kondisi Awal:** Memuat modul `sudo modprobe wireguard`.
7. **Tugas:**
   ``` pesta
   # Bagian A: Bridge + Namespace yang mendukung VLAN
   sudo ip netns tambahkan ns-a
   sudo ip link tambahkan va ketik dan nama rekan br-va
   sudo ip link set va netns ns-a
   sudo ip link tambahkan br0 ketik jembatan vlan_filtering 1
   sudo ip link setel br-va master br0
   sudo ip link set br0 up && sudo ip link set br-va up
   sudo jembatan vlan del dev br-va vid 1
   sudo bridge vlan tambahkan dev br-va vid 10 pvid tanpa tanda
   sudo ip -n ns-a addr tambahkan 10.10.0.2/24 dev va && sudo ip -n ns-a tautan atur va up

   # Bagian B: WireGuard antara root netns dan ns-wg
   sudo ip netns tambahkan ns-wg
   sudo ip link tambahkan tipe v-root dan nama rekan v-wg
   sudo ip link set v-wg netns ns-wg
   sudo ip addr tambahkan 172.30.0.1/30 dev v-root && sudo ip link atur v-root up
   sudo ip -n ns-wg addr tambahkan 172.30.0.2/30 dev v-wg && sudo ip -n ns-wg tautan set v-wg up

   K1=$(wg genkey) && P1=$(echo "$K1" | wg pubkey)
   K2=$(wg genkey) && P2=$(echo "$K2" | wg pubkey)

sudo ip link tambahkan wireguard tipe wg0
   sudo ip addr tambahkan 10.99.0.1/30 dev wg0
   gema "$K1" | sudo wg mengatur wg0 mendengarkan-port 51820 kunci pribadi /dev/stdin \
     rekan "$P2" diizinkan-ips 10.99.0.2/32 titik akhir 172.30.0.2:51820
   sudo ip link atur wg0 ke atas

   sudo ip -n ns-wg link tambahkan wireguard tipe wg1
   sudo ip -n ns-wg addr tambahkan 10.99.0.2/30 dev wg1
   gema "$K2" | sudo ip netns exec ns-wg wg set wg1 mendengarkan-port 51820 kunci pribadi /dev/stdin \
     peer "$P1" diperbolehkan-ips 10.99.0.1/32 titik akhir 172.30.0.1:51820
   sudo ip -n tautan ns-wg atur wg1 ke atas
   ```
8. **Perilaku yang Diharapkan:** `ping -c 2 10.99.0.2` berhasil; `sudo wg show wg0` menampilkan `latest handshake` dan penambahan byte.
9. **Perintah Verifikasi:**
   ``` pesta
   pertunjukan vlan jembatan sudo
   sudo wg tampilkan wg0
   ping -c 2 10.99.0.2
   ```
10. **Skenario Kegagalan (Injeksi Kesalahan — Penurunan Perutean Cryptokey WireGuard):**
    Ubah rekan `wg0` `allowed-ips` menjadi `10.99.0.99/32`:
    `sudo wg set wg0 peer "$P2" allowed-ips 10.99.0.99/32`
    Sekarang `ping -c 2 10.99.0.2` langsung gagal dengan `ping: sendmsg: Required key not available` (atau `Destination Host Unreachable`)!
11. **Panduan Mengatasi Masalah Sistematis:**
    - Jalankan `sudo wg show wg0` : perhatikan `allowed ips: 10.99.0.99/32` tidak cocok dengan `10.99.0.2`.
    - Pulihkan `allowed-ips 10.99.0.2/32` dan verifikasi pemulihan ping.
12. **Pembersihan dan Pemulihan:**
    ``` pesta
    sudo ip tautan del wg0 || benar
    sudo ip tautan del br0 || benar
    sudo ip tautan del v-root || benar
    sudo ip netns del ns-a || benar
    sudo ip netns del ns-wg || benar
    ```
13. **Eksperimen Lebih Lanjut:** Tambahkan SVI (`ip link add link br0 name br0.10 type vlan id 10`) pada `br0` (`bridge vlan add dev br0 vid 10 self`) dan rutekan `10.10.0.0/24` melintasi `wg0` ke `ns-wg`.

---

## 15. Penilaian

| Tingkat | Perintah Evaluasi |
| :--- | :--- |
| **Level 1 (Ingat)** | Nyatakan EtherType 802.1Q, port UDP VXLAN, dan port TCP BGP. |
| **Level 2 (Pemahaman)** | Jelaskan bagaimana `AllowedIPs` WireGuard menerapkan pemilihan rekan keluar dan anti-spoofing masuk. |
| **Tingkat 3 (Aplikasi)** | Tulis perintah `bridge vlan` untuk mengkonfigurasi `eth1` sebagai port akses di VLAN 20 dan `eth2` sebagai trunk yang membawa VLAN 10 dan 20. |
| **Level 4 (Analisis)** | Diagnosis kedekatan OSPF yang macet di `ExStart` dan sesi BGP yang macet di `Active`, dengan merinci perintah verifikasi yang tepat untuk masing-masing sesi. |
| **Level 5 (Arsitektur)** | Rancang jaringan cloud hibrid wilayah ganda yang menggabungkan AWS Direct Connect + BGP, failover IPsec/WireGuard, edge bond LACP, dan pusat data leaf-spine VXLAN/EVPN. |

---

## 16. Referensi

- **RFC 2328:** *OSPF Versi 2* (1998)
- **RFC 2784 / RFC 2890:** *Enkapsulasi Perutean Generik (GRE)* (2000)
- **RFC 4271:** *Protokol Gerbang Perbatasan 4 (BGP-4)* (2006)
- **RFC 4303:** *IP Enkapsulasi Muatan Keamanan (ESP)* (2005)
- **RFC 5340:** *OSPF untuk IPv6 (OSPFv3)* (2008)
- **RFC 7296:** *Protokol Pertukaran Kunci Internet Versi 2 (IKEv2)* (2014)
- **RFC 7348:** *Jaringan Area Lokal Virtual yang Dapat Diperluas (VXLAN)* (2014)
- **IEEE 802.1Q / 802.1AX:** *VLAN / Agregasi Tautan (LACP)*
- **Halaman manual Linux:** `bridge(8)`, `wg(8)`, `wg-quick(8)`, `openvpn(8)`, `ip-xfrm(8)`
- **Dokumentasi Kernel Linux:** `Documentation/networking/bonding.rst`, `Documentation/networking/vxlan.rst`
