---
i18n:
  source: laboratories/failure-scenarios/fault-injection-catalog.md
  source_hash: 78203926c2b1
  status: translated
---

# Katalog Injeksi Kesalahan (14 Skenario Kegagalan Infrastruktur Inti)

Katalog ini mendokumentasikan 14 sistem Linux dunia nyata dan skenario kegagalan rekayasa jaringan frekuensi tinggi. Setiap entri menyediakan **Metode Injeksi** yang terkontrol, **Gejala yang Diamati**, **Alur Kerja Diagnostik** terstruktur (mengikuti isolasi OSI/jalur kernel/lapisan layanan), dan **Root Cause**.

---

## Indeks Ringkasan

| # | Skenario | Lapisan / Domain | Alat Diagnostik Utama |
| :--- | :--- | :--- | :--- |
| 1 | Subnet Mask Salah | Jaringan L2/L3 | `ip addr`, `ip route`, `arping`, `tcpdump` |
| 2 | Gerbang Default Tidak Ada | Perutean L3 | `ip route get`, `traceroute`, `ip -4 route` |
| 3 | Delegasi DNS Rusak | DNS / Resolusi | `dig +trace`, `delv`, `named-checkzone` |
| 4 | Pengurutan Aturan Firewall | Penyaringan Paket (`nftables`) | `nft list ruleset`, `nft monitor trace` |
| 5 | NAT Rusak / Asimetris | Koneksi Netfilter / NAT | `conntrack -L`, `tcpdump -ni any`, `nft list table ip nat` |
| 6 | Rantai Sertifikat X.509 Tidak Valid / Kedaluwarsa | TLS/PKI | `openssl s_client`, `openssl x509`, `update-ca-certificates` |
| 7 | Skema OpenLDAP / Kegagalan ACL | Layanan Direktori (`slapd`) | `ldapsearch -d 1`, `slapcat -n 0`, `sssctl` |
| 8 | Kegagalan Otentikasi Pengiriman SMTP | Transfer Surat (Postfix/Dovecot) | `swaks`, `postconf -n`, `/var/log/mail.log` |
| 9 | Kegagalan Pemetaan Kotak Surat IMAP | Pengiriman Surat (Dovecot/LMTP) | `doveadm user`, `postmap -q`, `ls -l /var/vmail` |
| 10 | Nginx Reverse-Proxy / Kesalahan FastCGI | Tingkat Web / Aplikasi | `nginx -t`, `/var/log/nginx/error.log`, `ss -xlnp` |
| 11 | Kegagalan Kesehatan Backend HAProxy | Penyeimbangan Beban (L7) | `socat /run/haproxy/admin.sock`, `curl -i`, `haproxy.log` |
| 12 | Ketergantungan Unit `systemd` Rusak | Init / Manajemen Layanan | `systemctl status`, `systemd-analyze verify`, `journalctl` |
| 13 | Kemungkinan Kegagalan Idempotensi | Manajemen Konfigurasi | `ansible-playbook --check --diff`, `PLAY RECAP` |
| 14 | Penyimpanan / Kelelahan Inode | Sistem file / Penyimpanan | `df -h`, `df -i`, `lsof +L1`, `du -xhd1` |

---

## 1. Subnet Mask Salah

- **Metode Injeksi**:
  Pada host di `10.20.10.0/24` (misalnya, `10.20.10.20`), konfigurasikan ulang antarmuka dengan awalan yang terlalu sempit atau terlalu luas:
  ``` pesta
  sudo ip addr ganti 10.20.10.20/28 dev eth0
  ```
  *(Dengan `/28`, tuan rumah meyakini `10.20.10.16–31` bersifat lokal, sedangkan gateway `10.20.10.1` atau `10.20.10.40` bersifat "jarak jauh".)*
- **Gejala yang Diamati**:
  Komunikasi berfungsi ke `10.20.10.21` (di dalam `.16–31`) tetapi gagal sepenuhnya ke `10.20.10.1` (`Network is unreachable` atau ARP tidak pernah dikirim untuk gateway), memutus semua lalu lintas di luar subnet.
