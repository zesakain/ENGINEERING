# Milestone 17 — Failure Engineering & Root-Cause Isolation

> **Scope:** All Nusantara Nodes (`fw`, `int-mail`, `web-lb`, `web-01`, `web-02`, `client`)  
> **Primary OS:** Debian 12 (Bookworm)  
> **Bridge Mapping:** `vmbr1=MGMT`, `vmbr2=WAN`, `vmbr3=INT`, `vmbr4=DMZ`  
> **Coverage:** 21 Canonical Failure Scenarios (9-Part Diagnostic Standard) + Full LKS 2026 Simulation  

---

## A. Learning Objective

By completing this milestone, you will master systematic, evidence-driven fault isolation across the entire Nusantara enterprise stack. Specifically, you will:

1. Apply a structured **9-part diagnostic methodology** with explicit diagnostic reasoning and engineering trade-offs to 21 realistic infrastructure, protocol, security, and automation failures.
2. Eliminate trial-and-error config editing by isolating faults to the exact OSI layer, kernel hook, daemon, or configuration line using read-only probes first.
3. Complete a timed **LKS 2026 Multi-Fault Recovery Simulation** under competition-realistic conditions.

---

## B. Prerequisites

- **M00–M15:** Full build knowledge of every service across `vmbr1=MGMT`, `vmbr2=WAN`, `vmbr3=INT`, `vmbr4=DMZ`, and `tun0`.
- **M16:** Baseline 25-point end-to-end integration verification passing prior to fault injection.

---

## C. Problem Statement & Real-World Context

In competition (LKS / WorldSkills Skill 39) and production incident response, building a greenfield system is only half the job. The defining skill of a senior systems engineer is **Mean Time to Isolate (MTTI)** when multiple interacting layers fail simultaneously—for example, when a user reports "Webmail doesn't work" and the actual causes are an expired TLS SAN, a missing `nftables` masquerade rule, and a stale Postfix queue.

---

## D. Core Concepts & Theory

### The 10-Step Engineering Diagnostic Method
1. **Define the exact symptom** (error code, protocol, source/dest IP).
2. **Establish blast radius** (one client vs. all clients; one service vs. whole zone).
3. **Check Layer 1–3** (`ip link`, `ip addr`, `ip route`, `ping` IP).
4. **Check Kernel Forwarding & Firewall** (`sysctl net.ipv4.ip_forward`, `nft list ruleset`, `conntrack`).
5. **Check Transport & Sockets** (`ss -tulpn`, `nc -zv`, `tcpdump -n`).
6. **Check Name Resolution** (`dig @10.0.1.10`, `/etc/resolv.conf`).
7. **Check TLS & PKI** (`openssl s_client`, `openssl x509`, `update-ca-certificates`).
8. **Check Application Logs** (`journalctl -u <unit> -n 50`, `/var/log/mail.log`, `/var/log/haproxy.log`).
9. **Validate Config Syntax** (`named-checkzone`, `nginx -t`, `haproxy -c`, `nft -c -f`, `ansible-playbook --syntax-check`).
10. **Remediate, Verify, and Prevent** (fix root cause, re-run M16 check, add regression guard).

---

## E. Architecture & Data Flow

```mermaid
flowchart LR
    SYM["User Symptom<br/>(e.g. HTTP 503 / NXDOMAIN / AUTH_FAILED)"] --> L3["Layer 3: IP/Route/Forward<br/>ip route | sysctl"]
    L3 --> FW["Firewall / NAT<br/>nft list ruleset | tcpdump -n"]
    FW --> L4["Layer 4: Socket<br/>ss -tulpn | nc -zv"]
    L4 --> DNS["DNS<br/>dig @10.0.1.10"]
    DNS --> TLS["PKI / TLS<br/>openssl s_client"]
    TLS --> APP["App / Auth / Logs<br/>journalctl | postconf | ldapsearch"]
```

---

## F. Step-by-Step Implementation: The 21 Failure Scenarios

Each scenario below follows the mandatory **9-part diagnostic structure**:
*(1) Initial condition, (2) Symptom, (3) Diagnostic evidence, (4) Hypothesis, (5) Isolation method, (6) Root cause, (7) Fix, (8) Verification, (9) Prevention* — with explicit **Diagnostic Reasoning & Trade-offs**.

---

### Scenario 1: DNS Zone Syntax Error (`int-mail.nusantara.id`)
1. **Initial condition:** BIND9 (`named.service`) zone file `/etc/bind/db.nusantara.id` was edited and restarted.
2. **Symptom:** All queries to `10.0.1.10` (`vmbr4=DMZ`) for `nusantara.id` return `SERVFAIL` or connection refused.
3. **Diagnostic evidence:** `systemctl status named` shows `failed (Result: exit-code)`; `journalctl -u named` reports `dns_rdata_fromtext: /etc/bind/db.nusantara.id:18: near '10.0.2.10': syntax error`.
4. **Hypothesis:** A malformed resource record (missing `IN`/type or unclosed SOA parentheses) prevented BIND9 from loading the zone.
5. **Isolation method:** Run `sudo named-checkconf -z` and `sudo named-checkzone nusantara.id /etc/bind/db.nusantara.id`.
6. **Root cause:** Typo in zone file (e.g., `www A 10.0.2.10` with malformed token or missing `IN` / SOA field).
7. **Fix:** Correct the record syntax in `/etc/bind/db.nusantara.id`, increment SOA serial, and run `sudo systemctl restart named`.
8. **Verification:** `sudo named-checkzone nusantara.id /etc/bind/db.nusantara.id` returns `OK`; `dig @10.0.1.10 www.nusantara.id +short` returns `10.0.2.10`.
9. **Prevention:** Always run `named-checkconf -z` before `systemctl reload named`; use Ansible `validate: 'named-checkzone nusantara.id %s'`.
- *Diagnostic Reasoning & Trade-offs:* `systemctl reload named` keeps the old valid zone in memory if a single zone has a syntax error, whereas `restart` fails the entire daemon. Running `named-checkconf -z` before either operation catches errors with zero downtime.

### Scenario 2: Incorrect SOA Record (`int-mail.nusantara.id`)
1. **Initial condition:** Zone file `/etc/bind/db.nusantara.id` was updated with new records, but resolvers still serve stale IPs or cache `NXDOMAIN` too long.
2. **Symptom:** `dig @10.0.1.10 nusantara.id SOA` shows an old serial (`2026010101`), invalid MNAME (`localhost.`), or excessive negative-cache TTL (`86400`).
3. **Diagnostic evidence:** `dig @10.0.1.10 nusantara.id SOA +short` outputs `localhost. admin.nusantara.id. 2026010101 3600 600 604800 86400`.
4. **Hypothesis:** The SOA MNAME does not point to the authoritative NS, or the serial was not incremented after an edit.
5. **Isolation method:** Compare SOA serial in `/etc/bind/db.nusantara.id` against `dig @10.0.1.10 nusantara.id SOA` and secondary transfer logs.
6. **Root cause:** Administrator edited A records without incrementing the `YYYYMMDDNN` SOA serial, or left template `localhost.` in MNAME.
7. **Fix:** Set SOA MNAME to `int-mail.nusantara.id.` (or `int-mail.nusantara.id.` if co-located), increment serial (e.g., `2026112901`), set negative-cache TTL to `300`, and run `sudo rndc reload`.
8. **Verification:** `dig @10.0.1.10 nusantara.id SOA +short` reflects the authoritative MNAME and new serial.
9. **Prevention:** Enforce `YYYYMMDDNN` serial increments via Ansible/CI templates.
- *Diagnostic Reasoning & Trade-offs:* Setting negative-cache TTL to `300`s (5 min) instead of `86400`s (24 h) prevents a transient typo from poisoning downstream caches for an entire day, at the minor cost of slightly higher `NXDOMAIN` query volume.

