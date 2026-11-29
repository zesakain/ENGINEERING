---
i18n:
  source: lks-2026/requirement-traceability.md
  source_hash: 07369c8052b4
  status: translated
---

# Matriks Penelusuran Persyaratan — LKS 2026 Modul A

Dokumen ini memetakan **setiap persyaratan teknis** dari **Proyek Uji Modul A (Lingkungan Linux) LKS 2026 (v1.1, 05.04.26, Halaman 2–12)** ke host target, layanan, pencapaian kurikulum, perintah verifikasi, dan kriteria penerimaan deterministik.

---

## 1. Matriks Ketertelusuran Persyaratan Utama

### 1.1 Infrastruktur, Pengalamatan & Perutean (Halaman 2–3)

| ID Persyaratan | Persyaratan Asli | Tuan Rumah Sasaran | Layanan | Tonggak Sejarah | Pelajaran | Perintah Verifikasi | Kriteria Penerimaan |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **PERSYARATAN-NET-01** | Jembatan Proxmox VE: `vmbr0` Uplink (`enp1s0`, `192.168.100.22/24`), `vmbr1` INT-MGMT (`172.20.0.1/24`), `vmbr2` NET-WAN (`200.200.200.1/24`), `vmbr3` NET-INT (`10.0.1.0/24`), `vmbr4` NET-DMZ (`10.0.2.0/24`). | Tuan Rumah Proxmox | Jembatan Linux | M00 | `milestones/m00-proxmox-virtual-infra.md` | `ip -br link show type bridge` | `vmbr0`–`vmbr4` ada dan merupakan `UP`. |
| **PERTANYAAN-NET-02** | Pengalamatan IPv4 statis dan nama host di seluruh 6 VM (`fw`, `int-mail`, `web-lb`, `web-01`, `web-02`, `client`). | Semua 6 VM | `ifupdown` / `systemd` | M02 | `milestones/m02-network-fundamentals.md` | `hostnamectl --static && ip -4 -br addr` | Nama host dan IP CIDR yang tepat cocok dengan tabel topologi. |
| **PERSYARATAN-NET-03** | `fw` bertindak sebagai router IPv4 multi-homed antara zona WAN, INT, dan DMZ. | `fw` | Kernel Linux | M03 | `milestones/m03-topology-and-routing.md` | `sysctl net.ipv4.ip_forward` | Mengembalikan `net.ipv4.ip_forward = 1` secara terus-menerus (`/etc/sysctl.d/`). |
| **PERSYARATAN-NET-04** | Gerbang default pada `int-mail` (`10.0.1.254`), `web-lb`/`web-01`/`web-02` (`10.0.2.254`), `client` (`200.200.200.254`). | Internal/DMZ/Klien | Perutean Kernel | M03 | `milestones/m03-topology-and-routing.md` | `ip route show default` | Rute default menunjuk ke IP antarmuka `fw` masing-masing. |

### 1.2 Perimeter Firewall & NAT — `nftables` (Halaman 3–4)

