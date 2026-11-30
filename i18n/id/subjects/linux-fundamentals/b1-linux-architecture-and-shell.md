---
i18n:
  source: subjects/linux-fundamentals/b1-linux-architecture-and-shell.md
  source_hash: c69f883c8d4a
  status: translated
---

# B1: Arsitektur Linux, Hirarki Filesystem, dan Internal Shell

**Domain:** B — Dasar-dasar Linux & Internal Kernel  
**Status:** Complete  
**Prasyarat:** Navigasi terminal dasar, pengeditan file dengan nano/vim.

---

## 1. Tantangan Rekayasa: Orkestrasi Sistem melalui Shell dan Antarmuka Kernel

Dalam lingkungan operasi infrastruktur, para engineer tidak berinteraksi dengan server melalui jendela desktop grafis. Server berjalan secara headless di rak server jarak jauh atau hypervisor cloud. Ketika server melakukan booting, menjalankan layanan latar belakang, memproses permintaan, atau mengalami gangguan (outage), administrator sistem berinteraksi dengan kernel sistem operasi hampir seluruhnya melalui **command shell** (`bash`) yang berjalan di dalam sesi pseudo-terminal (`pty`) melalui SSH.

Tanpa memahami bagaimana shell mengeksekusi perintah, bagaimana proses mewarisi variabel lingkungan (environment variables), bagaimana aliran input dan output terhubung, serta di mana file ditempatkan menurut Filesystem Hierarchy Standard (FHS), seorang operator akan bekerja dalam kebutaan total. Variabel yang tidak diberi tanda kutip secara ceroboh dapat menghapus database produksi, path pencarian yang hilang pada `$PATH` dapat menyebabkan layanan otomatis gagal berjalan, dan penanganan kode keluar (exit code) yang buruk dalam skrip deployment dapat salah menandai sistem yang rusak sebagai sistem yang sehat.

Misi operasional kita dalam modul ini:
- Mengonfigurasi lingkungan shell yang terstandarisasi dan deterministik pada server Debian 12 di `10.0.1.10`.
- Memahami dan mengonfigurasi file inisialisasi shell tingkat sistem dan tingkat pengguna (`/etc/profile`, `/etc/bash.bashrc`, `~/.bashrc`, dan `~/.bash_profile`).
- Menguasai eksekusi proses Linux: bagaimana `bash` mem-parsing input, mengekspansi variabel, melakukan fork proses anak, menetapkan pengalihan (redirection) dengan file descriptor (`0`, `1`, `2`), dan menangani kode keluar (`$?`).
- Memeriksa dan menavigasi Filesystem Hierarchy Standard (FHS) dari filesystem virtual kernel (`/proc`, `/sys`, `/dev`) ke konfigurasi (`/etc`), status volatile runtime (`/run`), dan data persisten (`/var`).
- Membangun dan mengeksekusi pipeline shell yang ketat dengan penanganan kesalahan terstruktur (`set -euo pipefail`).
- Menyuntikkan kegagalan pada konfigurasi shell dan skrip, mendiagnosis kerusakan standard stream dan variabel, serta memperbaikinya.

---

## 2. Langkah 1: Memeriksa Arsitektur Sistem dan Utilitas Esensial Shell

Masuk ke server `10.0.1.10` dan verifikasi arsitektur kernel Linux, biner shell userspace, dan path utilitas inti:

```bash
uname -a && which bash && echo $SHELL
```

### Memahami perintah dan flag

- `uname`: Menanyai kernel melalui system call `uname()` untuk melaporkan arsitektur mesin dan versi kernel.
  - `-a` (`--all`): Mencetak semua atribut kernel yang tersedia secara berurutan: nama kernel (`Linux`), hostname node jaringan (`server`), versi rilis kernel (misalnya `6.1.0-28-amd64`), tanggal pembuatan, arsitektur perangkat keras (`x86_64`), dan sistem operasi GNU/Linux.
