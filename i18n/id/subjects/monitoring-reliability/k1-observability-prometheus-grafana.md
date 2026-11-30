---
i18n:
  source: subjects/monitoring-reliability/k1-observability-prometheus-grafana.md
  source_hash: 32370be094c1
  status: translated
---

# K1: Observabilitas, Prometheus, Grafana, dan Logging Terpusat

> **Domain:** K — Pemantauan, Observabilitas, dan Keandalan  
> **Kode Mata Pelajaran:** K1  
> **Prasyarat:** Dasar-dasar Proses & Kernel Linux, Jaringan (TCP/IP, HTTP, TLS), Manajemen Layanan `systemd`

---

## 1. Pendahuluan dan Definisi Masalah

### Masalah Kebutaan pada Sistem Terdistribusi
Dalam program proses tunggal pada satu host, kegagalan biasanya total dan jelas: proses keluar dengan status bukan nol, menulis jejak tumpukan ke `stderr`, atau menyebabkan kepanikan kernel. Dalam sistem terdistribusi, kegagalan bersifat **sebagian, asinkron, dan muncul**. Arsitektur layanan mikro dapat menunjukkan lonjakan latensi checkout p99 sebesar 400% sementara pemanfaatan CPU berada pada angka 18%, penggunaan memori tetap, dan setiap pemeriksaan kesehatan mengembalikan `HTTP 200 OK`. Penyebabnya mencakup amplifikasi latensi ekor di seluruh RPC fan-out, satu penyewa tetangga yang bising menghabiskan kumpulan koneksi, simpanan antrian yang senyap, kemiringan jam, atau badai percobaan ulang yang berjenjang.

Tanpa telemetri sistematis, operator terpaksa melakukan "operasi tebak-tebakan"—memulai ulang pod atau VM secara membabi buta tanpa mengetahui *apa* yang gagal, *di mana* latensi terakumulasi, atau *mengapa* pemadaman terjadi. Rekayasa observasi menggantikan dugaan dengan pengujian hipotesis empiris dan berbasis bukti.

### Pemantauan vs. Observabilitas
Kesalahpahaman yang umum terjadi adalah bahwa "observabilitas" hanyalah sebuah perubahan citra pemasaran menjadi "pemantauan". Pada kenyataannya, mereka menjawab pertanyaan operasional yang berbeda secara mendasar:

| Dimensi | Pemantauan Tradisional | Observabilitas |
| :--- | :--- | :--- |
| **Pertanyaan Inti** | “Apakah sistemnya sehat?” (*Diketahui-tidak diketahui*) | “Mengapa sistem berperilaku seperti ini?” (*Tidak diketahui-tidak diketahui*) |
| **Model Data** | Metrik pra-agregat, pemeriksaan ambang batas statis (`CPU > 90%`) | Peristiwa terstruktur berkardinalitas tinggi, jejak terdistribusi, log, dan metrik |
| **Mode Kegagalan** | Ambang batas tidak mencapai kegagalan baru (misalnya, 1 penyewa kehabisan waktu sementara rata-rata global sehat) | Pemotongan/potong sewenang-wenang oleh `user_id`, `az`, `pod`, `build_sha`, `tenant_tier` |
| **Pendekatan** | **Kotak hitam** (probe HTTP/TCP/ICMP eksternal) + pemeriksaan sumber daya host | **Kotak putih** (internal aplikasi yang diinstrumentasi) + probe kotak hitam |
| **Keluaran** | Peringatan biner (`OK` / `CRIT`) dan dasbor statis | Pengujian hipotesis berulang dan isolasi akar penyebab tanpa penerapan ulang |

**Mengapa keduanya diperlukan:** Pemantauan memberi tahu Anda *saat* suatu sistem melanggar tujuan tingkat layanan (deteksi gejala—membangunkan teknisi yang bertugas). Observabilitas memberi Anda resolusi diagnostik untuk menjelaskan *mengapa* hal itu terjadi tanpa mengirimkan kode debug baru selama insiden aktif.

### Motivasi dan Alternatif Sejarah
Pemantauan Unix awal mengandalkan polling penghitung `/proc` lokal (`sar`, `vmstat`, `iostat`) dan pengiriman log teks tidak terstruktur melalui UDP (`syslog`). Sistem Manajemen Jaringan Perusahaan (Nagios, Icinga, Zabbix) memperkenalkan skrip pemeriksaan terjadwal dan polling SNMP. Model tersebut tidak berfungsi di era cloud-native: ketika container dan VM penskalaan otomatis hidup selama beberapa menit, inventaris host statis terus-menerus berubah dan menghasilkan peringatan positif palsu.

Tumpukan cloud-native modern berkumpul pada tiga jalur telemetri khusus:
- **Metrik:** Prometheus (TSDB berbasis tarik), VictoriaMetrics, Thanos/Grafana Mimir, InfluxDB.
- **Log:** `rsyslog` / `syslog-ng` (OS/jaringan), Fluent Bit / Vector (pengirim), Grafana Loki, OpenSearch/Elasticsearch.
- **Jejak:** SDK dan Kolektor OpenTelemetry (OTel), Jaeger, Grafana Tempo.

---

## 2. Sejarah dan Terminologi

### Evolusi
- **1980an–2001:** BSD `syslog` muncul secara informal dan kemudian didokumentasikan dalam **RFC 3164** (2001) dan distandarisasi dengan data terstruktur dan stempel waktu ISO-8601 di **RFC 5424** (2009).
- **2012:** Insinyur SoundCloud menciptakan **Prometheus**, terinspirasi oleh **Borgmon** internal Google—yang memelopori pemantauan rangkaian waktu white-box dengan bahasa kueri fungsional (PromQL) dan penemuan layanan dinamis. Prometheus bergabung dengan CNCF pada tahun 2016 sebagai proyek kelulusan kedua.
- **2014:** **Grafana** merupakan cabang dari Kibana 3 untuk memberikan visualisasi deret waktu terpadu di seluruh Graphite, InfluxDB, dan Prometheus.
- **2018:** **Grafana Loki** memperkenalkan "Prometheus untuk log"—hanya mengindeks label metadata aliran daripada isi log teks lengkap, sehingga memangkas biaya penyimpanan dan RAM berdasarkan urutan besarnya.
- **2019:** OpenTracing dan OpenCensus digabungkan menjadi **OpenTelemetry (OTel)** di bawah CNCF untuk menstandardisasi pembuatan vendor-netral dan propagasi konteks untuk metrik, log, dan jejak.

### Arsitektur Observabilitas dan Primitif Telemetri
Merancang arsitektur terdistribusi yang andal menuntut pemahaman mendalam tentang bagaimana pipeline telemetri modern memproses status sistem:
- **Aliran Telemetri**: Pembuatan, pengumpulan, dan agregasi indikator kesehatan sistem otomatis di tiga modalitas inti: agregat numerik (`metrics`), rekaman peristiwa kontekstual diskrit (`logs`), dan grafik eksekusi kausal lintas layanan terdistribusi (`traces`).
- **Arsitektur Data Deret Waktu (Time Series)**: Aliran terurut dari pasangan sampel `(timestamp_ms, float64_value)`. Di Prometheus, setiap deret waktu individual diidentifikasi secara unik oleh kunci komposit yang tidak dapat diubah yang terdiri dari nama metrik dan kumpulan dimensi nilai kunci (`http_requests_total{method="GET",status="500"}`).
- **Kardinalitas Deret dan Ledakan Indeks**: Kardinalitas mewakili jumlah total deret waktu aktif unik yang disimpan di dalam Time Series Database (`TSDB`). Menambahkan dimensi berentropi tinggi (seperti `user_id`, alamat IP mentah, atau parameter URL tanpa batas) memicu ledakan eksponensial pada indeks terbalik memori, yang menyebabkan crash out-of-memory fatal.
- **Format Eksposisi dan Tarikan Scraping**: Muatan HTTP standar (seperti format teks OpenMetrics) yang diekspos pada endpoint `/metrics` aplikasi. Prometheus menarik metrik ini via scrape HTTP `GET` reguler, mengendalikan frekuensi pengumpulan secara terpusat daripada membebani backend dengan badai push.
- **Eksportir Telemetri**: Daemon penerjemah atau sidecar yang dibangun khusus (seperti `node_exporter`, `blackbox_exporter`, atau `mysqld_exporter`) yang menanyakan antarmuka OS yang mendasarinya (`/proc`, `/sys`) atau tabel status sistem kepemilikan dan mengeksposnya dalam format scraping standar Prometheus.
- **Pencegahan Kelelahan Peringatan (Alert Fatigue)**: Penurunan operasional yang terjadi ketika teknisi on-call dibombardir oleh peringatan yang tidak dapat ditindaklanjuti, berfluktuasi, atau berisik. Pemantauan yang tangguh menggeser fokus dari ambang batas tingkat gejala ke Service Level Objectives yang berdampak pada pengguna.
- **Tingkat Pembakaran Anggaran Kesalahan (Error Budget Burn Rate)**: Kecepatan konsumsi matematis dari anggaran kesalahan relatif terhadap jendela geser SLO yang ditentukan. Tingkat pembakaran `1.0` menghabiskan tepat 100% dari anggaran kesalahan yang dialokasikan selama jendela kepatuhan (misalnya, 30 hari), memungkinkan algoritma peringatan multi-jendela multi-tingkat-pembakaran.

