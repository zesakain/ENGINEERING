---
i18n:
  source: subjects/engineering-operations/m1-git-cicd-and-engineering-ops.md
  source_hash: 610b0a62ec9a
  status: translated
---

# M1: Internal Git, Otomasi Pipeline CI/CD, dan Rekayasa Operasi Sistem

**Domain:** M — Operasi Rekayasa, Kontrol Versi & Pipeline CI/CD  
**Status:** Complete  
**Prasyarat:** Arsitektur Linux dan shell (`b1`), otomasi bash (`g1`), manajemen konfigurasi Ansible (`g2`).

---

## 1. The Engineering Challenge: Auditable Infrastructure and Automated Delivery

Dalam rekayasa infrastruktur profesional, administrator sistem tidak masuk secara manual ke server produksi melalui SSH untuk mengedit file konfigurasi atau menjalankan perintah deployment ad-hoc. Mutasi manual menciptakan "snowflake servers", drift konfigurasi, dan pemadaman bencana tanpa jejak audit sama sekali.

Operasi modern menerapkan **GitOps dan Integrasi Berkelanjutan / Pengiriman Berkelanjutan (CI/CD)**:
- Setiap baris konfigurasi—aturan firewall, file zona DNS, reverse proxy NGINX, dan playbook Ansible—disimpan di dalam **repositori kontrol versi Git**.
- Sebuah **pipeline CI/CD** otomatis memvalidasi sintaksis, menjalankan pengujian unit, memindai kebocoran kredensial, dan men-deploy perubahan ke server produksi secara deterministik.

Namun, ketika kontrol versi dan alur kerja pengiriman otomatis gagal:
- Pengembang mengomit kunci privat SSH plaintext atau token API ke repositori bersama, membahayakan batas perimeter enterprise.
- Deployment kritis terhenti selama insiden tingkat keparahan tinggi karena seorang insinyur tidak memahami directed acyclic graph (DAG) internal Git, sehingga perubahan terdampar dalam status **Detached HEAD** atau konflik penggabungan (merge conflict) yang belum terselesaikan.
- Pipeline deployment CI/CD gagal secara diam-diam karena tahap pengujian berhasil pada artefak yang buruk, atau izin lingkungan runner salah.

Seorang insinyur senior harus menguasai Git dari luar ke dalam: memahami penyimpanan beralamat konten (blob, tree, commit), menegakkan hook keamanan sisi klien, menulis manifes otomatisasi pipeline CI/CD deterministik, dan menyelesaikan perbedaan cabang di bawah tekanan.

Misi operasional kita dalam pelajaran ini:
- Memasang rangkaian kontrol versi Git dan utilitas linting pipeline pada server `10.0.1.10`.
- Membedah basis data objek beralamat konten milik Git (`.git/objects`) menggunakan perintah tingkat rendah (plumbing) (`hash-object`, `cat-file`).
- Menulis manifes pipeline CI/CD produksi (`.gitlab-ci.yml`) yang mengotomatisasi tahap linting sintaksis, pemindaian keamanan, dan deployment baris demi baris.
- Mengimplementasikan hook keamanan pre-commit sisi klien otomatis untuk mencegah kebocoran kunci privat dan kredensial.
- Menyuntikkan, mendiagnosis, dan memulihkan kegagalan operasional dunia nyata: komit rahasia yang diblokir, konflik penggabungan 3 arah (3-way merge conflict), dan pemulihan status detached HEAD menggunakan `git reflog`.
- Menulis skrip verifikasi pipeline otomatis yang memvalidasi kebersihan repositori dan sintaksis pipeline.

---

## 2. Step 1: Install Git, Linters, and Pipeline Utilities

Masuk ke server `10.0.1.10` dan pasang alat kontrol versi beserta validator pipeline:

```bash
sudo apt-get update && sudo apt-get install -y git git-lfs shellcheck yamllint curl jq
```

### Understand the packages installed

- `git`: Sistem kontrol versi terdistribusi inti.
- `git-lfs`: Ekstensi Git Large File Storage untuk mengelola aset biner tanpa membuat basis data objek Git membengkak.
- `shellcheck`: Linter analisis statis untuk skrip shell yang digunakan dalam tahap pengujian CI untuk menangkap bug sintaksis dan kerentanan injeksi.
- `yamllint`: Validator format dan sintaksis YAML yang ketat untuk memeriksa playbook Ansible dan manifes pipeline CI.
- `curl` & `jq`: Alat baris perintah untuk meminta API pipeline dan mengurai payload webhook.

