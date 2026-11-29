---
i18n:
  source: curriculum/dependency-graph.md
  source_hash: 2695f8ff1cc8
  status: translated
---

# Grafik Ketergantungan Pengetahuan & Hierarki Subdomain

Kurikulum **Akademi Teknik Sistem (SEA)** disusun sebagai **Grafik Asiklik Terarah (DAG)** yang berisi ketergantungan pengetahuan, bukan daftar alat perangkat lunak yang datar. Hal ini memastikan pelajar memahami mekanisme yang mendasarinya sebelum mengonfigurasi daemon atau menulis otomatisasi.

---

## 0. Jalur Pra-Fondasi & Pemula (Tahap 0–4 → Tahap 5–9)

Sebelum memasuki **Domain A–M (Tahap 5–9)**, pemula mutlak maju melalui **Pra-Foundation & Tahapan 0–4** di [`foundation/`](../foundation/index.md), yang membangun model mental yang tepat yang diperlukan oleh setiap subjek titik masuk domain:

```mermaid
flowchart TD
    PF["Pre-Foundation: Orientation & Diagnostic Entry"] --> S0["Stage 0: Digital & Computer Literacy"]
    S0 --> S1["Stage 1: Computing Foundations"]
    S1 --> S2["Stage 2: OS & Linux Entry"]
    S2 --> S3["Stage 3: Computational Thinking & Programming"]
    S3 --> S4["Stage 4: Networking Foundations"]

    S0 --> B1_E["B1: Linux Architecture & Shell"]
    S1 --> A1_E["A1: Computer Architecture"]
    S1 --> D1_E["D1: Physical & Ethernet"]
    S1 --> D2_E["D2: IP & Subnetting (Binary)"]
    S1 --> F3_E["F3: Cryptography Foundations"]
    S2 --> A2_E["A2: Operating Systems"]
    S2 --> B1_E
    S2 --> B2_E["B2: Kernel Interfaces & Processes"]
    S2 --> C1_E["C1: Provisioning & Users"]
    S2 --> E2_E["E2: nftables & iptables"]
    S2 --> F5_E["F5: LDAP & Identity"]
    S2 --> G1_E["G1: Bash & Text Processing"]
    S3 --> A3_E["A3: C & ELF"]
    S3 --> F3_E
    S3 --> G1_E
    S3 --> G2_E["G2: Ansible & Config Mgmt"]
    S4 --> C1_E
    S4 --> D1_E
    S4 --> D2_E
    S4 --> E1_E["E1: Netfilter & Conntrack"]
    S4 --> F1_E["F1: DNS & BIND9"]
    S4 --> F7_E["F7: Web, Nginx & HAProxy"]

    A1_E & B1_E & C1_E & D1_E & E1_E & F1_E & G1_E --> Bridge["Stages 5–9: Domains A–M & Configuration Mastery"]
    Bridge --> LKS["Final LKS 2026 Challenge (Capstone)"]
```


---

## 1. Grafik Ketergantungan Lintas-Domain Utama

