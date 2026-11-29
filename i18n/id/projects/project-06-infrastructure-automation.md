---
i18n:
  source: projects/project-06-infrastructure-automation.md
  source_hash: b905e0b889e3
  status: translated
---

# Proyek 06: Otomatisasi Infrastruktur

**Tahap**: Tahap 5 — Otomatisasi, Virtualisasi & Basis Data  
**Prasyarat**: `G1`, `G2`, `G3`, `H1`, Proyek 01–05  
**Tingkat Kompetensi Target**: Tingkat 3–4 (Manajemen Konfigurasi Idempoten, IaC, & GitOps)

---

## 1. Persyaratan

### 1.1 Persyaratan Fungsional
- **FR-1 (Peralatan Bash Defensif)**:
  - Tulis skrip preflight & penyediaan POSIX/Bash (`scripts/preflight-check.sh`) menggunakan `set -euo pipefail`, penangan pembersihan `trap`, tanda CLI `getopts`, dan pelaporan keluar teks/JSON terstruktur untuk memvalidasi keterjangkauan SSH, ketersediaan Python, dan garis dasar disk/RAM sebelum otomatisasi berjalan.
- **FR-2 (Infrastruktur sebagai Kode — OpenTofu / Terraform)**:
  - Menyediakan topologi lab multi-node di KVM/libvirt (menggunakan penyedia `dmacvicar/libvirt`) atau hypervisor VM lokal: `gw-edge-01`, `ns1`, `ldap`, `lb-01`, `web-01`, `web-02`.
  - Gunakan file `.tf` modular (`main.tf`, `variables.tf`, `outputs.tf`), status lokal jarak jauh atau terkunci, dan buat secara otomatis file inventaris yang Mungkin (`inventory/hosts.yml`) dari keluaran Terraform.
- **FR-3 (Peran yang Mungkin Idempoten)**:
  - Memfaktorkan ulang konfigurasi manual dari Proyek 01–05 menjadi peran yang memungkinkan, OS-agnostik (keluarga Debian + RHEL) yang dapat digunakan kembali:
    - `roles/base_hardening` (pengguna, `sudoers`, `sshd`, `chrony`, `journald`)
    - `roles/dns_bind9` (templat untuk `named.conf` + file zona dengan `validate: 'named-checkconf %s'`)
    - `roles/web_nginx` (Nginx + PHP-FPM + aturan firewall)
    - `roles/lb_haproxy` (HAProxy + penerapan PEM gabungan dengan `validate: 'haproxy -c -f %s'`)
  - Terapkan **idempotensi ketat**: pengoperasian `ansible-playbook site.yml` kedua berturut-turut harus melaporkan `changed=0` dan `failed=0`.
- **FR-4 (Manajemen Rahasia — Ansible Vault / HashiCorp Vault)**:
  - Tidak ada rahasia teks biasa, kunci pribadi, atau kata sandi admin LDAP di Git. Simpan variabel sensitif di `group_vars/all/vault.yml` yang dienkripsi dengan `ansible-vault` (atau diambil secara dinamis dari HashiCorp Vault).
- **FR-5 (Pipa GitOps CI)**:
  - Menerapkan alur kerja Git CI (`.gitlab-ci.yml` atau `.github/workflows/infra-ci.yml`) yang berjalan pada setiap permintaan tarik/push:
    1. `shellcheck` pada semua skrip `.sh`
    2. `tofu fmt -check` dan `tofu validate`
    3. `yamllint` dan `ansible-lint`
    4. `ansible-playbook --syntax-check` (dan `--check --diff` terhadap inventaris pementasan jika tersedia).

### 1.2 Persyaratan Non-Fungsional
- **NFR-1 (Idempotency)**: Menjalankan `ansible-playbook` dua kali berturut-turut harus menghasilkan `changed=0` pada semua tugas.
- **NFR-2 (Keamanan)**: Penangan (`restart nginx`, `reload named`) hanya boleh terpicu ketika validasi konfigurasi (`validate:`) berhasil.

---

## 2. Kendala

