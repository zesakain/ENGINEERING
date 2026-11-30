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

### Directory Information Architecture and Schema Primitives
Centralizing authentication across Linux daemons requires understanding OpenLDAP's hierarchical identity data model:
- **Directory Information Tree (`DIT`)**: The inverted tree data structure storing LDAP objects, rooted at the Base DN (`dc=nusantara,dc=id`).
- **Distinguished Name (`DN`)**: The globally unique path identifying a single directory entry, evaluated strictly from leaf to root (`uid=boaz,ou=users,dc=nusantara,dc=id`).
- **Relative Distinguished Name (`RDN`)**: The initial, leftmost `attribute=value` component of a DN (`uid=boaz`), acting as the node's local relative key within its parent organizational container (`ou=users`).
- **Directory Schema & Class Definitions**: Rulesets defining valid directory entries. Schema files govern allowed `attributeType` syntax and enforce `objectClass` membership.
- **Structural `objectClass` Chain**: The foundational classification determining what an entry represents (`inetOrgPerson`, `organizationalUnit`, `groupOfNames`). Every directory entry must belong to exactly one structural inheritance hierarchy.
- **Auxiliary `objectClass` Extensions**: Flexible class mixins augmenting an existing structural entry with supplemental attributes (e.g., adding `posixAccount` and `shadowAccount` to grant a corporate identity POSIX shell access and UID/GID numbers).
- **On-Line Configuration (`OLC` / `cn=config`)**: OpenLDAP's dynamic configuration engine. Slapd stores its runtime configuration as an internal LDAP directory tree in `/etc/ldap/slapd.d/`, permitting live, atomic updates via LDIF transactions without service restarts.
- **Bind Authentication Protocol**: The initial LDAP operation validating client identity and establishing access privileges (such as Anonymous read, Simple DN-and-password verification, or SASL `EXTERNAL` Unix socket authentication).

### Governing Standards
- **RFC 4510–4519**: LDAPv3 Technical Specification, Protocol, Schema, String Representation of DNs (RFC 4514), Search Filters (RFC 4515).
- **RFC 2849**: The LDAP Data Interchange Format (LDIF) — Technical Specification.
- **RFC 2798**: Definition of the `inetOrgPerson` Object Class.
- **RFC 4513 / RFC 4532**: LDAP Authentication Methods (StartTLS, SASL) and "Who Am I?" Extended Operation.

---

## D. Core Concepts & Fundamentals

### Progressive Mental Model
1. **Level 1 — Intuitive Analogy (Corporate Phonebook & Filesystem)**: Think of an LDAP directory as a strictly typed, read-optimized corporate phonebook organized like a filesystem tree (`dc=id` → `dc=nusantara` → `ou=users` → `uid=boaz`), except paths are written **leaf-to-root** (`uid=boaz,ou=users,dc=nusantara,dc=id`).
2. **Level 2 — Typed X.500 Tree (Schema & ObjectClass Enforcement)**: Unlike a filesystem where any file can hold arbitrary text, every LDAP node is an **entry** governed by `objectClass` rules. An entry's **structural** `objectClass` acts like a database table definition, enforcing `MUST` (required) and `MAY` (optional) attributes.
3. **Level 3 — Protocol & Storage Engine (BER + LMDB)**: Over the wire, clients exchange binary **ASN.1 BER** (Basic Encoding Rules) messages over TCP 389/636 or `ldapi://`. Inside `slapd`, attributes are indexed and persisted in **LMDB** (`data.mdb`), a memory-mapped copy-on-write B+tree engine optimized for lockless concurrent reads.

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

