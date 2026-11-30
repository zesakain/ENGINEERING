---
i18n:
  source_hash: d93da83f98f9
---

# Tahap 1: Fondasi Komputasi
**Mesin Fisik dan Logis: Dari Elektron Menuju Eksekusi**

**Prasyarat**: [Tahap 0: Literasi Digital dan Komputer](stage-00-digital-computer-literacy.md)  
**Sasaran**: Memahami mesin fisik dan logis komputasi: bit, byte, aritmatika biner, arsitektur CPU, hierarki memori, urutan boot, dan bagaimana instruksi diubah menjadi eksekusi.  
**Tahap Berikutnya**: [Tahap 2: Entri OS & Linux](stage-02-os-and-linux-entry.md) · **Referensi**: [Glosarium Teknis Progresif](progressive-glossary.md)

---

## Cara Mendekati Tahap Ini

Pada Tahap 0, Anda mempelajari bahwa komputer menjalankan resep perangkat lunak menggunakan peralatan dapur perangkat keras. Pada tahap ini, kita membuka kap mesin bersama-sama. Kita melangkah ke ruang mesin untuk menemukan bagaimana listrik mentah berubah menjadi logika, bagaimana memori mempertahankan keadaan melintasi waktu, dan bagaimana keping silikon mengeksekusi miliaran instruksi mikroskopis setiap detik tanpa membuat satu pun kesalahan perhitungan.

Saat Anda mempelajari setiap unit, bayangkan diri Anda duduk di samping seorang insinyur sistem berpengalaman di meja kerja bengkel. Kita tidak menghafal definisi yang steril. Sebaliknya, kita memeriksa kenyataan fisik, menelusuri asal-usul historis dari gagasan-gagasan besar, menurunkan matematika dari prinsip pertama, dan memverifikasi setiap konsep langsung di terminal Linux kita.

---

## Unit 1.1: Bit, Byte, dan Representasi Biner

### 1. Rasa Ingin Tahu: Mengapa Hanya Dua Simbol?
Komputer Anda menyimpan foto beresolusi tinggi, memutar simfoni orkestra, mengingat kata sandi rahasia Anda, dan mengeksekusi miliaran instruksi setiap detik. Namun di balik kompleksitas yang mencengangkan ini, kosakata paling mendasarnya hanya terdiri dari dua simbol: `0` dan `1`.

Mengapa hanya dua? Mengapa tidak sepuluh, mencocokkan sepuluh jari tangan manusia? Dan bagaimana mungkin dua keadaan listrik yang sederhana dan berkedip dapat menggambarkan gambar berwarna, basis data terenkripsi, atau seluruh sistem operasi?

### 2. Batasan Fisik: Dari Fisika Menuju Logika
Untuk membangun komputer elektronik, para insinyur membutuhkan materi fisik yang dapat beralih keadaan pada kecepatan yang sangat tinggi. Mereka menciptakan **transistor**—sakelar elektronik mikroskopis yang diukir dari unsur silikon.

Kawat tembaga di dalam komputer membawa tegangan listrik. Dalam dunia matematika ideal, kita bisa menetapkan sepuluh tingkat tegangan berbeda untuk mewakili angka 0 sampai 9:
- 0.0V = 0, 0.5V = 1, 1.0V = 2, ..., 4.5V = 9.

Namun di dunia fisik yang nyata, kabel mengalami hambatan listrik, perubahan suhu ruangan, interferensi elektromagnetik, dan ketidaksempurnaan pabrikasi. Tegangan yang dimaksudkan bernilai 2.5V dapat merosot ke 2.3V atau melonjak ke 2.7V. Jika perangkat keras Anda mengandalkan ambang batas pecahan yang rapuh ini, mesin Anda akan salah membaca perhitungan setiap kali seseorang menyalakan penyedot debu di ruangan sebelah.

Para insinyur membuat kompromi rekayasa yang brilian: **mengorbankan variasi demi keandalan mutlak**. Daripada membedakan sepuluh rentang tegangan yang rapuh, transistor hanya perlu membedakan dua kondisi ekstrem yang tak mungkin tertukar:
- **Tegangan Rendah** (ground / mendekati 0V): OFF, diwakili secara simbolis sebagai `0`.
- **Tegangan Tinggi** (supply / biasanya 1.2V hingga 3.3V): ON, diwakili secara simbolis sebagai `1`.

