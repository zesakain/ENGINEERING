---
i18n:
  source_hash: 73bf06371e48
---

# Tahap 2: Sistem Operasi dan Gerbang Masuk Linux
**Pikiran Terbelah dari Mesin dan Shell yang Hidup**

**Prasyarat**: [Tahap 0: Literasi Digital](stage-00-digital-computer-literacy.md) · [Tahap 1: Fondasi Komputasi](stage-01-computing-foundations.md)  
**Sasaran**: Menemukan bagaimana sistem operasi mengelola dan menengahi perangkat keras fisik di antara puluhan program yang saling bersaing, menjelajahi batas pemisah antara ruang kernel dan ruang pengguna, menelusuri pohon sistem berkas yang terpadu, menguasai baris perintah sebagai bahasa percakapan, menghubungkan program menggunakan saluran pipa (*pipeline*), membedah izin akses, serta mengelola paket perangkat lunak dan layanan latar belakang yang persisten.  
**Tahap Berikutnya**: [Tahap 3: Berpikir Komputasional & Pemrograman](stage-03-computational-thinking-and-programming.md) · **Referensi**: [Buku Besar Transformasi Pembelajaran](../curriculum/soulful-transformation-ledger.md)

---

## 1. Kekacauan Dapur Bersama

Bayangkan Anda sedang berdiri di dalam sebuah dapur restoran yang luar biasa besar. Di tengah ruangan terdapat sebuah kompor gas raksasa yang menyala dengan empat tungku pembakar. Di sepanjang dinding berderet rak-rak yang memuat ribuan bumbu masak, sebuah lemari es pendingin, dan satu bak cuci piring.

Sekarang bayangkan dua puluh koki berbeda menyerbu masuk ke dalam dapur ini pada detik yang sama persis.

Koki Alfa ingin memanggang kue kering yang lembut. Koki Beta ingin menggoreng ikan berbumbu pedas. Koki Gama ingin merebus kaldu sup. Jika tidak ada koordinasi sama sekali, apa yang akan terjadi? Dua koki berebut wajan yang sama hingga terjatuh ke lantai. Seseorang menumpahkan sekantong gula ke dalam panci sup ikan yang sedang mendidih. Koki Delta memutar kenop api gas ke tingkat maksimum saat Koki Alfa sedang melelehkan cokelat secara perlahan, membakarnya hingga hangus berkerak. Dalam waktu tiga puluh detik, dapur terbakar, asap tebal memenuhi ruangan, dan seluruh hidangan hancur berantakan.

Komputer Anda adalah dapur tersebut.

Di dalam casing komputer Anda terdapat unit pemroses pusat (CPU)—mungkin dengan empat atau delapan inti (*core*, tungku pembakar). Di sampingnya terdapat jajaran keping memori RAM (meja persiapan bahan), sebuah media penyimpanan SSD NVMe (lemari penyimpanan bahan), dan sebuah kartu jaringan (pintu keluar-masuk pesanan). Pada detik ini juga, mesin Anda tidak hanya menjalankan satu program. Komputer Anda sedang menjalankan lima puluh program sekaligus:
- Peramban web yang merender teks dan mendekode video *streaming* di dua puluh tab yang terbuka.
- Pemutar musik yang mendorong sampel audio digital ke penyuara telinga Anda pada interval mikrodetik yang sangat presisi.
- Sebuah terminal shell yang sedang menunggu ketukan tombol kibor Anda.
- Layanan cadangan di latar belakang yang sedang menulis blok-blok bita ke dalam diska.
- Driver Wi-Fi yang terus-menerus menegosiasikan gelombang radio terenkripsi.

Jika setiap program diizinkan mengirimkan sinyal listrik mentah langsung ke pin-pin RAM atau menulis bita sesuka hatinya ke alamat fisik SSD, malapetaka akan terjadi seketika. Sebuah *bug* kecil pada pemutar musik akan menimpa data laporan keuangan Anda di memori. Skrip situs web yang jahat dapat langsung mengeksekusi instruksi untuk menghapus sistem operasi.

Siapa yang menjaga perdamaian? Siapa yang memastikan dua puluh koki dapat berbagi empat tungku pembakar dengan begitu mulus sehingga setiap koki benar-benar merasa memiliki seluruh dapur sendirian?

Jawabannya adalah **Sistem Operasi** (*Operating System*).

