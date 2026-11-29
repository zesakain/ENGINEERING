---
i18n:
  source_hash: 203d8e4867b8
---

# Tahap 4: Landasan Jaringan
**Bisikan Kawat dan Permadani Global**

**Prasyarat**: [Tahap 0: Literasi Digital](stage-00-digital-computer-literacy.md) · [Tahap 1: Fondasi Komputasi](stage-01-computing-foundations.md) · [Tahap 2: Sistem Operasi & Linux](stage-02-os-and-linux-entry.md) · [Tahap 3: Pemikiran Komputasional](stage-03-computational-thinking-and-programming.md)  
**Sasaran**: Menemukan bagaimana denyut fisik listrik, cahaya, dan gelombang radio menjelma menjadi jaringan komunikasi global, menelusuri silsilah sejarah Ethernet dan pertukaran paket data (*packet switching*), menguasai pembagian subnet biner dan CIDR dari prinsip matematika pertama, memahami batas pemisah krusial antara pengiriman MAC Lapisan 2 dan perutean IP Lapisan 3, menguak keandalan TCP serta pemultipleksan soket, dan mendayagunakan utilitas diagnostik Linux untuk membuktikan fakta realitas jaringan alih-alih menebak.  
**Jembatan Domain D**: [D1: Fisik & Tautan](../subjects/networking/d1-physical-link-ethernet.md) · [D2: IP & Subnetting](../subjects/networking/d2-ip-addressing-subnetting.md) · [D3: Transport & Soket](../subjects/networking/d3-transport-sockets-analysis.md) · [D4: Perutean & Namespace](../subjects/networking/d4-routing-and-namespaces.md) · [D5: VLAN & VPN](../subjects/networking/d5-vlans-vpns-dynamic-routing.md)  
**Referensi**: [Buku Besar Transformasi Pembelajaran](../curriculum/soulful-transformation-ledger.md)

---

## 1. Bisikan Kawat: Bagaimana Dua Orang Asing Bersepakat

Bayangkan dua kaleng timah yang dihubungkan oleh seutas benang yang ditarik kencang. Saat Anda berbicara ke dalam salah satu kaleng, pita suara Anda menggetarkan dasar kaleng tersebut. Getaran itu merambat sebagai gelombang tegangan mekanis di sepanjang benang hingga memukul dasar kaleng di seberang, menggetarkan udara tepat di samping telinga kawan Anda.

Sekarang putuskan benang itu. Tempatkan dua komputer pada sisi ruangan laboratorium yang berseberangan.

Sebuah komputer adalah sebongkah silikon, tembaga, dan kaca yang sunyi dan tak bergerak. Di dalam casing-nya, miliaran transistor berhitung dalam isolasi total. Bagaimana mungkin sebuah mesin dapat membisikkan satu angka ke mesin lainnya tanpa sentuhan fisik langsung?

Untuk berkomunikasi melintasi ruang, mesin harus mendorong energi melalui sebuah media fisik:
- Mesin dapat menggetarkan elektron di dalam kawat tembaga dengan mengubah-ubah tegangan listrik.
- Mesin dapat mengedipkan foton cahaya inframerah melalui sehelai serat kaca murni setipis rambut.
- Mesin dapat mengusik medan elektromagnetik di udara terbuka menggunakan antena radio.

Seluruh Internet global—setiap kabel serat optik yang melintasi jurang laut Atlantik yang gelap gulita, setiap perute Wi-Fi di kedai kopi, setiap pusat data komputasi awan yang raksasa—pada hakikatnya hanyalah sebuah sistem yang sangat disiplin untuk menggetarkan elektron dan mengedipkan foton dengan sedemikian andalnya hingga dua orang asing yang berjauhan dapat bersepakat atas apa yang baru saja dikatakan.

Pada awal tahun 1970-an di Xerox PARC, seorang insinyur bernama **Robert Metcalfe** ditugaskan untuk menghubungkan jajaran komputer pribadi ke mesin cetak laser pertama di dunia. Terinspirasi oleh ALOHAnet, jaringan radio di Hawaii yang menghubungkan pulau-pulau, Metcalfe merancang sebuah arsitektur di mana komputer-komputer berbagi kabel tembaga koaksial tunggal. Ia menamai penemuannya **Ethernet**, meminjam nama dari hipotesis fisika abad ke-19 tentang *"luminiferous ether"*—eter pembawa cahaya yang dahulu dipercaya sebagai media tak kasat mata tempat merambatnya gelombang cahaya di ruang hampa.

