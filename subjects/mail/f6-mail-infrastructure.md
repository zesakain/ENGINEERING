# F6: Electronic Mail Infrastructure (Postfix, Dovecot, Roundcube, and Mail Authentication)

> **Domain**: F — Identity, Mail, and Web Infrastructure  
> **Module**: F6  
> **Status**: Complete  
> **Prerequisites**: B2 (DNS & Name Resolution), C1 (Systemd), D1 (TLS/PKI), F5 (LDAP & Identity)

---

## 1. Introduction and Problem Definition

### 1.1 What Is Electronic Mail Infrastructure?
Electronic mail is an asynchronous, store-and-forward distributed messaging system built on open Internet standards. Unlike synchronous HTTP request-response APIs, email decouples sender availability from recipient availability using intermediate relays, persistent disk queues, and standardized retrieval protocols.

### 1.2 The Problem Solved
Delivering messages reliably across untrusted, intermittently connected administrative domains requires solving four distinct problems:
1. **Store-and-forward routing**: Handling transient network or destination outages via exponential-backoff retry queues.
2. **Role separation**: Distinguishing end-user submission (authenticated), inter-domain server relay (unauthenticated, port 25), local delivery, and mailbox retrieval.
3. **Abuse & spoofing prevention**: Because basic SMTP has no built-in sender authentication, modern mail infrastructure requires cryptographic and DNS-backed verification (SPF, DKIM, DMARC) plus content filtering.
4. **Multi-domain multi-user storage**: Hosting thousands of virtual domains and users without creating OS-level `/etc/passwd` accounts for every mailbox.

---

## 2. History and Terminology

### 2.1 Evolution
- **1971–1982**: Early ARPANET mail evolved into **RFC 821** (SMTP) and **RFC 822** (message format).
- **1980s–1990s**: Monolithic **Sendmail** dominated Unix; security vulnerabilities and complex `sendmail.cf` macro syntax motivated modular replacements (**qmail**, **Exim**, **Postfix** by Wietse Venema in 1998).
- **1990s–2000s**: **POP3** (RFC 1939) gave way to **IMAP4rev1** (RFC 3501) and **IMAP4rev2** (RFC 9051) for server-side mailbox synchronization.
- **2000s–Present**: **ESMTP** (RFC 5321), **Submission** port 587 (RFC 6409), **STARTTLS**, **SPF** (RFC 7208), **DKIM** (RFC 6376), **DMARC** (RFC 7489), and **Rspamd** milter pipelines.

### 2.2 Canonical Vocabulary
| Acronym / Term | Expansion & Role |
| :--- | :--- |
| **MUA** | **Mail User Agent**: Client software (Thunderbird, Roundcube, Apple Mail) that composes and reads mail. |
| **MSA** | **Mail Submission Agent**: Accepts authenticated mail from MUAs on port **587** (STARTTLS) or **465** (SMTPS). |
| **MTA** | **Mail Transfer Agent**: Routes and relays mail between domains over port **25** (Postfix, Exim, Sendmail). |
| **MDA / LDA** | **Mail / Local Delivery Agent**: Writes accepted mail into the user's mailbox store (Dovecot `lmtp` or `dovecot-lda`). |
| **SMTP / ESMTP** | **Simple / Extended Mail Transfer Protocol** (RFC 5321). |
| **LMTP** | **Local Mail Transfer Protocol** (RFC 2033): SMTP variant for local MTA-to-MDA handoff without queuing. |
| **Envelope vs. Headers** | **Envelope** (`MAIL FROM` / `RCPT TO` in SMTP) controls routing/bounces; **Headers** (`From:`, `To:`, `Subject:` in RFC 5322) are displayed to the user. |
| **Milter** | **Mail Filter**: Protocol allowing external daemons (Rspamd, OpenDKIM) to inspect/modify/reject mail in-flight during `smtpd`. |

---

## 3. Fundamentals

### 3.1 End-to-End Mail Flow Architecture
```mermaid
flowchart LR
    MUA1["Sender MUA<br/>(Thunderbird / Roundcube)"]
    MSA["Sender MSA/MTA<br/>(Postfix :587 / :465)"]
    MTA2["Recipient MTA<br/>(Postfix :25)"]
    Milter["Rspamd / ClamAV<br/>(Milter)"]
    MDA["Recipient MDA<br/>(Dovecot LMTP)"]
    Store["Maildir Storage<br/>(/var/mail/vhosts/...)"]
    MUA2["Recipient MUA<br/>(IMAP :993 / Webmail)"]

    MUA1 -->|"ESMTP AUTH + TLS"| MSA
    MSA -->|"DNS MX Lookup + SMTP :25"| MTA2
    MTA2 <-->|"Milter Check / DKIM"| Milter
    MTA2 -->|"LMTP (Unix socket)"| MDA
    MDA --> Store
    Store -->|"IMAPS :993"| MUA2
```

