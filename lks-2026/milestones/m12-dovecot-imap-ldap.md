# Milestone 12: Dovecot IMAPS, LDAP `passdb`/`userdb`, SASL & LMTP

- **Target Host:** `int-mail.nusantara.id` (`vmbr3=INT`)
- **Primary Lab OS:** Debian 12 (Bookworm)
- **Domain:** `nusantara.id`
- **Prerequisite Milestones:** M11 (Postfix MTA with `vmail` UID/GID `5000` and `/var/mail/vhosts/nusantara.id/`, OpenLDAP `dc=nusantara,dc=id`, `mail.pem`)

---

## A. Learning Objective

By the end of this milestone, you will deploy and verify **Dovecot** on `int-mail.nusantara.id` to serve encrypted **IMAPS (port 993)**, authenticate users against **OpenLDAP**, manage virtual **Maildir** storage under the `vmail` identity, and expose **SASL** and **LMTP** UNIX sockets for Postfix. Specifically, you will:

1. Configure Dovecot IMAPS on **port 993** with mandatory TLS using `mail.pem`.
2. Implement LDAP **`passdb`** and **`userdb`** lookups using `uid=svc-mail,ou=services,dc=nusantara,dc=id`, allowing login by `uid` (`boaz`, `budi`) or `mail` attribute (`boaz@nusantara.id`), while restricting access strictly to members of the `mail` group.
3. Map all virtual users to UID/GID `5000` (`vmail`) and Maildir path `/var/mail/vhosts/%d/%n/Maildir`.
4. Expose `/var/spool/postfix/private/auth` (SASL) and `/var/spool/postfix/private/dovecot-lmtp` (LMTP) so Postfix (M11) completes end-to-end authenticated submission and local delivery.
5. Validate authentication, user attributes, and mailbox contents using `doveadm`, `doveconf`, and `openssl s_client`.

---

## B. Prerequisites & Lab Context

| Component | Expected State | Verification |
| :--- | :--- | :--- |
| **`vmail` User & Group** | UID `5000`, GID `5000`, owns `/var/mail/vhosts/nusantara.id` on `int-mail` (`vmbr3=INT`) | `id vmail` |
| **Postfix MTA (M11)** | Configured for `virtual_transport = lmtp:unix:private/dovecot-lmtp` and `smtpd_sasl_path = private/auth` | `postconf -n \| grep -E 'virtual_transport\|sasl'` |
| **OpenLDAP** | `uid=svc-mail,ou=services,dc=nusantara,dc=id` can search `ou=users,dc=nusantara,dc=id`; `boaz` and `budi` have `mail` attribute (`boaz@nusantara.id`, `budi@nusantara.id`) and belong to `cn=mail,ou=groups,dc=nusantara,dc=id` | `ldapsearch -x -H ldap://ldap.nusantara.id -D "uid=svc-mail,ou=services,dc=nusantara,dc=id" -W -b "ou=users,dc=nusantara,dc=id" "(uid=boaz)" mail memberOf` |
| **TLS Certificate** | `/etc/ssl/mail/mail.pem` present | `ls -l /etc/ssl/mail/mail.pem` |

---

## C. Core Concepts & Protocol Fundamentals

### Progressive Mental Model: Authentication vs. Storage vs. IPC
1. **Level 1 (Two Distinct Questions at Login):** When `boaz` connects to IMAPS port 993, Dovecot must answer two separate questions: *Is this password valid?* (`passdb`) and *Where on disk does this user's mailbox live, and under which OS UID/GID should I read/write it?* (`userdb`).
2. **Level 2 (Centralized Auth Broker):** Postfix (port 587) also needs to verify `boaz`'s password for SMTP AUTH, and it needs to deliver accepted messages into `boaz`'s Maildir. Instead of duplicating LDAP password-bind logic inside Postfix, Dovecot exposes two UNIX domain sockets inside Postfix's chroot (`/var/spool/postfix/private/auth` for SASL and `private/dovecot-lmtp` for LMTP).
3. **Level 3 (Least-Privilege Filesystem Isolation):** All virtual mailboxes live under `/var/mail/vhosts/nusantara.id/` owned by `vmail:vmail` (`5000:5000`). Even though Dovecot's master process starts as `root`, individual `imap` and `lmtp` worker processes drop privileges to UID/GID `5000` before touching any email file.

### 1. Engineering Trade-Off: LDAP Auth (`auth-ldap.conf.ext`) vs. Local `/etc/passwd` (`auth-system.conf.ext`)
| Dimension | Local System Auth (`/etc/passwd` + PAM) | OpenLDAP (`auth_bind = yes` — **Chosen**) |
| :--- | :--- | :--- |
| **Identity Source** | Per-host `/etc/passwd` & `/etc/shadow` | Centralized `dc=nusantara,dc=id` directory |
| **Access Control** | Any local user with a shell/password | Restricted via LDAP `memberOf=cn=mail,ou=groups,...` |
| **Password Verification** | Local hash check | Dovecot re-binds to OpenLDAP as the user's DN (`auth_bind = yes`), so password hashes never leave OpenLDAP |
| **Scaling** | Does not scale across multiple servers | Single source of truth for mail, webmail, and other services |

