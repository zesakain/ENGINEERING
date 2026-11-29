---
i18n:
  source: curriculum/roadmap.md
  source_hash: 4f12a1392940
  status: translated
---

# Peta Jalan Pembelajaran Kurikulum

Peta jalan ini menerjemahkan **Grafik Ketergantungan Pengetahuan** menjadi rangkaian rekayasa progresif yang didorong oleh pencapaian dari **Pemula Absolut (Pra-Foundation & Tahap 0)** hingga **Insinyur Sistem Independen (Tahap 5–9 & Tantangan Akhir LKS 2026)**. Pembelajar maju dengan mendemonstrasikan kompetensi—bukan dengan menonton jam atau membaca halaman.

> [!TIPS]
> **Baru mengenal komputasi atau Linux?** Mulailah dengan [Orientasi Zero to Engineer](../foundation/index.md) dan ikuti [Penilaian Entri Diagnostik](../foundation/diagnostic-entry-assessment.md) untuk menemukan tahap awal yang tepat. Biarkan [Glosarium Teknis Progresif](../foundation/progressive-glossary.md) dan [Progressive Labs (Level 1–10)](../foundation/progressive-labs-levels-1-to-10.md) tetap terbuka sebagai pendamping di seluruh Tahap 0–4.

---

## Ikhtisar Perkembangan End-to-End (Tahap 0–9)

```mermaid
flowchart LR
    PF["Pre-Foundation\nOrientation & Diagnostic"] --> S0["Stage 0\nDigital Literacy"]
    S0 --> S1["Stage 1\nComputing Foundations"]
    S1 --> S2["Stage 2\nOS & Linux Entry"]
    S2 --> S3["Stage 3\nComputational Thinking\n& Programming"]
    S3 --> S4["Stage 4\nNetworking Foundations"]
    S4 --> B["Bridge\nStages 5–9 Mastery"]
    B --> S5["Stage 5\nDomains A, B, C, M1"]
    S5 --> S6["Stage 6\nDomains D, E, F3–F4"]
    S6 --> S7["Stage 7\nDomain F Services"]
    S7 --> S8["Stage 8\nDomains G, H1–H2, I, J, K"]
    S8 --> S9["Stage 9\nDomains H3, L & Final LKS 2026 Challenge"]
```


---

## Fase I: Pra-Fondasi & Jalur Pemula (Tahap 0–4)

### Pra-Yayasan: Pola Pikir Orientasi, Diagnostik & Penemuan
- **Sasaran**: Tetapkan dari mana Anda memulai dan bangun pola pikir penemuan teknik—membaca halaman manual, `--help`, `apropos`, `/usr/share/doc/`, dan dokumentasi resmi alih-alih menghafal perintah.
- **Sumber Daya**: [Orientasi Nol hingga Insinyur](../foundation/index.md), [Penilaian Masuk Diagnostik](../foundation/diagnostic-entry-assessment.md), [Glosarium Teknis Progresif](../foundation/progressive-glossary.md), [Metodologi Pembelajaran](learning-methodology.md).

### Tahap 0: Literasi Digital & Komputer
- **Sasaran**: Mengungkapkan apa itu komputer, cara kerja file, direktori, dan aplikasi, dan melakukan transisi dengan nyaman dari antarmuka grafis (GUI) ke membuka dan menavigasi terminal.
- **Modul**: [Tahap 0: Literasi Digital & Komputer](../foundation/stage-00-digital-computer-literacy.md)
- **Pencapaian**: Periksa perangkat keras/OS mesin Anda saat ini dengan aman, navigasikan direktori, buat/edit file teks biasa, dan gunakan perintah bantuan terminal dasar tanpa rasa takut.

### Tahap 1: Landasan Komputasi
- **Sasaran**: Memahami cara komputer merepresentasikan semua data dalam biner dan heksadesimal, cara gerbang logika dan CPU/RAM/penyimpanan berinteraksi, dan cara mengeksekusi instruksi.
- **Modul**: [Tahap 1: Fondasi Komputasi](../foundation/stage-01-computing-foundations.md)
- **Dimasukkan Ke**: `A1`, `A2`, `A3`, `D1`, `D2` (Binary/Hex), `F3` (Dasar Kriptografi).
- **Tonggak Pencapaian**: Konversi antara desimal, biner, dan heksadesimal; jelaskan siklus ambil-dekode-eksekusi dan RAM vs. penyimpanan persisten; menelusuri logika boolean sederhana.