### 3.2 Ports & Protocol Separation
| Port | Protocol | Purpose | Authentication & TLS |
| :--- | :--- | :--- | :--- |
| **25** | SMTP | Server-to-server relay (MX) | Unauthenticated; **opportunistic STARTTLS** |
| **587** | Submission | MUA-to-MSA outgoing mail | Mandatory **STARTTLS** + **SMTP AUTH** |
| **465** | SMTPS | Implicit-TLS Submission (RFC 8314) | Mandatory **TLS** from byte 0 + **SMTP AUTH** |
| **143** | IMAP | Mailbox retrieval/sync | STARTTLS required before `LOGIN` |
| **993** | IMAPS | Implicit-TLS IMAP | Mandatory **TLS** from byte 0 |
| **110 / 995** | POP3 / POP3S | Legacy download-and-delete retrieval | STARTTLS / Implicit TLS |

### 3.3 DNS Records for Mail
1. **MX (`Mail Exchanger`)**: Points domain (`example.org`) to MTA hostname (`10 mail.example.org.`). Never point MX to a CNAME or IP address.
2. **A / AAAA**: Resolves `mail.example.org` to its IPv4/IPv6 address.
3. **PTR (Reverse DNS)**: Maps the MTA's outbound IP back to `mail.example.org.` (FCrDNS — Forward-Confirmed Reverse DNS). Receiving MTAs reject or spam-score mail lacking matching PTR/A records.
4. **SPF (`TXT` on domain)**: Lists authorized sending IPs/hosts (`v=spf1 mx ip4:203.0.113.10 -all`).
5. **DKIM (`TXT` on `<selector>._domainkey.example.org`)**: Publishes the RSA/Ed25519 public key used to verify `DKIM-Signature` headers.
6. **DMARC (`TXT` on `_dmarc.example.org`)**: Specifies policy (`p=none|quarantine|reject`) and alignment rules between RFC 5322 `From:` domain and SPF/DKIM domains.

### 3.4 Mailbox Storage: `Maildir` vs. `mbox`
| Feature | `mbox` | `Maildir` |
| :--- | :--- | :--- |
| Layout | Single concatenated file per folder | Directory tree (`cur/`, `new/`, `tmp/`), **one file per message** |
| Concurrency & Locking | Requires `flock`/`fcntl`/dotlock; prone to corruption on NFS | **Lockless atomic delivery** (`tmp/` → `new/` via `rename(2)`) |
| Deletion / Backup | Rewrites entire multi-GB file; incremental backups inefficient | `unlink(2)` single file; fast incremental backups |
| Production Choice | Legacy only | **Standard** (or Dovecot `mdbox` / `sdbox` for high IOPS) |

### 3.5 Role of Databases (PostgreSQL / MariaDB / SQLite)
> **Architectural Clarification**: **SQLite (and any RDBMS) is NOT universally required for a mail server.**
- **Postfix + Dovecot** can operate entirely with **LDAP** (`ldap:` lookup tables + `auth-ldap.conf.ext`) or static **hash/CDB/LMDB** files—zero SQL database required.
- **When an RDBMS IS used**:
  1. **Virtual user/domain lookups** (as an *alternative* to LDAP): `postfix-pgsql` / `postfix-mysql` and Dovecot `sql` passdb/userdb.
  2. **Roundcube Webmail**: Roundcube is a stateful PHP web MUA that *requires* an RDBMS (**PostgreSQL**, **MariaDB/MySQL**, or **SQLite** for single-node/small setups) to store webmail user preferences, address books, and session state.
  3. **Rspamd**: Uses **Redis** (in-memory key-value store) for Bayes tokens, greylisting, and rate limits—not SQLite/PostgreSQL.

---

## 4. Architecture