### 2. Engineering Trade-Off: IMAPS (993) vs. IMAP+STARTTLS (143) vs. POP3 (110/995)
- **IMAPS (Port 993 — Chosen):** Implicit TLS from byte zero (RFC 8314). Eliminates plaintext downgrade attacks and works natively with Roundcube (`ssl://int-mail.nusantara.id:993`). Disabling port 143 (`port = 0`) reduces attack surface.
- **IMAP (Port 143):** Starts plaintext and upgrades via `STARTTLS`. Unnecessary when modern clients support implicit TLS on 993.
- **POP3 (Port 110 / 995):** Legacy download-and-delete protocol; lacks server-side folder synchronization required by webmail and multi-device clients.

### 3. Dovecot `passdb` vs. `userdb` & Template Variables (`%u`, `%n`, `%d`)
- **`%u`:** Full username as supplied (or rewritten by `passdb`/`userdb`), e.g., `boaz@nusantara.id`.
- **`%n`:** User part before `@`, e.g., `boaz`.
- **`%d`:** Domain part after `@`, e.g., `nusantara.id`.

> [!IMPORTANT]
> If a user logs in with `uid` (`boaz` — no `@nusantara.id`), `%d` is empty unless you set `auth_default_realm = nusantara.id` **or** map `mail=user` in `pass_attrs` / `user_attrs` so Dovecot normalizes the username to `boaz@nusantara.id`! Doing **both** guarantees `%d` always resolves to `nusantara.id` and `%n` to `boaz`.

---

## D. Architecture & Data Flow

```mermaid
sequenceDiagram
    participant Client as MUA / Roundcube
    participant IMAP as Dovecot imap-login (:993 TLS)
    participant Auth as Dovecot auth
    participant LDAP as OpenLDAP (dc=nusantara,dc=id)
    participant Maildir as /var/mail/vhosts/nusantara.id/boaz/Maildir

    Client->>IMAP: TLS Handshake (mail.pem)
    Client->>IMAP: a1 LOGIN boaz <password>
    IMAP->>Auth: Verify credentials
    Auth->>LDAP: Bind as svc-mail, search (&(uid=boaz)(memberOf=cn=mail,...))
    LDAP-->>Auth: Return DN + mail=boaz@nusantara.id
    Auth->>LDAP: Re-bind as user DN with <password> (auth_bind=yes)
    LDAP-->>Auth: Bind Success
    Auth-->>IMAP: OK (user=boaz@nusantara.id, uid=5000, gid=5000)
    IMAP->>Maildir: Open INBOX as vmail (5000:5000)
    IMAP-->>Client: a1 OK Logged in
```

---

## E. Dependencies & Package Inventory

| Package (Debian 12) | Purpose | Key Files / Binaries |
| :--- | :--- | :--- |
| `dovecot-core` | Core Dovecot master, auth, LMTP, `doveadm` CLI | `/usr/sbin/dovecot`, `/usr/bin/doveadm`, `/usr/bin/doveconf` |
| `dovecot-imapd` | IMAP/IMAPS protocol daemon (`imap-login`, `imap`) | `/etc/dovecot/conf.d/20-imap.conf` |
| `dovecot-lmtpd` | Local Mail Transfer Protocol daemon for Postfix delivery | `/etc/dovecot/conf.d/20-lmtp.conf` |
| `dovecot-ldap` | LDAP driver for `passdb` and `userdb` | `/etc/dovecot/dovecot-ldap.conf.ext` |

---

## F. Filesystem Layout & Permissions

| Path | Owner : Group | Mode | Purpose |
| :--- | :--- | :--- | :--- |
| `/etc/dovecot/dovecot.conf` | `root:root` | `0644` | Main entry point; includes `conf.d/*.conf` |
| `/etc/dovecot/conf.d/10-mail.conf` | `root:root` | `0644` | `mail_location`, `mail_uid`, `mail_gid`, `first_valid_uid` |
| `/etc/dovecot/conf.d/10-ssl.conf` | `root:root` | `0644` | `ssl = required`, `ssl_cert`, `ssl_key` (`mail.pem`) |
| `/etc/dovecot/conf.d/10-auth.conf` | `root:root` | `0644` | Auth mechanisms, `auth_default_realm`, includes `auth-ldap.conf.ext` |
| `/etc/dovecot/conf.d/10-master.conf` | `root:root` | `0644` | Listeners for `imaps` (993), `lmtp`, and `auth` (Postfix SASL) |
| `/etc/dovecot/dovecot-ldap.conf.ext` | `root:dovecot` | `0640` | LDAP bind credentials (`svc-mail`), `pass_filter`, `user_filter` |
| `/var/spool/postfix/private/auth` | `postfix:postfix` | `0660` | SASL socket exposed by Dovecot `auth` for Postfix `smtpd` |
| `/var/spool/postfix/private/dovecot-lmtp` | `postfix:postfix` | `0660` | LMTP socket exposed by Dovecot `lmtp` for Postfix `lmtp` |
| `/var/mail/vhosts/nusantara.id/{boaz,budi}/Maildir` | `vmail:vmail` | `0700` | User Maildir trees auto-created on first LMTP delivery or IMAP login |