### Tahap 2: Entri OS & Linux
- **Sasaran**: Memahami fungsi kernel sistem operasi, menguasai navigasi shell Linux sehari-hari, izin file, proses, tampilan teks, dan instalasi paket.
- **Modul**: [Tahap 2: Entri OS & Linux](../foundation/stage-02-os-and-linux-entry.md)
- **Dimasukkan Ke**: `A2`, `B1`, `B2`, `C1`, `E2`, `F5`, `G1`.
- **Pencapaian**: Menavigasi sistem file Linux dengan percaya diri melalui CLI, mengelola pengguna/izin (`chmod`/`chown`), memeriksa proses yang berjalan (`ps`), dan menginstal/memperbarui paket.

### Tahap 3: Pemikiran & Pemrograman Komputasi
- **Sasaran**: Mengembangkan pemecahan masalah algoritmik, aliran kontrol (loop, kondisional, fungsi), struktur data dasar, dan intuisi kontrol versi sehingga skrip dan konfigurasi masuk akal.
- **Modul**: [Tahap 3: Pemikiran & Pemrograman Komputasi](../foundation/stage-03-computational-thinking-and-programming.md)
- **Dimasukkan Ke**: `A3`, `F3`, `G1`, `G2`, `M1`.
- **Pencapaian**: Bagi tugas operasional multi-langkah menjadi diagram alur/kodesemu, tulis dan debug skrip bersih dengan variabel, kondisional, loop, dan fungsi, dan lacak perubahan dengan Git.

### Tahap 4: Landasan Jaringan
- **Sasaran**: Membangun model mental yang jelas tentang bagaimana dua komputer menemukan dan berbicara satu sama lain—paket, alamat MAC vs. IP, subnet, port, DNS, DHCP, dan intuisi HTTP/TLS.
- **Modul**: [Tahap 4: Landasan Jaringan](../foundation/stage-04-networking-foundations.md)
- **Dimasukkan Ke**: `C1`, `D1`, `D2`, `E1`, `F1`, `F7`.
- **Pencapaian**: Jelaskan apa yang terjadi langkah demi langkah saat Anda membuka URL di browser, dan mendiagnosis konektivitas dasar menggunakan `ip`, `ping`, `dig`/`nslookup`, dan `curl`.

---

## Fase II: Penguasaan Rekayasa Sistem (Tahap 5–9 / Domain A–M)

> [!CATATAN]
> Sebelum mempelajari Domain A–M, baca [Tahap 5–9: Jembatan & Penguasaan Teknik](../foundation/stage-05-to-09-bridge-and-mastery.md), yang memperkenalkan **Konfigurasi-sebagai-Konsep** (sintaks, tata bahasa, cakupan, validasi, dan pemuatan ulang semantik) yang digunakan di `E2`, `F1`, `F5`, `F6`, `F7`, dan `G2`.

### Tahap 5: Sistem Komputer, Internal & Administrasi Linux (Domain A, B, C, M1, I1)
- **Sasaran**: Memahami cara perangkat keras, kernel OS, dan ruang pengguna Linux menjalankan program, mengelola memori/file, menerapkan izin, dan menyediakan host Linux yang andal dari keadaan tidak dikonfigurasi.
- **Subjek**: `A1`, `A2`, `A3` (paralel dengan `B1`), `B1`, `B2`, `B3`, `B4`, `C1`, `C2`, `I1` (lokal/LVM/RAID), `M1` (internal & dokumentasi Git).
- **Pencapaian**: Boot VM Linux minimal, lacak proses dari `execve` hingga keluar menggunakan `strace`, periksa dependensi unit `/proc` dan `systemd`, jelaskan kemampuan PAM/NSS/, dan sediakan server Linux tanpa kepala dengan layanan GPT, LVM2, `systemd`, `chrony`, SSH yang diperkeras, dan pencadangan/pemulihan terverifikasi.

