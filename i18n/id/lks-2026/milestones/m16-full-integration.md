---
i18n:
  source: lks-2026/milestones/m16-full-integration.md
  source_hash: 4d9dd64e618a
  status: translated
---

# Milestone 16 — Integrasi Penuh End-to-End

> **Cakupan:** Seluruh Node Nusantara (`gw`, `ns1`, `proxy`, `web-dmz`, `ldap`, `web-int`, `mail`, `ca/mgmt`, `client`)  
> **OS Utama:** Debian 12 (Kutu Buku)  
> **Pemetaan Jembatan:** `vmbr1=MGMT`, `vmbr2=WAN`, `vmbr3=INT`, `vmbr4=DMZ`  
> **Cakupan Verifikasi:** Seluruh 25 Titik Integrasi End-to-End  

---

## A. Tujuan Pembelajaran

Dengan menyelesaikan pencapaian ini, Anda akan memvalidasi seluruh tumpukan perusahaan LKS 2026 Nusantara sebagai satu sistem yang kohesif, bukan layanan yang terisolasi. Secara khusus, Anda akan:

1. Memetakan dan melacak setiap ketergantungan lintas layanan di bidang WAN (`vmbr2=WAN`), DMZ (`vmbr4=DMZ`), INT (`vmbr3=INT`), VPN (`tun0`), dan MGMT (`vmbr1=MGMT`).
2. Jalankan dan tafsirkan semua **25 pemeriksaan integrasi objektif** yang mencakup DNS, LDAP, PKI/TLS, HTTPS/HAProxy, perutean `nftables`/NAT, OpenVPN, email Postfix/Dovecot/Roundcube, idempotensi yang mungkin terjadi, dan isolasi MGMT TCP `9000`.
3. Buktikan ketersediaan tinggi (failover backend HAProxy) dan batasan keamanan (isolasi WAN-ke-INT, pembatasan bidang MGMT) tanpa memutus lalu lintas produksi.

---

## B.Prasyarat

Semua pencapaian komponen **M00 hingga M15** harus diselesaikan:
- **M00–M02:** Basis Debian 12 node, pengalamatan statis pada `vmbr1=MGMT`, `vmbr2=WAN`, `vmbr3=INT`, `vmbr4=DMZ`, `gw.nusantara.id` `nftables` & penerusan IPv4.
- **M03:** `ns1.nusantara.id` BIND9 zona maju & mundur yang berwenang.
- **M04:** `ca.int.nusantara.id` PKI internal & sertifikat yang ditandatangani.
- **M05–M06:** Direktori OpenLDAP `ldap.int.nusantara.id`, pengguna `boaz`, dan entri POSIX/grup.
- **M07–M08:** Penghentian TLS `proxy.nusantara.id` HAProxy & backend Nginx `web-dmz` / `web-int`.
- **M09–M10:** Server OpenVPN `gw.nusantara.id` dengan autentikasi LDAP & rute yang didorong/DNS.
- **M11–M12:** `mail.int.nusantara.id` Postfix (`587`), Dovecot (`993`), email web Roundcube.
- **M13–M14:** Bidang kontrol yang memungkinkan pada `172.20.0.14` (`vmbr1=MGMT`) yang mengelola pengguna & Nginx secara idempoten + MGMT TCP `9000`.
- **M15:** `client.nusantara.id` (`boaz`, `ca.pem` tepercaya, OpenVPN terhubung).

---

## C. Pernyataan Masalah & Konteks Dunia Nyata

Dalam rekayasa sistem dunia nyata, 90% pemadaman terjadi di **batas layanan**, bukan di dalam satu daemon. Server Nginx dapat meneruskan `nginx -t` sambil mengembalikan `503` melalui HAProxy karena aturan firewall atau ketidakcocokan jalur pemeriksaan kesehatan; Postfix dapat mendengarkan pada port `587` saat menolak email karena OpenLDAP TLS kedaluwarsa; Ansible dapat berhasil pada run 1 sambil mematahkan idempotensi pada run 2.

Pengujian integrasi menyeluruh menyeluruh menggantikan asumsi ("layanan berjalan") dengan **bukti tingkat protokol** di seluruh 25 kontrak integrasi.

---

## D. Konsep & Teori Inti

### 1. Pemisahan Pesawat Pertahanan Mendalam
Arsitektur Nusantara menerapkan pemisahan ketat pada lima bidang jaringan yang dipetakan ke jembatan Proxmox:
- **WAN (`vmbr2=WAN`, `200.200.200.0/24`):** Jaringan eksternal tidak tepercaya; hanya `gw.nusantara.id` (`200.200.200.1`) yang diekspos, mengizinkan DNAT ke DMZ HTTP/HTTPS (`80`/`443`) dan OpenVPN (`1194/udp`).
- **DMZ (`vmbr4=DMZ`, `10.10.10.0/24`):** Hosting perimeter semi-tepercaya `ns1` (`10.10.10.10`), `proxy` (`10.10.10.20`), dan `web-dmz` (`10.10.10.30`–`31`).
- **INT (`vmbr3=INT`, `10.20.20.0/24`):** Hosting inti tepercaya `ldap` (`10.20.20.10`), `web-int` (`10.20.20.20`), dan `mail` (`10.20.20.30`). Tidak dapat dijangkau langsung dari `vmbr2=WAN`.
- **VPN (`tun0`, `10.8.0.0/24`):** Terowongan pejuang jalan terautentikasi di `gw.nusantara.id` memberikan akses terkontrol ke DMZ dan INT.
- **MGMT (`vmbr1=MGMT`, `172.20.0.0/24`):** Bidang administrasi out-of-band untuk SSH, Ansible, distribusi CA, dan pemantauan/TCP `9000`.

