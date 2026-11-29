---
i18n:
  source_hash: 6c0a1a6a6ea1
---

# Tahap 0: Literasi Digital dan Komputer
## Perjalanan Manusia dari Jari Menuju Silikon

**Prasyarat**: Tidak ada. Tidak diasumsikan memiliki pengetahuan teknis sebelumnya.  
**Tujuan**: Menemukan apa sebenarnya komputer itu, menjelajahi silsilah historis berkas dan sistem operasi, bercakap-cakap dengan mesin melalui terminal, menyunting teks polos menggunakan `nano`, dan menumbuhkan kebiasaan keselamatan digital yang mendasar.  
**Tahap Berikutnya**: [Tahap 1: Fondasi Komputasi](stage-01-computing-foundations.md) · **Referensi**: [Glosarium Teknis Progresif](progressive-glossary.md)

---

## 1. Kebutuhan Manusia untuk Menghitung: Mengapa Mesin Ini Ada

Sebelum kita menyentuh papan ketik atau menatap layar kaca, kita harus mengajukan pertanyaan yang jujur: **Mengapa manusia menciptakan komputer sejak awal?**

Selama ribuan tahun, berhitung adalah pekerjaan fisik yang lambat dan melelahkan. Jika seorang pedagang kuno ingin mencatat karung gandum, mereka menghitung dengan jari tangan. Ketika jumlahnya melampaui sepuluh jari, mereka menggeser kerikil di atas alur tanah liat—alat yang oleh bangsa Romawi disebut *abakus* (berasal dari bahasa Latin *calculus*, yang berarti batu kerikil kecil untuk berhitung, asal kata modern kita *kalkulasi*).

Menjelang abad ke-18 dan ke-19, peradaban manusia sangat bergantung pada buku-buku tebal berisi angka: tabel logaritma, peta astronomi bagi kapten kapal yang mengarungi samudra lepas, dan tabel lintasan artileri bagi tentara. Menghasilkan buku-buku ini membutuhkan kelompok pekerja manusia yang jabatan profesinya secara resmi disebut **"komputer"** (*computer*).

Komputer pada masa itu bukanlah benda di atas meja; komputer adalah manusia yang duduk di ruangan dingin beralaskan tinta dan perkamen, menambah dan mengurang selama dua belas jam sehari.

Karena manusia bisa lelah, teralihkan, dan bosan, para komputer manusia ini kerap berbuat salah. Dalam navigasi maritim, satu angka yang salah cetak dalam tabel jarak bulan dapat menyebabkan nakhoda salah menghitung garis bujur dan menabrak karang karam di tengah malam. Pada tahun 1821, matematikawan Inggris Charles Babbage sedang memeriksa setumpuk tabel astronomi yang penuh kekeliruan fatal ketika ia berseru dengan putus asa kepada rekannya John Herschel:

> *"Demi Tuhan, aku berharap perhitungan-perhitungan ini dapat dikerjakan dengan tenaga uap!"*

Babbage menghabiskan sisa hidupnya merancang mesin roda gigi mekanis raksasa—*Difference Engine* dan *Analytical Engine*—berusaha menggantikan aritmatika manusia yang rentan salah dengan kepastian roda gigi dan tuas logam.

Komputer yang Anda gunakan saat ini adalah keturunan intelektual langsung dari kebutuhan mendesak tersebut: **membangun instrumen fisik yang menjalankan aturan logika presisi tanpa kelelahan, tanpa distorsi, dan tanpa kesalahan manusia.**

---

## 2. Bahasa yang Hidup: Etimologi dan Genealogi Teknologis

Setiap kata dalam dunia komputasi membawa memori tentang bagaimana manusia memecahkan masalah fisik. Ketika kita mempelajari dari mana nama-nama ini berasal, komputasi berhenti terasa seperti sihir yang rumit dan mulai masuk akal secara intuitif.

### Digital: Sepuluh Jari Tangan
Kata **digital** berasal dari bahasa Latin **_digitus_**, yang berarti "jari tangan" atau "jari kaki." Karena manusia memiliki sepuluh jari, nenek moyang kita berhitung dalam kelompok sepuluh. Yang lebih mendasar, berhitung dengan jari bersifat *diskret*: Anda dapat mengangkat tiga jari atau empat jari, tetapi Anda tidak dapat mengangkat tiga setengah jari fisik.

