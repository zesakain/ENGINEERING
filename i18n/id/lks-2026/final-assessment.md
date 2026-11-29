---
i18n:
  source: lks-2026/final-assessment.md
  source_hash: 7910b3228518
  status: translated
---

# Rubrik Penilaian Akhir & Kompetisi LKS 2026

> **Target Track:** LKS 2026 — Administrasi Sistem Jaringan TI (Setara dengan Keterampilan 39)  
> **OS Utama:** Debian 12 (Kutu Buku)  
> **Format Penilaian:** 240 Menit Pembuatan End-to-End & Simulasi Pemulihan Kesalahan + Verifikasi Objektif 25 Poin + Pertahanan Lisan/Tertulis  

---

## 1. Struktur Simulasi Jangka Waktu & Rubrik Penilaian (100 Poin)

Simulasi terakhir memodelkan jendela kompetisi 4 jam (240 menit) dalam dua fase:
- **Fase 1 (Menit 0–180): Penerapan Full Stack & Integrasi Klien (70 Poin)**
- **Fase 2 (Menit 180–240): Injeksi Multi-Kesalahan & Pemulihan Akar Penyebab + Pertahanan (30 Poin)**

### Perincian Alokasi Poin

| Domain | Ruang Lingkup | Poin Maks | Melewati Ambang Batas |
| :--- | :--- | :---: | :---: |
| **1. Jaringan & `nftables` (`gw`)** | Pengalamatan statis, `ip_forward=1`, isolasi zona `forward`, `masquerade`, `prerouting` DNAT | 12 | ≥ 9 |
| **2. DNS Resmi (`ns1`)** | Zona maju `nusantara.id` & `int.nusantara.id`, SOA, zona PTR terbalik | 10 | ≥ 8 |
| **3. PKI & TLS Internal (`ca` / `proxy`)** | Root CA internal, sertifikat SAN yang valid, tidak ada sertifikat yang kedaluwarsa, kepercayaan OS pada `client` | 10 | ≥ 8 |
| **4. Direktori OpenLDAP (`ldap`)** | `dc=nusantara,dc=id`, `ldaps://` (636), entri `boaz`, keanggotaan grup | 10 | ≥ 8 |
| **5. HAProxy & Nginx (`proxy`, `web-*`)** | HTTP→HTTPS 301, penghentian TLS, round-robin LB, failover backend | 10 | ≥ 8 |
| **6. OpenVPN & Klien (`gw`, `client`)** | Pengguna `boaz` + `sudo`, `client.ovpn`, autentikasi LDAP, rute yang didorong, DNS pasca-VPN | 12 | ≥ 10 |
| **7. Tumpukan Surat (`mail`)** | Postfix 587 STARTTLS/AUTH, pengiriman Maildir, Dovecot 993 IMAPS, Roundcube | 14 | ≥ 11 |
| **8. Mungkin & MGMT (`mgmt`)** | Pengguna idempoten & buku pedoman Nginx (`changed=0` pada putaran kedua), khusus TCP 9000 MGMT | 12 | ≥ 9 |
| **9. Pemulihan Kesalahan & Pertahanan Mulut** | Selesaikan 5 kesalahan yang disuntikkan dalam ≤ 60 menit + pertahankan arsitektur (Level 1–5) | 10 | ≥ 7 |
| **Jumlah** | | **100** | **≥ 80 (Lulus)** |

### Aturan Diskualifikasi / Penalti Otomatis
- **-10 poin:** Menyetel kebijakan `nftables` `forward` ke `accept` atau menghapus aturan firewall (`nft flush ruleset`) untuk "memperbaiki" konektivitas.
- **-10 poin:** Menggunakan `curl -k` / `ssl_verify: false` atau menonaktifkan autentikasi TLS dalam verifikasi akhir.
- **-5 poin per tugas:** `chmod 777` pada konfigurasi, kunci, atau direktori kotak surat apa pun.
- **0 poin pada bagian Ansible:** Playbook gagal `--syntax-check` atau melaporkan `changed > 0` pada putaran kedua berturut-turut.

---

## 2. Daftar Periksa Verifikasi Lulus/Gagal Tujuan (Semua 25 Poin Integrasi)

Setiap item di bawah dinilai secara ketat **LULUS (1)** atau **GAGAL (0)**—tidak ada kredit parsial untuk layanan "hampir berfungsi".

