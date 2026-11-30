# F5: Directory Services, LDAP, OpenLDAP, and Enterprise Identity

**Domain:** F — Identity, Mail, and Web Infrastructure  
**Status:** Complete  
**Prerequisites:** Linux architecture, DNS resolution, systemd service management, TLS/PKI foundations.

---

## 1. The Engineering Challenge: Centralized Identity and Single Source of Truth

In an enterprise network comprising multiple application servers, mail gateways, VPN concentrators, and engineering workstations, managing user accounts locally in flat files (`/etc/passwd` and `/etc/shadow`) creates an unmanageable operational scaling failure.

When an organization operates 50 servers:
1. **$O(N \times M)$ Operational Overhead:** Creating, updating, or offboarding an employee requires modifying 50 individual `/etc/passwd` and `/etc/shadow` files. If an administrator misses even one host when an employee leaves, an active unauthorized account remains open.
2. **UID/GID Inconsistencies:** If user `boaz` is assigned UID `1001` on server A but UID `1003` on server B, shared Network File System (NFS) exports and backup archives become corrupted, as Linux file permissions are enforced strictly by numeric ID, not username strings.
3. **Password and Policy Fragmentation:** Passwords cannot be synchronized reliably, password complexity and rotation policies cannot be enforced uniformly, and audit logging cannot be centralized.

A general-purpose relational database (such as PostgreSQL or MySQL) is poorly suited for operating system authentication. Relational databases are optimized for complex transactional writes and arbitrary multi-table joins. Identity authentication workloads require the exact opposite: **a 1000:1 read-to-write ratio**, sub-millisecond lookups, a naturally hierarchical directory structure, and standard operating system integration protocols (NSS and PAM).

The **Lightweight Directory Access Protocol (LDAP)** and **OpenLDAP** solve this challenge:
- Identity is stored in a centralized, hierarchical **Directory Information Tree (DIT)**.
- Every entity (users, groups, systems) is governed by strict, standardized schemas.
- OpenLDAP (`slapd`) utilizes the high-performance memory-mapped **LMDB** (`back-mdb`) database engine.
- All servers authenticate directly against the central LDAP directory over encrypted connections.

Our operational mission in this lesson:
- Install and configure **OpenLDAP** (`slapd`) on Debian 12 at `10.0.1.10`.
- Configure the root naming context `dc=nusantara,dc=id` and administrative identity `cn=admin,dc=nusantara,dc=id` using OpenLDAP's dynamic runtime configuration engine (`cn=config`).
- Author and enforce robust Access Control Lists (ACLs) to securely protect password hashes while permitting authenticated self-service modifications.
- Import standard schemas (`cosine`, `nis`, `inetorgperson`).
- Author the baseline DIT hierarchy (`ou=people`, `ou=groups`) and provision an enterprise POSIX user (`boaz`).
- Test directory authentication using `ldapwhoami` and query attributes using `ldapsearch`.
- Break, diagnose, and fix real-world directory service failures.

---

## 2. Step 1: Install OpenLDAP and Management Utilities

Log in to the identity server `10.0.1.10` as an administrator:

```bash
sudo apt-get update && sudo apt-get install -y slapd ldap-utils
```

### Understand the command and packages

- `sudo`: Elevates execution privileges to root, required to install system daemons and modify `/etc/ldap`.
- `apt-get update`: Synchronizes local package index caches with Debian repositories.
- `apt-get install -y`: Installs designated packages automatically without prompting on stdin (`-y`).
- `slapd`: The Standalone LDAP Daemon. The core OpenLDAP server process that handles network requests, evaluates ACLs, and manages the LMDB database.
- `ldap-utils`: Essential command-line utilities for managing and querying LDAP directories:
  - `ldapsearch`: Queries the directory using LDAP filter syntax.
  - `ldapmodify`: Modifies, appends, or deletes attributes on existing entries.
  - `ldapadd`: Creates new entries in the directory.
  - `ldapwhoami`: Verifies authentication bind credentials.
  - `ldappasswd`: Sets or changes user passwords.

Verify that the `slapd` service is active:

```bash
systemctl is-active slapd
```

`is-active` queries systemd and prints `active` when the daemon is running, exiting with return code 0.

---

## 3. Step 2: Configure Database Settings and ACLs via cn=config (db-config.ldif)

Modern OpenLDAP does not use a static text configuration file like legacy `slapd.conf`. Instead, it stores its entire runtime configuration directly inside a specialized LDAP database known as **`cn=config`** (On-Line Configuration).

To change the configuration, you write an LDAP Data Interchange Format (**LDIF**) file and inject it into `cn=config`.

First, generate a secure SSHA password hash for the LDAP directory administrator (`cn=admin,dc=nusantara,dc=id`):

```bash
slappasswd -s "AdminSecret2026!"
```

- `slappasswd`: OpenLDAP utility to compute salted password hashes.
- `-s "AdminSecret2026!"`: Supplies the plaintext password to hash.
- Copy the output string, which will look like `{SSHA}5Fh8n2v9...`.

Create an LDIF file named `db-config.ldif`:

```bash
nano db-config.ldif
```

Put this exact configuration into the file:

```ldif
dn: olcDatabase={1}mdb,cn=config
changetype: modify
replace: olcSuffix
olcSuffix: dc=nusantara,dc=id
-
replace: olcRootDN
olcRootDN: cn=admin,dc=nusantara,dc=id
-
replace: olcRootPW
olcRootPW: {SSHA}5Fh8n2v9...
-
replace: olcAccess
olcAccess: {0}to attrs=userPassword
  by self write
  by anonymous auth
  by dn="cn=admin,dc=nusantara,dc=id" write
  by * none
olcAccess: {1}to attrs=shadowLastChange
  by self write
  by * read
olcAccess: {2}to *
  by dn="cn=admin,dc=nusantara,dc=id" write
  by * read
```

### Understand what you just configured line by line

**First: Target Entry and Operation**

```ldif
dn: olcDatabase={1}mdb,cn=config
changetype: modify
```

- `dn: olcDatabase={1}mdb,cn=config`: The Distinguished Name of OpenLDAP's primary user database in the `cn=config` tree. `{1}mdb` indicates the first user database using the LMDB backend.
- `changetype: modify`: Specifies that this LDIF mutates existing configuration attributes.

**Second: Suffix and Superuser Identity**

```ldif
replace: olcSuffix
olcSuffix: dc=nusantara,dc=id
-
replace: olcRootDN
olcRootDN: cn=admin,dc=nusantara,dc=id
-
replace: olcRootPW
olcRootPW: {SSHA}5Fh8n2v9...
-
```

- `replace: olcSuffix`: Instructs slapd to update the database's root naming context.
- `olcSuffix: dc=nusantara,dc=id`: Sets the base of our Directory Information Tree (DIT). All user and group entries will reside under this domain suffix.
- `replace: olcRootDN`: Sets the Distinguished Name of the directory superuser.
- `olcRootDN: cn=admin,dc=nusantara,dc=id`: The identity that bypasses all access controls for emergency administrative operations.
- `replace: olcRootPW`: Sets the administrative password hash.
- `-`: The mandatory LDIF separator character indicating the end of one attribute modification and the beginning of the next.

**Third: Access Control Lists (ACLs)**

```ldif
replace: olcAccess
olcAccess: {0}to attrs=userPassword
  by self write
  by anonymous auth
  by dn="cn=admin,dc=nusantara,dc=id" write
  by * none
```

- `olcAccess`: Defines authorization rules. OpenLDAP evaluates ACL rules using **first-match-wins** semantics.
- `{0}to attrs=userPassword`: Rule 0 targets the sensitive `userPassword` attribute containing credential hashes:
  - `by self write`: Authenticated users are permitted to update their own password.
  - `by anonymous auth`: Unauthenticated clients can present a password for verification during initial bind, but cannot read or dump the stored hash.
  - `by dn="cn=admin,dc=nusantara,dc=id" write`: The administrator has full write authority to reset any user password.
  - `by * none`: **Crucial security boundary.** All other queries (including searches by standard authenticated users) receive nothing. Stored password hashes are never exposed.

