# F5: Directory Services, LDAP, OpenLDAP, and Enterprise Identity

> **Domain**: F — Identity, Mail, and Web Infrastructure  
> **Module**: F5  
> **Status**: Complete  
> **Prerequisites**: A1 (Linux Architecture & Kernel), B2 (DNS & Name Resolution), C1 (Systemd & Service Management), D1 (TLS/PKI & Cryptography)

---

## 1. Introduction and Problem Definition

### 1.1 What Is a Directory Service?
A **directory service** is a specialized, hierarchical, read-optimized distributed database engineered to store, organize, and retrieve descriptive attributes about entities—users, groups, hosts, services, cryptographic keys, printers, and policy objects—across an enterprise network.

Think of a directory service as the **authoritative phonebook and organizational chart** of an infrastructure, except every entry is strongly typed by a formal schema, indexed for sub-millisecond lookups, and protected by fine-grained access controls.

### 1.2 The Problem Solved
On a single isolated Linux host, identity lives in flat text files: `/etc/passwd` (accounts), `/etc/group` (group memberships), and `/etc/shadow` (password hashes). As soon as an organization grows beyond a handful of hosts, flat files fail along four axes:

1. **Identity fragmentation ($O(N \times M)$ management)**: Creating, updating, or revoking a user across $M$ servers requires mutating $M$ independent copies of `/etc/passwd`. When an engineer leaves the company, missing even one host leaves an active backdoor.
2. **Authorization drift**: Group memberships (`sudo`, `docker`, `developers`) and numeric `uidNumber`/`gidNumber` mappings diverge between hosts, breaking NFS file ownership and consistent privilege boundaries.
3. **No centralized authentication or policy enforcement**: Password complexity, expiration, account lockout after failed attempts, and audit logging cannot be enforced uniformly across standalone `/etc/shadow` files.
4. **Why not a general-purpose SQL RDBMS?**: Relational databases (PostgreSQL, MariaDB) are engineered for **OLTP**—complex multi-table joins, arbitrary ad-hoc schemas, and high-frequency transactional writes. Enterprise identity workloads are the inverse: **100:1 to 10,000:1 read-to-write ratio**, naturally hierarchical (Organization → Department → User), and requiring standardized OS/application protocols rather than custom SQL schemas per application.

### 1.3 Alternatives and Historical Motivation
| Mechanism | Strengths | Weaknesses | Typical Scope |
| :--- | :--- | :--- | :--- |
| Local `/etc/passwd` + `/etc/shadow` | Zero network dependency; works in single-user recovery | No centralization; $O(N)$ host management; no lockout policy | Single host / emergency root fallback |
| NIS / YP (Yellow Pages) | Simple flat maps (`passwd.byname`) | Cleartext network traffic, no hierarchy, weak security | Legacy Unix (obsolete) |
| **LDAP (OpenLDAP / 389-DS / AD)** | Standardized protocol (RFC 4511), hierarchical DIT, extensible schema, fine-grained ACLs, TLS/SASL | Schema/ACL learning curve; eventual consistency in async replication | Enterprise Unix/Linux, mail, VPN, SSO backing store |
| RDBMS (PostgreSQL) | ACID transactions, rich SQL joins | Non-standard for OS NSS/PAM; no native DIT or referral model | Application-specific user tables |
| Cloud IdP (OIDC / SAML) | Browser SSO federation across SaaS | Requires HTTP/browser flows; still relies on LDAP/AD/local store for POSIX/SSH | Web SSO & SaaS federation |

---

## 2. History and Terminology

### 2.1 Evolution
- **X.500 (1988, ITU-T / ISO)**: The original global OSI directory standard using **DAP** (Directory Access Protocol) over the full 7-layer OSI networking stack. DAP's ASN.1/OSI complexity made it too heavy for desktop workstations and TCP/IP networks.
- **D-DAP / LDAPv1 (1993, RFC 1487)**: Created at the University of Michigan (Tim Howes, Steve Kille, et al.) as a lightweight TCP/IP gateway ("Lightweight DAP") translating client requests to X.500 servers.
- **LDAPv2 (1995, RFC 1777)**: Evolved into a standalone directory server (`slapd`) without requiring X.500 underneath. Deprecated by RFC 3494 because it lacked UTF-8 encoding, protocol extensibility, and StartTLS.
- **LDAPv3 (1997 / revised 2006, RFC 4510–4519)**: The modern standard. Introduced mandatory UTF-8 strings, **SASL** authentication, **StartTLS**, referrals, controls, extended operations, and self-describing schema discovery via `cn=Subschema`.
- **OpenLDAP (1998–Present)**: Open-source reference implementation forked from the University of Michigan `slapd` codebase. Modern OpenLDAP (2.4/2.5/2.6) features the memory-mapped **LMDB** (`back-mdb`) storage engine and live **On-Line Configuration** (`cn=config`).

### 2.2 Directory Information Tree and Schema Architecture

Rather than memorizing isolated acronyms, investigate how LDAP models enterprise identity as an object-oriented hierarchical database:
- **The Directory Information Tree (`DIT`)**: Unlike relational databases that store records in flat tables, LDAP organizes entries into a hierarchical tree termed the Directory Information Tree (`DIT`), rooted at a base domain component suffix (such as `dc=example,dc=org`).
- **Addressing Entries (`DN` & `RDN`)**: Every object possesses a globally unique **Distinguished Name (`DN`)** tracing its full path from leaf to root (`uid=alice,ou=people,dc=example,dc=org`). The leftmost element is the **Relative Distinguished Name (`RDN`)**, which must be unique among sibling entries in the same container.
- **Attributes and Schema Enforcement**: An entry is a collection of typed attributes governed by formal schema definitions. Attributes are bound by specific syntaxes and matching rules (e.g., case-ignore string matching).
- **Object Classes (`STRUCTURAL` vs. `AUXILIARY`)**: Every entry is governed by one or more `objectClass` definitions. An entry **MUST** belong to exactly one **STRUCTURAL** class inheritance chain (e.g., `inetOrgPerson` $\to$ `organizationalPerson` $\to$ `person` $\to$ `top`), defining its fundamental entity type. Additional capabilities are attached via **AUXILIARY** classes (such as `posixAccount` for Linux `uidNumber`/`gidNumber` attributes).
- **Data Interchange and Modifications (`LDIF`)**: Directory state is manipulated and exported using the LDAP Data Interchange Format (`LDIF`, RFC 2849), a standard text format for records, schema updates, and changelogs.
- **Global Standards Identification (`OID`)**: Every attribute type and object class is registered with a globally unique dotted-decimal Object Identifier (`OID`, e.g., `1.3.6.1.4.1.1466.115.121.1.15`).
- **Authentication and Encryption Strength (`SASL` & `SSF`)**: Clients authenticate either via simple password binds over TLS or via Simple Authentication and Security Layer (`SASL`, RFC 4422) mechanisms like `EXTERNAL` (using UNIX socket peer credentials) or `GSSAPI` (Kerberos). The server measures cryptographic protection using the Security Strength Factor (`SSF`), enforcing minimum thresholds before permitting sensitive binds.

---

## 3. Fundamentals

