---
i18n:
  source: subjects/dns/f1-dns-and-bind9.md
  source_hash: 7200bff988ad
  status: translated
---

# F1: Domain Name System (DNS) dan BIND9

**Domain:** F — DNS, DHCP, Time Sync, Cryptography & PKI  
**Status:** Complete  
**Prerequisites:** Network addressing (IPv4/IPv6), UDP/TCP transport, systemd service management.

---

## 1. Tantangan Rekayasa: Indireksi Penamaan Enterprise

Di dalam jaringan enterprise, layanan tidak boleh bergantung pada alamat IP mentah secara langsung. Jika server database Anda berpindah dari `10.0.1.10` ke `10.0.1.50`, seluruh alamat IP hardcoded di ratusan file konfigurasi aplikasi akan rusak secara bersamaan.

**Domain Name System (DNS)** memecahkan masalah ini dengan menyediakan lapisan penamaan hierarkis yang tangguh. Alih-alih terhubung ke IP mentah, aplikasi terhubung ke nama host seperti `int-mail.nusantara.id`. Server DNS kemudian menerjemahkan nama host tersebut ke alamat IP yang aktif saat ini.

Misi operasional kita dalam pelajaran ini:
- Membangun server DNS enterprise di Debian 12 pada alamat `10.0.1.10`.
- Menyediakan resolusi forward otoritatif untuk domain `nusantara.id`.
- Menyediakan resolusi reverse otoritatif untuk subnet `10.0.1.0/24`.
- Menyediakan resolusi rekursif yang aman khusus untuk subnet internal yang diizinkan (`127.0.0.0/8`, `10.0.1.0/24`, `10.0.2.0/24`).
- Mencegah rekursi terbuka untuk memblokir serangan amplifikasi DNS.

---

## 2. Langkah 1: Instal BIND9 dan Utilitas Diagnostik

Masuk ke server `10.0.1.10` dan instal BIND9:

```bash
sudo apt-get update && sudo apt-get install -y bind9 bind9utils dnsutils
```

### Pahami perintah dan paket yang diinstal

- `sudo`: Menjalankan manajer paket dengan hak istimewa root yang diperlukan untuk menulis ke direktori `/etc/bind` dan memasang file unit systemd.
- `apt-get update`: Mengunduh indeks paket terbaru dari repositori Debian sehingga sistem mengambil versi paket yang terverifikasi.
- `apt-get install -y`: Menginstal paket yang ditentukan tanpa meminta konfirmasi interaktif pada stdin (`-y`).
- `bind9`: Paket daemon inti yang menyediakan file biner `named`, templat konfigurasi default, dan unit `/lib/systemd/system/named.service`.
- `bind9utils`: Utilitas administratif, khususnya validator sintaksis `named-checkconf` dan `named-checkzone`.
- `dnsutils`: Alat diagnostik klien, terutama `dig` (Domain Information Groper), `nslookup`, dan `delv`.

Verifikasi bahwa daemon berjalan dalam kondisi default sebelum dikonfigurasi:

```bash
systemctl is-active bind9
```

`is-active` meminta status ke systemd dan mencetak `active` jika unit sedang berjalan, serta keluar dengan kode pengembalian 0.

---

## 3. Langkah 2: Konfigurasi Opsi Global Daemon (/etc/bind/named.conf.options)

Kita akan mengonfigurasi server DNS kita pada `10.0.1.10`.

Buka `/etc/bind/named.conf.options` di teks editor Anda:

```bash
sudo nano /etc/bind/named.conf.options
```

Masukkan konfigurasi berikut secara tepat ke dalam file:

```conf
acl "internal-networks" {
    127.0.0.0/8;
    10.0.1.0/24;
    10.0.2.0/24;
};

options {
    directory "/var/cache/bind";

    listen-on port 53 {
        127.0.0.1;
        10.0.1.10;
    };

    listen-on-v6 { none; };

    recursion yes;

    allow-query {
        internal-networks;
    };

    allow-recursion {
        internal-networks;
    };

    allow-transfer { none; };

    dnssec-validation auto;
};
```

