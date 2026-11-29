---
i18n:
  source: foundation/stage-02-os-and-linux-entry.md
  source_hash: 696a20fa78b4
  status: translated
---

# Tahap 2: Sistem Operasi dan Entri Linux

**Prasyarat**: [Tahap 0: Literasi Digital](stage-00-digital-computer-literacy.md) · [Tahap 1: Fondasi Komputasi](stage-01-computing-foundations.md)  
**Sasaran**: Menguasai apa yang sebenarnya dilakukan sistem operasi, memahami batasan kernel Linux vs. ruang pengguna, menavigasi hierarki sistem file terpadu, memecahkan kode izin, mengungkap sintaksis terminal dan baris perintah, serta mengelola paket dan layanan latar belakang.  
**Tahap Berikutnya**: [Tahap 3: Pemikiran & Pemrograman Komputasi](stage-03-computational-thinking-and-programming.md) · **Referensi**: [Glosarium Teknis Progresif](progressive-glossary.md)

---

## Unit 2.1: Apa Itu Sistem Operasi? (Wasit Sumber Daya)

### 1. Masalah yang Dikenal
Bayangkan empat orang berbagi dapur, semuanya mencoba menggunakan kompor, kulkas, wastafel, dan rak bumbu pada saat yang bersamaan. Jika tidak ada koordinasi, seseorang mengambil garam sementara orang lain mengukurnya, dua panci bertabrakan di atas kompor yang sama, dan air kotor terciprat ke makanan segar.

### 2. Mengapa Dibutuhkan
Komputer memiliki perangkat keras fisik: satu atau dua chip CPU, satu blok RAM, satu SSD, dan perangkat keras jaringan. Namun Anda mungkin membuka 50 aplikasi berbeda sekaligus (browser web dengan 20 tab, pemutar musik, editor kode, daemon sinkronisasi latar belakang). Jika setiap program berkomunikasi langsung ke SSD atau menulis ke pin RAM fisik acak, program tersebut akan langsung menimpa data satu sama lain, sehingga menyebabkan crash atau kerusakan.

### 3. Bahasa Biasa
**Sistem Operasi (OS)** adalah manajer utama dan wasit komputer. Ini menyediakan dua layanan penting:
1. **Resource Manager**: Memutuskan program mana yang akan menggunakan CPU, berapa banyak memori yang diterima setiap program, dan siapa yang dapat mengirim paket melalui kartu jaringan.
2. **Lapisan Abstraksi Perangkat Keras**: Memungkinkan program mengatakan *"Simpan file ini"* tanpa perlu mengetahui apakah disk tersebut adalah Samsung NVMe, disk berputar Western Digital, atau USB thumb drive.

### 4. Istilah Teknis
- **Sistem Operasi (OS)**: Perangkat lunak sistem yang mengelola perangkat keras komputer, sumber daya perangkat lunak, dan menyediakan layanan umum untuk program komputer.
- **Kernel**: Program inti di jantung OS yang tetap tersimpan secara permanen di memori dan menjalankan kontrol penuh atas semua yang ada di sistem.
- **Ruang Pengguna**: Area memori tanpa hak istimewa tempat program reguler (browser, shell, editor teks) dijalankan dengan aman dan terisolasi satu sama lain.

---

## Unit 2.2: Kernel vs. Ruang Pengguna (Dering 0 vs. Dering 3 dan Panggilan Sistem)

### 1. Cincin Perlindungan

```mermaid
flowchart TD
    subgraph Ring0["Ring 0: Kernel Space (Privileged)"]
        K["Linux Kernel<br/>Device Drivers • Memory Allocator • Scheduler • Network Stack"]
        HW["Direct Hardware Control<br/>CPU Registers • DRAM Chips • Disks • Physical NICs"]
        K --- HW
    end

    subgraph Ring3["Ring 3: User Space (Unprivileged)"]
        U1["Web Browser"]
        U2["Bash Terminal Shell"]
        U3["Python Application"]
        U4["Nginx Web Server"]
    end

    U1 -. "System Call (syscall: read/write/open/fork)" .-> K
    U2 -. "System Call (syscall: execve)" .-> K
    U3 -. "System Call (syscall: socket/connect)" .-> K
    U4 -. "System Call (syscall: epoll_wait)" .-> K

    style Ring0 fill:#11151B,stroke:#EF4444,stroke-width:2px,color:#E6EAF0
    style Ring3 fill:#171C24,stroke:#6366F1,stroke-width:2px,color:#E6EAF0
```


