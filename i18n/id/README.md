---
i18n:
  source: README.md
  source_hash: cdd18324d5d0
  status: translated
---

# Systems Engineering Academy (SEA)

Kurikulum teknis dan sistem pengetahuan yang komprehensif dan berbasis prinsip untuk membentuk **Systems Engineer** yang mandiri—dari **pemula mutlak** (belum pernah membuka terminal) hingga arsitektur komputer, internals kernel Linux, networking, packet processing, layanan infrastruktur inti, otomasi, keamanan, observability, distributed systems, dan capstone terintegrasi **LKS 2026**.

**Languages / Bahasa:** [English](https://zesakain.github.io/ENGINEERING/) · [Bahasa Indonesia](https://zesakain.github.io/ENGINEERING/id/) — lihat [Translation Workflow](curriculum/translation-workflow.md) dan [Translation Audit](curriculum/translation-audit.md).

---

## Baru Mulai? Mulai dari Jalur Pemula

Jika Anda belum pernah memakai Linux, belum pernah membuka terminal, atau ingin memastikan fondasi Anda lebih dulu:

- [**Start Here: Zero to Independent Systems Engineer**](foundation/index.md) — Peta progresi lengkap Stage 0–9
- [**Diagnostic Entry Assessment**](foundation/diagnostic-entry-assessment.md) — Cari tahu dari stage mana Anda sebaiknya mulai
- [**Progressive Technical Glossary**](foundation/progressive-glossary.md) — Definisi bahasa sederhana + definisi teknis yang presisi
- [**Progressive Labs (Levels 1–10)**](foundation/progressive-labs-levels-1-to-10.md) — Dari mengamati komputer Anda saat ini hingga infrastruktur multi-VM
- [**LKS 2026: Linear Engineering Learning Path**](lks-2026/index.md) — Capstone jaringan enterprise Proxmox VE terintegrasi (Milestone M00–M17)

---

## Prinsip Inti

1. **Principles Before Procedures**: Setiap teknologi dimulai dari masalah yang diselesaikannya dan mekanisme internalnya sebelum package atau CLI tool apa pun diperkenalkan.
2. **Command Discovery Over Memorization**: Perintah diajarkan sebagai antarmuka ke binary (`--help`, `man`, `info`, `apropos`, `/usr/share/doc/`), bukan mantra ajaib.
3. **Configuration as a Language**: Format konfigurasi (`nftables`, `named.conf`, LDIF, `nginx.conf`, Postfix `main.cf`, Ansible YAML) dianalisis berdasarkan grammar, scope, precedence, dan validasi.
4. **Distribution & Version Transparency**: Membedakan secara eksplisit standar universal (RFC/POSIX) dari perilaku kernel Linux dan konvensi distribusi (Debian/Ubuntu vs. keluarga RHEL).
5. **Failure-Driven Mastery**: Setiap domain memasangkan laboratorium virtual yang dapat direproduksi dengan fault injection yang disengaja dan root-cause analysis yang sistematis.

---

## Arsitektur Kurikulum

- [Vision, Scope & Domain Taxonomy](curriculum/vision.md)
- [Learning Methodology & Subject Standard](curriculum/learning-methodology.md)
- [Knowledge Dependency Graph & Subdomain Hierarchy](curriculum/dependency-graph.md)
- [Curriculum Learning Roadmap](curriculum/roadmap.md)
- [Competency Matrix (Levels 1–5)](curriculum/competency-matrix.md)
- [Assessment Framework](curriculum/assessment-framework.md)

---

## AI & HUMAN CONTRIBUTIONS

## Human Direction

**Director, Curriculum Vision & Engineering Decisions**

Me.

Bertanggung jawab atas:

- Visi kurikulum dan filosofi edukasi.
- Arah rekayasa (*engineering direction*) dan persyaratan teknis.
- Standar pedagogis.
- Keputusan arsitektur dan proyek.
- Peninjauan, kritik, dan penerimaan akhir (*final acceptance*).

## AI Planning & Orchestration

**GPT-6 (OpenAI)**
Perencanaan, arsitektur kurikulum, desain pedagogis, penalaran teknis, dekomposisi tugas, dan orkestrasi agen.

## AI Engineering Agents

**Anthropic**

- Claude Sonnet 5.5
- Claude Opus 5.5

**Google**

- Gemini 4 Hydrogen
- Gemini 3.8 Flash

Tanggung jawab dapat mencakup:

- Pengembangan kurikulum.
- Riset teknis dan peninjauan.
- Penulisan dokumentasi.
- Penerjemahan dan kesetaraan dwibahasa (*bilingual parity*).
- Peninjauan kode dan konfigurasi.
- Jaminan kualitas (*quality assurance*).
- Bantuan build dan deployment.


## Status Proyek & Roadmap Workstream

Roadmap ini membedakan secara tegas antara **infrastruktur platform yang telah diimplementasikan** dengan **konten edukasi yang telah selesai**, serta antara **dokumentasi tertulis** dengan **sistem yang divalidasi secara praktikal**. Keberhasilan build MkDocs atau repository yang terpublikasi bukanlah bukti bahwa lab telah dieksekusi secara fisik atau bahwa terjemahan kurikulum telah tuntas.

<span class="sea-status sea-status--done">Implemented</span> <span class="sea-status sea-status--val">Implemented, validation pending</span> <span class="sea-status sea-status--prog">Overhaul / Translation in progress</span> <span class="sea-status sea-status--plan">Planned</span>

| Workstream | Status | Scope & Status Terverifikasi Saat Ini |
| :--- | :--- | :--- |
| **1. Curriculum Architecture** | <span class="sea-status sea-status--done">Implemented</span> | Visi, metodologi pembelajaran, grafik dependensi (DAG), roadmap progresi, matriks kompetensi (Level 1–5), dan framework asesmen telah ditetapkan. |
| **2. English Curriculum Development** | <span class="sea-status sea-status--prog">Overhaul in progress</span> | Kurikulum yang ada telah diimplementasikan pada Domain A–M (39 modul subject). Perombakan pedagogikal menyeluruh diperlukan: memperluas ringkasan referensi teknis yang padat menjadi panduan pembelajaran prinsip dasar, menganalisis sintaks/token perintah, menjelaskan mekanisme daemon internal, trade-off, dan troubleshooting. |
| **3. Absolute Beginner Learning Pathway** | <span class="sea-status sea-status--prog">Overhaul in progress</span> | Arsitektur Pra-Fondasi telah dibuat (`foundation/` Stage 0–9, Diagnostic Assessment, Progressive Glossary, Progressive Labs Level 1–10). Tidak mengasumsikan pengetahuan teknis awal apa pun. Pengembangan konten mendalam dan integrasi dengan Domain A–M masih terus berjalan. |
| **4. Indonesian Curriculum** | <span class="sea-status sea-status--done">Implemented</span> | **Terjemahan kurikulum lengkap telah diimplementasikan.**<br>• **Status Terverifikasi:** Seluruh 114 halaman telah diterjemahkan dan diaudit dengan paritas teknis 100% (111 diterjemahkan, 3 bersama, 0 belum diterjemahkan).<br>• **Kesetaraan Instruksional:** Jalur Pemula Mutlak, Domain A–M, Laboratorium, Proyek, Asesmen, dan Milestone LKS 2026 M00–M17 diterjemahkan penuh dengan fidelitas kode, konfigurasi, token, dan diagram diverifikasi via `tools/i18n.py audit --check`. |
| **5. Bilingual Platform & Tooling** | <span class="sea-status sea-status--done">Implemented</span> | Pipeline build ganda independen (`tools/build.sh`), pengalih bahasa (`docs/javascripts/lang-switch.js`), indeks pencarian terpisah per bahasa, audit paritas otomatis (`tools/i18n.py`), dan glosarium dwibahasa terpadu (`foundation/bilingual-glossary.md`). Validasi visual browser sedang berlangsung. |
| **6. Laboratory Engineering** | <span class="sea-status sea-status--val">Implemented, validation pending</span> | 11 panduan eksperimen, dokumentasi setup lingkungan, dan katalog fault-injection telah ditulis. Eksekusi lab single-VM dan multi-VM, isolasi network namespace, serta injeksi gangguan terencana memerlukan validasi praktis pada perangkat keras fisik/virtual langsung. |
| **7. Integrated Engineering Projects** | <span class="sea-status sea-status--val">Implemented, validation pending</span> | 8 skenario rekayasa infrastruktur multi-layanan dan proyek capstone rekayasa mandiri telah dispesifikasikan. Deployment multi-tier end-to-end dan verifikasi memerlukan pengujian fisik di lab. |
| **8. Competency Assessments** | <span class="sea-status sea-status--val">Implemented, validation pending</span> | Asesmen diagnostik berjenjang (Level 1–5) dan rubrik asesmen akhir LKS telah ditulis. Validasi kualitas dan peninjauan konsistensi evaluasi masih berlangsung. |
| **9. LKS 2026 Complete Learning Pathway** | <span class="sea-status sea-status--prog">Overhaul in progress</span> | Jalur praktis linear (Milestone M00–M17) telah didokumentasikan untuk topologi Proxmox VE (`vmbr0`–`vmbr4`). Penjelasan token langkah demi langkah, integrasi layanan multi-VM lengkap (DNS, LDAP, PKI, Mail, Nginx, HAProxy, nftables, OpenVPN), dan pemulihan fault-injection memerlukan pengujian fisik tuntas. |
| **10. Publication & Continuous QA** | <span class="sea-status sea-status--done">Implemented</span> | Publikasi MkDocs Material dengan tema Dark Obsidian, build ketat (`--strict`), otomasi GitHub Actions, dan hosting langsung GitHub Pages. Pemeriksaan regresi teknis, pedagogis, dan terjemahan berkelanjutan diperlukan. |

Pantau progres per modul di [Subject Status & QA Tracker](curriculum/subject-status.md) dan status terjemahan di [Translation Audit](curriculum/translation-audit.md).
