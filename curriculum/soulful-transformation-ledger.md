# The Soulful Engineering Curriculum: Master Transformation Ledger

> **Manifesto**: The Systems Engineering Academy teaches discoveries, not declarations. It rejects compressed glossary-dumps, premature abstraction, corporate filler, and unearned technical jargon. Every concept must be born from an engineering problem; every tool understood through its historical genealogy; every command taught as a semantic language; and every mechanism observed directly inside the machine.

---

## 1. The 12-Point Pedagogical Quality Gate

Every subject across all 13 domains (A–M), 11 Foundation stages, 13 Laboratories, 9 Projects, and 18 LKS Milestones is evaluated against the following non-negotiable criteria before being certified as **Soulful Engineering**:

1. **Problem Before Technology**: Does the lesson establish the concrete physical or architectural crisis before naming the solution?
2. **Technological Genealogy**: Is the historical predecessor identified, including what broke or scaled poorly in the prior generation?
3. **Etymological Grounding**: Are names, metaphors, and acronyms investigated through their linguistic roots and original designer intentions?
4. **No Premature Vocabulary Dumps**: Are glossary tables and lists of definitions removed from the opening sections and deferred until after conceptual discovery?
5. **Mechanistic Depth**: Does the lesson reveal what the CPU, kernel, MMU, network stack, or parser actually does, avoiding hand-waving phrases?
6. **Architectural Placement**: Does the reader understand what sits above, below, and beside the component, and what the component deliberately does *not* do?
7. **Command Line as Language**: Are commands dissected token-by-token (executable, flags, operands, quoting, expansions, shell vs. binary interpretation)?
8. **Configuration as Grammar**: Are configuration files taught as domain-specific grammars (parsers, lifecycle, scopes, inheritance, validation, failure modes)?
9. **Observability and Evidence**: Does the lesson show how to prove reality using runtime inspection (`/proc`, `strace`, `bpftrace`, `tcpdump`, `dig`, logs) rather than assumptions?
10. **Realistic Failure Engineering**: Are non-trivial, multi-factor failure modes explored, including diagnostic deduction and recovery?
11. **Independent Reasoning Exercises**: Do assessments demand adapting first principles to novel engineering puzzles rather than rote recall?
12. **Bilingual Narrative Parity**: Are English and Indonesian texts written with equal intellectual ambition, natural voice, and rigorous technical parity?

---

## 2. Editorial Acceptance Gates & Status Lifecycle

No subject is marked complete merely because its files were modified, word count increased, or static builds succeeded. Every subject must pass seven rigorous editorial gates:

1. **Gate A: Narrative Quality**: Clear opening problem or curiosity, natural progression, context before terminology, zero unexplained glossary dumps.
2. **Gate B: Genealogy & Etymology**: Linguistic origins, predecessor crises, design evolution, cited historical records, no fabricated history.
3. **Gate C: Prose Quality**: Engaging, natural, warm, and technically serious; no corporate fluff, generic AI intros, or definition-heavy bullet points.
4. **Gate D: Conceptual Completeness**: What it is, what it does, why it exists, how it works, what it interacts with, negative space, and failure modes.
5. **Gate E: Reader-Experience Test**: Does a beginner understand how the technology emerged and why components are necessary, or merely memorize names?
6. **Gate F: Comparative Review**: Documented internal comparison of openings, structure, context, and remaining weaknesses.
7. **Gate G: Acceptance Statuses**:
   - `Not reviewed`: Initial legacy state, pending deep editorial audit.
   - `Audited`: Analyzed for glossary-first openings, jargon dumps, and narrative gaps.
   - `Rewritten`: Drafted with narrative opening, genealogical origins, and token-level breakdowns.
   - `Technical review passed`: Verified for physical constraints, mechanical accuracy, and mathematical correctness.
   - `Pedagogical review passed`: Certified across Gates A through E.
   - `Indonesian-English parity passed`: 100% bilingual parity verified via `tools/i18n.py audit --check` with zero divergences.
   - `Published`: Staged, compiled, visually inspected, and deployed.

---

## 3. Transformation Inventory & Editorial Progress Ledger