### 5. Engineering Trade-Offs
| Decision Axis | Option A | Option B | LKS 2026 Engineering Choice |
| :--- | :--- | :--- | :--- |
| **Transport Encryption** | **StartTLS (`TCP 389`)**: Starts plaintext, upgrades via RFC 4511 `StartTLS` extended op before Bind. Single port, RFC-preferred. | **LDAPS (`TCP 636`)**: Implicit TLS from byte 0 (legacy/non-standard port, but simpler for stateless/port-based firewall ACLs). | Use `TCP 389` on internal `INT` (`vmbr3`) during initial provisioning; upgrade to **StartTLS (`-Z`/`-ZZ`)** or **LDAPS (`636`)** once M06 PKI certificates are issued. |
| **Authentication Mechanism** | **Simple Bind (`-x`)**: Sends DN + password (cleartext unless wrapped in TLS). Required by most service clients (Postfix/Dovecot). | **SASL `EXTERNAL` (`-Y EXTERNAL` over `ldapi://`)**: Kernel `SO_PEERCRED` proves `uid=0` without a password. | **SASL `EXTERNAL`** for local `cn=config` administration; **Simple Bind** with dedicated `uid=svc-mail` for mail services. |
| **Configuration Backend** | **OLC (`cn=config`)**: Live updates via `ldapmodify`, no daemon restart, schema-checked. | **Static `slapd.conf`**: Human-readable flat file, requires daemon restart, deprecated in Debian. | **OLC (`cn=config`)** — Debian 12 default; never hand-edit `/etc/ldap/slapd.d/*.ldif` directly. |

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

Every primary OpenLDAP command below is analyzed through the **10-part Command Pedagogy (A–J)** so you understand not just *what* flags to type, but *why* they exist, how the kernel/protocol handles them, and how to debug them under pressure.

### 1. `ldapadd`

#### A. Problem & Motivation
Once `slapd` is running, its LMDB database is locked in memory by the daemon (`mmap()`). You cannot safely write raw database pages from disk while `slapd` is active. You need an **online** client that parses human-readable LDIF records, encodes them into LDAPv3 `AddRequest` protocol messages, authenticates over TCP or `ldapi://`, and lets `slapd` validate schemas, enforce ACLs, and update LMDB indexes atomically.

#### B. Command Identity
- **Binary**: `/usr/bin/ldapadd` (package: `ldap-utils` on Debian 12; `openldap-clients` on RHEL 9).
- **Internal Identity**: Hardlink/wrapper equivalent to `ldapmodify -a` (add mode).
- **Privilege**: Unprivileged binary; authorization is enforced remotely by `slapd` ACLs based on your Bind DN (`-D`) or SASL identity (`-Y`).

#### C. Syntax Grammar
```text
ldapadd [-x | -Y mech] [-H ldap_uri] [-D bind_dn] [-W | -w passwd | -y passfile]
        [-Z | -ZZ] [-c] [-n] [-v] [-f ldif_file]
```

#### D. Token-by-Token Explanation
```bash
ldapadd -x -D "cn=admin,dc=nusantara,dc=id" -W -H ldap://127.0.0.1 -f base.ldif
```
| Token | Role | Mechanics & Details |
| :--- | :--- | :--- |
| `ldapadd` | Binary | Invokes OpenLDAP client in add-only mode (`changetype: add` assumed if omitted). |
| `-x` | Simple Bind | Disables SASL negotiation and sends a Simple Bind (`DN` + password). |
| `-D "cn=admin,dc=nusantara,dc=id"` | Bind DN | Identity presented to `slapd`. Must match `olcRootDN` or have `write` ACL on the target parent DN. |
| `-W` | Interactive password prompt | Reads password from `/dev/tty` (`stderr` prompt) so secrets never leak into `ps aux` or `~/.bash_history`. |
| `-H ldap://127.0.0.1` | Target URI | Protocol + host + port (`ldap://`, `ldaps://`, or `ldapi:///%2Fvar%2Frun%2Fslapd%2Fldapi`). |
| `-f base.ldif` | Input file | Reads LDIF entries from `base.ldif` instead of `stdin`. |

#### E. Engineering Decision Analysis
- **`-W` vs `-w 'Skill39!'` vs `-y passfile`**: Use `-W` in interactive admin sessions, `-y /root/.ldap.pw` (`chmod 600`) in automation, and `-w 'Skill39!'` only in ephemeral lab scripts (always single-quoted so Bash does not expand `!` as history).
- **`ldapadd` (online) vs `slapadd` (offline)**: `ldapadd` enforces schema + ACLs + replication sync while `slapd` runs. `slapadd` bypasses `slapd` and **corrupts LMDB** if `slapd` is running.
- **`-H ldap://127.0.0.1` vs `-H ldapi:///`**: Loopback TCP avoids network exposure during initial setup; `ldapi:///` uses UNIX domain sockets for local IPC.

