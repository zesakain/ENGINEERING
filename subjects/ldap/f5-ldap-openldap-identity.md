# F5: Directory Services, LDAP, OpenLDAP, and Enterprise Identity

> **Domain**: F — Identity, Mail, and Web Infrastructure  
> **Module**: F5  
> **Status**: Complete  
> **Prerequisites**: A1 (Linux Architecture & Kernel), B2 (DNS & Name Resolution), C1 (Systemd & Service Management), D1 (TLS/PKI & Cryptography)

---

## 1. Introduction and Problem Definition

### 1.1 What Is a Directory Service?
A **directory service** is a specialized, hierarchical, read-optimized distributed database engineered to store, organize, and retrieve descriptive attributes about entities—users, groups, hosts, services, cryptographic keys, printers, and policy objects—across an enterprise network.

### 1.2 The Problem Solved
In a multi-host infrastructure, local flat files (`/etc/passwd`, `/etc/group`, `/etc/shadow`, `/etc/hosts`) fail to scale because:
1. **Identity fragmentation**: A user account must be provisioned, updated, and revoked independently on every host.
2. **Inconsistent authorization**: Group memberships and privilege mappings drift across servers.
3. **Lack of centralized authentication and audit**: Password policies, account lockouts, and credential rotation cannot be enforced uniformly.
4. **Relational mismatch**: General-purpose SQL RDBMS systems are optimized for complex multi-table joins and high-frequency transactional writes (OLTP), whereas identity lookups are overwhelmingly **read-heavy** (often 100:1 to 10,000:1 read-to-write ratio), hierarchical, and schema-extensible.

### 1.3 Alternatives and Historical Motivation
| Mechanism | Strengths | Weaknesses | Typical Scope |
| :--- | :--- | :--- | :--- |
| Local `/etc/passwd` + `/etc/shadow` | Zero network dependency | No centralization; O(N) host management | Single host / emergency root |
| NIS / YP (Yellow Pages) | Simple flat maps | Cleartext credentials, no hierarchy, weak security | Legacy Unix (obsolete) |
| **LDAP (OpenLDAP / 389-DS / AD)** | Standardized protocol (RFC 4511), hierarchical DIT, extensible schema, fine-grained ACLs, TLS/SASL | Complex schema/ACL learning curve; eventual consistency in replication | Enterprise Unix/Linux & cross-platform |
| RDBMS (PostgreSQL) | ACID transactions, rich SQL | Non-standard for OS NSS/PAM; no native DIT/referral model | Application-specific user tables |
| Cloud IdP (OIDC / SAML) | Federation across web/SaaS | Requires HTTP/browser flows; relies on local/LDAP/AD backing store for POSIX/SSH | Web SSO & SaaS federation |

---

## 2. History and Terminology

### 2.1 Evolution
- **X.500 (1988, ITU-T / ISO)**: The original OSI directory standard using the heavy **DAP** (Directory Access Protocol) over the full 7-layer OSI stack. Too resource-intensive for desktop workstations and TCP/IP networks.
- **D-DAP / LDAPv1 (1993, RFC 1487)**: Created at the University of Michigan (Tim Howes et al.) as a lightweight TCP/IP gateway to X.500.
- **LDAPv2 (1995, RFC 1777)**: Standalone directory protocol; deprecated by RFC 3494 due to lack of UTF-8, extensibility, and StartTLS.
- **LDAPv3 (1997 / revised 2006, RFC 4510–4519)**: The current standard. Introduced UTF-8 strings, SASL authentication, StartTLS, referrals, controls, extended operations, and schema discovery via `cn=Subschema`.
- **OpenLDAP**: Open-source reference implementation forked from the University of Michigan `slapd` codebase in 1998, featuring the high-performance LMDB (`mdb`) backend and dynamic `cn=config` (`olc`).

### 2.2 Canonical Vocabulary
| Term | Expansion / Definition |
| :--- | :--- |
| **DIT** | **Directory Information Tree**: The hierarchical tree of entries rooted at a base suffix (e.g., `dc=example,dc=org`). |
| **DN** | **Distinguished Name**: Globally unique path to an entry from the root (e.g., `uid=alice,ou=people,dc=example,dc=org`). |
| **RDN** | **Relative Distinguished Name**: The leftmost component of a DN, unique among siblings (e.g., `uid=alice`). |
| **Entry** | A node in the DIT representing an object, composed of a DN and a set of attributes. |
| **Attribute** | A key-value(s) pair (`type: value`) governed by a schema definition (syntax + matching rules). |
| **objectClass** | An attribute defining which attributes an entry **MUST** and **MAY** contain. |
| **Schema** | The collection of `attributeType`, `objectClass`, `matchingRule`, and `ldapSyntax` definitions. |
| **LDIF** | **LDAP Data Interchange Format** (RFC 2849): Text representation of directory entries and change records. |
| **OID** | **Object Identifier**: Dotted decimal globally unique identifier (e.g., `1.3.6.1.4.1.1466.115.121.1.15` for DirectoryString). |
| **SASL** | **Simple Authentication and Security Layer** (RFC 4422): Framework decoupling authentication (GSSAPI, EXTERNAL, SCRAM) from LDAP. |
| **SSF** | **Security Strength Factor**: Integer representing effective cryptographic key strength (e.g., `128` or `256` for TLS). |

---

## 3. Fundamentals

### 3.1 The Directory Information Tree (DIT)
The DIT is an inverted tree (analogous to DNS or a filesystem, but indexed bottom-up in DN notation):

```
                    [ root "" ]
                         |
                 [ dc=org ]
                         |
                 [ dc=example ]   <-- Naming Context / Base DN: dc=example,dc=org
                 /            \
      [ ou=people ]          [ ou=groups ]
       /        \                 |
[ uid=alice ] [ uid=bob ]   [ cn=admins ]
```

