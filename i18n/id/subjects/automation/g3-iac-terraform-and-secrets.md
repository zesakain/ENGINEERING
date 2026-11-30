---
i18n:
  source: subjects/automation/g3-iac-terraform-and-secrets.md
  source_hash: c85155fb4da2
  status: translated
---

# G3: Infrastruktur sebagai Kode (Terraform / OpenTofu) dan Manajemen Rahasia

## 1. Pendahuluan dan Definisi Masalah

### Apa Itu
**Infrastruktur sebagai Kode (IaC)** adalah praktik penyediaan, mutasi, dan penghancuran sumber daya komputasi, jaringan, penyimpanan, dan SaaS menggunakan definisi deklaratif yang dikontrol versi dan dapat dibaca mesin, bukan konsol web manual ("ClickOps") atau skrip imperatif. **OpenTofu** (fork sumber terbuka Linux Foundation dari Terraform) dan **Terraform** adalah mesin orkestrasi IaC deklaratif standar industri, dipasangkan dengan sistem manajemen rahasia kriptografi (**HashiCorp Vault / OpenBao**, **Mozilla SOPS**, dan **`age`**).

### Masalah Apa yang Dipecahkan
1. **Kerapuhan Skrip Imperatif**: Skrip Bash atau Python yang memanggil API cloud (`aws ec2 run-instances`) membuat sumber daya duplikat saat dijalankan kembali, tidak dapat dengan mudah menghitung perbedaan minimal, dan gagal membersihkan sumber daya yang terhapus saat satu baris dihapus dari skrip.
2. **Divergensi & Penyimpangan Lingkungan**: Lingkungan staging dan produksi menjadi terpisah ketika teknisi mengklik konsol cloud selama insiden tanpa mencatat perubahan di Git.
3. **Kesenjangan Manajemen Orkestrasi vs. Konfigurasi**: Ansible unggul dalam mengonfigurasi *di dalam* OS, namun menyediakan VPC, subnet, data DNS, kebijakan IAM, dan VM yang mendasarinya memerlukan orkestrator grafik ketergantungan yang berstatus.
4. **Masalah "Secret Zero" & State-File Exposure**: IaC dan pipeline otomatisasi memerlukan kredensial untuk dijalankan, dan file status IaC sering kali berisi output sensitif (kata sandi DB, kunci pribadi) yang tidak boleh dikomit dalam teks biasa.

### Orkestrasi vs. Manajemen Konfigurasi & Pertukaran Deklaratif vs. Imperatif
| Dimensi | Orkestrasi Infrastruktur (OpenTofu / Terraform) | Manajemen Konfigurasi (Mungkin) |
| :--- | :--- | :--- |
| **Lapisan Utama** | Infrastruktur & API Cloud/Hypervisor (VPC, VM, LB, DNS, IAM, K8) | Internal Sistem Operasi (paket, unit systemd, konfigurasi `/etc`, pengguna) |
| **Model Eksekusi** | **Stateful Declarative**: membandingkan HCL yang diinginkan dengan `.tfstate` + API langsung | **Konvergen Tanpa Negara**: memeriksa status host target langsung melalui SSH saat runtime |
| **Siklus Hidup** | Penghancuran penuh CRUD + ketergantungan (`destroy`) | Terutama konvergensi (Buat/Perbarui); penghapusan memerlukan `state: absent` |
| **Praktik Terbaik** | Sediakan infrastruktur dasar & VM yang tidak dapat diubah, lalu serahkan inventaris ke Ansible atau `cloud-init` | Konfigurasikan OS/middleware di dalam VM yang disediakan atau buat image Golden Packer |

**Mengapa Skrip Imperatif Gagal untuk Infrastruktur**: Jika Anda menulis skrip Bash yang memanggil `aws ec2 run-instances` dan kemudian menghapus baris tersebut dari skrip, menjalankan kembali skrip tersebut **tidak** menghapus VM yang ditinggalkan—karena skrip imperatif tidak memiliki memori dari apa yang dibuat sebelumnya. OpenTofu/Terraform menyelesaikan masalah ini dengan menyimpan pemetaan `.tfstate` antara kode HCL Anda dan ID sumber daya dunia nyata, jadi menghapus blok `resource` akan menghitung `- destroy`.

---

## 2. Sejarah dan Terminologi

### Evolusi
- **2014**: HashiCorp merilis **Terraform** (ditulis dalam Go), memperkenalkan HCL dan model plugin penyedia terpadu di AWS, GCP, Azure, libvirt, dan DNS.
- **2023–2024**: Setelah HashiCorp melisensikan ulang Terraform di bawah Lisensi Sumber Bisnis (BSL 1.1), proyek **OpenTofu** bercabang di bawah Linux Foundation (MPL-2.0), mempertahankan kompatibilitas drop-in HCL dan penyedia sambil menambahkan fitur seperti **enkripsi status** di sisi klien.
- **Secrets Evolution**: File `.env` teks biasa → file terenkripsi GPG → **HashiCorp Vault** (2015, sewa dinamis) dan **SOPS + `age`** (2019+, enkripsi GitOps ringan tanpa kompleksitas web-of-trust GPG).