#### F. I/O Semantics
- **Input (`stdin` or `-f`)**: RFC 2849 LDIF stream. Blank line (`\n\n`) flushes one entry to an `AddRequest`.
- **Output (`stdout`)**: `adding new entry "ou=users,dc=nusantara,dc=id"` per entry.
- **Errors (`stderr`)**: LDAP result code + diagnostic message (e.g., `ldap_add: Already exists (68)`).
- **Side Effects**: Mutates `/var/lib/ldap/data.mdb` and updates B+tree attribute indexes inside `slapd`.

#### G. Reproducible Execution & Observation
```bash
ldapadd -x -D "cn=admin,dc=nusantara,dc=id" -w 'Skill39!' -H ldap://127.0.0.1 -f 01-ous.ldif
# Expected stdout:
# adding new entry "ou=users,dc=nusantara,dc=id"
# adding new entry "ou=groups,dc=nusantara,dc=id"
# adding new entry "ou=services,dc=nusantara,dc=id"
```

#### H. Variations & Counterexamples
- **Dry-run validation (`-n -v`)**: `ldapadd -n -v -x -D ... -f file.ldif` parses LDIF syntax without writing to `slapd`.
- **Continue on error (`-c`)**: Useful for idempotent re-runs when some entries already exist (`68`).
- **Counterexample (missing `-x` or `-Y`)**: Omitting both triggers default SASL negotiation, which fails on Simple-Bind-only setups with `ldap_sasl_interactive_bind_s: Unknown authentication method (-6)`.

#### I. Verification & Troubleshooting
- **Exit Codes**: `0` = success; `32` = `No such object` (parent OU missing); `49` = `Invalid credentials`; `65` = `Object class violation` (missing `MUST` attribute or structural conflict); `68` = `Already exists`.
- Verify immediately with `ldapsearch -x -H ldap://127.0.0.1 -b "dc=nusantara,dc=id" dn`.

#### J. Discovery & Transfer
- `man 1 ldapadd`, `man 1 ldapmodify`, `ldapadd -h`. Same flags (`-x`, `-D`, `-W`/`-w`, `-H`, `-Z`/`-ZZ`) transfer identically across `ldapmodify`, `ldapdelete`, `ldapsearch`, and `ldapwhoami`.

---

### 2. `ldapsearch`

#### A. Problem & Motivation
You need a deterministic way to query entries, verify attribute values, inspect `cn=config` runtime state, and simulate how downstream services (Postfix, Dovecot, NSS/PAM) resolve users and groups using RFC 4515 search filters.

#### B. Command Identity
- **Binary**: `/usr/bin/ldapsearch` (`ldap-utils` / `openldap-clients`).
- **Protocol Operation**: Issues LDAPv3 `SearchRequest` (`baseObject`, `scope`, `derefAliases`, `sizeLimit`, `timeLimit`, `typesOnly`, `filter`, `attributes`).

#### C. Syntax Grammar
```text
ldapsearch [-x | -Y mech] [-H ldap_uri] [-D bind_dn] [-W | -w passwd]
           [-b searchbase] [-s base|one|sub|children] [-LLL] [filter] [attrs...]
```

#### D. Token-by-Token Explanation
```bash
ldapsearch -x -H ldap://10.0.1.10 -D "uid=svc-mail,ou=services,dc=nusantara,dc=id" -w 'Skill39!' -b "dc=nusantara,dc=id" -s sub "(uid=boaz)" mail cn
```
| Token | Role | Mechanics & Details |
| :--- | :--- | :--- |
| `ldapsearch` | Binary | Sends LDAP `SearchRequest` and renders `SearchResultEntry` responses as LDIF. |
| `-x` | Simple Bind | Authenticates with DN + password (omit `-D`/`-w` for anonymous bind). |
| `-H ldap://10.0.1.10` | Target URI | Connects to `int-mail.nusantara.id` on `TCP 389`. |
| `-D "uid=svc-mail,..."` | Bind DN | Authenticates as the read-only service account. |
| `-w 'Skill39!'` | Inline password | Single-quoted to prevent shell `!` history expansion. |
| `-b "dc=nusantara,dc=id"` | Search Base DN | Root node where the search begins. |
| `-s sub` | Search Scope | `base` (target only), `one` (immediate children), `sub` (entire subtree, default). |
| `"(uid=boaz)"` | RFC 4515 Filter | Prefix-notation filter; quoted to protect parentheses from Bash subshell parsing. |
| `mail cn` | Attribute Projection | Returns only `mail` and `cn` (plus `dn:`). Use `*` for all user attrs, `+` for operational attrs (`entryUUID`, `creatorsName`). |