Bahkan jika derau listrik menyebabkan sinyal 1.8V berfluktuasi antara 1.6V dan 2.0V, rangkaian penerima tetap tahu tanpa keraguan sedikit pun: *sakelar sedang menyala (ON)*. Dengan membatasi diri pada dua keadaan fisik, komputer digital mencapai keandalan deterministik mutlak melintasi miliaran operasi beruntun.

### 3. Etimologi & Asal-usul Historis: Kelahiran "Bit" dan "Byte"
- **Bit**: Pada tahun 1946, matematikawan dan pakar statistik Amerika **John Wilder Tukey** sedang bekerja di Bell Laboratories. Saat menulis catatan pada sebuah memorandum, ia merasa bosan berulang kali menulis frasa "binary digit". Ia menyingkatnya menjadi **bit** (memadukan **bi**nary digi**t**, mengalahkan alternatif canggung lainnya seperti *bigit* dan *binit*). Dua tahun kemudian, pada tahun 1948, **Claude Shannon** menerbitkan makalah monumentalnya *A Mathematical Theory of Communication*, yang secara resmi mengadopsi kata ciptaan Tukey: *"Pilihan basis logaritmik sesuai dengan pilihan unit untuk mengukur informasi. Jika basis 2 digunakan, unit yang dihasilkan dapat disebut binary digits, atau lebih singkatnya bits, sebuah kata yang disarankan oleh J. W. Tukey."*
- **Byte**: Diciptakan pada Juni 1956 oleh ilmuwan komputer **Werner Buchholz** selama fase awal perancangan superkomputer IBM 7030 Stretch. Buchholz mendeskripsikannya sebagai unit data digital yang ditransmisikan secara paralel atau diproses sebagai satu kesatuan—secara harfiah sejumlah informasi yang dapat "digigit" (*bite*) oleh mesin sekaligus. Ia sengaja mengejanya dengan huruf **'y'** alih-alih *bite* agar kesalahan ketik yang tergesa-gesa atau huruf yang hilang tidak akan pernah secara tidak sengaja bermutasi menjadi *bit*. Meskipun arsitektur awal tahun 1960-an sempat bereksperimen dengan bita 6-bit dan 7-bit untuk rangkaian karakter, peluncuran **IBM System/360 pada tahun 1964** secara permanen menetapkan standar di seluruh dunia: **1 byte = tepat 8 bit**.
- **Komputer**: Berasal dari bahasa Latin awal abad ke-17 (*computare*, "menghitung bersama"), selama lebih dari tiga ratus tahun "komputer" bukanlah mesin elektronik—melainkan **profesi manusia**! Tim komputer manusia, yang sebagian besar terdiri dari perempuan berbakat matematika seperti para astronom wanita di Observatorium Harvard dan pelopor NASA seperti Katherine Johnson, menghitung lintasan balistik dan mekanika orbit yang rumit dengan tangan. Ketika prosesor digital elektronik dibangun pada tahun 1940-an, mesin tersebut mewarisi gelar profesi dari manusia yang pekerjaannya diotomasikannya.

### 4. Literasi Matematika: Kombinatorika dari Prinsip Pertama
Matematika bukanlah hiasan formalitas; matematika adalah bahasa struktur. Mari kita turunkan bagaimana kombinasi muncul dari pilihan biner.

Satu bit memiliki dua kemungkinan status:
\[
0,\ 1
\]

Ketika kita meletakkan dua bit independen berdampingan, setiap status bit pertama dapat berpasangan dengan salah satu dari dua status bit kedua:
\[
00,\ 01,\ 10,\ 11 \implies 2 \times 2 = 2^2 = 4 \text{ states}
\]

Jika kita menambahkan bit ketiga yang independen, keempat pasangan yang ada dapat diawali oleh `0` atau `1`:
\[
000,\ 001,\ 010,\ 011,\ 100,\ 101,\ 110,\ 111 \implies 2 \times 2 \times 2 = 2^3 = 8 \text{ states}
\]

Perhatikan aturan mendasarnya: **setiap kali Anda menambahkan satu bit, Anda melipatgandakan jumlah total pola yang dapat diwakili**. Untuk \(n\) bit independen, jumlah total permutasi berbeda adalah:
\[
\underbrace{2 \times 2 \times \dots \times 2}_{n \text{ factors}} = 2^n
\]

