# Lab 07: OpenLDAP (`cn=config`), Directory DIT, StartTLS/LDAPS, and SSSD/PAM Authentication

## 1. Objective

Design, deploy, and harden a centralized identity directory using OpenLDAP (`slapd`) with dynamic `cn=config` (`OLC`), a hierarchical Directory Information Tree (DIT), `memberOf` and `refint` overlays, and StartTLS/LDAPS transport encryption. Integrate a Linux client host using SSSD (`sssd-ldap`), NSS (`nsswitch.conf`), and PAM (`pam_sss.so`, `pam_mkhomedir.so`) so directory users can authenticate via SSH and `su` with automatic home directory creation and group-based access control. Finally, inject and systematically diagnose LDAP ACL, schema, and TLS trust failures.

---

## 2. Required Knowledge

- **Linux Fundamentals & Identity**: POSIX UID/GID, `/etc/passwd`, `/etc/group`, `/etc/nsswitch.conf`, PAM stack ordering (`auth`, `account`, `password`, `session`).
- **X.509 & TLS**: Private keys, Certificate Signing Requests (CSRs), internal CA signing, Subject Alternative Names (SANs), and trust store verification.
- **Directory Services Theory**: X.500/LDAPv3 data model (RFC 4510–4519), Distinguished Names (DNs), Relative Distinguished Names (RDNs), objectClasses (`structural`, `auxiliary`), attributes, LDIF syntax, and Access Control Lists (ACLs).
- **Networking**: TCP ports `389` (LDAP + StartTLS) and `636` (LDAPS), DNS forward/reverse resolution.

---

## 3. Prerequisites

- Functional internal DNS resolving `sea.lab` (or `/etc/hosts` entries if running standalone).
- Internal Root/Intermediate CA certificate (`ca.crt`) and signed server keypair (`ldap01.sea.lab.crt`, `ldap01.sea.lab.key`) with SAN `DNS:ldap01.sea.lab` and `IP:10.20.10.20`.
- Root or `sudo` privileges on both lab virtual machines.

---

## 4. Environment

| Component | Specification |
| :--- | :--- |
| **Virtualization** | KVM/QEMU + libvirt (or VirtualBox/Vagrant) |
| **Primary OS (Server)** | Debian 12 (Bookworm) or Ubuntu 24.04 LTS — `slapd` 2.5+ |
| **Primary OS (Client)** | Debian 12 / Ubuntu 24.04 LTS (RHEL 9 / Rocky 9 notes provided) |
| **Compute** | 2 vCPU, 2 GB RAM per VM |
| **Domain** | `sea.lab` (`dc=sea,dc=lab`) |

> [!NOTE]
> **Distribution Differences**: Debian/Ubuntu packages OpenLDAP as `slapd` with `ldap-utils`, storing `cn=config` in `/etc/ldap/slapd.d` and data in `/var/lib/ldap` under user `openldap`. RHEL/Rocky 9 removed `openldap-servers` from base repositories (available via EPEL/Symas), uses `/etc/openldap/slapd.d` under user `ldap`, and configures SSSD via `authselect select sssd with-mkhomedir`.

---

## 5. Network Topology

```mermaid
flowchart LR
    subgraph Client_Net["Management / Client Subnet (10.20.20.0/24)"]
        CLI["app01.sea.lab<br/>10.20.20.10<br/>SSSD + NSS + PAM"]
    end

    subgraph Core_Net["Identity / Core Subnet (10.20.10.0/24)"]
        RTR["gw01.sea.lab<br/>10.20.10.1 / 10.20.20.1"]
        LDAP["ldap01.sea.lab<br/>10.20.10.20<br/>slapd :389 (StartTLS) / :636 (LDAPS)"]
        DNS["dns01.sea.lab<br/>10.20.10.10<br/>Bind9 / Unbound"]
    end

    CLI <-->|"TCP/389 StartTLS, TCP/636 LDAPS"| RTR
    RTR <--> LDAP
    CLI -.->|"UDP/53 DNS"| DNS
    LDAP -.->|"UDP/53 DNS"| DNS
```

