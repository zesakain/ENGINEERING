---
i18n:
  source: foundation/stage-03-computational-thinking-and-programming.md
  source_hash: 89b3f9636e2d
  status: translated
---

# Tahap 3: Pemikiran dan Pemrograman Komputasi

> **Target Audiens**: Pemula mutlak yang telah menyelesaikan Tahap 0–2 (dasar-dasar arsitektur komputer, konsep sistem operasi, dan navigasi shell dasar) dan siap mempelajari cara berpikir secara algoritmik, menulis program Python 3, mengotomatisasi tugas di Bash, memproses teks, dan berinteraksi dengan file dan proses OS.
>
> **Jembatan Domain**:
> - [Domain A3: C, Kompilasi & ELF](../subjects/computer-science/a3-c-and-elf.md) (pemrograman sistem terkompilasi, tata letak memori, dan binari)
> - [Domain G1: Bash & Pemrosesan Teks](../subjects/automation/g1-bash-and-text-processing.md) (skrip shell produksi, saluran pipa, `awk`/`sed`, dan otomatisasi)

---

## Cara Kerja Tahap Ini: Urutan Pemula 14 Langkah

Pemrograman bukan tentang menghafal sintaksis—ini tentang **memecah masalah manusia yang ambigu menjadi instruksi langkah demi langkah yang tidak ambigu** yang dapat dijalankan oleh mesin secara deterministik. Tahap ini mengikuti urutan progresif 14 langkah:

1. **Langkah 1**: Mengapa Program Ada & Pemikiran Komputasi (Dekomposisi, Pengenalan Pola, Abstraksi)
2. **Langkah 2**: Algoritma, Diagram Alir & Kode Pseudo
3. **Langkah 3**: Variabel, Memori & Tipe Data
4. **Langkah 4**: Logika Boolean & Percabangan Bersyarat (`if` / `elif` / `else`)
5. **Langkah 5**: Iterasi & Loop (`for`, `while`, `break`, `continue`)
6. **Langkah 6**: Fungsi, Cakupan & Modularitas
7. **Langkah 7**: Struktur Data Inti (Daftar, Tupel, Kamus, Kumpulan)
8. **Langkah 8**: Penanganan Kesalahan, Pengecualian & Pemikiran Defensif
9. **Langkah 9**: Latihan Python 3 (Menulis, Menjalankan & Men-debug Skrip)
10. **Langkah 10**: Dasar-Dasar Bash (Variabel, Kutipan, Kode Keluar & Alur Kontrol)
11. **Langkah 11**: Pipa, Pengalihan & Pemrosesan Teks (`grep`, `cut`, `sort`, `uniq`, `sed`, `awk`)
12. **Langkah 12**: Ekspresi Reguler (Mencocokkan Pola dengan Aman & Tepat)
13. **Langkah 13**: File, Aliran & Interaksi Proses (Python + OS)
14. **Langkah 14**: Proyek Mini Capstone & Pemeriksaan Verifikasi

---

## Langkah 1: Mengapa Ada Program & Pemikiran Komputasi

### Intuisi Bahasa Biasa
CPU komputer cepat, patuh, dan sepenuhnya literal. Ia tidak dapat "mengerti maksud Anda". **Pemikiran komputasional** adalah keterampilan menerjemahkan tugas dunia nyata yang berantakan menjadi aturan pasti yang dapat diikuti mesin tanpa perlu menebak-nebak.

### Empat Pilar Pemikiran Komputasi
1. **Dekomposisi**: Memecah masalah besar menjadi sub-masalah kecil yang dapat dikelola.
   - *Contoh*: "Pantau server web" diuraikan menjadi: (a) memeriksa apakah port 443 merespons, (b) mengukur waktu respons, (c) mencatat hasilnya dengan stempel waktu, (d) memperingatkan jika gagal 3 kali berturut-turut.
