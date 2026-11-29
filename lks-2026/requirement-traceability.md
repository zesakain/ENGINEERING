# Requirement Traceability Matrix — LKS 2026 Modul A

This document maps **every technical requirement** from the **LKS 2026 Modul A (Linux Environment) Test Project (v1.1, 05.04.26, Pages 2–12)** to its target host, service, curriculum milestone, verification command, and deterministic acceptance criteria.

---

## 1. Master Requirement Traceability Matrix

### 1.1 Infrastructure, Addressing & Routing (Pages 2–3)

| Req ID | Original Requirement | Target Host | Service | Milestone | Lesson | Verification Command | Acceptance Criteria |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **REQ-NET-01** | Proxmox VE bridges: `vmbr0` Uplink (`enp1s0`, `192.168.100.22/24`), `vmbr1` INT-MGMT (`172.20.0.1/24`), `vmbr2` NET-WAN (`200.200.200.1/24`), `vmbr3` NET-INT (`10.0.1.0/24`), `vmbr4` NET-DMZ (`10.0.2.0/24`). | Proxmox Host | Linux Bridge | M00 | `milestones/m00-proxmox-virtual-infra.md` | `ip -br link show type bridge` | `vmbr0`–`vmbr4` exist and are `UP`. |
| **REQ-NET-02** | Static IPv4 addressing and hostnames across all 6 VMs (`fw`, `int-mail`, `web-lb`, `web-01`, `web-02`, `client`). | All 6 VMs | `ifupdown` / `systemd` | M02 | `milestones/m02-network-fundamentals.md` | `hostnamectl --static && ip -4 -br addr` | Exact hostname and CIDR IPs match topology table. |
| **REQ-NET-03** | `fw` acts as multi-homed IPv4 router between WAN, INT, and DMZ zones. | `fw` | Linux Kernel | M03 | `milestones/m03-topology-and-routing.md` | `sysctl net.ipv4.ip_forward` | Returns `net.ipv4.ip_forward = 1` persistently (`/etc/sysctl.d/`). |
| **REQ-NET-04** | Default gateways on `int-mail` (`10.0.1.254`), `web-lb`/`web-01`/`web-02` (`10.0.2.254`), `client` (`200.200.200.254`). | Internal/DMZ/Client | Kernel Routing | M03 | `milestones/m03-topology-and-routing.md` | `ip route show default` | Default route points to respective `fw` interface IP. |

### 1.2 Perimeter Firewall & NAT — `nftables` (Pages 3–4)

| Req ID | Original Requirement | Target Host | Service | Milestone | Lesson | Verification Command | Acceptance Criteria |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **REQ-FW-01** | Default-deny policy on `input` and `forward` chains with stateful `ct state established,related accept`. | `fw` | `nftables` | M09 | `milestones/m09-firewall-nftables.md` | `nft list ruleset` | Base chains `input` and `forward` declare `policy drop;`. |
| **REQ-FW-02** | Masquerade (SNAT) outbound traffic from `INT` (`10.0.1.0/24`), `DMZ` (`10.0.2.0/24`), and `VPN` (`10.0.10.0/24`) exiting WAN. | `fw` | `nftables` | M09 | `milestones/m09-firewall-nftables.md` | `nft list chain inet nat postrouting` | `oifname <wan_if> masquerade` matches internal/DMZ/VPN subnets. |
| **REQ-FW-03** | DNAT inbound WAN `TCP 80` and `TCP 443` to `web-lb` (`10.0.2.10`). | `fw` | `nftables` | M09 | `milestones/m09-firewall-nftables.md` | `nft list chain inet nat prerouting` | `tcp dport { 80, 443 } dnat to 10.0.2.10` + `forward` allow rule. |
| **REQ-FW-04** | DNAT inbound `UDP/TCP 53` (DNS) to `int-mail` (`10.0.1.10`) as specified. | `fw` | `nftables` | M09 | `milestones/m09-firewall-nftables.md` | `nft list chain inet nat prerouting` | `meta l4proto { tcp, udp } th dport 53 dnat to 10.0.1.10`. |
| **REQ-FW-05** | Permit OpenVPN ingress on `UDP 1194` to `fw` and allow `tun0` forwarding to `INT`/`DMZ`. | `fw` | `nftables` | M09 / M10 | `milestones/m09-firewall-nftables.md` | `nft list chain inet filter input` | `udp dport 1194 accept` and `iifname "tun0" accept` present. |
| **REQ-FW-06** | Permit MGMT plane access on `TCP 9000` (and SSH) restricted to MGMT subnet (`172.20.0.0/24`). | `fw` | `nftables` | M09 | `milestones/m09-firewall-nftables.md` | `nft list ruleset \| grep 9000` | `ip saddr 172.20.0.0/24 tcp dport 9000 accept`; dropped from WAN. |

