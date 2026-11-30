---
i18n:
  source: subjects/monitoring-reliability/k2-performance-sre-disaster-recovery.md
  source_hash: 022df53b2dd0
  status: translated
---

# K2: Site Reliability Engineering, Analisis Performa, dan Pemulihan Bencana

**Domain:** K — Observabilitas, Rekayasa Keandalan & SRE  
**Status:** Complete  
**Prasyarat:** Observabilitas (`k1`), manajemen penyimpanan (`c2`), tuning kernel (`b2`).

---

## 1. Tantangan Rekayasa: Analisis Bottleneck Sistem dan Pemulihan Bencana Berdaya Tahan Tinggi

Membangun tumpukan infrastruktur perusahaan hanyalah setengah dari perjuangan; memastikan bahwa layanan dapat bertahan dari lonjakan beban ekstrem, degradasi penyimpanan, dan bencana regional yang tidak terduga adalah misi utama dari **Site Reliability Engineering (SRE)**. Ketika sebuah klaster tiba-tiba berhenti beroperasi di bawah 100.000 koneksi aktif, menebak akar penyebab masalah dengan mengubah parameter kernel secara acak atau me-reboot server adalah tindakan yang tidak dapat diterima.

Para engineer harus mendiagnosis sistem secara metodis menggunakan metodologi yang telah mapan:
1. **Metode USE (Brendan Gregg):** Untuk setiap sumber daya perangkat keras (CPU, memori, disk I/O, antarmuka jaringan), periksa **Utilization** (% waktu sibuk), **Saturation** (antrean permintaan), dan **Errors** (penghitung kesalahan perangkat keras/kernel).
2. **Metode RED (Tom Wilkie):** Untuk microservices berbasis permintaan, ukur **Rate** (permintaan per detik), **Errors** (permintaan yang gagal), dan **Duration** (distribusi latensi).
3. **Disaster Recovery (DR) & Kelangsungan Bisnis:** Menetapkan **Recovery Time Objective (RTO)** dan **Recovery Point Objective (RPO)** yang konkret yang didukung oleh runbook pemulihan bencana otomatis yang teruji.

Misi operasional kita dalam modul ini:
- Membangun suite diagnostik performa pada server Debian 12 di `10.0.1.10`.
- Menganalisis saturasi CPU, memori, penyimpanan blok, dan jaringan secara sistematis menggunakan `vmstat`, `mpstat`, `iostat`, `sar`, dan `perf`.
- Mengonfigurasi penangkapan crash dump kernel otomatis (`kdump` / `crash`) untuk mendiagnosis kernel panic.
- Membangun dan memvalidasi pipeline pencadangan dan pemulihan Disaster Recovery (DR) otomatis.
- Menyuntikkan anomali performa (kontensi kunci CPU, thrashing memori, await I/O tinggi), mendiagnosisnya via metode USE, dan memperbaikinya.

---

## 2. Langkah 1: Menginstal Alat Kinerja SRE dan Benchmarking

Masuk ke server `10.0.1.10` dan instal toolchain rekayasa performa:

```bash
sudo apt-get update && sudo apt-get install -y sysstat linux-perf bpfcc-tools stress-ng kexec-tools
```

### Memahami paket-paket yang diinstal

- `sysstat`: Menyediakan `iostat` (statistik I/O), `mpstat` (utilisasi CPU multi-prosesor), `pidstat` (metrik sumber daya per proses), dan `sar` (System Activity Reporter).
- `linux-perf`: Alat subsistem penghitung performa kernel Linux (`perf`), yang memungkinkan pemantauan performa perangkat keras, grafik flame on-CPU, dan tracepoint kernel.
- `bpfcc-tools`: Alat diagnostik Extended BPF (eBPF) untuk memeriksa distribusi latensi I/O (`biolatency`), pelacakan eksekusi (`execsnoop`), dan latensi koneksi TCP (`tcprtt`).
- `stress-ng`: Engine uji beban sintetis untuk menyimulasikan bottleneck CPU, memori, filesystem, dan peralihan konteks (context switch).
- `kexec-tools`: Mekanisme reboot kernel cepat dan kdump untuk menangkap snapshot memori fisik selama terjadi kernel panic.

