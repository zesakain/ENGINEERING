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

### Cryptographic Identity and X.509 Extensions
Securing transport channels across enterprise services requires mastering public key infrastructure and X.509 certificate validation:
- **X.509 v3 Standard Certificate Architecture**: The structured ASN.1 data profile (`RFC 5280`) binding a subject's public key to an authoritative identity through cryptographic digital signatures, verified via critical extension constraints.
- **Certificate Authority (`CA`)**: A trusted signing authority whose private key certifies lower-tier intermediates or end-entity leaf certificates. A CA certificate is explicitly demarcated by the critical extension `Basic Constraints: CA:TRUE`.
- **Certificate Signing Request (`CSR`)**: A PKCS #10 standardized document (`RFC 2986`) bundling an applicant's public key, Subject DN, and requested extensions, signed with the applicant's private key to prove proof-of-possession.
- **Subject Alternative Names (`SAN`)**: The mandatory X.509 extension (`subjectAltName`) specifying valid DNS hostnames and IP addresses. In modern TLS (governed by RFC 6125 and the CA/Browser Forum), client engines **completely ignore** the legacy `Common Name` (`CN`) field and validate identity exclusively against SAN entries.
- **Privacy-Enhanced Mail (`PEM`)**: The standard ASCII container format wrapping raw DER binary ASN.1 structures in Base64 strings bordered by explicit encapsulation delimiters (`-----BEGIN CERTIFICATE-----`).
- **Basic Constraints Constraint**: The critical X.509 extension asserting whether a certificate belongs to a Certificate Authority (`CA:TRUE`) or a leaf server (`CA:FALSE`), preventing malicious actors from using server certificates to sign spoofed certificates.
- **Key Usage (`keyUsage`) Flags**: Cryptographic bitmasks enforcing permissible operations for a key pair (e.g., restricting CAs to `keyCertSign` and `cRLSign`, while TLS servers receive `digitalSignature` and `keyEncipherment`).
- **Operating System Trust Store**: The centralized repository of anchor certificates (`/etc/ssl/certs/ca-certificates.crt` on Debian) against which all system utilities (`curl`, `openssl`, Postfix, Dovecot, Nginx) evaluate X.509 certification paths.

### Governing Standards
- **RFC 5280**: Internet X.509 Public Key Infrastructure Certificate and Certificate Revocation List (CRL) Profile.
- **RFC 2986**: PKCS #10: Certification Request Syntax Specification (CSR format).
- **RFC 6125 / RFC 2818**: Representation and Verification of Domain-Based Application Service Identity (SAN validation).
- **RFC 8410**: Algorithm Identifiers for Ed25519, Ed448, X25519, and X448 for Use in X.509 Certificates.

---

## D. Core Concepts & Fundamentals

### Progressive Mental Model
1. **Level 1 — Intuitive Analogy (Passport & Embassy)**: A self-signed **Root CA** is like a sovereign passport office whose stamp everyone trusts in advance (installed in `/etc/ssl/certs/`). A **CSR** is your passport application containing your photo (public key) and identity, signed by you. The **Leaf Certificate** (`web.pem`) is the stamped passport issued by the CA, listing the exact border crossings (hostnames in **SAN**) where it is valid.
2. **Level 2 — X.509 v3 Structure & Constraints**: Every certificate is an ASN.1 DER structure binding `Subject` + `Public Key` + `Validity` + `Extensions` (`basicConstraints`, `keyUsage`, `extendedKeyUsage`, `subjectAltName`), cryptographically signed by the `Issuer`'s private key.
3. **Level 3 — Kernel & Library Verification Pipeline**: When `curl` or `openssl s_client` connects, the server sends its leaf certificate (and any intermediates) in the TLS `Certificate` message. The client walks the chain to a local Trust Anchor using $O(1)$ subject-hash symlinks (`<hash>.0`) in `/etc/ssl/certs/`, verifies each RSA/ECDSA signature, checks `Not Before`/`Not After` against the system clock, and matches the TLS SNI hostname against `subjectAltName`.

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

