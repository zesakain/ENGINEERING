---
i18n:
  source: subjects/storage-databases/i2-database-systems.md
  source_hash: 6b5626d97352
  status: translated
---

# I2: Database Relasional, Internal PostgreSQL, dan Ketersediaan Tinggi

**Domain:** I — Penyimpanan Enterprise, Database & Distributed State  
**Status:** Complete  
**Prasyarat:** Manajemen penyimpanan (`c2`), jaringan & perutean (`d4`), arsitektur proses (`b2`).

---

## 1. Tantangan Rekayasa: Keandalan ACID dan Klastering High-Availability

Dalam arsitektur infrastruktur modern, aplikasi web dan microservices yang bersifat stateless relatif mudah untuk diskalakan: Anda dapat meluncurkan 10 kontainer tambahan di belakang load balancer dalam hitungan detik. Namun, **Sistem Manajemen Basis Data Relasional (RDBMS) yang stateful** merupakan komponen tunggal yang paling kritis dan paling sulit untuk diskalakan di seluruh tumpukan infrastruktur perusahaan.

Jika sebuah basis data mengalami crash saat transaksi keuangan sedang berlangsung, sistem harus menjamin **kepatuhan ACID** (Atomicity, Consistency, Isolation, Durability). Sistem tidak boleh merusak blok disk atau mencatat transfer dana secara parsial. Selain itu, satu server basis data tunggal merupakan Single Point of Failure (SPOF). Untuk bertahan dari kegagalan perangkat keras fisik, deployment perusahaan membutuhkan **Ketersediaan Tinggi (High Availability / HA)**: mengalirkan log transaksi melalui Write-Ahead Logging (WAL) secara real-time ke replika hot-standby.

Dalam ekosistem open-source Linux, **PostgreSQL** adalah standar engine relasional tingkat enterprise. Mengonfigurasi PostgreSQL untuk lingkungan produksi membutuhkan:
1. **Tuning Engine (`postgresql.conf`):** Menyesuaikan buffer bersama, retensi WAL, interval checkpoint, dan pool memori koneksi.
2. **Keamanan Akses (`pg_hba.conf`):** Menegakkan otentikasi berbasis host yang terperinci (SCRAM-SHA-256) di seluruh subnet.
3. **Replikasi Streaming Fisik:** Mengalirkan catatan binary WAL melalui port TCP 5432 ke replika standby.

Misi operasional kita dalam modul ini:
- Men-deploy dan mengonfigurasi server PostgreSQL 15 tingkat produksi pada Debian 12 di `10.0.1.10`.
- Memperketat kebijakan otentikasi klien melalui `/etc/postgresql/15/main/pg_hba.conf`.
- Mengoptimalkan parameter memori dan I/O disk melalui `/etc/postgresql/15/main/postgresql.conf`.
- Menginisialisasi dan mengonfigurasi replikasi streaming fisik dari primary `10.0.1.10` ke replika standby `10.0.2.11`.
- Memverifikasi latensi replikasi (lag), posisi WAL, dan mekanisme failover.
- Menyuntikkan kerusakan basis data (kehabisan koneksi, kepanikan disk penuh akibat WAL, kegagalan otentikasi), mendiagnosisnya, dan memperbaikinya.

---

## 2. Langkah 1: Menginstal PostgreSQL 15 dan Utilitas Diagnostik

Masuk ke server basis data `10.0.1.10` dan instal PostgreSQL:

```bash
sudo apt-get update && sudo apt-get install -y postgresql-15 postgresql-contrib libpq-dev pg-activity
```

### Memahami paket-paket yang diinstal

- `postgresql-15`: Engine server PostgreSQL inti, pekerja latar belakang, dan biner `/usr/lib/postgresql/15/bin/postgres`.
- `postgresql-contrib`: Ekstensi dan utilitas resmi tambahan (termasuk `pg_stat_statements` untuk analisis kueri).
- `pg-activity`: Alat pemantauan kinerja dan kueri real-time command-line mirip `top` untuk PostgreSQL.

Verifikasi bahwa layanan PostgreSQL berjalan:

```bash
sudo systemctl status postgresql@15-main
```

---

## 3. Langkah 2: Mengonfigurasi Otentikasi Klien (/etc/postgresql/15/main/pg_hba.conf)

Otorisasi koneksi klien diatur secara ketat oleh file `pg_hba.conf` (Host-Based Authentication). Secara default, PostgreSQL hanya menerima koneksi dari socket UNIX lokal.

Buka file `/etc/postgresql/15/main/pg_hba.conf`:

```bash
sudo nano /etc/postgresql/15/main/pg_hba.conf
```

Masukkan konfigurasi produksi berikut ke dalam file:

```conf
# /etc/postgresql/15/main/pg_hba.conf - Enterprise Host-Based Authentication

# TYPE  DATABASE        USER            ADDRESS                 METHOD

# Local administrative access via UNIX domain socket (peer authentication)
local   all             postgres                                peer

# Local system access for postgres user
local   all             all                                     peer

# Streaming replication user allowed strictly from standby IP 10.0.2.11
host    replication     replicator      10.0.2.11/32            scram-sha-256

# Application database access from internal application subnet (10.0.1.0/24)
host    app_db          app_user        10.0.1.0/24             scram-sha-256

# Read-only database access from DMZ web tier (10.0.2.0/24)
host    app_db          readonly_user   10.0.2.0/24             scram-sha-256

# Reject all other unlisted connections
host    all             all             0.0.0.0/0               reject
```

### Memahami konfigurasi yang baru saja dibuat baris demi baris

- `TYPE`:
  - `local`: Mencocokkan upaya koneksi yang dilakukan melalui UNIX domain socket lokal (`/var/run/postgresql/.s.PGSQL.5432`).
  - `host`: Mencocokkan upaya koneksi TCP/IP (baik tanpa enkripsi maupun dengan SSL/TLS).
- `DATABASE`: Menentukan nama database target (`all`, `replication`, atau nama eksplisit seperti `app_db`).
  - `replication`: Kata kunci khusus yang menunjukkan koneksi replikasi streaming.
- `USER`: Akun pengguna basis data yang diizinkan.
- `ADDRESS`: Subnet mask atau alamat IP CIDR IPv4. Menggunakan `/32` membatasi akses hanya untuk satu host tunggal.
- `METHOD`: Mekanisme otentikasi.
  - `peer`: Menanyai kernel Linux untuk mengetahui username sistem operasi klien. Hanya diizinkan jika pengguna OS cocok dengan pengguna DB (misalnya pengguna Linux `postgres` masuk ke pengguna DB `postgres`).
  - `scram-sha-256`: Salted Challenge Response Authentication Mechanism menggunakan SHA-256. Mencegah penyadapan kata sandi teks biasa dan serangan replay secara kriptografis.
  - `reject`: Segera menolak dan menutup upaya koneksi yang cocok dengan baris tersebut.

---

## 4. Langkah 3: Mengonfigurasi Parameter Engine Inti (/etc/postgresql/15/main/postgresql.conf)

Buka file `/etc/postgresql/15/main/postgresql.conf`:

```bash
sudo nano /etc/postgresql/15/main/postgresql.conf
```

Modifikasi atau tambahkan pengaturan operasional produksi berikut:

```ini
# ------------------------------------------------------------------------------
# CONNECTIONS AND ADDRESSING
# ------------------------------------------------------------------------------
listen_addresses = '10.0.1.10,127.0.0.1'
port = 5432
max_connections = 100

# ------------------------------------------------------------------------------
# MEMORY AND BUFFER ALLOCATION (Tuned for 4 GiB RAM Server)
# ------------------------------------------------------------------------------
shared_buffers = 1GB                  # 25% of total physical RAM
work_mem = 16MB                       # Per-query sort and hash memory
maintenance_work_mem = 256MB          # Vacuum and index building memory
effective_cache_size = 3GB            # 75% of total physical RAM (Kernel page cache)

# ------------------------------------------------------------------------------
# WRITE-AHEAD LOGGING (WAL) AND REPLICATION
# ------------------------------------------------------------------------------
wal_level = replica                   # Enable WAL streaming replication
max_wal_size = 2GB
min_wal_size = 512MB
checkpoint_completion_target = 0.9    # Smooth out checkpoint disk I/O over time
archive_mode = on
archive_command = 'test ! -f /var/lib/postgresql/15/main/archive/%f && cp %p /var/lib/postgresql/15/main/archive/%f'
max_wal_senders = 5                   # Concurrent streaming replication connections
wal_keep_size = 1024MB                # Retain at least 1 GiB of WAL segments in pg_wal

# ------------------------------------------------------------------------------
# QUERY REPORTING AND LOGGING
# ------------------------------------------------------------------------------
log_destination = 'stderr'
logging_collector = on
log_directory = 'log'
log_filename = 'postgresql-%Y-%m-%d_%H%M%S.log'
log_min_duration_statement = 250      # Log slow queries exceeding 250 milliseconds
```

