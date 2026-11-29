---
i18n:
  source: foundation/stage-00-digital-computer-literacy.md
  source_hash: 94df718c3271
  status: translated
---

# Tahap 0: Literasi Digital dan Komputer

**Prasyarat**: Tidak ada. Diasumsikan tidak ada pengetahuan teknis sebelumnya.  
**Sasaran**: Memahami apa sebenarnya komputer, cara kerja file dan folder, cara membuka dan menggunakan terminal dengan aman, cara membuat dan mengedit file teks biasa dengan `nano`, dan cara melindungi diri Anda secara digital.  
**Tahap Berikutnya**: [Tahap 1: Fondasi Komputasi](stage-01-computing-foundations.md) · **Referensi**: [Glosarium Teknis Progresif](progressive-glossary.md)

---

## Cara Membaca Tahap Ini

Setiap topik utama dalam tahap ini mengikuti **14 Langkah Urutan Pengajaran Ramah Pemula**. Jangan terburu-buru melewati langkah-langkah awal—langkah-langkah ini membangun gambaran mental yang membuat segalanya menjadi jelas di kemudian hari.

---

## Unit 0.1: Apa Itu Komputer? (Perangkat Keras, Perangkat Lunak, dan IPOS)

### 1. Masalah yang Dikenal
Bayangkan Anda sedang membuat kue dari sebuah resep. Anda memerlukan bahan-bahan (tepung, telur), dapur dengan peralatannya (mangkuk, oven), instruksi tertulis (resep), meja untuk mencampur bahan-bahan, dan dapur untuk menyimpan bahan-bahan sisa. Jika Anda hanya punya resep dan tidak punya oven, tidak ada yang bisa dipanggang. Jika Anda memiliki oven dan tidak memiliki resep, Anda tidak tahu berapa suhu yang harus disetel.

### 2. Mengapa Dibutuhkan
Orang sering memperlakukan komputer seperti kotak hitam ajaib: Anda menekan tombol dan sesuatu muncul di layar. Ketika terjadi kesalahan—program terhenti, file hilang, atau komputer melambat—Anda tidak dapat memperbaikinya jika Anda tidak mengetahui bagian mana yang merupakan "dapur" (bagian fisik) dan bagian mana yang merupakan "resep" (instruksi).

### 3. Bahasa Biasa
Komputer adalah mesin yang mengikuti petunjuk langkah demi langkah untuk mengambil informasi, mengerjakannya, menampilkan atau mengirimkan hasilnya, dan menyimpannya untuk nanti.

- **Bagian fisik yang dapat Anda sentuh** (layar, keyboard, chip di dalam casing) adalah **perangkat keras**.
- **Instruksi tertulis** yang memberi tahu bagian fisik apa yang harus dilakukan (browser web, kalkulator, sistem operasi) adalah **perangkat lunak**.

### 4. Istilah Teknis
- **Perangkat Keras**: Komponen fisik elektronik dan mekanik sistem komputer.
- **Perangkat Lunak**: Program dan data komputer—urutan instruksi yang disimpan secara elektronik yang memberi tahu perangkat keras cara mengoperasikannya.
- **Siklus IPOS (Input → Pemrosesan → Output → Penyimpanan)**: Empat fungsi dasar yang dilakukan setiap komputer.

### 5. Hubungan
Perangkat keras dan perangkat lunak tidak dapat bekerja tanpa satu sama lain:
- **Perangkat Lunak** memberikan perintah.
- **Perangkat Keras** menjalankan perintah tersebut menggunakan listrik.
- Bersama-sama, mereka menjalankan **siklus IPOS** secara terus menerus.

```mermaid
flowchart LR
    I["Input (Keyboard, Mouse, Mic)"] --> P["Processing (CPU)"]
    P --> O["Output (Screen, Speakers, Printer)"]
    P <--> S["Storage (SSD / Hard Drive / USB)"]
```


