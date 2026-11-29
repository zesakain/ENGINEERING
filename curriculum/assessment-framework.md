# Assessment Framework

Assessments in **Systems Engineering Academy (SEA)** measure **mechanistic understanding, diagnostic rigor, and architectural reasoning**—never rote command recall.

---

## 1. Assessment Modalities

| Modality | Purpose | Target Levels | Example |
| :--- | :--- | :--- | :--- |
| **1. Oral / Conceptual Defense** | Verify mental models without syntax crutches | Levels 1, 4, 5 | *"Trace a TCP SYN packet from a client in VLAN 10 through a Linux router doing DNAT to a backend Nginx server."* |
| **2. Written Technical Analysis** | Test protocol, math, and trade-off reasoning | Levels 1–5 | Subnetting/VLSM design; CAP/consistency trade-off memo; ADR defense. |
| **3. CLI & Man-Page Discovery** | Prove independence without memorized flags | Levels 2–3 | Given an unfamiliar flag requirement in `ip`, `nft`, or `openssl`, locate and apply it using only `man`/`--help`. |
| **4. Configuration Language Audit** | Evaluate ability to read & debug configs | Levels 2–4 | Identify precedence bugs, syntax errors, or security flaws in a broken `named.conf`, `nftables.conf`, or `nginx.conf`. |
| **5. Fault-Injection Troubleshooting** | Measure systematic root-cause analysis | Levels 3–5 | Diagnose a broken multi-service stack with 3–5 injected faults across L2/L3, firewall, DNS, TLS, and LDAP within a time budget. |
| **6. Unfamiliar Documentation Challenge** | Test adaptability to new technologies | Levels 4–5 | Deploy and verify an unfamiliar daemon (e.g., `kea-dhcp4`, `step-ca`, `rspamd`) using only upstream documentation. |
| **7. Integrated Infrastructure Project** | Validate end-to-end systems engineering | Levels 3–5 | Build a segmented, TLS-secured, monitored, automated multi-node infrastructure from incomplete requirements. |

---

## 2. Grading & Pass Criteria

- **No Partial Credit for Fragile Hacks**: Disabling the firewall (`systemctl stop nftables`), setting `chmod 777`, or bypassing TLS verification (`-k` / `InsecureSkipVerify`) results in an automatic fail on security/reliability criteria.
- **Evidence-Based Verification Required**: Every practical task must include proof of operation (packet captures, protocol responses, log entries, `ss`/`ip`/`dig`/`openssl s_client` outputs).
- **Reproducibility**: Automation assessments require idempotency—a second run must produce zero unintended changes (`changed=0` in Ansible).
