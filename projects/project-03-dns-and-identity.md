# Project 03: Centralized DNS and Identity

**Stage**: Stage 4 — Core Network & Infrastructure Services  
**Prerequisites**: `F1`, `F3`, `F4`, `F5`, Projects 01–02  
**Target Competency Levels**: Levels 3–4 (Multi-Service Trust Chains & Formal Config Auditing)

---

## 1. Requirements

### 1.1 Functional Requirements
- **FR-1 (Authoritative & Split-Horizon DNS — BIND9)**:
  - Deploy BIND9 (`named`) on `ns1.corp.example.internal` (`10.20.1.10` in `VLAN 10`).
  - Implement **split-horizon views**:
    - `internal` view: Serves full internal zone `corp.example.internal`, reverse PTR zones (`1.20.10.in-addr.arpa`, `0.20.10.in-addr.arpa`), and recursive resolution for internal subnets (`10.20.0.0/22`) with DNSSEC validation (`dnssec-validation auto`).
    - `external` view: Authoritative-only (`recursion no`) for public-facing DMZ records (`www.example.com`, `mail.example.com` pointing to WAN/DMZ IPs) with internal RFC1918 records hidden.
  - Delegate a subdomain `lab.corp.example.internal` via `NS` + glue `A` records to a secondary/lab nameserver (`ns-lab.lab.corp.example.internal`).
- **FR-2 (Two-Tier Internal PKI — OpenSSL)**:
  - Build an offline **Root CA** (`Example Root CA`, 4096-bit RSA or P-384 ECDSA, 10-year validity, `pathlen:1`).
  - Build an **Intermediate CA** (`Example Issuing CA`, signed by Root CA, 5-year validity, `pathlen:0`) with CRL Distribution Point (`CDP`) or OCSP URL extension.
  - Issue server certificates with `subjectAltName` (`SAN`) and `extendedKeyUsage = serverAuth` for `ldap.corp.example.internal`, `ns1.corp.example.internal`, and future web/mail hosts.
  - Distribute the Root CA certificate to the OS trust store on all managed nodes (`update-ca-certificates` on Debian/Ubuntu, `update-ca-trust` on RHEL).
- **FR-3 (Centralized Directory — OpenLDAP)**:
  - Deploy OpenLDAP (`slapd`) using `cn=config` (OLC) for suffix `dc=corp,dc=example,dc=internal`.
  - Enforce **LDAPS** (TCP/636) and **StartTLS** (TCP/389) using the Intermediate CA-signed certificate; reject unencrypted simple binds (`olcSecurity: ssf=128` or `tls=1`).
  - Populate `ou=People`, `ou=Groups`, and `ou=ServiceAccounts` with POSIX attributes (`uidNumber`, `gidNumber`, `homeDirectory`, `loginShell`) and `memberOf` overlay enabled.
  - Configure strict ACLs so `userPassword` is readable only by `self` (write) and `anonymous` (auth), never world-readable.
- **FR-4 (Linux Client NSS/PAM Integration — SSSD)**:
  - Configure `sssd` on `srv-core-01` and `srv-core-02` to authenticate and resolve POSIX users/groups from `ldaps://ldap.corp.example.internal:636` with full TLS certificate verification (`ldap_tls_reqcert = demand`).
  - Enable `pam_mkhomedir` (or `oddjob-mkhomedir` on RHEL) for automatic home directory creation on first SSH login.

### 1.2 Non-Functional Requirements
- **NFR-1 (Zero Plaintext Credentials)**: No LDAP simple binds over unencrypted TCP/389 without StartTLS.
- **NFR-2 (Syntax & Zone Integrity)**: All BIND9 configs and zone files must pass `named-checkconf` and `named-checkzone` with zero warnings before reload.

---

## 2. Constraints

- **No Self-Signed Leaf Certs**: All service certificates must chain cleanly to `Root CA -> Intermediate CA -> Leaf Cert`.
- **No `TLS_REQCERT never` / `ldap_tls_reqcert = allow`**: Disabling certificate verification in `ldap.conf` or `sssd.conf` is an automatic fail.
- **Firewalling**: Update `gw-edge-01` `nftables` to permit DNS (UDP/TCP 53) and LDAPS (TCP 636) only from authorized internal VLANs.

---

## 3. Architecture

```mermaid
flowchart TB
    subgraph PKI["Two-Tier OpenSSL PKI (Offline Root)"]
        ROOT["Example Root CA<br/>(Offline, 10y, pathlen:1)"] -->|Signs| INTER["Example Issuing CA<br/>(5y, pathlen:0)"]
        INTER -->|Signs + SAN| LDAP_CERT["ldap.corp.example.internal"]
        INTER -->|Signs + SAN| WEB_CERT["Future Web/Mail Certs"]
    end

    subgraph CORE["VLAN 10 (MGMT) — Core Services"]
        DNS["ns1.corp.example.internal (10.20.1.10)<br/>BIND9 Split-Horizon + Delegation"]
        LDAP["ldap.corp.example.internal (10.20.1.11)<br/>OpenLDAP (LDAPS :636 + StartTLS :389)"]
    end

    subgraph CLIENTS["Managed Linux Nodes (VLAN 10 / 20)"]
        SSSD["sssd + NSS + PAM<br/>(ldap_tls_reqcert = demand)"]
    end

    ROOT -.->|Trusted in OS CA Store| CLIENTS
    SSSD -->|1. SRV/A Lookup| DNS
    SSSD -->|2. LDAPS :636 + TLS Verify| LDAP
```

