---
i18n:
  source: curriculum/learning-methodology.md
  source_hash: bd77ba0118a1
  status: translated
---

# Metodologi Pembelajaran & Standar Mata Pelajaran

Dokumen ini menjelaskan bagaimana setiap mata pelajaran, perintah, format konfigurasi, dan laboratorium di **Akademi Teknik Sistem (SEA)** disusun dan diajarkan.

---

## 1. Standar Mata Pelajaran 16 Bagian

Setiap modul mata pelajaran di bawah `subjects/` mengikuti struktur 16 bagian kanonik (hanya diadaptasi jika sifat topik teori dasar memerlukan penggabungan bagian implementasi):

1. **Pengantar dan Definisi Masalah**: Apa itu teknologi, masalah apa yang dipecahkannya, mengapa masalah itu ada, alternatif, dan motivasi historis.
2. **Sejarah dan Terminologi**: Evolusi, keputusan desain utama, etimologi, perluasan singkatan, dan kosakata kanonik.
3. **Dasar**: Konsep inti, landasan matematika/logis, model protokol, dan abstraksi.
4. **Arsitektur**: Komponen, tanggung jawab, aliran data, aliran kontrol, IPC/batas jaringan.
5. **Mekanisme Internal**: Interaksi kernel, panggilan sistem, model proses/memori, pertukaran paket/protokol, pemuatan konfigurasi, siklus hidup eksekusi.
6. **Ketergantungan**: Fasilitas OS, paket, layanan, jangkauan jaringan, izin, dan sistem eksternal yang diperlukan—dan *mengapa* masing-masing diperlukan.
7. **Antarmuka Baris Perintah**: Analisis mendalam terhadap executable yang relevan (lihat Bagian 2 di bawah).
8. **Bahasa Konfigurasi**: Tata bahasa, arahan, tipe data, cakupan, prioritas, alat validasi, dan interpretasi waktu proses (lihat Bagian 3 di bawah).
9. **Instalasi dan Implementasi**: Penerapan manual dan transparan terlebih dahulu (menjelaskan resolusi paket, pembuatan unit, jalur, dan izin) sebelum otomatisasi apa pun.
10. **Verifikasi**: Membuktikan kebenaran melalui status layanan, pemeriksaan sintaks konfigurasi, pemeriksaan tingkat protokol, log, dan indikator yang diharapkan vs. kegagalan.
11. **Pemecahan masalah**: Mode kegagalan, alur kerja diagnostik sistematis, interpretasi log/kesalahan, dan isolasi akar penyebab.
12. **Keamanan**: Permukaan serangan, hak istimewa paling rendah, pengerasan, penanganan rahasia, dan default aman.
13. **Rekayasa Tingkat Lanjut**: Penyesuaian performa, ketersediaan tinggi, batas penskalaan, dan trade-off arsitektural.
14. **Laboratorium**: Eksperimen langsung yang dapat direproduksi dan latihan injeksi kegagalan yang disengaja.
15. **Penilaian**: Evaluasi konseptual, praktis, dan pemecahan masalah terkait dengan Tingkat Kompetensi 1–5.
16. **Referensi**: Sumber utama—dokumentasi resmi, RFC, halaman manual Linux, dokumen kernel, dan standar.

---

## 2. Standar Pembelajaran Baris Perintah

Perintah **tidak pernah** disajikan sebagai mantra ajaib untuk dihafal. Setiap alat CLI utama (misalnya, `ip`, `ss`, `systemctl`, `journalctl`, `nft`, `iptables`, `dig`, `tcpdump`, `ldapsearch`, `openssl`, `postfix`, `doveadm`, `nginx`, `haproxy`, `ansible`) dianalisis dalam 13 dimensi:

1. **Identitas biner**: Jalur yang dapat dieksekusi, kepemilikan paket, dan suite (misalnya, `ip` dari `iproute2`).
2. **Tujuan & masalah terpecahkan**: Mengapa alat ini ada.
3. **Tata bahasa sintaksis**: Perintah, subperintah, objek, argumen posisi, tanda pendek/panjang.
4. **Opsi & pengubah**: Tanda kunci dan cara tanda tersebut mengubah perilaku.
5. **Input**: Argumen, `stdin`, variabel lingkungan, atau file konfigurasi yang digunakan.
6. **Output**: Format `stdout`, mode yang dapat dibaca mesin (misalnya `-j` JSON), dan diagnostik `stderr`.
7. **Efek samping**: Status kernel, perubahan sistem file, atau runtime vs. mutasi persisten.
8. **Izin**: UID/GID yang diperlukan, kemampuan (misalnya `CAP_NET_ADMIN`), atau cakupan `sudo`.
9. **Status keluar**: Arti `0` dan kode pengembalian bukan nol.
10. **Verifikasi**: Cara memeriksa status yang dihasilkan secara mandiri.
11. **Diagnosis kesalahan**: Menafsirkan pesan kegagalan umum.
12. **Penemuan**: Cara mencari bantuan secara lokal (`--help`, `man`, `info`, `apropos`, `whatis`, `type`, `command -v`, `/usr/share/doc/`).
13. **Catatan Distribusi/versi**: Perbedaan antara Debian/Ubuntu, keluarga RHEL, dan versi upstream.