```text
+-------------------+          +-------------------+          +-------------------+
|  app01.sea.lab    |          |   gw01.sea.lab    |          |  ldap01.sea.lab   |
|  10.20.20.10/24   +--------->+ .20.1   |   .10.1 +--------->+  10.20.10.20/24   |
|  SSSD / PAM / NSS |  TCP 389 |  Router / Firewall|  TCP 636 |  slapd (cn=config)|
+-------------------+          +-------------------+          +-------------------+
```

---

## 6. IP Addressing & Naming Plan

| Hostname (FQDN) | IPv4 Address | Prefix | Gateway | Role |
| :--- | :--- | :--- | :--- | :--- |
| `ldap01.sea.lab` | `10.20.10.20` | `/24` | `10.20.10.1` | OpenLDAP Directory Server |
| `app01.sea.lab` | `10.20.20.10` | `/24` | `10.20.20.1` | Linux SSSD/PAM Client |
| `dns01.sea.lab` | `10.20.10.10` | `/24` | `10.20.10.1` | Authoritative DNS (`sea.lab`) |

---

## 7. Initial System State

- Both VMs have network connectivity, synchronized clocks (`chronyd` or `systemd-timesyncd`), and `/etc/hosts` or DNS resolution for `ldap01.sea.lab` and `app01.sea.lab`.
- On `ldap01.sea.lab`, `/etc/ssl/sea-ca/ca.crt`, `/etc/ldap/tls/ldap01.sea.lab.crt`, and `/etc/ldap/tls/ldap01.sea.lab.key` are staged (or generated during Task 1).
- No directory users exist in `/etc/passwd` on `app01.sea.lab` (specifically, `alice` and `bob` must **not** be local users).

---

## 8. Implementation Tasks

### Task 1: Install OpenLDAP (`slapd`) and Stage TLS Material on `ldap01.sea.lab`

1. Install packages non-interactively and set the base suffix `dc=sea,dc=lab`:
   ```bash
   sudo apt-get update
   sudo DEBIAN_FRONTEND=noninteractive apt-get install -y slapd ldap-utils
   sudo dpkg-reconfigure -f noninteractive slapd || true
   ```
   *(If `slapd` defaulted to a different domain, reconfigure interactively with `sudo dpkg-reconfigure slapd`, setting DNS domain `sea.lab`, organization `SEA Lab`, database backend `MDB`, and an admin password.)*

2. Ensure TLS certificates have strict ownership so `openldap` can read the private key without exposing it to world-read:
   ```bash
   sudo mkdir -p /etc/ldap/tls
   # Assuming ca.crt, ldap01.sea.lab.crt, ldap01.sea.lab.key are copied to /etc/ldap/tls/
   sudo chown -R root:openldap /etc/ldap/tls
   sudo chmod 0750 /etc/ldap/tls
   sudo chmod 0640 /etc/ldap/tls/ldap01.sea.lab.key
   sudo chmod 0644 /etc/ldap/tls/ldap01.sea.lab.crt /etc/ldap/tls/ca.crt
   ```

3. Configure `cn=config` for TLS and enable `ldaps:///` alongside `ldap:///`:
   Create `tls-config.ldif`:
   ```ldif
   dn: cn=config
   changetype: modify
   replace: olcTLSCACertificateFile
   olcTLSCACertificateFile: /etc/ldap/tls/ca.crt
   -
   replace: olcTLSCertificateFile
   olcTLSCertificateFile: /etc/ldap/tls/ldap01.sea.lab.crt
   -
   replace: olcTLSCertificateKeyFile
   olcTLSCertificateKeyFile: /etc/ldap/tls/ldap01.sea.lab.key
   -
   replace: olcTLSProtocolMin
   olcTLSProtocolMin: 3.3
   ```
   Apply via `LDAPI` (`EXTERNAL` SASL auth as root):
   ```bash
   sudo ldapmodify -Y EXTERNAL -H ldapi:/// -f tls-config.ldif
   ```
   Update `/etc/default/slapd` so `SLAPD_SERVICES="ldap:/// ldapi:/// ldaps:///"` and restart `slapd`:
   ```bash
   sudo sed -i 's|^SLAPD_SERVICES=.*|SLAPD_SERVICES="ldap:/// ldapi:/// ldaps:///"|' /etc/default/slapd
   sudo systemctl restart slapd
   ```

