# F3: Cryptography Foundations

**Domain:** F — DNS, DHCP, Time Sync, Cryptography & PKI  
**Status:** Complete  
**Prerequisites:** Binary/hexadecimal arithmetic, modular arithmetic basics, Linux system calls, file permissions (`umask`).

---

## 1. The Engineering Challenge: Cryptographic Security in Untrusted Channels

Modern enterprise systems communicate across untrusted public networks, multi-tenant cloud virtual switches, and physical cables susceptible to passive packet inspection and active injection.

Under the **Dolev-Yao threat model**, an attacker on the network has the capability to:
1. **Eavesdrop** on all raw network frames.
2. **Modify or corrupt** payloads in transit.
3. **Inject arbitrary packets** claiming to originate from authorized hosts.
4. **Replay previously captured valid messages**.

Relying on cleartext protocols or obsolete cryptographic algorithms (such as MD5, SHA-1, DES, or unauthenticated AES-CBC) leads to catastrophic security failures:
- **Padding Oracle Attacks:** Decrypting unauthenticated ciphertexts byte-by-byte by observing application error timing or padding responses.
- **Nonce-Reuse Catastrophes:** Using the same initialization vector with the same symmetric key leaks the underlying XOR keystream and destroys authenticity.
- **Broken Forward Secrecy:** Encrypting sessions directly with long-term server private keys allows an adversary who steals the private key months later to retroactively decrypt all historical captured traffic.

Our operational mission in this lesson:
- Inspect Linux kernel entropy harvesting (`getrandom`, `/dev/urandom`) and CPU hardware cryptographic acceleration (`AES-NI`, `CLMUL`).
- Configure OpenSSL 3.x system security provider settings in `/etc/ssl/openssl.cnf` to enforce secure defaults.
- Generate standard PKCS#8 private keys using modern elliptic curves (**Ed25519** and **X25519**).
- Digitally sign and verify software artifacts and configurations using `openssl pkeyutl`.
- Perform authenticated symmetric encryption (AEAD) and derive ephemeral shared keys with Perfect Forward Secrecy (PFS).
- Break, diagnose, and fix real cryptographic failure scenarios.

---

## 2. Step 1: Inspect Kernel Entropy and Cryptographic Acceleration

Before generating any keys or running cryptographic operations, verify that the Linux kernel environment has initialized its Cryptographically Secure Pseudo-Random Number Generator (CSPRNG) and detected hardware acceleration instructions.

Run these diagnostic commands:

```bash
cat /proc/sys/kernel/random/entropy_avail
```

### Understand the entropy command and output

- `/proc/sys/kernel/random/entropy_avail`: Virtual kernel file reporting the estimated bits of entropy available in the kernel pool.
- In modern Linux kernels (5.6 and newer), the kernel CSPRNG uses a ChaCha20-based design seeded from hardware timing jitter, interrupts, and CPU hardware instructions (`RDRAND`/`RDSEED`).
- Output: A value of `256` indicates the entropy pool is fully seeded and ready to supply non-blocking, cryptographically secure random bytes via `getrandom(2)`.

Inspect CPU hardware acceleration flags:

```bash
lscpu | grep -E 'aes|pclmulqdq|rdrand|sha_ni'
```

- `lscpu`: Displays CPU architecture information from `/proc/cpuinfo`.
- `grep -E`: Filters for critical cryptographic instruction sets:
  - `aes`: Intel/AMD AES-NI instructions, providing dedicated hardware execution of AES rounds in constant time (protecting against CPU cache-timing attacks).
  - `pclmulqdq`: Carry-less multiplication, required for high-speed GHASH computation in AES-GCM mode.
  - `rdrand`: On-chip hardware thermal random number generator.
  - `sha_ni`: Hardware acceleration for SHA-1 and SHA-256.

Check OpenSSL version and loaded providers:

```bash
openssl version -a
openssl list -providers
```

- `openssl version -a`: Prints the OpenSSL version, build date, platform flags, and configuration directories (`OPENSSLDIR: "/usr/lib/ssl"`). OpenSSL 3.x is the standard on Debian 12 and enterprise Linux distributions.
- `openssl list -providers`: Shows active cryptographic algorithm providers. The `default` provider contains modern, secure algorithms. Legacy insecure algorithms (such as MD5, RC4, and Blowfish) are deliberately isolated in the `legacy` provider.

---

## 3. Step 2: Configure System OpenSSL Providers (/etc/ssl/openssl.cnf)

Open `/etc/ssl/openssl.cnf` to configure daemon-wide cryptographic policies:

