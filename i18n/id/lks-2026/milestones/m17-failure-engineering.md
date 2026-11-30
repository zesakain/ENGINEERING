---
i18n:
  source: lks-2026/milestones/m17-failure-engineering.md
  source_hash: a6914373c057
  status: translated
---

# Milestone 17 — Rekayasa Kegagalan & Isolasi Akar Penyebab

> **Cakupan:** Seluruh Node Nusantara (`fw`, `int-mail`, `web-lb`, `web-01`, `web-02`, `client`)  
> **OS Utama:** Debian 12 (Bookworm)  
> **Pemetaan Jembatan:** `vmbr1=MGMT`, `vmbr2=WAN`, `vmbr3=INT`, `vmbr4=DMZ`  
> **Cakupan:** 21 Skenario Kegagalan Kanonik (Standar Diagnostik 9 Bagian) + Simulasi LKS 2026 Lengkap  

---

## A. Tujuan Pembelajaran

Dengan menyelesaikan pencapaian ini, Anda akan menguasai isolasi kesalahan yang sistematis dan berbasis bukti di seluruh rangkaian perusahaan Nusantara. Secara khusus, Anda akan:

1. Menerapkan **metodologi diagnostik 9 bagian** terstruktur dengan alasan diagnostik eksplisit dan trade-off teknis terhadap 21 kegagalan infrastruktur, protokol, keamanan, dan otomatisasi yang realistis.
2. Hilangkan pengeditan konfigurasi trial-and-error dengan mengisolasi kesalahan pada lapisan OSI, hook kernel, daemon, atau baris konfigurasi menggunakan probe read-only terlebih dahulu.
3. Selesaikan **Simulasi Pemulihan Multi-Kesalahan LKS 2026** dalam kondisi kompetisi yang realistis.

---

## B.Prasyarat

- **M00–M15:** Pengetahuan build lengkap tentang setiap layanan di `vmbr1=MGMT`, `vmbr2=WAN`, `vmbr3=INT`, `vmbr4=DMZ`, dan `tun0`.
- **M16:** Verifikasi integrasi end-to-end 25 titik dasar yang lolos sebelum injeksi kesalahan.

---

## C. Pernyataan Masalah & Konteks Dunia Nyata

Dalam kompetisi (LKS / WorldSkills Skill 39) dan respons terhadap insiden produksi, membangun sistem greenfield hanyalah separuh pekerjaan. Keahlian penting seorang insinyur sistem senior adalah **Mean Time to Isolate (MTTI)** ketika beberapa lapisan yang berinteraksi gagal secara bersamaan—misalnya, ketika pengguna melaporkan "Webmail tidak berfungsi" dan penyebab sebenarnya adalah TLS SAN yang kedaluwarsa, aturan penyamaran `nftables` yang hilang, dan antrean Postfix yang basi.

---

## D. Konsep & Teori Inti

### Metode Diagnostik Rekayasa 10 Langkah
1. **Tentukan gejala sebenarnya** (kode kesalahan, protokol, IP sumber/tujuan).
2. **Tetapkan radius ledakan** (satu klien vs. semua klien; satu layanan vs. seluruh zona).
3. **Periksa Lapisan 1–3** (`ip link`, `ip addr`, `ip route`, `ping` IP).
4. **Periksa Penerusan Kernel & Firewall** (`sysctl net.ipv4.ip_forward`, `nft list ruleset`, `conntrack`).
5. **Periksa Transportasi & Soket** (`ss -tulpn`, `nc -zv`, `tcpdump -n`).
6. **Periksa Resolusi Nama** (`dig @10.0.1.10`, `/etc/resolv.conf`).
7. **Periksa TLS & PKI** (`openssl s_client`, `openssl x509`, `update-ca-certificates`).
8. **Periksa Log Aplikasi** (`journalctl -u <unit> -n 50`, `/var/log/mail.log`, `/var/log/haproxy.log`).
9. **Validasi Sintaks Konfigurasi** (`named-checkzone`, `nginx -t`, `haproxy -c`, `nft -c -f`, `ansible-playbook --syntax-check`).
10. **Remediasi, Verifikasi, dan Cegah** (perbaiki akar masalah, jalankan kembali pemeriksaan M16, tambahkan pelindung regresi).

---

## E. Arsitektur & Aliran Data

```mermaid
flowchart LR
    SYM["User Symptom<br/>(e.g. HTTP 503 / NXDOMAIN / AUTH_FAILED)"] --> L3["Layer 3: IP/Route/Forward<br/>ip route | sysctl"]
    L3 --> FW["Firewall / NAT<br/>nft list ruleset | tcpdump -n"]
    FW --> L4["Layer 4: Socket<br/>ss -tulpn | nc -zv"]
    L4 --> DNS["DNS<br/>dig @10.0.1.10"]
    DNS --> TLS["PKI / TLS<br/>openssl s_client"]
    TLS --> APP["App / Auth / Logs<br/>journalctl | postconf | ldapsearch"]
```


---

## F. Implementasi Langkah demi Langkah: 21 Skenario Kegagalan

Setiap skenario di bawah mengikuti **struktur diagnostik 9 bagian** wajib:
*(1) Kondisi awal, (2) Gejala, (3) Bukti diagnostik, (4) Hipotesis, (5) Metode isolasi, (6) Akar penyebab, (7) Perbaikan, (8) Verifikasi, (9) Pencegahan* — dengan **Penalaran & Pengorbanan Diagnostik** yang eksplisit.

---

### Skenario 1: Kesalahan Sintaks Zona DNS (`int-mail.nusantara.id`)
1. **Kondisi awal:** File zona BIND9 (`named.service`) `/etc/bind/db.nusantara.id` telah diedit dan dimulai ulang.
2. **Gejala:** Semua pertanyaan ke `10.0.1.10` (`vmbr4=DMZ`) untuk `nusantara.id` mengembalikan `SERVFAIL` atau koneksi ditolak.
3. **Bukti diagnostik:** `systemctl status named` menunjukkan `failed (Result: exit-code)`; `journalctl -u named` melaporkan `dns_rdata_fromtext: /etc/bind/db.nusantara.id:18: near '10.0.2.10': syntax error`.
4. **Hipotesis:** Format catatan sumber daya yang salah (`IN`/tipe tidak ada atau tanda kurung SOA tidak tertutup) mencegah BIND9 memuat zona.
5. **Metode isolasi:** Jalankan `sudo named-checkconf -z` dan `sudo named-checkzone nusantara.id /etc/bind/db.nusantara.id`.
6. **Akar penyebab:** Salah ketik pada file zona (misalnya, `www A 10.0.2.10` dengan format token yang salah atau kolom `IN` / SOA tidak ada).
7. **Perbaikan:** Perbaiki sintaks rekaman di `/etc/bind/db.nusantara.id`, tingkatkan serial SOA, dan jalankan `sudo systemctl restart named`.
8. **Verifikasi:** `sudo named-checkzone nusantara.id /etc/bind/db.nusantara.id` mengembalikan `OK`; `dig @10.0.1.10 www.nusantara.id +short` mengembalikan `10.0.2.10`.
9. **Pencegahan:** Selalu jalankan `named-checkconf -z` sebelum `systemctl reload named`; gunakan `validate: 'named-checkzone nusantara.id %s'` yang Mungkin.
- *Penalaran & Pengorbanan Diagnostik:* `systemctl reload named` menyimpan zona valid lama di memori jika satu zona memiliki kesalahan sintaksis, sedangkan `restart` menggagalkan seluruh daemon. Menjalankan `named-checkconf -z` sebelum salah satu operasi menemukan kesalahan tanpa waktu henti.

### Skenario 2: Catatan SOA Salah (`int-mail.nusantara.id`)
1. **Kondisi awal:** File zona `/etc/bind/db.nusantara.id` telah diperbarui dengan data baru, namun penyelesai masih menyajikan IP lama atau cache `NXDOMAIN` terlalu lama.
2. **Gejala:** `dig @10.0.1.10 nusantara.id SOA` menampilkan serial lama (`2026010101`), MNAME tidak valid (`localhost.`), atau TTL cache negatif yang berlebihan (`86400`).
3. **Bukti diagnostik:** Output `dig @10.0.1.10 nusantara.id SOA +short` `localhost. admin.nusantara.id. 2026010101 3600 600 604800 86400`.
4. **Hipotesis:** SOA MNAME tidak menunjuk ke NS otoritatif, atau serial tidak bertambah setelah diedit.
5. **Metode isolasi:** Bandingkan serial SOA di `/etc/bind/db.nusantara.id` dengan `dig @10.0.1.10 nusantara.id SOA` dan log transfer sekunder.
6. **Akar penyebab:** Administrator mengedit catatan A tanpa menambah serial SOA `YYYYMMDDNN`, atau meninggalkan templat `localhost.` di MNAME.
7. **Perbaikan:** Setel SOA MNAME ke `int-mail.nusantara.id.` (atau `int-mail.nusantara.id.` jika lokasinya sama), kenaikan serial (mis., `2026112901`), setel TTL cache negatif ke `300`, dan jalankan `sudo rndc reload`.
8. **Verifikasi:** `dig @10.0.1.10 nusantara.id SOA +short` mencerminkan MNAME resmi dan serial baru.
9. **Pencegahan:** Terapkan penambahan serial `YYYYMMDDNN` melalui templat Ansible/CI.
- *Penalaran Diagnostik & Pengorbanan:* Menetapkan TTL cache negatif ke `300`s (5 menit) dan bukan `86400`s (24 jam) mencegah kesalahan ketik sementara meracuni cache hilir selama satu hari penuh, dengan sedikit biaya volume kueri `NXDOMAIN` yang sedikit lebih tinggi.