### 1.3 Authoritative & Recursive DNS — BIND9 (Pages 4–5)

| Req ID | Original Requirement | Target Host | Service | Milestone | Lesson | Verification Command | Acceptance Criteria |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **REQ-DNS-01** | Authoritative forward zone `nusantara.id` with `SOA` and `NS` record (`ns1.nusantara.id` / `int-mail.nusantara.id`). | `int-mail` | `named` (BIND9) | M04 | `milestones/m04-dns-bind9.md` | `dig @10.0.1.10 nusantara.id NS +short` | Returns authoritative `NS` pointing to `int-mail.nusantara.id.` (or `ns1`). |
| **REQ-DNS-02** | `A` records for `fw`, `int-mail` (`10.0.1.10`), `web-lb` (`10.0.2.10`), `web-01` (`10.0.2.11`), `web-02` (`10.0.2.12`), `ansible` (`10.0.2.12`), `client` (`10.0.1.50`). | `int-mail` | `named` (BIND9) | M04 | `milestones/m04-dns-bind9.md` | `dig @10.0.1.10 ansible.nusantara.id A +short` | Returns exact IPs including `ansible.nusantara.id -> 10.0.2.12`. |
| **REQ-DNS-03** | `CNAME` records (e.g., `www.nusantara.id`, `web.nusantara.id`, `mail.nusantara.id`, `ldap.nusantara.id`). | `int-mail` | `named` (BIND9) | M04 | `milestones/m04-dns-bind9.md` | `dig @10.0.1.10 www.nusantara.id CNAME +short` | Resolves cleanly to canonical target (`web-lb.nusantara.id.`). |
| **REQ-DNS-04** | `MX` record for `nusantara.id` pointing to `int-mail.nusantara.id.` (priority `10`). | `int-mail` | `named` (BIND9) | M04 | `milestones/m04-dns-bind9.md` | `dig @10.0.1.10 nusantara.id MX +short` | Returns `10 int-mail.nusantara.id.`. |
| **REQ-DNS-05** | Reverse zone `1.0.10.in-addr.arpa` (`PTR` records for `10.0.1.0/24`). | `int-mail` | `named` (BIND9) | M04 | `milestones/m04-dns-bind9.md` | `dig @10.0.1.10 -x 10.0.1.10 +short` | Returns `int-mail.nusantara.id.`. |
| **REQ-DNS-06** | Reverse zone `2.0.10.in-addr.arpa` (`PTR` records for `10.0.2.0/24`). | `int-mail` | `named` (BIND9) | M04 | `milestones/m04-dns-bind9.md` | `dig @10.0.1.10 -x 10.0.2.10 +short` | Returns `web-lb.nusantara.id.`. |
| **REQ-DNS-07** | Zone syntax & config validation clean. | `int-mail` | `named` (BIND9) | M04 | `milestones/m04-dns-bind9.md` | `named-checkconf && named-checkzone nusantara.id /etc/bind/db.nusantara.id` | Exit code `0`, `OK` printed. |

### 1.4 Internal PKI & Certificate Authority — OpenSSL (Pages 5–6)

