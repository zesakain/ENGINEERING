---
i18n:
  source: subjects/computer-science/a1-computer-architecture.md
  source_hash: a5a15a7036e7
  status: translated
---

# A1: Arsitektur Komputer, Sistem Perangkat Keras, dan Firmware

**Metadata**:
- **Domain**: A — Ilmu Komputer dan Sistem Komputer
- **Modul**: A1
- **Status**: Selesai
- **Prasyarat**: Tidak Ada (Dasar)
- **Kompetensi Target**: Level 1–5 (Operator hingga Arsitek Sistem Utama)

---

## 1. Pendahuluan dan Definisi Masalah

### Apa yang Dipecahkan oleh Arsitektur Komputer
Perangkat lunak modern dijalankan pada silikon fisik yang terdiri dari miliaran transistor yang berpindah antar status tegangan diskrit. **Arsitektur komputer** mendefinisikan kontrak—**Instruction Set Architecture (ISA)**—antara perangkat keras dan perangkat lunak, serta **mikroarsitektur** dan **topologi sistem** (pengontrol memori, bus, pengontrol interupsi, firmware, dan perangkat I/O) yang mengimplementasikan kontrak tersebut.

Tanpa pemahaman yang mendalam tentang arsitektur komputer, para insinyur sistem memperlakukan perangkat keras sebagai kotak hitam yang seragam dan sangat cepat. Model mental tersebut langsung rusak dalam produksi:
- Layanan multithread mengalami lonjakan latensi 10× karena dua thread pada inti berbeda bersaing pada satu **baris cache** 64-byte (berbagi palsu) atau mengalokasikan memori pada node **NUMA** jarak jauh.
- Rangkaian penyimpanan terhenti karena perangkat **NVMe** berbagi anggaran jalur kompleks root **PCIe** atau tidak memiliki afinitas interupsi **MSI-X**.
- Server bare-metal gagal melakukan booting setelah pemutakhiran kernel karena variabel boot **UEFI** NVRAM (`BootOrder`) menunjuk ke entri EFI System Partition (ESP) yang sudah basi, atau kesalahan pemetaan ulang **IOMMU** (`VT-d` / `AMD-Vi`) memblokir NIC berkemampuan DMA.

### Mengapa Masalah Ada: Fisika dan Ekonomi Komputasi
Tiga batasan fisik mendorong setiap keputusan arsitektur:
1. **Dinding Memori**: Frekuensi jam CPU dan paralelisme tingkat instruksi tumbuh jauh lebih cepat dibandingkan latensi akses DRAM. Mengakses cache L1 membutuhkan ~1 ns (~4 siklus); mengakses DRAM utama membutuhkan ~60–100 ns (~250+ siklus). Menjembatani kesenjangan 100× ini memerlukan cache multi-level, pengambilan awal perangkat keras, dan eksekusi di luar urutan.
2. **Dinding Daya (Dennard Scaling Breakdown)**: Saat kepadatan transistor meningkat, arus bocor mencegah penurunan tegangan secara proporsional. Kecepatan clock stabil sekitar 3–5 GHz, memaksa arsitektur menuju multi-core, multi-socket (NUMA), dan akselerator khusus.
3. **Asimetri I/O**: CPU beroperasi dalam nanodetik; SSD NVMe beroperasi dalam waktu puluhan mikrodetik; tautan jaringan beroperasi dalam mikrodetik hingga milidetik. Polling I/O menyia-nyiakan siklus CPU sehingga memerlukan **interupsi** (APIC/MSI-X) dan **Direct Memory Access (DMA)**.

### Alternatif dan Filosofi Desain
- **Arsitektur Von Neumann vs. Harvard**: Von Neumann berbagi satu ruang memori dan bus untuk instruksi dan data (menyederhanakan komputasi tujuan umum dengan mengorbankan kemacetan Von Neumann). Arsitektur Harvard yang dimodifikasi (digunakan pada CPU x86_64 dan ARM64 modern) mempertahankan memori utama terpadu tetapi membagi cache L1 menjadi **L1i** (instruksi) dan **L1d** (data) untuk memungkinkan pengambilan instruksi dan pemuatan/penyimpanan data secara bersamaan.
- **CISC vs. RISC**: Komputer Set Instruksi Kompleks (misalnya, x86_64) mengkodekan instruksi dengan panjang variabel (1–15 byte) dengan dukungan operan memori; Komputer Set Instruksi yang Dikurangi (mis., ARM64/AArch64, RISC-V) menggunakan instruksi 32-bit dengan lebar tetap dan model muat/penyimpanan. Secara internal, CPU x86_64 modern mendekode instruksi CISC menjadi operasi mikro mirip RISC ($\mu\text{ops}$).

---

## 2. Sejarah dan Silsilah Teknologi

Setiap komponen di dalam komputer modern lahir karena pendekatan fisik generasi sebelumnya mengalami kegagalan katastrofik atau menabrak dinding batas fisika yang tak tertembus.

### Percikan dalam Kegelapan: Dari Tabung Vakum ke Silikon
Pada tahun 1945, University of Pennsylvania memperkenalkan ENIAC (Electronic Numerical Integrator and Computer). Mesin ini memuat 17.468 tabung vakum, berbobot 30 ton, dan menelan daya listrik 150 kilowatt. Namun mimpi buruk operasional utamanya adalah keandalan: tabung vakum pada hakikatnya adalah bola lampu pijar dengan elektroda tambahan di dalam ruang kaca hampa udara. Persis seperti bola lampu di rumah, filamen wolfram panasnya terus-menerus putus dan terbakar—rata-rata satu tabung meledak setiap dua hari, menghentikan kalkulasi balistik militer secara mendadak. Ngengat dan serangga beterbangan menuju pendaran hangatnya, memicu korsleting pada relai listrik (mendorong Grace Hopper menempelkan bangkai ngengat ke buku catatan sebagai "bug" fisik pertama).

Pada 16 Desember 1947, di Bell Laboratories di Murray Hill, New Jersey, tiga fisikawan **John Bardeen**, **Walter Brattain**, dan **William Shockley** berhasil menciptakan transistor kontak-titik pertama yang berfungsi. Dengan menekan dua kontak lembaran emas ke atas kristal germanium, mereka memperkuat sinyal listrik tanpa filamen pijar yang membara, tanpa tabung kaca hampa, dan tanpa risiko putus terbakar. Serpihan kecil semikonduktor itu membuktikan bahwa kristal padat sanggup bertindak sebagai sakelar elektronik yang secepat kilat dan luar biasa andal.

### Arsitektur Program Tersimpan
Pada Juni 1945, matematikawan **John von Neumann** menyebarkan manuskrip *First Draft of a Report on the EDVAC*. Sebelum era von Neumann, "memprogram" komputer bermakna mencabut dan menyambungkan kembali kabel-kabel fisik di papan colokan—perangkat keras komputer harus dibongkar dan dirangkai ulang secara mekanis untuk setiap persamaan baru.

Terobosan von Neumann adalah **konsep program tersimpan** (*stored-program concept*): data dan instruksi yang memanipulasi data tersebut berbagi ruang memori fisik yang sama persis. Sebuah program tidak lebih dari sekadar deretan angka yang bersemayam di dalam sel-sel memori.

Dari wawasan tunggal tersebut, lahirlah arsitektur modern sebagai kumpulan organ fisik khusus:
- **ALU** (Arithmetic Logic Unit): Sirkuit silikon kombinasional yang mengeksekusi penjumlahan, pengurangan bilangan bulat, dan logika bitwise.
- **Registers**: Larik mikroskopis flip-flop tipe D yang bertengger langsung di atas cetakan inti prosesor, sanggup menyediakan nilai ke ALU dalam waktu kurang dari setengah nanodetik.
- **ISA** (Instruction Set Architecture): Kontrak batas suci antara perangkat keras dan perangkat lunak. ISA menentukan instruksi mesin apa saja yang dipahami CPU, register apa yang tersedia, dan bagaimana alamat memori distrukturkan.
- **MMU** (Memory Management Unit) dan **TLB** (Translation Lookaside Buffer): Pada sistem purba, program mengakses DRAM fisik secara langsung; kutu program pada satu aplikasi seketika merusak memori aplikasi lainnya. MMU diciptakan untuk menerjemahkan alamat memori virtual ke bingkai RAM fisik secara *real-time*, sementara TLB menyimpan cache terjemahan tersebut di perangkat keras asosiatif berkecepatan tinggi agar proses penerjemahan tidak memperlambat komputasi CPU.
- **NUMA** (Non-Uniform Memory Access): Ketika CPU menambah jumlah inti fisik dan motherboard server multi-soket bermunculan, seluruh prosesor yang berebut satu bus memori sentral memicu kemacetan bus yang parah. NUMA membagi DRAM fisik ke masing-masing soket, memberi setiap inti CPU akses kilat ke memori lokalnya sambil mentoleransi latensi yang sedikit lebih tinggi untuk lompatan antar-soket.
- **Interupsi & APIC** (Advanced Programmable Interrupt Controller): Alih-alih membuang miliaran siklus CPU untuk terus-menerus menanyai perangkat I/O "Apakah kamu sudah siap?" (*polling*), perangkat keras memanggil prosesor dengan menarik jalur kawat interupsi, yang dialirkan melalui I/O APIC menuju APIC lokal milik inti CPU.
- **DMA** (Direct Memory Access) dan **IOMMU** (Input-Output Memory Management Unit): Ketika kartu jaringan multi-gigabit atau SSD NVMe memindahkan gigabita data, memaksa CPU menyalin setiap bita data dalam perulangan perangkat lunak akan membebani 100% kapasitas prosesor. DMA memungkinkan pengontrol periferal membaca dan menulis langsung ke RAM sistem melintasi bus. IOMMU bertindak sebagai MMU bagi perangkat periferal, menerjemahkan alamat virtual perangkat (IOVA) ke RAM fisik dan melindungi sistem operasi dari manipulasi perangkat jahat.
- **PCIe** (Peripheral Component Interconnect Express) dan **NVMe** (Non-Volatile Memory Express): Bus PCI paralel lawas berbagi jalur tembaga paralel antarslot, menderita pergeseran fase detak (*clock skew*) dan derau listrik pada frekuensi tinggi. PCIe menggantikan bus paralel bersama dengan jalur diferensial serial titik-ke-titik khusus. Ketika media penyimpanan solid-state tiba, protokol AHCI/SATA lawas yang dirancang untuk piringan magnetik berputar menjadi leher botol yang sempit; NVMe dirancang dari nol untuk silikon flash, mendukung 64.000 antrean perangkat keras paralel dengan hingga 64.000 perintah pada setiap antrean.
- **Firmware: UEFI, ACPI, dan BMC**: Saat server dinyalakan, sistem operasi belum berada di dalam RAM. Firmware 64-bit modern **UEFI** (Unified Extensible Firmware Interface) menggantikan BIOS IBM PC 16-bit kuno era 1981, memuat biner bootloader dari Partisi Sistem EFI (ESP). **ACPI** (Advanced Configuration and Power Interface) menyediakan tabel dinamis yang mendeskripsikan status daya dan topologi perangkat keras ke sistem operasi. Pada motherboard server kelas perusahaan, **BMC** (Baseboard Management Controller) beroperasi sebagai komputer miniatur independen dengan kartu jaringannya sendiri, memungkinkan insinyur jarak jauh menyalakan-ulang daya, memantau suhu, dan memasang media instalasi virtual melalui **IPMI** sekalipun CPU induk utama sedang dalam kondisi mati.