- **DN**: `uid=alice,ou=people,dc=example,dc=org` (RFC 4514 string representation; special characters `, + " \ < > ;` must be escaped).
- **RDN**: `uid=alice` (or multi-valued RDN such as `cn=Alice+uid=alice`).

### 3.2 Entries, Attributes, and `objectClass`
Every entry has:
1. A **DN**.
2. One or more `objectClass` values.
3. Attributes permitted or required by those `objectClass` definitions.

`objectClass` comes in three kinds (RFC 4512):
| Kind | Purpose | Instantiation Rule | Examples |
| :--- | :--- | :--- | :--- |
| **ABSTRACT** | Base template for inheritance | Cannot be used alone | `top` |
| **STRUCTURAL** | Defines the core identity/type of the entry | Every entry MUST have **exactly one** structural chain (e.g., `inetOrgPerson` inherits `organizationalPerson` → `person` → `top`) | `organization`, `organizationalUnit`, `inetOrgPerson`, `posixGroup`, `groupOfNames` |
| **AUXILIARY** | Mix-in that adds extra attributes to an existing structural entry | Optional; multiple allowed | `posixAccount`, `shadowAccount`, `ldapPublicKey` |

> **Critical Rule**: You cannot change an entry's structural `objectClass` via `ldapmodify` in LDAPv3; doing so requires deleting and re-adding the entry. Also, `posixGroup` (RFC 2307) is `STRUCTURAL`, whereas `groupOfNames` is `STRUCTURAL`—you cannot combine two unrelated structural classes on one entry unless using `rfc2307bis` (where `posixGroup` is `AUXILIARY`).

### 3.3 Schema & Matching Rules
An attribute definition specifies:
- **SYNTAX** (OID): Data format (e.g., `DirectoryString` UTF-8, `IA5String` ASCII, `Integer`, `GeneralizedTime`).
- **EQUALITY / ORDERING / SUBSTR Matching Rules**:
  - `caseIgnoreMatch` (e.g., `uid`, `cn`, `mail`): `Alice` == `alice`.
  - `caseExactMatch` (e.g., `homeDirectory`, `uidNumber`? No, `uidNumber` uses `integerMatch`).
  - `distinguishedNameMatch` (e.g., `member`, `uniqueMember`): normalizes DN spacing/escaping.
- **SINGLE-VALUE**: Restricts attribute to at most one value (default is multi-valued).

### 3.4 LDIF Syntax (RFC 2849)
LDIF serves two roles:
1. **Content LDIF** (representing entries):
```ldif
dn: uid=alice,ou=people,dc=example,dc=org
objectClass: top
objectClass: inetOrgPerson
objectClass: posixAccount
cn: Alice Smith
sn: Smith
uid: alice
uidNumber: 10001
gidNumber: 10001
homeDirectory: /home/alice
loginShell: /bin/bash
mail: alice@example.org
# Base64-encoded value uses double colon (::)
description:: VGVzdCB1c2Vy
```
2. **Change LDIF** (representing mutations with `changetype: add | modify | delete | modrdn`):
```ldif
dn: uid=alice,ou=people,dc=example,dc=org
changetype: modify
replace: loginShell
loginShell: /bin/zsh
-
add: mail
mail: alice.smith@example.org
```
Note the `-` separator between modification operations within a single `changetype: modify` record, and blank lines separating distinct entries. Lines exceeding 76 columns may be folded with a single leading space on the continuation line.

### 3.5 LDAP Protocol Operations (RFC 4511)
LDAP is a stateful, connection-oriented client-server protocol over TCP (ASN.1 BER encoded PDUs):
1. **Bind**: Authenticates the session (`Simple` DN+password, `Anonymous`, or `SASL`). Every connection starts anonymous until `Bind` succeeds.
2. **Search**: Queries the DIT using:
   - `baseObject`: Starting DN.
   - `scope`: `base` (0, target entry only), `one` (1, immediate children), `sub` (2, entire subtree).
   - `derefAliases`: `never`, `searching`, `finding`, `always`.
   - `sizeLimit` / `timeLimit`.
   - `filter` (RFC 4515): Prefix polish notation:
     - Equality: `(uid=alice)`
     - Presence: `(mail=*)`
     - Substring: `(cn=Ali*)`
     - Approx: `(cn~=Alise)`
     - Logical AND: `(&(objectClass=posixAccount)(uidNumber>=10000))`
     - Logical OR: `(|(uid=alice)(uid=bob))`
     - Logical NOT: `(!(loginShell=/sbin/nologin))`
     - Extensible match (e.g., matching rule OID): `(cn:caseExactMatch:=Alice)`
   - `attributes`: List of requested attributes (`*` = all user attributes, `+` = all operational attributes like `entryUUID`, `memberOf`, `createTimestamp`, `1.1` = DN only).
3. **Add**: Creates a new leaf entry (parent must already exist).
4. **Modify**: Atomically applies `add`, `delete`, or `replace` attribute changes to one entry.
5. **Delete**: Removes a leaf entry (must have no children).
6. **ModifyDN (ModRDN)**: Renames or moves an entry.
7. **Compare**: Server-side boolean check if an attribute has a specific value (useful for checking passwords without reading `userPassword`).
8. **Extended**: Protocol extensions such as **StartTLS** (OID `1.3.6.1.4.1.1466.20037`) or **Password Modify** (RFC 3062, OID `1.3.6.1.4.1.4203.1.11.1`).
9. **Unbind**: Closes the session cleanly.

---

## 4. Architecture

