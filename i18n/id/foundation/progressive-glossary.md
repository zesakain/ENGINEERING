---
i18n:
  source: foundation/progressive-glossary.md
  source_hash: d4837ce02bf5
  status: translated
---

# Glosarium Teknis Progresif

> **Cara Menggunakan Glosarium Ini**: Setiap istilah dalam glosarium ini didefinisikan dalam **6 dimensi terstruktur** sehingga Anda tidak akan terjebak pada definisi abstrak. Saat Anda menemukan istilah asing di mana pun di akademi, temukan istilah tersebut di sini untuk memahami maknanya dalam bahasa Inggris sederhana, definisi teknis formalnya, keberadaannya dalam sistem nyata, dan jebakan umum apa yang harus dihindari.

---

## 1. Landasan Perangkat Keras & Komputasi

### Sedikit
1. **Nama Lengkap**: Digit Biner.
2. **Arti Sederhana**: Informasi terkecil yang dapat disimpan oleh komputer, seperti satu tombol lampu yang ON (1) atau OFF (0).
3. **Definisi Teknis Formal**: Unit dasar informasi dalam teori informasi dan komputasi, mewakili keadaan logis dengan salah satu dari dua kemungkinan nilai, biasanya $0$ atau $1$.
4. **Konteks Sistem Dunia Nyata**: Level tegangan fisik pada jejak papan sirkuit atau muatan mikroskopis yang terperangkap dalam sel memori flash NAND.
5. **Contoh Praktis**: Bendera biner: `0` (dinonaktifkan) atau `1` (diaktifkan).
6. **Kesalahpahaman Umum**: Bit yang membingungkan ($b$) dengan Byte ($B$). Kecepatan jaringan diukur dalam bit per detik (misalnya 100 Mbps), sedangkan ukuran file dalam Byte (100 MB). Bagilah bit dengan 8 untuk mendapatkan Byte.

### Byte
1. **Nama Lengkap**: Byte (oktet).
2. **Arti Biasa**: Sekelompok 8 bit yang dikelompokkan bersama untuk mewakili satu huruf, simbol angka, atau angka dari 0 hingga 255.
3. **Definisi Teknis Formal**: Urutan 8 bit yang berdekatan yang diproses sebagai unit memori yang dapat dialamatkan di sebagian besar arsitektur komputer.
4. **Konteks Sistem Dunia Nyata**: Unit memori terkecil yang dapat dibaca atau ditulis secara individual oleh CPU menggunakan alamat memori.
5. **Contoh Praktis**: Huruf ASCII `'A'` disimpan dalam memori sebagai biner `01000001` (heksadesimal `0x41`, desimal 65).
6. **Kesalahpahaman Umum**: Berpikir 1 Kilobyte sama dengan 1.000 Byte dalam memori komputer. Dalam komputasi biner, $1\text{ KiB} = 2^{10} = 1,024\text{ Bytes}$.

### CPU
1. **Nama Lengkap**: Unit Pemrosesan Pusat.
2. **Arti Sederhana**: "Otak" dan mesin utama komputer yang mengambil dan menjalankan instruksi satu per satu.
3. **Definisi Teknis Formal**: Sirkuit elektronik di dalam komputer yang menjalankan instruksi program komputer dengan melakukan operasi aritmatika dasar, logika, pengendalian, dan input/output (I/O).
4. **Konteks Sistem Dunia Nyata**: Chip silikon pusat (misalnya, Intel Xeon, AMD EPYC) dipasang pada soket motherboard di bawah heatsink pendingin.
5. **Contoh Praktis**: Diperiksa di Linux melalui perintah `lscpu`.
6. **Kesalahpahaman Umum**: Membingungkan seluruh casing komputer (menara) dengan "CPU". CPU hanyalah satu mikrochip silikon di dalamnya.

