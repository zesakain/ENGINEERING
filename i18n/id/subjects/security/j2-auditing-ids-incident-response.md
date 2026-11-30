---
i18n:
  source: subjects/security/j2-auditing-ids-incident-response.md
  source_hash: 1eac6e7db789
  status: translated
---

# J2: Audit Linux (Auditd), Deteksi Intrusi (Suricata), dan Respons Insiden

**Domain:** J — Rekayasa Keamanan, Pengerasan & Operasi Defensif  
**Status:** Complete  
**Prasyarat:** Pengerasan sistem (`j1`), analisis paket & firewall (`e1`, `e2`), analisis log (`g1`).

---

## 1. Tantangan Rekayasa: Audit Kernel Anti-Manipulasi dan Deteksi Ancaman

Kontrol keamanan preventif (firewall, SSH yang diperkeras, dan pengguna non-root) mengurangi probabilitas kompromi, tetapi tidak ada sistem yang benar-benar kebal. Celah zero-day pada software, kredensial yang bocor, atau ancaman orang dalam (insider threats) dapat menembus pertahanan perimeter. Ketika intrusi terjadi, administrator tidak boleh hanya mengandalkan log aplikasi standar, karena penyerang yang berhasil mendapatkan hak root dapat dengan mudah mengedit atau menghapus `/var/log/syslog` untuk menutupi jejak mereka.

Untuk mempertahankan visibilitas dan akuntabilitas forensik, infrastruktur enterprise menuntut **telemetri kernel anti-manipulasi (tamper-evident) dan deteksi ancaman jaringan secara real-time**:
1. **Subsistem Audit Linux (`auditd`):** Kerangka kerja pencatatan tingkat kernel (kernel-space) yang terhubung langsung ke hook system call. Auditd mencatat parameter system call secara tepat, identitas pengguna (termasuk UID asli `auid` yang bertahan meskipun pengguna menjalankan `sudo`), path biner yang dieksekusi, dan modifikasi file langsung dari ring 0 sebelum userspace dapat memanipulasinya.
2. **Deteksi & Pencegahan Intrusi Jaringan (IDS/IPS - Suricata):** Deep Packet Inspection (DPI) yang menganalisis lalu lintas jaringan mentah secara real-time terhadap kumpulan aturan tanda tangan Emerging Threats (ET).
3. **Respons Insiden Terstruktur:** Triage cepat, pemutusan socket koneksi aktif, dan preservasi memori volatile forensik.

Misi operasional kita dalam modul ini:
- Men-deploy dan mengonfigurasi `auditd` dengan kumpulan aturan yang mematuhi standar CIS pada Debian 12 di `10.0.1.10`.
- Membangun aturan audit immutable untuk melacak perubahan file di `/etc/`, eksekusi biner yang tidak sah, dan eskalasi hak istimewa (`/etc/audit/rules.d/audit.rules`).
- Menginstal dan mengonfigurasi **Suricata IDS** untuk memantau lalu lintas jaringan internal pada antarmuka `eth0`.
- Menghasilkan dan mendeteksi tanda tangan eksploitasi jaringan aktif (pemindaian port, user agent berbahaya).
- Menyuntikkan pelanggaran keamanan, melacak tindakan penyerang melalui `ausearch` dan `aureport`, serta mengeksekusi prosedur penahanan (containment).

---

## 2. Langkah 1: Menginstal Paket Auditd dan Suricata Diagnostik

Masuk ke server monitor keamanan `10.0.1.10` dan instal tumpukan perangkat lunak deteksi intrusi:

```bash
sudo apt-get update && sudo apt-get install -y auditd audispd-plugins suricata suricata-update jq
```

### Memahami paket-paket yang diinstal

- `auditd`: Daemon audit userspace yang mengumpulkan rekaman audit kernel yang dihasilkan oleh subsistem audit kernel.
- `audispd-plugins`: Plugin dispatcher audit yang menyediakan penerusan log dan peringatan real-time (syslog/kolektor jarak jauh).
- `suricata`: Engine Deteksi Ancaman Jaringan multi-threaded berkinerja tinggi yang mendukung IDS, IPS, dan Network Security Monitoring (NSM).
- `suricata-update`: Alat resmi untuk mengunduh, memperbarui, dan mengelola ruleset signature Suricata.