- **Ring 0 (Mode Supervisor / Kernel)**: CPU mengizinkan eksekusi instruksi mesin apa pun dan akses langsung ke alamat memori atau port I/O perangkat keras apa pun.
- **Dering 3 (Mode Pengguna)**: CPU melarang akses perangkat keras langsung. Jika aplikasi mencoba menulis langsung ke disk fisik atau memori program lain, perangkat keras CPU akan memunculkan **Kesalahan Perlindungan Umum** dan menghentikan program yang bermasalah dengan `Segmentation fault`.
- **Panggilan Sistem (`syscall`)**: Gerbang formal dan aman yang digunakan program mode pengguna untuk meminta kernel melakukan tugas perangkat keras (misalnya, `open()` file, `write()` ke disk, `send()` di seluruh jaringan).

---

## Unit 2.3: Sistem File Linux & Standar Hierarki Sistem File (FHS)

### 1. Filosofi Inti Unix: "Semuanya Adalah File"
Di Linux, hampir semua hal yang berinteraksi dengan Anda direpresentasikan sebagai file dalam satu pohon terpadu:
- Teks biasa atau dokumen biner adalah file.
- Direktori (folder) adalah file yang berisi daftar file lain.
- Perangkat keras (disk, keyboard, mouse) muncul sebagai file perangkat khusus di bawah `/dev/`.
- Statistik runtime sistem operasi dan merdu kernel muncul sebagai file teks virtual di bawah `/proc/` dan `/sys/`.

### 2. Peta Direktori FHS

```text
/ (Root Directory: the ancestor of all files and folders)
├── bin -> usr/bin        (Essential user command executables: ls, cp, bash)
├── boot                  (Static bootloader and kernel files: vmlinuz, grub)
├── dev                   (Device nodes representing hardware: sda, nvme0n1, urandom)
├── etc                   (Host-specific system configuration files in plain text)
├── home                  (User personal home directories: /home/lux, /home/alice)
│   └── lux
├── lib -> usr/lib        (Shared libraries required by binaries)
├── media / mnt           (Mount points for removable media and manual disk mounts)
├── opt                   (Optional add-on software packages)
├── proc                  (Virtual pseudo-filesystem representing running processes)
├── root                  (Home directory of the superuser/root administrator)
├── sbin -> usr/sbin      (System administration binaries: iptables, ip, fdisk)
├── sys                   (Kernel object and hardware subsystem device tree)
├── tmp                   (Temporary files, often cleared on reboot)
├── usr                   (Secondary hierarchy containing user utilities and data)
└── var                   (Variable data: logs in /var/log, web roots in /var/www)
```


### 3. Jalur Absolut vs. Relatif
- **Jalur Absolut**: Dimulai dari direktori root (`/`). Ini selalu berfungsi di mana pun terminal Anda berada:
  - Contoh: `/var/log/syslog`
- **Jalur Relatif**: Mulai dari **Direktori Kerja Saat Ini (CWD)** tempat shell Anda berada saat ini:
  - Contoh: Jika Anda sudah berada di dalam `/var`, mengetik `log/syslog` mengacu pada file yang sama persis.
- **Simbol Jalur**:
  - `.` (titik tunggal): Direktori saat ini.
  - `..` (titik ganda): Direktori induk (naik satu tingkat).
  - `~` (tilde): Direktori home pengguna saat ini (mis., `/home/lux`).

---

## Unit 2.4: Anatomi Baris Perintah Pemula Mutlak

Banyak pemula yang merasa cemas melihat layar terminal hitam dengan teks hijau atau putih. Setelah Anda memahami tiga komponen berbeda dari pengalaman terminal, rasa takut akan hilang.

### 1. Tiga Lapisan
1. **Terminal Emulator**: Jendela grafis di desktop Anda (misalnya, Terminal GNOME, Alacritty, Kitty, Terminal Windows) yang merender teks dan menangkap penekanan tombol.
2. **The Shell**: Program penerjemah perintah berbasis teks yang berjalan di dalam terminal (biasanya `bash` atau `zsh`). Ia membaca apa yang Anda ketik, menguraikannya, menemukan program yang sesuai, dan mencetak hasilnya.
3. **Perintah yang Dapat Dieksekusi**: File biner atau skrip terkompilasi sebenarnya yang disimpan di disk (seperti `/usr/bin/ls` atau `/usr/bin/python3`) yang berfungsi.