### 3.1 The Directory Information Tree (DIT)
Unlike a relational table where rows sit flat and are joined by foreign keys, an LDAP directory is an **inverted tree**. Every entry—except the virtual root `""`—has exactly one parent.

```text
                    [ root "" ]  (RootDSE)
                         |
                  [ dc=org ]
                         |
                  [ dc=example ]   <-- Naming Context / Base DN: dc=example,dc=org
                  /            \
       [ ou=people ]          [ ou=groups ]
        /        \                 |
[ uid=alice ] [ uid=bob ]   [ cn=admins ]
```

Notice the **bottom-up** naming order in a DN (RFC 4514):
- Whereas a filesystem path goes root-to-leaf (`/org/example/people/alice`), an LDAP **DN** goes **leaf-to-root**, separated by commas:
  `uid=alice,ou=people,dc=example,dc=org`
- Here, `uid=alice` is the **RDN** (Relative Distinguished Name), and `ou=people,dc=example,dc=org` is the parent DN.
- Special characters inside an RDN value (`, + " \ < > ;` and leading/trailing spaces) must be backslash-escaped per RFC 4514 (e.g., `cn=Smith\, Alice`).

### 3.2 Entries, Attributes, and `objectClass` Inheritance
Every entry in the DIT consists of:
1. A unique **DN**.
2. One or more **`objectClass`** values.
3. **Attributes** permitted (`MAY`) or required (`MUST`) by those `objectClass` definitions.

`objectClass` definitions fall into three strict categories (RFC 4512):

| Kind | Purpose | Instantiation Rule | Examples |
| :--- | :--- | :--- | :--- |
| **ABSTRACT** | Base template for inheritance | Cannot be instantiated alone; inherited by other classes | `top` |
| **STRUCTURAL** | Defines the core identity/entity type | Every entry MUST have **exactly one** structural inheritance chain (e.g., `inetOrgPerson` → `organizationalPerson` → `person` → `top`) | `organization`, `organizationalUnit`, `inetOrgPerson`, `posixGroup`, `groupOfNames` |
| **AUXILIARY** | Mix-in adding extra attributes to an existing structural entry | Optional; zero, one, or many allowed on a single entry | `posixAccount`, `shadowAccount`, `ldapPublicKey` |

> **Critical Rule (Structural Class Chain)**:
> 1. You **cannot** change an entry's structural `objectClass` in-place with `ldapmodify` in LDAPv3; doing so requires deleting and re-adding the entry.
> 2. You **cannot** combine two unrelated `STRUCTURAL` classes on the same entry. For example, in classic RFC 2307 (`nis.schema`), `posixGroup` is `STRUCTURAL` and `groupOfNames` is also `STRUCTURAL`—putting both on one group triggers `Object class violation (65)`. Modern deployments either separate POSIX groups from `groupOfNames` or use `rfc2307bis` (where `posixGroup` is `AUXILIARY`).

### 3.3 Schema, Syntaxes, and Matching Rules
An attribute type definition specifies two things:
1. **SYNTAX** (OID): What bytes are valid (e.g., `DirectoryString` = UTF-8, `IA5String` = 7-bit ASCII, `Integer`, `GeneralizedTime` `YYYYMMDDHHMMSSZ`).
2. **Matching Rules (`EQUALITY`, `ORDERING`, `SUBSTR`)**: How the server compares values during searches and uniqueness checks:
   - `caseIgnoreMatch` (e.g., `uid`, `cn`, `mail`): `"Alice"` matches `(uid=alice)`.
   - `caseExactMatch` (e.g., `homeDirectory`, `loginShell`): `"/Home/alice"` does **not** match `"/home/alice"`.
   - `integerMatch` / `integerOrderingMatch` (e.g., `uidNumber`): Numeric comparison (`uidNumber>=10000` compares integers, not lexicographical strings).
   - `distinguishedNameMatch` (e.g., `member`, `uniqueMember`): Normalizes whitespace around commas and escapes before comparing DNs.
3. **`SINGLE-VALUE`**: By default, LDAP attributes are **multi-valued** (e.g., one user can have three `mail` addresses). Attributes marked `SINGLE-VALUE` (e.g., `uidNumber`, `gidNumber`, `homeDirectory`) reject a second value.

### 3.4 LDAP Protocol Operations (RFC 4511)
LDAP is a **stateful, connection-oriented** client-server protocol over TCP using binary **ASN.1 BER** (Basic Encoding Rules) PDUs. Every TCP connection begins in an **anonymous** state until a `Bind` succeeds:

1. **Bind**: Authenticates the session (`Simple` DN + password, `Anonymous` empty DN/password, or `SASL` multi-step challenge/response).
2. **Search**: Queries the DIT using five parameters:
   - `baseObject`: Starting DN (e.g., `ou=people,dc=example,dc=org`).
   - `scope`: `base` (`0`, target entry only), `one` (`1`, immediate children only), or `sub` (`2`, base + entire subtree).
   - `derefAliases`: `never`, `searching`, `finding`, `always`.
   - `sizeLimit` / `timeLimit`: Maximum entries returned / seconds spent.
   - `filter` (RFC 4515): **Prefix (Polish) notation** enclosed in parentheses:
     - Equality: `(uid=alice)`
     - Presence: `(mail=*)`
     - Substring: `(cn=Ali*)`
     - Approximate: `(cn~=Alise)`
     - Greater/Less-or-equal: `(uidNumber>=10000)` (note: LDAP has no `>` or `<`, only `>=` and `<=`)
     - Logical AND: `(&(objectClass=posixAccount)(uidNumber>=10000))`
     - Logical OR: `(|(uid=alice)(uid=bob))`
     - Logical NOT: `(!(loginShell=/sbin/nologin))`
     - Extensible match: `(cn:caseExactMatch:=Alice)`
   - `attributes`: Requested attribute list (`*` = all user attributes, `+` = all operational attributes such as `entryUUID`, `memberOf`, `createTimestamp`, `1.1` = return DNs only with zero attributes).
3. **Add**: Creates a new leaf entry (its parent DN must already exist).
4. **Modify**: Atomically applies `add`, `delete`, or `replace` attribute changes to one existing entry.
5. **Delete**: Removes a leaf entry (must have zero children).
6. **ModifyDN (ModRDN)**: Renames an entry's RDN or moves it to a new `newSuperior` parent.
7. **Compare**: Server-side boolean check (`COMPARE_TRUE` / `COMPARE_FALSE`) testing whether an attribute holds a given value—useful for verifying group membership or passwords without reading `userPassword`.
8. **Extended**: Protocol extensions identified by OID, notably **StartTLS** (`1.3.6.1.4.1.1466.20037`) and **Password Modify** (RFC 3062, `1.3.6.1.4.1.4203.1.11.1`).
9. **Unbind**: Cleanly closes the session.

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