### Tahap 6: Rekayasa Jaringan, Pemrosesan Paket & Kriptografi (Domain D, E, F3–F4)
- **Sasaran**: Melacak setiap paket dari buffer cincin NIC melalui L2/L3, tabel perutean, kait Netfilter, koneksi, dan NAT, sambil menguasai kriptografi terapan dan kepercayaan PKI.
- **Subjek**: `D1`, `D2`, `D3`, `D4`, `D5` (VLAN/jembatan/VPN), `E1`, `E2`, `E3`.
- **Trek Paralel**: `F3` (Kriptografi) → `F4` (PKI & TLS).
- **Pencapaian**: Membangun router/firewall Linux multi-subnet menggunakan `nftables` dengan SNAT/DNAT, trunking VLAN, terowongan WireGuard/OpenVPN, OpenSSL CA internal, dan pengambilan paket terverifikasi (`tcpdump`).

### Tahap 7: Jaringan Inti & Layanan Infrastruktur (Domain F)
- **Sasaran**: Menerapkan, mengintegrasikan, dan memecahkan masalah layanan infrastruktur dasar menggunakan bahasa konfigurasi formal dan kepercayaan PKI.
- **Subjek**: `F1` (DNS/BIND9), `F2` (DHCP/NTP), `F5` (LDAP/OpenLDAP/SSSD), `F6` (Mail: Postfix/Dovecot/Roundcube), `F7` (Web: Nginx/HAProxy).
- **Pencapaian (Layanan Inti LKS 2026 Siap)**: Rancang dan terapkan infrastruktur perusahaan terintegrasi (Firewall + DNS + PKI + LDAP + Mail + Web/HAProxy + VPN) dari nol, dan diagnosis kesalahan lintas lapisan yang disuntikkan.

### Tahap 8: Otomatisasi, Virtualisasi, Basis Data, Keamanan & Keandalan (Domain G, H1–H2, I2, J, K)
- **Sasaran**: Transisi dari rekayasa manual ke otomatisasi idempoten yang dapat direproduksi, platform tervirtualisasi/didukung basis data, dan operasi produksi yang lebih kuat dan dapat diamati.
- **Subjek**: `G1` (Bash/pemrosesan teks), `G2` (Ansible), `G3` (Terraform/CI-CD/Secrets), `H1` (KVM/QEMU/libvirt), `H2` (Container), `I2` (Database & replikasi), `J1`, `J2`, `K1` (Prometheus/Grafana/logging), `K2` (profiling, SLO, HA/DR).
- **Pencapaian**: Mereproduksi infrastruktur multi-node Tahap 7 dengan rapi menggunakan peran idempoten yang mungkin dan topologi KVM/libvirt, didukung oleh database yang direplikasi, kemampuan pengamatan tumpukan penuh, peringatan tentang laju pembakaran SLO, dan latihan Pemulihan Bencana yang teruji.

### Tahap 9: Sistem Terdistribusi, Arsitektur Cloud/Hybrid & Tantangan Final LKS 2026 (Domain H3, L & Capstone)
- **Sasaran**: Merancang sistem cloud hybrid dan terdistribusi berskala besar, toleran terhadap kesalahan, dan membuktikan penguasaan teknik independen menyeluruh dalam Tantangan Final LKS 2026.
- **Subjek**: `H3` (Kubernetes), `L1` (Sistem & Konsensus Terdistribusi), `L2` (Cloud/Hybrid & Anycast).
- **Capstone & Tolok Ukur**: [Jalur Pembelajaran LKS 2026](../lks-2026/index.md) & [Capstone: Independent Engineering (LKS 2026)](../projects/capstone-independent-engineering.md).
- **Tonggak Pencapaian**: Merancang dan mempertahankan desain infrastruktur multi-wilayah/hibrida dengan konsistensi yang jelas, domain kegagalan, dan trade-off biaya/keamanan, dan menyelesaikan tantangan build-and-fault-injection LKS 2026 penuh waktu secara mandiri.
