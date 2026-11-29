# Milestone 06: Internal Public Key Infrastructure (PKI) with OpenSSL

**Target Host**: `int-mail.nusantara.id` (`10.0.1.10/24`, Root CA) + OS Trust Store on all 6 LKS hosts  
**Primary OS**: Debian 12 (Bookworm) — with RHEL 9 / Rocky 9 trust-store equivalents  
**Artifacts**: `/opt/grading/ca/ca.pem`, `/opt/grading/ca/web.pem`, `/opt/grading/ca/mail.pem`

---

## A. Learning Objective

By the end of this milestone, you will be able to design and operate an internal X.509 **Public Key Infrastructure (PKI)** using **OpenSSL** on Debian 12. You will generate a self-signed **Nusantara Root CA** (`CA:TRUE`, `keyCertSign`, `cRLSign`), issue SAN-enabled server certificates for the web tier (`web.pem`) and mail/LDAP tier (`mail.pem`), distribute and install `ca.pem` into the OS trust store across all 6 hosts, and dissect `openssl req`, `openssl x509`, `openssl verify`, `openssl s_client`, and `openssl.cnf` grammar.

---

## B. Prerequisites & Topology Context

### Prerequisites
- Completed **Milestone 04 (`bind9`)**: `www.nusantara.id`, `www.int.nusantara.id`, and `int-mail.nusantara.id` resolve via DNS.
- Understanding of asymmetric cryptography (RSA/ECDSA key pairs) and TLS server authentication.

### LKS 2026 PKI Distribution Topology
`int-mail.nusantara.id` acts as the offline/internal **Root CA**, storing private keys securely under `/opt/grading/ca/private/` (`chmod 700`). The public Root CA certificate (`/opt/grading/ca/ca.pem`) is distributed to **all 6 hosts** in the LKS topology (Gateway/Router, `int-mail`, `web-lb`, `web-01`, `web-02`/`ansible`, and internal client) so every OS-level TLS client (`curl`, `openssl`, `apt`, Postfix, Dovecot, Nginx/HAProxy) trusts internal certificates without warnings.

---

## C. History, Terminology & Standards

### Brief History
Public Key Infrastructure evolved from Whitfield Diffie and Martin Hellman's 1976 public-key cryptography breakthrough and the **ITU-T X.509** standard (1988) for binding public keys to identities via digital signatures. On the internet, **RFC 5280** defines the X.509 v3 certificate profile and CRLs, while **OpenSSL** (forked from SSLeay in 1998) is the foundational TLS/crypto library and CLI toolkit on Linux.

### Essential Terminology
| Term | Definition |
| :--- | :--- |
| **X.509 v3** | Standard certificate format supporting extensions (`basicConstraints`, `keyUsage`, `subjectAltName`). |
| **CA (Certificate Authority)** | Trusted entity whose private key signs end-entity (leaf) certificates; identified by `Basic Constraints: CA:TRUE`. |
| **CSR (Certificate Signing Request)** | PKCS #10 request containing a public key, Subject DN, and requested extensions, signed by the applicant's private key. |
| **SAN (Subject Alternative Name)** | X.509 v3 extension listing valid DNS hostnames/IPs. Modern TLS clients (RFC 2818 / CA/B Forum) **ignore `CN`** and validate **only SAN**. |
| **PEM (Privacy-Enhanced Mail)** | Base64-encoded DER binary wrapped in `-----BEGIN ...-----` / `-----END ...-----` ASCII headers. |
| **Basic Constraints** | Extension declaring whether a certificate is a CA (`CA:TRUE`) or a leaf (`CA:FALSE`). Marked `critical` on CAs. |
| **Key Usage (`keyUsage`)** | Bitmask restricting cryptographic key operations (e.g., `keyCertSign`, `cRLSign` for CAs; `digitalSignature`, `keyEncipherment` for TLS servers). |
| **Trust Store** | OS-maintained bundle of trusted Root CA certificates (`/etc/ssl/certs/ca-certificates.crt` on Debian). |

### Governing Standards
- **RFC 5280**: Internet X.509 Public Key Infrastructure Certificate and Certificate Revocation List (CRL) Profile.
- **RFC 2986**: PKCS #10: Certification Request Syntax Specification (CSR format).
- **RFC 6125 / RFC 2818**: Representation and Verification of Domain-Based Application Service Identity (SAN validation).

