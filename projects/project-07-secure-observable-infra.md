# Project 07: Secure and Observable Infrastructure

**Stage**: Stage 6 — Security, Observability & Reliability Engineering  
**Prerequisites**: `J1`, `J2`, `K1`, `K2`, Projects 01–06  
**Target Competency Levels**: Levels 4–5 (Hardening, Telemetry, Alerting, & Verified Recovery)

---

## 1. Requirements

### 1.1 Functional Requirements
- **FR-1 (CIS-Aligned OS & Kernel Hardening)**:
  - Apply kernel `sysctl` hardening (`/etc/sysctl.d/99-hardening.conf`): `kernel.kptr_restrict=2`, `kernel.dmesg_restrict=1`, `fs.suid_dumpable=0`, `net.ipv4.conf.all.accept_source_route=0`.
  - Enforce `umask 027`, disable unused kernel filesystems (`cramfs`, `squashfs`, `udf` via `/etc/modprobe.d/`), and verify `SELinux` (`enforcing`) or `AppArmor` (`enforce`).
- **FR-2 (Kernel Audit Trail — `auditd`)**:
  - Configure `/etc/audit/rules.d/99-enterprise.rules` to audit:
    - Identity changes (`/etc/passwd`, `/etc/group`, `/etc/shadow`, `/etc/sudoers` with `-p wa -k identity`)
    - Privileged command execution (`execve` with `euid=0` vs `auid>=1000`, `-k priv_esc`)
    - Firewall/network modifications (`sethostname`, `nftables` config writes).
- **FR-3 (Centralized Logging — `rsyslog` over TLS)**:
  - Deploy a centralized log collector `obs-01.corp.example.internal` (`10.20.1.20` in `VLAN 10 MGMT`) running `rsyslog` listening on TCP/6514 with **mTLS** (signed by `Example Issuing CA`).
  - Forward `authpriv`, `kern`, and `daemon` logs from all fleet nodes to `obs-01:6514` with disk-assisted queues (`queue.type="LinkedList"`) so logs survive collector restarts.
- **FR-4 (Metrics, Dashboards, & Alerting — Prometheus + Grafana + Alertmanager)**:
  - Deploy `prometheus` scraping `node_exporter` (9100), `haproxy` (9104/metrics), and `bind_exporter` (9119) across the fleet.
  - Deploy `grafana` (HTTPS/443 via Nginx reverse proxy) with dashboards for CPU/memory/disk saturation, network drops, and HTTP 5xx error rates.
  - Configure `alertmanager` with PromQL alert rules for:
    - `InstanceDown` (`up == 0` for `> 1m`)
    - `HighDiskUsage` (`> 85%` used)
    - `CertExpiringSoon` (`probe_ssl_earliest_cert_expiry - time() < 14 * 86400`)
    - `SloErrorBudgetBurn` (HTTP 5xx rate `> 1%` over 5m).
- **FR-5 (Encrypted, Verified Backups)**:
  - Deploy automated encrypted backups (using `restic` or `borgbackup`) from `srv-core-01`, `ldap`, and `mail` to a dedicated backup repository on `obs-01` (or S3/MinIO), scheduled via `systemd.timer`.
  - Perform and document a **full restore drill** to a scratch directory `/tmp/restore-test` and verify SHA-256 checksums.

### 1.2 Non-Functional Requirements
- **NFR-1 (Log Integrity)**: Centralized `rsyslog` must buffer logs locally if `obs-01` is unreachable for up to 15 minutes and flush without loss upon recovery.
- **NFR-2 (Zero Unverified Backups)**: A backup is considered **failed** until a restore test passes checksum verification.

---

## 2. Constraints

- **No Plaintext Syslog**: UDP/514 or unencrypted TCP/514 forwarding across VLANs is prohibited.
- **No Unprotected Metrics Endpoints**: `node_exporter` (9100) and `prometheus` (9090) must be firewalled to allow scraping **only** from `obs-01` (`10.20.1.20`).

---

## 3. Architecture

