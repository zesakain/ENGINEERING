---
i18n:
  source_hash: 5b5108ae7dfe
---

# Arsitektur Kurikulum Utama: Dari Nol Menjadi Insinyur Sistem Mandiri
**Tulang Punggung Epistemik yang Hidup dari Systems Engineering Academy (SEA)**

> *"Siswa yang hanya menghafal perintah adalah tawanan dari tutorial persis yang mereka ikuti. Siswa yang memahami prinsip pertama, kausalitas fisik, dan tata bahasa sistem memiliki kebebasan untuk merekayasa apa pun."*

---

## 1. Ringkasan Eksekutif & Visi Pendidikan

**Systems Engineering Academy (SEA)** adalah sistem pendidikan rekayasa yang terintegrasi secara vertikal, berlandaskan filosofi yang kokoh, dan berstandar teknis tinggi yang dirancang khusus bagi siswa Sekolah Menengah Kejuruan (SMK), teknisi muda, dan calon arsitek sistem infrastruktur.

Kurikulum ini menolak dua kegagalan historis dalam pelatihan teknologi:
1. **Perangkap Abstraksi Akademis**: Menuangkan teori ilmu komputer, tata bahasa kompilator, dan definisi matematika abstrak kepada pemula sebelum mereka sempat menyentuh mesin fisik atau melihat sistem operasi mengalami kegagalan.
2. **Perangkap "Salin-Tempel" Vokasional**: Mengajarkan baris perintah sebagai mantra gaib, menghafalkan potongan konfigurasi tanpa pemahaman demi daftar periksa kompetisi (seperti LKS), dan melahirkan teknisi yang panik seketika saat sebuah alamat IP berubah, nomor port bentrok, atau sebuah daemon menolak untuk menyala.

SEA memadukan ketelitian seorang **Principal Systems Engineer**, kejernihan epistemik seorang **Filsuf Ilmu Pengetahuan**, dan empati hangat seorang **Pendidik Sejati**.

```text
[ Concrete Phenomenon ]  ──▶  Observe reality on the workbench (lights, cables, errors)
         │
[ Epistemic Curiosity ]  ──▶  "Why does the machine behave this way? What existed before it?"
         │
[ Physical / Historical ] ──▶  Transistors, voltage, Bell Labs, ARPANET, RFCs, etymology
         │
[ Mechanistic Discovery ] ──▶  Kernel hooks, memory allocation, protocol state machines
         │
[ Language & Grammar ]   ──▶  CLI tokens, configuration syntax, scope, and validation
         │
[ Deliberate Failure ]   ──▶  Inject faults, observe breakage, diagnose with evidence
         │
[ Synthesis & Mastery ]  ──▶  Multi-node enterprise infrastructure, automation, capstone
```

---

## 2. Sepuluh Pertanyaan Arsitektur Inti Terjawab

### 1. Di manakah pemula mutlak harus memulai?
Pemula mutlak memulai dari **pengamatan inderawi dan realitas fisik**, bukan dari abstraksi:
- **Meja Kerja Fisik**: Apakah komputer itu? Komputer bukanlah awan (*cloud*) abstrak di angkasa; komputer adalah kotak logam berisi keping-keping silikon, jalur tembaga, dan energi listrik.
- **Pengamatan Pertama**: Kita menyalakan mesin. Layar menyala. Apakah berkas itu? Berkas hanyalah laci bita bernama di atas media penyimpanan persisten. Apakah direktori itu? Direktori adalah map pembungkus laci-laci tersebut.
- **Percakapan Pertama**: Kita membuka terminal. Kita menemukan bahwa alih-alih mengklik gambar dengan tetikus, kita dapat berbicara langsung dengan sistem operasi menggunakan bahasa percakapan berbasis teks. Kita menjalankan perintah-perintah baca-saja (`uname -a`, `lscpu`, `free -m`, `lsblk`, `df -h`) untuk mengamati mesin tanpa risiko merusak apa pun.