---

## G. Command Anatomy

The `doveadm` suite is Dovecot's unified administration CLI. Below, `doveadm` subcommands and `doveconf` are analyzed using the **10-part Command Pedagogy (A–J)**.

### Command 1: `doveadm auth test` — Test `passdb` Authentication Directly

#### A. Problem & Motivation
When Roundcube or Thunderbird reports `Login failed`, the fault could be in TLS, Nginx, PHP-FPM, IMAP protocol parsing, or LDAP `passdb`. `doveadm auth test` bypasses the network and IMAP layer completely, talking directly to Dovecot's `auth` worker over its internal UNIX socket to verify `passdb` + LDAP bind.

#### B. Command Identity
- **Binary:** `/usr/bin/doveadm` (package `dovecot-core`)
- **Subcommand:** `auth test`
- **Role:** Direct `passdb` credential verification tool.

#### C. Syntax Grammar
```text
doveadm auth test [-x <auth_info>] <user> [<password>]
```

#### D. Token-by-Token Explanation
```bash
sudo doveadm auth test boaz 'UserPassword'
```
| Token | Role | Mechanism / Meaning |
| :--- | :--- | :--- |
| `sudo` | Privilege Wrapper | Elevates to `root` to connect to Dovecot's privileged `/run/dovecot/auth-client` or `doveadm` socket. |
| `doveadm` | Binary | Invokes `/usr/bin/doveadm`. |
| `auth test` | Subcommand | Exercises Dovecot's `auth` daemon (`passdb` lookup + `auth_bind` credential check). |
| `boaz` | Username | Input username (`%n` = `boaz`; with `auth_default_realm = nusantara.id`, `%d` = `nusantara.id`). |
| `'UserPassword'` | Password | Cleartext password tested against LDAP bind (single-quoted to protect shell metacharacters like `!` or `$`). |

#### E. Engineering Decision Analysis
- **Why `doveadm auth test` before `openssl s_client`?** Isolates LDAP `pass_filter` and `dnpass` issues before introducing TLS or IMAP protocol framing. If `doveadm auth test` fails, IMAPS and Postfix SASL will both fail.

#### F. I/O Semantics
- **stdin:** Prompts for password interactively if omitted on the command line (safer for avoiding shell history exposure).
- **stdout:** Prints `passdb: boaz auth succeeded` + `extra fields: user=boaz@nusantara.id`.
- **stderr:** Prints `passdb: boaz auth failed` on bad password or missing `mail` group membership.
- **Exit Codes:** `0` = authentication succeeded; `67` (`EX_NOUSER` / auth failure) or `75` (`EX_TEMPFAIL` if LDAP unreachable).

#### G. Reproducible Execution & Observation
```bash
sudo doveadm auth test boaz 'BOAZ_PASSWORD'
sudo doveadm auth test budi@nusantara.id 'BUDI_PASSWORD'
```
Expected: `passdb: boaz auth succeeded` and `extra fields: user=boaz@nusantara.id` (proving `pass_attrs = mail=user` normalized `boaz` to `boaz@nusantara.id`).

#### H. Variations & Counterexamples
- **Interactive Password Prompt:** `sudo doveadm auth test boaz` (omits password from `ps` and `~/.bash_history`).
- **Counterexample (Testing a non-`mail` group user):** Even with the exact right LDAP password, `doveadm auth test` returns `auth failed` because `pass_filter` requires `(memberOf=cn=mail,ou=groups,dc=nusantara,dc=id)`.

#### I. Verification & Troubleshooting
- On failure, enable `auth_debug = yes` and `auth_verbose = yes` temporarily in `/etc/dovecot/conf.d/10-logging.conf`, reload Dovecot, re-run `doveadm auth test`, and read `journalctl -u dovecot -n 30`.

#### J. Discovery & Transfer
- `man 1 doveadm-auth`, `doveadm auth --help`.

---

### Command 2: `doveadm user` — Test `userdb` Resolution

#### A. Problem & Motivation
Even if `passdb` succeeds, mail delivery via LMTP (which does not authenticate with a password!) and IMAP folder opening depend on `userdb` returning the exact `uid`, `gid`, `home`, and `mail` location. `doveadm user` tests `userdb` in isolation.

#### B. Command Identity
- **Binary:** `/usr/bin/doveadm`
- **Subcommand:** `user`
- **Role:** Queries Dovecot's `userdb` (`user_filter` and `user_attrs` in `dovecot-ldap.conf.ext`).

#### C. Syntax Grammar
```text
doveadm user [-f <field>] [-u] <user-mask>
```

#### D. Token-by-Token Explanation
```bash
sudo doveadm user boaz
```
| Token | Role | Mechanism / Meaning |
| :--- | :--- | :--- |
| `sudo` | Privilege Wrapper | Connects to Dovecot `auth-userdb` socket. |
| `doveadm user` | Subcommand | Queries `userdb` without performing password verification. |
| `boaz` | User Mask | Lookup key passed to `user_filter`. |