### Prinsip dan Arsitektur Infrastructure as Code
IaC modern memperlakukan penyediaan infrastruktur sebagai pengembangan perangkat lunak yang deterministik dan terkontrol versi:
- **Model Deklaratif vs. Imperatif**: Otomasi imperatif menentukan langkah-langkah temporal yang tepat ("alokasikan subnet A, lalu buat rute B"); IaC deklaratif menentukan grafik status target ("pastikan subnet A ada dengan rute B terpasang"). Mesin secara otomatis menyintesis mutasi yang diperlukan.
- **Arsitektur Penyedia (Provider)**: Plugin biner Go yang dikompilasi (seperti `terraform-provider-aws` atau `terraform-provider-libvirt`) yang berkomunikasi dengan mesin inti melalui soket lokal `gRPC`. Penyedia menerjemahkan skema HCL generik ke dalam panggilan API cloud/hypervisor target yang konkret.
- **Mesin Status (`terraform.tfstate`)**: Pemetaan JSON persisten yang menghubungkan alamat HCL yang dideklarasikan (`aws_instance.web`) dengan pengenal sumber daya penyedia sebenarnya (`i-0abc123...`) dan atribut yang dicatat. Berkas status berfungsi sebagai sumber kebenaran tunggal mesin di antara proses eksekusi.
- **Drift Infrastruktur**: Perbedaan yang terjadi ketika sumber daya cloud atau hypervisor dunia nyata dimodifikasi di luar pita (melalui konsol web atau perintah CLI langsung) tanpa memperbarui kode HCL atau menjalankan rencana rekonsiliasi.
- **Backend Jarak Jauh dan Penguncian Terdistribusi**: Mekanisme penyimpanan terpusat (S3, GCS, PostgreSQL, HTTP) yang dipadukan dengan sistem penguncian terdistribusi (seperti DynamoDB atau sewa objek) untuk menjamin integritas status dan mencegah kerusakan akibat eksekusi plan/apply bersamaan di antara tim.
- **Directed Acyclic Graph (`DAG`)**: Grafik ketergantungan internal yang disintesis dari referensi atribut antar-sumber daya (`aws_subnet.main.vpc_id = aws_vpc.main.id`). Mesin menggunakan pengurutan topologis untuk menyediakan sumber daya independen secara paralel sambil memastikan penghancuran dengan urutan terbalik yang ketat.
- **Rahasia GitOps Terenkripsi (`SOPS` & `age`)**: Manajemen rahasia yang terintegrasi ke dalam repositori kode. `SOPS` mengenkripsi *nilai* sensitif di dalam file YAML, JSON, atau INI sambil menjaga kunci tingkat atas tetap tidak terenkripsi agar diff Git terbaca, memanfaatkan kunci modern `age` (`X25519`) tanpa kerumitan GPG.

---

## 3. Dasar-dasar

### 3.1 Rekonsiliasi Deklaratif & Tiga Dunia
- **Masalah**: Bagaimana mesin IaC mengetahui apakah akan membuat VM baru, memodifikasi tag VM yang sudah ada, atau menghancurkan dan membuatnya kembali?
- **Model Mental**: OpenTofu/Terraform adalah **mesin perbedaan tiga arah** yang menggabungkan tiga representasi infrastruktur yang berbeda:
  1. **Konfigurasi (file `.tf` HCL)**: Apa yang *diinginkan* teknisi (keadaan yang diinginkan di Git).
  2. **Status (`.tfstate` JSON)**: Apa yang *diingat* mesin terakhir kali dibuat (memetakan `local_file.app` → jalur/ID file).
  3. **Dunia Nyata (API Penyedia)**: Apa yang *sebenarnya ada* saat ini.
- **Mekanisme**: Selama `plan`, mesin melakukan **Refresh** (menanyakan Dunia Nyata melalui panggilan Penyedia `Read` dan membandingkannya dengan Status untuk mendeteksi penyimpangan), lalu melakukan **Diff** (membandingkan Konfigurasi dengan Status yang disegarkan) untuk menghasilkan rencana eksekusi:
  - `+ create` : Dalam Config, absen dari State/Dunia Nyata.
  - `~ update in-place`: Di Config & State, atribut yang dapat diubah diubah (misalnya `tags`).
  - `-/+ destroy and recreate`: Atribut yang tidak dapat diubah diubah (mis., `availability_zone` atau `ami`), yang memaksa penggantian.
  - `- destroy`: Hadir di State, dihapus dari Config.
- **Mode Kegagalan (KlikOps Di Luar Pita)**: Jika teknisi secara manual menghapus aturan grup keamanan di Konsol AWS, `Refresh` memperbarui status dalam memori untuk mencerminkan aturan yang hilang, dan `Diff` merencanakan `+ create` untuk memulihkan apa yang dinyatakan oleh HCL. Sebaliknya, jika seorang insinyur secara manual membuat VM *baru* yang tidak dikelola di konsol, `.tfstate` tidak memiliki catatannya—sehingga OpenTofu tidak akan mengelola atau menghancurkannya.

### 3.2 Model Manajemen Rahasia
- **Masalah**: Otomatisasi memerlukan rahasia (kata sandi DB, token API) pada waktu penerapan dan waktu proses, tetapi menyimpan rahasia teks biasa di Git atau `.tfstate` akan membocorkannya.
- **Model Mental**: Pisahkan **rahasia yang tersimpan di Git** (diselesaikan dengan enkripsi envelope sisi klien: SOPS + `age`) dari **kredensial waktu proses dinamis** (diselesaikan oleh server penerbit sewa terpusat: HashiCorp Vault / OpenBao).

| Alat | Arsitektur | Mekanisme Kunci | Paling Cocok |
| :--- | :--- | :--- | :--- |
| **SOP + `age`** | **Sisi klien/GitOps** (tanpa kewarganegaraan) | Mengenkripsi nilai daun di YAML/JSON/ENV menggunakan kunci data yang dibungkus dengan kunci `age` X25519/KMS | Rahasia aplikasi statis di Git, manifes Kubernetes, Ansible/IaC vars |
| **HashiCorp Vault / OpenBao** | **Server Terpusat** (API stateful) | **Rahasia dinamis** (kredi DB/AWS/SSH berumur pendek yang dihasilkan sesuai permintaan dengan TTL & pencabutan) | Aplikasi runtime produksi, federasi CI/CD OIDC, rotasi otomatis |

