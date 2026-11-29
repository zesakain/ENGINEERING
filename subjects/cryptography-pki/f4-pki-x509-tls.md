# F4: Public Key Infrastructure (PKI), X.509v3, and TLS

**Domain:** F — DNS, DHCP, Time Sync, Cryptography & PKI  
**Status:** Complete  
**Prerequisites:** F3 Cryptography Foundations (RSA/ECC, hashes, digital signatures, ECDHE, AEAD), TCP/IP networking, DNS.

---

## 1. Introduction and Problem Definition

### What PKI, X.509, and TLS Are
1. **PKI (Public Key Infrastructure):** The organizational, cryptographic, and operational framework that binds public keys to verified identities (hostnames, users, services) through digital certificates issued by trusted authorities.
2. **X.509v3 (RFC 5280):** The standardized binary/text certificate format encoding an entity's identity, public key, validity period, constraints, and the issuer's cryptographic signature.
3. **TLS (Transport Layer Security, RFC 8446):** The cryptographic protocol that uses PKI/X.509 to authenticate endpoints and establish an encrypted, integrity-protected channel over TCP.

### The Problem They Solve
Symmetric encryption and Diffie-Hellman key exchange alone cannot tell you *who* is on the other end of a TCP socket. An active Man-in-the-Middle (MITM) attacker can intercept a raw ECDHE exchange and impersonate `api.bank.com`. PKI solves **identity binding at internet scale**: instead of every client pre-storing millions of server public keys, clients trust a small set of **Root Certificate Authorities (CAs)** and cryptographically verify chains of signatures down to any leaf certificate.

---

## 2. History and Terminology

### Historical Evolution
- **1988 (X.509v1) → 1996 (X.509v3):** Added extensible fields (`SAN`, `Basic Constraints`, `Key Usage`) required for internet-scale HTTPS.
- **1995 (SSL 3.0) → 1999 (TLS 1.0) → 2008 (TLS 1.2, RFC 5246):** Standardized internet transport security; TLS 1.0/1.1 are now deprecated/prohibited (RFC 8996).
- **2018 (TLS 1.3, RFC 8446):** Removed legacy/broken primitives (static RSA key transport, CBC, SHA-1, RC4), cut handshake latency to **1-RTT** (0-RTT resumption), and encrypted all handshake messages after `ServerHello` (including the server certificate).