---

## 3. Dasar-dasar

### Tiga Pilar Observabilitas
Untuk memahami anomali produksi apa pun, Anda harus mengetahui pilar telemetri mana yang harus dicapai—dan apa yang *tidak dapat* disampaikan oleh setiap pilar kepada Anda:

1. **Metrik (Pengukuran Numerik Agregat):**
   Sampel nomor overhead tetap yang ringkas diambil sampelnya dari waktu ke waktu. Metrik murah untuk disimpan dan cepat untuk mengingatkan, namun metrik tersebut **kehilangan konteks per permintaan** (Anda tahu *bahwa* 5% permintaan gagal, bukan *yang* `user_id` gagal).
   - **Penghitung:** Nilai kumulatif yang meningkat secara monoton (mis., `http_requests_total`). Reset ke `0` hanya pada proses restart. Jangan pernah membuat grafik penghitung mentah; selalu bungkus dengan `rate()` atau `increase()`.
   - **Pengukur:** Pengukuran titik waktu yang dapat bergerak ke atas atau ke bawah (misalnya, `node_memory_MemAvailable_bytes`, `go_goroutines`, kedalaman antrean).
   - **Histogram:** Pengamatan dalam kelompok sisi klien yang memperlihatkan penghitung `_bucket{le="..."}` kumulatif, `_sum`, dan `_count`. Karena bucket adalah penghitung kumulatif, histogram dapat **digabungkan di seluruh instance** menggunakan `sum(rate(...))` sebelum menghitung kuantil dengan `histogram_quantile()`.
   - **Ringkasan:** Kuantil yang telah dihitung sebelumnya di sisi klien (`quantile="0.99"`). **Tidak dapat digabungkan ke seluruh instance** (Anda tidak dapat menghitung rata-rata dua p99 secara matematis). Lebih memilih histogram (atau Prometheus Native Histograms) dalam layanan terdistribusi.

2. **Log (Peristiwa dengan Stempel Waktu Terpisah):**
   Catatan kejadian yang tidak dapat diubah. Log teks tidak terstruktur memerlukan ekspresi reguler yang rapuh pada waktu kueri; **log terstruktur** (JSON atau `logfmt`) mengeluarkan kolom `key=value` yang diketik dan diurai secara deterministik.

3. **Jejak (Grafik Kausal Cakupan Permintaan):**
   Lacak satu permintaan di seluruh proses, thread, dan batas jaringan.
   - **Trace:** Directed Acyclic Graph (DAG) dari **Spans** yang berbagi `trace_id` 128-bit.
   - **Span:** Operasi berwaktu yang berisi `span_id`, `parent_span_id`, stempel waktu mulai/akhir, atribut nilai kunci, dan status.
   - **Propagasi Konteks:** Meneruskan header W3C `traceparent` HTTP/gRPC (`00-<trace_id>-<parent_span_id>-<flags>`) sehingga layanan hilir melampirkan rentang turunan ke pohon sebab akibat yang sama.

```text
[Client] --(traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01)--> [API Gateway: Span A (0-120ms)]
                                                                                           |
                                                                                           +--> [Auth Service: Span B (5-25ms)]
                                                                                           +--> [Order Service: Span C (26-115ms)]
                                                                                                     |
                                                                                                     +--> [PostgreSQL: Span D (30-110ms)]
```


### Tipe Data PromQL dan Semantik Evaluasi
PromQL mengevaluasi ekspresi pada stempel waktu evaluasi tertentu $t$ dan mengembalikan salah satu dari empat jenis:
- **Vektor Instan:** Kumpulan rangkaian waktu yang berisi satu sampel per rangkaian pada stempel waktu $t$ (misalnya, `http_requests_total{job="api"}`).
- **Vektor Rentang:** Kumpulan rangkaian waktu yang berisi semua sampel pada periode lihat balik $[t - d, t]$ (misalnya, `http_requests_total{job="api"}[5m]`). Vektor rentang tidak dapat dibuat grafiknya secara langsung; mereka harus direduksi menjadi vektor instan dengan fungsi rentang (`rate()`, `increase()`, `avg_over_time()`).
- **Skalar:** Satu bilangan floating-point (misalnya `100`).
- **String:** String literal (jarang digunakan).

### Semantik Matematika `rate()`, `irate()`, dan `histogram_quantile()`

#### 1. `rate(v[d])` vs.`irate(v[d])`
Misalkan penghitung $C$ memiliki sampel $(t_1, v_1), (t_2, v_2), \dots, (t_k, v_k)$ di dalam jendela $[t - d, t]$.
- **Penanganan Counter Reset:** Jika $v_{i} < v_{i-1}$, Prometheus mendeteksi proses dimulai ulang (counter reset) dan menambahkan $v_{i-1}$ ke semua sampel berikutnya sehingga total delta $\Delta v$ tetap positif dan monoton.
- **`rate(v[d])`:** Menghitung laju rata-rata per detik di **seluruh** jendela $d$, lalu **mengekstrapolasi** ke batas jendela jika sampel pertama/terakhir tidak mendarat tepat di $t - d$ dan $t$ (dibatasi pada $1.1 \times$ interval sampel rata-rata untuk menghindari ekstrapolasi liar pada data yang jarang):
  $$\text{rate}(v[d]) = \frac{\Delta v_{\text{adjusted}}}{t_k - t_1} \times \text{extrapolation\_factor}$$
  Karena terintegrasi di seluruh sampel dalam $d$, `rate()` menghaluskan lonjakan sementara dan **wajib untuk mengingatkan aturan**.
- **`irate(v[d])`:** Menggunakan **hanya dua sampel terakhir** $(t_{k-1}, v_{k-1})$ dan $(t_k, v_k)$ di dalam jendela $d$:
  $$\text{irate}(v[d]) = \frac{v_k - v_{k-1} \text{ (reset-adjusted)}}{t_k - t_{k-1}}$$
  `irate()` menangkap ledakan mikro sub-menit untuk grafik diagnostik yang mudah menguap, namun **tidak boleh digunakan dalam peringatan** karena satu jitter gesekan atau lonjakan singkat memicu halaman palsu, dan mengabaikan semuanya sebelum $t_{k-1}$.

#### 2.`histogram_quantile(φ, b)`
Untuk memperkirakan kuantil ke-$\phi$ (mis., $\phi = 0.99$ untuk p99) dari kumpulan histogram kumulatif $B_i$ dengan batas atas $le_i$:
1. Prometheus menemukan keranjang $i$ yang jumlah kumulatifnya melebihi $\phi \times N_{\text{total}}$.
2. Ia melakukan **interpolasi linier** dalam keranjang $[le_{i-1}, le_i]$:
   $$q_\phi \approx le_{i-1} + (le_i - le_{i-1}) \times \frac{\phi \cdot N_{\text{total}} - B_{i-1}}{B_i - B_{i-1}}$$
   *Implikasi:* Akurasi bergantung sepenuhnya pada penempatan keranjang di sekitar ambang batas SLO Anda. Jika latensi p99 Anda adalah `180ms` dan bucket Anda melompat dari `0.1` ke `0.5`, interpolasi linier dapat salah melaporkan p99 hingga > 100 md.

