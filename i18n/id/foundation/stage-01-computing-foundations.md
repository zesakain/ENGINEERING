---
i18n:
  source: foundation/stage-01-computing-foundations.md
  source_hash: 8a61d22531de
  status: translated
---

# Tahap 1: Fondasi Komputasi

**Prasyarat**: [Tahap 0: Literasi Digital dan Komputer](stage-00-digital-computer-literacy.md)  
**Sasaran**: Memahami mesin fisik dan logis komputasi: bit, byte, aritmatika biner, arsitektur CPU, hierarki memori, urutan boot, dan bagaimana instruksi diubah menjadi eksekusi.  
**Tahap Berikutnya**: [Tahap 2: Entri OS & Linux](stage-02-os-and-linux-entry.md) · **Referensi**: [Glosarium Teknis Progresif](progressive-glossary.md)

---

## Cara Mendekati Tahap Ini

Di Tahap 0, Anda mempelajari bahwa komputer menjalankan resep perangkat lunak menggunakan peralatan dapur perangkat keras. Pada tahap ini, Anda membuka penutupnya untuk melihat bagaimana listrik menjadi logika, bagaimana memori menyimpan keadaan, dan bagaimana CPU mengeksekusi jutaan instruksi per detik tanpa membuat kesalahan.

Setiap unit menggunakan **Urutan Pedagogis 14 Langkah** untuk membangun model mental konkret sebelum definisi teknik formal.

---

## Unit 1.1: Bit, Byte, dan Representasi Biner

### 1. Masalah yang Dikenal
Bayangkan Anda ingin mengirim pesan rahasia ke teman di seberang jalan yang gelap di malam hari hanya dengan menggunakan senter. Anda dapat menyalakan senter atau mematikannya. Bagaimana Anda bisa mengkomunikasikan huruf, angka, atau kalimat lengkap yang rumit ketika senter Anda hanya memiliki dua keadaan?

### 2. Mengapa Dibutuhkan
Di dalam chip komputer, semuanya terbuat dari miliaran saklar elektronik mikroskopis yang disebut **transistor**. Transistor hanya dapat mendeteksi dua keadaan listrik fisik secara andal: tegangan tinggi (arus mengalir) atau tegangan rendah (tidak ada arus yang mengalir). Karena kita tidak dapat membangun kabel fisik yang mampu membedakan 10 voltase berbeda tanpa noise ekstrem, semua komputasi modern dibangun dalam dua keadaan.

### 3. Bahasa Biasa
- Satu saklar dalam keadaan ON atau OFF. Kami menyebut satuan informasi ini sebagai **bit** (kependekan dari *binary digit*).
- Kita menggunakan simbol **1** untuk ON dan **0** untuk OFF.
- Dengan mengelompokkan 8 bit ke dalam cluster yang disebut **byte**, kita mendapatkan \(2^8 = 256\) kemungkinan kombinasi sakelar ON dan OFF yang berbeda.
- Jika kita menyepakati kode baku (misalnya ASCII), kombinasi `01000001` artinya huruf kapital `A`, `01000010` artinya `B`, dan seterusnya.

### 4. Istilah Teknis
- **Bit (\(b\))**: Unit data digital terkecil dan tak terpisahkan, yang memiliki nilai \(0\) atau \(1\).
- **Byte (\(B\))**: Kelompok yang terdiri dari 8 bit dan dapat merepresentasikan \(2^8 = 256\) pola bit (status) berbeda. Jika diinterpretasikan sebagai integer tanpa tanda (*unsigned integer*), pola-pola tersebut merepresentasikan nilai dari \(0\) sampai \(255\).
- **Sistem Biner (Basis-2)**: Sistem bilangan posisional yang hanya menggunakan digit \(0\) dan \(1\), di mana setiap posisi mewakili perpangkatan dari \(2\) (\(2^0, 2^1, 2^2, 2^3, \dots\)).

### 5. Hubungannya dengan Konsep yang Ada
- Dalam desimal (Basis-10), Anda menghitung \(0\) hingga \(9\). Ketika Anda kehabisan angka, Anda membawanya ke kolom puluhan (\(10\)).
- Dalam biner (Basis-2), Anda menghitung \(0\) hingga \(1\). Jika Anda kehabisan angka, pindahkan ke kolom dua (\(10_2 = 2_{10}\)).

