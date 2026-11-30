---
i18n:
  source: subjects/automation/g2-ansible-and-config-mgmt.md
  source_hash: 52c8dd18d9aa
  status: translated
---

# G2: Manajemen Kemungkinan dan Konfigurasi

## 1. Pendahuluan dan Definisi Masalah

### Apa Itu
**Ansible** adalah mesin **manajemen konfigurasi** dan **orkestrasi** berbasis push tanpa agen yang menyatukan node Linux/Unix/Windows/jaringan terkelola menuju keadaan yang diinginkan melalui SSH (atau WinRM/API) menggunakan modul Python dan buku pedoman YAML/Jinja2.

### Masalah Apa yang Dipecahkan
Mengelola konfigurasi armada melalui skrip Bash ad-hoc melalui SSH gagal dalam skala besar karena:
- **Non-idempotensi**: Menjalankan skrip dua kali akan menambahkan baris duplikat, memulai ulang layanan yang sehat jika tidak perlu, atau mogok pada pengguna/file yang sudah dibuat.
- **Penyimpangan konfigurasi**: Pengeditan manual atau kegagalan sebagian membuat server berada dalam kondisi tidak konsisten dan tidak terdokumentasi ("server kepingan salju").
- **Heterogenitas OS**: Debian/Ubuntu (`apt`, `/etc/netplan`) dan keluarga RHEL (`dnf`, `/etc/NetworkManager`) berbeda dalam nama paket, jalur, dan nama layanan.
- **Kurangnya inventaris terstruktur, templating, dan enkripsi rahasia**: Daftar host hardcoding dan kata sandi teks biasa dalam skrip shell rapuh dan tidak aman.

### Alternatif dan Rekayasa Trade-off: Deklaratif vs. Imperatif & Dorong vs. Tarik
| Alat | Model | Agen Diperlukan | Bahasa | Kasus Penggunaan Terbaik |
| :--- | :--- | :--- | :--- | :--- |
| **Hancurkan SSH** | Dorongan imperatif | **Tidak** (hanya SSH) | Pesta | Perintah ad-hoc satu kali, <20 baris, nol ketergantungan |
| **Mungkin** | Dorongan deklaratif/konvergen melalui SSH | **Tidak** (Python + SSH tepat sasaran) | YAML + Jinja2 (Modul Python) | Manajemen konfigurasi armada, bootstrap zero-day, orkestrasi multi-tingkat |
| **Boneka / Koki** | Tarikan deklaratif (master jajak pendapat agen ~30m) | **Ya** (Daemon agen Ruby) | Boneka DSL / Ruby | Penegakan penyimpangan berkelanjutan pada armada statis besar (10k+ node) |
| **SaltStack** | Bus ZeroMQ yang digerakkan oleh peristiwa (push/pull + SSH) | Biasanya (`salt-minion`) | YAML + Jinja2 (Python) | Otomatisasi reaktif berkecepatan tinggi & eksekusi jarak jauh dalam skala besar |
| **NixOS / Pengapian** | Pembuatan gambar/sistem deklaratif yang tidak dapat diubah | Dibangun ke dalam OS / initramfs | Nix/JSON | Infrastruktur yang tidak dapat diubah di mana mutasi runtime dilarang |

**Pengorbanan Utama**:
- **Bash vs. Ansible**: Bash bersifat *imperatif* ("jalankan `apt install` lalu `echo >> file`")—tidak memiliki pemeriksaan status, abstraksi OS, atau orkestrasi pengendali bawaan. Kemungkinannya adalah *konvergen* ("pastikan `nginx` diinstal dan `/etc/nginx/nginx.conf` cocok dengan templat ini; mulai ulang hanya jika diubah").
- **Push (Ansible) vs. Pull (Puppet/Chef)**: Push tidak memerlukan daemon target dan membuat orkestrasi multi-node (misalnya, drain LB → migrasi DB → upgrade aplikasi) menjadi sepele, namun berskala linear dengan fork node kontrol/koneksi SSH. Tarik skala ke 10.000+ node dengan mudah dan pulihkan drift secara otomatis setiap 30 menit, dengan biaya menjalankan agen dan server PKI.

---

## 2. Sejarah dan Terminologi

### Evolusi
- **CFEngine (1993)** memelopori *teori janji* dan manajemen konfigurasi konvergen.
- **Puppet (2005)** dan **Chef (2009)** mempopulerkan otomatisasi infrastruktur tetapi memerlukan agen yang gigih, infrastruktur PKI, dan DSL/Ruby khusus.
- **Ansible (2012)** dibuat oleh Michael DeHaan untuk menghilangkan agen dengan memanfaatkan OpenSSH dan Python yang ada di mana-mana, kemudian diakuisisi oleh Red Hat (2015) dan dipecah menjadi `ansible-core` (mesin + modul bawaan) dan komunitas **Koleksi** (paket meta `ansible`, Ansible 2.10+).

### Arsitektur Manajemen Konfigurasi
Ansible menyusun otomatisasi armada server berdasarkan deklarasi status deklaratif, transport tanpa agen (agentless), dan eksekusi idempoten:
- **Control Node**: Workstation administratif, bastion, atau CI runner yang mengeksekusi `ansible` atau `ansible-playbook`. Node ini memerlukan lingkungan mirip Unix dan Python, menyimpan playbook, vault secret, dan definisi inventaris.
- **Managed Node**: Host target yang dikonfigurasi oleh Ansible melalui OpenSSH standar (atau WinRM/PowerShell untuk Windows). Node terkelola tidak memerlukan daemon latar belakang yang persisten, proses agen, atau port pendengar terbuka di luar SSH standar.
- **Mesin Inventaris**: Representasi terstruktur dari target terkelola, pengelompokan host, hierarki bertingkat, dan variabel cakupan. Inventaris dapat berupa file statis (`INI` atau `YAML`) atau skrip dinamis yang menanyakan API cloud atau layanan direktori.
- **Subsistem Modul**: Unit eksekusi mandiri yang didorong ke host target sebagai skrip Python mandiri (`ansible.builtin.copy`, `ansible.builtin.systemd`, `ansible.builtin.template`). Modul dieksekusi pada target, mengeluarkan JSON terstruktur ke stdout, dan menghapus muatan kode sementaranya.
- **Tugas (Task)**: Pemanggilan tunggal sebuah modul dengan parameter konkret, secara opsional dilindungi oleh kondisi evaluasi (`when`), mekanisme iterasi (`loop`), atau pengikatan variabel keluaran (`register`).
- **Play dan Playbook**: Sebuah **Play** memetakan kelompok host inventaris tertentu ke urutan tugas, peran, dan konteks variabel. Sebuah **Playbook** adalah dokumen YAML yang berisi serangkaian satu atau beberapa play terurut yang mengorkestrasi alur kerja penerapan multi-tingkat.
- **Handler Reaktif**: Tugas kondisional yang dipicu secara eksklusif ketika tugas pengubah mendaftarkan transisi status (`changed`). Handler berjalan sekali di akhir play, mencegah pemuatan ulang layanan yang mubazir (misalnya, memberi tahu `Restart nginx` berkali-kali menghasilkan satu kali reload).
- **Penemuan Fakta (Facts Discovery)**: Metadata status sistem dinamis (`ansible_os_family`, `ansible_facts['interfaces']`, arsitektur, disk) yang dikumpulkan secara otomatis oleh modul `setup` sebelum eksekusi tugas, memungkinkan perilaku playbook adaptif di berbagai sistem operasi heterogen.
- **Peran dan Koleksi**: **Peran (Roles)** merangkum alur kerja tugas yang dapat digunakan kembali, handler, file, template, dan default variabel ke dalam pohon direktori standar. **Koleksi (Collections)** mewakili unit distribusi modular berversi (`namespace.collection`) yang menggabungkan peran, plugin, dan modul khusus lintas organisasi.
- **Idempotensi Matematis**: Prinsip formal $f(f(x)) = f(x)$. Menerapkan playbook berulang kali ke armada infrastruktur memastikan status terminal yang persis sama tanpa efek samping yang tidak diinginkan, menghasilkan laporan `changed=0` pada eksekusi bersih berikutnya.