Verifikasi bahwa subsistem audit aktif di kernel yang sedang berjalan:

```bash
sudo auditctl -s
```

Output yang diharapkan:
```
enabled 1
failure 1
pid ...
rate_limit 0
backlog_limit 8192
lost 0
backlog 0
```
Status `enabled 1` mengonfirmasi bahwa subsistem audit kernel secara aktif mencegat system call.

---

## 3. Langkah 2: Menulis Aturan Audit Immutable (/etc/audit/rules.d/audit.rules)

Aturan auditd dideklarasikan di dalam direktori `/etc/audit/rules.d/` dan dikompilasi menggunakan `augenrules`.

Buka file `/etc/audit/rules.d/audit.rules`:

```bash
sudo nano /etc/audit/rules.d/audit.rules
```

Masukkan konfigurasi tepat berikut ke dalam file:

```conf
# /etc/audit/rules.d/audit.rules - Enterprise CIS Kernel Audit Rules

# ------------------------------------------------------------------------------
# BUFFER AND FAILURE POLICIES
# ------------------------------------------------------------------------------
# Delete all existing rules before loading
-D

# Set buffer size to prevent message loss during burst activity
-b 8192

# Failure mode: 1 = print warning to dmesg, 2 = kernel panic on audit loss
-f 1

# ------------------------------------------------------------------------------
# CRITICAL FILE AND IDENTITY MONITORING
# ------------------------------------------------------------------------------
# Watch modifications to user identity and authentication databases
-w /etc/passwd -p wa -k identity
-w /etc/shadow -p wa -k identity
-w /etc/group -p wa -k identity
-w /etc/gshadow -p wa -k identity
-w /etc/security/opasswd -p wa -k identity

# Watch sudoers and administrative access rules
-w /etc/sudoers -p wa -k sudo_actions
-w /etc/sudoers.d/ -p wa -k sudo_actions

# Watch system network configuration files
-w /etc/network/ -p wa -k network_mod
-w /etc/netplan/ -p wa -k network_mod
-w /etc/resolv.conf -p wa -k network_mod

# ------------------------------------------------------------------------------
# SYSTEM CALL MONITORING (64-BIT LINUX ABI)
# ------------------------------------------------------------------------------
# Monitor unauthorized file deletion and attribute tampering
-a always,exit -F arch=b64 -S unlink,unlinkat,rename,renameat -F auid>=1000 -F auid!=unset -k file_deletion
-a always,exit -F arch=b64 -S chmod,fchmod,fchmodat -F auid>=1000 -F auid!=unset -k perm_mod
-a always,exit -F arch=b64 -S chown,fchown,lchown,fchownat -F auid>=1000 -F auid!=unset -k owner_mod

# Monitor unauthorized access attempts (Permission Denied events)
-a always,exit -F arch=b64 -S open,openat,open_by_handle_at -F exit=-EACCES -F auid>=1000 -F auid!=unset -k file_access
-a always,exit -F arch=b64 -S open,openat,open_by_handle_at -F exit=-EPERM -F auid>=1000 -F auid!=unset -k file_access

# ------------------------------------------------------------------------------
# IMMUTABILITY LOCK (MUST BE LAST)
# ------------------------------------------------------------------------------
# Make the audit configuration immutable until reboot
-e 2
```

### Memahami konfigurasi yang baru saja dibuat baris demi baris

- `-w /etc/passwd -p wa -k identity`:
  - `-w /etc/passwd`: Memasang pengawasan (watch) filesystem pada file `/etc/passwd`.
  - `-p wa`: Terpicu pada system call penulisan (`w`) atau perubahan atribut (`a`).
  - `-k identity`: Menandai event audit yang dihasilkan dengan kunci filter `identity`, memungkinkan pencarian instan via `ausearch -k identity`.
- `-a always,exit -F arch=b64 -S ...`:
  - `-a always,exit`: Menambahkan aturan ke daftar keluar system call. Rekaman audit dipancarkan setiap kali system call selesai dieksekusi.
  - `-F arch=b64`: Mencocokkan nomor system call x86_64 64-bit.
  - `-S unlink,unlinkat,rename,renameat`: Melacak penghapusan dan penggantian nama file.
  - `-F auid>=1000 -F auid!=unset`: Memfilter berdasarkan Audit User ID (`auid`). `auid` mencatat pengguna login asli yang memulai sesi, bahkan jika mereka menjalankan `sudo su -` untuk menjadi root! Ini mencegah log dibanjiri oleh proses background daemon.
  - `-F exit=-EACCES`: Memfilter system call yang gagal di mana kernel mengembalikan Permission Denied (`-EACCES` atau `-EPERM`), mencatat aktivitas pengintaian tanpa izin.
