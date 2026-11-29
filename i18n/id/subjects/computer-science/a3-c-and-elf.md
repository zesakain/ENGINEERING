---
i18n:
  source: subjects/computer-science/a3-c-and-elf.md
  source_hash: d2f43fc65943
  status: translated
---

# A3: Struktur Data Sistem, Pemrograman C, Kompilasi, dan Format Biner ELF

**Metadata**:
- **Domain**: A — Ilmu Komputer dan Sistem Komputer
- **Modul**: A3
- **Status**: Selesai
- **Prasyarat**: A1 (Arsitektur Komputer), A2 (Sistem Operasi)
- **Kompetensi Target**: Level 1–5 (Operator hingga Arsitek Sistem Utama)

---

## 1. Pendahuluan dan Definisi Masalah

### Ilusi Runtime Terkelola
Bahasa pemrograman tingkat tinggi modern—Java, Python, Go, Node.js—menciptakan ilusi yang nyaman. Mereka melindungi pengembang di balik manajemen memori otomatis, garbage collector, pengubahan ukuran array dinamis, dan mesin virtual. Namun, siapakah yang menulis garbage collector tersebut? Siapakah yang membangun kernel sistem operasi, hypervisor, mesin penyimpanan basis data, atau router paket jaringan?

Pada landasan fundamental rekayasa sistem, tidak ada mesin virtual, tidak ada jaring pengaman runtime, dan tidak ada reklamasi memori otomatis. Yang ada hanyalah silikon mentah, baris cache CPU 64-bita, register prosesor, dan deretan bita berurutan di dalam memori. Jika program sistem salah menghitung offset sebanyak satu bita saja, ia tidak akan memunculkan exception yang ramah; ia akan merusak struktur data di sebelahnya, membocorkan kunci kriptografi, atau memicu segmentation fault perangkat keras.

Untuk merekayasa sistem yang andal, seorang insinyur harus menguasai tiga lapisan yang saling terhubung:
1. **Struktur Data Sistem yang Sadar Perangkat Keras**: Memilih struktur data (tabel hash selaras cache, pohon B+, buffer ring bebas kunci) yang mencerminkan realitas fisik—hierarki latensi memori, baris cache CPU, batas halaman, dan instruksi atomik—alih-alih sekadar notasi Big-O teoretis.
2. **Pemrograman C & Kendali Memori**: Mengelola frame stack, alokasi heap, padding struct, dan pointer secara langsung dengan presisi matematis di bawah aturan ketat **System V ABI**.
3. **Kompilasi, Dynamic Linking, dan ELF**: Memahami bagaimana kode sumber yang dapat dibaca manusia diubah oleh compiler dan linker menjadi biner **Executable and Linkable Format (ELF)**, bagaimana pustaka bersama menyelesaikan simbol secara dinamis melalui **Global Offset Table (GOT)** dan **Procedure Linkage Table (PLT)**, serta bagaimana `execve()` dan `ld-linux.so` milik kernel memetakan bita-bita ini ke dalam eksekusi.

### Pertukaran Arsitektur: C, Rust, dan Standar Biner
- **C vs. Rust**: C menyediakan pemetaan langsung, minimal, dan transparan ke instruksi mesin dan konvensi pemanggilan CPU, tetap menjadi lingua franca bagi kernel OS dan foreign function interfaces (FFI). Namun, C membebankan seluruh tanggung jawab keamanan memori kepada insinyur. Rust menegakkan keamanan memori dan thread pada waktu kompilasi melalui semantik kepemilikan dan peminjaman sambil menargetkan primitif ELF/ABI tingkat rendah yang persis sama.
- **ELF vs. PE / Mach-O**: Linux, FreeBSD, dan Solaris menstandarkan pada **ELF**; Windows menggunakan **PE/COFF**; macOS menggunakan **Mach-O**. Meskipun tata letak tabel internal mereka berbeda, ketiga format tersebut memecahkan masalah fisik yang identik: mendeskripsikan wilayah kode dan data, mendefinisikan simbol, mencatat dependensi pustaka dinamis, dan memandu pemuat kernel OS.

---

## 2. Sejarah dan Evolusi

### Dari Assembler PDP-7 ke SVR4 ELF
Ketika Ken Thompson dan Dennis Ritchie mulai menciptakan Unix pada tahun 1969 di atas komputer Digital Equipment Corporation PDP-7, mereka menulis seluruh sistem operasi dalam bahasa rakitan (assembly). Ketika Bell Labs memperoleh PDP-11 pada tahun 1970, tim tersebut menghadapi kenyataan pahit: setiap baris kode assembly harus ditulis ulang dengan tangan untuk set instruksi prosesor baru yang berbeda tersebut.

Untuk memutus siklus penulisan ulang manual ini, Dennis Ritchie mengembangkan **C** pada tahun 1972, mengembangkannya dari bahasa B milik Thompson yang tanpa tipe (sendirinya diturunkan dari BCPL). Ritchie merancang C dengan dua tujuan utama: ia harus cukup tingkat tinggi untuk mengekspresikan algoritma secara portabel di berbagai arsitektur mesin, namun cukup tingkat rendah untuk menghasilkan instruksi assembly yang efisien dan memanipulasi alamat memori perangkat keras secara langsung.

Seiring matangnya sistem operasi, wadah biner yang dapat dieksekusi mengalami evolusi paralel:
- **`a.out` (Assembler Output, 1970-an)**: Format asli Unix. Terdiri dari header sederhana yang diikuti oleh segmen teks dan data yang berdekatan. Format ini tidak memiliki dukungan bersih untuk pustaka dinamis bersama, metadata debugging, atau berbagai arsitektur prosesor.
- **COFF (Common Object File Format, 1980-an)**: Diperkenalkan pada Unix System V. Meskipun COFF memperkenalkan banyak bagian (section), ia kesulitan menangani kode independen posisi dan menderita kendala format yang kaku.
- **ELF (Executable and Linkable Format, 1990)**: Distandarkan oleh Unix System V Release 4 (SVR4). ELF memisahkan **sections** waktu kompilasi (digunakan oleh compiler dan static linker) dari **segments** waktu muat (digunakan oleh pemuat kernel sistem operasi). Pandangan ganda ini memungkinkan pustaka dinamis independen posisi yang bersih dan menjadi standar universal untuk Linux modern dan sistem operasi mirip-Unix.