#### E. Engineering Decision Analysis
- **Why test `doveadm user` separately from `doveadm auth test`?** Postfix LMTP only calls `userdb` (not `passdb`) when delivering incoming mail to `budi@nusantara.id`. If `user_filter` or `user_attrs` is broken, `auth test` can pass while LMTP delivery fails with `User doesn't exist`.

#### F. I/O Semantics
- **stdin:** Not read.
- **stdout:** Key-value lines: `field`, `uid 5000`, `gid 5000`, `home /var/mail/vhosts/nusantara.id/boaz`, `mail maildir:/var/mail/vhosts/nusantara.id/boaz/Maildir`.
- **stderr:** `userdb lookup: user boaz doesn't exist` if not found.
- **Exit Codes:** `0` = user found; `67` = user not found.

#### G. Reproducible Execution & Observation
```bash
sudo doveadm user boaz
```
Confirm `home` is `/var/mail/vhosts/nusantara.id/boaz` (with **no** double slash `//`!).

#### H. Variations & Counterexamples
- **Single-Field Query:** `sudo doveadm user -f mail boaz` prints only `maildir:/var/mail/vhosts/nusantara.id/boaz/Maildir`.
- **Counterexample (Double-slash bug):** Seeing `/var/mail/vhosts//boaz` means `%d` expanded to empty string because `auth_default_realm` or `mail=user` was missing.

#### I. Verification & Troubleshooting
- Compare `doveadm user boaz` output against `doveadm user boaz@nusantara.id`—both must resolve to the exact same `home` and `mail` paths.

#### J. Discovery & Transfer
- `man 1 doveadm-user`.

---

### Command 3: `doveadm mailbox list` — Inspect Virtual Mailboxes Safely

#### A. Problem & Motivation
Inspecting Maildir folders directly with `ls` does not show Dovecot's subscribed folder state or verify that Dovecot can open the mailbox as `vmail` (`5000:5000`). `doveadm mailbox list` queries Dovecot's mail storage engine directly.

#### B. Command Identity
- **Binary:** `/usr/bin/doveadm`
- **Subcommand:** `mailbox list`
- **Role:** Enumerates IMAP folders in a virtual user's mailbox.

#### C. Syntax Grammar
```text
doveadm mailbox list -u <user> [<mailbox-mask>]
```

#### D. Token-by-Token Explanation
```bash
sudo doveadm mailbox list -u boaz@nusantara.id
```
| Token | Role | Mechanism / Meaning |
| :--- | :--- | :--- |
| `sudo` | Privilege Wrapper | Allows `doveadm` to drop privileges to `vmail` (`5000`) and access `/var/mail/vhosts/...`. |
| `doveadm mailbox list` | Subcommand | Lists all folders in the user's Maildir namespace. |
| `-u boaz@nusantara.id` | User Target | Specifies which virtual user's mailbox to open. |

#### E. Engineering Decision Analysis
- **`doveadm mailbox list` vs. `ls -la /var/mail/vhosts/...`:** `doveadm` uses Dovecot's `mail_uid`/`mail_gid` and `mail_location` logic, proving end-to-end storage permissions and index health, not just raw directory existence.

#### F. I/O Semantics
- **stdout:** One folder name per line (`INBOX`, `Sent`, `Trash`, `Projects`, etc.).
- **stderr:** Permission or path errors if `vmail` lacks ownership.
- **Exit Codes:** `0` = success; non-zero on unknown user or storage I/O error.

#### G. Reproducible Execution & Observation
```bash
sudo doveadm mailbox list -u budi@nusantara.id
```
Also useful alongside `doveconf -n` (which audits active non-default config) and `openssl s_client -connect int-mail.nusantara.id:993 -servername int-mail.nusantara.id -crlf` (which tests implicit TLS IMAPS with `\r\n` line endings).

#### H. Variations & Counterexamples
- **Fetch Message Headers:** `sudo doveadm fetch -u budi@nusantara.id "hdr.subject text" mailbox INBOX ALL` inspects delivered messages without a GUI client.
- **Counterexample (Omitting `-u`):** Without `-u`, `doveadm` looks up the current shell user (`root`), which is not in LDAP and fails.

#### I. Verification & Troubleshooting
- If `doveadm mailbox list` reports `mkdir(/var/mail/vhosts/...) failed: Permission denied`, check `ls -ld /var/mail/vhosts/nusantara.id` (`vmail:vmail`).

#### J. Discovery & Transfer
- `man 1 doveadm-mailbox`, `man 1 doveadm-fetch`, `man 1 doveconf`.

---

## H. Configuration Anatomy

Dovecot splits configuration across `/etc/dovecot/dovecot.conf`, `/etc/dovecot/conf.d/10-*.conf`, and `/etc/dovecot/dovecot-ldap.conf.ext`.