### 4.1 OpenLDAP `slapd` Component Architecture
```mermaid
flowchart TB
    Client["LDAP Clients<br/>(ldapsearch, SSSD, Postfix, Dovecot)"]
    Listener["Network Listeners<br/>(ldap://:389, ldaps://:636, ldapi:///)"]
    Frontend["slapd Frontend<br/>(BER Decode, TLS/SASL, Limits, RootDSE)"]
    Overlays["Overlays Stack<br/>(memberOf, refint, syncprov, ppolicy, accesslog)"]
    Backend["Database Backend<br/>(back-mdb / LMDB, back-config, back-monitor)"]
    Storage["Persistent Storage<br/>(/var/lib/ldap/*.mdb, /etc/ldap/slapd.d)"]

    Client -->|"TCP / Unix Socket"| Listener
    Listener --> Frontend
    Frontend -->|"cn=config"| Backend
    Frontend --> Overlays
    Overlays --> Backend
    Backend --> Storage
```

- **Frontend**: Handles socket accept, ASN.1 BER decoding/encoding, TLS handshake (OpenSSL or GnuTLS), SASL negotiation (Cyrus SASL), and dispatches operations to the matching naming context.
- **Special Backends**:
  - `cn=config` (`back-config`): Stores live daemon configuration as an LDAP DIT in `/etc/ldap/slapd.d` (Debian) or `/etc/openldap/slapd.d` (RHEL).
  - `cn=Monitor` (`back-monitor`): Read-only runtime telemetry (connections, threads, operations, waiters).
  - `RootDSE` (`""`): Unauthenticated metadata entry advertising `namingContexts`, `supportedLDAPVersion`, `supportedSASLMechanisms`, `supportedExtension`, and `subschemaSubentry`.
- **Overlays**: Intercept operations before/after the backend. Key overlays:
  - `memberOf`: Automatically maintains reverse `memberOf` operational attributes on user entries when `groupOfNames` `member` changes.
  - `refint`: Referential integrity—updates or deletes DN references (e.g., `member`) when a referenced entry is renamed or deleted.
  - `syncprov`: Provider-side state tracking (`entryCSN`, `contextCSN`, `syncUUID`) for `syncrepl` replication.
  - `ppolicy`: Password complexity, history, expiration, and lockout policies.
- **Primary Storage Backend (`back-mdb`)**: Uses **LMDB** (Lightning Memory-Mapped Database)—a B+tree key-value store mapped directly into virtual memory via `mmap(2)` with copy-on-write MVCC (readers never block writers, writers never block readers, zero-copy reads).

---

## 5. Internal Mechanisms

### 5.1 Wire Protocol & Transport Modes
1. **Plain LDAP (`ldap://:389`)**: Cleartext TCP unless upgraded via **StartTLS** (Extended Operation `1.3.6.1.4.1.1466.20037` negotiates TLS on the existing TCP socket before `Bind`).
2. **LDAPS (`ldaps://:636`)**: Implicit TLS—TLS handshake occurs immediately upon TCP three-way handshake, before any LDAP PDU.
3. **LDAPI (`ldapi:///run/slapd/ldapi`)**: Unix domain socket. Enables **`SASL EXTERNAL`** authentication where `slapd` uses `SO_PEERCRED` (`getsockopt`) to obtain the client's kernel-verified `uid`/`gid` without passwords.

### 5.2 `slapd` Process & Concurrency Model
- `slapd` runs as a **single multi-threaded process** (`slapd` daemon).
- Uses `epoll(7)` (on Linux) for I/O multiplexing across client sockets and a configurable worker thread pool (`olcThreads`, default 16).
- **LMDB (`back-mdb`)**:
  - `id2entry.mdb` stores full serialized entries keyed by 64-bit `entryID`.
  - `dn2id.mdb` maps normalized DNs to `entryID`s.
  - Attribute index databases (e.g., `uid.mdb`, `objectClass.mdb`) map attribute values to IDL (ID Lists).
  - Requires `olcDbMaxSize` (virtual address space reservation for `mmap`); on 64-bit Linux, setting e.g. `1073741824` (1 GiB) reserves virtual address space without pre-allocating physical RAM.

### 5.3 Replication (`syncrepl`, RFC 4533)
`syncrepl` is a pull-based consumer-initiated synchronization protocol:
- **Provider** loads `syncprov` overlay, stamping every entry with `entryUUID` and `entryCSN` (Change Sequence Number: `YYYYMMDDHHMMSS.uuuuuuZ#SSSSSS#SID#counter`) and updating `contextCSN` on the suffix root.
- **Consumer** connects via `Sync Request Control`:
  - `refreshOnly`: Polls at `interval=dd:hh:mm:ss`.
  - `refreshAndPersist`: Holds a persistent search open; provider pushes changes immediately after initial sync.
- Consumer stores `contextCSN` as a sync cookie so reconnects transfer only deltas.

### 5.4 Enterprise Identity Integration Mechanisms
- **NSS (`libnss_sss` / `libnss_ldap`)**: Translates `getpwnam()`, `getgrnam()` C library calls into LDAP `posixAccount`/`posixGroup` lookups via `/etc/nsswitch.conf`.
- **PAM (`pam_sss` / `pam_ldap`)**: Authenticates interactive logins by performing an LDAP `Bind` (or Kerberos AS-REQ) using the user's password.
- **SSSD (System Security Services Daemon)**: Sits between NSS/PAM and OpenLDAP/Kerberos/AD. Provides local LDB caching (offline login), connection pooling, enumeration control, and `sudo`/`autofs`/SSH-key integration (`AuthorizedKeysCommand /usr/bin/sss_ssh_authorizedkeys`).
- **Kerberos (MIT/Heimdal KDC)**: Authentication only (AuthN). OpenLDAP can serve as the KDC backend or authenticate via **SASL GSSAPI** (Kerberos tickets), while LDAP provides authorization attributes (AuthZ: groups, UIDs, shells).
- **OIDC / SAML (Keycloak / Dex / Shibboleth)**: Web SSO identity providers federate against OpenLDAP via LDAP `Bind` + group search, issuing signed JWTs (OIDC) or XML assertions (SAML 2.0) to web apps.
- **SSH Certificates (`ssh-keygen -s ca_key`)**: Eliminates distributing `authorized_keys` or storing keys in LDAP (`ldapPublicKey`). A central CA signs short-lived user certificates (`principals` = LDAP `uid` or group roles) after verifying identity via OIDC/Kerberos/LDAP.

