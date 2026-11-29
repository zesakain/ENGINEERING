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
Symmetric encryption and Diffie-Hellman key exchange alone cannot tell you *who* is on the other end of a TCP socket. An active Man-in-the-Middle (MITM) attacker can intercept a raw ECDHE exchange, negotiate separate keys with client and server, and impersonate `api.bank.com`. PKI solves **identity binding at internet scale**: instead of every client pre-storing millions of server public keys, clients trust a small set of **Root Certificate Authorities (CAs)** (~100–150 in OS/browser trust stores) and cryptographically verify chains of signatures down to any leaf certificate.

---

## 2. History and Terminology

### Historical Evolution
- **1988 (X.509v1) → 1996 (X.509v3):** Added extensible fields (`SAN`, `Basic Constraints`, `Key Usage`) required for internet-scale HTTPS.
- **1995 (SSL 3.0) → 1999 (TLS 1.0) → 2008 (TLS 1.2, RFC 5246):** Standardized internet transport security; SSL 2.0/3.0 and TLS 1.0/1.1 are now deprecated/prohibited (RFC 8996).
- **2018 (TLS 1.3, RFC 8446):** Removed legacy/broken primitives (static RSA key transport, CBC, SHA-1, RC4), cut handshake latency to **1-RTT** (0-RTT optional with PSK), and encrypted all handshake messages after `ServerHello` (including the server certificate).

### Public Key Infrastructure Architecture and Trust Delegation

