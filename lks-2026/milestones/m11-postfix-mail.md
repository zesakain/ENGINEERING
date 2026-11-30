# Milestone 11: Postfix Mail Transfer Agent (MTA) with LDAP & Dovecot LMTP

- **Target Host:** `int-mail.nusantara.id` (`vmbr3=INT`)
- **Primary Lab OS:** Debian 12 (Bookworm)
- **Domain:** `nusantara.id`
- **Prerequisite Milestones:** M01–M10 (Networking on `vmbr3=INT`, DNS `MX`/`A` records, TLS PKI `mail.pem`, OpenLDAP directory `dc=nusantara,dc=id` with service account `uid=svc-mail,ou=services,dc=nusantara,dc=id` and `mail` group containing `boaz` and `budi`)

---

## A. Learning Objective

By the end of this milestone, you will engineer, secure, and validate a production-grade **Postfix Mail Transfer Agent (MTA)** on `int-mail.nusantara.id` for the `nusantara.id` domain. Specifically, you will:

1. Configure Postfix to accept mail for virtual domain `nusantara.id` without requiring local `/etc/passwd` UNIX accounts.
2. Integrate Postfix with OpenLDAP (`uid=svc-mail,ou=services,dc=nusantara,dc=id`) so only members of the `mail` group (`boaz`, `budi`) are recognized as valid virtual recipients.
3. Enable authenticated SMTP Submission on **port 587** (`submission`) with mandatory **STARTTLS** encryption using `mail.pem` and **Dovecot SASL** authentication.
4. Route inbound and locally submitted mail to virtual **Maildir** storage via **Dovecot LMTP** over a local UNIX domain socket.
5. Verify TLS negotiation, SMTP AUTH, and end-to-end delivery using `openssl s_client`, `postmap`, `postqueue`, and `swaks`.

---

## B. Prerequisites & Lab Context

Before starting, verify these dependencies from earlier milestones are operational:

| Component | Expected State on `nusantara.id` | Verification Command |
| :--- | :--- | :--- |
| **Hostname & FQDN** | `int-mail.nusantara.id` resolves to the mail server IP on `vmbr3=INT` | `hostnamectl` and `hostname -f` |
| **DNS Records** | `A int-mail.nusantara.id` and `MX nusantara.id -> int-mail.nusantara.id` | `dig +short MX nusantara.id` |
| **TLS Certificate** | `mail.pem` (certificate + private key or cert/key pair) readable by root/mail daemons | `openssl x509 -in /etc/ssl/mail/mail.pem -noout -subject -dates` |
| **OpenLDAP Directory** | `dc=nusantara,dc=id` reachable; `uid=svc-mail,ou=services,dc=nusantara,dc=id` can bind; `cn=mail,ou=groups,dc=nusantara,dc=id` contains `boaz` and `budi` | `ldapwhoami -x -H ldap://ldap.nusantara.id -D "uid=svc-mail,ou=services,dc=nusantara,dc=id" -W` |

> [!NOTE]
> In this lab, `mail.pem` is placed at `/etc/ssl/mail/mail.pem` (containing the server certificate, any intermediate CA, and private key, or paired with `/etc/ssl/mail/mail.key`—Postfix supports pointing both `smtpd_tls_cert_file` and `smtpd_tls_key_file` to the same combined PEM file). Adjust the path if your PKI milestone placed `mail.pem` elsewhere.

---

## C. Core Concepts & Protocol Fundamentals