- `-e 2`: **Kunci Keamanan Krusial:** Menjadikan konfigurasi audit bersifat **immutable (tidak dapat diubah)**. Setelah `-e 2` dimuat ke dalam kernel, SIAPA PUN—bahkan root sekalipun—tidak dapat mengubah, menghapus, atau menonaktifkan aturan audit tanpa me-reboot server secara fisik!

Kompilasi dan muat aturan:

```bash
sudo augenrules --load
```

Verifikasi aturan audit kernel yang aktif:

```bash
sudo auditctl -l
```

---

## 4. Langkah 3: Mengonfigurasi Deteksi Intrusi Jaringan Suricata (/etc/suricata/suricata.yaml)

Suricata menangkap paket jaringan langsung dari antarmuka jaringan menggunakan AF_PACKET dan mengevaluasinya terhadap signature ancaman.

Buka file `/etc/suricata/suricata.yaml`:

```bash
sudo nano /etc/suricata/suricata.yaml
```

Pastikan antarmuka jaringan dan definisi subnet internal cocok dengan lingkungan kita:

```yaml
%YAML 1.1
---
vars:
  address-groups:
    HOME_NET: "[10.0.1.0/24,10.0.2.0/24,127.0.0.0/8]"
    EXTERNAL_NET: "!$HOME_NET"
    HTTP_SERVERS: "$HOME_NET"
    SQL_SERVERS: "$HOME_NET"

af-packet:
  - interface: eth0
    cluster-id: 99
    cluster-type: cluster_flow
    defrag: yes
    use-mmap: yes
    tpacket-v3: yes

default-log-dir: /var/log/suricata

outputs:
  - eve-log:
      enabled: yes
      filetype: regular
      filename: eve.json
      types:
        - alert:
            payload: yes
            metadata: yes
        - http:
            extended: yes
        - dns:
            query: yes
        - tls:
            extended: yes
```

### Memahami konfigurasi yang baru saja dibuat baris demi baris

- `HOME_NET`: Mendefinisikan subnet internal tepercaya (`10.0.1.0/24`, `10.0.2.0/24`). Suricata menggunakan variabel ini untuk membedakan antara serangan inbound dan eksfiltrasi outbound.
- `af-packet`: Engine penangkapan paket kernel Linux berkecepatan tinggi.
  - `tpacket-v3: yes`: Menggunakan buffer cincin (ring buffers) zero-copy kernel, memungkinkan Suricata memeriksa lalu lintas gigabit tanpa menjatuhkan paket.
- `eve-log`: Mengeluarkan file log event JSON terpadu (`/var/log/suricata/eve.json`), sempurna untuk penyerapan SIEM dan analisis baris perintah via `jq`.

Tambahkan aturan deteksi uji coba kustom di `/etc/suricata/rules/local.rules`:

```bash
sudo mkdir -p /etc/suricata/rules
sudo tee /etc/suricata/rules/local.rules << 'EOF' > /dev/null
# Detect malicious administrative reconnaissance scan
alert http any any -> $HOME_NET 80 (msg:"SECURITY ALERT: Potential Web Vulnerability Scanner Detected"; flow:to_server,established; content:"Nikto"; http_user_agent; classtype:web-application-attack; sid:1000001; rev:1;)
alert tcp any any -> $HOME_NET 22 (msg:"SECURITY ALERT: High-Rate SSH Connection Attempt"; flags:S; threshold:type both, track by_src, count 5, seconds 10; classtype:attempted-recon; sid:1000002; rev:1;)
EOF
```

Restart Suricata:

```bash
sudo systemctl restart suricata
sudo systemctl is-active suricata
```

---

## 5. Langkah 4: Simulasikan Serangan dan Kueri Telemetri Audit Kernel

Simulasikan penyerang yang mencoba memodifikasi `/etc/passwd` dan menghapus bukti di log:

```bash
sudo touch /etc/passwd
rm -f /tmp/secret_evidence.txt || true
```

Kueri log audit untuk event yang ditandai dengan kunci `-k identity`:

```bash
sudo ausearch -k identity --interpret
```

Output yang diharapkan:
```
type=PROCTITLE msg=audit(11/30/2026 10:20:01.123:456) : proctitle="touch" "/etc/passwd"
type=PATH msg=audit(...): item=0 name="/etc/passwd" inode=131075 dev=08:01 mode=0100644 ouid=0 ogid=0
type=CWD msg=audit(...): cwd="/home/lux"
type=SYSCALL msg=audit(...): arch=x86_64 syscall=openat success=yes exit=3 a0=0xffffff9c a1=0x7ffe1234 ...
  comm="touch" exe="/usr/bin/touch" subj=unconfined ses=1
  auid=1000 uid=0 gid=0 euid=0 egid=0
```

### Analisis telemetri forensik:
- `comm="touch"` dan `exe="/usr/bin/touch"`: Biner executable pasti yang digunakan.
- `auid=1000`: **Bukti Tak Terbantahkan (The Smoking Gun):** Meskipun `uid=0` (root), `auid=1000` membuktikan bahwa pengguna `lux` yang mengeksekusi tindakan tersebut!
- `name="/etc/passwd"`: File target yang disentuh secara tepat.

Hasilkan laporan ringkasan audit untuk kegagalan sistem:

```bash
sudo aureport --failed --summary
```

---

## 6. Langkah 5: Simulasikan Serangan Jaringan dan Kueri Peringatan Suricata

Dari node klien `10.0.2.11` (atau antarmuka loopback lokal), simulasikan permintaan pemindai berbahaya:

```bash
curl -H "User-Agent: Mozilla/5.0 Nikto/2.1.6" http://10.0.1.10:80/ || true
```

Pada server keamanan `10.0.1.10`, periksa log peringatan JSON secara real-time:

```bash
tail -n 1 /var/log/suricata/eve.json | jq .
```

Output yang diharapkan:
```json
{
  "timestamp": "2026-11-30T10:22:00.123456+0700",
  "flow_id": 14210998877,
  "event_type": "alert",
  "src_ip": "10.0.2.11",
  "src_port": 54321,
  "dest_ip": "10.0.1.10",
  "dest_port": 80,
  "proto": "TCP",
  "alert": {
    "action": "allowed",
    "gid": 1,
    "signature_id": 1000001,
    "rev": 1,
    "signature": "SECURITY ALERT: Potential Web Vulnerability Scanner Detected",
    "category": "web-application-attack",
    "severity": 1
  },
  "http": {
    "hostname": "10.0.1.10",
    "http_user_agent": "Mozilla/5.0 Nikto/2.1.6",
    "http_method": "GET"
  }
}
```
Suricata berhasil menangkap signature serangan secara real-time, mendeteksi flow, IP asal, dan payload HTTP!

---

## 7. Langkah 6: Break It, Diagnose It, Fix It (Rekayasa Kegagalan)

---

### Skenario Kegagalan 1: Buffer Backlog Audit Meluap dan Menjatuhkan Event Kritis

**Kesalahan yang Disuntikkan:**  
Proses build yang sangat agresif membuat ribuan file sementara per detik, meluapkan buffer backlog audit default (`-b 64`):

```bash
sudo auditctl -b 64
for i in {1..500}; do touch /tmp/f_$i && rm -f /tmp/f_$i; done
```

**Gejala yang Teramati:**  
Dmesg melaporkan adanya event audit yang hilang:

```bash
dmesg | grep -i "audit: backlog limit exceeded"
```

Output:
```
audit: backlog limit exceeded
audit: backlog-wait-time limit exceeded, audit_backlog_limit=64
audit: lost=120
```

**Prosedur Diagnostik:**  
1. Jalankan `auditctl -s` untuk memeriksa penghitung `lost`:
   ```bash
   sudo auditctl -s
   ```
   Output: `lost 120, backlog 64`.

**Solusi:**  
Tingkatkan buffer backlog menjadi minimal 8192 di `/etc/audit/rules.d/audit.rules` dan muat ulang aturan:

```bash
sudo auditctl -b 8192
sudo auditctl -s
```
Output: `backlog_limit 8192, lost 0`.