2. **Pengenalan Pola**: Menemukan kesamaan di seluruh submasalah sehingga Anda tidak memecahkan masalah yang sama dua kali.
   - *Contoh*: Pengecekan port 80, port 443, dan port 22 semuanya mengikuti pola yang sama: `connect(host, port) -> success/fail`.
3. **Abstraksi**: Menyembunyikan detail yang tidak relevan sehingga Anda dapat fokus pada hal yang penting saat ini.
   - *Contoh*: Saat memeriksa apakah suatu file ada, Anda tidak perlu memikirkan sinyal listrik SATA atau bitmap inode ext4; Anda bertanya pada OS: `does_file_exist("/etc/hosts")`.
4. **Desain Algoritma**: Menulis urutan langkah yang eksplisit dan berurutan yang diakhiri dengan jawaban yang benar.

---

## Langkah 2: Algoritma, Diagram Alir & Kode Pseudo

**Algoritma** adalah rangkaian langkah yang terbatas dan tidak ambigu yang mengubah **input** menjadi **output**.

### Berpikir Visual dengan Diagram Alir
Sebelum mengetik kode, teknisi sering kali membuat sketsa diagram alur untuk memverifikasi jalur logika—terutama kasus edge:

```mermaid
flowchart TD
    A(["Start"]) --> B["Read disk_usage_percent"]
    B --> C{"disk_usage_percent >= 90?"}
    C -- "Yes" --> D["Print CRITICAL alert"]
    C -- "No" --> E{"disk_usage_percent >= 75?"}
    E -- "Yes" --> F["Print WARNING alert"]
    E -- "No" --> G["Print OK"]
    D --> H(["End"])
    F --> H
    G --> H
```


### Pseudocode: Berpikir Tanpa Kebisingan Sintaks
**Pseudocode** terlihat seperti bahasa Inggris terstruktur. Tidak ada kompiler untuk pseudocode; itu ada untuk *manusia* untuk memverifikasi logika:

```text
FUNCTION check_disk(usage_percent):
    IF usage_percent < 0 OR usage_percent > 100:
        RETURN "INVALID INPUT"
    IF usage_percent >= 90:
        RETURN "CRITICAL"
    ELSE IF usage_percent >= 75:
        RETURN "WARNING"
    ELSE:
        RETURN "OK"
```


> **Kebiasaan Teknik**: Selalu uji pseudocode Anda secara mental dengan **nilai batas** (`-1`, `0`, `74`, `75`, `89`, `90`, `100`, `101`) sebelum menulis kode sebenarnya. Sebagian besar bug produksi hidup di batas (`>` vs `>=`).

---

## Langkah 3: Variabel, Memori & Tipe Data

### Apa itu Variabel?
**Variabel** adalah label bernama yang melekat pada nilai yang disimpan dalam memori (RAM). Di Python, anggaplah variabel sebagai catatan tempel yang dilampirkan ke objek di memori.

### Tipe Data Dasar
Setiap nilai memiliki **tipe**, yang menentukan operasi apa yang sah di dalamnya:

| Ketik | Nama Piton | Contoh | Apa yang Diwakilinya | Kesalahan Umum |
| :--- | :--- | :--- | :--- | :--- |
| **Bilangan Bulat** | `int` | `0`, `42`, `-7`, `65535` | Bilangan bulat (port, PID, jumlah) | Membagi dua int dengan `/` menghasilkan `float` dengan Python 3 (`5 / 2 == 2.5`) |
| **Titik Mengambang** | `float` | `3.14`, `0.01`, `-9.8` | Bilangan real dengan desimal (beban CPU, latensi) | Ketidakakuratan pembulatan biner (tepatnya `0.1 + 0.2 != 0.3`) |
| **Tali** | `str` | `"eth0"`, `'192.168.1.1'` | Teks (nama host, jalur file, baris log) | `"10" + "20"` adalah `"1020"` (rangkaian), BUKAN `30` |
| **Boolean** | `bool` | `True`, `False` | Nilai kebenaran logis | Peka huruf besar-kecil dengan Python (`True`, bukan `true`) |
| **Tidak ada** | `NoneType` | `None` | Tidak adanya nilai secara eksplisit | Memanggil metode pada `None` memunculkan `AttributeError` |

