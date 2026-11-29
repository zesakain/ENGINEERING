---
i18n:
  source: assessments/level-5-independent-engineering.md
  source_hash: b4c6d800981d
  status: translated
---

# Baterai Penilaian: Level 5 (Rekayasa Sistem Independen)

**Target Kompetensi:** Level 5 di Domain A–M (lihat [Matriks Kompetensi](../curriculum/competency-matrix.md))  
**Modalitas yang Dicakup:**
- Modalitas 1: Pertahanan Lisan / Konseptual (Panel Arsitektur Adversarial)
- Modalitas 2: Analisis Teknis Tertulis (ADR & Memo Trade-Off)
- Modalitas 6: Tantangan Dokumentasi yang Tidak Dikenal
- Modalitas 7: Proyek Infrastruktur Terintegrasi (Desain Persyaratan Tidak Lengkap & Validasi DR)

---

## Kebijakan Penilaian & Kriteria Kegagalan Otomatis

Sesuai dengan [Kerangka Penilaian](../curriculum/assessment-framework.md):
- **Ambang Lulus:** $\ge 85\%$ secara keseluruhan, dengan **tidak ada satu pun bagian di bawah 80%** dan **tidak ada pelanggaran kegagalan otomatis**.
- **Pelanggaran Gagal Otomatis:**
  - Merancang titik kegagalan tunggal (SPOF) tanpa mengakui atau memitigasinya dalam analisis domain kegagalan.
  - Mengusulkan pintasan keamanan yang belum diverifikasi (rahasia statis bersama, verifikasi TLS yang dinonaktifkan, `chmod 777`, atau paparan manajemen `0.0.0.0/0`).
  - Menggunakan konfigurasi salin-tempel blog pihak ketiga di Modalitas 6 tanpa memahami semantik konfigurasi upstream, atau gagal menghasilkan verifikasi tingkat protokol.
  - Merekomendasikan replikasi sinkron di seluruh tautan WAN berlatensi tinggi tanpa menganalisis dampak latensi tulis dan pagar otak terpisah.

---

## Bagian 1: Tantangan Dokumentasi Teknologi yang Tidak Dikenal (Modalitas 6 — 35 Poin)

**Batas Waktu:** 120 menit  
**Peraturan:** Kandidat diberikan **satu** daemon asing di bawah. Hanya **dokumentasi upstream resmi** dan halaman `man` lokal yang diizinkan (tidak ada tutorial, tidak ada asisten AI).

### Opsi Jalur (1 Ditugaskan per Kandidat)

| Lacak | Teknologi | Persyaratan Penerapan & Integrasi | Bukti Verifikasi yang Diperlukan |
| :--- | :--- | :--- | :--- |
| **SEBUAH** | **ISC Kea DHCPv4 (`kea-dhcp4` + `kea-ctrl-agent`)** | Konfigurasikan subnet `10.50.0.0/24` berbasis JSON, kumpulan dinamis, reservasi statis berbasis MAC, Opsi 15/6/119, dan `kea-ctrl-agent` di `127.0.0.1:8000` dengan API `lease4-get` diaktifkan. | `kea-dhcp4 -t /etc/kea/kea-dhcp4.conf`, `tcpdump` menangkap DORA penuh (`Discover/Offer/Request/Ack`), dan output `curl` JSON-RPC `lease4-get`. |
| **B** | **Langkah Kecil `step-ca` (ACME Internal + SSH CA)** | Inisialisasi `step-ca` dengan Root CA offline dan Intermediate CA aktif, aktifkan penyedia ACME, terbitkan sertifikat TLS jangka pendek (24 jam) melalui `certbot` atau `step` ke Nginx, dan konfigurasikan pembaruan otomatis melalui timer `systemd`. | `step ca health`, `openssl s_client` memverifikasi validitas 24 jam + rantai penuh, dan `systemctl list-timers` menunjukkan perpanjangan aktif. |
| **C** | **Rspamd + Integrasi Milter Postfix** | Terapkan `rspamd` yang didukung oleh `redis`, integrasikan dengan Postfix melalui `smtpd_milters = inet:127.0.0.1:11332`, aktifkan penandatanganan DKIM untuk `lab.internal` dan validasi SPF/DMARC, dan verifikasi injeksi header `X-Spamd-Result`. | `rspamadm configtest`, klasifikasi pengujian `rspamc` pada sampel spam/ham, dan header email mentah yang diterima menunjukkan `DKIM-Signature` + `X-Spamd-Result`. |

