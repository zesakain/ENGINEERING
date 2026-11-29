# F6: Electronic Mail Infrastructure (Postfix, Dovecot, Roundcube, and Mail Authentication)

> **Domain**: F — Identity, Mail, and Web Infrastructure  
> **Module**: F6  
> **Status**: Complete  
> **Prerequisites**: B2 (DNS & Name Resolution), C1 (Systemd & Service Management), D1 (TLS/PKI & Cryptography), F5 (LDAP & Identity)

---

## 1. Introduction and Problem Definition

### 1.1 What Is Electronic Mail Infrastructure?
Electronic mail is an **asynchronous, store-and-forward distributed messaging system** built on open Internet standards. Unlike synchronous HTTP request-response APIs—where both client and server must be online simultaneously—email decouples sender availability from recipient availability using intermediate relays, persistent disk queues, and standardized mailbox retrieval protocols.

### 1.2 The Problem Solved
Delivering messages reliably across untrusted, intermittently connected administrative domains requires solving four distinct engineering problems:
1. **Store-and-forward routing**: If a destination mail server is rebooting or unreachable, the sender's server must persist the message to disk and retry with exponential backoff rather than dropping it.
2. **Role separation**: A modern mail stack must separate **end-user submission** (authenticated, TLS-mandatory), **inter-domain server relay** (unauthenticated on port 25), **local delivery** (writing into user mailboxes), and **mailbox retrieval** (IMAP/Webmail).
3. **Abuse and spoofing prevention**: Basic SMTP (RFC 821) had zero sender authentication—anyone could claim `MAIL FROM:<ceo@example.org>`. Modern mail infrastructure requires DNS-backed and cryptographic verification (**SPF**, **DKIM**, **DMARC**) plus real-time content filtering (**Rspamd**).
4. **Multi-domain virtual hosting**: Hosting thousands of domains and mailboxes without creating OS-level `/etc/passwd` login accounts for every email address.

---

## 2. History and Terminology

### 2.1 Evolution
- **1971–1982**: Early ARPANET mail evolved into **RFC 821** (SMTP) and **RFC 822** (message header/body format).
- **1980s–1990s**: Monolithic **Sendmail** dominated Unix, but its root-privileged monolithic design and cryptic `sendmail.cf` macro language led to repeated security vulnerabilities. This motivated modular, privilege-separated replacements: **qmail**, **Exim**, and **Postfix** (created by Wietse Venema at IBM in 1998).
- **1990s–2000s**: **POP3** (RFC 1939, download-and-delete) gave way to **IMAP4rev1** (RFC 3501) and **IMAP4rev2** (RFC 9051) for server-side folder synchronization across multiple devices.
- **2000s–Present**: **ESMTP** (RFC 5321), dedicated **Submission** on port 587 (RFC 6409), implicit-TLS **SMTPS/IMAPS** (RFC 8314), **SPF** (RFC 7208), **DKIM** (RFC 6376), **DMARC** (RFC 7489), and **Rspamd** milter pipelines.

### 2.2 Mail Relay and Delivery Architecture
Instead of treating email as a monolithic application, Unix systems split message transmission into specialized, loosely coupled functional roles defined by internet standards:
- **Mail User Agent (`MUA`)**: The interactive client software (`Thunderbird`, `Roundcube`, `Apple Mail`, or `neomutt`) where users compose messages, read incoming mail, and organize folders. The MUA never speaks directly to destination mail servers across the internet.
- **Mail Submission Agent (`MSA`)**: The dedicated ingress gateway (typically running on port `587` with mandatory `STARTTLS` or port `465` with implicit `TLS`) that accepts outgoing messages *only* from authenticated users before queueing them for external delivery.
- **Mail Transfer Agent (`MTA`)**: The core routing engine (`Postfix`, `Exim`, `Sendmail`) that relays mail across administrative domain boundaries over TCP port `25` using `SMTP` or `ESMTP` (`RFC 5321`). MTAs discover destination hosts by querying DNS for `MX` records.
- **Mail Delivery Agent (`MDA` / `LDA`)**: The local subsystem (such as Dovecot `lmtp` or `dovecot-lda`) responsible for taking accepted messages from the MTA's queue and writing them safely into persistent user storage (such as `Maildir/` or `sdbox`).
- **Local Mail Transfer Protocol (`LMTP`)**: A lightweight variant of SMTP (`RFC 2033`) optimized for local, unbuffered inter-process handoffs between an MTA and an MDA without duplicating spooling mechanisms.
- **Envelope vs. Message Headers**: The fundamental architectural dichotomy in email. The **Envelope** (`MAIL FROM` and `RCPT TO` transmitted in the SMTP dialogue) determines actual message routing, bounce destinations, and relay authorization. The **Headers** (`From:`, `To:`, `Subject:` formatted inside the message body according to `RFC 5322`) are purely decorative presentation metadata displayed to human users.
- **Milter (Mail Filter Interface)**: A streaming binary protocol allowing external daemons (such as `Rspamd` or `OpenDKIM`) to inspect, evaluate, sign, alter, or reject messages during the active SMTP TCP transaction before final disk commitment.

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
Never mix user submission and server-to-server relay policies on the same listener:

| Port | Protocol | Purpose | Authentication & TLS Model |
| :--- | :--- | :--- | :--- |
| **25** | SMTP | Server-to-server relay (MX) | **Unauthenticated**; opportunistic `STARTTLS` |
| **587** | Submission | MUA-to-MSA outgoing mail | Mandatory `STARTTLS` + **SMTP AUTH** |
| **465** | SMTPS | Implicit-TLS Submission (RFC 8314) | Mandatory **TLS from byte 0** + **SMTP AUTH** |
| **143** | IMAP | Mailbox retrieval & sync | `STARTTLS` required before `LOGIN` |
| **993** | IMAPS | Implicit-TLS IMAP | Mandatory **TLS from byte 0** |
| **110 / 995** | POP3 / POP3S | Legacy download-and-delete | `STARTTLS` / Implicit TLS |

### 3.3 DNS Records for Mail
Email routing and trust depend entirely on six DNS record types:
1. **MX (`Mail Exchanger`)**: Points a domain (`example.org`) to an MTA hostname (`10 mail.example.org.`). An MX record must **never** point to a `CNAME` or raw IP address.
2. **A / AAAA**: Resolves `mail.example.org` to its IPv4/IPv6 address.
3. **PTR (Reverse DNS)**: Maps the MTA's outbound IP back to `mail.example.org.` (**FCrDNS** — Forward-Confirmed Reverse DNS). Major providers reject or spam-quarantine mail from IPs lacking matching PTR/A records.
4. **SPF (`TXT` on domain)**: Lists authorized sending IPs/hosts (`v=spf1 mx ip4:203.0.113.10 -all`).
5. **DKIM (`TXT` on `<selector>._domainkey.example.org`)**: Publishes the RSA/Ed25519 public key used by receivers to verify the `DKIM-Signature` header.
6. **DMARC (`TXT` on `_dmarc.example.org`)**: Specifies policy (`p=none|quarantine|reject`) and **alignment** rules between the visible RFC 5322 `From:` header and the SPF/DKIM-authenticated domains.

### 3.4 Mailbox Storage: `Maildir` vs. `mbox`
| Feature | `mbox` | `Maildir` |
| :--- | :--- | :--- |
| Disk Layout | Single concatenated text file per folder (`From ` delimiter) | Directory tree (`cur/`, `new/`, `tmp/`), **one file per message** |
| Concurrency & Locking | Requires `flock`/`fcntl`/dotlock; prone to corruption on NFS | **Lockless atomic delivery** (`tmp/` → `new/` via `rename(2)`) |
| Deletion & Backups | Deleting one email rewrites the entire multi-GB file | `unlink(2)` single file; fast incremental backups |
| Production Choice | Legacy only | **Standard** (or Dovecot `mdbox` / `sdbox` for high-IOPS) |

### 3.5 Role of Databases (PostgreSQL / MariaDB / SQLite)
> **Architectural Clarification**: **SQLite (and any RDBMS) is NOT universally required for a mail server.**
- **Postfix + Dovecot** can operate 100% with **LDAP** (`ldap:` lookup tables + `auth-ldap.conf.ext`) or static **hash/CDB/LMDB** files—zero SQL database needed.
- **When an RDBMS IS used**:
  1. **Virtual user/domain lookups** (as an *alternative* to LDAP): `postfix-pgsql` / `postfix-mysql` and Dovecot `sql` passdb/userdb.
  2. **Roundcube Webmail**: Roundcube is a stateful PHP web MUA that *requires* an RDBMS (**PostgreSQL**, **MariaDB/MySQL**, or **SQLite** for single-node setups) to persist webmail user preferences, contacts, and session state.
  3. **Rspamd**: Uses **Redis** (in-memory key-value store) for Bayes tokens, greylisting, and rate limits—not SQLite or PostgreSQL.

---

## 4. Architecture

### 4.1 Postfix Modular Architecture
Postfix uses a **privilege-separated multi-process** architecture orchestrated by `master(8)`. No single network-facing daemon runs with unrestricted privileges over the entire queue:
- **`smtpd(8)`**: Network-facing SMTP server (unprivileged `postfix` user, optionally chrooted). Validates SMTP syntax, TLS, SASL (delegated to Dovecot), and milters.
- **`cleanup(8)`**: Canonicalizes addresses, adds missing `Date:`/`Message-ID:` headers, runs `header_checks`/`body_checks`, and writes the queue file to `incoming/`.
- **`qmgr(8)`**: Queue manager (heart of Postfix). Schedules delivery from `incoming/` and `active/` to delivery agents, moving transient `4xx` failures to `deferred/`.
- **`trivial-rewrite(8)`**: Resolves addresses into `(transport, nexthop, recipient)` triples (`local`, `virtual`, `lmtp`, `smtp`).
- **Delivery Agents**: `smtp(8)` (outbound remote), `lmtp(8)` (local Dovecot handoff), `local(8)` (Unix `/var/mail`), `virtual(8)`, `pipe(8)`.

