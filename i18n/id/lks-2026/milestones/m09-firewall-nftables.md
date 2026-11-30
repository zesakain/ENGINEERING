---
i18n:
  source: lks-2026/milestones/m09-firewall-nftables.md
  source_hash: e8eb89c38f52
  status: translated
---

# Milestone 09: Perimeter Firewall & NAT dengan `nftables` (`fw`)

**Lagu:** Jalur Pembelajaran Teknik Linier LKS 2026  
**OS Utama:** Debian 12 (Bookworm)  
**Host Sasaran:** `fw.nusantara.id` (`INT 10.0.1.254`, `DMZ 10.0.2.254`, `WAN 200.200.200.254`, `MGMT 172.20.0.12`)  
**Prasyarat:** Pencapaian 01–08 (penerusan IP, pengalamatan zona, DNS `10.0.1.10`, HAProxy `10.0.2.10`)

---

## A. Tujuan Pembelajaran

Pada akhir pencapaian ini, Anda akan dapat:

1. Rancang dan terapkan firewall perimeter multi-zona stateful di `fw.nusantara.id` menggunakan **nftables** (keluarga `inet` dan `ip`).
2. Menerapkan postur keamanan **default-deny (`policy drop`)** pada rantai `forward` sambil mempertahankan lalu lintas kembali yang berstatus (`ct state established,related`).
3. Konfigurasikan **masquerade** (Sumber NAT) keluar untuk `INT` (`10.0.1.0/24`) dan `DMZ` (`10.0.2.0/24`) menuju `WAN` (`200.200.200.254`).
4. Terapkan **penerusan port DNA** dari `WAN` untuk HTTP/HTTPS (`TCP 80, 443` → `10.0.2.10`) dan DNS (`TCP/UDP 53` → `10.0.1.10`), termasuk aturan izin `forward` yang sesuai.
5. Mengizinkan **VPN** (`10.0.10.0/24` via `tun0`) mengakses ke `INT` dan `DMZ`, dan menjamin pelestarian **MGMT TCP `9000`** di semua server sehingga manajemen/agen di luar pita tidak pernah terputus.

---

## B.Prasyarat

| Persyaratan | Perintah Verifikasi | Keadaan yang Diharapkan |
| :--- | :--- | :--- |
| Penerusan IPv4 diaktifkan | `sysctl net.ipv4.ip_forward` | `net.ipv4.ip_forward = 1` |
| Empat NIC ditujukan | `ip -4 -br addr show` | `WAN 200.200.200.254`, `INT 10.0.1.254`, `DMZ 10.0.2.254`, `MGMT 172.20.0.12` |
| Tidak ada aturan `iptables` yang bertentangan | `sudo iptables -L -n` | Kosong atau `iptables-nft` tidak terpakai |
| `nftables` terpasang | `nft --version` | `nftables v1.0.6` (Debian 12) |
| Layanan hulu berjalan | `curl -skI https://10.0.2.10/; dig @10.0.1.10 nusantara.id` | HAProxy (`10.0.2.10`) dan DNS (`10.0.1.10`) dapat dijangkau dari `fw` |

---

## C. Topologi & Lingkup Pengalamatan

`fw.nusantara.id` adalah router L3 pusat dan batas keamanan yang menghubungkan empat antarmuka jembatan Proxmox (`vmbr1`–`vmbr4`) ditambah antarmuka VPN `tun0` (dikonfigurasi di Milestone 10).

| Zona | Jembatan Proxmox | Variabel Antarmuka (Contoh) | Subnet | `fw` IPv4 | Host Utama |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **MGMT** | `vmbr1` | `IF_MGMT` (mis., `eth3` / `ens6`) | `172.20.0.0/24` | `172.20.0.12` | Orkestrasi lab / TCP `9000` di semua server |
| **WAN** | `vmbr2` | `IF_WAN` (misalnya, `eth0` / `ens3`) | `200.200.200.0/24` | `200.200.200.254` | Klien eksternal / WAN |
| **INT** | `vmbr3` | `IF_INT` (mis., `eth1` / `ens4`) | `10.0.1.0/24` | `10.0.1.254` | `dns` (`10.0.1.10`), host internal |
| **DMZ** | `vmbr4` | `IF_DMZ` (mis., `eth2` / `ens5`) | `10.0.2.0/24` | `10.0.2.254` | `web-lb` (`10.0.2.10`), `web-01` (`10.0.2.11`), `web-02` (`10.0.2.12`) |
| **VPN** | — | `IF_VPN` (`tun0`) | `10.0.10.0/24` | `10.0.10.1` | Klien pejuang jalanan OpenVPN (`boaz`) |

---

## D. Penalaran Arsitektur & Desain

### Model Mental Progresif
1. **Level 1 — Analogi Intuitif (Penjaga Keamanan + Stempel Alamat Ruang Surat)**: Bayangkan `fw` sebagai gedung dengan meja depan (`prerouting` DNAT) yang mengalamatkan ulang surat masuk dari `200.200.200.254:443` ke `10.0.2.10:443`, penjaga keamanan (`forward`) yang memeriksa apakah tujuannya diperbolehkan, dan ruang surat keluar (`postrouting` masquerade) yang membubuhkan stempel alamat pengirim umum gedung (`200.200.200.254`) pada surat keluar.
2. **Level 2 — Netfilter Hook Pipeline**: Paket tidak pernah melewati hook. Lalu lintas transit melintasi `prerouting` (prioritas `-100`) → **Keputusan Perutean Kernel** → `forward` (prioritas `0`) → `postrouting` (prioritas `100`). Karena perutean terjadi *setelah* `prerouting`, `forward` selalu melihat IP tujuan **pasca-DNAT** (`10.0.2.10`, bukan `200.200.200.254`).
3. **Level 3 — `nf_tables` Bytecode VM + `nf_conntrack`**: Aturan dalam `/etc/nftables.conf` dikompilasi menjadi bytecode kernel yang dievaluasi per paket. `nf_conntrack` melacak 5 tupel dalam tabel hash sehingga `nat` hanya berjalan pada paket aliran **pertama (`NEW`)**, dan jalur cepat `ct state established,related accept` semua paket yang kembali.