```mermaid
flowchart TD
    subgraph Foundation["Pre-Foundation & Stages 0–4 (Beginner Pathway)"]
        S0["Stage 0: Digital Literacy"] --> S1["Stage 1: Computing Foundations"]
        S1 --> S2["Stage 2: OS & Linux Entry"]
        S2 --> S3["Stage 3: Computational Thinking & Programming"]
        S3 --> S4["Stage 4: Networking Foundations"]
    end

    S1 --> A1
    S0 --> B1
    S2 --> B1
    S3 --> A3
    S4 --> D1
    S4 --> F1
    S3 --> G1

    A1["A1: Number Systems, Logic & Computer Architecture"] --> A2["A2: Operating System Concepts & Memory/IO"]
    A2 --> A3["A3: C Fundamentals, Compilation & ELF"]
    A2 --> B1["B1: Linux Architecture, Shell & File Descriptors"]
    A3 --> B2["B2: Processes, Signals, Syscalls & VFS"]
    B1 --> B2
    B2 --> B3["B3: Permissions, Capabilities, PAM & NSS"]
    B2 --> B4["B4: Boot Process, systemd, cgroups & Namespaces"]

    B3 --> C1["C1: Linux Provisioning, Users & Packaging"]
    B4 --> C1
    C1 --> C2["C2: Storage Admin, LVM, RAID & Filesystems"]
    C1 --> M1["M1: Git Internals & Documentation Practices"]

    A1 --> D1["D1: OSI/TCP-IP, Ethernet, ARP & Switching"]
    D1 --> D2["D2: IPv4/IPv6, CIDR, Subnetting & DHCP/SLAAC"]
    D2 --> D3["D3: TCP/UDP, Sockets & Packet Analysis"]
    B4 --> D4["D4: Linux Routing, Policy Routing & Net Namespaces"]
    D3 --> D4
    D4 --> D5["D5: VLANs, Bridging, Bonding, VPNs & OSPF/BGP"]

    D4 --> E1["E1: Netfilter Architecture & Conntrack"]
    E1 --> E2["E2: nftables & iptables Languages"]
    E2 --> E3["E3: NAT, Segmentation & Firewall Architecture"]

    D3 --> F1["F1: DNS Architecture & BIND9"]
    D2 --> F2["F2: DHCP & Time Sync (Chrony/NTP)"]
    A1 --> F3["F3: Cryptographic Foundations"]
    F3 --> F4["F4: PKI, X.509, OpenSSL & TLS"]

    B3 --> F5["F5: Directory Services (LDAP/OpenLDAP, SSSD, Kerberos)"]
    F4 --> F5
    F1 --> F6["F6: Mail Infrastructure (SMTP/IMAP, Postfix, Dovecot, Roundcube)"]
    F4 --> F6
    F5 --> F6
    F1 --> F7["F7: Web & Load Balancing (HTTP/HTTPS, Nginx, HAProxy)"]
    F4 --> F7

    C1 --> G1["G1: Shell Scripting, Regex & Text Processing"]
    M1 --> G1
    G1 --> G2["G2: Idempotency, Ansible & Config Management"]
    E3 --> G2
    F7 --> G2
    G2 --> G3["G3: Terraform/OpenTofu, Secrets & CI/CD Pipelines"]

    B4 --> H1["H1: Hypervisors, KVM/QEMU & libvirt"]
    D5 --> H1
    B4 --> H2["H2: OCI Containers, Podman & Docker"]
    H2 --> H3["H3: Kubernetes Architecture & Operations"]

    C2 --> I1["I1: Storage Protocols (NFS, SMB, iSCSI) & ZFS"]
    I1 --> I2["I2: Relational/NoSQL Databases, ACID, Replication & Backup"]

    E3 --> J1["J1: Threat Modeling, Hardening & Defense in Depth"]
    F4 --> J1
    F5 --> J2["J2: Identity Federation (OIDC/SAML), SSH CA & Incident Response"]

    B4 --> K1["K1: Observability (Metrics, Logs, Traces, Prometheus/Grafana)"]
    I2 --> K2["K2: Performance Profiling (eBPF/perf), SLOs, HA & DR/BCP"]
    K1 --> K2

    H3 --> L1["L1: Distributed Systems, Consensus & Fault Tolerance"]
    K2 --> L1
    L1 --> L2["L2: Cloud IaaS, Hybrid Networking & Anycast Architecture"]
```


---

## 2. Sub-Grafik Terfokus

### 2.1 Rantai Keamanan & Kepercayaan

```mermaid
flowchart LR
    CS["Binary & Entropy"] --> Crypto["Symmetric, Asymmetric & Hashing"]
    Crypto --> PKI["PKI & Certificate Authorities"]
    PKI --> X509["X.509 Extensions & Validation"]
    X509 --> TLS["TLS Handshake & Cipher Suites"]
    TLS --> SecServices["HTTPS / SMTPS / IMAPS / LDAPS / DNSSEC / DoT"]
```


### 2.2 Paket Linux & Rantai Firewall

```mermaid
flowchart LR
    NIC["NIC, Drivers & Ring Buffers"] --> L2["Ethernet, MAC, ARP & VLANs"]
    L2 --> L3["IPv4/IPv6 & Routing Tables"]
    L3 --> NF["Netfilter Hooks & Conntrack"]
    NF --> Rules["nftables / iptables Policy"]
    Rules --> Seg["Multi-Zone NAT & Segmentation"]
```


---

## 3. Hierarki Subdomain Terperinci (Penting vs. Pendukung)

Setiap subdomain diberi tag sebagai **Core (Essential)**—wajib bagi setiap Systems Engineer—atau **Supporting (Contextual)**—memperdalam pemahaman arsitektur dan kemampuan debugging.