### Scenario 3: Missing PTR Record (`int-mail.nusantara.id`)
1. **Initial condition:** Forward DNS works for `int-mail.nusantara.id` (`10.0.1.10`), but reverse lookups fail.
2. **Symptom:** `dig @10.0.1.10 -x 10.0.1.10` returns `NXDOMAIN`; Postfix/SSH/LDAP logs show reverse-DNS warnings.
3. **Diagnostic evidence:** `dig @10.0.1.10 -x 10.0.1.10` shows `status: NXDOMAIN` and an `AUTHORITY` section for `1.0.10.in-addr.arpa`.
4. **Hypothesis:** Either `1.0.10.in-addr.arpa` is not declared in `named.conf.local`, or `30 PTR int-mail.nusantara.id.` is missing from the reverse zone file.
5. **Isolation method:** Check `/etc/bind/named.conf.local` for `zone "1.0.10.in-addr.arpa"` and inspect `/etc/bind/db.10.0.1`.
6. **Root cause:** Missing `30 IN PTR int-mail.nusantara.id.` record (or missing trailing dot `.` causing `int-mail.nusantara.id.1.0.10.in-addr.arpa`).
7. **Fix:** Add `30 IN PTR int-mail.nusantara.id.` to `/etc/bind/db.10.0.1`, increment SOA serial, validate with `named-checkzone`, and `rndc reload`.
8. **Verification:** `dig @10.0.1.10 -x 10.0.1.10 +short` returns `int-mail.nusantara.id.`.
9. **Prevention:** Maintain paired forward/reverse record definitions in a single Ansible YAML dictionary.
- *Diagnostic Reasoning & Trade-offs:* Checking the `AUTHORITY` section in `dig` immediately distinguishes "zone not loaded" (no local SOA) from "record missing inside loaded zone" (local `1.0.10.in-addr.arpa` SOA returned).

### Scenario 4: LDAP Bind Failure (`int-mail.nusantara.id`)
1. **Initial condition:** OpenVPN, Postfix, or `ldapwhoami` attempts to bind to `ldaps://int-mail.nusantara.id` (`10.0.1.10`, `vmbr3=INT`).
2. **Symptom:** `ldap_bind: Invalid credentials (49)` or `Can't contact LDAP server (-1)`.
3. **Diagnostic evidence:** `ldapwhoami -H ldaps://int-mail.nusantara.id -D "uid=boaz,ou=People,dc=nusantara,dc=id" -w 'Skill39!'` fails; `journalctl -u slapd` shows `TLS: error:0A000086:SSL routines::certificate verify failed` or `slapd` not listening on `636`.
4. **Hypothesis:** Either `slapd` is not listening on `ldaps:///` (port `636`), the TLS private key is unreadable by `openldap`, or the bind password/DN is wrong.
5. **Isolation method:** Run `ss -tulpn | grep 636`, test `openssl s_client -connect 10.0.1.10:636`, and test local `ldapwhoami -Y EXTERNAL -H ldapi:///`.
6. **Root cause:** `/etc/default/slapd` missing `ldaps:///` in `SLAPD_SERVICES`, or cert key owned by `root:root` (`0600`) instead of `openldap:openldap` (`0640`).
7. **Fix:** Add `ldaps:///` to `SLAPD_SERVICES`, set `chgrp openldap` and `0640` on the LDAP private key, and `sudo systemctl restart slapd`.
8. **Verification:** `ldapwhoami -H ldaps://int-mail.nusantara.id -D "uid=boaz,ou=People,dc=nusantara,dc=id" -w 'Skill39!'` returns `dn:uid=boaz,ou=People,dc=nusantara,dc=id`.
9. **Prevention:** Verify `ss -tulpn | grep -E '389|636'` and `ldapwhoami` after any `slapd` or PKI change.
- *Diagnostic Reasoning & Trade-offs:* Testing `ldapi:///` locally isolates `slapd` daemon health from network/TLS layers; `0640 root:openldap` grants read access to `slapd` without making the key world-readable (`0644`).

### Scenario 5: Wrong LDAP Base DN (`int-mail.nusantara.id` / Clients)
1. **Initial condition:** An application (OpenVPN/Dovecot/Postfix) or admin runs an LDAP search for `boaz`.
2. **Symptom:** `ldap_search: No such object (32)` or `0` entries returned despite `boaz` existing in OpenLDAP.
3. **Diagnostic evidence:** `ldapsearch -x -H ldaps://int-mail.nusantara.id -b "ou=Users,dc=nusantara,dc=id" "(uid=boaz)"` returns `result: 32 No such object`.
4. **Hypothesis:** The search Base DN references `ou=Users` (or `dc=example,dc=com`) instead of `ou=People,dc=nusantara,dc=id`.
5. **Isolation method:** Query base `dc=nusantara,dc=id` with `(objectClass=organizationalUnit)` to list actual OUs.
6. **Root cause:** Misconfigured `base` / `user_base` directive in Dovecot (`/etc/dovecot/dovecot-ldap.conf.ext`), Postfix, or client query.
7. **Fix:** Update Base DN to `ou=People,dc=nusantara,dc=id` (or `dc=nusantara,dc=id`) and reload the consuming service.
8. **Verification:** `ldapsearch -x -H ldaps://int-mail.nusantara.id -b "ou=People,dc=nusantara,dc=id" "(uid=boaz)" dn` returns `dn: uid=boaz,ou=People,dc=nusantara,dc=id`.
9. **Prevention:** Standardize `ldap_base_dn: "dc=nusantara,dc=id"` as a global Ansible `group_vars/all.yml` variable.
- *Diagnostic Reasoning & Trade-offs:* Searching at `dc=nusantara,dc=id` with `scope = subtree` is resilient to OU reorganization, whereas pinning `ou=People` reduces search scope and improves performance on large directories.

### Scenario 6: Invalid LDAP Group Membership / Filter
1. **Initial condition:** `boaz` exists in `ou=People`, and `cn=sysadmin,ou=Groups,dc=nusantara,dc=id` exists, but group authorization fails.
2. **Symptom:** Group-gated service (VPN/sudo/PAM) denies `boaz` even though password authentication succeeds.
3. **Diagnostic evidence:** `ldapsearch -x -H ldaps://int-mail.nusantara.id -b "ou=Groups,dc=nusantara,dc=id" "(member=uid=boaz,ou=People,dc=nusantara,dc=id)"` returns `0` results.
4. **Hypothesis:** The directory uses `posixGroup` (`memberUid: boaz`), whereas the client filter queries `groupOfNames` (`member: uid=boaz,...`), or `boaz` was never added to `memberUid`.
5. **Isolation method:** Inspect the group object directly: `ldapsearch -x -H ldaps://int-mail.nusantara.id -b "cn=sysadmin,ou=Groups,dc=nusantara,dc=id"`.
6. **Root cause:** Schema/attribute mismatch (`memberUid` vs `member`) or missing `memberUid: boaz` attribute.
7. **Fix:** Add `memberUid: boaz` via `ldapmodify` (or align the client filter to `(memberUid=%u)`).
8. **Verification:** `ldapsearch -x -H ldaps://int-mail.nusantara.id -b "ou=Groups,dc=nusantara,dc=id" "(memberUid=boaz)" cn` returns `cn: sysadmin`.
9. **Prevention:** Document and enforce a single group objectClass (`posixGroup` or `groupOfNames`) across all services.
- *Diagnostic Reasoning & Trade-offs:* `posixGroup` (`memberUid`) stores bare usernames (simple for NSS/PAM), while `groupOfNames` (`member`) stores full DNs (required for `memberOf` overlay). Mixing both schemas causes silent authorization failures.

