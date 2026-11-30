---
i18n:
  source: subjects/storage-databases/i2-database-systems.md
  source_hash: d0449203f001
  status: translated
---

# Mata Pelajaran I2 : Sistem Basis Data

> **Domain**: I — Penyimpanan dan Basis Data
> **Status**: Selesai
> **Prasyarat**: Sistem Penyimpanan Perusahaan (I1), Kernel Linux & Manajemen Proses, Dasar-Dasar Jaringan (TCP/IP, TLS)

---

## 1. Pendahuluan dan Definisi Masalah

Sistem file menyediakan array byte yang tahan lama, namun aplikasi jarang menginginkan byte mentah—mereka menginginkan **transisi keadaan atom yang terstruktur, bersamaan,** di jutaan catatan terkait.

Tanpa Sistem Manajemen Basis Data (DBMS), insinyur aplikasi harus menyelesaikan sendiri empat masalah sistem/distribusi yang brutal:
1. **Anomali konkurensi**: Dua thread yang membaca dan memperbarui saldo akun yang sama secara bersamaan kehilangan pembaruan atau membaca status setengah tertulis.
2. **Kerusakan atomisitas**: Transfer multi-langkah (debit A, kredit B) terganggu oleh `SIGKILL` atau hilangnya daya menyebabkan uang tercipta atau musnah.
3. **Efisiensi jalur akses**: Memindai 100 juta baris secara berurutan pada setiap kueri adalah $O(N)$ dan diciutkan saat dimuat.
4. **Ketersediaan & pemulihan tinggi**: Kegagalan perangkat keras atau kesalahan manusia (`DROP TABLE` / `DELETE` tanpa `WHERE`) memerlukan replikasi dan Pemulihan Point-in-Time (PITR) hingga tepat satu detik.

DBMS relasional (PostgreSQL, MariaDB/MySQL) menyelesaikan masalah ini menggunakan **model relasional, transaksi ACID, MVCC, pengindeksan B-tree/LSM-tree, Write-Ahead Logging (WAL), dan streaming/replikasi logis**.

---

## 2. Sejarah dan Terminologi

## 2. Arsitektur Basis Data dan Mekanisme Transaksi
Sistem manajemen basis data relasional menjamin integritas struktural dan isolasi melalui mekanisme ilmu komputer yang fundamental:
- **Model Data Relasional**: Dikonsepkan oleh E. F. Codd (1970, IBM). Entitas dan hubungan direpresentasikan sebagai relasi matematis (tabel) yang terdiri dari tupel bertipe (baris) dan atribut (kolom), yang ditanyakan via aljabar relasional deklaratif alih-alih pointer offset disk fisik.
- **Structured Query Language (`SQL`)**: Bahasa standar ISO/IEC yang dibagi menjadi beberapa sub-bahasa operasional: Data Definition (`DDL`), Data Manipulation (`DML`), Data Control (`DCL`), dan Transaction Control (`TCL`).
- **Jaminan Transaksi ACID**: Dirumuskan oleh Haerder dan Reuter (1983). **Atomisitas** memastikan eksekusi berhasil-semua-atau-gagal-sama-sekali; **Konsistensi** menjaga batasan skema yang dideklarasikan; **Isolasi** menjamin bahwa transaksi yang berjalan bersamaan dieksekusi seolah-olah strictly serial; **Daya Tahan (Durability)** menjamin mutasi yang sudah di-commit bertahan dari crash sistem atau pemadaman listrik berikutnya.
- **Multi-Version Concurrency Control (`MVCC`)**: Arsitektur konkurensi tanpa penguncian. Alih-alih memperoleh kunci tabel atau baris eksklusif selama operasi baca, basis data mempertahankan beberapa versi baris historis yang ditandai dengan pengidentifikasi transaksi (`XID`). Operasi baca tidak pernah memblokir operasi tulis yang memutasi data, dan operasi tulis tidak pernah memblokir operasi baca konkuren.
- **Write-Ahead Logging (`WAL`)**: Invarian daya tahan paling mendasar dalam mesin basis data. Sebelum halaman data kotor (dirty page) dalam memori di-flush ke tablespace tabel, rekaman log delta yang menjelaskan mutasi harus dipaksa masuk ke disk via `fsync()` ke dalam segmen WAL append-only. Kemajuan dilacak melalui Log Sequence Numbers (`LSN`) 64-bit yang meningkat secara monoton.
- **Logging Biner dan Replikasi (`binlog` & `GTID`)**: Dalam arsitektur MySQL/MariaDB, log biner mencatat modifikasi pernyataan atau baris logis untuk replikasi lintas node dan pemulihan, terpisah dari log redo fisik internal milik InnoDB. Global Transaction Identifiers (`GTID`) menetapkan ID unik kluster (`domain-server_id-seq`) yang memungkinkan failover replika yang mulus tanpa perhitungan koordinat log manual.
- **Struktur Data Indeks ($B^+$-Tree vs. LSM-Tree)**: Mesin basis data yang dioptimalkan untuk baca menyusun indeks sebagai $B^+$-Tree berorientasi halaman yang seimbang di mana node internal merutekan pencarian dan node daun yang tertaut menyimpan pointer baris. Sistem yang intensif menulis menggunakan Log-Structured Merge-Trees (`LSM-Tree`), menyerap insert ke dalam `MemTable` di memori dan men-flush run immutable yang terurut (`SSTables`) yang dipadatkan secara asinkron.
- **Point-in-Time Recovery (`PITR`)**: Prosedur pemulihan bencana yang memulihkan cadangan dasar fisik yang konsisten dan secara terus-menerus memutar ulang segmen aliran WAL atau binlog yang diarsipkan hingga stempel waktu mikrodetik, LSN, atau batas transaksi yang tepat, memulihkan basis data dari kesalahan operasional manusia yang fatal.

---

## 3. Dasar-dasar

### 3.1 Model Relasional & Subbahasa SQL
- **DDL (Bahasa Definisi Data)**: `CREATE`, `ALTER`, `DROP`, `TRUNCATE` (mendefinisikan skema, batasan, indeks).
- **DML (Bahasa Manipulasi Data)**: `SELECT`, `INSERT`, `UPDATE`, `DELETE`, `MERGE`.
- **TCL (Bahasa Kontrol Transaksi)**: `BEGIN`, `COMMIT`, `ROLLBACK`, `SAVEPOINT`.
- **DCL (Bahasa Kontrol Data)**: `GRANT`, `REVOKE`.

### 3.2 Jaminan ASAM
- **Atomicity**: Semua operasi dalam transaksi berhasil (`COMMIT`) atau tidak ada yang berlaku (`ROLLBACK` / pemulihan kerusakan melalui undo/WAL).
- **Konsistensi**: Transaksi mentransisikan database dari satu status valid yang memenuhi batasan ke status lainnya (`PRIMARY KEY`, `FOREIGN KEY`, `CHECK`).
- **Isolasi**: Transaksi serentak dijalankan seolah-olah diserialisasi, hingga tingkat isolasi yang dikonfigurasi.
- **Daya Tahan**: Setelah `COMMIT` kembali sukses, data tetap bertahan dari kerusakan melalui `fsync()` di log WAL/pengulangan.

### 3.3 Tingkat Isolasi & Anomali Baca (ANSI SQL + Berenson dkk.)

Mengapa database menawarkan beberapa tingkat isolasi daripada selalu menjalankan `Serializable`? Karena **isolasi yang lebih ketat memerlukan konkurensi dan latensi**. Memahami anomali *yang mana* yang diizinkan oleh setiap level sangat penting untuk mencegah bug keuangan dan inventaris yang tidak kentara:

1. **Bacaan Kotor**: Transaksi $T_2$ membaca data yang belum dikomit yang ditulis oleh $T_1$, yang kemudian diputar kembali.
2. **Pembacaan Tidak Dapat Diulang**: $T_1$ membaca baris $R$, $T_2$ melakukan `UPDATE` ke $R$, dan $T_1$ membaca ulang $R$ dengan melihat nilai berbeda dalam transaksi yang sama.
3. **Phantom Read**: $T_1$ menjalankan `SELECT ... WHERE dept = 'eng'` (mendapat 5 baris), $T_2$ melakukan `INSERT` ke `eng`, dan $T_1$ menjalankan ulang kueri dengan melihat 6 baris.
4. **Write Skew (Snapshot Isolation Anomaly)**: Misalkan dua dokter (Alice dan Bob) sedang bertugas, dan sebuah aturan mengharuskan setidaknya 1 dokter bertugas. Keduanya secara bersamaan membaca `count(*) = 2`, keduanya memutuskan aman untuk tidak melakukan panggilan, dan Alice memperbarui `Alice` sementara Bob memperbarui `Bob`. Karena memodifikasi **baris yang terputus-putus**, Isolasi Snapshot (`Repeatable Read` di PostgreSQL) tidak melihat konflik tulis-tulis dan melakukan keduanya—meninggalkan **0 dokter siap dipanggil**!

| Tingkat Isolasi | Bacaan Kotor | Bacaan Tidak Dapat Diulang | Bacaan Hantu | Tulis Kemiringan | Bawaan Mesin |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Baca Tanpa Komitmen** | Kemungkinan (ANSI); T/A di PG | Kemungkinan | Kemungkinan | Kemungkinan | — |
| **Baca Berkomitmen** | Dicegah | Kemungkinan | Kemungkinan | Kemungkinan | **Default PostgreSQL** |
| **Bacaan Berulang** | Dicegah | Dicegah | Dicegah di PG (Snapshot); Mungkin di ANSI | Mungkin di PG (Snapshot) | **MariaDB/InnoDB bawaan** |
| **Dapat diserialkan** | Dicegah | Dicegah | Dicegah | **Dicegah** (SSI di PG / 2PL di InnoDB) | — |

*Implementasi Mesin*: PostgreSQL memetakan `Read Uncommitted` ke `Read Committed`. `Repeatable Read`-nya menggunakan Isolasi Snapshot (transaksi melihat snapshot yang dibekukan pada kueri pertama), mencegah pembacaan bayangan, sementara `Serializable` menambahkan **Serializable Snapshot Isolation (SSI)** menggunakan kunci predikat `SIREAD` untuk mendeteksi siklus anti-ketergantungan rw yang berbahaya dan membatalkan satu transaksi (`SQLSTATE 40001`).

### 3.4 Indeks B+Tree vs. LSM-Tree (Pengorbanan Algoritmik & RUM)

Mesin penyimpanan menavigasi **RUM Conjecture**: Anda dapat mengoptimalkan paling banyak dua amplifikasi **Read**, **Update/Write**, dan **Memory/Space**.

1.**B+Pohon (PostgreSQL, InnoDB)**:
   - **Struktur**: Pohon $M$-ary seimbang pada halaman berukuran tetap (8 KiB di PG, 16 KiB di InnoDB). Node internal menyimpan kunci perutean; node daun menyimpan penunjuk tupel (atau baris berkerumun) yang ditautkan secara ganda untuk pemindaian rentang.
   - **Read Amplification (RA)**: Dengan ukuran halaman 8 KiB dan ~16B per kunci+penunjuk, fanout $F \approx 500$. Pohon 3 tingkat mengindeks kunci $500^3 = 125\text{ million}$—sehingga setiap pencarian titik memerlukan paling banyak **3–4 halaman dibaca** ($O(\log_F N)$).
   - **Write Amplification (WA)**: Memperbarui satu baris 100 byte akan mengotori seluruh halaman daun 8 KiB (ditambah data WAL + gambar satu halaman penuh setelah pos pemeriksaan), menghasilkan **WA $\approx 8192 / 100 \approx 82\times$** I/O acak.
2. **Pohon LSM (RocksDB, Cassandra, MyRocks)**:
   - **Struktur**: Penulisan ditambahkan secara berurutan ke WAL dan dimasukkan ke dalam struktur yang diurutkan dalam memori (**MemTable**, misalnya, SkipList). Saat penuh, MemTable akan ditampilkan sebagai **SSTable** (Tabel String yang Diurutkan) yang tidak dapat diubah di Level 0 ($L_0$). Latar belakang **pemadatan** mengurutkan $L_i$ menjadi $L_{i+1}$ (setiap tingkat $T\times$ lebih besar, biasanya $T = 10$).
   - **Amplifikasi Tulis**: Penulisan awal murni berurutan ($1\times$). Selama masa pakainya, setiap kunci ditulis ulang selama pemadatan di seluruh level $L$, sehingga menghasilkan $\text{WA} = O(T \cdot L)$ I/O berurutan—jauh lebih cepat pada SSD/HDD dibandingkan penulisan ulang halaman 8 KiB secara acak.
   - **Baca Amplifikasi & Filter Bloom**: Pencarian titik mungkin perlu memeriksa MemTable, semua SSTable $L_0$ (rentang yang tumpang tindih), dan 1 SSTable per level $L_1 \dots L_k$. Untuk menghindari pencarian disk yang tidak perlu, setiap SSTable melampirkan **Bloom filter** di dalam memori. Dengan $m/n = 10$ bit per kunci dan $k = 7$ fungsi hash, probabilitas positif palsu adalah $p \approx (1 - e^{-kn/m})^k \approx 0.82\%$, menghilangkan >99% pembacaan disk negatif.

| Properti | B+Pohon (PostgreSQL, InnoDB) | Pohon LSM (RocksDB, Cassandra, MyRocks) |
| :--- | :--- | :--- |
| **Tulis Jalur** | Pembaruan halaman acak di tempat + WAL | Penambahan berurutan ke WAL + RAM `MemTable` → `SSTable` yang tidak dapat diubah |
| **Baca Jalur** | $O(\log_F N)$ penjelajahan pohon (3–4 halaman dibaca) | Periksa `MemTable` + Filter Bloom + beberapa level `SSTable` |
| **Amplifikasi Tulis** | Tinggi untuk pembaruan acak (pengotoran halaman penuh 8K/16K) | Lebih rendah pada penulisan awal; latar belakang **pemadatan** menulis ulang SSTables |
| **Amplifikasi Ruang** | Fragmentasi halaman internal (~30% tipikal) | Duplikat sementara sampai pemadatan; kompresi tinggi |
| **Beban Kerja Terbaik** | Pencarian titik, pemindaian jangkauan, OLTP campuran R/W | Penyerapan banyak tulisan, rangkaian waktu, tambahkan log |

---

## 4. Arsitektur

### 4.1 Proses PostgreSQL & Arsitektur Memori

```mermaid
flowchart TD
    CLI["Client (psql / App)"] -->|"TCP 5432 / Unix Socket"| PM["Postmaster (Supervisor Process)"]
    PM -->|"fork()"| BE["Backend Process (1 per connection)"]
    subgraph Shared Memory
        SB["Shared Buffers (8 KiB pages)"]
        WB["WAL Buffers"]
        CL["CLOG / Commit Log & Lock Tables"]
    end
    BE <--> SB
    BE --> WB
    BGW["Background Writer & Checkpointer"] -->|"Flush dirty pages"| DATA["PGDATA / base/ (Heap & B-Tree files)"]
    WALW["WAL Writer"] -->|"Sequential fsync()"| WAL["pg_wal/ (16 MiB segments)"]
    ARCH["Archiver"] -->|"archive_command / pgBackRest"| REPO["Backup Repository (S3 / NFS)"]
    WALS["WAL Sender"] -->|"Streaming Replication"| REP["Standby Replica"]
```


### 4.2 Streaming vs. Replikasi Logis (Pengorbanan Sinkronisasi vs. Asinkron)
- **Replikasi Fisik (Streaming)**: Mereplikasi WAL byte-demi-byte mentah (`WAL Sender` → `WAL Receiver`). Replika tersebut merupakan tiruan fisik yang sama persis (Hot Standby hanya baca).
- **Replikasi Logis**: Mendekodekan WAL menjadi perubahan baris logis (`INSERT`/`UPDATE`/`DELETE`) melalui **Publikasi** (penerbit) dan **Langganan** (pelanggan), memungkinkan replikasi tabel selektif, peningkatan versi lintas-utama, dan pelanggan yang dapat ditulis.