---

## 6. Dependencies

| Dependency | Purpose | Failure Impact if Missing |
| :--- | :--- | :--- |
| **LMDB (`liblmdb`)** | B+tree storage engine for `back-mdb` | `slapd` cannot open database |
| **OpenSSL / GnuTLS** | TLS for LDAPS (636) and StartTLS (389) | Encrypted binds fail; `slapd` may refuse startup if TLS certs unreadable |
| **Cyrus SASL (`libsasl2`)** | `EXTERNAL`, `GSSAPI`, `PLAIN`, `SCRAM` mechanisms | `ldapi://` `EXTERNAL` auth and Kerberos `GSSAPI` fail |
| **NTP / Chrony** | Sub-second clock sync across nodes | `syncrepl` CSN ordering breaks; Kerberos tickets fail (`KRB_AP_ERR_SKEW`) |
| **DNS (Forward & Reverse PTR)** | Hostname resolution, SRV records, SASL GSSAPI SPN canonicalization | Kerberos/SASL and TLS SAN verification fail |
| **`systemd` / `nsswitch` / `PAM`** | Daemon lifecycle and OS identity integration | Service management or OS login fails |

---

## 7. Command-Line Interface

### 7.1 `ldapsearch` (13-Dimension Analysis)
1. **Binary identity**: `/usr/bin/ldapsearch`; package `ldap-utils` (Debian/Ubuntu) or `openldap-clients` (RHEL-family); OpenLDAP client suite.
2. **Purpose & problem solved**: Executes LDAP Search operations against a directory server to query, filter, and export entries in LDIF.
3. **Syntax grammar**: `ldapsearch [options] [filter [attributes...]]`
4. **Options & modifiers**:
   - `-H <URI>`: Server URI (`ldap://`, `ldaps://`, `ldapi:///`).
   - `-x`: Simple authentication (instead of default SASL).
   - `-D <binddn>`: Bind DN.
   - `-W` / `-w <pw>` / `-y <pwfile>`: Prompt for password / inline password / read from file.
   - `-Y <mech>`: SASL mechanism (e.g., `-Y EXTERNAL`, `-Y GSSAPI`).
   - `-Z` / `-ZZ`: Issue StartTLS (`-Z` continues on failure, `-ZZ` requires success).
   - `-b <searchbase>`: Base DN for search.
   - `-s <base|one|sub|children>`: Search scope.
   - `-LLL`: Suppress LDIF comments, version header, and search result summary.
   - `-o ldif-wrap=no`: Disable 76-column line wrapping.
5. **Input**: CLI flags, `/etc/ldap/ldap.conf` (Debian) or `/etc/openldap/ldap.conf` (RHEL), `~/.ldaprc`, env vars (`LDAPURI`, `LDAPBASE`).
6. **Output**: `stdout` in LDIFv1 format; `stderr` for TLS/SASL/bind diagnostics.
7. **Side effects**: Read-only query (network/daemon logs only).
8. **Permissions**: Any user; `-Y EXTERNAL` over `ldapi:///` passes caller's UID/GID (`root` maps to `gidNumber=0+uidNumber=0,cn=peercred,cn=external,cn=auth`).
9. **Exit status**: `0` = success (`LDAP_SUCCESS`); non-zero = LDAP result code (e.g., `32` No Such Object, `49` Invalid Credentials, `50` Insufficient Access, `255` connection error).
10. **Verification**: Pipe to `grep` or compare `numEntries` (without `-LLL`).
11. **Error diagnosis**:
    - `ldap_sasl_bind(SIMPLE): Can't contact LDAP server (-1)`: Daemon down, firewall, or TLS CA untrusted (`TLS_CACERT` / `LDAPTLS_REQCERT`).
    - `Invalid credentials (49)`: Wrong password or non-existent Bind DN.
    - `No such object (32)`: Wrong `-b` search base or ACL hides the subtree.
12. **Discovery**: `man 1 ldapsearch`, `ldapsearch -VV`, `apropos ldap`.
13. **Distribution notes**: Debian uses `/etc/ldap/ldap.conf` and links against GnuTLS (by default); RHEL uses `/etc/openldap/ldap.conf` and links against OpenSSL.

### 7.2 `ldapmodify` (13-Dimension Analysis)
1. **Binary identity**: `/usr/bin/ldapmodify` (hard/symlinked with `ldapadd`); `ldap-utils` (Debian) / `openldap-clients` (RHEL).
2. **Purpose & problem solved**: Applies online `add`, `modify`, `delete`, and `modrdn` mutations to a running `slapd` via LDAP protocol (including live `cn=config` edits).
3. **Syntax grammar**: `ldapmodify [options] [-f ldif_file]`
4. **Options & modifiers**:
   - `-a`: Default to `add` mode (equivalent to invoking `ldapadd`).
   - `-c`: Continuous operation mode (do not abort on first error).
   - `-n`: Dry-run (show what would be done without sending write PDUs).
   - `-H`, `-x`, `-D`, `-W`, `-Y`, `-ZZ`: Same connection/auth flags as `ldapsearch`.