### Kesalahan Anggaran & Nilai Pembakaran Matematika
Mengingat ketersediaan $\text{SLO}$ (mis., $99.9\% = 0.999$) selama jangka waktu kepatuhan $W_{\text{SLO}}$ (biasanya $30\text{ days} = 43{,}200\text{ minutes}$):
- **Anggaran Kesalahan:** $EB = 1 - \text{SLO} = 0.001$ ($0.1\%$, atau $43.2\text{ minutes}$ dari total ketidaktersediaan).
- **Nilai Pembakaran ($BR$):** Rasio tingkat kesalahan yang diamati $e_{\text{obs}}$ dengan tingkat kesalahan berkelanjutan $(1 - \text{SLO})$:
  $$BR = \frac{e_{\text{obs}}}{1 - \text{SLO}}$$
- **Saatnya Kelelahan:**
  $$T_{\text{exhaust}} = \frac{W_{\text{SLO}}}{BR}$$
  Untuk SLO $99.9\%$ 30 hari:
  - Jika $e_{\text{obs}} = 0.1\%$: $BR = \frac{0.001}{0.001} = 1.0 \implies T_{\text{exhaust}} = 30\text{ days}$ (berkelanjutan).
  - Jika $e_{\text{obs}} = 1.44\%$: $BR = \frac{0.0144}{0.001} = 14.4 \implies T_{\text{exhaust}} = \frac{720\text{ h}}{14.4} = 50\text{ hours}$ (menghabiskan $2\%$ dari anggaran 30 hari hanya dalam **1 jam**).

---

## 4. Arsitektur

### Ekosistem Prometheus & Alertmanager
Prometheus menggunakan **model tarik**: server menemukan target melalui Service Discovery (SD), secara berkala mengirimkan permintaan HTTP `GET /metrics`, memasukkan sampel ke dalam Time-Series Database (TSDB) lokalnya, mengevaluasi aturan pencatatan dan peringatan di `evaluation_interval`, dan mendorong peringatan pengaktifan ke Alertmanager.

```mermaid
flowchart LR
    subgraph Targets["Monitored Targets"]
        App["App (/metrics)"]
        Node["node_exporter (:9100)"]
        Blackbox["blackbox_exporter (:9115)"]
    end

    SD["Service Discovery\n(file_sd, k8s, consul)"] --> Prom
    Prom["Prometheus Server\n(Scraper + TSDB + PromQL)"] -->|HTTP GET /metrics| Targets
    Prom -->|POST /api/v2/alerts| AM["Alertmanager\n(Group, Inhibit, Silence, Route)"]
    AM --> Pager["PagerDuty / Slack / Email"]
    Grafana["Grafana\n(Dashboards & Explore)"] -->|PromQL HTTP API| Prom
```


### Arsitektur Logging Terpusat (Syslog + Pengirim + Loki)
Tidak seperti Elasticsearch (yang membuat indeks terbalik teks lengkap pada setiap kata di setiap baris log), **Grafana Loki** hanya mengindeks aliran **label** (`{host="web01", unit="nginx.service"}`) dan menyimpan potongan log terkompresi di penyimpanan objek (S3/GCS/MinIO).

```mermaid
flowchart LR
    Kernel["Kernel / systemd-journald"] -->|/run/systemd/journal/syslog| Rsyslog["rsyslogd\n(RFC 5424 / RainerScript)"]
    AppLog["App Logs (/var/log/*.log)"] --> Shipper["Fluent Bit / Vector"]
    Rsyslog -->|TCP+TLS :6514| Shipper
    Shipper -->|HTTP POST /loki/api/v1/push| Loki["Grafana Loki\n(Distributor -> Ingester -> Object Store)"]
    Grafana["Grafana"] -->|LogQL| Loki
```


---

## 5. Mekanisme Internal

### Mesin Penyimpanan Prometheus TSDB
Prometheus TSDB (v2/v3) dirancang untuk throughput penulisan yang tinggi dari rangkaian waktu tambahan saja sambil menjaga jejak disk tetap kecil:

1. **Head Block (In-Memory + WAL):** Sampel yang masuk ditambahkan secara berurutan ke **Write-Ahead Log (WAL)** (`/var/lib/prometheus/wal/`) untuk pemulihan kerusakan, dan di-buffer di blok **Head** dalam memori yang dapat diubah.
2. **Kompresi Gorila (Cap Waktu Delta-of-Delta + Nilai XOR):**
   Setiap 2 jam, potongan rangkaian yang telah selesai dikompresi menggunakan algoritme **Gorilla** Facebook, yang biasanya mencapai **1,3–1,5 byte per sampel** (turun dari 16 byte yang tidak dikompresi untuk stempel waktu `int64` + nilai `float64`):
   - **Kompresi Stempel Waktu (Delta-of-Delta):**
     Daripada menyimpan stempel waktu milidetik Unix 64-bit $t_n$, TSDB menghitung perbedaan orde kedua:
     $$D = (t_n - t_{n-1}) - (t_{n-1} - t_{n-2})$$
     Karena goresan terjadi secara berkala (misalnya, `15000ms`), $D$ hampir selalu `0` (atau $\pm 1\text{–}2\text{ms}$ jitter):
     - Jika $D = 0$: memancarkan satu bit `0` (**total 1 bit**).
     - Jika $D \in [-63, 64]$: memancarkan `10` + 7-bit bertanda $D$ (**9 bit**).
     - Jika $D \in [-255, 256]$: memancarkan `110` + 9-bit bertanda $D$ (**12 bit**).
     - Jika $D \in [-2047, 2048]$: memancarkan `1110` + 12-bit bertanda $D$ (**16 bit**).
     - Jika tidak: keluarkan nilai `1111` + 64-bit.
     *Contoh yang Berfungsi:* Misalkan `scrape_interval = 15s` dan cap waktu adalah $t_0 = 10000$, $t_1 = 25000$ ($\Delta_1 = 15000$), $t_2 = 40000$ ($\Delta_2 = 15000$), $t_3 = 55002$ ($\Delta_3 = 15002$).
     Untuk $t_2$: $D = 15000 - 15000 = 0 \implies$ disimpan sebagai **`0`** (1 bit).
     Untuk $t_3$: $D = 15002 - 15000 = +2 \in [-63, 64] \implies$ disimpan sebagai **`10` + `0000010`** (9 bit).
   - **Kompresi Nilai (IEEE-754 `float64` XOR):**
     Nilai metrik yang berurutan (terutama pengukur atau penghitung tetap) sering kali berbagi sebagian besar bit awal dan akhir. TSDB menghitung $X = v_n \oplus v_{n-1}$:
     - Jika $X = 0$ (nilai tidak berubah): memancarkan satu bit `0` (**total 1 bit**).
     - Jika $X \ne 0$: memancarkan `1`, lalu periksa apakah bit bukan nol cocok dengan jendela nol di depan/di belakang sampel sebelumnya (`control bit 0` + bit bermakna), atau memancarkan `control bit 1` + 5-bit jumlah nol di depan + 6-bit panjang bit bermakna + bit bermakna itu sendiri.
3. **Pemadatan & Indeks Terbalik:** Blok Head dipindahkan ke disk yang tidak dapat diubah **blok 2 jam** (direktori `ulid/` berisi `chunks/`, `index`, `meta.json`, `tombstones`). **Indeks terbalik** memetakan pasangan label (`job="api"`) ke daftar postingan ID seri yang diurutkan. Pemadatan latar belakang menggabungkan blok 2 jam yang lebih kecil menjadi blok yang lebih besar (hingga batas retensi) untuk mengikat deskriptor file terbuka dan mempercepat rentang kueri.

