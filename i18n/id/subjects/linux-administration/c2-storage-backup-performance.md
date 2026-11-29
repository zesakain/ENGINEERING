---
i18n:
  source: subjects/linux-administration/c2-storage-backup-performance.md
  source_hash: 459d349363c4
  status: translated
---

# C2: Rekayasa Penyimpanan, Pencadangan, Pemulihan Sistem, dan Kinerja

> **Kode Modul:** `SEA-C2`
> **Domain:** Administrasi Sistem Linux
> **Status:** Selesai
> **Prasyarat:** Dasar-Dasar Kernel Linux & VFS, Penyediaan Sistem (SEA-C1)

---

## 1. Pendahuluan dan Definisi Masalah

### 1.1 Masalahnya
Penyimpanan data persisten adalah subsistem yang paling sensitif terhadap kegagalan di semua host Linux produksi. Perangkat blok mentah (`/dev/nvme0n1`, `/dev/sda`, `/dev/vda`) menghadirkan array datar blok logis 512-byte atau 4096-byte tanpa struktur bawaan, redundansi, kemampuan pengubahan ukuran online, atau konsistensi kerusakan. Selain itu, perangkat keras mengalami penurunan secara diam-diam (bit rot, bad sector, thermal throttling, kesalahan memori ECC), dan sistem pasti mengalami kernel yang tidak dapat di-boot, sistem file rusak, atau kehabisan sumber daya.

**Penyimpanan, pencadangan, pemulihan, dan rekayasa kinerja** memecahkan lima masalah mendasar:
1. **Blokir Abstraksi & Partisi:** Membagi disk mentah menjadi wilayah yang selaras dan dapat ditemukan (MBR/GPT).
2. **Virtualisasi & Redundansi Volume:** Mengumpulkan disk, mengubah ukuran volume secara online, mengambil snapshot, dan mengatasi kegagalan drive (LVM2 dan `mdadm` RAID).
3. **Sistem File yang Konsisten Crash:** Mengatur blok ke dalam direktori, file, dan metadata dengan penjurnalan atau Copy-on-Write (`ext4`, `XFS`, `btrfs`).
4. **Daya Tahan Data & Pemulihan Bencana:** Melindungi dari penghapusan, ransomware, dan kehilangan situs (cadangan 3-2-1-1-0, `rescue.target`, `chroot`, perbaikan GRUB2).
5. **Observabilitas & Isolasi Kemacetan:** Mengukur saturasi CPU, memori, dan I/O sebelum dan selama insiden (`vmstat`, `iostat`, `sar`, `smartctl`).

---

## 2. Sejarah dan Terminologi

### 2.1 Evolusi
- **Partisi (MBR → GPT):** IBM PC Master Boot Record (1983) menggunakan jumlah sektor LBA 32-bit, membatasi disk pada **2 TiB** (dengan sektor 512B) dan hanya mengizinkan **4 partisi primer**. UEFI memperkenalkan **GPT** (GUID Partition Table), menggunakan LBA 64-bit (hingga 8 ZiB), 128 partisi secara default, dan header cadangan yang dilindungi CRC32.
- **Sistem file (`ext2` → `ext4`, `XFS`, `btrfs`):** `ext3` (2001) menambahkan penjurnalan ke `ext2`; `ext4` (2008) menambahkan luasan dan pengalamatan blok 48-bit. **XFS** (porting dari SGI IRIX pada tahun 2001) menjadi default RHEL untuk I/O paralel besar-besaran dan skalabilitas grup alokasi. **btrfs** (2009) memperkenalkan Copy-on-Write (CoW), subvolume, dan checksum data/metadata ujung ke ujung.
- **Manajemen Volume:** Linux **LVM2** (menggunakan kerangka kernel `device-mapper`) memisahkan sistem file logis dari batas disk fisik.

### 2.2 Mekanisme Inti Penyimpanan dan Ketahanan

Daripada melafalkan glosarium akronim, periksalah bagaimana subsistem penyimpanan Linux modern menerjemahkan media magnetik atau flash fisik menjadi abstraksi blok dan sistem file yang tangguh:
- **Geometri Sektor dan Pengalamatan (`LBA`, `4Kn`, `512e`)**: Pengontrol penyimpanan mengalamatkan media sebagai urutan linier dari Logical Block Addresses (`LBA`) yang dimulai dari sektor 0. Hard drive modern dan SSD NVMe menggunakan sektor fisik asli 4096-bita (`4Kn`), terkadang mengekspos emulasi 512-bita (`512e`) untuk mendukung sistem BIOS lawas. Ketidakselarasan batas partisi pada media fisik 4K menimbulkan penalti read-modify-write yang parah.
- **Continuous Extents vs. Daftar Blok Terfragmentasi**: Sistem file modern (`ext4`, `XFS`) meninggalkan penunjuk blok tidak langsung individual dan beralih ke **extents**—rentang blok fisik yang berkesinambungan yang dipetakan oleh satu deskriptor (`start_block`, `length`), secara dramatis mengurangi overhead metadata selama I/O sekuensial.
- **Inodes dan Integritas Metadata**: Inodes mencatat jenis file, izin, UID/GID pemilik, ukuran, dan penunjuk extent. Karena inode tidak berisi nama file, mengganti nama file hanya memperbarui entri direktori tanpa menyentuh blok data file.
- **Persistensi Atomik: Penjurnalan vs. Copy-on-Write (`CoW`)**: Sistem file berbasis jurnal (`ext4`, `XFS`) menulis perubahan metadata ke log melingkar (`jbd2`) sebelum memperbarui struktur langsung, mencegah kerusakan saat crash. Sistem file tingkat lanjut (`btrfs`, `ZFS`) menggunakan Copy-on-Write (`CoW`), menulis data yang dimodifikasi ke blok yang baru dialokasikan dan memperbarui penunjuk tingkat atas secara atomik, menghilangkan penimpaan langsung di tempat (in-place overwrites).
- **Abstraksi Device-Mapper (`LVM2`)**: Kerangka kerja `device-mapper` milik kernel menggabungkan Physical Volumes (`PV`) ke dalam Volume Groups (`VG`) yang fleksibel, memotongnya menjadi Logical Volumes (`LV`) berdasarkan unit alokasi seragam yang disebut Physical Extents (`PE`, biasanya 4 MiB).
- **Jendela Kerusakan Paritas (RAID Write-Hole)**: Dalam RAID 5/6 perangkat lunak, gangguan daya yang tidak tercatat dalam jurnal antara penulisan baris data dan pembaruan baris paritas menghasilkan inkonsistensi paritas terselubung.
- **Tujuan Pemulihan Bencana (`RPO` & `RTO`)**: Desain sistem bergantung pada Recovery Point Objective (**RPO**—kehilangan data maksimum yang dapat diterima yang diukur dalam waktu) dan Recovery Time Objective (**RTO**—durasi maksimum yang diizinkan untuk memulihkan layanan operasional penuh).
- **Pressure Stall Information (`PSI`)**: Linux modern menyediakan metrik stall kernel terperinci di `/proc/pressure/` (`cpu`, `memory`, `io`), mengukur persentase waktu nyata yang tepat di mana tugas-tugas terhambat karena kekurangan I/O atau RAM.

---

## 3. Dasar-dasar

### 3,1 MBR vs. Tata Letak GPT

```
MBR Layout (Legacy BIOS):
[ LBA 0: 446B Bootloader | 64B Partition Table (4 entries) | 0x55AA ]

GPT Layout (UEFI & Modern Linux):
[ LBA 0: Protective MBR (type 0xEE) ]
[ LBA 1: Primary GPT Header (CRC32, MyLBA, AlternateLBA) ]
[ LBA 2..33: Partition Entry Array (128 entries x 128B = 16 KiB) ]
[ ... Usable Disk Space (1 MiB aligned) ... ]
[ LBA -33..-2: Backup Partition Entry Array ]
[ LBA -1: Backup GPT Header ]
```

- **Penyelarasan Partisi:** Partisi harus dimulai pada batas **1 MiB** (sektor `2048` 512B) agar selaras dengan 4 sektor fisik KiB, blok penghapus SSD, dan batas garis RAID.

### 3.2 Pengorbanan Arsitektur & Rekayasa Sistem File (`ext4` vs. `XFS` vs. `btrfs`)

| Fitur | `ext4` | `XFS` | `btrfs` |
| :--- | :--- | :--- | :--- |
| **Bawaan Aktif** | Debian, Ubuntu | RHEL 7/8/9, Rocky, Alma | Fedora Desktop, SUSE |
| **Arsitektur** | Grup blok + jurnal `jbd2` | Grup Alokasi (AG) + B+pohon | B-tree + Copy-on-Write (KK) |
| **Pertumbuhan Online** | Ya (`resize2fs`) | Ya (`xfs_growfs`) | Ya (`btrfs filesystem resize`) |
| **Penyusutan Offline** | Ya (`resize2fs` setelah `e2fsck`) | **Tidak (tidak bisa menyusut)** | Ya (penyusutan online didukung) |
| **Checksum** | Hanya metadata (opsional) | Metadata CRC32c (v5 bawaan) | **Data + Metadata** (CRC32c/xxhash) |
| **Foto** | Melalui LVM2 | Melalui LVM2 (atau salinan `reflink`) | Cuplikan subvolume asli |

