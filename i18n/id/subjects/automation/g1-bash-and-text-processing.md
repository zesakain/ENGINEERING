---
i18n:
  source: subjects/automation/g1-bash-and-text-processing.md
  source_hash: d4c57ae05a6a
  status: translated
---

# G1: Otomasi Bash Lanjutan, Skrip POSIX Shell, dan Pemrosesan Stream Teks

**Domain:** G — Otomasi Infrastruktur & Manajemen Konfigurasi  
**Status:** Complete  
**Prasyarat:** Dasar shell (`b1`), siklus hidup proses (`b2`), administrasi sistem (`c1`).

---

## 1. Tantangan Rekayasa: Otomasi Defensif dan Parsing Stream Teks

Dalam operasi infrastruktur perusahaan, para engineer menulis skrip otomasi untuk mengorkestrasi proses deployment, mem-parsing log akses sistem, memvalidasi kesehatan layanan, dan melakukan remediasi otomatis. Namun, skrip shell ad-hoc yang ditulis tanpa penanganan kesalahan yang ketat, scoping variabel yang tepat, dan teknik pemrosesan stream yang benar sangatlah berbahaya. Satu variabel tanpa tanda kutip yang berisi spasi atau karakter wildcard dapat menghapus partisi root, kegagalan perintah yang tidak tertangani dapat membiarkan deployment yang rusak terus berjalan, dan perulangan while-read yang naif dapat tersendat saat memproses log berskala gigabyte.

Sistem modern menuntut **rekayasa shell defensif**:
1. **Eksekusi Deterministik:** Flag eksekusi shell yang ketat (`set -euo pipefail`).
2. **Penanganan Sinyal yang Tangguh:** Menangkap terminasi tak terduga dan interupsi dengan rutin `trap`.
3. **Pemrosesan Stream Berkinerja Tinggi:** Mentransformasi data log yang tidak terstruktur menggunakan utilitas streaming standar POSIX (`sed`, `awk`, `cut`, `sort`, `uniq`).

Misi operasional kita dalam modul ini:
- Membangun pipeline analisis log dan audit keamanan perusahaan pada server Debian 12 di `10.0.1.10`.
- Menguasai opsi shell yang ketat, pengutipan defensif (defensive quoting), ekspansi parameter, dan struktur data array.
- Mengimplementasikan rutin pembersihan dengan POSIX `trap` untuk memastikan file sementara dijamin dihapus saat keluar.
- Memproses aliran data langsung (live streams) Nginx dan syslog menggunakan skrip lanjutan `sed` dan `awk`.
- Menyuntikkan kegagalan pada skrip shell berupa unhandled errors, variabel tanpa kutip, dan interupsi SIGINT, mendiagnosisnya, dan memperbaikinya.

---

## 2. Langkah 1: Menginstal Utilitas Pemrosesan Teks dan Diagnostik

Masuk ke server `10.0.1.10` dan instal toolchain otomasi teks:

```bash
sudo apt-get update && sudo apt-get install -y gawk sed bsdmainutils shellcheck jq
```

### Memahami paket-paket yang diinstal

- `gawk`: Implementasi GNU dari bahasa pemindaian pola dan pemrosesan teks AWK.
- `sed`: Stream editor untuk memfilter dan mentransformasikan stream teks.
- `bsdmainutils`: Menyediakan alat pemformatan kolom termasuk `column` dan `hexdump`.
- `shellcheck`: Linter analisis statis untuk skrip shell yang mendeteksi jebakan sintaks, kesalahan pengutipan, dan masalah portabilitas POSIX.
- `jq`: Pemroses JSON command-line untuk mengkueri log terstruktur dan payload API REST.

---

## 3. Langkah 2: Templat Skrip Bash Defensif (/usr/local/bin/backup-sync.sh)

Buat skrip otomasi tingkat produksi yang menerapkan prinsip-prinsip pemrograman defensif:

```bash
sudo nano /usr/local/bin/backup-sync.sh
```

