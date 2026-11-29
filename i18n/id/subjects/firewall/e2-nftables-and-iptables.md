---
i18n:
  source: subjects/firewall/e2-nftables-and-iptables.md
  source_hash: 6da55d7e5a0a
  status: translated
---

# E2: Arsitektur, Semantik, dan Migrasi nftables dan iptables

> **Metadata Modul**  
> **Domain**: E — Linux Firewall dan Pemrosesan Paket  
> **Prasyarat**: E1 (Kerangka Netfilter dan Pelacakan Koneksi)  
> **Sistem Sasaran**: Kernel Linux 5.15+ / 6.x; Debian 13/12, Ubuntu 22.04/24.04, RHEL 9 / Rocky Linux 9  
> **Status**: Selesai

---

## 1. Pendahuluan dan Definisi Masalah

Netfilter (E1) menyediakan lima hook intersepsi paket pada kernel, namun hook itu sendiri tidak melakukan apa pun hingga mesin kebijakan mendaftarkan callback untuk mengevaluasi paket. Selama lebih dari dua dekade, **`iptables`** (bersama biner saudaranya `ip6tables`, `arptables`, dan `ebtables`) berfungsi sebagai antarmuka firewall utama Linux. Namun, ketika jaringan ditingkatkan ke dual-stack IPv4/IPv6, antarmuka multi-gigabit, dan orkestrasi otomatis, `iptables` mencapai empat dinding arsitektur struktural:

1. **Duplikasi protokol**: Biner ruang pengguna yang terpisah dan subsistem kernel yang terpisah (`ip_tables`, `ip6_tables`, `arp_tables`, `ebtables`) memaksa administrator untuk mempertahankan kumpulan aturan duplikat untuk IPv4 dan IPv6, sehingga mengundang penyimpangan kebijakan.
2. **Penggantian kumpulan aturan non-atomik**: `iptables-restore` membuat serial seluruh tabel sebagai blob biner, memperoleh kunci kernel global, dan menukarnya—bahkan memasukkan satu aturan melalui `iptables -A` menyalin seluruh tabel dari kernel, menambahkan satu struct, dan memasukkan kembali seluruh blob.
3. **Penjelajahan aturan $O(N)$ linier**: Setiap aturan dalam rantai dievaluasi secara berurutan. Mencocokkan 5.000 IP yang diblokir memerlukan 5.000 perbandingan aturan per paket kecuali administrator memasang subsistem `ipset` eksternal.
4. **Tabel bawaan yang kaku**: Tabel tetap (`raw`, `mangle`, `nat`, `filter`) mendaftarkan callback pada hook tetap meskipun kosong, sehingga menimbulkan overhead traversal hook Netfilter yang tidak diperlukan.

**`nftables`** (diperkenalkan di Linux 3.13, 2014) menggantikan `x_tables` dengan mesin virtual bytecode berbasis register **mesin virtual bytecode berbasis register (`nf_tables`)**, API transaksi batch Netlink atomik, tabel dual-stack asli (`inet`), dan $O(1)$ / $O(\log bawaan) N)$ set, kamus (peta), dan peta putusan (`vmap`).

---

## 2. Sejarah dan Terminologi

- **`x_tables` (`iptables-legacy`)**: Mesin pencocokan paket Netfilter klasik menggunakan transfer gumpalan biner `setsockopt()`/`getsockopt()` dan modul kernel pencocokan/target C yang dikompilasi (`xt_conntrack`, `xt_tcpudp`, `xt_multiport`).
- **`nf_tables` (`nftables`)**: Mesin Netfilter modern yang menggunakan `nfnetlink` (`NETLINK_NETFILTER`) untuk memuat ekspresi bytecode berbasis register ringkas ke dalam VM kernel—kecocokan protokol baru dapat ditambahkan di ruang pengguna (`nft`) tanpa mengkompilasi ulang modul kernel untuk setiap kolom header.
- **`iptables-nft` (`xtables-nft-multi`)**: Lapisan terjemahan kompatibilitas yang menerima sintaksis CLI `iptables` klasik tetapi mengkompilasi aturan ke dalam bytecode Netlink `nf_tables` di kernel.
- **Keluarga**: Domain protokol tabel `nftables` (`inet`, `ip`, `ip6`, `arp`, `bridge`, `netdev`).
- **Rantai Dasar vs. Rantai Biasa**: *Rantai dasar* menempel langsung ke kait Netfilter dengan `type`, `hook`, `priority`, dan `policy` default. *Rantai biasa* tidak memiliki pengait dan hanya tercapai ketika rantai lain memanggilnya melalui `jump` atau `goto`.
- **Set / Map / Verdict Map (`vmap`)**: Hash asli `nf_tables`, pohon merah-hitam, atau struktur data bitmap yang memungkinkan pencarian $O(1)$ atau $O(\log N)$ langsung di dalam aturan.
- **Menangani**: Integer 64-bit unik yang ditetapkan oleh kernel ke setiap tabel, rantai, aturan, dan elemen set (`# handle 7`), digunakan untuk menghapus atau mengganti aturan tertentu secara atom tanpa kondisi balapan nomor baris.

---

## 3. Dasar-dasar

### 3.1 Keluarga `nftables` dan Model Data

Tidak seperti `iptables` (yang membuat tabel `filter`, `nat`, `mangle`, dan `raw` sebelumnya), `nftables` dimulai **benar-benar kosong**. Tidak ada yang disaring sampai Anda membuat meja dan memasang rantai dasar ke pengait.

| Keluarga | Ruang Lingkup | Kait yang Tersedia |
| :--- | :--- | :--- |
| **`inet`** | IPv4 tumpukan ganda **dan** IPv6 dalam satu tabel | `prerouting`, `input`, `forward`, `output`, `postrouting` |
| **`ip`** | Hanya IPv4 | `prerouting`, `input`, `forward`, `output`, `postrouting` |
| **`ip6`** | Hanya IPv6 | `prerouting`, `input`, `forward`, `output`, `postrouting` |
| **`arp`** | Bingkai ARP (batas L2/L3) | `input`, `output` |
| **`bridge`** | Bingkai yang dijembatani L2 | `prerouting`, `input`, `forward`, `output`, `postrouting` |
| **`netdev`** | Masuk/keluar awal Per-NIC (sebelum `ip_rcv`) | `ingress` (Linux 4.2+), `egress` (Linux 5.16+) |

