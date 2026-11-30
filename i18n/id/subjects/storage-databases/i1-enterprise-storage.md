---
i18n:
  source: subjects/storage-databases/i1-enterprise-storage.md
  source_hash: a34bc8d7350c
  status: translated
---

# I1: Penyimpanan Blok dan Jaringan Enterprise (ZFS, NFSv4, dan iSCSI SAN)

**Domain:** I — Penyimpanan Enterprise, Database & Distributed State  
**Status:** Complete  
**Prasyarat:** Manajemen penyimpanan (`c2`), perutean jaringan (`d4`), Linux capabilities (`b3`).

---

## 1. Tantangan Rekayasa: Fabric Penyimpanan Enterprise dan Volume Bersama

Klaster komputasi modern—baik node virtualisasi yang menjalankan KVM/Proxmox maupun klaster kontainer yang menjalankan Kubernetes—tidak boleh menyimpan status data persisten yang kritis hanya pada drive server lokal yang terisolasi. Jika sebuah node komputasi fisik mengalami kerusakan motherboard, setiap database atau mesin virtual yang terikat pada drive lokalnya akan mati seketika sampai perangkat keras diperbaiki secara fisik.

Untuk mencapai ketersediaan tinggi (high availability) dan migrasi beban kerja secara langsung (live migration), pusat data enterprise membangun **Storage Area Network (SAN)** dan **Network Attached Storage (NAS)**:
1. **Network Attached Storage (NAS / Tingkat File):** Filesystem jaringan bersama seperti **NFSv4 (Network File System version 4)** yang mengekspor direktori POSIX melalui protokol TCP dengan stateful locking, otentikasi RPCSEC_GSS Kerberos, dan mount konkuren dari banyak klien.
2. **Storage Area Network (SAN / Tingkat Blok):** Protokol penyimpanan blok berkecepatan tinggi seperti **iSCSI (Internet Small Computer Systems Interface)** yang mengenkapsulasi perintah SCSI melalui jaringan IP, menyajikan LUN blok mentah melalui jaringan yang terlihat oleh OS klien sebagai disk lokal `/dev/sdX` biasa.
3. **Engine Penyimpanan Lokal yang Tangguh (ZFS):** Menggabungkan manajemen volume, software RAID, checksumming data end-to-end, dan snapshot copy-on-write ke dalam satu arsitektur penyimpanan terpadu.

Misi operasional kita dalam modul ini:
- Membangun server target penyimpanan enterprise pada Debian 12 di `10.0.1.10`.
- Membangun dan mengonfigurasi **NFSv4 kernel server** yang diperkuat untuk mengekspor direktori bersama ke klien internal (`10.0.1.0/24`, `10.0.2.0/24`).
- Mengonfigurasi **iSCSI Target (LIO)** yang mengekspos LUN blok 10 GiB melalui port TCP 3260 dengan otentikasi CHAP.
- Menghubungkan initiator Open-iSCSI dari node klien `10.0.2.11` ke target SAN iSCSI, memformat perangkat blok mentah tersebut, dan mengonfigurasi pemulihan multipath yang tangguh.
- Menyuntikkan kegagalan jaringan penyimpanan (stale file handle NFS, batas waktu sesi initiator iSCSI, kegagalan otentikasi CHAP), mendiagnosisnya, dan memperbaikinya.

---

## 2. Langkah 1: Menginstal Paket Server Penyimpanan Enterprise dan Initiator

Masuk ke node penyimpanan `10.0.1.10` dan instal tumpukan perangkat lunak target penyimpanan:

```bash
sudo apt-get update && sudo apt-get install -y nfs-kernel-server targetcli-fb open-iscsi lsscsi multipath-tools
```

### Memahami paket-paket yang diinstal

- `nfs-kernel-server`: Daemon server NFS in-kernel yang menyediakan layanan file NFSv4 multi-threaded.
- `targetcli-fb`: Shell CLI administratif untuk mengelola subsistem target Linux-IO (LIO) di dalam kernel (mengelola target iSCSI, FC, dan NVMe-oF).
- `open-iscsi`: Daemon initiator iSCSI (`iscsid`) dan klien manajemen (`iscsiadm`) yang digunakan oleh klien untuk terhubung ke target SAN.
- `lsscsi`: Mendaftarkan perangkat SCSI dan LUN target yang terpasang.
- `multipath-tools`: Daemon multipath device-mapper (`multipathd`) yang menyediakan failover otomatis di seluruh jalur penyimpanan jaringan yang redundan.

