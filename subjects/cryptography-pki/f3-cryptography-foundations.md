# F3: Cryptography Foundations

**Domain:** F — DNS, DHCP, Time Sync, Cryptography & PKI  
**Status:** Complete  
**Prerequisites:** Binary/hexadecimal arithmetic, modular arithmetic basics, Linux system calls and `/dev` / `/proc` filesystems.

---

## 1. Introduction and Problem Definition

### What Applied Cryptography Is
Applied cryptography is the mathematical and systems engineering discipline of transforming data so that **confidentiality**, **integrity**, **authenticity**, and **non-repudiation** hold even when an active adversary controls the entire communication channel (the **Dolev-Yao threat model**, where the attacker can read, drop, replay, delay, and inject arbitrary packets).

### The Problems It Solves
Standard network protocols (IP, TCP, UDP, HTTP, DNS) transmit cleartext packets across untrusted routers, switches, and wireless links. Without cryptographic primitives:
1. **Passive eavesdropping** exposes credentials, session tokens, and payloads to any tap along the path.
2. **Active tampering (MITM)** alters packets in transit without detection.
3. **Spoofing** allows any host to impersonate a server or client.
4. **Key distribution paradox:** Two parties who have never met cannot agree on a shared secret over a public wire using symmetric encryption alone.

### Why Naive Approaches Fail
- **Security through obscurity / custom XOR ciphers:** Broken in milliseconds via frequency analysis or known-plaintext attacks (XORing known HTTP headers with ciphertext immediately recovers the keystream).
- **Unauthenticated encryption (e.g., AES-CBC without a MAC):** Vulnerable to chosen-ciphertext and **padding oracle attacks**—an attacker can flip bits in ciphertext to predictably alter decrypted plaintext or recover plaintext byte-by-byte from error responses.
- **Static or weak PRNGs (e.g., `rand()` seeded with `time(NULL)`):** Predictable output allows attackers to brute-force the seed space and recover session keys and private keys.

---

## 2. History and Terminology

### Historical Evolution
- **1976 (Diffie-Hellman, *New Directions in Cryptography*):** Solved the key-distribution problem via asymmetric modular exponentiation.
- **1977 (RSA):** First practical public-key encryption and digital signature scheme.
- **1997–2001 (AES / Rijndael, NIST FIPS 197):** Replaced aging 56-bit DES with a 128-bit block cipher supporting 128/192/256-bit keys.
- **2005–2015 (ECC & AEAD):** Elliptic Curve Cryptography (Curve25519/Ed25519) and Authenticated Encryption with Associated Data (AES-GCM, ChaCha20-Poly1305) became mandatory modern standards, eliminating padding oracles and oversized RSA keys.

### Core Primitives and Security Foundations

Rather than memorizing isolated vocabulary, trace how mathematical primitives combine into unbreakable security guarantees:
- **Harvesting Unpredictability (`Entropy` & `CSPRNG`)**: Cryptography begins with physical chaos. The Linux kernel harvests non-deterministic timing jitter from hardware interrupts, CPU clock drift, TPMs, and hardware instructions (`RDRAND`) into an entropy pool. This seeds a Cryptographically Secure Pseudo-Random Number Generator (`CSPRNG`, queried via `getrandom(2)`), generating keys that are computationally indistinguishable from true mathematical randomness.
- **Unified Protection (`AEAD`)**: Historical encryption schemes that separated encryption from authentication (such as CBC mode with separate MACs) suffered devastating padding-oracle attacks. Modern engineering mandates Authenticated Encryption with Associated Data (`AEAD`, e.g., `AES-GCM` and `ChaCha20-Poly1305`), delivering confidentiality, integrity, and origin verification in a single atomic primitive.
- **The Nonce Invariant (`Nonce` / `IV`)**: A Number Used Once (`Nonce`) or Initialization Vector guarantees that encrypting the same message twice produces radically different ciphertexts. **Fatal vulnerability**: Reusing a nonce with the same key in AES-GCM or ChaCha20 completely breaks authenticity, allows polynomial forgery, and leaks the underlying XOR keystream.
- **One-Way Mathematical Traps (Hash Functions)**: Cryptographic hash functions (`SHA-256`, `BLAKE3`) enforce **Preimage Resistance** (given digest $H(m)$, finding $m$ is computationally impossible) and **Collision Resistance** (finding any two distinct messages $m_1 \neq m_2$ yielding $H(m_1) = H(m_2)$ is intractable).
- **Ephemeral Forward Secrecy (`PFS`)**: Long-term asymmetric private keys must never be used directly to encrypt session data. Protocols negotiate ephemeral session keys via Elliptic Curve Diffie-Hellman (`ECDHE`). Once the session terminates, the ephemeral keys are discarded from RAM; an adversary capturing network traffic who later steals the server's private key cannot retroactively decrypt past conversations.
- **Key Stretching and Derivation (`KDF`)**: Raw passwords or mathematical shared secrets lack uniform entropy. Key Derivation Functions (`HKDF`, and memory-hard `Argon2id` for human passwords) stretch and hash input material into cryptographically uniform, isolated subkeys.