### Pahami apa yang baru saja Anda konfigurasikan

**Pertama: Access Control List (ACL)**

```conf
acl "internal-networks" {
    127.0.0.0/8;
    10.0.1.0/24;
    10.0.2.0/24;
};
```

- `acl`: Kata kunci yang mendefinisikan Access Control List.
- `"internal-networks"`: Nama simbolik yang kita tentukan untuk kumpulan alamat ini. Kita akan merujuk pengenal ini nanti di aturan akses kita.
- `{` dan `}`: Membatasi daftar jaringan IP.
- `127.0.0.0/8;`: Mewakili rentang loopback lokal.
- `10.0.1.0/24;`: Mewakili jaringan internal LAN kita (`INT`).
- `10.0.2.0/24;`: Mewakili jaringan DMZ kita.
- `;`: Titik koma mengakhiri setiap pernyataan dan juga mengakhiri seluruh blok setelah kurung kurawal penutup.
- **Prinsip utama:** ACL tidak memberikan izin apa pun dengan sendirinya. ACL hanya membuat grup alamat bernama yang dirujuk oleh direktif lain.

**Kedua: blok opsi global**

```conf
options {
    directory "/var/cache/bind";
```

- `options`: Memperkenalkan parameter operasional global BIND.
- `directory`: Menentukan direktori kerja untuk `named`. Jalur relatif dalam deklarasi zona (seperti file dump zona slave atau jurnal transfer sekunder) diselesaikan relatif terhadap jalur ini.

**Ketiga: socket yang didengarkan (listening sockets)**

```conf
    listen-on port 53 {
        127.0.0.1;
        10.0.1.10;
    };

    listen-on-v6 { none; };
```

- `listen-on`: Menginstruksikan BIND alamat antarmuka IPv4 lokal mana yang harus mengikat soket UDP dan TCP pada port 53.
- `port 53`: Port standar IANA untuk kueri DNS dan transfer zona.
- `127.0.0.1;`: Mengikat loopback agar proses lokal dapat melakukan resolusi nama.
- `10.0.1.10;`: Mengikat antarmuka jaringan internal server sehingga host LAN dan DMZ dapat mencapai DNS.
- `listen-on-v6 { none; };`: Menonaktifkan pengikatan soket IPv6 jika lingkungan murni IPv4, mencegah pembuatan soket yang tidak perlu dan pencatatan error di log.

**Keempat: kontrol resolusi rekursif**

```conf
    recursion yes;

    allow-recursion {
        internal-networks;
    };
```

- `recursion yes;`: Mengaktifkan kemampuan pencarian rekursif. Ketika klien meminta domain eksternal (misalnya `debian.org`) yang tidak di-host secara otoritatif oleh server ini, BIND melakukan pencarian iteratif atas nama klien.
- `allow-recursion`: Membatasi klien mana saja yang boleh meminta resolusi rekursif.
- `internal-networks;`: Merujuk ke ACL yang kita buat sebelumnya.
- **Kerentanan Amplifikasi DNS:** Jika Anda menyetel `recursion yes;` tetapi mengizinkan klien mana pun di Internet melakukan rekursi (`allow-recursion { any; };`), penyerang dapat mengirimkan kueri UDP 60-byte dengan IP palsu (spoofed IP) ke server Anda, yang akan membalas dengan paket 3.000-byte ke korban, mengubah server Anda menjadi senjata DDoS aktif! Membatasi rekursi secara ketat hanya untuk `internal-networks` mengeliminasi risiko ini.

**Kelima: izin kueri**

```conf
    allow-query {
        internal-networks;
    };
```

- `allow-query`: Menentukan klien mana yang diizinkan mengirim kueri ke server ini.
- **Berbeda dari rekursi:** `allow-query` mengatur akses ke semua rekaman (termasuk zona otoritatif). Jika Anda meng-host domain otoritatif publik, `allow-query` akan bernilai `{ any; };` sedangkan `allow-recursion` tetap dibatasi untuk `{ internal-networks; };`.

**Keenam: keamanan transfer zona**

