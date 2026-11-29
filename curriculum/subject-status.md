# Subject Status & Quality Assurance Tracker

This tracker records the authoring, technical review, and practical validation status of every module in **Systems Engineering Academy (SEA)**.

Lifecycle: `Planned` → `Researching` → `Drafting` → `Under Technical Review` → `Under Practical Validation` → `Complete`

> **Note on Practical Validation**: Full multi-VM lab execution (KVM/libvirt/BIND9/OpenLDAP/Postfix) requires a local virtualization host with root privileges and is documented for learner execution. Modules verified structurally and technically via primary documentation are marked `Under Technical Review` or `Complete` (for static/conceptual checks) accordingly.

---

## Domain Subjects (Domains A–M)

| ID | Domain | Subject Module | 16-Section Standard | Status |
| :--- | :--- | :--- | :--- | :--- |
| **A1** | Computer Science | [Computer Architecture & Hardware](../subjects/computer-science/a1-computer-architecture.md) | Verified | Complete (Static/Technical) |
| **A2** | Computer Science | [Operating Systems](../subjects/computer-science/a2-operating-systems.md) | Verified | Complete (Static/Technical) |
| **A3** | Computer Science | [C, Compilation & ELF](../subjects/computer-science/a3-c-and-elf.md) | Verified | Complete (Static/Technical) |
| **B1** | Linux Internals | [Linux Architecture & Shell](../subjects/linux-fundamentals/b1-linux-architecture-and-shell.md) | Verified | Under Practical Validation |
| **B2** | Linux Internals | [Kernel Interfaces & Processes](../subjects/linux-fundamentals/b2-kernel-interfaces-and-processes.md) | Verified | Under Practical Validation |
| **B3** | Linux Internals | [Permissions, Capabilities & Identity](../subjects/linux-fundamentals/b3-permissions-capabilities-identity.md) | Verified | Under Practical Validation |
| **B4** | Linux Internals | [Boot, systemd & Isolation](../subjects/linux-fundamentals/b4-boot-systemd-isolation.md) | Verified | Under Practical Validation |
| **C1** | Linux Admin | [Provisioning, Users & Networking](../subjects/linux-administration/c1-provisioning-users-networking.md) | Verified | Under Practical Validation |
| **C2** | Linux Admin | [Storage, Backup & Performance](../subjects/linux-administration/c2-storage-backup-performance.md) | Verified | Under Practical Validation |
| **D1** | Networking | [Physical, Link & Ethernet](../subjects/networking/d1-physical-link-ethernet.md) | Verified | Under Practical Validation |
| **D2** | Networking | [IP Addressing & Subnetting](../subjects/networking/d2-ip-addressing-subnetting.md) | Verified | Under Practical Validation |
| **D3** | Networking | [Transport, Sockets & Analysis](../subjects/networking/d3-transport-sockets-analysis.md) | Verified | Under Practical Validation |
| **D4** | Networking | [Routing & Network Namespaces](../subjects/networking/d4-routing-and-namespaces.md) | Verified | Under Practical Validation |
| **D5** | Networking | [VLANs, VPNs & Dynamic Routing](../subjects/networking/d5-vlans-vpns-dynamic-routing.md) | Verified | Under Practical Validation |
| **E1** | Firewall | [Netfilter & Conntrack](../subjects/firewall/e1-netfilter-and-conntrack.md) | Verified | Under Practical Validation |
| **E2** | Firewall | [nftables & iptables](../subjects/firewall/e2-nftables-and-iptables.md) | Verified | Under Practical Validation |
| **E3** | Firewall | [NAT, Segmentation & Architecture](../subjects/firewall/e3-nat-segmentation-architecture.md) | Verified | Under Practical Validation |
| **F1** | Core Services | [DNS & BIND9](../subjects/dns/f1-dns-and-bind9.md) | Verified | Under Practical Validation |
| **F2** | Core Services | [DHCP & Time Synchronization](../subjects/dhcp/f2-dhcp-and-time-sync.md) | Verified | Under Practical Validation |
| **F3** | Core Services | [Cryptography Foundations](../subjects/cryptography-pki/f3-cryptography-foundations.md) | Verified | Complete (Static/Technical) |
| **F4** | Core Services | [PKI, X.509 & TLS](../subjects/cryptography-pki/f4-pki-x509-tls.md) | Verified | Under Practical Validation |
| **F5** | Core Services | [LDAP, OpenLDAP & Identity](../subjects/ldap/f5-ldap-openldap-identity.md) | Verified | Under Practical Validation |
| **F6** | Core Services | [Mail Infrastructure](../subjects/mail/f6-mail-infrastructure.md) | Verified | Under Practical Validation |
| **F7** | Core Services | [Web, Nginx & HAProxy](../subjects/web/f7-web-nginx-haproxy.md) | Verified | Under Practical Validation |
| **G1** | Automation | [Bash & Text Processing](../subjects/automation/g1-bash-and-text-processing.md) | Verified | Under Practical Validation |
| **G2** | Automation | [Ansible & Config Management](../subjects/automation/g2-ansible-and-config-mgmt.md) | Verified | Under Practical Validation |
| **G3** | Automation | [IaC, Terraform & Secrets](../subjects/automation/g3-iac-terraform-and-secrets.md) | Verified | Under Practical Validation |
| **H1** | Virtualization | [KVM, QEMU & libvirt](../subjects/virtualization/h1-virtualization-kvm-libvirt.md) | Verified | Under Practical Validation |
| **H2** | Virtualization | [OCI Containers, Podman & Docker](../subjects/virtualization/h2-containers-oci-docker-podman.md) | Verified | Under Practical Validation |
| **H3** | Virtualization | [Kubernetes Foundations](../subjects/virtualization/h3-kubernetes-foundations.md) | Verified | Under Practical Validation |
| **I1** | Storage & DBs | [Enterprise Storage](../subjects/storage-databases/i1-enterprise-storage.md) | Verified | Under Practical Validation |
| **I2** | Storage & DBs | [Database Systems](../subjects/storage-databases/i2-database-systems.md) | Verified | Under Practical Validation |
| **J1** | Security | [Security Architecture & Hardening](../subjects/security/j1-security-architecture-hardening.md) | Verified | Under Practical Validation |
| **J2** | Security | [Auditing, IDS & Incident Response](../subjects/security/j2-auditing-ids-incident-response.md) | Verified | Under Practical Validation |
| **K1** | Observability | [Observability, Prometheus & Grafana](../subjects/monitoring-reliability/k1-observability-prometheus-grafana.md) | Verified | Under Practical Validation |
| **K2** | Observability | [Performance, SRE & Disaster Recovery](../subjects/monitoring-reliability/k2-performance-sre-disaster-recovery.md) | Verified | Under Practical Validation |
| **L1** | Distributed | [Distributed Systems & Consensus](../subjects/distributed-systems/l1-distributed-systems-consensus.md) | Verified | Complete (Static/Technical) |
| **L2** | Distributed | [Cloud & Hybrid Infrastructure](../subjects/distributed-systems/l2-cloud-and-hybrid-infrastructure.md) | Verified | Complete (Static/Technical) |
| **M1** | Engineering Ops | [Git, CI/CD & Engineering Ops](../subjects/engineering-operations/m1-git-cicd-and-engineering-ops.md) | Verified | Complete (Static/Technical) |
