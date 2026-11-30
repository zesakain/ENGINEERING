---
i18n:
  source: lks-2026/milestones/m15-client-integration.md
  source_hash: 5d06db6b8958
  status: translated
---

# Milestone 15 — Integrasi Klien (`client.nusantara.id`)

> **Host Sasaran:** `client.nusantara.id`  
> **OS Utama:** Debian 12 (Bookworm)  
> **Antarmuka:** WAN `200.200.200.100/24` (`eth0` / `ens3` di `vmbr2=WAN`), MGMT `172.20.0.16/24` (`eth1` / `ens4` di `vmbr1=MGMT`)  
> **Pengguna Utama:** `boaz` (Boaz Salossa)  

---

## A. Tujuan Pembelajaran

Dengan menyelesaikan pencapaian ini, Anda akan mengintegrasikan workstation Linux road-warrior eksternal (`client.nusantara.id`) ke dalam infrastruktur perusahaan Nusantara dari segmen WAN yang tidak tepercaya (`200.200.200.0/24` di `vmbr2=WAN`). Secara khusus, Anda akan:

1. Menyediakan pengguna administratif lokal (`boaz`) dengan hak istimewa `sudo` tanpa kata sandi yang divalidasi melalui `visudo`.
2. Membangun kepercayaan kriptografi dengan menginstal Nusantara Internal Root CA (`ca.pem`) ke dalam penyimpanan kepercayaan sistem Debian 12 (`ca-certificates`) dan memverifikasi rantai TLS tanpa melewati validasi.
3. Konfigurasikan klien OpenVPN TUN (`/etc/openvpn/client/client.ovpn`) dengan otentikasi kredensial berbasis file (`/etc/openvpn/auth/user.txt`) dan izin sistem file yang ketat.
4. Menerapkan resolusi DNS dinamis pasca-VPN sehingga zona internal (`nusantara.id` split-horizon dan `int.nusantara.id`) diselesaikan melalui `int-mail.nusantara.id` (`10.0.1.10`) hanya saat terowongan aktif, dan kembali dengan lancar saat pemutusan sambungan.
5. Verifikasi keterjangkauan ujung ke ujung, validasi TLS, dan fungsionalitas aplikasi di DMZ (`www.nusantara.id`, `vmbr4=DMZ`) dan INT (`www.int.nusantara.id`, `int-mail.nusantara.id`, email web Roundcube, `vmbr3=INT`).

---

## B.Prasyarat

Sebelum memulai Pencapaian 15, pencapaian hulu berikut harus operasional dan diverifikasi:

| Tonggak Sejarah | Komponen yang Diperlukan | Tuan Rumah/IP | Jembatan / Pesawat | Ketergantungan Verifikasi |
| :--- | :--- | :--- | :--- | :--- |
| **M01–M02** | OS Dasar, Jaringan Statis, zona `nftables` WAN/DMZ/INT | `fw.nusantara.id` (`200.200.200.254`) | `vmbr1=MGMT`, `vmbr2=WAN`, `vmbr3=INT`, `vmbr4=DMZ` | Penerusan DNAT WAN-ke-DMZ dan VPN-ke-INT |
| **M03** | DNS Resmi (`nusantara.id`, `int.nusantara.id`, PTR) | `int-mail.nusantara.id` (`10.0.1.10`) | `vmbr4=DMZ` | Catatan internal A/AAAA/MX/PTR |
| **M04** | PKI Internal / Root CA (`ca.pem`) | `int-mail.nusantara.id` (`172.20.0.11`) | `vmbr1=MGMT` | Sertifikat server yang ditandatangani untuk HAProxy, OpenVPN, Mail |
| **M05–M06** | Direktori OpenLDAP (`dc=nusantara,dc=id`) | `int-mail.nusantara.id` (`10.0.1.10`) | `vmbr3=INT` | Kredensial `uid=boaz` untuk VPN dan Mail |
| **M07–M08** | Pengakhiran HAProxy TLS & backend Nginx | `web-lb.nusantara.id` (`10.0.2.10`) | `vmbr4=DMZ` | `www.nusantara.id`, `www.int.nusantara.id` |
| **M09–M10** | Server OpenVPN (`tun0` `10.0.10.1/24`, UDP 1194) | `fw.nusantara.id` (`200.200.200.254`) | `vmbr2=WAN` -> `tun0` | Rute yang didorong (`10.0.1.0/24`, `10.0.2.0/24`) & DNS |
| **M11–M12** | Postfix, Tempat Perlindungan Merpati, Roundcube | `int-mail.nusantara.id` (`10.0.1.10`) | `vmbr3=INT` | Email web HTTPS `int-mail.nusantara.id` |

---

## C. Pernyataan Masalah & Konteks Dunia Nyata

Infrastruktur perusahaan tidak lengkap hingga klien eksternal di jaringan yang tidak tepercaya dapat mengautentikasi dengan aman, membuat terowongan terenkripsi, menyelesaikan nama internal pribadi, memercayai sertifikat TLS internal tanpa peringatan browser, dan menggunakan aplikasi internal.

Dalam lingkungan produksi, titik akhir road-warrior menghadapi empat tantangan teknis yang berbeda:

1. **Pemisahan Hak Istimewa:** Beroperasi sebagai `root` untuk tugas sehari-hari paling sedikit melanggar hak istimewa dan menghilangkan kemampuan audit. Akun pengguna khusus (`boaz`) harus disediakan dengan elevasi `sudo` yang diperiksa sintaksisnya.
2. **Kepercayaan PKI Pribadi:** Browser publik dan alat CLI (`curl`, `openssl`, `git`) menolak sertifikat yang ditandatangani oleh CA internal (`SEC_ERROR_UNKNOWN_ISSUER` / `unable to get local issuer certificate`). CA internal harus secara eksplisit ditambatkan dalam bundel kepercayaan OS (`/etc/ssl/certs/ca-certificates.crt`) daripada dilewati dengan tanda tidak aman seperti `curl -k`.
3. **Perutean & Otentikasi Terowongan Terpisah:** Klien berada di `200.200.200.100/24` (`vmbr2=WAN`) dan harus mencapai `10.0.1.0/24` (`vmbr3=INT`) dan `10.0.2.0/24` (`vmbr4=DMZ`) melalui antarmuka Layer 3 terenkripsi `tun0` (`10.0.10.0/24`) diautentikasi terhadap OpenLDAP.
4. **Pencegahan Kebocoran DNS Split-Horizon:** Sebelum koneksi VPN, `client.nusantara.id` tidak dapat menjangkau `10.0.1.10`. Setelah tersambung, jika `/etc/resolv.conf` masih menunjuk ke pemecah masalah publik/WAN, kueri untuk `www.int.nusantara.id` atau `int-mail.nusantara.id` akan gagal dengan `NXDOMAIN`. OpenVPN harus secara dinamis memperbarui penyelesai lokal menggunakan `dhcp-option DNS` yang didorong oleh server dan memulihkan penyelesai asli saat pemutusan sambungan.

---

## D. Konsep & Teori Inti

