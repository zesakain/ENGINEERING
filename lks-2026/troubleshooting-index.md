# LKS 2026 Troubleshooting & Fault-Injection Index (M00–M17)

> **Purpose:** Rapid cross-milestone triage index linking symptoms, OSI/kernel layers, affected hosts, and fault-injection scenarios across **Milestones 00–17**.  
> **Primary OS:** Debian 12 (Bookworm)

---

## 1. 10-Step Rapid Triage Protocol

Before jumping to conclusions, execute these read-only checks in order:

```bash
# 1. Interface & IP state
ip -br addr && ip -br link
# 2. Routing table & gateway reachability
ip route && ip route get 10.20.20.10
# 3. Kernel forwarding (on fw.nusantara.id)
sysctl net.ipv4.ip_forward
# 4. Firewall & NAT ruleset (on fw.nusantara.id)
sudo nft list ruleset
# 5. Listening sockets
sudo ss -tulpn
# 6. DNS resolution (bypass & direct)
cat /etc/resolv.conf && dig @10.10.10.10 www.nusantara.id +short
# 7. TLS / PKI chain
openssl s_client -connect www.nusantara.id:443 -servername www.nusantara.id </dev/null 2>/dev/null | grep -E 'Verify return code|subject=|issuer='
# 8. Service & kernel logs
sudo journalctl -p err -n 30 --no-pager
# 9. Config syntax validation
sudo named-checkconf -z; sudo nginx -t; sudo haproxy -c -f /etc/haproxy/haproxy.cfg; sudo nft -c -f /etc/nftables.conf
# 10. Packet capture (always use -n!)
sudo tcpdump -ni any -c 20 host 10.20.20.30
```

---

## 2. Index by Symptom

