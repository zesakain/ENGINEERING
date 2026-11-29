---
i18n:
  source: laboratories/experiments/lab-11-prometheus-grafana-observability.md
  source_hash: 2e9a8b8cf098
  status: translated
---

# Lab 11: Tumpukan Observabilitas — Prometheus, `node_exporter`, Alertmanager, Grafana, dan `rsyslog` Terpusat

## 1. Tujuan

Terapkan platform observabilitas tumpukan penuh yang menggabungkan **metrik** (**Prometheus** + **`node_exporter`** + **Alertmanager** + **Grafana**) dan **logging terpusat** (**`rsyslog`** melalui TCP/514 dengan arsip log per host terstruktur). Aturan peringatan PromQL penulis untuk ketersediaan host (`up == 0`), saturasi CPU, dan kehabisan disk/inode, merutekan peringatan ke Alertmanager, dan memvisualisasikan telemetri di Grafana. Terakhir, masukkan dan diagnosis kegagalan target scrape, masalah evaluasi peringatan, dan penurunan logging terpusat.

---

## 2. Pengetahuan yang Dibutuhkan

- **Metrik Rangkaian Waktu**: Pengikisan berbasis tarikan (`HTTP GET /metrics`), jenis metrik (`counter`, `gauge`, `histogram`, `summary`), PromQL (`rate()`, `irate()`, `node_filesystem_avail_bytes`).
- **Alerting Pipeline**: Evaluasi aturan (durasi `for:` untuk mencegah flapping) -> `FIRING` -> Pengelompokan/penghambatan/perutean Alertmanager.
- **Arsitektur Syslog**: Fasilitas dan tingkat keparahan RFC 3164 / RFC 5424, templat `imtcp` / `imrelp`, `rsyslog` RainerScript, dan antrean berbantuan disk.

---

## 3. Prasyarat

- Setidaknya dua VM: `mon01.sea.lab` (Prometheus, Alertmanager, Grafana, rsyslog pusat) dan `web01.sea.lab` (target yang dipantau menjalankan penerus `node_exporter` dan `rsyslog`).
- Jam yang disinkronkan (`chronyd` atau `systemd-timesyncd`) di semua node (penting untuk akurasi jendela waktu PromQL dan korelasi log).

---

## 4. Lingkungan

| Komponen | Spesifikasi |
| :--- | :--- |
| **Virtualisasi** | KVM/QEMU + libvirt |
| **OS** | Debian 12 (Kutu Buku) / Ubuntu 24.04 LTS |
| **Pemantauan Server** | `mon01.sea.lab` (`10.20.10.50`) — 2 vCPU, RAM 2–4 GB |
| **Tuan Rumah Sasaran** | `web01.sea.lab` (`10.20.10.41`) — 1 vCPU, RAM 1 GB |

> [!CATATAN]
> **Perbedaan Distribusi**: Debian 12 mengirimkan `prometheus`, `prometheus-node-exporter`, dan `prometheus-alertmanager` di repositori APT resmi (mendengarkan di `9090`, `9100`, `9093`), sedangkan RHEL/Rocky 9 memerlukan tarball upstream atau paket COPR/EPEL, plus Pengecualian port `firewalld` (`9090/tcp`, `9100/tcp`, `9093/tcp`, `3000/tcp`, `514/tcp`).

---

## 5. Topologi Jaringan

```mermaid
flowchart LR
    subgraph Target["web01.sea.lab (10.20.10.41)"]
        NE["node_exporter<br/>:9100/tcp (/metrics)"]
        RSYSC["rsyslog client<br/>(imuxsock/imjournal)"]
    end

    subgraph Mon["mon01.sea.lab (10.20.10.50)"]
        PROM["Prometheus<br/>:9090/tcp"]
        AM["Alertmanager<br/>:9093/tcp"]
        GRAF["Grafana<br/>:3000/tcp"]
        RSYSS["rsyslog server<br/>:514/tcp -> /var/log/remote/"]
    end

    PROM -->|"HTTP Scrape every 15s"| NE
    PROM -->|"POST /api/v2/alerts"| AM
    GRAF -->|"PromQL HTTP :9090"| PROM
    RSYSC -->|"Syslog TCP :514"| RSYSS
```

```text
web01.sea.lab (10.20.10.41)             mon01.sea.lab (10.20.10.50)
+---------------------------+           +-------------------------------+
| node_exporter (:9100)     |<--scrape--| Prometheus (:9090) -> Alertmgr|
| rsyslog (forwarder)       |---TCP/514>| rsyslog (:514)     (:9093)    |
+---------------------------+           | Grafana (:3000)               |
                                        +-------------------------------+
```


