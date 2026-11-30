# F4: Public Key Infrastructure (PKI), X.509v3, and TLS

**Domain:** F — DNS, DHCP, Time Sync, Cryptography & PKI  
**Status:** Complete  
**Prerequisites:** F3 Cryptography Foundations (RSA/ECC, hashes, digital signatures, ECDHE, AEAD), TCP/IP networking, DNS.

---

## 1. The Engineering Challenge: Enterprise Certificate Authority and Chain-of-Trust Architecture

In an enterprise network, encryption alone is insufficient if clients cannot authenticate the identity of the server on the other end of a TCP connection. Without cryptographic identity verification, an active Man-in-the-Middle (MITM) attacker on the network switch or gateway can intercept client connections, negotiate separate encrypted channels with both sides, and inspect or modify all cleartext traffic.

To solve this, modern infrastructure relies on **Public Key Infrastructure (PKI)** using **X.509v3** digital certificates:
- A trusted **Certificate Authority (CA)** vouches for the identity of servers by digitally signing their public keys and Subject Alternative Names (SAN).
- Browsers, API clients, and operating systems store the Root CA's public key in their local trust stores.
- When an application connects to `https://web-lb.nusantara.id`, the server presents its certificate chain. The client validates the mathematical signatures along the chain back to its trusted Root CA.