Verifikasi bahwa pengumpulan data aktivitas sistem aktif:

```bash
sudo systemctl enable --now sysstat
sudo systemctl is-active sysstat
```

---

## 3. Langkah 2: Penerapan Praktis Metode USE (CPU, Memori, Penyimpanan, Jaringan)

Jalankan audit metode USE terstruktur di empat sumber daya perangkat keras utama.

### 1. Analisis CPU: mpstat dan pidstat

Periksa utilisasi CPU per-core di semua core logis:

```bash
mpstat -P ALL 1 3
```

### Memahami metrik mpstat

- `%usr`: Persentase CPU yang mengeksekusi kode tingkat pengguna tanpa prioritas nice.
- `%sys`: Persentase CPU yang mengeksekusi system call kernel. Nilai `%sys` yang tinggi (> 20%) menunjukkan context switch yang berlebihan, kontensi kunci, atau syscall I/O yang terlalu banyak.
- `%iowait`: Persentase waktu core CPU menganggur sambil menunggu permintaan I/O disk yang belum terselesaikan.
- `%idle`: Persentase waktu CPU tidak memiliki pekerjaan yang dijadwalkan.

Sekarang identifikasi proses spesifik mana yang mendorong konsumsi CPU:

```bash
pidstat 1 3
```

- Menampilkan PID yang tepat, `%usr`, `%system`, dan nama perintah biner.

---

### 2. Memori & Memori Virtual: vmstat

Periksa alokasi memori, laju paging, dan status thread sistem:

```bash
vmstat -w 1 5
```

### Memahami kolom vmstat

- `procs`:
  - `r` (Run queue): Jumlah thread yang dapat dijalankan (runnable) yang menunggu giliran core CPU. Jika `r` secara konsisten melebihi jumlah core CPU fisik, sistem mengalami **saturasi**.
  - `b` (Blocked): Jumlah thread yang ditempatkan dalam tidur tanpa interupsi (`D` state), biasanya menunggu I/O disk blok.
- `memory`:
  - `swpd`: Jumlah memori virtual yang di-swap ke disk.
  - `free`: DRAM yang belum dialokasikan.
  - `buff` dan `cache`: Memori yang digunakan oleh kernel Linux untuk metadata VFS dan cache halaman.
- `swap`:
  - `si` (Swap-in) dan `so` (Swap-out): **Metrik kesehatan memori yang paling krusial.** Jika `si` atau `so` bernilai lebih besar dari nol secara terus-menerus, mesin mengalami thrashing—secara konstan memindahkan halaman proses aktif ke disk, yang menyebabkan degradasi latensi parah!

---

### 3. I/O Penyimpanan Blok: iostat

Periksa kedalaman antrean pengontrol penyimpanan dan latensi layanan:

```bash
iostat -xz 1 3
```

### Memahami metrik iostat

- `r/s` dan `w/s`: Permintaan baca dan tulis yang diselesaikan per detik (IOPS).
- `r_await` dan `w_await`: Rata-rata waktu (dalam milidetik) bagi permintaan baca/tulis untuk dilayani (termasuk waktu tunggu antrean dan waktu transfer disk). Nilai di atas 15–20 ms menunjukkan adanya bottleneck penyimpanan.
- `aqu-sz` (Average Queue Size): Jumlah rata-rata permintaan yang menunggu di antrean penjadwal perangkat.
- `%util`: Persentase waktu berlalu di mana perangkat sibuk melayani permintaan. Nilai mendekati 100% menunjukkan bahwa perangkat blok telah jenuh (saturated).

---

## 4. Langkah 3: Mengonfigurasi Kernel Crash Dumps (kdump / /etc/default/kdump-tools)

Ketika kernel produksi mengalami panic akibat kerusakan hardware atau bug driver kernel, sistem akan membeku seketika. Pencatatan log standar tidak dapat menulis ke disk karena lapisan filesystem telah terganggu. **Kdump** memecahkan masalah ini dengan menggunakan `kexec` untuk me-boot "kernel capture" minimal sekunder di dalam memori fisik yang telah dipesan sebelumnya, lalu membuang (dump) RAM fisik kernel yang panic ke disk (`/var/crash/`) untuk analisis post-mortem.