- `&&`: Operator kontrol logika AND. Perintah berikutnya dieksekusi jika dan hanya jika perintah sebelumnya menghasilkan status keluar `0` (berhasil).
- `which bash`: Mencari daftar direktori yang dipisahkan tanda titik dua pada variabel lingkungan `$PATH` untuk menemukan file executable bernama `bash` dan mencetak path absolutnya (biasanya `/usr/bin/bash` atau `/bin/bash`).
- `echo $SHELL`: Mengevaluasi variabel lingkungan `$SHELL`, yang menyimpan default login shell pengguna yang ditentukan dalam `/etc/passwd`.

Sekarang instal utilitas diagnostik yang digunakan untuk memeriksa eksekusi proses dan lingkungan terminal:

```bash
sudo apt-get update && sudo apt-get install -y procps file strace lsof tree
```

### Memahami paket-paket yang diinstal

- `procps`: Menyediakan utilitas pemantauan sistem penting termasuk `ps`, `top`, `vmstat`, `w`, `kill`, dan `sysctl`.
- `file`: Menentukan tipe file dengan memeriksa magic numbers di header file daripada mengandalkan ekstensi nama file.
- `strace`: Tracer diagnostik yang mencegat dan mencatat system call yang dilakukan oleh proses serta sinyal yang diterimanya.
- `lsof`: Menampilkan file descriptor terbuka yang dimiliki oleh proses aktif di seluruh VFS.
- `tree`: Menampilkan pohon direktori dalam hierarki visual dengan indentasi kedalaman.

---

## 3. Langkah 2: Mengonfigurasi Lingkungan Shell Pengguna (~/.bashrc)

Ketika interactive non-login shell dimulai (misalnya saat membuka subshell atau menjalankan perintah di dalam terminal multiplexer seperti `tmux`), `bash` membaca dan mengeksekusi perintah dari file `~/.bashrc`.

Buka file `~/.bashrc` di editor teks Anda:

```bash
nano ~/.bashrc
```

Tambahkan blok konfigurasi produksi berikut ke bagian akhir file:

```bash
# ==============================================================================
# Production Shell Safety and Environment Configuration
# ==============================================================================

# Prevent accidental overwrites of existing files when using stdout redirection (>)
set -o noclobber

# Set default file creation mask: user=rwx, group=r-x, other=---
umask 027

# Define standard terminal editor and pager
export EDITOR="nano"
export VISUAL="nano"
export PAGER="less"

# Configure command history limits and formatting
export HISTSIZE=10000
export HISTFILESIZE=20000
export HISTCONTROL=ignoredups:erasedups
export HISTTIMEFORMAT="%Y-%m-%d %H:%M:%S "

# Ensure standard local administrative paths are in PATH
export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"

# Standard informative shell prompt: [user@hostname:current_directory]$
export PS1='\[\e[01;32m\]\u@\h\[\e[00m\]:\[\e[01;34m\]\w\[\e[00m\]\$ '

# Aliases for safety and visibility
alias rm='rm -i'
alias cp='cp -i'
alias mv='mv -i'
alias ls='ls --color=auto -F'
alias ll='ls -la --color=auto -F'
```

### Memahami konfigurasi yang baru saja dibuat baris demi baris

- `set -o noclobber`: Opsi shell builtin. Jika diaktifkan, bash menolak untuk menimpa file reguler yang sudah ada saat menggunakan operator pengalihan standar `>`. Untuk sengaja menimpa file ketika noclobber aktif, Anda harus menggunakan sintaks penggantian `>|`. Ini mencegah kesalahan ketik administratif fatal seperti `cat output > /etc/resolv.conf` ketika sebenarnya bermaksud menambahkan (append).
- `umask 027`: Mengonfigurasi mask pembuatan mode file proses. Mask menentukan izin yang **tidak** boleh diberikan ketika file atau direktori baru dibuat.
  - Izin dasar untuk file baru adalah `0666` (`rw-rw-rw-`). Mengurangkan mask `0027` menghasilkan `0640` (`-rw-r-----`), artinya pemilik memiliki baca/tulis, grup utama memiliki baca, dan pengguna lain memiliki nol akses.
  - Izin dasar untuk direktori baru adalah `0777` (`rwxrwxrwx`). Mengurangkan mask `0027` menghasilkan `0750` (`drwxr-x---`), artinya pihak lain tidak dapat membaca, menulis, atau memasuki direktori tersebut.