### 4. Engineering Trade-Offs
| Decision Axis | Option A | Option B | LKS 2026 Engineering Choice |
| :--- | :--- | :--- | :--- |
| **Asymmetric Algorithm** | **RSA (`2048`/`4096`-bit)**: Universal compatibility across all legacy TLS clients, Postfix, Dovecot, and OpenLDAP; larger keys and slower signing. | **ECDSA (`P-256`) / Ed25519**: 256-bit keys with ~128-bit security, tiny certs, and fast TLS handshakes; occasional compatibility gaps in older appliances. | **RSA-4096** (Root CA) + **RSA-2048** (leaf certs) for 100% compatibility across Debian 12 mail/web/LDAP stacks, generated via modern `openssl genpkey`. |
| **Trust Model** | **Self-Signed Leaf Certs**: Quick to generate, but every client must pin every individual service cert. | **Internal Root CA + Leaf Certs**: Trust 1 Root CA (`ca.pem`) across all 6 hosts; rotate or add leaf certs anytime with zero client changes. | **Internal Root CA** (`Nusantara Root CA`) distributed to all 6 hosts' OS trust stores. |
| **Leaf Validity** | **10 years (`3650` days)**: Rarely expires, but huge blast radius if a key leaks. | **~27 months (`825` days) or 398 days**: Aligns with modern TLS client limits (Apple/Chrome/NSS reject >825d/398d certs). | **`3650` days** for Root CA; **`825` days** for `web.pem` and `mail.pem`. |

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

Every OpenSSL subcommand below follows the **10-part Command Pedagogy (A–J)**.

### 1. `openssl genpkey` (Generate Private Keys)

#### A. Problem & Motivation
Every X.509 certificate binds a **public key** to an identity, while the corresponding **private key** proves ownership during TLS handshakes or signs child certificates. You need a unified, modern command that seeds from the kernel CSPRNG (`getrandom(2)`) and generates PKCS #8 private keys across RSA, ECDSA, and Ed25519 without legacy algorithm-specific tools (`genrsa`, `ecparam`).

#### B. Command Identity
- **Binary**: `/usr/bin/openssl` (subcommand `genpkey`, package `openssl`).
- **Output Format**: PKCS #8 PEM (`-----BEGIN PRIVATE KEY-----`) by default (unlike legacy `genrsa` which outputs PKCS #1 `-----BEGIN RSA PRIVATE KEY-----`).

#### C. Syntax Grammar
```text
openssl genpkey -algorithm ALG [-pkeyopt opt:val ...] [-aes-256-cbc] [-out file.key]
```

#### D. Token-by-Token Explanation
```bash
sudo openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:4096 -out /opt/grading/ca/private/ca.key
```
| Token | Role | Mechanics & Details |
| :--- | :--- | :--- |
| `openssl genpkey` | Subcommand | Unified private key generator (replaces deprecated `genrsa` and `gendsa`). |
| `-algorithm RSA` | Key algorithm | Selects `RSA`, `EC`, or `ED25519`. |
| `-pkeyopt rsa_keygen_bits:4096` | Algorithm parameter | Sets 4096-bit modulus for Root CA (use `2048` for leaf keys, or `ec_paramgen_curve:P-256` for ECDSA). |
| `-out ...ca.key` | Output path | Writes PEM-encoded PKCS #8 key (if omitted, prints to `stdout`). |

#### E. Engineering Decision Analysis
- **`genpkey` vs `genrsa`**: `genpkey` is the official modern OpenSSL 1.1+/3.x interface supporting all algorithms and PKCS #8; `genrsa` still works for RSA-only scripts but is legacy.
- **Passphrase (`-aes-256-cbc`) vs Unencrypted**: Encrypting `ca.key` adds defense-in-depth for offline CAs; server keys (`web.key`, `mail.key`) must be unencrypted so systemd daemons (`nginx`, `slapd`, `dovecot`) can boot unattended.

#### F. I/O Semantics
- **Input**: Reads entropy from kernel `getrandom(2)` / `/dev/urandom`.
- **Output**: Writes PEM private key to `-out` (or `stdout`); prints progress dots (`.`/`+`) to `stderr` for RSA prime generation.
- **Permissions Trap**: OpenSSL respects your shell `umask` (`0022` → `0644`!). Always run `umask 077` or `chmod 600` immediately after creating a key.

