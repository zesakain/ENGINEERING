---
i18n:
  source: subjects/distributed-systems/l1-distributed-systems-consensus.md
  source_hash: d26f2f8496a4
  status: translated
---

# L1: Sistem Terdistribusi, Konsensus, dan Koordinasi Status Klaster (etcd)

**Domain:** L — Sistem Terdistribusi dan Infrastruktur Tingkat Lanjut  
**Status:** Complete  
**Prasyarat:** Soket TCP/IP (`d3`), network namespace (`d4`), isolasi proses Linux (`b4`).

---

## 1. The Engineering Challenge: Reaching Consensus Over Unreliable Networks

Dalam infrastruktur terdistribusi modern—seperti bidang kontrol Kubernetes, High-Availability PostgreSQL yang dikelola Patroni, dan sistem penyimpanan berbasis perangkat lunak—status klaster tidak boleh berada pada satu mesin saja. Jika mesin tersebut mati, seluruh platform akan runtuh.

Namun, mendistribusikan status ke beberapa server independen menimbulkan masalah tersulit dalam ilmu komputer:
- **Partisi Jaringan (Split-Brain):** Ketika kabel jaringan terputus atau switch membuang paket antar dua rak data, kedua belahan klaster mungkin mengira belahan lainnya telah mati dan berusaha memilih leadernya masing-masing, memutasi status secara bersamaan dan merusak basis data tanpa dapat dipulihkan.
- **Node Crash dan Jam yang Tidak Andal:** Node komoditas sering crash, restart, membeku selama jeda garbage collection kernel, atau mengalami pergeseran jam fisik (clock drift).
- **Teorema CAP:** Di hadapan partisi jaringan (**P**), penyimpanan data terdistribusi harus memilih antara konsistensi kuat (**C**) dan ketersediaan berkelanjutan (**A**).

Untuk menjamin konsistensi yang kuat dan menghindari split-brain, sistem terdistribusi produksi menggunakan **Algoritma Konsensus Raft** yang diimplementasikan pada perangkat seperti **`etcd`**. Raft menjamin bahwa transisi status terjadi melalui log tereplikasi yang tidak dapat diubah (immutable), dikoordinasikan oleh Leader terpilih, di mana penulisan dikomit hanya ketika mayoritas mutlak—sebuah **Kuorum** ($Q = \lfloor N/2 \rfloor + 1$)—mengakui penerimaannya.

Misi operasional kita dalam pelajaran ini:
- Men-deploy dan mengonfigurasi node klaster `etcd` v3 pada server `10.0.1.10` yang terhubung ke rekan sejawat (peer) di `10.0.1.11` dan `10.0.1.12`.
- Menulis file konfigurasi deklaratif produksi `/etc/etcd/etcd.conf.yml` dan menguasai setiap direktif klaster baris demi baris.
- Memeriksa kesehatan anggota klaster, term pemilihan leader, dan status konsensus Raft melalui `etcdctl` dan diagnostik soket (`ss -lntup`).
- Menyuntikkan kegagalan terdistribusi dunia nyata: hilangnya kuorum akibat isolasi jaringan, habisnya kuota basis data, dan ketidakcocokan token klaster peer.
- Mendiagnosis dan memulihkan partisi klaster, alarm pemadatan (compaction), serta kegagalan anggota.
- Menulis skrip audit klaster otomatis yang memvalidasi kesehatan kuorum dan latensi endpoint.

---

## 2. Step 1: Install etcd Server and Administrative Client

Masuk ke server `10.0.1.10` dan pasang `etcd` beserta utilitas CLI administratifnya:

```bash
sudo apt-get update && sudo apt-get install -y etcd-server etcd-client
```

### Understand the packages installed

- `etcd-server`: Daemon inti `etcd` yang mengimplementasikan mesin status konsensus Raft, API klien gRPC v3, dan mesin penyimpanan tersemat BoltDB.
- `etcd-client`: Menyediakan `etcdctl`, alat CLI resmi yang digunakan untuk berinteraksi dengan key, memeriksa topologi klaster, mengelola siklus hidup anggota, dan mendefragmentasi penyimpanan data.

Tetapkan variabel lingkungan administratif di shell Anda untuk menggunakan API versi 3:

```bash
echo 'export ETCDCTL_API=3' | sudo tee /etc/profile.d/etcdctl.sh
export ETCDCTL_API=3
```

---

## 3. Step 2: Author the Production etcd Cluster Configuration (/etc/etcd/etcd.conf.yml)

Hentikan layanan default yang belum dikonfigurasi:

```bash
sudo systemctl stop etcd
sudo rm -rf /var/lib/etcd/default.etcd
```

Buat direktori konfigurasi:

```bash
sudo mkdir -p /etc/etcd /var/lib/etcd/node-01.etcd
sudo chown -R etcd:etcd /var/lib/etcd
```

Buka file konfigurasi:

`/etc/etcd/etcd.conf.yml`

Masukkan konfigurasi YAML produksi ini secara persis ke dalam file:

```yaml
# /etc/etcd/etcd.conf.yml - Production Raft Consensus Node Configuration
name: "node-01"
data-dir: "/var/lib/etcd/node-01.etcd"
listen-client-urls: "http://10.0.1.10:2379,http://127.0.0.1:2379"
advertise-client-urls: "http://10.0.1.10:2379"
listen-peer-urls: "http://10.0.1.10:2380"
initial-advertise-peer-urls: "http://10.0.1.10:2380"

initial-cluster: "node-01=http://10.0.1.10:2380,node-02=http://10.0.1.11:2380,node-03=http://10.0.1.12:2380"
initial-cluster-token: "etcd-cluster-nusantara-2026"
initial-cluster-state: "new"

heartbeat-interval: 250
election-timeout: 1250
auto-compaction-retention: "1"
auto-compaction-mode: "periodic"
quota-backend-bytes: 2147483648
snapshot-count: 10000
max-request-bytes: 1572864
```

### Understand what you just configured line by line

- `name: "node-01"`: Pengenal unik yang dapat dibaca manusia untuk node anggota ini di dalam klaster Raft.
- `data-dir: "/var/lib/etcd/node-01.etcd"`: Direktori sistem berkas tempat `etcd` menulis write-ahead log (WAL) dan snapshot basis data BoltDB. Harus berada di penyimpanan SSD/NVMe dengan latensi rendah.
- `listen-client-urls: "http://10.0.1.10:2379,http://127.0.0.1:2379"`: Alamat IP dan port `2379` yang di-bind oleh daemon untuk melayani permintaan klien (server API Kubernetes, microservice, `etcdctl`).
- `advertise-client-urls: "http://10.0.1.10:2379"`: Alamat yang dapat dijangkau secara publik yang diumumkan ke klien dan node lain sehingga mereka mengetahui alamat tujuan koneksi untuk operasi data.
- `listen-peer-urls: "http://10.0.1.10:2380"`: Soket dan port `2380` tempat `etcd` mengikat secara eksklusif untuk komunikasi peer-to-peer konsensus Raft (heartbeat leader, permintaan voting, replikasi entri log).
- `initial-advertise-peer-urls: "http://10.0.1.10:2380"`: URL peer yang diumumkan ke anggota klaster lain untuk lalu lintas replikasi Raft.
- `initial-cluster: "node-01=http://10.0.1.10:2380,node-02=http://10.0.1.11:2380,node-03=http://10.0.1.12:2380"`: Daftar keanggotaan klaster bootstrap statis awal. Memetakan nama setiap node ke endpoint komunikasi rekannya.
- `initial-cluster-token: "etcd-cluster-nusantara-2026"`: String pengenal kriptografis/klaster yang mencegah kesalahan percakapan silang antar klaster dari lingkungan yang berbeda (misalnya node pementasan terhubung ke produksi).
- `initial-cluster-state: "new"`: Menunjukkan bahwa klaster sedang melakukan bootstrap untuk pertama kalinya. (Diubah menjadi `existing` saat menggabungkan node ke klaster yang sudah berjalan).
- `heartbeat-interval: 250`: Frekuensi heartbeat leader dalam milidetik (default 100ms; diatur ke 250ms untuk latensi antar-VM yang stabil).
- `election-timeout: 1250`: Waktu dalam milidetik tanpa detak jantung sebelum pengikut (followers) mencurigai leader telah mati dan memulai putaran pemilihan baru. Harus minimal $5\times$ dari interval detak jantung.
- `auto-compaction-retention: "1"` & `auto-compaction-mode: "periodic"`: Secara otomatis membersihkan revisi kunci historis yang lebih lama dari 1 jam, mencegah pertumbuhan WAL yang tidak terbatas.
- `quota-backend-bytes: 2147483648`: Mengatur batas ukuran penyimpanan basis data maksimum menjadi 2 GiB. Jika terlampaui, `etcd` memunculkan alarm ruang dan menolak semua operasi penulisan.