```bash
sudo nano /etc/ssl/openssl.cnf
```

Inspect and configure the top-level provider initialization block:

```ini
openssl_conf = default_modules

[default_modules]
ssl_conf = ssl_module
providers = provider_sect

[provider_sect]
default = default_sect

[default_sect]
activate = 1

[ssl_module]
system_default = crypto_policy

[crypto_policy]
MinProtocol = TLSv1.3
CipherString = DEFAULT@SECLEVEL=2
```

### Understand what you just configured line by line

**First: Top-Level Module Pointers**

```ini
openssl_conf = default_modules

[default_modules]
ssl_conf = ssl_module
providers = provider_sect
```

- `openssl_conf = default_modules`: Mandatory root directive. Instructs `libcrypto` to look for the section `[default_modules]` upon library initialization.
- `ssl_conf = ssl_module`: Points to the configuration section governing SSL/TLS client and server defaults.
- `providers = provider_sect`: Declares the section that specifies which cryptographic algorithm providers are loaded into memory.

**Second: Provider Activation**

```ini
[provider_sect]
default = default_sect

[default_sect]
activate = 1
```

- `default = default_sect`: Associates the name `default` with section `[default_sect]`.
- `activate = 1`: Explicitly loads the standard OpenSSL 3.x algorithm provider. This provides modern constant-time implementations of AES, ChaCha20-Poly1305, SHA-2, SHA-3, RSA, ECDSA, Ed25519, and X25519. By omitting the `legacy` provider block, obsolete algorithms like RC4 and MD5 cannot be accidentally loaded by services.

**Third: Default SSL/TLS Hardening**

```ini
[ssl_module]
system_default = crypto_policy

[crypto_policy]
MinProtocol = TLSv1.3
CipherString = DEFAULT@SECLEVEL=2
```

- `system_default = crypto_policy`: Injects global cryptographic parameters into all applications that link against OpenSSL (such as Nginx, Postfix, and curl).
- `MinProtocol = TLSv1.3`: Sets the minimum acceptable TLS protocol version to TLS 1.3, preventing protocol downgrade attacks to TLS 1.0 or 1.1.
- `CipherString = DEFAULT@SECLEVEL=2`: Enforces Security Level 2 across all cipher strings. At Level 2, RSA and Diffie-Hellman keys smaller than 2048 bits are rejected, and SHA-1 signatures are prohibited.

---

## 4. Step 3: Generate PKCS#8 Cryptographic Keys (Ed25519 and X25519)

We will now generate modern asymmetric keys using `openssl genpkey`. 

Create an isolated directory for our cryptographic lab:

```bash
mkdir -p ~/crypto-lab && cd ~/crypto-lab
```

Generate an **Ed25519** private key for digital signatures:

```bash
(umask 077 && openssl genpkey -algorithm Ed25519 -out release-sign.key)
```

Extract the corresponding public key:

```bash
openssl pkey -in release-sign.key -pubout -out release-sign.pub
```

### Understand the key generation commands line by line

- `(umask 077 && ...)`: Executes the command in a subshell with a strict file creation mask (`umask 077`). Any file created inside this subshell receives permissions `0600` (read/write strictly by the file owner, completely inaccessible to other local users).
- `openssl genpkey`: Modern unified OpenSSL command for generating asymmetric private keys in standard PKCS#8 format. Unlike legacy `openssl genrsa`, `genpkey` supports modern elliptic curves.
- `-algorithm Ed25519`: Selects the Edwards-curve Digital Signature Algorithm (RFC 8032) using Curve25519. Ed25519 provides 128-bit security with small 32-byte keys, constant-time operations immune to cache-timing attacks, and deterministic signatures.
- `-out release-sign.key`: Specifies the destination file for the private key PEM.
- `openssl pkey`: Unified utility for inspecting and converting public and private keys.
- `-in release-sign.key`: The input private key file.
- `-pubout`: Instructs OpenSSL to extract and output only the public key component.
- `-out release-sign.pub`: The destination file for the public key.

Inspect the generated private key structure:

```bash
openssl pkey -in release-sign.key -text -noout
```

- `-text`: Decodes and prints the mathematical parameters of the key to stdout.
- `-noout`: Suppresses the raw Base64 PEM header and footer block.
- Expected output:
  ```
  ED25519 Private-Key:
  priv:
      4a:12:ef:...
  pub:
      8c:9a:31:...
  ```

---

## 5. Step 4: Digitally Sign and Verify Release Manifests

Digital signatures provide **authenticity** (proof of sender identity) and **integrity** (proof that the data has not been modified).

Create a sample release manifest file:

```bash
printf "commit 4bde180\nversion 1.0.0\nbuild 20261130\n" > manifest.txt
```

Sign the manifest using the private key:

```bash
openssl pkeyutl -sign -inkey release-sign.key -rawin -in manifest.txt -out manifest.sig
```

Verify the signature using the public key:

```bash
openssl pkeyutl -verify -pubin -inkey release-sign.pub -rawin -in manifest.txt -sigfile manifest.sig
```

### Understand the signature commands and arguments

- `openssl pkeyutl`: Low-level cryptographic utility providing direct access to public-key algorithm operations (signing, verification, encryption, derivation).
- `-sign`: Specifies the cryptographic signing operation.
- `-inkey release-sign.key`: Specifies the signing key file (the private key).
- `-rawin`: Critical parameter. Instructs `pkeyutl` that the input file contains raw message bytes rather than a pre-hashed digest. Ed25519 natively hashes the message as part of its internal signing algorithm.
- `-in manifest.txt`: The input file to sign.
- `-out manifest.sig`: The binary signature output file (64 bytes long for Ed25519).
- `-verify`: Specifies the signature verification operation.
- `-pubin`: Indicates that the key provided via `-inkey` is a public key, not a private key.
- `-sigfile manifest.sig`: Specifies the signature file to validate against the data in `-in`.
- Expected verification output: `Signature Verified Successfully` exiting with return code 0.

---

## 6. Step 5: Authenticated Symmetric Encryption (AEAD) and Benchmarking

Symmetric encryption uses a single shared secret key for both encryption and decryption. In modern engineering, we strictly use **Authenticated Encryption with Associated Data (AEAD)**.

AEAD ciphers (such as **AES-256-GCM** and **ChaCha20-Poly1305**) provide:
1. **Confidentiality:** Data is encrypted into ciphertext.
2. **Authenticity & Integrity:** A 128-bit authentication tag guarantees that neither the ciphertext nor the Associated Data (such as unencrypted packet headers) has been modified.

Benchmark both AEAD ciphers on your hardware:

```bash
openssl speed -evp aes-256-gcm chacha20-poly1305
```

- `speed`: OpenSSL benchmarking engine.
- `-evp`: Utilizes the EVP high-level interface, ensuring that CPU hardware acceleration (`AES-NI`) is active during tests.
- Compare throughput on 1024-byte and 8192-byte blocks. On hardware with `AES-NI`, AES-256-GCM typically achieves speeds exceeding 5 GB/s. On platforms without AES hardware support (such as low-power ARM CPUs), ChaCha20-Poly1305 provides superior performance.

Generate secure keys and nonces using the kernel CSPRNG:

```bash
openssl rand -hex 32 > symmetric.key
openssl rand -hex 12 > nonce.hex
```

- `openssl rand`: Queries the Linux CSPRNG via `getrandom(2)` to generate unpredictable random bytes.
- `-hex 32`: Generates 32 random bytes (256 bits) represented as 64 hexadecimal characters, suitable for an AES-256 or ChaCha20 key.
- `-hex 12`: Generates 12 random bytes (96 bits), the standard nonce (Initialization Vector) length for AES-GCM and ChaCha20-Poly1305.
- **The Nonce Security Invariant:** In AES-GCM and ChaCha20-Poly1305, **never reuse a nonce with the same key**. Reusing a nonce allows an attacker to compute the XOR of two plaintexts and mathematically recover the authentication tag key!

---

## 7. Step 6: Diffie-Hellman Key Derivation (X25519) and Forward Secrecy

When two network nodes communicate, they must establish a shared symmetric session key without sending the key over the wire. This is accomplished using **Elliptic Curve Diffie-Hellman (ECDH)** over Curve25519 (**X25519**, RFC 7748).

Simulate two communicating hosts: Node 1 (client) and Node 2 (server).

Generate keypairs for both nodes:

```bash
(umask 077 && openssl genpkey -algorithm X25519 -out node1.key)
openssl pkey -in node1.key -pubout -out node1.pub

(umask 077 && openssl genpkey -algorithm X25519 -out node2.key)
openssl pkey -in node2.key -pubout -out node2.pub
```

Now derive the shared secret on Node 1 using its private key and Node 2's public key:

```bash
openssl pkeyutl -derive -inkey node1.key -peerkey node2.pub -out secret1.bin
```

Derive the shared secret on Node 2 using its private key and Node 1's public key:

```bash
openssl pkeyutl -derive -inkey node2.key -peerkey node1.pub -out secret2.bin
```

### Understand the derivation parameters

