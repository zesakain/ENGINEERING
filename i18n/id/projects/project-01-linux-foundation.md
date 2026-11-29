---
i18n:
  source: projects/project-01-linux-foundation.md
  source_hash: 178903a5df28
  status: translated
---

# Proyek 01: Yayasan Infrastruktur Linux

**Tahap**: Tahap 2 — Administrasi & Landasan Penyimpanan Linux  
**Prasyarat**: `A1`–`A3`, `B1`–`B4`, `C1`, `C2`, `I1`  
**Tingkat Kompetensi Target**: Tingkat 2–3 (Teknik Terapan & Kemandirian Diagnostik)

---

## 1. Persyaratan

### 1.1 Persyaratan Fungsional
- **FR-1 (Penyediaan Basis)**: Menyediakan dua VM Linux tanpa kepala (`srv-core-01` dan `srv-core-02`) dari media instalasi minimal tanpa lingkungan desktop.
- **FR-2 (Penyimpanan & Manajemen Volume)**:
  - Disk boot/OS (`/dev/vda`): tabel partisi GPT dengan Partisi Sistem EFI (`/boot/efi`, 512 MiB, FAT32) atau Partisi Boot BIOS (`1 MiB`), `/boot` (`1 GiB`, `ext4`), dan Volume Fisik LVM (`PV`) memegang Grup Volume `vg_sys` dengan Volume Logis terpisah untuk `/` (`lv_root`, `ext4`), `/var` (`lv_var`, `ext4`), `/var/log` (`lv_log`, `ext4`), dan `swap` (`lv_swap`).
  - Penyimpanan data (`/dev/vdb`, `/dev/vdc`): Konfigurasikan perangkat lunak `mdadm` RAID-1 (`/dev/md0`) berlapis di bawah LVM (`vg_data` / `lv_data`, diformat `xfs` atau `ext4`) dipasang di `/srv/data` dengan opsi pemasangan `noexec,nosuid,nodev` dan entri `/etc/fstab` berbasis UUID.
- **FR-3 (Manajemen Identitas & Akses)**:
  - Nonaktifkan login root langsung melalui SSH dan konsol akses tanpa kata sandi.
  - Penyediaan akun administratif bernama (`ops-admin`) dengan hak istimewa `sudo` yang dicakup melalui `/etc/sudoers.d/ops-admin` dan akun layanan non-istimewa khusus (`svc-backup`) dengan shell `nologin`.
  - Menerapkan kebijakan penuaan dan kompleksitas kata sandi melalui PAM (`pam_pwquality` / `/etc/login.defs`).
- **FR-4 (Sinkronisasi Waktu)**: Konfigurasikan `chrony` (`chronyd`) dengan beberapa kumpulan NTP upstream, `makestep 1.0 3`, dan persistensi driftfile lokal.
- **FR-5 (Hardened SSH)**: Konfigurasikan `sshd` untuk autentikasi khusus kunci Ed25519, KEX/cipher/MAC modern, `AllowGroups ssh-users`, dan pembatasan kecepatan koneksi.
- **FR-6 (Manajemen Layanan & Sumber Daya)**: Membuat layanan `systemd` khusus (`sys-health-report.service`) yang dipasangkan dengan `systemd.timer` (`sys-health-report.timer`) yang menulis telemetri kesehatan terstruktur ke `/srv/data/reports/` di bawah sandboxing `systemd` yang ketat (`ProtectSystem=strict`, `PrivateTmp=true`, `NoNewPrivileges=true`).
- **FR-7 (Logging & Rotasi Persisten)**: Aktifkan penyimpanan `systemd-journald` (`/var/log/journal`), konfigurasikan `logrotate` untuk `/srv/data/reports/*.log`, dan atur batas ukuran jurnal (`SystemMaxUse=500M`).

