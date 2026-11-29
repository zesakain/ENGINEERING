---
i18n:
  source: lks-2026/index.md
  source_hash: a20b1749e33d
  status: translated
---

# LKS 2026: Jalur Pembelajaran Teknik Linier

**Dari Infrastruktur Sederhana hingga Jaringan Perusahaan yang Operasional Penuh**

Kurikulum ini dirancang berdasarkan **Proyek Uji LKS 2026 Modul A (Lingkungan Linux) (v1.1, 05.04.26)**, menggunakan **Debian 12 (Kutu Buku)** sebagai sistem operasi laboratorium utama bersama **RHEL 9 (AlmaLinux / Rocky Linux 9)** catatan paritas arsitektur. Hal ini mengubah spesifikasi kompetisi multi-VM menjadi kemajuan rekayasa yang ketat dan mengutamakan sistem.

---

## 1. Belajar Filsafat

Rekayasa sistem tidak dapat dipelajari dengan menyalin cuplikan konfigurasi atau menjalankan skrip pengaturan yang tidak jelas. Setiap layanan di jaringan perusahaan bergantung pada primitif kernel, resolusi nama, perutean, pemfilteran paket, dan kepercayaan kriptografi di bawahnya.

Jalur pembelajaran ini menerapkan empat aturan yang tidak dapat dinegosiasikan:

1. **Perkembangan Linier Ketat**: Pencapaian **M00 hingga M17** diurutkan berdasarkan ketergantungan teknis yang sulit. Jangan konfigurasikan HAProxy sebelum backend Nginx diverifikasi; jangan mengkonfigurasi Roundcube sebelum Postfix, Dovecot, DNS, LDAP, dan PKI terbukti beroperasi.
2. **Tanpa Pintasan**: Setiap daemon diinstal, dikonfigurasi, dan divalidasi secara manual sebelum otomatisasi apa pun (Ansible) diperkenalkan di M13.
3. **Jelaskan Semuanya**: Setiap perintah dianalisis berdasarkan identitas biner, sintaksis, efek samping kernel/sistem file, kode keluar, dan mode kegagalan. Setiap file konfigurasi diperlakukan sebagai bahasa formal.
4. **Lingkaran Rekayasa 9 Tahap**: Setiap pencapaian mengikuti siklus disiplin yang sama:

```
Understand ──▶ Inspect ──▶ Implement ──▶ Observe ──▶ Verify
    ▲                                                  │
    │                                                  ▼
  Assess ◀──── Explain ◀──── Troubleshoot ◀──────── Break
```


- **Memahami**: Pelajari protokol, RFC/standar, interaksi kernel, dan peran arsitektur.
- **Periksa**: Periksa status OS dasar (`ip`, `ss`, `systemctl`, `/etc/`, `journalctl`) sebelum menyentuh apa pun.
- **Implementasikan**: Membangun layanan secara manual dari dokumentasi utama.
- **Amati**: Perhatikan log, soket, dan pengambilan paket (`tcpdump`, `ss -tulpn`, `journalctl -f`) selama pengoperasian langsung.
- **Verify**: Run deterministic protocol-level probes (`dig`, `openssl s_client`, `ldapsearch`, `curl`, `swaks`) against acceptance criteria.
- **Istirahat**: Memasukkan kesalahan yang realistis (subnet mask salah, aturan `nftables` hilang, SAN tidak cocok, LDAP ACL rusak).
- **Pemecahan Masalah**: Isolasi akar permasalahan menggunakan metode diagnostik 10 langkah bottom-up/top-down.
- **Jelaskan**: Mengartikulasikan *mengapa* sistem berperilaku seperti itu tanpa mengacu pada catatan.
- **Menilai**: Lulus pemeriksaan verifikasi praktis dan konseptual pencapaian tersebut.

---

## 2. Menyelesaikan Topologi Jaringan 6-VM

The lab runs on **Proxmox VE** (Type 1 KVM/QEMU hypervisor) with isolated Linux bridges separating the Management (`MGMT`), Internal (`INT`), Demilitarized Zone (`DMZ`), and simulated External (`WAN`) security zones, plus an OpenVPN `TUN` overlay (`10.0.10.0/24`).