### 6. Penjelasan Mekanistik
Satu byte terdiri dari posisi 8 bit, dievaluasi dari kanan ke kiri:

| Posisi Bit | 7 | 6 | 5 | 4 | 3 | 2 | 1 | 0 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Pangkat 2** | \(2^7\) | \(2^6\) | \(2^5\) | \(2^4\) | \(2^3\) | \(2^2\) | \(2^1\) | \(2^0\) |
| **Bobot Desimal** | **128** | **64** | **32** | **16** | **8** | **4** | **2** | **1** |

Untuk menemukan nilai desimal byte mana pun, cukup tambahkan bobot kolom yang berisi `1`.

### 7. Contoh Konkret
Mari kita ubah byte biner `10010110` ke desimal:

\[\begin{aligned}
\text{Value} &= (1 \times 128) + (0 \times 64) + (0 \times 32) + (1 \times 16) + (0 \times 8) + (1 \times 4) + (1 \times 2) + (0 \times 1) \\
&= 128 + 0 + 0 + 16 + 0 + 4 + 2 + 0 \\
&= 150
\end{aligned}\]

### 8. Demonstrasi Langsung
Di sistem Linux atau shell Python apa pun, Anda dapat memeriksa bilangan biner secara langsung:

```bash
# Convert decimal 150 to binary representation
python3 -c 'print(bin(150))'
# Output: 0b10010110

# Convert binary string back to decimal
python3 -c 'print(int("10010110", 2))'
# Output: 150
```


### 9. Anatomi Perintah Langkah demi Langkah
- `python3`: Penerjemah waktu proses Python.
- `-c`: Opsi menginstruksikan Python untuk mengeksekusi string yang dikutip sebagai perintah.
- `bin(150)`: Fungsi bawaan yang memformat bilangan bulat sebagai string biner yang diawali dengan `0b`.
- `int("...", 2)`: Mengurai string dalam basis-2 dan mengubahnya menjadi bilangan bulat basis-10.

### 10. Eksperimen Terpandu
Buka terminal Anda dan hitung hari lahir atau usia Anda dalam biner:
1. Jalankan `python3 -c 'print(f"Age in binary: {bin(25)}")'` (ganti 25 dengan nomor anda).
2. Tuliskan pangkat 2 secara manual (128, 64, 32, 16, 8, 4, 2, 1) dan pastikan angka 1 dan 0 sesuai dengan perhitungan Anda.

### 11. Kesalahan Umum
- **Tertukar antara bit (\(b\)) dan Byte (\(B\))**: Penyedia layanan Internet mengiklankan kecepatan unduh dalam Megabit per detik (**Mbps** atau \(\text{Mb/s}\)). Unduhan file di browser menunjukkan Megabyte per detik (**MB/s**). Jalur 100 Mbps diunduh dengan kecepatan sekitar \(100 \div 8 = 12.5\text{ MB/s}\).
- **Dengan asumsi biner hanya untuk angka**: Teks (ASCII/UTF-8), gambar (nilai piksel RGB), suara (sampel audio), dan instruksi kode mesin semuanya hanyalah rangkaian byte yang diberi arti berbeda oleh perangkat lunak.

### 12. Verifikasi & Bukti

```bash
# Inspect the raw hexadecimal and ASCII representation of a string
echo -n "HELLO" | xxd
```

Keluaran:

```text
00000000: 4845 4c4c 4f                             HELLO
```

- `48` hex = `01001000` biner = 72 desimal = huruf ASCII `H`.
- `45` hex = `01000101` biner = 69 desimal = huruf ASCII `E`.

### 13. Penerapan Praktis
Dalam rekayasa sistem, aritmatika biner adalah dasar dari subnet IP (`/24`, `/28`), izin file Linux (`chmod 755`), header paket jaringan, dan penyetelan kinerja perangkat keras.

### 14. Pemeriksaan Penguasaan
1. Berapa nilai desimal yang diwakili oleh biner `00101011`? *(Jawaban: \(32 + 8 + 2 + 1 = 43\))*
2. Berapa banyak nilai berbeda yang dapat disimpan dalam 16 bit (2 byte)? *(Jawaban: \(2^{16} = 65{,}536\))*

