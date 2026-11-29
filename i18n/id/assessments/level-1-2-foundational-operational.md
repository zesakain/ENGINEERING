---
i18n:
  source: assessments/level-1-2-foundational-operational.md
  source_hash: d58bb0c21866
  status: translated
---

# Baterai Penilaian: Level 1–2 (Pemahaman Dasar & Kompetensi Operasional)

**Target Kompetensi:** Level 1–2 di Domain A–M (lihat [Matriks Kompetensi](../curriculum/competency-matrix.md))  
**Modalitas yang Dicakup:**
- Modalitas 1: Pertahanan Lisan / Konseptual (Level 1)
- Modalitas 2: Analisis Teknis Tertulis (Level 1–2)
- Modalitas 3: CLI & Penemuan Halaman Manusia (Level 2)
- Modalitas 4: Audit Bahasa Konfigurasi (Level 2)

---

## Kebijakan Penilaian & Kriteria Kegagalan Otomatis

Sesuai dengan [Kerangka Penilaian](../curriculum/assessment-framework.md):
- **Ambang Lulus:** $\ge 80\%$ secara keseluruhan, dengan **tidak ada satu bagian pun di bawah 70%** dan **tidak ada pelanggaran kegagalan otomatis**.
- **Tanpa Kredit Parsial untuk Peretasan Rapuh:** Menonaktifkan `nftables`/`ufw`, menyetel `chmod 777`, menonaktifkan SELinux/AppArmor, atau melewati verifikasi TLS (`-k`) langsung menghasilkan **0** pada bagian yang relevan.
- **Aturan Referensi Tertutup (Modalitas 1–3):** Tidak ada pencarian internet atau asisten AI. Modalitas 1 adalah buku tertutup; Modalitas 3 hanya mengizinkan `man`, `apropos`, `--help`, dan `/usr/share/doc` lokal.
- **Verifikasi Berbasis Bukti:** Setiap tugas CLI atau konfigurasi memerlukan output perintah yang diambil (`ip`, `ss`, `journalctl`, `sshd -t`, `nft -c -f`) yang menunjukkan kerusakan dan perbaikan yang terverifikasi.

---

## Bagian 1: Pertahanan Lisan / Konseptual (Modalitas 1 — Level 1)

**Format:** Ujian lisan langsung selama 30 menit (4 perintah, masing-masing ~7 menit). Tidak ada catatan atau akses terminal.

### Prompt 1.1: Eksekusi Proses, Memori Virtual, dan Panggilan Sistem (Domain A, B)
> *"Saat Anda mengetik `ls -la /var/log` di shell bash, lacak apa yang terjadi dari shell yang mengurai perintah ke entri direktori yang muncul di terminal Anda. Bedakan ruang pengguna dari ruang kernel, dan jelaskan bagaimana memori virtual mengisolasi proses `ls` dari `bash`."*

**Kunci Mekanistik yang Diharapkan:**
1. **Shell Parsing & `fork()`/`execve()`:** `bash` memberi token pada baris, mencari `$PATH` untuk `ls`, memanggil `fork()` (atau `clone()`) untuk membuat proses anak dengan tabel halaman Copy-on-Write (CoW), lalu anak panggilan `execve("/usr/bin/ls", argv, envp)`.
2. **Pemuatan ELF:** Pemuat ELF kernel memetakan `/usr/bin/ls` dan penghubung dinamis (`ld-linux.so`) ke dalam ruang alamat virtual turunan; `ld-linux.so` menyelesaikan perpustakaan bersama (misalnya, `libc.so.6`).
3. **Ruang Pengguna vs. Kernel:** `ls` dijalankan dalam mode pengguna tanpa hak istimewa (Ring 3 pada x86_64) hingga memerlukan layanan OS (`openat()`, `getdents64()`, `write()`), yang bertransisi ke mode kernel (Ring 0) melalui instruksi `syscall`.
4. **Isolasi Memori Virtual:** Setiap proses memiliki ruang alamat virtualnya sendiri yang dipetakan ke frame fisik melalui tabel halaman per proses (dikelola oleh MMU dan TLB). Pointer di `ls` tidak dapat melakukan dereferensi memori `bash` karena tabel halaman memetakan halaman fisik yang berbeda.
5. **Aliran Standar:** `write(1, ...)` menulis ke deskriptor file `1` (`stdout`), yang diwarisi dari `bash` dan menunjuk ke perangkat terminal/pty.

