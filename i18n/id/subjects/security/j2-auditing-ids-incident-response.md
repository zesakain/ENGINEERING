---
i18n:
  source: subjects/security/j2-auditing-ids-incident-response.md
  source_hash: 78ae731c8b6b
  status: translated
---

# J2: Audit Keamanan, Deteksi Intrusi & Respons Insiden

**Domain**: J — Teknik Keamanan  
**Modul**: J2  
**Status**: Selesai  
**Prasyarat**: J1 (Arsitektur Keamanan & Pengerasan Sistem), Proses Linux/Model Syscall, Systemd & Journald, Jaringan TCP/IP  

---

## 1. Pendahuluan dan Definisi Masalah

### 1.1 Apa Itu Audit, IDS, dan Respons Insiden
**Audit Keamanan** adalah pencatatan peristiwa terkait keamanan di tingkat kernel (panggilan sistem, akses file, peningkatan hak istimewa, upaya autentikasi) ke jejak yang tidak dapat diubah atau tidak dapat dirusak. **Intrusion Detection Systems (IDS)** terus menganalisis lalu lintas jaringan (**NIDS**) atau telemetri host dan integritas file (**HIDS / FIM**) untuk mendeteksi pelanggaran kebijakan dan penyusupan aktif. **Incident Response (IR)** adalah siklus hidup rekayasa dan operasional terstruktur (**PICERL**) yang digunakan untuk membendung, memberantas, dan memulihkan insiden keamanan sambil menjaga bukti forensik dan memastikan integritas **Disaster Recovery (DR)**.

### 1.2 Masalah Terpecahkan dan Alasan Terjadinya
Kontrol preventif (firewall, patching, MAC) pasti menghadapi kerentanan zero-day, kesalahan konfigurasi, atau kredensial yang disusupi. Log aplikasi standar (`/var/log/syslog`, `journald`) kekurangan:
- **Atribusi tingkat panggilan sistem**: Mengetahui *yang mana* UID login asli (`auid`) yang mengeksekusi `execve()` bahkan setelah `sudo` atau `su` mengubah `uid` menjadi `0`.
- **Ketahanan terhadap kerusakan**: Penyerang lokal dengan akses root secara rutin memotong `/var/log/*` kecuali log dikirim secara real-time ke SIEM eksternal atau dilindungi oleh kontrol tambahan/kontrol yang tidak dapat diubah yang didukung kernel.
- **Disiplin Deteksi & Pemulihan**: Tanpa pedoman IR yang telah dibuat sebelumnya, pelestarian forensik (Urutan Volatilitas), dan cadangan air-gap/tidak dapat diubah, tim akan menghancurkan bukti-bukti yang mudah menguap selama reboot yang panik atau memulihkan cadangan yang terinfeksi ransomware.

### 1.3 Motivasi Sejarah dan Alternatifnya
Unix awal `syslog` (1980an) dirancang untuk debugging, menggunakan UDP/514 yang tidak diautentikasi tanpa skema terstruktur atau visibilitas syscall. Subsistem Audit Linux (`auditd`, diperkenalkan di Linux 2.6) menambahkan audit syscall kernel yang sesuai dengan CAPP/LSPP melalui Netlink. Saat ini, alternatif dan pelengkap meliputi:
- **Telemetri berbasis eBPF** (misalnya, Falco, Tetragon, Tracee): Overhead lebih rendah dibandingkan `auditd` pada tingkat syscall yang tinggi, dengan metadata yang mendukung container/Kubernetes.
- **EDR / XDR Terkelola**: Agen titik akhir komersial yang menggabungkan telemetri kernel, analisis perilaku, dan isolasi host otomatis.

---

## 2. Sejarah dan Terminologi

### 2.1 Evolusi dan Keputusan Desain Utama
- **1998 (Snort)**: Marty Roesch menciptakan Snort, membuat inspeksi paket berbasis tanda tangan untuk NIDS. **Suricata** (2009, OISF) kemudian memperkenalkan pemrosesan paket multi-thread dan penguraian protokol asli (HTTP, TLS, DNS).
- **2002 (RFC 3227)**: Menstandarkan *Urutan Volatilitas* untuk forensik digital—menangkap register/RAM sebelum disk/log.
- **2004 (Subsistem Audit Linux)**: Red Hat dan IBM mengimplementasikan `audit` di Linux 2.6, memisahkan operator audit kernel dari daemon ruang pengguna `auditd` melalui `NETLINK_AUDIT`.
- **2012 (NIST SP 800-61 Rev. 2)**: Mengkodifikasikan Panduan Penanganan Insiden Keamanan Komputer, yang diterapkan secara luas bersamaan dengan kerangka kerja **PICERL**.

### 2.2 Mekanisme Telemetri, Deteksi, dan Respons Insiden
Keamanan operasional bertumpu pada telemetri kernel yang tidak dapat diubah, inspeksi paket mendalam, dan prosedur siklus hidup yang disiplin:
- **Subsistem Audit Kernel (`auditd` & `auid`)**: Kernel Linux mencegat syscall yang kritis terhadap keamanan dan mengalirkan catatan audit melalui soket Netlink khusus (`NETLINK_AUDIT`) ke daemon userspace `auditd`. ID pengguna audit (`auid` atau `loginuid`, disimpan di `/proc/self/loginuid`) ditetapkan sekali oleh PAM saat login awal dan tetap tidak dapat diubah di seluruh transisi hak istimewa `sudo`, `su`, atau SUID berikutnya.
- **Security Information and Event Management (`SIEM`)**: Infrastruktur pengumpulan terpusat yang menyerap log yang berbeda (syslog, auditd, log akses web, cloud trail), menormalkan berbagai format ke dalam skema standar (seperti Elastic Common Schema), mengkorelasikan anomali lintas host, dan memberi peringatan kepada tim pertahanan.
- **Deteksi Intrusi Jaringan dan Host (`NIDS` & `HIDS`)**: Sistem yang bertahan terhadap lalu lintas berbahaya. Mesin NIDS (`Suricata`, `Snort`) memeriksa aliran paket langsung menggunakan mesin status protokol dan aturan tanda tangan; platform HIDS (`Wazuh`, `OSSEC`) memantau modifikasi log lokal, port terbuka, tanda tangan rootkit, dan status proses pada masing-masing node.
- **File Integrity Monitoring (`FIM`)**: Alat hashing kriptografi (`AIDE`) yang membuat snapshot konten file, kepemilikan, izin, dan atribut tambahan. Perbandingan rutin mendeteksi biner yang tidak sah, backdoor tersembunyi, atau konfigurasi yang diubah di seluruh direktori sistem.
- **Siklus Hidup Respons Insiden (`PICERL`)**: Kerangka kerja operasional standar untuk pelanggaran keamanan: **Preparation** (pengerasan, runbook, logging), **Identification** (deteksi, validasi cakupan), **Containment** (isolasi jaringan, penghentian proses), **Eradication** (penghapusan malware, remediasi kerentanan), **Recovery** (pemulihan bersih dari cadangan yang diketahui baik), dan **Lessons Learned** (analisis akar penyebab pasca-insiden).
- **Metrik Bencana (`RPO` & `RTO`)**: Batas pemulihan operasional kuantitatif. **Recovery Point Objective** mengukur durasi kehilangan data maksimum yang dapat diterima; **Recovery Time Objective** mengukur waktu henti maksimum yang dapat ditoleransi sebelum layanan harus beroperasi penuh.
- **Imutabilitas Write-Once-Read-Many (`WORM`)**: Konfigurasi penyimpanan perangkat keras atau cloud yang secara kriptografis mencegah modifikasi dan penghapusan dini log atau cadangan, melindungi bukti forensik dari perusakan oleh penyerang selama kompromi aktif.