| Req ID | Original Requirement | Target Host | Service | Milestone | Lesson | Verification Command | Acceptance Criteria |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **REQ-PKI-01** | Root CA certificate with `Basic Constraints: CA:TRUE` and `Key Usage: keyCertSign, cRLSign`. | `int-mail` (CA) | OpenSSL | M06 | `milestones/m06-pki-openssl.md` | `openssl x509 -in /opt/grading/ca/ca.pem -noout -text` | Shows `CA:TRUE`, `Certificate Sign`, `CRL Sign`. |
| **REQ-PKI-02** | Web leaf certificate (`web.pem`) with `CA:FALSE`, `KU: digitalSignature, keyEncipherment`, `EKU: serverAuth`, and SANs (`web-lb.nusantara.id`, `www.nusantara.id`, `nusantara.id`, `10.0.2.10`). | `int-mail` / `web-lb` | OpenSSL | M06 | `milestones/m06-pki-openssl.md` | `openssl x509 -in /opt/grading/ca/web.pem -noout -ext subjectAltName,basicConstraints,extendedKeyUsage` | `CA:FALSE`, `TLS Web Server Authentication`, all SANs present. |
| **REQ-PKI-03** | Mail leaf certificate (`mail.pem`) with `CA:FALSE`, `KU: digitalSignature, keyEncipherment`, `EKU: serverAuth`, and SANs (`int-mail.nusantara.id`, `mail.nusantara.id`, `10.0.1.10`). | `int-mail` | OpenSSL | M06 | `milestones/m06-pki-openssl.md` | `openssl x509 -in /opt/grading/ca/mail.pem -noout -ext subjectAltName,basicConstraints,extendedKeyUsage` | `CA:FALSE`, `TLS Web Server Authentication`, all SANs present. |
| **REQ-PKI-04** | Grading artifacts stored at exact paths `/opt/grading/ca/ca.pem`, `/opt/grading/ca/web.pem`, and `/opt/grading/ca/mail.pem`. | `int-mail` | Filesystem | M06 | `milestones/m06-pki-openssl.md` | `ls -l /opt/grading/ca/{ca,web,mail}.pem && openssl verify -CAfile /opt/grading/ca/ca.pem /opt/grading/ca/{web,mail}.pem` | All 3 files readable; `openssl verify` returns `OK`. |
| **REQ-PKI-05** | System CA trust store updated on all VMs (`/usr/local/share/ca-certificates/nusantara-ca.crt` + `update-ca-certificates`). | All 6 VMs | `ca-certificates` | M06 / M15 | `milestones/m06-pki-openssl.md` | `openssl verify /opt/grading/ca/web.pem` (using system bundle) | Verifies `OK` without `-CAfile`. |

### 1.5 Centralized Directory — OpenLDAP (Pages 6–7)

| Req ID | Original Requirement | Target Host | Service | Milestone | Lesson | Verification Command | Acceptance Criteria |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **REQ-LDAP-01** | OpenLDAP Base DN `dc=nusantara,dc=id` configured. | `int-mail` | `slapd` | M05 | `milestones/m05-ldap-identity.md` | `ldapsearch -x -H ldap://10.0.1.10 -b "dc=nusantara,dc=id" -s base` | Returns `dn: dc=nusantara,dc=id`. |
| **REQ-LDAP-02** | Organizational Units created: `ou=People`, `ou=Groups`, `ou=Services` (or `ou=Service`). | `int-mail` | `slapd` | M05 | `milestones/m05-ldap-identity.md` | `ldapsearch -x -H ldap://10.0.1.10 -b "dc=nusantara,dc=id" "(objectClass=organizationalUnit)" dn` | Lists `ou=People`, `ou=Groups`, `ou=Services`. |
| **REQ-LDAP-03** | POSIX/Mail users (including `boaz`) and groups (including `mail`) populated in directory. | `int-mail` | `slapd` | M05 | `milestones/m05-ldap-identity.md` | `ldapsearch -x -H ldap://10.0.1.10 -b "ou=Groups,dc=nusantara,dc=id" "(cn=mail)"` | Group `mail` exists and contains authorized member UIDs/DNs. |
| **REQ-LDAP-04** | Service bind account `svc-mail` created with read/search ACLs for Postfix and Dovecot. | `int-mail` | `slapd` | M05 | `milestones/m05-ldap-identity.md` | `ldapwhoami -x -H ldap://10.0.1.10 -D "cn=svc-mail,ou=Services,dc=nusantara,dc=id" -W` | Authenticates cleanly and can search `ou=People` & `ou=Groups`. |

### 1.6 Web Tier — Nginx & HAProxy (Pages 7–8)