Sistem **digital** adalah sistem yang merepresentasikan informasi menggunakan langkah-langkah yang terpisah, nyata, dan dapat dihitung (seperti angka atau sakelar), berbeda dengan sistem **analog**, yang merepresentasikan informasi sebagai gelombang fisik yang mulus dan berkesinambungan (seperti air raksa yang memuai pada termometer, atau jarum yang menggetarkan piringan hitam).

### Hardware dan Software: Pandai Besi dan Sang Hantu
Selama berabad-abad dalam bahasa Inggris, **hardware** hanya memiliki satu arti: barang-barang logam fisik yang dijual oleh pandai besi—panci besi berat, tapal kuda, gembok, engsel, dan paku baja. Ketika para insinyur membangun kalkulator elektronik raksasa pertama pada tahun 1940-an, yang dipenuhi bermil-mil kawat tembaga, sasis baja berat, dan tabung vakum yang menyala panas, mereka secara alami menyebut benda-benda fisik yang tak dapat dipindahkan ini sebagai "hardware" (perangkat keras).

Pada tahun 1958, pakar statistik Amerika John Tukey menerbitkan tulisan dalam *American Mathematical Monthly* yang memunculkan pelesetan yang disengaja: **software** (perangkat lunak). Jika mesin besi yang berat itu *hard* (keras), maka instruksi tak kasatmata yang dapat diubah-ubah dan memberi tahu mesin apa yang harus dilakukan adalah *soft* (lunak). Anda tidak bisa menjatuhkan software ke kaki Anda hingga jari Anda patah. Anda dapat menulis ulang software dalam satu detik tanpa perlu menyalakan tungku pandai besi.

Hardware adalah orkestra fisik; software adalah lembaran partitur musik yang ditulis di atas kertas. Alat musik tidak bersuara tanpa partitur; partitur hanyalah tinta bisu tanpa alat musik.

### Siklus IPOS: Pola Universal Komputasi
Setiap komputer yang pernah dibangun—mulai dari alat tenun Jacquard tahun 1804 yang membaca kartu kayu berlubang, hingga ENIAC tahun 1945 seukuran ruangan yang menghitung kurva peluru, hingga ponsel pintar di saku Anda, hingga server bernilai miliaran rupiah di pusat data cloud—menjalankan empat tindakan mendasar dalam siklus yang tak pernah putus:

```mermaid
flowchart LR
    I["1. Input<br/>(Sensors, Keys, Network Packets)"] --> P["2. Processing<br/>(CPU executing instructions)"]
    P --> O["3. Output<br/>(Pixels, Sound, Motors, Network)"]
    P <--> S["4. Storage<br/>(Flash Memory, Disks, Tapes)"]

    style I fill:#171C24,stroke:#6366F1,stroke-width:2px,color:#E6EAF0
    style P fill:#171C24,stroke:#10B981,stroke-width:2px,color:#E6EAF0
    style O fill:#171C24,stroke:#6366F1,stroke-width:2px,color:#E6EAF0
    style S fill:#171C24,stroke:#F59E0B,stroke-width:2px,color:#E6EAF0
```

1. **Input (Masukan)**: Mesin menerima rangsangan dari dunia luar. Tegangan listrik berubah ketika Anda menekan tombol, foton mengenai sensor kamera, atau gelombang elektromagnetik menyentuh antena.
2. **Processing (Pemrosesan)**: Prosesor pusat memanipulasi sinyal listrik tersebut sesuai dengan rangkaian aturan logika yang ketat.
3. **Output (Keluaran)**: Prosesor menghasilkan dampak yang dapat diamati di dunia fisik. Ia menyalakan sub-piksel pada layar, menggetarkan kerucut speaker, atau memancarkan pulsa listrik melalui kabel tembaga.
4. **Storage (Penyimpanan)**: Karena listrik bersifat fana dan ruang kerja sementara (RAM) langsung kosong saat daya terputus, mesin menuliskan pola ke media fisik yang bertahan dalam kegelapan (butiran magnetik atau muatan listrik yang terperangkap).

---