- **Alur Kerja Diagnostik**:
  1. Periksa CIDR yang ditetapkan dan rute terhubung yang dihasilkan kernel: `ip -br addr show eth0` dan `ip route show dev eth0`.
  2. Uji pencarian rute untuk gateway: `ip route get 10.20.10.1` (mengembalikan `RTNETLINK answers: Network is unreachable` jika gateway berada di luar awalan yang dikonfigurasi, atau merutekan melalui antarmuka yang salah).
  3. Tangkap ARP di kabel: `sudo tcpdump -ni eth0 arp` (tidak ada permintaan ARP yang dikeluarkan untuk `10.20.10.1` karena kernel tidak menganggapnya on-link).
- **Akar Penyebab**:
  Panjang awalan CIDR yang tidak cocok (`/28` dan bukan `/24`) menyebabkan tabel penerusan L3 kernel salah mengklasifikasikan rekan-rekan on-link sebagai off-link (atau sebaliknya, menyebabkan batas waktu ARP untuk IP off-link ketika mask terlalu luas, misalnya, `/16` bukannya `/24`).

---

## 2. Gerbang Default Tidak Ada

- **Metode Injeksi**:
  Hapus rute default pada host klien (`app01.sea.lab`):
  ``` pesta
  sudo ip rute del default
  ```
- **Gejala yang Diamati**:
  Ping subnet yang sama (`ping 10.20.20.1`) berhasil, tetapi semua koneksi lintas subnet (`10.20.10.20`) langsung gagal dengan `connect: Network is unreachable`.
- **Alur Kerja Diagnostik**:
  1. Periksa tabel perutean: `ip -4 route show` — amati tidak adanya `default via 10.20.20.1 dev eth0`.
  2. Verifikasi resolusi jalur tertentu: `ip route get 10.20.10.20` -> `RTNETLINK answers: Network is unreachable`.
  3. Verifikasi konfigurasi persisten Netplan / NetworkManager / `ifupdown` (`gateway4:` / `routes:` / `ipv4.gateway`).
- **Akar Penyebab**:
  Tanpa rute `0.0.0.0/0` (default)—atau rute statis khusus untuk `10.20.10.0/24`—kernel tidak memiliki entri hop berikutnya di FIB (tabel perutean `main`) untuk tujuan non-lokal dan membuang paket sebelum transmisi.

---

## 3. Delegasi DNS Rusak

- **Metode Injeksi**:
  Di zona induk (`lab.`), arahkan delegasi `NS` untuk `sea.lab.` ke catatan lem IP yang tidak dapat diselesaikan atau salah (`ns1.sea.lab. IN A 10.20.10.99`), atau hilangkan catatan lem `A` ketika NS resmi berada di bailiwick (`ns1.sea.lab`).
- **Gejala yang Diamati**:
  Penyelesai rekursif (`Unbound`/`Bind9`) mengembalikan `SERVFAIL` untuk `ldap01.sea.lab` sementara mengarahkan kueri ke `10.20.10.10` (`dig @10.20.10.10 ldap01.sea.lab`) berhasil.
- **Alur Kerja Diagnostik**:
  1. Lewati cache lokal dan lacak dari root/induk: `dig +trace ldap01.sea.lab`.
  2. Amati di mana rantai rujukan terputus (titik rujukan ke `ns1.sea.lab` dengan IP lem salah/hilang).
  3. Validasi sintaks zona dan rekatkan catatan pada server otoritatif induk dan anak (`named-checkzone sea.lab /etc/bind/db.sea.lab`).
- **Akar Penyebab**:
  Penyelesai berulang bergantung pada rujukan `NS` induk + catatan lem in-bailiwick `A`/`AAAA` untuk menjangkau server nama otoritatif anak. Lem yang hilang atau basi memutus rantai rujukan, menyebabkan `SERVFAIL` setelah batas waktu kueri habis.

---

## 4. Pengurutan Aturan Firewall

- **Metode Injeksi**:
  Sisipkan aturan `drop` atau `reject` di atas aturan `accept` di `nftables`:
  ``` pesta
  sudo nft masukkan aturan inet filter masukan ip saddr 10.20.20.0/24 drop
  # Ditempatkan sebelum: tcp dport 443 terima
  ```
