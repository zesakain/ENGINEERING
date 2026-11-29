# Start Here: Absolute Beginner to Independent Systems Engineer

Welcome to **Systems Engineering Academy (SEA)**.

If you have **never used Linux**, **never opened a terminal**, or feel intimidated when people talk about "kernels," "IP addresses," or "command lines," you are in the exact right place. This guide was designed from the ground up for someone starting at **zero**.

You do not need a computer science degree. You do not need to memorize mysterious commands. Every single symbol, keystroke, concept, and tool will be explained in plain language first, connected to how real machines actually work, and practiced step by step until you can build and troubleshoot complete enterprise infrastructure on your own.

All material is available in **English** and **Bahasa Indonesia** with identical technical scope. Standard English technical terms (for example *kernel*, *process*, *subnet*) are preserved in both languages so you become fluent with official documentation; see the [Bilingual Technical Glossary](bilingual-glossary.md).

---

## 1. Where Should You Start?

Before diving in, take 5 minutes to find your starting point:

- **Never used a terminal or edited plain-text files?** Start at **[Stage 0: Digital and Computer Literacy](stage-00-digital-computer-literacy.md)**.
- **Comfortable with files, folders, and typing, but unsure how CPUs, RAM, or binary work?** Start at **[Stage 1: Computing Foundations](stage-01-computing-foundations.md)**.
- **Understand hardware and binary, but new to Linux and the command line?** Start at **[Stage 2: Operating Systems and Linux Entry](stage-02-os-and-linux-entry.md)**.
- **Unsure where you stand?** Take the **[Diagnostic Entry Assessment](diagnostic-entry-assessment.md)** to place yourself accurately without wasting time or skipping critical foundations.

> [!TIP]
> **Keep the [Progressive Technical Glossary](progressive-glossary.md) open in another tab.** Whenever you encounter a technical term you forgot, look it up there for both a plain-language explanation and its precise engineering definition.

---

## 2. Complete Roadmap: Stages 0–9 & Final LKS 2026

The academy is structured as a continuous, cumulative climb from basic computer literacy to independent systems engineering.

