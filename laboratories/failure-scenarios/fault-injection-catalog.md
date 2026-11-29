# Fault-Injection Catalog (14 Core Infrastructure Failure Scenarios)

This catalog documents 14 high-frequency, real-world Linux systems and network engineering failure scenarios. Each entry provides a controlled **Injection Method**, the **Observed Symptom**, a structured **Diagnostic Workflow** (following OSI / kernel-path / service-layer isolation), and the **Root Cause**.

---

## Summary Index

| # | Scenario | Layer / Domain | Primary Diagnostic Tools |
| :--- | :--- | :--- | :--- |
| 1 | Wrong Subnet Mask | L2/L3 Networking | `ip addr`, `ip route`, `arping`, `tcpdump` |
| 2 | Missing Default Gateway | L3 Routing | `ip route get`, `traceroute`, `ip -4 route` |
| 3 | Broken DNS Delegation | DNS / Resolution | `dig +trace`, `delv`, `named-checkzone` |
| 4 | Firewall Rule Ordering | Packet Filtering (`nftables`) | `nft list ruleset`, `nft monitor trace` |
| 5 | Broken / Asymmetric NAT | Netfilter Conntrack / NAT | `conntrack -L`, `tcpdump -ni any`, `nft list table ip nat` |
| 6 | Invalid / Expired X.509 Cert Chain | TLS / PKI | `openssl s_client`, `openssl x509`, `update-ca-certificates` |
| 7 | OpenLDAP Schema / ACL Failure | Directory Services (`slapd`) | `ldapsearch -d 1`, `slapcat -n 0`, `sssctl` |
| 8 | SMTP Submission Auth Failure | Mail Transfer (Postfix/Dovecot) | `swaks`, `postconf -n`, `/var/log/mail.log` |
| 9 | IMAP Mailbox Mapping Failure | Mail Delivery (Dovecot/LMTP) | `doveadm user`, `postmap -q`, `ls -l /var/vmail` |
| 10 | Nginx Reverse-Proxy / FastCGI Error | Web / App Tier | `nginx -t`, `/var/log/nginx/error.log`, `ss -xlnp` |
| 11 | HAProxy Backend Health Failure | Load Balancing (L7) | `socat /run/haproxy/admin.sock`, `curl -i`, `haproxy.log` |
| 12 | Broken `systemd` Unit Dependency | Init / Service Management | `systemctl status`, `systemd-analyze verify`, `journalctl` |
| 13 | Ansible Idempotency Failure | Configuration Management | `ansible-playbook --check --diff`, `PLAY RECAP` |
| 14 | Storage / Inode Exhaustion | Filesystem / Storage | `df -h`, `df -i`, `lsof +L1`, `du -xhd1` |

---

## 1. Wrong Subnet Mask

- **Injection Method**:
  On a host in `10.20.10.0/24` (e.g., `10.20.10.20`), reconfigure the interface with an overly narrow or overly broad prefix:
  ```bash
  sudo ip addr replace 10.20.10.20/28 dev eth0
  ```
  *(With `/28`, the host believes `10.20.10.16–31` is local, while `10.20.10.1` gateway or `10.20.10.40` is "remote".)*
- **Observed Symptom**:
  Communication works to `10.20.10.21` (inside `.16–31`) but fails completely to `10.20.10.1` (`Network is unreachable` or ARP never sent for gateway), breaking all off-subnet traffic.
- **Diagnostic Workflow**:
  1. Inspect assigned CIDR and kernel-generated connected route: `ip -br addr show eth0` and `ip route show dev eth0`.
  2. Test route lookup for the gateway: `ip route get 10.20.10.1` (returns `RTNETLINK answers: Network is unreachable` if gateway falls outside the configured prefix, or routes via wrong interface).
  3. Capture ARP on the wire: `sudo tcpdump -ni eth0 arp` (no ARP request is emitted for `10.20.10.1` because the kernel does not consider it on-link).
- **Root Cause**:
  Mismatched CIDR prefix length (`/28` instead of `/24`) causes the kernel's L3 forwarding table to misclassify on-link peers as off-link (or vice versa, causing ARP timeouts for off-link IPs when the mask is too broad, e.g., `/16` instead of `/24`).