Wawasan mendasar Metcalfe adalah memecahkan krisis tabrakan (*collision crisis*). Jika dua mesin memancarkan arus listrik ke kawat tembaga yang sama pada detik yang sama persis, tegangan listriknya akan saling menjumlahkan di dalam silikon, mengubah data yang koheren menjadi derau listrik yang kacau. Untuk mengatasinya, Ethernet menerapkan protokol Carrier Sense Multiple Access with Collision Detection (CSMA/CD):
1. **Carrier Sense**: Dengarkan sebelum berbicara. Jika kawat membawa tegangan, tunggu.
2. **Multiple Access**: Siapa pun boleh berbicara saat kawat sedang hening.
3. **Collision Detection**: Jika dua mesin berbicara bersamaan, keduanya mendeteksi lonjakan tegangan, seketika berhenti memancar, memancarkan sinyal gangguan (*jam signal*), dan menunggu sejumlah mikrodetik acak (*exponential backoff*) sebelum mencoba kembali.

---

## 2. Lingkungan Tetangga Lokal: Alamat MAC dan Bingkai Ethernet

Ketika beberapa komputer berbagi kabel lokal atau dicolokkan ke switch fisik yang sama, setiap paket denyut listrik membasahi seluruh pengontrol antarmuka jaringan (NIC) yang sedang mendengarkan. Bagaimana kartu jaringan mengetahui pesan mana yang ditujukan untuk dirinya dan mana yang harus diabaikan?

Setiap antarmuka jaringan Ethernet diproduksi dengan pengenal fisik permanen 48-bit yang dibakar langsung ke dalam memori ROM-nya: **alamat MAC** (*Media Access Control address*).

Alamat MAC ditulis sebagai enam pasang digit heksadesimal yang dipisahkan oleh tanda titik dua, seperti `52:54:00:1a:2b:3c`:
- **24 bit pertama (`52:54:00`)**: Organizationally Unique Identifier (OUI), yang diberikan oleh IEEE untuk mengidentifikasi pabrikan perangkat keras (misalnya Intel, Realtek, QEMU).
- **24 bit terakhir (`1a:2b:3c`)**: Nomor seri unik yang ditetapkan oleh pabrikan tersebut untuk kartu fisik yang bersangkutan.

Data tidak melintasi kawat sebagai angka-angka telanjang. Data dibungkus di dalam sebuah amplop terstruktur yang disebut **Bingkai Ethernet** (*Ethernet Frame*):
1. **Preamble**: Pola bolak-balik angka 1 dan 0 (`101010...`) yang memungkinkan sirkuit detak penerima menyelaraskan frekuensinya dengan denyut listrik yang masuk—setara dengan berdeham membersihkan tenggorokan sebelum mulai berbicara.
2. **Destination MAC**: Alamat fisik kartu jaringan penerima.
3. **Source MAC**: Alamat fisik kartu jaringan pengirim.
4. **EtherType**: Kode 16-bit yang mengidentifikasi muatan apa yang dibawa di dalamnya (misalnya `0x0800` untuk IPv4, `0x86DD` untuk IPv6, `0x0806` untuk ARP).
5. **Payload**: Data sebenarnya yang dibawa (biasanya berkisar antara 46 hingga 1500 bita).
6. **Frame Check Sequence (FCS)**: Nilai pemeriksaan matematis CRC32 32-bit. Jika radiasi kosmik atau motor listrik mengganggu kawat dan membalikkan satu bit saja, kalkulasi ulang penerima akan gagal, dan bingkai yang rusak tersebut seketika dibuang oleh perangkat keras.

Jika sebuah mesin ingin mengirimkan pesan ke *seluruh* komputer di ruangan lokal sekaligus, ia menggunakan **alamat MAC siaran** (*broadcast MAC address*) khusus: `ff:ff:ff:ff:ff:ff` (seluruh 48 bit bernilai 1).

Pada jaringan awal, komputer dihubungkan oleh hub yang mengulang setiap sinyal yang masuk secara membabi buta ke seluruh porta. Jaringan modern menggunakan **Layer 2 Switch**. Switch memeriksa MAC sumber dari setiap bingkai yang masuk, membangun tabel pencarian dinamis di dalam memori CAM (*Content Addressable Memory*) berkecepatan tinggi yang memetakan alamat MAC ke porta switch fisik, dan meneruskan bingkai *hanya* ke porta spesifik tempat penerima berada.

---

## 3. Menyeberangi Samudra: Mengapa Alamat MAC Tidak Dapat Diskalakan

Jika alamat MAC secara unik mengidentifikasi setiap kartu jaringan di muka bumi, mengapa kita tidak membangun satu jaringan Ethernet raksasa di seluruh dunia dan menggunakan alamat MAC untuk segalanya?

Bayangkan sistem pos global di mana setiap manusia memiliki tato angka 48-bit acak di dahi mereka. Anda menulis surat di Jakarta untuk seorang kawan di London, dan pada amplop tersebut Anda hanya menuliskan deretan angka 48-bit tersebut.

