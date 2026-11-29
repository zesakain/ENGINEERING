---
i18n:
  source_hash: 585757bb5486
---

# Kurikulum Rekayasa yang Bernyawa: Buku Besar Transformasi Pembelajaran

> **Manifesto**: Systems Engineering Academy mengajarkan penemuan, bukan sekadar deklarasi. Kami menolak daftar istilah instan, abstraksi prematur, bahasa korporat yang kaku, dan jargon teknis tanpa konteks. Setiap konsep harus lahir dari masalah rekayasa nyata; setiap perkakas dipahami melalui silsilah historisnya; setiap perintah diajarkan sebagai bahasa semantik yang hidup; dan setiap mekanisme diamati langsung di dalam mesin.

---

## 1. 12 Gerbang Kualitas Pedagogis

Setiap mata pelajaran di seluruh 13 domain (A–M), 11 tahap Fondasi, 13 Laboratorium, 9 Proyek, dan 18 Milestone LKS dievaluasi berdasarkan kriteria yang tidak dapat ditawar sebelum disertifikasi sebagai **Soulful Engineering**:

1. **Masalah Sebelum Teknologi**: Apakah pelajaran menetapkan krisis fisik atau arsitektur konkret sebelum menyebutkan nama solusinya?
2. **Genealogi Teknologis**: Apakah pendahulu historis diidentifikasi, termasuk apa yang rusak atau gagal diskalakan pada generasi sebelumnya?
3. **Pijakan Etimologis**: Apakah nama, metafora, dan akronim diselidiki melalui akar linguistik dan niat asli perancangnya?
4. **Tanpa Tumpukan Kosakata Prematur**: Apakah tabel glosarium dan daftar definisi di awal bab dihilangkan dan ditunda hingga penemuan konseptual selesai?
5. **Kedalaman Mekanistik**: Apakah pelajaran mengungkap apa yang sebenarnya dilakukan oleh CPU, kernel, MMU, network stack, atau parser, tanpa istilah samar?
6. **Penempatan Arsitektural**: Apakah pembaca memahami apa yang berada di atas, di bawah, dan di samping komponen, serta apa yang sengaja *tidak* dilakukannya?
7. **Baris Perintah sebagai Bahasa**: Apakah perintah dibedah token demi token (nama executable, flag, operan, kutipan, ekspansi, interpretasi shell vs. biner)?
8. **Konfigurasi sebagai Tata Bahasa**: Apakah file konfigurasi diajarkan sebagai tata bahasa domain (parser, siklus hidup, cakupan, pewarisan, validasi, mode kegagalan)?
9. **Observabilitas dan Bukti**: Apakah pelajaran menunjukkan cara membuktikan kenyataan menggunakan inspeksi waktu proses (`/proc`, `strace`, `bpftrace`, `tcpdump`, `dig`, log) daripada asumsi?
10. **Rekayasa Kegagalan Realistis**: Apakah mode kegagalan multifaktor dieksplorasi secara realistis, termasuk deduksi diagnostik dan pemulihan?
11. **Latihan Penalaran Mandiri**: Apakah asesmen menuntut penerapan prinsip pertama pada teka-teki rekayasa baru daripada sekadar mengingat hafalan?
12. **Paritas Narasi Bilingual**: Apakah teks bahasa Inggris dan bahasa Indonesia ditulis dengan ambisi intelektual, suara alami, dan ketelitian teknis yang setara?

---

## 2. Gerbang Penerimaan Editorial & Siklus Hidup Status

Tidak ada mata pelajaran yang dinyatakan selesai hanya karena berkasnya diedit, jumlah katanya ditambah, atau kompilasi build statisnya berhasil. Setiap mata pelajaran wajib melewati tujuh gerbang editorial substantif:

1. **Gerbang A: Kualitas Narasi**: Keingintahuan pembuka yang jelas, perkembangan ide yang mengalir alami, konteks mendahului terminologi, tanpa tabel inventaris istilah di pembuka.
2. **Gerbang B: Kualitas Genealogi & Etimologi**: Asal-usul linguistik, krisis pendahulu, evolusi desain, rujukan dokumen sejarah tepercaya, tanpa fabrikasi sejarah.
3. **Gerbang C: Kualitas Prosa**: Prosa yang hidup, alami, hangat, dan serius secara teknis; tanpa jargon korporat, templat pembuka AI generik, atau tumpukan poin-poin definisi.
4. **Gerbang D: Kelengkapan Konseptual**: Apa itu, apa fungsinya, mengapa ada, bagaimana cara kerjanya, berinteraksi dengan apa, batasan arsitektur (*negative space*), dan mode kegagalan.
5. **Gerbang E: Uji Pengalaman Pembaca**: Apakah seorang pemula memahami bagaimana teknologi lahir dan mengapa komponen-komponennya mutlak diperlukan, atau sekadar mengenali nama teknis?
6. **Gerbang F: Peninjauan Komparatif**: Rekaman kontrol kualitas internal yang membandingkan pembuka lama vs baru, evolusi struktur, dan kelemahan yang tersisa.
7. **Gerbang G: Status Penerimaan**:
   - `Not reviewed`: Kondisi awal warisan, menunggu audit mendalam.
   - `Audited`: Dianalisis untuk pembuka berbasis glosarium dan kesenjangan narasi.
   - `Rewritten`: Ditulis ulang dengan narasi penemuan, genealogi, dan pembedahan token perintah.
   - `Technical review passed`: Terverifikasi batasan fisik, ketepatan mekanistik, dan kebenaran matematika.
   - `Pedagogical review passed`: Bersertifikasi lolos Gerbang A sampai E.
   - `Indonesian-English parity passed`: Terverifikasi 100% kesetaraan dwibahasa via `tools/i18n.py audit --check` tanpa divergensi.
   - `Published`: Divalidasi visual, dikompilasi, dan dideploy.