### 1. Arsitektur Trust Store Linux (Debian 12 vs. RHEL-Family)
Klien TLS memvalidasi rantai sertifikat server kembali ke sertifikat akar yang dipercaya secara lokal (RFC 5280). Di Debian 12 (Bookworm):
- **Direktori Jangkar Kepercayaan Sistem:** `/usr/local/share/ca-certificates/` menyimpan sertifikat PEM yang ditambahkan administrator dengan **ekstensi wajib `.crt`** (meskipun file sumber bernama `ca.pem`).
- **Pembuatan Paket:** `update-ca-certificates` membaca `/etc/ca-certificates.conf`, `/usr/share/ca-certificates/`, dan `/usr/local/share/ca-certificates/*.crt`, membuat symlink hash subjek di `/etc/ssl/certs/` (`openssl x509 -hash`), dan menggabungkan semua akar tepercaya ke dalam `/etc/ssl/certs/ca-certificates.crt`.
- **Pengecualian Database NSS:** Browser GUI (Firefox, Chromium) menggunakan **Layanan Keamanan Jaringan (NSS)** database SQLite (`~/.pki/nssdb` atau profil Firefox `cert9.db`) daripada `/etc/ssl/certs/ca-certificates.crt` kecuali `p11-kit-trust` dijembatani atau `certutil` digunakan.
- *Perbandingan RHEL-Family:* Di RHEL/Rocky/AlmaLinux, root kustom ditempatkan di `/etc/pki/ca-trust/source/anchors/` (menerima `.pem` atau `.crt`) dan dikompilasi melalui `update-ca-trust extract` ke dalam `/etc/pki/tls/certs/ca-bundle.crt`.

### 2. Mode OpenVPN `tun` vs. Mode `tap`
- **`dev tun` (Terowongan IP Lapisan 3):** Merangkum paket IP di dalam UDP (port default `1194`) atau muatan TCP. Tidak ada siaran Ethernet/overhead ARP; berskala dengan rapi untuk subnet perusahaan yang dirutekan (`10.0.1.0/24`, `10.0.2.0/24`).
- **`dev tap` (Layer 2 Ethernet Tunnel):** Mengemulasi switch Ethernet virtual, membawa frame ARP/siaran. Tidak perlu dan boros bandwidth untuk akses L3 yang dirutekan.
- **Saluran Kontrol vs. Saluran Data:** OpenVPN memisahkan negosiasi bidang kendali TLS (sertifikat, `auth-user-pass`, opsi yang didorong) dari enkripsi bidang data simetris (`AES-256-GCM` / `CHACHA20-POLY1305` melalui `data-ciphers`).

### 3. Mekanisme Kait DNS Dinamis
OpenVPN sendiri tidak menulis ulang `/etc/resolv.conf`. Sebaliknya, ketika server mendorong `push "dhcp-option DNS 10.0.1.10"` dan `push "dhcp-option DOMAIN nusantara.id"`, klien memanggil skrip kait eksternal (`up` dan `down`) yang diaktifkan oleh `script-security 2`:
- Dengan `openresolv` / `resolvconf`: `/etc/openvpn/update-resolv-conf` mem-parsing variabel lingkungan `foreign_option_*` dan menambahkan `nameserver 10.0.1.10` ke `/etc/resolv.conf`.
- Dengan `systemd-resolved`: `/etc/openvpn/update-systemd-resolved` (dari `openvpn-systemd-resolved`) mengonfigurasi DNS pemisahan per tautan pada `tun0` melalui D-Bus (`resolvectl`).

### 4. Peningkatan Hak Istimewa & `sudoers` yang Gagal Ditutup
`sudo` mengevaluasi `/etc/sudoers` dan `/etc/sudoers.d/*` pada setiap pemanggilan. Karena kesalahan sintaksis pada file sudoers mana pun mengunci semua eskalasi `sudo` di host, `visudo` memperoleh kunci file, menulis ke buffer sementara, mem-parsing tata bahasa, dan menolak menginstal aturan yang salah format.

---

## E. Arsitektur & Aliran Data

```mermaid
flowchart LR
    subgraph WAN["vmbr2=WAN (200.200.200.0/24)"]
        C["client.nusantara.id<br/>eth0: 200.200.200.100<br/>tun0: 10.0.10.x<br/>User: boaz"]
    end

    subgraph GW["Gateway (fw.nusantara.id)"]
        OVPN["OpenVPN Server<br/>UDP 1194 | tun0: 10.0.10.1"]
        NFT["nftables<br/>DNAT / Forward / Masquerade"]
    end

    subgraph DMZ["vmbr4=DMZ (10.0.2.0/24)"]
        PROXY["web-lb.nusantara.id<br/>HAProxy 443<br/>10.0.2.10"]
        WEB1["web-01.nusantara.id<br/>Nginx 8080<br/>10.0.2.11"]
        WEB2["web-02.nusantara.id<br/>Nginx 8080<br/>10.0.2.12"]
    end

    subgraph INT["vmbr3=INT (10.0.1.0/24)"]
        INTMAIL["int-mail.nusantara.id<br/>10.0.1.10<br/>DNS / LDAP / CA / Mail"]
    end

    C -- "1. UDP 1194 (TLS + LDAP Auth)" --> OVPN
    OVPN -- "2. Verify user" --> INTMAIL
    OVPN -- "3. Push routes + DNS 10.0.1.10" --> C
    C -- "4. DNS Query (tun0)" --> INTMAIL
    C -- "5. HTTPS 443 (via WAN DNAT or tun0)" --> PROXY
    PROXY --> WEB1
    PROXY --> WEB2
    PROXY --> INTMAIL
```


**Ringkasan Jalur Paket:**
1. **Pra-VPN:** `client.nusantara.id` (`200.200.200.100`, `vmbr2=WAN`) dapat mencapai `www.nusantara.id` hanya jika WAN DNAT (`200.200.200.254:443 -> 10.0.2.10:443`) aktif dan DNS publik/host menyelesaikan `www.nusantara.id` ke `200.200.200.254`. `10.0.1.0/24` (`vmbr3=INT`) sama sekali tidak dapat dijangkau.
2. **Pembentukan VPN:** `openvpn` membuka UDP `1194` ke `200.200.200.254`, memverifikasi sertifikat server terhadap `nusantara-ca.crt`, mengirim `boaz` / `Skill39!` dari `/etc/openvpn/auth/user.txt`, dan menerima `tun0` (`10.0.10.x/24`), rute untuk `10.0.2.0/24` (`vmbr4=DMZ`) dan `10.0.1.0/24` (`vmbr3=INT`), dan `DNS 10.0.1.10`.
3. **Pasca-VPN:** Kait `up` memperbarui DNS; `curl https://www.int.nusantara.id` memutuskan ke `10.0.2.10`, melintasi `tun0 -> fw.nusantara.id -> web-lb.nusantara.id -> web-lb.nusantara.id`, dan memvalidasi sertifikat server terhadap `/etc/ssl/certs/ca-certificates.crt`.

---

## F. Implementasi Langkah demi Langkah

### Langkah 1: Buat Pengguna Lokal `boaz` dengan `sudo` Tanpa Kata Sandi
Jalankan sebagai `root` (atau melalui akun admin yang ada) di `client.nusantara.id`:

```bash
# 1. Create user boaz with home directory and bash shell
sudo useradd -m -s /bin/bash -c "Boaz Salossa" boaz

# 2. Set lab-only password (Skill39!)
echo "boaz:Skill39!" | sudo chpasswd

# 3. Add boaz to sudo group
sudo usermod -aG sudo boaz

# 4. Configure passwordless sudo in drop-in file
echo "boaz ALL=(ALL) NOPASSWD: ALL" | sudo tee /etc/sudoers.d/boaz
sudo chmod 0440 /etc/sudoers.d/boaz

# 5. Validate sudoers syntax (CRITICAL: prevents locking out sudo)
sudo visudo -c -f /etc/sudoers.d/boaz
```


Beralih ke `boaz` untuk semua langkah selanjutnya:

```bash
su - boaz
sudo -n id   # Must print uid=0(root) without prompting for a password
```


### Langkah 2: Instal Paket Klien yang Diperlukan

```bash
sudo apt-get update
sudo apt-get install -y openvpn openresolv ca-certificates curl dnsutils openssl iputils-ping
```