5. **Input**: Change LDIF from `-f <file>` or `stdin`.
6. **Output**: `stdout` prints `modifying entry "..."` / `adding new entry "..."`; `stderr` prints LDAP errors.
7. **Side effects**: Mutates live DIT or `cn=config` on disk immediately; triggers overlays (`memberOf`, `refint`, `syncprov`).
8. **Permissions**: Requires `slapd` ACL write permission (`olcAccess`) or `olcRootDN` bind (e.g., `sudo ldapmodify -Y EXTERNAL -H ldapi:///`).
9. **Exit status**: `0` on full success; LDAP error code on failure (e.g., `20` Type or value exists, `65` Object class violation, `50` Insufficient access, `80` Other/internal config error).
10. **Verification**: Query the modified entry with `ldapsearch`.
11. **Error diagnosis**:
    - `Object class violation (65)`: Missing `MUST` attribute or illegal attribute for the entry's `objectClass`.
    - `Insufficient access (50)`: Missing write ACL; check `olcAccess` with `slapcat -n 0`.
    - `Type or value exists (20)`: Attempting `add:` on an attribute value that already exists.
12. **Discovery**: `man 1 ldapmodify`, `man 5 ldif`.
13. **Distribution notes**: Same binary behavior; `ldapi:///` path is `/var/run/slapd/ldapi` (Debian) vs `/var/run/ldapi` or `/run/openldap/slapd.sock` (check `ss -xl`).

### 7.3 `slapcat` (13-Dimension Analysis)
1. **Binary identity**: `/usr/sbin/slapcat`; `slapd` (Debian) / `openldap-servers` (RHEL).
2. **Purpose & problem solved**: Offline/direct database-level export of an entire `slapd` backend (including `cn=config` or user DIT) to LDIF, bypassing ACLs and network listeners.
3. **Syntax grammar**: `slapcat [-n dbnum | -b suffix] [-F configdir] [-l out.ldif]`
4. **Options & modifiers**:
   - `-n 0`: Export database 0 (`cn=config`).
   - `-n 1` or `-b dc=example,dc=org`: Export the primary user database.
   - `-F <confdir>`: Path to `slapd.d` directory.
   - `-l <file>`: Write LDIF output to file instead of `stdout`.
5. **Input**: Reads `/etc/ldap/slapd.d` (or `/etc/openldap/slapd.d`) and LMDB files directly from disk.
6. **Output**: Full LDIF including operational attributes (`entryUUID`, `entryCSN`, `creatorsName`, `createTimestamp`) essential for disaster recovery.
7. **Side effects**: Read-only on `back-mdb` (LMDB MVCC allows safe online `slapcat` reads, though stopping `slapd` guarantees quiescent point-in-time consistency).
8. **Permissions**: Must run as `root` or the `slapd` service user (`openldap` on Debian, `ldap` on RHEL) to read database files.
9. **Exit status**: `0` on success; `1` on config/DB open error.
10. **Verification**: Inspect exported LDIF for `contextCSN` and expected entry count (`grep -c '^dn: ' backup.ldif`).
11. **Error diagnosis**: `slap_startup failed` → wrong `-F` path or corrupt `cn=config` LDIF.
12. **Discovery**: `man 8 slapcat`, `man 8 slapadd`, `man 8 slaptest`.
13. **Distribution notes**: Debian config dir is `/etc/ldap/slapd.d`, DB dir `/var/lib/ldap`. RHEL/Symas config dir is `/etc/openldap/slapd.d`, DB dir `/var/lib/ldap`.

---

## 8. Configuration Language

OpenLDAP uses **OLC (On-Line Configuration)** stored in `cn=config` (`back-config`) as structured LDIF files inside `slapd.d/`.

### 8.1 Lexical & Syntactic Structure
- **Parser**: `slapd` reads `slapd.d/cn=config.ldif` at startup and accepts live updates via `ldapmodify` against `cn=config`. **Never edit files inside `slapd.d/` manually**—they carry CRC32 checksum headers and bypass schema validation.
- **Directives**: All configuration attributes use the `olc` prefix (e.g., `olcLogLevel`, `olcDatabase`, `olcSuffix`, `olcRootDN`, `olcAccess`, `olcTLSCertificateFile`).
- **Ordered Attributes**: Multi-valued ordered attributes use `{N}` index prefixes:
  - `{0}to attrs=userPassword ...`
  - `{1}to * ...`

### 8.2 Scope, Precedence, and `olcAccess` ACL Grammar
Global directives live in `cn=config`. Database-specific directives live in `olcDatabase={N}mdb,cn=config`. Overlays are children of the database (`olcOverlay={0}memberof,olcDatabase={1}mdb,cn=config`).

**`olcAccess` Grammar** (`man 5 slapd.access`):
```text
olcAccess: {<n>}to <what>
  [ by <who> [<accesslevel>] [<control>] ]+
```
- **Evaluation**: Top-down by `{n}` rule index; within a rule, top-down by `by` clause. **First match wins** unless `<control>` is `continue` or `break`. Implicit final rule: `by * none`.
- **Example**:
```ldif
olcAccess: {0}to attrs=userPassword,shadowLastChange
  by self write
  by anonymous auth
  by dn.exact="uid=sssd-bind,ou=services,dc=example,dc=org" read
  by * none
olcAccess: {1}to *
  by dn.exact="gidNumber=0+uidNumber=0,cn=peercred,cn=external,cn=auth" manage
  by users read
  by * none
```
- **Access Levels (cumulative)**: `none` < `disclose` < `auth` < `compare` < `search` < `read` < `write` < `manage`.

