# Verified Engineering References — LKS 2026 Modul A

This curriculum relies exclusively on primary technical specifications, IETF RFCs, Linux `man-pages`, and official upstream documentation.

---

## 1. IETF Request for Comments (RFCs)

| RFC | Title | Relevant Milestone(s) |
| :--- | :--- | :--- |
| **RFC 791** | Internet Protocol (IPv4) | M01, M02 |
| **RFC 1918** | Address Allocation for Private Internets (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`) | M00, M01 |
| **RFC 5737** | IPv4 Address Blocks Reserved for Documentation | M00 (Contrast with lab `200.200.200.0/24`) |
| **RFC 1034** | Domain Names — Concepts and Facilities | M04 |
| **RFC 1035** | Domain Names — Implementation and Specification | M04 |
| **RFC 2181** | Clarifications to the DNS Specification | M04 |
| **RFC 2317** | Classless IN-ADDR.ARPA Delegation (Reverse DNS) | M04 |
| **RFC 5280** | Internet X.509 Public Key Infrastructure Certificate and CRL Profile | M05 |
| **RFC 8446** | The Transport Layer Security (TLS) Protocol Version 1.3 | M05, M08, M09, M10 |
| **RFC 4510** | Lightweight Directory Access Protocol (LDAP): Technical Specification Road Map | M06 |
| **RFC 4511** | Lightweight Directory Access Protocol (LDAP): The Protocol | M06 |
| **RFC 4512** | Lightweight Directory Access Protocol (LDAP): Directory Information Models | M06 |
| **RFC 9110** | HTTP Semantics | M07, M08 |
| **RFC 5321** | Simple Mail Transfer Protocol (SMTP) | M09 |
| **RFC 6409** | Message Submission for Mail (Port 587) | M09 |
| **RFC 3501 / RFC 9051** | Internet Message Access Protocol (IMAP) Version 4rev1 / 4rev2 | M10 |
| **RFC 8314** | Cleartext Considered Obsolete: Use of TLS for Email Submission and Access (Port 993) | M09, M10 |

---

## 2. Operating System & Hypervisor Manuals

### Debian 12 (Bookworm) — Primary Lab OS
- Debian Administrator's Handbook: <https://www.debian.org/doc/manuals/debian-handbook/>
- Debian 12 Release Notes & Reference: <https://www.debian.org/doc/manuals/debian-reference/>
- Debian Manpages Portal: <https://manpages.debian.org/bookworm/>

### RHEL 9 — Architectural Parity Reference
- Red Hat Enterprise Linux 9 Documentation: <https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9>

### Proxmox VE
- Proxmox VE Administration Guide: <https://pve.proxmox.com/pve-docs/pve-admin-guide.html>
- Proxmox VE Network Configuration (`vmbr` bridges, VLANs, `virtio`): <https://pve.proxmox.com/wiki/Network_Configuration>

---

## 3. Linux Kernel, Networking & Firewalling

- Linux Kernel Networking Documentation: <https://www.kernel.org/doc/html/latest/networking/>
- `nftables` Official Wiki: <https://wiki.nftables.org/>
- Key Debian 12 Man-Pages:
  - `man 8 ip`, `man 8 ip-route`, `man 8 ip-link`, `man 8 bridge` (`iproute2`)
  - `man 8 ss`, `man 8 tcpdump`
  - `man 8 nft` (`nftables`)
  - `man 5 sysctl.d`, `man 8 sysctl`
  - `man 5 interfaces` (`ifupdown`)
  - `man 1 systemctl`, `man 1 journalctl`, `man 8 chronyd`

---

## 4. Core Infrastructure Services (M04–M14)

### DNS — BIND9
- BIND 9 Administrator Reference Manual (ARM): <https://bind9.readthedocs.io/>
- Man-pages: `man 8 named`, `man 5 named.conf`, `man 8 named-checkconf`, `man 8 named-checkzone`, `man 1 dig`

### PKI / CA — OpenSSL
- OpenSSL Official Documentation: <https://docs.openssl.org/>
- Man-pages: `man 1 openssl`, `man 1 openssl-req`, `man 1 openssl-x509`, `man 5 x509v3_config`, `man 8 update-ca-certificates`

### Directory Services — OpenLDAP
- OpenLDAP Software Administrator's Guide: <https://www.openldap.org/doc/admin25/>
- Man-pages: `man 8 slapd`, `man 5 slapd-config`, `man 5 slapd.access`, `man 1 ldapsearch`, `man 1 ldapadd`, `man 1 ldapmodify`, `man 1 ldapwhoami`

### Web Tier — Nginx & HAProxy
- Nginx Official Documentation: <https://nginx.org/en/docs/>
- HAProxy Official Documentation: <https://docs.haproxy.org/>
- Man-pages: `man 8 nginx`, `man 1 haproxy`

### Mail & Webmail — Postfix, Dovecot, Roundcube
- Postfix Official Documentation: <https://www.postfix.org/documentation.html>
- Postfix `postconf(5)` Parameters: <https://www.postfix.org/postconf.5.html>
- Dovecot Official Documentation: <https://doc.dovecot.org/>
- Roundcube Webmail Project: <https://roundcube.net/>
- Man-pages: `man 1 postconf`, `man 1 postmap`, `man 5 master`, `man 1 doveadm`

### Remote Access VPN — OpenVPN
- OpenVPN 2.6 Reference Manual: <https://openvpn.net/community-resources/reference-manual-for-openvpn-2-6/>
- Man-pages: `man 8 openvpn`

### Automation — Ansible
- Ansible Official Documentation: <https://docs.ansible.com/>
- Man-pages: `man 1 ansible`, `man 1 ansible-playbook`, `man 1 ansible-inventory`