> **Catatan:** Di Debian 12 Bookworm, jika `systemd-resolved` aktif (`systemctl is-active systemd-resolved`), instal `openvpn-systemd-resolved` sebagai ganti `openresolv`, dan rujuk `/etc/openvpn/update-systemd-resolved` di `client.ovpn`. Jika standar `/etc/resolv.conf` + `resolvconf` digunakan, `openresolv` menyediakan `/etc/openvpn/update-resolv-conf`.

### Langkah 3: Instal `ca.pem` ke dalam Debian 12 OS Trust Store
Salin `ca.pem` dari `int-mail.nusantara.id` (melalui `vmbr1=MGMT` `172.20.0.11`) ke `/usr/local/share/ca-certificates/` dengan ekstensi `.crt`:

```bash
# Fetch ca.pem over MGMT plane (example using scp)
scp boaz@172.20.0.11:/opt/grading/ca/ca.pem /tmp/ca.pem

# Verify it is a valid X.509 CA certificate before trusting
openssl x509 -in /tmp/ca.pem -noout -subject -issuer -dates -ext basicConstraints

# Install with .crt extension (mandatory for update-ca-certificates)
sudo install -m 0644 -o root -g root /tmp/ca.pem /usr/local/share/ca-certificates/nusantara-ca.crt
sudo update-ca-certificates
```


Output yang diharapkan meliputi: `1 added, 0 removed; done.`

*(Opsional untuk pengujian GUI Firefox)*:

```bash
sudo apt-get install -y libnss3-tools
certutil -A -n "Nusantara Internal CA" -t "C,," -i /usr/local/share/ca-certificates/nusantara-ca.crt -d sql:$HOME/.pki/nssdb
```


### Langkah 4: Konfigurasikan Klien dan Kredensial OpenVPN
Buat struktur direktori dengan izin hak istimewa paling rendah:

```bash
sudo mkdir -p /etc/openvpn/client /etc/openvpn/auth
sudo chmod 0750 /etc/openvpn/auth
```


Buat `/etc/openvpn/auth/user.txt` yang berisi nama pengguna pada baris 1 dan kata sandi pada baris 2:

```bash
sudo tee /etc/openvpn/auth/user.txt > /dev/null <<'EOF'
boaz
Skill39!
EOF
sudo chmod 0600 /etc/openvpn/auth/user.txt
sudo chown root:root /etc/openvpn/auth/user.txt
```


Buat `/etc/openvpn/client/client.ovpn`:

```ini
client
dev tun
proto udp
remote 200.200.200.254 1194
resolv-retry infinite
nobind
persist-key
persist-tun

# TLS & PKI verification
ca /usr/local/share/ca-certificates/nusantara-ca.crt
remote-cert-tls server
tls-version-min 1.2
data-ciphers AES-256-GCM:AES-128-GCM:CHACHA20-POLY1305

# Credential authentication (verified against OpenLDAP on server)
auth-user-pass /etc/openvpn/auth/user.txt
auth-nocache

# Dynamic DNS resolution on VPN connect/disconnect
script-security 2
up /etc/openvpn/update-resolv-conf
down /etc/openvpn/update-resolv-conf

verb 3
```


> **Catatan:** Jika server OpenVPN Anda juga menerapkan `tls-crypt` atau `tls-auth`, letakkan kunci yang dibagikan sebelumnya di `/etc/openvpn/client/ta.key` (`0600`) dan tambahkan `tls-crypt /etc/openvpn/client/ta.key`.

### Langkah 5: Mulai OpenVPN dan Verifikasi Tunnel & DNS
Jalankan OpenVPN secara interaktif terlebih dahulu untuk mengamati jabat tangan TLS dan `PUSH_REPLY` secara lengkap:

```bash
sudo openvpn --config /etc/openvpn/client/client.ovpn
```


Cari `Initialization Sequence Completed` di output. Setelah diverifikasi, jalankan di terminal terpisah/sesi tmux atau aktifkan sebagai layanan systemd (`openvpn-client@.service` Debian mengharapkan `.conf`, jadi symlink `client.conf -> client.ovpn`):

```bash
sudo ln -sf /etc/openvpn/client/client.ovpn /etc/openvpn/client/client.conf
sudo systemctl enable --now openvpn-client@client.service
```


---

## G. Anatomi Komando

### 1. `sudo` / `visudo`

#### A. Masalah & Motivasi
Menjalankan administrasi rutin secara langsung sebagai `root` menghilangkan akuntabilitas per pengguna dan meningkatkan radius kesalahan ketik. Sebaliknya, mengedit `/etc/sudoers` atau `/etc/sudoers.d/*` dengan editor teks mentah berisiko menimbulkan kesalahan sintaksis yang menyebabkan `sudo` gagal menutup seluruh host, sehingga mengunci semua administrator non-root. `sudo` memberikan peningkatan hak istimewa yang dapat diaudit, dan `visudo` menyediakan validasi pemeriksaan sintaksis atom.

#### B. Identitas Perintah
- **Biner:** `/usr/bin/sudo` (setuid-root), `/usr/sbin/visudo`
- **Paket:** `sudo` (Debian `main`; RHEL `sudo`)
- **Hulu:** Todd C. Miller (`sudo.ws`)

#### C. Tata Bahasa Sintaks

```text
sudo [-n] [-u <user>] <command> [args...]
visudo [-c] [-f <sudoers_file>] [-q]
```


#### D. Penjelasan Token demi Token

```bash
sudo visudo -c -f /etc/sudoers.d/boaz
sudo -n id
```


| Tanda | Peran | Penjelasan |
| :--- | :--- | :--- |
| `sudo` | Pembungkus setuid | Meningkatkan EUID menjadi `0` (`root`) setelah memvalidasi kebijakan `/etc/sudoers` |
| `visudo` | Validator/editor kebijakan | Parsing tata bahasa sudoers menggunakan parser `sudo` yang tepat sebelum melakukan |
| `-c` | Mode hanya centang | Memvalidasi sintaksis dan izin tanpa membuka editor interaktif |
| `-f /etc/sudoers.d/boaz` | Berkas sasaran | Membatasi validasi pada file drop-in, bukan `/etc/sudoers` |
| `-n` | Bendera non-interaktif | Segera gagal (`exit 1`) jika kata sandi diperlukan; ideal untuk skrip |
| `id` | Perintah penyelidikan | Mencetak `uid=0(root) gid=0(root)` untuk membuktikan elevasi berhasil |

#### E. Analisis Keputusan Rekayasa
- **Drop-in `/etc/sudoers.d/boaz` vs. pengeditan `/etc/sudoers`:** Mengedit `/etc/sudoers` secara langsung menciptakan konflik penggabungan selama peningkatan `apt` pada paket `sudo`. File drop-in di `/etc/sudoers.d/` aman untuk diupgrade dan dikelola dengan rapi oleh Ansible (`ansible.builtin.copy` dengan `validate: 'visudo -cf %s'`).
- **Kompromi `NOPASSWD: ALL`:** Digunakan di sini untuk verifikasi lab tanpa pengawasan dan kemungkinan paritas; dalam produksi, cakupan ke biner tertentu (misalnya, `/usr/sbin/openvpn`, `/usr/sbin/update-ca-certificates`) dan aktifkan `Defaults logfile="/var/log/sudo.log"`.

#### F. Semantik I/O
- **Input:** `/etc/sudoers`, `/etc/sudoers.d/*`, PAM stack (`/etc/pam.d/sudo`), TTY/stdin untuk kata sandi jika `NOPASSWD` tidak ada.
- **Output:** `visudo -c -f ...` menulis `<path>: parsed OK` ke `stdout` jika berhasil atau `syntax error` dengan nomor baris ke `stderr`.
- **Efek Samping:** Mencatat setiap pemanggilan `sudo` ke `journald` / `/var/log/auth.log` (Debian) atau `/var/log/secure` (RHEL).
- **Status Keluar:** `0` pada sintaks yang valid/perintah berhasil; `1` pada kesalahan sintaksis, izin buruk (bukan `0440`), atau kegagalan prompt kata sandi `sudo -n`.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
$ sudo visudo -c -f /etc/sudoers.d/boaz
/etc/sudoers.d/boaz: parsed OK

