# Milestone 16 — Full End-to-End Integration

> **Scope:** All Nusantara Nodes (`fw`, `int-mail`, `web-lb`, `web-01`, `web-02`, `client`)  
> **Primary OS:** Debian 12 (Bookworm)  
> **Bridge Mapping:** `vmbr1=MGMT`, `vmbr2=WAN`, `vmbr3=INT`, `vmbr4=DMZ`  
> **Verification Coverage:** All 25 End-to-End Integration Points  

---

## A. Learning Objective

By completing this milestone, you will validate the entire LKS 2026 Nusantara enterprise stack as a single cohesive system rather than isolated services. Specifically, you will:

1. Map and trace every cross-service dependency across the WAN (`vmbr2=WAN`), DMZ (`vmbr4=DMZ`), INT (`vmbr3=INT`), VPN (`tun0`), and MGMT (`vmbr1=MGMT`) planes.
2. Execute and interpret all **25 objective integration checks** spanning DNS, LDAP, PKI/TLS, HTTPS/HAProxy, `nftables` routing/NAT, OpenVPN, Postfix/Dovecot/Roundcube mail, Ansible idempotency, and MGMT TCP `9000` isolation.
3. Prove high availability (HAProxy backend failover) and security boundaries (WAN-to-INT isolation, MGMT plane restriction) without breaking production traffic.

---

## B. Prerequisites

All component milestones **M00 through M15** must be completed:
- **M00–M02:** Base Debian 12 nodes, static addressing across `vmbr1=MGMT`, `vmbr2=WAN`, `vmbr3=INT`, `vmbr4=DMZ`, `fw.nusantara.id` `nftables` & IPv4 forwarding.
- **M03:** `int-mail.nusantara.id` BIND9 authoritative forward & reverse zones.
- **M04:** `int-mail.nusantara.id` Internal PKI (`/opt/grading/ca/ca.pem`) & signed certificates.
- **M05–M06:** `int-mail.nusantara.id` OpenLDAP directory, `boaz` user, and POSIX/group entries.
- **M07–M08:** `web-lb.nusantara.id` HAProxy TLS termination & `web-01` / `web-02` Nginx backends.
- **M09–M10:** `fw.nusantara.id` OpenVPN server with LDAP auth & pushed routes/DNS.
- **M11–M12:** `int-mail.nusantara.id` Postfix (`587`), Dovecot (`993`), Roundcube webmail.
- **M13–M14:** Ansible control plane on `web-02.nusantara.id` (`172.20.0.15`, `vmbr1=MGMT`) managing users & Nginx idempotently + MGMT TCP `9000`.
- **M15:** `client.nusantara.id` (`boaz`, `ca.pem` trusted, OpenVPN connected).

---

## C. Problem Statement & Real-World Context

In real-world systems engineering, 90% of outages occur at **service boundaries**, not inside a single daemon. An Nginx server can pass `nginx -t` while returning `503` through HAProxy due to a firewall rule or health-check path mismatch; Postfix can listen on port `587` while rejecting mail because OpenLDAP TLS expired; Ansible can succeed on run 1 while breaking idempotency on run 2.

Full end-to-end integration testing replaces assumptions ("the service is running") with **protocol-level proof** across all 25 integration contracts.

---

## D. Core Concepts & Theory

### 1. Defense-in-Depth Plane Separation
The Nusantara architecture enforces strict separation across five network planes mapped to Proxmox bridges:
- **WAN (`vmbr2=WAN`, `200.200.200.0/24`):** Untrusted external network; only `fw.nusantara.id` (`200.200.200.254`) is exposed, permitting DNAT to DMZ HTTP/HTTPS (`80`/`443`) and OpenVPN (`1194/udp`).
- **DMZ (`vmbr4=DMZ`, `10.0.2.0/24`):** Semi-trusted perimeter hosting `web-lb` (`10.0.2.10`), `web-01` (`10.0.2.11`), and `web-02` (`10.0.2.12`).
- **INT (`vmbr3=INT`, `10.0.1.0/24`):** Trusted core hosting `int-mail` (`10.0.1.10`, BIND9, OpenLDAP, CA, Postfix/Dovecot/Roundcube). Unreachable directly from `vmbr2=WAN`.
- **VPN (`tun0`, `10.0.10.0/24`):** Authenticated road-warrior tunnel on `fw.nusantara.id` granting controlled access to DMZ and INT.
- **MGMT (`vmbr1=MGMT`, `172.20.0.0/24`):** Out-of-band administration plane for SSH, Ansible, CA distribution, and monitoring/TCP `9000`.

### 2. Dependency Chains & Blast Radius
Every user-facing workflow is a Directed Acyclic Graph (DAG) of dependencies:
- **Webmail (`int-mail.nusantara.id`):** `OpenVPN (UDP 1194 + LDAP)` -> `BIND9 (10.0.1.10)` -> `CA Trust (ca.pem)` -> `HAProxy (443)` -> `Roundcube (Nginx/PHP)` -> `Dovecot (IMAPS 993)` + `Postfix (587)` -> `OpenLDAP (389/636)`.

---

## E. Architecture & Data Flow

### Complete LKS 2026 Service Dependency Map