---

## 3. Dasar-dasar

### 3.1 Biner, Heksadesimal, Endianitas, dan Komplemen Dua
**Masalah & Prasyarat**: Transistor hanya membedakan dua level tegangan stabil (`0` dan `1`). Perangkat lunak harus mengkodekan bilangan bulat, nilai negatif, dan alamat multi-byte secara jelas melintasi batas memori dan jaringan.

**Konsep & Model Mental**:
- **Base-2 & Base-16**: Biner (`0`, `1`) tepat untuk perangkat keras tetapi tidak dapat dibaca dalam skala besar. **Heksadesimal** (basis-16, digit `0–9`, `A–F`) mengelompokkan tepat 4 bit (satu **gigitan**) per digit ($2^4 = 16$). Satu byte (8 bit) sama dengan dua digit hex (`0x00` hingga `0xFF`).
- **Endianness**: Mendefinisikan pengurutan byte dalam memori untuk bilangan bulat multi-byte:
  - **Little-Endian** (x86_64, standar ARM64): Byte paling tidak signifikan (LSB) disimpan di alamat memori terendah. Nilai 32-bit `0x12345678` di alamat `0x1000` disimpan sebagai `78 56 34 12`.
  - **Big-Endian** (urutan byte jaringan, SPARC/PowerPC tradisional): Byte paling signifikan (MSB) disimpan di alamat terendah (`12 34 56 78`).

**Mengapa Komplemen Dua? (Alternatif & Mekanisme)**:
Komputer awal mencoba *Sign-Magnitude* (MSB adalah bit tanda) dan *One's Complement* (bitwise BUKAN untuk negatif). Keduanya gagal secara perangkat keras karena menghasilkan **dua angka nol** (`+0` dan `-0`) dan memerlukan rangkaian penambah/pengurang terpisah. **Pelengkap Dua** memecahkan kedua masalah:
- Untuk bilangan bulat bertanda $n$-bit $B = b_{n-1}b_{n-2}\dots b_0$, MSB $b_{n-1}$ memiliki bobot negatif $-2^{n-1}$:
  $$V(B) = -b_{n-1} \cdot 2^{n-1} + \sum_{i=0}^{n-2} b_i \cdot 2^i$$
- **Rentang**: $[-2^{n-1}, 2^{n-1} - 1]$ (misalnya, 8-bit: $[-128, +127]$; 64-bit: $[-2^{63}, 2^{63}-1]$).
- **Nol Unik**: Hanya `0000 0000` yang sama dengan $0$.
- **Negasi**: Balikkan semua bit dan tambahkan $1$: $-x = (\sim x) + 1$ (karena $x + \sim x = 2^n - 1 \equiv -1 \pmod{2^n}$, jadi $x + (\sim x + 1) \equiv 0 \pmod{2^n}$).

**Contoh Minimal & Dekonstruksi Luapan Aritmatika**:

```text
8-bit Two's Complement Layout:
Bit:     7     6    5    4    3    2    1    0
Weight: -128  64   32   16    8    4    2    1

Negating +42 to -42:
  +42 = 0010 1010 (0x2A)
  ~42 = 1101 0101
  + 1 = 1101 0110 (0xD6) = -128 + 64 + 16 + 4 + 2 = -42
```

Sirkuit penambah biner **sama** menghitung penambahan yang ditandatangani dan tidak ditandatangani, menetapkan dua tanda berbeda di `RFLAGS`:
- **Unsigned Overflow (Carry Flag, `CF=1`)**: Melaksanakan MSB. Contoh: `0xFF (255) + 0x01 (1) = 0x00` dengan `CF=1` (unsigned wraparound), sedangkan pada komplemen dua bertanda adalah `-1 + 1 = 0` (`OF=0`, valid!).
- **Signed Overflow (Overflow Flag, `OF=1`)**: Terjadi ketika dua angka bertanda sama menghasilkan hasil dengan tanda berlawanan (dibawa ke MSB $\neq$ dibawa keluar MSB). Contoh: `0x7F (+127) + 0x01 (+1) = 0x80 (-128)` menyetel `OF=1` (`CF=0`).

### 3.2 Aljabar Boolean dan Logika Digital
Setiap sirkuit digital dibangun dari **gerbang logika** yang mengimplementasikan fungsi Boolean:
- **DAN** ($A \cdot B$), **ATAU** ($A + B$), **TIDAK** ($\overline{A}$).
- **NAND** ($\overline{A \cdot B}$) dan **NOR** ($\overline{A + B}$) adalah **gerbang universal**—fungsi Boolean apa pun dapat dibangun hanya dari NAND atau NOR.
- **XOR** ($A \oplus B$): Menghasilkan `1` ketika input berbeda; membentuk jumlah bit penjumlahan biner dan pemeriksaan paritas.

**Hukum De Morgan** mengatur kesetaraan gerbang dan minimalisasi sirkuit:
$$\overline{A \cdot B} = \overline{A} + \overline{B} \qquad \overline{A + B} = \overline{A} \cdot \overline{B}$$

**Logika Kombinasional vs. Logika Sekuensial**:
- **Sirkuit kombinasional** memiliki keluaran yang ditentukan murni oleh masukan arus:
  - **Penambah Setengah**: $S = A \oplus B$, $C_{\text{out}} = A \cdot B$.
  - **Penambah Lengkap**: Menambahkan $A, B, C_{\text{in}}$: $S = A \oplus B \oplus C_{\text{in}}$, $C_{\text{out}} = (A \cdot B) + (C_{\text{in}} \cdot (A \oplus B))$. Merangkai 64 penambah penuh membentuk penambah ALU 64-bit.
  - **Multiplexer (MUX)**: Memilih 1 dari $2^n$ input data melalui $n$ jalur pilihan.
- **Sirkuit sekuensial** menggabungkan umpan balik dan sinyal **jam** untuk menyimpan status: **SR Latches**, **D Flip-Flop** (menangkap input `D` pada tepi jam yang meninggi), **Registers** (array D flip-flop), dan **Finite State Machines (FSM)** yang menggerakkan unit kontrol CPU.

### 3.3 Siklus Instruksi CPU, Pipelining, dan Register
CPU mengeksekusi program melalui siklus **Fetch-Decode-Execute**:
1. **Fetch**: Membaca byte instruksi di `RIP` dari cache L1i.
2. **Dekode**: Menerjemahkan opcode dan operan menjadi sinyal kontrol internal / $\mu\text{ops}$.
3. **Eksekusi**: Melakukan aritmatika ALU, evaluasi cabang, atau penghitungan alamat memori.
4. **Memori / Penulisan Kembali**: Membaca/menulis data melalui cache L1d dan memasukkan hasilnya ke register arsitektur.

CPU modern tumpang tindih dengan tahapan ini melalui **pipelining** (14–19 tahapan pada x86_64 modern), masalah **superscalar** (4–6 $\mu\text{ops}$/cycle), **eksekusi di luar urutan** (penggantian nama register + penyusunan ulang buffer), dan **prediksi cabang**. Kemacetan pipa terjadi karena:
- **Bahaya Data**: Baca-Setelah-Tulis (RAW, ketergantungan sebenarnya), Tulis-Setelah-Baca (WAR), Tulis-Setelah-Tulis (WAW; dihilangkan dengan mengganti nama register).
- **Bahaya Pengendalian**: Kesalahan prediksi cabang menyebabkan 15+ tahap pekerjaan spekulatif (~penalti siklus 15–20).
- **Bahaya Struktural**: Pertentangan untuk port eksekusi bersama atau port cache.

**Kunci x86_64 Register**:
- **Tujuan Umum (64-bit)**: `RAX`, `RBX`, `RCX`, `RDX`, `RSI`, `RDI`, `RBP`, `RSP` (penunjuk tumpukan), `R8`–`R15`.
- **Penunjuk Instruksi**: `RIP` (menunjuk ke instruksi *berikutnya*).
- **Bendera**: `RFLAGS` (Bawa `CF`, Nol `ZF`, Tanda Tangan `SF`, Luapan `OF`, Interupsi Aktifkan `IF`).
- **Register Kontrol** (istimewa, Dering 0): `CR0` (mode terlindungi/pengaktifan paging), `CR2` (alamat linier kesalahan halaman), `CR3` (alamat dasar fisik tabel halaman tingkat atas), `CR4` (PAE, SMEP, SMAP, paging 5 tingkat).
- **MSR** (Register Khusus Model): Diakses melalui `RDMSR`/`WRMSR` untuk entri syscall (`LSTAR`), basis APIC, dan telemetri termal/frekuensi.

