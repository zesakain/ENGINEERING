---
i18n:
  source: foundation/progressive-labs-levels-1-to-10.md
  source_hash: 4670a2a80416
  status: translated
---

# Lab Progresif: Level 1 hingga 10

**Prasyarat**: [Tahap 0: Literasi Digital](stage-00-digital-computer-literacy.md) hingga [Tahap 4: Landasan Jaringan](stage-04-networking-foundations.md)  
**Sasaran**: Membangun kepercayaan diri praktis secara progresif mulai dari memeriksa stasiun kerja Anda yang ada (Level 1) hingga menerapkan arsitektur perusahaan multi-VM yang lengkap (Level 10).  
**Capstone**: [LKS 2026 Linear Engineering Pathway](../lks-2026/index.md) · **Referensi**: [Glosarium Teknis Progresif](progressive-glossary.md)

---

## Ikhtisar Laboratorium & Perkembangan Kesulitan

```mermaid
graph LR
    subgraph Phase1["Tier 1: Host & OS Literacy"]
        L1["Level 1: Workstation Observer"] --> L2["Level 2: Filesystem Playground"]
        L2 --> L3["Level 3: Permissions Lab"]
        L3 --> L4["Level 4: Bash Automations"]
    end

    subgraph Phase2["Tier 2: Single VM & Services"]
        L4 --> L5["Level 5: First Linux VM"]
        L5 --> L6["Level 6: SSH & Networking"]
        L6 --> L7["Level 7: First Web Server"]
    end

    subgraph Phase3["Tier 3: Multi-Node Enterprise"]
        L7 --> L8["Level 8: Two-Node Network"]
        L8 --> L9["Level 9: 3-Tier Mini Stack"]
        L9 --> L10["Level 10: Full Enterprise (LKS)"]
    end

    style Phase1 fill:#171C24,stroke:#6366F1,stroke-width:1px,color:#E6EAF0
    style Phase2 fill:#171C24,stroke:#10B981,stroke-width:1px,color:#E6EAF0
    style Phase3 fill:#11151B,stroke:#F59E0B,stroke-width:2px,color:#E6EAF0
```


---

## Level 1: Mengamati Workstation Anda (Lab Read-Only Tanpa Risiko)

### Tujuan
Periksa CPU, memori, perangkat penyimpanan, dan kernel sistem operasi komputer Anda tanpa mengubah atau mempertaruhkan file sistem apa pun.

### Petunjuk Langkah demi Langkah
Buka terminal dan jalankan perintah pemeriksaan berikut:

```bash
# 1. View operating system release and kernel version
uname -a
cat /etc/os-release

# 2. Inspect CPU architecture and cores
lscpu | grep -E "Model name|CPU\(s\):|Thread|MHz"

# 3. Inspect available RAM and swap memory
free -h

# 4. View storage drives and partitions
lsblk
df -hT
```


### Verifikasi & Bukti
- Bisakah Anda mengidentifikasi jumlah inti CPU Anda?
- Berapa persentase partisi root Anda (`/`) yang saat ini digunakan?
- Jika `free -h` menunjukkan `Swap: 0B` atau nilai bukan nol, apa yang ditunjukkannya?

---

## Level 2: Taman Bermain Sistem File

### Tujuan
Buat struktur direktori sandbox yang aman, latih navigasi jalur relatif dan absolut, salin file, periksa log, dan bersihkan dengan aman.

### Petunjuk Langkah demi Langkah

```bash
# 1. Create a dedicated sandbox folder inside your home directory
mkdir -p ~/sea-sandbox/tier1/subfolder
cd ~/sea-sandbox

# 2. Create plain-text files with content
echo "System Engineering Academy Sandbox" > project.txt
echo "Debug line 1: system normal" >> project.txt
echo "Debug line 2: simulated error" >> project.txt

# 3. Practice copying and moving
cp project.txt tier1/project.bak
mv tier1/project.bak tier1/subfolder/archived.txt

# 4. Search and inspect
grep "error" project.txt
cat tier1/subfolder/archived.txt

# 5. Verify the tree structure
ls -R ~/sea-sandbox
```


### Verifikasi & Pembersihan

```bash
# Remove the sandbox safely
rm -rf ~/sea-sandbox
```


---

## Level 3: Izin & Simulasi Multi-Pengguna

### Tujuan
Pahami cara izin Linux mengisolasi pengguna, menguji kesalahan penolakan izin, dan menggunakan `chmod` dan `chown`.

### Petunjuk Langkah demi Langkah

```bash
# 1. Create a directory to test
mkdir -p /tmp/permission-lab
cd /tmp/permission-lab

# 2. Create a confidential file
echo "Top secret company data" > secret.txt

# 3. View default permissions
ls -l secret.txt
# Notice: -rw-r--r-- (readable by everyone on the machine)

# 4. Restrict to owner-only read/write (octal 600)
chmod 600 secret.txt
ls -l secret.txt
# Output: -rw------- 1 user user ... secret.txt

# 5. Make a script executable
echo '#!/bin/bash' > test.sh
echo 'echo "Permission Lab Successful"' >> test.sh
chmod 755 test.sh
./test.sh
```


