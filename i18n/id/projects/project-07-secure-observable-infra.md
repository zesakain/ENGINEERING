---
i18n:
  source: projects/project-07-secure-observable-infra.md
  source_hash: 009e27e0fad9
  status: translated
---

# Proyek 07: Infrastruktur yang Aman dan Dapat Diamati

**Tahap**: Tahap 6 — Rekayasa Keamanan, Pengamatan & Keandalan  
**Prasyarat**: `J1`, `J2`, `K1`, `K2`, Proyek 01–06  
**Tingkat Kompetensi Target**: Tingkat 4–5 (Pengerasan, Telemetri, Peringatan, & Pemulihan Terverifikasi)

---

## 1. Persyaratan

### 1.1 Persyaratan Fungsional
- **FR-1 (OS & Pengerasan Kernel Selaras CIS)**:
  - Terapkan pengerasan kernel `sysctl` (`/etc/sysctl.d/99-hardening.conf`): `kernel.kptr_restrict=2`, `kernel.dmesg_restrict=1`, `fs.suid_dumpable=0`, `net.ipv4.conf.all.accept_source_route=0`.
  - Terapkan `umask 027`, nonaktifkan sistem file kernel yang tidak digunakan (`cramfs`, `squashfs`, `udf` melalui `/etc/modprobe.d/`), dan verifikasi `SELinux` (`enforcing`) atau `AppArmor` (`enforce`).
- **FR-2 (Jejak Audit Kernel — `auditd`)**:
  - Konfigurasikan `/etc/audit/rules.d/99-enterprise.rules` untuk mengaudit:
    - Perubahan identitas (`/etc/passwd`, `/etc/group`, `/etc/shadow`, `/etc/sudoers` dengan `-p wa -k identity`)
    - Eksekusi perintah istimewa (`execve` dengan `euid=0` vs `auid>=1000`, `-k priv_esc`)
    - Modifikasi firewall/jaringan (penulisan konfigurasi `sethostname`, `nftables`).
- **FR-3 (Logging Terpusat — `rsyslog` melalui TLS)**:
  - Menyebarkan pengumpul log terpusat `obs-01.corp.example.internal` (`10.20.1.20` di `VLAN 10 MGMT`) yang menjalankan `rsyslog` mendengarkan di TCP/6514 dengan **mTLS** (ditandatangani oleh `Example Issuing CA`).
  - Meneruskan log `authpriv`, `kern`, dan `daemon` dari semua node armada ke `obs-01:6514` dengan antrean berbantuan disk (`queue.type="LinkedList"`) sehingga log dapat bertahan jika kolektor dimulai ulang.
- **FR-4 (Metrik, Dasbor, & Peringatan — Prometheus + Grafana + Alertmanager)**:
  - Menyebarkan `prometheus` scraping `node_exporter` (9100), `haproxy` (9104/metrik), dan `bind_exporter` (9119) di seluruh armada.
  - Terapkan `grafana` (HTTPS/443 melalui Nginx reverse proxy) dengan dasbor untuk saturasi CPU/memori/disk, penurunan jaringan, dan tingkat kesalahan HTTP 5xx.
  - Konfigurasikan `alertmanager` dengan aturan peringatan PromQL untuk:
    - `InstanceDown` (`up == 0` untuk `> 1m`)
    - `HighDiskUsage` (`> 85%` digunakan)
    - `CertExpiringSoon` (`probe_ssl_earliest_cert_expiry - time() < 14 * 86400`)
    - `SloErrorBudgetBurn` (tingkat HTTP 5xx `> 1%` lebih dari 5m).
- **FR-5 (Cadangan Terenkripsi dan Terverifikasi)**:
  - Menyebarkan cadangan terenkripsi otomatis (menggunakan `restic` atau `borgbackup`) dari `srv-core-01`, `ldap`, dan `mail` ke repositori cadangan khusus di `obs-01` (atau S3/MinIO), yang dijadwalkan melalui `systemd.timer`.
  - Lakukan dan dokumentasikan **latihan pemulihan penuh** ke direktori awal `/tmp/restore-test` dan verifikasi checksum SHA-256.

### 1.2 Persyaratan Non-Fungsional
- **NFR-1 (Integritas Log)**: `rsyslog` terpusat harus melakukan buffering log secara lokal jika `obs-01` tidak dapat dijangkau hingga 15 menit dan melakukan flush tanpa kehilangan setelah pemulihan.
- **NFR-2 (Nol Cadangan Belum Terverifikasi)**: Pencadangan dianggap **gagal** hingga uji pemulihan lolos verifikasi checksum.

---

## 2. Kendala

