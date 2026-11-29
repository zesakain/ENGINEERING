---
i18n:
  source: foundation/index.md
  source_hash: be6b8db36dc1
  status: translated
---

# Mulai Di Sini: Dari Pemula Mutlak hingga Systems Engineer Mandiri

Selamat datang di **Systems Engineering Academy (SEA)**.

Jika Anda **belum pernah memakai Linux**, **belum pernah membuka terminal**, atau merasa bingung ketika orang membicarakan "kernel", "IP address", dan "command line", Anda berada di tempat yang tepat. Panduan ini dirancang dari nol. Anda tidak memerlukan gelar ilmu komputer. Anda tidak perlu menghafal perintah-perintah misterius. Setiap simbol, tombol, konsep, dan alat akan dijelaskan lebih dulu dengan bahasa sederhana, dihubungkan dengan cara mesin sungguhan bekerja, lalu dilatih langkah demi langkah sampai Anda mampu membangun dan men-troubleshoot infrastruktur enterprise lengkap secara mandiri.

Seluruh materi tersedia dalam **Bahasa Indonesia** dan **English** dengan cakupan teknis yang sama. Istilah teknis standar bahasa Inggris (misalnya *kernel*, *process*, *subnet*) sengaja dipertahankan agar Anda terbiasa membaca dokumentasi resmi, dan setiap istilah baru dijelaskan dalam bahasa Indonesia. Lihat juga [Glosarium Teknis Dwibahasa](bilingual-glossary.md).

---

## 1. Dari Mana Sebaiknya Mulai?

Sebelum masuk lebih dalam, luangkan 5 menit untuk menemukan titik awal Anda:

- **Belum pernah memakai terminal atau mengedit file teks biasa?** Mulai dari **[Stage 0: Digital and Computer Literacy](stage-00-digital-computer-literacy.md)**.
- **Nyaman dengan file, folder, dan mengetik, tetapi belum paham cara kerja CPU, RAM, atau binary?** Mulai dari **[Stage 1: Computing Foundations](stage-01-computing-foundations.md)**.
- **Paham hardware dan binary, tetapi baru mengenal Linux dan command line?** Mulai dari **[Stage 2: Operating Systems and Linux Entry](stage-02-os-and-linux-entry.md)**.
- **Tidak yakin posisi Anda?** Ikuti **[Diagnostic Entry Assessment](diagnostic-entry-assessment.md)** untuk menentukan titik mulai secara akurat tanpa membuang waktu atau melewati fondasi penting.

> [!TIP]
> **Biarkan [Progressive Technical Glossary](progressive-glossary.md) terbuka di tab lain.** Setiap kali menemukan istilah teknis yang terlupa, cari di sana untuk penjelasan sederhana sekaligus definisi engineering yang presisi.

---

## 2. Roadmap Lengkap: Stage 0–9 & LKS 2026 Final

Academy ini disusun sebagai pendakian berkesinambungan dan kumulatif dari literasi komputer dasar menuju systems engineering mandiri.