---

## D. Core Concepts & Fundamentals

### 1. Chain of Trust
A TLS client validates a server certificate by walking the signature chain up to a **Trust Anchor** (Root CA in `/etc/ssl/certs/`):
1. Verify the leaf certificate (`web.pem`) signature using the Root CA's public key (`ca.pem`).
2. Verify `ca.pem` has `Basic Constraints: CA:TRUE` (critical) and `Key Usage: Certificate Sign`.
3. Verify current time is within `Not Before` and `Not After`.
4. Verify the requested hostname (e.g., `www.int.nusantara.id`) matches an entry in the leaf's **SAN** (`DNS:www.int.nusantara.id`).

### 2. Why `critical` Matters on CA Extensions
In RFC 5280, marking `basicConstraints = critical, CA:TRUE` and `keyUsage = critical, keyCertSign, cRLSign` instructs any X.509 validator that **must** understand these constraints to reject the certificate if it cannot enforce them—preventing a leaf certificate from ever masquerading as a CA.

### 3. PEM vs. DER vs. Key Bundles
- **`.pem` / `.crt`**: Base64-encoded X.509 certificate or key.
- **`.key`**: Unencrypted or passphrase-encrypted PKCS #8 / RSA private key (`chmod 600`).
- **`.csr`**: PKCS #10 Certificate Signing Request.

---

## E. System Architecture & Data Flow

```mermaid
flowchart TD
    CAKey["ca.key (4096-bit RSA, chmod 600)"] -->|"Self-sign (openssl req -x509)"| CACert["/opt/grading/ca/ca.pem (CN=Nusantara Root CA)"]
    WebKey["web.key (2048-bit RSA)"] -->|"openssl req -new"| WebCSR["web.csr"]
    MailKey["mail.key (2048-bit RSA)"] -->|"openssl req -new"| MailCSR["mail.csr"]
    WebCSR -->|"Signed by ca.key + web_ext"| WebCert["/opt/grading/ca/web.pem (SAN: www.nusantara.id, www.int.nusantara.id)"]
    MailCSR -->|"Signed by ca.key + mail_ext"| MailCert["/opt/grading/ca/mail.pem (SAN: int-mail.nusantara.id)"]
    CACert -->|"Copied to all 6 hosts"| TrustStore["/usr/local/share/ca-certificates/nusantara-ca.crt -> update-ca-certificates"]
```

### Debian 12 vs. RHEL-Family Trust Store
| Aspect | Debian 12 (Bookworm) | RHEL 9 / Rocky 9 |
| :--- | :--- | :--- |
| **Drop-in CA directory** | `/usr/local/share/ca-certificates/` | `/etc/pki/ca-trust/source/anchors/` |
| **Required file extension** | **`.crt`** (mandatory! `.pem` is ignored by `update-ca-certificates`) | `.crt` or `.pem` |
| **Rebuild command** | `sudo update-ca-certificates` | `sudo update-ca-trust extract` |
| **Combined system bundle** | `/etc/ssl/certs/ca-certificates.crt` | `/etc/pki/tls/certs/ca-bundle.crt` |

---

## F. Internal Mechanisms & Kernel/Daemon Interaction

1. **CSPRNG (`/dev/urandom` / `getrandom(2)`)**: OpenSSL seeds its PRNG from the Linux kernel's `getrandom()` syscall when generating `ca.key`, `web.key`, and `mail.key`.
2. **Hash-Linked `/etc/ssl/certs/`**: `update-ca-certificates` does two things:
   - Appends every `.crt` in `/usr/local/share/ca-certificates/` into `/etc/ssl/certs/ca-certificates.crt`.
   - Creates `c_rehash` symlinks (e.g., `<8-hex-hash>.0 -> nusantara-ca.pem`) in `/etc/ssl/certs/` so OpenSSL's `SSL_CTX_set_default_verify_paths()` can locate a CA by subject hash in $O(1)$ time.
3. **Private Key File Permissions**: Daemons like `slapd`, `dovecot`, and `nginx` drop privileges after reading keys or read keys as their service user. Keys must be `chmod 600` (owned by `root` or the service user, never world-readable).

---

## G. Command Anatomy

### 1. `openssl req` (Generate Root CA or CSR)
```bash
openssl req -x509 -new -nodes -key ca.key -sha256 -days 3650 -config openssl-ca.cnf -extensions v3_ca -out /opt/grading/ca/ca.pem
```