#### E. Engineering Decision Analysis
- **Anonymous vs Service Bind (`svc-mail`)**: Production ACLs restrict `mail` or `userPassword` or limit anonymous `sizelimit`. Always test with the exact service Bind DN (`svc-mail`) that Postfix/Dovecot will use.
- **`-LLL` flag**: Strips LDIF comments (`# numResponses`) and version headers for clean scripting/piping.
- **`-s base` vs `-s sub`**: Using `-s base` on a known DN is $O(1)$ tree lookup; `-s sub` requires index traversal.

#### F. I/O Semantics
- **Output (`stdout`)**: Valid LDIF entries separated by blank lines, followed by `# search result` (`result: 0 Success`) and `# numResponses` / `# numEntries`.
- **Errors (`stderr`)**: Bind errors (`49`), invalid filter syntax (`Bad search filter`), or missing base DN (`32`).

#### G. Reproducible Execution & Observation
```bash
ldapsearch -x -LLL -H ldap://10.0.1.10 -D "uid=svc-mail,ou=services,dc=nusantara,dc=id" -w 'Skill39!' \
  -b "dc=nusantara,dc=id" -s sub "(uid=boaz)" mail cn
# Expected stdout:
# dn: uid=boaz,ou=users,dc=nusantara,dc=id
# cn: Boaz Salossa
# mail: boaz.salossa@nusantara.id
```

#### H. Variations & Counterexamples
- **Inspecting `cn=config` locally**: `sudo ldapsearch -Y EXTERNAL -H ldapi:/// -b "cn=config" -s one dn`
- **Operational attributes**: `ldapsearch -x -H ldap://127.0.0.1 -b "uid=boaz,ou=users,dc=nusantara,dc=id" -s base "(objectClass=*)" +`
- **Counterexample (unquoted filter)**: `ldapsearch ... (uid=boaz)` fails in Bash with `syntax error near unexpected token '('`.

#### I. Verification & Troubleshooting
- Exit `0` with `# numEntries: 0` means the **query succeeded** (base DN exists and ACL allowed search), but **no entry matched the filter** or ACL hid attributes.
- Exit `32` (`No such object`) means the `-b` Base DN itself does not exist.

#### J. Discovery & Transfer
- `man 1 ldapsearch`, `man 5 ldap.conf` (default `BASE` and `URI` settings in `/etc/ldap/ldap.conf`).

---

### 3. `ldapwhoami`

#### A. Problem & Motivation
When debugging authentication failures, you must isolate **authentication** (did `slapd` accept the Bind DN and password?) from **authorization/search** (do ACLs allow reading entries?). `ldapwhoami` tests only the Bind + RFC 4532 "Who Am I?" extended operation.

#### B. Command Identity
- **Binary**: `/usr/bin/ldapwhoami` (`ldap-utils` / `openldap-clients`).
- **Protocol Operation**: Sends `BindRequest` followed by Extended Operation OID `1.3.6.1.4.1.4203.1.11.3` ("Who Am I?").

#### C. Syntax Grammar
```text
ldapwhoami [-x | -Y mech] [-H ldap_uri] [-D bind_dn] [-W | -w passwd] [-Z | -ZZ]
```