Konfigurasikan pengaturan identitas global yang diperlukan untuk komit Git:

```bash
git config --global user.name "Nusantara DevOps"
git config --global user.email "devops@nusantara.id"
git config --global init.defaultBranch "main"
```

---

## 3. Step 2: Explore Git Content-Addressable Storage Internals

Buat ruang kerja repositori eksperimental yang bersih:

```bash
mkdir -p ~/git-lab/infra-repo && cd ~/git-lab/infra-repo
git init
```

Git bukan sekadar kumpulan perintah porselen tingkat tinggi (`commit`, `push`); Git adalah **penyimpanan objek beralamat konten (content-addressable object store)** yang terletak di dalam `.git/objects/`. Setiap objek diindeks oleh hash SHA-1 dari tipe, ukuran, dan kontennya.

### The Four Core Git Object Types
1. **Blob (Binary Large Object):** Menyimpan konten file mentah (hanya data; nama file, stempel waktu, dan struktur direktori TIDAK disimpan di dalam blob).
2. **Tree:** Mewakili direktori. Memetakan mode izin file, SHA blob, dan SHA tree turunan ke nama file yang dapat dibaca manusia.
3. **Commit:** Berisi pointer ke objek Tree tingkat atas, SHA commit induk, metadata pembuat/pengomit, dan pesan komit.
4. **Annotated Tag:** Referensi permanen yang menunjuk ke SHA commit tertentu beserta pesan dan tanda tangan GPG.

### Create and Inspect Objects Using Low-Level Plumbing Commands

Buat contoh file konfigurasi dan hash langsung ke penyimpanan objek Git:

```bash
echo "nameserver 10.0.1.10" > resolv.conf
BLOB_SHA=$(git hash-object -w resolv.conf)
echo "Blob SHA: $BLOB_SHA"
```

Periksa tipe objek dan konten langsung dari basis data objek:

```bash
git cat-file -t "$BLOB_SHA"
git cat-file -p "$BLOB_SHA"
```

Output:
```
blob
nameserver 10.0.1.10
```

Tambahkan file ke indeks (area staging) dan tulis objek Tree:

```bash
git add resolv.conf
TREE_SHA=$(git write-tree)
echo "Tree SHA: $TREE_SHA"
git cat-file -p "$TREE_SHA"
```

Output:
```
100644 blob 3e8b4...    resolv.conf
```
Perhatikan bagaimana objek Tree mengikat mode izin file (`100644`), tipe objek (`blob`), hash SHA, dan nama file (`resolv.conf`) secara bersamaan.

Komit objek tree:

```bash
COMMIT_SHA=$(echo "Initial infrastructure DNS configuration" | git commit-tree "$TREE_SHA")
echo "Commit SHA: $COMMIT_SHA"
git cat-file -p "$COMMIT_SHA"
```

Output:
```
tree e2b7c...
author Nusantara DevOps <devops@nusantara.id> 1700000000 +0000
committer Nusantara DevOps <devops@nusantara.id> 1700000000 +0000

Initial infrastructure DNS configuration
```

Perbarui `refs/heads/main` untuk menunjuk ke commit baru:

```bash
git update-ref refs/heads/main "$COMMIT_SHA"
git log -1 --stat
```

---

## 4. Step 3: Author the Production CI/CD Pipeline Manifest (.gitlab-ci.yml)

Dalam repositori infrastruktur otomatis, setiap push Git memicu pipeline untuk melakukan linting, pengujian, dan deployment perubahan infrastruktur.

Buka manifes pipeline:

`~/git-lab/infra-repo/.gitlab-ci.yml`

Masukkan konfigurasi pipeline CI/CD produksi ini secara tepat ke dalam file:

```yaml
# .gitlab-ci.yml - Production Infrastructure CI/CD Pipeline
stages:
  - lint
  - test
  - deploy

variables:
  ANSIBLE_FORCE_COLOR: "1"
  DEPLOY_ENV: "production"

# Stage 1: Static Analysis and Syntax Linting
lint:shell:
  stage: lint
  image: debian:12-slim
  before_script:
    - apt-get update && apt-get install -y shellcheck
  script:
    - echo "[CI] Linting all bash automation scripts..."
    - find . -name "*.sh" -exec shellcheck -x {} +

lint:yaml:
  stage: lint
  image: debian:12-slim
  before_script:
    - apt-get update && apt-get install -y yamllint
  script:
    - echo "[CI] Validating YAML syntax..."
    - yamllint -d "{extends: relaxed, rules: {line-length: {max: 120}}}" .

# Stage 2: Automated Configuration Testing
test:dns:
  stage: test
  image: debian:12-slim
  before_script:
    - apt-get update && apt-get install -y bind9-utils
  script:
    - echo "[CI] Validating DNS zone files..."
    - if [ -f "zones/db.nusantara.id" ]; then named-checkzone nusantara.id zones/db.nusantara.id; fi

# Stage 3: Controlled Production Deployment
deploy:production:
  stage: deploy
  image: debian:12-slim
  environment:
    name: production
    url: https://internal.nusantara.id
  rules:
    - if: '$CI_COMMIT_BRANCH == "main"'
      when: manual
  script:
    - echo "[DEPLOY] Executing automated idempotent deployment for commit $CI_COMMIT_SHA..."
    - echo "[DEPLOY] Production sync completed successfully."
```

### Understand what you just configured line by line

- `stages: [lint, test, deploy]`: Menentukan urutan eksekusi sekuensial. Jika ada pekerjaan di `lint` yang gagal, eksekusi pipeline segera dibatalkan; `test` dan `deploy` tidak akan pernah dieksekusi.
- `variables`: Variabel lingkungan global yang disuntikkan ke dalam semua kontainer runner.
- `image: debian:12-slim`: Citra dasar kontainer ringan yang digunakan oleh runner CI untuk mengeksekusi perintah pekerjaan.
- `before_script`: Perintah persiapan yang dieksekusi di dalam lingkungan kontainer sebelum menjalankan payload pengujian utama.
- `find . -name "*.sh" -exec shellcheck -x {} +`: Memindai seluruh repositori dan menjalankan analisis kode statis pada semua skrip shell.
- `yamllint -d ...`: Mengevaluasi setiap file YAML terhadap aturan pemformatan dengan panjang baris maksimum 120 karakter.
- `rules: - if: '$CI_COMMIT_BRANCH == "main"'`: Kondisi gerbang. Pekerjaan deployment berjalan secara eksklusif ketika kode digabungkan ke cabang kanonikal `main`.
- `when: manual`: Deployment produksi memerlukan persetujuan manual eksplisit oleh insinyur utama yang berwenang di antarmuka web, mencegah push yang tidak diinginkan memodifikasi sistem produksi langsung secara otomatis.

Validasi sintaksis file pipeline menggunakan `yamllint`:

```bash
yamllint -d "{extends: relaxed, rules: {line-length: {max: 120}}}" .gitlab-ci.yml && echo "YAML syntax is valid."
```

---

## 5. Step 4: Author a Client-Side Pre-Commit Security Hook (.git/hooks/pre-commit)

Untuk mencegah pengembang mengomit rahasia sensitif secara tidak sengaja (kunci privat SSH, kata sandi API, kunci sertifikat TLS) ke Git, konfigurasikan hook pre-commit sisi klien.

Buka:

`~/git-lab/infra-repo/.git/hooks/pre-commit`

Masukkan skrip hook bash ini secara tepat ke dalam file:

```bash
#!/usr/bin/env bash
# .git/hooks/pre-commit - Secret Leak Prevention Hook
set -euo pipefail

echo "[HOOK] Running pre-commit security and credential scan..."

# Check 1: Block Private Keys
if git diff --cached | grep -iE 'BEGIN (RSA|OPENSSH|DSA|EC) PRIVATE KEY'; then
    echo "=========================================================="
    echo "[SECURITY REJECTION] Detected private cryptographic key!"
    echo "Commit rejected. Remove secrets before committing."
    echo "=========================================================="
    exit 1
fi

# Check 2: Block High-Entropy API Passwords or Tokens
if git diff --cached | grep -iE '(api_key|secret_key|aws_access_key_id|db_password)[[:space:]]*[:=][[:space:]]*["\x27][^"\x27]{8,}'; then
    echo "=========================================================="
    echo "[SECURITY REJECTION] Detected hardcoded plaintext secret!"
    echo "Commit rejected. Use environment variables or vault storage."
    echo "=========================================================="
    exit 1
fi

echo "[HOOK] Security scan clean. Proceeding with commit."
exit 0
```

Jadikan hook dapat dieksekusi:

```bash
chmod +x ~/git-lab/infra-repo/.git/hooks/pre-commit
```

---

## 6. Step 5: Break It, Diagnose It, Fix It (Failure Engineering)

---