---

## 3. Dasar-dasar

### 3.1 Model Identitas Audit Linux (`auid` vs `uid` vs `euid`)
Masalah mendasar dalam forensik Linux adalah **atribusi melintasi batas hak istimewa**. Ketika administrator masuk sebagai `ops` (`uid=1000`) dan menjalankan `sudo -i` atau mengeksploitasi biner SUID, proses `uid` dan `euid` keduanya menjadi `0` (`root`). Log standar hanya menunjukkan `root` mengeksekusi perintah—menyembunyikan *manusia* mana yang melakukannya.

Kernel Linux menyelesaikan masalah ini melalui **`auid` (Audit Login UID)** yang disimpan di `task_struct->loginuid` (`/proc/<pid>/loginuid`):
1. **Sebelum login**: Thread kernel dan daemon sistem yang dimulai oleh `systemd` memiliki `loginuid = 4294967295` (`(uid_t)-1`), yang ditampilkan oleh `ausearch` sebagai `unset`.
2. **Saat login**: `pam_loginuid.so` (dipanggil oleh `sshd`, `login`, `su`) menulis UID numerik pengguna yang mengautentikasi (misalnya, `1000`) ke `/proc/self/loginuid`. Dengan `CONFIG_AUDIT_LOGINUID_IMMUTABLE`, setelah disetel, **bahkan `root` tidak dapat mengubah `loginuid`** untuk proses tersebut atau turunannya.
3. **Di `fork()` / `execve()` / `sudo`**: Setiap proses turunan mewarisi `auid=1000`. Jadi, `ausearch` dapat membuktikan `auid=1000 (ops)` menjadi `uid=0 (root)` dan menjalankan `rm -rf /var/log/auth.log`.

### 3.2 Paradigma Deteksi IDS
1. **Berbasis Tanda Tangan**: Mencocokkan pola byte, kolom protokol, atau IOC (Indikator Kompromi) yang diketahui dengan positif palsu yang rendah namun tidak terpengaruh oleh serangan baru (misalnya, aturan Suricata ET Open).
2. **Berbasis Anomali / Perilaku**: Garis dasar lalu lintas normal atau urutan syscall dan peringatan tentang penyimpangan (positif palsu yang lebih tinggi, mendeteksi ancaman yang tidak diketahui).
3. **Berbasis Integritas (FIM)**: Membandingkan status sistem file saat ini (SHA-256/512, inode, mtime, konteks SELinux, ACL) dengan database kriptografi yang dikenal baik (`aide.db`).

### 3.3 Siklus Hidup Respons Insiden PICERL
1. **Persiapan**: Pengerasan, penerapan SIEM/audit, runbook IR, jump kit, pencadangan offline/tidak dapat diubah, paket DR yang diuji.
2. **Identifikasi**: Triase peringatan SIEM/IDS, korelasikan aliran `auid`/jaringan, konfirmasi positif benar vs positif palsu, nyatakan tingkat keparahan insiden.
3. **Penahanan**: *Jangka pendek* (host isolasi jaringan melalui `nftables`/VLAN/grup keamanan, jeda, bukan matikan untuk menghemat RAM) dan *Jangka panjang* (bangun kembali staging yang bersih, cabut kunci yang disusupi).
4. **Pemberantasan**: Hapus malware, mekanisme persistensi (cron, unit systemd, kunci SSH, modul kernel), dan tambal akar penyebab kerentanan.
5. **Pemulihan**: Pulihkan dari cadangan bersih yang terverifikasi, putar semua kredensial/CA, pantau secara intensif untuk infeksi ulang.
6. **Pelajaran yang Dipetik**: Pemeriksaan mayat yang tidak bercela, memperbarui aturan deteksi, menutup kesenjangan arsitektur.

### 3.4 Urutan Volatilitas Forensik (RFC 3227)
Kumpulkan bukti dari **yang paling fluktuatif hingga yang paling tidak fluktuatif**:
1. Register CPU, cache
2. Tabel perutean, cache ARP, tabel proses, statistik kernel, **RAM (Memori)**
3. Sistem file sementara (`/tmp`, `/run`)
4. Disk/penyimpanan non-volatile (gambar blok mentah)
5. Data pencatatan & pemantauan jarak jauh (SIEM, NetFlow)
6. Konfigurasi fisik, topologi jaringan, media arsip

---

## 4. Arsitektur

### 4.1 Telemetri Keamanan, IDS & SIEM Pipeline

```mermaid
flowchart LR
    subgraph Host["Monitored Linux Host"]
        Kernel["Linux Kernel<br/>(Syscall Audit Hooks)"] -->|NETLINK_AUDIT| Auditd["auditd<br/>(/var/log/audit/audit.log)"]
        Auditd -->|audisp / plugin| Forwarder["Log Forwarder<br/>(rsyslog / Filebeat / Wazuh Agent)"]
        Journal["systemd-journald"] --> Forwarder
        AIDE["AIDE FIM<br/>(Scheduled Check)"] --> Forwarder
    end

    subgraph NetTap["Network Segment"]
        Switch["Switch SPAN / TAP"] -->|Mirrored Traffic| Suricata["Suricata NIDS<br/>(eve.json)"]
    end

    Forwarder -->|TLS 1.3 + mTLS<br/>RFC 5424| SIEM["Central SIEM / Wazuh Manager<br/>(Correlation & Alerting)"]
    Suricata -->|TLS / Beats| SIEM
    SIEM --> Analyst["SOC / IR Team<br/>(PICERL Playbooks)"]
```


### 4.2 Tanggung Jawab Komponen
- **Subsistem Audit Kernel**: Mencegat syscall saat masuk/keluar (`audit_syscall_entry`/`exit`) dan jam tangan sistem file (`fsnotify`), mengantri rekaman `audit_buffer` ke `kauditd`.
- **`auditd` & `audispd`**: Menerima frame Netlink, menulis log disk dengan kebijakan flush/disk-full yang dapat dikonfigurasi, dan mengirimkan peristiwa ke plugin (`syslog`, `af_unix` untuk Wazuh/SIEM).
- **Suricata (NIDS)**: Menangkap paket melalui `AF_PACKET` (zero-copy ring buffer) atau `DPDK`, mendekode protokol L3–L7, mengevaluasi aturan, dan memancarkan `eve.json` terstruktur.
- **Wazuh / OSSEC (HIDS)**: Menggabungkan analisis log, FIM (`syscheck`), deteksi rootkit, dan respons aktif di seluruh titik akhir.
- **AIDE (FIM)**: Biner mandiri yang meng-hash file terhadap DB dasar read-only.