### 4.2 Dovecot Architecture
Dovecot uses a **multi-process privilege-isolated** design controlled by the `dovecot` master process:
- **`auth`**: Handles `passdb` (credential verification against LDAP/SQL/PAM) and `userdb` (UID/GID, home, quota lookup), and exposes a SASL Unix socket (`/var/spool/postfix/private/auth`) to Postfix.
- **`imap-login` / `pop3-login`**: Untrusted pre-login sandboxes handling TLS termination before handing the authenticated socket to an `imap` worker running as `vmail`.
- **`lmtp`**: Receives mail from Postfix over `/var/spool/postfix/private/dovecot-lmtp`, runs **Sieve** user filtering scripts, and writes atomically into `Maildir`.

### 4.3 Roundcube Webmail Architecture
Roundcube runs under Nginx + PHP-FPM (or Apache). It does **not** touch `/var/mail` directly; it acts as a standard MUA speaking **IMAP** (143/993) to Dovecot and **SMTP Submission** (587) to Postfix, while storing UI state and address books in PostgreSQL/MariaDB (or SQLite).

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
Notice how `EHLO` is sent **twice**: once in cleartext to discover `STARTTLS`, and again *inside* the TLS tunnel so `AUTH PLAIN` is never advertised over plaintext.

### 5.2 Postfix Queue Directories (`/var/spool/postfix/`)
- `maildrop/`: Local `sendmail(1)` submissions before `pickup` reads them.
- `incoming/`: Newly arrived mail from `smtpd`/`pickup` awaiting `qmgr`.
- `active/`: Messages currently being delivered by `smtp`/`lmtp`.
- `deferred/`: Messages experiencing temporary `4xx` failures (retried with exponential backoff up to `maximal_queue_lifetime`, default `5d`).
- `hold/`: Quarantined messages paused by `postsuper -h`.
- `corrupt/`: Damaged queue files.

### 5.3 Virtual Domains, Virtual Users, and LDAP Integration
- **Virtual Mailbox Domains (`virtual_mailbox_domains`)**: Domains served without local `/etc/passwd` entries.
- **Postfix + LDAP**: Uses `ldap:/etc/postfix/ldap-users.cf` in `virtual_mailbox_maps` and `virtual_alias_maps` to validate recipients during `RCPT TO` (rejecting unknown recipients with `550 5.1.1` immediately instead of generating backscatter bounces).
- **Dovecot + LDAP**: `passdb { driver = ldap }` verifies credentials, and `userdb { driver = ldap }` returns `mail`, `home`, `uid=vmail`, `gid=vmail`, and `quota_rule`.

### 5.4 SPF, DKIM, and DMARC Mechanics
- **SPF (RFC 7208)**: Evaluates the **envelope** `MAIL FROM` (and `EHLO`) against the sending IP. Breaks on naive forwarding unless SRS (Sender Rewriting Scheme) is used.
- **DKIM (RFC 6376)**: Postfix/Rspamd hashes selected headers + body and signs with a private key, inserting `DKIM-Signature: v=1; a=rsa-sha256; d=example.org; s=s2026; ...`. Survives forwarding if headers/body aren't altered.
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

### 7.1 `postconf`

#### Quick Reference (13-Dimension Summary)
1. **Binary identity**: `/usr/sbin/postconf`; package `postfix`.
2. **Purpose**: Inspects, validates, and safely edits Postfix `main.cf` and `master.cf` parameters.
3. **Syntax grammar**: `postconf [options] [parameter ...]`
4. **Key options**: `-n` (non-default `main.cf`), `-d` (defaults), `-e "k = v"` (edit), `-M` (`master.cf` services), `-P` (`master.cf` `-o` overrides), `-m` (supported lookup map types).
5. **Input**: `/etc/postfix/main.cf` and `/etc/postfix/master.cf`.
6. **Output**: `stdout` key-value lines; `stderr` warns on unused/unknown parameters.
7. **Side effects**: Read-only unless `-e`, `-X`, or `-M` mutation flags are passed.
8. **Permissions**: Any user can read; `root` required for `-e` edits.
9. **Exit status**: `0` on success; non-zero on syntax/file error.
10. **Verification**: `postfix check` + `postconf -n`.
11. **Error diagnosis**: `unused parameter` warning → typo in directive name.
12. **Discovery**: `man 1 postconf`, `man 5 postconf`.
13. **Distribution notes**: Identical across Debian and RHEL; `postconf -m` confirms `postfix-ldap`/`postfix-pgsql` plugin availability.