Masukkan konfigurasi dan kode berikut ke dalam file:

```bash
#!/usr/bin/env bash
# ==============================================================================
# /usr/local/bin/backup-sync.sh - Enterprise Defensive Automation Engine
# ==============================================================================

# Enable strict mode:
# -e: Exit immediately if a command exits with a non-zero status.
# -u: Treat unset variables as an error when substituting.
# -o pipefail: Pipeline returns the exit status of the last failing command.
set -euo pipefail

# Define operational constants
readonly SCRIPT_NAME="$(basename "$0")"
readonly WORK_DIR="$(mktemp -d "/tmp/${SCRIPT_NAME}.XXXXXX")"
readonly SOURCE_DIR="/etc"
readonly DEST_DIR="/var/backups/etc"

# Ensure cleanup occurs on ANY exit condition (SUCCESS, ERROR, SIGINT, SIGTERM)
cleanup() {
    local exit_code=$?
    echo "[INFO] Running cleanup routine. Removing temp directory: ${WORK_DIR}"
    rm -rf "${WORK_DIR}"
    exit "${exit_code}"
}
trap cleanup EXIT INT TERM

# Logging helper functions
log_info() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] [INFO] $*"
}

log_error() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] [ERROR] $*" >&2
}

# Main Execution Flow
log_info "Starting defensive backup pipeline for ${SOURCE_DIR}..."

# Check prerequisites
if [ ! -d "${SOURCE_DIR}" ]; then
    log_error "Source directory ${SOURCE_DIR} does not exist!"
    exit 1
fi

mkdir -p "${DEST_DIR}"

# Stage files into temporary working directory
readonly ARCHIVE_NAME="etc-backup-$(date +%Y%m%d_%H%M%S).tar.gz"
log_info "Compressing files to staging workspace: ${WORK_DIR}/${ARCHIVE_NAME}"
tar -czf "${WORK_DIR}/${ARCHIVE_NAME}" -C "${SOURCE_DIR}" .

# Move atomic archive to destination
log_info "Atomically syncing archive to destination: ${DEST_DIR}"
mv "${WORK_DIR}/${ARCHIVE_NAME}" "${DEST_DIR}/"

log_info "Defensive backup completed successfully."
exit 0
```

### Memahami konfigurasi yang baru saja dibuat baris demi baris

- `set -euo pipefail`:
  - `-e`: Menghentikan skrip seketika jika ada perintah yang menghasilkan status keluar bukan nol. Ini mencegah terjadinya rentetan kegagalan (cascaded failures) di mana skrip terus mencoba memproses data yang sebenarnya tidak pernah berhasil dibuat.
  - `-u`: Jika Anda mencoba mengakses variabel yang belum didefinisikan (misalnya `$DESTDIR` padahal yang didefinisikan adalah `$DEST_DIR`), bash akan berhenti dengan pesan kesalahan `unbound variable` daripada mengekspansinya menjadi string kosong. (String kosong dapat memicu bencana fatal seperti `rm -rf /${UNDEFINED_VAR}`).
  - `-o pipefail`: Biasanya, pipeline hanya mengembalikan status keluar dari perintah **terakhir** (`grep` atau `tail`), menyembunyikan kesalahan yang terjadi pada tahap awal. `pipefail` memastikan bahwa jika `tar` gagal sebelum datanya dialirkan ke `gzip`, seluruh pipeline akan keluar dengan status error.
- `readonly SCRIPT_NAME="$(basename "$0")"`: Menandai variabel sebagai hanya-baca (read-only), mencegah penimpaan nilai yang tidak disengaja.
- `mktemp -d "/tmp/${SCRIPT_NAME}.XXXXXX"`: Membuat direktori sementara yang dijamin unik dan tidak dapat ditebak di `/tmp`, mencegah serangan symlink race-condition.
- `trap cleanup EXIT INT TERM`: Mendaftarkan fungsi `cleanup` agar dieksekusi setiap kali skrip keluar, baik secara normal (`EXIT`), diinterupsi melalui Ctrl+C (`INT`), atau dimatikan oleh systemd (`TERM`).
- `local exit_code=$?`: Menangkap kode keluar pemicu tepat saat memasuki handler trap sehingga fungsi pembersihan dapat keluar dengan kode status yang sebenarnya.

