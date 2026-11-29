# Milestone 11: Postfix Mail Transfer Agent (MTA) with LDAP & Dovecot LMTP

- **Target Host:** `int-mail.nusantara.id`
- **Primary Lab OS:** Debian 12 (Bookworm)
- **Domain:** `nusantara.id`
- **Prerequisite Milestones:** M01–M10 (Networking, DNS `MX`/`A` records, TLS PKI `mail.pem`, OpenLDAP directory `dc=nusantara,dc=id` with service account `uid=svc-mail,ou=services,dc=nusantara,dc=id` and `mail` group containing `boaz` and `budi`)

---

## A. Learning Objective

By the end of this milestone, you will engineer, secure, and validate a production-grade **Postfix Mail Transfer Agent (MTA)** on `int-mail.nusantara.id` for the `nusantara.id` domain. Specifically, you will:

1. Configure Postfix to accept mail for virtual domain `nusantara.id` without requiring local `/etc/passwd` UNIX accounts.
2. Integrate Postfix with OpenLDAP (`uid=svc-mail,ou=services,dc=nusantara,dc=id`) so only members of the `mail` group (`boaz`, `budi`) are recognized as valid virtual recipients.
3. Enable authenticated SMTP Submission on **port 587** (`submission`) with mandatory **STARTTLS** encryption using `mail.pem` and **Dovecot SASL** authentication.
4. Route inbound and locally submitted mail to virtual **Maildir** storage via **Dovecot LMTP** over a local UNIX domain socket.
5. Verify TLS negotiation, SMTP AUTH, and end-to-end delivery using `openssl s_client` and `swaks`.

---

## B. Prerequisites & Lab Context

Before starting, verify these dependencies from earlier milestones are operational:

| Component | Expected State on `nusantara.id` | Verification Command |
| :--- | :--- | :--- |
| **Hostname & FQDN** | `int-mail.nusantara.id` resolves to the mail server IP | `hostnamectl` and `hostname -f` |
| **DNS Records** | `A int-mail.nusantara.id` and `MX nusantara.id -> int-mail.nusantara.id` | `dig +short MX nusantara.id` |
| **TLS Certificate** | `mail.pem` (certificate + private key or cert/key pair) readable by root/mail daemons | `openssl x509 -in /etc/ssl/mail/mail.pem -noout -subject -dates` |
| **OpenLDAP Directory** | `dc=nusantara,dc=id` reachable; `uid=svc-mail,ou=services,dc=nusantara,dc=id` can bind; `cn=mail,ou=groups,dc=nusantara,dc=id` contains `boaz` and `budi` | `ldapwhoami -x -H ldap://ldap.nusantara.id -D "uid=svc-mail,ou=services,dc=nusantara,dc=id" -W` |

> [!NOTE]
> In this lab, `mail.pem` is placed at `/etc/ssl/mail/mail.pem` (containing the server certificate, any intermediate CA, and private key, or paired with `/etc/ssl/mail/mail.key`—Postfix supports pointing both `smtpd_tls_cert_file` and `smtpd_tls_key_file` to the same combined PEM file). Adjust the path if your PKI milestone placed `mail.pem` elsewhere.

---

## C. Core Concepts & Protocol Fundamentals

### 1. SMTP Roles: MSA vs. MTA vs. MDA
Modern email separates responsibilities across distinct protocols and ports:

- **MTA (Mail Transfer Agent) — Port 25 (SMTP):** Server-to-server mail relay. Receives mail from external domains for `nusantara.id` and relays outbound mail. Port 25 **must not** require authentication for inbound mail from external MTAs, and **must not** act as an open relay.
- **MSA (Mail Submission Agent) — Port 587 (Submission):** Client-to-server mail injection (e.g., Thunderbird, Roundcube). **Requires** TLS (`STARTTLS`) and authentication (`SMTP AUTH`) before accepting mail for relay.
- **MDA (Mail Delivery Agent) — LMTP (Local Mail Transfer Protocol):** Transfers accepted mail from Postfix into the user's mailbox store. Here, **Dovecot LMTP** acts as the MDA, writing messages into Maildir format and updating Dovecot indexes/quotas atomically.