- **Gejala yang Diamati**:
  Semua lalu lintas dari `10.20.20.0/24` ke port `443` habis waktu (atau menerima `ICMP port unreachable` jika `reject`), meskipun `tcp dport 443 accept` terlihat ada dalam kumpulan aturan.
- **Alur Kerja Diagnostik**:
  1. Buat daftar kumpulan aturan lengkap dengan pengendali aturan dan penghitung paket: `sudo nft -a list ruleset`.
  2. Amati kenaikan `counter packets` aturan `drop` sedangkan aturan `accept` di bawahnya tetap di `0`.
  3. Gunakan `nftrace` (`nft add rule inet filter input meta nftrace set 1` + `nft monitor trace`) untuk melihat keputusan aturan yang tepat pada paket langsung.
- **Akar Penyebab**:
  Rantai `nftables` (dan `iptables`) mengevaluasi aturan secara berurutan dari atas ke bawah berdasarkan **kemenangan pertandingan pertama** untuk keputusan akhir (`accept`, `drop`, `reject`). Aturan luas `drop` ditempatkan sebelum evaluasi hubung singkat aturan `accept` tertentu.

---

## 5. NAT Rusak / Asimetris

- **Metode Injeksi**:
  Pada gateway (`gw01`), hilangkan aturan `masquerade` / `snat` untuk lalu lintas keluar dari `10.20.20.0/24` yang menuju ke jaringan eksternal yang tidak memiliki rute kembali, ATAU konfigurasikan `snat` hanya pada satu antarmuka di router multi-homed yang menyebabkan jalur kembali asimetris.
- **Gejala yang Diamati**:
  Paket keluar `SYN` meninggalkan gateway dengan IP sumber pribadi `10.20.20.10`; host jarak jauh mengirimkan `SYN-ACK` ke `10.20.20.10` (yang tidak dapat dirutekan secara eksternal) atau kembali melalui jalur yang berbeda, menyebabkan status `conntrack` tetap `SYN_SENT` (`UNREPLIED`) dan koneksi terhenti.
- **Alur Kerja Diagnostik**:
  1. Menangkap paket secara bersamaan pada antarmuka masuk dan keluar: `sudo tcpdump -ni any host <target_ip> and port 443`.
  2. Periksa apakah IP sumber diterjemahkan pada antarmuka jalan keluar.
  3. Periksa pelacakan koneksi Netfilter: `sudo conntrack -L | grep <target_ip>` (menunjukkan `[UNREPLIED]`).
  4. Verifikasi kait `postrouting` di `nft list table ip nat`.
- **Akar Penyebab**:
  `SNAT`/`MASQUERADE` yang hilang dalam rantai `postrouting` membuat alamat sumber RFC 1918 tetap utuh saat keluar, atau perutean asimetris melewati gateway NAT stateful di jalur kembali sehingga `conntrack` tidak dapat membatalkan NAT paket balasan.

---

## 6. Rantai Sertifikat X.509 Tidak Valid / Kedaluwarsa

- **Metode Injeksi**:
  Sajikan sertifikat daun yang `Subject Alternative Name` (SAN) hanya mencantumkan `DNS:wrong.sea.lab`, atau hilangkan sertifikat CA perantara dari `fullchain.pem` server, atau lanjutkan/kedaluwarsa tanggal sertifikat `notAfter`.
- **Gejala yang Diamati**:
  Klien (`curl`, `sssd`, `postfix`) membatalkan jabat tangan TLS dengan `SSL certificate problem: unable to get local issuer certificate`, `certificate has expired`, atau `SSL: no alternative certificate subject name matches target host name`.
- **Alur Kerja Diagnostik**:
  1. Periksa rantai persis yang disajikan oleh server:
     `openssl s_client -connect app.sea.lab:443 -servername app.sea.lab -showcerts </dev/null`
  2. Centang `Verify return code` (misalnya `21 unable to verify the first certificate`, `10 certificate has expired`, `62 Hostname mismatch`).
  3. Periksa tanggal dan SAN: `openssl x509 -noout -dates -ext subjectAltName` pada sertifikat daun.
  4. Verifikasi toko kepercayaan lokal (`/etc/ssl/certs/ca-certificates.crt` di Debian/Ubuntu, `/etc/pki/tls/certs/ca-bundle.crt` di RHEL).