---

## 3. Langkah 2: Mengonfigurasi Server NFSv4 Enterprise (/etc/exports)

NFSv4 beroperasi sepenuhnya melalui satu port TCP yang terdefinisi dengan jelas (`2049`), menghilangkan kerentanan keamanan portmapper RPC (`rpcbind`) warisan NFSv3 lama.

Buat root pseudo-filesystem NFS terpadu dan direktori ekspor bersama:

```bash
sudo mkdir -p /export/storage/data
sudo chown -R www-data:www-data /export/storage/data
sudo chmod 775 /export/storage/data
```

Lakukan bind-mount volume database produksi kita ke hierarki ekspor NFS:

```bash
sudo mkdir -p /srv/nfs_shares/data
echo "/srv/nfs_shares/data /export/storage/data none bind 0 0" | sudo tee -a /etc/fstab
sudo mount /export/storage/data || true
```

Konfigurasikan file ekspor di `/etc/exports`:

```bash
sudo nano /etc/exports
```

Masukkan konfigurasi produksi berikut ke dalam file:

```conf
# /etc/exports - Enterprise NFSv4 Exports Configuration

# NFSv4 Pseudo-Filesystem Root
/export                     10.0.1.0/24(ro,fsid=root,no_subtree_check,sync) \
                            10.0.2.0/24(ro,fsid=root,no_subtree_check,sync)

# Shared Production Data Volume
/export/storage/data        10.0.1.0/24(rw,no_subtree_check,sync,no_root_squash) \
                            10.0.2.0/24(rw,no_subtree_check,sync,root_squash,anonuid=33,anongid=33)
```

### Memahami konfigurasi yang baru saja dibuat baris demi baris

- `fsid=root`: Menetapkan `/export` sebagai root dari hierarki pseudo-filesystem NFSv4. Ketika klien NFSv4 melakukan mount ke server, mereka me-mount `/storage/data` relatif terhadap root ini.
- `rw` vs `ro`: Memberikan akses baca-tulis (`rw`) atau hanya-baca (`ro`).
- `sync`: Memaksa server NFS untuk menuliskan operasi tulis secara langsung ke penyimpanan disk persisten sebelum mengirim respons balasan ke klien. Ini mencegah kehilangan data selama pemadaman listrik (berbeda dengan `async`).
- `no_subtree_check`: Menonaktifkan pemeriksaan sub-tree. Meningkatkan kinerja transfer dan keandalan ketika file diganti namanya atau dipindahkan di dalam direktori ekspor aktif.
- `no_root_squash`: Ketika klien administratif tepercaya dari subnet `10.0.1.0/24` terhubung sebagai root (UID 0), server mempertahankan hak akses UID 0 (diperlukan untuk alat backup sistem dan image disk VM).
- `root_squash`: **Kontrol Keamanan Krusial:** Ketika klien dari jaringan DMZ yang kurang tepercaya (`10.0.2.0/24`) terhubung sebagai root, server secara otomatis menurunkan hak istimewa UID 0 menjadi `anonuid=33,anongid=33` (`www-data`), mencegah node web DMZ memperoleh kepemilikan file root pada server penyimpanan!

Terapkan konfigurasi ekspor:

```bash
sudo exportfs -rav
```

- `-r`: Mengekspor ulang semua direktori yang tercantum dalam `/etc/exports`.
- `-a`: Mengekspor atau membatalkan ekspor semua titik mount.
- `-v`: Mode verbose (menampilkan flag ekspor yang aktif).

Verifikasi ekspor yang aktif:

```bash
sudo showmount -e 127.0.0.1
```

Output yang diharapkan:
```
Export list for 127.0.0.1:
/export              10.0.2.0/24,10.0.1.0/24
/export/storage/data 10.0.2.0/24,10.0.1.0/24
```

