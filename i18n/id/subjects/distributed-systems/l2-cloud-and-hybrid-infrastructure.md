---
i18n:
  source: subjects/distributed-systems/l2-cloud-and-hybrid-infrastructure.md
  source_hash: 79c59e2e381f
  status: translated
---

# L2: Infrastruktur Cloud dan Hibrid

---

## 1. Pendahuluan dan Definisi Masalah

### Apa Itu Teknologi Ini
**Infrastruktur Cloud dan Hibrid** mencakup komputasi, jaringan, identitas, dan perutean edge yang ditentukan perangkat lunak yang digunakan untuk mengoperasikan sistem terdistribusi di seluruh penyedia cloud publik (AWS, Azure, GCP) dan pusat data lokal. Daripada menggunakan switch fisik dan mengonfigurasi VLAN statis secara manual, para teknisi menentukan **Virtual Private Clouds (VPC/VNets)**, **Identity and Access Management (IAM)** batas kepercayaan, **interkoneksi hibrid yang dirutekan BGP**, **Anycast global ingress**, dan **deklarative Infrastructure as Code (IaC)** bidang kendali.

### Masalah Apa yang Dipecahkan
1. **Elastisitas & Efisiensi Modal:** Penyediaan komputasi dan kapasitas jaringan melalui API dalam hitungan detik, bukan siklus pengadaan perangkat keras yang memakan waktu 8–12 minggu.
2. **Isolasi Multi-Penyewa:** Menjalankan beban kerja yang tidak tepercaya pada hypervisor fisik bersama dan jaringan pendukung dengan isolasi L2/L3 tervirtualisasi dan kriptografi yang ketat.
3. **Penahanan Jangkauan Global & Radius Ledakan:** Mengisolasi kesalahan ke Availability Zone (AZ) dan Wilayah sambil mengarahkan pengguna ke Point of Presence (PoP) edge terdekat yang sehat.
4. **Kontinuitas Hibrid:** Menjembatani pusat data lokal yang lama, beban kerja yang diatur, dan layanan cloud-native melalui sirkuit pribadi yang deterministik, terenkripsi, atau khusus.

### Mengapa Masalah Itu Ada
Pusat data multi-penyewa tidak dapat memberikan akses siaran L2 mentah kepada penyewa ke switch fisik Top-of-Rack (ToR) atau peralatan firewall fisik per pelanggan. Sebaliknya, penyedia cloud memisahkan **jaringan hamparan virtual** (enkapsulasi mirip VXLAN/GENEVE, tabel alur SDN) dari **lapisan bawah fisik**, dan mengganti perimeter jaringan fisik dengan **bidang kontrol yang berpusat pada identitas (IAM)** dan **firewall virtual stateful (Grup Keamanan)**.

### Alternatif dan Motivasi Sejarah
- **Kolokasi + Penyediaan Bare-Metal:** Keekonomian unit yang dapat diprediksi pada skala kondisi mapan yang besar, namun elastisitasnya lambat dan overhead operasional yang tinggi untuk kehadiran Anycast/multi-wilayah global.
- **Cloud Pribadi Lokal (OpenStack / VMware VCF):** Menghadirkan API mirip cloud di lokasi, namun masih dibatasi oleh batas kapasitas fisik dan manajemen siklus hidup perangkat keras.
- **Public Cloud + Hybrid Interconnect:** Menggabungkan API cloud publik elastis dengan tautan pribadi khusus (Direct Connect / ExpressRoute) dan BGP/IPsec untuk sistem lokal yang teregulasi atau sensitif terhadap latensi.

---

## 2. Sejarah dan Terminologi

### Evolusi Sejarah
- **2006–2009 — Kemunculan IaaS & VPC:** AWS meluncurkan EC2/S3 (2006) awalnya pada jaringan bersama datar ("EC2-Classic"), kemudian memperkenalkan **Amazon VPC** (2009) untuk menyediakan subnet RFC 1918 yang terisolasi, tabel rute, dan gateway VPN.
- **2010–2015 — SDN Overlay & Cloud IAM:** Penyedia mengganti peralatan L2/L3 perangkat keras dengan pengontrol SDN khusus (misalnya, AWS Nitro/Hyperplane, Google Andromeda, Azure VFP) dan IAM JSON/RBAC yang terperinci dengan kredensial STS sementara.
- **2016–Sekarang — Transit Hubs, Anycast & FinOps:** Transit Gateway menggantikan $O(N^2)$ peering mesh VPC; penyedia cloud menerapkan jaringan edge Anycast global (CloudFront, Cloudflare, GCP Global LB); **FinOps** muncul sebagai suatu disiplin ilmu karena variabel cloud egress dan kapasitas idle melampaui belanja modal perangkat keras.

### Arsitektur Cloud dan Primitif Jaringan Hibrida
Merancang infrastruktur hibrida yang terukur menuntut pemahaman mendalam tentang batas-batas jaringan dan otorisasi cloud yang ditentukan perangkat lunak:
- **Tingkat Tanggung Jawab Layanan Cloud (`IaaS` / `PaaS` / `SaaS`)**: Spektrum tanggung jawab bersama. Infrastructure as a Service mengelola perangkat keras fisik dan virtualisasi; Platform as a Service mengabstraksikan pemeliharaan OS dan penskalaan runtime; Software as a Service mengelola pengiriman aplikasi end-to-end.
- **Jaringan Virtual yang Ditentukan Perangkat Lunak (`VPC` / `VNet`)**: Jaringan overlay Layer 3 logis yang terisolasi (seperti AWS Virtual Private Cloud atau Azure Virtual Network) yang menyediakan blok CIDR RFC 1918 yang terisolasi, tabel perutean perangkat lunak, dan endpoint gateway yang terpisah dari perangkat keras fisik yang mendasarinya.
- **Zona Ketersediaan (`AZ`)**: Satu atau lebih pusat data yang terpisah secara fisik dalam satu Wilayah metropolitan dengan jaringan listrik independen, infrastruktur pendingin, dan fabric jaringan, yang dihubungkan melalui tautan serat optik berkecepatan tinggi dengan latensi di bawah 2 ms.
- **Mekanisme Perutean Keluar (`IGW` vs. `NAT GW`)**: Internet Gateway (`IGW`) menyediakan pemetaan 1:1 stateless antara alamat IP publik dan privat untuk subnet publik. NAT Gateway (`NAT GW`) menyediakan SNAT keluar stateful untuk subnet privat, melindungi beban kerja backend dari lalu lintas internet masuk yang tidak diminta.
- **Interkoneksi Hub-and-Spoke (`TGW`)**: Transit Gateway berfungsi sebagai router virtual Layer 3 regional, menghubungkan ribuan VPC, pusat data lokal (on-premise), dan endpoint VPN tanpa kerumitan kombinatorial dari peering VPC full-mesh.
- **Penyaringan Perimeter vs. Jaringan (`SG` vs. `NACL`)**: Grup Keamanan (`SG`) adalah firewall stateful yang dilampirkan langsung ke antarmuka jaringan elastis (`ENI`), mengevaluasi aturan yang hanya mengizinkan (allow-only). Network Access Control Lists (`NACL`) adalah filter paket stateless yang diterapkan pada batas subnet yang mengevaluasi aturan izinkan dan tolak terurut.
- **Federasi Identitas & Layanan Token (`IAM` / `STS`)**: Kerangka kerja identitas cloud. Security Token Services mengeluarkan kredensial kriptografi berumur pendek (`AssumeRole`) melalui federasi OpenID Connect (`OIDC`), menghilangkan kunci akses API jangka panjang yang statis.
- **Interkoneksi Hibrida Khusus (`Direct Connect` / `ExpressRoute`)**: Sirkuit privat fisik yang berakhir di router edge cloud menggunakan trunking VLAN IEEE 802.1Q dan peering BGP dinamis, melewati internet publik untuk latensi deterministik dan throughput tinggi.
- **Perutean Anycast Global**: Arsitektur perutean di mana PoP edge yang tersebar secara geografis mengiklankan awalan BGP yang identik, memungkinkan router internet upstream mengarahkan klien ke titik keberadaan topologis terdekat.
- **Batas Pemulihan Bencana & Disiplin FinOps**: Recovery Point Objectives (`RPO`) dan Recovery Time Objectives (`RTO`) menetapkan batas ketahanan. Operasi keuangan cloud (`FinOps`) menyelaraskan keputusan arsitektur dengan keekonomian biaya unit dan efisiensi egress.

