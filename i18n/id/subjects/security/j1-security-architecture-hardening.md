---
i18n:
  source: subjects/security/j1-security-architecture-hardening.md
  source_hash: d8434de40484
  status: translated
---

# J1: Arsitektur Keamanan & Pengerasan Sistem

**Domain**: J — Teknik Keamanan  
**Modul**: J1  
**Status**: Selesai  
**Prasyarat**: Administrasi Sistem Linux, Jaringan TCP/IP, Resolusi Nama (DNS), Infrastruktur Kunci Publik (PKI)  

---

## 1. Pendahuluan dan Definisi Masalah

### 1.1 Apa Itu Arsitektur Keamanan & Pengerasan Sistem
**Arsitektur Keamanan** adalah disiplin dalam merancang, menyusun, dan mengintegrasikan kontrol teknis—di seluruh identitas, komputasi, jaringan, kriptografi, dan penyimpanan—sehingga sistem tetap menjaga **Kerahasiaan, Integritas, dan Ketersediaan (CIA)** bahkan ketika masing-masing komponen diperiksa, salah dikonfigurasi, atau disusupi. **Pengerasan Sistem** adalah pengurangan sistematis permukaan serangan host atau layanan dengan menghapus perangkat lunak yang tidak diperlukan, menonaktifkan kernel dan antarmuka jaringan yang tidak digunakan, menerapkan konteks eksekusi dengan hak istimewa paling rendah, dan menerapkan kontrol akses kriptografi dan wajib.

### 1.2 Masalah Terpecahkan dan Alasan Terjadinya
Sistem operasi tujuan umum (Debian, Ubuntu, RHEL, AlmaLinux, Rocky Linux) dan tumpukan jaringan dirancang untuk **kompatibilitas luas dan kegunaan siap pakai**, bukan ketahanan yang bermusuhan. Secara default:
- Parameter kernel mengizinkan perilaku permisif (misalnya, akses `dmesg` yang tidak memiliki hak istimewa pada kernel lama, pengalihan ICMP yang permisif, atau antrian SYN yang tidak dibatasi).
- Daemon dikirimkan dengan cipher kompatibilitas luas, otentikasi kata sandi diaktifkan, atau proses milik root tidak memiliki filter syscall.
- Jaringan datar memungkinkan perpindahan lateral dari satu host dengan kepercayaan rendah yang dikompromikan (seperti frontend web atau stasiun kerja pengembang) ke aset bernilai tinggi (database, server direktori, kunci penandatanganan).

Tanpa arsitektur dan pengerasan yang disengaja, satu kerentanan (misalnya, port manajemen yang terbuka, kredensial statis yang bocor, atau bug kerusakan memori di daemon yang terhubung ke internet) akan mengakibatkan kompromi infrastruktur penuh.

### 1.3 Motivasi Sejarah dan Alternatifnya
Keamanan perimeter awal mengandalkan model **"kastil dan parit"**: firewall yang diperkuat di tepi jaringan yang melindungi LAN internal yang secara implisit dipercaya. Model ini gagal karena:
1. **Pergerakan Lateral**: Saat penyerang menerobos perimeter (melalui phishing, eksploitasi VPN, atau penyusupan rantai pasokan), host internal tidak memiliki autentikasi, enkripsi, atau segmentasi.
2. **Infrastruktur Singkat & Terdistribusi**: Beban kerja cloud, container, dan tenaga kerja jarak jauh menghilangkan perimeter jaringan fisik.

Alternatif untuk patching reaktif ad-hoc meliputi:
- **Zero Trust Architecture (ZTA)** (NIST SP 800-207): Jangan pernah mempercayai secara implisit berdasarkan lokasi jaringan; mengautentikasi, mengotorisasi, dan mengenkripsi setiap permintaan.
- **Infrastruktur Abadi**: Ganti host yang dapat diubah dengan gambar minimal yang hanya dapat dibaca (misalnya, Flatcar, Talos, RHEL/Fedora berbasis ostree) yang dibuat ulang dari pipeline CI/CD, bukan ditambal di tempat.
- **Garis Dasar Berbasis Kepatuhan**: Tolok Ukur CIS (Pusat Keamanan Internet) dan DISA STIG (Panduan Implementasi Teknis Keamanan) menyusun garis dasar penguatan yang dapat diulang.

---

## 2. Sejarah dan Terminologi

### 2.1 Evolusi dan Keputusan Desain Utama
- **1970an–1980an (Model Bell-LaPadula & Biba)**: Kerahasiaan formal ("tidak perlu dibaca, tidak boleh ditulis") dan integritas ("tidak boleh ditulis, tidak boleh dibaca") dalam sistem keamanan multi-level, yang meletakkan dasar matematis untuk Kontrol Akses Wajib (MAC).
- **1975 (Saltzer & Schroeder)**: Mendefinisikan prinsip-prinsip desain keamanan dasar dalam *"Perlindungan Informasi dalam Sistem Komputer"*, termasuk **Hak Istimewa Terkecil**, **Fail-Safe Defaults**, **Ekonomi Mekanisme**, dan **Mediasi Lengkap**.
- **1995 (SSH-1 / SSH-2)**: Tatu Ylönen membuat Secure Shell (SSH) untuk menggantikan teks jelas `telnet`, `rlogin`, dan `rsh`. Distandarisasi sebagai SSH-2 di RFC 4251–4254 (2006).
- **2000an (LSM Framework)**: Modul Keamanan Linux (LSM) memperkenalkan kerangka hook kernel (Linux 2.6) yang mengaktifkan **SELinux** (NSA/Red Hat, Type Enforcement) dan **AppArmor** (Immunix/Canonical, pengurungan berbasis jalur).
- **2010-an–Sekarang (Zero Trust & Auth yang Didukung Perangkat Keras)**: BeyondCorp dari Google dan NIST SP 800-207 meresmikan Zero Trust. FIDO2/WebAuthn (`ed25519-sk` di OpenSSH 8.2+) dan Sertifikat SSH sementara menggantikan kunci SSH statis.

### 2.2 Arsitektur Keamanan dan Model Kontrol Akses
Merancang sistem pertahanan yang tangguh menuntut navigasi taksonomi ancaman yang terformalkan dan mekanisme mediasi kernel:
- **Prinsip Keamanan Inti (`CIA` Triad & Saltzer-Schroeder)**: Arsitektur keamanan modern menyeimbangkan **Kerahasiaan (Confidentiality)** (mencegah pengungkapan tidak sah), **Integritas (Integrity)** (mencegah perusakan status tidak sah), dan **Ketersediaan (Availability)** (menjamin akses yang sah). Saltzer dan Schroeder (1975) menetapkan aturan rekayasa praktis: Least Privilege, Fail-Safe Defaults, Economy of Mechanism, dan Complete Mediation.
- **Zero Trust Architecture (`ZTA`)**: Didefinisikan oleh NIST SP 800-207. Menghapuskan model berbasis perimeter "kastil-dan-parit". Semua lalu lintas jaringan, bahkan pada subnet internal, diperlakukan sebagai bermusuhan; otentikasi, otorisasi hak istimewa paling rendah, dan enkripsi TLS end-to-end diwajibkan untuk setiap interaksi RPC dan layanan individual.
- **Taksonomi Pemodelan Ancaman (`STRIDE`)**: Dikembangkan di Microsoft untuk mengkategorikan tujuan penyerang secara sistematis: **S**poofing identitas, **T**ampering data, **R**epudiation tindakan, **I**nformation disclosure, **D**enial of service, dan **E**levation of privilege.
- **Discretionary vs. Mandatory Access Control (`DAC` vs. `MAC`)**: Sistem standar POSIX menggunakan DAC, di mana pemilik sumber daya menentukan izin melalui bit izin (`rwx`) atau ACL. Jika penyerang menyusupi proses daemon, mereka mewarisi semua izin pengguna tersebut. Sistem MAC (diberlakukan melalui Linux Security Modules seperti `SELinux` Type Enforcement atau profil jalur `AppArmor`) memberlakukan kebijakan seluruh sistem yang tidak dapat dilewati, bahkan oleh superuser `root`.
- **Role-Based and Attribute-Based Access Control (`RBAC` vs. `ABAC`)**: Model otorisasi tingkat enterprise. RBAC mengelompokkan izin ke dalam peran administratif atau fungsional; ABAC secara dinamis mengevaluasi kebijakan boolean berdasarkan atribut waktu nyata dari subjek, sumber daya target, tindakan, dan lingkungan.
- **Pluggable Authentication Modules (`PAM`)**: Kerangka kerja pustaka bersama (`libpam`) yang memisahkan logika otentikasi dari aplikasi Unix. Pipeline PAM menumpuk modul (`pam_unix`, `pam_sss`, `pam_tally2`, `pam_duo`) di seluruh antarmuka manajemen `auth`, `account`, `password`, dan `session`.
- **Garis Dasar Konsensus (`CIS` Benchmarks)**: Spesifikasi pengerasan yang dikelola oleh Center for Internet Security yang merinci parameter sysctl kernel yang preskriptif dan dapat diaudit, penonaktifan layanan, tanda mount, dan batas izin file.
- **Ketahanan Kriptografi (`PFS` & `AEAD`)**: Saluran aman memberlakukan **Perfect Forward Secrecy** menggunakan pertukaran kunci Diffie-Hellman ephemeral (`X25519` / `ECDHE`) sehingga rekaman riwayat tidak dapat didekripsi jika kunci privat server jangka panjang bocor. Cipher suite **Authenticated Encryption with Associated Data** (`AES-GCM`, `ChaCha20-Poly1305`) memberikan kerahasiaan dan integritas MAC anti-rusak secara simultan.
- **Manajemen Kunci dan Root Perangkat Keras (`KMS` & `HSM`)**: Melindungi kunci privat dan materi rahasia. Key Management Services dan Hardware Security Modules yang tahan perusakan menghasilkan dan menandatangani materi kriptografi secara internal tanpa mengekspos byte kunci mentah ke RAM host atau disk.
- **Kerangka Prioritas Kerentanan (`CVSS`, `EPSS`, `KEV`)**: Kerangka kerja triase yang menggabungkan penilaian keparahan intrinsik (`CVSS`), probabilitas eksploitasi statistik berbasis pembelajaran mesin (`EPSS`), dan katalog kerentanan dunia nyata yang dieksploitasi secara aktif milik CISA (`KEV`).

