---
i18n:
  source: subjects/automation/g1-bash-and-text-processing.md
  source_hash: ca418f18cbe3
  status: translated
---

# G1: Skrip Bash dan Pemrosesan Teks

## 1. Pendahuluan dan Definisi Masalah

### Apa Itu
**Bash** (*Bourne-Again SHell*) adalah penerjemah bahasa perintah dan lingkungan skrip yang sesuai dengan POSIX, dipasangkan dengan rantai alat pemrosesan teks Unix (`grep`, `sed`, `awk`, `find`, `xargs`, dan pemroses data terstruktur modern seperti `jq`). Bersama-sama, mereka membentuk bidang kendali universal untuk mengotomatisasi administrasi sistem operasi, membangun pipeline, analisis log, dan menyatukan logika di seluruh sistem Linux dan mirip Unix.

### Masalah Apa yang Dipecahkan
Sistem operasi mengekspos ribuan utilitas tujuan tunggal yang terpisah (`ip`, `systemctl`, `df`, `curl`, `openssl`) dan aliran teks tidak terstruktur atau semi-terstruktur (`/proc`, `/var/log`, API JSON, ekspor CSV/TSV). Tanpa shell yang dapat diprogram dan pipeline pemrosesan aliran:
- Tugas administratif memerlukan interaksi manual yang berulang dan rawan kesalahan.
- Output dari satu alat tidak dapat difilter, diubah, dan dimasukkan ke alat lain tanpa menulis program C/Go/Python yang dikompilasi untuk tugas-tugas lem yang sepele.
- Lingkungan bootstrapping yang tidak memiliki runtime tingkat tinggi (Python, Ansible, Go)—seperti initramf, shell penyelamat, titik masuk container, dan data pengguna cloud-init—tidak mungkin dilakukan.

### Mengapa Masalah Itu Ada
Filosofi Unix ("menulis program yang melakukan satu hal dan melakukannya dengan baik; menulis program untuk bekerja sama; menulis program untuk menangani aliran teks, karena itu adalah antarmuka universal") dengan sengaja memisahkan alat. Shell adalah *orchestrator* yang menghubungkan proses independen ini melalui deskriptor file, pipa, sinyal, dan kode keluar.

### Alternatif dan Rekayasa Trade-off: Bash vs. Python vs. Ansible

Memilih alat otomatisasi yang tepat adalah keputusan arsitektural, bukan masalah preferensi pribadi:

| Alat / Waktu Proses | Kekuatan | Kelemahan | Kasus Penggunaan Terbaik |
| :--- | :--- | :--- | :--- |
| **POSIX `sh` (`dash`)** | Jejak minimal, startup cepat, universal di seluruh init/container | Tanpa array, tanpa `[[ ]]`, tanpa substitusi proses, tanpa `pipefail` | Skrip boot, skrip portabel `/bin/sh`, wadah minimal |
| **GNU `bash`** | Bawaan yang kaya, array, array asosiatif, `[[ ]]`, `pipefail`, di mana-mana | Mengutip jebakan, lambat untuk loop CPU yang ketat, struktur data yang lemah | Administrasi sistem, lem CI, pembungkus, orkestrasi saluran teks |
| **Piton** | Struktur pengetikan/data yang kuat, stdlib yang kaya, pengecualian, dapat dipelihara | Memerlukan runtime, lebih bertele-tele untuk alur proses sederhana | Logika bisnis yang kompleks, API, otomatisasi >150 baris, tugas berat YAML/JSON |
| **Mungkin** | Konvergensi keadaan yang diinginkan idempoten, inventaris, orkestrasi SSH, Vault | Startup lebih lambat per tugas, memerlukan Python sesuai target | Manajemen konfigurasi multi-host, penyediaan OS/layanan berulang |
| **Pergi / Karat** | Biner tunggal yang dikompilasi, kinerja tinggi, konkurensi, keamanan memori | Diperlukan langkah kompilasi, berlebihan untuk lem OS ad-hoc | Daemon produksi, alat CLI, parser teks/log throughput tinggi |

**Heuristik Keputusan (Kapan Beralih dari Bash)**:
- **Bash → Python**: Beralih segera setelah skrip Anda memerlukan struktur data bersarang (pohon JSON/YAML), penomoran halaman/percobaan ulang API HTTP, matematika floating-point, atau melebihi ~150 baris percabangan non-sepele. Di Bash, setiap manipulasi string atau loop aritmatika berisiko terhadap bug pemecah kata atau badai `fork()`.
- **Bash → Ansible**: Beralih segera setelah Anda mengonfigurasi mesin *jarak jauh* atau mengubah status OS berulang kali (`apt install`, mengedit file `/etc/`, memulai ulang unit `systemd`). Skrip Bash yang menjalankan `echo "line" >> /etc/foo.conf` bersifat **imperatif dan non-idempoten** (menjalankannya dua kali akan merusak file); `lineinfile` / `template` Ansible bersifat **deklaratif dan konvergen**.
- **Bash tetap menjadi raja** untuk: pembungkus kontainer `ENTRYPOINT`, kait `systemd` `ExecStartPre`, lem langkah CI/CD, dan pipeline streaming Unix (`find | xargs | jq`).

---

## 2. Sejarah dan Terminologi

### Evolusi
1. **Thompson Shell (1971)**: Shell Unix pertama (`sh`) di V1 Unix; memperkenalkan sintaks pengalihan `<`, `>`, dan `|`.
2. **Bourne Shell (1977–1979)**: Ditulis oleh Stephen Bourne di Bell Labs untuk V7 Unix; memperkenalkan aliran kontrol (`if`/`fi`, `case`/`esac`, `for`, `while`), substitusi perintah, dan variabel lingkungan.
3. **KornShell (`ksh`, 1983)**: David Korn menambahkan kontrol pekerjaan, array, `[[ ... ]]`, dan evaluasi aritmatika `(( ... ))`.
4. **POSIX.2 / POSIX.1-2001+**: Menstandarkan perilaku Bahasa Perintah Shell (`sh`), `grep`, `sed`, dan `awk` di seluruh vendor Unix.
5. **GNU Bash (1989)**: Ditulis oleh Brian Fox untuk Proyek GNU (kemudian dikelola oleh Chet Ramey) sebagai perangkat lunak bebas pengganti shell Bourne, menggabungkan fitur dari `ksh` dan `csh`.

### Keputusan Desain Utama
- **Semuanya berupa string (secara default)**: Variabel menampung string byte; aritmatika integer atau pengindeksan array memerlukan konteks sintaksis eksplisit (`$(( ))`, `declare -a`).
- **Pemisahan kata dan perluasan nama jalur (globbing)**: Ekspansi tanpa tanda kutip mengalami pemisahan `IFS` dan penggumpalan nama file—sebuah kenyamanan interaktif historis yang merupakan sumber #1 bug skrip.
- **Eksekusi yang berpusat pada proses**: Perintah eksternal memunculkan proses anak melalui `fork()` + `execve()`, berkomunikasi melalui status keluar (8-bit unsigned integer) dan aliran byte (FDs 0, 1, 2).

### Mekanisme Shell dan Primitif Eksekusi
Memahami otomasi shell menuntut penguasaan bagaimana bash memanipulasi proses, memori, dan stream pada batas sistem operasi:
- **Builtin vs. Perintah Eksternal**: Perintah seperti `cd`, `echo`, `printf`, `read`, `export`, `trap`, dan `set` dieksekusi langsung di dalam memori shell tanpa memanggil `fork()` atau `execve()`. Menjalankan biner eksternal mengharuskan pembuatan proses anak dan penggantian ruang alamat memorinya.
- **Eksekusi Subshell**: Dibuat secara eksplisit via `(...)`, secara implisit dalam pipeline (`cmd1 | cmd2`), atau saat substitusi perintah (`$(...)`). Subshell mewarisi salinan lingkungan induk, namun setiap modifikasi variabel, perpindahan direktori, atau manipulasi deskriptor file di dalam subshell akan lenyap saat subshell berakhir.
- **Protokol Status Keluar**: Setiap proses yang selesai mengembalikan integer 8-bit (`0`–`255`) via `exit(status)` yang dikumpulkan oleh `waitpid()`. Dalam konvensi shell Unix, `0` melambangkan keberhasilan, sedangkan nilai bukan nol menandakan kondisi kesalahan.
- **Sinyal Kernel**: Pemberitahuan asinkron OS yang dikirimkan ke proses (`SIGINT`, `SIGTERM`, `SIGHUP`, `SIGPIPE`, `SIGCHLD`). Skrip yang tangguh menggunakan handler `trap` untuk menangkap sinyal ini dan membersihkan file sementara atau lockfile secara aman.
- **Mesin Regular Expression (`BRE` / `ERE` / `PCRE`)**: Filter teks mengandalkan mesin pencocokan yang berbeda. Basic Regular Expressions (standar POSIX) memperlakukan meta-karakter secara literal kecuali di-escape; Extended Regular Expressions mendukung `+`, `?`, dan `|` secara native; Perl-Compatible Regular Expressions (`libpcre2` yang digunakan oleh `grep -P`) menyediakan asersi lookahead dan pencocokan non-greedy.
- **Internal Field Separator (`IFS`)**: Variabel shell (default berupa spasi, tab, dan baris baru: `$' \t\n'`) yang mengatur bagaimana ekspansi parameter tanpa tanda kutip dan builtin `read` memecah aliran byte menjadi kata-kata diskrit.
- **Deskriptor File (`FD`)**: Handle integer yang dikelola oleh kernel per tabel proses (`0` untuk `stdin`, `1` untuk `stdout`, `2` untuk `stderr`). Pengalihan (redirection) shell mengubah deskriptor ini melalui `dup2()` sebelum mengeksekusi perintah target.