### Siklus Hidup Scrape & Muat Ulang Konfigurasi Atom
1. Prometheus mem-parsing `prometheus.yml` saat startup.
2. Untuk setiap `scrape_config`, loop gesekan dijalankan setiap `scrape_interval` dengan `scrape_timeout` (tepatnya `<= scrape_interval`).
3. Prometheus menambahkan metrik sintetis per scrape: `up{job="...", instance="..."}` (`1` = berhasil, `0` = gagal), `scrape_duration_seconds`, dan `scrape_samples_scraped`.
4. Pemuatan ulang konfigurasi terjadi tanpa memulai ulang melalui `SIGHUP` (`kill -HUP <pid>`) atau `POST /-/reload` (jika `--web.enable-lifecycle` diaktifkan). Pemuatan ulang bersifat **atomik dan gagal ditutup**: jika konfigurasi baru memiliki kesalahan sintaksis atau semantik, Prometheus mencatat kesalahan tersebut, menambah `prometheus_config_last_reload_successful 0`, dan terus berjalan dengan konfigurasi valid sebelumnya.

### Deduplikasi Alertmanager & Gosip HA
Alertmanager menerima muatan peringatan dari pasangan HA Prometheus (`POST /api/v2/alerts`). Ini menghapus duplikat sidik jari peringatan yang identik, mengelompokkannya berdasarkan label `group_by`, menunggu `group_wait` sebelum mengirimkan notifikasi awal (menggabungkan kegagalan simultan dari satu pemadaman), dan menggunakan **jaringan gosip Daftar Anggota HashiCorp** (port TCP/UDP `9094`) untuk menyinkronkan status log diam dan notifikasi di seluruh replika Alertmanager sehingga pasangan HA tidak melakukan halaman dua kali.

---

## 6. Ketergantungan

| Komponen | Ketergantungan OS/Jaringan/Paket yang Diperlukan | Mengapa Diperlukan |
| :--- | :--- | :--- |
| **Prometheus** | Jam tersinkronisasi (`chrony`/`systemd-timesyncd`), sistem file POSIX lokal dengan IOPS/inode yang memadai, TCP keluar untuk menargetkan port `/metrics`, pengguna sistem `prometheus` | Stempel waktu sampel yang akurat; Blok TSDB WAL & `mmap` memerlukan POSIX `mmap` dan `fsync` yang andal (jangan pernah menggunakan NFS untuk data TSDB); eksekusi dengan hak istimewa paling rendah |
| **node_eksportir** | Akses baca ke `/proc`, `/sys`, `/run/udev` | Mengumpulkan statistik CPU kernel, memori, disk, dan jaringan langsung dari procfs/sysfs |
| **Manajer Peringatan** | HTTPS/SMTP keluar ke penerima; TCP/UDP `9094` antar rekan (jika HA) | Pengiriman pemberitahuan dan gosip negara cluster |
| **Grafana** | SQLite (default) atau PostgreSQL/MySQL; HTTP keluar ke Prometheus/Loki | Dasbor, pengguna, organisasi, dan aturan peringatan yang ada |
| **rsyslog** | `imuxsock` (`/dev/log`) atau `imjournal` (`/run/log/journal`), `libestr`, `libfastjson`, `gnutls`/`openssl` (untuk TLS) | Menyerap log kernel/systemd lokal dan mengenkripsi aliran log yang diteruskan |

---

## 7. Antarmuka Baris Perintah

### Pedagogi Alat Utama: `promtool`

#### A. Masalah & Motivasi
Menyebarkan `prometheus.yml` yang rusak atau aturan peringatan PromQL yang agak tidak valid secara langsung ke produksi akan membuat Prometheus mogok saat startup atau secara diam-diam merusak paging selama pemadaman. Selain itu, mendiagnosis ledakan kardinalitas memerlukan pemeriksaan blok TSDB pada disk tanpa menanyakan server Prometheus yang aktif dan diberi tekanan OOM. `promtool` memecahkan masalah ini dengan menyediakan **validasi offline, pengujian unit, kueri ad-hoc, dan analisis forensik TSDB** dalam satu biner mandiri.

#### B. Identitas Perintah
- **Biner:** `/usr/bin/promtool` (paket distro) atau `/usr/local/bin/promtool` (tarball hulu).
- **Asal:** Proyek Prometheus hulu (ditulis dalam Go, ditautkan secara statis).

#### C. Tata Bahasa Sintaksis

```text
promtool [global-flags] <command> [subcommand] [flags] [arguments...]
```

Kelompok perintah inti: `check config`, `check rules`, `check metrics`, `test rules`, `query instant`, `query range`, `tsdb analyze`, `tsdb dump`.

#### D. Penjelasan Token demi Token dari Perintah Nyata

```bash
promtool check config --lint=all /etc/prometheus/prometheus.yml
```

- `promtool`: Memanggil utilitas Prometheus CLI.
- `check`: Memilih keluarga perintah validasi statis.
- `config`: Menentukan bahwa target adalah file konfigurasi Prometheus utama (juga memvalidasi `rule_files` yang direferensikan secara rekursif!).
- `--lint=all`: Mengaktifkan pemeriksaan linter yang ketat (memperingatkan tentang konfigurasi scrape duplikat, kolom yang tidak digunakan lagi, atau penamaan non-standar).
- `/etc/prometheus/prometheus.yml`: Argumen jalur file posisi untuk diurai dan divalidasi.

```bash
promtool tsdb analyze --extended /var/lib/prometheus
```

- `tsdb analyze`: Memeriksa blok TSDB terbaru pada disk untuk menghitung kardinalitas seri dan distribusi nilai label.
- `--extended`: Mencetak nama metrik kardinalitas tertinggi, nama label, dan pasangan label (penting untuk mengisolasi pelaku OOMKill).
- `/var/lib/prometheus`: Jalur menuju `--storage.tsdb.path`.

#### E. Analisis Keputusan Rekayasa

1. **Tarik (Prometheus Scraping) vs. Dorong (StatsD / Grafit / OTel Push):**
   - *Tarik (`GET /metrics`):* Prometheus mengontrol frekuensi gesekan dan waktu tunggu secara terpusat, secara otomatis mendeteksi target mati (`up == 0`) tanpa daemon detak jantung terpisah, dan menghindari kolektor yang kewalahan selama lonjakan lalu lintas. *Trade-off:* Target di balik NAT/firewall memerlukan titik akhir yang dapat diakses melalui tarikan atau Prometheus Pushgateway (hanya untuk pekerjaan batch yang berumur pendek, tidak pernah untuk layanan yang berjalan lama).
   - *Push:* Berguna untuk fungsi tanpa server sementara atau perangkat edge khusus keluar, namun membuat deteksi target ke bawah lebih sulit (tidak ada data vs. host mati) dan berisiko menyebabkan kelebihan beban pada kolektor.

2. **`rate()` vs.`irate()`:**
   - Gunakan **`rate(metric[4 * scrape_interval])`** (mis., `[1m]` untuk interval gesekan `15s`) untuk **semua aturan peringatan, laju pembakaran SLO, dan dasbor kapasitas**. Ini terintegrasi di seluruh jendela dan tahan terhadap kebisingan gesekan tunggal.
   - Gunakan **`irate(metric[5m])`** **hanya** untuk grafik diagnostik interaktif beresolusi tinggi saat berburu ledakan mikro sub-menit. Jangan pernah memasukkan `irate()` ke dalam aturan peringatan.

#### F. Semantik Input/Output
- **Masukan:** Jalur file (`prometheus.yml`, `rules.yml`, YAML pengujian unit), `stdin` (mis., `curl -s localhost:9100/metrics | promtool check metrics`), atau URL API HTTP (`http://localhost:9090`).
- **Output:** Ringkasan `SUCCESS` / `FAILED` dan statistik TSDB tabel pada `stdout` (atau JSON dengan `--format=json`); kesalahan penguraian YAML/PromQL terstruktur pada `stderr`.
- **Kode Keluar:** `0` = valid/lulus; `1` = kegagalan pernyataan sintaksis, semantik, atau pengujian unit; `2` = penggunaan tanda CLI tidak valid.

#### G. Eksekusi & Pengamatan yang Dapat Direproduksi

