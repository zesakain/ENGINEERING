---
i18n:
  source: curriculum/vision.md
  source_hash: 85b26b691075
  status: translated
---

# Akademi Teknik Sistem (SEA) — Visi & Cakupan

## 1. Pernyataan Misi

**Systems Engineering Academy (SEA)** adalah sistem pengetahuan teknis jangka panjang yang digerakkan oleh prinsip yang dirancang untuk mengembangkan pelajar mulai dari pemahaman ilmu komputer dasar hingga kompetensi Rekayasa Sistem tingkat produksi yang mandiri.

SEA **bukan** sebuah bootcamp, kumpulan tutorial salin-tempel, panduan pelatihan sertifikasi vendor, atau buku pedoman khusus kompetisi. Ini adalah kurikulum teknik terbuka dan berversi yang dibangun berdasarkan **mekanisme, arsitektur, ketergantungan, dan penalaran sistematis**.

---

## 2. Target Hasil Rekayasa

Lulusan Akademi Teknik Sistem dapat secara mandiri:

1. **Memahami internal**: Jelaskan bagaimana perangkat keras, kernel, sistem file, tumpukan jaringan, dan protokol beroperasi di bawah lapisan abstraksi.
2. **Arsitektur desain**: Menerjemahkan persyaratan yang tidak lengkap atau ambigu ke dalam topologi infrastruktur yang aman, terukur, dan dapat dipelihara.
3. **Penyediaan dari nol**: Bangun sistem operasi, jaringan, dan layanan terdistribusi mulai dari lingkungan yang tidak dikonfigurasi tanpa bergantung pada skrip pembungkus buram.
4. **Mengintegrasikan sistem heterogen**: Menggabungkan identitas, DNS, PKI, perutean, firewall, email, web, penyimpanan, dan otomatisasi ke dalam platform yang kohesif.
5. **Menavigasi dokumentasi yang asing**: Baca RFC, halaman manual, dokumentasi kernel, dan manual proyek upstream untuk mengadopsi teknologi baru secara mandiri.
6. **Diagnosis secara sistematis**: Pisahkan kegagalan lintas lapisan (fisik, tautan, jaringan, transportasi, kernel, aplikasi, konfigurasi, izin) menggunakan bukti, bukan dugaan.
7. **Otomatiskan secara bertanggung jawab**: Rancang Infrastruktur yang idempoten, dapat diuji, dan dikontrol versi sebagai Kode hanya *setelah* memahami mekanisme manual yang diotomatisasi.
8. **Mempertahankan keputusan teknis**: Mengartikulasikan trade-off dalam keamanan, ketersediaan, konsistensi, kinerja, dan kompleksitas operasional.

---

## 3. Inti Filsafat Pendidikan

### 3.1 Pembelajaran Prinsip-Pertama
Setiap subjek dimulai dengan **masalah yang dipecahkannya**, konteks historis mengapa masalah tersebut dibuat, dan mekanisme abstraknya—sebelum memperkenalkan paket perangkat lunak, daemon, atau alat CLI yang konkret.

### 3.2 Mekanisme Penghafalan
Perintah dan file konfigurasi diperlakukan sebagai **antarmuka ke sistem yang mendasarinya**:
- Alat CLI dipelajari sebagai biner dengan tata bahasa sintaksis, opsi, masukan, keluaran, efek samping, kode keluar, dan jalur penemuan halaman manual.
- Format konfigurasi (misalnya, BIND9 `named.conf`, `nftables`, LDIF, Nginx, Postfix `main.cf`, Ansible YAML) diajarkan sebagai **bahasa** dengan tata bahasa formal, cakupan, prioritas, alat validasi, dan semantik waktu proses.

### 3.3 Distribusi & Kesadaran Versi
SEA secara eksplisit membedakan antara:
- Prinsip komputasi dan protokol universal (RFC, POSIX, TCP/IP)
- Perilaku kernel Linux (Netfilter, cgroups, namespace, syscalls)
- Konvensi khusus distribusi (Debian/Ubuntu vs. RHEL/Rocky/AlmaLinux)
- Perbedaan versi perangkat lunak dan default historis

### 3.4 Sadar Tolok Ukur, Bukan Terbatas Tolok Ukur
Tolok ukur eksternal—seperti **LKS 2026 (Administrasi Sistem Jaringan TI, Modul A: Lingkungan Linux)**—berfungsi sebagai tonggak validasi praktis. SEA memetakan persyaratan mereka ke dalam kurikulum yang lebih luas, mengisi prasyarat yang hilang, dan memperluas lebih jauh ke dalam sistem terdistribusi, kemampuan observasi, infrastruktur cloud/hybrid, dan rekayasa keandalan.

---