### Scenario 7: Wrong X.509 SAN (`web-lb.nusantara.id`)
1. **Initial condition:** New TLS certificate generated by `int-mail.nusantara.id` and deployed to HAProxy (`10.0.2.10`, `vmbr4=DMZ`).
2. **Symptom:** `curl https://www.int.nusantara.id` fails with `SSL: no alternative certificate subject name matches target host name 'www.int.nusantara.id'`.
3. **Diagnostic evidence:** `openssl s_client -connect www.int.nusantara.id:443 -servername www.int.nusantara.id 2>/dev/null | openssl x509 -noout -ext subjectAltName` shows only `DNS:www.nusantara.id`.
4. **Hypothesis:** The CSR/signing extension file omitted `DNS:www.int.nusantara.id` (modern TLS ignores `CN` and requires `SAN` per RFC 6125).
5. **Isolation method:** Inspect the deployed PEM certificate on `web-lb.nusantara.id` with `openssl x509 -in /etc/haproxy/certs/nusantara.pem -noout -ext subjectAltName`.
6. **Root cause:** Certificate signed without `-extfile` containing all required `DNS:` SAN entries.
7. **Fix:** Re-issue the certificate from `int-mail.nusantara.id` with `subjectAltName = DNS:www.nusantara.id, DNS:www.int.nusantara.id, DNS:int-mail.nusantara.id`, deploy combined `.pem` (cert + key + chain) to HAProxy, and `systemctl reload haproxy`.
8. **Verification:** `curl -fsS -I https://www.int.nusantara.id` returns `HTTP/2 200`.
9. **Prevention:** Store SAN lists in version-controlled OpenSSL `.ext` templates and assert SANs in M16 Check 8.
- *Diagnostic Reasoning & Trade-offs:* A single multi-SAN cert simplifies HAProxy management compared to separate SNI certs per vhost, at the trade-off of re-issuing the bundle whenever a new subdomain is added.

### Scenario 8: Untrusted CA (`client.nusantara.id`)
1. **Initial condition:** `client.nusantara.id` (`200.200.200.25400`, `vmbr2=WAN`) attempts HTTPS to `www.nusantara.id`.
2. **Symptom:** `curl: (60) SSL certificate problem: unable to get local issuer certificate`.
3. **Diagnostic evidence:** `openssl s_client -connect www.nusantara.id:443` prints `Verify return code: 21 (unable to verify the first certificate)`.
4. **Hypothesis:** `ca.pem` is missing from `/etc/ssl/certs/ca-certificates.crt`, or was copied without `.crt` extension before running `update-ca-certificates`.
5. **Isolation method:** Test `curl --cacert /tmp/ca.pem https://www.nusantara.id`. If it succeeds, the server chain is valid and the client trust store is missing the CA.
6. **Root cause:** `/usr/local/share/ca-certificates/nusantara-ca.crt` missing or `update-ca-certificates` not executed.
7. **Fix:** `sudo install -m 0644 /tmp/ca.pem /usr/local/share/ca-certificates/nusantara-ca.crt && sudo update-ca-certificates`.
8. **Verification:** `curl -fsS -I https://www.nusantara.id` succeeds without `--cacert` or `-k`.
9. **Prevention:** Provision `ca-certificates` via Ansible with a handler for `update-ca-certificates`.
- *Diagnostic Reasoning & Trade-offs:* Using `--cacert` temporarily isolates client trust from server chain bugs; using `-k` masks both and is forbidden.

### Scenario 9: Expired TLS Certificate (`web-lb.nusantara.id` / `int-mail.nusantara.id`)
1. **Initial condition:** Server certificate `notAfter` timestamp is in the past (or system clock jumped ahead).
2. **Symptom:** `curl: (60) SSL certificate problem: certificate has expired`.
3. **Diagnostic evidence:** `openssl s_client -connect www.nusantara.id:443 2>/dev/null | openssl x509 -noout -dates` shows `notAfter` < current `date -u`.
4. **Hypothesis:** Either the certificate expired, or NTP/chrony clock skew placed the client/server outside the validity window.
5. **Isolation method:** Run `timedatectl` on both client and server; compare `date -u` against `notBefore`/`notAfter`.
6. **Root cause:** Short-lived cert expired (or `int-mail.nusantara.id` signed with `-days 1`).
7. **Fix:** Re-sign certificate with appropriate validity (e.g., `-days 365`), update `/etc/haproxy/certs/nusantara.pem`, and `systemctl reload haproxy`.
8. **Verification:** `openssl s_client ...` returns `Verify return code: 0 (ok)`.
9. **Prevention:** Monitor certificate expiry (`openssl x509 -checkend 2592000`) and keep `chrony`/`systemd-timesyncd` active.
- *Diagnostic Reasoning & Trade-offs:* Checking `timedatectl` first prevents unnecessarily re-issuing valid certificates when a VM snapshot restore caused clock drift.

### Scenario 10: Nginx Service Down (`web-01` / `web-02`)
1. **Initial condition:** Nginx on `web-lb.nusantara.id` (`10.0.2.10`, `vmbr3=INT`) stopped or failed to start.
2. **Symptom:** `https://www.int.nusantara.id` returns `503 Service Unavailable` from HAProxy.
3. **Diagnostic evidence:** `curl -I http://10.0.2.10` returns `Connection refused`; on `web-02`, `systemctl status nginx` shows `inactive (dead)` or `failed`.
4. **Hypothesis:** Nginx crashed, was stopped, or failed config validation (`nginx -t`) on reload.
5. **Isolation method:** On `web-02`, run `sudo nginx -t`, `sudo ss -tulpn | grep 80`, and `sudo journalctl -u nginx -n 30`.
6. **Root cause:** Syntax error in `/etc/nginx/sites-enabled/` (e.g., missing `;`) or port `80` conflict.
7. **Fix:** Fix syntax error, verify `sudo nginx -t` passes, and run `sudo systemctl start nginx`.
8. **Verification:** `curl -I http://10.0.2.10` returns `200 OK`; `https://www.int.nusantara.id` returns `200 OK`.
9. **Prevention:** Always run `nginx -t` before `systemctl reload nginx` (or use Ansible `validate: 'nginx -t -c %s'`).
- *Diagnostic Reasoning & Trade-offs:* `Connection refused` (TCP RST) immediately proves the packet reached `10.0.2.10` and nothing is listening on `:80`, ruling out `nftables` `drop` (which causes a silent timeout).