| Req ID | Original Requirement | Target Host | Service | Milestone | Lesson | Verification Command | Acceptance Criteria |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **REQ-WEB-01** | Nginx listening on TCP `:8080` on `web-01` (`10.0.2.11`) and `web-02` (`10.0.2.12`). | `web-01`, `web-02` | `nginx` | M07 | `milestones/m07-nginx-backend.md` | `ss -tlnp \| grep 8080 && curl -s http://127.0.0.1:8080` | Listens on `0.0.0.0:8080`, returns HTTP `200` with backend identifier. |
| **REQ-WEB-02** | HAProxy redirects HTTP (`:80`) to HTTPS (`:443`) on `web-lb`. | `web-lb` | `haproxy` | M08 | `milestones/m08-haproxy-load-balancer.md` | `curl -I http://www.nusantara.id` | Returns `HTTP/1.1 301` or `302` with `Location: https://...`. |
| **REQ-WEB-03** | HAProxy terminates TLS on `:443` using `web.pem` + private key and load-balances across `web-01:8080` & `web-02:8080`. | `web-lb` | `haproxy` | M08 | `milestones/m08-haproxy-load-balancer.md` | `for i in 1 2 3 4; do curl -s https://www.nusantara.id; done` | TLS handshake succeeds (trusted CA); responses alternate `web-01`/`web-02`. |
| **REQ-WEB-04** | HAProxy injects `via-proxy` HTTP header on forwarded requests/responses. | `web-lb` | `haproxy` | M08 | `milestones/m08-haproxy-load-balancer.md` | `curl -i https://www.nusantara.id` | Response or backend-echoed request header includes `via-proxy`. |

### 1.7 Mail & Webmail Stack — Postfix, Dovecot, Roundcube (Pages 8–10)

| Req ID | Original Requirement | Target Host | Service | Milestone | Lesson | Verification Command | Acceptance Criteria |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **REQ-MAIL-01** | Postfix MTA delivers mail in `Maildir` format for `@nusantara.id` and listens on Submission TCP `587` with STARTTLS & SASL auth. | `int-mail` | `postfix` | M11 | `milestones/m11-postfix-mail.md` | `postconf home_mailbox && ss -tlnp \| grep :587` | `home_mailbox = Maildir/`; `:587` listening; `openssl s_client -starttls smtp -connect int-mail.nusantara.id:587` succeeds. |
| **REQ-MAIL-02** | Dovecot listens on IMAPS TCP `993` using `mail.pem`, uses `Maildir`, and authenticates via LDAP restricted to group `mail` (`svc-mail` bind). | `int-mail` | `dovecot` | M12 | `milestones/m12-dovecot-imap-ldap.md` | `ss -tlnp \| grep :993 && doveadm auth test <user>` | `:993` listening with TLS; members of LDAP `mail` group pass, non-members rejected. |
| **REQ-MAIL-03** | Roundcube webmail accessible at `https://int-mail.nusantara.id` using `mail.pem` and connected to local IMAPS (`993`) & Submission (`587`). | `int-mail` | Roundcube / PHP-FPM / Web | M13 | `milestones/m13-roundcube-webmail.md` | `curl -I https://int-mail.nusantara.id` | Returns `HTTP/1.1 200` with Roundcube login page; user can send/receive mail. |

### 1.8 Remote Access VPN — OpenVPN (Page 10)

| Req ID | Original Requirement | Target Host | Service | Milestone | Lesson | Verification Command | Acceptance Criteria |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **REQ-VPN-01** | OpenVPN server on `fw` listening on `UDP 1194`, `TUN` mode, VPN subnet `10.0.10.0/24`. | `fw` | `openvpn` | M10 | `milestones/m10-openvpn.md` | `ss -ulnp \| grep 1194 && ip -4 addr show tun0` | `tun0` up with `10.0.10.1/24` and OpenVPN listening on `UDP 1194`. |
| **REQ-VPN-02** | Client `boaz` OpenVPN profile connects from WAN (`200.200.200.100`) and reaches `INT`/`DMZ` services. | `client`, `fw` | `openvpn` | M10 / M15 | `milestones/m10-openvpn.md` | `openvpn --config /etc/openvpn/client/boaz.ovpn` + `ping 10.0.1.10` | `client` receives `10.0.10.x` IP on `tun0` and resolves/reaches `int-mail.nusantara.id`. |

