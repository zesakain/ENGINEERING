# LKS 2026: Linear Engineering Learning Path

**From Bare Infrastructure to a Fully Operational Enterprise Network**

This curriculum is engineered around **LKS 2026 Modul A (Linux Environment) Test Project (v1.1, 05.04.26)**, using **Debian 12 (Bookworm)** as the primary laboratory operating system alongside **RHEL 9 (AlmaLinux / Rocky Linux 9)** architectural parity notes. It transforms a multi-VM competition specification into a rigorous, systems-first engineering progression.

---

## 1. Learning Philosophy

Systems engineering cannot be learned by copying configuration snippets or running opaque setup scripts. Every service in an enterprise network depends on kernel primitives, name resolution, routing, packet filtering, and cryptographic trust below it.

This learning path enforces four non-negotiable rules:

1. **Strict Linear Progression**: Milestones **M00 through M17** are ordered by hard technical dependencies. Do not configure HAProxy before Nginx backends are verified; do not configure Roundcube before Postfix, Dovecot, DNS, LDAP, and PKI are proven operational.
2. **No Shortcuts**: Every daemon is installed, configured, and validated manually before any automation (Ansible) is introduced in M13.
3. **Explain Everything**: Every command is analyzed across its binary identity, syntax, kernel/filesystem side effects, exit codes, and failure modes. Every configuration file is treated as a formal language.
4. **The 9-Stage Engineering Loop**: Every milestone follows the same disciplined cycle:

```
Understand ──▶ Inspect ──▶ Implement ──▶ Observe ──▶ Verify
    ▲                                                  │
    │                                                  ▼
  Assess ◀──── Explain ◀──── Troubleshoot ◀──────── Break
```

- **Understand**: Study the protocol, RFC/standard, kernel interaction, and architectural role.
- **Inspect**: Examine the baseline OS state (`ip`, `ss`, `systemctl`, `/etc/`, `journalctl`) before touching anything.
- **Implement**: Build the service manually from primary documentation.
- **Observe**: Watch logs, sockets, and packet captures (`tcpdump`, `ss -tulpn`, `journalctl -f`) during live operation.
- **Verify**: Run deterministic protocol-level probes (`dig`, `openssl s_client`, `ldapsearch`, `curl`, `swaks`) against acceptance criteria.
- **Break**: Inject realistic faults (wrong subnet mask, dropped `nftables` rule, mismatched SAN, broken LDAP ACL).
- **Troubleshoot**: Isolate root causes using the 10-step bottom-up/top-down diagnostic method.
- **Explain**: Articulate *why* the system behaves as it does without referring to notes.
- **Assess**: Pass the milestone's practical and conceptual verification checks.

---

## 2. Complete 6-VM Network Topology

The lab runs on **Proxmox VE** (Type 1 KVM/QEMU hypervisor) with isolated Linux bridges separating the Management (`MGMT`), Internal (`INT`), Demilitarized Zone (`DMZ`), and simulated External (`WAN`) security zones, plus an OpenVPN `TUN` overlay (`10.0.10.0/24`).

```mermaid
flowchart TB
    subgraph WAN_ZONE["WAN Zone — vmbr2 / NET-WAN (200.200.200.0/24)"]
        EXT["Simulated WAN / Host GW (200.200.200.1)"]
        CLIENT["client (200.200.200.100)<br/>Workstation (boaz / sudo)<br/>OpenVPN Client | CA Trust"]
    end

    subgraph VPN_ZONE["OpenVPN Overlay — tun0 (10.0.10.0/24)"]
        VPN["Remote VPN Clients (boaz)"]
    end

    subgraph MGMT_ZONE["MGMT Zone — vmbr1 / INT-MGMT (172.20.0.0/24) [Out-of-Band Only]"]
        PVE["Proxmox VE Host (172.20.0.1)<br/>Uplink: vmbr0 (enp1s0: 192.168.100.22/24, GW 192.168.100.1)"]
    end

    FW["fw (Router / nftables / OpenVPN)<br/>WAN: 200.200.200.254 | INT: 10.0.1.254<br/>DMZ: 10.0.2.254 | MGMT: 172.20.0.12"]

    subgraph INT_ZONE["INT Zone — vmbr3 / NET-INT (10.0.1.0/24)"]
        INTMAIL["int-mail (10.0.1.10)<br/>BIND9 | OpenLDAP | CA<br/>Postfix | Dovecot | Roundcube"]
    end

    subgraph DMZ_ZONE["DMZ Zone — vmbr4 / NET-DMZ (10.0.2.0/24)"]
        WEBLB["web-lb (10.0.2.10)<br/>HAProxy (80->443 TLS, via-proxy)"]
        WEB01["web-01 (10.0.2.11)<br/>Nginx (:8080)"]
        WEB02["web-02 (10.0.2.12)<br/>Nginx (:8080) | ansible target"]
    end

    EXT <-->|"vmbr2"| FW
    CLIENT <-->|"vmbr2"| FW
    VPN -.->|"UDP 1194"| FW
    FW <-->|"vmbr3"| INTMAIL
    FW <-->|"vmbr4"| WEBLB
    WEBLB <-->|"HTTP :8080"| WEB01
    WEBLB <-->|"HTTP :8080"| WEB02
    PVE ---|"vmbr1 (MGMT .12)"| FW
    PVE ---|"vmbr1 (MGMT .11)"| INTMAIL
    PVE ---|"vmbr1 (MGMT .13)"| WEBLB
    PVE ---|"vmbr1 (MGMT .14)"| WEB01
    PVE ---|"vmbr1 (MGMT .15)"| WEB02
    PVE ---|"vmbr1 (MGMT .16)"| CLIENT
```