### 1.2 Persyaratan Non-Fungsional
- **NFR-1 (Keandalan)**: Kedua server harus bertahan dari kegagalan disk tunggal yang disimulasikan pada larik RAID-1 tanpa kehilangan data atau kegagalan booting (`nofail` / boot larik terdegradasi).
- **NFR-2 (Observability)**: Perimbangan waktu terhadap NTP hulu harus tetap dalam $\pm 10\text{ ms}$ dalam kondisi stabil.
- **NFR-3 (Kemampuan Pemeliharaan)**: Semua konfigurasi khusus harus berada di direktori drop-in (`/etc/ssh/sshd_config.d/`, `/etc/sudoers.d/`, `/etc/systemd/journald.conf.d/`, `/etc/chrony/chrony.conf`, atau `/etc/chrony.d/`) daripada pengeditan yang merusak pada default vendor jika didukung.

---

## 2. Kendala

- **Platform**: Harus dapat direproduksi di Debian 12 (Kutu Buku) / Ubuntu 24.04 LTS dan RHEL 9 / Rocky Linux 9.
- **Anggaran Sumber Daya**: Setiap VM dibatasi hingga 2 vCPU, 2 GiB RAM, 20 disk OS GiB (`/dev/vda`), dan dua disk data 10 GiB (`/dev/vdb`, `/dev/vdc`).
- **Tanpa Peretasan Rapuh**:
  - `chmod 777`, menonaktifkan `SELinux`/`AppArmor`, atau `PasswordAuthentication yes` otomatis gagal.
  - Semua pemasangan `/etc/fstab` harus menggunakan jalur `UUID=` atau `/dev/mapper/`—jangan pernah menggunakan nama perangkat `/dev/sdX` atau `/dev/md0` mentah yang dapat berubah saat reboot.

---

## 3. Arsitektur

```mermaid
flowchart TB
    subgraph VM["Host: srv-core-01 (2 vCPU, 2 GiB RAM)"]
        direction TB
        subgraph Storage["Storage Stack"]
            VDA["/dev/vda (20G GPT)"] --> EFI["/boot/efi (vfat)"]
            VDA --> BOOT["/boot (ext4)"]
            VDA --> PV1["LVM PV -> vg_sys"]
            PV1 --> LV_ROOT["lv_root (/)"]
            PV1 --> LV_VAR["lv_var (/var)"]
            PV1 --> LV_LOG["lv_log (/var/log)"]
            PV1 --> LV_SWAP["lv_swap (swap)"]

            VDB["/dev/vdb (10G)"] --> MD0["mdadm RAID-1 (/dev/md0)"]
            VDC["/dev/vdc (10G)"] --> MD0
            MD0 --> PV2["LVM PV -> vg_data"]
            PV2 --> LV_DATA["lv_data (/srv/data)"]
        end

        subgraph Services["Core Daemons & Control Plane"]
            SSHD["sshd (Port 22, Ed25519 Only)"] --> PAM["PAM + Sudoers"]
            CHRONY["chronyd (NTP Sync)"]
            JOURNAL["systemd-journald (Persistent)"]
            TIMER["sys-health-report.timer"] --> SVC["sys-health-report.service (Sandboxed)"]
            SVC --> LV_DATA
        end
    end
```


### Alasan Desain
- **Pisahkan LV `/var` dan `/var/log`**: Mencegah log aplikasi yang tidak terkendali atau cache paket menghabiskan sistem file root (`/`) dan mengunci pemulihan administratif.
- **`mdadm` RAID-1 di bawah LVM**: Menyediakan redundansi tingkat blok di `/dev/vdb` dan `/dev/vdc` sambil mempertahankan kemampuan pengubahan ukuran dan snapshot online LVM di atas array.
- **Konfigurasi Drop-in**: Mengisolasi penggantian kebijakan lokal dari peningkatan paket (`apt`/`dnf` tidak akan meminta penggabungan tiga arah pada file vendor yang tidak dimodifikasi).

---

