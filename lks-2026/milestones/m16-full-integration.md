# Milestone 16 — Full End-to-End Integration

> **Scope:** All Nusantara Nodes (`gw`, `ns1`, `proxy`, `web-dmz`, `ldap`, `web-int`, `mail`, `ca/mgmt`, `client`)  
> **Primary OS:** Debian 12 (Bookworm)  
> **Verification Coverage:** All 25 End-to-End Integration Points  

---

## A. Learning Objective

By completing this milestone, you will validate the entire LKS 2026 Nusantara enterprise stack as a single cohesive system rather than isolated services. Specifically, you will:

1. Map and trace every cross-service dependency across the WAN, DMZ, INT, VPN, and MGMT planes.
2. Execute and interpret all **25 objective integration checks** spanning DNS, LDAP, PKI/TLS, HTTPS/HAProxy, `nftables` routing/NAT, OpenVPN, Postfix/Dovecot/Roundcube mail, Ansible idempotency, and MGMT TCP 9000 isolation.
3. Prove high availability (HAProxy backend failover) and security boundaries (WAN-to-INT isolation, MGMT plane restriction) without breaking production traffic.

---

## B. Prerequisites

All component milestones **M00 through M15** must be completed:
- **M00–M02:** Base Debian 12 nodes, static addressing, `gw.nusantara.id` `nftables` & IPv4 forwarding.
- **M03:** `ns1.nusantara.id` BIND9 authoritative forward & reverse zones.
- **M04:** `ca.int.nusantara.id` Internal PKI & signed certificates.
- **M05–M06:** `ldap.int.nusantara.id` OpenLDAP directory, `boaz` user, and POSIX/group entries.
- **M07–M08:** `proxy.nusantara.id` HAProxy TLS termination & `web-dmz` / `web-int` Nginx backends.
- **M09–M10:** `gw.nusantara.id` OpenVPN server with LDAP auth & pushed routes/DNS.
- **M11–M12:** `mail.int.nusantara.id` Postfix (587), Dovecot (993), Roundcube webmail.
- **M13–M14:** Ansible control plane on `172.20.0.14` managing users & Nginx idempotently + MGMT TCP 9000.
- **M15:** `client.nusantara.id` (`boaz`, `ca.pem` trusted, OpenVPN connected).

---

## C. Problem Statement & Real-World Context

In real-world systems engineering, 90% of outages occur at **service boundaries**, not inside a single daemon. A Nginx server can pass `nginx -t` while returning `503` through HAProxy due to a firewall rule; Postfix can listen on port `587` while rejecting mail because OpenLDAP TLS expired; Ansible can succeed on run 1 while breaking idempotency on run 2.

Full end-to-end integration testing replaces assumptions ("the service is running") with **protocol-level proof** across all 25 integration contracts.

---

## D. Core Concepts & Theory

### 1. Defense-in-Depth Plane Separation
The Nusantara architecture enforces strict separation across five network planes:
- **WAN (`200.200.200.0/24`):** Untrusted external network; only `gw.nusantara.id` (`200.200.200.1`) is exposed, permitting DNAT to DMZ HTTP/HTTPS (`80`/`443`) and OpenVPN (`1194/udp`).
- **DMZ (`10.10.10.0/24`):** Semi-trusted perimeter hosting `ns1` (`10.10.10.10`), `proxy` (`10.10.10.20`), and `web-dmz` (`10.10.10.30`–`31`).
- **INT (`10.20.20.0/24`):** Trusted core hosting `ldap` (`10.20.20.10`), `web-int` (`10.20.20.20`), and `mail` (`10.20.20.30`). Unreachable directly from WAN.
- **VPN (`10.8.0.0/24`):** Authenticated road-warrior tunnel on `gw.nusantara.id` granting controlled access to DMZ and INT.
- **MGMT (`172.20.0.0/24`):** Out-of-band administration plane for SSH, Ansible, CA distribution, and monitoring/TCP `9000`.

