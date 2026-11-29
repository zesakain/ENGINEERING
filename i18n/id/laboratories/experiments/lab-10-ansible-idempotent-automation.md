---
i18n:
  source: laboratories/experiments/lab-10-ansible-idempotent-automation.md
  source_hash: ebea854be52d
  status: translated
---

# Lab 10: Otomatisasi Infrastruktur Idempoten dengan Ansible (Inventaris, Peran, Jinja2, Vault, dan Penangan)

## 1. Tujuan

Bangun repositori otomatisasi Ansible yang modular dan idempoten untuk menyediakan dan mengonfigurasi tingkat web multi-node (`web01`, `web02`, `lb01` dari Lab 09). Menerapkan inventaris terstruktur (`group_vars`/`host_vars`), peran yang dapat digunakan kembali, templat konfigurasi Jinja2, rahasia terenkripsi melalui **Ansible Vault**, dan **penanganan** yang digerakkan oleh peristiwa. Verifikasi idempotensi sebenarnya (`changed=0, failed=0` saat dijalankan kedua kali) dan masukkan/diagnosis tugas `shell`/`command` non-idempoten dan notifikasi handler yang rusak.

---

## 2. Pengetahuan yang Dibutuhkan

- **SSH & Eskalasi Hak Istimewa**: Autentikasi berbasis kunci SSH, `sudoers` (`NOPASSWD` atau `--ask-become-pass`), `ansible_become`.
- **YAML & Jinja2**: Struktur data (dikt, daftar), loop Jinja2 (`{% for %}`), kondisional (`{% if %}`), dan filter.
- **Prinsip Manajemen Konfigurasi**: Konvergensi kondisi yang diinginkan, idempotensi (`changed=0` pada kondisi stabil), mode pemeriksaan (`--check --diff`).

---

## 3. Prasyarat

- Node kontrol (`ctrl01.sea.lab` atau `app01.sea.lab`) dengan Python 3.10+ dan `ansible-core` diinstal.
- Node terkelola (`web01.sea.lab`, `web02.sea.lab`, `lb01.sea.lab`) dapat dijangkau melalui autentikasi kunci SSH sebagai pengguna `ansible` dengan hak istimewa `sudo`.

---

## 4. Lingkungan

| Komponen | Spesifikasi |
| :--- | :--- |
| **Node Kontrol** | Debian 12 / Ubuntu 24.04 dengan `ansible-core` 2.15+ |
| **Node Terkelola** | `web01.sea.lab`, `web02.sea.lab`, `lb01.sea.lab` (Debian 12 / Ubuntu 24.04) |
| **Piton** | Python 3 pada node kontrol dan terkelola |

> [!CATATAN]
> **Perbedaan Distribusi**: Manajer paket abstrak yang memungkinkan melalui `ansible.builtin.package` dan manajer layanan melalui `ansible.builtin.service`, namun nama layanan/paket masih berbeda (`httpd` + `firewalld` di RHEL/Rocky vs `nginx` + `ufw`/`nftables` aktif Debian/Ubuntu). Gunakan persyaratan `ansible_os_family` atau file `vars/` khusus OS dalam peran.

---

## 5. Topologi Jaringan

```mermaid
flowchart LR
    CTRL["ctrl01.sea.lab<br/>10.20.20.10<br/>Ansible Control Node"]
    W1["web01.sea.lab<br/>10.20.10.41"]
    W2["web02.sea.lab<br/>10.20.10.42"]
    LB["lb01.sea.lab<br/>10.20.10.40"]

    CTRL -->|"SSH :22 (Push / Python Modules)"| W1
    CTRL -->|"SSH :22 (Push / Python Modules)"| W2
    CTRL -->|"SSH :22 (Push / Python Modules)"| LB
```

```text
+-------------------+
|  ctrl01.sea.lab   |
|  10.20.20.10      |
|  Ansible + Vault  |
+----+----+----+----+
     |    |    |  SSH (TCP/22)
     v    v    v
  web01 web02 lb01
```


---

## 6. Paket Pengalamatan & Penamaan IP

| Nama Host (FQDN) | Alamat IPv4 | Grup Inventaris |
| :--- | :--- | :--- |
| `ctrl01.sea.lab` | `10.20.20.10/24` | Node Kontrol (lokal) |
| `lb01.sea.lab` | `10.20.10.40/24` | `loadbalancers` |
| `web01.sea.lab` | `10.20.10.41/24` | `webservers` |
| `web02.sea.lab` | `10.20.10.42/24` | `webservers` |

---

## 7. Status Sistem Awal

