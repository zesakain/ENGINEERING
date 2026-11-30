# J2: Security Auditing, Intrusion Detection & Incident Response

**Domain**: J — Security Engineering  
**Module**: J2  
**Status**: Complete  
**Prerequisites**: J1 (Security Architecture & System Hardening), Linux Process/Syscall Model, Systemd & Journald, TCP/IP Networking  

---

## 1. Introduction and Problem Definition

### 1.1 What Auditing, IDS, and Incident Response Are
**Security Auditing** is the kernel-level recording of security-relevant events (syscalls, file accesses, privilege escalations, authentication attempts) to an immutable or tamper-evident trail. **Intrusion Detection Systems (IDS)** continuously analyze network traffic (**NIDS**) or host telemetry and file integrity (**HIDS / FIM**) to detect policy violations and active compromises. **Incident Response (IR)** is the structured engineering and operational lifecycle (**PICERL**) used to contain, eradicate, and recover from security incidents while preserving forensic evidence and ensuring **Disaster Recovery (DR)** integrity.

### 1.2 The Problem Solved and Why It Exists
Preventive controls (firewalls, patching, MAC) inevitably face zero-day vulnerabilities, misconfigurations, or compromised credentials. Standard application logs (`/var/log/syslog`, `journald`) lack:
- **Syscall-level attribution**: Knowing *which* original login UID (`auid`) executed `execve()` even after `sudo` or `su` changed `uid` to `0`.
- **Tamper resistance**: Local attackers with root access routinely truncate `/var/log/*` unless logs are shipped in real time to an external SIEM or protected by kernel-enforced append/immutable controls.
- **Detection & Recovery Discipline**: Without pre-built IR playbooks, forensic preservation (Order of Volatility), and air-gapped/immutable backups, teams either destroy volatile evidence during panicked reboots or restore ransomware-infected backups.

### 1.3 Historical Motivation and Alternatives
Early Unix `syslog` (1980s) was designed for debugging, using unauthenticated UDP/514 with no structured schema or syscall visibility. The Linux Audit subsystem (`auditd`, introduced in Linux 2.6) added CAPP/LSPP-compliant kernel syscall auditing via Netlink. Today, alternatives and complements include:
- **eBPF-based Telemetry** (e.g., Falco, Tetragon, Tracee): Lower overhead than `auditd` at high syscall rates, with container/Kubernetes-aware metadata.
- **Managed EDR / XDR**: Commercial endpoint agents combining kernel telemetry, behavioral analytics, and automated host isolation.

---

## 2. History and Terminology

### 2.1 Evolution and Key Design Decisions
- **1998 (Snort)**: Marty Roesch created Snort, establishing signature-based packet inspection for NIDS. **Suricata** (2009, OISF) later introduced multi-threaded packet processing and native protocol parsing (HTTP, TLS, DNS).
- **2002 (RFC 3227)**: Standardized the *Order of Volatility* for digital forensics—capturing registers/RAM before disk/logs.
- **2004 (Linux Audit Subsystem)**: Red Hat and IBM implemented `audit` in Linux 2.6, separating the kernel audit dispatcher from the userspace `auditd` daemon via `NETLINK_AUDIT`.
- **2012 (NIST SP 800-61 Rev. 2)**: Codified the Computer Security Incident Handling Guide, widely operationalized alongside the **PICERL** framework.

### 2.2 Telemetry, Detection, and Incident Response Mechanics
Operational security relies on immutable kernel telemetry, deep packet inspection, and disciplined lifecycle procedures:
- **Kernel Audit Subsystem (`auditd` & `auid`)**: The Linux kernel intercepts security-critical syscalls and streams audit records over a dedicated Netlink socket (`NETLINK_AUDIT`) to the userspace `auditd` daemon. The audit user ID (`auid` or `loginuid`, stored in `/proc/self/loginuid`) is set once by PAM at initial login and remains immutable across all subsequent `sudo`, `su`, or SUID privilege transitions.
- **Security Information and Event Management (`SIEM`)**: Centralized collection infrastructure that ingests disparate logs (syslog, auditd, web access logs, cloud trails), normalizes varying formats into standard schemas (such as Elastic Common Schema), correlates anomalies across hosts, and alerts defenders.
- **Network and Host Intrusion Detection (`NIDS` & `HIDS`)**: Systems defending against hostile traffic. NIDS engines (`Suricata`, `Snort`) inspect live packet flows using protocol state machines and signature rules; HIDS platforms (`Wazuh`, `OSSEC`) monitor local log modifications, open ports, rootkit signatures, and process states on individual nodes.
- **File Integrity Monitoring (`FIM`)**: Cryptographic hashing tools (`AIDE`) that snapshot file contents, ownership, permissions, and extended attributes. Routine comparisons detect unauthorized binaries, hidden backdoors, or altered configurations across system directories.
- **Incident Response Lifecycle (`PICERL`)**: The standardized operational framework for security breaches: **Preparation** (hardening, runbooks, logging), **Identification** (detection, scope validation), **Containment** (network isolation, process termination), **Eradication** (malware removal, vulnerability remediation), **Recovery** (clean restoration from known-good backups), and **Lessons Learned** (post-incident root cause analysis).
- **Disaster Metrics (`RPO` & `RTO`)**: The quantitative operational recovery bounds. **Recovery Point Objective** measures the maximum acceptable data loss duration; **Recovery Time Objective** measures the maximum tolerable downtime before services must be fully operational.
- **Write-Once-Read-Many (`WORM`) Immutability**: Hardware or cloud storage configurations that cryptographically prevent log or backup modification and premature deletion, protecting forensic evidence from adversary tampering during an active compromise.