Buat skrip dapat dieksekusi:

```bash
sudo chmod 750 /usr/local/bin/backup-sync.sh
```

Lakukan analisis linting pada skrip menggunakan `shellcheck`:

```bash
shellcheck /usr/local/bin/backup-sync.sh
```

Shellcheck memverifikasi apakah variabel diberi tanda kutip dengan benar, subshell ditutup secara tepat, dan tidak ada sintaks usang yang digunakan. Jika bersih, ia tidak akan menghasilkan output apa pun.

---

## 4. Langkah 3: Pemrosesan Stream dengan AWK dan Sed (/usr/local/bin/parse-weblog.sh)

Analisis log memerlukan pemfilteran file teks berukuran besar baris demi baris tanpa menghabiskan memori RAM sistem bergigabyte. `sed` berfungsi sebagai stream editor yang mengganti atau menghapus pola teks, sedangkan `awk` bertindak layaknya basis data relasional kolom yang memproses data berbasis record dan field.

Buat file simulasi Nginx access log di `/tmp/access.log`:

```bash
cat << 'EOF' > /tmp/access.log
10.0.1.50 - - [30/Nov/2026:10:00:01 +0700] "GET /index.html HTTP/1.1" 200 1024 "-" "Mozilla/5.0"
10.0.2.10 - - [30/Nov/2026:10:00:02 +0700] "GET /login HTTP/1.1" 401 512 "-" "curl/7.88.1"
10.0.1.50 - - [30/Nov/2026:10:00:03 +0700] "POST /api/v1/auth HTTP/1.1" 200 2048 "-" "Mozilla/5.0"
198.51.100.22 - - [30/Nov/2026:10:00:04 +0700] "GET /wp-login.php HTTP/1.1" 404 312 "-" "Scrapy/2.8"
198.51.100.22 - - [30/Nov/2026:10:00:05 +0700] "GET /phpmyadmin HTTP/1.1" 404 312 "-" "Scrapy/2.8"
10.0.2.11 - - [30/Nov/2026:10:00:06 +0700] "GET /status HTTP/1.1" 500 128 "-" "Prometheus/2.45"
EOF
```

Buat skrip agregasi log AWK tingkat produksi `/usr/local/bin/parse-weblog.sh`:

```bash
sudo nano /usr/local/bin/parse-weblog.sh
```

Masukkan skrip berikut ke dalam file:

```bash
#!/usr/bin/env bash
set -euo pipefail

LOG_FILE="${1:-/tmp/access.log}"

if [ ! -f "$LOG_FILE" ]; then
    echo "Usage: $0 <path-to-access.log>" >&2
    exit 1
fi

echo "======================================================================"
echo "WEB ACCESS LOG ANALYSIS REPORT: ${LOG_FILE}"
echo "======================================================================"

# 1. Total Requests by HTTP Status Code using AWK
echo "--- HTTP STATUS CODE DISTRIBUTION ---"
awk '{ status[$9]++ } END { for (code in status) printf "Status %s: %d requests\n", code, status[code] }' "$LOG_FILE" | sort -k2 -nr

# 2. Identify Suspicious IPs Generating 4xx Client Errors
echo ""
echo "--- SUSPICIOUS CLIENTS (4xx Errors) ---"
awk '$9 ~ /^4/ { ip[$1]++ } END { for (client in ip) if (ip[client] > 1) printf "IP %s generated %d failed requests\n", client, ip[client] }' "$LOG_FILE"

# 3. Calculate Total Bandwidth in Kilobytes
echo ""
echo "--- TOTAL BYTES TRANSFERRED ---"
awk '{ total_bytes += $10 } END { printf "Total Bandwidth: %.2f KiB (from %d requests)\n", total_bytes / 1024, NR }' "$LOG_FILE"
echo "======================================================================"
exit 0
```

