---
i18n:
  source: lks-2026/milestones/m14-ansible-automation.md
  source_hash: b68424090dc6
  status: translated
---

# Tonggak Pencapaian 14: Kemungkinan Otomatisasi Infrastruktur & Tata Bahasa YAML yang Mendalam

- **Node Kontrol:** `int-mail.nusantara.id` (`vmbr3=INT`)
- **Node Terkelola:** `web-02.nusantara.id` (`vmbr4=DMZ`)
- **OS Lab Utama:** Debian 12 (Bookworm)
- **Ruang Kerja:** `/opt/ansible/`
- **Pencapaian Prasyarat:** M01–M13 (resolusi DNS untuk `web-02.nusantara.id` dan `ansible.nusantara.id`, firewall mengizinkan SSH `vmbr3=INT` $\rightarrow$ `vmbr4=DMZ`, daemon SSH berjalan di `web-02`)

---

## A. Tujuan Pembelajaran

Pada akhir pencapaian ini, Anda akan menetapkan **manajemen konfigurasi tanpa agen** dari node kontrol `int-mail.nusantara.id` ke node terkelola `web-02.nusantara.id` menggunakan **Ansible**. Secara khusus, Anda akan:

1. Konfigurasikan **autentikasi kunci SSH** (Ed25519) tanpa kata sandi dari `int-mail.nusantara.id` ke `web-02.nusantara.id` dan buat inventaris di `/opt/ansible/inventory.ini`.
2. Kuasai **tata bahasa YAML** (lekukan, pemetaan, urutan, skalar, aturan kutipan, dan kesalahan boolean) untuk menghilangkan bug sintaksis dan pemaksaan tipe.
3. Buat dan jalankan buku pedoman idempoten `/opt/ansible/01-users.yaml` yang menyediakan `user1` hingga `user10` dengan direktori home dan kata sandi khusus lab `Skill39!` (hash crypt SHA-512).
4. Buat dan jalankan playbook idempoten `/opt/ansible/02-web.yaml` yang menginstal dan mengaktifkan **Nginx** di `web-02` dan mengonfigurasi host virtual `ansible.nusantara.id` yang melayani `"Hello from ansible.nusantara.id"`.
5. Buktikan **idempotensi** (`changed=0` pada putaran kedua) dan validasi hasilnya melalui perintah ad-hoc `ansible`, `ansible-playbook`, dan `curl`.

---

## B. Prasyarat & Konteks Lab

| Komponen | Keadaan yang Diharapkan | Verifikasi |
| :--- | :--- | :--- |
| **Node Kontrol (`int-mail`, `vmbr3=INT`)** | Debian 12 dengan `ansible` dan `openssh-client` | `ansible --version` |
| **Node Terkelola (`web-02`, `vmbr4=DMZ`)** | Debian 12 dengan `openssh-server` dan `python3` | `ssh root@web-02.nusantara.id python3 --version` |
| **DNS / Host** | `web-02.nusantara.id` dan `ansible.nusantara.id` memutuskan ke IP `web-02` | `dig +short web-02.nusantara.id ansible.nusantara.id` |
| **Eskalasi Hak Istimewa** | `ansible_user` dapat menjalankan tugas yang memiliki hak istimewa (misalnya, `root` atau pengguna admin yang mendukung sudo) | `ssh root@web-02.nusantara.id id` |

---

## C. Konsep Inti & Dasar-Dasar Protokol

### Model Mental Progresif: Dari Naskah Imperatif ke Keadaan Deklaratif
1. **Level 1 (Keadaan yang Diinginkan vs. Langkah Imperatif):** Skrip Bash imperatif menyatakan *"jalankan `useradd user1`"*—yang mogok dengan kode keluar `9` jika `user1` sudah ada. Tugas Ansible deklaratif mengatakan *"pastikan `user1` adalah `present` dengan shell `/bin/bash`"*—Ansible memeriksa status saat ini terlebih dahulu dan bertindak **hanya** jika ada penyimpangan.
2. **Level 2 (Agentless Push over SSH):** Tidak seperti Puppet atau Chef (yang memerlukan agen persisten pada node yang dikelola), Ansible mengompilasi buku pedoman di `int-mail` (`vmbr3=INT`) ke dalam skrip Python mandiri, menyalinnya melalui SFTP/SSH ke `/tmp/.ansible/tmp/...` di `web-02` (`vmbr4=DMZ`), mengeksekusinya dengan `python3`, mem-parsing JSON stdout, dan menghapus file-file sementara.
3. **Level 3 (Idempotensi Matematis Sejati):** Suatu operasi $f$ adalah **idempoten** jika $f(f(x)) = f(x)$. Menjalankan `01-users.yaml` pada laporan `web-02` baru `changed=10`; menjalankannya **kedua kalinya** harus melaporkan **`changed=0`**.
   - **Perangkap Hash Salt:** Menghitung `{{ 'Skill39!' | password_hash('sha512') }}` *tanpa* garam tetap menghasilkan garam acak setiap kali dijalankan. Dengan `update_password: always` (default), Ansible menimpa `/etc/shadow` di setiap proses (`changed=10` selamanya!). Menggunakan garam deterministik (`'Lks2026Salt'`) **dan** `update_password: on_create` menjamin `changed=0`.

