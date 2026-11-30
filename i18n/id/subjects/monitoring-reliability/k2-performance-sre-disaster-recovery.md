---
i18n:
  source: subjects/monitoring-reliability/k2-performance-sre-disaster-recovery.md
  source_hash: 0598b3bb12d1
  status: translated
---

# K2: Rekayasa Kinerja, SRE, Ketersediaan Tinggi, dan Pemulihan Bencana

> **Domain:** K — Pemantauan, Observabilitas, dan Keandalan  
> **Subject Code:** K2  
> **Prasyarat:** Dasar-dasar Kernel & Penyimpanan/Jaringan Linux, K1 (Observabilitas, Prometheus, Grafana)

---

## 1. Pendahuluan dan Definisi Masalah

### Kesenjangan Diagnosis dan Keandalan
Observabilitas (K1) memberi tahu Anda *bahwa* suatu layanan lambat atau melanggar anggaran kesalahannya; **Rekayasa Kinerja** mengisolasi *yang mana* perangkat keras, kernel, atau subsistem kunci sudah jenuh, dan **Rekayasa Keandalan Situs (SRE)** mengatur *seberapa besar* ketidakandalan yang dapat ditoleransi oleh suatu bisnis sebelum kecepatan fitur harus berhenti sejenak demi pekerjaan keandalan.

Tanpa rekayasa kinerja dan keandalan yang terstruktur:
- **Penyetelan kultus kargo:** Insinyur menyalin parameter `sysctl` acak dari postingan blog tanpa mengukur apakah CPU, bandwidth memori, I/O disk, atau pertentangan kunci kernel adalah hambatan sebenarnya.
- **Kekeliruan uptime 100%:** Tim bertujuan untuk "ketersediaan 100%", yang secara fisik tidak mungkin dilakukan dan melumpuhkan secara operasional (setiap penerapan kode, patch kernel, dan pertukaran perangkat keras menimbulkan risiko).
- **Korupsi data otak terpisah:** Kluster Ketersediaan Tinggi (HA) gagal total selama partisi jaringan karena kuorum dan pagar dihilangkan.
- **Pemulihan Bencana (DR) yang Belum Teruji:** Pencadangan dijalankan setiap hari dengan kode keluar `0`, namun pemulihan gagal selama pemadaman nyata karena batasan RTO/RPO, ketergantungan utama, dan integritas data tidak pernah diuji dalam kondisi realistis.

---

## 2. Sejarah dan Terminologi

### Evolusi
- **1960an–1990an:** Teori antrian (bukti John Little tahun 1961 tentang antrian $L = \lambda W$, M/M/1) dan Unix `vmstat`/`iostat`/`sar` (paket `sysstat`) menetapkan analisis kinerja tingkat sumber daya kuantitatif.
- **2003–2016:** Google meresmikan **SRE** ("apa yang terjadi jika Anda meminta insinyur perangkat lunak merancang tim operasi"), memperkenalkan SLI, SLO, anggaran kesalahan, dan postmortem yang tidak dapat disalahkan.
- **2010–2016:** Brendan Gregg mempopulerkan **Metode USE** dan **Flame Graphs** (`perf` + tumpukan runtuh); Kernel Linux **eBPF** (Extend Berkeley Packet Filter, Linux 3.18+) mengubah penelusuran kernel yang aman dan dinamis, yang berpuncak pada `bpftrace` (2018).
- **2015–Sekarang:** Tom Wilkie memperkenalkan **Metode RED** untuk layanan mikro; Chaos Monkey dari Netflix berevolusi menjadi **Chaos Engineering** dan **Game Days** yang formal.

### Prinsip SRE dan Mekanisme Diagnostik Sistem
Merancang operasi produksi yang tangguh menyeimbangkan profiling kinerja yang ketat dengan kontrak keandalan kuantitatif:
- **Profiling Sumber Daya (Metode `USE`)**: Metodologi Brendan Gregg yang mengevaluasi subsistem fisik dan kernel. Untuk setiap sumber daya (CPU, memori, disk, jaringan), teknisi memeriksa **Utilization** (persentase waktu sibuk), **Saturation** (antrean tertunda atau pekerjaan yang dibatasi), dan **Errors** (kegagalan perangkat keras atau penurunan driver).
- **Profiling Permintaan Layanan (Metode `RED`)**: Kerangka kerja arsitektur berbasis permintaan milik Tom Wilkie yang mengevaluasi endpoint layanan berdasarkan **Rate** (permintaan yang diproses per detik), **Errors** (transaksi yang gagal per detik), dan **Duration** (distribusi latensi dan persentil).
- **Kerangka Kerja Keandalan (`SLI`, `SLO`, `SLA`)**: Pengukuran kuantitatif keandalan layanan. **Service Level Indicator** mengukur kinerja waktu nyata (misalnya, rasio respons HTTP yang berhasil). **Service Level Objective** menetapkan target kontrak keandalan selama jendela geser (`99.9%` selama 30 hari). **Service Level Agreement** adalah kontrak bisnis yang menentukan kewajiban finansial jika persyaratan eksternal dilanggar.
- **Manajemen Anggaran Kesalahan (Error Budget)**: Margin keandalan terhitung yang ditentukan oleh $1 - \text{SLO}$ (misalnya, $0.1\%$ selama 30 hari $\approx 43.2\text{ menit}$ gangguan yang dapat ditoleransi). Anggaran kesalahan mengatur kecepatan pengembangan: jika habis, penerapan fitur baru dihentikan demi rekayasa keandalan.
- **Batas Pemulihan Bencana (`RTO` & `RPO`)**: Batas pemulihan operasional. **Recovery Time Objective** mendikte durasi maksimum layanan boleh tidak tersedia selama insiden; **Recovery Point Objective** menentukan jendela kehilangan data maksimum yang dapat ditoleransi diukur mundur dalam waktu.
- **Anomali Split-Brain**: Kegagalan status terdistribusi yang fatal yang terjadi ketika partisi jaringan memutus komunikasi antar rekan kluster. Jika beberapa node secara bersamaan mengasumsikan otoritas penulisan utama tanpa verifikasi kuorum, mutasi divergen akan merusak data bersama tanpa dapat diperbaiki.

---

## 3. Dasar-dasar

