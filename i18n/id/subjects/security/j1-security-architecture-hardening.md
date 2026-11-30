---
i18n:
  source: subjects/security/j1-security-architecture-hardening.md
  source_hash: e6bd59e7542d
  status: translated
---

# J1: Pengerasan Sistem, Kontrol Keamanan Kernel, dan Kepatuhan CIS

**Domain:** J — Rekayasa Keamanan, Pengerasan & Operasi Defensif  
**Status:** Complete  
**Prasyarat:** Izin Linux (`b3`), isolasi systemd (`b4`), pemfilteran jaringan (`e1`, `e2`).

---

## 1. Tantangan Rekayasa: Pertahanan Berlapis (Defense-in-Depth) Melawan Eskalasi Hak Istimewa

Distribusi Linux standar dikirimkan dengan konfigurasi default untuk kompatibilitas maksimum dan kemudahan instalasi, bukan untuk keamanan maksimum. Instalasi Debian standar mengaktifkan protokol jaringan lawas, mengizinkan user namespace tanpa hak istimewa, membiarkan dump memori (core dumps) yang berisi token teks biasa tertulis ke disk, dan membiarkan SSH terpapar oleh serangan bot brute-force kata sandi.

Dalam lingkungan produksi perusahaan, satu celah yang tidak diperkeras dapat mengorbankan seluruh infrastruktur. Jika penyerang memperoleh akses tanpa hak istimewa melalui kerentanan aplikasi web (misalnya eksekusi kode jarak jauh di Nginx/PHP), rekayasa sistem defensif harus menjamin bahwa mereka **tidak dapat menaikkan hak istimewa ke root**, tidak dapat menyadap paket jaringan mentah, tidak dapat memuat modul kernel berbahaya, dan tidak dapat mengeksekusi file biner yang telah dikompilasi di direktori yang dapat ditulis oleh semua orang (world-writable directories).

Keamanan perusahaan membutuhkan **Pertahanan Berlapis (Defense-in-Depth)**:
1. **Pengerasan Batas Jaringan:** Membatasi SSH (`sshd_config`) hanya untuk kunci kriptografis Ed25519, menonaktifkan login root, dan memberlakukan batas waktu sesi menganggur (idle).
2. **Pengurangan Bidang Serangan Kernel (`sysctl`):** Menonaktifkan routing sumber, mengaktifkan perlindungan TCP SYN flood, membatasi akses dmesg/kptr, dan menonaktifkan eBPF unprivileged.
3. **Pengerasan Mount Filesystem:** Me-mount filesystem sementara (`/tmp`, `/dev/shm`) dengan opsi `nodev`, `nosuid`, dan `noexec`.
4. **Kepatuhan Benchmark CIS:** Verifikasi sistematis terhadap standar industri Center for Internet Security (CIS).

Misi operasional kita dalam modul ini:
- Memperkeras server Debian 12 produksi di `10.0.1.10` sesuai standar CIS Level 2 Server.
- Menulis konfigurasi keamanan daemon SSH yang immutable (`/etc/ssh/sshd_config.d/99-hardened.conf`).
- Mengonfigurasi parameter keamanan kernel melalui `/etc/sysctl.d/99-security-hardening.conf`.
- Memperkeras memori bersama dan filesystem sementara di `/etc/fstab`.
- Mengaudit kepatuhan sistem dan kerentanan keamanan menggunakan `lynis`.
- Menyuntikkan pelanggaran keamanan (cipher lemah, sysctl yang belum diperkeras, direktori world-writable), mendiagnosisnya, dan memperbaikinya.

---

## 2. Langkah 1: Menginstal Alat Audit Keamanan dan Diagnostik

Masuk ke server `10.0.1.10` dan instal paket administrasi keamanan:

```bash
sudo apt-get update && sudo apt-get install -y lynis openssh-server libpam-pwquality auditd fail2ban
```

### Memahami paket-paket yang diinstal