- **Listeners & Frontend**: Accepts TCP/Unix connections, decodes ASN.1 BER PDUs, handles TLS negotiation (OpenSSL or GnuTLS) and SASL handshakes (Cyrus SASL), enforces global limits, and routes each request to the matching naming context (`olcSuffix`).
- **Special Backends**:
  - `cn=config` (`back-config`): Stores the live daemon configuration as an LDAP DIT in `/etc/ldap/slapd.d` (Debian) or `/etc/openldap/slapd.d` (RHEL). Changes via `ldapmodify` take effect immediately without restarting `slapd`.
  - `cn=Monitor` (`back-monitor`): Read-only runtime telemetry (active connections, thread pool usage, operation counters, waiters).
  - `RootDSE` (`""`): Unauthenticated metadata entry advertising `namingContexts`, `supportedLDAPVersion`, `supportedSASLMechanisms`, `supportedExtension`, and `subschemaSubentry`.
- **Overlays**: Pluggable interceptors stacked between the frontend and the storage backend. They inspect or rewrite operations before and after the backend executes them:
  - `memberOf`: Automatically maintains reverse `memberOf` operational attributes on user entries whenever a `groupOfNames` `member` attribute is added or removed.
  - `refint` (Referential Integrity): Automatically updates or removes DN references (e.g., `member`, `manager`, `owner`) across the DIT when a referenced entry is renamed or deleted.
  - `syncprov`: Provider-side state tracking (`entryCSN`, `contextCSN`, `syncUUID`) for `syncrepl` replication.
  - `ppolicy`: Enforces password complexity, history, expiration, and account lockout policies.
- **Primary Storage Backend (`back-mdb`)**: Built on **LMDB** (Lightning Memory-Mapped Database)—a B+tree key-value store mapped directly into `slapd`'s virtual address space via `mmap(2)`. Its **MVCC** (Multi-Version Concurrency Control) architecture means readers never block writers and writers never block readers, delivering zero-copy reads directly from the OS page cache.

---

## 5. Internal Mechanisms

### 5.1 Wire Protocol & Transport Modes
OpenLDAP supports three distinct listener URIs:
1. **Plain LDAP (`ldap://:389`)**: Starts as cleartext TCP. Can be upgraded in-place to TLS via the **StartTLS** Extended Operation (`1.3.6.1.4.1.1466.20037`) before sending credentials.
2. **LDAPS (`ldaps://:636`)**: Implicit TLS—the TLS handshake runs immediately after the TCP three-way handshake, before any LDAP PDU is exchanged.
3. **LDAPI (`ldapi:///run/slapd/ldapi`)**: Unix domain socket. Enables **`SASL EXTERNAL`** authentication: `slapd` queries the Linux kernel via `getsockopt(..., SO_PEERCRED, ...)` to obtain the connecting process's kernel-verified `uid` and `gid`, mapping `root` (`uid=0,gid=0`) to `gidNumber=0+uidNumber=0,cn=peercred,cn=external,cn=auth` without any password.

### 5.2 `slapd` Process & LMDB Storage Internals
- `slapd` runs as a **single multi-threaded process** using `epoll(7)` on Linux for non-blocking socket I/O multiplexing and a worker thread pool (`olcThreads`, default `16`).
- Inside `/var/lib/ldap/`:
  - `data.mdb` (backed by LMDB) holds multiple logical sub-databases:
    - `id2entry`: Full serialized entries keyed by 64-bit `entryID`.
    - `dn2id`: Normalized DNs mapped to `entryID`s.
    - Attribute index sub-databases (`uid`, `objectClass`, `mail`, `member`, etc.): Map attribute values to sorted **IDL** (ID Lists) so filters avoid full table scans.
  - `lock.mdb`: Coordinates MVCC reader/writer slots.
  - `olcDbMaxSize` (e.g., `1073741824` = 1 GiB) reserves **virtual address space** for `mmap(2)` on 64-bit Linux; it does *not* pre-allocate physical RAM or disk blocks until data is written.

### 5.3 Replication (`syncrepl`, RFC 4533)
`syncrepl` is a **consumer-initiated, pull-based** synchronization protocol:
1. The **Provider** loads `syncprov`, stamping every modified entry with a globally unique `entryUUID` and a monotonically increasing **CSN** (`entryCSN`, format `YYYYMMDDHHMMSS.uuuuuuZ#SSSSSS#SID#counter`), and updates `contextCSN` on the suffix root.
2. The **Consumer** connects to the provider with a `Sync Request Control`:
   - `refreshOnly`: Polls periodically (`interval=dd:hh:mm:ss`).
   - `refreshAndPersist`: Performs an initial sync and then holds a persistent search open so the provider streams changes in real time.
3. On each sync cycle, the consumer sends its last known `contextCSN` as a **sync cookie**; the provider transmits only entries whose `entryCSN` is newer than the cookie, plus a delete/present phase so deleted entries are pruned on consumers.

### 5.4 Enterprise Identity Integration Mechanisms
An enterprise Linux estate typically layers multiple specialized systems rather than forcing LDAP to do everything:
- **NSS (`libnss_sss` / `libnss_ldap`)**: Hooks C library calls (`getpwnam()`, `getgrnam()`, `getent`) via `/etc/nsswitch.conf` to resolve POSIX accounts and groups from LDAP.
- **PAM (`pam_sss` / `pam_ldap`)**: Hooks interactive authentication (`sshd`, `sudo`, `login`) by performing an LDAP `Bind` (or Kerberos AS-REQ) on the user's behalf.
- **SSSD (System Security Services Daemon)**: Sits between NSS/PAM and OpenLDAP/Kerberos/AD. Caches entries in a local LDB database for **offline authentication**, pools persistent LDAP connections, disables expensive `enumerate` scans, and serves SSH public keys (`AuthorizedKeysCommand /usr/bin/sss_ssh_authorizedkeys`).
- **Kerberos (MIT/Heimdal KDC)**: Handles **Authentication (AuthN)** via cryptographic tickets without sending passwords over the network; OpenLDAP authenticates clients via **SASL GSSAPI** and provides **Authorization (AuthZ)** attributes (groups, UIDs, shells).
- **OIDC / SAML (Keycloak / Dex / Shibboleth)**: Web SSO identity providers bind to OpenLDAP to verify credentials and group memberships, then issue signed JWTs (OIDC) or XML assertions (SAML 2.0) to web applications.
- **SSH Certificates (`ssh-keygen -s ca_key`)**: Replaces static `authorized_keys` distribution and `ldapPublicKey` attributes. A short-lived user certificate signed by an internal SSH CA embeds `principals` derived from LDAP `uid`/groups.

---

## 6. Dependencies

| Dependency | Purpose | Failure Impact if Missing or Broken |
| :--- | :--- | :--- |
| **LMDB (`liblmdb`)** | B+tree `mmap` storage engine for `back-mdb` | `slapd` cannot open or write the directory database |
| **OpenSSL / GnuTLS** | TLS encryption for LDAPS (636) and StartTLS (389) | Encrypted binds fail; `slapd` refuses startup if cert/key paths are unreadable |
| **Cyrus SASL (`libsasl2`)** | `EXTERNAL`, `GSSAPI`, `PLAIN`, `SCRAM` authentication | `ldapi://` `EXTERNAL` root admin access and Kerberos `GSSAPI` fail |
| **NTP / Chrony** | Sub-second clock synchronization across nodes | `syncrepl` CSN ordering breaks; Kerberos tickets fail (`KRB_AP_ERR_SKEW`) |
| **DNS (Forward & Reverse PTR)** | Hostname resolution, SRV records, TLS SAN & SPN matching | TLS hostname verification and SASL GSSAPI fail |
| **`systemd` / `nsswitch` / `PAM`** | Daemon lifecycle and OS identity integration | Service management or OS login fails |