### 2. Maildir vs. mbox
| Characteristic | `mbox` | `Maildir` |
| :--- | :--- | :--- |
| **Storage Structure** | Single flat file per folder | Directory tree (`cur/`, `new/`, `tmp/`) with one file per message |
| **Concurrency / Locking** | Requires file-level `flock`/`fcntl` locks; prone to corruption over NFS | Lock-free atomic delivery (`tmp/` $\rightarrow$ `new/` via `rename()`) |
| **Backup & Deletion** | Deleting one message rewrites the entire file | Incremental backups and `O(1)` message deletion |
| **Postfix / Dovecot Use** | Legacy | **Standard for virtual mailboxes** |

### 3. Virtual Domains vs. Local UNIX Domains
- **`mydestination` (Local):** Maps recipients to `/etc/passwd` system users. Poorly suited for multi-user/directory-backed mail servers.
- **`virtual_mailbox_domains` (Virtual):** Decouples email addresses (`boaz@nusantara.id`) from OS accounts. All virtual mailboxes share a single dedicated unprivileged system owner (`vmail:vmail`, UID/GID `5000`).

---

## D. Architecture & Data Flow

```mermaid
flowchart LR
    Client["MUA / Roundcube / swaks"] -->|"1. TCP :587 + STARTTLS + AUTH"| PostfixSMTPD["Postfix smtpd (MSA)"]
    PostfixSMTPD -->|"2. SASL Auth Check (private/auth)"| DovecotAuth["Dovecot Auth Daemon"]
    DovecotAuth -->|"3. LDAP Bind / Group Check"| LDAP["OpenLDAP (dc=nusantara,dc=id)"]
    PostfixSMTPD -->|"4. Queue & Recipient Lookup"| PostfixQMGR["Postfix cleanup / qmgr"]
    PostfixQMGR -->|"5. LDAP virtual_mailbox_maps"| LDAP
    PostfixQMGR -->|"6. LMTP unix:private/dovecot-lmtp"| DovecotLMTP["Dovecot LMTP (MDA)"]
    DovecotLMTP -->|"7. Atomic Write (vmail:5000)"| Maildir["/var/mail/vhosts/nusantara.id/{boaz,budi}/Maildir"]
```

### Postfix Modular Daemon Architecture
Postfix is not a monolithic binary; `master` supervises specialized, privilege-separated daemons:
- **`master`:** PID 1 of Postfix; spawns worker daemons on demand per `/etc/postfix/master.cf`.
- **`smtpd`:** Listens on TCP ports (25, 587), handles SMTP state machine, TLS, and SASL delegation.
- **`cleanup`:** Validates headers, rewrites addresses, and writes queue files to `incoming/`.
- **`qmgr`:** Queue manager; schedules delivery from `active/` and retries from `deferred/`.
- **`lmtp`:** Client daemon that speaks LMTP over `/var/spool/postfix/private/dovecot-lmtp` to hand messages to Dovecot.
- **`trivial-rewrite`:** Resolves address classes (`local`, `virtual`, `relay`, `default`).

---

## E. Dependencies & Package Inventory

| Package (Debian 12) | Purpose | Key Binaries / Libraries |
| :--- | :--- | :--- |
| `postfix` | Core MTA daemon suite (`master`, `qmgr`, `smtpd`, `lmtp`) | `/usr/sbin/postfix`, `/usr/sbin/postconf`, `/usr/sbin/postmap` |
| `postfix-ldap` | Dynamic shared library (`postfix-ldap.so`) for `ldap:` lookup tables | `/usr/lib/postfix/postfix-ldap.so` |
| `swaks` | Swiss Army Knife for SMTP — scripted TLS, AUTH, and header testing | `/usr/bin/swaks` |
| `openssl` | TLS handshake inspection and certificate verification | `/usr/bin/openssl` |
| `ldap-utils` | Direct LDAP query verification (`ldapsearch`, `ldapwhoami`) | `/usr/bin/ldapsearch` |
| `mailutils` (optional) | Local CLI mail inspection (`mailq` is provided by Postfix) | `/usr/bin/mail` |

---

## F. Filesystem Layout & Permissions