### Anatomi Eksekusi Biner
Untuk memahami file biner yang dapat dieksekusi, seorang insinyur menyelidiki bagaimana perangkat keras, kernel, dan compiler berkolaborasi:
- **Application Binary Interface (`ABI`)**: Kontrak biner tingkat rendah yang mengatur bagaimana fungsi melewatkan argumen dalam register (misalnya, `RDI`, `RSI`, `RDX` di System V AMD64), bagaimana stack diselaraskan, dan bagaimana syscall dipanggil.
- **Executable and Linkable Format (`ELF`)**: Wadah terstruktur yang menyimpan kode mesin (`.text`), konstanta hanya-baca (`.rodata`), variabel terinisialisasi (`.data`), dan alokasi nol (`.bss`).
- **Position-Independent Code (`PIC`) dan Executables (`PIE`)**: Menggunakan pengalamatan relatif instruction pointer (`RIP`-relative) sehingga kode mesin dapat dieksekusi di alamat memori arbitrer mana pun, memungkinkan kernel mengacak lokasi biner melalui Address Space Layout Randomization (`ASLR`).
- **Tabel Penautan Dinamis (`GOT` dan `PLT`)**: Stub di Procedure Linkage Table (`PLT`) bekerja bersama dengan slot pointer di Global Offset Table (`GOT`) untuk memungkinkan pengikatan malas (lazy binding) waktu proses fungsi pustaka bersama eksternal.
- **Pengerasan Biner (`RELRO`)**: Relocation Read-Only (`RELRO`) menginstruksikan linker dinamis untuk menandai `GOT` sebagai hanya-baca setelah menyelesaikan simbol, menetralkan eksploitasi korupsi memori.
- **Jalur Pencarian Waktu Proses (`RPATH` dan `RUNPATH`)**: Bidang metadata yang tertanam di bagian `.dynamic` biner ELF yang mendikte di mana `ld.so` mencari pustaka bersama.
- **Virtual Dynamic Shared Object (`vDSO`)**: Halaman memori yang disediakan kernel yang dipetakan ke dalam userspace, memungkinkan panggilan sistem ringan seperti `clock_gettime` dieksekusi secepat panggilan fungsi userspace standar tanpa berpindah konteks ke Ring 0.

---

## 3. Dasar-dasar

### 3.1 Struktur Data Sistem Penting: Big-O dan Matematika Perangkat Keras
**Big-O** ($O(1)$, $O(\log n)$, $O(n)$) asimtotik mengabaikan faktor konstan—tetapi dalam rekayasa sistem, cache DRAM yang hilang (60–100 ns) 100× lebih lambat dibandingkan hit L1 (1 ns), dan pembacaan NVMe (50 $\mu$s) 50.000× lebih lambat.

| Struktur Data | Pencarian / Sisipkan Rata-rata | Kasus Terburuk | Kekuatan Perangkat Keras / Algoritma | Penggunaan Sistem Kanonik |
| :--- | :--- | :--- | :--- | :--- |
| **Tabel Hash** | $O(1)$ / $O(1)$ | $O(n)$ (tabrakan) | Pengalamatan terbuka (linear/Robin Hood) mengemas kunci ke dalam baris cache 64B yang berdekatan. | Cache kernel `dentry`, tabel perutean, pencarian simbol (`.gnu.hash`). |
| **B+ Pohon** | $O(\log_B n)$ | $O(\log_B n)$ | Faktor percabangan tinggi $B$ cocok dengan halaman 4 KB/16 KB; daun yang ditautkan memberikan pemindaian berurutan. | Luasan sistem file (ext4, XFS, Btrfs), indeks basis data (PostgreSQL, InnoDB). |
| **Penyangga Cincin** | $O(1)$ enqueue/dequeue | $O(1)$ | Memperbaiki array yang berdekatan; nol alokasi; SPSC bebas kunci dengan atom `head`/`tail`. | Dering deskriptor NIC/NVMe DMA, log kernel `dmesg`, `io_uring` SQ/CQ. |

**Analisis Matematika & Perangkat Keras**:
1. **Tabel Hash Beralamat Terbuka**: Dengan faktor beban $\alpha = \frac{n}{m} < 1$, pemeriksaan yang diharapkan untuk penelusuran penyelidikan linier yang gagal adalah $\approx \frac{1}{2}\left(1 + \frac{1}{(1-\alpha)^2}\right)$. Mempertahankan $\alpha \le 0.7$ membatasi probe ke ~6 slot yang berdekatan—pas di dalam **satu atau dua baris cache 64-byte**, menghindari penghentian DRAM yang mengejar pointer.
2. **B+ Tree Page-Aligned Height**: Misalkan halaman berukuran 4 KB ($4096$-byte) memiliki header 64-byte dan menyimpan kunci 8-byte + penunjuk anak 8-byte (16 byte/entri). Faktor percabangannya adalah:
   $$B = \left\lfloor \frac{4096 - 64}{16} \right\rfloor = 252$$
   Untuk kunci $N = 10^9$ (1 miliar), tinggi pohon hanya $\lceil \log_{252}(10^9) \rceil = 4$ level! Karena 3 level teratas dapat dengan mudah dimasukkan ke dalam RAM, pencarian apa pun dalam indeks 1 miliar baris memerlukan **paling banyak 1 NVMe I/O**.
3. **Power-of-2 Ring Buffer Bitmasking**: Ketika kapasitas $N = 2^k$ (mis., $N = 8$), menggabungkan indeks melalui modulo (`idx % N`) dikompilasi ke pembagian integer yang mahal (`DIV`, ~20–30 siklus CPU). Menggunakan bitmask (`idx & (N - 1)`) memerlukan **1 siklus** (`AND`). Menggunakan indeks `head` dan `tail` yang tidak ditandatangani dan meningkat secara monoton (hanya disamarkan pada akses array) dengan rapi membedakan kosong (`head == tail`) dari penuh (`(head - tail) == N`) tanpa membuang slot.

```text
Ring Buffer (Capacity N = 8, Power-of-2 Mask: idx & (N - 1)):
+----+----+----+----+----+----+----+----+
| D0 | D1 | D2 |    |    |    | D6 | D7 |
+----+----+----+----+----+----+----+----+
  0    1    2    3    4    5    6    7
                 ^              ^
               head           tail
            (producer)      (consumer)
Empty: head == tail | Full: (head - tail) == N
```


### 3.2 Dasar-dasar Pemrograman C, Tata Letak Memori, dan Penyelarasan Struktur
- **Pointer & Aritmatika**: Pointer `T *p` menyimpan alamat memori virtual. Menambahkan `1` (`p + 1`) akan memajukan alamat sebesar `sizeof(T)` byte (misalnya, `int32_t *p; p + 1` menambahkan 4 byte).
- **Tumpukan vs. Tumpukan**:
  - **Stack**: Bingkai LIFO per pemanggilan fungsi (`RSP` bergerak ke bawah saat masuk, naik saat kembali). Alokasinya adalah 1 instruksi CPU, cache-hot, dan secara otomatis dibebaskan pada `return`—tetapi dibatasi (biasanya 8 MB melalui `ulimit -s`). Mengembalikan pointer ke variabel tumpukan lokal akan membuat **pointer menjuntai**.
  - **Heap**: Memori dinamis melalui `malloc()`/`calloc()`/`realloc()`/`free()` (didukung oleh `brk()` untuk potongan kecil atau `mmap()` untuk alokasi besar $\ge$ 128 KB di glibc). Harus dibebaskan secara eksplisit; lupa menyebabkan **kebocoran memori**, mengosongkan dua kali menyebabkan **bebas ganda** kerusakan tumpukan, dan mengakses memori yang dibebaskan menyebabkan **penggunaan setelah bebas (UAF)**.
- **Struct Padding & Alignment Math**: Kompiler menyisipkan byte padding sehingga anggota $k$-byte berada pada alamat yang habis dibagi $k$ (misalnya, `uint64_t` pada perataan 8-byte), dan memasukkan total ukuran struct ke kelipatan perataan anggota terbesarnya:
  ```c
  // Dibongkar: sizeof(struct bad) == 24 byte (14 byte terbuang!)
  struct buruk { uint8_t a; /* bantalan 7B */ uint64_t b; uint8_t c; /* Bantalan ekor 7B */ };

  // Diurutkan ulang dari yang terbesar ke terkecil: sizeof(struct good) == 16 byte (33% lebih kecil!)
  struct bagus { uint64_t b; uint8_t a; uint8_t c; /* Bantalan ekor 6B */ };
  ```
  Bidang pengurutan ulang cocok dengan elemen **4** `struct good` per baris cache 64 byte, bukan **2**, sehingga secara langsung meningkatkan throughput loop.

