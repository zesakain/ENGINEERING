# Project 04: Secure Enterprise Mail

**Stage**: Stage 4 — Core Network & Infrastructure Services  
**Prerequisites**: `F6`, `F1`, `F3`–`F5`, Projects 02–03  
**Target Competency Levels**: Levels 3–4 (Multi-Daemon Mail Pipeline, Auth Delegation, & Anti-Spoofing DNS)

---

## 1. Requirements

### 1.1 Functional Requirements
- **FR-1 (MTA — Postfix)**:
  - Deploy Postfix on `mail.example.com` (`10.20.1.132` in `VLAN 30 DMZ`) handling domain `example.com`.
  - Expose **SMTP** (TCP/25) for inbound MX delivery with opportunistic TLS (`smtpd_tls_security_level = may`).
  - Expose **Submission** (TCP/587, `STARTTLS` mandatory) and **SMTPS** (TCP/465, implicit TLS) for authenticated MUAs, rejecting unauthenticated relay.
  - Delegate SASL authentication to Dovecot (`smtpd_sasl_type = dovecot`) via a UNIX socket inside Postfix's chroot (`/var/spool/postfix/private/auth`).
  - Deliver local mail to Dovecot over **LMTP** (`/var/spool/postfix/private/dovecot-lmtp`).
- **FR-2 (MDA/IMAP — Dovecot)**:
  - Deploy Dovecot providing **IMAPS** (TCP/993, implicit TLS) and **IMAP** (TCP/143 with `STARTTLS` required, `disable_plaintext_auth = yes`).
  - Authenticate users against **OpenLDAP** (`ldap.corp.example.internal:636` over LDAPS with `tls_require_cert = hard`) using `mail` and `uid` attributes.
  - Store mailboxes in `Maildir` format under `/var/vmail/%d/%n/` owned by a dedicated `vmail` system user (`uid/gid 5000`).
- **FR-3 (Webmail — Roundcube)**:
  - Deploy Roundcube behind Nginx + PHP-FPM on `webmail.example.com` (HTTPS/443), connecting to Dovecot IMAPS (993) and Postfix Submission (587) using verified PKI certificates.
- **FR-4 (Mail Authentication & DNS)**:
  - Publish authoritative `MX`, `A`, and reverse `PTR` records in BIND9 (`example.com` external and internal views).
  - Configure **SPF** (`v=spf1 mx -all`), **DKIM** (`opendkim` or `rspamd` signing outbound mail with 2048-bit RSA key, selector `mail2026`), and **DMARC** (`v=DMARC1; p=reject; rua=mailto:dmarc@example.com`).

### 1.2 Non-Functional Requirements
- **NFR-1 (No Open Relay)**: External unauthenticated clients attempting to relay to third-party domains must receive `554 5.7.1 Relay access denied`.
- **NFR-2 (Cryptographic Integrity)**: Disable SSLv3, TLS 1.0, and TLS 1.1 on all mail listeners; enforce TLS 1.2+ with AEAD ciphers.

---

## 2. Constraints

- **No Local `/etc/passwd` Mailboxes**: User authentication must flow through OpenLDAP (`Project 03`).
- **Firewalling**: Update `gw-edge-01` `nftables` to allow `VLAN 30 (DMZ)` $\rightarrow$ `VLAN 10 (MGMT)` **only** for TCP/636 (LDAPS) and UDP/TCP 53 (DNS) to `ns1`/`ldap`—no broad DMZ-to-MGMT access.
- **Chroot Awareness**: On Debian/Ubuntu, Postfix services run chrooted in `/var/spool/postfix` by default; all sockets (`auth`, `dovecot-lmtp`, `opendkim`) must be placed inside `/var/spool/postfix/` or bound to `127.0.0.1`.

---

## 3. Architecture

```mermaid
flowchart LR
    MUA["MUA / Client"] -->|587 STARTTLS / 993 IMAPS| MAIL["mail.example.com (10.20.1.132)"]
    WEB["Roundcube (Nginx + PHP-FPM)"] -->|587 / 993| MAIL

    subgraph MAIL_STACK["Mail Server (VLAN 30 DMZ)"]
        POSTFIX["Postfix (25, 465, 587)"] -->|Milter| DKIM["OpenDKIM"]
        POSTFIX -->|SASL Auth Socket| DOVECOT["Dovecot (993, LMTP)"]
        POSTFIX -->|LMTP Socket| DOVECOT
        DOVECOT -->|Maildir| VMAIL["/var/vmail (vmail:5000)"]
    end

    DOVECOT -->|LDAPS :636| LDAP["ldap.corp.example.internal<br/>(VLAN 10)"]
    POSTFIX -->|MX / SPF / DKIM / PTR| DNS["ns1.corp.example.internal<br/>(VLAN 10)"]
```