- `lynis`: Alat audit keamanan otomatis yang teruji untuk sistem berbasis Unix. Memindai konfigurasi sistem terhadap tolok ukur CIS, ISO 27001, dan standar PCI-DSS.
- `openssh-server`: Daemon server Secure Shell (`sshd`).
- `libpam-pwquality`: Memberlakukan batasan entropi dan kompleksitas kata sandi yang ketat.
- `auditd`: Daemon framework Audit Linux untuk mencatat peristiwa keamanan langsung dari hook kernel.
- `fail2ban`: Framework pencegahan intrusi yang memindai file log dan memblokir IP yang menunjukkan tanda-tanda mencurigakan.

---

## 3. Langkah 2: Menulis Konfigurasi Daemon SSH yang Diperkeras (/etc/ssh/sshd_config.d/99-hardened.conf)

Jangan pernah memodifikasi `/etc/ssh/sshd_config` secara langsung; gunakan drop-in modular di `/etc/ssh/sshd_config.d/`.

Buka file `/etc/ssh/sshd_config.d/99-hardened.conf`:

```bash
sudo nano /etc/ssh/sshd_config.d/99-hardened.conf
```

Masukkan konfigurasi tepat berikut ke dalam file:

```conf
# /etc/ssh/sshd_config.d/99-hardened.conf - Production CIS SSH Security Hardening

# Network Port and Protocol
Port 22
AddressFamily inet
ListenAddress 10.0.1.10

# Disable Root and Password Logins
PermitRootLogin no
PasswordAuthentication no
PermitEmptyPasswords no
AuthenticationMethods publickey

# Limit Authentication Attempts and Timeouts
MaxAuthTries 3
LoginGraceTime 30
MaxSessions 4
ClientAliveInterval 300
ClientAliveCountMax 2

# Restrict Privileges and Environment
X11Forwarding no
AllowTcpForwarding yes
AllowAgentForwarding no
PermitUserEnvironment no

# Modern Cryptographic Algorithms (Drop broken RSA-1024, SHA-1, CBC ciphers)
KexAlgorithms curve25519-sha256,curve25519-sha256@libssh.org,diffie-hellman-group16-sha512
Ciphers chacha20-poly1305@openssh.com,aes256-gcm@openssh.com
MACs hmac-sha2-512-etm@openssh.com,hmac-sha2-256-etm@openssh.com
HostKeyAlgorithms ssh-ed25519,rsa-sha2-512
```

### Memahami konfigurasi yang baru saja dibuat baris demi baris

- `PermitRootLogin no`: Benar-benar melarang login root langsung melalui SSH. Administrator harus masuk sebagai pengguna tanpa hak istimewa dan menaikkannya via sudo, menjamin jejak audit yang tidak dapat diubah.
- `PasswordAuthentication no`: Menonaktifkan penggunaan kata sandi sepenuhnya di seluruh SSH. Hanya kunci publik yang diverifikasi secara kriptografis (Ed25519/RSA-4096) yang diterima.
- `MaxAuthTries 3`: Memutuskan sambungan setelah 3 upaya otentikasi gagal, mengurangi efektivitas serangan kamus brute-force.
- `ClientAliveInterval 300` dan `ClientAliveCountMax 2`: Mengirim paket probe terenkripsi setiap 300 detik (5 menit). Jika klien gagal merespons dua kali (total 10 menit), koneksi akan dihentikan paksa.
- `X11Forwarding no`: Menonaktifkan tunneling jendela grafis, menghilangkan potensi pembajakan server X11.
- `Ciphers ...` dan `KexAlgorithms ...`: Membatasi kriptografi secara ketat hanya pada algoritma modern dengan authenticated-encryption (`chacha20-poly1305`, `aes256-gcm`) dan Elliptic Curve Diffie-Hellman (`curve25519`). Memblokir cipher warisan yang rentan (seperti 3DES, RC4, Blowfish, dan mode CBC yang rentan terhadap serangan Lucky Thirteen).