**Latensi & Daya Tahan Komit Sinkron vs. Asinkron**:
Di PostgreSQL, `synchronous_commit` mengontrol kapan `COMMIT` mengembalikan kesuksesan ke klien:

| Modus | `fsync` utama | Tindakan Siaga Diperlukan Sebelum `COMMIT` Kembali | RPO (Kehilangan Data pada Kerusakan Utama) | Komit Latensi $L_{\text{commit}}$ |
| :--- | :--- | :--- | :--- | :--- |
| `off` | Asinkron (hingga `3 × wal_writer_delay`) | Tidak ada | Hingga ~600 mdtk WAL | Terendah ($L_{\text{RAM}}$) |
| `local` | `fsync` WAL lokal | Tidak ada | 0 pada kerusakan OS; >0 pada kehilangan disk | $L_{\text{local fsync}}$ |
| `remote_write` | `fsync` WAL lokal | OS Siaga `write()` (cache halaman, tanpa `fsync`) | 0 kecuali kehilangan daya ganda secara bersamaan | $L_{\text{local}} + \text{RTT}_{\text{net}}$ |
| `on` | `fsync` WAL lokal | Siaga menerima + `fsync`s WAL ke disk | **0 (Tidak ada kehilangan data)** | $L_{\text{local}} + \text{RTT}_{\text{net}} + L_{\text{rep fsync}}$ |
| `remote_apply` | `fsync` WAL lokal | Standby `fsync`s + **replay** WAL (terlihat dibaca) | **0** + baca-tulis-Anda saat siaga | $L_{\text{local}} + \text{RTT}_{\text{net}} + L_{\text{replay}}$ |

*CAP / Trade-Off Ketersediaan*: Dengan `synchronous_commit = on` dan satu siaga sinkron, jika siaga tersebut mogok atau mengalami partisi jaringan, **semua penulisan di blok utama tanpa batas waktu** hingga siaga kembali! Kluster produksi `RPO = 0` mengurangi hal ini dengan mengonfigurasi beberapa waktu siaga dengan sinkronisasi kuorum (`synchronous_standby_names = 'ANY 1 (stby1, stby2)'`).

---

## 5. Mekanisme Internal

### 5.1 MVCC, Vakum, dan Sampul XID 32-Bit

Agar pembaca tidak pernah memblokir penulis dan penulis tidak pernah memblokir pembaca, database mempertahankan beberapa versi dari setiap baris—tetapi PostgreSQL dan MariaDB/InnoDB menerapkannya dengan cara yang berlawanan:

1. **PostgreSQL (Tuple Heap Khusus Tambahan + `autovacuum`)**:
   - Setiap versi baris (**tuple**) membawa header 23-byte yang berisi `xmin` (XID yang menyisipkannya), `xmax` (XID yang menghapus/memperbaruinya, atau `0` jika aktif), dan `ctid` (penunjuk fisik `(page, offset)`).
   - `UPDATE` **tidak pernah mengubah data tupel lama di tempatnya**: ia memberi stempel `xmax = current_xid` pada tupel lama dan menyisipkan tupel *baru* ke heap (dengan `HOT`—Tuple Hanya Heap—pengoptimalan yang menghindari penulisan indeks jika tidak ada kolom yang diindeks berubah dan ada ruang kosong di halaman 8 KiB yang sama).
   - **Dead Tuple Bloat & `VACUUM`**: Setelah tidak ada snapshot transaksi aktif yang dapat melihat `xmax` lama, tupel lama sudah mati. `autovacuum` memindai halaman, menandai ruang mati yang dapat digunakan kembali di Free Space Map (FSM), dan memperbarui Peta Visibilitas (VM) sehingga Pemindaian Hanya Indeks dapat melewati pengambilan heap. (Catatan: `VACUUM` standar mengosongkan ruang *di dalam* tabel untuk penyisipan di masa mendatang; hanya `VACUUM FULL` yang menulis ulang tabel untuk memperkecil penggunaan disk OS, dengan mengorbankan kunci `ACCESS EXCLUSIVE`).
   - **Sampul XID 32-Bit**: XID PostgreSQL adalah bilangan bulat 32-bit yang tidak ditandatangani modulo $2^{32}$ ($\approx 4.29 \times 10^9$). Visibilitas menggunakan **hitungan modular**: $2^{31}$ ($\approx 2.14\text{ billion}$) XID di belakang XID saat ini adalah "di masa lalu" (terlihat), dan $2^{31}$ di depan adalah "di masa depan" (tidak terlihat). Jika tabel `xmin` terlama yang tidak dibekukan tertinggal lebih dari $2^{31}$ transaksi, **tiba-tiba tabel tersebut terbungkus di masa depan dan semua baris historis lenyap!**
     - *Pencegahan*: `autovacuum` menandai tupel lama dengan bit `FROZEN` khusus (`age(relfrozenxid) > autovacuum_freeze_max_age`, default 200M). Jika `autovacuum` tertinggal (misalnya, diblokir oleh transaksi menganggur yang sudah berjalan lama atau dinonaktifkan), dengan sisa $2^{31} - 3\times 10^6$ XID, PostgreSQL **menolak semua penulisan baru** (`ERROR: database is not accepting commands to avoid wraparound data loss`) dan memerlukan `VACUUM FREEZE` pengguna tunggal.
2. **MariaDB InnoDB (Indeks Cluster di Tempat + Pembatalan Log)**:
   - Pembaruan mengubah halaman indeks berkerumun *di tempat* dan menyalin nilai kolom sebelumnya ke **Rollback Segment (Undo Log)**. Pembaca merekonstruksi snapshot lama dengan mengikuti petunjuk undo. Tidak diperlukan `VACUUM`, namun transaksi yang berjalan lama mencegah pembatalan pembersihan log, pembengkakan `ibdata1` / `undo_001`.

### 5.2 Mengunci Hierarki
1. **Kunci tingkat baris**: `FOR UPDATE`, `FOR SHARE` (disimpan dalam header tuple di PG untuk menghindari kehabisan tabel kunci; disimpan dalam tabel hash kunci di InnoDB).
2. **Kunci tingkat meja**: `ACCESS SHARE` (`SELECT`), `ROW EXCLUSIVE` (`INSERT`/`UPDATE`/`DELETE`), `ACCESS EXCLUSIVE` (`ALTER TABLE`, `DROP TABLE`, `VACUUM FULL`—memblokir semuanya, bahkan `SELECT`!).
3. **Kebuntuan**: Terdeteksi secara otomatis melalui traversal grafik tunggu (`deadlock_timeout = 1s` di PG); mesin membatalkan satu transaksi korban dengan `ERROR: deadlock detected`.

### 5.3 WAL, Pos Pemeriksaan, dan Penyembuhan Halaman Robek
1. Klien mengeksekusi `UPDATE` → backend memodifikasi halaman di `shared_buffers` dan menambahkan data WAL ke `wal_buffers`.
2. Klien mengeksekusi `COMMIT` → `WAL Writer` memindahkan `wal_buffers` ke `pg_wal/` melalui `fsync()`. `COMMIT` mengembalikan kesuksesan.
3. Secara berkala (`checkpoint_timeout`, `max_wal_size`), **Checkpointer** menghapus semua halaman kotor dari file data `shared_buffers` ke `base/` dan menulis catatan `CHECKPOINT` ke WAL.
4. Saat mogok, PostgreSQL memulai dari LSN `CHECKPOINT` terakhir di `pg_control` dan memutar ulang WAL ke depan (**REDO**). Karena halaman PostgreSQL berukuran **8 KiB** sedangkan blok OS/disk berukuran **4 KiB**, kegagalan daya selama penulisan di latar belakang dapat menyebabkan setengah halaman baru dan setengah halaman lama (**halaman robek**). Dengan `full_page_writes = on`, PostgreSQL mencatat *seluruh* gambar halaman 8 KiB ke WAL pada modifikasi pertamanya setelah setiap pos pemeriksaan, memungkinkan pemulihan kerusakan untuk menimpa dan memulihkan halaman yang robek dengan bersih.