### Progressive Mental Model: The Email Pipeline as a Relay Race
1. **Level 1 (Separation of Roles):** No single daemon should both face untrusted internet SMTP traffic and write directly into user mailboxes as `root`. Modern email splits the pipeline into three distinct roles: **MSA** (accepts mail from authenticated users on port 587), **MTA** (routes/queues messages between domains on port 25), and **MDA** (writes accepted messages safely into user mailboxes via LMTP).
2. **Level 2 (Identity Decoupling):** In a directory-backed enterprise (`dc=nusantara,dc=id`), `boaz@nusantara.id` is an LDAP entry, *not* a Linux `/etc/passwd` login user on `int-mail`. Postfix verifies recipient existence via `ldap:` maps (`virtual_mailbox_maps`) and delegates disk I/O to Dovecot LMTP running as a single unprivileged `vmail:vmail` (`5000:5000`) identity.
3. **Level 3 (Privilege-Separated Queueing):** Postfix itself is a supervisor (`master`) coordinating isolated single-purpose workers (`smtpd`, `cleanup`, `qmgr`, `lmtp`). Even if `smtpd` is compromised on the network, it runs chrooted and unprivileged (`postfix`), unable to touch `/etc/shadow` or `/var/mail/vhosts/`.

### 1. SMTP Roles: MSA vs. MTA vs. MDA
- **MTA (Mail Transfer Agent) — Port 25 (SMTP):** Server-to-server mail relay. Receives mail from external domains for `nusantara.id` and relays outbound mail. Port 25 **must not** require authentication for inbound mail from external MTAs, and **must not** act as an open relay.
- **MSA (Mail Submission Agent) — Port 587 (Submission):** Client-to-server mail injection (e.g., Thunderbird, Roundcube). **Requires** TLS (`STARTTLS`) and authentication (`SMTP AUTH`) before accepting mail for relay.
- **MDA (Mail Delivery Agent) — LMTP (Local Mail Transfer Protocol):** Transfers accepted mail from Postfix into the user's mailbox store. Here, **Dovecot LMTP** acts as the MDA, writing messages into Maildir format and updating Dovecot indexes/quotas atomically.

### 2. Engineering Trade-Off: `Maildir` vs. `mbox`
| Characteristic | `mbox` | `Maildir` (**Chosen**) |
| :--- | :--- | :--- |
| **Storage Structure** | Single flat file per folder (all messages concatenated with `From ` delimiters) | Directory tree (`cur/`, `new/`, `tmp/`) with one file per message |
| **Concurrency / Locking** | Requires file-level `flock`/`fcntl` locks; prone to corruption over NFS or concurrent IMAP/MDA access | Lock-free atomic delivery (`tmp/` $\rightarrow$ `new/` via POSIX `rename()`) |
| **Backup & Deletion** | Deleting one message rewrites the entire multi-GB file (`O(N)` I/O) | Incremental backups and `O(1)` `unlink()` deletion |
| **Postfix / Dovecot Use** | Legacy | **Standard for virtual mailboxes** |

### 3. Engineering Trade-Off: Virtual Domains (`virtual_mailbox_domains`) vs. Local UNIX Domains (`mydestination`)
- **`mydestination` (Local):** Maps recipients to `/etc/passwd` system users (`local(8)`). Requires creating OS accounts for every employee, mixing shell/OS identity with email identity.
- **`virtual_mailbox_domains` (Virtual — Chosen):** Decouples email addresses (`boaz@nusantara.id`) from OS accounts. All virtual mailboxes share a single dedicated unprivileged system owner (`vmail:vmail`, UID/GID `5000`), while OpenLDAP controls who exists and belongs to the `mail` group.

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
| `postfix` | Core MTA daemon suite (`master`, `qmgr`, `smtpd`, `lmtp`) | `/usr/sbin/postfix`, `/usr/sbin/postconf`, `/usr/sbin/postmap`, `/usr/sbin/postqueue` |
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

## G. Command Anatomy

Each primary command in this milestone is analyzed using the **10-part Command Pedagogy (A–J)**.

### Command 1: `postconf` — Inspect and Modify `main.cf` Safely

#### A. Problem & Motivation
Manually editing `/etc/postfix/main.cf` with `nano`/`vi` risks introducing duplicate keys (where the last one silently wins), typos in parameter names, or syntax errors. `postconf` parses Postfix's exact internal parameter table, preventing invalid parameter writes and allowing audits of non-default settings.

#### B. Command Identity
- **Binary:** `/usr/sbin/postconf` (package `postfix`)
- **Role:** Postfix configuration reader, validator, and atomic editor for `main.cf` and `master.cf`.