#### Pengorbanan Teknik: `ext4` vs. `XFS`
- **Pilih `ext4` ketika:** Anda memerlukan **kemampuan menyusut** (misalnya, mengecilkan disk root VM atau menyeimbangkan kembali LV), kinerja yang dapat diprediksi pada **beban kerja berat metadata file kecil** (seperti Maildir, objek `git`, atau `node_modules`), atau penyelarasan dengan default Debian/Ubuntu.
- **Pilih `XFS` ketika:** Anda menjalankan **I/O paralel konkurensi tinggi** pada file besar (tablespace PostgreSQL, log Kafka, penyimpanan video/objek, array NVMe multi-TB). XFS mempartisi volume menjadi **Allocation Groups (AGs)** independen dengan pohon B+inode/ruang kosong terpisah, menghilangkan pertentangan kunci global di seluruh inti CPU. Dukungan `reflink`-nya juga memungkinkan klon gambar VM tanpa penyalinan instan.
- **Peringatan Tidak Dapat Dibalikkan:** Karena XFS **tidak dapat diperkecil**, selalu kurangi alokasi Volume Logis XFS pada awalnya dan kembangkan secara online dengan `lvextend -r` saat permintaan terwujud.

#### Pengorbanan Rekayasa: LVM2 vs. ZFS vs. Partisi Mentah

| Dimensi | Partisi Mentah (`/dev/nvme0n1p1`) | LVM2 (`pv`/`vg`/`lv` + `ext4`/`XFS`) | ZFS (kumpulan data `zpool` + `zfs`) |
| :--- | :--- | :--- | :--- |
| **Ubah Ukuran & Rentang Online** | Tidak ada (terikat pada sektor yang berdekatan pada satu disk). | Pertumbuhan online penuh di banyak disk, migrasi langsung `pvmove`. | Perluasan kumpulan online penuh; kumpulan data berbagi ruang kumpulan secara dinamis. |
| **Integritas Data (Bit Rot)** | Bergantung pada FS/perangkat keras yang mendasarinya. | Mengandalkan FS yang mendasarinya (`ext4`/`XFS` tidak melakukan checksum data). | **checksum data + metadata** menyeluruh dengan penyembuhan mandiri otomatis di mirror/RAIDZ. |
| **Memori & Jejak Kernel** | Nol overhead; kernel arus utama asli. | Biaya overhead minimal; jalur utama `device-mapper` di setiap kernel Linux. | Nafsu makan RAM yang tinggi (cache ARC); modul CDDL di luar pohon (memerlukan pembaruan DKMS/kmod pada peningkatan kernel). |
| **Paling Cocok** | Disk cloud ephemeral tujuan tunggal atau `/boot/efi`. | Server Linux perusahaan memerlukan ukuran volume yang fleksibel pada kernel jalur utama. | Peralatan NAS/cadangan khusus dan server penyimpanan tempat perlindungan bit-rot dan snapshot Kontrak Karya instan membenarkan manajemen RAM dan DKMS. |

### 3.3 Tingkat RAID Perangkat Lunak (`mdadm`) & Pengorbanan Rekayasa

| Tingkat | Disk Min | Toleransi Kesalahan | Kapasitas yang Dapat Digunakan | Baca / Tulis Profil |
| :--- | :--- | :--- | :--- | :--- |
| **SERANGAN 0** | 2 | 0 disk (kegagalan apa pun = kerugian total) | $N \times S$ | Throughput tertinggi, tanpa redundansi |
| **SERANGAN 1** | 2 | $N - 1$ disk | $1 \times S$ | Bacaan cepat, kecepatan tulis $1\times$ |
| **SERANGAN 5** | 3 | 1 cakram | $(N - 1) \times S$ | Membaca cepat, menulis kecil lambat (paritas RMW) |
| **SERANGAN 6** | 4 | 2 disk | $(N - 2) \times S$ | Bacaan tinggi, penalti tulis paritas ganda |
| **SERANGAN 10** | 4 | 1 per pasang cermin | $(N / 2) \times S$ | I/O acak cepat, pembangunan kembali cepat |

#### Pengorbanan Rekayasa: RAID 10 vs. RAID 5/6
- **Amplifikasi Tulis (Penalti Baca-Modifikasi-Tulis):** Pada RAID 5, penulisan 4 KiB acak kecil memerlukan **4 operasi I/O** (baca data lama, baca paritas lama, hitung paritas baru, tulis data baru + paritas baru). RAID 6 memerlukan **6 operasi I/O**. RAID 10 hanya memerlukan **2 penulisan** (satu untuk setiap kaki mirror), sehingga membuat RAID 10 jauh lebih cepat untuk database dan beban kerja penulisan acak.
- **Rebuild Risk & UREs:** Membangun kembali drive 16 TB yang gagal di RAID 5 memaksa pembacaan berurutan dari setiap sektor yang tersisa di semua disk yang masih ada—membutuhkan waktu 12–24+ jam sementara array tidak memiliki redundansi. Satu Kesalahan Baca yang Tidak Dapat Dipulihkan (URE) selama pembangunan kembali RAID 5 menyebabkan hilangnya data; RAID 10 dibangun kembali dengan hanya menyalin kaki cermin yang masih ada dengan kecepatan berurutan penuh.
- **Kerentanan Lubang Tulis:** Saat kehilangan daya di bagian tengah, data dan paritas RAID 5/6 dapat menjadi tidak sinkron tanpa cache yang didukung baterai atau bitmap/jurnal tujuan penulisan `mdadm`.
- **Rule of Thumb:** Gunakan **RAID 10** untuk database produksi, virtualisasi, dan beban kerja transaksional; gunakan **RAID 6** hanya untuk tingkat arsip/cadangan berkapasitas tinggi dan sebagian besar bersifat berurutan dengan efisiensi kapasitas melebihi IOPS penulisan acak. Hindari RAID 5 pada HDD rotasi multi-TB.

### 3.4 Strategi Cadangan: Aturan 3-2-1-1-0
- **3** salinan data (1 data utama + 2 cadangan).
- **2** jenis media penyimpanan yang berbeda (misalnya, NVMe/NAS lokal + penyimpanan objek/tape).
- **1** salinan di luar lokasi (terpisah secara geografis).
- **1** salin **tidak dapat diubah / celah udara** (WORM S3 Object Lock atau media offline untuk bertahan dari ransomware).
- **0** kesalahan diverifikasi melalui **pengujian pemulihan berkala** otomatis.

---

## 4. Arsitektur

### 4.1 Tumpukan Penyimpanan Linux
Aplikasi berinteraksi dengan **VFS (Virtual File System)**, yang dikirim ke driver sistem file, yang mengirimkan struct `bio` melalui **Block Layer** (`blk-mq`) dan **Device Mapper** (`dm-mod`) ke driver perangkat keras:

```mermaid
flowchart TD
    App["User Space (read/write/fsync)"] --> VFS["Virtual File System (VFS) + Page Cache"]
    VFS --> FS["Filesystem (ext4 / XFS / btrfs)"]
    FS --> DM["Device Mapper (LVM2: dm-linear / dm-thin / dm-crypt)"]
    DM --> MD["Software RAID (mdadm: md0)"]
    MD --> Blk["Block Layer (blk-mq I/O Scheduler: none / mq-deadline / bfq)"]
    Blk --> Drv["Hardware Driver (nvme / ahci / virtio_blk)"]
```


### 4.2 Target Boot & Pemulihan Systemd

```mermaid
flowchart LR
    Initrd["initramfs (dracut / initramfs-tools)"] --> SysInit["sysinit.target<br/>(udev, mdadm, lvm2, cryptsetup)"]
    SysInit --> LocalFS["local-fs.target<br/>(/etc/fstab mounts)"]
    LocalFS --> Basic["basic.target"]
    Basic --> Multi["multi-user.target (Normal)"]
    SysInit -.->|"systemd.unit=emergency.target"| Emerg["emergency.target<br/>(Root shell, RO /, no mounts)"]
    LocalFS -.->|"systemd.unit=rescue.target"| Rescue["rescue.target<br/>(Root shell, /etc/fstab mounted)"]
```


---

## 5. Mekanisme Internal