| ID Persyaratan | Persyaratan Asli | Tuan Rumah Sasaran | Layanan | Tonggak Sejarah | Pelajaran | Perintah Verifikasi | Kriteria Penerimaan |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **PERTANYAAN-FW-01** | Kebijakan penolakan default pada rantai `input` dan `forward` dengan `ct state established,related accept` yang berstatus. | `fw` | `nftables` | M09 | `milestones/m09-firewall-nftables.md` | `nft list ruleset` | Rantai dasar `input` dan `forward` menyatakan `policy drop;`. |
| **PERTANYAAN-FW-02** | Lalu lintas keluar Masquerade (SNAT) dari `INT` (`10.0.1.0/24`), `DMZ` (`10.0.2.0/24`), dan `VPN` (`10.0.10.0/24`) keluar dari WAN. | `fw` | `nftables` | M09 | `milestones/m09-firewall-nftables.md` | `nft list chain inet nat postrouting` | `oifname <wan_if> masquerade` cocok dengan subnet internal/DMZ/VPN. |
| **PERTANYAAN-FW-03** | DNAT masuk WAN `TCP 80` dan `TCP 443` ke `web-lb` (`10.0.2.10`). | `fw` | `nftables` | M09 | `milestones/m09-firewall-nftables.md` | `nft list chain inet nat prerouting` | `tcp dport { 80, 443 } dnat to 10.0.2.10` + `forward` mengizinkan aturan. |
| **PERTANYAAN-FW-04** | DNAT masuk `UDP/TCP 53` (DNS) ke `int-mail` (`10.0.1.10`) sebagaimana ditentukan. | `fw` | `nftables` | M09 | `milestones/m09-firewall-nftables.md` | `nft list chain inet nat prerouting` | `meta l4proto { tcp, udp } th dport 53 dnat to 10.0.1.10`. |
| **PERTANYAAN-FW-05** | Izinkan masuknya OpenVPN di `UDP 1194` ke `fw` dan izinkan penerusan `tun0` ke `INT`/`DMZ`. | `fw` | `nftables` | M09 / M10 | `milestones/m09-firewall-nftables.md` | `nft list chain inet filter input` | `udp dport 1194 accept` dan `iifname "tun0" accept` hadir. |
| **PERTANYAAN-FW-06** | Izinkan akses pesawat MGMT di `TCP 9000` (dan SSH) terbatas pada subnet MGMT (`172.20.0.0/24`). | `fw` | `nftables` | M09 | `milestones/m09-firewall-nftables.md` | `nft list ruleset \| grep 9000` | `ip saddr 172.20.0.0/24 tcp dport 9000 accept`; dijatuhkan dari WAN. |

### 1.3 DNS Resmi & Rekursif — BIND9 (Halaman 4–5)

| ID Persyaratan | Persyaratan Asli | Tuan Rumah Sasaran | Layanan | Tonggak Sejarah | Pelajaran | Perintah Verifikasi | Kriteria Penerimaan |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Permintaan-DNS-01** | Zona maju resmi `nusantara.id` dengan catatan `SOA` dan `NS` (`ns1.nusantara.id` / `int-mail.nusantara.id`). | `int-mail` | `named` (BIND9) | M04 | `milestones/m04-dns-bind9.md` | `dig @10.0.1.10 nusantara.id NS +short` | Mengembalikan `NS` otoritatif yang menunjuk ke `int-mail.nusantara.id.` (atau `ns1`). |
| **PERTANYAAN-DNS-02** | Catatan `A` untuk `fw`, `int-mail` (`10.0.1.10`), `web-lb` (`10.0.2.10`), `web-01` (`10.0.2.11`), `web-02` (`10.0.2.12`), `ansible` (`10.0.2.12`), `client` (`10.0.1.50`). | `int-mail` | `named` (BIND9) | M04 | `milestones/m04-dns-bind9.md` | `dig @10.0.1.10 ansible.nusantara.id A +short` | Mengembalikan IP yang tepat termasuk `ansible.nusantara.id -> 10.0.2.12`. |
| **Permintaan-DNS-03** | Catatan `CNAME` (misalnya, `www.nusantara.id`, `web.nusantara.id`, `mail.nusantara.id`, `ldap.nusantara.id`). | `int-mail` | `named` (BIND9) | M04 | `milestones/m04-dns-bind9.md` | `dig @10.0.1.10 www.nusantara.id CNAME +short` | Menyelesaikan dengan rapi ke target kanonik (`web-lb.nusantara.id.`). |
| **PERSYARATAN-DNS-04** | Rekor `MX` untuk `nusantara.id` menunjuk ke `int-mail.nusantara.id.` (prioritas `10`). | `int-mail` | `named` (BIND9) | M04 | `milestones/m04-dns-bind9.md` | `dig @10.0.1.10 nusantara.id MX +short` | Mengembalikan `10 int-mail.nusantara.id.`. |
| **PERSYARATAN-DNS-05** | Zona terbalik `1.0.10.in-addr.arpa` (catatan `PTR` untuk `10.0.1.0/24`). | `int-mail` | `named` (BIND9) | M04 | `milestones/m04-dns-bind9.md` | `dig @10.0.1.10 -x 10.0.1.10 +short` | Mengembalikan `int-mail.nusantara.id.`. |
| **Permintaan-DNS-06** | Zona terbalik `2.0.10.in-addr.arpa` (catatan `PTR` untuk `10.0.2.0/24`). | `int-mail` | `named` (BIND9) | M04 | `milestones/m04-dns-bind9.md` | `dig @10.0.1.10 -x 10.0.2.10 +short` | Mengembalikan `web-lb.nusantara.id.`. |
| **Permintaan-DNS-07** | Sintaks zona & validasi konfigurasi bersih. | `int-mail` | `named` (BIND9) | M04 | `milestones/m04-dns-bind9.md` | `named-checkconf && named-checkzone nusantara.id /etc/bind/db.nusantara.id` | Kode keluar `0`, `OK` dicetak. |

