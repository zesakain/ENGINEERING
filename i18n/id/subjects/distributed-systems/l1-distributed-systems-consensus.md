---
i18n:
  source: subjects/distributed-systems/l1-distributed-systems-consensus.md
  source_hash: 71c3c1412d83
  status: translated
---

# L1: Sistem Terdistribusi, Konsensus, dan Pesan

---

## 1. Pendahuluan dan Definisi Masalah

### Apa Itu Teknologi Ini
**sistem terdistribusi** adalah kumpulan node komputasi otonom—terhubung melalui jaringan asinkron dan tidak dapat diandalkan—yang mengkoordinasikan status, komputasi, dan penyimpanan agar terlihat oleh klien sebagai sistem tunggal yang koheren atau untuk menyediakan layanan yang toleran terhadap kesalahan dan dapat diskalakan secara horizontal. Modul ini mencakup protokol dasar, batasan teoretis, primitif koordinasi, arsitektur penyimpanan/replikasi, lapisan cache, dan sistem pesan asinkron yang mendukung infrastruktur terdistribusi modern.

### Masalah Apa yang Dipecahkan
Sistem simpul tunggal menghadapi batasan fisik dan ekonomi yang sulit:
1. **Batas penskalaan vertikal:** Jumlah inti CPU, bandwidth memori, jalur PCIe, dan IOPS disk jenuh pada satu motherboard.
2. **Titik Kegagalan Tunggal (SPOF):** Kegagalan catu daya, kepanikan kernel, kegagalan NIC, atau penghentian sakelar rak akan menghentikan seluruh layanan.
3. **Latensi geografis:** Penundaan propagasi kecepatan cahaya ($\sim 5\text{ }\mu\text{s/km}$ dalam fiber) membuat node wilayah tunggal menjadi sangat lambat bagi pengguna yang tersebar secara global.
4. **Throughput & isolasi negara:** Basis data monolitik dan layanan yang digabungkan secara erat menciptakan hambatan pertentangan dan penggabungan radius ledakan.

### Mengapa Masalah Itu Ada
Setelah status atau eksekusi mencakup lebih dari satu mesin fisik, **memori bersama akan hilang** dan **kegagalan sebagian** akan muncul. Pada satu host, sebuah proses akan berjalan atau seluruh mesin akan crash secara bersamaan. Di seluruh jaringan, Node A bisa sehat sementara Node B mati, padat, atau dipartisi—dan Node A tidak dapat membedakan Node B yang mati dari Node B yang lambat atau paket yang terjatuh. Rekayasa sistem terdistribusi hadir untuk membangun **jaminan kebenaran** (konsistensi, daya tahan, pemesanan) dan **jaminan keaktifan** (ketersediaan, kemajuan) di atas jaringan yang tidak dapat diandalkan dan perangkat keras yang dapat salah.

### Alternatif dan Motivasi Sejarah
- **Penskalaan Vertikal (Scale-Up) & Multiprosesor Memori Bersama (SMP):** Model pemrograman yang lebih sederhana (mutex, RAM bersama, `fsync` lokal), namun dibatasi oleh kurva biaya perangkat keras dan ketersediaan satu situs.
- **Failover Perangkat Keras Aktif-Pasif (SAN Disk Bersama + Detak Jantung):** Memindahkan penyimpanan ke SAN dan melakukan failover pada VIP/pemasangan, namun SAN itu sendiri tetap mengalami skalabilitas dan hambatan domain kesalahan.
- **Arsitektur Shared-Nothing Terdistribusi:** Node komoditas berkomunikasi melalui penyampaian pesan (RPC, log konsensus, log yang dipartisi), dipopulerkan oleh Google (GFS, MapReduce, Bigtable, Chubby), Amazon (Dynamo), dan penerus sumber terbuka (`etcd`, Consul, Kafka, Redis, CockroachDB).

---

## 2. Sejarah dan Terminologi

### Evolusi Sejarah
- **1978 — Jam Lamport:** Leslie Lamport mendemonstrasikan bahwa waktu fisik tidak dapat disinkronkan secara sempurna di seluruh node dan menentukan relasi *terjadi-sebelum* ($\rightarrow$) dan jam logis.
- **1982 — Masalah Jenderal Bizantium:** Lamport, Shostak, dan Pease meresmikan perjanjian jika terdapat kesalahan sewenang-wenang/berbahaya ($3f+1$ node diperlukan untuk $f$ kesalahan Bizantium).
- **1985 — Ketidakmungkinan FLP:** Fischer, Lynch, dan Paterson membuktikan bahwa tidak ada protokol konsensus deterministik yang dapat menjamin keamanan dan keaktifan dalam jaringan asinkron jika satu node saja mengalami error.
- **1989–1998 — Paxos:** Lamport merancang Paxos untuk mencapai konsensus yang aman meskipun ada jaringan yang tidak sinkron dan kegagalan pemulihan kerusakan, dengan asumsi aktif hanya jika sinkronisasi berlangsung cukup lama hingga pemilihan pemimpin.
- **2000–2012 — CAP & PACELC:** Eric Brewer menduga (2000) dan Seth Gilbert & Nancy Lynch membuktikan (2002) teorema CAP; Daniel Abadi memperluasnya dengan PACELC (2012) untuk menangkap trade-off latensi vs konsistensi selama operasi normal.
- **2007–2011 — Dynamo, ZooKeeper, Kafka:** Dynamo Amazon mempopulerkan kuorum tanpa pemimpin dan konsistensi pada akhirnya; Yahoo! ZooKeeper (ZAB) menghadirkan koordinasi yang didukung konsensus ke open source; Kafka dari LinkedIn membingkai ulang pesan sebagai log komitmen yang terdistribusi dan persisten.
- **2014 — Raft:** Diego Ongaro dan John Ousterhout menerbitkan Raft sebagai alternatif Multi-Paxos yang mudah dipahami dan dapat diurai, yang kini mendukung `etcd`, Consul, CockroachDB, dan TiKV.

### Arsitektur Sistem Terdistribusi dan Mekanisme Konsensus
Mengoperasikan layanan yang andal melintasi jaringan yang tidak dapat diandalkan menuntut penguasaan primitif sistem terdistribusi fundamental:
- **Realitas Kegagalan Sebagian (Partial Failure)**: Karakteristik utama komputasi terdistribusi di mana link jaringan menjatuhkan paket, masing-masing node membeku atau reboot, dan latensi pesan berfluktuasi secara acak sementara subsistem lain tetap memproses data.
- **Inter-Process Remote Procedure Calls (`RPC` / `gRPC`)**: Abstraksi transport biner berkinerja tinggi yang beroperasi melalui pembingkaian HTTP/2 dengan serialisasi Protocol Buffers (`Protobuf`), menggantikan overhead teks HTTP/REST dengan skema bertipe ketat dan aliran termultipleks.
- **Model Konsistensi (`Linearizability`, `Sequential`, `Eventual`)**: Jaminan status formal. **Linearizability** mewakili model objek tunggal terkuat: setiap operasi baca mencerminkan penulisan terbaru dalam waktu nyata seolah-olah beroperasi pada satu register atomik. **Sequential Consistency** memastikan semua node mengamati operasi dalam urutan logis yang sama. **Eventual Consistency** memberikan jaminan liveness yang lebih longgar bahwa semua replika pada akhirnya akan menyatu jika tidak ada operasi tulis baru.
- **Mekanisme Kuorum**: Subset node tumpang tindih minimum yang diperlukan untuk menjamin konsistensi status melintasi partisi jaringan. Dalam kluster $N$ node, kuorum mayoritas ketat membutuhkan $Q = \lfloor N/2 \rfloor + 1$ anggota yang berpartisipasi.
- **Anomali Split-Brain**: Kondisi fatal di mana partisi jaringan memisahkan node kluster menjadi kelompok-kelompok yang terputus, masing-masing secara keliru meyakini bahwa mereka memegang kepemimpinan mayoritas dan menerima penulisan yang bertentangan.
- **Token Pembatas (Fencing Tokens)**: Penghitung epoch yang meningkat secara monoton (seperti term Raft atau ID transaksi ZooKeeper) yang dikeluarkan oleh mesin koordinasi dan divalidasi oleh lapisan penyimpanan backend untuk menolak mutasi basi dari pemimpin zombie.
- **Write-Ahead Logging (`WAL`)**: Log disk persisten khusus penambahan (append-only) yang di-flush ke penyimpanan stabil via `fsync()` sebelum mutasi mesin status dalam memori diterapkan, memastikan pemulihan dari crash.
- **In-Sync Replicas (`ISR`) & Protokol Pesan (`AMQP`)**: Dalam arsitektur streaming (seperti Kafka), ISR melacak subset dinamis dari replika partisi yang secara aktif mengimbangi pemimpin partisi dalam `replica.lag.time.max.ms`. Dalam broker antrean pesan (seperti RabbitMQ), Advanced Message Queuing Protocol (`AMQP`) menstandardisasi pembingkaian tingkat kabel, exchange, dan pengikatan antrean.