### Skenario 3: Catatan PTR Hilang (`int-mail.nusantara.id`)
1. **Kondisi awal:** DNS penerusan berfungsi untuk `int-mail.nusantara.id` (`10.0.1.10`), tetapi pencarian terbalik gagal.
2. **Gejala:** `dig @10.0.1.10 -x 10.0.1.10` mengembalikan `NXDOMAIN`; Log Postfix/SSH/LDAP menunjukkan peringatan DNS terbalik.
3. **Bukti diagnostik:** `dig @10.0.1.10 -x 10.0.1.10` menunjukkan `status: NXDOMAIN` dan bagian `AUTHORITY` untuk `1.0.10.in-addr.arpa`.
4. **Hipotesis:** `1.0.10.in-addr.arpa` tidak dideklarasikan di `named.conf.local`, atau `30 PTR int-mail.nusantara.id.` hilang dari file zona terbalik.
5. **Metode isolasi:** Periksa `/etc/bind/named.conf.local` untuk `zone "1.0.10.in-addr.arpa"` dan periksa `/etc/bind/db.10.0.1`.
6. **Akar penyebab:** Catatan `30 IN PTR int-mail.nusantara.id.` tidak ada (atau titik akhir `.` yang menyebabkan `int-mail.nusantara.id.1.0.10.in-addr.arpa` tidak ada).
7. **Perbaikan:** Tambahkan `30 IN PTR int-mail.nusantara.id.` ke `/etc/bind/db.10.0.1`, tambahkan serial SOA, validasi dengan `named-checkzone`, dan `rndc reload`.
8. **Verifikasi:** `dig @10.0.1.10 -x 10.0.1.10 +short` mengembalikan `int-mail.nusantara.id.`.
9. **Pencegahan:** Pertahankan definisi rekaman maju/mundur yang berpasangan dalam satu kamus YAML yang Mungkin.
- *Penalaran & Pengorbanan Diagnostik:* Memeriksa bagian `AUTHORITY` di `dig` segera membedakan "zona tidak dimuat" (tidak ada SOA lokal) dari "catatan hilang di dalam zona yang dimuat" (SOA `1.0.10.in-addr.arpa` lokal dikembalikan).

### Skenario 4: Kegagalan Pengikatan LDAP (`int-mail.nusantara.id`)
1. **Kondisi awal:** OpenVPN, Postfix, atau `ldapwhoami` mencoba mengikat ke `ldaps://int-mail.nusantara.id` (`10.0.1.10`, `vmbr3=INT`).
2. **Gejala:** `ldap_bind: Invalid credentials (49)` atau `Can't contact LDAP server (-1)`.
3. **Bukti diagnostik:** `ldapwhoami -H ldaps://int-mail.nusantara.id -D "uid=boaz,ou=People,dc=nusantara,dc=id" -w 'Skill39!'` gagal; `journalctl -u slapd` menunjukkan `TLS: error:0A000086:SSL routines::certificate verify failed` atau `slapd` tidak mendengarkan di `636`.
4. **Hipotesis:** `slapd` tidak mendengarkan di `ldaps:///` (port `636`), kunci pribadi TLS tidak dapat dibaca oleh `openldap`, atau kata sandi pengikatan/DN salah.
5. **Metode isolasi:** Jalankan `ss -tulpn | grep 636`, uji `openssl s_client -connect 10.0.1.10:636`, dan uji `ldapwhoami -Y EXTERNAL -H ldapi:///` lokal.
6. **Akar penyebab:** `/etc/default/slapd` kehilangan `ldaps:///` di `SLAPD_SERVICES`, atau kunci sertifikat yang dimiliki oleh `root:root` (`0600`) dan bukan `openldap:openldap` (`0640`).
7. **Perbaikan:** Tambahkan `ldaps:///` ke `SLAPD_SERVICES`, atur `chgrp openldap` dan `0640` pada kunci pribadi LDAP, dan `sudo systemctl restart slapd`.
8. **Verifikasi:** `ldapwhoami -H ldaps://int-mail.nusantara.id -D "uid=boaz,ou=People,dc=nusantara,dc=id" -w 'Skill39!'` mengembalikan `dn:uid=boaz,ou=People,dc=nusantara,dc=id`.
9. **Pencegahan:** Verifikasi `ss -tulpn | grep -E '389|636'` dan `ldapwhoami` setelah perubahan `slapd` atau PKI.
- *Penalaran Diagnostik & Pengorbanan:* Menguji `ldapi:///` secara lokal mengisolasi kesehatan daemon `slapd` dari lapisan jaringan/TLS; `0640 root:openldap` memberikan akses baca ke `slapd` tanpa membuat kunci dapat dibaca dunia (`0644`).

### Skenario 5: DN Basis LDAP Salah (`int-mail.nusantara.id` / Klien)
1. **Kondisi awal:** Aplikasi (OpenVPN/Dovecot/Postfix) atau admin menjalankan pencarian LDAP untuk `boaz`.
2. **Gejala:** Entri `ldap_search: No such object (32)` atau `0` dikembalikan meskipun `boaz` ada di OpenLDAP.
3. **Bukti diagnostik:** `ldapsearch -x -H ldaps://int-mail.nusantara.id -b "ou=Users,dc=nusantara,dc=id" "(uid=boaz)"` mengembalikan `result: 32 No such object`.
4. **Hipotesis:** DN Basis penelusuran merujuk pada `ou=Users` (atau `dc=example,dc=com`) dan bukan `ou=People,dc=nusantara,dc=id`.
5. **Metode isolasi:** Basis kueri `dc=nusantara,dc=id` dengan `(objectClass=organizationalUnit)` untuk mencantumkan OU sebenarnya.
6. **Akar penyebab:** Direktif `base` / `user_base` salah dikonfigurasi di Dovecot (`/etc/dovecot/dovecot-ldap.conf.ext`), Postfix, atau kueri klien.
7. **Perbaikan:** Perbarui DN Basis ke `ou=People,dc=nusantara,dc=id` (atau `dc=nusantara,dc=id`) dan muat ulang layanan yang memakan waktu.
8. **Verifikasi:** `ldapsearch -x -H ldaps://int-mail.nusantara.id -b "ou=People,dc=nusantara,dc=id" "(uid=boaz)" dn` mengembalikan `dn: uid=boaz,ou=People,dc=nusantara,dc=id`.
9. **Pencegahan:** Standarisasi `ldap_base_dn: "dc=nusantara,dc=id"` sebagai variabel global Ansible `group_vars/all.yml`.
- *Penalaran & Pengorbanan Diagnostik:* Pencarian di `dc=nusantara,dc=id` dengan `scope = subtree` tahan terhadap reorganisasi OU, sedangkan menyematkan `ou=People` mengurangi cakupan pencarian dan meningkatkan kinerja pada direktori besar.

### Skenario 6: Keanggotaan/Filter Grup LDAP Tidak Valid
1. **Kondisi awal:** `boaz` ada di `ou=People`, dan `cn=sysadmin,ou=Groups,dc=nusantara,dc=id` ada, tetapi otorisasi grup gagal.
2. **Gejala:** Layanan dengan gerbang grup (VPN/sudo/PAM) menolak `boaz` meskipun autentikasi kata sandi berhasil.
3. **Bukti diagnostik:** `ldapsearch -x -H ldaps://int-mail.nusantara.id -b "ou=Groups,dc=nusantara,dc=id" "(member=uid=boaz,ou=People,dc=nusantara,dc=id)"` mengembalikan hasil `0`.
4. **Hipotesis:** Direktori menggunakan `posixGroup` (`memberUid: boaz`), sedangkan kueri filter klien `groupOfNames` (`member: uid=boaz,...`), atau `boaz` tidak pernah ditambahkan ke `memberUid`.
5. **Metode isolasi:** Periksa objek grup secara langsung: `ldapsearch -x -H ldaps://int-mail.nusantara.id -b "cn=sysadmin,ou=Groups,dc=nusantara,dc=id"`.
6. **Akar penyebab:** Skema/atribut tidak cocok (`memberUid` vs `member`) atau atribut `memberUid: boaz` hilang.
7. **Perbaikan:** Tambahkan `memberUid: boaz` melalui `ldapmodify` (atau sejajarkan filter klien ke `(memberUid=%u)`).
8. **Verifikasi:** `ldapsearch -x -H ldaps://int-mail.nusantara.id -b "ou=Groups,dc=nusantara,dc=id" "(memberUid=boaz)" cn` mengembalikan `cn: sysadmin`.
9. **Pencegahan:** Dokumentasikan dan terapkan satu grup objectClass (`posixGroup` atau `groupOfNames`) di semua layanan.
- *Penalaran Diagnostik & Pengorbanan:* `posixGroup` (`memberUid`) menyimpan nama pengguna kosong (sederhana untuk NSS/PAM), sedangkan `groupOfNames` (`member`) menyimpan DN lengkap (diperlukan untuk overlay `memberOf`). Mencampur kedua skema menyebabkan kegagalan otorisasi diam-diam.