### 8.3 Validation & Error Behavior
- **Validation**: `slaptest -u -F /etc/ldap/slapd.d` verifies syntax, schema, and database consistency.
- **Error Behavior**: `ldapmodify` against `cn=config` is **atomic and fail-closed**: if an attribute or ACL syntax is invalid, `slapd` rejects the LDAP Modify PDU with error `80` (`Other`) or `65` and leaves the running configuration unchanged.

---

## 9. Installation and Implementation

### 9.1 Debian/Ubuntu vs. RHEL-Family Comparison
| Aspect | Debian / Ubuntu | RHEL 8/9 / Rocky / Alma |
| :--- | :--- | :--- |
| Server Package | `slapd` | `openldap-servers` (via EPEL or Symas repo on RHEL 8/9) |
| Client Package | `ldap-utils` | `openldap-clients` |
| Service User/Group | `openldap:openldap` | `ldap:ldap` |
| Config Directory | `/etc/ldap/slapd.d` | `/etc/openldap/slapd.d` |
| Client Config | `/etc/ldap/ldap.conf` | `/etc/openldap/ldap.conf` |
| Database Directory | `/var/lib/ldap` | `/var/lib/ldap` |
| LDAPI Socket | `/var/run/slapd/ldapi` | `/var/run/ldapi` (or `/run/openldap/slapd.sock`) |
| TLS Library | GnuTLS (default) | OpenSSL |

### 9.2 Step-by-Step Manual Implementation (Debian 12 / Ubuntu 24.04)
```bash
# 1. Install packages
sudo apt-get update && sudo apt-get install -y slapd ldap-utils

# 2. Reconfigure base suffix & admin password interactively (or via debconf)
sudo dpkg-reconfigure slapd
# Set domain: example.org -> Base DN: dc=example,dc=org, Backend: MDB

# 3. Verify LDAPI local root access & running databases
sudo ldapsearch -Y EXTERNAL -H ldapi:/// -b cn=config -LLL "(olcDatabase=*)" dn olcSuffix
```

#### Configuring TLS (LDAPS + StartTLS)
Ensure `/etc/ldap/certs/{ca.crt,ldap.crt,ldap.key}` are owned by `openldap:openldap` with `0640` on the key:
```ldif
# tls.ldif
dn: cn=config
changetype: modify
replace: olcTLSCACertificateFile
olcTLSCACertificateFile: /etc/ldap/certs/ca.crt
-
replace: olcTLSCertificateFile
olcTLSCertificateFile: /etc/ldap/certs/ldap.crt
-
replace: olcTLSCertificateKeyFile
olcTLSCertificateKeyFile: /etc/ldap/certs/ldap.key
```
Apply and enable `ldaps:///` in `/etc/default/slapd` (`SLAPD_SERVICES="ldap:/// ldaps:/// ldapi:///"`), then `systemctl restart slapd`.

#### Enabling `memberOf` and `refint` Overlays
```ldif
# overlays.ldif
dn: cn=module{0},cn=config
changetype: modify
add: olcModuleLoad
olcModuleLoad: memberof
olcModuleLoad: refint

dn: olcOverlay=memberof,olcDatabase={1}mdb,cn=config
changetype: add
objectClass: olcOverlayConfig
objectClass: olcMemberOf
olcOverlay: memberof
olcMemberOfDangling: ignore
olcMemberOfRefInt: TRUE
olcMemberOfGroupOC: groupOfNames
olcMemberOfMemberAD: member
olcMemberOfMemberOfAD: memberOf

dn: olcOverlay=refint,olcDatabase={1}mdb,cn=config
changetype: add
objectClass: olcOverlayConfig
objectClass: olcRefintConfig
olcOverlay: refint
olcRefintAttribute: memberof member manager owner
```

#### Configuring `syncrepl` (Provider + Consumer)
On **Provider**: load `syncprov` module and add `olcOverlay=syncprov,olcDatabase={1}mdb,cn=config` with `olcSpCheckpoint: 100 10`.  
On **Consumer**: add `olcSyncrepl` to `olcDatabase={1}mdb,cn=config`:
```ldif
olcSyncrepl: rid=001 provider=ldaps://ldap1.example.org
  bindmethod=simple binddn="uid=repl,ou=services,dc=example,dc=org"
  credentials="StrongReplSecret" searchbase="dc=example,dc=org"
  type=refreshAndPersist retry="5 5 300 +" tls_reqcert=demand
```

#### Client Integration via SSSD (`/etc/sssd/sssd.conf`, mode `0600`)
```ini
[sssd]
services = nss, pam, ssh
domains = example.org

[domain/example.org]
id_provider = ldap
auth_provider = ldap
ldap_uri = ldaps://ldap1.example.org,ldaps://ldap2.example.org
ldap_search_base = dc=example,dc=org
ldap_id_use_start_tls = False
ldap_tls_reqcert = demand
ldap_tls_cacert = /etc/ssl/certs/example-ca.crt
cache_credentials = True
enumerate = False
```

---

## 10. Verification and Validation

1. **Service & Socket Check**:
   ```bash
   systemctl status slapd
   ss -tlnp | grep -E '389|636'
   ```
2. **Configuration Integrity**:
   ```bash
   sudo slaptest -u -F /etc/ldap/slapd.d
   ```
3. **TLS & StartTLS Probe**:
   ```bash
   openssl s_client -connect ldap1.example.org:636 -CAfile /etc/ldap/certs/ca.crt </dev/null
   ldapsearch -ZZ -H ldap://ldap1.example.org -x -b dc=example,dc=org -s base "(objectClass=*)"
   ```
4. **Overlay Verification (`memberOf`)**:
   ```bash
   ldapsearch -H ldaps://ldap1.example.org -x -b uid=alice,ou=people,dc=example,dc=org memberOf
   ```