### Pengorbanan Rekayasa
| Sumbu Keputusan | Opsi A | Opsi B | Pilihan Teknik LKS 2026 |
| :--- | :--- | :--- | :--- |
| **Pemfilteran Stateful vs. Stateless** | **Stateful (`ct state established,related`)**: Melacak koneksi di `nf_conntrack`; secara otomatis mengizinkan lalu lintas kembali yang valid tanpa memperlihatkan port sementara (`1024–65535`). | **Stateless (`notrack`)**: Nol memori `conntrack`/overhead CPU pada PPS ekstrem, namun memerlukan aturan dua arah manual dan tidak dapat menjalankan NAT. | **Stateful (`inet filter` + `nf_conntrack`)** — diperlukan untuk NAT dan kebijakan `forward` penolakan default yang bersih. |
| **SNAT vs.`masquerade`** | **`snat to 200.200.200.254`**: Penulisan ulang IP sumber statis; sedikit lebih cepat dan mempertahankan entri `conntrack` di seluruh penutup tautan. | **`masquerade`**: Membaca IP utama antarmuka jalan keluar secara dinamis; portabel di seluruh topologi DHCP/lab dan pembersihan otomatis aliran lama saat perubahan IP. | **`masquerade`** di `oifname $IF_WAN` untuk portabilitas di seluruh VM `fw` siswa. |
| **`nftables` vs. `iptables` Lama** | **`nftables` (keluarga `inet`)**: Tabel `IPv4+IPv6` tumpukan ganda, set inline `{ 80, 443 }`, pertukaran atom `flush ruleset`. | **`iptables` / `ip6tables`**: Alat terpisah untuk v4/v6, rantai aturan linier, pemuatan ulang non-atomik. | **`nftables`** — backend asli Debian 12. |

### Ikhtisar Penjelajahan Kait Netfilter
Memahami urutan pengaktifan Linux Netfilter sangat penting karena **DNAT terjadi di `prerouting` (sebelum perutean)**, sedangkan **pemfilteran terjadi di `forward` (setelah perutean)**, dan **SNAT/Masquerade terjadi di `postrouting` (setelah perutean)**.

```mermaid
flowchart LR
    RX["Packet Ingress"] --> PRE["ip nat prerouting<br/>(priority dstnat / -100)<br/>DNAT rewrites dst IP"]
    PRE --> ROUTE{"Routing Decision<br/>(dst IP == local?)"}
    ROUTE -->|"Yes (for fw)"| IN["inet filter input<br/>(priority filter / 0)"]
    IN --> LOCAL["Local Process<br/>(OpenVPN, SSH, MGMT:9000)"]
    LOCAL --> OUT["inet filter output<br/>(priority filter / 0)"]
    OUT --> POST
    ROUTE -->|"No (transit)"| FWD["inet filter forward<br/>(policy drop; sees DNAT'd dst IP)"]
    FWD --> POST["ip nat postrouting<br/>(priority srcnat / 100)<br/>Masquerade rewrites src IP"]
    POST --> TX["Packet Egress"]
```


### Diagram Alur Paket Kebijakan demi Kebijakan

#### Kebijakan 1: Jalur Penolakan Default-Teruskan & Pengembalian Stateful
Setiap paket transit yang tidak secara eksplisit cocok dengan aturan `accept` akan dihapus oleh `policy drop`. Paket pengembalian untuk aliran yang diizinkan diterima lebih awal melalui `ct state established,related`.

```mermaid
flowchart TD
    P["Transit Packet enters inet filter forward"] --> CT{"ct state?"}
    CT -->|"established, related"| ACC1["ACCEPT (Stateful Return)"]
    CT -->|"invalid"| DRP1["DROP"]
    CT -->|"new / untracked"| RULES{"Matches Explicit Policy?"}
    RULES -->|"Yes"| ACC2["ACCEPT (Creates conntrack entry)"]
    RULES -->|"No"| DRP2["DROP (Default Policy)"]
```


#### Kebijakan 2: INT & DMZ Keluar ke WAN + Masquerade
Host internal (`10.0.1.0/24`) dan DMZ (`10.0.2.0/24`) memulai koneksi keluar ke `WAN`. `forward` mengizinkan transit, dan `postrouting` menyamarkan IP sumber RFC 1918 pribadi menjadi `200.200.200.254`.

```mermaid
flowchart LR
    SRC["INT (10.0.1.x) or DMZ (10.0.2.x)"] -->|"iifname {IF_INT, IF_DMZ}"| FWD["forward: oifname IF_WAN -> ACCEPT"]
    FWD --> POST["postrouting: oifname IF_WAN -> masquerade<br/>src rewritten to 200.200.200.254"]
    POST --> WAN["WAN Target (200.200.200.y)"]
```


#### Kebijakan 3: WAN Ingress DNAT (`80/443 -> 10.0.2.10`, `53 -> 10.0.1.10`)
Karena DNAT terjadi di `prerouting`, rantai `forward` melihat IP tujuan yang **diterjemahkan** (`10.0.2.10` atau `10.0.1.10`) dan bukan `200.200.200.254`.

```mermaid
flowchart LR
    EXT["WAN Client"] -->|"dst 200.200.200.254:80,443"| PRE1["prerouting: dnat to 10.0.2.10"]
    EXT -->|"dst 200.200.200.254:53 (tcp/udp)"| PRE2["prerouting: dnat to 10.0.1.10"]
    PRE1 --> FWD1["forward: iifname IF_WAN oifname IF_DMZ<br/>ip daddr 10.0.2.10 tcp dport {80,443} -> ACCEPT"]
    PRE2 --> FWD2["forward: iifname IF_WAN oifname IF_INT<br/>ip daddr 10.0.1.10 th dport 53 -> ACCEPT"]
    FWD1 --> LB["web-lb (10.0.2.10)"]
    FWD2 --> DNS["dns (10.0.1.10)"]
```