- **Tidak Ada Syslog Plaintext**: Penerusan UDP/514 atau TCP/514 yang tidak terenkripsi melintasi VLAN dilarang.
- **Tidak Ada Titik Akhir Metrik yang Tidak Dilindungi**: `node_exporter` (9100) dan `prometheus` (9090) harus di-firewall untuk mengizinkan pengikisan **hanya** dari `obs-01` (`10.20.1.20`).

---

## 3. Arsitektur

```mermaid
flowchart LR
    subgraph FLEET["Managed Fleet (VLAN 10 / 30 / 40)"]
        NODES["All Nodes<br/>node_exporter :9100<br/>auditd + rsyslog-gtls"]
    end

    subgraph OBS["obs-01 (10.20.1.20, VLAN 10 MGMT)"]
        RSYSLOG["rsyslogd (TCP :6514 mTLS)<br/>/var/log/remote/%HOSTNAME%/"]
        PROM["Prometheus (:9090)<br/>Alert Rules"]
        AM["Alertmanager (:9093)"]
        GRAF["Grafana (:3000 -> HTTPS :443)"]
        BACKUP["Backup Repo (restic/borg)"]
    end

    NODES -->|mTLS TCP/6514| RSYSLOG
    PROM -->|Scrape :9100 / :9104| NODES
    PROM -->|Fires Alerts| AM
    GRAF -->|PromQL| PROM
    NODES -->|Encrypted SSH/SFTP| BACKUP
```


---

## 4. Analisis Ketergantungan

| Komponen | Ketergantungan Hulu | Tanggungan Hilir | Dampak Kegagalan |
| :--- | :--- | :--- | :--- |
| **`auditd`** | Kernel `audit=1`, `/etc/audit/rules.d/` | `rsyslog` (`imfile` atau `audisp`), bukti kepatuhan | Hilangnya jejak audit syscall/eskalasi hak istimewa |
| **`rsyslog` mTLS** | Sertifikat `Example Issuing CA`, `rsyslog-gnutls` (Debian) / `rsyslog-gnutls` (RHEL) | Pemantauan keamanan terpusat | Mencatat antrian secara lokal pada klien hingga batas antrian disk |
| **Prometheus + Manajer Peringatan** | Sinkronisasi waktu `chronyd`, `node_exporter`, `nftables` mengizinkan aturan | Dasbor Grafana, peringatan insiden | Kebutaan terhadap pemadaman listrik dan pembakaran SLO |
| **Pengatur Waktu Cadangan (`restic`/`borg`)** | Kunci SSH/frasa sandi repo, `/srv/data` | RPO pemulihan bencana | Pelanggaran RPO senyap jika pengatur waktu gagal tidak terpantau |

---

## 5. Pedoman Pelaksanaan

### 5.1 Aturan `auditd` (`/etc/audit/rules.d/99-enterprise.rules`)

```audit
-w /etc/passwd -p wa -k identity
-w /etc/group -p wa -k identity
-w /etc/shadow -p wa -k identity
-w /etc/sudoers -p wa -k identity
-w /etc/sudoers.d/ -p wa -k identity
-a always,exit -F arch=b64 -S execve -C uid!=euid -F euid=0 -k priv_esc
-w /etc/nftables.conf -p wa -k firewall_mod
```

Aturan beban: `augenrules --load && auditctl -l`.

### 5.2 `rsyslog` terpusat melalui mTLS
Server (`/etc/rsyslog.d/10-tls-server.conf` di `obs-01`):

```ini
module(load="imtcp" StreamDriver.Name="gtls" StreamDriver.Mode="1" StreamDriver.AuthMode="x509/name")
global(
    DefaultNetstreamDriverCAFile="/etc/ssl/certs/ca-certificates.crt"
    DefaultNetstreamDriverCertFile="/etc/ssl/obs/obs01-fullchain.pem"
    DefaultNetstreamDriverKeyFile="/etc/ssl/obs/obs01.key"
)
$template RemoteLogs,"/var/log/remote/%HOSTNAME%/%PROGRAMNAME%.log"
input(type="imtcp" port="6514")
*.* ?RemoteLogs
```

Penerusan klien mencakup `action(type="omfwd" target="obs-01.corp.example.internal" port="6514" protocol="tcp" StreamDriver="gtls" StreamDriverMode="1" StreamDriverAuthMode="x509/name" queue.type="LinkedList" queue.filename="fwdRule1" queue.saveOnShutdown="on")`.

### 5.3 Prometheus & Manajer Peringatan
Konfigurasikan `prometheus.yml` `scrape_configs` untuk `node` (`9100`), `haproxy` (`9104`), dan `rule_files: ["alerts.yml"]`. Muat ulang dengan bersih melalui `promtool check config /etc/prometheus/prometheus.yml && systemctl reload prometheus`.

### 5.4 Cadangan Terenkripsi (`restic`)

```bash
export RESTIC_REPOSITORY="sftp:svc-backup@obs-01.corp.example.internal:/srv/backups/corp"
export RESTIC_PASSWORD_FILE="/etc/restic/repo.pass" # mode 0600
restic init
restic backup /etc /srv/data /var/vmail
restic check
```


