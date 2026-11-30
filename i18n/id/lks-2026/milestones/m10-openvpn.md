---
i18n:
  source: lks-2026/milestones/m10-openvpn.md
  source_hash: a8dd15f3f156
  status: translated
---

# Tonggak Pencapaian 10: OpenVPN VPN Akses Jarak Jauh (`fw`)

**Lagu:** Jalur Pembelajaran Teknik Linier LKS 2026  
**OS Utama:** Debian 12 (Bookworm)  
**Host Sasaran:** `fw.nusantara.id` (`vmbr2=WAN 200.200.200.254`, `vmbr3=INT 10.0.1.254`, `vmbr4=DMZ 10.0.2.254`, `VPN 10.0.10.0/24`)  
**Prasyarat:** Milestone 09 (`nftables` mengizinkan UDP `1194` di `input` dan `tun0` → `INT`/`DMZ` di `forward`), Nusantara Root CA

---

## A. Tujuan Pembelajaran

Pada akhir pencapaian ini, Anda akan dapat:

1. Terapkan server **OpenVPN** dalam mode **TUN** yang dirutekan L3 (`dev tun`) yang mendengarkan **UDP `1194`** di `fw.nusantara.id`.
2. Konfigurasikan subnet terowongan VPN `10.0.10.0/24` menggunakan sertifikat server yang ditandatangani oleh **Nusantara Root CA** dan pengerasan saluran kontrol `tls-crypt`.
3. Integrasikan autentikasi Linux **PAM** (`openvpn-plugin-auth-pam.so`) sehingga pengguna sistem `boaz` mengautentikasi dengan kredensial akun Linux mereka.
4. Dorong rute terowongan terpisah untuk `INT` (`10.0.1.0/24`, `vmbr3`) dan `DMZ` (`10.0.2.0/24`, `vmbr4`) ditambah DNS internal (`10.0.1.10`) ke klien yang terhubung.
5. Buat profil klien mandiri (`boaz.ovpn`), sambungkan dari klien WAN, dan verifikasi resolusi DNS ujung ke ujung dan akses HTTPS ke `web-lb.nusantara.id`.

---

## B.Prasyarat

| Persyaratan | Perintah Verifikasi | Keadaan yang Diharapkan |
| :--- | :--- | :--- |
| Penerusan IPv4 diaktifkan | `sysctl net.ipv4.ip_forward` | `net.ipv4.ip_forward = 1` |
| `nftables` memungkinkan UDP `1194` | `sudo nft list chain inet filter input \| grep 1194` | `iifname "eth0" udp dport 1194 accept` |
| `nftables` mengizinkan `tun0` → `INT`/`DMZ` | `sudo nft list chain inet filter forward \| grep tun0` | `iifname "tun0" ip saddr 10.0.10.0/24 oifname ... accept` |
| Nusantara Root CA & sertifikat server | `openssl x509 -in /etc/openvpn/server/fw.crt -noout -issuer -subject` | Penerbit = Nusantara Root CA; Subyek CN = `fw.nusantara.id` |
| Pengguna sistem `boaz` ada | `id boaz` | Pengguna `boaz` hadir dengan kata sandi yang valid |

---

## C. Topologi & Lingkup Pengalamatan

### Model Mental Progresif: Fungsi Sebenarnya dari VPN yang Dirutekan
1. **Level 1 (Tunneling):** Laptop jarak jauh pada WAN yang tidak tepercaya (`200.200.200.x`) tidak dapat merutekan alamat RFC 1918 (`10.0.1.0/24`, `10.0.2.0/24`) melalui internet publik. OpenVPN membungkus setiap paket IP pribadi di dalam datagram UDP terenkripsi yang ditujukan ke `200.200.200.254:1194`.
2. **Level 2 (Antarmuka Virtual L3):** Pada klien dan server (`fw.nusantara.id`), kernel membuat antarmuka jaringan Lapisan 3 virtual (`tun0`) yang terlihat seperti NIC fisik ke tabel perutean IP, kecuali "kabel"-nya adalah daemon OpenVPN ruang pengguna.
3. **Level 3 (Firewall & Integrasi Zona):** `fw.nusantara.id` berada di batas empat jembatan Proxmox: `vmbr1=MGMT`, `vmbr2=WAN`, `vmbr3=INT`, dan `vmbr4=DMZ`. Lalu lintas yang keluar dari `tun0` (`10.0.10.0/24`) memasuki hook kernel Linux `forward` dan diatur oleh mesin kebijakan `nftables` yang sama persis dengan antarmuka fisik—mengizinkan `tun0` → `INT`/`DMZ` sambil memblokir pergerakan lateral yang tidak sah ke `MGMT` (`vmbr1`).

Klien jarak jauh `boaz` di `vmbr2=WAN` (`200.200.200.x`) membuat terowongan UDP `1194` terenkripsi ke `fw.nusantara.id` (`200.200.200.254`). Setelah diautentikasi, `fw` memberikan `boaz` IP dari `10.0.10.0/24` (misalnya, `10.0.10.2`) pada `tun0` dan mendorong rute ke `INT` (`vmbr3`) dan `DMZ` (`vmbr4`).

```mermaid
flowchart LR
    BOAZ["Client: boaz<br/>vmbr2=WAN 200.200.200.x<br/>tun0: 10.0.10.2"] <-->|"Encrypted UDP :1194<br/>(TLS + tls-crypt + PAM)"| FW["fw.nusantara.id<br/>vmbr2=WAN: 200.200.200.254<br/>tun0: 10.0.10.1"]
    FW -->|"10.0.10.0/24 -> vmbr3=INT<br/>(nftables forward accept)"| INT["vmbr3=INT (10.0.1.0/24)<br/>dns: 10.0.1.10"]
    FW -->|"10.0.10.0/24 -> vmbr4=DMZ<br/>(nftables forward accept)"| DMZ["vmbr4=DMZ (10.0.2.0/24)<br/>web-lb: 10.0.2.10"]
```