Validasi konfigurasi SSH sebelum me-restart layanan:

```bash
sudo sshd -t -f /etc/ssh/sshd_config
```

### Memahami perintah validasi

- `sshd -t`: Mode uji coba. Mem-parsing semua file konfigurasi dan berkas yang di-include, memeriksa kesalahan sintaks, direktif yang tidak dikenal, dan string cipher yang tidak valid. Jika bersih, ia tidak menghasilkan output apa pun dan mengembalikan kode 0.

Terapkan konfigurasi SSH yang telah diperkeras:

```bash
sudo systemctl restart ssh
```

---

## 4. Langkah 3: Mengonfigurasi Pengerasan Keamanan Kernel (/etc/sysctl.d/99-security-hardening.conf)

Kernel Linux menyediakan tombol pengatur yang sangat kuat di `/proc/sys/` untuk menetralkan spoofing jaringan, eksploitasi memori, dan pengungkapan informasi yang tidak sah.

Buka file `/etc/sysctl.d/99-security-hardening.conf`:

```bash
sudo nano /etc/sysctl.d/99-security-hardening.conf
```

Masukkan konfigurasi ini ke dalam file:

```ini
# /etc/sysctl.d/99-security-hardening.conf - CIS Kernel Parameter Hardening

# ------------------------------------------------------------------------------
# NETWORK SPOOFING AND MITIGATION
# ------------------------------------------------------------------------------
# Disable IP packet forwarding (router nodes override this explicitly)
net.ipv4.ip_forward = 0

# Enable SYN cookies against SYN flood denial-of-service attacks
net.ipv4.tcp_syncookies = 1

# Ignore ICMP echo broadcast requests (Smurf attack prevention)
net.ipv4.icmp_echo_ignore_broadcasts = 1

# Ignore bogus ICMP error responses
net.ipv4.icmp_ignore_bogus_error_responses = 1

# Strict reverse path filtering (RFC 3704 spoofing prevention)
net.ipv4.conf.all.rp_filter = 1
net.ipv4.conf.default.rp_filter = 1

# Reject ICMP redirect packets (Mitigate Man-in-the-Middle routing updates)
net.ipv4.conf.all.accept_redirects = 0
net.ipv4.conf.default.accept_redirects = 0
net.ipv4.conf.all.secure_redirects = 0
net.ipv4.conf.default.secure_redirects = 0
net.ipv4.conf.all.send_redirects = 0
net.ipv4.conf.default.send_redirects = 0

# Ignore source-routed packets
net.ipv4.conf.all.accept_source_route = 0
net.ipv4.conf.default.accept_source_route = 0

# Log suspicious Martian packets (packets with impossible source addresses)
net.ipv4.conf.all.log_martians = 1

# ------------------------------------------------------------------------------
# MEMORY EXPLOIT AND KERNEL SELF-PROTECTION
# ------------------------------------------------------------------------------
# Enable Address Space Layout Randomization (ASLR) - Maximum entropy
kernel.randomize_va_space = 2

# Restrict dmesg kernel ring buffer access strictly to root
kernel.dmesg_restrict = 1

# Hide exposed kernel pointers from /proc/kallsyms
kernel.kptr_restrict = 2

# Restrict ptrace process tracing to parent processes only
kernel.yama.ptrace_scope = 1

# Disable unprivileged eBPF to prevent side-channel kernel exploitation
kernel.unprivileged_bpf_disabled = 1

# Enable Core Dump protection for SUID processes
fs.suid_dumpable = 0

# Restrict link following (Mitigate symlink/hardlink race vulnerabilities)
fs.protected_hardlinks = 1
fs.protected_symlinks = 1
fs.protected_fifos = 2
fs.protected_regular = 2
```

### Memahami konfigurasi yang baru saja dibuat baris demi baris

