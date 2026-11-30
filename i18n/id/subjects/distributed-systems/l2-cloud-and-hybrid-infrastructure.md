---
i18n:
  source: subjects/distributed-systems/l2-cloud-and-hybrid-infrastructure.md
  source_hash: cb07e914aef2
  status: translated
---

# L2: Infrastruktur Cloud dan Hybrid, WireGuard Site-to-Site Mesh, dan Provisi Otomatis

**Domain:** L — Sistem Terdistribusi dan Infrastruktur Tingkat Lanjut  
**Status:** Complete  
**Prasyarat:** VLAN dan perutean dinamis (`d5`), firewall dan NAT (`e3`), otomasi dengan cloud-init (`g3`).

---

## 1. The Engineering Challenge: Bridging On-Premises and Multi-Cloud Networks

Infrastruktur enterprise jarang sekali berada sepenuhnya di dalam satu pusat data. Sistem produksi beroperasi di seluruh topologi hybrid: klaster virtualisasi on-premises privat (seperti lingkungan Debian 12 Proxmox kita pada `10.0.1.0/24`) yang saling terhubung dengan Virtual Private Cloud (VPC, seperti AWS atau Google Cloud pada `172.16.0.0/16`).

Beroperasi melintasi batas-batas hybrid menimbulkan tantangan operasional yang kritis:
- **Keamanan dan Latensi Interkoneksi:** Transit Internet publik tanpa enkripsi mengekspos lalu lintas ke penyadapan. Terowongan IPsec IKEv2 lawas memerlukan daemon userspace yang berat (StrongSwan), proposal fase 1/fase 2 yang rumit, dan negosiasi rekeying yang rentan putus saat beban tinggi.
- **Perutean Kriptografis (Cryptokey Routing):** VPN tradisional memisahkan enkripsi paket dari perutean IP, yang menyebabkan loop perutean, kebijakan keamanan yang tidak cocok, dan injeksi paket yang tidak sah.
- **Provisi Deklaratif Otomatis:** Di lingkungan cloud, mesin bersifat sekali pakai (disposable) dan efemeral. Jika seorang insinyur memasang paket atau mengonfigurasi antarmuka jaringan secara manual melalui SSH, infrastruktur akan mengalami drift konfigurasi dan tidak dapat diskalakan secara horizontal.

Standar industri modern untuk jaringan hybrid yang aman adalah **WireGuard**: protokol VPN tingkat kernel yang sangat cepat menggunakan kriptografi mutakhir (Curve25519, ChaCha20-Poly1305, BLAKE2s) dan **Cryptokey Routing**, dipadukan dengan **Cloud-Init** untuk inisialisasi instance yang otomatis dan dapat direproduksi.

Misi operasional kita dalam pelajaran ini:
- Men-deploy dan mengonfigurasi terowongan WireGuard site-to-site tingkat kernel yang menghubungkan gateway on-premises kita `10.0.1.254` (IP publik `200.200.200.1`) ke gateway cloud jarak jauh di `200.200.200.20`.
- Menguasai setiap direktif di `/etc/wireguard/wg0.conf` baris demi baris.
- Menulis manifes provisi user-data `cloud-init` otomatis yang melakukan bootstrap node cloud hybrid secara idempoten.
- Memeriksa handshake terowongan, metrik transfer, dan tabel perutean kernel menggunakan `wg` dan `ip route`.
- Menyuntikkan dan mendiagnosis kegagalan hybrid yang realistis: paket dibuang akibat `AllowedIPs`, batas waktu status NAT yang hening, dan kesalahan eksekusi YAML cloud-init.
- Menulis skrip audit terowongan dan perutean otomatis yang memverifikasi kesehatan handshake dan latensi lintas cloud.

---

## 2. Step 1: Install WireGuard and Cloud Provisioning Utilities

Masuk ke server gateway dan pasang alat kernel WireGuard beserta utilitas cloud:

```bash
sudo apt-get update && sudo apt-get install -y wireguard wireguard-tools cloud-init iproute2
```

### Understand the packages installed

- `wireguard`: Memasang modul kernel Linux in-tree (`wireguard.ko`) yang mengenkripsi dan merutekan paket langsung di dalam subsistem jaringan kernel tanpa peralihan konteks ke userspace.
- `wireguard-tools`: Menyediakan CLI kontrol administratif `wg` dan wrapper konfigurasi `wg-quick`.
- `cloud-init`: Sistem inisialisasi instance cloud multi-distribusi standar industri.
- `iproute2`: Menyediakan utilitas manajemen `ip`, `ss`, dan tabel perutean.

