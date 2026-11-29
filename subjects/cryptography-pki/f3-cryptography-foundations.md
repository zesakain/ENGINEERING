# F3: Cryptography Foundations

**Domain:** F — DNS, DHCP, Time Sync, Cryptography & PKI  
**Status:** Complete  
**Prerequisites:** Binary/hexadecimal arithmetic, modular arithmetic basics, Linux system calls and `/dev` / `/proc` filesystems.

---

## 1. Introduction and Problem Definition

### What Applied Cryptography Is
Applied cryptography is the mathematical and systems engineering discipline of transforming data so that **confidentiality**, **integrity**, **authenticity**, and **non-repudiation** hold even when an active adversary controls the entire communication channel (Dolev-Yao threat model).

### The Problems It Solves
Standard network protocols (IP, TCP, UDP, HTTP, DNS) transmit cleartext packets across untrusted routers, switches, and wireless links. Without cryptographic primitives:
1. **Passive eavesdropping** exposes credentials, session tokens, and payloads.
2. **Active tampering (MITM)** alters packets in transit without detection.
3. **Spoofing** allows any host to impersonate a server or client.
4. **Key distribution paradox:** Two parties who have never met cannot agree on a shared secret over a public wire using symmetric encryption alone.

### Why Naive Approaches Fail
- **Security through obscurity / custom XOR ciphers:** Broken in milliseconds via frequency analysis or known-plaintext attacks.
- **Unauthenticated encryption (e.g., AES-CBC without a MAC):** Vulnerable to chosen-ciphertext and padding oracle attacks—an attacker can flip bits in ciphertext to predictably alter decrypted plaintext.
- **Static PRNGs (e.g., `rand()` seeded with `time(NULL)`):** Predictable output allows attackers to recover session keys and private keys.

---

## 2. History and Terminology

### Historical Evolution
- **1976 (Diffie-Hellman, New Directions in Cryptography):** Solved the key-distribution problem via asymmetric modular exponentiation.
- **1977 (RSA):** First practical public-key encryption and signature scheme.
- **1997–2001 (AES / Rijndael, NIST FIPS 197):** Replaced aging 56-bit DES with 128/192/256-bit block cipher.
- **2005–2015 (ECC & AEAD):** Elliptic Curve Cryptography (Curve25519/Ed25519) and Authenticated Encryption with Associated Data (AES-GCM, ChaCha20-Poly1305) became mandatory modern standards, eliminating padding oracles and oversized RSA keys.

### Canonical Vocabulary
| Term | Definition |
| :--- | :--- |
| **Entropy** | Unpredictability (randomness) harvested from physical hardware events (interrupt timings, RDRAND, TPM, jitter). |
| **CSPRNG** | Cryptographically Secure Pseudo-Random Number Generator — deterministic algorithm seeded by entropy whose output is computationally indistinguishable from true randomness. |
| **AEAD** | Authenticated Encryption with Associated Data — provides confidentiality, integrity, and authenticity in one primitive (e.g., AES-GCM, ChaCha20-Poly1305). |
| **Nonce / IV** | Number Used Once / Initialization Vector — ensures identical plaintexts encrypt to different ciphertexts. **Never reuse a nonce with the same key in GCM or ChaCha20.** |
| **Preimage Resistance** | Given $H(m)$, computationally infeasible to find $m$. |
| **Collision Resistance** | Computationally infeasible to find any $m_1 \neq m_2$ such that $H(m_1) = H(m_2)$. |
| **Forward Secrecy (FS / PFS)** | Compromise of long-term private keys does not decrypt past recorded sessions because ephemeral per-session keys were negotiated via (EC)DHE and discarded. |
| **KDF** | Key Derivation Function (e.g., HKDF, Argon2id) — stretches shared secrets or passwords into uniform cryptographic keys. |

---

## 3. Fundamentals

### 3.1 Entropy and CSPRNGs
Cryptographic keys are only as strong as the randomness used to generate them. A CSPRNG takes a small seed of high-entropy bits (e.g., 256 bits) and expands it into arbitrary-length pseudorandom output using a one-way mixing function (ChaCha20 in modern Linux kernels).