---

## Unit 1.2: Arsitektur CPU & Siklus Instruksi

### 1. Masalah yang Dikenal
Bayangkan seorang koki eksekutif di restoran yang serba cepat. Koki memiliki tiket pesanan tercetak pada klip, talenan tepat di depan mereka, rak bahan di belakang mereka, dan lemari es di lorong. Untuk menyiapkan hidangan, koki berulang kali membaca satu baris tiket, mengambil bahan, memotong atau mencampurkannya di talenan, dan meletakkannya di piring saji.

### 2. Mengapa Dibutuhkan
Komputer tidak dapat memahami seluruh paragraf atau menyelesaikan aplikasi sekaligus. Sebuah video game, server web, atau sistem operasi terdiri dari jutaan tugas atomik mikroskopis yang dijalankan secara berurutan dengan kecepatan luar biasa. Kita memerlukan chip khusus yang dirancang untuk mengambil dan menjalankan tugas mikroskopis ini dengan andal.

### 3. Bahasa Biasa
**Central Processing Unit (CPU)** adalah mesin komputasi utama komputer. Itu mengeksekusi instruksi satu demi satu. Di dalam CPU:
- **Unit Kontrol (CU)** membaca instruksi dan mengatur komponen lainnya.
- **Unit Logika Aritmatika (ALU)** melakukan penghitungan matematis (penjumlahan, pengurangan) dan perbandingan logis (apakah A sama dengan B?).
- **Register** adalah slot memori internal kecil dan sangat cepat yang terletak tepat di dalam silikon CPU (seperti talenan koki).

### 4. Istilah Teknis
- **CPU (Central Processing Unit)**: Sirkuit elektronik utama yang menjalankan instruksi yang menyusun program komputer.
- **ALU (Unit Logika Aritmatika)**: Sirkuit digital di dalam CPU yang menjalankan operasi logika aritmatika dan bitwise.
- **Register**: Lokasi penyimpanan kecil dan sangat cepat terintegrasi langsung ke inti prosesor, dapat diakses dalam satu siklus clock.
- **Kecepatan Jam**: Frekuensi detak osilator internal CPU, diukur dalam Gigahertz (GHz, miliaran siklus per detik).

### 5. Penjelasan Mekanistik: Siklus Instruksi 4 Fase

```mermaid
flowchart LR
    A["1. FETCH<br/>Load instruction from RAM/Cache into Instruction Register"] --> B["2. DECODE<br/>Control Unit breaks opcode into signals"]
    B --> C["3. EXECUTE<br/>ALU performs calculation or branch"]
    C --> D["4. WRITEBACK<br/>Store result into Register or Memory"]
    D --> A

    style A fill:#171C24,stroke:#6366F1,stroke-width:2px,color:#E6EAF0
    style B fill:#171C24,stroke:#6366F1,stroke-width:2px,color:#E6EAF0
    style C fill:#171C24,stroke:#10B981,stroke-width:2px,color:#E6EAF0
    style D fill:#171C24,stroke:#A1AAB8,stroke-width:2px,color:#E6EAF0
```


1. **Fetch**: CPU membaca instruksi selanjutnya dari memori pada alamat yang ditunjukkan oleh register **Program Counter (PC)**.
2. **Decode**: Unit Kontrol menerjemahkan pola biner instruksi menjadi sinyal kontrol internal.
3. **Eksekusi**: ALU menjalankan operasi (misalnya, menambahkan dua angka, membandingkan nilai, atau melompat ke alamat baru).
4. **Writeback**: Hasilnya ditulis kembali ke dalam register atau ditandai untuk penulisan memori.

### 6. Demonstrasi Praktis: Memeriksa CPU Anda di Linux

```bash
# Display detailed hardware information about the CPU
lscpu
```

Baris kunci yang perlu diperhatikan dalam keluaran:
- `Model name`: Merek, model, dan keluarga prosesor.
- `CPU MHz` / `CPU max MHz`: Frekuensi jam pengoperasian saat ini dan maksimum.
- `CPU(s)`: Jumlah inti CPU logis yang tersedia untuk OS.
- `L1d cache`, `L1i cache`, `L2 cache`, `L3 cache`: Ukuran cache internal.

