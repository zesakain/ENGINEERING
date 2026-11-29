---
i18n:
  source: README.md
  source_hash: 45ed102bebca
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

## Status Proyek

Status mencerminkan apa yang telah diverifikasi di repository ini. Dokumentasi yang sudah ditulis dan build situs yang lolos **bukan** bukti bahwa lab, proyek, atau pedagogi telah divalidasi.

<span class="sea-status sea-status--done">Completed</span> <span class="sea-status sea-status--val">Implemented, validation pending</span> <span class="sea-status sea-status--prog">In progress</span> <span class="sea-status sea-status--plan">Planned</span>

| Phase | Status | Scope |
| :--- | :--- | :--- |
| **1. Curriculum Architecture** | <span class="sea-status sea-status--done">Completed</span> | Vision, metodologi, dependency graph, roadmap, competency matrix, dan assessment framework. |
| **2. Research & Curriculum Mapping** | <span class="sea-status sea-status--done">Completed</span> | Taksonomi domain dan pemetaan subject. Technical review terus berlangsung. |
| **3. Foundation & Specialized Curriculum** | <span class="sea-status sea-status--val">Implemented, validation pending</span> | Domain A–M: 39 modul subject sudah ditulis. Isinya diperiksa terhadap dokumentasi, belum dieksekusi end to end. |
| **4. Laboratory & Failure-Injection Development** | <span class="sea-status sea-status--val">Implemented, validation pending</span> | 11 eksperimen, setup lingkungan, dan katalog fault-injection. Belum ada lab yang divalidasi pada hardware multi-VM nyata. |
| **5. Integrated Engineering Projects** | <span class="sea-status sea-status--val">Implemented, validation pending</span> | 8 proyek ditambah capstone independent-engineering. Sudah ditulis, belum diuji saat dibangun. |
| **6. Competency Assessments** | <span class="sea-status sea-status--val">Implemented, validation pending</span> | Level 1–5 dan asesmen final LKS. Memerlukan peninjauan kualitas berkelanjutan. |
| **7. Publication & Deployment** | <span class="sea-status sea-status--done">Completed</span> | MkDocs Material, strict build, GitHub Actions, dan GitHub Pages. Ini membuktikan situs berhasil dibangun, bukan bahwa lab berfungsi. |
| **8. Pedagogical & Curriculum Transformation** | <span class="sea-status sea-status--prog">In progress</span> | Jalur pemula (Stage 0–9) dan penulisan ulang instruksional sudah ada. Pengiriman dwibahasa Indonesia–Inggris sedang berjalan: platform dan audit sudah tersedia, tetapi baru sedikit pelajaran yang diterjemahkan (lihat [Translation Audit](curriculum/translation-audit.md)). |
| **9. Practical Validation & LKS 2026 Pathway** | <span class="sea-status sea-status--prog">In progress</span> | Jalur linear LKS 2026 (M00–M17) sudah ditulis. Yang masih harus dikerjakan: memvalidasi lab di lingkungan nyata, memverifikasi networking multi-VM dan integrasi service, menjalankan uji topologi end-to-end, serta mencatat hasil failure injection dan recovery. |

Pantau progres per modul di [Subject Status & QA Tracker](curriculum/subject-status.md).