### Scenario 11: HAProxy Backend Health Check Fail (`web-lb.nusantara.id`)
1. **Initial condition:** `web-01` Nginx is running (`curl http://10.0.2.11` returns `200` or `301`), yet HAProxy marks it `DOWN`.
2. **Symptom:** HAProxy returns `503 Service Unavailable` or routes 100% of traffic away from `web-01`.
3. **Diagnostic evidence:** `echo "show stat" | sudo socat stdio /run/haproxy/admin.sock | cut -d, -f1,2,18,37` shows `L7STS/404` or `L4CON` `DOWN`.
4. **Hypothesis:** HAProxy `option httpchk` expects `200 OK` on `/`, but Nginx returns `404` or `301`, or `nftables` blocks `proxy -> web-01:80`.
5. **Isolation method:** From `web-lb.nusantara.id`, run `curl -i http://10.0.2.11/` to see exact HTTP status code.
6. **Root cause:** `http-check expect status 200` mismatch (e.g., `/healthz` missing on Nginx) or firewall drop between `10.0.2.10` and `10.0.2.11`.
7. **Fix:** Align `option httpchk GET /healthz` with a dedicated `200 OK` endpoint on Nginx (or fix firewall), then `sudo systemctl reload haproxy`.
8. **Verification:** HAProxy stats show `UP` (`L7OK/200`).
9. **Prevention:** Test health check URI directly from `web-lb.nusantara.id` during deployment.
- *Diagnostic Reasoning & Trade-offs:* Querying `/run/haproxy/admin.sock` distinguishes `L4CON` (network/socket failure) from `L7STS/301` or `L7STS/404` (HTTP status mismatch) in one command.

### Scenario 12: Wrong `nftables` Chain / Hook (`fw.nusantara.id`)
1. **Initial condition:** Firewall rules added to `fw.nusantara.id` to allow `tun0 -> vmbr3=INT` traffic, but INT remains unreachable from VPN.
2. **Symptom:** `ping 10.0.1.10` from `client.nusantara.id` (over `tun0`) times out with 100% packet loss.
3. **Diagnostic evidence:** `sudo nft list ruleset` shows `iifname "tun0" oifname "eth_int" accept` placed inside `chain input` instead of `chain forward` (or placed *after* a `drop` rule).
4. **Hypothesis:** Routed transit packets traverse Netfilter's `forward` hook, not `input` (which is only for packets destined to `fw.nusantara.id` itself).
5. **Isolation method:** Add temporary `log prefix "NFT-DROP: "` before the `forward` chain's final policy and watch `journalctl -k -f` while pinging.
6. **Root cause:** Rule placed in `chain input` instead of `chain forward`, or `forward` policy `drop` evaluated before the `accept` rule.
7. **Fix:** Move `iifname "tun0" oifname "eth_int" accept` into `chain forward` above any `drop` rule in `/etc/nftables.conf`, validate with `nft -c -f /etc/nftables.conf`, and `systemctl reload nftables`.
8. **Verification:** `ping -c 2 10.0.1.10` from `client.nusantara.id` succeeds.
9. **Prevention:** Use `nft list chain inet filter forward` to audit exact rule ordering.
- *Diagnostic Reasoning & Trade-offs:* Never use `nft flush ruleset` to "test"—it opens the entire firewall (`vmbr2=WAN` -> `vmbr3=INT`) and masks the exact rule defect. `log prefix` isolates the exact dropping hook safely.

### Scenario 13: Missing IPv4 Forwarding (`fw.nusantara.id`)
1. **Initial condition:** `nftables` `forward` rules are `accept`, and routes exist, yet no packets cross between `vmbr2=WAN`, `vmbr4=DMZ`, `vmbr3=INT`, and `tun0`.
2. **Symptom:** `client.nusantara.id` can ping `10.0.10.1` (`gw`), but cannot ping `10.0.1.10` or `10.0.1.10`.
3. **Diagnostic evidence:** `sysctl net.ipv4.ip_forward` on `fw.nusantara.id` returns `net.ipv4.ip_forward = 0`.
4. **Hypothesis:** Linux kernel IPv4 routing between interfaces is disabled.
5. **Isolation method:** Check `sysctl net.ipv4.ip_forward` and `/etc/sysctl.d/*.conf`.
6. **Root cause:** `net.ipv4.ip_forward = 1` was either never set or only applied temporarily via `sysctl -w` and lost on reboot.
7. **Fix:** Persist `net.ipv4.ip_forward = 1` in `/etc/sysctl.d/99-router.conf` and apply with `sudo sysctl --system`.
8. **Verification:** `sysctl net.ipv4.ip_forward` returns `1`; `ping 10.0.1.10` succeeds.
9. **Prevention:** Manage `/etc/sysctl.d/99-router.conf` via Ansible `ansible.posix.sysctl`.
- *Diagnostic Reasoning & Trade-offs:* `sysctl -w` is ephemeral; persisting in `/etc/sysctl.d/99-router.conf` ensures `99-` overrides earlier distro defaults (`50-`, `10-`).

### Scenario 14: Broken NAT — Masquerade / DNAT (`fw.nusantara.id`)
1. **Initial condition:** Internal hosts cannot reach WAN (`vmbr2=WAN`), or WAN clients cannot reach `www.nusantara.id` via `200.200.200.254:443`.
2. **Symptom:** `curl https://200.200.200.254` from WAN times out; `tcpdump -n` on `vmbr4=DMZ` shows packets never arriving or replies never returning.
3. **Diagnostic evidence:** `sudo nft list table ip nat` shows missing `prerouting` DNAT rule or `masquerade` bound to wrong `oifname` (e.g., `eth0` instead of `ens3`).
4. **Hypothesis:** Interface name mismatch or missing `hook prerouting`/`postrouting` priority in `nftables`.
5. **Isolation method:** Run `ip -br link` to get exact NIC names and compare against `sudo nft list table ip nat`; run `sudo tcpdump -ni any port 443` during a connection attempt.
6. **Root cause:** Wrong interface name in `oifname`/`iifname` or missing `dnat to 10.0.2.10:443` rule.
7. **Fix:** Correct interface names and `dnat`/`masquerade` rules in `/etc/nftables.conf`, validate with `nft -c -f`, and reload `nftables`.
8. **Verification:** `curl -I --resolve www.nusantara.id:443:200.200.200.254 https://www.nusantara.id` returns `200 OK` from WAN.
9. **Prevention:** Dynamically reference interface names via Ansible facts (`ansible_default_ipv4.interface`).
- *Diagnostic Reasoning & Trade-offs:* `nftables` evaluates `iifname`/`oifname` as exact string matches; if predictable interface names (`ens3` vs `eth0`) differ between VMs, rules silently fail to match without throwing syntax errors.

### Scenario 15: Missing VPN Route (`fw.nusantara.id` / `client.nusantara.id`)
1. **Initial condition:** OpenVPN connects (`tun0` gets `10.0.10.x`), and `ping 10.0.10.1` succeeds, but `10.0.1.0/24` (`vmbr3=INT`) is unreachable.
2. **Symptom:** `ping 10.0.1.10` routes out `eth0` (`vmbr2=WAN`) or returns `Network is unreachable` / times out.
3. **Diagnostic evidence:** `ip route get 10.0.1.10` on `client.nusantara.id` shows `via 200.200.200.254 dev eth0` instead of `dev tun0`.
4. **Hypothesis:** OpenVPN server `/etc/openvpn/server/server.conf` is missing `push "route 10.0.1.0 255.255.255.0"` (or `route-nopull` is set on client).
5. **Isolation method:** Inspect `PUSH_REPLY` in client OpenVPN log (`verb 3`) and `ip route show dev tun0`.
6. **Root cause:** Missing `push "route 10.0.1.0 255.255.255.0"` and `push "route 10.0.2.0 255.255.255.0"` in `server.conf`.
7. **Fix:** Add both `push "route ..."` directives to `/etc/openvpn/server/server.conf`, restart `openvpn-server@server`, and reconnect client.
8. **Verification:** `ip route get 10.0.1.10` shows `dev tun0`.
9. **Prevention:** Assert `ip route | grep 10.0.1.0/24` in post-VPN verification scripts.
- *Diagnostic Reasoning & Trade-offs:* `ip route get <dest>` asks the kernel FIB directly which interface and source IP will be used, eliminating guesswork from reading long routing tables.