---

## 3. Dasar-dasar

### 3.1 Prinsip Keamanan
1. **Triad CIA (ditambah Keaslian & Non-Penyangkalan)**:
   - *Kerahasiaan*: Diberlakukan melalui enkripsi saat transit (TLS 1.3, SSH), enkripsi saat diam (LUKS2/dm-crypt, enkripsi amplop), dan kontrol akses.
   - *Integritas*: Diberlakukan melalui cipher AEAD, tanda tangan kriptografi (paket GPG, SSH CA), kekekalan sistem file, dan integritas kernel (IMA/EVM).
   - *Ketersediaan*: Diberlakukan melalui pembatasan tarif, kuota sumber daya (`cgroups`, `ulimit`), redundansi, dan mitigasi DDoS.
2. **Hak Istimewa Terkecil**: Setiap pengguna, proses, dan layanan beroperasi dengan serangkaian kemampuan minimum, jalur sistem file, soket jaringan, dan izin IAM yang diperlukan untuk menjalankan fungsinya—dan tidak lebih.
3. **Pertahanan Mendalam**: Melapisi kontrol independen sehingga kegagalan satu lapisan (misalnya, firewall aplikasi web) dapat diatasi oleh lapisan berikutnya (misalnya, UID non-root, kurungan SELinux, firewall keluar, rootf hanya-baca).
4. **Fail-Safe Defaults (Fail-Closed)**: Status default menolak akses kecuali diizinkan secara eksplisit (misalnya, `nftables` `policy drop`, `sshd_config` `PermitRootLogin no`).
5. **Prinsip Nol Kepercayaan (NIST SP 800-207)**:
   - Semua sumber data dan layanan komputasi dianggap sebagai sumber daya.
   - Semua komunikasi diamankan terlepas dari lokasi jaringan.
   - Akses ke sumber daya individu diberikan berdasarkan per sesi.
   - Keputusan kebijakan bersifat dinamis (postur perangkat, identitas, sinyal perilaku).

### 3.2 Pemodelan Ancaman (STRIDE) dan Analisis Permukaan Serangan
**STRIDE** memetakan komponen sistem (proses, penyimpanan data, aliran data, entitas eksternal) melintasi batas kepercayaan ke kategori ancaman nyata:

| Ancaman LANGKAH | Properti yang Dilanggar | Contoh Konkret | Mitigasi Utama |
| :--- | :--- | :--- | :--- |
| **S**poofing | Keaslian | Server SSH palsu atau token API dicuri | Verifikasi kunci host / SSH CA, mTLS, FIDO2 |
| **T**ampering | Integritas | Memodifikasi biner atau `authorized_keys` | Paket yang ditandatangani, mount read-only, AIDE/IMA |
| **R**penyangkalan | Non-penyangkalan | Penyerang menghapus `/var/log/auth.log` | Pencatatan log SIEM khusus tambahan jarak jauh, `auditd` |
| **Saya**Keterbukaan Informasi | Kerahasiaan | Lalu lintas DB tidak terenkripsi atau kebocoran `/proc` | TLS 1.3, `hidepid=2`, enkripsi amplop KMS |
| **Penolakan Layanan | Ketersediaan | Banjir SYN atau bom garpu | `tcp_syncookies`, batas kecepatan `nftables`, `cgroups` |
| **E**Peningkatan Hak Istimewa | Otorisasi | Eksploitasi biner SUID atau kesalahan konfigurasi `sudo` | `no_new_privs`, kemampuan jatuhkan, MAC (SELinux) |

**Analisis Permukaan Serangan** menghitung semua titik masuk yang dapat dijangkau penyerang:
- **Permukaan Serangan Jaringan**: Mendengarkan soket TCP/UDP/mentah (`ss -tulnpe`), bidang manajemen terbuka, API yang tidak diautentikasi.
- **Permukaan Serangan Host/Lokal**: Biner SUID/SGID, direktori `PATH` yang dapat ditulis, sistem kernel, pustaka yang belum dipatch, modul kernel yang diaktifkan (misalnya, `dccp`, `sctp`, `usb-storage`).
- **Permukaan Serangan Identitas**: Akun basi, kredensial root bersama, kunci API yang berumur panjang, aturan `sudoers` yang terlalu luas.

### 3.3 Model Kontrol Akses: DAC vs. MAC (SELinux / AppArmor) vs. RBAC/ABAC

Memahami mengapa izin file POSIX saja tidak dapat berisi daemon yang disusupi memerlukan perbandingan model matematika yang mendasarinya:

1. **DAC (Kontrol Akses Diskresioner)**:
   - *Model*: Akses diatur oleh matriks akses yang diindeks oleh `(UID, GID, mode_bits)` atau POSIX ACL, di mana **pemilik sumber daya** dapat memberikan izin secara sewenang-wenang (`chmod`, `chown`).
   - *Kekurangan Mendasar (Deputi & Otoritas Sekitar yang Bingung)*: Setiap proses yang berjalan sebagai pengguna $u$ mewarisi **100% hak istimewa $u$**. Jika `nginx` dijalankan sebagai `www-data` (atau `root` untuk port 80) dan disusupi melalui RCE, penyerang dapat membaca *setiap* file yang dimiliki atau dapat dibaca oleh UID tersebut (misalnya, `/etc/shadow` jika root, atau kunci pribadi TLS).
2. **MAC (Kontrol Akses Wajib)**:
   - *Model*: Kebijakan keamanan seluruh sistem yang dimuat ke dalam kernel mengesampingkan semua kebijaksanaan pengguna—bahkan `uid=0` (`root`) tidak dapat melewati MAC.
   - **SELinux (Type Enforcement + MLS)**: Setiap proses (**subjek**) memiliki konteks keamanan `user:role:type:level` (mis., `system_u:system_r:httpd_t:s0`), dan setiap file/soket (**objek**) memiliki konteks (mis., `system_u:object_r:httpd_sys_content_t:s0`). Akses diberikan *hanya* jika ada aturan kebijakan eksplisit untuk tupel `(source_type, target_type, object_class) -> {permissions}` (misalnya, `allow httpd_t httpd_sys_content_t:file { read open getattr };`). Karena `httpd_t` tidak memiliki aturan yang mengizinkan `read` di `shadow_t`, bahkan proses `httpd` milik `root` diblokir dari membaca `/etc/shadow`.
   - **AppArmor (Pengurungan Berbasis Jalur)**: Membatasi program berdasarkan jalur yang dapat dieksekusi (`/usr/sbin/nginx`) menggunakan daftar jalur sistem file, kemampuan, dan kelompok jaringan yang diizinkan. Lebih sederhana untuk dibuat daripada SELinux, tetapi terikat pada jalur sistem file daripada atribut perluasan inode persisten (`security.selinux`).
3. **RBAC / ABAC**: Izin terikat pada peran (misalnya, Kubernetes `ClusterRole`) atau predikat boolean dinamis atas atribut subjek, sumber daya, dan lingkungan (misalnya, AWS IAM `aws:SourceIp`, `aws:MultiFactorAuthPresent`).

| Properti | POSIX DAC | SELinux (MAC) | AppArmor (MAC) |
| :--- | :--- | :--- | :--- |
| **Otoritas Kebijakan** | Pemilik sumber daya (`chmod`) | Kebijakan kernel (khusus admin) | Kebijakan kernel (khusus admin) |
| **Mekanisme Pengikatan** | UID / GID / bit mode | Label inode xattr (`security.selinux`) | Nama jalur sistem file |
| **Membatasi `uid=0`?** | **Tidak** (root melewati DAC) | **Ya** | **Ya** |
| **Hardlink/Ganti Nama Ketahanan** | T/A | **Tinggi** (label mengikuti inode) | **Moderat** (tergantung jalur) |
| **Distro Bawaan** | Semua Linux | RHEL / Rocky / Alma / Fedora | Debian / Ubuntu / SUSE |