- `export EDITOR="nano"` dan `export VISUAL="nano"`: Menetapkan variabel lingkungan standar yang diperiksa oleh utilitas seperti `crontab -e`, `visudo`, dan `git commit`. Kata kunci `export` menandai variabel agar diekspor ke lingkungan semua proses anak berikutnya yang di-spawn oleh shell.
- `export PAGER="less"`: Menginstruksikan program yang menampilkan teks multi-halaman (seperti `man` dan `systemctl status`) untuk mengalirkan output melalui `less` daripada `more` atau output mentah.
- `export HISTSIZE=10000`: Jumlah perintah yang diingat di buffer memori shell yang sedang berjalan.
- `export HISTFILESIZE=20000`: Jumlah baris riwayat perintah maksimum yang dipertahankan di dalam file disk persisten `~/.bash_history`.
- `export HISTCONTROL=ignoredups:erasedups`: Mengontrol deduplikasi riwayat perintah. `ignoredups` mencegah baris yang cocok dengan entri riwayat sebelumnya disimpan kembali. `erasedups` menyebabkan setiap baris sebelumnya yang cocok dengan baris saat ini dihapus dari daftar riwayat sebelum menyimpan.
- `export HISTTIMEFORMAT="%Y-%m-%d %H:%M:%S "`: Memberi stempel waktu ISO 8601 pada setiap entri riwayat, penting untuk audit keamanan pasca-insiden.
- `export PATH="..."`: Menentukan daftar direktori yang dipisahkan titik dua yang dicari oleh shell saat mengeksekusi perintah tanpa garis miring `/`. Menempatkan `/usr/local/sbin` dan `/usr/sbin` secara eksplisit menjamin utilitas administratif dapat ditemukan.
- `export PS1='...'`: Mengonfigurasi string prompt interaktif utama.
  - `\[\e[01;32m\]`: Urutan escape non-cetak yang memulai teks hijau tebal. Karakter non-cetak harus diapit tanda `\[` dan `\]` agar bash menghitung pembungkusan baris (line wrapping) dengan benar.
  - `\u`: Nama pengguna saat ini.
  - `@`: Karakter literal `@`.
  - `\h`: Hostname hingga titik pertama.
  - `\[\e[00m\]`: Mengembalikan warna terminal ke default.
  - `\w`: Direktori kerja saat ini secara lengkap (dengan `$HOME` disingkat sebagai `~`).
  - `\$`: Menampilkan `#` jika EUID adalah 0 (root), atau `$` untuk pengguna biasa tanpa hak istimewa.
- `alias rm='rm -i'`: Membuat alias perintah yang memaksa konfirmasi interaktif sebelum menghapus file.
- `alias ll='ls -la --color=auto -F'`: Menampilkan file dalam format panjang (`-l`), termasuk dotfiles tersembunyi (`-a`), dengan kode warna ANSI dan indikator tipe file (`-F`: `/` untuk direktori, `*` untuk executable, `@` untuk symlink).

---

## 4. Langkah 3: Mengonfigurasi Default Shell Seluruh Sistem (/etc/profile.d/sysops.sh)

Pengaturan shell global yang diterapkan ke semua pengguna selama shell login harus berada di dalam skrip modular di `/etc/profile.d/`.

Buat file baru `/etc/profile.d/sysops.sh`:

```bash
sudo nano /etc/profile.d/sysops.sh
```

Masukkan skrip berikut ke dalam file:

```bash
# /etc/profile.d/sysops.sh - System-wide operational defaults for login shells

# Set session inactivity timeout to 15 minutes (900 seconds)
readonly TMOUT=900
export TMOUT

# Ensure core dumps are disabled by default for unprivileged sessions
ulimit -S -c 0 > /dev/null 2>&1

# Record process command execution in audit log
export PROMPT_COMMAND='RETRN_VAL=$?; logger -p local6.notice -t "bash[$$]" "USER=$(whoami) PWD=$PWD CMD=$(history 1 | sed \"s/^[ ]*[0-9]*[ ]*//\") STATUS=$RETRN_VAL"'
```

### Memahami konfigurasi yang baru saja dibuat baris demi baris

