# Curriculum Learning Roadmap

This roadmap translates the **Knowledge Dependency Graph** into a progressive, milestone-driven engineering sequence. Learners advance by demonstrating competencies—not by watching hours or reading pages.

---

## Stage 0: Orientation & Discovery Mindset
- **Goal**: Establish the engineering mindset—reading man-pages, `--help`, `apropos`, `/usr/share/doc/`, and official documentation instead of memorizing commands.
- **Subjects**: `M1` (Git basics & documentation), Learning Methodology.

## Stage 1: Computer Systems & Linux Internals (Foundations)
- **Goal**: Understand how hardware, the OS kernel, and Linux userspace execute programs, manage memory/files, and enforce permissions.
- **Subjects**: `A1`, `A2`, `A3` (parallel with `B1`), `B1`, `B2`, `B3`, `B4`.
- **Milestone**: Boot a minimal Linux VM, trace a process from `execve` to exit using `strace`, inspect `/proc` and `systemd` unit dependencies, and explain PAM/NSS/capabilities.

## Stage 2: Linux Administration & Storage Foundations
- **Goal**: Provision and maintain Linux systems reliably from an unconfigured state.
- **Subjects**: `C1`, `C2`, `I1` (local/LVM/RAID).
- **Milestone**: Provision a headless Linux server with GPT, LVM2, `systemd` services, `chrony`, hardened SSH, and verified backup/restore.

## Stage 3: Network Engineering & Packet Processing
- **Goal**: Trace every packet from NIC ring buffer through L2/L3, routing tables, Netfilter hooks, conntrack, and NAT.
- **Subjects**: `D1`, `D2`, `D3`, `D4`, `D5` (VLANs/bridges/VPNs), `E1`, `E2`, `E3`.
- **Parallel Track**: `F3` (Cryptography) → `F4` (PKI & TLS).
- **Milestone**: Build a multi-subnet Linux router/firewall using `nftables` with SNAT/DNAT, VLAN trunking, WireGuard/OpenVPN tunnel, and verified packet captures (`tcpdump`).

## Stage 4: Core Network & Infrastructure Services
- **Goal**: Deploy, integrate, and troubleshoot foundational infrastructure services using formal configuration languages and PKI trust.
- **Subjects**: `F1` (DNS/BIND9), `F2` (DHCP/NTP), `F5` (LDAP/OpenLDAP/SSSD), `F6` (Mail: Postfix/Dovecot/Roundcube), `F7` (Web: Nginx/HAProxy).
- **Milestone (LKS 2026 Benchmark Ready)**: Design and deploy an integrated enterprise infrastructure (Firewall + DNS + PKI + LDAP + Mail + Web/HAProxy + VPN) from zero, and diagnose injected cross-layer faults.

## Stage 5: Automation, Virtualization & Databases
- **Goal**: Transition from manual engineering to reproducible, idempotent automation and virtualized/database-backed platforms.
- **Subjects**: `G1` (Bash/text processing), `G2` (Ansible), `H1` (KVM/QEMU/libvirt), `H2` (Containers), `I2` (Databases & replication).
- **Milestone**: Reproduce the Stage 4 multi-node infrastructure cleanly using idempotent Ansible roles and KVM/libvirt topologies, backed by replicated databases.

## Stage 6: Security, Observability & Reliability Engineering
- **Goal**: Harden, instrument, profile, and ensure high availability of production infrastructure.
- **Subjects**: `J1`, `J2`, `K1` (Prometheus/Grafana/logging), `K2` (profiling, SLOs, HA/DR), `G3` (Terraform/CI-CD/Secrets).
- **Milestone**: Implement full-stack observability, alerting on SLO burn rates, automated failover, and a tested Disaster Recovery drill.

## Stage 7: Distributed Systems & Cloud/Hybrid Architecture
- **Goal**: Architect large-scale, fault-tolerant, distributed and hybrid cloud systems.
- **Subjects**: `H3` (Kubernetes), `L1` (Distributed Systems & Consensus), `L2` (Cloud/Hybrid & Anycast).
- **Milestone**: Architect and defend a multi-region/hybrid infrastructure design with explicit consistency, failure-domain, and cost/security trade-offs.