### 2. Rantai Ketergantungan & Radius Ledakan
Setiap alur kerja yang dihadapi pengguna adalah ketergantungan Directed Acyclic Graph (DAG):
- **Email Web (`int-mail.nusantara.id`):** `OpenVPN (UDP 1194 + LDAP)` -> `BIND9 (10.10.10.10)` -> `CA Trust (ca.pem)` -> `HAProxy (443)` -> `Roundcube (Nginx/PHP)` -> `Dovecot (IMAPS 993)` + `Postfix (587)` -> `OpenLDAP (389/636)`.

---

## E. Arsitektur & Aliran Data

### Peta Ketergantungan Layanan LKS 2026 Lengkap

```mermaid
flowchart TB
    subgraph ClientPlane["vmbr2=WAN / Client Plane (200.200.200.0/24)"]
        CLIENT["client.nusantara.id<br/>200.200.200.100<br/>ca.pem trusted | tun0: 10.8.0.x"]
    end

    subgraph Perimeter["Gateway & Firewall (gw.nusantara.id)"]
        NFT["nftables<br/>prerouting DNAT | forward | postrouting MASQ"]
        OVPN["OpenVPN Server<br/>UDP 1194 | tun0: 10.8.0.1"]
    end

    subgraph DMZ["vmbr4=DMZ (10.10.10.0/24)"]
        DNS["ns1.nusantara.id (BIND9)<br/>10.10.10.10:53<br/>Forward & Reverse Zones"]
        HAPROXY["proxy.nusantara.id (HAProxy)<br/>10.10.10.20:80/443<br/>TLS Termination & LB"]
        WEBDMZ1["web-dmz-1 (Nginx)<br/>10.10.10.30:80"]
        WEBDMZ2["web-dmz-2 (Nginx)<br/>10.10.10.31:80"]
    end

    subgraph INT["vmbr3=INT (10.20.20.0/24)"]
        LDAP["ldap.int.nusantara.id (OpenLDAP)<br/>10.20.20.10:389/636<br/>dc=nusantara,dc=id"]
        WEBINT["web-int.int.nusantara.id (Nginx)<br/>10.20.20.20:80"]
        MAIL["mail.int.nusantara.id<br/>10.20.20.30<br/>Postfix 587 | Dovecot 993 | Roundcube"]
    end

    subgraph MGMT["vmbr1=MGMT (172.20.0.0/24)"]
        CA["ca.int.nusantara.id<br/>Internal Root CA"]
        ANSIBLE["mgmt.nusantara.id<br/>Ansible Control + TCP 9000"]
    end

    CLIENT -- "WAN HTTPS 80/443" --> NFT
    CLIENT -- "VPN UDP 1194" --> OVPN
    NFT -- "DNAT 80/443" --> HAPROXY
    OVPN -- "Auth User" --> LDAP
    OVPN -- "Push DNS 10.10.10.10 + Routes" --> CLIENT
    CLIENT -- "DNS Queries (tun0)" --> DNS

    HAPROXY -- "HTTP 80 LB + Health Check" --> WEBDMZ1
    HAPROXY -- "HTTP 80 LB + Health Check" --> WEBDMZ2
    HAPROXY -- "ACL: www.int.nusantara.id" --> WEBINT
    HAPROXY -- "ACL: int-mail.nusantara.id" --> MAIL

    MAIL -- "SASL / User Lookup" --> LDAP
    MAIL -- "DNS MX / PTR" --> DNS

    CA -. "Signs X.509 Certs" .-> HAPROXY
    CA -. "Signs X.509 Certs" .-> OVPN
    CA -. "Signs X.509 Certs" .-> LDAP
    CA -. "Signs X.509 Certs" .-> MAIL
    CA -. "Trust Anchor (ca.pem)" .-> CLIENT

    ANSIBLE -. "SSH + Playbooks (vmbr1=MGMT)" .-> DMZ
    ANSIBLE -. "SSH + Playbooks (vmbr1=MGMT)" .-> INT
    ANSIBLE -. "TCP 9000 MGMT Service" .-> ClientPlane
```


---

## F. Implementasi Langkah demi Langkah (25 Pemeriksaan Integrasi)

Jalankan 25 pemeriksaan ini secara berurutan dari `client.nusantara.id` (dengan OpenVPN aktif) atau dari host kontrol/gateway yang ditunjuk seperti yang disebutkan.

### Grup 1: Resolusi DNS (Pemeriksaan 1–3)

1. **Periksa 1 — Respon Resmi DNS:**
   ``` pesta
   gali @10.10.10.10 nusantara.id SOA +norecurse +noall +jawaban +otoritas
   gali @10.10.10.10 int.nusantara.id NS +norecurse
   ```
   - *Lulus:* Kumpulan bendera `aa` (Jawaban Resmi), `NOERROR`, SOA MNAME `ns1.nusantara.id.`.
   - *Penalaran & Pengorbanan Diagnostik:* `+norecurse` memaksa BIND9 untuk menjawab secara ketat dari memori zona otoritatif lokal daripada meneruskan/berulang. Jika `aa` hilang, `ns1` bertindak sebagai penerus cache atau gagal memuat zona. Menggunakan `+norecurse` menghindari kesalahan positif dari entri cache yang basi.

2. **Periksa 2 — Resolusi Penerusan DNS:**
   ``` pesta
   for h di www.nusantara.id www.int.nusantara.id int-mail.nusantara.id ldap.int.nusantara.id; lakukan
     gema -n "$h -> "; gali @10.10.10.10 +pendek "$h"
   selesai
   ```
   - *Lulus:* Setiap FQDN menyelesaikan IP `vmbr4=DMZ` / `vmbr3=INT` yang diharapkan tanpa `NXDOMAIN` atau `SERVFAIL`.
   - *Penalaran & Pengorbanan Diagnostik:* Menanyakan `@10.10.10.10` secara eksplisit mengisolasi kebenaran BIND9 dari perilaku kait `/etc/resolv.conf` (diuji secara terpisah di Pemeriksaan 18). Jika `@10.10.10.10` berhasil sementara `dig` gagal, kesalahan ada pada hook `update-resolv-conf` OpenVPN, bukan BIND9.