---

## 3. Fundamentals

### 3.1 Entropy and CSPRNGs
Cryptographic keys are only as strong as the randomness used to generate them. A CSPRNG takes a small seed of high-entropy bits (e.g., 256 bits) and expands it into arbitrary-length pseudorandom output using a one-way mixing function (ChaCha20 in modern Linux kernels). Because the mixing function is irreversible, an attacker observing gigabytes of CSPRNG output cannot predict past or future bytes.

### 3.2 Symmetric Cryptography & Block Modes
Symmetric algorithms use the **same secret key** for encryption and decryption (orders of magnitude faster than asymmetric math, and hardware-accelerated via AES-NI):
- **ECB (Electronic Codebook):** Encrypts each 16-byte block independently. **Broken** — identical plaintext blocks produce identical ciphertext blocks, leaking structural patterns (famously demonstrated by the "ECB penguin").
- **CBC (Cipher Block Chaining):** XORs each plaintext block with the previous ciphertext block before encryption. Requires PKCS#7 padding and a separate Encrypt-then-MAC; vulnerable to padding oracle attacks if decryption errors leak padding validity.
- **CTR (Counter Mode):** Turns a block cipher into a stream cipher by encrypting `Nonce || Counter` and XORing the resulting keystream with plaintext. No padding needed and parallelizable, but provides **no integrity**—an attacker flipping bit $i$ in ciphertext flips bit $i$ in plaintext.
- **AES-GCM (Galois/Counter Mode, NIST SP 800-38D):** Combines AES-CTR with GHASH polynomial authentication over both ciphertext and Additional Authenticated Data (AAD, such as packet headers), producing a 128-bit authentication tag.
- **ChaCha20-Poly1305 (RFC 8439):** ARX (Add-Rotate-XOR) stream cipher (ChaCha20) + Wegman-Carter MAC (Poly1305). Runs in strictly constant time in software without needing AES-NI hardware, making it immune to cache-timing attacks on mobile/ARM/embedded CPUs.

### 3.3 Cryptographic Hash Functions
Deterministic one-way compression functions mapping arbitrary input to fixed-length digests:
- **Broken:** MD5 (128-bit), SHA-1 (160-bit) — practical collision attacks exist (e.g., SHAttered); **never** use for signatures or certificates.
- **SHA-2 (FIPS 180-4):** SHA-256, SHA-384, SHA-512 (Merkle-Damgård construction; 128–256 bits of collision resistance).
- **SHA-3 (FIPS 202):** Keccak sponge construction (SHA3-256, SHA3-512, SHAKE128/256) — structurally independent backup to SHA-2.

### 3.4 MAC and HMAC
A **Message Authentication Code (MAC)** proves integrity and authenticity using a shared secret key. Naive `H(K || m)` fails on Merkle-Damgård hashes (SHA-256) due to **length-extension attacks**: an attacker who knows `H(K || m)` and `len(K || m)` can compute `H(K || m || padding || m')` without knowing `K`. **HMAC (RFC 2104)** prevents this by nesting two hash passes with inner and outer padded keys:
$$\text{HMAC}(K, m) = H\big((K' \oplus \text{opad}) \,\|\, H((K' \oplus \text{ipad}) \,\|\, m)\big)$$