### 1.9 Automation & Client Workstation (Pages 11–12)

| Req ID | Original Requirement | Target Host | Service | Milestone | Lesson | Verification Command | Acceptance Criteria |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **REQ-ANS-01** | Ansible inventory at `/opt/ansible/inventory.ini`. | Control / `web-02` | `ansible` | M14 | `milestones/m14-ansible-automation.md` | `ansible -i /opt/ansible/inventory.ini all -m ping` | All managed hosts return `SUCCESS => {"ping": "pong"}`. |
| **REQ-ANS-02** | Playbook `/opt/ansible/01-users.yaml` provisions/manages required system users idempotently. | Control / Targets | `ansible-playbook` | M14 | `milestones/m14-ansible-automation.md` | `ansible-playbook -i /opt/ansible/inventory.ini /opt/ansible/01-users.yaml --check` | Zero failures; second run reports `changed=0`. |
| **REQ-ANS-03** | Playbook `/opt/ansible/02-web.yaml` deploys/configures web tier idempotently. | Control / `web-01`, `web-02` | `ansible-playbook` | M14 | `milestones/m14-ansible-automation.md` | `ansible-playbook -i /opt/ansible/inventory.ini /opt/ansible/02-web.yaml` | Configures Nginx `:8080`; second run reports `changed=0`. |
| **REQ-CLI-01** | `client` VM has user `boaz` with `sudo` privileges, OpenVPN profile, and trusted CA (`ca.pem`). | `client` | `sudo`, `openvpn`, `ca-certificates` | M15 | `milestones/m15-client-integration.md` | `sudo -l -U boaz && curl -I https://www.nusantara.id` | `boaz` has `(ALL : ALL) ALL` (or specified) sudo; `curl` trusts TLS without `-k`. |

---

## 2. Specification Notes (Verbatim Discrepancies & Lab Constraints)

To preserve 100% fidelity to the official **LKS 2026 Modul A Test Project (v1.1, 05.04.26)**, the following specification quirks are documented **verbatim** without silent edits:

1. **Password String Discrepancy (`Skill39!` vs `Skills39!`)**:
   - Different sections of the Modul A v1.1 specification reference both **`Skill39!`** (singular) and **`Skills39!`** (plural).
   - **Engineering Policy**: Do not silently "fix" one to match the other without checking the exact context in the test project sheet. In the lab milestones, we document **which exact credential string** appears in each section, verify authentication against both during troubleshooting if a mismatch occurs, and record the exact string used in `/opt/grading/` or service configs.

2. **`ansible` DNS `A` Record Target (`10.0.2.12` / `web-02`)**:
   - The Modul A DNS table specifies the `A` record `ansible.nusantara.id` pointing to **`10.0.2.12`** (which is `web-02`'s DMZ IP).
   - **Engineering Policy**: Configure `ansible.nusantara.id IN A 10.0.2.12` exactly as specified so automated DNS grading checks pass, while ensuring `/opt/ansible/` playbooks and `inventory.ini` execute cleanly regardless of whether `ansible` is run from `web-02` or a control node.

3. **Simulated WAN Subnet (`200.200.200.0/24`)**:
   - The specification uses **`200.200.200.0/24`** to simulate public internet addressing on `vmbr2` (`NET-WAN`). Note that `200.200.200.0/24` is a real globally routable IPv4 block (unlike RFC 5737 `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`).
   - **Engineering Policy**: `vmbr2` MUST remain **strictly isolated** (no physical NIC attached, no default route to the real internet) so simulated WAN traffic never leaks outside Proxmox VE.

4. **LAB-ONLY Credential Warning**:
   > [!CAUTION]
   > **ALL passwords, passphrases, and pre-shared keys specified in the LKS 2026 Modul A test project (such as `Skill39!` / `Skills39!`, LDAP bind passwords, CA passphrases, and database passwords) are STRICTLY LAB-ONLY.**
   > Never reuse competition/test-project credentials in production systems, public repositories, or internet-exposed hosts.