Rather than memorizing isolated acronyms, investigate how mathematical signatures construct a planetary chain of trust:
- **Hierarchical Trust Anchors (Root and Intermediate CAs)**: Trust begins with a self-signed **Root Certificate Authority (CA)** whose public key is pre-installed in operating system and browser trust stores. To prevent catastrophic compromise, Root CAs are kept completely **offline** (air-gapped or locked in hardware security modules). They sign operational **Intermediate CAs**, which issue short-lived leaf certificates to web servers and mail gateways, confining blast radius if an operational server is breached.
- **Proof-of-Possession via Certificate Signing Requests (`CSR`)**: When an administrator requests a certificate, they generate a private key locally and construct an unsigned Certificate Signing Request (`CSR`, PKCS #10, RFC 2986). The CSR packages the applicant's public key, Subject attributes, requested Subject Alternative Names, and a digital signature created with the private key proving ownership without exposing it.
- **Data Serialization (`ASN.1`, `DER`, `PEM`)**: X.509 structures are formally defined using Abstract Syntax Notation One (`ASN.1`). When serialized to binary for storage or network transmission, they use Distinguished Encoding Rules (`DER`). To make these binary blobs safe for transmission across text protocols and configuration files, DER is Base64-encoded and wrapped in human-readable ASCII armor headers (`-----BEGIN CERTIFICATE-----`), known as Privacy-Enhanced Mail (`PEM`, RFC 7468).
- **Modern Identity Validation (`SAN` vs. `CN`)**: Historically, certificates bound identity to the Subject Common Name (`CN`). Modern web browsers and TLS implementations strictly enforce RFC 6125: **they completely ignore the `CN` field** and validate server hostnames exclusively against the Subject Alternative Name (`SAN`) extension.
- **Revocation and Revocation Proofs (`CRL` & `OCSP Stapling`)**: When a private key is compromised, the issuing CA publishes Certificate Revocation Lists (`CRL`) or responds to real-time Online Certificate Status Protocol (`OCSP`, RFC 6960) queries. Because client-side OCSP lookups introduce latency and privacy leaks, production servers deploy **OCSP Stapling** (RFC 6066), caching the CA's signed timestamped OCSP response and attaching it directly into the TLS handshake.
- **Multi-Tenant Server Dispatch (`SNI`)**: In modern cloud hosting where dozens of domains share a single IPv4 address, the client includes the requested domain name in the TLS `ClientHello` via the Server Name Indication (`SNI`) extension. This allows reverse proxies like Nginx and HAProxy to present the matching leaf certificate before the encrypted channel is established.

---

## 3. Fundamentals

### 3.1 X.509v3 Certificate Structure & Key Extensions (RFC 5280)
Every X.509v3 certificate contains three top-level ASN.1 fields: `tbsCertificate` (to-be-signed payload), `signatureAlgorithm`, and `signatureValue` (the issuer's signature over `tbsCertificate`):
- **Core Fields:** Version (`v3` = integer `2`), Serial Number (unique per CA), Signature Algorithm (`ecdsa-with-SHA256`, `sha256WithRSAEncryption`), Issuer DN, Validity (`notBefore`, `notAfter`), Subject DN, `SubjectPublicKeyInfo`.
- **Critical Extensions:**
  - **Basic Constraints:** `CA:TRUE` (with optional `pathlen:0` preventing sub-CAs) vs `CA:FALSE` for leaf certificates. **Must be marked `critical`** so an attacker cannot use a leaf certificate to sign rogue sub-certificates.
  - **Key Usage (KU):** Cryptographic purpose of the key (`digitalSignature`, `keyEncipherment` for servers; `keyCertSign`, `cRLSign` for CAs).
  - **Extended Key Usage (EKU):** Application-level purpose (`serverAuth`, `clientAuth`, `codeSigning`, `emailProtection`).
  - **Subject Alternative Name (SAN):** `DNS:app.example.com, IP:10.10.1.20`. Mandatory for TLS server validation per RFC 6125 / CA/Browser Forum Baseline Requirements.
  - **Authority Key Identifier (AKI) & Subject Key Identifier (SKI):** Key hashes linking child certificates to their exact parent CA key during path building.

### 3.2 Trust Chain Verification
A TLS client validates a server's certificate chain from leaf -> intermediate(s) -> locally trusted Root CA:
1. **Signature check:** Verify each certificate's `signatureValue` using its issuer's public key.
2. **Validity window:** Current UTC time is between `notBefore` and `notAfter`.
3. **Constraints & Purpose:** Intermediates have `CA:TRUE` and `keyCertSign`; leaf has `CA:FALSE` and `EKU=serverAuth`.
4. **Hostname match:** Target hostname matches an entry in leaf `SAN` (supporting single-label wildcard `*.example.com`).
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
Why two tiers? If an online Intermediate CA is compromised, you revoke *only* that Intermediate from the Root CA and spin up a new Intermediate—every client still trusts the offline Root CA.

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
- **PEM:** Base64-encoded DER wrapped in `-----BEGIN CERTIFICATE-----` / `-----END CERTIFICATE-----` (`.pem`, `.crt`, `.key`). **Fullchain PEM files** concatenate `Leaf` followed by `Intermediate(s)` in bottom-up order (never include the Root CA in server chains—clients already hold Roots locally, so sending the Root wastes handshake bytes).

### 5.2 Linux OS Trust Store Mechanisms
Applications (`curl`, `apt`, `dnf`, `openssl`, Go, Python) read a system-wide CA bundle compiled from administrator-placed trust anchors:
- **Debian/Ubuntu:** Place `.crt` (**PEM format**, despite the `.crt` extension!) in `/usr/local/share/ca-certificates/`, run `update-ca-certificates` -> rebuilds `/etc/ssl/certs/ca-certificates.crt` and `/etc/ssl/certs/` hash symlinks (`c_rehash`).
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

## 7. Command-Line Interface

### Quick Reference (13-Dimension Summary)

#### `openssl` (PKI & TLS Subcommands: `req`, `x509`, `verify`, `s_client`)
1. **Binary identity:** `/usr/bin/openssl` — package `openssl` (Debian/Ubuntu and RHEL-family).
2. **Purpose & problem solved:** Generates keys/CSRs, signs and inspects X.509 certificates, verifies trust chains, and probes live TLS endpoints.
3. **Syntax grammar:** `openssl <subcommand> [options]`
4. **Options & modifiers:** `req -new`, `x509 -in ... -noout -text`, `verify -CAfile ... -untrusted ...`, `s_client -connect ... -servername ... -showcerts -status`.
5. **Input:** PEM/DER files, `openssl.cnf`, TCP socket (`s_client`).
6. **Output:** `stdout` decoded certificate/TLS session; `stderr` TLS alerts and verify errors.
7. **Side effects:** `req`/`x509` write files when `-out` is given; `s_client` is network-active, read-only.
8. **Permissions:** Unprivileged user (root only if reading `/etc/ssl/private/*.key`).
9. **Exit status:** `0` = success (note: `s_client` returns `0` even on cert verification failure—always check `Verify return code:`!).
10. **Verification:** Check `Verify return code: 0 (ok)` in `openssl s_client` output and `OK` in `openssl verify`.
11. **Error diagnosis:** `unable to get local issuer certificate` -> missing Intermediate CA; `certificate has expired` -> past `notAfter` or wrong clock; `self-signed certificate in certificate chain` -> untrusted Root.
12. **Discovery:** `man 1 openssl-req`, `man 1 openssl-x509`, `man 1 openssl-verify`, `man 1 openssl-s_client`.
13. **Distribution/version notes:** OpenSSL 3.x defaults to `SHA-256`; `-addext "subjectAltName=DNS:..."` works cleanly on OpenSSL 1.1.1+ without needing a separate config file for simple CSRs.

---

### Deep Command Pedagogy (10-Part Analysis)

#### 7.1 `openssl req` — CSR and Self-Signed Root Certificate Generator

**A. Problem & Motivation**  
A server never sends its private key to a CA. Instead, it creates a **PKCS #10 Certificate Signing Request (CSR)** containing its public key, requested Subject/SANs, and a self-signature proving it possesses the corresponding private key. `openssl req` generates CSRs (or self-signed `-x509` Root CAs).

**B. Command Identity**  
`/usr/bin/openssl` (subcommand `req`), package `openssl`.

**C. Syntax Grammar**  
```
openssl req [-new] [-x509] -key keyfile [-config file] [-subj arg] [-addext ext] [-days n] -out file
```

**D. Token-by-Token Explanation**  
```bash
openssl req -new -key app01.key -out app01.csr -config app01-csr.cnf
```
- `-new`: Creates a new CSR (prompts for DN fields unless `prompt = no` in config or `-subj` is passed). *If omitted:* `req` expects `-in existing.csr` to inspect or convert an existing CSR.
- `-key app01.key`: Private key used to extract the public key and sign the CSR's proof-of-possession.
- `-out app01.csr`: Output CSR file in PEM format. *If omitted:* Prints CSR to `stdout`.
- `-config app01-csr.cnf`: Reads `[req]`, `[dn]`, and `[v3_req]` (including SANs). *If omitted:* Falls back to `/etc/ssl/openssl.cnf` (which has no SANs!).

**E. Engineering Decision Analysis**  
For simple single-SAN CSRs, `-subj "/CN=app01.lab.internal" -addext "subjectAltName=DNS:app01.lab.internal"` avoids creating a temporary `.cnf` file. For multi-SAN certificates (DNS + IP + EKU), always use an explicit `-config` file for reproducibility in Git/IaC.

**F. Input/Output Semantics**  
Outputs `-----BEGIN CERTIFICATE REQUEST-----` (CSR) or `-----BEGIN CERTIFICATE-----` (with `-x509`).

**G. Reproducible Execution & Observation**  
Inspect the generated CSR before sending it to a CA: `openssl req -in app01.csr -noout -text` (verify `Requested Extensions: X509v3 Subject Alternative Name`).

**H. Variations & Counterexamples**  
- **Counterexample:** Generating a CSR without `-addext` or `req_extensions`—most modern CAs reject CSRs lacking SANs, or issue a cert that modern browsers reject with `NET::ERR_CERT_COMMON_NAME_INVALID`.

**I. Verification & Troubleshooting**  
`openssl req -in app01.csr -verify -noout` confirms the CSR's self-signature is valid (`Certificate request self-signature verify OK`).

**J. Discovery & Transfer**  
`man 1 openssl-req`.

---

#### 7.2 `openssl x509` — X.509 Certificate Inspector & Signer

**A. Problem & Motivation**  
X.509 certificates are binary ASN.1 DER structures wrapped in Base64 PEM armor—completely opaque to `cat` or `less`. When a TLS handshake fails, engineers must inspect the exact `Issuer`, `Subject`, `notBefore`/`notAfter`, `Basic Constraints`, `Key Usage`, and `SAN` inside a `.pem`/`.crt` file.

**B. Command Identity**  
`/usr/bin/openssl` (subcommand `x509`), package `openssl`.

**C. Syntax Grammar**  
```
openssl x509 [-in file] [-inform PEM|DER] [-noout] [-text] [-dates] [-subject] [-issuer] [-ext name]
```

**D. Token-by-Token Explanation**  
Consider the universal inspection command:
```bash
openssl x509 -in web.pem -noout -text
```
- `openssl x509`: Invokes the X.509 certificate utility.
- `-in web.pem`: Specifies the input certificate file (note: if `web.pem` is a fullchain bundle, `x509` reads **only the first** certificate in the file). *If omitted:* Reads from `stdin`.
- `-noout`: **Suppresses Base64 PEM output.** *If omitted:* `openssl x509` prints the human-readable decoded text **followed by** the raw `-----BEGIN CERTIFICATE----- ... -----END CERTIFICATE-----` Base64 block, cluttering your terminal.
- `-text`: **Decodes and prints all X.509v3 fields and extensions** (Version, Serial Number, Signature Algorithm, Issuer, Validity, Subject, Public Key Info, Basic Constraints, Key Usage, EKU, SAN, AKI/SKI) in human-readable form. *If omitted (along with `-noout`):* It simply echoes the raw PEM block unchanged.

**E. Engineering Decision Analysis**  
When scripting or doing rapid triage, `-text` is verbose; use targeted flags instead: `-noout -dates -subject -issuer -ext subjectAltName`. When reading binary `.der` certificates (common in Windows/Java exports), add `-inform DER`.

**F. Input/Output Semantics**  
Reads PEM (default) or DER (`-inform DER`); writes decoded text to `stdout`. Exit `0` on valid parse, `1` on malformed ASN.1/PEM.

**G. Reproducible Execution & Observation**  
```bash
$ openssl x509 -in app01.crt -noout -dates -ext subjectAltName
notBefore=Nov 29 09:00:00 2026 GMT
notAfter=Feb 27 09:00:00 2027 GMT
X509v3 Subject Alternative Name:
    DNS:app01.lab.internal, DNS:app01, IP Address:10.10.1.20
```

**H. Variations & Counterexamples**  
- **CA Signing Mode:** `openssl x509 -req -in app01.csr -CA intCA.crt -CAkey intCA.key -CAcreateserial -out app01.crt -days 90 -sha256 -copy_extensions copyall` (Note: without `-copy_extensions copyall` in OpenSSL 3.x, CSR extensions like SANs are **stripped** by default!).
- **Counterexample:** Running `openssl x509 -in fullchain.pem -noout -text` and wondering why the Intermediate CA isn't shown—`x509` only parses the *first* `-----BEGIN CERTIFICATE-----` block. Use `openssl crl2pkcs7 -nocrl -certfile fullchain.pem | openssl pkcs7 -print_certs -noout` to list all certs in a bundle.

**I. Verification & Troubleshooting**  
`unable to load certificate` -> file is DER-encoded (retry with `-inform DER`) or contains a CSR/Private Key instead of a Certificate.

**J. Discovery & Transfer**  
`man 1 openssl-x509`.

---

#### 7.3 `openssl verify` — Offline Trust Chain Validator

**A. Problem & Motivation**  
Before deploying a new certificate bundle to Nginx, HAProxy, or Postfix, you must prove mathematically that `Leaf -> Intermediate -> Root` validates cleanly without waiting for a live client outage.

**B. Command Identity**  
`/usr/bin/openssl` (subcommand `verify`), package `openssl`.

**C. Syntax Grammar**  
```
openssl verify [-CAfile root.pem] [-untrusted int.pem] [-purpose sslserver] leaf.pem
```

**D. Token-by-Token Explanation**  
```bash
openssl verify -CAfile rootCA.crt -untrusted intCA.crt app01.crt
```
- `-CAfile rootCA.crt`: Supplies the **trusted** Root CA anchor(s). *If omitted:* Uses the OS system trust store (`/etc/ssl/certs/`).
- `-untrusted intCA.crt`: Supplies Intermediate CA certificate(s) needed to bridge from `app01.crt` up to `rootCA.crt`, without marking them as inherently trusted roots. *If omitted:* Verification fails with `unable to get local issuer certificate` unless `intCA.crt` is already in `-CAfile` or the OS store.
- `app01.crt`: The leaf certificate to validate.

**E. Engineering Decision Analysis**  
Never put Intermediate CAs in `-CAfile` to "make it pass"—that masks the exact bug clients will hit if your server forgets to send the Intermediate in `fullchain.pem`. Always separate `-CAfile` (Root) and `-untrusted` (Intermediate).

**F. Input/Output Semantics**  
Prints `app01.crt: OK` (exit `0`) or `error 20 at 0 depth lookup: unable to get local issuer certificate` (exit `2`).

**G. Reproducible Execution & Observation**  
```bash
$ openssl verify -CAfile rootCA.crt -untrusted intCA.crt app01.crt
app01.crt: OK
```

**H. Variations & Counterexamples**  
- `-purpose sslserver`: Also validates `EKU=serverAuth` and `CA:FALSE` constraints.

**I. Verification & Troubleshooting**  
`depth=0` = leaf error; `depth=1` = intermediate error. `error 10` = expired; `error 20` = missing issuer.

**J. Discovery & Transfer**  
`man 1 openssl-verify`.

---

#### 7.4 `openssl s_client` — Live TLS Handshake & Chain Probe

**A. Problem & Motivation**  
`curl` or browsers often report generic TLS failures without showing *which* certificate chain the server actually sent over the wire, whether SNI selected the right vhost, or what TLS version/cipher was negotiated. `openssl s_client` acts as a diagnostic TLS client that dumps the entire handshake.

**B. Command Identity**  
`/usr/bin/openssl` (subcommand `s_client`), package `openssl`.

**C. Syntax Grammar**  
```
openssl s_client -connect host:port [-servername sni_host] [-showcerts] [-status] [-tls1_3]
```

**D. Token-by-Token Explanation**  
```bash
openssl s_client -connect 10.10.1.20:443 -servername app01.lab.internal -showcerts -status </dev/null
```
- `-connect 10.10.1.20:443`: Target IP/hostname and TCP port.
- `-servername app01.lab.internal`: Sends the **SNI (Server Name Indication)** extension in `ClientHello`. *If omitted when connecting to an IP:* The server receives no SNI and may return a default/wrong virtual-host certificate!
- `-showcerts`: Prints the complete PEM block of *every* certificate sent by the server (`0 s:...` leaf, `1 s:...` intermediate). *If omitted:* Prints only the leaf Subject/Issuer summary.
- `-status`: Requests OCSP Stapling (`status_request` extension) and prints the stapled OCSP response if supported.
- `</dev/null`: Sends EOF on `stdin` immediately after the handshake so `s_client` exits instead of hanging open waiting for interactive HTTP input.

**E. Engineering Decision Analysis**  
Use `s_client` to isolate server-side chain problems (missing intermediate, wrong SNI cert, expired cert, weak TLS 1.2 cipher) from application-level HTTP issues.

**F. Input/Output Semantics**  
Prints `Certificate chain`, `Server certificate`, `SSL-Session:` (`Protocol`, `Cipher`), and `Verify return code: 0 (ok)`. **Critical trap:** `s_client` exits with shell code `0` even when `Verify return code` is non-zero (e.g. `20` or `21`)! Always inspect `Verify return code:` in `stdout`.

**G. Reproducible Execution & Observation**  
```bash
$ openssl s_client -connect 10.10.1.20:443 -servername app01.lab.internal </dev/null 2>/dev/null | grep -E 'Protocol|Cipher|Verify return code'
    Protocol  : TLSv1.3
    Cipher    : TLS_AES_256_GCM_SHA384
    Verify return code: 0 (ok)
```

**H. Variations & Counterexamples**  
- **STARTTLS probing:** `openssl s_client -connect mail.example.com:587 -starttls smtp` (or `imap`, `ldap`, `postgres`).
- **mTLS testing:** Add `-cert client.crt -key client.key`.

**I. Verification & Troubleshooting**  
`Verify return code: 21 (unable to verify the first certificate)` -> Server sent only the leaf certificate without the Intermediate CA (`fullchain.pem` is missing the intermediate).

**J. Discovery & Transfer**  
`man 1 openssl-s_client`.

---

## 8. Configuration Language (`openssl.cnf`)

- **Parser:** Read by `openssl req`, `openssl ca`, and `libcrypto` initialization.
- **Character-Level Lexical Rules:**
  - `[section_name]`: Declares an INI-style section block.
  - `key = value`: Assigns a directive inside the active section.
  - `#`: Comment to end of line.
  - `@section_name`: **Section pointer.** Tells OpenSSL to read an entire sub-section of key-value pairs (e.g., `subjectAltName = @alt_names` jumps to `[alt_names]`).
  - Comma-separated lists: `critical, digitalSignature, keyEncipherment` (whitespace after commas is ignored).
  - Indexed keys (`DNS.1`, `DNS.2`, `IP.1`): Required in `[alt_names]` because INI keys within a section must be unique.

```ini
[req]
default_bits       = 2048
prompt             = no                # Read [dn] directly without interactive stdin prompts
default_md         = sha256
req_extensions     = v3_req            # Attach [v3_req] extensions to generated CSR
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

#### Semantic Deep Dive: `CA:TRUE`, `critical`, and `@alt_names`
- **`critical`:** In X.509v3 (RFC 5280 §4.2), an extension marked `critical` *must* be understood and enforced by every relying-party validator; if a validator does not recognize a critical extension, it must reject the certificate. `basicConstraints` and `keyUsage` should always be `critical` so no client can ignore `CA:FALSE`.
- **`CA:TRUE` vs. `CA:FALSE`:** `CA:TRUE` grants permission to sign other certificates. Setting `CA:TRUE, pathlen:0` on an Intermediate CA permits it to sign leaf (`CA:FALSE`) certificates only—it cannot sign a sub-Intermediate CA.
- **`@alt_names`:** Keeps SAN lists clean and scalable; `DNS.1` encodes a `dNSName` ASN.1 tag, whereas `IP.1` encodes an `iPAddress` ASN.1 tag (never put an IP address in `DNS.1`, or TLS IP validation will fail).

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
   (umask 077 && openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-384 -out rootCA.key)
   openssl req -x509 -new -key rootCA.key -sha384 -days 3650 -out rootCA.crt \
     -subj "/O=Lab Root CA/CN=Lab Root CA" \
     -addext "basicConstraints=critical,CA:TRUE" \
     -addext "keyUsage=critical,keyCertSign,cRLSign"
   ```
2. **Generate & Sign Intermediate CA (`pathlen:0`):**
   ```bash
   (umask 077 && openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out intCA.key)
   openssl req -new -key intCA.key -out intCA.csr -subj "/O=Lab Intermediate CA/CN=Lab Int CA"
   openssl x509 -req -in intCA.csr -CA rootCA.crt -CAkey rootCA.key -CAcreateserial \
     -out intCA.crt -days 1825 -sha384 \
     -extfile <(printf "basicConstraints=critical,CA:TRUE,pathlen:0\nkeyUsage=critical,keyCertSign,cRLSign\nsubjectKeyIdentifier=hash\nauthorityKeyIdentifier=keyid:always,issuer")
   ```
3. **Generate Leaf Key, CSR, and Sign with SAN:**
   ```bash
   (umask 077 && openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out app01.key)
   openssl req -new -key app01.key -out app01.csr -config app01-csr.cnf
   openssl x509 -req -in app01.csr -CA intCA.crt -CAkey intCA.key -CAcreateserial \
     -out app01.crt -days 90 -sha256 -copy_extensions copyall
   cat app01.crt intCA.crt > app01-fullchain.pem
   ```
4. **Install Root CA into OS Trust Store:** Copy `rootCA.crt` to `/usr/local/share/ca-certificates/lab-root.crt` and run `update-ca-certificates` (Debian), or `/etc/pki/ca-trust/source/anchors/lab-root.crt` and `update-ca-trust extract` (RHEL).

---

## 10. Verification

- **Offline chain check:** `openssl verify -CAfile rootCA.crt -untrusted intCA.crt app01.crt` -> `app01.crt: OK`.
- **Key-to-cert public key match:**
  `diff <(openssl pkey -in app01.key -pubout) <(openssl x509 -in app01.crt -pubkey -noout)` (empty diff = key matches cert).
- **Live TLS check:**
  `openssl s_client -connect 10.10.1.20:443 -servername app01.lab.internal </dev/null` -> verify `Protocol : TLSv1.3`, `Cipher : TLS_AES_256_GCM_SHA384`, and `Verify return code: 0 (ok)`.

---

## 11. Troubleshooting

### 10-Step Diagnostic Method
1. Verify TCP reachability (`nc -vz host 443`).
2. Probe TLS handshake with SNI (`openssl s_client -connect host:443 -servername host </dev/null`).
3. Check `Verify return code` and `depth=` chain order.
4. Inspect leaf `SAN` (`openssl x509 -in cert.pem -noout -ext subjectAltName`)—never rely on `CN`.
5. Check `notBefore`/`notAfter` against `date -u`.
6. Verify the server sends `Leaf + Intermediate` (not Leaf alone, and not Root).
7. Verify OS trust store contains the Root CA (`trust list` on RHEL or `/etc/ssl/certs/` on Debian).
8. Check `Basic Constraints` (`CA:TRUE` on intermediates, `CA:FALSE` on leaf) and `EKU` (`serverAuth` / `clientAuth`).
9. Check OCSP/CRL reachability if clients enforce strict revocation.
10. Verify private key permissions (`0600`) and SELinux/AppArmor context (`httpd_t` / `ssl_cert_t`).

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

1. **Learning Objective:** Build a two-tier CA (`Root -> Intermediate -> Leaf`), serve TLS via `openssl s_server`, trust the Root in the OS store, and diagnose injected PKI faults.
2. **Required Knowledge:** `openssl` CLI, PEM format, TCP sockets, `curl`.
3. **Required Environment:** One Linux VM/container with `openssl` and `curl`.
4. **Topology:** Single-host TLS listener (`127.0.0.1:8443`) tested locally via `curl --resolve` and `openssl s_client`.
5. **Addressing & Naming Plan:** Hostname `app01.lab.internal`, IP `127.0.0.1:8443`.
6. **Initial Conditions:** Clean working directory `mkdir -p ~/pki-lab && cd ~/pki-lab`.
7. **Tasks:**
   - Create `rootCA`, `intCA`, and `app01` leaf cert (`SAN=DNS:app01.lab.internal`) using the Section 9 workflow.
   - Install `rootCA.crt` into the OS trust store (`update-ca-certificates` / `update-ca-trust extract`).
   - Start a test TLS listener: `openssl s_server -accept 8443 -cert app01-fullchain.pem -key app01.key -WWW`.
8. **Expected Behavior:** `curl` and `s_client` validate the full chain cleanly with exit `0`.
9. **Verification Commands:**
   - `curl -v --resolve app01.lab.internal:8443:127.0.0.1 https://app01.lab.internal:8443/`
   - `openssl s_client -connect 127.0.0.1:8443 -servername app01.lab.internal </dev/null | grep "Verify return code"` -> `Verify return code: 0 (ok)`.
10. **Failure Scenarios (Fault Injection):**
    - *Fault A (Missing Intermediate):* Restart `s_server` using only `-cert app01.crt` instead of `app01-fullchain.pem`.
    - *Fault B (SAN Mismatch):* Connect with `curl --resolve wrongname.lab.internal:8443:127.0.0.1 https://wrongname.lab.internal:8443/`.
    - *Fault C (Wrong EKU):* Re-sign leaf with `extendedKeyUsage = codeSigning` (omitting `serverAuth`).
11. **Systematic Troubleshooting Guide:**
    - Run `openssl s_client` for each fault: observe `Verify return code: 21 (unable to verify the first certificate)` (Fault A), `curl: (60) SSL: no alternative certificate subject name matches` (Fault B), and `Verify return code: 26 (unsupported certificate purpose)` (Fault C).
12. **Cleanup & Recovery:** Restore `app01-fullchain.pem` and valid `serverAuth` leaf, remove `lab-root.crt` from the OS trust store when finished, and re-run `update-ca-certificates` / `update-ca-trust extract`.
13. **Further Experiments:** Require mTLS on `s_server` using `-Verify 2 -CAfile rootCA.crt` and test connecting with and without a `clientAuth` certificate.

---

## 15. Assessment

| Level | Assessment Task |
| :--- | :--- |
| **Level 1 (Recall)** | Distinguish DER from PEM, and explain the roles of `Basic Constraints`, `SAN`, and `EKU`. |
| **Level 2 (Comprehension)** | Compare TLS 1.2 and TLS 1.3 handshakes in terms of round-trips, certificate privacy, and Forward Secrecy. |
| **Level 3 (Application)** | Generate a CSR with multiple SANs using `openssl.cnf` and sign it with an Intermediate CA using `openssl x509`. |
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
- Linux man-pages & OpenSSL docs: `openssl(1)`, `openssl-req(1)`, `openssl-x509(1)`, `openssl-verify(1)`, `openssl-s_client(1)`, `update-ca-certificates(8)`, `update-ca-trust(8)`.