Tidak ada satu pun kantor pos di bumi yang sanggup mengantarkan surat tersebut.

Mengapa? Karena alamat MAC memiliki **topologi yang datar dan tidak berhirarki** (*flat topology*). Alamat MAC memberi tahu Anda *siapa* mesin itu, tetapi sama sekali tidak memberi tahu *di mana* mesin itu berada. Agar dapat mengantarkan surat Anda, setiap kantor pos di dunia harus menyimpan buku indeks berisi delapan miliar nama manusia. Jika seseorang naik pesawat dari London ke Tokyo, seluruh perute di muka bumi harus segera diperbarui untuk mencatat lokasi baru orang tersebut. Tabel perutean global akan meledak, dan jaringan akan runtuh di bawah beban gosip koordinasinya sendiri.

Untuk membangun jaringan berskala planet, kita membutuhkan **pengalamatan geografis yang berhirarki**: Benua $\to$ Negara $\to$ Kota $\to$ Jalan $\to$ Gedung.

Inilah terobosan arsitektur luar biasa yang dicapai oleh **Vint Cerf** dan **Bob Kahn** dalam makalah mereka tahun 1974, *A Protocol for Packet Network Intercommunication*, yang melahirkan **Internet Protocol (IP)**.

Sebuah **alamat IP** tidak melekat permanen pada perangkat keras komputer Anda. Alamat IP adalah alamat logis yang ditetapkan oleh topologi jaringan. Ketika laptop Anda tersambung di meja kantor, ia memiliki alamat IP milik jaringan kantor tersebut. Ketika Anda membawa laptop itu ke bandara, alamat MAC Anda tidak berubah sedikit pun, tetapi alamat IP Anda berubah total untuk mencerminkan lokasi baru Anda di dalam pohon perutean global.

---

## 4. Aritmetika Subnet: Mengukir Ruang Alamat Global

Alamat IPv4 umumnya ditulis sebagai empat angka desimal yang dipisahkan oleh tanda titik: `192.168.10.25`.

Format desimal bertitik ini hanyalah sebuah kesopanan untuk mempermudah mata manusia. Bagi silikon di dalam perute, **sebuah alamat IPv4 tidak lebih dari satu bilangan bulat biner 32-bit tanpa tanda** ($2^{32} = 4.294.967.296$ kemungkinan alamat).

Setiap alamat IP terbagi menjadi dua bagian yang sangat tegas:
1. **Awalan Jaringan** (*Network Prefix*): Bit-bit terdepan yang mengidentifikasi jaringan logis (lingkungan/wilayah) tempat alamat tersebut bernaung.
2. **Pengenal Host** (*Host Identifier*): Bit-bit di belakang yang mengidentifikasi mesin tertentu (rumah) di dalam wilayah tersebut.

Di manakah batas antara awalan jaringan berakhir dan pengenal host dimulai? Batas tersebut ditentukan oleh **Subnet Mask** (Topeng Subnet).

Pada tahun 1993, RFC 1519 menghapuskan sistem kelas alamat lawas yang kaku dan boros (Kelas A, B, dan C) serta memperkenalkan **Classless Inter-Domain Routing (CIDR)**. Dalam notasi CIDR, kita menuliskan garis miring yang diikuti oleh jumlah bit pasti yang dicadangkan untuk awalan jaringan: `/24`.

### Membedah `192.168.10.25/24`
- `/24` bermakna **24 bit pertama** mewakili awalan jaringan.
- Sisanya, yaitu $32 - 24 = 8$ bit, mewakili pengenal host.
- **Subnet Mask** dalam bentuk biner adalah 24 angka satu diikuti 8 angka nol:
  `11111111.11111111.11111111.00000000` $\implies$ `255.255.255.0`.

Untuk menemukan batas jaringan, sistem operasi melakukan operasi logika biner `AND` antara alamat IP dan subnet mask:
- **Alamat Jaringan** (*Network Address*, `192.168.10.0`): Seluruh bit host bernilai `0`. Alamat ini mengidentifikasi seluruh subnet itu sendiri dan tidak boleh diberikan ke mesin individu mana pun.
- **Alamat Siaran** (*Broadcast Address*, `192.168.10.255`): Seluruh bit host bernilai `1`. Paket IP yang dikirim ke alamat ini akan mencapai setiap host di dalam subnet `/24`.
- **Kapasitas Host yang Dapat Digunakan**: Dengan 8 bit host, total alamat yang ada adalah $2^8 = 256$. Mengurangi alamat jaringan dan alamat siaran menghasilkan $256 - 2 = 254$ alamat IP yang dapat dipasang ke perangkat (`192.168.10.1` hingga `192.168.10.254`).