### 4.1 Postfix Modular Architecture
Postfix follows a **privilege-separated multi-process** architecture orchestrated by `master(8)`:
- **`smtpd(8)`**: Network-facing SMTP server (chrooted/unprivileged `postfix` user). Validates syntax, TLS, SASL (delegated to Dovecot), and milters.
- **`cleanup(8)`**: Canonicalizes addresses, adds missing headers, runs `header_checks`/`body_checks`, and writes the queue file to `incoming/`.
- **`qmgr(8)`**: Queue manager (heart of Postfix). Schedules delivery from `incoming/` and `active/` to delivery agents, moving transient failures to `deferred/`.
- **`trivial-rewrite(8)`**: Resolves addresses into `(transport, nexthop, recipient)` triples (e.g., `local`, `virtual`, `lmtp`, `smtp`).
- **Delivery Agents**: `smtp(8)` (outbound remote), `lmtp(8)` (local Dovecot handoff), `local(8)` (Unix `/var/mail`), `virtual(8)`, `pipe(8)`.

### 4.2 Dovecot Architecture
Dovecot uses a **multi-process privilege-isolated** design controlled by `dovecot` master:
- **`auth`**: Handles `passdb` (authentication against LDAP/SQL/PAM) and `userdb` (UID/GID, home, quota lookup), and exposes a SASL socket (`/var/spool/postfix/private/auth`) to Postfix.
- **`imap-login` / `pop3-login`**: Pre-login sandboxes handling TLS termination before handing the authenticated socket to `imap` running under the user's UID/GID (`vmail`).
- **`lmtp`**: Receives mail from Postfix over `/var/spool/postfix/private/dovecot-lmtp`, executes **Sieve** filtering scripts, and writes atomically to `Maildir`.

### 4.3 Roundcube Webmail Architecture
Roundcube runs under Nginx + PHP-FPM (or Apache). It does **not** read `/var/mail` directly; it acts as a standard MUA speaking **IMAP** (port 143/993) to Dovecot and **SMTP Submission** (port 587) to Postfix, while persisting UI state/contacts in PostgreSQL/MariaDB (or SQLite).

---

## 5. Internal Mechanisms

### 5.1 SMTP Transaction Lifecycle (RFC 5321)
```text
S: 220 mail.example.org ESMTP Postfix
C: EHLO client.example.net
S: 250-mail.example.org
S: 250-STARTTLS
S: 250-SIZE 52428800
C: STARTTLS
S: 220 2.0.0 Ready to start TLS
[TLS Handshake]
C: EHLO client.example.net
S: 250-AUTH PLAIN LOGIN
C: AUTH PLAIN <base64(\0user\0pass)>
S: 235 2.7.0 Authentication successful
C: MAIL FROM:<alice@example.org>
S: 250 2.1.5 Ok
C: RCPT TO:<bob@example.com>
S: 250 2.1.5 Ok
C: DATA
S: 354 End data with <CR><LF>.<CR><LF>
C: From: Alice <alice@example.org>
C: To: Bob <bob@example.com>
C: Subject: Test
C: 
C: Hello Bob.
C: .
S: 250 2.0.0 Ok: queued as 4X9abc123z
C: QUIT
S: 221 2.0.0 Bye
```

### 5.2 Postfix Queue Directories (`/var/spool/postfix/`)
- `maildrop/`: Local `sendmail(1)` submissions before `pickup` reads them.
- `incoming/`: Newly arrived mail from `smtpd`/`pickup` awaiting `qmgr`.
- `active/`: Messages currently being delivered by `smtp`/`lmtp`.
- `deferred/`: Messages experiencing temporary `4xx` failures (retried with exponential backoff up to `maximal_queue_lifetime`, default `5d`).
- `hold/`: Quarantined messages paused by `postsuper -h`.
- `corrupt/`: Damaged queue files.

### 5.3 Virtual Domains, Virtual Users, and LDAP Integration
- **Virtual Mailbox Domains (`virtual_mailbox_domains`)**: Domains served without local `/etc/passwd` entries.
- **Postfix + LDAP**: Uses `ldap:/etc/postfix/ldap-users.cf` in `virtual_mailbox_maps` and `virtual_alias_maps` to validate recipients during `RCPT TO` (preventing backscatter) and map aliases.
- **Dovecot + LDAP**: `passdb { driver = ldap }` verifies user credentials (via bind or password attribute), and `userdb { driver = ldap }` returns `mail`, `home`, `uid=vmail`, `gid=vmail`, and `quota_rule`.