### 1.4 PKI Internal & Otoritas Sertifikat — OpenSSL (Halaman 5–6)

| ID Persyaratan | Persyaratan Asli | Tuan Rumah Sasaran | Layanan | Tonggak Sejarah | Pelajaran | Perintah Verifikasi | Kriteria Penerimaan |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Permintaan-PKI-01** | Sertifikat root CA dengan `Basic Constraints: CA:TRUE` dan `Key Usage: keyCertSign, cRLSign`. | `int-mail` (CA) | OpenSSL | M06 | `milestones/m06-pki-openssl.md` | `openssl x509 -in /opt/grading/ca/ca.pem -noout -text` | Menunjukkan `CA:TRUE`, `Certificate Sign`, `CRL Sign`. |
| **Permintaan-PKI-02** | Sertifikat daun web (`web.pem`) dengan `CA:FALSE`, `KU: digitalSignature, keyEncipherment`, `EKU: serverAuth`, dan SAN (`web-lb.nusantara.id`, `www.nusantara.id`, `nusantara.id`, `10.0.2.10`). | `int-mail` / `web-lb` | OpenSSL | M06 | `milestones/m06-pki-openssl.md` | `openssl x509 -in /opt/grading/ca/web.pem -noout -ext subjectAltName,basicConstraints,extendedKeyUsage` | `CA:FALSE`, `TLS Web Server Authentication`, semua SAN hadir. |
| **Permintaan-PKI-03** | Sertifikat daun surat (`mail.pem`) dengan `CA:FALSE`, `KU: digitalSignature, keyEncipherment`, `EKU: serverAuth`, dan SAN (`int-mail.nusantara.id`, `mail.nusantara.id`, `10.0.1.10`). | `int-mail` | OpenSSL | M06 | `milestones/m06-pki-openssl.md` | `openssl x509 -in /opt/grading/ca/mail.pem -noout -ext subjectAltName,basicConstraints,extendedKeyUsage` | `CA:FALSE`, `TLS Web Server Authentication`, semua SAN hadir. |
| **Permintaan-PKI-04** | Artefak penilaian disimpan di jalur yang tepat `/opt/grading/ca/ca.pem`, `/opt/grading/ca/web.pem`, dan `/opt/grading/ca/mail.pem`. | `int-mail` | Sistem file | M06 | `milestones/m06-pki-openssl.md` | `ls -l /opt/grading/ca/{ca,web,mail}.pem && openssl verify -CAfile /opt/grading/ca/ca.pem /opt/grading/ca/{web,mail}.pem` | Semua 3 file dapat dibaca; `openssl verify` mengembalikan `OK`. |
| **Persyaratan-PKI-05** | Penyimpanan kepercayaan CA sistem diperbarui pada semua VM (`/usr/local/share/ca-certificates/nusantara-ca.crt` + `update-ca-certificates`). | Semua 6 VM | `ca-certificates` | M06 / M15 | `milestones/m06-pki-openssl.md` | `openssl verify /opt/grading/ca/web.pem` (menggunakan bundel sistem) | Memverifikasi `OK` tanpa `-CAfile`. |

### 1.5 Direktori Terpusat — OpenLDAP (Halaman 6–7)