### Prompt 1.2: Enkapsulasi Paket, ARP, dan Jabat Tangan 3 Arah TCP (Domain D)
> *"Host A (`10.10.1.10/24`) ingin membuka koneksi TCP ke Host B (`10.10.2.20/24`) melalui Router R (`10.10.1.1/24` dan `10.10.2.1/24`). Lacak header L2/L3 dan resolusi ARP sebelum dan selama jabat tangan 3 arah TCP."*

```mermaid
sequenceDiagram
    participant A as Host A (10.10.1.10)
    participant R as Router R (10.10.1.1 / 10.10.2.1)
    participant B as Host B (10.10.2.20)
    Note over A: 10.10.2.20 not in 10.10.1.0/24 -> use default GW 10.10.1.1
    A->>R: ARP Who-has 10.10.1.1? (Broadcast FF:FF:FF:FF:FF:FF)
    R-->>A: ARP Is-at MAC_R1 (Unicast)
    A->>R: Frame [Src: MAC_A, Dst: MAC_R1] | IP [Src: 10.10.1.10, Dst: 10.10.2.20] | TCP SYN
    Note over R: Decrement TTL, L3 route lookup, ARP for 10.10.2.20
    R->>B: Frame [Src: MAC_R2, Dst: MAC_B] | IP [Src: 10.10.1.10, Dst: 10.10.2.20] | TCP SYN
    B->>R: TCP SYN-ACK (L2 Dst: MAC_R2, L3 Dst: 10.10.1.10)
    R->>A: TCP SYN-ACK (L2 Dst: MAC_A, L3 Dst: 10.10.1.10)
    A->>B: TCP ACK (via R) -> Connection ESTABLISHED
```


**Kunci Mekanistik yang Diharapkan:**
- Host A menerapkan topeng `/24`, melihat `10.10.2.20` jarak jauh, dan memilih gateway defaultnya (`10.10.1.1`).
- **Pengalamatan L2 vs. L3:** Alamat IP (`10.10.1.10` $\rightarrow$ `10.10.2.20`) tetap konstan end-to-end (tidak ada NAT); Alamat MAC Ethernet berubah di setiap L3 hop (`MAC_A -> MAC_R1`, lalu `MAC_R2 -> MAC_B`).
- **TTL:** Router R mengurangi TTL IPv4 sebesar 1 dan menghitung ulang checksum header IPv4.
- **Jabat Tangan TCP:** `SYN` (klien ISN), `SYN-ACK` (server ISN, `ack = client_ISN + 1`), `ACK` (`ack = server_ISN + 1`).

### Prompt 1.3: Resolusi Rekursif DNS vs. Otoritatif (Domain F)
> *"Jelaskan perbedaan antara penyelesai stub, penyelesai rekursif, dan server nama otoritatif ketika menyelesaikan `www.example.org`. Mengapa DNS biasanya menggunakan UDP/53, dan kapan DNS kembali ke TCP/53?"*

**Kunci Mekanistik yang Diharapkan:**
- **Stub Resolver** (mis., `glibc` `nsswitch`/systemd-resolved) mengirimkan kueri rekursif (`RD=1`) ke penyelesai rekursif yang dikonfigurasi.
- **Resolver rekursif** memeriksa cache; jika terlewat, lakukan kueri berulang (`RD=0`) mulai dari petunjuk akar (`.`) $\rightarrow$ `.org` TLD NS $\rightarrow$ `example.org` otoritatif NS.
- **Server nama resmi** menjawab hanya untuk zona yang dihostingnya (`AA=1`), mengembalikan catatan atau `NXDOMAIN`/rujukan tanpa mengejar server lain.
- **UDP/53 vs. TCP/53:** UDP menghindari overhead jabat tangan 3 arah untuk kueri/respons paket tunggal kecil. TCP/53 digunakan ketika respons melebihi batas buffer UDP/EDNS0 (set bit pemotongan `TC=1`) dan untuk transfer zona (`AXFR`/`IXFR`).