---

## D. Penalaran Arsitektur & Desain

### Rekayasa Trade-Off 1: `dev tun` (L3 Dirutekan) vs. `dev tap` (L2 Bridged)
| Dimensi | `dev tun` (Layer 3 Dirutekan — **Terpilih**) | `dev tap` (Layer 2 Dijembatani) |
| :--- | :--- | :--- |
| **Unit Terenkapsulasi** | Paket IPv4/IPv6 mentah | Bingkai Ethernet penuh (header MAC + ARP + siaran) |
| **Overhead WAN** | Lebih rendah (~14+ byte disimpan per frame; tidak ada obrolan siaran) | Tinggi (siaran ARP, NetBIOS, mDNS membanjiri terowongan) |
| **Penerapan Firewall** | Bersihkan batas perutean L3 antara `tun0` dan `vmbr3`/`vmbr4` | Klien yang dijembatani berbagi domain siaran LAN; lebih sulit untuk diisolasi |
| **Dukungan OS Seluler** | Didukung secara asli di Linux, Windows, macOS, Android, iOS | Diblokir di iOS/Android tanpa root |
| **Kapan Memilih** | Akses jarak jauh dan perutean IP situs-ke-situs | Protokol non-IP lama atau detak jantung cluster khusus L2 |

### Rekayasa Trade-Off 2: Terowongan Terpisah (`push "route ..."`) vs. Terowongan Penuh (`redirect-gateway`)
- **Split Tunneling (Terpilih):** Hanya mendorong `10.0.1.0/24` dan `10.0.2.0/24` memastikan hanya lalu lintas `INT`/`DMZ` perusahaan yang melintasi `fw.nusantara.id`, menjaga bandwidth WAN klien dan mencegah `fw` menjadi penghambat Hairpin NAT untuk penjelajahan internet umum. Mendorong `dhcp-option DNS 10.0.1.10` memungkinkan `boaz` menyelesaikan catatan internal `*.nusantara.id`.
- **Terowongan Penuh (`push "redirect-gateway def1"`):** Memaksa *semua* lalu lintas klien (termasuk penjelajahan web publik) melalui `fw.nusantara.id` dan memerlukan SNAT/penyamaran di `vmbr2=WAN`. Sesuai untuk Wi-Fi publik yang tidak tepercaya, tidak diperlukan untuk akses terpisah perusahaan.

### Rekayasa Trade-Off 3: Otentikasi PAM vs. Sertifikat X.509 Klien Per Pengguna
- **Sertifikat Server + PAM (`verify-client-cert none` + `openvpn-plugin-auth-pam.so`) — Terpilih:** Memverifikasi identitas server melalui Nusantara Root CA sambil mengautentikasi `boaz` terhadap akun PAM Linux mereka (`/etc/shadow`). Menghilangkan penerbitan sertifikat per pengguna/manajemen CRL di laboratorium kecil.
- **Mutual TLS (Sertifikat Klien + PAM Opsional):** Identitas kriptografi terkuat (memerlukan kepemilikan kunci pribadi *plus* kata sandi), ideal untuk penerapan produksi tanpa kepercayaan di mana pencabutan CRL dilakukan secara otomatis.

### Rekayasa Trade-Off 4: `tls-crypt` vs. `tls-auth` vs. TLS Biasa
- **`tls-crypt` (Terpilih):** Keduanya mengenkripsi *dan* HMAC mengautentikasi setiap paket saluran kontrol OpenVPN dengan kunci statis 2048-bit yang dibagikan sebelumnya (`ta.key`). Menyembunyikan metadata jabat tangan TLS (bahkan subjek sertifikat) dari pengamat pasif dan menghapus pemindaian port UDP yang tidak diautentikasi sebelum OpenSSL mengalokasikan status.
- **`tls-auth`:** Mengautentikasi paket kontrol (HMAC) tanpa mengenkripsinya.
- **TLS Biasa:** Mengekspos OpenVPN pada DoS jabat tangan dan sidik jari TLS yang tidak diautentikasi.

---

## E. Protokol & Mekanika Kernel

1. **Saluran Kontrol (TLS melalui UDP `1194`):** OpenVPN menggabungkan jabat tangan TLS 1.2/1.3 di dalam lapisan pembingkaian UDP miliknya yang andal (`P_CONTROL_HARD_RESET_CLIENT_V2`, `P_CONTROL_V1`). Dengan `tls-crypt`, setiap paket kontrol dienkripsi dan diautentikasi dengan `ta.key`, menghapus paket UDP yang tidak diautentikasi bahkan sebelum TLS dimulai.
2. **Verifikasi PAM:** Saat klien mengirimkan kredensial `PUSH_REQUEST` (`boaz` + kata sandi), OpenVPN memanggil `openvpn-plugin-auth-pam.so`, yang membagi proses pembantu untuk memanggil `pam_authenticate()` terhadap `/etc/pam.d/login` (membaca `/etc/shadow`).
3. **Jalur Kernel Antarmuka TUN (`tun0`):**
   ```text
   WAN NIC (vmbr2) -> Kernel UDP :1194 -> Dekripsi ruang pengguna OpenVPN
     -> tulis() ke /dev/net/tun (IFF_TUN | IFF_NO_PI)
     -> Kernel menyuntikkan paket IP sebagai masuknya di tun0
     -> Kait maju Netfilter/nftables (tun0 -> vmbr3/vmbr4)
     -> Pencarian tabel perutean -> Egress ke INT (10.0.1.x) atau DMZ (10.0.2.x)
   ```