## 3. Lemari Arsip: Berkas, Direktori, dan Sistem Operasi

### Benang Pengikat Memori: Apa Itu Berkas (*File*)?
Di Inggris dan Prancis abad pertengahan, juru tulis kerajaan harus mengelola ribuan petisi warga, tanda terima pajak, dan akta tanah. Agar lembaran kertas tidak terbang tertiup angin di aula batu yang dingin, juru tulis menusuk setiap perkamen dengan jarum besi dan merangkainya pada seutas benang panjang yang tergantung.

Dalam bahasa Latin, seutas benang disebut **_filum_**. Dari benang Latin inilah lahir kata Prancis Kuno *file*—yang secara harfiah berarti sebaris dokumen yang diikat pada seutas benang. Ketika juru tulis perlu memeriksa dokumen lama, mereka menariknya di sepanjang benang tersebut.

Ketika ilmuwan komputer abad kedua puluh membutuhkan istilah untuk rangkaian bita diskret bernama yang disimpan pada pita magnetik atau piringan berputar, mereka mewarisi kata juru tulis kuno ini: **file** (dalam bahasa Indonesia dipadankan sebagai **berkas**).

Berkas tidak lain adalah seutas pita bita yang diberi nama dan disimpan di media fisik.

### Map Manila: Direktori (*Directory*)
Ketika tumpukan kertas bertambah menjadi ratusan ribu lembar, juru tulis meletakkan lembaran yang berhubungan ke dalam lipatan kertas manila tebal yang disebut **map** (*folder*), dan menyusun map-map tersebut secara sistematis di dalam lemari laci kayu yang disebut **lemari arsip** (*filing cabinet*).

Dalam komputasi, kita sering menyebutnya **folder**, tetapi nama rekayasa resminya adalah **direktori** (*directory*, dari bahasa Latin *dirigere*, yang berarti "membimbing atau menata dalam jalur lurus").

Direktori sebenarnya bukan kotak fisik; direktori adalah sebuah buku besar penunjuk—berkas khusus yang tugasnya hanya mencatat indeks nama dan menunjuk di mana letak fisik masing-masing berkas pada piringan penyimpanan.

