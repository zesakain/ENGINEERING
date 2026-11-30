---
i18n:
  source: subjects/storage-databases/i1-enterprise-storage.md
  source_hash: 9b9a6dc79654
  status: translated
---

# Subyek I1: Sistem Penyimpanan Perusahaan

> **Domain**: I — Penyimpanan dan Basis Data
> **Status**: Selesai
> **Prasyarat**: Kernel & Sistem File Linux, Dasar-Dasar Jaringan (TCP/IP, Ethernet, MTU), systemd & Manajemen Layanan

---

## 1. Pendahuluan dan Definisi Masalah

Rekayasa penyimpanan perusahaan memecahkan masalah yang tampaknya sederhana: **cara mempertahankan, melindungi, berbagi, dan menyajikan byte yang dapat diubah di seluruh perangkat keras yang tidak dapat diandalkan dengan latensi dan throughput yang dapat diprediksi**.

Penyimpanan disk tunggal gagal dalam empat sumbu:
1. **Kapasitas**: Satu spindel atau namespace NVMe tidak dapat diskalakan hingga petabyte.
2. **Daya Tahan**: Drive mekanis dan sel flash gagal secara diam-diam (bit membusuk) atau secara serempak (pengontrol/kematian sedang).
3. **Ketersediaan & Konkurensi**: Beberapa host komputasi memerlukan akses yang koheren dan simultan ke data bersama tanpa merusak metadata.
4. **Kinerja**: Satu bus, antrean, atau jalur I/O menghambat beban kerja konkurensi tinggi.

Penyimpanan perusahaan mengatasinya melalui abstraksi berlapis: **penyimpanan blok** (sektor mentah melalui SAS/NVMe/iSCSI/FC), **penyimpanan file** (ruang nama hierarki POSIX/SMB melalui NFS/SMB), dan **penyimpanan objek** (payload nilai kunci tetap dan tetap melalui HTTP/S3), dikombinasikan dengan **RAID**, **LVM2**, **sistem file penjurnalan/CoW**, dan **multipathing**.

---

## 2. Sejarah dan Terminologi

## 2. Arsitektur Penyimpanan dan Mekanisme Rekayasa
Penyimpanan kelas enterprise mendamaikan realitas kegagalan perangkat keras fisik dengan jaminan konsistensi logis di berbagai paradigma arsitektur yang berbeda:
- **Redundant Array of Independent Disks (`RAID`)**: Dirumuskan oleh Patterson, Gibson, dan Katz (1988) di UC Berkeley. Mekanisme perangkat keras atau perangkat lunak (`mdadm`) mendistribusikan striping data dan perhitungan paritas ke beberapa disk fisik untuk melindungi dari kegagalan drive dan melipatgandakan throughput IO agregat.
- **Logical Volume Manager (`LVM2`)**: Dibangun di atas subsistem Device Mapper kernel Linux (`dm-mod`). LVM2 memisahkan geometri sistem file dari perangkat blok fisik yang mendasarinya dengan menggabungkan Physical Volume (`PV`) ke dalam Volume Group (`VG`), yang kemudian membagi Logical Volume (`LV`) yang fleksibel dan dapat diubah ukurannya via alokasi Physical Extent (`PE`).
- **Arsitektur Sistem File Modern (`ext4` & `XFS`)**: Sistem file standar ber-jurnal di Linux. `ext4` menyediakan alokasi blok berbasis extent, alokasi tertunda (`delalloc`), dan kompatibilitas mundur dengan `ext3`. `XFS` milik SGI mengatur ruang dan metadata menggunakan $B^+$-tree konkuren dan grup alokasi (`AG`), yang dirancang untuk file-file berukuran masif dan operasi I/O multi-core paralel.
- **Penyimpanan Copy-on-Write (`ZFS` / OpenZFS)**: Berasal dari Sun Microsystems. ZFS menyatukan pengelola volume dengan sistem file transaksional 128-bit. ZFS melenyapkan fenomena klasik "write hole" pada RAID dengan tidak pernah menimpa blok data di tempat (in-place overwrite), memverifikasi integritas data via checksum kriptografi Merkle tree, dan memperbaiki bit rot yang rusak secara otomatis saat proses scrub pool.
- **Adaptive Replacement Cache (`ARC`)**: Subsistem manajemen memori mandiri ZFS yang secara dinamis menyeimbangkan cache halaman Most Recently Used (`MRU`) dan Most Frequently Used (`MFU`), diperkuat oleh cache baca flash sekunder (`L2ARC`) dan synchronous intent log (`ZIL` / `SLOG`).
- **Protokol Network Attached Storage (`NFS` & `SMB`)**: Protokol sistem file terdistribusi. `NFS` berevolusi dari sesi UDP/RPC stateless (`NFSv3`) menjadi sesi TCP stateful dengan operasi majemuk (`NFSv4.x`) yang terintegrasi dengan keamanan Kerberos. `SMB` (Server Message Block / CIFS, diimplementasikan di Linux oleh Samba) menangani semantik ACL Windows/POSIX lintas-platform, penguncian file, dan integrasi direktori.
- **Protokol Block Fabric (`iSCSI` & `IQN`)**: Protokol enkapsulasi penyimpanan SAN (`RFC 3720`, `RFC 7143`) yang mentransportasikan SCSI Command Descriptor Blocks (`CDB`) mentah melintasi jaringan TCP/IP standar. Endpoint dan target penyimpanan diidentifikasi secara global menggunakan struktur iSCSI Qualified Name (`IQN`: `iqn.YYYY-MM.reversed.domain:identifier`).
- **Dinamika Kinerja (`IOPS` & Kedalaman Antrean)**: Input/Output Operations Per Second mengukur tingkat penyelesaian transaksi diskrit. Pada skala besar, latensi penyimpanan dikendalikan oleh waktu pencarian fisik (seek time), keausan sel flash, saturasi bus, dan kedalaman antrean perintah konkuren pada penjadwal I/O kernel.

---

## 3. Dasar-dasar

### 3.1 Paradigma Penyimpanan: Blok vs. File vs. Objek

Sebelum memilih protokol penyimpanan atau sistem file, teknisi harus memahami **di mana namespace dan batas konsistensi berada**:

1. **Penyimpanan Blok** memperlihatkan Alamat Blok Logis mentah yang belum diformat (LBA, biasanya sektor 512B atau 4 KiB). Array penyimpanan *tidak tahu* apa itu file atau direktori; itu hanya membaca dan menulis blok berukuran tetap. OS host memformat blok-blok tersebut dengan sistem file (ext4, XFS) dan memiliki cache halaman dan penguncian. Karena dua host yang menyimpan cache tampilan berbeda dari blok mentah yang sama di RAM akan menimpa metadata masing-masing, **penyimpanan blok hanya bersifat host tunggal** kecuali dimediasi oleh sistem file yang mendukung cluster (GFS2, OCFS2).
2. **Penyimpanan File** memindahkan sistem file *ke server penyimpanan*. Klien memasang pohon direktori hierarki melalui jaringan (NFS, SMB) dan mengeluarkan operasi rentang byte atau tingkat file (`open`, `read`, `write`, `flock`). Beberapa klien dapat dengan aman berbagi file yang sama karena server membuat serial metadata dan status kunci.
3. **Penyimpanan Objek** mengabaikan hierarki POSIX dan penulisan rentang byte di tempat. Data disimpan sebagai blob yang tidak dapat diubah yang diidentifikasi dengan kunci datar di dalam bucket, diakses melalui panggilan HTTP REST tanpa status (`PUT`, `GET`, `DELETE`). Tanpa penguncian POSIX atau semantik penulisan acak, penyimpanan objek berskala horizontal hingga exabytes.

| Dimensi | Penyimpanan Blok | Penyimpanan File | Penyimpanan Objek |
| :--- | :--- | :--- | :--- |
| **Abstraksi** | Sektor berukuran tetap (LBA 512B / 4KiB) | Direktori hierarki + file rentang byte | Namespace datar: Bucket + Key + Metadata + Blob |
| **Protokol Akses** | NVMe, SAS/SATA, iSCSI, Saluran Fibre | NFSv3/v4, SMB2/3 | HTTP/HTTPS (API S3, Swift) |
| **Metadata** | Minimal (LBA, ukuran); FS memiliki struktur | POSIX/ACL kaya (`uid`, `gid`, `mtime`, kunci) | Header nilai kunci sewenang-wenang yang ditentukan pengguna |
| **Konsistensi** | Kepemilikan host tunggal (kecuali FS berkerumun seperti GFS2/OCFS2) | Semantik POSIX (NFS) atau kunci rentang byte (SMB) | Baca-setelah-tulis yang akhirnya atau kuat (S3 modern) |
| **Kasus Penggunaan Utama** | Basis data, disk VM, volume boot | Dir rumah bersama, artefak CI, media | Cadangan, data lake, aset statis, cloud-native |

### 3.2 Matematika RAID, Paritas, dan Probabilitas URE

Misalkan $N$ adalah jumlah disk dalam array dan $C$ adalah kapasitas disk terkecil yang dapat digunakan:

- **RAID 0 (Striping)**: Dapat digunakan $= N \times C$. Toleransi kesalahan $= 0$. Data dibagi ke dalam disk $N$ menjadi beberapa bagian (misalnya, 64 KiB). Setiap kehilangan satu disk akan menghancurkan keseluruhan array.
- **RAID 1 (Mirroring)**: Dapat digunakan $= C$ (untuk mirror 2 arah). Toleransi kesalahan $= N - 1$. Setiap penulisan masuk ke semua mirror $N$ secara bersamaan (penalti penulisan $= 1\times$); pembacaan dapat diseimbangkan di semua spindel $N$.
- **RAID 5 (Paritas Terdistribusi Tunggal)**: Dapat digunakan $= (N - 1) \times C$ ($N \ge 3$). Toleransi kesalahan $= 1$ disk. Paritas $P$ dihitung melalui XOR bitwise di semua potongan data dalam satu garis:
  $$P = D_1 \oplus D_2 \oplus \dots \oplus D_{N-1}$$
  Jika disk $D_2$ gagal, disk tersebut direkonstruksi dengan melakukan XOR pada disk yang masih ada dengan paritas: $D_2 = P \oplus D_1 \oplus D_3 \oplus \dots \oplus D_{N-1}$.
  **Mengapa penulisan acak kecil membutuhkan 4 I/O (Penalti Tulis = 4)**: Untuk memperbarui $D_1 \to D_1'$ tanpa membaca semua disk $N-1$, pengontrol menggunakan identitas $P' = P \oplus D_1 \oplus D_1'$. Hal ini memerlukan **4 I/Os terpisah**: (1) membaca $D_1$ lama, (2) membaca $P$ lama, (3) menulis $D_1'$ baru, (4) menulis $P'$ baru.