4. **Data Channel Cipher:** OpenVPN 2.6 di Debian 12 menegosiasikan `AES-256-GCM` atau `CHACHA20-POLY1305` melalui `data-ciphers` (AEAD memberikan kerahasiaan + integritas dalam satu pass, menggantikan `AES-256-CBC` + `SHA1` yang lama).

---

## F. Paket, Layanan, dan Tata Letak File

| Jalur / Satuan | Tujuan | Pemilik / Modus |
| :--- | :--- | :--- |
| `/usr/sbin/openvpn` | Biner daemon OpenVPN 2.6 | `root:root` `0755` |
| `/lib/systemd/system/openvpn-server@.service` | Unit sistem templat (`openvpn-server@server.service`) | `root:root` `0644` |
| `/etc/openvpn/server/server.conf` | Konfigurasi server untuk `openvpn-server@server` | `root:root` `0640` |
| `/etc/openvpn/server/ca.crt` | Sertifikat CA Root Nusantara | `root:root` `0644` |
| `/etc/openvpn/server/fw.crt` | Sertifikat server `fw.nusantara.id` (ditandatangani oleh Nusantara Root CA) | `root:root` `0644` |
| `/etc/openvpn/server/fw.key` | Kunci pribadi server `fw.nusantara.id` | `root:root` `0600` |
| `/etc/openvpn/server/ta.key` | Kunci statis `tls-crypt` | `root:root` `0600` |
| `/usr/lib/x86_64-linux-gnu/openvpn/plugins/openvpn-plugin-auth-pam.so` | Plugin otentikasi PAM (jalur Debian 12 `amd64`) | `root:root` `0644` |
| `/var/log/openvpn/openvpn-status.log` | Klien yang terhubung & tabel IP virtual | `root:adm` `0640` |
| `/etc/openvpn/client/boaz.ovpn` | Profil klien yang dihasilkan untuk `boaz` | `root:root` `0600` |

---

## G. Anatomi Komando

Bagian ini membedah alur kerja OpenVPN CLI utama menggunakan **10 bagian Pedagogi Perintah (A–J)**.

### Perintah 1: `openvpn --genkey secret /etc/openvpn/server/ta.key`

#### A. Masalah & Motivasi
Mengekspos port UDP `1194` di `vmbr2=WAN` mengundang pemindai port yang tidak diautentikasi dan banjir DoS jabat tangan TLS. Bahkan sebelum OpenVPN memulai jabat tangan TLS, kita memerlukan kunci simetris 2048-bit bersama (`ta.key`) sehingga `fw.nusantara.id` dapat secara kriptografis menghapus paket UDP apa pun yang tidak memiliki tag HMAC `tls-crypt` yang valid.

#### B. Identitas Perintah
- **Biner:** `/usr/sbin/openvpn` (paket `openvpn` 2.6.x di Debian 12)
- **Peran:** Mode pembuatan kunci biner OpenVPN (segera keluar setelah menulis kunci; tidak memulai daemon terowongan).

#### C. Tata Bahasa Sintaks

```text
openvpn --genkey <key-type> <output-file>
```

Di OpenVPN 2.6, `--genkey` memerlukan kata kunci posisi jenis kunci eksplisit `secret` (atau `tls-crypt-v2-server` / `tls-crypt-v2-client`) diikuti dengan jalur file target.

#### D. Penjelasan Token demi Token
| Tanda | Peran | Mekanisme / Arti |
| :--- | :--- | :--- |
| `sudo` | Pembungkus Hak Istimewa | Menaikkan EUID menjadi `0` (`root`) sehingga perintah dapat menulis ke `/etc/openvpn/server/` (`0750 root:root`). |
| `openvpn` | Biner | Memanggil `/usr/sbin/openvpn`. |
| `--genkey` | Opsi Modus | Mengalihkan OpenVPN dari mode terowongan-daemon ke mode pembuat kunci kriptografi. |
| `secret` | Argumen Jenis Kunci | Memerintahkan OpenVPN untuk menghasilkan kunci statis acak 2048-bit (256-byte) yang diformat sebagai blok PEM hex (`-----BEGIN OpenVPN Static key V1-----`). |
| `/etc/openvpn/server/ta.key` | Jalur Keluaran | Jalur file tujuan; dibuat dengan izin default `umask` (harus segera dikeraskan menjadi `0600`). |

#### E. Analisis Keputusan Rekayasa
- **Mengapa `secret` (kunci statis 2048-bit) vs. `tls-crypt-v2`?** Satu kunci `secret` berfungsi secara seragam untuk semua klien di lab tanpa pembungkusan kunci per klien, dan didukung dalam mode `tls-crypt` dan `tls-auth` lama.
- **Mengapa tidak `openssl rand`?** OpenVPN mengharapkan header spesifiknya (`-----BEGIN OpenVPN Static key V1-----`) dan struktur hex 16 baris; `--genkey secret` menjamin kompatibilitas format yang tepat.