### Failure Scenario 1: Private Key Commit Blocked by Pre-Commit Hook

**The Injected Fault:**  
Seorang insinyur menghasilkan kunci SSH untuk otomatisasi server di dalam folder repositori dan men-stage-nya secara tidak sengaja:

```bash
cd ~/git-lab/infra-repo
echo "-----BEGIN OPENSSH PRIVATE KEY-----" > id_ed25519
echo "b3BlbnNzaC1rZXktdjEAAAA..." >> id_ed25519
echo "-----END OPENSSH PRIVATE KEY-----" >> id_ed25519
git add id_ed25519
```

Coba lakukan komit:

```bash
git commit -m "Add server automation deployment key" || true
```

**The Observable Symptom:**  
Git langsung memblokir komit dan menampilkan pesan kesalahan dari hook keamanan:
```
[HOOK] Running pre-commit security and credential scan...
==========================================================
[SECURITY REJECTION] Detected private cryptographic key!
Commit rejected. Remove secrets before committing.
==========================================================
```
Exit code adalah `1`; komit tidak pernah tercatat di riwayat Git.

**The Diagnostic Procedure:**  
1. Periksa perubahan yang di-stage dengan `git diff --cached`:
   ```bash
   git diff --cached --name-only
   ```
2. Pastikan file sensitif `id_ed25519` berada dalam staging index.

**The Fix:**  
Unstage kunci privat, hapus dari repositori, dan tambahkan ke `.gitignore`:

```bash
git reset HEAD id_ed25519
rm -f id_ed25519
echo "id_*" >> .gitignore
git add .gitignore
git commit -m "chore: add SSH key patterns to gitignore"
```
Komit berhasil dengan bersih.

---

### Failure Scenario 2: 3-Way Merge Conflict Resolution

**The Injected Fault:**  
Dua pengembang mengedit baris yang sama persis di `resolv.conf` pada cabang yang berbeda:

```bash
# Developer A on feature branch
git checkout -b feature-dns
echo "nameserver 10.0.1.53" > resolv.conf
git commit -am "feat: update DNS to primary cache server"

# Developer B on main branch
git checkout main
echo "nameserver 10.0.1.254" > resolv.conf
git commit -am "fix: point DNS to core gateway"

# Attempt to merge feature-dns into main
git merge feature-dns || true
```

**The Observable Symptom:**  
```
Auto-merging resolv.conf
CONFLICT (content): Merge conflict in resolv.conf
Automatic merge failed; fix conflicts and then commit the result.
```

**The Diagnostic Procedure:**  
1. Jalankan `git status` untuk melihat jalur yang belum digabungkan:
   ```bash
   git status
   ```
   Output: `both modified: resolv.conf`
2. Periksa penanda konflik yang disisipkan oleh Git ke dalam file:
   ```bash
   cat resolv.conf
   ```
   Output:
   ```
   <<<<<<< HEAD
   nameserver 10.0.1.254
   =======
   nameserver 10.0.1.53
   >>>>>>> feature-dns
   ```
   - Semua di antara `<<<<<<< HEAD` dan `=======` adalah cabang saat ini (`main`).
   - Semua di antara `=======` dan `>>>>>>> feature-dns` adalah cabang yang masuk.

**The Fix:**  
Edit `resolv.conf` secara manual untuk menyatukan konfigurasi, hapus penanda konflik, stage, dan komit:

```bash
cat << 'EOF' > resolv.conf
# Primary internal gateway and secondary fallback
nameserver 10.0.1.254
nameserver 10.0.1.53
EOF

git add resolv.conf
git commit -m "merge: resolve DNS configuration conflict between main and feature-dns"
```
Verifikasi kebersihan grafik riwayat:

```bash
git log --graph --oneline -3
```

---

### Failure Scenario 3: Detached HEAD State Recovery via `git reflog`

**The Injected Fault:**  
Seorang operator melakukan checkout langsung ke SHA commit lama alih-alih nama cabang untuk memeriksa kode:

```bash
OLD_SHA=$(git rev-parse HEAD~1)
git checkout "$OLD_SHA"
echo "debug_mode = true" >> debug.cfg
git add debug.cfg
git commit -m "Add temporary emergency debug config"
```

Operator sekarang menjalankan `git checkout main`. Komit yang baru dibuat tidak lagi terlihat di `git log`!

**The Observable Symptom:**  
```
Warning: you are leaving 1 commit behind, not connected to any of your branches...
```
Komit perbaikan darurat tampak "hilang."

