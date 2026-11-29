# LKS 2026 Final Assessment & Competition Rubric

> **Target Track:** LKS 2026 — IT Network Systems Administration (Skill 39 Equivalent)  
> **Primary OS:** Debian 12 (Bookworm)  
> **Assessment Format:** 240-Minute End-to-End Build & Fault-Recovery Simulation + 25-Point Objective Verification + Oral/Written Defense  

---

## 1. Timed Simulation Structure & Scoring Rubric (100 Points)

The final simulation models a 4-hour (240-minute) competition window across two phases:
- **Phase 1 (Minutes 0–180): Full Stack Deployment & Client Integration (70 Points)**
- **Phase 2 (Minutes 180–240): Multi-Fault Injection & Root-Cause Recovery + Defense (30 Points)**

### Point Allocation Breakdown

| Domain | Scope | Max Points | Passing Threshold |
| :--- | :--- | :---: | :---: |
| **1. Networking & `nftables` (`gw`)** | Static addressing, `ip_forward=1`, `forward` zone isolation, `masquerade`, `prerouting` DNAT | 12 | ≥ 9 |
| **2. Authoritative DNS (`ns1`)** | `nusantara.id` & `int.nusantara.id` forward zones, SOA, reverse PTR zones | 10 | ≥ 8 |
| **3. Internal PKI & TLS (`ca` / `proxy`)** | Internal Root CA, valid SAN certs, zero expired certs, OS trust on `client` | 10 | ≥ 8 |
| **4. OpenLDAP Directory (`ldap`)** | `dc=nusantara,dc=id`, `ldaps://` (636), `boaz` entry, group memberships | 10 | ≥ 8 |
| **5. HAProxy & Nginx (`proxy`, `web-*`)** | HTTP→HTTPS 301, TLS termination, LB round-robin, backend failover | 10 | ≥ 8 |
| **6. OpenVPN & Client (`gw`, `client`)** | `boaz` user + `sudo`, `client.ovpn`, LDAP auth, pushed routes, post-VPN DNS | 12 | ≥ 10 |
| **7. Mail Stack (`mail`)** | Postfix 587 STARTTLS/AUTH, Maildir delivery, Dovecot 993 IMAPS, Roundcube | 14 | ≥ 11 |
| **8. Ansible & MGMT (`mgmt`)** | Idempotent user & Nginx playbooks (`changed=0` on 2nd run), TCP 9000 MGMT-only | 12 | ≥ 9 |
| **9. Fault Recovery & Oral Defense** | Resolve 5 injected faults in ≤ 60 min + defend architecture (Levels 1–5) | 10 | ≥ 7 |
| **Total** | | **100** | **≥ 80 (Pass)** |

### Automatic Disqualification / Penalty Rules
- **-10 pts:** Setting `nftables` `forward` policy to `accept` or flushing firewall rules (`nft flush ruleset`) to "fix" connectivity.
- **-10 pts:** Using `curl -k` / `ssl_verify: false` or disabling TLS authentication in final verification.
- **-5 pts per task:** `chmod 777` on any configuration, key, or mailbox directory.
- **0 pts on Ansible section:** Playbook fails `--syntax-check` or reports `changed > 0` on second consecutive run.

---

## 2. Objective Pass/Fail Verification Checklist (All 25 Integration Points)

Every item below is graded strictly **PASS (1)** or **FAIL (0)**—no partial credit for "almost working" services.

