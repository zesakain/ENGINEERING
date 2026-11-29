# Lab 06: Public Key Infrastructure (OpenSSL CA) and TLS 1.3

## 1. Objective

Build a two-tier Public Key Infrastructure (offline Root CA → Intermediate CA) using `openssl`; issue an X.509v3 leaf certificate with Subject Alternative Names (SANs) and `ExtendedKeyUsage`; generate a Certificate Revocation List (CRL) and run an OCSP responder; install the Root CA into the OS trust store; verify TLS 1.3 handshakes with `openssl s_client` and `curl`; and diagnose deliberate SAN-mismatch and incomplete-chain faults.

---

## 2. Required Knowledge

- Asymmetric cryptography (RSA/ECDSA key pairs, digital signatures, SHA-256)
- X.509v3 extensions (`basicConstraints`, `keyUsage`, `extendedKeyUsage`, `subjectAltName`, `crlDistributionPoints`, `authorityInfoAccess`)
- TLS 1.3 handshake, certificate chain validation, and revocation (CRL / OCSP)

---

## 3. Prerequisites

- Completed [Lab Environment Setup](../environment/lab-environment-setup.md)
- Linux VM or host with `openssl` (>= 1.1.1 / 3.x), `curl`, `ca-certificates`
- Root / `sudo` privileges (for trust store installation)

---

## 4. Environment

- **Platform**: Single Linux VM (`lab-06-pki`)
- **Workspace**: `/var/tmp/sea-pki/`
- **Test TLS Server**: `openssl s_server` listening on `127.0.0.1:8443`
- **Test OCSP Responder**: `openssl ocsp` listening on `127.0.0.1:8888`

---

## 5. Network and System Topology

```mermaid
flowchart TB
    RootCA["Offline Root CA\nSEA Root CA\n(ECDSA P-256, Self-Signed, pathlen:1)"] -->|Signs| IntCA["Intermediate CA\nSEA Intermediate CA\n(ECDSA P-256, CA:TRUE, pathlen:0)"]
    IntCA -->|Signs| Leaf["Leaf Server Certificate\napp.sea.lab (SAN: DNS:app.sea.lab, IP:127.0.0.1)"]
    IntCA -->|Signs| CRL["CRL (intermediate.crl.pem)\n& OCSP Responder"]
    Client["TLS Client (curl / openssl s_client)"] -->|TLS 1.3 :8443| Server["openssl s_server\n(Leaf + Intermediate Chain)"]
    Client -->|Trusts| TrustStore["OS Trust Store\n(Root CA only)"]
```

---

## 6. IP Addressing and Naming Plan

| Entity | Common Name (`CN`) | SAN / Key Usage | Endpoint |
| :--- | :--- | :--- | :--- |
| Root CA | `SEA Root CA` | `CA:TRUE`, `keyCertSign, cRLSign` | Offline |
| Intermediate CA | `SEA Intermediate CA` | `CA:TRUE, pathlen:0`, `keyCertSign, cRLSign` | `/var/tmp/sea-pki/intermediate` |
| Leaf Server | `app.sea.lab` | `DNS:app.sea.lab`, `IP:127.0.0.1`, `serverAuth` | `127.0.0.1:8443` |
| OCSP Responder | `ocsp.sea.lab` | `OCSPSigning` | `http://127.0.0.1:8888` |

---

## 7. Initial System State

1. `/var/tmp/sea-pki` does not exist.
2. `app.sea.lab` is not yet mapped in `/etc/hosts` and `SEA Root CA` is not in the system trust store.

---

## 8. Implementation Tasks

### Task 1: Initialize Directory Structure and OpenSSL CA Configs

```bash
mkdir -p /var/tmp/sea-pki/{root,intermediate}/{certs,crl,newcerts,private}
chmod 700 /var/tmp/sea-pki/{root,intermediate}/private
touch /var/tmp/sea-pki/root/index.txt /var/tmp/sea-pki/intermediate/index.txt
echo 1000 > /var/tmp/sea-pki/root/serial
echo 2000 > /var/tmp/sea-pki/intermediate/serial
echo 1000 > /var/tmp/sea-pki/intermediate/crlnumber
```

Create `/var/tmp/sea-pki/root/openssl.cnf`:

```ini
[ ca ]
default_ca = CA_default

[ CA_default ]
dir               = /var/tmp/sea-pki/root
certs             = $dir/certs
crl_dir           = $dir/crl
new_certs_dir     = $dir/newcerts
database          = $dir/index.txt
serial            = $dir/serial
private_key       = $dir/private/root.key.pem
certificate       = $dir/certs/root.cert.pem
default_md        = sha256
preserve          = no
policy            = policy_strict
default_days      = 3650

[ policy_strict ]
countryName             = optional
organizationName        = match
commonName              = supplied

[ req ]
default_md          = sha256
prompt              = no
distinguished_name  = req_dn
x509_extensions     = v3_ca

[ req_dn ]
O  = Systems Engineering Academy
CN = SEA Root CA

[ v3_ca ]
subjectKeyIdentifier   = hash
authorityKeyIdentifier = keyid:always,issuer
basicConstraints       = critical, CA:TRUE, pathlen:1
keyUsage               = critical, digitalSignature, cRLSign, keyCertSign

[ v3_intermediate_ca ]
subjectKeyIdentifier   = hash
authorityKeyIdentifier = keyid:always,issuer
basicConstraints       = critical, CA:TRUE, pathlen:0
keyUsage               = critical, digitalSignature, cRLSign, keyCertSign
```

Create `/var/tmp/sea-pki/intermediate/openssl.cnf`:

```ini
[ ca ]
default_ca = CA_default

[ CA_default ]
dir               = /var/tmp/sea-pki/intermediate
certs             = $dir/certs
crl_dir           = $dir/crl
new_certs_dir     = $dir/newcerts
database          = $dir/index.txt
serial            = $dir/serial
crlnumber         = $dir/crlnumber
private_key       = $dir/private/intermediate.key.pem
certificate       = $dir/certs/intermediate.cert.pem
default_md        = sha256
default_crl_days  = 30
default_days      = 365
copy_extensions   = copy
policy            = policy_loose

[ policy_loose ]
countryName             = optional
organizationName        = optional
commonName              = supplied

[ req ]
default_md          = sha256
prompt              = no
distinguished_name  = req_dn

[ req_dn ]
O  = Systems Engineering Academy
CN = SEA Intermediate CA

[ server_cert ]
basicConstraints       = CA:FALSE
subjectKeyIdentifier   = hash
authorityKeyIdentifier = keyid,issuer:always
keyUsage               = critical, digitalSignature, keyEncipherment
extendedKeyUsage       = serverAuth
authorityInfoAccess    = OCSP;URI:http://127.0.0.1:8888

[ ocsp_cert ]
basicConstraints       = CA:FALSE
subjectKeyIdentifier   = hash
authorityKeyIdentifier = keyid,issuer
keyUsage               = critical, digitalSignature
extendedKeyUsage       = critical, OCSPSigning
```

### Task 2: Generate Root CA and Intermediate CA

```bash
# 1. Root CA (ECDSA P-256)
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:prime256v1 \
  -out /var/tmp/sea-pki/root/private/root.key.pem
openssl req -config /var/tmp/sea-pki/root/openssl.cnf \
  -key /var/tmp/sea-pki/root/private/root.key.pem \
  -new -x509 -days 3650 -extensions v3_ca \
  -out /var/tmp/sea-pki/root/certs/root.cert.pem

# 2. Intermediate CA CSR & Root Signature
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:prime256v1 \
  -out /var/tmp/sea-pki/intermediate/private/intermediate.key.pem
openssl req -config /var/tmp/sea-pki/intermediate/openssl.cnf \
  -new -key /var/tmp/sea-pki/intermediate/private/intermediate.key.pem \
  -out /var/tmp/sea-pki/intermediate/intermediate.csr.pem

openssl ca -batch -config /var/tmp/sea-pki/root/openssl.cnf \
  -extensions v3_intermediate_ca -days 1825 \
  -in /var/tmp/sea-pki/intermediate/intermediate.csr.pem \
  -out /var/tmp/sea-pki/intermediate/certs/intermediate.cert.pem
```

### Task 3: Issue Leaf Server Certificate with SANs and OCSP Responder Certificate