- Node kontrol telah menginstal `ansible` (`pipx install ansible-core` atau `apt install ansible`).
- Kunci SSH `~/.ssh/id_ed25519` diotorisasi di `/home/ansible/.ssh/authorized_keys` pada semua node yang dikelola.
- `/home/lux/ansible-lab/` (atau `~/ansible-lab/`) belum ada.

---

## 8. Tugas Implementasi

### Tugas 1: Inisialisasi Tata Letak Proyek, `ansible.cfg`, dan Inventaris

Buat struktur direktori di `ctrl01.sea.lab`:

```bash
mkdir -p ~/ansible-lab/{inventories/prod/{group_vars,host_vars},roles/nginx_backend/{tasks,templates,handlers,defaults},roles/haproxy_lb/{tasks,templates,handlers,defaults}}
cd ~/ansible-lab
```


1. Buat `ansible.cfg`:
   ``` ini
   [default]
   inventaris = inventaris/prod/hosts.yml
   remote_user = mungkin
   host_key_checking = Salah
   retry_files_enabled = Salah
   stdout_callback = yaml

[eskalasi_hak istimewa]
   menjadi = Benar
   menjadi_metode = sudo
   ```
2. Buat `inventories/prod/hosts.yml`:
   ``` yaml
   semua:
     anak-anak:
       server web:
         tuan rumah:
           web01.sea.lab:
             kemungkinan_host: 10.20.10.41
             berat_backend: 100
           web02.sea.lab:
             kemungkinan_host: 10.20.10.42
             berat_backend: 100
       penyeimbang beban:
         tuan rumah:
           lb01.sea.lab:
             kemungkinan_host: 10.20.10.40
   ```
3. Buat `inventories/prod/group_vars/all.yml`:
   ``` yaml
   app_domain: app.sea.lab
   lb_ip: 10.20.10.40
   ```

### Tugas 2: Mengenkripsi Rahasia dengan Ansible Vault

1. Buat file variabel terenkripsi untuk nilai sensitif (misalnya kata sandi statistik atau kunci pribadi TLS):
   ``` pesta
   brankas yang memungkinkan membuat inventaris/prod/group_vars/loadbalancers_vault.yml
   ```
   Tambahkan:
   ``` yaml
   vault_haproxy_stats_user: admin
   vault_haproxy_stats_pass: "StrongLabPass2026!"
   ```
   *(Catatan: Masukkan ke dalam `inventories/prod/group_vars/loadbalancers/vault.yml` sehingga Ansible memuat semua file secara otomatis di direktori `loadbalancers/`.)*
   ``` pesta
   mkdir -p inventory/prod/group_vars/loadbalancers
   mv inventaris/prod/group_vars/loadbalancers_vault.yml inventaris/prod/group_vars/loadbalancers/vault.yml
   ```

### Tugas 3: Membangun Peran `nginx_backend`

1.`roles/nginx_backend/defaults/main.yml`:
   ``` yaml
   nginx_docroot: /var/www/app
   ```
2.`roles/nginx_backend/handlers/main.yml`:
   ``` yaml
   - nama: Muat ulang nginx
     layanan.builtin.mungkin:
       nama: nginx
       status: dimuat ulang
   ```
3.`roles/nginx_backend/templates/app.conf.j2`:
   ```nginx.dll
   # Dikelola oleh Ansible - jangan edit secara manual
   pelayan {
       dengarkan 80 default_server;
       nama_server {{ domain_aplikasi }};
       akar {{ nginx_docroot }};
       indeks indeks.html;

       set_real_ip_from {{ lb_ip }};
       real_ip_header X-Diteruskan-Untuk;

lokasi = /kesehatanz {
           access_log off;
           kembalikan 200 "OK\n";
       }
   }
   ```
4.`roles/nginx_backend/tasks/main.yml`:
   ``` yaml
   - nama: Instal Nginx
     paket yang mungkin.dibangun:
       nama: nginx
       negara: sekarang

   - nama : Pastikan docroot ada
     kemungkinan.builtin.file:
       jalur: "{{ nginx_docroot }}"
       negara: direktori
       pemilik: www-data
       grup: www-data
       modus: "0755"

   - nama: Menyebarkan index.html
     kemungkinan.builtin.copy:
       konten: "<h1>Backend: {{ inventory_hostname }}</h1>\n"
       tujuan: "{{ nginx_docroot }}/index.html"
       pemilik: www-data
       grup: www-data
       modus: "0644"

   - nama: Menyebarkan konfigurasi situs Nginx
     kemungkinan.builtin.template:
       src: aplikasi.conf.j2
       tujuan: /etc/nginx/sites-available/app.conf
       modus: "0644"
     beri tahu: Muat ulang nginx

   - nama: Aktifkan symlink app.conf
     kemungkinan.builtin.file:
       src: /etc/nginx/sites-available/app.conf
       tujuan: /etc/nginx/sites-enabled/app.conf
       negara: tautan
     beri tahu: Muat ulang nginx

   - nama: Hapus situs Nginx default
     kemungkinan.builtin.file:
       jalur: /etc/nginx/sites-enabled/default
       negara: tidak ada
     beri tahu: Muat ulang nginx

   - nama: Pastikan Nginx dimulai dan diaktifkan
     layanan.builtin.mungkin:
       nama: nginx
       negara: dimulai
       diaktifkan: benar
   ```