---

## 3. Dasar-dasar

### 3.1 Komunikasi Terdistribusi, RPC, dan Kegagalan Parsial
Dalam pemanggilan fungsi lokal, penunjuk memori valid dan kegagalan bersifat biner (crash atau return). Di **RPC / gRPC**:
1. Klien membuat serial argumen (misalnya, framing biner Protobuf melalui frame HTTP/2 `DATA` dengan aliran multipleks).
2. Permintaan melintasi NIC, tumpukan kernel TCP, sakelar, dan soket server.
3. Server mengeksekusi dan mengembalikan respon.

Karena jaringan dapat membatalkan **permintaan** atau **respons**, klien menghadapi ambiguitas yang tidak dapat direduksi pada waktu tunggu:
- **Paling banyak sekali:** Jangan mencoba lagi (atau menghapus duplikat sisi server melalui kunci idempotensi); risiko kehilangan eksekusi.
- **Setidaknya sekali:** Coba lagi saat batas waktu habis; memerlukan operasi **idempoten** sehingga eksekusi duplikat tidak merusak status.
- **Tepat sekali (efektif):** Dicapai hanya dengan menggabungkan pengiriman setidaknya sekali dengan status idempotensi/deduplikasi sisi server atau kotak keluar transaksional/komitmen dua fase dalam batas yang dibatasi.

### 3.2 Waktu, Jam, dan Pemesanan
Jam fisik (`CLOCK_REALTIME` melalui NTP/PTP) melayang dan dapat melompat mundur pada penyesuaian langkah NTP. **Jam monotonik** (`CLOCK_MONOTONIC`) mengukur interval yang telah berlalu secara lokal tanpa melompat mundur, sehingga wajib untuk batas waktu dan durasi sewa.
- **Jam Logis Lamport:** Jika $a \rightarrow b$, maka $L(a) < L(b)$. Kebalikannya tidak benar (tidak dapat mendeteksi konkurensi).
- **Jam Vektor:** Setiap node memelihara vektor $V[1..N]$; $V_a < V_b$ iff $\forall i, V_a[i] \le V_b[i]$ dan $\exists j, V_a[j] < V_b[j]$. Jam vektor mendeteksi hubungan sebab akibat *dan* konflik yang terjadi bersamaan (digunakan dalam deteksi konflik gaya Dynamo).
- **Hybrid Logical Clocks (HLC):** Menggabungkan waktu fisik dengan penghitung logis (digunakan di CockroachDB) untuk membatasi kemiringan jam sambil menjaga kausalitas.

### 3.3 Hierarki Model Konsistensi
Dari yang terkuat hingga terlemah:
1. **Konsistensi Ketat:** Tidak mungkin dilakukan dalam sistem terdistribusi (memerlukan jam global seketika).
2. **Kemampuan Linearisasi (Konsistensi Atom):** Total pesanan real-time di semua klien. Pembacaan selalu mengembalikan penulisan terakhir yang selesai (atau penulisan bersamaan).
3. **Konsistensi Berurutan:** Total pesanan global konsisten dengan pesanan program lokal setiap klien, namun *belum* harus pesanan real-time.
4. **Konsistensi Kausal:** Operasi yang terkait secara kausal ($a \rightarrow b$) dilihat oleh setiap node dalam urutan yang sama; operasi bersamaan dapat dilihat dalam urutan yang berbeda.
5. **Konsistensi Akhir:** Replika menyatu ketika pembaruan dihentikan; mengizinkan pembacaan basi, pelanggaran baca-tulis-Anda-sendiri (kecuali jika dipasangi pin pada sesi), dan pembaruan yang hilang tanpa penyelesaian konflik (LWW, CRDT).

### 3.4 Teorema CAP dan PACELC (Intuisi Formal & Matematika Kuorum)
- **Teorema CAP (Brewer / Gilbert-Lynch, 2002):** Pertimbangkan dua node $G_1, G_2$ yang dipisahkan oleh jaringan **Partition (P)**. Jika klien menulis $x = v_1$ ke $G_1$ dan klien lain segera membaca $x$ dari $G_2$:
  - Untuk menjamin **Konsistensi Linearizable (C)**, $G_2$ harus menolak pembacaan (mengorbankan **Ketersediaan (A)**) karena $G_2$ tidak dapat mengetahui apakah $G_1$ menerima penulisan baru di tautan yang rusak.
  - Untuk menjamin **100% Ketersediaan (A)**, $G_2$ harus menjawab dengan nilai lokal basi $v_0$ (mengorbankan **C**).
  Karena partisi jaringan tidak dapat dihindari dalam infrastruktur nyata, sistem pada dasarnya adalah **CP** (`etcd`, Consul, ZooKeeper, HBase) atau **AP** (Dynamo, Cassandra, DNS).
- **Teorema PACELC (Abadi, 2012):** CAP hanya menjelaskan perilaku selama partisi (**P**). **E**lse (operasi normal tanpa partisi), sistem menukar **L**atensi vs. **C**konsistensi:
  - **PC/EC** (mis., `etcd`, Spanner): Konsisten dalam partisi, konsisten (latensi lebih tinggi untuk kuorum/komit) selama pengoperasian normal.
  - **PA/EL** (misalnya Dynamo, Cassandra dengan `ONE`): Tersedia dalam partisi, latensi rendah (replikasi asinkron) selama pengoperasian normal.
  - **PA/EC** (misalnya, MongoDB dengan perhatian mayoritas menulis): Merdu; mengutamakan konsistensi dalam pengoperasian normal.

### 3.5 Model Replikasi & Ketimpangan Kuorum Dinamo
| Model | Tulis Jalur | Baca Jalur | Penanganan Konflik | Sistem Khas |
| :--- | :--- | :--- | :--- | :--- |
| **Pemimpin Tunggal** | Semua tulisan ditujukan kepada 1 pemimpin; sinkronisasi/async yang direplikasi ke pengikut. | Pemimpin (dapat dilinierkan) atau pengikut (basi/akhirnya). | Tidak ada konflik penulisan; failover berisiko menyebabkan otak terbelah atau kehilangan penulisan asinkron. | Replikasi streaming PostgreSQL, MySQL, partisi Kafka, `etcd` |
| **Multi-Pemimpin** | Banyak pemimpin menerima tulisan; direplikasi secara asinkron antar pemimpin. | Pemimpin/replika setempat. | Tuliskan konflik yang tidak bisa dihindari; diselesaikan melalui LWW, CRDT, atau penangan khusus. | MySQL Multi-DC, CouchDB |
| **Tanpa Pemimpin (Dinamo)** | Klien mengirimkan penulisan ke $W$ dari $N$ replika secara paralel. | Klien membaca dari $R$ dari $N$ replika; diselesaikan melalui versi/perbaikan baca. | Kuorum merdu: $W + R > N$ memastikan tumpang tindih; menggunakan jam vektor/LWW + pohon Merkle anti-entropi. | Cassandra, Riak, ScyllaDB |

**Matematika Tumpang Tindih Kuorum Dinamo:**
Dengan total replika $N$, tulis kuorum $W$, dan baca kuorum $R$:
$$W + R > N \implies \text{Read set and Write set MUST intersect in at least } (W + R - N) \ge 1 \text{ node}$$
Misalnya, dengan $N = 3, W = 2, R = 2$: $2 + 2 = 4 > 3$, menjamin setiap pembacaan melihat setidaknya satu replika terbaru. Jika $W = 1, R = 2, N = 3$, $W + R = 3 \not> 3$, maka pembacaan yang basi mungkin terjadi. Perhatikan bahwa $W + R > N$ saja *tidak* menjamin linearisasi tanpa perbaikan baca/anti-entropi dan stempel waktu monoton.