---

## 4. Arsitektur

### 4.1 Arsitektur Referensi Pertahanan Mendalam & Zero Trust

```mermaid
flowchart LR
    User["Admin / Client<br/>(FIDO2 Hardware Key)"] -->|mTLS / SSH Cert| Bastion["Bastion / Identity-Aware Proxy<br/>(Short-lived SSH CA)"]
    Bastion -->|Segmented Mgmt VLAN| AppHost["Application Host<br/>(Hardened Kernel + MAC)"]
    
    subgraph AppHost["Hardened Linux Host"]
        direction TB
        Net["nftables Host Firewall<br/>(Default Drop)"] --> SSHD["sshd<br/>(Privilege Separation + Chroot)"]
        App["App Service<br/>(Non-root, Cap-Dropped, Seccomp)"] --> LSM["LSM: SELinux / AppArmor<br/>(Mandatory Confinement)"]
        Secrets["tmpfs / Vault Agent<br/>(Memory-Only Secrets)"] --> App
    end

    AppHost -->|TLS 1.3 + Network Policy| DBTier["Data Tier<br/>(Encrypted at Rest via KMS)"]
    AppHost -.->|Out-of-Band| SIEM["SIEM / Audit Collector"]
```


### 4.2 Tanggung Jawab Komponen & Batasan Kepercayaan
1. **Identity & Authentication Plane**: MFA yang didukung perangkat keras (FIDO2/U2F), SSH Certificate Authority (CA), penyedia OIDC/IAM, dan tumpukan PAM. Menerapkan *siapa* yang dapat membuat sesi.
2. **Bidang Segmentasi Jaringan**: VLAN (802.1Q), VRF, firewall L3/L4 (`nftables`), dan proksi L7. Menghilangkan jangkauan klien-ke-backend langsung dan membatasi jalan keluar (mencegah shell terbalik dan eksfiltrasi data yang tidak sah).
3. **Host & Kernel Plane**: pengerasan `sysctl`, daftar hitam modul kernel, Modul Keamanan Linux (SELinux/AppArmor), pemfilteran syscall `seccomp-bpf`, dan Kemampuan Linux (`CAP_*`).
4. **Bidang Kriptografi & Rahasia**: Penghentian TLS 1.3, rahasia dinamis KMS/Vault, kunci akar yang didukung HSM, dan injeksi rahasia `tmpfs`.

---

## 5. Mekanisme Internal

### 5.1 Siklus Hidup Eksekusi PAM (Pluggable Authentication Modules).
Saat layanan seperti `sshd` atau `sudo` mengautentikasi pengguna, layanan tersebut akan memanggil `libpam.so` (`pam_start()` -> `pam_authenticate()` -> `pam_acct_mgmt()` -> `pam_open_session()`). PAM mengevaluasi `/etc/pam.d/<service>` di empat kelompok manajemen:
- `auth`: Memverifikasi identitas (misalnya, `pam_unix.so`, `pam_u2f.so`, `pam_faillock.so`).
- `account`: Memeriksa validitas akun, masa berlaku, dan jam akses (`pam_nologin.so`, `pam_access.so`).
- `password`: Mengelola pembaruan dan kompleksitas kredensial (`pam_pwquality.so`).
- `session`: Mengatur lingkungan, batas, dan direktori home (`pam_limits.so`, `pam_systemd.so`).

Bendera kontrol (`requisite`, `required`, `sufficient`, `optional`) menentukan apakah kegagalan modul segera membatalkan otentikasi (`requisite`) atau terus mengevaluasi sebelum gagal (`required`).

### 5.2 Modul Keamanan Linux (LSM) & Jalur Kernel Syscall
Ketika suatu proses memanggil syscall (misalnya, `openat(2)`, `connect(2)`):
1. **VFS / Socket Layer** melakukan pemeriksaan **DAC** standar (bit UID/GID/mode).
2. **LSM Hook** (mis., `security_file_open()`, `security_socket_connect()`) dipanggil *setelah* DAC berhasil.
3. LSM yang aktif (**SELinux** memeriksa `avc_has_perm()` terhadap Access Vector Cache untuk `(source_context, target_context, class, permission)`; **AppArmor** memeriksa aturan profil berbasis jalur) mengembalikan `0` (izinkan) atau `-EACCES` (tolak), mencatat penolakan AVC/AppArmor ke buffer ring kernel / `auditd`.
4. **`seccomp-bpf`** (jika diaktifkan oleh `systemd` `SystemCallFilter=` atau runtime container) mengevaluasi program BPF pada entri panggilan sistem *sebelum* eksekusi kernel, mengembalikan `EPERM` atau `SIGSYS` pada panggilan sistem terlarang.

### 5.3 Pemisahan Hak Istimewa OpenSSH & Verifikasi Sertifikat
OpenSSH (`sshd`) menggunakan model pemisahan hak istimewa multi-proses:
1. **Master Listener** (berjalan sebagai `root`): Mengikat port 22, menerima koneksi TCP, membagi turunan per koneksi.
2. **Anak Pra-Otentikasi Tanpa Hak Istimewa** (berjalan sebagai pengguna `sshd` di chroot `/run/sshd`): Melakukan KEX (Pertukaran Kunci), pertukaran spanduk, dan mem-parsing paket jaringan yang tidak tepercaya. Jika disusupi, penyerang terjebak dalam chroot yang tidak memiliki hak istimewa.
3. **Proses Monitor** (`root`): Berkomunikasi dengan turunan pra-autentikasi melalui pasangan soket untuk memverifikasi tanda tangan/PAM dan, setelah berhasil, memunculkan proses sesi hak istimewa pengguna.

Untuk **Sertifikat SSH**: Daripada mendistribusikan kunci publik statis ke `authorized_keys`, server memercayai kunci publik CA (`TrustedUserCAKeys /etc/ssh/ca.pub`). Selama autentikasi, klien menunjukkan sertifikat bertanda tangan yang berisi stempel waktu `key_id`, `principals` (nama pengguna yang diizinkan), cap waktu `valid_after`/`valid_before`, dan `extensions` (mis., `permit-pty`). `sshd` memverifikasi tanda tangan CA secara matematis tanpa menghubungi CA pada waktu login.

### 5.4 TLS 1.3 Mekanisme Jabat Tangan & Kriptografi
TLS 1.3 (RFC 8446) menghapus pengangkutan kunci RSA lama, DH statis, sandi mode CBC, SHA-1, dan negosiasi ulang:
- **Jabat Tangan 1-RTT**: Klien mengirimkan `ClientHello` dengan `key_share` (kunci publik ephemeral X25519/P-256) dan `supported_versions` (TLS 1.3). Server merespons dengan `ServerHello` (`key_share`), memperoleh kunci lalu lintas jabat tangan melalui HKDF, dan segera mengenkripsi `EncryptedExtensions`, `Certificate`, `CertificateVerify`, dan `Finished`.
- **Dijamin PFS**: Setiap sesi menggunakan ECDHE sementara; kunci pribadi server statis digunakan *hanya* untuk penandatanganan `CertificateVerify`, tidak pernah untuk enkapsulasi kunci.

---

## 6. Ketergantungan

| Komponen | Fasilitas OS/Kernel yang Dibutuhkan | Paket (Debian/Ubuntu vs keluarga RHEL) | Mengapa Diperlukan |
| :--- | :--- | :--- | :--- |
| **Server OpenSSH** | `CAP_NET_BIND_SERVICE`, `CAP_SETUID`, `CAP_SETGID`, `/dev/urandom` | `openssh-server` (keduanya) | Shell terenkripsi jarak jauh, SFTP, verifikasi SSH CA. |
| **Pengerasan Kernel (`sysctl`)** | `procfs` (`/proc/sys/`), `CAP_SYS_ADMIN` | `procps` (Deb) / `procps-ng` (RHEL) | Penyetelan waktu proses tumpukan jaringan, VM, dan tanda keamanan kernel. |
| **MAC (AppArmor / SELinux)** | Kernel Linux `CONFIG_SECURITY_APPARMOR` atau `CONFIG_SECURITY_SELINUX` | `apparmor`, `apparmor-utils` (Deb/Ubu) / `selinux-policy-targeted`, `policycoreutils-python-utils` (RHEL) | Batasan proses wajib di luar UID/GID. |
| **Firewall Host (`nftables`)** | Kait kernel Netfilter (`nf_tables`), `CAP_NET_ADMIN` | `nftables` (keduanya) | Pemfilteran paket masuk/keluar dan pembatasan laju. |
| **Pemindaian Audit / Pengerasan** | `/proc`, `/sys`, `dpkg`/`rpm` DB | `lynis` (Deb/EPEL), `aide`, `openscap-scanner` | Verifikasi kepatuhan dasar otomatis. |
| **FIDO2 / U2F SSH** | Pengandar kernel `hidraw`, `libfido2` | `libfido2-1`, `openssh-client` (>=8.2) | Otentikasi asimetris yang didukung perangkat keras (`ed25519-sk`). |

---

## 7. Antarmuka Baris Perintah