### 2. Apa yang wajib dipahami siswa sebelum melangkah lebih jauh?
Pemahaman harus melaju melalui rantai prasyarat kognitif yang tidak terputus:
- **Sebelum menjalankan perintah**: Wajib memahami apa itu program (instruksi yang dapat dieksekusi di diska dan dimuat ke RAM) dan bagaimana shell membedah kata benda (perintah) dan kata keterangan (opsi/bendera).
- **Sebelum mengonfigurasi layanan Linux**: Wajib memahami perbedaan antara ruang kernel (Ring 0, otoritas mutlak perangkat keras) dan ruang pengguna (Ring 3, isolasi tak berhak istimewa), hierarki sistem berkas terpadu (`/`), serta izin berkas (`rwx`, UID/GID).
- **Sebelum menulis otomatisasi**: Wajib memahami konfigurasi manual, deskriptor berkas, aliran standar (`stdin`, `stdout`, `stderr`), saluran pipa (*pipeline*), dan kode keluar.
- **Sebelum mengonfigurasi jaringan multi-simpul**: Wajib memahami pemisahan antara identitas tautan fisik (MAC Lapisan 2) dan identitas logis topologis (IP Lapisan 3), topeng subnet biner, dan default gateway.
- **Sebelum mengonfigurasi layanan aman (HTTPS, SMTPS, LDAPS, VPN)**: Wajib memahami landasan kriptografi (sandi simetris vs asimetris, fungsi hash, entropi) serta kepercayaan sertifikat PKI X.509.

### 3. Konsep mana yang bergantung pada konsep lainnya? (Tulang Punggung Epistemik)
Pengetahuan di dalam SEA membentuk sebuah **Graf Berarah Tanpa Siklus yang Ketat (Strict DAG)**:

```mermaid
flowchart TD
    subgraph Foundation["Foundational Spine (Stages 0–4)"]
        S0["Stage 0: Physical Machine & Terminal Literacy"] --> S1["Stage 1: Binary, Hex & Memory Architecture"]
        S1 --> S2["Stage 2: OS Kernel, Shell & Permissions"]
        S2 --> S3["Stage 3: Computational Thinking, Scripts & Regex"]
        S3 --> S4["Stage 4: Networking, Subnets & Sockets"]
    end

    subgraph CoreOS["Core Operating Systems (Domains A, B, C)"]
        S1 --> A1["A1: Computer Architecture & Silicon Logic"]
        A1 --> A2["A2: Operating Systems Theory & Syscalls"]
        S2 --> B1["B1: Linux Shell & Architecture"]
        B1 --> B2["B2: Kernel Interfaces, VFS & Processes"]
        B2 --> B3["B3: Permissions, Capabilities & PAM"]
        B2 --> B4["B4: Boot, systemd, cgroups & Namespaces"]
        B3 & B4 --> C1["C1: Linux Administration & Provisioning"]
        C1 --> C2["C2: Storage, LVM, RAID & Recovery"]
    end

    subgraph NetEng["Network Engineering & Firewalls (Domains D, E)"]
        S4 --> D1["D1: Physical Link, Ethernet & MAC"]
        D1 --> D2["D2: IPv4/IPv6, CIDR & Binary Subnetting"]
        D2 --> D3["D3: TCP/UDP Transport, Sockets & Analysis"]
        B4 & D3 --> D4["D4: Linux Routing & Network Namespaces"]
        D4 --> D5["D5: VLANs, Bridging, Bonding & VPNs"]
        D4 --> E1["E1: Netfilter Architecture & Conntrack"]
        E1 --> E2["E2: nftables & iptables Languages"]
        E2 --> E3["E3: NAT, Port Forwarding & Multi-Zone Firewalls"]
    end

    subgraph TrustAndServices["Trust & Enterprise Services (Domain F)"]
        S1 & S3 --> F3["F3: Cryptography Foundations"]
        F3 --> F4["F4: PKI, X.509 & OpenSSL CA"]
        D3 --> F1["F1: DNS & BIND9"]
        D2 --> F2["F2: DHCP & Time Synchronization"]
        B3 & F4 --> F5["F5: Directory Services & OpenLDAP"]
        F1 & F4 & F5 --> F6["F6: Mail Stack (Postfix + Dovecot + Roundcube)"]
        F1 & F4 & D3 --> F7["F7: Web & Reverse Proxy (Nginx + HAProxy)"]
    end

    subgraph AutomationAndOps["Automation, SRE & Capstone (Domains G, H, I, J, K, L, M)"]
        S3 & C1 --> G1["G1: Bash Scripting & Text Processing"]
        G1 & E3 & F7 --> G2["G2: Ansible & Idempotent Automation"]
        B4 --> H1["H1: KVM, QEMU & Hypervisors (Proxmox)"]
        B4 --> H2["H2: Containers, OCI & Podman"]
        C2 --> I1["I1: Enterprise Storage (ZFS, NFS, iSCSI)"]
        I1 --> I2["I2: Relational Databases & SQL"]
        E3 & F4 --> J1["J1: Security Hardening & Threat Modeling"]
        B4 --> K1["K1: Observability (Prometheus & Grafana)"]
        K1 --> K2["K2: SRE, Performance Tuning & DR"]
        H2 & K2 --> L1["L1: Distributed Systems & Consensus"]
        C1 --> M1["M1: Git Internals & Engineering Operations"]
    end

    subgraph CapstoneIntegration["Capstone & Production Milestone"]
        E3 & F1 & F4 & F5 & F6 & F7 & G2 & D5 --> LKS["LKS 2026 Test Project Milestone (6-VM Architecture)"]
        LKS --> FinalEng["Level 5: Independent Systems Architect"]
    end
```