---

## 4. Arsitektur

### 4.1 Hirarki Memori, Geometri Cache, dan Koherensi MESI
Karena SRAM (cepat, mahal, kepadatan rendah) dan DRAM (lebih lambat, lebih murah, kepadatan tinggi) mengikuti trade-off fisik yang berbeda, sistem mengatur memori sebagai sebuah piramida:

| Tingkat | Teknologi | Ukuran Khas (per inti/sistem) | Latensi Khas | Ruang Lingkup Bersama |
| :--- | :--- | :--- | :--- | :--- |
| **Daftar** | D Sandal Jepit | ~1–2 KB | < 0,5 ns (0–1 siklus) | Per utas perangkat keras (SMT) |
| **Cache L1i / L1d** | SRAM | 32 KB – masing-masing 64 KB | ~1 ns (~4 siklus) | Per inti fisik |
| **L2 Tembolok** | SRAM | 256 KB – 2 MB | ~3–5 ns (~12–14 siklus) | Per inti fisik (biasanya) |
| **L3 Cache (LLC)** | SRAM | 16 MB – 256+ MB | ~15–25 ns (~40–70 siklus) | Dibagikan ke seluruh soket/CCX |
| **DRAM Lokal** | DDR4/DDR5 | 16GB – 4TB | ~60–90 ns | Node NUMA lokal |
| **DRAM Jarak Jauh** | DDR4/DDR5 melalui UPI/JIKA | Di seluruh soket | ~110–180 ns | Node NUMA jarak jauh |
| **NVMe SSD** | NAND Flash (PCIe) | 500 GB – 60+ TB | ~10–100 $\mu$s | Perangkat blok seluruh sistem |

**Matematika Geometri Cache (Pengalamatan Asosiatif Set)**:
Cache beroperasi dalam **baris cache** berukuran tetap ($B = 64$ byte pada x86_64). Pertimbangkan **32 KB, cache L1d set-asosiatif 8 arah** pada ruang alamat fisik 48-bit:
1. **Blokir bit Offset**: $\log_2(64) = 6$ bit (`PA[5:0]`).
2. **Total Baris Cache**: $\frac{32 \times 1024}{64} = 512$ baris.
3. **Jumlah Set**: $\frac{512 \text{ lines}}{8 \text{ ways}} = 64$ set.
4. **Setel bit Indeks**: $\log_2(64) = 6$ bit (`PA[11:6]`).
5. **Tag bit**: $48 - 6 - 6 = 36$ bit (`PA[47:12]`).

> **Architectural Insight (VIPT)**: Perhatikan bahwa `Offset (6) + Set Index (6) = 12 bits = 4096 bytes` (ukuran halaman tepatnya 4 KB). Karena bit `[11:0]` identik dalam alamat virtual dan fisik, cache L1d dapat mengindeks kumpulan menggunakan **alamat virtual** secara paralel dengan pencarian TLB, lalu membandingkan **tag fisik** (`PA[47:12]`)—mencapai latensi 4 siklus **Terindeks Secara Virtual, Ditandai Secara Fisik (VIPT)** tanpa alias!

**Protokol Koherensi Cache MESI**:
Dalam sistem multi-inti, setiap inti memiliki cache L1/L2 pribadi. Jika Core 0 menulis ke alamat `X`, salinan `X` yang disimpan dalam cache Core 1 menjadi basi. **Protokol MESI** (dan ekstensi MOESI/MESIF) mempertahankan koherensi per baris cache 64 byte di empat status:

| Negara | Sah? | Kotor (Berbeda dengan DRAM)? | Eksklusif untuk Inti ini? | Pengoperasian yang Diizinkan tanpa Lalu Lintas Bus |
| :--- | :--- | :--- | :--- | :--- |
| **M (Dimodifikasi)** | Ya | Ya | Ya | Baca Lokal, Tulis Lokal (harus tulis balik jika diusir/diintip) |
| **E (Eksklusif)** | Ya | Tidak | Ya | Baca Lokal, Tulis Lokal (transisi diam-diam ke `M`) |
| **S (Dibagikan)** | Ya | Tidak | Tidak (core lain mungkin berisi `S`) | Hanya Baca Lokal (Tulis memerlukan pembatalan `BusRdX`!) |
| **Saya (Tidak Valid)** | Tidak | T/A | T/A | Tidak ada (Baca/Tulis memicu cache miss + transaksi bus) |

```mermaid
stateDiagram-v2
    [*] --> I
    I --> E : "Local Read (No other sharer)"
    I --> S : "Local Read (Another core has line)"
    I --> M : "Local Write (BusRdX / RFO)"
    E --> M : "Local Write (Silent)"
    E --> S : "Remote Read (BusRd)"
    S --> M : "Local Write (Invalidate others)"
    S --> I : "Remote Write (BusRdX)"
    M --> S : "Remote Read (Flush to bus/DRAM)"
    M --> I : "Remote Write (Flush + Invalidate)"
```


### 4.2 Topologi Sistem: CPU, Memori, PCIe, DMA, dan BMC

```mermaid
flowchart TB
    subgraph Socket0["CPU Socket 0 (NUMA Node 0)"]
        Core0["Core 0<br/>L1i/L1d + L2 + Local APIC"]
        Core1["Core 1<br/>L1i/L1d + L2 + Local APIC"]
        LLC0["Shared L3 Cache + Mesh/Ring"]
        IMC0["Integrated Memory Controller"]
        RC0["PCIe Root Complex + IOMMU"]
        Core0 <--> LLC0
        Core1 <--> LLC0
        LLC0 <--> IMC0
        LLC0 <--> RC0
    end

    subgraph Socket1["CPU Socket 1 (NUMA Node 1)"]
        Core2["Core 2..N + Local APIC"]
        LLC1["Shared L3 Cache"]
        IMC1["Integrated Memory Controller"]
        Core2 <--> LLC1
        LLC1 <--> IMC1
    end

    RAM0["Local DDR5 DIMMs (Node 0)"]
    RAM1["Local DDR5 DIMMs (Node 1)"]
    IMC0 <--> RAM0
    IMC1 <--> RAM1
    LLC0 <-->|"UPI / Infinity Fabric"| LLC1

    NVMe["NVMe SSD (PCIe x4 Gen4/5)"]
    NIC["100GbE NIC (PCIe x16 + MSI-X)"]
    PCH["Platform Controller Hub / Chipset<br/>(SATA, USB, I/O APIC, SPI Flash UEFI)"]
    BMC["BMC (Out-of-Band)<br/>IPMI / Redfish / Dedicated NIC"]

    RC0 <-->|"PCIe Lanes"| NVMe
    RC0 <-->|"PCIe Lanes"| NIC
    RC0 <-->|"DMI / PCIe"| PCH
    PCH <-->|"eSPI / LPC / USB"| BMC
```


---

## 5. Mekanisme Internal

### 5.1 Memori Virtual, Matematika Jalan Tabel Halaman 4 Tingkat, dan TLB
**Masalah & Konsep**: Proses harus melihat ruang alamat pribadi yang berdekatan tanpa mengetahui tata letak RAM fisik. **paging 4 tingkat** di x86_64 memetakan alamat virtual kanonik 48-bit ($2^{48} = 256\text{ TB}$) ke bingkai fisik menggunakan halaman 4 KB (paging 5 tingkat `LA57` memperluasnya hingga 57 bit / 128 PB).

**Mengapa 9 Bit per Level?**:
Setiap tabel halaman muat dalam satu halaman fisik berukuran 4 KB ($4096$-byte). Setiap Entri Tabel Halaman (PTE) berukuran 8 byte (64 bit) untuk menampung alamat bingkai fisik ditambah tanda izin. Oleh karena itu:
$$\text{Entries per table} = \frac{4096\text{ bytes}}{8\text{ bytes/entry}} = 512 = 2^9 \implies 9\text{ index bits per level}$$
Empat tingkat menggunakan $4 \times 9 = 36$ bit, ditambah $12$ bit untuk offset halaman 4 KB ($2^{12} = 4096$), dengan total $36 + 12 = 48$ bit:

```text
64-bit Virtual Address (48-bit Canonical, 4 KB Page):
+--------+---------+---------+---------+---------+--------------+
| Sign   |  PML4   |  PDPT   |   PD    |   PT    | Page Offset  |
| Ext    | (9 bit) | (9 bit) | (9 bit) | (9 bit) |   (12 bit)   |
+--------+---------+---------+---------+---------+--------------+
 63    48 47     39 38     30 29     21 20     12 11           0
```


**Contoh Penerjemahan Langkah-demi-Langkah yang Konkrit**:
Terjemahkan alamat virtual `VA = 0x0000_7FFF_1234_5678` (dengan `CR3 = 0x0000_0001_0000_0000`):
1. **Ekstraksi Bit**:
   - `PML4 Index` (`VA[47:39]`): `(0x7FFF12345678 >> 39) & 0x1FF` = **`0x0FF`** (desimal 255)
   - `PDPT Index` (`VA[38:30]`): `(0x7FFF12345678 >> 30) & 0x1FF` = **`0x1FC`** (desimal 508)
   - `PD Index` (`VA[29:21]`): `(0x7FFF12345678 >> 21) & 0x1FF` = **`0x091`** (desimal 145)
   - `PT Index` (`VA[20:12]`): `(0x7FFF12345678 >> 12) & 0x1FF` = **`0x145`** (desimal 325)
   - `Page Offset` (`VA[11:0]`): `0x7FFF12345678 & 0xFFF` = **`0x678`**
