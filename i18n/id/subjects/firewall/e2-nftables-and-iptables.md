---
i18n:
  source: subjects/firewall/e2-nftables-and-iptables.md
  source_hash: fbaa667ce0bc
  status: translated
---

# E2: Pemfilteran Paket dengan nftables

**Domain:** E — Firewalls, Traffic Filtering & Network Address Translation  
**Status:** Complete  
**Prerequisites:** Network fundamentals, TCP/UDP transport, IP addressing.

---

## 1. Tantangan Rekayasa: Pemfilteran Paket Kernel Modern

Server Linux yang terhubung ke jaringan menerima paket data secara terus-menerus. Sebagian paket adalah permintaan yang sah untuk layanan yang sedang berjalan (seperti SSH pada port 22 atau HTTPS pada port 443). Sebagian paket lainnya adalah pemindaian port berbahaya, paket palsu (spoofed), atau upaya koneksi yang tidak sah.

Tanpa firewall, kernel Linux meneruskan setiap paket masuk secara langsung ke soket lokal mana pun yang kebetulan terbuka, membuat layanan internal rentan terekspos.

Di Linux modern (Debian 12+), **nftables** adalah subsistem kernel Netfilter otoritatif yang memeriksa, memfilter, dan mentransformasi paket jaringan.

Dalam pelajaran ini, Anda akan mengonfigurasi, memvalidasi, menguji, merusak, dan memperbaiki aturan firewall host enterprise menggunakan `nftables`.

---

## 2. Langkah 1: Instal nftables dan Alat Diagnostik

Instal `nftables` dan alat inspeksi jaringan pada mesin Debian Anda:

```bash
sudo apt-get update && sudo apt-get install -y nftables conntrack tcpdump
```

### Pahami perintah dan paket yang diinstal

- `sudo`: Menjalankan manajer paket dengan hak istimewa root yang diperlukan untuk mengonfigurasi subsistem kernel Netfilter.
- `apt-get update`: Menyinkronkan indeks repositori paket Debian.
- `apt-get install -y`: Menginstal paket secara non-interaktif.
- `nftables`: Alat baris perintah ruang pengguna (`/usr/sbin/nft`) yang mengompilasi ruleset dan mengirimkannya melalui soket Netlink ke mesin kernel `nf_tables`.
- `conntrack`: Alat CLI administratif untuk memeriksa dan memanipulasi tabel pelacakan koneksi kernel Linux (`/proc/net/nf_conntrack`).
- `tcpdump`: Utilitas packet sniffer yang digunakan untuk memverifikasi kedatangan dan penolakan paket pada tingkat kabel jaringan.

Aktifkan dan verifikasi layanan systemd:

```bash
sudo systemctl enable nftables
sudo systemctl start nftables
```

---

## 3. Langkah 2: Konfigurasi Firewall Host (/etc/nftables.conf)

Buka `/etc/nftables.conf`:

```bash
sudo nano /etc/nftables.conf
```

Masukkan konfigurasi berikut secara tepat ke dalam file:

```nft
#!/usr/sbin/nft -f

flush ruleset

table inet filter {
    chain input {
        type filter hook input priority filter;
        policy drop;

        iifname "lo" accept;

        ct state established,related accept;
        ct state invalid drop;

        tcp dport 22 accept;
        tcp dport 80 accept;
        tcp dport 443 accept;

        udp dport 53 accept;
        tcp dport 53 accept;
    }

    chain forward {
        type filter hook forward priority filter;
        policy drop;
    }

    chain output {
        type filter hook output priority filter;
        policy accept;
    }
}
```

---

## 4. Langkah 3: Pahami Apa yang Baru Saja Anda Konfigurasikan

Mari kita periksa setiap baris dari kumpulan aturan ini.

**Header Skrip & Reset**

```nft
#!/usr/sbin/nft -f
flush ruleset
```

- `#!/usr/sbin/nft -f`: Baris shebang yang memungkinkan `/etc/nftables.conf` dieksekusi langsung sebagai skrip biner.
- `flush ruleset`: Menghapus seluruh tabel, rantai, dan aturan yang ada di semua famili alamat di memori kernel secara atomik. Ini menjamin bahwa memuat ulang file akan sepenuhnya menggantikan aturan sebelumnya alih-alih menambahkan duplikat yang tumpang tindih.

