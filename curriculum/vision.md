# Systems Engineering Academy (SEA) — Vision & Scope

## 1. Mission Statement

**Systems Engineering Academy (SEA)** is a long-term, principle-driven technical knowledge system designed to develop learners from foundational computer science understanding to independent, production-grade Systems Engineering competence.

SEA is **not** a bootcamp, a collection of copy-paste tutorials, a vendor certification cram guide, or a competition-specific playbook. It is an open, versioned engineering curriculum built around **mechanisms, architectures, dependencies, and systematic reasoning**.

---

## 2. Target Engineering Outcome

A graduate of the Systems Engineering Academy can independently:

1. **Understand internals**: Explain how hardware, kernels, filesystems, network stacks, and protocols operate beneath the abstraction layer.
2. **Design architectures**: Translate incomplete or ambiguous requirements into secure, scalable, and maintainable infrastructure topologies.
3. **Provision from zero**: Build operating systems, networks, and distributed services starting from unconfigured environments without relying on opaque wrapper scripts.
4. **Integrate heterogeneous systems**: Combine identity, DNS, PKI, routing, firewalling, mail, web, storage, and automation into cohesive platforms.
5. **Navigate unfamiliar documentation**: Read RFCs, man-pages, kernel documentation, and upstream project manuals to adopt new technologies independently.
6. **Diagnose systematically**: Isolate cross-layer failures (physical, link, network, transport, kernel, application, configuration, permissions) using evidence rather than guesswork.
7. **Automate responsibly**: Design idempotent, testable, version-controlled Infrastructure as Code only *after* understanding the manual mechanisms being automated.
8. **Defend engineering decisions**: Articulate trade-offs in security, availability, consistency, performance, and operational complexity.

---

## 3. Core Educational Philosophy

### 3.1 Principle-First Learning
Every subject begins with **the problem it solves**, the historical context of why it was created, and the abstract mechanism—before introducing any concrete software package, daemon, or CLI tool.

### 3.2 Mechanisms Over Memorization
Commands and configuration files are treated as **interfaces to underlying systems**:
- CLI tools are studied as binaries with syntax grammars, options, inputs, outputs, side effects, exit codes, and man-page discovery paths.
- Configuration formats (e.g., BIND9 `named.conf`, `nftables`, LDIF, Nginx, Postfix `main.cf`, Ansible YAML) are taught as **languages** with formal grammar, scope, precedence, validation tools, and runtime semantics.

### 3.3 Distribution & Version Awareness
SEA explicitly distinguishes between:
- Universal computing and protocol principles (RFCs, POSIX, TCP/IP)
- Linux kernel behavior (Netfilter, cgroups, namespaces, syscalls)
- Distribution-specific conventions (Debian/Ubuntu vs. RHEL/Rocky/AlmaLinux)
- Software version differences and historical defaults

### 3.4 Benchmark-Aware, Not Benchmark-Bounded
External benchmarks—such as **LKS 2026 (IT Network Systems Administration, Module A: Linux Environment)**—serve as practical validation milestones. SEA maps their requirements onto the broader curriculum, fills in missing prerequisites, and extends well beyond them into distributed systems, observability, cloud/hybrid infrastructure, and reliability engineering.

---

## 4. Complete Domain Taxonomy (Domains A–M)

To cover the full lifecycle of modern Systems Engineering, SEA expands the baseline 12 domains to **13 integrated domains**:

| ID | Domain | Scope Summary |
| :--- | :--- | :--- |
| **A** | **Computer Science & Computer Systems** | Number systems, digital logic, CPU/memory/bus architecture, UEFI/BMC/hardware, OS theory, syscalls, concurrency, C & ELF binaries |
| **B** | **Linux Fundamentals & Kernel Internals** | Kernel vs. userspace, shells, FDs/pipes, VFS/inodes, `/proc`/`/sys`/`/dev`, udev, capabilities, PAM/NSS, boot/GRUB/initramfs, systemd, cgroups, namespaces, eBPF |
| **C** | **Linux System Administration & Operations** | Provisioning, PXE/cloud-init, networking interfaces, time sync (Chrony/NTP), user/group lifecycle, SSH, storage/LVM/RAID, packaging, upgrades, hardening |
| **D** | **Network Engineering & Protocol Architecture** | OSI/TCP-IP, Ethernet/ARP, IPv4/IPv6/CIDR/VLSM, DHCP/SLAAC, ICMP/TCP/UDP/sockets, static/policy routing, OSPF/BGP, VLANs/bridging/bonding, MTU, VPNs (WireGuard/OpenVPN/IPsec), packet capture |
| **E** | **Linux Packet Processing & Firewall Engineering** | Netfilter hooks, packet traversal, conntrack, stateful filtering, `iptables` vs. `nftables` language, SNAT/DNAT/masquerade, policy design, multi-network segmentation, management-plane protection |
| **F** | **Core Network & Infrastructure Services** | DNS/BIND9, DHCP/DHCPv6, NTP/Chrony, Syslog, Directory Services (LDAP/OpenLDAP, SSSD, Kerberos), Cryptography & PKI (OpenSSL, X.509, TLS), Mail (SMTP/IMAP, Postfix, Dovecot, Roundcube, SPF/DKIM/DMARC), Web (HTTP/HTTPS, Nginx, HAProxy) |
| **G** | **Automation & Infrastructure as Code** | Bash scripting, regex & text processing (`sed`/`awk`/`jq`), YAML/JSON/TOML, Jinja2 templating, Ansible architecture & idempotency, Terraform/OpenTofu, Secrets Management |
| **H** | **Virtualization, Containers & Orchestration** | Type 1/2 hypervisors, KVM/QEMU/libvirt, OCI containers, namespaces/cgroups/capabilities, Docker/Podman, Kubernetes control plane, networking, storage, scheduling |
| **I** | **Storage & Database Systems** | Block/file/object storage, RAID/LVM/ZFS, NFS/SMB/iSCSI, IOPS/throughput/latency, relational & NoSQL internals, SQL, ACID/transactions, indexing, WAL/replication, backup & recovery |
| **J** | **Security Engineering & Identity Architecture** | CIA triad, threat modeling, least privilege, defense in depth, IAM/OIDC/SAML/SSO, SSH CA, Linux/network hardening, vulnerability/patch management, auditing, incident response |
| **K** | **Observability, Performance & Reliability** | Metrics/logs/traces, Prometheus, Grafana, centralized logging, `perf`/eBPF profiling, USE/RED methods, SLI/SLO/SLA, capacity planning, RCA, HA/failover, DR/BCP (RTO/RPO) |
| **L** | **Distributed Systems & Cloud/Hybrid Infrastructure** | Service discovery, consistency & CAP, consensus (Raft/Paxos), replication, fault tolerance, distributed storage/DBs, caching, message queues, Anycast, Cloud IaaS & hybrid networking |
| **M** | **Version Control, CI/CD & Engineering Operations** *(Expansion Domain)* | Git internals, branching/signing, CI/CD pipelines, artifact registries, IPAM, Architecture Decision Records (ADRs), topology documentation, runbooks, blameless postmortems |