```python
def calculate_ipv4_subnet(ip_str, prefix_len):
    """Derive network and broadcast boundaries using bitwise arithmetic."""
    octets = [int(x) for x in ip_str.split(".")]
    ip_int = (octets[0] << 24) | (octets[1] << 16) | (octets[2] << 8) | octets[3]

    # Construct the 32-bit subnet mask
    mask_int = ((1 << 32) - 1) ^ ((1 << (32 - prefix_len)) - 1)

    network_int = ip_int & mask_int
    broadcast_int = network_int | (~mask_int & 0xFFFFFFFF)

    def int_to_ip(val):
        return f"{(val >> 24) & 255}.{(val >> 16) & 255}.{(val >> 8) & 255}.{val & 255}"

    usable_hosts = (1 << (32 - prefix_len)) - 2 if prefix_len < 31 else 0

    return {
        "network": int_to_ip(network_int),
        "broadcast": int_to_ip(broadcast_int),
        "mask": int_to_ip(mask_int),
        "usable_hosts": usable_hosts,
    }

print(calculate_ipv4_subnet("192.168.10.25", 24))
```

> **Aturan Emas Komunikasi Lokal**: Dua komputer dapat berkomunikasi langsung melalui kabel Ethernet atau switch lokal **jika dan hanya jika keduanya berada di dalam subnet IP yang sama persis**. Jika awalan jaringannya berbeda, keduanya tidak dapat berbicara langsung; keduanya wajib mengirimkan paket melalui sebuah **perute** (*router*).

---

## 5. Jembatan Antar-Dunia: ARP dan Penemuan Tetangga

Di sinilah letak salah satu paradoks paling menawan dalam dunia jaringan:
- Aplikasi Anda beroperasi pada Lapisan 3: ia mengetahui alamat IP tujuan (`192.168.10.20`).
- Kartu jaringan fisik dan switch lokal Anda beroperasi pada Lapisan 2: mereka hanya memahami alamat MAC 48-bit.

Jika Host A ingin memancarkan paket IP ke Host B pada subnet lokal yang sama, bagaimana cara Host A mengetahui alamat MAC fisik milik Host B?

Pada tahun 1982, **David Plummer** menetapkan solusinya dalam RFC 826: **Address Resolution Protocol (ARP)**.

Percakapan ARP berlangsung dengan kesederhanaan yang brilian:
1. **Pertanyaan (ARP Request)**: Host A memancarkan siaran bingkai Ethernet ke alamat `ff:ff:ff:ff:ff:ff`. Di dalam bingkai tersebut terdapat pertanyaan: *"Siapakah pemilik alamat IP `192.168.10.20`? Tolong beri tahu `192.168.10.10` di alamat MAC `52:54:00:11:22:33`."*
2. Setiap komputer pada switch lokal mendengar siaran ini. Mesin yang alamat IP-nya tidak cocok akan mengabaikannya secara diam-diam.
3. **Jawaban (ARP Reply)**: Host B mengenali alamat IP miliknya sendiri dan mengirimkan bingkai unicast langsung kembali ke Host A: *"`192.168.10.20` berada di alamat MAC `52:54:00:aa:bb:cc`."*
4. **Tempat Penyimpanan**: Host A menyimpan pemetaan ini di dalam **tabel ARP** kernel (dapat diperiksa melalui `ip neigh show`) sehingga ia tidak perlu menyiarkan pertanyaan untuk setiap paket berikutnya.

Dalam IPv6, badai siaran dihilangkan sama sekali. ARP digantikan oleh **Neighbor Discovery Protocol (NDP)** (RFC 4861), yang menggunakan pesan ajakan multicast ICMPv6 yang hanya ditargetkan ke simpul-simpul tertentu.

---

## 6. Pos Perbatasan: Perutean, Gateway, dan Estafet Paket

Apa yang terjadi saat Host A (`192.168.10.10/24`) ingin mengirimkan paket ke `1.1.1.1` di Internet publik?

Host A menghitung awalan jaringan: `1.1.1.1` tidak berada di dalam wilayah `192.168.10.0/24`. Alamat tersebut berada di jaringan asing. Host A tidak dapat mengirimkan permintaan ARP untuk `1.1.1.1` karena siaran ARP tidak akan pernah menyeberangi perbatasan sebuah perute.

Sebaliknya, Host A memeriksa **tabel perutean kernel** internal miliknya (`ip route show`):

```mermaid
flowchart LR
    A["Host A\n192.168.10.10/24"] -- "Dst IP: 1.1.1.1\nDst MAC: Router MAC" --> SW["Layer 2 Switch"]
    SW --> R1["Default Gateway (Router)\n192.168.10.1"]
    R1 -- "Dst IP: 1.1.1.1\nDst MAC: ISP Gateway MAC" --> WAN["Internet / Fiber Uplink"]
    WAN --> D["Destination Server\n1.1.1.1"]
```