### Periksa Diri
Coba baca `secret.txt` sebagai pengguna lain (atau simulasikan dengan `sudo -u nobody cat secret.txt`). Perhatikan kesalahan `Permission denied`.

---

## Level 4: Menulis Skrip Otomatisasi Pertama Anda

### Tujuan
Tulis skrip Bash yang dapat digunakan kembali yang mengotomatiskan pemantauan kesehatan sistem dengan kondisional, kode keluar, dan pemformatan keluaran.

### Petunjuk Langkah demi Langkah
Buat `~/system-audit.sh` dengan `nano`:

```bash
#!/usr/bin/env bash
# System Health Diagnostic Script
set -euo pipefail

echo "========================================"
echo " SYSTEM HEALTH CHECK: $(date)"
echo " Host: $(hostname) | Kernel: $(uname -r)"
echo "========================================"

# Check root disk usage
DISK_USAGE=$(df / | awk 'NR==2 {print $5}' | tr -d '%')
echo -n "Checking root disk space: ${DISK_USAGE}% used... "
if [ "${DISK_USAGE}" -gt 90 ]; then
    echo "[CRITICAL - OVER 90%]"
else
    echo "[OK]"
fi

# Check available memory
AVAIL_RAM=$(free -m | awk 'NR==2 {print $7}')
echo "Available Memory: ${AVAIL_RAM} MB"

# Check if SSH daemon is active
if systemctl is-active --quiet ssh || systemctl is-active --quiet sshd; then
    echo "SSH Service: [RUNNING]"
else
    echo "SSH Service: [STOPPED / NOT FOUND]"
fi
echo "========================================"
```


Jadikan itu dapat dieksekusi dan jalankan:

```bash
chmod +x ~/system-audit.sh
~/system-audit.sh
```


---

## Level 5: Virtualisasi Mesin Tunggal (VM Linux Pertama)

### Tujuan
Instal hypervisor virtualisasi (VirtualBox, KVM/QEMU, atau Proxmox VE) dan instal mesin virtual Debian 12 yang bersih dan minimal tanpa desktop grafis.

### Tonggak Penting
1. Unduh ISO resmi Debian 12 netinst (`debian-12.x.x-amd64-netinst.iso`).
2. Alokasikan sumber daya VM:
   - 1vCPU
   -RAM 1024MB (1GB).
   - Disk 10 GB
3. Selama instalasi:
   - Nama host: `lab-node01`
   - Hapus centang "Lingkungan desktop Debian" dan "GNOME".
   - Centang hanya "server SSH" dan "utilitas sistem standar".
4. Selesaikan instalasi dan boot ke prompt login.

---

## Level 6: Jaringan Host-ke-VM & Otentikasi Kunci SSH

### Tujuan
Bangun komunikasi jaringan antara komputer fisik Anda (host) dan mesin virtual Anda (tamu) melalui otentikasi kunci SSH.

### Petunjuk Langkah demi Langkah
1. Konfigurasikan adaptor jaringan khusus host atau yang dijembatani pada VM.
2. Masuk ke konsol VM dan periksa IP yang ditetapkan:
   ``` pesta
   ip a
   ```
3. Hasilkan keypair SSH Ed25519 di host fisik Anda (jika belum ada):
   ``` pesta
   ssh-keygen -t ed25519 -C "admin@academy"
   ```
4. Salin kunci publik ke VM:
   ``` pesta
   ssh-copy-id pengguna@<VM-IP-ADDRESS>
   ```
5. Masuk dari terminal host tanpa kata sandi:
   ``` pesta
   ssh pengguna@<VM-IP-ADDRESS>
   ```

---

## Level 7: Menerapkan Layanan Produksi Pertama Anda (Nginx)

### Tujuan
Instal, konfigurasikan, uji, dan verifikasi server web Nginx di mesin virtual Anda.

### Petunjuk Langkah demi Langkah

```bash
# 1. Inside the VM, install Nginx
sudo apt update && sudo apt install -y nginx

# 2. Create a custom production landing page
sudo tee /var/www/html/index.html << 'EOF'
<!DOCTYPE html>
<html>
<head><title>SEA Lab Node 01</title></head>
<body style="background:#0B0D10; color:#E6EAF0; font-family:sans-serif; text-align:center; padding-top:50px;">
    <h1>Systems Engineering Academy</h1>
    <p>Level 7 Web Server Operational</p>
</body>
</html>
EOF

# 3. Verify listening socket
ss -tulpn | grep :80

# 4. Test HTTP response locally
curl -I http://localhost
```

Buka browser di mesin fisik Anda dan navigasikan ke `http://<VM-IP-ADDRESS>`. Anda akan melihat halaman gelap Obsidian.

---

## Level 8: Menghubungkan Dua Mesin Virtual (Klien & Server)

### Tujuan
Buat simulasi jaringan dua node: `vm-server` dan `vm-client`. Rutekan lalu lintas di antara keduanya dan filter akses menggunakan `nftables`.

