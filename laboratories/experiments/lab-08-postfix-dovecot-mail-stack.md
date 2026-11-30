# Lab 08: Postfix, Dovecot, Roundcube, LDAP Auth, and Mail Authentication (SPF/DKIM/DMARC)

## 1. Objective

Deploy a production-grade, standards-compliant mail stack on Linux combining **Postfix** (MTA/MSA), **Dovecot** (IMAP/LMTP/SASL), **Roundcube** (Webmail), and **OpenDKIM** backed by **OpenLDAP** (`ldap01.sea.lab` from Lab 07) for virtual/directory user authentication and Maildir storage. Configure TLS on Submission (`587`) and IMAPS (`993`), publish DNS `MX`, `SPF`, `DKIM`, and `DMARC` records, and diagnose deliberate submission, authentication, and MX routing failures.

---

## 2. Required Knowledge

- **SMTP & Mail Architecture**: Difference between MTA (`25/tcp`), MSA/Submission (`587/tcp` with STARTTLS, `465/tcp` SMTPS), MDA/LMTP, and MUA/IMAP (`993/tcp`).
- **DNS for Email**: `MX`, `A`/`AAAA`, `PTR` (FCrDNS), and `TXT` records for SPF (RFC 7208), DKIM (RFC 6376), and DMARC (RFC 7489).
- **LDAP Integration**: Directory lookups for mailbox routing and SASL authentication.
- **TLS/X.509**: Server certificate SANs for `mail.sea.lab`.

---

## 3. Prerequisites

- Completed **Lab 07** (`ldap01.sea.lab` running at `10.20.10.20` with `alice@sea.lab` and `bob@sea.lab` having `mail` attributes).
- Authoritative DNS (`dns01.sea.lab` at `10.20.10.10`) able to serve `MX` and `TXT` records for `sea.lab`.
- Signed TLS certificate `/etc/ssl/mail/mail.sea.lab.crt` and key `/etc/ssl/mail/mail.sea.lab.key` with SAN `DNS:mail.sea.lab`.

---

## 4. Environment

| Component | Specification |
| :--- | :--- |
| **Virtualization** | KVM/QEMU + libvirt |
| **Mail Server OS** | Debian 12 (Bookworm) / Ubuntu 24.04 LTS |
| **Packages** | `postfix`, `postfix-ldap`, `dovecot-imapd`, `dovecot-lmtpd`, `dovecot-ldap`, `opendkim`, `opendkim-tools`, `roundcube`, `nginx`, `php-fpm` |
| **Compute** | 2 vCPU, 2 GB RAM for `mail01.sea.lab` |