| # | Titik Integrasi | Perintah Verifikasi Tepat | Kriteria Lulus Objektif | Hasil |
| :-: | :--- | :--- | :--- | :-: |
| **01** | DNS Resmi | `dig @10.10.10.10 nusantara.id SOA +norecurse` | Set bendera `aa`, `NOERROR`, MNAME `ns1.nusantara.id.` | `[ ]` |
| **02** | DNS Teruskan | `dig @10.10.10.10 +short www.nusantara.id www.int.nusantara.id int-mail.nusantara.id` | Ketiga FQDN mengembalikan IP DMZ/INT yang valid | `[ ]` |
| **03** | DNS Membalikkan PTR | `dig @10.10.10.10 -x 10.10.10.10 +short && dig @10.10.10.10 -x 10.20.20.30 +short` | Mengembalikan `ns1.nusantara.id.` dan `mail.int.nusantara.id.` | `[ ]` |
| **04** | Pengikatan LDAP | `ldapwhoami -H ldaps://ldap.int.nusantara.id -D "uid=boaz,ou=People,dc=nusantara,dc=id" -w 'Skill39!'` | Keluaran `dn:uid=boaz,ou=People,dc=nusantara,dc=id` | `[ ]` |
| **05** | Pencarian LDAP | `ldapsearch -x -H ldaps://ldap.int.nusantara.id -b "dc=nusantara,dc=id" "(uid=boaz)" mail` | Mengembalikan `mail: boaz@nusantara.id`, `result: 0 Success` | `[ ]` |
| **06** | Grup LDAP | `ldapsearch -x -H ldaps://ldap.int.nusantara.id -b "ou=Groups,dc=nusantara,dc=id" "(memberUid=boaz)" cn` | Mengembalikan grup yang diharapkan (`sysadmin` / `vpnusers`) | `[ ]` |
| **07** | Rantai Kepercayaan CA | `openssl verify /etc/ssl/certs/nusantara-ca.pem` | Mencetak `OK`, kode keluar `0` | `[ ]` |
| **08** | TLS SAN & Validitas | `openssl s_client -connect www.int.nusantara.id:443 -servername www.int.nusantara.id </dev/null 2>/dev/null \| grep "Verify return code"` | `Verify return code: 0 (ok)`, SAN cocok dengan nama host | `[ ]` |
| **09** | HTTPS `www.nusantara.id` | `curl -fsS -o /dev/null -w "%{http_code}\n" https://www.nusantara.id` | `200` dengan tanda nol `-k` | `[ ]` |
| **10** | HTTP→Pengalihan HTTPS | `curl -sI http://www.nusantara.id \| grep -iE 'HTTP/\|Location:'` | `301`/`308` dialihkan ke `https://www.nusantara.id/` | `[ ]` |
| **11** | Keseimbangan Beban HAProxy | `for i in 1 2 3 4; do curl -s https://www.nusantara.id; done` | Permintaan didistribusikan ke seluruh backend yang sehat | `[ ]` |
| **12** | Kegagalan HAProxy | Hentikan `web-dmz-1` Nginx; jalankan 4 `curl -fsS https://www.nusantara.id` | Keempatnya mengembalikan `200` (nol `502`/`503`) | `[ ]` |
| **13** | `nftables` Maju | Dari WAN (VPN nonaktif): `nc -zv -w 2 10.20.20.10 389`; VPN aktif: `ping -c1 10.20.20.10` | WAN→INT diblokir; VPN→INT diperbolehkan; kebijakan `drop` | `[ ]` |
| **14** | Penyamaran `nftables` | `sudo nft list chain ip nat postrouting` | `masquerade` aktif di WAN `oifname` | `[ ]` |
| **15** | `nftables` DNAT | Dari WAN (VPN nonaktif): `curl -fsS -I --resolve www.nusantara.id:443:200.200.200.1 https://www.nusantara.id` | `200 OK` melalui DNAT `prerouting` ke `10.10.10.20` | `[ ]` |
| **16** | Koneksi OpenVPN | `ip -4 addr show tun0` di `client.nusantara.id` | `tun0` NAIK dengan `10.8.0.x` | `[ ]` |
| **17** | Otentikasi LDAP OpenVPN | `journalctl -u openvpn-server@server \| grep -i boaz` | `boaz` diautentikasi melalui LDAP/PAM | `[ ]` |
| **18** | Rute & DNS OpenVPN | `ip route \| grep tun0 && dig +short www.int.nusantara.id` | `10.10.10.0/24` & `10.20.20.0/24` melalui `tun0`; DNS `10.10.10.10` | `[ ]` |
| **19** | Penyerahan SMTP 587 | `swaks --to boaz@nusantara.id --from boaz@nusantara.id --server mail.int.nusantara.id:587 -tls --auth PLAIN --auth-user boaz --auth-password 'Skill39!'` | `STARTTLS` + `235 Auth ok` + `250 2.0.0 Ok: queued` | `[ ]` |
| **20** | Pengiriman Postfix | `mailq` dan `ls /var/mail/vhosts/nusantara.id/boaz/Maildir/new/` | Antrian kosong; pesan terkirim ke Maildir | `[ ]` |
| **21** | IMAPS 993 (Tempat Tidur Merpati) | `openssl s_client -connect mail.int.nusantara.id:993` + `a1 LOGIN boaz Skill39!` | `a1 OK Logged in` melalui TLS 1.2/1.3 | `[ ]` |
| **22** | Email Web Roundcube | `curl -fsS -I https://int-mail.nusantara.id/` + login/kirim interaktif | `200 OK`, login berhasil, email terkirim/diterima | `[ ]` |
| **23** | Pengguna yang Mungkin | `ansible-playbook -i inventory/hosts.ini site.yml --tags users` (putaran ke-2) | `changed=0`, `failed=0`, `boaz` hadir | `[ ]` |
| **24** | Nginx yang Mungkin | `ansible-playbook -i inventory/hosts.ini site.yml --tags nginx` (putaran ke-2) | Tiket `changed=0`, `failed=0`, `nginx -t` | `[ ]` |
| **25** | MGMT TCP 9000 | `nc -zv -w 2 172.20.0.14 9000` (dari MGMT) vs `nc -zv -w 2 200.200.200.1 9000` (WAN) | Buka di MGMT `172.20.0.0/24`; diblokir di WAN | `[ ]` |

