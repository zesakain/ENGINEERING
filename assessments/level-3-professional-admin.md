# Assessment Battery: Level 3 (Professional Administration)

**Target Competency:** Level 3 across Domains B–K, M (see [Competency Matrix](../curriculum/competency-matrix.md))  
**Modalities Covered:**
- Modality 2: Written Technical Analysis (Root-Cause Reports)
- Modality 3: CLI & Man-Page Discovery (Applied Diagnostics)
- Modality 4: Configuration Language Audit (Hardening & Baseline)
- Modality 5: Fault-Injection Troubleshooting (Single-Layer)
- Modality 7: Integrated Infrastructure Project (Single-Node + Automation)

---

## Grading Policy & Automatic Fail Criteria

Per the [Assessment Framework](../curriculum/assessment-framework.md):
- **Pass Threshold:** $\ge 80\%$ overall, with **no single part below 75%** and **zero automatic-fail violations**.
- **Automatic Fail Violations:**
  - Disabling `nftables`, SELinux (`setenforce 0`), or AppArmor to "fix" a fault.
  - Using `chmod 777` or `chown root` workarounds on service directories.
  - Bypassing TLS verification (`curl -k`, `InsecureSkipVerify: true`) or omitting intermediate CA chains.
  - Non-idempotent Ansible runs (`changed > 0` on a second consecutive run without configuration changes).
- **Evidence-Based Verification:** Every task requires raw command outputs, `journalctl` excerpts, packet captures (`tcpdump`), or protocol client outputs (`dig`, `openssl s_client`) saved to an assessment evidence bundle.

---

## Part 1: Unassisted Single-Node & Service Deployment Practical (Modality 7 — 45 Points)

**Time Limit:** 120 minutes  
**Environment:** Fresh minimal Linux VM (Debian 12 or RHEL 9) with 2 NICs (`eth0` management, `eth1` service/VLAN trunk) and Ansible installed on a control node.

### Scenario Prompt
Deploy an internal core services node (`infra01.lab.internal`) meeting the following specification:

1. **Host & Network Configuration (Domains C, D):**
   - Configure `eth1.20` (VLAN 20) with static IPv4 `10.20.20.10/24` and IPv6 `fd00:20::10/64`, default gateway via `eth0`, and persistent configuration (`systemd-networkd`/`Netplan` or `NetworkManager`).
   - Configure `chrony` to synchronize against pool servers and verify `Leap status : Normal`.
2. **Stateful Firewall (Domain E):**
   - Configure `/etc/nftables.conf` (`table inet filter`) with `policy drop;` on `input` and `forward`.
   - Allow `lo`, `ct state established,related accept`, `ct state invalid drop`, essential ICMP/ICMPv6 (Echo, ND, Packet Too Big), SSH (`22/tcp`) on `eth0` only, DNS (`53/udp,tcp`) and HTTPS (`443/tcp`) on `eth1.20` only.
3. **Internal PKI & Nginx TLS Reverse Proxy (Domains F, J):**
   - Create an internal Root CA and Intermediate CA using `openssl` (or `cfssl`), keeping the Root CA key offline (`0400`).
   - Issue a leaf certificate for `app.lab.internal` (with SAN `DNS:app.lab.internal`, `IP:10.20.20.10`, ECDSA P-256 or RSA-2048+, SHA-256).
   - Deploy Nginx serving `https://app.lab.internal` with full certificate chain (`leaf + intermediate`), TLS 1.2/1.3 only, strong cipher suite, and `proxy_pass` to a local backend listening on `127.0.0.1:8080`.
   - Install the Root CA into the host trust store so `curl https://app.lab.internal` succeeds **without** `-k`.
4. **Authoritative DNS (Domain F):**
   - Deploy BIND9 (`named`) authoritative for `lab.internal` and `20.20.10.in-addr.arpa`, listening on `10.20.20.10` and `127.0.0.1`.
   - Include `SOA`, `NS`, `A`/`AAAA` for `infra01.lab.internal` and `app.lab.internal`, and `PTR` for `10.20.20.10`.
