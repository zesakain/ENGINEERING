---
i18n:
  source: subjects/automation/g3-iac-terraform-and-secrets.md
  source_hash: f0a19e1c6f0b
  status: translated
---

# G3: Infrastructure as Code (Terraform/OpenTofu) dan Manajemen Secrets

**Domain:** G — Otomasi Infrastruktur & Manajemen Konfigurasi  
**Status:** Complete  
**Prasyarat:** Otomasi shell (`g1`), manajemen konfigurasi (`g2`), prinsip virtualisasi (`h1`).

---

## 1. Tantangan Rekayasa: Provisi Immutable dan Keamanan Siklus Hidup Rahasia (Secrets)

Meskipun alat manajemen konfigurasi seperti Ansible sangat unggul dalam mengonfigurasi sistem operasi dan paket pada mesin virtual yang sudah ada, mereka tidak dirancang untuk mengelola siklus hidup perangkat keras virtual itu sendiri. Melakukan provisi VM hypervisor, storage pool, network bridge, dan grup keamanan cloud menggunakan skrip imperatif menyebabkan terjadinya state drift (pergeseran status), sumber daya cloud yang terbengkalai (orphaned resources), dan hilangnya pelacakan dependensi.

**Infrastructure as Code (IaC)** memecahkan masalah ini menggunakan declarative graph engine (seperti OpenTofu / Terraform). Alih-alih mengklik di GUI web atau menjalankan perintah API ad-hoc, para engineer mendefinisikan infrastruktur yang diinginkan dalam HashiCorp Configuration Language (HCL). Terraform membangun Directed Acyclic Graph (DAG) dari semua dependensi, menghitung rencana eksekusi (`terraform plan`), dan menyinkronkan infrastruktur dunia nyata dengan file status kriptografis (`terraform.tfstate`).

Hal yang sangat krusial, IaC modern harus **menangani rahasia (secrets) secara aman**. Menuliskan kata sandi secara hardcode, private key TLS, atau token API langsung ke dalam file `.tf` atau melakukan commit ke Git akan menciptakan kerentanan keamanan yang fatal. Secrets harus dipisahkan menggunakan injeksi variabel lingkungan, state backend terenkripsi, atau pengelola rahasia khusus (misalnya HashiCorp Vault atau Mozilla SOPS).

Misi operasional kita dalam modul ini:
- Menginstal dan mengonfigurasi OpenTofu / Terraform pada server Debian 12 di `10.0.1.10`.
- Membangun arsitektur IaC modular: Providers, Variables, Resources, dan Outputs.
- Memodelkan infrastruktur virtual Proxmox/Libvirt Nusantara secara deklaratif dalam HCL.
- Mengamankan variabel sensitif menggunakan variabel lingkungan dan definisi rahasia yang terpisah.
- Memeriksa dan mengelola siklus hidup status Terraform: Planning, Applying, State Locking, dan Destroying.
- Menyuntikkan kegagalan pada deployment IaC seperti bug sintaks, kunci state yang hilang, dan kegagalan koneksi provider, mendiagnosisnya, dan memperbaikinya.

---

## 2. Langkah 1: Menginstal OpenTofu / Terraform dan Alat Diagnostik

Masuk ke server `10.0.1.10` dan instal OpenTofu (fork open-source dari Terraform):

```bash
sudo apt-get update && sudo apt-get install -y curl gnupg lsb-release
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://get.opentofu.org/opentofu.gpg | sudo tee /etc/apt/keyrings/opentofu.gpg > /dev/null
sudo chmod a+r /etc/apt/keyrings/opentofu.gpg
echo "deb [signed-by=/etc/apt/keyrings/opentofu.gpg] https://packages.opentofu.org/opentofu/tofu/any/ any main" | sudo tee /etc/apt/sources.list.d/opentofu.list
sudo apt-get update && sudo apt-get install -y tofu jq
```

### Memahami paket dan perintah

- `tofu`: Biner CLI berlisensi MPL open-source untuk Infrastructure as Code (sepenuhnya dapat dipertukarkan dengan `terraform`).
- `jq`: Parser JSON command-line yang digunakan untuk memeriksa dan mengkueri file status (`terraform.tfstate`).
- Verifikasi versi yang terinstal:
  ```bash
  tofu version
  ```

---