---

## 4. Arsitektur

### Eksekusi OpenTofu / Terraform & Arsitektur Plugin

```mermaid
flowchart TB
    subgraph Core["OpenTofu / Terraform Core (Go Binary)"]
        HCL["HCL2 Parser & Evaluator"]
        DAG["DAG Builder & Parallel Walker"]
        STATE["State Manager (Local / Remote Backend + Lock)"]
    end

    subgraph Plugins["Provider Plugins (Separate OS Processes via gRPC)"]
        P1["provider-aws / provider-libvirt"]
        P2["provider-cloudflare / provider-tls"]
    end

    subgraph Remote["External Systems"]
        BACKEND["Remote State Store (S3 / Postgres) + Lock"]
        API["Cloud / Hypervisor / DNS APIs"]
    end

    HCL --> DAG
    DAG <--> STATE
    STATE <-->|"Acquire/Release Lock & Read/Write JSON"| BACKEND
    DAG <-->|"HashiCorp go-plugin (gRPC over local socket)"| P1
    DAG <-->|"go-plugin (gRPC)"| P2
    P1 <-->|"HTTPS / TLS API Calls"| API
    P2 <-->|"HTTPS / TLS API Calls"| API
```


### Rencanakan/Terapkan Siklus Hidup
1. **`init`**: Mengunduh binari penyedia (diverifikasi terhadap hash `.terraform.lock.hcl` SHA256), menginisialisasi modul, dan mengonfigurasi backend status.
2. **`plan`**: Mengakuisisi kunci status → menyegarkan status dari API langsung → membangun DAG → menghitung tindakan sumber daya → menghasilkan rencana eksekusi deterministik (opsional disimpan dengan `-out=tfplan`) → melepaskan kunci.
3. **`apply`**: Mendapatkan kunci → mengeksekusi rencana tersimpan yang tepat (atau menghitung + meminta `yes`) dalam urutan DAG topologi hingga goroutine bersamaan `-parallelism=10` → menulis `.tfstate` yang diperbarui setelah setiap perubahan (dan jika terjadi kegagalan sebagian!) → melepaskan kunci.

---

## 5. Mekanisme Internal

### 5.1 Resolusi Traversal dan Ketergantungan Grafik
- **Ketergantungan Implisit**: Mereferensikan `aws_vpc.main.id` di dalam `aws_subnet.app` akan membuat tepi terarah `aws_vpc.main → aws_subnet.app`.
- **Ketergantungan Eksplisit**: `depends_on = [aws_iam_role_policy.attach]` memaksa pemesanan ketika tidak ada referensi atribut.
- **Argumen Meta Siklus Hidup**:
  - `create_before_destroy = true`: Menyediakan sumber daya pengganti *sebelum* menghapus yang lama (penting untuk LB/sertifikat tanpa waktu henti).
  - `prevent_destroy = true`: Menyebabkan `plan`/`apply` dibatalkan dengan kesalahan jika perubahan akan menghancurkan sumber daya stateful (misalnya, database RDS produksi).
  - `ignore_changes = [tags, desired_capacity]`: Mencegah IaC mengembalikan atribut yang dikelola secara eksternal (misalnya, penskala otomatis).

### 5.2 Penyedia Protokol & Skema gRPC
Inti **tidak** berisi logika API cloud. Saat runtime, Core memunculkan setiap biner penyedia sebagai proses anak dan berkomunikasi melalui `go-plugin` (gRPC melalui soket domain Unix atau loopback). Penyedia memaparkan `GetProviderSchema`, `ValidateResourceConfig`, `ReadResource`, `PlanResourceChange`, dan `ApplyResourceChange`.

### 5.3 SOP + Enkripsi Amplop `age`
1. SOPS menghasilkan AES-GCM 256-bit acak **Kunci Enkripsi Data (DEK)**.
2. Setiap nilai skalar di YAML/JSON dienkripsi dengan DEK menggunakan AES-256-GCM (diautentikasi dengan jalur kunci sebagai AAD sehingga nilai tidak dapat ditukar antar kunci).
3. DEK itu sendiri dienkripsi (dibungkus) oleh satu atau lebih kunci utama (kunci publik `age`, AWS KMS, GCP KMS, atau Vault Transit) dan disimpan dalam blok metadata `sops:` dari file yang sama.

---

## 6. Ketergantungan

| Ketergantungan | Komponen | Mengapa Diperlukan |
| :--- | :--- | :--- |
| **Menuju Biner (`tofu` / `terraform`)** | ELF statis dapat dieksekusi | Tidak ada ketergantungan runtime (tidak diperlukan Python/JVM untuk Core). |
| **Registrasi & Cermin Penyedia** | `registry.opentofu.org` / `registry.terraform.io` | `init` mengunduh biner penyedia dan memverifikasi checksum `.terraform.lock.hcl`. |
| **Keadaan Jarak Jauh & Toko Kunci** | S3 + DynamoDB / S3 kunci asli / PostgreSQL / Konsul | Mencegah korupsi `apply` secara bersamaan di lingkungan tim & CI/CD. |
| **Identitas & Rahasia** | Identitas Beban Kerja OIDC / Vault / kunci pribadi `age` | Mengautentikasi penyedia tanpa kunci admin statis yang tahan lama di laptop pengembang. |

