# Final Capstone: Independent Systems Engineering & LKS 2026 Module A Benchmark

**Stage**: Graduation / Benchmark Integration Assessment  
**Prerequisites**: All Curriculum Subjects (`A1`–`L2`) & Projects 01–08  
**Target Competency Levels**: Level 5 (Architecting, Defending, & Recovering Complex Systems Under Ambiguity)

---

## 1. Requirements

### 1.1 Incomplete Client Brief (Intentional Ambiguity)
You are hired as the Lead Systems Engineer for **Nusantara FinTech Labs**, which is migrating from an ad-hoc single-server setup to a segmented, automated, observable, and highly available Linux infrastructure. The stakeholder brief states only:

> *"We need a secure multi-tier environment for ~120 corporate users and a public web portal (`portal.nusantara.local` / `portal.nusantara.example`), internal directory login across all servers, internal mail for system alerts and staff (`@nusantara.example`), automated provisioning, centralized monitoring/backups, and no single point of failure on the web tier. Budget limits us to a `/23` private block (`172.16.10.0/23`)."*

### 1.2 Mandatory Engineering Deliverables
1. **Requirements Clarification & Gap Analysis**: Identify every underspecified requirement (TLS trust model, RTO/RPO targets, DNS split-horizon, mail anti-spoofing, backup retention) and document explicit assumptions.
2. **Architecture Decision Records (ADRs)**: Write at least **3 formal ADRs** (e.g., *ADR-001: Choice of Firewall & Segmentation Model*, *ADR-002: Internal PKI Trust Hierarchy*, *ADR-003: HA Load Balancing & Database Replication Strategy*) with Context, Considered Options, Decision, and Trade-offs.
3. **Topology & VLSM IPAM Design**: Partition `172.16.10.0/23` into non-overlapping VLANs (`MGMT`, `CORP`, `DMZ`, `DATA`, `VPN`, `RESERVED`).
4. **Full Automated + Verified Build (LKS 2026 Module A Benchmark Scope)**:
   - Edge Linux Router/Firewall (`nftables` SNAT/DNAT + inter-VLAN segmentation + WireGuard VPN)
   - Two-tier OpenSSL PKI + BIND9 split-horizon DNS (with forward/reverse zones and subdomain delegation)
   - OpenLDAP (LDAPS) + SSSD across all Linux hosts
   - Postfix + Dovecot + Roundcube (LDAPS auth, STARTTLS/IMAPS, SPF/DKIM/DMARC)
   - HAProxy (Keepalived VRRP VIP, TLS termination, rate limiting) + 2x Nginx/PHP-FPM backends + PostgreSQL streaming replication
   - Idempotent Ansible + OpenTofu provisioning + `auditd` + `rsyslog` mTLS + Prometheus/Grafana/Alertmanager + verified `restic`/`borg` backups.
5. **Live Fault-Injection Recovery**: Diagnose and remediate **5 injected cross-layer faults** within a 90-minute benchmark window without disabling security controls.
6. **Oral & Written Architectural Defense**: Defend packet flows, failure domains, and ADR trade-offs before an engineering review panel.

### 1.3 Non-Functional Requirements
- **NFR-1 (Reproducibility)**: Full stack rebuildable via `tofu apply` + `ansible-playbook site.yml` with `changed=0` on second run.
- **NFR-2 (Zero Fragile Hacks)**: Disabling `nftables`, `SELinux`/`AppArmor`, or TLS verification (`-k` / `tls_reqcert=never`) results in immediate assessment failure.

---

## 2. Constraints

- **Address Space**: Strictly `172.16.10.0/23` (`172.16.10.0` – `172.16.11.255`, 510 usable host addresses across all segments).
- **Time Budget (LKS 2026 Module A Simulation)**:
  - Phase 1 (Design, IPAM, & ADRs): 90 minutes
  - Phase 2 (Core Build & Automation): 4 hours
  - Phase 3 (Fault Injection & Defense): 90 minutes
- **OS Heterogeneity**: Fleet must include at least one Debian/Ubuntu node and one RHEL-family (Rocky/AlmaLinux) node managed by the same Ansible codebase.

---

## 3. Architecture