---

## 6. Ketergantungan

| Komponen | PostgreSQL (Debian/Ubuntu \| keluarga RHEL) | MariaDB (Debian/Ubuntu \| keluarga RHEL) |
| :--- | :--- | :--- |
| **Paket** | `postgresql`, `postgresql-client`, `pgbackrest` \| `postgresql-server`, `pgbackrest` | `mariadb-server`, `mariadb-client`, `mariadb-backup` \| `mariadb-server`, `mariadb-backup` |
| **Unit Sistem** | `postgresql@16-main` (pembungkus) \| `postgresql` | `mariadb.service` |
| **Pelabuhan Bawaan** | TCP `5432`, Unix `/var/run/postgresql/.s.PGSQL.5432` | TCP `3306`, Unix `/run/mysqld/mysqld.sock` |
| **Direktori Data** | `/var/lib/postgresql/<ver>/main` \| `/var/lib/pgsql/data` | `/var/lib/mysql` |
| **Direktori Konfigurasi** | `/etc/postgresql/<ver>/main/` \| `/var/lib/pgsql/data/` | `/etc/mysql/mariadb.conf.d/` \| `/etc/my.cnf.d/` |
| **Ketergantungan OS** | Memori bersama SysV/POSIX (`/dev/shm`), FS berkemampuan `fsync` (ext4/XFS), NTP/chrony (untuk stempel waktu PITR) | + `libaio` yang sama untuk InnoDB async I/O |

---

## 7. Antarmuka Baris Perintah

Bagian 7.1–7.4 menyediakan **referensi cepat 13 dimensi** untuk alat database inti. Bagian 7.5–7.6 menyediakan **Pedagogi Perintah 10 bagian lengkap** untuk `psql` dan `pg_basebackup`.

### 7.1 `psql` — Terminal Interaktif PostgreSQL (Referensi Cepat 13 Dimensi)
1. **Identitas biner**: `/usr/bin/psql` (paket `postgresql-client` / `postgresql`).
2. **Tujuan**: Menjalankan kueri SQL, perintah meta (`\d`, `\l`, `\du`), dan skrip SQL terhadap PostgreSQL.
3. **Tata bahasa sintaksis**: `psql [options] [dbname [username]]`
4. **Pilihan**: `-h <host>`, `-p <port>`, `-U <user>`, `-d <db>`, `-c "<sql>"`, `-f <file.sql>`, `-v ON_ERROR_STOP=1`, `-X` (abaikan `~/.psqlrc`), `-A -t` (hanya tupel yang tidak selaras untuk skrip).
5. **Masukan**: TTY Interaktif, `-c`, `-f`, `stdin`, `~/.pgpass`, env vars (`PGHOST`, `PGUSER`, `PGPASSWORD`, `PGSSLMODE`).
6. **Output**: Tabel selaras pada `stdout`; `stderr` untuk kesalahan/pemberitahuan SQL; `\pset format csv|json`.
7. **Efek samping**: Mengubah status database jika DML/DDL dijalankan; menulis `~/.psql_history`.
8. **Izin**: Pengguna OS untuk autentikasi rekan Unix, atau kredensial peran DB.
9. **Status keluar**: `0` normal; `1` koneksi fatal/kesalahan internal; Koneksi `2` gagal; Kesalahan skrip `3` (dengan `ON_ERROR_STOP=1`).
10. **Verifikasi**: `psql -c "SELECT version(), now();"` atau `pg_isready`.
11. **Diagnosis kesalahan**: `"FATAL: Peer authentication failed for user \"postgres\""` → soket Unix lokal memerlukan pengguna OS yang cocok (`sudo -u postgres psql`) atau `scram-sha-256` melalui `-h 127.0.0.1`.
12. **Penemuan**: `man 1 psql`, `\?` (meta-commands), `\h <SQL_CMD>` (bantuan sintaksis SQL di dalam `psql`).
13. **Catatan Distro**: Debian menggabungkan `psql` melalui `pg_wrapper` (`/usr/share/postgresql-common/pg_wrapper`) untuk mendukung cluster multi-versi.

### 7.2 `pg_basebackup` — Alat Pencadangan Basis Fisik (Referensi Cepat 13 Dimensi)
1. **Identitas biner**: `/usr/bin/pg_basebackup` (paket `postgresql-client`).
2. **Tujuan**: Mengambil salinan fisik online yang konsisten dari klaster PostgreSQL yang berjalan melalui protokol replikasi.
3. **Tata bahasa sintaksis**: `pg_basebackup [options] -D <target_dir>`
4. **Pilihan**: `-h <host>`, `-U <rep_user>`, `-D /var/lib/pgsql/data`, `-F p|t` (polos/tar), `-X stream|fetch` (termasuk WAL), `-R` (tulis `standby.signal` + `primary_conninfo` untuk replika pengaturan), `-P` (kemajuan), `-z` (gzip).
5. **Input**: Koneksi replikasi ke primer; memerlukan entri `pg_hba.conf` `replication`.
6. **Keluaran**: Kemajuan pada `stderr`; file cadangan yang ditulis ke `-D`.
7. **Efek samping**: Memicu pos pemeriksaan pada primer (gunakan `--checkpoint=fast` atau `spread` default); aliran WAL.
8. **Izin**: akses tulis OS ke `-D`; Peran DB dengan atribut `REPLICATION` (atau pengguna super).
9. **Status keluar**: `0` sukses; Kegagalan `1`.
10. **Verifikasi**: Periksa `backup_label` dan `PG_VERSION` di `-D`, atau mulai standby dan periksa `pg_stat_replication` di primer.
11. **Diagnosis kesalahan**: `"requested WAL segment ... has already been removed"` → gunakan `-X stream` (streaming WAL secara bersamaan) atau slot replikasi (`-S <slot>`).
12. **Penemuan**: `man 1 pg_basebackup`.
13. **Catatan Distro**: Perilaku upstream yang identik; Biner `pg_basebackup` harus cocok dengan versi utama server.

### 7.3 `pgbackrest` — Pencadangan Perusahaan & Manajer PITR (Referensi Cepat 13 Dimensi)
1. **Identitas biner**: `/usr/bin/pgbackrest` (paket `pgbackrest`).
2. **Tujuan**: Melakukan pencadangan penuh/diferensial/inkremental secara paralel, terkompresi, checksum, pengarsipan WAL, dan PITR ke repositori lokal/NFS/S3.
3. **Tata bahasa sintaksis**: `pgbackrest --stanza=<name> [options] <command>`
   Perintah: `stanza-create`, `check`, `backup`, `info`, `restore`, `archive-push`, `archive-get`.
4. **Opsi**: `--type=full|diff|incr`, `--delta` (hanya memulihkan file yang diubah), `--target="2026-11-29 10:15:00+00"`, `--target-action=promote`.
5. **Masukan**: `/etc/pgbackrest.conf` (atau `/etc/pgbackrest/pgbackrest.conf`), `PGDATA`, aliran WAL.
6. **Output**: `info` mencetak JSON (`--output=json`) atau ringkasan manusia dari set cadangan dan rentang WAL.
7. **Efek samping**: Menulis manifes cadangan, blok terkompresi, dan segmen WAL ke repo; `restore` menimpa `PGDATA` (dengan `--delta`).
8. **Izin**: Jalankan sebagai pengguna OS `postgres`.
9. **Status keluar**: `0` sukses; bukan nol dengan kode kesalahan tertentu (misalnya, kunci `27` ditahan, batas waktu arsip `42` habis).
10. **Verifikasi**: `pgbackrest --stanza=main check` dan `pgbackrest --stanza=main info`.
11. **Diagnosis kesalahan**: `"WAL segment ... was not archived before timeout"` → periksa izin `archive_command`, ruang disk repo, atau jangkauan jaringan/S3.
12. **Penemuan**: `pgbackrest help`, `https://pgbackrest.org/command.html`.
13. **Catatan Distro**: Jalur konfigurasi adalah `/etc/pgbackrest.conf` (RHEL) atau `/etc/pgbackrest/pgbackrest.conf` (Debian).