```mermaid
flowchart TB
    subgraph ClientPlane["vmbr2=WAN / Client Plane (200.200.200.0/24)"]
        CLIENT["client.nusantara.id<br/>200.200.200.25400<br/>ca.pem trusted | tun0: 10.0.10.x"]
    end

    subgraph Perimeter["Gateway & Firewall (fw.nusantara.id)"]
        NFT["nftables<br/>prerouting DNAT | forward | postrouting MASQ"]
        OVPN["OpenVPN Server<br/>UDP 1194 | tun0: 10.0.10.1"]
    end

    subgraph DMZ["vmbr4=DMZ (10.0.2.0/24)"]
        DNS["int-mail.nusantara.id (BIND9)<br/>10.0.1.10:53<br/>Forward & Reverse Zones"]
        HAPROXY["web-lb.nusantara.id (HAProxy)<br/>10.0.2.10:80/443<br/>TLS Termination & LB"]
        WEBDMZ1["web-01 (Nginx)<br/>10.0.2.11:80"]
        WEBDMZ2["web-02 (Nginx)<br/>10.0.2.12:80"]
    end

    subgraph INT["vmbr3=INT (10.0.1.0/24)"]
        LDAP["int-mail.nusantara.id (OpenLDAP)<br/>10.0.1.10:389/636<br/>dc=nusantara,dc=id"]
        WEBINT["web-lb.nusantara.id (Nginx)<br/>10.0.2.10:80"]
        MAIL["int-mail.nusantara.id<br/>10.0.1.10<br/>Postfix 587 | Dovecot 993 | Roundcube"]
    end

    subgraph MGMT["vmbr1=MGMT (172.20.0.0/24)"]
        CA["int-mail.nusantara.id<br/>Internal Root CA"]
        ANSIBLE["web-02.nusantara.id<br/>Ansible Control + TCP 9000"]
    end

    CLIENT -- "WAN HTTPS 80/443" --> NFT
    CLIENT -- "VPN UDP 1194" --> OVPN
    NFT -- "DNAT 80/443" --> HAPROXY
    OVPN -- "Auth User" --> LDAP
    OVPN -- "Push DNS 10.0.1.10 + Routes" --> CLIENT
    CLIENT -- "DNS Queries (tun0)" --> DNS

    HAPROXY -- "HTTP 80 LB + Health Check" --> WEBDMZ1
    HAPROXY -- "HTTP 80 LB + Health Check" --> WEBDMZ2
    HAPROXY -- "ACL: www.int.nusantara.id" --> WEBINT
    HAPROXY -- "ACL: int-mail.nusantara.id" --> MAIL

    MAIL -- "SASL / User Lookup" --> LDAP
    MAIL -- "DNS MX / PTR" --> DNS

    CA -. "Signs X.509 Certs" .-> HAPROXY
    CA -. "Signs X.509 Certs" .-> OVPN
    CA -. "Signs X.509 Certs" .-> LDAP
    CA -. "Signs X.509 Certs" .-> MAIL
    CA -. "Trust Anchor (ca.pem)" .-> CLIENT

    ANSIBLE -. "SSH + Playbooks (vmbr1=MGMT)" .-> DMZ
    ANSIBLE -. "SSH + Playbooks (vmbr1=MGMT)" .-> INT
    ANSIBLE -. "TCP 9000 MGMT Service" .-> ClientPlane
```

---

## F. Step-by-Step Implementation (The 25 Integration Checks)

Execute these 25 checks sequentially from `client.nusantara.id` (with OpenVPN active) or from the designated control/gateway host as noted.

### Group 1: DNS Resolution (Checks 1–3)

1. **Check 1 — DNS Authoritative Response:**
   ```bash
   dig @10.0.1.10 nusantara.id SOA +norecurse +noall +answer +authority
   dig @10.0.1.10 int.nusantara.id NS +norecurse
   ```
   - *Pass:* `aa` (Authoritative Answer) flag set, `NOERROR`, SOA MNAME `int-mail.nusantara.id.`.
   - *Diagnostic Reasoning & Trade-offs:* `+norecurse` forces BIND9 to answer strictly from local authoritative zone memory rather than forwarding/recursing. If `aa` is missing, `ns1` is acting as a caching forwarder or failed to load the zone. Using `+norecurse` avoids false positives from stale cache entries.

2. **Check 2 — DNS Forward Resolution:**
   ```bash
   for h in www.nusantara.id www.int.nusantara.id int-mail.nusantara.id int-mail.nusantara.id; do
     echo -n "$h -> "; dig @10.0.1.10 +short "$h"
   done
   ```
   - *Pass:* Each FQDN resolves to its expected `vmbr4=DMZ` / `vmbr3=INT` IP without `NXDOMAIN` or `SERVFAIL`.
   - *Diagnostic Reasoning & Trade-offs:* Querying `@10.0.1.10` explicitly isolates BIND9 correctness from `/etc/resolv.conf` hook behavior (tested separately in Check 18). If `@10.0.1.10` succeeds while bare `dig` fails, the fault is in OpenVPN's `update-resolv-conf` hook, not BIND9.