---

## 7. Command-Line Interface

### 7.1 `ldapsearch`

#### Quick Reference (13-Dimension Summary)
1. **Binary identity**: `/usr/bin/ldapsearch`; package `ldap-utils` (Debian/Ubuntu) or `openldap-clients` (RHEL-family).
2. **Purpose**: Executes LDAP Search operations against a directory server and outputs matching entries in LDIF.
3. **Syntax grammar**: `ldapsearch [options] [filter [attributes...]]`
4. **Key options**: `-H <URI>`, `-x` (simple bind), `-D <binddn>`, `-W`/`-w <pw>`/`-y <file>`, `-Y <mech>`, `-Z`/`-ZZ` (StartTLS), `-b <base>`, `-s <base|one|sub|children>`, `-LLL` (clean LDIF), `-o ldif-wrap=no`.
5. **Input**: CLI flags, `/etc/ldap/ldap.conf` (Debian) or `/etc/openldap/ldap.conf` (RHEL), `~/.ldaprc`, env vars (`LDAPURI`, `LDAPBASE`).
6. **Output**: `stdout` in LDIFv1 format; `stderr` for bind/TLS/SASL diagnostics.
7. **Side effects**: Read-only query (writes only to server access logs).
8. **Permissions**: Any user; `-Y EXTERNAL` over `ldapi:///` passes caller's kernel `uid`/`gid`.
9. **Exit status**: `0` = `LDAP_SUCCESS`; non-zero = LDAP result code (`32` No Such Object, `49` Invalid Credentials, `50` Insufficient Access, `255` connection error).
10. **Verification**: Inspect `numEntries` (without `-LLL`) or pipe to `grep`.
11. **Error diagnosis**: `-1` Can't contact server (network/TLS CA); `49` Invalid credentials; `32` wrong `-b` base or ACL hiding subtree.
12. **Discovery**: `man 1 ldapsearch`, `ldapsearch -VV`, `apropos ldap`.
13. **Distribution notes**: Debian links against GnuTLS and reads `/etc/ldap/ldap.conf`; RHEL links against OpenSSL and reads `/etc/openldap/ldap.conf`.

#### Full Command Pedagogy (A–J)

**A. Problem & Motivation**  
Before you can debug SSSD logins, Postfix virtual mailbox lookups, or `olcAccess` ACLs, you need a deterministic way to speak raw LDAP directly to `slapd`—bypassing client caches and application layers. `ldapsearch` is the diagnostic microscope for LDAP: it lets you test exact bind identities, transport security (StartTLS vs. LDAPS vs. LDAPI), search scopes, filter syntax, and ACL visibility from the command line.

**B. Command Identity**  
`/usr/bin/ldapsearch` is part of the OpenLDAP client utilities (`ldap-utils` on Debian/Ubuntu, `openldap-clients` on RHEL/Rocky/Alma). It is a pure LDAPv3 protocol client (not a local database reader) and works against OpenLDAP, 389 Directory Server, and Microsoft Active Directory.

**C. Syntax Grammar**
```text
ldapsearch [connection-opts] [auth-opts] [search-opts] [output-opts] [filter [attributes...]]
```
Notice the positional order at the end: the **LDAP filter** comes *first*, followed by zero or more **attribute names** to project.

**D. Token-by-Token Explanation**  
Consider a production service-account query:
```bash
ldapsearch -x -H ldaps://ldap1.example.org -D "uid=sssd-bind,ou=services,dc=example,dc=org" -W -b "ou=people,dc=example,dc=org" -s sub "(objectClass=inetOrgPerson)" uid cn mail memberOf
```
- `ldapsearch`: Invokes the OpenLDAP search client.
- `-x`: Selects **Simple Authentication** (DN + password). Without `-x`, `ldapsearch` defaults to **SASL** and will fail if no SASL mechanism is configured.
- `-H ldaps://ldap1.example.org`: Target server URI. Using the DNS hostname (not an IP) is critical so TLS certificate SAN validation succeeds.
- `-D "uid=sssd-bind,ou=services,dc=example,dc=org"`: The **Bind DN** authenticating the session.
- `-W`: Prompts interactively on `/dev/tty` for the bind password (keeps secrets out of shell history and `ps aux`).
- `-b "ou=people,dc=example,dc=org"`: Sets `baseObject`—where in the DIT the search begins.
- `-s sub`: Sets scope to **subtree** (searches `baseObject` and all descendants; alternatives are `base` and `one`).
- `"(objectClass=inetOrgPerson)"`: RFC 4515 search filter. Always quote filters in the shell so parentheses `(` `)` and `*` are not interpreted by `bash`.
- `uid cn mail memberOf`: Attribute projection list. Note that `memberOf` is an **operational attribute**—if you omit the attribute list (or pass `*`), `slapd` returns only user attributes unless you explicitly name `memberOf` or pass `+`.

**E. Engineering Decision Analysis**
1. **StartTLS (`ldap://:389` + `-ZZ`) vs. LDAPS (`ldaps://:636`)**:
   - *StartTLS (389)* uses the IANA-standardized LDAP port and upgrades a plaintext TCP connection via Extended Operation `1.3.6.1.4.1.1466.20037`. However, if a client forgets `-ZZ` (or misconfigures `-Z`), it can silently fall back or leak metadata before TLS starts.
   - *LDAPS (636)* establishes TLS from byte 0 (implicit TLS). There is zero possibility of plaintext protocol downgrade on the wire, and firewall rules are unambiguous (block 389, allow 636). **Production recommendation**: Prefer **LDAPS (636)** for all network clients, or enforce `olcSecurity: ssf=128` if port 389 is open.
2. **Local Auth (`/etc/passwd`) vs. Centralized LDAP**:
   - Keep emergency root and local service daemons (`postfix`, `www-data`, `openldap`) in `/etc/passwd` so the host can boot and recover if the network or LDAP server is down.
   - Store human users and shared enterprise groups in **LDAP** (consumed via SSSD with `cache_credentials = True`) for single-point revocation, centralized password policy, and consistent UIDs across hosts.
3. **Simple Bind (`-x -D`) vs. SASL (`-Y EXTERNAL` / `-Y GSSAPI`)**:
   - Use `-Y EXTERNAL -H ldapi:///` for local `root` administration of `cn=config` (no password needed; kernel `SO_PEERCRED` authenticates). Use `-x -D` over TLS for service accounts (`sssd-bind`, `postfix-bind`), or `-Y GSSAPI` when Kerberos is deployed.