```conf
    allow-transfer { none; };
```

- `allow-transfer`: Mengontrol host mana yang dapat menjalankan `AXFR` (Full Zone Transfer) untuk mengunduh seluruh isi zona DNS.
- `none;`: Menonaktifkan transfer zona secara global secara default. Jika server DNS sekunder ditambahkan nanti, kita memberikan hak transfer eksplisit per-zona menggunakan kunci TSIG.
- **Risiko transfer terbuka:** Transfer zona tanpa batas memungkinkan siapa pun mengekspor setiap nama host, alamat IP, dan nama layanan internal di organisasi Anda.

**Ketujuh: validasi DNSSEC**

```conf
    dnssec-validation auto;
```

- `dnssec-validation auto;`: Mengarahkan BIND untuk memvalidasi tanda tangan kriptografis pada rekaman eksternal menggunakan ICANN Root Trust Anchor bawaan (`bind.keys`), melindungi klien internal terhadap peracunan cache DNS (cache poisoning) dan respons palsu.

---

## 4. Langkah 3: Deklarasikan Zona Otoritatif (/etc/bind/named.conf.local)

BIND harus mengetahui zona mana saja yang dimilikinya secara otoritatif.

Buka `/etc/bind/named.conf.local`:

```bash
sudo nano /etc/bind/named.conf.local
```

Masukkan konfigurasi berikut ke dalam file:

```conf
// Forward authoritative zone for nusantara.id
zone "nusantara.id" IN {
    type primary;
    file "/etc/bind/zones/db.nusantara.id";
    allow-transfer { none; };
};

// Reverse authoritative zone for 10.0.1.0/24
zone "1.0.10.in-addr.arpa" IN {
    type primary;
    file "/etc/bind/zones/db.10.0.1";
    allow-transfer { none; };
};
```

### Pahami apa yang baru saja Anda konfigurasikan

- `zone "nusantara.id" IN`: Mendeklarasikan namespace domain otoritatif di kelas Internet (`IN`).
- `type primary;`: Menyatakan bahwa nameserver ini adalah sumber kebenaran otoritatif untuk zona ini (memegang salinan master dari file zona). Dalam konfigurasi BIND lama, kata kunci `type master;` digunakan sebagai sinonim.
- `file "/etc/bind/zones/db.nusantara.id";`: Jalur sistem file absolut ke file definisi zona.
- `zone "1.0.10.in-addr.arpa" IN`: Mendeklarasikan zona pemetaan DNS terbalik (reverse DNS).
- **Aturan Pembalikan Oktet:** Dalam IPv4, prefiks subnet ditulis dari kiri ke kanan (`10.0.1.x`), tetapi hierarki domain DNS berjalan dari kanan ke kiri (`host.domain.tld`). Untuk memetakan alamat IP secara hierarkis, RFC 1035 membalikkan urutan oktet: `10.0.1.x` menjadi `1.0.10.in-addr.arpa`.

---

## 5. Langkah 4: Susun Rekaman Zona RFC 1035

Buat direktori penyimpanan zona:

```bash
sudo mkdir -p /etc/bind/zones
```

Buat file zona forward `/etc/bind/zones/db.nusantara.id`:

```bash
sudo nano /etc/bind/zones/db.nusantara.id
```

Tuliskan rekaman-rekaman berikut:

```dns
$TTL 300
$ORIGIN nusantara.id.
@       IN SOA  int-mail.nusantara.id. hostmaster.nusantara.id. (
                2026113001 ; Serial (YYYYMMDDnn)
                3600       ; Refresh (1 hour)
                900        ; Retry (15 minutes)
                604800     ; Expire (1 week)
                300 )      ; Minimum / Negative cache TTL (5 minutes)

; Authoritative Nameservers
        IN NS   int-mail.nusantara.id.

; Infrastructure Core A Records
int-mail    IN A    10.0.1.10
fw          IN A    10.0.1.254
web-lb      IN A    10.0.2.10
web-01      IN A    10.0.2.11
web-02      IN A    10.0.2.12
client      IN A    200.200.200.100

; Service Aliases & Endpoints
ns1         IN A    10.0.1.10
mail        IN A    10.0.1.10
www         IN A    10.0.2.10

; Mail Exchanger
@           IN MX   10 int-mail.nusantara.id.
```