```python
hostname = "web-01"       # str
ssh_port = 22             # int
load_avg = 1.45           # float
is_healthy = True         # bool

# Type conversion (explicit casting)
port_text = str(ssh_port)       # "22"
user_port = int("8080")         # 8080
```


---

## Langkah 4: Logika Boolean & Percabangan Bersyarat

Program mengambil keputusan menggunakan **ekspresi Boolean**—pernyataan yang bernilai `True` atau `False`.

### Perbandingan & Operator Logika
- **Perbandingan**: `==` (sama), `!=` (tidak sama), `<`, `<=`, `>`, `>=`
  - *Peringatan*: `=` adalah **tugas** (`x = 5`); `==` adalah **perbandingan** (`x == 5`).
- **Kombinator logis**:
  - `and`: `True` hanya jika **kedua sisi** adalah `True`
  - `or`: `True` jika **setidaknya satu** sisinya adalah `True`
  - `not`: Membalik `True` ke `False` dan sebaliknya

### Bercabang dengan Python
Python menggunakan **lekukan (4 spasi)** untuk menentukan baris mana yang termasuk dalam cabang:

```python
cpu_percent = 85
memory_percent = 92

if cpu_percent > 90 and memory_percent > 90:
    print("CRITICAL: Both CPU and RAM exhausted")
elif cpu_percent > 90 or memory_percent > 90:
    print("WARNING: One resource is critically high")
else:
    print("OK: Resources within normal bounds")
```


---

## Langkah 5: Iterasi & Perulangan

Loop memungkinkan program mengulangi suatu tindakan tanpa menduplikasi kode.

### `for` Loop (Urutan / Hitungan Diketahui)
Gunakan `for` saat melakukan iterasi pada koleksi atau rentang tetap:

```python
servers = ["web-01", "web-02", "db-01"]
for server in servers:
    print(f"Checking health of {server}...")

# Counting 1 to 5 (range stops BEFORE the second argument)
for attempt in range(1, 6):
    print(f"Connection attempt {attempt}")
```


### `while` Loop (Berbasis Kondisi)
Gunakan `while` jika Anda tidak mengetahui sebelumnya berapa banyak iterasi yang diperlukan:

```python
retries = 0
connected = False

while not connected and retries < 3:
    retries += 1
    print(f"Retry #{retries}")
    # Simulate success on 2nd try
    if retries == 2:
        connected = True
```


### Kontrol Lingkaran: `break` dan `continue`
- `break`: Segera keluar dari loop.
- `continue`: Melewati sisa iterasi saat ini dan melompat ke iterasi berikutnya.

> **Bahaya Loop Tak Terbatas**: Selalu pastikan kondisi loop `while` pada akhirnya bisa menjadi `False` (atau memiliki penjaga `break` / max-retry).

---

## Langkah 6: Fungsi, Ruang Lingkup & Modularitas

**fungsi** adalah blok kode bernama yang dapat digunakan kembali yang mengambil **parameter** (input), melakukan pekerjaan, dan secara opsional mengembalikan **hasil** (`return`).

```python
def is_valid_port(port):
    """Return True if port is in valid TCP/UDP range 1..65535."""
    return isinstance(port, int) and 1 <= port <= 65535

print(is_valid_port(443))    # True
print(is_valid_port(70000))  # False
```


### Cakupan Variabel
- **Cakupan lokal**: Variabel yang dibuat di dalam suatu fungsi hanya ada *saat fungsi tersebut berjalan. Mereka menghilang ketika fungsinya kembali.
- **Cakupan global**: Variabel yang ditentukan di tingkat atas skrip. Mengandalkan variabel global di dalam fungsi membuat kode menjadi rapuh dan sulit untuk diuji—lebih memilih meneruskan parameter dan mengembalikan nilai.