---

## 6. Paket Pengalamatan & Penamaan IP

| Nama Host (FQDN) | Alamat IPv4 | Peran |
| :--- | :--- | :--- |
| `mon01.sea.lab` | `10.20.10.50/24` | Prometheus, Manajer Peringatan, Grafana, Server Rsyslog |
| `web01.sea.lab` | `10.20.10.41/24` | Target yang Dipantau (klien `node_exporter` + `rsyslog`) |
| `web02.sea.lab` | `10.20.10.42/24` | Target Terpantau ke-2 Opsional |

---

## 7. Status Sistem Awal

- `mon01.sea.lab` dan `web01.sea.lab` memiliki konektivitas IP dua arah dan waktu NTP yang disinkronkan.
- Tidak ada layanan pemantauan yang berjalan pada port `9090`, `9093`, `9100`, `3000`, atau `514`.

---

## 8. Tugas Implementasi

### Tugas 1: Menerapkan `node_exporter` di `web01.sea.lab` (dan `mon01.sea.lab`)

```bash
sudo apt-get update
sudo apt-get install -y prometheus-node-exporter
sudo systemctl enable --now prometheus-node-exporter
curl -s http://localhost:9100/metrics | head -n 10
```


### Tugas 2: Menerapkan Prometheus, Alert Rules, dan Alertmanager di `mon01.sea.lab`

1. Instal Prometheus dan Alertmanager:
   ``` pesta
   sudo pembaruan apt-get
   sudo apt-get install -y prometheus prometheus-alertmanager
   ```
2. Buat `/etc/prometheus/rules/node-alerts.yml`:
   ``` yaml
   kelompok:
     - nama: sea_node_alerts
       aturan:
         - peringatan: InstanceDown
           expr: naik == 0
           untuk: 30an
           label:
             tingkat keparahan: kritis
           anotasi:
             ringkasan: "Instance {{ $labels.instance }} turun"
             deskripsi: "{{ $labels.instance }} (pekerjaan {{ $labels.job }}) tidak dapat dijangkau selama >30 detik."

- peringatan: Penggunaan Disk Tinggi
           expr: (1 - (node_filesystem_avail_bytes{fstype!~"tmpfs|overlay"} / node_filesystem_size_bytes{fstype!~"tmpfs|overlay"})) * 100 > 85
           untuk: 1m
           label:
             tingkat keparahan: peringatan
           anotasi:
             ringkasan: "Penggunaan disk > 85% di {{ $labels.instance }}"
   ```
3. Konfigurasikan `/etc/prometheus/prometheus.yml`:
   ``` yaml
   global:
     interval_kikis: 15 detik
     interval_evaluasi: 15 detik

   memperingatkan:
     manajer peringatan:
       - konfigurasi_statis:
           - target: ["127.0.0.1:9093"]

   file_aturan:
     - /etc/prometheus/rules/*.yml

   scrape_configs:
     - nama_pekerjaan: "prometheus"
       konfigurasi_statis:
         - target: ["127.0.0.1:9090"]

     - nama_pekerjaan: "sea_nodes"
       konfigurasi_statis:
         - target:
             - "20.10.10.50:9100"
             - "20.10.10.41:9100"
   ```
4. Validasi dengan `promtool` sebelum memulai ulang:
   ``` pesta
   promtool periksa konfigurasi /etc/prometheus/prometheus.yml
   aturan pemeriksaan promtool /etc/prometheus/rules/node-alerts.yml
   sudo systemctl restart prometheus prometheus-alertmanager
   ```

### Tugas 3: Menerapkan Grafana di `mon01.sea.lab`

1. Instal Grafana dari repositori resmi Grafana APT (atau paket biner):
   ``` pesta
   sudo apt-get install -y apt-transport-https perangkat lunak-properti-umum wget
   sudo mkdir -p /etc/apt/keyrings/
   wget -q -O - https://apt.grafana.com/gpg.key | gpg --sayang | sudo tee /etc/apt/keyrings/grafana.gpg >/dev/null
   echo "deb [ditandatangani-oleh=/etc/apt/keyrings/grafana.gpg] https://apt.grafana.com stable main" | sudo tee /etc/apt/sources.list.d/grafana.list
   sudo apt-get perbarui && sudo apt-get install -y grafana
   sudo systemctl aktifkan --sekarang grafana-server
   ```
