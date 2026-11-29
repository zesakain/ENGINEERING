# Curriculum Learning Roadmap

This roadmap translates the **Knowledge Dependency Graph** into a progressive, milestone-driven engineering sequence from **Absolute Beginner (Pre-Foundation & Stage 0)** to **Independent Systems Engineer (Stages 5–9 & Final LKS 2026 Challenge)**. Learners advance by demonstrating competencies—not by watching hours or reading pages.

> [!TIP]
> **New to computing or Linux?** Start with the [Zero to Engineer Orientation](../foundation/index.md) and take the [Diagnostic Entry Assessment](../foundation/diagnostic-entry-assessment.md) to find your exact starting stage. Keep the [Progressive Technical Glossary](../foundation/progressive-glossary.md) and [Progressive Labs (Levels 1–10)](../foundation/progressive-labs-levels-1-to-10.md) open as companions throughout Stages 0–4.

---

## End-to-End Progression Overview (Stages 0–9)

```mermaid
flowchart LR
    PF["Pre-Foundation\nOrientation & Diagnostic"] --> S0["Stage 0\nDigital Literacy"]
    S0 --> S1["Stage 1\nComputing Foundations"]
    S1 --> S2["Stage 2\nOS & Linux Entry"]
    S2 --> S3["Stage 3\nComputational Thinking\n& Programming"]
    S3 --> S4["Stage 4\nNetworking Foundations"]
    S4 --> B["Bridge\nStages 5–9 Mastery"]
    B --> S5["Stage 5\nDomains A, B, C, M1"]
    S5 --> S6["Stage 6\nDomains D, E, F3–F4"]
    S6 --> S7["Stage 7\nDomain F Services"]
    S7 --> S8["Stage 8\nDomains G, H1–H2, I, J, K"]
    S8 --> S9["Stage 9\nDomains H3, L & Final LKS 2026 Challenge"]
```

---

## Phase I: Pre-Foundation & Beginner Pathway (Stages 0–4)

### Pre-Foundation: Orientation, Diagnostic & Discovery Mindset
- **Goal**: Establish where you are starting from and build the engineering discovery mindset—reading man-pages, `--help`, `apropos`, `/usr/share/doc/`, and official documentation instead of memorizing commands.
- **Resources**: [Zero to Engineer Orientation](../foundation/index.md), [Diagnostic Entry Assessment](../foundation/diagnostic-entry-assessment.md), [Progressive Technical Glossary](../foundation/progressive-glossary.md), [Learning Methodology](learning-methodology.md).

### Stage 0: Digital & Computer Literacy
- **Goal**: Demystify what a computer is, how files, directories, and applications work, and transition comfortably from graphical interfaces (GUI) to opening and navigating a terminal.
- **Module**: [Stage 0: Digital & Computer Literacy](../foundation/stage-00-digital-computer-literacy.md)
- **Milestone**: Safely inspect your current machine's hardware/OS, navigate directories, create/edit plain-text files, and use basic terminal help commands without fear.

### Stage 1: Computing Foundations
- **Goal**: Understand how computers represent all data in binary and hexadecimal, how logic gates and CPU/RAM/storage interact, and how instructions execute.
- **Module**: [Stage 1: Computing Foundations](../foundation/stage-01-computing-foundations.md)
- **Feeds Into**: `A1`, `A2`, `A3`, `D1`, `D2` (Binary/Hex), `F3` (Cryptography Foundations).
- **Milestone**: Convert between decimal, binary, and hexadecimal; explain the fetch-decode-execute cycle and RAM vs. persistent storage; trace simple boolean logic.

### Stage 2: OS & Linux Entry
- **Goal**: Understand what an operating system kernel does, master everyday Linux shell navigation, file permissions, processes, text viewing, and package installation.
- **Module**: [Stage 2: OS & Linux Entry](../foundation/stage-02-os-and-linux-entry.md)
- **Feeds Into**: `A2`, `B1`, `B2`, `C1`, `E2`, `F5`, `G1`.
- **Milestone**: Navigate a Linux filesystem confidently via CLI, manage users/permissions (`chmod`/`chown`), inspect running processes (`ps`), and install/update packages.

### Stage 3: Computational Thinking & Programming
- **Goal**: Develop algorithmic problem-solving, control flow (loops, conditionals, functions), basic data structures, and version-control intuition so scripts and configs make sense.
- **Module**: [Stage 3: Computational Thinking & Programming](../foundation/stage-03-computational-thinking-and-programming.md)
- **Feeds Into**: `A3`, `F3`, `G1`, `G2`, `M1`.
- **Milestone**: Break a multi-step operational task into a flowchart/pseudocode, write and debug a clean script with variables, conditionals, loops, and functions, and track changes with Git.