3. **Periksa 3 — Resolusi DNS Reverse PTR:**
   ``` pesta
   gali @10.10.10.10 -x 10.10.10.10 +pendek
   gali @10.10.10.10 -x 10.20.20.10 +pendek
   gali @10.10.10.10 -x 10.20.20.30 +pendek
   ```
   - *Lulus:* Mengembalikan FQDN kanonik (`ns1.nusantara.id.`, `ldap.int.nusantara.id.`, `mail.int.nusantara.id.`).
   - *Penalaran Diagnostik & Pengorbanan:* Postfix, OpenSSH, dan SASL/Kerberos mengandalkan catatan PTR untuk validasi identitas rekan dan pemeriksaan anti-spam. Kegagalan umum adalah menghilangkan titik akhir `.` di `db.10.20.20`, menyebabkan BIND9 menambahkan `.20.20.10.in-addr.arpa`.

### Grup 2: Direktori OpenLDAP (Pemeriksaan 4–6)

4. **Periksa 4 — Pengikatan LDAP (TLS/StartTLS):**
   ``` pesta
   ldapwhoami -H ldaps://ldap.int.nusantara.id -D "uid=boaz,ou=People,dc=nusantara,dc=id" -w 'Skill39!'
   ```
   - *Lulus:* `dn:uid=boaz,ou=People,dc=nusantara,dc=id`.
   - *Penalaran & Pengorbanan Diagnostik:* Menggunakan `ldaps://` (port `636`) membuktikan secara bersamaan bahwa DNS menyelesaikan `ldap.int.nusantara.id`, `gw` meneruskan `tun0 -> vmbr3=INT`, `slapd` mengaktifkan `ldaps:///`, `slapd` dapat membaca kunci TLS-nya, dan hash `boaz` `userPassword` cocok dengan `Skill39!`. Pengujian dengan pencarian anonim `-x` saja akan melewatkan hash kata sandi dan ACL yang rusak.

5. **Periksa 5 — Pencarian LDAP:**
   ``` pesta
   ldapsearch -x -H ldaps://ldap.int.nusantara.id -b "dc=nusantara,dc=id" "(uid=boaz)" cn mail uidNumber
   ```
   - *Lulus:* Mengembalikan entri `boaz` dengan `mail: boaz@nusantara.id` dan `result: 0 Success`.
   - *Penalaran Diagnostik & Pengorbanan:* Memverifikasi atribut skema direktori (`mail`, `uidNumber`) yang digunakan oleh Dovecot (`user_attrs`), Postfix (`virtual_mailbox_maps`), dan NSS/PAM.

6. **Periksa 6 — Keanggotaan Grup LDAP:**
   ``` pesta
   ldapsearch -x -H ldaps://ldap.int.nusantara.id -b "ou=Grup,dc=nusantara,dc=id" "(memberUid=boaz)" cn
   ```
   - *Lulus:* Mengembalikan grup yang diharapkan (misalnya, `cn: sysadmin` atau `cn: vpnusers`).
   - *Penalaran & Pengorbanan Diagnostik:* Mengonfirmasi penyelarasan skema `posixGroup` (`memberUid`) vs. `groupOfNames` (`member`). Ketidakcocokan di sini secara diam-diam memutus akses VPN/SSH yang diberi gerbang grup bahkan ketika Pemeriksaan 4 berhasil.

### Grup 3: PKI & TLS Trust (Pemeriksaan 7–8)

7. **Pemeriksaan 7 — Rantai Kepercayaan Internal CA:**
   ``` pesta
   openssl verifikasi /etc/ssl/certs/nusantara-ca.pem
   ```
   - *Lulus:* `OK` (kode keluar `0`).
   - *Penalaran & Pengorbanan Diagnostik:* Membuktikan `/usr/local/share/ca-certificates/nusantara-ca.crt` dikompilasi oleh `update-ca-certificates` menjadi `/etc/ssl/certs/` dengan symlink hash subjek yang valid. Pengujian hanya dengan `curl -k` menyembunyikan kegagalan ini sepenuhnya.

8. **Periksa 8 — SAN & Validitas Sertifikat TLS:**
   ``` pesta
   gema | openssl s_client -koneksikan www.int.nusantara.id:443 -nama server www.int.nusantara.id 2>/dev/null \
     | openssl x509 -noout -subjek -tanggal -ext subjekAltName
   ```
   - *Lulus:* `Verify return code: 0 (ok)`, valid `notBefore`/`notAfter`, SAN termasuk `DNS:www.int.nusantara.id`.
   - *Penalaran Diagnostik & Pengorbanan:* `-servername` mengirimkan TLS SNI sehingga HAProxy memilih sertifikat yang cocok. Klien modern (RFC 6125) mengabaikan `CN` dan memvalidasi `subjectAltName`; memeriksa SAN secara langsung menangkap kesalahan wildcard/SAN yang hilang sebelum browser menolaknya.

### Grup 4: Penyeimbangan Beban HTTPS & HAProxy (Pemeriksaan 9–12)

9. **Periksa 9 — HTTPS `www.nusantara.id`:**
   ``` pesta
   curl -fsS -I https://www.nusantara.id
   ```
   - *Lulus:* `HTTP/2 200` (atau `HTTP/1.1 200 OK`) tanpa kesalahan TLS.
   - *Penalaran & Pengorbanan Diagnostik:* `-f` memaksa `curl` untuk keluar dari `22` di HTTP `4xx`/`5xx` (mencegah `PASS` palsu di halaman HAProxy `503`), sementara `-S` memunculkan kesalahan TLS/DNS bahkan di bawah `-s`.