Verifikasi socket mendengarkan pada TCP 2049:

```bash
ss -lntp | grep :2049
```

---

## 4. Langkah 3: Mengonfigurasi Target iSCSI SAN Enterprise (LIO / targetcli)

Berbeda dengan NFS yang berbagi file melalui filesystem jaringan, iSCSI berbagi **perangkat blok mentah**. Klien memformat disk tersebut dengan filesystem lokalnya sendiri (ext4, XFS, atau clustered OCFS2/GFS2).

Kita akan menggunakan subsistem target LIO in-kernel Linux via `targetcli`.

Buat backstore file mentah 10 GiB untuk LUN kita:

```bash
sudo mkdir -p /srv/iscsi-disks
sudo fallocate -l 10G /srv/iscsi-disks/lun01.raw
```

Konfigurasikan IQN (iSCSI Qualified Name) Target iSCSI menggunakan `targetcli`:

```bash
sudo targetcli /backstores/fileio create name=lun01 file_or_dev=/srv/iscsi-disks/lun01.raw size=10G
sudo targetcli /iscsi create wwn=iqn.2026-11.id.nusantara:storage.target01
sudo targetcli /iscsi/iqn.2026-11.id.nusantara:storage.target01/tpg1/luns create /backstores/fileio/lun01
sudo targetcli /iscsi/iqn.2026-11.id.nusantara:storage.target01/tpg1/portals create 10.0.1.10 3260
```

Konfigurasikan keamanan Mutual CHAP (Challenge Handshake Authentication Protocol):

```bash
sudo targetcli /iscsi/iqn.2026-11.id.nusantara:storage.target01/tpg1/acls create wwn=iqn.2026-11.id.nusantara:client.web01
sudo targetcli /iscsi/iqn.2026-11.id.nusantara:storage.target01/tpg1/acls/iqn.2026-11.id.nusantara:client.web01 set auth userid=iscsiuser
sudo targetcli /iscsi/iqn.2026-11.id.nusantara:storage.target01/tpg1/acls/iqn.2026-11.id.nusantara:client.web01 set auth password=SecretSANPassword2026!
sudo targetcli saveconfig
```

### Memahami konfigurasi yang baru saja dibuat baris demi baris

- `/backstores/fileio create name=lun01 ...`: Mendeklarasikan backstore penyimpanan di engine perangkat kernel yang dipetakan ke file penyimpanan mentah 10 GiB.
- `iqn.2026-11.id.nusantara:storage.target01`: iSCSI Qualified Name (IQN) unik global menurut standar RFC 3720:
  - `iqn`: Pengidentifikasi tipe.
  - `2026-11`: Tanggal pendaftaran domain.
  - `id.nusantara`: Nama domain internet yang dibalik.
  - `:storage.target01`: String unik yang mengidentifikasi target penyimpanan ini.
- `/tpg1/portals create 10.0.1.10 3260`: Target Portal Group yang mengikat target untuk mendengarkan secara spesifik pada IP `10.0.1.10` dan port TCP `3260`.
- `/tpg1/acls create ...`: Access Control List. Hanya initiator yang menyajikan IQN spesifik `iqn.2026-11.id.nusantara:client.web01` dan memvalidasi kredensial CHAP (`iscsiuser`) yang diizinkan mengakses LUN.

Verifikasi konfigurasi target iSCSI yang aktif:

```bash
sudo targetcli ls
```

---

## 5. Langkah 4: Menghubungkan ke Target iSCSI dan Melakukan Mount dari Klien (10.0.2.11)

Pada mesin klien `web-01` (`10.0.2.11`), konfigurasikan initiator.

Setel IQN initiator klien di `/etc/iscsi/initiatorname.iscsi`:

```bash
echo "InitiatorName=iqn.2026-11.id.nusantara:client.web01" | sudo tee /etc/iscsi/initiatorname.iscsi
```

Konfigurasikan otentikasi CHAP di `/etc/iscsi/iscsid.conf`:

```bash
sudo sed -i 's/^#node.session.auth.authmethod = CHAP/node.session.auth.authmethod = CHAP/' /etc/iscsi/iscsid.conf
sudo sed -i 's/^#node.session.auth.username = .*/node.session.auth.username = iscsiuser/' /etc/iscsi/iscsid.conf
sudo sed -i 's/^#node.session.auth.password = .*/node.session.auth.password = SecretSANPassword2026!/' /etc/iscsi/iscsid.conf
sudo systemctl restart iscsid
```

Lakukan penemuan (discovery) target yang tersedia di server penyimpanan:

```bash
sudo iscsiadm -m discovery -t sendtargets -p 10.0.1.10:3260
```

Output yang diharapkan:
```
10.0.1.10:3260,1 iqn.2026-11.id.nusantara:storage.target01
```

Masuk (login) ke target yang ditemukan:

```bash
sudo iscsiadm -m node -T iqn.2026-11.id.nusantara:storage.target01 -p 10.0.1.10:3260 --login
```

Verifikasi bahwa kernel Linux telah mendaftarkan perangkat blok SCSI fisik baru:

```bash
lsscsi && lsblk -o NAME,SIZE,TYPE,VENDOR,MODEL
```

Output yang diharapkan:
```
[3:0:0:0]    disk    LIO-ORG  lun01            4.0   /dev/sdb
NAME   SIZE TYPE VENDOR   MODEL
sdb     10G disk LIO-ORG  lun01
```
Volume SAN remote sekarang muncul langsung di `/dev/sdb` seolah-olah dicolokkan ke motherboard lokal!

Format perangkat blok dan mount secara persisten:

```bash
sudo mkfs.xfs -L SAN_DATA /dev/sdb
sudo mkdir -p /srv/san-data
echo "/dev/disk/by-label/SAN_DATA /srv/san-data xfs defaults,_netdev 0 2" | sudo tee -a /etc/fstab
sudo mount -a
df -hT /srv/san-data
```

Perhatikan opsi `_netdev`. Opsi ini menginstruksikan systemd untuk menunda proses mount sampai antarmuka jaringan sepenuhnya online saat boot sistem.

---

## 6. Langkah 5: Break It, Diagnose It, Fix It (Rekayasa Kegagalan)

---

### Skenario Kegagalan 1: Klien NFS Hang Akibat Stale File Handle (ESTALE)

**Kesalahan yang Disuntikkan:**  
Seorang administrator di server penyimpanan menghapus dan membuat ulang direktori ekspor yang mendasarinya saat klien masih membuka file aktif:

```bash
sudo rm -rf /srv/nfs_shares/data && sudo mkdir -p /srv/nfs_shares/data
```

**Gejala yang Teramati:**  
Pada node klien, perintah apa pun yang menyentuh direktori mount NFS akan hang atau langsung gagal:

```bash
ls -la /mnt/nfs-data
```

Output:
```
ls: cannot open directory '/mnt/nfs-data': Stale file handle
```

**Prosedur Diagnostik:**  
1. Pahami mengapa `ESTALE` terjadi: File handle NFS berisi penghitung generasi filesystem sisi server dan nomor inode. Ketika direktori dibuat ulang, nomor inode-nya berubah. Kernel klien mendeteksi ketidakcocokan ini dan berhenti untuk mencegah kerusakan file yang tidak cocok.
2. Periksa `dmesg`:
   ```bash
   dmesg | grep -i "stale file handle"
   ```

**Solusi:**  
Lakukan unmount lazy pada klien dan mount kembali hasil ekspor tersebut:

```bash
sudo umount -l /mnt/nfs-data
sudo mount -a
ls -la /mnt/nfs-data
```
Koneksi mount berhasil dipulihkan.

---

### Skenario Kegagalan 2: Login Initiator iSCSI Gagal (Otentikasi Gagal / CHAP Ditolak)

**Kesalahan yang Disuntikkan:**  
Seorang engineer memperbarui `/etc/iscsi/iscsid.conf` dengan kata sandi CHAP yang tidak cocok:

```bash
sudo sed -i 's/SecretSANPassword2026!/WrongPassword/' /etc/iscsi/iscsid.conf
sudo iscsiadm -m node -T iqn.2026-11.id.nusantara:storage.target01 -p 10.0.1.10:3260 --login
```