### Scenario 16: OpenVPN LDAP Auth Fail (`fw.nusantara.id`)
1. **Initial condition:** `client.nusantara.id` connects to `200.200.200.254:1194` with `/etc/openvpn/auth/user.txt`.
2. **Symptom:** Client logs `AUTH: Received control message: AUTH_FAILED` and exits.
3. **Diagnostic evidence:** `journalctl -u openvpn-server@server` shows `TLS Auth Error: Auth Username/Password verification failed for peer` or PAM/LDAP bind error.
4. **Hypothesis:** Bad password/username in `user.txt`, CRLF line endings, or broken PAM/LDAP connectivity from `fw.nusantara.id` to `10.0.1.10` (`vmbr3=INT`).
5. **Isolation method:** Test `ldapwhoami -H ldaps://int-mail.nusantara.id -D "uid=boaz,ou=People,dc=nusantara,dc=id" -w 'Skill39!'` from `fw.nusantara.id`, and inspect `cat -A /etc/openvpn/auth/user.txt` on client.
6. **Root cause:** Either `user.txt` had trailing spaces/wrong password, or `nslcd`/`pam_ldap` on `gw` could not reach/trust `int-mail.nusantara.id`.
7. **Fix:** Fix `user.txt` (or `nslcd.conf` / CA trust on `fw.nusantara.id`) and restart `nslcd` / reconnect OpenVPN.
8. **Verification:** Client logs `Initialization Sequence Completed`.
9. **Prevention:** Never edit `user.txt` on Windows; validate LDAP bind from `fw.nusantara.id` independently.
- *Diagnostic Reasoning & Trade-offs:* `cat -A` reveals invisible `\r` (`^M`) and trailing spaces (`$`) that `cat` hides.

### Scenario 17: Postfix Mail Queue Stuck (`int-mail.nusantara.id`)
1. **Initial condition:** Email submitted via port `587` or Roundcube is accepted by Postfix (`250 OK`), but never arrives in `Maildir`.
2. **Symptom:** Recipient Inbox remains empty; `mailq` shows messages in `deferred` state.
3. **Diagnostic evidence:** `mailq` prints `(connect to int-mail.nusantara.id[private/dovecot-lmtp]: No such file or directory)` or `(Host or domain name not found)`.
4. **Hypothesis:** Postfix `virtual_transport` (Dovecot LMTP socket) is unreachable, or chroot `/var/spool/postfix/etc/resolv.conf` is stale.
5. **Isolation method:** Run `postqueue -p`, inspect `/var/log/mail.log`, and check `ls -l /var/spool/postfix/private/dovecot-lmtp`.
6. **Root cause:** Dovecot `service lmtp` listener in `/etc/dovecot/conf.d/10-master.conf` was not configured inside `/var/spool/postfix/private/dovecot-lmtp` (or `dovecot` is down).
7. **Fix:** Configure Dovecot LMTP unix listener at `/var/spool/postfix/private/dovecot-lmtp` (`user = postfix`, `group = postfix`, `mode = 0600`), restart Dovecot, and run `sudo postqueue -f`.
8. **Verification:** `mailq` reports `Mail queue is empty`; message appears in `Maildir/new/`.
9. **Prevention:** Monitor `mailq | grep -c '^[A-F0-9]'` as part of health checks.
- *Diagnostic Reasoning & Trade-offs:* Postfix runs `smtp`/`lmtp` daemons chrooted in `/var/spool/postfix` by default on Debian, so Dovecot must place its Unix socket *inside* `/var/spool/postfix/private/`.

### Scenario 18: Dovecot Mailbox Permissions Error (`int-mail.nusantara.id`)
1. **Initial condition:** Postfix delivers mail or user logs into Dovecot IMAPS/Roundcube.
2. **Symptom:** Dovecot logs `Error: chdir(/var/mail/vhosts/nusantara.id/boaz/) failed: Permission denied` or `Internal error occurred`.
3. **Diagnostic evidence:** `journalctl -u dovecot` shows `stat(/var/mail/vhosts/nusantara.id/boaz/Maildir) failed: Permission denied (euid=5000(vmail) egid=5000(vmail))`.
4. **Hypothesis:** `/var/mail/vhosts/` is owned by `root:root` instead of `vmail:vmail` (UID/GID `5000`).
5. **Isolation method:** Run `ls -ld /var/mail/vhosts /var/mail/vhosts/nusantara.id/boaz` and `id vmail`.
6. **Root cause:** Directory created manually as `root` without `chown -R vmail:vmail /var/mail/vhosts`.
7. **Fix:** `sudo chown -R vmail:vmail /var/mail/vhosts && sudo chmod -R 0700 /var/mail/vhosts`.
8. **Verification:** `doveadm mailbox status -u boaz@nusantara.id all INBOX` succeeds without error.
9. **Prevention:** Manage `/var/mail/vhosts` ownership (`owner: vmail`, `group: vmail`) via Ansible.
- *Diagnostic Reasoning & Trade-offs:* Using `0700` on `vmail:vmail` protects user mail privacy while allowing Dovecot's `vmail` UID (`5000`) full access; never use `chmod 777`.

### Scenario 19: Ansible YAML / Jinja2 Syntax Error (`web-02.nusantara.id`)
1. **Initial condition:** Playbook or template edited on `web-02.nusantara.id` (`vmbr1=MGMT`).
2. **Symptom:** `ansible-playbook site.yml` aborts immediately with `ERROR! We were unable to read either as JSON nor YAML` or `Syntax Error while loading YAML`.
3. **Diagnostic evidence:** Error points to exact file and line/column (e.g., `roles/nginx/tasks/main.yml: line 14, column 7`).
4. **Hypothesis:** Tab character used instead of spaces, inconsistent indentation, or unquoted colon `:` inside a string value.
5. **Isolation method:** Run `ansible-playbook --syntax-check site.yml` and `yamllint .`.
6. **Root cause:** 3-space indentation mismatch or unquoted Jinja2 `{{ var }}` starting a value.
7. **Fix:** Quote strings containing `:` or starting with `{{ }}`, fix 2-space indentation.
8. **Verification:** `ansible-playbook --syntax-check site.yml` exits `0`.
9. **Prevention:** Enable `yamllint` and `ansible-lint` pre-commit hooks.
- *Diagnostic Reasoning & Trade-offs:* `--syntax-check` parses all YAML/Jinja2 locally in <1s without touching remote hosts over SSH.