### 2. Mendekode Prompt Shell

```text
lux@workstation:~$ 
│   │           ││
│   │           │└─ Privilege indicator: $ = normal user, # = root administrator
│   │           └── Current working directory (~ means home directory)
│   └────────────── Hostname (computer's network name)
└────────────────── Current logged-in username
```


### 3. Rumus Sintaks Perintah Universal

$$\text{command}\quad\text{[--options/flags]}\quad\text{[arguments]}$$

```text
ls  -l  -h  /var/log
│   └──┬──┘ └───┬───┘
│      │        └─ Argument: WHAT the command should act upon
│      └────────── Flags/Options: HOW the command should modify its behavior
└───────────────── Command: the program name to execute
```


---

## Unit 2.5: Aliran Standar, Pengalihan, dan Pipa

Setiap program yang diluncurkan oleh kernel Linux secara otomatis dilengkapi dengan tiga saluran I/O standar (diwakili sebagai deskriptor file 0, 1, dan 2):

```mermaid
flowchart LR
    KB["Keyboard / Input"] -->|stdin (FD 0)| P["Running Program"]
    P -->|stdout (FD 1)| SCR["Screen / Display"]
    P -->|stderr (FD 2)| ERR["Screen / Error Log"]

    style P fill:#171C24,stroke:#6366F1,stroke-width:2px,color:#E6EAF0
```


### Operator Pengalihan
1. **Alihkan stdout ke file (timpa)**: `>`
   - `echo "Hello World" > greetings.txt` (membuat `greetings.txt` atau menimpanya)
2. **Alihkan stdout ke file (tambahkan)**: `>>`
   - `echo "Second line" >> greetings.txt` (menambah bagian bawah tanpa menghapus)
3. **Arahkan stderr ke file**: `2>`
   - `ls /nonexistent 2> error.log`
4. **Operator Pipa (`|`)**: Menghubungkan `stdout` dari Perintah 1 langsung ke `stdin` dari Perintah 2:
   -`cat /var/log/syslog | grep "error" | head -n 5`

---

## Unit 2.6: Izin & Kepemilikan File Linux

Setiap file dan direktori di Linux memiliki pengguna **Pemilik**, **Grup Pemilik**, dan serangkaian bit izin.

Saat Anda menjalankan `ls -l /etc/shadow`:

```text
-rw-r----- 1 root shadow 1240 Nov 29 10:00 /etc/shadow
┬───┬───┬───
│   │   │   └─ Other permissions: --- (no access for anyone else)
│   │   └───── Group permissions: r-- (members of 'shadow' group can only read)
│   └───────── Owner permissions: rw- (root user can read and write)
└───────────── File type: '-' is a regular file, 'd' is a directory
```


### Representasi Izin Numerik (Oktal).
Setiap triad adalah bilangan biner 3-bit dengan Baca = 4 ($2^2$), Tulis = 2 ($2^1$), Jalankan = 1 ($2^0$):
- `rwx` = $4 + 2 + 1 = 7$ (Baca, tulis, dan eksekusi penuh)
- `rw-` = $4 + 2 + 0 = 6$ (Baca dan tulis)
- `r-x` = $4 + 0 + 1 = 5$ (Baca dan jalankan / masuk ke direktori)
- `r--` = $4 + 0 + 0 = 4$ (Baca saja)
- `---` = $0 + 0 + 0 = 0$ (Tanpa izin)

Oleh karena itu:
- `chmod 755 script.sh` $\rightarrow$ Pemilik: `rwx` (7), Grup: `r-x` (5), Lainnya: `r-x` (5).
- `chmod 644 config.txt` $\rightarrow$ Pemilik: `rw-` (6), Grup: `r--` (4), Lainnya: `r--` (4).
- `chmod 600 id_ed25519` $\rightarrow$ Pemilik: `rw-` (6), Grup: `---` (0), Lainnya: `---` (0).

---

## Unit 2.7: Referensi Perintah Penting (15 Perintah Pertama)

