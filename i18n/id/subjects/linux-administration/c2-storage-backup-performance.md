---
i18n:
  source: subjects/linux-administration/c2-storage-backup-performance.md
  source_hash: 302bc0a61923
  status: translated
---

# C2: Manajemen Penyimpanan (LVM/Filesystem), Pemulihan Bencana, dan Tuning Performa

**Domain:** C — Administrasi Sistem Linux & Infrastruktur Inti  
**Status:** Complete  
**Prasyarat:** Utilitas shell (`b1`), siklus hidup proses (`b2`), arsitektur systemd (`b4`).

---

## 1. Tantangan Rekayasa: Skala Penyimpanan Dinamis dan Pemulihan Bencana yang Tangguh

Sistem produksi modern tidak dapat memprediksi konsumsi penyimpanan disk secara pasti pada saat instalasi awal. Partisi database yang awalnya berukuran 20 GiB dapat dengan cepat membengkak menjadi 200 GiB akibat lonjakan transaksi yang tidak terduga. Jika partisi fisik di-hardcode langsung ke sektor disk mentah menggunakan tabel partisi MBR/GPT statis, mengubah ukuran filesystem memerlukan unmount partisi, mematikan database, dan menanggung risiko kerusakan filesystem yang fatal.

Selain itu, perangkat keras disk pasti akan mengalami kegagalan. Tanpa snapshot Logical Volume Management (LVM), pencadangan atomik otomatis, dan pemantauan performa I/O yang berkelanjutan, organisasi akan mengalami kehilangan data permanen selama kegagalan perangkat keras atau serangan ransomware. Seorang administrator harus memahami cara mengabstraksikan disk fisik menjadi Logical Volume, memformat filesystem dengan parameter alokasi blok yang disesuaikan, mengambil snapshot LVM point-in-time, mengeksekusi pencadangan remote inkremental dengan `rsync`, dan menganalisis bottleneck I/O dengan `iostat`.

Misi operasional kita dalam modul ini:
- Menyambungkan dan menginisialisasi block device mentah pada server Debian 12 di `10.0.1.10`.
- Membangun hierarki LVM perusahaan: Physical Volume (PV), Volume Group (VG), dan Logical Volume (LV).
- Memformat dan me-mount filesystem ext4/XFS dengan entri UUID persisten di `/etc/fstab`.
- Melakukan ekspansi volume online tanpa downtime (`lvextend`, `resize2fs`).
- Membuat dan mengelola snapshot LVM point-in-time untuk pencadangan database yang konsisten (crash-consistent).
- Mengimplementasikan pipeline pencadangan dan pemulihan otomatis menggunakan `rsync` dan `tar`.
- Mendiagnosis degradasi penyimpanan, memperbaiki filesystem yang rusak, dan memulihkan kontinuitas layanan.

---

## 2. Langkah 1: Menginstal Toolchain Administrasi dan Pemantauan Penyimpanan

Masuk ke server `10.0.1.10` dan instal alat manajemen penyimpanan dan pengujian performa:

```bash
sudo apt-get update && sudo apt-get install -y lvm2 xfsprogs e2fsprogs rsync sysstat fio
```

### Memahami paket-paket yang diinstal

- `lvm2`: Paket inti Logical Volume Manager yang menyediakan utilitas `pvcreate`, `vgcreate`, `lvcreate`, `lvextend`, dan daemon `lvmetad`.
- `xfsprogs`: Alat userspace untuk mengelola, memformat (`mkfs.xfs`), dan memperbaiki filesystem XFS.
- `e2fsprogs`: Suite manajemen filesystem Ext2/3/4 (`mkfs.ext4`, `resize2fs`, `e2fsck`, `tune2fs`).
- `rsync`: Alat penyalinan file jarak jauh/lokal berkinerja tinggi yang mendukung algoritma transfer delta.
- `sysstat`: Menyediakan `iostat` untuk memantau antrean perangkat blok dan latensi.
- `fio`: Penguji I/O fleksibel yang digunakan untuk menguji tolak ukur IOPS, bandwidth, dan latensi di bawah beban kerja sintetis.