| Stage | Title | Core Focus | Target Outcome | Curriculum & Domain Links |
| :--- | :--- | :--- | :--- | :--- |
| **Stage 0** | **Digital & Computer Literacy** | Hardware vs. software, Input-Process-Output-Storage, file & folder, OS vs. aplikasi, desktop, shortcut keyboard, membuka terminal, mengedit teks dengan `nano`, keamanan digital dasar | Mampu menggunakan komputer dengan percaya diri, membuat/mengedit file teks biasa, dan memakai terminal tanpa rasa takut | [Stage 0](stage-00-digital-computer-literacy.md) · [Lab Level 1](progressive-labs-levels-1-to-10.md) |
| **Stage 1** | **Computing Foundations** | Bit & byte, binary/decimal/hex, CPU fetch-decode-execute, register, RAM vs. storage, motherboard/bus, firmware BIOS/UEFI, cara program dieksekusi | Mampu menjelaskan apa yang terjadi secara fisik dan logis sejak tombol power ditekan sampai program berjalan | [Stage 1](stage-01-computing-foundations.md) · [Domain A: Computer Science (A1–A3)](../subjects/computer-science/a1-computer-architecture.md) |
| **Stage 2** | **OS & Linux Entry** | Kernel vs. user space, process, directory tree, absolute/relative path, permission, anatomi CLI lengkap (`stdin`/`stdout`/`stderr`, exit code, pipe, redirection, `sudo`), `apt`, `systemd`, log | Mengoperasikan sistem Linux dari command line, memahami setiap karakter yang diketik, mengelola package & service | [Stage 2](stage-02-os-and-linux-entry.md) · [Domain B: Linux Fundamentals (B1–B4)](../subjects/linux-fundamentals/b1-linux-architecture-and-shell.md) |
| **Stage 3** | **Computational Thinking & Programming** | Algoritma, variabel, conditional, loop, function, data structure, debugging, Bash scripting & model mental Python/C | Memecah masalah menjadi langkah deterministik, membaca dan menulis script dasar, serta mengotomasi tugas berulang | [Stage 3](stage-03-computational-thinking-and-programming.md) · [Domain A3](../subjects/computer-science/a3-c-and-elf.md) · [Domain G1](../subjects/automation/g1-bash-and-text-processing.md) |
| **Stage 4** | **Networking Foundations** | Packet, MAC vs. IP address, subnet & CIDR, ARP, DNS, DHCP, TCP vs. UDP, port, routing, `ip`, `ss`, `ping`, `dig` | Menelusuri bagaimana data keluar dari mesin Anda, melewati switch dan router, lalu mencapai layanan jarak jauh | [Stage 4](stage-04-networking-foundations.md) · [Domain D: Network Engineering (D1–D5)](../subjects/networking/d1-physical-link-ethernet.md) |
| **Stage 5** | **Core Linux Admin & Packet Processing** | User/provisioning, storage LVM/RAID, performance, network namespace, VLAN, VPN, Netfilter, `nftables`, NAT | Mengadministrasi server Linux multi-disk dan membangun jaringan tersegmentasi dengan firewall | [Stages 5–9 Bridge](stage-05-to-09-bridge-and-mastery.md) · [Domain C (C1–C2)](../subjects/linux-administration/c1-provisioning-users-networking.md) · [Domain E (E1–E3)](../subjects/firewall/e1-netfilter-and-conntrack.md) |
| **Stage 6** | **Network & Infrastructure Services** | DNS authoritative/recursive (BIND9), DHCP/NTP, Cryptography, PKI/TLS, OpenLDAP, Mail (Postfix/Dovecot), Web (Nginx/HAProxy) | Men-deploy dan mengintegrasikan layanan inti internet dan enterprise dari nol | [Stages 5–9 Bridge](stage-05-to-09-bridge-and-mastery.md) · [Domain F (F1–F7)](../subjects/dns/f1-dns-and-bind9.md) |
| **Stage 7** | **Automation, Virtualization & Containers** | Idempotency Ansible, Terraform IaC, KVM/QEMU/libvirt, container OCI (Podman/Docker), dasar Kubernetes | Menyediakan VM, container, dan infrastruktur yang dapat direproduksi secara otomatis melalui code | [Stages 5–9 Bridge](stage-05-to-09-bridge-and-mastery.md) · [Domain G (G1–G3)](../subjects/automation/g1-bash-and-text-processing.md) · [Domain H (H1–H3)](../subjects/virtualization/h1-virtualization-kvm-libvirt.md) |
| **Stage 8** | **Storage, Security & Observability** | Enterprise storage, PostgreSQL/database, OS hardening, auditing/IDS, Prometheus/Grafana, SRE & disaster recovery | Meng-hardening sistem, memantau metrics/log, dan pulih dari kegagalan storage atau service | [Stages 5–9 Bridge](stage-05-to-09-bridge-and-mastery.md) · [Domain I](../subjects/storage-databases/i1-enterprise-storage.md) · [Domain J](../subjects/security/j1-security-architecture-hardening.md) · [Domain K](../subjects/monitoring-reliability/k1-observability-prometheus-grafana.md) |
| **Stage 9** | **Distributed Systems, Cloud & Ops** | Consensus, replication, hybrid cloud, workflow Git, pipeline CI/CD, engineering operations | Merancang arsitektur terdistribusi yang tangguh dan mengoperasikan infrastruktur dengan disiplin software engineering | [Stages 5–9 Bridge](stage-05-to-09-bridge-and-mastery.md) · [Domain L (L1–L2)](../subjects/distributed-systems/l1-distributed-systems-consensus.md) · [Domain M (M1)](../subjects/engineering-operations/m1-git-cicd-and-engineering-ops.md) |
| **Final** | **LKS 2026 Capstone** | Topologi enterprise multi-VM Proxmox lengkap (Routing, DNS, LDAP, PKI, Nginx/HAProxy, nftables, OpenVPN, Mail, Ansible, Fault Engineering) | Merancang, membangun, memverifikasi, dan men-troubleshoot infrastruktur kelas produksi secara mandiri dalam kondisi kompetisi | [LKS 2026 Learning Path](../lks-2026/index.md) · [Capstone Project](../projects/capstone-independent-engineering.md) |

