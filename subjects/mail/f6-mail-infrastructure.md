# F6: Electronic Mail Infrastructure (Postfix, Dovecot, and Mail Delivery)

**Domain:** F — Identity, Mail, and Web Infrastructure  
**Status:** Complete  
**Prerequisites:** DNS resolution (MX/A/PTR), systemd service management, TLS/PKI certificates, LDAP identity directory.

---

## 1. The Engineering Challenge: Enterprise Mail Transport and Mailbox Delivery Stack

Electronic mail is an **asynchronous, store-and-forward distributed messaging system**. Unlike synchronous web request-response APIs—where client and server must both be online simultaneously—email guarantees reliable delivery across intermittently connected networks using intermediate spooling, persistent disk queues, and standardized delivery and retrieval protocols.

In an enterprise network operating the domain `nusantara.id`:
- Host `int-mail.nusantara.id` (`10.0.1.10`) must accept incoming mail from external MTAs on TCP port 25.
- Internal employees must submit outgoing mail over authenticated, encrypted channels on TCP port 587 (Submission with STARTTLS).
- Incoming messages must not be dropped into legacy flat `/var/mail/username` files. Instead, they must be delivered into modern, lockless, multi-domain **Maildir** structures (`/var/mail/vhosts/nusantara.id/<user>/Maildir/`).
- Users must access their mailboxes remotely over secure IMAP (port 993) using their centralized LDAP credentials (`dc=nusantara,dc=id`).
- The mail server must never become an **open relay**, which would allow spammers to send unauthorized messages through our infrastructure and get our domain blacklisted globally.

Our operational mission in this lesson:
- Install and configure **Postfix** as the Mail Transfer Agent (MTA) and Mail Submission Agent (MSA) on Debian 12 at `10.0.1.10`.
- Configure `/etc/postfix/main.cf` for virtual mailbox domain `nusantara.id`, routing delivery directly to Dovecot over a Local Mail Transfer Protocol (**LMTP**) UNIX domain socket.
- Configure authenticated Submission on port 587 in `/etc/postfix/master.cf`.
- Install and configure **Dovecot** as the Mail Delivery Agent (MDA) and IMAP server, binding LMTP and SASL authentication sockets inside Postfix's chroot queue spool.
- Connect Dovecot authentication to OpenLDAP (`/etc/dovecot/dovecot-ldap.conf.ext`).
- Secure all transport layers with TLS 1.3 certificates issued by our private CA.
- Verify end-to-end delivery: inject a message via SMTP, observe LMTP delivery to disk, and retrieve the message via IMAP.
- Break, diagnose, and fix real mail infrastructure failures.

---

## 2. Step 1: Install Postfix, Dovecot, and Authentication Plugins

Log in to the mail server `10.0.1.10` as an administrator:

```bash
sudo apt-get update && sudo apt-get install -y postfix postfix-ldap dovecot-core dovecot-imapd dovecot-lmtpd dovecot-ldap
```

### Understand the command and packages

- `sudo`: Elevates execution privileges to root, required to install mail daemons and configure `/etc/postfix` and `/etc/dovecot`.
- `apt-get update`: Refreshes package index caches from Debian mirror repositories.
- `apt-get install -y`: Installs packages non-interactively (`-y`).
- `postfix`: The high-performance, modular Mail Transfer Agent developed by Wietse Venema. Handles SMTP routing, inbound/outbound queues, and relay access policies.
- `postfix-ldap`: Dynamic plugin enabling Postfix to perform alias and routing lookups against OpenLDAP.
- `dovecot-core`: Core libraries and master supervisor daemon for the Dovecot secure IMAP/POP3/LMTP server.
- `dovecot-imapd`: Daemon implementing the IMAP4rev1 protocol for remote mailbox synchronization.
- `dovecot-lmtpd`: Daemon implementing Local Mail Transfer Protocol (RFC 2033), delivering messages directly from Postfix into user Maildir storage without spawning shell processes.
- `dovecot-ldap`: Plugin allowing Dovecot to authenticate users directly against OpenLDAP directory trees.

---

## 3. Step 2: Configure Postfix Core and Virtual Domains (/etc/postfix/main.cf)

Open `/etc/postfix/main.cf` in your text editor:

```bash
sudo nano /etc/postfix/main.cf
```

Replace the file contents with this complete, production configuration:

```conf
myhostname = int-mail.nusantara.id
mydomain = nusantara.id
myorigin = $mydomain
inet_interfaces = all
inet_protocols = ipv4
mydestination = localhost.$mydomain, localhost

# Virtual Mailbox Domains and LMTP Delivery
virtual_mailbox_domains = nusantara.id
virtual_transport = lmtp:unix:private/dovecot-lmtp

# TLS Encryption Parameters
smtpd_tls_cert_file = /etc/ssl/nusantara-ca/certs/int-mail-fullchain.pem
smtpd_tls_key_file = /etc/ssl/nusantara-ca/private/int-mail.key
smtpd_tls_security_level = may
smtpd_tls_auth_only = yes
smtpd_tls_protocols = >=TLSv1.2

# SASL Authentication via Dovecot Socket
smtpd_sasl_type = dovecot
smtpd_sasl_path = private/auth
smtpd_sasl_auth_enable = yes

# Anti-Relay Access Controls
smtpd_recipient_restrictions =
    permit_mynetworks,
    permit_sasl_authenticated,
    reject_unauth_destination
```

### Understand what you just configured line by line

**First: Host Identity and Network Listeners**

```conf
myhostname = int-mail.nusantara.id
mydomain = nusantara.id
myorigin = $mydomain
inet_interfaces = all
inet_protocols = ipv4
mydestination = localhost.$mydomain, localhost
```

- `myhostname`: Fully Qualified Domain Name (FQDN) of the mail server. Transmitted in the initial SMTP greeting (`220 int-mail.nusantara.id ESMTP Postfix`).
- `mydomain`: Primary organizational domain.
- `myorigin`: Appended to unqualified recipient addresses (e.g., mail sent to `root` becomes `root@nusantara.id`).
- `inet_interfaces = all`: Binds Postfix to listen on all IPv4 network interfaces.
- `inet_protocols = ipv4`: Restricts networking to IPv4, preventing unnecessary IPv6 lookup latency and socket errors.
- `mydestination`: **Critical configuration boundary.** Specifies domains delivered to local Linux `/etc/passwd` system accounts. Notice that `nusantara.id` is **NOT** listed in `mydestination`. If you place a virtual domain in `mydestination`, Postfix attempts local UNIX delivery instead of delegating to Dovecot, breaking virtual mailboxes.

**Second: Virtual Domains and LMTP Transport**

```conf
virtual_mailbox_domains = nusantara.id
virtual_transport = lmtp:unix:private/dovecot-lmtp
```

- `virtual_mailbox_domains`: Declares `nusantara.id` as a virtual hosted domain.
- `virtual_transport = lmtp:unix:private/dovecot-lmtp`: Instructs Postfix's queue manager to hand off incoming messages for `nusantara.id` directly to Dovecot's LMTP daemon via the UNIX domain socket located at `/var/spool/postfix/private/dovecot-lmtp`. LMTP operates without shell spawning overhead and provides instant delivery status feedback.

**Third: TLS Encryption**

```conf
smtpd_tls_cert_file = /etc/ssl/nusantara-ca/certs/int-mail-fullchain.pem
smtpd_tls_key_file = /etc/ssl/nusantara-ca/private/int-mail.key
smtpd_tls_security_level = may
smtpd_tls_auth_only = yes
smtpd_tls_protocols = >=TLSv1.2
```

- `smtpd_tls_cert_file` and `smtpd_tls_key_file`: Points to the certificate fullchain and private key issued by our private CA.
- `smtpd_tls_security_level = may`: Opportunistic TLS on port 25. External MTAs that support STARTTLS encrypt their sessions, while MTAs without TLS can still deliver.
- `smtpd_tls_auth_only = yes`: **Crucial security guard.** Forbids cleartext SASL authentication over unencrypted connections. Postfix will not advertise the `AUTH` command unless TLS is active.
- `smtpd_tls_protocols = >=TLSv1.2`: Rejects obsolete and vulnerable SSLv2/v3 and TLS 1.0/1.1 protocols.

**Fourth: SASL Authentication via Dovecot**

```conf
smtpd_sasl_type = dovecot
smtpd_sasl_path = private/auth
smtpd_sasl_auth_enable = yes
```

- `smtpd_sasl_type = dovecot`: Delegates client credential verification to Dovecot instead of Cyrus SASL.
- `smtpd_sasl_path = private/auth`: Path to Dovecot's authentication UNIX socket relative to Postfix's chroot spool (`/var/spool/postfix/private/auth`).
- `smtpd_sasl_auth_enable = yes`: Enables SASL authentication for clients submitting mail.

**Fifth: Anti-Relay Access Controls**

```conf
smtpd_recipient_restrictions =
    permit_mynetworks,
    permit_sasl_authenticated,
    reject_unauth_destination
```