10. **Periksa 10 — Pengalihan HTTP-ke-HTTPS:**
    ``` pesta
    curl -sI http://www.nusantara.id | grep -iE 'HTTP/|Lokasi:'
    ```
    - *Lulus:* `301 Moved Permanently` (atau `308`) dengan `Location: https://www.nusantara.id/`.
    - *Penalaran Diagnostik & Pengorbanan:* Kami sengaja menghilangkan `-L` (ikuti pengalihan) di sini sehingga `curl` berhenti pada lompatan pertama dan membuktikan aturan `http-request redirect scheme https` HAProxy aktif daripada melayani HTTP teks-jelas.

11. **Periksa 11 — Penyeimbangan Beban & Header HAProxy:**
    ``` pesta
    untuk saya dalam 1 2 3 4; lakukan curl -fsS https://www.nusantara.id | grep -i "server"; selesai
    ```
    - *Lulus:* Respons bergantian antara `web-dmz-1` dan `web-dmz-2` (atau statistik/header HAProxy mengonfirmasi backend yang aktif).
    - *Penalaran & Pengorbanan Diagnostik:* Satu `curl` tidak dapat mendeteksi backend sekunder yang mati atau terkuras (`web-dmz-2`). Empat permintaan berurutan menerapkan distribusi round-robin di `10.10.10.30` dan `10.10.10.31`.

12. **Periksa 12 — Failover Backend HAProxy:**
    ``` pesta
    # Di web-dmz-1:
    sudo systemctl menghentikan nginx
    # Pada klien:
    untuk saya dalam 1 2 3 4; lakukan curl -fsS -o /dev/null -w "%{http_code}\n" https://www.nusantara.id; selesai
    # Pulihkan web-dmz-1:
    sudo systemctl mulai nginx
    ```
    - *Lulus:* Semua 4 permintaan mengembalikan `200` (nol `502`/`503` setelah tanda pemeriksaan kesehatan `web-dmz-1` `DOWN`).
    - *Penalaran Diagnostik & Pengorbanan:* Membuktikan pengatur waktu `option httpchk` + `inter`/`fall` secara aktif menghapus backend yang gagal. Trade-off: menghentikan `nginx` secara singkat menguji pemeriksaan kesehatan L7 yang sebenarnya, sedangkan `systemctl status haproxy` hanya membuktikan proses master HAProxy masih hidup.

### Grup 5: `nftables` Firewall & NAT (Pemeriksaan 13–15)

13. **Periksa 13 — `nftables` Rantai Maju & Isolasi Zona:**
    ``` pesta
    # Dari WAN (dengan VPN terputus di klien):
    nc -zv -w 2 10.20.20.10 389 # Harus time out / dibatalkan
    #Di gw.nusantara.id:
    sudo nft daftar rantai inet filter maju
    ```
    - *Lulus:* `vmbr2=WAN` -> `vmbr3=INT` lalu lintas langsung dihentikan; `tun0` -> `vmbr3=INT` dan `vmbr2=WAN` -> `vmbr4=DMZ` (`80`/`443`) diterima.
    - *Penalaran & Pengorbanan Diagnostik:* Tes positif saja tidak dapat membuktikan keamanan; pengujian negatif dari `vmbr2=WAN` dengan VPN terputus membuktikan `policy drop` diberlakukan dan `10.20.20.0/24` tidak bocor. `-w 2` membatasi batas waktu sehingga skrip tidak diam di `drop`.

14. **Periksa 14 — Penyamaran `nftables` (SNAT):**
    ``` pesta
    sudo nft daftar rantai ip nat postrouting
    ```
    - *Lulus:* Aturan `masquerade` ada di WAN `oifname`, memungkinkan balasan keluar/NAT.
    - *Penalaran & Pengorbanan Diagnostik:* Tanpa `masquerade` di `vmbr2=WAN`, IP sumber RFC 1918 (`10.10.10.x`, `10.20.20.x`) bocor ke `200.200.200.0/24` dan paket yang dikembalikan tidak dapat dirutekan.

15. **Periksa 15 — `nftables` DNAT (Penerusan Port):**
    ``` pesta
    sudo nft daftar rantai ip nat pra-perutean
    # Dari klien dengan VPN terputus:
    curl -fsS -I --resolve www.nusantara.id:443:200.200.200.1 https://www.nusantara.id
    ```
    - *Lulus:* DNAT `prerouting` `200.200.200.1:80/443` ke `10.10.10.20:80/443`.
    - *Penalaran & Pengorbanan Diagnostik:* Pengujian dengan VPN terputus dan `--resolve ...:200.200.200.1` membuktikan pengguna WAN eksternal mencapai `proxy.nusantara.id` (`vmbr4=DMZ`) melalui DNAT tanpa memerlukan OpenVPN.

### Grup 6: Terowongan & Perutean OpenVPN (Pemeriksaan 16–18)

16. **Periksa 16 — Antarmuka OpenVPN Connect & Tunnel:**
    ``` pesta
    ip -4 addr tampilkan tun0
    ```
    - *Lulus:* `tun0` UP dengan alamat `10.8.0.x`.
    - *Penalaran Diagnostik & Pengorbanan:* Mengonfirmasi alokasi kernel `/dev/net/tun` dan dorongan `ifconfig` dari `gw.nusantara.id`.

17. **Periksa 17 — Otentikasi LDAP OpenVPN:**
    ``` pesta
    sudo journalctl -u openvpn-server@server -n 30 --no-pager | grep -i boaz
    ```
    - *Lulus:* Log menunjukkan `boaz` berhasil diautentikasi melalui plugin LDAP/PAM.
    - *Penalaran & Pengorbanan Diagnostik:* Membuktikan terowongan diautentikasi terhadap OpenLDAP (`10.20.20.10`) daripada kembali ke pengguna `/etc/passwd` lokal statis.

18. **Periksa 18 — Perutean OpenVPN & DNS Pasca-VPN:**
    ``` pesta
    rute ip | grep tun0
    gali +pendek www.int.nusantara.id
    ```
    - *Lulus:* `10.10.10.0/24` dan `10.20.20.0/24` melalui `tun0`; bare `dig` menggunakan `10.10.10.10` dan menyelesaikan nama internal.
    - *Penalaran Diagnostik & Pengorbanan:* Tidak seperti Pemeriksaan 2 (`@10.10.10.10`), `dig` menguji pemecah OS (`/etc/resolv.conf` atau `systemd-resolved`), membuktikan hook `up` OpenVPN berhasil.