### Task 2: Enable `memberOf` and `refint` Overlays

Reverse group membership (`memberOf`) allows SSSD and applications to query a user's groups directly from the user entry, while `refint` prevents dangling member DNs when a user is deleted or renamed.

1. Inspect currently loaded modules:
   ```bash
   sudo ldapsearch -Y EXTERNAL -H ldapi:/// -b cn=config "(objectClass=olcModuleList)"
   ```
2. Create `overlays.ldif` (adjust `cn=module{0}` if another module list exists):
   ```ldif
   dn: cn=module{0},cn=config
   changetype: modify
   add: olcModuleLoad
   olcModuleLoad: memberof
   olcModuleLoad: refint

   dn: olcOverlay=memberof,olcDatabase={1}mdb,cn=config
   objectClass: olcOverlayConfig
   objectClass: olcMemberOf
   olcOverlay: memberof
   olcMemberOfDangling: ignore
   olcMemberOfRefInt: TRUE
   olcMemberOfGroupOC: groupOfNames
   olcMemberOfMemberAD: member
   olcMemberOfMemberOfAD: memberOf

   dn: olcOverlay=refint,olcDatabase={1}mdb,cn=config
   objectClass: olcOverlayConfig
   objectClass: olcRefintConfig
   olcOverlay: refint
   olcRefintAttribute: memberof member manager owner
   ```
   Apply:
   ```bash
   sudo ldapmodify -Y EXTERNAL -H ldapi:/// -f overlays.ldif
   ```

### Task 3: Enforce Secure ACLs on `olcDatabase={1}mdb,cn=config`

Ensure `userPassword` is never readable anonymously, users can update their own passwords, and a dedicated SSSD bind account (`cn=sssd-bind,ou=ServiceAccounts,dc=sea,dc=lab`) can read directory attributes (excluding `userPassword`).

Create `acls.ldif`:
```ldif
dn: olcDatabase={1}mdb,cn=config
changetype: modify
replace: olcAccess
olcAccess: {0}to attrs=userPassword,shadowLastChange
  by self write
  by dn="cn=admin,dc=sea,dc=lab" write
  by anonymous auth
  by * none
olcAccess: {1}to dn.base=""
  by * read
olcAccess: {2}to *
  by dn="cn=admin,dc=sea,dc=lab" write
  by dn="cn=sssd-bind,ou=ServiceAccounts,dc=sea,dc=lab" read
  by self read
  by users read
  by * none
```
Apply:
```bash
sudo ldapmodify -Y EXTERNAL -H ldapi:/// -f acls.ldif
```

### Task 4: Populate the Directory Information Tree (DIT)

Create `dit-base.ldif` containing OUs, the SSSD bind account, POSIX users (`inetOrgPerson` + `posixAccount` + `shadowAccount`), and `groupOfNames` + `posixGroup` (or RFC2307bis-compatible groups; note that standard Debian `nis.schema` defines `posixGroup` as `STRUCTURAL`, which conflicts with `groupOfNames` unless `rfc2307bis` schema is loaded—therefore use `posixGroup` for POSIX GIDs and `groupOfNames` under `ou=Roles` for `memberOf`, OR use `gidNumber` on users + `groupOfNames` with `memberOf`).