### 6. Mekanisme
1. **Input**: Anda menekan tombol atau mengklik mouse. Sinyal listrik masuk ke komputer.
2. **Pemrosesan**: **CPU** (Central Processing Unit—kalkulator utama komputer) membaca instruksi perangkat lunak aktif dan memproses masukan Anda.
3. **Output**: Hasilnya dikirim ke perangkat output—misalnya, piksel menyala di monitor Anda.
4. **Penyimpanan**: Jika Anda memilih untuk menyimpan pekerjaan Anda, pekerjaan tersebut akan ditulis ke drive penyimpanan (seperti SSD atau hard drive) sehingga tetap bertahan meskipun daya dimatikan.

### 7. Contoh Konkret
Anda membuka aplikasi kalkulator, ketik `2 + 2`, dan tekan `Enter`:
- **Input**: Menekan `2`, `+`, `2`, dan `Enter` pada keyboard.
- **Pemrosesan**: CPU menjalankan instruksi penambahan perangkat lunak kalkulator.
- **Output**: Monitor menampilkan `4`.
- **Penyimpanan**: Jika Anda menyalin `4` ke dalam catatan dan menyimpannya, catatan tersebut akan disimpan di drive Anda.

### 8. Demonstrasi
Lihatlah komputer atau ponsel yang Anda gunakan saat ini dan kenali keempat bagian secara fisik:
- **Input**: Keyboard, trackpad/mouse, layar sentuh, mikrofon.
- **Memproses**: Di dalam casing laptop/desktop (Anda tidak dapat melihat CPU secara langsung tanpa membuka casing).
- **Output**: Monitor/layar, speaker/headphone.
- **Penyimpanan**: SSD/drive internal (dan flash drive USB apa pun yang terpasang).

### 9. Jelaskan Setiap Bagiannya
- **CPU**: "Otak" yang hanya mengerjakan matematika dan logika sederhana, sangat cepat (miliaran kali per detik).
- **Memori (RAM)** vs. **Penyimpanan (SSD/HDD)**: Bayangkan **RAM** sebagai meja dapur Anda (ruang kerja sementara yang cepat—dikosongkan saat Anda mematikan komputer) dan **Penyimpanan** sebagai dapur Anda (menyimpan barang-barang meskipun listrik dimatikan). Kami akan mempelajarinya secara mendalam di [Tahap 1](stage-01-computing-foundations.md).

### 10. Eksperimen
Cabut mouse Anda (atau matikan trackpad Anda untuk sementara) dan perhatikan bahwa komputer masih berjalan, namun **Input** terbatas pada keyboard. Pasang kembali. Sekarang matikan monitor Anda (atau redupkan kecerahan layar ke nol)—komputer masih **Memproses**, meskipun **Output** tidak terlihat.

### 11. Kesalahan Umum
- **Kesalahan**: Menyebut monitor sebagai "komputer".  
  **Koreksi**: Di desktop, monitor hanyalah layar **Output**. Komputer sebenarnya adalah tower/kotak yang berisi CPU, RAM, dan penyimpanan.
- **Kesalahan**: Membingungkan "internet" dengan "komputer".  
  **Koreksi**: Komputer Anda dapat menjalankan perangkat lunak dan membuka file tersimpan tanpa koneksi internet sama sekali.

### 12. Verifikasi
Tanyakan pada diri Anda: *Jika saya mencabut kabel listrik sebelum menyimpan dokumen, mengapa dokumen tersebut hilang?*  
Karena hanya berada di ruang kerja sementara (RAM) dan belum ditulis ke **Penyimpanan** permanen.

### 13. Aplikasi Kompleks
Setiap server besar di pusat data—yang menjalankan situs web, email, atau penyimpanan cloud—masih mengikuti siklus IPOS yang sama. "Input"-nya berasal dari kabel jaringan, bukan dari keyboard, dan "Output"-nya keluar melalui kabel jaringan.