Aktifkan penerusan IPv4 (forwarding) di kernel Linux:

```bash
echo "net.ipv4.ip_forward = 1" | sudo tee /etc/sysctl.d/99-wireguard-forward.conf
sudo sysctl --system
```

---

## 3. Step 2: Generate Cryptographic Keys and Author the WireGuard Configuration (/etc/wireguard/wg0.conf)

WireGuard mengautentikasi peer menggunakan pasangan kunci asimetris Curve25519.

Hasilkan kunci privat dan publik lokal:

```bash
sudo mkdir -p /etc/wireguard
umask 077
wg genkey | sudo tee /etc/wireguard/private.key | wg pubkey | sudo tee /etc/wireguard/public.key
```

Periksa kunci base64 yang dihasilkan:

```bash
sudo cat /etc/wireguard/private.key
sudo cat /etc/wireguard/public.key
```

Buka file konfigurasi WireGuard:

`/etc/wireguard/wg0.conf`

Masukkan konfigurasi produksi ini secara persis ke dalam file:

```ini
# /etc/wireguard/wg0.conf - Hybrid Site-to-Site Tunnel Configuration
[Interface]
Address = 10.0.100.1/30
ListenPort = 51820
PrivateKey = REPLACE_WITH_LOCAL_PRIVATE_KEY
SaveConfig = false

# Firewall routing rules for hybrid transit
PostUp = iptables -A FORWARD -i wg0 -j ACCEPT; iptables -A FORWARD -o wg0 -j ACCEPT; iptables -t nat -A POSTROUTING -o eth0 -j MASQUERADE
PostDown = iptables -D FORWARD -i wg0 -j ACCEPT; iptables -D FORWARD -o wg0 -j ACCEPT; iptables -t nat -D POSTROUTING -o eth0 -j MASQUERADE

[Peer]
# Cloud Gateway Peer (AWS/GCP Endpoint)
PublicKey = dGVzdC1wdWJsaWMta2V5LWNsb3VkLWdhdGV3YXktMjAyNg==
Endpoint = 200.200.200.20:51820
AllowedIPs = 10.0.100.2/32, 172.16.0.0/16
PersistentKeepalive = 25
```

Ganti placeholder private key dengan private key lokal Anda yang sebenarnya:

```bash
PRIV_KEY=$(sudo cat /etc/wireguard/private.key)
sudo sed -i "s|REPLACE_WITH_LOCAL_PRIVATE_KEY|$PRIV_KEY|" /etc/wireguard/wg0.conf
sudo chmod 600 /etc/wireguard/wg0.conf
```

### Understand what you just configured line by line

**Bagian `[Interface]`:**
- `Address = 10.0.100.1/30`: Menetapkan alamat IPv4 overlay terowongan internal ke antarmuka jaringan virtual `wg0`. Subnet `/30` menyediakan tepat dua IP host yang dapat digunakan (`.1` untuk on-premises, `.2` untuk gateway cloud).
- `ListenPort = 51820`: Port UDP standar tempat WireGuard mendengarkan paket terenkripsi yang masuk.
- `PrivateKey`: Kunci privat base64 Curve25519 32-byte milik gateway lokal. Harus dijaga dengan ketat (`chmod 600`).
- `SaveConfig = false`: Mencegah perubahan waktu proses yang dibuat melalui `wg set` menimpa file konfigurasi statis saat layanan dimatikan.
- `PostUp`: Perintah shell yang dieksekusi secara otomatis saat antarmuka aktif. Di sini, perintah menambahkan aturan penerusan `iptables` untuk merutekan lalu lintas antara jaringan lokal dan terowongan, serta melakukan masquerade paket keluar.
- `PostDown`: Membersihkan aturan `iptables` saat antarmuka dimatikan, mencegah aturan firewall basi.