---

## 7. Antarmuka Baris Perintah (Referensi 13 Dimensi + Pedagogi 10 Bagian)

### 7.1 `tofu` / `terraform`

#### Referensi Cepat 13 Dimensi
| Dimensi | Analisis |
| :--- | :--- |
| **1. Identitas biner** | `/usr/bin/tofu` (paket `tofu`, OpenTofu) atau `/usr/bin/terraform` (paket `terraform`, HashiCorp). |
| **2. Tujuan & masalah terpecahkan** | Mesin siklus hidup infrastruktur deklaratif: menginisialisasi penyedia, merencanakan perbedaan, menerapkan perubahan, dan mengelola status. |
| **3. Tata bahasa sintaks** | `tofu [global-options] <subcommand> [args]` (`init`, `validate`, `plan`, `apply`, `destroy`, `fmt`, `state`, `import`, `output`). |
| **4. Opsi & pengubah** | `-chdir=dir` (dijalankan dalam direktori), `plan -out=tfplan`, `plan -detailed-exitcode`, `apply -auto-approve`, `-var="k=v"`, `-var-file=prod.tfvars`, `-target=addr` (berlaku target darurat), `-lock-timeout=5m`. |
| **5. Masukan** | File `.tf` / `.tf.json` dalam direktori kerja, file `.tfvars`, `TF_VAR_<name>` env vars, penyedia env vars (`AWS_PROFILE`), `stdin` untuk `yes` interaktif. |
| **6. Keluaran** | Perbedaan ANSI yang dapat dibaca manusia (`+`/`~`/`-`) ke `stdout`; `show -json tfplan` atau `output -json` untuk JSON yang dapat dibaca mesin; diagnostik ke `stderr`. |
| **7. Efek samping** | `init` menulis `.terraform/` dan `.terraform.lock.hcl`; `apply`/`destroy` mengubah infrastruktur nyata dan memperbarui `.tfstate`. |
| **8. Izin** | Akses tulis lokal ke `.terraform/` dan `.tfstate` (jika lokal); izin cloud/API IAM cocok dengan sumber daya yang dikelola. |
| **9. Status keluar** | `0` sukses (atau perbedaan kosong); kesalahan `1`; **`2`** (hanya dengan `plan -detailed-exitcode`) berhasil dengan set perubahan yang tidak kosong (digunakan dalam deteksi penyimpangan CI!). |
| **10. Verifikasi** | `tofu fmt -check -recursive && tofu validate && tofu plan -detailed-exitcode` |
| **11. Diagnosis kesalahan** | `Error acquiring the state lock` (kunci basi dari pekerjaan CI yang mogok atau dijalankan secara bersamaan); `Cycle: ...` (ketergantungan melingkar antara dua sumber daya). |
| **12. Penemuan** | `tofu -help`, `tofu <subcommand> -help`, `man tofu` (jika dikemas). |
| **13. Catatan distribusi** | Tidak ada yang ada di repo dasar Debian/RHEL default; instal melalui repo resmi OpenTofu/HashiCorp `apt`/`dnf` atau tarball rilis terverifikasi. |

#### Pedagogi Perintah 10 Bagian: `tofu` / `terraform`
- **SEBUAH. Masalah & Motivasi**: Menjalankan `apply` secara membabi buta berisiko menghancurkan database produksi karena kesalahan ketik atau penyimpangan TOCTOU antara tinjauan PR dan penggabungan. Memisahkan `plan -out=tfplan` dari `apply tfplan` menjadikan mutasi infrastruktur bersifat deterministik dan dapat diaudit.
- **B. Identitas Perintah**: `/usr/bin/tofu` (OpenTofu, MPL-2.0) atau `/usr/bin/terraform` (HashiCorp, BSL 1.1)—biner Go statis.
- **C. Tata Bahasa Sintaks**: `tofu [-chdir=DIR] <subcommand> [options] [plan_file]`
- **D. Penjelasan Token demi Token**:
  ``` pesta
  tahu -chdir=envs/prod plan -var-file=prod.tfvars -lock-timeout=2m -detailed-exitcode -out=prod.tfplan
  ```
  - `-chdir=envs/prod` — Berpindah direktori kerja sebelum membaca file `.tf` dan `.terraform/` (bendera global: harus muncul *sebelum* `plan`).
  - `plan` — Subperintah yang menyegarkan status, membuat DAG, dan menghitung perbedaan tanpa mengubah sumber daya nyata.
  - `-var-file=prod.tfvars` — Memuat penggantian variabel khusus lingkungan.
  - `-lock-timeout=2m` — Menunggu hingga 2 menit untuk kunci status tugas CI lainnya dan bukan langsung gagal.
  - `-detailed-exitcode` — Mengembalikan `0` (tidak ada perubahan), `1` (kesalahan), atau `2` (perubahan tertunda)—penting untuk peringatan penyimpangan CI.
  - `-out=prod.tfplan` — Membuat serial rencana komputasi yang tepat ke dalam file biner sehingga `tofu apply prod.tfplan` mengeksekusi *hanya* apa yang telah ditinjau.
- **E. Analisis Keputusan Rekayasa**: Jangan pernah melewati `-auto-approve` tanpa `tfplan` yang disimpan di CI/CD; `tofu apply -auto-approve` menghitung ulang rencana pada waktu penerapan dan dapat menghancurkan sumber daya yang hilang setelah persetujuan PR.
- **F. Semantik Input/Output**: Membaca semua file `*.tf` di `envs/prod` (digabung secara leksikal), `.tfstate` dari backend, dan API penyedia; menulis perbedaan manusia ke `stdout` dan rencana biner ke `prod.tfplan`.
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi**:
  ``` pesta
  tahu -chdir=envs/prod init -backend=false && tahu -chdir=envs/prod validasi
  # Keluaran : Sukses! Konfigurasinya valid.
  ```