```mermaid
flowchart TB
    subgraph WAN_ZONE["WAN Zone — vmbr2 / NET-WAN (200.200.200.0/24)"]
        EXT["Simulated WAN / Host GW (200.200.200.1)"]
        CLIENT["client (200.200.200.100)<br/>Workstation (boaz / sudo)<br/>OpenVPN Client | CA Trust"]
    end

    subgraph VPN_ZONE["OpenVPN Overlay — tun0 (10.0.10.0/24)"]
        VPN["Remote VPN Clients (boaz)"]
    end

    subgraph MGMT_ZONE["MGMT Zone — vmbr1 / INT-MGMT (172.20.0.0/24) [Out-of-Band Only]"]
        PVE["Proxmox VE Host (172.20.0.1)<br/>Uplink: vmbr0 (enp1s0: 192.168.100.22/24, GW 192.168.100.1)"]
    end

    FW["fw (Router / nftables / OpenVPN)<br/>WAN: 200.200.200.254 | INT: 10.0.1.254<br/>DMZ: 10.0.2.254 | MGMT: 172.20.0.12"]

    subgraph INT_ZONE["INT Zone — vmbr3 / NET-INT (10.0.1.0/24)"]
        INTMAIL["int-mail (10.0.1.10)<br/>BIND9 | OpenLDAP | CA<br/>Postfix | Dovecot | Roundcube"]
    end

    subgraph DMZ_ZONE["DMZ Zone — vmbr4 / NET-DMZ (10.0.2.0/24)"]
        WEBLB["web-lb (10.0.2.10)<br/>HAProxy (80->443 TLS, via-proxy)"]
        WEB01["web-01 (10.0.2.11)<br/>Nginx (:8080)"]
        WEB02["web-02 (10.0.2.12)<br/>Nginx (:8080) | ansible target"]
    end

    EXT <-->|"vmbr2"| FW
    CLIENT <-->|"vmbr2"| FW
    VPN -.->|"UDP 1194"| FW
    FW <-->|"vmbr3"| INTMAIL
    FW <-->|"vmbr4"| WEBLB
    WEBLB <-->|"HTTP :8080"| WEB01
    WEBLB <-->|"HTTP :8080"| WEB02
    PVE ---|"vmbr1 (MGMT .12)"| FW
    PVE ---|"vmbr1 (MGMT .11)"| INTMAIL
    PVE ---|"vmbr1 (MGMT .13)"| WEBLB
    PVE ---|"vmbr1 (MGMT .14)"| WEB01
    PVE ---|"vmbr1 (MGMT .15)"| WEB02
    PVE ---|"vmbr1 (MGMT .16)"| CLIENT
```


---

## 3. Grafik Ketergantungan Milestone

Setiap pencapaian hanya akan terbuka ketika dependensi upstreamnya diverifikasi.

```mermaid
flowchart LR
    M00["M00: Proxmox & Virtual Infra"] --> M01["M01: Linux Foundation"]
    M01 --> M02["M02: Network Fundamentals"]
    M02 --> M03["M03: Topology & Routing"]
    M03 --> M04["M04: DNS & BIND9"]
    M01 --> M05["M05: LDAP & Identity"]
    M01 --> M06["M06: PKI & OpenSSL"]
    M02 --> M07["M07: Nginx Backend (:8080)"]
    M06 --> M08["M08: HAProxy TLS & LB"]
    M07 --> M08
    M03 --> M09["M09: Firewall & nftables"]
    M08 --> M09
    M04 --> M09
    M06 --> M10["M10: OpenVPN (UDP 1194)"]
    M09 --> M10
    M04 --> M11["M11: Mail & Postfix (:587)"]
    M05 --> M11
    M06 --> M11
    M05 --> M12["M12: Dovecot IMAPS (:993)"]
    M06 --> M12
    M11 --> M12
    M12 --> M13["M13: Roundcube Webmail"]
    M01 --> M14["M14: Ansible Automation"]
    M07 --> M14
    M09 --> M15["M15: Client Integration"]
    M10 --> M15
    M13 --> M15
    M14 --> M16["M16: Full Integration"]
    M15 --> M16
    M16 --> M17["M17: Failure Engineering"]
```