```ldif
olcAccess: {1}to attrs=shadowLastChange
  by self write
  by * read
olcAccess: {2}to *
  by dn="cn=admin,dc=nusantara,dc=id" write
  by * read
```

- `{1}to attrs=shadowLastChange`: Allows users to update their password timestamp upon changing credentials, while permitting services to read expiration dates.
- `{2}to *`: The default catch-all rule. Authorizes `cn=admin` to write all directory entries, while granting read access to all users and services for standard attributes (`cn`, `mail`, `uidNumber`, `loginShell`).

---

## 4. Step 3: Apply Database Configuration and Load Schemas

Apply the database configuration using the administrative SASL EXTERNAL mechanism over the local Unix domain socket:

```bash
sudo ldapmodify -Y EXTERNAL -H ldapi:/// -f db-config.ldif
```

### Understand the execution flags

- `ldapmodify`: Utility to modify LDAP entries.
- `-Y EXTERNAL`: Selects the SASL EXTERNAL authentication mechanism. OpenLDAP inspects the caller's Linux UID and GID over the local socket. Because we run with `sudo` (root, UID 0), OpenLDAP grants full root access to `cn=config` without prompting for a password.
- `-H ldapi:///`: Connects to OpenLDAP via the IPC Unix domain socket (`/run/slapd/ldapi`) rather than over TCP.
- `-f db-config.ldif`: The input file containing our modifications.

### Import Core Schemas

By default, OpenLDAP only includes basic core schemas. To store Linux users, groups, and email addresses, we must load three standard schemas:

```bash
sudo ldapadd -Y EXTERNAL -H ldapi:/// -f /etc/ldap/schema/cosine.ldif
sudo ldapadd -Y EXTERNAL -H ldapi:/// -f /etc/ldap/schema/nis.ldif
sudo ldapadd -Y EXTERNAL -H ldapi:/// -f /etc/ldap/schema/inetorgperson.ldif
```

- `cosine.ldif`: Defines attributes for network and organizational entities.
- `nis.ldif`: Defines RFC 2307 POSIX attributes (`uidNumber`, `gidNumber`, `homeDirectory`, `loginShell`, `gecos`).
- `inetorgperson.ldif`: Defines enterprise user attributes (`mail`, `displayName`, `telephoneNumber`).

---

## 5. Step 4: Author and Populate the Base Directory Information Tree (base.ldif)

Now we build the foundation of our DIT: the root domain entry and the primary Organizational Units (`ou=people` and `ou=groups`).

Create `base.ldif`:

```bash
nano base.ldif
```

Put this exact structure into the file:

```ldif
dn: dc=nusantara,dc=id
objectClass: top
objectClass: dcObject
objectClass: organization
o: Nusantara Enterprise
dc: nusantara

dn: ou=people,dc=nusantara,dc=id
objectClass: top
objectClass: organizationalUnit
ou: people

dn: ou=groups,dc=nusantara,dc=id
objectClass: top
objectClass: organizationalUnit
ou: groups
```

### Understand the base DIT entries line by line

- `dn: dc=nusantara,dc=id`: The top-level root node matching our `olcSuffix`.
- `objectClass: organization`: Structural object class requiring the organization name attribute `o: Nusantara Enterprise`.
- `objectClass: dcObject`: Allows using the domain component `dc: nusantara` as the RDN.
- `dn: ou=people,dc=nusantara,dc=id`: Container entry for all individual user accounts.
- `dn: ou=groups,dc=nusantara,dc=id`: Container entry for all POSIX and security group memberships.
- `objectClass: organizationalUnit`: Standard X.521 class for organizational subdivisions, requiring the naming attribute `ou`.

Import the base structure using simple password authentication as `cn=admin`:

```bash
ldapadd -x -D "cn=admin,dc=nusantara,dc=id" -W -H ldap://127.0.0.1 -f base.ldif
```