---

## 2. Bahasa yang Hidup: Etimologi Sang Inti

Sebelum kita membongkar cara kerja mesin, mari kita amati nama-nama yang dipilih oleh para ilmuwan komputer saat mereka membangun sistem ini. Tak satu pun dari nama-nama ini dipilih secara kebetulan; setiap nama memuat metafora fisik yang membuat tujuannya menjadi sangat intuitif.

### Kernel: Biji di Dalam Tempurung
Dalam bahasa Inggris Kuno, kata **_cyrnel_** adalah bentuk kecil (*diminutive*) dari kata *corn* (yang berarti sebutir biji atau benih tanaman). Kata ini merujuk pada inti daging yang lunak dan dapat dimakan yang tersembunyi aman di dalam tempurung keras sebuah kacang (*nut*).

Para ilmuwan komputer mengadopsi metafora ini untuk alasan yang sangat mendalam: **kernel** adalah inti hidup paling dalam dari sebuah sistem operasi. Kernel adalah program yang dimuat pertama kali ke dalam memori saat komputer dinyalakan (*boot*) dan menetap di sana sampai Anda mencabut kabel daya. Kernel sendiri yang memegang otoritas mutlak atas setiap transistor, setiap alamat memori, dan setiap perangkat keras. Segala hal lain dalam komputasi berada di luar dirinya, bergantung penuh pada perlindungannya.

### Shell: Kerak Pelindung
Jika kernel adalah biji di bagian tengah, apa yang mengelilinginya? **Shell** (cangkang atau kerak pelindung).

Istilah ini diperkenalkan ke dunia komputasi pada tahun 1964 oleh ilmuwan komputer asal Prancis, **Louis Pouzin**, selama keterlibatannya dalam proyek Multics. Pouzin membayangkan sebuah program yang bertindak seperti cangkang pelindung luar—menjaga kernel yang rapuh dan berharga dari campur tangan manusia yang acak dan tidak teratur, sekaligus menyediakan antarmuka terstruktur bagi manusia untuk menerbitkan perintah. Saat Anda membuka jendela terminal, Anda sedang melangkah masuk ke dalam cangkang luar ini.

### Root: Hutan yang Tumbuh Terbalik
Dalam botani, akar (*root*) menghujam jauh ke dalam tanah, sementara dahan, ranting, dan daun menjulang tinggi ke angkasa. Namun dalam ilmu komputer, para matematikawan dan insinyur menggambar diagram di papan tulis dari atas ke bawah. Mereka menempatkan satu titik awal tunggal di puncak teratas dan menggambar cabang-cabang yang membelah ke arah bawah.

Puncak tertinggi dari sistem berkas Linux—sebuah garis miring tunggal (`/`) yang menjadi gantungan bagi setiap direktori, berkas, diska keras, dan perangkat keras fisik—disebut sebagai **root** (akar).

Secara perluasan istilah, akun pengguna administratif yang memiliki otoritas mutlak dan tanpa batas atas seluruh sistem juga disebut **root**, karena kekuasaannya bermuara langsung di pangkal seluruh pohon sistem berkas.

---

## 3. Pikiran Terbelah dari CPU: Ring 0 dan Ring 3

Bagaimana sebenarnya sebuah sistem operasi menegakkan kewenangannya? Apakah ia sekadar "memohon" agar setiap program bersikap sopan dan tidak mengganggu yang lain?

Kesopanan tidak pernah bekerja dalam dunia rekayasa. Isolasi antarprogram tidak ditegakkan oleh niat baik perangkat lunak; **isolasi tersebut ditegakkan secara fisik oleh sirkuit silikon di dalam keping CPU itu sendiri.**

### Tingkat Hak Istimewa Perangkat Keras
Arsitektur prosesor modern (seperti x86-64 dan ARM) memiliki status eksekusi tingkat perangkat keras yang dikenal sebagai **Cincin Perlindungan** (*Protection Rings*) atau mode CPU:

```mermaid
flowchart TD
    subgraph Ring0["Ring 0: Kernel Space (The Engine Room)"]
        K["The Linux Kernel<br/>Memory Allocator • Process Scheduler • Device Drivers • Network Stack"]
        HW["Physical Hardware<br/>DRAM Bus • Page Tables • NVMe Controller • Network Card"]
        K --- HW
    end

    subgraph Ring3["Ring 3: User Space (The Passenger Cabin)"]
        U1["Web Browser"]
        U2["Bash Terminal Shell"]
        U3["Python Interpreter"]
        U4["Text Editor"]
    end

    U1 -. "System Call (sys_read / sys_write)" .-> K
    U2 -. "System Call (sys_execve)" .-> K
    U3 -. "System Call (sys_socket)" .-> K
    U4 -. "System Call (sys_openat)" .-> K

    style Ring0 fill:#11151B,stroke:#EF4444,stroke-width:2px,color:#E6EAF0
    style Ring3 fill:#171C24,stroke:#6366F1,stroke-width:2px,color:#E6EAF0
```

- **Ring 0 (Supervisor / Kernel Mode)**: Ketika CPU sedang mengeksekusi kode dalam Ring 0, setiap instruksi mesin terbuka tanpa batas. Kode ini dapat mengubah register perangkat keras, menulis ulang tabel halaman memori, menghentikan prosesor, dan mengakses setiap bita memori fisik RAM. Kernel Linux hidup dan bekerja di tingkat ini.
- **Ring 3 (User Mode)**: Ketika CPU mengeksekusi kode dalam Ring 3, silikon perangkat keras secara fisik menonaktifkan instruksi-instruksi berbahaya. Jika sebuah program yang berjalan di Ring 3 mencoba menyentuh perangkat keras secara langsung, mengakses memori di luar batas alokasinya, atau memanipulasi jalur interupsi, silikon CPU seketika melakukan jebakan (*trap*): ia membekukan instruksi yang melanggar tersebut dan memicu eksepsi kelistrikan yang disebut **General Protection Fault**. Kernel menangkap eksepsi ini, menghentikan paksa program yang melanggar, dan mencatat pesan `Segmentation fault`.

Peramban web Anda, editor teks, game, dan shell terminal Anda semuanya dieksekusi di Ring 3. Mereka adalah penumpang di dalam kabin pesawat; hanya kernel seorang diri yang duduk di kokpit dengan tangan memegang kendali penerbangan.

### Gerbang Istana: Apa Itu Panggilan Sistem?
Jika aplikasi pengguna di Ring 3 dilarang keras menyentuh perangkat keras fisik, bagaimana sebuah editor teks dapat menyimpan dokumen ke dalam SSD, atau bagaimana peramban web dapat mengirim paket data melintasi internet?

Aplikasi tersebut harus mengetuk pintu gerbang istana. Mereka harus melakukan **Panggilan Sistem** (*System Call*, disingkat **_syscall_**).

Panggilan sistem adalah transisi terkontrol dari ruang pengguna yang tak berhak istimewa menuju ruang kernel yang berhak istimewa:
1. Program pengguna menempatkan permintaan dan argumennya ke dalam register CPU tertentu (misalnya: "Saya ingin menulis 40 bita ke deskriptor berkas 1").
2. Program pengguna mengeksekusi instruksi CPU khusus (`syscall` pada x86-64).
3. Perangkat keras CPU menghentikan eksekusi pengguna sejenak, mengalihkan tingkat hak istimewanya dari Ring 3 ke Ring 0, dan melompat ke alamat memori yang telah ditentukan di dalam kernel, yang dikenal sebagai *system call handler*.
4. Kernel memvalidasi permintaan tersebut: *Apakah program ini memiliki izin untuk menulis di sini? Apakah diska penuh? Apakah alamat memori yang diminta valid?*
5. Jika aman, kernel melakukan operasi fisik ke perangkat keras atas nama aplikasi tersebut.
6. Kernel menempatkan hasil operasi atau kode galat (*error code*) ke dalam register, mengeksekusi `sysret`, dan mengembalikan tingkat hak istimewa CPU kembali ke Ring 3.

Segala hal yang dilakukan oleh program pengguna yang berinteraksi dengan dunia nyata—membuka berkas, mengalokasikan memori, membuat proses baru, memeriksa jam sistem, mengirim data jaringan—selalu terjadi melalui panggilan sistem.

---

## 4. Pohon yang Terpadu: Hierarki Sistem Berkas Linux

Pada beberapa sistem operasi lain, penyimpanan terpecah-pecah ke dalam huruf diska yang terpisah (`C:`, `D:`, `E:`), masing-masing mewakili partisi atau diska fisik yang berbeda.

