---
i18n:
  source: foundation/diagnostic-entry-assessment.md
  source_hash: 96bee5d1beab
  status: translated
---

# Diagnostic Entry Assessment: Temukan Stage Awal Anda

**Tujuan**: Menentukan dengan tepat di mana Anda sebaiknya memasuki Systems Engineering Academy, agar Anda tidak kewalahan oleh jargon yang belum dijelaskan dan tidak membuang waktu pada konsep yang sudah Anda kuasai.

---

## 1. Cara Kerja Assessment Ini

Assessment ini terbagi menjadi **5 Diagnostic Tier** (Tier 0 sampai 4), yang sesuai dengan Stage 0 sampai 4.

1. **Jujurlah pada diri sendiri**: Jika Anda harus menebak jawaban, anggap itu konsep yang belum dikuasai. Memulai dari Stage 0 sama sekali bukan hal memalukan; bahkan teknisi berpengalaman sering menemukan celah mendasar pada model mental mereka ketika meninjau ulang Stage 0 dan Stage 1.
2. **Jawab secara berurutan**: Mulai dari Tier 0. Jika skor Tier 0 Anda 100%, lanjut ke Tier 1. Teruskan sampai Anda mencapai tier yang skornya tidak penuh.
3. **Tentukan rute Anda**: Titik masuk yang direkomendasikan adalah tier terendah yang skornya tidak penuh.

---

## 2. Tier 0: Digital and Computer Literacy (Pemeriksaan Awal Stage 0)

### Question 0.1: Hardware vs. Software
Apa perbedaan mendasar antara hardware dan software?
- [ ] A) Hardware berjalan di cloud; software berjalan di ponsel Anda.
- [ ] B) Hardware adalah perangkat fisik yang dapat disentuh; software adalah kumpulan instruksi digital yang memberi tahu hardware apa yang harus dilakukan.
- [ ] C) Hardware ditulis dalam Python; software ditulis dalam binary.
- [ ] D) Hardware tidak pernah rusak; software sering rusak.

??? success "Penjelasan Q0.1"
    **Jawaban benar: B**. Hardware terdiri dari silikon, kabel, papan sirkuit, layar, dan keyboard yang bersifat fisik. Software terdiri dari urutan instruksi berkode yang dieksekusi oleh hardware tersebut.

### Question 0.2: Filesystem Hierarchy
Ketika Anda menyimpan dokumen teks di komputer, secara logis ia berada di mana?
- [ ] A) Di dalam register CPU secara permanen.
- [ ] B) Dalam struktur pohon hierarkis berisi folder/direktori bernama yang tersimpan pada penyimpanan persisten (SSD/HDD).
- [ ] C) Di RAM volatil komputer sampai Anda me-restart.
- [ ] D) Di buffer kabel monitor.

??? success "Penjelasan Q0.2"
    **Jawaban benar: B**. Data persisten diorganisasi secara logis menjadi file di dalam direktori (folder), yang tersusun sebagai pohon hierarkis pada penyimpanan sekunder non-volatil.

### Question 0.3: Text Files vs. Word Processor Documents
Mengapa systems engineer mengonfigurasi server dengan file teks biasa (`.txt`, `.conf`, `.yaml`) dan bukan file `.docx`?
- [ ] A) File word processor mengandung formatting binary, font, dan metadata yang tidak dapat diproses langsung oleh tool command-line dan parser operating system.
- [ ] B) Server tidak memiliki ruang disk yang cukup untuk file `.docx`.
- [ ] C) Microsoft memiliki Linux dan menarik biaya lisensi untuk file Word.
- [ ] D) File teks mengenkripsi password secara otomatis.

??? success "Penjelasan Q0.3"
    **Jawaban benar: A**. File teks biasa hanya berisi aliran karakter mentah (ASCII/UTF-8) tanpa overhead formatting binary. Software operating system, daemon konfigurasi, dan utilitas command-line membaca aliran karakter mentah secara langsung.

---

## 3. Tier 1: Computing Foundations (Pemeriksaan Awal Stage 1)

### Question 1.1: Bits and Bytes
Jika jaringan komputer mentransfer data 80 Megabit per detik (80 Mbps), berapa laju transfer maksimum teoretis dalam Megabyte per detik (MB/s)?
- [ ] A) 80 MB/s
- [ ] B) 10 MB/s
- [ ] C) 640 MB/s
- [ ] D) 1 MB/s

??? success "Penjelasan Q1.1"
    **Jawaban benar: B**. 1 Byte sama dengan tepat 8 bit. Maka $80\text{ Mbps} \div 8 = 10\text{ MB/s}$. Kecepatan jaringan lazimnya dinyatakan dalam bit ($b$), sedangkan penyimpanan file dinyatakan dalam Byte ($B$).