Konfigurasikan memori cadangan di `/etc/default/grub.d/kdump.cfg`:

```bash
sudo mkdir -p /etc/default/grub.d
echo 'GRUB_CMDLINE_LINUX_DEFAULT="$GRUB_CMDLINE_LINUX_DEFAULT crashkernel=256M"' | sudo tee /etc/default/grub.d/kdump.cfg
sudo update-grub
```

Konfigurasikan alat kdump di `/etc/default/kdump-tools`:

```bash
sudo tee /etc/default/kdump-tools << 'EOF' > /dev/null
USE_KDUMP=1
KDUMP_SYSCTL="kernel.panic_on_oops=1"
KDUMP_COREDIR="/var/crash"
EOF
```

### Memahami konfigurasi yang baru saja dibuat baris demi baris

- `crashkernel=256M`: Menginstruksikan kernel Linux utama saat boot untuk mengarantina 256 MiB DRAM fisik secara terisolasi, mencegah OS utama menyentuhnya. Memori bersih yang dijamin ini dicadangkan secara eksklusif untuk capture kernel.
- `USE_KDUMP=1`: Mengaktifkan layanan systemd kdump otomatis.
- `kernel.panic_on_oops=1`: Memaksa kernel untuk langsung panic ketika menemui oops kernel yang tidak terduga, memicu kdump daripada melanjutkan operasi dalam kondisi tidak stabil dan rusak.
- `KDUMP_COREDIR="/var/crash"`: Direktori tempat crash dump terkompresi (`vmcore`) disimpan.

Verifikasi status kdump:

```bash
sudo kdump-config status
```

Output yang diharapkan:
```
current state   : ready to kdump
kexec_crash loaded: yes
```

---

## 5. Langkah 4: Membangun Pipeline Disaster Recovery (DR) Otomatis

Strategi Pemulihan Bencana perusahaan memerlukan pencadangan status otomatis dan terverifikasi yang memenuhi:
- **RPO (Recovery Point Objective):** Batas usia maksimum file yang dapat ditoleransi untuk dipulihkan (misalnya 24 jam).
- **RTO (Recovery Time Objective):** Batas durasi maksimum yang dapat ditoleransi untuk memulihkan ketersediaan layanan (misalnya 30 menit).

Buat skrip otomasi pemulihan bencana produksi `/usr/local/bin/sre-dr-backup.sh`:

```bash
sudo nano /usr/local/bin/sre-dr-backup.sh
```

Masukkan skrip tepat berikut ke dalam file:

```bash
#!/usr/bin/env bash
# ==============================================================================
# /usr/local/bin/sre-dr-backup.sh - Enterprise Disaster Recovery Backup Engine
# ==============================================================================
set -euo pipefail

readonly BACKUP_DIR="/var/backups/disaster-recovery"
readonly TIMESTAMP="$(date +%Y%m%d_%H%M%S)"
readonly ARCHIVE_NAME="dr-manifest-${TIMESTAMP}.tar.gz"
readonly MANIFEST_FILE="${BACKUP_DIR}/manifest-${TIMESTAMP}.sha256"

mkdir -p "${BACKUP_DIR}"

echo "[$(date)] Starting automated Disaster Recovery snapshot..."

# 1. Capture Essential System Configuration and State
readonly TMP_DIR="$(mktemp -d /tmp/dr-backup.XXXXXX)"
cleanup() {
    rm -rf "${TMP_DIR}"
}
trap cleanup EXIT INT TERM

# Export network, partition, and package manifests
ip route show > "${TMP_DIR}/routes.txt"
ip addr show > "${TMP_DIR}/ip_addrs.txt"
lsblk -o NAME,UUID,FSTYPE,SIZE,MOUNTPOINT > "${TMP_DIR}/storage_layout.txt"
dpkg --get-selections > "${TMP_DIR}/dpkg_packages.txt"

# Export system configuration
cp -a /etc "${TMP_DIR}/etc_backup"

# 2. Build Compressed Archive
tar -czf "${BACKUP_DIR}/${ARCHIVE_NAME}" -C "${TMP_DIR}" .

# 3. Calculate Cryptographic Integrity Checksum
sha256sum "${BACKUP_DIR}/${ARCHIVE_NAME}" > "${MANIFEST_FILE}"

# 4. Enforce Retention Policy (Keep last 7 daily archives)
find "${BACKUP_DIR}" -type f -name "dr-manifest-*.tar.gz" -mtime +7 -delete
find "${BACKUP_DIR}" -type f -name "manifest-*.sha256" -mtime +7 -delete

echo "[$(date)] Disaster Recovery archive created: ${BACKUP_DIR}/${ARCHIVE_NAME}"
echo "[$(date)] Integrity checksum: $(cat "${MANIFEST_FILE}")"
exit 0
```