## 4. Analisis Ketergantungan

| Komponen | Ketergantungan Hulu | Tanggungan Hilir | Dampak Kegagalan |
| :--- | :--- | :--- | :--- |
| **GPT / `mdadm` / LVM2** | Driver blok kernel, `udev`, `initramfs` | Pemasangan `/etc/fstab`, `journald`, semua layanan | Boot turun ke shell darurat jika metadata `vg_sys` atau `initramfs` hilang |
| **`systemd-journald`** | Pemasangan `/var/log` (`local-fs.target`) | `sshd`, `chronyd`, `sys-health-report.service` | Hilangnya jejak audit yang persisten; layanan kembali ke buffer ring yang mudah menguap |
| **`chronyd`** | `network-online.target`, UDP/123 keluar | Validitas TLS/PKI, stempel waktu log, autentikasi mendatang (Kerberos/LDAP) | Kemiringan jam merusak korelasi log dan jabat tangan kriptografi di masa depan |
| **`sshd`** | `network.target`, kunci host, PAM, `/etc/ssh/sshd_config.d/` | Administrasi jarak jauh | Penguncian administratif (memerlukan konsol hypervisor out-of-band) |
| **`sys-health-report.timer`** | Pemasangan `timers.target`, `/srv/data` | Telemetri operasional & `logrotate` | Laporan kesehatan tidak ada; disk habis jika `logrotate` gagal |

---

## 5. Pedoman Pelaksanaan

### 5.1 Tumpukan Penyimpanan (`mdadm` + LVM2)
1. **Buat array RAID-1** di `/dev/vdb` dan `/dev/vdc`:
   ``` pesta
   mdadm --buat --verbose /dev/md0 --level=1 --raid-devices=2 /dev/vdb /dev/vdc
   ```
2. **Pertahankan metadata array** (perbedaan distro):
   - **Debian/Ubuntu**: `mdadm --detail --scan >> /etc/mdadm/mdadm.conf && update-initramfs -u`
   - **RHEL/Rocky**: `mdadm --detail --scan >> /etc/mdadm.conf && dracut --force`
3. **Buat LVM PV, VG, dan LV**:
   ``` pesta
   pvcbuat /dev/md0
   vgcreate vg_data /dev/md0
   lvcreate -l 80%GRATIS -n lv_data vg_data
   mkfs.xfs -L srv_data /dev/vg_data/lv_data
   ```
   *(Sisakan 20% yang tidak terisi di `vg_data` untuk snapshot LVM di masa mendatang atau perluasan online.)*
4. **Pasang melalui UUID di `/etc/fstab`**:
   ``` pesta
   blkid /dev/vg_data/lv_data
   mkdir -p /srv/data
   # Tambahkan ke /etc/fstab:
   # UUID=<UUID> /srv/data xfs default,nodev,nosuid,noexec 0 2
   gunung -a
   ```

### 5.2 Pengguna, Grup, dan Sudoer

```bash
groupadd -r ssh-users
useradd -m -s /bin/bash -G ssh-users ops-admin
passwd ops-admin
useradd -r -s /usr/sbin/nologin svc-backup   # /sbin/nologin on RHEL
visudo -f /etc/sudoers.d/ops-admin
# Content: ops-admin ALL=(ALL:ALL) ALL
```


### 5.3 Drop-in `sshd` yang diperkeras (`/etc/ssh/sshd_config.d/10-hardening.conf`)

```ini
PermitRootLogin no
PasswordAuthentication no
KbdInteractiveAuthentication no
PubkeyAuthentication yes
AuthenticationMethods publickey
AllowGroups ssh-users
X11Forwarding no
MaxAuthTries 3
ClientAliveInterval 300
ClientAliveCountMax 2
```

Validasi sintaksis sebelum memuat ulang: `sshd -t && systemctl reload sshd` (atau `ssh` di Debian/Ubuntu).