| Stage | Title | Core Focus | Target Outcome | Curriculum & Domain Links |
| :--- | :--- | :--- | :--- | :--- |
| **Stage 0** | **Digital & Computer Literacy** | Hardware vs. software, Input-Process-Output-Storage, files & folders, OS vs. apps, desktop, keyboard shortcuts, opening a terminal, editing text with `nano`, basic digital safety | Confidently navigate a computer, create/edit plain-text files, and use a terminal without fear | [Stage 0](stage-00-digital-computer-literacy.md) · [Lab Level 1](progressive-labs-levels-1-to-10.md) |
| **Stage 1** | **Computing Foundations** | Bits & bytes, binary/decimal/hex, CPU fetch-decode-execute, registers, RAM vs. storage, motherboards/buses, BIOS/UEFI firmware, how programs execute | Explain what happens physically and logically from pressing the power button to running a program | [Stage 1](stage-01-computing-foundations.md) · [Domain A: Computer Science (A1–A3)](../subjects/computer-science/a1-computer-architecture.md) |
| **Stage 2** | **OS & Linux Entry** | Kernel vs. user space, processes, directory trees, absolute/relative paths, permissions, full CLI anatomy (`stdin`/`stdout`/`stderr`, exit codes, pipes, redirection, `sudo`), `apt`, `systemd`, logs | Operate a Linux system from the command line, understand every character you type, manage packages & services | [Stage 2](stage-02-os-and-linux-entry.md) · [Domain B: Linux Fundamentals (B1–B4)](../subjects/linux-fundamentals/b1-linux-architecture-and-shell.md) |
| **Stage 3** | **Computational Thinking & Programming** | Algorithms, variables, conditionals, loops, functions, data structures, debugging, Bash scripting & Python/C mental models | Break problems into deterministic steps, read and write basic scripts, and automate repetitive tasks | [Stage 3](stage-03-computational-thinking-and-programming.md) · [Domain A3](../subjects/computer-science/a3-c-and-elf.md) · [Domain G1](../subjects/automation/g1-bash-and-text-processing.md) |
| **Stage 4** | **Networking Foundations** | Packets, MAC vs. IP addresses, subnets & CIDR, ARP, DNS, DHCP, TCP vs. UDP, ports, routing, `ip`, `ss`, `ping`, `dig` | Trace how data leaves your machine, crosses switches and routers, and reaches a remote service | [Stage 4](stage-04-networking-foundations.md) · [Domain D: Network Engineering (D1–D5)](../subjects/networking/d1-physical-link-ethernet.md) |
| **Stage 5** | **Core Linux Admin & Packet Processing** | Users/provisioning, LVM/RAID storage, performance, network namespaces, VLANs, VPNs, Netfilter, `nftables`, NAT | Administer multi-disk Linux servers and build segmented, firewalled networks | [Stages 5–9 Bridge](stage-05-to-09-bridge-and-mastery.md) · [Domain C (C1–C2)](../subjects/linux-administration/c1-provisioning-users-networking.md) · [Domain E (E1–E3)](../subjects/firewall/e1-netfilter-and-conntrack.md) |
| **Stage 6** | **Network & Infrastructure Services** | Authoritative/recursive DNS (BIND9), DHCP/NTP, Cryptography, PKI/TLS, OpenLDAP, Mail (Postfix/Dovecot), Web (Nginx/HAProxy) | Deploy and integrate core internet and enterprise services from scratch | [Stages 5–9 Bridge](stage-05-to-09-bridge-and-mastery.md) · [Domain F (F1–F7)](../subjects/dns/f1-dns-and-bind9.md) |
| **Stage 7** | **Automation, Virtualization & Containers** | Ansible idempotency, Terraform IaC, KVM/QEMU/libvirt, OCI containers (Podman/Docker), Kubernetes foundations | Provision reproducible VMs, containers, and infrastructure automatically via code | [Stages 5–9 Bridge](stage-05-to-09-bridge-and-mastery.md) · [Domain G (G1–G3)](../subjects/automation/g1-bash-and-text-processing.md) · [Domain H (H1–H3)](../subjects/virtualization/h1-virtualization-kvm-libvirt.md) |
| **Stage 8** | **Storage, Security & Observability** | Enterprise storage, PostgreSQL/databases, OS hardening, auditing/IDS, Prometheus/Grafana, SRE & disaster recovery | Harden systems, monitor metrics/logs, and recover from storage or service failures | [Stages 5–9 Bridge](stage-05-to-09-bridge-and-mastery.md) · [Domain I](../subjects/storage-databases/i1-enterprise-storage.md) · [Domain J](../subjects/security/j1-security-architecture-hardening.md) · [Domain K](../subjects/monitoring-reliability/k1-observability-prometheus-grafana.md) |
| **Stage 9** | **Distributed Systems, Cloud & Ops** | Consensus, replication, hybrid cloud, Git workflows, CI/CD pipelines, engineering operations | Design resilient distributed architectures and operate infrastructure with software engineering discipline | [Stages 5–9 Bridge](stage-05-to-09-bridge-and-mastery.md) · [Domain L (L1–L2)](../subjects/distributed-systems/l1-distributed-systems-consensus.md) · [Domain M (M1)](../subjects/engineering-operations/m1-git-cicd-and-engineering-ops.md) |
| **Final** | **LKS 2026 Capstone** | Full Proxmox multi-VM enterprise topology (Routing, DNS, LDAP, PKI, Nginx/HAProxy, nftables, OpenVPN, Mail, Ansible, Fault Engineering) | Independently architect, build, verify, and troubleshoot a production-grade infrastructure under competition conditions | [LKS 2026 Learning Path](../lks-2026/index.md) · [Capstone Project](../projects/capstone-independent-engineering.md) |

### Progression Dependency Map

```mermaid
flowchart TD
    S0["Stage 0: Digital & Computer Literacy"] --> S1["Stage 1: Computing Foundations"]
    S1 --> S2["Stage 2: OS & Linux Entry"]
    S2 --> S3["Stage 3: Computational Thinking & Programming"]
    S2 --> S4["Stage 4: Networking Foundations"]
    S3 --> S5["Stage 5: Core Linux Admin & Firewalls (Domains C, E)"]
    S4 --> S5
    S5 --> S6["Stage 6: Infrastructure Services & PKI (Domain F)"]
    S5 --> S7["Stage 7: Automation, VMs & Containers (Domains G, H)"]
    S6 --> S8["Stage 8: Storage, Security & Observability (Domains I, J, K)"]
    S7 --> S8
    S8 --> S9["Stage 9: Distributed Systems, Cloud & Ops (Domains L, M)"]
    S9 --> LKS["Final: LKS 2026 Independent Engineering Capstone"]
```

---

## 3. Mastery-Based Progression Rules (8 Criteria)