### 2. Dependency Chains & Blast Radius
Every user-facing workflow is a Directed Acyclic Graph (DAG) of dependencies:
- **Webmail (`int-mail.nusantara.id`):** `OpenVPN (UDP 1194 + LDAP)` -> `BIND9 (10.10.10.10)` -> `CA Trust (ca.pem)` -> `HAProxy (443)` -> `Roundcube (Nginx/PHP)` -> `Dovecot (IMAPS 993)` + `Postfix (587)` -> `OpenLDAP (389/636)`.

---

## E. Architecture & Data Flow

### Complete LKS 2026 Service Dependency Map

```mermaid
flowchart TB
    subgraph ClientPlane["WAN / Client Plane (200.200.200.0/24)"]
        CLIENT["client.nusantara.id<br/>200.200.200.100<br/>ca.pem trusted | tun0: 10.8.0.x"]
    end

    subgraph Perimeter["Gateway & Firewall (gw.nusantara.id)"]
        NFT["nftables<br/>prerouting DNAT | forward | postrouting MASQ"]
        OVPN["OpenVPN Server<br/>UDP 1194 | tun0: 10.8.0.1"]
    end

    subgraph DMZ["DMZ Zone (10.10.10.0/24)"]
        DNS["ns1.nusantara.id (BIND9)<br/>10.10.10.10:53<br/>Forward & Reverse Zones"]
        HAPROXY["proxy.nusantara.id (HAProxy)<br/>10.10.10.20:80/443<br/>TLS Termination & LB"]
        WEBDMZ1["web-dmz-1 (Nginx)<br/>10.10.10.30:80"]
        WEBDMZ2["web-dmz-2 (Nginx)<br/>10.10.10.31:80"]
    end

    subgraph INT["Internal Zone (10.20.20.0/24)"]
        LDAP["ldap.int.nusantara.id (OpenLDAP)<br/>10.20.20.10:389/636<br/>dc=nusantara,dc=id"]
        WEBINT["web-int.int.nusantara.id (Nginx)<br/>10.20.20.20:80"]
        MAIL["mail.int.nusantara.id<br/>10.20.20.30<br/>Postfix 587 | Dovecot 993 | Roundcube"]
    end

    subgraph MGMT["Management Plane (172.20.0.0/24)"]
        CA["ca.int.nusantara.id<br/>Internal Root CA"]
        ANSIBLE["mgmt.nusantara.id<br/>Ansible Control + TCP 9000"]
    end

    %% Connections & Dependencies
    CLIENT -- "WAN HTTPS 80/443" --> NFT
    CLIENT -- "VPN UDP 1194" --> OVPN
    NFT -- "DNAT 80/443" --> HAPROXY
    OVPN -- "Auth User" --> LDAP
    OVPN -- "Push DNS 10.10.10.10 + Routes" --> CLIENT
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

    ANSIBLE -. "SSH + Playbooks (172.20.0.0/24)" .-> DMZ
    ANSIBLE -. "SSH + Playbooks (172.20.0.0/24)" .-> INT
    ANSIBLE -. "TCP 9000 MGMT Service" .-> ClientPlane
```

---

## F. Step-by-Step Implementation (The 25 Integration Checks)

Execute these 25 checks sequentially from `client.nusantara.id` (with OpenVPN active) or from the designated control/gateway host as noted.

### Group 1: DNS Resolution (Checks 1–3)
1. **Check 1 — DNS Authoritative Response:**
   ```bash
   dig @10.10.10.10 nusantara.id SOA +norecurse +noall +answer +authority
   dig @10.10.10.10 int.nusantara.id NS +norecurse
   ```
   *Pass:* `aa` (Authoritative Answer) flag set, `NOERROR`, SOA MNAME `ns1.nusantara.id.`.
2. **Check 2 — DNS Forward Resolution:**
   ```bash
   for h in www.nusantara.id www.int.nusantara.id int-mail.nusantara.id ldap.int.nusantara.id; do
     echo -n "$h -> "; dig @10.10.10.10 +short "$h"
   done
   ```
   *Pass:* Each FQDN resolves to its expected DMZ/INT IP without `NXDOMAIN` or `SERVFAIL`.