Pelopor Unix, **Ken Thompson** dan **Dennis Ritchie**, menolak fragmentasi ini. Mereka merancang sebuah abstraksi yang sangat elegan dan terpadu: **segala sesuatu berakar pada satu titik awal tunggal (`/`)**, dan setiap diska fisik, kandar kilas USB, jaringan bersama, bahkan perangkat keras fisik terpasang (*mounted*) secara mulus ke dalam satu pohon tunggal ini.

Mari kita telusuri dahan-dahan paling penting dari hutan yang terbalik ini:

```text
/ (The Root of the Entire System)
├── bin -> usr/bin  (Essential executable commands: ls, cat, cp, bash)
├── boot/           (The kernel binary vmlinuz, initramfs, and GRUB bootloader)
├── dev/            (Special device nodes representing physical hardware)
├── etc/            (System-wide text configuration files: network, users, services)
├── home/           (The private living quarters of regular human users)
│   └── student/    (Your personal desktop, documents, and local settings)
├── proc/           (Virtual window directly into live kernel data structures)
├── root/           (The home directory of the root superuser)
├── sys/            (Virtual window into kernel hardware drivers and buses)
├── tmp/            (Temporary scratchpad wiped on reboot)
├── usr/            (User-accessible software, libraries, and documentation)
└── var/            (Variable data that changes constantly: logs, mail, spool)
```

### Keajaiban `/dev` dan `/proc`
Di Linux, terdapat pepatah rekayasa yang sangat terkenal: *"Segala sesuatu adalah berkas."* Ini bukan berarti bahwa setiap objek adalah dokumen teks biasa di atas piringan magnetik; ini berarti bahwa **antarmuka untuk berinteraksi dengan objek apa pun adalah sebuah aliran bita yang dapat Anda buka, baca, tulis, dan tutup.**

- Periksalah isi `/dev`: Anda akan menemukan berkas-berkas seperti `/dev/nvme0n1` (diska SSD Anda), `/dev/urandom` (pembangkit bilangan acak berbasis perangkat keras), dan `/dev/null` (lubang hitam legendaris dalam komputasi, yang langsung membuang setiap bita data yang ditulis kepadanya dan mengembalikan tanda akhir berkas saat dibaca).
- Periksalah isi `/proc`: Direktori ini sama sekali tidak ada di dalam diska keras Anda! Saat komputer dimatikan, direktori `/proc` berukuran nol bita. Ketika sistem melakukan booting, kernel Linux menciptakan direktori `/proc` sebagai **sistem berkas semu di dalam memori** (*pseudo-filesystem*). Ini adalah jendela observasi langsung menuju pikiran kernel itu sendiri. Saat Anda membaca `/proc/cpuinfo`, kernel secara dinamis memformat catatan CPU miliknya menjadi teks biasa dan menyajikannya kepada Anda.

---

## 5. Baris Perintah sebagai Dialog yang Hidup

Ketika Anda mengetikkan sebuah perintah ke dalam shell terminal, Anda tidak sedang membaca mantra sihir. Anda sedang berbicara dalam bahasa terstruktur yang memiliki token-token bermakna kepada sebuah program yang bertugas mengurai kata-kata Anda, menemukan berkas biner yang tepat, menjalankannya, dan memperlihatkan hasilnya kepada Anda.

Mari kita bedah sebuah perintah autentik token demi token:

```bash
ls -la /var/log
```

Apa yang sebenarnya terjadi di dalam mesin saat Anda menekan tombol `Enter`?

```text
  ls          -la                 /var/log
  ──          ───                 ────────
  │            │                     │
Command      Flags / Options       Operand / Target
(Verb)       (Adverb: How?)        (Noun: Where?)
```

1. **Kata Kerja (`ls`)**: Shell membaca token pertama. Ia memeriksa apakah `ls` adalah perintah bawaan (*built-in*) dari shell itu sendiri. Ternyata bukan. Shell kemudian menelusuri direktori-direktori yang tercantum dalam variabel lingkungan `$PATH` Anda (seperti `/usr/bin/ls`) sampai ia menemukan berkas biner berekstensi eksekusi bernama `ls`.
2. **Kata Keterangan (`-la`)**: Tanda hubung (`-`) memberi sinyal kepada program bahwa karakter berikutnya adalah opsi pengubah perilaku. Karena para pencipta utilitas Unix sangat menghargai kehematan pengetikan, opsi-opsi satu huruf dapat digabungkan menjadi satu:
   - `-l`: Meminta format daftar panjang (**long** format), menampilkan izin akses, pemilik, ukuran, dan stempel waktu.
   - `-a`: Meminta seluruh berkas (**all**), termasuk berkas konfigurasi tersembunyi yang namanya diawali dengan titik (`.`).