### Peta Dependensi Progresi

```mermaid
flowchart TD
    S0["Stage 0: Digital & Computer Literacy"] --> S1["Stage 1: Computing Foundations"]
    S1 --> S2["Stage 2: OS & Linux Entry"]
    S2 --> S3["Stage 3: Computational Thinking & Programming"]
    S2 --> S4["Stage 4: Networking Foundations"]
    S3 --> S5["Stage 5: Core Linux Admin & Firewalls (Domains C, E)"]
    S4 --> S5
    S5 --> S6["Stage 6: Infrastructure Services & PKI (Domain F)"]
    S5 --> S7["Stage 7: Automation, VMs & Containers (Domains G, H)"]
    S6 --> S8["Stage 8: Storage, Security & Observability (Domains I, J, K)"]
    S7 --> S8
    S8 --> S9["Stage 9: Distributed Systems, Cloud & Ops (Domains L, M)"]
    S9 --> LKS["Final: LKS 2026 Independent Engineering Capstone"]
```

---

## 3. Aturan Progresi Berbasis Penguasaan (8 Kriteria)

Dalam pendidikan tradisional, Anda naik tingkat ketika kalender menyatakannya, meskipun baru memahami 60% materi. Dalam Systems Engineering, **fondasi yang dangkal menyebabkan kegagalan fatal di kemudian hari** (subnet mask yang salah dipahami merusak firewall; permission yang salah dipahami merusak kunci TLS).

Anda hanya boleh naik dari satu stage ke stage berikutnya **setelah memenuhi seluruh 8 kriteria penguasaan**:

1. **Plain-Language Explanation**: Anda dapat menjelaskan setiap konsep inti stage tersebut secara lisan atau tulisan kepada teman non-teknis tanpa bersembunyi di balik buzzword.
2. **Zero-Magic Comprehension**: Anda tidak pernah mengetik perintah yang tidak dapat Anda bedah. Untuk setiap perintah, Anda dapat menunjukkan executable, option/flag, argument, output yang diharapkan, dan efek sampingnya.
3. **Hands-On Lab Completion**: Anda sendiri telah menjalankan semua langkah wajib pada [Progressive Labs (Levels 1–10)](progressive-labs-levels-1-to-10.md) di mesin fisik atau virtual, bukan sekadar membacanya.
4. **Independent Verification**: Anda tidak berasumsi sesuatu berhasil hanya karena perintah tidak menampilkan error. Anda membuktikannya dengan perintah verifikasi atau langkah inspeksi yang independen.
5. **Fault-Injection & Troubleshooting**: Anda mampu mendiagnosis dan memperbaiki minimal satu kerusakan yang sengaja dibuat (fault injection) dengan metode terstruktur, bukan coba-coba acak.
6. **Common-Mistake Awareness**: Anda mengenali kesalahan khas pemula pada stage tersebut dan tahu cara mencegah atau memulihkannya dengan aman.
7. **Mastery Check Passing Standard**: Anda dapat menjawab seluruh pertanyaan Mastery Check konseptual dan praktikal di akhir stage dengan benar tanpa mencari sintaks dasar.
8. **Prerequisite Integrity**: Anda tidak melewati stage sebelumnya kecuali telah lulus bagian yang sesuai pada [Diagnostic Entry Assessment](diagnostic-entry-assessment.md).