### 3.5 Asymmetric Cryptography, Key Exchange & Signatures
- **RSA (RFC 8017):** Relies on the hardness of integer factorization ($n = p \cdot q$). Requires 2048–4096-bit keys; slow; **always** requires proper randomized padding (`OAEP` for encryption, `PSS` for signatures).
- **Elliptic Curve Cryptography (ECC):** Relies on the Elliptic Curve Discrete Logarithm Problem (ECDLP). A 256-bit ECC key provides ~128-bit security (equivalent to 3072-bit RSA) with much smaller keys and faster operations:
  - **NIST P-256 (`secp256r1`) / P-384 (`secp384r1`):** Widely supported in enterprise PKI/TLS and FIPS 140-3 environments.
  - **Curve25519:** Modern safe-curve design by Daniel J. Bernstein: **X25519** (RFC 7748) for ECDH key exchange, **Ed25519** (RFC 8032) for deterministic digital signatures.
- **Diffie-Hellman (DH) / ECDHE:** Two parties exchange ephemeral public values ($aG, bG$) to derive identical shared secret $abG$ without ever transmitting it. Combined with digital signatures (to prevent active MITM) and discarded after the session, **ECDHE** guarantees **Forward Secrecy**.

---

## 4. Architecture

### Hybrid Cryptosystem (How Real Protocols Work)
Asymmetric cryptography is 100x–1000x slower than symmetric AEAD and cannot encrypt arbitrary-length streams directly. Real systems (TLS 1.3, SSH, WireGuard, Age) compose all four primitive families into a **hybrid pipeline**:

```mermaid
flowchart LR
    A["Asymmetric Signature (Ed25519/RSA-PSS)\nAuthenticates Server Identity"] --> B["Ephemeral Key Exchange (ECDHE / X25519)\nEstablishes Shared Secret with Forward Secrecy"]
    B --> C["KDF (HKDF-SHA256)\nDerives Directional AEAD Keys + Nonces"]
    C --> D["Symmetric AEAD (AES-256-GCM / ChaCha20-Poly1305)\nEncrypts & Authenticates Bulk Data"]
```

1. **Authentication:** The server signs the handshake transcript with its long-term private key (Ed25519/ECDSA/RSA).
2. **Key Agreement:** Client and server perform ephemeral **X25519/ECDHE** to derive a fresh shared secret.
3. **Key Expansion:** **HKDF (RFC 5869)** extracts entropy from the shared secret and expands it into separate client-to-server and server-to-client encryption keys and nonces.
4. **Bulk Transport:** All application payloads are encrypted and authenticated with **AES-GCM** or **ChaCha20-Poly1305**.

---

## 5. Internal Mechanisms

### 5.1 Linux Kernel CSPRNG (`/dev/random`, `/dev/urandom`, `getrandom(2)`)
- **Modern Linux (5.6+):** Both `/dev/random` and `/dev/urandom` read from the **same** ChaCha20-based kernel CSPRNG seeded by interrupt jitter, hardware RNGs (`RDRAND`/`RDSEED`), and `jitterentropy`.
- **Historical myth vs. reality:** Historically `/dev/random` blocked whenever an "entropy estimator" decremented to zero, causing server hangs during boot/TLS keygen. Today, `/dev/random` only blocks until the CSPRNG is **initially seeded** once after boot (typically milliseconds), after which it never blocks.
- **`getrandom(2)` syscall:** Preferred over opening `/dev/urandom` because it requires no file descriptor (immune to FD-exhaustion attacks or chroot jails missing `/dev/urandom`) and blocks cleanly until initial kernel seeding completes (`GRND_RANDOM` is a legacy no-op in modern kernels).

### 5.2 Constant-Time Execution & Side Channels
If an implementation branches (`if (bit == 1)`) or indexes memory (`table[secret_byte]`) based on secret key bits, attackers co-located on the same CPU (or measuring network response times) can use **CPU cache-timing** or **execution time** to extract private keys. Modern primitives (X25519, Ed25519, ChaCha20-Poly1305, AES-NI) are engineered to execute the exact same instruction sequence and memory accesses regardless of secret bit values.

---

## 6. Dependencies