## 4. Taksonomi Domain Lengkap (Domain A–M)

Untuk mencakup seluruh siklus hidup Rekayasa Sistem modern, SEA memperluas 12 domain dasar menjadi **13 domain terintegrasi**:

| tanda pengenal | Domain | Ringkasan Ruang Lingkup |
| :--- | :--- | :--- |
| **SEBUAH** | **Ilmu Komputer & Sistem Komputer** | Sistem bilangan, logika digital, arsitektur CPU/memori/bus, UEFI/BMC/perangkat keras, teori OS, panggilan sistem, konkurensi, biner C & ELF |
| **B** | **Dasar-Dasar Linux & Internal Kernel** | Kernel vs. ruang pengguna, shell, FD/pipa, VFS/inode, `/proc`/`/sys`/`/dev`, udev, kemampuan, PAM/NSS, boot/GRUB/initramfs, systemd, cgroups, namespace, eBPF |
| **C** | **Administrasi & Operasi Sistem Linux** | Penyediaan, PXE/cloud-init, antarmuka jaringan, sinkronisasi waktu (Chrony/NTP), siklus hidup pengguna/grup, SSH, penyimpanan/LVM/RAID, pengemasan, peningkatan, pengerasan |
| **D** | **Rekayasa Jaringan & Arsitektur Protokol** | OSI/TCP-IP, Ethernet/ARP, IPv4/IPv6/CIDR/VLSM, DHCP/SLAAC, ICMP/TCP/UDP/sockets, perutean statis/kebijakan, OSPF/BGP, VLAN/bridging/bonding, MTU, VPN (WireGuard/OpenVPN/IPsec), pengambilan paket |
| **E** | **Pemrosesan Paket Linux & Rekayasa Firewall** | Kait Netfilter, traversal paket, koneksi, pemfilteran stateful, bahasa `iptables` vs. `nftables`, SNAT/DNAT/masquerade, desain kebijakan, segmentasi multi-jaringan, perlindungan bidang manajemen |
| **Sial** | **Layanan Jaringan Inti & Infrastruktur** | DNS/BIND9, DHCP/DHCPv6, NTP/Chrony, Syslog, Layanan Direktori (LDAP/OpenLDAP, SSSD, Kerberos), Kriptografi & PKI (OpenSSL, X.509, TLS), Mail (SMTP/IMAP, Postfix, Dovecot, Roundcube, SPF/DKIM/DMARC), Web (HTTP/HTTPS, Nginx, HAProxy) |
| **G** | **Otomasi & Infrastruktur sebagai Kode** | Skrip Bash, regex & pemrosesan teks (`sed`/`awk`/`jq`), YAML/JSON/TOML, templating Jinja2, Arsitektur & idempotensi yang memungkinkan, Terraform/OpenTofu, Manajemen Rahasia |
| **H** | **Virtualisasi, Kontainer & Orkestrasi** | Hypervisor tipe 1/2, KVM/QEMU/libvirt, container OCI, namespace/cgroups/capabilities, Docker/Podman, bidang kendali Kubernetes, jaringan, penyimpanan, penjadwalan |
| **Saya** | **Sistem Penyimpanan & Basis Data** | Penyimpanan blok/file/objek, RAID/LVM/ZFS, NFS/SMB/iSCSI, IOPS/throughput/latensi, internal relasional & NoSQL, SQL, ACID/transaksi, pengindeksan, WAL/replikasi, pencadangan & pemulihan |
| **J** | **Rekayasa Keamanan & Arsitektur Identitas** | Triad CIA, pemodelan ancaman, hak istimewa paling rendah, pertahanan mendalam, IAM/OIDC/SAML/SSO, SSH CA, Linux/pengerasan jaringan, manajemen kerentanan/patch, audit, respons insiden |
| **K** | **Kemampuan Observasi, Performa & Keandalan** | Metrik/log/jejak, Prometheus, Grafana, logging terpusat, pembuatan profil `perf`/eBPF, metode USE/RED, SLI/SLO/SLA, perencanaan kapasitas, RCA, HA/failover, DR/BCP (RTO/RPO) |
| **L** | **Sistem Terdistribusi & Infrastruktur Cloud/Hybrid** | Penemuan layanan, konsistensi & CAP, konsensus (Raft/Paxos), replikasi, toleransi kesalahan, penyimpanan/DB terdistribusi, caching, antrian pesan, Anycast, Cloud IaaS & jaringan hybrid |
| **M** | **Kontrol Versi, CI/CD & Operasi Rekayasa** *(Domain Ekspansi)* | Internal Git, percabangan/penandatanganan, pipeline CI/CD, pendaftar artefak, IPAM, Architecture Decision Records (ADRs), dokumentasi topologi, runbook, postmortem yang tidak bersalah |