Karena tidak ada rute spesifik yang cocok untuk `1.1.1.1`, kernel beralih ke **rute default**: `default via 192.168.10.1` (`0.0.0.0/0`). Alamat IP `192.168.10.1` adalah **Default Gateway**—perute yang bertengger di jaringan lokal dan bertindak sebagai pos perbatasan menuju dunia luar.

Perhatikan tarian estafet yang indah antar-lapisan:
1. Host A menyusun paket IP dengan **Source IP: `192.168.10.10`** dan **Destination IP: `1.1.1.1`**. Alamat IP tujuan ini akan tetap `1.1.1.1` sepanjang perjalanannya mengelilingi planet bumi.
2. Namun ketika Host A membungkus paket tersebut ke dalam bingkai Ethernet, ia menyetel **Destination MAC: MAC milik Router** (didapatkan melalui ARP untuk `192.168.10.1`).
3. Switch lokal mengantarkan bingkai tersebut ke perute.
4. Perute mengupas bingkai Ethernet lama. Ia memeriksa kepala IP dan mengurangi nilai bidang **Time to Live (TTL)** sebanyak 1 (mencegah paket berputar selamanya jika ada salah konfigurasi rute).
5. Perute memeriksa tabel peruteannya sendiri, membungkus paket tersebut ke dalam bingkai Lapisan 2 yang *sama sekali baru* dengan alamat MAC milik perute lompatan berikutnya (*next-hop*), dan mendorongnya ke tautan serat optik hulu.

**Kaidah Pokok**: Alamat IP bernilai konstan dari sumber ke tujuan di seluruh dunia; alamat MAC berganti pada setiap lompatan di tautan lokal.

---

## 7. Boneka Matryoshka Rusia: Enkapsulasi Paket

Bagaimana seluruh protokol ini dapat bekerja bersama tanpa saling menginjak satu sama lain?

Arsitektur jaringan menggunakan prinsip **enkapsulasi**, bekerja persis seperti boneka bersarang Rusia (Matryoshka) atau layanan pos berlapis:

```text
+-------------------------------------------------------------------------+
| Ethernet Frame Header | IP Packet Header | TCP Segment | HTTP Payload   |
| (Src / Dst MAC)       | (Src / Dst IP)   | (Port / Seq)| (GET / HTTP/1.1)
+-------------------------------------------------------------------------+
       Layer 2               Layer 3           Layer 4        Layer 7
```

### Perjalanan Turun (Pengiriman)
1. **Lapisan Aplikasi (Lapisan 7)**: Peramban web menyusun permintaan HTTP: `GET /index.html HTTP/1.1`.
2. **Lapisan Transport (Lapisan 4)**: Sistem operasi membungkus teks tersebut di dalam **Header Segmen TCP**, menyematkan nomor port sumber dan tujuan (`443`) serta nomor pelacak urutan.
3. **Lapisan Jaringan (Lapisan 3)**: Kernel membungkus segmen TCP ke dalam **Header Paket IP**, menyematkan alamat IP sumber dan tujuan.
4. **Lapisan Tautan Data (Lapisan 2)**: Driver jaringan membungkus paket IP ke dalam **Bingkai Ethernet**, mencap alamat MAC sumber dan tujuan serta menambahkan checksum CRC32 di buntutnya.
5. **Lapisan Fisik (Lapisan 1)**: Transceiver pada NIC mengodekan bit-bit menjadi tingkat tegangan listrik, kedipan cahaya, atau frekuensi radio.

### Perjalanan Naik (Penerimaan)
Ketika server penerima mendeteksi sinyal tersebut, ia melakukan **dekapsulasi**: mengupas kepala Ethernet, memvalidasi checksum, mengupas kepala IP untuk memverifikasi alamatnya sendiri, mengupas kepala TCP untuk merangkai aliran bita dalam urutan yang benar, dan menyerahkan muatan HTTP murni ke proses server web yang sedang menunggu.

---

## 8. Percakapan Andal vs. Kartu Pos Cepat: TCP dan UDP

Protokol Internet (Lapisan 3) pada hakikatnya bersifat **usaha terbaik** (*best-effort*). Protokol ini berjanji untuk berusaha sebaik mungkin mengantarkan paket, tetapi tidak memberikan jaminan apa pun. Di dunia fisik, paket data dapat dibuang oleh perute yang kelebihan beban, tiba tidak berurutan, atau terduplikasi.

Bagaimana aplikasi membangun kepastian di atas jaringan yang tidak dapat ditebak? **Lapisan Transport (Lapisan 4)** menawarkan dua filosofi mendasar:

### TCP: Sambungan Telepon
**Transmission Control Protocol (TCP, RFC 9293)** menciptakan ilusi aliran bita dua arah yang kontinu dan andal di antara dua program:
- **Jabat Tangan Tiga Langkah** (*Three-Way Handshake*): Sebelum satu bita data aplikasi dikirim, kedua mesin menyinkronkan statusnya:
  1. Klien mengirim `SYN` (Sinkronisasi nomor urut $X$).
  2. Server merespons dengan `SYN-ACK` (Mengakui $X+1$, Sinkronisasi nomor urut $Y$).
  3. Klien merespons dengan `ACK` (Mengakui $Y+1$).
- **Jaminan Urutan dan Pengiriman**: Setiap bita yang dikirimkan diberi nomor urut. Jika sebuah paket hilang di tengah jalan, penerima mencatat adanya celah urutan, dan pengirim memancarkan ulang data yang hilang tersebut.
- **Kendali Kemacetan** (*Congestion Control*): Pada tahun 1988, setelah Internet awal mengalami kelumpuhan akibat macet total (*congestion collapse*), **Van Jacobson** merancang algoritma (*slow start*, *congestion avoidance*) yang secara dinamis memperlambat laju transmisi saat terjadi kehilangan paket, menyelamatkan jaringan global dari kehancuran.

TCP menopang aplikasi di mana kehilangan satu bita saja tidak dapat ditoleransi: halaman web (HTTP/HTTPS), shell kendali jarak jauh aman (SSH), surel (SMTP/IMAP), dan kueri basis data.

### UDP: Selembar Kartu Pos
**User Datagram Protocol (UDP, RFC 768)** adalah antitesis dari TCP:
- Protokol ini sepenuhnya **tanpa status dan tanpa koneksi** (*stateless and connectionless*).
- Tidak ada jabat tangan, tidak ada konfirmasi penerimaan, tidak ada transmisi ulang, dan tidak ada pengurutan.
- Program menuliskan bita ke dalam datagram, membubuhkan port tujuan, dan melemparkannya ke jaringan. Jika sampai, bagus; jika hilang, ia lenyap selamanya.

Mengapa ada orang yang mau menggunakan UDP? Karena UDP tidak memiliki latensi pembentukan koneksi dan tidak terhalang antrean paket (*head-of-line blocking*). UDP menjadi motor penggerak aplikasi di mana kecepatan dan kesegaran waktu jauh lebih penting daripada keandalan 100%: kueri DNS, panggilan suara VoIP, video streaming langsung, sinkronisasi jam NTP, dan protokol VPN modern seperti WireGuard.

---

## 9. Nomor Pintu Kamar: Port dan Soket

Alamat IP mengarahkan data ke satu casing komputer tertentu. Namun setelah paket tiba di dalam kernel sistem operasi, aplikasi mana yang berhak menerimanya? Apakah server web, basis data, atau daemon SSH?

Lapisan transport memperkenalkan konsep **Nomor Port**—bilangan bulat 16-bit tanpa tanda yang berkisar dari `1` hingga `65535`:
- **Port Terkenal (`1`–`1023`)**: Dicadangkan untuk layanan infrastruktur inti yang membutuhkan hak akses administratif (misalnya `22` untuk SSH, `53` untuk DNS, `80` untuk HTTP, `443` untuk HTTPS).
- **Port Efemeral (`32768`–`60999` pada Linux)**: Port sumber sementara yang dialokasikan secara dinamis oleh kernel untuk koneksi keluar milik klien.

### Abstraksi Soket
Pada tahun 1983, para ilmuwan komputer di University of California, Berkeley memperkenalkan **Socket API** dalam BSD 4.2 Unix.

Sebuah **soket** (*socket*) adalah abstraksi titik akhir yang mewakili sambungan komunikasi aktif. Di dalam kernel Linux, sebuah koneksi TCP yang hidup diidentifikasi secara unik oleh **5-tupel** (*5-tuple*) yang tidak dapat diubah:
$$\text{Connection} = (\text{Protocol}, \; \text{Local IP}, \; \text{Local Port}, \; \text{Remote IP}, \; \text{Remote Port})$$

Karena sebuah sambungan dikenali oleh 5-tupel lengkap, sebuah server web yang mendengarkan pada port `443` dapat melayani 100.000 klien secara bersamaan pada port tunggal itu tanpa kebingungan, karena setiap klien tersambung dari IP jarak jauh atau port efemeral yang berbeda!

Anda dapat memeriksa seluruh soket yang sedang mendengarkan secara aktif pada sistem Anda menggunakan utilitas modern `ss`:

```bash
ss -tulnp
```

