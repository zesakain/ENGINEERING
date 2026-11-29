---
i18n:
  source: lks-2026/references.md
  source_hash: dcb9af9feecb
  status: translated
---

# Referensi Teknik Terverifikasi — LKS 2026 Modul A

Kurikulum ini secara eksklusif bergantung pada spesifikasi teknis utama, RFC IETF, Linux `man-pages`, dan dokumentasi upstream resmi.

---

## 1. Permintaan Komentar IETF (RFC)

| RFC | Judul | Tonggak Sejarah yang Relevan |
| :--- | :--- | :--- |
| **RFC 791** | Protokol Internet (IPv4) | M01, M02 |
| **RFC 1918** | Alokasi Alamat untuk Internet Pribadi (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`) | M00, M01 |
| **RFC 5737** | Blok Alamat IPv4 Dicadangkan untuk Dokumentasi | M00 (Berbeda dengan lab `200.200.200.0/24`) |
| **RFC 1034** | Nama Domain — Konsep dan Fasilitas | M04 |
| **RFC 1035** | Nama Domain — Implementasi dan Spesifikasi | M04 |
| **RFC 2181** | Klarifikasi Spesifikasi DNS | M04 |
| **RFC 2317** | Delegasi IN-ADDR.ARPA Tanpa Kelas (DNS Terbalik) | M04 |
| **RFC 5280** | Sertifikat Infrastruktur Kunci Publik Internet X.509 dan Profil CRL | M05 |
| **RFC 8446** | Protokol Keamanan Lapisan Transportasi (TLS) Versi 1.3 | M05, M08, M09, M10 |
| **RFC 4510** | Protokol Akses Direktori Ringan (LDAP): Peta Jalan Spesifikasi Teknis | M06 |
| **RFC 4511** | Protokol Akses Direktori Ringan (LDAP): Protokol | M06 |
| **RFC 4512** | Protokol Akses Direktori Ringan (LDAP): Model Informasi Direktori | M06 |
| **RFC 9110** | Semantik HTTP | M07, M08 |
| **RFC 5321** | Protokol Transfer Surat Sederhana (SMTP) | M09 |
| **RFC 6409** | Pengiriman Pesan untuk Mail (Port 587) | M09 |
| **RFC 3501 / RFC 9051** | Protokol Akses Pesan Internet (IMAP) Versi 4rev1 / 4rev2 | M10 |
| **RFC 8314** | Cleartext Dianggap Usang: Penggunaan TLS untuk Pengiriman dan Akses Email (Port 993) | M09, M10 |

---

## 2. Sistem Operasi & Manual Hypervisor

### Debian 12 (Kutu Buku) — OS Lab Utama
- Buku Panduan Administrator Debian: <https://www.debian.org/doc/manuals/debian-handbook/>
- Catatan Rilis & Referensi Debian 12: <https://www.debian.org/doc/manuals/debian-reference/>
- Portal Halaman Manual Debian: <https://manpages.debian.org/bookworm/>

### RHEL 9 — Referensi Paritas Arsitektur
- Dokumentasi Red Hat Enterprise Linux 9: <https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9>

### Proxmox VE
- Panduan Administrasi Proxmox VE: <https://pve.proxmox.com/pve-docs/pve-admin-guide.html>
- Konfigurasi Jaringan Proxmox VE (jembatan `vmbr`, VLAN, `virtio`): <https://pve.proxmox.com/wiki/Network_Configuration>

---

## 3. Kernel Linux, Jaringan & Firewall

- Dokumentasi Jaringan Kernel Linux: <https://www.kernel.org/doc/html/latest/networking/>
- Wiki Resmi `nftables`: <https://wiki.nftables.org/>
- Halaman Manual Kunci Debian 12:
  - `man 8 ip`, `man 8 ip-route`, `man 8 ip-link`, `man 8 bridge` (`iproute2`)
  - `man 8 ss`, `man 8 tcpdump`
  - `man 8 nft` (`nftables`)
  - `man 5 sysctl.d`, `man 8 sysctl`
  - `man 5 interfaces` (`ifupdown`)
  - `man 1 systemctl`, `man 1 journalctl`, `man 8 chronyd`

---

## 4. Layanan Infrastruktur Inti (M04–M14)

### DNS — MENGIKAT9
- Manual Referensi Administrator BIND 9 (ARM): <https://bind9.readthedocs.io/>
- Halaman manual: `man 8 named`, `man 5 named.conf`, `man 8 named-checkconf`, `man 8 named-checkzone`, `man 1 dig`

### PKI / CA — OpenSSL
- Dokumentasi Resmi OpenSSL: <https://docs.openssl.org/>
- Halaman manual: `man 1 openssl`, `man 1 openssl-req`, `man 1 openssl-x509`, `man 5 x509v3_config`, `man 8 update-ca-certificates`

### Layanan Direktori — OpenLDAP
- Panduan Administrator Perangkat Lunak OpenLDAP: <https://www.openldap.org/doc/admin25/>
- Halaman manual: `man 8 slapd`, `man 5 slapd-config`, `man 5 slapd.access`, `man 1 ldapsearch`, `man 1 ldapadd`, `man 1 ldapmodify`, `man 1 ldapwhoami`

### Tingkat Web — Nginx & HAProxy
- Dokumentasi Resmi Nginx: <https://nginx.org/en/docs/>
- Dokumentasi Resmi HAProxy: <https://docs.haproxy.org/>
- Halaman manual: `man 8 nginx`, `man 1 haproxy`

### Email & Webmail — Postfix, Dovecot, Roundcube
- Dokumentasi Resmi Postfix: <https://www.postfix.org/documentation.html>
- Parameter Postfix `postconf(5)`: <https://www.postfix.org/postconf.5.html>
- Dokumentasi Resmi Dovecot: <https://doc.dovecot.org/>
- Proyek Email Web Roundcube: <https://roundcube.net/>
- Halaman manual: `man 1 postconf`, `man 1 postmap`, `man 5 master`, `man 1 doveadm`

### VPN Akses Jarak Jauh — OpenVPN
- Manual Referensi OpenVPN 2.6: <https://openvpn.net/community-resources/reference-manual-for-openvpn-2-6/>
- Halaman manual: `man 8 openvpn`

### Otomatisasi — Mungkin
- Dokumentasi Resmi yang Mungkin: <https://docs.ansible.com/>
- Halaman manual: `man 1 ansible`, `man 1 ansible-playbook`, `man 1 ansible-inventory`