| Token | Role | Mechanics & Details |
| :--- | :--- | :--- |
| `openssl req` | Subcommand | PKCS #10 CSR and self-signed X.509 certificate generator. |
| `-x509` | Self-sign mode | Outputs a self-signed X.509 certificate instead of a CSR. |
| `-new` | New request | Prompts/reads `[ req_distinguished_name ]` from `-config` to build the Subject DN. |
| `-nodes` | No DES encryption | Stores the private key unencrypted (if generating a key with `-newkey`). |
| `-key ca.key` | Input private key | Signs the certificate using `ca.key`. |
| `-sha256` | Digest algorithm | Uses SHA-256 for the certificate signature (never use deprecated SHA-1/MD5). |
| `-days 3650` | Validity period | Sets `Not After` to 10 years from now. |
| `-config openssl-ca.cnf` | Config file | Reads DN fields and extension sections. |
| `-extensions v3_ca` | Extension section | Embeds `[ v3_ca ]` (`basicConstraints`, `keyUsage`) into the X.509 v3 certificate. |
| `-out /opt/grading/ca/ca.pem` | Output file | Writes the PEM-encoded certificate. |

- **Discovery**: `man openssl-req`.

### 2. `openssl x509` (Sign CSRs & Inspect Certificates)
Sign a CSR with the Root CA:
```bash
openssl x509 -req -in web.csr -CA /opt/grading/ca/ca.pem -CAkey ca.key -CAcreateserial -out /opt/grading/ca/web.pem -days 825 -sha256 -extfile web-ext.cnf -extensions v3_req
```

| Token | Role | Mechanics & Details |
| :--- | :--- | :--- |
| `openssl x509` | Subcommand | X.509 certificate signing, conversion, and inspection utility. |
| `-req` | CSR input mode | Indicates `-in` is a PKCS #10 CSR rather than an existing certificate. |
| `-in web.csr` | Input CSR | The certificate signing request to sign. |
| `-CA ... -CAkey ...` | Issuer credentials | Specifies the CA certificate and CA private key used to sign. |
| `-CAcreateserial` | Serial tracker | Creates `ca.srl` (if missing) and assigns a unique random/incremented serial number. |
| `-extfile web-ext.cnf` | Extension file | **Crucial**: `openssl x509 -req` does *not* copy SANs from a CSR by default; you must explicitly pass `-extfile` + `-extensions`. |
| `-extensions v3_req` | Section name | Selects `[ v3_req ]` containing `subjectAltName`. |

Inspect a certificate in human-readable form:
```bash
openssl x509 -in /opt/grading/ca/web.pem -noout -text
```
- `-noout`: Suppresses printing the raw Base64 PEM block.
- `-text`: Decodes Issuer, Subject, Validity, Public Key, and all X.509 v3 extensions (SAN, Basic Constraints, Key Usage).

- **Discovery**: `man openssl-x509`.

### 3. `openssl verify` (Validate Chain of Trust)
```bash
openssl verify -CAfile /opt/grading/ca/ca.pem /opt/grading/ca/web.pem
```

| Token | Role | Mechanics & Details |
| :--- | :--- | :--- |
| `openssl verify` | Subcommand | Runs X.509 path building and signature verification. |
| `-CAfile /opt/grading/ca/ca.pem` | Explicit Trust Anchor | Overrides the system trust store to test against `ca.pem` directly (omit `-CAfile` to test the OS trust store!). |
| `/opt/grading/ca/web.pem` | Target leaf cert | Certificate to validate. |

- **Output**: `/opt/grading/ca/web.pem: OK` (exit `0`), or `error 20 at 0 depth lookup: unable to get local issuer certificate` (exit `2`).
- **Discovery**: `man openssl-verify`.

### 4. `openssl s_client` (Live TLS Handshake & Trust Test)
```bash
openssl s_client -connect www.int.nusantara.id:443 -servername www.int.nusantara.id -verify_return_error </dev/null
```