### Skenario 7: X.509 SAN yang salah (`web-lb.nusantara.id`)
1. **Kondisi awal:** Sertifikat TLS baru yang dihasilkan oleh `int-mail.nusantara.id` dan diterapkan ke HAProxy (`10.0.2.10`, `vmbr4=DMZ`).
2. **Gejala:** `curl https://www.int.nusantara.id` gagal dengan `SSL: no alternative certificate subject name matches target host name 'www.int.nusantara.id'`.
3. **Bukti diagnostik:** `openssl s_client -connect www.int.nusantara.id:443 -servername www.int.nusantara.id 2>/dev/null | openssl x509 -noout -ext subjectAltName` hanya menunjukkan `DNS:www.nusantara.id`.
4. **Hipotesis:** File ekstensi CSR/penandatangan menghilangkan `DNS:www.int.nusantara.id` (TLS modern mengabaikan `CN` dan memerlukan `SAN` per RFC 6125).
5. **Metode isolasi:** Periksa sertifikat PEM yang diterapkan di `web-lb.nusantara.id` dengan `openssl x509 -in /etc/haproxy/certs/nusantara.pem -noout -ext subjectAltName`.
6. **Akar penyebab:** Sertifikat ditandatangani tanpa `-extfile` yang berisi semua entri `DNS:` SAN yang diperlukan.
7. **Perbaikan:** Terbitkan ulang sertifikat dari `int-mail.nusantara.id` dengan `subjectAltName = DNS:www.nusantara.id, DNS:www.int.nusantara.id, DNS:int-mail.nusantara.id`, terapkan gabungan `.pem` (cert + key + chain) ke HAProxy, dan `systemctl reload haproxy`.
8. **Verifikasi:** `curl -fsS -I https://www.int.nusantara.id` mengembalikan `HTTP/2 200`.
9. **Pencegahan:** Simpan daftar SAN di templat OpenSSL `.ext` yang dikontrol versi dan tegaskan SAN di M16 Check 8.
- *Penalaran & Pengorbanan Diagnostik:* Satu sertifikat multi-SAN menyederhanakan pengelolaan HAProxy dibandingkan dengan sertifikat SNI terpisah per vhost, dengan imbalan menerbitkan ulang bundel setiap kali subdomain baru ditambahkan.

### Skenario 8: CA Tidak Tepercaya (`client.nusantara.id`)
1. **Kondisi awal:** `client.nusantara.id` (`200.200.200.25400`, `vmbr2=WAN`) mencoba HTTPS ke `www.nusantara.id`.
2. **Gejala:** `curl: (60) SSL certificate problem: unable to get local issuer certificate`.
3. **Bukti diagnostik:** `openssl s_client -connect www.nusantara.id:443` mencetak `Verify return code: 21 (unable to verify the first certificate)`.
4. **Hipotesis:** `ca.pem` hilang dari `/etc/ssl/certs/ca-certificates.crt`, atau disalin tanpa ekstensi `.crt` sebelum menjalankan `update-ca-certificates`.
5. **Metode isolasi:** Uji `curl --cacert /tmp/ca.pem https://www.nusantara.id`. Jika berhasil, rantai server valid dan penyimpanan kepercayaan klien tidak memiliki CA.
6. **Akar penyebab:** `/usr/local/share/ca-certificates/nusantara-ca.crt` hilang atau `update-ca-certificates` tidak dijalankan.
7. **Perbaikan:** `sudo install -m 0644 /tmp/ca.pem /usr/local/share/ca-certificates/nusantara-ca.crt && sudo update-ca-certificates`.
8. **Verifikasi:** `curl -fsS -I https://www.nusantara.id` berhasil tanpa `--cacert` atau `-k`.
9. **Pencegahan:** Penyediaan `ca-certificates` melalui Ansible dengan handler untuk `update-ca-certificates`.
- *Penalaran & Pengorbanan Diagnostik:* Menggunakan `--cacert` untuk sementara mengisolasi kepercayaan klien dari bug rantai server; menggunakan masker `-k` keduanya dan dilarang.

### Skenario 9: Sertifikat TLS Kedaluwarsa (`web-lb.nusantara.id` / `int-mail.nusantara.id`)
1. **Kondisi awal:** Stempel waktu sertifikat server `notAfter` sudah lewat (atau jam sistem melompat lebih cepat).
2. **Gejala:** `curl: (60) SSL certificate problem: certificate has expired`.
3. **Bukti diagnostik:** `openssl s_client -connect www.nusantara.id:443 2>/dev/null | openssl x509 -noout -dates` menunjukkan `notAfter` < `date -u` saat ini.
4. **Hipotesis:** Sertifikat telah habis masa berlakunya, atau NTP/chrony clock yang miring menempatkan klien/server di luar jendela validitas.
5. **Metode isolasi:** Jalankan `timedatectl` di klien dan server; bandingkan `date -u` dengan `notBefore`/`notAfter`.
6. **Akar penyebab:** Sertifikat berumur pendek telah habis masa berlakunya (atau `int-mail.nusantara.id` ditandatangani dengan `-days 1`).
7. **Perbaikan:** Menandatangani ulang sertifikat dengan validitas yang sesuai (misalnya `-days 365`), memperbarui `/etc/haproxy/certs/nusantara.pem`, dan `systemctl reload haproxy`.
8. **Verifikasi:** `openssl s_client ...` mengembalikan `Verify return code: 0 (ok)`.
9. **Pencegahan:** Pantau masa berlaku sertifikat (`openssl x509 -checkend 2592000`) dan biarkan `chrony`/`systemd-timesyncd` tetap aktif.
- *Penalaran Diagnostik & Pengorbanan:* Memeriksa `timedatectl` terlebih dahulu mencegah penerbitan ulang sertifikat valid yang tidak perlu ketika pemulihan snapshot VM menyebabkan penyimpangan jam.

### Skenario 10: Layanan Nginx Down (`web-01` / `web-02`)
1. **Kondisi awal:** Nginx pada `web-lb.nusantara.id` (`10.0.2.10`, `vmbr3=INT`) terhenti atau gagal dimulai.
2. **Gejala:** `https://www.int.nusantara.id` mengembalikan `503 Service Unavailable` dari HAProxy.
3. **Bukti diagnostik:** `curl -I http://10.0.2.10` mengembalikan `Connection refused`; pada `web-02`, `systemctl status nginx` menampilkan `inactive (dead)` atau `failed`.
4. **Hipotesis:** Nginx mogok, dihentikan, atau validasi konfigurasi gagal (`nginx -t`) saat memuat ulang.
5. **Metode isolasi:** Pada `web-02`, jalankan `sudo nginx -t`, `sudo ss -tulpn | grep 80`, dan `sudo journalctl -u nginx -n 30`.
6. **Akar penyebab:** Kesalahan sintaksis di `/etc/nginx/sites-enabled/` (misalnya `;` hilang) atau konflik port `80`.
7. **Perbaikan:** Perbaiki kesalahan sintaksis, verifikasi pass `sudo nginx -t`, dan jalankan `sudo systemctl start nginx`.
8. **Verifikasi:** `curl -I http://10.0.2.10` mengembalikan `200 OK`; `https://www.int.nusantara.id` mengembalikan `200 OK`.
9. **Pencegahan:** Selalu jalankan `nginx -t` sebelum `systemctl reload nginx` (atau gunakan Ansible `validate: 'nginx -t -c %s'`).
- *Penalaran Diagnostik & Pengorbanan:* `Connection refused` (TCP RST) segera membuktikan paket telah mencapai `10.0.2.10` dan tidak ada yang mendengarkan di `:80`, mengesampingkan `nftables` `drop` (yang menyebabkan waktu tunggu senyap).