Bagian 7.1–7.3 memberikan **referensi cepat 13 dimensi** untuk alat keamanan inti. Bagian 7.4–7.5 menyediakan **Pedagogi Perintah 10 bagian lengkap** untuk `ssh-keygen` dan `lynis`.

### 7.1 `ssh-keygen` — Kunci SSH, FIDO2, dan Alat Otoritas Sertifikat (Referensi Cepat 13 Dimensi)

1. **Identitas biner**: `/usr/bin/ssh-keygen` — dimiliki oleh `openssh-client` (Debian/Ubuntu) atau `openssh` (keluarga RHEL).
2. **Tujuan & masalah terpecahkan**: Menghasilkan, mengonversi, mengelola, dan menandatangani pasangan kunci SSH, kunci yang didukung perangkat keras FIDO2/U2F, dan sertifikat pengguna/host SSH, menghilangkan autentikasi berbasis kata sandi dan penyebaran kunci statis.
3. **Tata bahasa sintaksis**:
   - Pembuatan kunci: `ssh-keygen [-t type] [-b bits] [-C comment] [-f output_keyfile] [-N passphrase]`
   - Penandatanganan CA: `ssh-keygen -s ca_key -I key_id [-h] [-n principals] [-V validity_interval] [-O option] pubkey.pub`
   - Inspeksi: `ssh-keygen -L -f cert_file` (periksa sertifikat) / `ssh-keygen -l -f key_file` (sidik jari)
4. **Opsi & pengubah**:
   - `-t ed25519` / `-t ed25519-sk`: Memilih Ed25519 atau Ed25519 yang didukung kunci keamanan FIDO2/U2F.
   - `-O resident` / `-O verify-required`: Menyimpan pegangan kunci FIDO2 pada token perangkat keras; memerlukan PIN/verifikasi biometrik setiap penggunaan.
   - `-s <ca_key>`: Menandatangani kunci publik menggunakan `<ca_key>` untuk menghasilkan sertifikat `-cert.pub`.
   - `-h`: Menandatangani sertifikat *host* (menghilangkan `-h` menandatangani sertifikat *pengguna*).
   - `-I <identity>`: Pengidentifikasi kunci tertanam yang dicatat oleh `sshd` pada otentikasi.
   - `-n <principals>`: Nama pengguna yang diizinkan (sertifikat pengguna) atau FQDN/IP (sertifikat host) yang dipisahkan koma.
   - `-V <interval>`: Jendela validitas, misalnya `+8h` (8 jam dari sekarang) atau `-5m:+1d`.
   - `-a <rounds>`: Putaran KDF (bcrypt) untuk perlindungan frasa sandi kunci pribadi (mis., `-a 100`).
5. **Input**: Argumen, perintah interaktif (frasa sandi/FIDO2 sentuh), atau file kunci/sertifikat (`*.pub`, `*-cert.pub`, `known_hosts`).
6. **Output**: `stdout` menampilkan sidik jari (SHA256 base64), randomart, atau bidang sertifikat yang didekodekan (`-L`). Menulis kunci pribadi (`0600`), kunci publik (`0644`), atau sertifikat yang ditandatangani (`-cert.pub`) ke disk. `stderr` melaporkan kesalahan frasa sandi/sentuhan atau tanda yang tidak valid.
7. **Efek samping**: Membuat atau menimpa file penting pada disk; `-R <host>` bermutasi `~/.ssh/known_hosts`; `-p` mengenkripsi ulang kunci pribadi yang ada.
8. **Izin**: Hak istimewa pengguna standar untuk kunci pengguna. Membaca kunci host (`/etc/ssh/ssh_host_*_key`) atau menandatangani dengan kunci CA yang dilindungi memerlukan `root` atau izin akun layanan CA khusus.
9. **Status keluar**: `0` jika berhasil; `1` pada sintaksis, I/O file, ketidakcocokan frasa sandi, atau kegagalan kriptografi.
10. **Verifikasi**: Periksa sertifikat yang dihasilkan dengan `ssh-keygen -L -f id_ed25519-cert.pub`; verifikasi sidik jari dengan `ssh-keygen -l -E sha256 -f id_ed25519.pub`.
11. **Diagnosis kesalahan**:
    - `Enrollment failed: device not found`: Izin udev `libfido2` atau `/dev/hidraw*` tidak ada untuk pengguna non-root.
    - `Signing key must be specified with -s`: Argumen kunci pribadi CA tidak ada.
    - `Invalid certificate time`: Sintaks `-V` salah (harus `[+|-]timespec` atau `YYYYMMDD[HHMMSS]`).
12. **Penemuan**: `ssh-keygen --help` (mencetak ringkasan tanda singkat), `man 1 ssh-keygen`, `command -v ssh-keygen`.
13. **Catatan distribusi/versi**: OpenSSH >= 8.2 (Ubuntu 20.04+, Debian 11+, RHEL 9+) diperlukan untuk `-t ed25519-sk` / `ecdsa-sk`. RHEL 8 mengirimkan OpenSSH 8.0 dan tidak memiliki dukungan FIDO2.

### 7.2 `ss` — Statistik Soket & Inspektur Permukaan Serangan Jaringan

1. **Identitas biner**: `/usr/bin/ss` (atau `/bin/ss`) — bagian dari paket `iproute2` (Debian/Ubuntu dan keluarga RHEL).
2. **Tujuan & masalah terselesaikan**: Langsung menanyakan status soket kernel melalui Netlink (`NETLINK_SOCK_DIAG`), menggantikan `netstat` yang tidak digunakan lagi (yang menguraikan `/proc/net/*` secara perlahan). Penting untuk enumerasi permukaan serangan (menemukan port pendengaran yang tidak terduga dan koneksi yang terjalin).
3. **Tata bahasa sintaksis**: `ss [OPTIONS] [ FILTER ]` dengan `FILTER := [ state STATE-FILTER ] [ EXPRESSION ]` (mis., `sport = :22`).
4. **Opsi & pengubah**:
   - `-t`, `-u`, `-w`, `-x`: Filter soket domain TCP, UDP, RAW, atau UNIX.
   - `-l`: Hanya tampilkan soket `LISTEN` (permukaan serangan).
   - `-n`: Jangan menyelesaikan nama layanan atau nama host (cepat, menghindari kebocoran DNS).
   - `-p`: Tampilkan proses kepemilikan (`pid`, `fd`, nama perintah).
   - `-e`: Menampilkan info soket yang diperluas (kuki `uid`, `ino`, `sk`).
   - `-a`: Tampilkan semua soket (mendengarkan + tidak mendengarkan).
   - `-K`: Menutup paksa soket yang cocok (memerlukan kernel `CONFIG_INET_DIAG_DESTROY`).
5. **Input**: Flag CLI dan ekspresi filter opsional (`dport = :443`, `src 10.0.0.0/8`).
6. **Keluaran**: Tabel `stdout` (`Netid`, `State`, `Recv-Q`, `Send-Q`, `Local Address:Port`, `Peer Address:Port`, `Process`). `stderr` melaporkan sintaks filter yang tidak valid atau kesalahan Netlink.
7. **Efek samping**: Hanya baca secara default; `-K` mengakhiri koneksi TCP aktif di kernel.
8. **Izin**: Setiap pengguna dapat membuat daftar soket, tetapi `-p` (pemetaan proses/PID) memerlukan `root` atau `CAP_DAC_READ_SEARCH` + `CAP_SYS_PTRACE` untuk memeriksa `/proc/<pid>/fd` pengguna lain. `-K` memerlukan `CAP_NET_ADMIN`.
9. **Status keluar**: `0` jika berhasil; `1` atau `2` karena sintaks tidak valid atau kesalahan izin Netlink.
10. **Verifikasi**: Periksa ulang soket pendengaran terhadap `lsof -i -P -n` atau `nft list ruleset` untuk memastikan setiap port terbuka diharapkan dan dilindungi firewall.
11. **Diagnosis kesalahan**:
    - Kolom `users:(...)` kosong saat melewati `-p`: Jalankan dengan `sudo` (tidak memiliki hak untuk membaca `/proc/<pid>/fd`).
    - `RTNETLINK answers: Operation not supported` dengan `-K`: Kernel dikompilasi tanpa `CONFIG_INET_DIAG_DESTROY`.
12. **Penemuan**: `ss --help`, `man 8 ss`, `apropos socket`.
13. **Catatan Distribusi/versi**: Konsisten di seluruh Debian/Ubuntu dan keluarga RHEL; versi `iproute2` yang lebih lama mungkin tidak memiliki keluaran JSON atau bidang kemacetan TCP tertentu.

### 7.3 `lynis` — Audit Keamanan & Pemindai Pengerasan