- **Tidak Ada Penyalahgunaan `shell` / `command`**: Menggunakan Ansible `shell:` atau `command:` dengan modul asli idempoten (`ansible.builtin.template`, `ansible.builtin.lineinfile`, `ansible.builtin.package`, `ansible.builtin.service`) akan dikenakan sanksi kecuali dibungkus dengan `creates:`/`changed_when: false`.
- **Tidak Ada Rahasia yang Tidak Terenkripsi**: Kunci pribadi atau kata sandi teks biasa apa pun yang dilakukan akan langsung gagal memenuhi kriteria keamanan.

---

## 3. Arsitektur

```mermaid
flowchart TB
    DEV["Engineer Workstation"] -->|git push| GIT["Git Repository<br/>(Code + Vaulted Secrets)"]
    GIT -->|Triggers| CI["CI Pipeline<br/>shellcheck + tofu validate + ansible-lint"]
    CI -->|Pass| DEPLOY["Control Node"]

    DEPLOY -->|1. tofu apply| KVM["KVM / libvirt Hypervisor<br/>Provisions VMs + Generates hosts.yml"]
    DEPLOY -->|2. ansible-playbook site.yml| VMs["Managed Fleet<br/>(ns1, ldap, lb-01, web-01, web-02)"]
```


---

## 4. Analisis Ketergantungan

| Komponen | Ketergantungan Hulu | Tanggungan Hilir | Dampak Kegagalan |
| :--- | :--- | :--- | :--- |
| **OpenTofu (`tofu apply`)** | `libvirtd`, base cloud-init images | `inventory/hosts.yml`, IP VM | Ansible has no target hosts to configure |
| **Ansible Vault Password** | Secure operator keyring / CI masked variable | `ansible-playbook` decryption of `vault.yml` | Playbook dibatalkan sebelum eksekusi tugas |
| **Penanganan Peran & `validate:`** | Valid Jinja2 templates (`*.j2`) | Layanan isi ulang (`named`, `haproxy`, `nginx`) | Konfigurasi yang rusak tidak pernah menimpa konfigurasi daemon aktif (mencegah pemadaman seluruh armada) |

---

## 5. Pedoman Pelaksanaan

### 5.1 Defensive Bash Script (`scripts/preflight-check.sh`)

```bash
#!/usr/bin/env bash
set -euo pipefail

cleanup() { rm -f "${TMP_FILE:-}"; }
trap cleanup EXIT

INVENTORY=""
while getopts "i:h" opt; do
  case "$opt" in
    i) INVENTORY="$OPTARG" ;;
    h) echo "Usage: $0 -i <inventory>"; exit 0 ;;
    *) exit 2 ;;
  esac
done

[[ -n "$INVENTORY" && -f "$INVENTORY" ]] || { echo "Missing inventory" >&2; exit 2; }
ansible -i "$INVENTORY" all -m ping
```

Serat dengan `shellcheck scripts/preflight-check.sh`.

### 5.2 Topologi OpenTofu (`tofu`) & Output Inventaris
Di `outputs.tf`, render `inventory/hosts.yml` menggunakan `local_file` dan `templatefile()`:

```hcl
resource "local_file" "ansible_inventory" {
  content = templatefile("${path.module}/templates/hosts.yml.tftpl", {
    web_nodes = libvirt_domain.web[*].network_interface[0].addresses[0]
    lb_node   = libvirt_domain.lb.network_interface[0].addresses[0]
  })
  filename        = "${path.module}/../ansible/inventory/hosts.yml"
  file_permission = "0644"
}
```


### 5.3 Pola Peran Idempoten yang Mungkin (`roles/lb_haproxy/tasks/main.yml`)

```yaml
- name: Deploy haproxy.cfg with syntax validation
  ansible.builtin.template:
    src: haproxy.cfg.j2
    dest: /etc/haproxy/haproxy.cfg
    owner: root
    group: root
    mode: "0644"
    validate: "haproxy -c -f %s"
  notify: Reload haproxy
```

Tangani perbedaan keluarga OS dengan rapi menggunakan `ansible_facts['os_family']` (`Debian` vs `RedHat`) dan `vars/{{ ansible_facts['os_family'] }}.yml` yang disertakan melalui `include_vars`.

### 5.4 Secrets with `ansible-vault`

```bash
ansible-vault create group_vars/all/vault.yml
# Store: vault_ldap_bind_pw, vault_haproxy_tls_key, etc.
ansible-playbook -i inventory/hosts.yml site.yml --ask-vault-pass
```


---

## 6. Desain Keamanan