### Skenario 11: Pemeriksaan Kesehatan Backend HAProxy Gagal (`web-lb.nusantara.id`)
1. **Kondisi awal:** `web-01` Nginx sedang berjalan (`curl http://10.0.2.11` mengembalikan `200` atau `301`), namun HAProxy menandainya sebagai `DOWN`.
2. **Gejala:** HAProxy mengembalikan `503 Service Unavailable` atau merutekan 100% lalu lintas menjauh dari `web-01`.
3. **Bukti diagnostik:** `echo "show stat" | sudo socat stdio /run/haproxy/admin.sock | cut -d, -f1,2,18,37` menunjukkan `L7STS/404` atau `L4CON` `DOWN`.
4. **Hipotesis:** HAProxy `option httpchk` mengharapkan `200 OK` pada `/`, namun Nginx mengembalikan `404` atau `301`, atau `nftables` memblokir `proxy -> web-01:80`.
5. **Metode isolasi:** Dari `web-lb.nusantara.id`, jalankan `curl -i http://10.0.2.11/` untuk melihat kode status HTTP yang sebenarnya.
6. **Akar penyebab:** Ketidakcocokan `http-check expect status 200` (misalnya, `/healthz` hilang di Nginx) atau penurunan firewall antara `10.0.2.10` dan `10.0.2.11`.
7. **Perbaikan:** Sejajarkan `option httpchk GET /healthz` dengan titik akhir `200 OK` khusus di Nginx (atau perbaiki firewall), lalu `sudo systemctl reload haproxy`.
8. **Verifikasi:** Statistik HAProxy menunjukkan `UP` (`L7OK/200`).
9. **Pencegahan:** Uji URI pemeriksaan kesehatan langsung dari `web-lb.nusantara.id` selama penerapan.
- *Penalaran & Pengorbanan Diagnostik:* Kueri `/run/haproxy/admin.sock` membedakan `L4CON` (kegagalan jaringan/soket) dari `L7STS/301` atau `L7STS/404` (ketidakcocokan status HTTP) dalam satu perintah.

### Skenario 12: Rantai / Kait `nftables` Salah (`fw.nusantara.id`)
1. **Kondisi awal:** Aturan firewall ditambahkan ke `fw.nusantara.id` untuk mengizinkan lalu lintas `tun0 -> vmbr3=INT`, namun INT tetap tidak dapat dijangkau dari VPN.
2. **Gejala:** `ping 10.0.1.10` dari `client.nusantara.id` (lebih dari `tun0`) habis dengan paket hilang 100%.
3. **Bukti diagnostik:** `sudo nft list ruleset` menunjukkan `iifname "tun0" oifname "eth_int" accept` ditempatkan di dalam `chain input` dan bukan `chain forward` (atau ditempatkan *setelah* aturan `drop`).
4. **Hipotesis:** Paket transit yang dirutekan melintasi hook `forward` Netfilter, bukan `input` (yang hanya ditujukan untuk paket yang ditujukan ke `fw.nusantara.id` itu sendiri).
5. **Metode isolasi:** Tambahkan `log prefix "NFT-DROP: "` sementara sebelum kebijakan akhir rantai `forward` dan perhatikan `journalctl -k -f` saat melakukan ping.
6. **Akar penyebab:** Aturan ditempatkan di `chain input` dan bukan `chain forward`, atau kebijakan `forward` `drop` dievaluasi sebelum aturan `accept`.
7. **Perbaikan:** Pindahkan `iifname "tun0" oifname "eth_int" accept` ke `chain forward` di atas aturan `drop` di `/etc/nftables.conf`, validasi dengan `nft -c -f /etc/nftables.conf`, dan `systemctl reload nftables`.
8. **Verifikasi:** `ping -c 2 10.0.1.10` dari `client.nusantara.id` berhasil.
9. **Pencegahan:** Gunakan `nft list chain inet filter forward` untuk mengaudit urutan aturan yang tepat.
- *Penalaran & Pengorbanan Diagnostik:* Jangan pernah menggunakan `nft flush ruleset` untuk "menguji"—ini akan membuka seluruh firewall (`vmbr2=WAN` -> `vmbr3=INT`) dan menutupi cacat aturan yang sebenarnya. `log prefix` mengisolasi kait jatuh yang tepat dengan aman.

### Skenario 13: Penerusan IPv4 Hilang (`fw.nusantara.id`)
1. **Kondisi awal:** Aturan `nftables` `forward` adalah `accept`, dan ada rute, namun tidak ada paket yang melintasi antara `vmbr2=WAN`, `vmbr4=DMZ`, `vmbr3=INT`, dan `tun0`.
2. **Gejala:** `client.nusantara.id` dapat melakukan ping ke `10.0.10.1` (`gw`), tetapi tidak dapat melakukan ping ke `10.0.1.10` atau `10.0.1.10`.
3. **Bukti diagnostik:** `sysctl net.ipv4.ip_forward` di `fw.nusantara.id` menampilkan `net.ipv4.ip_forward = 0`.
4. **Hipotesis:** Perutean IPv4 kernel Linux antar antarmuka dinonaktifkan.
5. **Metode isolasi:** Periksa `sysctl net.ipv4.ip_forward` dan `/etc/sysctl.d/*.conf`.
6. **Akar penyebab:** `net.ipv4.ip_forward = 1` tidak pernah disetel atau hanya diterapkan sementara melalui `sysctl -w` dan hilang saat reboot.
7. **Perbaikan:** Pertahankan `net.ipv4.ip_forward = 1` di `/etc/sysctl.d/99-router.conf` dan terapkan dengan `sudo sysctl --system`.
8. **Verifikasi:** `sysctl net.ipv4.ip_forward` mengembalikan `1`; `ping 10.0.1.10` berhasil.
9. **Pencegahan:** Kelola `/etc/sysctl.d/99-router.conf` melalui Ansible `ansible.posix.sysctl`.
- *Penalaran & Pengorbanan Diagnostik:* `sysctl -w` bersifat sementara; bertahan di `/etc/sysctl.d/99-router.conf` memastikan `99-` mengesampingkan default distro sebelumnya (`50-`, `10-`).

### Skenario 14: NAT Rusak — Penyamaran / DNAT (`fw.nusantara.id`)
1. **Kondisi awal:** Host internal tidak dapat menjangkau WAN (`vmbr2=WAN`), atau klien WAN tidak dapat menjangkau `www.nusantara.id` melalui `200.200.200.254:443`.
2. **Gejala:** `curl https://200.200.200.254` dari waktu habis WAN; `tcpdump -n` pada `vmbr4=DMZ` menunjukkan paket tidak pernah sampai atau balasan tidak pernah kembali.
3. **Bukti diagnostik:** `sudo nft list table ip nat` menunjukkan aturan DNAT `prerouting` yang hilang atau `masquerade` terikat ke `oifname` yang salah (mis., `eth0`, bukan `ens3`).
4. **Hipotesis:** Nama antarmuka tidak cocok atau tidak ada prioritas `hook prerouting`/`postrouting` di `nftables`.
5. **Metode isolasi:** Jalankan `ip -br link` untuk mendapatkan nama NIC yang tepat dan bandingkan dengan `sudo nft list table ip nat`; jalankan `sudo tcpdump -ni any port 443` selama upaya koneksi.
6. **Akar penyebab:** Nama antarmuka salah di `oifname`/`iifname` atau aturan `dnat to 10.0.2.10:443` tidak ada.
7. **Perbaikan:** Perbaiki nama antarmuka dan aturan `dnat`/`masquerade` di `/etc/nftables.conf`, validasi dengan `nft -c -f`, dan muat ulang `nftables`.
8. **Verifikasi:** `curl -I --resolve www.nusantara.id:443:200.200.200.254 https://www.nusantara.id` mengembalikan `200 OK` dari WAN.
9. **Pencegahan:** Referensikan nama antarmuka secara dinamis melalui fakta yang mungkin terjadi (`ansible_default_ipv4.interface`).
- *Penalaran & Pengorbanan Diagnostik:* `nftables` mengevaluasi `iifname`/`oifname` sebagai pencocokan string yang tepat; jika nama antarmuka yang dapat diprediksi (`ens3` vs `eth0`) berbeda antar VM, aturan secara diam-diam gagal untuk dicocokkan tanpa menimbulkan kesalahan sintaksis.

### Skenario 15: Rute VPN Hilang (`fw.nusantara.id` / `client.nusantara.id`)
1. **Kondisi awal:** OpenVPN terhubung (`tun0` mendapatkan `10.0.10.x`), dan `ping 10.0.10.1` berhasil, tetapi `10.0.1.0/24` (`vmbr3=INT`) tidak dapat dijangkau.
2. **Gejala:** `ping 10.0.1.10` merutekan `eth0` (`vmbr2=WAN`) atau mengembalikan `Network is unreachable` / waktu habis.
3. **Bukti diagnostik:** `ip route get 10.0.1.10` di `client.nusantara.id` menunjukkan `via 200.200.200.254 dev eth0`, bukan `dev tun0`.
4. **Hipotesis:** Server OpenVPN `/etc/openvpn/server/server.conf` tidak memiliki `push "route 10.0.1.0 255.255.255.0"` (atau `route-nopull` disetel di klien).
5. **Metode isolasi:** Periksa `PUSH_REPLY` di log OpenVPN klien (`verb 3`) dan `ip route show dev tun0`.
6. **Akar penyebab:** `push "route 10.0.1.0 255.255.255.0"` dan `push "route 10.0.2.0 255.255.255.0"` di `server.conf` tidak ada.
7. **Perbaikan:** Tambahkan kedua arahan `push "route ..."` ke `/etc/openvpn/server/server.conf`, mulai ulang `openvpn-server@server`, dan sambungkan kembali klien.
8. **Verifikasi:** `ip route get 10.0.1.10` menunjukkan `dev tun0`.
9. **Pencegahan:** Tegaskan `ip route | grep 10.0.1.0/24` dalam skrip verifikasi pasca-VPN.
- *Penalaran Diagnostik & Pengorbanan:* `ip route get <dest>` menanyakan FIB kernel secara langsung antarmuka dan IP sumber mana yang akan digunakan, sehingga menghilangkan dugaan saat membaca tabel perutean yang panjang.

