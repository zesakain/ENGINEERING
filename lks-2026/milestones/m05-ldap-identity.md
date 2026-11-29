# Milestone 05: Central Directory & Identity with OpenLDAP (`slapd`)

**Target Host**: `int-mail.nusantara.id` (`10.0.1.10/24`, INT VLAN; alias `ldap.nusantara.id`)  
**Primary OS**: Debian 12 (Bookworm) — with RHEL 9 / Rocky 9 notes  
**Service**: `slapd` (`TCP 389` LDAP + StartTLS, `TCP 636` LDAPS, `ldapi://` local UNIX socket)

---

## A. Learning Objective

By the end of this milestone, you will be able to deploy, populate, query, and troubleshoot an **OpenLDAP (`slapd`)** directory server on `int-mail.nusantara.id` (`dc=nusantara,dc=id`). You will master the X.500/LDAP Directory Information Tree (DIT), **LDIF** syntax character-by-character (DN, RDN, escaping, base64 `::`, blank-line entry boundaries, structural vs. auxiliary `objectClass`), `cn=config` (OLC) vs. `slapd.conf` architecture, and command-line directory operations using `ldapadd`, `ldapsearch`, `ldapwhoami`, and `slapcat`.

---

## B. Prerequisites & Topology Context

### Prerequisites
- Completed **Milestone 04 (`bind9`)**: `int-mail.nusantara.id` and `ldap.nusantara.id` (`CNAME` → `int-mail.nusantara.id`) resolve cleanly via DNS (`10.0.1.10`).
- Familiarity with Linux systemd services and UNIX socket permissions.

### LKS 2026 Identity Context
In the LKS 2026 architecture, `int-mail.nusantara.id` hosts the central OpenLDAP directory used later by Postfix/Dovecot (mail authentication & virtual mailbox lookup) and internal services:

```
dc=nusantara,dc=id
├── ou=users
│   ├── uid=boaz,ou=users,dc=nusantara,dc=id    (mail: boaz.salossa@nusantara.id)
│   └── uid=budi,ou=users,dc=nusantara,dc=id    (mail: budi.sudarsono@nusantara.id)
├── ou=groups
│   └── cn=mail,ou=groups,dc=nusantara,dc=id    (member / memberUid: boaz, budi)
└── ou=services
    └── uid=svc-mail,ou=services,dc=nusantara,dc=id  (read-only bind account)
```

> [!WARNING]
> **Lab-Only Credential Notice**: Throughout this milestone, the password `Skill39!` is used strictly as a standardized **lab-only** credential for reproducible LKS 2026 grading and testing. Never reuse lab passwords in production environments.

---

## C. History, Terminology & Standards

### Brief History
LDAP (Lightweight Directory Access Protocol) was developed at the University of Michigan in 1993 (RFC 1487) as a lightweight TCP/IP frontend to the heavyweight OSI **X.500** Directory Access Protocol (DAP). LDAPv3 (standardized in 1997, updated in RFC 4510–4519) introduced UTF-8, SASL authentication, StartTLS, and extensible schemas. **OpenLDAP** (`slapd`, Standalone LDAP Daemon) is the standard open-source reference implementation on Linux.

### Essential Terminology
| Term | Definition |
| :--- | :--- |
| **DIT** | Directory Information Tree — the hierarchical tree of directory entries. |
| **DN (Distinguished Name)** | The globally unique path to an entry from leaf to root, e.g., `uid=boaz,ou=users,dc=nusantara,dc=id`. |
| **RDN (Relative Distinguished Name)** | The leftmost `attribute=value` component of a DN (e.g., `uid=boaz`). |
| **Base DN (Suffix)** | The root of a directory database, here `dc=nusantara,dc=id` (`dc` = Domain Component). |
| **Schema** | Ruleset defining `objectClass`es (which attributes an entry must/may have) and `attributeType`s (syntax, matching rules). |
| **Structural `objectClass`** | Defines the core identity of an entry (e.g., `inetOrgPerson`, `organizationalUnit`, `groupOfNames`). Every entry **must** have exactly one structural objectClass chain. |
| **Auxiliary `objectClass`** | Mixin class adding extra attributes to an existing structural entry (e.g., `posixAccount`, `shadowAccount`). |
| **OLC (`cn=config`)** | On-Line Configuration — OpenLDAP's dynamic, LDAP-stored configuration backend under `/etc/ldap/slapd.d/`. |
| **Bind** | The LDAP operation that authenticates a connection (Anonymous, Simple DN+password, or SASL `EXTERNAL`). |