5. **Replication Sync Check (`contextCSN` parity)**:
   ```bash
   ldapsearch -H ldaps://ldap1.example.org -x -b dc=example,dc=org -s base contextCSN
   ldapsearch -H ldaps://ldap2.example.org -x -b dc=example,dc=org -s base contextCSN
   ```
6. **SSSD / NSS / PAM Verification**:
   ```bash
   getent passwd alice
   id alice
   ```

---

## 11. Troubleshooting

### 11.1 10-Step Structured Diagnostic Method
1. **Define symptom**: Exact command, client host, target URI, and LDAP error code.
2. **Verify OS service & sockets**: `systemctl status slapd`, `ss -tlnp | grep slapd`, `ss -xl | grep ldapi`.
3. **Verify DNS & NTP**: `dig +short ldap1.example.org`, `chronyc tracking`.
4. **Test raw TCP & TLS**: `nc -vz ldap1.example.org 636`, `openssl s_client -connect ...`.
5. **Test RootDSE anonymous**: `ldapsearch -H ldaps://... -x -b "" -s base +`.
6. **Test Bind isolation**: Separate bind authentication (`whoami` via `ldapwhoami`) from search authorization.
7. **Inspect `slapd` debug logs**: `olcLogLevel: stats` (256) or `acl` (128) or `sync` (16384) via `journalctl -u slapd`.
8. **Inspect `cn=config` ACLs & schemas**: `sudo slapcat -n 0 | grep -A 10 olcAccess`.
9. **Check filesystem permissions & SELinux/AppArmor**: `ls -la /var/lib/ldap /etc/ldap/certs`, `ausearch -m avc` / `aa-status`.
10. **Verify client stack (SSSD)**: `sssctl domain-status example.org`, `sss_cache -E` (invalidate cache), `/var/log/sssd/sssd_example.org.log`.

### 11.2 Common Failure Modes
| Symptom / Error | Root Cause | Resolution |
| :--- | :--- | :--- |
| `Can't contact LDAP server (-1)` over `ldaps://` | Untrusted CA, expired cert, or SAN hostname mismatch | Set `TLS_CACERT` in `ldap.conf`; verify SAN matches URI hostname |
| `Invalid credentials (49)` | Wrong password, wrong Bind DN, or `userPassword` ACL lacks `by anonymous auth` | Check `olcAccess` rule `{0}` for `auth` permission |
| `Insufficient access (50)` | Missing `write` or `read` ACL for the bound identity | Inspect `olcAccess` ordering; remember first-match-wins |
| `Object class violation (65)` | Missing `MUST` attribute or mixing two `STRUCTURAL` classes | Check schema (`cn=Subschema`); use `AUXILIARY` classes |
| Consumer `syncrepl` out of sync | Clock skew, expired/wrong repl credentials, or `olcServerID` collision | Sync NTP, verify `contextCSN` on both, check `journalctl -u slapd` |
| `slapd` fails to start after `slapadd` | `slapadd` was run as `root`, leaving `.mdb` files owned by `root:root` | `chown -R openldap:openldap /var/lib/ldap` (or `ldap:ldap` on RHEL) |

---

## 12. Security

1. **Enforce Transport Encryption (`olcSecurity`)**:
   Set `olcSecurity: ssf=128` (or `simple_bind=128`) on `olcDatabase={1}mdb,cn=config` to forbid cleartext password binds over unencrypted `ldap://`.
2. **Least-Privilege `olcAccess`**:
   Never grant `by * read` on `userPassword` or sensitive PII. Restrict `olcRootDN` to `ldapi:///` `EXTERNAL` where possible.
3. **Dedicated Bind Accounts**:
   Create low-privilege service accounts (e.g., `uid=postfix-bind`, `uid=sssd-bind`) with read-only ACLs scoped to required subtrees and attributes.
4. **Password Hashing**:
   Avoid `{CLEARTEXT}` or unsalted `{MD5}`/`{SHA}`. Use `{SSHA}` or `pw-sha2` (`{SSHA512}`) / `pw-argon2` (`{ARGON2}`).
5. **Private Key Protection**:
   TLS private keys (`0640`, owned by `root:openldap`) and AppArmor/SELinux confinement prevent credential exfiltration.

---

## 13. Advanced Engineering

### 13.1 High Availability: Multi-Provider `syncrepl` (N-Way Multi-Master)
- Assign unique `olcServerID` values (`1 ldap://ldap1.example.org`, `2 ldap://ldap2.example.org`).
- Load `syncprov` on both nodes and configure bidirectional `olcSyncrepl` + `olcMirrorMode: TRUE`.
- Place **HAProxy** (TCP mode with LDAP health checks) or **DNS SRV** records in front of consumers; direct writes to a single active provider or use `olcMirrorMode` carefully to avoid `entryCSN` split-brain conflicts.

### 13.2 Indexing & LMDB Tuning
- Unindexed search filters force a full scan of `id2entry.mdb`. Add indexes to `olcDbIndex`:
  ```ldif
  olcDbIndex: objectClass eq
  olcDbIndex: uid,mail,cn eq,pres,sub
  olcDbIndex: member,memberOf eq
  olcDbIndex: entryUUID,entryCSN eq
  ```
  Run `slapindex` (offline) after adding new indexes to existing data.
- Set `olcDbMaxSize` comfortably above projected data size (e.g., `4294967296` for 4 GiB) and `olcDbCheckpoint: 1024 5` for write durability.

### 13.3 Backup & Disaster Recovery
- Always back up **both** `cn=config` (`slapcat -n 0 -l config.ldif`) and the user DIT (`slapcat -n 1 -l data.ldif`).
- **Restore**: Stop `slapd`, clear `/var/lib/ldap/*`, run `slapadd -n 1 -l data.ldif` as `openldap` (`sudo -u openldap slapadd ...`), and start `slapd`.

