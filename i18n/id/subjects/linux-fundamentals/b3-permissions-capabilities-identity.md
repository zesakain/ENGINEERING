---
i18n:
  source: subjects/linux-fundamentals/b3-permissions-capabilities-identity.md
  source_hash: 01d8eca596c9
  status: translated
---

# B3: Izin POSIX, Linux Capabilities, dan Access Control Lists

**Domain:** B — Dasar-dasar Linux & Internal Kernel  
**Status:** Complete  
**Prasyarat:** Manipulasi file, dasar administrasi pengguna, siklus hidup proses (`b1`, `b2`).

---

## 1. Tantangan Rekayasa: Menegakkan Hak Istimewa Terkecil Tanpa Kompromi Root Total

Dalam model keamanan Unix tradisional, hak istimewa bersifat biner: sebuah proses mengeksekusi dengan ID pengguna efektif `0` (`root`) yang memiliki kontrol tanpa batas atas seluruh sistem, atau berjalan sebagai pengguna biasa tanpa hak istimewa yang bahkan tidak dapat melakukan tindakan administratif dasar. Dikotomi serba-ada-atau-tidak-sama-sekali ini merupakan kerentanan arsitektur yang sangat parah. Jika sebuah daemon perlu mengikat (bind) socket ke port di bawah 1024 (misalnya port 80/443) atau menyetel jam sistem via NTP, memberinya hak `root` melalui bit SUID (`chmod u+s`) berarti setiap cacat buffer overflow atau remote code execution akan menyerahkan kontrol total server kepada penyerang.

Linux modern menyelesaikan ini melalui lapisan keamanan granular:
1. **POSIX Discretionary Access Control (DAC):** Izin tradisional `rwx` dan bit khusus (`setuid`, `setgid`, `sticky`).
2. **POSIX Access Control Lists (ACLs):** Izin multi-pengguna dan multi-grup yang mengesampingkan mask 3-tingkat standar.
3. **Linux Kernel Capabilities (`capabilities(7)`):** Membagi kekuasaan absolut root menjadi 41 bagian independen yang terpisah (misalnya `CAP_NET_BIND_SERVICE`, `CAP_SYS_TIME`, `CAP_NET_ADMIN`).

Misi operasional kita dalam modul ini:
- Memperketat akses file dan direktori pada server Debian 12 di `10.0.1.10`.
- Menghilangkan biner root `SUID` yang berbahaya dengan menetapkan Linux Capabilities secara terarah (`setcap`).
- Mengonfigurasi izin kolaboratif yang kompleks dengan POSIX ACL (`setfacl`, `getfacl`).
- Mengamankan direktori bersama dengan Sticky bit (`+t`) dan pewarisan SGID (`g+s`).
- Menyuntikkan kegagalan izin, mendiagnosis pelanggaran keamanan dengan `strace` dan log audit, serta memulihkan operasi least-privilege.

---

## 2. Langkah 1: Menginstal Alat Diagnostik Atribut Tambahan dan Capability

Masuk ke server `10.0.1.10` dan instal suite administrasi keamanan:

```bash
sudo apt-get update && sudo apt-get install -y libcap2-bin acl attr
```

### Memahami paket-paket yang diinstal

- `libcap2-bin`: Menyediakan utilitas command-line `setcap` (menetapkan capabilities ke file biner executable), `getcap` (memeriksa capabilities yang disimpan dalam atribut tambahan), dan `capsh` (wrapper shell capability untuk men-debug capabilities proses).
- `acl`: Menyediakan `setfacl` dan `getfacl` untuk mengelola POSIX extended access control lists.
- `attr`: Menyediakan alat untuk melihat dan memodifikasi extended filesystem attributes (`xattr`) yang ditentukan pengguna.

---

## 3. Langkah 2: Mengonfigurasi POSIX Access Control Lists Granular (setfacl)

Izin Unix standar hanya mengizinkan satu pemilik pengguna, satu pemilik grup, dan pihak lain. Ketika tim rekayasa membutuhkan banyak departemen (misalnya pengembang dan staf audit) memiliki hak akses yang berbeda tanpa memberi mereka kepemilikan administratif, izin standar menjadi tidak memadai.

Buat ruang kerja proyek bersama di `/srv/engineering`:

```bash
sudo mkdir -p /srv/engineering && sudo chown root:root /srv/engineering && sudo chmod 750 /srv/engineering
```

Terapkan aturan ACL default dan eksplisit:

```bash
sudo setfacl -m u:lux:rwx /srv/engineering
sudo setfacl -d -m u:lux:rwx /srv/engineering
sudo setfacl -m g:www-data:r-x /srv/engineering
sudo setfacl -d -m g:www-data:r-x /srv/engineering
```

### Memahami konfigurasi yang baru saja dibuat baris demi baris

- `setfacl`: Utilitas yang digunakan untuk menyetel, memodifikasi, atau menghapus Access Control Lists pada file dan direktori.
- `-m`: Memodifikasi ACL yang aktif tanpa menghapus entri yang sudah ada sebelumnya.
- `u:lux:rwx`: Memberikan pengguna `lux` izin eksplisit baca (`r`), tulis (`w`), dan akses/eksekusi direktori (`x`).
- `-d`: Menyetel ACL **default** pada direktori. ACL default tidak mengubah izin direktori itu sendiri; melainkan, aturan ini secara otomatis diwarisi oleh setiap file atau subdirektori yang baru dibuat di dalam `/srv/engineering`.
- `g:www-data:r-x`: Memberikan grup server web `www-data` akses baca dan eksekusi sehingga dapat menyajikan konten statis tanpa izin menulis.

Periksa konfigurasi ACL yang diterapkan:

```bash
getfacl /srv/engineering
```

Output yang diharapkan:
```
# file: srv/engineering
# owner: root
# group: root
user::rwx
user:lux:rwx
group::r-x
group:www-data:r-x
mask::rwx
other::---
default:user::rwx
default:user:lux:rwx
default:group::r-x
default:group:www-data:r-x
default:mask::rwx
default:other::---
```

Perhatikan entri `mask::rwx`. Dalam POSIX ACL, **mask** menentukan izin maksimum yang diizinkan untuk semua pengguna dan grup bernama. Meskipun `lux` memiliki hak `rwx`, jika mask diturunkan menjadi `r--`, izin efektif `lux` akan terpotong menjadi hanya baca (read-only)!

---

## 4. Langkah 3: Mengganti Biner SUID yang Rentan dengan Linux Capabilities

Secara historis, alat diagnostik jaringan seperti `ping` atau server web kustom ditandai dengan bit SUID (`chmod 4755 /path/to/binary`). Ketika pengguna non-root mengeksekusi biner SUID root, Effective User ID (EUID) proses beralih ke `0` (`root`), mengekspos seluruh sistem ke eksploitasi perusakan memori (memory corruption).

Linux Capabilities mengatasi hal ini dengan hanya memberikan izin subsistem kernel yang tepat yang dibutuhkan.

### Model Capability Dijelaskan

| Capability | Mekanisme Kernel Linux yang Diberikan | Pengganti yang Aman Untuk |
| :--- | :--- | :--- |
| `CAP_NET_BIND_SERVICE` | Mengikat socket ke port Internet berhak istimewa (< 1024) | Menjalankan server web (Nginx/Node.js) sebagai root |
| `CAP_NET_RAW` | Membuka socket mentah (raw socket) (dibutuhkan untuk ICMP ping / tangkapan paket) | `chmod +s /bin/ping` |
| `CAP_SYS_TIME` | Memodifikasi jam real-time sistem dan hardware RTC | Menjalankan daemon NTP/Chrony sebagai root penuh |
| `CAP_DAC_OVERRIDE` | Menembus pemeriksaan izin baca, tulis, dan eksekusi file | Akses file sembarangan oleh root |

### Implementasi Praktis: Mengikat Port Rendah Tanpa Akses Root

Buat server web Python kustom sederhana di `/usr/local/bin/dummy_web`:

```bash
sudo tee /usr/local/bin/dummy_web << 'EOF' > /dev/null
#!/usr/bin/env python3
import http.server, socketserver

PORT = 80
Handler = http.server.SimpleHTTPRequestHandler
with socketserver.TCPServer(("", PORT), Handler) as httpd:
    print(f"Serving HTTP on port {PORT} as unprivileged user...")
    httpd.serve_forever()
EOF
sudo chmod 755 /usr/local/bin/dummy_web
```

Uji coba menjalankan skrip ini sebagai pengguna non-root `lux`:

```bash
/usr/local/bin/dummy_web
```

Perintah ini langsung gagal dengan:
```
PermissionError: [Errno 13] Permission denied
```
Karena pengikatan ke port 80 memerlukan hak istimewa root.

Sekarang tetapkan `CAP_NET_BIND_SERVICE` langsung ke biner interpreter Python atau buat runner khusus:

```bash
sudo cp /usr/bin/python3.11 /usr/local/bin/python-web
sudo setcap 'cap_net_bind_service=+ep' /usr/local/bin/python-web
```