---

## 5. Mekanisme Internal

### 5.1 Jalur Syscall Audit Kernel & Antrian Backlog
1. Ketika suatu proses memanggil syscall (misalnya, `execve(2)`, `openat(2)`), kernel memeriksa flag `TIF_SYSCALL_AUDIT` thread dan mencatat argumen entri di `audit_context`.
2. Pada **syscall exit** (ketika kode pengembalian `-EACCES`, `0`, dll., diketahui), kernel mengevaluasi daftar filter `exit` (`audit_filter_list`). Jika aturan cocok, `kauditd` mengeluarkan peristiwa multi-rekaman berkorelasi yang berbagi satu stempel waktu dan ID serial: `msg=audit(1700000000.123:456)` yang berisi rekaman `SYSCALL`, `EXECVE`, `CWD`, `PATH`, dan `PROCTITLE`.
3. **Backlog Queuing & Overflow Math**: Peristiwa kernel memasuki ring/antrian dalam memori (`audit_skb_queue`) berukuran `auditctl -b <buffers>` (seringkali defaultnya adalah `64` atau `320`—terlalu kecil untuk produksi!). Jika ledakan panggilan `execve` atau `openat` tiba pada rate $\lambda > \mu$ (rate `auditd` mengalirkan Netlink dan `fsync` ke disk), antrian akan terisi dalam $\Delta t \approx b / (\lambda - \mu)$detik. Setelah penuh, setiap kejadian berikutnya akan menambah penghitung **`lost`** dan memicu mode kegagalan (`-f 0` silent drop, peringatan `-f 1` `printk`, kepanikan kernel `-f 2`). Ukuran `-b 8192` atau `16384` menyerap lonjakan sementara sekaligus menjaga overhead memori hingga beberapa megabita.

### 5.2 Pelestarian Forensik & Rantai Pengawasan
- **Akuisisi Memori**: Sebelum mematikan host yang disusupi, ambil RAM menggunakan **LiME** (modul kernel Linux Memory Extractor) atau `/proc/kcore` (jika tersedia) ke tujuan eksternal/jaringan (`nc` atau USB forensik yang terpasang), untuk menghindari penulisan ke disk yang dicurigai.
- **Akuisisi Disk**: Gambar perangkat blok mentah (`dd if=/dev/vda of=/mnt/forensic/vda.img bs=4M status=progress conv=noerror,sync`) atau gunakan `dcfldd` untuk hashing inline. Hitung `sha256sum` segera dan catat dalam log Chain of Custody (siapa, kapan, sumber, hash).
- **Analisis**: Selalu pasang gambar forensik **read-only, noexec, noload** (`mount -o ro,noexec,nodev,noload /mnt/forensic/vda.img /mnt/analyze`) untuk mencegah pemutaran ulang jurnal mengubah stempel waktu.

### 5.3 Kekekalan Cadangan & Kesenjangan Udara (Aturan 3-2-1-1-0)
- **3** salinan data, **2** jenis media berbeda, **1** di luar lokasi, **1** **tidak dapat diubah/celah udara**, **0** kesalahan setelah verifikasi pemulihan.
- **Kekekalan**: Pada target lokal/NAS Linux, `chattr +i` (tidak dapat diubah) atau `chattr +a` (hanya tambahan) mencegah modifikasi bahkan oleh `root` kecuali jika `CAP_LINUX_IMMUTABLE` digunakan untuk membatalkan penyetelannya. Di penyimpanan cloud/objek, **S3 Object Lock (Mode Kepatuhan)** menerapkan WORM di bidang kontrol penyimpanan sehingga admin akun pun tidak dapat menghapus cadangan sebelum stempel waktu retensi.
- **Air-Gapping**: Model tarik cadangan (server cadangan mengambil dari produksi melalui kredensial khusus, *tidak pernah* mendorong dari produksi) + snapshot offline/dingin atau akun manajemen yang diisolasi secara logis.

---

## 6. Ketergantungan

| Komponen | Fasilitas OS/Kernel yang Dibutuhkan | Paket (Debian/Ubuntu vs keluarga RHEL) | Mengapa Diperlukan |
| :--- | :--- | :--- | :--- |
| **Audit Linux (`auditd`)** | `CONFIG_AUDIT`, `CONFIG_AUDITSYSCALL`, `CAP_AUDIT_CONTROL`, `CAP_AUDIT_WRITE` | `auditd`, `audispd-plugins` (Deb) / `audit` (RHEL) | Audit panggilan sistem/file kernel dan pengiriman acara Netlink. |
| **AIDE (FIM)** | Akses baca ke sistem file target, `libgcrypt`/`openssl` | `aide` (keduanya) | Dasar dan verifikasi integritas file kriptografi. |
| **Suricata (NIDS)** | `AF_PACKET`, `CAP_NET_RAW`, `CAP_NET_ADMIN` | `suricata` (keduanya / EPEL / OISF PPA) | Pengambilan paket multi-utas dan inspeksi protokol L7. |
| **Penerusan Rsyslog / SIEM** | `imuxsock` / `imjournal`, TLS (`libgnutls`/`openssl`) | `rsyslog`, `rsyslog-gnutls` (keduanya) | Pengiriman log RFC 5424 yang andal dan terenkripsi. |
| **Alat Forensik** | Header kernel (untuk LiME), `CAP_SYS_RAWIO` | `sleuthkit`, `dc3dd` / `coreutils` | Pencitraan disk, pembuatan garis waktu, dan verifikasi hash. |

---

## 7. Antarmuka Baris Perintah

Bagian 7.1–7.2 menyediakan **referensi cepat 13 dimensi** untuk `auditctl` dan `ausearch`. Bagian 7.3–7.4 menyediakan **Pedagogi Perintah 10 bagian lengkap** untuk kedua alat.

### 7.1 `auditctl` — Aturan Audit Kernel & Pengontrol Daemon (Referensi Cepat 13 Dimensi)

1. **Identitas biner**: `/usr/sbin/auditctl` (atau `/sbin/auditctl`) — dimiliki oleh `auditd` (Debian/Ubuntu) atau `audit` (keluarga RHEL).
2. **Tujuan & masalah terpecahkan**: Memuat, mencantumkan, dan menghapus aturan audit kernel secara dinamis, mengonfigurasi batas backlog, dan mengunci konfigurasi audit terhadap gangguan waktu proses.
3. **Tata bahasa sintaksis**:
   - Kontrol: `auditctl [-b backlog] [-f 0|1|2] [-e 0|1|2] [-r rate] [-D] [-l] [-s]`
   - Arloji file: `auditctl -w <path> -p <r|w|x|a> -k <key>`
   - Aturan panggilan sistem: `auditctl -a <list>,<action> [-F <field>=<value>] [-S <syscall>] [-k <key>]`
