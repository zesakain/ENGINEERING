---
i18n:
  source: subjects/linux-fundamentals/b3-permissions-capabilities-identity.md
  source_hash: 0d0a07111928
  status: translated
---

# B3: Izin, Kemampuan, Identitas, dan Peningkatan Hak Istimewa

> **Status Modul:** `Published` | **Domain:** B — Dasar-Dasar Linux dan Internal Kernel | **Prasyarat:** B1, B2

---

## 1. Pendahuluan dan Definisi Masalah

Sistem operasi multi-pengguna harus menjawab dua pertanyaan keamanan mendasar pada setiap operasi: **Siapa aktornya?** (Identitas & Otentikasi) dan **Apa yang boleh dilakukan aktor tersebut?** (Otorisasi & Hak Istimewa). Unix Klasik menjawab ini dengan model biner kasar: suatu proses adalah pengguna yang tidak memiliki hak istimewa (`UID != 0`) atau `root` yang mahakuasa (`UID == 0`), dan akses file dibatasi untuk satu pemilik, satu grup, dan semua orang (`rwxrwxrwx`).

Dalam infrastruktur produksi modern, model kasar tersebut diuraikan:
1. Server web yang perlu mengikat port TCP 80/443 (`< 1024`) seharusnya **tidak** memerlukan hak istimewa `root` penuh untuk membaca `/etc/shadow` atau memuat modul kernel.
2. Direktori proyek bersama sering kali memerlukan akses granular untuk tiga tim berbeda tanpa membuat grup Unix kombinatorial.
3. Otentikasi dan resolusi identitas harus berfungsi dengan lancar di `/etc/passwd` lokal, LDAP/Direktori Aktif perusahaan, Kerberos, dan MFA tanpa mengkompilasi ulang `sshd` atau `login`.

Linux memecahkan masalah ini melalui tumpukan berlapis:
- **Kontrol Akses Diskresioner (DAC):** Bit mode `rwx` tradisional, `umask`, `SUID`/`SGID`/bit lengket, dan **POSIX ACL** (`getfacl`/`setfacl`).
- **Kemampuan Linux:** Memisahkan kemahakuasaan `root` menjadi ~41 hak istimewa kernel yang terperinci (`CAP_NET_BIND_SERVICE`, `CAP_NET_ADMIN`, dll.).
- **NSS & PAM & SSSD:** Resolusi nama yang dapat dicolokkan (`/etc/nsswitch.conf`), autentikasi yang dapat dicolokkan (`/etc/pam.d/*`), dan cache identitas perusahaan (`sssd`).
- **Delegasi Hak Istimewa Terkendali:** `sudo` (`/etc/sudoers`) dengan audit kebijakan dan pengeditan yang diperiksa sintaksisnya (`visudo`).

---

## 2. Sejarah dan Evolusi

### Evolusi Hak Istimewa dan Identitas
1. **1970-an (Unix DAC & SUID):** Ken Thompson mematenkan bit `setuid` (1973/1979) sehingga pengguna yang tidak memiliki hak istimewa dapat menjalankan `passwd` untuk memperbarui `/etc/passwd` dengan aman tanpa perlu memberikan akses shell administratif umum.
2. **1995 (PAM — Pluggable Authentication Modules):** Sun Microsystems memperkenalkan PAM untuk Solaris; Linux mengadopsi `Linux-PAM`, memisahkan aplikasi (`sshd`, `sudo`, `login`) dari mekanisme autentikasi dan kebijakan kata sandi.
3. **1997–1999 (Draft POSIX.1e & Kapabilitas Linux):** Meskipun POSIX.1e ditarik sebelum ratifikasi formal, Linux mengimplementasikan **POSIX ACL** (`ext2`/`ext3`/`ext4`/`xfs`) dan **POSIX Capabilities** (kernel 2.2+, disempurnakan dengan kapabilitas file di 2.6.24), memungkinkan pemisahan hak istimewa tanpa memerlukan biner SUID yang mahakuasa.
4. **2009 (SSSD — System Security Services Daemon):** Red Hat memperkenalkan SSSD untuk menggantikan penyiapan `nss_ldap`/`pam_ldap` yang rapuh dengan daemon caching Kerberos/LDAP/AD yang mampu offline.

### Mekanisme Kendali Akses dan Identitas
Daripada memandang izin sebagai tabel abstrak, amati bagaimana kernel Linux menentukan kepercayaan pada setiap batas eksekusi:
- **Kredensial Proses (`UID`, `EUID`, `SUID`)**: Kernel melacak tiga ID pengguna untuk setiap tugas: UID Asli/Real (siapa yang memulai proses), UID Efektif (identitas yang diperiksa kernel selama pemeriksaan izin syscall), dan UID Set Tersimpan/Saved Set-UID (memungkinkan program istimewa melepaskan dan memperoleh kembali hak istimewa untuk sementara waktu).
- **Hierarki Grup (`GID` & Grup Tambahan)**: Suatu proses memiliki ID grup primer ditambah hingga 65.536 grup tambahan, semuanya dievaluasi selama Discretionary Access Control (`DAC`).
- **Masker Pembuatan (`umask`)**: Bitmask per-proses yang dikurangkan melalui operasi bitwise `AND ~umask` dari izin pembuatan default (`0666` untuk file, `0777` untuk direktori).
- **Daftar Kendali Akses POSIX (`POSIX ACL`)**: Atribut tambahan (`system.posix_acl_access`) yang memperluas izin file melampaui triad klasik pengguna-grup-lainnya ke pengguna dan grup tertentu yang dinamai.
- **Kapabilitas Kernel**: Bendera hak istimewa terpisah (seperti `CAP_NET_BIND_SERVICE` atau `CAP_SYS_ADMIN`) yang dilacak di lima himpunan thread (Permitted, Effective, Inheritable, Bounding, Ambient), memungkinkan program melakukan tugas-tugas istimewa tanpa memerlukan status penuh `root`.
- **Name Service Switch (`NSS`)**: Operator seluruh sistem yang dikonfigurasi di `/etc/nsswitch.conf` yang menentukan apakah pencarian identitas (`getpwnam`) mencari ke `/etc/passwd` lokal, LDAP/AD melalui `sssd`, atau `systemd`.
- **Pluggable Authentication Modules (`PAM`)**: Kerangka kerja modular yang mencegat pemeriksaan autentikasi dan siklus hidup sesi di seluruh `/etc/pam.d/`.