### Memahami flag capability

- `cap_net_bind_service`: Capability spesifik yang diberikan.
- `+`: Menambahkan capability tersebut.
- `e` (Effective): Capability aktif dan langsung diberlakukan oleh kernel saat proses dieksekusi.
- `p` (Permitted): Proses memiliki izin untuk menggunakan capability ini.

Verifikasi capability disimpan dalam atribut tambahan filesystem:

```bash
getcap /usr/local/bin/python-web
```

Output:
```
/usr/local/bin/python-web cap_net_bind_service=ep
```

Sekarang jalankan server web menggunakan `/usr/local/bin/python-web` tanpa `sudo`:

```bash
/usr/local/bin/python-web /usr/local/bin/dummy_web &
WEB_PID=$!
sleep 1
ss -lntp | grep ":80 "
kill $WEB_PID
```

Pengguna biasa dapat mengikat port 80 dengan sukses tanpa memiliki izin root untuk mengedit file, membunuh proses lain, atau mengubah aturan firewall!

---

## 5. Langkah 4: Mengamankan Direktori Kolaborasi Bersama (SGID dan Sticky Bit)

Ketika banyak anggota tim berbagi direktori (misalnya `/srv/shared`), dua kegagalan klasik sering terjadi:
1. File yang dibuat oleh Pengguna A dimiliki oleh grup utama Pengguna A, mencegah Pengguna B memodifikasinya.
2. Pengguna B dapat menghapus file Pengguna A karena izin tulis direktori standar (`w`) mengizinkan penghapusan file apa pun di dalam direktori tersebut tidak peduli siapa pemilik file.

### Konfigurasi SGID dan Sticky Bit:

```bash
sudo mkdir -p /srv/shared
sudo chown root:users /srv/shared
sudo chmod 2775 /srv/shared
```

Tambahkan sticky bit:

```bash
sudo chmod +t /srv/shared
```

Periksa izin direktori:

```bash
ls -ld /srv/shared
```

Output yang diharapkan:
```
drwxrwsr-t 2 root users 4096 Nov 30 10:10 /srv/shared
```

### Memahami bit izin khusus

- `2` (SGID pada direktori - `s` pada posisi eksekusi grup): Setiap file baru yang dibuat di dalam `/srv/shared` secara otomatis mewarisi kepemilikan grup dari direktori tersebut (`users`), bukan grup utama dari pengguna pembuat.
- `+t` (Sticky Bit - `t` pada posisi eksekusi pihak lain): Hanya pemilik file, pemilik direktori, atau `root` yang dapat mengganti nama atau menghapus file di dalam `/srv/shared`. Pengguna lain yang memiliki izin menulis di direktori tidak dapat menghapus file milik orang lain.

---

## 6. Langkah 5: Break It, Diagnose It, Fix It (Rekayasa Kegagalan)

---

### Skenario Kegagalan 1: Akses Ditolak Meskipun ACL Grup Valid Akibat Mask Membatasi Izin Efektif

**Kesalahan yang Disuntikkan:**  
Seorang engineer menambahkan pengguna `lux` dengan izin `rwx` melalui `setfacl`, tetapi administrator lain menjalankan perintah `chmod g-w /srv/engineering`:

```bash
sudo chmod g-w /srv/engineering
```

**Gejala yang Teramati:**  
Pengguna `lux` mencoba membuat file di dalam `/srv/engineering`:

```bash
touch /srv/engineering/test.txt
```

Output:
```
touch: cannot touch '/srv/engineering/test.txt': Permission denied
```

**Prosedur Diagnostik:**  
1. Periksa `getfacl`:
   ```bash
   getfacl /srv/engineering
   ```
   Output:
   ```
   user:lux:rwx     #effective:r-x
   mask::r-x
   ```
2. Pahami mekanisme POSIX ACL: Perintah standar `chmod` pada file atau direktori yang memiliki ACL tidak mengubah grup pemilik; melainkan, perintah tersebut menimpa **ACL mask**. Karena mask diturunkan menjadi `r-x`, bit tulis milik `lux` dicabut pada lapisan VFS kernel.

**Solusi:**  
Pulihkan mask ACL menjadi `rwx`:

```bash
sudo setfacl -m m::rwx /srv/engineering
```

Pengguna `lux` kini dapat membuat file kembali.

---

### Skenario Kegagalan 2: Biner SUID Gagal atau Audit Keamanan Menandai Biner SUID Tidak Sah