### Canonical Vocabulary
| Term | Definition |
| :--- | :--- |
| **Root CA** | Top-level trust anchor; self-signed certificate kept **offline** (air-gapped/HSM) to sign Intermediate CAs. |
| **Intermediate CA** | Online/operational CA signed by the Root CA that issues end-entity (leaf) certificates, limiting blast radius if compromised. |
| **CSR** | Certificate Signing Request (PKCS #10, RFC 2986) — unsigned bundle containing the applicant's public key, Subject/SANs, and proof-of-possession signature. |
| **ASN.1 / DER / PEM** | Abstract Syntax Notation One (schema); Distinguished Encoding Rules (canonical binary wire format); Privacy-Enhanced Mail (Base64-encoded DER wrapped in `-----BEGIN ...-----` headers, RFC 7468). |
| **SAN** | Subject Alternative Name — X.509 extension listing valid DNS names and IPs. Modern browsers/TLS clients **ignore** the legacy `CN` (Common Name) and validate **only** `SAN`. |
| **CRL** | Certificate Revocation List — signed list of revoked serial numbers published periodically by a CA. |
| **OCSP / Stapling** | Online Certificate Status Protocol (RFC 6960) — real-time revocation query; **OCSP Stapling** (RFC 6066) lets the *server* cache and attach the CA's signed OCSP response during the TLS handshake. |
| **SNI** | Server Name Indication — TLS client extension sending the target hostname in `ClientHello` so multi-tenant servers select the right certificate. |

---

## 3. Fundamentals

### 3.1 X.509v3 Certificate Structure & Key Extensions (RFC 5280)
Every X.509v3 certificate contains `tbsCertificate` (to-be-signed), `signatureAlgorithm`, and `signatureValue`:
- **Core Fields:** Version (`v3` = integer `2`), Serial Number (unique per CA), Signature Algorithm (`ecdsa-with-SHA256`, `sha256WithRSAEncryption`), Issuer DN, Validity (`notBefore`, `notAfter`), Subject DN, `SubjectPublicKeyInfo`.
- **Critical Extensions:**
  - **Basic Constraints:** `CA:TRUE` (with optional `pathlen:0` preventing sub-CAs) vs `CA:FALSE` for leaf certificates. **Must be marked `critical`.**
  - **Key Usage (KU):** Cryptographic purpose of the key (`digitalSignature`, `keyEncipherment` for servers; `keyCertSign`, `cRLSign` for CAs).
  - **Extended Key Usage (EKU):** Application-level purpose (`serverAuth`, `clientAuth`, `codeSigning`, `emailProtection`).
  - **Subject Alternative Name (SAN):** `DNS:app.example.com, IP:10.10.1.20`. Mandatory for TLS server validation.
  - **Authority Key Identifier (AKI) & Subject Key Identifier (SKI):** Key hashes linking child certificates to their exact parent CA key.

### 3.2 Trust Chain Verification
A TLS client validates a server's certificate chain from leaf -> intermediate(s) -> locally trusted Root CA:
1. **Signature check:** Verify each certificate's signature using its issuer's public key.
2. **Validity window:** Current UTC time is between `notBefore` and `notAfter`.
3. **Constraints & Purpose:** Intermediates have `CA:TRUE` and `keyCertSign`; leaf has `CA:FALSE` and `EKU=serverAuth`.
4. **Hostname match:** Target hostname matches an entry in leaf `SAN`.
5. **Revocation:** Certificate is not listed in CRL or marked `revoked` via OCSP.

---

## 4. Architecture

### 4.1 Two-Tier CA Hierarchy
```mermaid
flowchart TD
    Root["Offline Root CA\n(CA:TRUE, Self-Signed, Air-Gapped)"] -->|"Signs"| Int["Intermediate CA\n(CA:TRUE, pathlen:0)"]
    Int -->|"Issues Leaf Certs"| Web["web01.example.com\n(CA:FALSE, EKU:serverAuth)"]
    Int -->|"Issues Leaf Certs"| Client["svc-api (mTLS)\n(CA:FALSE, EKU:clientAuth)"]
```

### 4.2 TLS 1.2 vs. TLS 1.3 Handshake

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server

    Note over C,S: TLS 1.3 (1-RTT Handshake)
    C->>S: ClientHello (TLS 1.3, CipherSuites, KeyShare[X25519], SNI)
    S-->>C: ServerHello (Selected Cipher, KeyShare[X25519])
    Note over C,S: Both derive Handshake Keys (ECDHE)
    S-->>C: {EncryptedExtensions, Certificate, CertificateVerify, Finished}
    C->>S: {Finished}
    Note over C,S: Application Data (AES-256-GCM / ChaCha20-Poly1305)
```

| Feature | TLS 1.2 (RFC 5246) | TLS 1.3 (RFC 8446) |
| :--- | :--- | :--- |
| **Handshake Latency** | 2-RTT | **1-RTT** (0-RTT optional with PSK) |
| **Key Exchange** | RSA (no FS), DHE, ECDHE | **Ephemeral only** (`ECDHE` / `DHE` — mandatory Forward Secrecy) |
| **Certificate Privacy** | Sent in cleartext | **Encrypted** inside handshake |
| **Cipher Suites** | Specifies KEX + Auth + Bulk + Hash (`TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384`) | Specifies **AEAD + HKDF Hash only** (`TLS_AES_256_GCM_SHA384`, `TLS_CHACHA20_POLY1305_SHA256`, `TLS_AES_128_GCM_SHA256`) |

---

## 5. Internal Mechanisms

### 5.1 PEM vs. DER Encoding
- **DER:** Raw binary ASN.1 TLV (Tag-Length-Value) structure (`.der`, `.crt`). Used natively in wire protocols (TLS handshake).
- **PEM:** Base64-encoded DER wrapped in `-----BEGIN CERTIFICATE-----` / `-----END CERTIFICATE-----` (`.pem`, `.crt`, `.key`). Note that **fullchain** PEM files concatenate `Leaf` followed by `Intermediate(s)` in order (never include the Root CA in server chains—clients already hold Roots locally).

### 5.2 Linux OS Trust Store Mechanisms
Applications (`curl`, `apt`, `dnf`, `openssl`, Go, Python) read a system-wide CA bundle compiled from administrator-placed trust anchors:
- **Debian/Ubuntu:** Place `.crt` (PEM format!) in `/usr/local/share/ca-certificates/`, run `update-ca-certificates` -> rebuilds `/etc/ssl/certs/ca-certificates.crt` and `/etc/ssl/certs/` hash symlinks (`c_rehash`).
- **RHEL/Rocky/AlmaLinux:** Place `.crt`/`.pem` in `/etc/pki/ca-trust/source/anchors/`, run `update-ca-trust extract` -> rebuilds `/etc/pki/tls/certs/ca-bundle.crt` and `/etc/pki/ca-trust/extracted/`.

---

## 6. Dependencies

| Dependency | Reason Required |
| :--- | :--- |
| **Accurate System Time (`chronyd`)** | X.509 `notBefore`/`notAfter` and OCSP `thisUpdate`/`nextUpdate` fail immediately on clock skew. |
| **DNS / SNI** | Hostname validation matches `SAN` against the DNS name requested by the client. |
| **OS Trust Store (`ca-certificates`)** | Supplies trusted Root CAs to validate peer certificates. |
| **Private Key Protection (`0600` / HSM)** | Compromise of a CA or leaf private key invalidates the entire trust guarantee. |

---

## 7. Command-Line Interface (13-Dimension Analysis)

### `openssl` (PKI & TLS Subcommands: `req`, `x509`, `verify`, `s_client`)
1. **Binary identity:** `/usr/bin/openssl` — package `openssl` (Debian/Ubuntu and RHEL-family).
2. **Purpose & problem solved:** Generates keys/CSRs, signs and inspects X.509 certificates, verifies trust chains, and probes live TLS endpoints.
3. **Syntax grammar:** `openssl <subcommand> [options]`
4. **Options & modifiers:**
   - `openssl req -new -key server.key -out server.csr -config csr.cnf`: Creates PKCS#10 CSR.
   - `openssl x509 -in cert.pem -text -noout`: Decodes and prints all X.509 fields and extensions.
   - `openssl x509 -in cert.pem -noout -dates -subject -issuer -ext subjectAltName`: Quick inspection.
   - `openssl verify -CAfile root.pem -untrusted intermediate.pem leaf.pem`: Validates chain offline.
   - `openssl s_client -connect example.com:443 -servername example.com -showcerts -status`: Connects to TLS server, sends SNI, prints full certificate chain, negotiated TLS version/cipher, and OCSP stapled response (`-status`).
5. **Input:** PEM/DER files, `openssl.cnf`, TCP socket (`s_client`).
6. **Output:** `stdout` decoded certificate/TLS session; `stderr` TLS alerts and verify errors.
7. **Side effects:** `req`/`x509` write files when `-out` is given; `s_client` is network-active, read-only.
8. **Permissions:** Unprivileged user (root only if reading `/etc/ssl/private/*.key`).
9. **Exit status:** `0` = success (note: `s_client` returns `0` even on cert verification failure—always check `Verify return code:`!).
10. **Verification:** Check `Verify return code: 0 (ok)` in `openssl s_client` output and `OK` in `openssl verify`.
11. **Error diagnosis:**
    - `unable to get local issuer certificate` -> Missing Intermediate CA in server chain or missing Root in trust store.
    - `certificate has expired` -> Past `notAfter` or local clock is wrong.
    - `self-signed certificate in certificate chain` -> Server sent untrusted Root CA.
12. **Discovery:** `man 1 openssl-req`, `man 1 openssl-x509`, `man 1 openssl-s_client`, `man 1 openssl-verify`.
13. **Distribution/version notes:** OpenSSL 3.x defaults to `SHA-256`; `-addext "subjectAltName=DNS:..."` works cleanly on OpenSSL 1.1.1+ without needing a separate config file for simple CSRs.

---

## 8. Configuration Language (`openssl.cnf`)

- **Parser:** Read by `openssl req`, `openssl ca`, and `libcrypto` initialization.
- **Lexical Structure:** INI-style `[section]` headers, `key = value` pairs, `#` comments, `$ENV::VAR` variable expansion.
- **Scope & Precedence:** `[req]` references `distinguished_name` and `req_extensions`; `[ca]` references `default_ca` section (`policy`, `x509_extensions`).

```ini
[req]
default_bits       = 2048
prompt             = no
default_md         = sha256
req_extensions     = v3_req
distinguished_name = dn

[dn]
O  = Example Corp
CN = app01.lab.internal

[v3_req]
basicConstraints = critical, CA:FALSE
keyUsage         = critical, digitalSignature, keyEncipherment
extendedKeyUsage = serverAuth
subjectAltName   = @alt_names

[alt_names]
DNS.1 = app01.lab.internal
DNS.2 = app01
IP.1  = 10.10.1.20
```

---

## 9. Installation and Implementation

### Debian / Ubuntu vs. RHEL-Family Comparison
| Aspect | Debian / Ubuntu | RHEL / Rocky / AlmaLinux |
| :--- | :--- | :--- |
| **System Certs Dir** | `/etc/ssl/certs/` & `/etc/ssl/private/` (`ssl-cert` group) | `/etc/pki/tls/certs/` & `/etc/pki/tls/private/` |
| **Local Trust Anchors** | `/usr/local/share/ca-certificates/*.crt` | `/etc/pki/ca-trust/source/anchors/*.crt` |
| **Trust Update Command** | `update-ca-certificates` | `update-ca-trust extract` |
| **OpenSSL Config** | `/etc/ssl/openssl.cnf` | `/etc/pki/tls/openssl.cnf` |

### Manual Two-Tier CA & Leaf Issuance Workflow
1. **Generate Offline Root CA (ECDSA P-384):**
   ```bash
   openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-384 -out rootCA.key
   chmod 600 rootCA.key
   openssl req -x509 -new -key rootCA.key -sha384 -days 3650 -out rootCA.crt \
     -subj "/O=Lab Root CA/CN=Lab Root CA" \
     -addext "basicConstraints=critical,CA:TRUE" \
     -addext "keyUsage=critical,keyCertSign,cRLSign"
   ```
2. **Generate & Sign Intermediate CA (`pathlen:0`):**
   ```bash
   openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out intCA.key
   openssl req -new -key intCA.key -out intCA.csr -subj "/O=Lab Intermediate CA/CN=Lab Int CA"
   openssl x509 -req -in intCA.csr -CA rootCA.crt -CAkey rootCA.key -CAcreateserial \
     -out intCA.crt -days 1825 -sha384 \
     -extfile <(printf "basicConstraints=critical,CA:TRUE,pathlen:0\nkeyUsage=critical,keyCertSign,cRLSign\nsubjectKeyIdentifier=hash\nauthorityKeyIdentifier=keyid:always,issuer")
   ```
3. **Generate Leaf Key, CSR, and Sign with SAN:**
   ```bash
   openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out app01.key
   openssl req -new -key app01.key -out app01.csr -config app01-csr.cnf
   openssl x509 -req -in app01.csr -CA intCA.crt -CAkey intCA.key -CAcreateserial \
     -out app01.crt -days 90 -sha256 -copy_extensions copyall
   cat app01.crt intCA.crt > app01-fullchain.pem
   ```
4. **Install Root CA into OS Trust Store:** Copy `rootCA.crt` to the distro anchor path and run `update-ca-certificates` (Debian) or `update-ca-trust extract` (RHEL).

---

## 10. Verification

- **Offline chain check:** `openssl verify -CAfile rootCA.crt -untrusted intCA.crt app01.crt` -> `app01.crt: OK`.
- **Key-to-cert modulus/pubkey match:**
  `diff <(openssl pkey -in app01.key -pubout) <(openssl x509 -in app01.crt -pubkey -noout)` (empty diff = match).
- **Live TLS check:**
  `openssl s_client -connect 10.10.1.20:443 -servername app01.lab.internal </dev/null` -> verify `Protocol : TLSv1.3`, `Cipher : TLS_AES_256_GCM_SHA384`, and `Verify return code: 0 (ok)`.

---

## 11. Troubleshooting

### 10-Step Diagnostic Method
1. Verify TCP reachability (`nc -vz host 443`).
2. Probe TLS handshake with SNI (`openssl s_client -connect host:443 -servername host`).
3. Check `Verify return code` and `depth=` chain order.
4. Inspect leaf `SAN` (`openssl x509 -noout -ext subjectAltName`)—never rely on `CN`.
5. Check `notBefore`/`notAfter` against `date -u`.
6. Verify the server sends `Leaf + Intermediate` (not Leaf alone, and not Root).
7. Verify OS trust store contains the Root CA (`trust list` on RHEL or `/etc/ssl/certs/` on Debian).
8. Check `Basic Constraints` (`CA:TRUE` on intermediates, `CA:FALSE` on leaf) and `EKU` (`serverAuth` / `clientAuth`).
9. Check OCSP/CRL reachability if clients enforce strict revocation.
10. Verify private key permissions and SELinux/AppArmor context (`httpd_t` / `ssl_cert_t`).

---

## 12. Security

- **Offline Root CA:** Never keep `rootCA.key` on a networked server. Keep it encrypted on an air-gapped HSM/smartcard.
- **Short Leaf Lifetimes & Automation:** Issue 47–90 day leaf certificates and automate rotation via **ACME (RFC 8555)** (`certbot`, `step-ca`, HashiCorp Vault PKI) so revocation is rarely needed.
- **TLS Hardening:** Disable TLS 1.0/1.1/1.2-RSA-key-transport; enforce TLS 1.3 + strong TLS 1.2 ECDHE-AEAD suites; enable **OCSP Stapling** and **HSTS**.
- **Mutual TLS (mTLS):** Require `clientAuth` certificates for zero-trust service-to-service authentication.

---

## 13. Advanced Engineering

- **Automated Internal PKI:** Deploy **Smallstep `step-ca`** or **HashiCorp Vault PKI** as an Intermediate CA exposing an internal ACME endpoint, allowing servers and Kubernetes (`cert-manager`) to renew short-lived (24h–7d) mTLS/TLS certificates automatically without human intervention.
- **Certificate Transparency (CT, RFC 9162):** Public WebPKI CAs log all issued certificates to append-only Merkle-tree CT logs, allowing domain owners to detect unauthorized/misissued certificates in real time.

---

## 14. Practical Laboratory (Fault-Injected)

1. **Learning Objective:** Build a two-tier CA (`Root -> Intermediate -> Leaf`), serve TLS via `openssl s_server` or Nginx, trust the Root in the OS store, and diagnose injected PKI faults.
2. **Required Environment:** One Linux VM/container with `openssl` and `curl`.
3. **Tasks:**
   - Create `rootCA`, `intCA`, and `app01` leaf cert (`SAN=DNS:app01.lab.internal`).
   - Install `rootCA.crt` into the OS trust store.
   - Start a test TLS listener: `openssl s_server -accept 8443 -cert app01-fullchain.pem -key app01.key -WWW`.
   - Test with `curl -v --resolve app01.lab.internal:8443:127.0.0.1 https://app01.lab.internal:8443/`.
4. **Failure Scenarios (Fault Injection):**
   - *Fault A (Missing Intermediate):* Restart `s_server` using only `app01.crt` instead of `app01-fullchain.pem`.
   - *Fault B (SAN Mismatch):* Connect to `https://wrongname.lab.internal:8443/`.
   - *Fault C (Wrong EKU):* Re-sign leaf with `extendedKeyUsage = codeSigning` (omitting `serverAuth`).
5. **Systematic Troubleshooting:** Run `openssl s_client` for each fault; observe `unable to get local issuer certificate` (Fault A), `Hostname mismatch` (Fault B), and `unsupported certificate purpose` (Fault C).
6. **Cleanup & Recovery:** Restore `app01-fullchain.pem` and valid `serverAuth` leaf, remove test Root CA from OS trust store when finished, and re-run `update-ca-certificates` / `update-ca-trust extract`.

---

## 15. Assessment

| Level | Assessment Task |
| :--- | :--- |
| **Level 1 (Recall)** | Distinguish DER from PEM, and explain the roles of `Basic Constraints`, `SAN`, and `EKU`. |
| **Level 2 (Comprehension)** | Compare TLS 1.2 and TLS 1.3 handshakes in terms of round-trips, certificate privacy, and Forward Secrecy. |
| **Level 3 (Application)** | Generate a CSR with multiple SANs and sign it with an Intermediate CA using `openssl`. |
| **Level 4 (Analysis)** | Diagnose why `curl` fails with `SSL certificate problem: unable to get local issuer certificate` when the Root CA is already in the OS trust store. |
| **Level 5 (Synthesis)** | Design an automated internal mTLS PKI using an offline Root CA, Vault/step-ca Intermediate, ACME renewal, and OCSP stapling. |

---

## 16. References

- Cooper, D., et al., **RFC 5280**: *Internet X.509 Public Key Infrastructure Certificate and Certificate Revocation List (CRL) Profile*, IETF, 2008.
- Nystrom, M., & Kaliski, B., **RFC 2986**: *PKCS #10: Certification Request Syntax Specification Version 1.7*, IETF, 2000.
- Josefsson, S., & Leonard, S., **RFC 7468**: *Textual Encodings of PKIX, PKCS, and CMS Structures*, IETF, 2015.
- Santesson, S., et al., **RFC 6960**: *X.509 Internet Public Key Infrastructure Online Certificate Status Protocol - OCSP*, IETF, 2013.
- Eastlake, D., **RFC 6066**: *Transport Layer Security (TLS) Extensions: Extension Definitions*, IETF, 2011.
- Dierks, T., & Rescorla, E., **RFC 5246**: *The Transport Layer Security (TLS) Protocol Version 1.2*, IETF, 2008.
- Rescorla, E., **RFC 8446**: *The Transport Layer Security (TLS) Protocol Version 1.3*, IETF, 2018.
- Barnes, R., et al., **RFC 8555**: *Automatic Certificate Management Environment (ACME)*, IETF, 2019.
- Linux man-pages & OpenSSL docs: `openssl(1)`, `openssl-req(1)`, `openssl-x509(1)`, `openssl-s_client(1)`, `update-ca-certificates(8)`, `update-ca-trust(8)`.