### Tugas 4: Membangun Peran `haproxy_lb`

1.`roles/haproxy_lb/handlers/main.yml`:
   ``` yaml
   - nama: Muat ulang haproxy
     layanan.builtin.mungkin:
       nama: haproxy
       status: dimuat ulang
   ```
2.`roles/haproxy_lb/templates/haproxy.cfg.j2`:
   ```haproksi
   # Dikelola oleh Ansible
   global
       log /dev/log lokal0
       haproksi pengguna
       haproksi kelompok
       daemon

   default
       modus http
       batas waktu koneksi 5 detik
       klien batas waktu 30 detik
       server batas waktu 30 detik

bagian depan http_in
       ikat *:80
       default_backend web_backends

   web_backends.backend
       keseimbangan roundrobin
       opsi httpchk DAPATKAN /healthz
   {% untuk host di grup['server web'] %}
       server {{ host }} {{ hostvars[host]['ansible_host'] }}:80 bobot {{ hostvars[host]['backend_weight'] | default(100) }} periksa
   {% akhir untuk %}

   dengarkan statistik
       mengikat *:8404
       statistik diaktifkan
       statistik uri /statistik
       autentikasi statistik {{ vault_haproxy_stats_user }}:{{ vault_haproxy_stats_pass }}
   ```
3.`roles/haproxy_lb/tasks/main.yml`:
   ``` yaml
   - nama: Instal HAProxy
     paket yang mungkin.dibangun:
       nama: haproxy
       negara: sekarang

   - nama: Render haproxy.cfg dengan validasi
     kemungkinan.builtin.template:
       src: haproxy.cfg.j2
       tujuan: /etc/haproxy/haproxy.cfg
       modus: "0644"
       validasi: "haproxy -c -f %s"
     beri tahu: Muat ulang haproxy

   - nama: Pastikan HAProxy sedang berjalan
     layanan.builtin.mungkin:
       nama: haproxy
       negara: dimulai
       diaktifkan: benar
   ```

### Tugas 5: Tulis `site.yml` dan Jalankan Konvergensi

Buat `site.yml`:

```yaml
- name: Configure Web Backends
  hosts: webservers
  roles:
    - nginx_backend

- name: Configure HAProxy Load Balancer
  hosts: loadbalancers
  roles:
    - haproxy_lb
```

Jalankan dengan `--ask-vault-pass`:

```bash
ansible-playbook site.yml --ask-vault-pass
```


---

## 9. Perilaku yang Diharapkan

- Pertama-tama jalankan paket instalasi, render templat Jinja2, validasi `haproxy.cfg`, picu penangan satu kali, dan konvergenkan semua host.
- Laporan yang dijalankan kedua `changed=0` dan `failed=0` untuk setiap host (`PLAY RECAP` menunjukkan `ok=... changed=0` murni).
- Menjalankan `--check --diff` setelah penyimpangan manual menyoroti perbedaan baris demi baris yang tepat sebelum melakukan perubahan.

---

## 10. Prosedur Verifikasi

1. **Verifikasi Idempotensi**:
   ``` pesta
   situs buku pedoman yang mungkin.yml --ask-vault-pass
   ```
   `PLAY RECAP` yang diharapkan:
   ```teks
   lb01.sea.lab : ok=4 berubah=0 tidak dapat dijangkau=0 gagal=0
   web01.sea.lab : ok=8 berubah=0 tidak dapat dijangkau=0 gagal=0
   web02.sea.lab : ok=8 berubah=0 tidak dapat dijangkau=0 gagal=0
   ```
2. **Periksa Mode & Perbedaan**:
   ``` pesta
   situs buku pedoman yang mungkin.yml --ask-vault-pass --check --diff
   ```
3. **Verifikasi HTTP Fungsional**:
   ``` pesta
   keriting -s http://10.20.10.40/
   # Alternatif antara <h1>Backend: web01.sea.lab</h1> dan web02.sea.lab
   ```