Create `dit-base.ldif`:
```ldif
dn: ou=People,dc=sea,dc=lab
objectClass: organizationalUnit
ou: People

dn: ou=Groups,dc=sea,dc=lab
objectClass: organizationalUnit
ou: Groups

dn: ou=Roles,dc=sea,dc=lab
objectClass: organizationalUnit
ou: Roles

dn: ou=ServiceAccounts,dc=sea,dc=lab
objectClass: organizationalUnit
ou: ServiceAccounts

dn: cn=sssd-bind,ou=ServiceAccounts,dc=sea,dc=lab
objectClass: simpleSecurityObject
objectClass: organizationalRole
cn: sssd-bind
userPassword: {SSHA}REPLACE_WITH_SLAPPASSWD_HASH
description: Read-only bind account for SSSD clients

dn: cn=devs,ou=Groups,dc=sea,dc=lab
objectClass: posixGroup
cn: devs
gidNumber: 10000

dn: uid=alice,ou=People,dc=sea,dc=lab
objectClass: inetOrgPerson
objectClass: posixAccount
objectClass: shadowAccount
cn: Alice Engineer
sn: Engineer
givenName: Alice
uid: alice
uidNumber: 10001
gidNumber: 10000
homeDirectory: /home/alice
loginShell: /bin/bash
mail: alice@sea.lab
userPassword: {SSHA}REPLACE_WITH_SLAPPASSWD_HASH

dn: uid=bob,ou=People,dc=sea,dc=lab
objectClass: inetOrgPerson
objectClass: posixAccount
objectClass: shadowAccount
cn: Bob Operator
sn: Operator
givenName: Bob
uid: bob
uidNumber: 10002
gidNumber: 10000
homeDirectory: /home/bob
loginShell: /bin/bash
mail: bob@sea.lab
userPassword: {SSHA}REPLACE_WITH_SLAPPASSWD_HASH

dn: cn=ssh-allowed,ou=Roles,dc=sea,dc=lab
objectClass: groupOfNames
cn: ssh-allowed
member: uid=alice,ou=People,dc=sea,dc=lab
```
Generate `{SSHA}` hashes using `slappasswd`, replace the placeholders, and load the LDIF over StartTLS:
```bash
ldapadd -ZZ -H ldap://ldap01.sea.lab -D "cn=admin,dc=sea,dc=lab" -W -f dit-base.ldif
```

### Task 5: Configure SSSD, NSS, and PAM on `app01.sea.lab`

1. Install SSSD and LDAP client utilities:
   ```bash
   sudo apt-get update
   sudo apt-get install -y sssd sssd-ldap libnss-sss libpam-sss ldap-utils
   ```
2. Install the internal CA certificate into the system trust store:
   ```bash
   sudo cp ca.crt /usr/local/share/ca-certificates/sea-ca.crt
   sudo update-ca-certificates
   ```
   *(RHEL/Rocky: copy to `/etc/pki/ca-trust/source/anchors/sea-ca.crt` and run `sudo update-ca-trust`.)*

3. Create `/etc/sssd/sssd.conf` with strict `0600` permissions (SSSD refuses to start if world/group-readable):
   ```ini
   [sssd]
   config_file_version = 2
   services = nss, pam
   domains = sea.lab

   [nss]
   filter_groups = root
   filter_users = root

   [pam]

   [domain/sea.lab]
   id_provider = ldap
   auth_provider = ldap
   chpass_provider = ldap
   access_provider = ldap

   ldap_uri = ldaps://ldap01.sea.lab:636
   ldap_search_base = dc=sea,dc=lab
   ldap_user_search_base = ou=People,dc=sea,dc=lab
   ldap_group_search_base = ou=Groups,dc=sea,dc=lab

   ldap_default_bind_dn = cn=sssd-bind,ou=ServiceAccounts,dc=sea,dc=lab
   ldap_default_authtok_type = password
   ldap_default_authtok = SSSD_BIND_PLAINTEXT_PASSWORD

   ldap_id_use_start_tls = false
   ldap_tls_reqcert = demand
   ldap_tls_cacert = /etc/ssl/certs/ca-certificates.crt

   ldap_access_filter = (memberOf=cn=ssh-allowed,ou=Roles,dc=sea,dc=lab)
   cache_credentials = true
   enumerate = false
   ```
   Set permissions and enable `pam_mkhomedir`:
   ```bash
   sudo chmod 0600 /etc/sssd/sssd.conf
   sudo chown root:root /etc/sssd/sssd.conf
   sudo pam-auth-update --enable mkhomedir
   sudo systemctl enable --now sssd
   ```