### 3.2 Tipe Rantai, Prioritas, dan Semantik Kait Konjungtif

Rantai dasar memerlukan empat properti: `type`, `hook`, `priority`, dan `policy`:
- **Jenis Rantai**:
  - `filter`: Pemfilteran paket standar (`accept`, `drop`, `reject`). Berlaku di semua keluarga.
  - `nat`: Terjemahan Alamat Jaringan (`ip`, `ip6`, dan `inet` sejak Linux 5.2). Hanya **paket pertama** (`ct state new`) yang melintasi rantai `nat`; paket berikutnya menggunakan pengikatan terjemahan `nf_conntrack`.
  - `route`: Menjalankan kembali `ip_route_output` jika `ip daddr`, `meta mark`, atau `tos` diubah (hanya valid di `output`).
- **Alias Prioritas Standar** (nilai numerik yang lebih rendah dijalankan lebih awal):
  - `raw` (`-300`) → `conntrack` (`-200`, internal `nf_conntrack`) → `mangle` (`-150`) → `dstnat` (`-100`) → `filter` (`0`) → `security` (`50`) → `srcnat` (`100`).
  - Offset aritmatika valid: `priority filter + 10;` (`10`) atau `priority -10;`.

**Aturan Penting — Evaluasi Konjungtif di Seluruh Rantai Dasar**:  
Jika dua rantai dasar terpisah menempel pada **kait yang sama** (misalnya, `table inet a` dengan `priority -10` dan `table inet b` dengan `priority 0`), `accept` dalam rantai `-10` hanya keluar dari rantai *itu*—Netfilter masih meneruskan paket ke Rantai `0`! Sebuah paket harus diterima oleh **setiap** rantai dasar yang terdaftar di hook agar dapat bertahan. Sebaliknya, `drop` di rantai dasar *apa pun* akan segera menghancurkan paket.

### 3.3 Set, Peta, dan Peta Putusan (`vmap`)

- **Kumpulan Anonim**: Sebaris, tidak dapat diubah, tercakup dalam satu aturan, otomatis dibebaskan saat aturan dihapus:
  ```nft
  tcp dport { 22, 80, 443 } terima
  ```
- **Set Bernama**: Cakupan tabel, dapat diubah saat runtime (`nft add element ...`), mendukung `flags interval;` (rentang CIDR), `flags timeout;` (daftar ban dinamis yang kedaluwarsa secara otomatis), dan `counter` per elemen:
  ```nft
  setel daftar blokir {
      ketik ipv4_addr
      interval tanda, batas waktu
  }
  ```
- **Peta Putusan (`vmap`)**: Memetakan kunci paket langsung ke putusan (`accept`, `drop`, `jump <chain>`), menggantikan puluhan aturan `if/else` berurutan dengan satu pencarian hash $O(1)$:
  ```nft
  tcp dport vmap { 22 : lompat ssh_rules, 80 : terima, 443 : terima }
  ```

### 3.4 Putusan: `accept`, `drop`, `reject`, `jump`, `goto`, `return`

- **`accept` / `drop` / `reject`**: Keputusan terminal untuk rantai dasar saat ini (`reject` mengirimkan ICMP yang tidak dapat dijangkau atau TCP RST sebelum dibatalkan).
- **`jump <chain>`**: Mendorong penunjuk kembali ke tumpukan panggilan internal. Jika `<chain>` selesai atau mencapai `return`, eksekusi dilanjutkan pada **aturan berikutnya** dalam rantai pemanggil.
- **`goto <chain>`**: Mentransfer kontrol **tanpa** menekan penunjuk kembali. Jika `<chain>` selesai atau mengenai `return`, aturan pemanggil yang tersisa akan dilewati dan kembali ke pemanggil *penelepon* (atau menerapkan rantai dasar `policy`).

---

## 4. Arsitektur

### 4.1 Arsitektur `nftables` vs. `iptables`

```mermaid
flowchart LR
    subgraph "User Space"
        NFT_CLI["nft CLI / libnftables"]
        IPT_NFT["iptables-nft CLI<br/>(xtables-nft-multi)"]
        IPT_LEG["iptables-legacy CLI<br/>(xtables-legacy-multi)"]
    end

    subgraph "Kernel Space (Netfilter)"
        NL["nfnetlink (NETLINK_NETFILTER)"]
        VM["nf_tables Bytecode VM<br/>(Registers, Sets, Maps)"]
        XT["x_tables (ip_tables / ip6_tables)<br/>(Blob + C Match/Target Modules)"]
        HOOKS["Netfilter Hooks<br/>(PRE_ROUTING, LOCAL_IN, FORWARD, LOCAL_OUT, POST_ROUTING)"]
    end

    NFT_CLI -->|"Netlink Atomic Batch"| NL
    IPT_NFT -->|"Translated Netlink"| NL
    NL --> VM
    VM --> HOOKS
    IPT_LEG -->|"setsockopt() Blob"| XT
    XT --> HOOKS
```


### 4.2 Tabel `iptables` dan Matriks Rantai

Di `iptables`, empat tabel utama dipetakan ke kait tetap:

| Tabel | Tujuan | `PREROUTING` | `INPUT` | `FORWARD` | `OUTPUT` | `POSTROUTING` |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **`raw`** | Bebaskan paket dari conntrack (`-j CT --notrack`) | ✓ | — | — | ✓ | — |
| **`mangle`** | Mengubah header paket (`TOS`, `TTL`, `MARK`) | ✓ | ✓ | ✓ | ✓ | ✓ |
| **`nat`** | Terjemahan alamat/port (`DNAT`, `SNAT`, `MASQUERADE`) | ✓ | ✓ | — | ✓ | ✓ |
| **`filter`** | Menerima, membatalkan, atau menolak paket (tabel default) | — | ✓ | ✓ | ✓ | — |

*(Catatan: `iptables` juga menyertakan tabel `security` untuk SELinux/AppArmor `SECMARK` yang berjalan setelah `filter`.)*

---

## 5. Mekanisme Internal

### 5.1 `nf_tables` Bytecode VM dan Transaksi Netlink