---

## 3. Dasar-dasar

### 3.1 Serialisasi Data: YAML vs. JSON vs. TOML
- **Masalah**: Alat otomatisasi menukar pohon terstruktur (daftar, peta, boolean, bilangan bulat) antara manusia dan mesin. Ambiguitas tipe risiko format ramah-manusia; format yang ketat berisiko keterbacaan yang buruk.
- **Model Mental**: Format serialisasi mewakili pohon sintaksis abstrak (AST) yang sama dari peta, urutan, dan skalar, berbeda dalam cara eksplisitnya membatasi struktur (`{}`/`[]` vs. indentasi).

| Format | Karakteristik Sintaks | Komentar | Mengetik & Kesalahan | Peran Utama dalam Otomasi |
| :--- | :--- | :--- | :--- | :--- |
| **YAML 1.2** | Peka terhadap indentasi (hanya spasi, tidak pernah tab), daftar `- `, peta `key: value` | `#` | **YAML 1.1 "Masalah Norwegia"**: `NO`, `on`, `off` tanpa tanda kutip diurai sebagai boolean di parser lama; `1.10` sebagai float `1.1`—selalu mengutip string | Kemungkinan pedoman, inventaris, `group_vars`, manifes Kubernetes |
| **JSON** (RFC 8259) | Objek `{}` eksplisit, array `[]`, kunci/string tanda kutip ganda, tanpa koma | **Tidak ada** | Tipe yang tegas dan tidak ambigu (string, angka, bool, null, objek, array) | Modul stdout/stdin IPC, keluaran inventaris dinamis, API, `.tfstate` |
| **TOML v1.0.0** | `[tables]` seperti INI, `key = "val"` eksplisit, tanggal asli ISO-8601 | `#` | Tipe yang tidak ambigu, dapat dibaca manusia tanpa kerapuhan lekukan | Konfigurasi alat (`pyproject.toml`, Rust `Cargo.toml`) |

- **Contoh Minimal & Mode Kegagalan (Masalah Norwegia)**:
  ``` yaml
  country_code: NO # PyYAML (YAML 1.1) menguraikan ini sebagai boolean False!
  country_safe: "TIDAK" # String "TIDAK"
  file_mode: 0644 # Diurai sebagai oktal 420 -> desimal 420; gunakan string "0644"!
  ```

### 3.2 Templat Jinja2
- **Masalah**: File konfigurasi statis (`/etc/nginx/conf.d/app.conf`) tidak dapat beradaptasi di seluruh port `dev`/`prod`, nama host, atau daftar server backend dinamis.
- **Model Mental**: Jinja2 adalah **praprosesor pembuatan teks** yang dijalankan pada node kontrol *sebelum* file yang dihasilkan dikirimkan ke node terkelola.
- **Contoh & Dekonstruksi Minimal**:
  ```jinja2
  {# Dirender pada node kontrol ke /etc/haproxy/backends.cfg #}
  {% untuk host di grup['server web'] %}
  server {{ host }} {{ hostvars[host]['ansible_host'] }}:{{ http_port | default(8080) }} periksa
  {% akhir untuk %}
  ```
  - `{# ... #}` — Komentar dihapus seluruhnya dari keluaran.
  - `{% for ... %}` — Tag pernyataan yang mengontrol iterasi/kondisional (tidak ada keluarannya sendiri).
  - `{{ expr }}` — Tag ekspresi yang mengevaluasi variabel dan pemipaan (`|`) melalui filter (`default(8080)`, `lower`).
- **Mode Kegagalan**: Memulai nilai YAML dengan `{{` yang tidak diberi tanda kutip: `port: {{ app_port }}` menyebabkan kesalahan sintaksis YAML karena `{` memulai pemetaan sebaris YAML. Selalu mengutip: `port: "{{ app_port }}"`.

### 3.3 Teori dan Praktek Idempotensi
- **Masalah**: Skrip penting `echo "PermitRootLogin no" >> /etc/ssh/sshd_config` menambahkan baris duplikat pada setiap proses.
- **Model Mental**: Idempotensi ($f(f(x)) = f(x)$) artinya **cek dulu, mutasi hanya pada divergensi**.
- **Contoh Minimal (Contoh Tandingan Imperatif vs. Perbaikan Deklaratif)**:
  ``` yaml
  # BURUK (non-idempoten): selalu melaporkan 'berubah' dan bermutasi setiap kali dijalankan
  - nama: Tambahkan pengaturan SSH (anti-pola)
    ansible.builtin.shell: echo "PermitRootLogin no" >> /etc/ssh/sshd_config

# BAIK (idempoten): memeriksa garis, memodifikasi hanya jika tidak ada/berbeda
  - nama: Pastikan login root SSH dinonaktifkan
    kemungkinan.builtin.lineinfile:
      jalur: /etc/ssh/sshd_config
      ekspresi reguler: '^#?PermitRootLogin\s+'
      baris: 'IzinRootLogin no'
      validasi: '/usr/sbin/sshd -t -f %s'
    beri tahu: Mulai ulang sshd
  ```