### 1. Rekayasa Trade-Off: Kemungkinan Deklaratif vs. Pesta Imperatif vs. Berbasis Agen (Boneka/Koki)
| Dimensi | Skrip Bash Imperatif | Kemungkinan Deklaratif (**Terpilih**) | Berbasis Agen (Wayang/Koki) |
| :--- | :--- | :--- | :--- |
| **Persyaratan Node Terkelola** | SSH + Pesta | SSH + `python3` (tanpa daemon/agen) | Daemon agen persisten + sertifikat PKI |
| **Idempotensi** | Pelat boiler `if ! id user1; then ...` manual | Dibangun ke dalam modul (`state: present`) | Dibangun ke dalam penyedia sumber daya |
| **Ubah Audit** | Tidak ada `--check --diff` | Uji coba `--check --diff` asli | `--noop` uji coba |
| **Mode Kegagalan** | Melanjutkan atau membatalkan pertengahan skrip secara tidak terduga | Menghentikan per host pada tugas pertama yang gagal (`failed=1`) | Konsistensi akhir pada jajak pendapat agen berikutnya |

### 2. Pelajaran Tata Bahasa YAML Mendalam
YAML (*YAML Bukan Bahasa Markup*) peka terhadap spasi dan dapat menyimpulkan tipe. Hampir semua kegagalan buku pedoman pemula berasal dari enam aturan tata bahasa:

1. **Indentasi (Spasi Saja, Tidak Pernah Tab):**
   - Tab (`\t`) **ilegal** untuk indentasi di YAML dan langsung menyebabkan kesalahan parser.
   - Gunakan **2 spasi** per level bersarang secara konsisten dalam satu blok.
2. **Pemetaan (Pasangan Nilai-Kunci):**
   - Sintaks: `key: value` — titik dua **harus** diikuti oleh setidaknya satu spasi (atau baris baru untuk pemetaan bertingkat).
   - `name:Create user` (tanpa spasi) diurai sebagai string tunggal, **bukan** pasangan nilai kunci!
3. **Urutan (Daftar):**
   - Gaya blok menggunakan `- ` (tanda hubung + spasi):
     ``` yaml
     packages:
       - nginx
       - python3
     ```
   - Gaya aliran (seperti JSON): `packages: [nginx, python3]`.
4. **Skalar & Aturan Kutipan:**
   - **Biasa (tanpa tanda kutip):** `name: web-02` — mudah digunakan, **tetapi berbahaya** jika nilainya berisi `: ` (titik dua + spasi), `#`, `{ }`, `[ ]`, `*`, `&`, `!` (tag YAML!), `@`, `%`, atau `0` terdepan (risiko oktal di YAML 1.1 seperti `mode: 0644`!).
   - **Selalu kutip mode file** (`mode: '0644'`) sehingga YAML tidak menguraikan `0644` sebagai bilangan bulat!
   - **Kutipan tunggal (`'...'`):** String literal; tidak ada urutan escape (`\n` tetap `\n`, `!` tetap `!`). Untuk menyertakan `'` literal, gandakan (`''`).
   - **Kutipan ganda (`"..."`):** Menafsirkan pelolosan (`\n`, `\"`, `\\`). Diperlukan saat menyematkan Jinja2 atau urutan escape.
   - **Block Scalars:** `|` (**Literal**) mempertahankan baris baru kata demi kata (ideal untuk konfigurasi Nginx); `>` (**Dilipat**) melipat satu baris baru menjadi spasi.
5. **Perangkap Boolean (YAML 1.1 vs. YAML 1.2 — "Masalah Norwegia"):**
   - Parser PyYAML Ansible mengikuti **YAML 1.1**, dengan **semua** token yang tidak diberi tanda kutip ini menjadi boolean: `yes`, `no`, `true`, `false`, `on`, `off`, `y`, `n`, `YES`, `NO`, `ON`, `OFF`.
   - Selalu gunakan huruf kecil `true` / `false` untuk boolean, dan kutip literal string apa pun yang dapat terlihat seperti boolean (`'NO'`).
6. **Penanda & Komentar Dokumen:**
   - `---` menandai awal dokumen YAML; `...` secara opsional menandai akhir.
   - `#` memulai komentar (harus diawali spasi jika inline: `state: present # install`).

---

## D. Arsitektur & Aliran Data

```mermaid
flowchart LR
    Control["int-mail.nusantara.id (Control Node, vmbr3=INT)\n/opt/ansible/inventory.ini\n01-users.yaml, 02-web.yaml"] -->|"SSH + Ed25519 Key\n(Python3 JSON over SFTP/SSH)"| Managed["web-02.nusantara.id (Managed Node, vmbr4=DMZ)\n/home/user1..10\nNginx :80 (ansible.nusantara.id)"]
    Client["Test Client (curl)"] -->|"HTTP GET http://ansible.nusantara.id"| Managed
```


---

## E. Ketergantungan & Inventaris Paket

| Tuan rumah | Paket (Debian 12) | Tujuan |
| :--- | :--- | :--- |
| `int-mail` (Kontrol) | `ansible` (atau `ansible-core`) | Mesin yang memungkinkan, CLI (`ansible`, `ansible-playbook`, `ansible-inventory`) |
| `int-mail` (Kontrol) | `openssh-client` | `ssh`, `ssh-keygen`, `ssh-copy-id` |
| `int-mail` (Kontrol) | `whois` (opsional, menyediakan `mkpasswd`) atau `python3` | Hasilkan hash kata sandi SHA-512 (`$6$...`) |
| `web-02` (Dikelola) | `openssh-server` | Menerima koneksi SSH dari `int-mail` |
| `web-02` (Dikelola) | `python3` | Mengeksekusi modul Ansible Python pada target |
| `web-02` (Dikelola) | `nginx` (diinstal oleh `02-web.yaml`) | Menyajikan `ansible.nusantara.id` |