### Skenario 16: Gagal Otentikasi LDAP OpenVPN (`fw.nusantara.id`)
1. **Kondisi awal:** `client.nusantara.id` terhubung ke `200.200.200.254:1194` dengan `/etc/openvpn/auth/user.txt`.
2. **Gejala:** Klien mencatat `AUTH: Received control message: AUTH_FAILED` dan keluar.
3. **Bukti diagnostik:** `journalctl -u openvpn-server@server` menunjukkan kesalahan pengikatan `TLS Auth Error: Auth Username/Password verification failed for peer` atau PAM/LDAP.
4. **Hipotesis:** Kata sandi/nama pengguna buruk di `user.txt`, akhir baris CRLF, atau konektivitas PAM/LDAP rusak dari `fw.nusantara.id` ke `10.0.1.10` (`vmbr3=INT`).
5. **Metode isolasi:** Uji `ldapwhoami -H ldaps://int-mail.nusantara.id -D "uid=boaz,ou=People,dc=nusantara,dc=id" -w 'Skill39!'` dari `fw.nusantara.id`, dan periksa `cat -A /etc/openvpn/auth/user.txt` di klien.
6. **Akar penyebab:** `user.txt` memiliki spasi tambahan/kata sandi salah, atau `nslcd`/`pam_ldap` di `gw` tidak dapat menjangkau/mempercayai `int-mail.nusantara.id`.
7. **Perbaikan:** Perbaiki `user.txt` (atau kepercayaan `nslcd.conf` / CA pada `fw.nusantara.id`) dan mulai ulang `nslcd` / sambungkan kembali OpenVPN.
8. **Verifikasi:** Log klien `Initialization Sequence Completed`.
9. **Pencegahan:** Jangan pernah mengedit `user.txt` di Windows; memvalidasi ikatan LDAP dari `fw.nusantara.id` secara independen.
- *Penalaran & Pengorbanan Diagnostik:* `cat -A` mengungkapkan `\r` (`^M`) dan spasi tambahan (`$`) yang tidak terlihat yang disembunyikan oleh `cat`.

### Skenario 17: Antrean Email Postfix Terjebak (`int-mail.nusantara.id`)
1. **Kondisi awal:** Email yang dikirim melalui port `587` atau Roundcube diterima oleh Postfix (`250 OK`), tetapi tidak pernah sampai di `Maildir`.
2. **Gejala:** Kotak Masuk Penerima tetap kosong; `mailq` menampilkan pesan dalam status `deferred`.
3. **Bukti diagnostik:** `mailq` mencetak `(connect to int-mail.nusantara.id[private/dovecot-lmtp]: No such file or directory)` atau `(Host or domain name not found)`.
4. **Hipotesis:** Postfix `virtual_transport` (soket Dovecot LMTP) tidak dapat dijangkau, atau chroot `/var/spool/postfix/etc/resolv.conf` sudah basi.
5. **Metode isolasi:** Jalankan `postqueue -p`, periksa `/var/log/mail.log`, dan periksa `ls -l /var/spool/postfix/private/dovecot-lmtp`.
6. **Akar penyebab:** Listener Dovecot `service lmtp` di `/etc/dovecot/conf.d/10-master.conf` tidak dikonfigurasi di dalam `/var/spool/postfix/private/dovecot-lmtp` (atau `dovecot` tidak aktif).
7. **Perbaikan:** Konfigurasikan pendengar unix LMTP Dovecot di `/var/spool/postfix/private/dovecot-lmtp` (`user = postfix`, `group = postfix`, `mode = 0600`), mulai ulang Dovecot, dan jalankan `sudo postqueue -f`.
8. **Verifikasi:** `mailq` melaporkan `Mail queue is empty`; pesan muncul di `Maildir/new/`.
9. **Pencegahan:** Pantau `mailq | grep -c '^[A-F0-9]'` sebagai bagian dari pemeriksaan kesehatan.
- *Penalaran Diagnostik & Pengorbanan:* Postfix menjalankan daemon `smtp`/`lmtp` yang di-chroot di `/var/spool/postfix` secara default di Debian, jadi Dovecot harus menempatkan soket Unix-nya *di dalam* `/var/spool/postfix/private/`.

### Skenario 18: Kesalahan Izin Kotak Surat Dovecot (`int-mail.nusantara.id`)
1. **Kondisi awal:** Postfix mengirimkan email atau log pengguna ke Dovecot IMAPS/Roundcube.
2. **Gejala:** Log dovecot `Error: chdir(/var/mail/vhosts/nusantara.id/boaz/) failed: Permission denied` atau `Internal error occurred`.
3. **Bukti diagnostik:** `journalctl -u dovecot` menunjukkan `stat(/var/mail/vhosts/nusantara.id/boaz/Maildir) failed: Permission denied (euid=5000(vmail) egid=5000(vmail))`.
4. **Hipotesis:** `/var/mail/vhosts/` dimiliki oleh `root:root`, bukan `vmail:vmail` (UID/GID `5000`).
5. **Metode isolasi:** Jalankan `ls -ld /var/mail/vhosts /var/mail/vhosts/nusantara.id/boaz` dan `id vmail`.
6. **Akar penyebab:** Direktori dibuat secara manual sebagai `root` tanpa `chown -R vmail:vmail /var/mail/vhosts`.
7. **Perbaikan:** `sudo chown -R vmail:vmail /var/mail/vhosts && sudo chmod -R 0700 /var/mail/vhosts`.
8. **Verifikasi:** `doveadm mailbox status -u boaz@nusantara.id all INBOX` berhasil tanpa kesalahan.
9. **Pencegahan:** Kelola kepemilikan `/var/mail/vhosts` (`owner: vmail`, `group: vmail`) melalui Ansible.
- *Penalaran & Pengorbanan Diagnostik:* Menggunakan `0700` di `vmail:vmail` melindungi privasi email pengguna sekaligus mengizinkan akses penuh `vmail` UID (`5000`) Dovecot; jangan pernah menggunakan `chmod 777`.

### Skenario 19: Kemungkinan Kesalahan Sintaks YAML / Jinja2 (`web-02.nusantara.id`)
1. **Kondisi awal:** Playbook atau template diedit pada `web-02.nusantara.id` (`vmbr1=MGMT`).
2. **Gejala:** `ansible-playbook site.yml` segera dibatalkan dengan `ERROR! We were unable to read either as JSON nor YAML` atau `Syntax Error while loading YAML`.
3. **Bukti diagnostik:** Kesalahan menunjuk ke file dan baris/kolom yang sama (misalnya, `roles/nginx/tasks/main.yml: line 14, column 7`).
4. **Hipotesis:** Karakter tab digunakan sebagai pengganti spasi, indentasi tidak konsisten, atau titik dua tanpa tanda kutip `:` di dalam nilai string.
5. **Metode isolasi:** Jalankan `ansible-playbook --syntax-check site.yml` dan `yamllint .`.
6. **Akar penyebab:** Ketidakcocokan lekukan 3 spasi atau Jinja2 `{{ var }}` yang tidak diberi tanda kutip memulai sebuah nilai.
7. **Perbaikan:** String kutipan yang mengandung `:` atau dimulai dengan `{{ }}`, perbaiki indentasi 2 spasi.
8. **Verifikasi:** `ansible-playbook --syntax-check site.yml` keluar dari `0`.
9. **Pencegahan:** Aktifkan hook pra-komit `yamllint` dan `ansible-lint`.
- *Penalaran & Pengorbanan Diagnostik:* `--syntax-check` mem-parsing semua YAML/Jinja2 secara lokal dalam <1 detik tanpa menyentuh host jarak jauh melalui SSH.