| ID Persyaratan | Persyaratan Asli | Tuan Rumah Sasaran | Layanan | Tonggak Sejarah | Pelajaran | Perintah Verifikasi | Kriteria Penerimaan |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **PERTANYAAN-LDAP-01** | OpenLDAP Base DN `dc=nusantara,dc=id` dikonfigurasi. | `int-mail` | `slapd` | M05 | `milestones/m05-ldap-identity.md` | `ldapsearch -x -H ldap://10.0.1.10 -b "dc=nusantara,dc=id" -s base` | Mengembalikan `dn: dc=nusantara,dc=id`. |
| **PERTANYAAN-LDAP-02** | Unit Organisasi yang dibuat: `ou=People`, `ou=Groups`, `ou=Services` (atau `ou=Service`). | `int-mail` | `slapd` | M05 | `milestones/m05-ldap-identity.md` | `ldapsearch -x -H ldap://10.0.1.10 -b "dc=nusantara,dc=id" "(objectClass=organizationalUnit)" dn` | Daftar `ou=People`, `ou=Groups`, `ou=Services`. |
| **PERTANYAAN-LDAP-03** | Pengguna POSIX/Mail (termasuk `boaz`) dan grup (termasuk `mail`) diisi dalam direktori. | `int-mail` | `slapd` | M05 | `milestones/m05-ldap-identity.md` | `ldapsearch -x -H ldap://10.0.1.10 -b "ou=Groups,dc=nusantara,dc=id" "(cn=mail)"` | Grup `mail` ada dan berisi UID/DN anggota resmi. |
| **PERTANYAAN-LDAP-04** | Akun pengikatan layanan `svc-mail` dibuat dengan ACL baca/pencarian untuk Postfix dan Dovecot. | `int-mail` | `slapd` | M05 | `milestones/m05-ldap-identity.md` | `ldapwhoami -x -H ldap://10.0.1.10 -D "cn=svc-mail,ou=Services,dc=nusantara,dc=id" -W` | Mengautentikasi dengan bersih dan dapat mencari `ou=People` & `ou=Groups`. |

### 1.6 Tingkat Web — Nginx & HAProxy (Halaman 7–8)

| ID Persyaratan | Persyaratan Asli | Tuan Rumah Sasaran | Layanan | Tonggak Sejarah | Pelajaran | Perintah Verifikasi | Kriteria Penerimaan |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Permintaan-WEB-01** | Nginx mendengarkan di TCP `:8080` di `web-01` (`10.0.2.11`) dan `web-02` (`10.0.2.12`). | `web-01`, `web-02` | `nginx` | M07 | `milestones/m07-nginx-backend.md` | `ss -tlnp \| grep 8080 && curl -s http://127.0.0.1:8080` | Mendengarkan di `0.0.0.0:8080`, mengembalikan HTTP `200` dengan pengenal backend. |
| **PERTANYAAN-WEB-02** | HAProxy mengalihkan HTTP (`:80`) ke HTTPS (`:443`) di `web-lb`. | `web-lb` | `haproxy` | M08 | `milestones/m08-haproxy-load-balancer.md` | `curl -I http://www.nusantara.id` | Mengembalikan `HTTP/1.1 301` atau `302` dengan `Location: https://...`. |
| **PERTANYAAN-WEB-03** | HAProxy menghentikan TLS di `:443` menggunakan `web.pem` + kunci pribadi dan keseimbangan beban di `web-01:8080` & `web-02:8080`. | `web-lb` | `haproxy` | M08 | `milestones/m08-haproxy-load-balancer.md` | `for i in 1 2 3 4; do curl -s https://www.nusantara.id; done` | Jabat tangan TLS berhasil (CA tepercaya); tanggapan bergantian `web-01`/`web-02`. |
| **PERTANYAAN-WEB-04** | HAProxy menyuntikkan header HTTP `via-proxy` pada permintaan/tanggapan yang diteruskan. | `web-lb` | `haproxy` | M08 | `milestones/m08-haproxy-load-balancer.md` | `curl -i https://www.nusantara.id` | Header permintaan respons atau gema backend mencakup `via-proxy`. |

### 1.7 Tumpukan Email & Webmail — Postfix, Dovecot, Roundcube (Halaman 8–10)