---

## 3. Dasar-dasar

### 3.1 Model Layanan Cloud & Tanggung Jawab Bersama
| Lapisan | Lokal | IaaS (EC2/GCE) | PaaS (RDS/Mesin Aplikasi) | SaaS (M365/Kepingan Salju) |
| :--- | :--- | :--- | :--- | :--- |
| **Data, IAM & Klasifikasi** | Pelanggan | Pelanggan | Pelanggan | Pelanggan |
| **Kode Aplikasi & Waktu Proses** | Pelanggan | Pelanggan | Pelanggan | Penyedia |
| **OS, Patching & Host Firewall** | Pelanggan | Pelanggan | Penyedia | Penyedia |
| **Hypervisor, Jaringan & Fisik** | Pelanggan | Penyedia | Penyedia | Penyedia |

### 3.2 Primitif Jaringan Cloud
- **Perencanaan CIDR:** Mengalokasikan blok RFC 1918 yang tidak tumpang tindih (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`) di seluruh wilayah, lingkungan, dan jaringan lokal. CIDR yang tumpang tindih merusak perutean Transit Gateway dan memerlukan terjemahan NAT yang rumit.
- **Subnet Publik vs. Pribadi:** Ditentukan hanya oleh **Tabel Rute**:
  - *Subnet Publik:* Rute default `0.0.0.0/0 -> Internet Gateway (IGW)`. Instance memerlukan IPv4/IPv6 publik untuk berkomunikasi secara eksternal.
  - *Subnet Pribadi:* Rute default `0.0.0.0/0 -> NAT Gateway` (untuk internet keluar saja) atau tidak ada rute `0.0.0.0/0` (terisolasi sepenuhnya).
- **Grup Keamanan vs. NACL:**
  - **Grup Keamanan:** Stateful (lalu lintas kembali diizinkan secara otomatis), mengevaluasi semua aturan bersama-sama (hanya izin), dapat mereferensikan ID Grup Keamanan lainnya (keanggotaan dinamis).
  - **NACLs:** Stateless (harus secara eksplisit mengizinkan port pengembalian masuk *dan* ephemeral `1024-65535`), dievaluasi dalam urutan nomor aturan menaik, mendukung aturan `DENY` eksplisit.

### 3.3 Dasar-Dasar Cloud IAM
IAM cloud modern mengevaluasi otorisasi menggunakan model **Default Deny -> Explicit Deny -> Explicit Allow**:
1. **Otentikasi:** Memverifikasi prinsipal (Peran IAM, identitas gabungan OIDC, Identitas Beban Kerja). Kunci akses statis yang berumur panjang adalah anti-pola; gunakan **kredensial sementara STS** (`AssumeRole` / IMDSv2).
2. **Otorisasi:** Mengevaluasi kebijakan berbasis identitas, kebijakan berbasis sumber daya (misalnya, kebijakan bucket S3, kebijakan kunci KMS), **Batas Izin**, dan **Kebijakan Kontrol Layanan (SCP)** di tingkat organisasi. `Deny` eksplisit di mana saja akan menimpa semua pernyataan `Allow`.

### 3.4 Anycast BGP, ECMP, dan Hashing Konsisten
- **GeoDNS / DNS Berbasis Latensi:** DNS otoritatif mengembalikan data A/AAAA yang berbeda berdasarkan IP penyelesai klien/Subnet Klien EDNS (ECS). Tergantung pada penundaan cache TTL DNS selama failover.
- **BGP Anycast & ECMP:** Beberapa edge PoP mengumumkan awalan `/24` IPv4 (atau `/48` IPv6) yang sama melalui BGP. Router internet memilih PoP terdekat menggunakan rantai pemutus **BGP Best-Path Selection**:
  1. Tertinggi **Preferensi Lokal** (intra-AS) $\rightarrow$ 2. Terpendek **AS-Path** $\rightarrow$ 3. Terendah **Asal** (`IGP < EGP < Incomplete`) $\rightarrow$ 4. Terendah **MED** (Diskriminator Multi-Exit) $\rightarrow$ 5. **eBGP** lebih disukai daripada iBGP $\rightarrow$ 6. **metrik IGP** terendah ke lompatan berikutnya $\rightarrow$ 7. **ID Router** terendah.
  Jika ada beberapa jalur dengan biaya yang sama, router menerapkan **ECMP (Equal-Cost Multi-Path)** hashing 5 tupel:
  $$\text{path\_index} = \text{hash}(\text{src\_ip},\; \text{dst\_ip},\; \text{proto},\; \text{src\_port},\; \text{dst\_port}) \bmod N$$
  *Mengapa TCP Stateful Membutuhkan Hashing yang Konsisten (Maglev):* Dengan hashing modulo yang naif ($\bmod N$), jika $N$ berubah dari $10$ menjadi $9$ (router/backend gagal atau BGP gagal), $\sim 90\%$ aliran di-hash ulang ke backend yang berbeda dan menghapus status TCP (`RST`). **Hashing yang konsisten** (seperti tabel pencarian **Maglev** Google) memastikan hanya aliran $\sim 1/N$ yang berpindah saat backend berubah, sehingga menjaga koneksi TCP di seluruh pembaruan topologi.

---

## 4. Arsitektur

### 4.1 Arsitektur Jaringan Cloud Hybrid Hub-and-Spoke

```mermaid
flowchart TB
    subgraph OnPrem["On-Premises Data Center (10.100.0.0/16)"]
        Router["Customer Edge Router\n(BGP ASN 65010)"]
    end

    subgraph CloudRegion["Cloud Region (us-east-1)"]
        DX["Direct Connect / VGW\n(BGP ASN 64512)"]
        VPN["Site-to-Site IPsec VPN\n(Backup Path, Worse MED/AS-Path)"]
        TGW["Transit Gateway (Regional L3 Hub)"]

        subgraph ProdVPC["Prod VPC (10.10.0.0/16)"]
            PubSub["Public Subnet\n(ALB / NAT GW -> IGW)"]
            PrivSub["Private Subnet\n(App / EKS Nodes)"]
            DBSub["Isolated DB Subnet\n(No 0.0.0.0/0)"]
        end

        subgraph SharedVPC["Shared Services VPC (10.20.0.0/16)"]
            DNS["Private DNS Resolver\n& Bastion / KMS"]
        end
    end

    Router <-->|"802.1Q + eBGP (Primary)"| DX
    Router <-->|"IKEv2/ESP + BGP (Failover)"| VPN
    DX <--> TGW
    VPN <--> TGW
    TGW <--> ProdVPC
    TGW <--> SharedVPC
```


### 4.2 Pola Ketersediaan Tinggi Multi-Wilayah
| Pola | Arsitektur | RPO | RTO | Biaya & Kompleksitas |
| :--- | :--- | :--- | :--- | :--- |
| **Cadangkan & Pulihkan** | Snapshot berkala direplikasi lintas wilayah; infra disediakan sesuai permintaan melalui IaC. | Jam | Jam | Biaya terendah |
| **Lampu Percontohan** | Core DB direplikasi lintas wilayah; komputasi diskalakan pada 0/minimal hingga failover. | Detik–Menit | Menit | Rendah–Sedang |
| **Siaga Hangat** | Salinan tumpukan penuh yang diperkecil berjalan terus-menerus di wilayah sekunder. | Detik | Menit | Sedang–Tinggi |
| **Aktif-Aktif (Multi-Wilayah)** | Lalu lintas dilayani secara bersamaan dari wilayah $\ge 2$ melalui Anycast/GeoDNS; DB multi-wilayah (CockroachDB, Spanner, DynamoDB Global Tables). | Mendekati Nol | Detik | Biaya tertinggi; latensi replikasi lintas wilayah & penanganan konflik |

---

## 5. Mekanisme Internal

### 5.1 Enkapsulasi & Virtualisasi Paket Cloud SDN
Di VPC cloud, VM tamu tidak mengirimkan frame Ethernet mentah ke fabric fisik:
1. VM mengirimkan paket IP ke virtio/ENA NIC (`eth0`).
2. **saklar virtual/kartu Nitro** hypervisor mencegat paket, mencari tabel perutean VPC dan tabel koneksi Grup Keamanan di ruang perangkat keras/kernel, dan **merangkum** paket di dalam **header overlay UDP mirip VXLAN/GENEVE** yang dialamatkan ke IP underlay fisik hypervisor tujuan.
3. Karena VPC cloud mengemulasi perutean L3 di atas overlay SDN, **siaran/multicast L2 (banjir ARP)** ditekan; bidang kendali SDN menjawab permintaan ARP secara lokal di hypervisor.
4. **IMDSv2 (Layanan Metadata Instance):** Hypervisor mencegat permintaan HTTP `169.254.169.254` link-lokal dan menerapkan header token sesi (`X-aws-ec2-metadata-token`) ditambah IP TTL=1 (token `PUT`) untuk mencegah serangan SSRF mencuri kredensial IAM role.

### 5.2 Mekanisme Perutean Hibrid (IPsec + BGP + MTU Math)
- **IPsec Situs-ke-Situs (RFC 4301/7296):** Bernegosiasi **IKEv2** Fase 1 (bidang kontrol, UDP `500`/`4500` NAT-T) dan Fase 2 **ESP** (bidang data, protokol IP `50` atau `4500` yang dienkapsulasi UDP) Asosiasi Keamanan (SA).
- **Direct Connect + VPN Failover:** Lebih memilih Direct Connect daripada IPsec VPN menggunakan **AS-Path prepending** (jalur AS lebih pendek pada Direct Connect) atau **Local Preference** (lebih tinggi pada Direct Connect) daripada hanya mengandalkan pencocokan awalan terpanjang, sehingga memastikan perutean simetris.
- **MTU & MSS Penjepitan Matematika:**
  MTU Ethernet standar adalah `1500` byte. IPsec ESP dengan NAT-T menambahkan:
  $$20\text{B (outer IP)} + 8\text{B (UDP 4500)} + 8\text{B (ESP hdr)} + 8\text{B (IV)} + \le 15\text{B (padding)} + 16\text{B (GCM ICV)} \approx 75\text{ bytes}$$
  Jadi MTU terowongan yang efektif adalah $\sim 1419\text{–}1425\text{ bytes}$. Mengurangi `20B IP + 20B TCP` menghasilkan **penjepit MSS TCP sebesar `1360` byte** (`1360 + 40 = 1400 < 1419`), mencegah black-holing diam-diam ketika firewall perantara menghapus ICMP `Fragmentation Needed`.

---

## 6. Ketergantungan

| Komponen | Ketergantungan yang Diperlukan | Mengapa Diperlukan |
| :--- | :--- | :--- |
| **Cloud VPC & Beban Kerja** | Paket CIDR yang tidak tumpang tindih, penyelesai DHCP/DNS (`VPC+2` atau `168.63.129.16`), NTP (`169.254.169.123` / Chrony). | Tabel perutean memerlukan CIDR unik; Token IAM STS dan sertifikat TLS gagal jika jam miring melebihi 5 menit. |
| **IPsec Hibrida + BGP** | IP tepi statis publik, UDP `500`/`4500` + IP proto `50` diizinkan, `strongSwan` (`swanctl`) atau `Libreswan`, `FRR` (`bgpd`), `net.ipv4.ip_forward=1`. | Pertukaran kunci IKEv2 dan NAT-T memerlukan UDP `500/4500`; failover dinamis memerlukan BGP keepalives/hold-timer. |
| **Orkestrasi IaC (Terraform/OpenTofu)** | Backend status jarak jauh dengan penguncian (misalnya, versi S3 + DynamoDB atau GCS +), kredensial OIDC/STS CI, plugin penyedia. | Mencegah korupsi status `apply` secara bersamaan dan menghilangkan rahasia statis yang berumur panjang di pelari CI. |

---

## 7. Antarmuka Baris Perintah

### 7.1 `swanctl` — Pedagogi Perintah 10 Bagian Lengkap

- **A. Masalah & Motivasi:** Alat `ipsec` (`ipsec.conf`/`starter`) warisan sintaksis konfigurasi campuran dengan dump status kasar. StrongSwan Linux modern memisahkan daemon `charon` IKEv2 dari `swanctl`, yang berkomunikasi melalui soket biner **VICI** (Versatile IKE Control Interface) untuk memuat konfigurasi secara atom, memeriksa Asosiasi Keamanan (SA), dan mendiagnosis kegagalan negosiasi Fase 1/Fase 2.
- **B. Identitas Perintah:** `/usr/sbin/swanctl` (`strongswan-swanctl` di Debian/Ubuntu; `strongswan` di RHEL/EPEL).
- **C. Tata Bahasa Sintaks:** `swanctl --<command> [options]`
- **D. Penjelasan Token demi Token:**
  ``` pesta
  sudo swanctl --list-sas --ike aws-tunnel1
  ```
  - `swanctl`: Memanggil CLI klien VICI.
  - `--list-sas`: Kueri `charon` untuk semua terowongan IKEv2 (Fase 1) dan CHILD_SA / ESP (Fase 2) yang aktif.
  - `--ike aws-tunnel1`: Memfilter output ke koneksi IKE bernama `aws-tunnel1` (didefinisikan dalam `/etc/swanctl/conf.d/*.conf`).
- **E. Analisis Keputusan Rekayasa (IPsec VTI vs. GRE melalui IPsec vs. VPN Berbasis Kebijakan):**
  - **VPN Berbasis Kebijakan:** Menggunakan pemilih lalu lintas XFRM statis (`local_ts = 10.100.0.0/16`, `remote_ts = 10.10.0.0/16`). Tidak dapat menjalankan protokol perutean dinamis (BGP) atau ECMP dengan bersih.
  - **GRE melalui IPsec:** Mengenkapsulasi IP di dalam GRE (menambahkan overhead tambahan 4–24 byte) dan kemudian mengenkripsi paket GRE dalam Mode Transportasi IPsec. Mendukung multicast/OSPF, tetapi membuang-buang MTU.
  - **VTI IPsec Berbasis Rute (Antarmuka Terowongan Virtual — Pilihan untuk Cloud):** Menggunakan pemilih lalu lintas wildcard `0.0.0.0/0` yang terikat ke antarmuka kernel `vti0` melalui tanda `if_id_in`/`if_id_out` XFRM. Daemon perutean standar (`FRR`/`bgpd`) menjalankan eBGP langsung melalui `vti0` dengan **overhead GRE nol** dan **ECMP** asli di terowongan ganda.
- **F. Semantik Input/Output:** Membaca `/etc/swanctl/swanctl.conf` dan `/etc/swanctl/conf.d/*.conf`; mencetak status SA (`ESTABLISHED`, `INSTALLED`), SPI, dan penghitung `bytes_i`/`bytes_o` ke `stdout`; VICI/kesalahan parsing ke `stderr`.
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi:**
  ``` pesta
  sudo swanctl --load-all # Memuat koneksi + PSK/sertifikat secara atom
  sudo swanctl --list-sas # Verifikasi DIDIRIKAN & DIINSTAL
  sudo ip xfrm state # Verifikasi silang SPI kernel dan cipher suite
  ```
- **H. Variasi & Contoh Kontra:**
  - *Variasi:* `sudo swanctl --initiate --child vti-child` (membuka terowongan secara manual alih-alih menunggu `dpd_action=start` atau lalu lintas menarik).
  - *Contoh tandingan:* Mengedit `/etc/swanctl/conf.d/*.conf` dan menjalankan `systemctl restart strongswan` alih-alih `swanctl --load-all`—menghilangkan semua terowongan aktif jika tidak diperlukan.
- **SAYA. Verifikasi & Pemecahan Masalah:**
  - `no proposal chosen` → Cipher IKE/ESP, PRF, atau grup DH tidak cocok dengan gateway VPN cloud.
  - `AUTHENTICATION_FAILED` → Kunci yang dibagikan sebelumnya (PSK) atau identitas IKE (`local.id` di belakang NAT) tidak cocok.
- **J. Penemuan & Transfer:** `man swanctl`, `man swanctl.conf`, `swanctl --help`.

### 7.2 `vtysh` — Pedagogi Perintah 10 Bagian Lengkap

- **A. Masalah & Motivasi:** FRRouting membagi protokol perutean menjadi daemon Linux terpisah (`zebra` untuk kernel Netlink RIB/FIB, `bgpd` untuk BGP). `vtysh` menyediakan satu CLI bergaya Cisco/IOS terpadu untuk memeriksa status tetangga BGP, daftar awalan, jalur AS, dan rute langsung tanpa memulai ulang daemon.
- **B. Identitas Perintah:** `/usr/bin/vtysh` (paket `frr` di Debian/Ubuntu & RHEL).
- **C. Tata Bahasa Sintaks:** `vtysh -c "<command>"` (batch/skrip) atau `vtysh` (TTY interaktif).
- **D. Penjelasan Token demi Token:**
  ``` pesta
  sudo vtysh -c "tampilkan bgp ipv4 unicast tetangga 169.254.10.1 rute yang diterima"
  ```
  - `vtysh`: Memanggil shell terintegrasi FRR.
  - `-c "..."`: Menjalankan satu perintah non-interaktif dan keluar (ideal untuk skrip dan verifikasi).
  - `show bgp ipv4 unicast`: Kueri `bgpd` untuk kelompok alamat unicast IPv4.
  - `neighbors 169.254.10.1 received-routes`: Menampilkan semua awalan yang diiklankan oleh rekan VGW/TGW cloud *sebelum* pemfilteran `route-map` masuk (memerlukan `soft-reconfiguration inbound` atau Penyegaran Rute BGP).
- **E. Analisis Keputusan Rekayasa (Perutean Dinamis BGP vs. Rute Statis):**
  - **Rute Statis:** Sederhana untuk satu tautan, namun tidak dapat mendeteksi lubang hitam upstream yang senyap atau secara otomatis melakukan failover antara Direct Connect dan VPN IPsec cadangan.
  - **eBGP:** Mendeteksi kegagalan rekan melalui hold-timer (`keepalive 10s`, `hold 30s`) atau BFD (sub-detik), mendukung **ECMP** aktif/aktif di seluruh terowongan VPN ganda, dan mengontrol simetri melalui **AS-Path prepending** dan **Local Preference**.
- **F. Semantik Input/Output:** Membaca `/etc/frr/frr.conf`; menghasilkan tabel tetangga BGP, entri RIB/FIB, dan jalur AS ke `stdout`. Keluar dari `0` jika berhasil; bukan nol pada kesalahan soket daemon atau sintaksis tidak valid.
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi:**
  ``` pesta
  sudo vtysh -c "tampilkan ringkasan bgp"
  ip rute tampilkan proto bgp # Konfirmasi rute BGP yang diinstal zebra ke dalam kernel FIB
  ```
- **H. Variasi & Contoh Kontra:**
  - *Variasi:* `sudo vtysh -c "clear bgp 169.254.10.1 soft in"` (evaluasi ulang peta rute yang tidak mengganggu tanpa merusak sesi TCP `179`).
  - *Contoh tandingan:* Menjalankan `clear bgp *` (hard reset) dalam produksi—menghancurkan semua sesi BGP dan menurunkan lalu lintas selama konvergensi.
- **SAYA. Verifikasi & Pemecahan Masalah:** Tetangga terjebak di `Active` atau `Connect` → TCP `179` diblokir oleh firewall/NACL, IP peer salah, atau `ebgp-multihop` hilang saat melakukan peering melalui loopback.
- **J. Penemuan & Transfer:** `man vtysh`, penyelesaian `?` interaktif.

---

### Referensi Singkat (Ringkasan 13 Dimensi)
- **`aws` CLI:** `/usr/local/bin/aws` (AWS CLI v2); `aws [global] <svc> <op> [params]`; `--region`, `--profile`, `--output`, `--query` (JMESPath), `--dry-run`; keluar dari `0` oke, API `255` err, sintaks `2`; `aws sts get-caller-identity`; `aws help`.
- **`swanctl`:** `/usr/sbin/swanctl`; `swanctl --<cmd>`; `--load-all`, `--list-sas`, `--initiate`, `--terminate`; `/etc/swanctl/conf.d/*.conf`; grup `root`/VICI; `man swanctl`.
- **`vtysh`:** `/usr/bin/vtysh` (`frr`); `vtysh -c "<cmd>"`; `/etc/frr/frr.conf`; grup `root`/`frrvty`; `man vtysh`.

---

## 8. Bahasa Konfigurasi

### 8.1 Bahasa Kebijakan AWS IAM (Tingkat Karakter & Analisis Semantik)
- **Parser:** Parser RFC 8259 JSON yang ketat dievaluasi oleh mesin otorisasi AWS IAM pada setiap permintaan API.
- **Peraturan Tingkat Karakter:**
  - **JSON Ketat:** Kunci dan nilai string **harus** menggunakan tanda kutip ganda (`"..."`; tanda kutip tunggal `'...'` adalah kesalahan sintaksis). **Di akhir koma** setelah elemen terakhir objek `{...}` atau array `[...]` **dilarang** dan gagal validasi. **Komentar** (`#` atau `//`) **dilarang**.
  - **Sintaks Titik Dua ARN 6 Bagian:** `arn:partition:service:region:account-id:resource` (misalnya, `arn:aws:s3:::sea-prod-data/*`—perhatikan `region` dan `account-id` kosong untuk ARN bucket S3).
  - **Wildcard & Variabel Kebijakan:** `*` cocok dengan nol karakter atau lebih; `?` cocok dengan satu karakter. Variabel kebijakan menggunakan `${...}` (misalnya `${aws:username}`).
- **Aturan Semantik (Urutan & Prioritas Evaluasi):**
  1. **Penolakan Implisit** secara default.
  2. **`Deny`** secara eksplisit dalam *setiap* kebijakan yang berlaku (SCP, Kebijakan Sumber Daya, Batas Izin, Kebijakan Identitas, Kebijakan Sesi) **segera menghentikan evaluasi dengan `Deny`**—tidak akan pernah dapat ditimpa oleh `Allow`.
  3. **Persimpangan Pagar Pembatas:** Agar Prinsipal IAM berhasil, tindakan harus diizinkan oleh **persimpangan** dari: Kebijakan Identitas $\cap$ Batas Izin SCP Organisasi $\cap$ (atau Kebijakan Sumber Daya dalam akun yang sama; lintas-akun memerlukan *kedua* kebijakan Identitas dan Sumber Daya untuk mengizinkannya).
- **Validasi:** `aws iam simulate-principal-policy`, Penganalisis Akses IAM, `checkov`.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowReadProdBucket",
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:ListBucket"
      ],
      "Resource": [
        "arn:aws:s3:::sea-prod-data",
        "arn:aws:s3:::sea-prod-data/*"
      ]
    },
    {
      "Sid": "DenyInsecureTransport",
      "Effect": "Deny",
      "Action": "s3:*",
      "Resource": "arn:aws:s3:::sea-prod-data/*",
      "Condition": {
        "Bool": {
          "aws:SecureTransport": "false"
        }
      }
    }
  ]
}
```

*Perhatikan bagaimana `DenyInsecureTransport` menggantikan `AllowReadProdBucket` setiap kali `aws:SecureTransport` adalah `"false"` (HTTP teks biasa).*

### 8.2 Infrastruktur sebagai Kode — Terraform / OpenTofu HCL
- **Tujuan & pengurai:** Bahasa HCL2 berbasis grafik deklaratif dikompilasi menjadi DAG ketergantungan dan direkonsiliasi dengan status jarak jauh (`terraform.tfstate`).
- **Struktur leksikal & sintaksis:** Blok (`resource "aws_vpc" "main" { ... }`, `data`, `module`, `variable`, `output`), ekspresi, interpolasi string (`"${var.env}-vpc"`), `#` atau `//` komentar.
- **Tipe data:** Primitif (`string`, `number`, `bool`), koleksi (`list`, `map`, `set`), struktural (`object`, `tuple`).
- **Cakupan & prioritas:** Variabel diselesaikan melalui prioritas: CLI `-var` / `-var-file` > `*.auto.tfvars` > `terraform.tfvars` > `TF_VAR_*` env vars > `default`.
- **Validasi:** `terraform fmt -check`, `terraform validate`, `terraform plan -out=tfplan`.
- **Perilaku kesalahan:** Gagal ditutup pada kesalahan sintaks/ketik; kegagalan sebagian selama `apply` membuat sumber daya yang sudah dibuat tercatat dalam status, sehingga memerlukan eksekusi ulang idempoten setelah memperbaiki sumber daya yang gagal.

---

## 9. Instalasi dan Implementasi

### Penerapan Manual Hybrid IPsec + BGP Edge Gateway (Linux)
Sebelum mengotomatisasi dengan Terraform/Ansible, buat router hybrid Linux secara manual untuk memahami mekanisme kernel XFRM, VTI, dan BGP.

1. **Paket Instal:**
   - **Debian/Ubuntu:** `sudo apt-get update && sudo apt-get install -y strongswan-swanctl frr`
   - **RHEL/Rocky:** `sudo dnf install -y epel-release && sudo dnf install -y strongswan frr`

2. **Penerusan & Sistem Kernel (`/etc/sysctl.d/99-hybrid-router.conf`):**
   ``` ini
   net.ipv4.ip_forward = 1
   net.ipv4.conf.all.rp_filter = 0
   net.ipv4.conf.default.rp_filter = 0
   net.ipv4.conf.eth0.disable_policy = 1
   ```
   *(Menonaktifkan `rp_filter` atau menggunakan mode longgar `2` diperlukan untuk ECMP multi-terowongan asimetris; `disable_policy` pada VTI/antarmuka fisik mencegah penurunan kebijakan ganda.)* Terapkan dengan `sudo sysctl --system`.

3. **Buat Antarmuka Terowongan VTI:**
   ``` pesta
   sudo ip link tambahkan vti0 ketik vti lokal 203.0.113.10 jarak jauh 198.51.100.20 kunci 100
   sudo ip addr tambahkan 169.254.10.2/30 dev vti0
   sudo ip link atur vti0 mtu 1419 ke atas
   sudo sysctl -w net.ipv4.conf.vti0.disable_policy=1
   ```

4. **Konfigurasi `swanctl` (`/etc/swanctl/conf.d/aws-vpn.conf`):**
   ```hcl
   koneksi {
     aws-tunnel1 {
       versi = 2
       local_addrs = 203.0.113.10
       remote_addrs = 198.51.100.20
       if_id_in = 100
       if_id_out = 100
       lokal { autentikasi = psk; nomor identitas = 203.0.113.10 }
       jarak jauh { auth = psk; nomor identitas = 198.51.100.20 }
       anak-anak {
         vti-anak {
           lokal_ts = 0.0.0.0/0
           jarak jauh_ts = 0.0.0.0/0
           esp_proposal = aes256gcm16-prfsha256-ecp256
           dpd_action = mulai ulang
         }
       }
     }
   }
   ```

5. **Konfigurasi FRR BGP (`/etc/frr/daemons` & `/etc/frr/frr.conf`):**
   Aktifkan `bgpd=yes` di `/etc/frr/daemons`, lalu konfigurasikan `/etc/frr/frr.conf`:
   ```teks
   router bgp 65010
    bgp router-id 169.254.10.2
    tetangga 169.254.10.1 jarak jauh-seperti 64512
    !
    alamat-keluarga ipv4 unicast
     jaringan 10.100.0.0/16
     tetangga 169.254.10.1 peta rute OUT-TO-CLOUD keluar
    alamat keluar-keluarga
   !
   ip awalan-daftar ONPREM-NETS seq 10 izin 10.100.0.0/16
   izin peta rute OUT-TO-CLOUD 10
    cocok dengan daftar awalan alamat ip ONPREM-NETS
   ```
   Mulai ulang layanan: `sudo systemctl enable --now strongswan frr` dan muat SA dengan `sudo swanctl --load-all`.

---

## 10. Verifikasi

1. **Terowongan IPSec & Verifikasi XFRM:**
   ``` pesta
   sudo swanctl --list-sas
   sudo ip status xfrm | grep -E 'src|dst|spi'
   ```
   *Diharapkan:* Penghitung `ESTABLISHED`, `INSTALLED`, bukan nol `bytes_i` / `bytes_o`.

2. **Peering BGP & Pertukaran Rute:**
   ``` pesta
   sudo vtysh -c "tampilkan ringkasan bgp"
   rute ip tampilkan proto bgp
   ```
   *Diharapkan:* Rekan `169.254.10.1` dalam status `Established` (jumlah numerik `PfxRcd`, bukan `Active`/`Idle`), dan cloud VPC CIDR (`10.10.0.0/16`) yang diinstal melalui `dev vti0`.

3. **Cloud Control-Plane & Verifikasi IAM:**
   ``` pesta
   aws sts dapatkan identitas penelepon
   aws ec2 deskripsikan-rute-tabel --filter Nama=vpc-id,Nilai=vpc-0123456789abcdef0 --query 'RouteTables[].Rute'
   ```
   *Diharapkan:* ARN/Akun yang Valid; tabel rute menunjukkan `10.100.0.0/16` menunjuk ke `tgw-*` atau `vgw-*`.

4. **Pesawat Data End-to-End & Pemeriksaan MTU:**
   ``` pesta
   ping -M lakukan -s 1372 -c 4 10.10.1.50
   ```
   *Diharapkan:* Paket hilang 0% tanpa fragmentasi.

---

## 11. Pemecahan masalah

### Metode Diagnostik Rekayasa Terstruktur 10 Langkah
1. **Tentukan gejala:** Kesalahan API bidang kontrol (`AccessDenied`), penurunan bidang data, atau penutup rute BGP?
2. **Tetapkan cakupan:** Subnet tunggal/ENI, AZ tunggal, wilayah tunggal, atau tautan hibrid?
3. **Verifikasi IAM & SCP:** Centang `aws sts get-caller-identity` dan `iam simulate-principal-policy`.
4. **Periksa Tabel Rute Cloud:** Verifikasi kecocokan dan target awalan terpanjang (`igw`, `nat`, `tgw`, `vgw`) pada *kedua* subnet sumber dan tujuan.
5. **Periksa Firewall Stateful & Stateless:** Periksa Grup Keamanan (egress + ingress) dan NACL (inbound dan ephemeral `1024-65535` return).
6. **Verifikasi Hybrid Tunnel (IKE/ESP):** `swanctl --list-sas`, `journalctl -u strongswan` (NAT-T UDP `4500`, batas waktu DPD, ketidakcocokan proposal).
7. **Verifikasi Bidang Kontrol BGP:** `vtysh -c "show bgp summary"`, daftar awalan, awal jalur AS, dan batas `max-routes`.
8. **Periksa Penerusan Kernel & `rp_filter`:** `sysctl net.ipv4.ip_forward`, `net.ipv4.conf.*.rp_filter`, `ip xfrm state`.
9. **Uji MTU / MSS:** `ping -M do -s 1472` vs `1372` dan `tcpdump -ni vti0` untuk paket TLS berukuran besar yang dibuang.
10. **Pelacakan dengan Cloud Flow Logs / Reachability Analyzer:** Aktifkan VPC Flow Logs (`REJECT` vs `ACCEPT`) untuk membedakan firewall drop dari rute kembali yang hilang.

### Mode Kegagalan Nyata yang Umum
| Modus Kegagalan | Gejala | Akar Penyebab | Remediasi |
| :--- | :--- | :--- | :--- |
| **Perutean Asimetris / Penurunan `rp_filter`** | Paket tiba di `vti0` (`tcpdump` melihatnya), tetapi aplikasi tidak pernah menerimanya. | `rp_filter=1` yang ketat menjatuhkan paket yang tiba pada antarmuka yang bukan rute keluar. | Atur `rp_filter=0` atau `2` (longgar) pada antarmuka VTI dan perbaiki simetri BGP MED/AS-Path. |
| **Lubang Hitam Pelabuhan Efemeral NACL** | HTTPS masuk (`443`) mencapai EC2, tetapi klien terhenti menunggu respons. | NACL tidak memiliki kewarganegaraan; `443` masuk diizinkan, tetapi `1024-65535` keluar (atau `1024-65535` masuk untuk panggilan keluar) ditolak. | Tambahkan aturan izin port sementara yang eksplisit (`1024-65535/tcp`) di NACL. |
| **Lubang Hitam MTU IPSec** | `ping` berfungsi, jabat tangan TCP berhasil, tetapi jabat tangan TLS atau respons HTTP besar terhenti. | ESP + overhead overlay melebihi 1500B dan ICMP `Frag Needed` difilter. | Jepit TCP MSS ke `1360` di router edge / `nftables` (`tcp flags syn tcp option maxseg size set 1360`). |
| **Kejutan Keluar NAT Gateway Cross-AZ** | Tagihan jaringan cloud bulanan yang sangat tinggi. | Instans pribadi di AZ-a merutekan ke NAT GW di AZ-b, atau lalu lintas S3/DynamoDB yang melintasi NAT GW dan bukan Gateway VPC Endpoints. | Terapkan satu NAT GW per AZ dan aktifkan Gateway VPC Endpoints untuk S3/DynamoDB. |

---

## 12. Keamanan

1. **Kredensial Statis Tanpa Status:** Ganti kunci akses pengguna IAM yang berumur panjang dengan **Federasi OIDC** (GitHub Actions / Kubernetes IRSA / Workload Identity) dan **IMDSv2** (`HttpTokens=required`).
2. **Hak Istimewa & Pagar Pembatas Terkecil:** Menerapkan Organisasi **SCP** (tolak penonaktifan CloudTrail, tolak bucket S3 publik, batasi wilayah) dan **Batas Izin** pada peran yang dibuat pengembang.
3. **Konektivitas Pribadi:** Gunakan **PrivateLink / VPC Endpoint** sehingga lalu lintas database, KMS, dan penyimpanan objek tidak pernah melintasi internet publik.
4. **Enkripsi Hibrid:** Sirkuit Direct Connect / ExpressRoute secara fisik bersifat pribadi di L1/L2, **tidak dienkripsi** secara default; lapisan **MACsec** (802.1AE) pada tautan fiber atau **IPsec** melalui Direct Connect untuk kerahasiaan ujung ke ujung.
5. **Keamanan Status IaC:** Enkripsi status Terraform saat istirahat (KMS) jarak jauh, batasi akses baca melalui IAM (file status sering kali berisi keluaran sensitif), dan jalankan kebijakan sebagai kode otomatis (`OPA`/`checkov`) di CI.

---

## 13. Rekayasa Lanjutan

### FinOps & Pengorbanan Biaya Arsitektur
Jaringan cloud dan harga komputasi sangat merugikan desain terdistribusi yang naif:
- **Transfer Data Lintas AZ & Lintas Wilayah:** Lalu lintas replikasi (Kafka `acks=all` di 3 AZ, DB multi-AZ, aktif-aktif lintas wilayah) dikenakan biaya transfer per GB. Minimalkan obrolan lintas-AZ menggunakan **perutean sadar topologi** (misalnya, pengambilan pengikut Kubernetes `TopologyAwareHints`, Kafka `rack.awareness` / `client.rack`).
- **NAT Gateway vs. VPC Endpoint:** Biaya NAT Gateway per jam *plus* per GB yang diproses. Merutekan penarikan S3/ECR volume tinggi melalui Titik Akhir S3 Gateway menghilangkan biaya pemrosesan NAT sepenuhnya.
- **Komitmen Komputasi:** Gabungkan **Savings Plans / Reserved Instances** untuk kapasitas kondisi tetap dasar dengan instance **Spot / Preemptible** (dengan pengendali interupsi 2 menit `SIGTERM` yang anggun) untuk tingkat batch dan penskalaan otomatis tanpa status.
- **Anycast vs. GeoDNS:** Gunakan BGP Anycast untuk penyerapan DDoS dan failover PoP sub-detik; ingat bahwa koneksi TCP stateful dapat terputus jika rute BGP gagal di tengah aliran kecuali edge menggunakan **Maglev/hashing konsisten** di seluruh server PoP backend.

---

## 14. Laboratorium

### Lab L2-A: VPC Multi-Subnet, Injeksi Kesalahan NACL, dan Simulasi Hibrid BGP/IPsec

1. **Tujuan Pembelajaran:** Membangun topologi jaringan tersegmentasi (disimulasikan melalui namespace jaringan Linux atau cloud VPC + Terraform), memvalidasi perutean/isolasi firewall, dan mendiagnosis kesalahan NACL/MTU/BGP yang disuntikkan.
2. **Pengetahuan yang Diperlukan:** `ip netns`, `nftables`, `strongSwan`/`vtysh`, subnetting CIDR, rute VPC cloud/semantik SG/NACL.
3. **Lingkungan yang Diperlukan:** Host Linux (VM) dengan `iproute2`, `nftables`, `frr`, `tcpdump`, dan opsional akun sandbox AWS/GCP.
4. **Topologi:**
   ```teks
   [Klien NS: 203.0.113.2] <--> [Edge/IGW NS] <--> [Subnet Publik: 10.10.1.0/24]
                                                          |
                                                    (NACL+Router)
                                                          |
                                                    [Subnet Pribadi: 10.10.2.0/24]
   ```
5. **Rencana Pengalamatan & Penamaan:**
   - `ns-client`: `203.0.113.2/24` | `ns-router` (Router VPC/NACL): `203.0.113.1/24`, `10.10.1.1/24`, `10.10.2.1/24` | `ns-app`: `10.10.2.10/24`.
6. **Kondisi Awal:** Bersihkan VM Linux dengan `ip_forward=1` di dalam `ns-router`.
7. **Tugas:**
   - Langkah 1: Buat 3 namespace dan pasangan `veth` yang menghubungkannya, menetapkan IP dan rute default.
   - Langkah 2: Terapkan **NACL tanpa status** di `ns-router` menggunakan `nftables` yang memungkinkan TCP `443` masuk ke `10.10.2.10` dan `1024-65535` sementara keluar.
   - Langkah 3: Mulai uji pendengar (`python3 -m http.server 443` atau `nc -l 443`) di `ns-app` dan verifikasi konektivitas dari `ns-client`.
   - Langkah 4: Jalankan dua injeksi kesalahan di bawah ini.
8. **Perilaku yang Diharapkan:**
   - Baseline: `nc -zv 10.10.2.10 443` dari `ns-client` berhasil.
   - Dalam Kesalahan 1 & 2: Koneksi terhenti di `SYN_SENT` atau transfer besar terhenti.
9. **Perintah Verifikasi & Hasil yang Diharapkan:**
   ``` pesta
   sudo ip netns exec ns-klien curl -v http://10.10.2.10:443
   # Diharapkan: HTTP 200 OK
   ```
10. **Skenario Kegagalan (Injeksi Kesalahan):**
    - **Kesalahan 1 (Kesalahan Konfigurasi NACL Stateless):** Hapus aturan izin `1024-65535` sementara keluar di rantai `nftables` `ns-router`. Amati `SYN` tiba di `ns-app` dan `SYN-ACK` dijatuhkan di `ns-router`.
    - **Kesalahan 2 (MTU Blackhole):** Turunkan MTU `veth` pada link perantara ke `1300` (`ip netns exec ns-router ip link set veth-app mtu 1300`) dan jatuhkan ICMP `type destination-unreachable code fragmentation-needed`. Coba respons HTTP 4KB.
11. **Panduan Mengatasi Masalah Sistematis:**
    - Jalankan `sudo ip netns exec ns-router tcpdump -ni any tcp port 443` untuk melihat `SYN-ACK` asimetris/jatuh.
    - Jalankan `sudo ip netns exec ns-router nft list ruleset` untuk memeriksa penghitung NACL tanpa kewarganegaraan.
    - Jalur uji MTU dengan `sudo ip netns exec ns-client ping -M do -s 1400 10.10.2.10`.
12. **Pembersihan dan Pemulihan:**
    - Pulihkan aturan `1024-65535` sementara, pulihkan MTU ke `1500` (atau tambahkan penjepitan TCP MSS `1260`), atau hapus namespace (`sudo ip netns del ns-client ns-router ns-app`).
13. **Eksperimen Lebih Lanjut:**
    - Sediakan VPC 3 tingkat + Transit Gateway + S3 Gateway Endpoint yang sama persis di Terraform dan jalankan `terraform plan` untuk memeriksa ketergantungan DAG.

---

## 15. Penilaian

| Tingkat | Fokus | Tugas Penilaian/Soal |
| :--- | :--- | :--- |
| **Tingkat 1 (Dasar)** | Konsep & Kosakata | Bandingkan **Grup Keamanan** dan **ACL Jaringan** dalam hal status, titik lampiran, evaluasi aturan, dan dukungan penolakan eksplisit. |
| **Tingkat 2 (Operasional)** | CLI & Inspeksi | Gunakan `swanctl --list-sas` dan `vtysh -c "show bgp summary"` untuk menentukan apakah kegagalan VPN hibrid terjadi di IKEv2/IPsec (L3/crypto) atau BGP (bidang kendali). |
| **Tingkat 3 (Implementasi)** | Konfigurasi & Penerapan | Tulis pernyataan JSON Kebijakan IAM yang mengizinkan peran instans EC2 untuk membaca objek hanya dari `arn:aws:s3:::sea-prod-data/*` dan hanya melalui TLS (`aws:SecureTransport = true`). |
| **Tingkat 4 (Diagnostik)** | Pemecahan Masalah | Penyiapan Direct Connect hybrid + cadangan VPN IPsec berfungsi, namun lalu lintas keluar menggunakan Direct Connect sementara lalu lintas masuk kembali melalui IPsec VPN, sehingga menyebabkan penurunan firewall. Diagnosis dan perbaiki asimetri perutean BGP. |
| **Level 5 (Arsitektur)** | Desain Pengorbanan | Merancang platform web aktif-aktif multi-wilayah yang melayani pengguna UE dan AS dengan RPO < 5 detik, RTO < 30 detik, dan kontrol FinOps yang ketat pada jalan keluar lintas wilayah. Benarkan pilihan Anycast/DNS, replikasi database, dan titik akhir VPC Anda. |

---

## 16. Referensi

1. Rekhter, Y., Li, T., & Hares, S. (2006). *Protokol Gerbang Perbatasan 4 (BGP-4)*. IETF RFC 4271.
2. Abley, J., & Lindqvist, K. (2006). *Pengoperasian Layanan Anycast*. IETF RFC 4786.
3. McPherson, D., dkk. (2014). *Pertimbangan Arsitektur IP Anycast*. IETF RFC 7094.
4. Eisenbud, DE, dkk. (2016). *Maglev: Penyeimbang Beban Jaringan Perangkat Lunak yang Cepat dan Andal*. USENIX NSDI '16.
5. Kent, S., & Seo, K. (2005). *Arsitektur Keamanan untuk Protokol Internet (IPsec)*. IETF RFC 4301.
6. Kaufman, C., dkk. (2014). *Protokol Pertukaran Kunci Internet Versi 2 (IKEv2)*. IETF RFC 7296.
7. Mahalingam, M., dkk. (2014). *Jaringan Area Lokal Virtual yang Dapat Diperluas (VXLAN)*. IETF RFC 7348.
8. Rekhter, Y., dkk. (1996). *Alokasi Alamat untuk Internet Pribadi*. IETF RFC 1918.
9. Dokumentasi Resmi: [Dokumentasi AWS VPC & Transit Gateway](https://docs.aws.amazon.com/vpc/), [Dokumentasi IAM AWS](https://docs.aws.amazon.com/iam/), [Dokumentasi strongSwan](https://docs.strongswan.org/), [Panduan Pengguna FRRouting](https://docs.frrouting.org/), [OpenTofu / Terraform HCL Bahasa](https://developer.hashicorp.com/terraform/bahasa).
10. Linux `man-pages`: `ip-netns(8)`, `ip-xfrm(8)`, `nft(8)`, `sysctl.conf(5)`.