### 5.1 LVM2 & Internal Penyediaan Tipis
- **Volume Fisik (`pvcreate`):** Menulis label LVM 512 byte di sektor 1 dan Area Metadata (MDA) yang menyimpan UUID VG/LV dan peta jangkauan.
- **Volume Logis:** Target `dm-linear` atau `dm-striped` memetakan Luas Logis (LE) yang berdekatan ke Luas Fisik (PE) yang berpotensi tidak bersebelahan di beberapa PV.
- **Snapshot Tebal vs. Penyediaan Tipis:**
  - *Snapshot LVM Klasik:* Mengalokasikan tabel pengecualian Kontrak Karya berukuran tetap. Setiap penulisan ke asal menyalin potongan lama ke snapshot—jika snapshot terisi hingga 100%, snapshot **menjadi tidak valid dan hilang**.
  - *Thin Pool (`dm-thin`):* Mengalokasikan blok sesuai permintaan dari `thinpool` (metadata `tmeta` + data `tdata`). Mendukung penyediaan berlebihan dan snapshot yang hemat ruang, tetapi memerlukan pemantauan `Data%` dan `Meta%`—`tmeta` yang melelahkan akan membekukan seluruh kumpulan.

### 5.2 Tekanan Swap & Memori
- Ketika memori anonim (`RSS`) melebihi RAM, `kswapd` (atau pengambilan langsung) kernel mengeluarkan halaman yang paling jarang digunakan untuk ditukar.
- **Peringatan Tukar File:** `fallocate` membuat luasan tidak tertulis yang mungkin memiliki lubang; `swapon` di XFS/ext4/btrfs memerlukan blok alokasi yang berdekatan. Selalu buat file swap dengan `dd if=/dev/zero ... bs=1M` (atau di btrfs, atur `chattr +C` *sebelum* menulis dan pastikan tidak ada Kontrak Karya/kompresi).
- **`vm.swappiness` (0–200, default 60):** Mengontrol preferensi kernel untuk mendapatkan kembali cache halaman vs. menukar halaman anonim (bukan persentase yang ketat).

### 5.3 Cache Halaman Linux & Akuntansi `free`
`MemFree` di `/proc/meminfo` sering kali mendekati nol pada server Linux yang sehat karena RAM yang tidak terpakai digunakan secara agresif untuk **Page Cache** (`Buffers` + `Cached`). **`MemAvailable`** memperkirakan berapa banyak memori yang tersedia untuk memulai aplikasi baru tanpa bertukar, termasuk cache halaman yang dapat diklaim ulang dan objek pelat `SReclaimable`.

---

## 6. Ketergantungan

| Subsistem | Paket | Modul/Fasilitas Kernel | Izin / Jalur |
| :--- | :--- | :--- | :--- |
| **Mempartisi** | `parted`, `gdisk` (`sgdisk`), `util-linux` (`fdisk`) | `BLKRRPART` ioctl, `udev` | Root (`CAP_SYS_ADMIN`) pada `/dev/sd*` atau `/dev/nvme*` |
| **Sistem file** | `e2fsprogs`, `xfsprogs`, `btrfs-progs` | Modul kernel `ext4`, `xfs`, `btrfs` | Akar; `fsck` memerlukan unmount (atau RO) FS |
| **LVM2** | `lvm2` | `dm_mod`, `dm_thin_pool`, `dm_snapshot` | Akar; metadata di `/etc/lvm/backup/` |
| **RAID Perangkat Lunak** | `mdadm` | `md_mod`, `raid1`, `raid456`, `raid10` | Akar; `/proc/mdstat` |
| **Cadangan** | `rsync`, `borgbackup`, `restic`, `tar` | `CAP_DAC_READ_SEARCH` (atau akar) | Keterjangkauan SSH/S3/NFS untuk di luar lokasi |
| **Pemantauan** | `smartmontools`, `lm-sensors`, `sysstat` | `SG_IO` ioctl, sistem `hwmon`, `/proc/stat` | Root untuk akses perangkat mentah `smartctl` |

---

## 7. Antarmuka Baris Perintah

### 7.1 Referensi Cepat 13 Dimensi

#### `parted` & `sgdisk` (Partisi)
- **`parted`** (`/usr/sbin/parted`, pkg `parted`):
  - **Sintaks:** `parted [OPTIONS] [DEVICE [COMMAND [ARGUMENTS]]]` (gunakan `-s` / `--script` untuk otomatisasi non-interaktif, `-a optimal` untuk penyelarasan).
  - **Contoh:** `parted -s -a optimal /dev/sdb mklabel gpt mkpart primary ext4 1MiB 100%`
  - **Efek samping:** Segera menulis tabel GPT/MBR ke disk dan memberi tahu kernel melalui `BLKPG` ioctl (tidak seperti `fdisk`, yang melakukan buffering hingga `w`).
  - **Status keluar:** `0` sukses; Kegagalan `1`.
- **`sgdisk`** (`/usr/sbin/sgdisk`, pkg `gdisk` di Debian / `gdisk` di RHEL):
  - **Sintaks:** `sgdisk [OPTIONS] DEVICE` (`-p` print, `-Z` zap GPT+MBR, `-n 1:0:+10G` partisi baru, `-t 1:8e00` menyetel tipe Linux LVM, `-R /dev/sdc /dev/sdb` mereplikasi GPT dari `sdb` ke `sdc`, `-G` mengacak GUID setelah kloning).
  - **Tujuan:** Manipulasi GPT non-interaktif dan pencadangan/pemulihan header yang dapat ditulis dalam skrip (`-b gpt.bak`).

#### `mkfs.ext4`, `tune2fs`, `xfs_repair`
- **`mkfs.ext4`** (`/sbin/mkfs.ext4`, pkg `e2fsprogs`):
  - **Sintaks:** `mkfs.ext4 [-L label] [-m reserved-pct] [-b block-size] [-E stride=...,stripe-width=...] DEVICE`
  - **Opsi:** `-m 1` menurunkan blok cadangan root dari default 5% menjadi 1% pada disk data besar; `-F` memaksa pembuatan di seluruh disk atau penggantian pemeriksaan terpasang.
- **`tune2fs`** (`/sbin/tune2fs`, pkg `e2fsprogs`):
  - **Sintaks:** `tune2fs -l DEVICE` (periksa superblock, UUID, jumlah pemasangan, fitur); `tune2fs -m 0 DEVICE` (dapatkan kembali ruang yang dipesan secara online); `tune2fs -L data DEVICE` (setel label).
- **`xfs_repair`** (`/sbin/xfs_repair`, pkg `xfsprogs`):
  - **Sintaks:** `xfs_repair [-n] [-L] DEVICE` (hanya pemeriksaan uji coba `-n`; `-L` **pilihan terakhir** nol log jika log rusak dan pemasangan gagal).
  - **Izin & Batasan:** Target **harus dilepas**. Jangan pernah menjalankan `-L` tanpa terlebih dahulu mencoba `mount` + `umount` untuk memutar ulang jurnal yang bersih, karena `-L` membuang transaksi metadata yang belum diputar.

#### `lvm` (`pvcreate`, `vgcreate`, `lvcreate`, `lvextend`)
1. **Identitas biner:** `/usr/sbin/lvm` (disimbolkan sebagai `pvcreate`, `vgcreate`, `lvcreate`, `lvextend`, `pvs`, `vgs`, `lvs`; pkg `lvm2`).
2. **Tujuan:** Mengelola Volume Fisik LVM2, Grup Volume, dan Volume Logis.
3. **Tata bahasa sintaksis:** `lvcreate -L <size> -n <lv_name> <vg_name>` (atau `-l 100%FREE`, `-T` untuk kumpulan tipis, `-V` untuk volume tipis, `-s` untuk cuplikan).
4. **Opsi & pengubah:** `lvextend -r -L +10G /dev/vg_data/lv_app` (`-r` / `--resizefs` secara otomatis memanggil `fsadm` untuk mengembangkan `ext4` atau `XFS` secara online!).
5. **Input/Output:** Membaca `/etc/lvm/lvm.conf` dan memblokir label perangkat; `pvs`/`vgs`/`lvs` mendukung `--reportformat json` dan `-o +seg_pe_ranges`.
6. **Efek samping:** Pembaruan `/etc/lvm/backup/`, tabel kernel pemetaan perangkat (`/dev/mapper/*`), dan symlink `udev`.
7. **Status keluar:** `0` sukses; Kesalahan perintah/penguncian `5` atau luasan bebas yang tidak mencukupi.
8. **Verifikasi:** `lvs -a -o +devices,segtype,data_percent,metadata_percent`.