### Scenario 20: Ansible Non-Idempotent Task (`web-02.nusantara.id`)
1. **Initial condition:** Playbook runs cleanly on first execution, but reports `changed` on every subsequent run.
2. **Symptom:** Second run of `ansible-playbook site.yml` reports `changed=3` instead of `changed=0`.
3. **Diagnostic evidence:** Task output highlights `ansible.builtin.shell` or `command` (e.g., `update-ca-certificates` or `useradd` / `openssl`) executing unconditionally.
4. **Hypothesis:** Imperative `shell`/`command` task lacks `creates:` or `changed_when:` guard, or a template outputs a dynamic timestamp (`ansible_date_time`).
5. **Isolation method:** Re-run with `--diff --check` to see which task and file diff triggers `changed`.
6. **Root cause:** Unchecked `shell` module or non-deterministic template content.
7. **Fix:** Replace `shell` with native idempotent modules (`ansible.builtin.user`, `copy`, `template`) or add `args: { creates: ... }` / `changed_when: false`.
8. **Verification:** Run `ansible-playbook site.yml` twice; second run reports `changed=0, failed=0`.
9. **Prevention:** Enforce `changed=0` check in M16 Check 23/24.
- *Diagnostic Reasoning & Trade-offs:* Non-idempotent tasks trigger unnecessary `notify:` handlers (e.g., restarting `nginx` or `haproxy` on every run), causing micro-outages during routine compliance runs.

### Scenario 21: Post-VPN DNS Failure (`client.nusantara.id`)
1. **Initial condition:** `sudo openvpn --config /etc/openvpn/client/client.ovpn` connects cleanly (`Initialization Sequence Completed`).
2. **Symptom:** `ping 10.0.1.10` succeeds, but `curl https://www.int.nusantara.id` fails with `Could not resolve host: www.int.nusantara.id`.
3. **Diagnostic evidence:** `cat /etc/resolv.conf` still shows `nameserver 200.200.200.254` or `8.8.8.8` instead of `10.0.1.10`.
4. **Hypothesis:** Server did not push `dhcp-option DNS 10.0.1.10`, or client lacks `script-security 2` + `up /etc/openvpn/update-resolv-conf` (or `openresolv` is not installed).
5. **Isolation method:** Check OpenVPN client log for `PUSH_REPLY.*dhcp-option DNS`, check `which resolvconf`, and inspect `/etc/resolv.conf`.
6. **Root cause:** Missing `openresolv` package or omitted `up`/`down` hook in `/etc/openvpn/client/client.ovpn`.
7. **Fix:** `sudo apt install -y openresolv`, ensure `script-security 2` and `up/down /etc/openvpn/update-resolv-conf` are in `client.ovpn`, and restart OpenVPN.
8. **Verification:** `cat /etc/resolv.conf` lists `nameserver 10.0.1.10` first; `dig +short www.int.nusantara.id` resolves.
9. **Prevention:** Verify DNS resolution immediately after `tun0` comes up in automated client tests.
- *Diagnostic Reasoning & Trade-offs:* `ping 10.0.1.10` passing proves L3 routing and `nftables` `forward` are healthy, immediately narrowing the blast radius to DNS (`resolv.conf` / `ns1`).

---

## G. Command Anatomy

### 1. `tcpdump` (Packet-Level Isolation)

#### A. Problem & Motivation
Logs and `curl` timeouts tell you *that* a connection failed, not *where* the packet died. `tcpdump` captures live kernel frames at each interface (`eth0`, `tun0`, `vmbr4=DMZ`, `vmbr3=INT`) to prove whether a packet arrived, was dropped by `nftables`, or lacked a return route.

#### B. Command Identity
- **Binary:** `/usr/bin/tcpdump`
- **Package:** `tcpdump` (linked against `libpcap`)
- **Upstream:** The Tcpdump Group (`tcpdump.org`)

#### C. Syntax Grammar
```text
tcpdump [-n] [-i <iface>] [-c <count>] [-v|-vv] [-w <file.pcap>] [BPF_expression]
```

#### D. Token-by-Token Explanation
```bash
sudo tcpdump -ni any host 10.0.1.10 and port 587 -c 10
```

| Token | Role | Explanation |
| :--- | :--- | :--- |
| `sudo` | Privilege wrapper | Required for `CAP_NET_RAW` + `CAP_NET_ADMIN` to open `AF_PACKET` raw sockets |
| `tcpdump` | Packet sniffer | Captures and decodes network frames matching the BPF filter |
| `-n` | Disable DNS/port lookup | **Critical:** prevents `tcpdump` from stalling on reverse DNS when DNS is broken |
| `-i any` | Capture interface | Listens across all interfaces simultaneously (`eth0`, `tun0`, etc.) using Linux cooked-mode |
| `host 10.0.1.10 and port 587` | BPF filter | Kernel-level Berkeley Packet Filter; drops non-matching frames before userspace copy |
| `-c 10` | Packet cap | Exits cleanly after 10 matching packets |

#### E. Engineering Decision Analysis
- **Always pass `-n`:** Without `-n`, `tcpdump` issues a PTR lookup for every captured IP—if `ns1` (`10.0.1.10`) is the broken component, `tcpdump` hangs for 5–10 seconds per packet.
- **`-i any` vs. specific NIC (`-i ens3`):** `-i any` shows packets entering on `tun0` and leaving on `eth_int` in one terminal, proving forwarding/NAT in a single view; note `-i any` disables promiscuous mode.

#### F. I/O Semantics
- **Input:** Raw kernel `AF_PACKET` frames.
- **Output:** Timestamped packet summaries to `stdout`; capture stats (`N packets captured`) to `stderr`.
- **Side Effects:** Read-only (puts specific NIC into promiscuous mode unless `-p` or `-i any` is used).
- **Exit Status:** `0` on clean exit; `1` on invalid BPF syntax or permission denied.

#### G. Reproducible Execution & Observation
```text
10:15:01.123456 tun0  In  IP 10.0.10.2.51234 > 10.0.1.10.587: Flags [S], seq 12345, win 64240, length 0
10:15:01.123890 eth2  Out IP 10.0.10.2.51234 > 10.0.1.10.587: Flags [S], seq 12345, win 64240, length 0
10:15:01.124102 eth2  In  IP 10.0.1.10.587 > 10.0.10.2.51234: Flags [S.], seq 67890, ack 12346, length 0
```

#### H. Variations & Counterexamples
- **Valid (Save for Wireshark):** `sudo tcpdump -ni any -w /tmp/cap.pcap port 443`
- **Counterexample (Missing `-n` during DNS outage):** `sudo tcpdump -i any port 53` stalls trying to resolve the DNS server's own IP.

#### I. Verification & Troubleshooting
- `[S]` seen on `tun0` `In`, **not** on `eth_int` `Out` -> `gw` `ip_forward=0` or `nftables` `forward` drop.
- `[S]` seen on `eth_int` `Out`, no `[S.]` reply -> target service down or missing return route on target.

#### J. Discovery & Transfer
- `man 8 tcpdump`, `man 7 pcap-filter`
- **Distro Transfer:** Identical on Debian and RHEL.

---

### 2. `ss` (Socket Statistics)

#### A. Problem & Motivation
Before blaming `nftables` or routing for a `Connection refused` or timeout, you must prove a daemon is actually listening on the expected IPv4/IPv6 address and port (`0.0.0.0:443` vs `127.0.0.1:443`). `ss` queries the kernel's `netlink` (`sock_diag`) interface directly, replacing deprecated `netstat`.