### 14. Pemeriksaan Penguasaan
1. Berikan dua contoh perangkat keras dan dua contoh perangkat lunak.
2. Telusuri apa yang terjadi dalam siklus IPOS saat Anda mengetik pesan dan mengirimkannya.
3. Mengapa perangkat lunak memerlukan perangkat keras, dan mengapa perangkat keras memerlukan perangkat lunak?

---

## Unit 0.2: Aplikasi vs. Sistem Operasi, File, dan Direktori

### 1. Masalah yang Dikenal
Misalkan Anda memiliki meja kantor fisik dengan ribuan kertas berserakan di mana-mana. Agar tetap teratur, masukkan dokumen terkait ke dalam **folder** (seperti "Kwitansi" dan "Pajak") dan letakkan folder tersebut di dalam **lemari arsip**. Selain itu, jika lima orang berbeda ingin menggunakan printer dan meja yang sama pada saat yang sama, Anda memerlukan **manajer kantor** untuk mengoordinasikan siapa yang mendapatkan printer terlebih dahulu sehingga kertas tidak tertukar.

### 2. Mengapa Dibutuhkan
Komputer menyimpan ratusan ribu data (foto, dokumen, program). Tanpa sistem folder, mustahil menemukan apa pun. Dan tanpa "manajer kantor", dua aplikasi yang mencoba menggunakan layar atau speaker secara bersamaan akan saling bertabrakan.

### 3. Bahasa Biasa
- **file** adalah wadah informasi bernama tunggal (foto, catatan teks, lagu, atau program).
- **direktori** (biasa disebut **folder**) adalah wadah yang menampung file dan folder lainnya.
- **Sistem Operasi (OS)** adalah perangkat lunak utama ("manajer kantor") yang mengontrol semua perangkat keras dan memungkinkan program lain berjalan dengan aman. Contoh: **Linux** (Ubuntu, Debian, Fedora), **Windows**, **macOS**.
- **Aplikasi** (aplikasi) adalah program khusus yang Anda gunakan untuk melakukan tugas tertentu (browser web, editor teks, pemutar musik). Aplikasi berjalan *di atas* Sistem Operasi.

### 4. Istilah Teknis
- **File**: Kumpulan byte bernama yang disimpan di sistem file.
- **Direktori (Folder)**: Entri sistem file khusus yang memetakan nama yang dapat dibaca manusia ke file dan subdirektori, membentuk **pohon hierarki**.
- **Sistem Operasi (OS)**: Perangkat lunak sistem yang mengelola sumber daya perangkat keras, menerapkan izin, dan menyediakan layanan umum untuk aplikasi.
- **Ekstensi File**: Akhiran setelah titik terakhir pada nama file (misalnya, `.txt` di `notes.txt`), yang memberi petunjuk kepada manusia dan program jenis data apa yang ada di dalamnya.

### 5. Hubungan

```
+---------------------------------------------------+
|   Applications (Browser, Text Editor, Terminal)   |
+---------------------------------------------------+
|   Operating System (Linux / Windows / macOS)      |
+---------------------------------------------------+
|   Hardware (CPU, RAM, SSD, Keyboard, Network)     |
+---------------------------------------------------+
```


### 6. Mekanisme
Saat Anda mengklik dua kali file atau meminta aplikasi untuk membuka `notes.txt`, aplikasi tersebut **tidak** langsung memutar disk atau membaca listrik mentah dari SSD. Sebaliknya, aplikasi meminta **Sistem Operasi**: *"Silakan temukan file bernama `notes.txt` di dalam direktori `Documents` dan berikan saya isinya."* OS memeriksa apakah file tersebut ada, memeriksa apakah Anda diizinkan untuk membacanya, mengambil data dari penyimpanan, dan memberikannya ke aplikasi.

### 7. Contoh Konkret
Lihatlah bagaimana folder-folder bersarang di dalam satu sama lain seperti pohon terbalik:

```text
/ (the root of the entire computer)
└── home/
    └── student/          <-- This is your "Home directory" (~)
        ├── Desktop/
        ├── Documents/
        │   └── notes.txt
        └── Downloads/
```


### 8. Demonstrasi
Perhatikan simbol-simbol di pohon itu:
- `/` (garis miring): Pada awalnya, `/` berarti **root**—folder tingkat atas yang berisi semua yang ada di sistem Linux. Di antara nama (seperti `home/student/Documents`), `/` bertindak sebagai **pemisah** yang menunjukkan satu folder berada di dalam folder lain.
- `~` (tilde—garis bergelombang yang biasanya terdapat di sebelah tombol `1` pada keyboard Anda): Di Linux, `~` adalah nama panggilan singkat untuk **direktori home pribadi Anda** (misalnya, `/home/student`).

### 9. Jelaskan Setiap Bagiannya
- **Mengapa `/` dan bukan `\`?** Windows menggunakan garis miring terbalik (`\`) untuk folder (`C:\Users\student`), sedangkan Linux dan macOS menggunakan garis miring ke depan (`/`). Di akademi ini kami menggunakan `/` karena kami mempelajari standar Linux dan internet.
- **Apa itu `.txt`?** Di `notes.txt`, `notes` adalah namanya, `.` (titik) memisahkan nama dari ekstensi, dan `txt` berarti **teks biasa** (hanya huruf, angka, dan tanda baca—tanpa font tebal, tanpa format tersembunyi).
- **Apa itu Teks Biasa vs. Teks Kaya?** File Microsoft Word (`.docx`) adalah *teks kaya* (penuh dengan kode gaya tersembunyi). File `.txt` adalah *teks biasa*—setiap karakter di dalamnya dapat dibaca secara langsung. Insinyur sistem mengonfigurasi hampir semua hal menggunakan file **teks biasa**.

### 10. Eksperimen
Di komputer Anda saat ini (Windows, macOS, atau Linux), buka pengelola file grafis Anda (File Explorer / Finder / Files):
1. Buat folder baru bernama `sea-practice` di dalam folder `Documents` Anda.
2. Lihat bilah jalur di bagian atas jendela untuk melihat rangkaian folder yang mengarah ke `sea-practice`.

### 11. Kesalahan Umum
- **Kesalahan**: Menganggap folder "berisi" data sama seperti file.  
  **Koreksi**: Folder hanyalah pengatur/daftar yang menunjuk ke file dan folder lain.
- **Kesalahan**: Memberi spasi pada nama file saat bekerja dengan alat teknis (mis., `my notes.txt`).  
  **Koreksi**: Dalam bidang teknik, gunakan tanda hubung atau garis bawah (`my-notes.txt` atau `my_notes.txt`). Spasi memerlukan kutipan tambahan di terminal.

### 12. Verifikasi
Periksa folder `Documents` Anda: Anda akan melihat `sea-practice` terdaftar di dalamnya, dan mengkliknya akan menampilkan folder kosong.

### 13. Aplikasi Kompleks
Nanti, saat Anda mengonfigurasi server web atau firewall Linux, Anda akan mengedit file teks biasa di dalam direktori sistem seperti `/etc/nginx/` atau `/etc/nftables.conf`. Memahami akar dan pohon folder `/` sekarang berarti Anda tidak akan pernah merasa tersesat di dalam `/etc/`.

### 14. Pemeriksaan Penguasaan
1. Apa perbedaan Sistem Operasi dan Aplikasi?
2. Di Linux, apa yang dimaksud dengan `/` di awal jalur, dan apa yang dimaksud dengan `~`?
3. Mengapa teknisi sistem menggunakan file teks biasa dan bukan dokumen Word untuk konfigurasi?

---

## Unit 0.3: Keyboard, Desktop, Membuka Terminal, dan Mengedit Teks dengan `nano`

### 1. Masalah yang Dikenal
Mengklik ikon dengan mouse berfungsi dengan baik bila Anda ingin melakukan **satu** hal satu kali. Tapi bayangkan Anda perlu membuat 500 folder, memeriksa mengapa server berhenti bekerja, atau mengkonfigurasi mesin yang bahkan tidak memiliki layar yang terpasang. Mengklik tombol dengan mouse menjadi lambat, melelahkan, atau tidak mungkin.

### 2. Mengapa Dibutuhkan
Untuk mengontrol komputer dengan presisi dan kecepatan—dan untuk mengelola server Linux dari jarak jauh—Anda perlu berbicara dengan komputer menggunakan **teks yang diketik** di **terminal**, dan Anda memerlukan **editor teks terminal** (`nano`) untuk menulis dan mengedit file tanpa memerlukan mouse.

### 3. Bahasa Biasa
- **Terminal** adalah jendela tempat Anda mengetikkan perintah teks ke komputer, dan komputer mengetikkan jawaban teks kepada Anda.
- **`nano`** adalah editor teks sederhana dan ramah bagi pemula yang berjalan *di dalam* jendela terminal. Ini memungkinkan Anda menulis dan menyimpan file teks biasa menggunakan pintasan keyboard.

### 4. Istilah Teknis
- **Terminal Emulator**: Aplikasi grafis yang membuka jendela yang menyediakan antarmuka berbasis teks ke shell.
- **Prompt**: Teks yang dicetak oleh shell menunggu perintah Anda (misalnya: `student@laptop:~$ `).
- **Kunci Pengubah (`Ctrl`)**: Tombol yang ditekan sambil menekan tombol lain untuk memicu pintasan alih-alih mengetik huruf. Ditulis sebagai `Ctrl+O` atau `^O`.

### 5. Hubungan
- **Lingkungan Desktop** Anda (layar grafis dengan ikon dan jendela) meluncurkan aplikasi **Terminal**.
- Di dalam Terminal, Anda menjalankan perintah atau meluncurkan **`nano`** untuk mengedit **file teks biasa** yang disimpan di **direktori**.

### 6. Mekanisme
Saat Anda menekan tombol di dalam terminal, terminal mengirimkan karakter tersebut ke program yang disebut **shell** (yang akan kita pelajari secara mendalam di [Tahap 2](stage-02-os-and-linux-entry.md)). Saat Anda menekan `Enter` (juga diberi label `Return` pada beberapa keyboard), Anda memberi tahu komputer: *"Saya sudah selesai mengetik baris ini—jalankan sekarang."*

### 7. Contoh Konkret
Berikut adalah tampilan terminal prompt Linux pada umumnya:

```text
student@ubuntu:~$ 
```


Jangan terintimidasi oleh simbol-simbol itu! Setiap karakter memiliki arti sederhana:
- `student` — **nama pengguna** Anda (siapa yang login).
- `@` — Diucapkan "di". Pisahkan nama pengguna Anda dari nama komputer.
- `ubuntu` — **nama host** (nama komputer ini).
- `:` — Pemisah titik dua.
- `~` — **direktori saat ini** (`~` berarti folder utama pribadi Anda).
- `$` — Berarti Anda adalah **pengguna biasa** (bukan administrator yang maha kuasa, yang menunjukkan `#`).
- Persegi panjang/garis yang berkedip setelah `$ ` adalah **kursor**, menunggu Anda mengetik.