#### F. Semantik I/O
- **stdin:** Tidak dibaca.
- **stdout:** Diam tentang kesuksesan.
- **stderr:** Mencetak diagnostik kesalahan (mis., `Cannot open /etc/openvpn/server/ta.key for writing: Permission denied`) jika gagal.
- **Efek Samping File:** Menulis `/etc/openvpn/server/ta.key` (~636 byte).
- **Kode Keluar:** `0` = kunci berhasil ditulis; `1` = argumen tidak valid, entropi tidak mencukupi, atau kegagalan penulisan sistem file.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
sudo openvpn --genkey secret /etc/openvpn/server/ta.key
sudo chmod 0600 /etc/openvpn/server/ta.key
sudo head -n 5 /etc/openvpn/server/ta.key
```

Hasil yang diharapkan:

```text
#
# 2048 bit OpenVPN static key
#
-----BEGIN OpenVPN Static key V1-----
<32-hex-char line>
```


#### H. Variasi & Contoh Kontra
- **Sintaks yang Tidak Digunakan Lagi (OpenVPN 2.4):** `openvpn --genkey --secret ta.key` (dengan `--` sebelum `secret`) memicu peringatan penghentian atau kesalahan di OpenVPN 2.6. Selalu gunakan `secret` tanpa `--`.
- **Contoh tandingan (Izin Salah):** Membiarkan `ta.key` di `0644` memungkinkan pengguna lokal mana pun di `fw` mencuri kunci `tls-crypt`, sehingga mengatasi kebingungan saluran kontrol.

#### I. Verifikasi & Pemecahan Masalah
- Verifikasi file ada, tidak kosong, dan memiliki izin `0600`: `sudo ls -l /etc/openvpn/server/ta.key`.
- Konfirmasikan blok `<tls-crypt>` yang sama persis muncul di `/etc/openvpn/client/boaz.ovpn` (perbandingan `diff` atau `sha256sum`).

#### J. Penemuan & Transfer
- `man 8 openvpn` (cari `/--genkey`).
- `openvpn --help | grep -A 3 genkey`.

---

### Perintah 2: `openvpn --config /etc/openvpn/client/boaz.ovpn`

#### A. Masalah & Motivasi
Setelah `fw.nusantara.id` mendengarkan di `200.200.200.254:1194`, teknisi di klien WAN harus memulai terowongan, memverifikasi sertifikat server terhadap Nusantara Root CA, menyediakan kredensial PAM `boaz`, dan menginstal rute kernel `10.0.1.0/24` dan `10.0.2.0/24` yang didorong.

#### B. Identitas Perintah
- **Biner:** `/usr/sbin/openvpn`
- **Peran:** Proses klien VPN latar depan/interaktif (membuat `tun0` dan memodifikasi tabel perutean kernel klien, sehingga memerlukan `root` / `CAP_NET_ADMIN`).

#### C. Tata Bahasa Sintaks

```text
openvpn --config <profile-path> [--verb <0-11>] [--auth-user-pass [<credentials-file>]]
```


#### D. Penjelasan Token demi Token
| Tanda | Peran | Mekanisme / Arti |
| :--- | :--- | :--- |
| `sudo` | Pembungkus Hak Istimewa | Hibah `CAP_NET_ADMIN` diperlukan untuk membuka `/dev/net/tun` dan memanggil `ip route` / `netlink` untuk rute yang didorong. |
| `openvpn` | Biner | Memanggil `/usr/sbin/openvpn`. |
| `--config` | Pilihan | Menentukan jalur ke file konfigurasi `.ovpn` terpadu. |
| `/etc/openvpn/client/boaz.ovpn` | Jalur Konfigurasi | Profil berisi blok `client`, `remote`, `tls-crypt`, inline `<ca>`, dan `<tls-crypt>`. |

#### E. Analisis Keputusan Rekayasa
- **CLI Foreground (`sudo openvpn --config ...`) vs. `systemd` (`openvpn-client@boaz`):** Berjalan di latar depan selama pengujian lab mengalirkan TLS real-time, negosiasi sandi, dan log rute `PUSH_REPLY` langsung ke terminal, sehingga isolasi kesalahan segera dilakukan. Dalam produksi, `openvpn-client@boaz` menjalankannya sebagai layanan latar belakang.

#### F. Semantik I/O
- **stdin:** Meminta secara interaktif untuk `Enter Auth Username:` dan `Enter Auth Password:` (karena `auth-user-pass` disetel di `boaz.ovpn`).
- **stdout / stderr:** Mengalirkan peristiwa koneksi dengan stempel waktu (`TLS: Initial packet`, `VERIFY OK`, `PUSH: Received control message: 'PUSH_REPLY...'`, `Initialization Sequence Completed`).
- **Efek Samping Kernel:** Membuat `tun0` (`10.0.10.2/24`) dan menyisipkan rute untuk `10.0.1.0/24` dan `10.0.2.0/24` melalui `tun0`.
- **Kode Keluar:** Berjalan hingga `SIGINT`/`SIGTERM` (Ctrl+C), menghancurkan `tun0` dan keluar dari `0`; keluar dari `1` karena kesalahan penguraian konfigurasi yang fatal atau `CAP_NET_ADMIN` hilang.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
sudo openvpn --config boaz.ovpn
```

Perhatikan garis-garis tonggak penting:
1.`VERIFY OK: depth=1, CN=Nusantara Root CA`
2.`VERIFY OK: depth=0, CN=fw.nusantara.id`
3.`PUSH: Received control message: 'PUSH_REPLY,route 10.0.1.0 255.255.255.0,route 10.0.2.0 255.255.255.0,dhcp-option DNS 10.0.1.10,...'`
4.`Initialization Sequence Completed`

#### H. Variasi & Contoh Kontra
- **Pengabaian Verbositas Diagnostik:** `sudo openvpn --config boaz.ovpn --verb 5` menggantikan `verb 3` dari file di baris perintah (flag CLI selalu menimpa arahan file konfigurasi).
- **Contoh balasan (Berjalan Tanpa `sudo`):** Gagal dengan `ERROR: Cannot ioctl TUNSETIFF tun: Operation not permitted (errno=1)`.

#### I. Verifikasi & Pemecahan Masalah
- Setelah `Initialization Sequence Completed`, buka terminal kedua dan jalankan `ip -4 addr show tun0` dan `ip route | grep 10.0.`.
- Jika hang di `TLS Error: TLS key negotiation failed to occur within 60 seconds`, periksa keterjangkauan UDP `1194` dan paritas `ta.key`.

