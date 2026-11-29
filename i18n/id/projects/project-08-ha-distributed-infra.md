---
i18n:
  source: projects/project-08-ha-distributed-infra.md
  source_hash: 5514978c1ad3
  status: translated
---

# Proyek 08: Ketersediaan Tinggi dan Infrastruktur Terdistribusi

**Tahap**: Tahap 6–7 — Rekayasa Keandalan & Sistem Terdistribusi  
**Prasyarat**: `I2`, `K2`, `L1`, Proyek 03, 05, 07  
**Tingkat Kompetensi Target**: Tingkat 4–5 (Redundansi, Konsensus/Replikasi, & Pemulihan Bencana)

---

## 1. Persyaratan

### 1.1 Persyaratan Fungsional
- **FR-1 (Load Balancer HA — VRRP yang Tetap Hidup)**:
  - Terapkan penyeimbang beban kedua `lb-02` (`10.20.1.131` di `VLAN 30 DMZ`) bersama `lb-01` (`10.20.1.130`).
  - Konfigurasikan `keepalived` VRRP yang mengelola IP Virtual mengambang (`VIP`: `10.20.1.129/27`) dengan `vrrp_script chk_haproxy` (`killall -0 haproxy` atau `pidof haproxy`) sehingga VIP gagal secara otomatis jika proses `lb-01` atau `haproxy`-nya mati.
  - Perbarui aturan DNAT `gw-edge-01` (TCP/443) untuk menargetkan VIP `10.20.1.129`.
- **FR-2 (DNS HA Resmi — BIND9 Primer/Sekunder)**:
  - Terapkan `ns2.corp.example.internal` (`10.20.1.12` di `VLAN 10 MGMT`) sebagai server nama sekunder BIND9.
  - Konfigurasikan transfer zona `AXFR`/`IXFR` dari `ns1` ke `ns2` yang diautentikasi dengan **TSIG** (`HMAC-SHA256`) dan `also-notify` untuk propagasi segera.
  - Iklankan `10.20.1.10` dan `10.20.1.12` ke semua klien.
- **FR-3 (Identitas HA — OpenLDAP `syncrepl` Multi-Penyedia / MirrorMode)**:
  - Terapkan `ldap2.corp.example.internal` (`10.20.1.13` di `VLAN 10 MGMT`).
  - Konfigurasikan overlay OpenLDAP `syncprov` dan `olcSyncrepl` melalui LDAPS (`tls_reqcert=demand`) untuk replikasi direktori real-time yang berkelanjutan.
  - Konfigurasikan `sssd` pada klien dengan daftar URI failover (`ldaps://ldap.corp.example.internal,ldaps://ldap2.corp.example.internal`).
- **FR-4 (Database HA — Replikasi Streaming PostgreSQL)**:
  - Terapkan `db-01` utama PostgreSQL (`10.20.1.66` di `VLAN 40 DATA`) dan `db-02` siaga (`10.20.1.67` di `VLAN 40 DATA`).
  - Konfigurasikan **replikasi streaming WAL** fisik menggunakan peran `replicator` khusus, `pg_hba.conf` `scram-sha-256` + `hostssl`, dan slot replikasi (`pg_create_physical_replication_slot`).
- **FR-5 (Latihan Failover Pemulihan Bencana)**:
  - Jalankan latihan failover DR yang terdokumentasi: simulasikan kerugian total `db-01`, promosikan `db-02` (`pg_ctl promote`), verifikasi keberhasilan penulisan aplikasi, dan ukur **RTO** dan **RPO** aktual.

### 1.2 Persyaratan Non-Fungsional
- **NFR-1 (Target RTO/RPO)**:
  - RTO failover Edge LB (`VIP`): $\le 5\text{ seconds}$.
  - Ketersediaan baca DNS & LDAP selama kehilangan node tunggal: $0\text{ seconds}$ waktu henti.
  - RTO promosi manual/skrip PostgreSQL: $\le 120\text{ seconds}$; RPO: $< 1\text{ second}$ (streaming asinkron) atau $0$ (sinkronisasi).
- **NFR-2 (Pencegahan Otak Terpisah)**: VRRP harus menggunakan `unicast_peer` jika multicast dibatasi, dan `nftables` harus secara eksplisit mengizinkan VRRP (protokol IP `112`) antara `lb-01` dan `lb-02`.

---

## 2. Kendala

- **Tidak Ada Transfer atau Replikasi Zona Plaintext**: BIND9 `allow-transfer` harus memerlukan kunci TSIG; Replikasi PostgreSQL harus memerlukan `hostssl` + `scram-sha-256`.
- **Tidak Ada Lag Replikasi yang Tidak Dipantau**: Eksportir Prometheus/PostgreSQL atau `pg_stat_replication` harus diperiksa sebagai bagian dari verifikasi kesehatan.