#### B. Command Identity
- **Binary:** `/usr/bin/ss`
- **Package:** `iproute2` (Debian `main`; RHEL `iproute`)
- **Upstream:** Linux `iproute2` maintainers

#### C. Syntax Grammar
```text
ss [-t] [-u] [-l] [-p] [-n] [filter]
```

#### D. Token-by-Token Explanation
```bash
sudo ss -tulpn | grep -E ':(53|80|443|587|636|993)\b'
```

| Token | Role | Explanation |
| :--- | :--- | :--- |
| `sudo` | Privilege wrapper | Required for `-p` to read `/proc/<pid>/fd` of root-owned daemons |
| `ss` | Socket inspector | Queries kernel `tcp_diag` / `udp_diag` via Netlink |
| `-t` | TCP filter | Shows TCP sockets |
| `-u` | UDP filter | Shows UDP sockets (e.g., `1194` OpenVPN, `53` BIND9) |
| `-l` | Listening only | Filters to `LISTEN` / `UNCONN` server sockets (excludes ephemeral client connections) |
| `-p` | Process info | Prints `users:(("haproxy",pid=1234,fd=7))` |
| `-n` | Numeric ports | Prints `:443` instead of `:https` (faster and unambiguous) |

#### E. Engineering Decision Analysis
- **`ss` vs. `netstat`:** `netstat` parses `/proc/net/tcp` text files and is slow/unmaintained; `ss` uses binary Netlink `sock_diag` and is O(1) fast even with thousands of sockets.
- **Always check `Local Address`:** A service bound to `127.0.0.1:389` passes `ss -tulpn | grep 389` if you don't read the IP column, yet rejects all remote connections!

#### F. I/O Semantics
- **Input:** Kernel Netlink `NETLINK_SOCK_DIAG`.
- **Output:** Tabular socket list to `stdout`.
- **Side Effects:** None (read-only).
- **Exit Status:** `0` on success; non-zero on invalid filter expression.

#### G. Reproducible Execution & Observation
```text
Netid State  Recv-Q Send-Q Local Address:Port  Peer Address:Port Process
tcp   LISTEN 0      4096   0.0.0.0:443         0.0.0.0:*         users:(("haproxy",pid=912,fd=6))
udp   UNCONN 0      0      0.0.0.0:1194        0.0.0.0:*         users:(("openvpn",pid=845,fd=5))
```

#### H. Variations & Counterexamples
- **Valid (Inspect Established Connections):** `ss -tnp state established '( dport = :636 or sport = :636 )'`
- **Counterexample (Omitting `sudo` with `-p`):** Process names are silently omitted for root-owned daemons (`haproxy`, `slapd`, `openvpn`).

#### I. Verification & Troubleshooting
- Empty output for port `636` -> `slapd` missing `ldaps:///` in `/etc/default/slapd`.
- Bound to `127.0.0.1:80` -> Nginx/Postfix `listen` / `inet_interfaces` misconfigured for loopback only.

#### J. Discovery & Transfer
- `man 8 ss`, `ss --help`
- **Distro Transfer:** Identical on Debian and RHEL.

---

### 3. `nft` (nftables CLI)

#### A. Problem & Motivation
During an outage, guessing which firewall rule dropped a packet leads to dangerous `nft flush ruleset` workarounds. `nft` lets engineers inspect the exact active Netfilter tables, chains, packet counters, and syntax-check `/etc/nftables.conf` before applying changes.

#### B. Command Identity
- **Binary:** `/usr/sbin/nft`
- **Package:** `nftables` (Debian `main`; RHEL `nftables`)
- **Upstream:** Netfilter Project (`netfilter.org`)

#### C. Syntax Grammar
```text
nft [-c] [-a] [-n] <command> [args...]
```

#### D. Token-by-Token Explanation
```bash
sudo nft -c -f /etc/nftables.conf
sudo nft -a list chain inet filter forward
```

| Token | Role | Explanation |
| :--- | :--- | :--- |
| `sudo` | Privilege wrapper | Required for `CAP_NET_ADMIN` to read/modify Netfilter kernel tables |
| `nft` | Netfilter CLI | Communicates with `nf_tables` kernel subsystem via Netlink |
| `-c` (`--check`) | Dry-run validator | Parses `/etc/nftables.conf` without altering live kernel rules |
| `-f <file>` | File input | Loads ruleset from file |
| `-a` (`--handle`) | Rule handles | Prints `# handle N` on each rule for surgical `delete rule ... handle N` |
| `list chain inet filter forward` | Inspection | Displays only the `forward` chain in `inet filter` (instead of the entire ruleset) |

#### E. Engineering Decision Analysis
- **`nft -c -f` before `systemctl reload nftables`:** A syntax error in `/etc/nftables.conf` causes `nftables.service` reload to fail; checking with `-c` first prevents broken firewall states.
- **Counters (`counter`) on drop/accept rules:** Adding `counter` to key rules (`iifname "tun0" oifname "eth_int" counter accept`) lets you verify in real time whether packets are hitting that exact rule.

#### F. I/O Semantics
- **Input:** CLI commands or `/etc/nftables.conf`.
- **Output:** Ruleset/chain listing to `stdout`; syntax errors with line numbers to `stderr`.
- **Side Effects:** `list` and `-c` are read-only; `-f` (without `-c`) atomically replaces/updates kernel Netfilter tables.
- **Exit Status:** `0` on valid syntax / success; `1` on syntax or Netlink error.

#### G. Reproducible Execution & Observation
```text
table inet filter {
  chain forward {
    type filter hook forward priority filter; policy drop;
    ct state established,related accept # handle 4
    iifname "tun0" oifname "eth_int" accept # handle 5
  }
}
```

#### H. Variations & Counterexamples
- **Valid (Live Packet Tracing):** `sudo nft add rule inet filter forward ip daddr 10.0.1.10 meta nftrace set 1` followed by `sudo nft monitor trace`.
- **Counterexample (`nft flush ruleset`):** Wipes all firewalling and NAT (`prerouting`/`postrouting`), breaking DMZ DNAT and exposing `vmbr3=INT` to `vmbr2=WAN`.

#### I. Verification & Troubleshooting
- `policy drop` with rule placed *below* an unconditional `drop` -> rule never reached; reorder in `/etc/nftables.conf`.

#### J. Discovery & Transfer
- `man 8 nft`, `wiki.nftables.org`
- **Distro Transfer:** Identical `nft` binary on Debian 12 and RHEL 9 (RHEL `firewalld` uses `nftables` as its backend).

---

## H. Configuration Anatomy

### 1. `/etc/nftables.conf` (`fw.nusantara.id`)
#### Character-Level Anatomy
```nft
#!/usr/sbin/nft -f
flush ruleset

table inet filter {
    chain forward {
        type filter hook forward priority 0; policy drop;
        ct state established,related accept
        iifname "tun0" oifname "ens4" accept
    }
}
```
- **Shebang (`#!/usr/sbin/nft -f`):** Allows `/etc/nftables.conf` to be executed directly as a script (`nft -f`).
- **Semicolons (`;`):** Mandatory statement separators inside chain definitions (`type filter hook forward priority 0; policy drop;`). Omitting `;` causes a parser error.
- **Double Quotes (`"tun0"`, `"ens4"`):** Interface names (`iifname`/`oifname`) must be quoted strings. `iifname` resolves interface names dynamically at packet evaluation time (essential for `tun0`, which may not exist at boot before OpenVPN starts!).

