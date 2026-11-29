---
i18n:
  source: projects/project-02-enterprise-network.md
  source_hash: 1d3ac9a7e148
  status: translated
---

# Proyek 02: Infrastruktur Jaringan Perusahaan

**Tahap**: Tahap 3 — Rekayasa Jaringan & Pemrosesan Paket  
**Prasyarat**: `D1`–`D5`, `E1`–`E3`, Proyek 01  
**Tingkat Kompetensi Target**: Tingkat 2–4 (Pelacakan Paket, Firewalling, & Desain Perutean)

---

## 1. Persyaratan

### 1.1 Persyaratan Fungsional
- **FR-1 (Pengalamatan IPAM & VLSM)**: Dengan alokasi pribadi `/22` (`10.20.0.0/22`), rancang rencana pengalamatan VLSM yang tidak tumpang tindih untuk:
  - `VLAN 10 — MGMT` (hingga 60 host)
  - `VLAN 20 — CORP-LAN` (hingga 250 host)
  - `VLAN 30 — DMZ-PUBLIC` (hingga 30 host)
  - `VLAN 40 — DATA-TIER` (hingga 60 host)
  - `WG-TUNNEL` (VPN WireGuard titik-ke-multipoint, `/24` atau `/28`)
  - Cadangan ruang yang tersisa untuk pertumbuhan di masa depan.
- **FR-2 (Linux Router & 802.1Q VLAN Trunking)**: Konfigurasikan gateway Linux dual-homed (`gw-edge-01`) dengan antarmuka WAN eksternal (`eth0`, DHCP atau static upstream) dan trunk 802.1Q internal (`eth1`) yang membawa VLAN 10, 20, 30, dan 40 via `systemd-networkd` atau `NetworkManager` (`nmcli`).
- **FR-3 (Routing & Kernel Forwarding)**: Mengaktifkan penerusan IPv4 (`net.ipv4.ip_forward=1`), menonaktifkan pengalihan ICMP, dan mengonfigurasi kebijakan deterministik/perutean statis di semua VLAN dan terowongan VPN.
- **FR-4 (Firewall & NAT `nftables` Stateful)**:
  - Rantai `input` dan `forward` yang dijatuhkan secara default.
  - Izinkan lalu lintas kembali `established,related`; jatuhkan status koneksi `invalid`.
  - Lakukan **SNAT/Masquerade** pada lalu lintas WAN keluar dari `VLAN 20` dan `WG-TUNNEL`.
  - Lakukan **DNAT** (penerusan port) dari WAN TCP/443 ke host web DMZ di `VLAN 30`.
  - Menerapkan segmentasi antar-VLAN yang ketat:
    - `VLAN 20 (CORP)` $\rightarrow$ `VLAN 30 (DMZ)`: hanya TCP 80/443.
    - `VLAN 20 (CORP)` $\rightarrow$ `VLAN 10 (MGMT)`: SSH (22) hanya dari host lompat admin yang ditunjuk.
    - `VLAN 30 (DMZ)` $\rightarrow$ `VLAN 40 (DATA)`: hanya TCP 5432/3306 (secara eksplisit memblokir DMZ $\rightarrow$ CORP dan DMZ $\rightarrow$ MGMT).
- **FR-5 (VPN Akses Jarak Jauh Terenkripsi)**: Menerapkan terowongan WireGuard (`wg0`) di `gw-edge-01` (UDP/51820) yang memungkinkan klien pejuang jalan jarak jauh menjangkau `VLAN 10 (MGMT)` dan `VLAN 20 (CORP)` dengan kontrol akses yang didukung firewall.

### 1.2 Persyaratan Non-Fungsional
- **NFR-1 (Determinisme)**: Semua perubahan aturan `nftables` harus bersifat atomik (`nft -f /etc/nftables.conf` dengan `flush ruleset`).
- **NFR-2 (Observability)**: Paket yang dijatuhkan melanggar kebijakan antar-VLAN harus dicatat dengan batas kecepatan (`limit rate 5/minute`) dengan awalan yang dapat diidentifikasi (`NFT-DROP-FWD: `) hingga `journald`/`syslog`.
- **NFR-3 (Persistence)**: Semua antarmuka VLAN, sysctls, terowongan WireGuard, dan aturan `nftables` harus tetap bertahan dengan baik saat reboot.

---

## 2. Kendala