Mari kita bedah ekspresi \(2^8 = 256\):
- **Basis (\(2\))**: Jumlah keadaan berbeda yang tersedia pada setiap posisi individual (alfabet biner kita: \(0\) dan \(1\)).
- **Eksponen (\(8\))**: Jumlah posisi bit yang independen dan berurutan dalam kelompok tersebut.
- **Total (\(256\))**: Jumlah permutasi unik (pola bit) yang dapat dibentuk oleh 8 sakelar.

#### Integer Tanpa Tanda (*Unsigned*) vs. Pola Bit
Keping silikon menyimpan muatan listrik; silikon tidak tahu apa itu angka. Satu bita hanyalah 8 sakelar fisik yang memegang pola seperti `10010110`.

Ketika perangkat lunak memutuskan untuk menginterpretasikan 8 bit ini sebagai **unsigned integer** (bilangan bulat non-negatif):
- Pola terendah adalah `00000000`, yang mewakili nilai numerik \(0\).
- Karena ada \(256\) pola berbeda dan kita mulai menghitung dari \(0\), nilai maksimumnya adalah:
\[
2^8 - 1 = 256 - 1 = 255 \quad (\text{represented as } 11111111_2)
\]
Oleh karena itu, integer tanpa tanda 8-bit mencakup rentang nilai \(0\) hingga \(255\).

Bagaimana jika perangkat lunak memutuskan untuk menginterpretasikan 8 bit yang sama persis sebagai **signed two's-complement integer** (bilangan bulat bertanda)?
- Bit paling kiri (Bit 7, disebut *Most Significant Bit* atau MSB) diberi bobot negatif sebesar \(-2^7 = -128\).
- Tujuh bit sisanya mempertahankan bobot positif.
- Sebanyak 256 pola yang mungkin sekarang mewakili nilai numerik dari \(-128\) hingga \(+127\).

Perangkat kerasnya tidak berubah. Pola bitnya tidak berubah. **Makna adalah interpretasi yang ditetapkan oleh perangkat lunak.**

### 5. Hubungannya dengan Konsep yang Ada: Notasi Posisional Basis-10 vs. Basis-2
Di sekolah dasar, Anda mempelajari notasi desimal posisional (Basis-10):
- Anda menghitung \(0, 1, 2, \ldots, 9\).
- Ketika Anda kehabisan simbol angka yang unik, Anda mengembalikan kolom satuan ke \(0\) dan membawa angka \(1\) ke kolom puluhan: \(10_{10}\).
- Angka \(345\) berarti: \((3 \times 10^2) + (4 \times 10^1) + (5 \times 10^0) = 300 + 40 + 5\).

Biner (Basis-2) bekerja menggunakan logika posisional yang sama persis, tetapi hanya dengan dua simbol angka:
- Anda menghitung \(0, 1\).
- Ketika Anda kehabisan simbol, Anda mengembalikan kolom ke \(0\) dan membawa angka \(1\) ke kolom duaan: \(10_2 = 2_{10}\).
- Setiap langkah ke kiri mewakili perpangkatan dari \(2\) yang meningkat: \(2^0, 2^1, 2^2, 2^3, \dots\)

### 6. Penjelasan Mekanistik: Tabel Evaluasi 8-Bit
Satu byte 8-bit dievaluasi dari kanan ke kiri (bit paling tidak signifikan ke bit paling signifikan):

| Posisi Bit (\(i\)) | 7 | 6 | 5 | 4 | 3 | 2 | 1 | 0 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Pangkat 2 (\(2^i\))** | \(2^7\) | \(2^6\) | \(2^5\) | \(2^4\) | \(2^3\) | \(2^2\) | \(2^1\) | \(2^0\) |
| **Bobot Posisional** | **128** | **64** | **32** | **16** | **8** | **4** | **2** | **1** |

Untuk menghitung nilai desimal dari byte tanpa tanda apa pun, cukup tambahkan bobot posisional dari setiap kolom yang berisi angka `1`.

### 7. Contoh Perhitungan Konkret
Mari kita ubah byte biner `10010110` ke desimal:

\[\begin{aligned}
\text{Value} &= (1 \times 2^7) + (0 \times 2^6) + (0 \times 2^5) + (1 \times 2^4) + (0 \times 2^3) + (1 \times 2^2) + (1 \times 2^1) + (0 \times 2^0) \\
&= (1 \times 128) + (0 \times 64) + (0 \times 32) + (1 \times 16) + (0 \times 8) + (1 \times 4) + (1 \times 2) + (0 \times 1) \\
&= 128 + 0 + 0 + 16 + 0 + 4 + 2 + 0 \\
&= 150
\end{aligned}\]

### 8. Demonstrasi Langsung: Menyelidiki Biner di Python
Buka terminal Anda. Kita dapat menggunakan interpreter Python interaktif sebagai meja kerja matematika yang cepat:

```bash
# Convert decimal 150 to binary representation
python3 -c 'print(bin(150))'
# Output: 0b10010110

# Convert binary string back to decimal
python3 -c 'print(int("10010110", 2))'
# Output: 150
```

### 9. Anatomi Perintah Langkah demi Langkah
- `python3`: Menjalankan biner runtime Python di sistem Anda.
- `-c`: Bendera baris perintah yang menginstruksikan Python: *"Eksekusi string berikut langsung sebagai kode program, lalu keluar."*
- `bin(150)`: Fungsi bawaan Python yang memformat bilangan bulat menjadi string biner yang diawali dengan `0b` (awalan standar pemrograman yang menandakan basis-2).
- `int("...", 2)`: Konstruktor `int()` menerima string dan radiks (basis). Menentukan nilai `2` menginstruksikan parser untuk menafsirkan string berdasarkan aritmatika posisional basis-2, mengembalikan bilangan bulat basis-10.

### 10. Eksperimen Terpandu
Hitung usia Anda atau angka favorit Anda dalam biner:
1. Jalankan `python3 -c 'print(f"Age in binary: {bin(25)}")'` (ganti 25 dengan angka Anda).
2. Tuliskan bobot-bobotnya (128, 64, 32, 16, 8, 4, 2, 1) dan buktikan dengan tangan bahwa \(16 + 8 + 1 = 25\).

### 11. Jebakan Umum & Kehalusan Konsep
- **Tertukar antara bit (\(b\)) dan Byte (\(B\))**: Penyedia layanan internet memasarkan bandwidth jaringan dalam Megabit per detik (**Mbps** atau \(\text{Mb/s}\), huruf kecil \(b\)). Unduhan berkas di browser web menampilkan kecepatan transfer dalam Megabyte per detik (**MB/s**, huruf besar \(B\)). Karena \(1\text{ Byte} = 8\text{ bits}\), sambungan internet broadband 100 Mbps mentransfer berkas pada kecepatan maksimum teoretis:
\[
100 \div 8 = 12.5\text{ MB/s}
\]
- **Mengasumsikan biner hanya untuk angka**: Teks (ASCII/UTF-8), warna piksel (nilai RGB), bentuk gelombang audio, dan instruksi kode mesin yang terkompilasi semuanya adalah urutan bita yang diberi makna berbeda oleh perangkat lunak.

### 12. Verifikasi & Bukti
Mari kita periksa bagaimana komputer menyimpan teks di dalam memori menggunakan Python 3 standar (tersedia secara bawaan pada instalasi Linux modern, tanpa memerlukan alat eksternal atau pipa shell prematur):

```bash
# Inspect the raw hexadecimal bytes representing each character of a string
python3 -c "print('HELLO'.encode('utf-8').hex(' '))"
```
Keluaran:
```text
48 45 4c 4c 4f
```
- `48` heksadesimal = `01001000` biner = \(64 + 8 = 72\) desimal = huruf ASCII `H`.
- `45` heksadesimal = `01000101` biner = \(64 + 4 + 1 = 69\) desimal = huruf ASCII `E`.
- `4c` heksadesimal = `01001100` biner = \(64 + 8 + 4 = 76\) desimal = huruf ASCII `L`.
- `4f` heksadesimal = `01001111` biner = \(64 + 8 + 4 + 2 + 1 = 79\) desimal = huruf ASCII `O`.

*(Catatan: Jika utilitas heksa opsional `xxd` terpasang di sistem Anda via `sudo apt install xxd`, menjalankan `echo -n "HELLO" | xxd` menampilkan tampilan kolom heksadesimal dan ASCII gabungan. Menggunakan Python memungkinkan inspeksi bita tanpa dependensi tambahan di mana pun.)*

