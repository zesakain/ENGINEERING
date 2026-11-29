# Competency Matrix (Levels 1–5)

Competency in **Systems Engineering Academy (SEA)** is **demonstrated**, not inferred from course completion. Every domain and subject maps to five progressive engineering levels.

---

## 1. Competency Level Definitions

| Level | Title | Core Capability | Verification Standard |
| :--- | :--- | :--- | :--- |
| **1** | **Fundamental Understanding** | Explains problem solved, terminology, core principles, and component responsibilities. | Oral/written conceptual defense without notes. |
| **2** | **Operational Competence** | Configures standard systems manually, reads man-pages, and performs basic verification. | Guided lab execution + `man`/`--help` discovery check. |
| **3** | **Professional Administration** | Deploys and integrates services independently, diagnoses common faults, applies hardening. | Unassisted deployment + single-layer fault injection fix. |
| **4** | **Advanced Engineering** | Explains internal mechanisms (syscalls, Netfilter, protocol states), designs complex configs, resolves cross-layer faults, tunes performance. | Multi-layer fault injection + architecture & config analysis. |
| **5** | **Independent Systems Engineering** | Designs complete architectures from ambiguous requirements, evaluates trade-offs, masters unfamiliar technologies via primary docs, defends decisions. | Open-ended architecture project + unfamiliar technology challenge + oral defense. |

---

## 2. Domain-by-Domain Competency Targets

| Domain | Level 1–2 Baseline | Level 3 Professional | Level 4–5 Advanced / Independent |
| :--- | :--- | :--- | :--- |
| **A. Computer Systems** | Binary/hex, CPU/RAM/storage roles, processes vs. threads | Inspects ELF/shared libs, interprets `strace`/memory maps | Diagnoses NUMA, page-cache, scheduler, and I/O bottlenecks |
| **B. Linux Internals** | Shell pipes/FDs, permissions, `systemd` basic units | Configures PAM/NSS, ACLs, capabilities, custom units/timers | Debugs kernel params, cgroups v2, namespaces, initramfs boot failures |
| **C. Linux Admin** | Users, packages, static IP, basic LVM/mounts | Full headless provisioning, `chrony`, RAID/LVM recovery, SSH hardening | Automated bare-metal/PXE provisioning, zero-downtime upgrades |
| **D. Networking** | OSI/TCP-IP, CIDR subnetting, ARP, `ping`/`ss`/`ip` | Multi-subnet routing, VLANs, bridges, WireGuard/OpenVPN, `tcpdump` | Policy-based routing, OSPF/BGP, MTU/VXLAN debugging, full network design |
| **E. Firewall & Packets** | Netfilter hooks, conntrack states, basic `nftables` rules | Stateful multi-interface router/firewall with SNAT/DNAT | Complex multi-zone segmentation, rate limiting, management-plane isolation |
| **F. Core Services** | Explains DNS/LDAP/PKI/SMTP/HTTP protocols | Deploys BIND9, OpenLDAP, OpenSSL CA, Postfix/Dovecot, Nginx/HAProxy | Split-horizon/DNSSEC, `syncrepl`, full TLS PKI, LDAP-backed HA mail & web |
| **G. Automation & IaC** | Bash scripts with exit codes, regex/`sed`/`awk`/`jq` | Idempotent Ansible roles, Jinja2 templates, Ansible Vault | Multi-env Terraform/OpenTofu + Ansible + CI/CD + Secrets engines |
| **H. Virtualization & Containers** | Runs VMs (`libvirt`) and containers (`podman`/`docker`) | Builds virtual lab topologies, custom OCI images, container nets | Production KVM tuning, Kubernetes cluster design, CNI/CSI troubleshooting |
| **I. Storage & Databases** | Partitions, filesystems, basic SQL & backups | Configures NFS/SMB/iSCSI, DB replication, verified restores | ZFS/iSCSI multipathing, PITR WAL recovery, query/IOPS tuning |
| **J. Security Engineering** | Least privilege, CIA triad, SSH keys, TLS basics | Host/network hardening, `auditd`, OIDC/SSH CA integration | Threat modeling, zero-trust segmentation, live incident response |
| **K. Observability & Reliability** | Reads logs (`journalctl`), basic CPU/RAM/disk checks | Deploys Prometheus/Grafana/central logs, writes alerts | `perf`/eBPF profiling, SLI/SLO error budgets, HA failover & DR drills |
| **L. Distributed & Cloud** | Client-server, load balancing, caching concepts | Deploys HA proxies, Redis/queues, basic cloud VPCs | Designs consensus/fault-tolerant systems, hybrid BGP/Anycast architectures |
| **M. Version Control & Ops** | Git commits/branches, basic markdown docs | Git workflows, IPAM, topology diagrams, runbooks | Git internals, ADRs, blameless postmortems, docs-as-code pipelines |