#### `mdadm` (RAID Perangkat Lunak)
1. **Identitas biner:** `/sbin/mdadm` (pkg `mdadm`).
2. **Tujuan:** Membuat, merakit, memantau, dan memperbaiki array MD RAID kernel Linux.
3. **Tata bahasa sintaksis:** `mdadm [MODE] <raid-device> [OPTIONS] <component-devices>` (mode: `--create`, `--assemble`, `--manage`, `--detail`, `--examine`).
4. **Pilihan:** `--level=1 --raid-devices=2 --metadata=1.2`, `--add`, `--fail`, `--remove`, `--scan`.
5. **Output:** `--detail` menunjukkan status array (`clean`, `active`, `degraded`, `recovering`); `/proc/mdstat` menunjukkan persentase dan kecepatan pembangunan kembali secara langsung.
6. **Status keluar:** `0` sukses; `1` terdegradasi atau peringatan (`--detail --test`); Kegagalan `2`.
7. **Verifikasi:** `cat /proc/mdstat`, `mdadm --detail /dev/md0`.

#### `rsync` & `borg` / `restic`
- **`rsync`** (`/usr/bin/rsync`, pkg `rsync`):
  - **Sintaks:** `rsync [OPTIONS] SRC... [USER@]HOST:DEST`
  - **Tanda utama:** `-a` (arsip `-rlptgoD`), `-H` (pertahankan tautan keras), `-A` (ACL), `-X` (atribut yang diperluas), `--delete` (penghapusan cermin), `--dry-run` (`-n`), `--link-dest=<prev_dir>` (snapshot hardlink yang dihapus duplikatnya).
  - **Aturan garis miring yang penting:** `rsync -a /src/ /dest/` menyalin *isi* `/src`; `rsync -a /src /dest/` membuat `/dest/src/`.
  - **Status keluar:** `0` sukses; `23` transfer sebagian karena kesalahan (misalnya izin ditolak); `24` file sumber hilang.
- **`restic` / `borg`** (`/usr/bin/restic`, `/usr/bin/borg`):
  - Deduplikasi chunking yang ditentukan konten (CDC) + enkripsi yang diautentikasi (AES-256-GCM / ChaCha20-Poly1305).
  - `restic snapshots`, `restic restore latest --target /restore`, `restic check --read-data` (memverifikasi integritas kriptografi dari paket yang disimpan).

#### `smartctl`, `vmstat`, `iostat`
- **`smartctl`** (`/usr/sbin/smartctl`, pkg `smartmontools`):
  - `smartctl -H /dev/sda` (kesehatan SMART secara keseluruhan), `smartctl -a /dev/nvme0` (suhu NVMe, `Percentage Used`, `Media and Data Integrity Errors`), `smartctl -t long /dev/sda` (uji permukaan latar belakang non-destruktif).
  - **Status Keluar Bitmask:** `smartctl` menggunakan kode keluar 8-bit! Bit 0 (1): kesalahan cmdline; Bit 1 (2): pembukaan perangkat gagal; Bit 2 (4): kesalahan checksum SMART; Bit 3 (8): **DISK GAGAL**; Bit 4 (16): atribut pra-gagal di bawah ambang batas; Bit 6 (64): log kesalahan berisi kesalahan.
- **`vmstat`** (`/usr/bin/vmstat`, pkg `procps` / `procps-ng`):
  - `vmstat 1 5` (interval 1 detik, 5 sampel; **selalu buang baris pertama**, yang merupakan rata-rata sejak boot!).
  - Kolom: `r` (proses yang dapat dijalankan—jika > inti CPU, pertikaian CPU), `b` (tidur tanpa gangguan `D`—biasanya I/O menunggu), `si`/`so` (swap-in/swap-out KB/s—sustained non-zero = memori meronta-ronta), `wa` (% CPU menunggu I/O).
- **`iostat`** (`/usr/bin/iostat`, pkg `sysstat`):
  - `iostat -xz 1` (statistik diperpanjang, hilangkan perangkat idle, interval 1 detik).
  - Metrik utama: `await` (rata-rata ms per I/O termasuk waktu antrean), `r_await`/`w_await`, `aqu-sz` (kedalaman antrean rata-rata), `%util` (waktu sibuk perangkat—catatan: pada NVMe/RAID dengan antrean paralel, `%util` mendekati 100% tidak *tidak* berarti saturasi; periksa `await`!).

---

### 7.2 Pedagogi Komando Utama (10 Bagian Penyelaman Mendalam)

#### 7.2.1 `parted` dan `sgdisk`
- **SEBUAH. Masalah & Motivasi:** Alat partisi interaktif (`fdisk`, `cfdisk`) memerlukan penekanan tombol manusia dan tidak dapat tertanam dengan aman di skrip penyediaan Kickstart, Ansible, atau cloud. Selain itu, partisi yang tidak selaras (dimulai dari sektor 63, bukan sektor 2048) menyebabkan amplifikasi baca-modifikasi-tulis pada sektor fisik 4K dan blok penghapusan SSD. `parted` dan `sgdisk` menyediakan partisi GPT yang deterministik, dapat dituliskan, dan selaras dengan 1 MiB.
- **B. Identitas Perintah:**
  - `/usr/sbin/parted` (paket `parted`; mendukung MBR dan GPT).
  - `/usr/sbin/sgdisk` (paket `gdisk`; khusus GPT, mitra non-interaktif untuk `gdisk`).
- **C. Tata Bahasa Sintaks:**
  ```teks
  parted [-s] [-a optimal|minimal|none] PERANGKAT [SUBCOMMAND [ARGS...]]
  sgdisk [-Z] [-n partnum:mulai:akhir] [-t partnum:kode ketik] [-c partnum:nama] PERANGKAT
  ```
- **D. Penjelasan Token demi Token:**
  ``` pesta
  parted -s -a optimal /dev/sdb mklabel gpt mkpart primer 1MiB 100% setel 1 lvm aktif
  ```
  - `parted`: Memanggil GNU Parted.
  - `-s`: mode skrip; menyembunyikan semua permintaan konfirmasi interaktif (gagal daripada bertanya).
  - `-a optimal`: Menginstruksikan `parted` untuk menyelaraskan awal/akhir partisi dengan topologi I/O perangkat keras (1 MiB / batas sektor 2048 atau lebar garis RAID).
  - `/dev/sdb`: Menargetkan perangkat blok mentah.
  - `mklabel gpt`: Menulis header MBR Pelindung + GPT Primer/Cadangan baru (menghancurkan tabel partisi sebelumnya).
  - `mkpart primary 1MiB 100%`: Membuat partisi 1 mulai dari 1 MiB dan mencakup 100% ruang disk yang dapat digunakan (meninggalkan 33 sektor terakhir untuk Cadangan GPT).
  - `set 1 lvm on`: Menyetel GUID tipe partisi GPT ke Linux LVM (`E6D6D379-F507-44C2-A23C-238F2A3DF928`, setara dengan `sgdisk -t 1:8e00`).
- **E. Analisis Keputusan Teknik:**
  - *Kapan `sgdisk` vs `parted`?* `sgdisk` lebih unggul untuk **mengkloning/mencadangkan tata letak GPT** (`sgdisk -R /dev/sdc /dev/sdb && sgdisk -G /dev/sdc` menyalin tabel partisi yang tepat dari disk RAID yang sehat ke disk pengganti dan mengacak GUID) dan untuk kode tipe ringkas (`8e00` LVM, RAID Linux `fd00`, Sistem EFI `ef00`). `parted` lebih banyak dipasang sebelumnya dalam gambar dasar minimal.
- **F. Semantik Input/Output:**
  - `parted -m /dev/sdb print` memancarkan keluaran yang dapat diurai mesin yang dibatasi titik koma.
  - Kedua alat mengeluarkan ioctls `BLKPG` / `BLKRRPART` untuk memberi tahu kernel; jika partisi pada disk sedang dipasang, kernel menolak untuk membaca ulang tabel (`partprobe /dev/sdb` atau reboot diperlukan).
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi:**
  ```teks
  # sgdisk -Z /dev/sdb && sgdisk -n 1:0:0 -t 1:fd00 -c 1:raid_member /dev/sdb
  Membuat entri GPT baru di memori.
  Struktur data GPT hancur! Anda sekarang dapat mempartisi disk menggunakan fdisk atau
  utilitas lainnya.
  Operasi telah selesai dengan sukses.
  # sgdisk -p /dev/sdb
  Nomor Awal (sektor) Akhir (sektor) Nama Kode Ukuran
     1 2048 41943006 20,0 GiB FD00 raid_member
  ```
  Perhatikan `Start (sector) = 2048` ($2048 \times 512\text{ B} = 1\text{ MiB}$ perataan).
- **H. Variasi & Contoh Kontra:**
  - *Contoh tandingan:* Melewati `parted /dev/sdb mkpart primary 0% 100%` tanpa `-a optimal` pada versi lama atau topologi ganjil dapat menggagalkan pemeriksaan penyelarasan; `1MiB 100%` eksplisit dan aman.
  - *Contoh tandingan:* Mengkloning disk GPT dengan `dd` atau `sgdisk -R` **tanpa** `sgdisk -G` meninggalkan duplikat GUID Disk dan `PARTUUID`, sehingga menyebabkan tabrakan `udev` `/dev/disk/by-partuuid/`!