**Kesalahan yang Disuntikkan:**  
Seorang pengembang mencoba menguji biner administratif dengan menyetel `chmod 4755 /usr/local/bin/admin_tool`. Pemindai keamanan otomatis menandai biner SUID yang tidak sah di seluruh filesystem.

**Prosedur Diagnostik:**  
1. Temukan semua file biner SUID dan SGID di seluruh filesystem root:
   ```bash
   sudo find / -perm /6000 -type f -exec ls -ld {} + 2>/dev/null
   ```
2. Identifikasi biner SUID lama yang tidak perlu (misalnya biner yang hanya memerlukan akses jaringan atau penyesuaian waktu).

**Solusi:**  
Hapus bit SUID dan ganti dengan capabilities yang ditargetkan secara spesifik:

```bash
sudo chmod u-s /usr/local/bin/admin_tool
sudo setcap 'cap_net_raw=+ep' /usr/local/bin/admin_tool
```

Verifikasi bahwa bit SUID telah hilang dan capability telah terdaftar:

```bash
ls -l /usr/local/bin/admin_tool && getcap /usr/local/bin/admin_tool
```

---

## 7. Tantangan Penguasaan Praktis & Kriteria Penerimaan

Bangun skrip pengerasan keamanan `/usr/local/bin/audit-permissions.sh` yang menegakkan standar hak akses minimum (least privilege):

1. **Persyaratan:**
   - Pindai direktori `/bin`, `/sbin`, `/usr/bin`, `/usr/sbin` untuk biner apa pun yang memiliki bit SUID root (`-perm -4000`).
   - Jika ditemukan file SUID yang tidak sah (hanya izinkan `/usr/bin/sudo`, `/usr/bin/su`, `/usr/bin/passwd`), catat peringatan ke `/var/log/perm-audit.log`.
   - Periksa `/srv/shared` dan verifikasi bahwa sticky bit (`+t`) dan SGID bit (`g+s`) aktif. Jika tidak, pulihkan izin secara otomatis ke `2775` dengan `+t`.
   - Keluar dengan status `0` jika bersih atau berhasil diperbaiki, atau `1` jika pelanggaran keamanan tidak dapat diselesaikan.

### Implementasi Skrip Uji

```bash
sudo nano /usr/local/bin/audit-permissions.sh
```

Masukkan skrip berikut ke dalam file:

```bash
#!/usr/bin/env bash
set -euo pipefail

LOG_FILE="/var/log/perm-audit.log"
ALLOWED_SUID="(/usr/bin/sudo|/usr/bin/su|/usr/bin/passwd|/usr/bin/newgrp|/usr/bin/chfn|/usr/bin/chsh|/usr/bin/gpasswd)"

echo "[$(date)] Starting permissions audit..." >> "$LOG_FILE"

# Find unauthorized SUID files
UNAUTHORIZED_COUNT=0
for binary in $(find /usr/bin /usr/sbin -type f -perm -4000 2>/dev/null); do
    if ! echo "$binary" | grep -Eq "$ALLOWED_SUID"; then
        echo "[$(date)] WARNING: Unauthorized SUID binary detected: $binary" >> "$LOG_FILE"
        UNAUTHORIZED_COUNT=$((UNAUTHORIZED_COUNT + 1))
    fi
done

# Audit shared directory
if [ -d "/srv/shared" ]; then
    PERMS=$(stat -c "%a" /srv/shared)
    if [ "$PERMS" != "3775" ] && [ "$PERMS" != "2775" ] && [ "$PERMS" != "1775" ]; then
        echo "[$(date)] Restoring SGID/Sticky bit on /srv/shared..." >> "$LOG_FILE"
        chmod 2775 /srv/shared
        chmod +t /srv/shared
    fi
fi

echo "[$(date)] Audit finished. Unauthorized SUID binaries: $UNAUTHORIZED_COUNT" >> "$LOG_FILE"

if [ "$UNAUTHORIZED_COUNT" -gt 0 ]; then
    echo "Audit failed: $UNAUTHORIZED_COUNT unauthorized SUID binaries found." >&2
    exit 1
fi

echo "Audit passed cleanly."
exit 0
```

Buat skrip dapat dieksekusi:

```bash
sudo chmod 750 /usr/local/bin/audit-permissions.sh
```

Jalankan dan verifikasi kode keluar:

```bash
sudo /usr/local/bin/audit-permissions.sh && echo "Exit code: $?"
cat /var/log/perm-audit.log
```

Output yang diharapkan:
```
Audit passed cleanly.
Exit code: 0
```