---

## 3. Arsitektur

```mermaid
flowchart TB
    GW["gw-edge-01 (DNAT :443 -> VIP 10.20.1.129)"] --> VIP["Floating VIP: 10.20.1.129<br/>(Keepalived VRRP)"]

    subgraph DMZ["VLAN 30 DMZ"]
        VIP --- LB1["lb-01 (MASTER, .130)<br/>HAProxy + Keepalived"]
        VIP -.->|Failover| LB2["lb-02 (BACKUP, .131)<br/>HAProxy + Keepalived"]
        LB1 --> WEB["web-01 / web-02"]
        LB2 --> WEB
    end

    subgraph MGMT["VLAN 10 MGMT"]
        NS1["ns1 (.10) Primary"] -->|TSIG AXFR/NOTIFY| NS2["ns2 (.12) Secondary"]
        LDAP1["ldap1 (.11) Provider"] <-->|syncrepl LDAPS| LDAP2["ldap2 (.13) Consumer/Mirror"]
    end

    subgraph DATA["VLAN 40 DATA"]
        DB1["db-01 (.66) Primary"] -->|WAL Streaming + Slot| DB2["db-02 (.67) Standby"]
    end

    WEB -->|TCP :5432| DB1
```


---

## 4. Analisis Ketergantungan

| Komponen | Ketergantungan Hulu | Tanggungan Hilir | Dampak Kegagalan |
| :--- | :--- | :--- | :--- |
| **VRRP yang dipertahankan** | IP proto `112` diperbolehkan di `nftables`, `net.ipv4.ip_nonlocal_bind=1` | Lalu lintas HTTPS masuk ke `VIP` | Split-brain (keduanya mengklaim VIP) jika proto `112` diblokir |
| **BIND9 TSIG `AXFR`** | Mencocokkan kunci TSIG + sinkronisasi waktu `chronyd` (miring `< 300s`) | Kesegaran zona `ns2` | `ns2` menyajikan catatan basi hingga SOA `expire` |
| **BukaLDAP `syncrepl`** | Modul `syncprov`, rantai kepercayaan LDAPS | Status direktori `ldap2` | Pengguna/kata sandi baru tidak direplikasi ke `ldap2` |
| **Streaming PostgreSQL** | `db-01` Retensi WAL (`wal_keep_size` / slot), `hostssl` | Mata uang siaga `db-02` | Jika slot menjadi yatim piatu dan `db-02` mati dalam jangka panjang, `pg_wal` mengisi disk `db-01` |

---

## 5. Pedoman Pelaksanaan

### 5.1 VRRP yang Tetap Hidup (`lb-01` & `lb-02`)
Atur `net.ipv4.ip_nonlocal_bind = 1` di `/etc/sysctl.d/99-vip.conf` sehingga HAProxy dapat mengikat ke `10.20.1.129` bahkan pada node `BACKUP`.
`/etc/keepalived/keepalived.conf` pada `lb-01` (`MASTER`, `priority 100`; pada `lb-02`: `BACKUP`, `priority 90`):

```ini
vrrp_script chk_haproxy {
    script "/usr/bin/killall -0 haproxy"
    interval 2
    weight -20
}

vrrp_instance VI_WEB {
    state MASTER
    interface eth0
    virtual_router_id 51
    priority 100
    advert_int 1
    authentication {
        auth_type PASS
        auth_pass StrongVrrpPass
    }
    virtual_ipaddress {
        10.20.1.129/27
    }
    track_script {
        chk_haproxy
    }
}
```


### 5.2 BIND9 Pratama/Menengah dengan TSIG
Hasilkan kunci pada `ns1`: `tsig-keygen -a hmac-sha256 ns1-ns2-key > /etc/bind/tsig.key`.
Pada `ns1`: `allow-transfer { key "ns1-ns2-key"; }; also-notify { 10.20.1.12; };`
Pada `ns2`: `type secondary; primaries { 10.20.1.10 key "ns1-ns2-key"; };`

### 5.3 BukaLDAP `syncrepl`
Muat modul `syncprov`, konfigurasikan `olcOverlay=syncprov` di `olcDatabase={1}mdb,cn=config`, dan konfigurasikan `olcSyncrepl` di `ldap2` dengan `provider=ldaps://ldap.corp.example.internal:636`, `type=refreshAndPersist`, `tls_reqcert=demand`.

### 5.4 Replikasi Streaming PostgreSQL
Pada `db-01` (`postgresql.conf`):

```ini
listen_addresses = '10.20.1.66,127.0.0.1'
wal_level = replica
max_wal_senders = 5
max_replication_slots = 5
ssl = on
```

Buat pengguna & slot replikasi di `db-01`:

```sql
CREATE ROLE replicator WITH REPLICATION LOGIN PASSWORD '<strong_pw>';
SELECT pg_create_physical_replication_slot('standby_db02');
```

Bootstrap `db-02` melalui `pg_basebackup -h 10.20.1.66 -D /var/lib/postgresql/data -U replicator -P -v -R -X stream -S standby_db02`.

---

## 6. Desain Keamanan

- **Replikasi Terautentikasi**: TSIG (`HMAC-SHA256`) untuk DNS, LDAPS `tls_reqcert=demand` untuk OpenLDAP, dan `hostssl` + `scram-sha-256` untuk PostgreSQL.
- **Isolasi VRRP**: Firewall `gw-edge-01` dan firewall host mengizinkan VRRP (`ip protocol 112`) hanya antara `10.20.1.130` dan `10.20.1.131`.

---

## 7. Rencana Verifikasi

| ID Tes | Sasaran | Perintah / Metode | Kriteria Lulus yang Diharapkan |
| :--- | :--- | :--- | :--- |
| **V-01** | VIP yang tetap hidup | `ip addr show` pada `lb-01` dan `lb-02` | `10.20.1.129/27` hanya aktif di `lb-01` |
| **V-02** | Transfer BIND9 | Tingkatkan serial SOA di `ns1`, muat ulang, kueri `dig @10.20.1.12 SOA corp.example.internal` | `ns2` mencerminkan serial baru dalam hitungan detik |
| **V-03** | Sinkronisasi OpenLDAP | Tambahkan pengguna uji di `ldap1`; pertanyaan `ldapsearch -H ldaps://ldap2...` | Pengguna segera muncul di `ldap2` |
| **V-04** | Sinkronisasi PostgreSQL | `SELECT client_addr, state, sync_state FROM pg_stat_replication;` di `db-01` | `10.20.1.67`, `streaming`, `async` (atau `sync`) |

---

## 8. Pengujian Kegagalan

### Kesalahan 1: Proses HAProxy `lb-01` Crash
- **Injeksi**: `systemctl stop haproxy` pada `lb-01` saat menjalankan `while true; do curl -sk https://www.example.com/healthz; sleep 0.5; done`.
- **Hasil yang Diharapkan**: `chk_haproxy` menurunkan prioritas `lb-01` sebanyak 20 (`80 < 90`), `lb-02` mengasumsikan `MASTER` dan mengklaim `10.20.1.129` dalam waktu ~3 detik.

### Kesalahan 2: Simulasi Otak Terpisah VRRP
- **Injeksi**: Blokir protokol IP `112` di firewall lokal `lb-02`.
- **Diagnostik**: `lb-01` dan `lb-02` menahan `10.20.1.129` (`ip addr`), menyebabkan ARP mengepak -> `tcpdump -i eth0 proto 112` menampilkan iklan yang hilang -> memulihkan aturan firewall.

### Kesalahan 3: Latihan Failover PostgreSQL DR Penuh
- **Injeksi**: `systemctl stop postgresql` pada `db-01` (simulasi kehilangan perangkat keras).
- **Pemulihan**: Promosikan `db-02` (`pg_ctlcluster ... promote` di Debian atau `pg_ctl promote` di RHEL), verifikasi `SELECT pg_is_in_recovery();` mengembalikan `f`, masukkan baris pengujian, dan catat RTO/RPO.

---

## 9. Persyaratan Dokumentasi

1. **Matriks Failover HA**: Setiap titik kegagalan (SPOF) dihilangkan dan SPOF yang tersisa didokumentasikan.
2. **DR Runbook (Promosi PostgreSQL)**: Prosedur promosi langkah demi langkah dan sinkronisasi ulang pasca-failover (`pg_rewind` / `pg_basebackup`) yang tepat.
3. **Laporan RTO/RPO Terukur**: Stempel waktu dari injeksi kesalahan hingga pemulihan layanan.

---

## 10. Kriteria Evaluasi

| Kriteria | Berat | Tingkat Penilaian | Lulus Standar |
| :--- | :--- | :--- | :--- |
| VRRP + HAProxy VIP Failover | 25% | Tingkat 4 | Migrasi VIP otomatis $\le 5\text{s}$ di HAProxy berhenti |
| BIND9 TSIG Primer/Sekunder & OpenLDAP `syncrepl` | 25% | Tingkat 4 | Pembaruan langsung menyebar secara otomatis melalui saluran yang diautentikasi |
| Replikasi & Slot Streaming PostgreSQL | 25% | Tingkat 4–5 | `pg_stat_replication` sehat; `hostssl` diberlakukan |
| Latihan Failover DR & Diagnosis Otak Terpisah | 25% | Tingkat 5 | Bersihkan promosi `db-02` dengan RTO/RPO terukur |