### Question 1.2: Volatile vs. Non-Volatile Memory
Apa yang terjadi pada isi RAM (Random Access Memory) ketika komputer kehilangan daya listrik?
- [ ] A) Seluruh isi tetap tersimpan permanen pada chip RAM.
- [ ] B) Isinya otomatis ditulis ke chip BIOS.
- [ ] C) Muatan listrik menghilang dan semua data yang ada di RAM langsung hilang.
- [ ] D) CPU men-cache isi RAM ke monitor.

??? success "Penjelasan Q1.2"
    **Jawaban benar: C**. RAM adalah memory semikonduktor dinamis yang volatil; ia memerlukan daya listrik terus-menerus untuk mempertahankan state kapasitif. Penyimpanan non-volatil (NVMe SSD, HDD) mempertahankan data tanpa daya listrik.

### Question 1.3: CPU Instruction Execution Cycle
Apa langkah-langkah dasar yang dilakukan CPU berulang kali untuk setiap instruksi dalam sebuah program?
- [ ] A) Connect, Authenticate, Encrypt, Terminate.
- [ ] B) Fetch, Decode, Execute, Writeback.
- [ ] C) Compile, Link, Package, Deploy.
- [ ] D) Boot, Mount, Format, Partition.

??? success "Penjelasan Q1.3"
    **Jawaban benar: B**. Siklus CPU von Neumann klasik mengambil instruksi dari memory (**Fetch**), menentukan operasi yang diminta (**Decode**), melakukan kalkulasi atau logika (**Execute**), lalu menyimpan hasilnya kembali ke register atau memory (**Writeback**).

---

## 4. Tier 2: Operating Systems & Linux Entry (Pemeriksaan Awal Stage 2)

### Question 2.1: Kernel vs. User Space
Mengapa kernel Linux berjalan pada mode prosesor istimewa (Ring 0) sedangkan program biasa berjalan pada mode tanpa hak istimewa (Ring 3)?
- [ ] A) Untuk mencegah aplikasi pengguna merusak hardware secara langsung, memory milik process lain, atau stabilitas sistem.
- [ ] B) Karena Linux tidak dapat menjalankan lebih dari satu program sekaligus tanpa Ring 0.
- [ ] C) Ring 3 memakai lebih banyak daya baterai daripada Ring 0.
- [ ] D) Program pengguna berjalan lebih cepat di Ring 3 karena pemeriksaan error dinonaktifkan.

??? success "Penjelasan Q2.1"
    **Jawaban benar: A**. Hardware privilege ring menegakkan isolasi memory dan batas keamanan. Kernel mengelola resource hardware mentah; aplikasi pengguna harus meminta layanan kernel melalui system call (`syscalls`) yang eksplisit.

### Question 2.2: Linux File Paths
Apa perbedaan antara `/var/log/syslog` dan `var/log/syslog`?
- [ ] A) Tidak ada perbedaan; Linux menganggap garis miring di awal bersifat opsional.
- [ ] B) `/var/log/syslog` adalah absolute path yang dimulai dari root directory; `var/log/syslog` adalah relative path yang dimulai dari direktori kerja saat ini.
- [ ] C) `/var/log/syslog` adalah file; `var/log/syslog` adalah direktori.
- [ ] D) Path kedua hanya bekerja jika Anda login sebagai root.

??? success "Penjelasan Q2.2"
    **Jawaban benar: B**. Setiap path yang diawali `/` bersifat absolute dan dievaluasi dari root filesystem. Path tanpa `/` di awal bersifat relatif terhadap direktori tempat shell terminal berada saat ini (`pwd`).

### Question 2.3: UNIX Permissions
Jika sebuah file memiliki permission `-rwxr-xr--`, siapa yang diizinkan menulis (memodifikasi) file tersebut?
- [ ] A) Semua orang di sistem.
- [ ] B) Hanya anggota group pemilik.
- [ ] C) Hanya owner file.
- [ ] D) Owner dan group, tetapi bukan user lain.

??? success "Penjelasan Q2.3"
    **Jawaban benar: C**. String permission terbagi menjadi 3 triad: Owner (`rwx`), Group (`r-x`), Other (`r--`). Hanya triad owner yang memuat bit `w` (write).

---

## 5. Tier 3: Computational Thinking & Programming (Pemeriksaan Awal Stage 3)