---

## 3. Dasar-dasar

### 3.1 Izin Unix, `umask`, Bit Khusus, dan Evaluasi Kernel

Setiap file/direktori memiliki mode izin 12-bit (4 digit oktal):

| Oktal | Biner | Bagian Khusus | Efek pada File Biasa | Efek pada Direktori |
| :--- | :--- | :--- | :--- | :--- |
| **`4000`** | `100` | **SUID** (`u+s`) | Proses dijalankan dengan **EUID = pemilik file** (diabaikan pada skrip `#!` yang ditafsirkan oleh kernel Linux!). | Tidak ada efek standar di Linux. |
| **`2000`** | `010` | **SGID** (`g+s`) | Proses dijalankan dengan **EGID = grup file**. | File/subdir yang baru dibuat **mewarisi grup direktori** (dan subdir mewarisi SGID). |
| **`1000`** | `001` | **Lengket** (`+t`) | Warisan (diabaikan di Linux modern). | Hanya pemilik file, pemilik direktori, atau `root` yang dapat **membatalkan tautan/mengganti nama** file di dalamnya (misalnya, `/tmp` `1777`). |

- **Penghitungan `umask`:** Proses pembuatan file meminta `0666` (atau `0777` untuk direktori), dan kernel menghitung `requested_mode & ~umask`. Dengan `umask 0022`: `0666 & ~0022 = 0644` (`rw-r--r--`). Perhatikan bahwa `umask` tidak pernah *menambahkan* bit (`0666` tidak pernah dapat dieksekusi tanpa `chmod +x` eksplisit).
- **Urutan Evaluasi (Kernel `inode_permission()`):**
  1. Jika `EUID == 0` (atau `CAP_DAC_OVERRIDE`), berikan akses (kecuali eksekusi memerlukan setidaknya satu bit `x`).
  2. Jika `EUID == file.uid`, centang **Pemilik** (`u`) bit **hanya** dan **berhenti**—meskipun pemiliknya adalah `000` sedangkan grup/lainnya memiliki `rwx`!
  3. Lain jika `EGID` atau GID tambahan apa pun cocok dengan `file.gid` (atau entri ACL `user`/`group`), centang **Group** (`g`) / bit ACL.
  4. Lain periksa bit **Lainnya** (`o`).

### 3.2 POSIX ACL vs. Grup Tambahan vs. Kemampuan (Trade-off)

| Mekanisme | Masalah Terpecahkan | Pengorbanan Rekayasa |
| :--- | :--- | :--- |
| **Grup Unix Tambahan** | Bagikan direktori ke seluruh tim tanpa `other` (`o+rwx`). | **Kelebihan:** Nol overhead xattr, portabel di semua alat/cadangan POSIX. **Kekurangan:** Perubahan keanggotaan grup memerlukan login ulang; membuat grup kombinatorial (`teamA_ro`, `teamA_rw`) memiliki skala yang buruk. |
| **POSIX ACL (`setfacl`)** | Berikan `rwx` per pengguna atau multi-grup pada file/dir tertentu dengan warisan default (`-d`). | **Kelebihan:** Berbutir halus tanpa entri `/etc/group` baru. **Kekurangan:** `chmod` memutasi ACL `mask::` (membatasi pengguna ACL secara diam-diam!); `tar`/`rsync` memerlukan tanda `--acls` atau ACL akan hilang saat pemulihan. |
| **Kemampuan Linux (`setcap`)** | Berikan hak istimewa satu kernel biner (misalnya, ikat port 80) tanpa SUID `root` penuh. | **Kelebihan:** Radius ledakan jauh lebih kecil dibandingkan `UID 0`. **Kekurangan:** Disimpan dalam `security.capability` xattr (hilang di `cp` tanpa dudukan `-a` atau `nosuid`); `CAP_SYS_ADMIN` hampir setara dengan `root`. |

**Mekanisme ACL `mask::`:** Saat ada ACL yang diperluas (`ls -l` menampilkan `+`, misalnya `-rw-rwxr--+`), bit izin **grup** klasik di `ls -l` sebenarnya menampilkan **ACL `mask::`**. `mask::` bertindak sebagai batas atas pada semua pengguna bernama, grup bernama, dan entri grup pemilik.

### 3.3 Kemampuan Linux

Kemampuan utama yang harus diketahui oleh setiap insinyur sistem:
- **`CAP_NET_BIND_SERVICE` (10):** Mengikat port TCP/UDP `< 1024` (mis., `nginx`, `haproxy`).
- **`CAP_NET_ADMIN` (12):** Konfigurasikan antarmuka, tabel perutean, `nftables`, namespace jaringan.
- **`CAP_NET_RAW` (13):** Buka soket `SOCK_RAW` / `SOCK_PACKET` (`ping`, `tcpdump`).
- **`CAP_SYS_ADMIN` (21):** Hak istimewa administratif yang luas (mount, namespace, `bpf`, `quotactl`—hindari kecuali benar-benar diperlukan).
- **`CAP_DAC_OVERRIDE` / `CAP_DAC_READ_SEARCH`:** Lewati pemeriksaan file `rwx` (agen cadangan).

**Lima Set Per-Thread:** Setiap thread melacak **Diizinkan** (`CapPrm`, batas kemampuan yang dapat diaktifkan), **Efektif** (`CapEff`, saat ini aktif untuk pemeriksaan kernel), **Dapat diwariskan** (`CapInh`, dipertahankan di `execve`), **Bounding** (`CapBnd`, hard cap tentang apa yang dapat diperoleh), dan **Ambient** (`CapAmb`, kemampuan yang secara otomatis diwarisi oleh turunan non-SUID `execve` yang tidak memiliki hak istimewa).