```mermaid
flowchart LR
    subgraph FLEET["Managed Fleet (VLAN 10 / 30 / 40)"]
        NODES["All Nodes<br/>node_exporter :9100<br/>auditd + rsyslog-gtls"]
    end

    subgraph OBS["obs-01 (10.20.1.20, VLAN 10 MGMT)"]
        RSYSLOG["rsyslogd (TCP :6514 mTLS)<br/>/var/log/remote/%HOSTNAME%/"]
        PROM["Prometheus (:9090)<br/>Alert Rules"]
        AM["Alertmanager (:9093)"]
        GRAF["Grafana (:3000 -> HTTPS :443)"]
        BACKUP["Backup Repo (restic/borg)"]
    end

    NODES -->|mTLS TCP/6514| RSYSLOG
    PROM -->|Scrape :9100 / :9104| NODES
    PROM -->|Fires Alerts| AM
    GRAF -->|PromQL| PROM
    NODES -->|Encrypted SSH/SFTP| BACKUP
```

---

## 4. Dependency Analysis

| Component | Upstream Dependencies | Downstream Dependents | Failure Impact |
| :--- | :--- | :--- | :--- |
| **`auditd`** | Kernel `audit=1`, `/etc/audit/rules.d/` | `rsyslog` (`imfile` or `audisp`), compliance evidence | Loss of syscall/privilege-escalation audit trail |
| **`rsyslog` mTLS** | `Example Issuing CA` certs, `rsyslog-gnutls` (Debian) / `rsyslog-gnutls` (RHEL) | Centralized security monitoring | Logs queue locally on clients until disk queue limit |
| **Prometheus + Alertmanager** | `chronyd` time sync, `node_exporter`, `nftables` allow rules | Grafana dashboards, incident alerting | Blindness to outages and SLO burn |
| **Backup Timer (`restic`/`borg`)** | SSH key/repo passphrase, `/srv/data` | Disaster recovery RPO | Silent RPO violation if timer fails unmonitored |

---

## 5. Implementation Guidelines

### 5.1 `auditd` Rules (`/etc/audit/rules.d/99-enterprise.rules`)
```audit
-w /etc/passwd -p wa -k identity
-w /etc/group -p wa -k identity
-w /etc/shadow -p wa -k identity
-w /etc/sudoers -p wa -k identity
-w /etc/sudoers.d/ -p wa -k identity
-a always,exit -F arch=b64 -S execve -C uid!=euid -F euid=0 -k priv_esc
-w /etc/nftables.conf -p wa -k firewall_mod
```
Load rules: `augenrules --load && auditctl -l`.

### 5.2 Centralized `rsyslog` over mTLS
Server (`/etc/rsyslog.d/10-tls-server.conf` on `obs-01`):
```ini
module(load="imtcp" StreamDriver.Name="gtls" StreamDriver.Mode="1" StreamDriver.AuthMode="x509/name")
global(
    DefaultNetstreamDriverCAFile="/etc/ssl/certs/ca-certificates.crt"
    DefaultNetstreamDriverCertFile="/etc/ssl/obs/obs01-fullchain.pem"
    DefaultNetstreamDriverKeyFile="/etc/ssl/obs/obs01.key"
)
$template RemoteLogs,"/var/log/remote/%HOSTNAME%/%PROGRAMNAME%.log"
input(type="imtcp" port="6514")
*.* ?RemoteLogs
```
Client forwarding includes `action(type="omfwd" target="obs-01.corp.example.internal" port="6514" protocol="tcp" StreamDriver="gtls" StreamDriverMode="1" StreamDriverAuthMode="x509/name" queue.type="LinkedList" queue.filename="fwdRule1" queue.saveOnShutdown="on")`.

### 5.3 Prometheus & Alertmanager
Configure `prometheus.yml` `scrape_configs` for `node` (`9100`), `haproxy` (`9104`), and `rule_files: ["alerts.yml"]`. Reload cleanly via `promtool check config /etc/prometheus/prometheus.yml && systemctl reload prometheus`.