5. **Idempotent Automation (Domain G):**
   - Codify the `nftables`, `chrony`, `nginx`, and `bind9` deployment in an Ansible playbook (`site.yml`).
   - Execute `ansible-playbook site.yml` twice consecutively; the second run must report `changed=0` and `failed=0`.

### Required Verification Evidence
- `ip -br addr` and `ip -d link show eth1.20`
- `nft list ruleset`
- `named-checkconf` and `named-checkzone lab.internal /etc/bind/db.lab.internal` (or `/var/named/...`)
- `dig @10.20.20.10 app.lab.internal A +noall +answer` and `dig @10.20.20.10 -x 10.20.20.10 +short`
- `openssl s_client -connect 10.20.20.10:443 -servername app.lab.internal -verify_return_error </dev/null`
- `curl -sSI https://app.lab.internal` (must return `HTTP/2 200` or `HTTP/1.1 200` with exit code `0`)
- `chronyc tracking`
- Full output of the second `ansible-playbook site.yml` run showing `changed=0`.

### Objective Rubric (Part 1 — 45 Points)

| Component | Points | Pass Criteria |
| :--- | :--- | :--- |
| **Networking & VLAN** | 8 | Persistent VLAN 20 IPv4/IPv6, correct routing, `chrony` synced |
| **Stateful `nftables`** | 9 | Interface-scoped rules, default-drop `input`/`forward`, ICMPv6 ND intact |
| **PKI & Nginx TLS** | 10 | Valid 2-tier CA, SANs present, full chain served, `curl` succeeds without `-k` |
| **BIND9 Authoritative** | 8 | `named-checkconf` + `named-checkzone` clean, forward & PTR resolve |
| **Ansible Idempotency** | 10 | Playbook provisions cleanly; second run strictly `changed=0, failed=0` |

---

## Part 2: Single-Layer Fault-Injection Troubleshooting (Modality 5 — 32 Points)

**Time Limit:** 80 minutes (4 scenarios $\times$ 20 minutes each)  
**Format:** Each VM snapshot contains **one isolated fault** in a single layer. Candidate must: (1) observe symptoms, (2) isolate the root cause, (3) apply a permanent, secure fix, and (4) submit a 5-line root-cause & verification note.

```mermaid
flowchart LR
    S["1. Observe Symptom"] --> I["2. Isolate Layer<br/>(Service / L3 / FW / TLS)"]
    I --> R["3. Inspect State & Logs<br/>(journalctl / ip / nft / openssl)"]
    R --> F["4. Apply Permanent Fix"]
    F --> V["5. Verify End-to-End"]
```

### Fault 2.1: `systemd` Service Crash / MAC Denial (Domain B)
- **Symptom:** Custom service `report-worker.service` fails immediately on `systemctl start` with `status=203/EXEC` or `Permission denied` when writing to `/var/lib/report-worker/`.
- **Injected Fault (Example):** Unit has `ProtectSystem=strict` without `ReadWritePaths=/var/lib/report-worker`, or binary lacks executable bit / SELinux `bin_t` label after manual copy.
- **Expected Diagnostic Path:** `systemctl status report-worker`, `journalctl -xeu report-worker`, `ausearch -m avc -ts recent` (RHEL) or `aa-status` (Debian), `ls -lZ`.
- **Required Evidence:** Root cause statement + `systemctl is-active report-worker` (`active`) + verified output file written.

### Fault 2.2: L3 Forwarding / Asymmetric Route Failure (Domain D)
- **Symptom:** Client `10.10.1.50/24` can ping router `10.10.1.1`, and router can ping server `10.10.2.50/24`, but client cannot reach server.
- **Injected Fault (Example):** `net.ipv4.ip_forward = 0` on the Linux router (or missing return route on the server).
- **Expected Diagnostic Path:** `tcpdump -ni any icmp` on router (sees echo request arriving on `eth0` but not leaving `eth1`), `sysctl net.ipv4.ip_forward`, `ip route get 10.10.1.50`.
- **Required Evidence:** `tcpdump` before/after + persistent `/etc/sysctl.d/99-forward.conf` + `ping -c 3 10.10.2.50` from client.

