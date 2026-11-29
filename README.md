# Systems Engineering Academy (SEA)

A comprehensive, principle-driven technical curriculum and knowledge system for developing independent **Systems Engineers**—from **absolute beginner** (never opened a terminal) through computer architecture, Linux kernel internals, networking, packet processing, core infrastructure services, automation, security, observability, distributed systems, and the integrated **LKS 2026** capstone.

**Languages / Bahasa:** [English](https://zesakain.github.io/ENGINEERING/) · [Bahasa Indonesia](https://zesakain.github.io/ENGINEERING/id/) — see [Translation Workflow](curriculum/translation-workflow.md) and [Translation Audit](curriculum/translation-audit.md).

---

## New Here? Start With the Beginner Pathway

If you have never used Linux, never opened a terminal, or want to verify your fundamentals first:

- [**Start Here: Zero to Independent Systems Engineer**](foundation/index.md) — Complete Stage 0–9 progression map
- [**Diagnostic Entry Assessment**](foundation/diagnostic-entry-assessment.md) — Find out which stage to start from
- [**Progressive Technical Glossary**](foundation/progressive-glossary.md) — Plain-language + precise technical definitions
- [**Progressive Labs (Levels 1–10)**](foundation/progressive-labs-levels-1-to-10.md) — From observing your current computer to multi-VM infrastructure
- [**LKS 2026: Linear Engineering Learning Path**](lks-2026/index.md) — Integrated Proxmox VE enterprise network capstone (Milestones M00–M17)

---

## Core Principles

1. **Principles Before Procedures**: Every technology begins with the problem it solves and its internal mechanisms before any package or CLI tool is introduced.
2. **Command Discovery Over Memorization**: Commands are taught as interfaces to binaries (`--help`, `man`, `info`, `apropos`, `/usr/share/doc/`), never as magic incantations.
3. **Configuration as a Language**: Configuration formats (`nftables`, `named.conf`, LDIF, `nginx.conf`, Postfix `main.cf`, Ansible YAML) are analyzed by grammar, scope, precedence, and validation.
4. **Distribution & Version Transparency**: Explicitly distinguishes universal standards (RFCs/POSIX) from Linux kernel behavior and distribution conventions (Debian/Ubuntu vs. RHEL-family).
5. **Failure-Driven Mastery**: Every domain pairs reproducible virtual laboratories with deliberate fault injection and systematic root-cause analysis.

---

## Curriculum Architecture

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

Responsible for:

- Curriculum vision and educational philosophy.
- Engineering direction and technical requirements.
- Pedagogical standards.
- Architecture and project decisions.
- Review, criticism, and final acceptance.

## AI Planning & Orchestration

**GPT-6 (OpenAI)**
Planning, curriculum architecture, pedagogical design, technical reasoning, task decomposition, and agent orchestration.

## AI Engineering Agents

**Anthropic**

- Claude Sonnet 5.5
- Claude Opus 5.5

**Google**

- Gemini 4 Hydrogen
- Gemini 3.8 Flash

Responsibilities may include:

- Curriculum development.
- Technical research and review.
- Documentation authoring.
- Translation and bilingual parity.
- Code and configuration review.
- Quality assurance.
- Build and deployment assistance.


## Project Status & Workstream Roadmap

This roadmap distinguishes **implemented platform infrastructure** from **completed educational content**, and **written documentation** from **practically validated systems**. A successful MkDocs build or published repository does not imply that labs have been physically executed or that curriculum translations are complete.

<span class="sea-status sea-status--done">Implemented</span> <span class="sea-status sea-status--val">Implemented, validation pending</span> <span class="sea-status sea-status--prog">Overhaul / Translation in progress</span> <span class="sea-status sea-status--plan">Planned</span>

| Workstream | Status | Scope & Current Verified State |
| :--- | :--- | :--- |
| **1. Curriculum Architecture** | <span class="sea-status sea-status--done">Implemented</span> | Vision, learning methodology, dependency graph (DAG), progression roadmap, competency matrix (Levels 1–5), and assessment framework established. |
| **2. English Curriculum Development** | <span class="sea-status sea-status--prog">Overhaul in progress</span> | Existing curriculum implemented across Domains A–M (39 subjects). Comprehensive pedagogical overhaul required: expanding compressed reference-style summaries into full first-principles instructional guides, analyzing syntax/tokens, explaining daemon mechanisms, trade-offs, and troubleshooting. |
| **3. Absolute Beginner Learning Pathway** | <span class="sea-status sea-status--prog">Overhaul in progress</span> | Pre-Foundation architecture established (`foundation/` Stages 0–9, Diagnostic Assessment, Progressive Glossary, Progressive Labs Levels 1–10). Zero prior technical knowledge assumed. Ongoing content development and integration with Domains A–M required. |
| **4. Indonesian Curriculum** | <span class="sea-status sea-status--done">Implemented</span> | **Complete curriculum translation implemented.**<br>• **Verified Status:** All 114 eligible pages translated and audited with 100% technical parity (111 translated, 3 shared, 0 missing).<br>• **Instructional Equivalence:** Absolute Beginner pathway, Domains A–M, Laboratories, Projects, Assessments, and LKS 2026 milestones M00–M17 fully translated with code, configuration, token, and diagram fidelity verified via `tools/i18n.py audit --check`. |
| **5. Bilingual Platform & Tooling** | <span class="sea-status sea-status--done">Implemented</span> | Independent dual-site build pipeline (`tools/build.sh`), language switcher (`docs/javascripts/lang-switch.js`), language-specific search indexes, automated parity audit (`tools/i18n.py`), and shared bilingual glossary (`foundation/bilingual-glossary.md`). Browser visual validation pending. |
| **6. Laboratory Engineering** | <span class="sea-status sea-status--val">Implemented, validation pending</span> | 11 experiment guides, environment setup documentation, and fault-injection catalog written. Single-VM and multi-VM execution, network namespace isolation, and deliberate fault injections require practical validation on live hardware. |
| **7. Integrated Engineering Projects** | <span class="sea-status sea-status--val">Implemented, validation pending</span> | 8 multi-service engineering scenarios and capstone independent engineering project specified. End-to-end multi-tier deployment and verification pending physical lab execution. |
| **8. Competency Assessments** | <span class="sea-status sea-status--val">Implemented, validation pending</span> | Progressive diagnostic assessments (Levels 1–5) and LKS final assessment rubrics written. Quality validation and evaluation consistency review pending. |
| **9. LKS 2026 Complete Learning Pathway** | <span class="sea-status sea-status--prog">Overhaul in progress</span> | Linear practical pathway (Milestones M00–M17) documented for Proxmox VE topology (`vmbr0`–`vmbr4`). Step-by-step token explanations, full multi-VM service integration (DNS, LDAP, PKI, Mail, Nginx, HAProxy, nftables, OpenVPN), and live fault-injection recovery require complete physical testing. |
| **10. Publication & Continuous QA** | <span class="sea-status sea-status--done">Implemented</span> | MkDocs Material publication with Dark Obsidian theme, strict builds (`--strict`), GitHub Actions automation, and GitHub Pages live hosting. Ongoing technical, pedagogical, and translation regression checks required. |

Track per-module progress in the [Subject Status & QA Tracker](curriculum/subject-status.md) and translation status in the [Translation Audit](curriculum/translation-audit.md).