- **SAYA. Verifikasi & Pemecahan Masalah:** Jalankan `parted /dev/sdb align-check optimal 1` (`1 aligned`), `lsblk -o NAME,PTTYPE,PARTTYPE,PARTUUID /dev/sdb`, dan `partprobe -s /dev/sdb`.
- **J. Penemuan & Transfer:** `man 8 parted`, `man 8 sgdisk`, `sgdisk --list-types`.

#### 7.2.2 `lvcreate` (dan `lvextend`)
- **SEBUAH. Masalah & Motivasi:** Memperbaiki partisi disk memaksa administrator untuk menebak ukuran direktori yang tepat (`/` vs `/var` vs `/srv`) pada Hari 0; memperluas partisi penuh nantinya memerlukan waktu henti dan sektor bebas yang berdekatan. LVM2 memvirtualisasikan disk fisik ke dalam kumpulan (Grup Volume) tempat Volume Logis dapat diukir, diberi garis, diambil gambarnya, dan dikembangkan secara online.
- **B. Identitas Perintah:** `/usr/sbin/lvcreate` (symlink ke `/usr/sbin/lvm`, paket `lvm2`).
- **C. Tata Bahasa Sintaks:**
  ```teks
  lvcreate {-Ukuran L | -l Luas[%VG|%FREE]} -n LV_Name VG_Name [PV...]
  ```
- **D. Penjelasan Token demi Token:**
  ``` pesta
  lvbuat -L 20G -n lv_pgdata vg_data
  ```
  - `lvcreate`: Memanggil perintah pembuatan Volume Logis LVM2.
  - `-L 20G`: Mengalokasikan ukuran persis 20 GiB (dibulatkan ke kelipatan Luas Fisik terdekat, defaultnya adalah 4 MiB). Huruf kecil `-l` menentukan jumlah atau persentase cakupan (misalnya, `-l 50%FREE`).
  - `-n lv_pgdata`: Memberi nama Volume Logis, membuat `/dev/vg_data/lv_pgdata` dan `/dev/mapper/vg_data-lv_pgdata`.
  - `vg_data`: Grup Volume Target dari mana Luas Fisik dialokasikan.
- **E. Analisis Keputusan Teknik:**
  - *Mengapa menyisakan 10–20% ruang kosong yang tidak terisi di VG?* Luas yang tidak terisi di `vg_data` bertindak sebagai cadangan untuk **QQINL375ZZZ online** saat aplikasi melonjak, atau untuk **snapshot LVM** sementara selama peningkatan. Mengalokasikan `-l 100%FREE` pada Hari 0 menghilangkan margin keamanan tersebut (terutama berbahaya dengan XFS yang tidak dapat menyusut).
  - *Mengapa `lvextend -r -L +10G` dan bukan `lvextend` + `xfs_growfs`?* `-r` (`--resizefs`) memanggil `fsadm` secara atom, menghilangkan kesalahan operator klasik dalam memperluas perangkat blok sambil lupa mengembangkan sistem file.
- **F. Semantik Input/Output:**
  - Mengakuisisi kunci metadata LVM, memperbarui metadata VG pada PV, membuat tabel pemetaan perangkat melalui `libdevmapper`, mengarsipkan cadangan ke `/etc/lvm/backup/vg_data`.
  - Kode keluar: `0` berhasil, kesalahan perintah/penguncian `5` atau luasan bebas yang tidak mencukupi.
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi:**
  ```teks
  # lvcreate -L 20G -n lv_pgdata vg_data
    Volume logis "lv_pgdata" dibuat.
  # lvs -o lv_name,vg_name,lv_size,lv_attr,perangkat vg_data
    Perangkat Attr LV VG LSize
    lv_pgdata vg_data 20.00g -wi-a----- /dev/md0(0)
  ```
- **H. Variasi & Contoh Kontra:**
  - *Thin Pool + Thin LV:* `lvcreate -L 50G -T vg_data/thinpool` lalu `lvcreate -V 100G -T vg_data/thinpool -n lv_thin` (overprovision 100G virtual pada 50G fisik).
  - *Contoh tandingan:* `lvextend -L 10G /dev/vg_data/lv_pgdata` **tanpa tanda `+`** menetapkan ukuran *mutlak* menjadi 10G alih-alih menambahkan 10G—yang gagal pada XFS atau berisiko terpotongnya `ext4`! Selalu verifikasi `+10G` vs `10G`.
- **SAYA. Verifikasi & Pemecahan Masalah:** `lvs -a -o +devices,segtype,data_percent,metadata_percent`, `vgs`, `dmsetup table`.
- **J. Penemuan & Transfer:** `man 8 lvcreate`, `man 8 lvextend`, `man 8 lvmthin`.

#### 7.2.3 `mdadm`
- **SEBUAH. Masalah & Motivasi:** Drive fisik tunggal gagal tanpa peringatan. Kartu RAID perangkat keras memperkenalkan format metadata khusus vendor (membuat pemulihan tidak mungkin dilakukan jika pengontrol mati tanpa cadangan yang sama) dan mengaburkan telemetri SMART. Linux `mdadm` mengelola RAID perangkat lunak asli kernel yang susunannya dapat dipasang di host Linux *apa pun* dengan port SATA/NVMe/HBA standar.
- **B. Identitas Perintah:** `/sbin/mdadm` (paket `mdadm`), mengendalikan driver kernel `md_mod`.
- **C. Tata Bahasa Sintaks:**
  ```teks
  mdadm {--buat | --merakit | --kelola | --detail | --memeriksa} RAID_DEV [OPSI] [COMPONENT_DEVS...]
  ```
- **D. Penjelasan Token demi Token:**
  ``` pesta
  mdadm --buat /dev/md0 --level=1 --raid-devices=2 --metadata=1.2 --bitmap=internal /dev/sdb1 /dev/sdc1
  ```
  - `mdadm`: Memanggil utilitas array MD.
  - `--create`: Mode membuat array baru dan menulis superblock MD ke partisi anggota.
  - `/dev/md0`: Node perangkat MD target.
  - `--level=1`: Mengatur RAID level 1 (pencerminan; nilai lainnya: `0`, `5`, `6`, `10`).
  - `--raid-devices=2`: Mengharapkan 2 perangkat anggota aktif.
  - `--metadata=1.2`: Menulis superblock MD 4 KiB dari awal setiap partisi (default untuk array modern; catatan: `/boot` pada GRUB lawas terkadang memerlukan `0.90` atau `1.0` di akhir partisi).
  - `--bitmap=internal`: Mengaktifkan bitmap tujuan tulis sehingga jika drive terputus sebentar dan ditambahkan kembali, `md` hanya menyinkronkan ulang wilayah yang kotor, bukan seluruh disk multi-TB.
  - `/dev/sdb1 /dev/sdc1`: Partisi GPT komponen (tipe `fd00`).
- **E. Analisis Keputusan Teknik:**
  - *Mengapa mempartisi disk (`sdb1`) dengan tipe `fd00` dan bukan meneruskan `/dev/sdb` mentah?* Partisi membuat header GPT pelindung, memastikan penyelarasan 1 MiB, dan memungkinkan ukuran drive pengganti yang sedikit tidak cocok (misalnya, penggantian 2000,3 GB untuk drive gagal 2000,4 GB) agar pas.
- **F. Semantik Input/Output:**
  - `--detail` mengeluarkan status array (`clean`, `active`, `degraded`, `recovering`) dan peran anggota.
  - Kode keluar: `0` sukses, `1` terdegradasi/peringatan (di bawah `--detail --test`), kesalahan fatal `2`.
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi:**
  ```teks
  # kucing /proc/mdstat
  Kepribadian: [serangan1]
  md0 : serangan aktif1 sdc1[1] sdb1[0]
        20953088 memblokir super 1.2 [2/2] [UU]
        bitmap: 0/1 halaman [0KB], potongan 65536KB
  ```
  `[2/2] [UU]` mengonfirmasi kedua anggota Naik (`_` menunjukkan slot gagal/hilang).
- **H. Variasi & Contoh Kontra:**
  - *Mengganti disk yang gagal:*
    ``` pesta
    mdadm --kelola /dev/md0 --gagal /dev/sdc1 --hapus /dev/sdc1
    # Tukar disk secara fisik, salin tata letak GPT: sgdisk -R /dev/sdc /dev/sdb && sgdisk -G /dev/sdc
    mdadm --kelola /dev/md0 --tambahkan /dev/sdc1
    ```
  - *Contoh balasan:* Menambahkan kembali disk yang masih memiliki superblock MD lama tanpa `mdadm --zero-superblock` dapat menyebabkan konflik perakitan atau UUID susunan yang basi.