---

## 4. Arsitektur

### 4.1 Kompilasi C dan Menghubungkan Pipeline

```mermaid
flowchart LR
    Src["source.c + headers.h"] -->|"1. Preprocessor (cpp)"| PP["Expanded C (.i)"]
    PP -->|"2. Compiler (cc1)"| Asm["Assembly (.s)"]
    Asm -->|"3. Assembler (as)"| Obj["Relocatable Object (.o)<br/>ELF ET_REL"]
    Libs["Static (.a) / Shared (.so) / crt1.o"] --> Linker
    Obj -->|"4. Linker (ld)"| Linker["Symbol Resolution + Relocation"]
    Linker --> ELF["ELF Executable / Shared Object<br/>ET_EXEC or ET_DYN"]
```


### 4.2 Tampilan Ganda ELF: Tampilan Tautan (Bagian) vs. Tampilan Eksekusi (Segmen)
File ELF memiliki dua tabel struktural yang melayani dua konsumen berbeda:
- **Tabel Header Bagian** (digunakan oleh `ld`, `readelf -S`, `gdb`): Mengatur kode dan data secara logis (`.text`, `.rodata`, `.data`, `.bss`, `.symtab`, `.rela.plt`). Biner yang dilucuti dapat menghapus `.symtab`, dan bagian tidak diperlukan saat runtime.
- **Tabel Header Program** (digunakan oleh kernel Linux `execve()` dan `ld-linux.so`): Mengelompokkan bagian dengan izin memori yang cocok ke dalam **Segmen** yang berdekatan (`PT_LOAD`):
  - `R-X` (`PF_R | PF_X`): `.text`, `.plt`, `.rodata` (atau segmen `R--` terpisah).
  - `RW-` (`PF_R | PF_W`): `.data`, `.bss`, `.got`.
  - `PT_INTERP`: Jalur ke tautan dinamis (mis., `/lib64/ld-linux-x86-64.so.2`).
  - `PT_GNU_STACK`: Menandai tumpukan yang tidak dapat dieksekusi (`RW-`, mencegah eksekusi kode shell pada tumpukan).

---

## 5. Mekanisme Internal

### 5.1 Tautan Dinamis: GOT, PLT, dan Lazy Binding
Karena perpustakaan bersama (`libc.so.6`) dimuat di alamat virtual acak (ASLR) saat runtime, `.text` dalam biner tidak dapat melakukan hardcode alamat `printf()`. Sebaliknya, `.text` memanggil `printf@plt`.

**Jejak Pengikatan Malas Langkah-demi-Langkah (x86_64)**:
1. **Situs panggilan (`.text`)**: `call printf@plt` melompat ke stub `.plt` yang hanya bisa dibaca.
2. **PLT stub (`.plt`)**: Menjalankan `jmp *GOT[3]` (lompatan tidak langsung melalui entri `.got.plt` yang dapat ditulis untuk `printf`).
3. **Hanya Panggilan Pertama**: Awalnya, `GOT[3]` menunjuk kembali ke **instruksi berikutnya** di `printf@plt` (`PLT[n]+6`)! Eksekusi jatuh ke:
   - `push <reloc_index>` (mengidentifikasi `printf` di `.rela.plt`)
   - `jmp PLT[0]` (rintisan penyelesai umum)
4. **Resolver (`PLT[0]` $\to$ `ld-linux.so`)**: `PLT[0]` mendorong `GOT[1]` (alamat `link_map` biner ini) dan melompat ke `*GOT[2]` (`_dl_runtime_resolve` di dalamnya `ld-linux.so`).
5. **Patch & Execute**: `_dl_runtime_resolve` mencari `printf` di `libc.so.6`, menulis alamat virtual sebenarnya ke `GOT[3]`, dan melompat ke `printf()`.
6. **Panggilan Berikutnya**: `call printf@plt` $\to$ `jmp *GOT[3]` melompat **langsung** ke `printf()` dalam 1 lompatan tidak langsung!

```mermaid
sequenceDiagram
    participant Code as .text (call printf@plt)
    participant PLT as .plt stub (R-X)
    participant GOT as .got.plt (RW-)
    participant LD as ld-linux.so (_dl_runtime_resolve)
    participant Libc as libc.so.6 (printf)

    Code->>PLT: 1. Jump to printf@plt
    PLT->>GOT: 2. Indirect jmp *GOT[printf]
    Note over GOT: First call: GOT points back to PLT+6!
    GOT->>LD: 3. Push reloc index -> call _dl_runtime_resolve
    LD->>GOT: 4. Patch GOT[printf] with real libc address
    LD->>Libc: 5. Jump to printf()
    Note over Code,Libc: Subsequent calls jump directly: PLT -> GOT -> printf()
```


Ketika dikompilasi dengan **Full RELRO** (`-Wl,-z,relro,-z,now`), `ld-linux.so` menyelesaikan *semua* simbol saat startup sebelum `main()` berjalan dan menandai `.got` read-only (`mprotect`), menghilangkan eksploitasi GOT overwrite.

### 5.2 Perpustakaan Statis vs. Dinamis & Urutan Pencarian
- **Perpustakaan Statis (`libfoo.a`)**: Arsip `ar` dari file `.o`. Salinan `ld` menggunakan kode objek langsung ke executable akhir. Ketergantungan waktu proses nol, biner yang lebih besar, dan patch keamanan memerlukan kompilasi ulang setiap biner.
- **Perpustakaan Bersama (`libfoo.so`)**: Dikompilasi dengan `-fPIC -shared`. Dipetakan sekali dalam RAM fisik dan dibagikan ke seluruh proses melalui Kernel Page Cache.
- **Prioritas Pencarian `ld-linux.so`**:
  1. `DT_RPATH` di dalam biner ELF (tidak digunakan lagi; menggantikan `LD_LIBRARY_PATH`!).
  2. Variabel lingkungan `LD_LIBRARY_PATH` (diabaikan untuk biner `setuid`/`setgid`).
  3. `DT_RUNPATH` di dalam biner ELF (pengganti modern untuk `RPATH`).
  4. `/etc/ld.so.cache` (indeks biner yang dibuat oleh `ldconfig` dari `/etc/ld.so.conf.d/*.conf`).
  5. Jalur sistem default (`/lib`, `/usr/lib`, `/lib64`, `/usr/lib64`).

### 5.3 Panggilan Sistem ABI (x86_64 Sistem V AMD64)
- **Panggilan Fungsi Pengguna**: Argumen dalam `RDI`, `RSI`, `RDX`, `RCX`, `R8`, `R9`; kembali dalam `RAX`; tumpukan 16-byte disejajarkan sebelum `CALL`.
- **Kernel `SYSCALL`**: Nomor panggilan sistem di `RAX` (misalnya, `1` = `write`, `59` = `execve`); argumen dalam `RDI`, `RSI`, `RDX`, **`R10`** (menggantikan `RCX` karena `SYSCALL` menimpa `RCX` dengan return `RIP` dan `R11` dengan `RFLAGS`), `R8`, `R9`. Pengembalian kernel menghasilkan `RAX` (`-4095..-1` negatif menunjukkan `-errno`, yang diterjemahkan oleh glibc menjadi `-1` dan menetapkan `errno` thread-lokal).