**The Diagnostic Procedure:**  
1. Gunakan `git reflog` (log referensi) yang mencatat setiap perubahan tunggal pada `HEAD` terlepas dari cabang:
   ```bash
   git reflog -n 5
   ```
2. Temukan SHA komit yatim (orphaned commit) yang sesuai dengan `"Add temporary emergency debug config"`.

**The Fix:**  
Ambil kembali komit ke cabang bernama atau cherry-pick ke `main`:

```bash
ORPHAN_SHA=$(git reflog | grep "emergency debug" | head -n1 | awk '{print $1}')
git checkout -b emergency-debug-fix "$ORPHAN_SHA"
git log -1 --stat
```
Komit dan perubahannya berhasil dipulihkan sepenuhnya tanpa kehilangan data.

---

## 7. Step 6: Practical Mastery Challenge & Acceptance Criteria

Tulis skrip validasi kepatuhan repositori dan CI/CD otomatis `/usr/local/bin/validate-git-pipeline.sh`.

1. **Requirements:**
   - Memverifikasi bahwa direktori target `$1` adalah repositori Git yang valid yang berisi folder `.git`.
   - Memverifikasi bahwa hook `.git/hooks/pre-commit` ada dan dapat dieksekusi.
   - Memverifikasi bahwa `.gitlab-ci.yml` ada dan lolos validasi `yamllint`.
   - Memverifikasi bahwa semua skrip `.sh` di dalam repositori lolos `shellcheck` dengan nol peringatan.
   - Mengembalikan exit code `0` saat sukses; mengembalikan non-zero saat gagal.

### Script Implementation

```bash
sudo nano /usr/local/bin/validate-git-pipeline.sh
```

Masukkan skrip ini ke dalam file:

```bash
#!/usr/bin/env bash
set -euo pipefail

if [ $# -lt 1 ]; then
    echo "Usage: $0 <repository_path>" >&2
    exit 2
fi

REPO_DIR="$1"
cd "$REPO_DIR"

echo "[$(date)] Starting Git & CI/CD repository validation for '$REPO_DIR'..."

# 1. Verify Git Repository
if [ ! -d ".git" ]; then
    echo "[FAIL] '$REPO_DIR' is not a valid Git repository!"
    exit 1
fi
echo "[PASS] Valid Git repository confirmed."

# 2. Verify Pre-Commit Security Hook
if [ ! -x ".git/hooks/pre-commit" ]; then
    echo "[FAIL] Pre-commit hook is missing or not executable!"
    exit 1
fi
echo "[PASS] Executable pre-commit security hook verified."

# 3. Verify CI/CD Pipeline YAML Syntax
if [ ! -f ".gitlab-ci.yml" ]; then
    echo "[FAIL] Pipeline manifest .gitlab-ci.yml not found!"
    exit 1
fi

if ! yamllint -d "{extends: relaxed, rules: {line-length: {max: 120}}}" .gitlab-ci.yml; then
    echo "[FAIL] .gitlab-ci.yml failed yamllint validation!"
    exit 1
fi
echo "[PASS] Pipeline YAML syntax validated cleanly."

# 4. Lint Shell Scripts
SH_FILES=$(find . -name "*.sh" | head -n 10 || true)
if [ -n "$SH_FILES" ]; then
    echo "[INFO] Running shellcheck on repository scripts..."
    find . -name "*.sh" -exec shellcheck -x {} +
    echo "[PASS] ShellCheck static analysis passed."
else
    echo "[INFO] No standalone shell scripts found to lint."
fi

echo "[ALL CHECKS PASSED] Repository '$REPO_DIR' complies with DevOps engineering standards."
exit 0
```

Jadikan skrip executable:

```bash
sudo chmod 755 /usr/local/bin/validate-git-pipeline.sh
```

Eksekusi dan uji skrip validasi:

```bash
sudo /usr/local/bin/validate-git-pipeline.sh ~/git-lab/infra-repo && echo "Audit Exit Code: $?"
```

Output yang diharapkan:
```
[PASS] Valid Git repository confirmed.
[PASS] Executable pre-commit security hook verified.
[PASS] Pipeline YAML syntax validated cleanly.
[ALL CHECKS PASSED] Repository '/home/lux/git-lab/infra-repo' complies with DevOps engineering standards.
Audit Exit Code: 0
```

Penyimpanan internal beralamat konten Git, hook keamanan pre-commit, otomatisasi pipeline CI/CD YAML, dan rekayasa kegagalan resolusi merge conflict telah diverifikasi.