Saat `nft -f /etc/nftables.conf` dijalankan:
1. **Kompilasi `libnftables`**: Pustaka ruang pengguna mengubah dan menguraikan konfigurasi menjadi Pohon Sintaks Abstrak (AST), menyelesaikan makro `define`, dan mengompilasi setiap aturan ke dalam urutan linear **ekspresi** (misalnya, `meta load l4proto`, `cmp eq 6`, `payload load transport 2 bytes @2`, `lookup set`, `immediate verdict accept`).
2. **Model Registrasi**: Ekspresi dalam kernel beroperasi pada array kecil register 32-bit/128-bit (`NFT_REG32_00`..`NFT_REG32_15` dan `NFT_REG_VERDICT`) di dalam `nft_do_chain()`. Anda dapat memeriksa instruksi VM persis yang dihasilkan untuk aturan apa pun menggunakan `nft --debug=netlink add rule ...`.
3. **Atomic Netlink Batching**: `libmnl` menggabungkan semua operasi tabel, rantai, himpunan, dan aturan dalam satu transaksi `NFNL_MSG_BATCH_BEGIN` ... `NFNL_MSG_BATCH_END` Netlink.
4. **Komitmen Semua atau Tidak Sama Sekali**: Kernel memvalidasi setiap ekspresi, jenis set, dan lampiran kait sebelum menukar penunjuk pembuatan. Jika ada satu baris yang gagal validasi, seluruh kumpulan akan dibatalkan—tidak pernah meninggalkan firewall yang terisi setengah.

### 5.2 Bahaya Hidup Berdampingan `iptables-nft` vs. `iptables-legacy`

Pada Debian 10+, Ubuntu 20.04+, dan RHEL 8+, `/usr/sbin/iptables` adalah symlink (dikelola melalui `update-alternatives` di Debian/Ubuntu) ke `xtables-nft-multi` (`iptables-nft`), yang menyimpan aturan di dalam `nf_tables` (biasanya membuat `table ip filter`, `table ip nat`, dll.).
- **Bahaya**: Jika satu alat (misalnya skrip runtime container lama) memanggil `iptables-legacy` sementara administrator host menggunakan `nft` atau `iptables-nft`, **keduanya** `x_tables` dan `nf_tables` mendaftarkan callback di hook Netfilter yang sama. Paket yang diterima oleh `iptables-legacy` masih dapat dijatuhkan secara diam-diam oleh rantai dasar `nftables` dengan `policy drop` di hook yang sama, dan `nft list ruleset` tidak akan menampilkan aturan `iptables-legacy`!

---

## 6. Ketergantungan

| Komponen | Paket (Debian/Ubuntu) | Paket (RHEL 9) | Tujuan |
| :--- | :--- | :--- | :--- |
| **`nftables`** | `nftables` | `nftables` | `nft` CLI, `libnftables`, `nftables.service` |
| **`iptables`** | `iptables` | `iptables-nft` | `iptables-nft`, `iptables-translate`, `xtables-nft-multi` |
| **Modul Kernel** | `nf_tables`, `nft_ct`, `nft_nat`, `nft_reject_inet` | Sama | VM dalam kernel dan modul ekspresi (dimuat secara otomatis sesuai permintaan) |
| **Kemampuan** | `CAP_NET_ADMIN` | `CAP_NET_ADMIN` | Diperlukan untuk membaca/menulis tabel Netfilter melalui Netlink |

---

## 7. Antarmuka Baris Perintah

### 7.1 `nft` — Referensi Cepat 13 Dimensi

1. **Identitas biner**: `/usr/sbin/nft`, dari paket `nftables` (ditautkan ke `libnftables`).
2. **Tujuan & masalah terpecahkan**: CLI terpadu untuk memeriksa, memuat, menelusuri, dan memodifikasi tabel, rantai, kumpulan, peta, tabel alur, dan aturan `nf_tables` secara atomik.
3. **Tata bahasa sintaksis**: `nft [OPTIONS] <COMMAND> <OBJECT> [SPECIFICATION]` (`list`, `add`, `insert`, `replace`, `delete`, `flush`, `create`, `monitor`).
4. **Opsi & pengubah**: `-f <file>` (pemuatan file atom), `-c` (`--check` dry-run), `-a` (pegangan pertunjukan `--handle`), `-n` (`--numeric`), `-j` (`--json`), `-s` (`--stateless`).
5. **Input**: argumen CLI, `-f <file>`, atau `stdin` (`nft -f -`).
6. **Output**: `stdout` dalam sintaksis `nftables` atau JSON (`-j`); kesalahan pada `stderr` dengan penyorotan tanda sisipan (`^`).
7. **Efek samping**: Segera memutasi status kernel aktif `nf_tables`; tidak **tidak** bertahan di disk kecuali ditulis ke `/etc/nftables.conf`.
8. **Izin**: Membutuhkan `CAP_NET_ADMIN` (`root` atau `sudo`).
9. **Status keluar**: `0` sukses; Kesalahan sintaksis/semantik/Netlink `1`; `2` opsi CLI tidak valid.
10. **Verifikasi**: `sudo nft list ruleset -a`.
11. **Diagnosis kesalahan**: `Operation not supported` (modul kernel tidak ada atau hook/keluarga tidak valid); `No such file or directory` (meja/rantai/set tidak ada).
12. **Penemuan**: `man 8 nft`, `nft --help`, `nft describe <expr>`.
13. **Catatan distribusi/versi**: `inet` NAT memerlukan Linux 5.2+; Jalan keluar `netdev` memerlukan Linux 5.16+.

### 7.2 `nft` — Pedagogi Perintah 10 Bagian Lengkap

#### A. Masalah & Motivasi
Mengelola alat `iptables`, `ip6tables`, `arptables`, `ebtables`, dan `ipset` yang terpisah menciptakan keadaan non-atom yang terfragmentasi. `nft` menyatukan keenam keluarga Netfilter, set/peta asli, dan pemuatan file atom ke dalam satu biner yang didukung oleh `libnftables`.

#### B. Identitas Perintah
`/usr/sbin/nft` (paket `nftables`) menguraikan kebijakan yang dapat dibaca manusia menjadi bytecode VM `nf_tables` dan mengirimkannya melalui `NETLINK_NETFILTER`.