- **Mode Kegagalan**: Menggunakan `command:`/`shell:` untuk probe baca-saja tanpa `changed_when: false` menyebabkan setiap playbook yang dijalankan melaporkan `changed > 0`, sehingga merusak gerbang idempotensi CI.

---

## 4. Arsitektur

```mermaid
flowchart TB
    subgraph Control["Control Node (ansible-playbook)"]
        CLI["CLI & Playbook Parser (YAML/Jinja2)"]
        INV["Inventory & Variable Merger"]
        PLUG["Plugins (Connection, Lookup, Filter, Callback)"]
        ZIP["AnsiballZ Module Bundler (Python zipapp)"]
    end

    subgraph Transport["SSH Transport (ControlPersist / SFTP / Pipelining)"]
        SSH["OpenSSH Client -> sshd"]
    end

    subgraph Managed["Managed Node (Target Host)"]
        TMP["~/.ansible/tmp/ansible-tmp-*/AnsiballZ_module.py"]
        PY["Target Python Interpreter (/usr/bin/python3)"]
        OS["OS State (systemd, /etc, apt/dnf, kernel)"]
    end

    CLI --> INV
    INV --> PLUG
    PLUG --> ZIP
    ZIP -->|"SSH/SFTP or stdin pipe"| SSH
    SSH -->|"Executes module"| TMP
    TMP --> PY
    PY -->|"Mutates & gathers state"| OS
    PY -->|"JSON stdout {changed, failed, msg, ...}"| SSH
    SSH -->|"Callback renders output"| CLI
```


### Aliran Kontrol vs. Aliran Data
1. Node kontrol mengurai inventaris dan buku pedoman, menggabungkan variabel berdasarkan prioritas, dan melakukan fork hingga proses pekerja `forks` (`5` default).
2. Untuk setiap tugas di setiap host, Ansible mengkompilasi modul + dependensi Python (`module_utils`) + parameter tugas ke dalam skrip Python yang mengekstraksi sendiri **AnsiballZ**.
3. Tanpa **SSH pipelining**, Ansible membuka saluran SSH ke `mkdir` direktori sementara, SFTP file AnsiballZ, mengeksekusinya melalui SSH, dan menghapus direktori sementara (3–4 bolak-balik per tugas). Dengan **pipelining**, Ansible menyalurkan skrip langsung ke `python3 -` melalui satu saluran SSH `exec`.
4. Modul memancarkan satu objek JSON pada `stdout` (`{"changed": true, "rc": 0, ...}`) dan keluar.

---

## 5. Mekanisme Internal

### 5.1 Siklus Hidup Eksekusi Permainan
1. **Resolusi Inventaris**: File INI/YAML statis + skrip/plugin inventaris dinamis digabungkan; `host_vars/` dan `group_vars/` dimuat.
2. **Pengumpulan Fakta (modul `setup`)**: Kecuali `gather_facts: false`, Ansible menjalankan `setup` terlebih dahulu, mengisi `ansible_facts` (OS, kernel, memori, NIC, disk).
3. **Lingkaran Tugas & Strategi**:
   - **`linear` (default)**: Semua host dalam batch menyelesaikan Tugas 1 sebelum host mana pun memulai Tugas 2.
   - **`free`**: Setiap host menjalankan tugas secepat mungkin tanpa menunggu rekan yang lebih lambat.
   - **`serial: N`**: Kumpulan host (misalnya `serial: 2` atau `serial: "20%"`) untuk peningkatan berkelanjutan tanpa waktu henti.
4. **Penanganan**: Tugas apa pun dengan `notify: Restart nginx` yang mengembalikan tanda `changed: true` `Restart nginx`. Penangan mengeksekusi **sekali** dalam urutan definisinya setelah semua `tasks:` selesai (atau segera jika `meta: flush_handlers` dipanggil). Jika tugas gagal, penangan akan dilewati kecuali `force_handlers: true`.
5. **Penanganan Kesalahan**:
   - Cermin `block:` / `rescue:` / `always:` `try`/`except`/`finally`.
   - `failed_when:` mengesampingkan kriteria kegagalan (misalnya, `grep` mengembalikan `1` untuk "tidak ditemukan").
   - `changed_when:` mengontrol status `changed` (misalnya, `changed_when: false` untuk probe `command` hanya-baca).

### 5.2 Kemungkinan Internal Vault
`ansible-vault` mengenkripsi file atau string sebaris (`!vault |`) menggunakan enkripsi simetris **AES-256-CTR** dengan derivasi kunci **PBKDF2-HMAC-SHA256** dan verifikasi integritas **HMAC-SHA256**. Saat runtime, node kontrol mendekripsi rahasia di memori sebelum merender templat Jinja2 atau merakit muatan AnsiballZ—tidak pernah menulis file vault yang didekripsi ke disk di node kontrol.

---

## 6. Ketergantungan

| simpul | Persyaratan | Mengapa Diperlukan |
| :--- | :--- | :--- |
| **Node Kontrol** | Python 3.10+ (`ansible-core`), `openssh-client`, `sshpass` (jika kata sandi autentikasi) | Menjalankan mesin Ansible, Jinja2, PyYAML, `cryptography` (Vault), dan memunculkan koneksi SSH. |
| **Node Terkelola (Linux)** | `sshd` (server OpenSSH), Python 3.x (`/usr/bin/python3`) | Menerima koneksi SSH dan mengeksekusi modul AnsiballZ Python (modul `raw` adalah satu-satunya pengecualian untuk bootstrap tanpa Python). |
| **Node Terkelola (Hak Istimewa)** | `sudo` (atau `su`/`doas`/`pkexec`) | Diperlukan ketika `become: true` meningkat dari pengguna SSH yang tidak memiliki hak istimewa ke `root`. |
| **Jaringan** | Keterjangkauan TCP/22 (SSH) dari Node Kontrol → Node Terkelola | Bidang kendali berbasis dorong; node yang dikelola tidak memerlukan akses keluar ke node kontrol. |

---

## 7. Antarmuka Baris Perintah (Referensi 13 Dimensi + Pedagogi 10 Bagian)

### 7.1 `ansible` (Ad-Hoc Runner) — Referensi Cepat 13 Dimensi