| Path | Owner : Group | Mode | Purpose |
| :--- | :--- | :--- | :--- |
| `/etc/postfix/main.cf` | `root:root` | `0644` | Global Postfix parameters |
| `/etc/postfix/master.cf` | `root:root` | `0644` | Daemon definitions (`smtp`, `submission`, `lmtp`) |
| `/etc/postfix/ldap-vmailbox.cf` | `root:postfix` | `0640` | LDAP lookup table containing `svc-mail` bind password (must NOT be world-readable) |
| `/etc/ssl/mail/mail.pem` | `root:ssl-cert` (or `root:root`) | `0640` | TLS certificate and private key (`master` reads as `root` before dropping privileges) |
| `/var/spool/postfix/` | `root:root` | `0755` | Postfix chroot and queue directories (`incoming`, `active`, `deferred`) |
| `/var/spool/postfix/private/auth` | `postfix:postfix` | `0660` | Dovecot SASL socket (created by Dovecot in M12) |
| `/var/spool/postfix/private/dovecot-lmtp` | `postfix:postfix` | `0660` | Dovecot LMTP socket (created by Dovecot in M12) |
| `/var/mail/vhosts/nusantara.id/` | `vmail:vmail` | `0770` | Virtual Maildir root (UID/GID `5000`) |

---

## G. Command Anatomy (Token-by-Token)

### 1. `postconf` — Inspect and Modify `main.cf` Safely
```bash
postconf -e "virtual_mailbox_domains = nusantara.id"
```
| Token | Role | Explanation |
| :--- | :--- | :--- |
| `postconf` | Binary | `/usr/sbin/postconf` — Postfix configuration utility |
| `-e` | Option (Edit) | Updates or appends the specified `parameter = value` in `/etc/postfix/main.cf` |
| `"virtual_mailbox_domains = nusantara.id"` | Argument | Key-value pair; quotes prevent shell word splitting |

Useful read-only flags: `postconf -n` (prints **only** non-default parameters in `main.cf`), `postconf -M` (prints `master.cf` services), `postconf -m` (lists supported lookup table types—confirm `ldap` appears!).

### 2. `postmap` — Test Lookup Tables Without Sending Mail
```bash
postmap -q boaz@nusantara.id ldap:/etc/postfix/ldap-vmailbox.cf
```
| Token | Role | Explanation |
| :--- | :--- | :--- |
| `postmap` | Binary | `/usr/sbin/postmap` — Postfix lookup table manager |
| `-q` | Option (Query) | Queries the specified map for an exact key and prints the result to `stdout` |
| `boaz@nusantara.id` | Search Key | Input email address passed as `%s` to the LDAP `query_filter` |
| `ldap:/etc/postfix/ldap-vmailbox.cf` | Map Spec | Driver (`ldap:`) + path to LDAP map definition |

**Exit Codes:** `0` = match found; `1` = not found (or error—check `stderr` / `mail.log`).

### 3. `swaks` — End-to-End Authenticated Submission Test
```bash
swaks --to budi@nusantara.id --from boaz@nusantara.id \
  --server int-mail.nusantara.id --port 587 --tls \
  --auth PLAIN --auth-user boaz --auth-password 'LabPassword'
```
| Token | Role | Explanation |
| :--- | :--- | :--- |
| `swaks` | Binary | `/usr/bin/swaks` — SMTP transaction tester |
| `--to budi@nusantara.id` | Envelope/Header | Sets `RCPT TO` and `To:` header |
| `--from boaz@nusantara.id` | Envelope/Header | Sets `MAIL FROM` and `From:` header |
| `--server int-mail.nusantara.id` | Target Host | Connects to the MSA host |
| `--port 587` | Target Port | Targets SMTP Submission (port 587) instead of port 25 |
| `--tls` | Security | Issues `STARTTLS` immediately after `EHLO` and upgrades to TLS |
| `--auth PLAIN` | SASL Mechanism | Authenticates using `AUTH PLAIN` over the encrypted channel |
| `--auth-user boaz` | Credential | Username passed to Dovecot SASL |
| `--auth-password '...'` | Credential | Password for `boaz` |

### 4. `openssl s_client` — Inspect STARTTLS Negotiation & Certificate
```bash
openssl s_client -connect int-mail.nusantara.id:587 -starttls smtp -servername int-mail.nusantara.id
```
| Token | Role | Explanation |
| :--- | :--- | :--- |
| `openssl s_client` | Subcommand | TLS diagnostic client |
| `-connect ...:587` | Target | TCP destination host and port |
| `-starttls smtp` | Protocol Upgrade | Sends `EHLO` + `STARTTLS` before initiating the TLS handshake |
| `-servername ...` | SNI | Sends Server Name Indication extension in ClientHello |