| Token | Role | Mechanics & Details |
| :--- | :--- | :--- |
| `openssl s_client` | Subcommand | Diagnostic TLS/SSL client. |
| `-connect host:port` | TCP target | Connects to `www.int.nusantara.id` on port `443`. |
| `-servername ...` | SNI (Server Name Indication) | Sends the TLS SNI extension so virtual-hosted servers return the right certificate. |
| `-verify_return_error` | Strict exit code | Causes `s_client` to exit non-zero if certificate verification fails (by default `s_client` prints the error but exits `0`!). |
| `</dev/null` | EOF stdin | Closes input immediately after the handshake so `s_client` does not hang waiting for interactive typing. |

- **Discovery**: `man openssl-s_client`.

---

## H. Configuration Anatomy: `openssl.cnf` Grammar

OpenSSL uses an **INI-style** configuration grammar:
- **Sections**: `[ section_name ]`
- **Key-Value Pairs**: `key = value`
- **Comments**: `# comment`
- **Variable Expansion**: `$var` or `${ENV::VAR}` references keys in the current section or `[ default ]`.
- **Section References**: A key can point to another section, e.g., `distinguished_name = req_distinguished_name` or `subjectAltName = @alt_names`.

### Annotated Root CA Config (`/opt/grading/ca/openssl-ca.cnf`)
```ini
[ req ]
default_bits        = 4096
prompt              = no
default_md          = sha256
distinguished_name  = dn
x509_extensions     = v3_ca

[ dn ]
C  = ID
ST = DKI Jakarta
L  = Jakarta
O  = Nusantara
CN = Nusantara Root CA

[ v3_ca ]
subjectKeyIdentifier   = hash
authorityKeyIdentifier = keyid:always,issuer
basicConstraints       = critical, CA:TRUE
keyUsage               = critical, keyCertSign, cRLSign
```

### Annotated SAN Extension Files
- **`web-ext.cnf`** (for `web.pem`):
  ```ini
  [ v3_req ]
  basicConstraints = critical, CA:FALSE
  keyUsage         = critical, digitalSignature, keyEncipherment
  extendedKeyUsage = serverAuth
  subjectAltName   = @alt_names

  [ alt_names ]
  DNS.1 = www.nusantara.id
  DNS.2 = www.int.nusantara.id
  ```
- **`mail-ext.cnf`** (for `mail.pem`):
  ```ini
  [ v3_req ]
  basicConstraints = critical, CA:FALSE
  keyUsage         = critical, digitalSignature, keyEncipherment
  extendedKeyUsage = serverAuth
  subjectAltName   = @alt_names

  [ alt_names ]
  DNS.1 = int-mail.nusantara.id
  ```

---

## I. Guided Implementation

### Lesson 1: Prepare CA Directory on `int-mail.nusantara.id`
```bash
sudo mkdir -p /opt/grading/ca/private
sudo chmod 700 /opt/grading/ca/private
```

### Lesson 2: Generate Nusantara Root CA (`/opt/grading/ca/ca.pem`)
Create `/opt/grading/ca/openssl-ca.cnf` (from Section H), then generate the 4096-bit key and self-signed Root CA:
```bash
sudo openssl genrsa -out /opt/grading/ca/private/ca.key 4096
sudo chmod 600 /opt/grading/ca/private/ca.key

sudo openssl req -x509 -new -nodes \
  -key /opt/grading/ca/private/ca.key \
  -sha256 -days 3650 \
  -config /opt/grading/ca/openssl-ca.cnf \
  -extensions v3_ca \
  -out /opt/grading/ca/ca.pem
```

### Lesson 3: Issue the Web Certificate (`/opt/grading/ca/web.pem`)
Create `/opt/grading/ca/web-ext.cnf` (from Section H), then generate key, CSR, and signed certificate:
```bash
sudo openssl genrsa -out /opt/grading/ca/private/web.key 2048
sudo chmod 600 /opt/grading/ca/private/web.key

sudo openssl req -new \
  -key /opt/grading/ca/private/web.key \
  -subj "/C=ID/O=Nusantara/CN=www.nusantara.id" \
  -out /opt/grading/ca/web.csr

sudo openssl x509 -req \
  -in /opt/grading/ca/web.csr \
  -CA /opt/grading/ca/ca.pem \
  -CAkey /opt/grading/ca/private/ca.key \
  -CAcreateserial \
  -out /opt/grading/ca/web.pem \
  -days 825 -sha256 \
  -extfile /opt/grading/ca/web-ext.cnf \
  -extensions v3_req
```