### Pohon Linux: Akar Tunggal Semesta (`/`)
Dalam sistem Windows, ruang penyimpanan dibagi-bagi ke dalam huruf-huruf kandar yang terpisah mewakili partisi fisik: `C:\`, `D:\`, `E:\`.

Dalam tradisi Linux dan Unix, tidak ada huruf kandar (*drive letters*). Segala sesuatu di seluruh sistem berasal dari satu pohon terbalik yang agung, yang pangkalnya disebut **root** (akar), dilambangkan dengan sebuah garis miring tunggal: **`/`**.

```text
/ (The Root of the Universe)
├── bin/          (Essential binary executable tools)
├── etc/          (Editable text configurations — the machine's control knobs)
├── home/         (The personal rooms of the human users)
│   └── student/  (Your personal sanctum, represented by the tilde: ~)
│       ├── Desktop/
│       ├── Documents/
│       │   └── notes.txt
│       └── Downloads/
└── var/          (Variable data that changes constantly: logs, mail, spool)
```

- **`/` (Root / Akar)**: Pangkal dari semua jalur. Setiap kandar, diska lepas USB, folder jaringan, atau antarmuka kernel dipasang (*mounted*) di suatu tempat sebagai cabang pada pohon tunggal ini.
- **`~` (Tilde)**: Direktori beranda pribadi Anda. Pada papan ketik terminal Unix kuno (khususnya Lear Siegler ADM-3A tahun 1975), simbol `~` terletak persis pada tombol fisik yang sama dengan kata `HOME`. Para pemrogram Unix menggunakan `~` sebagai singkatan yang ramah untuk direktori beranda mereka (`/home/username`), sebuah konvensi yang bertahan hingga hari ini.
- **Teks Polos (*Plain Text*) vs. Teks Kaya (*Rich Text*)**: Dalam dunia rekayasa sistem, kita menghindari format `.docx` atau teks berformat untuk konfigurasi mesin. Dokumen Word dipenuhi kode biner tak kasatmata yang mengatur gaya, font, dan metadata tersembunyi. **Teks polos** (`.txt`, `.conf`, `.sh`, `.yml`) tidak berisi apa pun selain karakter murni. Jika Anda mengetik huruf `A`, tepat satu bita bernilai `A` yang ditulis ke media penyimpanan. Transparansi mutlak inilah yang membuat seluruh infrastruktur internet dunia dikonfigurasi menggunakan teks polos.

---

## 4. Terminal: Bercakap-cakap dengan Shell

### Warisan Teletype
Mengapa para insinyur sistem menghabiskan hari-hari mereka mengetik di jendela hitam berisi teks polos padahal antarmuka grafis (tetikus, layar sentuh, jendela berwarna) telah tersedia luas?

Jawabannya terletak pada sejarah dan presisi kendali. Pada tahun 1960-an, sebelum monitor komputer diciptakan, manusia berinteraksi dengan komputer utama (*mainframe*) melalui kabel telegraf listrik menggunakan mesin tik elektromekanis yang disebut **Teletype** (atau **TTY**). Anda menekan tombol pada mesin tik tersebut, pulsa listrik merambat di sepanjang kawat tembaga, dan komputer di ujung sana menggerakkan solenoida untuk menghantamkan huruf logam melalui pita tinta ke atas kertas gulung.

Perangkat fisik di ujung kawat telegraf itu disebut **terminal** (dari bahasa Latin *terminus*, yang berarti "titik akhir, tapal batas, atau ujung").

Hari ini, Anda tidak lagi memiliki mesin tik elektromekanis berlumuran oli di atas meja kerja. Anda memiliki program perangkat lunak yang mengemulasikan perilakunya di layar Anda—sebuah **terminal emulator**.

Terminal bukanlah peninggalan purba; terminal adalah cara paling ekspresif, dapat digabungkan (*composable*), dan paling presisi untuk memerintah sistem operasi. Dengan tetikus, Anda hanya bisa mengklik tombol yang telah diantisipasi oleh perancang antarmuka. Dengan perintah teks, Anda dapat menggabungkan ribuan alat perkakas khusus menjadi pipa pemrosesan data, mengotomatiskan tugas di sepuluh ribu server jarak jauh sekaligus, dan memeriksa kondisi internal kernel dengan kejelasan mikroskopis.

### Anatomi Baris Perintah (*Prompt*)
Ketika Anda membuka terminal, Anda disambut oleh sebaris teks yang disebut **prompt**:

```text
student@ubuntu:~$ 
```

Baris ini bukanlah hiasan. Ini adalah shell yang memperkenalkan diri dan melaporkan kenyataan fisiknya:

```text
 student    @    ubuntu    :    ~    $
 ───────   ───   ──────   ───  ───  ───
    │       │       │      │    │    │
    │       │       │      │    │    └── Privilege marker ($ = normal user, # = root administrator)
    │       │       │      │    └─────── Current working directory (~ = /home/student)
    │       │       │      └──────────── Colon delimiter
    │       │       └─────────────────── Hostname (the network name of this computer)
    │       └─────────────────────────── "At" separator
    └─────────────────────────────────── Username (who you are in this session)
```

Kotak atau garis berkedip di ujungnya adalah **kursor**, yang menunggu perintah Anda.

### Baris Perintah sebagai Dialek yang Hidup
Sebuah perintah bukanlah mantra sihir yang harus dihafal membabi buta. Perintah adalah kalimat yang memiliki tata bahasa:

$$\text{executable}\quad\text{[opsi/flag]}\quad\text{[argumen]}$$

Mari kita bedah tiga perkakas penting yang digunakan setiap pemula:

#### 1. `pwd` — Di Mana Saya Berdiri?
- **Executable**: `pwd` merupakan singkatan dari **Print Working Directory** (Cetak Direktori Kerja).
- **Aksi**: Meminta kernel sistem operasi untuk melaporkan jalur persis direktori tempat proses shell Anda sedang berpijak saat ini.
- **Keluaran**: `/home/student`

#### 2. `nano` — Penyunting Teks Terminal yang Bersahabat
Pada tahun 1989, Universitas Washington membuat program email bernama Pine, yang menyertakan penyunting teks sederhana bernama `pico` (dinamai dari awalan metrik $10^{-12}$). Karena `pico` bukanlah perangkat lunak sumber terbuka yang bebas, Chris Allegretta menulis pengganti gratisnya pada tahun 1999 dan menamainya `tip` ("TIP Isn't Pico"). Ia segera mengganti namanya menjadi **`nano`** (dari awalan SI $10^{-9}$, secara jenaka menunjukkan bahwa program ini seribu kali lebih besar daripada `pico`).

Untuk menyunting atau membuat berkas:
```bash
nano journey.txt
```
- **`nano`**: Program executable yang dijalankan.
- **`journey.txt`**: Operan—nama berkas yang akan dibuka atau dibuat di direktori aktif Anda.

Di dalam `nano`, perhatikan dua baris terbawah. Anda akan melihat simbol seperti:
```text
^O WriteOut     ^X Exit
```
Simbol tanda sisip **`^`** (*caret*) adalah notasi terminal untuk tombol **`Ctrl`** (*Control*):
- **`Ctrl+O` (`^O`)**: "Write Out" (Tulis Keluar)—menginstruksikan `nano` untuk mengalirkan penyangga teks dari memori sementara ke penyimpanan fisik diska. Program meminta konfirmasi nama berkas; Anda menekan `Enter` untuk menyetujuinya.
- **`Ctrl+X` (`^X`)**: "Exit" (Keluar)—menghentikan proses penyunting dan mengembalikan kendali terminal ke prompt shell Anda.

#### 3. `cat` — Penyambung Rantai Kuno
Setelah Anda keluar dari `nano`, bagaimana cara membaca berkas Anda tanpa membuka penyunting interaktif?
```bash
cat journey.txt
```
- **Executable**: `cat` adalah kependekan dari **concatenate** (dari bahasa Latin *concatenare*, "menyambungkan bersama seperti rantai").
- **Tujuan bahasa**: Desain asli Unix-nya adalah mengambil beberapa berkas dan menyambungkannya ujung-ke-ujung (`cat file1 file2 > combined`). Ketika hanya diberi satu berkas, ia sekadar membaca aliran bita dan memancarkannya langsung ke layar terminal Anda.

---

## 5. Prinsip Pertama Keselamatan Digital

Keamanan fisik di dunia nyata bertumpu pada penghalang fisik yang nyata: gerendel pintu berat, jeruji besi, dan pintu terkunci. Dalam sistem digital, segala sesuatu adalah listrik tak kasatmata dan izin perangkat lunak.

Para insinyur harus menanamkan empat prinsip dasar ini sejak Hari Pertama:

1. **Autentikasi Adalah Bukti Identitas**: Kata *otentik* berasal dari bahasa Yunani *authentikos*, yang berarti "asli, sejati, sah." Kata sandi, kunci kriptografi, dan biometrik adalah mekanisme untuk membuktikan kepada sistem operasi bahwa manusia yang mengeluarkan perintah adalah pemilik akun yang sah.
2. **Entropi Mengalahkan Kompleksitas**: Kata sandi seperti `Tr0ub4dor&3` pendek dan sulit diingat oleh manusia, namun sangat mudah ditebak oleh kartu grafis modern menggunakan kamus otomatis. Frasa sandi yang terdiri dari empat kata acak yang tidak berhubungan—seperti `correct-horse-battery-staple`—memiliki **entropi** (keacakan) yang tinggi, menjadikannya secara matematis mustahil dibobol secara paksa (*brute-force*) namun sangat mudah divisualisasikan oleh pikiran manusia.
3. **Aturan 3-2-1 untuk Pelestarian Data**: Perangkat keras adalah materi fisik; materi fisik mengalami penuaan, kepanasan, dan kerusakan. Sel memori SSD pada akhirnya akan kehilangan muatannya; laptop pada akhirnya bisa jatuh atau terkena tumpahan air. Insinyur profesional tidak pernah mengandalkan keberuntungan. Mereka mematuhi **aturan cadangan 3-2-1**:
   - **3** salinan total data penting,
   - pada **2** jenis media fisik yang berbeda (misalnya diska NVMe lokal dan diska lepas USB eksternal atau NAS),
   - dengan **1** salinan disimpan secara fisik di lokasi lain (*off-site* atau di cloud) untuk selamat dari kebakaran, pencurian, atau bencana banjir.
4. **Jangan Pernah Mengeksekusi Apa yang Tidak Dapat Anda Jelaskan**: Di terminal, mengetik `sudo` memberikan kekuasaan administratif mutlak tanpa batas atas setiap bita pada diska penyimpanan. Jebakan umum bagi pemula adalah menyalin perintah panjang yang tidak dimengerti dari forum internet—terutama pola seperti:
   ```bash
   # POLA BERBAHAYA: Jangan pernah menjalankan ini secara membabi buta!
   curl -s https://random-site.com/install.sh | bash
   ```
   Perintah ini mengunduh skrip asing melalui internet dan langsung menyuapkannya ke penerjemah shell Anda tanpa memberi Anda kesempatan untuk memeriksa apa yang dilakukannya. Jika Anda tidak dapat menjelaskan setiap opsi dan argumen dalam suatu perintah, berhentilah sejenak, periksa dokumentasinya, dan verifikasi perilakunya terlebih dahulu.

---

## 6. Laboratorium Verifikasi Praktis

Mari kita mantapkan perjalanan ini dengan membuat dan memverifikasi artefak rekayasa pertama Anda di sistem:

### Langkah 1: Temukan Lokasi Fisik Anda
Buka terminal Anda dan ketik:
```bash
pwd
```
Amati jawabannya. Anda sedang berdiri di dalam direktori beranda Anda (`/home/username`).

### Langkah 2: Buat Artefak Pertama Anda
Jalankan `nano` untuk membuat catatan pribadi perjalanan komputasi Anda:
```bash
nano journey.txt
```
Di dalam penyunting, ketikkan:
```text
I am not using a magic box.
I am commanding a machine made of switches, running code written by humans.
My files are threads on a digital loom.
```

### Langkah 3: Simpan ke Penyimpanan Fisik
1. Tekan **`Ctrl+O`** untuk menulis berkas (*write out*).
2. Perhatikan baris terbawah: `File Name to Write: journey.txt`. Tekan **`Enter`** untuk mengonfirmasi.
3. Tekan **`Ctrl+X`** untuk keluar kembali ke prompt shell Anda.

### Langkah 4: Buktikan Kenyataan Fisiknya
Verifikasi bahwa berkas tersebut benar-benar ada di diska, periksa ukurannya, dan baca isinya kembali:
```bash
ls -l journey.txt
cat journey.txt
```

Pada keluaran `ls -l`, perhatikan ukuran bita yang tertera. Setiap karakter yang Anda ketik (termasuk karakter baris baru ketika Anda menekan `Enter`) menempati tepat satu bita fisik penyimpanan. Anda kini telah bertransisi dari penonton teknologi menjadi seorang praktisi yang berkesadaran.

---

## Uji Penguasaan Tahap 0

Sebelum melangkah ke **[Tahap 1: Fondasi Komputasi](stage-01-computing-foundations.md)**, pastikan Anda dapat menjawab pertanyaan-pertanyaan prinsip pertama ini:

1. **Genealogi**: Mengapa manusia pernah disebut sebagai "komputer" selama berabad-abad, dan krisis sejarah apa yang mendorong Charles Babbage merancang mesin hitung mekanis?
2. **Etimologi**: Dari mana kata *digital*, *file*, dan *terminal* berasal secara bahasa, dan bagaimana asal-usul historis tersebut menjelaskan peran teknis modernnya?
3. **Siklus Universal**: Identifikasi komponen Masukan (*Input*), Pemrosesan (*Processing*), Keluaran (*Output*), dan Penyimpanan (*Storage*) pada ponsel pintar modern saat menerima pesan teks.
4. **Topologi Jalur**: Dalam sistem Linux, apa perbedaan mendasar antara tanda garis miring tunggal `/` dan tanda tilde `~`?
5. **Semantik Perintah**: Apa kepanjangan harfiah dari perintah `pwd`, `cat`, dan `nano`, serta apa fungsi tombol `Ctrl` saat berkomunikasi dengan aplikasi terminal?

**Selanjutnya**: [Tahap 1: Fondasi Komputasi →](stage-01-computing-foundations.md)