### 13. Penerapan Rekayasa Praktis
Dalam rekayasa sistem, aritmatika biner adalah dasar dari subnetting IP (`/24`, `/28`), izin berkas Linux (`chmod 755`), flag paket TCP (`SYN`, `ACK`, `FIN`), dan konfigurasi register perangkat keras.

### 14. Pemeriksaan Penguasaan
1. Berapa nilai desimal yang diwakili oleh biner `00101011`? *(Jawaban: \(32 + 8 + 2 + 1 = 43\))*
2. Berapa banyak nilai berbeda yang dapat disimpan dalam 16 bit (2 byte)? *(Jawaban: \(2^{16} = 65{,}536\))*

---

## Unit 1.2: Arsitektur CPU & Siklus Instruksi

### 1. Model Meja Kerja: Sang Koki di Meja Persiapan
Bayangkan seorang koki eksekutif yang bekerja di meja persiapan restoran berkecepatan tinggi:
- Tepat di depan koki terdapat sebuah **talenan kecil** dengan ruang hanya untuk dua bahan masakan sekaligus.
- Di samping talenan terdapat jepitan **tiket pesanan** yang mencantumkan instruksi baris demi baris.
- Di belakang koki terdapat **rak bumbu dan bahan dapur**.
- Di ujung lorong terdapat **kamar pendingin penyimpanan besar** (*walk-in freezer*).

Untuk menyiapkan hidangan, koki tidak berlari menyusuri lorong ke kamar pendingin untuk setiap jumput garam. Koki membaca satu baris pada tiket (*Fetch* / Ambil), memahami resepnya (*Decode* / Terjemahkan), memotong kedua bahan di atas talenan (*Execute* / Eksekusi), dan menyajikannya ke atas piring (*Writeback* / Tulis Balik).

Di dalam komputer Anda, **Central Processing Unit (CPU)** adalah koki eksekutif tersebut:
- **Register** adalah talenan: slot penyimpanan internal mikroskopis dan sangat cepat yang diukir langsung ke dalam inti silikon.
- **Control Unit (CU)** adalah mata dan tangan koki, membaca instruksi dan mengarahkan sinyal listrik.
- **Arithmetic Logic Unit (ALU)** adalah pisau koki, melakukan penambahan, pengurangan, perbandingan bit, dan logika boolean.

### 2. Kenyataan Fisik: Mengapa Kita Butuh Langkah-Langkah Mikroskopis Atomik
Komputer tidak dapat memahami program utuh seperti video game 3D atau browser web sekaligus. Program perangkat lunak apa pun—betapapun rumitnya—dipecah selama kompilasi menjadi jutaan tugas mikroskopis atomik yang dieksekusi secara berurutan pada kecepatan luar biasa (miliaran siklus per detik).

### 3. Etimologi & Komponen Teknis
- **Register**: Dari bahasa Latin Abad Pertengahan *registrum* (buku catatan atau buku besar yang disimpan di dekat tangan untuk pencatatan seketika). Dalam prosesor, register adalah lokasi memori tercepat yang pernah ada, dapat diakses dalam waktu kurang dari setengah nanodetik (< 0.5 nanodetik).
- **ALU (Arithmetic Logic Unit)**: Rangkaian digital yang mengeksekusi aritmatika bilangan bulat (\(+\), \(-\)) dan operasi logika boolean (`AND`, `OR`, `XOR`, `NOT`).
- **Clock Speed (Kecepatan Detak)**: Ritme osilator kuarsa internal CPU, diukur dalam Gigahertz (GHz, miliaran siklus detak listrik per detik).
- **Program Counter (PC)**: Register khusus yang menyimpan alamat memori dari instruksi berikutnya yang sedang menunggu untuk dieksekusi.

### 4. Siklus Instruksi 4-Fase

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

1. **Fetch (Ambil)**: CPU membaca bita instruksi berikutnya dari memori pada alamat yang disimpan di Program Counter (PC).
2. **Decode (Terjemahkan)**: Control Unit menafsirkan kode operasi (*opcode*) biner, menentukan operasi aritmatika atau pemindahan memori apa yang diperlukan.
3. **Execute (Eksekusi)**: ALU menjalankan operasi tersebut (misalnya menjumlahkan dua angka, membandingkan nilai, atau melompat ke alamat memori baru).
4. **Writeback (Tulis Balik)**: Hasil perhitungan ditulis ke dalam register internal CPU atau ditandai untuk dituliskan ke memori.