- **Akar Penyebab**:
  Klien TLS memvalidasi tiga invarian kriptografi: (a) rantai tanda tangan hingga CA akar tepercaya, (b) waktu saat ini dalam `[notBefore, notAfter]`, dan (c) nama host/IP yang diminta ada di `subjectAltName` (klien modern mengabaikan `CN` jika SAN tidak ada).

---

## 7. Skema OpenLDAP / Kegagalan ACL

- **Metode Injeksi**:
  Hapus `by dn="cn=sssd-bind,..." read` dari `olcAccess` di `cn=config` (kegagalan ACL), ATAU coba gabungkan dua kelas objek `STRUCTURAL` yang tidak kompatibel seperti `groupOfNames` dan `posixGroup` (kegagalan skema).
- **Gejala yang Diamati**:
  - *ACL*: `ldapsearch` mengembalikan `0 entries` (`Success`) untuk `sssd-bind`, dan `getent passwd alice` tidak mengembalikan apa pun.
  - *Skema*: `ldapadd` gagal dengan `Object class violation (65): invalid structural object class chain`.
- **Alur Kerja Diagnostik**:
  1. Uji pengikatan dan cari langsung: `ldapsearch -H ldaps://ldap01.sea.lab -D "cn=sssd-bind,..." -W -b "dc=sea,dc=lab" "(uid=alice)"`.
  2. Periksa aturan `olcAccess` di `cn=config`: `sudo slapcat -n 0 | grep -A15 olcAccess`.
  3. Untuk kesalahan skema, kueri `cn=subschema` (`ldapsearch -x -s base -b cn=subschema objectClasses`) dan verifikasi warisan `STRUCTURAL` vs `AUXILIARY`.
- **Akar Penyebab**:
  OpenLDAP mengevaluasi kemenangan pertandingan pertama `olcAccess` dan menetapkan default ke `by * none` jika tidak ada aturan yang memberikan `read`; sama halnya, X.500/LDAPv3 melarang entri memiliki dua rantai objectClass `STRUCTURAL` yang tidak terkait.

---

## 8. Kegagalan Otentikasi Pengiriman SMTP

- **Metode Injeksi**:
  Hancurkan izin soket SASL Dovecot di `/etc/dovecot/conf.d/10-master.conf` (`mode = 0600`, `user = root`) ATAU nonaktifkan `smtpd_tls_auth_only = yes` saat `disable_plaintext_auth = yes` diatur di Dovecot tanpa TLS.
- **Gejala yang Diamati**:
  Klien pada port `587` menerima `535 5.7.8 Error: authentication failed` atau `503 5.5.1 Error: authentication not enabled`; `/var/log/mail.log` mencatat `warning: SASL: Connect to private/auth failed: Permission denied`.
- **Alur Kerja Diagnostik**:
  1. Pengiriman tes secara interaktif dengan `swaks --to bob@sea.lab --from alice@sea.lab --server mail.sea.lab:587 --tls --auth PLAIN ...`.
  2. Periksa `/var/log/mail.log` untuk kesalahan Postfix `smtpd` dan Dovecot `auth`.
  3. Verifikasi `smtpd_sasl_path` (`postconf smtpd_sasl_path`) Postfix relatif terhadap `/var/spool/postfix` (jika di-chroot) dan periksa kepemilikan soket (`ls -l /var/spool/postfix/private/auth`).
- **Akar Penyebab**:
  Postfix (pengguna `postfix`) tidak dapat terhubung ke soket SASL domain Unix Dovecot ketika izin/kepemilikan atau jalur relatif chroot tidak cocok.

---

## 9. Pemetaan Kotak Surat IMAP / Kegagalan Pengiriman LMTP

- **Metode Injeksi**:
  Ubah kepemilikan `/var/vmail` menjadi `root:root` ATAU ketidakcocokan `mail_location` / `user_attrs` di `/etc/dovecot/dovecot-ldap.conf.ext` sehingga Dovecot menyelesaikan UID yang tidak ada atau jalur Maildir yang salah.
- **Gejala yang Diamati**:
  Postfix menunda pengiriman lokal dengan `451 4.2.0 Temporary internal error` (LMTP) atau login IMAP Dovecot berhasil kemudian segera dihentikan dengan `Internal error occurred. Refer to server log`.