### 3.6 Model Kegagalan
- **Crash-Stop:** Sebuah node berhenti secara permanen dan tidak pernah pulih.
- **Pemulihan Kecelakaan:** Node mengalami error, kehilangan memori volatil, dan kemudian memulai ulang menggunakan status disk tahan lama (WAL/snapshots). Raft dan Paxos menargetkan model ini.
- **Omission / Timing:** Jaringan menghapus pesan atau menundanya secara sewenang-wenang (model asinkron).
- **Bizantium (Sewenang-wenang):** Node mungkin berbohong, mengirim pesan yang bertentangan ke rekan yang berbeda, atau bertindak jahat. Membutuhkan node $N \ge 3f + 1$ untuk mentoleransi $f$ node yang salah (misalnya, PBFT, Tendermint), sedangkan toleransi kesalahan crash (CFT) memerlukan $N \ge 2f + 1$.

---

## 4. Arsitektur

### 4.1 Klaster Konsensus & Koordinasi (`etcd` / Konsul / Rakit)
Cluster Raft biasanya terdiri dari node pemungutan suara dalam jumlah ganjil ($N = 3$ atau $5$, mentoleransi kegagalan crash $f = 1$ atau $2$).

```mermaid
flowchart LR
    Client["Client (gRPC / HTTP)"] -->|"Write / Linearizable Read"| Leader["Leader Node\n(Term T)"]
    Leader -->|"AppendEntries RPC (WAL)"| F1["Follower 1"]
    Leader -->|"AppendEntries RPC (WAL)"| F2["Follower 2"]
    F1 -->|"ACK (MatchIndex)"| Leader
    F2 -->|"ACK (MatchIndex)"| Leader
    Leader -->|"Commit & Apply to FSM\n(Quorum >= N/2 + 1)"| StateMachine["Replicated State Machine\n(B+Tree / MVCC KV)"]
```


### 4.2 Arsitektur Penemuan Layanan
Penemuan layanan memisahkan IP instans sementara dari nama layanan logis:
1. **Penemuan Sisi Klien:** Layanan mendaftar dengan registri (`etcd` atau Konsul); klien menanyakan registri (atau memantau perubahan) dan keseimbangan beban secara lokal (misalnya, round-robin sisi klien gRPC).
2. **Penemuan Sisi Server:** Klien mengirimkan permintaan ke nama DNS/VIP yang stabil (misalnya, antarmuka DNS Konsul, kube-proxy, Envoy/HAProxy); penyeimbang beban menyelesaikan titik akhir yang sehat dari registri.
3. **Pemeriksaan Kesehatan:** Probe aktif (TCP/HTTP/gRPC) atau detak jantung/sewa TTL pasif (`etcd` LeaseKeepAlive, gosip Konsul Budak).

### 4.3 Arsitektur Caching Terdistribusi (Redis)
- **Cache-Aside (Pemuatan Lambat):** Aplikasi memeriksa Redis; jika terlewat, baca DB, tulis ke Redis dengan TTL. Resiko: kawanan yang bergemuruh (cache stampede) saat hot key habis masa berlakunya.
- **Write-Through / Write-Behind:** Cache berada sejajar dengan penulisan DB (pengelompokan sinkronisasi vs. asinkron).
- **Pembatalan Cache:** Masalah sulit karena kondisi balapan antara pembaruan DB bersamaan + penghapusan/pengaturan cache. Dimitigasi melalui kunci berversi, TTL pendek, atau pembatalan berbasis CDC (Debezium -> Kafka -> Redis).

### 4.4 Perpesanan & Arsitektur Berbasis Peristiwa (RabbitMQ vs. Kafka)
- **Antrian Pesan (RabbitMQ / AMQP):** Broker cerdas, konsumen bodoh. Broker merutekan pesan melalui Exchanges (langsung, topik, fanout, header) ke Antrean, melacak `ACK`/`NACK` per pesan, dan menghapus pesan setelah dikonfirmasi. Ideal untuk antrian tugas dan perutean yang rumit.
- **Log Komit Terdistribusi (Kafka):** Broker bodoh, konsumen cerdas. Produsen menambahkan catatan yang tidak dapat diubah ke **Partisi** yang dipesan dalam **Topik**. Broker menyimpan catatan berdasarkan waktu/ukuran (`retention.ms` / `retention.bytes`) berapapun konsumsinya. Konsumen melacak **offset** mereka sendiri (`__consumer_offsets`), memungkinkan pemutaran ulang, grup konsumen independen, dan throughput I/O sekuensial yang tinggi.

```mermaid
flowchart TB
    subgraph KafkaCluster["Kafka Cluster (Topic: orders, 2 Partitions)"]
        P0["Partition 0: Leader Broker 1\n[0][1][2][3] -> ISR: B1, B2"]
        P1["Partition 1: Leader Broker 2\n[0][1][2] -> ISR: B2, B3"]
    end
    Prod["Producer"] -->|"Key Hash -> P0/P1"| P0
    Prod -->|"Key Hash -> P0/P1"| P1
    P0 -->|"Pull (Offset 2)"| CG1["Consumer Group A\n(Instance 1)"]
    P1 -->|"Pull (Offset 1)"| CG2["Consumer Group A\n(Instance 2)"]
    P0 -->|"Independent Replay (Offset 0)"| Analytics["Consumer Group B\n(Analytics)"]
```


---

## 5. Mekanisme Internal

### 5.1 Mekanisme Konsensus Rakit & Intuisi Bukti Keamanan
Raft menjamin **keamanan konsensus** melalui persimpangan kuorum yang ketat: untuk dua kuorum mayoritas $Q_1, Q_2$ dalam cluster node $N$ dengan $|Q| = \lfloor N/2 \rfloor + 1$:
$$|Q_1| + |Q_2| = 2(\lfloor N/2 \rfloor + 1) > N \implies Q_1 \cap Q_2 \ne \emptyset$$
Setidaknya satu node termasuk dalam *keduanya* kuorum, yang mengetahui adanya komitmen sebelumnya untuk ikut serta dalam pemilu berikutnya.

Raft menguraikan konsensus menjadi tiga submasalah:
1. **Pemilihan Pemimpin:**
   - Setiap node dimulai sebagai **Pengikut** dengan batas waktu pemilihan acak (misalnya, `150ms–300ms` atau `1000ms` di `etcd`) untuk mencegah perpecahan suara.
   - Saat waktu habis tanpa detak jantung `AppendEntries`, pengikut menambah `currentTerm`, bertransisi ke **Kandidat**, memberikan suara untuk dirinya sendiri, dan menyiarkan `RequestVote(term, candidateId, lastLogIndex, lastLogTerm)`.
   - Seorang pemilih memberikan suaranya hanya jika `candidate.term >= currentTerm`, ia belum memberikan suara di `currentTerm`, dan catatan kandidat **setidaknya mutakhir** (`lastLogTerm` lebih tinggi, atau istilah yang setara dan $\ge$ `lastLogIndex`).
   - Suara mayoritas $\rightarrow$ **Pemimpin** (jaminan **Keamanan Pemilu**: paling banyak satu pemimpin per masa jabatan).
2. **Replikasi Log:**
   - Pemimpin menambahkan perintah klien ke WAL lokalnya (`fdatasync`/`fsync` ke disk).
   - Pemimpin mengirimkan `AppendEntries(term, prevLogIndex, prevLogTerm, entries[], leaderCommit)`.
   - Pengikut melakukan **pemeriksaan konsistensi** (`prevLogIndex`/`prevLogTerm` harus cocok). Jika tidak cocok, pengikut menolak dan pemimpin mengurangi `nextIndex[follower]` hingga log sejajar, menimpa entri divergen yang tidak dikomit (**Properti Pencocokan Log**).
   - Setelah mayoritas node mempertahankan entri dalam istilah saat ini (`matchIndex >= index`), node tersebut menjadi **berkomitmen** dan diterapkan ke Finite State Machine (FSM) deterministik.