**Bagian `[Peer]`:**
- `PublicKey`: Kunci publik base64 32-byte dari gateway cloud jarak jauh. Digunakan untuk mengenkripsi paket keluar dan mengautentikasi handshake yang masuk.
- `Endpoint = 200.200.200.20:51820`: Alamat IP publik dan port UDP dari gateway cloud jarak jauh.
- `AllowedIPs = 10.0.100.2/32, 172.16.0.0/16`: **Pengaturan paling penting di WireGuard (Cryptokey Routing).** Direktif ini menjalankan dua fungsi berbeda:
  1. *Perutean Keluar (Egress Routing):* WireGuard dan `wg-quick` menambahkan rute kernel yang mengarahkan setiap paket yang ditujukan ke `10.0.100.2` atau subnet cloud `172.16.0.0/16` ke dalam antarmuka `wg0`.
  2. *Keamanan Masuk (Ingress Security):* Saat mendekripsi paket masuk dari peer ini, WireGuard memverifikasi bahwa IP sumber bagian dalam cocok dengan alamat di `AllowedIPs`. Jika peer nakal mencoba memalsukan paket dari subnet lain, WireGuard akan langsung membuang paket tersebut.
- `PersistentKeepalive = 25`: Mengirimkan paket keepalive terenkripsi nol-byte yang diautentikasi setiap 25 detik. Sangat penting untuk menjaga entri tabel status NAT dan firewall tetap terbuka pada router perantara.

---

## 4. Step 3: Author Declarative Cloud Instance Provisioning (cloud-init user-data)

Saat memprovisi node worker cloud efemeral yang terhubung ke hybrid mesh kita, instance cloud harus mengonfigurasi dirinya sendiri secara otomatis pada booting pertama.

Buat template provisi deklaratif:

`/var/lib/cloud-init-templates/cloud-worker-userdata.yaml`

```bash
sudo mkdir -p /var/lib/cloud-init-templates
sudo nano /var/lib/cloud-init-templates/cloud-worker-userdata.yaml
```

Masukkan konfigurasi cloud-init ini secara tepat ke dalam file:

```yaml
#cloud-config
# Hybrid Cloud Worker Node Bootstrap Configuration
package_update: true
package_upgrade: false

packages:
  - wireguard-tools
  - curl
  - jq
  - htop

write_files:
  - path: /etc/wireguard/wg0.conf
    permissions: '0600'
    owner: root:root
    content: |
      [Interface]
      Address = 10.0.100.2/30
      PrivateKey = REPLACE_WITH_CLOUD_PRIVATE_KEY
      ListenPort = 51820

      [Peer]
      PublicKey = REPLACE_WITH_ONPREM_PUBLIC_KEY
      Endpoint = 200.200.200.1:51820
      AllowedIPs = 10.0.100.1/32, 10.0.1.0/24
      PersistentKeepalive = 25

runcmd:
  - systemctl enable --now wg-quick@wg0
  - ip route add 10.0.1.0/24 dev wg0 || true
  - echo "[CLOUD-INIT] Hybrid interconnect initialized successfully" > /var/log/hybrid-boot.log
```

### Understand the Cloud-Init Directives
- `#cloud-config`: Header ajaib wajib yang menunjukkan file ini adalah manifes deklaratif YAML cloud-init.
- `package_update: true`: Menjalankan `apt-get update` pada saat peluncuran awal instance.
- `packages`: Mendeklarasikan daftar paket deb yang dipasang sebelum skrip pasca-boot dijalankan.
- `write_files`: Menulis file konfigurasi ke disk instance dengan izin ketat (`0600`) sebelum layanan jaringan diinisialisasi.
- `runcmd`: Perintah shell berurutan yang dieksekusi di akhir proses boot, mengaktifkan layanan systemd WireGuard (`wg-quick@wg0`).

---

## 5. Step 4: Validate, Launch, and Inspect the WireGuard Tunnel

Mulai antarmuka WireGuard menggunakan `wg-quick`:

```bash
sudo wg-quick up wg0
```

Verifikasi status antarmuka dan soket:

```bash
sudo wg show wg0
```

Output yang diharapkan:
```
interface: wg0
  public key: oP8x7bF9gK...=
  private key: (hidden)
  listening port: 51820

peer: dGVzdC1wdWJsaWMta2V5LWNsb3VkLWdhdGV3YXktMjAyNg==
  endpoint: 200.200.200.20:51820
  allowed ips: 10.0.100.2/32, 172.16.0.0/16
  transfer: 0 B received, 0 B sent
  persistent keepalive: every 25 seconds
```

Periksa penambahan tabel perutean kernel yang dibuat oleh `wg-quick`:

```bash
ip route show dev wg0
```

Output yang diharapkan:
```
10.0.100.0/30 proto kernel scope link src 10.0.100.1
172.16.0.0/16 scope link
```
Perhatikan bahwa paket yang ditujukan untuk subnet cloud `172.16.0.0/16` secara otomatis dirutekan melalui `wg0`.

Aktifkan terowongan di seluruh reboot server:

```bash
sudo systemctl enable wg-quick@wg0
```

---

## 6. Step 5: Break It, Diagnose It, Fix It (Failure Engineering)

---

### Failure Scenario 1: Traffic Dropped by Cryptokey Routing (Missing Subnet in AllowedIPs)

**The Injected Fault:**  
Seorang insinyur menambahkan subnet VPC cloud baru `172.16.10.0/24` dan menambahkan rute kernel melalui `ip route add`, tetapi lupa menambahkan subnet tersebut ke `AllowedIPs` WireGuard:

```bash
sudo ip route add 172.16.10.0/24 dev wg0
# AllowedIPs still only contains 172.16.0.0/16
```

Coba kirim paket ke `172.16.10.5`:

```bash
ping -c 2 -W 1 172.16.10.5 || true
```

**The Observable Symptom:**  
`ping` menampilkan `Destination Host Unreachable` atau paket dibuang secara diam-diam dengan 100% packet loss, meskipun `ip route` menunjukkan rute mengarah ke `wg0`.

**The Diagnostic Procedure:**  
1. Periksa konfigurasi antarmuka WireGuard:
   ```bash
   sudo wg show wg0 allowed-ips
   ```
   Output:
   ```
   dGVzdC1wdWJsaWMta2V5LWNsb3VkLWdhdGV3YXktMjAyNg==	10.0.100.2/32 172.16.0.0/16
   ```
2. Periksa buffer ring kernel:
   ```bash
   sudo dmesg | grep -i wireguard || true
   ```
3. WireGuard menggunakan **Cryptokey Routing**: meskipun tabel perutean Linux mengarahkan paket ke `wg0`, WireGuard memeriksa IP tujuan terhadap daftar `AllowedIPs` setiap peer. Karena `172.16.10.5` tidak ada dalam `AllowedIPs`, WireGuard langsung membuang paket tersebut!

**The Fix:**  
Perbarui `AllowedIPs` secara dinamis atau edit `/etc/wireguard/wg0.conf`:

```bash
sudo wg set wg0 peer dGVzdC1wdWJsaWMta2V5LWNsb3VkLWdhdGV3YXktMjAyNg== allowed-ips 10.0.100.2/32,172.16.0.0/16,172.16.10.0/24
sudo wg show wg0 allowed-ips
```
Paket sekarang dienkripsi dan ditransmisikan.

---

### Failure Scenario 2: Silent Tunnel Stoppage Caused by Missing Keepalive Behind NAT

**The Injected Fault:**  
Peer cloud jarak jauh berada di belakang Stateful NAT Gateway agresif dengan batas waktu pelacakan koneksi UDP 30 detik. Insinyur menghilangkan `PersistentKeepalive`:

```bash
sudo wg set wg0 peer dGVzdC1wdWJsaWMta2V5LWNsb3VkLWdhdGV3YXktMjAyNg== persistent-keepalive 0
```

**The Observable Symptom:**  
Terowongan berfungsi segera setelah on-premises mengirim lalu lintas, tetapi ketika menganggur selama 60 detik, lalu lintas masuk dari cloud berhenti total. Paket cloud tidak dapat mencapai on-premises.

**The Diagnostic Procedure:**  
1. Periksa waktu handshake terakhir:
   ```bash
   sudo wg show wg0 latest-handshakes
   ```
2. Jika stempel waktu handshake terbaru lebih lama dari 180 detik, terowongan macet karena status firewall perantara telah kedaluwarsa dan tidak ada endpoint yang mengirim paket untuk menjaga pemetaan port NAT tetap terbuka.

**The Fix:**  
Pulihkan `PersistentKeepalive = 25`:

```bash
sudo wg set wg0 peer dGVzdC1wdWJsaWMta2V5LWNsb3VkLWdhdGV3YXktMjAyNg== persistent-keepalive 25
```
WireGuard melanjutkan pengiriman paket terenkripsi berkala, menjaga firewall stateful perantara tetap terbuka secara permanen.

---