#### Kebijakan 4: VPN (`10.0.10.0/24` / `tun0`) ke INT & DMZ
Klien OpenVPN berhenti di `fw` (`tun0`), memasukkan perutean, dan melintasi `forward` ke `INT` dan `DMZ` tanpa NAT (perutean mempertahankan visibilitas sumber `10.0.10.x`).

```mermaid
flowchart LR
    VPN["VPN Client (10.0.10.x on tun0)"] -->|"iifname tun0 ip saddr 10.0.10.0/24"| FWD["forward: oifname {IF_INT, IF_DMZ} -> ACCEPT"]
    FWD --> INT["INT (10.0.1.0/24)"]
    FWD --> DMZ["DMZ (10.0.2.0/24)"]
```


#### Kebijakan 5: Pelestarian MGMT (`172.20.0.0/24`) TCP `9000` di Semua Server
Agen orkestrasi, penilaian, atau pemantauan lab berkomunikasi melalui port TCP `9000` di jaringan `MGMT` (`172.20.0.0/24`). `fw` harus mengizinkan TCP `9000` pada `input`, `output`, dan `forward` untuk `IF_MGMT` sehingga lalu lintas manajemen tidak pernah terputus.

```mermaid
flowchart LR
    MGMT["MGMT Network (172.20.0.0/24)"] -->|"tcp dport 9000 on IF_MGMT"| IN["input / output: ACCEPT"]
    MGMT -->|"iifname IF_MGMT / oifname IF_MGMT<br/>tcp dport 9000"| FWD["forward: ACCEPT"]
    FWD --> SRV["All Nusantara Servers"]
```


---

## E. Protokol & Mekanika Kernel

1. **Subsistem Kernel `nf_tables`:** Tidak seperti `iptables` lama (yang menggantikan seluruh blob kumpulan aturan pada setiap perubahan), `nftables` mengkompilasi aturan menjadi VM bytecode ringan di dalam kernel Linux (`nf_tables.ko`) dan mendukung penggantian tabel/rantai atom melalui netlink (`nft -f`).
2. **Pelacakan Koneksi (`nf_conntrack`):** Inspeksi stateful (`ct state`) bergantung pada `nf_conntrack`, yang meng-hash 5 tupel `(proto, src_ip, src_port, dst_ip, dst_port)` ke dalam tabel status kernel (`NEW`, `ESTABLISHED`, `RELATED`, `INVALID`). NAT (`dnat`, `masquerade`) juga bergantung pada `nf_conntrack`: hanya paket aliran **pertama** (`NEW`) yang mengevaluasi tabel `nat`; paket berikutnya dalam aliran yang sama secara otomatis diterjemahkan oleh `conntrack`!
3. **Pintasan `ct status dnat`:** Di `nftables`, `ct status dnat accept` di `forward` dapat mencocokkan paket apa pun yang sudah DNAT di `prerouting`, atau Anda dapat menulis aturan `(iifname, oifname, ip daddr, dport)` yang eksplisit untuk pertahanan mendalam yang lebih ketat (digunakan di bawah).

---

## F. Paket, Layanan, dan Tata Letak File

| Jalur / Satuan | Tujuan | Pemilik / Modus |
| :--- | :--- | :--- |
| `/usr/sbin/nft` | `nftables` CLI dan kompiler aturan | `root:root` `0755` |
| `/lib/systemd/system/nftables.service` | Memuat `/etc/nftables.conf` saat boot (`ExecStart=/usr/sbin/nft -f /etc/nftables.conf`) | `root:root` `0644` |
| `/etc/nftables.conf` | Firewall deklaratif persisten & kumpulan aturan NAT | `root:root` `0644` |
| `/etc/sysctl.d/99-nusantara-router.conf` | `net.ipv4.ip_forward = 1` | `root:root` `0644` |

---

## G. Anatomi Komando

Dua perintah utama dalam pencapaian ini (`nft` dan `conntrack`) dianalisis di bawah ini menggunakan **10 bagian Pedagogi Perintah (A–J)**.

### 1.`nft`

#### A. Masalah & Motivasi
Memodifikasi firewall perimeter langsung tanpa validasi uji coba berisiko mengunci SSH, memutus MGMT TCP `9000`, atau membiarkan aturan yang setengah diterapkan antara `flush` dan `add`. Anda memerlukan alat netlink tunggal yang memvalidasi `/etc/nftables.conf` offline (`-c`), mengkomit seluruh aturan secara atom (`-f`), dan memeriksa tabel kernel langsung dan penghitung paket (`list ruleset`).

#### B. Identitas Perintah
- **Biner**: `/usr/sbin/nft` (paket `nftables` di Debian 12 dan RHEL 9).
- **Hak Istimewa**: Membutuhkan `sudo` / `root` (`CAP_NET_ADMIN`) untuk membaca atau mengubah status kernel `nf_tables` melalui netlink.

#### C. Tata Bahasa Sintaks

```text
nft [-c] [-a] [-n] [-f filename | subcommand ...]
# Common subcommands: list ruleset | list chain inet filter forward | flush ruleset | delete rule ... handle N
```


#### D. Penjelasan Token demi Token

```bash
sudo nft -c -f /etc/nftables.conf
```