---

## 2. Missing Default Gateway

- **Injection Method**:
  Delete the default route on a client host (`app01.sea.lab`):
  ```bash
  sudo ip route del default
  ```
- **Observed Symptom**:
  Same-subnet pings (`ping 10.20.20.1`) succeed, but all cross-subnet connections (`10.20.10.20`) fail immediately with `connect: Network is unreachable`.
- **Diagnostic Workflow**:
  1. Check routing table: `ip -4 route show` — observe absence of `default via 10.20.20.1 dev eth0`.
  2. Verify specific path resolution: `ip route get 10.20.10.20` -> `RTNETLINK answers: Network is unreachable`.
  3. Verify Netplan / NetworkManager / `ifupdown` persistent configuration (`gateway4:` / `routes:` / `ipv4.gateway`).
- **Root Cause**:
  Without a `0.0.0.0/0` (default) route—or a specific static route for `10.20.10.0/24`—the kernel has no next-hop entry in the FIB (`main` routing table) for non-local destinations and drops the packet before transmission.

---

## 3. Broken DNS Delegation

- **Injection Method**:
  In the parent zone (`lab.`), point the `NS` delegation for `sea.lab.` to an unresolvable or wrong IP glue record (`ns1.sea.lab. IN A 10.20.10.99`), or omit the glue `A` record when the authoritative NS is in-bailiwick (`ns1.sea.lab`).
- **Observed Symptom**:
  Recursive resolvers (`Unbound`/`Bind9`) return `SERVFAIL` for `ldap01.sea.lab` while direct queries to `10.20.10.10` (`dig @10.20.10.10 ldap01.sea.lab`) succeed.
- **Diagnostic Workflow**:
  1. Bypass the local cache and trace from root/parent: `dig +trace ldap01.sea.lab`.
  2. Observe where the referral chain breaks (referral points to `ns1.sea.lab` with wrong/missing glue IP).
  3. Validate zone syntax and glue records on the parent and child authoritative servers (`named-checkzone sea.lab /etc/bind/db.sea.lab`).
- **Root Cause**:
  Iterative resolvers rely on parent `NS` referrals + in-bailiwick glue `A`/`AAAA` records to reach the child authoritative nameserver. Missing or stale glue breaks the referral chain, causing `SERVFAIL` after query timeout.

---

## 4. Firewall Rule Ordering

- **Injection Method**:
  Insert a `drop` or `reject` rule above an `accept` rule in `nftables`:
  ```bash
  sudo nft insert rule inet filter input ip saddr 10.20.20.0/24 drop
  # Placed before: tcp dport 443 accept
  ```
- **Observed Symptom**:
  All traffic from `10.20.20.0/24` to port `443` times out (or receives `ICMP port unreachable` if `reject`), even though `tcp dport 443 accept` is visibly present in the ruleset.
- **Diagnostic Workflow**:
  1. List the full ruleset with rule handles and packet counters: `sudo nft -a list ruleset`.
  2. Observe the `drop` rule's `counter packets` incrementing while the `accept` rule below it stays at `0`.
  3. Use `nftrace` (`nft add rule inet filter input meta nftrace set 1` + `nft monitor trace`) to watch the exact rule verdict on a live packet.
- **Root Cause**:
  `nftables` (and `iptables`) chains evaluate rules sequentially top-to-bottom on a **first-match-wins** basis for terminal verdicts (`accept`, `drop`, `reject`). A broad `drop` rule placed before a specific `accept` rule short-circuits evaluation.

---

## 5. Broken / Asymmetric NAT

- **Injection Method**:
  On a gateway (`gw01`), omit the `masquerade` / `snat` rule for outbound traffic from `10.20.20.0/24` going to an external network lacking a return route, OR configure `snat` on only one interface in a multi-homed router causing asymmetric return paths.
- **Observed Symptom**:
  Outbound `SYN` packets leave the gateway with private source IP `10.20.20.10`; remote host sends `SYN-ACK` to `10.20.20.10` (which is unroutable externally) or returns via a different path, causing `conntrack` state to remain `SYN_SENT` (`UNREPLIED`) and connections to hang.