#### D. Token-by-Token Explanation
```bash
ldapwhoami -x -H ldap://10.0.1.10 -D "uid=boaz,ou=users,dc=nusantara,dc=id" -w 'Skill39!'
```
| Token | Role | Mechanics & Details |
| :--- | :--- | :--- |
| `ldapwhoami` | Binary | Asks `slapd` to echo the authenticated `authzID`. |
| `-x` | Simple Bind | Uses DN + password authentication. |
| `-H ldap://10.0.1.10` | Target URI | Connects to `int-mail.nusantara.id`. |
| `-D "uid=boaz,..."` | Bind DN | User identity being verified. |
| `-w 'Skill39!'` | Password | Verified against `userPassword` hash (`{SSHA}`) stored in LMDB. |

#### E. Engineering Decision Analysis
- **`ldapwhoami` vs `ldapsearch`**: `ldapwhoami` requires zero read ACLs on the DIT, making it the cleanest possible canary for credential verification and SASL `EXTERNAL` identity mapping.

#### F. I/O Semantics
- **Output (`stdout`)**: `dn:uid=boaz,ou=users,dc=nusantara,dc=id` (or `anonymous` if `-x` without `-D`).
- **Errors (`stderr`)**: `ldap_bind: Invalid credentials (49)` if DN does not exist or password hash mismatches.

#### G. Reproducible Execution & Observation
```bash
sudo ldapwhoami -Y EXTERNAL -H ldapi:///
# Expected stdout:
# dn:gidNumber=0+uidNumber=0,cn=peercred,cn=external,cn=auth
```

#### H. Variations & Counterexamples
- **Enforce StartTLS**: `ldapwhoami -x -ZZ -H ldap://ldap.nusantara.id -D "..." -W` (`-ZZ` aborts if TLS upgrade fails, unlike `-Z` which continues in plaintext).
- **Counterexample**: Running `ldapwhoami -Y EXTERNAL -H ldapi:///` as a non-root user returns `dn:gidNumber=1000+uidNumber=1000,cn=peercred,cn=external,cn=auth`, which lacks `cn=config` write ACLs.

#### I. Verification & Troubleshooting
- Exit `0` proves both network reachability to `slapd` and exact credential/SASL acceptance. Exit `49` isolates the problem to Bind DN spelling or `userPassword` hash.

#### J. Discovery & Transfer
- `man 1 ldapwhoami`, RFC 4532.

---

### 4. `slapcat`

#### A. Problem & Motivation
When `slapd` is down, ACLs block your view, or you need a complete disaster-recovery backup of either `cn=config` or `dc=nusantara,dc=id` (including operational attributes like `entryUUID`, `createTimestamp`, and `{SSHA}` `userPassword` hashes), you need a local server-side tool that reads LMDB directly from disk.

#### B. Command Identity
- **Binary**: `/usr/sbin/slapcat` (`slapd` package; note `/usr/sbin`, administrative binary).
- **Privilege**: Must run as `root` (via `sudo`) or `openldap` to read `/var/lib/ldap/data.mdb` and `/etc/ldap/slapd.d/`.

#### C. Syntax Grammar
```text
slapcat [-b suffix | -n dbnum] [-F slapd_conf_dir] [-l out.ldif] [-a filter]
```

#### D. Token-by-Token Explanation
```bash
sudo slapcat -b "dc=nusantara,dc=id"
```
| Token | Role | Mechanics & Details |
| :--- | :--- | :--- |
| `sudo slapcat` | Admin binary | Opens LMDB read-only directly on disk, bypassing `slapd` network listener and ACLs. |
| `-b "dc=nusantara,dc=id"` | Database suffix | Selects the backend database serving `dc=nusantara,dc=id` (equivalent to `-n 1` on standard Debian installs). |

#### E. Engineering Decision Analysis
- **`slapcat` vs `ldapsearch` for backups**: `slapcat` is atomic on LMDB, includes operational attributes (`entryCSN`, `entryUUID`) needed for exact restore with `slapadd`, and ignores `olcSizeLimit` and ACLs. `ldapsearch` is safer for remote/unprivileged exports of non-operational data.
- **Online safety**: With `mdb` (LMDB), `slapcat` is safe to run while `slapd` is active because LMDB supports lockless MVCC readers. (Legacy `bdb`/`hdb` required stopping `slapd` first.)

#### F. I/O Semantics
- **Input**: Reads `/etc/ldap/slapd.d/` to locate database paths, then reads `/var/lib/ldap/data.mdb`.
- **Output (`stdout` or `-l file.ldif`)**: Full LDIF dump of every entry in the selected database.