---

## Langkah 7: Struktur Data Inti

Memilih struktur data yang tepat membuat program menjadi bersih dan cepat:

| Struktur | Sintaks | Dipesan? | Yg mungkin berubah? | Duplikat? | Kasus Penggunaan Terbaik |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Daftar** | `["a", "b"]` | Ya | Ya | Ya | Urutan item yang diurutkan (baris log, daftar server) |
| **Tupel** | `("10.0.0.1", 22)` | Ya | **Tidak** | Ya | Memperbaiki catatan yang tidak boleh berubah (host, pasangan port) |
| **Kamus** | `{"eth0": "up"}` | Perintah penyisipan | Ya | Kunci: Tidak | Pencarian nilai kunci (nama host -> IP, pengaturan konfigurasi) |
| **Setel** | `{"22", "80", "443"}` | Tidak | Ya | **Tidak** | Keanggotaan unik & matematika yang ditetapkan (IP unik, port terbuka) |

```python
# Dictionary example: mapping service names to ports
service_ports = {
    "ssh": 22,
    "http": 80,
    "https": 443,
}

# Safe lookup with .get() avoids KeyError if key is missing
dns_port = service_ports.get("dns", 53)

# Set example: deduplicating IP addresses from a log
raw_ips = ["10.0.0.5", "10.0.0.8", "10.0.0.5", "10.0.0.9"]
unique_ips = set(raw_ips)  # {"10.0.0.5", "10.0.0.8", "10.0.0.9"}
```


---

## Langkah 8: Penanganan Kesalahan & Pemikiran Defensif

Sistem nyata gagal: file hilang, waktu jaringan habis, pengguna mengetik `"abc"` alih-alih `"22"`. **Pemrograman defensif** mengantisipasi kegagalan, bukannya mengalami error dengan penelusuran balik yang buruk.

### `try` / `except` / `finally`

```python
raw_input_port = "not_a_number"

try:
    port = int(raw_input_port)
except ValueError as err:
    print(f"Invalid port number: {err}")
    port = 8080
finally:
    print(f"Using port: {port}")
```


**Aturan Emas Penanganan Kesalahan**:
1. Tangkap pengecualian **spesifik** (`ValueError`, `FileNotFoundError`, `PermissionError`), jangan pernah `except:` yang menyembunyikan bug seperti `KeyboardInterrupt` atau kesalahan ketik.
2. Gagal secara besar-besaran dengan konteks yang jelas (apa yang gagal, pada file/host yang mana, dan mengapa) daripada mengabaikan kesalahan secara diam-diam.

---

## Langkah 9: Latihan Python 3 (Menulis, Menjalankan & Debugging)

### Menjalankan Skrip Python
1. Buat file `check_ports.py`.
2. Secara opsional tambahkan **shebang** pada baris 1 (`#!/usr/bin/env python3`) dan membuatnya dapat dieksekusi (`chmod +x check_ports.py`).
3. Jalankan dengan `python3 check_ports.py`.

### Pola Pikir Debug
Ketika suatu program berperilaku buruk:
1. **Baca penelusuran balik dari bawah ke atas**: Intinya memberikan jenis dan pesan pengecualian yang tepat; baris di atasnya menunjukkan file dan nomor baris yang tepat.
2. **Periksa status**: Cetak variabel dengan `print(f"DEBUG var={var!r}")` (`!r` menampilkan tanda kutip di sekitar string dan menampilkan spasi tersembunyi atau baris baru).
3. **Isolate**: Uji fungsi-fungsi kecil di Python REPL interaktif (`python3`) sebelum menyatukannya.

---

## Langkah 10: Dasar-Dasar Bash

Meskipun Python ideal untuk logika kompleks dan struktur data, **Bash** adalah bahasa perekat asli administrasi Linux.

