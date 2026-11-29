---
i18n:
  source: projects/capstone-independent-engineering.md
  source_hash: 3b213075374d
  status: translated
---

# Final Capstone: Rekayasa Sistem Independen & Tolok Ukur Modul A LKS 2026

**Tahap**: Penilaian Integrasi Kelulusan / Tolok Ukur  
**Prasyarat**: Semua Mata Pelajaran Kurikulum (`A1`–`L2`) & Proyek 01–08  
**Tingkat Kompetensi Target**: Level 5 (Merancang, Mempertahankan, & Memulihkan Sistem Kompleks dalam Ambiguitas)

---

## 1. Persyaratan

### 1.1 Ringkasan Klien Tidak Lengkap (Ambiguitas yang Disengaja)
Anda dipekerjakan sebagai Insinyur Sistem Utama untuk **Nusantara FinTech Labs**, yang bermigrasi dari pengaturan server tunggal ad-hoc ke infrastruktur Linux yang tersegmentasi, otomatis, dapat diamati, dan sangat tersedia. Ringkasan pemangku kepentingan hanya menyatakan:

> *"Kami memerlukan lingkungan multi-tingkat yang aman untuk ~120 pengguna korporat dan portal web publik (`portal.nusantara.local` / `portal.nusantara.example`), login direktori internal di semua server, email internal untuk peringatan sistem dan staf (`@nusantara.example`), penyediaan otomatis, pemantauan/pencadangan terpusat, dan tidak ada satu titik kegagalan pun di tingkat web. Anggaran membatasi kami pada blok pribadi `/23` (`172.16.10.0/23`)."*

### 1.2 Hasil Rekayasa Wajib
1. **Klarifikasi Persyaratan & Analisis Kesenjangan**: Identifikasi setiap persyaratan yang tidak ditentukan (model kepercayaan TLS, target RTO/RPO, cakrawala terpisah DNS, anti-spoofing email, retensi cadangan) dan dokumentasikan asumsi eksplisit.
2. **Catatan Keputusan Arsitektur (ADR)**: Tulis setidaknya **3 ADR formal** (misalnya, *ADR-001: Pilihan Model Firewall & Segmentasi*, *ADR-002: Hierarki Kepercayaan Internal PKI*, *ADR-003: Strategi Penyeimbangan Beban & Replikasi Basis Data HA*) dengan Konteks, Opsi yang Dipertimbangkan, Keputusan, dan Trade-off.
3. **Desain Topologi & VLSM IPAM**: Partisi `172.16.10.0/23` menjadi VLAN yang tidak tumpang tindih (`MGMT`, `CORP`, `DMZ`, `DATA`, `VPN`, `RESERVED`).
4. **Pembuatan Otomatis Penuh + Terverifikasi (Lingkup Tolok Ukur Modul A LKS 2026)**:
   - Edge Linux Router/Firewall (`nftables` SNAT/DNAT + segmentasi antar-VLAN + WireGuard VPN)
   - OpenSSL PKI dua tingkat + DNS split-horizon BIND9 (dengan zona maju/mundur dan delegasi subdomain)
   - OpenLDAP (LDAPS) + SSSD di semua host Linux
   - Postfix + Dovecot + Roundcube (otorisasi LDAPS, STARTTLS/IMAPS, SPF/DKIM/DMARC)
   - HAProxy (VRP VRRP yang dipertahankan, penghentian TLS, pembatasan laju) + 2x backend Nginx/PHP-FPM + replikasi streaming PostgreSQL
   - Idempotent Ansible + penyediaan OpenTofu + `auditd` + `rsyslog` mTLS + Prometheus/Grafana/Alertmanager + cadangan `restic`/`borg` terverifikasi.
5. **Pemulihan Injeksi Kesalahan Langsung**: Mendiagnosis dan memulihkan **5 kesalahan lintas lapisan yang disuntikkan** dalam jendela benchmark 90 menit tanpa menonaktifkan kontrol keamanan.
6. **Pertahanan Arsitektur Lisan & Tertulis**: Pertahankan aliran paket, domain kegagalan, dan trade-off ADR di hadapan panel tinjauan teknis.

### 1.3 Persyaratan Non-Fungsional
- **NFR-1 (Reprodusibilitas)**: Tumpukan penuh dapat dibangun kembali melalui `tofu apply` + `ansible-playbook site.yml` dengan `changed=0` saat dijalankan kedua.
- **NFR-2 (Zero Fragile Hacks)**: Menonaktifkan verifikasi `nftables`, `SELinux`/`AppArmor`, atau TLS (`-k` / `tls_reqcert=never`) langsung menyebabkan kegagalan penilaian.

---

## 2. Kendala

- **Ruang Alamat**: Benar-benar `172.16.10.0/23` (`172.16.10.0` – `172.16.11.255`, 510 alamat host yang dapat digunakan di semua segmen).
- **Anggaran Waktu (Simulasi LKS Modul A 2026)**:
  - Tahap 1 (Desain, IPAM, & ADR): 90 menit
  - Fase 2 (Pembangunan Inti & Otomatisasi): 4 jam
  - Fase 3 (Injeksi Kesalahan & Pertahanan): 90 menit