---

## 4. Perkiraan Durasi Studi & Pemetaan Kompetensi

| Tonggak Sejarah | Judul | Perkiraan. Jam | Host Utama | Teknologi Inti | Kompetensi Sasaran |
| :--- | :--- | :---: | :--- | :--- | :--- |
| **M00** | Proxmox & Infrastruktur Virtual | 3 jam | Tuan Rumah Proxmox | KVM/QEMU, `vmbr0`–`vmbr4`, `virtio`, `qcow2` | Tingkat 2 (Dasar) |
| **M01** | Yayasan Sistem Linux | 2 jam | Semua 6 VM | `systemd`, izin, `apt`, Bash, `sshd`, `journald` | Tingkat 2 (Dasar) |
| **M02** | Dasar-Dasar Jaringan | 3 jam | Semua 6 VM | Ethernet, IPv4, CIDR, ARP, TCP/UDP, `ip`, `ss`, `tcpdump` | Tingkat 3 (Operasional) |
| **M03** | Topologi & Perutean | 2 jam | `fw`, semua VM | Perutean multi-homed, `ip_forward`, MGMT vs bidang data | Tingkat 3 (Operasional) |
| **M04** | DNS & BIND9 | 4 jam | `int-mail` | BIND9 (`named`), zona maju/mundur, `dig` | Tingkat 4 (Teknik) |
| **M05** | LDAP & Manajemen Identitas | 4 jam | `int-mail` | OpenLDAP (`slapd`), LDIF, OU, `boaz`, `budi`, `svc-mail` | Tingkat 4 (Teknik) |
| **M06** | PKI & OpenSSL | 3 jam | `int-mail` (CA), semua | OpenSSL, X.509v3, SAN, `/opt/grading/ca/` | Tingkat 4 (Teknik) |
| **M07** | Server Web dengan Nginx | 2 jam | `web-01`, `web-02` | Nginx (`:8080`), host virtual, log | Tingkat 3 (Operasional) |
| **M08** | Proksi Terbalik & Penyeimbangan Beban | 3 jam | `web-lb` | HAProxy, HTTP->HTTPS, penghentian TLS, `via-proxy` | Tingkat 4 (Teknik) |
| **M09** | Firewall & nftable | 4 jam | `fw` | `nftables`, CT stateful, penyamaran, DNAT, TCP `9000` | Tingkat 4 (Teknik) |
| **M10** | OpenVPN | 4 jam | `fw` | OpenVPN (`UDP 1194`, `TUN 10.0.10.0/24`, `boaz`, rute push) | Tingkat 4 (Teknik) |
| **M11** | Arsitektur Email & Postfix | 4 jam | `int-mail` | Postfix, Maildir, TCP `587`, STARTTLS, grup LDAP `mail` | Tingkat 4 (Teknik) |
| **M12** | Integrasi IMAP, Tempat Perlindungan Merpati & LDAP | 3 jam | `int-mail` | Tempat perlindungan merpati, IMAPS `993`, `uid`/`mail` autentikasi LDAP, LMTP | Tingkat 4 (Teknik) |
| **M13** | Email Web Roundcube | 3 jam | `int-mail` | Roundcube, PHP-FPM, `https://int-mail.nusantara.id` | Tingkat 3 (Operasional) |
| **M14** | Otomatisasi yang Mungkin | 3 jam | `int-mail`, `web-02` | Mungkin (`/opt/ansible/`, `01-users.yaml`, `02-web.yaml`) | Tingkat 4 (Teknik) |
| **M15** | Konfigurasi & Integrasi Klien | 2 jam | `client` | `boaz` `sudo`, toko kepercayaan CA, klien OpenVPN | Tingkat 3 (Operasional) |
| **M16** | Integrasi Infrastruktur Penuh | 3 jam | Semua 6 VM | Verifikasi E2E 25 poin, peta ketergantungan layanan | Tingkat 4 (Teknik) |
| **M17** | Rekayasa Kegagalan & Penilaian Akhir | 5 jam | Semua 6 VM | 21 skenario kegagalan, RCA 9 bagian, simulasi LKS lengkap | Tingkat 5 (Penguasaan) |
| **Jumlah** | | **57 jam** | | | |