---

## 6. Ketergantungan

Pengembangan C dan inspeksi ELF/syscall memerlukan:
- **Paket**:
  - `gcc` / `clang` (driver kompiler)
  - `binutils` (`ld`, `as`, `readelf`, `objdump`, `nm`, `strip`, `ar`, `strings`)
  - `glibc` (`libc6` / `libc-bin` di Debian; `glibc` / `glibc-common` di RHEL) menyediakan `ld-linux-x86-64.so.2`, `ldd`, `ldconfig`
  - `strace` (paket `strace`)
- **Subsistem Kernel**: `binfmt_elf` (kernel ELF loader), `ptrace` (digunakan oleh `strace` dan `gdb`), `vDSO`.
- **Izin**: Memeriksa biner sendiri tidak memiliki hak istimewa; `strace -p <pid>` pada proses lain memerlukan kepatuhan UID dan `kernel.yama.ptrace_scope` yang sama (atau `root` / `CAP_SYS_PTRACE`).

---

## 7. Antarmuka Baris Perintah

### Tabel Ringkasan Referensi Cepat 13 Dimensi

| Dimensi | `readelf` | `objdump` | `ldd` | `strace` |
| :--- | :--- | :--- | :--- | :--- |
| **1. Identitas Biner** | `/usr/bin/readelf` (`binutils`) | `/usr/bin/objdump` (`binutils`) | `/usr/bin/ldd` (`libc-bin` / `glibc-common`) | `/usr/bin/strace` (`strace`) |
| **2. Tujuan** | Mengurai header, segmen, bagian, relokasi ELF mentah | Membongkar kode mesin dan membuang bagian | Mencantumkan dependensi perpustakaan bersama & jalur yang diselesaikan | Mencegat syscall, args, `errno`, dan sinyal |
| **3. Sintaks** | `readelf [options] <elf-file>` | `objdump [options] <objfile>` | `ldd [options] <file>...` | `strace [options] <cmd> \| -p <pid>` |
| **4. Opsi Utama** | `-h`, `-l`, `-S`, `-d`, `-s`, `-r`, `-W` | `-d`, `-D`, `-M intel`, `-S`, `-T` | `-v`, `-u`, `-r` | `-f`, `-e trace=...`, `-T`, `-tt`, `-c`, `-s <len>` |
| **5. Masukan** | File ELF (`.o`, `.so`, eksekutif, inti) | File objek, `.so`, atau ELF exec | Biner ELF yang terhubung secara dinamis / `.so` | Perintah target atau menjalankan PID |
| **6. Keluaran** | Metadata ELF terstruktur di `stdout` | Pembongkaran daftar di `stdout` | `lib => path (addr)` di `stdout` | Pelacakan panggilan syscall pada `stderr` (atau `-o file`) |
| **7. Efek Samping** | Hanya baca | Hanya baca | **Peringatan**: dapat menjalankan `PT_INTERP` | kustom `ptrace` menjeda target dua kali/syscall (overhead tinggi) |
| **8. Izin** | Izin baca sesuai target | Izin baca sesuai target | Tidak memiliki hak istimewa | Peluncuran: tidak memiliki hak istimewa; `-p`: UID / `root` yang sama |
| **9. Kode Keluar** | `0` oke, `1` hilang/bukan ELF | `0` oke, file/lengkungan `1` tidak valid | `0` oke, `1` statis/tidak dinamis | Kode keluar target cermin (`1` pada lampiran gagal) |
| **10. Verifikasi** | `file <binary>` | `nm -n <binary>` / `readelf -s` | `readelf -d <bin> \| grep NEEDED` | Cocokkan `ENOENT`/`EACCES` dengan file/izin yang hilang |
| **11. Diagnosis Kesalahan** | `Not an ELF file` -> skrip atau `.a` | `File format not recognized` -> lengkungan asing | `not found` -> lib hilang/arch/cache salah | `Operation not permitted` -> `ptrace_scope=1` |
| **12. Penemuan** | `man 1 readelf`, `readelf --help` | `man 1 objdump`, `objdump --help` | `man 1 ldd`, `ldd --help` | `man 1 strace`, `strace --help` |
| **13. Catatan Distro** | Identik di Debian & RHEL | Identik di Debian & RHEL | `/lib/x86_64-linux-gnu` (Deb) vs `/lib64` (RHEL) | Identik di Debian & RHEL |

---

### 7.1 `readelf` — Perincian Pedagogis Mendalam

- **A. Masalah & Motivasi**: Ketika biner gagal dimuat (`No such file or directory` di Alpine), tidak memiliki pengerasan RELRO, atau resolusi simbol gagal, Anda memerlukan parser otoritatif yang membaca byte ELF mentah secara langsung tanpa bergantung pada abstraksi `libbfd`.
- **B. Identitas Perintah**: `/usr/bin/readelf` (`binutils`).
- **C. Tata Bahasa Sintaks**: `readelf [options] <elf-file>` — setidaknya satu tanda tampilan (`-h`, `-l`, `-S`, `-d`, `-s`, `-r`, `-a`) dan satu file target bersifat wajib.
- **D. Penjelasan Token demi Token**:
  ``` pesta
  readelf -W -d /usr/bin/ls | grep -E "DIPERLUKAN|RUNPATH|BIND_NOW"
  ```
  - `-W` (`--wide`): Menonaktifkan pemotongan 80 kolom sehingga nama simbol panjang dan jalur perpustakaan dicetak secara penuh. Menghilangkan `-W` memotong simbol tengah keluaran!
  - `-d` (`--dynamic`): Membuang bagian `.dynamic` (memerlukan perpustakaan bersama, `RUNPATH`, `BIND_NOW` / flag RELRO penuh).
  - `/usr/bin/ls`: Biner ELF target.
  - `| grep -E "NEEDED|RUNPATH|BIND_NOW"`: Memfilter `stdout` ke entri ketergantungan dan pengerasan.
- **E. Analisis Keputusan Rekayasa**: Lebih memilih `readelf` daripada `objdump` untuk metadata struktural ELF (`PT_INTERP`, `PT_GNU_RELRO`, `.dynamic`, relokasi) karena `readelf` mem-parsing ELF secara langsung dan bekerja bahkan pada file ELF yang rusak atau non-native-endian. Gunakan `objdump` untuk pembongkaran.
- **F. Semantik Input & Output**: Membaca file ELF target; menulis tabel terstruktur ke `stdout` dan kesalahan ke `stderr`. Sepenuhnya hanya dapat dibaca dan aman pada biner yang tidak tepercaya. Keluar dari kode `0` jika berhasil, `1` jika file hilang atau tidak memiliki sihir ELF (`7f 45 4c 46`).
- **G. Eksekusi & Pengamatan**:
  - Perintah: `readelf -h /bin/ls | grep -E "Class:|Type:|Machine:|Entry"`
  - Contoh Keluaran:
    ```teks
      Kelas: ELF64
      Jenis: DYN (file Eksekusi Independen Posisi)
      Mesin: Perangkat Mikro Tingkat Lanjut X86-64
      Alamat titik masuk: 0x6ab0
    ```
- **H. Variasi & Contoh Kontra**:
  - `readelf -l <bin>`: Memeriksa Header Program (segmen) untuk memverifikasi `PT_INTERP` dan `GNU_STACK` (`RW` vs `RWE`).
  - Contoh tandingan: Menjalankan `readelf -h /usr/bin/ldd` gagal dengan `readelf: Error: Not an ELF file` karena `ldd` adalah skrip shell, bukan biner ELF!