### RAM
1. **Nama Lengkap**: Memori Akses Acak.
2. **Arti Sederhana**: Ruang kerja cepat dan sementara tempat komputer menyimpan program dan dokumen yang sedang Anda kerjakan. Saat Anda mematikan daya, semua yang ada di RAM akan hilang.
3. **Definisi Teknis Formal**: Memori baca-tulis dinamis semikonduktor yang mudah menguap yang memungkinkan data yang disimpan diakses dalam urutan acak secara langsung dengan latensi rendah yang seragam.
4. **Konteks Sistem Dunia Nyata**: Stik memori DIMM dicolokkan ke slot motherboard, menyediakan kapasitas pengoperasian 8 GB hingga 256 GB untuk proses yang berjalan.
5. **Contoh Praktis**: Diperiksa di Linux menggunakan `free -h` atau `vmstat`.
6. **Kesalahpahaman Umum**: Menganggap memiliki lebih banyak RAM membuat komputer lebih cepat secara otomatis. Menambahkan RAM hanya membantu jika beban kerja Anda sebelumnya habis dan berpindah ke disk.

###UEFI/BIOS
1. **Nama Lengkap**: Antarmuka Firmware Extensible Terpadu / Sistem Input/Output Dasar.
2. **Arti Sederhana**: Program startup tingkat rendah dibakar menjadi sebuah chip kecil pada motherboard yang membangunkan perangkat keras dan memulai Linux ketika Anda menekan tombol daya.
3. **Definisi Teknis Formal**: Spesifikasi antarmuka firmware non-volatil yang menginisialisasi perangkat keras sistem selama proses booting dan menyediakan layanan runtime untuk sistem operasi.
4. **Konteks Sistem Dunia Nyata**: Berada dalam chip EEPROM flash; dieksekusi oleh CPU segera setelah power-on di-reset.
5. **Contoh Praktis**: Dikonfigurasi melalui layar pengaturan perangkat keras (ditekan melalui Del atau F2 saat startup); mencatat detail boot ke `dmesg`.
6. **Kesalahpahaman Umum**: Menganggap sistem operasi mengontrol urutan penyalaan awal. Firmware UEFI dijalankan terlebih dahulu, memeriksa perangkat keras (POST), dan kemudian menyerahkan eksekusi ke bootloader (GRUB).

---

## 2. Sistem Operasi & Arsitektur Linux

### Kernel
1. **Nama Lengkap**: Kernel Sistem Operasi.
2. **Arti Sederhana**: Mesin inti sistem operasi yang berjalan secara permanen di memori komputer, bertindak sebagai bos tertinggi yang mengontrol perangkat keras dan menegakkan aturan antar aplikasi.
3. **Definisi Teknis Formal**: Modul pusat sistem operasi yang berada secara permanen di memori dengan status CPU istimewa (Ring 0), mengelola interaksi perangkat keras tingkat rendah, siklus hidup proses, alokasi memori, sistem file, dan driver perangkat.
4. **Konteks Sistem Dunia Nyata**: File `/boot/vmlinuz-*` dimuat ke dalam RAM oleh GRUB saat startup sistem.
5. **Contoh Praktis**: Diperiksa melalui `uname -r` (mis., `Linux 6.1.0-28-amd64`).
6. **Kesalahpahaman Umum**: Menganggap "Linux" adalah keseluruhan sistem operasi. Linux secara teknis hanyalah kernel; utilitas, perpustakaan, dan lingkungan desktop berasal dari proyek GNU dan pengelola distribusi (Debian, Ubuntu, Red Hat).

### Proses
1. **Nama Lengkap**: Proses Sistem Operasi.
2. **Arti Biasa**: Contoh program yang sedang berjalan yang sedang dijalankan di memori.
3. **Definisi Teknis Formal**: Mesin virtual yang menjalankan program yang terdiri dari ruang alamat, status eksekusi (register, penghitung program), dan deskriptor sumber daya yang dikelola kernel.
4. **Konteks Sistem Dunia Nyata**: Setiap layanan, skrip, atau daemon latar belakang yang berjalan dilacak dalam tabel proses kernel dan diberi ID Proses unik (**PID**).
5. **Contoh Praktis**: Diperiksa dengan `ps aux` atau `top`; dipantau di `/proc/<PID>/`.
6. **Kesalahpahaman Umum**: Menganggap file program pada disk dan suatu proses adalah hal yang sama. Program adalah file inert yang ada di SSD Anda; suatu proses adalah program yang dihidupkan dalam RAM dengan eksekusi CPU aktif.