**Deklarasi Tabel**

```nft
table inet filter {
```

- `table`: Membuat wadah kumpulan aturan.
- `inet`: Menentukan famili alamat dual-stack. Tabel `inet` memeriksa paket IPv4 dan IPv6 secara bersamaan dengan satu set aturan terpadu.
- `filter`: Nama tabel yang ditentukan oleh pengguna.

**Rantai Input (Input Chain)**

```nft
    chain input {
        type filter hook input priority filter;
        policy drop;
```

- `chain input`: Mendeklarasikan rantai aturan bernama `input`.
- `type filter`: Jenis rantai standar untuk pemfilteran paket dasar.
- `hook input`: Menghubungkan rantai ini ke hook Netfilter `NF_INET_LOCAL_IN`. Hook ini dipicu untuk semua paket yang dialamatkan ke soket lokal pada host ini.
- **Mengapa rantai input berbeda dari forward dan output:**
  - `input`: Paket yang ditujukan untuk proses yang berjalan di mesin lokal ini.
  - `forward`: Paket transit yang melewati mesin ini menuju jaringan lain (routing).
  - `output`: Paket yang dibuat oleh proses lokal yang keluar meninggalkan mesin.
- `priority filter`: Menetapkan prioritas evaluasi ke `0` (prioritas pemfilteran Netfilter standar).
- `policy drop;`: **Kebijakan Default Fail-Closed.** Jika paket masuk mencapai akhir rantai tanpa cocok dengan aturan `accept` apa pun, kernel akan langsung membuang paket tersebut secara senyap!

**Lalu Lintas Loopback**

```nft
        iifname "lo" accept;
```

- `iifname`: Mencocokkan nama antarmuka jaringan masuk.
- `"lo"`: Adaptor loopback lokal (`127.0.0.1` dan `::1`).
- `accept;`: Menerima paket. Komunikasi antar-proses lokal (seperti aplikasi yang berkomunikasi dengan database lokal atau resolver DNS lokal) harus selalu diterima.

**Pelacakan Koneksi (Stateful Inspection)**

```nft
        ct state established,related accept;
        ct state invalid drop;
```

- `ct state`: Meminta informasi ke tabel pelacakan status koneksi kernel `nf_conntrack`.
- `established`: Mencocokkan paket yang merupakan bagian dari koneksi dua arah yang telah melihat paket di kedua arah (misalnya sesi TCP yang telah mapan atau permintaan/balasan UDP).
- `related`: Mencocokkan paket yang memulai koneksi baru yang terkait dengan koneksi yang sudah ada (misalnya pesan kesalahan ICMP atau transfer data FTP).
- **Aturan penempatan:** Menempatkan `ct state established,related accept;` di baris paling atas menjamin bahwa 99% paket jaringan cocok seketika dalam waktu $O(1)$ tanpa perlu mengevaluasi aturan di bawahnya.
- `invalid drop;`: Membuang paket yang tidak dapat diidentifikasi (misalnya header TCP yang cacat atau nomor urut di luar jendela).

**Port Layanan**

```nft
        tcp dport 22 accept;
        tcp dport 80 accept;
        tcp dport 443 accept;

        udp dport 53 accept;
        tcp dport 53 accept;
```

- `tcp dport`: Mencocokkan port tujuan TCP.
- `22`: Port manajemen jarak jauh SSH.
- `80` & `443`: Port server web HTTP dan HTTPS.
- `udp dport 53` & `tcp dport 53`: Port kueri dan transfer zona DNS.

**Rantai Forward dan Output**

```nft
    chain forward {
        type filter hook forward priority filter;
        policy drop;
    }

    chain output {
        type filter hook output priority filter;
        policy accept;
    }
```

- `chain forward`: Lalu lintas transit dibuang karena host ini adalah server mandiri, bukan router.
- `chain output`: Paket keluar yang dihasilkan secara lokal diizinkan secara default (`policy accept`).

---

## 5. Langkah 4: Validasi, Muat, dan Periksa Ruleset

### Validasi sintaksis sebelum diterapkan

```bash
sudo nft -c -f /etc/nftables.conf
```

- `-c`: Memeriksa sintaksis konfigurasi saja tanpa menerapkan perubahan ke kernel yang sedang berjalan.
- `-f`: File yang akan divalidasi.
- **Hasil yang diharapkan:** Keluar secara senyap dengan kode status 0.