---

## 3. Soal Pembelaan Lisan & Tertulis (Tingkat Kompetensi 1–5)

### Level 1 — Penarikan & Identifikasi
1. **Q:** Di mana `ca.pem` harus ditempatkan di Debian 12 Bookworm sehingga `update-ca-certificates` memasukkannya ke dalam `/etc/ssl/certs/ca-certificates.crt`, dan ekstensi nama file apa yang wajib?  
   *Jawaban yang diharapkan:* `/usr/local/share/ca-certificates/` dengan ekstensi `.crt` (mis., `nusantara-ca.crt`).

### Level 2 — Pemahaman Mekanisme & Protokol
2. **Q:** Jelaskan perbedaan antara `nftables` `chain input` dan `chain forward` pada `gw.nusantara.id`. Mengapa menempatkan aturan `tun0 -> int` `accept` di `chain input` gagal memungkinkan `client.nusantara.id` mencapai `10.20.20.30`?  
   *Jawaban yang Diharapkan:* `input` mengevaluasi paket yang IP tujuannya milik `gw.nusantara.id` itu sendiri (seperti UDP 1194 untuk OpenVPN). Paket transit yang ditujukan untuk `10.20.20.30` dirutekan oleh kernel dan sebagai gantinya melintasi hook `forward`.

### Level 3 — Aplikasi Lintas Layanan
3. **Q:** Mengapa `ping 10.20.20.30` dapat berhasil segera setelah `openvpn --config client.ovpn` terhubung, sedangkan `curl https://www.int.nusantara.id` masih gagal dengan `Could not resolve host`?  
   *Jawaban yang Diharapkan:* `ping` menguji perutean IP Lapisan 3 (`push "route 10.20.20.0 255.255.255.0"`), sedangkan `curl` memerlukan resolusi DNS. Jika `script-security 2` dan `up /etc/openvpn/update-resolv-conf` (dengan `openresolv`) hilang, `dhcp-option DNS 10.10.10.10` diabaikan dan `/etc/resolv.conf` terus menanyakan DNS WAN, yang tidak memiliki catatan untuk `int.nusantara.id`.

### Level 4 — Analisis & Diagnostik Penyebab Utama
4. **Q:** Seorang pengguna melaporkan `503 Service Unavailable` di `https://www.nusantara.id`, namun `systemctl status nginx` di `web-dmz-1` menunjukkan `active (running)` dan `curl http://127.0.0.1` di `web-dmz-1` mengembalikan `200 OK`. Bagaimana Anda mengisolasi akar permasalahan dalam 3 perintah tanpa menebak-nebak?  
   *Jawaban yang Diharapkan:* (1) Pada `proxy.nusantara.id`, kueri statistik runtime HAProxy (`echo "show stat" | socat stdio /run/haproxy/admin.sock`) untuk memeriksa apakah backendnya adalah `L4CON` (jaringan/firewall) atau `L7STS` (pemeriksaan kondisi HTTP tidak cocok). (2) Dari `proxy`, jalankan `curl -i http://10.10.10.30/<healthcheck_uri>` untuk menguji keterjangkauan dan kode status yang tepat. (3) Jika waktu habis, jalankan `nft list chain inet filter forward` / `tcpdump -ni any port 80` untuk menemukan lokasi drop.

### Level 5 — Arsitektur, Keamanan & Pengorbanan
5. **Q:** Dalam desain Nusantara, `proxy.nusantara.id` (DMZ) mengakhiri TLS untuk `www.int.nusantara.id` dan `int-mail.nusantara.id` (INT). Apa trade-off keamanan dari penghentian TLS di proksi balik DMZ versus TLS end-to-end (enkripsi ulang ke backend INT), dan bagaimana `nftables` memitigasi paparan DMZ-ke-INT?  
   *Jawaban yang Diharapkan:* Menghentikan TLS di HAProxy menyederhanakan manajemen sertifikat/SAN dan mengaktifkan inspeksi header/jalur HTTP Lapisan 7 (`X-Forwarded-For`), namun membiarkan lalu lintas backend DMZ-ke-INT tidak terenkripsi kecuali HAProxy mengenkripsi ulang (`ssl verify required`). `nftables` mengurangi pergerakan lateral dengan membatasi DMZ `10.10.10.20` (`proxy`) menjadi *hanya* port backend INT tertentu (`10.20.20.20:80`, `10.20.20.30:80/443`) sambil memblokir lalu lintas DMZ-ke-INT yang sewenang-wenang.