---

## 4. Dependency Analysis

| Component | Upstream Dependencies | Downstream Dependents | Failure Impact |
| :--- | :--- | :--- | :--- |
| **Time Sync (`chronyd`)** | Project 01 NTP | PKI cert validity, TLS handshakes, DNSSEC | Clock skew causes `certificate is not yet valid` / `expired` errors |
| **BIND9 (`named`)** | `network-online.target`, `named.conf` | SSSD LDAP discovery, all hostname resolution | SSSD fails to resolve `ldap.corp.example.internal` unless cached |
| **OpenSSL PKI Trust** | Root CA in `/etc/ssl/certs` or `/etc/pki/ca-trust` | OpenLDAP TLS, SSSD `demand` verification | SSSD rejects LDAP server cert; centralized logins fail |
| **OpenLDAP (`slapd`)** | TLS cert/key (`openldap` user readable), `cn=config` | SSSD clients, future Mail/Web auth | New LDAP logins fail (existing SSSD offline cache may survive temporarily) |

---

## 5. Implementation Guidelines

### 5.1 BIND9 Split-Horizon & Delegation
- **Debian/Ubuntu**: `/etc/bind/named.conf.options`, `/etc/bind/named.conf.local` (user `bind`, service `named` or `bind9`)
- **RHEL/Rocky**: `/etc/named.conf`, `/var/named/` (user `named`, service `named`)

Define ACLs and views:
```bind
acl "internal-nets" { 10.20.0.0/22; 127.0.0.0/8; };

view "internal" {
    match-clients { internal-nets; };
    recursion yes;
    allow-query { internal-nets; };
    zone "corp.example.internal" {
        type primary;
        file "/etc/bind/zones/db.corp.example.internal";
    };
    zone "1.20.10.in-addr.arpa" {
        type primary;
        file "/etc/bind/zones/db.10.20.1";
    };
};

view "external" {
    match-clients { any; };
    recursion no;
    zone "example.com" {
        type primary;
        file "/etc/bind/zones/db.example.com.ext";
    };
};
```
Inside `db.corp.example.internal`, delegate `lab.corp.example.internal`:
```bind
lab         IN NS   ns-lab.lab.corp.example.internal.
ns-lab.lab  IN A    10.20.1.50
```
Verify: `named-checkconf` and `named-checkzone corp.example.internal /etc/bind/zones/db.corp.example.internal`.

### 5.2 Two-Tier OpenSSL PKI
1. Create directory hierarchy (`/opt/pki/{root,intermediate}/{certs,crl,newcerts,private}`, `index.txt`, `serial`).
2. Generate Root CA key (`0400`) and self-signed cert with `basicConstraints = critical,CA:true,pathlen:1` and `keyUsage = critical,keyCertSign,cRLSign`.
3. Generate Intermediate CSR, sign with Root CA (`v3_intermediate_ca`: `CA:true,pathlen:0`).
4. Sign `ldap.corp.example.internal` leaf cert using Intermediate CA with `-extfile` containing:
   ```ini
   basicConstraints = CA:FALSE
   keyUsage = critical, digitalSignature, keyEncipherment
   extendedKeyUsage = serverAuth
   subjectAltName = DNS:ldap.corp.example.internal,IP:10.20.1.11
   ```
5. Build `ldap-fullchain.pem` (`leaf + intermediate`).
6. Install `root-ca.crt`:
   - **Debian/Ubuntu**: Copy to `/usr/local/share/ca-certificates/example-root-ca.crt` and run `update-ca-certificates`.
   - **RHEL/Rocky**: Copy to `/etc/pki/ca-trust/source/anchors/example-root-ca.crt` and run `update-ca-trust`.

### 5.3 OpenLDAP (`slapd`) with `cn=config` & TLS
- **Debian/Ubuntu**: `apt install slapd ldap-utils` (uses `/etc/ldap/slapd.d`, user `openldap`).
- **RHEL/Rocky**: `dnf install openldap-servers openldap-clients` (or EPEL/symas-openldap on EL9).
Apply TLS LDIF via `ldapmodify -Y EXTERNAL -H ldapi:///`:
```ldif
dn: cn=config
changetype: modify
replace: olcTLSCACertificateFile
olcTLSCACertificateFile: /etc/ldap/certs/ca-chain.pem
-
replace: olcTLSCertificateFile
olcTLSCertificateFile: /etc/ldap/certs/ldap.crt
-
replace: olcTLSCertificateKeyFile
olcTLSCertificateKeyFile: /etc/ldap/certs/ldap.key
```
Ensure `ldap.key` is owned `root:openldap` (or `root:ldap` on RHEL) with mode `0640`. Enforce `olcSecurity: tls=1` on `olcDatabase={1}mdb,cn=config`.