$ sudo -n id
uid=0(root) gid=0(root) groups=0(root)
```


#### H. Variasi & Contoh Kontra
- **Valid:** `sudo visudo -c` (memvalidasi `/etc/sudoers` dan semua file `#includedir`).
- **Contoh tandingan (Izin Rusak):** `sudo chmod 0644 /etc/sudoers.d/boaz` -> `sudo` menolak membaca file (`is world/group writable` / `bad permissions, should be mode 0440`).
- **Contoh tandingan (Perangkap Nama File):** Memberi nama drop-in `/etc/sudoers.d/boaz.conf` atau `boaz~`—`sudo` **secara diam-diam mengabaikan** file apa pun di `/etc/sudoers.d/` yang berisi titik (`.`) atau diakhiri dengan `~`.

#### I. Verifikasi & Pemecahan Masalah
- Jika `sudo` mencetak `sudo: /etc/sudoers.d/boaz is mode 0640, should be 0440`: jalankan `pkexec chmod 0440 /etc/sudoers.d/boaz` atau perbaiki melalui konsol `root`.
- Selalu uji `sudo -n id` di sesi `su - boaz` baru sebelum menutup shell `root` Anda.

#### J. Penemuan & Transfer
- `man 8 sudo`, `man 8 visudo`, `man 5 sudoers`
- **Transfer Distro:** Biner dan bendera identik di RHEL/Rocky/AlmaLinux (kecuali grup admin default adalah `wheel`, bukan `sudo`).

---

### 2.`update-ca-certificates`

#### A. Masalah & Motivasi
Menginstal Root CA pribadi (`ca.pem`) ke `/tmp` atau `~/.ssh` tidak melakukan apa pun untuk klien TLS seluruh sistem (`curl`, `apt`, `openssl`, `python3-requests`). Pustaka tersebut membaca `/etc/ssl/certs/ca-certificates.crt` dan symlink hash subjek di `/etc/ssl/certs/`. Penggabungan file PEM secara manual rawan kesalahan dan ditimpa pada peningkatan paket. `update-ca-certificates` secara atom membangun kembali bundel kepercayaan OS dan direktori hash OpenSSL.

#### B. Identitas Perintah
- **Biner:** `/usr/sbin/update-ca-certificates` (skrip shell POSIX)
- **Paket:** `ca-certificates` (Debian `main`)
- **Upstream:** Pengelola Debian `ca-certificates`

#### C. Tata Bahasa Sintaks

```text
update-ca-certificates [--verbose] [--fresh]
```


#### D. Penjelasan Token demi Token

```bash
sudo update-ca-certificates --verbose
```


| Tanda | Peran | Penjelasan |
| :--- | :--- | :--- |
| `sudo` | Pembungkus hak istimewa | Wajib menulis status `/etc/ssl/certs/` dan `/etc/ca-certificates.conf` |
| `update-ca-certificates` | Kepercayaan kompiler | Memindai `/usr/share/ca-certificates` dan `/usr/local/share/ca-certificates/*.crt` |
| `--verbose` | Bendera diagnostik | Mencetak setiap symlink (`c_rehash` / `openssl rehash`) yang dibuat di `/etc/ssl/certs/` |

#### E. Analisis Keputusan Rekayasa
- **`/usr/local/share/ca-certificates/*.crt` vs. `/usr/share/ca-certificates/`:** `/usr/share/ca-certificates/` dimiliki oleh paket Debian `ca-certificates` (bundel Mozilla NSS) dan memerlukan pengeditan `/etc/ca-certificates.conf`. `/usr/local/share/ca-certificates/` dicadangkan untuk jangkar administrator lokal dan secara otomatis disertakan tanpa mengedit `/etc/ca-certificates.conf`.
- **`--fresh` vs. inkremental:** Mode inkremental mempertahankan symlink yang ada; `--fresh` menghapus `/etc/ssl/certs/` dan membuat ulang setiap symlink dan `ca-certificates.crt` dari awal—penting saat menghapus CA yang disusupi atau diganti namanya.

#### F. Semantik I/O
- **Masukan:** `/etc/ca-certificates.conf`, `/usr/share/ca-certificates/`, `/usr/local/share/ca-certificates/*.crt` (harus berkode PEM X.509 dengan `BEGIN CERTIFICATE`).
- **Output:** Baris ringkasan `N added, M removed; done.` hingga `stdout`.
- **Efek Samping:** Menulis `/etc/ssl/certs/ca-certificates.crt`, membuat symlink `/etc/ssl/certs/<name>.pem` dan `/etc/ssl/certs/<8-hex-hash>.0`.
- **Status Keluar:** `0` jika berhasil; bukan nol pada kegagalan tulis/izin.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
$ sudo update-ca-certificates
Updating certificates in /etc/ssl/certs...
1 added, 0 removed; done.
Running hooks in /etc/ca-certificates/update.d...
done.
```


#### H. Variasi & Contoh Kontra
- **Valid:** `sudo update-ca-certificates --fresh` (membersihkan pembangunan kembali setelah menghapus `.crt` yang basi).
- **Contoh tandingan (Perangkap Ekstensi `.pem`):** Menempatkan `/usr/local/share/ca-certificates/ca.pem` dan menjalankan `update-ca-certificates` akan menghasilkan output `0 added, 0 removed; done.` karena filter `find` skrip sangat cocok dengan `*.crt`.
- **Counterexample (DER Encoding):** Menempatkan file biner DER `.crt` menyebabkan kegagalan pengulangan `openssl` atau merusak `ca-certificates.crt`. Konversikan DER ke PEM terlebih dahulu dengan `openssl x509 -inform DER -in ca.der -out nusantara-ca.crt`.

#### I. Verifikasi & Pemecahan Masalah
- Verifikasi symlink dan hash: `ls -l /etc/ssl/certs/ | grep nusantara`
- Verifikasi sertifikat dalam bundel: `openssl verify /etc/ssl/certs/nusantara-ca.pem` (harus mencetak `OK`).
- Verifikasi hash subjek: `openssl x509 -in /usr/local/share/ca-certificates/nusantara-ca.crt -noout -hash`.

#### J. Penemuan & Transfer
- `man 8 update-ca-certificates`, `/usr/share/doc/ca-certificates/README.Debian`
- **Transfer Distro:** Khusus Debian/Ubuntu. Di RHEL/Rocky/AlmaLinux, tempatkan `.pem` atau `.crt` di `/etc/pki/ca-trust/source/anchors/` dan jalankan `sudo update-ca-trust extract` (target `/etc/pki/tls/certs/ca-bundle.crt`).

---

### 3.`openvpn`

#### A. Masalah & Motivasi
Dari `vmbr2=WAN` (`200.200.200.100/24`), `client.nusantara.id` tidak dapat merutekan ke subnet RFC 1918 pribadi (`10.0.2.0/24` DMZ, `10.0.1.0/24` INT). `openvpn` membuat terowongan Layer 3 yang diautentikasi dan terenkripsi (`tun0`) melalui UDP `1194`, menerima konfigurasi IP/rute/DNS dinamis dari `fw.nusantara.id`, dan memanggil skrip kait DNS.

#### B. Identitas Perintah
- **Biner:** `/usr/sbin/openvpn`
- **Paket:** `openvpn` (Debian `main`)
- **Upstream:** OpenVPN Inc. (OpenVPN 2.6 di Debian 12)

#### C. Tata Bahasa Sintaks

```text
openvpn --config <file> [--daemon [<progname>]] [--verb <0-11>] [--auth-user-pass [<file>]]
```


#### D. Penjelasan Token demi Token

```bash
sudo openvpn --config /etc/openvpn/client/client.ovpn
```


| Tanda | Peran | Penjelasan |
| :--- | :--- | :--- |
| `sudo` | Pembungkus hak istimewa | Diperlukan bagi `CAP_NET_ADMIN` untuk membuat `tun0`, menambahkan rute kernel, dan menjalankan hook `up`/`down` |
| `openvpn` | Daemon VPN/CLI | Menjalankan jabat tangan bidang kontrol TLS dan penerusan bidang data TUN kernel |
| `--config` | Pemilih konfigurasi | Menentukan file profil yang berisi arahan klien, TLS, auth, dan hook |
| `/etc/openvpn/client/client.ovpn` | Jalur profil | File konfigurasi klien; diuraikan sekali pada proses startup |

#### E. Analisis Keputusan Rekayasa
- **CLI Interaktif (`openvpn --config ...`) vs. `systemd` (`openvpn-client@client`):** Eksekusi interaktif mengalirkan jabat tangan TLS lengkap, opsi `PUSH_REPLY`, dan output skrip `up` langsung ke `stdout`, sehingga melakukan proses awal dan proses debug dengan segera. Setelah diverifikasi, `systemd` (`openvpn-client@client.service`) menyediakan restart otomatis jika terjadi kegagalan dan persistensi booting.
- **UDP `1194` vs. TCP `1194`:** UDP menghindari kehancuran TCP-over-TCP (pemblokiran head-of-line dan penumpukan pengatur waktu transmisi ulang secara eksponensial).

#### F. Semantik I/O
- **Input:** File konfigurasi `.ovpn`, sertifikat PEM CA, `/etc/openvpn/auth/user.txt`, perangkat karakter kernel `/dev/net/tun`.
- **Output:** Log kontrol/saluran data dengan stempel waktu ke `stdout`/`stderr` (atau `journald` di bawah `systemd`).
- **Efek Samping:** Membuat antarmuka kernel `tun0`, memasukkan rute melalui Netlink, mengeksekusi skrip `up` (`/etc/openvpn/update-resolv-conf`) dan `down` yang memodifikasi skrip `/etc/resolv.conf`.
- **Status Keluar:** `0` pada pematian bersih `SIGTERM`/`SIGINT`; `1` pada kesalahan sintaks konfigurasi, file hilang, atau kegagalan TLS/auth yang fatal.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
$ sudo openvpn --config /etc/openvpn/client/client.ovpn
...
2026-11-29 10:05:12 Peer Connection Initiated with [AF_INET]200.200.200.254:1194
2026-11-29 10:05:13 SENT CONTROL [fw.nusantara.id]: 'PUSH_REQUEST' (status=1)
2026-11-29 10:05:13 PUSH: Received control message: 'PUSH_REPLY,route 10.0.1.0 255.255.255.0,route 10.0.2.0 255.255.255.0,dhcp-option DNS 10.0.1.10,tun-ipv6,route-gateway 10.0.10.1,topology subnet,ifconfig 10.0.10.2 255.255.255.0'
2026-11-29 10:05:13 TUN/TAP device tun0 opened
2026-11-29 10:05:13 /etc/openvpn/update-resolv-conf tun0 1500 0 10.0.10.2 255.255.255.0 init
2026-11-29 10:05:13 Initialization Sequence Completed
```