### Metode GUNAKAN vs. Metode MERAH
Kedua metodologi ini saling melengkapi: **RED** mendiagnosis *gejala yang dihadapi pengguna* pada batas layanan; **USE** mendiagnosis *penyebab tingkat sumber daya* di dalam host.

| Metodologi | Sasaran | Metrik | Pertanyaan Utama Dijawab |
| :--- | :--- | :--- | :--- |
| **GUNAKAN** (Gregg) | Infrastruktur **Sumber Daya** (CPU, RAM, Disk, NIC) | **U**tilisasi (% sibuk), **S**aturasi (panjang antrian / tunggu), **E**rrors (perangkat keras/driver turun) | "Apakah sumber daya perangkat keras atau OS menghambat host?" |
| **MERAH** (Wilkie) | Layanan Mikro / **Permintaan** (HTTP, gRPC, Antrean) | **R**ate (persyaratan/dtk), **E**kesalahan (persyaratan gagal), **D**urasi (histogram latensi: p50, p95, p99) | "Apakah pengguna mengalami penurunan layanan?" |

### Teori Antrian, Hukum Little, dan Perencanaan Kapasitas
**Hukum Little** (1961) berlaku untuk *setiap* sistem antrian yang stabil tanpa memperhatikan distribusi kedatangan:
$$L = \lambda W$$
dimana $L$ adalah jumlah rata-rata permintaan dalam sistem (konkurensi), $\lambda$ adalah tingkat kedatangan rata-rata (req/s), dan $W$ adalah waktu rata-rata yang dihabiskan permintaan dalam sistem (latensi).

Untuk antrian Markovian server tunggal (**M/M/1**) dengan tarif layanan $\mu$ (rata-rata waktu layanan $S = 1/\mu$) dan pemanfaatan $\rho = \lambda / \mu$ (untuk $\rho < 1$):
$$W = \frac{1}{\mu - \lambda} = \frac{S}{1 - \rho}$$

**Mengapa Pemanfaatan 70–80% Merupakan "Knee of the Curve":**
- Pada $\rho = 0.50$ (50% sibuk): $W = \frac{S}{1 - 0.50} = 2S$ (latensi adalah $2\times$ waktu layanan kosong).
- Pada $\rho = 0.80$ (80% sibuk): $W = \frac{S}{1 - 0.80} = 5S$.
- Pada $\rho = 0.95$ (95% sibuk): $W = \frac{S}{1 - 0.95} = 20S$ (antrian meledak tanpa gejala sebagai $\rho \to 1$).

*Contoh Kapasitas Kerja:* Misalkan database menangani $\lambda = 400\text{ req/s}$ di $N = 2$ replika ($200\text{ req/s}$ masing-masing), dan setiap replika memiliki $\mu = 400\text{ req/s}$ ($\rho = 0.50$). Jika satu replika gagal, yang selamat menyerap semua $400\text{ req/s}$ ($\rho = 1.0 \implies W \to \infty$, pemadaman total). **N+1 / N+2 redundansi** memastikan bahwa kehilangan sebuah node akan membuat node tetap bertahan di bawah $\rho \le 0.75$.

### SLI, SLO, Ketersediaan Gabungan, dan Anggaran Kesalahan
$$\text{SLI}_{\text{availability}} = \frac{\text{Good Events}}{\text{Valid Events}} \times 100\%$$
Jika $\text{SLO} = 99.9\%$ selama 30 hari ($43{,}200$ menit), **Anggaran Kesalahan** adalah $0.1\% \times 43{,}200 = 43.2\text{ minutes}$. Meskipun anggaran tetap $> 0$, tim mengirimkan fitur dengan cepat; ketika habis, rilis fitur terhenti hingga pekerjaan keandalan memulihkan margin.

**Matematika Ketersediaan Komposit:**
- **Ketergantungan Serial** ($k$ layanan yang diperlukan di jalur kritis):
  $$A_{\text{serial}} = \prod_{i=1}^{k} A_i$$
  Jika alur pembayaran bergantung pada 3 layanan serial yang masing-masing seharga $99.9\%$ ($0.999$), ketersediaan total adalah $0.999^3 \approx 99.7\%$—sudah melanggar SLO produk $99.9\%$!
- **Redundansi Paralel** ($k$ replika aktif-aktif independen):
  $$A_{\text{parallel}} = 1 - \prod_{i=1}^{k} (1 - A_i)$$
  Dua jalur independen $99.9\%$ ($0.001$ kegagalan) menghasilkan $1 - 0.001^2 = 99.9999\%$ ("enam sembilan")—asalkan keduanya berbagi **tidak ada kegagalan mode umum** (AZ yang sama, daya yang sama, dorongan konfigurasi buruk yang sama).

---

## 4. Arsitektur

### Profil Kinerja Linux & Saluran eBPF

```mermaid
flowchart TB
    App["User-Space Process\n(uprobes, USDT)"] --> Kernel
    subgraph Kernel["Linux Kernel"]
        PMU["Hardware PMU\n(CPU cycles, cache misses)"]
        TP["Static Tracepoints & Kprobes\n(syscalls, block I/O, TCP)"]
        eBPF["eBPF VM + Verifier\n(in-kernel maps & histograms)"]
    end
    PMU -->|perf_event_open| Perf["perf\n(perf.data -> Flame Graph SVG)"]
    TP -->|BPF_PROG_TYPE_KPROBE| eBPF
    App -->|uprobe| eBPF
    eBPF -->|ringbuf / perf_event| Bpftrace["bpftrace\n(Aggregated stdout)"]
    Proc["/proc & /sysfs"] -->|periodic read| Sysstat["vmstat / iostat / sar"]
```


### Ketersediaan Tinggi: Aktif-Pasif (VRRP) vs. Aktif-Aktif Berbasis Kuorum

```mermaid
flowchart LR
    Client["Clients"] --> VIP["Virtual IP (VIP)\n10.0.1.100"]
    subgraph VRRP["Active-Passive (Keepalived VRRP)"]
        N1["Node 1 (MASTER, Prio 110)"] ---|VRRP Multicast 224.0.0.18\nIP Proto 112| N2["Node 2 (BACKUP, Prio 100)"]
    end
    VIP --> N1
```