### 5. Demonstrasi Langsung: Memeriksa Prosesor Anda di Linux
Mari kita periksa perangkat keras CPU sistem Linux kita secara langsung menggunakan utilitas `lscpu`:

```bash
# Display detailed hardware information about the CPU
lscpu
```
Baris-baris kunci yang perlu diamati pada keluaran:
- `Model name`: Merek, mikroarsitektur, dan generasi prosesor.
- `CPU MHz` / `CPU max MHz`: Frekuensi detak operasi saat ini dan maksimum.
- `CPU(s)`: Jumlah total inti eksekusi logis yang tersedia untuk kernel Linux.
- `L1d cache`, `L1i cache`, `L2 cache`, `L3 cache`: Kapasitas memori cache perangkat keras yang dibangun langsung di atas lempengan prosesor.

---

## Unit 1.3: Hierarki Memori (Dari Register ke Penyimpanan Persisten)

### 1. Dilema Insinyur: Kecepatan vs. Biaya vs. Fisika
Mengapa komputer tidak menggunakan satu wadah memori raksasa yang berkapasitas tak terbatas dan secepat kilat untuk segalanya? Mengapa kita harus mengelola register, cache L1, cache L2, cache L3, RAM, dan SSD?

Jawabannya ditentukan oleh hukum fisika semikonduktor yang tidak dapat dihindari:
1. **Kecepatan Cahaya dalam Tembaga & Silikon**: Sinyal listrik merambat melalui jalur sirkuit pada kecepatan sekitar \(20\text{ cm/ns}\) (sekitar dua pertiga kecepatan cahaya dalam ruang hampa). Pada frekuensi detak CPU 4 GHz, satu siklus detak hanya berlangsung selama \(0.25\text{ nanodetik}\). Dalam detak sesingkat itu, listrik hanya dapat menempuh jarak sekitar 5 sentimeter! Memori apa pun yang terletak lebih jauh dari jarak tersebut secara fisik tidak mungkin merespons dalam satu siklus detak.
2. **Kompleksitas Transistor & Panas**: Memori ultra-cepat (Static RAM atau SRAM, digunakan pada cache) membutuhkan 6 transistor untuk setiap bit data. Rangkaian ini menghasilkan panas yang besar dan menghabiskan milimeter persegi yang sangat berharga pada lempengan silikon CPU. Penyimpanan massal yang murah (DRAM dan NAND Flash) menggunakan 1 transistor atau kapasitor per bit, memungkinkan kerapatan yang sangat tinggi dengan biaya murah, namun dengan mengorbankan kecepatan.

### 2. Analogi Latensi Skala Manusia
Latensi komputer diukur dalam nanodetik—angka yang sangat kecil sehingga otak manusia tidak dapat memahaminya secara intuitif. Untuk menjembatani jurang pemahaman ini, para insinyur menykalakan 1 nanodetik (satu siklus CPU) menjadi **1 detik waktu manusia**:

| Level | Komponen Perangkat Keras | Latensi Nyata | Ekuivalen Skala Manusia | Analogi Fisik |
| :--- | :--- | :--- | :--- | :--- |
| **L0** | Register CPU | ~0.5 ns | 0.5 detik | Mengambil pulpen yang sudah ada di tangan Anda |
| **L1** | Cache L1 (Per Inti) | ~1.0 ns | 1.0 detik | Melirik buku catatan di atas meja kerja Anda |
| **L2** | Cache L2 (Per Inti) | ~3–4 ns | 3–4 detik | Meraih buku di rak persis di belakang Anda |
| **L3** | Cache L3 (Bersama) | ~10–20 ns | 15 detik | Berjalan ke perpustakaan di ujung lorong |
| **Utama**| RAM (DRAM) | ~60–80 ns | 1.5 menit | Berjalan ke kedai kopi di ujung jalan |
| **Penyimpanan** | SSD NVMe | ~10,000–50,000 ns (10–50 \(\mu\text{s}\)) | 4–14 jam | Berkendara ke kota lain yang jauh |
| **Penyimpanan** | HDD Piringan Putar | ~5,000,000 ns (5 ms) | 2 bulan | Berlayar mengarungi samudra |

