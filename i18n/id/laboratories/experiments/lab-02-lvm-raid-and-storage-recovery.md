---
i18n:
  source: laboratories/experiments/lab-02-lvm-raid-and-storage-recovery.md
  source_hash: d4bd41fd215e
  status: translated
---

# Lab 02: LVM2, mdadm RAID1, dan Pemulihan Penyimpanan

## 1. Tujuan

Membangun tumpukan penyimpanan Linux berlapis menggunakan perangkat loopback/blok virtual, perangkat lunak pencerminan `mdadm` RAID1, Volume Fisik LVM2, Grup Volume, Volume Logis, dan snapshot tipis/salin-saat-tulis; memformat dan memasang sistem file `ext4` dan `XFS`; mensimulasikan kegagalan disk fisik dan membangun kembali array; dan memulihkan VM dari entri `/etc/fstab` rusak yang memasukkan `systemd` ke `emergency.target`.

---

## 2. Pengetahuan yang Dibutuhkan

- Lapisan perangkat blok Linux (`/dev/sd*`, `/dev/vd*`, `/dev/loop*`, `lsblk`, `blkid`)
- Pencerminan perangkat lunak RAID1 (`mdadm`) dan status array terdegradasi
- Hirarki LVM2: Volume Fisik (PV) → Grup Volume (VG) → Volume Logis (LV)
- Dasar-dasar sistem file (`ext4`, `xfs`, UUIDs, `/etc/fstab`, unit pemasangan `systemd`)

---

## 3. Prasyarat

- Menyelesaikan [Pengaturan Lingkungan Lab](../environment/lab-environment-setup.md)
- VM KVM/libvirt khusus (`lab-02-storage`, 2 vCPU, 2 GB RAM) — **diperlukan** untuk latihan pemulihan boot target darurat `/etc/fstab` (jangan merusak `/etc/fstab` di host Anda!)
- Paket terinstal: `mdadm`, `lvm2`, `xfsprogs`, `e2fsprogs`, `util-linux`

```bash
# Debian/Ubuntu
sudo apt-get update && sudo apt-get install -y mdadm lvm2 xfsprogs e2fsprogs

# RHEL/Rocky
sudo dnf install -y mdadm lvm2 xfsprogs e2fsprogs
```


---

## 4. Lingkungan

- **Platform**: KVM/libvirt VM (`lab-02-storage`)
- **Penyimpanan**: Dua file gambar renggang berukuran 1 GB yang dilampirkan melalui `losetup` (`/dev/loop10`, `/dev/loop11`) ditambah gambar cadangan ketiga sebesar 1 GB (`/dev/loop12`), atau tiga disk virtual `virtio-blk` (`/dev/vdb`, `/dev/vdc`, `/dev/vdd`). Lab ini menggunakan perangkat loopback sehingga berfungsi secara identik tanpa melakukan hot-plugging disk virtual, dengan memperhatikan persamaan `virtio-blk`.

---

## 5. Topologi Jaringan dan Sistem

```mermaid
flowchart TB
    Img0["/var/tmp/disk0.img (1 GiB)\n/dev/loop10"] --> MD0["mdadm RAID1\n/dev/md/sea_raid1 (/dev/md0)"]
    Img1["/var/tmp/disk1.img (1 GiB)\n/dev/loop11"] --> MD0
    Img2["/var/tmp/disk2.img (1 GiB)\n/dev/loop12 (Hot/Replacement Spare)"] -.->|Rebuild after fault| MD0
    MD0 --> PV["LVM2 Physical Volume\npvcreate /dev/md0"]
    PV --> VG["Volume Group: vg_sea"]
    VG --> LV1["lv_data (400 MiB, ext4)\nMounted at /mnt/sea-data"]
    VG --> LV2["lv_logs (300 MiB, XFS)\nMounted at /mnt/sea-logs"]
    LV1 -.-> Snap["lv_data_snap (100 MiB CoW Snapshot)"]
```


---

## 6. Rencana Pengalamatan dan Penamaan IP

| Lapisan Penyimpanan | Perangkat / Nama | Ukuran | Gunung / Peran |
| :--- | :--- | :--- | :--- |
| File Cadangan | `/var/tmp/disk{0,1,2}.img` | masing-masing 1 GiB | File pendukung blok mentah |
| Perangkat Loopback | `/dev/loop10`, `/dev/loop11`, `/dev/loop12` | masing-masing 1 GiB | Perangkat blok kernel |
| Larik RAID1 | `/dev/md0` (`sea_raid1`) | ~1022 MiB | Perangkat blok cermin (`metadata=1.2`) |
| Grup Volume | `vg_sea` | ~1016 MiB | Kumpulan LVM2 |
| Volume Logis 1 | `/dev/vg_sea/lv_data` | 400 MiB | `ext4` → `/mnt/sea-data` |
| Volume Logis 2 | `/dev/vg_sea/lv_logs` | 300 MiB | `XFS` → `/mnt/sea-logs` |
| Cuplikan LVM | `/dev/vg_sea/lv_data_snap` | 100 MiB | Cuplikan Kontrak Karya `lv_data` |