---

## H. Configuration Anatomy

### 1. Grammar & Syntax Rules
- **`/etc/postfix/main.cf`:** `parameter = value` pairs. Lines starting with `#` are comments. Lines starting with whitespace (spaces/tabs) are **continuation lines** of the previous parameter. Values may reference earlier parameters via `$parameter_name`.
- **`/etc/postfix/master.cf`:** Fixed 8-column table:
  `service  type  private  unpriv  chroot  wakeup  maxproc  command + args`
  Indented lines immediately following a service line pass `-o parameter=value` overrides to that daemon only.
- **`/etc/postfix/ldap-*.cf`:** `key = value` pairs consumed by `postfix-ldap`.

### 2. Scope & Precedence
1. **Command-line `-o` overrides in `master.cf`** override **`main.cf`** for that specific service (e.g., `submission` sets `smtpd_tls_security_level=encrypt` while port 25 uses `may`).
2. **`main.cf`** overrides **compiled-in Postfix defaults** (`postconf -d`).
3. **Reload Behavior:**
   - `postfix check`: Validates syntax and directory permissions without touching running daemons.
   - `systemctl reload postfix` (`postfix reload`): Signals `master` to re-read `main.cf` and `master.cf` gracefully. Active `smtpd` workers finish their current session; new connections get the new config.
   - `inet_interfaces` or `master.cf` port binding changes require `systemctl restart postfix`.

### 3. Core `/etc/postfix/main.cf` Directives
| Directive | Data Type | Lab Value | Purpose |
| :--- | :--- | :--- | :--- |
| `myhostname` | String (FQDN) | `int-mail.nusantara.id` | Server identity in SMTP banner and `HELO` |
| `mydomain` | String | `nusantara.id` | Default domain name |
| `myorigin` | String | `$mydomain` | Domain appended to unqualified local addresses |
| `mydestination` | List | `localhost` | Local UNIX domains (do **not** include `nusantara.id` here when using `virtual_mailbox_domains`!) |
| `virtual_mailbox_domains` | List / Map | `nusantara.id` | Domains delivered via `virtual_transport` |
| `virtual_mailbox_maps` | Lookup Table | `ldap:/etc/postfix/ldap-vmailbox.cf` | Verifies recipient exists and belongs to `mail` group |
| `virtual_transport` | Transport | `lmtp:unix:private/dovecot-lmtp` | Hands virtual mail to Dovecot LMTP |
| `smtpd_tls_cert_file` | Path | `/etc/ssl/mail/mail.pem` | Server certificate chain |
| `smtpd_tls_key_file` | Path | `/etc/ssl/mail/mail.pem` | Private key (same file if `mail.pem` is combined) |
| `smtpd_tls_security_level` | Enum | `may` | Opportunistic TLS on port 25; overridden to `encrypt` on 587 |
| `smtpd_sasl_type` | Enum | `dovecot` | Delegates SASL verification to Dovecot |
| `smtpd_sasl_path` | Socket Path | `private/auth` | Relative to `/var/spool/postfix/` |
| `smtpd_recipient_restrictions` | List | `permit_sasl_authenticated, permit_mynetworks, reject_unauth_destination` | Prevents open relay |

---

## I. Guided Implementation

### Lesson 1: Install Packages & Create `vmail` System Identity
```bash
sudo apt-get update
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y postfix postfix-ldap swaks openssl ldap-utils
```
Verify `ldap` map support is loaded:
```bash
postconf -m | grep -w ldap
```
Create the dedicated unprivileged virtual mail owner (`vmail`, UID/GID `5000`) and Maildir root:
```bash
sudo groupadd -g 5000 vmail
sudo useradd -g vmail -u 5000 -d /var/mail/vhosts -m -s /usr/sbin/nologin vmail
sudo mkdir -p /var/mail/vhosts/nusantara.id
sudo chown -R vmail:vmail /var/mail/vhosts
sudo chmod 0770 /var/mail/vhosts /var/mail/vhosts/nusantara.id
```