- `readonly TMOUT=900`: `TMOUT` adalah variabel built-in shell. Jika disetel ke nilai yang lebih besar dari nol, `bash` secara otomatis mengakhiri sesi login interaktif setelah sekian detik ketidakaktifan keyboard. Menyetelnya sebagai `readonly` mencegah pengguna menimpa atau menghapus variabel di `~/.bashrc` mereka sendiri.
- `ulimit -S -c 0 > /dev/null 2>&1`:
  - `ulimit`: Perintah builtin untuk mengontrol batas sumber daya proses yang diberlakukan oleh kernel Linux.
  - `-S`: Menyetel batas **lunak** (soft limit, batas yang berlaku saat ini yang dapat dinaikkan hingga batas keras).
  - `-c 0`: Menyetel ukuran core dump maksimum ke 0 byte. Ini mencegah dump memori yang berisi kata sandi atau kunci teks biasa ditulis ke disk jika proses mengalami crash.
  - `> /dev/null 2>&1`: Mengalihkan stdout (`1`) ke bit-bucket `/dev/null`, dan mengalihkan stderr (`2`) ke deskriptor tujuan yang sama (`&1`), membungkam kesalahan apa pun.
- `export PROMPT_COMMAND='...'`: `PROMPT_COMMAND` berisi kode bash yang dieksekusi tepat sebelum `bash` menampilkan prompt utama `PS1`.
  - `RETRN_VAL=$?`: Menangkap status keluar dari perintah yang dieksekusi sebelumnya sebelum perintah lain menimpanya.
  - `logger`: Mengirim pesan syslog operasional ke systemd-journald/rsyslog.
  - `-p local6.notice`: Menetapkan fasilitas `local6` dan tingkat keparahan `notice`.
  - `-t "bash[$$]"`: Menandai pesan dengan Process ID shell saat ini (`$$`).
  - `CMD=$(history 1 | sed ...)`: Mengekstrak baris perintah persis yang dieksekusi, memungkinkan audit operasional yang tidak dapat dimanipulasi dengan mudah.

---

## 5. Langkah 4: Memvalidasi dan Memuat Ulang Konfigurasi Shell

Validasi sintaks `/etc/profile.d/sysops.sh` sebelum memuat ulang:

```bash
bash -n /etc/profile.d/sysops.sh
```

### Memahami perintah validasi

- `bash -n`: Mode pemeriksaan sintaks (`noexec`). Shell membaca dan mem-parsing skrip, memverifikasi tanda kutip, kurung kurawal, token sintaks, dan kata kunci tanpa mengeksekusi perintah apa pun atau mengubah status sistem. Jika bersih, ia keluar dengan kode pengembalian `0`.

Terapkan konfigurasi pengguna segera ke sesi shell aktif Anda:

```bash
source ~/.bashrc
```

Verifikasi bahwa alias dan variabel lingkungan telah diterapkan:

```bash
alias ll && echo "TMOUT=$TMOUT, HISTSIZE=$HISTSIZE, umask=$(umask)"
```

Output yang diharapkan:
```
alias ll='ls -la --color=auto -F'
TMOUT=900, HISTSIZE=10000, umask=0027
```

---

## 6. Langkah 5: Memahami Standard Streams dan Mekanisme Redirection

Setiap proses Linux yang di-spawn oleh kernel mewarisi serangkaian file descriptor yang terbuka di dalam `struct task_struct -> struct files_struct`. Berdasarkan konvensi POSIX, tiga indeks integer pertama telah dipesan:

| File Descriptor (FD) | Nama POSIX | Sumber/Tujuan Default | Tujuan |
| :--- | :--- | :--- | :--- |
| `0` | `stdin` | Keyboard / Input terminal | Aliran tempat program membaca data input |
| `1` | `stdout` | Tampilan terminal | Aliran tempat program menulis output normal |
| `2` | `stderr` | Tampilan terminal | Aliran tempat program menulis diagnostik kesalahan |

### Operator Redirection dalam Praktik

Buat skrip uji `stream_test.sh` untuk mengamati perilaku deskriptor:

```bash
cat << 'EOF' > stream_test.sh
#!/usr/bin/env bash
echo "This is normal informational output" >&1
echo "This is an error warning message" >&2
EOF
chmod +x stream_test.sh
```

Jalankan pengujian yang menunjukkan pengalihan stream standar:

1. **Buang standard output, pertahankan errors:**
   ```bash
   ./stream_test.sh 1> /dev/null
   ```
   *Hasil:* Hanya `This is an error warning message` yang muncul di layar.

2. **Buang errors, pertahankan standard output:**
   ```bash
   ./stream_test.sh 2> /dev/null
   ```
   *Hasil:* Hanya `This is normal informational output` yang muncul di layar.

3. **Alihkan kedua stream ke satu file log:**
   ```bash
   ./stream_test.sh > run.log 2>&1
   cat run.log
   ```
   *Hasil:* Kedua pesan ditulis ke `run.log`.
   *Penjelasan:* `> run.log` membuka `run.log` dan mengarahkan FD 1 (`stdout`) ke file tersebut. `2>&1` menduplikasi FD 1 ke FD 2 (`stderr`), menyebabkan kedua deskriptor menulis ke entri tabel file kernel yang sama.
   *(Pada bash modern 4+, `&> run.log` adalah singkatan untuk operasi ini).*

4. **Pipelines menghubungkan stdout program A ke stdin program B:**
   ```bash
   cat /etc/passwd | cut -d: -f1,7 | grep "/bin/bash"
   ```
   *Mekanisme:* Shell memanggil system call `pipe()` untuk membuat saluran data searah di kernel RAM, kemudian memanggil `fork()` dua kali, menggantikan `stdout` dari `cut` dengan write-end pipa, dan menggantikan `stdin` dari `grep` dengan read-end pipa.

---

## 7. Langkah 6: Menjelajahi Filesystem Hierarchy Standard (FHS)

Linux mengorganisir semua data persisten, abstraksi perangkat keras, pengaturan kernel, dan file biner yang dapat dieksekusi ke dalam satu hierarki direktori terpadu yang berakar pada `/`.

Periksa direktori root tingkat atas:

```bash
ls -ld /*
```

### Subdirektori Root Utama Dijelaskan

| Direktori | Nama Lengkap / Standar | Tujuan dan Konten | Persistensi |
| :--- | :--- | :--- | :--- |
| `/bin`, `/sbin` | Binaries | Symlink ke `/usr/bin` dan `/usr/sbin` pada distribusi systemd modern (UsrMerge). Menyimpan biner sistem inti. | Persisten (Root read-only) |
| `/boot` | File Bootloader | Image kernel Linux (`vmlinuz-*`), initial RAM disk (`initrd.img-*`), dan konfigurasi GRUB (`/boot/grub/`). | Persisten |
| `/dev` | Node Perangkat | File perangkat karakter dan blok khusus (`/dev/sda`, `/dev/null`, `/dev/urandom`) yang dibuat secara dinamis oleh `udev`. | Non-persisten (devtmpfs di RAM) |
| `/etc` | Konfigurasi Teks yang Dapat Diedit | File konfigurasi seluruh sistem spesifik host (`/etc/fstab`, `/etc/network/`, `/etc/bind/`). Tidak boleh ada biner. | Persisten |
| `/home` | Direktori Home Pengguna | Penyimpanan pribadi untuk pengguna non-root (`/home/lux/`). | Persisten |
| `/lib`, `/lib64` | Shared Libraries | Symlink ke `/usr/lib`. Menyimpan shared library (`.so`) yang dibutuhkan oleh executable di `/usr/bin`. | Persisten |
| `/mnt`, `/media` | Mount Points | Direktori mount sementara untuk administrator sistem (`/mnt`) dan media yang dapat dilepas (`/media/cdrom`). | Titik mount persisten |
| `/opt` | Paket Opsional | Paket aplikasi pihak ketiga atau suite perangkat lunak mandiri (misalnya `/opt/google`, `/opt/gitlab`). | Persisten |
| `/proc` | Virtual Filesystem Proses | Pseudo-filesystem virtual kernel yang melaporkan informasi proses dan struktur data kernel (`/proc/cpuinfo`, `/proc/sys/net/`). | Non-persisten (RAM virtual) |
| `/root` | Direktori Home Root | Direktori home untuk superuser administratif `root`. Tidak berada di `/home` untuk menjamin ketersediaan jika `/home` berada pada partisi terpisah yang belum di-mount. | Persisten |
| `/run` | State Runtime Volatile | Process ID (`/run/*.pid`), UNIX domain socket kontrol, dan lockfile. Dibuat ulang pada setiap boot. | Non-persisten (tmpfs di RAM) |
| `/sys` | Virtual Filesystem Sistem | Pseudo-filesystem virtual kernel yang mengekspos bus hardware, driver, parameter perangkat blok, dan tombol tuning kernel. | Non-persisten (sysfs di RAM) |
| `/tmp` | Penyimpanan Sementara | File sementara yang dapat diakses oleh semua pengguna. Dihapus secara otomatis saat reboot atau oleh `systemd-tmpfiles-clean`. | Volatile / tmpfs |
| `/usr` | Sumber Daya Sistem Unix | Hierarki sekunder yang berisi sebagian besar perangkat lunak, utilitas, library, dan dokumentasi yang terinstal (`/usr/bin`, `/usr/lib`, `/usr/share`). | Persisten |
| `/var` | Data Variabel | File spool dinamis, database, cache paket (`/var/cache`), dan file log sistem (`/var/log`). | Persisten |