### Prompt 1.4: Netfilter Hooks & Status Pelacakan Koneksi (Domain E)
> *"Di Linux `nftables`, jelaskan perbedaan antara hook `input` dan `forward`, dan mengapa aturan firewall stateful `ct state established,related accept` ditempatkan di dekat bagian atas rantai."*

**Kunci Mekanistik yang Diharapkan:**
- `input` menangani paket yang ditujukan untuk alamat IP lokal pada host itu sendiri; `forward` menangani paket yang dirutekan *melalui* host dari satu antarmuka ke antarmuka lainnya.
- `conntrack` (`nf_conntrack`) melacak aliran 5 tupel dalam tabel status (`NEW`, `ESTABLISHED`, `RELATED`, `INVALID`). Mencocokkan `established,related` lebih awal menghindari evaluasi ulang setiap paket berikutnya terhadap kumpulan aturan lengkap (kinerja + memungkinkan lalu lintas kembali untuk koneksi keluar).

### Rubrik Tujuan (Bagian 1 — 25 Poin)

| Kriteria | 0–1 (Tidak Cukup) | 2–3 (Berkembang) | 4–5 (Mahir) |
| :--- | :--- | :--- | :--- |
| **Akurasi Mekanisme** | Membingungkan L2/L3, pengguna/kernel, atau rekursif/otoritatif | Sebagian besar akurat dengan sedikit kesenjangan terminologi | Penjelasan kausal yang tepat dan langkah demi langkah |
| **Kesadaran Batas** | Tidak dapat mengidentifikasi di mana transisi terjadi (syscall, router hop, hook) | Mengidentifikasi batasan ketika diminta | Identifikasi mendadak dari semua batasan utama |
| **Tindak Lanjut Ketahanan** | Menguraikan probe "bagaimana jika" (misalnya, TTL=0, `TC=1`) | Alasannya sebagian melalui kasus tepi | Memprediksi perilaku kasus tepi dengan benar |

*(4 perintah $\times$ 5 poin + 5 poin kejelasan/terminologi keseluruhan = 25 poin)*

---

## Bagian 2: Analisis Teknis Tertulis (Modalitas 2 — Level 1–2)

**Format:** Ujian tertulis 45 menit. Kalkulator tidak diizinkan (hanya matematika biner/mental).

### Skenario 2.1: Desain Subnetting VLSM (Domain D)
Anda dialokasikan blok IPv4 **`172.24.0.0/20`**. Rancang rencana pengalamatan Variable length Subnet Mask (VLSM) untuk jaringan berikut dengan **rentang tumpang tindih nol**, dengan mengalokasikan subnet terbesar terlebih dahulu:

| Segmen | Persyaratan Tuan Rumah |
| :--- | :--- |
| `LAN-Engineering` | 900 host |
| `LAN-Operations` | 450 host |
| `LAN-DMZ` | 100 host |
| `LAN-Management` | 28 tuan rumah |
| `WAN-Link-A` (P2P) | 2 tuan rumah |
| `WAN-Link-B` (P2P) | 2 tuan rumah |

**Hasil Pengiriman:**
1. Untuk setiap segmen, sebutkan: **Alamat Jaringan**, **Awalan CIDR**, **Subnet Mask**, **Host yang Dapat Digunakan Pertama**, **Host yang Dapat Digunakan Terakhir**, **Alamat Siaran**.
2. Nyatakan **sisa ruang alamat yang tidak terisi** dalam notasi CIDR.
3. Verifikasi apakah `172.24.0.0/21` dapat meringkas `LAN-Engineering` dan `LAN-Operations` tanpa menyertakan subnet lainnya.