```bash
# 1. Validate local exporter exposition format
curl -s http://127.0.0.1:9100/metrics | promtool check metrics

# 2. Run an ad-hoc instant query against a live Prometheus server
promtool query instant http://127.0.0.1:9090 'sum by (job) (up)'
```


#### H. Variasi & Contoh Kontra
- **Bagus:** `promtool test rules /etc/prometheus/tests/alerts_test.yml` — menjalankan pengujian unit offline deterministik terhadap aturan peringatan dengan rangkaian waktu tiruan sebelum digabungkan ke `main`.
- **Counterexample (Anti-pattern):** Menjalankan `systemctl reload prometheus` langsung setelah mengedit `prometheus.yml` tanpa `promtool check config` terlebih dahulu. Meskipun Prometheus gagal ditutup saat memuat ulang, konfigurasi rusak yang tidak divalidasi membuat pemantauan menjadi basi (`prometheus_config_last_reload_successful == 0`).

#### I. Verifikasi & Pemecahan Masalah
- `yaml: unmarshal errors: line 14: field scrape_interval not found in type config.plain` → `scrape_interval` salah indentasi atau ditempatkan di bawah blok YAML yang salah.
- `FAILED: rules/alerts.yml: parse error: unexpected character` → Sintaks PromQL tidak valid di `expr:`.

#### J. Penemuan & Transfer
- `promtool --help`, `promtool check --help`, `promtool tsdb --help`.
- Pemasangan tarball hulu tidak mengirimkan halaman `man`; Paket `prometheus` Debian mengirimkan halaman manual yang dihasilkan (`man promtool`).

---

### `promtool` Referensi Cepat (Ringkasan 13 Dimensi)
1. **Identitas biner:** `/usr/bin/promtool` atau `/usr/local/bin/promtool` (Go biner).
2. **Tujuan:** Validasi offline, pengujian unit, kueri PromQL ad-hoc, dan analisis blok TSDB.
3. **Sintaks:** `promtool [global-flags] <command> [subcommand] [flags] [args...]`
4. **Bendera utama:** `--lint=all`, `--extended` (`tsdb analyze`), `--format=json` (`query`).
5. **Masukan:** YAML/file pengujian, `stdin` (`check metrics`), URL API HTTP.
6. **Keluaran:** `SUCCESS`/`FAILED` atau JSON di `stdout`; mengurai kesalahan pada `stderr`.
7. **Efek samping:** `check`/`test`/`query` bersifat hanya baca; `tsdb create-blocks-from` menulis blok.
8. **Izin:** Tidak memiliki hak istimewa untuk `check`/`test`/`query`; akses baca ke direktori TSDB untuk `tsdb`.
9. **Kode keluar:** Lulus `0`, kegagalan validasi/pengujian `1`, tanda CLI buruk `2`.
10. **Verifikasi:** Jalankan `promtool check config` sebelum setiap `systemctl reload prometheus`.
11. **Diagnosis kesalahan:** Kesalahan unmarshal YAML bernomor baris atau kesalahan parser PromQL.
12. **Penemuan:** `promtool --help`, `man promtool` (Debian).
13. **Catatan Distro:** Debian `apt install prometheus` menginstal LTS lama; RHEL/Rocky menggunakan EPEL atau tarbal hulu. Prometheus v3.0 memperketat validasi label UTF-8.

### Mendukung Alat CLI (Referensi Cepat)
- `amtool`: Manajer Peringatan CLI (`amtool check-config alertmanager.yml`, `amtool alert query`, `amtool config routes test`, `amtool silence add`).
- `rsyslogd -N1`: Memvalidasi sintaksis dan pemuatan modul `/etc/rsyslog.conf` dan `/etc/rsyslog.d/*.conf` tanpa memulai daemon.
- `logger -p local0.err "test message"`: Memasukkan pesan syslog pengujian ke `/dev/log` untuk memverifikasi saluran pipa log.

---

## 8. Bahasa Konfigurasi

### 8.1 `prometheus.yml` (Tingkat Karakter & Analisis Semantik)
- **Pengurai:** Buka `gopkg.in/yaml.v2` / `yaml.v3` (YAML 1.2). Diurai saat startup dan `SIGHUP`/`POST /-/reload`.
- **Peraturan Tingkat Karakter:**
  - **Indentasi:** **Spasi ASCII** (biasanya 2 spasi per level). **Karakter tab (`\t`, `0x09`) adalah ilegal** dalam indentasi YAML dan langsung menyebabkan kegagalan penguraian.
  - **Pembatas Nilai-Kunci:** `:` diikuti oleh setidaknya satu spasi (`scrape_interval: 15s`). Menghilangkan spasi (`scrape_interval:15s`) memperlakukan seluruh token sebagai string skalar.
  - **Item Daftar:** Tanda hubung `-` diikuti dengan spasi (`- targets: [...]`).
  - **Komentar:** `#` (harus diawali dengan spasi atau awal baris).
  - **Quoting & Regex Escaping:** Tanda petik ganda `"..."` menafsirkan pelolosan garis miring terbalik (`"([^:]+):\\d+"` memerlukan `\\` untuk meneruskan `\d` literal ke mesin RE2 Go). Tanda kutip tunggal `'...'` memperlakukan garis miring terbalik secara harfiah (`'([^:]+):\d+'`).
  - **Primitif:** `duration` (`[0-9]+(y|w|d|h|m|s|ms)`), `label_name` (`[a-zA-Z_][a-zA-Z0-9_]*`; awalan `__` dicadangkan untuk meta-label internal yang dihapus setelah pelabelan ulang).
- **Aturan Semantik (Cakupan, Prioritas & Pelabelan Ulang):**
  - `global:` menyetel default (`scrape_interval`, `evaluation_interval`, `scrape_timeout`, `external_labels`). `scrape_configs` per pekerjaan menggantikan `global:`.
  - **`relabel_configs`** jalankan **sebelum** melakukan scraping (memutasi metadata target seperti `__address__` atau `__metrics_path__`, atau menghapus target dengan `action: drop`).
  - **`metric_relabel_configs`** dijalankan **setelah** pengikisan dan **sebelum** penyerapan TSDB (menghilangkan metrik/label berkardinalitas tinggi).
  - **Perilaku Muat Ulang:** Atom dan **penutup gagal**.

```yaml
global:
  scrape_interval: 15s            # Default scrape period for all jobs
  evaluation_interval: 15s        # How often rule_files are evaluated
  scrape_timeout: 10s             # Must be <= scrape_interval

rule_files:
  - /etc/prometheus/rules/*.yml   # Globbing supported; validated by promtool check config

alerting:
  alertmanagers:
    - static_configs:
        - targets: ["127.0.0.1:9093"]

scrape_configs:
  - job_name: "node"
    scrape_interval: 10s          # Overrides global 15s for this job only
    static_configs:
      - targets: ["10.0.1.10:9100", "10.0.1.11:9100"]
    relabel_configs:
      - source_labels: [__address__]
        regex: '([^:]+):\d+'      # Single quotes: \d passed literally to RE2 (implicitly anchored)
        target_label: instance    # Strips :9100 port from instance label
        replacement: "${1}"       # ${1} expands first regex capture group
```


### 8.2 `alertmanager.yml` (Tingkat Karakter & Analisis Semantik)
- **Parser:** YAML 1.2 diurai saat startup dan `SIGHUP` / `POST /-/reload`.
- **Aturan Tingkat Karakter:** Lekukan YAML khusus spasi yang sama ketatnya; pencocokan di `routes:` menggunakan sintaks `key="value"` atau `key=~"regex"` (sintaks daftar `matchers: ['severity="critical"', 'env=~"prod|staging"']` modern menggantikan peta `match`/`match_re` yang tidak digunakan lagi).
- **Aturan Semantik (Warisan Pohon & `continue`):**
  - `route:` mendefinisikan **pohon perutean rekursif**.
  - Turunan `routes:` **mewarisi** `group_by`, `group_wait`, `group_interval`, `repeat_interval`, dan `receiver` dari induknya kecuali secara eksplisit diganti.
  - **Evaluasi Hubungan Pendek:** Secara default (`continue: false`), rute anak pertama yang cocok menghentikan traversal. Menyetel `continue: true` memungkinkan peringatan menyebar ke beberapa rute saudara (misalnya, Slack dan PagerDuty).
  - **`inhibit_rules:`** Menekan peringatan tingkat keparahan yang lebih rendah (`target_matchers`) ketika peringatan tingkat keparahan yang lebih tinggi (`source_matchers`) yang berbagi label `equal:` sudah diaktifkan (misalnya, menekan `HighLatency` jika `InstanceDown` diaktifkan pada hal yang sama `instance`).
  - **Validasi:** `amtool check-config /etc/alertmanager/alertmanager.yml`. Gagal-ditutup saat startup/muat ulang.