---

## 3. Fundamentals

### 3.1 The Linux Audit Identity Model (`auid` vs `uid` vs `euid`)
A foundational problem in Linux forensics is **attribution across privilege boundaries**. When an administrator logs in as `ops` (`uid=1000`) and runs `sudo -i` or exploits a SUID binary, the process's `uid` and `euid` both become `0` (`root`). Standard logs only show `root` executed the command—hiding *which* human did it.

The Linux kernel solves this via **`auid` (Audit Login UID)** stored in `task_struct->loginuid` (`/proc/<pid>/loginuid`):
1. **Before login**: Kernel threads and system daemons started by `systemd` have `loginuid = 4294967295` (`(uid_t)-1`), displayed by `ausearch` as `unset`.
2. **At login**: `pam_loginuid.so` (invoked by `sshd`, `login`, `su`) writes the authenticating user's numeric UID (e.g., `1000`) to `/proc/self/loginuid`. With `CONFIG_AUDIT_LOGINUID_IMMUTABLE`, once set, **even `root` cannot alter `loginuid`** for that process or its descendants.
3. **Across `fork()` / `execve()` / `sudo`**: Every child process inherits `auid=1000`. Thus, `ausearch` can prove `auid=1000 (ops)` became `uid=0 (root)` and ran `rm -rf /var/log/auth.log`.

### 3.2 IDS Detection Paradigms
1. **Signature-Based**: Matches known byte patterns, protocol fields, or IOCs (Indicators of Compromise) with low false positives but blind to novel attacks (e.g., Suricata ET Open rules).
2. **Anomaly / Behavioral-Based**: Baselines normal traffic or syscall sequences and alerts on deviations (higher false positives, detects unknown threats).
3. **Integrity-Based (FIM)**: Compares current filesystem state (SHA-256/512, inode, mtime, SELinux context, ACLs) against a known-good cryptographic database (`aide.db`).

### 3.3 The PICERL Incident Response Lifecycle
1. **Preparation**: Hardening, SIEM/auditd deployment, IR runbooks, jump kits, offline/immutable backups, tested DR plans.
2. **Identification**: Triage SIEM/IDS alerts, correlate `auid`/network flows, confirm true positive vs false positive, declare incident severity.
3. **Containment**: *Short-term* (network isolate host via `nftables`/VLAN/security group, pause rather than power off to preserve RAM) and *Long-term* (rebuild clean staging, revoke compromised keys).
4. **Eradication**: Remove malware, persistence mechanisms (cron, systemd units, SSH keys, kernel modules), and patch root-cause vulnerability.
5. **Recovery**: Restore from verified clean backups, rotate all credentials/CAs, monitor intensively for re-infection.
6. **Lessons Learned**: Blameless post-mortem, update detection rules, close architectural gaps.

### 3.4 Forensic Order of Volatility (RFC 3227)
Collect evidence from **most volatile to least volatile**:
1. CPU registers, cache
2. Routing table, ARP cache, process table, kernel statistics, **RAM (Memory)**
3. Temporary filesystems (`/tmp`, `/run`)
4. Disk / non-volatile storage (raw block image)
5. Remote logging & monitoring data (SIEM, NetFlow)
6. Physical configuration, network topology, archival media

---

## 4. Architecture

### 4.1 Security Telemetry, IDS & SIEM Pipeline

```mermaid
flowchart LR
    subgraph Host["Monitored Linux Host"]
        Kernel["Linux Kernel<br/>(Syscall Audit Hooks)"] -->|NETLINK_AUDIT| Auditd["auditd<br/>(/var/log/audit/audit.log)"]
        Auditd -->|audisp / plugin| Forwarder["Log Forwarder<br/>(rsyslog / Filebeat / Wazuh Agent)"]
        Journal["systemd-journald"] --> Forwarder
        AIDE["AIDE FIM<br/>(Scheduled Check)"] --> Forwarder
    end

    subgraph NetTap["Network Segment"]
        Switch["Switch SPAN / TAP"] -->|Mirrored Traffic| Suricata["Suricata NIDS<br/>(eve.json)"]
    end

    Forwarder -->|TLS 1.3 + mTLS<br/>RFC 5424| SIEM["Central SIEM / Wazuh Manager<br/>(Correlation & Alerting)"]
    Suricata -->|TLS / Beats| SIEM
    SIEM --> Analyst["SOC / IR Team<br/>(PICERL Playbooks)"]
```

### 4.2 Component Responsibilities
- **Kernel Audit Subsystem**: Intercepts syscalls at entry/exit (`audit_syscall_entry`/`exit`) and filesystem watches (`fsnotify`), queuing `audit_buffer` records to `kauditd`.
- **`auditd` & `audispd`**: Receives Netlink frames, writes disk logs with configurable flush/disk-full policies, and dispatches events to plugins (`syslog`, `af_unix` for Wazuh/SIEM).
- **Suricata (NIDS)**: Captures packets via `AF_PACKET` (zero-copy ring buffer) or `DPDK`, decodes L3–L7 protocols, evaluates rules, and emits structured `eve.json`.
- **Wazuh / OSSEC (HIDS)**: Combines log analysis, FIM (`syscheck`), rootkit detection, and active response across endpoints.
- **AIDE (FIM)**: Standalone binary that hashes files against a read-only baseline DB.

---

## 5. Internal Mechanisms