---

## 3. Dasar-dasar

### 3.1 Model Eksekusi Bash dan Perintah Ekspansi

- **Masalah**: Insinyur sering menganggap Bash mengevaluasi baris dari kiri ke kanan seperti Python atau C—jadi `echo {1..$n}` atau `files="a b.txt"; rm $files` mengejutkan mereka dengan menggagalkan atau menghapus file yang salah.
- **Model Mental**: Bash adalah **praprosesor makro multi-pass** pertama dan runner perintah kedua. Sebelum biner apa pun dieksekusi melalui `execve()`, Bash mengubah teks mentah Anda melalui pipeline 12 tahap tetap, mengubah satu string menjadi array token argumen diskrit `argv[]`.
- **Mekanisme (Urutan 12 Tahap Ketat)**:
  1. **Tokenisasi & Pengakuan Kutipan**: Membagi masukan menjadi kata dan operator (`|`, `&&`, `;`, `>`), melacak batas kutipan.
  2. **Ekspansi Alias** (shell interaktif secara default; dinonaktifkan dalam skrip kecuali `shopt -s expand_aliases`).
  3. **Ekspansi Brace**: `{a,b,c}` atau `{1..5}` (Ekstensi Bash—terjadi *sebelum* perluasan parameter).
  4. **Ekspansi Gelombang Laut**: `~`, `~user`.
  5. **Parameter dan Ekspansi Variabel**: `$var`, `${var:-default}`, `${#var}`, `${var//pat/rep}`.
  6. **Pergantian Perintah**: `$(command)` (lebih disukai, dapat disarangkan) atau `` `command` `` (warisan).
  7. **Ekspansi Aritmatika**: `$(( expression ))`.
  8. **Proses Substitusi**: `<(command)` dan `>(command)` (ekstensi Bash menggunakan `/dev/fd/N` atau FIFO).
  9. **Pemisahan Kata**: Memindai hasil langkah 5–7 (yang **tidak** di dalam tanda kutip ganda) dan memisahkannya pada `$IFS`.
  10. **Ekspansi Nama Jalur (Globbing)**: Memperluas `*`, `?`, `[...]` yang tidak dikutip pada sistem file.
  11. **Penghapusan Kutipan**: Menghapus `'`, `"`, dan `\` yang tidak lolos dari argumen terakhir.
  12. **Redirection & Execution**: Menyiapkan FD (`>`, `<`, `2>&1`, `<<EOF`), lalu menyelesaikan jenis perintah: Fungsi → Bawaan → biner `$PATH` (`execve`).

- **Contoh & Dekonstruksi Minimal**:
  ``` pesta
  n=3
  echo {1..$n} # Keluaran: {1..3} (BUKAN 1 2 3!)
  file="laporan saya.txt"
  ls $file # Gagal: ls mencoba membuka 'saya' dan 'report.txt'
  ls "$file" # Berhasil: 1 argumen "laporan saya.txt"
  ```
  - Mengapa `{1..$n}` gagal: Tahap 3 (Ekspansi Brace) berjalan *sebelum* Tahap 5 (Ekspansi Variabel). Pada Tahap 3, `$n` masih berupa `$n` literal, bukan bilangan bulat, jadi ekspansi brace tidak menghasilkan apa pun.
  - Mengapa `ls $file` gagal: Tahap 5 menggantikan `my report.txt`; karena `$file` tidak diberi tanda kutip, Tahap 9 (Pemisahan Kata) terbagi menjadi spasi (`$IFS`), mengubah satu variabel menjadi dua elemen `argv` (`argv[1]="my"`, `argv[2]="report.txt"`).
- **Mode Kegagalan (Injeksi Globbing)**: Jika `pattern="*.log"` tidak diberi tanda kutip di `echo $pattern`, Tahap 5 menghasilkan `*.log` dan Tahap 10 (Globbing) memperluasnya terhadap nama file direktori saat ini! Selalu kutip ganda ekspansi variabel (`"$pattern"`).

### 3.2 Aturan Kutipan

| Sintaks | Arti |
| :--- | :--- |
| `'literal'` (Kutipan tunggal) | Mempertahankan nilai literal **setiap** karakter; tidak dapat berisi satu kutipan pun meskipun di-escape. |
| `"$var"` (Kutipan ganda) | Mencegah pemisahan kata dan penggumpalan; **mengizinkan** pelolosan `$var`, `$(cmd)`, `$(( ))`, dan `\` (`\"`, `\\`, `\$`). |
| `$'...\n...'` (kutipan ANSI-C) | Menafsirkan pelolosan garis miring terbalik (`\n`, `\t`, `\x1b`, `\0`, `\'`). |
| `\` (Garis Miring Balik) | Meloloskan diri dari karakter berikut (di luar tanda kutip tunggal). |

- **Model Mental**: Bayangkan kutipan sebagai **perisai** yang menonaktifkan tahapan tertentu dari alur 12 tahap. Tanda kutip tunggal (`'...'`) menonaktifkan *semua* perluasan (Tahap 3–10). Tanda kutip ganda (`"..."`) menonaktifkan Brace Expansion (3), Tilde (4), Word Splitting (9), dan Globbing (10), namun tetap mengizinkan ekspansi Parameter (5), Command (6), dan Arithmetic (7).

### 3.3 Ekspresi Reguler: BRE vs. ERE vs. PCRE

- **Masalah**: Penulisan `grep '(err|warn)+'` menghasilkan nol kecocokan meskipun baris berisi `err`, karena `grep` defaultnya adalah **BRE** dengan `(`, `|`, dan `+` adalah karakter literal, bukan metakarakter.
- **Model Mental**: Mesin regex adalah mesin status yang mencocokkan pola dalam teks. Alat Unix yang berbeda secara historis menerapkan dialek metakarakter yang berbeda—yang berubah antara BRE, ERE, dan PCRE adalah **karakter mana yang memerlukan garis miring terbalik `\` untuk menjadi spesial**.

| Fitur | BRE (`grep`, `sed` bawaan) | SEBELUMNYA (`grep -E`, `sed -E`, `awk`) | PCRE (`grep -P`, Perl, Python `re`) |
| :--- | :--- | :--- | :--- |
| **Pengelompokan** | `\(abc\)` | `(abc)` | `(abc)` / `(?:abc)` yang tidak menangkap |
| **Pergantian** | `\|` (ekstensi GNU; bukan POSIX BRE) | `a|b` | `a|b` |
| **Penghitung** | `\+`, `\?`, `\{m,n\}` | `+`, `?`, `{m,n}` | `+`, `?`, `{m,n}`, `+?` malas, `*?` |
| **Kelas karakter** | `[[:digit:]]`, `[[:alpha:]]` | `[[:digit:]]`, `[[:alpha:]]` | `\d`, `\w`, `\s`, `[[:digit:]]` |
| **Pencarian** | Tidak didukung | Tidak didukung | `(?=...)`, `(?!...)`, `(?<=...)` |
| **Tipe mesin** | Hibrid NFA / DFA (GNU grep menggunakan Boyer-Moore + DFA) | DFA / NFA | Mundur NFA (rentan terhadap ReDoS jika tidak dipercaya) |

- **Contoh Minimal (Mencocokkan `ERROR` atau `WARN` diikuti 1+ digit)**:
  - BRE (`grep`): `grep '\(ERROR\|WARN\) [0-9]\+' app.log`
  - SEBELUM (`grep -E`): `grep -E '(ERROR|WARN) [0-9]+' app.log`
  - PCRE (`grep -P`): `grep -P '(?:ERROR|WARN) \d+' app.log`
- **Mode Kegagalan**: Menjalankan `grep -P` di Alpine Linux (`busybox grep`) atau macOS gagal karena PCRE (`libpcre2`) adalah ekstensi GNU/opsional, sedangkan `-E` (ERE) adalah standar POSIX.

---

## 4. Arsitektur

### Proses Shell, Alur, dan Topologi Deskriptor File

```mermaid
flowchart LR
    subgraph Parent["Parent Bash Process (PID 1000)"]
        P_FD0["FD 0: /dev/pts/0"]
        P_FD1["FD 1: /dev/pts/0"]
        P_FD2["FD 2: /dev/pts/0"]
    end

    subgraph Pipe["Kernel Pipe Buffer (64 KiB default)"]
        R_END["Read End"]
        W_END["Write End"]
    end

    subgraph Sub1["Subshell 1: grep -E 'ERROR' /var/log/syslog (PID 1001)"]
        S1_FD0["FD 0: /var/log/syslog"]
        S1_FD1["FD 1 -> Pipe Write"]
        S1_FD2["FD 2 -> /dev/pts/0"]
    end

    subgraph Sub2["Subshell 2: jq -r '.msg' (PID 1002)"]
        S2_FD0["FD 0 <- Pipe Read"]
        S2_FD1["FD 1 -> out.txt (O_WRONLY|O_CREAT|O_TRUNC)"]
        S2_FD2["FD 2 -> /dev/pts/0"]
    end

    Parent -->|fork + pipe2| Sub1
    Parent -->|fork| Sub2
    S1_FD1 --> W_END
    W_END --> R_END
    R_END --> S2_FD0
```


### Batasan Arsitektur Utama
- **Interaktif vs. Non-Interaktif**: Shell interaktif membaca dari TTY, mengaktifkan kontrol pekerjaan (`set -m`), membaca `~/.bashrc`, dan mengabaikan `SIGTERM`/`SIGQUIT`. Skrip non-interaktif menonaktifkan kontrol pekerjaan, tidak mengambil sumber `~/.bashrc`, dan berhenti pada sinyal yang tidak tertangani.
- **Aliran Kontrol vs. Aliran Data**: Aliran kontrol didorong oleh kode keluar (`$?`) dan sinyal; aliran data didorong oleh aliran byte di seluruh deskriptor file (`0`, `1`, `2`, dan FD khusus `3`–`9`).
- **Isolasi Subkulit**: Setiap tahapan pipeline (`cmd1 | cmd2`) berjalan dalam subkulit terpisah (kecuali `shopt -s lastpipe` diatur dalam Bash non-interaktif). Akibatnya, `echo foo | read bar` menyetel `bar` di subkulit yang sekarat, membiarkan `bar` tidak disetel di subkulit induknya.

---

## 5. Mekanisme Internal

### 5.1 Siklus Hidup Proses (`fork`, `execve`, `waitpid`)
1. Saat Bash mengeksekusi biner eksternal (misalnya `/usr/bin/awk`), ia memanggil `fork()` (atau `clone()` di Linux) untuk menduplikasi ruang alamatnya sendiri menggunakan halaman Copy-on-Write (CoW).
2. Dalam proses anak, Bash menerapkan pengalihan menggunakan `dup2()` (mis., `dup2(pipe_write_fd, STDOUT_FILENO)`) dan menutup deskriptor pipa yang tidak digunakan.
3. Anak tersebut memanggil `execve("/usr/bin/awk", argv, envp)`, mengganti gambar memorinya dengan biner ELF.
4. Orang tua memanggil `waitpid()` untuk mengambil anak dan mengekstrak status keluarnya (`WIFEXITED` → `WEXITSTATUS`, atau `WIFSIGNALED` → `128 + WTERMSIG`).

### 5.2 Penanganan Sinyal dan `trap`
- Jika seorang anak dibunuh oleh `SIGTERM` (sinyal 15), Bash melaporkan status keluarnya sebagai `128 + 15 = 143`. Jika dibunuh oleh `SIGKILL` (9), `128 + 9 = 137`.
- `trap 'cleanup' EXIT INT TERM` mendaftarkan handler di tabel sinyal Bash.
  - **`EXIT`** (sinyal semu 0): Berjalan setiap kali shell keluar secara normal atau melalui `exit` (dan jika terjadi kegagalan `set -e`).
  - **`ERR`** (sinyal semu): Berjalan ketika perintah keluar bukan nol (kecuali dilindungi oleh `if`, `while`, `||`, `&&`). Diwarisi oleh fungsi/subkulit hanya ketika `set -E` (`errtrace`) diaktifkan.
  - **`RETURN`** (sinyal semu): Berjalan ketika fungsi atau skrip bersumber kembali (memerlukan `set -T` / `functrace` untuk pewarisan).
- **Detail kernel penting**: Jika Bash menunggu pada proses eksternal latar depan (`sleep 60`), sinyal yang terperangkap (`SIGTERM`) **antri** hingga proses latar depan keluar! Untuk membuat jebakan responsif selama menunggu lama, jalankan turunan di latar belakang dan `wait "$pid"` (karena `wait` dapat diinterupsi oleh sinyal yang terperangkap).

### 5.3 Mode Ketat: Internal `set -euo pipefail`
- **`set -e` (`errexit`)**: Membatalkan skrip jika perintah sederhana keluar bukan nol, **kecuali** ketika perintah tersebut merupakan bagian dari kondisi `if`/`elif`/`while`/`until`, bagian dari Daftar `&&`/`||` (kecuali perintah terakhir), dinegasikan dengan `!`, atau di dalam subkulit yang status keluarnya diuji. **Gotcha**: `local x=$(false)` mengembalikan `0` karena `local` sendiri berhasil! Selalu pisahkan deklarasi dan penugasan: `local x; x=$(false)`.
- **`set -u` (`nounset`)**: Memperlakukan perluasan variabel/parameter yang tidak disetel sebagai kesalahan (status keluar 1). Gunakan `${VAR:-}` untuk variabel opsional. (Di Bash <4.4 yang lebih lama, array kosong `"${arr[@]}"` memicu `nounset`; diperbaiki di Bash 4.4+.)
- **`set -o pipefail`**: Mengubah status keluar alur dari status perintah *terakhir* menjadi status perintah *paling kanan* yang keluar bukan nol (atau `0` jika semuanya berhasil). **Mengerti**: `grep -q` atau `head -n 1` menutup ujung baca pipa lebih awal, menyebabkan penulis upstream (misalnya, `yes` atau `cat bigfile`) menerima `SIGPIPE` (keluar 141), yang dianggap oleh `pipefail` sebagai kegagalan!

### 5.4 Aliran, Model Eksekusi `sed`, `awk`, dan `jq`
- **`grep`**: Memindai input baris demi baris (atau dibatasi NUL dengan `-z`), mengompilasi regex ke DFA/NFA, dan menggunakan lompatan substring jalur cepat Boyer-Moore-Horspool.
- **`sed`**: Editor aliran yang beroperasi pada dua buffer—**Pattern Space** (baris saat ini) dan **Hold Space** (scratch buffer)—mengeksekusi siklus baca → jalankan skrip → cetak (kecuali `-n`) → kosongkan ruang pola.
- **`awk`**: Bahasa tindakan pola (`pattern { action }`). Membaca catatan (`RS`, `\n` default), membagi setiap catatan ke dalam bidang (`$1..$NF`) menggunakan `FS` (spasi putih default), mengeksekusi `BEGIN { }` satu kali sebelum input, blok tindakan pola per catatan, dan `END { }` setelah EOF.
- **`jq`**: Mengompilasi ekspresi filter ke dalam bytecode yang dieksekusi oleh VM berbasis tumpukan melalui nilai JSON yang diurai (atau token streaming dengan `--stream`), menghasilkan nol atau lebih nilai output per nilai input.

---

## 6. Ketergantungan

| Ketergantungan | Komponen / Paket | Mengapa Diperlukan |
| :--- | :--- | :--- |
| **Kernel Linux** | `fork`/`clone`, `execve`, `pipe2`, `dup2`, `wait4`, `rt_sigaction`, `/proc/self/fd` | Pembuatan proses, pipa IPC, pengalihan FD, pengiriman sinyal, dan substitusi proses `/dev/fd`. |
| **Perpustakaan GNU C (`glibc`)** | `libc.so.6`, `libdl`, `libtinfo`/`ncurses` (baris baca) | Pembungkus syscall, lokal (`LC_ALL`/`LANG` memengaruhi regex & penyortiran), pengeditan baris interaktif. |
| **GNU Coreutils & Findutils** | `coreutils`, `findutils` (`find`, `xargs`) | Manipulasi file, `printf`, `env`, `mktemp`, `sort`, `cut`, `tr`, `find`, `xargs`. |
| **Pemroses Teks & JSON** | `grep`, `sed`, `gawk`, `jq` | Pencocokan pola, pengeditan aliran, pemrosesan kolom/laporan, penguraian JSON. |
| **Sistem file `/tmp` & `/dev/fd`** | `tmpfs` atau `/tmp` yang dapat ditulis, `procfs` | Dokumen di sini (`<<EOF` di Bash lama <5.1 menggunakan `/tmp/sh-thd.*` sebelum beralih ke pipa untuk dokumen kecil) dan `<(cmd)`. |

---

## 7. Antarmuka Baris Perintah (Referensi 13 Dimensi + Pedagogi 10 Bagian)

### 7.1 `bash`

#### Referensi Cepat 13 Dimensi
| Dimensi | Analisis |
| :--- | :--- |
| **1. Identitas biner** | `/usr/bin/bash` (dihubungkan dengan `/bin/bash`); paket `bash` (Debian/Ubuntu dan keluarga RHEL). |
| **2. Tujuan & masalah terpecahkan** | Penerjemah perintah interaktif dan pelaksana skrip yang dapat diprogram mengatur proses dan saluran OS. |
| **3. Tata bahasa sintaksis** | `bash [GNU long options] [options] [command_string \| script_file [args...]]` |
| **4. Opsi & pengubah** | `-c "cmd"` (eksekusi string), `-e` (`errexit`), `-u` (`nounset`), `-o pipefail`, `-x` (`xtrace` jejak debug), `-n` (hanya pemeriksaan sintaksis `noexec`), `-l` (shell login), `-i` (interaktif). |
| **5. Masukan** | File skrip, string `-c`, atau `stdin`; variabel lingkungan (`PATH`, `IFS`, `BASH_ENV`, `PS4`). |
| **6. Keluaran** | `stdout` dari perintah yang dijalankan; `stderr` untuk diagnostik shell dan `xtrace` (`+ cmd` diawali dengan `$PS4`). |
| **7. Efek samping** | Memunculkan proses anak, mengubah sistem file melalui pengalihan/perintah, memodifikasi lingkungan/direktori kerja dalam proses saat ini. |
| **8. Izin** | Dieksekusi sebagai pemanggilan UID/GID; bit setuid pada skrip `#!` diabaikan oleh kernel Linux demi keamanan. |
| **9. Status keluar** | Status keluar dari perintah terakhir yang dijalankan; `126` (izin ditolak / tidak dapat dieksekusi), `127` (perintah tidak ditemukan), `128+N` (dimatikan oleh sinyal `N`), `2` (kesalahan sintaksis/penggunaan). |
| **10. Verifikasi** | `bash -n script.sh` (pemeriksaan sintaksis), `shellcheck script.sh` (analisis statis), `PS4='+ ${BASH_SOURCE}:${LINENO}: ' bash -x script.sh`. |
| **11. Diagnosis kesalahan** | `syntax error near unexpected token` (kutipan tidak tertutup atau `fi`/`done` hilang); `unbound variable` (`set -u` menekan var yang tidak disetel); `bad interpreter: No such file or directory` (baris CRLF `\r\n` diakhiri dengan shebang). |
| **12. Penemuan** | `man bash`, `help <builtin>` (misalnya, `help set`, `help test`), `type -a <cmd>`, `apropos shell`. |
| **13. Catatan distribusi** | Debian/Ubuntu: `/bin/sh` adalah **`dash`** (POSIX ketat, lebih cepat, tanpa `[[ ]]` atau array). RHEL/Rocky/Alma: `/bin/sh` adalah symlink ke **`bash`** (berjalan dalam mode POSIX ketika dipanggil sebagai `sh`). |

#### Pedagogi Perintah 10 Bagian: `bash`
- **SEBUAH. Masalah & Motivasi**: Menjalankan skrip melalui `./deploy.sh` menyembunyikan kegagalan perantara (`cd` yang gagal atau variabel yang tidak disetel menyebabkan `rm -rf` menghapus direktori yang salah) dan tidak memberikan visibilitas mengenai argumen diperluas apa yang diteruskan ke perintah selama insiden.
- **B. Identitas Perintah**: `/usr/bin/bash` (GNU Bourne-Again SHell, paket `bash`), penerjemah perintah superset POSIX.
- **C. Tata Bahasa Sintaks**: `bash [options] [-c command_string | script_file [arg1 ...]]`
- **D. Penjelasan Token demi Token**:
  ``` pesta
  PS4='+ [${LINENO}] ' bash -Eeuo pipefail -x ./deploy.sh prod
  ```
  - `PS4='+ [${LINENO}] '` — Menyetel variabel lingkungan awalan prompt `xtrace` untuk pemanggilan tunggal ini (menampilkan nomor baris sebelum setiap perintah yang dilacak).
  - `bash` — Memanggil biner GNU Bash melalui `$PATH`.
  - `-E` (`errtrace`) — Menyebarkan jebakan `ERR` ke dalam fungsi dan subkulit.
  - `-e` (`errexit`) — Segera keluar jika perintah yang tidak dijaga menghasilkan nilai bukan nol.
  - `-u` (`nounset`) — Dibatalkan dengan keluar `1` jika variabel yang tidak disetel diperluas.
  - `-o pipefail` — Menetapkan status keluar pipa ke tahap kegagalan paling kanan, bukan tahap terakhir.
  - `-x` (`xtrace`) — Mencetak setiap perintah yang diperluas ke `stderr` sebelum menjalankannya.
  - `./deploy.sh` — File skrip dibaca oleh Bash (`$0`).
  - `prod` — Argumen posisi diteruskan ke skrip sebagai `$1`.
- **E. Analisis Keputusan Rekayasa**: Memanggil `bash -x` dari CLI menghindari pengeditan sementara skrip (dan secara tidak sengaja memasukkan `set -x` ke Git, yang dapat membocorkan rahasia di log CI). Menggunakan `bash -n` alih-alih `-x` akan mem-parsing AST tanpa menjalankan efek samping.
- **F. Semantik Input/Output**: Membaca byte skrip dari `./deploy.sh`; menulis perintah yang dilacak yang diawali dengan `$PS4` ke `stderr` (FD 2) sehingga saluran data `stdout` (FD 1) tetap tidak rusak.
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi**:
  ``` pesta
  printf '#!/usr/bin/env bash\nname="world"\necho "halo $nama"\n' > /tmp/hi.sh
  PS4='+ [${LINENO}] ' bash -euo pipefail -x /tmp/hi.sh
  # stderr: + [2] nama=dunia
  # stderr: + [3] gema 'halo dunia'
  # stdout: halo dunia
  ```
- **H. Variasi & Contoh Kontra**:
  - *Variasi*: `bash -n /tmp/hi.sh` → hanya mengurai sintaksis, tidak mencetak apa pun, keluar dari `0`.
  - *Contoh tandingan*: `sh /tmp/hi.sh` di Debian/Ubuntu memanggil `dash`, yang gagal dengan `Illegal option -o pipefail` karena `pipefail` tidak ada di POSIX `sh` (hingga POSIX.1-2024).
- **SAYA. Verifikasi & Pemecahan Masalah**: Jika `bash -x` tidak mencetak apa pun, periksa apakah skrip dipanggil melalui `sh` atau apakah `exec 2>/dev/null` dialihkan ke `stderr`. Selalu jalankan `shellcheck` bersama `bash -n`.
- **J. Penemuan & Transfer**: `man bash` (bagian `SHELL BUILTIN COMMANDS` → `set`), `help set`. Flag `-e`/`-u`/`-x` ditransfer secara identik ke POSIX `sh`, `dash`, dan `zsh`.

### 7.2 `sed` (GNU `sed`)

#### Referensi Cepat 13 Dimensi
| Dimensi | Analisis |
| :--- | :--- |
| **1. Identitas biner** | `/usr/bin/sed`; paket `sed` (keluarga Debian/Ubuntu dan RHEL). |
| **2. Tujuan & masalah terpecahkan** | Editor aliran non-interaktif untuk memfilter dan mengubah teks baris demi baris tanpa memuat seluruh file ke dalam memori. |
| **3. Tata bahasa sintaksis** | `sed [OPTION]... {script-only-if-no-other-script} [input-file]...` |
| **4. Opsi & pengubah** | `-n` (menekan pencetakan ruang pola otomatis), `-E` / `-r` (menggunakan ERE alih-alih BRE), `-e 'script'` (menambahkan skrip), `-f file` (skrip dari file), `-i[SUFFIX]` (edit di tempat melalui file temp + atomik `rename()`), `-z` (garis yang dipisahkan NUL). |
| **5. Masukan** | `stdin` atau `input-file` yang terdaftar; Perintah pengeditan `sed` (`s/re/rep/flags`, `d`, `p`, `a`, `i`, `c`, rentang alamat `1,10`, `/start/,/end/`). |
| **6. Keluaran** | Mengubah aliran menjadi `stdout` (atau mengganti file target saat `-i` digunakan); kesalahan ke `stderr`. |
| **7. Efek samping** | Tidak ada dalam mode streaming; `-i` membuat file sementara di direktori target dan secara atom mengganti namanya dengan file asli (mengubah inode; merusak hardlink kecuali perilaku `--follow-symlinks` / `--in-place` dipertimbangkan). |
| **8. Izin** | Izin baca pada file input; izin tulis + direktori tulis/eksekusi pada direktori induk saat menggunakan `-i`. |
| **9. Status keluar** | `0` sukses; `1` perintah/sintaks tidak valid; File input `2` hilang/tidak dapat dibaca; Kesalahan I/O `4`. |
| **10. Verifikasi** | Jalankan tanpa `-i` terlebih dahulu dan pipa ke `diff -u original -` untuk melihat pratinjau perubahan baris yang tepat. |
| **11. Diagnosis kesalahan** | `unterminated 's' command` (pembatas yang tidak lolos `/` di dalam pengganti—gunakan pembatas alternatif seperti `s|old|new|g`); `invalid reference \1` (grup penangkap hilang). |
| **12. Penemuan** | `man sed`, `info sed`, `sed --help`. |
| **13. Catatan distribusi** | Linux menggunakan GNU `sed` (`-i` tidak memerlukan ruang wajib: `-i.bak`). macOS/BSD `sed` memerlukan `-i ''` dan menggunakan `-E` (bukan `-r`). |

#### Pedagogi Perintah 10 Bagian: `sed`
- **SEBUAH. Masalah & Motivasi**: Mengekstrak dan memformat ulang baris yang cocok dari file log multi-gigabyte menggunakan editor teks atau parser Python DOM akan membuang-buang gigabyte RAM; `sed` mengubah aliran dalam memori O(1) per baris.
- **B. Identitas Perintah**: `/usr/bin/sed` (GNU Stream Editor, paket `sed`).
- **C. Tata Bahasa Sintaks**: `sed [-n] [-E] [-i[SUFFIX]] 'editing_script' [file...]`
- **D. Penjelasan Token demi Token**:
  ``` pesta
  sed -nE 's|^([0-9]{4}-[0-9]{2}-[0-9]{2}) KESALAHAN (.*)$|\1: \2|p' /var/log/app.log
  ```
  - `sed` — Memanggil GNU `sed`.
  - `-n` — Menekan perilaku default `sed` dalam mencetak setiap baris di akhir siklus.
  - `-E` — Mengaktifkan Extended Regular Expressions (jadi `(...)` dan `{4}` berfungsi tanpa garis miring terbalik).
  - `'...'` — Tanda kutip tunggal melindungi `\1`, `\2`, dan `|` dari ekspansi Bash.
  - `s|...|...|p` — Mengganti perintah menggunakan `|` sebagai pembatas (lebih aman daripada `/` saat jalur/URL muncul).
  - `^([0-9]{4}-[0-9]{2}-[0-9]{2}) ERROR (.*)$` — Grup penangkap 1 (`\1`) cocok dengan `YYYY-MM-DD`, ` ERROR ` literal, grup penangkap 2 (`\2`) cocok dengan baris lainnya.
  - `\1: \2` — String pengganti yang merekonstruksi `DATE: MESSAGE`.
  - `p` — Tandai pada `s`: cetak spasi pola **hanya** jika substitusinya cocok.
  - `/var/log/app.log` — File masukan dialirkan baris demi baris.
- **E. Analisis Keputusan Rekayasa**: Menggabungkan `-n` dengan `s/.../.../p` menggantikan pipeline dua proses `grep ... | sed ...` dengan satu proses. Menggunakan `|` dan bukan `/` menghindari "sindrom tusuk gigi miring" (`\/`).
- **F. Semantik Input/Output**: Membaca `/var/log/app.log` secara berurutan; keluaran hanya cocok & mengubah garis menjadi `stdout`; file asli tidak tersentuh.
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi**:
  ``` pesta
  printf '29-11-2026 INFO oke\n29-11-2026 ERROR disk penuh\n' | \
    sed -nE 's|^([0-9]{4}-[0-9]{2}-[0-9]{2}) KESALAHAN (.*)$|\1: \2|p'
  # Keluaran: 29-11-2026: disk penuh
  ```
- **H. Variasi & Contoh Kontra**:
  - *Variasi*: `sed -i.bak 's/Listen 80/Listen 8080/' ports.conf` mengedit di tempat sambil menyimpan `ports.conf.bak`.
  - *Contoh tandingan*: Melupakan `-n` akan mencetak *keduanya* garis `INFO` yang tidak cocok dan garis `ERROR` yang cocok (dua kali!).
- **SAYA. Verifikasi & Pemecahan Masalah**: Sebelum menjalankan `sed -i` di `/etc/`, jalankan `sed ... file | diff -u file -` untuk memeriksa perbedaan terpadu yang tepat.
- **J. Penemuan & Transfer**: `man sed`, `info sed`. `-n` dan `-E` portabel di GNU dan BSD/macOS `sed`.

### 7.3 `awk` (`gawk` / `mawk`)

#### Referensi Cepat 13 Dimensi
| Dimensi | Analisis |
| :--- | :--- |
| **1. Identitas biner** | `/usr/bin/awk` (dikelola melalui `update-alternatives` di Debian/Ubuntu, symlink ke `gawk` di RHEL); paket `gawk` atau `mawk`. |
| **2. Tujuan & masalah terpecahkan** | Pemindaian pola dan bahasa ekstraksi data untuk teks terstruktur (kolom, log, laporan, agregasi aritmatika). |
| **3. Tata bahasa sintaksis** | `awk [options] 'program' [var=value] [file...]` atau `awk [options] -f progfile [file...]` |
| **4. Opsi & pengubah** | `-F fs` (pemisah kolom, misalnya `-F:` atau `-F','`), `-v var=val` (tetapkan variabel AWK sebelum `BEGIN`), `-f file` (membaca program dari file), `--lint` (`gawk` portabilitas/peringatan bug). |
| **5. Masukan** | `stdin` atau argumen file; Array `ENVIRON` memperlihatkan variabel lingkungan. |
| **6. Keluaran** | `print` / `printf` hingga `stdout`; `> "/dev/stderr"` atau `| "cat >&2"` untuk `stderr`. |
| **7. Efek samping** | Filter aliran murni kecuali AWK `print > "file"` atau `system()` dipanggil. |
| **8. Izin** | Akses baca ke file input; akses tulis jika mengarahkan ulang ke dalam AWK. |
| **9. Status keluar** | `0` normal; `1` sintaks fatal/kesalahan runtime; atau bilangan bulat eksplisit diteruskan ke `exit N`. |
| **10. Verifikasi** | Uji dengan `head -n 20 file | awk ...` atau `gawk --lint`. |
| **11. Diagnosis kesalahan** | `syntax error` (seringkali `{}` hilang atau string yang tidak diberi tanda kutip dianggap sebagai variabel yang tidak disetel); `$2` kosong yang tidak terduga (`FS` default menciutkan spasi, sedangkan `-F' '` terbagi menjadi satu spasi). |
| **12. Penemuan** | `man awk`, `man gawk`, `info gawk`, `awk --help`. |
| **13. Catatan distribusi** | `/usr/bin/awk` default Debian/Ubuntu adalah **`mawk`** (sangat cepat, tetapi tidak memiliki ekstensi `gawk` seperti `asort()`, `strftime()`, `gensub()`, koproses `|&` dua arah). Kapal keluarga RHEL **`gawk`** secara default. |

#### Pedagogi Perintah 10 Bagian: `awk`
- **SEBUAH. Masalah & Motivasi**: `cut` tidak dapat dipecah menjadi spasi variabel atau kolom agregat/jumlah, dan loop Bash `while read` memotong ribuan subkulit untuk aritmatika. `awk` melakukan pemisahan bidang, pemfilteran, dan agregasi tabel hash dalam satu proses cepat.
- **B. Identitas Perintah**: `/usr/bin/awk` (dihubungkan dengan `mawk` atau `gawk`).
- **C. Tata Bahasa Sintaks**: `awk [-F fs] [-v var=val] 'BEGIN{...} pattern{action} END{...}' [file...]`
- **D. Penjelasan Token demi Token**:
  ``` pesta
  awk -F',' -v min=500 'NR>1 && $3+0 >= min { jumlah[$2]+=$3; cnt[$2]++ } END { untuk (jumlah s) printf "%s %.1f\n", s, jumlah[s]/cnt[s] }' metrics.csv
  ```
  - `-F','` — Menyetel Pemisah Bidang `FS` ke `,` sehingga `$1`, `$2`, `$3` dipetakan ke kolom CSV.
  - `-v min=500` — Dengan aman menyuntikkan parameter shell/CLI `min` ke AWK sebelum eksekusi (menghindari interpolasi kutipan yang rapuh).
  - `'...'` — Tanda petik tunggal melindungi `$2`, `$3`, dan `{}` dari Bash.
  - `NR>1 && $3+0 >= min` — Pola: lewati baris header (`NR>1`) dan paksa `$3` ke numerik (`+0`) untuk dibandingkan dengan `min`.
  - `{ sum[$2]+=$3; cnt[$2]++ }` — Tindakan: mengumpulkan latensi dan menghitung dalam array asosiatif yang dikunci berdasarkan nama layanan (`$2`).
  - `END { ... }` — Berjalan sekali setelah EOF, mengulangi kunci dan mencetak rata-rata yang diformat melalui `printf`.
- **E. Analisis Keputusan Rekayasa**: Menggunakan `-v min=500` lebih bersih dan aman dibandingkan menyambungkan `"$min"` ke dalam string AWK. Perhatikan bahwa `awk -F','` mengasumsikan CSV sederhana tanpa tanda kutip koma; untuk RFC 4180 CSV dengan koma tersemat, gunakan Python `csv` atau `gawk --csv` (5.3+).
- **F. Semantik Input/Output**: Membaca rekaman demi rekaman `metrics.csv` dalam memori O(layanan unik); mengeluarkan jalur `service avg` ke `stdout`.
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi**:
  ``` pesta
  printf 'ts,svc,ms\n1,auth,600\n2,auth,800\n3,db,120\n' | \
    awk -F',' -v min=500 'NR>1 && $3+0 >= min { jumlah[$2]+=$3; cnt[$2]++ } END { untuk (jumlah s) printf "%s %.1f\n", s, jumlah[s]/cnt[s] }'
  # Keluaran: autentikasi 700.0
  ```
- **H. Variasi & Contoh Kontra**:
  - *Variasi*: `awk '{print $NF}'` mencetak bidang terakhir setiap baris, berapa pun jumlah kolomnya.
  - *Contoh tandingan*: `awk '{print $1}'` pada file yang dipisahkan koma tanpa `-F','` mencetak seluruh baris sebagai `$1` karena `FS` default adalah spasi.
- **SAYA. Verifikasi & Pemecahan Masalah**: Jalankan `gawk --lint -f prog.awk` untuk menangkap variabel yang tidak diinisialisasi atau masalah portabilitas `mawk`/`gawk`.
- **J. Penemuan & Transfer**: `man awk`, `man gawk`. Sintaks POSIX AWK (`NR`, `NF`, `FS`, `BEGIN`, `END`, array asosiatif) identik di Linux, BSD, dan macOS.

### 7.4 `jq`

#### Referensi Cepat 13 Dimensi
| Dimensi | Analisis |
| :--- | :--- |
| **1. Identitas biner** | `/usr/bin/jq`; paket `jq` (Debian/Ubuntu EPEL/AppStream di keluarga RHEL). |
| **2. Tujuan & masalah terpecahkan** | Prosesor JSON baris perintah yang ringan dan dapat disusun untuk membuat kueri, memfilter, mentransformasikan, dan membuat JSON dengan aman. |
| **3. Tata bahasa sintaksis** | `jq [options] <jq filter> [file...]` |
| **4. Opsi & pengubah** | `-r` / `--raw-output` (menghapus tanda kutip JSON pada keluaran string), `-c` / `--compact-output` (JSON baris tunggal), `-e` / `--exit-status` (keluar bukan nol jika keluaran terakhir adalah `false`/`null`), `-n` / `--null-input` (membuat JSON dari awal), `-s` / `--slurp` (membaca seluruh aliran ke dalam satu larik), `--arg k v` (pengikatan variabel string aman), `--argjson k v` (nilai JSON mengikat), `-S` (kunci pengurutan). |
| **5. Masukan** | Aliran JSON dari `stdin` atau file; variabel melalui `--arg`, `--argjson`, `--slurpfile`, `env`. |
| **6. Keluaran** | JSON yang diformat/diwarnai (atau string mentah dengan `-r`) ke `stdout`; parsing/kompilasi kesalahan ke `stderr`. |
| **7. Efek samping** | Filter hanya-baca; tidak pernah memodifikasi file di tempatnya (harus dialihkan ke file temp dan `mv`). |
| **8. Izin** | Izin baca pada input file JSON. |
| **9. Status keluar** | `0` sukses; `1` (dengan `-e`) jika keluaran terakhir adalah `false` atau `null`; `2` penggunaan/kesalahan sistem; Kesalahan kompilasi `3`; `4` tidak ada hasil yang valid; Kesalahan penguraian `5` (dengan `-e`). |
| **10. Verifikasi** | `jq empty file.json` memvalidasi sintaksis JSON dengan keluaran nol dan keluar dari `0` pada JSON yang valid. |
| **11. Diagnosis kesalahan** | `parse error: Invalid numeric literal` (input bukan JSON, misalnya halaman kesalahan HTML dari `curl`—selalu periksa status HTTP terlebih dahulu); `Cannot index array with string "foo"` (menerapkan `.foo` ke array, bukan `.[] | .foo`). |
| **12. Penemuan** | `man jq`, `jq --help`, `jq -n 'builtins'`. |
| **13. Catatan distribusi** | `jq` 1.6 adalah standar di Ubuntu 22.04 / RHEL 9; `jq` 1.7+ (Ubuntu 24.04+) menambahkan `pick`, `abs`, dan streaming yang ditingkatkan. |

#### Pedagogi Perintah 10 Bagian: `jq`
- **SEBUAH. Masalah & Motivasi**: Mengurai JSON dengan `grep`/`sed`/`awk` terputus segera setelah kunci disusun ulang, string berisi tanda kutip yang lolos/baris baru, atau perubahan yang dicetak cantik pada JSON baris tunggal yang ringkas. `jq` mem-parsing tata bahasa JSON yang sebenarnya.
- **B. Identitas Perintah**: `/usr/bin/jq` (biner C, paket `jq`).
- **C. Tata Bahasa Sintaks**: `jq [options] 'filter_pipeline' [file...]`
- **D. Penjelasan Token demi Token**:
  ``` pesta
  jq -r --arg env "prod" '.layanan[] | pilih(.env == $env dan .healthy == false) | "\(.nama)\t\(.port)"' state.json
  ```
  - `-r` (`--raw-output`) — Mencetak nilai string akhir tanpa mengapit tanda kutip ganda JSON (`auth\t8080` bukan `"auth\t8080"`).
  - `--arg env "prod"` — Mengikat string shell `"prod"` ke variabel `jq` `$env` dengan aman (tidak ada injeksi interpolasi string).
  - `.services[]` — Membuka bungkusan array `services` dan memancarkan setiap elemen ke dalam aliran.
  - `|` — Menyalurkan setiap objek yang dipancarkan ke tahap filter berikutnya.
  - `select(.env == $env and .healthy == false)` — Hanya menyimpan objek yang cocok dengan kedua predikat.
  - `"\(.name)\t\(.port)"` — Interpolasi string yang mengekstraksi `.name` dan `.port` dipisahkan oleh sebuah tab.
- **E. Analisis Keputusan Rekayasa**: Selalu meneruskan variabel shell melalui `--arg` / `--argjson` daripada `"... $SHELL_VAR ..."`; jika tidak, variabel shell yang berisi `"` merusak sintaksis `jq` atau memasukkan filter arbitrer.
- **F. Semantik Input/Output**: Membaca JSON UTF-8 yang valid dari `state.json`; memancarkan garis mentah yang dipisahkan tab ke `stdout`, siap untuk `while IFS=$'\t' read -r name port`.
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi**:
  ``` pesta
  printf '{"services":[{"name":"api","env":"prod","port":8080,"healthy":false},{"name":"db","env":"dev","port":5432,"healthy":false}]}\n' | \
    jq -r --arg env "prod" '.layanan[] | pilih(.env == $env dan .healthy == false) | "\(.nama)\t\(.port)"'
  # Keluaran: api 8080
  ```
- **H. Variasi & Contoh Kontra**:
  - *Variasi*: `jq -e '.ok == true' resp.json >/dev/null` menggunakan `-e` sehingga Bash `if` dapat menguji boolean JSON melalui kode keluar.
  - *Contoh tandingan*: Menghilangkan keluaran `-r` `"api\t8080"` dengan tanda kutip literal dan `\t`, sehingga merusak URL hilir `read` atau `curl`.
- **SAYA. Verifikasi & Pemecahan Masalah**: Jika `jq` gagal dengan `parse error`, kirimkan input mentah ke `head -c 200`—seringkali API mengembalikan halaman HTML `502 Bad Gateway` dan bukan JSON.
- **J. Penemuan & Transfer**: `man jq`, `jq -n 'builtins'`. Sintaks filter `jq` juga mendukung `yq` (prosesor YAML).

### Referensi Cepat Toolchain Pendukung (`grep`, `find`, `xargs`)
- **`grep -Enr 'pattern' dir/`**: `-E` (ERE), `-n` (nomor baris), `-r` (rekursif), `-F` (string literal tetap—tidak ada overhead regex), `-q` (tenang, keluar 0 pada pertandingan pertama), `-Z` (NUL setelah nama file), `-o` (hanya bagian yang cocok).
- **`find /path -type f -name '*.log' -mtime +7 -print0`**: Mengevaluasi predikat dari kiri ke kanan (korsleting `-a` DAN / `-o` OR). Selalu pilih `-print0` atau `-exec ... +` daripada keluaran yang dibatasi baris baru.
- **`xargs -0 -r -n 100 -P 4 cmd`**: `-0` (baca pencocokan input yang dibatasi NUL `find -print0`), `-r` / `--no-run-if-empty` (ekstensi GNU: jangan jalankan `cmd` jika `stdin` kosong), `-P N` (menjalankan proses `N` secara paralel), `-I {}` (ganti `{}` per item, berarti `-n 1`).

---

## 8. Bahasa Konfigurasi

### 8.1 Bash Quoting & Ekspansi pada Level Karakter dan Semantik

Bash tidak diuraikan seperti C atau JSON; setiap karakter tanda baca mengubah mesin status tokenizer:

| Membangun | Mekanika Tingkat Karakter | Efek & Kesalahan Semantik |
| :--- | :--- | :--- |
| **`'...'` (Kutipan Tunggal)** | Dimulai pada `'`, menggunakan **setiap byte secara harfiah** hingga `'` berikutnya. Garis miring terbalik `\` memiliki arti khusus **nol** di dalam `'...'`. | Tidak dapat menyematkan satu kutipan pun di dalam tanda kutip tunggal. Untuk menulis `don't`, tutup tanda kutip, keluar dari `'`, dan buka kembali: `'don'\''t'`. |
| **`"..."` (Kutipan Ganda)** | Dimulai pada `"`, menonaktifkan pemisahan kata (`IFS`) dan globbing (`*`, `?`). Hanya 4 karakter yang memiliki arti khusus: `$` (ekspansi), `` ` `` (sub cmd lama), `\` (hanya lolos dari `$`, `` ` ``, `"`, `\`, baris baru), dan `!` (riwayat interaktif). | `"$var"` selalu menghasilkan **tepat satu** token `argv`, meskipun `var` kosong (`""`) atau berisi spasi/baris baru. Gunakan `"${arr[@]}"` untuk memperluas array menjadi N token tanpa memisahkan elemen. |
| **`$(...)` (Sub Perintah)** | Tokenizer memindai tanda kurung seimbang (mengikuti tanda kutip/subkulit bersarang), membagi subkulit, menangkap `stdout` melalui pipa, dan **menghapus semua byte `\n` yang tertinggal**. | Karena baris baru yang tertinggal dihilangkan, `x=$(printf 'a\n\n')` menjadi `a`. Jangan pernah menyimpan data biner atau byte NUL dalam variabel Bash (string C diakhiri dengan NUL; Bash strip `\0`). |
| **`[[ ... ]]` (Tes Diperpanjang)** | `[[` dan `]]` adalah **kata kunci shell**, bukan perintah. Parser beralih ke tata bahasa bersyarat khusus *sebelum* pemisahan kata atau globbing dijalankan pada operan. | `[[ $x == *.log ]]` aman meskipun `$x` kosong atau ada spasi; RHS `*.log` adalah pola glob **kecuali dikutip** (`"$pat"` memaksa kecocokan literal). Dengan `=~`, regex di RHS harus **tanpa tanda kutip** (`[[ $s =~ ^[0-9]+$ ]]`), sehingga mengisi `${BASH_REMATCH[0..N]}`. |

### 8.2 Prioritas & Cakupan File Startup
| Mode Doa | File Dibaca (berurutan) |
| :--- | :--- |
| **Login Interaktif** (`ssh`, `su -`, `bash -l`) | 1. `/etc/profile` (sumber `/etc/profile.d/*.sh`)<br>2. Pertama kali ditemukan: `~/.bash_profile`, `~/.bash_login`, `~/.profile` |
| **Non-Login Interaktif** (terminal GUI, `bash`) | 1. `/etc/bash.bashrc` (Debian/Ubuntu) atau `/etc/bashrc` (RHEL)<br>2. `~/.bashrc` |
| **Skrip Non-Interaktif** (`./script.sh`) | Tidak ada secara default; membaca `$BASH_ENV` jika disetel |
| **Keluar dari Login Shell** | `~/.bash_logout`, `/etc/bash.bash_logout` |

### 8.3 `jq` Filter Tata Bahasa
- **Identitas & Pipa**: `.` (identitas), `|` (output pipa dari filter kiri sebagai input ke filter kanan).
- **Navigasi Objek/Array**: `.key`, `.["key"]`, `.key?` (opsional, menekan kesalahan jika bukan objek), `.[0]`, `.[1:3]`, `.[]` (mengulang elemen/nilai).
- **Konstruktor**: `[ ... ]` (mengumpulkan aliran ke dalam array), `{ key: .val, shorthand }`.
- **Bawaan**: `select(bool_expr)`, `map(expr)`, `keys`, `length`, `to_entries` / `from_entries`, `has("k")`, `empty`, `@csv`, `@tsv`, `@sh` (penawaran aman untuk shell!).
- **Validasi**: `bash -n script.sh` dan `shellcheck` memvalidasi Bash; `jq -n 'filter'` mengkompilasi filter `jq` tanpa memerlukan data masukan.

---

## 9. Instalasi dan Implementasi

### Inspeksi Manual & Pengaturan Minimal
Di hampir semua distribusi Linux, `bash`, `grep`, `sed`, dan `coreutils` adalah bagian dari sistem dasar (`Essential: yes` di Debian; `@core` di RHEL). Untuk menyebarkan skrip tingkat produksi dan lingkungan pemrosesan teks secara manual:

```bash
# 1. Verify active binaries and versions
command -v bash sed awk grep find xargs jq
bash --version | head -n 1
awk --version | head -n 1
```


#### Perbandingan Distribusi: Debian/Ubuntu vs. RHEL-Family
| Komponen | Debian / Ubuntu (`apt`) | RHEL / Rocky / Alma (`dnf`) | Catatan |
| :--- | :--- | :--- | :--- |
| **Pesta** | `bash` (pra-instal) | `bash` (pra-instal) | `/bin/sh` adalah `dash` (Debian) vs `bash` (RHEL) |
| **AWK** | `mawk` (bawaan) / `gawk` | `gawk` (bawaan) | Instal `gawk` di Debian jika ekstensi GNU AWK diperlukan |
| **jq** | `sudo apt update && sudo apt install -y jq` | `sudo dnf install -y jq` | Termasuk dalam AppStream di RHEL 8/9+ |
| **Periksa Shell** | `sudo apt install -y shellcheck` | `sudo dnf install -y epel-release && sudo dnf install -y ShellCheck` | Penganalisis statis untuk `sh`/`bash` |

### Templat Skrip Bash Produksi
Setiap skrip produksi harus menerapkan mode ketat, membersihkan `PATH`, validasi argumen eksplisit, dan pembersihan aman sinyal:

```bash
#!/usr/bin/env bash
set -Eeuo pipefail
IFS=$'\n\t'

readonly SCRIPT_NAME="${0##*/}"
TMP_DIR=""