### Grup 7: Mail Stack — Postfix, Dovecot, Roundcube (Cek 19–22)

19. **Periksa 19 — Pengiriman SMTP (Port 587 + STARTTLS + Auth):**
    ``` pesta
    swaks --ke boaz@nusantara.id --dari boaz@nusantara.id \
      --server mail.int.nusantara.id:587 -tls \
      --auth POLOS --auth-user boaz --auth-password 'Skill39!' \
      --body "Uji Integrasi LKS2026"
    ```
    - *Lulus:* `250 2.0.0 Ok: queued as ...` setelah `STARTTLS` dan `235 2.7.0 Authentication successful`.
    - *Penalaran & Pengorbanan Diagnostik:* Melatih alur pengiriman lengkap: DNS -> TCP `587` -> Sertifikat `STARTTLS` -> Postfix SASL melalui soket autentikasi Dovecot -> Pengikatan OpenLDAP -> Penerimaan antrean Postfix.

20. **Periksa 20 — Pengiriman Antrean & Kotak Surat Postfix:**
    ``` pesta
    # Di mail.int.nusantara.id:
    suratq
    ls -la /var/mail/vhosts/nusantara.id/boaz/Maildir/new/
    ```
    - *Lulus:* Antrian kosong; file pesan baru ada di `Maildir/new/` (atau `cur/`).
    - *Penalaran & Pengorbanan Diagnostik:* `250 Ok: queued` di Cek 19 hanya membuktikan Postfix menerima pesan tersebut; Pemeriksaan 20 membuktikan Dovecot LMTP (`private/dovecot-lmtp`) benar-benar mengirimkannya ke `Maildir` milik `vmail`.

21. **Periksa 21 - IMAPS (Port 993) melalui Dovecot:**
    ``` pesta
    openssl s_client -hubungkan mail.int.nusantara.id:993 -tenang <<'EOF'
    a1 LOGIN boaz Skill39!
    a2 DAFTAR "" "*"
    a3 KELUAR
    EOF
    ```
    - *Lulus:* `a1 OK Logged in` dan `a2 OK List completed` menunjukkan `INBOX`.
    - *Penalaran Diagnostik & Pengorbanan:* Memisahkan izin IMAPS Dovecot + `Maildir` dari Roundcube PHP/Nginx. Jika Pemeriksaan 21 lolos sementara Pemeriksaan 22 gagal, kesalahan diisolasi ke Roundcube/PHP-FPM/HAProxy.

22. **Periksa 22 — Roundcube Webmail End-to-End:**
    ``` pesta
    curl -fsS -I https://int-mail.nusantara.id/
    ```
    - *Lulus:* `HTTP/2 200`; login interaktif karena `boaz@nusantara.id` / `Skill39!` menampilkan Kotak Masuk dengan email percobaan.
    - *Penalaran & Pengorbanan Diagnostik:* Memvalidasi tumpukan webmail lengkap yang dilihat pengguna melalui HTTPS melalui HAProxy.

### Grup 8: Bidang yang Mungkin & Manajemen (Pemeriksaan 23–25)

23. **Periksa 23 - Kemungkinan Idempotensi & Penyediaan Pengguna:**
    ``` pesta
    # Di mgmt.nusantara.id (vmbr1=MGMT):
    ansible-playbook -i inventory/hosts.ini site.yml --menandai pengguna
    ```
    - *Lulus:* Laporan putaran kedua `changed=0`, `failed=0`.
    - *Penalaran & Pengorbanan Diagnostik:* Buku pedoman non-idempoten (`changed>0` saat dijalankan ulang) menimpa perbaikan terbaru manual atau memulai ulang layanan jika tidak perlu selama pengoperasian rutin.

24. **Periksa 24 — Kemungkinan Penerapan Nginx:**
    ``` pesta
    ansible-playbook -i inventory/hosts.ini site.yml --tags nginx
    web yang memungkinkan -i inventory/hosts.ini -b -m command -a "nginx -t"
    ```
    - *Lulus:* `changed=0` saat dijalankan kembali; `nginx -t` mengembalikan `syntax is ok` / `test is successful`.
    - *Penalaran & Pengorbanan Diagnostik:* Menggabungkan konvergensi konfigurasi (`changed=0`) dengan validasi sintaksis tingkat daemon (`nginx -t`) di semua node web.

25. **Pemeriksaan 25 — Keterjangkauan Management Plan TCP 9000:**
    ``` pesta
    # Dari jaringan MGMT (vmbr1=MGMT, 172.20.0.16):
    nc -zv -w 2 172.20.0.14 9000
    # Dari WAN (vmbr2=WAN, harus diblokir):
    nc -zv -w 2 200.200.200.1 9000
    ```
    - *Lulus:* Berhasil pada `172.20.0.0/24` (`vmbr1=MGMT`); diblokir/ditolak dari `vmbr2=WAN` / `vmbr4=DMZ`.
    - *Penalaran Diagnostik & Pengorbanan:* Membuktikan layanan manajemen out-of-band tetap dapat dijangkau di `vmbr1=MGMT` namun tetap tidak terlihat oleh `vmbr2=WAN` yang tidak tepercaya.

---

## G. Anatomi Komando

### 1. `dig` (Penggerek Informasi Domain)

#### A. Masalah & Motivasi
Alat tingkat tinggi seperti `ping` dan `curl` menggunakan pemecah rintisan OS (`nsswitch.conf` + `/etc/resolv.conf` + `/etc/hosts`), yang menyembunyikan server DNS mana yang menjawab, apakah responsnya otoritatif atau di-cache, dan jenis rekaman apa (`SOA`, `NS`, `MX`, `PTR`) ada. `dig` mengucapkan protokol kabel DNS secara langsung ke server nama mana pun yang ditentukan.