- **Alur Kerja Diagnostik**:
  1. Periksa `/var/log/mail.log` untuk `lmtp(...)` atau `imap(...)` `mkdir(/var/vmail/...) failed: Permission denied`.
  2. Kueri resolusi userdb Dovecot secara langsung: `sudo doveadm user bob@sea.lab`.
  3. Peta kotak surat virtual Kueri Postfix: `postmap -q bob@sea.lab ldap:/etc/postfix/ldap-virtual-mailbox.cf`.
  4. Verifikasi `vmail` UID/GID (`5000:5000`) cocok dengan kepemilikan sistem file `mail_uid`/`mail_gid` dan `/var/vmail`.
- **Akar Penyebab**:
  Dovecot memberikan hak istimewa ke `mail_uid`/`mail_gid` (`vmail`) saat membuat/membaca Maildirs; setiap ketidakcocokan kepemilikan pada `/var/vmail` atau perbedaan antara `virtual_mailbox_maps` Postfix dan `userdb` Dovecot akan merusak pengiriman.

---

## 10. Nginx Reverse-Proxy / FastCGI Error (`502 Bad Gateway`)

- **Metode Injeksi**:
  Hentikan `php*-fpm`, arahkan `fastcgi_pass` ke jalur soket yang salah, atau setel `listen.mode = 0600` milik `root:root` di `/etc/php/*/fpm/pool.d/www.conf`.
- **Gejala yang Diamati**:
  File statis (`/healthz`) mengembalikan `200 OK`, sementara permintaan `.php` mengembalikan `502 Bad Gateway` ke klien.
- **Alur Kerja Diagnostik**:
  1. Periksa `/var/log/nginx/error.log` untuk `connect() to unix:/run/php/php-fpm.sock failed (13: Permission denied)` atau `(2: No such file or directory)`.
  2. Periksa soket Unix yang aktif: `sudo ss -xlnp | grep php`.
  3. Verifikasi `www-data` (Debian) atau `nginx` (RHEL) cocok dengan `listen.owner`/`listen.group` di konfigurasi kumpulan PHP-FPM.
- **Akar Penyebab**:
  Nginx bertindak sebagai proxy terbalik ke backend FastCGI (`php-fpm`); ketika soket upstream tidak ada, dihentikan, atau tidak dapat dibaca oleh pengguna pekerja Nginx, Nginx mengembalikan `502 Bad Gateway`.

---

## 11. Kegagalan Pemeriksaan Kesehatan Backend HAProxy (`503 Service Unavailable`)

- **Metode Injeksi**:
  Hapus `/healthz` di server backend atau konfigurasikan `http-check expect status 200` ketika backend mengembalikan `301`/`404`.
- **Gejala yang Diamati**:
  HAProxy menandai semua server `DOWN` dan merespons klien dengan `503 Service Unavailable (No server is available to handle this request)`.
- **Alur Kerja Diagnostik**:
  1. Kueri soket admin HAProxy: `echo "show stat" | sudo socat stdio /run/haproxy/admin.sock | cut -d, -f1,2,18,37`.
  2. Periksa `/var/log/haproxy.log` untuk `Layer7 wrong status, code: 404` atau `Layer4 connection problem`.
  3. Replikasi pemeriksaan kesehatan yang sama dari `lb01` menggunakan `curl -i -H "Host: app.sea.lab" http://10.20.10.41/healthz`.
- **Akar Penyebab**:
  HAProxy menghapus server backend apa pun dari kumpulan aktif setelah pemeriksaan kesehatan berturut-turut `fall` gagal; jika semua server di backend gagal, HAProxy tidak memiliki anggota yang sehat dan mengembalikan `503`.

---

## 12. Ketergantungan/Pemesanan Unit `systemd` Rusak

- **Metode Injeksi**:
  Tambahkan `Requires=nonexistent.service` atau buat ketergantungan siklik (`After=B.service` di `A.service` dan `After=A.service` di `B.service`), atau hilangkan `After=network-online.target` untuk pengikatan layanan ke IP non-loopback tertentu sebelum konfigurasi DHCP/antarmuka selesai.