---

## 9. Expected Behavior

- `slapd` listens on `0.0.0.0:389` (StartTLS) and `0.0.0.0:636` (LDAPS).
- Anonymous `ldapsearch` cannot read `userPassword` or user entries under `ou=People,dc=sea,dc=lab`.
- Querying `uid=alice,ou=People,dc=sea,dc=lab` returns the operational attribute `memberOf: cn=ssh-allowed,ou=Roles,dc=sea,dc=lab`.
- On `app01.sea.lab`, `getent passwd alice` and `id alice` resolve via SSSD without any local `/etc/passwd` entry.
- `alice` can SSH into `app01.sea.lab` and `/home/alice` is automatically created on first login; `bob` is denied by `ldap_access_filter` because `bob` is not in `cn=ssh-allowed,ou=Roles,dc=sea,dc=lab`.

---

## 10. Verification Procedure

Run these checks from `app01.sea.lab`:

1. **Verify TLS certificate & StartTLS / LDAPS**:
   ```bash
   openssl s_client -connect ldap01.sea.lab:636 -CAfile /etc/ssl/certs/ca-certificates.crt </dev/null | grep -E "Verify return code|subject="
   # Expected: Verify return code: 0 (ok)
   ```
2. **Verify `memberOf` operational attribute**:
   ```bash
   ldapsearch -H ldaps://ldap01.sea.lab -D "cn=sssd-bind,ou=ServiceAccounts,dc=sea,dc=lab" -W \
     -b "uid=alice,ou=People,dc=sea,dc=lab" "(objectClass=*)" uid memberOf
   ```
   Expected output includes:
   ```text
   uid: alice
   memberOf: cn=ssh-allowed,ou=Roles,dc=sea,dc=lab
   ```
3. **Verify NSS resolution via SSSD**:
   ```bash
   getent passwd alice
   # Expected: alice:*:10001:10000:Alice Engineer:/home/alice:/bin/bash
   id alice
   # Expected: uid=10001(alice) gid=10000(devs) groups=10000(devs)
   ```
4. **Verify PAM authentication & access control**:
   ```bash
   ssh alice@app01.sea.lab 'pwd && ls -ld /home/alice'
   # Expected: /home/alice created automatically
   ssh bob@app01.sea.lab
   # Expected: Connection closed / Permission denied (PAM account phase failure)
   ```

---

## 11. Deliberate Failure Scenarios

### Failure 1: Restrictive ACL Blocking SSSD Read Access
- **Injection**: On `ldap01.sea.lab`, modify `olcAccess: {2}` on `olcDatabase={1}mdb,cn=config` to remove `by dn="cn=sssd-bind,ou=ServiceAccounts,dc=sea,dc=lab" read`, leaving only `by self read by * none`.
- **Symptom**: `getent passwd alice` returns nothing (after `sss_cache -E`), and `ssh alice@app01.sea.lab` fails with `Invalid user alice` in `/var/log/auth.log`.
- **Diagnostic Workflow**:
  1. Clear SSSD cache: `sudo sss_cache -E` and test `getent passwd alice`.
  2. Enable `debug_level = 6` in `[domain/sea.lab]` in `/etc/sssd/sssd.conf`, restart `sssd`, and inspect `/var/log/sssd/sssd_sea.lab.log` (reveals `0 entries found` for search base).
  3. Test the exact bind DN manually with `ldapsearch -H ldaps://ldap01.sea.lab -D "cn=sssd-bind,..." -W -b "ou=People,dc=sea,dc=lab"` — returns empty result (`result: 0 Success`, `numEntries: 0`).
  4. Inspect `olcAccess` on `ldap01.sea.lab` (`slapcat -n 0 | grep -A10 olcAccess`) and restore the `sssd-bind` read rule.

