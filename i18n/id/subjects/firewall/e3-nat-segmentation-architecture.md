---
i18n:
  source: subjects/firewall/e3-nat-segmentation-architecture.md
  source_hash: 21ff837b247d
  status: translated
---

# E3: NAT, Segmentasi, Firewall IPv6, dan Arsitektur Produksi

> **Metadata Modul**  
> **Domain**: E — Linux Firewall dan Pemrosesan Paket  
> **Prasyarat**: E1 (Netfilter & Conntrack), E2 (`nftables` & `iptables`)  
> **Sistem Sasaran**: Kernel Linux 5.15+ / 6.x; Debian 13/12, Ubuntu 22.04/24.04, RHEL 9 / Rocky Linux 9  
> **Status**: Selesai

---

## 1. Pendahuluan dan Definisi Masalah

Memahami Netfilter hooks (E1) dan sintaks `nftables` (E2) hanyalah setengah dari rekayasa firewall. Router edge Linux produksi dan gateway multi-zona harus menyelesaikan empat masalah arsitektur yang saling berhubungan secara bersamaan:

1. **Penerjemahan Alamat & Penerusan Port (NAT)**: Jaringan RFC 1918 pribadi (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`) tidak dapat dirutekan di internet publik, dan layanan DMZ masuk harus diekspos di belakang IP Virtual publik (VIP). Saat klien internal menjangkau VIP publik yang sama, DNAT yang naif akan rusak kecuali **Hairpin NAT** direkayasa dengan benar.
2. **Segmentasi Multi-Zona & Penyaringan Jalan Keluar**: Server web DMZ yang disusupi tidak boleh diizinkan untuk berputar ke bidang LAN atau Manajemen internal (MGMT). Selain itu, mengizinkan lalu lintas keluar yang tidak dibatasi (`LAN -> WAN`) memungkinkan malware membuat saluran Command-and-Control (C2) atau mengambil data melalui port sewenang-wenang.
3. **Kebenaran Tumpukan Ganda (IPv6 & ICMPv6)**: Di IPv4, ARP beroperasi pada Lapisan 2 dan tidak terpengaruh oleh firewall IP. Di IPv6, Neighbor Discovery Protocol (NDP) dan Path MTU Discovery (PMTUD) dijalankan **di dalam ICMPv6**. `policy drop` naif yang memblokir semua ICMPv6 secara diam-diam membuat lubang hitam pada konektivitas IPv6.
4. **Keamanan & Ketahanan Operasional**: Kesalahan sintaksis atau aturan salah urutan yang diterapkan melalui SSH dapat memutuskan akses manajemen ke gateway jarak jauh, dan perbedaan distribusi (`nftables.service` vs. `firewalld.service`) harus dipatuhi agar kebijakan dapat bertahan saat reboot dengan lancar.

---

## 2. Sejarah dan Terminologi

- **SNAT (Sumber NAT)**: Menulis ulang **IP sumber** (dan port sumber opsional) paket keluar di `POSTROUTING` (`priority srcnat` = `100`). Digunakan ketika gateway memiliki alamat IP publik **statis**.
- **MASQUERADE**: Spesialisasi dinamis SNAT di `POSTROUTING` yang membaca alamat IP utama antarmuka jalan keluar pada waktu paket. Penting untuk tautan DHCP atau PPPoE WAN yang IP-nya dapat diubah; menimbulkan overhead CPU yang sedikit lebih tinggi daripada `snat` statis dan menghapus entri `nf_conntrack` terkait jika antarmuka turun.
- **DNAT (NAT Tujuan) / Penerusan Port**: Menulis ulang **IP tujuan** (dan/atau port tujuan) dalam `PREROUTING` (`priority dstnat` = `-100`) untuk lalu lintas transit/masuk, atau `OUTPUT` untuk lalu lintas yang dihasilkan secara lokal, *sebelum* keputusan perutean.
- **REDIRECT**: Kasus khusus DNAT yang menulis ulang IP tujuan ke IP utama antarmuka *masuk* (atau `127.0.0.1` di `OUTPUT`), biasanya digunakan untuk proxy transparan (misalnya, Squid atau Envoy).
- **Hairpin NAT (NAT Reflection)**: Menerapkan DNAT (`prerouting`) dan SNAT (`postrouting`) ketika host LAN internal mengakses DMZ atau server LAN melalui WAN VIP eksternal firewall.
- **`fwmark` (Firewall Mark)**: Integer memori kernel 32-bit (`skb->mark`, tidak pernah dikirimkan melalui kabel) yang digunakan untuk memasangkan klasifikasi `nftables` dengan perutean kebijakan Linux (`ip rule add fwmark`) atau Kontrol Lalu Lintas (`tc`).
- **NDP (Neighbor Discovery Protocol)**: pengganti IPv6 untuk ARP dan ICMP Router Discovery (RFC 4861), dibawa melalui ICMPv6 tipe 133–137.

---

## 3. Dasar-dasar

### 3.1 Mekanika NAT dan Kopling `nf_conntrack`

Linux NAT **sangat stateful** dan tidak dapat berfungsi tanpa `nf_conntrack`:

1. **Hanya Paket Pertama (`ct state new`)**: Hanya paket awal dari suatu aliran yang melintasi rantai dasar `nat` (`dstnat` di `-100` di `prerouting`, atau `srcnat` di `100` di `postrouting`).
2. **Tuple Rewriting in `nf_conn`**: `nf_nat` mencatat terjemahan dengan memodifikasi **reply tuple** di dalam entri `struct nf_conn` aliran.
   - Contoh (SNAT): Klien `10.10.20.50:51234` → `1.1.1.1:443` di SNAT ke `203.0.113.10`.
   - Tupel asli: `src=10.10.20.50 dst=1.1.1.1 sport=51234 dport=443`
   - Tupel balasan: `src=1.1.1.1 dst=203.0.113.10 sport=443 dport=51234`
3. **Terjemahan Terbalik Otomatis**: Setiap paket berikutnya dalam *kedua* arah cocok dengan tabel hash `nf_conntrack` di `-200` dan diterjemahkan secara otomatis tanpa harus masuk kembali ke rantai `nat`.
4. **Aturan Pencocokan `filter` Penting**:
   - Karena **DNAT** berjalan di `PRE_ROUTING` (`-100`) *sebelum* `FORWARD` (`0`), aturan `forward` **selalu melihat IP tujuan internal pasca-DNAT** (misalnya, `10.10.10.10`, *bukan* `203.0.113.10`).
   - Karena **SNAT** berjalan di `POST_ROUTING` (`+100`) *setelah* `FORWARD` (`0`), aturan `forward` **selalu melihat IP sumber internal pra-SNAT** (misalnya, `10.10.20.50`).

### 3.2 Penjelasan NAT Jepit Rambut

Misalkan klien LAN `10.10.20.50` terhubung ke WAN VIP publik `203.0.113.10:443`, yang DNATnya ke server DMZ/LAN `10.10.10.10:443`:

- **Tanpa SNAT Jepit Rambut (Rusak)** :
  1. `10.10.20.50` mengirimkan `SYN` ke `203.0.113.10:443`.
  2. DNAT Firewall yang dituju ke `10.10.10.10:443` (sumber tetap `10.10.20.50`).
  3. Jika `10.10.10.10` berada di subnet *sama* (atau merutekan langsung ke `10.10.20.50` melewati firewall), server membalas `SYN-ACK` dengan sumber `10.10.10.10` langsung ke `10.10.20.50`.
  4. Klien menjatuhkan `SYN-ACK` karena membuka soket ke `203.0.113.10`, bukan `10.10.10.10`!
- **Dengan SNAT Jepit Rambut (Tetap)**:
  - Tambahkan aturan SNAT di `postrouting` dengan menulis ulang IP sumber ke IP antarmuka DMZ/LAN firewall (`10.10.10.1`) untuk menghentikan lalu lintas kembali. Server membalas `10.10.10.1`, memaksa `SYN-ACK` kembali melalui firewall sehingga `nf_conntrack` membatalkan NAT kedua alamat dengan bersih.

### 3.3 IPv6 & Aturan ICMPv6 Wajib (RFC 4890)

Memblokir semua ICMPv6 akan merusak IPv6 di Lapisan 2 dan Lapisan 3. Firewall **harus** mengizinkan jenis ICMPv6 tertentu:

| Tipe ICMPv6 | Nama | Ruang Lingkup / Tujuan | Tindakan Firewall |
| :--- | :--- | :--- | :--- |
| **1, 2, 3, 4** | Tujuan Tidak Terjangkau, **Paket Terlalu Besar (2)**, Waktu Terlampaui, Masalah Param | Global / PMTUD (RFC 4890) | **Terima** (`established,related` + eksplisit) |
| **128, 129** | Permintaan / Balasan Gema | Diagnostik (`ping6`) | Batas tarif / Terima |
| **133, 134** | Permintaan Router (RS) / Iklan (RA) | Tautan-lokal (`fe80::/10`, `hoplimit 255`) | **Terima** di `input` |
| **135, 136** | Ajakan Tetangga (NS) / Iklan (NA) | Tautan-lokal / `ff02::/16` (menggantikan ARP) | **Terima** di `input` |
| **137** | Pengalihan | Tautan-lokal | **Jatuhkan** (kecuali diperlukan pengalihan router) |

*(Pemeriksaan keamanan: RFC 4890 mengamanatkan `ip6 hoplimit 255` pada tipe NDP 133–136. Karena router mengurangi Batas Hop sebanyak 1 pada setiap lompatan L3, Batas Hop `255` membuktikan bahwa paket tersebut berasal dari tautan lokal dan tidak dipalsukan dari off-link.)*

---

## 4. Arsitektur: Segmentasi Multi-Zona & Matriks Lalu Lintas

Pertimbangkan gateway Linux perusahaan 4 zona:

```mermaid
flowchart LR
    WAN["WAN (eth0)<br/>203.0.113.10/29"] <--> FW(("Linux nftables<br/>Gateway"))
    FW <--> DMZ["DMZ (eth1)<br/>10.10.10.0/24<br/>Web: 10.10.10.10"]
    FW <--> LAN["LAN (eth2)<br/>10.10.20.0/24<br/>Workstations"]
    FW <--> MGMT["MGMT (eth3)<br/>10.10.99.0/24<br/>Bastion: 10.10.99.5"]
```


### Matriks Lalu Lintas Zona

| Zona Sumber | Zona Tujuan | Layanan yang Diizinkan | NAT | Dasar Pemikiran Tindakan & Keamanan |
| :--- | :--- | :--- | :--- | :--- |
| **WAN** | **DMZ** | `80/tcp`, `443/tcp` → `10.10.10.10` | DNAT `203.0.113.10` → `10.10.10.10` | Terima (masuknya web publik) |
| **LAN** | **WAN** | `80/tcp`, `443/tcp`, `53/udp,tcp`, `123/udp` | SNAT `203.0.113.10` | Terima (jalan keluar dengan hak istimewa terendah memblokir spam C2/SMTP) |
| **LAN** | **DMZ** | `80/tcp`, `443/tcp` | Jepit rambut SNAT kalau via VIP | Terima |
| **MGMT** | **FW / DMZ / LAN** | `22/tcp` (SSH), `9100/tcp` (Metrik) | Tidak ada | Terima + Audit |
| **DMZ** | **LAN/MGMT** | **TIDAK ADA** (hanya balasan yang sudah ada) | Tidak ada | **Drop + Rate-Limited Log** (mencegah pergerakan lateral) |
| **Apa saja** | **Apa saja** (default) | Segala sesuatu yang lain | Tidak ada | **Penurunan + Log Tarif Terbatas** |

---

## 5. Mekanisme Internal

### 5.1 Pencocokan Antarmuka: `iif` vs. `iifname`
- **`iif "eth0"`**: Menyelesaikan `"eth0"` ke kernel numeriknya `ifindex` pada waktu pemuatan aturan. Eksekusi adalah perbandingan bilangan bulat $O(1)$, **tetapi `nft -f` akan gagal dimuat saat boot** jika antarmuka belum ada (misalnya, WireGuard `wg0`, PPPoE `ppp0`, atau `veth` dinamis).
- **`iifname "eth0"`**: Melakukan perbandingan string saat runtime (dan mendukung wildcard seperti `"eth*"` atau `"wg*"`). Aman untuk antarmuka dinamis dan direkomendasikan dalam templat berbasis zona.

### 5.2 Penandaan Paket (`fwmark`) & Perutean Kebijakan
1. Tandai paket di `prerouting` (`priority mangle` = `-150`) atau `output` (`type route hook output priority mangle`):
   ```nft
   ip saddr 10.10.20.0/24 tcp dport 443 set tanda meta 0x10
   ```
2. Rutekan paket yang ditandai melalui tabel FIB alternatif (`ip rule`):
   ``` pesta
   aturan ip tambahkan fwmark 0x10 tabel 100
   ip rute tambahkan default melalui 198.51.100.1 dev eth0_isp2 tabel 100
   ```
3. Untuk paket **yang dibuat secara lokal** (`output`), rantai **harus** memiliki `type route` agar kernel menjalankan kembali `ip_route_output` setelah `meta mark set`.
4. Tanda tetap di seluruh aliran dua arah melalui `ct mark`: `ct mark set meta mark` saat keluar, `meta mark set ct mark` saat membalas.

### 5.3 Pembatasan Tarif, Pengukuran Per-IP, dan Pencatatan
- **Batas jumlah token-bucket**: `limit rate 10/minute burst 20 packets log prefix "NFT-DROP-FWD: " level warn` mencegah penyerang mengisi `/var/log/kern.log` melalui log-flood DoS.
- **Pengukuran Dinamis Per-IP**:
  ```nft
  tcp dport 22 ct status meteran baru ssh_limit { ip saddr limit rate 4/menit burst 6 paket } terima
  ```
- **Logging volume tinggi**: Gunakan `log group 0` (`nfnetlink_log`) yang digunakan oleh `ulogd2` di ruang pengguna, bukan penulisan ring-buffer `kmsg` yang sinkron.

---

## 6. Ketergantungan

- **Modul Kernel**: `nf_nat`, `nft_nat`, `nft_masq`, `nft_redir`, `nft_limit`, `nft_log`, `nf_reject_ipv4`, `nf_reject_ipv6`.
- **Sistem Kernel**: `net.ipv4.ip_forward = 1`, `net.ipv6.conf.all.forwarding = 1`.
  - *Kesalahan IPv6*: Mengaktifkan `net.ipv6.conf.all.forwarding = 1` menyebabkan kernel **berhenti menerima Iklan Router (SLAAC)** pada antarmuka WAN kecuali `net.ipv6.conf.<wan>.accept_ra = 2` disetel secara eksplisit!
- **Layanan Kegigihan**:
  - Debian/Ubuntu: `nftables.service` (`/etc/nftables.conf`), atau `netfilter-persistent` (`/etc/iptables/rules.v4`).
  - RHEL 9 / Rocky 9: `firewalld.service` (default, mengelola `table inet firewalld`) **ATAU** `nftables.service` (`/etc/sysconfig/nftables.conf`). Jangan pernah mengaktifkan keduanya.

---

## 7. Antarmuka Baris Perintah: `firewall-cmd`

### 7.1 Referensi Cepat 13 Dimensi (`firewall-cmd`)

1. **Identitas biner**: `/usr/bin/firewall-cmd`, dari `firewalld` (klien Python berbicara melalui D-Bus ke `firewalld`).
2. **Tujuan & masalah terpecahkan**: Mengelola kebijakan `nftables` dinamis berbasis zona pada sistem keluarga RHEL (dan opsional Debian/Ubuntu) tanpa memutuskan koneksi aktif saat memuat ulang.
3. **Tata bahasa sintaksis**: `firewall-cmd [--permanent] [--zone=<zone>] <ACTION>`
4. **Opsi & pengubah**: `--permanent`, `--reload`, `--runtime-to-permanent`, `--add-service=<svc>`, `--add-port=<port/proto>`, `--add-rich-rule='<rule>'`, `--add-masquerade`, `--add-forward-port=<spec>`.
5. **Masukan**: tanda CLI; `firewalld` membaca `/etc/firewalld/firewalld.conf` dan definisi zona/layanan XML.
6. **Output**: `stdout` (`success`, daftar zona); kesalahan ke `stderr`.
7. **Efek samping**: Tanpa `--permanent`, `table inet firewalld` langsung bermutasi (hilang saat reboot). Dengan `--permanent`, menulis XML pada disk saja (tidak aktif hingga `--reload`).
8. **Izin**: pengguna resmi `root` atau PolicyKit (`polkit`).
9. **Status keluar**: `0` sukses; bukan nol (opsi `2` tidak valid, `11` `INVALID_ZONE`, daemon `254` tidak berjalan).
10. **Verifikasi**: `firewall-cmd --list-all --zone=public` dan `sudo nft list table inet firewalld`.
11. **Diagnosis kesalahan**: `FirewallD is not running` → `systemctl status firewalld`; `ALREADY_ENABLED` → peringatan ramah.
12. **Penemuan**: `man 1 firewall-cmd`, `man 5 firewalld.richlanguage`, `firewall-cmd --get-services`.
13. **Catatan Distribusi/versi**: Default pada RHEL 8/9, Rocky, Fedora (menggunakan backend `nftables` sejak RHEL 8).

### 7.2 Pedagogi Perintah 10 Bagian Penuh (`firewall-cmd`)

#### A. Masalah & Motivasi
Pada host RHEL/Fedora perusahaan dengan antarmuka dinamis (VPN, VM, profil NetworkManager), mengedit `/etc/nftables.conf` mentah dengan tangan untuk setiap pembukaan port sementara rawan kesalahan. `firewalld` mengabstraksi antarmuka ke **zona kepercayaan** (`public`, `dmz`, `internal`, `trusted`) dan menerapkan pembaruan atom `nftables` melalui D-Bus tanpa mengganggu sesi `nf_conntrack` yang ada.

#### B. Identitas Perintah
`/usr/bin/firewall-cmd` adalah klien D-Bus yang berkomunikasi dengan `firewalld.service` (yang dengan sendirinya menghasilkan dan mengelola `table inet firewalld` di dalam `nf_tables`).

#### C. Tata Bahasa Sintaksis

```text
firewall-cmd [--permanent] [--zone=<ZONE>] <OPERATION>
firewall-cmd --reload | --runtime-to-permanent | --state | --get-active-zones
```


#### D. Penjelasan Token demi Token

**Contoh 1 — Penerusan Port Persisten (DNAT):**

```bash
sudo firewall-cmd --permanent --zone=dmz --add-forward-port=port=443:proto=tcp:toport=443:toaddr=10.10.10.10
```

- `--permanent`: Menulis aturan ke `/etc/firewalld/zones/dmz.xml`, bukan memori runtime langsung.
- `--zone=dmz`: Menargetkan zona `dmz` (harus memiliki antarmuka masuk yang terikat padanya).
- `--add-forward-port=...`: Mengonfigurasi DNAT:
  - `port=443`: Port tujuan eksternal cocok.
  - `proto=tcp`: protokol L4.
  - `toport=443`: Port tujuan internal setelah DNAT.
  - `toaddr=10.10.10.10`: IP target internal.

**Contoh 2 — Aturan Kaya untuk Akses Pengelolaan Terbatas Sumber:**

```bash
sudo firewall-cmd --permanent --zone=public --add-rich-rule='rule family="ipv4" source address="10.10.99.0/24" service name="ssh" accept'
```

- `--add-rich-rule='...'`: Mengekspresikan aturan sumber/tujuan/logging terperinci di luar `--add-service` dasar.
- `family="ipv4"`: Membatasi aturan untuk IPv4.
- `source address="10.10.99.0/24"`: Hanya cocok dengan subnet MGMT.
- `service name="ssh" accept`: Menyelesaikan `/usr/lib/firewalld/services/ssh.xml` (`22/tcp`) dan menerimanya.

#### E. Analisis Keputusan Rekayasa

1. **`SNAT` vs.`MASQUERADE`**:
   | Kriteria | `snat to <IP>` Statis | `masquerade` Dinamis |
   | :--- | :--- | :--- |
   | **Penugasan IP** | IP WAN Statis | DHCP / PPPoE / IP WAN dinamis |
   | **Overhead CPU** | Lebih rendah (IP konstan) | Sedikit lebih tinggi (membaca IP primer antarmuka per aliran baru) |
   | **Perilaku Tautan-Flap** | Mempertahankan entri koneksi | Menghapus entri koneksi pada antarmuka ke bawah |
   | **Rekomendasi** | **Selalu gunakan `snat` di server/gateway dengan IP statis** | Gunakan `masquerade` hanya ketika IP WAN dinamis |

2. **`firewalld` vs. `nftables` asli vs. `ufw`**:
   - Gunakan **`nftables` asli** untuk router Linux khusus, gateway multi-zona, Hairpin NAT, dan performa `vmap`/`flowtable`.
   - Gunakan **`firewalld`** pada host aplikasi RHEL/Rocky yang terintegrasi dengan zona NetworkManager.
   - Gunakan **`ufw`** hanya untuk workstation/server Ubuntu single-host sederhana.

#### F. Semantik Input/Output
`firewall-cmd --list-all --zone=public` mencetak kebijakan target zona aktif (`default`, `ACCEPT`, `DROP`), antarmuka terikat, layanan yang diizinkan, port, status penyamaran, port maju, dan aturan kaya.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
sudo firewall-cmd --zone=public --add-service=https            # Immediate runtime test
sudo firewall-cmd --runtime-to-permanent                       # Persist if test succeeds
sudo nft list table inet firewalld | grep -A 5 "public"        # Inspect generated nftables rules
```


#### H. Variasi & Contoh Kontra
- **Contoh tandingan 1 (Melupakan `--reload`)**: Menjalankan `firewall-cmd --permanent --add-service=https` menulis XML ke disk, **tetapi port 443 tetap diblokir** hingga `firewall-cmd --reload` dijalankan!
- **Counterexample 2 (Melupakan `--permanent`)**: Menjalankan `firewall-cmd --add-service=https` akan segera membuka port 443, **tetapi menghilang saat reboot** (atau di `--reload`).
- **Contoh tandingan 3 (Konflik daemon ganda)**: Mengaktifkan `nftables.service` bersama `firewalld.service` menyebabkan keduanya berebut kait Netfilter saat boot.

#### I. Verifikasi & Pemecahan Masalah
Jalankan `sudo firewall-cmd --state` (`running`), `sudo firewall-cmd --get-active-zones`, dan periksa bytecode kernel sebenarnya yang dihasilkan oleh `firewalld` dengan `sudo nft list table inet firewalld`.

#### J. Penemuan & Transfer
`man 1 firewall-cmd`, `man 5 firewalld.richlanguage`, `firewall-cmd --get-services`, dan `/usr/lib/firewalld/services/*.xml`.

---

## 8. Bahasa Konfigurasi: Produksi Lengkap `/etc/nftables.conf`

Di bawah ini adalah `/etc/nftables.conf` lengkap dan tervalidasi yang mengimplementasikan topologi 4 zona dan matriks lalu lintas Bagian 4 (dengan IPv6 NDP/PMTUD, DNAT, WAN SNAT, Hairpin NAT, dan logging dengan tarif terbatas):

```nft
#!/usr/sbin/nft -f
flush ruleset

define WAN_IF   = "eth0"
define DMZ_IF   = "eth1"
define LAN_IF   = "eth2"
define MGMT_IF  = "eth3"

define WAN_IP   = 203.0.113.10
define DMZ_NET  = 10.10.10.0/24
define LAN_NET  = 10.10.20.0/24
define MGMT_NET = 10.10.99.0/24
define WEB_SRV  = 10.10.10.10

table inet filter {
    chain input {
        type filter hook input priority filter; policy drop;

        iif "lo" accept
        ct state invalid drop
        ct state established,related accept

        # Mandatory IPv6 NDP & PMTUD (RFC 4890)
        ip6 nexthdr icmpv6 icmpv6 type { nd-router-solicit, nd-router-advert, nd-neighbor-solicit, nd-neighbor-advert } ip6 hoplimit 255 accept
        ip6 nexthdr icmpv6 icmpv6 type { destination-unreachable, packet-too-big, time-exceeded, parameter-problem } accept
        icmp type echo-request limit rate 5/second accept
        icmpv6 type echo-request limit rate 5/second accept

        # Management plane access (SSH only from MGMT zone)
        iifname $MGMT_IF ip saddr $MGMT_NET tcp dport 22 ct state new accept

        limit rate 10/minute burst 20 packets log prefix "NFT-DROP-IN: " level warn
        counter drop
    }

    chain forward {
        type filter hook forward priority filter; policy drop;

        ct state invalid drop
        ct state established,related accept

        # WAN/LAN -> DMZ Web Server (matches post-DNAT internal IP $WEB_SRV!)
        iifname { $WAN_IF, $LAN_IF } oifname $DMZ_IF ip daddr $WEB_SRV tcp dport { 80, 443 } ct state new accept

        # LAN -> WAN Egress Policy (least privilege)
        iifname $LAN_IF oifname $WAN_IF ip saddr $LAN_NET tcp dport { 80, 443 } ct state new accept
        iifname $LAN_IF oifname $WAN_IF ip saddr $LAN_NET meta l4proto { tcp, udp } th dport 53 ct state new accept
        iifname $LAN_IF oifname $WAN_IF ip saddr $LAN_NET udp dport 123 ct state new accept

        # MGMT -> DMZ/LAN Administration
        iifname $MGMT_IF oifname { $DMZ_IF, $LAN_IF } ip saddr $MGMT_NET tcp dport { 22, 9100 } ct state new accept

        limit rate 10/minute burst 20 packets log prefix "NFT-DROP-FWD: " level warn
        counter drop
    }

    chain output {
        type filter hook output priority filter; policy accept;
    }
}

table ip nat {
    chain prerouting {
        type nat hook prerouting priority dstnat; policy accept;
        # Port Forward WAN VIP -> DMZ Web Server (for both WAN and LAN hairpin)
        iifname { $WAN_IF, $LAN_IF } ip daddr $WAN_IP tcp dport { 80, 443 } dnat to $WEB_SRV
    }

    chain postrouting {
        type nat hook postrouting priority srcnat; policy accept;
        # WAN SNAT
        oifname $WAN_IF ip saddr { $LAN_NET, $DMZ_NET } snat to $WAN_IP
        # Hairpin NAT (LAN client -> DMZ via WAN VIP)
        iifname $LAN_IF oifname $DMZ_IF ip saddr $LAN_NET ip daddr $WEB_SRV snat to 10.10.10.1
    }
}
```


### Diseksi Tingkat Karakter & Tingkat Semantik

- **Tata Bahasa Tingkat Karakter**:
  - `#!/usr/sbin/nft -f` + `flush ruleset`: Shebang + penghapusan atom di dalam kumpulan Netlink yang sama sehingga pemuatan ulang bersifat idempoten dan tidak pernah meninggalkan celah yang tidak terlindungi.
  - `define WAN_IP = 203.0.113.10` / `$WAN_IP`: Definisi makro dan dereferensi waktu kompilasi.
  - `{ $WAN_IF, $LAN_IF }`, `{ 80, 443 }`: Kumpulan inline anonim—`, ` memisahkan elemen; `{` dan `}` membatasi himpunan.
  - `meta l4proto { tcp, udp } th dport 53`: `th dport` (*port tujuan header transport*) cocok dengan offset 2 dari *salah satu* TCP atau UDP dalam satu aturan tanpa menduplikasi aturan!
  - `type filter hook forward priority filter; policy drop;`: `;` memisahkan pernyataan tanda tangan rantai dari pernyataan `policy` default pada baris yang sama.
- **Perintah Eksekusi Tingkat Semantik**:
  1. `nf_conntrack` (`-200`) mengklasifikasikan paket di `prerouting`.
  2. `table ip nat` `prerouting` (`priority dstnat` = `-100`) menulis ulang `203.0.113.10` → `10.10.10.10` *sebelum* perutean.
  3. Perutean kernel melihat tujuan `10.10.10.10` (`DMZ_IF`) dan mengirimkan paket ke `forward`.
  4. `table inet filter` `forward` (`priority filter` = `0`) cocok dengan `ip daddr $WEB_SRV` (pasca-DNAT!) dan `ip saddr $LAN_NET` (pra-SNAT!).
  5. `table ip nat` `postrouting` (`priority srcnat` = `100`) menerapkan WAN SNAT atau Hairpin SNAT.
  6. `nf_conntrack_confirm()` (`INT_MAX`) melakukan aliran.

---

## 9. Instalasi dan Implementasi

### Kegigihan di Seluruh Distribusi

| Distribusi | Metode Utama | Jalur Konfigurasi | Aktifkan & Muat Ulang |
| :--- | :--- | :--- | :--- |
| **Debian / Ubuntu** | `nftables.service` | `/etc/nftables.conf` | `systemctl enable --now nftables` / `nft -f /etc/nftables.conf` |
| **Debian / Ubuntu (iptables)** | `netfilter-persistent` | `/etc/iptables/rules.v4`, `rules.v6` | `netfilter-persistent save` |
| **RHEL 9 / Rocky 9** | `firewalld.service` (bawaan) | `/etc/firewalld/zones/*.xml` | `firewall-cmd --reload` |
| **RHEL 9 (nft murni)** | `nftables.service` | `/etc/sysconfig/nftables.conf` | `systemctl disable --now firewalld && systemctl enable --now nftables` |

### Pencegahan Penguncian Pesawat Manajemen (Sakelar Orang Mati)
Jangan pernah menerapkan kebijakan firewall jarak jauh baru melalui SSH tanpa pengatur waktu rollback otomatis:

```bash
# 1. Dry-run validate syntax and kernel compatibility
sudo nft -c -f /etc/nftables.conf

# 2. Arm a 120-second automatic rollback
sudo systemd-run --on-active=120s --unit=fw-rollback /bin/sh -c 'nft flush ruleset'

# 3. Load the new policy
sudo nft -f /etc/nftables.conf

# 4. Open a NEW SSH session in a second terminal to verify connectivity!
#    If successful, disarm the rollback:
sudo systemctl stop fw-rollback.timer
```

Selalu pertahankan akses konsol out-of-band (IPMI/iLO/serial/`virsh console`) untuk gateway produksi.

---

## 10. Verifikasi

1. **Validasi sintaksis**: `sudo nft -c -f /etc/nftables.conf` (keluar dari `0`).
2. **Verifikasi pemetaan NAT**: `sudo conntrack -L -n` (menampilkan `src=10.10.20.50 ... [ASSURED]` dengan tupel balasan yang diterjemahkan `dst=203.0.113.10`).
3. **Verifikasi NDP IPv6**: `ip -6 neigh show` (tetangga mencapai `REACHABLE`, bukan `INCOMPLETE`/`FAILED`).
4. **Verifikasi kebijakan keluar**: Dari LAN, `curl -I https://example.com` berhasil; `nc -zv 1.1.1.1 25` kehabisan waktu dan mencatat `NFT-DROP-FWD:` di `journalctl -k`.

---

## 11. Pemecahan masalah

### Metode Diagnostik 10 Langkah Terstruktur (NAT & Multi-Zona)
1. Konfirmasikan `sysctl net.ipv4.ip_forward` (`1`) dan `net.ipv6.conf.all.forwarding` (`1`).
2. Verifikasi pass `nft -c -f /etc/nftables.conf` dengan bersih.
3. Periksa `nft list ruleset` untuk urutan aturan dan penghitung paket bukan nol.
4. Konfirmasikan aturan `forward` cocok dengan IP tujuan **pasca-DNAT** dan IP sumber **pra-SNAT**.
5. Periksa `sudo conntrack -L` untuk memverifikasi tupel NAT asli vs. balasan.
6. Periksa `ip -6 neigh show` untuk entri NDP `FAILED` jika IPv6 terhenti.
7. Jalankan `tcpdump -ni <ingress_iface>` dan `tcpdump -ni <egress_iface>` secara bersamaan untuk mengisolasi apakah paket dijatuhkan dalam perutean, `forward`, atau pengembalian asimetris.
8. Verifikasi perutean kembali pada server DMZ/LAN (gateway default harus mengarah kembali ke firewall).
9. Aktifkan `meta nftrace set 1` + `sudo nft monitor trace` pada aliran pengujian.
10. Periksa `journalctl -k | grep NFT-DROP` untuk log drop eksplisit.

### Mode Kegagalan Umum
- **Port forward (DNAT) dikonfigurasi, tetapi paket tidak pernah mencapai server DMZ**: Aturan `forward` yang mengizinkan `ip daddr $WEB_SRV` pasca-DNAT tidak ada, atau gateway default server DMZ melewati firewall (jalur balik asimetris).
- **IPv6 `ping6` gagal segera setelah mengaktifkan `policy drop`**: ICMPv6 NDP (`nd-neighbor-solicit` / `nd-neighbor-advert`) dihilangkan di `inet filter input`.
- **Hairpin NAT hang di `SYN-ACK`**: DNAT dijalankan di `prerouting`, tetapi SNAT `postrouting` yang hilang memungkinkan server membalas langsung ke IP pribadi klien LAN.

---

## 12. Keamanan

- **Pengurutan Aturan Optimal**: Selalu tempatkan (1) `iif "lo" accept`, (2) `ct state invalid drop`, (3) `ct state established,related accept`, (4) ICMPv6 NDP/PMTUD, (5) aturan layanan `ct state new` eksplisit, (6) `log` dengan tarif terbatas, (7) `counter drop`. Menempatkan `established,related` di dekat bagian atas memastikan >99% paket cocok dalam waktu $O(1)$.
- **Anti-Spoofing (uRPF)**: Aktifkan `net.ipv4.conf.all.rp_filter = 1` (mode ketat) pada antarmuka satu rumah atau `2` (mode longgar) pada router multi-rumah, dan hapus bogon/RFC 1918 yang tiba di `WAN_IF`.
- **Pemfilteran Egress dengan Hak Istimewa Terkecil**: Batasi `LAN -> WAN` ke port yang diperlukan (`80`, `443`, `53`, `123`) untuk memblokir protokol keluar yang tidak sah dan malware C2.

---

## 13. Rekayasa Lanjutan

- **ECMP / Multi-WAN Failover**: Gabungkan `fwmark` + `ct mark` + `ip rule` dengan tabel perutean yang diperiksa kondisinya sehingga paket yang kembali selalu keluar dari antarmuka WAN yang sama dengan yang mereka masukkan (mencegah NAT asimetris).
- **NAT Skala Besar (CGNAT)**: Gunakan alokasi port `snat to 203.0.113.0/24 persistent` atau `random`, sesuaikan `nf_conntrack_max` dan `hashsize`, dan perluas `net.ipv4.ip_local_port_range`.

---

## 14. Laboratorium: Router WAN/DMZ/LAN Multi-Zona dengan NAT & IPv6 NDP

1. **Tujuan pembelajaran**: Menerapkan dan memverifikasi router 3 zona (`WAN`, `DMZ`, `LAN`) `nftables` dengan SNAT, DNAT, Hairpin NAT, dan IPv6 NDP, lalu mendiagnosis tiga kesalahan yang disuntikkan.
2. **Pengetahuan yang dibutuhkan**: E1, E2, `ip netns`, `nft`.
3. **Lingkungan yang diperlukan**: Host Linux dengan `iproute2`, `nftables`, `conntrack-tools`, `curl`, `python3`.
4. **Topologi**:
   ```teks
   [ns_wan: 203.0.113.2/24] <--- veth_w --- [ns_fw: WAN .10, DMZ 10.10.10.1, LAN 10.10.20.1] ---> [ns_dmz: 10.10.10.10]
                                                              |
                                                              +---> [ns_lan: 10.10.20.50]
   ```
5. **Pengalamatan**: `ns_wan` (`203.0.113.2/24`), `ns_fw` (`203.0.113.10/24`, `10.10.10.1/24`, `10.10.20.1/24`), `ns_dmz` (`10.10.10.10/24`), `ns_lan` (`10.10.20.50/24`).
6. **Kondisi awal**: `ip_forward=1` di `ns_fw`, server HTTP berjalan di `ns_dmz:80`.
7. **Tugas**:
   - Buat 4 namespace dan pasangan `veth`, tetapkan IP dan rute default yang menunjuk ke `ns_fw`.
   - Muat kebijakan Bagian 8 `nftables` di dalam `ns_fw` (menyesuaikan nama antarmuka menjadi `veth_w`, `veth_d`, `veth_l`).
   - Uji `ip netns exec ns_wan curl -s http://203.0.113.10` (DNAT) dan `ip netns exec ns_lan curl -s http://203.0.113.10` (Hairpin NAT).
8. **Perilaku yang diharapkan**: Kedua permintaan `curl` menampilkan HTTP 200; `ns_lan` → `203.0.113.2:25` dihapus dan dicatat.
9. **Verifikasi**: `ip netns exec ns_fw conntrack -L` menampilkan tupel SNAT dan DNAT; `nft list ruleset` menunjukkan penghitung bukan nol.
10. **Skenario Kegagalan (Injeksi Kesalahan)**:
    - **Kesalahan A (Jepit Rambut Rusak)**: Hapus aturan jepit rambut `snat` di `postrouting` dan uji `ns_lan` → `203.0.113.10`. Amati batas waktu.
    - **Kesalahan B (IPv6 NDP Rusak)**: Tetapkan `fd00:10::1/64` dan `fd00:10::10/64`, hapus aturan `nd-neighbor-solicit` dari `input`, siram `ip -6 neigh`, dan amati kegagalan `ping6`.
    - **Fault C (Wrong Forward Rule)**: Ubah aturan `forward` dari `ip daddr $WEB_SRV` menjadi `ip daddr $WAN_IP`. Amati kegagalan lalu lintas DNAT karena `forward` melihat IP pasca-DNAT.
11. **Panduan mengatasi masalah**: Gunakan `nft monitor trace`, `conntrack -L`, dan `tcpdump` di `veth_d`.
12. **Pembersihan**: `for ns in ns_wan ns_fw ns_dmz ns_lan; do ip netns del $ns; done`.
13. **Eksperimen lebih lanjut**: Menerapkan perutean kebijakan `fwmark` yang memisahkan HTTP (`0x10`) dan SSH (`0x20`) di dua tautan WAN.

---

## 15. Penilaian

- **Level 1 (Recall)**: Bedakan SNAT, MASQUERADE, DNAT, dan REDIRECT, dan nyatakan kait Netfilter mana yang digunakan masing-masing.
- **Level 2 (Pemahaman)**: Jelaskan mengapa aturan `nftables` `forward` yang memfilter layanan penerusan port harus cocok dengan IP DMZ internal, bukan VIP WAN eksternal.
- **Level 3 (Aplikasi)**: Tulis aturan `nftables` `input` yang mengizinkan IPv6 Neighbor Discovery (RFC 4890) wajib dengan `ip6 hoplimit 255`.
- **Level 4 (Analisis)**: Diagnosis mengapa klien LAN terhubung ke WAN VIP yang DNATnya ke server DMZ hang di `SYN-ACK`, dan tulis aturan `postrouting` yang tepat untuk memperbaikinya.
- **Level 5 (Sintesis)**: Dengan diagram jaringan perusahaan 4 zona (`WAN`/`DMZ`/`LAN`/`MGMT`) dan persyaratan jalan keluar tanpa kepercayaan, buatlah `/etc/nftables.conf` atomik yang lengkap dengan perlindungan lock-in bidang manajemen dan logging dengan tingkat terbatas.

---

## 16. Referensi

1. RFC 4861 — *Neighbor Discovery untuk IP versi 6 (IPv6)*
2. RFC 4890 — *Rekomendasi untuk Memfilter Pesan ICMPv6 di Firewall*
3. Proyek Netfilter — *Dokumentasi NAT & Set nftables*: https://wiki.nftables.org/
4. Panduan Linux `nft(8)`, `conntrack(8)`, `ip-rule(8)`, `firewall-cmd(1)`
5. Red Hat Enterprise Linux 9 — *Mengamankan Jaringan: Menggunakan dan Mengonfigurasi firewalld*
6. Buku Panduan Administrator Debian — *Keamanan Jaringan dan Firewall*