3. **Kata Benda (`/var/log`)**: Token terakhir adalah operan—target tempat kata kerja tersebut harus beraksi. Dalam kasus ini, targetnya adalah direktori tempat Linux mencatat rekaman peristiwa sistem.
4. **Eksekusi**: Shell melakukan panggilan sistem (`fork`) untuk mengkloning dirinya sendiri, mengubah klona tersebut menjadi program `ls` menggunakan `execve`, menunggu `ls` menuliskan hasilnya ke layar terminal, mengambil kode status keluar (*exit status code*, bernilai `0` untuk sukses), lalu menampilkan prompt baru yang siap menerima instruksi Anda berikutnya.

---

## 6. Selang Air Kebun: Aliran Standar, Pengalihan, dan Pipa

Pada tahun 1964, peneliti Bell Labs, **Douglas McIlroy**, mengusulkan visi arsitektur yang mendefinisikan seluruh filosofi Unix hingga hari ini:

> *"Kita harus memiliki cara untuk menyambungkan program seperti menyambungkan selang air kebun—pasang segmen lain saat kita perlu mengolah data dengan cara yang berbeda."*

Agar visi ini dapat terwujud, setiap proses yang tercipta di Linux terlahir dengan tiga saluran komunikasi standar yang otomatis tersambung kepadanya, yang disebut **Aliran Standar** (*Standard Streams*):

```mermaid
flowchart LR
    subgraph Process["Any Running Program (Process)"]
        direction TB
        Code["Program Logic"]
    end

    FD0["File Descriptor 0<br/>stdin (Standard Input)<br/>The Ear"] -->|Keyboard / Pipe| Process
    Process -->|Screen / File| FD1["File Descriptor 1<br/>stdout (Standard Output)<br/>The Mouth"]
    Process -->|Screen / Error Log| FD2["File Descriptor 2<br/>stderr (Standard Error)<br/>The Alarm Bell"]

    style Process fill:#171C24,stroke:#6366F1,stroke-width:2px,color:#E6EAF0
    style FD0 fill:#11151B,stroke:#10B981,stroke-width:1px,color:#E6EAF0
    style FD1 fill:#11151B,stroke:#3B82F6,stroke-width:1px,color:#E6EAF0
    style FD2 fill:#11151B,stroke:#EF4444,stroke-width:1px,color:#E6EAF0
```

- **`stdin` (Standard Input, Deskriptor Berkas 0)**: Telinga dari proses. Secara default, ia mendengarkan ketukan kibor Anda.
- **`stdout` (Standard Output, Deskriptor Berkas 1)**: Mulut dari proses. Secara default, ia berbicara langsung ke layar terminal Anda.
- **`stderr` (Standard Error, Deskriptor Berkas 2)**: Lonceng alarm dari proses. Saluran ini sepenuhnya terpisah dari keluaran standar agar pesan galat tidak mencemari aliran data yang sedang diolah.

### Pengalihan: Mengarahkan Ujung Selang
Anda dapat mencabut saluran-saluran ini dari layar atau kibor Anda dan menyambungkannya ke berkas menggunakan operator pengalihan (*redirection*):
- `>` (**Menimpa Keluaran**): Mengalirkan `stdout` ke dalam sebuah berkas, menggantikan seluruh isinya (`ls /var > directory_list.txt`).
- `>>` (**Menambahkan Keluaran**): Menyambungkan `stdout` ke baris paling akhir dari sebuah berkas tanpa merusak isi yang sudah ada.
- `2>` (**Mengalihkan Galat**): Mengirimkan `stderr` ke berkas log yang terpisah (`cat secret.txt 2> errors.log`).
- `<` (**Mengalihkan Masukan**): Memberikan isi sebuah berkas ke `stdin` suatu program (`sort < unsorted_names.txt`).