3. **Check 3 — DNS Reverse PTR Resolution:**
   ```bash
   dig @10.0.1.10 -x 10.0.1.10 +short
   dig @10.0.1.10 -x 10.0.1.10 +short
   dig @10.0.1.10 -x 10.0.1.10 +short
   ```
   - *Pass:* Returns canonical FQDNs (`int-mail.nusantara.id.`, `int-mail.nusantara.id.`, `int-mail.nusantara.id.`).
   - *Diagnostic Reasoning & Trade-offs:* Postfix, OpenSSH, and SASL/Kerberos rely on PTR records for peer identity validation and anti-spam checks. A common failure is omitting the trailing dot `.` in `db.10.0.1`, causing BIND9 to append `.1.0.10.in-addr.arpa`.

### Group 2: OpenLDAP Directory (Checks 4–6)

4. **Check 4 — LDAP Bind (TLS/StartTLS):**
   ```bash
   ldapwhoami -H ldaps://int-mail.nusantara.id -D "uid=boaz,ou=People,dc=nusantara,dc=id" -w 'Skill39!'
   ```
   - *Pass:* `dn:uid=boaz,ou=People,dc=nusantara,dc=id`.
   - *Diagnostic Reasoning & Trade-offs:* Using `ldaps://` (port `636`) proves simultaneously that DNS resolves `int-mail.nusantara.id`, `gw` forwards `tun0 -> vmbr3=INT`, `slapd` has `ldaps:///` enabled, `slapd` can read its TLS key, and `boaz`'s `userPassword` hash matches `Skill39!`. Testing with `-x` anonymous search alone would miss broken password hashes and ACLs.

5. **Check 5 — LDAP Search:**
   ```bash
   ldapsearch -x -H ldaps://int-mail.nusantara.id -b "dc=nusantara,dc=id" "(uid=boaz)" cn mail uidNumber
   ```
   - *Pass:* Returns `boaz` entry with `mail: boaz@nusantara.id` and `result: 0 Success`.
   - *Diagnostic Reasoning & Trade-offs:* Verifies the directory schema attributes (`mail`, `uidNumber`) consumed by Dovecot (`user_attrs`), Postfix (`virtual_mailbox_maps`), and NSS/PAM.

6. **Check 6 — LDAP Group Membership:**
   ```bash
   ldapsearch -x -H ldaps://int-mail.nusantara.id -b "ou=Groups,dc=nusantara,dc=id" "(memberUid=boaz)" cn
   ```
   - *Pass:* Returns expected group(s) (e.g., `cn: sysadmin` or `cn: vpnusers`).
   - *Diagnostic Reasoning & Trade-offs:* Confirms `posixGroup` (`memberUid`) vs. `groupOfNames` (`member`) schema alignment. A mismatch here silently breaks group-gated VPN/SSH access even when Check 4 succeeds.

### Group 3: PKI & TLS Trust (Checks 7–8)

7. **Check 7 — Internal CA Trust Chain:**
   ```bash
   openssl verify /etc/ssl/certs/nusantara-ca.pem
   ```
   - *Pass:* `OK` (exit code `0`).
   - *Diagnostic Reasoning & Trade-offs:* Proves `/usr/local/share/ca-certificates/nusantara-ca.crt` was compiled by `update-ca-certificates` into `/etc/ssl/certs/` with a valid subject-hash symlink. Testing only with `curl -k` hides this failure entirely.

8. **Check 8 — TLS Certificate SAN & Validity:**
   ```bash
   echo | openssl s_client -connect www.int.nusantara.id:443 -servername www.int.nusantara.id 2>/dev/null | \
     openssl x509 -noout -subject -dates -ext subjectAltName
   ```
   - *Pass:* `Verify return code: 0 (ok)`, valid `notBefore`/`notAfter`, SAN includes `DNS:www.int.nusantara.id`.
   - *Diagnostic Reasoning & Trade-offs:* `-servername` sends TLS SNI so HAProxy selects the matching certificate. Modern clients (RFC 6125) ignore `CN` and validate `subjectAltName`; inspecting SAN directly catches wildcard/missing-SAN errors before browsers reject them.

### Group 4: HTTPS & HAProxy Load Balancing (Checks 9–12)

9. **Check 9 — HTTPS `www.nusantara.id`:**
   ```bash
   curl -fsS -I https://www.nusantara.id
   ```
   - *Pass:* `HTTP/2 200` (or `HTTP/1.1 200 OK`) with zero TLS errors.
   - *Diagnostic Reasoning & Trade-offs:* `-f` forces `curl` to exit `22` on HTTP `4xx`/`5xx` (preventing false `PASS` on HAProxy `503` pages), while `-S` surfaces TLS/DNS errors even under `-s`.

10. **Check 10 — HTTP-to-HTTPS Redirect:**
    ```bash
    curl -sI http://www.nusantara.id | grep -iE 'HTTP/|Location:'
    ```
    - *Pass:* `301 Moved Permanently` (or `308`) with `Location: https://www.nusantara.id/`.
    - *Diagnostic Reasoning & Trade-offs:* We intentionally omit `-L` (follow redirects) here so `curl` stops at the first hop and proves HAProxy's `http-request redirect scheme https` rule is active rather than serving cleartext HTTP.

11. **Check 11 — HAProxy Load Balancing & Headers:**
    ```bash
    for i in 1 2 3 4; do curl -fsS https://www.nusantara.id | grep -i "server"; done
    ```
    - *Pass:* Responses alternate between `web-01` and `web-02` (or HAProxy stats/headers confirm active backends).
    - *Diagnostic Reasoning & Trade-offs:* A single `curl` cannot detect a dead or drained secondary backend (`web-02`). Four sequential requests exercise round-robin distribution across `10.0.2.11` and `10.0.2.12`.