Buat skrip dapat dieksekusi:

```bash
sudo chmod 750 /usr/local/bin/sre-dr-backup.sh
```

Jalankan uji coba pencadangan pemulihan bencana:

```bash
sudo /usr/local/bin/sre-dr-backup.sh
ls -lh /var/backups/disaster-recovery/
```

Verifikasi integritas arsip:

```bash
sha256sum -c /var/backups/disaster-recovery/manifest-*.sha256
```

Output: `dr-manifest-...: OK`.

---

## 6. Langkah 5: Break It, Diagnose It, Fix It (Rekayasa Kegagalan)

---

### Skenario Kegagalan 1: Kontensi Kunci CPU Menyimulasikan Kejenuhan Antrean Run Queue

**Kesalahan yang Disuntikkan:**  
Seorang engineer menjalankan komputasi multi-threaded yang salah konfigurasi yang memunculkan 64 pekerja aktif pada sistem dengan 2 core fisik:

```bash
stress-ng --cpu 64 --cpu-method matrixprod --timeout 30s &
```

**Gejala yang Teramati:**  
Latensi sistem melonjak seketika. Ketikan keyboard di SSH terasa mengalami lag yang nyata.

**Prosedur Diagnostik:**  
1. Jalankan `vmstat 1 3`:
   ```bash
   vmstat 1 3
   ```
   Perhatikan bahwa kolom `r` (run queue) melonjak ke angka 64!
2. Pahami metrik tersebut: Core fisik yang tersedia adalah 2, namun 64 thread berebut giliran eksekusi. CPU mengalami **kejenuhan (saturasi)** parah.
3. Jalankan `mpstat -P ALL 1 2`:
   Perhatikan bahwa `%usr` bernilai 100% di semua core.

**Solusi:**  
1. Hentikan atau atur ulang prioritas nice pada beban kerja yang bermasalah:
   ```bash
   sudo pkill -9 stress-ng
   ```
2. Dalam arsitektur produksi, isolasi beban kerja batch menggunakan batasan CPU systemd (`CPUQuota=50%`) atau cgroups kontainer (`--cpus=1.0`).

---

### Skenario Kegagalan 2: Memory Thrashing Akibat Paging Swap Tanpa Batas

**Kesalahan yang Disuntikkan:**  
Sebuah proses yang tidak dibatasi mengalokasikan memori virtual melebihi kapasitas RAM fisik, memicu aktivitas swap thrashing:

```bash
stress-ng --vm 2 --vm-bytes 95% --timeout 30s &
```

**Gejala yang Teramati:**  
Latensi I/O disk meroket tinggi. Sistem menjadi benar-benar tidak responsif.

**Prosedur Diagnostik:**  
1. Amati output `vmstat 1 5`:
   ```bash
   vmstat 1 5
   ```
   Lihat kolom `si` (swap-in) dan `so` (swap-out):
   ```
   si   so
   1024 4096
   2048 8192
   ```
   Nilai pada kolom `si`/`so` mencapai ribuan kilobyte per detik! Subsistem memori kernel terus-menerus memindahkan memori anonim ke disk secara paksa.

**Solusi:**  
1. Hentikan paksa proses yang rakus memori tersebut:
   ```bash
   sudo pkill -9 stress-ng
   ```
2. Verifikasi bahwa nilai `si` dan `so` kembali ke nol:
   ```bash
   vmstat 1 2
   ```