| Perintah | Makna Penuh | Tujuan | Contoh |
| :--- | :--- | :--- | :--- |
| `pwd` | Cetak Direktori Kerja | Menunjukkan di mana Anda berada saat ini di pohon | `pwd` |
| `ls` | Daftar | Mencantumkan file dan subfolder dalam folder | `ls -lah /var/log` |
| `cd` | Ubah Direktori | Memindahkan terminal Anda ke folder lain | `cd /etc/nginx` |
| `mkdir` | Buat Direktori | Membuat folder kosong baru | `mkdir -p projects/lab1` |
| `touch` | Sentuh | Membuat file kosong atau memperbarui stempel waktu | `touch notes.txt` |
| `cp` | Salin | Menyalin file atau direktori | `cp config.conf config.conf.bak` |
| `mv` | Pindahkan | Memindahkan atau mengganti nama file atau direktori | `mv old.txt new.txt` |
| `rm` | Hapus | Menghapus file secara permanen | `rm notes.txt` |
| `cat` | Gabungkan | Mencetak seluruh isi file ke layar | `cat /etc/hostname` |
| `less` | Kurang (pager) | Menggulir file teks panjang secara interaktif | `less /var/log/syslog` |
| `head` | Kepala | Menampilkan baris $N$ pertama dari file | `head -n 10 /etc/passwd` |
| `tail` | Ekor | Menampilkan baris $N$ terakhir (langsung dengan `-f`) | `tail -f /var/log/auth.log` |
| `nano` | Editor nano | Editor teks baris perintah sederhana | `nano /etc/hosts` |
| `grep` | Cetak Ekspresi Reguler Global | Menelusuri teks untuk pola yang cocok | `grep "Failed" /var/log/auth.log` |
| `sudo` | Pengguna Super Lakukan | Menjalankan perintah dengan hak administrator | `sudo apt update` |

---

## Unit 2.8: Manajemen Paket (`apt`) dan Manajemen Layanan (`systemd`)

### 1. Manajemen Paket: App Store Linux
Daripada mengunduh penginstal `.exe` dari situs web acak, distribusi Linux menggunakan **repositori** kriptografi tepercaya:
- **Paket (`.deb`)**: Arsip berisi biner aplikasi yang dikompilasi, file konfigurasi default, dan dependensi daftar metadata.
- **Ketergantungan**: Pustaka atau alat yang diperlukan aplikasi untuk dijalankan. Manajer paket secara otomatis menyelesaikan dan menginstalnya.

```bash
# 1. Update the local index of available packages from repositories
sudo apt update

# 2. Install a package and its dependencies
sudo apt install -y nginx curl htop

# 3. Check what package provides a specific file
dpkg -S /usr/bin/curl
```


### 2. Manajemen Layanan dengan `systemd`
Dalam rekayasa server, program tidak berjalan di jendela interaktif; mereka berjalan dengan tenang di latar belakang sebagai **layanan** (atau **daemon**):
- **PID 1**: Saat Linux melakukan booting, kernel memulai `systemd` sebagai ID Proses 1. `systemd` mengelola siklus hidup semua layanan lainnya.

```bash
# Check status of a service (is it running, stopped, or crashed?)
systemctl status nginx

# Start, stop, or restart a service
sudo systemctl start nginx
sudo systemctl restart nginx
sudo systemctl stop nginx

# Enable service to start automatically on system boot
sudo systemctl enable nginx
```


---

## Unit 2.9: Sintesis Tahap 2 & Langkah Selanjutnya

Anda sekarang memiliki kosakata dasar sistem operasi:
- Anda tahu bagaimana **Ring 0 (kernel)** melindungi mesin dari kode **Ring 3 (ruang pengguna)** yang tidak memiliki hak istimewa.
- Anda dapat menavigasi satu **sistem file root FHS** (`/`) terpadu.
- Anda memahami bagaimana **terminal emulator**, **shell**, dan **executable** berinteraksi.
- Anda tahu cara mengalihkan aliran dengan `>`, `>>`, dan menyalurkan data antar alat dengan `|`.
- Anda memahami izin numerik (`chmod 755`, `644`, `600`).
- Anda dapat menginstal perangkat lunak dengan `apt` dan mengawasi daemon dengan `systemctl`.

Lanjutkan ke **[Tahap 3: Pemikiran dan Pemrograman Komputasi](stage-03-computational-thinking-and-programming.md)** untuk mempelajari logika algoritmik, skrip Python, dan Bash.