#### H. Variasi & Contoh Kontra
- **Valid:** `sudo systemctl enable --now openvpn-client@client.service` (membutuhkan `client.conf` di `/etc/openvpn/client/`).
- **Contoh tandingan (`script-security 2` Hilang):** `openvpn` mencatat log `WARNING: External program may not be called unless '--script-security 2' or higher is enabled` dan melewati `update-resolv-conf`, sehingga DNS rusak.
- **Contoh tandingan (Berjalan tanpa `sudo`):** Gagal dengan `ERROR: Cannot ioctl TUNSETIFF tun: Operation not permitted (errno=1)`.

#### I. Verifikasi & Pemecahan Masalah
- `ip -4 addr show tun0` (harus menunjukkan `10.0.10.x/24`).
- `ip route show dev tun0` (harus menunjukkan `10.0.2.0/24` dan `10.0.1.0/24`).
- `AUTH_FAILED` -> centang `/etc/openvpn/auth/user.txt` untuk spasi tambahan/CRLF atau uji `ldapwhoami` di `fw.nusantara.id`.
- `TLS Error: TLS key negotiation failed to occur within 60 seconds` -> UDP `1194` diblokir pada rantai `vmbr2=WAN` atau `fw.nusantara.id` `nftables` `input`.

#### J. Penemuan & Transfer
- `man 8 openvpn`, `openvpn --help`, `/usr/share/doc/openvpn/`
- **Transfer Distro:** Baik keluarga Debian 12 dan RHEL menggunakan pembacaan `openvpn-client@<name>.service` `/etc/openvpn/client/<name>.conf` (perhatikan `.conf`, bukan `.ovpn`).

---

### 4.`curl`

#### A. Masalah & Motivasi
Membuka browser GUI mengaburkan kode status HTTP yang sebenarnya, pengalihan `Location`, IP DNS yang dipilih, dan langkah validasi sertifikat TLS. `curl` menyediakan verifikasi HTTP/TLS lapis demi lapis yang deterministik, dapat skrip, dari CLI—memungkinkan teknisi untuk membuktikan kepercayaan menyeluruh tanpa `-k` (`--insecure`).

#### B. Identitas Perintah
- **Biner:** `/usr/bin/curl`
- **Paket:** `curl` (ditautkan dengan `libcurl4` + OpenSSL 3 di Debian 12)
- **Hulu:** Daniel Stenberg (`curl.se`)

#### C. Tata Bahasa Sintaks

```text
curl [options] <URL>
```


#### D. Penjelasan Token demi Token

```bash
curl -fsS -I --resolve www.int.nusantara.id:443:10.0.2.10 https://www.int.nusantara.id
```


| Tanda | Peran | Penjelasan |
| :--- | :--- | :--- |
| `curl` | Klien HTTP/TLS | Melakukan pertukaran DNS, TCP, TLS, dan HTTP/1.1 atau HTTP/2 |
| `-f` (`--fail`) | Gerbang kesalahan HTTP | Menyebabkan `curl` keluar dari `22` di HTTP `4xx`/`5xx` alih-alih keluar dari `0` |
| `-s` (`--silent`) | Kemajuan yang tenang | Menekan pengukur kemajuan sehingga keluaran bersih untuk skrip/pipa |
| `-S` (`--show-error`) | Visibilitas kesalahan | Mengaktifkan kembali pesan kesalahan pada `stderr` meskipun `-s` aktif |
| `-I` (`--head`) | HTTP `HEAD` | Meminta header saja tanpa mengunduh isi respons |
| `--resolve host:port:ip` | Penggantian DNS | Memaksa `host:port` untuk terhubung ke `ip` sambil mempertahankan header SNI dan HTTP `Host` |
| `https://www.int.nusantara.id` | URL Sasaran | Menetapkan skema TLS (`443`) dan SNI/Host `www.int.nusantara.id` |

#### E. Analisis Keputusan Rekayasa
- **Jangan pernah menggunakan `-k` (`--insecure`):** Meneruskan `-k` akan menonaktifkan verifikasi rantai CA dan verifikasi nama host SAN, sehingga menutupi PKI yang rusak atau proxy jahat. Selalu perbaiki penyimpanan kepercayaan (`update-ca-certificates`) atau uji secara eksplisit dengan `--cacert /tmp/ca.pem`.
- **`--resolve` vs. `/etc/hosts`:** Pengeditan `/etc/hosts` mengubah status OS global dan dapat dilupakan; `--resolve` mengisolasi DNS dari TLS/HTTP untuk satu perintah tanpa efek samping.