- **SAYA. Verifikasi & Pemecahan Masalah**: Periksa ulang `Type:` dengan `file <binary>`. Jika `readelf -s` tidak menunjukkan `.symtab`, binernya adalah `strip`ped; gunakan `readelf --dyn-syms` untuk memeriksa `.dynsym` (yang tidak dapat dihapus untuk biner dinamis).
- **J. Penemuan & Transfer**: `man 1 readelf`, `readelf --help`.

---

### 7.2 `objdump` — Perincian Pedagogis Mendalam

- **A. Masalah & Motivasi**: Untuk memverifikasi pengoptimalan kompiler, memeriksa penggunaan register konvensi pemanggilan, atau melacak stub `.plt` dan lompatan GOT, teknisi harus menerjemahkan byte kode mesin mentah di `.text` dan `.plt` kembali ke rakitan yang dapat dibaca manusia.
- **B. Identitas Perintah**: `/usr/bin/objdump` (`binutils`).
- **C. Tata Bahasa Sintaks**: `objdump [options] <objfile>` — memerlukan tanda tindakan (`-d`, `-D`, `-S`, `-T`, `-h`) dan objek/file ELF.
- **D. Penjelasan Token demi Token**:
  ``` pesta
  objdump -d -M intel -j .plt /bin/ls | kepala -n 20
  ```
  - `-d` (`--disassemble`): Membongkar bagian **yang dapat dieksekusi** saja (`.text`, `.plt`, `.init`). Menggunakan `-D` membongkar *semua* bagian (termasuk data sebagai instruksi yang tidak masuk akal).
  - `-M intel`: Mengalihkan output ke sintaks Intel (`mov rax, rdi` — tujuan terlebih dahulu) dan bukan sintaksis AT&T default GNU (`mov %rdi, %rax` — sumber terlebih dahulu).
  - `-j .plt` (`--section=.plt`): Membatasi pembongkaran hanya pada bagian `.plt`, menghindari megabita keluaran `.text`.
  - `/bin/ls`: File ELF sasaran.
- **E. Analisis Keputusan Rekayasa**: Gunakan `objdump -d -M intel` untuk pembongkaran statis dan `-S` untuk perakitan yang disisipkan sumber (bila dikompilasi dengan `-g`). Untuk pembongkaran runtime langsung dengan nilai register, gunakan `gdb` (`disas /m main`).
- **F. Semantik Input & Output**: Membaca ELF/COFF/Mach-O melalui `libbfd`. Menulis alamat virtual, opcode hex, dan mnemonik ke `stdout`. Hanya baca; keluar dari `0` jika berhasil, `1` pada file yang tidak valid.
- **G. Eksekusi & Pengamatan**:
  - Perintah: `objdump -d -M intel -j .plt /bin/ls | head -n 14`
  - Contoh Keluaran:
    ```teks
    0000000000004020 <.plt>:
        4020: ff 35 7a 6f 01 00 tekan QWORD PTR [rip+0x16f7a] # GOT[1]
        4026: f2 ff 25 7b 6f 01 00 bnd jmp QWORD PTR [rip+0x16f7b] # GOT[2] (_dl_runtime_resolve)
    ```
- **H. Variasi & Contoh Kontra**:
  - Contoh tandingan: Menjalankan `objdump -S` pada biner yang dikompilasi *tanpa* `-g` hanya mencetak rakitan—tidak ada baris sumber C yang muncul karena info debug DWARF tidak ada.
- **SAYA. Verifikasi & Pemecahan Masalah**: `File format not recognized` pada biner ARM64 pada host x86_64 berarti Anda memerlukan `binutils-multiarch` (Debian) atau `objdump` silang.
- **J. Penemuan & Transfer**: `man 1 objdump`, `objdump --help`.

---

### 7.3 `ldd` — Perincian Pedagogis Mendalam

- **A. Masalah & Motivasi**: Biner yang tertaut secara dinamis yang berjalan pada mesin build sering kali gagal dalam produksi dengan `error while loading shared libraries: libfoo.so: cannot open shared object file`. `ldd` mengungkapkan grafik ketergantungan `.so` yang tepat dan tempat `ld-linux.so` menyelesaikan setiap perpustakaan.
- **B. Identitas Perintah**: `/usr/bin/ldd` (pembungkus skrip shell memanggil `ld-linux.so` dengan `LD_TRACE_LOADED_OBJECTS=1`; paket: `libc-bin` di Debian/Ubuntu, `glibc-common` di RHEL).
- **C. Tata Bahasa Sintaks**: `ldd [options] <file>...`
- **D. Penjelasan Token demi Token**:
  ``` pesta
  ldd -u -r /bin/ls
  ```
  - `-u`: Laporan **dependensi langsung yang tidak digunakan** (perpustakaan tertaut ke `NEEDED` yang simbolnya tidak pernah dipanggil—kandidat untuk `-Wl,--as-needed`).
  - `-r`: Melakukan relokasi data dan fungsi serta melaporkan **simbol yang hilang** (`undefined symbol`). Menghilangkan `-r` hanya akan memeriksa apakah file `.so` ada, bukan simbol yang cocok!
  - `/bin/ls`: Target dinamis yang dapat dieksekusi atau `.so`.
- **E. Analisis Keputusan Rekayasa**: Gunakan `ldd` untuk biner lokal tepercaya saat Anda ingin melihat *jalur sistem file yang terselesaikan* (melalui `RUNPATH` dan `/etc/ld.so.cache`). **Jangan pernah menjalankan `ldd` pada biner yang tidak tepercaya**—format biner yang salah dengan `PT_INTERP` khusus dapat mengeksekusi kode arbitrer! Untuk biner yang tidak tepercaya, selalu gunakan `readelf -d <bin> | grep NEEDED`.
- **F. Semantik Input & Output**: Memanggil linker dinamis dalam mode pelacakan; mencetak `libname.so => /path/to/lib.so (0xaddr)` ke `stdout`. Keluar dari kode `0` jika berhasil, `1` jika file statis (`not a dynamic executable`).
- **G. Eksekusi & Pengamatan**:
  - Perintah: `ldd /bin/ls`
  - Contoh Keluaran:
    ```teks
            linux-vdso.so.1 (0x00007ffc...)
            libselinux.so.1 => /lib/x86_64-linux-gnu/libselinux.so.1 (0x00007f...)
            libc.so.6 => /lib/x86_64-linux-gnu/libc.so.6 (0x00007f...)
            /lib64/ld-linux-x86-64.so.2 (0x00007f...)
    ```
- **H. Variasi & Contoh Kontra**:
  - Contoh balasan: Menjalankan `ldd` pada biner Go yang dibuat dengan `CGO_ENABLED=0` akan mencetak `not a dynamic executable` dan keluar dari `1`.
- **SAYA. Verifikasi & Pemecahan Masalah**: `libfoo.so => not found` berarti perpustakaan tidak ada, arsitektur salah (32-bit vs 64-bit), atau direktorinya hilang dari `RUNPATH` / `/etc/ld.so.cache`.
- **J. Penemuan & Transfer**: `man 1 ldd`, `ldd --help`.

---

### 7.4 `strace` — Perincian Pedagogis Mendalam