---

### Skenario Kegagalan 2: Suricata Gagal Berjalan (Mode Promiscuous Antarmuka / Izin Drop)

**Kesalahan yang Disuntikkan:**  
Seorang administrator menentukan nama antarmuka jaringan yang tidak ada di `/etc/suricata/suricata.yaml` (misalnya `eth99`):

```bash
sudo sed -i 's/interface: eth0/interface: eth99/' /etc/suricata/suricata.yaml
sudo systemctl restart suricata
```

**Gejala yang Teramati:**  
Suricata gagal:

```bash
systemctl status suricata
```

Output: `Active: failed (Result: exit-code)`.

**Prosedur Diagnostik:**  
1. Periksa file log Suricata:
   ```bash
   sudo tail -n 20 /var/log/suricata/suricata.log
   ```
   Output: `SC_ERR_AF_PACKET: failed to find interface eth99: No such device`.

**Solusi:**  
Pulihkan antarmuka jaringan yang valid `eth0`:

```bash
sudo sed -i 's/interface: eth99/interface: eth0/' /etc/suricata/suricata.yaml
sudo systemctl restart suricata
sudo systemctl is-active suricata
```
Output: `active`.

---

## 8. Langkah 7: Tantangan Penguasaan Praktis & Kriteria Penerimaan

Tulis skrip mitigasi ancaman keamanan otomatis `/usr/local/bin/threat-mitigator.sh`:

1. **Persyaratan:**
   - Mem-parsing file `/var/log/suricata/eve.json` untuk peringatan dalam 15 menit terakhir dengan `severity: 1`.
   - Mengekstrak alamat IP sumber pelanggar yang unik.
   - Untuk setiap IP penyerang, masukkan aturan drop sementara ke dalam nftables: `nft add element inet filter blacklist { <IP> }`.
   - Mencatat semua pemblokiran otomatis ke `/var/log/threat-mitigator.log`.
   - Keluar dengan kode `0`.

### Implementasi Skrip

```bash
sudo nano /usr/local/bin/threat-mitigator.sh
```

Masukkan skrip berikut ke dalam file:

```bash
#!/usr/bin/env bash
set -euo pipefail

LOG_FILE="/var/log/threat-mitigator.log"
EVE_JSON="/var/log/suricata/eve.json"

echo "[$(date)] Starting threat mitigation scan..." | tee -a "$LOG_FILE"

if [ ! -f "$EVE_JSON" ]; then
    echo "Suricata eve.json not found." | tee -a "$LOG_FILE"
    exit 0
fi

# Ensure nftables blacklist set exists
nft add table inet filter 2>/dev/null || true
nft add set inet filter blacklist '{ type ipv4_addr; flags timeout; }' 2>/dev/null || true

# Extract severity 1 attacker IPs
ATTACKERS=$(jq -r 'select(.event_type=="alert" and .alert.severity==1) | .src_ip' "$EVE_JSON" 2>/dev/null | sort -u || true)

BLOCKED_COUNT=0
for ip in $ATTACKERS; do
    # Skip loopback and internal gateway
    if [ "$ip" == "127.0.0.1" ] || [ "$ip" == "10.0.1.254" ]; then
        continue
    fi
    echo "[ALERT] Blocking malicious IP: $ip for 3600 seconds" | tee -a "$LOG_FILE"
    nft add element inet filter blacklist "{ $ip timeout 3600s }" 2>/dev/null || true
    BLOCKED_COUNT=$((BLOCKED_COUNT + 1))
done

echo "[$(date)] Mitigation scan completed. Blocked IPs: $BLOCKED_COUNT" | tee -a "$LOG_FILE"
exit 0
```

Buat skrip dapat dieksekusi:

```bash
sudo chmod 750 /usr/local/bin/threat-mitigator.sh
```

Jalankan dan uji skrip:

```bash
sudo /usr/local/bin/threat-mitigator.sh && echo "Exit code: $?"
cat /var/log/threat-mitigator.log
```

Output yang diharapkan:
```
Mitigation scan completed. Blocked IPs: ...
Exit code: 0
```
Audit sistem tingkat kernel, deteksi intrusi jaringan, dan otomasi respons insiden telah dibangun dan terverifikasi secara menyeluruh.