### 8. Demonstrasi: Terminal Pertama Anda & Sesi `nano`

> [!CATATAN]
> **Cara membuka terminal**:
> - **Ubuntu / Debian Desktop**: Tekan `Ctrl+Alt+T`, atau buka menu Aplikasi dan cari **Terminal**.
> - **macOS**: Tekan `Cmd+Space`, ketik `Terminal`, dan tekan `Enter`.
> - **Windows**: Kami merekomendasikan menginstal Ubuntu di mesin virtual atau WSL2 seperti yang ditunjukkan di [Penyiapan Lingkungan Lab](../laboratories/environment/lab-environment-setup.md) atau [Progressive Labs](progressive-labs-levels-1-to-10.md).

Mari ketik perintah pertama Anda dan buat file teks dengan `nano`:

```bash
pwd
nano hello.txt
```


Di dalam `nano`, ketik:

```text
Hello, Systems Engineering Academy!
This is my first plain-text file.
```


Sekarang simpan dan keluar dari `nano`:
1. Tekan **`Ctrl+O`** (tahan tombol `Ctrl`, ketuk `O`, lalu lepaskan keduanya). Perhatikan di bagian bawah `nano` ia bertanya: `File Name to Write: hello.txt`.
2. Tekan **`Enter`** untuk mengonfirmasi nama file `hello.txt`.
3. Tekan **`Ctrl+X`** untuk keluar dari `nano` dan kembali ke perintah terminal Anda.