### 5.1 Kernel Audit Syscall Path & Backlog Queueing
1. When a process invokes a syscall (e.g., `execve(2)`, `openat(2)`), the kernel checks the thread's `TIF_SYSCALL_AUDIT` flag and records entry arguments in `audit_context`.
2. On **syscall exit** (when the return code `-EACCES`, `0`, etc., is known), the kernel evaluates the `exit` filter list (`audit_filter_list`). If a rule matches, `kauditd` emits a correlated multi-record event sharing one timestamp and serial ID: `msg=audit(1700000000.123:456)` containing `SYSCALL`, `EXECVE`, `CWD`, `PATH`, and `PROCTITLE` records.
3. **Backlog Queueing & Overflow Math**: Kernel events enter an in-memory ring/queue (`audit_skb_queue`) sized by `auditctl -b <buffers>` (default often `64` or `320`—far too small for production!). If a burst of `execve` or `openat` calls arrives at rate $\lambda > \mu$ (the rate `auditd` drains Netlink and `fsync`s to disk), the queue fills in $\Delta t \approx b / (\lambda - \mu)$ seconds. Once full, every subsequent event increments the **`lost`** counter and triggers the failure mode (`-f 0` silent drop, `-f 1` `printk` warning, `-f 2` kernel panic). Sizing `-b 8192` or `16384` absorbs transient spikes while keeping memory overhead to a few megabytes.

### 5.2 Forensic Preservation & Chain of Custody
- **Memory Acquisition**: Before shutting down a compromised host, capture RAM using **LiME** (Linux Memory Extractor kernel module) or `/proc/kcore` (if available) to an external/network destination (`nc` or mounted forensic USB), avoiding writes to the suspect disk.
- **Disk Acquisition**: Image raw block devices (`dd if=/dev/vda of=/mnt/forensic/vda.img bs=4M status=progress conv=noerror,sync`) or use `dcfldd` for inline hashing. Compute `sha256sum` immediately and record in a Chain of Custody log (who, when, source, hash).
- **Analysis**: Always mount forensic images **read-only, noexec, noload** (`mount -o ro,noexec,nodev,noload /mnt/forensic/vda.img /mnt/analyze`) to prevent journal replay from altering timestamps.

### 5.3 Backup Immutability & Air-Gapping (3-2-1-1-0 Rule)
- **3** copies of data, **2** different media types, **1** offsite, **1** **immutable/air-gapped**, **0** errors after restore verification.
- **Immutability**: On local/NAS Linux targets, `chattr +i` (immutable) or `chattr +a` (append-only) prevents modification even by `root` unless `CAP_LINUX_IMMUTABLE` is used to unset it. In cloud/object storage, **S3 Object Lock (Compliance Mode)** enforces WORM at the storage control plane so even account admins cannot delete backups before the retention timestamp.
- **Air-Gapping**: Backup pull-model (backup server pulls from production over dedicated credentials, *never* push from production) + offline/cold snapshots or logically isolated management accounts.

---

## 6. Dependencies

| Component | Required OS / Kernel Facility | Packages (Debian/Ubuntu vs RHEL-family) | Why Required |
| :--- | :--- | :--- | :--- |
| **Linux Audit (`auditd`)** | `CONFIG_AUDIT`, `CONFIG_AUDITSYSCALL`, `CAP_AUDIT_CONTROL`, `CAP_AUDIT_WRITE` | `auditd`, `audispd-plugins` (Deb) / `audit` (RHEL) | Kernel syscall/file auditing and Netlink event dispatch. |
| **AIDE (FIM)** | Read access to target filesystems, `libgcrypt`/`openssl` | `aide` (both) | Cryptographic file integrity baseline and verification. |
| **Suricata (NIDS)** | `AF_PACKET`, `CAP_NET_RAW`, `CAP_NET_ADMIN` | `suricata` (both / EPEL / OISF PPA) | Multi-threaded packet capture and L7 protocol inspection. |
| **Rsyslog / SIEM Forwarder** | `imuxsock` / `imjournal`, TLS (`libgnutls`/`openssl`) | `rsyslog`, `rsyslog-gnutls` (both) | Reliable, encrypted RFC 5424 log shipping. |
| **Forensics Tools** | Kernel headers (for LiME), `CAP_SYS_RAWIO` | `sleuthkit`, `dc3dd` / `coreutils` | Disk imaging, timeline generation, and hash verification. |

---

## 7. Command-Line Interface

Sections 7.1–7.2 provide the **13-dimension quick reference** for `auditctl` and `ausearch`. Sections 7.3–7.4 provide **full 10-part Command Pedagogy** for both tools.

### 7.1 `auditctl` — Kernel Audit Rule & Daemon Controller (13-Dimension Quick Reference)

1. **Binary identity**: `/usr/sbin/auditctl` (or `/sbin/auditctl`) — owned by `auditd` (Debian/Ubuntu) or `audit` (RHEL-family).
2. **Purpose & problem solved**: Dynamically loads, lists, and deletes kernel audit rules, configures backlog limits, and locks the audit configuration against runtime tampering.
3. **Syntax grammar**:
   - Control: `auditctl [-b backlog] [-f 0|1|2] [-e 0|1|2] [-r rate] [-D] [-l] [-s]`
   - File watch: `auditctl -w <path> -p <r|w|x|a> -k <key>`
   - Syscall rule: `auditctl -a <list>,<action> [-F <field>=<value>] [-S <syscall>] [-k <key>]`
4. **Options & modifiers**:
   - `-l`: List currently loaded kernel audit rules.
   - `-s`: Show kernel audit status (enabled state, PID, backlog, lost events).
   - `-D`: Delete all currently loaded rules.
   - `-R <file>`: Read rules from a file (used by `augenrules`).
   - `-b <n>`: Set max outstanding audit buffers (e.g., `8192`).
   - `-f <0|1|2>`: Failure mode (`0`=silent, `1`=printk, `2`=panic).
   - `-e <0|1|2>`: Enable (`1`), disable (`0`), or **lock immutable (`2`)** until reboot.
   - `-k <key>`: Tag matching events with a searchable string key.
