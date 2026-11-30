---
i18n:
  source: subjects/linux-administration/c1-provisioning-users-networking.md
  source_hash: eaa19036cc50
  status: translated
---

# C1: Provisi Sistem, Otentikasi Pengguna, dan Konfigurasi Jaringan

**Domain:** C — Administrasi Sistem Linux & Infrastruktur Inti  
**Status:** Complete  
**Prasyarat:** Navigasi shell (`b1`), manajemen layanan systemd (`b4`), dasar pengalamatan IPv4 (`d2`).

---

## 1. Tantangan Rekayasa: Provisi Sistem Deterministik dan Kontrol Akses

Saat men-deploy armada server Linux headless ke pusat data perusahaan atau cloud privat, seorang administrator tidak boleh melakukan instalasi manual secara ad-hoc. Server harus boot dengan konfigurasi jaringan yang deterministik, identitas administratif non-root yang diatur oleh kebijakan sudoers yang ketat, akses SSH yang aman, dan sinkronisasi waktu terpusat.

Aturan sudoers yang salah dikonfigurasi (`NOPASSWD: ALL` tanpa batasan perintah) mengubah akun layanan tanpa hak istimewa apa pun menjadi celah eskalasi hak istimewa (privilege escalation) instan. Kesalahan sintaks dalam `/etc/network/interfaces` atau `/etc/netplan/` mengisolasi node produksi dari jaringan saat boot ulang, yang membutuhkan akses konsol out-of-band atau intervensi fisik. Jam sistem yang tidak tersinkronisasi membatalkan sertifikat TLS, merusak token otentikasi Kerberos/LDAP, dan mengacaukan transaksi database terdistribusi.

Misi operasional kita dalam modul ini:
- Melakukan provisi server Debian 12 produksi di `10.0.1.10`.
- Membuat akun administratif dan layanan terstruktur dengan hashing kata sandi kriptografis (SHA-512 / yescrypt) dan otentikasi public key SSH.
- Mengonfigurasi aturan otorisasi sudoers yang terperinci (granular) melalui file drop-in di `/etc/sudoers.d/`.
- Mengonfigurasi jaringan IP statis dual-stack menggunakan engine kanonikal `/etc/network/interfaces`.
- Membangun sinkronisasi waktu presisi tinggi dengan `chrony` terhadap server NTP perusahaan.
- Menyuntikkan kerusakan provisi, mendiagnosis lockout jaringan dan sudo, serta memperbaikinya.

---

## 2. Langkah 1: Menginstal Paket Administrasi Sistem dan Sinkronisasi Waktu

Masuk ke server `10.0.1.10` dan instal toolchain administrasi sistem:

```bash
sudo apt-get update && sudo apt-get install -y sudo chrony ifupdown iproute2 libpam-pwquality
```

### Memahami paket-paket yang diinstal

- `sudo`: Memungkinkan pengguna yang berwenang untuk mengeksekusi perintah individual sebagai superuser (`root`) sambil mencatat semua eksekusi ke syslog.
- `chrony`: Klien dan server Network Time Protocol (NTP) serbaguna yang dirancang untuk menjaga jam sistem tetap tersinkronisasi dengan akurasi mikrodetik.
- `ifupdown`: Paket manajemen antarmuka jaringan tradisional Debian yang menyediakan perintah `ifup` dan `ifdown`.
- `iproute2`: Suite utilitas jaringan Linux modern yang menyediakan perintah `ip` (menggantikan `ifconfig`, `route`, dan `arp` lama).
- `libpam-pwquality`: Modul PAM yang memberlakukan kebijakan kompleksitas kata sandi (panjang, kelas karakter, pemeriksaan kamus).

---

## 3. Langkah 2: Mengonfigurasi Akses Administratif Granular (/etc/sudoers.d/01-sysops)

Jangan pernah memodifikasi file inti `/etc/sudoers` secara langsung dengan editor teks standar. Selalu deploy konfigurasi modular drop-in di dalam `/etc/sudoers.d/` dan validasi menggunakan `visudo`.

Buat file `/etc/sudoers.d/01-sysops`:

```bash
sudo nano /etc/sudoers.d/01-sysops
```