2. Penyediaan Prometheus sebagai sumber data melalui `/etc/grafana/provisioning/datasources/prometheus.yml`:
   ``` yaml
   versi api: 1
   sumber data:
     - Nama : Prometheus
       jenis: prometheus
       akses: proksi
       url: http://127.0.0.1:9090
       isDefault: benar
   ```
   Mulai ulang Grafana: `sudo systemctl restart grafana-server`.

### Tugas 4: Konfigurasikan `rsyslog` Terpusat (Server `mon01` + Klien `web01`)

1. **Pada `mon01.sea.lab`**, buat `/etc/rsyslog.d/10-central-server.conf`:
   ```rsyslog
   modul(muat="imtcp")
   masukan(ketik='imtcp' port='514')

   templat(nama="RemoteHostLogs" type="string"
            string="/var/log/remote/%HOSTNAME%/%PROGRAMNAME%.log")

if ($fromhost-ip != "127.0.0.1") maka {
       tindakan(type="omfile" dynaFile="RemoteHostLogs")
       berhenti
   }
   ```
   Buat `/var/log/remote` dan mulai ulang `rsyslog`:
   ``` pesta
   sudo mkdir -p /var/log/remote
   sudo chown syslog:adm /var/log/remote || sudo chown root:adm /var/log/remote
   sudo rsyslogd -N1
   sudo systemctl restart rsyslog
   ```
2. **Pada `web01.sea.lab`**, buat `/etc/rsyslog.d/90-forward-to-mon01.conf` dengan antrean berbantuan disk sehingga mencatat buffer secara lokal jika `mon01` untuk sementara tidak dapat dijangkau:
   ```rsyslog
   tindakan(
     ketik = "omfwd"
     target="10.20.10.50"
     pelabuhan = "514"
     protokol="tcp"
     antrian.type="Daftar Tertaut"
     antrian.namafile="fwdRule1"
     antrian.maxdiskspace="100m"
     antrian.saveonshutdown="aktif"
     tindakan.resumeRetryCount="-1"
   )
   ```
   Validasi dan mulai ulang:
   ``` pesta
   sudo rsyslogd -N1
   sudo systemctl restart rsyslog
   ```

---

## 9. Perilaku yang Diharapkan

- Halaman target Prometheus (`http://10.20.10.50:9090/targets`) menunjukkan `10.20.10.50:9100` dan `10.20.10.41:9100` dalam keadaan `UP`.
- Grafana (`http://10.20.10.50:3000`) berhasil menanyakan Prometheus dan merender metrik `node_exporter` (misalnya, `100 - (avg by(instance)(rate(node_cpu_seconds_total{mode="idle"}[5m])) * 100)`).
- `logger -t lab11test "hello central syslog"` di `web01.sea.lab` muncul dalam 1 detik di `/var/log/remote/web01/lab11test.log` di `mon01.sea.lab`.

---

## 10. Prosedur Verifikasi

1. **Verifikasi target scrape Prometheus melalui API**:
   ``` pesta
   curl -s http://127.0.0.1:9090/api/v1/targets | jq '.data.target aktif[] | {pekerjaan: .labels.job, contoh: .labels.instance, kesehatan: .health}'
   ```
   Diharapkan: `"health": "up"` untuk semua target.
2. **Verifikasi permintaan CPU & memori PromQL**:
   ``` pesta
   curl -s 'http://127.0.0.1:9090/api/v1/query?query=up' | jq '.data.hasil'
   ```
3. **Verifikasi API Alertmanager**:
   ``` pesta
   curl -s http://127.0.0.1:9093/api/v2/status | jq '.cluster.status'
   # Diharapkan: "siap"
   ```
4. **Verifikasi `rsyslog` Terpusat**:
   Pada `web01.sea.lab`: `logger -t sea_verify "Lab 11 syslog test"`
   Pada `mon01.sea.lab`: `sudo tail -n 5 /var/log/remote/web01*/sea_verify.log`

---

## 11. Skenario Kegagalan yang Disengaja

### Kegagalan 1: Kikis Target & Tembakan Peringatan (`InstanceDown`)
- **Injeksi**: Hentikan `prometheus-node-exporter` pada `web01.sea.lab` (`sudo systemctl stop prometheus-node-exporter`).
- **Gejala**: Dalam 15 detik, Prometheus menandai `10.20.10.41:9100` `DOWN` (`Get "http://10.20.10.41:9100/metrics": dial tcp 10.20.10.41:9100: connect: connection refused`). Setelah 30 detik (`for: 30s`), `InstanceDown` bertransisi dari `PENDING` ke `FIRING` dan muncul di Alertmanager (`curl -s http://127.0.0.1:9093/api/v2/alerts`).
- **Alur Kerja Diagnostik**:
  1. Kueri `/api/v1/targets` di Prometheus untuk membaca `lastError`.
  2. Uji konektivitas TCP dari `mon01` ke `web01:9100` (`curl -v http://10.20.10.41:9100/metrics`).
  3. Pada `web01`, centang `systemctl status prometheus-node-exporter` dan `ss -tlnp | grep 9100`.
  4. Mulai `prometheus-node-exporter` dan konfirmasi penyelesaian `InstanceDown`.