3. **Bacaan yang Dapat Dilinearisasi (`ReadIndex` / `LeaseRead`):**
   - Pemimpin basi yang dipartisi dari mayoritas dapat menyajikan pembacaan basi jika menjawab dari memori lokal.
   - **`ReadIndex`:** Pemimpin mencatat `commitIndex` saat ini, mengirimkan putaran detak jantung untuk mengonfirmasi bahwa masih memenuhi kuorum, menunggu hingga `appliedIndex >= readIndex`, dan menyajikan pembacaan.

### 5.2 Interaksi Kernel & I/O
- **Write-Ahead Logging & `fsync`:** Keamanan konsensus runtuh jika node mengakui `AppendEntries` dari cache halaman OS dan kemudian kehilangan daya. Produksi `etcd` dan Kafka (`acks=all`) bergantung pada hambatan tulis `fdatasync(2)`/`fsync(2)` dan NVMe/SSD. Lonjakan latensi disk `fsync` secara langsung memicu batas waktu pemilihan Raft.
- **Network Multiplexing:** gRPC menggunakan HTTP/2 melalui satu koneksi TCP persisten per peer, menggunakan `epoll_wait(2)` di Linux. Pemblokiran head-of-line (HoL) masih dapat terjadi pada lapisan TCP jika paket turun.
- **Kafka Zero-Copy (`sendfile(2)`):** Konsumen Kafka membaca langsung dari cache halaman ke buffer soket NIC menggunakan `sendfile(2)`, melewati salinan memori ruang pengguna dan alokasi heap JVM.

### 5.3 Pengorbanan Layanan Mikro & Amplifikasi Kegagalan Terdistribusi
Menguraikan monolit menjadi layanan mikro menggantikan panggilan fungsi dalam proses (nanodetik, dapat diandalkan) dengan RPC jaringan (milidetik, tidak dapat diandalkan):
- **Kegagalan Berjenjang & Coba Lagi Badai:** Jika Layanan B melambat dan Layanan A mencoba ulang 3x, Layanan C di belakang B melihat muatan $3\times$. Di seluruh $k$ hop, percobaan ulang memperkuat beban secara eksponensial ($3^k$). Dimitigasi dengan **pemutus sirkuit**, **backoff eksponensial dengan jitter**, **propagasi tenggat waktu/batas waktu** (gRPC `grpc-timeout`), dan **pelepasan beban**.
- **Transaksi Terdistribusi:** Hindari 2PC (Komitmen Dua Fase) di seluruh layanan mikro karena kegagalan koordinator pemblokiran. Lebih suka **Pola Saga** (koreografi melalui acara atau orkestrasi melalui mesin status dengan transaksi kompensasi) dan **Pola Kotak Keluar Transaksional** (tulis status bisnis + acara kotak keluar dalam satu transaksi ACID DB lokal, lalu sampaikan ke Kafka).

---

## 6. Ketergantungan

| Komponen | Ketergantungan OS/Jaringan/Layanan yang Diperlukan | Mengapa Diperlukan |
| :--- | :--- | :--- |
| **`etcd` / Konsul** | I/O disk latensi rendah (`fdatasync`), `systemd`, port TCP (`2379/2380` untuk dll; `8300-8302, 8500, 8600` untuk Konsul), NTP/chrony, TLS PKI. | Kegigihan WAL memerlukan latensi `fsync` yang rendah untuk mencegah pemilihan pemimpin yang palsu; port rekan membawa RPC Rakit dan gosip. |
| **Redis** | Linux `vm.overcommit_memory=1`, `net.core.somaxconn`, THP dinonaktifkan (`transparent_hugepage=never`), TCP `6379`. | `fork()` untuk penyimpanan latar belakang RDB/AOF menggunakan Copy-on-Write (CoW); `overcommit_memory=1` mencegah kegagalan ENOMEM `fork()`; THP menyebabkan lonjakan latensi selama Kontrak Karya. |
| **Kafka** | JVM (JDK 17+), disk lokal XFS/ext4, `ulimit -n` (deskriptor file $\ge 100,000$), `vm.max_map_count`, kuorum KRaft (atau ZooKeeper), TCP `9092/9093`. | Setiap segmen partisi membuka deskriptor file `.log`, `.index`, dan `.timeindex`; file yang dipetakan memori (`mmap`) memerlukan `vm.max_map_count` yang tinggi. |
| **Layanan gRPC** | Proksi L7 berkemampuan HTTP/2 (Envoy/HAProxy/Nginx), DNS/Service Discovery, TLS 1.2/1.3 ALPN (`h2`). | Penyeimbang beban TCP L4 standar menyematkan koneksi HTTP/2 yang berumur panjang ke satu pod backend, sehingga menyebabkan ketidakseimbangan beban yang parah kecuali jika penyeimbangan berbasis HTTP/2 L7 digunakan. |

---

## 7. Antarmuka Baris Perintah

### 7.1 `etcdctl` — Pedagogi Perintah 10 Bagian Lengkap

- **A. Masalah & Motivasi:** `etcd` menyimpan status cluster penting (objek Kubernetes, kunci terdistribusi, penemuan layanan) dalam log MVCC Raft melalui gRPC + mTLS. Operator memerlukan CLI deterministik untuk memeriksa kepemimpinan Raft, memverifikasi kesehatan kuorum, melakukan pembacaan yang dapat dilinearisasi vs. yang dapat diserialkan, memadatkan/mendefrag BoltDB, dan mengambil snapshot yang konsisten.
- **B. Identitas Perintah:** `/usr/bin/etcdctl` atau `/usr/local/bin/etcdctl` (`etcd-client` di Debian/Ubuntu, `etcd` di RHEL/EPEL).
- **C. Tata Bahasa Sintaks:** `etcdctl [global-flags] <subcommand> [subcommand-flags] [args...]`
- **D. Penjelasan Token demi Token:**
  ``` pesta
  ETCDCTL_API=3 dlldctl \
    --titik akhir=https://10.0.1.11:2379,https://10.0.1.12:2379,https://10.0.1.13:2379 \
    --cacert=/etc/etcd/pki/ca.crt --cert=/etc/etcd/pki/client.crt --key=/etc/etcd/pki/client.key \
    status titik akhir -w tabel
  ```
  - `ETCDCTL_API=3`: Memaksa API gRPC v3 (penting pada distro lama yang menggunakan v2 sebagai default).
  - `--endpoints=...`: Daftar URL `etcd` yang menghadap klien yang dipisahkan koma (semua 3 node jadi `endpoint status` menanyakan masing-masing).
  - `--cacert`, `--cert`, `--key`: Jangkar kepercayaan Mutual TLS (mTLS) dan kredensial identitas klien.
  - `endpoint status`: Menanyakan status Rakit, ukuran DB, dan status kepemimpinan setiap titik akhir.
  - `-w table`: Memformat output sebagai tabel ASCII (`IS LEADER`, `RAFT TERM`, `RAFT INDEX`, `DB SIZE`).
- **E. Analisis Keputusan Rekayasa (Raft Quorum Math & Read Consistency):**
  - **Mengapa ukuran cluster aneh ($3, 5, 7$) dan tidak pernah $4$?**
    Kuorum $Q = \lfloor N/2 \rfloor + 1$ dan toleransi kesalahan $f = N - Q = \lfloor (N-1)/2 \rfloor$:
    - $N = 3 \implies Q = 2, f = 1$ (mentolerir 1 kegagalan).
    - $N = 4 \implies Q = 3, f = 1$ (masih hanya mentoleransi kegagalan **1**, sekaligus meningkatkan latensi penulisan dan probabilitas kegagalan—jauh lebih buruk dari 3!).
    - $N = 5 \implies Q = 3, f = 2$ (menoleransi 2 kegagalan, misalnya 1 pemeliharaan terencana + 1 kerusakan tidak terencana).
  - **`--consistency=l` (Dapat dilinierkan, default) vs. `--consistency=s` (Dapat diserialkan):**
    Gunakan `l` untuk pembacaan yang kritis terhadap kebenaran (pemimpin mengonfirmasi kuorum melalui `ReadIndex`). Gunakan `s` saat membaca status node lokal selama pemadaman kuorum untuk forensik, karena mengetahui bahwa data mungkin sudah basi.