#### Semantic-Level Anatomy
- **`table inet filter`:** `inet` family processes both IPv4 and IPv6 in one table; `ip nat` is used for IPv4 `prerouting` DNAT and `postrouting` `masquerade`.
- **`hook forward` vs `hook input`:** Transit packets (`client` -> `gw` -> `mail`) **never** enter `input` or `output`; they traverse `prerouting` -> `forward` -> `postrouting`.
- **Atomic Replacement:** `flush ruleset` inside `/etc/nftables.conf` runs inside a single Netlink transaction when loaded with `nft -f`, preventing race conditions.

### 2. `/etc/sysctl.d/99-router.conf` (`fw.nusantara.id`)
#### Character-Level & Semantic-Level Anatomy
```ini
net.ipv4.ip_forward = 1
```
- **Lexical Order:** `systemd-sysctl` reads `/etc/sysctl.d/*.conf` in ASCII lexicographical order; `99-` ensures it overrides earlier distro files.
- **Validation & Apply:** `sudo sysctl --system` loads all drop-ins; `sysctl net.ipv4.ip_forward` verifies kernel `/proc/sys/net/ipv4/ip_forward` equals `1`.

##### Directive-by-Directive Engineering Breakdown (Failure Engineering & Recovery)

1. **`flush ruleset` (Netfilter Transaction Atomicity)**
   - **What it controls:** Clears all kernel netfilter tables and chains prior to applying the new ruleset.
   - **Fault-recovery mechanism:** When recovering from a firewall misconfiguration that locked out traffic, executing `nft -f /etc/nftables.conf` ensures that corrupt or overlapping rules are deleted in the same atomic Netlink operation that reinstates valid filtering. If the replacement file has a syntax error, the kernel rolls back the transaction, preventing total service disconnection.

2. **`ct state established,related accept` (Stateful Return Path Guard)**
   - **What it controls:** Bidirectional connection tracking via the `nf_conntrack` table.
   - **The Asymmetric Return Path Trap:** If an administrator adds a forward rule allowing outbound connections from `tun0` to `INT`, but forgets `ct state established,related accept`, outgoing SYN packets reach the server, but the server's SYN-ACK return packets are dropped by the firewall! The client hangs forever waiting for the TCP handshake.

3. **`net.ipv4.ip_forward = 1` (Kernel FIB Forwarding Engine)**
   - **What it controls:** Enables the Linux kernel to route IPv4 packets between different network interfaces.
   - **The Silent Dropper:** When `net.ipv4.ip_forward = 0`, the kernel's Layer 3 IP stack discards any incoming transit packet whose destination IP does not match a locally assigned interface IP address. No ICMP error or firewall log is generated; traffic simply vanishes without a trace!

---

#### Meaningful Variations & Troubleshooting

- **Tracing Dropped Packets in Real-Time:** To pinpoint which nftables rule is dropping a packet during failure triage:
  `sudo nft add rule inet filter forward ip daddr 10.0.1.10 meta nftrace set 1 && sudo nft monitor trace`

| Misconfiguration Pattern | Failure Type | Observable Error / Diagnostic Symptom | Root Cause & Exact Fix |
| :--- | :--- | :--- | :--- |
| `ip_forward` set to 0 | Complete Routing Blackout | All inter-VLAN and VPN client traffic ceases; ping to firewall works, ping past firewall fails. | Kernel FIB forwarding disabled. Fix: `echo 1 > /proc/sys/net/ipv4/ip_forward` and verify `/etc/sysctl.d/99-router.conf`. |
| `ct state` omitted in forward chain | Handshake Hang | Client sends TCP SYN, server receives it, but client never receives SYN-ACK. | Return packets dropped by default forward drop policy. Fix: Add `ct state established,related accept` at the top of `chain forward`. |
| Interface name discrepancy (`ens4` vs `eth1`) | Interface Rule Mismatch | Traffic through new interface dropped; `nftables` rules never increment packet counters. | Inconsistent interface naming across Debian kernels. Fix: Check actual names with `ip -br link` and update `/etc/nftables.conf`. |

---

## I. Verification Matrix

Every failure scenario above maps directly to one or more of the **25 M16 Integration Checks** (see [troubleshooting-index.md](../troubleshooting-index.md)).

---

## J. Common Failure Modes

- **Symptom-chasing without isolation:** Editing HAProxy when Nginx is down, or disabling `nftables` instead of fixing a single `forward` rule.
- **Forgetting `-n` in `tcpdump`:** Causes multi-second hangs when DNS (`10.0.1.10`) is the broken component.

---

## K. Fault-Injection & Troubleshooting Lab

### Full LKS 2026 Timed Recovery Simulation (60 Minutes)
An instructor or partner injects **5 simultaneous faults** from the 21 scenarios above (e.g., Scenario 3 Missing PTR, Scenario 7 Wrong SAN, Scenario 12 Wrong `nftables` chain, Scenario 17 Postfix queue stuck, Scenario 21 Post-VPN DNS failure).

**Rules of Engagement:**
1. You may **not** flush `nftables` (`nft flush ruleset`) or disable TLS verification (`curl -k`).
2. Start by running the **M16 25-point verification suite** to generate a baseline failure map.
3. Group failures by dependency order: **Layer 3/NAT (`gw`) -> DNS (`ns1`) -> PKI/LDAP -> HAProxy/Nginx -> Mail -> Client**.
4. For each fault, document all 9 parts before applying the fix.
5. Target: All 25 M16 checks `PASS` within 60 minutes.

---

## L. Security Hardening

Never "fix" a failure by weakening security controls:
- Do **not** set `nftables` `forward` policy to `accept`.
- Do **not** `chmod 777` `/var/mail/vhosts` or `/etc/openvpn/auth/user.txt`.
- Do **not** disable `remote-cert-tls server` or `tls-version-min`.

---

## M. Automation Readiness

Convert every root-cause fix into an Ansible task or `validate:` check so the same human error cannot recur on future deployments.

---

## N. Completion Criteria

Milestone 17 is complete when you have:
- [ ] Diagnosed and resolved all 21 failure scenarios using the 9-part method.
- [ ] Passed the 60-minute multi-fault LKS 2026 recovery simulation with all 25 M16 checks green.

---

## O. Checkpoint Questions

1. A client over OpenVPN can `ping 10.0.2.10` and `curl --resolve www.int.nusantara.id:443:10.0.2.10 https://www.int.nusantara.id` succeeds, but `curl https://www.int.nusantara.id` fails. Which layer is broken and why?
2. `mailq` shows `(connect to int-mail.nusantara.id[private/dovecot-lmtp]: No such file or directory)`. Which two daemons are involved and how do you isolate the cause?
3. Why does `ansible-playbook site.yml` reporting `changed=1` on a second run indicate a production risk?

---

## P. Further Reading

- Linux `nft(8)`, `tcpdump(8)`, `ss(8)`, `journalctl(1)` man-pages
- BIND 9 `named-checkzone(8)` & `rndc(8)`
- OpenSSL `openssl-s_client(1ssl)` & `openssl-x509(1ssl)`
- Postfix `postqueue(1)` & `postconf(5)`; Dovecot `doveadm(1)`
- Systems Engineering: Brendan Gregg, *Systems Performance* (USE Method & Systematic Troubleshooting)