| Tanda | Peran | Mekanik & Detail |
| :--- | :--- | :--- |
| `sudo` | Peningkatan hak istimewa | Memberikan `CAP_NET_ADMIN` yang diperlukan untuk operasi netlink `nf_tables`. |
| `nft` | CLI & kompiler | Mengurai tata bahasa `nftables` dan mengkompilasi aturan ke dalam bytecode kernel. |
| `-c` (`--check`) | Mode uji kering | Memvalidasi sintaksis, substitusi `define`, dan pencarian antarmuka `iif` tanpa mengubah status netfilter kernel. |
| `-f /etc/nftables.conf` | Masukan berkas | Membaca kumpulan aturan deklaratif (pertukaran atom saat file dimulai dengan `flush ruleset`). |

#### E. Analisis Keputusan Rekayasa
- **`nft -c -f` sebelum `nft -f`**: Jangan pernah memuat file firewall yang belum teruji secara langsung; `-c` menangkap kesalahan ketik, kurung kurawal yang hilang, dan variabel `$IF_*` yang tidak ditentukan sebelum `flush ruleset` dijalankan.
- **`nft -f` (atom) vs `nft add rule` (imperatif)**: Pengeditan CLI yang imperatif akan hilang saat reboot kecuali disimpan; mengedit `/etc/nftables.conf` dan menerapkan dengan `nft -f` membuat disk dan kernel 100% tersinkronisasi.

#### F. Semantik I/O
- **Output (`stdout` / `stderr`)**: `-c -f` tidak mencetak apa pun jika berhasil (`exit 0`); kesalahan sintaks mencetak penunjuk file, baris, dan sisipan (`^^^^`) yang tepat ke `stderr` (`exit 1`). `nft list ruleset` mencetak status kernel aktif ke `stdout`.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
sudo nft -c -f /etc/nftables.conf && sudo nft -f /etc/nftables.conf
sudo nft -a list chain inet filter forward
# '-a' prints '# handle N' at the end of each rule for targeted inspection/deletion
```


#### H. Variasi & Contoh Kontra
- **Output numerik (`-n`)**: `sudo nft -n list ruleset` melewatkan terjemahan nama port `/etc/services` (menampilkan `443`, bukan `https`).
- **Contoh tandingan**: Menggunakan `iif "tun0"` dan bukan `iifname "tun0"` di `/etc/nftables.conf` menyebabkan `nft -f` saat boot **gagal** dengan `Interface does not exist` jika OpenVPN belum membuat `tun0`!

#### I. Verifikasi & Pemecahan Masalah
- Keluar dari `0` dari `nft -c -f` + `nft list ruleset` mengonfirmasi aturan kernel cocok dengan `/etc/nftables.conf`.

#### J. Penemuan & Transfer
- `man 8 nft`, `nft -h`.

---

### 2.`conntrack`

#### A. Masalah & Motivasi
`nft list ruleset` menampilkan aturan kebijakan statis, namun tidak dapat memberi tahu Anda *mengapa* aliran TCP/UDP langsung tertentu diterjemahkan atau dihapus—atau apakah perubahan aturan memengaruhi sesi yang ada. Anda memerlukan visibilitas langsung ke tabel status `nf_conntrack` kernel.

#### B. Identitas Perintah
- **Biner**: `/usr/sbin/conntrack` (paket `conntrack` di Debian 12; `conntrack-tools` di RHEL 9).
- **Hak Istimewa**: Membutuhkan `sudo` / `root` (`CAP_NET_ADMIN`) untuk menanyakan `/proc/net/nf_conntrack` / `nfnetlink_conntrack`.

#### C. Tata Bahasa Sintaks

```text
conntrack [-L | -E | -F] [-p tcp|udp|icmp] [-s src_ip] [-d dst_ip] [--dport port]
```


#### D. Penjelasan Token demi Token

```bash
sudo conntrack -L -p tcp --dport 443
```

| Tanda | Peran | Mekanik & Detail |
| :--- | :--- | :--- |
| `sudo conntrack` | Alat Netlink | Mengkueri atau mengubah tabel hash Linux `nf_conntrack`. |
| `-L` | Modus daftar | Membuang semua entri pelacakan koneksi aktif (5 tupel asli + balasan 5 tupel + status + TTL). |
| `-p tcp` | Filter protokol | Memfilter entri berdasarkan `tcp`, `udp`, atau `icmp`. |
| `--dport 443` | Penyaring pelabuhan | Hanya menampilkan aliran yang menargetkan port tujuan `443`. |

#### E. Analisis Keputusan Rekayasa
- **`conntrack -L` vs `tcpdump`**: `tcpdump` menampilkan paket pada satu NIC; `conntrack -L` menampilkan **pemetaan NAT stateful kernel** (`src`/`dst` asli dan balasan terjemahan `src`/`dst`) dalam satu tampilan.
- **`conntrack -E` (Aliran acara)**: Streaming acara `[NEW]`, `[UPDATE]`, dan `[DESTROY]` secara real-time—ideal untuk menonton aliran NAT secara langsung.

#### F. Semantik I/O
- **Output (`stdout`)**: Satu baris per aliran terlacak, mis. `tcp 6 431999 ESTABLISHED src=200.200.200.1 dst=200.200.200.254 sport=54321 dport=443 src=10.0.2.10 dst=200.200.200.1 sport=443 dport=54321 [ASSURED]`.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
sudo conntrack -L | grep 10.0.2.10
# Confirms WAN -> 200.200.200.254:443 is DNAT'd to 10.0.2.10:443
```


#### H. Variasi & Contoh Kontra
- **Flush entri basi (`-F`)**: `sudo conntrack -F` menghapus semua aliran yang dilacak (digunakan jika menguji aturan `drop` baru yang seharusnya dilewati oleh `ct state established`!).
- **Contoh tandingan**: Menguji aturan `drop` yang baru ditambahkan untuk sesi SSH/HTTP yang sudah terbuka tanpa membilas `conntrack` atau menutup soket akan tampak "gagal" karena `ct state established,related accept` di bagian atas `forward` cocok sebelum aturan `drop` baru Anda!