### Question 3.1: Loops and Iteration
Apa tujuan utama loop `for` dalam script otomasi infrastruktur?
- [ ] A) Untuk menguji apakah server telah crash.
- [ ] B) Untuk mengeksekusi blok perintah berulang kali pada urutan atau koleksi item yang diketahui (seperti daftar IP address atau path file).
- [ ] C) Untuk mendefinisikan akun user baru.
- [ ] D) Untuk mengunci terminal secara permanen.

??? success "Penjelasan Q3.1"
    **Jawaban benar: B**. Loop menyediakan iterasi deterministik atas array, list, baris teks, atau rentang angka, sehingga tidak perlu mengulang code secara manual.

### Question 3.2: Standard Streams and Pipelines
Pada perintah Bash `cat /var/log/nginx/access.log | grep "404" | wc -l`, apa fungsi simbol pipe (`|`)?
- [ ] A) Menjalankan ketiga perintah secara bersamaan tanpa berbagi data.
- [ ] B) Menghubungkan Standard Output (`stdout`) perintah sebelumnya langsung ke Standard Input (`stdin`) perintah sesudahnya.
- [ ] C) Menyimpan output ke file sementara tersembunyi di desktop.
- [ ] D) Memeriksa apakah perintah gagal dan membatalkan perubahan jika gagal.

??? success "Penjelasan Q3.2"
    **Jawaban benar: B**. Pipeline UNIX membentuk kanal inter-process communication yang menghubungkan output stream process $N$ ke input stream process $N+1$ di memory kernel.

### Question 3.3: Exit Codes
Pada operating system yang patuh POSIX, apa arti exit status code `0` yang dikembalikan sebuah perintah?
- [ ] A) Crash fatal akibat null pointer dereference.
- [ ] B) Eksekusi berhasil tanpa error.
- [ ] C) Perintah menghasilkan nol byte output.
- [ ] D) Program masih berjalan di background.

??? success "Penjelasan Q3.3"
    **Jawaban benar: B**. Menurut konvensi universal di UNIX dan Linux, exit code `0` menandakan sukses. Exit code bukan nol (1–255) menunjukkan kondisi error atau kegagalan tertentu.

---

## 6. Tier 4: Networking Foundations (Pemeriksaan Awal Stage 4)

### Question 4.1: MAC vs. IP Addresses
Mengapa komputer memerlukan MAC address sekaligus IP address untuk berkomunikasi melintasi Internet?
- [ ] A) MAC address dipakai untuk enkripsi; IP address dipakai untuk kompresi.
- [ ] B) MAC address mengidentifikasi network interface fisik pada link Layer 2 lokal (segmen Ethernet); IP address menyediakan routing logis hierarkis Layer 3 antar jaringan di seluruh dunia.
- [ ] C) MAC address hanya dipakai pada komputer Apple Macintosh.
- [ ] D) IP address adalah nomor hardware permanen; MAC address berubah setiap hari.

??? success "Penjelasan Q4.1"
    **Jawaban benar: B**. Layer 2 (Ethernet) memakai alamat hardware datar (MAC) untuk mengantarkan frame antar perangkat tetangga pada kabel atau switch yang sama. Layer 3 (IP) memakai alamat terstruktur yang dapat dirutekan sehingga router dapat meneruskan packet melintasi jutaan jaringan global.

### Question 4.2: Subnet Masks and CIDR
Pada network prefix `192.168.1.0/24`, apa arti `/24`?
- [ ] A) Terdapat tepat 24 komputer di jaringan.
- [ ] B) Nomor port jaringan adalah 24.
- [ ] C) 24 bit pertama dari alamat IPv4 32-bit merupakan identifier network, menyisakan 8 bit untuk alamat host.
- [ ] D) Kecepatan koneksi adalah 24 Megabit per detik.

??? success "Penjelasan Q4.2"
    **Jawaban benar: C**. Pada notasi CIDR, `/24` berarti subnet mask memiliki 24 bit satu di depan (`255.255.255.0`). Sisa $32 - 24 = 8$ bit memungkinkan $2^8 - 2 = 254$ alamat host yang dapat diberikan.

### Question 4.3: TCP vs. UDP
Protocol transport mana yang menjamin pengiriman data stream yang berurutan, andal, dan terkonfirmasi, dengan retransmisi packet yang hilang?
- [ ] A) UDP (User Datagram Protocol).
- [ ] B) TCP (Transmission Control Protocol).
- [ ] C) ICMP (Internet Control Message Protocol).
- [ ] D) ARP (Address Resolution Protocol).

??? success "Penjelasan Q4.3"
    **Jawaban benar: B**. TCP membangun three-way handshake yang stateful (`SYN`, `SYN-ACK`, `ACK`), melacak sequence number, mengirim acknowledgment (`ACK`), dan mengirim ulang segmen yang hilang. UDP bersifat connectionless dan best-effort.