Perhatikan jurang yang luar biasa ini: ketika CPU harus menunggu data dari SSD, ia mengalami penundaan yang setara dengan manusia yang harus menunggu setengah hari alih-alih melirik buku catatan di mejanya!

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

### 3. Keadaan Volatile vs. Non-Volatile
- **Penyimpanan Volatile (Register, Cache, RAM)**: Bergantung pada aliran listrik yang terus-menerus untuk mempertahankan status bit. Matikan sakelar dinding, maka elektron menghilang seketika; setiap bit lenyap dalam sekejap.
- **Penyimpanan Non-Volatile (NVMe, SSD, Flash ROM, HDD)**: Menggunakan perangkap muatan gerbang mengambang fisik atau orientasi domain magnetik. Data tetap terekam selama bertahun-tahun tanpa pasokan daya listrik sama sekali.

### 4. Demonstrasi Langsung: Menyelidiki Memori Sistem dengan `free`
Di Linux, periksa jejak memori sistem operasi Anda yang sedang berjalan:

```bash
# Display RAM and swap capacity in human-readable megabytes/gigabytes
free -h
```
Rincian keluaran:
- `total`: Total RAM fisik yang terdeteksi oleh kernel Linux.
- `used`: RAM yang sedang aktif ditempati oleh program yang berjalan.
- `free`: RAM yang belum dialokasikan dan sama sekali belum tersentuh.
- `buff/cache`: RAM yang digunakan secara cerdas oleh kernel Linux untuk menyimpan cache berkas dari diska. Prinsip rekayasa Linux yang mendasar: *RAM yang tidak terpakai adalah RAM yang terbuang sia-sia*. Jika aplikasi tiba-tiba meminta lebih banyak memori, kernel akan membebaskan cache berkas seketika.
- `available`: Kapasitas aktual yang tersedia untuk memulai aplikasi baru tanpa memaksa memori melakukan *swap* ke diska penyimpanan.

---

## Unit 1.4: Firmware, Booting, dan Bagaimana Program Dijalankan

### 1. Paradoks Bootstrapping
Ketika Anda menekan tombol daya pada komputer Anda, memori fisik RAM berada dalam keadaan kosong melompong. CPU dirancang secara sirkuit hanya untuk melakukan satu hal: mengambil instruksi dari memori dan mengeksekusinya. Namun jika memori tidak memiliki perangkat lunak di dalamnya, bagaimana mesin bisa mulai menyala?

Paradoks ini melahirkan istilah komputasi **booting**, singkatan dari ungkapan kuno berusia berabad-abad **"to pull oneself up by one's own bootstraps"** (mengangkat diri sendiri ke atas dengan menarik tali sepatu bot sendiri)—sebuah tugas mustahil yang dijadikan nyata melalui pentahapan yang cerdas.

### 2. Solusinya: Firmware (BIOS / UEFI)
Papan induk (*motherboard*) berisi keping memori non-volatile khusus berukuran kecil (SPI Flash) yang menyimpan perangkat lunak startup permanen yang disebut **firmware**:
- **Firmware**: Istilah yang diciptakan pada tahun 1967 oleh pelopor komputasi **Ascher Opler** untuk menandai perangkat lunak yang disimpan secara permanen di memori perangkat keras hanya-baca (*read-only*), yang secara konseptual berada di antara perangkat keras (*hardware*) dan perangkat lunak sistem operasi (*software*).
- **BIOS** (Basic Input/Output System): Standar lama yang dibuat pada tahun 1975 untuk komputer mikro generasi awal.
- **UEFI** (Unified Extensible Firmware Interface): Standar modern yang mendukung sistem 64-bit, diska NVMe berkapasitas besar, tanda tangan kriptografis *Secure Boot*, dan modul driver yang fleksibel.

### 3. Urutan Boot Lengkap

```mermaid
sequenceDiagram
    autonumber
    participant PWR as Power Supply
    participant FW as Firmware (UEFI/BIOS)
    participant BL as Bootloader (GRUB)
    participant KERN as Linux Kernel
    participant INIT as Init Process (systemd)

    PWR->>FW: Power Good signal applied; CPU resets PC to firmware entry address
    Note over FW: POST checks RAM, CPU, video, and storage buses
    FW->>BL: Reads EFI System Partition (ESP) and hands control to GRUB
    Note over BL: Displays boot menu, loads vmlinuz and initramfs into RAM
    BL->>KERN: Jumps execution to Linux kernel entry point
    Note over KERN: Initializes drivers, mounts root filesystem (/)
    KERN->>INIT: Spawns PID 1 (/sbin/init -> systemd)
    Note over INIT: Starts network, SSH, display manager, and login shells
```