#### I. Verifikasi & Pemecahan Masalah
- Cari `[ASSURED]` (lalu lintas dua arah terlihat) vs `[UNREPLIED]` (SYN terkirim, tidak ada balasan yang dikembalikan—tanda klasik rute pulang tidak ada atau aturan `forward` tidak ada).

#### J. Penemuan & Transfer
-`man 8 conntrack`.

---

## H. Anatomi Konfigurasi

`/etc/nftables.conf` adalah **skrip Netfilter deklaratif** yang diurai oleh `/usr/sbin/nft -f`.

### 1. Tata Bahasa Tingkat Karakter

```nft
#!/usr/sbin/nft -f                 # Shebang: allows direct execution (`chmod +x`) or `nft -f`

flush ruleset                       # Atomic reset of all existing tables before loading below

# '#' begins a comment to end-of-line
define IF_WAN  = "eth0"             # '=' assigns preprocessor variable; quotes wrap string literals
define IF_INT  = "eth1"
define IF_DMZ  = "eth2"
define IF_MGMT = "eth3"
define IF_VPN  = "tun0"

table inet filter {                 # '{' opens table block
    chain input {                   # '{' opens chain block
        type filter hook input priority filter; policy drop;  # ';' separates same-line statements!

        iif "lo" accept
        ct state invalid drop
        ct state established,related accept   # ',' separates multiple flags in a match

        # ICMP for diagnostics
        ip protocol icmp icmp type { echo-request, destination-unreachable, time-exceeded } accept

        # Preserve MGMT TCP 9000 & SSH
        iifname $IF_MGMT tcp dport { 22, 9000 } accept  # '$' expands define var; '{ ... }' = anonymous set!
        iifname $IF_INT tcp dport 22 accept

        # OpenVPN server (Milestone 10) on WAN
        iifname $IF_WAN udp dport 1194 accept
    }                               # '}' closes chain block

    chain forward {
        type filter hook forward priority filter; policy drop;

        ct state invalid drop
        ct state established,related accept

        # TCP MSS clamping for VPN / MTU mismatch (prevents PMTUD black hole drops)
        tcp flags syn tcp option maxseg size set rt mtu

        # Preserve MGMT TCP 9000 across all servers
        iifname $IF_MGMT tcp dport 9000 accept
        oifname $IF_MGMT tcp dport 9000 accept

        # Policy: Allow INT & DMZ to WAN
        iifname { $IF_INT, $IF_DMZ } oifname $IF_WAN accept

        # Policy: Allow WAN DNAT to DMZ (web-lb 80, 443) and INT (dns 53)
        iifname $IF_WAN oifname $IF_DMZ ip daddr 10.0.2.10 tcp dport { 80, 443 } accept
        iifname $IF_WAN oifname $IF_INT ip daddr 10.0.1.10 meta l4proto { tcp, udp } th dport 53 accept

        # Policy: Allow VPN (tun0 / 10.0.10.0/24) to INT & DMZ
        iifname $IF_VPN ip saddr 10.0.10.0/24 oifname { $IF_INT, $IF_DMZ } accept

        # Optional: Allow INT to DMZ (HTTP/HTTPS) for internal clients
        iifname $IF_INT oifname $IF_DMZ ip daddr 10.0.2.10 tcp dport { 80, 443 } accept
    }

    chain output {
        type filter hook output priority filter; policy accept;
    }
}

table ip nat {
    chain prerouting {
        type nat hook prerouting priority dstnat; policy accept;

        # DNAT WAN TCP 80 & 443 -> web-lb (10.0.2.10)
        iifname $IF_WAN tcp dport { 80, 443 } dnat to 10.0.2.10

        # DNAT WAN TCP/UDP 53 -> dns (10.0.1.10)
        iifname $IF_WAN meta l4proto { tcp, udp } th dport 53 dnat to 10.0.1.10
    }

    chain postrouting {
        type nat hook postrouting priority srcnat; policy accept;

        # Masquerade INT & DMZ outbound to WAN
        iifname { $IF_INT, $IF_DMZ } oifname $IF_WAN masquerade
    }
}
```


| Karakter / Token | Peran Sintaksis yang Tepat | Perangkap Umum |
| :--- | :--- | :--- |
| `{` dan `}` | **Peran ganda**: **1. Pembatas blok** (`table ... { ... }`, `chain ... { ... }`). **2. Pembatas kumpulan anonim** (`{ 80, 443 }`, `{ $IF_INT, $IF_DMZ }`). | Melupakan spasi di dalam `{ 80, 443 }` atau menghilangkan `{}` di sekitar beberapa port (`tcp dport 80, 443` gagal tanpa `{}`!). |
| `;` | **Pemisah pernyataan baris yang sama** (`type filter hook forward priority filter; policy drop;`). Opsional di akhir baris. | Menulis `type filter hook forward priority filter policy drop` tanpa `;` gagal menguraikan sintaksis. |
| `$` | **Ekspansi variabel praprosesor** (`$IF_WAN`, `$IF_DMZ`). | Mendefinisikan `IF_WAN` tanpa tanda kutip jika mengandung karakter khusus, atau salah mengetik `$IF_WAN`. |
| `=` | **Penugasan variabel** (`define IF_WAN = "eth0"`). | Menggunakan aturan dalam `=` (`tcp dport = 80` tidak valid; `nftables` menggunakan `tcp dport 80`). |
| `,` | **Setel elemen / pemisah tanda** (`{ 80, 443 }`, `established,related`). | Gagal menggunakan spasi tanpa `,` di dalam `{ 80 443 }`. |
| `#` | **Penanda komentar** (kecuali baris 1 `#!` shebang). | — |
| `"` | **String literal** (`"lo"`, `"eth0"`). | Opsional untuk nama sederhana di `nft`, tetapi praktik yang baik untuk string antarmuka. |