- **F. Semantik Input/Output:** Menerima argumen CLI, `stdin`, dan `ETCDCTL_*` env vars; mengeluarkan `simple`, `table`, atau `json` (kunci/nilai yang dikodekan base64 dalam JSON) ke `stdout`; kesalahan ke `stderr`. Kode keluar: `0` ok, kesalahan API `1`, kesalahan tanda `2`, batas waktu `124`.
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi:**
  ``` pesta
  dlldctl masukkan /laut/kesehatan "ok" && dlldctl dapatkan /laut/kesehatan --konsistensi=l
  ```
- **H. Variasi & Contoh Kontra:**
  - *Variasi:* `etcdctl snapshot save /backup/etcd-$(date +%F).db` (snapshot BoltDB point-in-time yang konsisten).
  - *Contoh tandingan:* Menjalankan `etcdctl` hanya terhadap `127.0.0.1:2379` selama insiden menyembunyikan apakah 2 rekan lainnya dipartisi atau tertinggal di `RAFT INDEX`.
- **SAYA. Verifikasi & Pemecahan Masalah:**
  - `etcdserver: mvcc: database space exceeded` → alarm `NOSPACE` terpicu; jalankan `etcdctl compact <rev>`, `etcdctl defrag`, `etcdctl alarm disarm`.
  - `context deadline exceeded` → Partisi jaringan, firewall terjatuh pada `2379/2380`, atau disk WAL `fsync` kelebihan beban.
- **J. Penemuan & Transfer:** `etcdctl --help`, `etcdctl endpoint --help`.

### 7.2 `redis-cli` — Pedagogi Perintah 10 Bagian Lengkap

- **A. Masalah & Motivasi:** Redis mengucapkan **RESP** (REdis Serialization Protocol) berorientasi garis melalui TCP `6379` (atau TLS). Operator memerlukan CLI untuk memeriksa memori keyspace, mengukur latensi perintah, mengikuti pengalihan Cluster `MOVED`, dan memeriksa offset replikasi tanpa menulis kode klien khusus.
- **B. Identitas Perintah:** `/usr/bin/redis-cli` (`redis-tools` di Debian/Ubuntu; `redis` atau `valkey` di RHEL).
- **C. Tata Bahasa Sintaks:** `redis-cli [options] [cmd [arg [arg ...]]]`
- **D. Penjelasan Token demi Token:**
  ``` pesta
  REDISCLI_AUTH="S3cr3t!" redis-cli -h 10.0.1.20 -p 6379 --tls --cacert /etc/redis/ca.crt --latency -i 1
  ```
  - `REDISCLI_AUTH=...`: Melewati kata sandi melalui variabel lingkungan alih-alih tanda `-a` (hindari kebocoran kredensial di `ps aux`!).
  - `-h 10.0.1.20 -p 6379`: Host dan port target.
  - `--tls --cacert ...`: Mengaktifkan transportasi TLS dan menentukan sertifikat CA.
  - `--latency -i 1`: Terus mengirimkan perintah `PING` setiap 1 detik, mengukur latensi event-loop min/maks/rata-rata (mendeteksi `fork()` CoW terhenti atau skrip Lua lambat).
- **E. Analisis Keputusan Rekayasa (Persistensi & Pengorbanan Penggusuran):**
  - **Cache Ephemeral (`save ""`, `appendonly no`, `maxmemory-policy allkeys-lru`):** Nol disk `fork()` lonjakan latensi CoW; p99 secepat mungkin.
  - **Penyimpanan Tahan Lama (`appendonly yes`, `appendfsync everysec`, `maxmemory-policy noeviction`):** Kehilangan data paling lama 1 detik saat terjadi kerusakan; `noeviction` mengembalikan kesalahan `OOM` alih-alih menjatuhkan kunci secara diam-diam.
- **F. Semantik Input/Output:** TTY Interaktif, argumen CLI, atau `stdin` (`-x` membaca argumen terakhir dari `stdin`; `--pipe` memuat RESP secara massal). Menghasilkan teks yang didekodekan RESP (`--raw` untuk tanpa tanda kutip, `--csv` untuk CSV).
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi:**
  ``` pesta
  replikasi INFO redis-cli
  redis-cli --bigkeys # SCAN non-pemblokiran untuk menemukan memori yang boros
  ```
- **H. Variasi & Contoh Kontra:**
  - *Variasi:* `redis-cli -c -h 10.0.1.20` (`-c` secara otomatis mengikuti pengalihan Cluster `MOVED <slot>`).
  - *Contoh tandingan:* Menjalankan `KEYS *` dalam produksi—memblokir loop peristiwa Redis thread tunggal selama beberapa detik pada jutaan kunci. Selalu gunakan `--scan --pattern '...'` atau `SCAN`.
- **SAYA. Verifikasi & Pemecahan Masalah:**
  - `MISCONF Redis is configured to save RDB snapshots...` → Disk penuh atau `stop-writes-on-bgsave-error yes` terpicu.
  - `MOVED <slot> <ip:port>` → Kunci Cluster Redis milik pecahan lain; lulus `-c`.
- **J. Penemuan & Transfer:** `redis-cli --help`, `man redis-cli`, `HELP @generic` interaktif.

---

### Referensi Singkat (Ringkasan 13 Dimensi)
- **`etcdctl`:** `/usr/bin/etcdctl` (`etcd-client`/`etcd`); `etcdctl [global] <subcmd>`; `--endpoints`, `--cacert/--cert/--key`, `-w table|json`, `--consistency=l|s`; `ETCDCTL_API=3`; keluar dari `0` oke, API `1` salah, batas waktu `124` habis; `etcdctl --help`.
- **`consul`:** `/usr/bin/consul` (repo HashiCorp); `consul <subcmd> [opts]`; `-http-addr`, `-token`, `-format=json`, `-stale`; `CONSUL_HTTP_ADDR`/`CONSUL_HTTP_TOKEN`; `consul members`, `consul operator raft list-peers`; `consul --help`.
- **`redis-cli`:** `/usr/bin/redis-cli` (`redis-tools`/`redis`); `redis-cli [opts] [cmd]`; `-h`, `-p`, `REDISCLI_AUTH`, `--tls`, `-c`, `--scan`, `--latency`, `--bigkeys`; `man redis-cli`.

---

## 8. Bahasa Konfigurasi

### 8.1 `etcd.conf.yml` (Tingkat Karakter & Analisis Semantik)
- **Parser:** Buka `sigs.k8s.io/yaml` (YAML 1.2), baca saat startup melalui `--config-file=/etc/etcd/etcd.conf.yml`.
- **Peraturan Tingkat Karakter:**
  - **Indentasi:** Indentasi ASCII 2 spasi (tanpa tab `\t`).
  - **Nilai-Kunci & Kutipan:** `key: value` (spasi setelah `:` diperlukan). URL dan string cluster yang dipisahkan koma harus berupa `'...'` dengan tanda kutip tunggal (misalnya `'node1=https://10.0.1.11:2380,node2=https://10.0.1.12:2380'`) untuk mencegah parser YAML salah menafsirkan titik dua atau karakter khusus.
  - **Peta Bersarang:** Kunci anak indentasi `client-transport-security:` dan `peer-transport-security:` (`cert-file`, `key-file`, `client-cert-auth`, `trusted-ca-file`) sebanyak 2 spasi.
  - **Jenis Numerik:** `quota-backend-bytes: 8589934592` (byte bilangan bulat mentah, **bukan** `"8GB"`).
- **Aturan Semantik (Prioritas & Topologi):**
  - **Keunikan Prioritas:** Saat `--config-file` diteruskan, `etcd` **mengabaikan semua tanda CLI dan variabel lingkungan `ETCD_*`** dan mendukung file YAML.
  - **Cluster Bootstrap:** `initial-cluster-state: 'new'` hanya digunakan pada pembuatan cluster awal; bergabung dengan cluster yang ada menggunakan `'existing'`. `initial-cluster-token` mencegah kontaminasi lintas klaster yang tidak disengaja.
  - **Gagal-Tutup:** YAML tidak valid, kunci TLS tidak terbaca, atau `cluster ID mismatch` langsung membatalkan startup. Tidak ada hot-reload keanggotaan; gunakan `etcdctl member add/remove`.

