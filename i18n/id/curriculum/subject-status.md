---
i18n:
  source: curriculum/subject-status.md
  source_hash: d3abe2314de1
  status: translated
---

# Status Subjek & Pelacak Jaminan Kualitas

Pelacak ini mencatat status penulisan, tinjauan teknis, dan validasi praktik setiap modul di **Systems Engineering Academy (SEA)**.

Siklus hidup: `Planned` → `Researching` → `Drafting` → `Under Technical Review` → `Under Practical Validation` → `Complete`

> **Catatan tentang Validasi Praktis**: Eksekusi lab multi-VM penuh (KVM/libvirt/BIND9/OpenLDAP/Postfix) memerlukan host virtualisasi lokal dengan hak istimewa root dan didokumentasikan untuk eksekusi pelajar. Modul yang diverifikasi secara struktural dan teknis melalui dokumentasi utama diberi tanda `Under Technical Review` atau `Complete` (untuk pemeriksaan statis/konseptual).

---

## Subjek Domain (Domain A–M)

| tanda pengenal | Domain | Modul Mata Pelajaran | Standar 16 Bagian | Status |
| :--- | :--- | :--- | :--- | :--- |
| **A1** | Ilmu Komputer | [Arsitektur & Perangkat Keras Komputer](../subjects/computer-science/a1-computer-architecture.md) | Terverifikasi | Lengkap (Statis/Teknis) |
| **A2** | Ilmu Komputer | [Sistem Operasi](../subjects/computer-science/a2-operating-systems.md) | Terverifikasi | Lengkap (Statis/Teknis) |
| **A3** | Ilmu Komputer | [C, Kompilasi & ELF](../subjects/computer-science/a3-c-and-elf.md) | Terverifikasi | Lengkap (Statis/Teknis) |
| **B1** | Internal Linux | [Arsitektur Linux & Shell](../subjects/linux-fundamentals/b1-linux-architecture-and-shell.md) | Terverifikasi | Di Bawah Validasi Praktis |
| **B2** | Internal Linux | [Antarmuka & Proses Kernel](../subjects/linux-fundamentals/b2-kernel-interfaces-and-processes.md) | Terverifikasi | Di Bawah Validasi Praktis |
| **B3** | Internal Linux | [Izin, Kemampuan & Identitas](../subjects/linux-fundamentals/b3-permissions-capabilities-identity.md) | Terverifikasi | Di Bawah Validasi Praktis |
| **B4** | Internal Linux | [Boot, systemd & Isolasi](../subjects/linux-fundamentals/b4-boot-systemd-isolation.md) | Terverifikasi | Di Bawah Validasi Praktis |
| **C1** | Admin Linux | [Penyediaan, Pengguna & Jaringan](../subjects/linux-administration/c1-provisioning-users-networking.md) | Terverifikasi | Di Bawah Validasi Praktis |
| **C2** | Admin Linux | [Penyimpanan, Pencadangan & Kinerja](../subjects/linux-administration/c2-storage-backup-performance.md) | Terverifikasi | Di Bawah Validasi Praktis |
| **D1** | Jaringan | [Fisik, Tautan & Ethernet](../subjects/networking/d1-physical-link-ethernet.md) | Terverifikasi | Di Bawah Validasi Praktis |
| **D2** | Jaringan | [Pengalamatan IP & Subnetting](../subjects/networking/d2-ip-addressing-subnetting.md) | Terverifikasi | Di Bawah Validasi Praktis |
| **D3** | Jaringan | [Transportasi, Soket & Analisis](../subjects/networking/d3-transport-sockets-analysis.md) | Terverifikasi | Di Bawah Validasi Praktis |
| **D4** | Jaringan | [Perutean & Ruang Nama Jaringan](../subjects/networking/d4-routing-and-namespaces.md) | Terverifikasi | Di Bawah Validasi Praktis |
| **H5** | Jaringan | [VLAN, VPN & Perutean Dinamis](../subjects/networking/d5-vlans-vpns-dynamic-routing.md) | Terverifikasi | Di Bawah Validasi Praktis |
| **E1** | tembok api | [Netfilter & Conntrack](../subjects/firewall/e1-netfilter-and-conntrack.md) | Terverifikasi | Di Bawah Validasi Praktis |
| **E2** | tembok api | [nftables & iptables](../subjects/firewall/e2-nftables-and-iptables.md) | Terverifikasi | Di Bawah Validasi Praktis |
| **E3** | tembok api | [NAT, Segmentasi & Arsitektur](../subjects/firewall/e3-nat-segmentation-architecture.md) | Terverifikasi | Di Bawah Validasi Praktis |
| **F1** | Layanan Inti | [DNS & BIND9](../subjects/dns/f1-dns-and-bind9.md) | Terverifikasi | Di Bawah Validasi Praktis |
| **F2** | Layanan Inti | [DHCP & Sinkronisasi Waktu](../subjects/dhcp/f2-dhcp-and-time-sync.md) | Terverifikasi | Di Bawah Validasi Praktis |
| **F3** | Layanan Inti | [Dasar Kriptografi](../subjects/cryptography-pki/f3-cryptography-foundations.md) | Terverifikasi | Lengkap (Statis/Teknis) |
| **F4** | Layanan Inti | [PKI, X.509 & TLS](../subjects/cryptography-pki/f4-pki-x509-tls.md) | Terverifikasi | Di Bawah Validasi Praktis |
| **F5** | Layanan Inti | [LDAP, OpenLDAP & Identitas](../subjects/ldap/f5-ldap-openldap-identity.md) | Terverifikasi | Di Bawah Validasi Praktis |
| **F6** | Layanan Inti | [Infrastruktur Email](../subjects/mail/f6-mail-infrastructure.md) | Terverifikasi | Di Bawah Validasi Praktis |
| **F7** | Layanan Inti | [Web, Nginx & HAProxy](../subjects/web/f7-web-nginx-haproxy.md) | Terverifikasi | Di Bawah Validasi Praktis |
| **G1** | Otomatisasi | [Bash & Pemrosesan Teks](../subjects/automation/g1-bash-and-text-processing.md) | Terverifikasi | Di Bawah Validasi Praktis |
| **G2** | Otomatisasi | [Manajemen yang Mungkin & Konfigurasi](../subjects/automation/g2-ansible-and-config-mgmt.md) | Terverifikasi | Di Bawah Validasi Praktis |
| **G3** | Otomatisasi | [IaC, Terraform & Rahasia](../subjects/automation/g3-iac-terraform-and-secrets.md) | Terverifikasi | Di Bawah Validasi Praktis |
| **H1** | Virtualisasi | [KVM, QEMU & libvirt](../subjects/virtualization/h1-virtualization-kvm-libvirt.md) | Terverifikasi | Di Bawah Validasi Praktis |
| **H2** | Virtualisasi | [Kontainer OCI, Podman & Docker](../subjects/virtualization/h2-containers-oci-docker-podman.md) | Terverifikasi | Di Bawah Validasi Praktis |
| **H3** | Virtualisasi | [Yayasan Kubernetes](../subjects/virtualization/h3-kubernetes-foundations.md) | Terverifikasi | Di Bawah Validasi Praktis |
| **I1** | Penyimpanan & DB | [Penyimpanan Perusahaan](../subjects/storage-databases/i1-enterprise-storage.md) | Terverifikasi | Di Bawah Validasi Praktis |
| **I2** | Penyimpanan & DB | [Sistem Basis Data](../subjects/storage-databases/i2-database-systems.md) | Terverifikasi | Di Bawah Validasi Praktis |
| **J1** | Keamanan | [Arsitektur & Pengerasan Keamanan](../subjects/security/j1-security-architecture-hardening.md) | Terverifikasi | Di Bawah Validasi Praktis |
| **J2** | Keamanan | [Audit, IDS & Respons Insiden](../subjects/security/j2-auditing-ids-incident-response.md) | Terverifikasi | Di Bawah Validasi Praktis |
| **K1** | Observabilitas | [Observabilitas, Prometheus & Grafana](../subjects/monitoring-reliability/k1-observability-prometheus-grafana.md) | Terverifikasi | Di Bawah Validasi Praktis |
| **K2** | Observabilitas | [Kinerja, SRE & Pemulihan Bencana](../subjects/monitoring-reliability/k2-performance-sre-disaster-recovery.md) | Terverifikasi | Di Bawah Validasi Praktis |
| **L1** | Didistribusikan | [Sistem & Konsensus Terdistribusi](../subjects/distributed-systems/l1-distributed-systems-consensus.md) | Terverifikasi | Lengkap (Statis/Teknis) |
| **L2** | Didistribusikan | [Infrastruktur Cloud & Hibrid](../subjects/distributed-systems/l2-cloud-and-hybrid-infrastructure.md) | Terverifikasi | Lengkap (Statis/Teknis) |
| **M1** | Operasi Teknik | [Git, CI/CD & Operasi Teknik](../subjects/engineering-operations/m1-git-cicd-and-engineering-ops.md) | Terverifikasi | Lengkap (Statis/Teknis) |