```mermaid
flowchart TB
    EXT["External / Internet"] -->|HTTPS :443 / SMTP :25 / WG :51820| GW["gw-edge-01<br/>Linux Router + nftables + WireGuard"]

    subgraph DMZ["VLAN 30: DMZ"]
        VIP["VIP (Keepalived)"] --- LB1["lb-01 (HAProxy)"]
        VIP --- LB2["lb-02 (HAProxy)"]
        LB1 & LB2 --> WEB1["web-01 (Nginx+PHP)"]
        LB1 & LB2 --> WEB2["web-02 (Nginx+PHP)"]
        MAIL["mail-01 (Postfix+Dovecot+DKIM+Roundcube)"]
    end

    subgraph MGMT["VLAN 10: MGMT"]
        NS1["ns1 / ns2 (BIND9 Split-Horizon)"]
        LDAP["ldap1 / ldap2 (OpenLDAP syncrepl)"]
        OBS["obs-01 (Prometheus+Grafana+rsyslog+restic)"]
    end

    subgraph DATA["VLAN 40: DATA"]
        DB1["db-01 (PostgreSQL Primary)"] -->|WAL Stream| DB2["db-02 (Standby)"]
    end

    GW --> DMZ
    GW --> MGMT
    DMZ -->|Restricted Ports Only| DATA
    DMZ -->|DNS :53 / LDAPS :636| MGMT
    DMZ & DATA & MGMT -->|mTLS :6514 / Metrics :9100| OBS
```

---

## 4. Dependency Analysis

| Layer | Critical Path Dependencies | Blast Radius if Failed |
| :--- | :--- | :--- |
| **L1/L2/L3 (`gw-edge-01`)** | 802.1Q VLANs, `ip_forward=1`, `nftables` | Total inter-VLAN & WAN outage |
| **Time & Naming (`chrony` + `BIND9`)** | Upstream NTP, split-horizon views, TSIG | TLS cert errors, SSSD/Mail lookup failures |
| **Trust & Identity (`PKI` + `OpenLDAP`)** | Offline Root -> Intermediate CA, LDAPS `syncrepl` | SSH/Mail/Web auth failures |
| **Data & Edge (`PostgreSQL` + `Keepalived`)** | WAL streaming slot, VRRP proto `112` | Application read/write outage |
| **Control Plane (`Ansible` + `obs-01`)** | `vault.yml`, `rsyslog` mTLS, `restic` | Loss of automation, visibility, and DR capability |

---

## 5. Implementation Guidelines

### Phase 1: Requirements, ADRs, & IPAM
1. Produce `docs/requirements-analysis.md` resolving all ambiguities from the client brief.
2. Produce `docs/adr/001-firewall.md`, `002-pki-identity.md`, and `003-ha-strategy.md`.
3. Produce `docs/ipam.md` partitioning `172.16.10.0/23` (e.g., `/24` for `CORP` supporting ~120+ hosts, `/26` for `MGMT`, `/26` for `DATA`, `/27` for `DMZ`, `/28` for `VPN`, remainder `RESERVED`).

### Phase 2: Build & Automation
1. Provision VMs via OpenTofu (`tofu apply`), generating `inventory/hosts.yml`.
2. Execute `ansible-playbook site.yml --ask-vault-pass` to configure:
   - Base hardening + `chrony` + `auditd`
   - `gw-edge-01` VLANs + `nftables` + WireGuard
   - PKI + BIND9 primary/secondary + OpenLDAP `syncrepl` + SSSD
   - HAProxy VIP + Nginx/PHP-FPM + PostgreSQL primary/standby
   - Postfix/Dovecot/Roundcube + `obs-01` observability & backups.
3. Run `ansible-playbook site.yml` a second time to prove `changed=0`.

### Phase 3: Verification & Fault-Injection Readiness
Capture baseline outputs for every service before the fault-injection exam begins.

---

## 6. Security Design

- **Defense in Depth**: Perimeter `nftables` segmentation + host-level `nftables` + `SELinux`/`AppArmor` enforcing + `auditd` syscall auditing + TLS 1.2/1.3 everywhere + encrypted backups.
- **Zero Plaintext Protocols**: No Telnet, unencrypted HTTP (auto-301 to HTTPS), unencrypted LDAP simple binds, or plaintext syslog.