## 7. Step 6: Practical Mastery Challenge & Acceptance Criteria

Tulis skrip audit latensi dan kesehatan terowongan hybrid otomatis `/usr/local/bin/hybrid-tunnel-audit.sh`.

1. **Requirements:**
   - Verifikasi bahwa antarmuka jaringan `wg0` aktif dan diberi IP `10.0.100.1`.
   - Verifikasi bahwa port mendengarkan UDP `51820` terbuka dan terikat ke WireGuard.
   - Verifikasi bahwa subnet cloud `172.16.0.0/16` terdaftar di `AllowedIPs`.
   - Verifikasi bahwa penerusan IP kernel (`net.ipv4.ip_forward`) bernilai `1`.
   - Catat hasil audit ke `/var/log/hybrid-tunnel-audit.log`.
   - Kembalikan exit code `0` saat sukses; kembalikan non-zero saat gagal.

### Script Implementation

```bash
sudo nano /usr/local/bin/hybrid-tunnel-audit.sh
```

Masukkan skrip ini ke dalam file:

```bash
#!/usr/bin/env bash
set -euo pipefail

LOG_FILE="/var/log/hybrid-tunnel-audit.log"
echo "[$(date)] Starting Hybrid Cloud WireGuard tunnel audit..." | tee -a "$LOG_FILE"

# 1. Verify Interface Status
if ! ip link show wg0 up &>/dev/null; then
    echo "[FAIL] WireGuard interface wg0 is not active!" | tee -a "$LOG_FILE"
    exit 1
fi
echo "[PASS] Interface wg0 is UP." | tee -a "$LOG_FILE"

# 2. Verify IP Address Assignment
IP_ASSIGNED=$(ip -4 addr show wg0 | grep -o '10.0.100.1' || true)
if [ -z "$IP_ASSIGNED" ]; then
    echo "[FAIL] Overlay IP 10.0.100.1 is not assigned to wg0!" | tee -a "$LOG_FILE"
    exit 1
fi
echo "[PASS] Overlay IP 10.0.100.1 verified." | tee -a "$LOG_FILE"

# 3. Verify Listening UDP Port
if ! ss -unl | grep -q ':51820'; then
    echo "[FAIL] WireGuard is not listening on UDP port 51820!" | tee -a "$LOG_FILE"
    exit 1
fi
echo "[PASS] Listening on UDP port 51820 verified." | tee -a "$LOG_FILE"

# 4. Verify AllowedIPs Includes Cloud VPC
ALLOWED=$(wg show wg0 allowed-ips)
if [[ "$ALLOWED" != *"172.16.0.0/16"* ]]; then
    echo "[FAIL] AllowedIPs does not contain cloud VPC subnet 172.16.0.0/16!" | tee -a "$LOG_FILE"
    exit 1
fi
echo "[PASS] Cloud VPC 172.16.0.0/16 present in AllowedIPs." | tee -a "$LOG_FILE"

# 5. Verify IP Forwarding
IP_FWD=$(cat /proc/sys/net/ipv4/ip_forward)
if [ "$IP_FWD" -ne 1 ]; then
    echo "[FAIL] IPv4 forwarding is disabled in kernel!" | tee -a "$LOG_FILE"
    exit 1
fi
echo "[PASS] Kernel IPv4 forwarding enabled." | tee -a "$LOG_FILE"

echo "[$(date)] Hybrid Cloud tunnel audit passed cleanly." | tee -a "$LOG_FILE"
exit 0
```

Jadikan skrip executable:

```bash
sudo chmod 750 /usr/local/bin/hybrid-tunnel-audit.sh
```

Eksekusi dan uji skrip audit:

```bash
sudo /usr/local/bin/hybrid-tunnel-audit.sh && echo "Audit Exit Code: $?"
cat /var/log/hybrid-tunnel-audit.log
```

Output yang diharapkan:
```
[PASS] Interface wg0 is UP.
[PASS] Overlay IP 10.0.100.1 verified.
[PASS] Listening on UDP port 51820 verified.
[PASS] Cloud VPC 172.16.0.0/16 present in AllowedIPs.
[PASS] Kernel IPv4 forwarding enabled.
Audit Exit Code: 0
```

Arsitektur VPN mesh site-to-site hybrid cloud, Cryptokey Routing WireGuard, dan provisi instance otomatis cloud-init telah diverifikasi.