4. **Opsi & pengubah**:
   - `-l`: Daftar aturan audit kernel yang sedang dimuat.
   - `-s`: Menampilkan status audit kernel (status diaktifkan, PID, backlog, kejadian hilang).
   - `-D`: Hapus semua aturan yang dimuat saat ini.
   - `-R <file>`: Membaca aturan dari file (digunakan oleh `augenrules`).
   - `-b <n>`: Tetapkan buffer audit maksimal yang luar biasa (mis., `8192`).
   - `-f <0|1|2>`: Mode kegagalan (`0`=diam, `1`=printk, `2`=panik).
   - `-e <0|1|2>`: Aktifkan (`1`), nonaktifkan (`0`), atau **lock immutable (`2`)** hingga reboot.
   - `-k <key>`: Menandai peristiwa yang cocok dengan kunci string yang dapat dicari.
5. **Input**: Flag CLI atau file aturan (`-R /etc/audit/audit.rules`).
6. **Output**: `stdout` mencetak aturan (`-l`) atau status kernel (`-s`: `enabled 1`, `lost 0`, `backlog 0`). `stderr` melaporkan kesalahan sintaksis aturan, panggilan sistem yang tidak diketahui, atau pelanggaran kunci.
7. **Efek samping**: Segera mengubah status kernel `kauditd`; `-e 2` membuat aturan tidak dapat diubah hingga reboot berikutnya.
8. **Izin**: Membutuhkan `root` atau `CAP_AUDIT_CONTROL`.
9. **Status keluar**: `0` jika berhasil; `-1` (255) atau `1` pada sintaks yang tidak valid, izin ditolak, atau kunci yang tidak dapat diubah aktif.
10. **Verifikasi**: `sudo auditctl -l` dan `sudo auditctl -s` (konfirmasi `enabled 1` dan `lost 0`).
11. **Diagnosis kesalahan**:
    - `The audit system is in immutable mode, no rule changes allowed`: `-e 2` dimuat; harus reboot untuk mengubah aturan.
    - `Syscall name unknown`: Salah ketik di `-S` atau ketidakcocokan arsitektur (diperlukan `-F arch=b64`).
    - `Error sending enable request (Operation not permitted)`: `CAP_AUDIT_CONTROL` tidak ada (misalnya, kontainer yang tidak memiliki hak istimewa).
12. **Penemuan**: `auditctl -h`, `man 8 auditctl`, `man 7 audit.rules`.
13. **Catatan distribusi/versi**: Debian/Ubuntu modern dan RHEL menggunakan `augenrules` (`/etc/audit/rules.d/*.rules` -> `/etc/audit/audit.rules`) saat boot melalui `auditd.service`.

### 7.2 `ausearch` — Kueri Log Audit & Korelator Forensik (Referensi Cepat 13 Dimensi)

1. **Identitas biner**: `/usr/sbin/ausearch` (atau `/sbin/ausearch`) — dimiliki oleh `auditd` (Debian/Ubuntu) atau `audit` (keluarga RHEL).
2. **Tujuan & masalah terpecahkan**: Mengurai file `/var/log/audit/audit.log*` mentah, menghubungkan catatan multi-baris yang berbagi ID `audit(timestamp:serial)` yang sama, dan mendekode argumen/UID yang dikodekan hex ke dalam garis waktu forensik yang dapat dibaca manusia.
3. **Tata bahasa sintaksis**: `ausearch [OPTIONS]` (filter di-AND bersama-sama).
4. **Opsi & pengubah**:
   - `-k <key>`: Filter berdasarkan kunci aturan (mis., `-k priv_esc`).
   - `-m <msg_type>`: Filter menurut jenis rekaman (misalnya, `AVC`, `EXECVE`, `USER_LOGIN`, `SYSCALL`).
   - `-ua <auid>` / `-ui <uid>`: Filter berdasarkan Audit UID atau UID.
   - `-ts <time>` / `-te <time>`: Waktu mulai/berakhir (`recent` = 10 menit yang lalu, `today`, `checkpoint`, atau `MM/DD/YYYY HH:MM:SS`).
   - `-i`: Menafsirkan UID numerik, GID, syscall, dan `proctitle`/`PATH` yang dikodekan hex menjadi nama yang dapat dibaca manusia.
   - `-x <exe>`: Filter berdasarkan jalur yang dapat dieksekusi.
   - `--raw`: Menghasilkan rekaman mentah yang belum diformat (untuk disalurkan ke `aureport`).
5. **Input**: Membaca `/var/log/audit/audit.log` (dan memutar `.1`, `.2`) secara default, atau `-if <file>` untuk log forensik offline. `stdin` diterima dengan perpipaan `--input-logs` / `-i`.
6. **Output**: `stdout` mencetak peristiwa yang dikelompokkan yang dipisahkan oleh `----`. `stderr` melaporkan `<no matches>` ketika tidak ada peristiwa yang cocok.
7. **Efek samping**: Hanya baca (kecuali `--checkpoint <file>` digunakan untuk melacak peristiwa yang terakhir dibaca).
8. **Izin**: Membutuhkan `root` (atau grup `adm` jika dikonfigurasi dalam `auditd.conf` `log_group`) untuk membaca `/var/log/audit/audit.log` (`0600`/`0640`).
9. **Status keluar**: `0` jika ditemukan kecocokan; `1` jika `<no matches>` atau kesalahan.
10. **Verifikasi**: Periksa ulang `ausearch -m USER_LOGIN -i -ts today` dengan `last` / `journalctl -u sshd`.
11. **Diagnosis kesalahan**:
    - `<no matches>`: Filter sempit atau periksa `auditd` sedang berjalan dan masuk (`ls -lh /var/log/audit/`).
    - `Error opening /var/log/audit/audit.log (Permission denied)`: Jalankan dengan `sudo`.
12. **Penemuan**: `ausearch --help`, `man 8 ausearch`, `man 8 aureport`.
13. **Catatan Distribusi/versi**: Perilaku identik di seluruh Debian/Ubuntu dan keluarga RHEL; pasangkan dengan `aureport -au` / `aureport -x --summary` untuk ringkasan eksekutif.

---

### 7.3 Pedagogi Perintah: `auditctl`