- `smtpd_recipient_restrictions`: Evaluated sequentially when an SMTP client sends the `RCPT TO` command:
  1. `permit_mynetworks`: Accepts mail if the sending client is within authorized local IP subnets.
  2. `permit_sasl_authenticated`: Accepts mail for any destination if the client has successfully authenticated via SASL (such as remote employees sending outbound mail).
  3. `reject_unauth_destination`: **Anti-Relay Firewall.** Rejects any message where the destination domain is not listed in `mydestination` or `virtual_mailbox_domains`. This prevents external attackers from using our server to bounce spam across the internet.

---

## 4. Step 3: Enable Authenticated Submission Port 587 (/etc/postfix/master.cf)

Open `/etc/postfix/master.cf` to configure the dedicated submission daemon:

```bash
sudo nano /etc/postfix/master.cf
```

Uncomment and configure the `submission` service block:

```conf
submission inet n - y - - smtpd
  -o syslog_name=postfix/submission
  -o smtpd_tls_security_level=encrypt
  -o smtpd_sasl_auth_enable=yes
  -o smtpd_client_restrictions=permit_sasl_authenticated,reject
```

### Understand the submission directives

- `submission inet n - y - - smtpd`: Tells Postfix to bind a network socket on TCP port 587 running the `smtpd` process.
- `-o syslog_name=postfix/submission`: Tags all log entries from this listener with `postfix/submission` for isolated audit monitoring.
- `-o smtpd_tls_security_level=encrypt`: Enforces **mandatory TLS**. Clients cannot transmit any commands or credentials without first issuing `STARTTLS`.
- `-o smtpd_sasl_auth_enable=yes`: Activates SASL authentication on port 587.
- `-o smtpd_client_restrictions=permit_sasl_authenticated,reject`: Strictly requires successful SASL authentication. Unauthenticated clients are rejected immediately.

---

## 5. Step 4: Configure Dovecot IMAP, LMTP, and LDAP Authentication

### Create the Dedicated Virtual Mail User and Directory

All virtual mailboxes on the server are owned by a dedicated unprivileged system user and group (`vmail`):

```bash
sudo groupadd -g 5000 vmail
sudo useradd -u 5000 -g vmail -s /usr/sbin/nologin -d /var/mail/vhosts vmail
sudo mkdir -p /var/mail/vhosts/nusantara.id
sudo chown -R vmail:vmail /var/mail/vhosts
```

- `vmail:vmail` (UID 5000 / GID 5000): Enforces that all mail files on disk are owned by a single unprivileged service account, preventing directory traversal and file permission collisions.

### Configure Mail Storage Layout (/etc/dovecot/conf.d/10-mail.conf)

Open `/etc/dovecot/conf.d/10-mail.conf`:

```bash
sudo nano /etc/dovecot/conf.d/10-mail.conf
```

Set the storage location and ownership:

```conf
mail_location = maildir:/var/mail/vhosts/%d/%n/Maildir
mail_uid = 5000
mail_gid = 5000
```

- `mail_location = maildir:...`: Instructs Dovecot to store messages in the atomic, lockless **Maildir** format.
- `%d`: Replaced at runtime by the recipient's domain (`nusantara.id`).
- `%n`: Replaced at runtime by the recipient's username (`boaz`).
- `mail_uid = 5000` and `mail_gid = 5000`: Forces Dovecot processes to run under the `vmail` UID and GID when reading and writing mailboxes.

### Configure Master Sockets for Postfix Integration (/etc/dovecot/conf.d/10-master.conf)

Open `/etc/dovecot/conf.d/10-master.conf`:

```bash
sudo nano /etc/dovecot/conf.d/10-master.conf
```

Configure the `lmtp` and `auth` service sockets inside Postfix's chroot spool:

```conf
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

- `service lmtp`: Creates the UNIX domain socket where Postfix delivers messages to Dovecot.
- `service auth`: Creates the UNIX domain socket where Postfix verifies client credentials.
- `mode = 0660` and `user = postfix`: Ensures Postfix has read and write permissions to communicate with Dovecot's authentication daemon.

### Configure SSL/TLS Encryption (/etc/dovecot/conf.d/10-ssl.conf)

Open `/etc/dovecot/conf.d/10-ssl.conf`:

```bash
sudo nano /etc/dovecot/conf.d/10-ssl.conf
```

Configure certificates:

```conf
ssl = required
ssl_cert = </etc/ssl/nusantara-ca/certs/int-mail-fullchain.pem
ssl_key = </etc/ssl/nusantara-ca/private/int-mail.key
ssl_min_protocol = TLSv1.2
```

- `ssl = required`: Mandates TLS encryption for all IMAP connections before authentication.
- **File Inclusion Syntax Rule (`<`):** In Dovecot configurations, the leading `<` character is **mandatory**. It instructs Dovecot to read the certificate file contents from the filesystem. If omitted, Dovecot treats the path string as raw PEM data and crashes on startup!

### Configure LDAP Authentication Backend (/etc/dovecot/dovecot-ldap.conf.ext)

Open `/etc/dovecot/dovecot-ldap.conf.ext`:

```bash
sudo nano /etc/dovecot/dovecot-ldap.conf.ext
```

Put this configuration into the file:

```conf
hosts = 10.0.1.10
auth_bind = yes
base = ou=people,dc=nusantara,dc=id
scope = subtree
user_filter = (&(objectClass=posixAccount)(mail=%u))
pass_filter = (&(objectClass=posixAccount)(mail=%u))
```

- `hosts = 10.0.1.10`: Points to our OpenLDAP directory server.
- `auth_bind = yes`: Instructs Dovecot to authenticate users by attempting a direct LDAP bind with their submitted password, eliminating the need to store administrative credentials or cleartext hashes in Dovecot.
- `base = ou=people,dc=nusantara,dc=id`: The container searched for user accounts.
- `user_filter` and `pass_filter`: Matches users by their full email address (`mail=boaz@nusantara.id`).

Enable LDAP authentication in `/etc/dovecot/conf.d/10-auth.conf`:

```bash
sudo sed -i 's/#!include auth-ldap.conf.ext/!include auth-ldap.conf.ext/' /etc/dovecot/conf.d/10-auth.conf
```

---

## 6. Step 5: Validate, Start Services, and Verify Listening Sockets

Validate both service configurations before restarting daemons:

```bash
sudo postfix check
sudo dovecot -n > /dev/null
```

- `postfix check`: Audits Postfix configuration files, directory structures, and file permissions. Exits silently with code 0 if valid.
- `dovecot -n`: Parses Dovecot configurations and reports syntax errors.

Restart and enable both services:

```bash
sudo systemctl restart dovecot
sudo systemctl enable dovecot
sudo systemctl restart postfix
sudo systemctl enable postfix
```

Verify that all four required mail ports are actively listening:

```bash
sudo ss -lntup | grep -E ':(25|587|143|993)\b'
```

- Expected output shows:
  - Port 25 (`postfix`): Inter-server SMTP relay.
  - Port 587 (`postfix`): Authenticated Submission.
  - Port 143 (`dovecot`): IMAP with STARTTLS.
  - Port 993 (`dovecot`): Secure IMAPS.

---

## 7. Step 6: Test Mail Flow: SMTP Injection, LMTP Delivery, and IMAP Retrieval

### Step 6.1: Inject a Message via Local SMTP (Port 25)

Inject a test message to user `boaz@nusantara.id` using netcat:

```bash
printf "HELO test.nusantara.id\r\nMAIL FROM:<ops@nusantara.id>\r\nRCPT TO:<boaz@nusantara.id>\r\nDATA\r\nSubject: Production Deployment Test\r\n\r\nOperational email delivery confirmed.\r\n.\r\nQUIT\r\n" | nc 127.0.0.1 25
```

Observe the SMTP dialogue response codes:
- `220 int-mail.nusantara.id ESMTP Postfix`
- `250 2.1.0 Ok` (Sender accepted)
- `250 2.1.5 Ok` (Recipient accepted)
- `354 End data with <CR><LF>.<CR><LF>`
- `250 2.0.0 Ok: queued as ...` (Message queued for delivery)

### Step 6.2: Inspect Postfix Logs and Maildir Storage

Check the mail log to confirm delivery through Dovecot LMTP:

```bash
sudo tail -n 15 /var/log/mail.log
```

Look for the log confirmation:
```
postfix/lmtp[...]: ... to=<boaz@nusantara.id>, relay=int-mail.nusantara.id[private/dovecot-lmtp], status=sent (250 2.0.0 <boaz@nusantara.id> Saved)
```

Verify that the message was written into `boaz`'s Maildir on the filesystem:

```bash
sudo ls -la /var/mail/vhosts/nusantara.id/boaz/Maildir/new/
```

View the raw RFC 5322 message contents:

```bash
sudo cat /var/mail/vhosts/nusantara.id/boaz/Maildir/new/*
```

### Step 6.3: Retrieve Message via Secure IMAP (Port 993)

Test IMAP authentication and message retrieval over TLS:

```bash
openssl s_client -connect 127.0.0.1:993 -quiet
```

Once connected, run the standard IMAP commands:

```
a LOGIN boaz@nusantara.id UserPass2026!
b SELECT INBOX
c FETCH 1 BODY[]
d LOGOUT
```

- `a OK Logged in`: Proves Dovecot successfully verified credentials against OpenLDAP.
- `b SELECT INBOX`: Selects the primary mailbox.
- `c FETCH 1 BODY[]`: Fetches the entire message body delivered by Postfix via LMTP.

---

## 8. Step 7: Break It, Diagnose It, Fix It

### Failure Scenario 1: Postfix Logs "Connect to private/auth failed: Permission denied"

**The Injected Fault:**  
An administrator misconfigures `/etc/dovecot/conf.d/10-master.conf` and sets socket permissions to `mode = 0600` owned by `root`.

**The Observable Symptom:**  
When an external client attempts to authenticate on port 587, authentication fails and Postfix logs:
```
postfix/smtpd[...]: warning: SASL: Connect to private/auth failed: Permission denied
postfix/smtpd[...]: fatal: no SASL authentication mechanisms
```

**Diagnostic Procedure:**  
Inspect socket permissions in Postfix's chroot spool:

```bash
ls -l /var/spool/postfix/private/auth
```

If the socket displays `-rw------- 1 root root`, the unprivileged `postfix` process cannot read or write to it.

**The Fix:**  
Edit `/etc/dovecot/conf.d/10-master.conf` and ensure the socket is configured with:
```conf
service auth {
  unix_listener /var/spool/postfix/private/auth {
    mode = 0660
    user = postfix
    group = postfix
  }
}
```
Restart Dovecot with `sudo systemctl restart dovecot`.

---

### Failure Scenario 2: Dovecot Crashes with "Could not parse certificate"

**The Injected Fault:**  
An administrator writes `ssl_cert = /etc/ssl/...` in `/etc/dovecot/conf.d/10-ssl.conf` without the leading `<` character.

**The Observable Symptom:**  
Restarting Dovecot fails:
```
systemctl restart dovecot
Job for dovecot.service failed because the control process exited with error code.
```

`journalctl -u dovecot` reports:
```
dovecot[...]: ssl-params: Fatal: Could not parse certificate: There is no valid PEM data
```

**Diagnostic Procedure:**  
Dovecot's configuration parser interprets bare strings as raw inline certificate PEM data. The leading `<` tells Dovecot to read the certificate from the filesystem path.

**The Fix:**  
Add the leading `<` character:
```conf
ssl_cert = </etc/ssl/nusantara-ca/certs/int-mail-fullchain.pem
ssl_key = </etc/ssl/nusantara-ca/private/int-mail.key
```
Restart Dovecot.

---

### Failure Scenario 3: Open Relay Vulnerability (Relay Access Denied)

**The Injected Fault:**  
An administrator removes `reject_unauth_destination` from `smtpd_recipient_restrictions` in `/etc/postfix/main.cf`.

**The Observable Symptom:**  
External attackers on untrusted networks can send mail through our server to arbitrary internet domains (`gmail.com`, `yahoo.com`), causing our server to act as an open spam relay.

**Diagnostic Procedure:**  
Test sending mail to an external domain from an unauthorized IP without authentication:
```bash
printf "HELO evil.com\r\nMAIL FROM:<spammer@evil.com>\r\nRCPT TO:<victim@external.com>\r\nQUIT\r\n" | nc 10.0.1.10 25
```
If Postfix responds with `250 2.1.5 Ok`, the server is an open relay!

**The Fix:**  
Ensure `smtpd_recipient_restrictions` strictly terminates with `reject_unauth_destination`. Retest the unauthorized relay attempt and verify Postfix responds with:
```
554 5.7.1 <victim@external.com>: Relay access denied
```

---

## 9. Step 8: Practical Engineering Challenge

To prove mastery of enterprise mail infrastructure:

1. **Configure Postfix Virtual Aliases:**
   - In `/etc/postfix/main.cf`, add `virtual_alias_maps = hash:/etc/postfix/virtual_aliases`.
   - Create `/etc/postfix/virtual_aliases` with the mapping:
     ```
     admin@nusantara.id boaz@nusantara.id
     support@nusantara.id boaz@nusantara.id
     ```
   - Compile the database: `sudo postmap /etc/postfix/virtual_aliases`.
   - Reload Postfix: `sudo systemctl reload postfix`.
2. **Verification Criteria:**
   - Inject a message addressed to `admin@nusantara.id` via port 25.
   - Inspect `/var/log/mail.log` to confirm Postfix maps the alias and delivers to `boaz@nusantara.id` via LMTP.
   - Verify the message appears in `/var/mail/vhosts/nusantara.id/boaz/Maildir/new/`.
