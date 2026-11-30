---
i18n:
  source: subjects/automation/g2-ansible-and-config-mgmt.md
  source_hash: cb73ce79f968
  status: translated
---

# G2: Manajemen Konfigurasi, Otomasi Idempoten, dan Ansible

**Domain:** G — Otomasi Infrastruktur & Manajemen Konfigurasi  
**Status:** Complete  
**Prasyarat:** Otomasi shell (`g1`), administrasi sistem (`c1`), otentikasi kunci SSH.

---

## 1. Tantangan Rekayasa: Orkestrasi Armada Server secara Idempoten

Dalam operasi infrastruktur perusahaan, mengelola server melalui perintah SSH manual atau skrip bash kustom tidak dapat dipertahankan saat skala bertambah. Saat mengelola 50 atau 500 server, skrip shell imperatif mengalami masalah non-idempoten: menjalankan skrip sekali mungkin berhasil mengonfigurasi Nginx, tetapi menjalankannya untuk kedua kali dapat merusak konfigurasi, menambahkan baris duplikat ke dalam file, atau me-restart daemon produksi yang sebenarnya tidak perlu, sehingga memicu downtime.

**Manajemen Konfigurasi** memecahkan masalah ini dengan menegakkan **idempotensi deklaratif**. Alih-alih mendeskripsikan *bagaimana* cara menjalankan serangkaian langkah, para engineer mendeklarasikan *kondisi akhir yang diinginkan* (desired end-state) dari sistem:
- "Paket `nginx` harus terinstal pada versi `latest`."
- "File `/etc/nginx/nginx.conf` harus cocok dengan template `nginx.conf.j2`."
- "Layanan `nginx` harus dalam status `running` dan `enabled`."

Jika sistem sudah cocok dengan kondisi yang dideklarasikan, Ansible tidak akan melakukan perubahan apa pun (`ok`). Jika konfigurasi sistem mengalami pergeseran (drift), Ansible hanya melakukan modifikasi tepat yang diperlukan (`changed`).

Misi operasional kita dalam modul ini:
- Membangun control node manajemen Ansible pada server Debian 12 di `10.0.1.10`.
- Membangun inventaris YAML tingkat produksi yang mendefinisikan grup server internal (`[webservers]`, `[mailservers]`, `[firewalls]`).
- Mengonfigurasi parameter runtime Ansible di `ansible.cfg` (SSH pipelining, host key checking, eskalasi hak istimewa).
- Menulis playbook produksi idempoten yang mengorkestrasi konfigurasi reverse proxy Nginx dengan templating Jinja2, handlers, dan pengerasan keamanan.
- Mengeksekusi playbook dengan pemeriksaan sintaks dry-run dan verifikasi perubahan status secara real-time.
- Menyuntikkan kesalahan pada konfigurasi Ansible seperti bug sintaks, notifikasi handler yang hilang, dan kegagalan hak istimewa, mendiagnosisnya, dan memperbaikinya.

---

## 2. Langkah 1: Menginstal Ansible dan Dependensi Inti

Masuk ke server kontrol `10.0.1.10` dan instal Ansible:

```bash
sudo apt-get update && sudo apt-get install -y ansible python3-yaml python3-jinja2 openssh-client
```

### Memahami paket-paket yang diinstal

- `ansible`: Engine manajemen konfigurasi tanpa agen (agentless) yang berkomunikasi melalui SSH standar menggunakan Python pada node target.
- `python3-yaml`: Parser YAML berkinerja tinggi yang diperlukan untuk mengompilasi playbook Ansible.
- `python3-jinja2`: Engine template yang digunakan oleh Ansible untuk me-render file konfigurasi dinamis dari variabel.
- `openssh-client`: Menyediakan protokol transport `ssh`, `scp`, dan `sftp` yang digunakan oleh plugin koneksi Ansible.

Verifikasi versi Ansible yang terinstal dan runtime Python:

```bash
ansible --version
```

---

## 3. Langkah 2: Mengonfigurasi Lingkungan Kontrol Ansible (ansible.cfg)