### Governing Standards
- **RFC 4510–4519**: LDAPv3 Technical Specification, Protocol, Schema, String Representation of DNs (RFC 4514), Search Filters (RFC 4515).
- **RFC 2849**: The LDAP Data Interchange Format (LDIF) — Technical Specification.
- **RFC 2798**: Definition of the `inetOrgPerson` Object Class.

---

## D. Core Concepts & Fundamentals

### 1. Directory vs. Relational Database
LDAP is optimized for **high-frequency reads, hierarchical lookups, and rare writes** (authentication, address books, group membership), unlike an RDBMS optimized for ACID transactions and arbitrary joins.

### 2. ObjectClass Inheritance & Structural vs. Auxiliary
Every entry in OpenLDAP is governed by its `objectClass` attributes:
- **Abstract**: `top` — the root class from which all others inherit.
- **Structural**: Defines *what the entry is*. An entry can belong to only **one** structural inheritance chain (e.g., `top` → `person` → `organizationalPerson` → `inetOrgPerson`). You **cannot** combine two unrelated structural classes (such as `inetOrgPerson` and `groupOfNames`) on the same entry, nor change an entry's structural class after creation.
- **Auxiliary**: Adds optional capabilities without altering the structural identity (e.g., `posixAccount` adds `uidNumber`, `gidNumber`, `homeDirectory` to an `inetOrgPerson`).

### 3. LDAP Search Filters (RFC 4515)
Prefix notation enclosed in parentheses:
- Equality: `(uid=boaz)`
- Substring: `(mail=*@nusantara.id)`
- Logical AND: `(&(objectClass=inetOrgPerson)(uid=boaz))`
- Logical OR: `(|(uid=boaz)(uid=budi))`
- Logical NOT: `(!(uid=svc-mail))`

### 4. Search Scopes
- `base`: Inspects only the exact target `baseDN` entry itself.
- `one`: Inspects only immediate children of `baseDN` (depth = 1).
- `sub`: Inspects `baseDN` and the entire subtree beneath it (default).

---

## E. System Architecture & Data Flow

```mermaid
flowchart LR
    Client["Client (ldapsearch / Postfix / Dovecot)"] -->|"1. TCP 389 (LDAP) or ldapi://"| Listener["slapd Network/IPC Listener"]
    Listener -->|"2. Bind (Simple / SASL EXTERNAL)"| Auth{"ACL & Auth Check"}
    Auth -->|"cn=config (OLC)"| ConfigDB["/etc/ldap/slapd.d/"]
    Auth -->|"dc=nusantara,dc=id"| MDB["LMDB Backend (/var/lib/ldap/data.mdb)"]
    MDB -->|"3. Index Lookup (uid, mail, cn)"| Result["BER-Encoded LDAPResult + Entries"]
    Result --> Client
```

### Debian 12 vs. RHEL-Family Packaging
- **Debian 12**: Package `slapd` + `ldap-utils`; runs as user `openldap`; config in `/etc/ldap/slapd.d/`; database in `/var/lib/ldap/`; local socket at `/var/run/slapd/ldapi`. During `apt install slapd`, `debconf` automatically initializes `cn=config` and the primary suffix based on the host domain.
- **RHEL 9 / Rocky 9**: OpenLDAP server (`slapd`) was removed from base RHEL 9 repositories (available via EPEL/Symas/389-ds); client tools are in `openldap-clients`.

---

## F. Internal Mechanisms & Kernel/Daemon Interaction

1. **LMDB (`mdb` backend)**: Modern `slapd` stores directory data in **LMDB** (Lightning Memory-Mapped Database) at `/var/lib/ldap/data.mdb`. LMDB uses `mmap()` to map the database file directly into `slapd`'s virtual address space with copy-on-write B+trees, enabling lockless concurrent reads.
2. **SASL `EXTERNAL` over `ldapi://`**: When `root` runs `ldapsearch -Y EXTERNAL -H ldapi:///`, `slapd` uses `SO_PEERCRED` on the UNIX domain socket to read the client's kernel-verified `uid=0,gid=0` and maps it to `gidNumber=0+uidNumber=0,cn=peercred,cn=external,cn=auth`, granting full `cn=config` administrative access without a password.
3. **Database Locking Warning**: Because LMDB manages memory-mapped pages inside `slapd`, `slapadd` (offline bulk loader) must **never** be run while `slapd` is running; use `ldapadd` (online) while `slapd` is active. `slapcat` (read-only export) is safe online with LMDB.