3. **Check 3 — DNS Reverse PTR Resolution:**
   ```bash
   dig @10.10.10.10 -x 10.10.10.10 +short
   dig @10.10.10.10 -x 10.20.20.10 +short
   dig @10.10.10.10 -x 10.20.20.30 +short
   ```
   *Pass:* Returns canonical FQDNs (`ns1.nusantara.id.`, `ldap.int.nusantara.id.`, `mail.int.nusantara.id.`).

### Group 2: OpenLDAP Directory (Checks 4–6)
4. **Check 4 — LDAP Bind (TLS/StartTLS):**
   ```bash
   ldapwhoami -H ldaps://ldap.int.nusantara.id -D "uid=boaz,ou=People,dc=nusantara,dc=id" -w 'Skill39!'
   ```
   *Pass:* `dn:uid=boaz,ou=People,dc=nusantara,dc=id`.
5. **Check 5 — LDAP Search:**
   ```bash
   ldapsearch -x -H ldaps://ldap.int.nusantara.id -b "dc=nusantara,dc=id" "(uid=boaz)" cn mail uidNumber
   ```
   *Pass:* Returns `boaz` entry with `mail: boaz@nusantara.id` and `result: 0 Success`.
6. **Check 6 — LDAP Group Membership:**
   ```bash
   ldapsearch -x -H ldaps://ldap.int.nusantara.id -b "ou=Groups,dc=nusantara,dc=id" "(memberUid=boaz)" cn
   ```
   *Pass:* Returns expected group(s) (e.g., `cn: sysadmin` or `cn: vpnusers`).

### Group 3: PKI & TLS Trust (Checks 7–8)
7. **Check 7 — Internal CA Trust Chain:**
   ```bash
   openssl verify /etc/ssl/certs/nusantara-ca.pem
   ```
   *Pass:* `OK` (exit code `0`).
8. **Check 8 — TLS Certificate SAN & Validity:**
   ```bash
   echo | openssl s_client -connect www.int.nusantara.id:443 -servername www.int.nusantara.id 2>/dev/null \
     | openssl x509 -noout -subject -dates -ext subjectAltName
   ```
   *Pass:* `Verify return code: 0 (ok)`, valid `notBefore`/`notAfter`, SAN includes `DNS:www.int.nusantara.id`.

### Group 4: HTTPS & HAProxy Load Balancing (Checks 9–12)
9. **Check 9 — HTTPS `www.nusantara.id`:**
   ```bash
   curl -fsS -I https://www.nusantara.id
   ```
   *Pass:* `HTTP/2 200` (or `HTTP/1.1 200 OK`) with zero TLS errors.
10. **Check 10 — HTTP-to-HTTPS Redirect:**
    ```bash
    curl -sI http://www.nusantara.id | grep -iE 'HTTP/|Location:'
    ```
    *Pass:* `301 Moved Permanently` (or `308`) with `Location: https://www.nusantara.id/`.
11. **Check 11 — HAProxy Load Balancing & Headers:**
    ```bash
    for i in 1 2 3 4; do curl -s https://www.nusantara.id | grep -i "server"; done
    ```
    *Pass:* Responses alternate between `web-dmz-1` and `web-dmz-2` (or HAProxy stats/headers confirm active backends).
12. **Check 12 — HAProxy Backend Failover:**
    ```bash
    # On web-dmz-1:
    sudo systemctl stop nginx
    # On client:
    for i in 1 2 3 4; do curl -fsS -o /dev/null -w "%{http_code}\n" https://www.nusantara.id; done
    # Restore web-dmz-1:
    sudo systemctl start nginx
    ```
    *Pass:* All 4 requests return `200` (zero `502`/`503` after health check marks `web-dmz-1` `DOWN`).

### Group 5: `nftables` Firewall & NAT (Checks 13–15)
13. **Check 13 — `nftables` Forward Chain & Zone Isolation:**
    ```bash
    # From WAN (with VPN disconnected on client):
    nc -zv -w 2 10.20.20.10 389   # Must time out / be dropped
    # On gw.nusantara.id:
    sudo nft list chain inet filter forward
    ```
    *Pass:* WAN->INT direct traffic is dropped; VPN->INT and WAN->DMZ(80/443) are accepted.