### 5.4 SPF, DKIM, and DMARC Mechanics
- **SPF (RFC 7208)**: Evaluates the **envelope** `MAIL FROM` (and `EHLO`) against the sending IP. Fails on simple forwarding unless SRS (Sender Rewriting Scheme) is used.
- **DKIM (RFC 6376)**: Postfix/Rspamd signs selected headers + body hash with a private key, inserting `DKIM-Signature: v=1; a=rsa-sha256; d=example.org; s=s2026; ...`. Survives forwarding if headers/body aren't altered.
- **DMARC (RFC 7489)**: Requires **alignment**—either SPF or DKIM must pass *and* its authenticated domain must match (relaxed or strict) the RFC 5322 `From:` header domain.

---

## 6. Dependencies

| Dependency | Purpose | Failure Impact |
| :--- | :--- | :--- |
| **DNS (Recursive + Authoritative)** | MX lookups, PTR checks, SPF/DKIM/DMARC validation | Outbound mail stalls in `deferred/`; inbound spam filtering fails |
| **TLS Certificates (Let's Encrypt / Internal CA)** | STARTTLS, SMTPS (465), IMAPS (993) | MUAs refuse login; peer MTAs downgrade or reject |
| **OpenLDAP / SQL** | Virtual user/domain/alias resolution | `User unknown in virtual mailbox table (550 5.1.1)` |
| **Redis (for Rspamd)** | Bayes classifier, greylisting, ratelimits | Rspamd degrades or tempfails (`451`) |
| **NTP / Chrony** | Accurate `Date:` headers, DKIM timestamp validity, TLS cert validity | DKIM signatures rejected as expired/future |

---

## 7. Command-Line Interface

### 7.1 `postconf` (13-Dimension Analysis)
1. **Binary identity**: `/usr/sbin/postconf`; package `postfix`; Postfix suite.
2. **Purpose & problem solved**: Inspects, validates, and safely edits Postfix `main.cf` and `master.cf` parameters without manual text-parsing bugs.
3. **Syntax grammar**: `postconf [options] [parameter ...]`
4. **Options & modifiers**:
   - `-n`: Show only parameters explicitly set in `main.cf` (non-default).
   - `-d`: Show compiled-in default values.
   - `-e "key = value"`: Edit/add parameter in `main.cf`.
   - `-M`: Display `master.cf` services.
   - `-P`: Display `master.cf` `-o` service overrides.
   - `-m`: List supported lookup table types (`ldap`, `hash`, `lmdb`, `pgsql`, `mysql`).
5. **Input**: Reads `/etc/postfix/main.cf` and `/etc/postfix/master.cf`.
6. **Output**: `stdout` key-value lines; `stderr` warns on unused or unknown parameters.
7. **Side effects**: Read-only unless `-e`, `-X`, or `-M` mutation flags are passed.
8. **Permissions**: Any user can read; `root` required for `-e` edits.
9. **Exit status**: `0` on success; non-zero on syntax/file error.
10. **Verification**: `postfix check` + `postconf -n`.
11. **Error diagnosis**: `postconf: warning: /etc/postfix/main.cf: unused parameter` → typo in directive name.
12. **Discovery**: `man 1 postconf`, `man 5 postconf`.
13. **Distribution notes**: Identical across Debian and RHEL; `postconf -m` reveals whether `postfix-ldap` / `postfix-pgsql` plugins are installed.

### 7.2 `postqueue` (13-Dimension Analysis)
1. **Binary identity**: `/usr/sbin/postqueue`; package `postfix`.
2. **Purpose & problem solved**: Unprivileged user/admin interface to inspect and flush the Postfix mail queue (complemented by `postsuper` for queue deletion/holding).
3. **Syntax grammar**: `postqueue [-p | -j | -f | -i queue_id | -s site]`
4. **Options & modifiers**:
   - `-p`: Print queue summary (traditional `mailq` format).
   - `-j`: Output queue entries as newline-delimited **JSON** (machine-readable).
   - `-f`: Flush the entire deferred queue (trigger immediate delivery retry).
   - `-s <domain>`: Flush queue for a specific destination domain.
5. **Input**: Communicates with `qmgr`/`showq` via `/var/spool/postfix/public/showq` and `qmgr` sockets.
6. **Output**: Queue ID, size, arrival time, sender, recipient, and deferral reason.
7. **Side effects**: `-f` triggers `qmgr` to schedule `deferred` messages immediately.
8. **Permissions**: Any user (or `postdrop` group) for `-p`; `root` or authorized users for `-f`.
9. **Exit status**: `0` on success; `69`/`75` on daemon communication failure.
10. **Verification**: `postqueue -p` shows `Mail queue is empty` when drained.
11. **Error diagnosis**: `postqueue: warning: Mail system is down` → `postfix` service is stopped.
12. **Discovery**: `man 1 postqueue`, `man 1 postsuper`.
13. **Distribution notes**: Consistent across Debian and RHEL.

### 7.3 `doveadm` (13-Dimension Analysis)
1. **Binary identity**: `/usr/bin/doveadm`; package `dovecot-core` (Debian) / `dovecot` (RHEL).
2. **Purpose & problem solved**: Unified administration CLI for Dovecot: inspecting auth/userdb lookups, searching/expunging mailboxes, testing Sieve, and reloading/monitoring services.
3. **Syntax grammar**: `doveadm [global-opts] <command> [cmd-opts] [args]`
4. **Options & modifiers**:
   - `doveadm auth test <user> [pass]`: Verify `passdb` authentication.
   - `doveadm user <user>`: Query `userdb` attributes (`home`, `mail`, `uid`, `gid`).
   - `doveadm mailbox status -u <user> all INBOX`: Inspect message counts and UIDs.
   - `doveadm log errors`: Print recent Dovecot errors.
   - `doveadm reload`: Reload configuration gracefully.
   - `doveadm -f json ...`: Format output as JSON.
5. **Input**: Reads `/etc/dovecot/dovecot.conf` and communicates with `auth`/`anvil` sockets.
6. **Output**: `stdout` tables/JSON; `stderr` diagnostic errors.
7. **Side effects**: `auth test` and `user` are read-only; `expunge`, `move`, `force-resync` mutate mailboxes.
8. **Permissions**: `root` (or `dovecot` admin socket permissions) for `auth`/`user` queries across users.
9. **Exit status**: `0` on success; `67` (`EX_NOUSER`), `75` (`EX_TEMPFAIL`), `64` (`EX_USAGE`).
10. **Verification**: `doveadm user alice@example.org` confirms `uid`, `gid`, and `mail` path.
11. **Error diagnosis**: `auth: Error: ldap(...): invalid credentials` → wrong bind DN/password in `dovecot-ldap.conf.ext`.
12. **Discovery**: `man 1 doveadm`, `doveadm help`.
13. **Distribution notes**: Debian splits Dovecot into `dovecot-core`, `dovecot-imapd`, `dovecot-lmtpd`, `dovecot-ldap`; RHEL bundles core + IMAP/LMTP in `dovecot` with `dovecot-pgsql`/`dovecot-mysql` separate.

---

## 8. Configuration Language

### 8.1 Postfix `main.cf` and `master.cf`
- **`main.cf`**:
  - **Syntax**: `parameter = value` (whitespace around `=` optional; `#` comments; multi-line values indented with leading space/tab).
  - **Variable expansion**: `$myhostname`, `$mydomain` evaluated lazily.
  - **Data types**: Booleans (`yes`/`no`), sizes (`50M` or bytes), durations (`5d`, `300s`), comma/space-separated lists, lookup tables (`type:path`, e.g., `ldap:/etc/postfix/ldap-users.cf`, `hash:/etc/aliases`).
  - **Validation**: `postfix check`.
- **`master.cf`**:
  - **Syntax**: 8 whitespace-separated columns: `service type private unpriv chroot wakeup maxproc command + args`.
  - **`-o` overrides**: Indented lines `-o param=value` override `main.cf` *only* for that service (critical for enforcing `smtpd_tls_security_level=encrypt` and `smtpd_sasl_auth_enable=yes` on `submission` 587 while keeping `smtp` 25 open for unauthenticated inbound relay).

### 8.2 Dovecot `dovecot.conf` & `conf.d/10-*.conf`
- **Syntax**: C-like hierarchical blocks `{ ... }` with `key = value`, `!include conf.d/*.conf`, `#` comments.
- **Key Files**:
  - `10-auth.conf`: `disable_plaintext_auth = yes`, `auth_mechanisms = plain login`, `!include auth-ldap.conf.ext`.
  - `10-mail.conf`: `mail_location = maildir:/var/mail/vhosts/%d/%n/Maildir`.
  - `10-master.conf`: `service lmtp` and `service auth` Unix socket listeners inside `/var/spool/postfix/private/`.
  - `10-ssl.conf`: `ssl = required`, `ssl_cert = </etc/...`, `ssl_key = </etc/...`, `ssl_min_protocol = TLSv1.2`.
- **Validation**: `doveconf -n` (prints active non-default config and exits non-zero on syntax error).

---

## 9. Installation and Implementation

### 9.1 Debian/Ubuntu vs. RHEL-Family Comparison
| Aspect | Debian / Ubuntu | RHEL 8/9 / Rocky / Alma |
| :--- | :--- | :--- |
| Postfix Packages | `postfix postfix-ldap` | `postfix postfix-ldap` |
| Dovecot Packages | `dovecot-core dovecot-imapd dovecot-lmtpd dovecot-ldap` | `dovecot` (includes LDAP support) |
| Chroot Default | `smtpd` chrooted in `/var/spool/postfix` (`master.cf` `chroot = y`) | `chroot = n` by default |
| Mail Log File | `/var/log/mail.log` (+ `journalctl -u postfix`) | `/var/log/maillog` (+ `journalctl -u postfix`) |
| CA Bundle Path | `/etc/ssl/certs/ca-certificates.crt` | `/etc/pki/tls/certs/ca-bundle.crt` |
| SELinux | AppArmor (optional) | Enforcing; requires `setsebool` if using non-standard paths/LDAP |

### 9.2 Core Implementation Steps
1. **Create `vmail` system user** (e.g., UID/GID `5000`):
   ```bash
   sudo groupadd -g 5000 vmail
   sudo useradd -g vmail -u 5000 -d /var/mail/vhosts -s /usr/sbin/nologin -m vmail
   ```
2. **Configure Postfix `main.cf`** (key directives):
   ```ini
   myhostname = mail.example.org
   mydomain = example.org
   myorigin = $mydomain
   mydestination = localhost
   virtual_mailbox_domains = example.org
   virtual_mailbox_maps = ldap:/etc/postfix/ldap-users.cf
   virtual_transport = lmtp:unix:private/dovecot-lmtp
   smtpd_sasl_type = dovecot
   smtpd_sasl_path = private/auth
   smtpd_tls_security_level = may
   smtp_tls_security_level = may
   ```
3. **Configure Postfix `master.cf` (`submission` 587)**:
   ```text
   submission inet n       -       y       -       -       smtpd
     -o syslog_name=postfix/submission
     -o smtpd_tls_security_level=encrypt
     -o smtpd_sasl_auth_enable=yes
     -o smtpd_recipient_restrictions=permit_sasl_authenticated,reject
   ```
4. **Configure Dovecot `10-master.conf` sockets** inside `/var/spool/postfix/private/`:
   ```hcl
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
5. **Integrate Rspamd milter** in Postfix `main.cf`:
   ```ini
   smtpd_milters = inet:127.0.0.1:11332
   non_smtpd_milters = $smtpd_milters
   milter_default_action = tempfail
   ```

---

## 10. Verification and Validation

1. **Syntax & Config Checks**:
   ```bash
   sudo postfix check
   sudo doveconf -n >/dev/null
   ```
2. **Dovecot Auth & UserDB**:
   ```bash
   sudo doveadm user alice@example.org
   sudo doveadm auth test alice@example.org 'Password123'
   ```
3. **SMTP Submission + TLS + Auth Probe (`swaks`)**:
   ```bash
   swaks --to bob@example.org --from alice@example.org \
     --server mail.example.org:587 --tls --auth PLAIN \
     --auth-user alice@example.org --auth-password 'Password123'
   ```
4. **IMAPS TLS Probe**:
   ```bash
   openssl s_client -connect mail.example.org:993 -quiet
   # Send: a1 LOGIN alice@example.org Password123
   # Send: a2 SELECT INBOX
   ```
5. **DNS & Authentication Records**:
   ```bash
   dig +short MX example.org
   dig +short TXT example.org
   dig +short TXT _dmarc.example.org
   ```

---

## 11. Troubleshooting

### 11.1 10-Step Structured Diagnostic Method
1. **Isolate layer**: Submission (587), Relay (25), Local Delivery (LMTP), or Retrieval (993).
2. **Check daemons & sockets**: `systemctl status postfix dovecot rspamd`, `ss -tlnp | grep -E '25|587|993'`.
3. **Check config syntax**: `postfix check`, `doveconf -n`.
4. **Inspect logs**: `journalctl -u postfix -u dovecot -f` or `/var/log/mail.log`.
5. **Inspect queue**: `postqueue -p` (look for deferral reasons like `Connection timed out`, `Host not found`, `Temporary lookup failure`).
6. **Test DNS**: Verify MX, A, PTR, SPF, DKIM, DMARC via `dig`.
7. **Test lookup tables**: `postmap -q alice@example.org ldap:/etc/postfix/ldap-users.cf` and `doveadm user alice@example.org`.
8. **Test TLS**: `openssl s_client -starttls smtp -connect mail.example.org:587`.
9. **Test SMTP end-to-end**: `swaks` with verbose output (`--dump` / protocol trace).
10. **Check permissions & chroot**: Verify `/var/spool/postfix/private/{auth,dovecot-lmtp}` ownership and `/var/mail/vhosts` ownership (`vmail:vmail`).

### 11.2 Common Failure Modes
| Symptom | Root Cause | Resolution |
| :--- | :--- | :--- |
| `554 5.7.1 Relay access denied` on 587 | Client didn't authenticate or `submission` lacks `permit_sasl_authenticated` | Check `master.cf` `-o smtpd_sasl_auth_enable=yes` |
| `550 5.1.1 User unknown in virtual mailbox table` | `virtual_mailbox_maps` lookup failed or LDAP filter mismatch | Test with `postmap -q` |
| `451 4.3.0 Temporary lookup failure` | LDAP/SQL unreachable or Rspamd down with `milter_default_action = tempfail` | Check `slapd` / `rspamd` status |
| `warning: SASL: Connect to private/auth failed: Permission denied` | Dovecot `service auth` socket permissions/group mismatch | Set `user = postfix`, `group = postfix`, `mode = 0660` |
| Outbound mail lands in Gmail/M365 Spam | Missing/mismatched PTR, missing SPF/DKIM/DMARC, or unaligned `From:` | Verify FCrDNS PTR, publish SPF+DKIM+DMARC |

---

## 12. Security

1. **Prevent Open Relay**: `smtpd_relay_restrictions = permit_mynetworks, permit_sasl_authenticated, defer_unauth_destination`. Never include arbitrary public CIDRs in `mynetworks`.
2. **Disable Plaintext Auth**: Enforce `smtpd_tls_auth_only = yes` (Postfix) and `disable_plaintext_auth = yes` (Dovecot).
3. **TLS Hardening**: Disable SSLv3/TLSv1.0/TLSv1.1; set `smtpd_tls_mandatory_protocols = >=TLSv1.2`.
4. **Anti-Spoofing**: Enable `smtpd_sender_login_maps` with `reject_authenticated_sender_login_mismatch` so authenticated user `alice` cannot forge `MAIL FROM:<ceo@example.org>`.
5. **Malware & Phishing**: Combine **Rspamd** (DKIM/DMARC/SPF/Bayes/URL filtering) with **ClamAV** via milter to reject malicious attachments at SMTP time (`550`) rather than bouncing later.

---

## 13. Advanced Engineering

- **MTA-STS & DANE**: Prevents active TLS downgrade attacks on port 25 by publishing strict TLS policies via HTTPS (`_mta-sts.example.org` + `https://mta-sts.example.org/.well-known/mta-sts.txt`) or DNSSEC-signed TLSA records (`_25._tcp.mail.example.org`).
- **Dovecot `mdbox` & Replication (`dsync`)**: For high-IOPS mailboxes, `mdbox` packs multiple messages per file with an index, and `doveadm sync` (`dsync`) replicates mailboxes across active/active Dovecot nodes.
- **Outbound IP Reputation & Rate Limiting**: Separate transactional mail from bulk mail, use `anvil(8)` rate limits (`smtpd_client_message_rate_limit`), and monitor bounce queues.

---

## 14. Practical Laboratories

### Lab F6.1: Virtual Mail Stack (Postfix + Dovecot + LDAP + Rspamd) with Fault Injection
1. **Learning Objective**: Build a functional virtual-domain mail server backed by OpenLDAP, verify SMTP/IMAPS flows, and diagnose injected socket, DNS, and auth faults.
2. **Required Knowledge**: F5 (LDAP), F6 Sections 1–13.
3. **Required Environment**: 2 Linux VMs (`mail1.lab.local`, `ldap1.lab.local` from F5) + local DNS (`dnsmasq`/`bind9`) with MX/PTR/SPF records.
4. **Topology**:
   ```
   [MUA (swaks/openssl)] --(:587/:993)--> [mail1 (Postfix + Dovecot + Rspamd)] --(ldaps:636)--> [ldap1]
   ```
5. **Addressing & Naming**: `10.10.20.15` (`mail1.lab.local`), domain `lab.local`, `MX 10 mail1.lab.local`.
6. **Initial Conditions**: `ldap1` running with `uid=alice,ou=people,dc=lab,dc=local` (`mail: alice@lab.local`).
7. **Tasks**:
   - Create `vmail` user (`5000:5000`).
   - Install `postfix`, `postfix-ldap`, `dovecot-core`, `dovecot-imapd`, `dovecot-lmtpd`, `dovecot-ldap`, `swaks`.
   - Configure Postfix `ldap-users.cf`, `main.cf`, and `master.cf` (`submission`).
   - Configure Dovecot `auth-ldap.conf.ext`, `10-mail.conf`, `10-master.conf`, `10-ssl.conf`.
   - Send test email via `swaks` on port 587 and retrieve via `openssl s_client` on port 993.
8. **Expected Behavior**: Message is queued by `smtpd`/`cleanup`, delivered via `lmtp` to `/var/mail/vhosts/lab.local/alice/Maildir/new/`, and visible via IMAPS `SELECT INBOX`.
9. **Verification Commands**:
   - `postqueue -p` (empty)
   - `ls -la /var/mail/vhosts/lab.local/alice/Maildir/new/`
   - `doveadm mailbox status -u alice@lab.local messages INBOX`
10. **Failure Scenarios (Fault Injection)**:
    - **Fault A**: `chmod 000 /var/spool/postfix/private/auth`. Observe SASL failure on port 587.
    - **Fault B**: Break `virtual_transport` to `lmtp:unix:private/wrong-socket`. Observe messages stuck in `postqueue -p` (`deferred`).
    - **Fault C**: Change `vmail` directory ownership to `root:root`. Observe LMTP delivery `Permission denied` in `journalctl -u dovecot`.
11. **Systematic Troubleshooting**: Use Section 11.1 steps 1–10 to isolate each fault.
12. **Cleanup & Recovery**: Restore socket permissions (`0660 postfix:postfix`), fix `virtual_transport`, `chown -R vmail:vmail /var/mail/vhosts`, and run `postqueue -f`.
13. **Further Experiments**: Add Roundcube with PostgreSQL and Rspamd DKIM signing.

---

## 15. Assessment

| Level | Competency | Assessment Prompt |
| :--- | :--- | :--- |
| **Level 1 (Recall)** | Architecture | Define MUA, MSA, MTA, and MDA, and state the standard port and TLS model for each. |
| **Level 2 (Comprehension)** | Protocol | Explain the difference between the SMTP envelope (`MAIL FROM`) and RFC 5322 headers (`From:`), and why SPF/DKIM/DMARC care about both. |
| **Level 3 (Application)** | Configuration | Write a Postfix `master.cf` `submission` block enforcing TLS and Dovecot SASL while leaving port 25 unauthenticated for inbound MX traffic. |
| **Level 4 (Analysis)** | Troubleshooting | `postqueue -p` shows 500 messages stuck in `deferred` with `status=deferred (connect to mail.example.org[private/dovecot-lmtp]: No such file or directory)`. Identify the root cause and fix. |
| **Level 5 (Architecture)** | System design | Explain when an RDBMS (PostgreSQL/MariaDB/SQLite) is required vs. unnecessary in a Postfix + Dovecot + Roundcube + LDAP architecture. |

---

## 16. References

- **RFC 5321**: *Simple Mail Transfer Protocol (SMTP)*
- **RFC 5322**: *Internet Message Format*
- **RFC 6409**: *Message Submission for Mail*
- **RFC 8314**: *Cleartext Considered Obsolete: Use of TLS for Email Submission and Access*
- **RFC 9051**: *Internet Message Access Protocol (IMAP) - Version 4rev2*
- **RFC 2033**: *Local Mail Transfer Protocol (LMTP)*
- **RFC 7208**: *Sender Policy Framework (SPF)*
- **RFC 6376**: *DomainKeys Identified Mail (DKIM) Signatures*
- **RFC 7489**: *Domain-based Message Authentication, Reporting, and Conformance (DMARC)*
- **Postfix Official Documentation**: https://www.postfix.org/documentation.html
- **Dovecot Official Documentation**: https://doc.dovecot.org/
- **Linux Man-Pages**: `postfix(1)`, `postconf(1)`, `postqueue(1)`, `postsuper(1)`, `master(5)`, `doveadm(1)`, `swaks(1)`