- **Diagnostic Workflow**:
  1. Capture packets simultaneously on ingress and egress interfaces: `sudo tcpdump -ni any host <target_ip> and port 443`.
  2. Check if source IP is translated on the egress interface.
  3. Inspect Netfilter connection tracking: `sudo conntrack -L | grep <target_ip>` (shows `[UNREPLIED]`).
  4. Verify `postrouting` hook in `nft list table ip nat`.
- **Root Cause**:
  Missing `SNAT`/`MASQUERADE` in the `postrouting` chain leaves RFC 1918 source addresses intact on egress, or asymmetric routing bypasses the stateful NAT gateway on the return path so `conntrack` cannot un-NAT the reply packets.

---

## 6. Invalid / Expired X.509 Certificate Chain

- **Injection Method**:
  Serve a leaf certificate whose `Subject Alternative Name` (SAN) only lists `DNS:wrong.sea.lab`, or omit the intermediate CA certificate from the server's `fullchain.pem`, or advance/expire the cert `notAfter` date.
- **Observed Symptom**:
  Clients (`curl`, `sssd`, `postfix`) abort TLS handshakes with `SSL certificate problem: unable to get local issuer certificate`, `certificate has expired`, or `SSL: no alternative certificate subject name matches target host name`.
- **Diagnostic Workflow**:
  1. Inspect the exact chain presented by the server:
     `openssl s_client -connect app.sea.lab:443 -servername app.sea.lab -showcerts </dev/null`
  2. Check `Verify return code` (e.g., `21 unable to verify the first certificate`, `10 certificate has expired`, `62 Hostname mismatch`).
  3. Inspect dates and SANs: `openssl x509 -noout -dates -ext subjectAltName` on the leaf cert.
  4. Verify the local trust store (`/etc/ssl/certs/ca-certificates.crt` on Debian/Ubuntu, `/etc/pki/tls/certs/ca-bundle.crt` on RHEL).
- **Root Cause**:
  TLS clients validate three cryptographic invariants: (a) signature chain up to a trusted root CA, (b) current time within `[notBefore, notAfter]`, and (c) requested hostname/IP present in `subjectAltName` (modern clients ignore `CN` if SAN is absent).

---

## 7. OpenLDAP Schema / ACL Failure

- **Injection Method**:
  Remove `by dn="cn=sssd-bind,..." read` from `olcAccess` in `cn=config` (ACL failure), OR attempt to combine two incompatible `STRUCTURAL` objectClasses such as `groupOfNames` and `posixGroup` (schema failure).
- **Observed Symptom**:
  - *ACL*: `ldapsearch` returns `0 entries` (`Success`) for `sssd-bind`, and `getent passwd alice` returns nothing.
  - *Schema*: `ldapadd` fails with `Object class violation (65): invalid structural object class chain`.
- **Diagnostic Workflow**:
  1. Test bind and search directly: `ldapsearch -H ldaps://ldap01.sea.lab -D "cn=sssd-bind,..." -W -b "dc=sea,dc=lab" "(uid=alice)"`.
  2. Inspect `olcAccess` rules in `cn=config`: `sudo slapcat -n 0 | grep -A15 olcAccess`.
  3. For schema errors, query `cn=subschema` (`ldapsearch -x -s base -b cn=subschema objectClasses`) and verify `STRUCTURAL` vs `AUXILIARY` inheritance.
- **Root Cause**:
  OpenLDAP evaluates `olcAccess` first-match-wins and defaults to `by * none` if no rule grants `read`; similarly, X.500/LDAPv3 forbids an entry from having two unrelated `STRUCTURAL` objectClass chains.

---

## 8. SMTP Submission Authentication Failure

- **Injection Method**:
  Break Dovecot's SASL socket permissions in `/etc/dovecot/conf.d/10-master.conf` (`mode = 0600`, `user = root`) OR disable `smtpd_tls_auth_only = yes` while `disable_plaintext_auth = yes` is set in Dovecot without TLS.
