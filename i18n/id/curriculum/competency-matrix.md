---
i18n:
  source: curriculum/competency-matrix.md
  source_hash: acf83e04e768
  status: translated
---

# Matriks Kompetensi (Level 1–5)

Kompetensi di **Systems Engineering Academy (SEA)** **ditunjukkan**, bukan disimpulkan dari penyelesaian kursus. Setiap domain dan subjek dipetakan ke lima tingkat teknik progresif.

---

## 1. Definisi Tingkat Kompetensi

| Tingkat | Judul | Kemampuan Inti | Standar Verifikasi |
| :--- | :--- | :--- | :--- |
| **1** | **Pemahaman Dasar** | Menjelaskan masalah yang dipecahkan, terminologi, prinsip inti, dan tanggung jawab komponen. | Pertahanan konseptual lisan/tulis tanpa catatan. |
| **2** | **Kompetensi Operasional** | Mengonfigurasi sistem standar secara manual, membaca halaman manual, dan melakukan verifikasi dasar. | Eksekusi lab terpandu + pemeriksaan penemuan `man`/`--help`. |
| **3** | **Administrasi Profesional** | Menyebarkan dan mengintegrasikan layanan secara mandiri, mendiagnosis kesalahan umum, menerapkan pengerasan. | Penerapan tanpa bantuan + perbaikan injeksi kesalahan satu lapis. |
| **4** | **Teknik Tingkat Lanjut** | Menjelaskan mekanisme internal (syscall, Netfilter, status protokol), merancang konfigurasi yang kompleks, menyelesaikan kesalahan lintas lapisan, menyesuaikan kinerja. | Injeksi kesalahan multi-layer + arsitektur & analisis konfigurasi. |
| **5** | **Rekayasa Sistem Independen** | Merancang arsitektur lengkap dari persyaratan yang ambigu, mengevaluasi trade-off, menguasai teknologi asing melalui dokumen utama, membela keputusan. | Proyek arsitektur terbuka + tantangan teknologi asing + pertahanan lisan. |

---

## 2. Target Kompetensi Domain per Domain

| Domain | Tingkat Dasar 1–2 | Profesional Tingkat 3 | Level 4–5 Mahir / Mandiri |
| :--- | :--- | :--- | :--- |
| **A. Sistem Komputer** | Biner/hex, peran CPU/RAM/penyimpanan, proses vs. thread | Memeriksa ELF/lib bersama, menafsirkan `strace`/peta memori | Mendiagnosis NUMA, cache halaman, penjadwal, dan kemacetan I/O |
| **B. Internal Linux** | Pipa shell/FD, izin, unit dasar `systemd` | Mengonfigurasi PAM/NSS, ACL, kemampuan, unit/pengatur waktu khusus | Men-debug parameter kernel, cgroups v2, namespace, kegagalan boot initramfs |
| **C. Admin Linux** | Pengguna, paket, IP statis, LVM/mount dasar | Penyediaan penuh tanpa kepala, `chrony`, pemulihan RAID/LVM, pengerasan SSH | Penyediaan bare-metal/PXE otomatis, peningkatan tanpa waktu henti |
| **D. Jaringan** | OSI/TCP-IP, subnet CIDR, ARP, `ping`/`ss`/`ip` | Perutean multi-subnet, VLAN, jembatan, WireGuard/OpenVPN, `tcpdump` | Perutean berbasis kebijakan, OSPF/BGP, debugging MTU/VXLAN, desain jaringan lengkap |
| **E. Firewall & Paket** | Kait Netfilter, status koneksi, aturan dasar `nftables` | Router/firewall multi-antarmuka stateful dengan SNAT/DNAT | Segmentasi multi-zona yang kompleks, pembatasan laju, isolasi bidang manajemen |
| **F. Layanan Inti** | Menjelaskan protokol DNS/LDAP/PKI/SMTP/HTTP | Menerapkan BIND9, OpenLDAP, OpenSSL CA, Postfix/Dovecot, Nginx/HAProxy | Split-horizon/DNSSEC, `syncrepl`, TLS PKI lengkap, email & web HA yang didukung LDAP |
| **G. Otomatisasi & IaC** | Skrip Bash dengan kode keluar, regex/`sed`/`awk`/`jq` | Peran Idempoten yang Mungkin, templat Jinja2, Ansible Vault | Terraform/OpenTofu multi-env + Mesin Ansible + CI/CD + Rahasia |
| **H. Virtualisasi & Kontainer** | Menjalankan VM (`libvirt`) dan container (`podman`/`docker`) | Membangun topologi lab virtual, gambar OCI khusus, jaringan kontainer | Penyetelan KVM produksi, desain cluster Kubernetes, pemecahan masalah CNI/CSI |
| **SAYA. Penyimpanan & Basis Data** | Partisi, sistem file, SQL dasar & cadangan | Mengonfigurasi NFS/SMB/iSCSI, replikasi DB, pemulihan terverifikasi | Multipathing ZFS/iSCSI, pemulihan PITR WAL, penyetelan kueri/IOPS |
| **J. Rekayasa Keamanan** | Hak istimewa paling rendah, triad CIA, kunci SSH, dasar-dasar TLS | Pengerasan host/jaringan, `auditd`, integrasi OIDC/SSH CA | Pemodelan ancaman, segmentasi tanpa kepercayaan, respons insiden langsung |
| **K. Observabilitas & Keandalan** | Membaca log (`journalctl`), pemeriksaan dasar CPU/RAM/disk | Menyebarkan log Prometheus/Grafana/pusat, menulis peringatan | Pembuatan profil `perf`/eBPF, anggaran kesalahan SLI/SLO, failover HA & latihan DR |
| **L. Terdistribusi & Cloud** | Klien-server, penyeimbangan beban, konsep caching | Menerapkan proksi HA, Redis/antrian, VPC cloud dasar | Merancang sistem konsensus/toleransi kesalahan, arsitektur hybrid BGP/Anycast |
| **M. Kontrol Versi & Operasi** | Git melakukan/cabang, dokumen penurunan harga dasar | Alur kerja Git, IPAM, diagram topologi, runbook | Internal Git, ADR, postmortem yang tidak bersalah, pipeline docs-as-code |