| Code | Domain / Subject | Stage / Path | Editorial Status | Primary Genealogy & Etymology Focus |
| :--- | :--- | :--- | :--- | :--- |
| **F0** | Foundation: Stage 0 | `foundation/stage-00-digital-computer-literacy.md` | `Indonesian-English parity passed` | *digitus*, human computers, Babbage 1821, *filum* (file), Tukey 1958 software, *terminus* |
| **F1** | Foundation: Stage 1 | `foundation/stage-01-computing-foundations.md` | `Indonesian-English parity passed` | Tukey 1946 *bit*, Buchholz 1956 *byte*, *cacher* (cache), Baron Munchausen 1785 (boot) |
| **F2** | Foundation: Stage 2 | `foundation/stage-02-os-and-linux-entry.md` | `Indonesian-English parity passed` | *cyrnel* (kernel), Pouzin *shell* (crust), *root* (inverted tree), silicon Ring 0/3, McIlroy pipeline |
| **F3** | Foundation: Stage 3 | `foundation/stage-03-computational-thinking-and-programming.md` | `Indonesian-English parity passed` | Al-Khwarizmi (*algorithm* & *algebra*), Boole 1854 logic, Dijkstra 1968 call stack, McIlroy 1964 streams, Kleene 1951 / Thompson 1968 regex (grep) |
| **F4** | Foundation: Stage 4 | `foundation/stage-04-networking-foundations.md` | `Indonesian-English parity passed` | Metcalfe 1973 luminiferous ether, Cerf/Kahn 1974 IP hierarchy, Plummer 1982 ARP, Jacobson 1988 TCP congestion, Mockapetris 1983 DNS |
| **A1** | Computer Science | `subjects/computer-science/a1-computer-architecture.md` | `Rewritten` | Vacuum tube reliability crisis, 1947 point-contact transistor, Von Neumann 1945 bottleneck, cache lines |
| **A2** | Computer Science | `subjects/computer-science/a2-operating-systems.md` | `Audited` | Supervisor mode, time-sharing, context switch, scheduler dispatch |
| **A3** | Computer Science | `subjects/computer-science/a3-c-and-elf.md` | `Audited` | Evolution from B and BCPL, Ritchie PDP-11, ELF (Executable and Linkable Format) |
| **B1** | Linux Fundamentals | `subjects/linux-fundamentals/b1-linux-architecture-and-shell.md` | `Rewritten` | MULTICS crisis, Thompson/Ritchie PDP-7, UNIX pun, kernel (nut core), Pouzin shell |
| **B2** | Linux Fundamentals | `subjects/linux-fundamentals/b2-kernel-interfaces-and-processes.md` | `Audited` | System call ABI, `fork` (road bifurcation), `execve`, copy-on-write |
| **B3** | Linux Fundamentals | `subjects/linux-fundamentals/b3-permissions-capabilities-identity.md` | `Audited` | Ring 0 / Ring 3, POSIX permissions, capabilities, DAC vs MAC |
| **B4** | Linux Fundamentals | `subjects/linux-fundamentals/b4-boot-systemd-isolation.md` | `Audited` | Bootstrap, BIOS vs UEFI, init vs systemd, cgroups, namespaces |
| **C1** | Linux Administration | `subjects/linux-administration/c1-provisioning-users-networking.md` | `Audited` | Provisioning, PAM, system users, network interface lifecycles |
| **C2** | Linux Administration | `subjects/linux-administration/c2-storage-backup-performance.md` | `Audited` | LVM (extents), RAID (redundant array), filesystem superblock |
| **D1** | Network Engineering | `subjects/networking/d1-physical-link-ethernet.md` | `Audited` | Metcalfe ether, CSMA/CD, MAC address, preamble, frame check sequence |
| **D2** | Network Engineering | `subjects/networking/d2-ip-addressing-subnetting.md` | `Audited` | Cerf/Kahn internetwork, octets, CIDR (RFC 1519 classless revolution) |
| **D3** | Network Engineering | `subjects/networking/d3-transport-sockets-analysis.md` | `Audited` | TCP 3-way handshake, sequence numbers, congestion collapse, Jacobson 1988 |
| **E1** | Firewall & Packets | `subjects/firewall/e1-netfilter-and-conntrack.md` | `Audited` | Physical firewall metaphor, netfilter hooks, stateful conntrack |
| **E2** | Firewall & Packets | `subjects/firewall/e2-nftables-and-iptables.md` | `Audited` | Russell ipchains $\rightarrow$ iptables linear scan $\rightarrow$ nftables bytecode VM |
| **F1** | Infrastructure Services | `subjects/dns/f1-dns-and-bind9.md` | `Audited` | HOSTS.TXT collapse (SRI-NIC), Mockapetris RFC 882/883, tree hierarchy |
| **F2** | Infrastructure Services | `subjects/dhcp/f2-dhcp-and-time-sync.md` | `Audited` | RARP $\rightarrow$ BOOTP $\rightarrow$ DHCP DORA state machine, Mills NTP jitter filter |
| **F3** | Infrastructure Services | `subjects/cryptography-pki/f3-cryptography-foundations.md` | `Audited` | Diffie-Hellman 1976 key exchange, RSA, one-way trapdoors, Shannon entropy |
| **F4** | Infrastructure Services | `subjects/cryptography-pki/f4-pki-x509-tls.md` | `Audited` | ITU-T X.509 directory origins, Netscape SSL $\rightarrow$ IETF TLS, certificate trust |
| **G1** | Automation & IaC | `subjects/automation/g1-bash-and-text-processing.md` | `Audited` | Thompson ed $\rightarrow$ regular expressions (Kleene), Aho/Weinberger/Kernighan awk |
| **H1** | Virtualization | `subjects/virtualization/h1-virtualization-kvm-libvirt.md` | `Audited` | Popek-Goldberg 1974 theorem, trap-and-emulate, Intel VT-x hardware assist |
| **H2** | Virtualization | `subjects/virtualization/h2-containers-oci-docker-podman.md` | `Audited` | chroot 1979 $\rightarrow$ FreeBSD jail $\rightarrow$ Linux namespaces & cgroups |
| **I1** | Storage & Databases | `subjects/storage-databases/i1-enterprise-storage.md` | Audited | Audited | Patterson/Gibson/Katz 1988 Berkeley RAID paper, block vs object |
| **I2** | Storage & Databases | `subjects/storage-databases/i2-database-systems.md` | Audited | Audited | Codd 1970 relational model, ACID, write-ahead logging (ARIES) |
| **J1** | Security Engineering | `subjects/security/j1-security-architecture-hardening.md` | Audited | Audited | Saltzer-Schroeder 1975 principles, least privilege, defense-in-depth |
| **K1** | Observability | `subjects/monitoring-reliability/k1-observability-prometheus-grafana.md` | Audited | Audited | Control theory Kalman observability, Google Borgmon $\rightarrow$ Prometheus pull |
| **K2** | Observability | `subjects/monitoring-reliability/k2-performance-sre-disaster-recovery.md` | Audited | Audited | Little's Law 1961, Erlang queueing theory, Google SRE error budgets |
| **L1** | Distributed Systems | `subjects/distributed-systems/l1-distributed-systems-consensus.md` | Audited | Audited | Lamport 1978 logical clocks, Fischer-Lynch-Paterson FLP 1985, Paxos/Raft |
| **M1** | Engineering Operations | `subjects/engineering-operations/m1-git-cicd-and-engineering-ops.md` | Audited | Audited | BitKeeper controversy 2005, Torvalds directed acyclic graph (DAG) of trees |

---

## 3. Systematic Execution Plan

1. **Phase 1: Foundational Spine (F0 & F1)** — Transform the primary entry points where learners take their first steps from everyday observation to electrical switches, binary encoding, and CPU cycles.
2. **Phase 2: Operating System & Hardware Core (B1 & A1)** — Transform the core engineering entry subjects: the UNIX origin story, kernel/shell architecture, and the physical transistor/logic gates.
3. **Phase 3: Deep Verification & Bilingual Certification** — Ensure zero divergence between English and Indonesian, run `tools/i18n.py stamp && tools/i18n.py audit --check`, and verify static build with zero warnings.