---

## G. Command Anatomy

### 1. `ldapadd`
Connects to a running `slapd` over LDAP and adds new entries from an LDIF file.

```bash
ldapadd -x -D "cn=admin,dc=nusantara,dc=id" -W -H ldap://127.0.0.1 -f base.ldif
```

| Token | Role | Mechanics & Details |
| :--- | :--- | :--- |
| `ldapadd` | Binary (`/usr/bin/ldapadd`) | Hardlink/wrapper around `ldapmodify -a` (add mode). |
| `-x` | Simple authentication | Disables SASL and uses Simple Bind (DN + cleartext password over the wire/TLS). |
| `-D "cn=admin,dc=nusantara,dc=id"` | Bind DN | The identity authenticating to `slapd`. Must have write ACL permission. |
| `-W` | Prompt for password | Prompts interactively on `stderr` so the password does not appear in `ps aux` or shell history (contrast `-w Skill39!` for non-interactive scripts). |
| `-H ldap://127.0.0.1` | LDAP URI | Target server URI (`ldap://`, `ldaps://`, or `ldapi:///%2Fvar%2Frun%2Fslapd%2Fldapi`). |
| `-f base.ldif` | Input file | Reads LDIF entries from `base.ldif` instead of `stdin`. |

- **Exit Codes**: `0` = success; `49` = invalid credentials (`Invalid credentials`); `68` = entry already exists (`Already exists`); `32` = parent DN does not exist (`No such object`); `65` = schema/objectClass violation (`Object class violation`).
- **Discovery**: `man ldapadd`, `ldapadd -h`.

### 2. `ldapsearch`
Queries the DIT using a base DN, scope, filter, and optional attribute projection.

```bash
ldapsearch -x -H ldap://10.0.1.10 -D "uid=svc-mail,ou=services,dc=nusantara,dc=id" -w 'Skill39!' -b "dc=nusantara,dc=id" -s sub "(uid=boaz)" mail cn
```

| Token | Role | Mechanics & Details |
| :--- | :--- | :--- |
| `ldapsearch` | Binary (`/usr/bin/ldapsearch`) | Part of `ldap-utils`. |
| `-x` | Simple auth | Uses Simple Bind. |
| `-H ldap://10.0.1.10` | Target URI | Connects to `int-mail.nusantara.id` on `TCP 389`. |
| `-D "uid=svc-mail,..."` | Bind DN | Authenticates as the `svc-mail` service account. |
| `-w 'Skill39!'` | Inline password | Supplies the lab password directly (single-quoted to prevent bash `!` history expansion!). |
| `-b "dc=nusantara,dc=id"` | Search Base DN | Starting node in the DIT for the search. |
| `-s sub` | Scope | `base`, `one`, or `sub` (subtree). |
| `"(uid=boaz)"` | RFC 4515 Filter | Selects entries matching `uid=boaz`. |
| `mail cn` | Requested attributes | Positional list of attributes to return (omit for all non-operational attributes; add `+` for operational attributes like `entryUUID`). |

- **Output**: LDIF-formatted entries followed by `# numResponses` and `# numEntries`.
- **Discovery**: `man ldapsearch`.

### 3. `ldapwhoami`
Verifies authentication and prints the effective authorization DN (`authzID`) seen by `slapd`.

```bash
ldapwhoami -x -H ldap://10.0.1.10 -D "uid=boaz,ou=users,dc=nusantara,dc=id" -w 'Skill39!'
```

| Token | Role | Mechanics & Details |
| :--- | :--- | :--- |
| `ldapwhoami` | Binary (`/usr/bin/ldapwhoami`) | Issues the LDAP Who Am I? extended operation (RFC 4532). |
| `-x -D ... -w ...` | Credentials | Tests whether the DN and password hash match in `slapd`. |

- **Output**: `dn:uid=boaz,ou=users,dc=nusantara,dc=id` on success (exit `0`), or `ldap_bind: Invalid credentials (49)` on failure.
- **Discovery**: `man ldapwhoami`.

### 4. `slapcat`
Dumps an entire `slapd` backend database directly from disk to LDIF without going through the LDAP network protocol or ACLs.