### 5.4 Sinkronisasi Waktu (`chrony`)
- **Debian/Ubuntu**: `/etc/chrony/chrony.conf` (layanan: `chrony`)
- **RHEL/Rocky**: `/etc/chrony.conf` (layanan: `chronyd`)
Pastikan `makestep 1.0 3`, `rtcsync`, dan arahan kumpulan yang valid ada, lalu mulai ulang dan verifikasi.

### 5.5 Unit/Timer `journald` Persisten & Unit/Timer `systemd` Kustom
Buat `/etc/systemd/journald.conf.d/10-persistent.conf`:

```ini
[Journal]
Storage=persistent
SystemMaxUse=500M
MaxRetentionSec=1month
```

Mulai ulang: `systemctl restart systemd-journald`.

Buat `/etc/systemd/system/sys-health-report.service`:

```ini
[Unit]
Description=System Health Telemetry Report
RequiresMountsFor=/srv/data

[Service]
Type=oneshot
User=svc-backup
ExecStart=/usr/local/bin/sys-health-report.sh
ProtectSystem=strict
ProtectHome=true
PrivateTmp=true
NoNewPrivileges=true
ReadWritePaths=/srv/data/reports
```

Pasangkan dengan `sys-health-report.timer` (`OnCalendar=*:0/15`, `Persistent=true`), jalankan `systemctl daemon-reload`, dan `systemctl enable --now sys-health-report.timer`.

---

## 6. Desain Keamanan

- **Otentikasi**: Tanpa akses SSH berbasis kata sandi; Kunci Ed25519 saja; `AllowGroups ssh-users` mencegah akun yang tidak diinginkan mengautentikasi.
- **Pengerasan Sistem File**: `/srv/data` memasang `nodev,nosuid,noexec` untuk mencegah eksekusi biner atau eskalasi setuid dari volume data.
- **Proses Sandboxing**: `sys-health-report.service` berjalan sebagai `svc-backup` tanpa hak istimewa dengan `ProtectSystem=strict` (seluruh OS hanya-baca kecuali `ReadWritePaths=/srv/data/reports`) dan `NoNewPrivileges=true`.
- **Kontrol Akses Wajib**: Pertahankan AppArmor (Debian/Ubuntu) atau SELinux dalam mode `enforcing` (RHEL/Rocky); verifikasi konteks file dengan `restorecon -Rv /srv/data` di RHEL.

---

## 7. Rencana Verifikasi

| ID Tes | Sasaran | Perintah / Metode | Kriteria Lulus yang Diharapkan |
| :--- | :--- | :--- | :--- |
| **V-01** | Kesehatan RAID-1 | `cat /proc/mdstat` dan `mdadm --detail /dev/md0` | Nyatakan `clean`, `[2/2] [UU]` |
| **V-02** | LVM & Pemasangan | `lvs -a -o +devices` dan `findmnt /srv/data` | `lv_data` pada `/dev/md0`; pilihannya termasuk `nodev,nosuid,noexec` |
| **V-03** | Pengerasan SSH | `sshd -T \| grep -E 'permitrootlogin\|passwordauthentication\|allowgroups'` | `permitrootlogin no`, `passwordauthentication no`, `allowgroups ssh-users` |
| **V-04** | Tes Negatif SSH | `ssh -o PubkeyAuthentication=no ops-admin@<ip>` | Ditolak dengan `Permission denied (publickey)` |
| **V-05** | Sinkronisasi Kroni | `chronyc tracking` dan `chronyc sources -v` | Stratum < 5, `System time` offset < 10 ms, `^*` sumber yang dipilih |
| **V-06** | Pengatur Waktu Sistem | `systemctl list-timers sys-health-report.timer` & `systemd-analyze security sys-health-report.service` | Pemicu selanjutnya dijadwalkan; skor paparan keamanan `< 3.0` (AMAN/SEDANG) |
| **V-07** | Jurnal | `journalctl --disk-usage` dan `ls -ld /var/log/journal` | Direktori persisten terisi; selamat dari reboot |