1. **Identitas biner**: `/usr/sbin/lynis` — paket `lynis` (alam semesta Debian/Ubuntu; EPEL pada keluarga RHEL).
2. **Tujuan & masalah terpecahkan**: Melakukan audit keamanan host lokal non-destruktif di seluruh kernel, autentikasi, sistem file, jaringan, dan daemon yang diinstal, menghasilkan indeks pengerasan dan item remediasi yang dapat ditindaklanjuti.
3. **Tata bahasa sintaksis**: `lynis audit system [OPTIONS]` | `lynis show <profiles|settings|tests>`
4. **Opsi & pengubah**:
   - `--quick` / `-Q`: Berjalan non-interaktif tanpa jeda untuk Enter.
   - `--pentest`: Jalankan audit tanpa hak istimewa (lewati tes yang memerlukan root).
   - `--profile <file>`: Muat profil tes/lewati khusus (`.prf`).
   - `--tests "<test_ids>"`: Jalankan ID pengujian tertentu (mis., `"SSH-7408 KRNL-6000"`).
   - `--report-file <path>` / `--log-file <path>`: Mengganti `/var/log/lynis-report.dat` dan `/var/log/lynis.log` default.
5. **Input**: Bendera CLI, `/etc/lynis/default.prf` atau file `.prf` khusus, dan status sistem host (`/etc`, `/proc`, `/sys`, paket DB).
6. **Output**: `stdout` terstruktur berwarna (`[ OK ]`, `[ SUGGESTION ]`, `[ WARNING ]`), ditambah laporan nilai kunci yang dapat diurai mesin di `/var/log/lynis-report.dat` dan log terperinci di `/var/log/lynis.log`.
7. **Efek samping**: Menulis file laporan/log ke `/var/log/` (atau `/tmp` jika tidak memiliki hak istimewa). *Tidak* mengubah konfigurasi sistem.
8. **Izin**: Audit penuh memerlukan `root` (`sudo lynis audit system`) untuk memeriksa `/etc/shadow`, `sshd_config`, sistem kernel, dan aturan firewall.
9. **Status keluar**: `0` setelah audit selesai (meskipun ada peringatan); bukan nol pada argumen yang tidak valid, profil hilang, atau kesalahan izin yang fatal.
10. **Verifikasi**: Periksa `/var/log/lynis-report.dat` (`grep -E '^(warning|suggestion|hardening_index)' /var/log/lynis-report.dat`).
11. **Diagnosis kesalahan**:
    - `This program can only be run by root` (tanpa `--pentest`): Jalankan dengan `sudo` atau tambahkan `--pentest`.
    - `File permissions are not secure` pada `.prf` atau plugin khusus: Pastikan kepemilikan `root:root` dan mode `0640`/`0600`.
12. **Penemuan**: `lynis --help`, `man 8 lynis`, `lynis show tests`.
13. **Catatan Distribusi/versi**: Repo CISOfy hulu sering kali memberikan definisi pengujian yang lebih baru daripada repo distro (`apt`/`dnf` EPEL).

---

### 7.4 Pedagogi Perintah: `ssh-keygen`

- **A. Masalah & Motivasi**: Mendistribusikan `authorized_keys` statis ke ratusan server menciptakan masalah penyebaran kredensial yang tidak dapat dibatalkan dan tidak akan berakhir—dan kunci host TOFU (Trust On First Use) mengundang peringatan MITM pada host yang dibangun kembali. `ssh-keygen` menyelesaikan keduanya dengan menghasilkan kunci Ed25519/FIDO2 modern *dan* bertindak sebagai **SSH Certificate Authority (CA)** offline/otomatis yang mencetak sertifikat yang berumur pendek dan mencakup cakupan prinsipal.
- **B. Identitas Perintah**: `/usr/bin/ssh-keygen` (`openssh-client` / `openssh`).
- **C. Tata Bahasa Sintaks**: `ssh-keygen -s <ca_key> -I <key_id> [-h] [-n <principals>] [-V <validity>] [-O <option>] <pubkey.pub>`
- **D. Penjelasan Token demi Token dari Perintah Sebenarnya**:
  ``` pesta
  ssh-keygen -s ~/.ssh/sea_user_ca -I "alice@corp-20261129" -n ops-admin,deploy -V -5m:+8h -z 42 ~/.ssh/id_ed25519.pub
  ```
  - `-s ~/.ssh/sea_user_ca`: Menandatangani kunci publik target menggunakan kunci pribadi CA (tidak pernah disalin ke server).
  - `-I "alice@corp-20261129"`: Menyematkan string ID Kunci, yang mana `sshd` mencatat kata demi kata di `journalctl` / `auth.log` pada setiap login untuk non-penyangkalan.
  - `-n ops-admin,deploy`: Membatasi sertifikat untuk **prinsipal** yang dipisahkan koma ini (cocok dengan `AuthorizedPrincipalsFile` atau nama pengguna Linux).
  - `-V -5m:+8h`: Menyetel validitas dari 5 menit *sebelum* sekarang (menyerap sedikit kemiringan jam NTP) hingga 8 jam *setelah* sekarang—menghilangkan kompromi kunci permanen.
  - `-z 42`: Menetapkan nomor seri monotonik (`42`) untuk pencabutan (`krl` / `RevokedKeys`) dan korelasi audit.
  - `~/.ssh/id_ed25519.pub`: Kunci publik pengguna; `ssh-keygen` menulis sertifikat yang ditandatangani di sampingnya sebagai `~/.ssh/id_ed25519-cert.pub`.
- **E. Analisis Keputusan Rekayasa**: Mengapa `-t ed25519` (atau `ed25519-sk` untuk perangkat keras FIDO2) dibandingkan RSA-2048? Ed25519 menawarkan keamanan 128-bit dengan kunci 256-bit, operasi waktu konstan (kebal terhadap saluran sisi padding-Oracle/timing), dan tanda tangan kecil. Pasangkan dengan `-a 100` (100 bcrypt putaran KDF) saat mengenkripsi kunci pribadi pada disk.
- **F. Semantik Input/Output**: Membaca file kunci PEM/OpenSSH; menulis kunci pribadi (`0600`), kunci publik (`0644`), atau `-cert.pub` (`0644`). `-L -f <cert>` menerjemahkan semua bidang sertifikat menjadi `stdout`.
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi**:
  ``` pesta
  ssh-keygen -t ed25519 -N "" -f /tmp/test_ca -C "test-ca"
  ssh-keygen -t ed25519 -N "" -f /tmp/user_key
  ssh-keygen -s /tmp/test_ca -I "pengguna uji" -n ops -V +1h /tmp/user_key.pub
  ssh-keygen -L -f /tmp/user_key-cert.pub
  ```
- **H. Variasi & Contoh Kontra**:
  - *Contoh tandingan*: Menghilangkan `-n` saat menandatangani sertifikat pengguna akan membuat sertifikat valid untuk entitas utama **nol** (atau lebih buruk lagi, jika `AuthorizedPrincipalsFile` salah dikonfigurasi, pencocokan ambigu). Selalu tentukan `-n` secara eksplisit.
  - *Sertifikat host*: Tambahkan `-h` (`ssh-keygen -s host_ca -I web01 -h -n web01.internal -V +365d /etc/ssh/ssh_host_ed25519_key.pub`).
- **SAYA. Verifikasi & Pemecahan Masalah**: Jalankan `ssh-keygen -L -f *-cert.pub` dan verifikasi stempel waktu `Type: ssh-ed25519-cert-v01@openssh.com user certificate`, `Principals`, dan `Valid`.
- **J. Penemuan & Transfer**: `man 1 ssh-keygen`, `ssh-keygen --help`.

---

### 7.5 Pedagogi Perintah: `lynis`

- **A. Masalah & Motivasi**: Pengerasan manual berubah seiring berjalannya waktu ketika paket diinstal, layanan ditambahkan, dan admin menerapkan perbaikan cepat. `lynis` mengotomatiskan audit keamanan lokal yang komprehensif dan hanya dapat dibaca di seluruh sistem kernel, SSH, PAM, sistem file, dan kompiler, mengubah penyimpangan konfigurasi yang tidak terlihat menjadi pemeriksaan dasar yang diprioritaskan dan dapat diulang.
- **B. Identitas Perintah**: `/usr/sbin/lynis` (paket `lynis`; auditor modular berbasis skrip shell).
- **C. Tata Bahasa Sintaks**: `lynis audit system [--quick] [--pentest] [--tests "<IDs>"] [--profile <file.prf>]`
- **D. Penjelasan Token demi Token dari Perintah Sebenarnya**:
  ``` pesta
  sudo lynis sistem audit --cepat --tes-dari-grup "ssh,kernel" --report-file /tmp/lynis-audit.dat
  ```
  - `sudo`: Diperlukan untuk visibilitas penuh ke `/etc/shadow`, `/etc/ssh/sshd_config`, `/proc/sys/`, dan `nftables`.
  - `audit system`: Menjalankan mode audit keamanan host lokal (vs `audit dockerfile`).
  - `--quick` (`-Q`): Berjalan secara non-interaktif tanpa jeda antar bagian untuk `[Press ENTER to continue]`—penting untuk pipeline Ansible/CI.
  - `--tests-from-group "ssh,kernel"`: Mencakup eksekusi ke kategori pengujian tertentu untuk pemeriksaan regresi cepat setelah perubahan pengerasan.
  - `--report-file /tmp/lynis-audit.dat`: Mengalihkan laporan kunci=nilai yang dapat diurai mesin dari `/var/log/lynis-report.dat`.