- **H. Variasi & Contoh Kontra**:
  - *Variasi*: `tofu plan -refresh-only` memeriksa penyimpangan out-of-band tanpa mengusulkan perubahan yang didorong oleh HCL.
  - *Contoh tandingan*: Menempatkan `-chdir=envs/prod` *setelah* `plan` (`tofu plan -chdir=envs/prod`) gagal dengan `Failed to parse command-line flags` karena opsi global harus mendahului subperintah.
- **SAYA. Verifikasi & Pemecahan Masalah**: Periksa paket tersimpan sebagai JSON dengan `tofu show -json prod.tfplan | jq '.resource_changes'`; aktifkan `TF_LOG=DEBUG` untuk pelacakan gRPC/HTTP penyedia mentah.
- **J. Penemuan & Transfer**: `tofu -help`, `tofu plan -help`. Bendera CLI dan kode keluar kompatibel 1:1 antara `tofu` dan `terraform`.

### Referensi Cepat Rantai Alat Rahasia (`sops`, `age`, `vault`)
- **`age-keygen -o ~/.config/sops/age/keys.txt`**: Menghasilkan pasangan kunci X25519 (kunci publik `AGE-SECRET-KEY-1...` + `age1...`).
- **`sops -e -i secrets.yaml`** / **`sops -d secrets.yaml`**: Mengenkripsi di tempat menggunakan aturan `.sops.yaml`, atau mendekripsi ke `stdout`.
- **`vault kv get -format=json secret/data/prod/db`**: Membaca rahasia KV v2; **`vault read database/creds/readonly`** mengeluarkan kredensial dinamis berumur pendek.

---

## 8. Bahasa Konfigurasi

### 8.1 HCL2 (Bahasa Konfigurasi HashiCorp) pada Tingkat Karakter dan Semantik

| Membangun | Mekanika Tingkat Karakter | Efek & Kesalahan Semantik |
| :--- | :--- | :--- |
| **`resource "type" "name" { ... }`** | Kata kunci `resource`, dua label string yang diberi tanda kutip ganda (`"aws_vpc"`, `"main"`), pembuka `{`, badan `key = expr` yang dipisahkan baris baru, penutup `}`. | Mendeklarasikan objek infrastruktur yang dikelola. Alamat grafik uniknya adalah `type.name` (mis., `aws_vpc.main`). Label tidak boleh berupa ekspresi dinamis. |
| **`{ ... }` (Blok vs. Peta)** | Blok (`resource ... { ... }`) memiliki **tidak ada `=`** sebelum `{`. Nilai peta/objek (`tags = { Env = "prod" }`) **memerlukan `=`** sebelum `{`. | Sintaks blok yang membingungkan dengan sintaks atribut peta adalah kesalahan HCL yang umum (`Blocks of type "tags" are not expected here` ketika `=` dihilangkan). |
| **`=` (Tugas)** | Memisahkan pengidentifikasi argumen dari ekspresi (`cidr_block = "10.0.0.0/16"`). | Tidak seperti bahasa imperatif, `=` di dalam HCL2 mendeklarasikan pengikatan atribut, bukan mutasi berurutan; urutan argumen atau file (`*.tf`) tidak menjadi masalah. |
| **`var.<name>` / `local.<name>`** | Pencarian atribut notasi titik ke dalam `variable "name" {}` atau `locals { name = ... }` yang dideklarasikan. | Nilai `var.` adalah input (ditetapkan melalui `.tfvars` atau `TF_VAR_*`); Nilai `local.` adalah konstanta komputasi internal. |
| **`for_each = toset([...])`** | Argumen meta mengambil `set(string)` atau `map(any)`, mengekspos `each.key` dan `each.value` di dalam `{ ... }`. | Indeks dinyatakan berdasarkan kunci peta/set (`aws_subnet.app["az1"]`) daripada indeks bilangan bulat (`count`), jadi menghapus `"az1"` hanya akan menghancurkan `"az1"` tanpa membuat ulang `"az2"`. |

- **Blok tingkat atas**: `terraform {}` (backend, `required_providers`), `provider "name" {}`, `resource "type" "local_name" {}`, `data "type" "local_name" {}`, `variable "name" {}`, `output "name" {}`, `locals {}`, `module "name" {}`.
- **Jenis**: Primitif (`string`, `number`, `bool`), Koleksi (`list(T)`, `map(T)`, `set(T)`), Struktural (`object({...})`, `tuple([...])`), dan `any`.

### 8.2 Aturan Pembuatan `.sops.yaml` (Karakter & Level Semantik)

```yaml
creation_rules:
  - path_regex: \.prod\.ya?ml$
    age: >-
      age1ql3z7hjy54pw3hyww5ayyfg7zqgvc7w3j2elw8zmrj2kg5sfn9aqmcac8p
  - path_regex: \.dev\.ya?ml$
    age: >-
      age1devpublickeyexample...
```

- **Tingkat karakter**: `path_regex:` menggunakan sintaksis regex Go/RE2 (`\.` lolos dari titik literal, `ya?ml$` cocok dengan `.yaml` atau `.yml`); `>-` adalah skalar blok terlipat YAML yang menghapus baris baru terakhir dari kunci publik `age1...`.
- **Semantik**: SOPS mengevaluasi `creation_rules` **dari atas ke bawah** dan berhenti di **aturan pencocokan pertama** (urutkan aturan yang paling spesifik terlebih dahulu!).