### 3.2 Symmetric Cryptography & Block Modes
Symmetric algorithms use the **same secret key** for encryption and decryption (fast, hardware-accelerated via AES-NI):
- **ECB (Electronic Codebook):** Encrypts each 16-byte block independently. **Broken** — identical plaintext blocks produce identical ciphertext blocks (leaks patterns).
- **CBC (Cipher Block Chaining):** XORs each plaintext block with the previous ciphertext block. Requires PKCS#7 padding and a separate Encrypt-then-MAC; vulnerable to padding oracle attacks if misimplemented.
- **CTR (Counter Mode):** Turns a block cipher into a stream cipher by encrypting `Nonce || Counter` and XORing with plaintext. No padding needed, parallelizable, but provides **no integrity**.
- **AES-GCM (Galois/Counter Mode, NIST SP 800-38D):** Combines AES-CTR with GHASH authentication over both ciphertext and Additional Authenticated Data (AAD), producing a 128-bit authentication tag.
- **ChaCha20-Poly1305 (RFC 8439):** ARX stream cipher (ChaCha20) + Wegman-Carter MAC (Poly1305). Constant-time in software without AES-NI hardware, immune to cache-timing attacks.

### 3.3 Cryptographic Hash Functions
Deterministic one-way compression functions mapping arbitrary input to fixed-length digests:
- **Broken:** MD5 (128-bit), SHA-1 (160-bit) — practical collision attacks exist; **never** use for signatures or certificates.
- **SHA-2 (FIPS 180-4):** SHA-256, SHA-384, SHA-512 (Merkle-Damgård construction; 128–256 bits of collision resistance).
- **SHA-3 (FIPS 202):** Keccak sponge construction (SHA3-256, SHA3-512, SHAKE128/256) — structurally independent backup to SHA-2.

### 3.4 MAC and HMAC
A **Message Authentication Code (MAC)** proves integrity and authenticity using a shared secret key. **HMAC (RFC 2104)** wraps a hash function:
$$\text{HMAC}(K, m) = H\big((K' \oplus \text{opad}) \,\|\, H((K' \oplus \text{ipad}) \,\|\, m)\big)$$
Unlike raw `H(K || m)`, HMAC is immune to length-extension attacks on Merkle-Damgård hashes (SHA-256).

### 3.5 Asymmetric Cryptography, Key Exchange & Signatures
- **RSA (RFC 8017):** Relies on the hardness of integer factorization ($n = p \cdot q$). Requires 2048–4096-bit keys; slow; **always** requires proper padding (`OAEP` for encryption, `PSS` for signatures).
- **Elliptic Curve Cryptography (ECC):** Relies on the Elliptic Curve Discrete Logarithm Problem (ECDLP). A 256-bit ECC key provides ~128-bit security (equivalent to 3072-bit RSA) with much smaller keys and faster operations:
  - **NIST P-256 (`secp256r1`) / P-384 (`secp384r1`):** Widely supported in enterprise PKI/TLS.
  - **Curve25519:** Modern safe-curve design by Daniel J. Bernstein: **X25519** (RFC 7748) for ECDH key exchange, **Ed25519** (RFC 8032) for deterministic digital signatures.
- **Diffie-Hellman (DH) / ECDHE:** Two parties exchange ephemeral public values ($g^a \bmod p$, $g^b \bmod p$ or EC points $aG, bG$) to derive identical shared secret $g^{ab}$ without ever transmitting it. Combined with digital signatures (to prevent active MITM) and discarded after the session, **ECDHE** guarantees **Forward Secrecy**.

---

## 4. Architecture

### Hybrid Cryptosystem (How Real Protocols Work)
Asymmetric cryptography is orders of magnitude slower than symmetric AEAD and has strict message-size limits. Real systems (TLS, SSH, WireGuard, Age) combine all four primitives:

```mermaid
flowchart LR
    A["Asymmetric Signature (Ed25519/RSA-PSS)\nAuthenticates Server Identity"] --> B["Ephemeral Key Exchange (ECDHE / X25519)\nEstablishes Shared Secret with Forward Secrecy"]
    B --> C["KDF (HKDF-SHA256)\nDerives Directional AEAD Keys + Nonces"]
    C --> D["Symmetric AEAD (AES-256-GCM / ChaCha20-Poly1305)\nEncrypts & Authenticates Bulk Data"]
```

---

## 5. Internal Mechanisms