---

## 11. Skenario Kegagalan yang Disengaja

### Kegagalan 1: Tugas `shell` Non-Idempoten
- **Injeksi**: Tambahkan tugas ke `nginx_backend/tasks/main.yml`:
  ``` yaml
  - nama: Rekam stempel waktu penerapan
    ansible.builtin.shell: "tanggal >> /var/www/app/deploy.log"
  ```
- **Gejala**: Setiap pengoperasian `ansible-playbook site.yml` berikutnya melaporkan `changed=1` pada `web01` dan `web02`, sehingga merusak idempotensi dan mengisi `/var/www/app/deploy.log`.
- **Alur Kerja Diagnostik**:
  1. Jalankan `ansible-playbook site.yml --ask-vault-pass` dua kali; amati `changed=1` pada tugas yang sama setiap saat.
  2. Ganti `shell` imperatif dengan modul deklaratif (`lineinfile`, `copy`, `template`) atau tambahkan `creates:` / `changed_when: false` untuk perintah hanya-baca.

### Kegagalan 2: Handler Tidak Pernah Terpicu (Nama Tidak Cocok atau Kegagalan di Tengah Permainan)
- **Injeksi**: Ubah `notify: Reload nginx` menjadi `notify: reload nginx service` (nama penangan tidak cocok) ATAU perkenalkan tugas yang gagal setelah `template` sebelum penangan melakukan flush.
- **Gejala**: Kemungkinan gagal seketika (`ERROR! The requested handler 'reload nginx service' was not found`) atau memperbarui `/etc/nginx/sites-available/app.conf` pada disk tanpa memuat ulang Nginx, sehingga konfigurasi basi tetap aktif di memori.
- **Alur Kerja Diagnostik**:
  1. Periksa keluaran `PLAY RECAP` dan `RUNNING HANDLER`.
  2. Verifikasi kecocokan string yang tepat antara `notify:` dan handler `name:`.
  3. Gunakan `meta: flush_handlers` ketika pemuatan ulang segera diperlukan sebelum tugas validasi berikutnya, atau `force_handlers: true` jika penangan masih harus berjalan pada kegagalan sebagian.

### Kegagalan 3: Kesalahan Sintaks Templat Jinja2 Tertangkap oleh `validate:`
- **Injeksi**: Hilangkan `{% endfor %}` di `haproxy.cfg.j2` atau masukkan direktif `balnce roundrobin` yang tidak valid.
- **Gejala**: `ansible-playbook` dibatalkan dengan bersih selama `Render haproxy.cfg with validation` dengan kode keluar `haproxy -c -f` 1, **tanpa** menimpa `/etc/haproxy/haproxy.cfg` atau menghentikan proses HAProxy yang sedang berjalan.
- **Alur Kerja Diagnostik**:
  1. Baca `stderr` dari `validate: "haproxy -c -f %s"` di keluaran yang memungkinkan.
  2. Perbaiki `haproxy.cfg.j2` dan jalankan kembali dengan `--check --diff`.

---

## 12. Pemecahan masalah

1. **Konektivitas & Inventaris**: `ansible-inventory --graph`, `ansible all -m ping`.
2. **Eksekusi Verbose**: `ansible-playbook site.yml -vvv` (memeriksa perintah SSH, menjadi eskalasi, dan argumen modul).
3. **Kesalahan Vault**: `ansible-vault view inventories/prod/group_vars/loadbalancers/vault.yml` untuk memverifikasi dekripsi.
4. **Prioritas Variabel**: `ansible-inventory --host web01.sea.lab` untuk memeriksa variabel host yang diselesaikan.

---

## 13. Bersihkan dan Reset

```bash
rm -rf ~/ansible-lab
ansible all -m shell -a "apt-get purge -y nginx haproxy && rm -rf /var/www/app" --become
```


---

## 14. Tantangan Penyuluhan

1. **Pengujian Molekul**: Tambahkan skenario `molecule/` menggunakan Docker atau `libvirt` untuk menguji `nginx_backend` dan memverifikasi idempotensi secara otomatis (`molecule test`).
2. **Inventaris Dinamis**: Ganti `hosts.yml` statis dengan libvirt atau plugin inventaris dinamis cloud.
3. **Penerapan Rolling Zero-Downtime**: Tambahkan `serial: 1` dan `pre_tasks`/`post_tasks` menggunakan `community.general.haproxy` untuk menguras `web01` di HAProxy sebelum memperbaruinya, lalu aktifkan kembali sebelum berpindah ke `web02`.