```yaml
route:
  receiver: "slack-default"
  group_by: ["alertname", "cluster"]
  group_wait: 30s                 # Wait to batch simultaneous alerts in the same group
  group_interval: 5m              # Wait before sending updates for new alerts in an active group
  repeat_interval: 4h             # Re-notify if alert remains firing
  routes:
    - matchers:
        - 'severity="page"'
      receiver: "pagerduty-oncall"
      continue: true              # Also fall through to subsequent sibling routes if needed

inhibit_rules:
  - source_matchers: ['alertname="InstanceDown"']
    target_matchers: ['severity="warning"']
    equal: ["instance"]
```


### 8.3 `rsyslog.conf` — RainerScript (Tingkat Karakter & Analisis Semantik)
- **Parser:** Pembacaan lexer/parser `rsyslogd` khusus `/etc/rsyslog.conf` dan `/etc/rsyslog.d/*.conf` saat startup.
- **Peraturan Tingkat Karakter:**
  - **Tiga Sintaks Historis:** `sysklogd` lama (`facility.severity /var/log/file`), `$Directives` lama (`$ModLoad imuxsock`), dan **RainerScript** modern (`module(...)`, `input(...)`, `action(...)`, `if ... then { ... }`). Selalu gunakan RainerScript dalam sistem modern.
  - **Pembatas & Blok:** Panggilan mirip fungsi menggunakan tanda kurung `(...)` dengan parameter `key="value"` dipisahkan dengan spasi (tidak perlu koma di antara parameter). Persyaratan menggunakan kurung kurawal gaya C `{ ... }`.
  - **String Literal:** `"..."` yang dikutip ganda; garis miring terbalik keluar dari karakter di dalam string.
  - **Variabel & Properti:** Properti pesan diawali dengan `$` (misalnya, `$syslogseverity`, `$programname`, `$msg`); variabel lokal dimulai dengan `$.` (mis., `$.custom`).
  - **Komentar:** `#` hingga akhir baris, atau komentar multibaris `/* ... */` gaya C.
- **Aturan Semantik:**
  - Modul harus dimuat (`module(load="...")`) *sebelum* `input()` atau `action()` yang mereferensikannya.
  - Aturan dievaluasi dari atas ke bawah. Menambahkan `stop` di dalam blok `if` akan menghentikan pemrosesan aturan lebih lanjut untuk pesan tersebut.
  - **Perilaku Kesalahan (Fail-Partial):** Tidak seperti Prometheus, `rsyslogd` adalah **fail-partial**—jika salah satu `action()` memiliki parameter yang buruk, `rsyslogd` mungkin mencatat kesalahan dan melewatkan tindakan tersebut sambil terus memproses aturan lainnya. Selalu isi ulang gerbang dengan `rsyslogd -N1`.

```text
# Modern RainerScript (/etc/rsyslog.d/10-forward.conf)
module(load="imuxsock")                               # Local /dev/log Unix socket
module(load="imjournal" StateFile="imjournal.state")  # systemd-journald ingestion

if ($syslogseverity <= 4) then {                      # 0=emerg .. 4=warning
    action(
        type="omfwd"                                  # Built-in forwarding module
        target="logs.internal.example"
        port="6514"
        protocol="tcp"
        StreamDriver="gtls"                           # GnuTLS encrypted transport
        StreamDriverMode="1"                          # 1 = TLS enabled
        StreamDriverAuthMode="x509/name"              # Verify server cert CN/SAN
        queue.type="LinkedList"                       # In-memory + disk-assisted queue
        queue.filename="fwd_queue"
        queue.saveOnShutdown="on"
        action.resumeRetryCount="-1"                  # Retry indefinitely on outage
    )
}
```


### 8.4 Tata Bahasa Penyediaan Grafana
Grafana mendukung penyediaan YAML deklaratif di `/etc/grafana/provisioning/datasources/` dan `/etc/grafana/provisioning/dashboards/`, menghilangkan penyimpangan konfigurasi UI manual:
- Daftar `apiVersion: 1`, `datasources:` dengan `uid`, `type: prometheus`, `url`, `isDefault: true`, `jsonData` (misalnya, `timeInterval: 15s`), dan `secureJsonData`.

---

## 9. Instalasi dan Implementasi

### Penerapan Hulu Secara Manual (Prometheus + `node_exporter`)
Penerapan dari tarbal hulu terlebih dahulu mengajarkan jalur biner yang tepat, izin dengan hak istimewa paling rendah, dan mekanisme unit `systemd`:

```bash
# 1. Create dedicated unprivileged system user and directories
sudo useradd --no-create-home --shell /usr/sbin/nologin prometheus
sudo mkdir -p /etc/prometheus/rules /var/lib/prometheus
sudo chown -R prometheus:prometheus /etc/prometheus /var/lib/prometheus
sudo chmod 750 /etc/prometheus /var/lib/prometheus

# 2. Extract upstream tarball (verify SHA256 checksum first)
tar -xzf prometheus-2.53.0.linux-amd64.tar.gz
sudo cp prometheus-2.53.0.linux-amd64/{prometheus,promtool} /usr/local/bin/
sudo chown prometheus:prometheus /usr/local/bin/{prometheus,promtool}
```


Buat `/etc/systemd/system/prometheus.service`:

```ini
[Unit]
Description=Prometheus Monitoring System
Wants=network-online.target
After=network-online.target

[Service]
User=prometheus
Group=prometheus
Type=simple
ExecStart=/usr/local/bin/prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/var/lib/prometheus/ \
  --storage.tsdb.retention.time=15d \
  --web.enable-lifecycle
ExecReload=/bin/kill -HUP $MAINPID
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

```bash
sudo promtool check config /etc/prometheus/prometheus.yml
sudo systemctl daemon-reload
sudo systemctl enable --now prometheus
```


### Perbedaan Distribusi: Debian/Ubuntu vs. RHEL-Family

| Aspek | Debian / Ubuntu | RHEL / Rocky / AlmaLinux |
| :--- | :--- | :--- |
| **Ketersediaan Paket** | `prometheus`, `prometheus-node-exporter`, `prometheus-alertmanager` di `apt` | Tidak di BaseOS/AppStream; gunakan tarball upstream atau repo EPEL/Grafana |
| **Pengguna Layanan** | `prometheus` | `prometheus` (manual) atau `grafana` (dari Grafana RPM) |
| **Konfigurasi / Jalur Data (Pkg)** | `/etc/prometheus/prometheus.yml`, `/var/lib/prometheus/metrics2/` | `/etc/prometheus/prometheus.yml`, `/var/lib/prometheus/` |
| **Penyerapan Syslog** | `rsyslog` (opsional pada Debian modern; `systemd-journald` default) | `rsyslog` melalui modul `imjournal`; SELinux membatasi port non-standar (`semanage port`) |
| **Firewall** | `ufw` / `nftables` (buka `9090/tcp`, `9100/tcp`, `3000/tcp`) | `firewalld` (`firewall-cmd --add-port=9090/tcp --permanent`) |

---

## 10. Verifikasi

Buktikan kebenaran menyeluruh di setiap lapisan:
1. **Sintaks & Aturan:**
   ``` pesta
   promtool periksa konfigurasi /etc/prometheus/prometheus.yml
   amtool check-config /etc/alertmanager/alertmanager.yml
   rsyslogd -N1
   ```
2. **Status Layanan & Soket:**
   ``` pesta
   status sistemctl prometheus alertmanager grafana-server
   ss -tulpn | grep -E '9090|9093|9100|3000'
   ```
3. **Pemeriksaan Tingkat Protokol:**
   ``` pesta
   # Verifikasi format eksposisi eksportir
   curl -s http://localhost:9100/metrics | metrik pemeriksaan alat promosi
   # Verifikasi kesehatan target Prometheus melalui API
   curl -s http://localhost:9090/api/v1/targets | jq '.data.target aktif[] | {pekerjaan: .labels.job, kesehatan: .health, lastError: .lastError}'
   # Verifikasi evaluasi PromQL
   curl -s --data-urlencode 'query=up' http://localhost:9090/api/v1/query | jq.
   ```
4. **Pemeriksaan Pipa Log:**
   ``` pesta
   logger -p local0.peringatkan "SEA_LOG_PROBE_TEST"
   jurnalctl -n 5 --tanpa pager
   ```

---

## 11. Pemecahan masalah

### Metode Diagnostik Rekayasa Terstruktur 10 Langkah
1. **Tentukan gejalanya dengan tepat:** Apakah data hilang di Grafana, gagal dikikis di Prometheus, atau gagal memberi tahu di Alertmanager?
2. **Periksa proses & status sistem:** `systemctl status <svc>` dan `journalctl -u <svc> -n 50`.
3. **Verifikasi sintaks konfigurasi:** Jalankan `promtool check config` / `amtool check-config` / `rsyslogd -N1`.
4. **Periksa soket & port pendengaran:** `ss -tulpn` untuk mengonfirmasi alamat pengikatan (`127.0.0.1` vs `0.0.0.0`).
5. **Uji keterjangkauan jaringan & firewall:** `curl -v http://<target>:9100/metrics` dari *host Prometheus* (perutean pengujian, `nftables`/`firewalld`, TLS).
6. **Periksa status & kesalahan pengikisan:** Periksa `up == 0` atau Prometheus `/targets` (`context deadline exceeded` = batas waktu; `connection refused` = target turun).
7. **Periksa TSDB / kesehatan memori:** Periksa `prometheus_tsdb_head_series` dan `process_resident_memory_bytes` (atau `promtool tsdb analyze --extended`) untuk mengetahui ledakan kardinalitas.
8. **Verifikasi logika PromQL / LogQL:** Uji sub-ekspresi di Prometheus UI Graph/Explore; periksa label yang hilang atau rentang waktu yang salah.
9. **Perutean Trace Alertmanager:** Gunakan `amtool alert` dan `amtool config routes test` untuk melihat rute dan penerima mana yang cocok.
10. **Verifikasi dependensi eksternal:** Periksa resolusi DNS, NTP/sinkronisasi jam kroni (`chronyc tracking`), dan ruang disk (`df -h /var/lib/prometheus`).

### Mode Kegagalan Umum di Dunia Nyata
- **Ledakan Kardinalitas (OOMKill):** Label yang tidak terindeks seperti `request_id` atau `url_path` yang tidak dibatasi menghasilkan jutaan rangkaian unik. Prometheus Head memblokir balon memori hingga pembunuh OOM Linux menghentikan `prometheus` (`dmesg -T | grep -i oom`). *Perbaikan:* Identifikasi pelanggar utama melalui `promtool tsdb analyze --extended`, lalu hilangkan label berkardinalitas tinggi di `metric_relabel_configs` atau perbaiki instrumentasi.
- **Grafik Garis Datar dengan `rate()`:** Mengkueri `rate(metric[15s])` ketika `scrape_interval` adalah `15s` memberikan hasil kosong karena `rate()` memerlukan setidaknya 2 sampel di dalam jendela rentang. *Perbaikan:* Selalu atur rentang jendela $\ge 4 \times \text{scrape\_interval}$ (misalnya, `[1m]`).
- **Peringatan Hilang Karena Penghambatan atau Senyap:** Peringatan diaktifkan di Prometheus (`/alerts` menunjukkan `FIRING`) tetapi tidak ada Slack/halaman yang muncul. Sering kali disebabkan oleh pencocokan `inhibit_rules` yang terlalu luas, keheningan aktif, atau `continue: false` pada rute induk.

---

## 12. Keamanan

1. **Enkripsi & Autentikasi Transportasi:** Secara default, endpoint Prometheus `/metrics` dan API Alertmanager menyajikan HTTP teks biasa yang tidak diautentikasi. Gunakan `--web.config.file=web.yml` untuk menerapkan **TLS** dan **basic auth** (kata sandi yang di-hash bcrypt) atau sertifikat klien **mTLS**.
2. **Prinsip Hak Istimewa Terkecil:** Jalankan `prometheus`, `node_exporter`, `alertmanager`, dan `grafana-server` sebagai pengguna sistem non-root khusus (shell `nologin`). Jangan pernah menjalankan eksportir sebagai `root` kecuali benar-benar diperlukan untuk pemeriksaan kernel tertentu, dan lebih memilih kemampuan Linux daripada root penuh.
3. **Segmentasi Jaringan:** Mengikat eksportir ke manajemen internal/antarmuka overlay atau membatasi port `9100` melalui `nftables`/`firewalld` sehingga hanya IP server Prometheus yang dapat mengikis `/metrics` (yang dapat membocorkan nama host, titik pemasangan, dan versi kernel).
4. **Rahasia & PII di Log:** Jangan pernah mencatat token pembawa, kata sandi, atau PII di log aplikasi. Gunakan transformasi Fluent Bit/Vector `modify` atau `remap` (VRL) untuk menyunting bidang sensitif sebelum dikirim ke Loki.
5. **Keamanan Syslog:** Syslog UDP/514 Plaintext dapat dipalsukan dan tidak terenkripsi. Gunakan RFC 5424 melalui TCP+TLS (`gtls`/`ossl` pada port `6514`) dengan verifikasi mutual X.509.

---

## 13. Rekayasa Lanjutan

### Peringatan Berbasis Gejala & Multi-Jendela Multi-Laju Pembakaran (MWMBR)
- **Peringatan berbasis penyebab** ("CPU > 85%") merekayasa halaman bahkan ketika pengguna tidak terpengaruh, sehingga menyebabkan kelelahan peringatan.
- Halaman **Peringatan berbasis gejala** tentang dampak SLO yang terlihat oleh pengguna. Pola Google SRE **MWMBR** memasangkan **jendela panjang** (untuk mendeteksi pembakaran berkelanjutan) dengan **jendela pendek** ($1/12$ dari jendela panjang, untuk segera menghentikan paging setelah insiden dimitigasi):

| Keparahan | Anggaran yang Dikonsumsi | Jendela Panjang | Jendela Pendek | Tingkat Pembakaran ($99.9\%$ SLO) | Pemberitahuan |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Halaman (Kritis)** | $2\%$ dalam 1 jam | `1h` | `5m` | `14.4x` ($1.44\%$ tingkat kesalahan) | Halaman Segera |
| **Halaman (Tinggi)** | $5\%$ dalam 6 jam | `6h` | `30m` | `6.0x` ($0.60\%$ tingkat kesalahan) | Halaman Segera |
| **Tiket (Rendah)** | $10\%$ dalam 3d | `3d` | `6h` | `1.0x` ($0.10\%$ tingkat kesalahan) | Pelacak Masalah / Tiket |

Contoh aturan PromQL MWMBR (`AND` memastikan kedua jendela dilanggar secara bersamaan):

```yaml
expr: |
  (
    sum(rate(http_requests_total{status=~"5.."}[1h])) / sum(rate(http_requests_total[1h])) > (14.4 * 0.001)
  )
  and
  (
    sum(rate(http_requests_total{status=~"5.."}[5m])) / sum(rate(http_requests_total[5m])) > (14.4 * 0.001)
  )
```