### Domain A: Ilmu Komputer & Sistem Komputer
- **A1. Fondasi**: Sistem bilangan (biner/hex), aljabar Boolean, gerbang logika *(Pendukung)*; Arsitektur CPU, register, hierarki memori, memori virtual, interupsi, DMA, bus, UEFI/BIOS/BMC/NUMA *(Core)*.
- **A2. Konsep Sistem Operasi**: Kernel vs. ruang pengguna, panggilan sistem, proses/utas, penjadwalan, konkurensi, sinkronisasi, kebuntuan, manajemen memori, sistem file *(Inti)*.
- **A3. Landasan Pemrograman Sistem**: Struktur data & algoritma untuk sistem *(Pendukung)*; Dasar-dasar C, kompilasi/penautan, biner ELF, perpustakaan statis/dinamis (`ldd`, `objdump`, `strace`) *(Inti)*.

### Domain B: Dasar-Dasar Linux & Internal Kernel
- **B1. Lingkungan Shell & Eksekusi**: Filosofi Linux, distribusi, coreutils GNU, penguraian Bash, variabel lingkungan, kode keluar *(Inti)*.
- **B2. Antarmuka & Proses Kernel**: Proses, sinyal, deskriptor file, pipa/pengalihan, VFS, inode, tautan keras/simbolis, pemasangan, `/proc`, `/sys`, `/dev`, udev, modul kernel *(Inti)*.
- **B3. Kontrol Akses & Plumbing Identitas**: UID/GID, grup tambahan, POSIX ACL, kemampuan Linux, SUID/SGID, PAM, NSS, `sudo` *(Core)*.
- **B4. Boot, Init & Isolasi**: GRUB2, initramfs, `systemd` (unit, target, dependensi, soket, pengatur waktu, `journald`), batas sumber daya, cgroups v2, namespace Linux, penyetelan kernel `sysctl`, ikhtisar eBPF *(Inti)*.

### Domain C: Administrasi & Operasi Sistem Linux
- **C1. Penyediaan & Siklus Hidup**: Nama host, zona waktu, `chrony`/NTP, konfigurasi antarmuka statis & DHCP, konfigurasi penyelesai, siklus hidup pengguna/grup, kebijakan kata sandi, administrasi SSH, manajemen paket (`apt`/`dpkg` vs. `dnf`/`rpm`), peningkatan *(Inti)*.
- **C2. Penyimpanan & Pemulihan**: Partisi (MBR/GPT), LVM2, RAID perangkat lunak (`mdadm`), pemeliharaan sistem file (`ext4`, `xfs`, `btrfs`), mount/fstab, swap, pencadangan/pemulihan, pemantauan sumber daya *(Inti)*.

### Domain D: Rekayasa Jaringan & Arsitektur Protokol
- **D1. Lapisan Fisik & Tautan**: OSI vs. TCP/IP, framing Ethernet, pengalamatan MAC, ARP/NDP, switching, konsep STP, MTU & frame jumbo *(Inti)*.
- **D2. Lapisan & Pengalamatan Jaringan**: IPv4, IPv6, CIDR, subnetting, VLSM, DHCP, SLAAC, ICMP/ICMPv6 *(Core)*.
- **D3. Transportasi & Diagnostik**: Mesin status TCP, UDP, port, soket (`ss`), `tcpdump`, Wireshark, analisis paket sistematis *(Inti)*.
- **D4. Perutean Linux**: Tabel perutean, gateway default, perutean berbasis kebijakan (`ip rule`), metrik rute, namespace jaringan *(Inti)*.
- **D5. Jaringan & VPN Tingkat Lanjut**: VLAN (802.1Q), jembatan Linux, bonding/LACP, terowongan (GRE/VXLAN), WireGuard, OpenVPN, IPsec *(Core)*; Perutean dinamis OSPF & BGP *(Mendukung → Inti untuk trek Jaringan/Cloud)*.

### Domain E: Pemrosesan Paket Linux & Rekayasa Firewall
- **E1. Aliran Paket Kernel**: Kait Netfilter (`PREROUTING`, `INPUT`, `FORWARD`, `OUTPUT`, `POSTROUTING`), status koneksi (`NEW`, `ESTABLISHED`, `RELATED`, `INVALID`) *(Inti)*.
- **E2. Bahasa Firewall**: `nftables` (tabel, rantai, aturan, set, peta, putusan) dan `iptables` warisan/nft-backend *(Inti)*.
- **E3. Arsitektur Firewall**: SNAT, DNAT, penyamaran, penerusan port, pembatasan laju, logging, firewall IPv6, segmentasi multi-zona, pencegahan penguncian bidang manajemen *(Inti)*.