In private enterprise environments, public CAs (such as Let's Encrypt or DigiCert) cannot issue certificates for internal private DNS zones (`nusantara.id`, `10.0.2.10`) without exposing private DNS records or public web validation endpoints. Relying on ad-hoc self-signed certificates on every server triggers browser security warnings (`SEC_ERROR_UNKNOWN_ISSUER`), forces engineers to disable TLS validation in scripts (`curl -k`), and destroys security posture.

Our operational mission in this lesson:
- Build a private, two-tier Certificate Authority (an offline **Root CA** and an active **Intermediate Issuing CA**) on Debian 12 using OpenSSL 3.x.
- Author an authoritative `/etc/ssl/ca.cnf` defining exact X.509v3 extension profiles: `[ v3_ca ]`, `[ v3_intermediate_ca ]`, and `[ server_cert ]`.
- Enforce modern security standards: mandatory Subject Alternative Names (SAN), strict `basicConstraints` (`CA:FALSE` on leaf certificates), and precise `keyUsage`.
- Generate and sign a leaf certificate for `web-lb.nusantara.id` (`10.0.2.10`), assemble `web-lb-fullchain.pem`, and mathematically verify the chain offline.
- Install the Root CA into the Debian OS trust store (`/usr/local/share/ca-certificates/`) and test TLS 1.3 handshakes using `openssl s_client`.
- Break, diagnose, and fix real PKI failures.

---

## 2. Step 1: Install OpenSSL and CA Management Utilities

Log in to the management server as an administrator:

```bash
sudo apt-get update && sudo apt-get install -y openssl ca-certificates
```

### Understand the command and packages

- `sudo`: Elevates execution privileges to root, required to write configuration files in `/etc/ssl` and update system-wide CA trust stores.
- `apt-get update`: Refreshes package index caches from Debian mirror repositories.
- `apt-get install -y`: Installs designated packages without requesting manual confirmation on stdin (`-y`).
- `openssl`: The core OpenSSL 3.x cryptographic CLI tool and `libcrypto`/`libssl` libraries.
- `ca-certificates`: Package providing the system-wide store of trusted Root CAs (`/etc/ssl/certs/ca-certificates.crt`) and the `update-ca-certificates` utility.

Verify the installed OpenSSL version:

```bash
openssl version
```

The output must show OpenSSL 3.x.x (standard on Debian 12).

---

## 3. Step 2: Author the OpenSSL CA Configuration File (/etc/ssl/ca.cnf)

OpenSSL CA management requires an authoritative configuration file defining database locations, signing policies, and X.509 extension profiles.

Create `/etc/ssl/ca.cnf`:

```bash
sudo nano /etc/ssl/ca.cnf
```

Put this exact configuration into the file:

```ini
[ ca ]
default_ca = CA_default

[ CA_default ]
dir               = /etc/ssl/nusantara-ca
certs             = $dir/certs
crl_dir           = $dir/crl
new_certs_dir     = $dir/newcerts
database          = $dir/index.txt
serial            = $dir/serial
RANDFILE          = $dir/private/.rand

private_key       = $dir/private/ca.key
certificate       = $dir/certs/ca.crt

default_md        = sha256
name_opt          = ca_default
cert_opt          = ca_default
default_days      = 375
preserve          = no
policy            = policy_loose

[ policy_loose ]
countryName             = optional
stateOrProvinceName     = optional
localityName            = optional
organizationName        = optional
organizationalUnitName  = optional
commonName              = supplied
emailAddress            = optional

[ req ]
default_bits        = 2048
distinguished_name  = req_distinguished_name
string_mask         = utf8only
default_md          = sha256

[ req_distinguished_name ]
commonName                      = Common Name (CN)

[ v3_ca ]
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid:always,issuer
basicConstraints = critical, CA:true
keyUsage = critical, digitalSignature, cRLSign, keyCertSign

[ v3_intermediate_ca ]
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid:always,issuer
basicConstraints = critical, CA:true, pathlen:0
keyUsage = critical, digitalSignature, cRLSign, keyCertSign

[ server_cert ]
basicConstraints = critical, CA:false
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid:always,issuer
keyUsage = critical, digitalSignature, keyEncipherment
extendedKeyUsage = serverAuth
```

### Understand what you just configured line by line

**First: CA Database Paths and Defaults**

```ini
[ ca ]
default_ca = CA_default

[ CA_default ]
dir               = /etc/ssl/nusantara-ca
certs             = $dir/certs
crl_dir           = $dir/crl
new_certs_dir     = $dir/newcerts
database          = $dir/index.txt
serial            = $dir/serial
```

- `[ ca ]` and `default_ca = CA_default`: Declares the default CA profile to execute when running `openssl ca`.
- `dir = /etc/ssl/nusantara-ca`: Root directory holding all CA state, certificates, and private keys.
- `database = $dir/index.txt`: Flat-file database tracking all issued, valid, and revoked certificates.
- `serial = $dir/serial`: File containing the next hexadecimal serial number to assign to an issued certificate. RFC 5280 mandates that serial numbers must be positive and unique per CA.

**Second: Signing Policies and Defaults**

```ini
default_md        = sha256
default_days      = 375
policy            = policy_loose
```

- `default_md = sha256`: Specifies SHA-256 as the cryptographic hashing algorithm used to sign certificates, preventing collision vulnerabilities present in MD5 and SHA-1.
- `default_days = 375`: Standard certificate validity period (approximately 1 year plus a 10-day renewal grace period).
- `policy = policy_loose`: Dictates which Subject Distinguished Name (DN) fields must match the CA. Under `policy_loose`, only `commonName` is mandatory (`supplied`), allowing flexible internal host naming.

**Third: Root CA Profile ([ v3_ca ])**

```ini
[ v3_ca ]
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid:always,issuer
basicConstraints = critical, CA:true
keyUsage = critical, digitalSignature, cRLSign, keyCertSign
```

- `basicConstraints = critical, CA:true`: The foundational PKI security constraint. `CA:true` indicates that this certificate belongs to a Certificate Authority authorized to sign subordinate certificates. `critical` mandates that any TLS client that does not understand this extension must reject the certificate immediately.
- `keyUsage = critical, digitalSignature, cRLSign, keyCertSign`: Restricts the private key to signing other certificates (`keyCertSign`), signing revocation lists (`cRLSign`), and generating digital signatures.

**Fourth: Intermediate CA Profile ([ v3_intermediate_ca ])**

```ini
[ v3_intermediate_ca ]
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid:always,issuer
basicConstraints = critical, CA:true, pathlen:0
keyUsage = critical, digitalSignature, cRLSign, keyCertSign
```

- `pathlen:0`: Architectural guardrail. Specifies that this Intermediate CA can issue leaf certificates, but **cannot** issue further subordinate CAs below it (maximum path length is 0). If an attacker steals the Intermediate CA private key, they cannot create a rogue sub-CA hierarchy.

**Fifth: Leaf Server Certificate Profile ([ server_cert ])**

```ini
[ server_cert ]
basicConstraints = critical, CA:false
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid:always,issuer
keyUsage = critical, digitalSignature, keyEncipherment
extendedKeyUsage = serverAuth
```

- `basicConstraints = critical, CA:false`: Explicitly forbids this leaf certificate from signing other certificates.
- `extendedKeyUsage = serverAuth`: Required by modern TLS stacks (Nginx, HAProxy, OpenSSL, web browsers). Authorizes this certificate specifically for TLS Web Server Authentication.

---

## 4. Step 3: Initialize the CA Database Structure

Create the required directories and initialize the database files:

```bash
sudo mkdir -p /etc/ssl/nusantara-ca/{certs,crl,newcerts,private}
sudo chmod 700 /etc/ssl/nusantara-ca/private
sudo touch /etc/ssl/nusantara-ca/index.txt
sudo sh -c 'echo 1000 > /etc/ssl/nusantara-ca/serial'
```

### Understand the setup commands

- `mkdir -p /etc/ssl/nusantara-ca/...`: Creates the dedicated directory hierarchy.
- `chmod 700 .../private`: Enforces that only the root user can access the directory containing CA private keys.
- `touch .../index.txt`: Initializes an empty text database tracking certificate statuses.
- `echo 1000 > .../serial`: Seeds the initial certificate serial number to `1000` (hexadecimal).

---

## 5. Step 4: Generate the Root CA and Intermediate CA

### Generate the Root CA

Generate a 4096-bit RSA private key for the Root CA:

```bash
sudo sh -c 'umask 077 && openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:4096 -out /etc/ssl/nusantara-ca/private/root-ca.key'
```

Create the self-signed Root CA certificate with a 10-year validity (3650 days):

```bash
sudo openssl req -config /etc/ssl/ca.cnf \
  -key /etc/ssl/nusantara-ca/private/root-ca.key \
  -new -x509 -days 3650 -sha256 \
  -extensions v3_ca \
  -out /etc/ssl/nusantara-ca/certs/root-ca.crt \
  -subj "/CN=Nusantara Root CA"
```

### Generate and Sign the Intermediate CA

Generate a 2048-bit RSA private key for the Intermediate CA:

```bash
sudo sh -c 'umask 077 && openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out /etc/ssl/nusantara-ca/private/intermediate-ca.key'
```

Generate a Certificate Signing Request (CSR) for the Intermediate CA:

```bash
sudo openssl req -config /etc/ssl/ca.cnf \
  -key /etc/ssl/nusantara-ca/private/intermediate-ca.key \
  -new -sha256 \
  -out /etc/ssl/nusantara-ca/certs/intermediate-ca.csr \
  -subj "/CN=Nusantara Intermediate CA"
```

Sign the Intermediate CA CSR using the Root CA with a 5-year validity (1825 days):

```bash
sudo openssl ca -config /etc/ssl/ca.cnf \
  -keyfile /etc/ssl/nusantara-ca/private/root-ca.key \
  -cert /etc/ssl/nusantara-ca/certs/root-ca.crt \
  -extensions v3_intermediate_ca \
  -days 1825 -notext -batch \
  -in /etc/ssl/nusantara-ca/certs/intermediate-ca.csr \
  -out /etc/ssl/nusantara-ca/certs/intermediate-ca.crt
```

### Understand the signing arguments

- `openssl ca`: Invokes OpenSSL's certificate authority signing engine.
- `-keyfile .../root-ca.key`: Specifies the signing authority's private key.
- `-cert .../root-ca.crt`: Specifies the signing authority's certificate.
- `-extensions v3_intermediate_ca`: Applies the intermediate CA profile (including `CA:true` and `pathlen:0`).
- `-days 1825`: Sets certificate expiration to 5 years.
- `-notext`: Omits full text decoding from the output file, keeping only the raw PEM certificate block.
- `-batch`: Non-interactive batch mode, suppressing confirmation prompts on stdin.

---

## 6. Step 5: Issue a Leaf TLS Certificate with Subject Alternative Names (SAN)

We will now issue a leaf certificate for the load balancer `web-lb.nusantara.id` at IP `10.0.2.10`.

Generate the server's private key:

```bash
sudo sh -c 'umask 077 && openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out /etc/ssl/nusantara-ca/private/web-lb.key'
```

Generate the CSR with mandatory **Subject Alternative Names (SAN)**:

```bash
sudo openssl req -new \
  -key /etc/ssl/nusantara-ca/private/web-lb.key \
  -out /etc/ssl/nusantara-ca/certs/web-lb.csr \
  -subj "/CN=web-lb.nusantara.id" \
  -addext "subjectAltName = DNS:web-lb.nusantara.id, DNS:web.nusantara.id, IP:10.0.2.10"
```

- `-addext`: Injects X.509 extensions directly into the CSR. Modern browsers and TLS implementations strictly require the `subjectAltName` extension and ignore `CN`.

Sign the leaf certificate using the Intermediate CA:

```bash
sudo openssl ca -config /etc/ssl/ca.cnf \
  -keyfile /etc/ssl/nusantara-ca/private/intermediate-ca.key \
  -cert /etc/ssl/nusantara-ca/certs/intermediate-ca.crt \
  -extensions server_cert \
  -copy_extensions copyall \
  -days 375 -notext -batch \
  -in /etc/ssl/nusantara-ca/certs/web-lb.csr \
  -out /etc/ssl/nusantara-ca/certs/web-lb.crt
```

- `-copy_extensions copyall`: Instructs OpenSSL to copy the `subjectAltName` extension requested in the CSR into the final signed certificate.

### Assemble the Fullchain Bundle

In TLS server deployments, the server must present its leaf certificate followed by any intermediate certificates up to, but not including, the trusted Root CA:

```bash
sudo sh -c 'cat /etc/ssl/nusantara-ca/certs/web-lb.crt /etc/ssl/nusantara-ca/certs/intermediate-ca.crt > /etc/ssl/nusantara-ca/certs/web-lb-fullchain.pem'
```

**Why the Root CA is excluded from fullchain.pem:**  
Clients already hold the Root CA in their local trust stores. Transmitting the Root CA in the server TLS handshake wastes network bandwidth and packets without adding any security verification.

---

## 7. Step 6: Validate Trust Chain and Install Root CA in System Trust Store

Before deploying certificates to services, verify the entire trust chain offline:

```bash
openssl verify -CAfile /etc/ssl/nusantara-ca/certs/root-ca.crt \
  -untrusted /etc/ssl/nusantara-ca/certs/intermediate-ca.crt \
  /etc/ssl/nusantara-ca/certs/web-lb.crt
```

### Understand the verification command

- `openssl verify`: Validates X.509 certificate trust chains.
- `-CAfile .../root-ca.crt`: Specifies the trusted root anchor.
- `-untrusted .../intermediate-ca.crt`: Supplies intermediate certificates required to build the bridge from leaf to root.
- Expected output: `/etc/ssl/nusantara-ca/certs/web-lb.crt: OK` exiting with status 0.

### Install Root CA into the Debian System Trust Store

Install the Root CA so that system utilities (`curl`, `wget`, Python, Go) automatically trust certificates issued by our private CA:

```bash
sudo cp /etc/ssl/nusantara-ca/certs/root-ca.crt /usr/local/share/ca-certificates/nusantara-root-ca.crt
sudo update-ca-certificates
```

- `cp ... /usr/local/share/ca-certificates/`: Standard Debian location for administrator-supplied CA anchors (files must end in `.crt`).
- `update-ca-certificates`: Rebuilds `/etc/ssl/certs/ca-certificates.crt` and creates OpenSSL hash symlinks (`c_rehash`).
- Output: `1 added, 0 removed; done.` confirming our Root CA is registered system-wide.

### Test Live TLS Handshake with openssl s_client

Test connecting to a TLS endpoint (such as an Nginx or HAProxy server configured with `web-lb-fullchain.pem`):

```bash
openssl s_client -connect 10.0.2.10:443 -servername web-lb.nusantara.id -brief
```

- `openssl s_client`: Diagnostic TLS connection client.
- `-connect 10.0.2.10:443`: Target IP and port.
- `-servername web-lb.nusantara.id`: Injects the Server Name Indication (SNI) extension into the `ClientHello`.
- `-brief`: Prints a concise summary of the handshake (protocol version, negotiated cipher suite, and certificate verification result).
- Verification check: Verify output displays `Verification: OK` and `Verify return code: 0 (ok)`.

---

## 8. Step 7: Break It, Diagnose It, Fix It

### Failure Scenario 1: Missing Intermediate CA in Server Certificate Chain

**The Injected Fault:**  
An administrator configures Nginx or HAProxy with only `web-lb.crt` instead of `web-lb-fullchain.pem`:

```nginx
ssl_certificate /etc/ssl/nusantara-ca/certs/web-lb.crt;
```

**The Observable Symptom:**  
Clients that do not have the Intermediate CA pre-cached fail with verification error:

```bash
curl https://web-lb.nusantara.id
```

Output:
```
curl: (60) SSL certificate problem: unable to get local issuer certificate
```

**Diagnostic Procedure:**  
Run `openssl s_client` without supplying intermediate certificates:

```bash
openssl s_client -connect 10.0.2.10:443 -servername web-lb.nusantara.id
```

Observe the certificate chain depth:
```
Certificate chain
 0 s:CN = web-lb.nusantara.id
   i:CN = Nusantara Intermediate CA
Verify return code: 21 (unable to verify the first certificate)
```
Only certificate `0` was sent by the server! The client cannot build the chain to `Nusantara Root CA`.

**The Fix:**  
Reconfigure the web service to serve the complete bundle containing both leaf and intermediate:

```nginx
ssl_certificate /etc/ssl/nusantara-ca/certs/web-lb-fullchain.pem;
```

Reload the service and verify that `s_client` shows both certificate `0` and certificate `1`.

---

## 9. Step 8: Practical Engineering Challenge

To prove full mastery of enterprise PKI and certificate lifecycle management:

1. **Issue an Internal Mail Server Certificate:**
   - Server hostname: `int-mail.nusantara.id` (`10.0.1.10`).
   - Private key: Generate 2048-bit RSA key at `/etc/ssl/nusantara-ca/private/int-mail.key`.
   - SAN requirements: `DNS:int-mail.nusantara.id, DNS:mail.nusantara.id, IP:10.0.1.10`.
   - Sign using `intermediate-ca.crt` with profile `server_cert`.
   - Assemble `int-mail-fullchain.pem`.
2. **Verification Criteria:**
   - `openssl verify -CAfile /etc/ssl/nusantara-ca/certs/root-ca.crt -untrusted /etc/ssl/nusantara-ca/certs/intermediate-ca.crt /etc/ssl/nusantara-ca/certs/int-mail.crt` exits with status 0 (`OK`).
   - `openssl x509 -in /etc/ssl/nusantara-ca/certs/int-mail.crt -noout -ext subjectAltName` confirms all 3 SAN identifiers are present.
   - Private key permissions are verified as `0600`.