| Exact Symptom / Error Message | Likely Layer | Primary Host(s) | Milestone | M17 Scenario |
| :--- | :--- | :--- | :--- | :--- |
| `Network is unreachable` / `No route to host` | L3 Routing | `gw`, `client` | M01, M09, M15 | [Scenario 15](milestones/m17-failure-engineering.md#scenario-15-missing-vpn-route-gwnusantaraid-clientnusantaraid) |
| `Connection timed out` across zones (`tun0` -> `INT`) | L3/L4 `nftables` / `ip_forward` | `fw.nusantara.id` | M02, M10 | [Scenario 12](milestones/m17-failure-engineering.md#scenario-12-wrong-nftables-chain-hook-gwnusantaraid-fwnusantaraid), [Scenario 13](milestones/m17-failure-engineering.md#scenario-13-missing-ipv4-forwarding-gwnusantaraid-fwnusantaraid), [Scenario 14](milestones/m17-failure-engineering.md#scenario-14-broken-nat-masquerade-dnat-gwnusantaraid-fwnusantaraid) |
| `SERVFAIL` or `named.service` failed | L7 DNS | `int-mail.nusantara.id` | M03 | [Scenario 1](milestones/m17-failure-engineering.md#scenario-1-dns-zone-syntax-error-ns1nusantaraid-int-mailnusantaraid) |
| Stale DNS answers / wrong SOA MNAME | L7 DNS | `int-mail.nusantara.id` | M03 | [Scenario 2](milestones/m17-failure-engineering.md#scenario-2-incorrect-soa-record-ns1nusantaraid-int-mailnusantaraid) |
| `NXDOMAIN` on `dig -x <IP>` | L7 DNS (PTR) | `int-mail.nusantara.id` | M03 | [Scenario 3](milestones/m17-failure-engineering.md#scenario-3-missing-ptr-record-ns1nusantaraid-int-mailnusantaraid) |
| `Could not resolve host: *.int.nusantara.id` (VPN up) | L7 Client DNS | `client.nusantara.id` | M10, M15 | [Scenario 21](milestones/m17-failure-engineering.md#scenario-21-post-vpn-dns-failure-clientnusantaraid) |
| `curl: (60) unable to get local issuer certificate` | L5/L6 PKI Trust | `client.nusantara.id` | M04, M15 | [Scenario 8](milestones/m17-failure-engineering.md#scenario-8-untrusted-ca-clientnusantaraid) |
| `curl: (60) no alternative certificate subject name matches` | L5/L6 X.509 SAN | `proxy`, `ca` | M04, M07 | [Scenario 7](milestones/m17-failure-engineering.md#scenario-7-wrong-x509-san-proxynusantaraid-web-lbnusantaraid) |
| `curl: (60) certificate has expired` | L5/L6 X.509 / NTP | `proxy`, `mail`, `ca` | M04, M07 | [Scenario 9](milestones/m17-failure-engineering.md#scenario-9-expired-tls-certificate-proxynusantaraid-int-mailnusantaraid) |
| `ldap_bind: Invalid credentials (49)` / `-1 Can't contact` | L7 LDAP / TLS | `int-mail.nusantara.id` | M05 | [Scenario 4](milestones/m17-failure-engineering.md#scenario-4-ldap-bind-failure-ldapintnusantaraid-int-mailnusantaraid) |
| `ldap_search: No such object (32)` | L7 LDAP Base DN | `ldap`, `mail`, `gw` | M05, M06 | [Scenario 5](milestones/m17-failure-engineering.md#scenario-5-wrong-ldap-base-dn-ldapintnusantaraid-clients) |
| User denied despite valid password (group check fail) | L7 LDAP Group | `int-mail.nusantara.id` | M06 | [Scenario 6](milestones/m17-failure-engineering.md#scenario-6-invalid-ldap-group-membership-filter) |
| `503 Service Unavailable` (Backend down) | L7 HTTP / LB | `web-dmz`, `web-int` | M07, M08 | [Scenario 10](milestones/m17-failure-engineering.md#scenario-10-nginx-service-down-web-dmz-web-int) |
| `503` even though Nginx returns `200` locally | L7 HAProxy Check | `web-lb.nusantara.id` | M07 | [Scenario 11](milestones/m17-failure-engineering.md#scenario-11-haproxy-backend-health-check-fail-proxynusantaraid-web-lbnusantaraid) |
| `AUTH_FAILED` on OpenVPN connect | L7 VPN/LDAP Auth | `gw`, `client` | M09, M15 | [Scenario 16](milestones/m17-failure-engineering.md#scenario-16-openvpn-ldap-auth-fail-gwnusantaraid) |
| Email accepted (`250 OK`) but stuck in `mailq` (`deferred`) | L7 SMTP / LMTP | `int-mail.nusantara.id` | M11, M12 | [Scenario 17](milestones/m17-failure-engineering.md#scenario-17-postfix-mail-queue-stuck-mailintnusantaraid-int-mailnusantaraid) |
| `chdir(/var/mail/vhosts/...) failed: Permission denied` | L7 Maildir Perms | `int-mail.nusantara.id` | M12 | [Scenario 18](milestones/m17-failure-engineering.md#scenario-18-dovecot-mailbox-permissions-error-mailintnusantaraid-int-mailnusantaraid) |
| `Syntax Error while loading YAML` | Automation | `int-mail.nusantara.id` | M13, M14 | [Scenario 19](milestones/m17-failure-engineering.md#scenario-19-ansible-yaml-jinja2-syntax-error-mgmtnusantaraid) |
| Second Ansible run reports `changed > 0` | Automation | `int-mail.nusantara.id` | M13, M14 | [Scenario 20](milestones/m17-failure-engineering.md#scenario-20-ansible-non-idempotent-task-mgmtnusantaraid) |

---

## 3. Index by OSI / Kernel Layer

```mermaid
flowchart TD
    L12["Layer 1–2: Link / Hypervisor<br/>M00–M01: NIC down, wrong bridge/VLAN, MAC mismatch"] --> L3["Layer 3: IP, Routing & Kernel Forward<br/>M01, M09, M15: Wrong subnet/GW, ip_forward=0, missing tun0 route"]
    L3 --> L34["Layer 3–4: Netfilter (nftables) & NAT<br/>M02, M16: Wrong chain (input vs forward), broken DNAT/masquerade"]
    L34 --> L4["Layer 4: Transport & Sockets<br/>M07–M12: Port not bound (ss -tulpn), MGMT 9000 exposed"]
    L4 --> L56["Layer 5–6: PKI & TLS<br/>M04, M15: Untrusted ca.pem, missing SAN, expired cert"]
    L56 --> L7["Layer 7: Application Protocols<br/>M03–M12: BIND9, OpenLDAP, HAProxy, Nginx, Postfix, Dovecot, Roundcube"]
    L7 --> AUTO["Control Plane & Automation<br/>M13–M14: Ansible YAML/Jinja2 syntax, non-idempotent tasks, sudoers"]
```

---

## 4. Index by Affected Host

| Host | IP(s) | Core Services | Primary Diagnostic Commands | Related Scenarios |
| :--- | :--- | :--- | :--- | :--- |
| **`fw.nusantara.id`** | WAN `200.200.200.1`<br/>DMZ `10.10.10.1`<br/>INT `10.20.20.1`<br/>VPN `10.8.0.1` | `nftables`, IPv4 forwarding, OpenVPN Server | `sysctl net.ipv4.ip_forward`, `nft list ruleset`, `journalctl -u openvpn-server@server`, `tcpdump -ni any` | Scenarios 12, 13, 14, 15, 16 |
| **`int-mail.nusantara.id`** | DMZ `10.10.10.10`<br/>MGMT `172.20.0.10` | BIND9 (`named`) | `named-checkconf -z`, `named-checkzone`, `dig @127.0.0.1`, `rndc status` | Scenarios 1, 2, 3 |
| **`web-lb.nusantara.id`** | DMZ `10.10.10.20`<br/>MGMT `172.20.0.20` | HAProxy (80/443 TLS) | `haproxy -c -f /etc/haproxy/haproxy.cfg`, `socat stdio /run/haproxy/admin.sock`, `openssl s_client` | Scenarios 7, 9, 11 |
| **`web-dmz.nusantara.id`** | DMZ `10.10.10.30–31`<br/>MGMT `172.20.0.30` | Nginx (`www.nusantara.id`) | `nginx -t`, `systemctl status nginx`, `curl -I http://127.0.0.1` | Scenarios 10, 11 |
| **`int-mail.nusantara.id`** | INT `10.20.20.10`<br/>MGMT `172.20.0.11` | OpenLDAP (`slapd` 389/636) | `ss -tulpn \| grep 636`, `ldapwhoami`, `ldapsearch`, `slaptest` | Scenarios 4, 5, 6 |
| **`web-int.int.nusantara.id`** | INT `10.20.20.20`<br/>MGMT `172.20.0.12` | Nginx (`www.int.nusantara.id`) | `nginx -t`, `systemctl status nginx`, `journalctl -u nginx` | Scenario 10 |
| **`int-mail.nusantara.id`** | INT `10.20.20.30`<br/>MGMT `172.20.0.13` | Postfix (587), Dovecot (993), Roundcube | `postconf -n`, `mailq`, `doveconf -n`, `doveadm mailbox status`, `swaks` | Scenarios 7, 9, 17, 18 |
| **`ca.int.nusantara.id` / `int-mail.nusantara.id`** | INT `10.20.20.2`<br/>MGMT `172.20.0.14` | Internal CA, Ansible, MGMT TCP 9000 | `openssl x509 -noout -text`, `ansible-playbook --syntax-check`, `nc -zv 172.20.0.14 9000` | Scenarios 7, 8, 9, 19, 20 |
| **`client.nusantara.id`** | WAN `200.200.200.100`<br/>MGMT `172.20.0.16` | User `boaz`, `ca.pem`, OpenVPN client, DNS hook | `sudo -n id`, `ip route`, `cat /etc/resolv.conf`, `curl -v https://...` | Scenarios 8, 15, 16, 21 |

---

## 5. Cross-Milestone Dependency Quick-Reference

- **M00–M02 (Foundation & Firewall):** If `fw.nusantara.id` drops transit packets or breaks NAT, all downstream milestones (M03–M15) appear broken. Always verify `gw` first.
- **M03–M06 (DNS, PKI, LDAP):** Core identity and naming plane. Postfix, Dovecot, HAProxy, and OpenVPN all depend on M03–M06.
- **M07–M12 (Web, VPN, Mail):** Application plane. Failures here are usually config syntax, health checks, socket permissions, or cert SANs.
- **M13–M15 (Automation & Client):** Management and endpoint integration. Ensure Ansible never overwrites manual fixes with broken templates.
- **M16–M17 (Integration & Failure Engineering):** Full 25-point verification ([m16-full-integration.md](milestones/m16-full-integration.md)) and 21-scenario recovery ([m17-failure-engineering.md](milestones/m17-failure-engineering.md)).
