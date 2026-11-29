# Knowledge Dependency Graph & Subdomain Hierarchy

The **Systems Engineering Academy (SEA)** curriculum is organized as a **Directed Acyclic Graph (DAG)** of knowledge dependencies rather than a flat list of software tools. This ensures learners understand underlying mechanisms before configuring daemons or writing automation.

---

## 0. Pre-Foundation & Beginner Pathway (Stages 0–4 → Stages 5–9)

Before entering **Domains A–M (Stages 5–9)**, absolute beginners progress through **Pre-Foundation & Stages 0–4** in [`foundation/`](../foundation/index.md), which build the exact mental models required by each domain's entry-point subjects:

```mermaid
flowchart TD
    PF["Pre-Foundation: Orientation & Diagnostic Entry"] --> S0["Stage 0: Digital & Computer Literacy"]
    S0 --> S1["Stage 1: Computing Foundations"]
    S1 --> S2["Stage 2: OS & Linux Entry"]
    S2 --> S3["Stage 3: Computational Thinking & Programming"]
    S3 --> S4["Stage 4: Networking Foundations"]

    S0 --> B1_E["B1: Linux Architecture & Shell"]
    S1 --> A1_E["A1: Computer Architecture"]
    S1 --> D1_E["D1: Physical & Ethernet"]
    S1 --> D2_E["D2: IP & Subnetting (Binary)"]
    S1 --> F3_E["F3: Cryptography Foundations"]
    S2 --> A2_E["A2: Operating Systems"]
    S2 --> B1_E
    S2 --> B2_E["B2: Kernel Interfaces & Processes"]
    S2 --> C1_E["C1: Provisioning & Users"]
    S2 --> E2_E["E2: nftables & iptables"]
    S2 --> F5_E["F5: LDAP & Identity"]
    S2 --> G1_E["G1: Bash & Text Processing"]
    S3 --> A3_E["A3: C & ELF"]
    S3 --> F3_E
    S3 --> G1_E
    S3 --> G2_E["G2: Ansible & Config Mgmt"]
    S4 --> C1_E
    S4 --> D1_E
    S4 --> D2_E
    S4 --> E1_E["E1: Netfilter & Conntrack"]
    S4 --> F1_E["F1: DNS & BIND9"]
    S4 --> F7_E["F7: Web, Nginx & HAProxy"]

    A1_E & B1_E & C1_E & D1_E & E1_E & F1_E & G1_E --> Bridge["Stages 5–9: Domains A–M & Configuration Mastery"]
    Bridge --> LKS["Final LKS 2026 Challenge (Capstone)"]
```

---

## 1. Master Cross-Domain Dependency Graph