### Stage 4: Networking Foundations
- **Goal**: Build clear mental models of how two computers find and talk to each other—packets, MAC vs. IP addresses, subnets, ports, DNS, DHCP, and HTTP/TLS intuition.
- **Module**: [Stage 4: Networking Foundations](../foundation/stage-04-networking-foundations.md)
- **Feeds Into**: `C1`, `D1`, `D2`, `E1`, `F1`, `F7`.
- **Milestone**: Explain what happens step-by-step when you open a URL in a browser, and diagnose basic connectivity using `ip`, `ping`, `dig`/`nslookup`, and `curl`.

---

## Phase II: Systems Engineering Mastery (Stages 5–9 / Domains A–M)

> [!NOTE]
> Before diving into Domains A–M, read [Stages 5–9: Engineering Bridge & Mastery](../foundation/stage-05-to-09-bridge-and-mastery.md), which introduces **Configuration-as-a-Concept** (syntax, grammar, scope, validation, and reload semantics) used across `E2`, `F1`, `F5`, `F6`, `F7`, and `G2`.

### Stage 5: Computer Systems, Linux Internals & Administration (Domains A, B, C, M1, I1)
- **Goal**: Understand how hardware, the OS kernel, and Linux userspace execute programs, manage memory/files, enforce permissions, and provision reliable Linux hosts from an unconfigured state.
- **Subjects**: `A1`, `A2`, `A3` (parallel with `B1`), `B1`, `B2`, `B3`, `B4`, `C1`, `C2`, `I1` (local/LVM/RAID), `M1` (Git internals & documentation).
- **Milestone**: Boot a minimal Linux VM, trace a process from `execve` to exit using `strace`, inspect `/proc` and `systemd` unit dependencies, explain PAM/NSS/capabilities, and provision a headless Linux server with GPT, LVM2, `systemd` services, `chrony`, hardened SSH, and verified backup/restore.

### Stage 6: Network Engineering, Packet Processing & Cryptography (Domains D, E, F3–F4)
- **Goal**: Trace every packet from NIC ring buffer through L2/L3, routing tables, Netfilter hooks, conntrack, and NAT, while mastering applied cryptography and PKI trust.
- **Subjects**: `D1`, `D2`, `D3`, `D4`, `D5` (VLANs/bridges/VPNs), `E1`, `E2`, `E3`.
- **Parallel Track**: `F3` (Cryptography) → `F4` (PKI & TLS).
- **Milestone**: Build a multi-subnet Linux router/firewall using `nftables` with SNAT/DNAT, VLAN trunking, WireGuard/OpenVPN tunnel, internal OpenSSL CA, and verified packet captures (`tcpdump`).

### Stage 7: Core Network & Infrastructure Services (Domain F)
- **Goal**: Deploy, integrate, and troubleshoot foundational infrastructure services using formal configuration languages and PKI trust.
- **Subjects**: `F1` (DNS/BIND9), `F2` (DHCP/NTP), `F5` (LDAP/OpenLDAP/SSSD), `F6` (Mail: Postfix/Dovecot/Roundcube), `F7` (Web: Nginx/HAProxy).
- **Milestone (LKS 2026 Core Services Ready)**: Design and deploy an integrated enterprise infrastructure (Firewall + DNS + PKI + LDAP + Mail + Web/HAProxy + VPN) from zero, and diagnose injected cross-layer faults.

### Stage 8: Automation, Virtualization, Databases, Security & Reliability (Domains G, H1–H2, I2, J, K)
- **Goal**: Transition from manual engineering to reproducible, idempotent automation, virtualized/database-backed platforms, and hardened, observable production operations.
- **Subjects**: `G1` (Bash/text processing), `G2` (Ansible), `G3` (Terraform/CI-CD/Secrets), `H1` (KVM/QEMU/libvirt), `H2` (Containers), `I2` (Databases & replication), `J1`, `J2`, `K1` (Prometheus/Grafana/logging), `K2` (profiling, SLOs, HA/DR).
- **Milestone**: Reproduce the Stage 7 multi-node infrastructure cleanly using idempotent Ansible roles and KVM/libvirt topologies, backed by replicated databases, full-stack observability, alerting on SLO burn rates, and a tested Disaster Recovery drill.

### Stage 9: Distributed Systems, Cloud/Hybrid Architecture & Final LKS 2026 Challenge (Domains H3, L & Capstone)
- **Goal**: Architect large-scale, fault-tolerant, distributed and hybrid cloud systems, and prove end-to-end independent engineering mastery in the Final LKS 2026 Challenge.
- **Subjects**: `H3` (Kubernetes), `L1` (Distributed Systems & Consensus), `L2` (Cloud/Hybrid & Anycast).
- **Capstone & Benchmark**: [LKS 2026 Learning Path](../lks-2026/index.md) & [Capstone: Independent Engineering (LKS 2026)](../projects/capstone-independent-engineering.md).
- **Milestone**: Architect and defend a multi-region/hybrid infrastructure design with explicit consistency, failure-domain, and cost/security trade-offs, and complete the full timed LKS 2026 Module A build-and-fault-injection challenge independently.