---

## 14. Practical Laboratories

### Lab F5.1: Hardened OpenLDAP with TLS, `memberOf`, `syncrepl`, and Fault Injection
1. **Learning Objective**: Deploy a two-node replicated OpenLDAP directory with TLS, `memberOf`/`refint`, and SSSD client integration, then diagnose injected ACL, TLS, and replication faults.
2. **Required Knowledge**: F5 Sections 1–13, D1 (X.509 PKI).
3. **Required Environment**: 3 Linux VMs or containers (`ldap1`, `ldap2`, `client1`) on Debian 12 or Rocky 9.
4. **Topology**:
   ```
   [client1 (SSSD)] --(ldaps:636)--> [ldap1 (Provider, SID=1)] <--(syncrepl/ldaps)--> [ldap2 (Consumer, SID=2)]
   ```
5. **Addressing & Naming**: `10.10.20.11` (`ldap1.lab.local`), `10.10.20.12` (`ldap2.lab.local`), `10.10.20.20` (`client1.lab.local`), Base DN `dc=lab,dc=local`.
6. **Initial Conditions**: Fresh OS installs, `/etc/hosts` or DNS populated, internal CA certs distributed.
7. **Tasks**:
   - Install `slapd` and `ldap-utils` on `ldap1` and `ldap2`.
   - Configure TLS (`ldaps:///`) on both nodes.
   - Load `memberof`, `refint`, and `syncprov` on `ldap1`.
   - Create `ou=people`, `ou=groups`, user `uid=jdoe` (`inetOrgPerson` + `posixAccount`), and group `cn=devs` (`groupOfNames`).
   - Configure `refreshAndPersist` `syncrepl` on `ldap2`.
   - Configure SSSD on `client1` and verify `getent passwd jdoe`.
8. **Expected Behavior**: Adding `jdoe` to `cn=devs` on `ldap1` automatically populates `memberOf` on `jdoe` and replicates to `ldap2` within 1 second.
9. **Verification Commands**:
   - `ldapsearch -H ldaps://ldap2.lab.local -x -b dc=lab,dc=local "(uid=jdoe)" memberOf`
   - `getent passwd jdoe` on `client1`.
10. **Failure Scenarios (Fault Injection)**:
    - **Fault A**: Change `olcAccess` on `ldap1` so `userPassword` lacks `by anonymous auth`. Observe `Invalid credentials (49)` on client login.
    - **Fault B**: Point `ldap2` `olcSyncrepl` to `ldaps://10.10.20.11` (IP instead of SAN hostname) with `tls_reqcert=demand`. Observe TLS verification failure in `journalctl -u slapd`.
    - **Fault C**: Run `slapadd` as `root` on `ldap2`, then try `systemctl start slapd`. Observe LMDB permission denied.
11. **Systematic Troubleshooting**: Follow Section 11.1 steps 1–10 to isolate each injected fault without blind restarts.
12. **Cleanup & Recovery**: Restore `olcAccess`, revert `provider=ldaps://ldap1.lab.local`, `chown -R openldap:openldap /var/lib/ldap`.
13. **Further Experiments**: Promote `ldap2` to multi-provider (`olcMirrorMode: TRUE`) and test concurrent writes.

---

## 15. Assessment

| Level | Competency | Assessment Prompt |
| :--- | :--- | :--- |
| **Level 1 (Recall)** | Core concepts | Explain the difference between `DN` and `RDN`, and between `STRUCTURAL` and `AUXILIARY` `objectClass`es. |
| **Level 2 (Comprehension)** | Protocol & tools | Write an `ldapsearch` command using StartTLS (`-ZZ`) and a filter finding all active `posixAccount` users whose `loginShell` is not `/sbin/nologin`. |
| **Level 3 (Application)** | Implementation | Author an `olcAccess` rule set allowing users to update their own `userPassword` and `mail`, anonymous users to authenticate, and an `sssd-bind` service account to read all attributes except `userPassword`. |
| **Level 4 (Analysis)** | Troubleshooting | A client receives `ldap_bind: Invalid credentials (49)` even with the verified correct password. List three distinct server-side causes and how to isolate each. |
| **Level 5 (Architecture)** | System design | Design a fault-tolerant enterprise identity architecture integrating OpenLDAP, Kerberos, SSSD, OIDC, and SSH certificates, explaining which component handles AuthN vs. AuthZ at each layer. |

---

## 16. References

- **RFC 4510**: *Lightweight Directory Access Protocol (LDAP): Technical Specification Road Map*
- **RFC 4511**: *Lightweight Directory Access Protocol (LDAP): The Protocol*
- **RFC 4512**: *Lightweight Directory Access Protocol (LDAP): Directory Information Models*
- **RFC 4513**: *Lightweight Directory Access Protocol (LDAP): Authentication Methods and Security Mechanisms*
- **RFC 4514**: *Lightweight Directory Access Protocol (LDAP): String Representation of Distinguished Names*
- **RFC 4515**: *Lightweight Directory Access Protocol (LDAP): String Representation of Search Filters*
- **RFC 4533**: *The Lightweight Directory Access Protocol (LDAP) Content Synchronization Operation (`syncrepl`)*
- **RFC 2849**: *The LDAP Data Interchange Format (LDIF) - Technical Specification*
- **RFC 4120**: *The Kerberos Network Authentication Service (V5)*
- **OpenLDAP 2.6 Administrator's Guide**: https://www.openldap.org/doc/admin26/
- **Linux Man-Pages**: `slapd(8)`, `slapd-config(5)`, `slapd.access(5)`, `slapd-mdb(5)`, `ldapsearch(1)`, `ldapmodify(1)`, `slapcat(8)`, `sssd-ldap(5)`