### Memahami perintah AWK baris demi baris

- `awk '{ status[$9]++ } END { ... }'`:
  - Pemisah field default adalah spasi.
  - `$9` mewakili field ke-9 dalam format Nginx combined log (kode status HTTP, misalnya `200`, `404`).
  - `status[$9]++`: Menggunakan array asosiatif di mana kuncinya adalah kode status, menambahkan penghitung pada setiap kecocokan.
  - `END { ... }`: Blok yang dieksekusi setelah semua baris dalam file selesai dibaca. Melakukan perulangan pada kunci dan mencetak hasil yang diformat dengan `printf`.
- `awk '$9 ~ /^4/ { ... }'`:
  - `$9 ~ /^4/`: Pencocokan pola regex. Mencocokkan baris di mana field ke-9 dimulai dengan angka `4` (400 Bad Request, 401 Unauthorized, 404 Not Found).
- `awk '{ total_bytes += $10 } END { ... }'`:
  - `$10`: Mewakili field ke-10 (jumlah byte yang dikirim). Mengakumulasi jumlah byte ke dalam variabel `total_bytes`.
  - `NR`: Variabel bawaan AWK yang menyimpan total Number of Records (jumlah total baris) yang telah diproses.

Buat skrip dapat dieksekusi dan jalankan:

```bash
sudo chmod 750 /usr/local/bin/parse-weblog.sh
/usr/local/bin/parse-weblog.sh /tmp/access.log
```

Output yang diharapkan:
```
======================================================================
WEB ACCESS LOG ANALYSIS REPORT: /tmp/access.log
======================================================================
--- HTTP STATUS CODE DISTRIBUTION ---
Status 404: 2 requests
Status 200: 2 requests
Status 500: 1 requests
Status 401: 1 requests

--- SUSPICIOUS CLIENTS (4xx Errors) ---
IP 198.51.100.22 generated 2 failed requests

--- TOTAL BYTES TRANSFERRED ---
Total Bandwidth: 4.23 KiB (from 6 requests)
======================================================================
```

---

## 5. Langkah 4: Break It, Diagnose It, Fix It (Rekayasa Kegagalan)

---

### Skenario Kegagalan 1: Kesalahan Pipeline Tersembunyi Tanpa pipefail

**Kesalahan yang Disuntikkan:**  
Seorang engineer menulis skrip tanpa menyetel opsi `set -o pipefail`, lalu mencoba membaca file yang tidak ada, mengompresinya, dan memeriksa kode status keluar:

```bash
cat /nonexistent/file.txt | gzip > /tmp/backup.gz
echo "Pipeline exit code: $?"
```

**Gejala yang Teramati:**  
`cat` gagal dengan pesan `No such file or directory`, tetapi shell tetap mencetak:
```
cat: /nonexistent/file.txt: No such file or directory
Pipeline exit code: 0
```
Skrip menganggap proses pencadangan berhasil!

**Prosedur Diagnostik:**  
1. Pahami perilaku standar POSIX shell: Status keluar dari sebuah pipeline ditentukan semata-mata oleh perintah **terakhir** dalam urutan tersebut (`gzip`). Karena `gzip` berhasil mengompresi stream kosong dan keluar dengan kode `0`, status keseluruhan dilaporkan sebagai `0`.

**Solusi:**  
Aktifkan opsi `pipefail`:

```bash
set -o pipefail
cat /nonexistent/file.txt | gzip > /tmp/backup.gz
echo "Pipeline exit code: $?"
```

Output:
```
cat: /nonexistent/file.txt: No such file or directory
Pipeline exit code: 1
```
Kegagalan langsung terdeteksi seketika.

---

### Skenario Kegagalan 2: Pemisahan Kata pada Variabel Tanpa Tanda Kutip Memotong Nama File