- **Mesin Firewall**: Harus menggunakan `nftables` asli (`/etc/nftables.conf` atau `/etc/nftables/main.nft`)—wrapper lama `iptables` atau `ufw`/`firewalld` tidak diizinkan untuk router inti.
- **Tidak Ada Bypass Permisif**: Kebijakan default `accept` pada `forward` atau `input`, atau `masquerade` tanpa pelingkupan `oifname`, otomatis gagal.
- **Disiplin MTU**: Antarmuka WireGuard MTU harus disetel secara eksplisit (`1420` byte melalui Ethernet 1500-byte) untuk mencegah lubang hitam fragmentasi senyap.

---

## 3. Arsitektur

### 3.1 Rencana Pengalamatan VLSM (`10.20.0.0/22`)

| Segmen | ID VLAN | Subnet/Masker | Rentang Host yang Dapat Digunakan | IP Gerbang | Tujuan |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **PERUSAHAAN-LAN** | 20 | `10.20.0.0/24` | `.1` – `.254` (254) | `10.20.0.1` | Stasiun kerja perusahaan |
| **MGMT** | 10 | `10.20.1.0/26` | `.1` – `.62` (62) | `10.20.1.1` | Di luar band / SSH / pemantauan |
| **TINGKAT DATA** | 40 | `10.20.1.64/26` | `.65` – `.126` (62) | `10.20.1.65` | Basis data & keadaan internal |
| **DMZ-PUBLIK** | 30 | `10.20.1.128/27` | `.129` – `.158` (30) | `10.20.1.129` | Proksi/layanan yang berhubungan dengan publik |
| **TUNNEL WG** | — | `10.20.1.160/28` | `.161` – `.174` (14) | `10.20.1.161` | Rekan VPN WireGuard |
| **Dipesan** | — | `10.20.2.0/23` + `.1.176/28` | — | — | Ekspansi di masa depan |

### 3.2 Topologi Jaringan

```mermaid
flowchart LR
    WAN["WAN / Upstream ISP<br/>(eth0)"] <-->|"SNAT + DNAT (TCP/443)<br/>UDP/51820 (WG)"| GW["gw-edge-01<br/>Linux Router + nftables"]
    CLIENT["Remote Admin<br/>WireGuard Client"] <==>|"Encrypted Tunnel<br/>10.20.1.162/32"| GW

    subgraph TRUNK["eth1 (802.1Q Trunk)"]
        GW --- V10["VLAN 10: MGMT<br/>10.20.1.0/26"]
        GW --- V20["VLAN 20: CORP<br/>10.20.0.0/24"]
        GW --- V30["VLAN 30: DMZ<br/>10.20.1.128/27"]
        GW --- V40["VLAN 40: DATA<br/>10.20.1.64/26"]
    end
```


---

## 4. Analisis Ketergantungan

| Komponen | Ketergantungan Hulu | Tanggungan Hilir | Dampak Kegagalan |
| :--- | :--- | :--- | :--- |
| **Modul Kernel 802.1Q (`8021q`)** | Tautan fisik/virtio `eth1` | `eth1.10`, `eth1.20`, `eth1.30`, `eth1.40` | Hilangnya total konektivitas internal L2/L3 |
| **Sysctl (`ip_forward=1`)** | `/etc/sysctl.d/99-router.conf` | Semua perutean antar VLAN & WAN | Router menjatuhkan paket transit secara diam-diam sebelum kait `forward` |
| **`nftables.service`** | `network-pre.target` | SNAT, DNAT, isolasi antar VLAN | Paparan keamanan (jika tidak dikonfigurasi) atau penurunan lalu lintas total |
| **WireGuard (`wg0`)** | `eth0` WAN IP, aturan UDP/51820 `input`, kunci | Akses admin jarak jauh ke `VLAN 10` | Pemadaman manajemen jarak jauh |

---

## 5. Pedoman Pelaksanaan

### 5.1 Penerusan & Pengerasan Kernel (`/etc/sysctl.d/99-router.conf`)

```ini
net.ipv4.ip_forward = 1
net.ipv4.conf.all.rp_filter = 1
net.ipv4.conf.default.rp_filter = 1
net.ipv4.conf.all.accept_redirects = 0
net.ipv4.conf.all.send_redirects = 0
net.ipv4.conf.all.log_martians = 1
```

Segera terapkan: `sysctl --system`.