| Dimensi | Analisis |
| :--- | :--- |
| **1. Identitas biner** | `/usr/bin/ansible` (atau `~/.local/bin/ansible` melalui `pipx`); paket `ansible-core` / `ansible`. |
| **2. Tujuan & masalah terpecahkan** | Mengeksekusi satu modul ad-hoc di seluruh pola inventaris tanpa menulis buku pedoman. |
| **3. Tata bahasa sintaksis** | `ansible <host-pattern> [options]` |
| **4. Opsi & pengubah** | `-i <inventory>`, `-m <module>` (default `command`), `-a "<args>"`, `-b` / `--become`, `-K` (minta menjadi pass), `-k` (minta pass SSH), `-f <forks>`, `--check` (lari kering), `-o` (output satu baris). |
| **5. Masukan** | File/dir inventaris, `ansible.cfg`, argumen modul CLI, perintah SSH/Vault. |
| **6. Keluaran** | Status warna per host (`SUCCESS` hijau, `CHANGED` kuning, `FAILED` merah, `UNREACHABLE` merah tua) hingga `stdout`. |
| **7. Efek samping** | Mengeksekusi modul pada semua node terkelola yang cocok; mengubah status target kecuali `--check`. |
| **8. Izin** | Pengguna lokal memerlukan akses baca ke inventaris/kunci; pengguna jarak jauh membutuhkan SSH + `sudo` jika `-b`. |
| **9. Status keluar** | `0` semuanya berhasil; `2` satu atau lebih host gagal; `4` host yang tidak dapat dijangkau; `1`/`5` CLI/kesalahan parser. |
| **10. Verifikasi** | `ansible all -i inv.yml -m ping` membuktikan kesehatan juru bahasa SSH + Python di seluruh armada. |
| **11. Diagnosis kesalahan** | `UNREACHABLE` → SSH/DNS/firewall; `MODULE FAILURE` → Python tidak sesuai target atau batas waktu perintah kata sandi `sudo` habis. |
| **12. Penemuan** | `ansible --help`, `man ansible`, `ansible-doc <module>` (misalnya, `ansible-doc ansible.builtin.template`). |
| **13. Catatan distribusi** | Debian/Ubuntu `apt install ansible` sering tertinggal di hulu; `pipx install ansible-core` atau PPA resmi menyediakan rilis terkini. RHEL mengirimkan `ansible-core` di AppStream. |

### 7.2 `ansible-playbook`

#### Referensi Cepat 13 Dimensi
| Dimensi | Analisis |
| :--- | :--- |
| **1. Identitas biner** | `/usr/bin/ansible-playbook`; paket `ansible-core`. |
| **2. Tujuan & masalah terpecahkan** | Mengatur konvergensi status yang diinginkan multi-pemutaran dan multi-host dari file buku pedoman YAML. |
| **3. Tata bahasa sintaksis** | `ansible-playbook [options] playbook.yml [playbook2.yml ...]` |
| **4. Opsi & pengubah** | `-i <inv>`, `--check` (`-C` uji coba), `--diff` (`-D` perbedaan terpadu untuk perubahan file/templat), `--syntax-check`, `--list-tasks`, `--list-hosts`, `-l <limit>` (bagian dari host), `-t <tags>`, `--skip-tags <tags>`, `--start-at-task "<name>"`, `-e "k=v"` (vars tambahan), `--ask-vault-pass` / `--vault-password-file <file>`, `-v`/`-vvv`/`-vvvv` (debug SSH). |
| **5. Masukan** | Playbook YAML, peran, inventaris, `group_vars`/`host_vars`, `ansible.cfg`, rahasia brankas. |
| **6. Keluaran** | Putar rekap (`ok=N changed=N unreachable=N failed=N skipped=N rescued=N ignored=N`) ke `stdout`; peringatan/kesalahan pada `stderr`. |
| **7. Efek samping** | Menggabungkan node yang dikelola; membuat file sementara pada target selama eksekusi (dibersihkan secara otomatis). |
| **8. Izin** | Node kontrol membaca playbook/vault; hak istimewa jarak jauh dikendalikan oleh `become` / `become_user`. |
| **9. Status keluar** | `0` oke; kesalahan `1`; Tuan rumah `2` gagal; Host `3` tidak dapat dijangkau; kesalahan pengurai `4`; `5` opsi CLI buruk; `99` terputus (`SIGINT`). |
| **10. Verifikasi** | `ansible-playbook --syntax-check site.yml` → `ansible-playbook --check --diff site.yml` → jalankan dua kali dan tegaskan `changed=0` saat dijalankan kedua. |
| **11. Diagnosis kesalahan** | Jalankan dengan `-vvv` untuk memeriksa perintah SSH dan keluaran modul JSON yang tepat; gunakan `--step` untuk menyelesaikan tugas secara interaktif. |
| **12. Penemuan** | `man ansible-playbook`, `ansible-playbook --help`, `ansible-config dump --only-changed`. |
| **13. Catatan distribusi** | `ansible-core` 2.16+ memerlukan Python >= 3.10 pada node kontrol; node terkelola yang lebih lama (misalnya, RHEL 7 Python 2.7) memerlukan pencocokan `ansible-core <= 2.16` untuk dukungan target. |

#### Pedagogi Perintah 10 Bagian: `ansible-playbook`
- **SEBUAH. Masalah & Motivasi**: Ad-hoc `ansible` menjalankan satu modul dalam satu waktu. Penerapan multi-tingkat memerlukan pemutaran yang dipesan, variabel kondisional, templat Jinja2, penangan, dan diff run-run yang aman sebelum melakukan mutasi produksi.
- **B. Identitas Perintah**: `/usr/bin/ansible-playbook` (titik masuk Python dari `ansible-core`).
- **C. Tata Bahasa Sintaks**: `ansible-playbook -i <inventory> [options] <playbook.yml>`
- **D. Penjelasan Token demi Token**:
  ``` pesta
  ansible-playbook -i inventory/prod.yml -l server web -t nginx --check --diff site.yml
  ```
  - `-i inventory/prod.yml` — Memilih inventaris produksi (bukan `/etc/ansible/hosts` default).
  - `-l webservers` (`--limit`) — Membatasi eksekusi pada host di grup `webservers`.
  - `-t nginx` (`--tags`) — Hanya menjalankan tugas yang diberi tag `nginx` (dan `always`).
  - `--check` — Mode uji coba: modul melaporkan apa yang *akan* berubah tanpa mengubah status target.
  - `--diff` — Mencetak perbedaan baris demi baris terpadu untuk perubahan `template`/`copy`/`lineinfile`.
  - `site.yml` — File pedoman YAML tingkat atas.