---

## Unit 1.3: Hirarki Memori (Daftar ke Penyimpanan Persisten)

### 1. Masalah yang Dikenal
Mengapa komputer tidak hanya menggunakan satu jenis penyimpanan super cepat dan besar untuk semuanya? Mengapa kita memiliki register, cache L1, cache L2, cache L3, RAM, dan SSD?

### 2. Realitas Fisik: Kecepatan vs. Biaya vs. Kapasitas
Hukum dasar fisika semikonduktor menyatakan bahwa:
- **Memori yang lebih cepat memerlukan lebih banyak transistor, mengonsumsi lebih banyak daya, menghasilkan lebih banyak panas, dan menghabiskan lebih banyak uang per gigabyte.**
- **Register dan cache harus ditempatkan langsung pada die CPU**, dengan kondisi fisik dibatasi hingga milimeter.
- **Penyimpanan persisten (SSD/HDD) secara fisik bisa berukuran besar dan murah**, namun berjarak beberapa sentimeter atau kabel dari CPU, sehingga menimbulkan ribuan siklus penundaan (latensi).

### 3. Piramida Hirarki

| Tingkat | Komponen | Kapasitas Khas | Latensi Akses (Perkiraan) | Analogi Kecepatan Relatif |
| :--- | :--- | :--- | :--- | :--- |
| **L0** | Register CPU | ~1 KB hingga 2 KB | < 0,5 nanodetik | Meraih pena di tangan Anda |
| **L1** | L1 Cache (Per Inti) | 32KB – 64KB | ~1 nanodetik | Memilih buku dari meja Anda |
| **L2** | L2 Cache (Per Inti) | 512 KB – 1 MB | ~3–4 nanodetik | Berjalan ke rak buku di kamar Anda |
| **L3** | L3 Cache (Dibagikan) | 16 MB – 64 MB | ~10–20 nanodetik | Berjalan menuju lobi gedung perpustakaan |
| **Utama**| RAM (DRAM) | 8GB – 128GB | ~60–80 nanodetik | Berjalan ke toko di ujung jalan |
| **Penyimpanan** | SSD NVMe | 500GB – 4TB | ~10.000–50.000 ns (10–50 \(\mu\text{s}\)) | Berkendara ke kota berikutnya |
| **Penyimpanan** | Memutar HDD | 1 TB – 20 TB | ~5.000.000 ns (5 mdtk) | Terbang melintasi negara |

```mermaid
graph TD
    Reg["L0: Registers (Fastest, Smallest, ~1 KB)"] --> L1["L1 Cache (~64 KB)"]
    L1 --> L2["L2 Cache (~1 MB)"]
    L2 --> L3["L3 Cache (~32 MB)"]
    L3 --> RAM["Main RAM (DRAM, Volatile, 8-64 GB)"]
    RAM --> SSD["NVMe SSD (Persistent, 1-4 TB)"]
    SSD --> HDD["HDD / Cold Backup (Slowest, Largest, 10+ TB)"]

    style Reg fill:#171C24,stroke:#6366F1,stroke-width:2px,color:#E6EAF0
    style L1 fill:#171C24,stroke:#6366F1,stroke-width:1px,color:#E6EAF0
    style L2 fill:#171C24,stroke:#6366F1,stroke-width:1px,color:#E6EAF0
    style L3 fill:#171C24,stroke:#6366F1,stroke-width:1px,color:#E6EAF0
    style RAM fill:#171C24,stroke:#10B981,stroke-width:2px,color:#E6EAF0
    style SSD fill:#171C24,stroke:#F59E0B,stroke-width:2px,color:#E6EAF0
    style HDD fill:#171C24,stroke:#A1AAB8,stroke-width:1px,color:#E6EAF0
```


### 4. Penyimpanan Volatil vs. Non-Volatil
- **Volatile (RAM, Cache, Register)**: Membutuhkan daya listrik yang konstan untuk mempertahankan status bit. Saat komputer dimatikan, semua data hilang.
- **Non-Volatile (NVMe, SSD, Flash ROM, HDD)**: Menggunakan perangkap muatan fisik atau orientasi magnetik yang tetap utuh tanpa listrik.