#### Full Command Pedagogy (A–J)

**A. Problem & Motivation**  
Postfix has over 1,000 configuration parameters with compiled-in defaults. Reading `main.cf` with `cat` or `grep` fails to show inherited defaults, lazy `$variable` expansions, duplicate keys (where last-line-wins), or `master.cf` `-o` overrides. `postconf` queries Postfix's own parser so you see the exact effective configuration.

**B. Command Identity**  
`/usr/sbin/postconf` (package `postfix`). Works identically on Debian/Ubuntu and RHEL-family.

**C. Syntax Grammar**
```text
postconf [-ndmMPX] [-c config_dir] [parameter ...]
postconf -e "parameter = value"
```

**D. Token-by-Token Explanation**
```bash
postconf -n smtpd_tls_security_level virtual_transport
```
- `postconf`: Invokes the Postfix configuration tool.
- `-n`: Prints **only** parameters explicitly overridden in `main.cf` (omitting 900+ compiled defaults).
- `smtpd_tls_security_level virtual_transport`: Filters output to those specific parameters.

**E. Engineering Decision Analysis**
- **`postconf -e` vs. Manual Text Editing**: Use `postconf -e "virtual_transport = lmtp:unix:private/dovecot-lmtp"` in automation scripts because it atomically updates existing keys or appends new ones without creating duplicate entries or breaking multi-line continuations.

**F. Input/Output Semantics**
- Reads `/etc/postfix/main.cf` and `master.cf` (or `-c <dir>`).
- Prints `key = value` to `stdout`; emits `postconf: warning: ... unused parameter` to `stderr` if you misspelled a directive.

**G. Reproducible Execution & Observation**
```bash
$ postconf -m | grep -E 'ldap|lmdb|hash'
hash
ldap
lmdb
$ postconf -P submission/inet
submission/inet/smtpd_sasl_auth_enable = yes
submission/inet/smtpd_tls_security_level = encrypt
```

**H. Variations & Counterexamples**
- **Inspect compiled default**: `postconf -d maximal_queue_lifetime` → `maximal_queue_lifetime = 5d`.
- **Counterexample (forgetting `postfix reload`)**: `postconf -e` updates `main.cf` on disk, **not** running `smtpd`/`qmgr` processes. You must run `sudo postfix reload` (or `systemctl reload postfix`) for changes to take effect.

**I. Verification & Troubleshooting**
- Run `sudo postfix check && postconf -n` after any edit. If `postconf -m` does not list `ldap`, install `postfix-ldap`.

**J. Discovery & Transfer**
`man 1 postconf`, `man 5 postconf`, `man 5 master`.

---

### 7.2 `postqueue`

#### Quick Reference (13-Dimension Summary)
1. **Binary identity**: `/usr/sbin/postqueue`; package `postfix`.
2. **Purpose**: Safe interface to inspect and flush the Postfix mail queue (paired with `postsuper` for deletion/holding).
3. **Syntax grammar**: `postqueue [-p | -j | -f | -i queue_id | -s site]`
4. **Key options**: `-p` (human summary), `-j` (newline-delimited JSON), `-f` (flush all), `-s <domain>` (flush one domain).
5. **Input**: Communicates with `showq`/`qmgr` via `/var/spool/postfix/public/`.
6. **Output**: Queue ID, size, arrival time, sender, recipient, deferral reason.
7. **Side effects**: `-f` triggers immediate retry of `deferred/` messages.
8. **Permissions**: Any user (`postdrop` group) for `-p`; `root` for `-f`.
9. **Exit status**: `0` on success; `69`/`75` on daemon communication failure.
10. **Verification**: `postqueue -p` prints `Mail queue is empty` when drained.
11. **Error diagnosis**: `Mail system is down` → `postfix` service stopped.
12. **Discovery**: `man 1 postqueue`, `man 1 postsuper`.
13. **Distribution notes**: Consistent across Debian and RHEL.

#### Full Command Pedagogy (A–J)

**A. Problem & Motivation**  
Never inspect `/var/spool/postfix/deferred/` files with `ls` or `rm`—queue files use an internal binary format and active locks held by `qmgr`. `postqueue` safely queries `showq(8)` for queue state and deferral reasons without corrupting active deliveries.

**B. Command Identity**  
`/usr/sbin/postqueue` (package `postfix`, setgid `postdrop`).

**C. Syntax Grammar**
```text
postqueue [-p | -j | -f | -i queue_id | -s domain]
```

**D. Token-by-Token Explanation**
```bash
postqueue -j | jq -r 'select(.queue_name=="deferred") | "\(.queue_id) \(.recipients[0].delay_reason)"'
```
- `postqueue -j`: Emits one JSON object per queued message (ideal for monitoring and scripting).
- `jq -r '...'`: Filters for `deferred` messages and prints the queue ID alongside the exact SMTP/LMTP failure reason.