- **Observed Symptom**:
  Clients on port `587` receive `535 5.7.8 Error: authentication failed` or `503 5.5.1 Error: authentication not enabled`; `/var/log/mail.log` logs `warning: SASL: Connect to private/auth failed: Permission denied`.
- **Diagnostic Workflow**:
  1. Test submission interactively with `swaks --to bob@sea.lab --from alice@sea.lab --server mail.sea.lab:587 --tls --auth PLAIN ...`.
  2. Inspect `/var/log/mail.log` for Postfix `smtpd` and Dovecot `auth` errors.
  3. Verify Postfix's `smtpd_sasl_path` (`postconf smtpd_sasl_path`) relative to `/var/spool/postfix` (if chrooted) and check socket ownership (`ls -l /var/spool/postfix/private/auth`).
- **Root Cause**:
  Postfix (`postfix` user) cannot connect to Dovecot's Unix domain SASL socket when permissions/ownership or chroot-relative paths do not match.

---

## 9. IMAP Mailbox Mapping / LMTP Delivery Failure

- **Injection Method**:
  Change `/var/vmail` ownership to `root:root` OR mismatch `mail_location` / `user_attrs` in `/etc/dovecot/dovecot-ldap.conf.ext` so Dovecot resolves a nonexistent UID or wrong Maildir path.
- **Observed Symptom**:
  Postfix defers local delivery with `451 4.2.0 Temporary internal error` (LMTP) or Dovecot IMAP login succeeds then immediately drops with `Internal error occurred. Refer to server log`.
- **Diagnostic Workflow**:
  1. Check `/var/log/mail.log` for `lmtp(...)` or `imap(...)` `mkdir(/var/vmail/...) failed: Permission denied`.
  2. Query Dovecot's userdb resolution directly: `sudo doveadm user bob@sea.lab`.
  3. Query Postfix's virtual mailbox map: `postmap -q bob@sea.lab ldap:/etc/postfix/ldap-virtual-mailbox.cf`.
  4. Verify `vmail` UID/GID (`5000:5000`) matches `mail_uid`/`mail_gid` and `/var/vmail` filesystem ownership.
- **Root Cause**:
  Dovecot drops privileges to `mail_uid`/`mail_gid` (`vmail`) when creating/reading Maildirs; any ownership mismatch on `/var/vmail` or discrepancy between Postfix's `virtual_mailbox_maps` and Dovecot's `userdb` breaks delivery.

---

## 10. Nginx Reverse-Proxy / FastCGI Error (`502 Bad Gateway`)

- **Injection Method**:
  Stop `php*-fpm`, point `fastcgi_pass` to the wrong socket path, or set `listen.mode = 0600` owned by `root:root` in `/etc/php/*/fpm/pool.d/www.conf`.
- **Observed Symptom**:
  Static files (`/healthz`) return `200 OK`, while `.php` requests return `502 Bad Gateway` to clients.
- **Diagnostic Workflow**:
  1. Inspect `/var/log/nginx/error.log` for `connect() to unix:/run/php/php-fpm.sock failed (13: Permission denied)` or `(2: No such file or directory)`.
  2. Check active Unix sockets: `sudo ss -xlnp | grep php`.
  3. Verify `www-data` (Debian) or `nginx` (RHEL) matches `listen.owner`/`listen.group` in the PHP-FPM pool config.
- **Root Cause**:
  Nginx acts as a reverse proxy to the FastCGI backend (`php-fpm`); when the upstream socket is absent, stopped, or unreadable by the Nginx worker user, Nginx returns `502 Bad Gateway`.

---

## 11. HAProxy Backend Health Check Failure (`503 Service Unavailable`)

- **Injection Method**:
  Remove `/healthz` on backend servers or configure `http-check expect status 200` when the backend returns `301`/`404`.
- **Observed Symptom**:
  HAProxy marks all servers `DOWN` and responds to clients with `503 Service Unavailable (No server is available to handle this request)`.