### 1. Character-Level Grammar
| Character / Token | Syntax Role | Behavior & Common Pitfalls |
| :--- | :--- | :--- |
| `{` and `}` | Block Delimiters | Group nested configuration scopes (`service auth { unix_listener ... { ... } }`). Opening `{` must be preceded by whitespace; every `{` must have a matching `}`. |
| `=` | Assignment Operator | Assigns value (`mail_uid = 5000`). In `dovecot-ldap.conf.ext` `user_attrs`, a **leading `=`** (`=uid=5000`) means *static literal assignment* rather than reading an LDAP attribute, whereas `mail=user` maps the LDAP `mail` attribute to Dovecot's `user` field! |
| `<` | File-Content Inclusion | `ssl_cert = </etc/ssl/mail/mail.pem` tells Dovecot to **read the file's contents**. Omitting `<` makes Dovecot try to parse the literal string `"/etc/ssl/mail/mail.pem"` as a PEM certificate and crash! |
| `!include` / `!include_try` | File Inclusion | `!include conf.d/*.conf` loads matching files inline; `!include_try` ignores missing files. |
| `#` | Comment Delimiter | Comments out the rest of the line (`#!include auth-system.conf.ext`). |
| `%u`, `%n`, `%d` | Template Variables | Expanded at runtime from the login username (`%u` = full, `%n` = local part, `%d` = domain). |
| `,` | Attribute List Separator | Separates attribute mappings in `user_attrs` (`=home=...,=uid=5000,=gid=5000,mail=user`). |

### 2. Semantic Level: Parser Lifecycle, Scope, Precedence & Reload
1. **Lexicographical Merge Order:** `/etc/dovecot/dovecot.conf` runs `!include conf.d/*.conf` in **lexicographical order** (`10-auth.conf`, `10-mail.conf`, `10-master.conf`, `10-ssl.conf`, `20-imap.conf`, `20-lmtp.conf`, ...). Later assignments override earlier ones.
2. **Protocol/Service Scope:** Settings inside `protocol imap { ... }` or `service lmtp { ... }` override global settings for that daemon only.
3. **Validation:** `sudo doveconf -n >/dev/null` parses the entire merged tree and exits non-zero on any syntax error or missing `<` file.
4. **Reload vs. Restart:**
   - `systemctl reload dovecot` reloads settings for new connections.
   - Modifying socket listeners in `10-master.conf` (ports, UNIX socket paths, `mode`/`user`/`group`) requires `systemctl restart dovecot`.
5. **Security:** `/etc/dovecot/dovecot-ldap.conf.ext` holds `dnpass` in plaintext and **must** be `0640 root:dovecot`.

### 3. Key Configuration Directives
| File | Directive | Lab Value | Purpose |
| :--- | :--- | :--- | :--- |
| `10-mail.conf` | `mail_location` | `maildir:/var/mail/vhosts/%d/%n/Maildir` | Storage format and path template |
| `10-mail.conf` | `mail_uid` / `mail_gid` | `5000` / `5000` | OS UID/GID (`vmail`) used for all mailbox I/O |
| `10-mail.conf` | `first_valid_uid` | `5000` | Allows Dovecot to run mail processes as UID 5000 |
| `10-ssl.conf` | `ssl` | `required` | Rejects plaintext IMAP connections |
| `10-ssl.conf` | `ssl_cert` / `ssl_key` | `</etc/ssl/mail/mail.pem` | Server cert and private key |
| `10-auth.conf` | `auth_mechanisms` | `plain login` | SASL mechanisms (safe because TLS is required) |
| `10-auth.conf` | `auth_default_realm` | `nusantara.id` | Appends `@nusantara.id` when user logs in as `boaz` |
| `dovecot-ldap.conf.ext` | `auth_bind` | `yes` | Dovecot binds to LDAP as the user to verify password |
| `dovecot-ldap.conf.ext` | `pass_filter` | `(&(objectClass=inetOrgPerson)(|(uid=%n)(mail=%u))(memberOf=cn=mail,ou=groups,dc=nusantara,dc=id))` | Allows `uid` or `mail` login, restricted to `mail` group |

##### Directive-by-Directive Engineering Breakdown (Dovecot Stack)

1. **`mail_location = maildir:/var/mail/vhosts/%d/%n/Maildir`**
   - **What it controls:** Sets the storage engine format and path template for virtual mailboxes.
   - **Format mechanics:** `maildir:` creates an RFC-compliant directory structure containing `cur/`, `new/`, and `tmp/` subdirectories. Unlike legacy monolithic `mbox` files where concurrent reads/writes risk file corruption and lock contention, Maildir stores each message as an independent immutable file.
   - **Template parameters:** `%d` expands dynamically to the domain (`nusantara.id`) and `%n` expands to the user local-part (`boaz`).

2. **`mail_uid = 5000` & `mail_gid = 5000` & `first_valid_uid = 5000`**
   - **What it controls:** Enforces static OS user and group identities for virtual mailbox file creation.
   - **Security mechanism:** Maps all virtual mail storage I/O to the unprivileged `vmail:vmail` (UID/GID 5000) system account.
   - **Safety threshold:** Dovecot refuses to run mail storage operations under system UIDs lower than `first_valid_uid` (default `1000`), preventing compromised mail processes from writing to system files.

3. **`ssl = required` & `ssl_cert = </etc/ssl/mail/mail.pem`**
   - **What it controls:** Mandatory TLS enforcement and certificate loading.
   - **The `<` Operator Trap:** Dovecot distinguishes between inline PEM strings and filesystem paths using the `<` prefix. If `<` is accidentally omitted (`ssl_cert = /etc/ssl/...`), Dovecot attempts to parse the path string itself as base64-encoded ASN.1 data and crashes with `Can't parse certificate`.