### Panggilan Sistem (Syscall)
1. **Nama Lengkap**: Panggilan Sistem.
2. **Arti Sederhana**: Permintaan formal dan aman yang dikirimkan aplikasi ke kernel yang memintanya melakukan pekerjaan perangkat keras (seperti menulis file ke disk atau mengirim paket jaringan).
3. **Definisi Teknis Formal**: Antarmuka terprogram yang digunakan oleh aplikasi mode pengguna tanpa hak istimewa untuk meminta layanan dengan hak istimewa dari kernel sistem operasi.
4. **Konteks Sistem Dunia Nyata**: Persimpangan batas antara CPU Ring 3 (Ruang Pengguna) dan Ring 0 (Ruang Kernel).
5. **Contoh Praktis**: Syscall Linux yang umum mencakup `read()`, `write()`, `open()`, `fork()`, `execve()`, dan `socket()`. Diperiksa langsung dengan `strace ls`.
6. **Kesalahpahaman Umum**: Meyakini aplikasi pengguna dapat menulis langsung ke sektor disk. Tidak ada aplikasi pengguna yang dapat menyentuh perangkat keras fisik secara langsung tanpa izin kernel melalui panggilan sistem.

### FHS
1. **Nama Lengkap**: Standar Hierarki Sistem File.
2. **Arti Sederhana**: Buku aturan standar yang menentukan lokasi file dan direktori tertentu harus ditempatkan di setiap sistem Linux (seperti `/etc` untuk konfigurasi dan `/var/log` untuk log).
3. **Definisi Teknis Formal**: Spesifikasi referensi formal yang mendefinisikan struktur direktori dan konten direktori dalam distribusi Linux.
4. **Konteks Sistem Dunia Nyata**: Mengatur pohon direktori akar (`/bin`, `/etc`, `/home`, `/var`, `/tmp`, dll.).
5. **Contoh Praktis**: Konfigurasi sistem selalu ditempatkan di `/etc/` (mis., `/etc/hosts`, `/etc/resolv.conf`).
6. **Kesalahpahaman Umum**: Berpikir Linux memiliki huruf drive seperti `C:\` dan `D:\`. Linux menyatukan semua disk dan partisi fisik ke dalam satu pohon direktori yang berasal dari `/`.

### sistemd
1. **Nama Lengkap**: systemd (Daemon Manajemen Sistem).
2. **Arti Sederhana**: Pengawas latar belakang utama di Linux modern yang mem-boot sistem, memulai layanan dalam urutan yang benar, dan memulai ulang jika terjadi error.
3. **Definisi Teknis Formal**: Manajer sistem dan layanan untuk sistem operasi Linux, bertindak sebagai ID Proses 1 (PID 1) dan menyediakan paralelisasi agresif, aktivasi soket/D-Bus, dan pelacakan proses melalui cgroup Linux.
4. **Konteks Sistem Dunia Nyata**: Proses ruang pengguna pertama yang dimulai oleh kernel Linux; controls all daemons via `systemctl`.
5. **Contoh Praktis**: `sudo systemctl status nginx` atau `journalctl -u nginx -f`.
6. **Kesalahpahaman Umum**: Membingungkan `systemctl` (alat CLI pengguna) dengan `systemd` (daemon init latar belakang).

---

## 3. Command Line & Shell Fundamentals

### Cangkang
1. **Nama Lengkap**: Command Line Shell (mis., Bash, Zsh).
2. **Arti Biasa**: Program penerjemah berbasis teks yang membaca apa yang Anda ketik di terminal, menjalankan perintah, dan menampilkan hasilnya.
3. **Definisi Teknis Formal**: Penerjemah baris perintah yang menyediakan antarmuka pengguna untuk mengakses layanan sistem operasi dan menjalankan skrip.
4. **Konteks Sistem Dunia Nyata**: Biasanya `/bin/bash` atau `/usr/bin/zsh`, diluncurkan secara otomatis saat Anda membuka terminal atau terhubung melalui SSH.
5. **Contoh Praktis**: Mengevaluasi variabel seperti `echo $USER` atau mengeksekusi pipeline seperti `cat file | grep text`.
6. **Kesalahpahaman Umum**: Membingungkan jendela terminal (kotak GUI) dengan shell (program di dalam perintah membaca).

### Pipa (`|`)
1. **Nama Lengkap**: Operator Saluran Pipa.
2. **Arti Sederhana**: Konektor yang mengambil keluaran dari satu perintah dan menyalurkannya secara langsung sebagai masukan ke perintah berikutnya, seperti pipa ledeng yang menghubungkan dua tangki air.
3. **Definisi Teknis Formal**: Mekanisme komunikasi antar-proses yang diimplementasikan sebagai aliran byte FIFO searah dalam memori kernel yang menghubungkan stdout dari proses $A$ ke stdin dari proses $B$.
4. **Konteks Sistem Dunia Nyata**: Menghindari pembuatan file sementara pada disk saat memfilter atau mengubah data teks.
5. **Contoh Praktis**: `dmesg | grep -i error | head -n 5`.
6. **Kesalahpahaman Umum**: Menganggap perintah kedua menunggu hingga perintah pertama selesai sepenuhnya sebelum memulai. Linux menjalankan kedua perintah secara bersamaan di memori, mengalirkan data saat diproduksi.

### Kode Keluar
1. **Nama Lengkap**: Kode Status Keluar Proses.
2. **Arti Biasa**: Angka tersembunyi (dari 0 hingga 255) yang dikembalikan oleh setiap perintah setelah selesai untuk memberi tahu shell apakah perintah tersebut berhasil atau gagal.
3. **Definisi Teknis Formal**: Nilai bilangan bulat yang dikembalikan oleh proses anak ke proses induknya setelah penghentian melalui panggilan sistem `exit()`.
4. **Konteks Sistem Dunia Nyata**: Berdasarkan standar UNIX universal, **`0` berarti sukses**; nilai apa pun yang bukan nol ($1$ hingga $255$) menunjukkan kesalahan.
5. **Contoh Praktis**: Diperiksa di Bash segera setelah menjalankan perintah menggunakan `echo $?`.
6. **Kesalahpahaman Umum**: Dengan asumsi `0` berarti "salah" atau "gagal" karena 0 salah dalam logika pemrograman. Dalam kode keluar UNIX, 0 berarti tidak terjadi kesalahan (berhasil).

---

## 4. Jaringan & Protokol

### Alamat IP
1. **Nama Lengkap**: Alamat Protokol Internet.
2. **Arti Sederhana**: Nomor telepon logis unik atau alamat jalan yang ditetapkan ke kartu jaringan komputer sehingga komputer lain dapat mengirim pesan ke kartu tersebut.
3. **Definisi Teknis Formal**: Label numerik yang ditetapkan untuk setiap perangkat yang terhubung ke jaringan komputer yang menggunakan Protokol Internet untuk komunikasi (32-bit di IPv4, 128-bit di IPv6).
4. **Konteks Sistem Dunia Nyata**: Alamat logis Lapisan 3 (Lapisan Jaringan) yang dikonfigurasi pada antarmuka jaringan (misalnya, `eth0: 10.0.1.10/24`).
5. **Contoh Praktis**: Diperiksa dengan `ip a` atau `ip route`.
6. **Kesalahpahaman Umum**: Mengira alamat IP adalah milik casing komputer itu sendiri. Alamat IP milik pengontrol antarmuka jaringan (NIC) tertentu. Server dengan 3 port jaringan memiliki setidaknya 3 alamat IP berbeda.

### Alamat MAC
1. **Nama Lengkap**: Alamat Kontrol Akses Media.
2. **Arti Sederhana**: Nomor seri fisik permanen yang dimasukkan ke dalam kartu jaringan di pabrik, digunakan untuk mengidentifikasi perangkat pada kabel atau sakelar lokal yang sama.
3. **Definisi Teknis Formal**: Pengidentifikasi fisik unik 48-bit (6-byte) yang ditetapkan ke pengontrol antarmuka jaringan untuk komunikasi pada lapisan data link (Layer 2) dari segmen jaringan.
4. **Konteks Sistem Dunia Nyata**: Dievaluasi oleh switch Ethernet lokal untuk meneruskan frame antar perangkat tetangga.
5. **Contoh Praktis**: `52:54:00:12:34:56`. Dilihat di `ip link` atau beralih tabel alamat MAC.
6. **Kesalahpahaman Umum**: Menganggap alamat MAC berpindah melalui Internet ke Google. Alamat MAC dihapus dan diganti pada setiap hop router; mereka hanya ada di tautan fisik lokal.

### Masker Subnet & CIDR
1. **Nama Lengkap**: Subnetwork Mask / Perutean Antar-Domain Tanpa Kelas.
2. **Arti Biasa**: Garis pemisah yang memberi tahu komputer bagian mana dari alamat IP-nya yang mewakili lingkungan (ID jaringan) dan bagian mana yang mewakili rumah individu (ID host).
3. **Definisi Teknis Formal**: Bitmask 32-bit yang digunakan di IPv4 untuk membagi alamat IP menjadi komponen jaringan dan host, direpresentasikan dalam CIDR sebagai `/prefix_length` (jumlah 1-bit di depan).
4. **Konteks Sistem Dunia Nyata**: Dikonfigurasi dalam tabel perutean dan file netplan/antarmuka (misalnya, `/24` = `255.255.255.0`).
5. **Contoh Praktis**: Di `10.0.1.10/24`, IP apa pun yang dimulai dengan `10.0.1.` bersifat lokal. IP yang dimulai dengan `10.0.2.` bersifat jarak jauh dan harus dikirim ke Gerbang Default.
6. **Kesalahpahaman Umum**: Meyakini subnetting mengurangi kecepatan lalu lintas jaringan. Subnetting membatasi domain siaran dan mengatur tabel perutean, meningkatkan efisiensi dan keamanan jaringan.

### TCP vs.UDP
1. **Nama Lengkap**: Protokol Kontrol Transmisi vs. Protokol Datagram Pengguna.
2. **Arti Sederhana**: TCP adalah panggilan telepon tersertifikasi di mana kedua belah pihak mengonfirmasi bahwa mereka mendengar satu sama lain dan mengirim ulang kata-kata yang hilang. UDP adalah pengumuman megafon dimana kata-kata diteriakkan satu kali; jika seseorang melewatkan satu kata pun, itu tidak diulangi.
3. **Definisi Teknis Formal**: TCP adalah protokol Layer 4 aliran byte yang berorientasi koneksi dan andal dengan kontrol aliran dan transmisi ulang. UDP adalah protokol datagram yang tidak memiliki koneksi, minimal, dan tidak dapat diandalkan dengan overhead minimal.
4. **Konteks Sistem Dunia Nyata**: TCP digunakan untuk Web (HTTP/HTTPS), SSH, Email (SMTP), dan Transfer File. UDP digunakan untuk kueri DNS, streaming video, VoIP, dan bermain game.
5. **Contoh Praktis**: Diperiksa melalui `ss -tulpn` (`-t` = TCP, `-u` = UDP).
6. **Kesalahpahaman Umum**: Menganggap UDP "buruk" karena tidak dapat diandalkan. UDP sengaja dibuat ringan; latensi rendah lebih penting untuk panggilan suara daripada mengirimkan ulang paket audio terlambat 200 milidetik.

### DNS
1. **Nama Lengkap**: Sistem Nama Domain.
2. **Arti Sederhana**: Buku telepon Internet di seluruh dunia yang menerjemahkan nama situs web yang ramah manusia (seperti `google.com` atau `mail.corp.internal`) menjadi alamat IP yang ramah mesin (seperti `142.250.190.46` atau `10.0.1.10`).
3. **Definisi Teknis Formal**: Sistem penamaan hierarkis dan terdesentralisasi untuk komputer, layanan, atau sumber daya lain yang terhubung ke Internet atau jaringan pribadi, yang beroperasi terutama melalui port UDP/TCP 53.
4. **Konteks Sistem Dunia Nyata**: Resolver yang dikonfigurasi di `/etc/resolv.conf`; server otoritatif menjalankan daemon seperti BIND9 (`named`) atau Unbound.
5. **Contoh Praktis**: Diuji dengan `dig @10.0.1.10 mail.corp.internal A`.
6. **Kesalahpahaman Umum**: Meyakini DNS hanya untuk situs web. DNS menyelesaikan server email (data MX), pencarian IP terbalik (PTR), lokasi layanan (SRV), dan kunci kepemilikan domain (TXT/DKIM).

---

## 5. Daemon Keamanan & Infrastruktur

### Firewall (`nftables`/`iptables`)
1. **Nama Lengkap**: Filter Paket Jaringan.
2. **Arti Sederhana**: Seorang penjaga keamanan yang berdiri di depan pintu jaringan yang memeriksa setiap paket yang datang atau berangkat dan memutuskan apakah akan mengizinkannya masuk, menolaknya, atau menjatuhkannya secara diam-diam.
3. **Definisi Teknis Formal**: Subsistem keamanan jaringan berstatus yang berada di tumpukan jaringan kernel Linux (Netfilter) yang memantau dan mengontrol lalu lintas jaringan masuk dan keluar berdasarkan aturan keamanan yang telah ditentukan.
4. **Konteks Sistem Dunia Nyata**: Dikonfigurasi melalui `/etc/nftables.conf` dan dikelola menggunakan `nft list ruleset`.
5. **Contoh Praktis**: `nft add rule inet filter input tcp dport 22 accept`.
6. **Kesalahpahaman Umum**: Mengira firewall mencegah sandi disusupi atau bug perangkat lunak lapisan aplikasi. Firewall hanya mengontrol alamat IP dan port; ia tidak dapat mengetahui apakah paket HTTP yang valid berisi serangan injeksi SQL.

### Proksi Terbalik & Penyeimbang Beban
1. **Nama Lengkap**: Reverse Proxy / Load Balancer (misalnya Nginx, HAProxy).
2. **Arti Sederhana**: Resepsionis di meja depan sebuah perusahaan. Pengunjung eksternal tidak pernah berbicara langsung dengan pekerja back-office (server aplikasi); resepsionis menerima pengunjung, memeriksa kredensial mereka, dan mengarahkan mereka ke pekerja yang tersedia.
3. **Definisi Teknis Formal**: Server perantara yang mengambil sumber daya atas nama klien dari satu atau lebih server asal backend, menyediakan penghentian SSL, caching, kompresi, dan distribusi permintaan.
4. **Konteks Sistem Dunia Nyata**: Nginx mendengarkan pada port publik 80/443, memproksi permintaan ke node backend pribadi (`10.0.2.11:8080`, `10.0.2.12:8080`).
5. **Contoh Praktis**: `proxy_pass http://backend_cluster;` di `nginx.conf`.
6. **Kesalahpahaman Umum**: Membingungkan proksi penerusan (digunakan oleh karyawan untuk menjelajahi web) dengan proksi terbalik (digunakan oleh klien eksternal untuk mengakses server web internal).

###LDAP
1. **Nama Lengkap**: Protokol Akses Direktori Ringan.
2. **Arti Sederhana**: Buku alamat perusahaan dan direktori login terpusat yang memungkinkan karyawan menggunakan satu nama pengguna dan kata sandi di ratusan server, sistem email, dan aplikasi web yang berbeda.
3. **Definisi Teknis Formal**: Protokol aplikasi terbuka dan netral vendor untuk mengakses dan memelihara layanan informasi direktori terdistribusi melalui jaringan IP, yang disusun dalam pohon hierarki (DIT).
4. **Konteks Sistem Dunia Nyata**: OpenLDAP (`slapd`) mendengarkan pada port TCP 389 (atau 636 untuk LDAPS); ditanyakan oleh Postfix, Dovecot, Linux PAM, dan Nginx.
5. **Contoh Praktis**: Diperiksa dengan `ldapsearch -x -H ldap://10.0.1.10 -b "dc=corp,dc=internal"`.
6. **Kesalahpahaman Umum**: Menganggap LDAP adalah database SQL relasional standar. LDAP sangat dioptimalkan untuk kueri baca berkecepatan tinggi dan pencarian hierarki, bukan penulisan transaksional massal yang sering dilakukan.