---

## 3. Langkah 2: Membangun Hierarki LVM (PV, VG, LV)

Kita akan menggunakan drive sekunder 20 GiB khusus (`/dev/sdb`) untuk membuat volume data perusahaan kita.

Periksa block device mentah yang tersedia:

```bash
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINT
```

Inisialisasi perangkat blok mentah sebagai LVM Physical Volume (PV):

```bash
sudo pvcreate /dev/sdb
```

Buat Volume Group (VG) bernama `vg_data` yang mencakup disk tersebut:

```bash
sudo vgcreate -s 4M vg_data /dev/sdb
```

Buat Logical Volume (LV) bernama `lv_database` dengan ukuran awal 10 GiB:

```bash
sudo lvcreate -L 10G -n lv_database vg_data
```

### Memahami konfigurasi yang baru saja dibuat baris demi baris

- `pvcreate /dev/sdb`: Menulis label LVM dan area metadata ke sektor pertama `/dev/sdb`. Ini mendaftarkan disk ke kernel device-mapper sebagai blok penyusun penyimpanan yang siap dialokasikan.
- `vgcreate -s 4M vg_data /dev/sdb`:
  - `vgcreate`: Menggabungkan satu atau lebih PV ke dalam satu pool alokasi penyimpanan bersama.
  - `-s 4M`: Menyetel ukuran Physical Extent (PE) ke 4 MiB. PE adalah potongan ukuran atomik yang dialokasikan ke logical volume.
  - `vg_data`: Nama volume group yang dibuat.
- `lvcreate -L 10G -n lv_database vg_data`:
  - `lvcreate`: Membentuk partisi virtual (Logical Volume) dari pool volume group.
  - `-L 10G`: Mengalokasikan tepat 10 GiB (2.560 physical extents).
  - `-n lv_database`: Menamai perangkat logical volume (`/dev/vg_data/lv_database` atau `/dev/mapper/vg_data-lv_database`).

Verifikasi hierarki LVM:

```bash
sudo pvs && sudo vgs && sudo lvs
```

---

## 4. Langkah 3: Memformat Filesystem dan Mengonfigurasi Mount Persisten (/etc/fstab)

Format logical volume dengan filesystem ext4 yang disesuaikan untuk operasi database:

```bash
sudo mkfs.ext4 -m 1 -b 4096 -L DB_DATA /dev/vg_data/lv_database
```

- `-m 1`: Mengurangi persentase blok yang dipesan (reserved blocks) dari default 5% menjadi 1%. Pada drive modern berukuran multi-terabyte, cadangan 5% membuang puluhan gigabyte ruang disk secara sia-sia.
- `-b 4096`: Menyetel ukuran blok ke 4096 byte (4 KiB), cocok dengan ukuran halaman arsitektur CPU.
- `-L DB_DATA`: Menetapkan label volume.

Ambil UUID unik filesystem:

```bash
FS_UUID=$(sudo blkid -s UUID -o value /dev/vg_data/lv_database)
echo "Filesystem UUID: $FS_UUID"
```

Buat direktori mount dan tambahkan entri persisten ke `/etc/fstab`:

```bash
sudo mkdir -p /srv/database
echo "UUID=$FS_UUID /srv/database ext4 defaults,noatime,nodiratime,errors=remount-ro 0 2" | sudo tee -a /etc/fstab
```

### Memahami opsi /etc/fstab baris demi baris

