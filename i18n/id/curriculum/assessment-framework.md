---
i18n:
  source: curriculum/assessment-framework.md
  source_hash: 195e82a2227e
  status: translated
---

# Kerangka Penilaian

Penilaian di **Systems Engineering Academy (SEA)** mengukur **pemahaman mekanistik, ketelitian diagnostik, dan penalaran arsitektur**—tidak pernah mengingat kembali perintah.

---

## 1. Modalitas Penilaian

| Modalitas | Tujuan | Tingkat Sasaran | Contoh |
| :--- | :--- | :--- | :--- |
| **1. Pertahanan Lisan / Konseptual** | Verifikasi model mental tanpa kruk sintaksis | Tingkat 1, 4, 5 | *"Melacak paket TCP SYN dari klien di VLAN 10 melalui router Linux melakukan DNAT ke server backend Nginx."* |
| **2. Analisis Teknis Tertulis** | Protokol pengujian, matematika, dan penalaran trade-off | Tingkat 1–5 | Desain subnet/VLSM; Memo trade-off CAP/konsistensi; pertahanan ADR. |
| **3. CLI & Penemuan Halaman Manusia** | Buktikan Kemerdekaan Tanpa Hafal Bendera | Tingkat 2–3 | Mengingat persyaratan tanda yang tidak dikenal di `ip`, `nft`, atau `openssl`, cari dan terapkan hanya menggunakan `man`/`--help`. |
| **4. Audit Bahasa Konfigurasi** | Evaluasi kemampuan membaca & men-debug konfigurasi | Tingkat 2–4 | Identifikasi bug prioritas, kesalahan sintaksis, atau kelemahan keamanan di `named.conf`, `nftables.conf`, atau `nginx.conf` yang rusak. |
| **5. Pemecahan Masalah Injeksi Kesalahan** | Ukur analisis akar penyebab yang sistematis | Tingkat 3–5 | Diagnosis tumpukan multi-layanan yang rusak dengan 3–5 kesalahan yang terjadi di L2/L3, firewall, DNS, TLS, dan LDAP dalam anggaran waktu. |
| **6. Tantangan Dokumentasi yang Tidak Dikenal** | Uji kemampuan beradaptasi terhadap teknologi baru | Tingkat 4–5 | Terapkan dan verifikasi daemon yang tidak dikenal (mis., `kea-dhcp4`, `step-ca`, `rspamd`) hanya dengan menggunakan dokumentasi upstream. |
| **7. Proyek Infrastruktur Terintegrasi** | Validasi rekayasa sistem ujung ke ujung | Tingkat 3–5 | Bangun infrastruktur multi-node yang tersegmentasi, diamankan TLS, terpantau, dan otomatis dari persyaratan yang tidak lengkap. |

---

## 2. Kriteria Penilaian & Lulus

- **Tidak Ada Kredit Parsial untuk Peretasan Rapuh**: Menonaktifkan firewall (`systemctl stop nftables`), menyetel `chmod 777`, atau melewati verifikasi TLS (`-k` / `InsecureSkipVerify`) mengakibatkan kegagalan otomatis pada kriteria keamanan/keandalan.
- **Verifikasi Berbasis Bukti Diperlukan**: Setiap tugas praktik harus menyertakan bukti operasi (pengambilan paket, respons protokol, entri log, output `ss`/`ip`/`dig`/`openssl s_client`).
- **Reprodusibilitas**: Penilaian otomatisasi memerlukan idempotensi—pengoperasian kedua harus menghasilkan nol perubahan yang tidak diinginkan (`changed=0` dalam Ansible).