Perilaku Ansible diatur oleh file `ansible.cfg`. Buat ruang kerja proyek khusus di `/etc/ansible`:

```bash
sudo mkdir -p /etc/ansible && cd /etc/ansible
```

Buat file `/etc/ansible/ansible.cfg`:

```bash
sudo nano /etc/ansible/ansible.cfg
```

Masukkan konfigurasi produksi berikut ke dalam file:

```ini
[defaults]
inventory          = /etc/ansible/hosts.yaml
remote_user        = deployer
private_key_file   = /home/deployer/.ssh/id_ed25519
host_key_checking  = False
retry_files_enabled = False
stdout_callback    = yaml
bin_ansible_callbacks = True
forks              = 10
timeout            = 30

[privilege_escalation]
become             = True
become_method      = sudo
become_user        = root
become_ask_pass    = False

[ssh_connection]
pipelining         = True
control_path       = /tmp/ansible-ssh-%%h-%%p-%%r
ssh_args           = -o ControlMaster=auto -o ControlPersist=60s -o PreferredAuthentications=publickey
```

### Memahami konfigurasi yang baru saja dibuat baris demi baris

- `inventory = /etc/ansible/hosts.yaml`: Menentukan path default ke definisi inventaris.
- `remote_user = deployer`: Username SSH yang digunakan Ansible untuk terhubung ke node target.
- `host_key_checking = False`: Menekan prompt SSH interaktif "Host key authenticity cannot be established" selama provisi armada otomatis.
- `stdout_callback = yaml`: Memformat output eksekusi terminal sebagai YAML terstruktur yang mudah dibaca daripada string JSON yang padat.
- `forks = 10`: Membatasi koneksi host bersamaan hingga 10 node secara paralel, mengoptimalkan pemanfaatan CPU dan jaringan pada node kontrol.
- `[privilege_escalation]`:
  - `become = True`: Secara otomatis mengaktifkan eskalasi hak istimewa (sudo) untuk tugas yang memerlukan hak administratif.
  - `become_user = root`: Pengguna target tempat hak istimewa dinaikkan.
  - `become_ask_pass = False`: Memerlukan aturan sudoers tanpa kata sandi (`NOPASSWD`) pada node target.
- `[ssh_connection]`:
  - `pipelining = True`: Menggunakan kembali koneksi SSH yang ada untuk mengalirkan perintah eksekusi Python langsung ke interpreter Python jarak jauh tanpa menyalin file skrip perantara ke `/tmp`. Mempercepat eksekusi playbook secara drastis hingga 300%.
  - `ControlMaster=auto` dan `ControlPersist=60s`: Menjaga socket multiplexing master OpenSSH tetap terbuka selama 60 detik setelah tugas selesai, menghindari handshake TCP/SSH berulang kali.

---

## 4. Langkah 3: Mendefinisikan Inventaris Produksi (/etc/ansible/hosts.yaml)

Buat inventaris YAML terstruktur yang memetakan seluruh topologi jaringan perusahaan:

```bash
sudo nano /etc/ansible/hosts.yaml
```

Masukkan konfigurasi ini ke dalam file:

```yaml
all:
  children:
    infrastructure:
      hosts:
        firewall:
          ansible_host: 10.0.1.254
        dns-server:
          ansible_host: 10.0.1.10
    web_tier:
      hosts:
        web-lb:
          ansible_host: 10.0.2.10
          http_port: 80
          https_port: 443
        web-01:
          ansible_host: 10.0.2.11
          backend_port: 8080
        web-02:
          ansible_host: 10.0.2.12
          backend_port: 8080
    mail_tier:
      hosts:
        int-mail:
          ansible_host: 10.0.1.10
  vars:
    domain_name: nusantara.id
    ntp_server: 10.0.1.10
    ansible_python_interpreter: /usr/bin/python3
```

### Memahami konfigurasi yang baru saja dibuat baris demi baris