### 5.1 Linux Kernel CSPRNG (`/dev/random`, `/dev/urandom`, `getrandom(2)`)
- **Modern Linux (5.6+):** Both `/dev/random` and `/dev/urandom` read from the **same** ChaCha20-based kernel CSPRNG seeded by interrupt jitter, hardware RNGs (`RDRAND`/`RDSEED`), and `jitterentropy`.
- **Historical myth vs. reality:** Historically `/dev/random` blocked whenever an "entropy estimator" decremented to zero, causing server hangs during boot/TLS keygen. Today, `/dev/random` only blocks until the CSPRNG is **initially seeded** once after boot (typically milliseconds), after which it never blocks.
- **`getrandom(2)` syscall:** Preferred over opening `/dev/urandom` because it requires no file descriptor (immune to FD-exhaustion attacks or chroot jails missing `/dev/urandom`) and blocks cleanly until initial kernel seeding completes (`GRND_RANDOM` is a legacy no-op in modern kernels).

### 5.2 Constant-Time Execution & Side Channels
If an implementation branches (`if (bit == 1)`) or indexes memory (`table[secret_byte]`) based on secret key bits, attackers can measure **CPU cache-timing** or **execution time** to extract private keys. Modern primitives (X25519, Ed25519, ChaCha20-Poly1305, AES-NI) are engineered to run in strictly constant time.

---

## 6. Dependencies

| Dependency | Reason Required |
| :--- | :--- |
| **Kernel CSPRNG (`getrandom(2)`)** | Supplies unpredictable seeds for keys, nonces, and ephemeral ECDHE scalars. |
| **Hardware RNG / Jitter (`RDRAND`, `virtio-rng`, TPM)** | Accelerates early-boot CSPRNG seeding in VMs/containers that lack physical disk/keyboard interrupts. |
| **CPU ISA Extensions (`AES-NI`, `CLMUL`, `AVX2`, `ARMv8 Crypto`)** | Provides hardware-accelerated, constant-time AES-GCM and SHA-256. |
| **Cryptographic Libraries (`libcrypto` / OpenSSL, `libsodium`)** | Implements audited, constant-time primitives; never roll custom crypto. |

---

## 7. Command-Line Interface (13-Dimension Analysis)

### `openssl` (Cryptographic Primitives Subcommands: `dgst`, `enc`, `genpkey`, `rand`, `speed`)
1. **Binary identity:** `/usr/bin/openssl` — package `openssl` (Debian/Ubuntu and RHEL-family).
2. **Purpose & problem solved:** Exposes OpenSSL's `libcrypto` primitives (hashing, HMAC, symmetric encryption, key generation, CSPRNG bytes, benchmarking) from the shell.
3. **Syntax grammar:** `openssl <command> [options] [args]`
4. **Options & modifiers:**
   - `openssl rand -hex 32`: Generates 32 CSPRNG bytes (256 bits) as hex.
   - `openssl dgst -sha256 -hmac "secret" file.bin`: Computes HMAC-SHA256.
   - `openssl genpkey -algorithm Ed25519 -out ed.key`: Generates modern ECC private key (replaces legacy `genrsa`).
   - `openssl enc -aes-256-cbc -pbkdf2 -iter 100000 -salt -in plain.txt -out enc.bin`: Password-based file encryption (note: `openssl enc` does **not** support AEAD modes like GCM safely on CLI; use `age` or `gpg` for authenticated file encryption).
   - `openssl speed -evp aes-256-gcm chacha20-poly1305`: Benchmarks hardware vs software throughput.
5. **Input:** Files (`-in`), `stdin`, passphrases (`-pass`), RNG state.
6. **Output:** `stdout` (PEM/hex/binary); `stderr` for errors.
7. **Side effects:** Creates key/ciphertext files; verify `umask 077` before writing private keys.
8. **Permissions:** Unprivileged user; file read/write permissions apply.
9. **Exit status:** `0` = success; non-zero = bad arguments, file error, or decryption/verification failure.
10. **Verification:** `openssl pkey -in ed.key -text -noout` inspects key parameters; `sha256sum` cross-checks digests.
11. **Error diagnosis:** `bad decrypt` -> wrong password, wrong cipher, or missing `-pbkdf2`; `error setting digest` -> algorithm disabled by system crypto policy.
12. **Discovery:** `man 1 openssl`, `openssl list -cipher-algorithms`, `openssl list -digest-algorithms`.
13. **Distribution/version notes:** OpenSSL 3.x (Debian 12+, RHEL 9+) uses **providers** (`default`, `fips`, `legacy`), moving legacy algorithms like MD5/RC4/BF into the `legacy` provider.