- **E. Analisis Keputusan Teknik**: Menggabungkan `--check --diff -l <one_canary_host>` memungkinkan Anda melihat pratinjau perbedaan `/etc/` yang tepat pada satu kenari sebelum diluncurkan ke armada. Ingat `-e` vars tambahan menimpa semuanya jika Anda memerlukan penggantian satu kali.
- **F. Semantik Input/Output**: Membaca playbook YAML, `group_vars`/`host_vars`, dan mendekripsi rahasia Vault di memori; memancarkan status tugas (`ok`/`changed`/`skipping`/`failed`) dan `PLAY RECAP` ke `stdout`.
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi**:
  ``` pesta
  buku pedoman yang mungkin -i localhost, -c situs lokal.yml --syntax-check
  buku pedoman yang mungkin -i localhost, -c situs lokal.yml --check --diff
  ```
- **H. Variasi & Contoh Kontra**:
  - *Variasi*: pratinjau `--list-tasks --list-hosts` host dan tugas mana yang cocok dengan `-l` dan `-t` tanpa terhubung melalui SSH.
  - *Contoh tandingan*: Menjalankan `--check` di buku pedoman yang Tugas 2 bergantung pada `register: out` dari `command` di Tugas 1 gagal, karena `command` dilewati di `--check` kecuali `check_mode: false` disetel pada probe baca-saja.
- **SAYA. Verifikasi & Pemecahan Masalah**: Tingkatkan verbositas (`-v` → `-vvv` → `-vvvv`) untuk melihat muatan pengembalian modul JSON dan log debug OpenSSH mentah.
- **J. Penemuan & Transfer**: `man ansible-playbook`, `ansible-doc <module>`.

### 7.3 `ansible-vault`

#### Referensi Cepat 13 Dimensi
| Dimensi | Analisis |
| :--- | :--- |
| **1. Identitas biner** | `/usr/bin/ansible-vault`; paket `ansible-core`. |
| **2. Tujuan & masalah terpecahkan** | Mengenkripsi file YAML sensitif, variabel, atau file arbitrer yang disimpan sehingga rahasia dapat disimpan dengan aman ke Git. |
| **3. Tata bahasa sintaksis** | `ansible-vault <create\|decrypt\|edit\|view\|encrypt\|encrypt_string\|rekey> [options] [file...]` |
| **4. Opsi & pengubah** | `--vault-id label@prompt` atau `label@file`, `--vault-password-file <path>`, `--encrypt-vault-id <label>`, `--name <var>` (untuk `encrypt_string`), `--stdin-name <var>`. |
| **5. Masukan** | File plaintext/ciphertext atau `stdin` (`encrypt_string --stdin-name db_pass`), permintaan kata sandi atau file/skrip kata sandi. |
| **6. Keluaran** | Blok teks sandi `$ANSIBLE_VAULT;1.1;AES256` (atau skalar `!vault |` YAML untuk `encrypt_string`). |
| **7. Efek samping** | `encrypt`, `decrypt`, `rekey` menimpa file di tempatnya; `edit` mendekripsi ke file `mktemp` di `$TMPDIR` dengan izin `0600` dan mengenkripsi ulang saat keluar dari editor. |
| **8. Izin** | Izin baca/tulis file pada file target; file kata sandi brankas harus `0600` dan diabaikan. |
| **9. Status keluar** | `0` sukses; bukan nol jika kata sandi salah, kegagalan HMAC (teks sandi rusak), atau kesalahan I/O file. |
| **10. Verifikasi** | `head -n 1 secrets.yml` menunjukkan `$ANSIBLE_VAULT;1.1;AES256`; `ansible-vault view secrets.yml` mendekripsi ke `stdout` tanpa memodifikasi disk. |
| **11. Diagnosis kesalahan** | `Decryption failed (no vault secrets were found that could decrypt)` → label `--vault-password-file` hilang atau label `--vault-id` tidak cocok. |
| **12. Penemuan** | `man ansible-vault`, `ansible-vault --help`. |
| **13. Catatan distribusi** | Identik di seluruh keluarga Debian/Ubuntu dan RHEL; bergantung pada perpustakaan Python `cryptography`. |

#### Pedagogi Perintah 10 Bagian: `ansible-vault`
- **SEBUAH. Masalah & Motivasi**: Menerapkan kunci API teks biasa atau kata sandi DB ke Git akan memaparkannya kepada semua orang yang memiliki akses baca repo; menyimpannya di luar Git akan merusak reproduktifitas. `ansible-vault` mengenkripsi rahasia yang disimpan dengan AES-256-CTR + HMAC-SHA256.
- **B. Identitas Perintah**: `/usr/bin/ansible-vault` (`ansible-core`).
- **C. Tata Bahasa Sintaks**: `ansible-vault <subcommand> [--vault-id label@source] [options] [file]`
- **D. Penjelasan Token demi Token**:
  ``` pesta
  kemungkinan-vault encrypt_string --vault-id prod@~/.vault_prod --stdin-name 'db_password'
  ```
  - `encrypt_string` — Mengenkripsi nilai variabel tunggal (membiarkan kunci YAML dapat dibaca dalam perbedaan Git, tidak seperti `encrypt` seluruh file).
  - `--vault-id prod@~/.vault_prod` — Menggunakan file kata sandi `~/.vault_prod` dan menandai header ciphertext dengan ID vault `prod` (`$ANSIBLE_VAULT;1.2;AES256;prod`).
  - `--stdin-name 'db_password'` — Membaca rahasia dari `stdin` (sehingga tidak pernah muncul dalam riwayat shell atau `ps aux`) dan mengeluarkan kunci YAML `db_password: !vault | ...`.
- **E. Analisis Keputusan Rekayasa**: Lebih memilih `encrypt_string` (`!vault |` sebaris di dalam `vars.yml`) daripada mengenkripsi seluruh `vault.yml` bila Anda ingin `git diff` menampilkan *variabel* mana yang diubah tanpa memperlihatkan *nilainya*.
- **F. Semantik Input/Output**: Membaca rahasia dari `stdin` (atau prompt TTY); mengeluarkan blok YAML `!vault |` ke `stdout` tanpa mengubah file pada disk.
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi**:
  ``` pesta
  printf 'sangat rahasia' | kemungkinan-vault encrypt_string --vault-password-file <(echo 'masterpass') --stdin-name 'api_key'
  # Keluaran:
  # api_key: !vault |
  # $ANSIBLE_VAULT;1.1;AES256
  #313965...
  ```
- **H. Variasi & Contoh Kontra**:
  - *Variasi*: `ansible-vault rekey secrets.yml` memutar kata sandi enkripsi tanpa meninggalkan teks biasa pada disk.
  - *Contoh tandingan*: Meneruskan `--vault-password-file` di `encrypt_string 'secret'` di CLI menyebabkan kebocoran `'secret'` di `~/.bash_history` dan `/proc/<pid>/cmdline`. Selalu gunakan `--stdin-name`.