```bash
sudo slapcat -b "dc=nusantara,dc=id"
```

| Token | Role | Mechanics & Details |
| :--- | :--- | :--- |
| `slapcat` | Binary (`/usr/sbin/slapcat`) | Reads LMDB directly; bypasses `slapd` ACLs. |
| `-b "dc=nusantara,dc=id"` | Suffix selector | Selects the database matching `dc=nusantara,dc=id` (use `-n 0` for `cn=config`). |

- **Permissions**: Must run as `root` or `openldap` to read `/var/lib/ldap/`.
- **Discovery**: `man slapcat`.

---

## H. Configuration Anatomy: LDIF Character-by-Character

LDIF (RFC 2849) is a line-oriented text format used to represent directory entries and changes.

### 1. Anatomy of an LDIF Entry
```ldif
dn: uid=boaz,ou=users,dc=nusantara,dc=id
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: boaz
cn: Boaz Salossa
sn: Salossa
givenName: Boaz
mail: boaz.salossa@nusantara.id
userPassword: Skill39!
```

| Syntax Element | Exact Rule |
| :--- | :--- |
| `dn: <value>` | **Must** be the first line of every entry. Contains the full Distinguished Name. |
| `attr: value` | Single colon + **one space** (`: `) separates attribute name from ASCII value. |
| `attr:: base64` | **Double colon** (`:: `) indicates the value is Base64-encoded (mandatory for non-ASCII UTF-8 characters, binary data like `jpegPhoto`, or values with leading/trailing spaces). |
| `attr:< file:///path` | (`:< `) reads the attribute value from an external file URL. |
| **Blank line** | An empty line (`\n\n`) **terminates** the current entry and begins the next entry. Missing a blank line merges two entries and causes a syntax error; trailing spaces on a "blank" line break parsing! |
| **Line folding** | Lines > 76 characters may be wrapped by starting the continuation line with **exactly one space** (` `). |
| `# comment` | Lines beginning with `#` in column 1 are comments. |

### 2. DN & RDN Escaping Rules (RFC 4514)
If an RDN value contains any of `, + " \ < > ;` or a leading `#` or leading/trailing space, it **must** be escaped with a backslash `\`:
- Example: `cn=PT Nusantara\, Tbk,ou=users,dc=nusantara,dc=id`

### 3. `slapd` `cn=config` Hierarchy (`/etc/ldap/slapd.d/`)
- `cn=config.ldif`: Global daemon settings (`olcLogLevel`, TLS paths).
- `olcDatabase={0}config.ldif`: Controls who can edit `cn=config` (default: `gidNumber=0+uidNumber=0,cn=peercred,cn=external,cn=auth`).
- `olcDatabase={1}mdb.ldif`: The `dc=nusantara,dc=id` database, rootDN (`cn=admin,dc=nusantara,dc=id`), indexes (`olcDbIndex`), and ACLs (`olcAccess`).

---

## I. Guided Implementation

### Lesson 1: Install OpenLDAP and Utilities
On `int-mail.nusantara.id` (`10.0.1.10`):
```bash
sudo apt-get update
sudo apt-get install -y slapd ldap-utils
```
During installation, when prompted by `debconf` (or via `sudo dpkg-reconfigure slapd`):
- Omit OpenLDAP server configuration? **No**
- DNS domain name: **`nusantara.id`** (creates Base DN `dc=nusantara,dc=id`)
- Organization name: **`Nusantara`**
- Administrator password: **`Skill39!`** (lab-only)
- Purge database on removal? **No**
- Move old database? **Yes**

### Lesson 2: Verify Base DIT and `cn=config`
```bash
sudo slapcat -b "dc=nusantara,dc=id"
```
Confirm `dc=nusantara,dc=id` and `cn=admin,dc=nusantara,dc=id` exist.

### Lesson 3: Create the Organizational Units (`01-ous.ldif`)
```ldif
dn: ou=users,dc=nusantara,dc=id
objectClass: top
objectClass: organizationalUnit
ou: users

dn: ou=groups,dc=nusantara,dc=id
objectClass: top
objectClass: organizationalUnit
ou: groups