### 2. Tingkat Semantik: Siklus Hidup Parser, Cakupan, Prioritas & Keamanan
1. **Parser Lifecycle**: `nft -f` mem-parsing `/etc/nftables.conf` dari atas ke bawah, memperluas makro `define`, dan mengirimkan kumpulan Netlink atomik (`flush ruleset` + pembuatan tabel/rantai/aturan) ke subsistem kernel `nf_tables`.
2. **Cakupan & Prioritas**:
   - **Prioritas Kait**: Di seluruh tabel, bilangan bulat `priority` yang lebih rendah dijalankan terlebih dahulu: `dstnat` (`-100`) → `filter` (`0`) → `srcnat` (`100`).
   - **Evaluasi Aturan**: Dalam sebuah rantai, aturan dijalankan **dari atas ke bawah**. Putusan terminal (`accept`, `drop`, `reject`, `dnat`, `masquerade`) menghentikan evaluasi rantai tersebut; pernyataan non-terminal (`counter`, `log`) mencatat metrik dan melanjutkan.
   - **Rantai `policy`**: Hanya diterapkan jika paket mencapai akhir rantai tanpa mencapai keputusan terminal.
3. **Validasi & Muat Ulang**: Validasi dengan `sudo nft -c -f /etc/nftables.conf`; terapkan secara atomik dengan `sudo nft -f /etc/nftables.conf` (sesi `conntrack` yang ada tetap hidup).
4. **Keamanan**: `policy drop` pada `input` dan `forward`; `ct state invalid drop` sebelum `established,related`; `iifname` untuk `tun0` dinamis; pelestarian MGMT `9000` secara eksplisit.

##### Bedah Rekayasa Direktif Demi Direktif (`/etc/nftables.conf`)

1. **`flush ruleset`**
   - **Apa yang dikontrol:** Menghapus seluruh tabel, rantai, dan aturan yang ada di semua famili alamat di memori kernel.
   - **Transaksi Netlink Atomik:** Pada `nftables`, seluruh skrip divalidasi di ruang pengguna dan dikirimkan ke kernel sebagai satu batch atomik tunggal. Jika ada kesalahan sintaksis pada baris 40, seluruh transaksi ditolak, membiarkan aturan firewall sebelumnya tetap berjalan tanpa memutuskan sesi yang aktif.

2. **`table inet filter` vs `table ip nat`**
   - **Peran famili alamat:**
     - `inet`: Famili dual-stack yang memeriksa paket IPv4 dan IPv6 secara bersamaan dalam rantai filter terpadu.
     - `ip`: Famili alamat khusus IPv4, didedikasikan untuk transformasi NAT (`prerouting` DNAT, `postrouting` masquerade).
   - **Arsitektur wadah:** Tabel di `nf_tables` tidak memiliki logika pemfilteran bawaan; tabel bertindak murni sebagai ruang nama (namespace) yang mengorganisasi rantai dan set.

3. **`type filter hook input priority filter; policy drop;`**
   - **Parameter:**
     - `type filter`: Rantai pemfilteran paket standar yang didukung oleh inti Netfilter.
     - `hook input`: Menangkap paket setelah evaluasi perutean yang ditujukan untuk mesin lokal (`fw.nusantara.id`).
     - `priority filter` (`0`): Dievaluasi pada prioritas filter standar, setelah keputusan DNAT selesai.
     - `policy drop`: Kebijakan default fail-closed. Setiap paket yang tidak cocok dengan aturan `accept` eksplisit akan dibuang oleh kernel.

4. **`ct state established,related accept` & `ct state invalid drop`**
   - **Apa yang dikontrol:** Pelacakan status koneksi (`nf_conntrack`).
   - **Mekanisme operasional:** Begitu handshake TCP terbentuk atau paket pesan ICMP cocok dengan aliran yang ada, paket-paket berikutnya dicocokkan dalam waktu $O(1)$ dan langsung diterima tanpa perlu memeriksa aturan-aturan di bawahnya. `invalid drop` membuang paket cacat dan segmen TCP di luar jendela sebelum menghabiskan sumber daya firewall.

5. **`tcp flags syn tcp option maxseg size set rt mtu`**
   - **Apa yang dikontrol:** TCP Maximum Segment Size (MSS) Clamping.
   - **Mekanisme kernel:** Menjepit nilai opsi MSS pada paket TCP SYN yang melintasi router agar sesuai dengan Path MTU dikurangi overhead header IP dan TCP.
   - **Perangkap MTU VPN:** OpenVPN mengenkapsulasi paket IP di dalam UDP dan menambahkan header kripto, mengurangi MTU yang dapat digunakan menjadi sekitar 1400 byte. Tanpa MSS clamping, klien mencoba mengirim paket 1500 byte; router perantara membuangnya, menciptakan "lubang hitam MTU" di mana SSH berfungsi tetapi halaman web HTTPS yang besar hang tanpa batas waktu!

6. **`iifname $IF_WAN tcp dport { 80, 443 } dnat to 10.0.2.10`**
   - **Apa yang dikontrol:** Destination Network Address Translation (Port Forwarding).
   - **Kait Eksekusi:** Berjalan di `hook prerouting` dengan `priority dstnat` (`-100`), yang dieksekusi **sebelum** keputusan perutean kernel.
   - **Penulisan ulang header:** Mengubah alamat IP tujuan dari IP WAN publik (`200.200.200.254`) menjadi IP load balancer DMZ internal (`10.0.2.10`).
   - **Saling Ketergantungan Routing & Filter:** Karena DNAT mengubah IP tujuan sebelum perutean, `chain forward` berikutnya melihat `ip daddr 10.0.2.10`, BUKAN alamat IP WAN eksternal!

7. **`iifname { $IF_INT, $IF_DMZ } oifname $IF_WAN masquerade`**
   - **Apa yang dikontrol:** Source NAT (SNAT) untuk akses keluar ke Internet.
   - **Kait Eksekusi:** Berjalan di `hook postrouting` dengan `priority srcnat` (`100`), dieksekusi **setelah** keputusan perutean.
   - **Penulisan ulang sumber dinamis:** Secara otomatis menulis ulang IP sumber dari paket yang keluar melalui `IF_WAN` agar cocok dengan IP yang sedang aktif pada antarmuka `eth0`.