1. **Daya Diberikan**: Unit catu daya (*power supply*) menstabilkan tegangan dan mengeluarkan sinyal listrik `Power Good` ke motherboard. CPU mereset Program Counter (PC)-nya ke alamat memori perangkat keras tetap yang dipetakan langsung ke keping flash UEFI.
2. **POST (Power-On Self Test)**: Firmware menguji perangkat keras dasar: memverifikasi bahwa CPU berfungsi, mendeteksi modul RAM, menginisialisasi keluaran video, dan menanyakan bus penyimpanan.
3. **Serah Terima Bootloader**: UEFI mencari diska penyimpanan untuk menemukan partisi sistem EFI (ESP), memuat biner bootloader (seperti GRUB, *Grand Unified Bootloader*), dan menyerahkan eksekusi.
4. **Inisialisasi Kernel**: GRUB memuat citra kernel Linux yang terkompresi (`vmlinuz`) dan diska RAM awal (`initramfs`) ke dalam memori, lalu mengalihkan eksekusi langsung ke titik masuk kernel.
5. **Kelahiran Ruang Pengguna (*Userspace*)**: Kernel menginisialisasi driver perangkat keras, memasang sistem berkas akar (`/`), dan meluncurkan proses ruang pengguna pertama: **PID 1** (`/sbin/init`, biasanya `systemd`). Semua layanan berikutnya, daemon jaringan, dan shell terminal Anda adalah anak keturunan dari PID 1!

### 4. Bagaimana Berkas Eksekusi Berjalan di Bawah Linux
Ketika Anda mengetik `./myprogram` di shell Anda dan menekan tombol Enter:
1. Shell mengurai teks Anda, mengidentifikasi jalur berkas eksekusi, dan memanggil panggilan sistem (*system call*) `fork()` atau `clone()` untuk membuat proses anak.
2. Proses anak memanggil `execve("./myprogram", argv, envp)`.
3. Kernel Linux memeriksa header berkas tersebut. Jika diawali dengan bita ajaib (*magic bytes*) `\x7fELF`, kernel mengenalinya sebagai biner **Executable and Linkable Format**; jika diawali dengan `#!` (*shebang*), kernel menjalankan penerjemah skrip yang ditentukan.
4. Kernel membuat ruang alamat virtual yang terisolasi, memetakan segmen kode dan data dari diska ke dalam RAM, menyiapkan stack dan heap baru, serta menginisialisasi register CPU.
5. Terakhir, kernel menyetel register penunjuk instruksi CPU ke titik masuk program (secara konvensional `_start`), mengalihkan prosesor ke mode pengguna tanpa hak istimewa (Ring 3). CPU memulai siklus Fetch-Decode-Execute, dan kode Anda hidup!

---

## Unit 1.5: Sintesis Tahap 1 & Langkah Selanjutnya

Anda telah melintasi seluruh fondasi mekanis komputasi digital:
- **Dari Listrik Menuju Logika**: Bagaimana transistor mengorbankan variasi tegangan demi keandalan biner `0` dan `1` yang kebal terhadap derau.
- **Kombinatorika Informasi**: Mengapa \(n\) bit menciptakan \(2^n\) pola berbeda, mengapa 8 bit menghasilkan 256 keadaan, dan bagaimana perangkat lunak memberikan makna semantik pada muatan listrik mentah.
- **Sang Mesin Inti**: Siklus Fetch-Decode-Execute CPU, dipandu oleh Program Counter dan dipercepat oleh register silikon.
- **Fisika Memori**: Mengapa perambatan sinyal membatasi ukuran cache, dan bagaimana hierarki memori menjembatani nanodetik menuju milidetik.
- **Percikan Kehidupan**: Rantai bootstrapping dari silikon dingin melalui UEFI POST, GRUB, dan kernel Linux hingga PID 1.

Anda sekarang memiliki model mental fundamental yang diperlukan untuk memahami cara kerja sistem operasi.

Lanjutkan ke **[Tahap 2: Sistem Operasi dan Masuk ke Linux](stage-02-os-and-linux-entry.md)**.