- **SAYA. Verifikasi & Pemecahan Masalah:** `cat /proc/mdstat`, `mdadm --detail /dev/md0`, `mdadm --examine /dev/sdb1` (membaca superblock mentah pada suatu komponen).
- **J. Penemuan & Transfer:** `man 8 mdadm`, `man 5 mdadm.conf`, `man 4 md`.

#### 7.2.4 `rsync`
- **SEBUAH. Masalah & Motivasi:** Menyalin pohon direktori besar dengan `cp -a` atau `scp -r` akan mentransfer ulang file yang tidak berubah, tidak dapat melanjutkan transfer yang terputus secara efisien, dan tidak dapat menghapus file di tujuan yang telah dihapus dari sumbernya. `rsync` menggunakan algoritma transfer delta rolling-checksum melalui SSH atau `rsyncd` untuk menyinkronkan hanya blok yang diubah.
- **B. Identitas Perintah:** `/usr/bin/rsync` (paket `rsync` di Debian/Ubuntu dan RHEL).
- **C. Tata Bahasa Sintaks:**
  ```teks
  rsync [OPSI] SRC... [USER@]HOST:DEST
  ```
- **D. Penjelasan Token demi Token:**
  ``` pesta
  rsync -aHAX --numeric-ids --delete --info=progress2 /srv/app/ backup@10.20.0.50:/backups/app-01/
  ```
  - `rsync`: Memanggil mesin sinkronisasi jarak jauh/lokal.
  - `-a`: Mode arsip (setara dengan `-rlptgoD`: rekursif, symlink, izin, stempel waktu, grup, pemilik, perangkat/file khusus).
  - `-H`: Mempertahankan tautan keras (dihilangkan oleh `-a`; penting untuk `/var/lib` atau Maildir).
  - `-A`: Mempertahankan POSIX ACL.
  - `-X`: Mempertahankan atribut yang diperluas (konteks `xattr` / SELinux!).
  - `--numeric-ids`: Menyalin UID/GID numerik alih-alih memetakan berdasarkan nama pengguna (penting saat membuat cadangan ke server dengan entri `/etc/passwd` berbeda).
  - `--delete`: Menghapus file dari `DEST` yang sudah tidak ada lagi di `SRC` (true mirror).
  - `--info=progress2`: Menampilkan kemajuan transfer secara keseluruhan, bukan spam per file.
  - `/srv/app/`: **Trailing Slash** berarti "salin *isi* `/srv/app/` ke `/backups/app-01/`".
- **E. Analisis Keputusan Teknik:**
  - *Kapan `rsync` vs `restic`/`borg`?* `rsync` membuat cermin langsung yang dapat dijelajahi (atau pohon snapshot hardlink melalui `--link-dest`), ideal untuk pementasan atau migrasi lokal yang cepat. Namun, `rsync` **tidak memiliki enkripsi sisi klien bawaan atau deduplikasi yang ditentukan konten** di seluruh penggantian nama file sewenang-wenang—gunakan `restic` atau `borg` untuk pencadangan luar situs/cloud yang tidak tepercaya dan kekekalan ransomware.
- **F. Semantik Input/Output:**
  - Keluar dari `0`: sukses total.
  - Keluar dari `23`: transfer sebagian karena kesalahan (misalnya, izin ditolak pada satu file).
  - Keluar dari `24`: transfer sebagian karena file sumber hilang (umum pada `/var/log` langsung atau gulungan surat).
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi:**
  ```teks
  $ rsync -aHAX --dry-run --itemize-changes /srv/app/ /mnt/backup/
  >f++++++++++ config.yaml
  .d..t...... ./
  *menghapus tmp.log lama
  ```
  `--dry-run --itemize-changes` (`-ni`) mempratinjau setiap penambahan file (`+`), perubahan stempel waktu (`t`), dan penghapusan (`*deleting`) sebelum menyentuh satu byte.
- **H. Variasi & Contoh Kontra:**
  - *Contoh tandingan (Perangkap Trailing-Slash Klasik):* `rsync -a --delete /srv/app /backups/app-01/` (`/` tidak ada pada sumbernya) membuat `/backups/app-01/app/...` alih-alih mencerminkan `/srv/app/` langsung ke `/backups/app-01/`. Selalu uji `--delete` dengan `-n` (`--dry-run`) terlebih dahulu!
- **SAYA. Verifikasi & Pemecahan Masalah:** Jalankan kembali dengan `-ni` (tidak menghasilkan apa pun jika sinkron) atau `-c` (perbandingan checksum). Jika lambat di atas 10GbE, periksa kemacetan CPU pada enkripsi SSH (`-e "ssh -T -c aes128-gcm@openssh.com -o Compression=no"`).
- **J. Penemuan & Transfer:** `man 1 rsync`, `rsync --help`.

---

## 8. Bahasa Konfigurasi

### 8.1 Tata Bahasa `/etc/fstab`
- **Tujuan & Parser:** Dibaca saat boot oleh `systemd-fstab-generator` (yang secara dinamis mengkompilasi setiap entri ke dalam unit `.mount` di bawah `/run/systemd/generator/`) dan secara manual oleh `mount -a`.
- **Anatomi Tingkat Karakter:**
  1. **Pembatas Catatan & Bidang:** Satu entri pemasangan per baris; 6 bidang dipisahkan oleh satu atau lebih spasi atau tab (`0x20` / `0x09`). Baris kosong dan baris yang dimulai dengan `#` diabaikan.
  2. **Escape Karakter Khusus:** Spasi literal di dalam jalur pemasangan (`fs_file`) tidak dapat dikutip dengan `"..."`; tab tersebut **harus** lolos oktal sebagai `\040` (mis., `/mnt/my\040disk`), tab sebagai `\011`.
  3. **Daftar Opsi:** Bidang 4 (`fs_mntops`) adalah daftar yang dipisahkan koma dengan **tanpa spasi** di sekitar koma (`defaults,noatime,nofail`).
- **Evaluasi Tingkat Semantik (6 Bidang):**
  ```teks
  <fs_spec> <fs_file> <fs_vfstype> <fs_mntops> <fs_freq> <fs_passno>
  UUID=9f8a1b2c-3d4e-5f6a-7b8c-9d0e1f2a3b4c /srv/aplikasi xfs default,noatime,nodev,nofail 0 0
  UUID=a1b2c3d4-0000-1111-2222-333344445555 / ext4 error=remount-ro 0 1
  UUID=e5f6a7b8-9999-8888-7777-666655554444 /var/log ext4 default,nodev,nosuid,nofail 0 2
  ```
  1. `fs_spec`: Pengidentifikasi perangkat persisten—`UUID=<fs_uuid>` (lebih disukai), `PARTUUID=<gpt_part_uuid>`, `LABEL=<name>`, atau `/dev/mapper/<vg>-<lv>`. **Jangan pernah menggunakan `/dev/sdX`** karena urutan pemeriksaan kernel tidak bersifat deterministik saat reboot.
  2. `fs_file`: Jalur titik pemasangan absolut (atau `none` / `swap` untuk partisi/file swap).
  3. `fs_vfstype`: driver sistem file (`ext4`, `xfs`, `btrfs`, `swap`, `nfs4`, `tmpfs`).
  4. `fs_mntops`: Pasang bendera:
     -`defaults`: `rw,suid,dev,exec,auto,nouser,async`.
     - `noatime`: Menonaktifkan pembaruan stempel waktu akses file saat dibaca (menghilangkan I/O tulis pada beban kerja baca-berat).
     - `nodev,nosuid,noexec`: Penguatan keamanan untuk pemasangan data/temp.
     - `nofail`: **Penting untuk disk data non-root**—memungkinkan booting dilanjutkan jika disk hilang atau terlepas daripada berhenti di `emergency.target`.
     - `_netdev` / `x-systemd.automount`: Menunda pemasangan jaringan hingga jaringan online, atau pemasangan dengan lambat pada akses pertama.
  5. `fs_freq`: Frekuensi cadangan `dump(8)` lama (`0` di semua sistem modern).
  6. `fs_passno`: Urutan `fsck` waktu boot: `1` untuk `/` (`ext4`), `2` untuk sistem file `ext4` sekunder (diperiksa secara paralel setelah `/`), dan **`0` untuk `XFS`, `btrfs`, `swap`, dan `nfs`** (`XFS` memutar ulang jurnalnya saat dipasang dan tidak menggunakan `fsck.xfs` saat boot).
- **Validasi & Perilaku Kesalahan:** Jalankan `findmnt --verify` setelah setiap pengeditan (memeriksa sintaksis, target duplikat, UUID yang hilang, dan opsi tidak valid) diikuti dengan `systemctl daemon-reload`. Perangkat blok non-`nofail` yang hilang di Q`/etc/fstab` menyebabkan `local-fs.target` gagal dan menjatuhkan host ke **`emergency.target`** (menghentikan booting!).