---

#### Variasi Bermakna & Pemecahan Masalah

- **`iif` (Indeks) vs `iifname` (String):** Gunakan `iif` untuk antarmuka statis yang sudah ada saat boot. Selalu gunakan `iifname` untuk antarmuka virtual dinamis seperti `tun0` karena `iif tun0` menyebabkan `nft -f` gagal jika OpenVPN belum membuat antarmuka tunnel tersebut.
- **Mengaudit Paket yang Dibuang:** Tambahkan `log prefix "NFT_DROP: " limit rate 3/minute` sebelum pernyataan `drop` untuk memeriksa aliran yang diblokir melalui `dmesg`.

| Pola Kesalahan Konfigurasi | Jenis Kegagalan | Error / Gejala Diagnostik yang Teramati | Akar Masalah & Perbaikan Tepat |
| :--- | :--- | :--- | :--- |
| DNAT dikonfigurasi tetapi forward chain memfilter IP WAN | Lubang Hitam Forwarding | `curl https://200.200.200.254` hang; `conntrack` menunjukkan SYN terkirim tetapi 0 balasan. | Aturan `forward` mencocokkan IP WAN alih-alih IP DMZ. Perbaikan: Izinkan `oifname $IF_DMZ ip daddr 10.0.2.10 tcp dport { 80, 443 } accept`. |
| Aturan TCP MSS clamping tidak ada | Lubang Hitam MTU | Ping dan DNS berfungsi melalui OpenVPN, tetapi halaman web HTTPS hang pada tahap TLS Client Hello. | Path MTU terlampaui oleh enkapsulasi VPN. Perbaikan: Tambahkan `tcp flags syn tcp option maxseg size set rt mtu` di `chain forward`. |
| Pencocokan antarmuka dengan `iif "tun0"` | Kegagalan Boot | `nftables.service: Main process exited, code=exited, status=1/FAILURE` | Antarmuka `tun0` belum ada saat firewall dimulai. Perbaikan: Ubah `iif "tun0"` menjadi `iifname "tun0"`. |
| Kehilangan `flush ruleset` di baris pertama | Akumulasi Aturan | Aturan lama tetap ada setelah reload; aturan NAT yang berkonflik menghasilkan routing anomali. | Aturan ditambahkan ke rantai yang ada alih-alih menggantikannya. Perbaikan: Selalu tempatkan `flush ruleset` sebagai baris pertama `/etc/nftables.conf`. |

---

## I. Implementasi Terpandu

Lakukan semua langkah di **`fw.nusantara.id`**.

### Pelajaran 1: Instal `nftables` dan `conntrack`

```bash
sudo apt-get update
sudo apt-get install -y nftables conntrack tcpdump
```


### Pelajaran 2: Verifikasi Nama Antarmuka dan Aktifkan Penerusan IPv4
> [!CATATAN]
> **Pilihan Desain**: Linux tidak akan merutekan paket antara `vmbr1` (MGMT), `vmbr2` (WAN), `vmbr3` (INT), dan `vmbr4` (DMZ) kecuali `net.ipv4.ip_forward = 1` diaktifkan di kernel. Mempertahankannya di bawah `/etc/sysctl.d/` memastikannya bertahan saat reboot.

Identifikasi antarmuka mana yang menampung setiap IP:

```bash
ip -4 -br addr show
```

Pastikan penerusan IPv4 bersifat persisten:

```bash
echo "net.ipv4.ip_forward = 1" | sudo tee /etc/sysctl.d/99-nusantara-router.conf
sudo sysctl -p /etc/sysctl.d/99-nusantara-router.conf
```


### Pelajaran 3: Penulis `/etc/nftables.conf`
Tulis `/etc/nftables.conf` dari **Bagian H**, perbarui `IF_WAN` (`vmbr2`), `IF_INT` (`vmbr3`), `IF_DMZ` (`vmbr4`), dan `IF_MGMT` (`vmbr1`) agar sesuai dengan keluaran `ip -4 -br addr show` Anda.

### Pelajaran 4: Jalankan Kering, Muat, dan Aktifkan saat Boot
> [!PENTING]
> **Gerbang Keamanan**: Selalu jalankan `sudo nft -c -f /etc/nftables.conf` sebelum `sudo nft -f /etc/nftables.conf`. Karena `/etc/nftables.conf` dimulai dengan `flush ruleset`, menjalankan `nft -f` dengan file tengah aturan yang rusak akan membuat firewall tidak aktif atau dibatalkan!

```bash
sudo nft -c -f /etc/nftables.conf
sudo nft -f /etc/nftables.conf
sudo systemctl enable --now nftables
```


---

## J. Verifikasi

### 1. Periksa Aturan Aktif

```bash
sudo nft list ruleset
```


### 2. Verifikasi Pelestarian MGMT TCP `9000`
Dari host MGMT (atau `fw` melalui MGMT), verifikasi TCP `9000` dapat dijangkau dan tidak dijatuhkan oleh `input` atau `forward`.

### 3. Verifikasi INT & DMZ → WAN Masquerade
Dari host INT atau DMZ (mis., `web-01`), kirim lalu lintas ke IP WAN (`200.200.200.1`), dan tangkap di `IF_WAN` `fw` dengan `tcpdump`:

```bash
sudo tcpdump -i eth0 -n -c 4
```

Konfirmasikan IP sumber pada kabel adalah `200.200.200.254` (menyamar), bukan `10.0.2.11`.

### 4. Verifikasi Penerusan Port DNAT WAN (`80`, `443`, `53`)
Dari host WAN (`200.200.200.x`):