### 7.4 `mariadb-backup` — Hot Physical Backup untuk MariaDB (Referensi Cepat 13 Dimensi)
1. **Identitas biner**: `/usr/bin/mariadb-backup` (sebelumnya `mariabackup`, paket `mariadb-backup`).
2. **Tujuan**: Pencadangan fisik panas non-pemblokiran dari tablespace InnoDB + koordinat binlog.
3. **Tata bahasa sintaksis**: `mariadb-backup --backup --target-dir=<dir>` | `--prepare --target-dir=<dir>` | `--copy-back --target-dir=<dir>`.
4. **Pilihan**: `--user=backup`, `--password=...`, `--incremental-basedir=<dir>`.
5. **Input**: `/etc/my.cnf`, menjalankan direktori data `mariadbd` dan mengulang log.
6. **Keluaran**: Log diagnostik pada `stderr`; `xtrabackup_binlog_info` mencatat posisi GTID/binlog yang tepat.
7. **Efek samping**: `--prepare` menerapkan log pengulangan untuk membuat cadangan crash-konsisten sebelum pemulihan.
8. **Izin**: OS dibaca di `/var/lib/mysql`; Hak istimewa DB `RELOAD, PROCESS, LOCK TABLES, BINLOG MONITOR`.
9. **Status keluar**: `0` sukses (mencetak `completed OK!`); bukan nol pada kesalahan.
10. **Verifikasi**: Periksa `xtrabackup_checkpoints` dan `xtrabackup_binlog_info`.
11. **Diagnosis kesalahan**: `"InnoDB: Operating system error number 13"` → izin ditolak di `datadir`; dijalankan sebagai `mysql` atau `root`.
12. **Penemuan**: `man 1 mariadb-backup`, `mariadb-backup --help`.
13. **Catatan Distro**: Ditautkan sebagai `mariabackup` pada rilis lama; `mariadb-backup` adalah nama kanonik di MariaDB 10.6+/11.x.

---

### 7.5 Pedagogi Perintah: `psql`

- **A. Masalah & Motivasi**: Administrasi database, migrasi skema, dan diagnostik insiden memerlukan klien deterministik dan dapat dituliskan yang menggunakan protokol kabel PostgreSQL secara langsung—mendukung inspeksi interaktif (`\d+`, `\x`, `\watch`) dan pipeline migrasi CI/CD non-interaktif dengan semantik penghentian kesalahan yang ketat.
- **B. Identitas Perintah**: `/usr/bin/psql` (`postgresql-client` di Debian/Ubuntu; `postgresql` di RHEL). Catatan: di Debian/Ubuntu, `/usr/bin/psql` adalah symlink ke `pg_wrapper`, yang memilih biner klien yang cocok dengan versi cluster target.
- **C. Tata Bahasa Sintaks**: `psql [option...] [dbname [username]]` (atau libpq URI: `psql "postgresql://user@host:5432/db?sslmode=verify-full"`).
- **D. Penjelasan Token demi Token dari Perintah Sebenarnya**:
  ``` pesta
  psql -X -h 10.10.30.11 -p 5432 -U pengguna aplikasi -d appdb -v ON_ERROR_STOP=1 -1 -f /opt/migrations/004_idx.sql
  ```
  - `-X`: Mengabaikan `~/.psqlrc` sehingga alias pemformatan lokal pengguna tidak pernah merusak skrip otomatis.
  - `-h 10.10.30.11 -p 5432`: Terhubung melalui TCP (memicu aturan `host`/`hostssl` di `pg_hba.conf`, bukan aturan `local` soket Unix).
  - `-U appuser -d appdb`: Mengautentikasi sebagai peran `appuser` ke dalam database `appdb`.
  - `-v ON_ERROR_STOP=1`: Menyetel variabel `psql` `ON_ERROR_STOP` sehingga setiap kesalahan SQL segera membatalkan skrip dan mengembalikan kode keluar `3` (tanpa ini, `psql` mencetak kesalahan dan *terus mengeksekusi pernyataan berikutnya*!).
  - `-1` (`--single-transaction`): Membungkus seluruh file `-f` dalam `BEGIN; ... COMMIT;` sehingga kegagalan di tengah jalan akan dikembalikan dengan rapi.
  - `-f /opt/migrations/004_idx.sql`: Membaca pernyataan SQL dari file.
- **E. Analisis Keputusan Rekayasa**: Mengapa `-X -v ON_ERROR_STOP=1` dalam otomatisasi? Default `psql` dirancang untuk manusia interaktif: ia meneruskan kesalahan dalam skrip dan keluar dari `0` setelah pernyataan terakhir berhasil! Selalu pasangkan `-v ON_ERROR_STOP=1` dengan `-X` di CI/CD.
- **F. Semantik Input/Output**: Membaca perintah meta SQL atau garis miring terbalik (`\dt`, `\di+`, `\conninfo`, `\timing on`). Kata sandi dibaca dari `PGPASSWORD`, `~/.pgpass` (`0600`), atau perintah interaktif—jangan pernah meneruskan kata sandi pada tanda CLI (terlihat di `ps aux`).
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi**:
  ``` pesta
  sudo -u postgres psql -c "\conninfo"
  # Output: Anda terhubung ke database "postgres" sebagai pengguna "postgres" melalui soket di "/var/run/postgresql" di port "5432".
  ```
- **H. Variasi & Contoh Kontra**:
  - *Output yang dapat diurai mesin*: `psql -X -A -t -c "SELECT count(*) FROM pg_stat_activity;"` (`-A` tidak selaras, hanya tupel `-t`—tidak ada header atau footer jumlah baris).
  - *Contoh tandingan*: Menjalankan `psql -U postgres` sebagai pengguna Linux non-root `alice` melalui soket lokal gagal dengan `Peer authentication failed`, karena `local` defaultnya adalah `peer` (UID OS harus sama dengan peran DB). Gunakan `sudo -u postgres psql` atau `-h 127.0.0.1`.
- **SAYA. Verifikasi & Pemecahan Masalah**: Keluar dari `2` = kegagalan TCP/socket/auth; Keluar dari `3` = Kesalahan SQL di bawah `ON_ERROR_STOP=1`. Gunakan `PGSSLMODE=require` atau `verify-full` untuk menerapkan sisi klien TLS.
- **J. Penemuan & Transfer**: `man 1 psql`, `\?` (perintah meta), `\h ALTER SYSTEM` (tata bahasa SQL).

---

### 7.6 Pedagogi Perintah: `pg_basebackup`

- **A. Masalah & Motivasi**: Anda tidak dapat mencadangkan atau mengkloning server PostgreSQL yang sedang berjalan hanya dengan `cp -r` atau `rsync`, karena file data dimutasi terus-menerus di `shared_buffers` dan pada disk—penyalinan di tengah penulisan akan menghasilkan halaman yang sobek dan tidak konsisten. `pg_basebackup` menggunakan protokol replikasi fisik PostgreSQL (`START_BACKUP` / `STOP_BACKUP`) untuk melakukan streaming salinan dasar yang konsisten *ditambah* semua WAL yang dihasilkan selama penyalinan.
- **B. Identitas Perintah**: `/usr/bin/pg_basebackup` (`postgresql-client` / `postgresql`).
- **C. Tata Bahasa Sintaks**: `pg_basebackup [options] -D <target_directory>`
- **D. Penjelasan Token demi Token dari Perintah Sebenarnya**:
  ``` pesta
  sudo -u postgres pg_basebackup -h 10.10.30.11 -U replikator -D /var/lib/postgresql/16/main -Fp -Xs -P -R -c cepat
  ```
  - `sudo -u postgres`: Memastikan semua file yang dipulihkan adalah milik `postgres:postgres` dengan izin `0700`/`0600`.
  - `-h 10.10.30.11 -U replicator`: Menyambungkan ke database semu replikasi utama (`pg_hba.conf` harus mengizinkan `replication`).
  - `-D /var/lib/postgresql/16/main` : Tujuan `PGDATA` (harus kosong).
  - `-Fp`: Format biasa (menulis pohon direktori mentah yang siap untuk boot, vs format tar `-Ft` untuk arsip).
  - `-Xs`: **Streaming WAL** secara paralel melalui koneksi kedua saat file dasar disalin (penting agar file utama tidak mendaur ulang WAL yang diperlukan sebelum pencadangan selesai).
  - `-P`: Mencetak kemajuan langsung (`KB/s`, persentase) ke `stderr`.
  - `-R`: Secara otomatis menulis `standby.signal` dan menambahkan `primary_conninfo` ke `postgresql.auto.conf`, mengubah salinan menjadi Hot Standby yang siap dimulai.
  - `-c fast`: Memicu pos pemeriksaan langsung pada primer alih-alih menyebarkan I/O melalui `checkpoint_completion_target`.