---

## 3. Milestone Dependency Graph

Every milestone unlocks only when its upstream dependencies are verified.

```mermaid
flowchart LR
    M00["M00: Proxmox & Virtual Infra"] --> M01["M01: Linux Foundation"]
    M01 --> M02["M02: Network Fundamentals"]
    M02 --> M03["M03: Topology & Routing"]
    M03 --> M04["M04: DNS & BIND9"]
    M01 --> M05["M05: LDAP & Identity"]
    M01 --> M06["M06: PKI & OpenSSL"]
    M02 --> M07["M07: Nginx Backend (:8080)"]
    M06 --> M08["M08: HAProxy TLS & LB"]
    M07 --> M08
    M03 --> M09["M09: Firewall & nftables"]
    M08 --> M09
    M04 --> M09
    M06 --> M10["M10: OpenVPN (UDP 1194)"]
    M09 --> M10
    M04 --> M11["M11: Mail & Postfix (:587)"]
    M05 --> M11
    M06 --> M11
    M05 --> M12["M12: Dovecot IMAPS (:993)"]
    M06 --> M12
    M11 --> M12
    M12 --> M13["M13: Roundcube Webmail"]
    M01 --> M14["M14: Ansible Automation"]
    M07 --> M14
    M09 --> M15["M15: Client Integration"]
    M10 --> M15
    M13 --> M15
    M14 --> M16["M16: Full Integration"]
    M15 --> M16
    M16 --> M17["M17: Failure Engineering"]
```

---

## 4. Estimated Study Duration & Competency Mapping

| Milestone | Title | Est. Hours | Primary Host(s) | Core Technologies | Target Competency |
| :--- | :--- | :---: | :--- | :--- | :--- |
| **M00** | Proxmox & Virtual Infrastructure | 3 h | Proxmox Host | KVM/QEMU, `vmbr0`–`vmbr4`, `virtio`, `qcow2` | Level 2 (Foundational) |
| **M01** | Linux Systems Foundation | 2 h | All 6 VMs | `systemd`, permissions, `apt`, Bash, `sshd`, `journald` | Level 2 (Foundational) |
| **M02** | Network Fundamentals | 3 h | All 6 VMs | Ethernet, IPv4, CIDR, ARP, TCP/UDP, `ip`, `ss`, `tcpdump` | Level 3 (Operational) |
| **M03** | Topology & Routing | 2 h | `fw`, all VMs | Multi-homed routing, `ip_forward`, MGMT vs data plane | Level 3 (Operational) |
| **M04** | DNS & BIND9 | 4 h | `int-mail` | BIND9 (`named`), forward/reverse zones, `dig` | Level 4 (Engineering) |
| **M05** | LDAP & Identity Management | 4 h | `int-mail` | OpenLDAP (`slapd`), LDIF, OUs, `boaz`, `budi`, `svc-mail` | Level 4 (Engineering) |
| **M06** | PKI & OpenSSL | 3 h | `int-mail` (CA), all | OpenSSL, X.509v3, SANs, `/opt/grading/ca/` | Level 4 (Engineering) |
| **M07** | Web Server with Nginx | 2 h | `web-01`, `web-02` | Nginx (`:8080`), virtual hosts, logs | Level 3 (Operational) |
| **M08** | Reverse Proxy & Load Balancing | 3 h | `web-lb` | HAProxy, HTTP->HTTPS, TLS termination, `via-proxy` | Level 4 (Engineering) |
| **M09** | Firewall & nftables | 4 h | `fw` | `nftables`, stateful CT, masquerade, DNAT, TCP `9000` | Level 4 (Engineering) |
| **M10** | OpenVPN | 4 h | `fw` | OpenVPN (`UDP 1194`, `TUN 10.0.10.0/24`, `boaz`, route push) | Level 4 (Engineering) |
| **M11** | Mail Architecture & Postfix | 4 h | `int-mail` | Postfix, Maildir, TCP `587`, STARTTLS, LDAP group `mail` | Level 4 (Engineering) |
| **M12** | IMAP, Dovecot & LDAP Integration | 3 h | `int-mail` | Dovecot, IMAPS `993`, `uid`/`mail` LDAP auth, LMTP | Level 4 (Engineering) |
| **M13** | Roundcube Webmail | 3 h | `int-mail` | Roundcube, PHP-FPM, `https://int-mail.nusantara.id` | Level 3 (Operational) |
| **M14** | Ansible Automation | 3 h | `int-mail`, `web-02` | Ansible (`/opt/ansible/`, `01-users.yaml`, `02-web.yaml`) | Level 4 (Engineering) |
| **M15** | Client Configuration & Integration | 2 h | `client` | `boaz` `sudo`, CA trust store, OpenVPN client | Level 3 (Operational) |
| **M16** | Full Infrastructure Integration | 3 h | All 6 VMs | 25-point E2E verification, service dependency map | Level 4 (Engineering) |
| **M17** | Failure Engineering & Final Assessment | 5 h | All 6 VMs | 21 failure scenarios, 9-part RCA, full LKS simulation | Level 5 (Mastery) |
| **Total** | | **57 h** | | | |