| ID Persyaratan | Persyaratan Asli | Tuan Rumah Sasaran | Layanan | Tonggak Sejarah | Pelajaran | Perintah Verifikasi | Kriteria Penerimaan |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **PERTANYAAN-MAIL-01** | Postfix MTA mengirimkan email dalam format `Maildir` untuk `@nusantara.id` dan mendengarkan Pengiriman TCP `587` dengan autentikasi STARTTLS & SASL. | `int-mail` | `postfix` | M11 | `milestones/m11-postfix-mail.md` | `postconf home_mailbox && ss -tlnp \| grep :587` | `home_mailbox = Maildir/`; `:587` mendengarkan; `openssl s_client -starttls smtp -connect int-mail.nusantara.id:587` berhasil. |
| **PERTANYAAN-MAIL-02** | Dovecot mendengarkan di IMAPS TCP `993` menggunakan `mail.pem`, menggunakan `Maildir`, dan mengautentikasi melalui LDAP yang dibatasi pada grup `mail` (ikatan `svc-mail`). | `int-mail` | `dovecot` | M12 | `milestones/m12-dovecot-imap-ldap.md` | `ss -tlnp \| grep :993 && doveadm auth test <user>` | `:993` mendengarkan dengan TLS; anggota grup LDAP `mail` lolos, non-anggota ditolak. |
| **PERTANYAAN-MAIL-03** | Webmail Roundcube dapat diakses di `https://int-mail.nusantara.id` menggunakan `mail.pem` dan terhubung ke IMAPS lokal (`993`) & Submission (`587`). | `int-mail` | Roundcube / PHP-FPM / Web | M13 | `milestones/m13-roundcube-webmail.md` | `curl -I https://int-mail.nusantara.id` | Mengembalikan `HTTP/1.1 200` dengan halaman login Roundcube; pengguna dapat mengirim/menerima email. |

### 1.8 VPN Akses Jarak Jauh — OpenVPN (Halaman 10)

| ID Persyaratan | Persyaratan Asli | Tuan Rumah Sasaran | Layanan | Tonggak Sejarah | Pelajaran | Perintah Verifikasi | Kriteria Penerimaan |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Permintaan-VPN-01** | Server OpenVPN di `fw` mendengarkan di `UDP 1194`, mode `TUN`, subnet VPN `10.0.10.0/24`. | `fw` | `openvpn` | M10 | `milestones/m10-openvpn.md` | `ss -ulnp \| grep 1194 && ip -4 addr show tun0` | `tun0` dengan `10.0.10.1/24` dan OpenVPN mendengarkan di `UDP 1194`. |
| **Permintaan-VPN-02** | Profil OpenVPN klien `boaz` terhubung dari WAN (`200.200.200.100`) dan menjangkau layanan `INT`/`DMZ`. | `client`, `fw` | `openvpn` | M10 / M15 | `milestones/m10-openvpn.md` | `openvpn --config /etc/openvpn/client/boaz.ovpn` + `ping 10.0.1.10` | `client` menerima IP `10.0.10.x` di `tun0` dan menyelesaikan/mencapai `int-mail.nusantara.id`. |

### 1.9 Otomatisasi & Stasiun Kerja Klien (Halaman 11–12)

| ID Persyaratan | Persyaratan Asli | Tuan Rumah Sasaran | Layanan | Tonggak Sejarah | Pelajaran | Perintah Verifikasi | Kriteria Penerimaan |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **PERTANYAAN-01** | Kemungkinan inventaris di `/opt/ansible/inventory.ini`. | Kontrol / `web-02` | `ansible` | M14 | `milestones/m14-ansible-automation.md` | `ansible -i /opt/ansible/inventory.ini all -m ping` | Semua host yang dikelola mengembalikan `SUCCESS => {"ping": "pong"}`. |
| **PERTANYAAN-02** | Playbook `/opt/ansible/01-users.yaml` menyediakan/mengelola pengguna sistem yang dibutuhkan secara idempoten. | Pengendalian/Sasaran | `ansible-playbook` | M14 | `milestones/m14-ansible-automation.md` | `ansible-playbook -i /opt/ansible/inventory.ini /opt/ansible/01-users.yaml --check` | Tidak ada kegagalan; laporan putaran kedua `changed=0`. |
| **PERTANYAAN-03** | Playbook `/opt/ansible/02-web.yaml` menyebarkan/mengonfigurasi tingkat web secara idempoten. | Kontrol / `web-01`, `web-02` | `ansible-playbook` | M14 | `milestones/m14-ansible-automation.md` | `ansible-playbook -i /opt/ansible/inventory.ini /opt/ansible/02-web.yaml` | Mengonfigurasi Nginx `:8080`; laporan putaran kedua `changed=0`. |
| **PERTANYAAN-CLI-01** | VM `client` memiliki pengguna `boaz` dengan hak istimewa `sudo`, profil OpenVPN, dan CA tepercaya (`ca.pem`). | `client` | `sudo`, `openvpn`, `ca-certificates` | M15 | `milestones/m15-client-integration.md` | `sudo -l -U boaz && curl -I https://www.nusantara.id` | `boaz` memiliki `(ALL : ALL) ALL` (atau ditentukan) sudo; `curl` mempercayai TLS tanpa `-k`. |