Verifikasi sifat virtual `/proc` dengan membaca informasi kernel:

```bash
cat /proc/version && cat /proc/uptime
```

Data tersebut dihasilkan secara dinamis saat system call `read()` terjadi oleh rutin memori kernel; ia tidak memakan ruang disk penyimpanan sama sekali.

---

## 8. Langkah 7: Break It, Diagnose It, Fix It (Rekayasa Kegagalan)

Para engineer operasional harus mampu mengidentifikasi dan menyelesaikan kerusakan lingkungan shell dengan cepat.

---

### Skenario Kegagalan 1: Variabel PATH Rusak (Command Not Found)

**Kesalahan yang Disuntikkan:**  
Seorang engineer menjalankan skrip cacat yang secara tidak sengaja menimpa variabel lingkungan global `$PATH`:

```bash
export PATH="/custom/bin"
```

**Gejala yang Teramati:**  
Utilitas standar langsung gagal dieksekusi:

```bash
ls -la
```

Output:
```
-bash: ls: No such file or directory
```

**Prosedur Diagnostik:**  
1. Konfirmasikan isi `$PATH`:
   ```bash
   echo $PATH
   ```
   Output: `/custom/bin`.
2. Perhatikan bahwa shell builtins (`echo`, `pwd`, `export`, `cd`, `type`) masih berfungsi karena mereka tidak memerlukan pencarian file biner di disk.
3. Uji resolusi perintah dengan builtin `type`:
   ```bash
   type -a ls
   ```
   Output: `-bash: type: ls: not found`.

**Solusi:**  
Gunakan path biner absolut atau builtins untuk memulihkan path sistem kanonikal:

```bash
/usr/bin/export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
```

Verifikasi bahwa perintah standar dapat dieksekusi secara normal:

```bash
ls -la /
```

---

### Skenario Kegagalan 2: Pemotongan File Tidak Sengaja Diblokir oleh Noclobber

**Kesalahan yang Disuntikkan:**  
Seorang engineer mencoba mengalihkan output ke file konfigurasi penting yang sudah ada:

```bash
echo "nameserver 10.0.1.10" > /tmp/resolv_test.conf
echo "nameserver 1.1.1.1" > /tmp/resolv_test.conf
```

**Gejala yang Teramati:**  
Perintah kedua gagal:

```
-bash: /tmp/resolv_test.conf: cannot overwrite existing file
```

**Prosedur Diagnostik:**  
1. Periksa opsi shell yang aktif menggunakan `set -o`:
   ```bash
   set -o | grep noclobber
   ```
   Output: `noclobber on`.
2. Pahami bahwa `noclobber` melindungi konfigurasi produksi dari kerusakan yang tidak disengaja.

**Solusi:**  
Jika penambahan (append) yang dimaksud, gunakan operator append `>>`:

```bash
echo "nameserver 1.1.1.1" >> /tmp/resolv_test.conf
```

Jika penimpaan disengaja diperlukan, gunakan operator clobber paksa `>|`:

```bash
echo "nameserver 10.0.1.10" >| /tmp/resolv_test.conf
```

Verifikasi isi file:

```bash
cat /tmp/resolv_test.conf
```

---