- `-x`: Uses simple (cleartext/password) bind authentication instead of SASL.
- `-D "cn=admin,dc=nusantara,dc=id"`: Specifies the administrative Bind DN.
- `-W`: Prompts interactively for the administrator password (`AdminSecret2026!`).
- `-H ldap://127.0.0.1`: Connects to slapd over the local IPv4 loopback socket (port 389).
- Expected output:
  ```
  adding new entry "dc=nusantara,dc=id"
  adding new entry "ou=people,dc=nusantara,dc=id"
  adding new entry "ou=groups,dc=nusantara,dc=id"
  ```

---

## 6. Step 5: Provision Enterprise User and Group (users.ldif)

Now provision an enterprise POSIX group (`sysadmins`) and a user account (`boaz`).

First, generate a password hash for the user:

```bash
slappasswd -s "UserPass2026!"
```

Create `users.ldif`:

```bash
nano users.ldif
```

Put this configuration into the file (replacing `userPassword` with your generated hash):

```ldif
dn: cn=sysadmins,ou=groups,dc=nusantara,dc=id
objectClass: top
objectClass: posixGroup
cn: sysadmins
gidNumber: 2001

dn: uid=boaz,ou=people,dc=nusantara,dc=id
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
objectClass: posixAccount
objectClass: shadowAccount
uid: boaz
cn: Boaz Nusantara
sn: Nusantara
mail: boaz@nusantara.id
uidNumber: 1001
gidNumber: 2001
homeDirectory: /home/boaz
loginShell: /bin/bash
userPassword: {SSHA}UserPassHash...
```

### Understand the user entry line by line

- `dn: uid=boaz,ou=people,dc=nusantara,dc=id`: The globally unique DN for this user entry.
- `objectClass: inetOrgPerson`: Structural class defining enterprise identity fields (`cn: Boaz Nusantara`, `sn: Nusantara`, `mail: boaz@nusantara.id`).
- `objectClass: posixAccount`: Auxiliary class adding Linux POSIX attributes:
  - `uidNumber: 1001`: Unique numeric user ID used by the Linux kernel.
  - `gidNumber: 2001`: Primary group ID mapping directly to `cn=sysadmins`.
  - `homeDirectory: /home/boaz`: User home directory path.
  - `loginShell: /bin/bash`: Default interactive login shell.
- `objectClass: shadowAccount`: Auxiliary class supporting Linux password aging and lockout tracking.

Import the user and group entries:

```bash
ldapadd -x -D "cn=admin,dc=nusantara,dc=id" -W -H ldap://127.0.0.1 -f users.ldif
```

---

## 7. Step 6: Query and Test Directory Authentication

### Test Bind Authentication with ldapwhoami

Verify that the provisioned user can authenticate successfully:

```bash
ldapwhoami -x -D "uid=boaz,ou=people,dc=nusantara,dc=id" -W -H ldap://127.0.0.1
```

- Enter password `UserPass2026!`.
- Expected output:
  ```
  dn:uid=boaz,ou=people,dc=nusantara,dc=id
  ```
- If authentication succeeds, `ldapwhoami` prints the bound DN and exits with return code 0.

### Query User Attributes with ldapsearch

Perform a search query filtering for the user `boaz`:

```bash
ldapsearch -x -H ldap://127.0.0.1 -b "dc=nusantara,dc=id" "(uid=boaz)" mail uidNumber gidNumber loginShell
```

### Understand the search parameters

- `ldapsearch`: Command-line directory query tool.
- `-b "dc=nusantara,dc=id"`: Specifies the search base. The search evaluates entries starting from this node downward.
- `"(uid=boaz)"`: The LDAP search filter.
- `mail uidNumber gidNumber loginShell`: The explicit list of attributes to return. If omitted, all non-operational attributes are returned.
- Expected output:
  ```
  # boaz, people, nusantara.id
  dn: uid=boaz,ou=people,dc=nusantara,dc=id
  mail: boaz@nusantara.id
  uidNumber: 1001
  gidNumber: 2001
  loginShell: /bin/bash
  ```

Notice that `userPassword` is **not** returned, proving our ACL rule `by * none` is actively protecting credentials!

---

## 8. Step 7: Break It, Diagnose It, Fix It