### Skenario 20: Kemungkinan Tugas Non-Idempoten (`web-02.nusantara.id`)
1. **Kondisi awal:** Playbook berjalan dengan baik pada eksekusi pertama, namun melaporkan `changed` pada setiap eksekusi berikutnya.
2. **Gejala:** Proses kedua `ansible-playbook site.yml` melaporkan `changed=3`, bukan `changed=0`.
3. **Bukti diagnostik:** Sorotan keluaran tugas `ansible.builtin.shell` atau `command` (misalnya, `update-ca-certificates` atau `useradd` / `openssl`) yang dijalankan tanpa syarat.
4. **Hipotesis:** Tugas penting `shell`/`command` tidak memiliki pelindung `creates:` atau `changed_when:`, atau templat mengeluarkan stempel waktu dinamis (`ansible_date_time`).
5. **Metode isolasi:** Jalankan kembali dengan `--diff --check` untuk melihat perbedaan tugas dan file mana yang memicu `changed`.
6. **Akar penyebab:** Modul `shell` atau konten templat non-deterministik tidak dicentang.
7. **Perbaikan:** Ganti `shell` dengan modul idempoten asli (`ansible.builtin.user`, `copy`, `template`) atau tambahkan `args: { creates: ... }` / `changed_when: false`.
8. **Verifikasi:** Jalankan `ansible-playbook site.yml` dua kali; laporan putaran kedua `changed=0, failed=0`.
9. **Pencegahan:** Terapkan pemeriksaan `changed=0` di Pemeriksaan M16 23/24.
- *Penalaran & Pengorbanan Diagnostik:* Tugas yang tidak idempoten memicu pengendali `notify:` yang tidak perlu (mis., memulai ulang `nginx` atau `haproxy` setiap kali dijalankan), menyebabkan pemadaman mikro selama proses kepatuhan rutin.

### Skenario 21: Kegagalan DNS Pasca-VPN (`client.nusantara.id`)
1. **Kondisi awal:** `sudo openvpn --config /etc/openvpn/client/client.ovpn` terhubung dengan rapi (`Initialization Sequence Completed`).
2. **Gejala:** `ping 10.0.1.10` berhasil, tetapi `curl https://www.int.nusantara.id` gagal dengan `Could not resolve host: www.int.nusantara.id`.
3. **Bukti diagnostik:** `cat /etc/resolv.conf` masih menampilkan `nameserver 200.200.200.254` atau `8.8.8.8`, bukan `10.0.1.10`.
4. **Hipotesis:** Server tidak mendorong `dhcp-option DNS 10.0.1.10`, atau klien tidak memiliki `script-security 2` + `up /etc/openvpn/update-resolv-conf` (atau `openresolv` tidak diinstal).
5. **Metode isolasi:** Periksa log klien OpenVPN untuk `PUSH_REPLY.*dhcp-option DNS`, periksa `which resolvconf`, dan periksa `/etc/resolv.conf`.
6. **Akar penyebab:** Paket `openresolv` tidak ada atau kait `up`/`down` di `/etc/openvpn/client/client.ovpn` dihilangkan.
7. **Perbaikan:** `sudo apt install -y openresolv`, pastikan `script-security 2` dan `up/down /etc/openvpn/update-resolv-conf` ada di `client.ovpn`, dan mulai ulang OpenVPN.
8. **Verifikasi:** `cat /etc/resolv.conf` mencantumkan `nameserver 10.0.1.10` terlebih dahulu; `dig +short www.int.nusantara.id` terselesaikan.
9. **Pencegahan:** Verifikasi resolusi DNS segera setelah `tun0` muncul dalam pengujian klien otomatis.
- *Penalaran Diagnostik & Pengorbanan:* Pengoperan `ping 10.0.1.10` membuktikan perutean L3 dan `nftables` `forward` sehat, segera mempersempit radius ledakan ke DNS (`resolv.conf` / `ns1`).

---

## G. Anatomi Komando

### 1. `tcpdump` (Isolasi Tingkat Paket)

#### A. Masalah & Motivasi
Log dan batas waktu `curl` memberi tahu Anda *bahwa* koneksi gagal, bukan *di mana* paket mati. `tcpdump` menangkap frame kernel langsung di setiap antarmuka (`eth0`, `tun0`, `vmbr4=DMZ`, `vmbr3=INT`) untuk membuktikan apakah sebuah paket tiba, dijatuhkan oleh `nftables`, atau tidak memiliki rute kembali.

#### B. Identitas Perintah
- **Biner:** `/usr/bin/tcpdump`
- **Paket:** `tcpdump` (ditautkan dengan `libpcap`)
- **Hulu:** Grup Tcpdump (`tcpdump.org`)

#### C. Tata Bahasa Sintaks

```text
tcpdump [-n] [-i <iface>] [-c <count>] [-v|-vv] [-w <file.pcap>] [BPF_expression]
```


#### D. Penjelasan Token demi Token

```bash
sudo tcpdump -ni any host 10.0.1.10 and port 587 -c 10
```


| Tanda | Peran | Penjelasan |
| :--- | :--- | :--- |
| `sudo` | Pembungkus hak istimewa | Diperlukan untuk `CAP_NET_RAW` + `CAP_NET_ADMIN` untuk membuka soket mentah `AF_PACKET` |
| `tcpdump` | Pengendus paket | Menangkap dan mendekode frame jaringan yang cocok dengan filter BPF |
| `-n` | Nonaktifkan pencarian DNS/port | **Kritis:** mencegah `tcpdump` terhenti pada DNS terbalik ketika DNS rusak |
| `-i any` | Tangkap antarmuka | Mendengarkan di semua antarmuka secara bersamaan (`eth0`, `tun0`, dll.) menggunakan mode masak Linux |
| `host 10.0.1.10 and port 587` | penyaring BPF | Filter Paket Berkeley tingkat kernel; menjatuhkan bingkai yang tidak cocok sebelum salinan ruang pengguna |
| `-c 10` | Batas paket | Keluar dengan bersih setelah 10 paket yang cocok |

#### E. Analisis Keputusan Rekayasa
- **Selalu lewati `-n`:** Tanpa `-n`, `tcpdump` mengeluarkan pencarian PTR untuk setiap IP yang diambil—jika `ns1` (`10.0.1.10`) adalah komponen yang rusak, `tcpdump` hang selama 5–10 detik per paket.
- **`-i any` vs. NIC tertentu (`-i ens3`):** `-i any` menunjukkan paket yang masuk di `tun0` dan keluar di `eth_int` dalam satu terminal, membuktikan penerusan/NAT dalam satu tampilan; catatan `-i any` menonaktifkan mode promiscuous.

#### F. Semantik I/O
- **Masukan:** Frame kernel mentah `AF_PACKET`.
- **Output:** Ringkasan paket dengan stempel waktu ke `stdout`; menangkap statistik (`N packets captured`) ke `stderr`.
- **Efek Samping:** Read-only (menempatkan NIC tertentu ke mode promiscuous kecuali `-p` atau `-i any` digunakan).
- **Status Keluar:** `0` saat keluar bersih; `1` karena sintaks BPF tidak valid atau izin ditolak.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```text
10:15:01.123456 tun0  In  IP 10.0.10.2.51234 > 10.0.1.10.587: Flags [S], seq 12345, win 64240, length 0
10:15:01.123890 eth2  Out IP 10.0.10.2.51234 > 10.0.1.10.587: Flags [S], seq 12345, win 64240, length 0
10:15:01.124102 eth2  In  IP 10.0.1.10.587 > 10.0.10.2.51234: Flags [S.], seq 67890, ack 12346, length 0
```


#### H. Variasi & Contoh Kontra
- **Berlaku (Simpan untuk Wireshark):** `sudo tcpdump -ni any -w /tmp/cap.pcap port 443`
- **Contoh tandingan (`-n` Hilang selama pemadaman DNS):** `sudo tcpdump -i any port 53` terhenti saat mencoba menyelesaikan IP server DNS itu sendiri.

#### I. Verifikasi & Pemecahan Masalah
- `[S]` terlihat di `tun0` `In`, **tidak** di `eth_int` `Out` -> `gw` `ip_forward=0` atau `nftables` `forward` drop.
- `[S]` terlihat di `eth_int` `Out`, tidak ada balasan `[S.]` -> layanan target turun atau rute pulang tidak sesuai target.

#### J. Penemuan & Transfer
- `man 8 tcpdump`, `man 7 pcap-filter`
- **Transfer Distro:** Identik dengan Debian dan RHEL.

---

### 2. `ss` (Statistik Soket)

#### A. Masalah & Motivasi
Sebelum menyalahkan `nftables` atau merutekan `Connection refused` atau batas waktu, Anda harus membuktikan bahwa daemon benar-benar mendengarkan alamat dan port IPv4/IPv6 yang diharapkan (`0.0.0.0:443` vs `127.0.0.1:443`). `ss` menanyakan antarmuka `netlink` (`sock_diag`) kernel secara langsung, menggantikan `netstat` yang sudah tidak digunakan lagi.

#### B. Identitas Perintah
- **Biner:** `/usr/bin/ss`
- **Paket:** `iproute2` (Debian `main`; RHEL `iproute`)
- **Upstream:** Pengelola Linux `iproute2`

#### C. Tata Bahasa Sintaks

```text
ss [-t] [-u] [-l] [-p] [-n] [filter]
```


#### D. Penjelasan Token demi Token