```yaml
name: 'node1'
data-dir: '/var/lib/etcd'
listen-peer-urls: 'https://10.0.1.11:2380'
listen-client-urls: 'https://10.0.1.11:2379,https://127.0.0.1:2379'
initial-advertise-peer-urls: 'https://10.0.1.11:2380'
advertise-client-urls: 'https://10.0.1.11:2379'
initial-cluster: 'node1=https://10.0.1.11:2380,node2=https://10.0.1.12:2380,node3=https://10.0.1.13:2380'
initial-cluster-token: 'sea-etcd-cluster-01'
initial-cluster-state: 'new'
heartbeat-interval: 100           # ms; leader heartbeat period
election-timeout: 1000            # ms; must be >= 5-10x heartbeat-interval
quota-backend-bytes: 8589934592   # 8 GiB BoltDB limit (raw integer bytes)
client-transport-security:
  cert-file: '/etc/etcd/pki/server.crt'
  key-file: '/etc/etcd/pki/server.key'
  client-cert-auth: true
  trusted-ca-file: '/etc/etcd/pki/ca.crt'
peer-transport-security:
  cert-file: '/etc/etcd/pki/peer.crt'
  key-file: '/etc/etcd/pki/peer.key'
  client-cert-auth: true
  trusted-ca-file: '/etc/etcd/pki/ca.crt'
```


### 8.2 `redis.conf` (Tingkat Karakter & Analisis Semantik)
- **Parser:** Tokenizer C berorientasi garis khusus yang dibaca oleh `redis-server` saat startup.
- **Peraturan Tingkat Karakter:**
  - **Sintaks:** `directive arg1 arg2 ...` dipisahkan dengan spasi ASCII (tanpa `=` atau `:`).
  - **Komentar:** `#` di awal baris (atau setelah spasi).
  - **Mengutip:** Kutipan `"..."` ganda atau `'...'` tunggal untuk argumen yang berisi spasi atau string kosong (`save ""` menonaktifkan snapshot RDB).
  - **Unit Memori:** Sufiks yang tidak peka huruf besar-kecil—**`k`/`m`/`g` = pangkat 1000**, sedangkan **`kb`/`mb`/`gb` = pangkat 1024** (`1gb` = $1{,}073{,}741{,}824$ byte).
- **Aturan Semantik:**
  - **Cakupan Global Datar:** Petunjuk dievaluasi dari atas ke bawah; **kejadian terakhir menang**. `include /etc/redis/local.conf` menyisipkan penggantian modular pada posisi garis yang tepat.
  - **Mutasi Runtime:** Perubahan yang dilakukan melalui `CONFIG SET <param> <val>` langsung berlaku di RAM; menjalankan `CONFIG REWRITE` secara atom memperbarui `redis.conf` pada disk tanpa kehilangan komentar.

```text
# /etc/redis/redis.conf
bind 127.0.0.1 10.0.1.20          # Space-separated bind addresses
port 6379
protected-mode yes

maxmemory 2gb                     # 2 * 1024^3 bytes
maxmemory-policy allkeys-lru      # Evict LRU keys when maxmemory is reached

save ""                           # Empty string disables RDB snapshots
appendonly yes                    # Enable AOF durability
appendfsync everysec              # fsync() once per second (1s max loss)

# Per-app ACL (Redis 6+)
user default off                  # Disable unauthenticated default user
user app1 on >S3cr3tPass ~app1:* +@read +@write -@dangerous
```


### 8.3 Konfigurasi Konsul (HCL/JSON)
- **Parser:** `consul agent -config-dir=/etc/consul.d/` memuat file `.hcl` dan `.json` dalam urutan leksikografis (file selanjutnya menggantikan kunci skalar sebelumnya).
- **Validasi:** `consul validate /etc/consul.d/` sebelum memulai atau menjalankan `consul reload` (`SIGHUP`).

---

## 9. Instalasi dan Implementasi

### Penerapan Manual Klaster Konsensus 3-Node `etcd`
Selalu terapkan secara manual terlebih dahulu untuk memahami jalur, kepemilikan, PKI, dan integrasi sistem sebelum menggunakan otomatisasi.

1. **Persiapan Sistem (Ketiga Node: `10.0.1.11`, `10.0.1.12`, `10.0.1.13`):**
   - Pastikan sinkronisasi waktu (`chronyd` aktif) dan buka TCP `2379` (klien) dan `2380` (rekan).
   - Buat pengguna dan direktori sistem khusus yang tidak memiliki hak istimewa:
     ``` pesta
     sudo groupadd --sistem dll
     sudo useradd --system --gid dll --home-dir /var/lib/etcd --shell /usr/sbin/nologin dll
     sudo mkdir -p /etc/etcd/pki /var/lib/etcd
     sudo chown -R etcd:etcd /var/lib/etcd
     sudo chmod 700 /var/lib/etcd
     ```

2. **Instal Biner / Paket:**
   - **Debian/Ubuntu:** `sudo apt-get update && sudo apt-get install -y etcd-server etcd-client` (atau instal tarball upstream ke `/usr/local/bin/etcd{,ctl}` untuk v3.5.x terbaru).
   - **RHEL/Rocky:** `sudo dnf install -y epel-release && sudo dnf install -y etcd` (atau tarball hulu).

3. **TLS PKI & Konfigurasi (`/etc/etcd/etcd.conf.yml` di `node1`):**
   Gunakan templat `etcd.conf.yml` dari Bagian 8.1. Pastikan kunci pribadi (`*.key`) adalah `0600` yang dimiliki oleh `etcd:etcd`.

4. **Unit Sistem (`/etc/systemd/system/etcd.service`):**
   ``` ini
   [Satuan]
   Deskripsi=penyimpanan nilai kunci dll
   Setelah=jaringan-online.target
   Ingin=jaringan-online.target

   [Layanan]
   Pengguna=dll
   Grup=dll
   Ketik=beritahu
   ExecStart=/usr/local/bin/etcd --config-file=/etc/etcd/etcd.conf.yml
   Mulai ulang=selalu
   Mulai ulangSec=5 detik
   BatasNOFILE=65536

   [Instal]
   WantedBy=multi-pengguna.target
   ```
   Mulai secara bersamaan di seluruh node: `sudo systemctl daemon-reload && sudo systemctl enable --now etcd`.

### Perbandingan Debian/Ubuntu vs. RHEL-Keluarga
| Aspek | Debian / Ubuntu | RHEL / Rocky / Alma |
| :--- | :--- | :--- |
| **Paket Redis** | `redis-server`, `redis-tools` | `redis` (atau `valkey`) |
| **Jalur Konfigurasi Redis** | `/etc/redis/redis.conf` | `/etc/redis/redis.conf` (EL9) / `/etc/redis.conf` (EL8) |
| **Pengguna Layanan Redis** | `redis` | `redis` |
| **SELinux / AppArmor** | Profil AppArmor opsional | SELinux `enforcing` secara default (`semanage port` diperlukan untuk port non-default) |
| **Firewall** | `ufw` / `nftables` | `firewalld` (`firewall-cmd --add-port=2379-2380/tcp --permanent`) |

---

## 10. Verifikasi

1. **Status Layanan & Soket:**
   ``` pesta
   status sistemctl dlld --tidak ada pager
   ss -tulpn | grep -E '2379|2380'
   ```
   *Diharapkan:* Soket `active (running)` dan `LISTEN` pada `2379` dan `2380`.

2. **Kuorum Klaster & Kesehatan Rakit:**
   ``` pesta
   ETCDCTL_API=3 dlldctl \
     --titik akhir=https://10.0.1.11:2379,https://10.0.1.12:2379,https://10.0.1.13:2379 \
     --cacert=/etc/etcd/pki/ca.crt --cert=/etc/etcd/pki/client.crt --key=/etc/etcd/pki/client.key \
     status titik akhir -w tabel
   ```
   *Diharapkan:* Ketiga titik akhir dapat dijangkau, **tepat satu** `IS LEADER = true`, `RAFT TERM` identik, dan `RAFT INDEX` dalam jarak 0–1 satu sama lain.

3. **Probe Tulis/Baca & Tonton yang Dapat Dilinearisasikan:**
   ``` pesta
   dlldctl masukkan /laut/pemeriksaan kesehatan "ok"
   dlldctl dapatkan /sea/healthcheck --consistency=l
   ```
   *Diharapkan:* `OK` di `put`, `/sea/healthcheck\nok` di `get`.

4. **Indikator Kegagalan:**
   - `IS LEADER = false` di semua node $\rightarrow$ Kuorum hilang atau putaran pemilihan.
   - Kolom `ERRORS` tidak kosong $\rightarrow$ TLS SAN tidak cocok, firewall terjatuh, atau proses terhenti.