### Aturan Bash Penting untuk Pemula
1. **Spasi di sekitar `=` dilarang** dalam penetapan variabel:
   - Benar: `HOST="web-01"`
   - Rusak: `HOST = "web-01"` (Bash mencoba menjalankan perintah bernama `HOST`!)
2. **Selalu kutip ganda ekspansi variabel** (`"$VAR"`):
   - `$FILE` yang tidak diberi tanda kutip rusak jika nama file mengandung spasi (`my report.txt`).
3. **Kode keluar (`$?`)**:
   - Setiap perintah mengembalikan bilangan bulat `0` (berhasil) ke `255` (gagal).
   - `0` berarti **benar/sukses** dalam pernyataan Bash `if`!

```bash
#!/usr/bin/env bash
set -euo pipefail   # Exit on error, undefined var, or pipe failure

TARGET_DIR="/var/log"

if [[ -d "$TARGET_DIR" ]]; then
    echo "Directory exists: $TARGET_DIR"
else
    echo "ERROR: Missing $TARGET_DIR" >&2
    exit 1
fi
```


---

## Langkah 11: Pipa, Pengalihan & Pemrosesan Teks

Alat Unix mengikuti filosofi yang kuat: **menulis program yang melakukan satu hal dengan baik dan bekerja sama melalui aliran teks**.

### Aliran Standar
- `0` (`stdin`): Input standar (keyboard atau input pipa)
- `1` (`stdout`): Output standar (hasil normal)
- `2` (`stderr`): Kesalahan standar (pesan kesalahan)

### Pengalihan & Pipa
- `cmd > file`: Timpa `file` dengan `stdout`.
- `cmd >> file`: Tambahkan `stdout` ke `file`.
- `cmd 2> err.log`: Alihkan `stderr` ke `err.log`.
- `cmd1 | cmd2`: Hubungkan `stdout` dari `cmd1` langsung ke `stdin` dari `cmd2`.

### Alat Pipeline Pemrosesan Teks Penting
| Alat | Tujuan | Contoh Singkat |
| :--- | :--- | :--- |
| `grep` | Filter garis yang cocok dengan suatu pola | `grep -i "error" /var/log/syslog` |
| `cut` | Ekstrak kolom dengan pembatas | `cut -d: -f1 /etc/passwd` |
| `sort` | Urutkan baris berdasarkan abjad atau numerik (`-n`) | `sort -n numbers.txt` |
| `uniq` | Perkecil garis duplikat yang berdekatan (jumlah `-c`) | `sort ips.txt \| uniq -c \| sort -nr` |
| `sed` | Editor aliran (temukan/ganti teks) | `sed 's/http:/https:/g' urls.txt` |
| `awk` | Pemindaian & pelaporan pola berbasis lapangan | `awk '{print $1, $9}' access.log` |

> **Langkah Selanjutnya**: Perdalam penguasaan Anda terhadap alat-alat ini di [Domain G1: Bash & Pemrosesan Teks](../subjects/automation/g1-bash-and-text-processing.md).

---

## Langkah 12: Ekspresi Reguler (Regex)

**Ekspresi reguler** adalah bahasa mini ringkas untuk mendeskripsikan pola teks—sangat diperlukan untuk analisis log, validasi masukan, dan penguraian konfigurasi.

### Blok Penyusun Regex Inti
| Tanda | Arti | Contoh | Cocok |
| :--- | :--- | :--- | :--- |
| `.` | Karakter tunggal apa pun (kecuali baris baru) | `a.c` | `abc`, `a1c`, `a-c` |
| `^` / `$` | Awal / Akhir baris | `^ERROR` | Baris dimulai dengan `ERROR` |
| `*` | 0 atau lebih dari | sebelumnya `ab*c` | `ac`, `abc`, `abbc` |
| `+` | 1 atau lebih dari sebelumnya (regex diperpanjang) | `ab+c` | `abc`, `abbc` (bukan `ac`) |
| `?` | 0 atau 1 dari sebelumnya (opsional) | `https?` | `http`, `https` |
| `[0-9]` | Kelas karakter (digit apa saja) | `[0-9]+` | `42`, `2026` |
| `\` | Keluar dari karakter khusus literal | `192\.168\.1\.1` | IP Tepat (bukan `192x168y1z1`) |

```bash
# Extended regex (-E) in grep: find lines with IPv4-like patterns
grep -E '[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}' /var/log/auth.log
```

```python
import re