### Lesson 4: Issue the Mail Certificate (`/opt/grading/ca/mail.pem`)
Create `/opt/grading/ca/mail-ext.cnf` (from Section H), then generate key, CSR, and signed certificate:
```bash
sudo openssl genrsa -out /opt/grading/ca/private/mail.key 2048
sudo chmod 600 /opt/grading/ca/private/mail.key

sudo openssl req -new \
  -key /opt/grading/ca/private/mail.key \
  -subj "/C=ID/O=Nusantara/CN=int-mail.nusantara.id" \
  -out /opt/grading/ca/mail.csr

sudo openssl x509 -req \
  -in /opt/grading/ca/mail.csr \
  -CA /opt/grading/ca/ca.pem \
  -CAkey /opt/grading/ca/private/ca.key \
  -CAcreateserial \
  -out /opt/grading/ca/mail.pem \
  -days 825 -sha256 \
  -extfile /opt/grading/ca/mail-ext.cnf \
  -extensions v3_req
```

### Lesson 5: Install `ca.pem` into the OS Trust Store on All 6 Hosts
Copy `/opt/grading/ca/ca.pem` to every host in the topology (Gateway, `int-mail`, `web-lb`, `web-01`, `web-02`, and internal client) using `scp` or Ansible, saving it with a **`.crt`** extension on Debian:
```bash
# On each Debian 12 host:
sudo cp ca.pem /usr/local/share/ca-certificates/nusantara-ca.crt
sudo chmod 644 /usr/local/share/ca-certificates/nusantara-ca.crt
sudo update-ca-certificates
```
Expected output includes: `1 added, 0 removed; done.`

*(RHEL 9 / Rocky 9 equivalent: `sudo cp ca.pem /etc/pki/ca-trust/source/anchors/nusantara-ca.crt && sudo update-ca-trust extract`.)*

---

## J. Verification & Validation

1. **Inspect Root CA Constraints**:
   ```bash
   openssl x509 -in /opt/grading/ca/ca.pem -noout -subject -issuer -text | grep -A3 -E "Basic Constraints|Key Usage"
   ```
   Confirm `CA:TRUE` (critical) and `Certificate Sign, CRL Sign` (critical), `CN = Nusantara Root CA`.

2. **Inspect Leaf SANs**:
   ```bash
   openssl x509 -in /opt/grading/ca/web.pem -noout -text | grep -A1 "Subject Alternative Name"
   # Expected: DNS:www.nusantara.id, DNS:www.int.nusantara.id
   openssl x509 -in /opt/grading/ca/mail.pem -noout -text | grep -A1 "Subject Alternative Name"
   # Expected: DNS:int-mail.nusantara.id
   ```

3. **Verify Against System Trust Store (All 6 Hosts)**:
   Copy `web.pem` and `mail.pem` (or test from `int-mail`) **without** `-CAfile` to prove the OS trust store itself trusts them:
   ```bash
   openssl verify /opt/grading/ca/web.pem
   openssl verify /opt/grading/ca/mail.pem
   # Both must output: OK
   ```

---

## K. Failure Injection

1. **Fault 1 — Missing `.crt` Extension on Debian**: Copy `ca.pem` to `/usr/local/share/ca-certificates/nusantara-ca.pem` (without `.crt`) and run `sudo update-ca-certificates`. Observe `0 added, 0 removed` and `openssl verify` failing with `unable to get local issuer certificate`.
2. **Fault 2 — Missing `-extfile` During Signing**: Sign a CSR with `openssl x509 -req` without `-extfile`. Inspect the resulting cert with `openssl x509 -text` and observe the `Subject Alternative Name` extension is completely absent.
3. **Fault 3 — `CA:FALSE` on Root CA**: Create a test CA with `basicConstraints = critical, CA:FALSE` and try to verify a leaf signed by it. Observe `error 24 at 1 depth lookup: invalid CA certificate`.

---

## L. Troubleshooting