#### G. Reproducible Execution & Observation
```bash
sudo slapcat -b "dc=nusantara,dc=id" | grep "^dn:"
# Expected stdout:
# dn: dc=nusantara,dc=id
# dn: cn=admin,dc=nusantara,dc=id
# dn: ou=users,dc=nusantara,dc=id
# ...
```

#### H. Variations & Counterexamples
- **Dump `cn=config` (`-n 0`)**: `sudo slapcat -n 0 -l /root/cn-config-backup.ldif`
- **Counterexample**: Running `slapcat` without `sudo` fails with `permission denied` on `/etc/ldap/slapd.d` or `/var/lib/ldap/data.mdb`.

#### I. Verification & Troubleshooting
- If `slapcat` fails with `bdb/mdb_db_open: database ... cannot be opened`, check ownership (`chown -R openldap:openldap /var/lib/ldap`) and disk space.

#### J. Discovery & Transfer
- `man 8 slapcat`, `man 8 slapadd`, `man 8 slaptest`.

---

## H. Configuration Anatomy: LDIF & `cn=config`

OpenLDAP uses **LDIF (RFC 2849)** for both directory data imports/exports and its dynamic **`cn=config`** (`slapd.d`) configuration database. Understanding LDIF at the **character level** prevents 90% of syntax errors.

### 1. Character-Level LDIF Grammar
```ldif
# Comment: '#' MUST be in column 1; inline '#' after values is literal text!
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
description: Senior Systems Engineer working on
  LKS 2026 OpenLDAP infrastructure
userPassword: {SSHA}k8X2v...

dn: uid=budi,ou=users,dc=nusantara,dc=id
```

| Character / Token | Exact Syntactic Role | Common Trap |
| :--- | :--- | :--- |
| `:` + ` ` (`: `) | **ASCII attribute-value separator**. Single colon followed by **exactly one space** (optional, but canonical). | Omitting `:` or using `=` inside LDIF attribute lines (`uid=boaz` is invalid as an attribute line; use `uid: boaz`). |
| `::` + ` ` (`:: `) | **Base64 value marker**. Mandatory when the value contains non-ASCII UTF-8, binary data (`jpegPhoto`), or **leading/trailing spaces**. | Pasting UTF-8 accents directly after `: ` causes `invalid per syntax` or encoding corruption. |
| `:<` + ` ` (`:< `) | **External file URL marker** (`attr:< file:///path/to/blob`). Reads raw bytes from disk. | Relative paths fail; must be a valid `file://` URI. |
| `=` | **RDN key-value assignment** inside a DN (`uid=boaz`) and inside `cn=config` DNs (`olcDatabase={1}mdb`). | Confusing DN syntax (`=`) with LDIF attribute syntax (`: `). |
| `,` | **RDN separator** in a DN (`uid=boaz,ou=users,dc=nusantara,dc=id`). | An unescaped literal comma inside an RDN value (e.g., `cn=PT Nusantara, Tbk`) breaks DN parsing; escape with `\,`. |
| `\` | **RFC 4514 DN escape character** for `, + " \ < > ;` and leading `#` or spaces. | Forgetting to escape `+` or `,` in organization names. |
| `{` and `}` | **1. Password scheme prefix** (`{SSHA}`, `{ARGON2}`). **2. `cn=config` ordering index** (`{0}config`, `{1}mdb`, `{0}to * by ...`). | Removing `{0}`/`{1}` prefixes in `cn=config` breaks deterministic rule ordering. |
| `#` (column 1) | **Comment line** ignored by LDIF parsers. | Putting `# comment` at the end of a value line (`uid: boaz # admin`) makes `# admin` part of the `uid`! |
| Leading ` ` (1 space) | **Line folding (continuation)**: joins the current line to the previous line (the leading space itself is stripped). | Using 2 spaces strips only 1 space and injects a literal space; using a Tab fails. |
| Blank line (`\n\n`) | **Entry boundary terminator**: ends the current entry and starts the next `dn:`. | **Trailing spaces** on an otherwise empty line (`   \n`) do **not** terminate the entry and crash `ldapadd`! |
| `changetype:` | **Modification mode** (`add`, `modify`, `delete`, `modrdn`) used by `ldapmodify` (separated by `-` between sub-operations). | Using `changetype: modify` without the `-` delimiter between `add:`/`replace:`/`delete:` blocks. |