#### J. Penemuan & Transfer
-`man 8 openvpn`
- Server Systemd yang setara di `fw`: `sudo systemctl enable --now openvpn-server@server` (di mana `@server` memetakan `%i = server` ke `/etc/openvpn/server/server.conf` dengan direktori kerja `/etc/openvpn/server`).

---

## H. Anatomi Konfigurasi

OpenVPN menggunakan dua format konfigurasi terkait: konfigurasi server (`/etc/openvpn/server/server.conf`) dan profil klien terpadu (`/etc/openvpn/client/boaz.ovpn`).

### 1. Tata Bahasa Tingkat Karakter
| Karakter / Token | Peran Sintaks | Perilaku & Kesalahan Umum |
| :--- | :--- | :--- |
| `#` atau `;` | Pembatas Komentar | Segala sesuatu mulai dari `#` atau `;` di awal baris (atau setelah spasi) hingga EOL diabaikan. |
| Spasi Putih (` `, `\t`) | Pemisah Token | Pisahkan nama direktif dari argumen (mis., `port 1194`). OpenVPN **tidak** menggunakan `=`! Menulis `port = 1194` adalah kesalahan sintaksis. |
| `"..."` | Kutipan Ganda | Mengelompokkan argumen yang berisi spasi ke dalam satu token. **Wajib** untuk `push "route 10.0.1.0 255.255.255.0"` sehingga seluruh arahan yang didorong dikirim sebagai satu string. |
| `\` | Karakter Pelarian | Meloloskan diri dari tanda kutip atau garis miring terbalik di dalam string yang dikutip. |
| `:` | Pemisah Daftar | Digunakan di dalam `data-ciphers AES-256-GCM:AES-128-GCM:CHACHA20-POLY1305` untuk memisahkan urutan preferensi sandi. |
| `<tag>...</tag>` | Tag Blok Sebaris | Pembatas seperti XML (`<ca>...</ca>`, `<tls-crypt>...</tls-crypt>`) di file `.ovpn` yang menyematkan data PEM secara langsung alih-alih mereferensikan jalur file eksternal. |
| `/` | Pemisah Jalur | Mutlak atau relatif terhadap `WorkingDirectory=/etc/openvpn/server` systemd. |

### 2. Tingkat Semantik: Siklus Hidup Parser, Cakupan, Prioritas & Keamanan
- **Parser Lifecycle:** OpenVPN mengurai file konfigurasi secara berurutan dari atas ke bawah satu kali saat startup. Jika direktif bernilai tunggal yang sama muncul dua kali, kemunculan **terakhir** akan menang. Arahan multi-nilai seperti `push "..."` terakumulasi ke dalam daftar push.
- **CLI Precedence:** Flag baris perintah (`--verb 5`, `--port 1194`) selalu menggantikan arahan dalam file konfigurasi.
- **Validasi:** OpenVPN tidak memiliki tanda `--test` terpisah yang melewatkan kunci pembuka, tetapi menjalankan `sudo openvpn --config /etc/openvpn/server/server.conf --verb 3` secara manual (saat layanan dihentikan) akan segera mencetak kesalahan arahan atau jalur file apa pun.
- **Muat Ulang vs. Mulai Ulang:** Mengirim `SIGHUP` (`systemctl reload openvpn-server@server`) akan memulai ulang mesin status TLS/TUN; mengubah `port`, `proto`, atau `dev` atau menghilangkan hak istimewa (`user nobody`) memerlukan `systemctl restart openvpn-server@server` penuh.
- **Keamanan:** `fw.key` dan `ta.key` **harus** `0600 root:root`. `server.conf` seharusnya `0640 root:root`.

### 3. Konfigurasi Server Beranotasi: `/etc/openvpn/server/server.conf`

```ini
port 1194
proto udp
dev tun

topology subnet
server 10.0.10.0 255.255.255.0

ca /etc/openvpn/server/ca.crt
cert /etc/openvpn/server/fw.crt
key /etc/openvpn/server/fw.key
dh none
tls-crypt /etc/openvpn/server/ta.key

# Modern AEAD ciphers (OpenVPN 2.6)
data-ciphers AES-256-GCM:AES-128-GCM:CHACHA20-POLY1305
tls-version-min 1.2

# PAM authentication for system users (e.g., boaz)
plugin /usr/lib/x86_64-linux-gnu/openvpn/plugins/openvpn-plugin-auth-pam.so login
verify-client-cert none
username-as-common-name

# Push INT (vmbr3) & DMZ (vmbr4) routes and internal DNS
push "route 10.0.1.0 255.255.255.0"
push "route 10.0.2.0 255.255.255.0"
push "dhcp-option DNS 10.0.1.10"
push "dhcp-option DOMAIN nusantara.id"

keepalive 10 120
persist-key
persist-tun