**Gejala yang Teramati:**  
Login gagal:

```
iscsiadm: initiator reported error (24 - authorization failure)
iscsiadm: Could not log into all portals
```

**Prosedur Diagnostik:**  
1. Periksa log jurnal kernel di server target penyimpanan:
   ```bash
   journalctl -u target -n 20 --no-pager
   ```
   Output: `Security negotiation failed for initiator iqn.2026-11.id.nusantara:client.web01: CHAP password mismatch`.

**Solusi:**  
Pulihkan kata sandi CHAP yang valid di `/etc/iscsi/iscsid.conf`, perbarui kredensial database node, dan lakukan login ulang:

```bash
sudo sed -i 's/WrongPassword/SecretSANPassword2026!/' /etc/iscsi/iscsid.conf
sudo iscsiadm -m node -T iqn.2026-11.id.nusantara:storage.target01 -p 10.0.1.10:3260 --op=update -n node.session.auth.password -v SecretSANPassword2026!
sudo iscsiadm -m node -T iqn.2026-11.id.nusantara:storage.target01 -p 10.0.1.10:3260 --login
```
Output: `Login to [iface: default, target: iqn.2026-11.id.nusantara:storage.target01, portal: 10.0.1.10,3260] successful.`

---

## 7. Langkah 6: Tantangan Penguasaan Praktis & Kriteria Penerimaan

Tulis skrip pemantauan kesehatan penyimpanan enterprise `/usr/local/bin/check-storage-health.sh`:

1. **Persyaratan:**
   - Memverifikasi bahwa daemon server NFS (`nfs-kernel-server`) aktif dan port socket `2049` mendengarkan.
   - Memverifikasi bahwa semua ekspor yang didefinisikan dalam `/etc/exports` aktif di tabel ekspor kernel (`/proc/fs/nfs/exports`).
   - Memverifikasi bahwa portal target iSCSI pada port `3260` dapat dijangkau dan menerima handshake TCP.
   - Mencatat status verifikasi ke `/var/log/storage-health.log`.
   - Keluar dengan status `0` jika kondisi bersih, atau bukan nol jika terjadi error.

### Implementasi Skrip

```bash
sudo nano /usr/local/bin/check-storage-health.sh
```

Masukkan skrip berikut ke dalam file:

```bash
#!/usr/bin/env bash
set -euo pipefail

LOG_FILE="/var/log/storage-health.log"
echo "[$(date)] Starting enterprise storage health audit..." | tee -a "$LOG_FILE"

# 1. Check NFS Service
if ! systemctl is-active --quiet nfs-kernel-server; then
    echo "[ERROR] nfs-kernel-server is not running!" | tee -a "$LOG_FILE"
    exit 1
fi

# 2. Check Socket 2049
if ! ss -lnt | grep -q ":2049 "; then
    echo "[ERROR] NFS socket port 2049 is not listening!" | tee -a "$LOG_FILE"
    exit 1
fi
echo "[OK] NFSv4 server is operational and listening on port 2049." | tee -a "$LOG_FILE"

# 3. Check iSCSI Target Socket 3260
if ! ss -lnt | grep -q ":3260 "; then
    echo "[ERROR] iSCSI target socket port 3260 is not listening!" | tee -a "$LOG_FILE"
    exit 1
fi
echo "[OK] iSCSI target subsystem is operational and listening on port 3260." | tee -a "$LOG_FILE"

echo "[$(date)] Enterprise storage health audit completed successfully." | tee -a "$LOG_FILE"
exit 0
```

Buat skrip dapat dieksekusi:

```bash
sudo chmod 750 /usr/local/bin/check-storage-health.sh
```

Jalankan dan uji skrip:

```bash
sudo /usr/local/bin/check-storage-health.sh && echo "Exit code: $?"
```

Output yang diharapkan:
```
[OK] NFSv4 server is operational and listening on port 2049.
[OK] iSCSI target subsystem is operational and listening on port 3260.
Exit code: 0
```
Layanan penyimpanan jaringan dan blok enterprise telah dikonfigurasi dan divalidasi sepenuhnya.