- **A. Masalah & Motivasi**: Ketika aplikasi gagal secara diam-diam, hang, atau membuka file konfigurasi yang salah tanpa mencatat kesalahan, pembacaan kode sumber menjadi lambat. `strace` mencegat setiap `SYSCALL` di batas Ring 3 / Ring 0, menunjukkan jalur file yang tepat, soket jaringan, kode `errno`, dan durasi panggilan sistem.
- **B. Identitas Perintah**: `/usr/bin/strace` (`strace`).
- **C. Tata Bahasa Sintaks**: `strace [options] <command [args]> | -p <pid>` — opsi harus muncul **sebelum** `<command>` (opsi setelah `<command>` diteruskan ke target!).
- **D. Penjelasan Token demi Token**:
  ``` pesta
  strace -f -tt -T -s 256 -e trace=file -o /tmp/trace.log ls /etc/hosts
  ```
  - `-f`: Mengikuti proses anak dan thread yang dibuat melalui `fork()`/`clone()`. Menghilangkan `-f` akan melewatkan proses pekerja!
  - `-tt`: Mencetak cap waktu jam dinding presisi mikrodetik (`HH:MM:SS.uuuuuu`).
  - `-T`: Mencetak waktu yang dihabiskan *di dalam* setiap panggilan sistem dalam `<0.000015>` detik di akhir baris.
  - `-s 256`: Meningkatkan batas pemotongan string dari 32 byte menjadi 256 byte sehingga jalur file lengkap dan buffer terlihat.
  - `-e trace=file`: Memfilter ke syscall terkait file (`openat`, `stat`, `access`, `unlink`), mengurangi kebisingan.
  - `-o /tmp/trace.log`: Menulis keluaran jejak ke file alih-alih mencampurkannya dengan `stderr` target.
- **E. Analisis Keputusan Rekayasa**: Gunakan `strace` untuk men-debug kegagalan startup, konfigurasi yang hilang, dan kesalahan izin. Karena `ptrace` menghentikan target **dua kali per panggilan sistem** (masuk dan keluar), `strace` dapat memperlambat beban kerja berat panggilan sistem sebesar 10–50×—tidak pernah menjalankan `strace` tanpa filter pada database produksi throughput tinggi; gunakan **`perf trace`** atau **eBPF (`bpftrace`)** untuk pelacakan produksi dengan overhead rendah, dan **`ltrace`** saat Anda memerlukan panggilan perpustakaan userspace (`malloc`, `strcmp`) sebagai ganti panggilan syscall kernel.
- **F. Semantik Input & Output**: Dilampirkan melalui `ptrace(2)`. Menulis jejak ke `stderr` (atau `-o`). Status keluar mencerminkan perintah yang dilacak (atau `1` saat lampiran gagal).
- **G. Eksekusi & Pengamatan**:
  - Perintah: `strace -e trace=openat,write ls /nonexistent 2>&1 | tail -n 5`
  - Contoh Keluaran:
    ```teks
    openat(AT_FDCWD, "/nonexistent", O_RDONLY|O_NONBLOCK|...) = -1 ENOENT (Tidak ada file atau direktori seperti itu)
    write(2, "ls: tidak dapat mengakses '/tidak ada'...", 55) = 55
    ```
- **H. Variasi & Contoh Kontra**:
  - `strace -c <cmd>`: Menggabungkan tabel ringkasan jumlah syscall, total waktu, dan jumlah kesalahan—ideal untuk mendeteksi badai syscall.
  - Contoh balasan: Menjalankan `strace ls -f` meneruskan `-f` ke `ls`, bukan `strace`; selalu beri tanda `strace` *sebelum* `ls`.
- **SAYA. Verifikasi & Pemecahan Masalah**: `ptrace(PTRACE_SEIZE, ...): Operation not permitted` saat menggunakan `-p <pid>` berarti `kernel.yama.ptrace_scope=1` memblokir lampiran non-anak; jalankan sebagai `root` atau luncurkan proses di bawah `strace`.
- **J. Penemuan & Transfer**: `man 1 strace`, `strace --help`.

---

## 8. Bahasa Konfigurasi (`/etc/ld.so.conf.d/*.conf` dan Petunjuk Linker)

### 8.1 Konfigurasi Dynamic Linker (`/etc/ld.so.conf` dan `/etc/ld.so.conf.d/*.conf`)
- **Parser**: `ldconfig(8)` membaca `/etc/ld.so.conf` dan mengkompilasi `/etc/ld.so.cache` yang diindeks hash biner, yang merupakan `ld-linux.so` `mmap()` pada permulaan proses.
- **Sintaks Tingkat Karakter**:
  - **Entri Direktori**: Satu jalur direktori absolut per baris (mis., `/usr/local/lib64`), diakhiri oleh `\n`. Spasi di depan/belakang dipangkas.
  - **Komentar**: Setiap baris yang dimulai dengan `#` (atau berisi `#` setelah spasi) dianggap sebagai komentar dan diabaikan.
  - **Globbing (`include`)**: Direktif `include <pattern>` memuat file yang cocok secara rekursif (`/etc/ld.so.conf` standar berisi `include /etc/ld.so.conf.d/*.conf`).
  - **Kemampuan Perangkat Keras (`hwcap`)**: Pustaka filter token `hwcap <bit> <name>` opsional berdasarkan kemampuan CPU.
- **Cakupan & Prioritas**:
  - Seluruh sistem di semua biner ELF yang terhubung secara dinamis.
  - File `/etc/ld.so.conf.d/*.conf` diproses dalam **urutan abjad** (`00-libc.conf` sebelum `99-local.conf`).
  - Saat runtime, `/etc/ld.so.cache` ditimpa oleh `DT_RPATH` > `LD_LIBRARY_PATH` > `DT_RUNPATH`.
- **Validasi, Muat Ulang, dan Perilaku Kesalahan**:
  - **Dry-run / Inspect**: `sudo ldconfig -N -X` (tidak membangun kembali cache atau memperbarui symlink) atau `ldconfig -p | grep <libname>` (membuang entri `/etc/ld.so.cache` yang aktif).
  - **Muat ulang**: `sudo ldconfig -v` segera membangun kembali `/etc/ld.so.cache` dan mencetak direktori yang ditemukan dan symlink soname.
  - **Semantik Kesalahan**: Direktori yang tidak ada yang tercantum dalam file `.conf` **dilewati secara diam-diam** oleh `ldconfig` tanpa gagal. Jangan pernah menambahkan `.` (direktori saat ini) ke `/etc/ld.so.conf`, karena ini memungkinkan serangan eskalasi/pembajakan hak istimewa yang sepele.

---

## 9. Instalasi dan Implementasi

### Pengaturan & Kompilasi Rantai Alat Manual dengan Pengerasan
Instal rantai alat C/ELF:
- **Debian/Ubuntu**: `sudo apt-get install -y build-essential binutils strace gdb`
- **Keluarga RHEL**: `sudo dnf install -y gcc make binutils strace gdb`

Kompilasi program C dengan peringatan lengkap, simbol debugging, dan flag pengerasan ELF modern:

```bash
gcc -Wall -Wextra -O2 -g \
    -fPIE -pie \
    -fstack-protector-strong \
    -D_FORTIFY_SOURCE=2 \
    -Wl,-z,relro,-z,now \
    -o app app.c
```

Bangun dan daftarkan perpustakaan bersama khusus secara manual:

```bash
gcc -fPIC -shared -Wall -O2 -o libcalc.so calc.c
sudo cp libcalc.so /usr/local/lib/
echo "/usr/local/lib" | sudo tee /etc/ld.so.conf.d/local.conf
sudo ldconfig
```


---

## 10. Verifikasi dan Validasi

1. **Verifikasi Jenis ELF & Mitigasi Keamanan**:
   ``` pesta
   readelf -h aplikasi | grep -E "Jenis:|Entri"
   readelf -l aplikasi | grep -E "INTERP|GNU_STACK|GNU_RELRO"
   readelf -d aplikasi | grep -E "DIPERLUKAN|BIND_NOW|RUNPATH"
   ```
   Yang diharapkan: `Type: DYN (Position-Independent Executable file)`, `GNU_STACK` adalah `RW` (bukan `RWE`), dan `BIND_NOW` hadir (RELRO Penuh).
2. **Verifikasi Resolusi Perpustakaan Bersama**:
   `ldd ./app` -> Setiap `lib*.so` memutuskan ke jalur yang ada dengan garis nol `not found`.
3. **Verifikasi Perilaku Syscall**:
   `strace -e trace=file ./app` -> Mengonfirmasi jalur persis yang dibuka dan membersihkan `exit_group(0)`.

---

## 11. Pemecahan masalah

### Metode Diagnostik Biner & Runtime Terstruktur 10 Langkah
1. **Menangkap kegagalan yang sebenarnya**: Kesalahan waktu kompilasi, waktu tautan `undefined reference`, waktu muat `cannot open shared object`, atau waktu proses `SIGSEGV`/`SIGABRT`.
2. **Verifikasi jenis & arsitektur file**: `file <binary>` (periksa x86_64 vs. aarch64, statis vs. dinamis).
3. **Periksa penerjemah ELF (`PT_INTERP`)**: `readelf -l <bin> | grep interpreter` (`/lib64/ld-linux-x86-64.so.2` yang hilang di dalam wadah Alpine `musl` menyebabkan `No such file or directory` menyesatkan di `execve`).
4. **Periksa resolusi perpustakaan bersama**: `ldd <bin>` atau `readelf -d <bin> | grep -E "NEEDED|RPATH|RUNPATH"`.
5. **Periksa cache `ldconfig`**: `ldconfig -p | grep <missing_lib>`.
6. **Periksa simbol yang hilang**: `nm -D <lib.so>` vs. `readelf -s <bin> | grep UND` (mendeteksi ketidakcocokan ABI atau kerusakan nama C++).
7. **Lacak panggilan sistem runtime**: `strace -f -e trace=file,memory ./<bin>` untuk melihat `openat()` atau `mmap()` yang gagal.
8. **Diagnosis `SIGSEGV` / `SIGABRT`**: Kompilasi dengan `-fsanitize=address,undefined -g` (ASan/UBSan) atau periksa core dump dengan `gdb ./<bin> core` (`bt`).
9. **Periksa `ulimit` dan tumpukan**: `ulimit -s` (tumpukan overflow dari rekursi dalam atau array lokal yang besar).
10. **Verifikasi flag rantai alat/linker**: Pastikan `-l<lib>` muncul *setelah* file objek pada baris perintah `gcc` (GNU `ld` menyelesaikan arsip statis dari kiri ke kanan).

### Mode Kegagalan Umum
- **Alpine vs. glibc `No such file or directory`**: Mengeksekusi biner glibc yang tertaut secara dinamis di dalam container Alpine gagal dengan `exec: No such file or directory`—bukan karena binernya hilang, namun karena `PT_INTERP` (`/lib64/ld-linux-x86-64.so.2`) tidak ada di `musl` Alpine.
- **Link-Order `undefined reference`**: `gcc -lm main.o` gagal pada linker statis/ketat karena `ld` memindai `libm` sebelum melihat referensi `sin()` milik `main.o` yang belum terselesaikan. Selalu letakkan pustaka *setelah* objek: `gcc main.o -lm`.
- **Gunakan-Setelah-Gratis / Buffer Overflow**: Merusak metadata potongan `malloc`, menyebabkan kerusakan tertunda di dalam `free()` (`double free or corruption`) jauh dari bug sebenarnya.

---

## 12. Keamanan

- **Mitigasi Korupsi Memori**:
  - **ASLR + PIE (`-fPIE -pie`)**: Mengacak alamat dasar `.text`, `.got`, heap, dan stack pada setiap `execve()`.
  - **NX / `PT_GNU_STACK`**: Menandai tumpukan dan heap yang tidak dapat dieksekusi (`W^X` — Tulis XOR Eksekusi).
  - **Stack Canaries (`-fstack-protector-strong`)**: Menempatkan nilai penjaga acak (`%fs:0x28`) sebelum alamat pengirim yang disimpan di tumpukan; diperiksa sebelum `RET`.
  - **RELRO Penuh (`-Wl,-z,relro,-z,now`)**: Menyelesaikan GOT saat startup dan menandainya hanya-baca, mencegah pembajakan GOT.
- **Risiko `LD_PRELOAD` & `LD_LIBRARY_PATH`**: Mengizinkan memasukkan objek bersama yang sewenang-wenang ke dalam proses yang terhubung secara dinamis. `ld-linux.so` Linux secara otomatis menghapus biner `LD_PRELOAD` dan `LD_LIBRARY_PATH` ketika menjalankan binari `setuid`/`setgid` (`AT_SECURE=1` di vektor bantu). Jangan pernah menyematkan jalur relatif (`.`) di `RPATH` atau `/etc/ld.so.conf`.

---

## 13. Rekayasa Lanjutan

- **Struktur Data Cache-Line-Aware & Pengepakan `struct`**: Mengganti daftar tertaut yang mengejar penunjuk (sisipan `O(1)`, lokalitas cache yang buruk) dengan tabel hash beralamat terbuka atau buffer cincin datar meningkatkan throughput sebesar 5–20× pada CPU modern karena pengambilan awal sekuensial perangkat keras.
- **Zero-Copy & `vDSO`**: Sistem C berkinerja tinggi menghindari salinan kernel-ke-pengguna menggunakan `mmap()`, `sendfile()`, `splice()`, dan `io_uring` shared ring buffer, sedangkan `vDSO` memungkinkan `clock_gettime()` membaca kernel yang diperbarui Waktu TSC langsung di Ring 3 (~15 ns vs. ~100+ ns untuk syscall penuh).
- **Pengorbanan Statis vs. Dinamis dalam Kontainer**: Penautan statis (`musl` atau Go) menghasilkan gambar `scratch` mandiri tanpa permukaan serangan `ld.so`, sedangkan penautan dinamis (`glibc`) memungkinkan patching keamanan terpusat dan jejak Cache Halaman bersama di seluruh host multi-proses yang padat.

---

## 14. Laboratorium Praktek

### Lab A3-1: Tata Letak Memori C, Inspeksi ELF GOT/PLT, dan Injeksi Kesalahan `strace`/`ldd`

1. **Tujuan Pembelajaran**: Kompilasi C ke ELF, periksa bagian/segmen/GOT/PLT dengan `readelf` dan `objdump`, dan diagnosis perpustakaan bersama yang hilang dan skenario kesalahan memori.
2. **Pengetahuan yang Diperlukan**: Bagian 3–8 modul ini.
3. **Lingkungan yang Diperlukan**: VM Linux dengan `gcc`, `binutils`, `strace`, dan `libc-bin`/`glibc-common`.
4. **Topologi Sistem**:
   ```teks
   [halo.c] --(gcc)--> [halo ELF] --(PT_INTERP: ld-linux.so)--> [libdemo.so + libc.so.6]
   ```