## 3. Langkah 2: Menata Struktur Direktori Proyek IaC (/srv/iac/nusantara-infra)

Buat struktur direktori IaC yang rapi dan terstandarisasi:

```bash
sudo mkdir -p /srv/iac/nusantara-infra && cd /srv/iac/nusantara-infra
```

Dalam IaC produksi, konfigurasi dipecah menjadi file-file terpisah dengan tanggung jawab tunggal (single-responsibility):

| File | Tujuan |
| :--- | :--- |
| `versions.tf` | Mendeklarasikan versi inti OpenTofu/Terraform dan plugin provider yang diperlukan |
| `variables.tf` | Mendeklarasikan tipe variabel input, deskripsi, dan nilai default |
| `main.tf` | Mendeklarasikan sumber daya utama (jaringan, instance komputasi, volume penyimpanan) |
| `outputs.tf` | Mendefinisikan nilai terstruktur yang diekspor setelah provisi berhasil |
| `terraform.tfvars` | Penetapan parameter konkret spesifik lingkungan (JANGAN PERNAH menyimpan rahasia di sini) |

---

## 4. Langkah 3: Menulis Batasan Provider dan Versi (versions.tf)

Buat file `versions.tf`:

```bash
sudo nano versions.tf
```

Masukkan konfigurasi berikut ke dalam file:

```hcl
# versions.tf - Provider and backend declarations
terraform {
  required_version = ">= 1.6.0"

  required_providers {
    local = {
      source  = "hashicorp/local"
      version = "~> 2.4.0"
    }
    null = {
      source  = "hashicorp/null"
      version = "~> 3.2.0"
    }
  }
}
```

### Memahami konfigurasi yang baru saja dibuat baris demi baris

- `terraform { ... }`: Blok konfigurasi inti yang mengatur parameter engine.
- `required_version = ">= 1.6.0"`: Menegaskan bahwa siapa pun yang menjalankan proyek ini harus menggunakan OpenTofu/Terraform versi 1.6.0 atau lebih tinggi, mencegah ketidakcocokan sintaks antar anggota tim.
- `required_providers { ... }`: Mendefinisikan plugin registry yang tepat yang dibutuhkan.
  - `source = "hashicorp/local"`: Pengidentifikasi provider di public registry.
  - `version = "~> 2.4.0"`: Batasan versi pesimistik. Mengizinkan pembaruan patch (misalnya `2.4.1`, `2.4.2`), tetapi secara ketat mengunci dari perubahan major/minor yang merusak (misalnya `2.5.0` atau `3.0.0`).

---

## 5. Langkah 4: Menulis Variables, Resources, dan Outputs (variables.tf, main.tf, outputs.tf)

Buat file `variables.tf`:

```bash
sudo nano variables.tf
```

Masukkan konfigurasi ini ke dalam file:

```hcl
# variables.tf - Input parameter schema

variable "environment" {
  type        = string
  description = "Deployment environment name (e.g., production, staging)"
  default     = "production"

  validation {
    condition     = contains(["production", "staging", "development"], var.environment)
    error_message = "Environment must be one of: production, staging, development."
  }
}

variable "domain_name" {
  type        = string
  description = "Canonical internal base domain name"
  default     = "nusantara.id"
}

variable "vm_instances" {
  type = map(object({
    ip_address = string
    memory_mb  = number
    vcpu       = number
    subnet     = string
  }))
  description = "Specification map for enterprise infrastructure nodes"
  default = {
    "web-lb" = { ip_address = "10.0.2.10", memory_mb = 2048, vcpu = 2, subnet = "dmz" },
    "web-01" = { ip_address = "10.0.2.11", memory_mb = 2048, vcpu = 2, subnet = "dmz" },
    "web-02" = { ip_address = "10.0.2.12", memory_mb = 2048, vcpu = 2, subnet = "dmz" },
    "int-mail" = { ip_address = "10.0.1.10", memory_mb = 4096, vcpu = 4, subnet = "internal" }
  }
}

variable "database_password" {
  type        = string
  description = "Root database administrative password"
  sensitive   = true
}
```

- `type`: Menegakkan tipe data yang ketat (`string`, `number`, `bool`, `list`, `map`, `object`).
- `validation { ... }`: Logika asersi kustom yang dievaluasi sebelum rencana apa pun dimulai.
- `sensitive = true`: Menyamarkan nilai variabel dalam output terminal, mencegah rahasia bocor ke log build CI/CD.