```bash
# 1. Leaf server key & CSR with SAN
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:prime256v1 \
  -out /var/tmp/sea-pki/intermediate/private/app.sea.lab.key.pem

openssl req -new -sha256 \
  -key /var/tmp/sea-pki/intermediate/private/app.sea.lab.key.pem \
  -subj "/O=Systems Engineering Academy/CN=app.sea.lab" \
  -addext "subjectAltName=DNS:app.sea.lab,IP:127.0.0.1" \
  -out /var/tmp/sea-pki/intermediate/app.sea.lab.csr.pem

openssl ca -batch -config /var/tmp/sea-pki/intermediate/openssl.cnf \
  -extensions server_cert -days 365 \
  -in /var/tmp/sea-pki/intermediate/app.sea.lab.csr.pem \
  -out /var/tmp/sea-pki/intermediate/certs/app.sea.lab.cert.pem

# 2. Build fullchain (leaf + intermediate)
cat /var/tmp/sea-pki/intermediate/certs/app.sea.lab.cert.pem \
    /var/tmp/sea-pki/intermediate/certs/intermediate.cert.pem \
    > /var/tmp/sea-pki/intermediate/certs/app.sea.lab.fullchain.pem

# 3. OCSP Responder certificate
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:prime256v1 \
  -out /var/tmp/sea-pki/intermediate/private/ocsp.key.pem
openssl req -new -sha256 \
  -key /var/tmp/sea-pki/intermediate/private/ocsp.key.pem \
  -subj "/O=Systems Engineering Academy/CN=ocsp.sea.lab" \
  -out /var/tmp/sea-pki/intermediate/ocsp.csr.pem
openssl ca -batch -config /var/tmp/sea-pki/intermediate/openssl.cnf \
  -extensions ocsp_cert -days 365 \
  -in /var/tmp/sea-pki/intermediate/ocsp.csr.pem \
  -out /var/tmp/sea-pki/intermediate/certs/ocsp.cert.pem
```

### Task 4: Install Root CA into OS Trust Store & Start TLS 1.3 Server

```bash
# Map app.sea.lab locally
echo "127.0.0.1 app.sea.lab" | sudo tee -a /etc/hosts

# Debian/Ubuntu trust store
if [ -d /usr/local/share/ca-certificates ]; then
  sudo cp /var/tmp/sea-pki/root/certs/root.cert.pem /usr/local/share/ca-certificates/sea-root-ca.crt
  sudo update-ca-certificates
# RHEL/Rocky trust store
elif [ -d /etc/pki/ca-trust/source/anchors ]; then
  sudo cp /var/tmp/sea-pki/root/certs/root.cert.pem /etc/pki/ca-trust/source/anchors/sea-root-ca.crt
  sudo update-ca-trust extract
fi

# Start TLS 1.3 test server (in background)
openssl s_server -accept 127.0.0.1:8443 \
  -cert /var/tmp/sea-pki/intermediate/certs/app.sea.lab.fullchain.pem \
  -key /var/tmp/sea-pki/intermediate/private/app.sea.lab.key.pem \
  -tls1_3 -WWW >/tmp/sea-tls.log 2>&1 &
```

---

## 9. Expected Behavior

1. `openssl verify -CAfile root.cert.pem -untrusted intermediate.cert.pem app.sea.lab.cert.pem` returns `OK`.
2. `curl -v https://app.sea.lab:8443/` completes a TLS 1.3 handshake using the system trust store without `-k`.
3. Revoking a certificate updates `index.txt` (`R`), updates the CRL, and causes the OCSP responder to report `Cert Status: revoked`.

---

## 10. Verification Procedure

```bash
# 1. Offline chain verification
openssl verify \
  -CAfile /var/tmp/sea-pki/root/certs/root.cert.pem \
  -untrusted /var/tmp/sea-pki/intermediate/certs/intermediate.cert.pem \
  /var/tmp/sea-pki/intermediate/certs/app.sea.lab.cert.pem

# 2. Inspect SANs and extensions
openssl x509 -in /var/tmp/sea-pki/intermediate/certs/app.sea.lab.cert.pem -noout -text | grep -A3 "Subject Alternative Name"

# 3. Live TLS 1.3 handshake verification
echo | openssl s_client -connect 127.0.0.1:8443 -servername app.sea.lab -tls1_3 2>/dev/null | grep -E 'Protocol|Cipher|Verify return code'
# Expected: Verify return code: 0 (ok)

curl -sI https://app.sea.lab:8443/ | head -n 3

# 4. CRL and OCSP verification
openssl ca -config /var/tmp/sea-pki/intermediate/openssl.cnf -gencrl \
  -out /var/tmp/sea-pki/intermediate/crl/intermediate.crl.pem
openssl crl -in /var/tmp/sea-pki/intermediate/crl/intermediate.crl.pem -noout -text | head -n 10

# Start OCSP responder and query status
openssl ocsp -port 127.0.0.1:8888 \
  -index /var/tmp/sea-pki/intermediate/index.txt \
  -CA /var/tmp/sea-pki/intermediate/certs/intermediate.cert.pem \
  -rkey /var/tmp/sea-pki/intermediate/private/ocsp.key.pem \
  -rsigner /var/tmp/sea-pki/intermediate/certs/ocsp.cert.pem \
  -nrequest 1 >/tmp/sea-ocsp.log 2>&1 &

openssl ocsp -CAfile /var/tmp/sea-pki/root/certs/root.cert.pem \
  -issuer /var/tmp/sea-pki/intermediate/certs/intermediate.cert.pem \
  -cert /var/tmp/sea-pki/intermediate/certs/app.sea.lab.cert.pem \
  -url http://127.0.0.1:8888 \
  -VAfile /var/tmp/sea-pki/intermediate/certs/ocsp.cert.pem
```

