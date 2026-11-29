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

## Project Status

Status reflects what has been verified in this repository. Written documentation and a passing site build are **not** evidence that labs, projects or pedagogy have been validated.

<span class="sea-status sea-status--done">Completed</span> <span class="sea-status sea-status--val">Implemented, validation pending</span> <span class="sea-status sea-status--prog">In progress</span> <span class="sea-status sea-status--plan">Planned</span>

| Phase | Status | Scope |
| :--- | :--- | :--- |
| **1. Curriculum Architecture** | <span class="sea-status sea-status--done">Completed</span> | Vision, methodology, dependency graph, roadmap, competency matrix, assessment framework. |
| **2. Research & Curriculum Mapping** | <span class="sea-status sea-status--done">Completed</span> | Domain taxonomy and subject mapping. Technical review is ongoing. |
| **3. Foundation & Specialized Curriculum** | <span class="sea-status sea-status--val">Implemented, validation pending</span> | Domains A–M: 39 subject modules written. Content is checked against documentation, not yet executed end to end. |
| **4. Laboratory & Failure-Injection Development** | <span class="sea-status sea-status--val">Implemented, validation pending</span> | 11 experiments, environment setup and a fault-injection catalog. No lab has been validated on real multi-VM hardware yet. |
| **5. Integrated Engineering Projects** | <span class="sea-status sea-status--val">Implemented, validation pending</span> | 8 projects plus the independent-engineering capstone. Written, not yet tested as built. |
| **6. Competency Assessments** | <span class="sea-status sea-status--val">Implemented, validation pending</span> | Levels 1–5 and the LKS final assessment. Needs ongoing quality review. |
| **7. Publication & Deployment** | <span class="sea-status sea-status--done">Completed</span> | MkDocs Material, strict build, GitHub Actions and GitHub Pages. This proves the site builds, not that the labs work. |
| **8. Pedagogical & Curriculum Transformation** | <span class="sea-status sea-status--prog">In progress</span> | Beginner pathway (Stages 0–9) and instructional rewrites are in place. Bilingual Indonesian–English delivery is under way: the platform and audit exist, but only a few lessons are translated so far (see the [Translation Audit](curriculum/translation-audit.md)). |
| **9. Practical Validation & LKS 2026 Pathway** | <span class="sea-status sea-status--prog">In progress</span> | Linear LKS 2026 pathway (M00–M17) is written. Still to do: validate labs in real environments, verify multi-VM networking and service integration, run end-to-end topology tests, and record failure-injection and recovery results. |

Track per-module progress in the [Subject Status & QA Tracker](curriculum/subject-status.md).