**F. Input/Output Semantics**
- **Inputs**: Flags override environment variables (`LDAPURI`, `LDAPBASE`), which override `~/.ldaprc` and `/etc/ldap/ldap.conf` (Debian) or `/etc/openldap/ldap.conf` (RHEL).
- **Outputs**: `stdout` emits LDIFv1 records separated by blank lines; `stderr` emits TLS/SASL/error messages.
- **Exit codes**: `0` = success; `32` (`No such object`) = missing `-b` base or hidden by ACL; `49` (`Invalid credentials`) = bad password/DN; `50` (`Insufficient access`) = ACL denied; `255` (`-1`) = TCP/TLS connection failure.

**G. Reproducible Execution & Observation**
```bash
$ ldapsearch -LLL -x -H ldaps://ldap1.example.org \
  -D "uid=sssd-bind,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" "(uid=alice)" uid cn mail memberOf
Enter LDAP Password:
dn: uid=alice,ou=people,dc=example,dc=org
cn: Alice Smith
uid: alice
mail: alice@example.org
memberOf: cn=admins,ou=groups,dc=example,dc=org
```

**H. Variations & Counterexamples**
- **Query RootDSE anonymously** (discover naming contexts and extensions):
  `ldapsearch -x -H ldaps://ldap1.example.org -b "" -s base +`
- **Scripting without line wrapping**:
  `ldapsearch -LLL -o ldif-wrap=no -x -H ldapi:/// -b dc=example,dc=org "(uid=alice)"`
- **Counterexample (forgetting `-x` or quoting)**:
  Running `ldapsearch -H ldaps://ldap1.example.org (uid=alice)` fails twice: `bash` throws a syntax error on `(uid=alice)`, and without `-x` `ldapsearch` attempts SASL negotiation and prints `ldap_sasl_interactive_bind_s: Unknown authentication method (-6)`.

**I. Verification & Troubleshooting**
- If TLS fails with `-1`: run `LDAPTLS_CACERT=/etc/ldap/certs/ca.crt ldapsearch -d 1 ...` to trace TLS certificate verification.
- If a search returns `0` entries unexpectedly: test the same query with `sudo ldapsearch -Y EXTERNAL -H ldapi:/// ...` to distinguish "entry does not exist" from "ACL hid the entry from your bind DN".

**J. Discovery & Transfer**
`man 1 ldapsearch`, `man 5 ldap.conf`, `ldapsearch -VV` (shows linked TLS library—GnuTLS vs OpenSSL). The same `-H`, `-D`, `-W`, `-x`, `-Y`, `-ZZ` flags transfer directly to `ldapmodify`, `ldapdelete`, `ldapwhoami`, and `ldappasswd`.

---

### 7.2 `ldapmodify`