---

## 8. Configuration Language (System Crypto Policies & OpenSSL Providers)

### 8.1 RHEL-Family System-Wide Crypto Policies (`/etc/crypto-policies/`)
RHEL 8/9/Fedora centralize cryptographic minimums across OpenSSL, GnuTLS, NSS, and OpenSSH:
- **Levels:** `DEFAULT`, `FUTURE` (256-bit symmetric / 3072-bit RSA+), `LEGACY` (re-enables SHA-1/TLS 1.0/1.1), `FIPS`.
- **Tool:** `update-crypto-policies --show` / `update-crypto-policies --set FUTURE`.

### 8.2 OpenSSL 3.x `openssl.cnf` Provider Configuration
- **Parser:** `libcrypto` reads `/etc/ssl/openssl.cnf` (Debian) or `/etc/pki/tls/openssl.cnf` (RHEL) at library initialization (`OPENSSL_CONF`).
- **Structure:** INI-style sections (`[provider_sect]`, `[default_sect]`, `[fips_sect]`).

```ini
openssl_conf = openssl_init

[openssl_init]
providers = provider_sect

[provider_sect]
default = default_sect
# fips = fips_sect   # Uncomment when FIPS 140-3 module is enabled

[default_sect]
activate = 1
```

---

## 9. Installation and Implementation

### Debian / Ubuntu vs. RHEL-Family Comparison
| Aspect | Debian / Ubuntu | RHEL / Rocky / AlmaLinux |
| :--- | :--- | :--- |
| **OpenSSL Config** | `/etc/ssl/openssl.cnf` | `/etc/pki/tls/openssl.cnf` |
| **System Crypto Policy** | Configured per-application (`/etc/ssl/openssl.cnf` `MinProtocol`/`CipherString`) | Centralized `/etc/crypto-policies/` (`update-crypto-policies`) |
| **Hardware RNG Daemon** | `rng-tools-debian` (optional on 5.6+ kernels) | `rngd` (optional on 5.6+ kernels) |

### Inspecting Kernel Entropy & CPU Acceleration
```bash
cat /proc/sys/kernel/random/entropy_avail   # Reports 256 in modern 5.10+ kernels (full pool)
lscpu | grep -oE 'aes|pclmulqdq|rdrand|sha_ni'
openssl speed -evp aes-256-gcm
```

---

## 10. Verification

- **CSPRNG health:** `dd if=/dev/urandom bs=32 count=1 status=none | xxd` (or `openssl rand -hex 32`).
- **Signature round-trip:**
  ```bash
  openssl genpkey -algorithm Ed25519 -out sign.key
  openssl pkey -in sign.key -pubout -out sign.pub
  echo "release-v1.0" > msg.txt
  openssl pkeyutl -sign -inkey sign.key -rawin -in msg.txt -out msg.sig
  openssl pkeyutl -verify -pubin -inkey sign.pub -rawin -in msg.txt -sigfile msg.sig
  # Expected: Signature Verified Successfully
  ```

---

## 11. Troubleshooting

### 10-Step Diagnostic Method
1. Check OpenSSL version and active providers (`openssl version -a`).
2. Check system-wide crypto policy (`update-crypto-policies --show` on RHEL).
3. Verify `OPENSSL_CONF` environment variable is not pointing to a stale file.
4. Confirm `/dev/urandom` and `getrandom()` are operational (`cat /proc/sys/kernel/random/entropy_avail`).
5. In VMs experiencing slow boot TLS/SSH startup, verify `virtio-rng` device presence (`/dev/hwrng`).
6. Verify algorithm names (`openssl list -public-key-algorithms`).
7. Check file permissions and `umask` on private keys (`chmod 600`).
8. For signature verification failures, confirm exact byte-for-byte input (trailing newline differences break hashes).
9. For `openssl enc` failures across hosts, confirm matching `-pbkdf2` and `-iter` flags.
10. Inspect `strace -e getrandom` if a daemon hangs waiting for entropy at early boot.

---

## 12. Security

