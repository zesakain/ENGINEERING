---
i18n:
  source: references/standards-index.md
  source_hash: bcabf11bd7d5
  status: translated
---

# Indeks Standar Teknis

Indeks ini mengkatalogkan **standar industri non-IETF, IEEE, POSIX, Linux Foundation, OCI, NIST, CIS, dan W3C** yang direferensikan di Domain A–M Systems Engineering Academy (SEA).

---

## 1. Standar Jaringan & Lapisan-2 (Domain D)

| Standar | Badan Penerbit | Ruang Lingkup & Relevansi Teknik | Referensi Resmi |
| :--- | :--- | :--- | :--- |
| **IEEE 802.3** | IEEE | Sublapisan fisik Ethernet dan MAC (format bingkai, MTU standar 1500-byte, CRC-32 FCS, riwayat CSMA/CD, PHY multi-gigabit). | [Kelompok Kerja IEEE 802.3](https://www.ieee802.org/3/) |
| **IEEE 802.1Q** | IEEE | Jembatan dan Jaringan yang Dijembatani: tag VLAN 4-byte (`TPID 0x8100`, VID 12-bit `1–4094`, bit PCP QoS), trunking, dan MSTP. | [IEEE 802.1Q](https://1.ieee802.org/tsn/802-1q/) |
| **IEEE 802.3ad / 802.1AX** | IEEE | Agregasi Tautan & LACP: menyatukan beberapa tautan fisik ke dalam satu antarmuka logis (`802.3ad` dipindahkan ke `802.1AX`). | [IEEE 802.1AX](https://1.ieee802.org/802-1ax/) |

---

## 2. Standar Sistem Operasi & Sistem File (Domain A, B, C)

| Standar | Badan Penerbit | Ruang Lingkup & Relevansi Teknik | Referensi Resmi |
| :--- | :--- | :--- | :--- |
| **POSIX.1-2017** (IEEE Std 1003.1-2017) | IEEE / Grup Terbuka | Menstandardisasi API C (`fork`, `exec`, `pthread`, soket), shell/utilitas (`sh`, `sed`, `awk`), dan semantik sinyal di seluruh OS mirip UNIX. | [Spesifikasi Basis Grup Terbuka Edisi 7](https://pubs.opengroup.org/onlinepubs/9699919799/) |
| **POSIX.1-2024** (IEEE Std 1003.1-2024) | IEEE / Grup Terbuka | Pembaruan edisi 8 menambahkan penyempurnaan `strlcpy`/`strlcat`, `getentropy`, `posix_spawn`, dan bendera utilitas yang diperbarui. | [Spesifikasi Basis Grup Terbuka Edisi 8](https://pubs.opengroup.org/onlinepubs/9799919799/) |
| **FHS 3.0** (Standar Hierarki Sistem File) | Yayasan Linux | Mendefinisikan tata letak direktori standar (`/bin`, `/etc`, `/var`, `/usr`, `/srv`, `/run`, `/opt`) dan pemisahan status khusus host vs. | [Spesifikasi FHS 3.0](https://refspecs.linuxfoundation.org/FHS_3.0/fhs/index.html) |

---

## 3. Spesifikasi Kontainer & Cloud-Native (Domain H)

| Standar | Badan Penerbit | Ruang Lingkup & Relevansi Teknik | Referensi Resmi |
| :--- | :--- | :--- | :--- |
| **Spesifikasi Waktu Proses OCI** | Inisiatif Kontainer Terbuka | Mendefinisikan `config.json`, siklus hidup kontainer (`create`, `start`, `kill`, `delete`), namespace Linux, cgroup, dan integrasi seccomp (`runc`, `crun`). | [opencontainers/runtime-spec](https://github.com/opencontainers/runtime-spec) |
| **Spesifikasi Gambar OCI** | Inisiatif Kontainer Terbuka | Mendefinisikan manifes gambar yang dapat dialamatkan konten, indeks gambar (multi-lengkungan), lapisan sistem file, dan konfigurasi JSON. | [opencontainers/image-spec](https://github.com/opencontainers/image-spec) |

---

## 4. Tata Kelola Keamanan, Arsitektur & Garis Dasar (Domain J)

| Standar | Badan Penerbit | Ruang Lingkup & Relevansi Teknik | Referensi Resmi |
| :--- | :--- | :--- | :--- |
| **NIST SP 800-53 (Rev.5)** | NIST | Katalog komprehensif kontrol keamanan dan privasi (Kontrol Akses `AC`, Audit `AU`, Manajemen Konfigurasi `CM`, Perlindungan Sistem & Komunikasi `SC`). | [NIST SP 800-53 Rev.5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) |
| **NIST SP 800-207** | NIST | Zero Trust Architecture (ZTA): mesin kebijakan/administrator/titik penegakan, segmentasi mikro berbasis identitas, menghilangkan kepercayaan jaringan implisit. | [NIST SP 800-207](https://csrc.nist.gov/pubs/sp/800/207/final) |
| **NIST SP 800-61 (Rev. 2)** | NIST | Panduan Penanganan Insiden Keamanan Komputer: Persiapan, Deteksi & Analisis, Penahanan/Pemberantasan/Pemulihan, Aktivitas Pasca Insiden. | [NIST SP 800-61 Rev.2](https://csrc.nist.gov/pubs/sp/800/61/r2/final) |
| **Tolok Ukur CIS** | Pusat Keamanan Internet | Garis dasar penguatan konfigurasi konsensus (Server Level 1, Keamanan Tinggi Level 2) untuk Debian, RHEL, PostgreSQL, Nginx, Docker, dan Kubernetes. | [Tolok Ukur CIS](https://www.cisecurity.org/cis-benchmarks) |

---

## 5. Standar Observabilitas & Penelusuran Terdistribusi (Domain K, L)

| Standar | Badan Penerbit | Ruang Lingkup & Relevansi Teknik | Referensi Resmi |
| :--- | :--- | :--- | :--- |
| **Konteks Jejak W3C** | W3C | Menstandarkan header propagasi HTTP (`traceparent` dan `tracestate`) untuk penelusuran terdistribusi netral vendor di seluruh proxy dan layanan mikro. | [Konteks Pelacakan W3C](https://www.w3.org/TR/trace-context/) |