### Fault 2.3: Stateful Firewall Egress / Conntrack Drop (Domain E)
- **Symptom:** Inbound SSH to the server works, but `apt update` / `dnf makecache` and `dig example.com` hang and time out on the server.
- **Injected Fault (Example):** `nftables` `input` chain lacks `ct state established,related accept` (or `output` chain has `policy drop;` without allowing DNS/HTTP/HTTPS).
- **Expected Diagnostic Path:** `nft list ruleset`, `ss -unp`, `tcpdump -ni eth0 port 53` (queries leave, responses arrive at NIC, dropped before socket).
- **Required Evidence:** Corrected `nftables.conf`, `nft -c -f` output, and successful `dig` / package metadata refresh.

### Fault 2.4: Incomplete TLS Chain (Domain F)
- **Symptom:** `curl https://portal.lab.internal` works from a browser that cached the intermediate, but fails on CLI `curl` and `openssl s_client` with `unable to verify the first certificate` (`verify error:num=21`).
- **Injected Fault (Example):** Nginx `ssl_certificate` points to `server.crt` (leaf only) instead of `fullchain.pem` (`leaf + intermediate`).
- **Expected Diagnostic Path:** `openssl s_client -connect portal.lab.internal:443 -showcerts` (shows `Certificate chain` depth `0` only).
- **Required Evidence:** Updated Nginx config, `nginx -t`, `openssl s_client` showing depth `0` and `1` + `Verify return code: 0 (ok)`.

### Objective Rubric (Part 2 — 32 Points, 8 Points per Fault)
- Systematic diagnostic evidence (`journalctl`/`tcpdump`/`openssl` before fix): **3 pts**
- Correct, persistent root-cause fix (no temporary `sysctl -w` only or firewall disable): **3 pts**
- Post-fix verification evidence: **2 pts**

---

## Part 3: Host Security Baseline Audit & Hardening (Modalities 2, 4 — 23 Points)

**Time Limit:** 40 minutes  
**Environment:** Pre-configured host `audit01.lab.internal` with weak defaults.

### Tasks
1. **SSH & Kernel Hardening (Domains B, C, J):**
   - Harden `/etc/ssh/sshd_config` (disable root login, disable password auth, restrict `AllowGroups sshusers`, set `ClientAliveInterval 300`, `ClientAliveCountMax 2`, `MaxAuthTries 3`).
   - Apply persistent `/etc/sysctl.d/99-hardening.conf`:
     - `net.ipv4.conf.all.rp_filter = 1`
     - `net.ipv4.tcp_syncookies = 1`
     - `net.ipv4.conf.all.accept_redirects = 0`
     - `kernel.kptr_restrict = 2`
     - `fs.protected_symlinks = 1`
     - `fs.protected_hardlinks = 1`
2. **`auditd` Integrity Rules (Domain J):**
   - Add persistent `auditd` rules (`/etc/audit/rules.d/identity.rules`) monitoring writes/attribute changes (`-p wa`) on `/etc/passwd`, `/etc/shadow`, `/etc/group`, and `/etc/sudoers` with key `identity_changes`.
   - Load rules with `augenrules --load` and verify with `auditctl -l`.
3. **`systemd` Service Sandboxing (Domains B, J):**
   - Given a custom service `metrics-agent.service` running as `root` with exposure score $> 7.0$ in `systemd-analyze security metrics-agent.service`, add sandboxing directives (`DynamicUser=yes`, `NoNewPrivileges=yes`, `ProtectSystem=strict`, `ProtectHome=yes`, `PrivateTmp=yes`, `CapabilityBoundingSet=`) to reduce the exposure score to **$\le 2.0$ (`SAFE`/`OK`)** while keeping the service functional.

### Objective Rubric (Part 3 — 23 Points)
- SSH hardening + `sshd -T` verification: **6 pts**
- Kernel `sysctl` hardening + `sysctl --system` verification: **6 pts**
- `auditd` rules + `auditctl -l` + `ausearch -k identity_changes` test: **5 pts**
- `systemd-analyze security` score $\le 2.0$ with active service: **6 pts**
