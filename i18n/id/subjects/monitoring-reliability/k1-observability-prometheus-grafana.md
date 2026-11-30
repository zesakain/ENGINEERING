---
i18n:
  source: subjects/monitoring-reliability/k1-observability-prometheus-grafana.md
  source_hash: 4fb9629c11d4
  status: translated
---

# K1: Observabilitas Enterprise, Metrik Prometheus, dan Telemetri Grafana

**Domain:** K — Observabilitas, Rekayasa Keandalan & SRE  
**Status:** Complete  
**Prasyarat:** Administrasi sistem (`c1`), inspeksi socket & jaringan (`d3`), metrik proses (`b2`).

---

## 1. Tantangan Rekayasa: Telemetri Proaktif dan Pemantauan Black-Box vs White-Box

Dalam infrastruktur enterprise multi-tier yang kompleks, sistem dapat mengalami kegagalan secara tersembunyi (silent failures). Sebuah layanan web mungkin terus merespons dengan kode HTTP 200 OK sementara antrean koneksi database di latar belakang terus mendekati titik jenuh. Server mail mungkin terus menerima amplop SMTP sementara latensi penulisan disk pada partisi spool-nya memburuk dari 2 milidetik menjadi 15 detik. Jika tim operasi hanya mengandalkan keluhan reaktif dari pengguna, pemadaman layanan (outages) dapat berlangsung berjam-jam sebelum akar masalahnya teridentifikasi.

Site Reliability Engineering (SRE) modern memecahkan masalah ini melalui **Observabilitas White-Box dan Black-Box**:
1. **Pemantauan White-Box (Metrik Internal):** Memeriksa status internal perangkat lunak melalui endpoint metrik terstruktur (`/metrics`) yang mengekspos counters, gauges, dan histograms.
2. **Pengumpulan Metrik Berbasis Tarik / Pull-Based (Prometheus):** Time-series database (TSDB) berkinerja tinggi yang melakukan scrape pada endpoint metrik HTTP secara berkala, menyimpan model data multi-dimensi dengan label kunci-nilai, dan mengevaluasi aturan peringatan menggunakan bahasa PromQL.
3. **Pemberian Peringatan yang Dapat Ditindaklanjuti (Alertmanager):** Melakukan deduplikasi, pengelompokan (grouping), dan perutean peringatan untuk mencegah kelelahan peringatan (alert fatigue).
4. **Analisis Visual (Grafana):** Menyusun dashboard terpadu yang menampilkan saturasi sistem, tingkat kesalahan (errors), dan throughput secara real-time.

Misi operasional kita dalam modul ini:
- Men-deploy tumpukan observabilitas lengkap pada server Debian 12 di `10.0.1.10`: Prometheus TSDB, Node Exporter, dan Alertmanager.
- Mengonfigurasi scrape jobs untuk seluruh node infrastruktur internal (`firewall`, `int-mail`, `web-lb`, `web-01`, `web-02`).
- Menulis aturan peringatan Prometheus (`/etc/prometheus/alert.rules.yml`) yang menargetkan saturasi CPU, kehabisan ruang disk, dan downtime layanan.
- Mengonfigurasi perutean Alertmanager, pengelompokan, dan notifikasi webhook.
- Mengkueri deret waktu Prometheus menggunakan PromQL dan membangun visualisasi telemetri Grafana.
- Menyuntikkan kegagalan sistem (lonjakan CPU, kepenuhan disk, target scrape offline), mengamati pipeline peringatan, dan memperbaikinya.

---

## 2. Langkah 1: Menginstal Paket Prometheus, Node Exporter, dan Alertmanager

Masuk ke server monitoring `10.0.1.10` dan instal toolchain observabilitas Prometheus:

```bash
sudo apt-get update && sudo apt-get install -y prometheus prometheus-node-exporter prometheus-alertmanager curl jq
```

### Memahami paket-paket yang diinstal

- `prometheus`: Engine database deret waktu (TSDB) inti, penjadwal scrape, dan evaluator kueri PromQL.
- `prometheus-node-exporter`: Pengumpul metrik tingkat host yang mengekspos statistik hardware, kernel, jaringan, dan filesystem via HTTP `/metrics`.
- `prometheus-alertmanager`: Menangani peringatan yang dikirim oleh Prometheus, mengelola deduplikasi, pengelompokan, pembungkaman (silencing), dan perutean notifikasi.
- `jq`: Pemroses JSON command-line yang digunakan untuk mengkueri endpoint REST API Prometheus.