---

## 3. Inventaris Transformasi & Buku Besar Kemajuan Editorial

| Kode | Domain / Mata Pelajaran | Tahap / Berkas | Status Editorial | Fokus Utama Genealogi & Etimologi |
| :--- | :--- | :--- | :--- | :--- |
| **F0** | Fondasi: Tahap 0 | `foundation/stage-00-digital-computer-literacy.md` | `Indonesian-English parity passed` | *digitus*, profesi manusia komputer, Babbage 1821, *filum* (berkas), Tukey 1958 software, *terminus* |
| **F1** | Fondasi: Tahap 1 | `foundation/stage-01-computing-foundations.md` | `Indonesian-English parity passed` | Tukey 1946 *bit*, Buchholz 1956 *byte*, *cacher* (cache), Baron Munchausen 1785 (boot) |
| **F2** | Fondasi: Tahap 2 | `foundation/stage-02-os-and-linux-entry.md` | `Indonesian-English parity passed` | *cyrnel* (kernel), Pouzin *shell* (cangkang pelindung), *root* (pohon terbalik), silikon Ring 0/3, pipa McIlroy |
| **F3** | Fondasi: Tahap 3 | `foundation/stage-03-computational-thinking-and-programming.md` | `Indonesian-English parity passed` | Al-Khwarizmi (*algoritma* & *aljabar*), logika Boole 1854, tumpukan panggilan Dijkstra 1968, aliran McIlroy 1964, regex Kleene 1951 / Thompson 1968 (grep) |
| **F4** | Fondasi: Tahap 4 | `foundation/stage-04-networking-foundations.md` | `Indonesian-English parity passed` | Eter pembawa cahaya Metcalfe 1973, hierarki IP Cerf/Kahn 1974, ARP Plummer 1982, kendali kemacetan TCP Jacobson 1988, DNS Mockapetris 1983 |
| **A1** | Ilmu Komputer | `subjects/computer-science/a1-computer-architecture.md` | `Rewritten` | Krisis keandalan tabung hampa, transistor kontak-titik 1947, kemacetan Von Neumann 1945, *cache line* |
| **A2** | Ilmu Komputer | `subjects/computer-science/a2-operating-systems.md` | `Audited` | Mode supervisor, pembagian waktu (*time-sharing*), alih konteks, penjadwal |
| **A3** | Ilmu Komputer | `subjects/computer-science/a3-c-and-elf.md` | `Audited` | Evolusi dari B dan BCPL, Ritchie PDP-11, ELF (Executable and Linkable Format) |
| **B1** | Fundamental Linux | `subjects/linux-fundamentals/b1-linux-architecture-and-shell.md` | `Rewritten` | Krisis MULTICS, Thompson/Ritchie PDP-7, lelucon UNIX, kernel (inti kacang), shell Pouzin |
| **B2** | Fundamental Linux | `subjects/linux-fundamentals/b2-kernel-interfaces-and-processes.md` | `Audited` | ABI panggilan sistem, `fork` (percabangan jalan), `execve`, *copy-on-write* |
| **B3** | Fundamental Linux | `subjects/linux-fundamentals/b3-permissions-capabilities-identity.md` | `Audited` | Ring 0 / Ring 3, izin POSIX, kapabilitas, DAC vs MAC |
| **B4** | Fundamental Linux | `subjects/linux-fundamentals/b4-boot-systemd-isolation.md` | `Audited` | Bootstrap, BIOS vs UEFI, init vs systemd, cgroups, namespaces |
| **C1** | Administrasi Linux | `subjects/linux-administration/c1-provisioning-users-networking.md` | `Audited` | Provisi, PAM, pengguna sistem, siklus hidup antarmuka jaringan |
| **C2** | Administrasi Linux | `subjects/linux-administration/c2-storage-backup-performance.md` | `Audited` | LVM (*extents*), RAID (*redundant array*), *superblock* sistem berkas |
| **D1** | Rekayasa Jaringan | `subjects/networking/d1-physical-link-ethernet.md` | `Audited` | Eter Metcalfe, CSMA/CD, alamat MAC, preamble, frame check sequence |
| **D2** | Rekayasa Jaringan | `subjects/networking/d2-ip-addressing-subnetting.md` | `Audited` | Antarjaringan Cerf/Kahn, oktet, CIDR (revolusi nir-kelas RFC 1519) |
| **D3** | Rekayasa Jaringan | `subjects/networking/d3-transport-sockets-analysis.md` | `Audited` | Jabat tangan 3-arah TCP, nomor urut, keruntuhan kongesti, Jacobson 1988 |
| **E1** | Firewall & Paket | `subjects/firewall/e1-netfilter-and-conntrack.md` | `Audited` | Metafora dinding api arsitektural, kait netfilter, conntrack berstatus |
| **E2** | Firewall & Paket | `subjects/firewall/e2-nftables-and-iptables.md` | `Audited` | ipchains Russell $\rightarrow$ pemindaian linier iptables $\rightarrow$ VM bytecode nftables |
| **F1** | Layanan Infrastruktur | `subjects/dns/f1-dns-and-bind9.md` | `Audited` | Keruntuhan HOSTS.TXT (SRI-NIC), Mockapetris RFC 882/883, hierarki pohon |
| **F2** | Layanan Infrastruktur | `subjects/dhcp/f2-dhcp-and-time-sync.md` | `Audited` | Mesin status RARP $\rightarrow$ BOOTP $\rightarrow$ DHCP DORA, filter jitter NTP Mills |
| **F3** | Layanan Infrastruktur | `subjects/cryptography-pki/f3-cryptography-foundations.md` | `Audited` | Pertukaran kunci Diffie-Hellman 1976, RSA, perangkap satu arah, entropi Shannon |
| **F4** | Layanan Infrastruktur | `subjects/cryptography-pki/f4-pki-x509-tls.md` | `Audited` | Asal-usul direktori ITU-T X.509, Netscape SSL $\rightarrow$ IETF TLS, kepercayaan sertifikat |
| **G1** | Otomasi & IaC | `subjects/automation/g1-bash-and-text-processing.md` | `Audited` | ed Thompson $\rightarrow$ ekspresi reguler (Kleene), awk Aho/Weinberger/Kernighan |
| **H1** | Virtualisasi | `subjects/virtualization/h1-virtualization-kvm-libvirt.md` | `Audited` | Teorema Popek-Goldberg 1974, jebak-dan-emulasikan, asistensi perangkat keras Intel VT-x |
| **H2** | Virtualisasi | `subjects/virtualization/h2-containers-oci-docker-podman.md` | `Audited` | chroot 1979 $\rightarrow$ FreeBSD jail $\rightarrow$ namespaces & cgroups Linux |
| **I1** | Penyimpanan & Basis Data | `subjects/storage-databases/i1-enterprise-storage.md` | Audited | Audited | Makalah RAID Berkeley Patterson/Gibson/Katz 1988, blok vs objek |
| **I2** | Penyimpanan & Basis Data | `subjects/storage-databases/i2-database-systems.md` | Audited | Audited | Model relasional Codd 1970, ACID, penulisan log di muka (ARIES) |
| **J1** | Rekayasa Keamanan | `subjects/security/j1-security-architecture-hardening.md` | Audited | Audited | Prinsip Saltzer-Schroeder 1975, hak istimewa terkecil, pertahanan mendalam |
| **K1** | Observabilitas | `subjects/monitoring-reliability/k1-observability-prometheus-grafana.md` | Audited | Audited | Observabilitas Kalman teori kontrol, Borgmon Google $\rightarrow$ pull Prometheus |
| **K2** | Observabilitas | `subjects/monitoring-reliability/k2-performance-sre-disaster-recovery.md` | Audited | Audited | Hukum Little 1961, teori antrian Erlang, anggaran kesalahan SRE Google |
| **L1** | Sistem Terdistribusi | `subjects/distributed-systems/l1-distributed-systems-consensus.md` | Audited | Audited | Jam logis Lamport 1978, Fischer-Lynch-Paterson FLP 1985, Paxos/Raft |
| **M1** | Operasi Rekayasa | `subjects/engineering-operations/m1-git-cicd-and-engineering-ops.md` | Audited | Audited | Kontroversi BitKeeper 2005, graf asiklik terarah (DAG) pohon Torvalds |

---

## 3. Rencana Eksekusi Sistematis

1. **Fase 1: Tulang Punggung Fondasi (F0 & F1)** — Mentransformasikan gerbang masuk utama tempat pembaca melangkah dari observasi sehari-hari menuju sakelar listrik, pengkodean biner, dan siklus CPU.
2. **Fase 2: Inti Sistem Operasi & Perangkat Keras (B1 & A1)** — Mentransformasikan mata pelajaran rekayasa inti: kisah kelahiran UNIX, arsitektur kernel/shell, serta transistor fisik dan gerbang logika.
3. **Fase 3: Verifikasi Mendalam & Sertifikasi Bilingual** — Memastikan nol divergensi antara bahasa Inggris dan Indonesia, menjalankan `tools/i18n.py stamp && tools/i18n.py audit --check`, dan memverifikasi build statis tanpa peringatan.