### Lesson 2: Configure LDAP Virtual Mailbox Map (`/etc/postfix/ldap-vmailbox.cf`)
Create `/etc/postfix/ldap-vmailbox.cf` so Postfix binds as `uid=svc-mail,ou=services,dc=nusantara,dc=id` and only matches users who have a `mail` attribute **and** belong to `cn=mail,ou=groups,dc=nusantara,dc=id`:
```ini
server_host = ldap://ldap.nusantara.id
search_base = ou=users,dc=nusantara,dc=id
version = 3
bind = yes
bind_dn = uid=svc-mail,ou=services,dc=nusantara,dc=id
bind_pw = REPLACE_WITH_SVC_MAIL_PASSWORD
query_filter = (&(objectClass=inetOrgPerson)(mail=%s)(memberOf=cn=mail,ou=groups,dc=nusantara,dc=id))
result_attribute = uid
result_format = %s/Maildir/
```
> [!IMPORTANT]
> If your OpenLDAP server uses `posixGroup` (`memberUid`) instead of `groupOfNames` with the `memberOf` overlay, adjust `query_filter` or enforce group membership in Dovecot `passdb`/`userdb` (M12) while matching `(&(objectClass=inetOrgPerson)(mail=%s))` here. Always test with `postmap -q`!

Lock down permissions because `bind_pw` is in plaintext:
```bash
sudo chown root:postfix /etc/postfix/ldap-vmailbox.cf
sudo chmod 0640 /etc/postfix/ldap-vmailbox.cf
```
Test immediately:
```bash
sudo postmap -q boaz@nusantara.id ldap:/etc/postfix/ldap-vmailbox.cf
# Expected output: boaz/Maildir/
sudo postmap -q budi@nusantara.id ldap:/etc/postfix/ldap-vmailbox.cf
# Expected output: budi/Maildir/
sudo postmap -q nonexistent@nusantara.id ldap:/etc/postfix/ldap-vmailbox.cf
# Expected: no output, exit code 1
```

### Lesson 3: Configure `/etc/postfix/main.cf`
Apply core identity, virtual domain, TLS, and Dovecot SASL/LMTP settings:
```bash
sudo postconf -e "myhostname = int-mail.nusantara.id"
sudo postconf -e "mydomain = nusantara.id"
sudo postconf -e "myorigin = \$mydomain"
sudo postconf -e "mydestination = localhost"
sudo postconf -e "inet_interfaces = all"
sudo postconf -e "inet_protocols = ipv4"

# Virtual mailbox domain & LMTP delivery
sudo postconf -e "virtual_mailbox_domains = nusantara.id"
sudo postconf -e "virtual_mailbox_maps = ldap:/etc/postfix/ldap-vmailbox.cf"
sudo postconf -e "virtual_transport = lmtp:unix:private/dovecot-lmtp"

# TLS configuration using mail.pem
sudo postconf -e "smtpd_tls_cert_file = /etc/ssl/mail/mail.pem"
sudo postconf -e "smtpd_tls_key_file = /etc/ssl/mail/mail.pem"
sudo postconf -e "smtpd_tls_security_level = may"
sudo postconf -e "smtpd_tls_protocols = >=TLSv1.2"
sudo postconf -e "smtp_tls_security_level = may"

# Dovecot SASL & anti-relay restrictions
sudo postconf -e "smtpd_sasl_type = dovecot"
sudo postconf -e "smtpd_sasl_path = private/auth"
sudo postconf -e "smtpd_sasl_auth_enable = yes"
sudo postconf -e "smtpd_sasl_security_options = noanonymous"
sudo postconf -e "smtpd_recipient_restrictions = permit_sasl_authenticated, permit_mynetworks, reject_unauth_destination"
```

### Lesson 4: Enable Authenticated Submission (Port 587) in `/etc/postfix/master.cf`
Uncomment or add the `submission` service block in `/etc/postfix/master.cf`:
```text
submission inet n       -       y       -       -       smtpd
  -o syslog_name=postfix/submission
  -o smtpd_tls_security_level=encrypt
  -o smtpd_sasl_auth_enable=yes
  -o smtpd_tls_auth_only=yes
  -o smtpd_reject_unlisted_recipient=no
  -o smtpd_recipient_restrictions=permit_sasl_authenticated,reject
  -o milter_macro_daemon_name=ORIGINATING
```
Validate and reload:
```bash
sudo postfix check
sudo systemctl enable --now postfix
sudo systemctl restart postfix
```

---

## J. Verification & Validation