Verifikasi bahwa Node Exporter mengekspos metrik kernel mentah pada port TCP 9100:

```bash
curl -s http://127.0.0.1:9100/metrics | head -n 15
```

Output yang diharapkan:
```
# HELP go_gc_duration_seconds A summary of the pause durations of garbage collection cycles.
# TYPE go_gc_duration_seconds summary
...
# HELP node_cpu_seconds_total Seconds the CPUs spent in each mode.
# TYPE node_cpu_seconds_total counter
node_cpu_seconds_total{cpu="0",mode="idle"} 12480.52
```

---

## 3. Langkah 2: Mengonfigurasi Target Scrape Prometheus (/etc/prometheus/prometheus.yml)

Prometheus menggunakan konfigurasi YAML deklaratif yang mendefinisikan interval scrape global, file aturan, dan grup target.

Buka file `/etc/prometheus/prometheus.yml`:

```bash
sudo nano /etc/prometheus/prometheus.yml
```

Masukkan konfigurasi produksi tepat berikut ke dalam file:

```yaml
# /etc/prometheus/prometheus.yml - Enterprise Monitoring Configuration

global:
  scrape_interval: 15s
  evaluation_interval: 15s
  scrape_timeout: 10s

# Alertmanager notification gateway
alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - '127.0.0.1:9093'

# Alerting rule definitions
rule_files:
  - '/etc/prometheus/alert.rules.yml'

# Scrape targets across infrastructure topology
scrape_jobs:
  - job_name: 'prometheus'
    static_configs:
      - targets: ['127.0.0.1:9090']

  - job_name: 'node_exporter'
    static_configs:
      - targets:
          - '127.0.0.1:9100'        # monitoring / int-mail (10.0.1.10)
          - '10.0.1.254:9100'       # firewall
          - '10.0.2.10:9100'        # web-lb
          - '10.0.2.11:9100'        # web-01
          - '10.0.2.12:9100'        # web-02
        labels:
          environment: 'production'
          datacenter: 'nusantara-dc1'

  - job_name: 'nginx_web'
    metrics_path: '/stub_status'
    static_configs:
      - targets: ['10.0.2.10:80']
```

### Memahami konfigurasi yang baru saja dibuat baris demi baris

- `global.scrape_interval: 15s`: Prometheus mengambil sampel metrik dari setiap endpoint target setiap 15 detik.
- `global.evaluation_interval: 15s`: Prometheus mengevaluasi semua ekspresi peringatan di dalam `rule_files` setiap 15 detik.
- `alerting.alertmanagers`: Mendeklarasikan ke mana peringatan diteruskan saat ekspresi bernilai benar (firing). `127.0.0.1:9093` adalah daemon Alertmanager lokal.
- `scrape_jobs`: Mendefinisikan grup pengumpulan metrik independen.
  - `job_name: 'node_exporter'`: Melakukan scrape pada seluruh node enterprise di topologi Proxmox kita.
  - `labels`: Menyuntikkan metadata multi-dimensi (`environment: production`) ke dalam setiap metrik yang dikumpulkan dari target tersebut, memungkinkan pemfilteran klaster yang fleksibel di PromQL.

Validasi sintaks YAML Prometheus sebelum me-restart layanan:

```bash
promtool check config /etc/prometheus/prometheus.yml
```

### Memahami perintah validasi

- `promtool check config`: Kompiler dan validator sintaks resmi untuk Prometheus. Perintah ini memeriksa struktur YAML, memvalidasi format URI target scrape, dan memeriksa kesalahan indentasi. Jika bersih, ia menghasilkan output `SUCCESS: 0 rule files found` dan keluar dengan kode 0.

---

## 4. Langkah 3: Menulis Aturan Peringatan yang Dapat Ditindaklanjuti (/etc/prometheus/alert.rules.yml)

Buat definisi aturan peringatan di `/etc/prometheus/alert.rules.yml`:

```bash
sudo nano /etc/prometheus/alert.rules.yml
```

Masukkan konfigurasi tepat berikut ke dalam file:

```yaml
# /etc/prometheus/alert.rules.yml - Enterprise SRE Alert Rules

groups:
  - name: infrastructure_alerts
    rules:
      # Alert: Host Down / Unreachable
      - alert: InstanceDown
        expr: up == 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "Instance {{ $labels.instance }} is down"
          description: "{{ $labels.instance }} of job {{ $labels.job }} has been unreachable for more than 1 minute."

      # Alert: High CPU Saturation
      - alert: HostHighCpuLoad
        expr: 100 - (avg by(instance) (rate(node_cpu_seconds_total{mode="idle"}[2m])) * 100) > 85
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "High CPU utilization on {{ $labels.instance }}"
          description: "CPU load on {{ $labels.instance }} has exceeded 85% for over 2 minutes (Current: {{ $value | printf \"%.2f\" }}%)."

      # Alert: Disk Space Exhaustion (< 10% free)
      - alert: HostDiskFillingUp
        expr: (node_filesystem_free_bytes{mountpoint="/"}) / (node_filesystem_size_bytes{mountpoint="/"}) * 100 < 10
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "Root filesystem on {{ $labels.instance }} running out of disk space"
          description: "Free disk space on {{ $labels.instance }} root partition is under 10% (Current: {{ $value | printf \"%.2f\" }}%)."
```

### Memahami konfigurasi yang baru saja dibuat baris demi baris

- `expr: up == 0`: `up` adalah metrik gauge sintetis yang dihasilkan Prometheus pada setiap proses scrape. Nilai `1` berarti scrape berhasil; `0` berarti host mengalami batas waktu habis (timeout) atau koneksi ditolak.
- `for: 1m`: Kondisi harus terus bernilai benar selama 1 menit penuh sebelum statusnya beralih dari `Pending` menjadi `Firing`. Hal ini meniadakan alarm palsu (false alarms) yang disebabkan oleh fluktuasi jaringan sesaat.
- `expr: 100 - (avg by(instance) (rate(node_cpu_seconds_total{mode="idle"}[2m])) * 100) > 85`:
  - `node_cpu_seconds_total{mode="idle"}`: Counter yang mengukur total detik CPU berada dalam mode menganggur (idle).
  - `rate(...[2m])`: Menghitung laju perubahan per detik pada sliding window 2 menit.
  - `avg by(instance)`: Menghitung rata-rata di seluruh core CPU pada sebuah host.
  - Mengurangkannya dari 100 menghasilkan persentase CPU aktual yang digunakan oleh beban kerja nyata.
- `annotations`: Data kontekstual yang disuntikkan ke dalam notifikasi peringatan. Menggunakan Go template (`{{ $labels.instance }}`) untuk menampilkan node yang terpengaruh secara dinamis.

Validasi sintaks aturan peringatan:

```bash
promtool check rules /etc/prometheus/alert.rules.yml
```

Output: `SUCCESS: 3 rules found`.

Terapkan konfigurasi dengan me-restart Prometheus:

```bash
sudo systemctl restart prometheus
sudo systemctl is-active prometheus
```

---

## 5. Langkah 4: Mengonfigurasi Perutean Alertmanager (/etc/prometheus/alertmanager.yml)

Alertmanager menerima peringatan dari Prometheus, melakukan deduplikasi event yang identik, mengelompokkan peringatan terkait antar-host ke dalam satu kelompok notifikasi, dan mengirimkannya.

Buka file `/etc/prometheus/alertmanager.yml`:

```bash
sudo nano /etc/prometheus/alertmanager.yml
```

Masukkan konfigurasi ini ke dalam file:

```yaml
# /etc/prometheus/alertmanager.yml - Enterprise Alert Routing

global:
  resolve_timeout: 5m

route:
  group_by: ['alertname', 'environment']
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  receiver: 'sysops_webhook'

receivers:
  - name: 'sysops_webhook'
    webhook_configs:
      - url: 'http://127.0.0.1:9099/alert'
        send_resolved: true
```

### Memahami konfigurasi yang baru saja dibuat baris demi baris