### 8.3 Validasi & Perilaku Kesalahan
- `tofu fmt -check` menerapkan indentasi dan spasi kanonik.
- `tofu validate` memeriksa sintaks HCL, batasan tipe, dan validitas skema penyedia *tanpa* mengakses status atau API jarak jauh.
- **Gagal-ditutup**: Kesalahan sintaksis, siklus, atau skema apa pun akan membatalkan `plan`/`apply` sebelum mutasi API terjadi.

---

## 9. Instalasi dan Implementasi

### Verifikasi Biner Manual (Rantai Pasokan Aman)

```bash
# Example: verifying an upstream OpenTofu release tarball manually
VER="1.8.0"
curl -fsSLO "https://github.com/opentofu/opentofu/releases/download/v${VER}/tofu_${VER}_linux_amd64.tar.gz"
curl -fsSLO "https://github.com/opentofu/opentofu/releases/download/v${VER}/tofu_${VER}_SHA256SUMS"
sha256sum --ignore-missing -c "tofu_${VER}_SHA256SUMS"
sudo tar -C /usr/local/bin -xzf "tofu_${VER}_linux_amd64.tar.gz" tofu
```


### Repositori Paket Distribusi
| Alat | Debian / Ubuntu (`apt`) | RHEL / Rocky / Alma (`dnf`) |
| :--- | :--- | :--- |
| **OpenTofu** | Repo resmi OpenTofu `deb` (`/etc/apt/sources.list.d/opentofu.list`) | Repo resmi OpenTofu `rpm` (`/etc/yum.repos.d/opentofu.repo`) |
| **Terraform** | Repo HashiCorp `apt.releases.hashicorp.com` | Repo HashiCorp `rpm.releases.hashicorp.com` |
| **`age`** | `sudo apt install -y age` (Ubuntu 22.04+ / Debian 12+) | `sudo dnf install -y epel-release && sudo dnf install -y age` |
| **`sops`** | Rilis GitHub `.deb` hulu | Rilis GitHub `.rpm` hulu |

---

## 10. Verifikasi dan Validasi

1. **Pemformatan & Validasi Statis**: `tofu fmt -check -recursive && tofu validate`
2. **Lintasan Kebijakan & Keamanan**:
   - `tflint` (menangkap bug khusus penyedia, jenis instans yang tidak valid, variabel yang tidak digunakan).
   - `trivy config .` atau `checkov -d .` (menandai bucket S3 publik, masuknya SSH `0.0.0.0/0`, volume EBS yang tidak terenkripsi).
3. **Deteksi Drift**: Jadwalkan `tofu plan -detailed-exitcode` di CI; exit `0` = zero drift, exit `2` = drift terdeteksi (tim waspada!).
4. **Inspeksi Negara**: `tofu state list` dan `tofu state show <addr>` memverifikasi sumber daya yang dilacak sesuai dengan realitas cloud.

---

## 11. Pemecahan masalah

### Metode Diagnostik Rekayasa Terstruktur 10 Langkah
1. **Periksa Direktori Kerja & Ruang Kerja**: Jalankan `pwd` dan `tofu workspace show` untuk memastikan Anda menargetkan lingkungan yang diinginkan.
2. **Validasi HCL & Lockfile**: Jalankan `tofu validate` dan periksa `.terraform.lock.hcl` untuk ketidakcocokan hash platform/penyedia.
3. **Periksa Kunci Status**: Jika `Error acquiring the state lock` terjadi, pastikan tidak ada pipeline CI yang menjalankan `apply` secara aktif sebelum memeriksa ID Kunci.
4. **Aktifkan Trace Logging**: Setel `TF_LOG=DEBUG` (atau `TRACE`) dan `TF_LOG_PATH=./tf-debug.log` untuk memeriksa panggilan gRPC mentah dan API HTTP.
5. **Isolate Provider Auth**: Uji cloud CLI (`aws sts get-caller-identity`) dengan variabel lingkungan yang sama persis.
6. **Periksa Siklus Ketergantungan**: Baca jalur kesalahan `Cycle:` dan putuskan referensi melingkar menggunakan `locals` atau sumber daya aturan grup keamanan terpisah.
7. **Membedakan In-Place vs. Replacement**: Periksa output `plan` untuk `# forces replacement` (`-/+`) sebelum mengetik `yes` pada resource stateful.
8. **Verifikasi Kunci `for_each`**: Pastikan kunci `for_each` diketahui pada waktu `plan` (bukan berasal dari ID runtime sumber daya yang belum dibuat).
9. **Periksa Drift vs. Perubahan Kode**: Jalankan `tofu plan -refresh-only` untuk memisahkan drift out-of-band dunia nyata dari pengeditan HCL.
10. **Pulihkan Status dengan Aman**: Jangan pernah mengedit `.tfstate` JSON secara langsung kecuali tidak dapat dihindari; gunakan blok `tofu state mv`, `tofu state rm`, `import {}`, atau `tofu force-unlock <LOCK_ID>` (hanya setelah mengonfirmasi tidak ada penulis aktif!).