**Kunci Jawaban Berhasil:**
- `172.24.0.0/20` mencakup `172.24.0.0` – `172.24.15.255` (4.096 alamat).
1. `LAN-Engineering` (900 host $\rightarrow$ memerlukan $2^{10}-2 = 1022 \rightarrow /22$):
   - Jaringan: `172.24.0.0/22` (`255.255.252.0`), Dapat digunakan: `172.24.0.1` – `172.24.3.254`, Siaran: `172.24.3.255`
2. `LAN-Operations` (450 host $\rightarrow$ membutuhkan $2^9-2 = 510 \rightarrow /23$):
   - Jaringan: `172.24.4.0/23` (`255.255.254.0`), Dapat digunakan: `172.24.4.1` – `172.24.5.254`, Siaran: `172.24.5.255`
3. `LAN-DMZ` (100 host $\rightarrow$ membutuhkan $2^7-2 = 126 \rightarrow /25$):
   - Jaringan: `172.24.6.0/25` (`255.255.255.128`), Dapat digunakan: `172.24.6.1` – `172.24.6.126`, Siaran: `172.24.6.127`
4. `LAN-Management` (28 host $\rightarrow$ membutuhkan $2^5-2 = 30 \rightarrow /27$):
   - Jaringan: `172.24.6.128/27` (`255.255.255.224`), Dapat digunakan: `172.24.6.129` – `172.24.6.158`, Siaran: `172.24.6.159`
5. `WAN-Link-A` (2 host $\rightarrow$ `/30` atau `/31` per RFC 3021; jika `/30`):
   - Jaringan: `172.24.6.160/30` (`255.255.255.252`), Dapat digunakan: `172.24.6.161` – `172.24.6.162`, Siaran: `172.24.6.163`
6.`WAN-Link-B`:
   - Jaringan: `172.24.6.164/30` (`255.255.255.252`), Dapat digunakan: `172.24.6.165` – `172.24.6.166`, Siaran: `172.24.6.167`
- **Ruang Tersisa:** `172.24.6.168/29` (`168`–`175`), `172.24.6.176/28` (`176`–`191`), `172.24.6.192/26` (`192`–`255`), `172.24.7.0/24`, `172.24.8.0/21`.
- **Pemeriksaan Ringkasan:** `172.24.0.0/21` mencakup `172.24.0.0` – `172.24.7.255`, yang **juga mencakup** `LAN-DMZ`, `LAN-Management`, dan tautan WAN—jadi **bukan** ringkasan pasti dari Rekayasa + Operasi saja.

### Skenario 2.2: Alokasi Awalan IPv6 & Bitmask Izin (Domain B, D)
1. Mengingat `2001:db8:42::/48`, alokasikan subnet `/64` untuk 4 situs, masing-masing dengan 3 VLAN (VLAN 10, 20, 30), menggunakan ID situs yang selaras dengan nibble (`0x1`–`0x4`) dan ID VLAN. Tulis awalan IPv6 terkompresi yang tepat untuk Situs 3, VLAN 20 (`2001:db8:42:320::/64` atau `2001:db8:42:0320::/64` $\rightarrow$ `2001:db8:42:320::/64`).
2. Suatu proses membuat file dengan mode `0666` dan direktori dengan mode `0777` di bawah `umask 0027`. Apa izin oktal dan string simbolis yang dihasilkan?
   - Berkas: `0666 & ~0027 = 0640` (`-rw-r-----`)
   - Direktori: `0777 & ~0027 = 0750` (`drwxr-x---`)
3. Jelaskan apa yang dilakukan bit **SGID (`2000`)** dan bit **Sticky (`1000`)** pada direktori `/srv/shared` dengan mode `3770`.
   - SGID (`2`): File/subdir baru mewarisi pemilik grup direktori, bukan grup utama pembuatnya.
   - Sticky (`1`): Pengguna dengan akses tulis ke `/srv/shared` hanya dapat menghapus/mengganti nama file miliknya (atau jika mereka pemilik direktori tersebut, atau `root`).