Sekarang buat file `main.tf`:

```bash
sudo nano main.tf
```

Masukkan konfigurasi ini ke dalam file:

```hcl
# main.tf - Declarative resource instantiation

# Generate local inventory configuration dynamically from VM map
resource "local_file" "ansible_dynamic_inventory" {
  filename        = "${path.module}/generated_inventory.yaml"
  file_permission = "0640"
  content = yamlencode({
    all = {
      vars = {
        environment = var.environment
        domain      = var.domain_name
      }
      children = {
        dmz_nodes = {
          hosts = {
            for name, config in var.vm_instances :
            name => { ansible_host = config.ip_address }
            if config.subnet == "dmz"
          }
        }
        internal_nodes = {
          hosts = {
            for name, config in var.vm_instances :
            name => { ansible_host = config.ip_address }
            if config.subnet == "internal"
          }
        }
      }
    }
  })
}

# Emulate secure provisioning orchestration hook
resource "null_resource" "provision_marker" {
  depends_on = [local_file.ansible_dynamic_inventory]

  triggers = {
    inventory_hash = local_file.ansible_dynamic_inventory.content_sha256
  }

  provisioner "local-exec" {
    command = "echo '[IaC] Infrastructure state reconciled at $(date)' >> ${path.module}/provision.log"
  }
}
```

Sekarang buat file `outputs.tf`:

```bash
sudo nano outputs.tf
```

Masukkan konfigurasi ini ke dalam file:

```hcl
# outputs.tf - Exported values

output "inventory_file_path" {
  description = "Absolute path to generated dynamic inventory"
  value       = local_file.ansible_dynamic_inventory.filename
}

output "dmz_host_count" {
  description = "Number of active nodes in DMZ tier"
  value       = length([for k, v in var.vm_instances : k if v.subnet == "dmz"])
}
```

---

## 6. Langkah 5: Manajemen Rahasia yang Aman dan Eksekusi Siklus Hidup Status

Jangan pernah menyimpan kata sandi teks biasa dalam file `.tf` atau `.tfvars`. Berikan variabel sensitif melalui variabel lingkungan yang diawali dengan `TF_VAR_`:

```bash
export TF_VAR_database_password="SuperSecretProductionPassword_2026!"
```

Inisialisasi direktori kerja untuk mengunduh dan memverifikasi provider yang diperlukan:

```bash
tofu init
```

### Memahami perintah inisialisasi

- `tofu init`: Membaca `versions.tf`, berkonsultasi dengan registry provider, mengunduh plugin ke `.terraform/providers/`, dan menghitung hash kriptografis SHA-256 yang ditulis ke lockfile `.terraform.lock.hcl`. Lockfile ini memastikan setiap engineer menjalankan plugin biner yang identik byte-demi-byte.

Format dan validasi sintaks HCL:

```bash
tofu fmt -check && tofu validate
```

- `tofu fmt -check`: Memeriksa apakah file mematuhi indentasi HCL kanonikal.
- `tofu validate`: Memverifikasi validitas atribut internal, referensi, dan konsistensi tipe data tanpa perlu menghubungi API eksternal.

Hasilkan rencana eksekusi (execution plan):

```bash
tofu plan -out=tfplan
```

### Memahami output plan

- `tofu plan`: Membaca status dunia nyata (atau ketiadaan status), membandingkannya dengan kode di `main.tf`, dan menghitung rangkaian tindakan yang tepat (`+ create`, `~ update in-place`, `- destroy`).
- `-out=tfplan`: Menyimpan rencana terhitung ke file biner yang disegel secara kriptografis. Ini menjamin bahwa `tofu apply` **hanya** mengeksekusi apa yang telah diperiksa dan disetujui selama peninjauan.

Terapkan rencana eksekusi:

```bash
tofu apply tfplan
```

Output yang diharapkan:
```
Apply complete! Resources: 2 added, 0 changed, 0 destroyed.

Outputs:

dmz_host_count = 3
inventory_file_path = "./generated_inventory.yaml"
```

Periksa file inventaris yang dihasilkan:

```bash
cat generated_inventory.yaml
```

---