#### C. Tata Bahasa Sintaksis

```text
nft [ -c | -n | -a | -s | -j ] [ -f <filename> ]
nft <verb> <object> [family] <table> [<chain>] [<spec>]

Verbs:    add (append) | insert (prepend) | replace | delete | flush | list | create | monitor
Objects:  ruleset | table | chain | rule | set | map | element | flowtable
```


#### D. Penjelasan Token demi Token

**Contoh 1 — Menambahkan aturan jalur cepat stateful:**

```bash
sudo nft add rule inet filter input ct state established,related accept
```

- `sudo`: Memberikan `CAP_NET_ADMIN`.
- `nft`: Memanggil CLI `nftables`.
- `add`: Kata Kerja — **menambahkan** aturan di akhir rantai (gunakan `insert` untuk menambahkan di indeks 0).
- `rule`: Jenis objek sedang dibuat.
- `inet`: Tabel **keluarga** (dual-stack IPv4 + IPv6).
- `filter`: Nama target **tabel** (nama yang dipilih pengguna secara sewenang-wenang, tidak seperti `iptables`).
- `input`: Nama **rantai** target di dalam `inet filter`.
- `ct state`: Ekspresi — menanyakan `nf_conntrack` (`skb->_nfct`) untuk status pelacakan paket.
- `established,related`: Kumpulan status Bitmask (`ESTABLISHED | RELATED`). Perhatikan bahwa **tidak ada spasi** setelah koma.
- `accept`: Terminal **putusan** untuk rantai ini.

**Contoh 2 — Membuat rantai dasar dari shell (`{` dan `;` yang lolos dari shell):**

```bash
sudo nft add chain inet filter input '{ type filter hook input priority filter; policy drop; }'
```

- Tanda kutip tunggal `'...'` mencegah `bash` menafsirkan `;` sebagai pemisah perintah atau `{ ... }` sebagai ekspansi penahan. Tanpa tanda kutip, Anda harus keluar dari `\;` (`priority filter \; policy drop \;`).

**Contoh 3 — Menghapus aturan dengan aman menggunakan pegangan kernel:**

```bash
sudo nft -a list chain inet filter input
# ... ct state established,related accept # handle 4
sudo nft delete rule inet filter input handle 4
```

- `-a` menampilkan `# handle <N>` yang ditetapkan oleh kernel. Menghapus dengan `handle` menghindari kondisi balapan off-by-one ketika beberapa skrip mengedit sebuah rantai.

#### E. Analisis Keputusan Teknik: `nftables` vs. `iptables` vs. `firewalld`

| Kriteria | `nftables` asli (`nft`) | `iptables` (`iptables-nft`) | `firewalld` (`firewall-cmd`) |
| :--- | :--- | :--- | :--- |
| **Tumpukan Ganda (`IPv4+IPv6`)** | Tabel `inet` tunggal asli | Pisahkan `iptables` + `ip6tables` | Asli melalui backend `nftables` |
| **Kinerja dalam Skala Besar** | $O(1)$ set & `vmap` bawaan | $O(N)$ aturan linier (membutuhkan `ipset`) | Menggunakan set `nftables` di bawah kap |
| **Atomisitas** | Batch atomik penuh `nft -f` | Per-perintah atau `iptables-restore` | Reload D-Bus dinamis tanpa menjatuhkan conntrack |
| **Kasus Penggunaan Terbaik** | Router, gateway, server throughput tinggi, IaC | Skrip lama, alat pihak ketiga mengharapkan `iptables` | Host RHEL/Fedora dengan zona/layanan dinamis |