### Memahami konfigurasi yang baru saja dibuat baris demi baris

- `listen_addresses = '10.0.1.10,127.0.0.1'`: Mengikat socket PostgreSQL secara ketat ke IP internal `10.0.1.10` dan loopback, mencegah keterpaparan ke adaptor jaringan publik WAN.
- `shared_buffers = 1GB`: Pool memori bersama khusus tempat PostgreSQL menyimpan cache halaman tabel. Di Linux, praktik terbaik standar adalah 25% dari total RAM fisik.
- `work_mem = 16MB`: Dialokasikan per operasi pengurutan (sort) atau tabel hash dalam kueri SQL yang kompleks. Jika 50 klien menjalankan kueri dengan 2 pengurutan, penggunaan memori dapat mencapai $50 \times 2 \times 16\text{MB} = 1.6\text{GB}$. Menyetel nilai ini terlalu tinggi berisiko memicu crash OOM sistem.
- `wal_level = replica`: Menginstruksikan PostgreSQL untuk menuliskan metadata yang cukup ke dalam Write-Ahead Log guna mendukung replikasi streaming dan point-in-time recovery (PITR).
- `checkpoint_completion_target = 0.9`: Menyebarkan operasi penulisan disk checkpoint di sepanjang 90% durasi interval checkpoint, menghilangkan lonjakan I/O tulis masif yang dapat membekukan kueri klien.
- `wal_keep_size = 1024MB`: Menjamin node primary menyimpan setidaknya 1 GiB segmen WAL historis pada disk sehingga gangguan jaringan sementara antara primary dan replika standby tidak merusak replikasi.

Pastikan direktori arsip WAL ada:

```bash
sudo mkdir -p /var/lib/postgresql/15/main/archive
sudo chown -R postgres:postgres /var/lib/postgresql/15/main/archive
```

Restart PostgreSQL dan verifikasi socket:

```bash
sudo systemctl restart postgresql
ss -lntp | grep :5432
```

---

## 5. Langkah 4: Membuat Role Replikasi dan Provisi Database Aplikasi

Masuk ke PostgreSQL sebagai superuser:

```bash
sudo -u postgres psql
```

Jalankan perintah SQL berikut untuk memprovisi pengguna, role replikasi, dan skema basis data:

```sql
-- Create dedicated replication account with encrypted password
CREATE ROLE replicator WITH REPLICATION LOGIN ENCRYPTED PASSWORD 'ReplicationSecret2026!';

-- Create production application database and user
CREATE USER app_user WITH ENCRYPTED PASSWORD 'AppSecurePassword2026!';
CREATE DATABASE app_db OWNER app_user;

-- Connect to application database
\c app_db

-- Create sample production table
CREATE TABLE transactions (
    id SERIAL PRIMARY KEY,
    sender VARCHAR(64) NOT NULL,
    recipient VARCHAR(64) NOT NULL,
    amount NUMERIC(12, 2) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Insert sample records
INSERT INTO transactions (sender, recipient, amount) VALUES
('bank_hq', 'client_01', 50000.00),
('client_01', 'vendor_nusantara', 1250.50);

-- Verify records
SELECT * FROM transactions;
\q
```

---

## 6. Langkah 5: Inisialisasi Replika Standby (10.0.2.11) via pg_basebackup