```bash
sudo ss -tulpn | grep -E ':(53|80|443|587|636|993)\b'
```


| Tanda | Peran | Penjelasan |
| :--- | :--- | :--- |
| `sudo` | Pembungkus hak istimewa | Diperlukan agar `-p` membaca `/proc/<pid>/fd` daemon milik root |
| `ss` | Inspektur soket | Kueri kernel `tcp_diag` / `udp_diag` melalui Netlink |
| `-t` | penyaring TCP | Menampilkan soket TCP |
| `-u` | penyaring UDP | Menampilkan soket UDP (misalnya, `1194` OpenVPN, `53` BIND9) |
| `-l` | Hanya mendengarkan | Filter ke soket server `LISTEN` / `UNCONN` (tidak termasuk koneksi klien sementara) |
| `-p` | Info proses | Mencetak `users:(("haproxy",pid=1234,fd=7))` |
| `-n` | Port numerik | Mencetak `:443` dan bukan `:https` (lebih cepat dan tidak ambigu) |

#### E. Analisis Keputusan Rekayasa
- **`ss` vs. `netstat`:** `netstat` mem-parsing file teks `/proc/net/tcp` dan lambat/tidak terpelihara; `ss` menggunakan Netlink biner `sock_diag` dan cepat O(1) bahkan dengan ribuan soket.
- **Selalu periksa `Local Address`:** Layanan yang terikat ke `127.0.0.1:389` melewati `ss -tulpn | grep 389` jika Anda tidak membaca kolom IP, namun menolak semua koneksi jarak jauh!

#### F. Semantik I/O
- **Masukan:** Kernel Netlink `NETLINK_SOCK_DIAG`.
- **Output:** Daftar soket tabel ke `stdout`.
- **Efek Samping:** Tidak ada (hanya baca).
- **Status Keluar:** `0` jika berhasil; bukan nol pada ekspresi filter yang tidak valid.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```text
Netid State  Recv-Q Send-Q Local Address:Port  Peer Address:Port Process
tcp   LISTEN 0      4096   0.0.0.0:443         0.0.0.0:*         users:(("haproxy",pid=912,fd=6))
udp   UNCONN 0      0      0.0.0.0:1194        0.0.0.0:*         users:(("openvpn",pid=845,fd=5))
```


#### H. Variasi & Contoh Kontra
- **Valid (Periksa Koneksi yang Ada):** `ss -tnp state established '( dport = :636 or sport = :636 )'`
- **Contoh tandingan (Menghilangkan `sudo` dengan `-p`):** Nama proses dihilangkan secara diam-diam untuk daemon yang dimiliki root (`haproxy`, `slapd`, `openvpn`).

#### I. Verifikasi & Pemecahan Masalah
- Output kosong untuk port `636` -> `slapd` hilang `ldaps:///` di `/etc/default/slapd`.
- Terikat ke `127.0.0.1:80` -> Nginx/Postfix `listen` / `inet_interfaces` salah dikonfigurasi hanya untuk loopback.

#### J. Penemuan & Transfer
- `man 8 ss`, `ss --help`
- **Transfer Distro:** Identik dengan Debian dan RHEL.

---

### 3. `nft` (nftables CLI)

#### A. Masalah & Motivasi
Selama pemadaman, menebak aturan firewall mana yang menjatuhkan paket akan menyebabkan solusi `nft flush ruleset` yang berbahaya. `nft` memungkinkan para insinyur memeriksa tabel Netfilter yang aktif, rantai, penghitung paket, dan pemeriksaan sintaksis `/etc/nftables.conf` sebelum menerapkan perubahan.

#### B. Identitas Perintah
- **Biner:** `/usr/sbin/nft`
- **Paket:** `nftables` (Debian `main`; RHEL `nftables`)
- **Hulu:** Proyek Netfilter (`netfilter.org`)

#### C. Tata Bahasa Sintaks

```text
nft [-c] [-a] [-n] <command> [args...]
```


#### D. Penjelasan Token demi Token

```bash
sudo nft -c -f /etc/nftables.conf
sudo nft -a list chain inet filter forward
```


| Tanda | Peran | Penjelasan |
| :--- | :--- | :--- |
| `sudo` | Pembungkus hak istimewa | Diperlukan bagi `CAP_NET_ADMIN` untuk membaca/memodifikasi tabel kernel Netfilter |
| `nft` | CLI Netfilter | Berkomunikasi dengan subsistem kernel `nf_tables` melalui Netlink |
| `-c` (`--check`) | Validator uji coba | Parsing `/etc/nftables.conf` tanpa mengubah aturan kernel langsung |
| `-f <file>` | Masukan berkas | Memuat kumpulan aturan dari file |
| `-a` (`--handle`) | Pegangan aturan | Mencetak `# handle N` pada setiap aturan untuk bedah `delete rule ... handle N` |
| `list chain inet filter forward` | Inspeksi | Hanya menampilkan rantai `forward` di `inet filter` (bukan keseluruhan aturan) |

#### E. Analisis Keputusan Rekayasa
- **`nft -c -f` sebelum `systemctl reload nftables`:** Kesalahan sintaksis di `/etc/nftables.conf` menyebabkan pemuatan ulang `nftables.service` gagal; memeriksa dengan `-c` terlebih dahulu mencegah status firewall yang rusak.
- **Penghitung (`counter`) pada aturan drop/accept:** Menambahkan `counter` ke aturan utama (`iifname "tun0" oifname "eth_int" counter accept`) memungkinkan Anda memverifikasi secara real-time apakah paket memenuhi aturan tersebut.

#### F. Semantik I/O
- **Masukan:** Perintah CLI atau `/etc/nftables.conf`.
- **Output:** Aturan/daftar rantai ke `stdout`; kesalahan sintaksis dengan nomor baris ke `stderr`.
- **Efek Samping:** `list` dan `-c` bersifat hanya-baca; `-f` (tanpa `-c`) secara atom menggantikan/memperbarui tabel kernel Netfilter.
- **Status Keluar:** `0` pada sintaks yang valid / berhasil; `1` pada sintaksis atau kesalahan Netlink.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```text
table inet filter {
  chain forward {
    type filter hook forward priority filter; policy drop;
    ct state established,related accept # handle 4
    iifname "tun0" oifname "eth_int" accept # handle 5
  }
}
```


#### H. Variasi & Contoh Kontra
- **Valid (Pelacakan Paket Langsung):** `sudo nft add rule inet filter forward ip daddr 10.0.1.10 meta nftrace set 1` diikuti oleh `sudo nft monitor trace`.
- **Counterexample (`nft flush ruleset`):** Menghapus semua firewall dan NAT (`prerouting`/`postrouting`), merusak DNAT DMZ dan mengekspos `vmbr3=INT` ke `vmbr2=WAN`.

#### I. Verifikasi & Pemecahan Masalah
- `policy drop` dengan aturan ditempatkan *di bawah* `drop` tanpa syarat -> aturan tidak pernah tercapai; menyusun ulang di `/etc/nftables.conf`.

#### J. Penemuan & Transfer
- `man 8 nft`, `wiki.nftables.org`
- **Transfer Distro:** Biner `nft` identik di Debian 12 dan RHEL 9 (RHEL `firewalld` menggunakan `nftables` sebagai backendnya).

---

## H. Anatomi Konfigurasi

### 1.`/etc/nftables.conf` (`fw.nusantara.id`)
#### Anatomi Tingkat Karakter

```nft
#!/usr/sbin/nft -f
flush ruleset

table inet filter {
    chain forward {
        type filter hook forward priority 0; policy drop;
        ct state established,related accept
        iifname "tun0" oifname "ens4" accept
    }
}
```

- **Shebang (`#!/usr/sbin/nft -f`):** Memungkinkan `/etc/nftables.conf` dieksekusi langsung sebagai skrip (`nft -f`).
- **Titik koma (`;`):** Pemisah pernyataan wajib di dalam definisi rantai (`type filter hook forward priority 0; policy drop;`). Menghilangkan `;` menyebabkan kesalahan parser.
- **Kutipan Ganda (`"tun0"`, `"ens4"`):** Nama antarmuka (`iifname`/`oifname`) harus berupa string yang diberi tanda petik. `iifname` menyelesaikan nama antarmuka secara dinamis pada waktu evaluasi paket (penting untuk `tun0`, yang mungkin tidak ada saat boot sebelum OpenVPN dimulai!).

#### Anatomi Tingkat Semantik
- **`table inet filter`:** Kelompok `inet` memproses IPv4 dan IPv6 dalam satu tabel; `ip nat` digunakan untuk IPv4 `prerouting` DNAT dan `postrouting` `masquerade`.
- **`hook forward` vs `hook input`:** Paket transit (`client` -> `gw` -> `mail`) **jangan pernah** memasukkan `input` atau `output`; mereka melintasi `prerouting` -> `forward` -> `postrouting`.
- **Penggantian Atom:** `flush ruleset` di dalam `/etc/nftables.conf` berjalan di dalam transaksi Netlink tunggal saat dimuat dengan `nft -f`, sehingga mencegah kondisi balapan.