status /var/log/openvpn/openvpn-status.log
log-append /var/log/openvpn/openvpn.log
verb 3
```


| Petunjuk | Arti & Perilaku |
| :--- | :--- |
| `topology subnet` | Menetapkan setiap klien satu IP di `10.0.10.0/24` (misalnya, `10.0.10.2/24`, gateway `10.0.10.1`) dan bukan pasangan titik-ke-titik `/30` lama. |
| `dh none` | Menonaktifkan parameter FFDHE Diffie-Hellman lama dan mendukung ECDHE modern (`secp384r1`/`prime256v1`). |
| `plugin ... login` | Mengautentikasi klien terhadap `/etc/pam.d/login`. |
| `verify-client-cert none` | Memungkinkan klien untuk terhubung dengan verifikasi sertifikat server + nama pengguna/kata sandi PAM tanpa memerlukan sertifikat X.509 klien per pengguna. |
| `username-as-common-name` | Menggunakan nama pengguna PAM yang diautentikasi (`boaz`) sebagai Nama Umum klien di log dan `openvpn-status.log`. |
| `push "route ..."` | Menginstruksikan OS klien untuk menginstal rute ke `10.0.1.0/24` (`vmbr3=INT`) dan `10.0.2.0/24` (`vmbr4=DMZ`) melalui `tun0`. |

##### Bedah Rekayasa Direktif Demi Direktif (`server.conf`)

1. **`port 1194` & `proto udp`**
   - **Apa yang dikontrol:** Protokol transport yang didengarkan dan port socket.
   - **Mekanika protokol:** OpenVPN secara default menggunakan UDP. Menggunakan UDP mengeliminasi fenomena "TCP-over-TCP meltdown", di mana kehilangan paket dalam aliran terenkripsi memicu transmisi ulang bertingkat (cascading retransmissions) pada lapisan TCP tunnel dan koneksi TCP payload, menyebabkan penurunan drastis pada throughput.

2. **`dev tun`**
   - **Apa yang dikontrol:** Membuat adaptor jaringan virtual titik-ke-titik Layer 3 (TUN).
   - **Perbedaan dengan `dev tap`:** `tun` beroperasi murni pada lapisan IP (tanpa overhead header Ethernet, tanpa penerusan paket broadcast). Sebaliknya, `tap` membuat bridge Ethernet virtual Layer 2 (meneruskan ARP dan broadcast, tetapi membawa overhead framing yang besar). Untuk perutean subnet-ke-subnet perusahaan, `tun` adalah persyaratan wajib.

3. **`topology subnet` & `server 10.0.10.0 255.255.255.0`**
   - **Apa yang dikontrol:** Arsitektur alokasi IP subnet untuk klien VPN.
   - **Makna operasional:** Server VPN menetapkan `10.0.10.1` ke antarmuka `tun0`-nya sendiri dan menyewakan alamat klien secara berurutan (`10.0.10.2`, `10.0.10.3`).
   - **Perbandingan dengan konfigurasi lama:** Pengaturan OpenVPN versi lawas menggunakan default `topology net30`, yang membagi subnet `/30` buatan (masing-masing 4 IP) per klien yang terhubung, membuang-buang alamat dan membingungkan tabel routing.

4. **`tls-crypt /etc/openvpn/server/ta.key`**
   - **Apa yang dikontrol:** Pembungkus kriptografis kunci bersama (pre-shared key) di sekitar saluran kontrol TLS.
   - **Mekanisme keamanan:** Mengenkripsi dan menandatangani HMAC semua paket TLS handshake. Jika pemindai eksternal atau penyerang DoS menguji port 1194, paket yang tidak memiliki HMAC valid akan langsung dibuang di ruang pengguna tanpa mengalokasikan memori atau memanggil fungsi jabat tangan TLS OpenSSL.

5. **`push "route 10.0.1.0 255.255.255.0"` & `push "route 10.0.2.0 255.255.255.0"`**
   - **Apa yang dikontrol:** Instruksi perutean dinamis yang dikirimkan ke klien selama negosiasi tunnel.
   - **Arsitektur Split-Tunnel:** Mengarahkan lalu lintas untuk subnet perusahaan internal (INT `10.0.1.0/24` dan DMZ `10.0.2.0/24`) melalui tunnel `tun0`, sementara semua lalu lintas Internet klien tetap melalui default gateway fisik lokal klien.
   - **Persyaratan sintaksis:** Seluruh argumen harus diapit oleh tanda kutip ganda sehingga parser daftar-push memperlakukannya sebagai satu muatan direktif tunggal.

6. **`push "dhcp-option DNS 10.0.1.10"` & `push "dhcp-option DOMAIN nusantara.id"`**
   - **Apa yang dikontrol:** Menyuntikkan server nama DNS perusahaan dan sufiks pencarian domain ke dalam manajer jaringan klien (`systemd-resolved` atau `resolvconf`), memungkinkan resolusi instan untuk rekaman internal seperti `int-mail.nusantara.id`.

7. **`persist-key` & `persist-tun`**
   - **Apa yang dikontrol:** Persistensi status saat koneksi ulang lunak (soft reconnect) melalui sinyal SIGUSR1.
   - **Signifikansi operasional:** Mencegah OpenVPN membuka kembali antarmuka `/dev/net/tun` atau membaca ulang file kunci privat dari disk saat koneksi direset, memungkinkan OpenVPN melepaskan hak istimewa root secara aman.

---

#### Variasi Bermakna & Pemecahan Masalah

- **Mode Full-Tunnel:** Untuk merutekan 100% lalu lintas Internet klien melalui firewall Nusantara, ganti rute split-tunnel dengan `push "redirect-gateway def1 bypass-dhcp"`.
- **Verifikasi Konfigurasi Pra-Peluncuran:** Uji validitas konfigurasi sebelum menjalankan systemd:
  `sudo openvpn --config /etc/openvpn/server/server.conf --verb 3`

| Pola Kesalahan Konfigurasi | Jenis Kegagalan | Error / Gejala Diagnostik yang Teramati | Akar Masalah & Perbaikan Tepat |
| :--- | :--- | :--- | :--- |
| Tanda kutip hilang pada rute push (`push route 10.0.1.0 ...`) | Error Parsing Sintaksis | Klien mengabaikan rute; subnet internal tidak dapat dijangkau melalui VPN. | Parameter terpecah oleh spasi. Perbaikan: Apit dengan tanda kutip ganda: `push "route 10.0.1.0 255.255.255.0"`. |
| Ketidakcocokan protokol (`proto tcp` di server, `udp` di klien) | Batas Waktu Handshake Habis | Log klien: `TLS Error: TLS key negotiation failed to occur within 60 seconds`. | Ketidakcocokan protokol transport. Perbaikan: Samakan `proto udp` pada kedua profil server dan klien. |
| `ta.key` hilang atau tidak cocok | Pembuangan Kriptografis | Log server: `Authenticate/Decrypt packet error: packet HMAC authentication failed`. | Kunci `tls-crypt` tidak cocok atau klien menggunakan `tls-auth`. Perbaikan: Pastikan `ta.key` yang tepat dibagikan dan dikonfigurasi dengan `tls-crypt` di kedua sisi. |
| Izin file kunci tidak memadai | Peringatan / Penghentian Keamanan | `private key ... has group or others access; openvpn may refuse to start`. | File kunci privat dapat dibaca publik. Perbaikan: Batasi izin akses: `chmod 600 /etc/openvpn/server/fw.key /etc/openvpn/server/ta.key`. |

---

## I. Implementasi Terpandu

Lakukan semua langkah di **`fw.nusantara.id`**.

### Pelajaran 1: Instal OpenVPN dan Buat Direktori Log/Klien

```bash
sudo apt-get update
sudo apt-get install -y openvpn
sudo mkdir -p /var/log/openvpn /etc/openvpn/client
```

*Pemeriksaan Mental:* Paket `openvpn` Debian menginstal `/lib/systemd/system/openvpn-server@.service`, yang mengharapkan konfigurasi server di dalam `/etc/openvpn/server/<name>.conf`.

### Pelajaran 2: Membuat Pengguna Sistem `boaz` (Jika Belum Ada)

```bash
sudo useradd -m -s /bin/bash boaz
echo "boaz:Nusantara2026!" | sudo chpasswd
```

*(Karena `openvpn-plugin-auth-pam.so login` memanggil `/etc/pam.d/login`, `boaz` harus memiliki kata sandi `/etc/shadow` yang valid dan shell valid yang terdaftar di `/etc/shells`.)*

### Pelajaran 3: Tahapan Sertifikat dan Hasilkan `ta.key`
Copy your Nusantara Root CA cert (`ca.crt`) and the `fw.nusantara.id` server cert/key (`fw.crt`, `fw.key`) signed by Nusantara Root CA into `/etc/openvpn/server/`, then generate `ta.key`:

```bash
sudo openvpn --genkey secret /etc/openvpn/server/ta.key
sudo chmod 0600 /etc/openvpn/server/fw.key /etc/openvpn/server/ta.key
sudo chmod 0644 /etc/openvpn/server/ca.crt /etc/openvpn/server/fw.crt
```


### Pelajaran 4: Tulis `/etc/openvpn/server/server.conf` dan Mulai Layanan
Tulis `/etc/openvpn/server/server.conf` dari **Bagian H**, lalu mulai dan aktifkan OpenVPN:

```bash
sudo systemctl enable --now openvpn-server@server
sudo systemctl status openvpn-server@server --no-pager
```


### Pelajaran 5: Membuat Profil Klien (`/etc/openvpn/client/boaz.ovpn`)
Buat profil `.ovpn` mandiri yang menyematkan `ca.crt` dan `ta.key`:

```bash
sudo bash -c 'cat > /etc/openvpn/client/boaz.ovpn <<EOF
client
dev tun
proto udp
remote 200.200.200.254 1194
resolv-retry infinite
nobind
persist-key
persist-tun
remote-cert-tls server
auth-user-pass
data-ciphers AES-256-GCM:AES-128-GCM:CHACHA20-POLY1305
verb 3