#### F. Semantik Input/Output
`nft list ruleset` mengeluarkan sintaks konfigurasi `nftables` yang valid pada `stdout`—artinya `sudo nft list ruleset > /etc/nftables.conf` menghasilkan file yang dapat dimuat secara langsung. Kesalahan dicetak ke `stderr` dengan penunjuk tanda sisipan baris/kolom yang tepat (`^^^`).

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
sudo nft -c -f /etc/nftables.conf          # Dry-run validate (exit 0 = valid)
sudo nft --debug=netlink add rule inet filter input tcp dport 22 accept
```

`--debug=netlink` mencetak instruksi VM tingkat register yang tepat (`[ payload load 2b @ transport header + 2 => reg 1 ]`, `[ cmp eq reg 1 0x00001600 ]`, `[ immediate reg 0 accept ]`).

#### H. Variasi & Contoh Kontra
- **Contoh tandingan 1 (Lupa tanda kutip di `bash`)**: `nft add rule inet filter input tcp dport { 80, 443 } accept` gagal di `bash` jika spasi hilang atau kurung kurawal tidak diberi tanda kutip dalam beberapa konteks; mengutip `'tcp dport { 80, 443 } accept'` selalu lebih aman.
- **Contoh tandingan 2 (`add` vs `insert`)**: Menambahkan `ct state established,related accept` dengan `add` *setelah* aturan `counter drop` berarti aturan tersebut tidak pernah tercapai! Gunakan `insert` (atau `position <handle>`) saat menempatkan aturan di atas `drop` yang mencakup semua.

#### I. Verifikasi & Pemecahan Masalah
Selalu verifikasi status kernel langsung dengan `sudo nft list ruleset -a`. Jika aturan muncul di `nft list ruleset` dengan `packets 0 bytes 0` saat lalu lintas mengalir, aturan sebelumnya atau rantai dasar dengan prioritas lebih tinggi akan mencegat paket terlebih dahulu—gunakan `meta nftrace set 1` + `sudo nft monitor trace` untuk menentukannya.

#### J. Penemuan & Transfer
Gunakan `man 8 nft` dan `nft describe <expression>` (mis., `nft describe tcp flags` atau `nft describe ct state`) untuk menemukan jenis bidang yang tepat dan kata kunci yang valid secara lokal tanpa akses internet.

---

### 7.3 `iptables` — Referensi Cepat 13 Dimensi

1. **Identitas biner**: `/usr/sbin/iptables` (symlink ke `xtables-nft-multi` atau `xtables-legacy-multi`), paket `iptables` / `iptables-nft`.
2. **Tujuan & masalah terpecahkan**: Mengelola pemfilteran IPv4 `x_tables` (atau diterjemahkan `nf_tables`), NAT, dan aturan mangling.
3. **Tata bahasa sintaksis**: `iptables [-t <table>] <COMMAND> <chain> [rule-num] <match-specs> -j <TARGET> [target-opts]` (`-A`, `-I`, `-D`, `-R`, `-L`, `-S`, `-F`, `-P`, `-N`, `-X`, `-Z`).
4. **Opsi & pengubah**: `-v` (penghitung/antarmuka), `-n` (numerik), `--line-numbers`, `-m <ext>` (`conntrack`, `multiport`, `limit`), `-w [sec]` (kunci xtables tunggu).
5. **Input**: Argumen CLI (`iptables-restore` membaca `stdin`/file).
6. **Output**: tabel `stdout` (`-L -v -n`) atau spesifikasi aturan (`-S`).
7. **Efek samping**: Segera mengubah aturan kernel aktif; non-persisten kecuali disimpan.
8. **Izin**: `CAP_NET_ADMIN` (`root`).
9. **Status keluar**: `0` sukses; Kernel `1`/kesalahan umum; Kesalahan sintaksis `2`; Pertentangan kunci `4`.
10. **Verifikasi**: `sudo iptables -S` atau `sudo iptables -L -v -n --line-numbers`.
11. **Diagnosis kesalahan**: `Another app is currently holding the xtables lock` → lulus `-w 5`; `iptables v1.8.x (nf_tables)` mengonfirmasi backend `iptables-nft`.
12. **Penemuan**: `man 8 iptables`, `man 8 iptables-extensions`, `iptables -m conntrack --help`.
13. **Catatan Distribusi/versi**: Debian/Ubuntu dapat dialihkan melalui `update-alternatives --config iptables`; RHEL 9 menghapus dukungan kernel `iptables-legacy` sepenuhnya.

### 7.4 `iptables` — Pedagogi Perintah 10 Bagian Lengkap

#### A. Masalah & Motivasi
Meskipun `nftables` merupakan standar di Linux modern, skrip lama yang tak terhitung jumlahnya, plugin Kubernetes CNI, daemon Docker, dan peralatan pihak ketiga masih menggunakan `iptables`. Insinyur harus dapat membaca, men-debug, dan menerjemahkan aturan `iptables` dengan bersih.

#### B. Identitas Perintah
`/usr/sbin/iptables` adalah symlink biner multi-panggilan. Periksa `iptables -V` untuk melihat apakah itu `(nf_tables)` (diterjemahkan menjadi `nf_tables`) atau `(legacy)` (`setsockopt` menjadi `ip_tables`).

#### C. Tata Bahasa Sintaksis

```text
iptables [-t raw|mangle|nat|filter] <-A|-I|-D> <CHAIN> [matches...] -j <TARGET>
```


#### D. Penjelasan Token demi Token

```bash
sudo iptables -t filter -A INPUT -p tcp --dport 22 -m conntrack --ctstate NEW -j ACCEPT
```

- `-t filter`: Memilih tabel `filter` (default jika `-t` dihilangkan).
- `-A INPUT`: **Menambahkan** aturan ke rantai `INPUT` (`NF_INET_LOCAL_IN`).
- `-p tcp`: Cocok dengan protokol IPv4 `6` (TCP) dan secara implisit memuat ekstensi pencocokan `tcp`.
- `--dport 22`: Cocok dengan port tujuan TCP `22` (disediakan oleh ekstensi `tcp`).
- `-m conntrack`: Secara eksplisit memuat modul pencocokan `xt_conntrack`.
- `--ctstate NEW`: Mencocokkan paket yang memulai koneksi baru.
- `-j ACCEPT`: **Melompat** ke target `ACCEPT` bawaan.

#### E. Analisis Keputusan Rekayasa
Selalu pilih `nft` asli untuk penerapan baru. Jika terpaksa menggunakan `iptables` (misalnya, untuk kompatibilitas perkakas lama), pastikan **semua** perkakas di host menggunakan `iptables-nft` (`(nf_tables)`) daripada mencampur `iptables-legacy` dengan `nft`.

#### F. Semantik Input/Output
`iptables -L -v -n --line-numbers` mengeluarkan kolom yang dapat dibaca manusia (`pkts`, `bytes`, `target`, `prot`, `opt`, `in`, `out`, `source`, `destination`), sedangkan `iptables -S` mengeluarkan spesifikasi aturan CLI-replayable yang tepat.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
sudo iptables -V                          # Confirm (nf_tables) vs (legacy)
sudo iptables -S INPUT                    # Inspect exact rules
sudo iptables-translate -A INPUT -p tcp --dport 22 -m conntrack --ctstate NEW -j ACCEPT
# Output: nft 'add rule ip filter INPUT tcp dport 22 ct state new counter accept'
```


#### H. Variasi & Contoh Kontra
- **Contoh tandingan (`-L` tanpa `-n`)**: Menjalankan `iptables -L` tanpa `-n` memicu pencarian DNS balik yang lambat untuk setiap IP dan pencarian `/etc/services` untuk setiap port, sering kali terhenti selama beberapa detik pada DNS yang rusak.
- **Contoh tandingan (`-w` Hilang)**: Skrip bersamaan yang memanggil `iptables-legacy` tanpa `-w 5` gagal dengan kode keluar `4` (`xtables lock`).

#### I. Verifikasi & Pemecahan Masalah
Gunakan `iptables -L -v -n` untuk melihat kenaikan penghitung `pkts`/`bytes`, dan bandingkan `iptables -S` dengan `nft list ruleset` untuk memverifikasi apakah aturan `iptables-nft` terlihat di dalam `nf_tables`.

#### J. Penemuan & Transfer
Gunakan `man 8 iptables-extensions` untuk flag modul dan `iptables-translate` / `iptables-restore-translate` untuk bermigrasi langsung ke `nftables`.

---

## 8. Bahasa Konfigurasi: `/etc/nftables.conf`

`/etc/nftables.conf` bukan file INI datar—ini adalah **bahasa kebijakan deklaratif yang diketik secara statis** yang dikompilasi oleh `libnftables` ke dalam bytecode VM kernel dan dieksekusi secara atom melalui `nfnetlink`.