## 7. Langkah 6: Break It, Diagnose It, Fix It (Rekayasa Kegagalan)

---

### Skenario Kegagalan 1: Perebutan Kunci Status (State Lock Contention) Mencegah Modifikasi Konkuren

**Kesalahan yang Disuntikkan:**  
Seorang engineer memulai sesi interaktif `tofu apply`, dan secara bersamaan sebuah pipeline CI/CD memicu perintah `tofu plan` lain terhadap state backend yang sama.

**Gejala yang Teramati:**  
Proses kedua langsung terhenti:

```
Error: Error acquiring the state lock
Lock Info:
  ID:        e840a1b2-1111-2222-3333-444455556666
  Path:      terraform.tfstate
  Who:       deployer@control-node
  Created:   2026-11-30 10:15:00 UTC
```

**Prosedur Diagnostik:**  
1. Pahami mengapa state locking ada: Terraform/OpenTofu menggunakan penguncian terdistribusi (melalui lock filesystem, DynamoDB, atau Consul) untuk mencegah dua eksekusi paralel merusak sumber kebenaran tunggal di `terraform.tfstate`.
2. Periksa apakah proses penguncian masih berjalan:
   ```bash
   ps aux | grep tofu
   ```

**Solusi:**  
Jika proses sebelumnya mengalami crash fatal tanpa sempat melepaskan kuncinya, lepaskan kunci secara manual menggunakan ID kunci:

```bash
tofu force-unlock e840a1b2-1111-2222-3333-444455556666
```

---

### Skenario Kegagalan 2: Kebocoran Rahasia yang Tidak Tertangani dalam Output Plan

**Kesalahan yang Disuntikkan:**  
Seorang engineer menghapus atribut `sensitive = true` dari `variable "database_password"` di `variables.tf` dan mengeluarkan nilainya di `outputs.tf`:

```hcl
output "db_pass" {
  value = var.database_password
}
```

**Gejala yang Teramati:**  
Menjalankan `tofu plan` atau `tofu apply` mencetak kata sandi teks biasa langsung ke terminal dan log CI/CD, mengekspos kredensial kepada siapa saja yang memiliki akses baca log.

**Solusi:**  
1. Pulihkan atribut `sensitive = true` pada definisi variabel.
2. Tandai output sebagai sensitif juga:
   ```hcl
   output "db_pass" {
     value     = var.database_password
     sensitive = true
   }
   ```
   Sekarang OpenTofu akan mengeluarkan output: `db_pass = (sensitive value)`.

---

## 8. Langkah 7: Tantangan Penguasaan Praktis & Kriteria Penerimaan

Tambahkan sumber daya cluster backend dengan ketersediaan tinggi ke dalam konfigurasi IaC:

1. **Persyaratan:**
   - Definisikan resource lokal yang menghasilkan file `/srv/iac/nusantara-infra/cluster_status.json`.
   - Konten JSON harus mengekspor:
     - `cluster_domain`: Nama domain dasar.
     - `total_vcpus`: Menghitung jumlah total vCPU secara dinamis di semua node dalam `var.vm_instances`.
     - `total_ram_gb`: Menghitung total RAM dalam GiB secara dinamis (`sum(memory_mb) / 1024`).
   - Jalankan `tofu plan -out=tfplan2` dan `tofu apply tfplan2`.
   - Verifikasi bahwa `cluster_status.json` berisi JSON yang valid menggunakan `jq . cluster_status.json`.

### Implementasi

Tambahkan ke bagian akhir `main.tf`:

```hcl
resource "local_file" "cluster_status" {
  filename        = "${path.module}/cluster_status.json"
  file_permission = "0644"
  content = jsonencode({
    cluster_domain = var.domain_name
    total_vcpus    = sum([for k, v in var.vm_instances : v.vcpu])
    total_ram_gb   = sum([for k, v in var.vm_instances : v.memory_mb]) / 1024
  })
}
```

Terapkan perubahan:

```bash
tofu plan -out=tfplan2 && tofu apply tfplan2
jq . cluster_status.json
```

Output yang diharapkan:
```json
{
  "cluster_domain": "nusantara.id",
  "total_ram_gb": 10,
  "total_vcpus": 10
}
```
Definisi infrastruktur telah divalidasi sepenuhnya, bersifat idempoten, dan deklaratif.