---

## 11. Pemecahan masalah

### Metode Diagnostik Rekayasa Terstruktur 10 Langkah
1. **Definisikan gejalanya dengan tepat:** Apakah itu penolakan tulis, pembacaan basi, latensi ekor tinggi ($p_{99}$), atau tidak tersedianya kluster sepenuhnya?
2. **Tetapkan cakupan:** Klien tunggal, node tunggal, atau seluruh cluster/wilayah?
3. **Periksa proses & sumber daya host:** `systemctl status`, `df -h` (disk penuh), `free -m`, `iostat -xz 1` (`await` > 10 md pada disk WAL `etcd` sangat penting).
4. **Verifikasi jangkauan & port jaringan:** `ss -tulpn`, `nc -zv <peer> 2380`, `tcpdump -ni eth0 port 2380`.
5. **Periksa firewall & MAC lokal:** `nft list ruleset` / `firewall-cmd --list-all`, `ausearch -m AVC` (SELinux).
6. **Verifikasi TLS & DNS/Waktu:** `openssl x509 -in server.crt -noout -text` (periksa SAN & kedaluwarsa), `chronyc tracking` (jam miring).
7. **Periksa status konsensus klaster:** `etcdctl endpoint status -w table`, `consul operator raft list-peers`, `redis-cli INFO replication`.
8. **Periksa log terstruktur:** `journalctl -u etcd -n 200 --no-pager` (cari `failed to send out heartbeat on time`, `took too long`, `NOSPACE`).
9. **Isolasi lapisan demi lapisan:** Uji loopback lokal (`127.0.0.1:2379`) vs. IP rekan (`10.0.1.11:2380`) vs. klien-ke-kluster.
10. **Korelasikan metrik & perbaikan:** Perbaiki akar masalah (I/O disk, MTU, split-brain, kuota), lalu verifikasi kuorum dan kelambatan replikasi kembali ke garis dasar.

### Mode Kegagalan Nyata yang Umum
| Modus Kegagalan | Gejala / Tanda Tangan Log | Akar Penyebab | Remediasi |
| :--- | :--- | :--- | :--- |
| **Pertentangan WAL Disk `fsync`** | `etcd`: `apply request took too long`, seringnya pemilihan pemimpin. | HDD/EBS tetangga yang berisik atau aktivitas pertukaran terhenti `fdatasync()`. | Pindahkan `/var/lib/etcd` ke NVMe/SSD khusus; lagu `ionice -c2 -n0`; nonaktifkan pertukaran. |
| **etcd Ruang MVCC Habis** | `etcdserver: mvcc: database space exceeded` (alarm `NOSPACE`). | Sejarah MVCC berkembang melewati `--quota-backend-bytes` (default 2GB) tanpa pemadatan. | `etcdctl compact <rev>`, `etcdctl defrag`, `etcdctl alarm disarm`. |
| **Otak Terpisah dalam Failover yang Naif** | Dua node menulis ke DB/penyimpanan bersama. | Kuorum tidak ada atau token pagar tidak ada selama partisi jaringan. | Menerapkan kuorum rakit node ganjil + token pagar lapisan penyimpanan. |
| **Penyerbuan Cache Redis** | Tiba-tiba DB CPU melonjak 100% saat hot key kedaluwarsa. | Ratusan kesalahan bersamaan pada DB kueri secara bersamaan. | Gunakan kunci mutex/singleflight jika terlewat, masa berlaku awal yang probabilistik, atau basi saat divalidasi ulang. |
| **Ledakan Keterlambatan Konsumen Kafka** | Ketertinggalan kelompok konsumen terus meningkat; penyeimbangan kembali yang sering. | `max.poll.interval.ms` terlampaui selama pemrosesan batch yang lambat, memicu penyeimbangan kembali yang menghentikan dunia. | Tingkatkan `max.poll.interval.ms`, kurangi `max.poll.records`, atau pisahkan pekerjaan berat menjadi pekerja asinkron. |

---

## 12. Keamanan

1. **Enkripsi Transportasi & mTLS:**
   - Enkripsi lalu lintas klien-ke-server (`2379`) dan peer-to-peer (`2380`) dengan TLS 1.3/1.2.
   - Terapkan **mTLS** (`client-cert-auth: true`) dengan CA berbeda atau pemeriksaan SAN/EKU yang ketat sehingga sertifikat klien yang disusupi tidak dapat meniru rekan Raft.
2. **Otentikasi & RBAC:**
   - Aktifkan `etcd` RBAC (`etcdctl auth enable`) atau Konsul ACL (`acl { enabled = true, default_policy = "deny" }`) dengan awalan/aturan layanan dengan hak istimewa paling rendah.
   - Di Redis 6+, ganti `requirepass` bersama dengan **Redis ACLs** (`ACL SETUSER app1 on >secret ~app1:* +@read +@write -@dangerous`) per aplikasi. Nonaktifkan/ganti nama `FLUSHALL`, `CONFIG`, `DEBUG` untuk klien yang tidak tepercaya.
3. **Rahasia & Enkripsi Saat Diamankan:**
   - `etcd` menyimpan Rahasia Kubernetes dalam teks biasa BoltDB kecuali **enkripsi saat istirahat** (`EncryptionConfiguration` KMS/AES-CBC/AES-GCM) diaktifkan di lapisan server API.
   - Lindungi snapshot `/var/lib/etcd`, `/etc/etcd/pki/*.key`, dan Redis RDB/AOF dengan izin `0600`/`0700`.
4. **Segmentasi Jaringan:**
   - Jangan pernah mengekspos `2379/2380` (etcd), `6379` (Redis), atau `9092` (Kafka) ke internet publik. Ikat ke VLAN manajemen/kluster pribadi dan terapkan aturan firewall host.

---

## 13. Rekayasa Lanjutan

### Penyetelan Performa & Batas Penskalaan
- **Latensi Konsensus vs. Ukuran Kuorum:** Cluster Raft dengan 3 node mentolerir 1 kegagalan; cluster 5-node mentolerir 2 kegagalan; cluster 7-node jarang meningkatkan ketersediaan untuk membenarkan fan-out `AppendEntries` dan overhead jaringan/CPU yang lebih tinggi.
- **Detak Jantung & Penyetelan Pemilihan (`etcd`):** `heartbeat-interval=100ms` default, `election-timeout=1000ms`. Di seluruh tautan WAN/multi-AZ dengan RTT 30 md, tingkatkan `heartbeat-interval=250` dan `election-timeout=2500` (aturan praktisnya: `election-timeout >= 10 * RTT`, `heartbeat-interval <= election-timeout / 10`).
- **Pengorbanan Memori & Persistensi Redis:**
  - `RDB`: Snapshot point-in-time yang ringkas melalui `fork()`, restart cepat, potensi kehilangan data di antara snapshot.
  - `AOF` (`appendfsync everysec`): Kehilangan data paling lama 1 detik, jejak disk lebih besar, penulisan ulang latar belakang (`BGREWRITEAOF`).
  - Nonaktifkan persistensi sepenuhnya untuk cache sementara murni guna menghilangkan lonjakan latensi Kontrak Karya `fork()`.
- **Throughput Kafka:** Skalakan secara horizontal dengan meningkatkan **jumlah partisi** (unit paralelisme untuk konsumen). Gunakan `acks=all` + `min.insync.replicas=2` + `replication.factor=3` untuk ketahanan tanpa kehilangan data, perdagangan latensi tulis ~1–3ms demi keamanan.

---

## 14. Laboratorium

### Lab L1-A: Konsensus 3-Node `etcd`, Kehilangan Kuorum, dan Injeksi Kesalahan

1. **Tujuan Pembelajaran:** Menerapkan kluster `etcd` 3-node, mengamati pemilihan pemimpin rakit dan pembacaan yang dapat dilinearisasi, serta mendiagnosis hilangnya dan pemulihan kuorum melalui injeksi kesalahan yang disengaja.
2. **Pengetahuan yang Diperlukan:** Jaringan Linux (`ss`, `ip`, `nft`), `systemd`, dasar-dasar TLS, dasar-dasar Raft.
3. **Lingkungan yang Diperlukan:** 3 VM atau container Linux (`node1`, `node2`, `node3`) pada subnet pribadi bersama (`10.0.1.0/24`).
4. **Topologi:**
   ```teks
   [Klien] ---> (10.0.1.11:2379) node1 [Rakit] <---> node2 (10.0.1.12:2380)
                                    ^ ^
                                    +---> simpul3 <------+
                                       (10.0.1.13:2380)
   ```