### 10-Step Structured Engineering Diagnostic Method
1. **Read the Exact OpenSSL Error**: `unable to get local issuer certificate` (missing CA in trust store), `self-signed certificate in certificate chain` (CA not trusted), `Hostname mismatch` (missing SAN).
2. **Inspect Leaf Certificate**: `openssl x509 -in cert.pem -noout -subject -issuer -dates`.
3. **Verify SAN Presence**: `openssl x509 -in cert.pem -noout -ext subjectAltName`.
4. **Verify Key-to-Cert Modulus Match**: Compare `openssl x509 -noout -modulus -in web.pem | sha256sum` with `openssl rsa -noout -modulus -in web.key | sha256sum` (must be identical).
5. **Test Explicit Chain**: `openssl verify -CAfile ca.pem web.pem`.
6. **Test System Trust Store**: `openssl verify web.pem` (no `-CAfile`).
7. **Check Debian Drop-in Filename**: `ls -l /usr/local/share/ca-certificates/*.crt` (must end in `.crt`, `chmod 644`, PEM format).
8. **Check Combined Bundle**: `grep -c "Nusantara Root CA" /etc/ssl/certs/ca-certificates.crt` (or inspect subject).
9. **Test Live TLS Endpoint**: `openssl s_client -connect host:port -servername fqdn -verify_return_error </dev/null`.
10. **Check System Clock**: `timedatectl` — a clock skewed before `Not Before` or after `Not After` breaks all TLS validation.

---

## M. Knowledge Check

1. *(Level 1 — Recall)* On Debian 12, what directory and file extension are required for `update-ca-certificates` to import a custom Root CA?
2. *(Level 2 — Comprehension)* Why must `openssl x509 -req` be passed `-extfile` and `-extensions` even if the CSR already contained a `subjectAltName`?
3. *(Level 3 — Application)* Write the `openssl` command to verify `mail.pem` explicitly against `ca.pem`, and a second command to verify `mail.pem` against the OS default trust store.
4. *(Level 4 — Analysis)* A TLS client connects to `https://www.int.nusantara.id` and fails with `certificate is valid for www.nusantara.id, not www.int.nusantara.id`, even though `ca.pem` is trusted. What extension is misconfigured?
5. *(Level 5 — Synthesis)* Explain why `basicConstraints = critical, CA:TRUE` and `keyUsage = critical, keyCertSign, cRLSign` are required on `ca.pem`, and what security risk arises if a leaf certificate accidentally had `CA:TRUE`.

---

## N. Practical Challenge

**Scenario**: An internal monitoring service `monitor.nusantara.id` (`10.0.2.20`) needs a TLS certificate valid for both `monitor.nusantara.id` and `prom.nusantara.id` signed by the Nusantara Root CA.
1. Generate a 2048-bit RSA key (`monitor.key`) and CSR.
2. Author `monitor-ext.cnf` with `basicConstraints = critical, CA:FALSE`, `extendedKeyUsage = serverAuth`, and both DNS SANs.
3. Sign `/opt/grading/ca/monitor.pem`, verify it against the system trust store (`openssl verify /opt/grading/ca/monitor.pem`), and confirm the modulus of `monitor.key` matches `monitor.pem`.

---

## O. Acceptance Criteria

- [ ] `/opt/grading/ca/ca.pem` exists with `CN = Nusantara Root CA`, `Basic Constraints: critical, CA:TRUE`, and `Key Usage: critical, Certificate Sign, CRL Sign`.
- [ ] `/opt/grading/ca/web.pem` exists with SANs `DNS:www.nusantara.id` and `DNS:www.int.nusantara.id`.
- [ ] `/opt/grading/ca/mail.pem` exists with SAN `DNS:int-mail.nusantara.id`.
- [ ] `ca.pem` is installed as `/usr/local/share/ca-certificates/nusantara-ca.crt` and `update-ca-certificates` has been executed on all 6 hosts.
- [ ] `openssl verify /opt/grading/ca/web.pem` and `openssl verify /opt/grading/ca/mail.pem` return `OK` without `-CAfile` on all 6 hosts.

---

## P. Further Reading

- **RFC 5280** — *Internet X.509 Public Key Infrastructure Certificate and CRL Profile* (Cooper et al., 2008)
- **RFC 2986** — *PKCS #10: Certification Request Syntax Specification*
- **RFC 6125** — *Representation and Verification of Domain-Based Application Service Identity*
- **OpenSSL Documentation** — `https://docs.openssl.org/`
- **Linux Man-Pages**: `openssl(1ssl)`, `openssl-req(1ssl)`, `openssl-x509(1ssl)`, `openssl-verify(1ssl)`, `openssl-s_client(1ssl)`, `x509v3_config(5ssl)`, `update-ca-certificates(8)`