Masukkan konfigurasi berikut ke dalam file:

```sudoers
# /etc/sudoers.d/01-sysops - Granular administrative access policy

# Define command aliases for operational duties
Cmnd_Alias NETWORKING = /usr/sbin/ip, /usr/sbin/ifup, /usr/sbin/ifdown, /usr/bin/systemctl restart networking
Cmnd_Alias SERVICES   = /usr/bin/systemctl status *, /usr/bin/systemctl restart *, /usr/bin/systemctl reload *
Cmnd_Alias LOGS       = /usr/bin/journalctl, /usr/bin/tail -f /var/log/*

# Grant members of the 'sysops' group permission to manage services and networking without full root
%sysops ALL=(ALL:ALL) SERVICES, NETWORKING, LOGS

# Dedicated automation deployer account with passwordless service reload privileges
deployer ALL=(root) NOPASSWD: /usr/bin/systemctl reload nginx, /usr/bin/systemctl reload named

# Set strict operational environment defaults
Defaults env_reset
Defaults secure_path="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
Defaults log_output
Defaults logfile="/var/log/sudo.log"
```

### Memahami konfigurasi yang baru saja dibuat baris demi baris

- `Cmnd_Alias NETWORKING = ...`: Menentukan alias yang mengelompokkan biner administratif tertentu. Saat memberikan hak istimewa, membatasi pengguna ke alias perintah mencegah mereka menjalankan biner arbitrer (seperti `/usr/bin/bash` atau `vim`) yang dapat digunakan untuk melarikan diri ke root shell tanpa batas.
- `%sysops ALL=(ALL:ALL) SERVICES, NETWORKING, LOGS`:
  - `%sysops`: Menunjukkan bahwa aturan berlaku untuk pengguna mana pun yang termasuk dalam grup tambahan Linux `sysops`.
  - `ALL=`: Aturan berlaku di semua host.
  - `(ALL:ALL)`: Pengguna dapat mengeksekusi perintah sebagai pengguna mana pun dan grup mana pun.
  - `SERVICES, NETWORKING, LOGS`: Membatasi eksekusi secara ketat hanya pada perintah yang tercantum dalam alias tersebut.
- `deployer ALL=(root) NOPASSWD: ...`: Memberikan izin kepada pengguna `deployer` untuk menjalankan hanya `systemctl reload nginx` dan `systemctl reload named` sebagai root tanpa dimintai kata sandi. Hal ini memungkinkan pipeline deployment CI/CD otomatis me-reload layanan dengan aman tanpa menyimpan kata sandi root.
- `Defaults env_reset`: Mengatur ulang variabel lingkungan ke set aman minimal, mencegah penyerang menyuntikkan library bersama berbahaya melalui `LD_PRELOAD` atau memanipulasi path eksekusi shell.
- `Defaults secure_path="..."`: Memaksa semua perintah yang dipanggil melalui `sudo` untuk menggunakan `$PATH` tepercaya yang telah ditentukan secara permanen.
- `Defaults logfile="/var/log/sudo.log"`: Mencatat setiap upaya eksekusi sudo (termasuk pengguna, timestamp, terminal, direktori kerja, dan argumen perintah) ke dalam log audit anti-manipulasi.

Validasi drop-in sudoers sebelum diterapkan:

```bash
sudo visudo -cf /etc/sudoers.d/01-sysops
```

### Memahami perintah validasi

- `visudo`: Kompiler dan validator sintaks khusus untuk file sudoers.
- `-c`: Mode check-only. Tidak mengedit file; hanya mem-parsing dan memvalidasi sintaks.
- `-f <path>`: Menentukan file konfigurasi yang tepat untuk diperiksa. Jika valid, perintah akan mencetak `/etc/sudoers.d/01-sysops: parsed OK` dan keluar dengan kode 0.

Pastikan izin file sangat ketat:

```bash
sudo chmod 0440 /etc/sudoers.d/01-sysops
```

Sudo akan secara aktif mengabaikan file drop-in apa pun di `/etc/sudoers.d/` jika dapat ditulis oleh pengguna lain (world-writable) atau memiliki izin lebih longgar dari `0440`.