- **SAYA. Verifikasi & Pemecahan Masalah**: Jalankan `ansible-vault view file.yml` untuk memverifikasi dekripsi tanpa menyentuh mtime/ciphertext. Pada kesalahan `HMAC`, file terpotong atau rusak dalam resolusi konflik penggabungan Git.
- **J. Penemuan & Transfer**: `man ansible-vault`, `ansible-vault encrypt_string --help`.

---

## 8. Bahasa Konfigurasi

### 8.1 YAML + Jinja2 pada Level Karakter dan Semantik

| Token / Konstruksi | Mekanika Tingkat Karakter | Efek & Kesalahan Semantik |
| :--- | :--- | :--- |
| **Lekukan (`  `)** | **Ruang ASCII (`0x20`)** terdepan saja. Satu **Tab (`0x09`)** di mana pun dalam lekukan merupakan kesalahan sintaksis YAML yang fatal. | Mendefinisikan sarang orangtua-anak. Kunci saudara harus sejajar dengan kolom yang sama persis. Konvensi adalah 2 spasi. |
| **`- ` (Item urutan)** | Tanda hubung diikuti **setidaknya satu spasi** (`- item`). | Membuat elemen daftar/urutan YAML (misalnya, setiap `- name:` di bawah `tasks:`). `-item` tanpa spasi diuraikan sebagai string literal! |
| **`: ` (Pemisah pemetaan)** | Titik dua diikuti **spasi atau baris baru** (`key: value`). | Pisahkan kunci pemetaan dari nilai. `url: http://a:80` berfungsi karena `:` di `http:` tidak diikuti spasi; `msg: "Error: failed"` memerlukan tanda kutip karena `: ` di dalam nilai yang tidak diberi tanda kutip adalah kesalahan sintaksis! |
| **Masalah Norwegia (`NO`/`on`/`off`/`yes`)** | Skalar tanpa tanda kutip cocok dengan regex boolean YAML 1.1 (`y\|Y\|yes\|Yes\|YES\|n\|N\|no\|No\|NO\|true\|false\|on\|off`). | PyYAML mem-parsing `country: NO` sebagai boolean `False` dan `port: 0800` sebagai oktal/int yang tidak valid! Selalu kutip string (`"NO"`, `"0644"`). |
| **`{{ expr }}` (Jinja2 expr)** | Tanda kurung kurawal ganda dievaluasi oleh Jinja2 *setelah* penguraian YAML. | Jika nilai YAML *dimulai* dengan `{{`, YAML melihat `{` dan mencoba mengurai dikt gaya JSON sebaris! **Selalu mengutip**: `port: "{{ app_port }}"`. |
| **`{% stmt %}` (Jinja2 stmt)** | Tag kontrol kurung kurawal persen (`{% if %}`, `{% for %}`). | Digunakan di dalam template `.j2` atau skalar blok YAML multi-baris (`\|` mempertahankan baris baru, `>` melipat baris baru menjadi spasi). |

### 8.2 `ansible.cfg` (Format INI)
Diurai saat startup dalam urutan prioritas yang ketat:
1. `$ANSIBLE_CONFIG` (variabel lingkungan)
2. `./ansible.cfg` (direktori kerja saat ini — **diabaikan** jika direktori `0777` dapat ditulis oleh dunia demi keamanan!)
3.`~/.ansible.cfg`
4.`/etc/ansible/ansible.cfg`

```ini
[defaults]
inventory = ./inventory/hosts.yml
remote_user = deploy
host_key_checking = True
forks = 20
retry_files_enabled = False
interpreter_python = auto_silent

[privilege_escalation]
become = True
become_method = sudo

[ssh_connection]
pipelining = True
ssh_args = -o ControlMaster=auto -o ControlPersist=60s
```


### 8.3 Inventaris (INI vs. YAML) & `host_vars` / `group_vars`
Inventaris YAML sangat disukai untuk struktur kompleks (daftar, boolean, dikt):

```yaml
all:
  children:
    webservers:
      hosts:
        web01.example.com:
          ansible_host: 10.10.1.11
        web02.example.com:
          ansible_host: 10.10.1.12
      vars:
        http_port: 8080
```

Ansible secara otomatis memuat `group_vars/<group_name>.yml` dan `host_vars/<hostname>.yml` relatif terhadap direktori inventaris atau direktori playbook.

### 8.4 Prioritas Variabel (Terendah ke Tertinggi — Tingkatan Kunci)
1. Peran `defaults/main.yml` (terendah — dimaksudkan untuk diganti)
2. Inventaris `group_vars/all` → `group_vars/<group>` → `host_vars/<host>`
3. Buku pedoman `vars:` / `vars_files:`
4. Peran `vars/main.yml` (prioritas tinggi — konstanta peran internal)
5. Tugas `vars:` / `set_fact` / `register`
6. Vars ekstra `-e "key=val"` (**tertinggi** — selalu menang)

### 8.5 Alat Validasi
-`ansible-playbook --syntax-check site.yml`
- `ansible-inventory -i inventory/hosts.yml --list` (memverifikasi JSON inventaris gabungan)
- `ansible-lint` (menerapkan praktik terbaik, FQCN seperti `ansible.builtin.copy`, tidak ada penggunaan shell yang berisiko)

---

## 9. Instalasi dan Implementasi

### Pengaturan Node Kontrol (Manual & Transparan)
| Distribusi | Metode yang Direkomendasikan | Alternatif Paket OS |
| :--- | :--- | :--- |
| **Debian / Ubuntu** | `sudo apt install -y pipx && pipx install --include-deps ansible` | `sudo apt install -y ansible ansible-lint` |
| **RHEL / Rocky / Alma** | `sudo dnf install -y ansible-core` + `ansible-galaxy collection install ...` | `pipx install --include-deps ansible` |

### Persiapan Node Terkelola (Bootstrap Manual)

```bash
# On managed node (as root): create dedicated automation user with key-only SSH and sudo
useradd -m -s /bin/bash ansible
install -d -m 0700 -o ansible -g ansible /home/ansible/.ssh
# Copy control node's public key into /home/ansible/.ssh/authorized_keys (mode 0600)
echo 'ansible ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/ansible
chmod 0440 /etc/sudoers.d/ansible
visudo -c -f /etc/sudoers.d/ansible
```


---

## 10. Verifikasi dan Validasi