- **E. Analisis Keputusan Rekayasa**: Mengapa `-Xs` (`stream`) dan bukan `-Xf` (`fetch`) atau `-Xn` (`none`)? Dengan `-Xf`, segmen utama mungkin mendaur ulang segmen WAL lama selama pencadangan multi-jam kecuali `wal_keep_size` berukuran besar, yang pada akhirnya menyebabkan kegagalan pencadangan. `-Xs` mengalirkan WAL secara terus menerus saat dihasilkan.
- **F. Semantik Input/Output**: Mengalirkan potongan tar/file `BASE_BACKUP` melalui TCP 5432; menulis `backup_label` (merekam LSN `START WAL LOCATION` yang tepat) dan `PG_VERSION` ke `-D`.
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi**: Jalankan dalam keadaan siaga setelah mengosongkan `PGDATA`, lalu mulai `postgresql` dan centang `SELECT * FROM pg_stat_replication;` pada primer.
- **H. Variasi & Contoh Kontra**:
  - *Contoh tandingan*: Menghilangkan `-R` saat membuat replika menyebabkan node baru melakukan booting sebagai **utama independen** (garis waktu divergen / otak terpisah) alih-alih memasuki pemulihan!
  - *Penyematan slot replikasi*: Tambahkan `-S standby1 -C` untuk membuat dan menggunakan slot replikasi fisik sehingga WAL dijamin dipertahankan.
- **SAYA. Verifikasi & Pemecahan Masalah**: Konfirmasikan `standby.signal` ada di `-D` dan `pg_is_in_recovery()` mengembalikan `t` setelah startup.
- **J. Penemuan & Transfer**: `man 1 pg_basebackup`.

---

## 8. Bahasa Konfigurasi

### 8.1 `postgresql.conf`

#### Tingkat Karakter & Mekanika Leksikal
- **Parser**: Flex/Bison lexer/parser (`guc-file.l`) di dalam proses postmaster.
- **Sintaks**: `parameter = value` (`=` bersifat opsional; spasi juga memisahkan kunci dan nilai).
- **Komentar**: `#` memulai komentar di mana saja dalam satu baris (di luar tanda kutip tunggal).
- **Quoting & Escaping**: Nilai string yang berisi spasi, koma, atau `#` harus diapit dengan **tanda kutip tunggal** (`'...'`). Kutipan tunggal literal di dalam string di-escape dengan menggandakannya (`''`) atau `\'`.
- **Tipe & Unit Data**:
  - Boolean: `on`/`off`, `true`/`false`, `1`/`0` (tidak peka huruf besar-kecil).
  - Unit memori: `kB`, `MB`, `GB`, `TB` — **sangat biner (berbasis 1024)** dan peka huruf besar-kecil (`1MB = 1024 kB`).
  - Satuan waktu: `us`, `ms`, `s`, `min`, `h`, `d`.
  - Drop-in: `include_dir = 'conf.d'` memuat file `*.conf` dalam urutan leksikografis.

#### Mekanika Tingkat Semantik
- **Hierarki Prioritas (Terendah hingga Tertinggi)**:
  1. `postgresql.conf` (dan file `include_dir` secara berurutan; **kemenangan pertandingan terakhir**).
  2. `postgresql.auto.conf` (secara otomatis disertakan *terakhir* oleh PostgreSQL; ditulis oleh `ALTER SYSTEM SET ...;`—**selalu menggantikan `postgresql.conf`**!).
  3. Per database / per peran (`ALTER DATABASE ... SET`, `ALTER ROLE ... SET`).
  4. Per sesi (`SET work_mem = '64MB';` untuk parameter konteks `user`/`superuser`).
- **Konteks & Muat Ulang vs. Mulai Ulang**:
  Setiap parameter GUC (Grand Unified Configuration) memiliki `context` (terlihat di `pg_settings.context`):
  - `postmaster`: Membutuhkan **restart layanan penuh** (`shared_buffers`, `max_connections`, `wal_level`, `ssl`).
  - `sighup`: Berlaku secara dinamis pada `systemctl reload postgresql` atau `SELECT pg_reload_conf();` (`work_mem`, `archive_command`, `log_min_duration_statement`).
- **Perilaku Validasi & Kesalahan**:
  -`SELECT name, error FROM pg_file_settings WHERE error IS NOT NULL;`
  - **Kegagalan Asimetris**: Kesalahan sintaksis fatal mencegah startup awal (**fail-closed**), sedangkan nilai yang tidak valid selama pemuatan ulang `SIGHUP` dicatat dan **diabaikan** (**fail-open**—server tetap berjalan dengan nilai lama).

### 8.2 `pg_hba.conf` (Otentikasi Berbasis Host)

#### Tingkat Karakter & Mekanika Leksikal
- **Parser**: Tokenizer berorientasi garis di postmaster; dimuat ulang di `SIGHUP`.
- **Tokenisasi**: 5 atau 6 bidang yang dipisahkan spasi per baris (`TYPE DATABASE USER [ADDRESS] METHOD [OPTIONS]`). `#` memulai komentar.
- **Penawaran & Token Spesial**:
  - Tanda kutip ganda (`"My DB"`) mempertahankan spasi di database/nama peran.
  - Awalan `+` (`+app_group`) cocok dengan peran apa pun yang menjadi anggota `app_group`.
  - Awalan `@` (`@/etc/postgresql/allowed_dbs.txt`) menyertakan daftar dari file eksternal.
  - Daftar yang dipisahkan koma (`appdb,analytics`) memiliki **tanpa spasi** setelah koma.
- **Primitif Lapangan**:
  - `TYPE`: `local` (soket domain Unix—**TIDAK memiliki bidang `ADDRESS`!**), `host` (TCP polos atau TLS), `hostssl` (diperlukan TCP + TLS), `hostnossl` (teks biasa TCP saja).
  - `ADDRESS`: IPv4/IPv6 CIDR (`10.10.30.0/24`, `::1/128`), atau `samehost` / `samenet`.
  - `METHOD`: `scram-sha-256` (RFC 5802, disarankan), `cert` (sertifikat klien mTLS), `peer` (UID OS lokal == peran DB), `reject` (penolakan langsung), `trust` (**tanpa kata sandi—tidak pernah dalam produksi**), `md5` (warisan/usang).

#### Mekanika Tingkat Semantik (Kemenangan Pertandingan Pertama yang Sensitif terhadap Pesanan!)
PostgreSQL memindai `pg_hba.conf` **dari atas ke bawah dan berhenti pada catatan SANGAT PERTAMA yang `TYPE`, `DATABASE`, `USER`, dan `ADDRESS` cocok dengan koneksi masuk**:

```text
# TYPE  DATABASE        USER            ADDRESS                 METHOD
local   all             postgres                                peer
host    all             all             10.10.30.0/24           reject       # <-- TRAP!
hostssl replication     replicator      10.10.30.12/32          scram-sha-256
```

Pada contoh di atas, koneksi `replicator` dari `10.10.30.12` cocok dengan baris 2 (`10.10.30.0/24` + `all` + `all`) dan **segera ditolak**—PostgreSQL **tidak pernah** mengevaluasi baris 3! Meskipun baris 2 memiliki `scram-sha-256` dan autentikasi gagal, PostgreSQL **tidak** lolos ke baris berikutnya.
- **Disiplin Pengurutan Aturan**: Selalu tempatkan aturan **paling spesifik** (`replicator` `/32`, `admin` `/32`, pengecualian `reject` eksplisit) *di atas* aturan subnet luas (`10.10.30.0/24`), dan tempatkan `hostssl` di atas `host` serbaguna.
- **Validasi & Perilaku Kesalahan**: `SELECT line_number, type, database, user_name, address, auth_method, error FROM pg_hba_file_rules;` mem-parsing file *dan* memunculkan kesalahan sintaksis di kolom `error`. Koneksi tidak cocok dengan aturan **gagal ditutup** (`FATAL: no pg_hba.conf entry for host ...`).