- **Kebersihan Rahasia**: `.gitignore` tidak termasuk `*.tfstate`, `*.key`, `.vault_pass`, dan `*.pem`. Semua rahasia ada di `vault.yml` (terenkripsi AES-256).
- **Peluncuran Aman**: `serial: 1` pada playbook `web_tier` memastikan `web-01` selesai diperbarui dan melewati `/healthz` sebelum `web-02` disentuh.
- **Pra-komitmen / Gerbang CI**: `shellcheck`, `ansible-lint`, dan `tofu validate` memblokir kode yang salah formatnya sebelum mencapai produksi.

---

## 7. Rencana Verifikasi

| ID Tes | Sasaran | Perintah / Metode | Kriteria Lulus yang Diharapkan |
| :--- | :--- | :--- | :--- |
| **V-01** | Bash Lint | `shellcheck scripts/*.sh` | Keluar 0, tidak ada peringatan |
| **V-02** | Validasi IaC | `tofu fmt -check && tofu validate` | `Success! The configuration is valid.` |
| **V-03** | Serat yang Mungkin | `ansible-lint site.yml roles/` | Keluar 0, tidak ada pelanggaran aturan |
| **V-04** | Idempotensi | Jalankan `ansible-playbook site.yml` dua kali; periksa rekap putaran ke-2 | `changed=0 unreachable=0 failed=0` |
| **V-05** | Pembaruan Bergulir | Jalankan `ansible-playbook site.yml --limit web_tier` saat melakukan polling `https://www.example.com` | Tidak ada respons HTTP 5xx selama peluncuran |

---

## 8. Pengujian Kegagalan

### Kesalahan 1: Variabel Templat Jinja2 Tidak Valid
- **Injeksi**: Menimbulkan kesalahan sintaksis di `haproxy.cfg.j2` (misalnya, arahan `bind_bad *:443` tidak valid).
- **Diagnostik**: `ansible.builtin.template` `validate:` menjalankan `haproxy -c -f /tmp/...`, gagal *sebelum* menimpa `/etc/haproxy/haproxy.cfg`, dan dibatalkan dengan aman—HAProxy aktif tetap berjalan tidak terpengaruh.

### Kesalahan 2: Tugas `shell:` Non-Idempoten
- **Injeksi**: Tambahkan tugas `shell: echo "127.0.0.1 test" >> /etc/hosts`.
- **Diagnostik**: Playbook kedua yang dijalankan melaporkan `changed=1` dan menggandakan baris di `/etc/hosts` -> ganti dengan `ansible.builtin.lineinfile`.

### Kesalahan 3: Pergeseran Status Antara Terraform dan Libvirt
- **Injeksi**: Hapus VM secara manual melalui `virsh destroy && virsh undefine`.
- **Diagnostik**: `tofu plan` mendeteksi sumber daya yang hilang (`+ create`) -> `tofu apply` membuat ulang VM secara deterministik.

---

## 9. Persyaratan Dokumentasi

1. **Struktur Repositori & README**: Hapus diagram pohon `terraform/`, `ansible/`, `scripts/`, dan `.gitlab-ci.yml` / `.github/workflows/`.
2. **Bukti Idempotensi**: Output `PLAY RECAP` penuh dari Jalankan 1 (`changed=N`) dan Jalankan 2 (`changed=0`).
3. **Bukti Pengoperasian Pipeline CI**: Melewati output `shellcheck`, `tofu validate`, dan `ansible-lint`.

---

## 10. Kriteria Evaluasi

| Kriteria | Berat | Tingkat Penilaian | Lulus Standar |
| :--- | :--- | :--- | :--- |
| Penyediaan VM OpenTofu & Pembuatan Inventaris | 25% | Tingkat 3–4 | `tofu apply` yang dapat direproduksi membuat VM fungsional + `hosts.yml` |
| Idempoten, Peran Multi-OS yang Mungkin & `validate:` | 35% | Tingkat 3–4 | Proses kedua mencapai `changed=0`; mendukung Debian & RHEL |
| Rahasia Vault & Pesta Pertahanan | 20% | Tingkat 3 | Tidak ada rahasia teks biasa di Git; `shellcheck` bersih |
| GitOps CI & Verifikasi Pembaruan Bergulir | 20% | Tingkat 3–4 | Melewati lint/validasi CI; peluncuran `serial: 1` tanpa waktu henti |