12. **Check 12 — HAProxy Backend Failover:**
    ```bash
    # On web-01:
    sudo systemctl stop nginx
    # On client:
    for i in 1 2 3 4; do curl -fsS -o /dev/null -w "%{http_code}\n" https://www.nusantara.id; done
    # Restore web-01:
    sudo systemctl start nginx
    ```
    - *Pass:* All 4 requests return `200` (zero `502`/`503` after health check marks `web-01` `DOWN`).
    - *Diagnostic Reasoning & Trade-offs:* Proves `option httpchk` + `inter`/`fall` timers actively remove failed backends. Trade-off: stopping `nginx` briefly tests real L7 health checking, whereas `systemctl status haproxy` only proves HAProxy's master process is alive.

### Group 5: `nftables` Firewall & NAT (Checks 13–15)

13. **Check 13 — `nftables` Forward Chain & Zone Isolation:**
    ```bash
    # From WAN (with VPN disconnected on client):
    nc -zv -w 2 10.0.1.10 389   # Must time out / be dropped
    # On fw.nusantara.id:
    sudo nft list chain inet filter forward
    ```
    - *Pass:* `vmbr2=WAN` -> `vmbr3=INT` direct traffic is dropped; `tun0` -> `vmbr3=INT` and `vmbr2=WAN` -> `vmbr4=DMZ` (`80`/`443`) are accepted.
    - *Diagnostic Reasoning & Trade-offs:* Positive tests alone cannot prove security; negative testing from `vmbr2=WAN` with VPN disconnected proves `policy drop` is enforced and `10.0.1.0/24` is not leaked. `-w 2` bounds the timeout so scripts don't hang on silent `drop`.

14. **Check 14 — `nftables` Masquerade (SNAT):**
    ```bash
    sudo nft list chain ip nat postrouting
    ```
    - *Pass:* `masquerade` rule present on WAN `oifname`, allowing outbound replies/NAT.
    - *Diagnostic Reasoning & Trade-offs:* Without `masquerade` on `vmbr2=WAN`, RFC 1918 source IPs (`10.0.1.x`, `10.0.2.x`) leak onto `200.200.200.0/24` and return packets are unroutable.

15. **Check 15 — `nftables` DNAT (Port Forwarding):**
    ```bash
    sudo nft list chain ip nat prerouting
    # From client with VPN disconnected:
    curl -fsS -I --resolve www.nusantara.id:443:200.200.200.254 https://www.nusantara.id
    ```
    - *Pass:* `prerouting` DNATs `200.200.200.254:80/443` to `10.0.2.10:80/443`.
    - *Diagnostic Reasoning & Trade-offs:* Testing with VPN disconnected and `--resolve ...:200.200.200.254` proves external WAN users reach `web-lb.nusantara.id` (`vmbr4=DMZ`) via DNAT without needing OpenVPN.

### Group 6: OpenVPN Tunnel & Routing (Checks 16–18)

16. **Check 16 — OpenVPN Connect & Tunnel Interface:**
    ```bash
    ip -4 addr show tun0
    ```
    - *Pass:* `tun0` UP with `10.0.10.x` address.
    - *Diagnostic Reasoning & Trade-offs:* Confirms kernel `/dev/net/tun` allocation and `ifconfig` push from `fw.nusantara.id`.

17. **Check 17 — OpenVPN LDAP Authentication:**
    ```bash
    sudo journalctl -u openvpn-server@server -n 30 --no-pager | grep -i boaz
    ```
    - *Pass:* Logs show `boaz` authenticated successfully via LDAP/PAM plugin.
    - *Diagnostic Reasoning & Trade-offs:* Proves the tunnel authenticated against OpenLDAP (`10.0.1.10`) rather than falling back to a static local `/etc/passwd` user.

18. **Check 18 — OpenVPN Routing & Post-VPN DNS:**
    ```bash
    ip route | grep tun0
    dig +short www.int.nusantara.id
    ```
    - *Pass:* `10.0.2.0/24` and `10.0.1.0/24` via `tun0`; bare `dig` uses `10.0.1.10` and resolves internal names.
    - *Diagnostic Reasoning & Trade-offs:* Unlike Check 2 (`@10.0.1.10`), bare `dig` tests the OS resolver (`/etc/resolv.conf` or `systemd-resolved`), proving OpenVPN's `up` hook succeeded.

### Group 7: Mail Stack — Postfix, Dovecot, Roundcube (Checks 19–22)

19. **Check 19 — SMTP Submission (Port 587 + STARTTLS + Auth):**
    ```bash
    swaks --to boaz@nusantara.id --from boaz@nusantara.id \
      --server int-mail.nusantara.id:587 -tls \
      --auth PLAIN --auth-user boaz --auth-password 'Skill39!' \
      --body "LKS2026 Integration Test"
    ```
    - *Pass:* `250 2.0.0 Ok: queued as ...` after `STARTTLS` and `235 2.7.0 Authentication successful`.
    - *Diagnostic Reasoning & Trade-offs:* Exercises the full submission pipeline: DNS -> TCP `587` -> `STARTTLS` cert -> Postfix SASL via Dovecot auth socket -> OpenLDAP bind -> Postfix queue acceptance.