### Muat ruleset ke dalam kernel

```bash
sudo nft -f /etc/nftables.conf
```

- Mentransfer seluruh ruleset ke dalam kernel secara atomik melalui soket Netlink.

### Periksa ruleset yang aktif

```bash
sudo nft list ruleset
```

- Menampilkan tabel dan rantai kernel aktif yang saat ini diberlakukan oleh Netfilter.

---

## 6. Langkah 5: Uji Perilaku Pemfilteran Paket

Dari host lain di jaringan:

### 1. Uji Port yang Diizinkan (SSH)

```bash
nc -zv 10.0.1.10 22
```

- `nc`: Utilitas Netcat.
- `-z`: Mode zero-I/O (memindai tanpa mengirim data).
- `-v`: Verbose (menampilkan pesan rinci).
- **Hasil yang diharapkan:** `Connection to 10.0.1.10 22 port [tcp/ssh] succeeded!`.

### 2. Uji Port yang Diblokir

Coba sambungkan ke port yang tidak terdaftar (seperti 8080):

```bash
nc -zv -w 3 10.0.1.10 8080
```

- `-w 3`: Batas waktu setelah 3 detik.
- **Hasil yang diharapkan:** Koneksi mengalami timeout karena kebijakan default adalah `drop`.

---

## 7. Langkah 6: Rusak, Diagnosis, dan Perbaiki (Rekayasa Kegagalan)

### Kegagalan 1: Pelacakan Status Koneksi Hilang (Dinding Satu Arah)

**Suntikkan kesalahan:** Di `/etc/nftables.conf`, beri komentar pada aturan pelacakan koneksi:

```nft
        # ct state established,related accept;
```

Muat ulang:
```bash
sudo nft -f /etc/nftables.conf
```

**Gejala:** Anda tidak dapat lagi membuat koneksi keluar dari server! Sebagai contoh, menjalankan `curl https://debian.org` akan hang tanpa batas waktu.

**Akar masalah:** Paket keluar meninggalkan mesin melalui `chain output` (policy accept), tetapi paket balasan yang kembali dari `debian.org` tiba di `chain input` pada port acak tinggi. Karena aturan `established` dihilangkan, paket balasan tersebut langsung mengenai `policy drop`!

**Perbaikan:** Kembalikan aturan `ct state established,related accept;` dan muat ulang dengan `sudo nft -f /etc/nftables.conf`.

---

### Kegagalan 2: Kesalahan Sintaksis (Titik Koma Hilang)

**Suntikkan kesalahan:** Hapus tanda titik koma setelah `policy drop` pada `chain input`:

```nft
        type filter hook input priority filter;
        policy drop
```

**Diagnosis:**
```bash
sudo nft -c -f /etc/nftables.conf
```

**Output yang Teramati:**
```text
/etc/nftables.conf:8:9-12: Error: syntax error, unexpected drop, expecting semicolon
        policy drop
               ^^^^
```

**Perbaikan:** Tambahkan tanda titik koma penutup `;` pada `policy drop;`.

---

## 8. Tantangan Penguasaan Praktis & Kriteria Penerimaan

Untuk menyelesaikan materi pelajaran ini, terapkan persyaratan berikut:

1. Tambahkan pembatasan laju (rate limiting) pada paket ping ICMP masuk agar penyerang jarak jauh tidak dapat membanjiri mesin:
   `ip protocol icmp icmp type echo-request limit rate 5/second accept;`
2. Blokir upaya SSH masuk dari satu IP berbahaya `203.0.113.50` sebelum aturan umum `tcp dport 22`:
   `ip saddr 203.0.113.50 drop;`
3. Validasi dengan `sudo nft -c -f /etc/nftables.conf`.
4. Terapkan konfigurasi dan verifikasi dengan `sudo nft list ruleset`.

**Kriteria Penerimaan:**
- `sudo nft -c -f /etc/nftables.conf` keluar dengan kode 0.
- `nc -zv 10.0.1.10 22` berhasil dari host yang berwenang.
- Port yang tidak terdaftar mengalami timeout seketika di bawah `policy drop`.
- Perintah curl keluar dan pembaruan apt berfungsi normal melalui aturan `ct state established,related accept`.