- **A. Masalah & Motivasi**: Audit syscall kernel harus dapat diperiksa secara dinamis saat runtime (untuk melihat apakah event dihilangkan atau apakah aturan aktif) dan dapat dimuat secara deklaratif saat boot tanpa mengkompilasi ulang kernel. `auditctl` adalah antarmuka kontrol Netlink (`NETLINK_AUDIT`) yang memprogram daftar filter, backlog, dan status kekekalan `kauditd`.
- **B. Identitas Perintah**: `/usr/sbin/auditctl` (`auditd` di Debian/Ubuntu; `audit` di RHEL).
- **C. Tata Bahasa Sintaks**: `auditctl [-s|-l|-D|-R <file>]` | `auditctl -a <list>,<action> [-F <field><op><val>] [-S <syscall>] [-k <key>]`
- **D. Penjelasan Token demi Token dari Perintah Sebenarnya**:
  ``` pesta
  sudo auditctl -a selalu,keluar -F arch=b64 -S execve -F auid>=1000 -F auid!=unset -k exec_user
  ```
  - `sudo`: Mengakuisisi `CAP_AUDIT_CONTROL` yang diperlukan untuk mengubah tabel audit kernel.
  - `-a always,exit`: Menambahkan aturan ke daftar filter syscall `exit` dengan tindakan `always` (memancarkan catatan audit setiap kali syscall selesai dan mencocokkan semua filter `-F`).
  - `-F arch=b64`: Membatasi pencocokan ke syscall 64-bit x86_64 (wajib karena nomor syscall berbeda antara ABI 32-bit dan 64-bit; tambahkan aturan `-F arch=b32` kedua untuk mencegah penghindaran kompatibilitas 32-bit).
  - `-S execve`: Cocok dengan syscall `execve(2)` (eksekusi proses).
  - `-F auid>=1000`: Filter untuk akun pengguna manusia (melewatkan akun layanan sistem dengan UID <1000).
  - `-F auid!=unset`: Tidak termasuk daemon latar belakang yang dimulai oleh `systemd` (`loginuid == 4294967295`).
  - `-k exec_user`: Melampirkan tag `key="exec_user"` ke setiap peristiwa yang dihasilkan untuk pengambilan `ausearch -k exec_user` dengan cepat.
- **E. Analisis Keputusan Rekayasa**: Mengapa menggunakan `auditctl` secara interaktif untuk pengujian tetapi `augenrules --load` (`/etc/audit/rules.d/*.rules`) dalam produksi? Aturan yang ditambahkan melalui `auditctl` di CLI aktif *hanya di RAM kernel* dan hilang saat reboot. Sebaliknya, menguji aturan dengan `auditctl` sebelum menerapkannya ke `rules.d/` memungkinkan Anda memverifikasi sintaksis dan volume peristiwa tanpa risiko penguncian boot `-e 2`.
- **F. Semantik Input/Output**: `auditctl -s` mencetak status kernel (`enabled`, `failure`, `pid`, `rate_limit`, `backlog_limit`, `lost`, `backlog`). `auditctl -l` membuang aturan aktif dalam bentuk `-a always,exit` yang dinormalisasi (meskipun awalnya dimuat melalui `-w`).
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi**:
  ``` pesta
  sudo auditctl -s
  sudo auditctl -l
  ```
- **H. Variasi & Contoh Kontra**:
  - *Contoh tandingan*: Memuat file aturan tengah `-e 2` (mode abadi) menyebabkan setiap aturan *di bawah* `-e 2` gagal dengan `The audit system is in immutable mode`! Selalu tempatkan `-e 2` sebagai baris terakhir `99-finalize.rules`.
  - *Aturan pengecualian*: `sudo auditctl -a never,exit -F exe=/usr/bin/chronyd` (harus mendahului aturan `always,exit`).
- **SAYA. Verifikasi & Pemecahan Masalah**: Konfirmasikan `enabled 1` dan `lost 0` di `auditctl -s`. Jika `lost` naik selama pemuatan, naikkan `-b 8192` atau tambahkan pengecualian `never,exit`.
- **J. Discovery & Transfer**: `man 8 auditctl`, `man 7 audit.rules`, `ausyscall --dump` (mencantumkan semua nama/nomor syscall kernel).

---

### 7.4 Pedagogi Perintah: `ausearch`

- **A. Masalah & Motivasi**: `/var/log/audit/audit.log` mentah hampir tidak dapat dibaca oleh manusia: satu `execve` menghasilkan 4–5 baris terpisah (`SYSCALL`, `EXECVE`, `CWD`, `PATH`, `PROCTITLE`) disisipkan dengan proses lain, menggunakan numerik UID, nomor syscall (`syscall=59`), dan string perintah berkode hex (`proctitle=636174002F6574632F736861646F77`). `ausearch` menyusun kembali fragmen-fragmen tersebut berdasarkan ID peristiwa dan menerjemahkannya menjadi kebenaran forensik.
- **B. Identitas Perintah**: `/usr/sbin/ausearch` (`auditd` / `audit`).
- **C. Tata Bahasa Sintaks**: `ausearch [-k <key>] [-m <type>] [-ua <auid>] [-ts <start>] [-te <end>] [-i] [--raw]`
- **D. Penjelasan Token demi Token dari Perintah Sebenarnya**:
  ``` pesta
  sudo ausearch -k exec_user -ua 1000 -ts terbaru -i
  ```
  - `sudo`: Diperlukan karena `/var/log/audit/audit.log` adalah `0600 root:root`.
  - `-k exec_user`: Hanya cocok dengan peristiwa yang ditandai dengan kunci `exec_user`.
  - `-ua 1000`: Memfilter berdasarkan `auid=1000` (semua perintah awalnya ditelusuri kembali ke sesi login pengguna tersebut, bahkan di seluruh `sudo`).
  - `-ts recent`: Membatasi pencarian hingga 10 menit terakhir (`today`, `this-week`, atau `MM/DD/YYYY HH:MM:SS` juga didukung).
  - `-i` (`--interpret`): Menerjemahkan ID numerik (`uid=0` → `uid=root`, `syscall=59` → `syscall=execve`) dan mendekode string `PROCTITLE` dan `PATH` yang dikodekan hex.
- **E. Analisis Keputusan Rekayasa**: Semua tanda yang diteruskan ke `ausearch` **DAN** secara bersamaan (bukan ORed). Jika Anda meneruskan `-k identity -k scope`, `ausearch` mencari satu peristiwa yang memiliki *keduanya* kunci dan mengembalikan `<no matches>`! Jalankan kueri terpisah atau gunakan `aureport` untuk ringkasan multi-kunci.
- **F. Semantik Input/Output**: Membaca `/var/log/audit/audit.log*` (atau `-if <offline_file>` untuk respons insiden). Output acara yang dikelompokkan dipisahkan oleh `----`. Kode keluar `0` berarti kecocokan ditemukan; `1` berarti `<no matches>` (belum tentu merupakan kesalahan—penting dalam skrip!).
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi**:
  ``` pesta
  sudo id
  sudo ausearch -k exec_user -ts terbaru -i | ekor -n 15
  ```
- **H. Variasi & Contoh Kontra**:
  - *Penolakan SELinux AVC*: `sudo ausearch -m AVC,USER_AVC -ts recent -i`.
  - *Log forensik offline*: `ausearch -if /mnt/forensic/audit.log -k secret_tamper -i`.
  - *Mesalurkan ke `aureport`*: `sudo ausearch -ts today --raw | aureport -x --summary`.