### 4. Kapan siswa pertama kali bertemu dengan Linux, jaringan, pemrograman, matematika, keamanan, dan administrasi sistem?
- **Linux**:
  - *Sentuhan Pertama (Tahap 0)*: Rasa ingin tahu terminal, mengetik perintah dasar, mendemistifikasi layar hitam.
  - *Model Kerja (Tahap 2)*: Pohon sistem berkas, izin akses (`chmod`, `chown`), proses (`ps`), manajer paket (`apt`).
  - *Kedalaman Rekayasa (Domain B & C)*: Syscall kernel, siklus hidup unit systemd, inode VFS, penyimpanan LVM, keamanan PAM.
- **Jaringan**:
  - *Sentuhan Pertama (Tahap 4)*: Bagaimana data melintasi kabel, MAC vs IP, subnet sebagai lingkungan bertetangga, default gateway sebagai pos perbatasan.
  - *Penguasaan Protokol (Domain D)*: Pembingkaian Ethernet, jabat tangan ARP, aritmetika CIDR, mesin status TCP, 5-tupel soket.
  - *Pemrosesan Paket (Domain E)*: Penelusuran kernel Netfilter, pelacakan koneksi stateful, kumpulan aturan nftables, penyamaran NAT.
- **Pemrograman & Skrip**:
  - *Sentuhan Pertama (Tahap 3)*: Berpikir komputasional, algoritma Python, struktur data, variabel Bash, pengutipan, dan pipa.
  - *Skrip Sistem (Domain G1)*: Skrip Bash tangguh dengan `set -euo pipefail`, ekspresi reguler dengan `grep`/`sed`/`awk`.
  - *Infrastruktur sebagai Kode (Domain G2)*: Manajemen konfigurasi deklaratif, playbook Ansible, idempoten.