2. **Perjalanan Halaman Perangkat Keras (saat TLB terlewat)**:
   - Baca PML4E di alamat fisik `CR3 + (0x0FF * 8)` = `0x1000007F8`. Ekstrak `PDPT_base` (bit `[51:12]`).
   - Baca PDPTE di `PDPT_base + (0x1FC * 8)`. Ekstrak `PD_base`.
   - Baca PDE di `PD_base + (0x091 * 8)`. Ekstrak `PT_base`.
   - Baca PTE di `PT_base + (0x145 * 8)`. Ekstrak `Frame_base` dan periksa bit izin (`P`, `R/W`, `U/S`, `NX`).
   - Alamat Fisik Akhir = `Frame_base | 0x678`.
3. **TLB & Halaman Besar**: MMU menyimpan cache `(PCID, VPN) -> PFN` di **TLB** (1–2 siklus tercapai). Menyetel bit `PS` (Ukuran Halaman) di PDE memetakan halaman **2 MB** (melewati PT; $512 \times 4\text{ KB}$); pengaturan `PS` di PDPTE memetakan halaman **1 GB** (melewatkan PD dan PT; $512 \times 2\text{ MB}$), mengurangi kesalahan TLB sebanyak lipatnya.
4. **TLB Shootdown**: Saat kernel membuka peta atau mengubah izin pada halaman bersama, kernel mengirimkan **Inter-Processor Interrupts (IPI)** ke core lain yang menjalankan ruang alamat tersebut untuk membatalkan entri TLB yang sudah usang (`INVLPG`).

### 5.2 Interupsi (IRQ, APIC, MSI-X) dan DMA
- **Legacy PIC (8259A)** hanya mendukung 15 IRQ bersama pada satu CPU. Sistem modern menggunakan arsitektur **APIC**: **I/O APIC** menerima interupsi lama/ACPI, sementara setiap inti memiliki **APIC Lokal** yang menangani timer, IPI, dan pengiriman interupsi.
- **MSI / MSI-X (Interupsi Sinyal Pesan)**: Perangkat PCIe modern tidak menggunakan kabel IRQ fisik. Sebaliknya, perangkat melakukan **penulisan DMA** dengan nilai 32-bit tertentu ke alamat fisik khusus (`0xFEE0_xxxx` pada x86_64) yang menargetkan APIC Lokal tertentu. **MSI-X** mendukung hingga 2.048 vektor interupsi independen per perangkat, memungkinkan afinitas antrean per CPU untuk NVMe dan NIC multi-antrean.
- **DMA & IOMMU**: Untuk mentransfer paket atau blok disk, OS mengalokasikan **DMA ring buffer** di RAM dan menulis alamatnya ke PCIe **BAR** (Base Address Register) perangkat. Perangkat menjadi master bus dan menulis langsung ke RAM, lalu memunculkan interupsi MSI-X. Ketika **IOMMU** (`Intel VT-d` / `AMD-Vi`) diaktifkan, perangkat menggunakan **I/O Virtual Address (IOVA)**, mencegah perangkat yang bermasalah atau berbahaya (dan VM passthrough) merusak memori fisik sewenang-wenang.

### 5.3 Perangkat Penyimpanan: SATA/AHCI vs. NVMe
- **SATA / AHCI**: Dirancang untuk memutar disk; mendukung 1 antrean perintah dengan kedalaman maksimum **32 perintah**, sehingga menimbulkan overhead baca register yang signifikan per I/O.
- **NVMe**: Dirancang untuk flash NAND melalui PCIe; mendukung hingga **65.535 antrean** dengan hingga **65.535 perintah per antrean**, memungkinkan satu pasangan antrean pengiriman/penyelesaian per inti CPU tanpa pertentangan kunci.
- **NAND Flash & FTL**: Flash tidak dapat menimpa di tempatnya—halaman (4–16 KB) harus ditulis secara berurutan ke dalam blok yang terhapus (beberapa MB). **Flash Translation Layer (FTL)** SSD memetakan alamat blok logis (LBA) ke halaman flash fisik, melakukan **perataan keausan**, dan menjalankan **pengumpulan sampah**. OS mengirimkan perintah **TRIM** (`SATA`) atau **Deallocation** (`NVMe`) (`fstrim`) sehingga FTL mengetahui bahwa blok yang dihapus tidak perlu disimpan selama pengumpulan sampah.

### 5.4 Firmware, UEFI, Proses Boot, dan BMC/IPMI
1. **Power-On Reset**: CPU dimulai pada vektor reset (`0xFFFFFFF0` pada x86_64) menjalankan firmware dari motherboard **SPI NOR flash**.
2. **Fase UEFI**:
   - **SEC** (Keamanan): Menginisialisasi Cache-as-RAM (CAR) sementara.
   - **PEI** (Inisialisasi Pra-EFI): Menginisialisasi pengontrol DRAM (MRC) dan topologi CPU.
   - **DXE** (Lingkungan Eksekusi Driver): Memuat driver PCIe, penyimpanan, dan sistem file; membangun tabel **ACPI** dan **SMBIOS** di RAM.
   - **BDS** (Pemilihan Perangkat Booting): Membaca `BootOrder` dan `BootXXXX` dari UEFI NVRAM, memasang **FAT32 EFI System Partition (ESP)**, dan menjalankan `/EFI/<distro>/grubx64.efi` (atau `systemd-boot`/UKI).
3. **OS Kernel Boot**: GRUB2 memuat kernel Linux terkompresi (`vmlinuz`) dan `initramfs` ke dalam RAM, bertransisi ke mode panjang 64-bit, dan melompat ke titik masuk kernel. Kernel mem-parsing tabel ACPI, menginisialisasi MMU, APIC, dan bus PCIe, memasang `initramfs`, memuat driver penyimpanan, memasang sistem file root sebenarnya, dan mengeksekusi `/sbin/init` (`systemd`, PID 1).
4. **BMC / IPMI**: Menjalankan Linux/RTOS independen yang tertanam pada motherboard yang didukung oleh tegangan siaga (`+5VSB` / `+3.3VSB`), memantau kipas, tegangan, dan suhu melalui I2C/PMBus, mengekspos kontrol daya out-of-band dan Serial-over-LAN (SOL) bahkan ketika CPU host dimatikan atau digantung.

```mermaid
sequenceDiagram
    participant PSU as Power / Reset
    participant UEFI as UEFI Firmware (SPI Flash)
    participant ESP as Bootloader (GRUB2 on ESP)
    participant Kernel as Linux Kernel (vmlinuz)
    participant Init as initramfs -> systemd (PID 1)

    PSU->>UEFI: Reset Vector (0xFFFFFFF0)
    UEFI->>UEFI: SEC -> PEI (DRAM init) -> DXE (PCIe/ACPI/SMBIOS)
    UEFI->>ESP: BDS loads \EFI\...\grubx64.efi
    ESP->>Kernel: Loads vmlinuz + initramfs, passes cmdline
    Kernel->>Kernel: Init MMU, APIC, IOMMU, PCIe, NVMe
    Kernel->>Init: Unpack initramfs -> pivot_root -> exec /sbin/init
```


---

## 6. Ketergantungan

Introspeksi perangkat keras dan manajemen firmware di Linux bergantung pada:
- **Subsistem Kernel**: `procfs` (`/proc`), `sysfs` (`/sys`), `debugfs` (`/sys/kernel/debug`), `efivarfs` (`/sys/firmware/efi/efivars`), dan modul kernel (`ipmi_devintf`, `ipmi_si`, `nvme`, `vfio-pci`).
- **Paket**:
  - `util-linux` (`lscpu`, `lsblk`, `lsmem`, `chmem`)
  - `pciutils` (`lspci`, `setpci`)
  - `dmidecode` (`dmidecode`)
  -`nvme-cli` (`nvme`)
  -`ipmitool` (`ipmitool`)
  - `numactl` (`numactl`, `numastat`)
  - `efibootmgr` (`efibootmgr`)
- **Izin**: Membaca `/proc/cpuinfo` dan `lscpu` tidak memiliki hak istimewa; membaca tabel DMI/SMBIOS mentah (`/sys/firmware/dmi/tables/` atau `/dev/mem`), ruang konfigurasi PCIe di luar header dasar (`lspci -vvv`), perintah admin NVMe, dan `/dev/ipmi0` memerlukan `root` (`CAP_SYS_RAWIO` / `CAP_SYS_ADMIN`).

---

## 7. Antarmuka Baris Perintah

### Tabel Ringkasan Referensi Cepat 13 Dimensi