### 8.1 Tingkat Karakter & Anatomi Leksikal

Setiap karakter tanda baca di `/etc/nftables.conf` memiliki makna sintaksis yang tepat:

| Token / Karakter | Peran Leksikal | Contoh & Penjelasan |
| :--- | :--- | :--- |
| **`#`** | Komentar satu baris | `# Allow SSH` — diabaikan sampai akhir baris. `#!/usr/sbin/nft -f` di baris 1 adalah shebang yang membuat `/etc/nftables.conf` dapat dieksekusi secara langsung. |
| **`{` dan `}`** | Pembatas blok **dan** pembatas set/peta anonim | Di `table inet filter { ... }` dan `chain input { ... }`, kurung buka/tutup blok leksikal. Di dalam aturan (`tcp dport { 80, 443 }`), kurung kurawal membuat **kumpulan anonim** yang dikompilasi ke dalam pencarian hash/rbtree dalam kernel. |
| **`;`** | Terminator pernyataan | Opsional di akhir baris, **wajib** ketika beberapa pernyataan berbagi satu baris—terutama di header rantai dasar: `type filter hook input priority filter; policy drop;` |
| **`,`** | Pemisah daftar / bendera / bitmask | Memisahkan elemen di dalam set (`{ 22, 80, 443 }`), flag set (`flags interval, timeout`), dan bitmask status (`established,related`). |
| **`.`** | Operator penggabungan | Menggabungkan beberapa bidang header ke dalam kunci pencarian komposit: `ip saddr . tcp dport { 10.10.0.5 . 22 }` mencari tupel `(IP, Port)` dalam satu tabel hash. |
| **`@`** | Dereferensi objek bernama | Referensi cakupan tabel bernama `set`, `map`, atau `flowtable`: `tcp dport @allowed_tcp` atau `flow add @f`. |
| **`$`** | Dereferensi variabel waktu kompilasi | Memperluas makro `define` pada waktu parse: `ip saddr $ADMIN_NET`. |
| **`:`** | Pemisah kunci-ke-nilai / putusan | Memetakan kunci putusan dalam `vmap` (`22 : jump ssh_rules`) atau nilai dalam `map` (`10.0.0.1 : 203.0.113.10`). |
| **`define`** | Makro konstanta waktu kompilasi | `define LAN_IF = "eth1"` atau `define ADMIN_NET = { 10.10.0.0/24, 192.168.50.10 }`. Diganti secara tekstual dengan `libnftables` sebelum pembuatan bytecode. |
| **`type ... hook ... priority ...; policy ...;`** | Tanda tangan header rantai dasar | Mengikat rantai ke kait Netfilter (`input`, `forward`, `output`, `prerouting`, `postrouting`), menetapkan urutan eksekusi numeriknya, dan menentukan keputusan default jika tidak ada aturan yang menghentikan paket (`accept` atau `drop`). |

### 8.2 Konfigurasi Referensi Beranotasi

```nft
#!/usr/sbin/nft -f
flush ruleset

define WAN_IF = "eth0"
define ADMIN_NET = { 10.10.0.0/24, 192.168.50.10 }

table inet filter {
    set allowed_tcp {
        type inet_service
        elements = { 22, 80, 443 }
    }

    chain ssh_rules {
        ip saddr $ADMIN_NET accept
        drop
    }

    chain input {
        type filter hook input priority filter; policy drop;

        iif "lo" accept
        ct state invalid drop
        ct state established,related accept

        # Mandatory IPv6 Neighbor Discovery & PMTUD (RFC 4890)
        ip6 nexthdr icmpv6 icmpv6 type { nd-router-solicit, nd-router-advert, nd-neighbor-solicit, nd-neighbor-advert } ip6 hoplimit 255 accept
        ip6 nexthdr icmpv6 icmpv6 type { destination-unreachable, packet-too-big, time-exceeded, parameter-problem } accept

        # Verdict map: $O(1)$ dispatch by destination port
        tcp dport vmap { 22 : jump ssh_rules, 80 : accept, 443 : accept }

        counter drop
    }
}
```


### 8.3 Jaminan Tingkat Semantik

1. **Transaksi Netlink Atom (`NFNL_MSG_BATCH_BEGIN/END`)**: `nft -f` mengirimkan seluruh file—termasuk `flush ruleset` dan setiap tabel/rantai/set/aturan—di dalam satu transaksi kernel Netlink. Ada **nol** momen peralihan ketika firewall kosong atau setengah dikonfigurasi. Jika baris 42 salah ketik, kernel akan membatalkan batch dan menjaga aturan aktif sebelumnya tidak tersentuh.
2. **Mengapa `flush ruleset` di Puncak Penting**: Berbeda dengan `iptables-restore` (yang menggantikan tabel secara default), `nft -f` bersifat **inkremental** jika `flush ruleset` dihilangkan! Memuat ulang file tanpa `flush ruleset` akan menambahkan aturan duplikat ke rantai yang ada atau gagal dengan `Error: Could not process rule: File exists` pada elemen yang ditetapkan/definisi yang bertentangan. Menempatkan `flush ruleset` di baris 2 menjadikan `nft -f /etc/nftables.conf` **100% idempoten** dan atomik.
3. **Pemesanan Prioritas vs. `nf_conntrack` (`-200`)**:
   - `raw` (`-300`) berjalan *sebelum* `nf_conntrack` (`-200`), itulah sebabnya `notrack` harus berada di `-300`.
   - `dstnat` (`-100`) dan `filter` (`0`) dijalankan *setelah* `nf_conntrack` (`-200`), itulah sebabnya `ct state` sudah terisi ketika `chain input` mengevaluasi `ct state established,related accept`.
   - `nf_conntrack_confirm()` berjalan di `INT_MAX`, jadi paket apa pun yang dijatuhkan oleh `policy drop;` tidak pernah masuk ke tabel conntrack.