---

## 7. Status Sistem Awal

1. Bersihkan VM yang di-boot secara normal (`systemctl is-system-running` melaporkan `running`).
2. Ambil snapshot `libvirt` sebelum memodifikasi `/etc/fstab` atau membuat perangkat blok:
   ``` pesta
   virsh -c qemu:///system snapshot-create-as lab-02-storage clean-baseline
   ```
3. Verifikasi `/var/tmp/disk*.img` tidak ada dan `/proc/mdstat` tidak menunjukkan array aktif.

---

## 8. Tugas Implementasi

### Tugas 1: Menyediakan File Pendukung dan Perangkat Loopback

```bash
sudo truncate -s 1G /var/tmp/disk0.img /var/tmp/disk1.img /var/tmp/disk2.img
sudo losetup /dev/loop10 /var/tmp/disk0.img
sudo losetup /dev/loop11 /var/tmp/disk1.img
sudo losetup /dev/loop12 /var/tmp/disk2.img
lsblk /dev/loop10 /dev/loop11 /dev/loop12
```


### Tugas 2: Membangun Cermin RAID1 dengan `mdadm`

```bash
sudo mdadm --create /dev/md0 \
  --level=1 \
  --raid-devices=2 \
  --metadata=1.2 \
  --name=sea_raid1 \
  /dev/loop10 /dev/loop11

# Wait for initial mirror resync to complete
cat /proc/mdstat
sudo mdadm --detail /dev/md0
```


### Tugas 3: Inisialisasi LVM2 (PV → VG → LVs) dan Sistem File

```bash
# 1. Create Physical Volume and Volume Group
sudo pvcreate /dev/md0
sudo vgcreate vg_sea /dev/md0

# 2. Create Logical Volumes
sudo lvcreate -L 400M -n lv_data vg_sea
sudo lvcreate -L 300M -n lv_logs vg_sea

# 3. Format with ext4 and XFS
sudo mkfs.ext4 -L sea-data /dev/vg_sea/lv_data
sudo mkfs.xfs -L sea-logs /dev/vg_sea/lv_logs

# 4. Create mount points and mount
sudo mkdir -p /mnt/sea-data /mnt/sea-logs
sudo mount /dev/vg_sea/lv_data /mnt/sea-data
sudo mount /dev/vg_sea/lv_logs /mnt/sea-logs

# 5. Write checksummed test data
echo "critical-production-record-v1" | sudo tee /mnt/sea-data/app.dat >/dev/null
sha256sum /mnt/sea-data/app.dat | sudo tee /mnt/sea-data/app.sha256 >/dev/null
```


### Tugas 4: Membuat dan Menguji Snapshot Copy-on-Write LVM2

```bash
# 1. Create 100 MiB snapshot of lv_data
sudo lvcreate -L 100M -s -n lv_data_snap /dev/vg_sea/lv_data

# 2. Simulate accidental data corruption on the live volume
echo "CORRUPTED" | sudo tee /mnt/sea-data/app.dat >/dev/null

# 3. Verify snapshot still holds original data
sudo mkdir -p /mnt/sea-snap
# Note: On ext4, -o ro,noload avoids journal replay on read-only snapshot
sudo mount -o ro,noload /dev/vg_sea/lv_data_snap /mnt/sea-snap
cat /mnt/sea-snap/app.dat

# 4. Roll back live LV using lvconvert --merge
sudo umount /mnt/sea-snap /mnt/sea-data
sudo lvconvert --merge /dev/vg_sea/lv_data_snap
sudo mount /dev/vg_sea/lv_data /mnt/sea-data
sha256sum -c /mnt/sea-data/app.sha256
```


---

## 9. Perilaku yang Diharapkan

1. `/dev/md0` beroperasi dalam status `active raid1` dengan `[UU]` (keduanya dicerminkan).
2. `vg_sea` mengekspos `lv_data` (`ext4`) dan `lv_logs` (`XFS`).
3. Penggabungan `lv_data_snap` mengembalikan `/mnt/sea-data/app.dat` ke checksum SHA-256 sebelum korupsi.

---

## 10. Prosedur Verifikasi

```bash
cat /proc/mdstat
sudo pvs
sudo vgs
sudo lvs -o lv_name,vg_name,lv_size,lv_attr,snap_percent
df -hT /mnt/sea-data /mnt/sea-logs
sha256sum -c /mnt/sea-data/app.sha256
```