### Domain F: Jaringan Inti & Layanan Infrastruktur
- **F1. DNS & BIND9**: Namespace, rekursif vs. otoritatif, root/TLD, delegasi, lem, zona/transfer, catatan (`SOA`, `NS`, `A`, `AAAA`, `PTR`, `MX`, `CNAME`, `TXT`, `SRV`), caching/TTL, tampilan cakrawala terpisah, ACL, DNSSEC, tata bahasa `named.conf` *(Inti)*.
- **F2. DHCP & Waktu**: DORA, kumpulan, reservasi, agen relai, DHCPv6, NTP/Chrony stratum & drift *(Core)*.
- **F3. Kriptografi**: Entropi, kripto simetris/asimetris, hash, MAC, tanda tangan digital, RSA/ECC, pertukaran kunci *(Inti)*.
- **F4. PKI & TLS**: X.509, CSR, ekstensi (SAN, Batasan Dasar, Penggunaan Kunci, EKU), CA Root/Menengah, rantai, penyimpanan kepercayaan, CRL/OCSP, OpenSSL, jabat tangan TLS 1.2/1.3 *(Inti)*.
- **F5. Layanan Direktori**: Protokol LDAP, DIT, DN/RDN, objectClass, skema, LDIF, filter, ACL, `cn=config`, overlay (`memberof`, `refint`), `syncrepl`, SSSD, Kerberos *(Core)*.
- **F6. Infrastruktur Email**: MUA/MTA/MDA, SMTP/ESMTP/pengiriman, IMAP/POP3, perutean MX, Maildir/mbox, pengguna virtual + LDAP, Postfix, Dovecot, Roundcube, peran DB opsional, SPF/DKIM/DMARC, anti-spam/malware *(Core)*.
- **F7. Penyeimbangan Web & Beban**: HTTP/HTTPS, metode, kode status, header, cookie/sesi, Nginx (blok server, lokasi, proksi terbalik, FastCGI, caching, pembatasan kecepatan), HAProxy (frontend, backend, health check, algoritme, penghentian TLS) *(Inti)*.

### Domain G: Otomatisasi & Infrastruktur sebagai Kode
- **G1. Pemrosesan Shell & Teks**: Skrip Bash, fungsi, jebakan, kode keluar, regex, `grep`, `sed`, `awk`, `find`, `xargs`, `jq` *(Inti)*.
- **G2. Manajemen Konfigurasi**: YAML/JSON/TOML, Jinja2, Ansible (inventaris, fakta, modul, pedoman, penangan, peran, Vault, idempotensi, Molekul/pengujian) *(Inti)*.
- **G3. IaC & Pengiriman Deklaratif**: Status & penyedia Terraform/OpenTofu, Manajemen rahasia (Vault/SOPS), pipeline CI/CD *(Inti untuk Infrastruktur/track Cloud)*.

### Domain H: Virtualisasi, Kontainer & Orkestrasi
- **H1. Virtualisasi**: Tipe 1/2 hypervisor, KVM/QEMU, `libvirt`, jaringan/disk virtual, snapshot *(Core)*.
- **H2. Kontainer**: Spesifikasi OCI, namespace/cgroups/kemampuan dalam kontainer, lapisan image, registry, Podman/Docker, jaringan & volume kontainer *(Inti)*.
- **H3. Orkestrasi**: Bidang kontrol Kubernetes, Pod, Layanan, Deployment, ConfigMaps, Rahasia, CNI, CSI, penjadwalan *(Inti untuk Platform/Trek Terdistribusi)*.

### Domain I: Sistem Penyimpanan & Basis Data
- **I1. Penyimpanan Perusahaan**: Blok/file/objek, ZFS, NFS, SMB, iSCSI, IOPS/throughput/latensi *(Inti)*.
- **I2. Basis data**: Model relasional, SQL, ACID, transaksi, indeks, replikasi, pencadangan WAL/binlog & pemulihan point-in-time *(Inti)*.

### Domain J: Rekayasa Keamanan & Arsitektur Identitas
- **J1. Keamanan Sistem & Jaringan**: triad CIA, pemodelan ancaman, permukaan serangan, hak istimewa paling rendah, pertahanan mendalam, pengerasan Linux/SSH, manajemen kerentanan/patch, `auditd` *(Inti)*.
- **J2. Respons Identitas & Insiden**: OIDC/SAML/OAuth2, Otoritas Sertifikat SSH, pemantauan keamanan, IDS, siklus hidup respons insiden *(Inti)*.