---

## 2. Catatan Spesifikasi (Perbedaan Verbatim & Kendala Lab)

Untuk menjaga 100% fidelitas pada **Proyek Uji Modul A LKS 2026 resmi (v1.1, 05.04.26)**, kekhasan spesifikasi berikut didokumentasikan **kata demi kata** tanpa pengeditan senyap:

1. **Perbedaan String Kata Sandi (`Skill39!` vs `Skills39!`)**:
   - Bagian berbeda dari referensi spesifikasi Modul A v1.1 **`Skill39!`** (tunggal) dan **`Skills39!`** (jamak).
   - **Kebijakan Teknik**: Jangan diam-diam "memperbaiki" salah satu agar cocok dengan yang lain tanpa memeriksa konteks persisnya di lembar proyek pengujian. Dalam pencapaian lab, kami mendokumentasikan **string kredensial persisnya** yang muncul di setiap bagian, memverifikasi autentikasi terhadap keduanya selama pemecahan masalah jika terjadi ketidakcocokan, dan mencatat string persis yang digunakan dalam `/opt/grading/` atau konfigurasi layanan.

2. **`ansible` DNS `A` Target Catatan (`10.0.2.12` / `web-02`)**:
   - Tabel DNS Modul A menentukan catatan `A` `ansible.nusantara.id` yang menunjuk ke **`10.0.2.12`** (yang merupakan IP DMZ `web-02`).
   - **Kebijakan Teknik**: Konfigurasikan `ansible.nusantara.id IN A 10.0.2.12` persis seperti yang ditentukan sehingga pemeriksaan penilaian DNS otomatis lolos, sekaligus memastikan playbook `/opt/ansible/` dan `inventory.ini` dijalankan dengan bersih terlepas dari apakah `ansible` dijalankan dari `web-02` atau node kontrol.

3. **Subnet WAN simulasi (`200.200.200.0/24`)**:
   - Spesifikasi menggunakan **`200.200.200.0/24`** untuk mensimulasikan pengalamatan internet publik di `vmbr2` (`NET-WAN`). Perhatikan bahwa `200.200.200.0/24` adalah blok IPv4 nyata yang dapat dirutekan secara global (tidak seperti RFC 5737 `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`).
   - **Kebijakan Teknik**: `vmbr2` HARUS tetap **terisolasi secara ketat** (tidak ada NIC fisik yang terpasang, tidak ada rute default ke internet sebenarnya) sehingga lalu lintas WAN yang disimulasikan tidak pernah bocor ke luar Proxmox VE.

4. **Peringatan Kredensial KHUSUS LAB**:
   > [!PERHATIAN]
   > **SEMUA kata sandi, frasa sandi, dan kunci yang dibagikan sebelumnya yang ditentukan dalam proyek pengujian Modul A LKS 2026 (seperti `Skill39!` / `Skills39!`, kata sandi pengikatan LDAP, frasa sandi CA, dan kata sandi basis data) SANGAT KHUSUS LAB.**
   > Jangan pernah menggunakan kembali kredensial kompetisi/proyek uji dalam sistem produksi, repositori publik, atau host yang terpapar internet.