- **SAYA. Verifikasi & Pemecahan Masalah**: Jika `ausearch` mengembalikan `<no matches>`, uji tanpa `-ts` atau verifikasi `auditctl -l` menunjukkan bahwa aturan benar-benar dimuat.
- **J. Penemuan & Transfer**: `man 8 ausearch`, `man 8 aureport`.

---

## 8. Bahasa Konfigurasi

### 8.1 `audit.rules` — Bahasa Aturan Audit Linux

#### Tingkat Karakter & Mekanika Leksikal
- **Parser**: Dikompilasi dari `/etc/audit/rules.d/*.rules` (urutan leksikografis) menjadi `/etc/audit/audit.rules` oleh `augenrules --load`, lalu diurai baris demi baris oleh `auditctl -R`.
- **Komentar**: `#` memulai komentar hingga akhir baris; baris kosong diabaikan.
- **Tiga Bentuk Aturan**:
  1. **Arahan kontrol**:
     - `-D` : Hapus semua rule yang ada.
     - `-b 8192`: Mengatur jumlah buffer backlog kernel.
     - `-f 1`: Mode kegagalan (`0`=diam, `1`=printk, `2`=panik).
     - `-e 2`: Aktifkan + kunci tidak dapat diubah hingga reboot.
  2. **Tonton Sistem File (`-w`, `-p rwxa`, `-k`)**:
     ```teks
     -w /etc/sudoers -p wa -k cakupan
     ```
     - `-w <path>`: Menonton file atau direktori (di belakang `/` opsional, misalnya `/etc/sudoers.d/`).
     - `-p <perms>`: **Bitmask izin tingkat karakter** terdiri dari subset apa pun dari `r`, `w`, `x`, `a`:
       - `r` = membaca file
       - `w` = tulis/modifikasi/potong/hapus file
       - `x` = jalankan filenya
       - `a` = **perubahan atribut** (`chmod`, `chown`, `chgrp`, `setxattr`, ACLs)
       *(Catatan: `-p wa` menangkap pengeditan konten dan gangguan izin/kepemilikan tanpa membanjiri log pada setiap pembacaan `r`!)*
     - `-k <key>`: Tag alfanumerik (maks 31 byte) yang dilampirkan pada peristiwa yang cocok.
  3. **Aturan Syscall (`-a <list>,<action> -F ... -S ... -k ...`)**:
     ```teks
     -a selalu,keluar -F arch=b64 -S buka, potong -F exit=-EACCES -F auid>=1000 -F auid!=unset -k access_denied
     ```
     - `-a always,exit` (atau `never,exit`): `<list>` adalah `exit` (dievaluasi pada pengembalian syscall); `<action>` adalah `always` (log) atau `never` (menekan).
     - `-F <field><op><value>`: Predikat bidang yang mendukung `=`, `!=`, `<`, `>`, `<=`, `>=`, `&` (bitmask). Nilai khusus `unset` sama dengan `4294967295` (`(uid_t)-1`).
     - `-S <syscall>`: Nama syscall yang dipisahkan koma (tanpa spasi setelah koma!).
     - **Persyaratan arsitektur**: `-F arch=b64` (dan aturan `-F arch=b32` pendamping pada x86_64) diperlukan setiap kali `-S` digunakan, karena nomor syscall x86_64 dan i386 berbeda (misalnya, `execve` aktif pada `59` `b64` vs `11` di `b32`).

#### Mekanika Tingkat Semantik
- **Kemenangan Pertandingan Pertama dalam Daftar**: Kernel mengevaluasi aturan dalam daftar `exit` **dari atas ke bawah dan berhenti pada pertandingan pertama**. Oleh karena itu, aturan pengecualian `-a never,exit` (misalnya, membungkam agen pemantauan yang berisik) **harus** ditempatkan *di atas* aturan penangkapan `-a always,exit` yang luas—jika ditempatkan di bawah, aturan tersebut tidak akan pernah tercapai.
- **Immutability Ordering (`-e 2`)**: Tempatkan `-e 2` di `/etc/audit/rules.d/99-finalize.rules` sehingga selalu menjadi **baris terakhir** dari `/etc/audit/audit.rules`. Setelah `-e 2` diproses oleh kernel, baris berikutnya akan gagal dengan `immutable mode`.
- **Validasi & Perilaku Kesalahan**: `sudo augenrules --check` mendeteksi penyimpangan antara `rules.d/` dan `audit.rules`. Secara default, `auditctl -R` dibatalkan pada kesalahan sintaksis pertama (kecuali `-c` continue-on-error dilewati); `auditd.service` mencatat kegagalan ke `journalctl -u auditd`.

---

## 9. Instalasi dan Implementasi

### 9.1 Penerapan `auditd` & Aturan Dasar
- **Debian/Ubuntu**: `sudo apt update && sudo apt install -y auditd audispd-plugins`
- **RHEL-family**: `sudo dnf install -y audit` (diinstal secara default)

Buat `/etc/audit/rules.d/10-sea-baseline.rules` (`0640`, `root:root`):

```text
# Delete existing rules and set backlog
-D
-b 8192
-f 1

# Monitor identity & privilege escalation files
-w /etc/passwd -p wa -k identity
-w /etc/group -p wa -k identity
-w /etc/shadow -p wa -k identity
-w /etc/sudoers -p wa -k scope
-w /etc/sudoers.d/ -p wa -k scope

# Monitor SSH & kernel module loading
-w /etc/ssh/sshd_config -p wa -k sshd_config
-a always,exit -F arch=b64 -S init_module,finit_module,delete_module -k modules

# Monitor all user-initiated command executions (auid != unset)
-a always,exit -F arch=b64 -S execve -F auid>=1000 -F auid!=unset -k exec_user

# Monitor failed file access (EACCES / EPERM)
-a always,exit -F arch=b64 -S openat,truncate,ftruncate -F exit=-EACCES -F auid>=1000 -F auid!=unset -k access_denied
-a always,exit -F arch=b64 -S openat,truncate,ftruncate -F exit=-EPERM -F auid>=1000 -F auid!=unset -k access_denied
```


Memuat aturan:

```bash
sudo augenrules --load
```


### 9.2 Penerusan SIEM (`rsyslog` melalui TLS)
Konfigurasikan `/etc/rsyslog.d/10-siem-forward.conf` menggunakan RFC 5424 dan antrean berbantuan disk sehingga mencatat buffer selama pemadaman jaringan:

```text
$DefaultNetstreamDriver gtls
$DefaultNetstreamDriverCAFile /etc/ssl/certs/siem-ca.crt
$ActionSendStreamDriverAuthMode x509/name
$ActionSendStreamDriverPermittedPeer siem.internal.example
$ActionSendStreamDriverMode 1

*.* action(type="omfwd"
    target="siem.internal.example" port="6514" protocol="tcp"
    Template="RSYSLOG_SyslogProtocol23Format"
    queue.type="LinkedList" queue.filename="siem_fwd"
    queue.maxdiskspace="1g" queue.saveonshutdown="on"
    action.resumeRetryCount="-1")
```