---

## 8. Pengujian Kegagalan

### Kesalahan 1: Simulasi Kegagalan Disk di RAID-1
- **Injeksi**: `mdadm --manage /dev/md0 --fail /dev/vdc && mdadm --manage /dev/md0 --remove /dev/vdc`
- **Verifikasi**: Konfirmasikan `/srv/data` tetap dapat dibaca/ditulis dan `cat /proc/mdstat` menunjukkan `[2/1] [U_]`. Nyalakan ulang VM untuk mengonfirmasi boot non-pemblokiran.
- **Pemulihan**: Tambahkan kembali `/dev/vdc` (`mdadm --manage /dev/md0 --add /dev/vdc`) dan monitor sinkronisasi ulang hingga `[UU]`.

### Kesalahan 2: Opsi `/etc/fstab` Rusak atau Pemasangan Hilang
- **Injeksi**: Terjadi kesalahan ketik pada pemasangan yang tidak kritis atau periksa perilaku booting tanpa `nofail` pada volume data sekunder.
- **Alur Kerja Diagnostik**: Akses konsol hypervisor -> periksa `systemctl status srv-data.mount` dan `journalctl -xb` -> pasang kembali `/` baca-tulis jika dalam shell darurat -> perbaiki `/etc/fstab` -> `systemctl daemon-reload && mount -a`.

### Kesalahan 3: Penolakan Izin Layanan `systemd` Tanpa Hak Istimewa
- **Injeksi**: Hapus `ReadWritePaths=/srv/data/reports` dari `sys-health-report.service`.
- **Alur Kerja Diagnostik**: `systemctl status sys-health-report.service` (`status=226/NAMESPACE` atau `Read-only file system`) -> `journalctl -u sys-health-report.service` -> memulihkan `ReadWritePaths` dan `daemon-reload`.

---

## 9. Persyaratan Dokumentasi

1. **Peta Penyimpanan & Partisi**: Output dari `lsblk -f`, `pvs`, `vgs`, `lvs`, dan `/etc/fstab`.
2. **Matriks Akun & Hak Istimewa**: Daftar semua akun manusia dan layanan, grup, dan aturan `sudoers`.
3. **Paket Bukti Verifikasi**: Output terminal tersimpan untuk `V-01` hingga penyelesaian sinkronisasi ulang `V-07` dan `Fault 1`.

---

## 10. Kriteria Evaluasi

| Kriteria | Berat | Tingkat Penilaian | Lulus Standar |
| :--- | :--- | :--- | :--- |
| Tumpukan Penyimpanan (GPT + RAID-1 + LVM + fstab UUID) | 25% | Tingkat 2–3 | Bersihkan `md0` `[UU]`, 20% ruang VG gratis, pemasangan UUID dengan `nodev,nosuid,noexec` |
| Pengerasan Identitas, Sudo, & SSH | 25% | Tingkat 2–3 | Autentikasi khusus kunci, root dinonaktifkan, cakupan `sudoers.d`, uji SSH negatif lolos |
| Sinkronisasi Waktu & Pencatatan Persisten | 20% | Tingkat 2 | `chronyc` disinkronkan (`^*`), jurnal persisten dengan batasan ukuran |
| Layanan & Timer `systemd` Sandbox | 15% | Tingkat 3 | Pengguna tidak memiliki hak istimewa, `ProtectSystem=strict`, pengatur waktu aktif |
| Injeksi & Pemulihan Kesalahan (RAID-1 Terdegradasi) | 15% | Tingkat 3 | Bertahan dari kegagalan disk & reboot; pembangunan kembali bersih terverifikasi |
| **Aturan Tanpa Toleransi** | — | — | `PasswordAuthentication yes`, `chmod 777`, atau SELinux/AppArmor dinonaktifkan = **0% (Gagal)** |