---

## 4. Cara Setiap Pelajaran Foundation Diajarkan

Stage 0 sampai 4 mengikuti **Urutan Pengajaran 14 Langkah yang Ramah Pemula** untuk setiap topik utama:

1. **Familiar Problem** — Mulai dari situasi sehari-hari yang sudah Anda kenal.
2. **Why It Is Needed** — Jelaskan mengapa komputer membutuhkan solusi untuk masalah ini.
3. **Plain Language** — Uraikan gagasannya tanpa jargon.
4. **Technical Term** — Perkenalkan nama engineering yang tepat untuk konsep tersebut.
5. **Relationships** — Tunjukkan hubungannya dengan hal yang sudah dipelajari.
6. **Mechanism** — Jelaskan apa yang sebenarnya terjadi di dalam mesin.
7. **Concrete Example** — Telusuri kasus nyata yang spesifik dengan angka atau file sungguhan.
8. **Demonstration** — Tunjukkan tindakan atau perintah persisnya langkah demi langkah.
9. **Explain Every Part** — Bedah setiap simbol, tombol, kata, dan baris output.
10. **Experiment** — Berikan latihan praktik yang aman untuk dicoba sendiri.
11. **Common Mistakes** — Soroti kesalahan yang paling sering terjadi dan cara memperbaikinya.
12. **Verification** — Tunjukkan cara membuktikan pekerjaan Anda benar-benar berhasil.
13. **Complex Application** — Hubungkan keterampilan kecil dengan tugas engineering dunia nyata.
14. **Mastery Check** — Uji pemahaman Anda sebelum melanjutkan.

---

## 5. Pusat Navigasi Lengkap

### Foundation & Entry
- [Diagnostic Entry Assessment](diagnostic-entry-assessment.md)
- [Stage 0: Digital and Computer Literacy](stage-00-digital-computer-literacy.md)
- [Stage 1: Computing Foundations](stage-01-computing-foundations.md)
- [Stage 2: Operating Systems and Linux Entry](stage-02-os-and-linux-entry.md)
- [Stage 3: Computational Thinking and Programming](stage-03-computational-thinking-and-programming.md)
- [Stage 4: Networking Foundations](stage-04-networking-foundations.md)
- [Stages 5–9: Engineering Bridge & Mastery](stage-05-to-09-bridge-and-mastery.md)
- [Progressive Labs (Levels 1–10)](progressive-labs-levels-1-to-10.md)
- [Progressive Technical Glossary](progressive-glossary.md)