#### B. Identitas Perintah
- **Biner:** `/usr/bin/dig`
- **Paket:** `dnsutils` (Debian `main`; `bind-utils` di RHEL)
- **Hulu:** Konsorsium Sistem Internet (ISC BIND 9)

#### C. Tata Bahasa Sintaks

```text
dig [@server] [name] [type] [+queryopt...]
```


#### D. Penjelasan Token demi Token

```bash
dig @10.10.10.10 nusantara.id SOA +norecurse +noall +answer +authority
```


| Tanda | Peran | Penjelasan |
| :--- | :--- | :--- |
| `dig` | klien DNS | Mengirimkan kueri DNS `53` port UDP/TCP mentah dan mencetak catatan sumber daya yang didekodekan |
| `@10.10.10.10` | Server sasaran | Melewati `/etc/resolv.conf` dan menanyakan `ns1.nusantara.id` secara langsung |
| `nusantara.id` | QNAMA | Nama domain yang akan ditanyakan |
| `SOA` | QTYPE | Permintaan Mulai Catatan Otoritas (MNAME, RNAME, Serial, Timer) |
| `+norecurse` | Bendera tajuk | Menghapus bit `RD` (Diinginkan Rekursi); hanya menguji data zona lokal resmi |
| `+noall` | Filter keluaran | Menekan semua bagian keluaran default sehingga hanya bagian yang diaktifkan secara eksplisit print |
| `+answer` | Filter keluaran | Mengaktifkan kembali bagian `ANSWER` |
| `+authority` | Filter keluaran | Mengaktifkan kembali bagian `AUTHORITY` (berguna untuk inspeksi SOA `NXDOMAIN`) |

#### E. Analisis Keputusan Rekayasa
- **`dig @10.10.10.10` vs. `nslookup` / `getent hosts`:** `getent hosts` membaca `/etc/hosts` terlebih dahulu dan menutupi DNS yang rusak; `nslookup` tidak memiliki `+norecurse` granular dan tanda pemfilteran bagian. `dig` adalah standar industri untuk bukti protokol DNS.
- **`+short` vs. output penuh:** `+short` ideal untuk skrip loop `for`, namun menyembunyikan header `status: NXDOMAIN` vs. `SERVFAIL` dan flag `aa`. Gunakan output penuh (atau `+comments`) saat mendiagnosis kegagalan.

#### F. Semantik I/O
- **Input:** Argumen CLI, `/etc/resolv.conf` (jika `@server` dihilangkan).
- **Output:** Bagian paket DNS yang didekodekan ke `stdout`; batas waktu jaringan menjadi `stdout`/`stderr`.
- **Efek Samping:** Tidak ada (kueri DNS hanya baca).
- **Status Keluar:** `0` jika respons DNS diterima (bahkan `NXDOMAIN` atau `SERVFAIL`!); `9` jika tidak ada balasan/batas waktu; `10` pada kesalahan internal.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
$ dig @10.10.10.10 nusantara.id SOA +norecurse +noall +answer
nusantara.id.           86400   IN      SOA     ns1.nusantara.id. admin.nusantara.id. 2026112901 3600 600 604800 300
```


#### H. Variasi & Contoh Kontra
- **Valid (Reverse PTR):** `dig @10.10.10.10 -x 10.20.20.30 +short` (secara otomatis mengubah IP menjadi `30.20.20.10.in-addr.arpa`).
- **Contoh tandingan (Dengan asumsi `exit 0` berarti ada catatan):** `dig @10.10.10.10 nonexistent.nusantara.id` keluar dari `0` bahkan di `NXDOMAIN`! Skrip integrasi harus memeriksa `[ -n "$(dig +short ...)" ]` atau `grep -q "status: NOERROR"`.

#### I. Verifikasi & Pemecahan Masalah
- `connection timed out; no servers could be reached` -> `tun0` turun, `nftables` memblokir UDP/TCP `53`, atau `named` dihentikan.
- `status: SERVFAIL` -> BIND9 gagal memuat zona (`named-checkzone`) atau penerus rekursif tidak dapat dijangkau.

#### J. Penemuan & Transfer
- `man 1 dig`, `dig -h`
- **Transfer Distro:** Paketnya adalah `dnsutils` di Debian/Ubuntu dan `bind-utils` di RHEL/Rocky/AlmaLinux.

---

### 2. `swaks` (Pisau Swiss Army untuk SMTP)

#### A. Masalah & Motivasi
Menguji pengiriman Postfix (`587`) + `STARTTLS` + `AUTH PLAIN` secara manual dengan `telnet` atau `openssl s_client` memerlukan pengkodean Base64 `\0boaz\0Skill39!` dengan tangan dan mengetik kata kerja SMTP mentah. `swaks` mengotomatiskan seluruh mesin status SMTP/ESMTP sambil mencetak setiap baris protokol untuk verifikasi deterministik.

#### B. Identitas Perintah
- **Biner:** `/usr/bin/swaks` (skrip Perl)
- **Paket:** `swaks` (Debian `main`; EPEL di RHEL)
- **Hulu:** John Jetmore (`jetmore.org/john/code/swaks/`)

#### C. Tata Bahasa Sintaks

```text
swaks --to <addr> --from <addr> --server <host[:port]> [-tls|-tlsc] [--auth <mech>] [--auth-user <user>] [--auth-password <pass>]
```


#### D. Penjelasan Token demi Token

```bash
swaks --to boaz@nusantara.id --from boaz@nusantara.id \
  --server mail.int.nusantara.id:587 -tls \
  --auth PLAIN --auth-user boaz --auth-password 'Skill39!' \
  --body "LKS2026 Integration Test"