cleanup() {
    local exit_code=$?
    if [[ -n "${TMP_DIR}" && -d "${TMP_DIR}" ]]; then
        rm -rf -- "${TMP_DIR}"
    fi
    exit "${exit_code}"
}
trap cleanup EXIT INT TERM

err() {
    printf '[%s] ERROR: %s\n' "${SCRIPT_NAME}" "$*" >&2
}

main() {
    TMP_DIR="$(mktemp -d)"
    printf 'Working directory: %s\n' "${TMP_DIR}"
}

main "$@"
```


---

## 10. Verifikasi dan Validasi

1. **Sintaks & Analisis Statis**:
   - `bash -n script.sh` → Keluar dari `0` tanpa keluaran mengonfirmasi tata bahasa Bash yang valid.
   - `shellcheck -S warning script.sh` → Mendeteksi variabel yang tidak diberi tanda kutip (`SC2086`), `cat` yang tidak berguna, kode keluar masking `local` (`SC2155`), dan ketidakcocokan `dash`/`bash`.
2. **Pelacakan Eksekusi**:
   - `PS4='+ [${BASH_SOURCE##*/}:${LINENO}:${FUNCNAME[0]:-main}] ' bash -x script.sh` mencetak setiap perintah yang diperluas sebelum dieksekusi.
3. **Verifikasi Aliran & Saluran Pipa**:
   - Validasi JSON sebelum diproses: `jq empty payload.json && echo "VALID JSON"`.
   - Uji transformasi `sed`/`awk` terhadap data sampel tanpa `-i` dan periksa dengan `diff -u`.
   - Verifikasi keamanan yang dibatasi NUL dengan membuat file uji dengan spasi dan baris baru (`touch $'bad name\nfile.txt'`) dan mengonfirmasi `find ... -print0 | xargs -0` menanganinya tanpa pemisahan.

---

## 11. Pemecahan masalah

### Metode Diagnostik Rekayasa Terstruktur 10 Langkah
1. **Reproduksi & Isolasi**: Jalankan perintah yang gagal di luar lingkungan pipeline atau cron dengan input minimal.
2. **Periksa Kode & Sinyal Keluar**: Periksa `$?` (`PIPESTATUS[@]` untuk saluran pipa) untuk membedakan sintaksis (`2`), biner yang hilang (`127`), izin (`126`), atau sinyal (`128+N`).
3. **Periksa Shebang & Akhiran Baris**: Jalankan `head -n 1 script.sh | od -c` untuk menangkap `\r\n` (CRLF) atau penerjemah yang salah (`/bin/sh` vs `/usr/bin/env bash`).
4. **Verifikasi Konteks Eksekusi**: Bandingkan shell interaktif vs `cron`/`systemd` (`env`, `PATH`, `LANG`/`LC_ALL`, `umask`, direktori kerja).
5. **Ekspansi Jejak**: Jalankan dengan `bash -x` dan `PS4` khusus untuk melihat *secara persis* argumen apa yang diberikan setelah mengutip, pemisahan kata, dan globbing.
6. **Periksa Deskriptor File**: Periksa apakah kesalahan terjadi pada `stdout` vs `stderr`, atau apakah pipa ditutup lebih awal (`SIGPIPE` / `141`).
7. **Validasi Format Input**: Konfirmasikan pengkodean input (UTF-8 vs BOM), pembatas (tab vs spasi), dan validitas JSON (`jq empty`).
8. **Isolate Subshell Scope**: Verifikasi bahwa variabel tidak disetel di dalam subkulit pipeline (`cmd | while read ...`, bukan `while read ...; do ...; done < <(cmd)`).
9. **Periksa Batasan & Penguncian Sumber Daya**: Periksa `ulimit -a` (FD terbuka maksimal, `ARG_MAX` melalui `getconf ARG_MAX`) dan ruang disk `/tmp` (`df -h /tmp`).
10. **Verifikasi Izin & MAC**: Periksa izin sistem file, tanda pemasangan `noexec` (`mount | grep /tmp`), dan penolakan SELinux/AppArmor.

### Mode Kegagalan Umum
| Gejala | Akar Penyebab | Perbaiki |
| :--- | :--- | :--- |
| `bash: ./script.sh: /usr/bin/env: bad interpreter: No such file or directory` | Skrip disimpan dengan akhiran Windows CRLF (`\r\n`); kernel mencari `bash\r` | Strip CR: `sed -i 's/\r$//' script.sh` atau `dos2unix script.sh` |
| `Argument list too long` (`E2BIG`) | Glob `*` atau `$(find ...)` melebihi kernel `MAX_ARG_STRLEN` / `ARG_MAX` | Gunakan `find ... -exec cmd {} +` atau `find ... -print0 \| xargs -0 cmd` |
| Variabel loop kosong setelah `cat file \| while read -r line` | Sisi kanan `\|` berjalan dalam subkulit; tugas hilang saat keluar | Gunakan pengalihan: `while IFS= read -r line; do ...; done < file` |
| `set -e` tidak dibatalkan pada `local out=$(failing_cmd)` | `local` adalah bawaan yang mengembalikan `0`, menutupi kode keluar `$(failing_cmd)` | Deklarasikan terlebih dahulu: `local out; out=$(failing_cmd)` |
| `pipefail` keluar dari `141` di `zcat big.gz \| grep -q pattern` | `grep -q` segera keluar pada korek api, menutup pipa; `zcat` mati bersama `SIGPIPE` (141) | Nonaktifkan `pipefail` untuk blok itu atau hindari `grep -q` saat upstream menulis aliran besar |

---

## 12. Keamanan

- **Injeksi Perintah melalui Variabel Tanpa Kutipan & `eval`**:
  - **Jangan pernah** meneruskan masukan yang tidak tepercaya ke `eval`, `bash -c "$input"`, atau `ssh host "$cmd"` yang tidak diberi tanda kutip.
  - Gunakan array untuk argumen perintah dinamis: `args=(-n "$user_file"); grep "${args[@]}"`.
  - Saat membuat perintah shell dari `jq`, gunakan `@sh`: `jq -r '@sh "echo \(.msg)"'`.
- **Injeksi Argumen (Opsi Akhir `--`)**:
  - File bernama `-rf` atau `--delete` diperluas dari `*` menjadi sebuah bendera! Selalu berikan `--` sebelum argumen file posisi: `rm -f -- "$file"`, `grep -F -- "$pattern" "$file"`.
- **File Sementara Aman**:
  - Jangan pernah melakukan hardcode `/tmp/myscript.tmp` (rentan terhadap serangan symlink/TOCTOU). Selalu gunakan `mktemp` / `mktemp -d` dengan `trap cleanup EXIT`.
- **Rahasia dalam Argumen Baris Perintah**:
  - Argumen perintah dapat dilihat oleh semua pengguna lokal melalui `ps aux` / `/proc/<pid>/cmdline`. Meneruskan rahasia melalui variabel lingkungan (hanya ke proses anak, atau `read -r` dari `stdin`/FD 3), tidak pernah sebagai `--password "$SECRET"`.
- **Keamanan Globbing & `rm -rf`**:
  - `rm -rf "${DIR:?}/"*` menggunakan `:?` jadi jika `DIR` kosong atau tidak disetel, Bash akan segera dibatalkan alih-alih menjalankan `rm -rf /*`.
- **Pembajakan `PATH`**:
  - Dalam skrip istimewa atau cron, atur `PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin` secara eksplisit di atas.

---

## 13. Rekayasa Lanjutan

- **Proses Substitusi vs. File Sementara**: `<(cmd)` membuat pipa anonim yang diekspos sebagai `/dev/fd/63`, memungkinkan alat multi-aliran seperti `diff -u <(sort a.txt) <(sort b.txt)` tanpa I/O atau pembersihan disk. (Catatan: `/dev/fd/N` tidak dapat dicari, jadi alat yang memerlukan `lseek()` tidak dapat menggunakannya.)
- **Associative Arrays (`declare -A`)**: Mengaktifkan O(1) pencarian nilai kunci dalam memori di Bash 4.0+ (misalnya, menghitung kode status atau menyimpan UID dalam cache), menghindari perulangan `grep`/`awk` fork di dalam loop.
- **Menghindari Badai Garpu**: Memunculkan `sed`/`awk`/`jq` di dalam loop `while read` sebanyak 50.000 baris akan melakukan 50.000 panggilan `fork()`+`execve()` (~30+ detik). Mengganti loop dengan pemanggilan aliran `awk` atau `jq` tunggal akan memproses 50.000 baris dalam <50 milidetik.
- **Referensi Bernama (`declare -n`)**: Bash 4.3+ mendukung meneruskan nama array/variabel ke fungsi dengan referensi (`local -n ref="$1"`), menghindari `eval`.
- **Streaming JSON Besar (`jq --stream`)**: Standar `jq` memuat seluruh dokumen JSON ke dalam memori sebagai DOM. Untuk file JSON multi-gigabyte, `jq --stream` memancarkan pasangan `[path, value]` secara bertahap dengan jejak memori yang konstan.

---

## 14. Laboratorium Praktek

### Lab G1.1: Rekayasa Log-Pipeline & Injeksi Kesalahan yang Disengaja

1. **Tujuan Pembelajaran**: Membangun pipeline Bash + `awk` + `jq` idempoten dan aman untuk injeksi yang mengurai log terstruktur/tidak terstruktur, dan mendiagnosis kesalahan yang disengaja (`CRLF`, kehilangan variabel subkulit, `SIGPIPE`, pemisahan kata).
2. **Pengetahuan yang Diperlukan**: Model eksekusi Bash, `set -euo pipefail`, `awk`, `jq`, `find`/`xargs`.
3. **Lingkungan yang Diperlukan**: Semua host atau container Linux dengan `bash >= 4.4`, `gawk` (atau `mawk`), `jq`, `shellcheck`.
4. **Topologi Sistem**: Pipeline node tunggal yang membaca baris JSON sintetis (`/tmp/g1-lab/events.jsonl`) dan nama file dengan spasi.
5. **Rencana Penamaan**: Ruang Kerja `/tmp/g1-lab/`, skrip `/tmp/g1-lab/analyze.sh`.
6. **Kondisi Awal**:
   ``` pesta
   mkdir -p /tmp/g1-lab/logs
   kucing <<'EOF' > /tmp/g1-lab/logs/"app 01.jsonl"
   {"ts":"29-11-2026T10:00:01Z","level":"INFO","svc":"auth","latency_ms":12}
   {"ts":"29-11-2026T10:00:02Z","level":"ERROR","svc":"auth","latency_ms":450}
   {"ts":"29-11-2026T10:00:03Z","level":"ERROR","svc":"db","latency_ms":1200}
   EOF
   ```
7. **Tugas**:
   - Tulis `/tmp/g1-lab/analyze.sh` menggunakan `set -Eeuo pipefail`, `find ... -print0`, `jq -r`, dan `awk` untuk menghitung jumlah dan rata-rata `latency_ms` kejadian `ERROR` per layanan (`svc`).
   - Validasi dengan `bash -n` dan `shellcheck`.
8. **Perilaku yang Diharapkan**: Menghasilkan `auth: count=1 avg_ms=450.0` dan `db: count=1 avg_ms=1200.0` tanpa gagal pada spasi di `"app 01.jsonl"`.
9. **Perintah Verifikasi**:
   ``` pesta
   bash -n /tmp/g1-lab/analyze.sh && shellcheck /tmp/g1-lab/analyze.sh
   bash /tmp/g1-lab/analyze.sh /tmp/g1-lab/logs
   ```
10. **Skenario Kegagalan (Injeksi Kesalahan yang Disengaja)**:
    - **Kesalahan A**: Suntikkan `cat file | while read -r line; do ((count++)); done` dan amati sisa `count` `0` setelah loop.
    - **Kesalahan B**: Suntikkan `zcat /dev/zero` atau `yes | head -n 1` di bawah `set -o pipefail` dan amati kode keluar `141` (`SIGPIPE`).
    - **Kesalahan C**: Konversi skrip ke CRLF (`sed -i 's/$/\r/' analyze.sh`) dan amati kesalahan kernel shebang.
11. **Panduan Mengatasi Masalah Sistematis**: Terapkan alur kerja 10 langkah Bagian 11 (`od -c` untuk Kesalahan C, `$?` + `PIPESTATUS` untuk Kesalahan B, isolasi cakupan subkulit untuk Kesalahan A).
12. **Pembersihan dan Pemulihan**: `rm -rf /tmp/g1-lab`.
13. **Eksperimen Lebih Lanjut**: Ganti `jq` + `awk` dengan satu filter agregasi `jq -s` dan waktu proses benchmark pada 100.000 baris JSON yang dihasilkan.

---

## 15. Penilaian

| Tingkat | Soal/Tugas Kompetensi | Standar yang Diharapkan |
| :--- | :--- | :--- |
| **Tingkat 1 (Dasar)** | Jelaskan perbedaan antara `'...'` dan `"..."` di Bash dan mengapa `rm $file` berbahaya. | Mengidentifikasi kutipan literal vs. interpolasi dengan benar, pemisahan kata pada `IFS`, dan perluasan nama jalur. |
| **Tingkat 2 (Praktisi)** | Tulis perintah `find` + `xargs` yang dengan aman menghapus file `.tmp` yang lebih lama dari 14 hari, meskipun nama file mengandung spasi atau baris baru. | Menggunakan `find /path -type f -name '*.tmp' -mtime +14 -print0 \| xargs -0 -r rm -f --`. |
| **Tingkat 3 (Menengah)** | Mengingat array server JSON, gunakan `jq` untuk menghasilkan `hostname:ip` hanya untuk server dengan `.status == "active"`. | Menggunakan `jq -r '.[] \| select(.status == "active") \| "\(.hostname):\(.ip)"'`. |
| **Tingkat 4 (Lanjutan)** | Diagnosis mengapa `set -e` gagal menangkap kesalahan di `local res=$(false)` dan mengapa `trap` tidak menyala saat `sleep 300` sedang berjalan. | Menjelaskan status keluar masking `local` (`SC2155`) dan menunggu di latar depan untuk memblokir pengiriman jebakan hingga `wait` digunakan dengan latar belakang. |
| **Level 5 (Pakar)** | Memfaktorkan ulang skrip Bash yang membagi `grep`/`sed`/`jq` di dalam loop 100k-line `while read` ke dalam arsitektur streaming dan menganalisis pengurangan syscall-nya. | Menghilangkan panggilan `fork()`+`execve()` per baris dan mendukung proses tunggal `awk` atau `jq --stream`, sehingga mengurangi panggilan sistem sebesar ~4 kali lipat. |

---

## 16. Referensi

1. **POSIX.1-2017 / IEEE Std 1003.1**: *Bahasa Perintah Shell*, `grep`, `sed`, `awk`, `find`, spesifikasi `xargs` — https://pubs.opengroup.org/onlinepubs/9699919799/
2. **Manual Referensi GNU Bash** (Free Software Foundation) — https://www.gnu.org/software/bash/manual/bash.html
3. **Panduan GNU `sed`** — https://www.gnu.org/software/sed/manual/sed.html
4. **Panduan Pengguna GNU `gawk`** — https://www.gnu.org/software/gawk/manual/gawk.html
5. **Panduan Resmi `jq`** — https://jqlang.github.io/jq/manual/
6. **RFC 8259**: *Format Pertukaran Data Notasi Objek JavaScript (JSON)* (IETF, 2017) — https://datatracker.ietf.org/doc/html/rfc8259
7.**Linux `man-pages`**: `execve(2)`, `fork(2)`, `pipe(2)`, `waitpid(2)`, `signal(7)`
8. **ShellCheck Wiki** (Aturan analisis statis untuk `sh`/`bash`) — https://www.shellcheck.net/wiki/