---

## 4. Arsitektur

```mermaid
flowchart LR
    APP["Application (sshd / sudo / login)"] -->|"NSS calls: getpwnam()"| GLIBC["glibc NSS Dispatcher (/etc/nsswitch.conf)"]
    GLIBC -->|"files"| PASSWD["/etc/passwd, /etc/group"]
    GLIBC -->|"sss"| SSSD["sssd_nss (UNIX socket)"]
    SSSD -->|"Cached / Online"| AD["LDAP / FreeIPA / Active Directory"]

    APP -->|"PAM calls: pam_authenticate()"| LIBPAM["libpam (/etc/pam.d/sshd)"]
    LIBPAM -->|"pam_unix.so"| SHADOW["/etc/shadow"]
    LIBPAM -->|"pam_sss.so"| SSSD_PAM["sssd_pam"]
    LIBPAM -->|"pam_limits.so"| LIMITS["/etc/security/limits.conf"]
```


---

## 5. Mekanisme Internal

### 5.1 Tumpukan PAM & Bendera Kontrol
PAM mengevaluasi empat kelompok manajemen independen (tipe modul):
1. **`auth`**: Memverifikasi identitas (kata sandi, kunci, TOTP) dan menetapkan kredensial.
2. **`account`**: Memeriksa kebijakan non-otentikasi (kedaluwarsa akun, waktu, keanggotaan grup).
3. **`password`**: Memperbarui token autentikasi (`passwd`).
4. **`session`**: Menyiapkan/meruntuhkan lingkungan (`pam_limits.so`, `pam_mkhomedir.so`, `pam_systemd.so`).

### 5.2 Alur Eksekusi `sudo`
1. Pengguna menjalankan `sudo <cmd>`. `/usr/bin/sudo` memiliki mode `4755` (SUID `root`).
2. Kernel menetapkan `EUID=0` pada `execve("/usr/bin/sudo")`.
3. `sudo` mengautentikasi pengguna yang meminta melalui PAM (`/etc/pam.d/sudo`), kecuali `NOPASSWD:` berlaku.
4. `sudo` mem-parsing `/etc/sudoers` dan `/etc/sudoers.d/*`, memeriksa aturan host/pengguna/perintah/runas.
5. `sudo` membersihkan variabel lingkungan (`env_reset`), mencatat kejadian ke `journald`/`/var/log/auth.log` (atau `/var/log/secure`), memanggil `setresuid()`/`setresgid()` ke pengguna target (default `root`), dan `execve()`s `<cmd>`.

---

## 6. Ketergantungan

1. **Dukungan sistem file `acl` & `xattr`:** `ext4` dan `xfs` mengaktifkan atribut POSIX ACL dan `security.capability` yang diperluas secara default.
2. **Paket:** `acl` (`getfacl`, `setfacl`), `libcap2-bin` (Debian) / `libcap` (RHEL) (`getcap`, `setcap`), `sudo`, `libpam-runtime` / `pam`, `sssd` (untuk identitas perusahaan).
3. **Sinkronisasi Waktu (`chrony`):** Wajib jika SSSD terintegrasi dengan Kerberos/AD (kemiringan jam maksimal 5 menit).

---

## 7. Antarmuka Baris Perintah

### 7.0 Ringkasan Referensi Cepat 13 Dimensi

| Dimensi | `getfacl` / `setfacl` | `getcap` / `setcap` | `visudo` |
| :--- | :--- | :--- | :--- |
| **1. Identitas Biner** | `/usr/bin/getfacl`, `/usr/bin/setfacl`; pkg `acl` | `/usr/sbin/getcap`, `/usr/sbin/setcap`; `libcap2-bin`/`libcap` | `/usr/sbin/visudo`; pkg `sudo` |
| **2. Tujuan** | Periksa/modifikasi ACL POSIX & direktori ACL default | Periksa/atur kemampuan file ELF (`security.capability`) | Kunci, edit, & validasi sintaksis `/etc/sudoers` |
| **3. Sintaks** | `getfacl [-Rn] file...` / `setfacl [-Rdmxb] spec file` | `getcap [-r] file...` / `setcap 'cap=ep' file` | `visudo [-c] [-f sudoers] [-s]` |
| **4. Opsi Utama** | `-m` (mod), `-x` (del), `-b` (strip), `-d` (default), `-R` | `-r` (rekursif), `-v` (verifikasi), `=ep` (eff+perm) | `-c` (hanya centang), `-f <file>`, `-s` (ketat) |
| **5. Masukan** | Jalur file/dir (atau `-` dari `stdin` untuk `getfacl`) | Jalur file/dir | Buffer interaktif `$VISUAL`/`$EDITOR` |
| **6. Keluaran** | Bait ACL (`user::`, `mask::`, `#effective:`) | `<path> cap_net_bind_service=ep` | `parsed OK` (`-c`) atau baris kesalahan + prompt |
| **7. Efek Samping** | `setfacl` menulis `system.posix_acl_*` xattrs | `setcap` menulis `security.capability` xattr | Penggantian atom melalui `sudoers.tmp` |
| **8. Izin** | `getfacl`: `x` pada induk; `setfacl`: pemilik atau `CAP_FOWNER` | `getcap`: `x` pada induk; `setcap`: `CAP_SETFCAP` (`root`) | `root` (`EUID == 0`) untuk menulis file `0440` |
| **9. Kode Keluar** | `0` Oke; Kesalahan `1` | `0` Oke; Kesalahan `1` | `0` sah; `1` kunci/perm/kesalahan sintaksis |
| **10. Verifikasi** | `ls -l` (akhiran `+`), `getfacl <file>` | `getcap <bin>`, `/proc/<PID>/status` `CapEff` | `sudo visudo -c`, `sudo -l -U <user>` |
| **11. Diagnosis Kesalahan** | `#effective:r--` = `mask::` diturunkan sebesar `chmod` | Diabaikan pada dudukan `nosuid` atau `NoNewPrivileges=yes` | `syntax error near line N` |
| **12. Penemuan** | `man 1 getfacl`, `man 1 setfacl`, `man 5 acl` | `man 8 getcap`, `man 8 setcap`, `man 7 capabilities` | `man 8 visudo`, `man 5 sudoers` |
| **13. Catatan Distro** | Identik di Debian dan RHEL | `/usr/sbin/` di luar non-root `$PATH` di beberapa distro | Debian: `%sudo`/`nano`; RHEL: `%wheel`/`vi` |