---

## 7. Penilaian Diagnostik & Matriks Penempatan

Hitung skor Anda untuk setiap tier (3 pertanyaan per tier = 0 sampai 3 poin):

| Tier Tested | Score Needed to Clear | If You Scored < 3 | Your Recommended Entry Point |
| :--- | :---: | :---: | :--- |
| **Tier 0** | 3 / 3 (100%) | < 3 | **[Stage 0: Digital & Computer Literacy](stage-00-digital-computer-literacy.md)** |
| **Tier 1** | 3 / 3 (100%) | < 3 | **[Stage 1: Computing Foundations](stage-01-computing-foundations.md)** |
| **Tier 2** | 3 / 3 (100%) | < 3 | **[Stage 2: OS & Linux Entry](stage-02-os-and-linux-entry.md)** |
| **Tier 3** | 3 / 3 (100%) | < 3 | **[Stage 3: Computational Thinking & Programming](stage-03-computational-thinking-and-programming.md)** |
| **Tier 4** | 3 / 3 (100%) | < 3 | **[Stage 4: Networking Foundations](stage-04-networking-foundations.md)** |
| **Cleared All** | 15 / 15 (100%) | — | **[Stages 5–9 Bridge & Mastery](stage-05-to-09-bridge-and-mastery.md)** $\rightarrow$ **[Domain A: Computer Science](../subjects/computer-science/a1-computer-architecture.md)** |

---

## 8. Saran untuk Berbagai Profil Pembelajar

```mermaid
flowchart TD
    Start["Take Diagnostic Assessment"] --> T0{"Score Tier 0 = 3/3?"}
    T0 -- No --> S0["Begin at Stage 0<br/>Digital & Computer Literacy"]
    T0 -- Yes --> T1{"Score Tier 1 = 3/3?"}
    T1 -- No --> S1["Begin at Stage 1<br/>Computing Foundations"]
    T1 -- Yes --> T2{"Score Tier 2 = 3/3?"}
    T2 -- No --> S2["Begin at Stage 2<br/>OS & Linux Entry"]
    T2 -- Yes --> T3{"Score Tier 3 = 3/3?"}
    T3 -- No --> S3["Begin at Stage 3<br/>Computational Thinking"]
    T3 -- Yes --> T4{"Score Tier 4 = 3/3?"}
    T4 -- No --> S4["Begin at Stage 4<br/>Networking Foundations"]
    T4 -- Yes --> Core["Enter Professional Core<br/>Stages 5–9 & Domains A–M"]

    style S0 fill:#171C24,stroke:#A1AAB8,stroke-width:2px,color:#E6EAF0
    style S1 fill:#171C24,stroke:#A1AAB8,stroke-width:2px,color:#E6EAF0
    style S2 fill:#171C24,stroke:#A1AAB8,stroke-width:2px,color:#E6EAF0
    style S3 fill:#171C24,stroke:#A1AAB8,stroke-width:2px,color:#E6EAF0
    style S4 fill:#171C24,stroke:#A1AAB8,stroke-width:2px,color:#E6EAF0
    style Core fill:#11151B,stroke:#6366F1,stroke-width:2px,color:#E6EAF0
```

### Pemula Mutlak (Tanpa Latar Belakang Teknologi)
- Mulai dengan **[Stage 0](stage-00-digital-computer-literacy.md)**.
- Jangan lewati latihan praktik di **[Progressive Labs Level 1](progressive-labs-levels-1-to-10.md#level-1-mengamati-workstation-anda-lab-read-only-tanpa-risiko)**.
- Gunakan **[Progressive Technical Glossary](progressive-glossary.md)** setiap kali menemui istilah baru.

### Pengguna Windows / Mac yang Pindah ke Linux
- Jika Anda tahu apa itu file dan RAM tetapi belum pernah memakai terminal, mulai dari **[Stage 2](stage-02-os-and-linux-entry.md)**.
- Fokus memahami perbedaan direktori Linux (`/`) dengan drive letter Windows (`C:\`), dan bagaimana perintah shell dieksekusi.

### Junior Developer yang Pindah ke Systems Engineering
- Anda kemungkinan sudah mengenal loop dan Git, tetapi mungkin belum paham cara kerja IP routing, DNS resolver, atau layanan Linux systemd di balik layar.
- Tinjau **[Stage 2](stage-02-os-and-linux-entry.md)** untuk dasar administrasi sistem Linux, lalu lanjut ke **[Stage 4](stage-04-networking-foundations.md)** sebelum mengerjakan Domain tingkat lanjut.