- `-t`: Tampilkan soket TCP.
- `-u`: Tampilkan soket UDP.
- `-l`: Tampilkan hanya soket yang sedang mendengarkan (*listening*).
- `-n`: Tampilkan port dan alamat dalam format numerik alih-alih mencoba menerjemahkan nama DNS/layanan.
- `-p`: Tampilkan nama proses dan PID yang memiliki soket tersebut.

---

## 10. Para Penolong Tak Kasat Mata: DHCP dan DNS

Jaringan membutuhkan konfigurasi: mesin harus mengetahui alamat IP miliknya, subnet mask, default gateway, dan server DNS. Selain itu, manusia mustahil dapat mengingat alamat biner 32-bit acak seperti `93.184.216.34`.

Dua protokol infrastruktur mendasar membuat jaringan dapat digunakan dengan nyaman:

### DHCP: Konfigurasi Dinamis Tanpa Air Mata
Ketika sebuah mesin baru atau laptop dicolokkan ke jaringan, ia hanya memiliki alamat MAC. Pada tahun 1997, RFC 2131 menstandarisasi **Dynamic Host Configuration Protocol (DHCP)**, yang menggunakan percakapan DORA empat langkah melalui port UDP 67 (server) dan 68 (klien):
1. **Discover**: Klien menyiarkan pesan ke `255.255.255.255`: *"Saya adalah MAC `52:54:...`, apakah ada server DHCP yang tersedia?"*
2. **Offer**: Server DHCP merespons dengan tawaran sewa alamat IP yang tersedia.
3. **Request**: Klien secara resmi meminta alamat yang ditawarkan tersebut.
4. **Acknowledge**: Server mengonfirmasi sewa, memberikan alamat IP yang ditetapkan, subnet mask, default gateway, dan alamat resolver DNS.

### DNS: Buku Telepon Global
Pada masa-masa awal ARPANET, setiap komputer di jaringan mengunduh satu berkas teks tunggal bernama `HOSTS.TXT` yang dikelola secara manual oleh Elizabeth Feinler di Stanford Research Institute (SRI-NIC). Pada tahun 1983, ketika ribuan host baru bermunculan, `HOSTS.TXT` runtuh akibat tabrakan nama dan beban bandwidth pembaruan.

**Paul Mockapetris** merancang **Domain Name System (DNS)** (RFC 1034 / RFC 1035). DNS menggantikan berkas terpusat tersebut dengan basis data terdistribusi global yang berstruktur pohon hierarki.

Ketika peramban Anda menerjemahkan `example.com`:
1. Peramban menanyai resolver rekursif lokal (misalnya `1.1.1.1` atau `8.8.8.8`).
2. Jika tidak ada di cache, resolver menanyai **Root Nameserver** (`.`): *"Siapa yang mengelola `.com`?"*
3. Server root mengarahkan resolver ke **Top-Level Domain (TLD) Nameserver** untuk domain `.com`.
4. Server TLD `.com` mengarahkan resolver ke **Authoritative Nameserver** milik `example.com`.
5. Server otoritatif mengembalikan **catatan `A`** (alamat IPv4) atau **catatan `AAAA`** (alamat IPv6) yang sebenarnya.

---

## 11. Web Modern: HTTP, TLS, dan HTTPS

Pada tahun 1989, fisikawan Inggris **Tim Berners-Lee** di CERN menciptakan World Wide Web. Ia merancang **HTTP (Hypertext Transfer Protocol)** sebagai protokol teks yang ramah manusia dan berjalan di atas port TCP 80:

```text
Client: GET /index.html HTTP/1.1
        Host: example.com

Server: HTTP/1.1 200 OK
        Content-Type: text/html
        Content-Length: 1256
```

### Sisi Gelap Teks Terbuka
Pada jaringan terbuka, lalu lintas HTTP mentah ditransmisikan sebagai sinyal listrik teks terang (*plaintext*). Siapa pun yang memiliki akses administratif ke perute atau titik akses Wi-Fi di sepanjang jalur dapat melakukan:
1. **Penyadapan** (*Eavesdropping*): Membaca kata sandi, kuki sesi, dan percakapan pribadi.
2. **Perusakan Data** (*Tampering*): Mengubah isi berkas yang diunduh atau menyuntikkan iklan ke dalam halaman web.
3. **Penyamaran Identitas** (*Impersonation*): Membuat server palsu yang mengaku-aku sebagai situs bank Anda.

### Benteng Pertahanan: HTTPS dan TLS
**HTTPS** bukanlah protokol aplikasi yang berdiri sendiri. HTTPS adalah lalu lintas standar HTTP yang dibungkus di dalam terowongan kriptografis **Transport Layer Security (TLS)** yang beroperasi di atas port TCP 443.