- **E. Analisis Keputusan Rekayasa**: Jangan pernah mengejar `100` `hardening_index` secara membabi buta! Beberapa saran Lynis (misalnya, menonaktifkan penyimpanan USB atau menambahkan `aide`) mungkin bertentangan dengan arsitektur Anda atau menduplikasi kontrol eksternal. Perlakukan temuan Lynis sebagai masukan teknis untuk triase risiko, dan cegah pengecualian yang diterima di `/etc/lynis/custom.prf` (`skip-test=KRNL-5788`).
- **F. Semantik Input/Output**: Memancarkan status berwarna (`[ OK ]`, `[ SUGGESTION ]`, `[ WARNING ]`) ke `stdout`, jejak eksekusi verbose ke `/var/log/lynis.log`, dan baris terstruktur `key=value` / `suggestion[]=...` ke `/var/log/lynis-report.dat`.
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi**:
  ``` pesta
  sistem audit sudo lynis --cepat
  sudo grep -E '^(hardening_index|warning\[\]|suggestion\[\])' /var/log/lynis-report.dat | kepala -n 20
  ```
- **H. Variasi & Contoh Kontra**:
  - *Contoh tandingan*: Menjalankan `lynis audit system` *tanpa* `sudo` (atau `--pentest`) langsung dibatalkan dengan `This program can only be run by root`. Menggunakan `--pentest` berfungsi tanpa hak istimewa tetapi melewatkan pemeriksaan khusus root, sehingga menurunkan cakupan secara artifisial.
- **SAYA. Verifikasi & Pemecahan Masalah**: Konfirmasikan kode keluar `0` dan parsing entri `hardening_index` + `warning[]` di `lynis-report.dat`.
- **J. Penemuan & Transfer**: `man 8 lynis`, `lynis show tests`, `lynis show groups`.

---

## 8. Bahasa Konfigurasi

### 8.1 `sshd_config` — Bahasa Konfigurasi Daemon OpenSSH

#### Tingkat Karakter & Mekanika Leksikal
- **Parser**: Parser berorientasi garis di dalam `/usr/sbin/sshd`, dievaluasi saat startup dan di `SIGHUP` (`systemctl reload sshd`).
- **Sintaks**: `Keyword Value` (atau `Keyword=Value`). Kata kunci **tidak peka huruf besar/kecil** (`PermitRootLogin` == `permitrootlogin`), sedangkan nilai (jalur, nama pengguna, string sandi) **peka huruf besar/kecil**.
- **Komentar & Kutipan**: `#` memulai komentar hingga akhir baris. Argumen yang mengandung spasi harus diberi tanda kutip ganda (`"..."`).
- **Pengubah Daftar Algoritma**: Perintah algoritme yang dipisahkan koma (`Ciphers`, `KexAlgorithms`, `MACs`) mendukung tiga awalan karakter:
  - `+` ditambahkan ke daftar default bawaan (`Ciphers +aes256-cbc`).
  - `-` menghapus dari daftar default (`KexAlgorithms -diffie-hellman-group1-sha1`).
  - `^` ditambahkan ke daftar default.
  - *Tanpa awalan* menggantikan seluruh daftar default (direkomendasikan untuk baseline AEAD yang ketat).

#### Mekanika Tingkat Semantik (Kemenangan Pertandingan Pertama + Blok `Match`)
1. **Prioritas Kemenangan Pertandingan Pertama**:
   Berbeda dengan Nginx atau `sysctl`, `sshd_config` menggunakan **nilai kemenangan yang diperoleh pertama kali**. Setelah `sshd` menguraikan `PasswordAuthentication yes`, *berikutnya* `PasswordAuthentication no` **diam-diam diabaikan**.
   - **Perangkap `Include`**: Debian/Ubuntu modern dan RHEL 9 menempatkan `Include /etc/ssh/sshd_config.d/*.conf` di **paling atas** `/etc/ssh/sshd_config`. File di dalam `sshd_config.d/` dimuat dalam urutan leksikografis (`00-` sebelum `50-` sebelum `99-`). Oleh karena itu, hardening drop-in Anda **harus** diberi nama `00-sea-hardening.conf` agar mengalahkan `50-cloud-init.conf`!
2. **Blok `Match` Bersyarat**:
   `Match User|Group|Host|Address|LocalPort <pattern>` mencakup semua arahan berikut hingga `Match` atau `EOF` berikutnya.
   - **Aturan Penempatan**: Blok `Match` **harus** berada di bagian bawah `sshd_config`. Setiap arahan global yang ditempatkan *setelah* blok `Match` diserap ke dalam blok `Match` tersebut (atau ditolak).
   - Hanya sebagian arahan yang valid di dalam `Match` (misalnya, `PasswordAuthentication`, `AllowTcpForwarding`, `ForceCommand`, `ChrootDirectory`).
3. **Perilaku Validasi & Kesalahan**:
   - `sudo sshd -t`: Sintaks dan validasi semantik (keluar dari `0` jika valid).
   - `sudo sshd -T -C user=deploy,addr=10.10.0.5`: Membuang **konfigurasi efektif yang dievaluasi** untuk tuple koneksi yang tepat, membuktikan prioritas `Match` dan `Include`.
   - **Gagal-Tutup**: Sintaks yang rusak menyebabkan startup `sshd -t` dan `sshd` dibatalkan dengan status keluar bukan nol.

### 8.2 `sysctl.conf` / `sysctl.d/*.conf` — Konfigurasi Parameter Kernel

#### Tingkat Karakter & Mekanika Leksikal
- **Parser**: `systemd-sysctl` saat boot dan `sysctl --system` saat runtime; menulis langsung ke `/proc/sys/<path>`.
- **Pemetaan Kunci-ke-Jalur**: Titik (`.`) atau garis miring (`/`) pada peta kunci ke direktori di bawah `/proc/sys/`:
  `net.ipv4.ip_forward = 0` $\iff$ `echo 0 > /proc/sys/net/ipv4/ip_forward`.
  (Jika nama antarmuka jaringan itu sendiri berisi titik, misalnya VLAN `eth0.10`, Anda *harus* menggunakan garis miring: `net/ipv4/conf/eth0.10/rp_filter = 1`.)
- **Komentar & Abaikan Awalan**: `#` dan `;` memulai komentar. Mengawali kunci dengan `-` (misalnya, `-net.ipv6.conf.all.disable_ipv6 = 1`) memerintahkan `sysctl` untuk **mengabaikan `ENOENT`/kesalahan** jika modul kernel atau sysctl tersebut tidak ada.

#### Mekanika Tingkat Semantik (Kemenangan Pertandingan Terakhir)
- **Prioritas**: `systemd-sysctl` memindai `/etc/sysctl.d/*.conf`, `/run/sysctl.d/*.conf`, dan `/usr/lib/sysctl.d/*.conf`.
  - Jika dua direktori berisi *nama file yang sama*, `/etc/sysctl.d/` akan menggantikan `/usr/lib/sysctl.d/`.
  - Di berbagai nama file, file diurutkan secara leksikografis dan diterapkan secara berurutan—**kemenangan pertandingan terakhir** (`99-sea-hardening.conf` menggantikan `10-network-security.conf`).
- **Validasi**: `sudo sysctl -p /etc/sysctl.d/99-sea-hardening.conf` berlaku dan melaporkan kunci atau nilai apa pun yang tidak valid. Perhatikan bahwa `sysctl` **bukan** transaksional: kunci yang valid sebelum baris yang tidak valid masih ditulis ke `/proc/sys/`.

---

## 9. Instalasi dan Implementasi

Kami mendemonstrasikan pengerasan garis dasar SSH + Kernel + Host Firewall secara manual dan transparan, membandingkan konvensi keluarga Debian/Ubuntu dan RHEL.

### 9.1 Pengerasan Kernel (`sysctl`)
Buat `/etc/sysctl.d/99-sea-hardening.conf` (`0644`, `root:root`):

```ini
# Network stack hardening (anti-spoofing, anti-MITM, SYN flood mitigation)
net.ipv4.conf.all.rp_filter = 1
net.ipv4.conf.default.rp_filter = 1
net.ipv4.conf.all.accept_redirects = 0
net.ipv4.conf.default.accept_redirects = 0
net.ipv6.conf.all.accept_redirects = 0
net.ipv4.conf.all.send_redirects = 0
net.ipv4.conf.all.accept_source_route = 0
net.ipv4.icmp_echo_ignore_broadcasts = 1
net.ipv4.tcp_syncookies = 1
net.ipv4.tcp_rfc1337 = 1

# Kernel & memory hardening
kernel.kptr_restrict = 2
kernel.dmesg_restrict = 1
kernel.yama.ptrace_scope = 1
kernel.unprivileged_bpf_disabled = 1
fs.protected_hardlinks = 1
fs.protected_symlinks = 1
fs.suid_dumpable = 0
```


Segera terapkan:

```bash
sudo sysctl --system
```


### 9.2 Pengerasan SSH dengan SSH CA & FIDO2
1. **Buat CA Pengguna SSH offline** (di stasiun kerja admin atau KMS yang aman, jangan pernah di server target):
   ``` pesta
   ssh-keygen -t ed25519 -a 100 -f ~/.ssh/sea_user_ca -C "CA Pengguna LAUT"
   ```