In traditional education, you move forward when the calendar says so—even if you only understood 60% of the material. In Systems Engineering, **shallow foundations cause catastrophic failures later** (a misunderstood subnet mask breaks firewalls; a misunderstood permission breaks TLS keys).

You may advance from one stage to the next **only when you satisfy all 8 mastery criteria**:

1. **Plain-Language Explanation**: You can explain every core concept in the stage aloud or in writing to a non-technical friend without hiding behind buzzwords.
2. **Zero-Magic Comprehension**: You never type a command you cannot dissect. For every command you run, you can identify the executable, options/flags, arguments, expected output, and side effects.
3. **Hands-On Lab Completion**: You have personally executed all required steps in the corresponding [Progressive Labs (Levels 1–10)](progressive-labs-levels-1-to-10.md) on a real or virtual machine—not just read them.
4. **Independent Verification**: You do not assume something worked because a command returned no error. You prove it worked using an independent verification command or inspection step.
5. **Fault-Injection & Troubleshooting**: You can diagnose and fix at least one deliberate breakage (fault injection) using a structured method rather than random trial-and-error.
6. **Common-Mistake Awareness**: You recognize the typical beginner errors for the stage and know how to prevent or recover from them safely.
7. **Mastery Check Passing Standard**: You can answer all conceptual and practical Mastery Check questions at the end of the stage accurately without looking up basic syntax.
8. **Prerequisite Integrity**: You have not skipped earlier stages unless you passed the corresponding section of the [Diagnostic Entry Assessment](diagnostic-entry-assessment.md).

---

## 4. How Every Foundation Lesson Is Taught

Stages 0 through 4 follow a **14-Step Beginner-Friendly Teaching Sequence** for every major topic:

1. **Familiar Problem** — Start with a situation you already recognize from everyday life.
2. **Why It Is Needed** — Explain why computers need a solution to this problem.
3. **Plain Language** — Describe the idea without jargon.
4. **Technical Term** — Introduce the exact engineering name for the concept.
5. **Relationships** — Show how it connects to things you already learned.
6. **Mechanism** — Explain what actually happens inside the machine.
7. **Concrete Example** — Walk through a real, specific case with real numbers or files.
8. **Demonstration** — Show the exact action or command step by step.
9. **Explain Every Part** — Dissect every symbol, key, word, and output line.
10. **Experiment** — Give you a safe hands-on exercise to try yourself.
11. **Common Mistakes** — Highlight what usually goes wrong and how to fix it.
12. **Verification** — Show how to prove your work actually succeeded.
13. **Complex Application** — Connect the small skill to a real-world engineering task.
14. **Mastery Check** — Test your understanding before moving forward.

---

## 5. Complete Navigation Hub

### Foundation & Entry
- [Diagnostic Entry Assessment](diagnostic-entry-assessment.md)
- [Stage 0: Digital and Computer Literacy](stage-00-digital-computer-literacy.md)
- [Stage 1: Computing Foundations](stage-01-computing-foundations.md)
- [Stage 2: Operating Systems and Linux Entry](stage-02-os-and-linux-entry.md)
- [Stage 3: Computational Thinking and Programming](stage-03-computational-thinking-and-programming.md)
- [Stage 4: Networking Foundations](stage-04-networking-foundations.md)
- [Stages 5–9: Engineering Bridge & Mastery](stage-05-to-09-bridge-and-mastery.md)
- [Progressive Labs (Levels 1–10)](progressive-labs-levels-1-to-10.md)
- [Progressive Technical Glossary](progressive-glossary.md)

