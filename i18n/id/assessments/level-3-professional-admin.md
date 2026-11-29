---
i18n:
  source: assessments/level-3-professional-admin.md
  source_hash: 3f6d16753799
  status: translated
---

# Baterai Penilaian: Level 3 (Administrasi Profesional)

**Target Kompetensi:** Level 3 di Domain B–K, M (lihat [Matriks Kompetensi](../curriculum/competency-matrix.md))  
**Modalitas yang Dicakup:**
- Modalitas 2: Analisis Teknis Tertulis (Laporan Akar Penyebab)
- Modalitas 3: CLI & Penemuan Halaman Manusia (Diagnostik Terapan)
- Modalitas 4: Audit Bahasa Konfigurasi (Pengerasan & Baseline)
- Modalitas 5: Pemecahan Masalah Injeksi Kesalahan (Lapisan Tunggal)
- Modalitas 7: Proyek Infrastruktur Terintegrasi (Single-Node + Automation)

---

## Kebijakan Penilaian & Kriteria Kegagalan Otomatis

Sesuai dengan [Kerangka Penilaian](../curriculum/assessment-framework.md):
- **Ambang Lulus:** $\ge 80\%$ secara keseluruhan, dengan **tidak ada satu pun bagian di bawah 75%** dan **tidak ada pelanggaran kegagalan otomatis**.
- **Pelanggaran Gagal Otomatis:**
  - Menonaktifkan `nftables`, SELinux (`setenforce 0`), atau AppArmor untuk "memperbaiki" kesalahan.
  - Menggunakan solusi `chmod 777` atau `chown root` pada direktori layanan.
  - Melewati verifikasi TLS (`curl -k`, `InsecureSkipVerify: true`) atau menghilangkan rantai CA perantara.
  - Kemungkinan berjalan non-idempoten (`changed > 0` pada proses kedua berturut-turut tanpa perubahan konfigurasi).
- **Verifikasi Berbasis Bukti:** Setiap tugas memerlukan keluaran perintah mentah, kutipan `journalctl`, pengambilan paket (`tcpdump`), atau keluaran klien protokol (`dig`, `openssl s_client`) yang disimpan ke paket bukti penilaian.

---

## Bagian 1: Praktik Penerapan Node Tunggal & Layanan Tanpa Bantuan (Modalitas 7 — 45 Poin)

**Batas Waktu:** 120 menit  
**Lingkungan:** VM Linux minimal baru (Debian 12 atau RHEL 9) dengan 2 NIC (manajemen `eth0`, layanan `eth1`/batang VLAN) dan Ansible diinstal pada node kontrol.

### Perintah Skenario
Terapkan node layanan inti internal (`infra01.lab.internal`) yang memenuhi spesifikasi berikut:

1. **Konfigurasi Host & Jaringan (Domain C, D):**
   - Konfigurasikan `eth1.20` (VLAN 20) dengan IPv4 statis `10.20.20.10/24` dan IPv6 `fd00:20::10/64`, gateway default melalui `eth0`, dan konfigurasi persisten (`systemd-networkd`/`Netplan` atau `NetworkManager`).
   - Konfigurasikan `chrony` untuk menyinkronkan dengan server kumpulan dan memverifikasi `Leap status : Normal`.
2. **Firewall Stateful (Domain E):**
   - Konfigurasikan `/etc/nftables.conf` (`table inet filter`) dengan `policy drop;` di `input` dan `forward`.
   - Izinkan `lo`, `ct state established,related accept`, `ct state invalid drop`, ICMP/ICMPv6 esensial (Echo, ND, Paket Terlalu Besar), SSH (`22/tcp`) hanya di `eth0`, DNS (`53/udp,tcp`) dan HTTPS (`443/tcp`) aktif `eth1.20` saja.
3. **Proksi Terbalik PKI & Nginx TLS Internal (Domain F, J):**
   - Buat Root CA internal dan Intermediate CA menggunakan `openssl` (atau `cfssl`), menjaga kunci Root CA offline (`0400`).
   - Menerbitkan sertifikat daun untuk `app.lab.internal` (dengan SAN `DNS:app.lab.internal`, `IP:10.20.20.10`, ECDSA P-256 atau RSA-2048+, SHA-256).
   - Terapkan Nginx yang menyajikan `https://app.lab.internal` dengan rantai sertifikat lengkap (`leaf + intermediate`), hanya TLS 1.2/1.3, rangkaian sandi yang kuat, dan `proxy_pass` ke backend lokal yang mendengarkan di `127.0.0.1:8080`.
   - Instal Root CA ke dalam host trust store sehingga `curl https://app.lab.internal` berhasil **tanpa** `-k`.
4. **DNS Resmi (Domain F):**
   - Menyebarkan BIND9 (`named`) resmi untuk `lab.internal` dan `20.20.10.in-addr.arpa`, mendengarkan di `10.20.20.10` dan `127.0.0.1`.
   - Sertakan `SOA`, `NS`, `A`/`AAAA` untuk `infra01.lab.internal` dan `app.lab.internal`, dan `PTR` untuk `10.20.20.10`.