| # | Integration Point | Exact Verification Command | Objective Pass Criterion | Result |
| :-: | :--- | :--- | :--- | :-: |
| **01** | DNS Authoritative | `dig @10.10.10.10 nusantara.id SOA +norecurse` | `aa` flag set, `NOERROR`, MNAME `ns1.nusantara.id.` | `[ ]` |
| **02** | DNS Forward | `dig @10.10.10.10 +short www.nusantara.id www.int.nusantara.id int-mail.nusantara.id` | All 3 FQDNs return valid DMZ/INT IPs | `[ ]` |
| **03** | DNS Reverse PTR | `dig @10.10.10.10 -x 10.10.10.10 +short && dig @10.10.10.10 -x 10.20.20.30 +short` | Returns `ns1.nusantara.id.` and `mail.int.nusantara.id.` | `[ ]` |
| **04** | LDAP Bind | `ldapwhoami -H ldaps://ldap.int.nusantara.id -D "uid=boaz,ou=People,dc=nusantara,dc=id" -w 'Skill39!'` | Outputs `dn:uid=boaz,ou=People,dc=nusantara,dc=id` | `[ ]` |
| **05** | LDAP Search | `ldapsearch -x -H ldaps://ldap.int.nusantara.id -b "dc=nusantara,dc=id" "(uid=boaz)" mail` | Returns `mail: boaz@nusantara.id`, `result: 0 Success` | `[ ]` |
| **06** | LDAP Group | `ldapsearch -x -H ldaps://ldap.int.nusantara.id -b "ou=Groups,dc=nusantara,dc=id" "(memberUid=boaz)" cn` | Returns expected group (`sysadmin` / `vpnusers`) | `[ ]` |
| **07** | CA Trust Chain | `openssl verify /etc/ssl/certs/nusantara-ca.pem` | Prints `OK`, exit code `0` | `[ ]` |
| **08** | TLS SAN & Validity | `openssl s_client -connect www.int.nusantara.id:443 -servername www.int.nusantara.id </dev/null 2>/dev/null \| grep "Verify return code"` | `Verify return code: 0 (ok)`, SAN matches hostname | `[ ]` |
| **09** | HTTPS `www.nusantara.id` | `curl -fsS -o /dev/null -w "%{http_code}\n" https://www.nusantara.id` | `200` with zero `-k` flag | `[ ]` |
| **10** | HTTP→HTTPS Redirect | `curl -sI http://www.nusantara.id \| grep -iE 'HTTP/\|Location:'` | `301`/`308` redirecting to `https://www.nusantara.id/` | `[ ]` |
| **11** | HAProxy Load Balance | `for i in 1 2 3 4; do curl -s https://www.nusantara.id; done` | Requests distributed across healthy backends | `[ ]` |
| **12** | HAProxy Failover | Stop `web-dmz-1` Nginx; run 4 `curl -fsS https://www.nusantara.id` | All 4 return `200` (zero `502`/`503`) | `[ ]` |
| **13** | `nftables` Forward | From WAN (VPN off): `nc -zv -w 2 10.20.20.10 389`; VPN on: `ping -c1 10.20.20.10` | WAN→INT blocked; VPN→INT allowed; policy `drop` | `[ ]` |
| **14** | `nftables` Masquerade | `sudo nft list chain ip nat postrouting` | `masquerade` active on WAN `oifname` | `[ ]` |
| **15** | `nftables` DNAT | From WAN (VPN off): `curl -fsS -I --resolve www.nusantara.id:443:200.200.200.1 https://www.nusantara.id` | `200 OK` via `prerouting` DNAT to `10.10.10.20` | `[ ]` |
| **16** | OpenVPN Connect | `ip -4 addr show tun0` on `client.nusantara.id` | `tun0` UP with `10.8.0.x` | `[ ]` |
| **17** | OpenVPN LDAP Auth | `journalctl -u openvpn-server@server \| grep -i boaz` | `boaz` authenticated via LDAP/PAM | `[ ]` |
| **18** | OpenVPN Route & DNS | `ip route \| grep tun0 && dig +short www.int.nusantara.id` | `10.10.10.0/24` & `10.20.20.0/24` via `tun0`; DNS `10.10.10.10` | `[ ]` |
| **19** | SMTP 587 Submission | `swaks --to boaz@nusantara.id --from boaz@nusantara.id --server mail.int.nusantara.id:587 -tls --auth PLAIN --auth-user boaz --auth-password 'Skill39!'` | `STARTTLS` + `235 Auth ok` + `250 2.0.0 Ok: queued` | `[ ]` |
| **20** | Postfix Delivery | `mailq` and `ls /var/mail/vhosts/nusantara.id/boaz/Maildir/new/` | Queue empty; message delivered to Maildir | `[ ]` |
| **21** | IMAPS 993 (Dovecot) | `openssl s_client -connect mail.int.nusantara.id:993` + `a1 LOGIN boaz Skill39!` | `a1 OK Logged in` over TLS 1.2/1.3 | `[ ]` |
| **22** | Roundcube Webmail | `curl -fsS -I https://int-mail.nusantara.id/` + interactive login/send | `200 OK`, login succeeds, mail sent/received | `[ ]` |
| **23** | Ansible Users | `ansible-playbook -i inventory/hosts.ini site.yml --tags users` (2nd run) | `changed=0`, `failed=0`, `boaz` present | `[ ]` |
| **24** | Ansible Nginx | `ansible-playbook -i inventory/hosts.ini site.yml --tags nginx` (2nd run) | `changed=0`, `failed=0`, `nginx -t` passes | `[ ]` |
| **25** | MGMT TCP 9000 | `nc -zv -w 2 172.20.0.14 9000` (from MGMT) vs `nc -zv -w 2 200.200.200.1 9000` (WAN) | Open on MGMT `172.20.0.0/24`; blocked on WAN | `[ ]` |