- **Heterogenitas OS**: Armada harus mencakup setidaknya satu node Debian/Ubuntu dan satu node keluarga RHEL (Rocky/AlmaLinux) yang dikelola oleh basis kode Ansible yang sama.

---

## 3. Arsitektur

```mermaid
flowchart TB
    EXT["External / Internet"] -->|HTTPS :443 / SMTP :25 / WG :51820| GW["gw-edge-01<br/>Linux Router + nftables + WireGuard"]

    subgraph DMZ["VLAN 30: DMZ"]
        VIP["VIP (Keepalived)"] --- LB1["lb-01 (HAProxy)"]
        VIP --- LB2["lb-02 (HAProxy)"]
        LB1 & LB2 --> WEB1["web-01 (Nginx+PHP)"]
        LB1 & LB2 --> WEB2["web-02 (Nginx+PHP)"]
        MAIL["mail-01 (Postfix+Dovecot+DKIM+Roundcube)"]
    end

    subgraph MGMT["VLAN 10: MGMT"]
        NS1["ns1 / ns2 (BIND9 Split-Horizon)"]
        LDAP["ldap1 / ldap2 (OpenLDAP syncrepl)"]
        OBS["obs-01 (Prometheus+Grafana+rsyslog+restic)"]
    end

    subgraph DATA["VLAN 40: DATA"]
        DB1["db-01 (PostgreSQL Primary)"] -->|WAL Stream| DB2["db-02 (Standby)"]
    end

    GW --> DMZ
    GW --> MGMT
    DMZ -->|Restricted Ports Only| DATA
    DMZ -->|DNS :53 / LDAPS :636| MGMT
    DMZ & DATA & MGMT -->|mTLS :6514 / Metrics :9100| OBS
```


---

## 4. Analisis Ketergantungan

| Lapisan | Ketergantungan Jalur Kritis | Radius Ledakan jika Gagal |
| :--- | :--- | :--- |
| **L1/L2/L3 (`gw-edge-01`)** | VLAN 802.1Q, `ip_forward=1`, `nftables` | Total pemadaman antar-VLAN & WAN |
| **Waktu & Penamaan (`chrony` + `BIND9`)** | NTP hulu, tampilan cakrawala terpisah, TSIG | Kesalahan sertifikat TLS, kegagalan pencarian SSSD/Mail |
| **Kepercayaan & Identitas (`PKI` + `OpenLDAP`)** | Root Offline -> CA Menengah, LDAPS `syncrepl` | Kegagalan autentikasi SSH/Mail/Web |
| **Data & Tepi (`PostgreSQL` + `Keepalived`)** | Slot streaming WAL, proto VRRP `112` | Gangguan baca/tulis aplikasi |
| **Bidang Kontrol (`Ansible` + `obs-01`)** | `vault.yml`, `rsyslog` mTLS, `restic` | Hilangnya otomatisasi, visibilitas, dan kemampuan DR |

---

## 5. Pedoman Pelaksanaan

### Fase 1: Persyaratan, ADR, & IPAM
1. Menghasilkan `docs/requirements-analysis.md` yang menyelesaikan semua ambiguitas dari ringkasan klien.
2. Menghasilkan `docs/adr/001-firewall.md`, `002-pki-identity.md`, dan `003-ha-strategy.md`.
3. Menghasilkan partisi `docs/ipam.md` `172.16.10.0/23` (misalnya, `/24` untuk `CORP` yang mendukung ~120+ host, `/26` untuk `MGMT`, `/26` untuk `DATA`, `/27` untuk `DMZ`, `/28` untuk `VPN`, sisanya `RESERVED`).

### Fase 2: Pembuatan & Otomatisasi
1. Penyediaan VM melalui OpenTofu (`tofu apply`), menghasilkan `inventory/hosts.yml`.
2. Jalankan `ansible-playbook site.yml --ask-vault-pass` untuk mengonfigurasi:
   - Pengerasan dasar + `chrony` + `auditd`
   - VLAN `gw-edge-01` + `nftables` + WireGuard
   - PKI + BIND9 primer/sekunder + OpenLDAP `syncrepl` + SSSD
   - HAProxy VIP + Nginx/PHP-FPM + PostgreSQL utama/siaga
   - Observabilitas & pencadangan Postfix/Dovecot/Roundcube + `obs-01`.
3. Jalankan `ansible-playbook site.yml` untuk kedua kalinya untuk membuktikan `changed=0`.

### Fase 3: Verifikasi & Kesiapan Injeksi Kesalahan
Ambil keluaran dasar untuk setiap layanan sebelum pemeriksaan injeksi kesalahan dimulai.

---

## 6. Desain Keamanan

- **Pertahanan Mendalam**: Segmentasi perimeter `nftables` + `nftables` tingkat host + penegakan `SELinux`/`AppArmor` + audit syscall `auditd` + TLS 1.2/1.3 di mana saja + cadangan terenkripsi.
- **Zero Plaintext Protocols**: Tanpa Telnet, HTTP tidak terenkripsi (auto-301 ke HTTPS), ikatan sederhana LDAP tidak terenkripsi, atau syslog teks biasa.