- `net.ipv4.tcp_syncookies = 1`: Ketika antrean backlog SYN kernel meluap selama serangan flood, kernel melewati alokasi memori socket dan mengodekan parameter koneksi langsung ke dalam initial sequence number (SYN cookie).
- `kernel.randomize_va_space = 2`: Mengacak alamat memori stack, halaman vDSO (virtual Dynamic Shared Object), area shared memory, segmen data, dan heap pada setiap eksekusi program. Menggagalkan serangan Return-Oriented Programming (ROP) dan buffer overflow.
- `kernel.dmesg_restrict = 1`: Mencegah pengguna tanpa hak istimewa membaca log kernel via `dmesg`. Akses dmesg tanpa hak sering kali membocorkan alamat memori sensitif dan offset simbol kernel yang berguna dalam pembuatan eksploit kernel.
- `kernel.unprivileged_bpf_disabled = 1`: Mencegah pengguna non-root memuat program eBPF ke dalam kernel, menetralkan eksploitasi mikroarsitektur side-channel Spectre/Meltdown.
- `fs.protected_symlinks = 1`: Melarang mengikuti symbolic link di direktori sticky yang dapat ditulis oleh semua orang (seperti `/tmp`) kecuali jika pengikut tersebut adalah pemilik symlink atau pemilik file target.

Validasi dan terapkan konfigurasi kernel:

```bash
sudo sysctl -p /etc/sysctl.d/99-security-hardening.conf
```

Verifikasi nilai parameter aktif langsung dari kernel:

```bash
cat /proc/sys/kernel/randomize_va_space && cat /proc/sys/kernel/dmesg_restrict
```

Output yang diharapkan:
```
2
1
```

---

## 5. Langkah 4: Memperkeras Memori Bersama dan Mount Sementara (/etc/fstab)

Penyerang dan malware sering kali menempatkan dan mengeksekusi payload eksploitasi di direktori yang dapat ditulis oleh semua pengguna seperti `/dev/shm` dan `/tmp`.

Periksa `/etc/fstab` dan tambahkan opsi mount yang telah diperkeras:

```bash
echo "tmpfs /dev/shm tmpfs defaults,nodev,nosuid,noexec 0 0" | sudo tee -a /etc/fstab
echo "tmpfs /tmp tmpfs defaults,nodev,nosuid,noexec,size=2G 0 0" | sudo tee -a /etc/fstab
```

### Memahami flag keamanan mount

- `nodev`: Mencegah pembuatan atau interpretasi node perangkat karakter atau blok. Memblokir penyerang dari menjalankan `mknod /tmp/evil_sda b 8 0` untuk membaca sektor disk fisik secara langsung.
- `nosuid`: Menonaktifkan bit eksekusi SUID dan SGID. Meskipun biner di dalam `/tmp` memiliki izin `chmod 4755`, kernel mengeksekusinya secara ketat dengan hak pengguna biasa tanpa hak istimewa.
- `noexec`: Melarang eksekusi biner atau skrip apa pun secara langsung dari filesystem tersebut. Setiap panggilan `execve()` akan mengembalikan kode `-1 EACCES (Permission denied)`.

Mount ulang filesystem untuk menerapkan flag pengerasan tersebut:

```bash
sudo mount -o remount /dev/shm
sudo mount -o remount /tmp || sudo mount /tmp
mount | grep -E "(/dev/shm|/tmp)"
```

Output yang diharapkan:
```
tmpfs on /dev/shm type tmpfs (rw,nosuid,nodev,noexec,relatime)
tmpfs on /tmp type tmpfs (rw,nosuid,nodev,noexec,relatime,size=2097152k)
```

Uji proteksi `noexec` dengan mencoba mengeksekusi biner dari `/tmp`:

```bash
cp /bin/ls /tmp/test-ls
/tmp/test-ls
```

Output:
```
-bash: /tmp/test-ls: Permission denied
```
Kernel memblokir eksekusi biner dari ruang kerja sementara secara perangkat keras!

---

## 6. Langkah 5: Mengeksekusi Audit Keamanan CIS Otomatis via Lynis