- **Gejala yang Diamati**:
  Layanan gagal dimulai saat boot (`Dependency failed for ...`) atau `systemd` memutus siklus pemesanan dengan menghapus satu pekerjaan (`Found ordering cycle on ... Breaking ordering cycle by deleting job ...`), menyebabkan kondisi balapan.
- **Alur Kerja Diagnostik**:
  1. Periksa `systemctl status <unit>` dan `systemctl list-dependencies <unit>`.
  2. Jalankan verifikasi unit statis: `sudo systemd-analyze verify /etc/systemd/system/<unit>.service`.
  3. Periksa log boot/layanan: `journalctl -b -p err` atau `journalctl -u <unit>`.
- **Akar Penyebab**:
  `systemd` membedakan aktivasi (`Requires=`/`Wants=`) dengan pemesanan (`After=`/`Before=`). Target `Requires` yang tidak ada akan membatalkan startup, sedangkan grafik siklik `After`/`Before` memaksa `systemd` untuk menghapus unit sewenang-wenang dari transaksi.

---

## 13. Kemungkinan Kegagalan Idempotensi

- **Metode Injeksi**:
  Gunakan `ansible.builtin.shell: "echo 'line' >> /etc/app.conf"` tanpa `creates:` atau `lineinfile`, atau hilangkan `changed_when:` pada perintah kueri status.
- **Gejala yang Diamati**:
  Setiap eksekusi `ansible-playbook` melaporkan `changed=1` (atau lebih tinggi) bahkan ketika tidak ada penyimpangan konfigurasi, menambahkan baris duplikat ke `/etc/app.conf` dan memicu pemuatan ulang layanan yang tidak perlu melalui `notify:`.
- **Alur Kerja Diagnostik**:
  1. Jalankan `ansible-playbook site.yml` dua kali berturut-turut; tugas apa pun yang menampilkan `changed` saat dijalankan kedua kali adalah non-idempoten.
  2. Jalankan dengan `--check --diff` untuk melihat mutasi file apa saja yang terjadi.
  3. Ubah tugas `shell`/`command` menjadi modul deklaratif (`lineinfile`, `blockinfile`, `template`, `copy`) atau tambahkan `changed_when: false` untuk probe hanya-baca.
- **Akar Penyebab**:
  Perintah shell yang imperatif dijalankan tanpa syarat tanpa memeriksa status target, melanggar konvergensi status yang diinginkan dan menyebabkan penangan berjenjang dimulai ulang.

---

## 14. Penyimpanan / Kehabisan Inode

- **Metode Injeksi**:
  - *Kehabisan ruang*: Mengisi sistem file (`fallocate -l 5G /var/tmp/fill.bin`), atau menghapus file log besar yang terbuka saat daemon masih menyimpan deskriptor file (`rm /var/log/app.log` tanpa memuat ulang daemon).
  - *Kelelahan inode*: Membuat ratusan ribu file kecil berukuran 0-byte (`touch file_{1..500000}`).
- **Gejala yang Diamati**:
  Aplikasi gagal dengan `No space left on device` (`ENOSPC`) bahkan ketika `df -h` menampilkan gigabyte gratis (dalam kasus inode atau FD terbuka yang dihapus).
- **Alur Kerja Diagnostik**:
  1. Periksa penggunaan blok DAN penggunaan inode: `df -h` dan `df -i` (`IUse% == 100%` menunjukkan kelelahan inode).
  2. Jika `df -h` menunjukkan `100%` digunakan tetapi `du -xhd1 /var` jauh lebih kecil, cari file yang dihapus tetapi terbuka: `sudo lsof +L1` (menunjukkan proses yang menyimpan FD yang tidak tertaut).
  3. Temukan direktori dengan jumlah file yang sangat besar: `sudo find /var -xdev -printf '%h\n' | sort | uniq -c | sort -rn | head -n 10`.
- **Akar Penyebab**:
  Sistem file POSIX (ext4, XFS) mengalokasikan blok data dan struktur inode tetap/dinamis; melelahkan baik mengembalikan `ENOSPC`. Selain itu, `unlink()` (`rm`) hanya menghapus entri direktori—blok tidak dibebaskan hingga deskriptor file terakhir yang terbuka ditutup oleh proses kepemilikan.