---

## 7. Verification Plan

| Domain | Verification Command | Pass Criteria |
| :--- | :--- | :--- |
| **Network** | `ip route`, `nft list ruleset`, `conntrack -L`, `wg show` | Clean segmentation; SNAT/DNAT & WG verified |
| **DNS & PKI** | `dig` internal vs external views; `openssl s_client -verify_return_error` | Split-horizon enforced; `Verify return code: 0 (ok)` |
| **Identity** | `getent passwd <ldap_user>`, `ssh <ldap_user>@web-01` | SSSD resolves & authenticates across Debian & RHEL |
| **Mail** | `swaks` authenticated send + Roundcube + `dig TXT` | DKIM signed, SPF/DMARC valid, open relay rejected |
| **Web & HA** | `curl https://portal.nusantara.example`, stop `lb-01` HAProxy | VIP migrates $\le 5\text{s}$; backend traffic continues |
| **Obs & DR** | `ausearch`, `obs-01` remote logs, `restic restore`, `db-02` promote | Checksum-verified restore; clean DB promotion |
| **Automation** | Second `ansible-playbook site.yml` run | `changed=0 failed=0` |

---

## 8. Failure Testing (LKS 2026 Fault-Injection Simulation)

During Phase 3, an evaluator injects **5 simultaneous cross-layer faults** (unknown to the candidate), such as:
1. **L3/Firewall**: Subtle `nftables` rule ordering or missing `conntrack` state dropping return traffic from `VLAN 40` to `VLAN 30`.
2. **DNS**: Broken TSIG key or wrong view `match-clients` order causing internal hosts to hit the external view.
3. **PKI/LDAP**: Expired or missing Intermediate CA in `olcTLSCACertificateFile` breaking `sssd` `demand` verification.
4. **Mail/Web**: Postfix chroot socket mismatch (`private/auth`) or `php-fpm` socket permission `502`.
5. **HA/Automation**: VRRP protocol `112` blocked causing split-brain VIP, or broken `systemctl` unit after a bad config reload.

Candidates must apply the **10-step structured diagnostic method** (symptom $\rightarrow$ layer isolation $\rightarrow$ logs/sockets/packets $\rightarrow$ root cause $\rightarrow$ minimal fix $\rightarrow$ full verification).

---

## 9. Documentation Requirements

1. **Architecture Decision Records (`docs/adr/*.md`)**: Minimum 3 ADRs with explicit trade-offs.
2. **IPAM, DNS, & Firewall Policy Matrix**: Complete reference tables for `172.16.10.0/23`.
3. **Post-Incident Root Cause Reports (RCA)**: Written RCA for all 5 injected faults.
4. **Oral Defense Slide/Brief**: 10-minute walkthrough tracing a user request from `WAN` $\rightarrow$ `GW` $\rightarrow$ `VIP/HAProxy` $\rightarrow$ `Nginx/PHP` $\rightarrow$ `PostgreSQL` and explaining failure domains.

---

## 10. Evaluation Criteria (LKS 2026 Module A Rubric)

| Category | Weight | Level | Pass Standard |
| :--- | :--- | :--- | :--- |
| **1. Requirements, ADRs, & IPAM Design** | 15% | Level 5 | Zero subnet overlaps; clear, defensible architectural trade-offs |
| **2. Core Network, DNS, PKI, & Identity** | 25% | Level 4–5 | Segmented `nftables`, split-horizon DNS, 2-tier PKI, LDAPS+SSSD |
| **3. Mail, Web HA, & Database Replication** | 25% | Level 4–5 | Secure mail (DKIM/SPF/DMARC), VRRP VIP, PG streaming replication |
| **4. Automation, Security, & Observability** | 15% | Level 4–5 | Idempotent Ansible (`changed=0`), `auditd`, mTLS syslog, verified restore |
| **5. Fault-Injection Recovery & Oral Defense** | 20% | Level 5 | All 5 faults resolved within 90m; accurate packet/mechanism defense |
| **Disqualification Rules** | — | — | Disabling firewall/SELinux/AppArmor, `chmod 777`, or TLS `-k` bypass = **0%** |