| Dimensi | `lscpu` | `lspci` | `dmidecode` | `ipmitool` |
| :--- | :--- | :--- | :--- | :--- |
| **1. Identitas Biner** | `/usr/bin/lscpu` (`util-linux`) | `/usr/bin/lspci` (`pciutils`) | `/usr/sbin/dmidecode` (`dmidecode`) | `/usr/bin/ipmitool` (`ipmitool`) |
| **2. Tujuan** | Agregat flag CPU, cache, NUMA, dan ISA | Menghitung topologi PCI/PCIe, ID, tautan, driver | Mendekode tabel inventaris perangkat keras SMBIOS | Kueri sensor BMC, log SEL, daya/SOL |
| **3. Sintaks** | `lscpu [options]` | `lspci [options]` | `dmidecode [options]` | `ipmitool [-I iface] [-H host ...] <cmd>` |
| **4. Opsi Utama** | `-e`, `-C`, `-J`, `-p` | `-t`, `-v/-vv`, `-k`, `-n/-nn`, `-s <BDF>` | `-t <type>`, `-s <keyword>`, `-q` | `-I open\|lanplus`, `sdr list`, `sel elist`, `chassis` |
| **5. Masukan** | `/proc/cpuinfo`, `/sys/devices/system/{cpu,node}` | `/sys/bus/pci/devices/*`, `pci.ids` | `/sys/firmware/dmi/tables/DMI` atau `/dev/mem` | Jaringan `/dev/ipmi0` atau RMCP+ + `-E`/`-f`/`-P` |
| **6. Keluaran** | Teks/tabel/JSON di `stdout`; kesalahan `stderr` | Daftar perangkat/pohon/batas pada `stdout` | Catatan SMBIOS yang didekodekan pada `stdout` | Sensor/SEL/status daya aktif `stdout` |
| **7. Efek Samping** | Hanya baca | Hanya baca (tidak seperti `setpci`) | Hanya baca | `chassis power` / `lan set` bermutasi perangkat keras/NVRAM |
| **8. Izin** | Tidak memiliki hak istimewa | Dasar: tidak memiliki hak istimewa; Penutup `-vv`: `root` | `root` (`CAP_SYS_RAWIO` / DMI dibaca) | `-I open` Lokal: `root`; jarak jauh: kredit BMC |
| **9. Kode Keluar** | `0` oke, kesalahan `1` | `0` oke, kesalahan `1`/BDF buruk | `0` oke, `1` error, `2` DMI rusak | `0` oke, kesalahan driver/auth/timeout `1` |
| **10. Verifikasi** | `numactl --hardware`, `/sys/devices/system/node` | `/sys/bus/pci/devices/<BDF>/{driver,current_link_speed}` | Bandingkan DIMM `-t 17` dengan `/proc/meminfo` | `ipmitool mc info` |
| **11. Diagnosis Kesalahan** | `failed to determine number of CPUs` -> tidak ada `/sys` | `Unknown header type 7f` -> Tautan PCIe ke bawah | `/dev/mem: Operation not permitted` -> tanpa root/lockdown | `Could not open /dev/ipmi0` -> memuat `ipmi_si` |
| **12. Penemuan** | `man 1 lscpu`, `lscpu --help` | `man 8 lspci`, `lspci --help` | `man 8 dmidecode`, `dmidecode --help` | `man 1 ipmitool`, `ipmitool help` |
| **13. Catatan Distro** | `-C` membutuhkan `util-linux` 2.37+ (RHEL 9+/Ubuntu 22.04+) | `pci.ids` dalam `/usr/share/misc/` (Deb) vs `/usr/share/hwdata/` (RHEL) | VM menampilkan string SMBIOS hypervisor | Redfish (HTTPS) lebih disukai daripada IPMI v2.0 di server modern |

---

### 7.1 `lscpu` — Perincian Pedagogis Mendalam

- **A. Masalah & Motivasi**: `/proc/cpuinfo` mengulangi 30+ baris per CPU logis, dan geometri cache/NUMA tersebar di ratusan file sysfs. `lscpu` memecahkan masalah menghubungkan CPU logis, inti fisik, soket, node NUMA, berbagi cache, dan mitigasi kerentanan CPU dalam satu tampilan yang koheren.
- **B. Identitas Perintah**: `/usr/bin/lscpu` dari `util-linux`.
- **C. Tata Bahasa Sintaks**: `lscpu [options]` (semua tanda bersifat opsional; tidak ada argumen file posisi kecuali `--sysroot` digunakan untuk pemeriksaan sysfs offline). Kutipan/perpipaan shell standar berlaku (`lscpu -J | jq .`).
- **D. Penjelasan Token demi Token**:
  ``` pesta
  lscpu -e=CPU,NODE,SOKET,INTI,L1d:L1i:L2:L3,MAXMHZ
  ```
  - `lscpu`: Memanggil biner.
  - `-e=...` (`--extended=...`): Meminta keluaran tabular per-logis-CPU alih-alih ringkasan default. Menghilangkan `=...` akan mencetak semua kolom tambahan default; menghilangkan `-e` seluruhnya akan mencetak ringkasan nilai kunci agregat.
  - `CPU,NODE,SOCKET,CORE`: Pemilih kolom yang dipisahkan koma (tidak peka huruf besar-kecil).
  - `L1d:L1i:L2:L3`: Tuple indeks cache yang dipisahkan titik dua menunjukkan ID cache mana yang dibagikan oleh masing-masing CPU logis (penting untuk menemukan saudara kandung SMT yang berbagi L1/L2).
  - `MAXMHZ`: Menampilkan frekuensi turbo/dasar maksimum yang dikonfigurasi perangkat keras per inti.
- **E. Analisis Keputusan Rekayasa**: Gunakan `lscpu` untuk pemetaan topologi, NUMA, dan cache. Gunakan `/proc/cpuinfo` secara langsung hanya ketika Anda memerlukan revisi mikrokode per CPU atau pembacaan instan `cpu MHz` yang tepat, dan gunakan `numactl --hardware` ketika Anda memerlukan matriks jarak NUMA dan memori bebas per node.
- **F. Semantik Input & Output**: Membaca `/proc/cpuinfo`, `/sys/devices/system/cpu/*`, `/sys/devices/system/node/*`. Menulis teks berformat atau JSON (`-J`) ke `stdout`, kesalahan ke `stderr`. Hanya baca; kode keluar `0` jika berhasil, `1` jika opsi tidak valid atau `/sys` hilang.
- **G. Eksekusi & Pengamatan**:
  - Lingkungan: Semua host atau VM Linux, pengguna yang tidak memiliki hak istimewa.
  - Perintah: `lscpu -C` (atau `lscpu -e=CPU,NODE,CORE,L1d:L2:L3 | head -n 6`)
  - Contoh Keluaran:
    ```teks
    NAMA SATU UKURAN SEMUA UKURAN TINGKAT JENIS CARA MENGATUR UKURAN KOHERENSI PHY-LINE
    L1d 32K 256K 8 Data 1 64 1 64
    L1i 32K 256K 8 Instruksi 1 64 1 64
    L2 512K 4M 8 Terpadu 2 1024 1 64
    L3 16M 16M 16 Terpadu 3 16384 1 64
    ```
    Perhatikan `L1d`: `ONE-SIZE 32K`, `WAYS 8`, `SETS 64`, `COHERENCY-SIZE 64`—cocok dengan perhitungan cache Bagian 4.1 kami!
- **H. Variasi & Contoh Kontra**:
  - `lscpu -p` vs `lscpu -e`: `-p` mengeluarkan CSV dengan header komentar `#` untuk skrip lama, sedangkan `-J` mengeluarkan JSON terstruktur untuk otomatisasi `jq`/Python modern.
  - Contoh balasan: Menjalankan `lscpu -C` di dalam wadah RHEL 8 (`util-linux 2.32`) gagal dengan `lscpu: invalid option -- 'C'`; gunakan `lscpu -e` atau periksa `/sys/devices/system/cpu/cpu0/cache/` sebagai gantinya.
- **SAYA. Verifikasi & Pemecahan Masalah**: Jika `lscpu: failed to determine number of CPUs` terjadi di dalam `chroot`, pasang sysfs (`mount -t sysfs sys /sys`). Periksa silang `NUMA node(s)` dengan `cat /sys/devices/system/node/online`.
- **J. Penemuan & Transfer**: `man 1 lscpu`, `lscpu --help`, `/usr/share/doc/util-linux/`.

---

### 7.2 `lspci` — Perincian Pedagogis Mendalam

- **A. Masalah & Motivasi**: Nama perangkat kernel (`eth0`, `nvme0n1`) menyembunyikan topologi bus fisik, degradasi jalur PCIe, dan pengelompokan IOMMU. `lspci` memperlihatkan pohon PCIe Bus:Device.Function (BDF) yang tepat, kecepatan/lebar tautan yang dinegosiasikan, dan driver kernel yang terikat.
- **B. Identitas Perintah**: `/usr/bin/lspci` dari `pciutils`.
- **C. Tata Bahasa Sintaks**: `lspci [options]` — opsi dapat digabungkan (`-nnk`), dan `-s` menggunakan filter BDF opsional (`[[domain:]bus]:slot.func`).
- **D. Penjelasan Token demi Token**:
  ``` pesta
  sudo lspci -nnkvv -s 0000:03:00.0
  ```
  - `sudo`: Naik ke `root` (`CAP_SYS_ADMIN`) sehingga `lspci` dapat membaca ruang konfigurasi PCIe yang diperluas (`LnkCap`, `LnkSta`, `MSI-X`, `AER`). Tanpa `sudo`, blok kemampuan tersebut dihilangkan secara diam-diam!
  - `-n` / `-nn`: `-nn` mencetak **keduanya** nama dan angka `[VendorID:DeviceID]` yang dapat dibaca manusia (misalnya, `[144d:a80a]`). Menghilangkan `-nn` menyembunyikan ID numerik yang diperlukan untuk mencari tabel driver kernel (`modules.alias`).
  - `-k`: Menampilkan `Kernel driver in use:` dan `Kernel modules:`.
  - `-vv`: Kemampuan dump yang sangat bertele-tele. Menggunakan `-v` tunggal menghilangkan kemampuan PCIe yang diperluas; `-vvv` membuang ruang konfigurasi hex mentah.
  - `-s 0000:03:00.0`: Memfilter output ke Domain `0000`, Bus `03`, Slot `00`, Fungsi `0`. Menghilangkan `-s` akan membuang semua perangkat PCIe di sistem.
- **E. Analisis Keputusan Rekayasa**: `lspci` cepat, ringan, dan standar di setiap image penyelamatan Linux, sedangkan `lshw` lebih lambat dan menggabungkan data DMI/USB/penyimpanan. Gunakan `lspci -nnk` untuk debugging driver/PCIe; gunakan `setpci` hanya ketika sengaja menulis register konfigurasi PCI.
- **F. Semantik Input & Output**: Membaca `/sys/bus/pci/devices/*` dan `pci.ids`. Menulis ke `stdout`, peringatan ke `stderr`. Hanya baca; keluar dari `0` jika berhasil, `1` karena sintaks BDF tidak valid.
- **G. Eksekusi & Pengamatan**:
  - Perintah: `sudo lspci -vv -s 0000:03:00.0 | grep -E "Non-Volatile|LnkCap:|LnkSta:|Kernel driver"`
  - Contoh Keluaran:
    ```teks
    03:00.0 Pengontrol memori non-Volatil: Pengontrol SSD NVMe Samsung Electronics Co Ltd
            LnkCap: Port #0, Kecepatan 16GT/s, Lebar x4, ASPM tidak didukung
            LnkSta: Kecepatan 16GT/s (ok), Lebar x4 (ok)
            Driver kernel yang digunakan: nvme
    ```