```mermaid
flowchart TD
    subgraph Foundation["Pre-Foundation & Stages 0–4 (Beginner Pathway)"]
        S0["Stage 0: Digital Literacy"] --> S1["Stage 1: Computing Foundations"]
        S1 --> S2["Stage 2: OS & Linux Entry"]
        S2 --> S3["Stage 3: Computational Thinking & Programming"]
        S3 --> S4["Stage 4: Networking Foundations"]
    end

    S1 --> A1
    S0 --> B1
    S2 --> B1
    S3 --> A3
    S4 --> D1
    S4 --> F1
    S3 --> G1

    A1["A1: Number Systems, Logic & Computer Architecture"] --> A2["A2: Operating System Concepts & Memory/IO"]
    A2 --> A3["A3: C Fundamentals, Compilation & ELF"]
    A2 --> B1["B1: Linux Architecture, Shell & File Descriptors"]
    A3 --> B2["B2: Processes, Signals, Syscalls & VFS"]
    B1 --> B2
    B2 --> B3["B3: Permissions, Capabilities, PAM & NSS"]
    B2 --> B4["B4: Boot Process, systemd, cgroups & Namespaces"]

    B3 --> C1["C1: Linux Provisioning, Users & Packaging"]
    B4 --> C1
    C1 --> C2["C2: Storage Admin, LVM, RAID & Filesystems"]
    C1 --> M1["M1: Git Internals & Documentation Practices"]

    A1 --> D1["D1: OSI/TCP-IP, Ethernet, ARP & Switching"]
    D1 --> D2["D2: IPv4/IPv6, CIDR, Subnetting & DHCP/SLAAC"]
    D2 --> D3["D3: TCP/UDP, Sockets & Packet Analysis"]
    B4 --> D4["D4: Linux Routing, Policy Routing & Net Namespaces"]
    D3 --> D4
    D4 --> D5["D5: VLANs, Bridging, Bonding, VPNs & OSPF/BGP"]

    D4 --> E1["E1: Netfilter Architecture & Conntrack"]
    E1 --> E2["E2: nftables & iptables Languages"]
    E2 --> E3["E3: NAT, Segmentation & Firewall Architecture"]

    D3 --> F1["F1: DNS Architecture & BIND9"]
    D2 --> F2["F2: DHCP & Time Sync (Chrony/NTP)"]
    A1 --> F3["F3: Cryptographic Foundations"]
    F3 --> F4["F4: PKI, X.509, OpenSSL & TLS"]

    B3 --> F5["F5: Directory Services (LDAP/OpenLDAP, SSSD, Kerberos)"]
    F4 --> F5
    F1 --> F6["F6: Mail Infrastructure (SMTP/IMAP, Postfix, Dovecot, Roundcube)"]
    F4 --> F6
    F5 --> F6
    F1 --> F7["F7: Web & Load Balancing (HTTP/HTTPS, Nginx, HAProxy)"]
    F4 --> F7

    C1 --> G1["G1: Shell Scripting, Regex & Text Processing"]
    M1 --> G1
    G1 --> G2["G2: Idempotency, Ansible & Config Management"]
    E3 --> G2
    F7 --> G2
    G2 --> G3["G3: Terraform/OpenTofu, Secrets & CI/CD Pipelines"]

    B4 --> H1["H1: Hypervisors, KVM/QEMU & libvirt"]
    D5 --> H1
    B4 --> H2["H2: OCI Containers, Podman & Docker"]
    H2 --> H3["H3: Kubernetes Architecture & Operations"]

    C2 --> I1["I1: Storage Protocols (NFS, SMB, iSCSI) & ZFS"]
    I1 --> I2["I2: Relational/NoSQL Databases, ACID, Replication & Backup"]

    E3 --> J1["J1: Threat Modeling, Hardening & Defense in Depth"]
    F4 --> J1
    F5 --> J2["J2: Identity Federation (OIDC/SAML), SSH CA & Incident Response"]

    B4 --> K1["K1: Observability (Metrics, Logs, Traces, Prometheus/Grafana)"]
    I2 --> K2["K2: Performance Profiling (eBPF/perf), SLOs, HA & DR/BCP"]
    K1 --> K2

    H3 --> L1["L1: Distributed Systems, Consensus & Fault Tolerance"]
    K2 --> L1
    L1 --> L2["L2: Cloud IaaS, Hybrid Networking & Anycast Architecture"]
```

---

## 2. Focused Sub-Graphs

### 2.1 Security & Trust Chain
```mermaid
flowchart LR
    CS["Binary & Entropy"] --> Crypto["Symmetric, Asymmetric & Hashing"]
    Crypto --> PKI["PKI & Certificate Authorities"]
    PKI --> X509["X.509 Extensions & Validation"]
    X509 --> TLS["TLS Handshake & Cipher Suites"]
    TLS --> SecServices["HTTPS / SMTPS / IMAPS / LDAPS / DNSSEC / DoT"]
```

### 2.2 Linux Packet & Firewall Chain
```mermaid
flowchart LR
    NIC["NIC, Drivers & Ring Buffers"] --> L2["Ethernet, MAC, ARP & VLANs"]
    L2 --> L3["IPv4/IPv6 & Routing Tables"]
    L3 --> NF["Netfilter Hooks & Conntrack"]
    NF --> Rules["nftables / iptables Policy"]
    Rules --> Seg["Multi-Zone NAT & Segmentation"]
```