### Kegagalan 2: Target Alertmanager yang Salah Konfigurasi/Evaluasi Aturan yang Rusak
- **Injeksi**: Ubah target Alertmanager di `/etc/prometheus/prometheus.yml` menjadi `127.0.0.1:9999` dan muat ulang Prometheus.
- **Gejala**: Peringatan menyala di dalam Prometheus UI (`/alerts`), tetapi Alertmanager (`/api/v2/alerts`) tidak menerima apa pun. Peningkatan penghitung `prometheus_notifications_errors_total`.
- **Alur Kerja Diagnostik**:
  1. Periksa `journalctl -u prometheus -n 50` untuk `Error sending alert` (`connection refused`).
  2. Kueri `prometheus_notifications_errors_total` di Prometheus.
  3. Perbaiki port `9093` di `prometheus.yml`, validasi dengan `promtool check config`, dan muat ulang Prometheus.

### Kegagalan 3: `rsyslog` TCP/514 Terpusat Diblokir atau Kesalahan Sintaks
- **Injeksi**: Tambahkan aturan pelepasan firewall pada `mon01` untuk `514/tcp` ATAU izin direktori `dynaFile` rusak (`/var/log/remote` dimiliki oleh `root:root` `0700` sementara `rsyslog` memberikan hak istimewa ke `syslog`).
- **Gejala**: Pesan `logger` di `web01` tidak pernah muncul di `mon01`; file antrian terakumulasi di `/var/spool/rsyslog/` di `web01`, atau `mon01` mencatat `Permission denied` di `journalctl -u rsyslog`.
- **Alur Kerja Diagnostik**:
  1. Jalankan `sudo rsyslogd -N1` di kedua node.
  2. Periksa `ss -tlnp | grep 514` di `mon01` dan `nc -zv 10.20.10.50 514` dari `web01`.
  3. Periksa `journalctl -u rsyslog` di kedua node untuk mengetahui kesalahan `omfwd` atau `omfile`.

---

## 12. Pemecahan masalah

1.**Prometheus**: `promtool check config /etc/prometheus/prometheus.yml`, `journalctl -u prometheus -f`, `curl -s http://localhost:9090/api/v1/targets`.
2. **Manajer Peringatan**: `amtool check-config /etc/prometheus/alertmanager.yml`, `curl -s http://localhost:9093/api/v2/alerts`.
3.**Grafana**: `journalctl -u grafana-server -f`, `/var/log/grafana/grafana.log`.
4. **Rsyslog**: `sudo rsyslogd -N1`, `journalctl -u rsyslog -f`.

---

## 13. Bersihkan dan Reset

- **Pada `mon01.sea.lab`**:
  ``` pesta
  sudo systemctl stop prometheus prometheus-alertmanager grafana-server rsyslog
  sudo apt-get purge -y prometheus prometheus-alertmanager grafana
  sudo rm -rf /var/log/remote /etc/rsyslog.d/10-central-server.conf /etc/prometheus/rules
  ```
- **Pada `web01.sea.lab`**:
  ``` pesta
  sudo systemctl menghentikan prometheus-node-eksportir
  sudo apt-get purge -y prometheus-node-eksportir
  sudo rm -f /etc/rsyslog.d/90-forward-to-mon01.conf && sudo systemctl restart rsyslog
  ```

---

## 14. Tantangan Penyuluhan

1. **TLS untuk `rsyslog`**: Aktifkan driver `gtls` (`imtcp` / `omfwd` dengan `StreamDriver="gtls"`) menggunakan CA internal sehingga lalu lintas syslog dienkripsi saat transit.
2. **Prometheus Blackbox Eksportir**: Terapkan `prometheus-blackbox-exporter` (`9115/tcp`) pada `mon01` untuk menyelidiki `https://app.sea.lab` (dari Lab 09) untuk kode status HTTP dan masa berlaku sertifikat TLS (`probe_ssl_earliest_cert_expiry`).
3. **Dasbor Grafana sebagai Kode**: Ekspor JSON dasbor `Node Exporter Full` dan sediakan secara otomatis melalui `/etc/grafana/provisioning/dashboards/`.