---

## 4. Dependency Analysis

| Component | Upstream Dependencies | Downstream Dependents | Failure Impact |
| :--- | :--- | :--- | :--- |
| **BIND9 (`MX`, `PTR`, `TXT`)** | `Project 03` DNS | Inbound/outbound mail routing, SPF/DKIM verification | Mail queues indefinitely (`Host or domain name not found`); remote MTAs reject mail |
| **OpenLDAP (`slapd`)** | `Project 03` LDAPS + PKI | Dovecot `auth-worker`, Postfix virtual mailbox lookup | All IMAP/Submission logins fail (`Temporary authentication failure`) |
| **Dovecot (`dovecot.service`)** | `vmail` UID 5000, TLS certs, LDAP | Postfix SASL + LMTP, Roundcube | Postfix cannot authenticate senders or deliver local mail (`451 4.3.0`) |
| **OpenDKIM (`opendkim.service`)** | Private key (`0600`), socket in Postfix spool | Postfix `smtpd_milters` | If `milter_default_action = tempfail`, outbound mail stalls |

---

## 5. Implementation Guidelines

### 5.1 Virtual Mail User & TLS Certificates
```bash
groupadd -g 5000 vmail
useradd -u 5000 -g vmail -s /usr/sbin/nologin -d /var/vmail -m vmail
```
Issue a certificate from the `Example Issuing CA` (`Project 03`) with `SAN = DNS:mail.example.com,DNS:webmail.example.com`.

### 5.2 Postfix (`/etc/postfix/main.cf` & `master.cf`)
Key `main.cf` directives:
```ini
myhostname = mail.example.com
mydomain = example.com
myorigin = $mydomain
mydestination = localhost
virtual_mailbox_domains = example.com
virtual_transport = lmtp:unix:private/dovecot-lmtp

smtpd_tls_cert_file = /etc/ssl/mail/mail-fullchain.pem
smtpd_tls_key_file = /etc/ssl/mail/mail.key
smtpd_tls_security_level = may
smtpd_tls_protocols = >=TLSv1.2

smtpd_sasl_type = dovecot
smtpd_sasl_path = private/auth
smtpd_sasl_auth_enable = yes
smtpd_relay_restrictions = permit_mynetworks, permit_sasl_authenticated, reject_unauth_destination

milter_protocol = 6
milter_default_action = accept
smtpd_milters = unix:opendkim/opendkim.sock
non_smtpd_milters = $smtpd_milters
```
In `master.cf`, enable `submission` (587) and `submissions`/`smtps` (465) with `-o smtpd_tls_security_level=encrypt` and `-o smtpd_sasl_auth_enable=yes`.
Validate: `postfix check`.

### 5.3 Dovecot (`/etc/dovecot/conf.d/`)
- `10-mail.conf`: `mail_location = maildir:/var/vmail/%d/%n/Maildir`
- `10-ssl.conf`: `ssl = required`, `ssl_min_protocol = TLSv1.2`, `ssl_cert = </etc/ssl/mail/mail-fullchain.pem`, `ssl_key = </etc/ssl/mail/mail.key`
- `10-master.conf`:
  - `unix_listener /var/spool/postfix/private/auth` (`mode = 0660`, `user = postfix`, `group = postfix`)
  - `unix_listener /var/spool/postfix/private/dovecot-lmtp` (`mode = 0600`, `user = postfix`, `group = postfix`)
- `auth-ldap.conf.ext` & `/etc/dovecot/dovecot-ldap.conf.ext`:
  ```ini
  uris = ldaps://ldap.corp.example.internal:636
  tls = yes
  tls_ca_cert_file = /etc/ssl/certs/ca-certificates.crt
  tls_require_cert = hard
  auth_bind = yes
  base = ou=People,dc=corp,dc=example,dc=internal
  user_filter = (&(objectClass=inetOrgPerson)(mail=%u))
  pass_filter = (&(objectClass=inetOrgPerson)(mail=%u))
  ```
Validate: `doveconf -n`.

### 5.4 OpenDKIM & DNS Records
Generate DKIM key:
```bash
opendkim-genkey -b 2048 -d example.com -s mail2026 -D /etc/opendkim/keys/example.com/
chown -R opendkim:opendkim /etc/opendkim/keys
```
Publish in BIND9 (`example.com` zone):
```bind
@                       IN MX   10 mail.example.com.
mail                    IN A    10.20.1.132
@                       IN TXT  "v=spf1 mx -all"
mail2026._domainkey     IN TXT  ( "v=DKIM1; h=sha256; k=rsa; p=MIIBIjANBgkqh..." )
_dmarc                  IN TXT  "v=DMARC1; p=reject; rua=mailto:dmarc@example.com"
```
Publish `132.1.20.10.in-addr.arpa. IN PTR mail.example.com.` in the reverse zone.