### 5.4 Encrypted Backups (`restic`)
```bash
export RESTIC_REPOSITORY="sftp:svc-backup@obs-01.corp.example.internal:/srv/backups/corp"
export RESTIC_PASSWORD_FILE="/etc/restic/repo.pass" # mode 0600
restic init
restic backup /etc /srv/data /var/vmail
restic check
```

---

## 6. Security Design

- **Mutual TLS on Syslog**: `StreamDriver.AuthMode="x509/name"` prevents rogue hosts from injecting forged syslog messages into `obs-01`.
- **Immutable Audit Rules (Optional Production Mode)**: `-e 2` in `audit.rules` locks audit configuration until reboot.
- **Encrypted Backup Repository**: Backups are encrypted client-side before leaving the host; compromising `obs-01` storage does not expose plaintext `/etc/shadow` or mail data.

---

## 7. Verification Plan

| Test ID | Target | Command / Method | Expected Pass Criteria |
| :--- | :--- | :--- | :--- |
| **V-01** | Sysctl & MAC | `sysctl kernel.kptr_restrict fs.suid_dumpable` + `getenforce`/`aa-status` | `2` / `0`; `Enforcing` |
| **V-02** | `auditd` | Run `sudo id` as `ops-admin`; query `ausearch -k priv_esc -ts recent` | Captures `auid=<ops-admin>` and `euid=0` |
| **V-03** | `rsyslog` mTLS | `logger -t AUDIT_TEST "hello-tls"` on `web-01`; check `obs-01` | Appears in `/var/log/remote/web-01/...`; `tcpdump` shows encrypted TLS |
| **V-04** | Prometheus & Alerts | `curl -s http://localhost:9090/api/v1/targets` | All targets `health: "up"` |
| **V-05** | Backup Restore | `restic restore latest --target /tmp/restore-test` + `sha256sum` comparison | Exact checksum match with source files |

---

## 8. Failure Testing

### Fault 1: Simulated Collector Outage (`rsyslog` Queueing)
- **Injection**: Stop `rsyslog` on `obs-01` for 2 minutes while generating auth/sudo events on `web-01`.
- **Verification**: Confirm events queue in `/var/spool/rsyslog/fwdRule1.*` on `web-01`, then start `rsyslog` on `obs-01` and verify all buffered logs arrive.

### Fault 2: Alertmanager Firing Test (`InstanceDown`)
- **Injection**: Stop `node_exporter` on `web-02` for 90 seconds.
- **Verification**: Prometheus transitions `InstanceDown` from `Pending` $\rightarrow$ `Firing` and delivers alert payload to Alertmanager (`amtool alert`).

### Fault 3: Corrupted Backup Passphrase / Missing Snapshot Check
- **Injection**: Attempt restore with wrong `RESTIC_PASSWORD_FILE` or stale snapshot.
- **Diagnostic**: Backup wrapper script exits non-zero, logs failure to `journald`, and triggers `BackupJobFailed` alert.

---

## 9. Documentation Requirements

1. **Hardening Baseline Checklist**: `sysctl` values, `auditd` rule keys, and CIS exceptions (if any).
2. **SLI/SLO & Alerting Runbook**: Mapping each Alertmanager rule to severity, owner, and first-response diagnostic command.
3. **Backup Restore Drill Report**: Timestamp, snapshot ID, restored byte count, and SHA-256 verification output.

---

## 10. Evaluation Criteria

| Criterion | Weight | Assessment Level | Pass Standard |
| :--- | :--- | :--- | :--- |
| Kernel/OS Hardening & `auditd` Rules | 25% | Level 4 | Enforcing MAC, `sysctl` applied, `ausearch` proves `priv_esc` capture |
| `rsyslog` mTLS & Disk Queueing | 25% | Level 4 | Encrypted syslog verified; zero log loss during collector outage |
| Prometheus, Grafana, & Alertmanager | 25% | Level 4 | All targets `UP`; `InstanceDown` alert fires cleanly |
| Encrypted Backup & Verified Restore | 25% | Level 4–5 | Automated backup + checksum-verified restore to `/tmp/restore-test` |