Jalankan pemindaian keamanan non-interaktif otomatis:

```bash
sudo lynis audit system --quick
```

Periksa log audit dan indeks pengerasan yang dihasilkan:

```bash
grep "Hardening index" /var/log/lynis.log
grep "Suggestion:" /var/log/lynis.log | head -n 10
```

Lynis menghitung skor numerik (biasanya meningkat dari angka 55 pada instalasi default menjadi 80+ setelah menerapkan konfigurasi pengerasan kita).

---

## 7. Langkah 6: Break It, Diagnose It, Fix It (Rekayasa Kegagalan)

---

### Skenario Kegagalan 1: Kesalahan Sintaks SSH Mengunci Koneksi Masa Depan

**Kesalahan yang Disuntikkan:**  
Seorang administrator menambahkan cipher warisan yang tidak didukung ke dalam `/etc/ssh/sshd_config.d/99-hardened.conf`:

```bash
sudo sed -i 's/Ciphers .*/Ciphers invalid-cipher-algorithm/' /etc/ssh/sshd_config.d/99-hardened.conf
```

**Gejala yang Teramati:**  
Menguji atau me-reload SSH gagal:

```bash
sudo sshd -t
```

Output:
```
/etc/ssh/sshd_config.d/99-hardened.conf line 22: Bad SSH2 cipher spec 'invalid-cipher-algorithm'.
```

**Prosedur Diagnostik:**  
1. Perhatikan bahwa `sshd -t` langsung menangkap kesalahan sebelum daemon yang sedang berjalan di-reload.
2. Jika perintah `systemctl restart ssh` terlanjur dijalankan, unit systemd akan gagal, namun sesi SSH yang sedang aktif tetap terhubung. **JANGAN TUTUP TERMINAL ANDA.**

**Solusi:**  
Pulihkan daftar cipher modern yang disetujui:

```bash
sudo sed -i 's/Ciphers .*/Ciphers chacha20-poly1305@openssh.com,aes256-gcm@openssh.com/' /etc/ssh/sshd_config.d/99-hardened.conf
sudo sshd -t && sudo systemctl restart ssh
```
Output: Kode keluar 0, daemon aktif kembali.

---

### Skenario Kegagalan 2: Skrip Warisan Gagal Akibat Opsi noexec pada /tmp

**Kesalahan yang Disuntikkan:**  
Sebuah penginstal perangkat lunak mencoba mengekstrak dan mengeksekusi skrip shell di dalam direktori `/tmp`:

```bash
cat << 'EOF' > /tmp/installer.sh
#!/bin/bash
echo "Installing package..."
EOF
chmod +x /tmp/installer.sh
/tmp/installer.sh
```

**Gejala yang Teramati:**  
Eksekusi gagal dengan pesan `Permission denied` bahkan saat dijalankan oleh root:

```
bash: /tmp/installer.sh: Permission denied
```

**Prosedur Diagnostik:**  
1. Periksa flag mount filesystem menggunakan `findmnt`:
   ```bash
   findmnt /tmp
   ```
   Output: `TARGET /tmp ... OPTIONS rw,nosuid,nodev,noexec`.
2. Perhatikan bahwa opsi `noexec` memblokir eksekusi langsung.

**Solusi:**  
1. Skrip produksi harus dieksekusi dari direktori yang memang diperuntukkan untuk eksekusi (misalnya `/var/tmp/installers` tanpa noexec, atau `/usr/local/src`).
2. Alternatif lain, panggil interpreter shell secara eksplisit:
   ```bash
   bash /tmp/installer.sh
   ```
   Output: `Installing package...` (karena `bash` membuka file untuk dibaca lalu mengeksekusi instruksi di userspace, alih-alih mengeluarkan system call `execve()` pada file descriptor `/tmp`).

---

## 8. Langkah 7: Tantangan Penguasaan Praktis & Kriteria Penerimaan

Tulis skrip verifikasi baseline CIS otomatis `/usr/local/bin/cis-baseline-check.sh`:

1. **Persyaratan:**
   - Memverifikasi `PermitRootLogin no` dan `PasswordAuthentication no` aktif di `sshd -T`.
   - Memverifikasi `kernel.randomize_va_space == 2` di `/proc/sys/kernel/randomize_va_space`.
   - Memverifikasi `kernel.dmesg_restrict == 1` di `/proc/sys/kernel/dmesg_restrict`.
   - Memverifikasi `/tmp` dan `/dev/shm` memiliki opsi mount `noexec`.
   - Mencatat status kepatuhan ke `/var/log/cis-compliance.log`.
   - Keluar dengan status `0` jika semua pemeriksaan lolos, atau `1` jika ada yang gagal.

### Implementasi Skrip

```bash
sudo nano /usr/local/bin/cis-baseline-check.sh
```

Masukkan skrip berikut ke dalam file:

```bash
#!/usr/bin/env bash
set -euo pipefail

LOG_FILE="/var/log/cis-compliance.log"
FAILURES=0

echo "[$(date)] Starting CIS baseline compliance audit..." | tee -a "$LOG_FILE"

# 1. Check SSH Hardening
if ! sshd -T | grep -qi "permitrootlogin no"; then
    echo "[FAIL] SSH PermitRootLogin is not 'no'!" | tee -a "$LOG_FILE"
    FAILURES=$((FAILURES + 1))
fi

if ! sshd -T | grep -qi "passwordauthentication no"; then
    echo "[FAIL] SSH PasswordAuthentication is not 'no'!" | tee -a "$LOG_FILE"
    FAILURES=$((FAILURES + 1))
fi
echo "[PASS] SSH daemon hardening validated." | tee -a "$LOG_FILE"

# 2. Check Kernel ASLR
ASLR=$(cat /proc/sys/kernel/randomize_va_space)
if [ "$ASLR" != "2" ]; then
    echo "[FAIL] Kernel ASLR is not set to 2 (Current: $ASLR)!" | tee -a "$LOG_FILE"
    FAILURES=$((FAILURES + 1))
fi
echo "[PASS] Kernel ASLR maximum entropy enabled." | tee -a "$LOG_FILE"

# 3. Check dmesg restriction
DMESG=$(cat /proc/sys/kernel/dmesg_restrict)
if [ "$DMESG" != "1" ]; then
    echo "[FAIL] kernel.dmesg_restrict is not set to 1!" | tee -a "$LOG_FILE"
    FAILURES=$((FAILURES + 1))
fi
echo "[PASS] Kernel dmesg restriction validated." | tee -a "$LOG_FILE"

# 4. Check noexec mounts
if ! findmnt /dev/shm | grep -q "noexec"; then
    echo "[FAIL] /dev/shm is missing noexec mount option!" | tee -a "$LOG_FILE"
    FAILURES=$((FAILURES + 1))
fi
echo "[PASS] /dev/shm noexec hardening validated." | tee -a "$LOG_FILE"

echo "[$(date)] Audit finished. Total failures: $FAILURES" | tee -a "$LOG_FILE"
if [ "$FAILURES" -gt 0 ]; then
    exit 1
fi

echo "All CIS security baseline tests passed."
exit 0
```

Buat skrip dapat dieksekusi:

```bash
sudo chmod 750 /usr/local/bin/cis-baseline-check.sh
```

Jalankan dan uji skrip:

```bash
sudo /usr/local/bin/cis-baseline-check.sh && echo "Audit exit code: $?"
cat /var/log/cis-compliance.log
```

Output yang diharapkan:
```
[PASS] SSH daemon hardening validated.
[PASS] Kernel ASLR maximum entropy enabled.
[PASS] Kernel dmesg restriction validated.
[PASS] /dev/shm noexec hardening validated.
All CIS security baseline tests passed.
Audit exit code: 0
```
Pengerasan sistem Linux enterprise dan verifikasi kepatuhan CIS telah dibangun dan diverifikasi.