### Rubrik Tujuan (Bagian 2 — 25 Poin)
- Akurasi tabel VLSM & nol tumpang tindih: **12 poin** (2 poin per subnet; 0 poin untuk setiap subnet yang tumpang tindih)
- Sisa ruang & analisis ringkasan: **5 poin**
- Alokasi IPv6: **3 poin**
- `umask` & bit izin khusus: **5 poin**

---

## Bagian 3: Tantangan Penemuan CLI & Halaman Manusia (Modalitas 3 — Level 2)

**Format:** Lab praktik selama 45 menit pada VM Linux langsung dengan **tanpa akses internet**. Hanya `man`, `apropos`, `--help`, dan dokumen lokal yang diizinkan.

| Tugas | Alat Sasaran | Perintah Tantangan | Penemuan & Verifikasi yang Diperlukan |
| :--- | :--- | :--- | :--- |
| **3.1** | `ip(8)` | Tentukan IP sumber dan antarmuka keluar mana yang dipilih kernel untuk mencapai `198.51.100.42`, dan buang penghitung pelepasan paket antarmuka di JSON. | `ip route get 198.51.100.42`<br>`ip -j -s link show` (melalui `man ip`, `man ip-route`) |
| **3.2** | `ss(8)` | Cantumkan semua soket TCP yang mendengarkan dan terpasang pada port `22` atau `443` dengan port numerik, nama proses yang dimiliki, dan info pengatur waktu TCP. | `ss -ntapo '( sport = :22 or sport = :443 or dport = :22 or dport = :443 )'` |
| **3.3** | `journalctl(1)` | Ekstrak semua log `ssh.service` / `sshd.service` dari 2 jam terakhir dalam format `short-iso`, dan periksa penggunaan disk jurnal. | `journalctl -u ssh -S "2 hours ago" -o short-iso --no-pager`<br>`journalctl --disk-usage` |
| **3.4** | `find(1)` & `tar(1)` | Temukan semua file biasa di bawah `/etc` yang dimodifikasi dalam 24 jam terakhir dengan mode `0600`, dan arsipkan ke dalam `/tmp/etc-audit.tar.gz` dengan mempertahankan atribut tambahan dan ID numerik. | `find /etc -type f -mtime -1 -perm 0600`<br>`tar --xattrs --numeric-owner -czf /tmp/etc-audit.tar.gz ...` |
| **3,5** | `openssl-x509(1ssl)` | Tanpa `grep`, ekstrak Subjek, Penerbit, NotBefore/NotAfter, sidik jari SHA-256, dan Nama Alternatif Subjek dari `/etc/ssl/certs/lab.crt`. | `openssl x509 -in /etc/ssl/certs/lab.crt -noout -subject -issuer -dates -fingerprint -sha256 -ext subjectAltName` |

**Persyaratan Bukti:** Kandidat harus menyerahkan transkrip (`script` atau log perintah) yang menunjukkan:
1. Bagian `man` / `apropos` digunakan untuk menemukan lokasi bendera.
2. Perintah persisnya dijalankan dan keluaran penuhnya.

### Rubrik Tujuan (Bagian 3 — 25 Poin)
- **5 poin per tugas** (3 poin untuk tanda & eksekusi yang benar, 2 poin untuk mengutip halaman/dokumentasi opsi `man` yang tepat dan hasil verifikasi yang bersih).

---

## Bagian 4: Audit Bahasa Konfigurasi Dasar (Modalitas 4 — Level 2)

**Format:** Audit offline/VM selama 40 menit. Identifikasi setiap cacat, jelaskan dampak operasional atau keamanannya, berikan konfigurasi yang diperbaiki, dan verifikasi dengan pemeriksa sintaksis asli layanan.

### Audit 4.1: `/etc/ssh/sshd_config` Rusak (Domain C, J)

```text
Port 22
PermitRootLogin yes
PasswordAuthentication yes
PubkeyAuthentication no
AllowUsers deploy admin
DenyUsers admin
ClientAliveInterval 0
X11Forwarding yes
Subsystem sftp /usr/lib/openssh/sftp-server
```