### 9.3 Pemantauan Integritas File AIDE
1. Instal: `sudo apt install -y aide` (Deb) / `sudo dnf install -y aide` (RHEL).
2. Inisialisasi garis dasar:
   - *Debian/Ubuntu*: `sudo aideinit` (tulis `/var/lib/aide/aide.db.new`, pindah ke `/var/lib/aide/aide.db`).
   - *keluarga RHEL*: `sudo aide --init && sudo mv /var/lib/aide/aide.db.new.gz /var/lib/aide/aide.db.gz`.
3. Simpan salinan `aide.db` + `/etc/aide/aide.conf` **offline/read-only** sehingga penyerang tidak dapat membuat ulang baseline setelah dirusak.
4. Jalankan pemeriksaan: `sudo aide --check`.

---

## 10. Verifikasi

1. **Audit & Aturan Dimuat**:
   ``` pesta
   sudo auditctl -s
   # Diharapkan: diaktifkan 1, hilang 0
   sudo auditctl -l
   # Diharapkan: Mencantumkan semua aturan dari 10-sea-baseline.rules
   ```
2. **Uji Atribusi `execve` & `auid`**:
   ``` pesta
   sudo id
   sudo ausearch -k exec_user -i -ts terbaru | ekor -n 15
   # Diharapkan: Menampilkan eksekutif SYSCALL dengan exe=/usr/bin/id, uid=root, auid=<your_user>
   ```
3. **Pemeriksaan Integritas AIDE**:
   ``` pesta
   sudo ajudan --periksa
   # Diharapkan: Kode keluar 0, "AIDE tidak menemukan perbedaan antara database dan sistem file."
   ```
4. **Penerusan SIEM**:
   ``` pesta
   logger -p authpriv.notice "SEA-SIEM-TEST-EVENT"
   # Verifikasi kedatangan di pengumpul SIEM dan periksa file antrian lokal jika tidak dapat dijangkau.
   ```

---

## 11. Pemecahan masalah

### 11.1 Metode Diagnostik Rekayasa 10 Langkah Terstruktur
1. **Tentukan Gejala**: Peristiwa audit tidak ada, log hilang (`lost > 0`), atau positif palsu AIDE.
2. **Periksa Status Daemon**: `systemctl status auditd rsyslog suricata`.
3. **Verifikasi Status Audit Kernel**: `sudo auditctl -s` (apakah `enabled 0`? Apakah `lost` bertambah?).
4. **Periksa Aturan & Prioritas yang Dimuat**: `sudo auditctl -l` (periksa apakah aturan `never,exit` mendahului aturan `always,exit` Anda).
5. **Periksa Kompilasi Aturan**: `sudo augenrules --check` (apakah Anda mengedit `/etc/audit/rules.d/` tanpa menjalankan `augenrules --load`?).
6. **Periksa Batas Disk & Backlog**: `df -h /var/log/audit`, `grep space_left /etc/audit/auditd.conf`.
7. **Periksa Log Layanan**: `journalctl -u auditd -u rsyslog -n 50`.
8. **Verifikasi Jaringan & TLS ke SIEM**: `openssl s_client -connect siem.internal.example:6514 -CAfile /etc/ssl/certs/siem-ca.crt`.
9. **Periksa Sinkronisasi Waktu**: `chronyc tracking` / `timedatectl` (kemiringan jam merusak korelasi SIEM dan validasi TLS).
10. **Terapkan Perbaikan & Validasi**: Muat ulang dengan bersih (`service auditd reload`—perhatikan `auditd` memblokir `systemctl restart` menurut desain di banyak distro; gunakan `augenrules --load` atau `service auditd restart` sebagai root).

### 11.2 Mode Kegagalan Nyata
- **`auditd` Backlog Overflow (`lost > 0`)**: Aturan `execve` atau `openat` frekuensi tinggi melebihi batas buffer `320` atau `64` default. *Perbaikan*: Tingkatkan `-b 8192` (atau `16384`) dan kecualikan daemon sistem yang berisik (`-a never,exit -F exe=/usr/bin/noisy_agent`) *di atas* aturan penangkapan.
- **Penguncian Abadi (`-e 2`)**: Menerapkan `-e 2` selama penyetelan aturan aktif akan memblokir perubahan `auditctl` lebih lanjut hingga reboot. *Perbaikan*: Biarkan `-e 2` dikomentari selama pementasan; hanya diaktifkan pada baseline produksi akhir.
- **AIDE Alert Storm Setelah Peningkatan Paket**: Normal `apt upgrade` / `dnf update` memodifikasi binari. *Perbaikan*: Integrasikan `aide --update` ke dalam jendela pemeliharaan resmi dan tanda tangani ulang/simpan DB baru.

---

## 12. Keamanan

- **Melindungi Log Audit**: Setel `/var/log/audit/` ke `0700` (`root:root`), `/var/log/audit/audit.log` ke `0600`, dan kirimkan log off-host segera melalui TLS (agen `omfwd` / Wazuh) sehingga kompromi akar lokal tidak dapat menghapus bukti sejarah.
- **Audit Gagal-Tertutup vs Gagal-Terbuka**: `-f 2` (kernel panik pada kegagalan audit) diperlukan hanya untuk lingkungan rahasia dengan jaminan tinggi (CAPP/LSPP); untuk ketersediaan produksi, gunakan `-f 1` dengan peringatan SIEM pada penghentian `auditd` atau `lost > 0`.
- **Pemulihan DR Ruang Bersih**: Jangan pernah memulihkan cadangan produksi secara langsung ke host yang diduga disusupi atau tanpa memindai persistensi yang tidak aktif; pulihkan ke VPC/VLAN ruang bersih yang terisolasi, putar semua CA SSH, kunci TLS, dan token layanan, dan verifikasi checksum sebelum peralihan.

---

## 13. Rekayasa Lanjutan

- **eBPF vs `auditd` dalam Skala**: Pada >50.000 syscall/dtk, serialisasi Netlink `auditd` dan pemformatan string menghabiskan banyak CPU. **Tetragon** / **Falco** (buffer cincin eBPF) memfilter peristiwa di ruang kernel dan memancarkan JSON terstruktur dengan metadata Kubernetes/cgroup dengan biaya overhead yang lebih kecil.
- **Suricata AF_PACKET Tuning**: Sematkan antrean NIC RSS ke inti CPU khusus (`cpu-affinity` di `suricata.yaml`), aktifkan buffer ring `tpacket-v3`, dan nonaktifkan pembongkaran NIC GRO/LRO (`ethtool -K eth0 gro off lro off`) sehingga Suricata memeriksa paket kabel yang sebenarnya.
- **Penahanan Insiden Otomatis**: Integrasikan webhook Wazuh/SIEM dengan set `nftables` atau Grup Keamanan cloud untuk mengkarantina host yang menunjukkan suar C2 sambil menjaga memori dan status disk untuk forensik.

---

## 14. Laboratorium

### Lab 1: Forensik Syscall `auditd`, AIDE FIM, dan Injeksi Kesalahan