---

## 3. Detailed Subdomain Hierarchy (Essential vs. Supporting)

Each subdomain is tagged as **Core (Essential)**—required for every Systems Engineer—or **Supporting (Contextual)**—deepens architectural understanding and debugging capability.

### Domain A: Computer Science & Computer Systems
- **A1. Foundations**: Number systems (binary/hex), Boolean algebra, logic gates *(Supporting)*; CPU architecture, registers, memory hierarchy, virtual memory, interrupts, DMA, buses, UEFI/BIOS/BMC/NUMA *(Core)*.
- **A2. Operating System Concepts**: Kernel vs. userspace, syscalls, processes/threads, scheduling, concurrency, synchronization, deadlocks, memory management, filesystems *(Core)*.
- **A3. Systems Programming Foundations**: Data structures & algorithms for systems *(Supporting)*; C fundamentals, compilation/linking, ELF binaries, static/dynamic libraries (`ldd`, `objdump`, `strace`) *(Core)*.

### Domain B: Linux Fundamentals & Kernel Internals
- **B1. Shell & Execution Environment**: Linux philosophy, distributions, GNU coreutils, Bash parsing, environment variables, exit codes *(Core)*.
- **B2. Kernel Interfaces & Processes**: Processes, signals, file descriptors, pipes/redirection, VFS, inodes, hard/symbolic links, mounting, `/proc`, `/sys`, `/dev`, udev, kernel modules *(Core)*.
- **B3. Access Control & Identity Plumbing**: UID/GID, supplementary groups, POSIX ACLs, Linux capabilities, SUID/SGID, PAM, NSS, `sudo` *(Core)*.
- **B4. Boot, Init & Isolation**: GRUB2, initramfs, `systemd` (units, targets, dependencies, sockets, timers, `journald`), resource limits, cgroups v2, Linux namespaces, `sysctl` kernel tuning, eBPF overview *(Core)*.

### Domain C: Linux System Administration & Operations
- **C1. Provisioning & Lifecycle**: Hostname, timezone, `chrony`/NTP, static & DHCP interface config, resolver config, user/group lifecycle, password policy, SSH administration, package management (`apt`/`dpkg` vs. `dnf`/`rpm`), upgrades *(Core)*.
- **C2. Storage & Recovery**: Partitioning (MBR/GPT), LVM2, software RAID (`mdadm`), filesystem maintenance (`ext4`, `xfs`, `btrfs`), mounts/fstab, swap, backup/recovery, resource monitoring *(Core)*.

### Domain D: Network Engineering & Protocol Architecture
- **D1. Physical & Link Layer**: OSI vs. TCP/IP, Ethernet framing, MAC addressing, ARP/NDP, switching, STP concepts, MTU & jumbo frames *(Core)*.
- **D2. Network Layer & Addressing**: IPv4, IPv6, CIDR, subnetting, VLSM, DHCP, SLAAC, ICMP/ICMPv6 *(Core)*.
- **D3. Transport & Diagnostics**: TCP state machine, UDP, ports, sockets (`ss`), `tcpdump`, Wireshark, systematic packet analysis *(Core)*.
- **D4. Linux Routing**: Routing tables, default gateways, policy-based routing (`ip rule`), route metrics, network namespaces *(Core)*.
- **D5. Advanced Networking & VPNs**: VLANs (802.1Q), Linux bridges, bonding/LACP, tunnels (GRE/VXLAN), WireGuard, OpenVPN, IPsec *(Core)*; OSPF & BGP dynamic routing *(Supporting → Core for Network/Cloud tracks)*.

### Domain E: Linux Packet Processing & Firewall Engineering
- **E1. Kernel Packet Flow**: Netfilter hooks (`PREROUTING`, `INPUT`, `FORWARD`, `OUTPUT`, `POSTROUTING`), conntrack states (`NEW`, `ESTABLISHED`, `RELATED`, `INVALID`) *(Core)*.
- **E2. Firewall Languages**: `nftables` (tables, chains, rules, sets, maps, verdicts) and `iptables` legacy/nft-backend *(Core)*.
- **E3. Firewall Architecture**: SNAT, DNAT, masquerading, port forwarding, rate limiting, logging, IPv6 firewalling, multi-zone segmentation, management-plane lock-in prevention *(Core)*.