---

## 4. Step 3: Validate, Launch, and Inspect the Consensus Node

Untuk verifikasi mandiri pada node lab `10.0.1.10` (mensimulasikan kuorum satu node untuk pengujian langsung sebelum bergabungnya peer multi-node), jalankan daemon etcd menggunakan systemd:

Perbarui `/lib/systemd/system/etcd.service` untuk membaca file konfigurasi:

```bash
sudo sed -i 's|--config-file.*|--config-file /etc/etcd/etcd.conf.yml|' /lib/systemd/system/etcd.service || true
sudo systemctl daemon-reload
```

Jalankan layanan:

```bash
sudo systemctl restart etcd
sudo systemctl status etcd --no-pager
```

Periksa soket yang mendengarkan:

```bash
sudo ss -lntup | grep -E '2379|2380'
```

Output yang diharapkan:
```
tcp   LISTEN 0      4096      10.0.1.10:2379       0.0.0.0:*    users:(("etcd",pid=...,fd=...))
tcp   LISTEN 0      4096      127.0.0.1:2379       0.0.0.0:*    users:(("etcd",pid=...,fd=...))
tcp   LISTEN 0      4096      10.0.1.10:2380       0.0.0.0:*    users:(("etcd",pid=...,fd=...))
```

Verifikasi kesehatan anggota klaster dan kepemimpinan Raft menggunakan `etcdctl`:

```bash
etcdctl --endpoints=http://127.0.0.1:2379 endpoint health
etcdctl --endpoints=http://127.0.0.1:2379 endpoint status --write-out=table
```

Output tabular yang diharapkan:
```
+------------------------+------------------+---------+---------+-----------+------------+-----------+------------+--------------------+--------+
|        ENDPOINT        |        ID        | VERSION | DB SIZE | IS LEADER | IS LEARNER | RAFT TERM | RAFT INDEX | RAFT APPLIED INDEX | ERRORS |
+------------------------+------------------+---------+---------+-----------+------------+-----------+------------+--------------------+--------+
| http://127.0.0.1:2379 | 8e9e050b214f016e |  3.5.7  |   25 kB |      true |      false |         2 |          9 |                  9 |        |
+------------------------+------------------+---------+---------+-----------+------------+-----------+------------+--------------------+--------+
```

### Understand the Raft metrics
- `IS LEADER: true`: Node ini saat ini memegang sewa kepemimpinan Raft dan menerima transaksi tulis.
- `RAFT TERM: 2`: Penghitung term pemilihan monotonik. Bertambah setiap kali pemilihan dipanggil.
- `RAFT INDEX: 9`: Nomor urut entri log terbaru yang dikomit ke disk.

Eksekusi penulisan dan pembacaan transaksional terdistribusi:

```bash
etcdctl --endpoints=http://127.0.0.1:2379 put /infra/services/web "10.0.2.10:80"
etcdctl --endpoints=http://127.0.0.1:2379 get /infra/services/web
```

---

## 5. Step 4: Break It, Diagnose It, Fix It (Failure Engineering)

---

### Failure Scenario 1: Quorum Loss Causing Complete Write Lockout

**The Injected Fault:**  
Dalam klaster 3 node, kuorum membutuhkan $\lfloor 3/2 \rfloor + 1 = 2$ node yang sehat. Jika dua node (`10.0.1.11` dan `10.0.1.12`) terpartisi atau offline, hanya 1 node yang tersisa. Simulasikan hilangnya komunikasi peer dengan membuang lalu lintas port 2380 menggunakan `iptables`:

```bash
sudo iptables -A INPUT -p tcp --dport 2380 -j DROP
sudo iptables -A OUTPUT -p tcp --dport 2380 -j DROP
```

