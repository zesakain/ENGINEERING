---
i18n:
  source: lks-2026/troubleshooting-index.md
  source_hash: 5ec0dc770eb7
  status: translated
---

# Indeks Pemecahan Masalah & Injeksi Kesalahan LKS 2026 (M00–M17)

> **Tujuan:** Indeks triase lintas-pencapaian cepat yang menghubungkan gejala, lapisan OSI/kernel, host yang terpengaruh, dan skenario injeksi kesalahan di seluruh **Pencapaian 00–17**.  
> **OS Utama:** Debian 12 (Kutu Buku)

---

## 1. Protokol Triase Cepat 10 Langkah

Sebelum mengambil kesimpulan, jalankan pemeriksaan read-only ini secara berurutan:

```bash
# 1. Interface & IP state
ip -br addr && ip -br link
# 2. Routing table & gateway reachability
ip route && ip route get 10.20.20.10
# 3. Kernel forwarding (on fw.nusantara.id)
sysctl net.ipv4.ip_forward
# 4. Firewall & NAT ruleset (on fw.nusantara.id)
sudo nft list ruleset
# 5. Listening sockets
sudo ss -tulpn
# 6. DNS resolution (bypass & direct)
cat /etc/resolv.conf && dig @10.10.10.10 www.nusantara.id +short
# 7. TLS / PKI chain
openssl s_client -connect www.nusantara.id:443 -servername www.nusantara.id </dev/null 2>/dev/null | grep -E 'Verify return code|subject=|issuer='
# 8. Service & kernel logs
sudo journalctl -p err -n 30 --no-pager
# 9. Config syntax validation
sudo named-checkconf -z; sudo nginx -t; sudo haproxy -c -f /etc/haproxy/haproxy.cfg; sudo nft -c -f /etc/nftables.conf
# 10. Packet capture (always use -n!)
sudo tcpdump -ni any -c 20 host 10.20.20.30
```


---

## 2. Indeks berdasarkan Gejala