### 2.`/etc/sysctl.d/99-router.conf` (`fw.nusantara.id`)
#### Anatomi Tingkat Karakter & Tingkat Semantik

```ini
net.ipv4.ip_forward = 1
```

- **Urutan Leksikal:** `systemd-sysctl` membaca `/etc/sysctl.d/*.conf` dalam urutan leksikografis ASCII; `99-` memastikannya mengesampingkan file distro sebelumnya.
- **Validasi & Penerapan:** `sudo sysctl --system` memuat semua drop-in; `sysctl net.ipv4.ip_forward` memverifikasi kernel `/proc/sys/net/ipv4/ip_forward` sama dengan `1`.

##### Bedah Rekayasa Direktif Demi Direktif (Rekayasa Kegagalan & Pemulihan)

1. **`flush ruleset` (Atomisitas Transaksi Netfilter)**
   - **Apa yang dikontrol:** Menghapus semua tabel dan rantai netfilter kernel sebelum menerapkan ruleset baru.
   - **Mekanisme pemulihan kesalahan:** Saat memulihkan diri dari kesalahan konfigurasi firewall yang mengunci lalu lintas, mengeksekusi `nft -f /etc/nftables.conf` memastikan bahwa aturan yang rusak atau tumpang tindih dihapus dalam operasi Netlink atomik yang sama yang memulihkan pemfilteran yang valid. Jika file pengganti memiliki kesalahan sintaksis, kernel membatalkan transaksi secara utuh, mencegah pemutusan total layanan.

2. **`ct state established,related accept` (Pengawal Jalur Balik Stateful)**
   - **Apa yang dikontrol:** Pelacakan koneksi dua arah melalui tabel `nf_conntrack`.
   - **Perangkap Jalur Balik Asimetris:** Jika administrator menambahkan aturan forward yang mengizinkan koneksi keluar dari `tun0` ke `INT`, tetapi lupa menyertakan `ct state established,related accept`, paket SYN keluar mencapai server, tetapi paket balasan SYN-ACK dari server dibuang oleh firewall! Klien akan hang selamanya menunggu jabat tangan TCP.

3. **`net.ipv4.ip_forward = 1` (Mesin Forwarding FIB Kernel)**
   - **Apa yang dikontrol:** Mengaktifkan kernel Linux untuk merutekan paket IPv4 antar antarmuka jaringan yang berbeda.
   - **Pembuang Senyap:** Ketika `net.ipv4.ip_forward = 0`, stack IP Layer 3 kernel membuang setiap paket transit masuk yang IP tujuannya tidak cocok dengan alamat IP antarmuka yang ditetapkan secara lokal. Tidak ada error ICMP atau log firewall yang dihasilkan; lalu lintas lenyap begitu saja tanpa jejak!

---

#### Variasi Bermakna & Pemecahan Masalah

- **Melacak Paket yang Dibuang Secara Real-Time:** Untuk menentukan dengan tepat aturan nftables mana yang membuang paket selama triase kegagalan:
  `sudo nft add rule inet filter forward ip daddr 10.0.1.10 meta nftrace set 1 && sudo nft monitor trace`

| Pola Kesalahan Konfigurasi | Jenis Kegagalan | Error / Gejala Diagnostik yang Teramati | Akar Masalah & Perbaikan Tepat |
| :--- | :--- | :--- | :--- |
| `ip_forward` disetel ke 0 | Blackout Perutean Total | Semua lalu lintas antar-VLAN dan klien VPN terhenti; ping ke firewall berhasil, ping melewati firewall gagal. | Penerusan kernel FIB dinonaktifkan. Perbaikan: `echo 1 > /proc/sys/net/ipv4/ip_forward` dan verifikasi `/etc/sysctl.d/99-router.conf`. |
| `ct state` dihilangkan di forward chain | Jabat Tangan Hang | Klien mengirim TCP SYN, server menerimanya, tetapi klien tidak pernah menerima SYN-ACK. | Paket kembali dibuang oleh kebijakan drop forward default. Perbaikan: Tambahkan `ct state established,related accept` di bagian atas `chain forward`. |
| Ketidaksesuaian nama antarmuka (`ens4` vs `eth1`) | Ketidakcocokan Aturan Antarmuka | Lalu lintas melalui antarmuka baru dibuang; aturan `nftables` tidak pernah menambah penghitung paket. | Penamaan antarmuka yang tidak konsisten di seluruh kernel Debian. Perbaikan: Periksa nama sebenarnya dengan `ip -br link` dan perbarui `/etc/nftables.conf`. |

---

## I. Matriks Verifikasi

Setiap skenario kegagalan di atas dipetakan langsung ke satu atau lebih **25 Pemeriksaan Integrasi M16** (lihat [troubleshooting-index.md](../troubleshooting-index.md)).

---

## J. Mode Kegagalan Umum

- **Mengejar gejala tanpa isolasi:** Mengedit HAProxy saat Nginx tidak aktif, atau menonaktifkan `nftables` alih-alih memperbaiki satu aturan `forward`.
- **Lupa `-n` di `tcpdump`:** Menyebabkan hang beberapa detik ketika DNS (`10.0.1.10`) adalah komponen yang rusak.

---

## K. Lab Injeksi Kesalahan & Pemecahan Masalah

### Simulasi Pemulihan Jangka Waktu LKS 2026 Lengkap (60 Menit)
Instruktur atau mitra memasukkan **5 kesalahan simultan** dari 21 skenario di atas (misalnya, Skenario 3 PTR Hilang, Skenario 7 SAN Salah, Skenario 12 Rantai `nftables` Salah, Skenario 17 Antrean Postfix macet, Skenario 21 Kegagalan DNS Pasca-VPN).

**Aturan Keterlibatan:**
1. Anda **tidak** boleh melakukan flush `nftables` (`nft flush ruleset`) atau menonaktifkan verifikasi TLS (`curl -k`).
2. Mulailah dengan menjalankan **rangkaian verifikasi 25 titik M16** untuk menghasilkan peta kegagalan dasar.
3. Kelompokkan kegagalan berdasarkan urutan ketergantungan: **Layer 3/NAT (`gw`) -> DNS (`ns1`) -> PKI/LDAP -> HAProxy/Nginx -> Mail -> Client**.
4. Untuk setiap kesalahan, dokumentasikan seluruh 9 bagian sebelum menerapkan perbaikan.
5. Target: Semua 25 M16 memeriksa `PASS` dalam waktu 60 menit.

---

## L. Pengerasan Keamanan

Jangan pernah "memperbaiki" kegagalan dengan melemahkan kontrol keamanan:
- Jangan **jangan** tetapkan kebijakan `nftables` `forward` ke `accept`.
- Jangan **jangan** `chmod 777` `/var/mail/vhosts` atau `/etc/openvpn/auth/user.txt`.
- Jangan **jangan** menonaktifkan `remote-cert-tls server` atau `tls-version-min`.

---

## M. Kesiapan Otomatisasi

Ubah setiap perbaikan penyebab utama menjadi tugas yang Mungkin atau pemeriksaan `validate:` sehingga kesalahan manusia yang sama tidak dapat terulang pada penerapan di masa mendatang.

---

## N. Kriteria Penyelesaian

Milestone 17 selesai ketika Anda memiliki:
- [ ] Mendiagnosis dan menyelesaikan semua 21 skenario kegagalan menggunakan metode 9 bagian.
- [ ] Lulus simulasi pemulihan multi-kesalahan LKS 2026 selama 60 menit dengan semua pemeriksaan 25 M16 berwarna hijau.

---

## O. Pertanyaan Pos Pemeriksaan

1. Klien melalui OpenVPN dapat `ping 10.0.2.10` dan `curl --resolve www.int.nusantara.id:443:10.0.2.10 https://www.int.nusantara.id` berhasil, tetapi `curl https://www.int.nusantara.id` gagal. Lapisan manakah yang rusak dan mengapa?
2. `mailq` menunjukkan `(connect to int-mail.nusantara.id[private/dovecot-lmtp]: No such file or directory)`. Dua daemon manakah yang terlibat dan bagaimana Anda mengisolasi penyebabnya?
3. Mengapa `ansible-playbook site.yml` yang melaporkan `changed=1` pada proses kedua menunjukkan adanya risiko produksi?

---

## P. Bacaan Lebih Lanjut

- Halaman manual Linux `nft(8)`, `tcpdump(8)`, `ss(8)`, `journalctl(1)`
- MENGIKAT 9 `named-checkzone(8)` & `rndc(8)`
- OpenSSL `openssl-s_client(1ssl)` & `openssl-x509(1ssl)`
- Postfiks `postqueue(1)` & `postconf(5)`; Tempat perlindungan merpati `doveadm(1)`
- Rekayasa Sistem: Brendan Gregg, *Kinerja Sistem* (Metode USE & Pemecahan Masalah Sistematis)