---

## 5. Milestone Progress Status Legend

Because this curriculum is published as static Markdown documentation, **no automatic progress persistence is claimed or implemented**. Learners should maintain a local checklist or engineering logbook using the following status definitions:

| Status | Meaning | Exit Gate |
| :--- | :--- | :--- |
| `Not Started` | Milestone has not been opened. | — |
| `Learning` | Reading architecture, RFCs, CLI, and config grammar. | Can explain the mechanism before typing commands. |
| `Lab In Progress` | Building the service manually on the target VM(s). | Service starts cleanly without errors. |
| `Verified` | All protocol-level verification commands pass. | Outputs match `requirement-traceability.md` criteria. |
| `Mastered` | Deliberate fault injection completed and diagnosed unaided. | Can rebuild, verify, and troubleshoot under time pressure. |

---

## 6. Curriculum Navigation

### Core Pathway Documents
- [Proxmox VE Lab Architecture & Topology](proxmox-lab.md) — Hypervisor, bridges (`vmbr0`–`vmbr4`), packet paths, 6-VM specs, deployment modes, and resource planning.
- [Requirement Traceability Matrix](requirement-traceability.md) — Complete mapping of LKS 2026 Modul A (Pages 2–12) requirements, verification commands, and Specification Notes.
- [Verified References](references.md) — Official documentation, RFCs, Debian 12 man-pages, and upstream manuals.

### Milestones (M00–M17)
- [M00: Proxmox & Virtual Infrastructure](milestones/m00-proxmox-virtual-infra.md)
- [M01: Linux Systems Foundation](milestones/m01-linux-foundation.md)
- [M02: Network Fundamentals](milestones/m02-network-fundamentals.md)
- [M03: Topology & Routing](milestones/m03-topology-and-routing.md)
- [M04: DNS & BIND9](milestones/m04-dns-bind9.md)
- [M05: LDAP & Identity Management](milestones/m05-ldap-identity.md)
- [M06: PKI & OpenSSL](milestones/m06-pki-openssl.md)
- [M07: Web Server with Nginx](milestones/m07-nginx-backend.md)
- [M08: Reverse Proxy & Load Balancing](milestones/m08-haproxy-load-balancer.md)
- [M09: Firewall & nftables](milestones/m09-firewall-nftables.md)
- [M10: OpenVPN](milestones/m10-openvpn.md)
- [M11: Mail Architecture & Postfix](milestones/m11-postfix-mail.md)
- [M12: IMAP, Dovecot & LDAP Integration](milestones/m12-dovecot-imap-ldap.md)
- [M13: Roundcube Webmail](milestones/m13-roundcube-webmail.md)
- [M14: Ansible Automation](milestones/m14-ansible-automation.md)
- [M15: Client Configuration & Integration Testing](milestones/m15-client-integration.md)
- [M16: Full Infrastructure Integration](milestones/m16-full-integration.md)
- [M17: Failure Engineering & Final Assessment](milestones/m17-failure-engineering.md)

### Direct Jump Links
- [Troubleshooting Index & 10-Step Diagnostic Method](troubleshooting-index.md)
- [Final Assessment & Grading Rubric](final-assessment.md)