- `group_by: ['alertname', 'environment']`: Jika 10 instance gagal secara bersamaan selama insiden pemadaman switch jaringan, Alertmanager menggabungkan ke-10 peringatan `InstanceDown` tersebut ke dalam satu notifikasi daripada membombardir engineer yang bertugas dengan 10 notifikasi terpisah.
- `group_wait: 30s`: Menunggu 30 detik setelah peringatan pertama tiba untuk mengumpulkan peringatan lain yang terkait sebelum mengirimkan notifikasi awal.
- `repeat_interval: 4h`: Jika suatu peringatan tetap berada dalam status firing tanpa diselesaikan atau dibisukan, Alertmanager menunggu 4 jam sebelum mengirimkan notifikasi pengingat kembali.
- `send_resolved: true`: Mengirimkan pesan pemulihan otomatis ketika kondisi pemicu peringatan telah teratasi (`[RESOLVED]`).

Restart Alertmanager:

```bash
sudo systemctl restart prometheus-alertmanager
sudo systemctl is-active prometheus-alertmanager
```

---

## 6. Langkah 5: Menginterogasi Metrik Prometheus via PromQL

Kueri HTTP API Prometheus untuk memverifikasi status target:

```bash
curl -s http://127.0.0.1:9090/api/v1/targets | jq -r '.data.activeTargets[] | {job: .labels.job, instance: .labels.instance, health: .health}'
```

Jalankan kueri PromQL langsung dari command-line:

1. **Kueri Waktu Aktif Host dalam Hari:**
   ```bash
   curl -s -G --data-urlencode 'query=node_time_seconds - node_boot_time_seconds' http://127.0.0.1:9090/api/v1/query | jq .data.result
   ```

2. **Kueri Persentase Utilisasi Memori Saat Ini:**
   ```bash
   curl -s -G --data-urlencode 'query=(1 - (node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)) * 100' http://127.0.0.1:9090/api/v1/query | jq .data.result
   ```

3. **Periksa Peringatan Aktif yang Sedang Firing:**
   ```bash
   curl -s http://127.0.0.1:9090/api/v1/alerts | jq .data.alerts
   ```

---

## 7. Langkah 6: Break It, Diagnose It, Fix It (Rekayasa Kegagalan)

---

### Skenario Kegagalan 1: Kesalahan Sintaks Aturan Peringatan Menghentikan Engine Prometheus

**Kesalahan yang Disuntikkan:**  
Seorang engineer menulis aturan peringatan dengan kurung siku yang tidak tertutup atau kata kunci PromQL yang tidak valid:

```bash
echo "      - alert: BadAlert" | sudo tee -a /etc/prometheus/alert.rules.yml
echo "        expr: node_cpu_seconds_total{mode=}" | sudo tee -a /etc/prometheus/alert.rules.yml
sudo systemctl restart prometheus
```

**Gejala yang Teramati:**  
Prometheus memasuki status gagal (failed) dan crash:

```bash
systemctl status prometheus
```

Output:
```
Active: failed (Result: exit-code)
```

**Prosedur Diagnostik:**  
1. Jalankan `promtool check rules` untuk menemukan letak kesalahan:
   ```bash
   promtool check rules /etc/prometheus/alert.rules.yml
   ```
   Output: `FAILED: unexpected end of input in label selector at char ...`.
2. Periksa log `journalctl -u prometheus -e --no-pager` yang mengonfirmasi letak kesalahan parsing.

**Solusi:**  
Hapus baris aturan yang tidak valid dan validasi kembali dengan `promtool`:

```bash
sudo sed -i '/BadAlert/d' /etc/prometheus/alert.rules.yml
sudo sed -i '/node_cpu_seconds_total{mode=}/d' /etc/prometheus/alert.rules.yml
promtool check rules /etc/prometheus/alert.rules.yml
sudo systemctl restart prometheus
systemctl is-active prometheus
```
Output: `active`.

---

### Skenario Kegagalan 2: Port Target Terblokir Memicu Peringatan InstanceDown

**Kesalahan yang Disuntikkan:**  
Aturan firewall atau layanan yang mati menyebabkan Node Exporter pada `10.0.2.10` berhenti merespons:

```bash
sudo nft add rule inet filter input tcp dport 9100 drop
```

**Gejala yang Teramati:**  
Dalam 15 detik, Prometheus menandai status target menjadi `health: down`. Setelah 1 menit (`for: 1m`), peringatan mulai aktif (firing):

```bash
curl -s http://127.0.0.1:9090/api/v1/alerts | jq -r '.data.alerts[] | select(.labels.alertname=="InstanceDown")'
```