4. **`auth_bind = yes` (in `dovecot-ldap.conf.ext`)**
   - **What it controls:** Direct bind authentication strategy against OpenLDAP.
   - **Operational advantage:** Dovecot authenticates users by attempting a direct simple bind (`ldap_bind`) using the DN found by `pass_filter` and the password provided by the client. OpenLDAP verifies the password against its salted hash (`{SSHA}`) internally. Dovecot never needs administrative read permissions to view user password hashes.

5. **`pass_filter` & `user_attrs`**
   - **Group Membership Gate:** The LDAP filter `(&(objectClass=inetOrgPerson)(|(uid=%n)(mail=%u))(memberOf=cn=mail,ou=groups,dc=nusantara,dc=id))` ensures only users assigned to the `mail` group can authenticate.
   - **Literal Mapping:** In `user_attrs`, the leading `=` (`=home=/var/mail/vhosts/%d/%n`) assigns static paths without querying LDAP attributes.

6. **`service auth` & `service lmtp` UNIX Domain Listeners**
   - **What it controls:** Local inter-process communication sockets for Postfix.
   - **Postfix SASL Integration:** `unix_listener /var/spool/postfix/private/auth { mode = 0660; user = postfix; group = postfix; }` provides SMTP submission authentication.
   - **Postfix LMTP Delivery:** `unix_listener /var/spool/postfix/private/dovecot-lmtp { mode = 0600; user = postfix; group = postfix; }` receives mail directly from Postfix's virtual delivery queue.

---

#### Meaningful Variations & Troubleshooting

- **Disabling System Auth:** Ensure `!include auth-system.conf.ext` is commented out in `10-auth.conf`; otherwise, Dovecot falls back to PAM and fails when LDAP virtual users attempt to authenticate.
- **Validating Combined Config:** Always inspect Dovecot's effective configuration with `doveconf -n` (displays non-default settings) or `doveconf -a` (displays all settings).

| Misconfiguration Pattern | Failure Type | Observable Error / Diagnostic Symptom | Root Cause & Exact Fix |
| :--- | :--- | :--- | :--- |
| Omitted `<` on `ssl_cert` | Daemon Crash | `dovecot: fatal: Can't parse certificate: ...` | File-read `<` operator omitted. Fix: Write `ssl_cert = </etc/ssl/mail/mail.pem`. |
| `auth-system.conf.ext` remains enabled | PAM Fallback Error | `dovecot: auth: passwd-file(boaz): unknown user` | Dovecot trying PAM/system auth for virtual users. Fix: Comment out `#!include auth-system.conf.ext` in `10-auth.conf`. |
| `first_valid_uid` higher than `5000` | Permission Abort | `Mail access for user boaz denied: user UID 5000 is lower than first_valid_uid 10000` | UID safety threshold blocking mailbox creation. Fix: Set `first_valid_uid = 5000` in `10-mail.conf`. |
| Missing permissions on `/var/mail/vhosts` | LMTP Delivery Drop | Postfix log: `status=deferred (temporary failure. Command output: lmtp(...): Maildir ... Permission denied)` | Directory owned by root instead of vmail. Fix: `chown -R vmail:vmail /var/mail/vhosts && chmod 770 /var/mail/vhosts`. |

---

## I. Guided Implementation

### Lesson 1: Install Dovecot Packages
```bash
sudo apt-get update
sudo apt-get install -y dovecot-core dovecot-imapd dovecot-lmtpd dovecot-ldap
```

### Lesson 2: Configure Maildir & `vmail` Mapping (`/etc/dovecot/conf.d/10-mail.conf`)
Edit `/etc/dovecot/conf.d/10-mail.conf`:
```ini
mail_location = maildir:/var/mail/vhosts/%d/%n/Maildir
mail_uid = 5000
mail_gid = 5000
first_valid_uid = 5000
namespace inbox {
  inbox = yes
}
```

### Lesson 3: Configure TLS with `mail.pem` (`/etc/dovecot/conf.d/10-ssl.conf`)
Edit `/etc/dovecot/conf.d/10-ssl.conf`:
```ini
ssl = required
ssl_cert = </etc/ssl/mail/mail.pem
ssl_key = </etc/ssl/mail/mail.pem
ssl_min_protocol = TLSv1.2
```

### Lesson 4: Configure LDAP `passdb` & `userdb`
1. In `/etc/dovecot/conf.d/10-auth.conf`:
   ```ini
   disable_plaintext_auth = yes
   auth_mechanisms = plain login
   auth_default_realm = nusantara.id
   #!include auth-system.conf.ext
   !include auth-ldap.conf.ext
   ```
   *(Comment out `auth-system.conf.ext` so local `/etc/passwd` users cannot authenticate.)*

2. Verify `/etc/dovecot/conf.d/auth-ldap.conf.ext` points both `passdb` and `userdb` to `/etc/dovecot/dovecot-ldap.conf.ext`:
   ```ini
   passdb {
     driver = ldap
     args = /etc/dovecot/dovecot-ldap.conf.ext
   }
   userdb {
     driver = ldap
     args = /etc/dovecot/dovecot-ldap.conf.ext
   }
   ```