#### G. Reproducible Execution & Observation
```bash
sudo openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out /opt/grading/ca/private/web.key
sudo chmod 600 /opt/grading/ca/private/web.key
head -n 1 /opt/grading/ca/private/web.key
# Expected: -----BEGIN PRIVATE KEY-----
```

#### H. Variations & Counterexamples
- **ECDSA P-256**: `openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out ec.key`
- **Ed25519**: `openssl genpkey -algorithm ED25519 -out ed.key`
- **Counterexample**: Generating a key into `/opt/grading/ca/private/` without `chmod 600` leaves the key readable by `root` only if the parent dir is `chmod 700`, but if moved to `/etc/ssl/private/` with `0644`, any local user could steal the private key.

#### I. Verification & Troubleshooting
- Verify key integrity: `openssl pkey -in web.key -check -noout` (outputs `Key is valid`).

#### J. Discovery & Transfer
- `man 1 openssl-genpkey`, `man 1 openssl-pkey`.

---

### 2. `openssl req` (Generate Root CA or CSR)

#### A. Problem & Motivation
To obtain a signed certificate from a CA—or to bootstrap a self-signed Root CA—you must package your public key, Subject Distinguished Name (`/C=ID/O=Nusantara/CN=...`), and requested X.509 extensions into a standardized PKCS #10 CSR or self-signed X.509 v3 certificate.