2. **Menerapkan kunci publik CA ke server target**:
   ``` pesta
   sudo install -o root -g root -m 0644 sea_user_ca.pub /etc/ssh/ca.pub
   ```
3. **Konfigurasi `/etc/ssh/sshd_config.d/00-sea-hardening.conf`** (catatan `00-` memastikan kemenangan pertandingan pertama lebih diutamakan daripada default distro):
   - *Debian/Ubuntu*: layanannya adalah `ssh.service` (`/etc/ssh/sshd_config` termasuk `/etc/ssh/sshd_config.d/*.conf`).
   - *RHEL-family*: layanannya adalah `sshd.service` (`/etc/ssh/sshd_config` mencakup `/etc/ssh/sshd_config.d/*.conf` di RHEL 9; di RHEL 8 edit `/etc/ssh/sshd_config` secara langsung).

```text
# Authentication & Access Control
PermitRootLogin no
PasswordAuthentication no
KbdInteractiveAuthentication no
PubkeyAuthentication yes
AuthenticationMethods publickey
TrustedUserCAKeys /etc/ssh/ca.pub
AuthorizedPrincipalsFile /etc/ssh/auth_principals/%u
MaxAuthTries 3
LoginGraceTime 30
PermitEmptyPasswords no

# Cryptography (AEAD + PFS only)
KexAlgorithms curve25519-sha256,curve25519-sha256@libssh.org
Ciphers chacha20-poly1305@openssh.com,aes256-gcm@openssh.com
MACs hmac-sha2-512-etm@openssh.com,hmac-sha2-256-etm@openssh.com

# Attack Surface Reduction
X11Forwarding no
AllowAgentForwarding no
AllowTcpForwarding no
PermitTunnel no
ClientAliveInterval 300
ClientAliveCountMax 2
LogLevel VERBOSE
```


4. **Buat pemetaan utama** (`/etc/ssh/auth_principals/ops`, mode `0644`, `root:root`):
   ```teks
   ops-admin
   ```
5. **Validasi dan muat ulang**:
   ``` pesta
   sudo sshd -t && sudo systemctl reload sshd # atau 'ssh' di Debian/Ubuntu
   ```

### 9.3 Kontrol Akses Wajib (MAC): AppArmor vs SELinux
- **Debian/Ubuntu (AppArmor)**:
  - Periksa status: `sudo aa-status`
  - Terapkan profil: `sudo aa-enforce /etc/apparmor.d/usr.sbin.nginx`
- **Keluarga RHEL (SELinux)**:
  - Periksa status: `sestatus` / `getenforce` (harus `Enforcing`).
  - Atur penerapan secara permanen di `/etc/selinux/config` (`SELINUX=enforcing`, `SELINUXTYPE=targeted`).
  - Beri label port SSH khusus atau root web: `sudo semanage port -a -t ssh_port_t -p tcp 2222`.

### 9.4 Pengerasan TLS (Proxy Terbalik / Tingkat Web)
Terapkan hanya TLS 1.2/1.3, sandi AEAD, stapel OCSP, dan HSTS (mis., Nginx):

```nginx
ssl_protocols TLSv1.2 TLSv1.3;
ssl_ciphers ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384:ECDHE-ECDSA-CHACHA20-POLY1305:ECDHE-RSA-CHACHA20-POLY1305;
ssl_prefer_server_ciphers off; # Let TLS 1.3 clients pick ChaCha20/AES-GCM
ssl_stapling on;
ssl_stapling_verify on;
add_header Strict-Transport-Security "max-age=63072000; includeSubDomains" always;
```


### 9.5 Manajemen Rahasia & Manajemen Patch
- **Rahasia**: Jangan pernah menyimpan rahasia dalam variabel lingkungan (dapat dibaca melalui `/proc/<pid>/environ` atau `ps e`) atau tanda CLI (`ps aux`). Gunakan HashiCorp Vault / cloud KMS dengan `tmpfs` (`mode=0700`, `size=10M`) atau `systemd` `LoadCredential=` / `SetCredentialEncrypted=`.
- **Manajemen Tambalan**:
  - Prioritaskan menggunakan **CVSS** (keparahan) + **EPSS** (probabilitas eksploitasi) + **CISA KEV** (dieksploitasi secara aktif).
  - *Debian/Ubuntu*: `unattended-upgrades` (`/etc/apt/apt.conf.d/50unattended-upgrades`).
  - *Keluarga RHEL*: `dnf-automatic` (`/etc/dnf/automatic.conf`, `upgrade_type = security`).

---

## 10. Verifikasi

1. **Parameter Kernel**:
   ``` pesta
   sysctl kernel.kptr_restrict kernel.dmesg_restrict net.ipv4.tcp_syncookies
   # Diharapkan : = 2, = 1, = 1
   ```
2. **Konfigurasi Efektif SSH**:
   ``` pesta
   sudo sshd -T | grep -E 'izinrootlogin|otentikasi kata sandi|kunci pengguna tepercaya|sandi'
   # Yang diharapkan: tidak ada izinrootlogin, tidak ada otentikasi kata sandi, kunci pengguna tepercaya /etc/ssh/ca.pub
   ```
3. **Permukaan Serangan Jaringan**:
   ``` pesta
   sudo ss -tulnpe
   # Diharapkan: Hanya port yang dituju yang terikat (misalnya, 22, 443); tidak ada ikatan 0.0.0.0 untuk layanan internal.
   ```
4. **Verifikasi TLS**:
   ``` pesta
   openssl s_client -hubungkan localhost:443 -tls1_3 -singkat
   # Diharapkan: Versi protokol: TLSv1.3, Ciphersuite: TLS_AES_256_GCM_SHA384 (atau CHACHA20)
   ```
5. **Audit Dasar**:
   ``` pesta
   sistem audit sudo lynis --cepat
   # Periksa /var/log/lynis-report.dat untuk hardening_index dan peringatan lainnya.
   ```

---

## 11. Pemecahan masalah

### 11.1 Metode Diagnostik Rekayasa 10 Langkah Terstruktur
1. **Tentukan Gejalanya**: Nyatakan kegagalan yang sebenarnya (misalnya, `Permission denied (publickey)` vs `Connection refused` vs `EACCES`).
2. **Reproduksi & Isolasi**: Uji dengan tanda klien verbose (`ssh -vvv`, `curl -vvv`).
3. **Periksa Status Layanan & Soket**: `systemctl status sshd`, `ss -tulnp | grep 22`.
4. **Validasi Sintaks Konfigurasi & Prioritas Efektif**: `sshd -t`, `sshd -T -C user=...,addr=...`.
5. **Periksa Otentikasi & Log Sistem**: `journalctl -u sshd -n 50` atau `/var/log/auth.log` (Deb) / `/var/log/secure` (RHEL).
6. **Verifikasi Izin & Kepemilikan Sistem File**: Periksa `~/.ssh` (`0700`), `authorized_keys` (`0600`), `/etc/ssh/auth_principals/*` (`0644`).
7. **Periksa Penolakan MAC (SELinux / AppArmor)**: `ausearch -m avc -ts recent` (RHEL) atau `dmesg | grep apparmor` (Deb).
8. **Periksa Firewall Host & Jalur Jaringan**: `nft list ruleset`, `tcpdump -ni any port 22`.
9. **Periksa PAM & Status Rekening**: `passwd -S <user>`, penguncian `pam_faillock` (`faillock --user <user>`).
10. **Terapkan Perbaikan Minimal & Verifikasi Ulang**: Ubah variabel satu per satu dan uji ulang.

### 11.2 Mode Kegagalan Nyata
- **SSH `00-` vs `99-` Drop-in Precedence Trap**: Menempatkan `PasswordAuthentication no` di `99-hardening.conf` gagal jika `50-cloud-init.conf` menetapkan `PasswordAuthentication yes`, karena `sshd_config` adalah **kemenangan pertandingan pertama**. *Perbaikan*: Gunakan awalan `00-`.
- **SELinux Memblokir Port SSH Non-Standar**: Mengubah `Port 2222` di `sshd_config` menyebabkan `sshd` gagal mengikat dengan `Permission denied` di RHEL. *Perbaikan*: `semanage port -a -t ssh_port_t -p tcp 2222`.
- **Izin `AuthorizedPrincipalsFile` Rusak**: Jika `/etc/ssh/auth_principals/` dapat ditulis oleh dunia atau dimiliki oleh pengguna non-root, `sshd` secara diam-diam menolak sertifikat tersebut. *Perbaikan*: `chown root:root` dan `chmod 0755` pada direktori, `0644` pada file.
- **`rp_filter = 1` Menjatuhkan Perutean Asimetris**: Pemfilteran Jalur Terbalik yang Ketat menjatuhkan paket yang valid pada host multi-home dengan rute asimetris. *Perbaikan*: Gunakan mode longgar (`rp_filter = 2`) pada router multi-homed, `1` pada host single-home.

---

## 12. Keamanan