3. Configure `/etc/dovecot/dovecot-ldap.conf.ext`:
   ```ini
   uris = ldap://ldap.nusantara.id
   dn = uid=svc-mail,ou=services,dc=nusantara,dc=id
   dnpass = REPLACE_WITH_SVC_MAIL_PASSWORD
   tls = no
   auth_bind = yes
   ldap_version = 3
   base = ou=users,dc=nusantara,dc=id
   scope = subtree

   # Allow login via uid (boaz) or mail (boaz@nusantara.id), restricted to mail group
   pass_filter = (&(objectClass=inetOrgPerson)(|(uid=%n)(mail=%u))(memberOf=cn=mail,ou=groups,dc=nusantara,dc=id))
   pass_attrs = mail=user

   user_filter = (&(objectClass=inetOrgPerson)(|(uid=%n)(mail=%u))(memberOf=cn=mail,ou=groups,dc=nusantara,dc=id))
   user_attrs = =home=/var/mail/vhosts/%d/%n,=mail=maildir:/var/mail/vhosts/%d/%n/Maildir,=uid=5000,=gid=5000,mail=user
   ```
   Secure permissions:
   ```bash
   sudo chown root:dovecot /etc/dovecot/dovecot-ldap.conf.ext
   sudo chmod 0640 /etc/dovecot/dovecot-ldap.conf.ext
   ```

### Lesson 5: Expose IMAPS (993), Postfix SASL, and LMTP (`/etc/dovecot/conf.d/10-master.conf`)
Update `/etc/dovecot/conf.d/10-master.conf`:
```ini
service imap-login {
  inet_listener imap {
    port = 0
  }
  inet_listener imaps {
    port = 993
    ssl = yes
  }
}

service lmtp {
  unix_listener /var/spool/postfix/private/dovecot-lmtp {
    mode = 0660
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
  user = dovecot
}
```
*(Setting `port = 0` on `inet_listener imap` disables unencrypted port 143 so only IMAPS 993 is exposed externally. If Roundcube in M13 connects locally via `ssl://int-mail.nusantara.id:993`, port 993 alone is sufficient.)*

Enable and restart Dovecot:
```bash
sudo doveconf -n >/dev/null
sudo systemctl enable --now dovecot
sudo systemctl restart dovecot
```

---

## J. Verification & Validation

1. **Listening Sockets & UNIX Sockets:**
   ```bash
   ss -tlpn | grep 993
   ls -l /var/spool/postfix/private/auth /var/spool/postfix/private/dovecot-lmtp
   ```
   Confirm both sockets exist and are owned by `postfix:postfix` with mode `srw-rw----` (`0660`).

2. **`doveadm` Auth & UserDB Tests:**
   ```bash
   sudo doveadm auth test boaz 'BOAZ_PASSWORD'
   sudo doveadm auth test budi@nusantara.id 'BUDI_PASSWORD'
   sudo doveadm user boaz
   ```
   Confirm `passdb` returns `auth succeeded` and `userdb` shows `uid 5000`, `gid 5000`, `home /var/mail/vhosts/nusantara.id/boaz`.

3. **IMAPS TLS & Login Test:**
   ```bash
   openssl s_client -connect int-mail.nusantara.id:993 -servername int-mail.nusantara.id -crlf
   ```
   At the `* OK ... Dovecot ready.` prompt, type:
   ```text
   a1 LOGIN boaz BOAZ_PASSWORD
   a2 LIST "" "*"
   a3 LOGOUT
   ```

4. **End-to-End Postfix + Dovecot Delivery Test:**
   Send a message with `swaks` (from M11) from `boaz@nusantara.id` to `budi@nusantara.id`, then verify delivery in `budi`'s Maildir:
   ```bash
   sudo doveadm mailbox list -u budi@nusantara.id
   sudo ls -la /var/mail/vhosts/nusantara.id/budi/Maildir/new/
   ```

---

## K. Failure Injection

1. **Fault 1 — Missing `<` on `ssl_cert`:**
   Change `ssl_cert = </etc/ssl/mail/mail.pem` to `ssl_cert = /etc/ssl/mail/mail.pem` and restart Dovecot. Observe `doveconf` / `journalctl -u dovecot` error: `ssl_cert: Can't open file ...` or invalid PEM parse error. Restore `<`.
2. **Fault 2 — Wrong Socket Ownership on `private/auth`:**
   Change `user = root` / `mode = 0600` on `unix_listener /var/spool/postfix/private/auth` and restart Dovecot. Run `swaks` on port 587; observe Postfix `warning: SASL: Connect to private/auth failed: Permission denied`. Restore `postfix:postfix` `0660`.
3. **Fault 3 — User Outside `mail` Group:**
   Test `doveadm auth test <non_mail_user> <password>` and confirm `auth failed` even with a valid LDAP password, proving group restriction works.

---

## L. Troubleshooting