1. **Konektivitas & Verifikasi Python**: `ansible all -i inventory/hosts.yml -m ping`
2. **Sintaks & Serat**: `ansible-playbook --syntax-check site.yml && ansible-lint site.yml`
3. **Perbedaan Uji Coba**: `ansible-playbook -i inventory/hosts.yml site.yml --check --diff`
4. **Bukti Idempotensi**: Jalankan `ansible-playbook` dua kali berturut-turut; Rekap Putar putaran kedua **harus** melaporkan `changed=0` dan `failed=0`.
5. **Pengujian Molekul (Validasi Kontainer Efemeral/VM)**:
   `molecule test` mengotomatiskan: `dependency` → `syntax` → `create` (Docker/Podman/libvirt) → `converge` → `idempotence` (gagal otomatis jika konvergen kedua melaporkan `changed > 0`) → `verify` (Pernyataan yang Mungkin/Testinfra) → `destroy`.

---

## 11. Pemecahan masalah

### Metode Diagnostik Rekayasa Terstruktur 10 Langkah
1. **Verifikasi Konfigurasi Node Kontrol**: Jalankan `ansible-config dump --only-changed` untuk mengonfirmasi `ansible.cfg` mana yang aktif.
2. **Validasi Grafik Inventaris**: Jalankan `ansible-inventory --graph` dan `ansible-inventory --host <name>` untuk memverifikasi resolusi host dan variabel gabungan.
3. **Uji SSH Mentah**: Jalankan `ssh -vvv -i <key> user@host` di luar Kemungkinan untuk mengisolasi masalah jaringan, DNS, firewall, atau izin kunci.
4. **Periksa Verifikasi Kunci Host**: Bedakan `Host key verification failed` (sidik jari tidak diketahui/berubah) dari kegagalan autentikasi.
5. **Verifikasi Target Python**: Jalankan `ansible <host> -m raw -a "which python3"` jika modul gagal dengan `/bin/sh: python: not found`.
6. **Isolate Privilege Escalation**: Uji `ansible <host> -m command -a "id"` (tanpa `-b`) vs dengan `-b` untuk mengisolasi masalah `sudo` / `NOPASSWD` / `requiretty`.
7. **Meningkatkan Verbositas**: Jalankan `ansible-playbook -vvv` (argumen modul & pengembalian JSON) atau `-vvvv` (debug transport SSH lengkap).
8. **Periksa Prioritas Variabel**: Tambahkan tugas `ansible.builtin.debug: var=my_var` sementara untuk mengonfirmasi nilai waktu proses efektif.
9. **Periksa Peringatan Mode Periksa**: Tugas yang mendaftarkan variabel (`register: out`) melewatkan eksekusi dalam mode `--check`, menyebabkan tugas `when: out.stdout == ...` berikutnya gagal kecuali `check_mode: false` diatur pada probe baca-saja.
10. **Log Target Audit**: Periksa `/var/log/auth.log` (Debian) atau `/var/log/secure` (RHEL) dan `journalctl -u sshd` pada node yang dikelola.

### Mode Kegagalan Umum
| Gejala | Akar Penyebab | Perbaiki |
| :--- | :--- | :--- |
| `Ansible ignores ./ansible.cfg` | Direktori saat ini dapat ditulis oleh dunia (`chmod 777` atau `/tmp`), memicu perlindungan CVE-2019-14846 | `chmod o-w .` atau ekspor `ANSIBLE_CONFIG=/path/to/ansible.cfg` |
| `Shared connection to X closed` + `sudo: a terminal is required` | `pipelining = True` tidak kompatibel dengan `Defaults requiretty` di `/etc/sudoers` | Hapus `requiretty` dari `/etc/sudoers` atau setel `pipelining = False` |
| `The conditional check 'x.rc == 0' failed` dalam mode `--check` | Tugas `command` dilewati di `--check`, jadi `x.rc` tidak ditentukan | Tambahkan `check_mode: false` pada tugas penemuan hanya-baca, atau lindungi dengan `x.rc is defined` |
| `changed` dilaporkan pada setiap proses untuk `shell`/`command` | Modul imperatif tidak dapat mengetahui apakah status berubah | Ganti dengan modul asli, atau tambahkan `creates:` / `changed_when:` |

---

## 12. Keamanan

- **Lindungi Rahasia di Output & Log**: Setel `no_log: true` pada tugas apa pun yang menangani kata sandi, token, atau kunci pribadi sehingga Ansible menyunting argumen tugas dan stdout dari output terminal, syslog, dan plugin panggilan balik.
- **Hindari `host_key_checking = False` dalam Produksi**: Menonaktifkan verifikasi kunci host SSH membuat bidang kontrol terkena serangan Man-in-the-Middle (MitM). Isi terlebih dahulu `known_hosts` melalui `ssh-keyscan` atau SSH Certificate Authority (CA).
- **`become` dengan Hak Istimewa Terkecil**: Lebih memilih `become: true` di tingkat *tugas* atau *blok* dibandingkan secara global, dan membatasi perintah `sudoers` jika memungkinkan.
- **Disiplin Vault**: Jangan pernah memasukkan file `.vault_pass` ke Git; gunakan variabel rahasia bertopeng `chmod 0600` atau CI/CD.
- **Data Templat & `unsafe`**: Fakta jarak jauh yang tidak tepercaya atau masukan pengguna yang diteruskan ke Jinja2 harus diperlakukan dengan hati-hati; Kemungkinan membungkus keluaran modul dalam `AnsibleUnsafeText` untuk mencegah injeksi templat Jinja2 rekursif.

---

## 13. Rekayasa Lanjutan

- **Penyetelan Performa**:
  - Aktifkan `pipelining = True` dan SSH `ControlPersist=60s` (memotong runtime playbook sebesar 50–70%).
  - Sesuaikan `forks = 25..50` berdasarkan node kontrol CPU/RAM.
  - Aktifkan **Fact Caching** (`fact_caching = jsonfile` atau `redis` dengan `fact_caching_timeout = 3600`) dan atur `gather_facts: smart` untuk menghindari dijalankannya kembali `setup` di seluruh armada besar.
  - Pertimbangkan **Mitogen** (jika didukung) untuk menggantikan pemijahan proses Python per tugas dengan pekerja Python bercabang terus-menerus melalui SSH.
- **Tugas Asinkron (`async` & `poll`)**: Untuk operasi yang berjalan lama (migrasi DB, peningkatan OS) yang melebihi waktu tunggu idle SSH, jalankan `async: 3600` dan `poll: 15` (atau `poll: 0` + `async_status` nanti).
- **Plugin Inventaris Dinamis**: Ganti file host statis dengan plugin cloud/CMDB (`amazon.aws.aws_ec2`, `netbox.netbox.nb_inventory`) yang menanyakan API infrastruktur langsung dan mengelompokkan host secara dinamis berdasarkan tag/wilayah.