5. **Input**: CLI flags or rule file (`-R /etc/audit/audit.rules`).
6. **Output**: `stdout` prints rules (`-l`) or kernel status (`-s`: `enabled 1`, `lost 0`, `backlog 0`). `stderr` reports rule syntax errors, unknown syscalls, or lock violations.
7. **Side effects**: Mutates kernel `kauditd` state immediately; `-e 2` makes rules immutable until next reboot.
8. **Permissions**: Requires `root` or `CAP_AUDIT_CONTROL`.
9. **Exit status**: `0` on success; `-1` (255) or `1` on invalid syntax, permission denied, or immutable lock active.
10. **Verification**: `sudo auditctl -l` and `sudo auditctl -s` (confirm `enabled 1` and `lost 0`).
11. **Error diagnosis**:
    - `The audit system is in immutable mode, no rule changes allowed`: `-e 2` was loaded; must reboot to modify rules.
    - `Syscall name unknown`: Typo in `-S` or architecture mismatch (`-F arch=b64` required).
    - `Error sending enable request (Operation not permitted)`: Missing `CAP_AUDIT_CONTROL` (e.g., unprivileged container).
12. **Discovery**: `auditctl -h`, `man 8 auditctl`, `man 7 audit.rules`.
13. **Distribution/version notes**: Modern Debian/Ubuntu and RHEL use `augenrules` (`/etc/audit/rules.d/*.rules` -> `/etc/audit/audit.rules`) at boot via `auditd.service`.

### 7.2 `ausearch` — Audit Log Query & Forensic Correlator (13-Dimension Quick Reference)

1. **Binary identity**: `/usr/sbin/ausearch` (or `/sbin/ausearch`) — owned by `auditd` (Debian/Ubuntu) or `audit` (RHEL-family).
2. **Purpose & problem solved**: Parses raw `/var/log/audit/audit.log*` files, correlates multi-line records sharing the same `audit(timestamp:serial)` ID, and decodes hex-encoded arguments/UIDs into human-readable forensic timelines.
3. **Syntax grammar**: `ausearch [OPTIONS]` (filters are ANDed together).
4. **Options & modifiers**:
   - `-k <key>`: Filter by rule key (e.g., `-k priv_esc`).
   - `-m <msg_type>`: Filter by record type (e.g., `AVC`, `EXECVE`, `USER_LOGIN`, `SYSCALL`).
   - `-ua <auid>` / `-ui <uid>`: Filter by Audit UID or UID.
   - `-ts <time>` / `-te <time>`: Start/end time (`recent` = 10 mins ago, `today`, `checkpoint`, or `MM/DD/YYYY HH:MM:SS`).
   - `-i`: Interpret numeric UIDs, GIDs, syscalls, and hex-encoded `proctitle`/`PATH` into human-readable names.
   - `-x <exe>`: Filter by executable path.
   - `--raw`: Output raw unformatted records (for piping to `aureport`).
5. **Input**: Reads `/var/log/audit/audit.log` (and rotated `.1`, `.2`) by default, or `-if <file>` for offline forensic logs. `stdin` accepted with `--input-logs` / `-i` piping.
6. **Output**: `stdout` prints grouped events separated by `----`. `stderr` reports `<no matches>` when no events match.
7. **Side effects**: Read-only (unless `--checkpoint <file>` is used to track last-read event).
8. **Permissions**: Requires `root` (or `adm` group if configured in `auditd.conf` `log_group`) to read `/var/log/audit/audit.log` (`0600`/`0640`).
9. **Exit status**: `0` if matches found; `1` if `<no matches>` or error.
10. **Verification**: Cross-check `ausearch -m USER_LOGIN -i -ts today` against `last` / `journalctl -u sshd`.
11. **Error diagnosis**:
    - `<no matches>`: Narrow filters or check `auditd` is running and logging (`ls -lh /var/log/audit/`).
    - `Error opening /var/log/audit/audit.log (Permission denied)`: Run with `sudo`.
12. **Discovery**: `ausearch --help`, `man 8 ausearch`, `man 8 aureport`.
13. **Distribution/version notes**: Identical behavior across Debian/Ubuntu and RHEL-family; pair with `aureport -au` / `aureport -x --summary` for executive summaries.

---

### 7.3 Command Pedagogy: `auditctl`

- **A. Problem & Motivation**: Kernel syscall auditing must be both dynamically inspectable at runtime (to see if events are being dropped or if a rule is active) and declaratively loadable at boot without recompiling the kernel. `auditctl` is the Netlink (`NETLINK_AUDIT`) control interface that programs `kauditd`'s filter lists, backlog, and immutability state.
- **B. Command Identity**: `/usr/sbin/auditctl` (`auditd` on Debian/Ubuntu; `audit` on RHEL).
- **C. Syntax Grammar**: `auditctl [-s|-l|-D|-R <file>]` | `auditctl -a <list>,<action> [-F <field><op><val>] [-S <syscall>] [-k <key>]`
- **D. Token-by-Token Explanation of a Real Command**:
  ```bash
  sudo auditctl -a always,exit -F arch=b64 -S execve -F auid>=1000 -F auid!=unset -k exec_user
  ```
  - `sudo`: Acquires `CAP_AUDIT_CONTROL` required to mutate kernel audit tables.
  - `-a always,exit`: Appends a rule to the `exit` syscall filter list with action `always` (emit an audit record whenever the syscall finishes and matches all `-F` filters).
  - `-F arch=b64`: Restricts matching to 64-bit x86_64 syscalls (mandatory because syscall numbers differ between 32-bit and 64-bit ABIs; add a second `-F arch=b32` rule to prevent 32-bit compat evasion).
  - `-S execve`: Matches the `execve(2)` syscall (process execution).
  - `-F auid>=1000`: Filters for human user accounts (skipping system service accounts with UID < 1000).
  - `-F auid!=unset`: Excludes background daemons started by `systemd` (`loginuid == 4294967295`).
  - `-k exec_user`: Attaches the tag `key="exec_user"` to every generated event for fast `ausearch -k exec_user` retrieval.