---

### 7.1 Pedagogi Komando Utama: `getfacl` / `setfacl`

#### A. Masalah & Motivasi
Izin Unix standar hanya mengizinkan satu pemilik dan satu grup per file. Ketika dua tim berbeda (`webops` dan `auditors`) memerlukan tingkat akses yang berbeda (`rw-` vs `r--`) pada pohon direktori yang sama, `setfacl` dan `getfacl` menyediakan ACL per pengguna dan per grup ditambah pewarisan otomatis untuk file yang baru dibuat.

#### B. Identitas Perintah
- **Biner:** `/usr/bin/getfacl` dan `/usr/bin/setfacl`; paket `acl`.

#### C. Tata Bahasa Sintaksis

```text
getfacl [-aceEsRLPtpndvh] file ...
setfacl [-bkndRLP] [{-m|-M|-x|-X} acl_spec] file ...
```


#### D. Penjelasan Token demi Token dari Perintah Nyata

```bash
sudo setfacl -R -d -m g:webops:rwX /srv/web-config
```

- `sudo`: Naik ke `root` (`CAP_FOWNER` diperlukan jika bukan pemilik file).
- `setfacl`: Memanggil `/usr/bin/setfacl`.
- `-R`: Berlaku secara rekursif pada subdirektori yang ada.
- `-d`: Menyetel **ACL default** pada direktori (file/subdir baru yang dibuat di dalam mewarisi ACL ini secara otomatis).
- `-m`: Memodifikasi/menambahkan entri ACL (bukan menghapus `-x`).
- `g:webops:rwX`: Berikan grup `webops` baca (`r`), tulis (`w`), dan **capital `X`** (eksekusi/lintasi *hanya* pada direktori atau file yang sudah memiliki bit `x`—mencegah pembuatan file teks biasa dapat dieksekusi!).
- `/srv/web-config`: Direktori target.

#### E. Analisis Keputusan Rekayasa
- **`X` kapital vs `x` huruf kecil:** Selalu gunakan `rwX` saat menerapkan ACL rekursif ke pohon direktori sehingga file konfigurasi biasa tidak dapat dieksekusi secara tidak sengaja.
- **Catatan:** Menyetel `-d` saja hanya memengaruhi file *yang akan datang*; jalankan `setfacl -R -m g:webops:rwX /srv/web-config` kedua (tanpa `-d`) untuk memperbarui file *yang ada*.

#### F. Semantik Input/Output
- **Input:** Jalur file/direktori target.
- **Output:** `setfacl` diam saja mengenai kesuksesan. `getfacl` mengeluarkan `# file:`, `# owner:`, `# group:`, `user::`, bernama `user:`/`group:`, `mask::`, `other::`, dan `default:` bait ke `stdout`.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
$ getfacl -c /srv/web-config
user::rwx
group::rwx
other::---
default:user::rwx
default:group::rwx
default:group:webops:rwx
default:mask::rwx
default:other::---
```


#### H. Variasi & Contoh Kontra
- **Hapus semua ACL yang diperpanjang:** `setfacl -b /srv/web-config/doc.txt`.
- **Counterexample (`chmod` setelah `setfacl`):** Menjalankan `chmod g-w doc.txt` pada file berkemampuan ACL tidak **tidak** hanya mengubah grup pemiliknya—ini menurunkan `mask::` menjadi `r--`, yang secara diam-diam menghapus akses tulis dari setiap pengguna dan grup ACL yang disebutkan (`#effective:r--`).

#### I. Verifikasi & Pemecahan Masalah
- `ls -l` menampilkan `+` setelah string mode (`drwxrwx---+`).
- Jika `getfacl` menunjukkan `user:bob:rw- #effective:r--`, naikkan mask dengan `setfacl -m m::rwx <file>`.

#### J. Penemuan & Transfer
-`man 1 getfacl`, `man 1 setfacl`, `man 5 acl`.

---

### 7.2 Pedagogi Perintah Utama: `getcap` / `setcap`

#### A. Masalah & Motivasi
Menandai server web atau probe jaringan SUID `root` (`4755`) sehingga dapat mengikat port 80 memberi penyerang kontrol penuh `root` jika biner disusupi. `setcap` dan `getcap` melampirkan kemampuan kernel terperinci ke atribut perluasan `security.capability` biner ELF.

#### B. Identitas Perintah
- **Biner:** `/usr/sbin/getcap` dan `/usr/sbin/setcap`; paket `libcap2-bin` (Debian/Ubuntu) atau `libcap` (keluarga RHEL).

#### C. Tata Bahasa Sintaksis

```text
setcap [-q] [-v] [-n rootuid] {capabilities} filename
getcap [-h] [-n] [-r] [-v] filename ...
```


#### D. Penjelasan Token demi Token dari Perintah Nyata

```bash
sudo setcap 'cap_net_bind_service=+ep' /opt/sea-tools/bin/webprobe
```

- `sudo`: Membutuhkan `CAP_SETFCAP` (`root`).
- `setcap`: Memanggil `/usr/sbin/setcap`.
- `'cap_net_bind_service=+ep'`: Spesifikasi kemampuan:
  - `cap_net_bind_service`: Nama kemampuan (mengikat port `< 1024`).
  - `=`: Set (menggantikan kemampuan file yang ada; gunakan `+` untuk menambahkan).
  - `ep`: Menempatkan kemampuan di set file **Efektif** (`e`, diaktifkan otomatis pada `execve`) dan **Diizinkan** (`p`, diizinkan untuk ditahan oleh proses).