---

## 4. Langkah 3: Mengonfigurasi Jaringan IP Statis Dual-Stack (/etc/network/interfaces)

Sistem Debian menggunakan `/etc/network/interfaces` untuk mendefinisikan adaptor jaringan statis, DHCP, dan virtual.

Buka `/etc/network/interfaces`:

```bash
sudo nano /etc/network/interfaces
```

Masukkan konfigurasi berikut ke dalam file:

```conf
# /etc/network/interfaces - Production dual-stack interface configuration

# Loopback interface
auto lo
iface lo inet loopback

# Primary Ethernet Interface (Internal Production Subnet)
auto eth0
iface eth0 inet static
    address 10.0.1.10/24
    gateway 10.0.1.254
    dns-nameservers 10.0.1.10 1.1.1.1
    dns-search nusantara.id
    mtu 1500

# IPv6 Configuration on Primary Interface
iface eth0 inet6 static
    address 2001:db8:1::10/64
    gateway 2001:db8:1::1
    dns-nameservers 2001:db8:1::10 2606:4700:4700::1111
```

### Memahami konfigurasi yang baru saja dibuat baris demi baris

- `auto lo` dan `auto eth0`: Menginstruksikan subsistem `ifupdown` untuk secara otomatis mengaktifkan antarmuka `lo` dan `eth0` saat sistem boot atau saat `systemctl restart networking` dipanggil.
- `iface eth0 inet static`: Menyatakan bahwa `eth0` menggunakan rangkaian protokol IPv4 (`inet`) dengan penetapan alamat manual (`static`) daripada penemuan dinamis (`dhcp`).
- `address 10.0.1.10/24`: Menetapkan alamat IPv4 `10.0.1.10` dengan subnet mask 24-bit (`255.255.255.0`), mendefinisikan rentang host yang dapat digunakan dari `10.0.1.1` hingga `10.0.1.254`.
- `gateway 10.0.1.254`: Menentukan router default (antarmuka internal firewall) tempat paket yang ditujukan untuk subnet eksternal akan diteruskan.
- `dns-nameservers 10.0.1.10 1.1.1.1`: Mengarahkan `resolvconf` untuk menulis resolver DNS ini ke dalam `/etc/resolv.conf`.
- `dns-search nusantara.id`: Menyetel domain pencarian. Ketika pengguna meminta nama host pendek (misalnya `ping int-mail`), resolver menambahkan `.nusantara.id` untuk menghasilkan nama domain yang sepenuhnya memenuhi syarat (FQDN).
- `mtu 1500`: Menyetel Maximum Transmission Unit ke 1500 byte (batas muatan frame Ethernet standar).
- `iface eth0 inet6 static`: Menyatakan bait pengalamatan IPv6 statis.
- `address 2001:db8:1::10/64`: Menetapkan alamat IPv6 unicast global dengan prefix standar `/64`.
- `gateway 2001:db8:1::1`: Gateway IPv6 default.

Terapkan konfigurasi jaringan dan verifikasi tabel perutean kernel:

```bash
sudo systemctl restart networking
ip -4 addr show dev eth0
ip route show
```

Output yang diharapkan:
```
inet 10.0.1.10/24 brd 10.0.1.255 scope global eth0
default via 10.0.1.254 dev eth0 onlink
10.0.1.0/24 dev eth0 proto kernel scope link src 10.0.1.10
```

---

## 5. Langkah 4: Mengonfigurasi Sinkronisasi Waktu Perusahaan (/etc/chrony/chrony.conf)

Jam perangkat keras dan jam sistem yang akurat wajib dimiliki untuk pencatatan log keamanan, verifikasi TLS, dan konsensus terdistribusi.

Buka `/etc/chrony/chrony.conf`:

```bash
sudo nano /etc/chrony/chrony.conf
```

Masukkan konfigurasi ini ke dalam file:

```conf
# /etc/chrony/chrony.conf - Enterprise NTP client configuration

# Upstream NTP pool and servers
server 0.id.pool.ntp.org iburst
server 1.id.pool.ntp.org iburst
server time.cloudflare.com iburst

# Record the rate at which the system clock gains or loses time
driftfile /var/lib/chrony/chrony.drift

# Allow the system clock to be stepped in the first three updates if its offset is larger than 1 second
makestep 1.0 3

# Serve time to local authorized network clients
allow 10.0.1.0/24

# Stop serving time if upstream drift cannot be determined
maxdrift 100

# Specify directory for log files
logdir /var/log/chrony
```

### Memahami konfigurasi yang baru saja dibuat baris demi baris

- `server ... iburst`: Menentukan server waktu upstream. Opsi `iburst` menginstruksikan chrony untuk mengirim burst 4–8 paket saat startup daripada satu paket, memungkinkan daemon menghitung offset jam dan deviasi frekuensi dalam hitungan detik setelah boot.
- `driftfile /var/lib/chrony/chrony.drift`: Menyimpan deviasi frekuensi terhitung dari osilator kristal sistem lokal. Saat reboot, chrony membaca file ini secara langsung untuk mengompensasi pergeseran jam hardware sebelum menerima paket jaringan apa pun.
- `makestep 1.0 3`: Biasanya, NTP secara bertahap mempercepat atau memperlambat (slew) jam sistem untuk menghindari lompatan waktu tiba-tiba yang mengganggu database yang sedang berjalan. Jika offset jam melebihi `1.0` detik selama `3` pembaruan pertama setelah boot, chrony melompatkan (step) jam seketika ke waktu yang sebenarnya.
- `allow 10.0.1.0/24`: Mengonfigurasi server ini untuk bertindak sebagai server NTP lokal bagi node internal lainnya di subnet `10.0.1.0/24`.

Restart chrony dan verifikasi pelacakan:

```bash
sudo systemctl restart chrony
chronyc tracking && chronyc sources -v
```

Output yang diharapkan:
```
Reference ID    : ... (time.cloudflare.com)
Stratum         : 2
Ref time (UTC)  : ...
System time     : 0.000012345 seconds slow of NTP time
Last offset     : -0.000004567 seconds
RMS offset      : 0.000010000 seconds
Frequency       : 12.345 ppm slow
```

---

## 6. Langkah 5: Break It, Diagnose It, Fix It (Rekayasa Kegagalan)

---

### Skenario Kegagalan 1: Kesalahan Sintaks Sudoers Memblokir Akses Administratif

**Kesalahan yang Disuntikkan:**  
Seorang engineer mengedit file secara manual di `/etc/sudoers.d/` dan meninggalkan kurung yang tidak tertutup atau kata kunci yang tidak valid:

```bash
echo "operator ALL=(ALL BADSYNTAX: /bin/ls" | sudo tee /etc/sudoers.d/99-bad
```

**Gejala yang Teramati:**  
Upaya berikutnya untuk menggunakan `sudo` menghasilkan kesalahan sintaks:

```bash
sudo -i
```

Output:
```
>>> /etc/sudoers.d/99-bad: syntax error near line 1 <<<
sudo: parse error in /etc/sudoers.d/99-bad near line 1
sudo: no valid sudoers sources found, quitting
sudo: unable to initialize policy plugin
```

**Prosedur Diagnostik:**  
1. Jika root shell saat ini masih terbuka, JANGAN menutupnya!
2. Jalankan `visudo -c` untuk menentukan file yang rusak dan nomor barisnya secara tepat:
   ```bash
   visudo -c
   ```
   Output mengonfirmasi: `/etc/sudoers.d/99-bad: parse error in line 1`.

**Solusi:**  
Hapus atau perbaiki file drop-in yang rusak:

```bash
rm -f /etc/sudoers.d/99-bad
```

Verifikasi bahwa sudo berfungsi normal kembali:

```bash
sudo -v
```

*Pelajaran:* Selalu gunakan `visudo -cf /path/to/drop-in` sebelum menempatkan file konfigurasi di `/etc/sudoers.d/`.

---

### Skenario Kegagalan 2: Duplikasi Default Gateway Menyebabkan Pemutusan Routing Intermiten

**Kesalahan yang Disuntikkan:**  
Antarmuka jaringan sekunder `/etc/network/interfaces.d/eth1` dikonfigurasi dengan direktif `gateway`-nya sendiri:

```bash
sudo tee /etc/network/interfaces.d/eth1 << 'EOF' > /dev/null
auto eth1
iface eth1 inet static
    address 10.0.2.10/24
    gateway 10.0.2.254
EOF
sudo ifup eth1
```

**Gejala yang Teramati:**  
Koneksi outbound ke WAN menjadi tidak menentu atau gagal total. Paket keluar yang dirutekan melalui `eth1` di-drop oleh firewall karena pelacakan koneksi stateful atau NAT mengharapkan lalu lintas outbound berasal dari link utama.

**Prosedur Diagnostik:**  
1. Periksa tabel perutean kernel:
   ```bash
   ip route show
   ```
   Output menunjukkan dua rute default yang saling bertentangan:
   ```
   default via 10.0.1.254 dev eth0 onlink
   default via 10.0.2.254 dev eth1 onlink
   ```
2. Pahami bahwa Linux hanya mengizinkan satu gateway default utama kecuali jika policy routing (`ip rule`) atau multipath routing (ECMP) dirancang secara eksplisit.

**Solusi:**  
Hapus direktif `gateway` duplikat dari `eth1`. Antarmuka sekunder seharusnya hanya menentukan `address` dan `netmask` (atau CIDR), membiarkan gateway default hanya ada pada `eth0`:

```bash
sudo sed -i '/gateway 10.0.2.254/d' /etc/network/interfaces.d/eth1
sudo ip route del default via 10.0.2.254 dev eth1
ip route show
```

Output mengonfirmasi satu default gateway yang bersih melalui `10.0.1.254`.

---

## 7. Langkah 6: Tantangan Penguasaan Praktis & Kriteria Penerimaan

Tulis skrip provisi pengguna otomatis `/usr/local/bin/provision-engineer.sh` yang membuat akun pengguna rekayasa baru secara aman:

1. **Persyaratan:**
   - Menerima username sebagai `$1` dan string SSH public key sebagai `$2`.
   - Membuat akun pengguna dengan password terkunci, grup privat pengguna, dan shell bash.
   - Membuat `~/.ssh/authorized_keys` dengan izin ketat (direktori `0700`, file `0600`).
   - Menambahkan pengguna ke grup `sysops` sehingga mereka mewarisi hak istimewa administratif terbatas perintah.
   - Mencatat peristiwa provisi ke `/var/log/provisioning.log`.

### Implementasi Skrip

```bash
sudo nano /usr/local/bin/provision-engineer.sh
```

Masukkan skrip berikut ke dalam file:

```bash
#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 2 ]; then
    echo "Usage: $0 <username> <ssh-public-key-string>" >&2
    exit 1
fi

USERNAME="$1"
SSH_KEY="$2"
LOG_FILE="/var/log/provisioning.log"

if id "$USERNAME" >/dev/null 2>&1; then
    echo "[ERROR] User $USERNAME already exists!" >&2
    exit 1
fi

# Ensure sysops group exists
getent group sysops >/dev/null || groupadd sysops

# Create user account
useradd -m -s /bin/bash -G sysops "$USERNAME"
passwd -l "$USERNAME" >/dev/null

# Install SSH public key
USER_HOME=$(eval echo "~$USERNAME")
mkdir -p "$USER_HOME/.ssh"
echo "$SSH_KEY" > "$USER_HOME/.ssh/authorized_keys"
chown -R "$USERNAME:$USERNAME" "$USER_HOME/.ssh"
chmod 700 "$USER_HOME/.ssh"
chmod 600 "$USER_HOME/.ssh/authorized_keys"

echo "[$(date)] Provisioned user $USERNAME into group sysops with authorized_keys" >> "$LOG_FILE"
echo "Successfully provisioned $USERNAME."
exit 0
```

Buat skrip dapat dieksekusi:

```bash
sudo chmod 750 /usr/local/bin/provision-engineer.sh
```

Jalankan uji coba:

```bash
sudo /usr/local/bin/provision-engineer.sh testdev "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIExampleKey testdev@nusantara.id"
id testdev && ls -ld ~testdev/.ssh
```

Bersihkan akun uji:

```bash
sudo userdel -r testdev
```