---

## F. Tata Letak & Izin Sistem File

| Jalur (Node Kontrol `int-mail`) | Pemilik : Grup | Modus | Tujuan |
| :--- | :--- | :--- | :--- |
| `/opt/ansible/` | `root:root` (atau `lux:lux`) | `0755` | Akar proyek untuk inventaris dan buku pedoman |
| `/opt/ansible/ansible.cfg` | `root:root` | `0644` | Menyetel `inventory = /opt/ansible/inventory.ini` | default
| `/opt/ansible/inventory.ini` | `root:root` | `0644` | Mendefinisikan grup `[web]` dan `web-02.nusantara.id` |
| `/opt/ansible/01-users.yaml` | `root:root` | `0644` | Buku pedoman penyediaan pengguna idempoten |
| `/opt/ansible/02-web.yaml` | `root:root` | `0644` | Buku pedoman Nginx vhost idempoten |
| `~/.ssh/id_ed25519` | `<user>:<user>` | `0600` | Kunci SSH pribadi di `int-mail` (tidak pernah dapat dibaca oleh dunia/grup!) |
| `~/.ssh/id_ed25519.pub` | `<user>:<user>` | `0644` | Kunci publik disalin ke `web-02:~/.ssh/authorized_keys` |

---

## G. Anatomi Komando

Perintah utama `ansible` dan `ansible-playbook` dianalisis di bawah ini menggunakan **10 bagian Pedagogi Perintah (A–J)**. (Untuk pengaturan kunci SSH, `ssh-keygen -t ed25519 -N "" -f ~/.ssh/id_ed25519` dan `ssh-copy-id -i ~/.ssh/id_ed25519.pub root@web-02.nusantara.id` menetapkan transport yang mendasarinya.)

### Perintah 1: `ansible` — Konektivitas Ad-Hoc & Eksekusi Modul

#### A. Masalah & Motivasi
Sebelum menjalankan pedoman multi-tugas, seorang insinyur harus memverifikasi bahwa inventaris Ansible, otentikasi kunci SSH, `ansible_user`, dan penerjemah `python3` jarak jauh semuanya bekerja bersama. `ansible` mengeksekusi satu modul ad-hoc tanpa menulis file YAML.

#### B. Identitas Perintah
- **Biner:** `/usr/bin/ansible` (paket `ansible-core` / `ansible`)
- **Peran:** Pelari tugas tunggal ad-hoc terhadap pola host inventaris.

#### C. Tata Bahasa Sintaks

```text
ansible [-i <inventory>] <host-pattern> -m <module-fqcn> [-a "<module-args>"] [-vvv]
```


#### D. Penjelasan Token demi Token

```bash
ansible -i /opt/ansible/inventory.ini all -m ansible.builtin.ping
```

| Tanda | Peran | Mekanisme / Arti |
| :--- | :--- | :--- |
| `ansible` | Biner | Memanggil `/usr/bin/ansible`. |
| `-i /opt/ansible/inventory.ini` | Opsi Inventaris | Memilih file inventaris secara eksplisit (mengganti `ansible.cfg` jika diperlukan). |
| `all` | Pola Tuan Rumah | Menargetkan setiap host yang ditentukan dalam inventaris (atau gunakan `web` untuk menargetkan `[web]` saja). |
| `-m ansible.builtin.ping` | Bendera Modul | Menjalankan modul `ping` (FQCN) Ansible. **Bukan ping ICMP!** Terhubung melalui SSH, mengunggah skrip Python kecil, mengeksekusinya dengan `python3`, dan mengharapkan `"ping": "pong"`. |

#### E. Analisis Keputusan Rekayasa
- **Mengapa `ansible.builtin.ping` dan bukan `ping web-02`?** ICMP `ping` hanya menguji keterjangkauan Lapisan 3; `ansible.builtin.ping` membuktikan autentikasi SSH Layer 7, transfer file SFTP, dan eksekusi `python3` jarak jauh dalam satu kesempatan.
- **Mengapa FQCN (`ansible.builtin.ping`)?** Nama Koleksi yang Sepenuhnya Memenuhi Syarat mencegah tabrakan namespace dengan koleksi pihak ketiga.