| Dependency | Reason Required |
| :--- | :--- |
| **Kernel CSPRNG (`getrandom(2)`)** | Supplies unpredictable seeds for keys, nonces, and ephemeral ECDHE scalars. |
| **Hardware RNG / Jitter (`RDRAND`, `virtio-rng`, TPM)** | Accelerates early-boot CSPRNG seeding in VMs/containers that lack physical disk/keyboard interrupts. |
| **CPU ISA Extensions (`AES-NI`, `CLMUL`, `AVX2`, `ARMv8 Crypto`)** | Provides hardware-accelerated, constant-time AES-GCM and SHA-256. |
| **Cryptographic Libraries (`libcrypto` / OpenSSL, `libsodium`)** | Implements audited, constant-time primitives; never roll custom crypto. |

---

## 7. Command-Line Interface

### Quick Reference (13-Dimension Summary)

#### `openssl` (Primitives: `genpkey`, `pkeyutl`, `dgst`, `rand`, `enc`, `speed`)
1. **Binary identity:** `/usr/bin/openssl` — package `openssl` (Debian/Ubuntu and RHEL-family).
2. **Purpose & problem solved:** Exposes OpenSSL's `libcrypto` primitives (hashing, HMAC, symmetric encryption, key generation, CSPRNG bytes, benchmarking) from the shell.
3. **Syntax grammar:** `openssl <command> [options] [args]`
4. **Options & modifiers:** `rand -hex 32`, `dgst -sha256 -hmac ...`, `genpkey -algorithm Ed25519`, `enc -aes-256-cbc -pbkdf2 -iter 100000 -salt`, `speed -evp aes-256-gcm`.
5. **Input:** Files (`-in`), `stdin`, passphrases (`-pass`), kernel RNG state.
6. **Output:** `stdout` (PEM/hex/binary); `stderr` for errors.
7. **Side effects:** Creates key/ciphertext files; verify `umask 077` before writing private keys.
8. **Permissions:** Unprivileged user; file read/write permissions apply.
9. **Exit status:** `0` = success; non-zero = bad arguments, file error, or decryption/verification failure.
10. **Verification:** `openssl pkey -in ed.key -text -noout` inspects key parameters; `sha256sum` cross-checks digests.
11. **Error diagnosis:** `bad decrypt` -> wrong password, wrong cipher, or missing `-pbkdf2`; `error setting digest` -> algorithm disabled by system crypto policy.
12. **Discovery:** `man 1 openssl`, `openssl list -cipher-algorithms`, `openssl list -digest-algorithms`.
13. **Distribution/version notes:** OpenSSL 3.x (Debian 12+, RHEL 9+) uses **providers** (`default`, `fips`, `legacy`), moving legacy algorithms like MD5/RC4/BF into the `legacy` provider.

---

### Deep Command Pedagogy (10-Part Analysis)

#### 7.1 `openssl genpkey` — Modern Unified Private Key Generator

**A. Problem & Motivation**  
Historically, OpenSSL had separate, inconsistent commands for each cryptosystem (`genrsa` for RSA, `ecparam -genkey` for ECC, `dsaparam` for DSA), and `genrsa` wrote keys in legacy PKCS#1 format rather than standard PKCS#8. `openssl genpkey` provides a single, algorithm-agnostic interface that outputs standardized PKCS#8 PEM keys and supports modern curves like **Ed25519** and **X25519** that legacy tools cannot generate.

**B. Command Identity**  
`/usr/bin/openssl` (subcommand `genpkey`), part of the `openssl` package.

**C. Syntax Grammar**  
```
openssl genpkey -algorithm <alg> [-pkeyopt opt:val]... [-aes-256-cbc] [-out filename]
```

**D. Token-by-Token Explanation**  
Consider two canonical invocations:
```bash
openssl genpkey -algorithm Ed25519 -out ed25519.key
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -aes-256-cbc -out ec.key
```
- `openssl genpkey`: Invokes the generic private key generator.
- `-algorithm Ed25519`: Selects the Edwards-curve signature algorithm (RFC 8032). *If omitted:* Fails—`-algorithm` is mandatory.
- `-algorithm EC`: Selects NIST/standard Elliptic Curve cryptography, which requires a curve parameter.
- `-pkeyopt ec_paramgen_curve:P-256`: Passes algorithm-specific key-generation options (`P-256` = `prime256v1`/`secp256r1`; or `P-384`). *If omitted with `-algorithm EC`:* Fails with `missing parameters` because `EC` has no default curve.
- `-aes-256-cbc`: Encrypts the resulting PKCS#8 private key on disk using a passphrase (prompted interactively). *If omitted:* The private key is written unencrypted in plaintext PEM (required for unattended daemon restarts like Nginx, but dangerous for offline Root CAs).
- `-out ed25519.key`: Destination file. *If omitted:* Prints the PEM private key directly to `stdout`.