- **E. Engineering Decision Analysis**: Why use `auditctl` interactively for testing but `augenrules --load` (`/etc/audit/rules.d/*.rules`) in production? Rules added via `auditctl` on the CLI live *only in kernel RAM* and vanish on reboot. Conversely, testing a rule with `auditctl` before committing it to `rules.d/` lets you verify syntax and event volume without risking an `-e 2` boot lockout.
- **F. Input/Output Semantics**: `auditctl -s` prints kernel state (`enabled`, `failure`, `pid`, `rate_limit`, `backlog_limit`, `lost`, `backlog`). `auditctl -l` dumps active rules in normalized `-a always,exit` form (even if originally loaded via `-w`).
- **G. Reproducible Execution & Observation**:
  ```bash
  sudo auditctl -s
  sudo auditctl -l
  ```
- **H. Variations & Counterexamples**:
  - *Counterexample*: Loading `-e 2` (immutable mode) mid-rule-file causes every rule *below* `-e 2` to fail with `The audit system is in immutable mode`! Always place `-e 2` as the very last line of `99-finalize.rules`.
  - *Exclusion rule*: `sudo auditctl -a never,exit -F exe=/usr/bin/chronyd` (must precede `always,exit` rules).
- **I. Verification & Troubleshooting**: Confirm `enabled 1` and `lost 0` in `auditctl -s`. If `lost` climbs during load, raise `-b 8192` or add `never,exit` exclusions.
- **J. Discovery & Transfer**: `man 8 auditctl`, `man 7 audit.rules`, `ausyscall --dump` (lists all kernel syscall names/numbers).

---

### 7.4 Command Pedagogy: `ausearch`