### Failure 2: Schema Violation (`structuralObjectClass` Conflict)
- **Injection**: Attempt to add a group entry combining both `objectClass: groupOfNames` and `objectClass: posixGroup` when using standard `nis.schema`.
- **Symptom**: `ldapadd` fails with `ldap_add: Object class violation (65) additional info: invalid structural object class chain (groupOfNames/posixGroup)`.
- **Diagnostic Workflow**:
  1. Read the LDAP result code `65 (Object class violation)` and `additional info`.
  2. Query `cn=subschema` (`ldapsearch -x -s base -b cn=subschema objectClasses`) to confirm both `groupOfNames` and `posixGroup` are defined as `STRUCTURAL`.
  3. Separate POSIX groups (`ou=Groups`) from `groupOfNames` role groups (`ou=Roles`), or load `rfc2307bis` schema where `posixGroup` is `AUXILIARY`.

### Failure 3: Untrusted CA / Hostname SAN Mismatch
- **Injection**: Change `ldap_uri = ldaps://10.20.10.20:636` when the certificate lacks an IP SAN, or remove `sea-ca.crt` and run `update-ca-certificates`.
- **Symptom**: SSSD enters offline mode (`Backend is currently offline`), `id alice` fails, and `/var/log/sssd/sssd_sea.lab.log` logs `TLS: hostname does not match CN in peer certificate` or `self-signed certificate in certificate chain`.
- **Diagnostic Workflow**:
  1. Test directly with `LDAPTLS_CACERT=/etc/ssl/certs/ca-certificates.crt ldapwhoami -H ldaps://10.20.10.20:636 -d 1`.
  2. Inspect certificate SANs via `openssl s_client -connect 10.20.10.20:636 </dev/null 2>/dev/null | openssl x509 -noout -text | grep -A1 "Subject Alternative Name"`.
  3. Restore FQDN in `ldap_uri` or re-add the CA certificate.

---

## 12. Troubleshooting

Follow the layered diagnostic order:
1. **Network & DNS**: `getent hosts ldap01.sea.lab`, `nc -zv ldap01.sea.lab 636`.
2. **TLS Handshake**: `openssl s_client -connect ldap01.sea.lab:636 -CAfile /etc/ssl/certs/ca-certificates.crt`.
3. **LDAP Bind & Search**: `ldapsearch -H ldaps://ldap01.sea.lab -D "cn=sssd-bind,..." -W -b "ou=People,dc=sea,dc=lab" "(uid=alice)"`.
4. **SSSD Daemon & Cache**: `sudo sssctl domain-status sea.lab`, `sudo sssctl user-checks alice`, inspect `/var/log/sssd/sssd_sea.lab.log`.
5. **NSS & PAM**: Verify `passwd: files systemd sss` in `/etc/nsswitch.conf` and `pam_sss.so` in `/etc/pam.d/common-auth` / `common-account`.

---

## 13. Cleanup and Reset

- **On `app01.sea.lab`**:
  ```bash
  sudo systemctl stop sssd
  sudo rm -rf /var/lib/sss/db/* /etc/sssd/sssd.conf /home/alice
  ```
- **On `ldap01.sea.lab`**:
  ```bash
  sudo systemctl stop slapd
  sudo apt-get purge -y slapd ldap-utils
  sudo rm -rf /etc/ldap/slapd.d /var/lib/ldap /etc/ldap/tls
  ```

---

## 14. Extension Challenges

1. **Multi-Provider Replication (`syncrepl`)**: Deploy `ldap02.sea.lab` (`10.20.10.21`) with `olcSyncRepl` in `refreshAndPersist` mode and configure SSSD `ldap_uri = ldaps://ldap01.sea.lab, ldaps://ldap02.sea.lab` for failover.
2. **Password Policy Overlay (`ppolicy`)**: Enable `ppolicy` in `cn=config` to enforce minimum password length, history, and account lockout after 5 failed binds.
3. **SSH Public Key Storage**: Add the `openssh-lpk` schema (`ldapPublicKey`) so OpenSSH retrieves `sshPublicKey` via `AuthorizedKeysCommand /usr/bin/sss_ssh_authorizedkeys`.