14. **Check 14 — `nftables` Masquerade (SNAT):**
    ```bash
    # From DMZ/INT host or VPN client reaching WAN:
    sudo nft list chain ip nat postrouting
    ```
    *Pass:* `masquerade` rule present on WAN `oifname`, allowing outbound replies/NAT.
15. **Check 15 — `nftables` DNAT (Port Forwarding):**
    ```bash
    sudo nft list chain ip nat prerouting
    # From client with VPN disconnected:
    curl -fsS -I --resolve www.nusantara.id:443:200.200.200.1 https://www.nusantara.id
    ```
    *Pass:* `prerouting` DNATs `200.200.200.1:80/443` to `10.10.10.20:80/443`.

### Group 6: OpenVPN Tunnel & Routing (Checks 16–18)
16. **Check 16 — OpenVPN Connect & Tunnel Interface:**
    ```bash
    ip -4 addr show tun0
    ```
    *Pass:* `tun0` UP with `10.8.0.x` address.
17. **Check 17 — OpenVPN LDAP Authentication:**
    ```bash
    sudo journalctl -u openvpn-server@server -n 30 --no-pager | grep -i boaz
    ```
    *Pass:* Logs show `boaz` authenticated successfully via LDAP/PAM plugin.
18. **Check 18 — OpenVPN Routing & Post-VPN DNS:**
    ```bash
    ip route | grep tun0
    dig +short www.int.nusantara.id
    ```
    *Pass:* `10.10.10.0/24` and `10.20.20.0/24` via `tun0`; `dig` uses `10.10.10.10` and resolves internal names.

### Group 7: Mail Stack — Postfix, Dovecot, Roundcube (Checks 19–22)
19. **Check 19 — SMTP Submission (Port 587 + STARTTLS + Auth):**
    ```bash
    swaks --to boaz@nusantara.id --from boaz@nusantara.id \
      --server mail.int.nusantara.id:587 -tls \
      --auth PLAIN --auth-user boaz --auth-password 'Skill39!' \
      --body "LKS2026 Integration Test"
    ```
    *Pass:* `250 2.0.0 Ok: queued as ...` after `STARTTLS` and `235 2.7.0 Authentication successful`.
20. **Check 20 — Postfix Queue & Mailbox Delivery:**
    ```bash
    # On mail.int.nusantara.id:
    mailq
    ls -la /var/mail/vhosts/nusantara.id/boaz/Maildir/new/
    ```
    *Pass:* Queue is empty; new message file exists in `Maildir/new/` (or `cur/`).
21. **Check 21 — IMAPS (Port 993) via Dovecot:**
    ```bash
    openssl s_client -connect mail.int.nusantara.id:993 -quiet <<'EOF'
    a1 LOGIN boaz Skill39!
    a2 LIST "" "*"
    a3 LOGOUT
    EOF
    ```
    *Pass:* `a1 OK Logged in` and `a2 OK List completed` showing `INBOX`.
22. **Check 22 — Roundcube Webmail End-to-End:**
    ```bash
    curl -fsS -I https://int-mail.nusantara.id/
    ```
    *Pass:* `HTTP/2 200`; interactive login as `boaz@nusantara.id` / `Skill39!` displays Inbox with the test email.

### Group 8: Ansible & Management Plane (Checks 23–25)
23. **Check 23 — Ansible Idempotency & User Provisioning:**
    ```bash
    # On mgmt.nusantara.id:
    ansible-playbook -i inventory/hosts.ini site.yml --tags users
    ```
    *Pass:* Second run reports `changed=0`, `failed=0`.
24. **Check 24 — Ansible Nginx Deployment:**
    ```bash
    ansible-playbook -i inventory/hosts.ini site.yml --tags nginx
    ansible web -i inventory/hosts.ini -b -m command -a "nginx -t"
    ```
    *Pass:* `changed=0` on re-run; `nginx -t` returns `syntax is ok` / `test is successful`.