### 2. Semantic Level: `cn=config` (`/etc/ldap/slapd.d/`)
1. **Parser Lifecycle**:
   - **Data LDIF**: `ldapadd`/`ldapmodify` parses LDIF client-side → encodes ASN.1 BER → `slapd` validates schema (`MUST`/`MAY`), structural `objectClass` uniqueness, and `olcAccess` ACLs → commits to LMDB.
   - **Config (`cn=config`)**: On startup, `slapd` reads `/etc/ldap/slapd.d/cn=config.ldif` and `cn=config/*.ldif` into memory.
2. **Hierarchy, Scope & Precedence**:
   - `cn=config`: Global daemon settings (`olcLogLevel`, `olcTLSCertificateFile`, `olcTLSCertificateKeyFile`).
   - `cn=schema,cn=config`: Loaded schemas (`{0}core`, `{1}cosine`, `{2}nis`, `{3}inetorgperson`).
   - `olcDatabase={-1}frontend,cn=config`: Global default ACLs/limits inherited by all databases unless overridden.
   - `olcDatabase={0}config,cn=config`: Governs who can modify `cn=config` itself (default: `gidNumber=0+uidNumber=0,cn=peercred,cn=external,cn=auth`).
   - `olcDatabase={1}mdb,cn=config`: The `dc=nusantara,dc=id` database (`olcSuffix`, `olcRootDN`, `olcRootPW`, `olcDbIndex`, `olcAccess`).
   - **ACL Precedence**: `olcAccess: {0}...`, `{1}...` are evaluated **top-to-bottom, first-match-wins** (both on the `to <what>` target clause and the `by <who> <access>` clause).
3. **Validation & Reload/Restart**:
   - Validate offline config tree: `sudo slaptest -u` (checks syntax without starting daemon).
   - **Live Reload**: Changes applied to `cn=config` via `ldapmodify -Y EXTERNAL -H ldapi:///` take effect **immediately without restarting `slapd`**.
   - **Golden Rule**: **Never** edit files inside `/etc/ldap/slapd.d/` with `nano`/`vi` directly; `slapd` maintains CRC32 checksums and in-memory state.
4. **Security**:
   - Ensure `olcAccess: {0}to attrs=userPassword by self write by anonymous auth by * none` is present so `userPassword` hashes are never readable via `ldapsearch`, even by authenticated users.

##### Directive-by-Directive Engineering Breakdown (`cn=config` & LDIF Schema)

1. **`olcSuffix: dc=nusantara,dc=id`**
   - **What it controls:** Sets the root Base DN of the directory tree served by this database instance (`olcDatabase={1}mdb`).
   - **Operational meaning:** All client queries targeting `dc=nusantara,dc=id` or any subordinate object (such as `ou=users,dc=nusantara,dc=id`) are routed directly to this LMDB database engine.
   - **Failure effect:** If a client queries `-b "dc=example,dc=com"`, `slapd` immediately returns `No such object (32)`.

2. **`olcRootDN: cn=admin,dc=nusantara,dc=id`**
   - **What it controls:** The "Superuser" (root) Distinguished Name for this database.
   - **Operational significance:** Bypasses all `olcAccess` restrictions. The `RootDN` can read, modify, or delete any entry regardless of ACLs.
   - **Security requirement:** The corresponding password is set via `olcRootPW`. In competition/production, this must always be a salted hash (`{SSHA}`), never cleartext.

3. **`olcAccess: {0}to attrs=userPassword by self write by anonymous auth by * none`**
   - **What it controls:** Attribute-level access control for passwords.
   - **Clause analysis:**
     - `to attrs=userPassword`: Targets the password field.
     - `by self write`: Allows a user (e.g. `boaz`) to change their own password.
     - `by anonymous auth`: Allows an unauthenticated client to present a password during a simple bind (`ldapwhoami -x -D ... -w ...`) to prove their identity, without allowing them to read the stored hash.
     - `by * none`: Blocks all other users from reading or seeing password hashes.
   - **THE FATAL ACL LEAK:** If you omit `by * none` or misconfigure this rule, any authenticated user can run `ldapsearch -b "dc=nusantara,dc=id" userPassword` and dump every user's password hash across the organization!