**E. Engineering Decision Analysis**
- **`postqueue -f` vs. `postqueue -s domain`**: Avoid running `postqueue -f` blindly when 10,000 messages are queued to a dead remote host—it wastes outbound connections. Fix the root cause first, then use `postqueue -s example.com` to flush only the affected domain.

**F. Input/Output Semantics**
- `-p` outputs traditional `mailq` table; `-j` outputs JSON lines; `-f` returns `0` asynchronously after signaling `qmgr`.

**G. Reproducible Execution & Observation**
```bash
$ postqueue -p
-Queue ID-  --Size-- ----Arrival Time---- -Sender/Recipient-------
4X9abc123z      542 Thu Nov 29 10:15:02  alice@example.org
(connect to mail.example.org[private/dovecot-lmtp]: No such file or directory)
                                         bob@example.org
-- 1 Kbytes in 1 Request.
```

**H. Variations & Counterexamples**
- **Inspect queue file contents**: `sudo postcat -q 4X9abc123z`.
- **Delete a single stuck message**: `sudo postsuper -d 4X9abc123z`.
- **Counterexample**: Running `rm /var/spool/postfix/deferred/4/4X9abc123z` leaves `qmgr` in-memory state inconsistent; always use `postsuper -d`.

**I. Verification & Troubleshooting**
- After fixing an LMTP or DNS issue and running `sudo postqueue -f`, re-run `postqueue -p` until `Mail queue is empty`.

**J. Discovery & Transfer**
`man 1 postqueue`, `man 1 postsuper`, `man 1 postcat`.

---

### 7.3 `doveadm`

#### Quick Reference (13-Dimension Summary)
1. **Binary identity**: `/usr/bin/doveadm`; package `dovecot-core` (Debian) / `dovecot` (RHEL).
2. **Purpose**: Unified Dovecot admin CLI for testing `passdb`/`userdb`, inspecting mailboxes, reading errors, and reloading config.
3. **Syntax grammar**: `doveadm [global-opts] <command> [cmd-opts] [args]`
4. **Key subcommands**: `auth test`, `user`, `mailbox status`, `log errors`, `reload`, `-f json`.
5. **Input**: `/etc/dovecot/dovecot.conf` and Dovecot `auth`/`anvil` sockets.
6. **Output**: `stdout` tables/JSON; `stderr` diagnostic errors.
7. **Side effects**: `auth test` and `user` are read-only; `expunge`, `move`, `force-resync` mutate mailboxes.
8. **Permissions**: `root` for cross-user `auth`/`user` queries.
9. **Exit status**: `0` = success; `67` (`EX_NOUSER`), `75` (`EX_TEMPFAIL`), `64` (`EX_USAGE`).
10. **Verification**: `doveadm user alice@example.org` confirms `uid`, `gid`, and `mail` path.
11. **Error diagnosis**: `auth: Error: ldap(...): invalid credentials` → wrong bind DN/password in `dovecot-ldap.conf.ext`.
12. **Discovery**: `man 1 doveadm`, `doveadm help`.
13. **Distribution notes**: Debian splits `dovecot-core`, `dovecot-imapd`, `dovecot-lmtpd`, `dovecot-ldap`; RHEL bundles core + IMAP/LMTP in `dovecot`.

#### Full Command Pedagogy (A–J)

**A. Problem & Motivation**  
When IMAP login or LMTP delivery fails, testing via Thunderbird or `openssl s_client` mixes TLS, SASL, LDAP/SQL, and filesystem permissions into one opaque error. `doveadm` isolates Dovecot's `passdb` (authentication), `userdb` (mailbox path/UID), and `Maildir` index layers individually.

**B. Command Identity**  
`/usr/bin/doveadm` (`dovecot-core` / `dovecot`).

**C. Syntax Grammar**
```text
doveadm [-f format] <subcommand> [options] [arguments]
```

**D. Token-by-Token Explanation**
```bash
sudo doveadm -f json user alice@example.org
```
- `sudo`: Grants permission to query the Dovecot `auth-userdb` admin socket.
- `doveadm`: Invokes the Dovecot administration tool.
- `-f json`: Formats output as JSON (alternatives: `table`, `flow`, `pager`).
- `user`: Subcommand querying Dovecot's `userdb` (without checking passwords).
- `alice@example.org`: Target virtual user (`%u` expands to `alice@example.org`, `%n` to `alice`, `%d` to `example.org`).

**E. Engineering Decision Analysis**
1. **`Maildir` vs. `mbox`**:
   - Choose **`Maildir`** (or Dovecot `mdbox`) for every modern server. `Maildir` stores one file per email across `tmp/` → `new/` → `cur/` using atomic `rename(2)`, eliminating file-locking corruption, enabling lockless concurrent IMAP + LMTP access, and making incremental backups fast. `mbox` concatenates all emails into one giant file—a single crash or lock race corrupts the entire mailbox.