4. **Mengapa NDP ICMPv6 Tidak Harus Dihapus di Tabel `inet`**: Karena `table inet filter` mengatur **keduanya** IPv4 dan IPv6, menyetel `policy drop;` di `input` akan menghapus IPv6 Neighbor Discovery (`nd-neighbor-solicit`, `nd-neighbor-advert`, `nd-router-advert`) kecuali diizinkan secara eksplisit. Tidak seperti IPv4 ARP (yang beroperasi pada L2 dan melewati `inet`), IPv6 mengandalkan ICMPv6 untuk resolusi L2 MAC—menjatuhkannya secara diam-diam akan menutup semua konektivitas IPv6.

### 8.4 Tipe Data, Cakupan, dan Validasi
- **Tipe Data**: `ipv4_addr`, `ipv6_addr`, `ether_addr`, `inet_proto`, `inet_service` (port TCP/UDP), `ifname`, `mark`, `verdict`.
- **Cakupan**: Variabel `define` memiliki cakupan file/termasuk (`include "/etc/nftables.d/*.nft"` menggunakan globbing leksikografis); Objek `set` dan `map` memiliki cakupan tabel (`@set_name`).
- **Validasi**: `sudo nft -c -f /etc/nftables.conf` menjalankan lexer penuh, pemeriksa tipe, dan kernel Netlink dry-run dengan **nol** efek samping langsung.

---

## 9. Instalasi dan Implementasi

### Debian 13/12 & Ubuntu 22.04/24.04

```bash
sudo apt update && sudo apt install -y nftables
sudo systemctl enable --now nftables
# Verify iptables backend is nft (not legacy):
update-alternatives --display iptables
```


### RHEL 9 / Rocky Linux 9

```bash
sudo dnf install -y nftables
# Note: RHEL 9 enables firewalld by default (which wraps nftables).
# Never run firewalld.service and nftables.service simultaneously!
sudo systemctl disable --now firewalld
sudo systemctl enable --now nftables
# RHEL 9 reads /etc/sysconfig/nftables.conf (which includes /etc/nftables/*.nft)
```


### Memigrasikan `iptables` ke `nftables`

```bash
sudo iptables-save > /tmp/rules.v4
iptables-restore-translate -f /tmp/rules.v4 > /tmp/ruleset.nft
sudo nft -c -f /tmp/ruleset.nft
```

*(Selalu faktorkan ulang output yang diterjemahkan untuk menggabungkan `ip` dan `ip6` ke dalam satu tabel `inet` dan ganti aturan linier dengan set/`vmap`.)*

---

## 10. Verifikasi

1. **Sintaks uji coba dan kompatibilitas kernel**:
   ``` pesta
   sudo nft -c -f /etc/nftables.conf
   ```
   *Diharapkan*: Kode keluar `0`, tidak ada keluaran.
2. **Periksa kumpulan aturan langsung, pegangan, dan penghitung paket**:
   ``` pesta
   sudo nft daftar aturan -a
   ```
3. **Konfirmasi tidak ada konflik `iptables-legacy`**:
   ``` pesta
   lsmod | grep -E 'ip_tables|ip6_tables' || echo "Bersih: tidak ada x_tables lawas yang dimuat"
   ```
4. **Pelacakan paket langsung**:
   ``` pesta
   sudo nft tambahkan aturan filter inet masukan tcp dport 8080 meta nftrace set 1
   jejak monitor sudo nft
   ```

---

## 11. Pemecahan masalah

### Metode Diagnostik 10 Langkah Terstruktur (Peraturan & Backend)
1. Validasi `/etc/nftables.conf` dengan `nft -c -f`.
2. Periksa semua tabel aktif dan rantai dasar (`sudo nft list chains`)—cari tabel *lainnya* (misalnya, Docker, Libvirt, `firewalld`) yang terpasang pada hook yang sama.
3. Periksa `iptables -V` dan `lsmod | grep ip_tables` untuk memastikan `iptables-legacy` berjalan secara paralel.
4. Verifikasi prioritas rantai (`raw -300` < `dstnat -100` < `filter 0` < `srcnat 100`).
5. Periksa urutan aturan dan penghitung (`sudo nft list ruleset`).
6. Periksa `iif "lo" accept` yang hilang atau NDP ICMPv6 yang diblokir di tabel `inet`.
7. Aktifkan `meta nftrace set 1` pada aturan pencocokan dan tonton `sudo nft monitor trace`.
8. Periksa `dmesg` / `journalctl -u nftables` untuk kesalahan antarmuka-tidak-ditemukan `iif` saat boot.
9. Verifikasi saling pengecualian `nftables.service` vs `firewalld.service`.
10. Uji dengan `tcpdump -ni <iface>` untuk memastikan paket sampai di NIC.

### Mode Kegagalan Umum
- **Gejala: Aturan ditambahkan dengan `accept`, namun lalu lintas masih turun**: Rantai dasar lain di hook yang sama (misalnya, tabel kedua dengan `policy drop`) menghapus paket. Ingat: `accept` dalam satu rantai dasar **tidak** melewatkan rantai dasar lainnya pada pengait yang sama.
- **Gejala: `nft -f` gagal dengan `Could not process rule: File exists`**: `flush ruleset` tidak ada di bagian atas file, atau mencoba mendefinisikan ulang `type`/`hook`/`priority` rantai tanpa pembilasan.
- **Gejala: Aturan `iptables` tidak muncul di `nft list ruleset`**: `iptables` disinkronkan ke `iptables-legacy`, bukan `iptables-nft`.

---

## 12. Keamanan

- **Kebijakan Penghapusan Default**: Selalu atur `policy drop;` pada rantai dasar `input` dan `forward` sehingga rantai kosong gagal ditutup.
- **Hanya Pembaruan Atom**: Jangan pernah menjalankan `nft flush ruleset` sebagai perintah mandiri diikuti dengan perintah `nft add` terpisah melalui SSH—jika skrip dibatalkan atau SSH turun di tengah proses, host akan terbuka lebar atau terkunci. Selalu gunakan `nft -f` dengan `flush ruleset` di dalam file atom.
- **Pencampuran Audit Lama**: Pastikan `ip_tables` (`iptables-legacy`) tidak dimuat bersama `nf_tables` sehingga semua kebijakan terlihat dalam satu audit `nft list ruleset`.

---

## 13. Rekayasa Lanjutan