#### C. Syntax Grammar
```text
postconf [-d | -n | -M | -m] [-e "parameter = value" ...]
```

#### D. Token-by-Token Explanation
```bash
sudo postconf -e "virtual_mailbox_domains = nusantara.id"
```
| Token | Role | Mechanism / Meaning |
| :--- | :--- | :--- |
| `sudo` | Privilege Wrapper | Required for `-e` because `/etc/postfix/main.cf` is owned by `root:root` (`0644`). |
| `postconf` | Binary | Invokes `/usr/sbin/postconf`. |
| `-e` | Edit Flag | Updates an existing `parameter = value` line in `/etc/postfix/main.cf` or appends it if absent. |
| `"virtual_mailbox_domains = nusantara.id"` | Key-Value Argument | Quotes prevent the shell from splitting on spaces around `=`. |

#### E. Engineering Decision Analysis
- **`postconf -e` vs. manual `echo >> main.cf`:** Appending with `echo` creates duplicate entries if the parameter already exists (often set by Debian's `postfix` package installer, e.g., `mydestination`). `postconf -e` replaces in-place cleanly.
- **Read-only inspection flags:** `postconf -n` shows **only** non-default parameters; `postconf -d` shows compiled-in defaults; `postconf -M` dumps `master.cf` services; `postconf -m` lists supported lookup table drivers (`ldap`, `hash`, `lmdb`, etc.).

#### F. I/O Semantics
- **stdin:** Not read.
- **stdout:** Prints queried parameters (for `-n`, `-d`, `-m`, `-M`) or nothing (for `-e`).
- **stderr:** Prints warnings for unknown parameter names (`postconf: warning: ...: unknown parameter`) or permission errors.
- **Exit Codes:** `0` = success; `1` = invalid option, unreadable config, or permission denied.

#### G. Reproducible Execution & Observation
```bash
postconf -m | grep -w ldap
sudo postconf -e "virtual_mailbox_domains = nusantara.id"
postconf -n | grep virtual_mailbox_domains
```
Expected: `ldap` appears in `postconf -m`, and `postconf -n` prints `virtual_mailbox_domains = nusantara.id`.

#### H. Variations & Counterexamples
- **Shell `$` Expansion Pitfall:** Running `sudo postconf -e "myorigin = $mydomain"` (un-escaped `$mydomain` inside double quotes) causes Bash to expand `$mydomain` to an empty string! Always escape `\$mydomain` or use single quotes: `'myorigin = $mydomain'`.
- **Counterexample (Forgetting Reload):** `postconf -e` writes to disk; running `master`/`smtpd` daemons do **not** see the change until `postfix reload` (or `systemctl reload postfix`).

#### I. Verification & Troubleshooting
- Always run `sudo postfix check` after `postconf -e` edits, then `postconf -n` to confirm effective values.

#### J. Discovery & Transfer
- `man 1 postconf`, `man 5 postconf` (lists every Postfix parameter and its default).

---

### Command 2: `postmap` — Test Lookup Tables Without Sending Mail

#### A. Problem & Motivation
Debugging LDAP `query_filter` syntax by sending test emails through `smtpd` $\rightarrow$ `cleanup` $\rightarrow$ `qmgr` is slow and noisy. `postmap -q` invokes Postfix's exact `postfix-ldap.so` driver directly from the CLI so you can test `boaz@nusantara.id` and negative cases in milliseconds.

#### B. Command Identity
- **Binary:** `/usr/sbin/postmap` (package `postfix`)
- **Role:** Postfix lookup table builder (for `hash:`/`lmdb:` files) and query tester (`-q` for any map type including `ldap:`).

#### C. Syntax Grammar
```text
postmap -q <search-key> <map-type>:<map-file>
```

#### D. Token-by-Token Explanation
```bash
sudo postmap -q boaz@nusantara.id ldap:/etc/postfix/ldap-vmailbox.cf
```
| Token | Role | Mechanism / Meaning |
| :--- | :--- | :--- |
| `sudo` | Privilege Wrapper | Needed because `/etc/postfix/ldap-vmailbox.cf` is `0640 root:postfix` (contains `bind_pw`). |
| `postmap` | Binary | Invokes `/usr/sbin/postmap`. |
| `-q` | Query Flag | Queries the specified table for an exact match of the key and prints the mapped value to `stdout`. |
| `boaz@nusantara.id` | Search Key | Substituted into `%s` inside `query_filter` in `ldap-vmailbox.cf`. |
| `ldap:/etc/postfix/ldap-vmailbox.cf` | Map Specifier | `ldap:` selects `/usr/lib/postfix/postfix-ldap.so`; the path points to the LDAP config. |

#### E. Engineering Decision Analysis
- **Why `postmap -q` instead of `ldapsearch` alone?** `ldapsearch` proves OpenLDAP works, but `postmap -q` proves *Postfix's* `postfix-ldap.so` library is installed, can read `ldap-vmailbox.cf`, and formats `result_format = %s/Maildir/` correctly.

#### F. I/O Semantics
- **stdin:** Not read (unless `-q -` is used for batch stdin queries).
- **stdout:** Prints the resolved value (e.g., `boaz/Maildir/`) if found; empty if not found.
- **stderr:** Prints LDAP bind/connection errors (e.g., `dict_ldap_connect: Unable to bind...`).
- **Exit Codes:** `0` = key found; `1` = key not found (or lookup error).

#### G. Reproducible Execution & Observation
```bash
sudo postmap -q boaz@nusantara.id ldap:/etc/postfix/ldap-vmailbox.cf
# Output: boaz/Maildir/ (exit 0)
sudo postmap -q nonexistent@nusantara.id ldap:/etc/postfix/ldap-vmailbox.cf
echo $?
# Output: 1 (no stdout)
```

#### H. Variations & Counterexamples
- **Verbose LDAP Debugging:** `sudo postmap -v -q boaz@nusantara.id ldap:/etc/postfix/ldap-vmailbox.cf` prints the exact LDAP bind DN, search filter, and returned attributes.
- **Counterexample (Running without `sudo`):** Fails with `open /etc/postfix/ldap-vmailbox.cf: Permission denied` because the file is `0640 root:postfix`.

#### I. Verification & Troubleshooting
- Exit code `1` with empty `stderr` means the LDAP query succeeded but matched 0 entries (check `memberOf` or `mail` attribute). Exit code `1` with `stderr` output means a bind/network/syntax error.

#### J. Discovery & Transfer
- `man 1 postmap`, `man 5 ldap_table`.

---

### Command 3: `postqueue` — Inspect and Control the Postfix Mail Queue

#### A. Problem & Motivation
When Dovecot LMTP is temporarily down or DNS fails, Postfix does not drop accepted messages—it moves them to the `deferred` queue. Engineers need a safe, non-destructive way to inspect queued messages, see *why* delivery was deferred, and force an immediate retry once the underlying fault is fixed.

#### B. Command Identity
- **Binary:** `/usr/sbin/postqueue` (package `postfix`; `mailq` is a symlink/alias to `postqueue -p`)
- **Role:** Unprivileged user-facing interface to Postfix's queue manager (`qmgr` / `showq`).

#### C. Syntax Grammar
```text
postqueue -p | -f | -i <queue-id> | -j
```

#### D. Token-by-Token Explanation
```bash
postqueue -p
```
| Token | Role | Mechanism / Meaning |
| :--- | :--- | :--- |
| `postqueue` | Binary | Invokes `/usr/sbin/postqueue` (connects to `showq` / `qmgr` sockets). |
| `-p` | Print Flag | Prints the traditional `mailq`-style summary of all messages in `active`, `deferred`, and `hold` queues, including sender, recipient, and deferral reason. |

#### E. Engineering Decision Analysis
- **`postqueue -p` vs. `ls /var/spool/postfix/deferred`:** Queue files are binary-structured records (`qmgr` internal format) spread across hashed subdirectories. `postqueue -p` (or `postqueue -j` for JSON output) safely decodes sender, size, queue ID, and error reason via the `showq` daemon.

#### F. I/O Semantics
- **stdin:** Not read.
- **stdout:** Prints `Mail queue is empty` or a table of Queue IDs, sizes, timestamps, and `(reason)`.
- **stderr:** Errors if Postfix `master` is stopped (`postqueue: warning: Mail system is down`).
- **Exit Codes:** `0` = queue queried/flushed; non-zero on fatal socket error.

#### G. Reproducible Execution & Observation
```bash
postqueue -p
# If deferred messages exist after fixing Dovecot LMTP:
sudo postqueue -f
```

#### H. Variations & Counterexamples
- **`postqueue -j`:** Outputs one JSON object per queued message—ideal for scripting/monitoring.
- **`sudo postqueue -f`:** Flushes the entire queue (asks `qmgr` to retry all deferred mail immediately).
- **Counterexample (`rm -rf /var/spool/postfix/deferred/*`):** Never manually `rm` queue files while Postfix is running; use `sudo postsuper -d <QUEUE_ID>` to delete a stuck message safely.

#### I. Verification & Troubleshooting
- After `sudo postqueue -f`, re-run `postqueue -p` and tail `journalctl -u postfix` to confirm `status=sent (250 2.0.0 ...)` via LMTP.

#### J. Discovery & Transfer
- `man 1 postqueue`, `man 1 postsuper`.

---

### Command 4: `swaks` — End-to-End Authenticated Submission Test

#### A. Problem & Motivation
Testing SMTP port 587 with raw `telnet` or `openssl s_client` requires manually base64-encoding `AUTH PLAIN` strings and typing SMTP commands under tight timeouts. `swaks` (*Swiss Army Knife for SMTP*) automates `EHLO` $\rightarrow$ `STARTTLS` $\rightarrow$ `AUTH PLAIN` $\rightarrow$ `MAIL FROM` $\rightarrow$ `RCPT TO` $\rightarrow$ `DATA` in one reproducible command and prints the exact protocol transcript.

#### B. Command Identity
- **Binary:** `/usr/bin/swaks` (package `swaks`, Perl-based)
- **Role:** Scriptable SMTP/ESMTP diagnostic client.

#### C. Syntax Grammar
```text
swaks --to <addr> --from <addr> --server <host> --port <port> [--tls] [--auth <mech> --auth-user <user> --auth-password <pass>]
```

#### D. Token-by-Token Explanation
```bash
swaks --to budi@nusantara.id --from boaz@nusantara.id \
  --server int-mail.nusantara.id --port 587 --tls \
  --auth PLAIN --auth-user boaz --auth-password 'LabPassword'
```
| Token | Role | Mechanism / Meaning |
| :--- | :--- | :--- |
| `swaks` | Binary | Invokes `/usr/bin/swaks`. |
| `--to budi@nusantara.id` | Envelope & Header | Sets SMTP `RCPT TO:<budi@nusantara.id>` and `To:` header. |
| `--from boaz@nusantara.id` | Envelope & Header | Sets SMTP `MAIL FROM:<boaz@nusantara.id>` and `From:` header. |
| `--server int-mail.nusantara.id` | Target Host | TCP destination hostname/IP. |
| `--port 587` | Target Port | Connects to MSA Submission (587) instead of default port 25. |
| `--tls` | Upgrade Flag | Issues `STARTTLS` after `EHLO`, performs TLS handshake, then re-issues `EHLO`. |
| `--auth PLAIN` | SASL Mechanism | Sends `AUTH PLAIN <base64(\0user\0pass)>` over the encrypted TLS stream. |
| `--auth-user boaz` | Credential | Username forwarded by Postfix to Dovecot SASL (`private/auth`). |
| `--auth-password '...'` | Credential | Password for `boaz` (single-quoted to protect special characters like `!` from Bash). |

#### E. Engineering Decision Analysis
- **Why `--tls` instead of `--tlsc`?** Port 587 (`submission`, RFC 6409) uses **explicit TLS** (`STARTTLS` upgrade after plaintext `EHLO`), whereas port 465 (`submissions`, RFC 8314) uses implicit TLS (`--tlsc`). Using `--tlsc` on port 587 hangs waiting for a ServerHello while Postfix waits for `EHLO`.

#### F. I/O Semantics
- **stdin:** Not read (unless `--body -` is passed).
- **stdout:** Prints the full bidirectional SMTP transcript (`=== Trying...`, `<- 220`, `-> EHLO`, `-> STARTTLS`, `TLS started`, `-> AUTH PLAIN`, `<- 235 2.7.0 Authentication successful`, `<- 250 2.0.0 Ok: queued as ...`).
- **Exit Codes:** `0` = message accepted (`250 Ok`); non-zero (e.g., `24` auth failed, `27` RCPT rejected, `29` TLS error) on protocol failure.

#### G. Reproducible Execution & Observation
```bash
swaks --to budi@nusantara.id --from boaz@nusantara.id \
  --server int-mail.nusantara.id --port 587 --tls \
  --auth PLAIN --auth-user boaz --auth-password 'LabPassword' \
  --header "Subject: LKS M11 Test" --body "Postfix -> Dovecot LMTP OK"
```
Observe `235 2.7.0 Authentication successful` and `250 2.0.0 Ok: queued as <QUEUE_ID>`.

#### H. Variations & Counterexamples
- **TLS Certificate Inspection:** `openssl s_client -connect int-mail.nusantara.id:587 -starttls smtp -servername int-mail.nusantara.id </dev/null` verifies certificate chain and SNI independently of `swaks`.
- **Counterexample (Omitting `--tls` on port 587):** Postfix rejects `AUTH` before `STARTTLS` because `master.cf` sets `-o smtpd_tls_auth_only=yes` and `-o smtpd_tls_security_level=encrypt` (`530 5.7.0 Must issue a STARTTLS command first`).

#### I. Verification & Troubleshooting
- If `swaks` fails at `AUTH PLAIN` with `535 5.7.8 Error: authentication failed`, check Dovecot `auth` (`doveadm auth test`) and `/var/spool/postfix/private/auth` permissions.

#### J. Discovery & Transfer
- `man 1 swaks`, `swaks --help`.

---

## H. Configuration Anatomy

Postfix configuration spans three files with distinct grammars: `/etc/postfix/main.cf`, `/etc/postfix/master.cf`, and `/etc/postfix/ldap-vmailbox.cf`.

### 1. Character-Level Grammar

#### A. `/etc/postfix/main.cf` & `/etc/postfix/ldap-vmailbox.cf` (`key = value` format)
| Character / Token | Syntax Role | Behavior & Common Pitfalls |
| :--- | :--- | :--- |
| `#` | Comment | Must be at the **start of a line** (`# comment`). Inline `#` at the end of a value line is treated as **part of the value**, NOT a comment! |
| `=` | Assignment | Separates parameter name from value (`key = value`). Spaces around `=` are optional. |
| Leading ` ` or `\t` | Line Continuation | Any line starting with whitespace is appended to the **previous** parameter's value. Never indent standalone parameters! |
| `$` | Variable Expansion | `$mydomain` expands to the value of `mydomain` (lazy evaluation). In shell commands (`postconf -e`), escape as `\$mydomain`. |
| `,` or ` ` | List Separator | Multi-value parameters (`smtpd_recipient_restrictions`) accept commas or whitespace. |
| `%s` | LDAP Query Placeholder | In `ldap-vmailbox.cf`, `%s` is replaced by the full lookup key (`boaz@nusantara.id`) in `query_filter`, and by the `result_attribute` (`boaz`) in `result_format`. |

#### B. `/etc/postfix/master.cf` (8-Column Fixed Positional Table)
Each service line has **exactly 8 whitespace-separated columns**:
```text
# service   type  private  unpriv  chroot  wakeup  maxproc  command + args
submission  inet  n        -       y       -       -        smtpd
  -o syslog_name=postfix/submission
  -o smtpd_tls_security_level=encrypt
```
| Character / Token | Syntax Role | Behavior & Common Pitfalls |
| :--- | :--- | :--- |
| `-` | Default Placeholder | Uses Postfix's compiled-in default for that column (`private=y`, `unpriv=y`, `chroot=y`, `wakeup=never`, `maxproc=100`). |
| `y` / `n` | Boolean Flag | `n` in `private` is required for `inet` services; `y` in `chroot` confines `smtpd` to `/var/spool/postfix/`. |
| Leading spaces + `-o` | Per-Service Override | Indented lines pass `-o param=value` to that daemon only. **No spaces** are allowed around `=` inside `-o param=value` (use commas or `${var}` if a value needs spaces). |

### 2. Semantic Level: Parser Lifecycle, Scope, Precedence & Reload
1. **Precedence Hierarchy (Highest to Lowest):**
   - `master.cf` `-o param=value` overrides (scoped to that service, e.g., `submission` sets `smtpd_tls_security_level=encrypt` while port 25 uses `may`).
   - `/etc/postfix/main.cf` (global; if a parameter appears twice, the **last** occurrence wins).
   - Compiled-in Postfix defaults (`postconf -d`).
2. **Validation:** `sudo postfix check` validates syntax, `master.cf` column counts, and queue directory permissions without touching running daemons.
3. **Reload vs. Restart:**
   - `systemctl reload postfix` (`postfix reload`): Signals `master` to re-read `main.cf` and `master.cf` gracefully. Active `smtpd` workers finish their current session; new connections get the new config.
   - Changing `inet_interfaces`, `inet_protocols`, or adding/removing `master.cf` port bindings requires `systemctl restart postfix`.
4. **Security:** `/etc/postfix/ldap-vmailbox.cf` contains `bind_pw` in plaintext and **must** be `0640 root:postfix` so `proxymap`/`trivial-rewrite` can read it while unprivileged local users cannot.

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

##### Directive-by-Directive Engineering Breakdown (`main.cf` & `master.cf`)

1. **`myhostname = int-mail.nusantara.id` & `mydomain = nusantara.id`**
   - **What it controls:** Sets the fully qualified domain name and default internet domain of the mail server.
   - **Operational meaning:** `myhostname` determines the host identity announced in the SMTP greeting banner (`220 int-mail.nusantara.id ESMTP Postfix`) and outgoing `HELO`/`EHLO` commands. Remote MTAs verify this name against DNS PTR records (RFC 5321).
   - **Default behavior:** If unset, defaults to `gethostname()`.

2. **`mydestination` vs `virtual_mailbox_domains`**
   - **The Critical Postfix Namespace Conflict:**
     - `mydestination = localhost`: Defines domains delivered to local UNIX `/etc/passwd` accounts via the `local(8)` delivery agent.
     - `virtual_mailbox_domains = nusantara.id`: Defines domains whose users are looked up via virtual tables (`virtual_mailbox_maps`) and delivered via `virtual_transport`.
   - **THE FATAL TRAP:** If `nusantara.id` is mistakenly added to `mydestination`, Postfix will bypass LDAP and attempt to find a local Linux user named `boaz` in `/etc/passwd`. When not found, it immediately bounces the mail with `550 5.1.1 User unknown in local recipient table`!

3. **`virtual_transport = lmtp:unix:private/dovecot-lmtp`**
   - **What it controls:** Delivery agent delegated to store incoming email into user mailboxes.
   - **Why LMTP over UNIX socket:** Local Mail Transfer Protocol (RFC 2033) over a local domain socket avoids the heavy process-forking overhead of legacy `deliver` programs, allows Dovecot to update Maildir index caches instantly, and provides per-recipient return status codes during multi-recipient deliveries.

4. **`virtual_mailbox_maps = ldap:/etc/postfix/ldap-vmailbox.cf`**
   - **What it controls:** Recipient validation lookup table.
   - **Operational constraint:** Postfix queries OpenLDAP during the SMTP `RCPT TO` phase. If the recipient email does not exist in LDAP, Postfix rejects the transaction immediately (`550 5.1.1 User unknown in virtual mailbox table`), completely eliminating backscatter spam.

5. **`smtpd_sasl_type = dovecot` & `smtpd_sasl_path = private/auth`**
   - **What it controls:** SASL authentication backend.
   - **Socket path mechanics:** Postfix chroots daemons to `/var/spool/postfix/` by default. The relative path `private/auth` refers to `/var/spool/postfix/private/auth`, connecting directly to Dovecot's authentication listener without crossing network sockets.

6. **`smtpd_recipient_restrictions`**
   - **Evaluation pipeline:** `permit_sasl_authenticated, permit_mynetworks, reject_unauth_destination`
   - **Order of operations:**
     1. `permit_sasl_authenticated`: Allows clients that proved their identity via SASL (e.g. Roundcube webmail).
     2. `permit_mynetworks`: Allows trusted IP subnets (`127.0.0.0/8`, `10.0.1.0/24`).
     3. `reject_unauth_destination`: Crucial defense rule. Rejects any mail whose destination domain is not listed in `virtual_mailbox_domains` or `mydestination`.
   - **FATAL RELAY LEAK:** Omitting `reject_unauth_destination` turns the server into an Open Relay, allowing any external host to route spam across the Internet through your server!

7. **`master.cf`: `submission inet n - y - - smtpd`**
   - **What it controls:** Port 587 dedicated submission service for client mail user agents.
   - **Parameter overrides:**
     - `-o smtpd_tls_security_level=encrypt`: Enforces mandatory STARTTLS encryption before any credentials can be sent.
     - `-o smtpd_sasl_auth_enable=yes`: Requires users to authenticate before sending mail.

---

#### Meaningful Variations & Troubleshooting

- **Submission vs SMTPS:** Port 587 uses STARTTLS (starts cleartext, upgrades via TLS handshake). Port 465 (SMTPS) establishes TLS immediately upon TCP connection (`smtpd_tls_wrappermode=yes`).
- **Verifying LDAP Maps from CLI:** Always verify virtual mailbox lookups using `postmap`:
  `postmap -q "boaz.salossa@nusantara.id" ldap:/etc/postfix/ldap-vmailbox.cf`

| Misconfiguration Pattern | Failure Type | Observable Error / Diagnostic Symptom | Root Cause & Exact Fix |
| :--- | :--- | :--- | :--- |
| `nusantara.id` present in `mydestination` | Delivery Bounce | `550 5.1.1 <boaz.salossa@nusantara.id>: Recipient address rejected: User unknown in local recipient table` | Postfix routed virtual recipient to local Unix delivery. Fix: Set `mydestination = localhost` and put `nusantara.id` only in `virtual_mailbox_domains`. |
| `private/auth` socket unreachable | SASL Auth Failure | Mail client: `535 5.7.8 Error: authentication failed`; Postfix log: `warning: SASL: Connect to private/auth failed` | Dovecot auth socket missing or permissions incorrect. Fix: Verify Dovecot `service auth` creates `/var/spool/postfix/private/auth` with mode `0660`. |
| Missing `reject_unauth_destination` | Open Relay Vulnerability | Server accepts and relays mail destined for external domains (`@gmail.com`) from unauthorized clients. | Incomplete recipient restrictions. Fix: Append `reject_unauth_destination` at the end of `smtpd_recipient_restrictions`. |
| Unprotected `ldap-vmailbox.cf` permissions | Credential Exposure | Security audit flag: LDAP service password exposed to unprivileged users. | World-readable configuration file. Fix: `chmod 640 /etc/postfix/ldap-vmailbox.cf && chown root:postfix /etc/postfix/ldap-vmailbox.cf`. |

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
Validate and restart:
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
   postqueue -p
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
- **Debian 12 Man Pages:** `man 5 postconf`, `man 8 master`, `man 1 postmap`, `man 1 postqueue`, `man 1 swaks`