20. **Check 20 — Postfix Queue & Mailbox Delivery:**
    ```bash
    # On int-mail.nusantara.id:
    mailq
    ls -la /var/mail/vhosts/nusantara.id/boaz/Maildir/new/
    ```
    - *Pass:* Queue is empty; new message file exists in `Maildir/new/` (or `cur/`).
    - *Diagnostic Reasoning & Trade-offs:* `250 Ok: queued` in Check 19 only proves Postfix accepted the message; Check 20 proves Dovecot LMTP (`private/dovecot-lmtp`) actually delivered it to `vmail`-owned `Maildir`.

21. **Check 21 — IMAPS (Port 993) via Dovecot:**
    ```bash
    openssl s_client -connect int-mail.nusantara.id:993 -quiet <<'EOF'
    a1 LOGIN boaz Skill39!
    a2 LIST "" "*"
    a3 LOGOUT
    EOF
    ```
    - *Pass:* `a1 OK Logged in` and `a2 OK List completed` showing `INBOX`.
    - *Diagnostic Reasoning & Trade-offs:* Decouples Dovecot IMAPS + `Maildir` permissions from Roundcube PHP/Nginx. If Check 21 passes while Check 22 fails, the fault is isolated to Roundcube/PHP-FPM/HAProxy.

22. **Check 22 — Roundcube Webmail End-to-End:**
    ```bash
    curl -fsS -I https://int-mail.nusantara.id/
    ```
    - *Pass:* `HTTP/2 200`; interactive login as `boaz@nusantara.id` / `Skill39!` displays Inbox with the test email.
    - *Diagnostic Reasoning & Trade-offs:* Validates the complete user-facing webmail stack over HTTPS through HAProxy.

### Group 8: Ansible & Management Plane (Checks 23–25)

23. **Check 23 — Ansible Idempotency & User Provisioning:**
    ```bash
    # On web-02.nusantara.id (vmbr1=MGMT):
    ansible-playbook -i inventory/hosts.ini site.yml --tags users
    ```
    - *Pass:* Second run reports `changed=0`, `failed=0`.
    - *Diagnostic Reasoning & Trade-offs:* Non-idempotent playbooks (`changed>0` on re-run) overwrite manual hotfixes or restart services unnecessarily during routine runs.

24. **Check 24 — Ansible Nginx Deployment:**
    ```bash
    ansible-playbook -i inventory/hosts.ini site.yml --tags nginx
    ansible web -i inventory/hosts.ini -b -m command -a "nginx -t"
    ```
    - *Pass:* `changed=0` on re-run; `nginx -t` returns `syntax is ok` / `test is successful`.
    - *Diagnostic Reasoning & Trade-offs:* Combines configuration convergence (`changed=0`) with daemon-level syntax validation (`nginx -t`) across all web nodes.

25. **Check 25 — Management Plane TCP 9000 Reachability:**
    ```bash
    # From MGMT network (vmbr1=MGMT, 172.20.0.16):
    nc -zv -w 2 172.20.0.15 9000
    # From WAN (vmbr2=WAN, must be blocked):
    nc -zv -w 2 200.200.200.254 9000
    ```
    - *Pass:* Succeeds on `172.20.0.0/24` (`vmbr1=MGMT`); blocked/refused from `vmbr2=WAN` / `vmbr4=DMZ`.
    - *Diagnostic Reasoning & Trade-offs:* Proves out-of-band management services remain reachable on `vmbr1=MGMT` while remaining invisible to untrusted `vmbr2=WAN`.

---

## G. Command Anatomy

### 1. `dig` (Domain Information Groper)

#### A. Problem & Motivation
High-level tools like `ping` and `curl` use the OS stub resolver (`nsswitch.conf` + `/etc/resolv.conf` + `/etc/hosts`), which hides which DNS server answered, whether the response was authoritative or cached, and what record types (`SOA`, `NS`, `MX`, `PTR`) exist. `dig` speaks the DNS wire protocol directly to any specified nameserver.

#### B. Command Identity
- **Binary:** `/usr/bin/dig`
- **Package:** `dnsutils` (Debian `main`; `bind-utils` on RHEL)
- **Upstream:** Internet Systems Consortium (ISC BIND 9)

#### C. Syntax Grammar
```text
dig [@server] [name] [type] [+queryopt...]
```

#### D. Token-by-Token Explanation
```bash
dig @10.0.1.10 nusantara.id SOA +norecurse +noall +answer +authority
```

| Token | Role | Explanation |
| :--- | :--- | :--- |
| `dig` | DNS client | Sends raw UDP/TCP port `53` DNS queries and prints decoded resource records |
| `@10.0.1.10` | Target server | Bypasses `/etc/resolv.conf` and queries `int-mail.nusantara.id` directly |
| `nusantara.id` | QNAME | Domain name to query |
| `SOA` | QTYPE | Requests Start of Authority record (MNAME, RNAME, Serial, Timers) |
| `+norecurse` | Header flag | Clears `RD` (Recursion Desired) bit; tests authoritative local zone data only |
| `+noall` | Output filter | Suppresses all default output sections so only explicitly enabled sections print |
| `+answer` | Output filter | Re-enables the `ANSWER` section |
| `+authority` | Output filter | Re-enables the `AUTHORITY` section (useful for `NXDOMAIN` SOA inspection) |