Dalam penyeimbang beban stateless (HAProxy/Nginx), VRRP menyediakan failover VIP sub-3 detik. Dalam sistem terdistribusi **stateful** (etcd, Consul, Patroni/PostgreSQL, Ceph), VRRP saja tidak aman karena partisi jaringan menyebabkan kedua node mengklaim VIP (**split-brain**). Sebaliknya, protokol konsensus (**Raft**, **Paxos**) memerlukan **kuorum** yang ketat sebesar $\lfloor N/2 \rfloor + 1$ node:
- **3 node:** Kuorum = 2 (mentolerir 1 kegagalan).
- **5 node:** Kuorum = 3 (mentolerir 2 kegagalan).
- **2 node:** Kuorum = 2 (mentolerir *0* kegagalan—jangan pernah menerapkan klaster konsensus 2 node tanpa saksi/penengah).

---

## 5. Mekanisme Internal

### `perf` & Grafik Api
`perf record -F 99 -a -g` mengonfigurasi kernel **Performance Monitoring Unit (PMU)** melalui syscall `perf_event_open(2)` untuk memicu NMI (Non-Maskable Interrupt) 99 kali per detik pada setiap inti CPU (99 Hz menghindari pengambilan sampel lockstep dengan tick timer kernel 100 Hz). Pada setiap sampel, kernel menangkap penunjuk instruksi dan tumpukan panggilan kernel/pengguna (melalui penunjuk bingkai `-fno-omit-frame-pointer` atau tabel pelepasan DWARF). Menciutkan jejak tumpukan yang identik ke dalam **Flame Graph** akan menjadikan lebar horizontal sebanding dengan waktu CPU dan tinggi vertikal sebagai kedalaman tumpukan—membuat jalur kode panas langsung terlihat.

### Model Keamanan eBPF & `bpftrace`
Modul kernel tradisional dapat melakukan dereferensi null pointer atau loop tanpa batas, sehingga membuat panik seluruh OS. **eBPF** mengkompilasi skrip `bpftrace` ke dalam bytecode eBPF, yang secara statis terbukti aman oleh **pemverifikasi dalam kernel** kernel sebelum dieksekusi:
1. **Eksekusi terbatas:** Tidak ada loop tak terbatas (pengakhiran terjamin).
2. **Keamanan memori:** Tidak ada aritmatika penunjuk di luar batas atau pembacaan tumpukan yang tidak diinisialisasi.
3. **Pembacaan kernel terkontrol:** Semua pembacaan memori kernel melalui pembantu yang aman (`bpf_probe_read_kernel`).
Agregasi (jumlah, `hist()`, `lhist()`) terjadi di dalam **peta eBPF** di ruang kernel; hanya peta ringkasan yang disalin ke ruang pengguna, menjaga overhead tetap minimal bahkan pada jutaan peristiwa/detik.

### VRRP & Waktu Failover yang Tetap
Keepalived membuka soket mentah untuk Protokol IP `112` (VRRP) yang menargetkan multicast `224.0.0.18` (IPv4) atau `ff02::12` (IPv6). `MASTER` mengirimkan iklan setiap `advert_int` detik (misalnya, `1s`). Transisi `BACKUP` ke `MASTER` setelah kehilangan iklan $3$ ditambah waktu miring yang bergantung pada prioritas:
$$\text{Master\_Down\_Interval} = 3 \times \text{advert\_int} + \text{skew\_time}, \quad \text{skew\_time} = \frac{256 - \text{priority}}{256} \times \text{advert\_int}$$
Untuk `advert_int = 1s` dan `priority = 100`: $\text{Master\_Down\_Interval} = 3 + \frac{156}{256} \approx 3.61\text{ seconds}$. Setelah promosi, Keepalived menambahkan VIP melalui Netlink dan menyiarkan frame **Gratuitous ARP (GARP)** untuk memperbarui tabel MAC switch L2 upstream.

---

## 6. Ketergantungan

| Alat / Subsistem | Ketergantungan Kernel/OS/Paket yang Diperlukan | Mengapa Diperlukan |
| :--- | :--- | :--- |
| **`perf`** | `linux-tools-<kernel>` (Debian/Ubuntu) atau `perf` (RHEL); sistem `kernel.perf_event_paranoid`; simbol debug (`-dbgsym`/`-debuginfo`) | Biner `perf` harus cocok dengan versi kernel; resolusi simbol memerlukan simbol ELF atau info debug DWARF |
| **`bpftrace`** | Kernel Linux $\ge 4.19$ (BTF `CONFIG_DEBUG_INFO_BTF=y` sangat disarankan), paket `bpftrace`, `CAP_BPF` + `CAP_PERFMON` (atau `root`) | BTF mengaktifkan CO-RE (Kompilasi Sekali – Jalankan Di Mana Saja) tanpa header kernel; syscall BPF istimewa |
| **`iostat` / `sar`** | paket `sysstat`; `/proc/diskstats`, `/proc/stat`, `/proc/meminfo` | Mem-parsing penghitung kernel `/proc`; `sar` memerlukan cron/systemd timer `sysstat` untuk log historis |
| **`keepalived`** | Paket `keepalived`, `CAP_NET_ADMIN` + `CAP_NET_RAW`, `net.ipv4.ip_nonlocal_bind=1` (sering diperlukan), proto IP multicast/unicast `112` diperbolehkan di firewall | Penugasan Netlink VIP, soket VRRP mentah, dan mengizinkan layanan untuk mengikat ke VIP sebelum failover |

---

## 7. Antarmuka Baris Perintah

### 7.1 `perf` — Pedagogi Perintah 10 Bagian Lengkap

- **A. Masalah & Motivasi:** Saat `vmstat` menampilkan 95% CPU pengguna (`us=95`), Anda tahu *sumber daya mana* yang jenuh, namun tidak *fungsi mana* yang membakar CPU. `perf` mengambil sampel PMU perangkat keras dan kejadian kernel untuk menunjukkan dengan tepat fungsi-fungsi panas dan tumpukan panggilan.
- **B. Identitas Perintah:** `/usr/bin/perf` (`linux-perf` / `linux-tools-common` di Debian/Ubuntu; `perf` di RHEL).
- **C. Tata Bahasa Sintaks:** `perf <subcommand> [options] [-- <command>]` (`stat`, `record`, `report`, `top`, `script`).
- **D. Penjelasan Token demi Token:**
  ``` pesta
  sudo perf record -F 99 -a -g -- tidur 15
  ```
  - `perf`: Memanggil CLI penghitung kinerja Linux.
  - `record`: Mengambil sampel ke `perf.data` untuk analisis offline.
  - `-F 99`: Sampel di `99 Hz` (hindari aliasing lockstep dengan interupsi timer kernel 100 Hz).
  - `-a`: Pembuatan profil seluruh sistem di **semua** inti CPU.
  - `-g`: Menangkap grafik panggilan (pelacakan tumpukan) sehingga Anda melihat *siapa yang memanggil* fungsi hot.
  - `--`: Memisahkan tanda `perf` dari perintah target.
  - `sleep 15`: Membatasi durasi pembuatan profil hingga tepat 15 detik.