Sekarang buat file zona reverse `/etc/bind/zones/db.10.0.1`:

```bash
sudo nano /etc/bind/zones/db.10.0.1
```

Tuliskan rekaman pemetaan terbalik:

```dns
$TTL 300
$ORIGIN 1.0.10.in-addr.arpa.
@       IN SOA  int-mail.nusantara.id. hostmaster.nusantara.id. (
                2026113001 ; Serial
                3600       ; Refresh
                900        ; Retry
                604800     ; Expire
                300 )      ; Minimum

; Authoritative Nameserver for reverse lookup
        IN NS   int-mail.nusantara.id.

; PTR Records (IP host octet -> FQDN)
10      IN PTR  int-mail.nusantara.id.
254     IN PTR  fw.nusantara.id.
```

### Pahami apa yang baru saja Anda konfigurasikan

- `$TTL 300`: Nilai default Time To Live (5 menit) untuk semua rekaman yang tidak memiliki TTL eksplisit. Resolver menyimpan respons di cache selama 300 detik sebelum menanyakan kembali.
- `$ORIGIN nusantara.id.`: Menetapkan domain dasar yang ditambahkan ke semua nama yang tidak memenuhi syarat (unqualified names).
- **Aturan Titik Penutup (Trailing Dot):** Nama domain apa pun yang diakhiri dengan titik (`int-mail.nusantara.id.`) adalah Fully Qualified Domain Name (FQDN). Nama apa pun tanpa titik penutup akan secara otomatis ditambahkan `$ORIGIN`. Jika Anda menulis `int-mail.nusantara.id` (tanpa titik penutup), BIND akan memperluasnya menjadi `int-mail.nusantara.id.nusantara.id.`, menyebabkan resolusi DNS gagal!
- `@`: Simbol yang mewakili nilai `$ORIGIN` saat ini (`nusantara.id.`).
- `SOA` (Start of Authority):
  - `int-mail.nusantara.id.`: Server nama master primer untuk zona ini.
  - `hostmaster.nusantara.id.`: Email administrator teknis (titik pertama `.` mewakili tanda `@`, berarti `hostmaster@nusantara.id`).
  - `2026113001`: Nomor serial dalam format `YYYYMMDDnn`. Harus dinaikkan setiap kali file zona diedit agar server sekunder mendeteksi pembaruan.
  - `3600` (Refresh): Seberapa sering server sekunder meminta informasi SOA primer.
  - `900` (Retry): Interval percobaan ulang jika server primer tidak merespons.
  - `604800` (Expire): Batas waktu di mana server sekunder berhenti menjawab kueri jika primer tetap tidak dapat dijangkau.
  - `300` (Minimum): Durasi caching negatif (RFC 2308). Resolver menyimpan respons `NXDOMAIN` (domain tidak ada) di cache selama 300 detik.
- `NS`: Mengidentifikasi nameserver otoritatif untuk zona tersebut.
- `A`: Pemetaan alamat IPv4 32-bit.
- `PTR`: Rekaman pointer yang memetakan oktet IP kembali ke FQDN kanonisnya.
- `MX 10`: Rekaman Mail Exchanger. Prioritas `10` menentukan preferensi pengiriman (nilai lebih rendah memiliki prioritas lebih tinggi).

---

## 6. Langkah 5: Validasi Konfigurasi Sebelum Memuat Ulang

Jangan pernah me-restart atau memuat ulang server DNS produksi tanpa memvalidasi sintaksis terlebih dahulu!

### Periksa sintaksis konfigurasi

```bash
sudo named-checkconf
```

- `sudo named-checkconf`: Mem-parsing `/etc/bind/named.conf` dan semua file `.options` dan `.local` yang disertakan.
- **Hasil yang diharapkan:** Keluar secara senyap dengan kode status 0. Jika ada titik koma yang hilang atau kurung kurawal yang tidak cocok, perintah akan mencetak nama file dan nomor baris yang tepat.