25. **Check 25 — Management Plane TCP 9000 Reachability:**
    ```bash
    # From MGMT network (172.20.0.16):
    nc -zv -w 2 172.20.0.14 9000
    # From WAN (must be blocked):
    nc -zv -w 2 200.200.200.1 9000
    ```
    *Pass:* Succeeds on `172.20.0.0/24` MGMT plane; blocked/refused from WAN/DMZ.

---

## G. Configuration Reference

Key integration configuration files across the stack:
- **`/etc/nftables.conf`** (`gw.nusantara.id`): Defines `inet filter` (`input`, `forward`, `output`) and `ip nat` (`prerouting`, `postrouting`). Validated with `sudo nft -c -f /etc/nftables.conf`.
- **`/etc/haproxy/haproxy.cfg`** (`proxy.nusantara.id`): Defines `frontend https_in` (TLS certs, ACL host routing) and `backend` pools with `option httpchk`. Validated with `sudo haproxy -c -f /etc/haproxy/haproxy.cfg`.
- **`/etc/bind/named.conf.local`** (`ns1.nusantara.id`): Declares forward and reverse zones. Validated with `sudo named-checkconf` and `sudo named-checkzone`.
- **`/etc/postfix/main.cf`** & **`/etc/dovecot/conf.d/`** (`mail.int.nusantara.id`): Validated with `postconf -n` and `doveconf -n`.

---

## H. CLI & Tool Deep-Dive

### Tool: `swaks` (Swiss Army Knife for SMTP)
1. **Binary identity:** `/usr/bin/swaks` (package `swaks`).
2. **Purpose:** Scriptable SMTP client for testing STARTTLS, AUTH, and mail delivery without a full MUA.
3. **Syntax:** `swaks --to <addr> --from <addr> --server <host:port> [options]`
4. **Options:** `-tls` (STARTTLS), `-tlsc` (implicit SMTPS 465), `--auth PLAIN`, `--auth-user`, `--auth-password`.
5. **Input:** CLI flags and optional `--body`.
6. **Output:** Full colorized/plain SMTP dialog (`<-` server, `->` client) to `stdout`.
7. **Side effects:** Sends an actual email if `250 OK` is reached.
8. **Permissions:** Unprivileged user.
9. **Exit status:** `0` on `250 OK`; non-zero on TCP/TLS/AUTH failure (e.g., `28` auth failure).
10. **Verification:** Check `mailq` and recipient `Maildir`.
11. **Error diagnosis:** `535 5.7.8 Authentication failed` -> SASL/Dovecot/LDAP auth issue; `STARTTLS` error -> cert/CA issue.
12. **Discovery:** `man 1 swaks`, `swaks --help`.
13. **Distro notes:** Available in Debian `main` (`apt install swaks`); requires EPEL on RHEL.

---

## I. Verification Matrix

All 25 checks from Section F form the master Integration Verification Matrix. Every check must return `PASS` simultaneously (no fixing one service by breaking another).

---

## J. Common Failure Modes

1. **Hairpin NAT / Split-DNS Mismatch:** `client.nusantara.id` resolves `www.nusantara.id` to `200.200.200.1` while connected to VPN, causing asymmetric routing if `tun0` and `eth0` paths conflict.
2. **HAProxy Health Check False Negative:** Nginx returns `301` or `404` on `/`, while HAProxy `option httpchk` expects `200 OK` -> backend marked `DOWN`.
3. **MGMT Port 9000 Leaked to WAN:** Missing `iifname` restriction in `nftables` exposes management service on `200.200.200.1:9000`.

---

## K. Fault-Injection & Troubleshooting Lab

Run the automated 25-point verification loop from `client.nusantara.id` and `mgmt.nusantara.id`, then deliberately stop `web-dmz-1` (`nginx`) and verify Check 12 (HAProxy failover) returns zero HTTP errors. Restore `web-dmz-1` and confirm HAProxy marks it `UP` within 2 check intervals.

---

## L. Security Hardening

1. Confirm `nftables` `forward` policy is `drop` (default-deny), not `accept`.
2. Confirm LDAP (`389`/`636`), Postfix (`587`), Dovecot (`993`), and MGMT (`9000`) are **not** reachable from WAN (`200.200.200.0/24`) without VPN/MGMT access.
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