#### F. Semantik I/O
- **stdin:** Tidak dibaca (kecuali `--ask-pass` / `--ask-become-pass` diminta).
- **stdout:** Mencetak status JSON berkode warna per host (`web-02.nusantara.id | SUCCESS => { "changed": false, "ping": "pong" }`).
- **stderr:** Mencetak peringatan penguraian SSH atau inventaris.
- **Kode Keluar:** `0` = semua host berhasil; `2` = satu atau lebih tugas gagal; `4` = host tidak dapat dijangkau melalui SSH.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
ansible -i /opt/ansible/inventory.ini all -m ansible.builtin.ping
```

Diharapkan: `SUCCESS => { "changed": false, "ping": "pong" }`.

#### H. Variasi & Contoh Kontra
- **Shell Verifikasi Ad-hoc:** `ansible -i /opt/ansible/inventory.ini web -m ansible.builtin.shell -a "getent passwd user1 user10"`
- **Contoh tandingan (`-a "rm ..."` tanpa `-m`):** Menghilangkan `-m` default ke `ansible.builtin.command`, yang tidak menafsirkan pipa shell `|` atau `&&` (gunakan `-m ansible.builtin.shell` ketika pipa dibutuhkan).

#### I. Verifikasi & Pemecahan Masalah
- Tambahkan `-vvv` untuk memeriksa baris perintah `ssh`, soket ControlPersist, dan jalur juru bahasa Python jika host mengembalikan `UNREACHABLE!`.

#### J. Penemuan & Transfer
- `man 1 ansible`, `ansible-doc ansible.builtin.ping`.

---

### Perintah 2: `ansible-playbook` — Validasi, Uji Coba, dan Jalankan Playbook

#### A. Masalah & Motivasi
Menjalankan playbook yang belum teruji secara langsung terhadap host produksi berisiko mengalami kegagalan sebagian atau penimpaan file yang tidak diinginkan. `ansible-playbook` menyediakan gerbang keamanan progresif: `--syntax-check` (YAML offline/validasi kata kunci), `--check --diff` (uji coba jarak jauh dengan perbedaan garis), dan eksekusi idempoten penuh.

#### B. Identitas Perintah
- **Biner:** `/usr/bin/ansible-playbook` (paket `ansible-core` / `ansible`)
- **Peran:** Mengatur permainan yang dipesan, tugas, loop, dan penangan yang diberi tahu di seluruh grup inventaris.

#### C. Tata Bahasa Sintaks

```text
ansible-playbook [-i <inventory>] [--syntax-check] [--check] [--diff] [-v] <playbook.yaml>
```


#### D. Penjelasan Token demi Token

```bash
ansible-playbook -i /opt/ansible/inventory.ini --check --diff /opt/ansible/02-web.yaml
```

| Tanda | Peran | Mekanisme / Arti |
| :--- | :--- | :--- |
| `ansible-playbook` | Biner | Memanggil `/usr/bin/ansible-playbook`. |
| `-i /opt/ansible/inventory.ini` | Opsi Inventaris | Memuat grup host dan `[web:vars]`. |
| `--check` | Bendera Lari Kering | Terhubung ke `web-02` dan mengevaluasi modul dalam mode pemeriksaan tanpa mengubah disk/paket/layanan. |
| `--diff` | Bendera Berbeda | Mencetak perbedaan sebelum/sesudah yang disatukan untuk modul file (`copy`, `template`). |
| `/opt/ansible/02-web.yaml` | Jalur Playbook | File YAML berisi permainan, tugas, dan penangan. |

#### E. Analisis Keputusan Rekayasa
- **Alur Kerja Tiga Tahap (`--syntax-check` $\rightarrow$ `--check --diff` $\rightarrow$ apply $\rightarrow$ re-apply):** Menangkap kesalahan ketik YAML secara lokal sebelum koneksi SSH apa pun, mempratinjau perubahan sebelum menerapkan, dan membuktikan idempotensi `changed=0` saat dijalankan kedua kali.

#### F. Semantik I/O
- **stdout:** Mencetak `PLAY [...]`, `TASK [...]` (`ok`, `changed`, `skipping`, `fatal`), `RUNNING HANDLER [...]`, dan `PLAY RECAP` (`ok=N changed=M unreachable=0 failed=0`).
- **stderr:** Mencetak traceback parser YAML atau peringatan penghentian.
- **Kode Keluar:** `0` = sukses (`failed=0`, `unreachable=0`); `1` = kesalahan; `2` = tugas gagal; `4` = tidak dapat dijangkau; `99` = terputus.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
ansible-playbook -i /opt/ansible/inventory.ini --syntax-check /opt/ansible/01-users.yaml
ansible-playbook -i /opt/ansible/inventory.ini /opt/ansible/01-users.yaml
ansible-playbook -i /opt/ansible/inventory.ini /opt/ansible/01-users.yaml
```

Amati item `changed=1` (atau item `changed=10`) pada proses pertama dan `changed=0` pada proses kedua.

#### H. Variasi & Contoh Kontra
- **Batas untuk Satu Host:** `ansible-playbook -l web-02.nusantara.id 02-web.yaml`.
- **Contoh tandingan (`--check` dengan dependensi yang belum dibuat):** Di `02-web.yaml`, `--check` di host baru mungkin gagal di `service: name=nginx state=started` karena `apt: name=nginx` juga disimulasikan dan tidak benar-benar menginstal `/lib/systemd/system/nginx.service`.

#### I. Verifikasi & Pemecahan Masalah
- Jalankan dengan `-v` atau `-vv` ketika tugas tiba-tiba melaporkan `changed` saat dijalankan kedua—tugas tersebut mencetak atribut persis yang hilang.

#### J. Penemuan & Transfer
- `man 1 ansible-playbook`, `ansible-doc ansible.builtin.user`, `ansible-doc ansible.builtin.copy`.

---

## H. Anatomi Konfigurasi

Kemungkinan penggunaan **INI** untuk `inventory.ini` / `ansible.cfg` dan **YAML + Jinja2** untuk playbook (`01-users.yaml`, `02-web.yaml`).

### 1. Tata Bahasa Tingkat Karakter

#### A.`/opt/ansible/inventory.ini` & `ansible.cfg` (Format INI)
| Karakter / Token | Peran Sintaks | Perilaku & Kesalahan Umum |
| :--- | :--- | :--- |
| `[group]` | Tajuk Bagian | Mendefinisikan grup host (`[web]`) atau bagian konfigurasi (`[defaults]`). |
| `[group:vars]` | Header Variabel Grup | Akhiran `:vars` melampirkan variabel (`ansible_user=root`) ke setiap host di `[group]`. |
| `=` | Pemisah Nilai-Kunci | Menetapkan variabel INI (`ansible_user=root`). Spasi di sekitar `=` diperbolehkan di `ansible.cfg`, **tidak** di sekitar variabel host inline di `inventory.ini` (`web-02 ansible_host=10.0.2.12`). |
| `#` atau `;` | Komentar | Abaikan baris lainnya. |