- **A. Problem & Motivation**: Raw `/var/log/audit/audit.log` is nearly unreadable by humans: a single `execve` produces 4–5 separate lines (`SYSCALL`, `EXECVE`, `CWD`, `PATH`, `PROCTITLE`) interleaved with other processes, using numeric UIDs, syscall numbers (`syscall=59`), and hex-encoded command strings (`proctitle=636174002F6574632F736861646F77`). `ausearch` reassembles those fragments by event ID and decodes them into forensic truth.
- **B. Command Identity**: `/usr/sbin/ausearch` (`auditd` / `audit`).
- **C. Syntax Grammar**: `ausearch [-k <key>] [-m <type>] [-ua <auid>] [-ts <start>] [-te <end>] [-i] [--raw]`
- **D. Token-by-Token Explanation of a Real Command**:
  ```bash
  sudo ausearch -k exec_user -ua 1000 -ts recent -i
  ```
  - `sudo`: Needed because `/var/log/audit/audit.log` is `0600 root:root`.
  - `-k exec_user`: Matches only events tagged with key `exec_user`.
  - `-ua 1000`: Filters by `auid=1000` (all commands originally traced back to that user's login session, even across `sudo`).
  - `-ts recent`: Restricts search to the last 10 minutes (`today`, `this-week`, or `MM/DD/YYYY HH:MM:SS` also supported).
  - `-i` (`--interpret`): Translates numeric IDs (`uid=0` → `uid=root`, `syscall=59` → `syscall=execve`) and decodes hex-encoded `PROCTITLE` and `PATH` strings.
- **E. Engineering Decision Analysis**: All flags passed to `ausearch` are **ANDed** together (not ORed). If you pass `-k identity -k scope`, `ausearch` looks for a single event having *both* keys and returns `<no matches>`! Run separate queries or use `aureport` for multi-key summaries.
- **F. Input/Output Semantics**: Reads `/var/log/audit/audit.log*` (or `-if <offline_file>` for incident response). Outputs grouped events separated by `----`. Exit code `0` means matches found; `1` means `<no matches>` (not necessarily an error—important in scripts!).
- **G. Reproducible Execution & Observation**:
  ```bash
  sudo id
  sudo ausearch -k exec_user -ts recent -i | tail -n 15
  ```
- **H. Variations & Counterexamples**:
  - *SELinux AVC denials*: `sudo ausearch -m AVC,USER_AVC -ts recent -i`.
  - *Offline forensic log*: `ausearch -if /mnt/forensic/audit.log -k secret_tamper -i`.
  - *Piping to `aureport`*: `sudo ausearch -ts today --raw | aureport -x --summary`.
- **I. Verification & Troubleshooting**: If `ausearch` returns `<no matches>`, test without `-ts` or verify `auditctl -l` shows the rule is actually loaded.
- **J. Discovery & Transfer**: `man 8 ausearch`, `man 8 aureport`.

---

## 8. Configuration Language

### 8.1 `audit.rules` — Linux Audit Rules Language

#### Character-Level & Lexical Mechanics
- **Parser**: Compiled from `/etc/audit/rules.d/*.rules` (lexicographical order) into `/etc/audit/audit.rules` by `augenrules --load`, then parsed line-by-line by `auditctl -R`.
- **Comments**: `#` starts a comment to end-of-line; blank lines are ignored.
- **Three Rule Forms**:
  1. **Control directives**:
     - `-D`: Delete all existing rules.
     - `-b 8192`: Set kernel backlog buffer count.
     - `-f 1`: Failure mode (`0`=silent, `1`=printk, `2`=panic).
     - `-e 2`: Enable + lock immutable until reboot.
  2. **Filesystem Watch (`-w`, `-p rwxa`, `-k`)**:
     ```text
     -w /etc/sudoers -p wa -k scope
     ```
     - `-w <path>`: Watches a file or directory (trailing `/` optional, e.g., `/etc/sudoers.d/`).
     - `-p <perms>`: **Character-level permission bitmask** composed of any subset of `r`, `w`, `x`, `a`:
       - `r` = read of the file
       - `w` = write/modify/truncate/delete of the file
       - `x` = execute the file
       - `a` = **attribute change** (`chmod`, `chown`, `chgrp`, `setxattr`, ACLs)
       *(Note: `-p wa` catches both content edits and permission/ownership tampering without flooding logs on every `r` read!)*
     - `-k <key>`: Alphanumeric tag (max 31 bytes) attached to matching events.
  3. **Syscall Rule (`-a <list>,<action> -F ... -S ... -k ...`)**:
     ```text
     -a always,exit -F arch=b64 -S openat,truncate -F exit=-EACCES -F auid>=1000 -F auid!=unset -k access_denied
     ```
     - `-a always,exit` (or `never,exit`): `<list>` is `exit` (evaluated on syscall return); `<action>` is `always` (log) or `never` (suppress).
     - `-F <field><op><value>`: Field predicates supporting `=`, `!=`, `<`, `>`, `<=`, `>=`, `&` (bitmask). Special value `unset` equals `4294967295` (`(uid_t)-1`).
     - `-S <syscall>`: Comma-separated syscall names (no spaces after commas!).
     - **Architecture requirement**: `-F arch=b64` (and a companion `-F arch=b32` rule on x86_64) is required whenever `-S` is used, because x86_64 and i386 syscall numbers differ (e.g., `execve` is `59` on `b64` vs `11` on `b32`).

#### Semantic-Level Mechanics
- **First-Match-Wins Within a List**: The kernel evaluates rules in the `exit` list **top-to-bottom and stops at the first match**. Therefore, `-a never,exit` exclusion rules (e.g., silencing a noisy monitoring agent) **must** be placed *above* broad `-a always,exit` capture rules—if placed below, they are never reached.
- **Immutability Ordering (`-e 2`)**: Place `-e 2` in `/etc/audit/rules.d/99-finalize.rules` so it is always the **very last line** of `/etc/audit/audit.rules`. Once `-e 2` is processed by the kernel, any subsequent line fails with `immutable mode`.
- **Validation & Error Behavior**: `sudo augenrules --check` detects drift between `rules.d/` and `audit.rules`. By default, `auditctl -R` aborts on the first syntax error (unless `-c` continue-on-error is passed); `auditd.service` logs failures to `journalctl -u auditd`.

---

## 9. Installation and Implementation

### 9.1 `auditd` Deployment & Baseline Rules
- **Debian/Ubuntu**: `sudo apt update && sudo apt install -y auditd audispd-plugins`
- **RHEL-family**: `sudo dnf install -y audit` (installed by default)

Create `/etc/audit/rules.d/10-sea-baseline.rules` (`0640`, `root:root`):
```text
# Delete existing rules and set backlog
-D
-b 8192
-f 1

# Monitor identity & privilege escalation files
-w /etc/passwd -p wa -k identity
-w /etc/group -p wa -k identity
-w /etc/shadow -p wa -k identity
-w /etc/sudoers -p wa -k scope
-w /etc/sudoers.d/ -p wa -k scope

# Monitor SSH & kernel module loading
-w /etc/ssh/sshd_config -p wa -k sshd_config
-a always,exit -F arch=b64 -S init_module,finit_module,delete_module -k modules

# Monitor all user-initiated command executions (auid != unset)
-a always,exit -F arch=b64 -S execve -F auid>=1000 -F auid!=unset -k exec_user

# Monitor failed file access (EACCES / EPERM)
-a always,exit -F arch=b64 -S openat,truncate,ftruncate -F exit=-EACCES -F auid>=1000 -F auid!=unset -k access_denied
-a always,exit -F arch=b64 -S openat,truncate,ftruncate -F exit=-EPERM -F auid>=1000 -F auid!=unset -k access_denied
```

Load rules:
```bash
sudo augenrules --load
```

### 9.2 SIEM Forwarding (`rsyslog` over TLS)
Configure `/etc/rsyslog.d/10-siem-forward.conf` using RFC 5424 and disk-assisted queues so logs buffer during network outages:
```text
$DefaultNetstreamDriver gtls
$DefaultNetstreamDriverCAFile /etc/ssl/certs/siem-ca.crt
$ActionSendStreamDriverAuthMode x509/name
$ActionSendStreamDriverPermittedPeer siem.internal.example
$ActionSendStreamDriverMode 1

*.* action(type="omfwd"
    target="siem.internal.example" port="6514" protocol="tcp"
    Template="RSYSLOG_SyslogProtocol23Format"
    queue.type="LinkedList" queue.filename="siem_fwd"
    queue.maxdiskspace="1g" queue.saveonshutdown="on"
    action.resumeRetryCount="-1")
```

### 9.3 AIDE File Integrity Monitoring
1. Install: `sudo apt install -y aide` (Deb) / `sudo dnf install -y aide` (RHEL).
2. Initialize baseline:
   - *Debian/Ubuntu*: `sudo aideinit` (writes `/var/lib/aide/aide.db.new`, move to `/var/lib/aide/aide.db`).
   - *RHEL-family*: `sudo aide --init && sudo mv /var/lib/aide/aide.db.new.gz /var/lib/aide/aide.db.gz`.
3. Store a copy of `aide.db` + `/etc/aide/aide.conf` **offline/read-only** so an attacker cannot regenerate the baseline after tampering.
4. Run check: `sudo aide --check`.

---

## 10. Verification

1. **Auditd & Rules Loaded**:
   ```bash
   sudo auditctl -s
   # Expected: enabled 1, lost 0
   sudo auditctl -l
   # Expected: Lists all rules from 10-sea-baseline.rules
   ```
2. **Test `execve` & `auid` Attribution**:
   ```bash
   sudo id
   sudo ausearch -k exec_user -i -ts recent | tail -n 15
   # Expected: Shows SYSCALL execve with exe=/usr/bin/id, uid=root, auid=<your_user>
   ```
3. **AIDE Integrity Check**:
   ```bash
   sudo aide --check
   # Expected: Exit code 0, "AIDE found NO differences between database and filesystem."
   ```
4. **SIEM Forwarding**:
   ```bash
   logger -p authpriv.notice "SEA-SIEM-TEST-EVENT"
   # Verify arrival on SIEM collector and check local queue files if unreachable.
   ```

---

## 11. Troubleshooting

### 11.1 Structured 10-Step Engineering Diagnostic Method
1. **Define the Symptom**: Missing audit events, dropped logs (`lost > 0`), or AIDE false positives.
2. **Check Daemon State**: `systemctl status auditd rsyslog suricata`.
3. **Verify Kernel Audit Status**: `sudo auditctl -s` (is `enabled 0`? Is `lost` incrementing?).
4. **Inspect Loaded Rules & Precedence**: `sudo auditctl -l` (check if a `never,exit` rule precedes your `always,exit` rule).
5. **Check Rule Compilation**: `sudo augenrules --check` (did you edit `/etc/audit/rules.d/` without running `augenrules --load`?).
6. **Check Disk & Backlog Limits**: `df -h /var/log/audit`, `grep space_left /etc/audit/auditd.conf`.
7. **Inspect Service Logs**: `journalctl -u auditd -u rsyslog -n 50`.
8. **Verify Network & TLS to SIEM**: `openssl s_client -connect siem.internal.example:6514 -CAfile /etc/ssl/certs/siem-ca.crt`.
9. **Check Time Synchronization**: `chronyc tracking` / `timedatectl` (clock skew breaks SIEM correlation and TLS validation).
10. **Apply Fix & Validate**: Reload cleanly (`service auditd reload`—note `auditd` blocks `systemctl restart` by design on many distros; use `augenrules --load` or `service auditd restart` as root).

### 11.2 Real Failure Modes
- **`auditd` Backlog Overflow (`lost > 0`)**: High-frequency `execve` or `openat` rules overwhelm the default `320` or `64` buffer limit. *Fix*: Increase `-b 8192` (or `16384`) and exclude noisy system daemons (`-a never,exit -F exe=/usr/bin/noisy_agent`) *above* capture rules.
- **Immutable Lockout (`-e 2`)**: Deploying `-e 2` during active rule tuning blocks any further `auditctl` changes until reboot. *Fix*: Keep `-e 2` commented out during staging; enable only in final production baseline.
- **AIDE Alert Storm After Package Upgrades**: Normal `apt upgrade` / `dnf update` modifies binaries. *Fix*: Integrate `aide --update` into the authorized maintenance window and re-sign/store the new DB.

---

## 12. Security

- **Protecting Audit Logs**: Set `/var/log/audit/` to `0700` (`root:root`), `/var/log/audit/audit.log` to `0600`, and ship logs off-host immediately via TLS (`omfwd` / Wazuh agent) so local root compromise cannot erase historical evidence.
- **Fail-Closed vs Fail-Open Auditing**: `-f 2` (kernel panic on audit failure) is required only for high-assurance classified environments (CAPP/LSPP); for production availability, use `-f 1` with SIEM alerting on `auditd` stoppage or `lost > 0`.
- **Clean-Room DR Recovery**: Never restore production backups directly onto a suspected compromised host or without scanning for dormant persistence; restore into an isolated clean-room VPC/VLAN, rotate all SSH CAs, TLS keys, and service tokens, and verify checksums before cutover.

---

## 13. Advanced Engineering

- **eBPF vs `auditd` at Scale**: At >50,000 syscalls/sec, `auditd` Netlink serialization and string formatting consume significant CPU. **Tetragon** / **Falco** (eBPF ring buffers) filter events in kernel space and emit structured JSON with Kubernetes/cgroup metadata at a fraction of the overhead.
- **Suricata AF_PACKET Tuning**: Pin NIC RSS queues to dedicated CPU cores (`cpu-affinity` in `suricata.yaml`), enable `tpacket-v3` ring buffers, and disable NIC GRO/LRO offloading (`ethtool -K eth0 gro off lro off`) so Suricata inspects true wire packets.
- **Automated Incident Containment**: Integrate Wazuh/SIEM webhooks with `nftables` sets or cloud Security Groups to quarantine hosts exhibiting C2 beaconing while preserving memory and disk state for forensics.

---

## 14. Laboratory

### Lab 1: `auditd` Syscall Forensics, AIDE FIM, and Fault Injection

1. **Learning Objective**: Configure `auditd` and AIDE to detect unauthorized file tampering and privilege escalation, and diagnose injected rule-ordering and backlog faults.
2. **Required Knowledge**: Linux syscalls, `auditctl`, `ausearch`, `aide`, `systemctl`.
3. **Required Environment**: 1 Linux VM (Ubuntu 24.04 or RHEL 9) with `root`/sudo access.
4. **Network/System Topology**:
   ```
   [User: ops (uid=1000)] --(sudo)--> [execve / file write] --> [Kernel audit] --> [auditd] --> [/var/log/audit/audit.log]
   ```
5. **Addressing & Naming Plan**: Single host `sec-lab-01`, test user `ops` (`uid=1000`), monitored file `/etc/sea-secret.conf`.
6. **Initial Conditions**: Fresh VM with `auditd` and `aide` installed.
7. **Tasks**:
   - Create `/etc/sea-secret.conf` (`0600`, `root:root`) with dummy content.
   - Initialize AIDE database (`aideinit` / `aide --init`).
   - Add `/etc/audit/rules.d/10-sea-lab.rules` monitoring `/etc/sea-secret.conf` (`-w /etc/sea-secret.conf -p wa -k secret_tamper`) and user `execve` (`-a always,exit -F arch=b64 -S execve -F auid>=1000 -F auid!=unset -k exec_user`).
   - Load rules with `sudo augenrules --load`.
   - As `ops`, run `sudo sh -c 'echo "tampered" >> /etc/sea-secret.conf'`.
8. **Expected Behavior**: Both `ausearch` and `aide --check` detect the exact modification, attributing it to `auid=1000` (`ops`) even though `sudo` ran as `root`.
9. **Verification Commands & Expected Outputs**:
   - `sudo ausearch -k secret_tamper -i -ts recent` -> `type=SYSCALL ... auid=ops uid=root ... key=secret_tamper`.
   - `sudo aide --check` -> `Changed entries: f... .. .. .. : /etc/sea-secret.conf`.
10. **Failure Scenarios (Deliberate Fault Injection)**:
    - *Fault A*: Add `-a never,exit -F arch=b64 -S execve` at the **top** of `10-sea-lab.rules` and reload. Observe `exec_user` events disappearing.
    - *Fault B*: Edit `10-sea-lab.rules` directly without running `augenrules --load` (or edit `/etc/audit/audit.rules` directly and restart `auditd`).
    - *Fault C*: Set `-b 1` (tiny backlog) and generate a burst of `execve` calls (`for i in $(seq 1 500); do /bin/true; done`). Check `auditctl -s` for `lost > 0`.
11. **Systematic Troubleshooting Guide**:
    - Run `sudo auditctl -l` to inspect rule order (Fault A reveals `never,exit` shadowing `always,exit`).
    - Run `sudo augenrules --check` to detect unsynced `/etc/audit/rules.d/` vs `/etc/audit/audit.rules` (Fault B).
    - Run `sudo auditctl -s` to check `lost` counter (Fault C).
12. **Cleanup and Recovery**: Remove the `never,exit` rule, restore `-b 8192`, run `sudo augenrules --load`, and re-initialize AIDE after restoring `/etc/sea-secret.conf`.
13. **Further Experiments**: Configure `rsyslog` to forward `auditd` events via `audispd` syslog plugin to a second VM acting as a central log collector.

---

## 15. Assessment

Mapped to Competency Levels 1–5:
- **Level 1 (Foundational Recall)**: Explain the difference between `uid` and `auid`, list the 6 phases of PICERL, and state the Order of Volatility (RFC 3227).
- **Level 2 (Guided Implementation)**: Write an `audit.rules` entry to monitor modifications to `/etc/sudoers` and query the resulting events with `ausearch -i`.
- **Level 3 (Independent Analysis)**: Given an `ausearch` output showing a suspicious `execve` and an AIDE report showing a modified binary, reconstruct the attacker's timeline and identify the originating `auid`.
- **Level 4 (Fault Diagnosis & Forensics)**: Diagnose why `auditd` is dropping events (`lost > 0`) or why a `never,exit` rule is silencing detections, and perform a clean memory + read-only disk preservation workflow on a compromised VM.
- **Level 5 (System Design)**: Design an end-to-end detection and DR architecture combining `auditd`/eBPF, Suricata NIDS, TLS-authenticated SIEM forwarding, WORM/air-gapped backups, and a clean-room PICERL recovery runbook meeting a 15-minute RPO and 1-hour RTO.

---

## 16. References

1. **NIST SP 800-61 Rev. 2**: *Computer Security Incident Handling Guide* (National Institute of Standards and Technology, 2012).
2. **NIST SP 800-86**: *Guide to Integrating Forensic Techniques into Incident Response* (NIST, 2006).
3. **NIST SP 800-92**: *Guide to Computer Security Log Management* (NIST, 2006).
4. **NIST SP 800-34 Rev. 1**: *Contingency Planning Guide for Federal Information Systems* (NIST, 2010).
5. **RFC 3227**: *Guidelines for Evidence Collection and Archiving* (IETF, 2002).
6. **RFC 5424**: *The Syslog Protocol* (IETF, 2009).
7. **Linux Man-Pages**: `auditd(8)`, `auditctl(8)`, `ausearch(8)`, `aureport(8)`, `augenrules(8)`, `audit.rules(7)`, `auditd.conf(5)`, `aide(1)`, `aide.conf(5)`, `chattr(1)`.
8. **Upstream Documentation**: Suricata User Guide (OISF), Wazuh Documentation, Red Hat Enterprise Linux *Security Auditing* Guide.