Output mengonfirmasi:
```json
{
  "labels": {
    "alertname": "InstanceDown",
    "instance": "127.0.0.1:9100",
    "severity": "critical"
  },
  "state": "firing"
}
```

**Prosedur Diagnostik:**  
1. Uji konektivitas TCP mentah dari node pemantau:
   ```bash
   nc -zv 127.0.0.1 9100
   ```
   Perhatikan bahwa koneksi mengalami batas waktu (timeout).
2. Periksa aturan filter firewall:
   ```bash
   sudo nft list ruleset | grep 9100
   ```

**Solusi:**  
Hapus aturan firewall yang memblokir:

```bash
sudo nft delete rule inet filter input handle 10
```
Dalam waktu 15 detik, Prometheus pulih: `up == 1`. Setelah evaluasi berikutnya, status peringatan kembali menjadi resolved.

---

## 8. Langkah 7: Tantangan Penguasaan Praktis & Kriteria Penerimaan

Tulis skrip pemantauan tumpukan observabilitas produksi `/usr/local/bin/check-observability-stack.sh`:

1. **Persyaratan:**
   - Memverifikasi layanan systemd `prometheus`, `prometheus-node-exporter`, dan `prometheus-alertmanager` berstatus `active`.
   - Memverifikasi socket pada port `9090` (Prometheus), `9100` (Node Exporter), dan `9093` (Alertmanager) mendengarkan.
   - Mengkueri API Prometheus untuk memverifikasi bahwa target node exporter lokal (`127.0.0.1:9100`) memiliki status `health: up`.
   - Mencatat hasil verifikasi ke `/var/log/observability-audit.log`.
   - Keluar dengan status `0` jika kondisi sehat, atau `1` jika terjadi error.

### Implementasi Skrip

```bash
sudo nano /usr/local/bin/check-observability-stack.sh
```

Masukkan skrip berikut ke dalam file:

```bash
#!/usr/bin/env bash
set -euo pipefail

LOG_FILE="/var/log/observability-audit.log"
echo "[$(date)] Starting Observability Stack Health Audit..." | tee -a "$LOG_FILE"

# 1. Check Service Status
for svc in prometheus prometheus-node-exporter prometheus-alertmanager; do
    if ! systemctl is-active --quiet "$svc"; then
        echo "[ERROR] Service $svc is not running!" | tee -a "$LOG_FILE"
        exit 1
    fi
    echo "[OK] Service $svc is active." | tee -a "$LOG_FILE"
done

# 2. Check Sockets
for port in 9090 9100 9093; do
    if ! ss -lnt | grep -q ":$port "; then
        echo "[ERROR] Port $port is not listening!" | tee -a "$LOG_FILE"
        exit 1
    fi
    echo "[OK] Socket port $port is listening." | tee -a "$LOG_FILE"
done

# 3. Query Target Health via API
TARGET_HEALTH=$(curl -s http://127.0.0.1:9090/api/v1/targets | jq -r '.data.activeTargets[] | select(.labels.instance=="127.0.0.1:9100") | .health')

if [ "$TARGET_HEALTH" != "up" ]; then
    echo "[ERROR] Local node_exporter target health is: $TARGET_HEALTH" | tee -a "$LOG_FILE"
    exit 1
fi
echo "[OK] Prometheus target 127.0.0.1:9100 is healthy (up)." | tee -a "$LOG_FILE"

echo "[$(date)] Observability audit passed cleanly." | tee -a "$LOG_FILE"
exit 0
```

Buat skrip dapat dieksekusi:

```bash
sudo chmod 750 /usr/local/bin/check-observability-stack.sh
```

Jalankan dan uji skrip:

```bash
sudo /usr/local/bin/check-observability-stack.sh && echo "Exit code: $?"
cat /var/log/observability-audit.log
```

Output yang diharapkan:
```
[OK] Service prometheus is active.
[OK] Service prometheus-node-exporter is active.
[OK] Service prometheus-alertmanager is active.
[OK] Socket port 9090 is listening.
[OK] Socket port 9100 is listening.
[OK] Socket port 9093 is listening.
[OK] Prometheus target 127.0.0.1:9100 is healthy (up).
Exit code: 0
```
Observabilitas enterprise, pengumpulan metrik Prometheus, dan perutean peringatan telah tervalidasi secara penuh.