- **Key Zeroization & Permissions:** Private keys must be `0600` owned by the service user; never pass secrets on CLI arguments (`-pass pass:secret` is visible in `ps aux` and `/proc/<pid>/cmdline`—use `-pass fd:3` or files).
- **Nonce Uniqueness:** Reusing a `(key, nonce)` pair in AES-GCM or ChaCha20-Poly1305 completely breaks both confidentiality (XOR of plaintexts leaked) and authenticity (GHASH/Poly1305 key recovered).
- **Deprecate Weak Algorithms:** Ban MD5, SHA-1, DES/3DES, RC4, ECB mode, and RSA < 2048 bits.
- **Password Hashing:** Never use fast hashes (`SHA-256`) for passwords; use memory-hard KDFs (**Argon2id**, `scrypt`, or `bcrypt`).

---

## 13. Advanced Engineering

- **Post-Quantum Cryptography (PQC) Transition:** Shor's algorithm on future fault-tolerant quantum computers breaks RSA, ECDH, and ECDSA. Industry is deploying **hybrid key exchange** (`X25519MLKEM768` — combining classical X25519 with NIST FIPS 203 ML-KEM) so security holds if *either* primitive remains unbroken.
- **Hardware Security Modules (HSMs) & TPM 2.0:** Keep long-term private keys non-exportable inside hardware (`PKCS#11` interface), performing signing operations inside tamper-resistant silicon.

---

## 14. Practical Laboratory (Fault-Injected)

1. **Learning Objective:** Benchmark AEAD ciphers, perform Ed25519 signing/verification and X25519 key derivation, and diagnose cryptographic failures.
2. **Required Environment:** Any Linux host with OpenSSL 3.x.
3. **Tasks:**
   - Benchmark `aes-256-gcm` vs `chacha20-poly1305` using `openssl speed -evp`.
   - Generate two X25519 keypairs (Alice and Bob) and derive the identical shared secret via `openssl pkeyutl -derive`.
   - Sign a tarball checksum with Ed25519 and verify it.
4. **Failure Scenarios (Fault Injection):**
   - *Fault A:* Modify 1 byte in `msg.txt` after signing and re-run `pkeyutl -verify`.
   - *Fault B:* Attempt to use a legacy MD5/RC4 cipher under OpenSSL 3 default provider without `-provider legacy`.
5. **Systematic Troubleshooting:** Observe `Signature Verification Failure` (exit code 1) and OpenSSL 3 `unsupported` provider error; trace back to integrity violation and provider policy.

---

## 15. Assessment

| Level | Assessment Task |
| :--- | :--- |
| **Level 1 (Recall)** | Contrast symmetric AEAD, cryptographic hash functions, HMAC, and asymmetric signatures by purpose and key requirements. |
| **Level 2 (Comprehension)** | Explain why AES-GCM fails catastrophically on nonce reuse, and why HMAC prevents length-extension attacks. |
| **Level 3 (Application)** | Generate an Ed25519 keypair, sign a file, and verify the signature using `openssl pkeyutl`. |
| **Level 4 (Analysis)** | Explain how `ECDHE` achieves Forward Secrecy and why static RSA key transport in TLS 1.2 does not. |
| **Level 5 (Synthesis)** | Design a hybrid key-management scheme combining TPM 2.0 sealing, HKDF key separation, and AES-256-GCM with safe nonce rotation. |

---

## 16. References

- NIST **FIPS 197**: *Advanced Encryption Standard (AES)*, 2001.
- NIST **SP 800-38D**: *Recommendation for Block Cipher Modes of Operation: Galois/Counter Mode (GCM)*, 2007.
- Nir, Y., & Langley, A., **RFC 8439**: *ChaCha20 and Poly1305 for IETF Protocols*, IETF, 2018.
- NIST **FIPS 180-4** (*Secure Hash Standard*) & **FIPS 202** (*SHA-3 Standard*).
- Krawczyk, H., et al., **RFC 2104**: *HMAC: Keyed-Hashing for Message Authentication*, IETF, 1997.
- Krawczyk, H., & Eronen, P., **RFC 5869**: *HMAC-based Extract-and-Expand Key Derivation Function (HKDF)*, IETF, 2010.
- Langley, A., et al., **RFC 7748**: *Elliptic Curves for Security (X25519/X448)*, IETF, 2016.
- Josefsson, S., & Liusvaara, I., **RFC 8032**: *Edwards-Curve Digital Signature Algorithm (EdDSA)*, IETF, 2017.
- Linux man-pages: `random(4)`, `urandom(4)`, `getrandom(2)`, `openssl(1)`, `openssl-genpkey(1)`.