Sekarang tampilkan file yang baru saja Anda buat:

```bash
cat hello.txt
```


### 9. Jelaskan Setiap Bagiannya
Mari membedah setiap bagian yang baru saja Anda gunakan:
- `pwd`: Singkatan dari **Direktori Kerja Cetak**. Ia menanyakan komputer: *"Di folder manakah saya berdiri saat ini?"* Menekan `Enter` akan menjalankannya.
- `nano hello.txt`: Meluncurkan editor `nano` dan memerintahkannya untuk membuka (atau membuat, jika belum ada) file bernama `hello.txt` di folder Anda saat ini.
- `^O` / `^X` di bagian bawah `nano`: Simbol tanda sisipan **`^`** berarti kunci **`Ctrl`**! Jadi `^O Write Out` artinya "Tekan `Ctrl+O` untuk menyimpan (menulis ke disk)." `^X Exit` berarti "Tekan `Ctrl+X` untuk menutup `nano`."
- `Enter`: Mengonfirmasi pilihan Anda atau mengirimkan perintah.
- `cat hello.txt`: `cat` (kependekan dari *concatenate*) membaca file `hello.txt` dan mencetak isinya ke layar terminal.

### 10. Eksperimen
1. Buka kembali `hello.txt` menggunakan `nano hello.txt`.
2. Gunakan **tombol panah** (bukan mouse!) untuk memindahkan kursor ke akhir baris kedua.
3. Tekan `Enter` untuk membuat baris baru, dan ketikkan nama Anda.
4. Simpan dengan `Ctrl+O`, tekan `Enter`, dan keluar dengan `Ctrl+X`.
5. Jalankan `cat hello.txt` untuk melihat teks terbaru Anda.

### 11. Kesalahan Umum
- **Kesalahan**: Mencoba mengklik dengan mouse di dalam `nano` untuk memindahkan kursor.  
  **Koreksi**: Secara default, `nano` menggunakan **tombol panah keyboard** (`↑`, `↓`, `←`, `→`) untuk memindahkan kursor.
- **Kesalahan**: Mengetik `Ctrl+S` di terminal lama dengan harapan dapat disimpan, dan terminal tampak terhenti!  
  **Koreksi**: Di `nano`, simpanannya adalah **`Ctrl+O`**, bukan `Ctrl+S`. (Jika terminal Anda macet karena `Ctrl+S`, tekan `Ctrl+Q` untuk mencairkannya.)
- **Kesalahan**: Menekan `Ctrl+O` dan lupa menekan `Enter` sesudahnya.  
  **Koreksi**: `Ctrl+O` meminta Anda mengonfirmasi nama file. Anda harus menekan `Enter` untuk benar-benar menulis file.

### 12. Verifikasi
Jalankan:

```bash
ls
cat hello.txt
```