**E. Engineering Decision Analysis**

1. **RSA vs. Ed25519 vs. ECDSA (P-256/P-384):**
   - **Ed25519:** Fastest signing/verification, smallest keys (32-byte private/public), **deterministic** signatures (no per-signature random nonce—eliminating the PS3/Sony ECDSA nonce-reuse private-key leak bug), constant-time. **Limitation:** Not yet universally accepted by legacy enterprise CAs or FIPS 140-2/140-3 profiles.
   - **ECDSA (P-256 / P-384):** 128-bit / 192-bit security with compact keys; widely supported in browsers, TLS 1.3, and FIPS environments. Requires a strong CSPRNG for every signature's ephemeral $k$.
   - **RSA (2048 / 3072 / 4096-bit):** Slow keygen and signing, large keys/certificates, but universal backward compatibility with legacy clients and HSMs. Minimum acceptable size today is **2048 bits** (3072 bits for 128-bit security parity).

2. **AES-GCM vs. ChaCha20-Poly1305 (Symmetric AEAD):**
   - **AES-256-GCM:** Optimal on x86_64/ARM64 servers with hardware `AES-NI` + `CLMUL` instructions (10+ GB/s per core, constant-time in silicon).
   - **ChaCha20-Poly1305:** Optimal on devices *without* AES hardware acceleration (older ARMv7, IoT, software-only VMs), achieving ~3x higher throughput than software AES while remaining strictly constant-time.

**F. Input/Output Semantics**  
- **Input:** Kernel CSPRNG (`getrandom(2)`), optional passphrase via `stdin` or `-pass`.
- **Output:** PKCS#8 PEM (`-----BEGIN PRIVATE KEY-----` or `-----BEGIN ENCRYPTED PRIVATE KEY-----`).
- **Permissions Trap:** `openssl genpkey` uses your shell's `umask` (often `0022`, creating files `0644` world-readable!). Always run `(umask 077; openssl genpkey ...)` or `chmod 600` immediately.

**G. Reproducible Execution & Observation**  
```bash
$ (umask 077 && openssl genpkey -algorithm Ed25519 -out ed25519.key)
$ openssl pkey -in ed25519.key -text -noout
ED25519 Private-Key:
priv:
    4a:91:...:e2
pub:
    8c:1f:...:09
```

**H. Variations & Counterexamples**  
- **RSA 3072-bit:** `openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:3072 -out rsa.key`
- **X25519 (key exchange):** `openssl genpkey -algorithm X25519 -out x25519.key`
- **Counterexample (insecure):** Passing `-pass pass:MySecret123` on the command line—any local user running `ps aux` or reading `/proc/<pid>/cmdline` can steal your passphrase. Use `-pass file:/root/pass.txt` or interactive prompt.

**I. Verification & Troubleshooting**  
`openssl pkey -in <key> -check -noout` verifies mathematical key consistency. If `genpkey` fails with `algorithm "Ed25519" not found`, check `openssl version` (must be 1.1.1+ or 3.x) or FIPS provider restrictions.

**J. Discovery & Transfer**  
`man 1 openssl-genpkey`, `openssl list -public-key-algorithms`.

---

## 8. Configuration Language (System Crypto Policies & OpenSSL Providers)

### 8.1 OpenSSL 3.x `openssl.cnf` Provider Configuration (Character & Semantic Level)
- **Parser:** `libcrypto` reads `/etc/ssl/openssl.cnf` (Debian) or `/etc/pki/tls/openssl.cnf` (RHEL) at library initialization (or the path in `$OPENSSL_CONF`).
- **Character-Level Lexical Rules:**
  - `[section_name]`: Declares an INI-style section header.
  - `key = value`: Assigns a parameter inside the active section.
  - `#`: Comment to end of line.
  - `$ENV::VAR`: Expands an environment variable.

