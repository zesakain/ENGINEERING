# Assessment Battery: Level 5 (Independent Systems Engineering)

**Target Competency:** Level 5 across Domains A–M (see [Competency Matrix](../curriculum/competency-matrix.md))  
**Modalities Covered:**
- Modality 1: Oral / Conceptual Defense (Adversarial Architecture Panel)
- Modality 2: Written Technical Analysis (ADRs & Trade-Off Memos)
- Modality 6: Unfamiliar Documentation Challenge
- Modality 7: Integrated Infrastructure Project (Incomplete-Requirements Design & DR Validation)

---

## Grading Policy & Automatic Fail Criteria

Per the [Assessment Framework](../curriculum/assessment-framework.md):
- **Pass Threshold:** $\ge 85\%$ overall, with **no single part below 80%** and **zero automatic-fail violations**.
- **Automatic Fail Violations:**
  - Designing single points of failure (SPOFs) without acknowledging or mitigating them in the failure-domain analysis.
  - Proposing unverified security shortcuts (shared static secrets, disabled TLS verification, `chmod 777`, or `0.0.0.0/0` management exposure).
  - Using third-party blog copy-paste configs in Modality 6 without understanding upstream configuration semantics, or failing to produce protocol-level verification.
  - Recommending synchronous replication across high-latency WAN links without analyzing write-latency impact and split-brain fencing.

---

## Part 1: Unfamiliar Technology Documentation Challenge (Modality 6 — 35 Points)

**Time Limit:** 120 minutes  
**Rules:** Candidate is assigned **one** unfamiliar daemon below. Only **official upstream documentation** and local `man` pages are permitted (no tutorials, no AI assistants).

### Track Options (1 Assigned per Candidate)

| Track | Technology | Deployment & Integration Requirements | Required Verification Evidence |
| :--- | :--- | :--- | :--- |
| **A** | **ISC Kea DHCPv4 (`kea-dhcp4` + `kea-ctrl-agent`)** | Configure JSON-based subnet `10.50.0.0/24`, dynamic pool, MAC-based static reservation, Option 6/15/119, and `kea-ctrl-agent` on `127.0.0.1:8000` with `lease4-get` API enabled. | `kea-dhcp4 -t /etc/kea/kea-dhcp4.conf`, `tcpdump` capturing full DORA (`Discover/Offer/Request/Ack`), and `curl` JSON-RPC `lease4-get` output. |
| **B** | **Smallstep `step-ca` (Internal ACME + SSH CA)** | Initialize `step-ca` with an offline Root CA and active Intermediate CA, enable an ACME provisioner, issue a short-lived (24h) TLS cert via `certbot` or `step` to Nginx, and configure automated renewal via `systemd` timer. | `step ca health`, `openssl s_client` verifying 24h validity + full chain, and `systemctl list-timers` showing active renewal. |
| **C** | **Rspamd + Postfix Milter Integration** | Deploy `rspamd` backed by `redis`, integrate with Postfix via `smtpd_milters = inet:127.0.0.1:11332`, enable DKIM signing for `lab.internal` and SPF/DMARC validation, and verify `X-Spamd-Result` header injection. | `rspamadm configtest`, `rspamc` test classification on sample spam/ham, and raw received email headers showing `DKIM-Signature` + `X-Spamd-Result`. |

### Written Upstream Synthesis (10 Points of Part 1)
Submit a 1-page technical brief explaining:
1. Process architecture & privilege model (e.g., daemon user, sockets, state storage).
2. Configuration grammar, reload semantics (`SIGHUP` vs. API reload vs. restart), and failure modes.
3. Security boundaries and monitoring metrics/health endpoints.

### Objective Rubric (Part 1 — 35 Points)
- Validated, hardened daemon configuration from upstream docs: **12 pts**
- Integration with host firewall/TLS/adjacent service: **8 pts**
- Protocol-level verification evidence: **5 pts**
- 1-page upstream synthesis brief: **10 pts**

---

## Part 2: Incomplete-Requirements Architecture Design (Modality 7 — 40 Points)

**Format:** Take-home / 4-hour design + prototype sprint.

### Ambiguous Stakeholder Brief
> *"Our organization is growing from 1 office to 2 regional colocation sites (`DC-East`, `DC-West`) plus 150 remote engineers. We need zero-trust internal access to engineering tools, highly available DNS, identity/PKI, and PostgreSQL, plus automated disaster recovery with RPO $\le$ 5 minutes and RTO $\le$ 15 minutes. We have 6 bare-metal KVM hosts (3 per DC) and 2 small cloud edge nodes. Design and prototype the core architecture."*

### Required Deliverables
1. **Requirements Clarification Log (8 Points):**
   - Identify at least **8 critical ambiguities** in the brief (e.g., WAN RTT/bandwidth, synchronous vs. async RPO impact, compliance/data residency, split-brain quorum tie-breaker, PKI key custody/HSM, burst concurrency, backup retention/immutability).
   - State the explicit engineering assumptions made for each.