---

## 14. Laboratorium Praktek

### Lab G2.1: Peran Nginx Idempoten + Vault + Injeksi Kesalahan yang Disengaja

1. **Tujuan Pembelajaran**: Menulis buku pedoman Ansible yang idempoten dengan `group_vars`, templat Jinja2, penangan, dan Ansible Vault, lalu mendiagnosis kesalahan yang disengaja.
2. **Pengetahuan yang Diperlukan**: YAML, Jinja2, kunci SSH, systemd.
3. **Lingkungan yang Diperlukan**: Node kontrol dengan `ansible-core` + `ansible-lint`; 1–2 container/VM Ubuntu/Debian atau Rocky Linux dengan `sshd` dan `python3`.
4. **Topologi Sistem**:
   ```putri duyung
   diagram alur LR
       C["Control Node (buku pedoman yang memungkinkan)"] -->|"SSH TCP/22 (auth key)"| N1["web01 (10.20.0.11)"]
       C -->|"SSH TCP/22 (autentikasi kunci)"| N2["web02 (10.20.0.12)"]
   ```
5. **Rencana Pengalamatan & Penamaan**: Grup `webservers` (`web01`, `web02`).
6. **Kondisi Awal**: Otentikasi kunci SSH berfungsi untuk pengguna `ansible` dengan `sudo` tanpa kata sandi.
7. **Tugas**:
   - Buat `inventory/hosts.yml` dan `group_vars/webservers/vars.yml` + `group_vars/webservers/vault.yml` (dienkripsi dengan `ansible-vault`).
   - Tulis buku pedoman yang menginstal `nginx`, menyebarkan `/etc/nginx/conf.d/app.conf` melalui `ansible.builtin.template`, memberi tahu pengendali `Restart nginx`, dan memverifikasi HTTP 200 melalui `ansible.builtin.uri`.
   - Jalankan `ansible-lint` dan `ansible-playbook --check --diff`.
8. **Perilaku yang Diharapkan**: Proses pertama menyatu (`changed > 0`); laporan putaran kedua `changed=0`.
9. **Perintah Verifikasi**:
   ``` pesta
   situs lint yang memungkinkan.yml
   ansible-playbook -i inventory/hosts.yml site.yml --vault-password-file ~/.vault_pass
   ansible-playbook -i inventory/hosts.yml site.yml --vault-password-file ~/.vault_pass | grep 'berubah=0'
   ```
10. **Skenario Kegagalan (Injeksi Kesalahan yang Disengaja)**:
    - **Kesalahan A**: Tambahkan tugas `shell: echo "managed" >> /etc/motd` tanpa `changed_when` atau `lineinfile` → amati idempotensi yang rusak (`changed=1` setiap proses).
    - **Kesalahan B**: Tempatkan `{{ app_port }}` tanpa tanda kutip di awal nilai YAML → amati kesalahan sintaksis YAML.
    - **Kesalahan C**: Memasukkan sintaks nginx yang tidak valid ke dalam template `.j2` → amati kegagalan handler; tambahkan `validate: 'nginx -t -c %s'` atau `block/rescue` untuk mencegah gangguan lalu lintas langsung.
11. **Panduan Mengatasi Masalah Sistematis**: Gunakan `ansible-playbook -vvv`, `ansible-inventory --host web01`, dan `nginx -t` sesuai target.
12. **Pembersihan dan Pemulihan**: `rm -f ~/.vault_pass` dan menghancurkan wadah lab/VM.
13. **Eksperimen Lebih Lanjut**: Tambahkan `molecule init scenario` menggunakan driver Docker/Podman untuk mengotomatiskan pengujian idempotensi dan verifikasi.

---

## 15. Penilaian

| Tingkat | Soal/Tugas Kompetensi | Standar yang Diharapkan |
| :--- | :--- | :--- |
| **Tingkat 1 (Dasar)** | Jelaskan mengapa Ansible bersifat "tanpa agen" dan dua komponen apa yang *harus* masih ada di node yang dikelola Linux. | Menjelaskan arsitektur push-over-SSH; mengidentifikasi `sshd` dan Python 3 (kecuali untuk modul `raw`). |
| **Tingkat 2 (Praktisi)** | Tulis tugas yang menyebarkan templat dan memulai ulang `sshd` *hanya* ketika file berubah, memvalidasi sintaksis sebelum menimpa. | Menggunakan `ansible.builtin.template` dengan `validate: '/usr/sbin/sshd -t -f %s'` dan `notify: Restart sshd`. |
| **Tingkat 3 (Menengah)** | Jelaskan prioritas variabel antara `roles/foo/defaults/main.yml`, `group_vars/web.yml`, `roles/foo/vars/main.yml`, dan `-e`. | Pesanan yang benar: `defaults` < `group_vars` < `role vars` < `-e` (vars tambahan). |
| **Tingkat 4 (Lanjutan)** | Rancang pedoman pembaruan berkelanjutan tanpa waktu henti untuk 10 server web di belakang penyeimbang beban menggunakan `serial`, `pre_tasks`, `post_tasks`, dan `block/rescue`. | Menggunakan `serial: 2`, `delegate_to: localhost` (atau LB) untuk menguras/mengaktifkan kembali, dan `rescue` untuk mengembalikan kegagalan pemeriksaan kesehatan. |
| **Level 5 (Pakar)** | Diagnosis pedoman yang memerlukan waktu 12 menit di 200 host dan optimalkan tanpa mengubah keadaan yang diinginkan. | Mengaktifkan SSH `pipelining = True`, `ControlPersist`, meningkatkan `forks`, mengaktifkan cache fakta, dan mengganti loop modul per item dengan daftar paket massal. |

---

## 16. Referensi

1. **Dokumentasi yang Mungkin (`ansible-core`)** — https://docs.ansible.com/ansible/latest/
2. **Kemungkinan Prioritas Variabel & Kata Kunci Playbook** — https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_variables.html
3. **Dokumentasi Vault yang Mungkin** — https://docs.ansible.com/ansible/latest/vault_guide/index.html
4. **Dokumentasi Lint yang Mungkin** — https://ansible.readthedocs.io/projects/lint/
5. **Kerangka Pengujian Molekul** — https://ansible.readthedocs.io/projects/molecule/
6. **Spesifikasi YAML 1.2.2** — https://yaml.org/spec/1.2.2/
7. **Dokumentasi Perancang Templat Jinja2** — https://jinja.palletsprojects.com/
8. **Spesifikasi TOML v1.0.0** — https://toml.io/en/v1.0.0