```mermaid
flowchart LR
    C["vm-client<br/>10.0.1.100/24"] <-->|Isolated Virtual Switch (vmbr1 / Host-Only)| S["vm-server<br/>10.0.1.10/24<br/>Nginx (:80) + SSH (:22)"]

    style C fill:#171C24,stroke:#6366F1,stroke-width:2px,color:#E6EAF0
    style S fill:#171C24,stroke:#10B981,stroke-width:2px,color:#E6EAF0
```


### Langkah-langkah:
1. Kloning VM Anda untuk membuat `vm-client`.
2. Konfigurasikan IP statis pada kedua node di subnet `10.0.1.0/24`.
3. Ping dari `vm-client` ke `vm-server`:
   ``` pesta
   ping -c 3 10.0.1.10
   ```
4. Pada `vm-server`, blokir permintaan ping dengan `nftables`:
   ``` pesta
   sudo nft tambahkan tabel filter inet
   sudo nft tambahkan rantai input filter inet { ketik prioritas input kait filter 0 \; kebijakan menerima \; }
   sudo nft tambahkan aturan filter inet masukan protokol ip icmp drop
   ```
5. Jalankan kembali ping dari `vm-client`. Konfirmasikan paket dihapus, sementara `curl http://10.0.1.10` terus bekerja.

---

## Level 9: Tumpukan Tiga Tingkat Mini (DNS, Web, dan Basis Data)

### Tujuan
Terapkan arsitektur layanan multitingkat di seluruh node virtual Anda:
1. **Tingkat 1 (Resolusi Nama)**: DNS Resmi (`bind9`) menyelesaikan `app.internal`.
2. **Tingkat 2 (Server Aplikasi)**: Server web Nginx melakukan proksi ke PHP-FPM.
3. **Tingkat 3 (Database)**: Server database MariaDB hanya menerima koneksi terautentikasi dari subnet server web.

### Verifikasi:

```bash
# Query the DNS server
dig @10.0.1.10 app.internal +short

# Verify database connection from application node
mariadb -h 10.0.1.20 -u appuser -p -e "SHOW DATABASES;"
```


---

## Level 10: Jaringan Perusahaan Penuh (Capstone LKS 2026)

### Tujuan
Lulus ke **LKS 2026 Test Project Architecture** lengkap yang dihosting di Proxmox VE.

```mermaid
graph TD
    Host["Proxmox Host<br/>vmbr0: 192.168.100.22/24<br/>(Physical Uplink enp1s0)"]
    FW["Gateway Firewall (fw)<br/>WAN: 200.200.200.254 (vmbr2)<br/>INT: 10.0.1.254 (vmbr3)<br/>DMZ: 10.0.2.254 (vmbr4)<br/>MGMT: 172.20.0.12 (vmbr1)"]

    subgraph InternalLAN["vmbr3 (NET-INT: 10.0.1.0/24)"]
        Mail["int-mail<br/>10.0.1.10<br/>LDAP, BIND9, Postfix/Dovecot"]
    end

    subgraph DMZ["vmbr4 (NET-DMZ: 10.0.2.0/24)"]
        LB["web-lb (10.0.2.10)"]
        W1["web-01 (10.0.2.11)"]
        W2["web-02 (10.0.2.12)"]
    end

    subgraph SimulatedWAN["vmbr2 (NET-WAN: 200.200.200.0/24)"]
        Client["client<br/>200.200.200.100<br/>WireGuard Peer"]
    end

    Host --- FW
    FW --- InternalLAN
    FW --- DMZ
    FW --- SimulatedWAN

    style Host fill:#171C24,stroke:#A1AAB8,stroke-width:1px,color:#E6EAF0
    style FW fill:#11151B,stroke:#EF4444,stroke-width:2px,color:#E6EAF0
    style InternalLAN fill:#171C24,stroke:#6366F1,stroke-width:1px,color:#E6EAF0
    style DMZ fill:#171C24,stroke:#10B981,stroke-width:1px,color:#E6EAF0
    style SimulatedWAN fill:#171C24,stroke:#F59E0B,stroke-width:1px,color:#E6EAF0
```


### Arsitektur Jembatan Proxmox
- `vmbr0`: Uplink host fisik `enp1s0` (`192.168.100.22/24`, Gateway `192.168.100.1`).
- `vmbr1` (`INT-MGMT`): Host `172.20.0.1/24`, antarmuka manajemen out-of-band VM (`172.20.0.0/24`).
- `vmbr2` (`NET-WAN`): Host `200.200.200.1/24`, simulasi WAN publik eksternal (`200.200.200.0/24`).
- `vmbr3` (`NET-INT`): LAN perusahaan terisolasi internal (`10.0.1.0/24`, tanpa IP host).
- `vmbr4` (`NET-DMZ`): web farm zona demiliterisasi (`10.0.2.0/24`, tanpa IP host).

### Langkah Anda Selanjutnya
Anda sekarang siap untuk memulai implementasi produksi secara lengkap. Masuk ke **[LKS 2026 Linear Engineering Pathway](../lks-2026/index.md)** dan mulai dengan **[Milestone M00: Base Host Preparation](../lks-2026/milestones/m00-proxmox-virtual-infra.md)**.