### Periksa konfigurasi DAN file zona

```bash
sudo named-checkconf -z
```

- `-z`: Menginstruksikan `named-checkconf` untuk memuat dan memvalidasi semua zona primer yang dideklarasikan dalam konfigurasi.
- **Output yang diharapkan:**
  ```text
  zone nusantara.id/IN: loaded serial 2026113001
  zone 1.0.10.in-addr.arpa/IN: loaded serial 2026113001
  ```

### Verifikasi integritas zona individual

```bash
sudo named-checkzone -i full -D nusantara.id /etc/bind/zones/db.nusantara.id
```

- `-i full`: Menjalankan pemeriksaan integritas semantik (misalnya memverifikasi target MX dan NS memiliki rekaman A yang valid dan cocok).
- `-D`: Menampilkan zona kanonis dengan semua nama yang diperluas sepenuhnya, memperlihatkan kesalahan titik penutup yang hilang secara gamblang.
- **Hasil yang diharapkan:** Mencetak kata `OK` beserta nomor serial di akhir output.

---

## 7. Langkah 6: Terapkan Konfigurasi dan Periksa Soket

Muat ulang daemon yang sedang berjalan:

```bash
sudo systemctl reload bind9
```

- `systemctl reload bind9`: Mengirim sinyal `SIGHUP` ke proses master BIND. BIND membaca ulang konfigurasi dan file zona tanpa mematikan thread pekerja yang aktif atau menjatuhkan paket kueri.

Verifikasi status unit:

```bash
systemctl status bind9 --no-pager
```

Periksa socket yang sedang mendengarkan secara aktif:

```bash
sudo ss -lntup | grep ':53'
```

- `ss`: Utilitas statistik socket.
- `-l`: Hanya tampilkan listening sockets.
- `-n`: Output numerik (menampilkan port `53`, tidak menerjemahkannya ke kata `"domain"`).
- `-t`: Tampilkan socket TCP.
- `-u`: Tampilkan socket UDP.
- `-p`: Tampilkan nama proses dan PID yang memiliki setiap socket.
- **Output yang diharapkan:** Socket mendengarkan pada `127.0.0.1:53` dan `10.0.1.10:53` untuk kedua protokol `udp` dan `tcp` di bawah nama proses `named`.

---

## 8. Langkah 7: Uji Perilaku Operasional dengan dig

Jalankan kueri fungsional nyata terhadap nameserver kita di `10.0.1.10`.

### 1. Uji SOA dan Flag Otoritatif

```bash
dig @10.0.1.10 nusantara.id SOA
```

Periksa respons:
- Pastikan status bernilai `status: NOERROR`.
- Cari flag `aa` pada baris flag header: `flags: qr aa rd ra`. Flag `aa` membuktikan server ini **otoritatif** untuk domain `nusantara.id`.

### 2. Uji Resolusi Host Forward

```bash
dig @10.0.1.10 web-lb.nusantara.id A +short
```

- `+short`: Menekan komentar dan bagian header, hanya mencetak data jawaban.
- **Output yang diharapkan:** `10.0.2.10`.

### 3. Uji Resolusi DNS Terbalik (Reverse DNS)

```bash
dig @10.0.1.10 -x 10.0.1.10 +short
```

- `-x 10.0.1.10`: Secara otomatis membalikkan alamat IPv4 menjadi `10.1.0.10.in-addr.arpa` dan menetapkan tipe kueri ke `PTR`.
- **Output yang diharapkan:** `int-mail.nusantara.id.`.

### 4. Uji Resolusi Rekursif untuk Domain Eksternal

```bash
dig @10.0.1.10 example.com A
```

- Pastikan status bernilai `status: NOERROR` dan bagian jawaban berisi alamat IP publik.
- Karena kueri kita berasal dari IP yang diizinkan di ACL `internal-networks`, BIND berhasil melakukan resolusi rekursif untuk kita.

---