1. **Tujuan Pembelajaran**: Mengonfigurasi `auditd` dan AIDE untuk mendeteksi gangguan file yang tidak sah dan peningkatan hak istimewa, serta mendiagnosis kesalahan pemesanan aturan dan simpanan yang dimasukkan.
2. **Pengetahuan yang Diperlukan**: syscall Linux, `auditctl`, `ausearch`, `aide`, `systemctl`.
3. **Lingkungan yang Diperlukan**: 1 VM Linux (Ubuntu 24.04 atau RHEL 9) dengan akses `root`/sudo.
4. **Topologi Jaringan/Sistem**:
   ```
   [Pengguna: ops (uid=1000)] --(sudo)--> [execve / penulisan file] --> [Audit Kernel] --> [auditd] --> [/var/log/audit/audit.log]
   ```
5. **Paket Pengalamatan & Penamaan**: Host tunggal `sec-lab-01`, pengguna uji `ops` (`uid=1000`), file yang dipantau `/etc/sea-secret.conf`.
6. **Kondisi Awal**: VM baru dengan `auditd` dan `aide` terinstal.
7. **Tugas**:
   - Buat `/etc/sea-secret.conf` (`0600`, `root:root`) dengan konten tiruan.
   - Inisialisasi basis data AIDE (`aideinit` / `aide --init`).
   - Tambahkan pemantauan `/etc/audit/rules.d/10-sea-lab.rules` `/etc/sea-secret.conf` (`-w /etc/sea-secret.conf -p wa -k secret_tamper`) dan pengguna `execve` (`-a always,exit -F arch=b64 -S execve -F auid>=1000 -F auid!=unset -k exec_user`).
   - Muat aturan dengan `sudo augenrules --load`.
   - Sebagai `ops`, jalankan `sudo sh -c 'echo "tampered" >> /etc/sea-secret.conf'`.
8. **Perilaku yang Diharapkan**: `ausearch` dan `aide --check` mendeteksi modifikasi yang tepat, menghubungkannya dengan `auid=1000` (`ops`) meskipun `sudo` dijalankan sebagai `root`.
9. **Perintah Verifikasi & Hasil yang Diharapkan**:
   - `sudo ausearch -k secret_tamper -i -ts recent` -> `type=SYSCALL ... auid=ops uid=root ... key=secret_tamper`.
   - `sudo aide --check` -> `Changed entries: f... .. .. .. : /etc/sea-secret.conf`.
10. **Skenario Kegagalan (Injeksi Kesalahan yang Disengaja)**:
    - *Kesalahan A*: Tambahkan `-a never,exit -F arch=b64 -S execve` di **atas** `10-sea-lab.rules` dan muat ulang. Amati peristiwa `exec_user` menghilang.
    - *Kesalahan B*: Edit `10-sea-lab.rules` secara langsung tanpa menjalankan `augenrules --load` (atau edit `/etc/audit/audit.rules` secara langsung dan mulai ulang `auditd`).
    - *Kesalahan C*: Mengatur `-b 1` (simpanan kecil) dan menghasilkan serangkaian panggilan `execve` (`for i in $(seq 1 500); do /bin/true; done`). Periksa `auditctl -s` untuk `lost > 0`.
11. **Panduan Mengatasi Masalah Sistematis**:
    - Jalankan `sudo auditctl -l` untuk memeriksa urutan aturan (Kesalahan A menunjukkan `never,exit` membayangi `always,exit`).
    - Jalankan `sudo augenrules --check` untuk mendeteksi `/etc/audit/rules.d/` vs `/etc/audit/audit.rules` yang tidak disinkronkan (Kesalahan B).
    - Jalankan `sudo auditctl -s` untuk memeriksa counter `lost` (Fault C).
12. **Pembersihan dan Pemulihan**: Hapus aturan `never,exit`, pulihkan `-b 8192`, jalankan `sudo augenrules --load`, dan inisialisasi ulang AIDE setelah memulihkan `/etc/sea-secret.conf`.
13. **Eksperimen Lebih Lanjut**: Konfigurasikan `rsyslog` untuk meneruskan peristiwa `auditd` melalui plugin syslog `audispd` ke VM kedua yang bertindak sebagai pengumpul log pusat.

---

## 15. Penilaian

Dipetakan ke Tingkat Kompetensi 1–5:
- **Level 1 (Penarikan Dasar)**: Jelaskan perbedaan antara `uid` dan `auid`, sebutkan 6 fase PICERL, dan nyatakan Urutan Volatilitas (RFC 3227).
- **Level 2 (Implementasi Terpandu)**: Tulis entri `audit.rules` untuk memantau modifikasi pada `/etc/sudoers` dan menanyakan kejadian yang dihasilkan dengan `ausearch -i`.
- **Level 3 (Analisis Independen)**: Mengingat keluaran `ausearch` yang menunjukkan `execve` yang mencurigakan dan laporan AIDE yang menunjukkan biner yang dimodifikasi, rekonstruksi linimasa penyerang dan identifikasi `auid` asal.
- **Level 4 (Diagnosis & Forensik Kesalahan)**: Diagnosis mengapa `auditd` menghapus peristiwa (`lost > 0`) atau mengapa aturan `never,exit` membungkam deteksi, dan menjalankan alur kerja pelestarian disk memori bersih + baca-saja pada VM yang disusupi.
- **Level 5 (Desain Sistem)**: Rancang deteksi menyeluruh dan arsitektur DR yang menggabungkan `auditd`/eBPF, Suricata NIDS, penerusan SIEM yang diautentikasi TLS, pencadangan WORM/celah udara, dan runbook pemulihan PICERL ruangan bersih yang memenuhi RPO 15 menit dan RTO 1 jam.

---

## 16. Referensi

1. **NIST SP 800-61 Rev. 2**: *Panduan Penanganan Insiden Keamanan Komputer* (Institut Standar dan Teknologi Nasional, 2012).
2. **NIST SP 800-86**: *Panduan Mengintegrasikan Teknik Forensik ke dalam Respons Insiden* (NIST, 2006).
3. **NIST SP 800-92**: *Panduan Manajemen Log Keamanan Komputer* (NIST, 2006).
4. **NIST SP 800-34 Rev. 1**: *Panduan Perencanaan Kontinjensi untuk Sistem Informasi Federal* (NIST, 2010).
5. **RFC 3227**: *Pedoman Pengumpulan dan Pengarsipan Bukti* (IETF, 2002).
6. **RFC 5424**: *Protokol Syslog* (IETF, 2009).
7. **Halaman Manual Linux**: `auditd(8)`, `auditctl(8)`, `ausearch(8)`, `aureport(8)`, `augenrules(8)`, `audit.rules(7)`, `auditd.conf(5)`, `aide(1)`, `aide.conf(5)`, `chattr(1)`.
8. **Dokumentasi Hulu**: Panduan Pengguna Suricata (OISF), Dokumentasi Wazuh, Panduan *Audit Keamanan* Red Hat Enterprise Linux.