### Saluran Pipa (`|`): Sambungan Universal
Karakter pipa (`|`) adalah perwujudan langsung dari selang air kebun McIlroy. Karakter ini menyambungkan mulut (`stdout`) dari program di sebelah kirinya langsung ke telinga (`stdin`) dari program di sebelah kanannya **di dalam memori**, tanpa perlu menciptakan berkas sementara apa pun di dalam diska:

```bash
cat /etc/passwd | cut -d: -f1 | sort
```

Ikuti aliran data melintasi rangkaian pipa ini:
1. `cat /etc/passwd` membaca pangkalan data pengguna sistem dan menuangkan teksnya ke dalam `stdout`.
2. Pipa pertama menangkap aliran tersebut dan menyalurkannya ke `stdin` milik `cut -d: -f1`, yang bertugas mengiris kolom pertama (nama pengguna).
3. Pipa berikutnya mengambil daftar nama pengguna hasil irisan tersebut dan menyalurkannya ke `sort`, yang menyusunnya secara berurutan sesuai alfabet di dalam memori sebelum akhirnya menampilkannya ke layar Anda.

Setiap perkakas melakukan satu tugas kecil dengan presisi dan keahlian tinggi, dan saluran pipa memungkinkan Anda merangkainya menjadi variasi kekuatan komputasi yang tak terbatas.

---

## 7. Kontrak Sosial: Izin Akses Berkas Linux

Unix diciptakan di laboratorium riset tempat puluhan insinyur dan ilmuwan berbagi daya pemrosesan satu komputer secara bersamaan. Di lingkungan bersama seperti itu, bagaimana Anda mencegah orang lain membaca catatan pribadi Anda atau menghapus konfigurasi sistem yang penting?

Anda membuat **kontrak sosial** yang jelas dan ditegakkan secara ketat oleh kernel: **Izin Akses** (*Permissions*).

Saat Anda menjalankan `ls -l`, Anda melihat sembilan karakter izin yang mendahului setiap berkas dan folder:

```text
-rw-r--r-- 1 student engineering 4096 Nov 29 20:00 notes.txt
```

Mari kita bedah susunan sembilan karakter izin ini:

```text
 -    rw-    r--    r--
 ─    ───    ───    ───
 │     │      │      │
 │     │      │      └── Others (Anyone else with an account on the machine)
 │     │      └───────── Group  (Members of the assigned group: 'engineering')
 │     └──────────────── User   (The specific owner: 'student')
 └────────────────────── File Type (- = Regular file, d = Directory, l = Symlink)
```

### Tiga Kata Kerja Dasar
Di dalam setiap kelompok tiga karakter (*triad*), terdapat tiga izin mendasar:
- **`r` (Read)**: Untuk berkas, izin untuk membaca dan memeriksa isinya. Untuk direktori, izin untuk melihat daftar nama berkas di dalamnya.
- **`w` (Write)**: Untuk berkas, izin untuk memodifikasi atau menimpa bita-bita datanya. Untuk direktori, izin untuk membuat berkas baru, mengubah nama, atau menghapus berkas di dalamnya!
- **`x` (Execute)**: Untuk berkas, izin untuk menjalankannya sebagai program atau skrip. Untuk direktori, **izin untuk memasukinya atau melintasinya** (menggunakan perintah `cd` atau mengakses berkas di dalamnya).

### Matematika Mode Oktal
Karena komputer merepresentasikan izin akses sebagai bit di dalam metadata inode berkas, setiap triad setara dengan bilangan biner 3-bit dengan bobot `r=4`, `w=2`, dan `x=1`:

| Simbolis | Biner | Nilai Desimal | Arti |
| :---: | :---: | :---: | :--- |
| `rwx` | `111` | \(4 + 2 + 1 = 7\) | Izin penuh: baca, tulis, dan eksekusi |
| `rw-` | `110` | \(4 + 2 + 0 = 6\) | Baca dan tulis (standar untuk berkas teks) |
| `r-x` | `101` | \(4 + 0 + 1 = 5\) | Baca dan eksekusi (standar untuk program dan direktori) |
| `r--` | `100` | \(4 + 0 + 0 = 4\) | Hanya baca |
| `---` | `000` | \(0 + 0 + 0 = 0\) | Sama sekali tidak dapat diakses |