<ca>
$(cat /etc/openvpn/server/ca.crt)
</ca>

<tls-crypt>
$(cat /etc/openvpn/server/ta.key)
</tls-crypt>
EOF'
sudo chmod 0600 /etc/openvpn/client/boaz.ovpn
```


---

## J. Verifikasi

### 1. Soket Server & Antarmuka `tun0` pada `fw`

```bash
sudo ss -ulnp | grep 1194
ip -4 addr show tun0
```

Diharapkan: `udp UNCONN 0 0 0.0.0.0:1194` dimiliki oleh `openvpn`, dan `tun0` dengan `inet 10.0.10.1/24`.

### 2. Hubungkan dari Klien WAN Menggunakan `boaz.ovpn`
Salin `boaz.ovpn` ke klien WAN (`200.200.200.x` di `vmbr2=WAN`) dan sambungkan:

```bash
sudo openvpn --config boaz.ovpn
```

Masukkan `boaz` dan kata sandi PAM saat diminta. Cari `Initialization Sequence Completed`.

### 3. Verifikasi Rute yang Didorong, DNS, dan Jangkauan End-to-End
Pada klien yang terhubung:

```bash
ip -4 addr show tun0
ip route | grep 10.0.
dig @10.0.1.10 web-lb.nusantara.id +short
curl -sk -i https://10.0.2.10/ | grep -E "HTTP/|via-proxy|Hello from"
```

Diharapkan: `tun0` memiliki `10.0.10.2/24`, rute untuk `10.0.1.0/24` dan `10.0.2.0/24` titik melalui `tun0`, DNS mengembalikan `10.0.2.10`, dan HTTPS mengembalikan `via-proxy: web-lb.nusantara.id` dengan `Hello from web-01` / bergantian `web-02`.

### 4. Periksa Status Server Log di `fw`

```bash
sudo cat /var/log/openvpn/openvpn-status.log
```

Konfirmasikan `boaz` muncul di bawah `CLIENT_LIST` dengan alamat virtual `10.0.10.2`.

---

## K. Injeksi Kegagalan

### Kesalahan 1: Jalur `openvpn-plugin-auth-pam.so` Salah atau Kata Sandi Salah
1. **Inject:** Masukkan kata sandi yang salah untuk `boaz` selama koneksi klien.
2. **Perhatikan:** `/var/log/openvpn/openvpn.log` menunjukkan `PLUGIN_CALL: plugin function PLUGIN_AUTH_USER_PASS_VERIFY failed with status 1` dan klien menerima `AUTH_FAILED`.
3. **Pulihkan:** Hubungkan kembali dengan kata sandi yang benar untuk `boaz`.

### Kesalahan 2: Aturan Teruskan `nftables` `tun0` Tidak Ada
1. **Suntikkan:** Hapus sementara aturan `iifname $IF_VPN` dari rantai `forward` `forward`.
2. **Perhatikan:** `boaz` menghubungkan dan menerima `10.0.10.2` (UDP `1194` `input` masih berfungsi), tetapi waktu `curl https://10.0.2.10/` dan `dig @10.0.1.10` habis.
3. **Pulihkan:** Pulihkan aturan `tun0` → `INT`/`DMZ` `forward` di `/etc/nftables.conf` dan muat ulang `nft`.