---

## 7. Rencana Verifikasi

| Domain | Perintah Verifikasi | Kriteria Lulus |
| :--- | :--- | :--- |
| **Jaringan** | `ip route`, `nft list ruleset`, `conntrack -L`, `wg show` | Segmentasi yang bersih; SNAT/DNAT & WG terverifikasi |
| **DNS & PKI** | `dig` tampilan internal vs eksternal; `openssl s_client -verify_return_error` | Split-horizon diberlakukan; `Verify return code: 0 (ok)` |
| **Identitas** | `getent passwd <ldap_user>`, `ssh <ldap_user>@web-01` | SSSD menyelesaikan & mengautentikasi di seluruh Debian & RHEL |
| **Surat** | `swaks` pengiriman terotentikasi + Roundcube + `dig TXT` | DKIM ditandatangani, SPF/DMARC valid, relai terbuka ditolak |
| **Web & HA** | `curl https://portal.nusantara.example`, hentikan `lb-01` HAProxy | VIP memigrasikan $\le 5\text{s}$; lalu lintas backend berlanjut |
| **Ob & DR** | `ausearch`, log jarak jauh `obs-01`, `restic restore`, `db-02` promosikan | Pemulihan yang diverifikasi checksum; promosi DB bersih |
| **Otomasi** | `ansible-playbook site.yml` kedua dijalankan | `changed=0 failed=0` |

---

## 8. Pengujian Kegagalan (Simulasi Fault-Injection LKS 2026)

Selama Fase 3, evaluator memasukkan **5 kesalahan lintas lapisan secara bersamaan** (tidak diketahui oleh kandidat), seperti:
1. **L3/Firewall**: Pengurutan aturan `nftables` yang halus atau status `conntrack` yang hilang menyebabkan lalu lintas balik dari `VLAN 40` ke `VLAN 30`.
2. **DNS**: Kunci TSIG rusak atau tampilan salah urutan `match-clients` menyebabkan host internal mengenai tampilan eksternal.
3. **PKI/LDAP**: CA Menengah yang kedaluwarsa atau hilang di `olcTLSCACertificateFile` melanggar verifikasi `sssd` `demand`.
4. **Mail/Web**: soket chroot Postfix tidak cocok (`private/auth`) atau izin soket `php-fpm` `502`.
5. **HA/Otomasi**: Protokol VRRP `112` diblokir menyebabkan otak VIP terbelah, atau unit `systemctl` rusak setelah memuat ulang konfigurasi yang buruk.

Kandidat harus menerapkan **metode diagnostik terstruktur 10 langkah** (gejala $\rightarrow$ isolasi lapisan $\rightarrow$ logs/sockets/packets $\rightarrow$ akar penyebab $\rightarrow$ perbaikan minimal $\rightarrow$ verifikasi penuh).

---

## 9. Persyaratan Dokumentasi

1. **Catatan Keputusan Arsitektur (`docs/adr/*.md`)**: Minimum 3 ADR dengan trade-off eksplisit.
2. **Matriks Kebijakan IPAM, DNS, & Firewall**: Tabel referensi lengkap untuk `172.16.10.0/23`.
3. **Laporan Akar Penyebab Pasca-Insiden (RCA)**: RCA tertulis untuk semua 5 kesalahan yang disuntikkan.
4. **Slide/Singkat Pertahanan Lisan**: panduan 10 menit menelusuri permintaan pengguna dari `WAN` $\rightarrow$ `GW` $\rightarrow$ `VIP/HAProxy` $\rightarrow$ `Nginx/PHP` $\rightarrow$ `PostgreSQL` dan menjelaskan domain kegagalan.

---

## 10. Kriteria Evaluasi (Rubrik Modul A LKS 2026)

| Kategori | Berat | Tingkat | Lulus Standar |
| :--- | :--- | :--- | :--- |
| **1. Persyaratan, ADR, & Desain IPAM** | 15% | Tingkat 5 | Tidak ada subnet yang tumpang tindih; pertukaran arsitektur yang jelas dan dapat dipertahankan |
| **2. Jaringan Inti, DNS, PKI, & Identitas** | 25% | Tingkat 4–5 | `nftables` tersegmentasi, DNS cakrawala terpisah, PKI 2 tingkat, LDAPS+SSSD |
| **3. Replikasi Mail, HA Web, & Basis Data** | 25% | Tingkat 4–5 | Email aman (DKIM/SPF/DMARC), VRRP VIP, replikasi streaming PG |
| **4. Otomatisasi, Keamanan, & Observabilitas** | 15% | Tingkat 4–5 | Idempotent Ansible (`changed=0`), `auditd`, syslog mTLS, pemulihan terverifikasi |
| **5. Pemulihan Injeksi Kesalahan & Pertahanan Mulut** | 20% | Tingkat 5 | Semua 5 kesalahan diselesaikan dalam jarak 90m; pertahanan paket/mekanisme yang akurat |
| **Peraturan Diskualifikasi** | — | — | Menonaktifkan firewall/SELinux/AppArmor, `chmod 777`, atau bypass TLS `-k` = **0%** |