- `UUID=$FS_UUID`: Jangan pernah menggunakan path perangkat seperti `/dev/sdb1` atau `/dev/mapper/...` di `/etc/fstab`. Huruf penamaan perangkat dapat bergeser jika kabel disk dipindahkan atau urutan pemindaian controller berubah saat reboot. UUID tercetak langsung ke dalam superblock filesystem dan tetap tidak berubah secara global.
- `/srv/database`: Direktori target mount.
- `ext4`: Tipe filesystem.
- `defaults`: Mengaktifkan opsi standar (`rw`, `suid`, `dev`, `exec`, `auto`, `nouser`, `async`).
- `noatime,nodiratime`: Menonaktifkan penulisan timestamp akses setiap kali file atau direktori dibaca. Ini memangkas 50% I/O tulis pada database dengan beban baca tinggi.
- `errors=remount-ro`: Jika kerusakan metadata filesystem terdeteksi oleh kernel, kernel langsung me-mount ulang filesystem sebagai read-only untuk mencegah kerusakan data lebih lanjut.
- `0`: Bidang dump (menonaktifkan utilitas backup dump lama).
- `2`: Urutan pemeriksaan `fsck`. Angka `1` dicadangkan khusus untuk partisi root (`/`), sedangkan filesystem non-root diperiksa pada pass `2`.

Mount volume dan uji:

```bash
sudo mount -a
df -hT /srv/database
```

Output yang diharapkan:
```
Filesystem                        Type  Size  Used Avail Use% Mounted on
/dev/mapper/vg_data-lv_database   ext4  9.8G   24K  9.7G   1% /srv/database
```

---

## 5. Langkah 4: Melakukan Ekspansi Volume Online Tanpa Downtime

Ketika ruang disk mendekati habis, LVM memungkinkan perluasan logical volume dan filesystem ext4 secara langsung tanpa perlu melakukan unmount atau menghentikan koneksi database yang aktif.

Simulasikan ekspansi dengan menambahkan 5 GiB ke `lv_database`:

```bash
sudo lvextend -L +5G -r /dev/vg_data/lv_database
```

### Memahami perintah ekspansi

- `lvextend`: Memperluas alokasi physical extent dari logical volume yang ada.
- `-L +5G`: Menambah ukuran volume sebesar 5 GiB.
- `-r` (`--resizefs`): Menginstruksikan LVM untuk secara otomatis memanggil utilitas pengubah ukuran filesystem yang sesuai (`resize2fs` untuk ext4, `xfs_growfs` untuk XFS) segera setelah perangkat blok diperluas.

Verifikasi bahwa volume telah membesar secara online:

```bash
df -hT /srv/database
```

Ukuran langsung bertambah dari 10G menjadi 15G tanpa waktu henti aplikasi sama sekali!

---

## 6. Langkah 5: Snapshot LVM Point-in-Time dan Otomasi Backup

Snapshot copy-on-write (COW) LVM memungkinkan pembekuan status blok volume pada titik waktu tertentu. Sementara volume utama terus melayani penulisan data langsung, alat pencadangan membaca dari perangkat snapshot, menjamin status database yang konsisten dan tidak rusak.

Buat data uji:

```bash
echo "DATABASE TRANSACTION 001 - COMMITTED" | sudo tee /srv/database/tx.log
```

Buat snapshot berukuran 1 GiB dari `lv_database`:

```bash
sudo lvcreate -L 1G -s -n lv_database_snap /dev/vg_data/lv_database
```

- `-s`: Menyatakan bahwa ini adalah volume **snapshot**.
- `-L 1G`: Ruang delta COW. Saat penulisan baru memodifikasi volume asli, blok lama disalin ke dalam buffer 1 GiB ini. Jika perubahan melebihi 1 GiB, snapshot menjadi tidak valid (`INACTIVE`).

Mount snapshot ke lokasi pencadangan terisolasi:

```bash
sudo mkdir -p /mnt/snapshot
sudo mount -o ro /dev/vg_data/lv_database_snap /mnt/snapshot
```

Jalankan pencadangan inkremental menggunakan `rsync`:

```bash
sudo mkdir -p /var/backups/database
sudo rsync -aHAX --delete --info=stats2 /mnt/snapshot/ /var/backups/database/
```