- **E. Analisis Keputusan Rekayasa (`perf` vs. `bpftrace`):**
  - Gunakan **`perf`** untuk **pembuatan profil pada CPU**, penghitung PMU perangkat keras (IPC, cache L3 hilang, kesalahan prediksi cabang), dan **Flame Graphs**.
  - Gunakan **`bpftrace`** untuk **distribusi di luar CPU/latensi** (latensi blok I/O, latensi run-queue penjadwal, histogram durasi panggilan sistem) dan pemfilteran kejadian kernel/pengguna ad-hoc tanpa menulis file `perf.data` berukuran besar.
- **F. Semantik Input/Output:** Membaca buffer ring kernel `perf_event_open(2)`; `perf record` menulis `./perf.data`; `perf report --stdio` mencetak pohon panggilan yang diurutkan berdasarkan persentase ke `stdout`.
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi:**
  ``` pesta
  sudo perf stat -e siklus, instruksi, kesalahan cache - ls /usr/bin > /dev/null
  # Amati IPC (instruksi per siklus) dan % cache-miss di stderr
  ```
- **H. Variasi & Contoh Kontra:**
  - *Variasi:* `perf record -F 99 -p $(pgrep nginx | head -1) --call-graph dwarf -- sleep 10` (menggunakan pelepasan DWARF ketika binari tidak memiliki penunjuk bingkai).
  - *Contoh tandingan:* Menjalankan `perf record -a` tanpa batas waktu tanpa `sleep` atau batas waktu akan mengisi disk dengan `perf.data` multi-GB.
- **SAYA. Verifikasi & Pemecahan Masalah:** `Access to performance monitoring and observability operations is limited` → `kernel.perf_event_paranoid >= 2`; dijalankan sebagai `root` atau memberikan `CAP_PERFMON`. Di VM tanpa vPMU, `perf stat` menampilkan `<not supported>` untuk peristiwa perangkat keras—menggunakan peristiwa perangkat lunak/tracepoint (`-e task-clock,context-switches`).
- **J. Penemuan & Transfer:** `man perf`, `man perf-record`, `perf list`.

### 7.2 `bpftrace` — Pedagogi Perintah 10 Bagian Lengkap

- **A. Masalah & Motivasi:** `perf` unggul dalam "apa yang berjalan di CPU", tetapi tidak dapat dengan mudah menjawab "berapa lama waktu yang dibutuhkan untuk syscall `write()`?" atau "proses mana yang mengeluarkan pembacaan acak 4KB?" `bpftrace` dengan aman melampirkan probe eBPF ke tracepoint kernel, kprobe, dan uprobe pengguna dengan histogram dalam kernel.
- **B. Identitas Perintah:** `/usr/bin/bpftrace` (paket `bpftrace`, dibangun di atas LLVM/Clang + `libbpf`).
- **C. Tata Bahasa Sintaks:** `bpftrace -e '<probe> /<filter>/ { <actions> }'` atau `bpftrace <script.bt>`.
- **D. Penjelasan Token demi Token:**
  ``` pesta
  sudo bpftrace -e 'tracepoint:syscalls:sys_enter_openat { @[comm] = count(); } interval:s:5 { keluar(); }'
  ```
  - `-e '...'`: Menjalankan program `bpftrace` sebaris.
  - `tracepoint:syscalls:sys_enter_openat`: Melekat pada tracepoint entri syscall kernel stabil untuk `openat(2)`.
  - `{ @[comm] = count(); }`: Menambah peta eBPF dalam kernel `@` yang dikunci berdasarkan nama proses (`comm`).
  - `interval:s:5 { exit(); }`: Menyala setelah 5 detik dan keluar dengan rapi, mencetak peta ke `stdout`.
- **E. Analisis Keputusan Rekayasa (Tracepoint vs. Kprobe vs. Uprobe):**
  - Lebih memilih probe **`tracepoint:`** statis kapan pun tersedia—ABI-nya stabil di seluruh versi kernel. Gunakan **`kprobe:`** hanya jika tidak ada titik jejak (nama/argumen fungsi kernel internal dapat berubah di seluruh rilis kernel). Gunakan **`uprobe:`** untuk fungsi ruang pengguna (misalnya `ssl_write`), dengan memperhatikan overhead yang lebih tinggi pada fungsi ultra-panas.
- **F. Semantik Input/Output:** Mengompilasi skrip ke bytecode eBPF; mencetak histogram ASCII (`hist()`) dan peta asosiatif ke `stdout` saat keluar (atau `Ctrl+C`); kesalahan kompiler/verifikasi masuk ke `stderr`.
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi:**
  ``` pesta
  sudo bpftrace -l 'tracepoint:block:block_rq_*'
  ```
- **H. Variasi & Contoh Kontra:**
  - *Variasi:* `/usr/share/bpftrace/tools/biolatency.bt` (histogram latensi I/O blok bawaan).
  - *Contoh tandingan:* Menelusuri `kprobe:tcp_sendmsg` tanpa memfilter pada host 100Gbps tanpa agregasi (mencetak setiap paket dengan `printf()`) membanjiri buffer cincin dan membatalkan peristiwa. Selalu agregat di `@maps`.
- **SAYA. Verifikasi & Pemecahan Masalah:** `ERROR: Can't find BTF` → Kernel tidak memiliki `CONFIG_DEBUG_INFO_BTF=y` (`/sys/kernel/btf/vmlinux`); instal `linux-headers-$(uname -r)` atau perbarui kernel.
- **J. Penemuan & Transfer:** `man bpftrace`, `bpftrace -l`, `/usr/share/bpftrace/tools/*.bt`.

### 7.3 `iostat` — Pedagogi Perintah 10 Bagian Lengkap