---

## 11. Deliberate Failure Scenarios

### Failure Scenario A: Incomplete Certificate Chain (Missing Intermediate)

1. Restart `openssl s_server` serving **only** `app.sea.lab.cert.pem` (instead of `app.sea.lab.fullchain.pem`).
2. Run `openssl s_client -connect 127.0.0.1:8443 -servername app.sea.lab` and `curl https://app.sea.lab:8443/`.
3. **Symptom**: `Verify return code: 21 (unable to verify the first certificate)` and `curl: (60) SSL certificate problem: unable to get local issuer certificate`. The client trusts the Root CA, not the Intermediate CA directly, so the server must send the intermediate in the TLS `Certificate` message.

### Failure Scenario B: Hostname / SAN Mismatch

1. Connect using `https://localhost:8443/` (where `localhost` is **not** in `subjectAltName=DNS:app.sea.lab,IP:127.0.0.1`).
2. **Symptom**: `curl: (60) SSL: no alternative certificate subject name matches target host name 'localhost'`. Modern TLS clients ignore `CN` and validate strictly against `SAN`.

---

## 12. Troubleshooting

1. **Chain depth & issuer linkage**: `openssl s_client -showcerts -connect 127.0.0.1:8443 -servername app.sea.lab </dev/null` — verify `depth=0` (leaf) issuer matches `depth=1` (intermediate) subject, and `depth=1` issuer matches the trusted Root CA.
2. **Trust store refresh**: Confirm the Root CA file ends in `.crt` (Debian/Ubuntu `update-ca-certificates` ignores `.pem` extensions!) and exists in `/etc/ssl/certs/ca-certificates.crt` (Debian) or `/etc/pki/tls/certs/ca-bundle.crt` (RHEL).
3. **Revocation test**: Revoke `app.sea.lab.cert.pem` with `openssl ca -config /var/tmp/sea-pki/intermediate/openssl.cnf -revoke ...`, regenerate the CRL, and verify `openssl verify -crl_check -CRLfile ...` fails with `certificate revoked`.

---

## 13. Cleanup and Reset

```bash
pkill -f "openssl s_server" || true
pkill -f "openssl ocsp" || true
sudo sed -i '/127\.0\.0\.1 app\.sea\.lab/d' /etc/hosts

if [ -f /usr/local/share/ca-certificates/sea-root-ca.crt ]; then
  sudo rm -f /usr/local/share/ca-certificates/sea-root-ca.crt
  sudo update-ca-certificates --fresh
elif [ -f /etc/pki/ca-trust/source/anchors/sea-root-ca.crt ]; then
  sudo rm -f /etc/pki/ca-trust/source/anchors/sea-root-ca.crt
  sudo update-ca-trust extract
fi

rm -rf /var/tmp/sea-pki /tmp/sea-tls.log /tmp/sea-ocsp.log
```

---

## 14. Extension Challenges

1. **Mutual TLS (mTLS)**: Issue a client certificate with `extendedKeyUsage = clientAuth`, start `openssl s_server` with `-Verify 2 -CAfile root_and_int.pem`, and authenticate with `curl --cert client.pem --key client.key https://app.sea.lab:8443/`.
2. **RSA vs. ECDSA & Cipher Suites**: Re-issue a leaf key using `RSA 2048` and inspect negotiated TLS 1.3 cipher suites (`TLS_AES_256_GCM_SHA384` vs `TLS_CHACHA20_POLY1305_SHA256`).
3. **Automated ACME / Certbot**: Stand up a local `step-ca` or `pebble` ACME server and automate certificate issuance and renewal via `certbot`.