### Mode Kegagalan Umum
| Gejala | Akar Penyebab | Perbaiki |
| :--- | :--- | :--- |
| `Error acquiring the state lock` | `apply` sebelumnya dimatikan (batas waktu `SIGKILL`/CI) meninggalkan entri kunci di DynamoDB/S3 | Konfirmasikan tidak ada pekerjaan yang berjalan, lalu `tofu force-unlock <LOCK_ID>` |
| `Provider produced inconsistent final plan` | Bug penyedia atau atribut yang dihitung berubah secara tidak terduga selama `apply` | Sematkan/tingkatkan versi penyedia; gunakan `ignore_changes` jika API upstream menormalkan nilai |
| Menghancurkan/membuat ulang semua item dalam daftar `count` | Menghapus elemen dari tengah `list` menggunakan `count`, menggeser semua indeks berikutnya | Refaktorkan `count` ke `for_each` dengan kunci map/set yang stabil |
| `Invalid for_each argument: value depends on resource attributes that cannot be determined until apply` | Menggunakan ID yang dihasilkan waktu proses sebagai kunci `for_each` | Gunakan kunci statis dari variabel/lokal sebagai kunci `for_each`, dan referensi ID runtime di dalam badan sumber daya |

---

## 12. Keamanan

- **File Status Berisi Rahasia Teks Biasa**: Status Terraform/OpenTofu menyimpan kata sandi database, kunci pribadi TLS, dan token di **teks biasa JSON** (meskipun ditandai `sensitive = true` di HCL—`sensitive` hanya menyunting keluaran CLI!).
  - **Mitigasi 1**: Menyimpan status di backend jarak jauh terenkripsi (S3 SSE-KMS, IAM terbatas) dengan pembuatan versi diaktifkan.
  - **Mitigasi 2**: Gunakan **Enkripsi Status Sisi Klien OpenTofu 1.7+** (blok `encryption {}` dengan PBKDF2/KMS/OpenBao) sehingga backend hanya menyimpan teks sandi.
  - **Mitigasi 3**: Jangan pernah meneruskan rahasia berumur panjang melalui HCL sama sekali; minta aplikasi mengambil rahasia dinamis dari Vault/KMS saat runtime.
- **Hilangkan Kunci Cloud Statis di CI/CD**: Gunakan **OIDC Workload Identity Federation** (Token GitHub Actions / GitLab CI OIDC ditukar dengan token AWS STS / GCP / Azure yang berumur pendek) alih-alih rahasia `AWS_ACCESS_KEY_ID` statis.
- **Keistimewaan Terkecil & Radius Ledakan**: Membagi status monolitik menjadi tumpukan radius ledakan yang lebih kecil (`01-network/`, `02-data/`, `03-app/`) sehingga kesalahan ketik pada modul aplikasi tidak dapat merusak VPC secara tidak sengaja.
- **Pagar Pembatas Otomasi PR**: Jangan pernah menjalankan `apply` pada Permintaan Tarik yang tidak tepercaya; jalankan `fmt`/`validate`/`plan` di PR, memerlukan tinjauan sejawat terhadap artefak rencana, dan jalankan `apply` hanya pada penggabungan cabang utama yang dilindungi.

---

## 13. Rekayasa Lanjutan

- **Pemfaktoran Ulang Tanpa Penghancuran (blok `moved` & `import` & `removed`)**:
  - `moved { from = aws_instance.old to = module.web.aws_instance.new }`: Mengganti nama atau memodulasi sumber daya di negara bagian tanpa merusak infrastruktur yang ada.
  - `import { to = aws_s3_bucket.logs id = "my-existing-bucket" }`: Membawa sumber daya yang dibuat secara manual ("ClickOps") di bawah manajemen IaC secara deklaratif.
  - `removed { from = aws_instance.legacy lifecycle { destroy = false } }`: Menghapus sumber daya dari status tanpa merusak objek sebenarnya.
- **Pola Integrasi CI/CD (Tindakan GitOps / Atlantis / Spacelift / GitHub)**:
  1. PR Dibuka → `tofu fmt -check` → `tofu validate` → `trivy config` → `tofu plan -out=tfplan` → posting rencana berbeda sebagai komentar PR.
  2. PR Disetujui & Digabung → `tofu apply tfplan` (menggunakan biner rencana peninjauan yang tepat, mencegah penyimpangan TOCTOU antara peninjauan dan penerapan).
- **Penyetelan Paralelisme DAG**: `-parallelism=10` default menyeimbangkan kecepatan vs. batas laju API cloud (`429 TooManyRequests`). Tingkatkan secara hati-hati untuk kumpulan DNS/IAM independen yang besar; penurunan untuk penyedia SaaS dengan tarif terbatas.

---

## 14. Laboratorium Praktek

### Lab G3.1: Status IaC Lokal, `for_each`, SOPS+`age`, dan Injeksi Kesalahan yang Disengaja

1. **Tujuan Pembelajaran**: Membangun tumpukan IaC lokal yang dapat direproduksi (menggunakan penyedia `local` / `tls` atau `docker` + `sops`/`age`), mengamati pelacakan status, menguji pemfaktoran ulang `moved`, dan mendiagnosis kesalahan status/penguncian/ketergantungan yang disengaja.
2. **Pengetahuan yang Diperlukan**: HCL2, JSON, enkripsi dasar `age`/`sops`.
3. **Lingkungan yang Diperlukan**: Host Linux dengan `tofu` (atau `terraform`), `age`, `sops`, `jq`.
4. **Topologi Sistem**: Direktori lokal `/tmp/g3-lab/` yang mengelola file lokal, pasangan kunci TLS, dan rahasia SOPS terenkripsi.
5. **Rencana Penamaan**: `/tmp/g3-lab/main.tf`, `/tmp/g3-lab/secrets.enc.yaml`, `/tmp/g3-lab/keys.txt`.
6. **Kondisi Awal**:
   ``` pesta
   mkdir -p /tmp/g3-lab && cd /tmp/g3-lab
   umur-keygen -o kunci.txt
   ```