### 5.2 Antarmuka VLAN
- **Debian/Ubuntu (`systemd-networkd`)**: Tentukan file `/etc/systemd/network/10-eth1.network` (`VLAN=eth1.10`, `VLAN=eth1.20`, dll.), `.netdev` (`Kind=vlan`, `Id=10`), dan file per-VLAN `.network` dengan IP gateway statis.
- **RHEL/Berbatu (`NetworkManager`)**:
  ``` pesta
  nmcli con tambahkan tipe vlan con-name vlan10 dev eth1 id 10 ipv4.addresses 10.20.1.1/26 ipv4.method manual
  ```
  Ulangi untuk VLAN 20, 30, dan 40.

### 5.3 Pelindung Kawat (`wg0`)
Hasilkan kunci dengan `umask 077`:

```bash
wg genkey | tee /etc/wireguard/server.key | wg pubkey > /etc/wireguard/server.pub
```

Konfigurasikan `/etc/wireguard/wg0.conf`:

```ini
[Interface]
Address = 10.20.1.161/28
ListenPort = 51820
PrivateKey = <server_private_key>
MTU = 1420

[Peer]
PublicKey = <client_public_key>
AllowedIPs = 10.20.1.162/32
```

Aktifkan: `systemctl enable --now wg-quick@wg0`.

### 5.4 Aturan `nftables` (`/etc/nftables.conf`)
- **Debian/Ubuntu**: `/etc/nftables.conf` (`systemctl enable --now nftables`)
- **RHEL/Rocky**: `/etc/sysconfig/nftables.conf` (termasuk `/etc/nftables/*.nft`)

Struktur inti:

```nft
#!/usr/sbin/nft -f
flush ruleset

table inet filter {
    chain input {
        type filter hook input priority filter; policy drop;
        iifname "lo" accept
        ct state established,related accept
        ct state invalid drop
        icmp type echo-request limit rate 5/second accept
        udp dport 51820 accept
        iifname { "eth1.10", "wg0" } tcp dport 22 accept
        limit rate 5/minute log prefix "NFT-DROP-IN: "
    }

    chain forward {
        type filter hook forward priority filter; policy drop;
        ct state established,related accept
        ct state invalid drop

        # WAN outbound SNAT clients
        iifname { "eth1.20", "wg0" } oifname "eth0" accept

        # DNAT inbound to DMZ web server
        iifname "eth0" oifname "eth1.30" ip daddr 10.20.1.130 tcp dport 443 accept

        # Inter-VLAN segmentation
        iifname "eth1.20" oifname "eth1.30" tcp dport { 80, 443 } accept
        iifname "eth1.30" oifname "eth1.40" tcp dport { 5432, 3306 } accept
        iifname "wg0" oifname { "eth1.10", "eth1.20" } accept

        limit rate 5/minute log prefix "NFT-DROP-FWD: "
    }
}

table ip nat {
    chain prerouting {
        type nat hook prerouting priority dstnat; policy accept;
        iifname "eth0" tcp dport 443 dnat to 10.20.1.130:443
    }
    chain postrouting {
        type nat hook postrouting priority srcnat; policy accept;
        oifname "eth0" ip saddr { 10.20.0.0/24, 10.20.1.160/28 } masquerade
    }
}
```

Validasi sintaksis sebelum memuat: `nft -c -f /etc/nftables.conf`.

---

## 6. Desain Keamanan

- **Isolasi Zona**: DMZ (`VLAN 30`) tidak dapat memulai koneksi ke `MGMT` (`VLAN 10`) atau `CORP` (`VLAN 20`), sehingga membatasi pergerakan lateral jika layanan publik terganggu.
- **Anti-Spoofing**: `rp_filter=1` yang ketat pada semua antarmuka akan menghapus paket yang tiba di antarmuka yang tidak cocok dengan rute jalur balik terbaik.
- **Perlindungan Kunci Pribadi**: `/etc/wireguard/server.key` harus dimiliki oleh `root:root` dengan mode `0600`.
- **Conntrack Hygiene**: Menghapus `ct state invalid` mencegah paket TCP yang formatnya salah atau keluar dari jendela agar tidak melewati aturan stateful.

---

## 7. Rencana Verifikasi