#### B. Command Identity
- **Binary**: `/usr/bin/openssl` (subcommand `req`).
- **Standards**: RFC 2986 (PKCS #10 CSR) and RFC 5280 (when `-x509` is specified).

#### C. Syntax Grammar
```text
openssl req [-x509] [-new] [-nodes] -key keyfile [-sha256] [-days N]
            [-config cnf] [-extensions sec] [-subj "/C=../O=../CN=.."] -out outfile
```

#### D. Token-by-Token Explanation
```bash
openssl req -x509 -new -nodes -key ca.key -sha256 -days 3650 -config openssl-ca.cnf -extensions v3_ca -out /opt/grading/ca/ca.pem
```
| Token | Role | Mechanics & Details |
| :--- | :--- | :--- |
| `openssl req` | Subcommand | PKCS #10 CSR and self-signed X.509 certificate generator. |
| `-x509` | Self-sign mode | Outputs a self-signed X.509 certificate instead of a CSR. |
| `-new` | New request | Reads `[ dn ]` / prompts for Subject DN fields. |
| `-nodes` | No DES encryption | Stores any newly generated key unencrypted (no-op if `-key` is already provided). |
| `-key ca.key` | Input private key | Signs the CSR or self-signed cert using `ca.key`. |
| `-sha256` | Digest algorithm | Uses SHA-256 for the signature (never use deprecated SHA-1/MD5). |
| `-days 3650` | Validity period | Sets `Not After` to 10 years from now (valid only with `-x509`). |
| `-config openssl-ca.cnf` | Config file | Reads DN fields (`prompt = no`) and extension sections. |
| `-extensions v3_ca` | Extension section | Embeds `[ v3_ca ]` (`basicConstraints`, `keyUsage`) into the X.509 v3 certificate. |
| `-out /opt/grading/ca/ca.pem` | Output file | Writes the PEM-encoded certificate. |

#### E. Engineering Decision Analysis
- **`-subj` vs `-config` with `prompt = no`**: `-subj "/C=ID/O=Nusantara/CN=www.nusantara.id"` is ideal for one-line leaf CSRs; `-config openssl-ca.cnf` is cleaner for Root CAs that need complex `v3_ca` extensions.

#### F. I/O Semantics
- **Input**: Private key (`-key`) + config (`-config`).
- **Output (`-out`)**: PEM `CERTIFICATE` (with `-x509`) or `CERTIFICATE REQUEST` (without `-x509`).

#### G. Reproducible Execution & Observation
```bash
openssl req -new -key /opt/grading/ca/private/web.key -subj "/C=ID/O=Nusantara/CN=www.nusantara.id" -out /opt/grading/ca/web.csr
openssl req -in /opt/grading/ca/web.csr -noout -subject
# Expected: subject=C = ID, O = Nusantara, CN = www.nusantara.id
```

#### H. Variations & Counterexamples
- **One-shot key + cert**: `openssl req -x509 -newkey rsa:2048 -nodes -keyout k.key -out c.pem -days 365 -subj "/CN=test"`
- **Counterexample**: Omitting `-x509` when creating `ca.pem` produces a `.csr` (`-----BEGIN CERTIFICATE REQUEST-----`), which `update-ca-certificates` and `openssl verify` reject.

#### I. Verification & Troubleshooting
- Inspect CSR: `openssl req -in web.csr -noout -text -verify` (`verify OK` proves the CSR signature matches its embedded public key).

#### J. Discovery & Transfer
- `man 1 openssl-req`.

---

### 3. `openssl x509` (Sign CSRs & Inspect Certificates)

#### A. Problem & Motivation
A CSR is only an unsigned *request* from an applicant. The Root CA must sign it, assign a unique serial number, set validity dates, and explicitly attach X.509 v3 extensions (especially `subjectAltName`, which `openssl x509 -req` strips by default!). You also need to decode binary/PEM certificates into human-readable text during audits.

#### B. Command Identity
- **Binary**: `/usr/bin/openssl` (subcommand `x509`).
- **Role**: Multi-purpose X.509 certificate signer, inspector, and format converter (PEM ↔ DER).

#### C. Syntax Grammar
```text
# Signing mode:
openssl x509 -req -in csr -CA ca.pem -CAkey ca.key [-CAcreateserial] -out cert.pem -days N -sha256 [-extfile cnf -extensions sec]
# Inspection mode:
openssl x509 -in cert.pem -noout [-text] [-subject] [-issuer] [-dates] [-ext subjectAltName]
```

#### D. Token-by-Token Explanation
```bash
openssl x509 -req -in web.csr -CA /opt/grading/ca/ca.pem -CAkey ca.key -CAcreateserial -out /opt/grading/ca/web.pem -days 825 -sha256 -extfile web-ext.cnf -extensions v3_req
```
| Token | Role | Mechanics & Details |
| :--- | :--- | :--- |
| `openssl x509` | Subcommand | X.509 certificate signing, conversion, and inspection utility. |
| `-req` | CSR input mode | Indicates `-in` is a PKCS #10 CSR rather than an existing certificate. |
| `-in web.csr` | Input CSR | The certificate signing request to sign. |
| `-CA ... -CAkey ...` | Issuer credentials | Specifies the CA certificate and CA private key used to sign. |
| `-CAcreateserial` | Serial tracker | Creates `ca.srl` (if missing) and assigns a unique serial number. |
| `-days 825` | Leaf lifetime | Valid for 825 days (~27 months). |
| `-extfile web-ext.cnf` | Extension file | **Crucial**: `openssl x509 -req` does *not* copy SANs from a CSR by default; you must explicitly pass `-extfile` + `-extensions`. |
| `-extensions v3_req` | Section name | Selects `[ v3_req ]` containing `subjectAltName`. |

#### E. Engineering Decision Analysis
- **`openssl x509 -req` vs `openssl ca`**: `openssl ca` maintains a stateful `index.txt` database and `newcerts/` archive (overkill for small internal PKIs), whereas `openssl x509 -req` is stateless, scriptable, and deterministic for LKS 2026.

#### F. I/O Semantics
- **Input**: CSR (`-in`), CA cert (`-CA`), CA key (`-CAkey`), extension config (`-extfile`).
- **Output**: Signed PEM certificate (`-out`), plus `ca.srl` side-effect file in the CA directory.

#### G. Reproducible Execution & Observation
```bash
openssl x509 -in /opt/grading/ca/web.pem -noout -subject -issuer -ext subjectAltName
# Expected:
# subject=C = ID, O = Nusantara, CN = www.nusantara.id
# issuer=C = ID, ST = DKI Jakarta, L = Jakarta, O = Nusantara, CN = Nusantara Root CA
# X509v3 Subject Alternative Name:
#     DNS:www.nusantara.id, DNS:www.int.nusantara.id
```

#### H. Variations & Counterexamples
- **PEM to DER**: `openssl x509 -in ca.pem -outform DER -out ca.der`
- **Counterexample**: Signing without `-extfile` produces a certificate with **no SAN**; modern `curl`, browsers, and Go/Python TLS clients reject it even if `CN` matches.

#### I. Verification & Troubleshooting
- Check key-to-cert match (OpenSSL 3.x): compare `openssl x509 -in web.pem -noout -pubkey | sha256sum` with `openssl pkey -in web.key -pubout | sha256sum`.

#### J. Discovery & Transfer
- `man 1 openssl-x509`, `man 5 x509v3_config`.

---

### 4. `openssl verify` (Validate Chain of Trust)

#### A. Problem & Motivation
A certificate can look valid in `openssl x509 -text` yet still fail TLS verification due to a missing intermediate, wrong `basicConstraints`, expired dates, or an un-updated OS trust store. `openssl verify` runs the exact X.509 path-validation engine offline.

#### B. Command Identity
- **Binary**: `/usr/bin/openssl` (subcommand `verify`).

#### C. Syntax Grammar
```text
openssl verify [-CAfile ca.pem] [-untrusted chain.pem] [-purpose sslserver] leaf.pem
```

#### D. Token-by-Token Explanation
```bash
openssl verify -CAfile /opt/grading/ca/ca.pem /opt/grading/ca/web.pem
```
| Token | Role | Mechanics & Details |
| :--- | :--- | :--- |
| `openssl verify` | Subcommand | Runs X.509 path building and signature verification. |
| `-CAfile /opt/grading/ca/ca.pem` | Explicit Trust Anchor | Overrides the system trust store to test against `ca.pem` directly (omit `-CAfile` to test `/etc/ssl/certs/`!). |
| `/opt/grading/ca/web.pem` | Target leaf cert | Certificate to validate. |

#### E. Engineering Decision Analysis
- **With `-CAfile` vs Without `-CAfile`**: Run **with** `-CAfile` on the CA host right after signing to verify the math; run **without** `-CAfile` on all 6 hosts after `update-ca-certificates` to prove the OS trust store is wired correctly.

#### F. I/O Semantics
- **Output (`stdout`)**: `/opt/grading/ca/web.pem: OK` (exit `0`).
- **Errors (`stderr`)**: `error 20 at 0 depth lookup: unable to get local issuer certificate` (exit `2`).

#### G. Reproducible Execution & Observation
```bash
openssl verify /opt/grading/ca/web.pem
# Expected: /opt/grading/ca/web.pem: OK
```

#### H. Variations & Counterexamples
- **Verify purpose**: `openssl verify -purpose sslserver /opt/grading/ca/web.pem`
- **Counterexample**: `openssl verify` does **not** check the hostname (SAN) because it doesn't know what URL you are connecting to; use `openssl verify -verify_hostname www.int.nusantara.id web.pem` for SAN validation!

#### I. Verification & Troubleshooting
- Exit `0` = valid chain; Exit `2` = chain/trust/expiry error.

#### J. Discovery & Transfer
- `man 1 openssl-verify`.

---

### 5. `openssl s_client` (Live TLS Handshake & Trust Test)

#### A. Problem & Motivation
Offline `openssl verify` proves a file on disk is valid, but it cannot prove that a running daemon (`nginx`, `haproxy`, `slapd`, `dovecot`) is actually serving the right certificate, sending the right SNI response, and passing OS trust verification over the network.

#### B. Command Identity
- **Binary**: `/usr/bin/openssl` (subcommand `s_client`).

#### C. Syntax Grammar
```text
openssl s_client -connect host:port [-servername sni] [-starttls smtp|imap|ldap] [-verify_return_error] </dev/null
```

#### D. Token-by-Token Explanation
```bash
openssl s_client -connect www.int.nusantara.id:443 -servername www.int.nusantara.id -verify_return_error </dev/null
```
| Token | Role | Mechanics & Details |
| :--- | :--- | :--- |
| `openssl s_client` | Subcommand | Diagnostic TLS/SSL client. |
| `-connect host:port` | TCP target | Connects to `www.int.nusantara.id` on port `443`. |
| `-servername ...` | SNI (Server Name Indication) | Sends the TLS SNI extension so virtual-hosted servers return the right certificate. |
| `-verify_return_error` | Strict exit code | Forces `s_client` to exit non-zero if certificate verification fails (by default `s_client` prints the error but exits `0`!). |
| `</dev/null` | EOF stdin | Closes input immediately after the handshake so `s_client` does not hang waiting for interactive typing. |

#### E. Engineering Decision Analysis
- **Always add `-verify_return_error` in scripts**: Without it, `openssl s_client` returns exit `0` even on `Verify return code: 20 (unable to get local issuer certificate)`.

#### F. I/O Semantics
- **Output (`stdout`)**: Full certificate chain, negotiated TLS version (`TLSv1.3`), cipher suite, and `Verify return code: 0 (ok)`.

#### G. Reproducible Execution & Observation
```bash
openssl s_client -connect int-mail.nusantara.id:389 -starttls ldap -verify_return_error </dev/null 2>/dev/null | grep "Verify return code"
```

#### H. Variations & Counterexamples
- **StartTLS testing**: Add `-starttls ldap`, `-starttls smtp`, or `-starttls imap` for protocols that upgrade plaintext connections.
- **Counterexample**: Omitting `-servername` when testing SNI-based HAProxy/Nginx virtual hosts causes the server to return its default certificate or fail the handshake.

#### I. Verification & Troubleshooting
- Look for `Verify return code: 0 (ok)` at the bottom of output. Non-zero codes (`18` = self-signed, `19` = self-signed in chain, `20` = missing issuer, `62` = hostname mismatch) pinpoint the exact fault.

#### J. Discovery & Transfer
- `man 1 openssl-s_client`.

---

## H. Configuration Anatomy: `openssl.cnf` Grammar

OpenSSL uses an **INI-style** configuration grammar with section-pointer indirection.

### 1. Character-Level Grammar
```ini
# '#' starts a comment anywhere on a line
[ req ]                          # '[' and ']' delimit section headers
default_bits        = 4096       # '=' assigns key-value; surrounding spaces ignored
prompt              = no
default_md          = sha256
distinguished_name  = dn         # Value 'dn' points to section [ dn ]
x509_extensions     = v3_ca      # Value 'v3_ca' points to section [ v3_ca ]

[ v3_ca ]
subjectKeyIdentifier   = hash
authorityKeyIdentifier = keyid:always,issuer   # ':' separates option modifiers; ',' separates list items
basicConstraints       = critical, CA:TRUE    # 'critical' is a comma-separated flag
keyUsage               = critical, keyCertSign, cRLSign

[ v3_req ]
subjectAltName         = @alt_names           # '@' dereferences a named sub-section

[ alt_names ]
DNS.1 = www.nusantara.id         # '.' creates indexed keys because INI keys must be unique!
DNS.2 = www.int.nusantara.id
```

| Character / Token | Exact Syntactic Role | Common Trap |
| :--- | :--- | :--- |
| `[` and `]` | **Section header delimiters** (`[ req ]`, `[ v3_req ]`). | Typo in section name causes silent fallback or `error loading section`. |
| `=` | **Key-value assignment**. Whitespace around `=` is stripped. | Missing `=` causes syntax error on config load. |
| `#` | **Comment marker**. Everything after `#` on the line is ignored. | Using `#` inside a DN value without quoting. |
| `@` | **Section reference prefix** (`subjectAltName = @alt_names`). Tells OpenSSL to read all keys in `[ alt_names ]`. | Writing `subjectAltName = alt_names` (missing `@`) treats `alt_names` as a literal string and fails! |
| `.` | **Indexed key suffix** (`DNS.1`, `DNS.2`, `IP.1`). Required because INI parsers overwrite duplicate keys (`DNS = a` then `DNS = b` keeps only `b`). | Writing `DNS = host1` and `DNS = host2` silently drops `host1`! |
| `,` | **List separator** for multi-value extensions (`critical, CA:TRUE` or `digitalSignature, keyEncipherment`). | Missing `,` after `critical` (`critical CA:TRUE`) fails X.509v3 parsing. |
| `:` | **Type/modifier separator** (`CA:TRUE`, `keyid:always`, `DNS:www.nusantara.id`). | Using `=` instead of `:` inside extension values (`CA=TRUE` is invalid). |
| `/` | **Subject DN delimiter** in CLI `-subj "/C=ID/O=Nusantara/CN=..."`. | Must start with `/` and escape literal `/` as `\/`. |
| `$` / `${ENV::VAR}` | **Variable expansion** from current section, `[ default ]`, or environment. | Unset `$VAR` aborts OpenSSL unless defined in `[ default ]`. |

### 2. Semantic Level: Parser Lifecycle, Scope & Security
1. **Parser Lifecycle**: OpenSSL loads the `-config` file (or `/etc/ssl/openssl.cnf` by default), reads the command-specific section (`[ req ]`), follows pointer keys (`distinguished_name`, `x509_extensions`), and encodes each extension into ASN.1 DER OIDs.
2. **Scope & Precedence**: CLI flags (`-days`, `-sha256`, `-extensions`, `-subj`) **override** values in `openssl.cnf`. Crucially, `openssl x509 -req` **ignores** extensions embedded in a CSR unless you explicitly pass `-extfile` and `-extensions`.
3. **Validation**: Always inspect generated artifacts with `openssl req -text -noout` and `openssl x509 -text -noout` to confirm SANs and `critical` flags actually landed in the DER output.
4. **Reload/Restart**: `openssl` CLI reads config once per invocation. However, **daemons** (`nginx`, `haproxy`, `slapd`, `dovecot`, `postfix`) cache certificates in memory at startup—after rotating `.pem`/`.key` files, you must **reload or restart** the daemon.
5. **Security**: Private key directories (`/opt/grading/ca/private`) must be `chmod 700` and keys `chmod 600`. Leaf certificates must always carry `basicConstraints = critical, CA:FALSE`.

##### Directive-by-Directive Engineering Breakdown (`openssl.cnf` Profiles)

1. **`default_bits = 4096` / `2048`**
   - **What it controls:** Sets the RSA modulus bit length generated by `openssl req -newkey rsa:<bits>`.
   - **Operational meaning:** 4096 bits is the standard for long-lived Certificate Authorities (10-year root); 2048 bits is standard for leaf services to balance cryptographic resistance with CPU performance during TLS handshakes.
   - **Failure effect:** Modulus lengths under 2048 bits are rejected outright by modern TLS clients (OpenSSL 3.0, modern browsers) with `EE_KEY_TOO_SMALL`.

2. **`prompt = no`**
   - **What it controls:** Instructs OpenSSL whether to prompt interactively for DN fields on the terminal.
   - **Operational meaning:** With `prompt = no`, OpenSSL strictly reads values defined in the referenced `[ dn ]` section. In automated pipelines and LKS competition environments, this eliminates human typing errors and hanging subshells.
   - **Failure effect:** If set to `no` without defining mandatory DN attributes in `[ dn ]`, generation aborts with `error, no objects specified in config file`.

3. **`default_md = sha256`**
   - **What it controls:** The cryptographic hashing algorithm used to compute certificate digital signatures.
   - **Operational constraint:** MD5 and SHA-1 are cryptographically broken and rejected by modern daemons (`SEC_E_CERT_EXPIRED` or signature failure). SHA-256 (`sha256`) is the mandatory baseline across Debian 12.

4. **`basicConstraints = critical, CA:TRUE` vs `CA:FALSE`**
   - **What it controls:** The fundamental X.509v3 extension indicating whether the certificate subject can issue child certificates.
   - **The `critical` flag:** Signals to the TLS validation engine that this extension is non-negotiable. If a client does not understand `basicConstraints`, it must immediately terminate the handshake.
   - **Security mechanism:** For the Root CA, `CA:TRUE` allows it to sign subordinate certificates. For all leaf certificates (Nginx, HAProxy, Mail, LDAP), `CA:FALSE` is mandatory.
   - **THE FATAL SECURITY BREACH:** If a server leaf certificate is mistakenly issued with `CA:TRUE`, an attacker possessing that server's private key could act as a rogue CA and forge trusted certificates for any domain on the Internet!

5. **`keyUsage = critical, digitalSignature, keyEncipherment`**
   - **What it controls:** Cryptographic purpose restrictions for the public key.
   - **Clause analysis:**
     - `digitalSignature`: Authorizes the key for ECDHE/DHE ephemeral key exchange signatures and client authentication.
     - `keyEncipherment`: Authorizes the public key to decrypt symmetric session keys directly (classic RSA handshake).
     - `keyCertSign, cRLSign` (CA profile): Authorizes signing child certificates and Certificate Revocation Lists. Must **never** be assigned to leaf certificates.

6. **`extendedKeyUsage = serverAuth, clientAuth`**
   - **What it controls:** Modern application-level role restrictions (RFC 5280).
   - **Operational meaning:** `serverAuth` allows the certificate to authenticate TLS web/mail servers. `clientAuth` allows the key to authenticate clients (used in mutual TLS and OpenVPN).
   - **Failure effect:** If `extendedKeyUsage` specifies only `clientAuth`, web browsers connecting to Nginx or HAProxy will immediately abort with `ERR_CERT_COMMON_NAME_INVALID` or `CERT_E_ROLE_NOT_AUTHORIZED`.

7. **`subjectAltName = @alt_names`**
   - **What it controls:** Points to the SAN definition block (RFC 6125).
   - **Deprecation of Common Name (CN):** Modern TLS clients and browsers completely ignore the legacy Subject `CN` for hostname verification. Verification relies **exclusively** on `subjectAltName` entries.
   - **Indexed key rule:** INI parsers overwrite identical keys. You must write `DNS.1 = ...`, `DNS.2 = ...`, and `IP.1 = ...` with distinct sequential numeric suffixes.

---

#### Meaningful Variations & Troubleshooting

- **Multi-domain SAN configuration:** A single certificate can secure both public and internal services by listing `DNS.1 = www.nusantara.id`, `DNS.2 = mail.nusantara.id`, and `IP.1 = 10.0.1.10`.
- **Pre-flight Certificate Verification:** Always verify an issued certificate against the CA chain before deploying:
  `openssl verify -CAfile /opt/grading/ca/ca.pem /opt/grading/ca/certs/web-lb.cert.pem`

| Misconfiguration Pattern | Failure Type | Observable Error / Symptom | Root Cause & Exact Fix |
| :--- | :--- | :--- | :--- |
| Missing `@alt_names` in signing step | Missing SAN | Browser: `NET::ERR_CERT_COMMON_NAME_INVALID` | `openssl x509 -req` executed without `-extfile` and `-extensions`. Fix: Always pass `-extfile openssl-ca.cnf -extensions v3_req`. |
| Private Key / Cert Modulus Mismatch | TLS Handshake Crash | `error:0B080074:x509 certificate routines:X509_check_private_key:key values mismatch` | The `.crt` was signed using a different `.key` file. Fix: Verify matching md5 hashes: `openssl rsa -noout -modulus -in server.key \| md5sum` vs `openssl x509 -noout -modulus -in server.crt \| md5sum`. |
| Self-signed certificate in leaf position | Untrusted Authority | `Verify return code: 18 (self-signed certificate)` | Service presenting root CA or self-generated test cert. Fix: Issue leaf cert signed by `ca.key` and trust `ca.pem`. |
| Root CA missing from system trust store | Untrusted Issuer | `Verify return code: 20 (unable to get local issuer certificate)` | `/usr/local/share/ca-certificates/` missing `ca.pem`. Fix: Copy `ca.pem` to `/usr/local/share/ca-certificates/nusantara-ca.crt` and run `update-ca-certificates`. |

---

## I. Guided Implementation

### Lesson 1: Prepare CA Directory on `int-mail.nusantara.id`
```bash
sudo mkdir -p /opt/grading/ca/private
sudo chmod 700 /opt/grading/ca/private
```

### Lesson 2: Generate Nusantara Root CA (`/opt/grading/ca/ca.pem`)
> [!NOTE]
> **Design Choice**: We use `openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:4096` for the Root CA (10-year `3650`-day lifetime) and `2048`-bit RSA for leaf certificates (`825`-day lifetime). RSA ensures 100% compatibility across Postfix, Dovecot, OpenLDAP, Nginx, and HAProxy on Debian 12.

Create `/opt/grading/ca/openssl-ca.cnf` (from Section H), then generate the 4096-bit key and self-signed Root CA:
```bash
sudo openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:4096 -out /opt/grading/ca/private/ca.key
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
sudo openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out /opt/grading/ca/private/web.key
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
sudo openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out /opt/grading/ca/private/mail.key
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
> [!IMPORTANT]
> **Debian 12 Pitfall**: `update-ca-certificates` **strictly ignores** files without a `.crt` extension in `/usr/local/share/ca-certificates/`. Always rename `ca.pem` → `nusantara-ca.crt`.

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