---

## 11. Skenario Kegagalan yang Disengaja

### Skenario Kegagalan A: Simulasi Kegagalan & Pembuatan Ulang Disk Fisik

1. Tandai `/dev/loop11` sebagai salah dan hapus dari `/dev/md0`:
   ``` pesta
   sudo mdadm --kelola /dev/md0 --gagal /dev/loop11
   sudo mdadm --kelola /dev/md0 --hapus /dev/loop11
   ```
2. Amati status terdegradasi `[U_]` di `cat /proc/mdstat` dan verifikasi `/mnt/sea-data/app.dat` tetap dapat dibaca dan ditulis tanpa downtime.
3. Tambahkan disk pengganti (`/dev/loop12`) dan lihat thread sinkronisasi ulang kernel membangun kembali mirror:
   ``` pesta
   sudo mdadm --kelola /dev/md0 --tambahkan /dev/loop12
   tonton -n 1 kucing /proc/mdstat
   ```

### Skenario Kegagalan B: `/etc/fstab` Rusak Menyebabkan `systemd` `emergency.target`

1. Cadangkan `/etc/fstab` terlebih dahulu:
   ``` pesta
   sudo cp /etc/fstab /etc/fstab.bak
   ```
2. Tambahkan UUID yang tidak ada dengan mount pemblokiran (tidak ada `nofail`):
   ``` pesta
   echo "UUID=00000000-mati-daging sapi-0000-000000000000 /mnt/ext4 rusak default 0 2" | sudo tee -a /etc/fstab
   ```
3. Nyalakan ulang VM (`sudo reboot`) dan lampirkan ke konsol serial dari hypervisor:
   ``` pesta
   virsh -c qemu:///sistem konsol lab-02-storage
   ```
4. Amati waktu keluar `systemd` menunggu `/dev/disk/by-uuid/00000000-...` (default 90 detik) dan masuk ke `emergency.target` (prompt shell root setelah memasukkan kata sandi root, atau `sulogin`).

---

## 12. Pemecahan masalah

### Memulihkan dari `emergency.target` (Kegagalan `/etc/fstab`)

1. Pada prompt shell darurat, periksa mengapa boot berhenti:
   ``` pesta
   systemctl --gagal
   jurnalctl -xb -p err --tidak ada pager
   ```
2. Periksa apakah root (`/`) dipasang hanya-baca; jika demikian, pasang kembali baca-tulis:
   ``` pesta
   gunung | ambil 'pada /'
   mount -o pasang kembali,rw /
   ```
3. Periksa `/etc/fstab` dan bandingkan dengan UUID perangkat blok sebenarnya (`blkid`).
4. Hapus atau beri komentar pada baris yang tidak valid (atau tambahkan `nofail,x-systemd.device-timeout=5s` untuk pemasangan yang tidak kritis).
5. Validasi sintaks `/etc/fstab` dan pembuatan unit systemd **sebelum** melakukan boot ulang:
   ``` pesta
   sudo systemctl daemon-reload
   sudo temukan --verifikasi --verbose
   ```
6. Keluar dari shell darurat atau jalankan `systemctl default` untuk melanjutkan boot normal.

---

## 13. Bersihkan dan Reset

```bash
sudo umount /mnt/sea-data /mnt/sea-logs /mnt/sea-snap 2>/dev/null || true
sudo lvremove -fy vg_sea/lv_data vg_sea/lv_logs
sudo vgremove -fy vg_sea
sudo pvremove -fy /dev/md0
sudo mdadm --stop /dev/md0
sudo losetup -d /dev/loop10 /dev/loop11 /dev/loop12 2>/dev/null || true
sudo rm -f /var/tmp/disk{0,1,2}.img /etc/fstab.bak
sudo rmdir /mnt/sea-data /mnt/sea-logs /mnt/sea-snap 2>/dev/null || true
```


---

## 14. Tantangan Penyuluhan

1. **Sistem File Online & Ekspansi LV**: Perluas `lv_logs` sebanyak `+150M` (`lvextend -L +150M`) dan kembangkan sistem file XFS online (`xfs_growfs /mnt/sea-logs`), lalu bandingkan dengan `ext4` (`lvextend -r -L +100M /dev/vg_sea/lv_data`).
2. **Penyediaan Tipis**: Buat kumpulan tipis LVM (`lvcreate --type thin-pool`) dan dua LV tipis yang ukuran virtual gabungannya melebihi ukuran VG fisik, dan pantau `Data%` / `Meta%` dengan `lvs`.
3. **Enkripsi LUKS**: Masukkan `cryptsetup luksFormat` antara `/dev/md0` dan `pvcreate` sehingga seluruh tumpukan LVM dienkripsi saat tidak digunakan.