3. Tetapkan batas memori cgroups yang agresif (`MemoryMax=`) untuk memastikan proses liar dihentikan oleh OOM killer sebelum merusak performa interaktif di seluruh sistem.

---

## 7. Langkah 6: Tantangan Penguasaan Praktis & Kriteria Penerimaan

Tulis skrip triage performa SRE otomatis `/usr/local/bin/sre-triage.sh`:

1. **Persyaratan:**
   - Mengevaluasi kejenuhan run queue CPU (`vmstat` `r` > jumlah core CPU fisik).
   - Mengevaluasi thrashing memori (`si` atau `so` > 0).
   - Mengevaluasi latensi disk (`iostat` `await` > 20 ms).
   - Jika ada sumber daya yang melanggar batas operasional, keluarkan peringatan: `SRE WARNING: Resource <resource> saturated!`.
   - Mencatat snapshot performa komprehensif ke `/var/log/sre-triage.log`.
   - Keluar dengan status `0` jika sehat, atau `1` jika terdeteksi kejenuhan.

### Implementasi Skrip

```bash
sudo nano /usr/local/bin/sre-triage.sh
```

Masukkan skrip berikut ke dalam file:

```bash
#!/usr/bin/env bash
set -euo pipefail

LOG_FILE="/var/log/sre-triage.log"
CPU_CORES=$(nproc)
SATURATED=0

echo "[$(date)] Starting SRE USE method performance triage..." | tee -a "$LOG_FILE"

# 1. Check CPU Saturation
RUN_QUEUE=$(vmstat 1 2 | tail -n 1 | awk '{print $1}')
if [ "$RUN_QUEUE" -gt "$CPU_CORES" ]; then
    echo "[WARNING] CPU Saturation detected! Run queue: $RUN_QUEUE (Physical cores: $CPU_CORES)" | tee -a "$LOG_FILE"
    SATURATED=1
else
    echo "[OK] CPU run queue healthy: $RUN_QUEUE / $CPU_CORES cores." | tee -a "$LOG_FILE"
fi

# 2. Check Memory Thrashing
SWAP_ACTIVITY=$(vmstat 1 2 | tail -n 1 | awk '{print $7 + $8}')
if [ "$SWAP_ACTIVITY" -gt 0 ]; then
    echo "[WARNING] Memory Thrashing detected! Active swap paging (si+so): $SWAP_ACTIVITY KB/s" | tee -a "$LOG_FILE"
    SATURATED=1
else
    echo "[OK] Memory paging healthy. Swap activity: 0 KB/s." | tee -a "$LOG_FILE"
fi

# 3. Check Disk Latency
DISK_AWAIT=$(iostat -x 1 2 | awk '/^(sd|vd|nvme)/ {print $10}' | head -n 1 || echo "0")
DISK_AWAIT_INT=${DISK_AWAIT%.*}
if [ "${DISK_AWAIT_INT:-0}" -gt 20 ]; then
    echo "[WARNING] Disk I/O Saturation detected! Await latency: ${DISK_AWAIT}ms" | tee -a "$LOG_FILE"
    SATURATED=1
else
    echo "[OK] Disk latency healthy: ${DISK_AWAIT:-0}ms." | tee -a "$LOG_FILE"
fi

echo "[$(date)] SRE performance triage completed." | tee -a "$LOG_FILE"

if [ "$SATURATED" -gt 0 ]; then
    echo "Performance saturation detected." >&2
    exit 1
fi

echo "All system resources within operational SRE bounds."
exit 0
```

Buat skrip dapat dieksekusi:

```bash
sudo chmod 750 /usr/local/bin/sre-triage.sh
```

Jalankan dan uji skrip:

```bash
sudo /usr/local/bin/sre-triage.sh && echo "Triage exit code: $?"
cat /var/log/sre-triage.log
```

Output yang diharapkan:
```
[OK] CPU run queue healthy: ... / ... cores.
[OK] Memory paging healthy. Swap activity: 0 KB/s.
[OK] Disk latency healthy: ...ms.
All system resources within operational SRE bounds.
Triage exit code: 0
```
Diagnostik performa SRE, instrumentasi crash dump kernel, dan otomasi pemulihan bencana telah beroperasi secara penuh.