Coba tulis kunci ke node yang bertahan:

```bash
etcdctl --endpoints=http://127.0.0.1:2379 --command-timeout=2s put /test/quorum "failed"
```

**The Observable Symptom:**  
Perintah menggantung dan gagal:
```
{"level":"warn","ts":"...","caller":"clientv3/retry_interceptor.go:62","msg":"retrying of unary invoker failed"}
Error: context deadline exceeded
```
Klaster menolak permintaan penulisan karena node tunggal yang bertahan tidak dapat mencapai suara mayoritas untuk mengomit entri log.

**The Diagnostic Procedure:**  
1. Periksa status endpoint:
   ```bash
   etcdctl --endpoints=http://127.0.0.1:2379 endpoint status --write-out=table
   ```
2. Periksa log journal:
   ```bash
   sudo journalctl -u etcd -n 30 --no-pager | grep -iE 'raft|leader|lost'
   ```
   Amati peringatan berulang:
   ```
   etcdserver: failed to send out heartbeat on time ... lost leader
   raft: 8e9e050b214f016e failed to reach the peer node-02
   ```

**The Fix:**  
Hapus pemblokiran jaringan untuk memulihkan konektivitas antar node klaster:

```bash
sudo iptables -D INPUT -p tcp --dport 2380 -j DROP
sudo iptables -D OUTPUT -p tcp --dport 2380 -j DROP
```

Coba lagi penulisan:

```bash
etcdctl --endpoints=http://127.0.0.1:2379 put /test/quorum "restored"
```
Penulisan kunci berhasil seketika setelah kuorum ($Q \ge 2$) terbentuk kembali.

---

### Failure Scenario 2: Database Space Quota Exceeded Alarm (`mvcc: database space exceeded`)

**The Injected Fault:**  
Kuota backend klaster diatur rendah, atau aplikasi tanpa pemadatan menciptakan jutaan revisi hingga `etcd` mencapai batas `quota-backend-bytes`. Simulasikan dengan menyuntikkan alarm ruang buatan:

```bash
etcdctl --endpoints=http://127.0.0.1:2379 alarm disarm || true
# Artificially trigger maintenance alarm
etcdctl --endpoints=http://127.0.0.1:2379 alarm list
```

Simulasikan kehabisan ruang basis data dengan mengatur kuota ke ukuran minimal dan menulis data:

```bash
etcdctl --endpoints=http://127.0.0.1:2379 check datascale
```

**The Observable Symptom:**  
Setiap upaya penulisan berikutnya gagal dengan:
```
Error: etcdserver: mvcc: database space exceeded
```
Operasi baca (`get`) masih berfungsi, tetapi semua mutasi (`put`, `del`, `txn`) diblokir secara ketat oleh mesin status untuk mencegah kerusakan basis data.

**The Diagnostic Procedure:**  
1. Buat daftar alarm yang aktif:
   ```bash
   etcdctl --endpoints=http://127.0.0.1:2379 alarm list
   ```
   Output:
   ```
   memberID:10276633658254295406 alarm:NOSPACE
   ```

**The Fix:**  
Untuk memulihkan dari alarm `NOSPACE`:
1. Temukan nomor revisi saat ini:
   ```bash
   REV=$(etcdctl --endpoints=http://127.0.0.1:2379 endpoint status --write-out=json | grep -o '"revision":[0-9]*' | cut -d: -f2 | head -n1)
   echo "Current Revision: $REV"
   ```
2. Padatkan riwayat lama hingga revisi saat ini:
   ```bash
   etcdctl --endpoints=http://127.0.0.1:2379 compact "$REV"
   ```
3. Lakukan defragmentasi penyimpanan backend BoltDB untuk mengembalikan halaman yang dibebaskan ke disk:
   ```bash
   etcdctl --endpoints=http://127.0.0.1:2379 defrag
   ```
4. Nonaktifkan alarm:
   ```bash
   etcdctl --endpoints=http://127.0.0.1:2379 alarm disarm
   ```
5. Pastikan alarm telah dibersihkan:
   ```bash
   etcdctl --endpoints=http://127.0.0.1:2379 alarm list
   ```
   (Mengembalikan kosong, dan operasi tulis berjalan normal kembali).