### Structured 10-Step Engineering Diagnostic Method
1. **Define Symptom:** IMAPS connection refused, auth failure, wrong Maildir path, or Postfix SASL/LMTP error.
2. **Check Service State:** `systemctl status dovecot`.
3. **Validate Syntax:** `doveconf -n`.
4. **Check Sockets:** `ss -tlpn | grep 993` and `ls -l /var/spool/postfix/private/`.
5. **Inspect Logs:** `journalctl -u dovecot -n 50 --no-pager` (enable `auth_debug = yes` and `auth_verbose = yes` temporarily in `10-logging.conf` for LDAP filter tracing).
6. **Test `passdb` Directly:** `doveadm auth test <user> <pass>`.
7. **Test `userdb` Directly:** `doveadm user <user>`.
8. **Test LDAP Directly:** `ldapsearch` with the exact `pass_filter` and `svc-mail` credentials.
9. **Check Maildir Permissions:** `ls -ld /var/mail/vhosts/nusantara.id/*` (must be `vmail:vmail`).
10. **Verify TLS:** `openssl s_client -connect int-mail.nusantara.id:993`.

### Common Failure Modes
| Error | Root Cause | Resolution |
| :--- | :--- | :--- |
| `mail_location` resolves to `/var/mail/vhosts//boaz/Maildir` (missing domain) | User logged in as `boaz` without `auth_default_realm = nusantara.id` or `mail=user` | Set `auth_default_realm = nusantara.id` and `mail=user` in LDAP attrs |
| `mkdir(/var/mail/vhosts/...) failed: Permission denied` | `/var/mail/vhosts` not owned by `vmail:vmail` (5000:5000) | `chown -R vmail:vmail /var/mail/vhosts` |
| `auth: Error: ldap: Connection failed` | Wrong `uris` or `dnpass` in `dovecot-ldap.conf.ext` | Test `ldapwhoami` with `svc-mail` credentials |

---

## M. Knowledge Check

1. *(Level 1 — Recall)* What is the difference between `passdb` and `userdb` in Dovecot?
2. *(Level 2 — Comprehension)* Why does `ssl_cert = </etc/ssl/mail/mail.pem` require the `<` character in Dovecot configuration?
3. *(Level 3 — Application)* Write the `doveadm` command to verify `userdb` resolution for `budi` and confirm his resolved UID, GID, and Maildir path.
4. *(Level 4 — Analysis)* `boaz` can authenticate via `doveadm auth test boaz`, but his Maildir is created at `/var/mail/vhosts//boaz/Maildir` instead of `/var/mail/vhosts/nusantara.id/boaz/Maildir`. What caused the empty `%d` variable and how do you fix it?
5. *(Level 5 — Synthesis)* Explain why Dovecot creates `/var/spool/postfix/private/auth` and `/var/spool/postfix/private/dovecot-lmtp` with `user = postfix` and `mode = 0660` even though the Dovecot daemon itself runs as `dovecot`/`root`.

---

## N. Practical Challenge

Enable `mail_debug = yes` temporarily, then:
1. Create a new IMAP folder `Projects` for `boaz@nusantara.id` using `doveadm mailbox create -u boaz@nusantara.id Projects` (or via `openssl s_client` IMAP `CREATE Projects`).
2. Send an email from `budi@nusantara.id` to `boaz@nusantara.id` using `swaks` on port 587.
3. Verify the message appears in `boaz`'s `INBOX` using `doveadm fetch -u boaz@nusantara.id "hdr.subject text" mailbox INBOX ALL`.
4. Disable `mail_debug` when finished.

---

## O. Acceptance Criteria

- [ ] `ss -tlpn` shows Dovecot listening on port `993` (IMAPS).
- [ ] `/var/spool/postfix/private/auth` and `/var/spool/postfix/private/dovecot-lmtp` exist with `postfix:postfix` `0660`.
- [ ] `doveadm auth test` succeeds for `boaz` and `budi` (both `uid` and `mail` formats) and fails for users outside the `mail` group.
- [ ] `doveadm user boaz` returns `uid=5000`, `gid=5000`, and `mail=maildir:/var/mail/vhosts/nusantara.id/boaz/Maildir`.
- [ ] `openssl s_client -connect int-mail.nusantara.id:993` negotiates TLSv1.2+ with `mail.pem` and accepts `a1 LOGIN boaz <password>`.
- [ ] `swaks` (M11) delivers mail into `/var/mail/vhosts/nusantara.id/budi/Maildir/new/` via Dovecot LMTP.

---

## P. Further Reading

- **RFC 9051:** *Internet Message Access Protocol (IMAP) - Version 4rev2* — [https://datatracker.ietf.org/doc/html/rfc9051](https://datatracker.ietf.org/doc/html/rfc9051)
- **RFC 8314:** *Cleartext Considered Obsolete: Use of TLS for Email Submission and Access* — [https://datatracker.ietf.org/doc/html/rfc8314](https://datatracker.ietf.org/doc/html/rfc8314)
- **Dovecot Official Documentation:** *LDAP Auth, Virtual Users, Postfix SASL & LMTP* — [https://doc.dovecot.org/](https://doc.dovecot.org/)
- **Debian 12 Man Pages:** `man 1 doveadm`, `man 1 doveconf`, `man 1 doveadm-auth`, `man 1 doveadm-user`