**Kecacatan yang Perlu Diidentifikasi:**
1. `PermitRootLogin yes` dan `PasswordAuthentication yes` + `PubkeyAuthentication no` melanggar pengerasan SSH dasar (memaksa autentikasi kata sandi, menonaktifkan kunci, mengekspos root).
2. `DenyUsers admin` menggantikan `AllowUsers admin` (`DenyUsers` diproses sebelum `AllowUsers` di OpenSSH), mengunci `admin` meskipun terdaftar di `AllowUsers`.
3. `ClientAliveInterval 0` menonaktifkan batas waktu keepalive klien mati.
4. `X11Forwarding yes` meningkatkan permukaan serangan yang tidak perlu pada server tanpa kepala.
- **Verifikasi:** `sshd -t -f /etc/ssh/sshd_config` (kode keluar 0).

### Audit 4.2: `/etc/systemd/system/webapp.service` Rusak (Domain B)

```ini
[Unit]
Description=Internal Web App
After=network.target

[Service]
Type=forking
ExecStart=python3 /opt/webapp/app.py
Restart=always

[Install]
WantedBy=multi-user.target
```

**Kecacatan yang Perlu Diidentifikasi:**
1. `ExecStart=python3 ...` menggunakan nama biner relatif dan bukan jalur absolut (`/usr/bin/python3`), yang ditolak oleh `systemd`.
2. `Type=forking` untuk proses Python latar depan menyebabkan `systemd` menunggu hingga `TimeoutStartSec` kedaluwarsa dan mematikan layanan. Seharusnya `Type=simple` (atau `exec`).
3. Berjalan sebagai `root` secara default (tidak ada petunjuk hak istimewa `User=`/`Group=`).
4. `After=network.target` hanya menunggu inisialisasi tumpukan jaringan, bukan alamat IP yang dapat dirutekan (gunakan `Wants=network-online.target` dan `After=network-online.target` jika mengikat ke IP tertentu).
5. `Restart=always` tanpa `RestartSec=` dapat mengenai `StartLimitBurst` dengan cepat pada crash loop.
- **Verifikasi:** `systemd-analyze verify /etc/systemd/system/webapp.service`.

### Audit 4.3: `/etc/nftables.conf` (Domain E) Rusak

```nft
#!/usr/sbin/nft -f
flush ruleset

table inet filter {
    chain input {
        type filter hook input priority 0; policy drop;
        tcp dport 22 accept
        iifname "lo" accept
    }
    chain forward {
        type filter hook forward priority 0; policy accept;
    }
}
```

**Kecacatan yang Perlu Diidentifikasi:**
1. `ct state established,related accept` (dan `ct state invalid drop`) yang hilang di `input`: koneksi keluar dari host (DNS, `apt`/`dnf`, `chrony`) akan gagal karena paket yang kembali dijatuhkan oleh `policy drop;`.
2. Aturan izin ICMP/ICMPv6 tidak ada: merusak Jalur MTU Discovery (`icmpv6 type nd-neighbor-solicit`, `nd-router-advert`, `packet-too-big`, `icmp type destination-unreachable`), menyebabkan IPv6 Neighbor Discovery dan PMTU gagal.
3. `chain forward` memiliki `policy accept;` pada host non-router—melanggar prinsip penolakan default.
- **Verifikasi:** `nft -c -f /etc/nftables.conf` (pemeriksaan sintaksis uji coba) + `nft list ruleset`.

### Rubrik Tujuan (Bagian 4 — 25 Poin)
- Audit 4.1 (`sshd_config`): **8 poin** (2 poin per cacat + bukti `sshd -t`)
- Audit 4.2 (unit `systemd`): **9 poin** (1,5 poin per cacat + bukti `systemd-analyze verify`)
- Audit 4.3 (`nftables.conf`): **8 poin** (2 poin per cacat + bukti `nft -c -f`)
- **Gagal Otomatis:** Merekomendasikan `policy accept;` pada `input` atau menonaktifkan autentikasi `nftables`/`sshd`.