| ID Tes | Sasaran | Perintah / Metode | Kriteria Lulus yang Diharapkan |
| :--- | :--- | :--- | :--- |
| **V-01** | VLSM & VLAN | `ip -br addr` dan `ip -d link show eth1.10` | Keempat subantarmuka VLAN `UP` dengan ID 802.1Q dan IP VLSM yang tepat |
| **V-02** | Tabel Perutean | `ip route show` | Rute terhubung untuk keempat VLAN + `wg0` + default melalui `eth0` |
| **V-03** | SNAT & Sambungan | Keriting dari host `VLAN 20`; jalankan `conntrack -L` di `gw-edge-01` | Menampilkan terjemahan `src=<WAN_IP>` di `postrouting` |
| **V-04** | DNAT | Curl `https://<WAN_IP>` dari host eksternal + `tcpdump -i eth1.30 host 10.20.1.130 and port 443` | SYN tiba di `10.20.1.130:443` |
| **V-05** | Segmentasi Negatif | Coba `nc -zv 10.20.1.10 22` dari `VLAN 30` (DMZ) | Waktu habis; `journalctl -k \| grep NFT-DROP-FWD` mencatat penurunan |
| **V-06** | Terowongan WireGuard | `wg show` di `gw-edge-01` + `ping 10.20.1.1` dari klien jarak jauh | Stempel waktu jabat tangan terkini; kenaikan byte transfer dua arah |

---

## 8. Pengujian Kegagalan

### Kesalahan 1: Perutean Asimetris / Penurunan `rp_filter`
- **Injeksi**: Tambahkan jalur sekunder atau rute statis yang salah dikonfigurasi pada host VLAN sehingga paket tiba di `eth1.20` dengan IP sumber milik `VLAN 40`.
- **Diagnostik**: `nstat -az TcpExt*` / `sysctl net.ipv4.conf.all.log_martians=1` -> `journalctl -k` menunjukkan `martian source` -> lacak dengan `ip route get <src_ip> from <dst_ip> iif eth1.20`.

### Kesalahan 2: Cakupan Penyamaran `postrouting` Hilang
- **Injeksi**: Hapus `10.20.1.160/28` dari aturan `masquerade`.
- **Diagnostik**: `tcpdump -i eth0 icmp` di `gw-edge-01` menunjukkan paket yang meninggalkan `eth0` dengan sumber RFC1918 yang belum di-nat `10.20.1.162` dan tidak ada balasan yang kembali.

### Kesalahan 3: Lubang Hitam WireGuard MTU
- **Injeksi**: Setel `MTU = 1500` di `wg0` melalui tautan WAN 1500 byte dan transfer muatan besar (`ssh` atau `curl`).
- **Diagnostik**: `ping` kecil berhasil, transfer TCP besar terhenti setelah jabat tangan -> `ping -M do -s 1400 10.20.1.1` gagal -> perbaiki `MTU = 1420`.

---

## 9. Persyaratan Dokumentasi

1. **Tabel VLSM IPAM**: Lengkapi alokasi subnet, alamat siaran, dan blok cadangan.
2. **Matriks Kebijakan Firewall**: Zona sumber, zona tujuan, protokol/port, perilaku NAT, dan justifikasi.
3. **Panduan Pelacakan Paket**: Jejak tertulis paket dari `WAN` $\rightarrow$ `DNAT` $\rightarrow$ `eth1.30` $\rightarrow$ `eth1.40` (DB), memberi nama setiap kait Netfilter yang dilalui.

---

## 10. Kriteria Evaluasi

| Kriteria | Berat | Tingkat Penilaian | Lulus Standar |
| :--- | :--- | :--- | :--- |
| Desain VLSM & Konfigurasi VLAN 802.1Q | 25% | Tingkat 2–3 | Tidak ada subnet yang tumpang tindih; VLAN persisten di `ip addr` dan reboot |
| Segmentasi `nftables`, SNAT, & DNAT | 30% | Tingkat 3–4 | Kebijakan penghapusan default, SNAT/DNAT yang berfungsi, pengujian negatif terverifikasi dengan entri log |
| WireGuard VPN & Penyetelan MTU | 20% | Tingkat 3 | Jabat tangan aktif, akses firewall terbatas, `MTU = 1420` |
| Bukti Verifikasi & Pengambilan Paket | 15% | Tingkat 3 | Output `tcpdump` dan `conntrack -L` membuktikan terjemahan dan penurunan |
| Injeksi Kesalahan & Analisis Akar Penyebab | 10% | Tingkat 3–4 | Diagnosis kesalahan Mars/NAT/MTU yang akurat tanpa menonaktifkan firewall |