5. **Rencana Pengalamatan & Penamaan**: Direktori kerja `~/lab-a3/`.
6. **Kondisi Awal**: Bersihkan direktori `mkdir -p ~/lab-a3 && cd ~/lab-a3`.
7. **Tugas**:
   - **Tugas 1**: Membuat `libdemo.c` (`int add(int a, int b) { return a + b; }`) dan `main.c` yang memanggil `add(2, 3)` dan `printf()`. Kompilasi `libdemo.so` (`gcc -fPIC -shared -o libdemo.so libdemo.c`) dan `main` (`gcc -o main main.c -L. -ldemo -Wl,-rpath,'$ORIGIN'`).
   - **Tugas 2**: Periksa `readelf -h main`, `readelf -l main`, dan `readelf -d main` (verifikasi `NEEDED` dan `RUNPATH`).
   - **Tugas 3**: Bongkar `main` dan `.plt` dengan `objdump -d -M intel main | grep -A 20 "<main>:"`.
   - **Tugas 4**: Melacak `main` dengan `strace -e trace=openat,mmap,write ./main` untuk mengamati pemetaan `ld-linux.so` `libdemo.so` dan `libc.so.6` sebelum `write(1, ...)`.
8. **Perilaku yang Diharapkan**: `./main` mencetak `5` dan keluar dari `0`; `readelf -d` menampilkan `libdemo.so` dan `$ORIGIN` di `RUNPATH`.
9. **Perintah Verifikasi & Hasil yang Diharapkan**:
   - `ldd ./main` -> `libdemo.so => .../lab-a3/libdemo.so`.
10. **Skenario Kegagalan (Injeksi Kesalahan yang Disengaja)**:
    - *Skenario A (Jalur Pustaka Bersama yang Rusak)*: Kompilasi ulang `main` **tanpa** `-Wl,-rpath,'$ORIGIN'` (`gcc -o main_broken main.c -L. -ldemo`). Jalankan `./main_broken` dan amati `error while loading shared libraries: libdemo.so: cannot open shared object file`.
    - *Skenario B (Bug Stack/Heap dengan ASan)*: Kompilasi cuplikan C 5 baris dengan penulisan heap di luar batas menggunakan `gcc -fsanitize=address -g bug.c -o bug` dan amati AddressSanitizer yang menunjukkan dengan tepat offset baris dan byte.
11. **Panduan Mengatasi Masalah Sistematis**:
    - Jalankan `ldd ./main_broken` -> konfirmasi `libdemo.so => not found`.
    - Jalankan `readelf -d ./main_broken | grep -E "NEEDED|RUNPATH"` -> konfirmasi tidak ada `RUNPATH` yang tertanam.
    - Perbaiki melalui `LD_LIBRARY_PATH=. ./main_broken`, kompilasi ulang dengan `RUNPATH`, atau instal `libdemo.so` ke `/usr/local/lib` + `sudo ldconfig`.
12. **Pembersihan dan Pemulihan**: `rm -rf ~/lab-a3`.
13. **Eksperimen Lebih Lanjut**: Bandingkan `readelf -r main` dengan dan tanpa `-Wl,-z,relro,-z,now` untuk mengamati `.rela.plt` berpindah ke `.rela.dyn` di bawah RELRO Penuh.

---

## 15. Penilaian

| Tingkat | Kompetensi | Pertanyaan / Perintah Praktis | Jawaban/Verifikasi yang Diharapkan |
| :--- | :--- | :--- | :--- |
| **Tingkat 1** | **Operator** | Perintah mana yang mencantumkan dependensi pustaka bersama dari file yang dapat dieksekusi, dan perintah mana yang melacak panggilan sistemnya? | `ldd <binary>` (atau `readelf -d <binary> \| grep NEEDED` untuk biner yang tidak tepercaya); `strace <binary>`. |
| **Tingkat 2** | **Administrator** | Biner gagal dengan `libcustom.so: cannot open shared object file` meskipun `libcustom.so` ada di `/opt/app/lib/`. Bagaimana cara mendaftarkannya di seluruh sistem? | Tambahkan `/opt/app/lib` ke `/etc/ld.so.conf.d/app.conf` dan jalankan `sudo ldconfig`. |
| **Tingkat 3** | **Insinyur** | Jelaskan perbedaan antara `.text`, `.rodata`, `.data`, dan `.bss` dalam file ELF, dan mengapa `.bss` menempati 0 byte pada disk. | `.text`: kode yang dapat dieksekusi (`R-X`); `.rodata`: konstanta (`R--`); `.data`: global yang diinisialisasi (`RW-`); `.bss`: global yang diinisialisasi nol (`RW-`), yang hanya menyimpan ukurannya dalam metadata dan tidak dialokasikan oleh kernel pada waktu muat. |
| **Tingkat 4** | **Insinyur Senior** | Jelaskan bagaimana `GOT` dan `PLT` mengaktifkan pengikatan lambat dalam biner ELF yang tertaut secara dinamis, dan bagaimana RELRO Penuh mengubah perilaku ini. | Pada panggilan pertama, `PLT` melompat melalui `GOT` kembali ke `ld-linux.so` (`_dl_runtime_resolve`), yang menambal `GOT` dengan alamat fungsi sebenarnya. RELRO penuh (`-Wl,-z,relro,-z,now`) menyelesaikan semua simbol saat startup dan menandai `.got` sebagai read-only, mencegah serangan GOT overwrite. |
| **Tingkat 5** | **Arsitek** | Mengapa sistem file dan database produksi menggunakan pohon B+ pada disk dan buffer cincin power-of-2 untuk NIC/NVMe DMA, dibandingkan pohon Merah-Hitam dan antrean daftar tertaut? | Pohon B+ cocok dengan fan-out tinggi ($B = \lfloor \frac{4096 - 64}{16} \rfloor = 252$) hingga halaman 4 KB/16 KB, meminimalkan tinggi pohon ($\lceil \log_B N \rceil$) dan mendukung pemindaian daun berurutan; buffer cincin power-of-2 menggunakan memori yang berdekatan dengan masking bitwise 1 siklus (`idx & (N-1)`), alokasi heap nol, dan indeks atom SPSC bebas kunci. |

---

## 16. Referensi

1. **Komite Standar Antarmuka Alat (TIS)**, *Spesifikasi Format Eksekusi dan Tautan (ELF)* (Versi 1.2).
2. **Antarmuka Biner Aplikasi Sistem V**, *Suplemen Prosesor Arsitektur AMD64* (Konvensi panggilan, relokasi ELF x86_64, syscall ABI).
3. **ISO/IEC 9899**, *Bahasa Pemrograman — C* (Standar C11 / C17).
4. **Drepper, U.**, *Cara Menulis Perpustakaan Bersama* (GOT, PLT, `ld.so`, pembuatan versi simbol).
5. **Linux `man-pages`**, `elf(5)`, `ld.so(8)`, `ldconfig(8)`, `ldd(1)`, `readelf(1)`, `objdump(1)`, `strace(1)`, `syscall(2)`, `vdso(7)`.
6. **Bryant, R.E., & O'Hallaron, D.R.**, *Sistem Komputer: Perspektif Pemrogram (CS:APP)* (edisi ke-3rd, Pearson).