5. **Rencana Pengalamatan & Penamaan:**
   - `node1`: `10.0.1.11` | `node2`: `10.0.1.12` | `node3`: `10.0.1.13`
6. **Kondisi Awal:** Node Debian 12 atau Rocky 9 baru, `chronyd` disinkronkan, firewall mengizinkan `2379-2380/tcp`.
7. **Tugas:**
   - Langkah 1: Konfigurasikan dan mulai `etcd` pada ketiga node per Bagian 9.
   - Langkah 2: Verifikasi kesehatan klaster dan identifikasi pemimpin Rakit saat ini.
   - Langkah 3: Tulis kunci `/lab/state` = `"v1"` dan mulai jam tangan (`etcdctl watch /lab/ --prefix`).
   - Langkah 4: Jalankan Injeksi Kesalahan 1 dan 2 di bawah, amati perilaku di setiap tahap.
8. **Perilaku yang Diharapkan:**
   - Cluster memilih 1 pemimpin di Term 2+.
   - Kehilangan 1 pengikut atau pemimpin (dengan 2 node tersisa) memicu pemilihan ulang dalam `election-timeout` (~1 detik); menulis/membaca terus berhasil.
   - Kehilangan 2 node (meninggalkan 1 dari 3) melanggar kuorum mayoritas ($1 < 2$); penulisan dan pembacaan yang dapat dilinearisasikan gagal/waktu habis, sedangkan pembacaan yang dapat diserialkan (`--consistency=s`) masih mengembalikan keadaan lokal.
9. **Perintah Verifikasi & Hasil yang Diharapkan:**
   ``` pesta
   etcdctl --endpoints=10.0.1.11:2379,10.0.1.12:2379,10.0.1.13:2379 status titik akhir -w tabel
   # Diharapkan: 3 baris, 1 dengan IS LEADER=true
   ```
10. **Skenario Kegagalan (Injeksi Kesalahan):**
    - **Kesalahan 1 (Leader Crash):** Identifikasi pemimpin dan jalankan `sudo systemctl stop etcd` di atasnya. Amati waktu pemilihan ulang dan verifikasi `etcdctl put /lab/state "v2"` berhasil pada 2 node yang tersisa.
    - **Kesalahan 2 (Kehilangan Kuorum melalui Partisi Jaringan):** Pada `node2`, hilangkan lalu lintas rekan menggunakan `nftables` (`sudo nft add rule inet filter input tcp dport 2380 drop`). Sekarang hanya 1 node yang dapat dijangkau. Coba `etcdctl put /lab/state "v3"` dan `etcdctl get /lab/state --consistency=s`.
11. **Panduan Mengatasi Masalah Sistematis:**
    - Centang `systemctl status etcd` pada setiap node.
    - Jalankan `ss -tnp | grep 2380` untuk memverifikasi koneksi rekan TCP.
    - Periksa `journalctl -u etcd -n 50` untuk `raft.node: lost leader` atau `connection refused`.
    - Periksa `sudo nft list ruleset` untuk mengisolasi drop paket yang disuntikkan.
12. **Pembersihan dan Pemulihan:**
    - Hapus aturan drop `nft` (`sudo nft flush table inet filter` atau hapus pegangan tertentu) dan `sudo systemctl start etcd` pada node yang dihentikan. Konfirmasikan ketiga node bergabung kembali dengan `RAFT TERM` dan `RAFT INDEX` yang sama.
13. **Eksperimen Lebih Lanjut:**
    - Melambatkan I/O disk secara artifisial pada pemimpin menggunakan pelambatan `tc` atau `cgroups` `blkio` dan amati peringatan `heartbeat` di `journalctl`.

---

## 15. Penilaian

| Tingkat | Fokus | Tugas Penilaian/Soal |
| :--- | :--- | :--- |
| **Tingkat 1 (Dasar)** | Konsep & Kosakata | Jelaskan mengapa cluster `etcd` atau Raft memerlukan $2f+1$ node (angka ganjil seperti 3 atau 5) daripada 2 atau 4 node. |
| **Tingkat 2 (Operasional)** | CLI & Inspeksi | Mengingat cluster `etcd` 3-node, gunakan `etcdctl` untuk mengidentifikasi pemimpin saat ini, memeriksa ukuran DB, dan memverifikasi apakah sebuah node tertinggal dalam indeks Raft. |
| **Tingkat 3 (Implementasi)** | Konfigurasi & Penerapan | Konfigurasikan instans Redis dengan persistensi AOF (`everysec`), pengguna ACL yang dibatasi untuk kunci `app:*`, dan `maxmemory-policy allkeys-lru`. |
| **Tingkat 4 (Diagnostik)** | Pemecahan Masalah | Grup konsumen Kafka berhenti membuat kemajuan dan berulang kali mencatat loop `CommitFailedException` / penyeimbangan ulang. Diagnosis akar permasalahan menggunakan metrik konsumen dan konfigurasi broker. |
| **Level 5 (Arsitektur)** | Desain Pengorbanan | Rancang alur kerja pemrosesan pesanan yang mencakup layanan mikro Pembayaran, Inventaris, dan Pengiriman tanpa 2PC. Benarkan pilihan Anda atas Saga + Kotak Keluar Transaksional, kunci idempotensi, dan klasifikasi PACELC. |

---

## 16. Referensi

1. Lamport, L. (1978). *Waktu, Jam, dan Urutan Peristiwa dalam Sistem Terdistribusi*. Komunikasi ACM, 21(7), 558–565.
2. Lamport, L., Shostak, R., & Pease, M. (1982). *Masalah Jenderal Bizantium*. ACM TOPLAS, 4(3), 382–401.
3. Fischer, MJ, Lynch, NA, & ​​Paterson, MS (1985). *Ketidakmungkinan Konsensus Terdistribusi dengan Satu Proses yang Salah*. Jurnal ACM, 32(2), 374–382.
4. Lamport, L. (2001). *Paxos Menjadi Sederhana*. Berita ACM SIGACT, 32(4), 18–25.
5. Ongaro, D., & Ousterhout, J. (2014). *Mencari Algoritma Konsensus yang Dapat Dipahami*. Konferensi Teknis Tahunan USENIX (ATC '14), 305–320.
6. Bir, E. (2012). *CAP Dua Belas Tahun Kemudian: Bagaimana "Aturan" Berubah*. Komputer IEEE, 45(2), 23–29.
7.Gilbert, S., & Lynch, N. (2002). *Dugaan Brewer dan Kelayakan Layanan Web yang Konsisten, Tersedia, dan Toleran terhadap Partisi*. Berita ACM SIGACT, 33(2), 51–59.
8. Abadi, DJ (2012). *Konsistensi Pengorbanan dalam Desain Sistem Basis Data Terdistribusi Modern: CAP hanyalah Bagian dari Cerita*. Komputer IEEE, 45(2), 37–42.
9. Vogels, W. (2009). *Akhirnya Konsisten*. Komunikasi ACM, 52(1), 40–44.
10. DeCandia, G., dkk. (2007). *Dynamo: Toko Nilai Kunci Amazon yang Sangat Tersedia*. ACM SOSP '07, 205–220.
11. Kreps, J., Narkhede, N., & Rao, J. (2011). *Kafka: Sistem Pesan Terdistribusi untuk Pemrosesan Log*. NetDB '11.
12. Kleppmann, M. (2017). *Merancang Aplikasi Intensif Data*. O'Reilly Media.
13. Dokumentasi Resmi: [Dokumentasi dll](https://etcd.io/docs/), [Dokumentasi Konsul HashiCorp](https://developer.hashicorp.com/consul/docs), [Dokumentasi Redis](https://redis.io/docs/), [Dokumentasi Apache Kafka](https://kafka.apache.org/documentation/).
14. Linux `man-pages`: `fsync(2)`, `fdatasync(2)`, `sendfile(2)`, `epoll_wait(2)`, `clock_gettime(2)`.