### Domains A–M (Full Engineering Curriculum)
- **Domain A — Computer Science & Systems**: [A1 Computer Architecture](../subjects/computer-science/a1-computer-architecture.md) · [A2 Operating Systems](../subjects/computer-science/a2-operating-systems.md) · [A3 C, Compilation & ELF](../subjects/computer-science/a3-c-and-elf.md)
- **Domain B — Linux Fundamentals & Internals**: [B1 Linux Architecture & Shell](../subjects/linux-fundamentals/b1-linux-architecture-and-shell.md) · [B2 Kernel Interfaces & Processes](../subjects/linux-fundamentals/b2-kernel-interfaces-and-processes.md) · [B3 Permissions, Capabilities & Identity](../subjects/linux-fundamentals/b3-permissions-capabilities-identity.md) · [B4 Boot, systemd & Isolation](../subjects/linux-fundamentals/b4-boot-systemd-isolation.md)
- **Domain C — Linux Systems Administration**: [C1 Provisioning, Users & Networking](../subjects/linux-administration/c1-provisioning-users-networking.md) · [C2 Storage, Backup & Performance](../subjects/linux-administration/c2-storage-backup-performance.md)
- **Domain D — Network Engineering**: [D1 Physical, Link & Ethernet](../subjects/networking/d1-physical-link-ethernet.md) · [D2 IP Addressing & Subnetting](../subjects/networking/d2-ip-addressing-subnetting.md) · [D3 Transport, Sockets & Analysis](../subjects/networking/d3-transport-sockets-analysis.md) · [D4 Routing & Network Namespaces](../subjects/networking/d4-routing-and-namespaces.md) · [D5 VLANs, VPNs & Dynamic Routing](../subjects/networking/d5-vlans-vpns-dynamic-routing.md)
- **Domain E — Linux Firewall & Packet Processing**: [E1 Netfilter & Conntrack](../subjects/firewall/e1-netfilter-and-conntrack.md) · [E2 nftables & iptables](../subjects/firewall/e2-nftables-and-iptables.md) · [E3 NAT, Segmentation & Architecture](../subjects/firewall/e3-nat-segmentation-architecture.md)
- **Domain F — Network & Infrastructure Services**: [F1 DNS & BIND9](../subjects/dns/f1-dns-and-bind9.md) · [F2 DHCP & Time Sync](../subjects/dhcp/f2-dhcp-and-time-sync.md) · [F3 Cryptography Foundations](../subjects/cryptography-pki/f3-cryptography-foundations.md) · [F4 PKI, X.509 & TLS](../subjects/cryptography-pki/f4-pki-x509-tls.md) · [F5 LDAP & OpenLDAP](../subjects/ldap/f5-ldap-openldap-identity.md) · [F6 Mail Infrastructure](../subjects/mail/f6-mail-infrastructure.md) · [F7 Web, Nginx & HAProxy](../subjects/web/f7-web-nginx-haproxy.md)
- **Domain G — Automation & IaC**: [G1 Bash & Text Processing](../subjects/automation/g1-bash-and-text-processing.md) · [G2 Ansible & Config Mgmt](../subjects/automation/g2-ansible-and-config-mgmt.md) · [G3 IaC, Terraform & Secrets](../subjects/automation/g3-iac-terraform-and-secrets.md)
- **Domain H — Virtualization & Containers**: [H1 KVM, QEMU & libvirt](../subjects/virtualization/h1-virtualization-kvm-libvirt.md) · [H2 OCI Containers, Podman & Docker](../subjects/virtualization/h2-containers-oci-docker-podman.md) · [H3 Kubernetes Foundations](../subjects/virtualization/h3-kubernetes-foundations.md)
- **Domain I — Storage & Databases**: [I1 Enterprise Storage](../subjects/storage-databases/i1-enterprise-storage.md) · [I2 Database Systems](../subjects/storage-databases/i2-database-systems.md)
- **Domain J — Security Engineering**: [J1 Security Architecture & Hardening](../subjects/security/j1-security-architecture-hardening.md) · [J2 Auditing, IDS & Incident Response](../subjects/security/j2-auditing-ids-incident-response.md)
- **Domain K — Observability & Reliability**: [K1 Observability, Prometheus & Grafana](../subjects/monitoring-reliability/k1-observability-prometheus-grafana.md) · [K2 Performance, SRE & Disaster Recovery](../subjects/monitoring-reliability/k2-performance-sre-disaster-recovery.md)
- **Domain L — Distributed Systems & Cloud**: [L1 Distributed Systems & Consensus](../subjects/distributed-systems/l1-distributed-systems-consensus.md) · [L2 Cloud & Hybrid Infrastructure](../subjects/distributed-systems/l2-cloud-and-hybrid-infrastructure.md)
- **Domain M — Version Control & Engineering Ops**: [M1 Git, CI/CD & Engineering Ops](../subjects/engineering-operations/m1-git-cicd-and-engineering-ops.md)

### Final Capstone & Competition Track
- [LKS 2026 Learning Path Overview](../lks-2026/index.md)
- [Capstone: Independent Engineering (LKS 2026)](../projects/capstone-independent-engineering.md)
- [Assessments (Levels 1–5)](../assessments/level-1-2-foundational-operational.md)
- [Laboratories](../laboratories/environment/lab-environment-setup.md)