- **H. Variasi & Contoh Kontra**:
  - `lspci -tv`: Merender pohon ASCII dari Kompleks Root, switch PCIe, dan titik akhir—penting untuk memverifikasi apakah dua NIC berbagi satu hambatan switch upstream.
  - Contoh tandingan: Menjalankan `lspci -vv` **tanpa `sudo`** akan mencetak BAR dasar dan berhenti tanpa menampilkan `LnkSta`, sehingga para teknisi membuat asumsi palsu bahwa perangkat tidak memiliki info tautan PCIe.
- **SAYA. Verifikasi & Pemecahan Masalah**: `!!! Unknown header type 7f` berarti membaca ruang konfigurasi mengembalikan semua `1` (`0xFF`), yang menunjukkan kesalahan link-down PCIe fisik atau hot-unplug. Periksa ulang `/sys/bus/pci/devices/<BDF>/current_link_speed`.
- **J. Penemuan & Transfer**: `man 8 lspci`, `lspci --help`, `update-pciids`.

---

### 7.3 `dmidecode` — Perincian Pedagogis Mendalam

- **A. Masalah & Motivasi**: Kernel OS tidak selalu menampilkan nomor seri sasis fisik, tanggal rilis BIOS, atau slot DIMM yang kosong vs. terisi di `/proc`. `dmidecode` menerjemahkan tabel **SMBIOS** yang dihasilkan firmware untuk menampilkan inventaris fisik.
- **B. Identitas Perintah**: `/usr/sbin/dmidecode` dari `dmidecode`.
- **C. Tata Bahasa Sintaks**: `dmidecode [options]` — memfilter menurut `-t <type>` (blok terstruktur) atau `-s <keyword>` (string tunggal; saling eksklusif dengan `-t`).
- **D. Penjelasan Token demi Token**:
  ``` pesta
  sudo dmidecode -t memori -q
  ```
  - `sudo`: Diperlukan karena `/sys/firmware/dmi/tables/DMI` hanya untuk root `0400`.
  - `-t memory`: Memfilter ke SMBIOS Tipe 16 (Array Memori Fisik) dan Tipe 17 (Perangkat Memori). Numerik `-t 17` membatasi secara ketat pada slot DIMM individual.
  - `-q`: Mode senyap—menekan penanganan metadata dan bidang yang tidak diketahui/tidak menarik, menjaga keluaran tetap ringkas.
- **E. Analisis Keputusan Teknik**: Gunakan `dmidecode` untuk geometri slot DIMM, versi BIOS/UEFI, dan serial motherboard/sasis. Gunakan `lshw -C memory` hanya jika Anda ingin menggabungkan info memori DMI + kernel; gunakan `/sys/class/dmi/id/*` dalam skrip untuk string sederhana seperti `product_name` tanpa memunculkan `dmidecode`.
- **F. Semantik Input & Output**: Membaca `/sys/firmware/dmi/tables/smbios_entry_point` dan `DMI` (atau `/dev/mem` pada kernel lama). Keluaran ke `stdout`; keluar dari `0` jika berhasil, `1` pada izin/kesalahan bendera, `2` pada SMBIOS yang rusak.
- **G. Eksekusi & Pengamatan**:
  - Perintah: `sudo dmidecode -s bios-version && sudo dmidecode -t 17 | grep -E "Locator:|Size:|Speed:" | head -n 6`
  - Contoh Keluaran:
    ```teks
    2.14.1
            Ukuran: 32 GB
            Pencari lokasi: DIMM_A1
            Kecepatan: 4800 MT/dtk
    ```
- **H. Variasi & Contoh Kontra**:
  - Contoh balasan: Menggabungkan `-t 0 -s bios-version` gagal dengan `Options --type and --string are mutually exclusive`.
  - Di dalam VM cloud (AWS/KVM), `dmidecode -t 17` melaporkan blok DIMM tervirtualisasi, bukan perangkat keras DDR5 fisik.
- **SAYA. Verifikasi & Pemecahan Masalah**: `/dev/mem: Operation not permitted` terjadi pada penguncian kernel UEFI Secure Boot ketika tabel DMI sysfs tidak tersedia (misalnya, kontainer yang dibatasi). Verifikasi jumlah RAM yang diisi terhadap `MemTotal` di `/proc/meminfo`.
- **J. Penemuan & Transfer**: `man 8 dmidecode`, `dmidecode --help`.

---

### 7.4 `ipmitool` — Perincian Pedagogis Mendalam

- **A. Masalah & Motivasi**: Ketika kernel OS server panik, hang, atau kehilangan konektivitas jaringan, SSH tidak berguna. `ipmitool` berbicara dengan **BMC** independen (secara lokal atau melalui jaringan out-of-band) untuk memeriksa sensor perangkat keras, membaca log peristiwa ECC/PSU, dan menghidupkan host.
- **B. Identitas Perintah**: `/usr/bin/ipmitool` dari `ipmitool`.
- **C. Tata Bahasa Sintaks**: `ipmitool [-I interface] [-H host -U user -E|-f passfile] <command> [subcommand]`. Jangan pernah meneruskan `-P <password>` pada CLI di lingkungan multi-pengguna (terlihat di `ps aux`!).
- **D. Penjelasan Token demi Token**:
  ``` pesta
  IPMI_PASSWORD='rahasia' ipmitool -I lanplus -H 10.0.100.5 -U admin -E sel elist
  ```
  - `IPMI_PASSWORD='secret'`: Menyetel variabel lingkungan yang hanya dicakup untuk pemanggilan perintah ini.
  - `-I lanplus`: Memilih RMCP+ terenkripsi IPMI v2.0 melalui port UDP 623. (Menghilangkan default `-I` ke `open` lokal `/dev/ipmi0` jika tidak ada `-H` yang diberikan).
  - `-H 10.0.100.5`: Alamat IP luar pita BMC.
  - `-U admin`: nama pengguna BMC.
  - `-E`: Memberitahukan `ipmitool` untuk membaca kata sandi dari `IPMI_PASSWORD` (alternatif aman untuk `-P`).
  - `sel elist`: Mengkueri **Log Peristiwa Sistem** dengan **diperluas** deskripsi sensor yang dapat dibaca manusia (`list` menghilangkan nama sensor).
- **E. Analisis Keputusan Rekayasa**: `ipmitool` bersifat universal di seluruh BMC lama dan modern, namun IPMI v2.0 memiliki kelemahan sandi historis (`Cipher Suite 0`). Pada server modern (Dell iDRAC9+, HPE iLO5+, Supermicro X12+), pilih **Redfish** (HTTPS REST API) untuk otomatisasi, pertahankan `ipmitool` untuk diagnostik CLI cepat dan Serial-over-LAN (`sol activate`).
- **F. Semantik Input & Output**: Berkomunikasi melalui `/dev/ipmi0` ioctls atau UDP/623 RMCP+. Menulis keluaran tabel ke `stdout`, kesalahan ke `stderr`. **Efek samping**: `chassis power cycle/off/reset` segera memutus atau memutar daya server fisik; `lan set` memutasi BMC NVRAM. Kode keluar `0` jika berhasil, `1` jika driver/auth/timeout gagal.
- **G. Eksekusi & Pengamatan**:
  - Perintah (bare-metal lokal sebagai root): `sudo ipmitool -I open mc info`
  - Contoh Keluaran:
    ```teks
    ID Perangkat: 32
    Revisi Firmware : 4.40
    Versi IPMI : 2.0
    Nama Pabrikan : Dell Inc.
    ```
- **H. Variasi & Contoh Kontra**:
  - `ipmitool chassis power cycle` vs `chassis power soft`: `cycle` melakukan pematian/penghidupan secara paksa (berisiko kerusakan sistem file jika OS hidup); `soft` mengirimkan sinyal tombol daya ACPI untuk mematikan dengan baik.
  - Contoh tandingan: Menggunakan `-I lan` (IPMI v1.5) dan bukan `-I lanplus` gagal pada BMC yang diperkeras dengan IPMI v1.5 dinonaktifkan.
- **SAYA. Verifikasi & Pemecahan Masalah**: `Could not open device at /dev/ipmi0` berarti modul `ipmi_si` / `ipmi_devintf` dibongkar atau hostnya adalah VM tanpa BMC.
- **J. Penemuan & Transfer**: `man 1 ipmitool`, `ipmitool help`, `ipmitool sel help`.

---

## 8. Bahasa Konfigurasi dan Antarmuka Inspeksi Perangkat Keras

Topologi perangkat keras dan kernel dikonfigurasikan dan diperiksa melalui tiga antarmuka virtual/boot formal.

### 8.1 Baris Perintah Boot Kernel (`/proc/cmdline`)
- **Parser & Tata Bahasa**: Diurai oleh kernel Linux (`init/main.c`) dan dibuat oleh GRUB2 dari `GRUB_CMDLINE_LINUX` di `/etc/default/grub`.
- **Sintaks Tingkat Karakter**:
  - **Token**: pasangan `key` (bendera boolean) atau `key=value` yang dipisahkan spasi. Peka huruf besar-kecil.
  - **Pemisah**: Spasi putih (` `) memisahkan parameter; koma (`,`) dan tanda hubung (`-`) digunakan di dalam nilai daftar/rentang (misalnya, `isolcpus=2-7,10`).
  - **Kutipan**: Tanda kutip ganda (`"..."`) mempertahankan spasi di dalam nilai tunggal.