### Domain F: Core Network & Infrastructure Services
- **F1. DNS & BIND9**: Namespace, recursive vs. authoritative, root/TLD, delegation, glue, zones/transfers, records (`SOA`, `NS`, `A`, `AAAA`, `PTR`, `MX`, `CNAME`, `TXT`, `SRV`), caching/TTL, split-horizon views, ACLs, DNSSEC, `named.conf` grammar *(Core)*.
- **F2. DHCP & Time**: DORA, pools, reservations, relay agents, DHCPv6, NTP/Chrony stratum & drift *(Core)*.
- **F3. Cryptography**: Entropy, symmetric/asymmetric crypto, hashes, MACs, digital signatures, RSA/ECC, key exchange *(Core)*.
- **F4. PKI & TLS**: X.509, CSR, extensions (SAN, Basic Constraints, Key Usage, EKU), Root/Intermediate CA, chains, trust stores, CRL/OCSP, OpenSSL, TLS 1.2/1.3 handshake *(Core)*.
- **F5. Directory Services**: LDAP protocol, DIT, DN/RDN, objectClass, schema, LDIF, filters, ACLs, `cn=config`, overlays (`memberof`, `refint`), `syncrepl`, SSSD, Kerberos *(Core)*.
- **F6. Mail Infrastructure**: MUA/MTA/MDA, SMTP/ESMTP/submission, IMAP/POP3, MX routing, Maildir/mbox, virtual users + LDAP, Postfix, Dovecot, Roundcube, optional DB roles, SPF/DKIM/DMARC, anti-spam/malware *(Core)*.
- **F7. Web & Load Balancing**: HTTP/HTTPS, methods, status codes, headers, cookies/sessions, Nginx (server blocks, locations, reverse proxy, FastCGI, caching, rate limiting), HAProxy (frontends, backends, health checks, algorithms, TLS termination) *(Core)*.

### Domain G: Automation & Infrastructure as Code
- **G1. Shell & Text Processing**: Bash scripting, functions, traps, exit codes, regex, `grep`, `sed`, `awk`, `find`, `xargs`, `jq` *(Core)*.
- **G2. Configuration Management**: YAML/JSON/TOML, Jinja2, Ansible (inventory, facts, modules, playbooks, handlers, roles, Vault, idempotency, Molecule/testing) *(Core)*.
- **G3. Declarative IaC & Delivery**: Terraform/OpenTofu state & providers, Secrets management (Vault/SOPS), CI/CD pipelines *(Core for Infrastructure/Cloud tracks)*.

### Domain H: Virtualization, Containers & Orchestration
- **H1. Virtualization**: Type 1/2 hypervisors, KVM/QEMU, `libvirt`, virtual networks/disks, snapshots *(Core)*.
- **H2. Containers**: OCI spec, namespaces/cgroups/capabilities in containers, image layers, registries, Podman/Docker, container networking & volumes *(Core)*.
- **H3. Orchestration**: Kubernetes control plane, Pods, Services, Deployments, ConfigMaps, Secrets, CNI, CSI, scheduling *(Core for Platform/Distributed tracks)*.

### Domain I: Storage & Database Systems
- **I1. Enterprise Storage**: Block/file/object, ZFS, NFS, SMB, iSCSI, IOPS/throughput/latency *(Core)*.
- **I2. Databases**: Relational model, SQL, ACID, transactions, indexes, replication, WAL/binlog backup & point-in-time recovery *(Core)*.

### Domain J: Security Engineering & Identity Architecture
- **J1. Systems & Network Security**: CIA triad, threat modeling, attack surfaces, least privilege, defense in depth, Linux/SSH hardening, vulnerability/patch management, `auditd` *(Core)*.
- **J2. Identity & Incident Response**: OIDC/SAML/OAuth2, SSH Certificate Authorities, security monitoring, IDS, incident response lifecycle *(Core)*.