2. **Database Roles: Roundcube vs. Postfix/Dovecot**:
   - **Postfix & Dovecot** do **not** need an RDBMS (PostgreSQL/MariaDB/SQLite) when backed by **OpenLDAP** (`ldap:` maps + `auth-ldap.conf.ext`).
   - **Roundcube** *always* requires an RDBMS (PostgreSQL, MariaDB, or SQLite for single-node) because it is a stateful PHP web application storing user preferences, contacts, and session tokens.

**F. Input/Output Semantics**
- `doveadm auth test <user> <pass>` returns exit `0` (`passdb: ... auth succeeded`) or `67`/`1` on failure.
- `doveadm user <user>` prints `uid`, `gid`, `home`, `mail` resolved from `userdb`.

**G. Reproducible Execution & Observation**
```bash
$ sudo doveadm user alice@example.org
field   value
uid     5000
gid     5000
home    /var/mail/vhosts/example.org/alice
mail    maildir:/var/mail/vhosts/example.org/alice/Maildir

$ sudo doveadm mailbox status -u alice@example.org "messages unseen" INBOX
INBOX messages=3 unseen=1
```

**H. Variations & Counterexamples**
- **Test authentication without touching IMAP**: `sudo doveadm auth test alice@example.org 'Password123'`.
- **Counterexample**: Running `doveadm mailbox status -u alice INBOX` (without `@example.org`) when `mail_location` uses `%d/%n` fails or resolves an empty domain `%d` unless `auth_default_realm` is set.

**I. Verification & Troubleshooting**
- Run `sudo doveadm log errors` to see Dovecot's most recent fatal/error lines without grepping all of `journalctl`.

**J. Discovery & Transfer**
`man 1 doveadm`, `man 1 doveadm-auth`, `man 1 doveadm-user`, `man 1 doveconf`.

---

### 7.4 `swaks` (Swiss Army Knife for SMTP)

#### Quick Reference (13-Dimension Summary)
1. **Binary identity**: `/usr/bin/swaks`; package `swaks` (Perl script).
2. **Purpose**: Scriptable, diagnostic SMTP/Submission client supporting TLS, STARTTLS, SASL AUTH, and full wire-level protocol tracing.
3. **Syntax grammar**: `swaks --to <addr> --from <addr> --server <host[:port]> [tls/auth opts]`
4. **Key options**: `--tls` (STARTTLS), `--tlsc` (implicit TLS 465), `--auth PLAIN|LOGIN`, `--auth-user`, `--auth-password`, `--dump`, `--header`, `--body`.
5. **Input**: CLI flags (or `.swaksrc`).
6. **Output**: Full `->` client and `<-` server SMTP conversation trace on `stdout`.
7. **Side effects**: Sends a real test email through the target MTA/MSA.
8. **Permissions**: Unprivileged user.
9. **Exit status**: `0` on `250 Ok` delivery; non-zero on TLS, AUTH, or SMTP `4xx`/`5xx` rejection.
10. **Verification**: Observe `<- 250 2.0.0 Ok: queued as ...` in output.
11. **Error diagnosis**: Exact `4xx`/`5xx` code pinpoints whether failure is TLS, AUTH, `MAIL FROM`, `RCPT TO`, or milter `DATA`.
12. **Discovery**: `man 1 swaks`, `swaks --help`.
13. **Distribution notes**: Available in Debian/Ubuntu `apt` and RHEL EPEL (`dnf install swaks`).

#### Full Command Pedagogy (A–J)

**A. Problem & Motivation**  
Testing SMTP with `telnet` or `openssl s_client` is tedious—you have to manually Base64-encode `AUTH PLAIN` strings and type `EHLO`/`DATA`/`.` by hand. `swaks` automates the entire ESMTP + TLS + AUTH handshake while printing every byte exchanged so you can pinpoint the exact failing SMTP stage.

**B. Command Identity**  
`/usr/bin/swaks` (package `swaks`).

**C. Syntax Grammar**
```text
swaks --to <recipient> --from <sender> --server <host:port> [--tls | --tlsc] [--auth <mech> --auth-user <u> --auth-password <p>]
```

**D. Token-by-Token Explanation**
```bash
swaks --to bob@example.org --from alice@example.org --server mail.example.org:587 --tls --auth PLAIN --auth-user alice@example.org --auth-password 'Password123'
```
- `--to` / `--from`: Sets the SMTP **envelope** `RCPT TO` and `MAIL FROM` addresses.
- `--server mail.example.org:587`: Connects to the MSA Submission port `587`.
- `--tls`: Negotiates **STARTTLS** after the initial `EHLO` (use `--tlsc` for implicit TLS on port `465`).
- `--auth PLAIN`: Authenticates using SASL `PLAIN` inside the TLS tunnel.
- `--auth-user` / `--auth-password`: Credentials passed to Dovecot SASL via Postfix `smtpd`.