- **Cakupan & Prioritas**: Global ke boot kernel. Jika parameter muncul beberapa kali, **kemunculan terakhir akan menang**.
- **Petunjuk Utama**: `intel_iommu=on iommu=pt`, `isolcpus=2-7 nohz_full=2-7`, `hugepagesz=1G hugepages=16`, `numa=off`.
- **Validasi & Muat Ulang**: Validasi konfigurasi GRUB sebelum reboot dengan `grub2-mkconfig -o /boot/grub2/grub.cfg` / `grubby --info=ALL` (RHEL) atau `update-grub` (Debian/Ubuntu). Parameter booting **tidak dapat diubah saat runtime** dan memerlukan reboot; verifikasi parameter aktif melalui `cat /proc/cmdline`.

### 8.2 Antarmuka Inspeksi & Penyetelan `procfs` (`/proc/*`)
- **Sifat**: Sistem file virtual (`proc`) memperlihatkan struktur data kernel langsung sebagai file ASCII yang dapat dibaca/ditulis.
- **Sintaks Tingkat Karakter**:
  - `/proc/cpuinfo`: Stanza dipisahkan dengan baris kosong (`\n\n`), setiap baris diformat sebagai `<key>\t: <value>`.
  - `/proc/meminfo`: Garis `Key: <value> kB` dengan lebar tetap.
  - `/proc/interrupts`: Kolom selaras spasi (`IRQ:`, jumlah per CPU, jenis pengontrol, driver).
  - `/proc/irq/<IRQ>/smp_affinity_list`: Menerima daftar CPU koma/tanda hubung (mis., `echo "2-3" > /proc/irq/45/smp_affinity_list`) atau bitmask hex (`smp_affinity`).
- **Perilaku Kesalahan**: Menulis ID CPU yang tidak valid atau nilai yang tidak didukung akan menghasilkan `EINVAL` (`Invalid argument`); menulis ke file read-only mengembalikan `EACCES` atau `EIO`.

### 8.3 `sysfs` (`/sys/*`) Perangkat Formal & Antarmuka Topologi
- **Sifat**: Sistem file virtual (`sysfs`) mengikuti aturan ketat **"satu nilai per file"**.
- **Sintaks Tingkat Karakter**:
  - File berisi satu bilangan bulat skalar, string, atau daftar yang dipisahkan spasi/koma yang diakhiri dengan `\n` (misalnya, `/sys/devices/system/node/node0/distance` berisi `10 21`).
  - **Globbing**: Shell glob merupakan standar untuk membaca di seluruh perangkat (mis., `grep . /sys/devices/system/cpu/vulnerabilities/*`).
- **Jalur Utama**:
  -`/sys/devices/system/node/nodeN/{cpulist,meminfo,distance,hugepages/}`
  -`/sys/bus/pci/devices/<BDF>/{vendor,device,numa_node,current_link_speed,current_link_width,iommu_group}`
- **Semantik Runtime**: Penulisan akan langsung berlaku di memori kernel (mis., `echo "<BDF>" > /sys/bus/pci/drivers/nvme/unbind`) dan **tidak** bertahan selama proses reboot kecuali dikonfigurasi melalui aturan `udev` atau `sysfsutils`.

---

## 9. Instalasi dan Implementasi

### Pengaturan Rantai Alat Inspeksi Manual
Pada host Linux baru, instal rangkaian pemeriksaan perangkat keras dan manajemen firmware secara manual:

**Debian / Ubuntu**:

```bash
sudo apt-get update
sudo apt-get install -y util-linux pciutils dmidecode nvme-cli numactl ipmitool efibootmgr
```


**RHEL / Rocky / AlmaLinux**:

```bash
sudo dnf install -y util-linux pciutils dmidecode nvme-cli numactl ipmitool efibootmgr
```


### Mengaktifkan Driver Kernel IPMI Lokal
Pada server bare-metal di mana `/dev/ipmi0` tidak dibuat secara otomatis:

```bash
sudo modprobe ipmi_msghandler
sudo modprobe ipmi_devintf
sudo modprobe ipmi_si
ls -l /dev/ipmi0
```

Agar tetap bertahan saat reboot, tambahkan nama modul ke `/etc/modules-load.d/ipmi.conf` (konsisten di sistem Debian/Ubuntu dan sistem keluarga RHEL).

---

## 10. Verifikasi dan Validasi

Buktikan kesehatan perangkat keras dan konfigurasi arsitektur menggunakan pemeriksaan silang independen:
1. **Topologi CPU & NUMA**:
   ``` pesta
   lscpu | grep -E "Nama model|Soket|Benang|NUMA|Bendera"
   nomor --perangkat keras
   ```
   Diharapkan: Jumlah soket cocok dengan CPU fisik; Jarak node NUMA menunjukkan `10` di diagonal dan `20–21` di luar diagonal.
2. **Negosiasi Tautan PCIe**:
   ``` pesta
   sudo lspci -vv -s 0000:03:00.0 | grep -E "LnkCap:|LnkSta:"
   ```
   Diharapkan: Kecepatan `LnkSta` (misalnya `16GT/s` untuk PCIe Gen4) dan lebar (`Width x4` atau `x16`) cocok dengan `LnkCap`. `LnkSta` yang lebih rendah menunjukkan status slot, riser, atau hemat daya yang terdegradasi.
3. **Boot UEFI & Integritas ESP**:
   ``` pesta
   ls -d /sys/firmware/efi && efibootmgr -v
   ```
   Diharapkan: `/sys/firmware/efi` ada (mengonfirmasi mode UEFI, bukan BIOS Lama) dan `BootCurrent` cocok dengan entri OS yang aktif.
4. **Kesehatan NVMe**:
   ``` pesta
   sudo nvme smart-log /dev/nvme0
   ```
   Diharapkan: `critical_warning : 0`, `media_errors : 0`, `num_err_log_entries : 0`.

---

## 11. Pemecahan masalah

### Metode Diagnostik Perangkat Keras Terstruktur 10 Langkah
1. **Tentukan gejalanya**: Bedakan antara kegagalan booting, penurunan kinerja, kesalahan I/O, atau kepanikan kernel/MCE.
2. **Periksa telemetri out-of-band terlebih dahulu**: Kueri BMC (`ipmitool sel elist`, `ipmitool sdr list`) untuk mengetahui pelambatan termal, kehilangan PSU, atau kesalahan memori ECC.
3. **Periksa buffer ring kernel**: `dmesg -T -l err,crit,alert,emerg` untuk `MCE` (Pengecualian Pemeriksaan Mesin), `AER` (Pelaporan Kesalahan Tingkat Lanjut PCIe), atau batas waktu `nvme`.
4. **Verifikasi CPU & penskalaan frekuensi**: Bandingkan `lscpu` max MHz dengan `/sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq`.
5. **Verifikasi penempatan NUMA**: Periksa `numastat -p <PID>` untuk alokasi `numa_miss` atau `other_node` yang berlebihan.
6. **Verifikasi tautan PCIe & IOMMU**: Bandingkan `LnkCap` vs. `LnkSta` di `lspci -vv`; periksa `/sys/kernel/iommu_groups/`.
7. **Periksa distribusi interupsi**: Periksa `/proc/interrupts` untuk melihat apakah semua vektor MSI-X diaktifkan atau disematkan ke CPU 0.
8. **Verifikasi kesehatan penyimpanan & TRIM**: Periksa `nvme smart-log` dan `lsblk -D` (buang granularitas).
9. **Verifikasi firmware & mikrokode**: Periksa `dmidecode -s bios-version` dan `grep microcode /proc/cpuinfo`.
10. **Isolasi perangkat keras vs. OS**: Uji dengan ISO Linux langsung atau tukar komponen/slot untuk mengonfirmasi kesalahan fisik.

### Mode Kegagalan Umum
- **Penurunan Versi Tautan PCIe**: GPU atau NIC Gen4 x16 melakukan negosiasi di `x4` atau `Gen2` karena slot kotor, cacat kabel riser, atau kesalahan konfigurasi bifurkasi di UEFI.
- **Kesalahan Memori ECC yang Tidak Dapat Diperbaiki**: Memicu **Pengecualian Pemeriksaan Mesin (MCE)** pada perangkat keras** dan kepanikan kernel secara langsung; `ipmitool sel elist` mengidentifikasi slot DIMM yang gagal (`DIMM_B2`).
- **Penghapusan Urutan Boot UEFI**: Mengganti motherboard atau menyetel ulang CMOS akan menghapus entri NVRAM `BootXXXX`; sistem turun ke EFI Shell meskipun `/boot/efi/EFI/...` masih utuh.

---

## 12. Keamanan

- **Kerentanan Saluran Samping Perangkat Keras**: Eksekusi spekulatif dan buffer mikroarsitektur bersama mengaktifkan **Spectre** (injeksi target cabang), **Meltdown** (pemuatan cache data jahat), **MDS**, dan **Retbleed**. Mitigasi (`IBRS`, `IBPB`, `KPTI`—Kernel Page Table Isolation, `retpoline`) menukar 2–15% kinerja syscall/context-switch untuk isolasi. Periksa mitigasi aktif melalui `grep . /sys/devices/system/cpu/vulnerabilities/*`.
- **Serangan DMA**: Tanpa **IOMMU** yang aktif, perangkat PCIe/Thunderbolt jahat dapat membaca/menulis RAM fisik sewenang-wenang (melewati perlindungan memori OS). Selalu aktifkan `intel_iommu=on` / `amd_iommu=on` dalam produksi.
- **UEFI Secure Boot**: Memverifikasi tanda tangan kriptografi dari modul bootloader, kernel, dan kernel terhadap kunci yang disimpan di UEFI NVRAM (`PK`, `KEK`, `db`, `dbx`), mencegah persistensi bootkit.
- **Pengerasan BMC / IPMI**: Jangan pernah mengekspos antarmuka BMC ke jaringan yang tidak tepercaya; tempatkan BMC pada VLAN manajemen out-of-band yang terisolasi, nonaktifkan IPMI v1.5 dan Cipher Suite 0 (`ipmitool lan set 1 cipher_privs ...`), putar kredensial default, dan pilih **Redfish daripada TLS**.