dn: ou=services,dc=nusantara,dc=id
objectClass: top
objectClass: organizationalUnit
ou: services
```
Apply:
```bash
ldapadd -x -D "cn=admin,dc=nusantara,dc=id" -w 'Skill39!' -H ldap://127.0.0.1 -f 01-ous.ldif
```

### Lesson 4: Create Users & Service Account (`02-users.ldif`)
Generate a salted SSHA hash for `Skill39!` using `slappasswd -s 'Skill39!'`, or supply `userPassword` (and let `slapd` or `ldappasswd` hash it). Using `slappasswd` output is best practice:
```bash
slappasswd -s 'Skill39!'
# Example output: {SSHA}xxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

Create `02-users.ldif`:
```ldif
dn: uid=boaz,ou=users,dc=nusantara,dc=id
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: boaz
cn: Boaz Salossa
sn: Salossa
givenName: Boaz
mail: boaz.salossa@nusantara.id
userPassword: Skill39!

dn: uid=budi,ou=users,dc=nusantara,dc=id
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: budi
cn: Budi Sudarsono
sn: Sudarsono
givenName: Budi
mail: budi.sudarsono@nusantara.id
userPassword: Skill39!

dn: uid=svc-mail,ou=services,dc=nusantara,dc=id
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: svc-mail
cn: Mail Service Bind
sn: Service
userPassword: Skill39!
```
Apply:
```bash
ldapadd -x -D "cn=admin,dc=nusantara,dc=id" -w 'Skill39!' -H ldap://127.0.0.1 -f 02-users.ldif
```

### Lesson 5: Create the `mail` Group (`03-groups.ldif`)
```ldif
dn: cn=mail,ou=groups,dc=nusantara,dc=id
objectClass: top
objectClass: groupOfNames
cn: mail
member: uid=boaz,ou=users,dc=nusantara,dc=id
member: uid=budi,ou=users,dc=nusantara,dc=id
```
Apply:
```bash
ldapadd -x -D "cn=admin,dc=nusantara,dc=id" -w 'Skill39!' -H ldap://127.0.0.1 -f 03-groups.ldif
```

---

## J. Verification & Validation

1. **Daemon & Port Check**:
   ```bash
   systemctl status slapd --no-pager
   ss -tulnp | grep 389
   ```
2. **Test Service Bind (`svc-mail`)**:
   ```bash
   ldapwhoami -x -H ldap://10.0.1.10 -D "uid=svc-mail,ou=services,dc=nusantara,dc=id" -w 'Skill39!'
   # Expected: dn:uid=svc-mail,ou=services,dc=nusantara,dc=id
   ```
3. **Test User Binds (`boaz` and `budi`)**:
   ```bash
   ldapwhoami -x -H ldap://10.0.1.10 -D "uid=boaz,ou=users,dc=nusantara,dc=id" -w 'Skill39!'
   ldapwhoami -x -H ldap://10.0.1.10 -D "uid=budi,ou=users,dc=nusantara,dc=id" -w 'Skill39!'
   ```
4. **Search Users & Group Membership**:
   ```bash
   ldapsearch -x -H ldap://10.0.1.10 -D "uid=svc-mail,ou=services,dc=nusantara,dc=id" -w 'Skill39!' \
     -b "dc=nusantara,dc=id" "(mail=*@nusantara.id)" dn mail cn
   ldapsearch -x -H ldap://10.0.1.10 -b "cn=mail,ou=groups,dc=nusantara,dc=id" -s base member
   ```
5. **Full Offline/Disk Audit**:
   ```bash
   sudo slapcat -b "dc=nusantara,dc=id" | grep "^dn:"
   ```

---

## K. Failure Injection

1. **Fault 1 — Missing Blank Line Between LDIF Entries**: Remove the blank line between `ou=users` and `ou=groups` in an LDIF test file and run `ldapadd`. Observe `ldapadd: invalid format (line N) entry: "ou=users,dc=nusantara,dc=id"`.
2. **Fault 2 — Structural ObjectClass Conflict**: Attempt to add an entry with both `objectClass: inetOrgPerson` and `objectClass: groupOfNames`. Observe `ldap_add: Object class violation (65) - structural object class modification/conflict`.
3. **Fault 3 — Missing Parent DN (`No such object`)**: Try adding `uid=test,ou=contractors,dc=nusantara,dc=id` before `ou=contractors` exists. Observe `ldap_add: No such object (32)`.

---

## L. Troubleshooting