| Gejala Tepat/Pesan Kesalahan | Kemungkinan Lapisan | Host Utama | Tonggak Sejarah | Skenario M17 |
| :--- | :--- | :--- | :--- | :--- |
| `Network is unreachable` / `No route to host` | Perutean L3 | `gw`, `client` | M01, M09, M15 | [Skenario 15](milestones/m17-failure-engineering.md#skenario-15-rute-vpn-hilang-gwnusantaraid-clientnusantaraid) |
| `Connection timed out` lintas zona (`tun0` -> `INT`) | L3/L4 `nftables` / `ip_forward` | `fw.nusantara.id` | M02, M10 | [Skenario 12](milestones/m17-failure-engineering.md#skenario-12-rantai-kait-nftables-salah-gwnusantaraid-fwnusantaraid), [Skenario 13](milestones/m17-failure-engineering.md#skenario-13-penerusan-ipv4-hilang-gwnusantaraid-fwnusantaraid), [Skenario 14](milestones/m17-failure-engineering.md#skenario-14-nat-rusak-penyamaran-dnat-gwnusantaraid-fwnusantaraid) |
| `SERVFAIL` atau `named.service` gagal | L7 DNS | `int-mail.nusantara.id` | M03 | [Skenario 1](milestones/m17-failure-engineering.md#skenario-1-kesalahan-sintaks-zona-dns-ns1nusantaraid-int-mailnusantaraid) |
| Jawaban DNS basi/SOA MNAME salah | L7 DNS | `int-mail.nusantara.id` | M03 | [Skenario 2](milestones/m17-failure-engineering.md#skenario-2-catatan-soa-salah-ns1nusantaraid-int-mailnusantaraid) |
| `NXDOMAIN` di `dig -x <IP>` | L7 DNS (PTR) | `int-mail.nusantara.id` | M03 | [Skenario 3](milestones/m17-failure-engineering.md#skenario-3-catatan-ptr-hilang-ns1nusantaraid-int-mailnusantaraid) |
| `Could not resolve host: *.int.nusantara.id` (VPN naik) | L7 Klien DNS | `client.nusantara.id` | M10, M15 | [Skenario 21](milestones/m17-failure-engineering.md#skenario-21-kegagalan-dns-pasca-vpn-clientnusantaraid) |
| `curl: (60) unable to get local issuer certificate` | L5/L6 PKI Kepercayaan | `client.nusantara.id` | M04, M15 | [Skenario 8](milestones/m17-failure-engineering.md#skenario-8-ca-tidak-tepercaya-clientnusantaraid) |
| `curl: (60) no alternative certificate subject name matches` | L5/L6 X.509 SAN | `proxy`, `ca` | M04, M07 | [Skenario 7](milestones/m17-failure-engineering.md#skenario-7-x509-san-yang-salah-proxynusantaraid-web-lbnusantaraid) |
| `curl: (60) certificate has expired` | L5/L6 X.509/NTP | `proxy`, `mail`, `ca` | M04, M07 | [Skenario 9](milestones/m17-failure-engineering.md#skenario-9-sertifikat-tls-kedaluwarsa-proxynusantaraid-int-mailnusantaraid) |
| `ldap_bind: Invalid credentials (49)` / `-1 Can't contact` | L7 LDAP/TLS | `int-mail.nusantara.id` | M05 | [Skenario 4](milestones/m17-failure-engineering.md#skenario-4-kegagalan-pengikatan-ldap-ldapintnusantaraid-int-mailnusantaraid) |
| `ldap_search: No such object (32)` | L7 LDAP Basis DN | `ldap`, `mail`, `gw` | M05, M06 | [Skenario 5](milestones/m17-failure-engineering.md#skenario-5-dn-basis-ldap-salah-ldapintnusantaraid-klien) |
| Pengguna ditolak meskipun kata sandi valid (pemeriksaan grup gagal) | Grup LDAP L7 | `int-mail.nusantara.id` | M06 | [Skenario 6](milestones/m17-failure-engineering.md#skenario-6-keanggotaanfilter-grup-ldap-tidak-valid) |
| `503 Service Unavailable` (Backend ke bawah) | L7 HTTP/LB | `web-dmz`, `web-int` | M07, M08 | [Skenario 10](milestones/m17-failure-engineering.md#skenario-10-layanan-nginx-down-web-dmz-web-int) |
| `503` meskipun Nginx mengembalikan `200` secara lokal | L7 Pemeriksaan HAProxy | `web-lb.nusantara.id` | M07 | [Skenario 11](milestones/m17-failure-engineering.md#skenario-11-pemeriksaan-kesehatan-backend-haproxy-gagal-proxynusantaraid-web-lbnusantaraid) |
| `AUTH_FAILED` pada koneksi OpenVPN | L7 VPN/LDAP Otentikasi | `gw`, `client` | M09, M15 | [Skenario 16](milestones/m17-failure-engineering.md#skenario-16-gagal-otentikasi-ldap-openvpn-gwnusantaraid) |
| Email diterima (`250 OK`) tetapi tertahan di `mailq` (`deferred`) | L7 SMTP / LMTP | `int-mail.nusantara.id` | M11, M12 | [Skenario 17](milestones/m17-failure-engineering.md#skenario-17-antrean-email-postfix-terjebak-mailintnusantaraid-int-mailnusantaraid) |
| `chdir(/var/mail/vhosts/...) failed: Permission denied` | L7 Izin Maildir | `int-mail.nusantara.id` | M12 | [Skenario 18](milestones/m17-failure-engineering.md#skenario-18-kesalahan-izin-kotak-surat-dovecot-mailintnusantaraid-int-mailnusantaraid) |
| `Syntax Error while loading YAML` | Otomatisasi | `int-mail.nusantara.id` | M13, M14 | [Skenario 19](milestones/m17-failure-engineering.md#skenario-19-kemungkinan-kesalahan-sintaks-yaml-jinja2-mgmtnusantaraid) |
| Laporan jalankan Kemungkinan Kedua `changed > 0` | Otomatisasi | `int-mail.nusantara.id` | M13, M14 | [Skenario 20](milestones/m17-failure-engineering.md#skenario-20-kemungkinan-tugas-non-idempoten-mgmtnusantaraid) |

---

## 3. Indeks berdasarkan OSI/Kernel Layer

```mermaid
flowchart TD
    L12["Layer 1–2: Link / Hypervisor<br/>M00–M01: NIC down, wrong bridge/VLAN, MAC mismatch"] --> L3["Layer 3: IP, Routing & Kernel Forward<br/>M01, M09, M15: Wrong subnet/GW, ip_forward=0, missing tun0 route"]
    L3 --> L34["Layer 3–4: Netfilter (nftables) & NAT<br/>M02, M16: Wrong chain (input vs forward), broken DNAT/masquerade"]
    L34 --> L4["Layer 4: Transport & Sockets<br/>M07–M12: Port not bound (ss -tulpn), MGMT 9000 exposed"]
    L4 --> L56["Layer 5–6: PKI & TLS<br/>M04, M15: Untrusted ca.pem, missing SAN, expired cert"]
    L56 --> L7["Layer 7: Application Protocols<br/>M03–M12: BIND9, OpenLDAP, HAProxy, Nginx, Postfix, Dovecot, Roundcube"]
    L7 --> AUTO["Control Plane & Automation<br/>M13–M14: Ansible YAML/Jinja2 syntax, non-idempotent tasks, sudoers"]
```


---

## 4. Indeks berdasarkan Host yang Terkena Dampak

| Tuan rumah | IP | Layanan Inti | Perintah Diagnostik Utama | Skenario Terkait |
| :--- | :--- | :--- | :--- | :--- |
| **`fw.nusantara.id`** | WAN `200.200.200.1`<br/>DMZ `10.10.10.1`<br/>INT `10.20.20.1`<br/>VPN `10.8.0.1` | `nftables`, penerusan IPv4, Server OpenVPN | `sysctl net.ipv4.ip_forward`, `nft list ruleset`, `journalctl -u openvpn-server@server`, `tcpdump -ni any` | Skenario 12, 13, 14, 15, 16 |
| **`int-mail.nusantara.id`** | DMZ `10.10.10.10`<br/>MGMT `172.20.0.10` | BIND9 (`named`) | `named-checkconf -z`, `named-checkzone`, `dig @127.0.0.1`, `rndc status` | Skenario 1, 2, 3 |
| **`web-lb.nusantara.id`** | DMZ `10.10.10.20`<br/>MGMT `172.20.0.20` | HAProksi (80/443 TLS) | `haproxy -c -f /etc/haproxy/haproxy.cfg`, `socat stdio /run/haproxy/admin.sock`, `openssl s_client` | Skenario 7, 9, 11 |
| **`web-dmz.nusantara.id`** | DMZ `10.10.10.30–31`<br/>MGMT `172.20.0.30` | Nginx (`www.nusantara.id`) | `nginx -t`, `systemctl status nginx`, `curl -I http://127.0.0.1` | Skenario 10, 11 |
| **`int-mail.nusantara.id`** | INT `10.20.20.10`<br/>MGMT `172.20.0.11` | BukaLDAP (`slapd` 389/636) | `ss -tulpn \| grep 636`, `ldapwhoami`, `ldapsearch`, `slaptest` | Skenario 4, 5, 6 |
| **`web-int.int.nusantara.id`** | INT `10.20.20.20`<br/>MGMT `172.20.0.12` | Nginx (`www.int.nusantara.id`) | `nginx -t`, `systemctl status nginx`, `journalctl -u nginx` | Skenario 10 |
| **`int-mail.nusantara.id`** | INT `10.20.20.30`<br/>MGMT `172.20.0.13` | Postfix (587), Tempat Perlindungan Merpati (993), Roundcube | `postconf -n`, `mailq`, `doveconf -n`, `doveadm mailbox status`, `swaks` | Skenario 7, 9, 17, 18 |
| **`ca.int.nusantara.id` / `int-mail.nusantara.id`** | INT `10.20.20.2`<br/>MGMT `172.20.0.14` | CA Internal, Mungkin, MGMT TCP 9000 | `openssl x509 -noout -text`, `ansible-playbook --syntax-check`, `nc -zv 172.20.0.14 9000` | Skenario 7, 8, 9, 19, 20 |
| **`client.nusantara.id`** | WAN `200.200.200.100`<br/>MGMT `172.20.0.16` | Pengguna `boaz`, `ca.pem`, klien OpenVPN, pengait DNS | `sudo -n id`, `ip route`, `cat /etc/resolv.conf`, `curl -v https://...` | Skenario 8, 15, 16, 21 |

---

## 5. Referensi Cepat Ketergantungan Lintas Milestone

- **M00–M02 (Foundation & Firewall):** Jika `fw.nusantara.id` menghapus paket transit atau merusak NAT, semua pencapaian downstream (M03–M15) tampak rusak. Selalu verifikasi `gw` terlebih dahulu.
- **M03–M06 (DNS, PKI, LDAP):** Identitas inti dan bidang penamaan. Postfix, Dovecot, HAProxy, dan OpenVPN semuanya bergantung pada M03–M06.
- **M07–M12 (Web, VPN, Mail):** Bidang aplikasi. Kegagalan di sini biasanya berupa sintaks konfigurasi, pemeriksaan kesehatan, izin soket, atau SAN sertifikat.
- **M13–M15 (Otomasi & Klien):** Manajemen dan integrasi titik akhir. Pastikan Ansible tidak pernah menimpa perbaikan manual dengan template yang rusak.
- **M16–M17 (Rekayasa Integrasi & Kegagalan):** Verifikasi penuh 25 poin ([m16-full-integration.md](milestones/m16-full-integration.md)) dan pemulihan 21 skenario ([m17-failure-engineering.md](milestones/m17-failure-engineering.md)).