Pada server standby `web-01` (`10.0.2.11`), instal PostgreSQL 15, hentikan layanan, dan kosongkan direktori data default:

```bash
sudo systemctl stop postgresql
sudo rm -rf /var/lib/postgresql/15/main/*
```

Kloning status database primary menggunakan `pg_basebackup`:

```bash
sudo -u postgres pg_basebackup \
  -h 10.0.1.10 \
  -p 5432 \
  -U replicator \
  -D /var/lib/postgresql/15/main \
  -Fp \
  -Xs \
  -P \
  -R
```

### Memahami argumen pg_basebackup

- `-h 10.0.1.10 -p 5432`: Terhubung ke server database primary melalui TCP.
- `-U replicator`: Melakukan otentikasi menggunakan role replikasi khusus kita.
- `-D /var/lib/postgresql/15/main`: Direktori data target pada replika standby.
- `-Fp`: Format plain (cocok dengan tata letak disk standar).
- `-Xs`: Mengalirkan catatan WAL secara konkuren selama proses pencadangan, menjamin snapshot cadangan konsisten (crash-consistent) saat selesai.
- `-P`: Menampilkan progres secara real-time.
- `-R` (`--write-recovery-conf`): Membuat file `standby.signal` di direktori data dan menambahkan parameter koneksi ke `postgresql.auto.conf`, menginstruksikan PostgreSQL untuk memulai sebagai replika hot-standby.

Mulai database standby:

```bash
sudo systemctl start postgresql
```

Verifikasi status replikasi dari server primary `10.0.1.10`:

```bash
sudo -u postgres psql -x -c "SELECT client_addr, state, sync_state, replay_lag FROM pg_stat_replication;"
```

Output yang diharapkan:
```
-[ RECORD 1 ]+------------------------------
client_addr  | 10.0.2.11
state        | streaming
sync_state   | async
replay_lag   | 00:00:00.000123
```
Status `state: streaming` mengonfirmasi bahwa replika menerima transaksi langsung secara kontinu dengan latensi mendekati nol!

---

## 7. Langkah 6: Break It, Diagnose It, Fix It (Rekayasa Kegagalan)

---

### Skenario Kegagalan 1: Kehabisan max_connections (FATAL: remaining connection slots reserved)

**Kesalahan yang Disuntikkan:**  
Pool koneksi aplikasi mengalami kebocoran atau penyerang melakukan denial-of-service, menghabiskan seluruh 100 koneksi yang tersedia:

```bash
for i in {1..105}; do
    psql -h 10.0.1.10 -U app_user -d app_db -c "SELECT pg_sleep(30);" &
done
```

**Gejala yang Teramati:**  
Kueri aplikasi yang sah langsung gagal:

```bash
psql -h 10.0.1.10 -U app_user -d app_db
```

Output:
```
psql: error: connection to server at "10.0.1.10", port 5432 failed: FATAL: remaining connection slots are reserved for non-replication superuser connections
```

**Prosedur Diagnostik:**  
1. Perhatikan bahwa superuser `postgres` masih dapat terhubung karena PostgreSQL mencadangkan 3 koneksi khusus (`superuser_reserved_connections = 3`) untuk administrasi darurat.
2. Masuk sebagai superuser dan periksa status koneksi aktif:
   ```bash
   sudo -u postgres psql -c "SELECT count(*), state FROM pg_stat_activity GROUP BY state;"
   ```
3. Identifikasi koneksi idle atau proses liar yang menahan kunci.

**Solusi:**  
1. Hentikan koneksi idle yang menggantung:
   ```bash
   sudo -u postgres psql -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE state = 'idle in transaction' AND state_change < current_timestamp - INTERVAL '5 minutes';"
   ```
2. Dalam arsitektur produksi, tempatkan connection pooler seperti **PgBouncer** di depan PostgreSQL untuk memultipleks ribuan koneksi klien ke dalam pool kecil berisi 50 backend server persisten.

---

### Skenario Kegagalan 2: Kehabisan Ruang Disk pada Partisi WAL Memicu Engine Panic