- **A. Masalah & Motivasi:** Saat latensi aplikasi melonjak saat CPU sebagian besar menganggur (`wa` tinggi di `vmstat`), Anda perlu mengetahui *perangkat blok mana* (`nvme0n1`, `sda`, `dm-0`) yang jenuh, IOPS-nya, throughput, kedalaman antrean, dan waktu tunggu I/O rata-rata.
- **B. Identitas Perintah:** `/usr/bin/iostat` (dari paket `sysstat`).
- **C. Tata Bahasa Sintaks:** `iostat [options] [interval [count]]`
- **D. Penjelasan Token demi Token:**
  ``` pesta
  iostat -xz 1 5
  ```
  - `-x`: Statistik yang diperluas (`r_await`, `w_await`, `aqu-sz`, `%util`).
  - `-z`: Menekan perangkat dengan aktivitas nol selama interval (mengurangi kebisingan dari perangkat `loop*`).
  - `1`: Interval pengambilan sampel 1 detik.
  - `5`: Cetak 5 laporan dan keluar.
- **E. Analisis Keputusan Rekayasa (`%util` vs. `await` & `aqu-sz`):**
  - Pada HDD spindel tunggal, `%util = 100%` berarti saturasi penuh. Pada **NVMe SSD dan RAID perangkat keras** modern, perangkat memproses lusinan antrean paralel; `%util` dapat mencapai `100%` meskipun perangkat hanya sibuk 10%. Selalu menilai saturasi berdasarkan **`r_await` / `w_await`** (latensi dalam ms) dan **`aqu-sz`** (panjang antrean rata-rata), bukan hanya `%util`.
- **F. Semantik Input/Output:** Membaca `/proc/diskstats` dan `/proc/stat`. **Kekhasan kritis:** Laporan *pertama* selalu berupa rata-rata kumulatif sejak booting; hanya melaporkan $2 \dots N$ tampilkan delta 1 detik langsung!
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi:** `iostat -xz -o JSON 1 2` (JSON yang dapat dibaca mesin).
- **H. Variasi & Contoh Kontra:** *Contoh Kontra:* Menjalankan `iostat -x` tanpa argumen `interval`—Anda hanya mendapatkan rata-rata waktu boot, yang sepenuhnya menyembunyikan badai I/O 10 detik.
- **SAYA. Verifikasi & Pemecahan Masalah:** Periksa ulang nama perangkat terhadap `lsblk` atau `/dev/mapper/`.
- **J. Penemuan & Transfer:** `man iostat`, `iostat --help`.

### 7.4 `vmstat` — Pedagogi Perintah 10 Bagian Lengkap

- **A. Masalah & Motivasi:** Saat terjadi insiden, Anda memerlukan "satu panel kaca" selama 5 detik di seluruh antrean pengoperasian CPU, paging/penukaran memori, peralihan konteks, dan menunggu I/O sebelum mendalami profiler khusus.
- **B. Identitas Perintah:** `/usr/bin/vmstat` (`procps` / `procps-ng`).
- **C. Tata Bahasa Sintaks:** `vmstat [options] [delay [count]]`
- **D. Penjelasan Token demi Token:**
  ``` pesta
  vmstat -SM -t 1 5
  ```
  - `-SM`: Menampilkan kolom memori (`swpd`, `free`, `buff`, `cache`) dalam MiB (`1048576` bytes).
  - `-t`: Menambahkan stempel waktu jam dinding ke setiap baris (penting untuk berkorelasi dengan log).
  - `1`: interval pengambilan sampel 1 detik.
  - `5`: 5 iterasi.
- **E. Analisis Keputusan Rekayasa (`vmstat` vs. `iostat`):**
  - Mulai dengan `vmstat 1` untuk melakukan triase **CPU (`r`, `us`, `sy`, `wa`, `st`) vs. Memori (`si`, `so`)**. Jika `wa` tinggi, putar ke `iostat -xz 1`. Jika `us`/`sy` tinggi atau `r > vCPUs`, putar ke `perf`.
- **F. Semantik Input/Output:** Membaca `/proc/meminfo`, `/proc/stat`, `/proc/vmstat`. Seperti `iostat`, baris 1 adalah rata-rata sejak booting; baris $2+$ adalah delta langsung.
- **G. Eksekusi & Pengamatan yang Dapat Direproduksi:** `vmstat -w -t 1 3` (output lebar `-w` mencegah ketidaksejajaran kolom pada host RAM besar).
- **H. Variasi & Contoh Kontra:** *Contoh Kontra:* Memperlakukan memori `free` yang rendah di `vmstat` sebagai kebocoran memori—Linux menggunakan RAM yang tidak terpakai untuk `cache` (cache halaman), yang dapat segera diklaim kembali. Tonton `si`/`so` (swap in/out) dan `free -m` (`available`), bukan `free`.
- **SAYA. Verifikasi & Pemecahan Masalah:** `st` (mencuri waktu) $> 5\%$ menunjukkan pertikaian CPU hypervisor pada VM tetangga yang berisik.
- **J. Penemuan & Transfer:** `man vmstat`, `vmstat --help`.

---

### Referensi Singkat (Ringkasan 13 Dimensi)
- **`perf`:** `/usr/bin/perf` (`linux-perf`/`perf`); `perf <subcmd> [opts]`; `-F`, `-a`, `-g`, `-p`; membaca `perf_event_open(2)`; menulis `perf.data`; membutuhkan `root`/`CAP_PERFMON`; keluar dari `0` oke; `man perf`, `perf list`.
- **`bpftrace`:** `/usr/bin/bpftrace`; `bpftrace -e '<probe> /<filter>/ { <act> }'`; `-l`, `-p`, `-f json`; membaca peta eBPF; histogram `stdout`; membutuhkan `root`/`CAP_BPF`+`CAP_PERFMON` + BTF; `man bpftrace`.
- **`iostat`:** `/usr/bin/iostat` (`sysstat`); `iostat -xz 1 5`; membaca `/proc/diskstats`; tidak memiliki hak istimewa; `sysstat` v12+ menggunakan `aqu-sz` (dihapus `svctm`); `man iostat`.
- **`vmstat`:** `/usr/bin/vmstat` (`procps-ng`); `vmstat -SM -t 1 5`; membaca `/proc/meminfo`,`/proc/stat`; tidak memiliki hak istimewa; `man vmstat`.

---

## 8. Bahasa Konfigurasi