- `all.children`: Mendefinisikan pengelompokan host secara hierarkis.
- `ansible_host`: Alamat IP sebenarnya atau hostname teresolusi yang dihubungi Ansible melalui SSH.
- `vars`: Variabel tingkat grup yang diwarisi oleh setiap node di bawah `all`.
  - `ansible_python_interpreter: /usr/bin/python3`: Memaksa Ansible menggunakan Python 3 pada node Debian modern, mencegah keterlambatan penemuan (discovery delays).

Validasi sintaks inventaris:

```bash
ansible-inventory --list -y
```

Uji keterjangkauan jaringan di semua host menggunakan modul Ansible `ping`:

```bash
ansible web_tier -m ping
```

---

## 5. Langkah 4: Menulis Playbook Nginx yang Idempoten (/etc/ansible/playbooks/site-web.yaml)

Buat direktori playbook modular:

```bash
sudo mkdir -p /etc/ansible/playbooks /etc/ansible/templates
```

Buat template Jinja2 `/etc/ansible/templates/nginx.conf.j2`:

```bash
sudo tee /etc/ansible/templates/nginx.conf.j2 << 'EOF' > /dev/null
# Managed by Ansible - DO NOT EDIT MANUALLY
user www-data;
worker_processes auto;
pid /run/nginx.pid;

events {
    worker_connections 1024;
}

http {
    include /etc/nginx/mime.types;
    default_type application/octet-stream;

    server {
        listen {{ http_port | default(80) }} default_server;
        server_name {{ domain_name }};

        location / {
            root /var/www/html;
            index index.html;
        }
    }
}
EOF
```

Buat playbook `/etc/ansible/playbooks/site-web.yaml`:

```bash
sudo nano /etc/ansible/playbooks/site-web.yaml
```

Masukkan playbook berikut ke dalam file:

```yaml
---
- name: Deploy and Harden Nginx Web Server Tier
  hosts: web-lb
  gather_facts: yes
  become: yes

  vars:
    doc_root: /var/www/html
    web_message: "Production Web Cluster - Managed by Ansible"

  tasks:
    - name: Install Nginx web server package
      ansible.builtin.apt:
        name: nginx
        state: present
        update_cache: yes
        cache_valid_time: 3600

    - name: Deploy tailored Nginx configuration from template
      ansible.builtin.template:
        src: /etc/ansible/templates/nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        owner: root
        group: root
        mode: '0644'
        validate: 'nginx -t -c %s'
      notify: Reload Nginx Service

    - name: Ensure web document root exists
      ansible.builtin.file:
        path: "{{ doc_root }}"
        state: directory
        owner: www-data
        group: www-data
        mode: '0755'

    - name: Deploy production landing page
      ansible.builtin.copy:
        content: "<h1>{{ web_message }} on {{ inventory_hostname }}</h1>\n"
        dest: "{{ doc_root }}/index.html"
        owner: www-data
        group: www-data
        mode: '0644'

    - name: Ensure Nginx service is running and enabled on boot
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: yes

  handlers:
    - name: Reload Nginx Service
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

### Memahami konfigurasi yang baru saja dibuat baris demi baris

- `name`: Deskripsi yang dapat dibaca manusia yang dicetak selama eksekusi.
- `hosts: web-lb`: Mengidentifikasi grup target atau host spesifik dari `hosts.yaml`.
- `gather_facts: yes`: Menginstruksikan Ansible untuk mengkueri kernel jarak jauh dan atribut sistem operasi (alamat IP, memori, CPU, partisi disk) dan mengisi kamus `ansible_facts`.
- `tasks`: Daftar terurut dari deklarasi status yang idempoten.
- `ansible.builtin.apt`:
  - `name: nginx`: Paket yang akan diinstal.
  - `state: present`: Memastikan paket terinstal. Jika sudah terinstal, tidak ada tindakan yang diambil (`ok`).
  - `cache_valid_time: 3600`: Melewati `apt update` jika cache paket telah diperbarui dalam satu jam terakhir.
- `ansible.builtin.template`:
  - `src`: Path lokal ke template Jinja2 pada control node.
  - `dest`: Path jarak jauh pada node target.
  - `validate: 'nginx -t -c %s'`: **Direktif Keamanan Krusial:** Me-render template ke file sementara pada node target dan menjalankan perintah validasi tersebut. Jika Nginx mendeteksi kesalahan sintaks, Ansible segera menghentikan tugas dan membiarkan file `/etc/nginx/nginx.conf` produksi yang aktif tidak tersentuh!
  - `notify: Reload Nginx Service`: Memicu handler jika dan hanya jika file template dimodifikasi pada host target.
- `handlers`:
  - `name: Reload Nginx Service`: Handlers hanya berjalan **sekali** di bagian paling akhir dari eksekusi playbook, tidak peduli berapa banyak tugas yang mengirimkan notifikasi kepadanya. Hal ini mencegah reload layanan berulang kali yang tidak perlu.

---

## 6. Langkah 5: Memvalidasi Sintaks, Uji Dry-Run, dan Menerapkan Playbook

Validasi sintaks YAML playbook:

```bash
ansible-playbook --syntax-check /etc/ansible/playbooks/site-web.yaml
```

Jalankan mode check dry-run (`--check`) dengan inspeksi perbandingan (`--diff`):

```bash
ansible-playbook -C -D /etc/ansible/playbooks/site-web.yaml
```

- `-C` (`--check`): Mode dry-run. Mengkueri sistem target dan memprediksi perubahan tanpa mengubah disk atau layanan secara nyata.
- `-D` (`--diff`): Mencetak keluaran diff terpadu standar yang menunjukkan penambahan/penghapusan baris konfigurasi yang tepat untuk tugas template dan file.

Jalankan penerapan (deployment) nyata:

```bash
ansible-playbook /etc/ansible/playbooks/site-web.yaml
```

Output yang diharapkan:
```
PLAY [Deploy and Harden Nginx Web Server Tier] *********************************
TASK [Gathering Facts] *********************************************************
ok: [web-lb]
TASK [Install Nginx web server package] ****************************************
changed: [web-lb]
TASK [Deploy tailored Nginx configuration from template] ***********************
changed: [web-lb]
TASK [Ensure web document root exists] *****************************************
ok: [web-lb]
TASK [Deploy production landing page] ******************************************
changed: [web-lb]
TASK [Ensure Nginx service is running and enabled on boot] *********************
changed: [web-lb]
RUNNING HANDLER [Reload Nginx Service] *****************************************
changed: [web-lb]
PLAY RECAP *********************************************************************
web-lb                     : ok=6    changed=5    unreachable=0    failed=0
```

Sekarang jalankan kembali perintah yang sama persis:

```bash
ansible-playbook /etc/ansible/playbooks/site-web.yaml
```

Perhatikan rekapitulasi:
```
web-lb                     : ok=6    changed=0    unreachable=0    failed=0
```
`changed=0` membuktikan idempotensi deklaratif yang mutlak!

---

## 7. Langkah 6: Break It, Diagnose It, Fix It (Rekayasa Kegagalan)

---

### Skenario Kegagalan 1: Kesalahan Sintaks Template Jinja2 Menyebabkan Kegagalan Validasi

**Kesalahan yang Disuntikkan:**  
Seorang engineer membuat kesalahan sintaks dalam template:

```bash
sudo sed -i 's|worker_connections 1024;|worker_connections INVALID_NUMBER;|' /etc/ansible/templates/nginx.conf.j2
ansible-playbook /etc/ansible/playbooks/site-web.yaml
```

**Gejala yang Teramati:**  
Tugas gagal selama penerapan template:

```
TASK [Deploy tailored Nginx configuration from template] ***********************
fatal: [web-lb]: FAILED! => {"changed": false, "msg": "failed to validate: rc:1 error:nginx: [emerg] invalid number \"INVALID_NUMBER\" in /etc/nginx/.ansible_tmp...:7"}
```

**Prosedur Diagnostik:**  
1. Baca pesan kesalahan dengan saksama: Perhatikan bahwa kesalahan berhasil ditangkap oleh direktif `validate:` (`nginx -t -c`).
2. Periksa konfigurasi aktif pada `web-lb`:
   ```bash
   ansible web-lb -a "systemctl status nginx"
   ```
   Perhatikan bahwa Nginx masih berjalan lancar dengan konfigurasi valid sebelumnya! Template yang rusak ditolak sebelum merusak produksi.

**Solusi:**  
Perbaiki variabel template dalam `/etc/ansible/templates/nginx.conf.j2`:

```bash
sudo sed -i 's|INVALID_NUMBER|1024|' /etc/ansible/templates/nginx.conf.j2
ansible-playbook /etc/ansible/playbooks/site-web.yaml
```
Output: `changed=1`, handler berhasil memuat ulang konfigurasi.

---

### Skenario Kegagalan 2: Ketidakcocokan Nama Handler Mencegah Reload Layanan

**Kesalahan yang Disuntikkan:**  
Seorang engineer mengganti nama handler di `handlers:` menjadi `Restart Nginx` tetapi lupa memperbarui string `notify:` di tugas:

```bash
sudo sed -i 's|name: Reload Nginx Service|name: Restart Nginx|' /etc/ansible/playbooks/site-web.yaml
ansible-playbook --syntax-check /etc/ansible/playbooks/site-web.yaml
```

**Gejala yang Teramati:**  
Meskipun `--syntax-check` lolos, saat playbook dijalankan akan muncul pesan error fatal:

```
ERROR! The requested handler 'Reload Nginx Service' was not found in the main handlers
```

**Solusi:**  
Pastikan string `notify:` pada tugas cocok dengan `name:` pada handler secara persis karakter demi karakter.

---

## 8. Langkah 7: Tantangan Penguasaan Praktis & Kriteria Penerimaan

Tulis playbook pengerasan dasar komprehensif `/etc/ansible/playbooks/baseline-hardening.yaml` yang menargetkan semua node infrastruktur:

1. **Persyaratan:**
   - Menargetkan grup `all`.
   - Memastikan paket `chrony` terinstal dan berjalan.
   - Mengonfigurasi `/etc/chrony/chrony.conf` agar tersinkronisasi ke `10.0.1.10`.
   - Men-deploy `/etc/security/limits.d/99-ansible.conf` yang menyetel batas soft/hard `nofile` ke 65535.
   - Men-deploy `/etc/sysctl.d/99-hardening.conf` yang mengaktifkan `net.ipv4.ip_forward = 1`.
   - Memicu handler `Apply Sysctl` yang mengeksekusi `sysctl -p /etc/sysctl.d/99-hardening.conf` ketika file sysctl berubah.
   - Memvalidasi dengan `--syntax-check` dan lolos dengan status `failed=0`.

### Implementasi Playbook

```bash
sudo nano /etc/ansible/playbooks/baseline-hardening.yaml
```

Masukkan konfigurasi ini ke dalam file:

```yaml
---
- name: Infrastructure Fleet Baseline Hardening
  hosts: all
  become: yes

  tasks:
    - name: Install chrony time synchronization package
      ansible.builtin.apt:
        name: chrony
        state: present

    - name: Configure file descriptor limits
      ansible.builtin.copy:
        dest: /etc/security/limits.d/99-ansible.conf
        content: |
          * soft nofile 65535
          * hard nofile 65535
        owner: root
        group: root
        mode: '0644'

    - name: Configure kernel sysctl IP forwarding
      ansible.builtin.copy:
        dest: /etc/sysctl.d/99-hardening.conf
        content: |
          net.ipv4.ip_forward = 1
        owner: root
        group: root
        mode: '0644'
      notify: Apply Sysctl

  handlers:
    - name: Apply Sysctl
      ansible.builtin.command:
        cmd: sysctl -p /etc/sysctl.d/99-hardening.conf
```

Validasi sintaks:

```bash
ansible-playbook --syntax-check /etc/ansible/playbooks/baseline-hardening.yaml
```

Output yang diharapkan:
```
playbook: /etc/ansible/playbooks/baseline-hardening.yaml
```
Playbook otomasi baseline telah divalidasi dan siap untuk di-deploy ke seluruh armada server perusahaan.