### Domain K: Observabilitas, Performa & Keandalan
- **K1. Observabilitas**: Metrik, log, jejak, Prometheus, Grafana, logging terpusat (rsyslog/Loki), peringatan *(Inti)*.
- **K2. Performa & Keandalan**: Metode USE/RED, `perf`/`bpftrace`, SLI/SLO/SLA, perencanaan kapasitas, RCA tanpa cela, HA/failover, DR/BCP (RPO/RTO) *(Inti)*.

### Domain L: Sistem Terdistribusi & Infrastruktur Cloud/Hybrid
- **L1. Sistem Terdistribusi**: Penemuan layanan, model konsistensi, CAP/PACELC, konsensus Raft/Paxos, model kegagalan, caching, antrian pesan, arsitektur berbasis peristiwa *(Pendukung → Inti untuk Senior/Staf)*.
- **L2. Cloud & Hibrid**: VPC/VNet, cloud IAM, peering BGP/VPN hibrid, Anycast, HA multi-wilayah *(Core untuk trek Cloud)*.

### Domain M: Kontrol Versi, CI/CD & Operasi Rekayasa *(Domain Ekspansi)*
- **M1. Kontrol Versi & Dokumentasi**: Internal Git (objek, pohon, referensi), percabangan/penandatanganan, Catatan Keputusan Arsitektur (ADR), IPAM, diagram topologi, runbook *(Inti)*.

---

## 4. Jalur Pembelajaran Paralel

Setelah **Tahap 1–2 (Domain A, B, C)** berlangsung, pelajar dapat menempuh jalur paralel tanpa hambatan buatan:
- **Track 1 (Jaringan & Firewall)**: `D1–D5` → `E1–E3` (dapat berjalan secara paralel dengan `C2` dan `F3–F4`).
- **Track 2 (Crypto & Trust)**: `F3` → `F4` (hanya bergantung pada `A1` dan CLI dasar; dapat berjalan secara paralel dengan `D1–D3`).
- **Track 3 (Automation & Git)**: `M1` → `G1` (dapat dimulai tepat setelah `B1`/`C1`, sebelum `G2` menunggu layanan).
- **Track 4 (Penyimpanan & DB)**: `C2` → `I1` → `I2` (dapat berjalan secara paralel dengan `F1–F7`).

---

## 5. Pemetaan Tolok Ukur: LKS 2026 (Modul A: Lingkungan Linux)

Skenario **LKS 2026 Modul A** dipetakan sebagai **Tonggak Integrasi Level 3–4**, bukan batasan kurikulum:

| Komponen LKS 2026 | Mata Pelajaran LAUT yang Diperlukan | Prasyarat yang Hilang Sering Dilewatkan dalam Menjejalkan | Perluasan Beyond-LKS di Asia Tenggara |
| :--- | :--- | :--- | :--- |
| IP Statis, Perutean, NAT, Firewall | `D1–D4`, `E1–E3` | Traversal kait Netfilter, status koneksi, perutean kebijakan, tata bahasa `nftables` | BGP/OSPF, firewall IPv6, Anycast |
| BIND9 (DNS) | `F1`, `D3` | Delegasi, catatan perekat, mekanisme transfer zona, tampilan cakrawala terpisah | DNSSEC, DoT/DoH, Anycast DNS HA |
| BukaLDAP | `F5`, `B3`, `F4` | Teori DIT/skema, LDIF `cn=config`, integrasi PAM/NSS/SSSD | Multi-penyedia `syncrepl`, Kerberos |
| OpenSSL CA & TLS | `F3`, `F4` | Entropi, ekstensi X.509 (SAN/EKU), validasi rantai, CRL/OCSP | ACME/step-ca otomatis, HSM |
| Postfix + Tempat Tidur Merpati + Roundcube | `F6`, `F1`, `F4`, `F5` | SMTP vs. pengiriman, Maildir, pemetaan pengguna virtual, SPF/DKIM/DMARC | Rspamd, replikasi Dovecot, pelaporan DMARC |
| Nginx + HAProksi | `F7`, `F4`, `D3` | Status/header HTTP, FastCGI, pemeriksaan kesehatan, penghentian TLS | Pembatasan kecepatan, HTTP/3, VRRP yang dipertahankan |
| OpenVPN | `D5`, `F4`, `E3` | TUN vs. TAP, autentikasi klien berbasis PKI, pendorongan rute, traversal NAT | WireGuard, IPsec IKEv2 |
| Mungkin | `G1`, `G2`, `M1` | Teori idempotensi, multiplexing SSH, Jinja2, Vault, penangan | Pengujian molekul, Terraform, CI/CD |