- **RAID 6 (Paritas Terdistribusi Ganda)**: Dapat digunakan $= (N - 2) \times C$ ($N \ge 4$). Toleransi kesalahan $= 2$ disk. Menggunakan dua sindrom independen: $P$ (XOR) dan $Q$ (Perkalian Reed-Solomon di Bidang Galois $GF(2^8)$: $Q = g^0 D_1 \oplus g^1 D_2 \oplus \dots \oplus g^{N-3} D_{N-1}$, dengan $g$ adalah generator $GF(2^8)$). Karena $P$ dan $Q$ harus dibaca dan ditulis ulang, penulisan acak kecil akan menimbulkan **6 I/Os** (baca $D_1, P, Q$; tulis $D_1', P', Q'$).
- **RAID 10 (1+0, Cermin Bergaris)**: Dapat digunakan $= (N / 2) \times C$ ($N \ge 4$, genap). Bertahan dari 1 kegagalan disk *per pasangan mirror*. Pembuatan ulang adalah salinan berurutan cepat dari cermin yang masih ada dengan perhitungan paritas nol.

#### Lubang Tulis RAID 5/6
Misalkan array RAID-5 menjalankan pembaruan strip ($D_1 \to D_1'$ dan $P \to P'$). Jika listrik mati *setelah* $D_1'$ dikomit ke platter/flash tetapi *sebelum* $P'$ ditulis, garis akan dibiarkan dalam keadaan tidak konsisten ($P \neq D_1' \oplus D_2 \oplus \dots$). Karena tidak ada checksum pada stripe, array melakukan booting secara normal dan secara diam-diam menyajikan paritas yang rusak. Jika disk kedua kemudian gagal, rekonstruksi menghitung sampah.
- **Mitigasi**: Cache Tulis yang Didukung Baterai/Flash (BBWC/FBWC) pada RAID perangkat keras, bitmap/jurnal tujuan tulis `mdadm` (`--write-journal`), atau **ZFS RAID-Z** (yang tidak pernah menimpa garis aktif pada tempatnya—ia menulis garis baru dan secara atom memperbarui penunjuk pohon Merkle induk).

#### Kemungkinan Kesalahan Baca yang Tidak Dapat Dipulihkan (URE) Selama Pembuatan Ulang
Setiap disk memiliki tingkat Kesalahan Baca Tidak Dapat Dipulihkan (URE) yang ditentukan $p_{\text{URE}}$ per bit baca:
- HDD SATA Konsumen: $p_{\text{URE}} \approx 10^{-14}$ (1 bit yang tidak dapat dipulihkan per $10^{14}$ bit $\approx 12.5\text{ TB}$ dibaca).
- Drive SAS/NVMe perusahaan: $p_{\text{URE}} \approx 10^{-15}$ hingga $10^{-16}$.

Ketika disk dalam array RAID-5 gagal, pengontrol harus membaca **setiap bit** dari semua $(N-1)$ disk yang masih ada untuk merekonstruksinya. Dengan memodelkan setiap bit yang dibaca sebagai uji coba Bernoulli independen, kemungkinan menemukan **setidaknya satu** URE di total $B$ bit yang dibaca adalah:
$$P(\text{URE} \ge 1) = 1 - (1 - p_{\text{URE}})^B \approx 1 - e^{-B \cdot p_{\text{URE}}}$$

*Contoh Bekerja (4-disk 16 TB SATA RAID-5)*:
- Data yang tersisa untuk dibaca: $(4 - 1) \times 16\text{ TB} = 48\text{ TB}$.
- Konversi ke bit (TB desimal): $B = 48 \times 10^{12}\text{ bytes} \times 8\text{ bits/byte} = 3.84 \times 10^{14}\text{ bits}$.
- Dengan $p_{\text{URE}} = 10^{-14}$:
  $$P(\text{URE} \ge 1) \approx 1 - e^{-(3.84 \times 10^{14})(10^{-14})} = 1 - e^{-3.84} \approx 0.9785 \text{ (97.9\%!)}$$
Bahkan untuk 4-disk 4 TB SATA RAID-5 yang lebih kecil ($B = 9.6 \times 10^{13}$ bit), $P(\text{URE} \ge 1) = 1 - e^{-0.96} \approx 61.7\%$. Dalam RAID-5, satu URE selama pembangunan kembali berarti strip tidak dapat direkonstruksi, sehingga menyebabkan kehilangan data atau kegagalan array. **Inilah sebabnya RAID-5 dihentikan untuk drive multi-terabyte dan digantikan dengan RAID-6 (yang mentoleransi URE pada satu disk menggunakan $Q$) atau RAID-10.**

### 3.3 Metrik Kinerja Penyimpanan & Hukum Little

Empat metrik mengatur kinerja penyimpanan:
- **Latensi ($L$)**: Waktu dari pengiriman I/O hingga selesai (ms atau $\mu$s), sama dengan $\text{Queue Time} + \text{Service Time}$.
- **Kedalaman Antrian ($QD$)**: Jumlah permintaan I/O dalam penerbangan secara bersamaan.
- **IOPS**: Permintaan I/O terpisah diselesaikan per detik.
- **Throughput ($T$)**: Byte yang ditransfer per detik: $\text{Throughput} = \text{IOPS} \times \text{Block Size}$.

**Hukum Little** menghubungkan konkurensi, latensi, dan tingkat penyelesaian dalam sistem antrian kondisi tunak:
$$\text{QD} = \text{IOPS} \times L_{\text{seconds}} \implies \text{IOPS} = \frac{\text{QD}}{L_{\text{seconds}}}$$

*Intuisi Progresif*:
1. **Single-thread ($QD = 1$)**: Misalkan drive NVMe memiliki waktu layanan $L = 100\,\mu\text{s} = 0.0001\text{ s}$. Pada $QD = 1$, aplikasi menunggu setiap I/O selesai sebelum mengirimkan yang berikutnya, membatasi kinerja pada $\text{IOPS} = 1 / 0.0001 = 10,000\text{ IOPS}$ (hanya ~40 MiB/s pada blok 4 KiB), meskipun drive dalam keadaan idle di antara saluran NAND internal.
2. **Menskalakan Kedalaman Antrean ($QD = 32$)**: Dengan mempertahankan 32 permintaan dalam penerbangan (`io_uring` / `libaio`), drive diparalelkan di seluruh die NAND. Jika latensi tetap mendekati $120\,\mu\text{s}$, $\text{IOPS} = 32 / 0.00012 \approx 266,667\text{ IOPS}$.
3. **Saturation Knee (Kurva Tongkat Hoki)**: Setelah $QD$ melampaui saluran paralel perangkat keras, permintaan tambahan akan berada dalam antrean alih-alih dieksekusi lebih cepat. IOPS stabil di batas atas fisik perangkat ($\text{IOPS}_{\max}$), sementara latensi meningkat secara linear seiring dengan kedalaman antrean ($L = \text{QD} / \text{IOPS}_{\max}$). Meningkatkan $QD$ dari 64 menjadi 512 pada drive jenuh menghasilkan *nol* IOPS tambahan dan $8\times$ latensi ekor lebih buruk (`p99`).

---

## 4. Arsitektur

### 4.1 Tumpukan Penyimpanan Linux

```mermaid
flowchart TD
    APP["User-Space Application (open/read/write/fsync)"] --> VFS["Linux VFS (Virtual File System)"]
    VFS --> FS["Filesystem (ext4 / XFS / ZFS / NFS / CIFS)"]
    FS --> PC["Page Cache / ZFS ARC"]
    PC --> BLK["Generic Block Layer (bio / blk-mq)"]
    BLK --> DM["Device Mapper (LVM2 / dm-multipath / dm-crypt) & md (RAID)"]
    DM --> SCHED["I/O Scheduler (none / mq-deadline / kyber / bfq)"]
    SCHED --> DRV["Storage Driver (nvme / ahci / scsi_mod / iscsi_tcp)"]
    DRV --> HW["Physical Media / Network Fabric"]
```


### 4.2 iSCSI & Topologi Multipath

```
+-----------------------+               +-----------------------+
|   Initiator Host      |               |    Target Array       |
|  (Linux Client)       |               |   (LIO / targetcli)   |
|                       |               |                       |
|  /dev/mapper/mpatha   |               |   Backstore:          |
|    /      \           |               |   /dev/vg_san/lun0    |
| /dev/sda   /dev/sdb   |               |                       |
|    |          |       |               |   TPG1 (Portal Group) |
|  NIC1       NIC2      |               |   NIC1       NIC2     |
|10.10.1.11  10.10.2.11 |               |10.10.1.10  10.10.2.10 |
+----+----------+-------+               +----+----------+-------+
     |          |                            |          |
     +----VLAN10+----------------------------+          |
                +-----------VLAN20----------------------+
```


---

## 5. Mekanisme Internal

### 5.1 LVM2 & Pemeta Perangkat
LVM2 bukanlah driver kernel itu sendiri; ini adalah **manajer metadata ruang pengguna** yang memprogram kerangka kerja kernel **Device Mapper (`dm`)**. Setiap blok logis I/O melewati tabel pemetaan (`dmsetup table`) yang menerjemahkan offset Logical Extent (LE) menjadi Physical Extent (PE) pada perangkat yang mendasarinya:

1. **Volume Fisik (PV)**: Perangkat blok yang diberi stempel dengan header LVM 1 MiB + area metadata (UUID, ukuran PE, default 4 MiB).
2. **Volume Group (VG)**: Kumpulan virtual yang menggabungkan PE di satu atau beberapa PV.
3. **Volume Logis (LV)**: Perangkat blok virtual (`/dev/dm-N`, disinkronkan sebagai `/dev/<vg>/<lv>` dan `/dev/mapper/<vg>-<lv>`) yang didukung oleh target `dm`:
   - `dm-linear`: Menggabungkan PE yang bersebelahan atau tidak bersebelahan.
   - `dm-stripe`: Menyisipkan potongan di beberapa PV untuk bandwidth.
   - `dm-thin`: **Thin Provisioning** mengalokasikan blok fisik dari `thin-pool` hanya pada penulisan pertama (alokasikan saat penulisan). Beberapa LV tipis dapat melakukan overcommit pada penyimpanan fisik, dan snapshot terjadi secara instan karena mereka berbagi blok read-only dan hanya mengalokasikan blok baru ketika asal atau snapshot ditulis (Copy-on-Write).

### 5.2 Sistem file: Penjurnalan (ext4, XFS) vs. Copy-on-Write (ZFS)

Ketika sistem file memodifikasi metadata (mengalokasikan inode, memperbarui entri direktori, memperluas file), kehilangan daya di tengah operasi dapat menyebabkan struktur pada disk tidak konsisten. Sistem file menyelesaikan masalah ini dengan dua cara yang berbeda secara mendasar:

1. **Penjurnalan (`ext4`, `XFS`)**: Sebelum memodifikasi metadata di tempatnya, sistem file menulis deskripsi perubahan yang dimaksudkan ke log tulis-depan melingkar (`jbd2` di ext4; log XFS).
   - Dalam mode `data=ordered` default ext4, **blok data file dipindahkan ke disk *sebelum* catatan penerapan metadata memasuki jurnal**. Hal ini mencegah file menunjuk ke blok sampah yang tidak diinisialisasi setelah crash tanpa menimbulkan penalti tulis 2× dari `data=journal`.
   - Saat dipasang setelah crash, kernel memutar ulang transaksi jurnal yang dilakukan dalam hitungan detik daripada memindai seluruh disk dengan `fsck`.
2. **Copy-on-Write Merkle Tree (`ZFS`)**: ZFS **tidak pernah menimpa data atau metadata langsung di tempatnya**.
   - Setiap blok berisi checksum kriptografi (Fletcher4, SHA-256, atau BLAKE3) yang disimpan di blok penunjuk *induk*, membentuk **pohon Merkle** yang memvalidasi sendiri dan berakar di **Uberblock**.
   - Penulisan mengalokasikan blok bebas *baru*, menulis data, menulis blok induk baru hingga Uberblock baru, dan secara atom mengganti Uberblock aktif (buffer ring modulo 128 slot). Jika daya mati saat proses penulisan, Uberblock sebelumnya masih menunjuk ke pohon yang 100% konsisten—menghilangkan kelas korupsi lubang tulis `fsck` dan RAID.

| Fitur | ext4 | XFS | ZFS (OpenZFS) |
| :--- | :--- | :--- | :--- |
| **Model Konsistensi** | Jurnal `jbd2` (default metadata: `data=ordered`) | Log tulis-depan metadata (log XFS) | Pohon Merkle Copy-on-Write (CoW); uberblock atom |
| **Unit Alokasi** | Luas (hingga 128 MiB bersebelahan) | B+luasan pohon + Grup Alokasi (AG) | Catatan blok variabel (`recordsize`, default 128 KiB) |
| **Penyusutan Online** | Tidak (hanya offline `resize2fs`) | **Tidak** (hanya tumbuh melalui `xfs_growfs`) | Pool shrink terbatas (penghapusan perangkat pada cermin/garis) |
| **Checksum** | Hanya checksum metadata (`metadata_csum`) | Metadata CRC32c saja | **Data menyeluruh + metadata** (SHA-256 / Fletcher4 / BLAKE3) |
| **Foto** | Melalui LVM2 (tingkat blok, penalti Kontrak Karya) | Melalui LVM2 atau `reflink` (`cp --reflink`) | Snapshot KK asli, seketika, tanpa salinan |
| **Caching** | Tembolok Halaman Kernel | Tembolok Halaman Kernel | ARC (RAM) + L2ARC (NVMe baca) + SLOG (sinkronisasi tulis ZIL) |

**Jalur Penulisan Sinkronisasi ZFS (ZIL & SLOG)**:
Aplikasi yang mengeluarkan `O_SYNC`, `fsync()`, atau NFS `COMMIT` tidak dapat kembali hingga byte berada pada media non-volatil. Menghapus seluruh Grup Transaksi (TXG) pada setiap `fsync()` akan menghancurkan latensi, jadi ZFS membagi jalur penulisan:
- **Penulisan Async** masuk ke RAM (ARC) dan dihapus secara berurutan dalam TXG setiap ~5 detik.
- **Penulisan sinkronisasi** ditulis *segera* ke **ZFS Intent Log (ZIL)** (di kumpulan secara default, atau pada perangkat NVMe **SLOG** khusus berlatensi rendah dan terlindungi dari kehilangan daya) sehingga `fsync()` kembali dalam mikrodetik, sementara data yang sama *juga* dimasukkan ke dalam TXG berikutnya. Dalam pengoperasian normal, ZIL/SLOG bersifat **hanya tulis**; itu hanya dibaca selama pemulihan kerusakan pada impor kumpulan.

### 5.3 NFSv3 vs. NFSv4.1 / v4.2
- **NFSv3 (RFC 1813)**: Server tanpa kewarganegaraan. Setiap RPC (`LOOKUP`, `READ`, `WRITE`) bersifat independen, memerlukan daemon tambahan (`rpcbind` di 111, `mountd`, `statd`, `lockd`) pada port dinamis. Sulit untuk firewall; tidak ada enkripsi bawaan.
- **NFSv4.1 / v4.2 (RFC 8881 / RFC 7862)**: Stateful, port tunggal (**TCP 2049**). Mengganti urutan multi-RPC yang cerewet dengan RPC **COMPOUND** (menggabungkan `PUTROOTFH`, `LOOKUP`, `OPEN`, `READ` dalam satu perjalanan pulang pergi TCP). Mendukung **Privasi Kerberos (`sec=krb5p`)**, **pNFS** (jalur data paralel), **trunking sesi**, dan di **v4.2**: salinan sisi server, file sparse, dan label keamanan SELinux.

### 5.4 Alur Protokol iSCSI
1. **Penemuan**: Inisiator terhubung ke Target TCP **3260**, mengirim `SendTargets=All`, menerima IP portal (`10.10.1.10:3260`) dan Target IQN.
2. **Login**: Inisiator mengautentikasi (tidak ada atau CHAP / mutual CHAP) dan menegosiasikan `MaxRecvDataSegmentLength`, `HeaderDigest`, `DataDigest`.
3. **Fase Fitur Lengkap**: Kernel `scsi_mod` menghasilkan Blok Deskriptor Perintah SCSI (`READ(10)`, `WRITE(10)`, `INQUIRY`); `iscsi_tcp` merangkum setiap CDB di dalam PDU iSCSI melalui TCP/IP. Kernel melihat `/dev/sdX` seperti disk SAS lokal.

---

## 6. Ketergantungan

| Subsistem | Modul Kernel | Paket Ruang Pengguna (Debian/Ubuntu \| keluarga RHEL) | Unit & Port Systemd |
| :--- | :--- | :--- | :--- |
| **Serangan MD** | `md_mod`, `raid1`, `raid456` | `mdadm` \| `mdadm` | `mdmonitor.service` |
| **LVM2** | `dm_mod`, `dm_thin_pool`, `dm_snapshot` | `lvm2` \| `lvm2` | `lvm2-monitor.service` |
| **ZFS** | `zfs`, `spl` (DKMS/kmod) | `zfsutils-linux` \| `zfs` (repo OpenZFS) | `zfs-import-cache`, `zfs-mount` |
| **Server NFS** | `nfsd`, `sunrpc`, `lockd` | `nfs-kernel-server` \| `nfs-utils` | `nfs-server.service` (TCP/UDP 2049; v3 juga 111) |
| **Samba (UKM)** | T/A (ruang pengguna) / `cifs` (klien) | `samba` \| `samba` | `smbd.service` (TCP 445), `nmbd` (UDP 137/138) |
| **Target iSCSI** | `target_core_mod`, `iscsi_target_mod` | `targetcli-fb` \| `targetcli` | `rtslib-fb-targetctl` / `target.service` (TCP 3260) |
| **Inisiator iSCSI** | `iscsi_tcp`, `scsi_transport_iscsi` | `open-iscsi` \| `iscsi-initiator-utils` | `iscsid.service`, `open-iscsi.service` |
| **Multijalur** | `dm_multipath`, `dm_round_robin` | `multipath-tools` \| `device-mapper-multipath` | `multipathd.service` |

---

## 7. Antarmuka Baris Perintah

Bagian 7.1–7.5 menyediakan **referensi cepat 13 dimensi** untuk semua alat penyimpanan utama. Bagian 7.6–7.8 menyediakan **Pedagogi Perintah 10 bagian lengkap** untuk `zpool`/`zfs`, `iscsiadm`, dan `fio`.

### 7.1 `mdadm` — Manajer RAID Perangkat Lunak Linux (Referensi Cepat 13 Dimensi)
1. **Identitas biner**: `/sbin/mdadm` (paket `mdadm`).
2. **Tujuan**: Membuat, merakit, memantau, dan mengelola array RAID kernel Linux `md`.
3. **Tata bahasa sintaksis**: `mdadm [mode] <device> [options] <component-devices...>`
   Mode: `-C/--create`, `-A/--assemble`, `-D/--detail`, `--manage`, `--monitor`.
4. **Pilihan**: `-l/--level=0|1|5|6|10`, `-n/--raid-devices=N`, `-x/--spare-devices=N`, `-b/--bitmap=internal`, `--assume-clean`.
5. **Input**: Blokir jalur perangkat (`/dev/sd[b-e]`), `/etc/mdadm/mdadm.conf` (Debian) atau `/etc/mdadm.conf` (RHEL).
6. **Output**: status array/UUID `stdout`; `--detail --scan` mengeluarkan baris konfigurasi; `stderr` untuk peringatan perangkat sibuk/superblock.
7. **Efek samping**: Menulis superblock MD (default v1.2) ke perangkat komponen; mendaftarkan `/dev/mdX` di kernel.
8. **Izin**: Membutuhkan `root` (`CAP_SYS_ADMIN`).
9. **Status keluar**: `0` sukses; `1` terdegradasi/gagal pemeriksaan; `2` kesalahan/penggunaan fatal.
10. **Verifikasi**: `cat /proc/mdstat` dan `mdadm --detail /dev/md0`.
11. **Diagnosis kesalahan**: `"Device or resource busy"` → perangkat dipasang, dipegang oleh LVM, atau sudah menjadi bagian dari array aktif (`lsblk`, `fuser`).
12. **Penemuan**: `man 8 mdadm`, `man 5 mdadm.conf`, `mdadm --help`.
13. **Catatan Distro**: Jalur konfigurasi adalah `/etc/mdadm/mdadm.conf` di Debian/Ubuntu (memerlukan `update-initramfs -u` setelah perubahan) vs. `/etc/mdadm.conf` di RHEL (`dracut -f`).

### 7.2 `lvcreate` / `lvs` — Manajemen Volume Logis LVM2 (Referensi Cepat 13 Dimensi)
1. **Identitas biner**: `/sbin/lvcreate`, `/sbin/lvs` (paket `lvm2`).
2. **Tujuan**: Mengalokasikan LV dari VG (`lvcreate`) dan melaporkan atribut LV (`lvs`).
3. **Tata bahasa sintaksis**: `lvcreate [options] -n <lv_name> <vg_name>` | `lvs [options] [vg/lv]`
4. **Opsi**: `-L <size>` (misalnya, `50G`), `-l 100%FREE`, `-T` (kolam tipis/vol), `-V <virtualsize>`, `-s` (snapshot), `-o +segtype,thin_count` (`lvs`).
5. **Masukan**: Nama VG/LV, `/etc/lvm/lvm.conf`.
6. **Output**: `lvs` mencetak kolom tabel; `--reportformat json` menghasilkan JSON untuk otomatisasi.
7. **Efek samping**: Memperbarui metadata VG pada PV; membuat `/dev/<vg>/<lv>` dan `/dev/mapper/<vg>-<lv>`.
8. **Izin**: `root` (`CAP_SYS_ADMIN`).
9. **Status keluar**: `0` sukses; `5` (kegagalan perintah LVM, misalnya, luasnya tidak mencukupi).
10. **Verifikasi**: `lvs -a -o +devices`, `dmsetup table`.
11. **Diagnosis kesalahan**: `"Insufficient free space"` → periksa luasan bebas `vgs` (`VFree`).
12. **Penemuan**: `man 8 lvcreate`, `man 8 lvs`, `man 7 lvmthin`.
13. **Catatan Distro**: Perilaku `lvm2` upstream yang identik; RHEL mengaktifkan `lvmlockd` di repo cluster HA.

### 7.3 `zpool` / `zfs` — Administrasi Kumpulan Data dan Kumpulan OpenZFS (Referensi Cepat 13 Dimensi)
1. **Identitas biner**: `/sbin/zpool`, `/sbin/zfs` (paket `zfsutils-linux` / `zfs`).
2. **Tujuan**: `zpool` mengelola kumpulan penyimpanan fisik (vdevs); `zfs` mengelola sistem file, zvols, snapshot, dan replikasi.
3. **Tata bahasa sintaksis**: `zpool <subcommand> <pool> [vdev_spec]` | `zfs <subcommand> [options] <dataset>`
4.**Pilihan**: `zpool create -o ashift=12 tank raidz2 sdb sdc sdd sde`; `zfs set compression=lz4 tank/data`; `zfs snapshot tank/data@snap1`; `zfs send -i @s1 @s2 | zfs recv ...`.
5. **Input**: Blokir perangkat (disarankan `/dev/disk/by-id/...`), properti kumpulan data, aliran stdin untuk `zfs recv`.
6. **Output**: `zpool status` menunjukkan status vdev (`ONLINE`, `DEGRADED`), jumlah kesalahan baca/tulis/checksum; `zfs list -H -p` menghasilkan byte parsable yang dibatasi tab dan ramah skrip.
7. **Efek samping**: Memberi label pada disk dengan label vdev ZFS; memasang kumpulan data secara otomatis di `/<pool>/<dataset>`.
8. **Izin**: `root` (atau didelegasikan melalui `zfs allow`).
9. **Status keluar**: `0` sukses; kesalahan `1`; `2` penggunaan CLI tidak valid.
10. **Verifikasi**: `zpool status -x`, `zfs get all tank/data`.
11. **Diagnosis kesalahan**: `"cannot import 'tank': one or more devices is currently unavailable"` → periksa `zpool import` dengan `-d /dev/disk/by-id`.
12. **Penemuan**: `man 8 zpool`, `man 8 zfs`, `man 4 zfs` (parameter modul).
13. **Catatan Distro**: Ubuntu mengirimkan modul kernel ZFS secara asli; RHEL memerlukan paket OpenZFS EPEL/dkms atau kABI.

### 7.4 `iscsiadm` — Utilitas Inisiator Open-iSCSI (Referensi Cepat 13 Dimensi)
1. **Identitas biner**: `/sbin/iscsiadm` (paket `open-iscsi` / `iscsi-initiator-utils`).
2. **Tujuan**: Menemukan target iSCSI, mengelola DB node, dan masuk/keluar sesi iSCSI.
3. **Tata bahasa sintaksis**: `iscsiadm -m <mode> [options]` (`discovery`, `node`, `session`).
4. **Opsi**: `-t st` (`sendtargets`), `-p <ip:port>`, `-T <iqn>`, `-l` (login), `-u` (logout), `-P 3` (cetakan sesi detail).
5. **Input**: `/etc/iscsi/iscsid.conf`, `/etc/iscsi/initiatorname.iscsi`, node DB di bawah `/etc/iscsi/nodes/`.
6. **Output**: `stdout` menemukan portal/IQN atau sesi TCP aktif.
7. **Efek samping**: Memunculkan node host/perangkat SCSI (`/dev/sdX`) di kernel; mempertahankan catatan target di `/etc/iscsi/nodes/`.
8. **Izin**: `root`.
9. **Status keluar**: `0` sukses; Sesi `2` tidak ditemukan; Koneksi `8` ditolak/batas waktu; `21` tidak ada benda yang ditemukan.
10. **Verifikasi**: `iscsiadm -m session -P 3`, `lsscsi`, `lsblk`.
11. **Diagnosis kesalahan**: `"initiator reported error (24 - iSCSI login failed due to authorization failure)"` → verifikasi inisiator IQN ACL sesuai target dan rahasia CHAP.
12. **Penemuan**: `man 8 iscsiadm`.
13. **Catatan Distro**: Layanannya adalah `open-iscsi` + `iscsid` di Debian/Ubuntu vs `iscsid` di RHEL.

### 7.5 `fio` — Penguji I/O Fleksibel (Referensi Cepat 13 Dimensi)
1. **Identitas biner**: `/usr/bin/fio` (paket `fio`).
2. **Tujuan**: Tolok ukur penyimpanan sintetis di seluruh mesin I/O yang dapat dikonfigurasi, ukuran blok, pola, dan kedalaman antrean.
3. **Tata bahasa sintaksis**: `fio [options] [jobfile.fio]`
4. **Opsi**: `--name=randread`, `--ioengine=libaio|io_uring`, `--direct=1` (melewati cache halaman), `--rw=randread|randrw|write`, `--bs=4k|1m`, `--iodepth=32`, `--numjobs=4`, `--time_based --runtime=60`, `--output-format=json`.
5. **Input**: Flag CLI atau file pekerjaan `.fio` bergaya INI; file target atau perangkat blok mentah (`--filename=/dev/nvme0n1`).
6. **Output**: `stdout` IOPS, bandwidth (MiB/s), persentil latensi (`clat` p50/p95/p99/p99.99), penggunaan CPU.
7. **Efek samping**: **Merusak** jika `--filename` menunjuk ke perangkat blok mentah dengan beban kerja tulis!
8. **Izin**: Izin pengguna pada direktori pengujian; `root` untuk perangkat blok mentah.
9. **Status keluar**: `0` sukses; bukan nol pada kesalahan I/O atau pekerjaan tidak valid.
10. **Verifikasi**: Periksa ulang dengan `iostat -xz 1` saat dijalankan.
11. **Diagnosis kesalahan**: izin `"io_uring"`/kegagalan detik dalam kontainer → kembali ke `--ioengine=libaio` atau `psync`.
12. **Penemuan**: `man 1 fio`, `/usr/share/doc/fio/examples/`.
13. **Catatan Distro**: Tersedia dalam repo standar di Debian/Ubuntu dan RHEL.

---

### 7.6 Pedagogi Perintah: `zpool` / `zfs`

- **A. Masalah & Motivasi**: Penyimpanan Linux tradisional membagi manajemen volume (`mdadm` + `lvm2`) dari sistem file (`ext4`/`xfs`). Karena sistem file tidak memiliki visibilitas ke dalam array RAID yang mendasarinya dan array RAID tidak memiliki checksum data file, pembusukan bit diam-diam tidak terdeteksi dan snapshot dikenakan penalti Kontrak Karya yang berat. `zpool` dan `zfs` menyatukan orkestrasi kumpulan fisik dan manajemen kumpulan data logis ke dalam satu tumpukan Kontrak Karya transaksional.
- **B. Identitas Perintah**: `/sbin/zpool` (mengelola vdev fisik, kesehatan kumpulan, scrub, dan impor) dan `/sbin/zfs` (mengelola kumpulan data, properti, snapshot, klon, dan aliran `send`/`recv`).
- **C. Tata Bahasa Sintaks**:
  -`zpool create [-f] [-o pool_prop=val] [-O fs_prop=val] <pool> <vdev_type> <dev1> [<dev2> ...]`
  -`zfs <snapshot|send|recv|set|get> [options] <dataset[@snap]>`
- **D. Penjelasan Token demi Token dari Perintah Sebenarnya**:
  ```bash
  sudo zpool create -o ashift=12 -O compression=lz4 -O atime=off tank mirror /dev/disk/by-id/nvme-eui.01 /dev/disk/by-id/nvme-eui.02
  ```
  - `sudo`: Naik ke `root` untuk menulis label vdev dan mengeluarkan `ioctl` ke `/dev/zfs`.
  - `zpool create`: Subperintah yang menginisialisasi kumpulan penyimpanan baru dan memasang kumpulan data akarnya.
  - `-o ashift=12`: Properti tingkat kumpulan (huruf kecil `-o`) menyetel perataan sektor menjadi $2^{12} = 4096$ byte. **Tidak dapat diubah setelah pembuatan**—kesalahan ini pada drive 4Kn/NVMe menyebabkan amplifikasi tulis permanen.
  - `-O compression=lz4`: Properti kumpulan data root (huruf besar `-O`) yang diwarisi oleh semua kumpulan data anak, memungkinkan kompresi inline LZ4 yang cepat.
  - `-O atime=off`: Menonaktifkan penulisan metadata waktu akses pada setiap file yang dibaca, menghilangkan pembaruan pohon Kontrak Karya yang tidak diperlukan.
  - `tank`: Nama kumpulan baru (dipasang di `/tank` secara default).
  - `mirror`: Topologi vdev tingkat atas (cermin 2 arah).
  - `/dev/disk/by-id/...`: Jalur WWN/EUI perangkat keras yang persisten, bukan `/dev/sdX`, yang dapat dinomori ulang saat reboot.
- **E. Analisis Keputusan Rekayasa**: Mengapa `mirror` vs `raidz2`? Menghapus beberapa vdev `mirror` (setara dengan RAID-10) menghasilkan IOPS acak $N_{\text{vdevs}}\times$ dan resilvering berurutan yang cepat—ideal untuk database dan image VM. `raidz2` memaksimalkan kapasitas yang dapat digunakan sekaligus bertahan dari 2 kegagalan disk, dengan mengorbankan IOPS vdev tunggal—ideal untuk pencadangan dan NAS massal.
- **F. Semantik Input/Output**: `zpool status` membaca status kernel `spa` melalui `/dev/zfs` `ioctl` dan mencetak `ONLINE`/`DEGRADED` plus Penghitung `READ`/`WRITE`/`CKSUM`. `zfs send` membuat serial delta snapshot ke `stdout` sebagai aliran biner; `zfs recv` membaca aliran itu dari `stdin` dan menerapkannya secara atom.
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi**:
  ```bash
  # Buat kumpulan lab yang didukung file 2 disk, ambil snapshot, dan periksa
  truncate -s 1G /tmp/d1.img /tmp/d2.img
  sudo zpool create -o ashift=12 labpool mirror /tmp/d1.img /tmp/d2.img
  sudo zfs create -o compression=lz4 labpool/app
  echo "v1" | sudo tee /labpool/app/data.txt
  sudo zfs snapshot labpool/app@s1
  sudo zpool status labpool
  ```
- **H. Variasi & Contoh Kontra**:
  - *Contoh tandingan*: `zpool create tank sdb sdc` tanpa `mirror` membuat **kumpulan bergaris (RAID-0)**! Kehilangan salah satu disk akan menghancurkan seluruh kumpulan. Selalu verifikasi `zpool status` menunjukkan `mirror-0` atau `raidz2-0`.
  - *Replikasi tambahan*: `zfs send -i @s1 tank/app@s2 | ssh backup zfs recv -F bak/app`.
- **SAYA. Verifikasi & Pemecahan Masalah**: Jalankan `zpool status -x` (cetakan sehat `all pools are healthy`). Kesalahan `CKSUM` yang bukan nol menunjukkan kerusakan perangkat keras/kabel yang diam-diam ditangkap dan disembuhkan oleh paritas ZFS.
- **J. Penemuan & Transfer**: `man 8 zpool`, `man 8 zfs`, `man 7 zpoolprops`, `man 7 zfsprops`.

---

### 7.7 Pedagogi Perintah: `iscsiadm`

- **A. Masalah & Motivasi**: Disk lokal tidak dapat dibagikan ke seluruh server fisik atau dipasang kembali secara dinamis selama failover. iSCSI memecahkan masalah ini dengan mengenkapsulasi perintah blok SCSI di dalam TCP/IP, memungkinkan host Linux untuk memasang SAN LUN jarak jauh melalui Ethernet standar. `iscsiadm` adalah CLI bidang kontrol yang menemukan portal target, menyimpan catatan target, dan membuat sesi kernel iSCSI.
- **B. Identitas Perintah**: `/sbin/iscsiadm` (dari `open-iscsi` di Debian/Ubuntu, `iscsi-initiator-utils` di RHEL). Berkomunikasi dengan `iscsid` melalui soket Unix dan mengelola `/etc/iscsi/nodes/`.
- **C. Tata Bahasa Sintaks**: `iscsiadm -m <discovery|node|session> [-t sendtargets] [-p ip:port] [-T iqn] [-l|-u|-o op] [-P level]`
- **D. Penjelasan Token demi Token dari Perintah Sebenarnya**:
  ```bash
  sudo iscsiadm -m node -T iqn.2026-11.local.sea:storage.lun0 -p 10.10.1.10:3260 --login
  ```
  - `-m node`: Beroperasi pada database node persisten (`/etc/iscsi/nodes/`) yang diisi oleh proses `-m discovery` sebelumnya.
  - `-T iqn.2026-11.local.sea:storage.lun0`: Menentukan Target IQN yang tepat untuk diautentikasi.
  - `-p 10.10.1.10:3260`: Memilih IP dan port portal jaringan tertentu (penting dalam topologi multi-jalur di mana IQN yang sama dapat dijangkau melalui dua VLAN).
  - `--login` (atau `-l`): Memerintahkan `iscsid` untuk membuka koneksi TCP, melakukan negosiasi CHAP, dan mendaftarkan host/LUN SCSI di kernel Linux (`iscsi_tcp`).
- **E. Analisis Keputusan Rekayasa**: Selalu jalankan penemuan (`-m discovery -t st -p <ip>`) *sebelum* `--login` sehingga `iscsiadm` mengisi `/etc/iscsi/nodes/` dengan parameter target (`node.startup = automatic`). Dalam lingkungan multipath, masuk ke *kedua* portal (`10.10.1.10` dan `10.10.2.10`) sehingga `dm-multipath` melihat dua jalur independen (`/dev/sda`, `/dev/sdb`) ke WWID yang sama.
- **F. Semantik Input/Output**: Discovery mengeluarkan `<portal>,<tpgt> <iqn>` ke `stdout` dan menulis file node di bawah `/etc/iscsi/nodes/<iqn>/<portal>`. Mode sesi (`-m session -P 3`) mencetak parameter yang dinegosiasikan, host SCSI yang terpasang, dan nama perangkat `/dev/sdX`.
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi**:
  ```bash
  sudo iscsiadm -m discovery -t sendtargets -p 10.10.1.10:3260
  sudo iscsiadm -m node -T iqn.2026-11.local.sea:storage.lun0 -p 10.10.1.10:3260 --login
  sudo iscsiadm -m session -P 3
  ```
- **H. Variasi & Contoh Kontra**:
  - *Contoh tandingan*: Menjalankan `iscsiadm -m node --login` *tanpa* `-T` atau `-p` masuk ke **setiap** target yang ditemukan di `/etc/iscsi/nodes/`, yang secara tidak sengaja dapat memasang LUN yang tidak diinginkan pada fabric SAN bersama.
  - *Keluar & bersihkan*: `iscsiadm -m node -T <iqn> -u` keluar; `-o delete` menghapus catatan node persisten.
- **SAYA. Verifikasi & Pemecahan Masalah**: `iscsiadm -m session -P 3` harus menampilkan `iSCSI Session State: LOGGED_IN` dan `Attached scsi disk sdX State: running`. Kode keluar `24` menunjukkan penolakan CHAP atau Initiator IQN ACL pada target.
- **J. Penemuan & Transfer**: `man 8 iscsiadm`, `/etc/iscsi/iscsid.conf`.

---

### 7.8 Pedagogi Perintah: `fio`

- **A. Masalah & Motivasi**: Tolok ukur naif seperti `dd if=/dev/zero of=testfile bs=1M count=1000` mengukur **kecepatan RAM cache halaman Linux**, bukan kecepatan disk, dan hanya menguji penulisan thread tunggal berurutan. Beban kerja nyata (database, VM) mengeluarkan 4 KiB I/O acak secara bersamaan yang melewati cache halaman (`O_DIRECT`). `fio` menyediakan pengukuran IOPS, bandwidth, dan latensi tail yang deterministik dan dapat direproduksi (`p99`, `p99.99`).
- **B. Identitas Perintah**: `/usr/bin/fio` (paket `fio`).
- **C. Tata Bahasa Sintaks**: `fio [--global-options] --name=<job> [job-options] | fio <jobfile.fio>`
- **D. Penjelasan Token demi Token dari Perintah Sebenarnya**:
  ```bash
  fio --name=db_oltp --filename=/mnt/app/bench.dat --size=4G --ioengine=libaio --direct=1 --rw=randrw --rwmixread=70 --bs=8k --iodepth=32 --numjobs=4 --time_based --runtime=60 --group_reporting
  ```
  - `--name=db_oltp`: Memulai definisi pekerjaan bernama `db_oltp`.
  - `--filename=/mnt/app/bench.dat`: File target pada sistem file yang terpasang (aman; tidak menimpa tabel partisi mentah).
  - `--size=4G`: Mengalokasikan file pengujian 4 GiB (harus melebihi ukuran pengontrol penyimpanan/cache RAID sehingga Anda menguji media, bukan cache DRAM).
  - `--ioengine=libaio`: Menggunakan I/O asinkron Linux (`io_submit`/`io_getevents`), diperlukan untuk menjaga beberapa I/O dalam penerbangan secara bersamaan.
  - `--direct=1`: Membuka file dengan `O_DIRECT`, melewati cache halaman kernel sehingga proses baca/tulis masuk ke perangkat penyimpanan.
  - `--rw=randrw --rwmixread=70`: Mensimulasikan beban kerja database OLTP (70% pembacaan acak, 30% penulisan acak).
  - `--bs=8k`: Cocok dengan ukuran halaman 8 KiB PostgreSQL.
  - `--iodepth=32`: Menyimpan 32 I/O bersamaan dalam penerbangan *per pekerjaan* (total $QD = 4 \times 32 = 128$).
  - `--numjobs=4`: Memunculkan 4 proses/utas pekerja paralel.
  - `--time_based --runtime=60`: Berjalan selama 60 detik penuh bahkan jika 4 GiB dilalui lebih awal, memastikan pengukuran dalam keadaan stabil.
  - `--group_reporting`: Menggabungkan keempat pekerjaan menjadi satu ringkasan, bukan 4 blok terpisah.
- **E. Analisis Keputusan Rekayasa**: Mengapa `--ioengine=libaio` (atau `io_uring`) dan bukan `sync` default? Dengan `sync`, `--iodepth=32` **diam-diam diabaikan**—thread diblokir setelah setiap I/O ($QD = 1$), sehingga secara artifisial membatasi IOPS sesuai Hukum Little.
- **F. Semantik Input/Output**: Menulis/membaca blok pengujian dan mencetak bagian `read:` / `write:` dengan `IOPS`, `BW (MiB/s)`, `slat` (latensi pengiriman), `clat` (persentil latensi penyelesaian `50.00th`, `99.00th`, `99.99th`), dan pemanfaatan `cpu`. Gunakan `--output-format=json` untuk alur regresi otomatis.
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi**: Jalankan perintah di atas di dalam `/mnt/app` sambil menonton `iostat -xz 1` di terminal kedua; verifikasi `aqu-sz` (ukuran antrean rata-rata) cocok dengan `numjobs × iodepth` saat jenuh.
- **H. Variasi & Contoh Kontra**:
  - *Contoh tandingan (Penghancuran Data)*: Menjalankan `fio --filename=/dev/nvme0n1 --rw=randwrite` **menghancurkan tabel partisi dan sistem file** di `/dev/nvme0n1`. Hanya targetkan perangkat blok mentah pada disk uji khusus yang belum diformat.
  - *Peringatan bypass cache*: Di ZFS, perilaku `O_DIRECT` bervariasi menurut versi OpenZFS (`direct=always|standard`); uji file yang lebih besar dari `zfs_arc_max` atau gunakan zvols/disk mentah.
- **SAYA. Verifikasi & Pemecahan Masalah**: Jika `fio` melaporkan `io_uring` `Operation not permitted` di dalam wadah, alihkan ke `--ioengine=libaio`. Selalu verifikasi persentil `clat` `99.00th`, bukan hanya latensi rata-rata.
- **J. Penemuan & Transfer**: `man 1 fio`, `/usr/share/doc/fio/examples/`.

---

## 8. Bahasa Konfigurasi

### 8.1 `/etc/exports` (Tabel Ekspor Server NFS)

#### Tingkat Karakter & Mekanika Leksikal
- **Parser**: `exportfs` (`nfs-utils` / `nfs-kernel-server`) membaca `/etc/exports` dan `/etc/exports.d/*.exports` (urutan leksikografis).
- **Struktur baris**: Setiap baris mendefinisikan satu direktori yang diekspor diikuti oleh satu atau lebih tupel `<client>(<options>)`:
  ```text
  /srv/nfs/export/shared 10.10.20.0/24(rw,sinkronisasi,no_subtree_check,root_squash) 10.10.20.50(ro,all_squash)
  ```
- **Komentar & Kelanjutan Baris**: `#` memulai komentar hingga akhir baris; `\` yang tertinggal bergabung dengan baris berikutnya.
- **Path Quoting**: Jalur yang berisi spasi harus diberi tanda kutip ganda (`"/srv/nfs/My Share"`).
- **Aturan Spasi Kritis**: **Nol spasi diperbolehkan antara `<client>` dan `(`**.
  - `10.10.20.0/24(rw)` → `10.10.20.0/24` mendapat `rw`.
  - `10.10.20.0/24 (rw)` → Diurai sebagai **dua spesifikasi klien terpisah**: `10.10.20.0/24` (dengan opsi *default*, yaitu **`ro`**!) dan `*` (dunia!) dengan `(rw)`! Ruang tunggal ini adalah salah satu kesalahan konfigurasi NFS yang paling terkenal dalam produksi.

#### Mekanika Tingkat Semantik
- **Default Implisit**: Opsi apa pun yang dihilangkan dari `(...)` akan dikembalikan ke `ro`, `sync`, `root_squash`, `wdelay`, `no_subtree_check` (`nfs-utils` modern). Selalu nyatakan `rw`/`ro`, `sync`, dan `root_squash` secara eksplisit.
- **Pencocokan & Kekhususan Klien**: Klien dapat berupa CIDR IPv4/IPv6 (`10.10.20.0/24`), IP tunggal, wildcard DNS (`*.prod.internal`), netgroup NIS (`@web_tier`), atau `*`. Entri host/IP yang lebih spesifik lebih diutamakan daripada wildcard.
- **NFSv4 Pseudo-Root (`fsid=0`)**: NFSv4 menyajikan semua ekspor dalam satu root virtual (`/`). Menandai `/srv/nfs/export` dengan `fsid=0,crossmnt` memungkinkan klien memasang `server:/shared`, bukan `server:/srv/nfs/export/shared`.
- **Status & Validasi Kernel**: `exportfs -rav` mem-parsing file, menentukan nama host, dan memasukkan tabel ekspor aktif ke `/proc/fs/nfsd/exports` (dan `/var/lib/nfs/etab`). `exportfs -v` menampilkan opsi efektif *aktual* (termasuk default), yang segera mengungkap bug spasi.
- **Perilaku Kesalahan**: Kesalahan sintaksis pada satu baris mencatat peringatan ke `stderr`/`journald` dan **lewati baris itu saja**; baris yang valid masih dimuat (muat sebagian).

### 8.2 `/etc/samba/smb.conf` (Konfigurasi Samba INI)

#### Tingkat Karakter & Mekanika Leksikal
- **Parser**: `smbd` dan `testparm` menggunakan parser INI khusus Samba.
- **Komentar & Lanjutan**: `#` dan `;` memulai komentar; `\` di akhir baris melanjutkan arahan panjang.
- **Bagian**: `[section_name]` (tidak peka huruf besar-kecil untuk `[global]` bawaan, `[homes]`, `[printers]`; mempertahankan huruf besar-kecil untuk nama berbagi).
- **Pasangan Nilai-Kunci**: `key = value`. Kunci **tidak peka huruf besar-kecil** dan spasi internal diciutkan (`read only = no` sama dengan `ReadOnly = No`). Nilai peka huruf besar-kecil untuk jalur (`path = /srv/samba/Data`) dan tidak peka huruf besar-kecil untuk boolean (`yes`/`no`, `true`/`false`, `1`/`0`).
- **Tipe Data**:
  - Boolean: `yes`/`no`, `1`/`0`.
  - Daftar (dipisahkan spasi atau koma): `valid users = @storage_eng, alice`. Awalan `@` menunjukkan grup Unix/NIS; `+` menunjukkan grup Unix saja.
  - Mode Oktal: `create mask = 0660`, `directory mask = 0770`.

#### Mekanika Tingkat Semantik
- **Cakupan & Warisan**:
  - `[global]` mendefinisikan protokol seluruh server, autentikasi, dan default keamanan (`server min protocol = SMB2_10`, `smb encrypt = required`, `map to guest = never`).
  - Bagian berbagi (`[engineering]`) mewarisi semua default tingkat berbagi dari `[global]` dan menimpanya secara lokal.
  - **Bagian Ajaib**: `[homes]` secara dinamis memetakan `\\server\<username>` ke direktori home Unix pengguna yang diautentikasi; `[printers]` memperlihatkan antrian cetak CUPS.
- **Muat Ulang Waktu Proses**: `smbd` memeriksa waktu `smb.conf` setiap ~60 detik dan memuat ulang secara otomatis, atau segera melalui `smbcontrol all reload-config` (sesi TCP yang ada mempertahankan definisi berbagi yang lama hingga terhubung kembali).
- **Validasi & Perilaku Kesalahan**: Jalankan `testparm -s` untuk mengurai, menandai parameter yang tidak digunakan lagi/bertentangan, dan membuang konfigurasi non-default yang efektif. Kunci yang tidak diketahui dicatat ke `/var/log/samba/log.smbd` dan **diabaikan (fail-open)**; kesalahan parse yang fatal mencegah startup `smbd`.

---

## 9. Instalasi dan Implementasi

### 9.1 Server NFSv4.2 (Penerapan Manual)

**Debian / Ubuntu**:

```bash
sudo apt-get update && sudo apt-get install -y nfs-kernel-server
```

**RHEL / Rocky / AlmaLinux**:

```bash
sudo dnf install -y nfs-utils
```


1. **Buat pola root ekspor & pengikatan (NFSv4 pseudo-root)**:

```bash
sudo mkdir -p /srv/nfs/export/shared
sudo chown nobody:nogroup /srv/nfs/export/shared   # RHEL: nobody:nobody
sudo chmod 0750 /srv/nfs/export/shared
```

2. **Konfigurasi `/etc/exports`**:

```text
/srv/nfs/export         10.10.20.0/24(ro,sync,fsid=0,crossmnt,no_subtree_check)
/srv/nfs/export/shared  10.10.20.0/24(rw,sync,no_subtree_check,root_squash)
```

3. **Terapkan, aktifkan, dan buka firewall**:

```bash
sudo exportfs -rav
sudo systemctl enable --now nfs-server
# RHEL firewalld: sudo firewall-cmd --permanent --add-service=nfs && sudo firewall-cmd --reload
# Debian/Ubuntu ufw: sudo ufw allow from 10.10.20.0/24 to any port 2049 proto tcp
```

4. **Pemasangan klien (NFSv4.2)**:

```bash
sudo mount -t nfs4 -o vers=4.2,rw,hard,timeo=600,retrans=2 10.10.20.10:/shared /mnt/shared
```


### 9.2 Target iSCSI (`targetcli`) & Inisiator Multijalur
1.**Tepat Sasaran (`10.10.1.10`, `10.10.2.10`)**:

```bash
# Debian: apt install targetcli-fb | RHEL: dnf install targetcli
sudo targetcli /backstores/block create dev=/dev/vg_san/lun0 name=lun0
sudo targetcli /iscsi create iqn.2026-11.local.sea:storage.lun0
sudo targetcli /iscsi/iqn.2026-11.local.sea:storage.lun0/tpg1/luns create /backstores/block/lun0
sudo targetcli /iscsi/iqn.2026-11.local.sea:storage.lun0/tpg1/acls create iqn.2026-11.local.sea:client01
sudo targetcli /iscsi/iqn.2026-11.local.sea:storage.lun0/tpg1/portals create 10.10.1.10 3260
sudo targetcli /iscsi/iqn.2026-11.local.sea:storage.lun0/tpg1/portals create 10.10.2.10 3260
sudo targetcli saveconfig
```

2. **Pada Inisiator**:
   Atur `/etc/iscsi/initiatorname.iscsi` ke `InitiatorName=iqn.2026-11.local.sea:client01`, mulai ulang `iscsid`, temukan dan masuk di kedua portal, lalu konfigurasikan `/etc/multipath.conf` dan aktifkan `multipathd`.

---

## 10. Verifikasi dan Validasi

| Lapisan | Perintah | Indikator Sehat | Indikator Kegagalan |
| :--- | :--- | :--- | :--- |
| **Serangan MD** | `cat /proc/mdstat` | `[UU]` (semua anggota aktif) | `[U_]` (terdegradasi), `resync` terhenti |
| **LVM2** | `lvs -a -o +lv_health_status` | `lv_active`, peringatan kesehatan kosong | `partial`, `refresh needed`, kolam tipis >90% |
| **ZFS** | `zpool status -x` | `all pools are healthy` | `DEGRADED`, `FAULTED`, bukan nol `CKSUM` |
| **NFS** | `exportfs -v` / `nfsstat -m` | Ekspor terdaftar dengan CIDR & `vers=4.2` yang diharapkan | Tabel ekspor kosong; Penggantian `vers=3` |
| **Samba** | `testparm -s` / `smbstatus` | Keluar dari `0`; sesi SMB3_11 aktif | Kesalahan sintaksis; `NT_STATUS_ACCESS_DENIED` |
| **iSCSI** | `iscsiadm -m session -P 3` | `iSCSI Session State: LOGGED_IN` | `TRANSPORT_ERROR`, jalur hilang |
| **Multijalur** | `multipath -ll` | `status=active` di kedua jalur, `ready` | `faulty`, `ghost` tanpa ALUA |

---

## 11. Pemecahan masalah

### Metode Diagnostik Penyimpanan Terstruktur 10 Langkah
1. **Tentukan gejala & cakupan**: Host tunggal vs. semua host; read-only vs. I/O hang vs. korupsi.
2. **Periksa lapisan fisik & tautan**: `dmesg -T | grep -iE 'nvme|ata|scsi|iscsi|xfs|ext4'`, `smartctl -a /dev/sdX`, NIC link/MTU (`ip -s link`).
3. **Periksa sesi multipath & iSCSI**: `multipath -ll`, `iscsiadm -m session`.
4. **Periksa kesehatan RAID / LVM / ZFS**: `/proc/mdstat`, `pvs`/`vgs`/`lvs`, `zpool status`.
5. **Periksa status pemasangan & sistem file**: `findmnt`, `df -h`, `df -i` (kelelahan inode!).
6. **Periksa jaringan & firewall (untuk NAS/SAN)**: `ss -tulpn`, `nft list ruleset`, `ping -M do -s 8972 <target>` (MTU).
7. **Periksa daemon & ekspor/bagikan konfigurasi**: `exportfs -v`, `testparm -s`, `systemctl status`.
8. **Periksa autentikasi & izin**: POSIX `stat`, ACLs (`getfacl`), `root_squash`, SELinux/AppArmor (`ausearch -m avc`).
9. **Mengukur latensi I/O & saturasi antrean**: `iostat -xz 1` (`await`, `%util`, `aqu-sz`).
10. **Isolasi & reproduksi**: Uji perangkat blok mentah vs. sistem file vs. protokol jaringan (`fio`).

### Mode Kegagalan Umum
- **`Read-only file system` (EROFS)**: Kernel memasang ulang ext4/XFS `ro` karena kesalahan I/O yang mendasari atau kerusakan metadata. Jangan pernah membabi buta `remount,rw`; periksa `dmesg`, lepas, dan jalankan `fsck.ext4 -n` atau `xfs_repair -n`.
- **NFS Stale File Handle (`ESTALE`)**: Server membuat ulang/mengganti direktori atau sistem file yang diekspor tanpa memperbarui mount klien, atau `fsid` diubah. Pasang kembali di klien.
- **LVM Thin Pool Exhaustion**: Ketika `thin-pool` mencapai 100% penggunaan data atau metadata, semua LV tipis membekukan atau mengembalikan `EIO`. Pantau `Data%` dan `Meta%` melalui `lvs`, dan konfigurasikan `thin_pool_autoextend_threshold` di `/etc/lvm/lvm.conf`.

---

## 12. Keamanan

- **Enkripsi saat Istirahat**: Gunakan `dm-crypt` / LUKS2 (`cryptsetup luksFormat --type luks2`) atau enkripsi asli ZFS (`zfs create -o encryption=aes-256-gcm -o keyformat=passphrase`) untuk melindungi dari pencurian disk fisik/kebocoran penonaktifan.
- **Enkripsi dalam Transit**:
  - **NFS**: Jangan pernah mengekspos `sec=sys` biasa melalui jaringan yang tidak tepercaya (UID dinyatakan oleh klien!). Menerapkan privasi Kerberos (`sec=krb5p`) atau terowongan IPsec/WireGuard.
  - **SMB**: Setel `server min protocol = SMB2_10` (nonaktifkan SMBv1!) dan `smb encrypt = required` (AES-128-GCM/AES-256-GCM di SMB3).
  - **iSCSI**: Mengisolasi lalu lintas penyimpanan pada VLAN khusus yang tidak dirutekan, menerapkan IQN ACL inisiator, dan menggunakan CHAP (atau IPsec) bersama.
- **Hak Istimewa Terkecil**: Selalu gunakan `root_squash` di `/etc/exports` kecuali booting tanpa disk secara eksplisit memerlukan `no_root_squash`. Batasi pembagian Samba melalui `valid users` dan izin POSIX/ACL tingkat OS.

---

## 13. Rekayasa Lanjutan

- **Pemilihan Penjadwal I/O (`blk-mq`)**: Mengatur `none` untuk drive NVMe berkecepatan tinggi (perangkat keras memiliki antrean 64K+); gunakan `mq-deadline` untuk disk pemintalan SATA/SAS atau pengontrol RAID untuk mencegah kelaparan.
- **Penyelarasan & `ashift`**: 4Kn dan SSD memiliki 4 KiB (atau 8 KiB) sektor/halaman fisik. Partisi yang tidak selaras atau ZFS `ashift=9` (512B) pada drive 4Kn menyebabkan amplifikasi baca-modifikasi-tulis yang parah. Selalu sejajarkan partisi ke 1 MiB (`parted -a optimal`) dan atur `ashift=12` (4 KiB) atau `13` (8 KiB) di ZFS.
- **Pemasangan NFS `hard` vs `soft`**: Selalu gunakan dudukan `hard` untuk data yang dapat ditulis/penting (`soft` mengembalikan `EIO` ke aplikasi tepat waktu, sehingga berisiko mengalami kerusakan data diam-diam). Gabungkan `hard` dengan `intr` (ditangani kernel) dan `timeo` yang sesuai.
- **ZFS Tuning**: Batasi ARC pada server dengan beban kerja campuran (misalnya database) melalui `/etc/modprobe.d/zfs.conf` (`options zfs zfs_arc_max=...`) sehingga ZFS tidak menghabiskan memori aplikasi karena lonjakan alokasi yang tiba-tiba.

---

## 14. Laboratorium Praktek

### Lab I1.1: Penyediaan Tipis LVM2, RAID-10, dan Tolok Ukur `fio`
1. **Tujuan Pembelajaran**: Membangun susunan perangkat lunak RAID-10, penyediaan tipis lapisan LVM2, memformat XFS, dan mengukur IOPS 4K acak vs. throughput 1M berurutan.
2. **Pengetahuan yang Diperlukan**: Bagian 3–8 modul ini.
3. **Lingkungan yang Diperlukan**: 1 KVM/QEMU VM dengan 4 disk virtual (`/dev/vd[b-e]`, masing-masing 5 GiB).
4. **Topologi**: Host tunggal `lab-storage01` dengan 4 disk virtio-blk → `md0` (RAID-10) → `vg_data` → `tp_main` → `lv_app` → `/mnt/app`.
5. **Pengalamatan**: Localhost (`127.0.0.1`).
6. **Kondisi Awal**: VM Debian 12 atau Rocky 9 baru dengan `mdadm`, `lvm2`, `xfsprogs`, `fio` terinstal.
7. **Tugas**:
   - Buat `/dev/md0` (RAID-10, 4 disk).
   - Inisialisasi `/dev/md0` sebagai PV, buat `vg_data`, buat kumpulan tipis 10 GiB `tp_main`, buat `lv_app` volume tipis 8 GiB dan format dengan XFS.
   - Jalankan `fio --name=4k_randread --filename=/mnt/app/testfile --size=1G --bs=4k --rw=randread --ioengine=libaio --direct=1 --iodepth=32 --runtime=20 --time_based`.
   - Ambil snapshot tipis `lv_app_snap` sebelum memodifikasi `/mnt/app/testfile`.
8. **Perilaku yang Diharapkan**: Array melaporkan `[UUUU]`, XFS dipasang dengan rapi, `fio` melaporkan IOPS dan latensi `clat` sub-milidetik/rendah-ms.
9. **Verifikasi**: `cat /proc/mdstat`, `lvs -a`, `xfs_info /mnt/app`.
10. **Injeksi Kegagalan**: Satu disk gagal: `sudo mdadm --manage /dev/md0 --fail /dev/vdc`. Amati `/proc/mdstat` (`[U_UU]`) dan verifikasi `fio` terus berjalan tanpa kehilangan data. Hapus dan tambahkan kembali `/dev/vdc` untuk mengamati pembangunan kembali.
11. **Pemecahan Masalah Sistematis**: Periksa `dmesg`, `mdadm --detail /dev/md0`, `iostat -xz 1` selama pembangunan kembali.
12. **Pembersihan**: `umount /mnt/app`, `lvremove`, `vgremove`, `mdadm --stop /dev/md0`, `mdadm --zero-superblock /dev/vd[b-e]`.
13. **Eksperimen Lebih Lanjut**: Ulangi dengan `raid5` dan bandingkan IOPS penulisan acak 4K dengan `raid10` untuk mengamati penalti penulisan RAID-5.

### Lab I1.2: Server NFSv4.2 + Injeksi Kesalahan (Bug Spasi `exports`)
1. **Tujuan Pembelajaran**: Menerapkan ekspor NFSv4.2 dan mendiagnosis kegagalan sintaks/izin `/etc/exports` klasik.
2. **Lingkungan yang Diperlukan**: 2 VM (`nfs-srv` `10.10.20.10`, `nfs-cli` `10.10.20.11`).
3. **Tugas**: Konfigurasikan `/srv/nfs/export/shared` di `nfs-srv`, pasang melalui `vers=4.2` di `nfs-cli`, verifikasi baca/tulis sebagai pengguna non-root.
4. **Injeksi Kegagalan**: Masukkan spasi antara CIDR dan `(` di `/etc/exports`: `/srv/nfs/export/shared 10.10.20.0/24 (rw,sync)`. Jalankan `exportfs -rav` dan coba menulis dari `nfs-cli`.
5. **Pemecahan Masalah Sistematis**: Periksa `exportfs -v` di server (menunjukkan `(ro)` untuk `10.10.20.0/24` dan `(rw)` untuk `*`!), periksa opsi `mount` di klien, perbaiki spasi, ekspor ulang.

---

## 15. Penilaian (Tingkat Kompetensi 1–5)

| Tingkat | Tugas Penilaian | Kriteria Lulus |
| :--- | :--- | :--- |
| **Level 1 (Fondasi)** | Jelaskan perbedaan antara penyimpanan blok, file, dan objek, serta hitung kapasitas yang dapat digunakan dan toleransi kesalahan disk 6×4 TB di RAID 5, RAID 6, dan RAID 10. | Perhitungan yang akurat (20 TB / 16 TB / 12 TB) dan penjelasan yang jelas tentang lubang tulis RAID-5 dan risiko pembangunan kembali URE. |
| **Tingkat 2 (Praktisi)** | Hanya menggunakan `man`, buat kumpulan tipis LVM2, alokasikan LV tipis, format XFS, dan validasi `/etc/samba/smb.conf` yang disediakan dengan `testparm`. | Hirarki LV yang benar, keluaran `testparm -s` bersih, tidak ada `chmod 777`. |
| **Level 3 (Insinyur Sistem)** | Menyebarkan server NFSv4.2 dengan aturan `root_squash` dan firewall; tolok ukur pemasangan NVMe/blok dengan `fio` (`--direct=1`) dan jelaskan bagaimana `QD` memengaruhi IOPS/latensi melalui Little's Law. | Pemasangan `vers=4.2` terverifikasi, firewall dibatasi pada subnet klien, analisis `fio` akurat. |
| **Level 4 (Insinyur Senior)** | Diagnosis skenario 3 kesalahan: (a) RAID `md` yang terdegradasi, (b) bug spasi putih `exports`, (c) ketidakcocokan CHAP inisiator iSCSI, dalam waktu 30 menit menggunakan diagnostik terstruktur. | Bukti akar penyebab untuk ketiga kesalahan (log `cat /proc/mdstat`, `exportfs -v`, `iscsiadm`) dan remediasi bersih. |
| **Level 5 (Arsitek Utama)** | Rancang arsitektur penyimpanan multi-terabyte untuk database OLTP IOPS tinggi vs. arsip cadangan, yang membenarkan topologi RAID/ZFS, ukuran SLOG/ARC, multipathing, dan enkripsi. | ADR yang dapat dipertahankan mencakup amplifikasi tulis, domain kegagalan, RPO/RTO, dan trade-off biaya/kinerja. |

---

## 16. Referensi

1. **RFC 1813**: *Spesifikasi Protokol NFS Versi 3* (IETF, 1995).
2. **RFC 8881**: *Sistem File Jaringan (NFS) Versi 4 Protokol Versi Kecil 1* (IETF, 2020).
3. **RFC 7862**: *Network File System (NFS) Versi 4 Protokol Minor Versi 2* (IETF, 2016).
4. **RFC 7143**: *Protokol Antarmuka Sistem Komputer Kecil Internet (iSCSI) (Konsolidasi)* (IETF, 2014).
5. **RFC 3721**: *Penamaan dan Penemuan Antarmuka Sistem Komputer Kecil Internet (iSCSI)* (IETF, 2004).
6. **Halaman Manual Linux**: `mdadm(8)`, `lvm(8)`, `lvcreate(8)`, `mkfs.ext4(8)`, `mkfs.xfs(8)`, `exports(5)`, `exportfs(8)`, `smb.conf(5)`, `testparm(1)`, `iscsiadm(8)`, `multipath(8)`, `fio(1)`, `iostat(1)`.
7. **Dokumentasi Kernel Linux**: `Documentation/admin-guide/md.rst`, `Documentation/filesystems/ext4/`, `Documentation/filesystems/xfs/`.
8. **Dokumentasi OpenZFS**: `https://openzfs.github.io/openzfs-docs/`
9. **Dokumentasi Resmi Samba**: `https://www.samba.org/samba/docs/`
10. Patterson, DA, Gibson, G., & Katz, RH (1988). *Kasus untuk Redundant Arrays of Inexpensive Disk (RAID)*. SIGMOD ACM.