### Failure Scenario 1: Object Class Violation (Error Code 65) Due to Missing Mandatory Attributes

**The Injected Fault:**  
An administrator attempts to add a new user with `objectClass: posixAccount`, but forgets to include the mandatory `homeDirectory` attribute:

```ldif
dn: uid=alice,ou=people,dc=nusantara,dc=id
objectClass: top
objectClass: person
objectClass: inetOrgPerson
objectClass: posixAccount
uid: alice
cn: Alice Smith
sn: Smith
uidNumber: 1002
gidNumber: 2001
loginShell: /bin/bash
```

**The Observable Symptom:**  
The `ldapadd` command fails immediately:
```
ldap_add: Object class violation (65)
  additional info: attribute 'homeDirectory' must be provided for objectclass 'posixAccount'
```

**Diagnostic Procedure:**  
Inspect schema definitions to identify mandatory attributes (`MUST` rules):
- `posixAccount` strictly mandates: `cn`, `uid`, `uidNumber`, `gidNumber`, and `homeDirectory`.

**The Fix:**  
Add `homeDirectory: /home/alice` to the LDIF entry and re-run `ldapadd`.

---

### Failure Scenario 2: No Such Object (Error Code 32) Due to Missing Parent Container

**The Injected Fault:**  
An administrator attempts to add an entry under a nonexistent organizational unit:

```ldif
dn: uid=temp,ou=contractors,dc=nusantara,dc=id
objectClass: top
objectClass: person
uid: temp
cn: Temp User
sn: User
```

**The Observable Symptom:**  
```
ldap_add: No such object (32)
  matched DN: dc=nusantara,dc=id
```

**Diagnostic Procedure:**  
In LDAP's hierarchical tree structure, **an entry cannot exist without an immediate parent entry**. The output `matched DN: dc=nusantara,dc=id` indicates that `slapd` traced up the tree and found `dc=nusantara,dc=id`, but `ou=contractors` does not exist.

**The Fix:**  
Create the parent container `ou=contractors,dc=nusantara,dc=id` first, or place the user inside the existing `ou=people,dc=nusantara,dc=id` container.

---

### Failure Scenario 3: Anonymous Credential Leakage Due to Inverted ACL Order

**The Injected Fault:**  
An administrator adds `olcAccess: {0}to * by * read` at the top of the ACL list before the `to attrs=userPassword` rule.

**The Observable Symptom:**  
Running an anonymous search dumps hashed password strings to unauthenticated clients:

```bash
ldapsearch -x -H ldap://127.0.0.1 -b "dc=nusantara,dc=id" "(uid=boaz)" userPassword
```

Output:
```
userPassword:: e1NTSEF9NUZoOG4ydjkuLi4=
```

**Diagnostic Procedure:**  
OpenLDAP evaluates ACL rules sequentially from index `{0}` downward. Because the rule `to * by * read` matched first, slapd never reached the password protection rule.

**The Fix:**  
Restore the strict ACL ordering: `to attrs=userPassword` must always be rule `{0}`, followed by specific attribute rules, with `to *` as the final rule at the bottom.

---

## 9. Step 8: Practical Engineering Challenge

To prove mastery of OpenLDAP directory engineering:

1. **Provision a Second Enterprise Group and User:**
   - Group DN: `cn=developers,ou=groups,dc=nusantara,dc=id` with `gidNumber: 2002`.
   - User DN: `uid=citra,ou=people,dc=nusantara,dc=id`.
   - User attributes: `cn: Citra Nusantara`, `sn: Nusantara`, `mail: citra@nusantara.id`, `uidNumber: 1002`, `gidNumber: 2002`, `homeDirectory: /home/citra`, `loginShell: /bin/bash`.
2. **Verification Criteria:**
   - User authenticates successfully via `ldapwhoami -x -D "uid=citra,ou=people,dc=nusantara,dc=id" -W`.
   - `ldapsearch -x -b "ou=people,dc=nusantara,dc=id" "(mail=citra@nusantara.id)"` returns the complete entry with exit code 0.
   - Anonymous queries cannot read `citra`'s `userPassword` attribute.