---

## 6. Security Design

- **Mandatory Encryption for Auth**: Port 587 (`STARTTLS`), 465 (`SMTPS`), and 993 (`IMAPS`) enforce TLS 1.2+ before any SASL credentials are accepted.
- **Anti-Spoofing**: Strict SPF (`-all`), 2048-bit DKIM signatures, and `p=reject` DMARC prevent domain impersonation.
- **Least Privilege**: `vmail` owns all Maildirs (`0700`); Postfix only communicates with Dovecot via tightly scoped UNIX domain sockets (`0600`/`0660`).

---

## 7. Verification Plan

| Test ID | Target | Command / Method | Expected Pass Criteria |
| :--- | :--- | :--- | :--- |
| **V-01** | Config Syntax | `postfix check` and `doveconf -n > /dev/null` | Zero errors or warnings |
| **V-02** | DNS Mail Records | `dig MX example.com`, `dig TXT mail2026._domainkey.example.com`, `dig -x 10.20.1.132` | MX, SPF, DKIM, DMARC, and PTR all resolve accurately |
| **V-03** | TLS Handshake | `openssl s_client -starttls smtp -connect mail.example.com:587 -verify_return_error` | `Verify return code: 0 (ok)` |
| **V-04** | Open Relay Negative | `swaks --to external@other.org --from spoof@other.org --server mail.example.com:25` | `554 5.7.1 Relay access denied` |
| **V-05** | Authenticated Send | `swaks --to alice@example.com --from bob@example.com --server mail.example.com:587 -tls --auth-user bob@example.com` | `250 2.0.0 Ok: queued` + `DKIM-Signature:` header present |
| **V-06** | IMAPS & Roundcube | `openssl s_client -connect mail.example.com:993` + Roundcube web login | Delivered message visible in `INBOX` |

---

## 8. Failure Testing

### Fault 1: Postfix Chroot Socket Path Mismatch
- **Injection**: Move Dovecot's `auth` socket to `/run/dovecot/auth` while Postfix `smtpd` runs chrooted in `/var/spool/postfix`.
- **Diagnostic**: `mail.log` / `maillog` reports `warning: SASL: Connect to private/auth failed: No such file or directory` -> verify `master.cf` chroot column (`y` vs `n`) and move socket back inside `/var/spool/postfix/private/auth`.

### Fault 2: Broken DKIM Key Permissions
- **Injection**: `chmod 0644` or `chown root:root` on `mail2026.private`.
- **Diagnostic**: `opendkim` refuses to sign (`can't read key` / `insecure permissions`) -> outbound mail lacks `DKIM-Signature` header -> restore `opendkim:opendkim` `0600`.

### Fault 3: Missing PTR or Wrong `myhostname`
- **Injection**: Change `myhostname` to `localhost.localdomain`.
- **Diagnostic**: Remote/receiving MTAs reject or flag `HELO` mismatch -> inspect `postconf myhostname` and `dig -x 10.20.1.132`.

---

## 9. Documentation Requirements

1. **Mail Flow & Socket Diagram**: Step-by-step trace of inbound MX $\rightarrow$ LMTP $\rightarrow$ Maildir and outbound Submission $\rightarrow$ OpenDKIM $\rightarrow$ SMTP.
2. **DNS Anti-Spoofing Record Sheet**: Exact `MX`, `PTR`, `SPF`, `DKIM`, and `DMARC` records.
3. **Header Evidence**: Full raw email headers of a delivered test message showing `Received`, `Authentication-Results`, and `DKIM-Signature`.

---

## 10. Evaluation Criteria

| Criterion | Weight | Assessment Level | Pass Standard |
| :--- | :--- | :--- | :--- |
| Postfix + Dovecot SASL/LMTP & LDAP Auth | 30% | Level 3–4 | Authenticated submission & IMAPS retrieval using LDAP users |
| TLS Enforcement & Open Relay Prevention | 25% | Level 3 | Verified PKI chain on 465/587/993; `swaks` relay test rejected (`554`) |
| DNS (`MX`/`PTR`), SPF, DKIM, & DMARC | 25% | Level 3–4 | Valid `DKIM-Signature` in headers; all DNS records resolve cleanly |
| Roundcube Webmail & Fault Recovery | 20% | Level 3–4 | End-to-end webmail send/receive; chroot/DKIM faults diagnosed |