#### F. Semantik I/O
- **Masukan:** URL, `/etc/ssl/certs/ca-certificates.crt` (paket CA default), `/etc/resolv.conf` (kecuali `--resolve` digunakan).
- **Output:** Header/isi respons ke `stdout`; jejak TLS/HTTP verbose (`-v`) dan kesalahan (`-S`) ke `stderr`.
- **Efek Samping:** Tidak ada untuk `GET`/`HEAD`.
- **Status Keluar:** `0` sukses; `6` tidak dapat menyelesaikan host; `7` gagal terhubung; `22` HTTP >= 400 (dengan `-f`); Masalah sertifikat SSL `60` (ketidakcocokan CA atau SAN yang tidak dipercaya).

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
$ curl -fsS -I https://www.int.nusantara.id
HTTP/2 200
server: nginx
content-type: text/html
```


#### H. Variasi & Contoh Kontra
- **Valid (Lacak Jabat Tangan TLS):** `curl -vI https://int-mail.nusantara.id 2>&1 | grep -E 'SSL|subject|issuer|HTTP/'`
- **Contoh tandingan (`-f` Hilang):** `curl -sI https://www.int.nusantara.id` keluar dari `0` meskipun HAProxy mengembalikan `HTTP/1.1 503 Service Unavailable`, menyebabkan skrip naif melaporkan `PASS` palsu.
- **Contoh tandingan (Menggunakan IP di URL):** `curl https://10.0.2.10` gagal dengan `curl: (60) SSL: no alternative certificate subject name matches target host name '10.0.2.10'` dan merusak HAProxy SNI/Host ACL. Gunakan `--resolve` sebagai gantinya.

#### I. Verifikasi & Pemecahan Masalah
- Keluar dari `6`: DNS rusak (`cat /etc/resolv.conf`, `dig @10.0.1.10 ...`).
- Keluar dari `7`: Perutean atau penurunan `nftables` (`ip route get 10.0.2.10`, `nc -zv 10.0.2.10 443`).
- Keluar dari `60`: CA Tidak Tepercaya (`update-ca-certificates`) atau ketidakcocokan SAN (`openssl s_client -connect ...`).

#### J. Penemuan & Transfer
-`man 1 curl`, `curl --help all`, `curl --version`
- **Transfer Distro:** CLI identik di Debian dan RHEL (keduanya menggunakan OpenSSL pada rilis saat ini).

---

## H. Anatomi Konfigurasi

### 1. `/etc/sudoers` & `/etc/sudoers.d/boaz`
#### Anatomi Tingkat Karakter

```text
boaz ALL=(ALL) NOPASSWD: ALL\n
^    ^  ^^   ^ ^       ^ ^  ^
|    |  ||   | |       | |  +-- Mandatory trailing LF (\x0a)
|    |  ||   | |       | +----- Cmnd_List: ALL binaries permitted
|    |  ||   | |       +------- Space (\x20) separator
|    |  ||   | +--------------- Tag_Spec: NOPASSWD: (colon is mandatory)
|    |  ||   +----------------- Runas_List: (ALL) target users (optional :group)
|    |  |+--------------------- Assignment '=' with no spaces required
|    |  +---------------------- Host_List: ALL hostnames
|    +------------------------- Space/Tab delimiter
+------------------------------ User_List: literal username (or %group)
```

- **Penghentian Jalur:** Harus diakhiri dengan Unix LF (`\n`, `0x0A`). Baris baru atau Windows CRLF (`\r\n`) yang hilang menyebabkan kesalahan sintaksis pada parser yang ketat.
- **Karakter Nama File:** `/etc/sudoers` diakhiri dengan `#includedir /etc/sudoers.d` (catatan: `#` ini adalah arahan, **bukan** komentar!). `sudo` mengabaikan file apa pun di `/etc/sudoers.d/` yang berisi `.` (mis., `boaz.conf`) atau diakhiri dengan `~`.

#### Anatomi Tingkat Semantik
- **Evaluasi:** Diurai dari atas ke bawah pada **setiap** pemanggilan `sudo` (tidak ada pemuatan ulang daemon). Aturan pencocokan terakhir menang.
- **Izin:** Mode **harus** `0440` (`-r--r-----`) dimiliki oleh `root:root`. File yang dapat ditulis menyebabkan `sudo` gagal ditutup.
- **Validasi:** `sudo visudo -c -f /etc/sudoers.d/boaz`.

---

### 2.`/etc/openvpn/client/client.ovpn`
#### Anatomi Tingkat Karakter
- **Komentar:** Baris yang diawali dengan `#` atau `;` adalah komentar. Komentar `#` sebaris setelah argumen direktif **tidak** dihapus secara universal oleh OpenVPN—selalu letakkan komentar di barisnya sendiri.
- **Pembatas:** Spasi (spasi/tab) memisahkan arahan dari argumen. Jalur dengan spasi harus diberi tanda kutip ganda (`"..."`); jalur standar tidak memiliki tanda kutip.
- **Akhir Baris:** Unix LF (`\n`).

#### Anatomi Tingkat Semantik
| Petunjuk | Tipe Data | Cakupan & Perilaku Semantik |
| :--- | :--- | :--- |
| `client` | Tandai makro | Diperluas ke `tls-client` + `pull` (menerima rute yang didorong dan `dhcp-option` dari server) |
| `dev tun` | Kata kunci | Membuka terowongan IP Lapisan 3 `/dev/net/tun` |
| `proto udp` | Kata kunci | Memilih transportasi UDP (menghindari runtuhnya kemacetan TCP-over-TCP) |
| `remote 200.200.200.254 1194` | `<IP/host> <port>` | Targetkan IP WAN `fw.nusantara.id` (`vmbr2=WAN`) dan port UDP |
| `ca /usr/local/share/ca-certificates/nusantara-ca.crt` | `<filepath>` | Menjangkarkan verifikasi sertifikasi server OpenVPN ke Nusantara Root CA |
| `remote-cert-tls server` | Kata kunci | Menerapkan X.509 `Extended Key Usage = TLS Web Server Authentication`; memblokir MITM menggunakan sertifikat klien lain |
| `tls-version-min 1.2` | Rangkaian versi | Menolak jabat tangan TLS 1.0/1.1 yang tidak berlaku lagi |
| `data-ciphers AES-256-GCM:AES-128-GCM:CHACHA20-POLY1305` | Daftar yang dibatasi titik dua | Daftar negosiasi sandi AEAD untuk paket saluran data |
| `auth-user-pass /etc/openvpn/auth/user.txt` | `<filepath>` | Menyediakan nama pengguna/kata sandi ke server plugin PAM/LDAP |
| `auth-nocache` | Bendera | Nol kata sandi yang di-cache di OpenVPN RAM segera setelah otentikasi |
| `script-security 2` | Bilangan Bulat (`0`–`3`) | Level `2` memungkinkan eksekusi skrip shell `up` dan `down` bawaan/pengguna |
| `up /etc/openvpn/update-resolv-conf` | `<command>` | Dipanggil ketika `tun0` muncul; membaca `foreign_option_*` env vars untuk menyuntikkan `10.0.1.10` |
| `down /etc/openvpn/update-resolv-conf` | `<command>` | Dipanggil pada pembongkaran terowongan untuk memulihkan `/etc/resolv.conf` pra-VPN |

- **Perilaku Muat Ulang:** Diuraikan **hanya saat proses dimulai** (`systemctl restart openvpn-client@client` diperlukan setelah pengeditan).

---

### 3.`/etc/openvpn/auth/user.txt`
#### Anatomi Tingkat Karakter

```text
boaz\n
Skill39!\n
```