```ini
# Top-level bootstrap directive read before any section
openssl_conf = openssl_init

[openssl_init]
providers = provider_sect

[provider_sect]
default = default_sect
# fips = fips_sect   # Uncomment when FIPS 140-3 module is installed and configured

[default_sect]
activate = 1
```

#### Semantic Deep Dive: How OpenSSL 3.x Providers Work
- **`openssl_conf = openssl_init`:** Tells `libcrypto` which section to execute automatically when any OpenSSL-linked binary (`curl`, `nginx`, `sshd`, `openssl`) initializes.
- **`providers = provider_sect`:** Directs OpenSSL 3.x to load only the providers listed in `[provider_sect]`.
- **`activate = 1`:** Explicitly enables the `default` provider (AES, ChaCha20, SHA-2, RSA, ECDSA, Ed25519). If you omit `default` or set `activate = 0`, all standard algorithms disappear. Legacy broken algorithms (MD5, RC4, Blowfish, DES) were moved out of `default` into the `legacy` provider so applications cannot accidentally negotiate them unless an administrator explicitly activates `[legacy_sect]`.

### 8.2 RHEL-Family System-Wide Crypto Policies (`/etc/crypto-policies/`)
RHEL 8/9/Fedora centralize cryptographic minimums across OpenSSL, GnuTLS, NSS, and OpenSSH in `/etc/crypto-policies/config`:
- **Levels:** `DEFAULT` (TLS 1.2+, >=2048-bit RSA, SHA-256+), `FUTURE` (256-bit symmetric / 3072-bit RSA+ / no SHA-1 anywhere), `LEGACY` (re-enables SHA-1/TLS 1.0/1.1 for legacy appliances), `FIPS`.
- **Tool:** `update-crypto-policies --show` / `sudo update-crypto-policies --set FUTURE` (regenerates backend configs under `/etc/crypto-policies/back-ends/`).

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
openssl speed -evp aes-256-gcm chacha20-poly1305
```

---

## 10. Verification

- **CSPRNG health:** `openssl rand -hex 32` (returns 64 hex chars = 256 random bits).
- **Ed25519 Signature Round-Trip:**
  ```bash
  (umask 077 && openssl genpkey -algorithm Ed25519 -out sign.key)
  openssl pkey -in sign.key -pubout -out sign.pub
  printf "release-v1.0\n" > msg.txt
  openssl pkeyutl -sign -inkey sign.key -rawin -in msg.txt -out msg.sig
  openssl pkeyutl -verify -pubin -inkey sign.pub -rawin -in msg.txt -sigfile msg.sig
  # Expected: Signature Verified Successfully (exit 0)
  ```

---

## 11. Troubleshooting

### 10-Step Diagnostic Method
1. Check OpenSSL version and active providers (`openssl version -a` and `openssl list -providers`).
2. Check system-wide crypto policy (`update-crypto-policies --show` on RHEL).
3. Verify `OPENSSL_CONF` environment variable is not pointing to a stale/broken config file.
4. Confirm `/dev/urandom` and `getrandom()` are operational (`cat /proc/sys/kernel/random/entropy_avail`).
5. In VMs experiencing slow boot TLS/SSH startup, verify `virtio-rng` device presence (`/dev/hwrng`).
6. Verify exact algorithm names (`openssl list -public-key-algorithms`).
7. Check file permissions and `umask` on private keys (`ls -l *.key` — must be `0600`).
8. For signature verification failures, confirm exact byte-for-byte input (a trailing newline difference breaks hashes).
9. For `openssl enc` failures across hosts, confirm matching `-pbkdf2` and `-iter` flags.
10. Inspect `strace -e getrandom` if a daemon hangs waiting for entropy at early boot.

---

## 12. Security

- **Key Zeroization & Permissions:** Private keys must be `0600` owned by the service user; never pass secrets on CLI arguments (`-pass pass:secret` is visible in `ps aux` and `/proc/<pid>/cmdline`).
- **Nonce Uniqueness:** Reusing a `(key, nonce)` pair in AES-GCM or ChaCha20-Poly1305 completely breaks both confidentiality (XOR of plaintexts leaked) and authenticity (GHASH/Poly1305 authentication key recovered).
- **Deprecate Weak Algorithms:** Ban MD5, SHA-1, DES/3DES, RC4, ECB mode, and RSA < 2048 bits.
- **Password Hashing:** Never use fast hashes (`SHA-256`) for passwords; use memory-hard KDFs (**Argon2id**, `scrypt`, or `bcrypt`) that resist GPU/ASIC brute-forcing.

---

## 13. Advanced Engineering

- **Post-Quantum Cryptography (PQC) Transition:** Shor's algorithm on future fault-tolerant quantum computers breaks RSA, ECDH, and ECDSA. Industry is deploying **hybrid key exchange** (`X25519MLKEM768` — combining classical X25519 with NIST FIPS 203 ML-KEM) so security holds if *either* primitive remains unbroken.
- **Hardware Security Modules (HSMs) & TPM 2.0:** Keep long-term private keys non-exportable inside hardware (`PKCS#11` interface), performing signing operations inside tamper-resistant silicon so even a root compromise of the host OS cannot exfiltrate the raw private key.