- `-a`: Mode arsip (secara rekursif mempertahankan izin, kepemilikan, stempel waktu, dan symlink).
- `-H`: Mempertahankan hard link.
- `-A`: Mempertahankan POSIX Access Control Lists.
- `-X`: Mempertahankan Extended Attributes (`xattr`).
- `--delete`: Menghapus file di tujuan yang sudah tidak ada lagi di snapshot.

Unmount dan hapus snapshot sementara segera untuk mengklaim kembali ruang COW:

```bash
sudo umount /mnt/snapshot
sudo lvremove -y /dev/vg_data/lv_database_snap
```

---

## 7. Langkah 6: Break It, Diagnose It, Fix It (Rekayasa Kegagalan)

---

### Skenario Kegagalan 1: Kesalahan Konfigurasi /etc/fstab Menjatuhkan Sistem ke Emergency Mode

**Kesalahan yang Disuntikkan:**  
Seorang engineer menambahkan UUID yang tidak valid atau salah ketik di `/etc/fstab` untuk volume non-kritis tanpa opsi `nofail`:

```bash
echo "UUID=11111111-2222-3333-4444-555555555555 /mnt/data ext4 defaults 0 2" | sudo tee -a /etc/fstab
```

**Gejala yang Teramati:**  
Saat reboot, systemd mencoba me-mount semua entri di `/etc/fstab`. Karena perangkat `11111111...` tidak pernah muncul, systemd menunggu batas waktu 90 detik, menggagalkan `local-fs.target`, dan menjatuhkan sesi ke emergency shell:

```
Welcome to emergency mode! After logging in, type "journalctl -xb" to view system logs...
Give root password for maintenance:
```

**Prosedur Diagnostik:**  
1. Mount ulang root sebagai read-write (dalam mode darurat root sering di-mount read-only):
   ```bash
   mount -o remount,rw /
   ```
2. Periksa kegagalan mount menggunakan journalctl:
   ```bash
   journalctl -xb | grep -i "Timed out waiting for device"
   ```
3. Periksa sintaks `/etc/fstab` menggunakan `findmnt --verify`:
   ```bash
   findmnt --verify
   ```

**Solusi:**  
Edit `/etc/fstab` dan hapus baris yang rusak atau tambahkan opsi `nofail` (`defaults,nofail`), sehingga sistem dapat menyelesaikan proses booting meskipun volume penyimpanan sedang offline:

```bash
sudo sed -i '/11111111-2222-3333-4444-555555555555/d' /etc/fstab
sudo systemctl daemon-reload
```

---

### Skenario Kegagalan 2: Latensi I/O Disk Tinggi Akibat Kelaparan Antrean (Queue Starvation)

**Kesalahan yang Disuntikkan:**  
Skrip yang rusak atau kueri latar belakang memicu banyak perulangan penulisan disk tanpa pembatasan:

```bash
fio --name=heavy_io --ioengine=libaio --rw=randwrite --bs=4k --numjobs=8 --size=1G --runtime=30 --time_based --filename=/srv/database/fio_test &
```

**Gejala yang Teramati:**  
Rata-rata beban sistem (load average) melonjak melampaui jumlah core CPU fisik, namun `top` menunjukkan utilisasi CPU didominasi oleh `wa` (I/O Wait).

**Prosedur Diagnostik:**  
1. Jalankan `iostat` untuk memeriksa kedalaman antrean dan latensi perangkat:
   ```bash
   iostat -xz 1 5
   ```
   Perhatikan:
   - `%util`: Jika mendekati 100%, pengontrol penyimpanan telah jenuh.
   - `await`: Rata-rata waktu (dalam milidetik) bagi permintaan I/O untuk dilayani. Latensi yang melebihi 20ms menunjukkan bottleneck yang parah.
   - `aqu-sz`: Ukuran antrean rata-rata. Nilai tinggi berarti permintaan menumpuk di antrean penjadwal blok kernel.