### Domains A–M (Kurikulum Engineering Lengkap)
- **Domain A — Computer Science & Systems**: [A1 Computer Architecture](../subjects/computer-science/a1-computer-architecture.md) · [A2 Operating Systems](../subjects/computer-science/a2-operating-systems.md) · [A3 C, Compilation & ELF](../subjects/computer-science/a3-c-and-elf.md)
- **Domain B — Linux Fundamentals & Internals**: [B1 Linux Architecture & Shell](../subjects/linux-fundamentals/b1-linux-architecture-and-shell.md) · [B2 Kernel Interfaces & Processes](../subjects/linux-fundamentals/b2-kernel-interfaces-and-processes.md) · [B3 Permissions, Capabilities & Identity](../subjects/linux-fundamentals/b3-permissions-capabilities-identity.md) · [B4 Boot, systemd & Isolation](../subjects/linux-fundamentals/b4-boot-systemd-isolation.md)
- **Domain C — Linux Systems Administration**: [C1 Provisioning, Users & Networking](../subjects/linux-administration/c1-provisioning-users-networking.md) · [C2 Storage, Backup & Performance](../subjects/linux-administration/c2-storage-backup-performance.md)
- **Domain D — Network Engineering**: [D1 Physical, Link & Ethernet](../subjects/networking/d1-physical-link-ethernet.md) · [D2 IP Addressing & Subnetting](../subjects/networking/d2-ip-addressing-subnetting.md) · [D3 Transport, Sockets & Analysis](../subjects/networking/d3-transport-sockets-analysis.md) · [D4 Routing & Network Namespaces](../subjects/networking/d4-routing-and-namespaces.md) · [D5 VLANs, VPNs & Dynamic Routing](../subjects/networking/d5-vlans-vpns-dynamic-routing.md)
- **Domain E — Linux Firewall & Packet Processing**: [E1 Netfilter & Conntrack](../subjects/firewall/e1-netfilter-and-conntrack.md) · [E2 nftables & iptables](../subjects/firewall/e2-nftables-and-iptables.md) · [E3 NAT, Segmentation & Architecture](../subjects/firewall/e3-nat-segmentation-architecture.md)
- **Domain F — Network & Infrastructure Services**: [F1 DNS & BIND9](../subjects/dns/f1-dns-and-bind9.md) · [F2 DHCP & Time Sync](../subjects/dhcp/f2-dhcp-and-time-sync.md) · [F3 Cryptography Foundations](../subjects/cryptography-pki/f3-cryptography-foundations.md) · [F4 PKI, X.509 & TLS](../subjects/cryptography-pki/f4-pki-x509-tls.md) · [F5 LDAP & OpenLDAP](../subjects/ldap/f5-ldap-openldap-identity.md) · [F6 Mail Infrastructure](../subjects/mail/f6-mail-infrastructure.md) · [F7 Web, Nginx & HAProxy](../subjects/web/f7-web-nginx-haproxy.md)
- **Domain G — Automation & IaC**: [G1 Bash & Text Processing](../subjects/automation/g1-bash-and-text-processing.md) · [G2 Ansible & Config Mgmt](../subjects/automation/g2-ansible-and-config-mgmt.md) · [G3 IaC, Terraform & Secrets](../subjects/automation/g3-iac-terraform-and-secrets.md)
- **Domain H — Virtualization & Containers**: [H1 KVM, QEMU & libvirt](../subjects/virtualization/h1-virtualization-kvm-libvirt.md) · [H2 OCI Containers, Podman & Docker](../subjects/virtualization/h2-containers-oci-docker-podman.md) · [H3 Kubernetes Foundations](../subjects/virtualization/h3-kubernetes-foundations.md)
- **Domain I — Storage & Databases**: [I1 Enterprise Storage](../subjects/storage-databases/i1-enterprise-storage.md) · [I2 Database Systems](../subjects/storage-databases/i2-database-systems.md)
- **Domain J — Security Engineering**: [J1 Security Architecture & Hardening](../subjects/security/j1-security-architecture-hardening.md) · [J2 Auditing, IDS & Incident Response](../subjects/security/j2-auditing-ids-incident-response.md)
- **Domain K — Observability & Reliability**: [K1 Observability, Prometheus & Grafana](../subjects/monitoring-reliability/k1-observability-prometheus-grafana.md) · [K2 Performance, SRE & Disaster Recovery](../subjects/monitoring-reliability/k2-performance-sre-disaster-recovery.md)
- **Domain L — Distributed Systems & Cloud**: [L1 Distributed Systems & Consensus](../subjects/distributed-systems/l1-distributed-systems-consensus.md) · [L2 Cloud & Hybrid Infrastructure](../subjects/distributed-systems/l2-cloud-and-hybrid-infrastructure.md)
- **Domain M — Version Control & Engineering Ops**: [M1 Git, CI/CD & Engineering Ops](../subjects/engineering-operations/m1-git-cicd-and-engineering-ops.md)

### Jalur Capstone Final & Kompetisi
- [LKS 2026 Learning Path Overview](../lks-2026/index.md)
- [Capstone: Independent Engineering (LKS 2026)](../projects/capstone-independent-engineering.md)
- [Assessments (Levels 1–5)](../assessments/level-1-2-foundational-operational.md)
- [Laboratories](../laboratories/environment/lab-environment-setup.md)