Ketika seorang administrator menjalankan `chmod 755 script.sh`:
- Pemilik (*user*) menerima `7` (`rwx`): dapat mengedit, membaca, dan menjalankan skrip.
- Kelompok (*group*) menerima `5` (`r-x`): dapat membaca dan menjalankan, namun tidak dapat mengubah kode skrip.
- Orang lain (*others*) menerima `5` (`r-x`): dapat membaca dan menjalankan, namun tidak dapat mengubah kode skrip.

---

## 8. Sang Penjaga: Paket dan Layanan

Sebuah sistem operasi membutuhkan dua mekanisme penting agar tetap dapat diandalkan dari waktu ke waktu: cara yang aman untuk memasang perangkat lunak baru tanpa merusak pustaka yang sudah ada, serta pengawas yang andal untuk menjaga agar layanan latar belakang tetap berjalan tanpa henti.

### Manajer Paket (`apt`): Menyelesaikan Neraka Dependensi
Pada masa-masa awal komputasi, memasang perangkat lunak berarti mengunduh arsip kode sumber, mengompilasinya secara manual, lalu mendapati bahwa program baru tersebut memerlukan pustaka bersama yang berkonflik dengan aplikasi lain—mimpi buruk yang dikenal sebagai **Neraka Dependensi** (*Dependency Hell*).

Sistem Debian dan Ubuntu modern mengatasi masalah ini dengan **APT (Advanced Package Tool)**:
- Pangkalan data terpusat yang memuat paket-paket perangkat lunak bertanda tangan kriptografis.
- Saat Anda menjalankan `sudo apt install nginx`, APT tidak hanya memasang server web tersebut; ia menelusuri seluruh graf ketergantungan matematisnya, menghitung pustaka mana saja yang belum terpasang, mengunduhnya dari server cermin (*mirror*) tepercaya, lalu memasangnya dalam urutan topologis yang benar.

### Pengawas Layanan (`systemd`): Penjaga Keadaan Sistem
Ketika Anda menjalankan server basis data atau server web, Anda tentu tidak ingin layanan tersebut berhenti saat Anda menutup jendela terminal. Anda ingin layanan itu berjalan sebagai **daemon**—proses persisten di latar belakang yang dikelola langsung oleh sistem operasi.

Pada Linux modern, **systemd** adalah proses pertama yang diluncurkan oleh kernel (Process ID 1). Ia bertindak sebagai pengawas sistem universal:
- `sudo systemctl status nginx`: Memeriksa apakah layanan sedang berjalan, nomor PID-nya, penggunaan memori, dan log peristiwa terkini.
- `sudo systemctl start nginx`: Memerintahkan systemd untuk melakukan fork dan menginisialisasi layanan.
- `sudo systemctl restart nginx`: Memulai ulang proses pekerja di latar belakang secara anggun (*graceful*).
- `sudo systemctl enable nginx`: Menyambungkan layanan ke target boot sistem sehingga ia akan otomatis menyala setiap kali komputer dihidupkan.

---

## 9. Meja Kerja Praktik: Mengamati Kenyataan

Jangan menerima konsep-konsep ini hanya sebagai teori di atas kertas. Buka terminal Anda dan buktikan setiap mekanisme secara langsung di mesin Linux Anda yang sedang berjalan:

```bash
# 1. Observe the kernel version and hardware architecture
uname -a

# 2. Inspect CPU records provided directly by the kernel's memory pseudo-filesystem
cat /proc/cpuinfo | grep "model name" | head -n 1

# 3. Prove that standard error is separate from standard output
ls /etc/hosts /nonexistent_file > stdout.log 2> stderr.log
echo "=== STDOUT ===" && cat stdout.log
echo "=== STDERR ===" && cat stderr.log

# 4. Construct a live pipeline to count total user accounts on the machine
cat /etc/passwd | wc -l

# 5. Inspect the PID 1 supervisor process running at the base of userspace
ps -p 1 -o pid,comm,args
```

Anda kini bukan lagi pengguna dari luar yang memandangi layar hitam yang membingungkan. Anda telah memahami pikiran terbelah dari prosesor, perlindungan kernel, hutan terpadu dari sistem berkas, tata bahasa percakapan dari shell, dan aliran data yang mengalir melintasi pipa-pipa komputasi. Anda siap melangkah untuk menjelajahi alam berpikir komputasional dan pemrograman di Tahap 3.