- **Matematika**:
  - *Tahap 1*: Pangkat dua biner, heksadesimal basis-16, representasi komplemen dua (*Two's Complement*).
  - *Tahap 3*: Aljabar logika George Boole 1854, teori himpunan untuk wadah data.
  - *Tahap 4 & Domain D2*: Penopengan logika biner `AND` untuk batas jaringan CIDR, perhitungan host usable ($2^{32-N}-2$).
  - *Domain F3*: Aritmetika modular, logaritma diskrit, dan faktorisasi prima dalam kriptografi.
  - *Kaidah Pokok*: Matematika tidak pernah disajikan sebagai rumus pajangan; matematika diturunkan sebagai satu-satunya solusi logis atas batasan fisik rekayasa.
- **Keamanan**:
  - *Tahap 2*: Kepemilikan berkas, bit perizinan, hak akses minimal (*least privilege*).
  - *Domain B3*: Kapabilitas Linux, tumpukan autentikasi PAM, pelingkupan `sudo`.
  - *Domain F3 & F4*: Kriptografi asimetris, Root CA, rantai sertifikat, Subject Alternative Names (SAN).
  - *Domain E & J*: Firewall stateful, isolasi jaringan (segmentasi DMZ vs Internal), pengerasan SSH, pertahanan berlapis.
- **Administrasi Sistem**:
  - *Lab Fondasi (Level 1–4)*: Memeriksa komputer lokal, memanipulasi berkas, mengedit konfigurasi.
  - *Domain C (Level 5–7)*: Memasang VM Linux tanpa GUI, partisi GPT, volume group LVM, larik RAID-1, timer systemd.
  - *Domain F (Level 8–10)*: Penerapan multi-layanan, federasi identitas LDAP, estafet surel, penyeimbang beban HAProxy.

### 5. Bagaimana konsep teoretis bertransformasi menjadi keterampilan praktis?
Melalui **Hukum Pembuktian Empiris**:
Setiap konsep teoretis wajib digandengkan langsung dengan perintah atau perkakas yang menyingkap status fisik atau kernel di balik layar:
1. **Teori**: Memori virtual mengisolasi proses.
   **Bukti**: Periksa `/proc/$$/maps`, lacak alokasi dengan `strace -e trace=mmap`, dan amati galat page fault.
2. **Teori**: Netfilter melacak koneksi secara stateful.
   **Bukti**: Baca `/proc/net/nf_conntrack`, periksa sesi NAT yang aktif, dan saksikan perubahan status dari `NEW` menjadi `ESTABLISHED`.
3. **Teori**: ARP menjembatani IP Lapisan 3 ke MAC Lapisan 2.
   **Bukti**: Jalankan `ip neigh show`, bersihkan cache dengan `ip neigh flush all`, picu `ping`, dan tangkap bingkai siaran ARP pada `tcpdump -e`.
4. **Teori**: DNS adalah pohon terdistribusi hierarkis.
   **Bukti**: Jalankan `dig +trace example.com` dan saksikan resolver melompat dari Root (`.`) ke TLD (`.com`) hingga ke server Otoritatif.

### 6. Bagaimana keterampilan individu berpadu menjadi kemampuan rekayasa yang utuh?
Melalui **Prinsip Sintesis Berlapis**:
Keterampilan dipelajari secara mandiri, lalu segera diintegrasikan ke dalam sistem multi-komponen:
- *Keterampilan A*: Menulis berkas konfigurasi Nginx dengan blok server.
- *Keterampilan B*: Membuat Root CA mandiri dan menerbitkan sertifikat SAN dengan OpenSSL.
- *Keterampilan C*: Mengonfigurasi frontend dan backend HAProxy.
- *Sintesis Rekayasa*: Memadukan ketiganya menjadi kluster web HTTPS perusahaan di mana HAProxy melakukan terminasi TLS menggunakan sertifikat CA yang terverifikasi, menyisipkan tajuk `via-proxy`, dan menyeimbangkan beban lalu lintas ke dua server backend Nginx yang mendengarkan pada port 8080.

### 7. Bagaimana laboratorium meningkat kesulitannya secara bertahap?
Laboratorium ditata dalam **Tiga Tingkatan Progresif (Level 1 hingga 10)**:
- **Tingkat 1: Literasi Host & Komputer Kerja (Level 1–4)**:
  - *Level 1*: Pengamat Komputer Kerja (Baca-saja `/proc`, `lscpu`, `lsblk`, `free`). Tanpa risiko.
  - *Level 2*: Arena Sistem Berkas (Membuat, menyalin, memindahkan, mencari berkas di `/tmp`).
  - *Level 3*: Kotak Pasir Izin Akses & Identitas (Pengguna, grup, `chmod`, `chown`, deskriptor berkas).
  - *Level 4*: Otomatisasi Bash & Aliran Teks (Pipa, `grep`, `sort`, `uniq`, menulis skrip sederhana).
- **Tingkat 2: VM Tunggal & Layanan Jaringan (Level 5–7)**:
  - *Level 5*: VM Linux Headless Pertama (Memasang Debian di KVM/Proxmox, partisi diska, antarmuka jaringan).
  - *Level 6*: Administrasi Jarak Jauh & SSH (Autentikasi berbasis kunci, `sshd_config`, menonaktifkan kata sandi).
  - *Level 7*: Daemon Produksi Pertama (Menerapkan Nginx, membuat modifikasi unit systemd, memeriksa log).
- **Tingkat 3: Infrastruktur Multi-Simpul & Integrasi Perusahaan (Level 8–10)**:
  - *Level 8*: Jaringan Terute Dua Simpul (Perute virtual, rute statis, penerusan paket, uji keterjangkauan).
  - *Level 9*: Arsitektur Tiga Tingkat (Klien $\leftrightarrow$ Firewall/Router $\leftrightarrow$ Web/Basis Data).
  - *Level 10*: Tumpukan Perusahaan Lengkap (Topologi 6 VM LKS lengkap: Firewall, DNS, CA, LDAP, Mail, Kluster Web, VPN, Ansible).

### 8. Bagaimana proyek membuktikan pemahaman yang sejati?
Proyek memberikan **skenario bisnis dengan batasan fungsional dan non-fungsional**, bukan panduan langkah-demi-langkah yang disalin mentah:
- Siswa diberikan kebutuhan operasional (misalnya: "Bangun layanan surel yang tangguh untuk `nusantara.id` yang terotentikasi ke direktori LDAP, di mana pengguna dapat mengirim surel melalui transmisi TLS terotentikasi dan membaca surel via webmail tanpa peringatan sertifikat").
- Siswa harus merancang topologi, menerapkan konfigurasi, mendokumentasikan penalaran teknis mereka, memverifikasi layanan dengan alat tingkat protokol (`swaks`, `openssl s_client`, `ldapsearch`), dan mempertahankan infrastruktur mereka dari **suntikan kegagalan yang disengaja**.

### 9. Bagaimana jalur LKS selaras ke dalam perjalanan rekayasa yang lebih besar?
**LKS IT Network Systems Administration (Modul A - Lingkungan Linux)** bukanlah ujian terisolasi atau kurikulum hafalan singkat. Ini adalah **Tonggak Integrasi Produksi Level 3–4** dari Systems Engineering Academy:
- Keenam VM (`fw`, `int-mail`, `web-lb`, `web-01`, `web-02`, `client`) dan empat jembatan jaringan (`MGMT`, `WAN`, `INT`, `DMZ`) mewakili sintesis sempurna dari Domain B, C, D, E, F, dan G.
- Penghafal kilat menelan baris konfigurasi tanpa tahu alasannya, lalu lumpuh saat terjadi galat yang tak terduga.
- Pembelajar SEA memahami dokumen RFC yang mendasarinya, hook netfilter kernel, kelas objek DIT LDAP, dan matematika jabat tangan TLS. Mereka menyelesaikan tonggak LKS dengan tenang, anggun, dan penuh penguasaan mendalam, lalu melangkah lebih jauh menuju Domain H sampai M (Kubernetes, sistem terdistribusi, observabilitas Prometheus, dan SRE).

### 10. Apa yang sanggup dilakukan siswa secara mandiri pada setiap tahap utama?
- **Lulusan Tahap 0–2 (Operator Magang)**: Sanggup masuk ke mesin Linux mana pun yang belum dikenal, menelusuri sistem berkasnya, memeriksa sumber daya perangkat keras, mengelola pengguna dan izin, membaca log terstruktur, serta mengendalikan layanan latar belakang.
- **Lulusan Tahap 3–4 (Administrator Sistem Junior)**: Sanggup menulis skrip Bash defensif, membedah teks rumit dengan ekspresi reguler, menghitung subnet IP dalam biner, mengonfigurasi antarmuka jaringan, serta mendiagnosis masalah konektivitas jaringan menggunakan `ip`, `ss`, `ping`, dan `dig`.
- **Lulusan Tahap 5–7 (Administrator Infrastruktur / Finalis LKS)**: Sanggup membangun lingkungan perusahaan multi-subnet dari perangkat keras virtual kosong: menulis berkas zona BIND9, menata pohon direktori OpenLDAP, menerbitkan sertifikat PKI X.509, menjalankan server surel Postfix/Dovecot, menerapkan penyeimbang beban HAProxy, mengonfigurasi firewall nftables stateful dengan NAT, serta menyiapkan terowongan OpenVPN.
- **Lulusan Tahap 8–9 (Insinyur & Arsitek Sistem Mandiri)**: Sanggup mengotomatisasi seluruh infrastruktur multi-simpul secara idempoten menggunakan playbook Ansible, menjalankan beban kerja dalam kontainer, memantau sistem produksi dengan Prometheus dan Grafana, mendiagnosis hambatan kernel/jaringan, mengeksekusi prosedur pemulihan bencana, serta mempertahankan keputusan kompromi arsitektur di hadapan dewan peninjau.

---

## 3. Patologi Struktural dalam Kurikulum Lawas (Yang Sedang Kita Lenyapkan)

Audit mendalam kami mengidentifikasi empat patologi kritis yang wajib dimusnahkan di seluruh akademi:

| Patologi Lawas | Mengapa Ini Merugikan Siswa Vokasi | Pengganti Rekayasa yang Hidup |
| :--- | :--- | :--- |
| **Banjir Glosarium Dini** | Membuka pelajaran dengan tabel 15 baris singkatan asing (`ISA`, `ALU`, `MMU`, `TLB`, `NUMA`, `APIC`) memaksa hafalan mati sebelum siswa mengerti masalah apa yang dipecahkan perangkat keras. | **Masalah Lebih Dulu**: Mulai dengan dilema fisik nyata (misalnya tabung vakum yang meledak, jurang kecepatan CPU vs DRAM), lalu perkenalkan komponen sebagai solusi fisik. |
| **Wadah Berlabel Kaku** | Membungkus setiap paragraf dalam spanduk buatan (`Concept`, `Mental Model`, `Mechanism`, `Engineering Trade-off`) membuat tulisan berbunyi seperti buku panduan kepatuhan perusahaan. | **Narasi Hidup**: Prosa mengalir yang hidup dan serius secara teknis di mana penjelasan memancarkan kepentingannya sendiri tanpa kotak peringatan dekoratif. |
| **Daftar Perintah Terputus** | Menyajikan baris perintah sebagai tabel bendera sintaksis (misalnya opsi `grep`, subperintah `ip`) yang terlepas dari insiden operasional nyata. | **Bahasa yang Hidup**: Ajarkan perintah di dalam konteks insiden operasional sebenarnya (misalnya menginvestigasi serangan brute-force SSH di `/var/log/auth.log`), membedah setiap token, argumen, dan pipa. |
| **Silo Layanan Terisolasi** | Mengajarkan BIND9 sendirian, lalu LDAP sendirian, lalu Postfix sendirian, tanpa memperlihatkan bagaimana mereka saling mengikat di dalam memori dan paket jaringan. | **Integrasi Sistemik**: Memperlihatkan bagaimana Postfix menanyai LDAP via `ldap-users.cf`, bagaimana Dovecot memvalidasi grup via `memberOf`, dan bagaimana catatan MX DNS mengarahkan pesan menembus firewall. |

---

## 4. Inventaris Utama Seluruh Aset Akademi

Systems Engineering Academy mencakup **115 berkas instruksional aktif** di 7 direktori yang saling terhubung:

1. **Fondasi (`foundation/`, 11 berkas)**: Tahap 0 sampai 4, Jembatan Tahap 5–9, Glosarium Progresif, Lab Progresif 1–10, Penilaian Diagnostik.
2. **Domain Inti (`subjects/`, 39 berkas melintasi Domain A–M)**:
   - *Domain A*: Ilmu Komputer & Perangkat Keras (`a1`, `a2`, `a3`)
   - *Domain B*: Dasar-dasar Linux & Kernel (`b1`, `b2`, `b3`, `b4`)
   - *Domain C*: Administrasi & Operasi Linux (`c1`, `c2`)
   - *Domain D*: Rekayasa Jaringan (`d1`, `d2`, `d3`, `d4`, `d5`)
   - *Domain E*: Pemrosesan Paket & Firewall (`e1`, `e2`, `e3`)
   - *Domain F*: Layanan Infrastruktur Inti (`f1`, `f2`, `f3`, `f4`, `f5`, `f6`, `f7`)
   - *Domain G*: Otomatisasi & IaC (`g1`, `g2`, `g3`)
   - *Domain H*: Virtualisasi & Kontainer (`h1`, `h2`, `h3`)
   - *Domain I*: Penyimpanan & Basis Data (`i1`, `i2`)
   - *Domain J*: Rekayasa Keamanan (`j1`, `j2`)
   - *Domain K*: Observabilitas & SRE (`k1`, `k2`)
   - *Domain L*: Sistem Terdistribusi & Cloud (`l1`, `l2`)
   - *Domain M*: Operasi Rekayasa (`m1`)
3. **Laboratorium (`laboratories/`, 13 berkas)**: Panduan penyiapan, Lab 01–11, Katalog Injeksi Kerusakan.
4. **Proyek (`projects/`, 9 berkas)**: Proyek 01 sampai 08, Capstone Rekayasa Mandiri.
5. **Asesmen (`assessments/`, 4 berkas)**: Level 1–2, Level 3, Level 4, Level 5.
6. **Jalur LKS 2026 (`lks-2026/`, 24 berkas)**: Tonggak M00 sampai M17, Penyiapan Lab Proxmox, Ketertelusuran Kebutuhan, Indeks Pemecahan Masalah, Penilaian Akhir.
7. **Arsitektur Kurikulum (`curriculum/`, 10 berkas)**: Visi, Graf Dependensi, Peta Jalan, Matriks Kompetensi, Metodologi Belajar, Peta Kurikulum Utama, Alur Kerja Terjemahan.
8. **Cermin Kesetaraan Bahasa (`i18n/id/`)**: Refleksi lengkap bahasa Indonesia untuk seluruh 115 halaman.

---

## 5. Cetak Biru Transformasi Rekayasa yang Hidup

Untuk menulis ulang seluruh kurikulum akademi secara sistematis tanpa terjebak kelelahan administratif, kita mengeksekusi pembaruan melintasi **Lima Gelombang Tematik yang Terpadu**:

### Gelombang 1: Inti Sistem Komputer (Domain A, B, C)
* **Sasaran**: Mentransformasi mesin komputer itu sendiri mulai dari gerbang silikon hingga administrasi ruang pengguna.
* **Mata Pelajaran**: `a1-computer-architecture`, `a2-operating-systems`, `a3-c-and-elf`, `b1-linux-architecture`, `b2-kernel-interfaces`, `b3-permissions-identity`, `b4-boot-systemd`, `c1-provisioning-networking`, `c2-storage-backup`.
* **Fokus**: Tabung vakum $\to$ transistor, leher botol Von Neumann, penegakan isolasi Ring 0 vs 3 di tingkat silikon, metafora cangkang pelindung Louis Pouzin, alokasi inode VFS, hierarki cgroup systemd, extent LVM, paritas RAID-1.

### Gelombang 2: Kawat & Benteng Pertahanan (Domain D & E)
* **Sasaran**: Mentransformasi pergerakan paket data, topologi jaringan, perutean, dan pemfilteran stateful.
* **Mata Pelajaran**: `d1-physical-link-ethernet`, `d2-ip-addressing-subnetting`, `d3-transport-sockets`, `d4-routing-namespaces`, `d5-vlans-vpns`, `e1-netfilter-conntrack`, `e2-nftables-iptables`, `e3-nat-segmentation`.
* **Fokus**: Eter pembawa cahaya Robert Metcalfe, hierarki IP Vint Cerf, penurunan matematis subnet biner, 5-tupel soket BSD, hook Netfilter kernel, tabel status conntrack, mesin virtual bytecode nftables, segmentasi DMZ.

### Gelombang 3: Tulang Punggung Kepercayaan & Layanan Perusahaan (Domain F)
* **Sasaran**: Mentransformasi layanan identitas inti, resolusi nama, enkripsi, surel, dan web.
* **Mata Pelajaran**: `f1-dns-bind9`, `f2-dhcp-time-sync`, `f3-cryptography-foundations`, `f4-pki-x509-tls`, `f5-ldap-openldap`, `f6-mail-infrastructure`, `f7-web-nginx-haproxy`.
* **Fokus**: Runtuhnya berkas HOSTS.TXT Paul Mockapetris, pintu jebakan satu arah Diffie-Hellman, ekstensi sertifikat ASN.1 X.509, rancangan pohon DIT OpenLDAP, perutean direktori surat virtual Postfix, event loop round-robin HAProxy.

### Gelombang 4: Otomatisasi, Platform & Keandalan (Domain G, H, I, J, K, L, M)
* **Sasaran**: Mentransformasi infrastruktur manual menjadi kode deklaratif, platform teramati, dan sistem yang andal.
* **Mata Pelajaran**: `g1-bash-text-processing`, `g2-ansible-config-mgmt`, `g3-iac-terraform`, `h1-virtualization-kvm`, `h2-containers-docker-podman`, `h3-kubernetes`, `i1-enterprise-storage`, `i2-database-systems`, `j1-security-hardening`, `j2-auditing-incident-response`, `k1-observability`, `k2-performance-sre`, `l1-distributed-consensus`, `l2-cloud-hybrid`, `m1-git-cicd`.
* **Fokus**: Pembuktian matematis sifat idempoten, trap-and-emulate KVM, namespace/cgroup OCI, log WAL transaksi ACID, arsitektur penarik Prometheus, pemilihan pemimpin Raft, pohon DAG Git.

### Gelombang 5: Arena Tempa: Lab, Proyek, Asesmen & Tonggak LKS
* **Sasaran**: Mentransformasi tantangan praktis, instruksi bertahap, dan skenario injeksi kerusakan menjadi investigasi meja kerja yang hidup.
* **Berkas**: `laboratories/experiments/*`, `projects/*`, `assessments/*`, `lks-2026/milestones/*`.
* **Fokus**: Menggantikan penyalinan perintah buta dengan Siklus Rekayasa 9-Tahap (Pahami $\to$ Periksa $\to$ Terapkan $\to$ Amati $\to$ Verifikasi $\to$ Rusak $\to$ Pecahkan Masalah $\to$ Jelaskan $\to$ Nilai).

---

## 6. Standar Kesetaraan Bahasa & Epistemik

Setiap mata pelajaran yang ditulis ulang di bawah arsitektur kurikulum utama ini wajib memenuhi tiga kriteria yang tidak dapat ditawar:
1. **Gaya Penulisan Polimatik Vertikal**: Serius secara intelektual, berakar pada sejarah, bernada percakapan, penuh rasa ingin tahu, dan sangat presisi secara teknis. Tanpa nada menggurui, tanpa basa-basi korporat.
2. **Penurunan Prinsip Pertama**: Jangan pernah memperkenalkan sebuah istilah atau teknologi tanpa terlebih dahulu menyajikan krisis fisik atau masalah arsitektur yang melahirkannya.
3. **Kesetaraan Penuh Dwibahasa (100% Parity)**: Edisi bahasa Indonesia (`i18n/id/`) dan edisi bahasa Inggris wajib mengajarkan mekanisme yang sama persis dengan ambisi intelektual dan kualitas sastra yang setara, menjaga seluruh token teknis, blok kode, dan tata bahasa konfigurasi tetap identik.