### Kesalahan 3: Kunci `tls-crypt` Tidak Cocok (`ta.key`)
1. **Injeksi:** Ubah satu karakter di `<tls-crypt>` di dalam `boaz.ovpn`.
2. **Perhatikan:** Klien hang di `TLS Error: TLS key negotiation failed to occur within 60 seconds`; log server `Authenticate/Decrypt packet error: packet HMAC authentication failed`.
3. **Pulihkan:** Memulihkan blok `ta.key` yang tepat dari `/etc/openvpn/server/ta.key`.

---

## L. Pemecahan Masalah

1. **Status Daemon:** `systemctl status openvpn-server@server` dan `tail -n 40 /var/log/openvpn/openvpn.log`.
2. **UDP `1194` Reachability:** Pada `fw`, jalankan `sudo tcpdump -ni eth0 udp port 1194` saat klien terhubung untuk mengonfirmasi paket tiba di `vmbr2=WAN` dan tidak diblokir di upstream.
3. **Tes PAM:** Verifikasi `boaz` dapat mengautentikasi secara lokal (`su - boaz`) dan periksa `/var/log/auth.log` untuk kesalahan PAM.
4. **Perutean & Isolasi Firewall:** Jalankan `sudo tcpdump -ni tun0` di `fw` untuk mengonfirmasi paket klien yang didekripsi masuk ke `tun0`, lalu periksa antarmuka `vmbr3=INT`/`vmbr4=DMZ` untuk melihat apakah `nftables` meneruskannya.

---

## M. Periksa Pengetahuan

1. *(Level 1)* Mengapa OpenVPN menggunakan `dev tun` dan bukan `dev tap` untuk VPN situs/akses jarak jauh yang dirutekan?
2. *(Level 2)* Apa perbedaan antara `remote-cert-tls server` di `boaz.ovpn` dan `verify-client-cert none` di `server.conf`?
3. *(Level 3)* Manfaat keamanan apa yang diberikan `tls-crypt` dibandingkan TLS biasa di UDP `1194`?
4. *(Level 4)* Klien terhubung sebagai `boaz`, mendapat `10.0.10.2`, dan dapat melakukan ping ke `10.0.10.1`, namun tidak dapat menjangkau `10.0.1.10` atau `10.0.2.10`. Sebutkan tiga penyebab berbeda dan cara mengisolasi masing-masing penyebab.
5. *(Level 5)* Jelaskan apa yang terjadi pada level kernel Linux ketika OpenVPN menulis paket IP yang didekripsi ke `/dev/net/tun`.

---

## N. Tantangan Praktis

1. Buat pengguna sistem kedua `auditor` di `fw` dengan shell terbatas (`/usr/sbin/nologin`)—uji apakah `openvpn-plugin-auth-pam.so login` mengizinkan atau menolak `/usr/sbin/nologin` (petunjuk: periksa `/etc/pam.d/login` untuk `pam_shells.so`!).
2. Konfigurasikan client-config-dir (`client-config-dir /etc/openvpn/ccd`) sehingga `boaz` selalu menerima IP VPN statis `10.0.10.50`.

---

## O. Kriteria Penerimaan

- [ ] `openvpn-server@server.service` aktif dan diaktifkan di `fw.nusantara.id`.
- [ ] `tun0` aktif dengan `10.0.10.1/24` dan OpenVPN mendengarkan di `UDP 1194`.
- [ ] Sertifikat server ditandatangani oleh Nusantara Root CA.
- [ ] Pengguna `boaz` mengautentikasi melalui PAM (`openvpn-plugin-auth-pam.so`) menggunakan `/etc/openvpn/client/boaz.ovpn`.
- [ ] Klien yang terhubung menerima rute yang didorong `10.0.1.0/24` dan `10.0.2.0/24` ditambah DNS `10.0.1.10`.
- [ ] Klien yang terhubung menyelesaikan `web-lb.nusantara.id` melalui `10.0.1.10` dan menerima `Hello from web-01`/`web-02` dengan `via-proxy: web-lb.nusantara.id` dari `https://10.0.2.10/`.

---

## P. Bacaan Lebih Lanjut

- Panduan Referensi OpenVPN 2.6: <https://build.openvpn.net/man/openvpn-2.6/openvpn.8.html>
- Dokumentasi TUN/TAP Kernel Linux: <https://docs.kernel.org/networking/tuntap.html>
- Wiki Debian — OpenVPN: <https://wiki.debian.org/OpenVPN>
-Linux `man-pages`: `pam(7)`, `ss(8)`, `tcpdump(8)`