4. **`olcAccess: {1}to * by self write by dn="uid=svc-mail,ou=services,dc=nusantara,dc=id" read by * read`**
   - **What it controls:** General directory read and service account permissions.
   - **Role in LKS 2026:** Allows the mail service account (`svc-mail`) and internal services to read user email addresses (`mail`) and group memberships (`member`) to authenticate IMAP/SMTP connections.

5. **`objectClass: inetOrgPerson` (RFC 2798)**
   - **What it controls:** The structural object class schema defining user entries.
   - **Inheritance chain:** `top` $\to$ `person` (`sn`, `cn`) $\to$ `organizationalPerson` $\to$ `inetOrgPerson` (`mail`, `userPassword`, `givenName`, `uid`).
   - **Operational constraint:** An entry can only have **one structural object class** (plus `top`). You cannot combine `inetOrgPerson` and `groupOfNames` on the same entry!

6. **`objectClass: groupOfNames` (RFC 4519)**
   - **What it controls:** Structural class for directory groups (such as `cn=mail,ou=groups,dc=nusantara,dc=id`).
   - **Mandatory attribute:** Requires at least one `member:` attribute pointing to a valid DN. If you attempt to create a `groupOfNames` entry without a `member:` line, `slapd` rejects it with `schema violation: missing required attribute member`.

---

#### Meaningful Variations & Troubleshooting

- **Testing ACL changes safely:** Always use `slaptest -u` before testing client queries.
- **Auditing live permissions:** Run `ldapwhoami -Y EXTERNAL -H ldapi:///` to verify local root administration.

| Bad LDIF Snippet | Exact Type of Failure | Observable Error / Diagnostic Symptom | Root Cause & Exact Fix |
| :--- | :--- | :--- | :--- |
| Missing blank line between entries | LDIF Syntax Error | `ldapadd: invalid format (line N) entry: "ou=users..."` | LDIF requires a blank line `\n\n` to terminate an entry. Fix: Add an empty line between `dn:` blocks. |
| `objectClass: inetOrgPerson` + `objectClass: groupOfNames` | Schema Violation (65) | `ldap_add: Object class violation (65) - structural object class conflict` | Cannot mix two structural object classes. Fix: Keep users and groups in separate entries. |
| Trailing space on empty line (`   \n`) | Parsing Abort | `ldapadd` treats whitespace line as continuation of previous attribute. | Line folding rule triggered. Fix: Ensure blank lines contain 0 spaces. |
| Cleartext password in `olcRootPW` | Security Vulnerability | Password hash readable in config dump. | Storing raw plaintext. Fix: Generate `{SSHA}` hash using `slappasswd` before inserting. |

---

## I. Guided Implementation

### Lesson 1: Install OpenLDAP and Utilities
On `int-mail.nusantara.id` (`10.0.1.10`, `vmbr3` INT VLAN):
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
sudo ldapwhoami -Y EXTERNAL -H ldapi:///
```
Confirm `dc=nusantara,dc=id` and `cn=admin,dc=nusantara,dc=id` exist, and local SASL `EXTERNAL` works for `root`.

### Lesson 3: Create the Organizational Units (`01-ous.ldif`)
> [!NOTE]
> **Design Choice**: Separating `ou=users`, `ou=groups`, and `ou=services` prevents service accounts (`svc-mail`) from appearing in user mailbox searches (`-b "ou=users,dc=nusantara,dc=id"`) and allows distinct `olcAccess` ACLs per branch.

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
> [!TIP]
> **Security Trade-Off**: Supplying cleartext `userPassword: Skill39!` in an LDIF relies on `slapd`'s default `olcPasswordHash` (`{SSHA}`) or stores cleartext if unconfigured. Best practice is generating a salted `{SSHA}` hash beforehand with `slappasswd -s 'Skill39!'` so plaintext passwords never touch disk in LDIF files.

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