---

## 13. Rekayasa Lanjutan

- **Berbagi Palsu**: Ketika dua thread pada inti berbeda memodifikasi variabel independen yang berada pada **baris cache 64-byte yang sama**, MESI memaksa pembatalan validasi baris cache `M -> I -> M` yang terus-menerus memantul antar inti. Perbaiki dengan menyelaraskan struct per-thread panas ke 64 byte (`__attribute__((aligned(64)))` atau C11 `alignas(64)`).
- **NUMA Pinning & Huge Pages**: Database throughput tinggi dan pemroses paket DPDK mengikat thread pekerja dan alokasi memori ke node NUMA yang dihubungkan secara fisik ke PCIe NIC (`cat /sys/bus/pci/devices/<BDF>/numa_node`) menggunakan `numactl --cpunodebind=0 --membind=0` dan halaman besar 2 MB/1 GB untuk menghilangkan kesalahan TLB dan lalu lintas UPI lintas soket.
- **Afinitas IRQ**: Nonaktifkan `irqbalance` untuk beban kerja latensi rendah deterministik dan sematkan setiap vektor NVMe/NIC MSI-X ke inti khusus pada node NUMA lokal melalui `/proc/irq/<IRQ>/smp_affinity_list`.

---

## 14. Laboratorium Praktek

### Lab A1-1: Topologi Perangkat Keras, Tabel Halaman, dan Investigasi PCIe/NUMA yang Disuntikkan Kesalahan

1. **Tujuan Pembelajaran**: Memeriksa cache CPU/topologi NUMA, mendekode kemampuan tautan PCIe, memverifikasi isolasi IOMMU, dan mendiagnosis kesalahan konfigurasi perangkat keras/boot yang disimulasikan.
2. **Pengetahuan yang Diperlukan**: Bagian 3–8 modul ini.
3. **Lingkungan yang Diperlukan**: Host Linux (bare-metal atau KVM/QEMU VM dengan 2+ vCPU dan virtio-blk/NVMe; akses root/sudo).
4. **Topologi Sistem**:
   ```teks
   [CPU Host/VM] -- [Kompleks Root PCIe Virtual/Fisik] -- [Perangkat Penyimpanan/NIC]
          |
   [procfs / sysfs] (/proc/cpuinfo, /proc/meminfo, /sys/bus/pci, /sys/devices/system/node)
   ```
5. **Rencana Pengalamatan & Penamaan**: T/A (inspeksi perangkat keras/sistem lokal).
6. **Kondisi Awal**: Sistem Linux booting standar dengan `util-linux`, `pciutils`, `numactl`, dan `dmidecode` terinstal.
7. **Tugas**:
   - **Task 1**: Run `lscpu -e` and `lscpu -C` (or inspect `/sys/devices/system/cpu/cpu0/cache/`). Catat ukuran dan asosiatif L1d, L2, dan L3, dan hitung pembagian bit Tag/Indeks/Offset.
   - **Task 2**: Run `numactl --hardware` and inspect `/sys/devices/system/node/node0/distance`.
   - **Tugas 3**: Jalankan `lspci -tv` dan `sudo lspci -vv` di penyimpanan utama atau pengontrol jaringan Anda. Catat BDF, `LnkCap`, `LnkSta`, dan driver kernel terikatnya (`lspci -k`).
   - **Tugas 4**: Periksa `/proc/interrupts` untuk driver penyimpanan/NIC Anda dan verifikasi apakah MSI-X aktif.
8. **Perilaku yang Diharapkan**: Semua alat mengembalikan topologi koheren yang cocok dengan spesifikasi perangkat keras VM/host; `LnkSta` cocok dengan `LnkCap` pada perangkat keras fisik.
9. **Perintah Verifikasi & Hasil yang Diharapkan**:
   - `grep -E "MemTotal|HugePages_Total" /proc/meminfo` -> melaporkan total RAM dan kumpulan halaman yang besar.
   - `cat /sys/devices/system/cpu/vulnerabilities/meltdown` -> reports `Mitigation: PTI` or `Not affected`.
10. **Skenario Kegagalan (Injeksi Kesalahan yang Disengaja)**:
    - *Skenario A (Kesalahan Konfigurasi Parameter Boot Kernel)*: Tambahkan `numa=off` atau `mem=512M` ke entri GRUB pengujian (atau periksa VM KVM yang di-boot dengan `iommu=off` saat mencoba passthrough VFIO). Amati bagaimana `numactl --hardware` diciutkan menjadi satu node atau `dmesg` mencatat `No IOMMU found`.
    - *Skenario B (Simulasi PCIe/Pelepasan Driver)*: Melepaskan perangkat pengujian yang tidak penting (misalnya, NIC virtual sekunder) melalui `echo "<BDF>" > /sys/bus/pci/drivers/<drv>/unbind` dan mengamati `lspci -k` yang tidak menunjukkan `Kernel driver in use` sementara perangkat tetap terlihat di bus.
11. **Panduan Mengatasi Masalah Sistematis**:
    - Periksa `dmesg -T` untuk kesalahan pemeriksaan driver -> periksa `lspci -k -s <BDF>` -> verifikasi `/proc/cmdline` untuk flag boot terbatas -> rebind driver (`echo "<BDF>" > /sys/bus/pci/drivers/<drv>/bind`).
12. **Pembersihan dan Pemulihan**: Rebind semua perangkat pengujian yang tidak terikat dan kembalikan parameter boot GRUB sementara (`update-grub` / `grub2-mkconfig`).
13. **Further Experiments**: Benchmark memory bandwidth across NUMA nodes using `numactl --membind=0` vs. `--membind=1` on a multi-socket server.

---

## 15. Penilaian

| Tingkat | Kompetensi | Pertanyaan / Perintah Praktis | Jawaban/Verifikasi yang Diharapkan |
| :--- | :--- | :--- | :--- |
| **Tingkat 1** | **Operator** | Konversikan `0xD6` ke biner dan tafsirkan sebagai bilangan bulat bertanda tangan tak bertanda tangan dan bilangan bulat bertanda komplemen dua 8-bit. | Biner: `1101 0110`; Tidak ditandatangani: `214`; Ditandatangani: `-42`. |
| **Tingkat 2** | **Administrator** | Perintah manakah yang mengidentifikasi slot DIMM fisik yang diisi di server dan kecepatan tautan PCIe yang dinegosiasikan oleh NIC? | `sudo dmidecode -t 17` untuk DIMM; `sudo lspci -vv -s <BDF>` (`LnkSta`) untuk kecepatan/lebar tautan PCIe. |
| **Tingkat 3** | **Insinyur** | Jelaskan mengapa tabel halaman 4 tingkat berjalan di x86_64 memerlukan 4 akses memori jika TLB hilang, dan bagaimana halaman berukuran 2 MB menguranginya. | Setiap level (PML4→PDPT→PD→PT) disimpan dalam RAM (512 entri 8-byte/halaman); halaman besar 2 MB menetapkan bit `PS` di entri PD, melewatkan PT (3 akses) dan mencakup 512× lebih banyak ruang alamat per entri TLB. |
| **Tingkat 4** | **Insinyur Senior** | NIC 100GbE menunjukkan `LnkSta: Speed 8GT/s (downgraded), Width x8` ketika `LnkCap` adalah `16GT/s, Width x16`, dan semua interupsi RX mencapai CPU 0. Diagnosis dampak dan perbaikannya. | PCIe Gen3 x8 membatasi bandwidth di bawah 100 Gbps; periksa slot fisik/bifurkasi/riser. Saturasi CPU 0 menunjukkan hilangnya afinitas MSI-X atau kegagalan `irqbalance`; verifikasi `IR-PCI-MSI` di `/proc/interrupts` dan distribusikan `smp_affinity_list` pada node NUMA lokal NIC. |
| **Tingkat 5** | **Arsitek** | Rancang topologi perangkat keras, kebijakan NUMA, konfigurasi IOMMU, dan arsitektur antrean penyimpanan untuk node pemrosesan paket/deterministik <50 $\mu$s HFT. | Sematkan NIC + NVMe ke kompleks root Socket 0 PCIe; ikat utas pekerja dan halaman besar 1 GB ke NUMA Node 0 (`isolcpus`, `nohz_full`); aktifkan `intel_iommu=on iommu=pt` untuk DMA host nol-overhead; menyelaraskan struct per-thread ke baris cache 64-byte untuk menghilangkan pembagian palsu MESI. |

---

## 16. Referensi

1. **Intel Corporation**, *Panduan Pengembang Perangkat Lunak Arsitektur Intel 64 dan IA-32* (Volume 1, 3A, 3B: Panduan Pemrograman Sistem — Paging, APIC, MSR, Koherensi Cache).
2. **AMD**, *Panduan Pemrogram Arsitektur AMD64* (Volume 1–2: Pemrograman Sistem).
3. **PCI-SIG**, *Spesifikasi Basis PCI Express* (arsitektur PCIe, ECAM, MSI-X, ACS, AER).
4. **NVM Express, Inc.**, *Spesifikasi Dasar NVM Express* (Antrian Pengiriman/Penyelesaian, Perintah Admin/I/O).
5. **Forum UEFI**, *Spesifikasi Unified Extensible Firmware Interface (UEFI)* & *Spesifikasi Konfigurasi Lanjutan dan Antarmuka Daya (ACPI)*.
6. **Dokumentasi Kernel Linux**, `Documentation/admin-guide/kernel-parameters.txt`, `Documentation/arch/x86/x86_64/mm.rst`, `Documentation/PCI/pci.rst`.
7. **Linux `man-pages`**, `lscpu(1)`, `lspci(8)`, `dmidecode(8)`, `ipmitool(1)`, `proc(5)`, `numactl(8)`.
8. **Hennessy, J.L., & Patterson, D.A.**, *Arsitektur Komputer: Pendekatan Kuantitatif* (edisi ke-6, Morgan Kaufmann).