#### E. Engineering Decision Analysis
- **`dig @10.0.1.10` vs. `nslookup` / `getent hosts`:** `getent hosts` reads `/etc/hosts` first and masks broken DNS; `nslookup` lacks granular `+norecurse` and section-filtering flags. `dig` is the industry standard for DNS protocol proof.
- **`+short` vs. full output:** `+short` is ideal for `for`-loop scripts, but hides the `status: NXDOMAIN` vs. `SERVFAIL` header and `aa` flag. Use full output (or `+comments`) when diagnosing failures.

#### F. I/O Semantics
- **Input:** CLI arguments, `/etc/resolv.conf` (if `@server` is omitted).
- **Output:** Decoded DNS packet sections to `stdout`; network timeouts to `stdout`/`stderr`.
- **Side Effects:** None (read-only DNS query).
- **Exit Status:** `0` if a DNS response was received (even `NXDOMAIN` or `SERVFAIL`!); `9` on no reply / timeout; `10` on internal error.

#### G. Reproducible Execution & Observation
```bash
$ dig @10.0.1.10 nusantara.id SOA +norecurse +noall +answer
nusantara.id.           86400   IN      SOA     int-mail.nusantara.id. admin.nusantara.id. 2026112901 3600 600 604800 300
```

#### H. Variations & Counterexamples
- **Valid (Reverse PTR):** `dig @10.0.1.10 -x 10.0.1.10 +short` (automatically converts IP to `30.1.0.10.in-addr.arpa`).
- **Counterexample (Assuming `exit 0` means record exists):** `dig @10.0.1.10 nonexistent.nusantara.id` exits `0` even on `NXDOMAIN`! Integration scripts must check `[ -n "$(dig +short ...)" ]` or `grep -q "status: NOERROR"`.

#### I. Verification & Troubleshooting
- `connection timed out; no servers could be reached` -> `tun0` down, `nftables` blocking UDP/TCP `53`, or `named` stopped.
- `status: SERVFAIL` -> BIND9 failed to load zone (`named-checkzone`) or recursive forwarder unreachable.

#### J. Discovery & Transfer
- `man 1 dig`, `dig -h`
- **Distro Transfer:** Package is `dnsutils` on Debian/Ubuntu and `bind-utils` on RHEL/Rocky/AlmaLinux.

---

### 2. `swaks` (Swiss Army Knife for SMTP)

#### A. Problem & Motivation
Testing Postfix submission (`587`) + `STARTTLS` + `AUTH PLAIN` manually with `telnet` or `openssl s_client` requires Base64-encoding `\0boaz\0Skill39!` by hand and typing raw SMTP verbs. `swaks` automates the entire SMTP/ESMTP state machine while printing every protocol line for deterministic verification.

#### B. Command Identity
- **Binary:** `/usr/bin/swaks` (Perl script)
- **Package:** `swaks` (Debian `main`; EPEL on RHEL)
- **Upstream:** John Jetmore (`jetmore.org/john/code/swaks/`)

#### C. Syntax Grammar
```text
swaks --to <addr> --from <addr> --server <host[:port]> [-tls|-tlsc] [--auth <mech>] [--auth-user <user>] [--auth-password <pass>]
```

#### D. Token-by-Token Explanation
```bash
swaks --to boaz@nusantara.id --from boaz@nusantara.id \
  --server int-mail.nusantara.id:587 -tls \
  --auth PLAIN --auth-user boaz --auth-password 'Skill39!' \
  --body "LKS2026 Integration Test"
```

| Token | Role | Explanation |
| :--- | :--- | :--- |
| `swaks` | SMTP test tool | Executes ESMTP dialog and reports exact server response codes |
| `--to` / `--from` | Envelope addresses | Sets `RCPT TO` and `MAIL FROM` SMTP envelope |
| `--server ...:587` | Target MSA | Connects to Postfix submission port `587` |
| `-tls` | Explicit STARTTLS | Connects in plaintext, issues `EHLO`, then upgrades via `STARTTLS` before `AUTH` |
| `--auth PLAIN` | SASL mechanism | Negotiates `AUTH PLAIN` over the encrypted TLS channel |
| `--auth-user` / `--auth-password` | Credentials | Base64-encoded by `swaks` and verified by Postfix -> Dovecot -> OpenLDAP |
| `--body "..."` | Payload | Supplies deterministic message body for `Maildir` verification |

#### E. Engineering Decision Analysis
- **`-tls` (STARTTLS on `587`) vs. `-tlsc` (implicit TLS on `465`):** Port `587` (RFC 6409) requires `STARTTLS` before authentication; `-tlsc` attempts an immediate TLS ClientHello and fails on port `587`.
- **Single-quoting `'Skill39!'`:** Prevents bash history expansion on `!` (`Skill39!`), which would otherwise corrupt the password in interactive shells.

#### F. I/O Semantics
- **Input:** CLI flags and optional `--body`.
- **Output:** Full bidirectional SMTP transcript (`===` connection, `->` client, `<-` server) to `stdout`/`stderr`.
- **Side Effects:** Enqueues a real email in Postfix if `250 2.0.0 Ok` is reached.
- **Exit Status:** `0` on `250 Ok`; non-zero on TCP/TLS/AUTH failure (e.g., `28` authentication failure, `29` STARTTLS failure).