### 10-Step Structured Engineering Diagnostic Method
1. **Identify LDAP Result Code**: `49` = bad password/DN, `32` = missing parent/base, `50` = insufficient ACL access, `65` = schema/objectClass error, `68` = duplicate DN.
2. **Check `slapd` Service**: `systemctl status slapd` and `journalctl -u slapd -n 50 --no-pager`.
3. **Check Listening Sockets**: `ss -tulnp | grep -E '389|636'` (verify `slapd` listens on `0.0.0.0:389` or `10.0.1.10:389`).
4. **Verify Local SASL `EXTERNAL` Access**: `sudo ldapwhoami -Y EXTERNAL -H ldapi:///`.
5. **Inspect `cn=config` & ACLs**: `sudo ldapsearch -Y EXTERNAL -H ldapi:/// -b "olcDatabase={1}mdb,cn=config"`.
6. **Verify DIT Structure**: `sudo slapcat -b "dc=nusantara,dc=id" | grep "^dn:"`.
7. **Test Simple Bind Locally**: `ldapwhoami -x -H ldap://127.0.0.1 -D "..." -w 'Skill39!'`.
8. **Test Remote Reachability**: `ldapsearch -x -H ldap://ldap.nusantara.id -b "dc=nusantara,dc=id" -s base` from another host.
9. **Check Firewall (`nftables`)**: Ensure `TCP/389` (and `TCP/636`) are open from INT/DMZ subnets.
10. **Increase `slapd` Log Level Temporarily**: Set `olcLogLevel: stats` in `cn=config` to trace every bind, search filter, and result code in `journalctl -u slapd`.

---

## M. Knowledge Check

1. *(Level 1 — Recall)* What does the double colon (`::`) signify in an LDIF file?
2. *(Level 2 — Comprehension)* Explain the difference between a **structural** `objectClass` (`inetOrgPerson`) and an **auxiliary** `objectClass` (`posixAccount`).
3. *(Level 3 — Application)* Write an `ldapsearch` command binding as `uid=svc-mail,ou=services,dc=nusantara,dc=id` (password `Skill39!`) to find all entries in `ou=users,dc=nusantara,dc=id` whose `sn` is `Salossa`.
4. *(Level 4 — Analysis)* You run `ldapadd` to create `uid=andi,ou=temp,dc=nusantara,dc=id` and receive `ldap_add: No such object (32)`. What is the exact cause and fix?
5. *(Level 5 — Synthesis)* Why can `sudo slapcat` read all entries including `userPassword` hashes when `slapd` is running, whereas an anonymous `ldapsearch` cannot?

---

## N. Practical Challenge

**Scenario**: A new engineer `Andi Wijaya` (`uid=andi`, `mail: andi.wijaya@nusantara.id`, lab password `Skill39!`) joins the mail team.
1. Add `uid=andi,ou=users,dc=nusantara,dc=id` using `ldapadd`.
2. Use `ldapmodify` (with `changetype: modify` and `add: member`) to add `uid=andi,ou=users,dc=nusantara,dc=id` to `cn=mail,ou=groups,dc=nusantara,dc=id`.
3. Verify `andi` can bind via `ldapwhoami` and appears in `cn=mail` via `ldapsearch`.

---

## O. Acceptance Criteria

- [ ] `slapd.service` is `active (running)` on `int-mail.nusantara.id` (`10.0.1.10:389`).
- [ ] `dc=nusantara,dc=id` contains `ou=users`, `ou=groups`, and `ou=services`.
- [ ] `uid=boaz,ou=users,dc=nusantara,dc=id` (`boaz.salossa@nusantara.id`) and `uid=budi,ou=users,dc=nusantara,dc=id` (`budi.sudarsono@nusantara.id`) exist and are members of `cn=mail,ou=groups,dc=nusantara,dc=id`.
- [ ] `uid=svc-mail,ou=services,dc=nusantara,dc=id` binds cleanly with `ldapwhoami`.

---

## P. Further Reading

- **RFC 2849** — *The LDAP Data Interchange Format (LDIF) - Technical Specification* (Good, 2000)
- **RFC 4510 / 4511 / 4514 / 4515** — *LDAPv3 Core Protocol, String Representation of DNs, and Search Filters*
- **RFC 2798** — *Definition of the inetOrgPerson LDAP Object Class*
- **OpenLDAP 2.5 Administrator's Guide** — `https://www.openldap.org/doc/admin25/`
- **Linux Man-Pages**: `slapd(8)`, `slapd-config(5)`, `slapcat(8)`, `ldapadd(1)`, `ldapsearch(1)`, `ldapwhoami(1)`, `ldif(5)`