### 5.4 SSSD Client (`/etc/sssd/sssd.conf`, mode `0600`)
```ini
[sssd]
services = nss, pam
domains = corp.example.internal

[domain/corp.example.internal]
id_provider = ldap
auth_provider = ldap
ldap_uri = ldaps://ldap.corp.example.internal:636
ldap_search_base = dc=corp,dc=example,dc=internal
ldap_tls_reqcert = demand
ldap_tls_cacert = /etc/ssl/certs/ca-certificates.crt
cache_credentials = true
```
Enable `pam_mkhomedir`: `pam-auth-update --enable mkhomedir` (Debian/Ubuntu) or `authselect select sssd with-mkhomedir` (RHEL).

---

## 6. Security Design

- **Offline Root Key**: Root CA private key is never stored on `ns1` or `ldap`; only the public Root CA cert is distributed.
- **Split-Horizon Isolation**: External DNS queries cannot enumerate internal hostnames (`ldap.corp.example.internal`, `10.20.1.x` topology) or use `ns1` as an open recursive resolver (`recursion no`).
- **LDAP Bind Confidentiality**: `olcSecurity: tls=1` prevents credential sniffing even on internal VLANs.

---

## 7. Verification Plan

| Test ID | Target | Command / Method | Expected Pass Criteria |
| :--- | :--- | :--- | :--- |
| **V-01** | BIND9 Config | `named-checkconf -z` | Exit code 0; all zones loaded with serials |
| **V-02** | Split-Horizon | `dig @10.20.1.10 ldap.corp.example.internal` from `VLAN 20` vs `external` IP | Internal resolves `10.20.1.11`; external returns `REFUSED` or `NXDOMAIN` |
| **V-03** | Subdomain Delegation | `dig @10.20.1.10 +trace lab.corp.example.internal` | Shows `NS` referral + glue `A` to `10.20.1.50` |
| **V-04** | PKI Chain | `openssl verify -CAfile root.crt -untrusted inter.crt ldap.crt` | `ldap.crt: OK` |
| **V-05** | LDAPS Handshake | `openssl s_client -connect ldap.corp.example.internal:636 -verify_return_error` | `Verify return code: 0 (ok)` |
| **V-06** | Plaintext Rejection | `ldapwhoami -x -H ldap://10.20.1.11 -D "uid=jdoe,ou=People,dc=corp,dc=example,dc=internal" -W` | Rejected with `Confidentiality required (13)` |
| **V-07** | SSSD & NSS/PAM | `getent passwd jdoe` and `ssh jdoe@srv-core-01` | UID/GID resolved; home directory auto-created on login |

---

## 8. Failure Testing

### Fault 1: Broken PKI Intermediate Chain on OpenLDAP
- **Injection**: Configure `olcTLSCertificateFile` with only the leaf cert (omitting Intermediate CA) while clients only trust Root CA.
- **Diagnostic**: `openssl s_client -connect ldap.corp.example.internal:636` returns `Verify return code: 21 (unable to verify the first certificate)` -> `sssd` logs `TLS: certificate verification failed` -> fix by supplying full chain or `olcTLSCACertificateFile`.

### Fault 2: Unreadable Private Key Permissions
- **Injection**: `chmod 0600 /etc/ldap/certs/ldap.key` owned by `root:root`.
- **Diagnostic**: `slapd` fails to start or rejects TLS -> `journalctl -u slapd` shows `main: TLS init def ctx failed: -1` -> fix ownership to `root:openldap` mode `0640`.

### Fault 3: BIND9 View Ordering / Match-Clients Bug
- **Injection**: Place `view "external" { match-clients { any; }; }` *before* `view "internal"`.
- **Diagnostic**: Internal clients hit `external` view first and get `REFUSED` on recursive queries -> inspect `named.conf` view order (most specific `match-clients` first).

---

## 9. Documentation Requirements

1. **DNS Zone & Delegation Table**: All forward/reverse zones, SOA serial convention (`YYYYMMDDnn`), and delegated NS records.
2. **PKI Certificate Inventory**: Subject, SANs, serial numbers, issuing CA, expiry dates, and CRL/OCSP policy.
3. **LDAP DIT Schema & ACL Map**: Tree diagram of `dc=corp,dc=example,dc=internal` and `olcAccess` rules.

---

## 10. Evaluation Criteria

| Criterion | Weight | Assessment Level | Pass Standard |
| :--- | :--- | :--- | :--- |
| BIND9 Split-Horizon, PTR, & Delegation | 30% | Level 3–4 | `named-checkconf` clean; internal vs external views verified via `dig` |
| Two-Tier OpenSSL PKI & Trust Store | 25% | Level 3 | `openssl verify` passes; Root CA trusted system-wide without `-k` |
| OpenLDAP `cn=config`, ACLs, & TLS Enforcement | 25% | Level 3–4 | LDAPS/StartTLS verified; unencrypted simple bind rejected |
| SSSD Integration & Fault Recovery | 20% | Level 3–4 | `getent` + SSH login works; PKI/view/permission faults diagnosed |