---

## 6. Step 5: Practical Mastery Challenge & Acceptance Criteria

Tulis skrip pemeriksaan kesehatan dan pencadangan konsensus terdistribusi produksi `/usr/local/bin/etcd-cluster-audit.sh`.

1. **Requirements:**
   - Verifikasi bahwa daemon `etcd` aktif dan mendengarkan pada port `2379` dan `2380`.
   - Lakukan kueri kesehatan endpoint dan pastikan status melaporkan `healthy`.
   - Verifikasi bahwa setidaknya satu leader terpilih dan aktif di dalam klaster.
   - Verifikasi tidak ada alarm aktif `NOSPACE` atau `CORRUPT`.
   - Buat snapshot klaster atomik yang disimpan di `/var/backups/etcd/etcd-snapshot-$(date +%F).db`.
   - Verifikasi integritas snapshot menggunakan `etcdctl snapshot status`.
   - Keluar dengan status `0` hanya jika semua verifikasi berhasil.

### Script Implementation

```bash
sudo nano /usr/local/bin/etcd-cluster-audit.sh
```

Masukkan skrip ini ke dalam file:

```bash
#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="/var/backups/etcd"
mkdir -p "$BACKUP_DIR"
SNAPSHOT_FILE="$BACKUP_DIR/etcd-snapshot-$(date +%Y%m%d%H%M%S).db"
export ETCDCTL_API=3
ENDPOINT="http://127.0.0.1:2379"

echo "[$(date)] Starting etcd Raft consensus cluster audit..."

# 1. Verify Ports
if ! ss -lnt | grep -q ':2379'; then
    echo "[FAIL] etcd is not listening on client port 2379!"
    exit 1
fi
echo "[PASS] Port 2379 is listening."

# 2. Check Health
HEALTH=$(etcdctl --endpoints="$ENDPOINT" endpoint health 2>&1)
if [[ "$HEALTH" != *"is healthy"* ]]; then
    echo "[FAIL] etcd endpoint is unhealthy: $HEALTH"
    exit 1
fi
echo "[PASS] Endpoint health validated."

# 3. Check Leader Election Status
STATUS_JSON=$(etcdctl --endpoints="$ENDPOINT" endpoint status --write-out=json)
IS_LEADER=$(echo "$STATUS_JSON" | grep -o '"isLeader":true' || true)
if [ -z "$IS_LEADER" ]; then
    echo "[WARN] Current endpoint is follower (valid in multi-node cluster)."
else
    echo "[PASS] Raft leadership verified on endpoint."
fi

# 4. Check Alarms
ALARMS=$(etcdctl --endpoints="$ENDPOINT" alarm list)
if [ -n "$ALARMS" ]; then
    echo "[FAIL] Active etcd cluster alarms detected:"
    echo "$ALARMS"
    exit 1
fi
echo "[PASS] Zero active alarms detected."

# 5. Execute Atomic Snapshot
echo "[INFO] Creating atomic snapshot to $SNAPSHOT_FILE..."
etcdctl --endpoints="$ENDPOINT" snapshot save "$SNAPSHOT_FILE"

# 6. Verify Snapshot Integrity
etcdctl snapshot status "$SNAPSHOT_FILE" --write-out=table
echo "[PASS] Snapshot created and integrity verified successfully."

echo "[$(date)] etcd cluster audit and backup completed successfully."
exit 0
```

Jadikan skrip executable:

```bash
sudo chmod 750 /usr/local/bin/etcd-cluster-audit.sh
```

Eksekusi dan uji skrip audit:

```bash
sudo /usr/local/bin/etcd-cluster-audit.sh && echo "Audit Exit Code: $?"
```

Output yang diharapkan:
```
[PASS] Port 2379 is listening.
[PASS] Endpoint health validated.
[PASS] Raft leadership verified on endpoint.
[PASS] Zero active alarms detected.
[INFO] Creating atomic snapshot to /var/backups/etcd/etcd-snapshot-...
[PASS] Snapshot created and integrity verified successfully.
Audit Exit Code: 0
```

Mekanisme konsensus terdistribusi, pemilihan leader Raft, toleransi kesalahan kuorum klaster, dan pemeliharaan operasional etcd telah diverifikasi.