### Skenario Kegagalan 3: Terminal Prompt Rusak dengan Karakter Escape yang Salah

**Kesalahan yang Disuntikkan:**  
Seorang engineer menyesuaikan `PS1` tetapi lupa memberikan tanda kurung non-cetak `\[` dan `\]` di sekitar kode warna ANSI:

```bash
export PS1="\e[31m\u@\h:\w\$ \e[0m"
```

**Gejala yang Teramati:**  
Prompt ditampilkan dengan warna, tetapi segera setelah pengguna memasukkan perintah yang lebih panjang dari setengah lebar terminal atau menekan panah Atas untuk riwayat perintah, kursor melompat mundur dan menimpa teks prompt, merusak tampilan visual.

**Prosedur Diagnostik:**  
1. Periksa definisi mentah dari `PS1`:
   ```bash
   echo -n "$PS1" | cat -v
   ```
   Output: `^[[31m\u@\h:\w\$ ^[[0m`
2. Perhatikan kode mentah `\e[...` tidak memiliki kurung pelindung `\[` dan `\]`.
3. Pahami bahwa `readline` menghitung panjang baris terminal dengan menghitung karakter. Tanpa `\[...\]`, `readline` mengasumsikan kode escape ANSI memakan 5 kolom karakter fisik di layar, sehingga salah menghitung posisi kursor saat menggambar ulang baris perintah.

**Solusi:**  
Bungkus semua urutan warna ANSI di dalam `\[` dan `\]`:

```bash
export PS1='\[\e[31m\]\u@\h:\w\$ \[\e[0m\]'
```

---

## 9. Tantangan Penguasaan Praktis & Kriteria Penerimaan

Tulis skrip pemeliharaan tingkat produksi `/usr/local/bin/sys-cleanup.sh` yang sesuai dengan standar rekayasa shell yang ketat:

1. **Flag Keamanan:** Skrip harus dimulai dengan `set -euo pipefail`.
   - `-e`: Keluar segera jika ada perintah yang mengembalikan status keluar bukan nol.
   - `-u`: Perlakukan variabel yang tidak disetel sebagai kesalahan dan keluar segera.
   - `-o pipefail`: Mengembalikan status keluar dari perintah terakhir di pipeline yang gagal, mencegah kesalahan tersembunyi.
2. **Pencatatan File Descriptor:**
   - Tulis pesan progres standar ke `stdout`.
   - Tulis peringatan dan kondisi kesalahan secara eksplisit ke `stderr` menggunakan `>&2`.
3. **Persyaratan Eksekusi:**
   - Periksa penggunaan disk pada `/var/log` menggunakan `du -sh /var/log`.
   - Temukan dan hapus file `.tmp` yang lebih lama dari 7 hari di `/tmp`.
   - Laporkan waktu eksekusi yang telah berlalu saat keluar.

### Implementasi Skrip Uji

```bash
sudo nano /usr/local/bin/sys-cleanup.sh
```

Masukkan skrip berikut ke dalam file:

```bash
#!/usr/bin/env bash
set -euo pipefail

LOG_DIR="/var/log"
TMP_DIR="/tmp"

echo "[INFO] Starting system maintenance cleanup at $(date)"

if [ ! -d "$LOG_DIR" ]; then
    echo "[ERROR] Log directory $LOG_DIR does not exist!" >&2
    exit 1
fi

echo "[INFO] Current size of $LOG_DIR:"
du -sh "$LOG_DIR"

echo "[INFO] Purging old temporary files from $TMP_DIR..."
find "$TMP_DIR" -type f -name "*.tmp" -mtime +7 -delete

echo "[INFO] System maintenance cleanup completed successfully."
exit 0
```

Buat skrip dapat dieksekusi:

```bash
sudo chmod 750 /usr/local/bin/sys-cleanup.sh
```

Jalankan dan verifikasi kode keluar:

```bash
sudo /usr/local/bin/sys-cleanup.sh && echo "Exit code: $?"
```

Output yang diharapkan:
```
[INFO] Starting system maintenance cleanup at Mon Nov 30 ...
[INFO] Current size of /var/log:
...
[INFO] Purging old temporary files from /tmp...
[INFO] System maintenance cleanup completed successfully.
Exit code: 0
```