### 8.1 `keepalived.conf` (Tingkat Karakter & Analisis Semantik)
- **Parser:** Parser C khusus di `keepalived` (`/etc/keepalived/keepalived.conf`), baca saat startup dan `SIGHUP`.
- **Peraturan Tingkat Karakter:**
  - **Blok & Pembatas:** Kurung kurawal tipe C bertumpuk `{ ... }`. Kurung kurawal pembuka `{` harus dipisahkan dari kata kunci blok dengan spasi (`vrrp_instance VI_1 {`). Tidak ada titik koma tambahan `;` yang digunakan.
  - **Komentar:** `#` dan `!` memulai komentar satu baris di mana saja dalam satu baris.
  - **Kutipan:** String dengan spasi (seperti perintah skrip) diberi tanda kutip ganda: `script "/usr/bin/killall -0 haproxy"`.
  - **Pemotongan Kata Sandi VRRPv2:** Di `auth_pass`, implementasi VRRPv2 RFC/Keepalived secara diam-diam **memotong kata sandi menjadi 8 karakter** (`S3cr3tP4ss` menjadi `S3cr3tP4`).
- **Aturan Semantik (`vrrp_script`, `vrrp_instance`, `virtual_ipaddress`, `track_script`):**
  - `global_defs`: Menyetel `router_id` dan `enable_script_security` (menolak menjalankan `vrrp_script` sebagai root jika skrip dapat ditulis oleh pengguna non-root).
  - `vrrp_script`: Menjalankan pemeriksaan kesehatan eksternal setiap `interval` detik. Setelah `fall` mengalami kegagalan berturut-turut, ini menerapkan `weight` (mis., `-20`) ke `priority` instans. Setelah `rise` sukses berturut-turut, prioritas akan dipulihkan.
  - `vrrp_instance`: Mengikat ID Router Virtual (`virtual_router_id 51`, `1–255`, harus cocok dengan seluruh rekannya) ke `interface`. `priority` efektif tertinggi memenangkan `MASTER`.
  - `virtual_ipaddress`: Daftar IP CIDR (`10.0.1.100/24 dev eth0`) ditambahkan melalui Netlink hanya ketika dalam status `MASTER`.
  - **Validasi:** `keepalived -t -f /etc/keepalived/keepalived.conf`. **Gagal-ditutup** karena kesalahan sintaksis.

```text
! /etc/keepalived/keepalived.conf ('!' or '#' are comments)
global_defs {
    router_id LB_NODE_01          ! Unique identifier in VRRP logs/SMTP
    enable_script_security        ! Drops script privileges; blocks world-writable scripts
}

vrrp_script chk_haproxy {
    script "/usr/bin/killall -0 haproxy"
    interval 2                    ! Run check every 2 seconds
    weight -20                    ! Subtract 20 from priority on failure (110 -> 90 < 100)
    fall 2                        ! Require 2 consecutive failures before weight applies
    rise 2                        ! Require 2 consecutive successes to recover
}

vrrp_instance VI_1 {
    state MASTER                  ! Initial state; election still decided by priority
    interface eth0
    virtual_router_id 51          ! 1..255; must match peer exactly
    priority 110                  ! Node 2 uses 100; 110 - 20 = 90 triggers failover
    advert_int 1                  ! Heartbeat interval in seconds
    authentication {
        auth_type PASS
        auth_pass S3cr3tP4        ! Keep <= 8 chars (VRRPv2 truncates beyond 8)
    }
    virtual_ipaddress {
        10.0.1.100/24 dev eth0    ! VIP managed via Netlink + GARP
    }
    track_script {
        chk_haproxy               ! Links vrrp_script to this instance
    }
}
```


### 8.2 Tata Bahasa `bpftrace`
- **Struktur:** `probe1, probe2 /filter_predicate/ { statements }`
- **Probe khusus:** `BEGIN` (berjalan saat start), `END` (berjalan saat keluar), `interval:s:1` (pengatur waktu berkala).
- **Bawaan:** `pid`, `tid`, `comm`, `kstack`, `ustack`, `nsecs`, `arg0..argN`, `retval`.
- **Peta:** Array asosiatif `@name[key] = count();` atau histogram pangkat 2 `@lat = hist(nsecs - @start[tid]);`. Peta secara otomatis dicetak pada `END`.

---

## 9. Instalasi dan Implementasi

### Memasang Alat Profil & HA

**Debian / Ubuntu:**

```bash
sudo apt update
sudo apt install -y sysstat linux-tools-common linux-tools-$(uname -r) bpftrace keepalived
# Enable sysstat historical sar collection
sudo sed -i 's/ENABLED="false"/ENABLED="true"/' /etc/default/sysstat
sudo systemctl enable --now sysstat
```


**RHEL / Rocky / AlmaLinux:**

```bash
sudo dnf install -y sysstat perf bpftrace keepalived
sudo systemctl enable --now sysstat keepalived
```


**Sistem Kernel yang Diperlukan untuk Pengikatan VIP yang Tetap Ada: **

```bash
# Allow services (HAProxy/Nginx) to bind to the VIP even when node is BACKUP
echo "net.ipv4.ip_nonlocal_bind = 1" | sudo tee /etc/sysctl.d/99-keepalived.conf
sudo sysctl --system
```


---

## 10. Verifikasi

1. **Alat Pembuatan Profil:**
   ``` pesta
   vmstat -t 1 3
   iostat -xz 1 2
   sudo perf stat -a -- tidur 1
   sudo bpftrace -e 'tracepoint:syscalls:sys_enter_openat { @[comm] = count(); } interval:s:2 { keluar(); }'
   ```
2. **Status VRRP yang Tetap:**
   ``` pesta
   sudo keepalived -t -f /etc/keepalived/keepalived.conf
   ip addr show dev eth0 # Konfirmasi 10.0.1.100/24 HANYA ada di MASTER
   sudo tcpdump -i eth0 -n proto 112 -c 3 # Amati iklan VRRP
   ```
3. **Verifikasi Cadangan & DR:** Verifikasi checksum pemulihan otomatis dan ukur durasi pemulihan aktual terhadap RTO.

---

## 11. Pemecahan masalah