---

## 6. Desain Keamanan

- **Mutual TLS di Syslog**: `StreamDriver.AuthMode="x509/name"` mencegah host jahat memasukkan pesan syslog palsu ke `obs-01`.
- **Aturan Audit yang Tidak Dapat Diubah (Mode Produksi Opsional)**: `-e 2` di `audit.rules` mengunci konfigurasi audit hingga reboot.
- **Repositori Cadangan Terenkripsi**: Cadangan dienkripsi di sisi klien sebelum meninggalkan host; mengorbankan penyimpanan `obs-01` tidak mengekspos `/etc/shadow` teks biasa atau data email.

---

## 7. Rencana Verifikasi

| ID Tes | Sasaran | Perintah / Metode | Kriteria Lulus yang Diharapkan |
| :--- | :--- | :--- | :--- |
| **V-01** | Sistem & MAC | `sysctl kernel.kptr_restrict fs.suid_dumpable` + `getenforce`/`aa-status` | `2` / `0`; `Enforcing` |
| **V-02** | `auditd` | Jalankan `sudo id` sebagai `ops-admin`; pertanyaan `ausearch -k priv_esc -ts recent` | Menangkap `auid=<ops-admin>` dan `euid=0` |
| **V-03** | `rsyslog` mTLS | `logger -t AUDIT_TEST "hello-tls"` pada `web-01`; periksa `obs-01` | Muncul di `/var/log/remote/web-01/...`; `tcpdump` menampilkan TLS terenkripsi |
| **V-04** | Prometheus & Peringatan | `curl -s http://localhost:9090/api/v1/targets` | Semua target `health: "up"` |
| **V-05** | Pemulihan Cadangan | Perbandingan `restic restore latest --target /tmp/restore-test` + `sha256sum` | Checksum yang sama persis dengan file sumber |

---

## 8. Pengujian Kegagalan

### Kesalahan 1: Simulasi Pemadaman Kolektor (Antrian `rsyslog`)
- **Injeksi**: Hentikan `rsyslog` di `obs-01` selama 2 menit sambil membuat acara auth/sudo di `web-01`.
- **Verifikasi**: Konfirmasikan antrean peristiwa di `/var/spool/rsyslog/fwdRule1.*` di `web-01`, lalu mulai `rsyslog` di `obs-01` dan verifikasi semua log buffer tiba.

### Kesalahan 2: Uji Pengaktifan Alertmanager (`InstanceDown`)
- **Injeksi**: Hentikan `node_exporter` pada `web-02` selama 90 detik.
- **Verifikasi**: Prometheus melakukan transisi `InstanceDown` dari `Pending` $\rightarrow$ `Firing` dan mengirimkan payload peringatan ke Alertmanager (`amtool alert`).

### Kesalahan 3: Frasa Sandi Cadangan Rusak / Pemeriksaan Snapshot Hilang
- **Injeksi**: Mencoba memulihkan dengan `RESTIC_PASSWORD_FILE` yang salah atau snapshot basi.
- **Diagnostik**: Skrip pembungkus cadangan keluar bukan nol, mencatat kegagalan ke `journald`, dan memicu peringatan `BackupJobFailed`.

---

## 9. Persyaratan Dokumentasi

1. **Daftar Periksa Dasar Pengerasan**: Nilai `sysctl`, kunci aturan `auditd`, dan pengecualian CIS (jika ada).
2. **SLI/SLO & Alerting Runbook**: Memetakan setiap aturan Alertmanager berdasarkan tingkat keparahan, pemilik, dan perintah diagnostik respons pertama.
3. **Laporan Latihan Pemulihan Cadangan**: Stempel waktu, ID snapshot, jumlah byte yang dipulihkan, dan output verifikasi SHA-256.

---

## 10. Kriteria Evaluasi

| Kriteria | Berat | Tingkat Penilaian | Lulus Standar |
| :--- | :--- | :--- | :--- |
| Pengerasan Kernel/OS & Aturan `auditd` | 25% | Tingkat 4 | Menerapkan MAC, `sysctl` diterapkan, `ausearch` membuktikan penangkapan `priv_esc` |
| `rsyslog` mTLS & Antrian Disk | 25% | Tingkat 4 | Syslog terenkripsi diverifikasi; nol kehilangan log selama pemadaman kolektor |
| Prometheus, Grafana, & Manajer Peringatan | 25% | Tingkat 4 | Semua target `UP`; Peringatan `InstanceDown` menyala dengan bersih |
| Pencadangan Terenkripsi & Pemulihan Terverifikasi | 25% | Tingkat 4–5 | Pencadangan otomatis + pemulihan terverifikasi checksum ke `/tmp/restore-test` |