---

## 3. Oral & Written Defense Questions (Competency Levels 1–5)

### Level 1 — Recall & Identification
1. **Q:** Where must `ca.pem` be placed on Debian 12 Bookworm so `update-ca-certificates` includes it in `/etc/ssl/certs/ca-certificates.crt`, and what filename extension is mandatory?  
   *Expected Answer:* `/usr/local/share/ca-certificates/` with a `.crt` extension (e.g., `nusantara-ca.crt`).

### Level 2 — Mechanism & Protocol Comprehension
2. **Q:** Explain the difference between `nftables` `chain input` and `chain forward` on `gw.nusantara.id`. Why does placing a `tun0 -> int` `accept` rule in `chain input` fail to allow `client.nusantara.id` to reach `10.20.20.30`?  
   *Expected Answer:* `input` evaluates packets whose destination IP belongs to `gw.nusantara.id` itself (such as UDP 1194 for OpenVPN). Transit packets destined for `10.20.20.30` are routed by the kernel and traverse the `forward` hook instead.

### Level 3 — Cross-Service Application
3. **Q:** Why can `ping 10.20.20.30` succeed immediately after `openvpn --config client.ovpn` connects, while `curl https://www.int.nusantara.id` still fails with `Could not resolve host`?  
   *Expected Answer:* `ping` tests Layer 3 IP routing (`push "route 10.20.20.0 255.255.255.0"`), whereas `curl` requires DNS resolution. If `script-security 2` and `up /etc/openvpn/update-resolv-conf` (with `openresolv`) are missing, `dhcp-option DNS 10.10.10.10` is ignored and `/etc/resolv.conf` continues querying WAN DNS, which has no record for `int.nusantara.id`.

### Level 4 — Root-Cause Analysis & Diagnostics
4. **Q:** A user reports `503 Service Unavailable` on `https://www.nusantara.id`, yet `systemctl status nginx` on `web-dmz-1` shows `active (running)` and `curl http://127.0.0.1` on `web-dmz-1` returns `200 OK`. How do you isolate the root cause in 3 commands without guessing?  
   *Expected Answer:* (1) On `proxy.nusantara.id`, query HAProxy runtime stats (`echo "show stat" | socat stdio /run/haproxy/admin.sock`) to check if the backend is `L4CON` (network/firewall) or `L7STS` (HTTP health check mismatch). (2) From `proxy`, run `curl -i http://10.10.10.30/<healthcheck_uri>` to test reachability and exact status code. (3) If timed out, run `nft list chain inet filter forward` / `tcpdump -ni any port 80` to locate the drop.

### Level 5 — Architecture, Security & Trade-Offs
5. **Q:** In the Nusantara design, `proxy.nusantara.id` (DMZ) terminates TLS for `www.int.nusantara.id` and `int-mail.nusantara.id` (INT). What are the security trade-offs of terminating TLS at the DMZ reverse proxy versus end-to-end TLS (re-encryption to INT backends), and how does `nftables` mitigate the DMZ-to-INT exposure?  
   *Expected Answer:* Terminating TLS at HAProxy simplifies certificate/SAN management and enables Layer 7 HTTP header/path inspection (`X-Forwarded-For`), but leaves DMZ-to-INT backend traffic unencrypted unless HAProxy re-encrypts (`ssl verify required`). `nftables` mitigates lateral movement by restricting DMZ `10.10.10.20` (`proxy`) to *only* the specific INT backend ports (`10.20.20.20:80`, `10.20.20.30:80/443`) while blocking arbitrary DMZ-to-INT traffic.