#### G. Reproducible Execution & Observation
```text
=== Trying int-mail.nusantara.id:587...
=== Connected to int-mail.nusantara.id.
<-  220 int-mail.nusantara.id ESMTP Postfix (Debian/GNU)
 -> EHLO client.nusantara.id
<-  250-int-mail.nusantara.id
<-  250-STARTTLS
 -> STARTTLS
<-  220 2.0.0 Ready to start TLS
=== TLS started with cipher TLSv1.3:TLS_AES_256_GCM_SHA384:256
 ~> AUTH PLAIN ...
<~  235 2.7.0 Authentication successful
 ~> DATA
<~  250 2.0.0 Ok: queued as 8F3A14021B
```

#### H. Variations & Counterexamples
- **Valid (Skip Data/Quit after Auth):** `swaks --server int-mail.nusantara.id:587 -tls --auth PLAIN --auth-user boaz --auth-password 'Skill39!' --quit-after AUTH` (tests auth without sending mail).
- **Counterexample (Unquoted `!` in Bash):** `--auth-password Skill39!` triggers bash event-not-found or substitutes the previous command.

#### I. Verification & Troubleshooting
- `535 5.7.8 Authentication failed` -> Check Postfix `smtpd_sasl_path`, Dovecot `auth` socket, and OpenLDAP bind.
- `STARTTLS` rejected -> Postfix `smtpd_tls_cert_file` / key permissions or missing `smtpd_tls_security_level = encrypt`.

#### J. Discovery & Transfer
- `man 1 swaks`, `swaks --help`
- **Distro Transfer:** Debian `main` (`apt install swaks`); RHEL requires EPEL (`dnf install swaks`).

---

## H. Configuration Anatomy

### 1. Integration Verification Script (`/usr/local/bin/lks2026-verify.sh`)

#### Character-Level Anatomy
```bash
#!/usr/bin/env bash
set -euo pipefail

PASS=0
FAIL=0

check() {
  local name="$1"; shift
  if "$@" >/dev/null 2>&1; then
    printf '[PASS] %s\n' "$name"
    PASS=$((PASS + 1))
  else
    printf '[FAIL] %s\n' "$name"
    FAIL=$((FAIL + 1))
  fi
}

check "DNS SOA"   bash -c 'dig @10.0.1.10 nusantara.id SOA +norecurse +comments | grep -q "flags:.*aa"'
check "HTTPS DMZ" curl -fsS -I https://www.nusantara.id
check "HTTPS INT" curl -fsS -I https://www.int.nusantara.id
check "Mail Web"  curl -fsS -I https://int-mail.nusantara.id/

printf '\nSummary: %d passed, %d failed\n' "$PASS" "$FAIL"
[ "$FAIL" -eq 0 ]
```
- **Shebang (`#!/usr/bin/env bash`):** Portable PATH lookup for `bash` (avoids hardcoding `/bin/bash` across distros).
- **`set -euo pipefail`:**
  - `-e` (`errexit`): Aborts on uncaught non-zero exit (inside `if "$@"`, `-e` is safely suppressed so `check` can count failures!).
  - `-u` (`nounset`): Aborts on undefined variable typos (`$FAL` instead of `$FAIL`).
  - `-o pipefail`: Causes pipelines (`dig ... | grep -q ...`) to fail if `dig` times out, rather than masking it with `grep`'s exit code.
- **Quoting (`"$1"`, `"$name"`, `"$@"`):** Double-quoting `"$@"` preserves argument boundaries (e.g., strings with spaces); omitting quotes splits arguments on `$IFS`.
- **`[ "$FAIL" -eq 0 ]`:** Final line sets the script's exit code (`0` only when all checks pass), enabling CI/CD and competition grading.

#### Semantic-Level Anatomy
- **Read-Only Discipline:** Integration scripts should be non-destructive (using `HEAD` requests, `+norecurse` DNS queries, and `--quit-after AUTH` for `swaks`) so they can run repeatedly without mutating production state.
- **Pipeline Trap:** Remember that `grep -q` exits `1` when no match is found; never place `grep -q` bare under `set -e` outside an `if` condition.

### 2. Stack-Wide Configuration Validation Contracts
Before reloading any service during integration:
- **`/etc/nftables.conf` (`fw.nusantara.id`):** `sudo nft -c -f /etc/nftables.conf` (validates `inet filter` and `ip nat` syntax without mutating kernel tables).
- **`/etc/haproxy/haproxy.cfg` (`web-lb.nusantara.id`):** `sudo haproxy -c -f /etc/haproxy/haproxy.cfg` (validates `frontend`/`backend` ACLs and TLS PEM paths).
- **`/etc/bind/named.conf.local` (`int-mail.nusantara.id`):** `sudo named-checkconf -z` (parses `named.conf` *and* loads every declared zone file).
- **`/etc/postfix/main.cf` & `/etc/dovecot/conf.d/` (`int-mail.nusantara.id`):** `sudo postconf -n` and `sudo doveconf -n` (prints active non-default parameters and flags syntax errors).

##### Directive-by-Directive Engineering Breakdown (Full Integration Architecture)