2. **End-to-End Architecture Blueprint (16 Points):**
   - **Network & Security (Domains D, E, J):** IPAM plan, VLAN segmentation, WireGuard/IPsec or BGP-routed interconnect, edge vs. internal DNS (split-horizon/DNSSEC), Zero-Trust access (e.g., OIDC + SSH CA or WireGuard + identity-aware proxy).
   - **Compute, Storage & HA Data (Domains H, I, L):** KVM host layout, quorum/tie-breaker placement using the 2 cloud nodes or witness, PostgreSQL streaming replication + `pgBackRest`/WAL archiving to object storage for PITR.
   - **Automation & Observability (Domains G, K, M):** OpenTofu + Ansible GitOps pipeline, Prometheus/Alertmanager SLO alerts (error budget burn rate), centralized logs.
   - **Diagram & Failure-Domain Matrix:** Include a Mermaid architecture diagram and a table mapping single-node, rack, and full-DC failure scenarios to expected RPO/RTO.

```mermaid
flowchart TB
    subgraph Edge["Cloud Edge / Witness"]
        E1["Edge-1 (WireGuard Hub + Witness)"]
        E2["Edge-2 (WireGuard Hub + DNS Anycast)"]
    end
    subgraph DCE["DC-East (3 KVM Hosts)"]
        E_GW["Router/FW + WireGuard"]
        E_DB["PostgreSQL Primary + WAL Archive"]
        E_SVC["IdP / Step-CA / BIND9 / Prometheus"]
    end
    subgraph DCW["DC-West (3 KVM Hosts)"]
        W_GW["Router/FW + WireGuard"]
        W_DB["PostgreSQL Standby (Streaming)"]
        W_SVC["IdP Replica / BIND9 / Prometheus"]
    end
    E1 <--> E_GW
    E1 <--> W_GW
    E2 <--> E_GW
    E2 <--> W_GW
    E_DB -->|"Streaming Replication + WAL"| W_DB
```

3. **Executable Prototype & DR Drill Evidence (16 Points):**
   - Provision a scaled-down virtualized lab (e.g., `libvirt`/KVM or containers) demonstrating **at least two** critical paths:
     - Automated PostgreSQL failover or PITR restore verified against a checksummed test table within RPO/RTO targets.
     - Automated IaC (`OpenTofu`/`Ansible`) provisioning with idempotent re-run (`changed=0`).

### Objective Rubric (Part 2 — 40 Points)
- Ambiguity analysis & explicit assumptions: **8 pts**
- Architectural completeness, security boundaries, and failure-domain rigor: **16 pts**
- Working prototype + measured DR drill evidence: **16 pts**

---

## Part 3: Architecture Decision Records & Trade-Off Oral Defense (Modalities 1, 2 — 25 Points)

### Written ADRs (10 Points)
Submit **two formal Architecture Decision Records** following standard ADR structure (*Context, Decision, Alternatives Considered, Consequences, Reversibility*):
1. **ADR-001 (Domains D, J, L):** *Inter-DC Connectivity & Remote Access* — e.g., WireGuard + FRR BGP vs. IPsec IKEv2 vs. overlay mesh.
2. **ADR-002 (Domains I, K, L):** *Database High Availability & Consistency* — e.g., PostgreSQL Asynchronous Streaming Replication + Manual/Fenced Promotion vs. Synchronous Replication across WAN (CAP/PACELC analysis).

### Adversarial Oral Panel (15 Points — 45 Minutes)
The panel will challenge your Part 2 architecture and ADRs with live failure and scale probes:
- **Probe 1 (Split-Brain):** *"The WAN link between DC-East and DC-West drops, but both DCs can still reach Edge-1. How do you prevent dual-primary PostgreSQL writes (split-brain)?"*
- **Probe 2 (Blast Radius):** *"An attacker compromises an engineer's laptop and steals their SSH key or WireGuard config. Trace your containment, revocation latency, and audit trail."*
- **Probe 3 (Recovery Reality):** *"Your WAL archive bucket is intact, but the primary database suffered silent logical corruption (`DROP TABLE`) 20 minutes ago. Walk through your exact PITR recovery steps and why synchronous replication would NOT have saved you."*
- **Probe 4 (Observability):** *"What are your top 3 SLIs for this platform, and how do you distinguish a network microburst from a disk IOPS saturation event using kernel/Prometheus metrics?"*

### Objective Rubric (Part 3 — 25 Points)
- Written ADRs (explicit trade-offs, quantified assumptions, non-trivial alternatives): **10 pts**
- Oral defense: Mechanistic accuracy under adversarial probing: **8 pts**
- Oral defense: Explicit recognition of failure modes, operational toil, and reversibility: **7 pts**