- `ls` (daftar) akan menampilkan `hello.txt` di output.
- `cat hello.txt` harus mencetak ketiga baris yang Anda ketik, termasuk nama Anda.

### 13. Aplikasi Kompleks
Nanti di akademi ini, Anda akan menggunakan `nano` (atau `vim`) untuk mengedit file konfigurasi Linux yang sebenarnya—seperti pengaturan jaringan, zona DNS, dan aturan firewall—di server yang tidak memiliki desktop grafis sama sekali.

### 14. Pemeriksaan Penguasaan
1. Pada prompt `alice@server:~$`, apa arti dari `alice`, `server`, `~`, dan `$`?
2. Apa arti `^` di bilah bantuan bawah `nano` (mis., `^X Exit`)?
3. Tuliskan urutan kunci yang tepat untuk menyimpan file dan keluar dari `nano`.

---

## Unit 0.4: Keamanan Digital Dasar

### 1. Masalah yang Dikenal
Di dunia fisik, Anda mengunci pintu depan, tidak memberikan kunci rumah kepada orang asing, dan tidak minum dari botol tak berlabel yang Anda temukan di trotoar. Di komputer, para pemula sering kali melakukan hal serupa secara digital—menggunakan `123456` sebagai kata sandi, mengeklik tautan tak dikenal, atau menempelkan perintah misterius dari situs web acak.

### 2. Mengapa Dibutuhkan
Satu klik yang ceroboh atau kata sandi yang lemah dapat membahayakan file Anda, mencuri akun Anda, atau menghancurkan sistem operasi Anda. Insinyur sistem harus membangun kebiasaan aman sejak Hari ke-1.

### 3. Bahasa Biasa
Keamanan digital berarti melindungi akun Anda, file Anda, dan komputer Anda dengan:
1. Menggunakan kata sandi yang kuat dan unik (atau pengelola kata sandi).
2. Selalu memperbarui perangkat lunak sehingga lubang keamanan yang diketahui dapat diperbaiki.
3. Menyimpan cadangan file-file penting.
4. Jangan pernah menjalankan perintah atau program yang tidak Anda pahami dari sumber yang tidak terpercaya.

### 4. Istilah Teknis
- **Otentikasi**: Membuktikan siapa Anda (misalnya, dengan kata sandi atau kunci kriptografi).
- **Patch / Update**: Rilis perangkat lunak yang memperbaiki bug dan kerentanan keamanan.
- **Cadangan**: Salinan independen data Anda yang disimpan secara terpisah sehingga Anda dapat memulihkannya jika data asli terhapus atau rusak.
- **Phishing**: Trik rekayasa sosial di mana penyerang menyamar sebagai orang atau situs web tepercaya untuk mencuri kredensial Anda.

### 5. Hubungan
Keamanan bukanlah sebuah alat tunggal—tetapi merupakan serangkaian kebiasaan yang menghubungkan **Identitas** (kata sandi), **Perangkat Lunak** (pembaruan), **Data** (cadangan), dan **Perilaku** (memverifikasi sebelum mengeksekusi).

### 6. Mekanisme
Penyerang jarang "meretas tembok" seperti di film. Kebanyakan kompromi terjadi karena:
- Seseorang menggunakan kembali kata sandi yang lemah.
- Seseorang menjalankan perangkat lunak usang dengan kelemahan yang diketahui publik.
- Seseorang menipu pengguna agar menjalankan kode berbahaya atau mengetikkan kata sandinya di halaman palsu.

### 7. Contoh Konkret
- **Kata sandi lemah**: `password123` (ditebak dalam milidetik dengan alat otomatis).
- **Frasa sandi yang kuat**: `correct-horse-battery-staple-94!` (panjang, acak, unik untuk satu akun).