line = "Failed password for invalid user admin from 192.168.50.14 port 54322"
match = re.search(r"from (\d+\.\d+\.\d+\.\d+) port (\d+)", line)
if match:
    ip, port = match.group(1), match.group(2)
    print(f"Attacker IP={ip}, Source Port={port}")
```


---

## Langkah 13: File, Aliran & Interaksi Proses

Program berinteraksi dengan sistem operasi dengan membuka file dan memunculkan proses anak.

### Penanganan File Aman dengan Python (Pernyataan `with`)
Selalu gunakan blok `with` sehingga deskriptor file OS ditutup secara otomatis—bahkan jika terjadi kesalahan:

```python
from pathlib import Path

log_path = Path("/var/log/syslog")
if log_path.exists():
    with log_path.open("r", encoding="utf-8", errors="replace") as f:
        for line_num, line in enumerate(f, start=1):
            if "CRITICAL" in line:
                print(f"Line {line_num}: {line.strip()}")
```


### Menjalankan Perintah OS Eksternal dengan Aman (`subprocess`)
Dengan Python, gunakan `subprocess.run()` dengan **daftar argumen** (jangan pernah `shell=True` dengan masukan tidak tepercaya, yang menyebabkan injeksi perintah):

```python
import subprocess

result = subprocess.run(
    ["uname", "-a"],
    capture_output=True,
    text=True,
    check=False,
)
print("Exit code:", result.returncode)
print("Output:", result.stdout.strip())
```


---

## Langkah 14: Proyek Mini Capstone & Pemeriksaan Kesiapan

### Proyek Mini: Penganalisis Ringkasan Log
Tulis skrip Python 3 `log_summary.py` yang:
1. Membaca contoh file log web/auth baris demi baris.
2. Menggunakan ekspresi reguler untuk mengekstrak alamat IPv4.
3. Menghitung kemunculan setiap IP menggunakan `dict`.
4. Mencetak 5 IP paling sering yang diurutkan dari jumlah tertinggi hingga terendah.
5. Menangani `FileNotFoundError` dengan bersih dengan kode keluar bukan nol (`sys.exit(1)`).

### Daftar Periksa Keluar Tahap 3
Sebelum berpindah ke Tahap 4 atau Domain A3/G1, konfirmasikan bahwa Anda dapat:
- [ ] Gambarlah diagram alur dan tulis kodesemu untuk masalah keputusan multi-cabang.
- [ ] Jelaskan perbedaan antara `int`, `str`, `bool`, `list`, `dict`, dan `set`.
- [ ] Tulis skrip Python 3 menggunakan fungsi, loop, `try/except`, dan `with open(...)`.
- [ ] Tulis skrip Bash menggunakan `set -euo pipefail`, variabel yang dikutip, `if`, dan kode keluar.
- [ ] Rantai `grep | awk | sort | uniq -c` untuk meringkas file log terstruktur.

---

## Kemana Tujuan Selanjutnya
- **Pemrograman & Memori Sistem**: [Domain A3: C, Kompilasi & ELF](../subjects/computer-science/a3-c-and-elf.md)
- **Produksi Shell & Otomatisasi**: [Domain G1: Bash & Pemrosesan Teks](../subjects/automation/g1-bash-and-text-processing.md)
- **Tahap Fondasi Berikutnya**: [Tahap 4: Fondasi Jaringan](stage-04-networking-foundations.md)