1. **`set -euo pipefail` (Bash Verification Guard)**
   - **What it controls:** Strict execution semantics for integration test scripts.
   - **Clause analysis:**
     - `-e` (`errexit`): Immediately aborts script execution if any command returns a non-zero exit status, except when part of an explicit test conditional like `if "$@"`.
     - `-u` (`nounset`): Treats any reference to an unset environment variable as an error, terminating immediately to prevent silent failure cascades.
     - `-o pipefail`: Forces pipelines to return the exit code of the *rightmost failing command*. In `dig ... | grep -q ...`, if `dig` times out (exit code 9), the pipeline returns 9 rather than 0!

2. **`check() { local name="$1"; shift; if "$@" ... }`**
   - **What it controls:** Non-destructive integration test harness.
   - **Mechanism:** Captures the test label in `$1`, shifts the argument array left, and executes the remaining argument vector `"$@"`.
   - **Whitespace preservation:** Double-quoting `"$@"` preserves multi-token parameters and flags, allowing complex commands like `curl -fsS -I https://www.nusantara.id` to be passed without shell word-splitting.

3. **`[ "$FAIL" -eq 0 ]`**
   - **What it controls:** Automated CI/CD and competition grading exit contract.
   - **Operational meaning:** Emits return code `0` if all 25 integration checks pass, and return code `1` if any test fails, enabling integration into automated evaluation pipelines.

---

#### Meaningful Variations & Troubleshooting

- **Verbose Failure Inspection:** To debug a failing check without stderr suppression, run the test command directly:
  `curl -vI https://www.int.nusantara.id`

| Misconfiguration Pattern | Failure Type | Observable Error / Diagnostic Symptom | Root Cause & Exact Fix |
| :--- | :--- | :--- | :--- |
| `grep -q` placed bare under `set -e` | Premature Script Abort | Script exits abruptly with code 1 before reporting summary. | `grep -q` returns 1 on non-match, triggering `errexit`. Fix: Always encapsulate `grep -q` inside an `if` condition. |
| Missing quotes around `"$@"` in wrapper | Argument Splitting | `curl: (3) URL using bad/illegal format or missing URL` | Unquoted `$@` split URL or header strings containing spaces. Fix: Always use `"$@"`. |
| Testing status with `systemctl status` | False Positive | Script reports PASS even when service is in failed restart loop. | `systemctl status` output formatting parsed improperly. Fix: Use `systemctl is-active --quiet <service>` or query real network sockets with `ss -tlnp`. |

---

## I. Verification Matrix

All 25 checks from Section F form the master Integration Verification Matrix. Every check must return `PASS` simultaneously (no fixing one service by breaking another).

---

## J. Common Failure Modes

1. **Hairpin NAT / Split-DNS Mismatch:** `client.nusantara.id` resolves `www.nusantara.id` to `200.200.200.254` while connected to VPN, causing asymmetric routing if `tun0` and `eth0` paths conflict.
2. **HAProxy Health Check False Negative:** Nginx returns `301` or `404` on `/`, while HAProxy `option httpchk` expects `200 OK` -> backend marked `DOWN`.
3. **MGMT Port `9000` Leaked to WAN:** Missing `iifname` restriction in `nftables` exposes management service on `200.200.200.254:9000` (`vmbr2=WAN`).

---

## K. Fault-Injection & Troubleshooting Lab

Run the automated 25-point verification loop from `client.nusantara.id` and `web-02.nusantara.id`, then deliberately stop `web-01` (`nginx`) and verify Check 12 (HAProxy failover) returns zero HTTP errors. Restore `web-01` and confirm HAProxy marks it `UP` within 2 check intervals.

---

## L. Security Hardening

1. Confirm `nftables` `forward` policy is `drop` (default-deny), not `accept`.
2. Confirm LDAP (`389`/`636`), Postfix (`587`), Dovecot (`993`), and MGMT (`9000`) are **not** reachable from `vmbr2=WAN` (`200.200.200.0/24`) without VPN/MGMT access.
3. Confirm TLS 1.0/1.1 are disabled across HAProxy, Postfix, Dovecot, and OpenVPN.

---

## M. Automation Readiness

Save the 25 verification commands as a read-only idempotent verification script (`/usr/local/bin/lks2026-verify.sh` or an Ansible `verify.yml` playbook using `ansible.builtin.uri`, `community.general.ldap_search`, and `ansible.builtin.assert`) so any regression after a change is caught in under 15 seconds.

---

## N. Completion Criteria

Milestone 16 is complete when all **25 integration checks** pass in a single continuous run with zero manual workarounds.

---

## O. Checkpoint Questions

1. Trace the complete packet and DNS flow when `boaz` on `client.nusantara.id` logs into `https://int-mail.nusantara.id` and sends an email to `boaz@nusantara.id`.
2. Why must HAProxy health checks be tested with an actual backend outage (Check 12) rather than just checking `systemctl status haproxy`?
3. What happens if `ansible-playbook site.yml` reports `changed=2` on the second consecutive run?

---

## P. Further Reading

- Debian 12 Bookworm Release Notes & Networking Reference (`man 5 interfaces`, `man 8 nft`)
- HAProxy 2.6 Configuration Manual ([docs.haproxy.org](https://docs.haproxy.org/))
- BIND 9 Administrator Reference Manual (`named-checkconf(8)`, `named-checkzone(8)`)
- Postfix & Dovecot Official Documentation (`postconf(5)`, `doveadm(1)`)
- RFC 6409 — Message Submission for Mail (Port 587)
- RFC 8314 — Cleartext Considered Obsolete: Use of TLS for Email Submission and Access (Port 993)