### Penskalaan Prometheus: Federasi, Penulisan Jarak Jauh, Thanos/Mimir
Satu instans Prometheus berskala vertikal hingga jutaan rangkaian aktif, namun tidak memiliki tampilan global dan penyimpanan objek HA jangka panjang:
- **Federasi Hirarki:** Prometheus global menghapus `/federate` dari server Prometheus regional untuk aturan pencatatan gabungan.
- **Remote Write (`remote_write`):** Mengalirkan sampel melalui HTTP/Protobuf (terkompresi Snappy) ke TSDB terdistribusi jangka panjang (**Grafana Mimir**, **Thanos Accept**, **VictoriaMetrics**).
- **Thanos Sidecar:** Berjalan bersama Prometheus, mengunggah blok TSDB 2 jam ke S3/GCS, dan mengekspos gRPC StoreAPI untuk kueri PromQL global yang dihapus duplikatnya.

### Contoh (Menghubungkan Metrik ke Jejak)
OpenMetrics mendukung **Exemplars**: melampirkan sampel `trace_id` ke kenaikan bucket histogram. Di Grafana, mengklik titik contoh pada lonjakan latensi p99 akan melompat langsung ke jejak Tempo/Jaeger yang menyebabkan lonjakan tersebut.

---

## 14. Laboratorium Praktek

### Lab K1: Penerapan Prometheus + Alertmanager & Injeksi Kesalahan

1. **Tujuan Pembelajaran:** Menerapkan Prometheus, `node_exporter`, dan Alertmanager secara manual; mengonfigurasikan aturan peringatan berbasis gejala; menyuntikkan kesalahan scrape, config-reload, dan PromQL; dan mendiagnosis secara sistematis.
2. **Pengetahuan yang Diperlukan:** Linux `systemd`, HTTP, YAML, PromQL dasar.
3. **Lingkungan yang Diperlukan:** 1 VM Linux (Debian 12 atau Rocky 9) atau 3 container OCI di jaringan jembatan bersama.
4. **Topologi:**
   ```teks
   [node_exporter :9100] <---scrape--- [Prometheus :9090] --- peringatan---> [Manajer Peringatan :9093]
                                              ^
                                              | PromQL
                                       [Grafana :3000]
   ```
5. **Rencana Pengalamatan & Penamaan:** `127.0.0.1:9100` (`node_exporter`), `127.0.0.1:9090` (`prometheus`), `127.0.0.1:9093` (`alertmanager`).
6. **Kondisi Awal:** Bersihkan host Linux dengan `curl`, `jq`, dan `tar` terinstal.
7. **Tugas:**
   - Instal `prometheus`, `promtool`, `node_exporter`, dan `alertmanager` sebagai layanan systemd di bawah pengguna yang tidak memiliki hak istimewa.
   - Konfigurasikan `prometheus.yml` untuk mengikis `prometheus` dan `node_exporter` setiap `10s`.
   - Tulis aturan peringatan `InstanceDown` (`expr: up == 0`, `for: 30s`).
   - Validasi dengan `promtool check config` dan `promtool check rules`, lalu mulai layanan.
8. **Perilaku yang Diharapkan:** Kedua target menunjukkan `health: "up"` di Prometheus; tidak ada peringatan yang menyala.
9. **Perintah Verifikasi:**
   ``` pesta
   promtool periksa konfigurasi /etc/prometheus/prometheus.yml
   curl -s http://127.0.0.1:9090/api/v1/targets | jq '.data.target aktif[].kesehatan'
   # Diharapkan: "naik", "naik"
   ```
10. **Skenario Kegagalan (Injeksi Kesalahan yang Disengaja):**
    - **Kesalahan A (Scrape Timeout / Down):** Hentikan `node_exporter` (`systemctl stop node_exporter`) dan amati transisi `up{job="node"}` ke `0` dan `InstanceDown` menyala setelah `30s`.
    - **Kesalahan B (Muat Ulang Rusak):** Memasukkan karakter tab (`\t`) di `prometheus.yml` dan mengirim `SIGHUP` (`systemctl reload prometheus`). Pastikan Prometheus menolak memuat ulang (`prometheus_config_last_reload_successful == 0`) dan tetap menggunakan konfigurasi lama.
    - **Fault C (Dead Rate Query):** Kueri `rate(node_cpu_seconds_total[5s])` (lebih pendek dari interval gesekan `10s`) dan amati vektor kosong.
11. **Panduan Mengatasi Masalah Sistematis:** Ikuti metode 10 langkah di Bagian 11: centang `journalctl -u prometheus`, jalankan `promtool check config`, periksa `/api/v1/targets` `lastError`, dan sesuaikan vektor rentang ke `[1m]`.
12. **Pembersihan dan Pemulihan:** `systemctl start node_exporter`, perbaiki lekukan, `promtool check config`, `systemctl reload prometheus`.
13. **Eksperimen Lebih Lanjut:** Tulis file YAML pengujian unit `promtool test rules` yang meniru nilai `up` di `0m`, `1m`, `2m` dan menyatakan `InstanceDown` menyala di `1m`.

---

## 15. Penilaian

| Tingkat | Fokus | Perintah Penilaian |
| :--- | :--- | :--- |
| **Level 1 (Ingat)** | Konsep Inti | Jelaskan perbedaan antara Penghitung dan Pengukur Prometheus, dan mengapa `rate()` diperlukan untuk penghitung. |
| **Level 2 (Pemahaman)** | Internal & Matematika | Jelaskan bagaimana Prometheus TSDB mengompresi stempel waktu melalui pengkodean dan nilai delta-of-delta melalui Gorilla XOR. Mengingat `scrape_interval = 15s` dan sampel di `t=0s, 15s, 30s, 45.002s`, hitung bit delta-of-delta untuk sampel ke-4. |
| **Tingkat 3 (Aplikasi)** | CLI & Konfigurasi | Tulis aturan `prometheus.yml` `metric_relabel_configs` yang menghilangkan deret waktu apa pun dengan `instance=~"dev-.*"` dan validasi dengan `promtool`. |
| **Level 4 (Analisis)** | Pemecahan Masalah | Peringatan `HighErrorRate` adalah `FIRING` di Prometheus, tetapi tidak ada pemberitahuan yang sampai ke Slack. Sebutkan 4 penyebab berbeda di Alertmanager atau status jaringan dan cara mengisolasi masing-masing penyebab menggunakan `amtool` dan `curl`. |
| **Level 5 (Sintesis)** | Desain Arsitektur | Rancang arsitektur observabilitas multi-wilayah untuk 500 layanan mikro yang mencakup metrik, log Loki, dan jejak OTel dengan contoh, penanganan HA, peringatan MWMBR SLO, kontrol kardinalitas, dan redaksi PII. |

---

## 16. Referensi

- **Dokumentasi Resmi Prometheus:** *Arsitektur, Penyimpanan TSDB, PromQL, Konfigurasi, `promtool`* — https://prometheus.io/docs/
- **Pelkonen, T., dkk. (2015):** *Gorila: Database Rangkaian Waktu Dalam Memori yang Cepat, Dapat Diskalakan*. Prosiding Wakaf VLDB, 8(12), 1816–1827.
- **Spesifikasi OpenMetrics (Draf CNCF / IETF):** Spesifikasi format eksposisi untuk metrik dan contoh.
- **Dokumentasi Alertmanager:** *Konfigurasi, Pohon Perutean, Gosip HA* — https://prometheus.io/docs/alerting/latest/alertmanager/
- **Buku Kerja SRE Google:** *Peringatan pada SLO (Multi-Jendela, Tingkat Pembakaran Multi)* — https://sre.google/workbook/alerting-on-slos/
- **Dokumentasi Grafana & Loki:** *Penyediaan, LogQL, Arsitektur* — https://grafana.com/docs/
- **RFC 5424:** *Protokol Syslog* (IETF, Maret 2009).
- **RFC 3164:** *Protokol Syslog BSD* (Informasi, Agustus 2001).
- **Konteks Jejak W3C:** *Spesifikasi Header HTTP `traceparent` dan `tracestate`* — https://www.w3.org/TR/trace-context/
- **Halaman Manual Linux:** `rsyslogd(8)`, `rsyslog.conf(5)`, `logger(1)`, `systemd-journald.service(8)`, `systemd.service(5)`.