**E. Engineering Decision Analysis**
- **`swaks` vs. `sendmail` CLI**: `sendmail` injects mail locally via `postdrop` into `maildrop/`, completely bypassing `smtpd` network listeners, TLS, SASL, and `master.cf` `submission` restrictions. Always use `swaks` to validate real client/relay paths.

**F. Input/Output Semantics**
- Prints `===` connection status, `->` outgoing commands, `<~` TLS-encrypted responses, and `***` errors.

**G. Reproducible Execution & Observation**
```text
=== Trying mail.example.org:587...
=== Connected to mail.example.org.
<-  220 mail.example.org ESMTP Postfix
 -> EHLO workstation.example.net
<-  250-mail.example.org
<-  250-STARTTLS
 -> STARTTLS
<-  220 2.0.0 Ready to start TLS
=== TLS started with cipher TLSv1.3:TLS_AES_256_GCM_SHA384:256
 ~> EHLO workstation.example.net
<~  250-AUTH PLAIN LOGIN
 ~> AUTH PLAIN AGFsaWNlQGV4YW1wbGUub3JnAFBhc3N3b3JkMTIz
<~  235 2.7.0 Authentication successful
 ~> MAIL FROM:<alice@example.org>
<~  250 2.1.5 Ok
 ~> RCPT TO:<bob@example.org>
<~  250 2.1.5 Ok
 ~> DATA
<~  354 End data with <CR><LF>.<CR><LF>
 ~> ...
<~  250 2.0.0 Ok: queued as 4X9abc123z
```

**H. Variations & Counterexamples**
- **Test port 25 inbound MX (unauthenticated)**: `swaks --to alice@example.org --from test@external.org --server mail.example.org:25 --tls`.
- **Counterexample**: Using `--tls` on port `465` hangs waiting for a `220` banner because port `465` expects an immediate TLS `ClientHello` (`--tlsc`).

**I. Verification & Troubleshooting**
- If `swaks` exits with `554 5.7.1 Relay access denied`, check whether `--auth` succeeded or if `submission` is missing `permit_sasl_authenticated`.

**J. Discovery & Transfer**
`man 1 swaks`, `swaks --help`.

---

## 8. Configuration Language

### 8.1 Postfix `main.cf` and `master.cf`

#### `main.cf` at Character Level and Semantic Level
- **Character Level**:
  - `parameter = value`: Whitespace around `=` is optional.
  - `#`: Comment character (must be at the start of a line or after whitespace; Postfix does **not** support inline `#` comments at the end of a `parameter = value` line—the `#` becomes part of the value!).
  - **Whitespace Continuation**: Any line beginning with a **space or tab** appends to the previous parameter's value:
    ```ini
    smtpd_recipient_restrictions =
        permit_mynetworks,
        permit_sasl_authenticated,
        reject_unauth_destination
    ```
  - **`$variable` Expansion**: `$myhostname`, `$mydomain`, `$smtpd_milters` expand **lazily** at runtime (not parse time), so order of definition in `main.cf` doesn't matter for variable references.
- **Semantic Level**:
  - **Last-definition-wins**: If a parameter appears twice in `main.cf`, the later line silently overrides the earlier one (`postconf -n` shows the effective winner).
  - **Data types**: Booleans (`yes`/`no`), sizes (`50M`, `10240000`), durations (`5d`, `300s`), comma/whitespace-separated lists, and lookup tables (`type:path`, e.g., `ldap:/etc/postfix/ldap-users.cf`, `hash:/etc/aliases`).
  - **Validation**: `postfix check` validates syntax, directory ownership, and permissions.

#### `master.cf` at Character Level and Semantic Level
`master.cf` defines the daemon table managed by `master(8)`. Every non-comment line has **exactly 8 whitespace-separated columns**:

```text
# service    type  private  unpriv  chroot  wakeup  maxproc  command + args
smtp         inet  n        -       y       -       -        smtpd
submission   inet  n        -       y       -       -        smtpd
  -o syslog_name=postfix/submission
  -o smtpd_tls_security_level=encrypt
  -o smtpd_sasl_auth_enable=yes
  -o smtpd_recipient_restrictions=permit_sasl_authenticated,reject
```

| Column | Meaning & Valid Values |
| :--- | :--- |
| 1. `service` | Service name (from `/etc/services`, e.g., `smtp` = 25, `submission` = 587, `submissions` = 465) or socket name (`cleanup`, `qmgr`, `lmtp`). |
| 2. `type` | `inet` (TCP), `unix` (Unix domain socket), `fifo`, or `pass`. |
| 3. `private` | `y` (accessible only via `/var/spool/postfix/private/`), `n` (`public/` or TCP), `-` (default `y`). |
| 4. `unpriv` | `y` (runs as `postfix` user), `n` (runs as `root`, e.g., `local`), `-` (default `y`). |
| 5. `chroot` | `y` (chrooted into `/var/spool/postfix`), `n` (no chroot; default `y` on Debian, `n` on RHEL), `-` (default). |
| 6. `wakeup` | Wakeup timer in seconds (`60` for `pickup`, `300` for `qmgr`), `-` (never). |
| 7. `maxproc` | Max concurrent processes (`-` uses `default_process_limit`, typically `100`). |
| 8. `command + args` | Binary in `/usr/lib/postfix/sbin/` plus optional `-o param=value` overrides. |