> [!NOTE]
> **Distribution Differences**: Debian/Ubuntu runs Postfix chrooted by default in `/var/spool/postfix` (requiring Dovecot's SASL and LMTP sockets to be placed inside `/var/spool/postfix/private/`). RHEL/Rocky 9 does **not** chroot Postfix by default and uses `alternatives --config mta`.

---

## 5. Network Topology

```mermaid
flowchart LR
    MUA["Client / MUA<br/>10.20.20.10<br/>app01.sea.lab"]
    subgraph Mail_Host["mail01.sea.lab (10.20.10.30)"]
        PF["Postfix<br/>:25 (SMTP), :587 (Submission)"]
        DKIM["OpenDKIM<br/>inet:127.0.0.1:8891"]
        DOV["Dovecot<br/>:993 (IMAPS), LMTP & SASL sockets"]
        RC["Roundcube + Nginx<br/>:443 (HTTPS)"]
        MD[("Maildir Storage<br/>/var/vmail/sea.lab/")]
    end
    LDAP["ldap01.sea.lab<br/>10.20.10.20<br/>:636 LDAPS"]
    DNS["dns01.sea.lab<br/>10.20.10.10<br/>MX / SPF / DKIM / DMARC"]

    MUA -->|"587/tcp STARTTLS + SASL"| PF
    MUA -->|"993/tcp IMAPS"| DOV
    MUA -->|"443/tcp HTTPS"| RC
    RC -->|"143/993 IMAP & 587 SMTP"| DOV
    PF <-->|"Milter :8891"| DKIM
    PF -->|"LMTP unix socket"| DOV
    PF <-->|"SASL unix socket"| DOV
    DOV --> MD
    PF -.->|"LDAPS :636"| LDAP
    DOV -.->|"LDAPS :636"| LDAP
    PF -.->|"DNS :53"| DNS
```

```text
MUA (10.20.20.10) --[587 STARTTLS]--> Postfix --[Milter]--> OpenDKIM
                                        |
                                   [LMTP/SASL]
                                        v
MUA (10.20.20.10) <--[993 IMAPS]---- Dovecot <--> /var/vmail/sea.lab/<user>/Maildir
                                        |
                                   [LDAPS :636]
                                        v
                                 ldap01.sea.lab (10.20.10.20)
```

---

## 6. IP Addressing & Naming Plan

| Hostname (FQDN) | IPv4 Address | Role |
| :--- | :--- | :--- |
| `mail01.sea.lab` (`mail.sea.lab`) | `10.20.10.30/24` | Postfix + Dovecot + OpenDKIM + Roundcube |
| `ldap01.sea.lab` | `10.20.10.20/24` | OpenLDAP Directory (from Lab 07) |
| `dns01.sea.lab` | `10.20.10.10/24` | Authoritative DNS (`MX`, `TXT`) |
| `app01.sea.lab` | `10.20.20.10/24` | Test MUA / Client (`swaks`, `curl`, `openssl`) |

---

## 7. Initial System State

- `mail01.sea.lab` resolves `ldap01.sea.lab` and trusts `sea-ca.crt` in `/etc/ssl/certs/ca-certificates.crt`.
- Dedicated system user `vmail` (`uid=5000`, `gid=5000`) owns `/var/vmail` for virtual mailbox storage.
- No existing mail service is bound to ports `25`, `587`, or `993`.

---

## 8. Implementation Tasks

### Task 1: Create `vmail` User and Install Packages

```bash
sudo groupadd -g 5000 vmail
sudo useradd -g vmail -u 5000 -d /var/vmail -m -s /usr/sbin/nologin vmail
sudo chmod 0750 /var/vmail

sudo apt-get update
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y \
  postfix postfix-ldap dovecot-imapd dovecot-lmtpd dovecot-ldap \
  opendkim opendkim-tools swaks
```

### Task 2: Configure Dovecot (LDAP Auth, Maildir, LMTP, SASL, IMAPS)

1. Configure `/etc/dovecot/dovecot-ldap.conf.ext` (`chmod 0600`):
   ```ini
   uris = ldaps://ldap01.sea.lab:636
   tls_ca_cert_file = /etc/ssl/certs/ca-certificates.crt
   tls_require_cert = demand
   dn = cn=sssd-bind,ou=ServiceAccounts,dc=sea,dc=lab
   dnpass = SSSD_BIND_PLAINTEXT_PASSWORD
   auth_bind = yes
   ldap_version = 3
   base = ou=People,dc=sea,dc=lab
   scope = subtree
   user_attrs = =home=/var/vmail/%d/%n,=mail=maildir:/var/vmail/%d/%n/Maildir
   user_filter = (&(objectClass=inetOrgPerson)(mail=%u))
   pass_attrs = mail=user
   pass_filter = (&(objectClass=inetOrgPerson)(mail=%u))
   ```
   *(Note on `auth_bind = yes`: When `auth_bind` is enabled, Dovecot authenticates users by attempting a direct LDAP bind using the user's distinguished name (DN) and supplied password. Therefore, `userPassword=password` must not be included in `pass_attrs`; password hashes are never retrieved over LDAP, adhering to strict OpenLDAP ACLs that forbid reading `userPassword`.)*
2. Update `/etc/dovecot/conf.d/10-mail.conf`:
   ```ini
   mail_location = maildir:/var/vmail/%d/%n/Maildir
   mail_uid = vmail
   mail_gid = vmail
   first_valid_uid = 5000
   last_valid_uid = 5000
   ```
3. Update `/etc/dovecot/conf.d/10-auth.conf`:
   ```ini
   disable_plaintext_auth = yes
   auth_mechanisms = plain login
   #!include auth-system.conf.ext
   !include auth-ldap.conf.ext
   ```
   *(Crucial: Comment out `auth-system.conf.ext` so that unprivileged local UNIX accounts in `/etc/passwd` or PAM cannot authenticate to the mail stack. Authentication must fail-closed to LDAP only.)*
4. Update `/etc/dovecot/conf.d/10-master.conf` so Postfix can reach Dovecot's LMTP and SASL sockets inside Postfix's chroot (`/var/spool/postfix`):
   ```ini
   service lmtp {
     unix_listener /var/spool/postfix/private/dovecot-lmtp {
       mode = 0600
       user = postfix
       group = postfix
     }
   }
   service auth {
     unix_listener /var/spool/postfix/private/auth {
       mode = 0660
       user = postfix
       group = postfix
     }
   }
   ```
5. Update `/etc/dovecot/conf.d/10-ssl.conf`:
   ```ini
   ssl = required
   ssl_cert = </etc/ssl/mail/mail.sea.lab.crt
   ssl_key = </etc/ssl/mail/mail.sea.lab.key
   ssl_min_protocol = TLSv1.2
   ```

### Task 3: Configure Postfix (Virtual Mailbox LDAP Lookup, Submission, TLS)

1. Create `/etc/postfix/ldap-virtual-mailbox.cf` (`chmod 0640`, `chown root:postfix`):
   ```ini
   server_host = ldaps://ldap01.sea.lab:636
   search_base = ou=People,dc=sea,dc=lab
   version = 3
   bind = yes
   bind_dn = cn=sssd-bind,ou=ServiceAccounts,dc=sea,dc=lab
   bind_pw = SSSD_BIND_PLAINTEXT_PASSWORD
   query_filter = (&(objectClass=inetOrgPerson)(mail=%s))
   result_attribute = mail
   tls_ca_cert_file = /etc/ssl/certs/ca-certificates.crt
   tls_require_cert = yes
   ```
2. Configure `/etc/postfix/main.cf`:
   ```ini
   myhostname = mail.sea.lab
   mydomain = sea.lab
   myorigin = $mydomain
   inet_interfaces = all
   inet_protocols = ipv4
   mydestination = localhost

   virtual_mailbox_domains = sea.lab
   virtual_mailbox_maps = ldap:/etc/postfix/ldap-virtual-mailbox.cf
   virtual_transport = lmtp:unix:private/dovecot-lmtp

   smtpd_tls_cert_file = /etc/ssl/mail/mail.sea.lab.crt
   smtpd_tls_key_file = /etc/ssl/mail/mail.sea.lab.key
   smtpd_tls_security_level = may
   smtpd_tls_auth_only = yes
   smtpd_tls_protocols = >=TLSv1.2

   smtpd_sasl_type = dovecot
   smtpd_sasl_path = private/auth
   smtpd_sasl_auth_enable = yes
   smtpd_recipient_restrictions = permit_mynetworks, permit_sasl_authenticated, reject_unauth_destination

   milter_protocol = 6
   milter_default_action = accept
   smtpd_milters = inet:127.0.0.1:8891
   non_smtpd_milters = inet:127.0.0.1:8891
   ```
3. Enable `submission` (`587/tcp`) in `/etc/postfix/master.cf` by uncommenting and enforcing TLS + SASL:
   ```ini
   submission inet n       -       y       -       -       smtpd
     -o syslog_name=postfix/submission
     -o smtpd_tls_security_level=encrypt
     -o smtpd_sasl_auth_enable=yes
     -o smtpd_tls_auth_only=yes
     -o smtpd_recipient_restrictions=permit_sasl_authenticated,reject
   ```

### Task 4: Configure OpenDKIM and Publish SPF/DKIM/DMARC DNS Records

1. Generate a 2048-bit DKIM keypair for selector `s2026`:
   ```bash
   sudo mkdir -p /etc/opendkim/keys/sea.lab
   sudo opendkim-genkey -b 2048 -d sea.lab -D /etc/opendkim/keys/sea.lab -s s2026
   sudo chown -R opendkim:opendkim /etc/opendkim
   ```
2. Configure `/etc/opendkim.conf` to listen on `inet:8891@localhost` and use `KeyTable` (`/etc/opendkim/key.table`), `SigningTable` (`/etc/opendkim/signing.table`), and `TrustedHosts` (`127.0.0.1`, `10.20.10.0/24`).
3. On `dns01.sea.lab`, publish the following DNS records in the `sea.lab` zone:
   ```dns
   sea.lab.                 IN MX 10 mail.sea.lab.
   mail.sea.lab.            IN A     10.20.10.30
   sea.lab.                 IN TXT   "v=spf1 mx -all"
   s2026._domainkey.sea.lab. IN TXT  ("v=DKIM1; h=sha256; k=rsa; p=MIIBIjANBgkqh...")
   _dmarc.sea.lab.          IN TXT   "v=DMARC1; p=quarantine; rua=mailto:dmarc@sea.lab"
   ```

### Task 5: Deploy Roundcube Webmail

1. Install Roundcube with Nginx + PHP-FPM and SQLite/MariaDB:
   ```bash
   sudo apt-get install -y roundcube roundcube-sqlite3 nginx php-fpm
   ```
2. Configure `/etc/roundcube/config.inc.php`:
   ```php
   $config['imap_host'] = 'ssl://mail.sea.lab:993';
   $config['smtp_host'] = 'tls://mail.sea.lab:587';
   $config['smtp_user'] = '%u';
   $config['smtp_pass'] = '%p';
   ```
3. Serve `/usr/share/roundcube` via Nginx over HTTPS (`443/tcp`) using `mail.sea.lab.crt` and `php-fpm`.
4. Restart all services:
   ```bash
   sudo systemctl restart opendkim dovecot postfix nginx php*-fpm
   ```

---

## 9. Expected Behavior

- Unauthenticated relay attempts on port `25` to external domains are rejected (`554 5.7.1 Relay access denied`).
- Authenticated submission on port `587` requires `STARTTLS` before `AUTH PLAIN/LOGIN` is advertised.
- Postfix signs outbound messages via OpenDKIM (`DKIM-Signature` header added) and delivers local `sea.lab` mail via Dovecot LMTP into `/var/vmail/sea.lab/<user>/Maildir/new/`.
- Users can log into Roundcube (`https://mail.sea.lab`) or IMAP (`993/tcp`) as `alice@sea.lab` using their OpenLDAP password.

---

## 10. Verification Procedure

1. **Verify listening sockets**:
   ```bash
   sudo ss -tlnp | grep -E ":(25|587|993|8891|443)\b"
   ```
2. **Test authenticated SMTP Submission (`587/tcp`) from `app01.sea.lab`**:
   ```bash
   swaks --to bob@sea.lab --from alice@sea.lab --server mail.sea.lab:587 \
     --tls --auth PLAIN --auth-user alice@sea.lab --auth-password 'ALICE_PASS' \
     --header "Subject: Lab 08 Test" --body "DKIM + LMTP verification"
   ```
   Expected: `250 2.0.0 Ok: queued as ...`
3. **Verify Maildir delivery & DKIM signature**:
   ```bash
   sudo ls -la /var/vmail/sea.lab/bob/Maildir/new/
   sudo grep -E "^(DKIM-Signature|Subject):" /var/vmail/sea.lab/bob/Maildir/new/*
   ```
4. **Verify IMAPS (`993/tcp`) login and authentication boundaries**:
   Test the four critical authentication outcomes:
   ```bash
   # Test 4a: Valid credentials (Direct LDAP bind succeeds)
   openssl s_client -connect mail.sea.lab:993 -quiet <<EOF
   a1 LOGIN bob@sea.lab BOB_PASS
   a2 SELECT INBOX
   a3 LOGOUT
   EOF
   # Expected: a1 OK [CAPABILITY ...] Logged in

   # Test 4b: Invalid password (LDAP auth_bind fails with invalid credentials)
   openssl s_client -connect mail.sea.lab:993 -quiet <<EOF
   b1 LOGIN bob@sea.lab WRONG_PASS
   b2 LOGOUT
   EOF
   # Expected: b1 NO [AUTHENTICATIONFAILED] Authentication failed.

   # Test 4c: Local system user bypass attempt (Verifies auth-system.conf.ext is disabled)
   openssl s_client -connect mail.sea.lab:993 -quiet <<EOF
   c1 LOGIN root ANY_LOCAL_PASS
   c2 LOGOUT
   EOF
   # Expected: c1 NO [AUTHENTICATIONFAILED] (Never falls back to /etc/shadow PAM)
   ```
5. **Verify DNS SPF/DKIM/DMARC/MX**:
   ```bash
   dig +short MX sea.lab
   dig +short TXT sea.lab
   dig +short TXT s2026._domainkey.sea.lab
   dig +short TXT _dmarc.sea.lab
   ```

---

## 11. Deliberate Failure Scenarios

### Failure 1: Broken Submission Auth (`smtpd_sasl_path` / Socket Permission Mismatch)
- **Injection**: Change `group = postfix` to `group = root` and `mode = 0600` on `unix_listener /var/spool/postfix/private/auth` in `/etc/dovecot/conf.d/10-master.conf`, then restart Dovecot.
- **Symptom**: `swaks` on port `587` fails with `535 5.7.8 Error: authentication failed` or `fatal: no SASL authentication mechanisms`; `/var/log/mail.log` logs `warning: SASL: Connect to private/auth failed: Permission denied`.
- **Diagnostic Workflow**:
  1. Inspect `/var/log/mail.log` (`journalctl -u postfix -n 50`).
  2. Check socket path and permissions: `ls -l /var/spool/postfix/private/auth`.
  3. Restore `user = postfix`, `group = postfix`, `mode = 0660` in `10-master.conf` and restart Dovecot.

### Failure 2: Postfix-Dovecot Mailbox Mapping / LMTP Failure
- **Injection**: Set `virtual_mailbox_domains = invalid.lab` or break `mail_location` UID ownership (`/var/vmail` owned by `root:root`).
- **Symptom**: Postfix bounces mail with `550 5.1.1 <bob@sea.lab>: User unknown in virtual mailbox table`, or Dovecot LMTP fails with `451 4.2.0 Temporary internal error` (`mkdir(/var/vmail/sea.lab/bob) failed: Permission denied` in `/var/log/mail.log`).
- **Diagnostic Workflow**:
  1. Test Postfix LDAP lookup directly: `postmap -q bob@sea.lab ldap:/etc/postfix/ldap-virtual-mailbox.cf`.
  2. Check `doveadm user bob@sea.lab` to verify Dovecot's `home` and `mail` attributes.
  3. Inspect `/var/log/mail.log` for LMTP permission errors and verify `chown -R vmail:vmail /var/vmail`.

### Failure 3: Broken MX Delegation / Missing Reverse DNS
- **Injection**: Point `sea.lab. IN MX 10 nonexistent.sea.lab.` or remove the `A` record for `mail.sea.lab`.
- **Symptom**: `swaks` or external MTAs defer delivery with `Host or domain name not found. Name service error for name=nonexistent.sea.lab type=A: Host not found`.
- **Diagnostic Workflow**:
  1. Query `dig MX sea.lab` and `dig A mail.sea.lab` from `mail01.sea.lab` and `app01.sea.lab`.
  2. Flush Postfix queue (`postqueue -f`) after fixing the DNS zone and increment the SOA serial.

---

## 12. Troubleshooting

1. **Mail Queue Inspection**: `postqueue -p` (shows deferred/bounced messages and exact reason).
2. **Logs**: `/var/log/mail.log` (Debian/Ubuntu) or `/var/log/maillog` (RHEL); `journalctl -u postfix -u dovecot -u opendkim`.
3. **Config Dump**: `postconf -n` (non-default Postfix settings), `doveconf -n` (non-default Dovecot settings).
4. **LDAP Lookup Test**: `postmap -q alice@sea.lab ldap:/etc/postfix/ldap-virtual-mailbox.cf` and `doveadm auth test alice@sea.lab`.

---

## 13. Cleanup and Reset

```bash
sudo systemctl stop postfix dovecot opendkim nginx
sudo apt-get purge -y postfix postfix-ldap dovecot-imapd dovecot-lmtpd dovecot-ldap opendkim opendkim-tools roundcube
sudo rm -rf /var/vmail /etc/postfix /etc/dovecot /etc/opendkim /etc/roundcube
sudo userdel -r vmail || true
```

---

## 14. Extension Challenges

1. **MTA-STS & TLS-RPT**: Publish `_mta-sts.sea.lab` TXT and `https://mta-sts.sea.lab/.well-known/mta-sts.txt` to enforce TLS for inbound MTA-to-MTA delivery.
2. **Sieve Server-Side Filtering**: Enable `dovecot-sieve` and `dovecot-managesieved` (`4190/tcp`) and integrate Roundcube's `managesieve` plugin.
3. **DMARC Enforcement**: Upgrade `_dmarc.sea.lab` from `p=quarantine` to `p=reject` and deploy `opendmarc` on Postfix to verify inbound SPF/DKIM/DMARC alignment.