---

## 9. Instalasi dan Implementasi

### 9.1 PostgreSQL 16 + Replikasi Streaming + `pgBackRest` (Pengaturan Manual)

**Debian / Ubuntu**:

```bash
sudo apt-get update && sudo apt-get install -y postgresql pgbackrest
# Cluster auto-initialized at /var/lib/postgresql/16/main; config at /etc/postgresql/16/main/
```

**RHEL / Rocky / AlmaLinux**:

```bash
sudo dnf install -y postgresql-server pgbackrest
sudo postgresql-setup --initdb
sudo systemctl enable --now postgresql
```


1. **Konfigurasi Utama (`postgresql.conf`)**:

```ini
listen_addresses = '0.0.0.0'
password_encryption = scram-sha-256
wal_level = replica
archive_mode = on
archive_command = 'pgbackrest --stanza=main archive-push %p'
max_wal_senders = 5
wal_keep_size = 512MB
ssl = on
```

2. **Buat peran replikasi & konfigurasikan `pg_hba.conf`**:

```sql
CREATE ROLE replicator WITH REPLICATION LOGIN PASSWORD 'StrongRepPassword!';
```

Tambahkan ke `pg_hba.conf`:

```text
hostssl replication replicator 10.10.30.12/32 scram-sha-256
```

3. **Inisialisasi Siaga (`10.10.30.12`)**:

```bash
sudo systemctl stop postgresql
sudo -u postgres rm -rf /var/lib/postgresql/16/main/*   # RHEL: /var/lib/pgsql/data/*
sudo -u postgres pg_basebackup -h 10.10.30.11 -U replicator -D /var/lib/postgresql/16/main -Fp -Xs -P -R
sudo systemctl start postgresql
```

4. **Konfigurasi `pgBackRest` (`/etc/pgbackrest/pgbackrest.conf`)**:

```ini
[global]
repo1-path=/var/lib/pgbackrest
repo1-retention-full=2
process-max=2

[main]
pg1-path=/var/lib/postgresql/16/main
```

Jalankan `sudo -u postgres pgbackrest --stanza=main stanza-create && sudo -u postgres pgbackrest --stanza=main check && sudo -u postgres pgbackrest --stanza=main backup --type=full`.

---

## 10. Verifikasi dan Validasi

| Periksa | Perintah | Keluaran Sehat |
| :--- | :--- | :--- |
| **Layanan & Pelabuhan** | `pg_isready -h 127.0.0.1 -p 5432` | `127.0.0.1:5432 - accepting connections` |
| **Audit Konfigurasi** | `SELECT name, error FROM pg_file_settings WHERE error IS NOT NULL;` | `0 rows` |
| **Audit HBA** | `SELECT line_number, type, database, auth_method, error FROM pg_hba_file_rules;` | Kolom `error` kosong di semua baris |
| **Replikasi** | `SELECT client_addr, state, sync_state, pg_wal_lsn_diff(pg_current_wal_lsn(), replay_lsn) AS lag_bytes FROM pg_stat_replication;` | `state = streaming`, `lag_bytes` dekat `0` |
| **Status Replika** | `SELECT pg_is_in_recovery(), pg_last_wal_replay_lsn();` (siaga) | `pg_is_in_recovery = t` |
| **Cadangan/Arsip** | `sudo -u postgres pgbackrest --stanza=main check` | `INFO: check command end: completed successfully` |

---

## 11. Pemecahan masalah

### Metode Diagnostik Basis Data Terstruktur 10 Langkah
1. **Periksa proses & soket**: `systemctl status postgresql`, `ss -tulpn | grep 5432`.
2. **Baca log kesalahan database**: `/var/log/postgresql/postgresql-16-main.log` (Debian) atau `/var/lib/pgsql/data/log/` (RHEL).
3. **Uji konektivitas & autentikasi**: `pg_isready`, `psql -h <ip> -U <user> -d <db>` (bedakan TCP/firewall vs. `pg_hba.conf` vs. kata sandi).
4. **Periksa ruang disk & inode**: `df -h`, `df -i` (`pg_wal` atau `PGDATA` langsung menyebabkan `PANIC: could not write to file`).
5. **Periksa kueri & kunci aktif**:
   ```sql
   PILIH pid, status, wait_event_type, wait_event, now() - durasi query_start AS, kiri(query, 80)
   DARI pg_stat_activity WHERE status != 'idle' ORDER BY durasi DESC;
   ```
6. **Identifikasi rantai pemblokiran**: `SELECT pid, pg_blocking_pids(pid), query FROM pg_stat_activity WHERE cardinality(pg_blocking_pids(pid)) > 0;`
7. **Periksa jeda & slot replikasi**: `pg_stat_replication` dan `pg_replication_slots` (slot replikasi yang tidak aktif mencegah daur ulang WAL dan mengisi disk!).
8. **Periksa autovacuum & kembung**: `SELECT relname, n_dead_tup, last_autovacuum FROM pg_stat_user_tables ORDER BY n_dead_tup DESC LIMIT 10;`
9. **Analisis rencana kueri**: `EXPLAIN (ANALYZE, BUFFERS) SELECT ...;` (cari `Seq Scan` di tabel besar, perkiraan `actual rows` vs `rows` → jalankan `ANALYZE`).
10. **Verifikasi kesehatan cadangan/arsip**: `SELECT * FROM pg_stat_archiver;` (`failed_count`, `last_failed_wal`).

### Mode Kegagalan Umum
- **Pengisian Slot Replikasi Tidak Aktif `pg_wal/`**: Replika yang terputus dengan slot persisten menahan WAL tanpa batas waktu hingga `PGDATA` mencapai 100% dan PostgreSQL panik. Perbaiki: atur `max_slot_wal_keep_size` (PG 13+) dan lepaskan slot mati melalui `SELECT pg_drop_replication_slot('slot_name');`.
- **Koneksi Kelelahan (`FATAL: sorry, too many clients already`)**: Aplikasi tidak memiliki penyambung koneksi. Perbaiki: terapkan **PgBouncer** dalam mode pengumpulan `transaction` daripada menaikkan `max_connections` secara membabi buta (setiap backend PG menggunakan ~5–10 MB RAM + pertikaian tabel kunci).

---

## 12. Keamanan

- **Otentikasi**: Menerapkan `scram-sha-256` (RFC 5802 / salted challenge-response) atau `cert` (mTLS) di `pg_hba.conf`. Jangan pernah menggunakan `trust` atau `password` yang tidak terenkripsi.
- **Enkripsi Transportasi**: Tetapkan `ssl = on`, `ssl_min_protocol_version = 'TLSv1.2'`, dan gunakan `hostssl` di `pg_hba.conf` sehingga koneksi TCP teks biasa ditolak.
- **Pemisahan Peran (Hak Istimewa Terkecil)**: Aplikasi tidak boleh terhubung sebagai `postgres` (pengguna super). Buat **peran pemilik** (untuk migrasi) dan **peran runtime** (khusus `SELECT, INSERT, UPDATE, DELETE`). Cabut `CREATE` pada skema `public` (default di PG 15+).
- **Pencegahan Injeksi SQL**: Gunakan kueri berparameter/pernyataan yang disiapkan secara eksklusif—jangan pernah menggabungkan input pengguna ke dalam SQL.
- **Audit Logging**: Aktifkan ekstensi `pgaudit` atau konfigurasikan `log_statement = 'ddl'`, `log_connections = on`, `log_disconnections = on`.

---

## 13. Rekayasa Lanjutan