### 8.2 Unit `systemd.mount` (`/etc/systemd/system/data-logs.mount`)
- **Aturan Penamaan:** Nama file unit **harus** cocok dengan jalur pemasangan yang di-escape (`systemd-escape -p --suffix=mount /data/logs` → `data-logs.mount`).
- **Bagian:** `[Unit]`, `[Mount]` (`What=UUID=...`, `Where=/data/logs`, `Type=xfs`, `Options=noatime`), `[Install]` (`WantedBy=multi-user.target`).
- **Validasi:** `systemd-analyze verify data-logs.mount`.

### 8.3 `/etc/mdadm/mdadm.conf` (Debian) vs.`/etc/mdadm.conf` (RHEL)
- **Tujuan & Parser:** Baca saat boot (di dalam `initramfs` dan oleh `mdadm --assemble --scan`) dan oleh `mdadm --monitor` untuk peringatan array yang terdegradasi.
- **Anatomi Tingkat Karakter:**
  1. **Petunjuk Berorientasi Garis:** Kata kunci (`ARRAY`, `DEVICE`, `MAILADDR`, `HOMEHOST`) diikuti dengan token atau jalur `key=value` yang dipisahkan spasi.
  2. **Komentar & Lanjutan:** `#` memulai komentar; baris yang dimulai dengan spasi melanjutkan arahan sebelumnya.
  3. **Garis `ARRAY` Kanonis:**
     ```teks
     MAILADDR ops-alerts@example.internal
     ARRAY /dev/md/0 metadata=1.2 UUID=4c8b2a10:9f3e1d2c:7b6a5c4d:1e2f3a4b nama=aplikasi-01:0
     ```
- **Evaluasi Tingkat Semantik:**
  - `UUID=` mengikat array dengan UUID superblock MD-nya daripada jalur `/dev/sdX` yang rapuh.
  - **Initramfs Coupling:** Mengedit `mdadm.conf` pada disk **tidak cukup** jika array diperlukan saat boot awal—Anda harus membangun kembali `initramfs` (`update-initramfs -u` di Debian/Ubuntu atau `dracut -f` di RHEL) sehingga `mdadm.conf` yang diperbarui tertanam di dalam image boot.
- **Generasi & Validasi:** `mdadm --detail --scan >> /etc/mdadm/mdadm.conf` (pastikan tidak ada duplikat baris `ARRAY` untuk UUID yang sama).

---

## 9. Instalasi dan Implementasi (Debian/Ubuntu vs. RHEL-Family)

| Tugas / Jalur | Debian / Ubuntu | RHEL / Rocky / AlmaLinux |
| :--- | :--- | :--- |
| **Konfigurasi mdadm** | `/etc/mdadm/mdadm.conf` | `/etc/mdadm.conf` |
| **Bangun kembali Initramf** | `update-initramfs -u -k all` | `dracut --regenerate-all --force` |
| **Pembaruan Konfigurasi GRUB2** | `update-grub` (`/boot/grub/grub.cfg`) | `grub2-mkconfig -o /boot/grub2/grub.cfg` (BIOS & RHEL9+ UEFI) |
| **Log Sysstat** | `/var/log/sysstat/saDD` | `/var/log/sa/saDD` |
| **FS Bawaan** | `ext4` | `xfs` |

### Implementasi Manual: RAID1 + LVM2 + XFS + `fstab`

```bash
# 1. Partition two 20G disks with GPT and Linux RAID type (FD00)
sgdisk -Z /dev/sdb && sgdisk -n 1:0:0 -t 1:fd00 /dev/sdb
sgdisk -Z /dev/sdc && sgdisk -n 1:0:0 -t 1:fd00 /dev/sdc

# 2. Create RAID1 array
mdadm --create /dev/md0 --level=1 --raid-devices=2 --metadata=1.2 /dev/sdb1 /dev/sdc1
mdadm --detail --scan >> /etc/mdadm/mdadm.conf   # or /etc/mdadm.conf on RHEL

# 3. Create LVM PV, VG, LV and XFS filesystem
pvcreate /dev/md0
vgcreate vg_data /dev/md0
lvcreate -L 10G -n lv_app vg_data
mkfs.xfs -L appdata /dev/vg_data/lv_app

# 4. Persistent mount via UUID in /etc/fstab
mkdir -p /srv/app
UUID=$(blkid -s UUID -o value /dev/vg_data/lv_app)
echo "UUID=$UUID  /srv/app  xfs  defaults,noatime,nofail  0  0" >> /etc/fstab
findmnt --verify
systemctl daemon-reload
mount /srv/app
```


---

## 10. Verifikasi dan Validasi

| Subsistem | Perintah Verifikasi | Output yang Diharapkan Sehat |
| :--- | :--- | :--- |
| **Partisi** | `lsblk -f` | Menampilkan partisi GPT, RAID, LVM, tipe FS, UUID, dan titik pemasangan. |
| **SERANGAN** | `cat /proc/mdstat` | `[UU]` (semua anggota Naik) dan tidak ada kesalahan `resync`. |
| **LVM** | `pvs; vgs; lvs` | Ukuran yang diharapkan, `Attr` `-wi-ao----` (aktif, terbuka). |
| **fstab** | `findmnt --verify` | `0 parse errors, 0 errors, 0 warnings`. |
| **CERDAS** | `smartctl -H /dev/sda` | `SMART overall-health self-assessment test result: PASSED`. |
| **Cadangan** | `restic check` / `borg check` | `no errors were found`. |

---

## 11. Pemecahan masalah

### 11.1 Penyimpanan 10 Langkah & Alur Kerja Diagnostik Kinerja
1. **Identifikasi gejala:** Sistem file hanya-baca (`EROFS`), kegagalan booting, latensi tinggi, atau penghentian OOM.
2. **Periksa buffer ring kernel:** `dmesg -T | grep -iE 'error|i/o|ext4|xfs|nvme|oom'` (kernel mencatat kesalahan I/O dan OOM langsung dimatikan).
3. **Periksa status blok/pemasangan:** `lsblk -f`, `findmnt`, `df -h` DAN `df -i` (kelelahan inode menyebabkan `No space left on device` bahkan ketika `df -h` menunjukkan GB gratis!).
4. **Periksa file yang dihapus tetapi terbuka:** Jika `df -h` menunjukkan 100% penuh tetapi `du -sh /*` tidak, jalankan `lsof +L1` untuk menemukan file yang tidak tertaut masih dibuka oleh daemon.
5. **Periksa kesehatan RAID & LVM:** `cat /proc/mdstat`, `lvs -a`.
6. **Mengukur saturasi I/O:** `iostat -xz 1 5` (lihat `await` dan `aqu-sz`).
7. **Ukur CPU/Memori/Swap:** `vmstat 1 5`, `free -h`, `cat /proc/pressure/{cpu,memory,io}`.
8. **Periksa kesehatan perangkat keras:** `smartctl -a /dev/sdX` (`Reallocated_Sector_Ct`, `Current_Pending_Sector` > 0 = disk rusak).
9. **Isolasi proses yang melanggar:** `iotop -o` (I/O) atau `pidstat -d 1` (disk) / `top` (CPU/mem).
10. **Terapkan perbaikan & verifikasi minimal** (misalnya, perpanjang LV, ganti anggota RAID yang terdegradasi, mulai ulang daemon yang menyimpan log yang tidak tertaut).

### 11.2 Pemulihan Sistem: Perbaikan `chroot` + GRUB2 dari Live ISO
Ketika sebuah host gagal melakukan booting karena `/etc/fstab` rusak, initramf hilang, atau GRUB2 rusak:
1. Boot dari Live ISO, buka shell root, dan rakit LVM/RAID (`vgchange -ay`, `mdadm --assemble --scan`).
2. Pasang sistem file root dan virtual:
   ``` pesta
   pasang /dev/vg_root/lv_root /mnt
   mount /dev/sda2 /mnt/boot # jika terpisah /boot
   pasang /dev/sda1 /mnt/boot/efi # jika UEFI
   untuk d di dev proc sys dijalankan; lakukan mount --rbind /$d /mnt/$d && mount --make-rslave /mnt/$d; selesai
   ```
3. Masukkan chroot dan perbaiki:
   ``` pesta
   chroot /mnt /bin/bash
   # Perbaiki /etc/fstab, bangun kembali initramfs, dan instal ulang GRUB2:
   # Debian/Ubuntu: perbarui-initramfs -u -k semua && grub-install /dev/sda && perbarui-grub
   # Keluarga RHEL: dracut --regenerate-all --force && grub2-install /dev/sda && grub2-mkconfig -o /boot/grub2/grub.cfg
   ```
4. `exit`, `umount -R /mnt`, dan `reboot`.

---

## 12. Keamanan