#### B. Playbook YAML (`01-users.yaml`, `02-web.yaml`)
| Karakter / Token | Peran Sintaks | Perilaku & Kesalahan Umum |
| :--- | :--- | :--- |
| `---` dan `...` | Penanda Dokumen | `---` memulai aliran YAML; `...` secara opsional mengakhirinya. |
| `  ` (2 spasi) | Indentasi | Mendefinisikan hierarki. **Tab (`\t`) sepenuhnya ilegal** dan segera batalkan penguraian. |
| `:` + spasi | Pemisah Pemetaan | Memisahkan kunci dari nilai (`hosts: web`). Hilangnya spasi tambahan (`hosts:web`) menjadikannya string biasa! |
| `- ` | Barang Urutan | Menunjukkan elemen daftar (setiap pemutaran dalam file, setiap tugas di `tasks:`). |
| `\|` vs.`>` | Blok Skalar | `\|` mempertahankan setiap baris baru kata demi kata (wajib untuk blok Nginx `server { ... }`); `>` melipat baris baru menjadi spasi. |
| `'...'` vs.`"..."` | Kutipan Tali | `'Skill39!'` melindungi `!` dan `$`; `'0644'` mencegah YAML 1.1 mengubah oktal nol di depan menjadi bilangan bulat! `"..."` digunakan di sekitar ekspresi `"{{ ... }}"` Jinja2. |
| `{{ ... }}` | Ekspresi Jinja2 | Mengevaluasi variabel/filter (`{{ 'Skill39!' | password_hash('sha512', 'Lks2026Salt') }}`). Ketika nilai YAML *dimulai* dengan `{{`, Anda **harus** mengutip seluruh string (`"{{ ... }}"`), jika tidak, YAML akan menguraikan `{` sebagai pemetaan aliran! |
| `#` | Komentar sebaris | Harus diawali dengan spasi (`state: present # ok`; `state: present#notacomment` adalah string literal!). |

### 2. Tingkat Semantik: Siklus Hidup Parser, Cakupan, Prioritas & Validasi
1. **Siklus Hidup Parser Tiga Tahap:**
   - **Tahap 1 (PyYAML):** Mengurai `01-users.yaml` ke dalam dikte/daftar Python (dengan `0644` atau `NO` yang tidak diberi tanda kutip akan dipaksa jika tidak diberi tanda kutip).
   - **Tahap 2 (Jinja2):** Malas mengevaluasi ekspresi `{{ ... }}` per tugas/host sesaat sebelum eksekusi modul.
   - **Tahap 3 (Eksekusi Modul):** Membuat serial argumen tugas ke JSON, mentransfer ke `web-02`, berjalan di bawah `python3`, dan mengembalikan JSON (`changed`, `failed`, `msg`).
2. **Prioritas Variabel (Sederhana):** Var tambahan (`-e`) > Tugas `vars:` > Mainkan `vars:` > Inventaris `[group:vars]` > Default peran.
3. **Cakupan Penangan:** `handlers:` dijalankan **sekali di akhir pemutaran**, dan **hanya** jika setidaknya satu tugas dengan string `notify: Reload nginx` yang cocok melaporkan `changed`.
4. **Validasi:** `ansible-playbook --syntax-check` memvalidasi Tahap 1 (YAML + Kata kunci yang memungkinkan) secara offline tanpa menyentuh `web-02`.

##### Bedah Rekayasa Direktif Demi Direktif (Otomasi Ansible)

1. **`inventory.ini`: `[web]`, `web-02 ansible_host=10.0.2.12`, `[web:vars]`**
   - **Apa yang dikontrol:** Registri host target dan parameter koneksi.
   - **Rincian parameter:**
     - `[web]`: Pengidentifikasi grup yang menggabungkan server web backend.
     - `ansible_host=10.0.2.12`: Alamat IP tujuan yang digunakan oleh lapisan transport SSH, dipisahkan dari alias inventaris logis `web-02`.
     - `[web:vars]`: Variabel yang diwarisi oleh semua anggota grup `[web]`. Menetapkan `ansible_user=root` dan `ansible_ssh_private_key_file=...` memberlakukan autentikasi kunci SSH otomatis non-interaktif.

2. **`ansible.cfg`: `host_key_checking = False`**
   - **Apa yang dikontrol:** Verifikasi known-hosts SSH.
   - **Makna operasional:** Dalam lingkungan kompetisi di mana mesin virtual sering diprovisi ulang secara dinamis dengan kunci host SSH baru, menyetel `host_key_checking = False` mencegah playbook berhenti tanpa batas waktu karena menunggu konfirmasi interaktif `(yes/no)`.

3. **`ansible.builtin.user` (`01-users.yaml`)**
   - **Parameter:**
     - `name: lksuser`: Akun pengguna UNIX target.
     - `groups: sudo` & `append: yes`: Opsi `append: yes` bersifat **wajib** demi idempotensi. Tanpa `append: yes`, Ansible menghapus grup tambahan yang sudah ada pada pengguna, secara tidak sengaja mencabut hak akses yang diperlukan!
     - `password: "{{ 'Skill39!' | password_hash('sha512', 'Lks2026Salt') }}"`: Meneruskan hash kripto SHA-512 bersalt sesuai standar RFC 5114.
     - `update_password: on_create`: **KUNCI IDEMPOTENSI UTAMA:** Jika dibiarkan pada default `update_password: always`, Ansible akan menghitung ulang hash pada setiap eksekusi, membandingkannya dengan database shadow, dan memicu `changed: true` setiap kali playbook dijalankan! Menyetel `update_password: on_create` memastikan bahwa eksekusi playbook berikutnya melaporkan `changed: 0`, menjamin nilai sempurna pada penilaian idempotensi.