---

## 3. Standar Konfigurasi sebagai Bahasa

Setiap format konfigurasi diajarkan sebagai bahasa formal:
- **Tujuan & parser**: Daemon/pustaka mana yang membacanya dan kapan (startup, reload, dinamis).
- **Struktur leksikal & sintaksis**: Blok, pernyataan, pasangan nilai kunci, sensitivitas indentasi, kutipan, komentar.
- **Tipe & primitif data**: String, bilangan bulat, blok CIDR, durasi, boolean, regex, DN.
- **Cakupan & warisan**: Prioritas dan penggantian aturan global vs. blok vs. per host/per lokasi.
- **Validasi**: Pemeriksa sintaksis/semantik bawaan (misalnya, `named-checkconf`, `sshd -t`, `nginx -t`, `nft -c -f`, `visudo -c`, `postconf`).
- **Perilaku error**: Gagal-tertutup vs. gagal-terbuka, memuat ulang sebagian, dan mencatat tujuan.

---

## 4. Laboratorium & Strategi Injeksi Kegagalan

### 4.1 Lingkungan yang Dapat Direproduksi
Laboratorium dirancang untuk **KVM/QEMU + libvirt** (utama), **namespace jaringan Linux** (laboratorium kernel/jaringan ringan), dan **kontainer OCI** (lab isolasi layanan), dengan catatan VirtualBox/Vagrant jika berguna.

### 4.2 Templat Lab 13 Titik Standar
Setiap laboratorium menetapkan:
1. Tujuan pembelajaran
2. Pengetahuan yang dibutuhkan (mata pelajaran prasyarat)
3. Lingkungan yang dibutuhkan
4. Topologi jaringan/sistem (Mermaid + ASCII)
5. Rencana pengalamatan & penamaan
6. Kondisi awal
7. Tugas (langkah demi langkah untuk laboratorium terpandu; persyaratan hanya untuk tantangan)
8. Perilaku yang diharapkan
9. Perintah verifikasi & keluaran yang diharapkan
10. Skenario kegagalan (injeksi kesalahan yang disengaja)
11. Panduan pemecahan masalah yang sistematis
12. Pembersihan dan pemulihan
13. Eksperimen lebih lanjut

### 4.3 Filosofi Injeksi yang Gagal
Pelajar harus menemukan dan mendiagnosis kegagalan yang realistis—subnet mask yang salah, rute yang hilang, NAT asimetris, aturan firewall yang salah urutan, delegasi DNS yang rusak, SAN X.509 yang kedaluwarsa/tidak cocok, kesalahan LDAP ACL/skema, kegagalan autentikasi SMTP, buku pedoman yang tidak idempoten—menggunakan metode diagnostik OSI & jalur kernel yang terstruktur dari atas ke bawah/bawah ke atas, bukan pengeditan coba-coba.

---

## 5. Referensi Teknis & Strategi Penjaminan Mutu

### 5.1 Hirarki Sumber
1. Dokumentasi proyek resmi & standar RFC / IEEE / IETF / ISO
2. Linux `man-pages` dan dokumentasi kernel Linux (`Documentation/`)
3. Panduan distribusi resmi (Buku Panduan Administrator Debian, Dokumentasi Red Hat)
4. Teks teknik dan makalah akademis yang bereputasi

### 5.2 Siklus Hidup Subjek & Gerbang Kualitas
Setiap subjek melacak status eksplisit dalam metadatanya dan pelacak utama:
`Planned` → `Researching` → `Drafting` → `Under Technical Review` → `Under Practical Validation` → `Complete` (atau `Needs Revision`).

Tidak ada subjek yang ditandai `Complete` sampai 16 bagian diverifikasi berdasarkan dokumentasi utama, perbedaan distribusi dicatat secara eksplisit, dan laboratorium/penilaian terkait lolos validasi.