5. **Otomasi Idempoten (Domain G):**
   - Kodifikasi penerapan `nftables`, `chrony`, `nginx`, dan `bind9` dalam buku pedoman Ansible (`site.yml`).
   - Jalankan `ansible-playbook site.yml` dua kali berturut-turut; putaran kedua harus melaporkan `changed=0` dan `failed=0`.

### Bukti Verifikasi yang Diperlukan
-`ip -br addr` dan `ip -d link show eth1.20`
- `nft list ruleset`
- `named-checkconf` dan `named-checkzone lab.internal /etc/bind/db.lab.internal` (atau `/var/named/...`)
- `dig @10.20.20.10 app.lab.internal A +noall +answer` dan `dig @10.20.20.10 -x 10.20.20.10 +short`
-`openssl s_client -connect 10.20.20.10:443 -servername app.lab.internal -verify_return_error </dev/null`
- `curl -sSI https://app.lab.internal` (harus mengembalikan `HTTP/2 200` atau `HTTP/1.1 200` dengan kode keluar `0`)
- `chronyc tracking`
- Output penuh dari proses `ansible-playbook site.yml` kedua yang menunjukkan `changed=0`.

### Rubrik Tujuan (Bagian 1 — 45 Poin)

| Komponen | Poin | Kriteria Lulus |
| :--- | :--- | :--- |
| **Jaringan & VLAN** | 8 | VLAN persisten 20 IPv4/IPv6, perutean benar, `chrony` disinkronkan |
| **`nftables` yang megah** | 9 | Aturan cakupan antarmuka, `input`/`forward` default-drop, ICMPv6 ND utuh |
| **PKI & Nginx TLS** | 10 | CA 2 tingkat yang valid, SAN hadir, rantai penuh dilayani, `curl` berhasil tanpa `-k` |
| **BIND9 Resmi** | 8 | `named-checkconf` + `named-checkzone` membersihkan, meneruskan & menyelesaikan PTR |
| **Idempotensi yang Mungkin** | 10 | Ketentuan pedoman dengan bersih; dijalankan kedua dengan ketat `changed=0, failed=0` |

---

## Bagian 2: Pemecahan Masalah Injeksi Kesalahan Lapisan Tunggal (Modalitas 5 — 32 Poin)

**Batas Waktu:** 80 menit (masing-masing 4 skenario $\times$ 20 menit)  
**Format:** Setiap snapshot VM berisi **satu kesalahan terisolasi** dalam satu lapisan. Kandidat harus: (1) mengamati gejala, (2) mengisolasi akar permasalahan, (3) menerapkan perbaikan permanen dan aman, dan (4) menyerahkan 5 baris akar penyebab & catatan verifikasi.

```mermaid
flowchart LR
    S["1. Observe Symptom"] --> I["2. Isolate Layer<br/>(Service / L3 / FW / TLS)"]
    I --> R["3. Inspect State & Logs<br/>(journalctl / ip / nft / openssl)"]
    R --> F["4. Apply Permanent Fix"]
    F --> V["5. Verify End-to-End"]
```


### Kesalahan 2.1: Layanan `systemd` Crash / Penolakan MAC (Domain B)
- **Gejala:** Layanan kustom `report-worker.service` langsung gagal di `systemctl start` dengan `status=203/EXEC` atau `Permission denied` saat menulis ke `/var/lib/report-worker/`.
- **Kesalahan yang Disuntikkan (Contoh):** Unit memiliki `ProtectSystem=strict` tanpa `ReadWritePaths=/var/lib/report-worker`, atau biner tidak memiliki bit yang dapat dieksekusi / label SELinux `bin_t` setelah penyalinan manual.
- **Jalur Diagnostik yang Diharapkan:** `systemctl status report-worker`, `journalctl -xeu report-worker`, `ausearch -m avc -ts recent` (RHEL) atau `aa-status` (Debian), `ls -lZ`.
- **Bukti yang Diperlukan:** Pernyataan akar penyebab + `systemctl is-active report-worker` (`active`) + file keluaran terverifikasi tertulis.

### Kesalahan 2.2: Penerusan L3 / Kegagalan Rute Asimetris (Domain D)
- **Gejala:** Klien `10.10.1.50/24` dapat melakukan ping ke router `10.10.1.1`, dan router dapat melakukan ping ke server `10.10.2.50/24`, tetapi klien tidak dapat menjangkau server.
- **Kesalahan yang Disuntikkan (Contoh):** `net.ipv4.ip_forward = 0` di router Linux (atau rute kembali yang hilang di server).
- **Jalur Diagnostik yang Diharapkan:** `tcpdump -ni any icmp` di router (melihat permintaan gema tiba di `eth0` tetapi tidak keluar dari `eth1`), `sysctl net.ipv4.ip_forward`, `ip route get 10.10.1.50`.
- **Bukti yang Diperlukan:** `tcpdump` sebelum/sesudah + `/etc/sysctl.d/99-forward.conf` + `ping -c 3 10.10.2.50` dari klien.