- **Semantic Level (`-o` Overrides)**: Lines indented with whitespace starting with `-o param=value` override `main.cf` **only for that service instance**. Never put spaces around `=` inside `-o param=value` (use `-o smtpd_tls_security_level=encrypt`, or wrap values with commas/spaces without breaking the `-o` token).

### 8.2 Dovecot `dovecot.conf` & `conf.d/10-*.conf`

#### Character Level
- **Blocks & Assignments**: C-like `{ ... }` blocks with `key = value` assignments; `#` starts comments; `!include conf.d/*.conf` and `!include_try` pull in modular files.
- **File-Content Operator (`<`)**: `ssl_cert = </etc/letsencrypt/live/mail.example.org/fullchain.pem` — the leading `<` instructs Dovecot to read the *contents* of that file rather than treating the path string itself as a certificate.
- **Variable Substitutions**:
  - `%u`: Full username (`alice@example.org`)
  - `%n`: Local-part / user portion (`alice`)
  - `%d`: Domain portion (`example.org`)

#### Semantic Level
- **Key Files**:
  - `10-auth.conf`: `disable_plaintext_auth = yes`, `auth_mechanisms = plain login`, `!include auth-ldap.conf.ext`.
  - `10-mail.conf`: `mail_location = maildir:/var/mail/vhosts/%d/%n/Maildir`.
  - `10-master.conf`: Defines `service lmtp` and `service auth` Unix sockets inside `/var/spool/postfix/private/` so chrooted Postfix `smtpd` can reach them via relative paths (`private/auth`, `private/dovecot-lmtp`).
  - `10-ssl.conf`: `ssl = required`, `ssl_cert = </etc/...`, `ssl_key = </etc/...`, `ssl_min_protocol = TLSv1.2`.
- **Validation & Reload**: `doveconf -n` prints the merged non-default configuration and exits non-zero on syntax errors. `doveadm reload` reloads cleanly without dropping active IMAP sessions.

---

## 9. Installation and Implementation

### 9.1 Debian/Ubuntu vs. RHEL-Family Comparison
| Aspect | Debian / Ubuntu | RHEL 8/9 / Rocky / Alma |
| :--- | :--- | :--- |
| Postfix Packages | `postfix postfix-ldap` | `postfix postfix-ldap` |
| Dovecot Packages | `dovecot-core dovecot-imapd dovecot-lmtpd dovecot-ldap` | `dovecot` (includes LDAP support) |
| Chroot Default | `smtpd` chrooted in `/var/spool/postfix` (`chroot = y`) | `chroot = n` by default |
| Mail Log File | `/var/log/mail.log` (+ `journalctl -u postfix`) | `/var/log/maillog` (+ `journalctl -u postfix`) |
| CA Bundle Path | `/etc/ssl/certs/ca-certificates.crt` | `/etc/pki/tls/certs/ca-bundle.crt` |
| MAC Framework | AppArmor (optional) | SELinux Enforcing (`setsebool` for non-standard paths/LDAP) |

### 9.2 Core Implementation Steps
1. **Create `vmail` system user** (UID/GID `5000`) to own all virtual `Maildir` trees:
   ```bash
   sudo groupadd -g 5000 vmail
   sudo useradd -g vmail -u 5000 -d /var/mail/vhosts -s /usr/sbin/nologin -m vmail
   ```
2. **Configure Postfix `main.cf`**:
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
4. **Inspect logs**: `journalctl -u postfix -u dovecot -f` or `/var/log/mail.log` (`/var/log/maillog` on RHEL).
5. **Inspect queue**: `postqueue -p` (look for deferral reasons like `Connection timed out`, `Host not found`, `Temporary lookup failure`).
6. **Test DNS**: Verify MX, A, PTR, SPF, DKIM, DMARC via `dig`.
7. **Test lookup tables**: `postmap -q alice@example.org ldap:/etc/postfix/ldap-users.cf` and `doveadm user alice@example.org`.
8. **Test TLS**: `openssl s_client -starttls smtp -connect mail.example.org:587`.
9. **Test SMTP end-to-end**: `swaks` with full protocol trace.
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
5. **Malware & Phishing**: Combine **Rspamd** (DKIM/DMARC/SPF/Bayes/URL filtering) with **ClamAV** via milter to reject malicious attachments at SMTP time (`550`) rather than generating bounces.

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
   ```text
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