**Kesalahan yang Disuntikkan:**  
Sebuah skrip memproses nama file yang mengandung karakter spasi tanpa tanda kutip ganda:

```bash
TARGET_FILE="my production notes.txt"
touch "$TARGET_FILE"
rm -f $TARGET_FILE
```

**Gejala yang Teramati:**  
Alih-alih menghapus file `"my production notes.txt"`, perintah `rm` menerima tiga argumen terpisah: `my`, `production`, dan `notes.txt`. Jika kebetulan ada file dengan nama-nama tersebut, file tersebut akan terhapus, sedangkan file target yang sebenarnya tetap tidak tersentuh.

**Prosedur Diagnostik:**  
1. Jalankan `shellcheck` pada skrip:
   ```bash
   shellcheck -s bash - <<< 'rm -f $TARGET_FILE'
   ```
   Output:
   ```
   In - line 1:
   rm -f $TARGET_FILE
         ^----------^ SC2086 (info): Double quote to prevent globbing and word splitting.
   ```

**Solusi:**  
Selalu gunakan tanda kutip ganda pada variabel saat melakukan ekspansi:

```bash
rm -f "$TARGET_FILE"
```

---

## 6. Langkah 5: Tantangan Penguasaan Praktis & Kriteria Penerimaan

Tulis skrip pemindai keamanan produksi `/usr/local/bin/scan-failed-logins.sh`:

1. **Persyaratan:**
   - Wajib mengaktifkan opsi ketat `set -euo pipefail`.
   - Membaca kegagalan otentikasi dari `/var/log/auth.log` (atau simulasi file yang setara).
   - Menggunakan `sed` dan `awk` untuk mengekstrak alamat IP yang mencoba serangan brute-force login SSH (`Failed password for invalid user ... from <IP> port ...`).
   - Jika ada IP yang memiliki lebih dari 5 upaya gagal, cetak peringatan: `ALERT: Block IP <IP> (Attempts: <count>)`.
   - Menjamin file sementara dihapus secara bersih melalui `trap`.
   - Lolos uji linter `shellcheck` dengan nol peringatan.

### Implementasi Skrip

```bash
sudo nano /usr/local/bin/scan-failed-logins.sh
```

Masukkan skrip berikut ke dalam file:

```bash
#!/usr/bin/env bash
set -euo pipefail

readonly LOG_SOURCE="${1:-/var/log/auth.log}"
readonly TMP_DIR="$(mktemp -d /tmp/scan-logins.XXXXXX)"

cleanup() {
    rm -rf "$TMP_DIR"
}
trap cleanup EXIT INT TERM

if [ ! -f "$LOG_SOURCE" ]; then
    echo "Log file $LOG_SOURCE not found!" >&2
    exit 1
fi

echo "[$(date)] Scanning $LOG_SOURCE for brute-force SSH attempts..."

# Filter and aggregate failed logins using awk
awk '
/Failed password/ {
    for (i=1; i<=NF; i++) {
        if ($i == "from") {
            ip = $(i+1)
            attempts[ip]++
            break
        }
    }
}
END {
    found = 0
    for (ip in attempts) {
        if (attempts[ip] >= 5) {
            printf "ALERT: Block IP %s (Attempts: %d)\n", ip, attempts[ip]
            found = 1
        }
    }
    if (found == 0) {
        print "No brute-force attackers detected above threshold."
    }
}' "$LOG_SOURCE"

exit 0
```

Buat skrip dapat dieksekusi:

```bash
sudo chmod 750 /usr/local/bin/scan-failed-logins.sh
```

Lakukan verifikasi linting dengan `shellcheck`:

```bash
shellcheck /usr/local/bin/scan-failed-logins.sh
```

Jalankan pengujian verifikasi:

```bash
/usr/local/bin/scan-failed-logins.sh /dev/null && echo "Exit status: $?"
```

Output:
```
No brute-force attackers detected above threshold.
Exit status: 0
```