```bash
curl -I http://200.200.200.254/
curl -sk -i https://200.200.200.254/ | grep -E "HTTP/|via-proxy|Hello from"
dig @200.200.200.254 web-lb.nusantara.id +short
dig +tcp @200.200.200.254 web-lb.nusantara.id +short
```

Diharapkan: HTTP dialihkan ke HTTPS, HTTPS mengembalikan `via-proxy: web-lb.nusantara.id` dan `Hello from web-01`/`web-02`, dan DNS menyelesaikan `10.0.2.10` melalui UDP dan TCP.

### 5. Verifikasi Deny Default pada `forward`
Dari host WAN, coba sambungkan langsung ke `200.200.200.254:8080` atau `10.0.2.11:8080` (dirutekan melalui `fw`): waktu habis/diputuskan.

---

## K. Injeksi Kegagalan

### Kesalahan 1: DNAT Tanpa Aturan `forward` yang Cocok
1. **Suntikkan:** Komentari `iifname $IF_WAN oifname $IF_DMZ ip daddr 10.0.2.10 tcp dport { 80, 443 } accept` dan muat ulang `nft`.
2. **Perhatikan:** `curl -sk https://200.200.200.254/` hang/time out. `tcpdump` di `IF_WAN` menunjukkan `SYN` masuk, sedangkan `tcpdump` di `IF_DMZ` menunjukkan **tidak ada** (dihilangkan di `forward` setelah `prerouting` DNAT).
3. **Pulihkan:** Batalkan komentar pada aturan `forward`, jalankan `nft -c -f /etc/nftables.conf && nft -f /etc/nftables.conf`.

### Kesalahan 2: `masquerade` tidak ada di `postrouting`
1. **Suntikkan:** Komentari `masquerade` di `postrouting` dan muat ulang `nft`.
2. **Perhatikan:** Lalu lintas keluar dari `10.0.1.x` meninggalkan `IF_WAN` dengan sumber pribadi `10.0.1.x`; Host WAN tidak dapat merutekan balasan kembali.
3. **Pulihkan:** Pulihkan `masquerade` dan muat ulang.

---

## L. Pemecahan Masalah

1. **Periksa IP Forwarding:** `sysctl net.ipv4.ip_forward` (harus `1`).
2. **Periksa Sintaks & Aturan Aktif:** `sudo nft -c -f /etc/nftables.conf` dan `sudo nft list ruleset`.
3. **Tambahkan Aturan Penghitung/Log Sementara:** Tambahkan `log prefix "NFT-DROP: " counter` tepat sebelum akhir `forward` untuk melihat `IN=`, `OUT=`, `SRC=`, `DST=`, `DPT=` di `dmesg` / `journalctl -k`.
4. **Antarmuka Ganda `tcpdump`:** Jalankan `tcpdump -ni <IF_WAN>` dan `tcpdump -ni <IF_DMZ>` secara bersamaan untuk membuktikan apakah paket masuk ke `fw`, mendapatkan DNAT, dan keluar dari `fw`.
5. **Periksa `conntrack`:** `sudo conntrack -L | grep 200.200.200.254` untuk memverifikasi pasangan terjemahan NAT.

---

## M. Periksa Pengetahuan

1. *(Level 1)* Mengapa `iifname` lebih disukai daripada `iif` untuk `tun0` di `/etc/nftables.conf`?
2. *(Level 2)* Di hook Netfilter manakah DNAT terjadi, dan IP tujuan apa yang dilihat oleh rantai `forward` untuk paket DNAT?
3. *(Level 3)* Mengapa `ct state established,related accept` ditempatkan di atas `input` dan `forward`?
4. *(Level 4)* Klien WAN menanyakan `dig @200.200.200.254 nusantara.id`, dan `tcpdump` di `IF_INT` menunjukkan kueri mencapai `10.0.1.10`, namun tidak ada balasan yang kembali ke klien WAN. Apa dua penyebab yang paling mungkin terjadi?
5. *(Level 5)* Jelaskan mengapa `nft -f /etc/nftables.conf` dengan `flush ruleset` tidak memutus koneksi TCP yang ada saat memuat ulang.

---

## N. Tantangan Praktis

1. Tambahkan pernyataan `counter` eksplisit ke setiap aturan `accept` di `chain forward` dan aturan `counter log prefix "FWD-DROP: "` sebagai aturan terakhir `chain forward`.
2. Muat ulang `nftables`, kirim satu permintaan HTTPS dari WAN dan satu port `2222` yang diblokir dari WAN, lalu jalankan `sudo nft list chain inet filter forward` untuk membuktikan penghitung paket/byte bertambah sesuai aturan yang diharapkan.

---

## O. Kriteria Penerimaan

- [ ] `net.ipv4.ip_forward = 1` aktif dan persisten.
- [ ] `inet filter forward` memiliki `policy drop`.
- [ ] `INT` dan `DMZ` dapat mencapai `WAN` dan disamarkan menjadi `200.200.200.254`.
- [ ] WAN TCP `80`/`443` meneruskan ke `10.0.2.10` (`web-lb`) dan WAN TCP/UDP `53` meneruskan ke `10.0.1.10` (`dns`).
- [ ] VPN (`10.0.10.0/24` di `tun0`) diizinkan untuk `INT` dan `DMZ`.
- [ ] TCP `9000` di `MGMT` dipertahankan di `input` dan `forward`.
- [ ] `nftables.service` diaktifkan dan `sudo nft -c -f /etc/nftables.conf` keluar dari `0`.

---

## P. Bacaan Lebih Lanjut

- Wiki Resmi nftables: <https://wiki.nftables.org/>
- Diagram Alur Paket Netfilter & Prioritas Hook: <https://wiki.nftables.org/wiki-nftables/index.php/Netfilter_hooks>
-Linux `man-pages`: `nft(8)`, `conntrack(8)`, `sysctl.conf(5)`