### Metode Diagnostik Kinerja & Keandalan 10 Langkah
1. **Klasifikasikan gejalanya:** Apakah latensi, throughput, tingkat kesalahan (RED), atau penghentian host?
2. **Periksa metrik RED terlebih dahulu:** Konfirmasikan apakah masalahnya bersifat global atau terisolasi pada satu titik akhir/AZ.
3. **Jalankan daftar periksa USE Linux 60 detik:**
   - `uptime` (rata-rata beban vs jumlah vCPU)
   - `vmstat -t 1` (`r` > vCPUs = Saturasi CPU; `si`/`so` > 0 = memori terkuras; `wa` = I/O tunggu)
   - `iostat -xz 1` (lonjakan `await` dan `aqu-sz` = saturasi penyimpanan)
   - `sar -n DEV,TCP 1` (NIC turun/mentransmisi ulang)
4. **Periksa `dmesg -T`:** Cari OOM kill, reset NVMe/SCSI, atau tabel conntrack penuh (`nf_conntrack: table full`).
5. **Profil hotspot CPU:** `perf record -F 99 -a -g -- sleep 15` → buat Grafik Api.
6. **Profil latensi di luar CPU / I/O:** Gunakan `bpftrace` (`biolatency.bt`, `runqlat.bt`) jika CPU menganggur tetapi permintaannya lambat.
7. **Untuk masalah HA/VRRP, periksa antarmuka & firewall:** Apakah protokol IP `112` (VRRP) diperbolehkan antar rekan?
8. **Periksa split-brain:** Jalankan `ip addr` pada *keduanya* node yang masih hidup; jika keduanya memegang VIP, paket VRRP diblokir.
9. **Periksa status kuorum:** Untuk Raft/Patroni/etcd, kueri kesehatan anggota cluster (`etcdctl endpoint status`).
10. **Verifikasi cadangan DR:** Pastikan pengarsipan WAL atau replikasi snapshot tidak tertinggal dari RPO.

### Mode Kegagalan Umum
- **Dual-MASTER Split-Brain di Keepalive:** Firewall (`nftables`/`firewalld`) menghentikan proto `224.0.0.18` multicast `112`, atau VPC cloud memblokir multicast seluruhnya. *Perbaikan:* Izinkan proto `112` secara eksplisit dan gunakan `unicast_peer { <peer_ip> }` di `keepalived.conf` di jaringan cloud.
- **Silent Backup Rot:** Pencadangan dijalankan setiap hari dengan kode keluar `0`, namun menghasilkan arsip kosong atau dump DB yang rusak. *Perbaikan:* Tes pemulihan berkala otomatis ke dalam lingkungan pementasan yang terisolasi.

---

## 12. Keamanan

1. **Profiling Least Privilege:** `perf` dan `bpftrace` dapat membaca memori kernel dan memeriksa argumen proses. Batasi `kernel.perf_event_paranoid=2` (atau `3` di Debian) dalam produksi dan berikan `CAP_BPF`/`CAP_PERFMON` hanya kepada perkakas SRE resmi atau `sudo` pemecah kaca.
2. **Otentikasi VRRP:** Autentikasi VRRPv2 `PASS` mengirimkan kata sandi teks biasa 8 byte melalui kabel—ini mencegah kesalahan konfigurasi yang tidak disengaja, *bukan* spoofing berbahaya. Pisahkan lalu lintas VRRP pada VLAN manajemen/detak jantung khusus atau gunakan IPsec AH/ESP jika didukung.
3. **Cadangan DR yang Tidak Dapat Diubah:** Ransomware menargetkan repositori cadangan terlebih dahulu. Terapkan pencadangan **3-2-1** dengan **object-lock (WORM)** atau kredensial celah udara sehingga host produksi yang disusupi tidak dapat mengambil cuplikan riwayat `DELETE`.
4. **Radius Ledakan Rekayasa Kekacauan:** Selalu jalankan injeksi kesalahan dalam penahapan terlebih dahulu, terapkan kondisi pembatalan otomatis (jika pembakaran anggaran kesalahan melebihi ambang batas), dan batasi agen kekacauan melalui RBAC.

---

## 13. Rekayasa Lanjutan

### Postmortem Tanpa Cela (RCA)
Kesalahan manusia ("insinyur menjalankan `rm -rf`") tidak pernah menjadi penyebab utama—ini merupakan gejala hilangnya pagar pembatas. Dokumen RCA yang tidak bersalah:
1. **Dampak & Pembakaran SLO:** Durasi pasti, dampak pengguna, dan % anggaran kesalahan 30 hari yang digunakan.
2. **Garis Waktu (UTC):** Stempel waktu deteksi, eskalasi, mitigasi, dan resolusi.
3. **Faktor-Faktor yang Berkontribusi:** Kesenjangan teknis, arsitektural, dan proses (menggunakan "Bagaimana sistem mengizinkan hal ini?", bukan "Siapa yang melakukannya?").
4. **Item Tindakan Perbaikan:** Tiket rekayasa konkret dengan pemilik dan tanggal jatuh tempo (misalnya, tambahkan `--dry-run`, tambahkan pemeriksaan kuorum).

### Rekayasa Kekacauan & Hari Permainan
1. Tentukan **hipotesis kondisi tunak** (misalnya, "API p99 < 200 md dan 5xx < 0,1%").
2. Menyuntikkan kesalahan dunia nyata yang terkontrol (mematikan DB primer, memasukkan latensi jaringan 150 ms melalui `tc netem`, partisi 1 AZ).
3. Amati apakah failover otomatis, pemutus sirkuit, dan peringatan berfungsi dalam RTO/RPO.
4. Segera batalkan jika kondisi stabil menurun melampaui ambang batas keamanan.

---

## 14. Laboratorium Praktek

### Lab K2: Diagnosis Kemacetan Kinerja Linux & Injeksi Kesalahan Failover VRRP

1. **Tujuan Pembelajaran:** Mendiagnosis saturasi CPU dan I/O disk yang disimulasikan menggunakan `vmstat`, `iostat`, `perf`, dan `bpftrace`; konfigurasikan VIP Keepalive 2-node dan diagnosis kesalahan otak terpisah.
2. **Pengetahuan yang Diperlukan:** Proses Linux, `iproute2`, `systemd`, jaringan dasar.
3. **Lingkungan yang Diperlukan:** 2 VM Linux pada jembatan L2 bersama (`10.0.1.11` dan `10.0.1.12`) dengan `sysstat`, `perf`, `bpftrace`, `keepalived`, dan `stress-ng` terinstal.
4. **Topologi:**
   ```teks
   [Node 1: 10.0.1.11 (MASTER)] <---VRRP (proto 112)---> [Node 2: 10.0.1.12 (BACKUP)]
                 |
           VIP: 10.0.1.100/24
   ```