---

## 5. Legenda Status Kemajuan Milestone

Karena kurikulum ini diterbitkan sebagai dokumentasi Markdown statis, **tidak ada kemajuan otomatis yang diklaim atau diterapkan**. Pelajar harus memelihara daftar periksa lokal atau buku catatan teknik menggunakan definisi status berikut:

| Status | Arti | Gerbang Keluar |
| :--- | :--- | :--- |
| `Not Started` | Milestone belum dibuka. | — |
| `Learning` | Membaca arsitektur, RFC, CLI, dan tata bahasa konfigurasi. | Dapat menjelaskan mekanismenya sebelum mengetikkan perintah. |
| `Lab In Progress` | Membangun layanan secara manual pada VM target. | Layanan dimulai dengan bersih tanpa kesalahan. |
| `Verified` | Semua perintah verifikasi tingkat protokol lolos. | Output sesuai dengan kriteria `requirement-traceability.md`. |
| `Mastered` | Injeksi kesalahan yang disengaja diselesaikan dan didiagnosis tanpa bantuan. | Dapat membangun kembali, memverifikasi, dan memecahkan masalah di bawah tekanan waktu. |

---

## 6. Navigasi Kurikulum

### Dokumen Jalur Inti
- [Arsitektur & Topologi Lab Proxmox VE](proxmox-lab.md) — Hypervisor, jembatan (`vmbr0`–`vmbr4`), jalur paket, spesifikasi 6-VM, mode penerapan, dan perencanaan sumber daya.
- [Matriks Penelusuran Persyaratan](requirement-traceability.md) — Pemetaan lengkap persyaratan LKS 2026 Modul A (Halaman 2–12), perintah verifikasi, dan Catatan Spesifikasi.
- [Referensi Terverifikasi](references.md) — Dokumentasi resmi, RFC, halaman manual Debian 12, dan manual upstream.

### Pencapaian (M00–M17)
- [M00: Proxmox & Infrastruktur Virtual](milestones/m00-proxmox-virtual-infra.md)
- [M01: Linux Systems Foundation](milestones/m01-linux-foundation.md)
- [M02: Dasar-Dasar Jaringan](milestones/m02-network-fundamentals.md)
- [M03: Topologi & Perutean](milestones/m03-topology-and-routing.md)
- [M04: DNS & BIND9](milestones/m04-dns-bind9.md)
- [M05: LDAP & Manajemen Identitas](milestones/m05-ldap-identity.md)
- [M06: PKI & OpenSSL](milestones/m06-pki-openssl.md)
- [M07: Server Web dengan Nginx](milestones/m07-nginx-backend.md)
- [M08: Proksi Terbalik & Penyeimbangan Beban](milestones/m08-haproxy-load-balancer.md)
- [M09: Firewall & nftables](milestones/m09-firewall-nftables.md)
- [M10: OpenVPN](milestones/m10-openvpn.md)
- [M11: Arsitektur Email & Postfix](milestones/m11-postfix-mail.md)
- [M12: Integrasi IMAP, Dovecot & LDAP](milestones/m12-dovecot-imap-ldap.md)
- [M13: Roundcube Webmail](milestones/m13-roundcube-webmail.md)
- [M14: Otomatisasi yang Mungkin](milestones/m14-ansible-automation.md)
- [M15: Pengujian Konfigurasi & Integrasi Klien](milestones/m15-client-integration.md)
- [M16: Integrasi Infrastruktur Penuh](milestones/m16-full-integration.md)
- [M17: Rekayasa Kegagalan & Penilaian Akhir](milestones/m17-failure-engineering.md)

### Tautan Langsung Langsung
- [Indeks Pemecahan Masalah & Metode Diagnostik 10 Langkah](troubleshooting-index.md)
- [Penilaian Akhir & Rubrik Penilaian](final-assessment.md)