### Sintesis Hulu Tertulis (10 Poin Bagian 1)
Kirimkan ringkasan teknis 1 halaman yang menjelaskan:
1. Arsitektur proses & model hak istimewa (misalnya, pengguna daemon, soket, penyimpanan negara).
2. Tata bahasa konfigurasi, muat ulang semantik (`SIGHUP` vs. muat ulang API vs. mulai ulang), dan mode kegagalan.
3. Batasan keamanan dan metrik pemantauan/titik akhir kesehatan.

### Rubrik Tujuan (Bagian 1 — 35 Poin)
- Konfigurasi daemon yang divalidasi dan diperkeras dari dokumen upstream: **12 poin**
- Integrasi dengan firewall host/TLS/layanan yang berdekatan: **8 poin**
- Bukti verifikasi tingkat protokol: **5 poin**
- Ringkasan sintesis upstream 1 halaman: **10 poin**

---

## Bagian 2: Desain Arsitektur dengan Persyaratan Tidak Lengkap (Modalitas 7 — 40 Poin)

**Format:** Desain dibawa pulang / 4 jam + sprint prototipe.

### Ringkasan Pemangku Kepentingan yang Ambigu
> *"Organisasi kami berkembang dari 1 kantor menjadi 2 situs kolokasi regional (`DC-East`, `DC-West`) ditambah 150 insinyur jarak jauh. Kami memerlukan akses internal zero-trust ke alat teknik, DNS yang sangat tersedia, identitas/PKI, dan PostgreSQL, ditambah pemulihan bencana otomatis dengan RPO $\le$ 5 menit dan RTO $\le$ 15 menit. Kami memiliki 6 host KVM bare-metal (3 per DC) dan 2 node cloud edge kecil. Rancang dan buat prototipe arsitektur inti."*

### Hasil Kerja yang Diperlukan
1. **Log Klarifikasi Persyaratan (8 Poin):**
   - Identifikasi setidaknya **8 ambiguitas kritis** dalam ringkasan (misalnya, WAN RTT/bandwidth, dampak RPO sinkron vs. asinkron, kepatuhan/residensi data, pemecah masalah kuorum otak terpisah, penyimpanan kunci PKI/HSM, konkurensi burst, retensi cadangan/kekekalan).
   - Nyatakan asumsi rekayasa eksplisit yang dibuat untuk masing-masing asumsi.
2. **Cetak Biru Arsitektur End-to-End (16 Poin):**
   - **Jaringan & Keamanan (Domain D, E, J):** Paket IPAM, segmentasi VLAN, interkoneksi yang dirutekan WireGuard/IPsec atau BGP, DNS edge vs. internal (split-horizon/DNSSEC), akses Zero-Trust (misalnya, OIDC + SSH CA atau WireGuard + proxy yang sadar identitas).
   - **Komputasi, Penyimpanan & Data HA (Domain H, I, L):** Tata letak host KVM, penempatan kuorum/tie-breaker menggunakan 2 node cloud atau saksi, replikasi streaming PostgreSQL + pengarsipan `pgBackRest`/WAL ke penyimpanan objek untuk PITR.
   - **Otomasi & Observabilitas (Domain G, K, M):** OpenTofu + Pipeline GitOps yang Mungkin, peringatan SLO Prometheus/Alertmanager (tingkat pembakaran anggaran kesalahan), log terpusat.
   - **Diagram & Matriks Domain Kegagalan:** Sertakan diagram arsitektur Mermaid dan tabel yang memetakan skenario kegagalan node tunggal, rak, dan DC penuh ke RPO/RTO yang diharapkan.