- `-derive`: Instructs OpenSSL to perform key agreement (Diffie-Hellman scalar multiplication).
- `-inkey <private-key>`: The local node's private key scalar.
- `-peerkey <public-key>`: The remote peer's public key point received over the network.
- `-out <file>`: The resulting 32-byte shared secret point on the elliptic curve.

Verify that both nodes derived the exact same shared secret:

```bash
cmp secret1.bin secret2.bin
```

- `cmp`: Byte-by-byte file comparison utility.
- If the files are identical, `cmp` outputs nothing and exits with status 0.

### Why this achieves Perfect Forward Secrecy (PFS)

Node 1 and Node 2 generate fresh `node1.key` and `node2.key` pairs for each new session. As soon as `secret1.bin` is derived and fed into a Key Derivation Function (HKDF), the ephemeral private keys are erased from RAM. Even if an adversary captures all network traffic and later compromises the server's long-term identity keys, past sessions cannot be decrypted because the ephemeral private keys no longer exist anywhere in the world.

---

## 8. Step 7: Break It, Diagnose It, Fix It

### Failure Scenario 1: Digital Signature Verification Fails Due to Data Tampering

**The Injected Fault:**  
An adversary or corrupted transfer alters a single byte in `manifest.txt`:

```bash
echo "# corrupted" >> manifest.txt
```

**The Observable Symptom:**  
Verification fails immediately:

```bash
openssl pkeyutl -verify -pubin -inkey release-sign.pub -rawin -in manifest.txt -sigfile manifest.sig
```

Output:
```
Signature Verification Failure
```
The command exits with return code 1.

**Diagnostic Procedure:**  
1. Check file size and line count against original manifest metadata:
   ```bash
   wc -l manifest.txt
   ```
2. Verify the hash digest of the received file against a known-good checksum:
   ```bash
   sha256sum manifest.txt
   ```

**The Fix:**  
Restore the authentic, untampered manifest file. The digital signature mathematically guarantees that not even a single bit of payload modification can escape detection.

---

### Failure Scenario 2: Insecure File Permissions on Private Keys

**The Injected Fault:**  
A developer or automation script creates a private key without setting `umask`, leaving permissions as `0644`:

```bash
chmod 644 release-sign.key
```

**The Observable Symptom:**  
Any unprivileged user or compromised service account running on the same multi-user Linux host can read `release-sign.key` and forge release signatures.

**Diagnostic Procedure:**  
Audit file permissions across the cryptographic directory:

```bash
ls -l *.key
```

If permissions display `-rw-r--r--`, the private key is world-readable!

**The Fix:**  
Immediately lock down file permissions:

```bash
chmod 600 *.key
```

Ensure automation scripts use `(umask 077 && openssl genpkey ...)` to prevent race conditions during file creation.

---

### Failure Scenario 3: Legacy Insecure Cipher Blocked by System Security Level

**The Injected Fault:**  
A legacy script attempts to encrypt data using DES or RC4 under modern OpenSSL defaults:

```bash
openssl enc -rc4 -in manifest.txt -out manifest.enc
```

**The Observable Symptom:**  
The command fails with error:
```
Error setting cipher
0030...:error:0308010C:digital envelope routines:inner_evp_generic_fetch:unsupported:...
```

**Diagnostic Procedure:**  
1. Check active algorithm providers:
   ```bash
   openssl list -providers
   ```
2. Check if the algorithm belongs to the legacy provider:
   ```bash
   openssl list -cipher-algorithms -provider legacy
   ```
   RC4, DES, and Blowfish are listed only under `legacy`.

**The Fix:**  
Do not attempt to activate the legacy provider in production. Modernize the application to use AES-256-GCM or ChaCha20-Poly1305. Obsolete ciphers have known practical cryptanalytic breaks and must remain disabled.

---

## 9. Step 8: Practical Engineering Challenge

To prove mastery of cryptographic foundations, write an automated shell verification script named `verify-artifact.sh`:

1. **Script Requirements:**
   - The script accepts two arguments: `<artifact-file>` and `<signature-file>`.
   - The script verifies the signature against `/etc/ssl/certs/release-signer.pub` using `openssl pkeyutl`.
   - If the signature is valid, print `[OK] Artifact integrity and authenticity verified` and exit with code 0.
   - If the file has been tampered with or the signature is invalid, print `[FAIL] Security violation: signature mismatch` to stderr and exit with code 1.
2. **Verification Criteria:**
   - Test your script with a freshly signed configuration file and observe clean exit 0.
   - Append a space to the file and verify that the script reliably catches the tamper, outputs the error message to stderr, and exits with code 1.
