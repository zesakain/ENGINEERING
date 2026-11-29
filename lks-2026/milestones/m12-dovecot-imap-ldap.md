# Milestone 12: Dovecot IMAPS, LDAP `passdb`/`userdb`, SASL & LMTP

- **Target Host:** `int-mail.nusantara.id`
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
5. Validate authentication, user attributes, and mailbox contents using `doveadm` and `openssl s_client`.

---

## B. Prerequisites & Lab Context

| Component | Expected State | Verification |
| :--- | :--- | :--- |
| **`vmail` User & Group** | UID `5000`, GID `5000`, owns `/var/mail/vhosts/nusantara.id` | `id vmail` |
| **Postfix MTA (M11)** | Configured for `virtual_transport = lmtp:unix:private/dovecot-lmtp` and `smtpd_sasl_path = private/auth` | `postconf -n \| grep -E 'virtual_transport\|sasl'` |
| **OpenLDAP** | `uid=svc-mail,ou=services,dc=nusantara,dc=id` can search `ou=users,dc=nusantara,dc=id`; `boaz` and `budi` have `mail` attribute (`boaz@nusantara.id`, `budi@nusantara.id`) and belong to `cn=mail,ou=groups,dc=nusantara,dc=id` | `ldapsearch -x -H ldap://ldap.nusantara.id -D "uid=svc-mail,ou=services,dc=nusantara,dc=id" -W -b "ou=users,dc=nusantara,dc=id" "(uid=boaz)" mail memberOf` |
| **TLS Certificate** | `/etc/ssl/mail/mail.pem` present | `ls -l /etc/ssl/mail/mail.pem` |

---

## C. Core Concepts & Protocol Fundamentals

### 1. IMAP vs. IMAPS vs. POP3
- **IMAP (Port 143):** Plaintext TCP initially, upgraded via `STARTTLS`. Allows server-side folder management, partial message fetching, and multi-device synchronization.
- **IMAPS (Port 993):** Implicit TLS from byte zero (no `STARTTLS` negotiation needed). Standard for modern mail clients and Roundcube.
- **POP3 (Port 110 / 995):** Legacy download-and-delete protocol; not enabled in this lab.

### 2. Dovecot `passdb` vs. `userdb`
Dovecot cleanly separates **authentication** from **mailbox environment resolution**:
- **`passdb` (Password Database):** Verifies *who you are* (checks `uid`/username and password via LDAP bind or password hash comparison).
- **`userdb` (User Database):** Determines *where your mail lives and under what OS UID/GID* (`home`, `mail_location`, `uid=5000`, `gid=5000`).

### 3. Dovecot Template Variables (`%u`, `%n`, `%d`)
Understanding Dovecot's variable expansion is critical when users log in with `uid` (`boaz`) vs. email (`boaz@nusantara.id`):
- **`%u`**: Full username as supplied (or rewritten by `passdb`/`userdb`), e.g., `boaz@nusantara.id`.
- **`%n`**: User part before `@`, e.g., `boaz`.
- **`%d`**: Domain part after `@`, e.g., `nusantara.id` (empty if the user logged in as `boaz` without `@domain` unless `auth_default_realm` or LDAP `user_attrs` sets `%u` to `mail`!).

> [!IMPORTANT]
> If a user logs in with `uid` (`boaz` — no `@nusantara.id`), `%d` is empty unless you set `auth_default_realm = nusantara.id` **or** map `mail=user` in `user_attrs` / `pass_attrs` so Dovecot normalizes the username to `boaz@nusantara.id`! Doing **both** (`auth_default_realm = nusantara.id` and `pass_attrs = mail=user`) guarantees `%d` always resolves to `nusantara.id` and `%n` to `boaz`.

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
| `dovecot-core` | Core Dovecot master, auth, LMTP, `doveadm` CLI | `/usr/sbin/dovecot`, `/usr/bin/doveadm` |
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

## G. Command Anatomy (Token-by-Token)

### 1. `doveadm auth test` — Test `passdb` Authentication Directly
```bash
sudo doveadm auth test boaz 'UserPassword'
```
| Token | Role | Explanation |
| :--- | :--- | :--- |
| `doveadm` | Binary | `/usr/bin/doveadm` — Dovecot administration utility |
| `auth test` | Subcommand | Exercises Dovecot's `auth` process (`passdb` lookup + credential check) without needing an IMAP/SMTP client |
| `boaz` | Username | Input user (`%n` / `%u`) |
| `'UserPassword'` | Password | Cleartext password tested against LDAP bind |

### 2. `doveadm user` — Test `userdb` Resolution
```bash
sudo doveadm user boaz
```
| Token | Role | Explanation |
| :--- | :--- | :--- |
| `doveadm user` | Subcommand | Queries `userdb` and prints resolved `uid`, `gid`, `home`, and `mail` |
| `boaz` | Username | Lookup key |

### 3. `doveadm mailbox list` — Inspect Virtual Mailboxes
```bash
sudo doveadm mailbox list -u boaz@nusantara.id
```
| Token | Role | Explanation |
| :--- | :--- | :--- |
| `doveadm mailbox list` | Subcommand | Lists IMAP folders in the user's Maildir |
| `-u boaz@nusantara.id` | User Flag | Target virtual user |

### 4. `doveconf -n` — Audit Non-Default Configuration
```bash
sudo doveconf -n
```
Prints every active Dovecot directive that differs from compiled-in defaults, after merging all `conf.d/*.conf` files.

### 5. `openssl s_client` — Verify IMAPS (Port 993)
```bash
openssl s_client -connect int-mail.nusantara.id:993 -servername int-mail.nusantara.id -crlf
```
| Token | Role | Explanation |
| :--- | :--- | :--- |
| `-connect ...:993` | Target | Implicit TLS IMAPS port (no `-starttls` needed) |
| `-crlf` | Line Ending | Translates Enter (`\n`) to `\r\n` required by IMAP (`a1 LOGIN boaz pass`) |

---

## H. Configuration Anatomy

### 1. Grammar & Syntax Rules
- **Block-structured hierarchy:** `section_name { key = value }` (e.g., `service auth { unix_listener ... { ... } }`).
- **File inclusion:** `!include conf.d/*.conf` and `!include_try ...`.
- **Certificate file reference:** `ssl_cert = </etc/ssl/mail/mail.pem` — the leading `<` instructs Dovecot to **read the file contents**, not treat the path string as a literal certificate! Missing `<` is a classic Dovecot error.

### 2. Scope & Precedence
- Files in `/etc/dovecot/conf.d/` are included in **lexicographical order** (`10-*.conf` before `20-*.conf` before `90-*.conf`). Later assignments override earlier ones.
- `protocol imap { ... }` or `protocol lmtp { ... }` blocks override global settings for that protocol only.
- **Validation & Reload:**
  - `doveconf -n >/dev/null` validates syntax (exits non-zero on error).
  - `systemctl reload dovecot` reloads config; `systemctl restart dovecot` is required when changing listeners in `10-master.conf`.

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