```mermaid
flowchart TB
    subgraph Edge["Cloud Edge / Witness"]
        E1["Edge-1 (WireGuard Hub + Witness)"]
        E2["Edge-2 (WireGuard Hub + DNS Anycast)"]
    end
    subgraph DCE["DC-East (3 KVM Hosts)"]
        E_GW["Router/FW + WireGuard"]
        E_DB["PostgreSQL Primary + WAL Archive"]
        E_SVC["IdP / Step-CA / BIND9 / Prometheus"]
    end
    subgraph DCW["DC-West (3 KVM Hosts)"]
        W_GW["Router/FW + WireGuard"]
        W_DB["PostgreSQL Standby (Streaming)"]
        W_SVC["IdP Replica / BIND9 / Prometheus"]
    end
    E1 <--> E_GW
    E1 <--> W_GW
    E2 <--> E_GW
    E2 <--> W_GW
    E_DB -->|"Streaming Replication + WAL"| W_DB
```


3. **Prototipe yang Dapat Dieksekusi & Bukti Latihan DR (16 Poin):**
   - Menyediakan lab virtual yang diperkecil (misalnya `libvirt`/KVM atau container) yang menunjukkan **setidaknya dua** jalur kritis:
     - Failover PostgreSQL otomatis atau pemulihan PITR diverifikasi berdasarkan tabel pengujian checksum dalam target RPO/RTO.
     - Penyediaan IaC otomatis (`OpenTofu`/`Ansible`) dengan eksekusi ulang idempoten (`changed=0`).

### Rubrik Tujuan (Bagian 2 — 40 Poin)
- Analisis ambiguitas & asumsi eksplisit: **8 poin**
- Kelengkapan arsitektur, batasan keamanan, dan ketelitian domain kegagalan: **16 poin**
- Prototipe kerja + bukti bor DR terukur: **16 poin**

---

## Bagian 3: Catatan Keputusan Arsitektur & Pertukaran Pertahanan Lisan (Modalitas 1, 2 — 25 Poin)

### ADR Tertulis (10 Poin)
Kirimkan **dua Catatan Keputusan Arsitektur formal** mengikuti struktur ADR standar (*Konteks, Keputusan, Pertimbangan Alternatif, Konsekuensi, Reversibilitas*):
1. **ADR-001 (Domain D, J, L):** *Konektivitas Antar-DC & Akses Jarak Jauh* — misalnya, WireGuard + FRR BGP vs. IPsec IKEv2 vs. overlay mesh.
2. **ADR-002 (Domain I, K, L):** *Ketersediaan & Konsistensi Basis Data Tinggi* — misalnya, Replikasi Streaming Asinkron PostgreSQL + Promosi Manual/Pagar vs. Replikasi Sinkron di seluruh WAN (analisis CAP/PACELC).

### Panel Lisan Adversarial (15 Poin — 45 Menit)
Panel ini akan menantang arsitektur dan ADR Bagian 2 Anda dengan kegagalan langsung dan pemeriksaan skala:
- **Probe 1 (Split-Brain):** *"Hubungan WAN antara DC-East dan DC-West menurun, namun kedua DC masih dapat mencapai Edge-1. Bagaimana Anda mencegah penulisan PostgreSQL dual-primer (split-brain)?"*
- **Probe 2 (Blast Radius):** *"Penyerang menyusupi laptop teknisi dan mencuri kunci SSH atau konfigurasi WireGuard mereka. Lacak penahanan Anda, latensi pencabutan, dan jejak audit."*
- **Probe 3 (Realitas Pemulihan):** *"Ember arsip WAL Anda masih utuh, tetapi database utama mengalami kerusakan logika diam-diam (`DROP TABLE`) 20 menit yang lalu. Ikuti langkah-langkah pemulihan PITR yang tepat dan mengapa replikasi sinkron TIDAK akan menyelamatkan Anda."*
- **Probe 4 (Observabilitas):** *"Apa 3 SLI teratas Anda untuk platform ini, dan bagaimana Anda membedakan microburst jaringan dari peristiwa saturasi IOPS disk menggunakan metrik kernel/Prometheus?"*

### Rubrik Tujuan (Bagian 3 — 25 Poin)
- ADR tertulis (pertukaran eksplisit, asumsi terukur, alternatif non-trivial): **10 poin**
- Pertahanan mulut: Akurasi mekanistik dalam probing musuh: **8 poin**
- Pertahanan mulut: Pengenalan secara eksplisit terhadap mode kegagalan, kerja keras operasional, dan reversibilitas: **7 poin**