5. **Rencana Pengalamatan & Penamaan:** `node1` (`10.0.1.11/24`), `node2` (`10.0.1.12/24`), VIP (`10.0.1.100/24`).
6. **Kondisi Awal:** Kedua node dapat dijangkau melalui ICMP; `keepalived` belum dikonfigurasi.
7. **Tugas:**
   - **Bagian A (Performa):** Jalankan `stress-ng --cpu 4 --timeout 20s` di `node1`. Secara bersamaan amati `vmstat -t 1` (antrian `r`) dan ambil profil CPU dengan `perf record -F 99 -a -g -- sleep 10`.
   - **Bagian B (I/O):** Jalankan `stress-ng --hdd 2 --timeout 20s` dan amati `iostat -xz 1` (`aqu-sz`, `w_await`, `%util`) dan jumlah panggilan sistem `bpftrace`.
   - **Bagian C (HA):** Konfigurasikan `keepalived.conf` pada `node1` (prioritas 110) dan `node2` (prioritas 100) untuk VIP `10.0.1.100/24`.
8. **Perilaku yang Diharapkan:** `node1` memegang `10.0.1.100/24`; menghentikan `keepalived` di `node1` memindahkan VIP ke `node2` dalam waktu ~3,6 detik.
9. **Perintah Verifikasi:**
   ``` pesta
   ip -br addr show dev eth0 # Konfirmasi VIP di MASTER saja
   laporan kinerja --stdio | kepala -n 30
   ```
10. **Skenario Kegagalan (Injeksi Kesalahan yang Disengaja):**
    - **Kesalahan A (Otak Terpisah):** Pada `node2`, blokir protokol VRRP `112` (`sudo nft add rule inet filter input ip protocol 112 drop`). Amati *keduanya* `node1` dan `node2` mengklaim `10.0.1.100/24`.
    - **Kesalahan B (Pengikatan Non-Lokal Hilang):** Setel `net.ipv4.ip_nonlocal_bind=0` pada `node2` dan coba mulai layanan yang terikat secara eksplisit ke `10.0.1.100:8080` sementara `node2` adalah `BACKUP` → `Cannot assign requested address`.
11. **Panduan Mengatasi Masalah Sistematis:** Jalankan `tcpdump -i eth0 proto 112` di kedua node untuk melihat paket VRRP satu arah/yang dijatuhkan, memeriksa `nft list ruleset`, dan memverifikasi `sysctl net.ipv4.ip_nonlocal_bind`.
12. **Pembersihan dan Pemulihan:** Hapus aturan pelepasan `nft` yang disuntikkan, verifikasi `node2` menghasilkan VIP kembali ke `node1`, dan hapus file `perf.data` sementara.
13. **Eksperimen Lebih Lanjut:** Mengukur distribusi latensi `write` aktual selama `stress-ng --hdd 2` menggunakan `bpftrace -e 'tracepoint:syscalls:sys_enter_write { @s[tid]=nsecs; } tracepoint:syscalls:sys_exit_write /@s[tid]/ { @ns=hist(nsecs-@s[tid]); delete(@s[tid]); }'`.

---

## 15. Penilaian

| Tingkat | Fokus | Perintah Penilaian |
| :--- | :--- | :--- |
| **Level 1 (Ingat)** | Metodologi | Nyatakan kepanjangan USE dan RED dan berikan satu metrik Linux yang konkrit untuk setiap huruf. |
| **Level 2 (Pemahaman)** | SRE & Matematika Antrian | Layanan memiliki SLO ketersediaan bulanan (30 hari) sebesar 99,95%. Hitung anggaran kesalahan bulanan yang tepat dalam hitungan menit. Dengan menggunakan antrian M/M/1, jelaskan mengapa latensi meningkat tiga kali lipat ketika pemanfaatan meningkat dari 50% menjadi 83,3%. |
| **Tingkat 3 (Aplikasi)** | Pembuatan Profil CLI | Tulis satu baris `bpftrace` yang menghitung syscall `execve` per nama proses (`comm`) dan cetak peta saat keluar. |
| **Level 4 (Analisis)** | Pemecahan Masalah | `vmstat 1` menampilkan `r=18`, `b=0`, `us=95`, `wa=0` pada host 4-vCPU, sedangkan `iostat -xz 1` menampilkan `%util=1.0`. Identifikasi subsistem jenuh dan alat mana yang akan Anda jalankan selanjutnya untuk mengisolasi fungsi yang mengganggu. |
| **Level 5 (Sintesis)** | Desain HA & DR | Rancang arsitektur multi-AZ PostgreSQL + HAProxy aktif-pasif dengan RTO < 60 detik dan RPO < 5 detik, jelaskan cara Anda mencegah perpecahan otak dan cara Anda memvalidasi DR setiap triwulan melalui Hari Permainan. |

---

## 16. Referensi

- **Brendan Gregg:** *Kinerja Sistem: Perusahaan dan Cloud* (Edisi ke-2, Addison-Wesley, 2020) — Metode USE, Flame Graphs, eBPF/bpftrace.
- **Buku SRE Google:** *Rekayasa Keandalan Situs: Bagaimana Google Menjalankan Sistem Produksi* (Beyer, Jones, Petoff, Murphy; O'Reilly, 2016) — SLI, SLO, Anggaran Kesalahan, Postmortem yang Tidak Menyalahkan.
- **Little, J.D.C. (1961):** *Bukti Rumus Antrian: $L = \lambda W$*. Riset Operasi, 9(3), 383–387.
- **RFC 5798:** *Virtual Router Redundancy Protocol (VRRP) Versi 3 untuk IPv4 dan IPv6* (IETF, Maret 2010).
- **Dokumentasi Kernel Linux:** *eBPF & `perf_event_open`* (`Documentation/bpf/`, `man 2 perf_event_open`).
- **Halaman Manual Linux:** `perf(1)`, `perf-record(1)`, `bpftrace(8)`, `iostat(1)`, `vmstat(8)`, `sar(1)`, `keepalived(8)`, `keepalived.conf(5)`.