- **`flowtable` Pembongkaran Perangkat Keras/Perangkat Lunak**: Untuk router dengan throughput tinggi, `nftables` mendukung pembongkaran jalur cepat `flowtable`, melewati `NF_INET_FORWARD` dan traversal Netfilter penuh untuk aliran `ESTABLISHED`:
  ```nft
  tabel alir f {
      prioritas masuknya kait 0; perangkat = { eth0, eth1 };
  }
  rantai ke depan {
      tipe filter kait filter prioritas maju; penurunan kebijakan;
      protokol ip { tcp, udp } aliran tambahkan @f
      ct negara didirikan, terkait menerima
  }
  ```
- **JSON API (`libnftables` / `nft -j`)**: Mesin otomatisasi dapat mengurai dan mengeluarkan AST JSON deterministik melalui `sudo nft -j list ruleset`.

---

## 14. Laboratorium: Kumpulan `nftables`, `vmap`, dan Konflik Prioritas Multi-Rantai

1. **Tujuan pembelajaran**: Membangun kumpulan aturan `inet` `nftables` menggunakan kumpulan bernama dan `vmap`, menerjemahkan aturan `iptables`, dan mendiagnosis konflik prioritas multi-rantai.
2. **Pengetahuan yang diperlukan**: E1, `ip netns`, `nft` CLI.
3. **Lingkungan yang diperlukan**: Host Linux dengan `nftables`, `iptables`, `iptables-translate`, `python3`, `curl`.
4. **Topologi**: Host (`10.20.0.1/24` di `veth_h`) ↔ `ns_fw` (`10.20.0.2/24` di `veth_n`).
5. **Pengalamatan**: Host `10.20.0.1/24`, `ns_fw` `10.20.0.2/24`.
6. **Kondisi awal**: Kosongkan aturan di dalam `ns_fw`.
7. **Tugas**:
   ``` pesta
   ip netns tambahkan ns_fw && ip netns exec ns_fw ip link atur lo up
   tautan ip tambahkan veth_h ketik nama rekan veth veth_n
   tautan ip disetel ke veth_n netns ns_fw
   ip addr tambahkan 10.20.0.1/24 dev veth_h && ip link atur veth_h up
   ip netns exec ns_fw ip addr tambahkan 10.20.0.2/24 dev veth_n && ip netns exec ns_fw ip link atur veth_n up

   ip netns exec ns_fw nft -f - << 'EOF'
   aturan siram
   filter inet tabel {
       atur web_ports {
           ketik inet_service
           elemen = { 80, 443, 8080 }
       }
       rantai web_accept {
           counter menerima
       }
       masukan rantai {
           ketik filter prioritas masukan kait filter; penurunan kebijakan;
           iif "lo" terima
           ct negara didirikan, terkait menerima
           tcp dport vmap { 80 : lompat web_accept, 443 : lompat web_accept, 8080 : lompat web_accept }
           penurunan balik
       }
   }
   EOF

ip netns exec ns_fw python3 -m http.server 8080 &
   curl -s http://10.20.0.2:8080 >/dev/null && echo "HTTP OK"
   iptables-translate -A INPUT -p tcp -m multiport --dports 80.443 -m conntrack --ctstate BARU -j TERIMA
   ```
8. **Perilaku yang diharapkan**: `curl` berhasil; `iptables-translate` mengeluarkan sintaks `nft` yang valid menggunakan `{ 80, 443 }`.
9. **Verifikasi**: `ip netns exec ns_fw nft list ruleset` menunjukkan penghitung `web_accept` > 0.
10. **Skenario Kegagalan (Injeksi Kesalahan)**:
    - **Kesalahan A (Konflik Rantai Dasar Konjungtif)**: Tambahkan tabel kedua di `ns_fw`:
      `ip netns exec ns_fw nft 'add table inet extra; add chain inet extra input { type filter hook input priority 10; policy drop; }'`
      Jalankan kembali `curl`—amati **hang/drop** meskipun `inet filter input` (`priority 0`) masih menerimanya!
    - **Kesalahan B (`flush ruleset` Hilang)**: Mencoba memuat ulang kumpulan aturan tanpa `flush ruleset` setelah mengubah kebijakan rantai, mengamati perilaku `File exists` / non-idempoten.
11. **Panduan mengatasi masalah**: Periksa semua rantai dasar dengan `ip netns exec ns_fw nft list chains` dan lacak dengan `meta nftrace set 1`.
12. **Pembersihan**: `pkill -f "http.server 8080"; ip netns del ns_fw`.
13. **Eksperimen lebih lanjut**: Tambahkan `flags timeout` ke kumpulan dinamis dan pelarangan otomatis IP yang melebihi batas laju (`add @blocklist { ip saddr timeout 60s }`).

---

## 15. Penilaian

- **Level 1 (Recall)**: Buat daftar enam keluarga `nftables` dan nyatakan keluarga mana yang menangani IPv4 dan IPv6.
- **Level 2 (Pemahaman)**: Jelaskan mengapa `accept` dalam rantai prioritas `-10` `input` tidak mencegah rantai prioritas `0` `input` menjatuhkan paket.
- **Level 3 (Aplikasi)**: Terjemahkan `iptables -A FORWARD -i eth0 -o eth1 -p tcp --dport 443 -m conntrack --ctstate NEW -j ACCEPT` ke dalam sintaksis `nftables`.
- **Level 4 (Analisis)**: Bandingkan kompleksitas waktu algoritmik dan model memori kernel dari 500 aturan `iptables` berurutan versus satu set bernama `nftables` + `vmap`.
- **Level 5 (Sintesis)**: Rancang rencana migrasi atom `nftables` untuk server produksi RHEL 9 yang saat ini menjalankan aturan `iptables-nft` tanpa memutuskan koneksi SSH atau database yang aktif.

---

## 16. Referensi

1. Proyek Netfilter — *nftables Wiki*: https://wiki.nftables.org/
2. Panduan Pemrogram Linux `nft(8)` (`man 8 nft`)
3. Panduan Pemrogram Linux `iptables(8)` dan `iptables-translate(8)`
4. Sumber Kernel Linux: `net/netfilter/nf_tables_api.c` & `Documentation/networking/nf_tables.rst`
5. Dokumentasi Red Hat Enterprise Linux 9 — *Mengonfigurasi dan Mengelola Jaringan: Menggunakan nftables*