2. Identifikasi proses yang menghasilkan I/O tinggi menggunakan `pidstat`:
   ```bash
   pidstat -d 1 3
   ```

**Solusi:**  
1. Hentikan atau batasi proses yang bermasalah menggunakan `ionice`:
   ```bash
   ionice -c 3 -p "$PID"
   ```
   `-c 3` menyetel kelas penjadwalan ke Idle, memungkinkan proses menulis hanya ketika tidak ada proses lain yang membutuhkan akses disk.
2. Dalam lingkungan produksi, tempatkan layanan di dalam unit systemd dengan batasan `IOReadBandwidthMax=` dan `IOWriteBandwidthMax=`.

---

## 8. Langkah 7: Tantangan Penguasaan Praktis & Kriteria Penerimaan

Tulis skrip pencadangan pemulihan bencana otomatis tingkat produksi `/usr/local/bin/backup-storage.sh`:

1. **Persyaratan:**
   - Verifikasi bahwa Volume Group `vg_data` memiliki setidaknya 2 GiB ruang bebas yang belum dialokasikan untuk pembuatan snapshot.
   - Buat snapshot LVM `snap_database` berukuran 1 GiB dari `lv_database`.
   - Mount snapshot secara read-only ke `/mnt/backup-snap`.
   - Buat arsip tarball terkompresi `/var/backups/db-backup-$(date +%F).tar.gz` yang berisi semua file.
   - Unmount dan hapus snapshot secara bersih.
   - Pertahankan hanya 7 arsip pencadangan harian terakhir di `/var/backups/`.
   - Keluar dengan status `0` jika berhasil sepenuhnya, atau bukan nol jika gagal.

### Implementasi Skrip

```bash
sudo nano /usr/local/bin/backup-storage.sh
```

Masukkan skrip berikut ke dalam file:

```bash
#!/usr/bin/env bash
set -euo pipefail

VG_NAME="vg_data"
LV_ORIGIN="lv_database"
SNAP_NAME="snap_database"
SNAP_SIZE="1G"
MOUNT_POINT="/mnt/backup-snap"
BACKUP_DIR="/var/backups"
ARCHIVE="$BACKUP_DIR/db-backup-$(date +%F).tar.gz"

echo "[$(date)] Starting LVM snapshot disaster recovery backup..."

# Ensure mount directory exists
mkdir -p "$MOUNT_POINT" "$BACKUP_DIR"

# Clean up any stale snapshot from past failed runs
if lvs "/dev/$VG_NAME/$SNAP_NAME" >/dev/null 2>&1; then
    umount "$MOUNT_POINT" 2>/dev/null || true
    lvremove -y "/dev/$VG_NAME/$SNAP_NAME"
fi

# Create snapshot
lvcreate -L "$SNAP_SIZE" -s -n "$SNAP_NAME" "/dev/$VG_NAME/$LV_ORIGIN"

# Mount snapshot read-only
mount -o ro "/dev/$VG_NAME/$SNAP_NAME" "$MOUNT_POINT"

# Create compressed archive
tar -czf "$ARCHIVE" -C "$MOUNT_POINT" .

# Unmount and clean up snapshot
umount "$MOUNT_POINT"
lvremove -y "/dev/$VG_NAME/$SNAP_NAME"

# Prune backups older than 7 days
find "$BACKUP_DIR" -type f -name "db-backup-*.tar.gz" -mtime +7 -delete

echo "[$(date)] Disaster recovery backup completed successfully: $ARCHIVE"
exit 0
```

Buat skrip dapat dieksekusi:

```bash
sudo chmod 750 /usr/local/bin/backup-storage.sh
```

Jalankan dan uji skrip pencadangan:

```bash
sudo /usr/local/bin/backup-storage.sh && echo "Backup exit code: $?"
ls -lh /var/backups/
```

Output yang diharapkan:
```
Backup exit code: 0
-rw-r--r-- 1 root root ... /var/backups/db-backup-...tar.gz
```