- **Baris 1:** LDAP Tepat `uid` (`boaz`), diikuti langsung oleh LF (`0x0A`). Tidak ada spasi awal/akhir (`0x20`).
- **Baris 2:** Kata sandi persis (`Skill39!`), diikuti oleh LF (`0x0A`). **Jangan mengutip** kata sandinya—OpenVPN memperlakukan tanda kutip sebagai karakter kata sandi literal.
- **CRLF Trap:** Jika dibuat di Windows, `\r` (`0x0D`) menjadi karakter terakhir nama pengguna/kata sandi sehingga menyebabkan `AUTH_FAILED`. Verifikasi dengan `cat -A /etc/openvpn/auth/user.txt` (harus menampilkan `boaz$` dan `Skill39!$` tanpa `^M` atau spasi tambahan).

#### Anatomi Tingkat Semantik
- **Izin:** `0600` (`-rw-------`), dimiliki oleh `root:root`, di dalam `/etc/openvpn/auth` (`0750`). OpenVPN memperingatkan atau menolak file autentikasi yang dapat dibaca dunia.

##### Bedah Rekayasa Direktif Demi Direktif (`client.ovpn` & `/etc/sudoers.d/boaz`)

1. **`boaz ALL=(ALL) NOPASSWD: ALL` (dalam `/etc/sudoers.d/boaz`)**
   - **Apa yang dikontrol:** Delegasi hak istimewa administratif untuk akun pengguna klien.
   - **Rincian tata bahasa:**
     - `boaz`: Akun pengguna Linux lokal yang diberikan otoritas sudo.
     - `ALL`: Nama host yang diizinkan di mana aturan ini berlaku (semua host).
     - `(ALL)`: Identitas pengguna target yang dapat ditiru oleh `boaz`.
     - `NOPASSWD:`: Menonaktifkan verifikasi kata sandi sudo interaktif untuk aturan ini.
     - `ALL`: Daftar perintah yang diizinkan (akses tak terbatas ke semua file eksekusi biner).
   - **Aturan Parser Ketat:** File harus diakhiri dengan baris baru Unix LF tunggal (`\n`), tidak boleh mengandung tanda titik (`.`) pada nama filenya (`boaz`, jangan pernah `boaz.conf`), dan harus memiliki mode file `0440` yang dimiliki oleh `root:root`.

2. **`client` & `dev tun` & `proto udp` (dalam `client.ovpn`)**
   - **Apa yang dikontrol:** Peran tunnel, driver antarmuka, dan protokol transport.
   - **Makro `client`:** Memperluas ke `tls-client` dan `pull`, menandakan bahwa node ini beroperasi sebagai klien dan akan meminta opsi perutean dan DNS yang didorong dari gateway.
   - **`proto udp`:** UDP menghilangkan spiral kematian transmisi ulang TCP bertingkat (TCP-over-TCP meltdown) ketika membuat tunnel aplikasi TCP melalui VPN.

3. **`remote 200.200.200.254 1194`**
   - **Apa yang dikontrol:** Alamat IP target dan port dari gateway VPN Nusantara (`fw.nusantara.id`).
   - **Persyaratan perutean:** Klien harus mencapai `200.200.200.254` melalui antarmuka fisik WAN (`vmbr2`), BUKAN melalui tunnel itu sendiri.

4. **`ca /usr/local/share/ca-certificates/nusantara-ca.crt` & `remote-cert-tls server`**
   - **Apa yang dikontrol:** Autentikasi kriptografis gateway.
   - **Pertahanan MITM:** `remote-cert-tls server` secara ketat memberlakukan penggunaan kunci lanjutan TLS Web Server Authentication RFC 3280 (`serverAuth`) pada sertifikat jarak jauh. Jika klien lain mencoba melakukan serangan man-in-the-middle menggunakan sertifikat klien valid mereka, jabat tangan akan langsung ditolak!

5. **`auth-user-pass /etc/openvpn/auth/user.txt` & `auth-nocache`**
   - **Apa yang dikontrol:** Kredensial otomatis untuk autentikasi direktori PAM/LDAP.
   - **Mekanisme keamanan:** OpenVPN membaca nama pengguna dan kata sandi saat startup. `auth-nocache` segera menghapus kata sandi teks biasa dari memori setelah autentikasi selesai.

6. **`script-security 2` & `up /etc/openvpn/update-resolv-conf`**
   - **Apa yang dikontrol:** Injeksi server nama DNS internal otomatis.
   - **Mekanika operasional:** Ketika tunnel berstatus UP, OpenVPN menjalankan skrip untuk mengurai `dhcp-option DNS 10.0.1.10` dan `dhcp-option DOMAIN nusantara.id` yang didorong, menambahkannya ke awal `/etc/resolv.conf`. Ketika tunnel berstatus DOWN, skrip memulihkan server nama semula.

---

#### Variasi Bermakna & Pemecahan Masalah

- **Menguji Autentikasi Interaktif:** Jika `user.txt` gagal, jalankan OpenVPN hanya dengan `auth-user-pass` untuk meminta input secara interaktif pada stdin.
- **Memvalidasi Sintaksis Sudoers:** Selalu uji dengan `visudo -c -f /etc/sudoers.d/boaz`.

| Pola Kesalahan Konfigurasi | Jenis Kegagalan | Error / Gejala Diagnostik yang Teramati | Akar Masalah & Perbaikan Tepat |
| :--- | :--- | :--- | :--- |
| File Sudoers mengandung titik (`boaz.conf`) | Aturan Diabaikan | `boaz is not in the sudoers file. This incident will be reported.` | Sudo mengabaikan nama file yang mengandung titik di `/etc/sudoers.d/`. Perbaikan: Ganti nama menjadi `/etc/sudoers.d/boaz`. |
| Izin file sudoers dapat ditulis (`0644`) | Penguncian Sudo | `sudo: /etc/sudoers.d/boaz is world writable; no valid sudoers sources found` | Izin yang tidak aman menyebabkan sudo gagal menutup (fail closed). Perbaikan: `chmod 0440 /etc/sudoers.d/boaz`. |
| Windows CRLF dalam `user.txt` | Kegagalan Autentikasi | `AUTH_FAILED` di log klien meskipun kata sandi yang diketik benar. | Karakter tersembunyi `\r` (carriage return) diurai sebagai bagian dari nama pengguna/kata sandi. Perbaikan: `dos2unix /etc/openvpn/auth/user.txt`. |
| Sertifikat gateway kehilangan `serverAuth` | Kegagalan Verifikasi TLS | `Certificate does not have key usage extension required for serverAuth` | Sertifikat leaf dibuat tanpa profil server. Perbaikan: Terbitkan ulang sertifikat gateway dengan `extendedKeyUsage = serverAuth`. |

---

## I. Matriks Verifikasi

Jalankan semua pemeriksaan sebagai `boaz` di `client.nusantara.id` saat OpenVPN terhubung:

| Periksa | Perintah | Kriteria Keluaran/Lulus yang Diharapkan |
| :--- | :--- | :--- |
| **Pengguna & Sudo** | `id boaz && sudo -n whoami` | `uid=... (boaz) ... sudo` dan `root` tanpa perintah kata sandi |
| **CA Kepercayaan** | `ls -l /etc/ssl/certs/ \| grep nusantara` | Tautan Sim `nusantara-ca.pem -> /usr/local/share/ca-certificates/nusantara-ca.crt` |
| **Antarmuka VPN** | `ip -4 addr show tun0` | `inet 10.0.10.x/24` (atau rekan `/32`) menyatakan `UP` / `UNKNOWN` |
| **Rute VPN** | `ip route \| grep -E '10\.0\.(1\|2)\.0/24'` | Baik `10.0.2.0/24` dan `10.0.1.0/24` mengarahkan `dev tun0` |
| **DNS Pasca-VPN** | `cat /etc/resolv.conf` (atau `resolvectl status tun0`) | `nameserver 10.0.1.10` aktif |
| **Resolusi DNS** | `dig +short www.int.nusantara.id int-mail.nusantara.id` | Memutuskan ke DMZ/INT IP melalui `10.0.1.10` |
| **Ping INT/DMZ** | `ping -c 2 10.0.1.10 && ping -c 2 10.0.1.10` | `0% packet loss` ke DMZ (`vmbr4=DMZ`) dan INT (`vmbr3=INT`) |
| **HTTPS DMZ** | `curl -fsS -I https://www.nusantara.id \| head -n 5` | `HTTP/2 200` (atau `HTTP/1.1 200 OK`), nol bendera `-k` |
| **HTTPS INT** | `curl -fsS -I https://www.int.nusantara.id \| head -n 5` | `HTTP/2 200`, rantai TLS yang valid |
| **HTTPS Roundcube** | `curl -fsSL https://int-mail.nusantara.id \| grep -i roundcube` | HTML login Roundcube dikembalikan melalui TLS |
| **Otentikasi Roundcube** | Browser / `curl` POST login sebagai `boaz@nusantara.id` | Sesi IMAP berhasil, Kotak masuk ditampilkan |

---

## J. Mode Kegagalan Umum

1. **`ca.pem` disalin tanpa ekstensi `.crt`:** `update-ca-certificates` secara diam-diam mengabaikan file `.pem` di `/usr/local/share/ca-certificates/`, sehingga menghasilkan `curl: (60)`.
2. **OpenVPN terhubung, tetapi `www.int.nusantara.id` mengembalikan `NXDOMAIN`:** `script-security 2` atau `up /etc/openvpn/update-resolv-conf` hilang, atau `openresolv` tidak diinstal.
3. **`AUTH_FAILED` dari OpenVPN:** `/etc/openvpn/auth/user.txt` memiliki spasi tambahan, Windows CRLF (`\r\n`), atau `boaz` tidak ada / memiliki kata sandi berbeda di OpenLDAP.
4. **Terowongan naik, `10.0.1.10` tidak dapat dijangkau:** `fw.nusantara.id` tidak memiliki `ip_forward=1`, `nftables` `forward` penurunan rantai `tun0 -> vmbr3=INT`, atau `client.ovpn` tidak memiliki rute dorong.

---

## K. Lab Injeksi Kesalahan & Pemecahan Masalah

### Latihan Lab: Diagnosis DNS Pasca-VPN & Kegagalan Kepercayaan
1. **Inject Fault:** Pada `client.nusantara.id`, beri komentar `up /etc/openvpn/update-resolv-conf` di `/etc/openvpn/client/client.ovpn` dan ganti nama `/usr/local/share/ca-certificates/nusantara-ca.crt` menjadi `.pem`, lalu jalankan `sudo update-ca-certificates --fresh` dan mulai ulang OpenVPN.
2. **Amati Gejalanya:**
   - `ip route` menunjukkan `10.0.1.0/24 dev tun0`, dan `ping 10.0.1.10` berhasil.
   - `dig www.int.nusantara.id` mengembalikan `NXDOMAIN` (atau `SERVFAIL`).
   - `curl --resolve www.nusantara.id:443:10.0.2.10 https://www.nusantara.id` gagal dengan `curl: (60) SSL certificate problem: unable to get local issuer certificate`.
3. **Isolasi & Remediasi:**
   - Centang `/etc/resolv.conf` -> `10.0.1.10` hilang. Aktifkan kembali hook `up`/`down` dan mulai ulang OpenVPN.
   - Cek `/etc/ssl/certs/ca-certificates.crt` -> Nusantara CA yang hilang. Ganti nama menjadi `.crt` dan jalankan `sudo update-ca-certificates`.
4. **Verifikasi:** Jalankan kembali Matriks Verifikasi Bagian I secara lengkap.

---

## L. Pengerasan Keamanan

1. **Perlindungan File Kredensial:** `/etc/openvpn/auth/user.txt` harus `0600` (`root:root`). Jangan pernah menyimpan kredensial di `/tmp` atau direktori home yang dapat dibaca dunia. Gunakan `auth-nocache` di `client.ovpn`.
2. **Pencegahan MITM:** Selalu sertakan `remote-cert-tls server` sehingga sertifikat klien yang disusupi tidak dapat meniru identitas server OpenVPN.
3. **Sudo Auditing:** Lingkup `boaz` di `/etc/sudoers.d/boaz` dengan `Defaults logfile="/var/log/sudo.log"` di lingkungan produksi; `NOPASSWD: ALL` digunakan di sini hanya untuk kenyamanan otomatisasi laboratorium.
4. **Jangan Pernah Menggunakan `curl -k` dalam Verifikasi:** Melewati verifikasi TLS menutupi rantai CA yang rusak atau proxy jahat.

---

## M. Kesiapan Otomatisasi

Setiap langkah manual pada `client.nusantara.id` dipetakan langsung ke tugas-tugas idempoten yang mungkin (dibahas dalam M14/M16):
- `ansible.builtin.user` (`boaz`, `groups: sudo`) + `ansible.builtin.copy` (`/etc/sudoers.d/boaz`, `mode: '0440'`, `validate: 'visudo -cf %s'`).
- `ansible.builtin.copy` (`ca.pem` -> `/usr/local/share/ca-certificates/nusantara-ca.crt`) dengan pengendali `update-ca-certificates`.
-`ansible.builtin.template` (`/etc/openvpn/client/client.conf`) + `ansible.builtin.systemd` (`openvpn-client@client`).

---

## N. Kriteria Penyelesaian

Milestone 15 selesai ketika:
- [ ] `boaz` ada, diautentikasi dengan `Skill39!`, dan telah memvalidasi `sudo` tanpa kata sandi.
- [ ] `nusantara-ca.crt` diinstal dan `update-ca-certificates` keluar dari `0` dengan CA ada di `/etc/ssl/certs/ca-certificates.crt`.
- [ ] `openvpn` terhubung dengan rapi (`Initialization Sequence Completed`) menggunakan `/etc/openvpn/auth/user.txt`.
- [ ] `tun0` merutekan `10.0.2.0/24` dan `10.0.1.0/24`, dan `10.0.1.10` adalah penyelesai DNS yang aktif.
- [ ] `https://www.nusantara.id`, `https://www.int.nusantara.id`, dan `https://int-mail.nusantara.id` (Roundcube) semuanya berhasil tanpa peringatan TLS.

---

## O. Pertanyaan Pos Pemeriksaan

1. Mengapa `update-ca-certificates` mengabaikan `/usr/local/share/ca-certificates/ca.pem` di Debian 12?
2. Apa risiko keamanan jika `remote-cert-tls server` dihilangkan di `client.ovpn`?
3. Jelaskan mengapa `ping 10.0.1.10` bisa berhasil melalui OpenVPN sementara `curl https://www.int.nusantara.id` masih gagal dengan `Could not resolve host`.
4. Mengapa `visudo -c -f /etc/sudoers.d/boaz` wajib dilakukan sebelum mengakhiri sesi root, dan mengapa `/etc/sudoers.d/boaz.conf` diabaikan secara diam-diam?

---

## P. Bacaan Lebih Lanjut

- Manual Referensi OpenVPN 2.6 (`man 8 openvpn`, [community.openvpn.net](https://openvpn.net/community-resources/reference-manual-for-openvpn-2-6/))
- Debian `update-ca-certificates(8)` dan `ca-certificates` README (`/usr/share/doc/ca-certificates/README.Debian`)
- Halaman manual Linux `sudoers(5)` dan `visudo(8)`
- RFC 5280 — Sertifikat Infrastruktur Kunci Publik Internet X.509 dan Profil CRL
- RFC 8446 — Protokol Keamanan Lapisan Transportasi (TLS) Versi 1.3