### 8. Demonstrasi
Sebelum Anda menyalin-menempelkan perintah dari internet ke terminal Anda, berhentilah dan bacalah:
- Apakah dimulai dengan `sudo` (kekuatan administrator)?
- Apakah itu menghapus file (`rm`)?
- Apakah mendownload dan langsung menjalankan script (`curl ... | bash`)?
Jika Anda tidak dapat menjelaskan fungsi setiap bagian dari perintah, **jangan jalankan**.

### 9. Jelaskan Setiap Bagiannya
- **Mengapa pencadangan penting**: Perangkat keras gagal. SSD mati. Manusia membuat kesalahan ketik. Cadangan berarti kesalahan adalah ketidaknyamanan, bukan bencana.
- **Mengapa pembaruan penting**: Perangkat lunak ditulis oleh manusia dan mengandung bug. Pembaruan keamanan menutup pintu yang sudah diketahui oleh penyerang untuk membukanya.

### 10. Eksperimen
Periksa kebiasaan kata sandi Anda saat ini: Apakah Anda menggunakan kembali kata sandi yang sama di beberapa situs web? Jika demikian, rencanakan untuk menggunakan pengelola kata sandi yang memiliki reputasi baik (seperti Bitwarden atau KeePassXC) sehingga setiap akun memiliki kata sandi unik.

### 11. Kesalahan Umum
- **Kesalahan**: Menyimpan file penting hanya di satu stik USB atau hanya di satu folder tanpa cadangan.  
  **Koreksi**: Ikuti aturan **3-2-1** untuk data penting: 3 salinan, pada 2 media berbeda, dengan 1 salinan di luar lokasi.
- **Kesalahan**: Mengetik kata sandi ketika munculan acak atau tautan email meminta Anda untuk "segera memverifikasi akun Anda".  
  **Koreksi**: Navigasikan sendiri ke situs web resmi alih-alih mengeklik tautan email penting.

### 12. Verifikasi
Anda memiliki file teks biasa `hello.txt` yang dibuat dengan aman di direktori home Anda (`~`), dan Anda tahu untuk tidak menjalankan perintah yang tidak diketahui tanpa membedahnya terlebih dahulu.

### 13. Aplikasi Kompleks
Di [Domain J: Rekayasa Keamanan](../subjects/security/j1-security-architecture-hardening.md), kebiasaan keselamatan dasar ini ditingkatkan menjadi enterprise hardening, paling tidak hak istimewa, autentikasi kunci SSH, dan pencadangan otomatis.

### 14. Pemeriksaan Penguasaan
1. Mengapa Anda tidak boleh menyalin-menempelkan suatu perintah ke terminal Anda jika Anda tidak memahami fungsinya?
2. Apa perbedaan antara kata sandi yang lemah dan kata sandi yang kuat?
3. Mengapa pencadangan tetap diperlukan meskipun Anda memiliki komputer baru?

---

## Daftar Periksa Penyelesaian Tahap 0

Sebelum melanjutkan ke **[Tahap 1: Landasan Komputasi](stage-01-computing-foundations.md)**, pastikan Anda telah memenuhi semua [Aturan Kemajuan Berbasis Penguasaan](index.md#3-kriteria-perkembangan-berbasis-penguasaan-8-kriteria):

- [ ] Saya dapat menjelaskan Perangkat Keras vs. Perangkat Lunak dan siklus IPOS dalam bahasa yang sederhana.
- [ ] Saya bisa menjelaskan perbedaan antara Sistem Operasi dan Aplikasi.
- [ ] Saya tahu apa arti `/` dan `~` di jalur Linux.
- [ ] Saya telah membuka terminal, membuat `hello.txt` dengan `nano`, menyimpannya (`Ctrl+O`, `Enter`), keluar (`Ctrl+X`), dan memverifikasinya dengan `cat hello.txt`.
- [ ] Saya menyelesaikan **Level 1** di [Progressive Labs (Level 1–10)](progressive-labs-levels-1-to-10.md).

**Berikutnya**: [Tahap 1: Fondasi Komputasi →](stage-01-computing-foundations.md)