```


| Tanda | Peran | Penjelasan |
| :--- | :--- | :--- |
| `swaks` | Alat uji SMTP | Menjalankan dialog ESMTP dan melaporkan kode respons server yang tepat |
| `--to` / `--from` | Alamat amplop | Menyetel amplop SMTP `RCPT TO` dan `MAIL FROM` |
| `--server ...:587` | Sasaran MSA | Terhubung ke port pengiriman Postfix `587` |
| `-tls` | STARTTLS Eksplisit | Terhubung dalam teks biasa, menerbitkan `EHLO`, lalu meningkatkan versi melalui `STARTTLS` sebelum `AUTH` |
| `--auth PLAIN` | Mekanisme SASL | Menegosiasikan `AUTH PLAIN` melalui saluran TLS terenkripsi |
| `--auth-user` / `--auth-password` | Kredensial | Dikodekan Base64 oleh `swaks` dan diverifikasi oleh Postfix -> Dovecot -> OpenLDAP |
| `--body "..."` | Muatan | Menyediakan badan pesan deterministik untuk verifikasi `Maildir` |

#### E. Analisis Keputusan Rekayasa
- **`-tls` (STARTTLS pada `587`) vs. `-tlsc` (TLS implisit pada `465`):** Port `587` (RFC 6409) memerlukan `STARTTLS` sebelum autentikasi; `-tlsc` mencoba TLS ClientHello langsung dan gagal pada port `587`.
- **`'Skill39!'` kutipan tunggal:** Mencegah perluasan riwayat bash pada `!` (`Skill39!`), yang jika tidak maka akan merusak kata sandi di shell interaktif.

#### F. Semantik I/O
- **Input:** Flag CLI dan `--body` opsional.
- **Output:** Transkrip SMTP dua arah penuh (koneksi `===`, klien `->`, server `<-`) ke `stdout`/`stderr`.
- **Efek Samping:** Memasukkan email asli ke Postfix jika `250 2.0.0 Ok` tercapai.
- **Status Keluar:** `0` pada `250 Ok`; bukan nol pada kegagalan TCP/TLS/AUTH (misalnya, kegagalan otentikasi `28`, kegagalan `29` STARTTLS).

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```text
=== Trying mail.int.nusantara.id:587...
=== Connected to mail.int.nusantara.id.
<-  220 mail.int.nusantara.id ESMTP Postfix (Debian/GNU)
 -> EHLO client.nusantara.id
<-  250-mail.int.nusantara.id
<-  250-STARTTLS
 -> STARTTLS
<-  220 2.0.0 Ready to start TLS
=== TLS started with cipher TLSv1.3:TLS_AES_256_GCM_SHA384:256
 ~> AUTH PLAIN ...
<~  235 2.7.0 Authentication successful
 ~> DATA
<~  250 2.0.0 Ok: queued as 8F3A14021B
```


#### H. Variasi & Contoh Kontra
- **Valid (Lewati Data/Keluar setelah Auth):** `swaks --server mail.int.nusantara.id:587 -tls --auth PLAIN --auth-user boaz --auth-password 'Skill39!' --quit-after AUTH` (menguji autentikasi tanpa mengirim email).
- **Counterexample (`!` tanpa tanda kutip di Bash):** `--auth-password Skill39!` memicu bash event-not-found atau menggantikan perintah sebelumnya.

#### I. Verifikasi & Pemecahan Masalah
- `535 5.7.8 Authentication failed` -> Periksa Postfix `smtpd_sasl_path`, soket Dovecot `auth`, dan pengikatan OpenLDAP.
- `STARTTLS` ditolak -> Postfix `smtpd_tls_cert_file` / izin kunci atau `smtpd_tls_security_level = encrypt` hilang.

#### J. Penemuan & Transfer
- `man 1 swaks`, `swaks --help`
- **Transfer Distro:** Debian `main` (`apt install swaks`); RHEL membutuhkan EPEL (`dnf install swaks`).

---

## H. Anatomi Konfigurasi

### 1. Skrip Verifikasi Integrasi (`/usr/local/bin/lks2026-verify.sh`)

#### Anatomi Tingkat Karakter

```bash
#!/usr/bin/env bash
set -euo pipefail

PASS=0
FAIL=0

check() {
  local name="$1"; shift
  if "$@" >/dev/null 2>&1; then
    printf '[PASS] %s\n' "$name"
    PASS=$((PASS + 1))
  else
    printf '[FAIL] %s\n' "$name"
    FAIL=$((FAIL + 1))
  fi
}

check "DNS SOA"   bash -c 'dig @10.10.10.10 nusantara.id SOA +norecurse +comments | grep -q "flags:.*aa"'
check "HTTPS DMZ" curl -fsS -I https://www.nusantara.id
check "HTTPS INT" curl -fsS -I https://www.int.nusantara.id
check "Mail Web"  curl -fsS -I https://int-mail.nusantara.id/

printf '\nSummary: %d passed, %d failed\n' "$PASS" "$FAIL"
[ "$FAIL" -eq 0 ]
```

- **Shebang (`#!/usr/bin/env bash`):** Pencarian PATH portabel untuk `bash` (hindari hardcoding `/bin/bash` di seluruh distro).
- **`set -euo pipefail`:**
  - `-e` (`errexit`): Dibatalkan pada pintu keluar bukan nol yang tidak tertangkap (di dalam `if "$@"`, `-e` ditekan dengan aman sehingga `check` dapat menghitung kegagalan!).
  - `-u` (`nounset`): Dibatalkan pada kesalahan ketik variabel yang tidak ditentukan (`$FAL` bukan `$FAIL`).
  - `-o pipefail`: Menyebabkan saluran pipa (`dig ... | grep -q ...`) gagal jika waktu `dig` habis, daripada menutupinya dengan kode keluar `grep`.
- **Kutipan (`"$1"`, `"$name"`, `"$@"`):** Kutip ganda `"$@"` mempertahankan batasan argumen (misalnya, string dengan spasi); menghilangkan tanda kutip akan membagi argumen pada `$IFS`.
- **`[ "$FAIL" -eq 0 ]`:** Baris terakhir menyetel kode keluar skrip (`0` hanya jika semua pemeriksaan lulus), mengaktifkan CI/CD dan penilaian kompetisi.