### Domain K: Observability, Performance & Reliability
- **K1. Observability**: Metrics, logs, traces, Prometheus, Grafana, centralized logging (rsyslog/Loki), alerting *(Core)*.
- **K2. Performance & Reliability**: USE/RED methods, `perf`/`bpftrace`, SLI/SLO/SLA, capacity planning, blameless RCA, HA/failover, DR/BCP (RPO/RTO) *(Core)*.

### Domain L: Distributed Systems & Cloud/Hybrid Infrastructure
- **L1. Distributed Systems**: Service discovery, consistency models, CAP/PACELC, Raft/Paxos consensus, failure models, caching, message queues, event-driven architecture *(Supporting → Core for Senior/Staff)*.
- **L2. Cloud & Hybrid**: VPC/VNet, cloud IAM, hybrid BGP/VPN peering, Anycast, multi-region HA *(Core for Cloud tracks)*.

### Domain M: Version Control, CI/CD & Engineering Operations *(Expansion Domain)*
- **M1. Version Control & Documentation**: Git internals (objects, trees, refs), branching/signing, Architecture Decision Records (ADRs), IPAM, topology diagrams, runbooks *(Core)*.

---

## 4. Parallel Learning Tracks

Once **Stage 1–2 (Domains A, B, C)** are underway, learners can pursue parallel tracks without artificial bottlenecks:
- **Track 1 (Network & Firewall)**: `D1–D5` → `E1–E3` (can run in parallel with `C2` and `F3–F4`).
- **Track 2 (Crypto & Trust)**: `F3` → `F4` (depends only on `A1` and basic CLI; can run in parallel with `D1–D3`).
- **Track 3 (Automation & Git)**: `M1` → `G1` (can begin right after `B1`/`C1`, before `G2` waits on services).
- **Track 4 (Storage & DBs)**: `C2` → `I1` → `I2` (can run in parallel with `F1–F7`).

---

## 5. Benchmark Mapping: LKS 2026 (Module A: Linux Environment)

The **LKS 2026 Module A** scenario is mapped as a **Level 3–4 Integration Milestone**, not a curriculum boundary:

| LKS 2026 Component | Required SEA Subjects | Missing Prerequisites Often Skipped in Cramming | Beyond-LKS Extensions in SEA |
| :--- | :--- | :--- | :--- |
| Static IP, Routing, NAT, Firewall | `D1–D4`, `E1–E3` | Netfilter hook traversal, conntrack states, policy routing, `nftables` grammar | BGP/OSPF, IPv6 firewalling, Anycast |
| BIND9 (DNS) | `F1`, `D3` | Delegation, glue records, zone transfer mechanics, split-horizon views | DNSSEC, DoT/DoH, Anycast DNS HA |
| OpenLDAP | `F5`, `B3`, `F4` | DIT/schema theory, `cn=config` LDIF, PAM/NSS/SSSD integration | `syncrepl` multi-provider, Kerberos |
| OpenSSL CA & TLS | `F3`, `F4` | Entropy, X.509 extensions (SAN/EKU), chain validation, CRL/OCSP | Automated ACME/step-ca, HSMs |
| Postfix + Dovecot + Roundcube | `F6`, `F1`, `F4`, `F5` | SMTP vs. submission, Maildir, virtual user mapping, SPF/DKIM/DMARC | Rspamd, Dovecot replication, DMARC reporting |
| Nginx + HAProxy | `F7`, `F4`, `D3` | HTTP state/headers, FastCGI, health checks, TLS termination | Rate limiting, HTTP/3, Keepalived VRRP |
| OpenVPN | `D5`, `F4`, `E3` | TUN vs. TAP, PKI-based client auth, route pushing, NAT traversal | WireGuard, IPsec IKEv2 |
| Ansible | `G1`, `G2`, `M1` | Idempotency theory, SSH multiplexing, Jinja2, Vault, handlers | Molecule testing, Terraform, CI/CD |