---

## 14. Practical Laboratory (Fault-Injected)

1. **Learning Objective:** Benchmark AEAD ciphers, perform Ed25519 signing/verification and X25519 key derivation, and diagnose cryptographic failures.
2. **Required Knowledge:** Shell scripting, OpenSSL CLI, hex/Base64 concepts.
3. **Required Environment:** Any Linux host with OpenSSL 3.x.
4. **Topology:** Single-host local cryptographic workspace (`~/crypto-lab/`).
5. **Addressing & Naming Plan:** N/A (local file artifacts: `alice.key`, `bob.key`, `msg.txt`, `msg.sig`).
6. **Initial Conditions:** Clean directory `mkdir -p ~/crypto-lab && cd ~/crypto-lab`.
7. **Tasks:**
   - Benchmark `aes-256-gcm` vs `chacha20-poly1305` using `openssl speed -evp aes-256-gcm chacha20-poly1305`.
   - Generate two X25519 keypairs (Alice and Bob) with `openssl genpkey -algorithm X25519`, extract public keys (`openssl pkey -pubout`), and derive the identical shared secret on both sides via `openssl pkeyutl -derive -inkey alice.key -peerkey bob.pub` and vice versa.
   - Generate an Ed25519 keypair, sign `msg.txt`, and verify with `openssl pkeyutl -verify`.
8. **Expected Behavior:** Alice and Bob derive byte-for-byte identical 32-byte shared secrets (`cmp` exits `0`); Ed25519 verification prints `Signature Verified Successfully`.
9. **Verification Commands:**
   - `diff <(openssl pkeyutl -derive -inkey alice.key -peerkey bob.pub | xxd) <(openssl pkeyutl -derive -inkey bob.key -peerkey alice.pub | xxd)` (empty diff).
10. **Failure Scenarios (Fault Injection):**
    - *Fault A:* Append a single space to `msg.txt` after signing and re-run `openssl pkeyutl -verify`.
    - *Fault B:* Attempt to use a legacy RC4 cipher (`openssl enc -rc4 -in msg.txt -out msg.rc4`) under OpenSSL 3's `default` provider without `-provider legacy`.
11. **Systematic Troubleshooting Guide:**
    - Fault A returns `Signature Verification Failure` (exit `1`)—proving integrity protection rejects even a 1-byte tamper.
    - Fault B fails with `unsupported` / `Error setting cipher RC4`—check `openssl list -providers` to confirm `legacy` is not loaded by default.
12. **Cleanup & Recovery:** `rm -rf ~/crypto-lab`.
13. **Further Experiments:** Compute an HMAC-SHA256 tag with `openssl dgst -sha256 -hmac "k1"` and test what happens if you change 1 bit of the key.

---

## 15. Assessment

| Level | Assessment Task |
| :--- | :--- |
| **Level 1 (Recall)** | Contrast symmetric AEAD, cryptographic hash functions, HMAC, and asymmetric signatures by purpose and key requirements. |
| **Level 2 (Comprehension)** | Explain why AES-GCM fails catastrophically on nonce reuse, and why HMAC prevents length-extension attacks. |
| **Level 3 (Application)** | Generate an Ed25519 keypair with `openssl genpkey`, sign a file, and verify the signature using `openssl pkeyutl`. |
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