#### Anatomi Tingkat Semantik
- **Disiplin Baca-Saja:** Skrip integrasi harus non-destruktif (menggunakan permintaan `HEAD`, kueri DNS `+norecurse`, dan `--quit-after AUTH` untuk `swaks`) sehingga dapat dijalankan berulang kali tanpa mengubah status produksi.
- **Perangkap Saluran Pipa:** Ingatlah bahwa `grep -q` keluar dari `1` jika tidak ditemukan kecocokan; jangan sekali-kali meletakkan `grep -q` di bawah `set -e` di luar kondisi `if`.

### 2. Kontrak Validasi Konfigurasi Stack-Wide
Sebelum memuat ulang layanan apa pun selama integrasi:
- **`/etc/nftables.conf` (`gw.nusantara.id`):** `sudo nft -c -f /etc/nftables.conf` (memvalidasi sintaksis `inet filter` dan `ip nat` tanpa mengubah tabel kernel).
- **`/etc/haproxy/haproxy.cfg` (`proxy.nusantara.id`):** `sudo haproxy -c -f /etc/haproxy/haproxy.cfg` (memvalidasi jalur ACL dan TLS PEM `frontend`/`backend`).
- **`/etc/bind/named.conf.local` (`ns1.nusantara.id`):** `sudo named-checkconf -z` (mengurai `named.conf` *dan* memuat setiap file zona yang dideklarasikan).
- **`/etc/postfix/main.cf` & `/etc/dovecot/conf.d/` (`mail.int.nusantara.id`):** `sudo postconf -n` dan `sudo doveconf -n` (mencetak parameter non-default yang aktif dan menandai kesalahan sintaksis).

---

## I. Matriks Verifikasi

Ke-25 pemeriksaan dari Bagian F membentuk Matriks Verifikasi Integrasi utama. Setiap pemeriksaan harus mengembalikan `PASS` secara bersamaan (tidak memperbaiki satu layanan dengan merusak layanan lainnya).

---

## J. Mode Kegagalan Umum

1. **Hairpin NAT / Split-DNS Mismatch:** `client.nusantara.id` menyelesaikan `www.nusantara.id` menjadi `200.200.200.1` saat terhubung ke VPN, menyebabkan perutean asimetris jika jalur `tun0` dan `eth0` bertentangan.
2. **HAProxy Health Check False Negative:** Nginx mengembalikan `301` atau `404` pada `/`, sedangkan HAProxy `option httpchk` mengharapkan `200 OK` -> backend bertanda `DOWN`.
3. **Port MGMT `9000` Bocor ke WAN:** ​​Tidak ada batasan `iifname` di `nftables` memperlihatkan layanan manajemen di `200.200.200.1:9000` (`vmbr2=WAN`).

---

## K. Lab Injeksi Kesalahan & Pemecahan Masalah

Jalankan loop verifikasi 25 poin otomatis dari `client.nusantara.id` dan `mgmt.nusantara.id`, lalu dengan sengaja menghentikan `web-dmz-1` (`nginx`) dan verifikasi Pemeriksaan 12 (HAProxy failover) tidak menghasilkan kesalahan HTTP. Pulihkan `web-dmz-1` dan konfirmasi HAProxy menandainya `UP` dalam 2 interval pemeriksaan.

---

## L. Pengerasan Keamanan

1. Konfirmasikan kebijakan `nftables` `forward` adalah `drop` (default-deny), bukan `accept`.
2. Konfirmasikan LDAP (`389`/`636`), Postfix (`587`), Dovecot (`993`), dan MGMT (`9000`) **tidak** dapat dijangkau dari `vmbr2=WAN` (`200.200.200.0/24`) tanpa VPN/MGMT akses.
3. Konfirmasikan TLS 1.0/1.1 dinonaktifkan di HAProxy, Postfix, Dovecot, dan OpenVPN.

---

## M. Kesiapan Otomatisasi

Simpan 25 perintah verifikasi sebagai skrip verifikasi idempoten baca-saja (`/usr/local/bin/lks2026-verify.sh` atau buku pedoman Ansible `verify.yml` menggunakan `ansible.builtin.uri`, `community.general.ldap_search`, dan `ansible.builtin.assert`) sehingga regresi apa pun setelah perubahan dapat dilakukan dalam waktu kurang dari 15 detik.

---

## N. Kriteria Penyelesaian

Milestone 16 selesai ketika semua **25 pemeriksaan integrasi** lolos dalam satu proses berkelanjutan tanpa penyelesaian manual.

---

## O. Pertanyaan Pos Pemeriksaan

1. Lacak paket lengkap dan aliran DNS ketika `boaz` di `client.nusantara.id` login ke `https://int-mail.nusantara.id` dan mengirim email ke `boaz@nusantara.id`.
2. Mengapa pemeriksaan kesehatan HAProxy harus diuji dengan pemadaman backend yang sebenarnya (Periksa 12) dan bukan hanya memeriksa `systemctl status haproxy`?
3. Apa yang terjadi jika `ansible-playbook site.yml` melaporkan `changed=2` pada putaran kedua berturut-turut?

---

## P. Bacaan Lebih Lanjut

- Catatan Rilis & Referensi Jaringan Kutu Buku Debian 12 (`man 5 interfaces`, `man 8 nft`)
- Panduan Konfigurasi HAProxy 2.6 ([docs.haproxy.org](https://docs.haproxy.org/))
- Manual Referensi Administrator BIND 9 (`named-checkconf(8)`, `named-checkzone(8)`)
- Dokumentasi Resmi Postfix & Dovecot (`postconf(5)`, `doveadm(1)`)
- RFC 6409 — Pengiriman Pesan untuk Mail (Port 587)
- RFC 8314 — Cleartext Dianggap Usang: Penggunaan TLS untuk Pengiriman dan Akses Email (Port 993)