#### Quick Reference (13-Dimension Summary)
1. **Binary identity**: `/usr/bin/ldapmodify` (paired with `ldapadd`); `ldap-utils` (Debian) / `openldap-clients` (RHEL).
2. **Purpose**: Applies online `add`, `modify`, `delete`, and `modrdn` mutations to a running `slapd` via LDAP protocol (including live `cn=config` updates).
3. **Syntax grammar**: `ldapmodify [options] [-f ldif_file]`
4. **Key options**: `-a` (default to `add` mode), `-c` (continuous mode—don't stop on first error), `-n` (dry-run), plus `-H`, `-x`, `-D`, `-W`, `-Y`, `-ZZ`.
5. **Input**: Change LDIF from `-f <file>` or `stdin`.
6. **Output**: `stdout` prints `modifying entry "..."` / `adding new entry "..."`; `stderr` prints LDAP errors.
7. **Side effects**: Mutates live DIT or `cn=config` immediately; triggers overlays (`memberOf`, `refint`, `syncprov`).
8. **Permissions**: Requires `slapd` ACL write permission (`olcAccess`) or `olcRootDN` bind.
9. **Exit status**: `0` on success; LDAP error code (`20` Type/value exists, `65` Object class violation, `50` Insufficient access, `80` Other).
10. **Verification**: Query the modified entry with `ldapsearch`.
11. **Error diagnosis**: `65` = missing `MUST` or illegal attribute; `50` = ACL denied; `20` = duplicate attribute value.
12. **Discovery**: `man 1 ldapmodify`, `man 5 ldif`.
13. **Distribution notes**: `ldapi:///` socket path is `/var/run/slapd/ldapi` (Debian) vs `/var/run/ldapi` or `/run/openldap/slapd.sock` (RHEL/Symas).

#### Full Command Pedagogy (A–J)

**A. Problem & Motivation**  
Because OpenLDAP stores both directory data (`back-mdb`) and server configuration (`cn=config`) in live databases, you should never edit `slapd.d/*.ldif` files directly on disk (doing so breaks CRC32 checksums and bypasses schema/ACL validation). `ldapmodify` sends atomic LDAP Add/Modify/Delete/ModifyDN PDUs to the running `slapd`, ensuring schema checks, `olcAccess` rules, and overlays (`memberOf`, `refint`, `syncprov`) fire properly.

**B. Command Identity**  
`/usr/bin/ldapmodify` (`ldap-utils` / `openldap-clients`). `ldapadd` is simply `ldapmodify -a` (adds entries when `changetype:` is omitted).

**C. Syntax Grammar**
```text
ldapmodify [connection-opts] [auth-opts] [-a] [-c] [-n] [-v] [-f ldif_file]
```

**D. Token-by-Token Explanation**
```bash
sudo ldapmodify -Y EXTERNAL -H ldapi:/// -f /tmp/enable-tls.ldif
```
- `sudo`: Elevates to `uid=0,gid=0` so the kernel `SO_PEERCRED` check on the Unix socket identifies the caller as local `root`.
- `ldapmodify`: Invokes the online modification client.
- `-Y EXTERNAL`: Selects the SASL `EXTERNAL` mechanism (credentials come from the transport layer—here, Unix socket peer credentials—rather than a password).
- `-H ldapi:///`: Connects over the local Unix domain socket.
- `-f /tmp/enable-tls.ldif`: Reads change records from `/tmp/enable-tls.ldif` (if `-f` is omitted, `ldapmodify` reads from `stdin`, useful for heredocs `<<'EOF'`).

**E. Engineering Decision Analysis**
- **Online `ldapmodify` vs. Offline `slapadd`**:
  - Use `ldapmodify` for all routine provisioning, password updates, group edits, and `cn=config` changes while `slapd` stays online serving clients.
  - Reserve `slapadd` for initial bulk disaster recovery (loading 100,000+ entries from a `slapcat` backup with `slapd` stopped), because `slapadd` bypasses network/PDU overhead and writes `entryUUID`/`entryCSN` operational attributes directly.

**F. Input/Output Semantics**
- **Input**: Expects **Change LDIF** (with `changetype: modify`, `add`, `delete`, or `modrdn`) unless `-a` is passed, in which case **Content LDIF** is treated as `changetype: add`.
- **Output**: Prints one confirmation line per processed DN to `stdout`. On error, aborts immediately (unless `-c` is given) and returns the LDAP result code as its exit status.

**G. Reproducible Execution & Observation**
```bash
$ ldapmodify -x -H ldaps://ldap1.example.org -D "cn=admin,dc=example,dc=org" -W <<'EOF'
dn: uid=alice,ou=people,dc=example,dc=org
changetype: modify
replace: loginShell
loginShell: /bin/zsh
-
add: mail
mail: alice.smith@example.org
EOF
Enter LDAP Password:
modifying entry "uid=alice,ou=people,dc=example,dc=org"
```

**H. Variations & Counterexamples**
- **Dry-run validation**: `ldapmodify -n -Y EXTERNAL -H ldapi:/// -f change.ldif` checks local LDIF parsing without sending write PDUs.
- **Counterexample (missing `-` separator)**: Omitting the `-` line between `replace: loginShell` and `add: mail` causes `ldapmodify: invalid format (line 6)` because the parser expects another attribute value for `loginShell`.
- **Counterexample (unquoted `changetype: modify` on Content LDIF without `-a`)**: Feeding a plain LDIF export (without `changetype:`) to `ldapmodify` without `-a` fails with `missing changetype`.

**I. Verification & Troubleshooting**
- Always verify mutations with `ldapsearch` targeting the modified DN.
- Error `80 (Other)` when modifying `cn=config` usually means a bad file path (e.g., unreadable TLS key) or invalid `olcAccess` syntax; check `journalctl -u slapd` for the exact parser message.

**J. Discovery & Transfer**
`man 1 ldapmodify`, `man 5 ldif`. Identical workflow for `ldapadd` and `ldapdelete`.

---

### 7.3 `slapcat`

#### Quick Reference (13-Dimension Summary)
1. **Binary identity**: `/usr/sbin/slapcat`; package `slapd` (Debian) / `openldap-servers` (RHEL).
2. **Purpose**: Direct database-level export of an entire `slapd` backend (`cn=config` or user DIT) to LDIF, bypassing ACLs and network listeners.
3. **Syntax grammar**: `slapcat [-n dbnum | -b suffix] [-F configdir] [-l out.ldif]`
4. **Key options**: `-n 0` (`cn=config`), `-n 1` / `-b <suffix>` (user DIT), `-F <confdir>`, `-l <outfile>`.
5. **Input**: Reads `/etc/ldap/slapd.d` (or `/etc/openldap/slapd.d`) and LMDB files directly from disk.
6. **Output**: Full LDIF including operational attributes (`entryUUID`, `entryCSN`, `creatorsName`, `createTimestamp`).
7. **Side effects**: Read-only on `back-mdb` (LMDB MVCC allows safe online reads; stopping `slapd` guarantees quiescent point-in-time consistency).
8. **Permissions**: Must run as `root` or the `slapd` service user (`openldap` / `ldap`) to read database files.
9. **Exit status**: `0` on success; `1` on config/DB open error.
10. **Verification**: Check `contextCSN` and entry count (`grep -c '^dn: ' backup.ldif`).
11. **Error diagnosis**: `slap_startup failed` → wrong `-F` path or corrupt `cn=config` LDIF.
12. **Discovery**: `man 8 slapcat`, `man 8 slapadd`, `man 8 slaptest`.
13. **Distribution notes**: Debian config `/etc/ldap/slapd.d`, DB `/var/lib/ldap`; RHEL config `/etc/openldap/slapd.d`, DB `/var/lib/ldap`.

#### Full Command Pedagogy (A–J)

**A. Problem & Motivation**  
`ldapsearch` is subject to `olcSizeLimit` (default 500 entries), `olcAccess` ACLs, and omits operational attributes (`entryUUID`, `entryCSN`, `creatorsName`, `pwdChangedTime`) unless explicitly requested. For **backups, disaster recovery, and auditing `cn=config`**, you need a complete, unfiltered dump of the raw database—which is what `slapcat` provides.

**B. Command Identity**  
`/usr/sbin/slapcat` (`slapd` / `openldap-servers`). Part of the server-side `slap*` offline/direct-DB toolset (`slapcat`, `slapadd`, `slapindex`, `slaptest`, `slappasswd`).

**C. Syntax Grammar**
```text
slapcat [-n dbnum | -b suffix] [-F slapd_d_dir] [-l output.ldif]
```

**D. Token-by-Token Explanation**
```bash
sudo slapcat -n 1 -F /etc/ldap/slapd.d -l /var/backups/ldap-data.ldif
```
- `sudo`: Reads root/openldap-owned LMDB files in `/var/lib/ldap`.
- `slapcat`: Invokes the direct backend exporter.
- `-n 1`: Selects database index `1` (in standard OpenLDAP setups, `-n 0` is `cn=config` and `-n 1` is the primary `mdb` user DIT). Alternatively, use `-b dc=example,dc=org` to select by suffix.
- `-F /etc/ldap/slapd.d`: Points `slapcat` to the `cn=config` directory so it knows where the databases live (optional if default path matches).
- `-l /var/backups/ldap-data.ldif`: Writes LDIF output directly to `/var/backups/ldap-data.ldif` instead of `stdout`.

**E. Engineering Decision Analysis**
- **`slapcat` vs. `ldapsearch` for Backups**:
  - Always use **`slapcat`** (for both `-n 0` and `-n 1`) for backups. `slapcat` preserves `entryUUID`, `entryCSN`, `structuralObjectClass`, and `userPassword` hashes regardless of ACLs, enabling exact `slapadd` restoration without breaking `syncrepl` replication state.
  - Use `ldapsearch` for application-level queries or selective exports where you *want* ACLs and operational filtering enforced.

**F. Input/Output Semantics**
- Reads `slapd.d` and `data.mdb` directly via `liblmdb`.
- Outputs Content LDIFv1 to `stdout` or `-l <file>`, including all operational attributes.
- Exit `0` on clean export; `1` if config or LMDB fails to open.

**G. Reproducible Execution & Observation**
```bash
$ sudo slapcat -n 0 | grep -E '^(dn:|olcSuffix:|olcAccess:)'
dn: cn=config
dn: olcDatabase={1}mdb,cn=config
olcSuffix: dc=example,dc=org
olcAccess: {0}to attrs=userPassword,shadowLastChange by self write by anonymous auth by * none
```

**H. Variations & Counterexamples**
- **Backup both config and data**:
  `sudo slapcat -n 0 -l /var/backups/cn-config.ldif && sudo slapcat -n 1 -l /var/backups/dit-data.ldif`
- **Counterexample (restore ownership trap)**: Restoring with `sudo slapadd -n 1 -l dit-data.ldif` as `root` creates `data.mdb` owned by `root:root`. When `systemd` starts `slapd` as `openldap` (or `ldap`), `slapd` crashes with `Permission denied`. Always run `sudo -u openldap slapadd ...` or `chown -R openldap:openldap /var/lib/ldap` afterward.

**I. Verification & Troubleshooting**
- Verify backup completeness: `grep -c '^dn: ' /var/backups/dit-data.ldif` and check `contextCSN:` at the suffix root.
- If `slapcat` reports `bdb/mdb_db_open: database ... cannot be opened`, verify `-F` points to the right distribution config directory (`/etc/ldap/slapd.d` vs `/etc/openldap/slapd.d`).

**J. Discovery & Transfer**
`man 8 slapcat`, `man 8 slapadd`, `man 8 slaptest`, `man 8 slapindex`.

---

## 8. Configuration Language

OpenLDAP uses two closely related text languages: **LDIF (RFC 2849)** for data and mutations, and **OLC (`cn=config`)** which stores server configuration as LDIF entries inside `slapd.d/`.

### 8.1 LDIF at the Character Level and Semantic Level

#### Character-Level Lexical Rules (RFC 2849)
1. **Attribute-Value Separator (`:` vs `::` vs `:<`)**:
   - `attr: value` (single colon + optional single space): Plain 7-bit printable ASCII (`SAFE-STRING`). Leading spaces after `: ` are stripped; trailing spaces are preserved!
   - `attr:: base64` (double colon): Value is **Base64-encoded**. Mandatory whenever a value contains non-ASCII UTF-8 characters (e.g., `cn:: TcO8bGxlcg==` for `Müller`), starts with a space/colon/`<`, or is binary (`jpegPhoto`).
   - `attr:< file:///path/to/blob`: Loads attribute bytes from a local file URI.
2. **Comments (`#`)**:
   - A `#` in **column 0** starts a comment line. A `#` anywhere else (e.g., `description: Ticket #42`) is literal data.
3. **Whitespace Folding (Line Continuation)**:
   - Lines exceeding 76 columns are folded by inserting a **newline followed by exactly one ASCII space (`0x20`)**:
     ```ldif
     description: This is a very long description that has been folded across
      two lines using a single leading space.
     ```
   - The LDIF parser **unfolds** by deleting `\n ` (the newline and that single space). If you accidentally put *two* spaces on the continuation line, the second space becomes part of the attribute value!
4. **Blank-Line Entry Boundaries**:
   - Records are separated by **one or more completely empty lines** (`\n\n`). A line containing spaces or tabs is **not** blank and will cause a parse error (`Invalid format`).

#### Semantic-Level Rules
1. **Content LDIF vs. Change LDIF**:
   - *Content LDIF* (used by `ldapsearch` output, `slapcat`, and `ldapadd`) lists `dn:` followed by `attr: value` pairs.
   - *Change LDIF* (used by `ldapmodify`) requires `changetype: add | modify | delete | modrdn` immediately after `dn:`.
2. **The `-` Separator in `changetype: modify`**:
   - A single `changetype: modify` record can bundle multiple `add:`, `delete:`, or `replace:` sub-operations on the same DN, separated by a single hyphen `-` on its own line:
     ```ldif
     dn: uid=alice,ou=people,dc=example,dc=org
     changetype: modify
     replace: loginShell
     loginShell: /bin/zsh
     -
     delete: description
     -
     add: mail
     mail: alice.ops@example.org
     ```
   - **Atomicity**: All sub-operations between blank lines are applied as a **single atomic transaction**—if `add: mail` fails schema validation, `replace: loginShell` is rolled back.

### 8.2 `cn=config` (OLC) & `olcAccess` ACLs

#### Character-Level & Structural Rules of `slapd.d/`
- `slapd` reads `/etc/ldap/slapd.d/cn=config.ldif` at startup. Every file inside `slapd.d/` begins with `# AUTO-GENERATED FILE - DO NOT EDIT` and a `# CRC32 ...` checksum. **Never edit these files with `vi`/`nano`**—always use `ldapmodify -Y EXTERNAL -H ldapi:///`.
- Directives use the `olc` prefix (`olcLogLevel`, `olcSuffix`, `olcRootDN`, `olcAccess`, `olcTLSCertificateFile`).
- **Ordered Multi-Valued Attributes (`{N}`)**: `olcAccess` and `olcDatabase` use `{0}`, `{1}`, `{2}` prefixes to enforce deterministic evaluation order. When adding a new rule via `ldapmodify`, you can target a specific slot (e.g., `olcAccess: {0}...` inserts at index 0 and shifts existing rules down).

#### Semantic-Level Evaluation of `olcAccess` (`man 5 slapd.access`)
```text
olcAccess: {<n>}to <what>
  [ by <who> [<accesslevel>] [<control>] ]+
```
- **Scope & Precedence**: Rules on `olcDatabase={1}mdb,cn=config` apply to that database; if none match, `cn=config` global `olcAccess` rules are checked.
- **Top-Down First-Match-Wins**:
  1. `slapd` evaluates `{0}`, `{1}`, `{2}` in numerical order. The first `to <what>` clause matching the target entry/attribute is selected.
  2. Within that rule, `slapd` evaluates `by <who>` clauses top-to-bottom. The **first matching `by` clause wins** and stops evaluation (unless `<control>` is `continue` or `break`).
  3. **Implicit final rule**: Every `to` block ends with an implicit `by * none`, and every ACL list ends with an implicit `to * by * none` (default-deny).
- **Cumulative Access Levels**:
  `none` < `disclose` < `auth` < `compare` < `search` < `read` < `write` < `manage`
  *(Each level grants all permissions below it: `read` includes `search`, `compare`, `auth`, `disclose`.)*
- **Annotated Production Example**:
  ```ldif
  olcAccess: {0}to attrs=userPassword,shadowLastChange
    by self write
    by anonymous auth
    by dn.exact="uid=sssd-bind,ou=services,dc=example,dc=org" none
    by * none
  olcAccess: {1}to *
    by dn.exact="gidNumber=0+uidNumber=0,cn=peercred,cn=external,cn=auth" manage
    by users read
    by * none
  ```
  - Why `by anonymous auth` in `{0}`? During a Simple Bind, the client is **anonymous** until `userPassword` is verified. Without `by anonymous auth`, every user login fails with `Invalid credentials (49)`!
  - Why `by self write` before `by * none`? Users can change their own password, but cannot read anyone else's `userPassword` hash.

### 8.3 Validation & Runtime Reload Behavior
- **Validation**: `slaptest -u -F /etc/ldap/slapd.d` checks LDIF syntax, CRC32s, schema, and database config without opening sockets.
- **Runtime Behavior**: `ldapmodify` against `cn=config` is **atomic and fail-closed**: invalid ACL syntax or missing cert files return LDAP error `80` (`Other`) or `65` and leave the running daemon untouched.

---

## 9. Installation and Implementation

### 9.1 Debian/Ubuntu vs. RHEL-Family Comparison
| Aspect | Debian / Ubuntu | RHEL 8/9 / Rocky / Alma |
| :--- | :--- | :--- |
| Server Package | `slapd` | `openldap-servers` (EPEL or Symas OpenLDAP repo) |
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

# 2. Configure base suffix & admin password (e.g., dc=example,dc=org, backend MDB)
sudo dpkg-reconfigure slapd

# 3. Verify LDAPI local root access & running databases
sudo ldapsearch -Y EXTERNAL -H ldapi:/// -b cn=config -LLL "(olcDatabase=*)" dn olcSuffix
```

#### Configuring TLS (LDAPS + StartTLS)
Place your CA, server certificate, and private key in `/etc/ldap/certs/`, owned by `openldap:openldap` with `0640` on `ldap.key` (readable by `slapd`, unreadable by world):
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
Apply with `sudo ldapmodify -Y EXTERNAL -H ldapi:/// -f tls.ldif`, enable `ldaps:///` in `/etc/default/slapd` (`SLAPD_SERVICES="ldap:/// ldaps:/// ldapi:///"`), and run `sudo systemctl restart slapd`.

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

1. **Service & Socket Check**: Confirm `slapd` is listening on `389`, `636`, and `ldapi`:
   ```bash
   systemctl status slapd
   ss -tlnp | grep -E '389|636'
   ss -xl | grep ldapi
   ```
2. **Configuration Integrity**:
   ```bash
   sudo slaptest -u -F /etc/ldap/slapd.d
   ```
3. **TLS & StartTLS Probe**: Verify certificate chain and SAN hostname match:
   ```bash
   openssl s_client -connect ldap1.example.org:636 -CAfile /etc/ldap/certs/ca.crt </dev/null
   ldapsearch -ZZ -H ldap://ldap1.example.org -x -b dc=example,dc=org -s base "(objectClass=*)"
   ```
4. **Overlay Verification (`memberOf`)**: Confirm reverse group membership is populated:
   ```bash
   ldapsearch -H ldaps://ldap1.example.org -x -b uid=alice,ou=people,dc=example,dc=org memberOf
   ```
5. **Replication Sync Check (`contextCSN` parity)**: Both provider and consumer must report identical `contextCSN` timestamps:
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
1. **Define symptom**: Record the exact command, client host, target URI, and LDAP result code.
2. **Verify OS service & sockets**: `systemctl status slapd`, `ss -tlnp | grep slapd`, `ss -xl | grep ldapi`.
3. **Verify DNS & NTP**: `dig +short ldap1.example.org`, `chronyc tracking` (clock skew breaks `syncrepl` and Kerberos).
4. **Test raw TCP & TLS**: `nc -vz ldap1.example.org 636`, `openssl s_client -connect ldap1.example.org:636 -CAfile ...`.
5. **Test RootDSE anonymous**: `ldapsearch -H ldaps://ldap1.example.org -x -b "" -s base +`.
6. **Test Bind isolation**: Separate bind authentication (`ldapwhoami -x -H ldaps://... -D "..." -W`) from search authorization.
7. **Inspect `slapd` debug logs**: Set `olcLogLevel: stats` (`256`), `acl` (`128`), or `sync` (`16384`) and watch `journalctl -u slapd -f`.
8. **Inspect `cn=config` ACLs & schemas**: `sudo slapcat -n 0 | grep -A 10 olcAccess`.
9. **Check filesystem permissions & AppArmor/SELinux**: `ls -la /var/lib/ldap /etc/ldap/certs`, `aa-status` / `ausearch -m avc`.
10. **Verify client stack (SSSD)**: `sssctl domain-status example.org`, `sss_cache -E` (clear stale cache), `/var/log/sssd/sssd_example.org.log`.

### 11.2 Common Failure Modes
| Symptom / Error | Root Cause | Resolution |
| :--- | :--- | :--- |
| `Can't contact LDAP server (-1)` over `ldaps://` | Untrusted CA, expired cert, or SAN hostname mismatch | Set `TLS_CACERT` in `ldap.conf`; verify SAN matches URI hostname |
| `Invalid credentials (49)` | Wrong password, wrong Bind DN, or `userPassword` ACL lacks `by anonymous auth` | Check `olcAccess` rule `{0}` for `auth` permission |
| `Insufficient access (50)` | Missing `write` or `read` ACL for the bound identity | Inspect `olcAccess` ordering; remember first-match-wins |
| `Object class violation (65)` | Missing `MUST` attribute or mixing two `STRUCTURAL` classes | Check schema (`cn=Subschema`); use `AUXILIARY` classes |
| Consumer `syncrepl` out of sync | Clock skew, wrong repl credentials, or `olcServerID` collision | Sync NTP, verify `contextCSN` on both, check `journalctl -u slapd` |
| `slapd` fails to start after `slapadd` | `slapadd` was run as `root`, leaving `.mdb` files owned by `root:root` | `chown -R openldap:openldap /var/lib/ldap` (or `ldap:ldap` on RHEL) |

---

## 12. Security

1. **Enforce Transport Encryption (`olcSecurity`)**: Set `olcSecurity: ssf=128` (or `simple_bind=128`) on `olcDatabase={1}mdb,cn=config` so `slapd` rejects cleartext Simple Binds over unencrypted `ldap://`.
2. **Least-Privilege `olcAccess`**: Never grant `by * read` on `userPassword` or sensitive PII. Restrict `olcRootDN` management to `ldapi:///` `EXTERNAL` where possible.
3. **Dedicated Bind Accounts**: Create low-privilege service accounts (`uid=postfix-bind`, `uid=sssd-bind`) with read-only ACLs scoped to required subtrees and attributes.
4. **Password Hashing**: Avoid `{CLEARTEXT}` or unsalted `{MD5}`/`{SHA}`. Use `{SSHA}` or load `pw-sha2` (`{SSHA512}`) / `pw-argon2` (`{ARGON2}`).
5. **Private Key Protection**: TLS private keys (`0640`, `root:openldap`) and AppArmor/SELinux confinement prevent credential exfiltration.

---

## 13. Advanced Engineering

### 13.1 High Availability: Multi-Provider `syncrepl` (N-Way Multi-Master)
- Assign unique `olcServerID` values (`1 ldaps://ldap1.example.org`, `2 ldaps://ldap2.example.org`).
- Load `syncprov` on both nodes and configure bidirectional `olcSyncrepl` + `olcMirrorMode: TRUE`.
- Place **HAProxy** (TCP mode with LDAP health checks) or **DNS SRV** records in front of consumers; direct writes to a single active provider whenever possible to avoid `entryCSN` split-brain conflicts.

### 13.2 Indexing & LMDB Tuning
- Unindexed search filters force a full sequential scan of `id2entry`. Add indexes to `olcDbIndex`:
  ```ldif
  olcDbIndex: objectClass eq
  olcDbIndex: uid,mail,cn eq,pres,sub
  olcDbIndex: member,memberOf eq
  olcDbIndex: entryUUID,entryCSN eq
  ```
  Run `slapindex` (offline, as `openldap`) after adding new indexes to existing data.
- Set `olcDbMaxSize` comfortably above projected data size (e.g., `4294967296` for 4 GiB) and `olcDbCheckpoint: 1024 5` for write durability.

### 13.3 Backup & Disaster Recovery
- Always back up **both** `cn=config` (`slapcat -n 0 -l config.ldif`) and the user DIT (`slapcat -n 1 -l data.ldif`).
- **Restore**: Stop `slapd`, clear `/var/lib/ldap/*`, run `sudo -u openldap slapadd -n 1 -l data.ldif`, and start `slapd`.

---

## 14. Practical Laboratories

### Lab F5.1: Hardened OpenLDAP with TLS, `memberOf`, `syncrepl`, and Fault Injection
1. **Learning Objective**: Deploy a two-node replicated OpenLDAP directory with TLS, `memberOf`/`refint`, and SSSD client integration, then diagnose injected ACL, TLS, and replication faults.
2. **Required Knowledge**: F5 Sections 1–13, D1 (X.509 PKI).
3. **Required Environment**: 3 Linux VMs or containers (`ldap1`, `ldap2`, `client1`) on Debian 12 or Rocky 9.
4. **Topology**:
   ```text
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