- **Melindungi Kunci Pribadi SSH CA**: Kunci pribadi SSH CA (`sea_user_ca`) adalah aset permata mahkota; siapa pun yang memilikinya dapat membuat sertifikat yang valid untuk kepala sekolah mana pun. Simpan di HSM, Vault SSH Secrets Engine, atau YubiKey offline dengan celah udara, jangan pernah di server target.
- **Menghindari Lockout Selama Pengerasan**: Selalu biarkan sesi root/sudo yang aktif dan terverifikasi tetap terbuka saat menguji perubahan `sshd_config` atau `nftables`, dan gunakan `sshd -t` sebelum memuat ulang.
- **Rahasia dalam Memori**: Pasang direktori pementasan rahasia sebagai `tmpfs` dengan `nosuid,nodev,noexec` dan izin terbatas (`0700`), dan jangan pernah memasukkan rahasia ke dalam lapisan kontainer OCI atau baris `/etc/systemd/system/*.service` `Environment=` (yang dapat dibaca dunia melalui `systemctl show`).

---

## 13. Rekayasa Lanjutan

- **Segmentasi mikro & eBPF**: Skala iptables/nftables tradisional buruk di ribuan titik akhir kontainer dinamis. Cilium/eBPF melampirkan program di `tc` dan kait soket (`sockops`) untuk penegakan kebijakan berbasis identitas O(1) tanpa kehabisan jalur.
- **Kernel Livepatching**: `kpatch` (RHEL) dan `canonical-livepatch` (Ubuntu) menambal CVE kernel penting di memori tanpa melakukan boot ulang, sehingga menjaga SLA uptime di antara jendela pemeliharaan terjadwal.
- **Akar Kepercayaan Perangkat Keras**: Boot Terukur (TPM 2.0) + Boot Aman + LUKS2 terikat ke TPM PCR (`systemd-cryptenroll --tpm2-device=auto`) mencegah gangguan disk offline dan serangan Evil Maid.

---

## 14. Laboratorium

### Lab 1: Otoritas Sertifikat SSH, FIDO2/Hardened `sshd`, dan Injeksi Kesalahan

1. **Tujuan Pembelajaran**: Menerapkan CA Pengguna SSH dengan sertifikat yang berumur pendek, memperkuat `sshd_config` menggunakan drop-in kemenangan pertandingan pertama, dan mendiagnosis kegagalan otentikasi/MAC yang disuntikkan.
2. **Pengetahuan yang Diperlukan**: Dasar-dasar SSH, izin file Linux, `systemd`, `journalctl`.
3. **Lingkungan yang Diperlukan**: 2 VM Linux (KVM/QEMU atau libvirt): `ca-admin` (klien/CA) dan `target-host` (Ubuntu 24.04 atau RHEL 9).
4. **Topologi Jaringan/Sistem**:
   ```
   [ca-admin: 192.168.122.10] ---- (virbr0: 192.168.122.0/24) ----> [host-target: 192.168.122.20:22]
   ```
5. **Rencana Pengalamatan & Penamaan**: `ca-admin` (`192.168.122.10`), `target-host` (`192.168.122.20`), pengguna `ops` di `target-host`.
6. **Kondisi Awal**: `target-host` baru dengan `openssh-server` berjalan dan pengguna `ops` dibuat.
7. **Tugas**:
   - Pada `ca-admin`: Hasilkan CA (`ssh-keygen -t ed25519 -f ~/sea_ca`) dan kunci pengguna (`ssh-keygen -t ed25519 -f ~/.ssh/ops_key`).
   - Tanda tangan `ops_key.pub` untuk pokok `ops-admin` berlaku 2 jam: `ssh-keygen -s ~/sea_ca -I "lab-ops" -n ops-admin -V +2h ~/.ssh/ops_key.pub`.
   - Pada `target-host`: Salin `sea_ca.pub` ke `/etc/ssh/ca.pub`, konfigurasikan `/etc/ssh/sshd_config.d/00-sea-hardening.conf` (Bagian 9.2), buat `/etc/ssh/auth_principals/ops` yang berisi `ops-admin`, validasi dengan `sshd -t`, dan muat ulang `sshd`.
8. **Perilaku yang Diharapkan**: `ssh -i ~/.ssh/ops_key ops@192.168.122.20` berhasil tanpa kata sandi atau entri `authorized_keys`.
9. **Perintah Verifikasi & Hasil yang Diharapkan**:
   - `ssh-keygen -L -f ~/.ssh/ops_key-cert.pub` -> `Principals: ops-admin`, `Valid: from ... to ...`.
   - `sudo journalctl -u sshd -n 10` -> `Accepted publickey for ops ... ID lab-ops (serial 0) CA ED25519 SHA256:...`.
10. **Skenario Kegagalan (Injeksi Kesalahan yang Disengaja)**:
    - *Kesalahan A*: Ganti nama `00-sea-hardening.conf` menjadi `99-sea-hardening.conf` sedangkan `50-cloud-init.conf` memiliki `PasswordAuthentication yes`. Amati `sshd -T | grep passwordauthentication` mengembalikan `yes`.
    - *Kesalahan B*: Ubah konten `/etc/ssh/auth_principals/ops` menjadi `wrong-principal` dan coba login.
    - *Kesalahan C*: Tanda tangani sertifikat dengan `-V -2h:-1h` (sudah kedaluwarsa) dan coba login.
11. **Panduan Mengatasi Masalah Sistematis**:
    - Jalankan `ssh -vvv -i ~/.ssh/ops_key ops@192.168.122.20` (perhatikan `Server accepts key` vs `Permission denied`).
    - Pada `target-host`, periksa `journalctl -u sshd` (`Certificate invalid: expired` untuk Kesalahan C; `Authentication refused: bad principals` untuk Kesalahan B).
    - Jalankan `sudo sshd -T` untuk mendeteksi penggantian prioritas pada Kesalahan A.
12. **Pembersihan dan Pemulihan**: Pulihkan `00-sea-hardening.conf`, perbaiki `/etc/ssh/auth_principals/ops`, tanda tangani ulang sertifikat yang valid, dan verifikasi login.
13. **Eksperimen Lebih Lanjut**: Tambahkan `-O force-command="/usr/bin/uptime"` saat menandatangani sertifikat terbatas dan verifikasi penegakan perintah.

---

## 15. Penilaian

Dipetakan ke Tingkat Kompetensi 1–5:
- **Level 1 (Penarikan Dasar)**: Jelaskan triad CIA, bedakan DAC dari MAC, dan identifikasi apa yang diperiksa `sshd -t`.
- **Level 2 (Implementasi Terpandu)**: Terapkan file pengerasan `sysctl.d` dan konfigurasikan `sshd_config` untuk menonaktifkan login root dan autentikasi kata sandi.
- **Level 3 (Analisis Independen)**: Dengan keluaran `ss -tulnpe` dan laporan `lynis`, lakukan analisis permukaan serangan dan perbaiki 3 temuan teratas tanpa merusak layanan aktif.
- **Level 4 (Diagnosis & Arsitektur Kesalahan)**: Diagnosis mengapa sertifikat SSH CA gagal diautentikasi ketika `sshd -t` lolos (misalnya, prioritas `Match`, jendela `Valid` yang kedaluwarsa, atau penolakan konteks SELinux) menggunakan `sshd -T` dan `journalctl`.
- **Level 5 (Desain Sistem)**: Merancang pipeline akses jarak jauh dan rahasia Zero Trust untuk lingkungan Linux multi-tingkat (bastion + SSH CA + FIDO2 + KMS/Vault + eBPF/nftables mikrosegmentasi) dan membenarkan setiap kontrol terhadap ancaman STRIDE.

---

## 16. Referensi

1. **NIST SP 800-207**: *Zero Trust Architecture* (Institut Standar dan Teknologi Nasional, 2020).
2. **NIST SP 800-123**: *Panduan Keamanan Server Umum* (NIST).
3. **RFC 4251–4254**: *Arsitektur Protokol Secure Shell (SSH), Otentikasi, Transportasi, dan Protokol Koneksi* (IETF, 2006).
4. **RFC 8446**: *Protokol Transport Layer Security (TLS) Versi 1.3* (IETF, 2018).
5. **RFC 5280**: *Sertifikat Infrastruktur Kunci Publik Internet X.509 dan Profil CRL* (IETF, 2008).
6. **Halaman Manual Linux**: `sshd_config(5)`, `ssh-keygen(1)`, `sysctl(8)`, `sysctl.conf(5)`, `ss(8)`, `pam(8)`, `selinux(8)`, `apparmor(7)`.
7. **Dokumentasi Kernel Linux**: `Documentation/admin-guide/sysctl/net.rst` dan `Documentation/admin-guide/sysctl/kernel.rst`.
8. **Tolok Ukur CIS**: *Tolok Ukur Linux Independen Distribusi CIS* & *Tolok Ukur CIS Ubuntu/Red Hat Enterprise Linux* (Pusat Keamanan Internet).
9. **OWASP**: *Lembar Cheat Keamanan Lapisan Transportasi* & *Lembar Cheat Manajemen Rahasia* (OWASP Foundation).