TLS memberikan tiga jaminan yang mutlak:
1. **Kerahasiaan** (*Confidentiality*): Seluruh bita muatan dienkripsi menggunakan kunci sesi simetris (misalnya AES-GCM atau ChaCha20-Poly1305) yang dinegosiasikan melalui pertukaran kunci Diffie-Hellman. Penyadap hanya melihat derau acak semu.
2. **Integritas** (*Integrity*): Setiap paket terenkripsi menyertakan tag autentikasi. Setiap gangguan atau modifikasi paket di jalan akan memicu kegagalan dekripsi seketika.
3. **Autentikasi** (*Authentication*): Server menyajikan sertifikat digital X.509 yang ditandatangani secara kriptografis oleh Otoritas Sertifikat (CA) tepercaya, membuktikan secara matematis bahwa server tersebut memang benar-benar `example.com`.

---

## 12. Meja Kerja Praktik: Tangga Diagnostik Sistematis

Ketika sebuah aplikasi gagal terhubung, jangan pernah menebak-nebak. Operator yang belum berpengalaman akan me-reboot server atau mengubah aturan firewall secara acak. Insinyur sistem yang terlatih menaiki **tangga diagnostik**, memverifikasi satu per satu lapisan arsitektur dari bawah ke atas.

```bash
#!/usr/bin/env bash
set -euo pipefail

TARGET_HOST="1.1.1.1"
TARGET_DOMAIN="example.com"

echo "=== 1. Checking Physical & Link Status ==="
ip link show

echo "=== 2. Inspecting IP Addresses and Subnet Masks ==="
ip -br addr show

echo "=== 3. Inspecting Kernel Routing Table ==="
ip route show

echo "=== 4. Inspecting Local ARP / Neighbor Cache ==="
ip neigh show

echo "=== 5. Testing ICMP Layer 3 Reachability ==="
if ping -c 3 -W 2 "$TARGET_HOST" >/dev/null 2>&1; then
    echo "L3 Reachability: OK ($TARGET_HOST responds)"
else
    echo "L3 Reachability: FAILED ($TARGET_HOST unreachable)" >&2
fi

echo "=== 6. Testing DNS Resolution ==="
if dig +short "$TARGET_DOMAIN" A | grep -q '^[0-9]'; then
    echo "DNS Resolution: OK ($TARGET_DOMAIN resolved)"
else
    echo "DNS Resolution: FAILED" >&2
fi
```

### Mengamati Kawat Secara Langsung
Ketika perkakas tingkat tinggi memberikan hasil yang ambigu, amati kawat secara langsung menggunakan `tcpdump`. Jalankan:

```bash
sudo tcpdump -ni eth0 -c 5 -nn "tcp port 80 or tcp port 443"
```

Mari kita bedah apa yang diminta oleh perintah ini kepada kernel Linux:
- `sudo`: Penangkapan paket membutuhkan hak akses soket jaringan mentah (`CAP_NET_RAW` / `CAP_NET_ADMIN`).
- `-n`: Jangan menerjemahkan alamat IP host menjadi nama domain.
- `-nn`: Jangan menerjemahkan nomor port protokol menjadi nama layanan (tampilkan `443` dan bukannya `https`).
- `-i eth0`: Kaitkan filter penangkapan paket langsung ke antarmuka jaringan `eth0`.
- `-c 5`: Tangkap tepat 5 paket yang cocok lalu keluar dengan bersih.
- `"tcp port 80 or tcp port 443"`: Ekspresi bytecode Berkeley Packet Filter (BPF) yang dikompilasi dan dievaluasi langsung di dalam kernel Linux, membuang paket yang tidak relevan di tingkat silikon sebelum sempat mencapai ruang pengguna.

### Tantangan Meja Kerja
Sebelum melanjutkan ke [Domain D: Rekayasa Jaringan](../subjects/networking/d1-physical-link-ethernet.md), ujilah model mental diagnostik Anda:
1. **Rute yang Menghilang**: Sebuah server dapat melakukan ping ke `192.168.10.1` (perute miliknya) dan dapat melakukan ping ke `192.168.10.20` (basis data miliknya), tetapi gagal total saat mencoba ping ke `8.8.8.8`. Perintah apa yang dapat membuktikan secara instan apakah rute default gateway hilang?
2. **Ilusi Parsial**: Seorang operator berseru, "Jaringan sedang mati total!" Anda menjalankan `ping -c 4 1.1.1.1` dan menerima balasan dalam 12 milidetik. Namun, menjalankan `curl https://example.com` mengalami batas waktu habis (*timed out*) seketika. Pada lapisan protokol keberapakah kegagalan tersebut terjadi?
3. **Misteri Alamat MAC**: Jika Host A mengirimkan paket ke server web yang berada di seberang samudra di Frankfurt, akankah server di Frankfurt tersebut pernah melihat alamat MAC fisik milik Host A? Mengapa ya atau mengapa tidak?