4. **`ansible.builtin.apt` (`02-web.yaml`)**
   - **Apa yang dikontrol:** Penegakan status paket Debian.
   - **Parameter:**
     - `name: nginx`: Pengidentifikasi paket.
     - `state: present`: Menginstal Nginx jika belum ada; jika sudah terinstal pada versi yang tepat, keluar dengan status `changed: false`.
     - `update_cache: yes`: Menyinkronkan daftar repositori APT sebelum memverifikasi paket.

5. **`ansible.builtin.copy` & `notify: Reload nginx`**
   - **Apa yang dikontrol:** Penerapan file atomik dan pensinyalan peristiwa (event).
   - **Mekanisme transfer atomik:** Menulis ke file sementara di `web-02` terlebih dahulu, menghitung checksum MD5/SHA, dan mengganti `/var/www/html/index.html` hanya jika isinya berbeda.
   - **Pemisahan handler:** Jika file sudah mutakhir, modul mengembalikan `changed: false` dan handler `Reload nginx` tidak pernah dipanggil, mencegah gangguan restart daemon yang tidak perlu.

6. **`handlers:` & `ansible.builtin.systemd`**
   - **Apa yang dikontrol:** Tindakan layanan pasca-eksekusi yang ditangguhkan.
   - **Semantik eksekusi:** Handlers dijalankan **tepat satu kali** di akhir play, terlepas dari berapa banyak tugas individu yang memicunya. Menggunakan `state: reloaded` mengirimkan sinyal `SIGHUP` untuk memuat ulang konfigurasi tanpa memutuskan koneksi TCP klien yang sedang berjalan.

---

#### Variasi Bermakna & Pemecahan Masalah

- **Mode Uji Coba (`--check`):** Jalankan `ansible-playbook -i inventory.ini playbook.yaml --check` untuk mensimulasikan perubahan tanpa mengubah sistem file target.
- **Membatasi Cakupan Playbook:** Targetkan node tertentu menggunakan `--limit web-02`.

| Pola Kesalahan Konfigurasi | Jenis Kegagalan | Error / Gejala Diagnostik yang Teramati | Akar Masalah & Perbaikan Tepat |
| :--- | :--- | :--- | :--- |
| Karakter Tab di dalam file YAML | Error Parsing YAML | `yaml.scanner.ScannerError: while scanning for the next token found character '\t' that cannot start any token` | Tombol Tab digunakan untuk indentasi. Perbaikan: Ganti semua karakter `\t` dengan tepat 2 atau 4 spasi. |
| Menghilangkan `update_password: on_create` | Kegagalan Idempotensi | Playbook melaporkan `changed=1` pada setiap eksekusi; skor 0 pada uji idempotensi otomatis. | Nilai default `always` menghitung ulang hash password shadow. Perbaikan: Tambahkan `update_password: on_create` pada modul `ansible.builtin.user`. |
| Kurung kurawal awal Jinja2 tanpa tanda kutip | Error Sintaksis | `yaml.parser.ParserError: while parsing a block mapping ... did not find expected key` | Nilai dimulai dengan `{{` tanpa kutip. Perbaikan: Bungkus seluruh nilai dengan tanda kutip ganda: `"{{ ... }}"`. |
| Izin Kunci SSH terlalu terbuka | Penolakan Izin SSH | `Load key "/opt/ansible/.ssh/id_rsa": bad permissions` | File kunci privat dapat dibaca publik. Perbaikan: `chmod 600 /opt/ansible/.ssh/id_rsa`. |

---

## I. Implementasi Terpandu

### Pelajaran 1: Pengaturan Kunci SSH & `/opt/ansible/inventory.ini`
Pada `int-mail.nusantara.id` (`vmbr3=INT`):

```bash
ssh-keygen -t ed25519 -N "" -f ~/.ssh/id_ed25519
ssh-copy-id -i ~/.ssh/id_ed25519.pub root@web-02.nusantara.id
```

Instal Ansible dan buat `/opt/ansible/`:

```bash
sudo apt-get update && sudo apt-get install -y ansible whois
sudo mkdir -p /opt/ansible
sudo chown -R "$(id -u):$(id -g)" /opt/ansible
```

Buat `/opt/ansible/inventory.ini`:

```ini
[web]
web-02.nusantara.id

[web:vars]
ansible_user=root
ansible_python_interpreter=/usr/bin/python3
```

Buat `/opt/ansible/ansible.cfg`:

```ini
[defaults]
inventory = /opt/ansible/inventory.ini
host_key_checking = False
```

Uji konektivitas:

```bash
ansible -i /opt/ansible/inventory.ini web -m ansible.builtin.ping
```


### Pelajaran 2: Membuat `/opt/ansible/01-users.yaml` (`user1`..`user10`, `Skill39!`)
Pertama, pahami bagaimana hash SHA-512 dihasilkan untuk kata sandi khusus lab `Skill39!`:

```bash
python3 -c 'import crypt; print(crypt.crypt("Skill39!", crypt.mksalt(crypt.METHOD_SHA512)))'
```

Sekarang tulis `/opt/ansible/01-users.yaml` menggunakan `ansible.builtin.user` dengan `loop: "{{ range(1, 11) | list }}"` dan `update_password: on_create` untuk idempotensi ketat:

```yaml
---
- name: Provision lab users user1 through user10 on web-02
  hosts: web
  become: true
  vars:
    lab_password_hash: "{{ 'Skill39!' | password_hash('sha512', 'Lks2026Salt') }}"

  tasks:
    - name: Ensure user1..user10 exist with home directories and SHA-512 password
      ansible.builtin.user:
        name: "user{{ item }}"
        shell: /bin/bash
        create_home: true
        password: "{{ lab_password_hash }}"
        update_password: on_create
        state: present
      loop: "{{ range(1, 11) | list }}"
...
```

*(Perhatikan `'Skill39!'` diberi tanda kutip tunggal sehingga `!` tidak pernah ditafsirkan, dan `Lks2026Salt` + `update_password: on_create` memastikan `changed=0` pada setiap proses selanjutnya!)*

Jalankan dua kali untuk memverifikasi idempotensi:

```bash
ansible-playbook -i /opt/ansible/inventory.ini --syntax-check /opt/ansible/01-users.yaml
ansible-playbook -i /opt/ansible/inventory.ini /opt/ansible/01-users.yaml
ansible-playbook -i /opt/ansible/inventory.ini /opt/ansible/01-users.yaml
```


### Pelajaran 3: Membuat `/opt/ansible/02-web.yaml` (Nginx + `ansible.nusantara.id`)
Buat `/opt/ansible/02-web.yaml`:

```yaml
---
- name: Install Nginx and configure ansible.nusantara.id vhost
  hosts: web
  become: true

  tasks:
    - name: Install nginx package
      ansible.builtin.apt:
        name: nginx
        state: present
        update_cache: true
        cache_valid_time: 3600

    - name: Ensure nginx service is enabled and running
      ansible.builtin.service:
        name: nginx
        enabled: true
        state: started

    - name: Create web root for ansible.nusantara.id
      ansible.builtin.file:
        path: /var/www/ansible.nusantara.id
        state: directory
        owner: www-data
        group: www-data
        mode: '0755'

    - name: Deploy index.html for ansible.nusantara.id
      ansible.builtin.copy:
        dest: /var/www/ansible.nusantara.id/index.html
        content: "Hello from ansible.nusantara.id\n"
        owner: www-data
        group: www-data
        mode: '0644'

    - name: Deploy Nginx virtual host configuration
      ansible.builtin.copy:
        dest: /etc/nginx/sites-available/ansible.nusantara.id.conf
        owner: root
        group: root
        mode: '0644'
        content: |
          server {
              listen 80;
              server_name ansible.nusantara.id;

              root /var/www/ansible.nusantara.id;
              index index.html;

              location / {
                  try_files $uri $uri/ =404;
              }
          }
      notify: Reload nginx

    - name: Enable ansible.nusantara.id virtual host
      ansible.builtin.file:
        src: /etc/nginx/sites-available/ansible.nusantara.id.conf
        dest: /etc/nginx/sites-enabled/ansible.nusantara.id.conf
        state: link
      notify: Reload nginx

  handlers:
    - name: Reload nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
...
```

Jalankan dua kali untuk memverifikasi idempotensi:

```bash
ansible-playbook -i /opt/ansible/inventory.ini --syntax-check /opt/ansible/02-web.yaml
ansible-playbook -i /opt/ansible/inventory.ini /opt/ansible/02-web.yaml
ansible-playbook -i /opt/ansible/inventory.ini /opt/ansible/02-web.yaml
```


---

## J. Verifikasi & Validasi

1. **Bukti Idempotensi:** Kedua pedoman melaporkan `changed=0 failed=0` pada putaran kedua.
2. **Verifikasi `user1`..`user10` di `web-02`:**
   ```bash
   ansible -i /opt/ansible/inventory.ini web -m ansible.builtin.shell \
     -a "getent passwd user1 user5 user10 && ls -ld /home/user1 /home/user10"
   ```
   Uji login kata sandi (`Skill39!`) untuk `user1` di `web-02` (mis., `su - user1` atau `ssh user1@web-02.nusantara.id`).
3. **Verifikasi Respon Nginx & Vhost:**
   ```bash
   curl -s http://ansible.nusantara.id/
   # Diharapkan: Halo dari ansible.nusantara.id
   ```
   *(Jika `ansible.nusantara.id` belum ada di DNS, uji dengan `curl -H "Host: ansible.nusantara.id" http://web-02.nusantara.id/`.)*

---

## K. Injeksi Kegagalan

1. **Kesalahan 1 — Kesalahan Indentasi Tab YAML:**
   Masukkan tab literal sebelum `state: present` di `01-users.yaml` dan jalankan `--syntax-check`. Perhatikan `ERROR! We were unable to read either as JSON nor YAML ... found character '\t' that cannot start any token`. Perbaiki dengan spasi.
2. **Kesalahan 2 — Mode Oktal Tanpa Kutipan (`mode: 0644` vs `mode: '0644'`):**
   Perhatikan bagaimana YAML 1.1 mengonversi `0644` yang tidak diberi tanda kutip menjadi bilangan bulat `420` (yang kebetulan sama dengan `0o644`, sedangkan `0755` menjadi `493`, dan `0800` gagal). Selalu kutip mode sebagai `'0644'`.
3. **Kesalahan 3 — Sintaks Nginx Rusak di `02-web.yaml`:**
   Hilangkan titik koma `;` di blok Nginx `content: |` dan jalankan playbook. Amati pengendali `Reload nginx` yang gagal dengan kesalahan `nginx -t`; perbaiki titik koma dan jalankan kembali.

---

## L. Pemecahan Masalah