1. **Listening Sockets:** Confirm ports 25 and 587 are bound by `master`:
   ```bash
   ss -tlpn | grep -E ':25|:587'
   ```
2. **Configuration Audit:**
   ```bash
   postconf -n
   ```
3. **STARTTLS Handshake on Port 587:**
   ```bash
   openssl s_client -connect int-mail.nusantara.id:587 -starttls smtp -servername int-mail.nusantara.id </dev/null
   ```
   Verify `Verify return code: 0 (ok)` (if CA is trusted) and `250 STARTTLS` / `250 AUTH PLAIN LOGIN` after TLS upgrade.
4. **Authenticated Submission & Delivery Test (after M12 Dovecot SASL/LMTP is running):**
   ```bash
   swaks --to budi@nusantara.id --from boaz@nusantara.id \
     --server int-mail.nusantara.id --port 587 --tls \
     --auth PLAIN --auth-user boaz --auth-password 'USER_PASSWORD' \
     --header "Subject: LKS M11 Postfix Test" --body "Postfix -> Dovecot LMTP OK"
   ```
5. **Queue & Log Inspection:**
   ```bash
   mailq
   journalctl -u postfix -n 30 --no-pager
   ```

---

## K. Failure Injection

Perform these controlled fault injections to observe how Postfix fails and logs errors:

1. **Fault 1 — Broken LDAP Bind Credential:**
   Temporarily change `bind_pw` in `/etc/postfix/ldap-vmailbox.cf` to `wrongpass`. Run `postmap -q boaz@nusantara.id ldap:/etc/postfix/ldap-vmailbox.cf` and inspect `journalctl -u postfix`. Observe `dict_ldap_connect: Unable to bind to server ... Invalid credentials (49)`. Restore `bind_pw`.
2. **Fault 2 — Missing `mail.pem` Readability / Path Typo:**
   Set `smtpd_tls_cert_file = /etc/ssl/mail/nonexistent.pem` and reload Postfix. Connect via `swaks --port 587 --tls`. Observe `warning: cannot get RSA certificate` and `454 4.7.0 TLS not available due to local problem` on port 587 (because `smtpd_tls_security_level=encrypt` refuses plaintext fallback). Restore the path.
3. **Fault 3 — Domain Listed in Both `mydestination` and `virtual_mailbox_domains`:**
   Add `nusantara.id` to `mydestination` and reload. Observe Postfix warning: `do not list domain nusantara.id in BOTH mydestination and virtual_mailbox_domains` and failed local delivery (`unknown user: "budi"`). Restore `mydestination = localhost`.

---

## L. Troubleshooting

### Structured 10-Step Engineering Diagnostic Method
1. **Define Symptom:** Submission refused, relay denied (`554 5.7.1`), TLS failure (`454 4.7.0`), or mail stuck in `deferred`.
2. **Check Service State:** `systemctl status postfix` and `postfix check`.
3. **Check Listening Sockets:** `ss -tlpn | grep -E ':25|:587'`.
4. **Inspect Logs:** `journalctl -u postfix -n 50 --no-pager` (or `/var/log/mail.log` if `rsyslog` is installed).
5. **Check Mail Queue:** `postqueue -p` (`mailq`) for deferred reasons.
6. **Verify Config Effective Values:** `postconf -n` and `postconf -M submission/inet`.
7. **Test Lookup Tables:** `postmap -q boaz@nusantara.id ldap:/etc/postfix/ldap-vmailbox.cf`.
8. **Test TLS Independently:** `openssl s_client -connect int-mail.nusantara.id:587 -starttls smtp`.
9. **Test Socket IPC:** Verify `/var/spool/postfix/private/auth` and `private/dovecot-lmtp` exist and are `postfix:postfix` `0660`.
10. **Verify DNS & Firewall:** `dig +short MX nusantara.id` and `nft list ruleset` / `ufw status`.

### Common Failure Modes
| Error Message | Root Cause | Resolution |
| :--- | :--- | :--- |
| `554 5.7.1 <user@ext>: Relay access denied` | Client did not authenticate on port 587 or `permit_sasl_authenticated` missing | Use port 587 with `--tls --auth`; check `smtpd_recipient_restrictions` |
| `warning: SASL: Connect to private/auth failed: No such file or directory` | Dovecot not yet configured or socket path mismatch | Complete M12 Dovecot `service auth` listener at `/var/spool/postfix/private/auth` |
| `status=deferred (connect to ...[private/dovecot-lmtp]: No such file)` | Dovecot LMTP listener missing | Complete M12 Dovecot `service lmtp` listener |
| `User unknown in virtual mailbox table` | Recipient not in `ldap-vmailbox.cf` or not in `mail` group | Verify `postmap -q` and LDAP group membership |