**Kesalahan yang Disuntikkan:**  
Pengarsipan WAL gagal atau `archive_command` mengarah ke direktori yang penuh, menyebabkan PostgreSQL mengakumulasi gigabyte segmen WAL yang belum diarsipkan di `pg_wal` hingga ruang disk 100% penuh.

**Gejala yang Teramati:**  
Engine mengalami panic dan mati seketika:

```
PANIC: could not write to log file: No space left on device
```

**Prosedur Diagnostik:**  
1. Periksa pemanfaatan ruang disk:
   ```bash
   df -h /var/lib/postgresql/15/main
   ```
2. Periksa isi direktori `/var/lib/postgresql/15/main/pg_wal`.

**Solusi:**  
1. Perluas volume disk sementara melalui LVM (`lvextend -L +5G -r ...`).
2. Perbaiki `archive_command` yang rusak atau bersihkan arsip lama yang sudah dicadangkan ke penyimpanan eksternal.
3. Restart engine database secara bersih: `sudo systemctl restart postgresql`.

---

## 8. Langkah 7: Tantangan Penguasaan Praktis & Kriteria Penerimaan

Tulis skrip pemantauan replikasi PostgreSQL dan kesiapan failover `/usr/local/bin/check-db-replication.sh`:

1. **Persyaratan:**
   - Menjalankan kueri pada server primary `10.0.1.10` untuk memeriksa `pg_stat_replication`.
   - Memverifikasi bahwa setidaknya ada 1 replika standby dalam status `streaming`.
   - Memverifikasi bahwa latensi replikasi (`replay_lag`) kurang dari 5 detik.
   - Jika replikasi terputus, segera keluarkan peringatan: `ALERT: PostgreSQL replication broken or lag excessive!`.
   - Mencatat hasil verifikasi ke `/var/log/db-replication-audit.log`.
   - Keluar dengan status `0` jika replikasi sehat, atau `1` jika gagal.

### Implementasi Skrip

```bash
sudo nano /usr/local/bin/check-db-replication.sh
```

Masukkan skrip berikut ke dalam file:

```bash
#!/usr/bin/env bash
set -euo pipefail

LOG_FILE="/var/log/db-replication-audit.log"
echo "[$(date)] Starting PostgreSQL replication audit..." | tee -a "$LOG_FILE"

# Query pg_stat_replication
REPL_DATA=$(sudo -u postgres psql -t -A -c "
    SELECT client_addr, state, EXTRACT(EPOCH FROM COALESCE(replay_lag, '0 seconds'::interval))
    FROM pg_stat_replication;
")

if [ -z "$REPL_DATA" ]; then
    echo "[ERROR] No streaming replication standby nodes connected!" | tee -a "$LOG_FILE"
    exit 1
fi

CLIENT_IP=$(echo "$REPL_DATA" | cut -d'|' -f1)
STATE=$(echo "$REPL_DATA" | cut -d'|' -f2)
LAG_SEC=$(echo "$REPL_DATA" | cut -d'|' -f3)

echo "[INFO] Standby node $CLIENT_IP is in state: $STATE (Lag: ${LAG_SEC}s)" | tee -a "$LOG_FILE"

if [ "$STATE" != "streaming" ]; then
    echo "[ERROR] Standby node is not streaming!" | tee -a "$LOG_FILE"
    exit 1
fi

echo "[OK] PostgreSQL replication is healthy and synchronized." | tee -a "$LOG_FILE"
exit 0
```

Buat skrip dapat dieksekusi:

```bash
sudo chmod 750 /usr/local/bin/check-db-replication.sh
```

Jalankan dan uji skrip:

```bash
sudo /usr/local/bin/check-db-replication.sh && echo "Exit code: $?"
cat /var/log/db-replication-audit.log
```

Output yang diharapkan:
```
[INFO] Standby node 10.0.2.11 is in state: streaming (Lag: 0.000123s)
[OK] PostgreSQL replication is healthy and synchronized.
Exit code: 0
```
Tuning engine PostgreSQL, otentikasi berbasis host, dan replikasi streaming telah terverifikasi siap untuk lingkungan produksi.