- **Ukuran Memori (PostgreSQL)**:
  - `shared_buffers`: Mulai dari **25% dari total RAM** (cache halaman OS menyimpan sisanya; hindari >40% untuk mencegah overhead buffering ganda).
  - `effective_cache_size`: Disetel ke **50–75% dari total RAM** (hanya petunjuk perencana; memberi tahu pengoptimal berapa banyak cache OS + PG yang kemungkinan hangat).
  - `work_mem`: Memori per-sortir/hash-node (bukan per-koneksi!). Tetap sederhana (`16MB`–`64MB`) karena satu kueri kompleks dengan 4 jenis di 100 koneksi dapat mengalokasikan $4 \times 100 \times \text{work\_mem}$.
- **Connection Pooling (`PgBouncer`)**: Menggandakan ribuan koneksi klien yang berumur pendek ke kumpulan kecil (misalnya, `2 × CPU cores` ke `4 × CPU cores`) dari proses backend PostgreSQL, memangkas peralihan konteks dan overhead snapshot.
- **Ketersediaan Tinggi & Pencegahan Otak Terbelah**: Replikasi streaming saja **tidak** menyediakan failover otomatis. Produksi HA memerlukan orkestrator yang didukung konsensus (**Patroni** + `etcd`/`Consul`) menggunakan kunci pemimpin terdistribusi dan **watchdog/STONITH** sehingga dua node tidak pernah menerima penulisan secara bersamaan (otak terpisah).

---

## 14. Laboratorium Praktek

### Lab I2.1: Replikasi Streaming PostgreSQL & Pemulihan Point-in-Time (PITR)
1. **Tujuan Pembelajaran**: Konfigurasikan replikasi streaming fisik, lakukan pencadangan `pgBackRest`, masukkan `DROP TABLE` yang tidak disengaja, dan pulihkan tepat pada detik sebelum penghapusan.
2. **Pengetahuan yang Diperlukan**: Bagian 3–10 modul ini.
3. **Lingkungan yang Diperlukan**: 2 VM (`pg-primary` `10.10.30.11`, `pg-standby` `10.10.30.12`).
4. **Topologi**: `pg-primary` (TCP 5432) → streaming WAL → `pg-standby`; `pg-primary` mengarsipkan WAL ke `/var/lib/pgbackrest`.
5. **Pengalamatan**: `10.10.30.11` (utama), `10.10.30.12` (siaga).
6. **Kondisi Awal**: PostgreSQL 16 dan `pgbackrest` diinstal pada kedua node.
7. **Tugas**:
   - Konfigurasikan `pg-primary` dengan `wal_level = replica`, `archive_mode = on`, dan `pgBackRest` stanza `main`.
   - Ambil cadangan penuh (`pgbackrest --stanza=main backup --type=full`).
   - Inisialisasi `pg-standby` melalui `pg_basebackup -R` dan verifikasi streaming di `pg_stat_replication`.
   - Buat tabel `orders (id int, amount numeric)`, masukkan 100 baris, catat stempel waktu `T1 = now()`, tunggu 5 detik, jalankan `DROP TABLE orders;`.
   - Hentikan PostgreSQL di `pg-primary`, jalankan `pgbackrest --stanza=main --delta --type=time --target="<T1>" --target-action=promote restore`, mulai PostgreSQL, dan verifikasi `orders` telah dipulihkan.
8. **Perilaku yang Diharapkan**: `orders` dengan 100 baris muncul setelah promosi PITR.
9. **Verifikasi**: `SELECT count(*) FROM orders;` mengembalikan `100`; `pg_is_in_recovery()` mengembalikan `f`.
10. **Injeksi Kegagalan**: Salah mengurutkan `pg_hba.conf` dengan menempatkan `host all all 10.10.30.0/24 reject` di atas garis `replicator`, memuat ulang, dan memulai ulang siaga.
11. **Pemecahan Masalah Sistematis**: Periksa log `pg-standby` (`FATAL: pg_hba.conf rejects connection for host "10.10.30.12", user "replicator"`), kueri `pg_hba_file_rules` pada log utama, perbaiki urutan aturan, muat ulang.
12. **Pembersihan**: Hentikan layanan, hapus stanza pengujian atau snapshot VM kembali ke kondisi bersih.
13. **Eksperimen Lebih Lanjut**: Uji `synchronous_commit = remote_apply` dan ukur dampak latensi tulis saat `tc netem delay 20ms` dimasukkan ke `pg-standby`.

---

## 15. Penilaian (Tingkat Kompetensi 1–5)

| Tingkat | Tugas Penilaian | Kriteria Lulus |
| :--- | :--- | :--- |
| **Level 1 (Fondasi)** | Jelaskan ACID, MVCC (PostgreSQL `xmin`/`xmax` vs. InnoDB membatalkan log), dan mengapa B+Trees berbeda dari LSM-Trees untuk beban kerja yang banyak menulis. | Penjelasan mekanistik yang jelas dan akurat tentang visibilitas tuple, autovacuum, dan trade-off penulisan/pemadatan. |
| **Tingkat 2 (Praktisi)** | Menggunakan `psql` dan `man`, buat peran aplikasi dengan hak paling rendah, konfigurasikan `pg_hba.conf` untuk `scram-sha-256` melalui TLS (`hostssl`), dan verifikasi melalui `pg_hba_file_rules`. | Peran non-pengguna super, `hostssl` diterapkan, nol `error` di `pg_hba_file_rules`. |
| **Level 3 (Insinyur Sistem)** | Terapkan replikasi streaming PostgreSQL antara dua node, ambil cadangan `pgBackRest`, dan buktikan lag replikasi adalah `< 1 MB` melalui `pg_stat_replication`. | Replika streaming yang berfungsi, cadangan terverifikasi `info`, bukti lag SQL. |
| **Level 4 (Insinyur Senior)** | Diagnosis dan atasi: (a) disk penuh di `pg_wal` yang disebabkan oleh slot replikasi yatim piatu, (b) bug prioritas `pg_hba.conf`, dan (c) penulisan pemblokiran pertikaian kunci tabel. | Bukti dari `pg_replication_slots`, `pg_hba_file_rules`, dan `pg_blocking_pids()`, ditambah remediasi bersih. |
| **Level 5 (Arsitek Utama)** | Rancang arsitektur HA PostgreSQL untuk sistem OLTP keuangan yang memerlukan `RPO = 0`, `RTO < 30s`, dan 5.000 koneksi aplikasi secara bersamaan. | Desain yang dapat dipertahankan yang menentukan Patroni +etcd+watchdog, replikasi sinkron, pengumpulan transaksi PgBouncer, dan PITR di luar lokasi. |

---

## 16. Referensi

1. Codd, EF (1970). *Model Data Relasional untuk Bank Data Bersama Besar*. Komunikasi ACM, 13(6), 377–387.
2. Berenson, H., dkk. (1995). *Kritik terhadap Tingkat Isolasi ANSI SQL*. Catatan ACM SIGMOD, 24(2), 1–10.
3. O'Neil, P., Cheng, E., Gawlick, D., & O'Neil, E. (1996). *Pohon Penggabungan Terstruktur Log (Pohon LSM)*. Acta Informatica, 33(4), 351–385.
4. **Dokumentasi Resmi PostgreSQL**: *Konfigurasi Server*, *Otentikasi Klien (`pg_hba.conf`)*, *Kontrol Konkurensi (MVCC)*, *Write-Ahead Logging (WAL)*, *Pengarsipan Berkelanjutan dan Pemulihan Point-in-Time (PITR)* — `https://www.postgresql.org/docs/current/`
5. **Panduan Pengguna Resmi pgBackRest**: `https://pgbackrest.org/user-guide.html`
6. **Basis Pengetahuan MariaDB**: *InnoDB*, *Log Biner*, *Replikasi*, *Mariabackup* — `https://mariadb.com/kb/en/documentation/`
7. **RFC 5802**: *Mekanisme Otentikasi Respon Tantangan Asin (SCRAM)* (IETF, 2010).
8. **Halaman Manual Linux**: `psql(1)`, `pg_basebackup(1)`, `pg_ctl(1)`, `pg_isready(1)`, `mariadb-backup(1)`.