- **Mount Hardening:** Terapkan `nodev,nosuid,noexec` ke `/tmp`, `/var/tmp`, dan `/dev/shm` di `/etc/fstab` untuk memblokir eskalasi setuid dan eksekusi biner dari direktori yang dapat ditulis dunia (catatan: `noexec` di `/tmp` mungkin memerlukan Penyesuaian `TMPDIR` untuk beberapa manajer paket/pemasang).
- **Enkripsi Data-at-Rest (LUKS2):** Enkripsi volume sensitif dengan `cryptsetup luksFormat --type luks2 /dev/md0`. Simpan kunci pemulihan di brankas atau gunakan Tang/Clevis untuk enkripsi disk terikat jaringan (NBDE).
- **Kekekalan Cadangan:** Melindungi repositori cadangan dari host yang disusupi dengan menggunakan mode server hanya tambahan (`borg serve --append-only`) atau kunci objek cloud (S3 WORM). Jangan pernah menyimpan kredensial penghapusan cadangan pada klien yang dicadangkan.

---

## 13. Rekayasa Lanjutan

- **Mitigasi Lubang Tulis RAID 5/6:** Karena kehilangan daya di garis tengah membuat data dan paritas tidak sinkron, gunakan cache tulis RAID perangkat keras yang didukung baterai, `apcupsd`/`nut` yang terintegrasi dengan UPS, atau pilih **RAID 10** / **ZFS RAIDZ** (CoW) untuk database yang sangat banyak menulis.
- **Penjadwal I/O (`blk-mq`):** Perangkat NVMe memiliki antrean perangkat keras yang dalam dan memiliki performa terbaik dengan penjadwal `none` (tanpa pengoperasian). HDD SATA/SAS mendapat manfaat dari `mq-deadline` untuk mencegah kelaparan baca selama penulisan berat. Periksa/atur melalui `/sys/block/<dev>/queue/scheduler`.
- **Peringatan Proaktif Berbasis PSI:** Tidak seperti rata-rata beban (yang menggabungkan CPU dan I/O tanpa gangguan), `/proc/pressure/memory` (`some avg10`) dan `/proc/pressure/io` secara langsung mengukur waktu aplikasi yang terhenti, memungkinkan penskalaan otomatis yang akurat dan peringatan pencegahan OOM sebelum lonjakan latensi yang dihadapi pengguna.

---

## 14. Laboratorium Praktek

### Lab C2-A: RAID1 + LVM2 Penyediaan Tipis, Pencadangan, dan Injeksi Kesalahan

1. **Tujuan Pembelajaran:** Membangun volume LVM-on-RAID1 yang berlebihan, mengonfigurasi pencadangan, dan memulihkan dari disk RAID yang terdegradasi dan `/etc/fstab` yang rusak.
2. **Pengetahuan yang Diperlukan:** Bagian 3–11 modul ini.
3. **Lingkungan yang Diperlukan:** 1 KVM VM dengan 2 disk virtual tambahan (`/dev/vdb`, `/dev/vdc`, masing-masing 5 GiB).
4. **Topologi:**
   ```
   [/dev/vdb1 + /dev/vdc1] --> [md0 (RAID1)] --> [vg_lab] --> [lv_data (XFS)] --> [/mnt/labdata]
   ```
5. **Kondisi Awal:** `/dev/vdb` dan `/dev/vdc` tidak dipartisi; VM memiliki `mdadm`, `lvm2`, `xfsprogs`, `rsync`.
6. **Tugas:**
   1. Partisi `/dev/vdb` dan `/dev/vdc` dengan `sgdisk` (tipe `fd00`).
   2. Buat `/dev/md0` (RAID1), buat `vg_lab` dan `lv_data` (2 GiB, XFS), pasang di `/mnt/labdata` melalui UUID di `/etc/fstab` dengan `nofail`.
   3. Tulis file pengujian 500 MiB (`dd if=/dev/urandom of=/mnt/labdata/payload.bin bs=1M count=500`) dan catat `sha256sum`-nya.
   4. Cadangkan `/mnt/labdata` ke `/var/backups/labdata` menggunakan `rsync -aHAX --delete`.
7. **Perintah Verifikasi:** `cat /proc/mdstat` (`[UU]`), `findmnt --verify`, `lvs`.
8. **Skenario Kegagalan (Injeksi Kesalahan):**
   - *Kesalahan 1 (Kegagalan Disk):* Simulasikan drive mati: `mdadm --manage /dev/md0 --fail /dev/vdc1 --remove /dev/vdc1`. Amati `/proc/mdstat` yang menunjukkan `[U_]` sementara `/mnt/labdata/payload.bin` tetap dapat dibaca dan utuh.
   - *Kesalahan 2 (Kelelahan Inode):* Buat gambar loop kecil 10 MiB `ext4`, isi semua inode dengan `touch` dalam satu loop (`for i in $(seq 1 5000); do touch file_$i; done`), dan amati `No space left on device` sementara `df -h` menunjukkan >50% ruang kosong.
   - *Kesalahan 3 (`fstab` Rusak):* Tambahkan UUID yang tidak ada tanpa `nofail` ke `/etc/fstab` dan jalankan `findmnt --verify` (atau uji reboot ke `emergency.target` dan perbaiki).
9. **Panduan Mengatasi Masalah Sistematis:**
   - Kesalahan 1: Periksa `mdadm --detail /dev/md0`, zero superblock pada disk pengganti (`mdadm --zero-superblock /dev/vdc1`), tambahkan kembali (`mdadm --manage /dev/md0 --add /dev/vdc1`), dan pantau pembangunan kembali di `/proc/mdstat`.
   - Kesalahan 2: Jalankan `df -i` untuk mengonfirmasi `IUse% = 100%`, cari direktori dengan file kecil yang berlebihan, bersihkan.
   - Kesalahan 3: Di `emergency.target`, pasang kembali root RW (`mount -o remount,rw /`), perbaiki `/etc/fstab`, jalankan `findmnt --verify`, dan `systemctl default`.
10. **Pembersihan:** `umount /mnt/labdata`, `lvremove`, `vgremove`, `pvremove`, `mdadm --stop /dev/md0`, `mdadm --zero-superblock /dev/vd[bc]1`.

---

## 15. Penilaian

| Tingkat | Soal/Tugas Kompetensi |
| :--- | :--- |
| **Level 1 (Ingat)** | Apa saja 6 field `/etc/fstab`, dan apa yang terjadi jika `fs_passno` adalah `0` vs `1`? |
| **Level 2 (Pemahaman)** | Jelaskan mengapa `df -h` dapat menampilkan 40% ruang kosong sementara `touch /var/log/test` gagal dengan `No space left on device`, dan sebutkan dua penyebab utama yang berbeda (kelelahan inode `df -i`, atau file terbuka `lsof +L1` yang tidak tertaut—sebenarnya file terbuka yang tidak tertaut memengaruhi `df -h` vs. `du`, sedangkan inode mempengaruhi `df -h` vs `df -i`). |
| **Tingkat 3 (Aplikasi)** | Tulis perintah yang tepat untuk memperluas `/dev/vg_data/lv_app` sebesar 20 GiB dan mengubah ukuran sistem file XFS secara online tanpa melepasnya. |
| **Level 4 (Analisis)** | `vmstat 1 5` menunjukkan `r=12`, `b=8`, `si=2400`, `so=4100`, `wa=45`. Diagnosis hambatan primer dan sekunder dan jelaskan bagaimana penurunan memori menyebabkan menunggu I/O. |
| **Level 5 (Arsitektur)** | Rancang arsitektur penyimpanan dan pencadangan untuk server PostgreSQL 10 TB yang memerlukan RPO ≤ 15 menit, RTO ≤ 1 jam, kekekalan ransomware, dan penggantian disk tanpa waktu henti. |

---

## 16. Referensi

- **Dokumentasi Kernel Linux:**
  - Lapisan Blok & `blk-mq`: `https://docs.kernel.org/block/`
  - Pemeta Perangkat (`dm-thin`, `dm-snapshot`): `https://docs.kernel.org/admin-guide/device-mapper/`
  - Informasi Kios Tekanan (PSI): `https://docs.kernel.org/accounting/psi.html`
- **Halaman manual Linux:** `parted(8)`, `sgdisk(8)`, `mkfs.ext4(8)`, `tune2fs(8)`, `xfs_repair(8)`, `fstab(5)`, `systemd.mount(5)`, `lvm(8)`, `lvcreate(8)`, `lvextend(8)`, `mdadm(8)`, `rsync(1)`, `smartctl(8)`, `vmstat(8)`, `iostat(1)`, `proc(5)`.
- **Dokumentasi Hulu:**
  - Panduan Administrasi XFS (kernel.org / Administrasi Penyimpanan Red Hat Enterprise Linux)
  - Dokumentasi Btrfs: `https://btrfs.readthedocs.io/`
  - Dokumentasi BorgBackup: `https://borgbackup.readthedocs.io/`
  - Dokumentasi Istirahat: `https://restic.readthedocs.io/`