- **Diagnostic Workflow**:
  1. Query HAProxy admin socket: `echo "show stat" | sudo socat stdio /run/haproxy/admin.sock | cut -d, -f1,2,18,37`.
  2. Check `/var/log/haproxy.log` for `Layer7 wrong status, code: 404` or `Layer4 connection problem`.
  3. Replicate the exact health check from `lb01` using `curl -i -H "Host: app.sea.lab" http://10.20.10.41/healthz`.
- **Root Cause**:
  HAProxy removes any backend server from the active pool once `fall` consecutive health checks fail; if all servers in the backend fail, HAProxy has zero healthy members and returns `503`.

---

## 12. Broken `systemd` Unit Dependency / Ordering

- **Injection Method**:
  Add `Requires=nonexistent.service` or create a cyclic dependency (`After=B.service` in `A.service` and `After=A.service` in `B.service`), or omit `After=network-online.target` for a service binding to a specific non-loopback IP before DHCP/interface config completes.
- **Observed Symptom**:
  Service fails to start at boot (`Dependency failed for ...`) or `systemd` breaks the ordering cycle by deleting one job (`Found ordering cycle on ... Breaking ordering cycle by deleting job ...`), causing race conditions.
- **Diagnostic Workflow**:
  1. Inspect `systemctl status <unit>` and `systemctl list-dependencies <unit>`.
  2. Run static unit verification: `sudo systemd-analyze verify /etc/systemd/system/<unit>.service`.
  3. Inspect boot/service logs: `journalctl -b -p err` or `journalctl -u <unit>`.
- **Root Cause**:
  `systemd` distinguishes activation (`Requires=`/`Wants=`) from ordering (`After=`/`Before=`). Missing `Requires` targets abort startup, while cyclic `After`/`Before` graphs force `systemd` to drop arbitrary units from the transaction.

---

## 13. Ansible Idempotency Failure

- **Injection Method**:
  Use `ansible.builtin.shell: "echo 'line' >> /etc/app.conf"` without `creates:` or `lineinfile`, or omit `changed_when:` on a state-querying command.
- **Observed Symptom**:
  Every execution of `ansible-playbook` reports `changed=1` (or higher) even when no configuration drift exists, appending duplicate lines to `/etc/app.conf` and triggering unnecessary service reloads via `notify:`.
- **Diagnostic Workflow**:
  1. Run `ansible-playbook site.yml` twice consecutively; any task showing `changed` on the second run is non-idempotent.
  2. Run with `--check --diff` to see what file mutations are occurring.
  3. Refactor `shell`/`command` tasks into declarative modules (`lineinfile`, `blockinfile`, `template`, `copy`) or add `changed_when: false` for read-only probes.
- **Root Cause**:
  Imperative shell commands execute unconditionally without checking target state, violating desired-state convergence and causing cascading handler restarts.

---

## 14. Storage / Inode Exhaustion

- **Injection Method**:
  - *Space exhaustion*: Fill a filesystem (`fallocate -l 5G /var/tmp/fill.bin`), or delete a large open log file while a daemon still holds the file descriptor (`rm /var/log/app.log` without reloading the daemon).
  - *Inode exhaustion*: Create hundreds of thousands of tiny 0-byte files (`touch file_{1..500000}`).
- **Observed Symptom**:
  Applications fail with `No space left on device` (`ENOSPC`) even when `df -h` shows free gigabytes (in the inode or deleted-open-FD cases).
- **Diagnostic Workflow**:
  1. Check block usage AND inode usage: `df -h` and `df -i` (`IUse% == 100%` indicates inode exhaustion).
  2. If `df -h` shows `100%` used but `du -xhd1 /var` is much smaller, find deleted-but-open files: `sudo lsof +L1` (shows processes holding unlinked FDs).
  3. Find directories with massive file counts: `sudo find /var -xdev -printf '%h\n' | sort | uniq -c | sort -rn | head -n 10`.
- **Root Cause**:
  POSIX filesystems (ext4, XFS) allocate both data blocks and fixed/dynamic inode structures; exhausting either returns `ENOSPC`. Furthermore, `unlink()` (`rm`) only removes a directory entry—blocks are not freed until the last open file descriptor is closed by the owning process.