---

## M. Knowledge Check

1. *(Level 1 — Recall)* Which TCP port is dedicated to authenticated Mail Submission (MSA), and why should port 25 not enforce `smtpd_tls_security_level = encrypt`?
2. *(Level 2 — Comprehension)* Why must `nusantara.id` appear in `virtual_mailbox_domains` and **never** in `mydestination` at the same time?
3. *(Level 3 — Application)* Write the exact `postmap` command to verify whether `budi@nusantara.id` resolves to a Maildir path via `/etc/postfix/ldap-vmailbox.cf`.
4. *(Level 4 — Analysis)* A client connects to port 587 and immediately receives `454 4.7.0 TLS not available due to local problem`. Which Postfix parameters and file permissions do you inspect first?
5. *(Level 5 — Synthesis)* Explain the full handoff chain when `boaz@nusantara.id` sends an email to `budi@nusantara.id` via port 587, naming every daemon (`smtpd`, Dovecot `auth`, `cleanup`, `qmgr`, `lmtp`, Dovecot `lmtp`) and IPC mechanism involved.

---

## N. Practical Challenge

Configure a **non-`mail` group user** in OpenLDAP (or test with a user outside `cn=mail,ou=groups,dc=nusantara,dc=id`) and prove that:
1. `postmap -q <non_mail_user>@nusantara.id ldap:/etc/postfix/ldap-vmailbox.cf` returns **exit code 1** (rejected).
2. Attempting to send mail **to** that user via `swaks` is rejected during `RCPT TO` with `550 5.1.1 User unknown in virtual mailbox table`.
3. Sending mail from `boaz@nusantara.id` to `budi@nusantara.id` over port 587 with TLS + AUTH succeeds and queues cleanly for Dovecot LMTP.

---

## O. Acceptance Criteria

- [ ] `postconf -n` shows `virtual_mailbox_domains = nusantara.id`, `virtual_transport = lmtp:unix:private/dovecot-lmtp`, and `smtpd_sasl_type = dovecot`.
- [ ] `postfix check` exits with status `0` and zero warnings.
- [ ] `ss -tlpn` confirms Postfix is listening on `:25` and `:587`.
- [ ] `/etc/postfix/ldap-vmailbox.cf` has mode `0640` (`root:postfix`) and `postmap -q` resolves `boaz@nusantara.id` and `budi@nusantara.id`.
- [ ] `openssl s_client -connect int-mail.nusantara.id:587 -starttls smtp` completes a TLSv1.2+ handshake using `mail.pem`.
- [ ] `swaks` authenticated submission on port 587 succeeds (verified end-to-end once M12 Dovecot SASL/LMTP is active).

---

## P. Further Reading

- **RFC 5321:** *Simple Mail Transfer Protocol (SMTP)* — [https://datatracker.ietf.org/doc/html/rfc5321](https://datatracker.ietf.org/doc/html/rfc5321)
- **RFC 6409:** *Message Submission for Mail (Port 587)* — [https://datatracker.ietf.org/doc/html/rfc6409](https://datatracker.ietf.org/doc/html/rfc6409)
- **RFC 3207:** *SMTP Service Extension for Secure SMTP over Transport Layer Security (STARTTLS)* — [https://datatracker.ietf.org/doc/html/rfc3207](https://datatracker.ietf.org/doc/html/rfc3207)
- **RFC 2033:** *Local Mail Transfer Protocol (LMTP)* — [https://datatracker.ietf.org/doc/html/rfc2033](https://datatracker.ietf.org/doc/html/rfc2033)
- **Postfix Official Documentation:** `postconf(5)`, `master(5)`, `ldap_table(5)`, `VIRTUAL_README` — [https://www.postfix.org/documentation.html](https://www.postfix.org/documentation.html)
- **Debian 12 Man Pages:** `man 5 postconf`, `man 8 master`, `man 1 postmap`, `man 1 swaks`