### Metode Diagnostik Rekayasa 10 Langkah Terstruktur
1. **Tentukan Gejala:** Kegagalan autentikasi SSH, kesalahan sintaksis YAML, juru bahasa Python hilang, atau jumlah `changed` yang tidak idempoten.
2. **Uji SSH Mentah:** `ssh -v root@web-02.nusantara.id true`.
3. **Uji Ping yang Mungkin:** `ansible -i /opt/ansible/inventory.ini all -m ansible.builtin.ping -vvv`.
4. **Periksa Sintaks YAML:** `ansible-playbook --syntax-check <playbook>.yaml`.
5. **Perbedaan Jalankan Kering:** `ansible-playbook --check --diff <playbook>.yaml`.
6. **Periksa Python3 pada Target:** `ssh root@web-02.nusantara.id which python3`.
7. **Periksa Idempotensi:** Jalankan kembali dengan `-v` untuk melihat *tugas mana* yang dilaporkan `changed`.
8. **Periksa Log Layanan Terkelola:** `ssh root@web-02.nusantara.id journalctl -u nginx -n 30`.
9. **Verifikasi Eksekusi Handler:** Konfirmasikan nama `notify:` cocok dengan karakter demi karakter `handlers: - name:`.
10. **Verifikasi DNS / Header Host:** `curl -i http://ansible.nusantara.id/`.

### Mode Kegagalan Umum
| Kesalahan | Akar Penyebab | Resolusi |
| :--- | :--- | :--- |
| `Permission denied (publickey,password)` | `ssh-copy-id` tidak berjalan atau salah `ansible_user` | Jalankan `ssh-copy-id` dan verifikasi `inventory.ini` |
| `ERROR! Syntax Error while loading YAML` | Indentasi tab, spasi hilang setelah `:`, atau `:` / `!` | Perbaiki spasi dan string kutipan |
| `01-users.yaml` melaporkan `changed=10` setiap kali dijalankan | Garam acak di `password_hash` dengan `update_password: always` | Gunakan `update_password: on_create` dan garam tetap |

---

## M. Periksa Pengetahuan

1. *(Level 1 — Ingat)* Mengapa Ansible tidak memerlukan daemon agen yang berjalan di `web-02.nusantara.id`?
2. *(Level 2 — Pemahaman)* Jelaskan perbedaan antara skalar blok YAML `|` (literal) dan `>` (dilipat), dan mengapa `|` digunakan untuk blok konfigurasi Nginx.
3. *(Level 3 — Aplikasi)* Tulis cuplikan tugas `ansible.builtin.user` idempoten yang membuat `user1`..`user10` dengan `/bin/bash`, direktori home, dan hash kata sandi SHA-512.
4. *(Level 4 — Analisis)* Buku pedoman menetapkan `country: NO` (tanpa tanda kutip) dan `mode: 0644` (tanpa tanda kutip). Jelaskan apa yang sebenarnya diteruskan YAML 1.1 ke Ansible untuk kedua nilai tersebut.
5. *(Level 5 — Sintesis)* Mengapa `01-users.yaml` melaporkan `changed=10` pada setiap proses sebelum menambahkan `update_password: on_create` atau garam tetap, dan bagaimana `update_password: on_create` mengubah perilaku jika pengguna sudah ada dengan kata sandi yang berbeda?

---

## N. Tantangan Praktis

Perluas `/opt/ansible/02-web.yaml` (tanpa merusak idempotensi) ke:
1. Validasi konfigurasi Nginx **sebelum** memuat ulang dengan menjalankan `nginx -t` atau menggunakan `validate` / pemeriksaan `command`.
2. Nonaktifkan `/etc/nginx/sites-enabled/default` (`state: absent`, beri tahu `Reload nginx`).
3. Verifikasi bahwa menjalankan playbook yang diperbarui dua kali menghasilkan `changed=0` pada putaran kedua dan `curl -s http://ansible.nusantara.id/` mengembalikan `"Hello from ansible.nusantara.id"`.

---

## O. Kriteria Penerimaan

- [ ] SSH tanpa kata sandi berfungsi dari `int-mail.nusantara.id` hingga `web-02.nusantara.id` (`ansible all -m ansible.builtin.ping` mengembalikan `SUCCESS`).
- [ ] `/opt/ansible/inventory.ini` mendefinisikan `web-02.nusantara.id`.
- [ ] `/opt/ansible/01-users.yaml` melewati `--syntax-check`, membuat `user1`..`user10` dengan direktori home dan hash `Skill39!`, dan melaporkan `changed=0` pada proses kedua.
- [ ] `/opt/ansible/02-web.yaml` melewati `--syntax-check`, menginstal/mengaktifkan Nginx di `web-02`, menyajikan `"Hello from ansible.nusantara.id"` di `ansible.nusantara.id`, dan melaporkan `changed=0` saat dijalankan kedua kali.
- [ ] `curl -s http://ansible.nusantara.id/` mengembalikan `Hello from ansible.nusantara.id`.

---

## P. Bacaan Lebih Lanjut

- **Spesifikasi YAML 1.2:** [https://yaml.org/spec/1.2.2/](https://yaml.org/spec/1.2.2/)
- **Dokumentasi Resmi yang Mungkin:** *Sintaks YAML, Modul Pengguna, Modul Apt, Modul Layanan* — [https://docs.ansible.com/ansible/latest/](https://docs.ansible.com/ansible/latest/)
- **Halaman Manual Debian 12:** `man 1 ssh-keygen`, `man 1 ssh-copy-id`, `man 1 ansible-playbook`