## 9. Langkah 8: Rusak, Diagnosis, dan Perbaiki (Rekayasa Kegagalan)

Untuk menguasai rekayasa DNS, Anda harus mampu mendiagnosis kegagalan di bawah tekanan.

### Kegagalan 1: Jebakan Kehilangan Titik Penutup (Trailing Dot)

**Suntikkan kesalahan:** Edit `/etc/bind/zones/db.nusantara.id` dan hapus titik penutup dari `int-mail.nusantara.id.` pada baris rekaman NS:

```dns
        IN NS   int-mail.nusantara.id
```

**Muat ulang dan amati:**
```bash
sudo systemctl reload bind9
dig @10.0.1.10 nusantara.id NS
```

**Gejala yang Teramati:** Rekaman NS kembali sebagai `int-mail.nusantara.id.nusantara.id.`. Resolver eksternal tidak dapat mencapai nameserver karena nama domain duplikat tersebut tidak ada.

**Perintah diagnostik:**
```bash
sudo named-checkzone -D nusantara.id /etc/bind/zones/db.nusantara.id | grep NS
```
Hasil dump `-D` langsung memperlihatkan penggabungan domain duplikat.

**Perbaikan:** Kembalikan titik penutup `int-mail.nusantara.id.` dan muat ulang BIND.

---

### Kegagalan 2: Kesalahan Sintaksis (Titik Koma Hilang)

**Suntikkan kesalahan:** Di `/etc/bind/named.conf.options`, hapus tanda titik koma setelah `recursion yes`:

```conf
    recursion yes
```

**Diagnosis:**
```bash
sudo named-checkconf
```

**Output yang Teramati:**
```text
/etc/bind/named.conf.options:15: missing ';' before 'allow-query'
```
Perhatikan bahwa parser menandai baris 15 (direktif berikutnya) karena penghentian pernyataan dihilangkan pada baris 14.

**Perbaikan:** Tambahkan tanda titik koma penutup `;` dan verifikasi dengan `named-checkconf`.

---

### Kegagalan 3: Penolakan Kueri yang Tidak Sah (Refused Query)

**Uji ACL:** Lakukan kueri ke server dengan menentukan IP sumber klien yang tidak diizinkan atau dari jaringan eksternal di luar `internal-networks`:

```bash
dig @10.0.1.10 example.com A
```

Jika kueri berasal dari subnet yang tidak sah (misalnya WAN `200.200.200.100`), BIND merespons dengan:

```text
;; ->>HEADER<<- opcode: QUERY, status: REFUSED, id: 18294
```

**Akar masalah:** IP klien tidak cocok dengan ACL `allow-query` atau `allow-recursion`. Server menolak untuk melakukan rekursi, melindungi server dari penyalahgunaan open recursion.

---

## 10. Tantangan Penguasaan Praktis & Kriteria Penerimaan

Untuk menyelesaikan materi pelajaran ini, terapkan persyaratan berikut secara mandiri:

1. Tambahkan rekaman cadangan mail exchanger yang mengarah ke `mail-backup.nusantara.id` dengan prioritas `20` dan IP `10.0.1.20`.
2. Konfigurasikan reverse DNS untuk `10.0.1.20` yang memetakan ke `mail-backup.nusantara.id.`.
3. Tambahkan rekaman TXT untuk autentikasi email SPF pada zone apex:
   `"v=spf1 mx ip4:10.0.1.10 -all"`
4. Verifikasi dengan `named-checkconf -z` dan uji kueri dengan `dig @10.0.1.10 nusantara.id TXT +short`.

**Kriteria Penerimaan:**
- `named-checkconf -z` keluar dengan status 0 dan melaporkan semua zona berhasil dimuat.
- `ss -lntup | grep :53` menunjukkan `named` mendengarkan secara ketat pada `127.0.0.1` dan `10.0.1.10`.
- `dig @10.0.1.10 nusantara.id SOA` mengembalikan `flags: qr aa rd ra`.
- Kueri domain eksternal menghasilkan `NOERROR` untuk klien internal dan `REFUSED` untuk klien yang tidak sah.