### 5. Demonstrasi Langsung: Memeriksa Memori Sistem

```bash
# Display RAM and swap capacity in human-readable megabytes/gigabytes
free -h
```

Penjelasan keluaran:
- `total`: Total RAM fisik yang terdeteksi oleh kernel.
- `used`: RAM saat ini ditempati oleh data proses aktif.
- `free`: RAM yang tidak terisi sama sekali tidak tersentuh.
- `buff/cache`: RAM yang digunakan oleh kernel Linux untuk menyimpan file dari disk (membuat pembacaan seketika). Jika aplikasi memerlukan memori, kernel segera melepaskan cache ini.
- `available`: Jumlah sebenarnya RAM yang tersedia untuk aplikasi baru tanpa pertukaran.

---

## Unit 1.4: Firmware, Booting, dan Cara Eksekusi Program

### 1. Masalah Booting "Ayam-dan-Telur".
Saat komputer dihidupkan, RAM benar-benar kosong. CPU hanya mengetahui cara mengambil instruksi dari alamat memori. Tetapi jika RAM tidak memiliki kode di dalamnya, bagaimana komputer dapat menyala?

### 2. Solusinya : Firmware (BIOS/UEFI)
Motherboard berisi chip memori non-volatil kecil (EEPROM atau SPI Flash) yang telah di-flash di pabrik dengan perangkat lunak startup tingkat rendah yang disebut **firmware**:
- Secara historis dikenal sebagai **BIOS** (Basic Input/Output System).
- Sistem modern menggunakan **UEFI** (Unified Extensible Firmware Interface), mendukung disk yang lebih besar, tanda tangan boot aman, dan driver modular.

### 3. Urutan Booting Lengkap

```mermaid
sequenceDiagram
    autonumber
    participant PWR as Power Supply
    participant FW as Firmware (UEFI/BIOS)
    participant BL as Bootloader (GRUB)
    participant KERN as Linux Kernel
    participant INIT as Init Process (systemd)

    PWR->>FW: Power Good signal applied; CPU resets PC to firmware entry address
    Note over FW: POST (Power-On Self Test): Checks RAM, CPU, video, disks
    FW->>BL: Reads EFI System Partition (ESP) and hands control to GRUB
    Note over BL: Displays boot menu, loads vmlinuz & initramfs into RAM
    BL->>KERN: Jumps execution to Linux kernel entry point
    Note over KERN: Initializes drivers, mounts root filesystem (/)
    KERN->>INIT: Spawns PID 1 (/sbin/init -> systemd)
    Note over INIT: Starts network, SSH, display manager, login shell
```


### 4. Bagaimana Sebenarnya File yang Dapat Dieksekusi Dijalankan
Saat Anda mengetik `./myprogram` di terminal:
1. Shell mengeluarkan panggilan sistem `execve` yang meminta kernel untuk menjalankan file.
2. Kernel memverifikasi izin eksekusi (`+x`) dan memeriksa header file (misalnya, format ELF atau shebang `#!/bin/bash`).
3. Kernel mengalokasikan ruang alamat virtual baru dan memuat kode program dan data dari disk ke dalam RAM.
4. Kernel menyetel penunjuk instruksi CPU ke titik masuk program (`_start`).
5. CPU mulai menjalankan instruksi program melalui siklus Fetch-Decode-Execute.

---

## Unit 1.5: Sintesis Tahap 1 & Langkah Selanjutnya

Anda sekarang mengerti:
- Bagaimana **transistor** membuat **bit**, dikelompokkan menjadi **byte**.
- Bagaimana notasi posisi biner diubah langsung menjadi angka, huruf, dan instruksi.
- Struktur internal **CPU** (ALU, CU, Register) dan **siklus Fetch-Decode-Execute**.
- **Hierarki memori** dan alasan RAM mudah berubah sementara SSD bersifat persisten.
- Perjalanan dari penyalaan (UEFI POST) melalui GRUB, kernel init, hingga eksekusi pengguna.

Anda sekarang siap untuk memahami bagaimana sistem operasi mengoordinasikan semua komponen perangkat keras ini.

Lanjutkan ke **[Tahap 2: Sistem Operasi dan Entri Linux](stage-02-os-and-linux-entry.md)**.