7. **Tugas**:
   - Buat `.sops.yaml` yang mereferensikan kunci publik dari `keys.txt`, dan enkripsi `secrets.yaml` dengan `sops -e secrets.yaml > secrets.enc.yaml`.
   - Tulis `main.tf` menggunakan `for_each = toset(["alpha", "beta"])` untuk menghasilkan konfigurasi `local_file` dan sumber daya `tls_private_key`, jalankan `tofu init`, `tofu validate`, `tofu plan -out=tfplan`, dan `tofu apply tfplan`.
   - Verifikasi `.tfstate` JSON berisi kunci pribadi `tls_private_key` dalam teks biasa (menunjukkan peringatan keamanan Bagian 12!).
8. **Perilaku yang Diharapkan**: `tofu apply` menciptakan sumber daya dengan rapi; `tofu plan -detailed-exitcode` kedua keluar dari `0` (tidak ada perubahan).
9. **Perintah Verifikasi**:
   ``` pesta
   validasi tahu
   rencana tahu -kode keluar-detail
   daftar negara tahu
   jq '.sumber daya[] | pilih(.type=="tls_private_key") | .instances[0].attributes.private_key_pem' terraform.tfstate | kepala -n 3
   ```
10. **Skenario Kegagalan (Injeksi Kesalahan yang Disengaja)**:
    - **Kesalahan A (Drift)**: Hapus secara manual satu `local_file` yang dihasilkan pada disk (`rm alpha.conf`), lalu jalankan `tofu plan -detailed-exitcode` dan amati kode keluar `2` dan remediasi drift `+ create`.
    - **Kesalahan B (Kunci Status)**: Buat file kunci tiruan atau jalankan dua proses `tofu apply` secara bersamaan dan amati kesalahan kunci.
    - **Kesalahan C (Siklus)**: Buat dua sumber daya `local_file` yang bidang `content`-nya saling merujuk (`local_file.a` mereferensikan `local_file.b.id` dan sebaliknya) dan mengamati `Error: Cycle`.
11. **Panduan Mengatasi Masalah Sistematis**: Terapkan alur kerja Bagian 11 (`tofu plan -refresh-only` untuk Kesalahan A, pemeriksaan jalur siklus untuk Kesalahan C).
12. **Pembersihan dan Pemulihan**: `tofu destroy -auto-approve && rm -rf /tmp/g3-lab`.
13. **Eksperimen Lebih Lanjut**: Tambahkan blok `moved {}` untuk mengganti nama `local_file.app["alpha"]` menjadi `local_file.service["alpha"]` dan verifikasi `tofu plan` menunjukkan `moved` dengan `0 to add, 0 to destroy`.

---

## 15. Penilaian

| Tingkat | Soal/Tugas Kompetensi | Standar yang Diharapkan |
| :--- | :--- | :--- |
| **Tingkat 1 (Dasar)** | Jelaskan perbedaan antara IaC deklaratif (`tofu`) dan skrip imperatif (`bash`), dan mengapa `.tfstate` diperlukan. | Menjelaskan perbedaan keadaan yang diinginkan vs. perintah langkah demi langkah, dan bagaimana `.tfstate` memetakan alamat HCL ke ID dunia nyata dan melacak penghapusan. |
| **Tingkat 2 (Praktisi)** | Jelaskan mengapa `for_each` lebih disukai daripada `count` untuk daftar sumber daya seperti subnet atau VM. | Menjelaskan bahwa `count` mengindeks berdasarkan posisi bilangan bulat, jadi menghapus elemen akan menggeser indeks dan menghancurkan/membuat ulang sumber daya berikutnya. |
| **Tingkat 3 (Menengah)** | Bagaimana SOPS + `age` menyelesaikan penyerahan rahasia ke Git, dan mengapa `sensitive = true` di HCL *tidak* cukup untuk rahasia IaC? | Menjelaskan enkripsi amplop tingkat nilai SOPS (mempertahankan kunci YAML yang dapat dibaca) dan bahwa `.tfstate` masih menyimpan nilai `sensitive` dalam teks biasa JSON. |
| **Tingkat 4 (Lanjutan)** | Rancang pipeline CI/CD yang aman untuk OpenTofu/Terraform di `dev` dan `prod` tanpa kunci cloud statis. | Menggunakan identitas beban kerja OIDC, status jarak jauh dengan penguncian, status terpisah per lingkungan, `plan` pada PR dengan tinjauan artefak, dan `apply` saat penggabungan. |
| **Level 5 (Pakar)** | Anda perlu membagi status monolitik 400 sumber daya menjadi tumpukan `network/` dan `app/` tanpa waktu henti. Jelaskan prosedur yang tepat. | Menggunakan blok `moved` / `tofu state mv -state-out` (atau `removed` + `import`), memverifikasi `plan` menunjukkan `0 to add, 0 to change, 0 to destroy` di kedua tumpukan sebelum digabungkan. |

---

## 16. Referensi

1. **Dokumentasi OpenTofu** — https://opentofu.org/docs/
2. **Bahasa Terraform (HCL2) & Dokumentasi CLI** — https://developer.hashicorp.com/terraform/docs
3. **Enkripsi Status OpenTofu** — https://opentofu.org/docs/bahasa/state/encryption/
4. **Dokumentasi Gudang HashiCorp** — https://developer.hashicorp.com/vault/docs
5. **Dokumentasi SOP Mozilla / CNCF** — https://getsops.io/docs/
6. **Spesifikasi & Manual Enkripsi File `age`** — https://age-encryption.org/v1
7. **Pemindaian TFLint & Trivy IaC** — https://github.com/terraform-linters/tflint dan https://trivy.dev/