### Kesalahan 2.3: Stateful Firewall Egress / Conntrack Drop (Domain E)
- **Gejala:** SSH masuk ke server berfungsi, tetapi `apt update` / `dnf makecache` dan `dig example.com` hang dan waktu habis di server.
- **Kesalahan yang Disuntikkan (Contoh):** Rantai `nftables` `input` tidak memiliki `ct state established,related accept` (atau rantai `output` memiliki `policy drop;` tanpa mengizinkan DNS/HTTP/HTTPS).
- **Jalur Diagnostik yang Diharapkan:** `nft list ruleset`, `ss -unp`, `tcpdump -ni eth0 port 53` (pertanyaan keluar, tanggapan tiba di NIC, dijatuhkan sebelum soket).
- **Bukti yang Diperlukan:** `nftables.conf` yang diperbaiki, output `nft -c -f`, dan `dig` / penyegaran metadata paket berhasil.

### Kesalahan 2.4: Rantai TLS Tidak Lengkap (Domain F)
- **Gejala:** `curl https://portal.lab.internal` berfungsi dari browser yang menyimpan perantara dalam cache, namun gagal pada CLI `curl` dan `openssl s_client` dengan `unable to verify the first certificate` (`verify error:num=21`).
- **Kesalahan yang Disuntikkan (Contoh):** Nginx `ssl_certificate` menunjuk ke `server.crt` (hanya daun) dan bukan `fullchain.pem` (`leaf + intermediate`).
- **Jalur Diagnostik yang Diharapkan:** `openssl s_client -connect portal.lab.internal:443 -showcerts` (hanya menunjukkan kedalaman `Certificate chain` `0`).
- **Bukti yang Diperlukan:** Konfigurasi Nginx yang diperbarui, `nginx -t`, `openssl s_client` menunjukkan kedalaman `0` dan `1` + `Verify return code: 0 (ok)`.

### Rubrik Tujuan (Bagian 2 — 32 Poin, 8 Poin per Kesalahan)
- Bukti diagnostik sistematis (`journalctl`/`tcpdump`/`openssl` sebelum perbaikan): **3 poin**
- Perbaikan akar penyebab yang benar dan persisten (tidak ada `sysctl -w` sementara atau penonaktifan firewall): **3 poin**
- Bukti verifikasi pasca-perbaikan: **2 poin**

---

## Bagian 3: Audit & Pengerasan Dasar Keamanan Host (Modalitas 2, 4 — 23 Poin)

**Batas Waktu:** 40 menit  
**Lingkungan:** Host `audit01.lab.internal` yang telah dikonfigurasi sebelumnya dengan default yang lemah.

### Tugas
1. **Pengerasan SSH & Kernel (Domain B, C, J):**
   - Harden `/etc/ssh/sshd_config` (nonaktifkan login root, nonaktifkan autentikasi kata sandi, batasi `AllowGroups sshusers`, setel `ClientAliveInterval 300`, `ClientAliveCountMax 2`, `MaxAuthTries 3`).
   - Terapkan `/etc/sysctl.d/99-hardening.conf` persisten:
     -`net.ipv4.conf.all.rp_filter = 1`
     -`net.ipv4.tcp_syncookies = 1`
     -`net.ipv4.conf.all.accept_redirects = 0`
     -`kernel.kptr_restrict = 2`
     -`fs.protected_symlinks = 1`
     -`fs.protected_hardlinks = 1`
2. **Aturan Integritas `auditd` (Domain J):**
   - Tambahkan aturan `auditd` persisten (`/etc/audit/rules.d/identity.rules`) yang memantau penulisan/perubahan atribut (`-p wa`) pada `/etc/passwd`, `/etc/shadow`, `/etc/group`, dan `/etc/sudoers` dengan kunci `identity_changes`.
   - Muat aturan dengan `augenrules --load` dan verifikasi dengan `auditctl -l`.
3. **`systemd` Layanan Sandboxing (Domain B, J):**
   - Mengingat layanan kustom `metrics-agent.service` berjalan sebagai `root` dengan skor eksposur $> 7.0$ di `systemd-analyze security metrics-agent.service`, tambahkan arahan sandboxing (`DynamicUser=yes`, `NoNewPrivileges=yes`, `ProtectSystem=strict`, `ProtectHome=yes`, `PrivateTmp=yes`, `CapabilityBoundingSet=`) untuk mengurangi skor eksposur menjadi **$\le 2.0$ (`SAFE`/`OK`)** sekaligus menjaga layanan tetap berfungsi.

### Rubrik Tujuan (Bagian 3 — 23 Poin)
- Pengerasan SSH + verifikasi `sshd -T`: **6 poin**
- Pengerasan kernel `sysctl` + verifikasi `sysctl --system`: **6 poin**
- Aturan `auditd` + tes `auditctl -l` + `ausearch -k identity_changes`: **5 poin**
- Skor `systemd-analyze security` $\le 2.0$ dengan layanan aktif: **6 poin**