- `/opt/sea-tools/bin/webprobe`: Target biner ELF (harus berupa file biasa, **bukan** symlink atau skrip `#!`!).

#### E. Analisis Keputusan Rekayasa
- **File `setcap` vs `systemd` `AmbientCapabilities=`:** Untuk layanan yang dikelola oleh `systemd`, pilih `AmbientCapabilities=CAP_NET_BIND_SERVICE` di file unit daripada `setcap` di biner. Mengapa? `setcap` memberikan kemampuan kepada *setiap* pengguna lokal yang mengeksekusi biner, sedangkan `AmbientCapabilities=` memberikannya *hanya* kepada instans layanan `systemd` tertentu!

#### F. Semantik Input/Output
- **Masukan:** String kemampuan + jalur file.
- **Output:** `setcap` diam saja mengenai kesuksesan; `getcap` mencetak `<path> cap_net_bind_service=ep` ke `stdout`.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
$ getcap /opt/sea-tools/bin/webprobe
/opt/sea-tools/bin/webprobe cap_net_bind_service=ep
```


#### H. Variasi & Contoh Kontra
- **Hapus semua kemampuan file:** `sudo setcap -r /opt/sea-tools/bin/webprobe`.
- **Contoh tandingan (skrip yang ditafsirkan):** `sudo setcap 'cap_net_bind_service=+ep' /usr/local/bin/myscript.py` gagal atau diabaikan saat runtime—kernel mengeksekusi `/usr/bin/python3`, bukan `myscript.py`.

#### I. Verifikasi & Pemecahan Masalah
- Verifikasi kemampuan proses langsung: `grep Cap /proc/<PID>/status` dan dekode hex mask dengan `capsh --decode=0000000000000400`.
- Jika `setcap` diabaikan saat runtime, periksa `findmnt -T <bin>` untuk `nosuid`, atau `systemctl show <unit> -p NoNewPrivileges`.

#### J. Penemuan & Transfer
-`man 8 setcap`, `man 8 getcap`, `man 7 capabilities`, `capsh(1)`.

---

### 7.3 Pedagogi Perintah Utama: `visudo`

#### A. Masalah & Motivasi
`/etc/sudoers` adalah **fail-closed**: satu kesalahan ketik sintaksis di `/etc/sudoers` atau `/etc/sudoers.d/*` menyebabkan `sudo` menolak *semua* peningkatan hak istimewa pada host, sehingga mengunci administrator. `visudo` memperoleh kunci eksklusif, mengedit salinan sementara, dan memvalidasi sintaksis sebelum melakukan.

#### B. Identitas Perintah
- **Biner:** `/usr/sbin/visudo`; paket `sudo`.

#### C. Tata Bahasa Sintaksis

```text
visudo [-c] [-f sudoers_file] [-q] [-s] [-V]
```


#### D. Penjelasan Token demi Token dari Perintah Nyata

```bash
sudo visudo -c -f /etc/sudoers.d/webops
```

- `sudo`: Naik ke `root` untuk membaca file sudoers `0440`.
- `visudo`: Memanggil `/usr/sbin/visudo`.
- `-c`: Mode centang saja (memvalidasi sintaksis tanpa membuka editor).
- `-f /etc/sudoers.d/webops`: Menargetkan file drop-in tertentu, bukan `/etc/sudoers` (menjalankan `sudo visudo -c` tanpa `-f` memeriksa `/etc/sudoers` DAN semua file `@includedir`).

#### E. Analisis Keputusan Rekayasa
- **Drop-in vs pengeditan `/etc/sudoers`:** Jangan pernah mengedit `/etc/sudoers` secara langsung dalam otomatisasi. Terapkan drop-in modular ke `/etc/sudoers.d/<team>` dengan mode `0440`, dan validasi dengan `visudo -c -f` sebelum berpindah ke `/etc/sudoers.d/`.

#### F. Semantik Input/Output
- **Input:** Buffer `$EDITOR` interaktif (atau file yang ada dengan `-c`).
- **Keluaran:** `parsed OK` dengan `-c`; pada kesalahan sintaksis selama pengeditan interaktif, mencetak nomor baris dan meminta `What now? (e)dit, e(x)it without saving, (Q)uit and save`.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
$ sudo visudo -c -f /etc/sudoers.d/webops
/etc/sudoers.d/webops: parsed OK
```


#### H. Variasi & Contoh Kontra
- **Pemeriksaan alias ketat:** `sudo visudo -c -s`.
- **Contoh balasan (melewati `visudo` dengan `tee`):** Menulis `broken line` langsung ke `/etc/sudoers.d/test` dengan `tee` akan segera merusak `sudo` untuk semua pengguna (`>>> /etc/sudoers.d/test: syntax error near line 1 <<<`).

#### I. Verifikasi & Pemecahan Masalah
- Verifikasi hak istimewa yang efektif untuk pengguna: `sudo -l -U alice`.
- Ingat `@includedir /etc/sudoers.d` **abaikan secara diam-diam** nama file yang berisi `.` (titik, seperti `app.conf`!) atau diakhiri dengan `~`. Beri nama drop-in `/etc/sudoers.d/webops`, bukan `webops.conf`.

#### J. Penemuan & Transfer
- `man 8 visudo`, `man 5 sudoers`.

---

## 8. Bahasa Konfigurasi

### 8.1 PAM (`/etc/pam.d/*`)

**Tata Bahasa Tingkat Karakter & Tingkat Semantik:**
Setiap baris non-komentar (`#`) memiliki **4 kolom yang dipisahkan spasi**:

```text
<module_type>  <control_flag>                <module_path>      [module_arguments...]
auth           required                      pam_env.so
auth           [success=1 default=ignore]    pam_unix.so        nullok
-session       optional                      pam_systemd.so
```


- **Kolom 1 (`module_type`):** `auth`, `account`, `password`, atau `session`. Tanda hubung di depan (`-session`) memberitahu `libpam` untuk mengabaikan baris secara diam-diam jika modul `.so` tidak diinstal.
- **Bidang 2 (`control_flag`):**
  - **Kata kunci sederhana:**
    - `required`: Harus berhasil; jika gagal, **lanjutkan** mengevaluasi modul yang tersisa sebelum mengembalikan kegagalan (mencegah kebocoran yang pemeriksaannya gagal).
    - `requisite`: Harus berhasil; jika gagal, **segera batalkan** dan kembalikan kegagalan.
    - `sufficient`: Jika berhasil (dan tidak ada `required` sebelumnya yang gagal), **segera berhasil** tumpukan; jika gagal, abaikan dan lanjutkan.
    - `optional`: Kegagalan diabaikan kecuali itu adalah satu-satunya modul di tumpukan.
  - **Sintaks lompatan dalam tanda kurung (`[status=action ...]`):** Memberikan lompatan aliran kontrol yang tepat:
    - `[success=1 default=ignore]`: Jika modul mengembalikan `PAM_SUCCESS`, lewati modul `1` berikutnya di tumpukan (`success=1`); untuk kode pengembalian lainnya (`default`), abaikan saja dan lanjutkan ke baris berikutnya.
    - `[success=done new_authtok_reqd=done default=die]`: `done` keluar dari tumpukan dengan sukses; `die` membatalkan tumpukan dengan kegagalan.
- **Cakupan & Warisan:**
  - **Debian/Ubuntu:** `@include common-auth` (dikelola oleh `pam-auth-update`).
  - **Keluarga RHEL:** `auth include system-auth` / `substack` (dikelola oleh `authselect`).
- **Perilaku Validasi & Kesalahan:** **Penutup gagal**—modul yang hilang (tanpa `-`) atau kesalahan sintaksis menolak autentikasi dan masuk ke `/var/log/auth.log` (Debian) atau `/var/log/secure` (RHEL). Selalu biarkan shell `root` aktif tetap terbuka saat menguji pengeditan PAM!

### 8.2 NSS (`/etc/nsswitch.conf`)

**Tata Bahasa Tingkat Karakter & Tingkat Semantik:**
Setiap baris memetakan `<database>:` (diakhiri titik dua) ke daftar backend `<source>` yang diurutkan, secara opsional dipisahkan oleh reaksi `[STATUS=action]`:

```text
passwd:     files systemd sss
group:      files systemd sss
hosts:      files dns myhostname
```


- **Reaksi Status:** `[NOTFOUND=return]` berhenti menelusuri jika sumber sebelumnya secara resmi melaporkan "tidak ditemukan" (bukannya beralih ke sumber berikutnya). Status yang valid: `SUCCESS`, `NOTFOUND`, `UNAVAIL`, `TRYAGAIN`; tindakan: `return`, `continue`, `merge`.
- **Validasi:** `getent passwd <user>` dan `getent hosts <host>`.

### 8.3 Sudoer (`/etc/sudoers` dan `/etc/sudoers.d/*`)

**Tata Bahasa Tingkat Karakter & Tingkat Semantik:**

```sudoers
# 1. Defaults (global or per-user/host)
Defaults env_reset, mail_badpass

# 2. Aliases (MUST be UPPERCASE)
User_Alias  WEB_ADMINS = alice, %webops
Cmnd_Alias  NGINX_CMDS = /usr/bin/systemctl reload nginx, /usr/sbin/nginx -t

# 3. User Specification Rule:
# <who>      <hosts>=(<runas_user>:<runas_group>) [TAG:]      <commands>
WEB_ADMINS   ALL=(root:root)                      NOPASSWD:   NGINX_CMDS
```


- **Awalan `%`:** `%webops` cocok dengan **grup** Unix (`webops`); tanpa `%`, itu cocok dengan nama pengguna.
- **Runas `(<user>:<group>)`:** `(ALL:ALL)` memungkinkan berjalan sebagai pengguna dan grup mana pun; `(root)` memungkinkan berjalan sebagai `root` saja.
- **Tag:** `NOPASSWD:` melewatkan perintah kata sandi; `NOEXEC:` memblokir `execve()` dari proses anak (mencegah lolosnya shell `:!bash` di dalam `less`/`vim`).
- **Prioritas:** **Pertandingan terakhir menang**—jika pengguna mencocokkan beberapa aturan, aturan pencocokan terakhir akan menggantikan tag sebelumnya (`NOPASSWD:` vs `PASSWD:`).
- **Petunjuk drop-in:** `@includedir /etc/sudoers.d` (secara historis `#includedir`, yang **bukan** merupakan komentar!). Ingat: file yang berisi `.` atau `~` diabaikan.

---

## 9. Instalasi dan Implementasi

```bash
# 1. Grant a non-root binary capability to bind port 80/443 without SUID root
sudo setcap 'cap_net_bind_service=+ep' /opt/sea-tools/bin/webprobe
getcap /opt/sea-tools/bin/webprobe

# 2. Configure shared team directory with SGID + default POSIX ACL
sudo groupadd -f webops
sudo mkdir -p /srv/web-config
sudo chown root:webops /srv/web-config
sudo chmod 2770 /srv/web-config
sudo setfacl -d -m g:webops:rwX /srv/web-config

# 3. Delegate least-privilege sudo rule via drop-in
sudo tee /etc/sudoers.d/webops >/dev/null <<'EOF'
%webops ALL=(root) NOPASSWD: /usr/bin/systemctl reload nginx, /usr/sbin/nginx -t
EOF
sudo chmod 0440 /etc/sudoers.d/webops
sudo visudo -c -f /etc/sudoers.d/webops
```


**Perbedaan Distribusi:**
- **Debian/Ubuntu:** Mencatat peristiwa auth/sudo ke `/var/log/auth.log` (jika `rsyslog` diinstal) dan `journald`; grup admin adalah `sudo`.
- **RHEL/Rocky/AlmaLinux:** Mencatat peristiwa auth/sudo ke `/var/log/secure` dan `journald`; grup admin adalah `wheel`.

---

## 10. Verifikasi dan Validasi

```bash
# 1. Verify file capabilities
getcap /opt/sea-tools/bin/webprobe
# Expected: /opt/sea-tools/bin/webprobe cap_net_bind_service=ep

# 2. Verify POSIX ACLs and default inheritance
getfacl /srv/web-config

# 3. Verify NSS resolution
getent passwd root
getent group webops

# 4. Verify sudoers syntax and effective user privileges
sudo visudo -c
sudo -l -U alice
```


---

## 11. Pemecahan masalah

### Alur Kerja Diagnostik 10 Langkah
1. Identifikasi apakah penolakannya adalah **VFS DAC/ACL**, **Capability**, **PAM auth/account**, **NSS lookup**, atau **sudo policy**.
2. Periksa identitas penelepon yang efektif: `id` (UID, GID, grup tambahan).
3. Periksa izin jalur lengkap dari `/` hingga target: `namei -l /path/to/file`.
4. Periksa `+` (POSIX ACL) atau `@` (xattr) di `ls -l`, dan jalankan `getfacl <file>` untuk memeriksa `mask::`.
5. Periksa kemampuan pada biner dan proses yang berjalan: `getcap <bin>` dan `grep Cap /proc/<PID>/status` (decode dengan `capsh --decode=<hex>`).
6. Uji resolusi NSS secara langsung: `getent passwd <user>` dan `getent group <group>`.
7. Periksa log PAM dan sudo: `journalctl -u sshd -u sudo -n 50` atau `/var/log/auth.log` (`/var/log/secure`).
8. Validasi `/etc/sudoers`: `sudo visudo -c` dan `sudo -l`.
9. Periksa flag pemasangan sistem file (`nosuid`, `noexec`, `noacl`): `findmnt -T <path>`.
10. Periksa status SSSD jika autentikasi perusahaan digunakan: `sssctl domain-status <domain>` dan `sssctl user-checks <user>`.

### Mode Kegagalan Umum

| Modus Kegagalan | Akar Penyebab | Perbaiki |
| :--- | :--- | :--- |
| **`setfacl` diberikan `rw-`, namun pengguna tetap mendapatkan `Permission denied`** | ACL `mask::` adalah `r--` (sering direset oleh `chmod` berikutnya). | `setfacl -m m::rwx <file>` atau hindari `chmod` pada file yang dikelola ACL. |
| **Skrip SUID (`chmod 4755 script.sh`) dijalankan sebagai pemanggil, bukan root** | Kernel Linux sengaja mengabaikan SUID/SGID pada skrip yang ditafsirkan `#!` untuk mencegah kondisi balapan. | Gunakan `sudo` dengan jalur perintah eksplisit atau pembungkus yang dikompilasi. |
| **`cap_net_bind_service` gagal pada layanan `systemd`** | `NoNewPrivileges=yes` atau `CapabilityBoundingSet=` dalam kemampuan penurunan file unit, atau pemasangan `nosuid`. | Periksa unit dengan `systemctl show <unit> -p CapabilityBoundingSet` dan gunakan `AmbientCapabilities=CAP_NET_BIND_SERVICE`. |
| **Pengguna yang ditambahkan ke grup `sudo`/`wheel` tetap tidak dapat `sudo`** | Pengguna belum memulai sesi login baru (`id` belum menampilkan grup baru). | Login ulang atau jalankan `newgrp <group>` (untuk grup utama). |

---

## 12. Keamanan

- **Prinsip Hak Istimewa Terkecil:** Lebih memilih `CAP_NET_BIND_SERVICE` (atau systemd `AmbientCapabilities=`) dibandingkan SUID `root`. Jangan pernah memberikan akses kepada `sudo` ke editor (`vim`, `less`, `nano`), juru bahasa (`python`, `bash`), atau `tar`/`find` tanpa `NOEXEC:`—mereka mengizinkan pelolosan shell yang sepele (`!bash`).
- **Selalu Gunakan Jalur Lengkap & Penyematan Argumen di `sudoers`:** Menulis `/usr/bin/systemctl reload nginx` mencegah pengguna menjalankan `systemctl edit` atau `systemctl start` pada layanan sewenang-wenang.
- **Keamanan PAM:** Jangan pernah mengedit `/etc/pam.d/system-auth` atau `common-auth` tanpa membiarkan sesi SSH/konsol `root` aktif tetap terbuka untuk mengembalikan kesalahan.
- **Risiko Wildcard di `sudoers`:** `/bin/cat /var/log/*` memungkinkan `cat /var/log/messages /etc/shadow`! Hindari `*` dalam argumen perintah `sudoers`.

---

## 13. Rekayasa Lanjutan

- **Arsitektur SSSD:** SSSD (backend `sssd_be` + `sssd_nss` + `sssd_pam` + `sssd_ssh` responder) memelihara cache lokal LDB (`/var/lib/sss/db/`), yang memungkinkan login dan aturan `sudo` untuk terus berfungsi bahkan ketika server Direktori Aktif/FreeIPA untuk sementara tidak dapat dijangkau.
- **Kemampuan Ambien (`CAP_AMBIENT`):** Kemampuan file (`setcap`) dihapus di `execve()` untuk pengguna non-root kecuali kemampuan tersebut ada dalam rangkaian **Diwarisi** + **Ambien**. `systemd` `AmbientCapabilities=` menyelesaikan ini dengan bersih tanpa menyentuh sistem file xattrs.

---

## 14. Laboratorium Praktek

### Lab B3.1: ACL POSIX, Kemampuan, dan Injeksi Kesalahan Sudoers

1. **Tujuan pembelajaran:** Konfigurasikan warisan ACL SGID + POSIX, terapkan `CAP_NET_BIND_SERVICE` ke biner, dan diagnosis masker ACL dan kesalahan `sudoers`.
2. **Pengetahuan yang dibutuhkan:** Bagian 3, 5, 7, 8, dan 11.
3. **Lingkungan yang diperlukan:** Linux VM/container dengan `acl`, `libcap2-bin`/`libcap`, `sudo`, `python3`.
4. **Topologi sistem:** Ruang pengguna lokal host tunggal + DAC/Kemampuan kernel.
5. **Paket penamaan:** `/tmp/sea-lab-b3/` dan pengguna uji `nobody`.
6. **Kondisi awal:** Akses root/sudo tersedia.
7. **Tugas:**
   - **Tugas A (POSIX ACL & Mask):** Buat `/tmp/sea-lab-b3/shared/doc.txt`, berikan `nobody` `rw-` melalui `setfacl -m u:nobody:rw`, lalu jalankan `chmod g-w doc.txt` dan periksa `getfacl doc.txt`.
   - **Tugas B (Kemampuan):** Salin `/usr/bin/python3` ke `/tmp/sea-lab-b3/pycap` (menggunakan `cp -L`), uji port pengikatan `88` sebagai pengguna yang tidak memiliki hak istimewa (gagal), lalu terapkan `sudo setcap 'cap_net_bind_service=+ep' /tmp/sea-lab-b3/pycap` dan uji ulang.
   - **Tugas C (Sudoers drop-in):** Buat `/etc/sudoers.d/sea_test` dengan `visudo -f` dan verifikasi dengan `visudo -c`.
8. **Perilaku yang diharapkan:** `chmod g-w` menurunkan ACL `mask::` menjadi `r--`, menyebabkan `getfacl` menampilkan `#effective:r--` untuk `nobody`. `pycap` mengikat port `88` setelah `setcap`.
9. **Perintah verifikasi & keluaran yang diharapkan:**
   - `getfacl /tmp/sea-lab-b3/shared/doc.txt` -> menampilkan `mask::r--` dan `user:nobody:rw- #effective:r--`.
   - `getcap /tmp/sea-lab-b3/pycap` -> `cap_net_bind_service=ep`.
10. **Skenario kegagalan (Injeksi Kesalahan):**
    - Kesalahan 1: Tulis baris yang tidak valid (`broken syntax here`) ke `/etc/sudoers.d/sea_bad` (langsung melalui `tee`, melewati `visudo`), jalankan `sudo -l` -> amati `sudo` gagal ditutup! Perbaiki segera dengan `rm` dari shell root terbuka Anda.
    - Kesalahan 2: Pasang `/tmp/sea-lab-b3/nosuid_mnt` dengan `mount -t tmpfs -o nosuid tmpfs ...`, salin `pycap` ke dalamnya, dan amati `cap_net_bind_service` diabaikan.
11. **Panduan pemecahan masalah sistematis:** Periksa `getfacl`, `getcap`, `findmnt -T`, dan `visudo -c` secara berurutan.
12. **Pembersihan dan pemulihan:** `sudo rm -f /etc/sudoers.d/sea_test /etc/sudoers.d/sea_bad`, `sudo umount /tmp/sea-lab-b3/nosuid_mnt 2>/dev/null || true`, `rm -rf /tmp/sea-lab-b3`.
13. **Eksperimen lebih lanjut:** Periksa `/proc/$$/status` `CapEff` / `CapBnd` dan dekode dengan `capsh --decode=`.

---

## 15. Penilaian

| Tingkat | Soal/Tugas Kompetensi | Jawaban yang Diharapkan/Kriteria Verifikasi |
| :--- | :--- | :--- |
| **Level 1 (Ingat)** | Mode oktal apa yang mewakili `rwxr-x---` dengan set bit SGID? | `2750` |
| **Level 2 (Pemahaman)** | Jelaskan perbedaan antara flag kontrol `required` dan `requisite` PAM. | Keduanya harus berhasil; `required` terus mengevaluasi sisa tumpukan sebelum gagal, sedangkan `requisite` segera dibatalkan setelah kegagalan. |
| **Tingkat 3 (Aplikasi)** | Berikan biner `nginx` kemampuan untuk mengikat port `< 1024` tanpa berjalan sebagai root, dan verifikasi. | `sudo setcap 'cap_net_bind_service=+ep' /usr/sbin/nginx && getcap /usr/sbin/nginx` |
| **Level 4 (Analisis)** | Seorang pengguna terdaftar di `getfacl data.csv` dengan `user:bob:rw-`, namun Bob mendapat `Permission denied` saat menulis. `ls -l` menunjukkan `-rw-r--r--+`. Mengapa? | ACL `mask::` adalah `r--` (kemungkinan diturunkan sebesar `chmod`), membatasi izin efektif Bob di `r--`. Perbaiki dengan `setfacl -m m::rw data.csv`. |
| **Level 5 (Sintesis)** | Rancang arsitektur identitas dan hak istimewa untuk 200 server Linux yang bergabung dengan Direktori Aktif, yang memerlukan cache login offline, tidak ada kata sandi `root` yang dibagikan, dan `sudo` dengan hak istimewa paling rendah untuk DBA. | Gunakan `SSSD` (`nsswitch.conf`: `files sss`, PAM: `pam_sss.so`) untuk cache AD/Kerberos; nonaktifkan login root SSH; memetakan grup AD `%db_admins` di `/etc/sudoers.d/dba` menggunakan `visudo -c` dengan jalur biner yang tepat dan `NOEXEC:`. |

---

## 16. Referensi

1. **Linux `man-pages`**: `credentials(7)`, `capabilities(7)`, `acl(5)`, `getfacl(1)`, `setfacl(1)`, `getcap(8)`, `setcap(8)`, `nsswitch.conf(5)`, `pam(8)`, `pam.conf(5)`, `sudoers(5)`, `visudo(8)`, `sssd(8)`
2. **Panduan Administrator Sistem Linux-PAM**: http://www.linux-pam.org/Linux-PAM-html/Linux-PAM_SAG.html
3. **Dokumentasi Proyek Sudo**: https://www.sudo.ws/docs/man/sudoers.man/
4. **Dokumentasi Hulu SSSD**: https://sssd.io/docs/
