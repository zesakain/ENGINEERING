# J1: Security Architecture & System Hardening

**Domain**: J — Security Engineering  
**Module**: J1  
**Status**: Complete  
**Prerequisites**: Linux Systems Administration, TCP/IP Networking, Name Resolution (DNS), Public Key Infrastructure (PKI)  

---

## 1. Introduction and Problem Definition

### 1.1 What Security Architecture & System Hardening Is
**Security Architecture** is the discipline of designing, structuring, and integrating technical controls—across identity, compute, network, cryptography, and storage—so that a system maintains its **Confidentiality, Integrity, and Availability (CIA)** even when individual components are probed, misconfigured, or compromised. **System Hardening** is the systematic reduction of a host's or service's attack surface by removing unnecessary software, disabling unused kernel and network interfaces, enforcing least-privilege execution contexts, and applying cryptographic and mandatory access controls.

### 1.2 The Problem Solved and Why It Exists
General-purpose operating systems (Debian, Ubuntu, RHEL, AlmaLinux, Rocky Linux) and network stacks are engineered for **broad compatibility and out-of-the-box usability**, not adversarial resilience. By default:
- Kernel parameters permit permissive behaviors (e.g., unprivileged `dmesg` access on older kernels, permissive ICMP redirects, or unthrottled SYN queues).
- Daemons ship with broad compatibility ciphers, password authentication enabled, or root-owned processes lacking syscall filters.
- Flat networks allow lateral movement from a single compromised low-trust host (such as a web frontend or developer workstation) to high-value assets (databases, directory servers, signing keys).

Without deliberate architecture and hardening, a single vulnerability (e.g., an exposed management port, a leaked static credential, or a memory-corruption bug in an internet-facing daemon) cascades into full infrastructure compromise.

### 1.3 Historical Motivation and Alternatives
Early perimeter security relied on the **"castle-and-moat"** model: a hardened firewall at the network edge protecting an implicitly trusted internal LAN. This model failed due to:
1. **Lateral Movement**: Once an attacker breached the perimeter (via phishing, VPN exploit, or supply-chain compromise), internal hosts lacked authentication, encryption, or segmentation.
2. **Ephemeral & Distributed Infrastructure**: Cloud workloads, containers, and remote workforces dissolved the physical network perimeter.

Alternatives to ad-hoc, reactive patching include:
- **Zero Trust Architecture (ZTA)** (NIST SP 800-207): Never trust implicitly based on network location; authenticate, authorize, and encrypt every request.
- **Immutable Infrastructure**: Replace mutable hosts with minimal, read-only images (e.g., Flatcar, Talos, ostree-based RHEL/Fedora) rebuilt from CI/CD pipelines rather than patched in-place.
- **Compliance-Driven Baselines**: CIS (Center for Internet Security) Benchmarks and DISA STIGs (Security Technical Implementation Guides) codify repeatable hardening baselines.

---

## 2. History and Terminology

### 2.1 Evolution and Key Design Decisions
- **1970s–1980s (Bell-LaPadula & Biba Models)**: Formalized confidentiality ("no read up, no write down") and integrity ("no write up, no read down") in multi-level security systems, laying the mathematical foundation for Mandatory Access Control (MAC).
- **1975 (Saltzer & Schroeder)**: Defined foundational security design principles in *"The Protection of Information in Computer Systems"*, including **Least Privilege**, **Fail-Safe Defaults**, **Economy of Mechanism**, and **Complete Mediation**.
- **1995 (SSH-1 / SSH-2)**: Tatu Ylönen created Secure Shell (SSH) to replace cleartext `telnet`, `rlogin`, and `rsh`. Standardized as SSH-2 in RFC 4251–4254 (2006).
- **2000s (LSM Framework)**: Linux Security Modules (LSM) introduced a kernel hook framework (Linux 2.6) enabling **SELinux** (NSA/Red Hat, Type Enforcement) and **AppArmor** (Immunix/Canonical, path-based confinement).
- **2010s–Present (Zero Trust & Hardware-Backed Auth)**: Google's BeyondCorp and NIST SP 800-207 formalized Zero Trust. FIDO2/WebAuthn (`ed25519-sk` in OpenSSH 8.2+) and ephemeral SSH Certificates replaced static SSH keys.

### 2.2 Security Architecture and Access Control Models
Engineering robust defensive systems requires navigating formalized threat taxonomies and kernel mediation mechanisms:
- **Core Security Principles (`CIA` Triad & Saltzer-Schroeder)**: Modern security architecture balances **Confidentiality** (preventing unauthorized disclosure), **Integrity** (preventing unauthorized state tampering), and **Availability** (guaranteeing authorized access). Saltzer and Schroeder (1975) established practical engineering rules: Least Privilege, Fail-Safe Defaults, Economy of Mechanism, and Complete Mediation.
- **Zero Trust Architecture (`ZTA`)**: Defined by NIST SP 800-207. Eliminates the perimeter-based "castle-and-moat" model. All network traffic, even on internal subnets, is treated as hostile; authentication, least-privilege authorization, and end-to-end TLS encryption are required for every individual RPC and service interaction.
- **Threat Modeling Taxonomy (`STRIDE`)**: Developed at Microsoft to systematically categorize adversary objectives: **S**poofing identity, **T**ampering with data, **R**epudiation of actions, **I**nformation disclosure, **D**enial of service, and **E**levation of privilege.
- **Discretionary vs. Mandatory Access Control (`DAC` vs. `MAC`)**: Standard POSIX systems employ DAC, where resource owners determine permissions via permission bits (`rwx`) or ACLs. If an attacker compromises a daemon process, they inherit all permissions of that user. MAC systems (enforced via Linux Security Modules like `SELinux` Type Enforcement or `AppArmor` path profiles) enforce non-bypassable system-wide policies that even the `root` superuser cannot override.
- **Role-Based and Attribute-Based Access Control (`RBAC` vs. `ABAC`)**: Enterprise authorization models. RBAC groups permissions into administrative or functional roles; ABAC dynamically evaluates boolean policies based on real-time attributes of the subject, target resource, action, and environment.
- **Pluggable Authentication Modules (`PAM`)**: A shared-library framework (`libpam`) decoupling authentication logic from Unix applications. PAM pipelines stack modules (`pam_unix`, `pam_sss`, `pam_tally2`, `pam_duo`) across `auth`, `account`, `password`, and `session` management interfaces.
- **Consensus Baselines (`CIS` Benchmarks)**: Hardening specifications maintained by the Center for Internet Security detailing prescriptive, auditable kernel sysctl parameters, service disablement, mount flags, and file permission boundaries.
- **Cryptographic Resilience (`PFS` & `AEAD`)**: Secure channels enforce **Perfect Forward Secrecy** using ephemeral Diffie-Hellman key exchanges (`X25519` / `ECDHE`) so historical captures cannot be decrypted if long-term server private keys leak. **Authenticated Encryption with Associated Data** cipher suites (`AES-GCM`, `ChaCha20-Poly1305`) provide simultaneous confidentiality and tamper-proof MAC integrity.
- **Key Management and Hardware Roots (`KMS` & `HSM`)**: Protecting private keys and secret material. Key Management Services and tamper-resistant Hardware Security Modules generate and sign with cryptographic material internally without exposing raw key bytes to host RAM or disk.
- **Vulnerability Prioritization Frameworks (`CVSS`, `EPSS`, `KEV`)**: Triage frameworks combining intrinsic severity scoring (`CVSS`), machine-learned statistical exploitation probability (`EPSS`), and CISA's catalog of actively exploited real-world vulnerabilities (`KEV`).

---

## 3. Fundamentals

### 3.1 Security Principles
1. **CIA Triad (plus Authenticity & Non-Repudiation)**:
   - *Confidentiality*: Enforced via encryption in transit (TLS 1.3, SSH), encryption at rest (LUKS2/dm-crypt, envelope encryption), and access controls.
   - *Integrity*: Enforced via AEAD ciphers, cryptographic signatures (package GPG, SSH CA), filesystem immutability, and kernel integrity (IMA/EVM).
   - *Availability*: Enforced via rate limiting, resource quotas (`cgroups`, `ulimit`), redundancy, and DDoS mitigation.
2. **Least Privilege**: Every user, process, and service operates with the minimum set of capabilities, filesystem paths, network sockets, and IAM permissions required to perform its function—and nothing more.
3. **Defense in Depth**: Layering independent controls so that failure of one layer (e.g., a web application firewall) is contained by subsequent layers (e.g., non-root UID, SELinux confinement, egress firewalling, read-only rootfs).
4. **Fail-Safe Defaults (Fail-Closed)**: Default state denies access unless explicitly permitted (e.g., `nftables` `policy drop`, `sshd_config` `PermitRootLogin no`).
5. **Zero Trust Principles (NIST SP 800-207)**:
   - All data sources and computing services are considered resources.
   - All communication is secured regardless of network location.
   - Access to individual resources is granted on a per-session basis.
   - Policy decisions are dynamic (device posture, identity, behavioral signals).

### 3.2 Threat Modeling (STRIDE) and Attack Surface Analysis
**STRIDE** maps system components (processes, data stores, data flows, external entities) across trust boundaries to concrete threat categories:

| STRIDE Threat | Violated Property | Concrete Example | Primary Mitigation |
| :--- | :--- | :--- | :--- |
| **S**poofing | Authenticity | Forged SSH server or stolen API token | Host key verification / SSH CA, mTLS, FIDO2 |
| **T**ampering | Integrity | Modifying binary or `authorized_keys` | Signed packages, read-only mounts, AIDE/IMA |
| **R**epudiation | Non-repudiation | Attacker deletes `/var/log/auth.log` | Remote append-only SIEM logging, `auditd` |
| **I**nformation Disclosure | Confidentiality | Unencrypted DB traffic or `/proc` leak | TLS 1.3, `hidepid=2`, KMS envelope encryption |
| **D**enial of Service | Availability | SYN flood or fork bomb | `tcp_syncookies`, `nftables` rate limits, `cgroups` |
| **E**levation of Privilege | Authorization | SUID binary exploit or `sudo` misconfig | `no_new_privs`, drop capabilities, MAC (SELinux) |

**Attack Surface Analysis** quantifies all entry points an attacker can reach:
- **Network Attack Surface**: Listening TCP/UDP/raw sockets (`ss -tulnpe`), exposed management planes, unauthenticated APIs.
- **Host/Local Attack Surface**: SUID/SGID binaries, writable `PATH` directories, kernel sysctls, unpatched libraries, enabled kernel modules (e.g., `dccp`, `sctp`, `usb-storage`).
- **Identity Attack Surface**: Stale accounts, shared root credentials, long-lived API keys, overly broad `sudoers` rules.

### 3.3 Access Control Models: DAC vs. MAC (SELinux / AppArmor) vs. RBAC/ABAC

Understanding why POSIX file permissions alone cannot contain a compromised daemon requires comparing the underlying mathematical models:

1. **DAC (Discretionary Access Control)**:
   - *Model*: Access is governed by an access matrix indexed by `(UID, GID, mode_bits)` or POSIX ACLs, where the **resource owner** can arbitrarily grant permissions (`chmod`, `chown`).
   - *Fundamental Flaw (Confused Deputy & Ambient Authority)*: Every process running as user $u$ inherits **100% of $u$'s privileges**. If `nginx` runs as `www-data` (or `root` for port 80) and is compromised via RCE, the attacker can read *every* file owned by or readable by that UID (e.g., `/etc/shadow` if root, or TLS private keys).
2. **MAC (Mandatory Access Control)**:
   - *Model*: A system-wide security policy loaded into the kernel overrides all user discretion—even `uid=0` (`root`) cannot bypass MAC.
   - **SELinux (Type Enforcement + MLS)**: Every process (**subject**) has a security context `user:role:type:level` (e.g., `system_u:system_r:httpd_t:s0`), and every file/socket (**object**) has a context (e.g., `system_u:object_r:httpd_sys_content_t:s0`). Access is granted *only* if an explicit policy rule exists for the tuple `(source_type, target_type, object_class) -> {permissions}` (e.g., `allow httpd_t httpd_sys_content_t:file { read open getattr };`). Because `httpd_t` has no rule allowing `read` on `shadow_t`, even a `root`-owned `httpd` process is blocked from reading `/etc/shadow`.
   - **AppArmor (Path-Based Confinement)**: Confines programs by executable path (`/usr/sbin/nginx`) using allow-lists of filesystem paths, capabilities, and network families. Simpler to author than SELinux, but tied to filesystem paths rather than persistent inode extended attributes (`security.selinux`).
3. **RBAC / ABAC**: Permissions bound to roles (e.g., Kubernetes `ClusterRole`) or dynamic boolean predicates over attributes of subject, resource, and environment (e.g., AWS IAM `aws:SourceIp`, `aws:MultiFactorAuthPresent`).

| Property | POSIX DAC | SELinux (MAC) | AppArmor (MAC) |
| :--- | :--- | :--- | :--- |
| **Policy Authority** | Resource owner (`chmod`) | Kernel policy (admin-only) | Kernel policy (admin-only) |
| **Binding Mechanism** | UID / GID / mode bits | Inode xattr labels (`security.selinux`) | Filesystem pathnames |
| **Constrains `uid=0`?** | **No** (root bypasses DAC) | **Yes** | **Yes** |
| **Hardlink/Rename Resilience** | N/A | **High** (label follows inode) | **Moderate** (path-dependent) |
| **Default Distro** | All Linux | RHEL / Rocky / Alma / Fedora | Debian / Ubuntu / SUSE |

---

## 4. Architecture

### 4.1 Defense-in-Depth & Zero Trust Reference Architecture

```mermaid
flowchart LR
    User["Admin / Client<br/>(FIDO2 Hardware Key)"] -->|mTLS / SSH Cert| Bastion["Bastion / Identity-Aware Proxy<br/>(Short-lived SSH CA)"]
    Bastion -->|Segmented Mgmt VLAN| AppHost["Application Host<br/>(Hardened Kernel + MAC)"]
    
    subgraph AppHost["Hardened Linux Host"]
        direction TB
        Net["nftables Host Firewall<br/>(Default Drop)"] --> SSHD["sshd<br/>(Privilege Separation + Chroot)"]
        App["App Service<br/>(Non-root, Cap-Dropped, Seccomp)"] --> LSM["LSM: SELinux / AppArmor<br/>(Mandatory Confinement)"]
        Secrets["tmpfs / Vault Agent<br/>(Memory-Only Secrets)"] --> App
    end

    AppHost -->|TLS 1.3 + Network Policy| DBTier["Data Tier<br/>(Encrypted at Rest via KMS)"]
    AppHost -.->|Out-of-Band| SIEM["SIEM / Audit Collector"]
```

### 4.2 Component Responsibilities & Trust Boundaries
1. **Identity & Authentication Plane**: Hardware-backed MFA (FIDO2/U2F), SSH Certificate Authority (CA), OIDC/IAM provider, and PAM stack. Enforces *who* can establish a session.
2. **Network Segmentation Plane**: VLANs (802.1Q), VRFs, L3/L4 firewalls (`nftables`), and L7 proxies. Eliminates direct client-to-backend reachability and restricts egress (preventing reverse shells and unauthorized data exfiltration).
3. **Host & Kernel Plane**: `sysctl` hardening, kernel module blacklisting, Linux Security Modules (SELinux/AppArmor), `seccomp-bpf` syscall filtering, and Linux Capabilities (`CAP_*`).
4. **Cryptographic & Secrets Plane**: TLS 1.3 termination, KMS/Vault dynamic secrets, HSM-backed root keys, and `tmpfs` secret injection.

---

## 5. Internal Mechanisms

### 5.1 PAM (Pluggable Authentication Modules) Execution Lifecycle
When a service like `sshd` or `sudo` authenticates a user, it invokes `libpam.so` (`pam_start()` -> `pam_authenticate()` -> `pam_acct_mgmt()` -> `pam_open_session()`). PAM evaluates `/etc/pam.d/<service>` across four management groups:
- `auth`: Verifies identity (e.g., `pam_unix.so`, `pam_u2f.so`, `pam_faillock.so`).
- `account`: Checks account validity, expiration, and access hours (`pam_nologin.so`, `pam_access.so`).
- `password`: Manages credential updates and complexity (`pam_pwquality.so`).
- `session`: Sets up environment, limits, and home directories (`pam_limits.so`, `pam_systemd.so`).

Control flags (`requisite`, `required`, `sufficient`, `optional`) determine whether a module failure immediately aborts authentication (`requisite`) or continues evaluating before failing (`required`).

### 5.2 Linux Security Modules (LSM) & Kernel Syscall Path
When a process invokes a syscall (e.g., `openat(2)`, `connect(2)`):
1. **VFS / Socket Layer** performs standard **DAC** checks (UID/GID/mode bits).
2. **LSM Hook** (e.g., `security_file_open()`, `security_socket_connect()`) is invoked *after* DAC succeeds.
3. The active LSM (**SELinux** checks `avc_has_perm()` against the Access Vector Cache for `(source_context, target_context, class, permission)`; **AppArmor** checks path-based profile rules) returns `0` (allow) or `-EACCES` (deny), logging an AVC/AppArmor denial to the kernel ring buffer / `auditd`.
4. **`seccomp-bpf`** (if enabled by `systemd` `SystemCallFilter=` or container runtime) evaluates a BPF program on syscall entry *before* kernel execution, returning `EPERM` or `SIGSYS` on forbidden syscalls.

### 5.3 OpenSSH Privilege Separation & Certificate Verification
OpenSSH (`sshd`) uses a multi-process privilege-separation model:
1. **Master Listener** (runs as `root`): Binds port 22, accepts TCP connections, forks a child per connection.
2. **Unprivileged Pre-Auth Child** (runs as `sshd` user in `/run/sshd` chroot): Performs KEX (Key Exchange), banner exchange, and parses untrusted network packets. If compromised, the attacker is trapped in an unprivileged chroot.
3. **Monitor Process** (`root`): Communicates with the pre-auth child over a socketpair to verify signatures/PAM and, upon success, spawns the user-privileged session process.

For **SSH Certificates**: Instead of distributing static public keys to `authorized_keys`, the server trusts a CA public key (`TrustedUserCAKeys /etc/ssh/ca.pub`). During auth, the client presents a signed certificate containing `key_id`, `principals` (allowed usernames), `valid_after`/`valid_before` timestamps, and `extensions` (e.g., `permit-pty`). `sshd` verifies the CA signature mathematically without contacting the CA at login time.

### 5.4 TLS 1.3 Handshake & Cryptographic Mechanics
TLS 1.3 (RFC 8446) removes legacy RSA key transport, static DH, CBC-mode ciphers, SHA-1, and renegotiation:
- **1-RTT Handshake**: Client sends `ClientHello` with `key_share` (ephemeral X25519/P-256 public key) and `supported_versions` (TLS 1.3). Server responds with `ServerHello` (`key_share`), derives handshake traffic keys via HKDF, and immediately encrypts `EncryptedExtensions`, `Certificate`, `CertificateVerify`, and `Finished`.
- **PFS Guaranteed**: Every session uses ephemeral ECDHE; static server private keys are used *only* for signing `CertificateVerify`, never for key encapsulation.

---

## 6. Dependencies

| Component | Required OS / Kernel Facility | Packages (Debian/Ubuntu vs RHEL-family) | Why Required |
| :--- | :--- | :--- | :--- |
| **OpenSSH Server** | `CAP_NET_BIND_SERVICE`, `CAP_SETUID`, `CAP_SETGID`, `/dev/urandom` | `openssh-server` (both) | Remote encrypted shell, SFTP, SSH CA verification. |
| **Kernel Hardening (`sysctl`)** | `procfs` (`/proc/sys/`), `CAP_SYS_ADMIN` | `procps` (Deb) / `procps-ng` (RHEL) | Runtime tuning of network stack, VM, and kernel security flags. |
| **MAC (AppArmor / SELinux)** | Linux Kernel `CONFIG_SECURITY_APPARMOR` or `CONFIG_SECURITY_SELINUX` | `apparmor`, `apparmor-utils` (Deb/Ubu) / `selinux-policy-targeted`, `policycoreutils-python-utils` (RHEL) | Mandatory process confinement beyond UID/GID. |
| **Host Firewall (`nftables`)** | Netfilter kernel hooks (`nf_tables`), `CAP_NET_ADMIN` | `nftables` (both) | Ingress/egress packet filtering and rate limiting. |
| **Auditing / Hardening Scan** | `/proc`, `/sys`, `dpkg`/`rpm` DB | `lynis` (Deb/EPEL), `aide`, `openscap-scanner` | Automated baseline compliance verification. |
| **FIDO2 / U2F SSH** | `hidraw` kernel driver, `libfido2` | `libfido2-1`, `openssh-client` (>=8.2) | Hardware-backed asymmetric authentication (`ed25519-sk`). |

---

## 7. Command-Line Interface

Sections 7.1–7.3 provide the **13-dimension quick reference** for core security tools. Sections 7.4–7.5 provide **full 10-part Command Pedagogy** for `ssh-keygen` and `lynis`.

### 7.1 `ssh-keygen` — SSH Key, FIDO2, and Certificate Authority Tool (13-Dimension Quick Reference)

1. **Binary identity**: `/usr/bin/ssh-keygen` — owned by `openssh-client` (Debian/Ubuntu) or `openssh` (RHEL-family).
2. **Purpose & problem solved**: Generates, converts, manages, and signs SSH key pairs, FIDO2/U2F hardware-backed keys, and SSH user/host certificates, eliminating password-based authentication and static key sprawl.
3. **Syntax grammar**:
   - Key generation: `ssh-keygen [-t type] [-b bits] [-C comment] [-f output_keyfile] [-N passphrase]`
   - CA signing: `ssh-keygen -s ca_key -I key_id [-h] [-n principals] [-V validity_interval] [-O option] pubkey.pub`
   - Inspection: `ssh-keygen -L -f cert_file` (inspect cert) / `ssh-keygen -l -f key_file` (fingerprint)
4. **Options & modifiers**:
   - `-t ed25519` / `-t ed25519-sk`: Selects Ed25519 or FIDO2/U2F security-key-backed Ed25519.
   - `-O resident` / `-O verify-required`: Stores FIDO2 key handle on hardware token; requires PIN/biometric verification per use.
   - `-s <ca_key>`: Signs a public key using `<ca_key>` to produce a `-cert.pub` certificate.
   - `-h`: Signs a *host* certificate (omitting `-h` signs a *user* certificate).
   - `-I <identity>`: Embedded key identifier logged by `sshd` on authentication.
   - `-n <principals>`: Comma-separated allowed usernames (user cert) or FQDNs/IPs (host cert).
   - `-V <interval>`: Validity window, e.g., `+8h` (8 hours from now) or `-5m:+1d`.
   - `-a <rounds>`: KDF rounds (bcrypt) for private key passphrase protection (e.g., `-a 100`).
5. **Input**: Arguments, interactive prompts (passphrase/FIDO2 touch), or key/certificate files (`*.pub`, `*-cert.pub`, `known_hosts`).
6. **Output**: `stdout` displays fingerprints (SHA256 base64), randomart, or decoded certificate fields (`-L`). Writes private key (`0600`), public key (`0644`), or signed certificate (`-cert.pub`) to disk. `stderr` reports passphrase/touch errors or invalid flags.
7. **Side effects**: Creates or overwrites key files on disk; `-R <host>` mutates `~/.ssh/known_hosts`; `-p` re-encrypts a private key in place.
8. **Permissions**: Standard user privileges for user keys. Reading host keys (`/etc/ssh/ssh_host_*_key`) or signing with a protected CA key requires `root` or dedicated CA service account permissions.
9. **Exit status**: `0` on success; `1` on syntax, file I/O, passphrase mismatch, or cryptographic failure.
10. **Verification**: Inspect generated certificate with `ssh-keygen -L -f id_ed25519-cert.pub`; verify fingerprint with `ssh-keygen -l -E sha256 -f id_ed25519.pub`.
11. **Error diagnosis**:
    - `Enrollment failed: device not found`: Missing `libfido2` or `/dev/hidraw*` udev permissions for non-root user.
    - `Signing key must be specified with -s`: Missing CA private key argument.
    - `Invalid certificate time`: Malformed `-V` syntax (must be `[+|-]timespec` or `YYYYMMDD[HHMMSS]`).
12. **Discovery**: `ssh-keygen --help` (prints concise flag summary), `man 1 ssh-keygen`, `command -v ssh-keygen`.
13. **Distribution/version notes**: OpenSSH >= 8.2 (Ubuntu 20.04+, Debian 11+, RHEL 9+) is required for `-t ed25519-sk` / `ecdsa-sk`. RHEL 8 ships OpenSSH 8.0 and lacks FIDO2 support.

### 7.2 `ss` — Socket Statistics & Network Attack Surface Inspector

1. **Binary identity**: `/usr/bin/ss` (or `/bin/ss`) — part of `iproute2` package (Debian/Ubuntu and RHEL-family).
2. **Purpose & problem solved**: Directly queries kernel socket state via Netlink (`NETLINK_SOCK_DIAG`), replacing deprecated `netstat` (which parsed `/proc/net/*` slowly). Essential for attack-surface enumeration (finding unexpected listening ports and established connections).
3. **Syntax grammar**: `ss [OPTIONS] [ FILTER ]` where `FILTER := [ state STATE-FILTER ] [ EXPRESSION ]` (e.g., `sport = :22`).
4. **Options & modifiers**:
   - `-t`, `-u`, `-w`, `-x`: Filter TCP, UDP, RAW, or UNIX domain sockets.
   - `-l`: Show only `LISTEN` sockets (attack surface).
   - `-n`: Do not resolve service names or hostnames (fast, avoids DNS leaks).
   - `-p`: Show owning process (`pid`, `fd`, command name).
   - `-e`: Show extended socket info (`uid`, `ino`, `sk` cookie).
   - `-a`: Show all sockets (listening + non-listening).
   - `-K`: Forcibly close matching sockets (requires kernel `CONFIG_INET_DIAG_DESTROY`).
5. **Input**: CLI flags and optional filter expressions (`dport = :443`, `src 10.0.0.0/8`).
6. **Output**: Tabular `stdout` (`Netid`, `State`, `Recv-Q`, `Send-Q`, `Local Address:Port`, `Peer Address:Port`, `Process`). `stderr` reports invalid filter syntax or Netlink errors.
7. **Side effects**: Read-only by default; `-K` terminates active TCP connections in the kernel.
8. **Permissions**: Any user can list sockets, but `-p` (process/PID mapping) requires `root` or `CAP_DAC_READ_SEARCH` + `CAP_SYS_PTRACE` to inspect other users' `/proc/<pid>/fd`. `-K` requires `CAP_NET_ADMIN`.
9. **Exit status**: `0` on success; `1` or `2` on invalid syntax or Netlink permission error.
10. **Verification**: Cross-check listening sockets against `lsof -i -P -n` or `nft list ruleset` to ensure every open port is expected and firewalled.
11. **Error diagnosis**:
    - Empty `users:(...)` column when passing `-p`: Run with `sudo` (lacking privileges to read `/proc/<pid>/fd`).
    - `RTNETLINK answers: Operation not supported` with `-K`: Kernel compiled without `CONFIG_INET_DIAG_DESTROY`.
12. **Discovery**: `ss --help`, `man 8 ss`, `apropos socket`.
13. **Distribution/version notes**: Consistent across Debian/Ubuntu and RHEL-family; older `iproute2` versions may lack JSON output or specific TCP congestion fields.

### 7.3 `lynis` — Security Auditing & Hardening Scanner

1. **Binary identity**: `/usr/sbin/lynis` — package `lynis` (Debian/Ubuntu universe; EPEL on RHEL-family).
2. **Purpose & problem solved**: Performs non-destructive local host security auditing across kernel, authentication, filesystems, networking, and installed daemons, producing a hardening index and actionable remediation items.
3. **Syntax grammar**: `lynis audit system [OPTIONS]` | `lynis show <profiles|settings|tests>`
4. **Options & modifiers**:
   - `--quick` / `-Q`: Non-interactive run without pausing for Enter.
   - `--pentest`: Run unprivileged audit (skips tests requiring root).
   - `--profile <file>`: Load custom test/skip profile (`.prf`).
   - `--tests "<test_ids>"`: Run specific test IDs (e.g., `"SSH-7408 KRNL-6000"`).
   - `--report-file <path>` / `--log-file <path>`: Override default `/var/log/lynis-report.dat` and `/var/log/lynis.log`.
5. **Input**: CLI flags, `/etc/lynis/default.prf` or custom `.prf` files, and host system state (`/etc`, `/proc`, `/sys`, package DBs).
6. **Output**: Colorized structured `stdout` (`[ OK ]`, `[ SUGGESTION ]`, `[ WARNING ]`), plus machine-parseable key-value report in `/var/log/lynis-report.dat` and detailed log in `/var/log/lynis.log`.
7. **Side effects**: Writes report/log files to `/var/log/` (or `/tmp` if unprivileged). Does *not* modify system configuration.
8. **Permissions**: Full audit requires `root` (`sudo lynis audit system`) to inspect `/etc/shadow`, `sshd_config`, kernel sysctls, and firewall rules.
9. **Exit status**: `0` on completed audit (even if warnings exist); non-zero on invalid arguments, missing profile, or fatal permission error.
10. **Verification**: Inspect `/var/log/lynis-report.dat` (`grep -E '^(warning|suggestion|hardening_index)' /var/log/lynis-report.dat`).
11. **Error diagnosis**:
    - `This program can only be run by root` (without `--pentest`): Run with `sudo` or add `--pentest`.
    - `File permissions are not secure` on custom `.prf` or plugin: Ensure `root:root` ownership and `0640`/`0600` mode.
12. **Discovery**: `lynis --help`, `man 8 lynis`, `lynis show tests`.
13. **Distribution/version notes**: Upstream CISOfy repo often provides newer test definitions than distro repos (`apt`/`dnf` EPEL).

---

### 7.4 Command Pedagogy: `ssh-keygen`

- **A. Problem & Motivation**: Distributing static `authorized_keys` across hundreds of servers creates an unrevokable, unexpiring credential sprawl problem—and TOFU (Trust On First Use) host keys invite MITM warnings on rebuilt hosts. `ssh-keygen` solves both by generating modern Ed25519/FIDO2 keys *and* acting as an offline/automated **SSH Certificate Authority (CA)** that mints short-lived, principal-scoped certificates.
- **B. Command Identity**: `/usr/bin/ssh-keygen` (`openssh-client` / `openssh`).
- **C. Syntax Grammar**: `ssh-keygen -s <ca_key> -I <key_id> [-h] [-n <principals>] [-V <validity>] [-O <option>] <pubkey.pub>`
- **D. Token-by-Token Explanation of a Real Command**:
  ```bash
  ssh-keygen -s ~/.ssh/sea_user_ca -I "alice@corp-20261129" -n ops-admin,deploy -V -5m:+8h -z 42 ~/.ssh/id_ed25519.pub
  ```
  - `-s ~/.ssh/sea_user_ca`: Signs the target public key using the CA private key (never copied to servers).
  - `-I "alice@corp-20261129"`: Embeds the Key ID string, which `sshd` logs verbatim in `journalctl` / `auth.log` on every login for non-repudiation.
  - `-n ops-admin,deploy`: Restricts the certificate to these comma-separated **principals** (matched against `AuthorizedPrincipalsFile` or the Linux username).
  - `-V -5m:+8h`: Sets validity from 5 minutes *before* now (absorbing minor NTP clock skew) to 8 hours *after* now—eliminating permanent key compromise.
  - `-z 42`: Assigns a monotonic serial number (`42`) for revocation (`krl` / `RevokedKeys`) and audit correlation.
  - `~/.ssh/id_ed25519.pub`: The user's public key; `ssh-keygen` writes the signed certificate alongside it as `~/.ssh/id_ed25519-cert.pub`.
- **E. Engineering Decision Analysis**: Why `-t ed25519` (or `ed25519-sk` for hardware FIDO2) over RSA-2048? Ed25519 offers 128-bit security with 256-bit keys, constant-time operations (immune to padding-oracle/timing side channels), and tiny signatures. Pair with `-a 100` (100 bcrypt KDF rounds) when encrypting private keys on disk.
- **F. Input/Output Semantics**: Reads PEM/OpenSSH key files; writes private key (`0600`), public key (`0644`), or `-cert.pub` (`0644`). `-L -f <cert>` decodes all certificate fields to `stdout`.
- **G. Reproducible Execution & Observation**:
  ```bash
  ssh-keygen -t ed25519 -N "" -f /tmp/test_ca -C "test-ca"
  ssh-keygen -t ed25519 -N "" -f /tmp/user_key
  ssh-keygen -s /tmp/test_ca -I "test-user" -n ops -V +1h /tmp/user_key.pub
  ssh-keygen -L -f /tmp/user_key-cert.pub
  ```
- **H. Variations & Counterexamples**:
  - *Counterexample*: Omitting `-n` when signing a user certificate creates a certificate valid for **zero** principals (or worse, if `AuthorizedPrincipalsFile` is misconfigured, ambiguous matching). Always explicitly specify `-n`.
  - *Host certificates*: Add `-h` (`ssh-keygen -s host_ca -I web01 -h -n web01.internal -V +365d /etc/ssh/ssh_host_ed25519_key.pub`).
- **I. Verification & Troubleshooting**: Run `ssh-keygen -L -f *-cert.pub` and verify `Type: ssh-ed25519-cert-v01@openssh.com user certificate`, `Principals`, and `Valid` timestamps.
- **J. Discovery & Transfer**: `man 1 ssh-keygen`, `ssh-keygen --help`.

---

### 7.5 Command Pedagogy: `lynis`

- **A. Problem & Motivation**: Manual hardening drifts over time as packages are installed, services are added, and admins apply quick fixes. `lynis` automates a comprehensive, read-only local security audit across kernel sysctls, SSH, PAM, filesystems, and compilers, turning invisible configuration drift into a prioritized, repeatable baseline check.
- **B. Command Identity**: `/usr/sbin/lynis` (`lynis` package; shell-script-based modular auditor).
- **C. Syntax Grammar**: `lynis audit system [--quick] [--pentest] [--tests "<IDs>"] [--profile <file.prf>]`
- **D. Token-by-Token Explanation of a Real Command**:
  ```bash
  sudo lynis audit system --quick --tests-from-group "ssh,kernel" --report-file /tmp/lynis-audit.dat
  ```
  - `sudo`: Required for full visibility into `/etc/shadow`, `/etc/ssh/sshd_config`, `/proc/sys/`, and `nftables`.
  - `audit system`: Runs the local host security audit mode (vs `audit dockerfile`).
  - `--quick` (`-Q`): Runs non-interactively without pausing between sections for `[Press ENTER to continue]`—essential for Ansible/CI pipelines.
  - `--tests-from-group "ssh,kernel"`: Scopes execution to specific test categories for fast regression checks after hardening changes.
  - `--report-file /tmp/lynis-audit.dat`: Redirects the machine-parseable key=value report away from `/var/log/lynis-report.dat`.
- **E. Engineering Decision Analysis**: Never chase a `100` `hardening_index` blindly! Some Lynis suggestions (e.g., disabling USB storage or adding `aide`) may conflict with your architecture or duplicate an external control. Treat Lynis findings as engineering inputs to risk-triage, and suppress accepted exceptions in `/etc/lynis/custom.prf` (`skip-test=KRNL-5788`).
- **F. Input/Output Semantics**: Emits colorized status (`[ OK ]`, `[ SUGGESTION ]`, `[ WARNING ]`) to `stdout`, verbose execution trace to `/var/log/lynis.log`, and structured `key=value` / `suggestion[]=...` lines to `/var/log/lynis-report.dat`.
- **G. Reproducible Execution & Observation**:
  ```bash
  sudo lynis audit system --quick
  sudo grep -E '^(hardening_index|warning\[\]|suggestion\[\])' /var/log/lynis-report.dat | head -n 20
  ```
- **H. Variations & Counterexamples**:
  - *Counterexample*: Running `lynis audit system` *without* `sudo` (or `--pentest`) immediately aborts with `This program can only be run by root`. Using `--pentest` works unprivileged but skips root-only checks, artificially lowering coverage.
- **I. Verification & Troubleshooting**: Confirm exit code `0` and parse `hardening_index` + `warning[]` entries in `lynis-report.dat`.
- **J. Discovery & Transfer**: `man 8 lynis`, `lynis show tests`, `lynis show groups`.

---

## 8. Configuration Language

### 8.1 `sshd_config` — OpenSSH Daemon Configuration Language

#### Character-Level & Lexical Mechanics
- **Parser**: Line-oriented parser inside `/usr/sbin/sshd`, evaluated at startup and on `SIGHUP` (`systemctl reload sshd`).
- **Syntax**: `Keyword Value` (or `Keyword=Value`). Keywords are **case-insensitive** (`PermitRootLogin` == `permitrootlogin`), while values (paths, usernames, cipher strings) are **case-sensitive**.
- **Comments & Quoting**: `#` starts a comment to end-of-line. Arguments containing spaces must be double-quoted (`"..."`).
- **Algorithm List Modifiers**: Comma-separated algorithm directives (`Ciphers`, `KexAlgorithms`, `MACs`) support three character prefixes:
  - `+` appends to the built-in default list (`Ciphers +aes256-cbc`).
  - `-` removes from the default list (`KexAlgorithms -diffie-hellman-group1-sha1`).
  - `^` prepends to the default list.
  - *No prefix* replaces the entire default list (recommended for strict AEAD baselines).

#### Semantic-Level Mechanics (First-Match-Wins + `Match` Blocks)
1. **First-Match-Wins Precedence**:
   Unlike Nginx or `sysctl`, `sshd_config` uses **first-obtained value wins**. Once `sshd` parses `PasswordAuthentication yes`, any *subsequent* `PasswordAuthentication no` is **silently ignored**.
   - **The `Include` Trap**: Modern Debian/Ubuntu and RHEL 9 place `Include /etc/ssh/sshd_config.d/*.conf` at the **very top** of `/etc/ssh/sshd_config`. Files inside `sshd_config.d/` are loaded in lexicographical order (`00-` before `50-` before `99-`). Therefore, your hardening drop-in **must** be named `00-sea-hardening.conf` so it beats `50-cloud-init.conf`!
2. **Conditional `Match` Blocks**:
   `Match User|Group|Host|Address|LocalPort <pattern>` scopes all following directives until the next `Match` or `EOF`.
   - **Placement Rule**: `Match` blocks **must** live at the bottom of `sshd_config`. Any global directive placed *after* a `Match` block is absorbed into that `Match` block (or rejected).
   - Only a subset of directives is valid inside `Match` (e.g., `PasswordAuthentication`, `AllowTcpForwarding`, `ForceCommand`, `ChrootDirectory`).
3. **Validation & Error Behavior**:
   - `sudo sshd -t`: Syntax and semantic validation (exits `0` if valid).
   - `sudo sshd -T -C user=deploy,addr=10.10.0.5`: Dumps the **effective evaluated configuration** for that exact connection tuple, proving `Match` and `Include` precedence.
   - **Fail-Closed**: Broken syntax causes `sshd -t` and `sshd` startup to abort with non-zero exit status.

### 8.2 `sysctl.conf` / `sysctl.d/*.conf` — Kernel Parameter Configuration

#### Character-Level & Lexical Mechanics
- **Parser**: `systemd-sysctl` at boot and `sysctl --system` at runtime; writes directly to `/proc/sys/<path>`.
- **Key-to-Path Mapping**: Dots (`.`) or slashes (`/`) in the key map to directories under `/proc/sys/`:
  `net.ipv4.ip_forward = 0` $\iff$ `echo 0 > /proc/sys/net/ipv4/ip_forward`.
  (If a network interface name itself contains a dot, e.g., VLAN `eth0.10`, you *must* use slashes: `net/ipv4/conf/eth0.10/rp_filter = 1`.)
- **Comments & Ignore Prefix**: Both `#` and `;` start comments. Prefixing a key with `-` (e.g., `-net.ipv6.conf.all.disable_ipv6 = 1`) instructs `sysctl` to **ignore `ENOENT`/errors** if that kernel module or sysctl is absent.

#### Semantic-Level Mechanics (Last-Match-Wins)
- **Precedence**: `systemd-sysctl` scans `/etc/sysctl.d/*.conf`, `/run/sysctl.d/*.conf`, and `/usr/lib/sysctl.d/*.conf`.
  - If two directories contain the *same filename*, `/etc/sysctl.d/` overrides `/usr/lib/sysctl.d/`.
  - Across different filenames, files are sorted lexicographically and applied in order—**last-match-wins** (`99-sea-hardening.conf` overrides `10-network-security.conf`).
- **Validation**: `sudo sysctl -p /etc/sysctl.d/99-sea-hardening.conf` applies and reports any invalid keys or values. Note that `sysctl` is **not** transactional: valid keys before an invalid line are still written to `/proc/sys/`.

---

## 9. Installation and Implementation

We demonstrate manual, transparent hardening of an SSH + Kernel + Host Firewall baseline, comparing Debian/Ubuntu and RHEL-family conventions.

### 9.1 Kernel Hardening (`sysctl`)
Create `/etc/sysctl.d/99-sea-hardening.conf` (`0644`, `root:root`):

```ini
# Network stack hardening (anti-spoofing, anti-MITM, SYN flood mitigation)
net.ipv4.conf.all.rp_filter = 1
net.ipv4.conf.default.rp_filter = 1
net.ipv4.conf.all.accept_redirects = 0
net.ipv4.conf.default.accept_redirects = 0
net.ipv6.conf.all.accept_redirects = 0
net.ipv4.conf.all.send_redirects = 0
net.ipv4.conf.all.accept_source_route = 0
net.ipv4.icmp_echo_ignore_broadcasts = 1
net.ipv4.tcp_syncookies = 1
net.ipv4.tcp_rfc1337 = 1

# Kernel & memory hardening
kernel.kptr_restrict = 2
kernel.dmesg_restrict = 1
kernel.yama.ptrace_scope = 1
kernel.unprivileged_bpf_disabled = 1
fs.protected_hardlinks = 1
fs.protected_symlinks = 1
fs.suid_dumpable = 0
```

Apply immediately:
```bash
sudo sysctl --system
```

### 9.2 SSH Hardening with SSH CA & FIDO2
1. **Generate an offline SSH User CA** (on a secure admin workstation or KMS, never on target servers):
   ```bash
   ssh-keygen -t ed25519 -a 100 -f ~/.ssh/sea_user_ca -C "SEA User CA"
   ```
2. **Deploy CA public key to target server**:
   ```bash
   sudo install -o root -g root -m 0644 sea_user_ca.pub /etc/ssh/ca.pub
   ```
3. **Configure `/etc/ssh/sshd_config.d/00-sea-hardening.conf`** (note `00-` ensures first-match-wins precedence over distro defaults):
   - *Debian/Ubuntu*: service is `ssh.service` (`/etc/ssh/sshd_config` includes `/etc/ssh/sshd_config.d/*.conf`).
   - *RHEL-family*: service is `sshd.service` (`/etc/ssh/sshd_config` includes `/etc/ssh/sshd_config.d/*.conf` on RHEL 9; on RHEL 8 edit `/etc/ssh/sshd_config` directly).

```text
# Authentication & Access Control
PermitRootLogin no
PasswordAuthentication no
KbdInteractiveAuthentication no
PubkeyAuthentication yes
AuthenticationMethods publickey
TrustedUserCAKeys /etc/ssh/ca.pub
AuthorizedPrincipalsFile /etc/ssh/auth_principals/%u
MaxAuthTries 3
LoginGraceTime 30
PermitEmptyPasswords no

# Cryptography (AEAD + PFS only)
KexAlgorithms curve25519-sha256,curve25519-sha256@libssh.org
Ciphers chacha20-poly1305@openssh.com,aes256-gcm@openssh.com
MACs hmac-sha2-512-etm@openssh.com,hmac-sha2-256-etm@openssh.com

# Attack Surface Reduction
X11Forwarding no
AllowAgentForwarding no
AllowTcpForwarding no
PermitTunnel no
ClientAliveInterval 300
ClientAliveCountMax 2
LogLevel VERBOSE
```

4. **Create principals mapping** (`/etc/ssh/auth_principals/ops`, mode `0644`, `root:root`):
   ```text
   ops-admin
   ```
5. **Validate and reload**:
   ```bash
   sudo sshd -t && sudo systemctl reload sshd   # or 'ssh' on Debian/Ubuntu
   ```

### 9.3 Mandatory Access Control (MAC): AppArmor vs SELinux
- **Debian/Ubuntu (AppArmor)**:
  - Check status: `sudo aa-status`
  - Enforce a profile: `sudo aa-enforce /etc/apparmor.d/usr.sbin.nginx`
- **RHEL-family (SELinux)**:
  - Check status: `sestatus` / `getenforce` (must be `Enforcing`).
  - Set enforcing permanently in `/etc/selinux/config` (`SELINUX=enforcing`, `SELINUXTYPE=targeted`).
  - Label custom SSH port or web root: `sudo semanage port -a -t ssh_port_t -p tcp 2222`.

### 9.4 TLS Hardening (Reverse Proxy / Web Tier)
Enforce TLS 1.2/1.3 only, AEAD ciphers, OCSP stapling, and HSTS (e.g., Nginx):
```nginx
ssl_protocols TLSv1.2 TLSv1.3;
ssl_ciphers ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384:ECDHE-ECDSA-CHACHA20-POLY1305:ECDHE-RSA-CHACHA20-POLY1305;
ssl_prefer_server_ciphers off; # Let TLS 1.3 clients pick ChaCha20/AES-GCM
ssl_stapling on;
ssl_stapling_verify on;
add_header Strict-Transport-Security "max-age=63072000; includeSubDomains" always;
```

### 9.5 Secrets Management & Patch Management
- **Secrets**: Never store secrets in environment variables (readable via `/proc/<pid>/environ` or `ps e`) or CLI flags (`ps aux`). Use HashiCorp Vault / cloud KMS with `tmpfs` (`mode=0700`, `size=10M`) or `systemd` `LoadCredential=` / `SetCredentialEncrypted=`.
- **Patch Management**:
  - Prioritize using **CVSS** (severity) + **EPSS** (exploit probability) + **CISA KEV** (actively exploited).
  - *Debian/Ubuntu*: `unattended-upgrades` (`/etc/apt/apt.conf.d/50unattended-upgrades`).
  - *RHEL-family*: `dnf-automatic` (`/etc/dnf/automatic.conf`, `upgrade_type = security`).

---

## 10. Verification

1. **Kernel Parameters**:
   ```bash
   sysctl kernel.kptr_restrict kernel.dmesg_restrict net.ipv4.tcp_syncookies
   # Expected: = 2, = 1, = 1
   ```
2. **SSH Effective Configuration**:
   ```bash
   sudo sshd -T | grep -E 'permitrootlogin|passwordauthentication|trustedusercakeys|ciphers'
   # Expected: permitrootlogin no, passwordauthentication no, trustedusercakeys /etc/ssh/ca.pub
   ```
3. **Network Attack Surface**:
   ```bash
   sudo ss -tulnpe
   # Expected: Only intended ports bound (e.g., 22, 443); no 0.0.0.0 bindings for internal services.
   ```
4. **TLS Verification**:
   ```bash
   openssl s_client -connect localhost:443 -tls1_3 -brief
   # Expected: Protocol version: TLSv1.3, Ciphersuite: TLS_AES_256_GCM_SHA384 (or CHACHA20)
   ```
5. **Baseline Audit**:
   ```bash
   sudo lynis audit system --quick
   # Inspect /var/log/lynis-report.dat for hardening_index and remaining warnings.
   ```

---

## 11. Troubleshooting

### 11.1 Structured 10-Step Engineering Diagnostic Method
1. **Define the Symptom**: State exact failure (e.g., `Permission denied (publickey)` vs `Connection refused` vs `EACCES`).
2. **Reproduce & Isolate**: Test with verbose client flags (`ssh -vvv`, `curl -vvv`).
3. **Check Service & Socket State**: `systemctl status sshd`, `ss -tulnp | grep 22`.
4. **Validate Configuration Syntax & Effective Precedence**: `sshd -t`, `sshd -T -C user=...,addr=...`.
5. **Inspect Authentication & System Logs**: `journalctl -u sshd -n 50` or `/var/log/auth.log` (Deb) / `/var/log/secure` (RHEL).
6. **Verify Filesystem Permissions & Ownership**: Check `~/.ssh` (`0700`), `authorized_keys` (`0600`), `/etc/ssh/auth_principals/*` (`0644`).
7. **Check MAC (SELinux / AppArmor) Denials**: `ausearch -m avc -ts recent` (RHEL) or `dmesg | grep apparmor` (Deb).
8. **Check Host Firewall & Network Path**: `nft list ruleset`, `tcpdump -ni any port 22`.
9. **Check PAM & Account State**: `passwd -S <user>`, `pam_faillock` lockouts (`faillock --user <user>`).
10. **Apply Minimal Fix & Re-Verify**: Change one variable at a time and re-test.

### 11.2 Real Failure Modes
- **SSH `00-` vs `99-` Drop-in Precedence Trap**: Placing `PasswordAuthentication no` in `99-hardening.conf` fails if `50-cloud-init.conf` sets `PasswordAuthentication yes`, because `sshd_config` is **first-match-wins**. *Fix*: Use `00-` prefix.
- **SELinux Blocking Non-Standard SSH Port**: Changing `Port 2222` in `sshd_config` causes `sshd` to fail binding with `Permission denied` on RHEL. *Fix*: `semanage port -a -t ssh_port_t -p tcp 2222`.
- **Broken `AuthorizedPrincipalsFile` Permissions**: If `/etc/ssh/auth_principals/` is world-writable or owned by a non-root user, `sshd` silently rejects the certificate. *Fix*: `chown root:root` and `chmod 0755` on directory, `0644` on files.
- **`rp_filter = 1` Dropping Asymmetric Routing**: Strict Reverse Path Filtering drops valid packets on multi-homed hosts with asymmetric routes. *Fix*: Use loose mode (`rp_filter = 2`) on multi-homed routers, `1` on single-homed hosts.

---

## 12. Security

- **Protecting the SSH CA Private Key**: The SSH CA private key (`sea_user_ca`) is a crown-jewel asset; anyone possessing it can mint valid certificates for any principal. Store it in an HSM, Vault SSH Secrets Engine, or air-gapped offline YubiKey, never on target servers.
- **Avoiding Lockout During Hardening**: Always keep an active, verified root/sudo session open while testing `sshd_config` or `nftables` changes, and use `sshd -t` before reloading.
- **Secrets in Memory**: Mount secret staging directories as `tmpfs` with `nosuid,nodev,noexec` and restrictive permissions (`0700`), and never bake secrets into OCI container layers or `/etc/systemd/system/*.service` `Environment=` lines (which are world-readable via `systemctl show`).

---

## 13. Advanced Engineering

- **Microsegmentation & eBPF**: Traditional iptables/nftables scale poorly at thousands of dynamic container endpoints. Cilium/eBPF attaches programs at `tc` and socket (`sockops`) hooks for O(1) identity-based policy enforcement without conntrack exhaustion.
- **Kernel Livepatching**: `kpatch` (RHEL) and `canonical-livepatch` (Ubuntu) patch critical kernel CVEs in memory without rebooting, preserving uptime SLAs between scheduled maintenance windows.
- **Hardware Root of Trust**: Measured Boot (TPM 2.0) + Secure Boot + LUKS2 bound to TPM PCRs (`systemd-cryptenroll --tpm2-device=auto`) prevents offline disk tampering and Evil Maid attacks.

---

## 14. Laboratory

### Lab 1: SSH Certificate Authority, FIDO2/Hardened `sshd`, and Fault Injection

1. **Learning Objective**: Deploy an SSH User CA with short-lived certificates, harden `sshd_config` using first-match-wins drop-ins, and diagnose injected authentication/MAC failures.
2. **Required Knowledge**: SSH basics, Linux file permissions, `systemd`, `journalctl`.
3. **Required Environment**: 2 Linux VMs (KVM/QEMU or libvirt): `ca-admin` (client/CA) and `target-host` (Ubuntu 24.04 or RHEL 9).
4. **Network/System Topology**:
   ```
   [ca-admin: 192.168.122.10] ---- (virbr0: 192.168.122.0/24) ----> [target-host: 192.168.122.20:22]
   ```
5. **Addressing & Naming Plan**: `ca-admin` (`192.168.122.10`), `target-host` (`192.168.122.20`), user `ops` on `target-host`.
6. **Initial Conditions**: Fresh `target-host` with `openssh-server` running and `ops` user created.
7. **Tasks**:
   - On `ca-admin`: Generate CA (`ssh-keygen -t ed25519 -f ~/sea_ca`) and user key (`ssh-keygen -t ed25519 -f ~/.ssh/ops_key`).
   - Sign `ops_key.pub` for principal `ops-admin` valid for 2 hours: `ssh-keygen -s ~/sea_ca -I "lab-ops" -n ops-admin -V +2h ~/.ssh/ops_key.pub`.
   - On `target-host`: Copy `sea_ca.pub` to `/etc/ssh/ca.pub`, configure `/etc/ssh/sshd_config.d/00-sea-hardening.conf` (Section 9.2), create `/etc/ssh/auth_principals/ops` containing `ops-admin`, validate with `sshd -t`, and reload `sshd`.
8. **Expected Behavior**: `ssh -i ~/.ssh/ops_key ops@192.168.122.20` succeeds without a password or `authorized_keys` entry.
9. **Verification Commands & Expected Outputs**:
   - `ssh-keygen -L -f ~/.ssh/ops_key-cert.pub` -> `Principals: ops-admin`, `Valid: from ... to ...`.
   - `sudo journalctl -u sshd -n 10` -> `Accepted publickey for ops ... ID lab-ops (serial 0) CA ED25519 SHA256:...`.
10. **Failure Scenarios (Deliberate Fault Injection)**:
    - *Fault A*: Rename `00-sea-hardening.conf` to `99-sea-hardening.conf` while `50-cloud-init.conf` has `PasswordAuthentication yes`. Observe `sshd -T | grep passwordauthentication` returning `yes`.
    - *Fault B*: Change `/etc/ssh/auth_principals/ops` content to `wrong-principal` and attempt login.
    - *Fault C*: Sign a certificate with `-V -2h:-1h` (already expired) and attempt login.
11. **Systematic Troubleshooting Guide**:
    - Run `ssh -vvv -i ~/.ssh/ops_key ops@192.168.122.20` (observe `Server accepts key` vs `Permission denied`).
    - On `target-host`, inspect `journalctl -u sshd` (`Certificate invalid: expired` for Fault C; `Authentication refused: bad principals` for Fault B).
    - Run `sudo sshd -T` to detect precedence override in Fault A.
12. **Cleanup and Recovery**: Restore `00-sea-hardening.conf`, correct `/etc/ssh/auth_principals/ops`, re-sign valid cert, and verify login.
13. **Further Experiments**: Add `-O force-command="/usr/bin/uptime"` when signing a restricted cert and verify command enforcement.

---

## 15. Assessment

Mapped to Competency Levels 1–5:
- **Level 1 (Foundational Recall)**: Explain the CIA triad, differentiate DAC from MAC, and identify what `sshd -t` checks.
- **Level 2 (Guided Implementation)**: Apply a `sysctl.d` hardening file and configure `sshd_config` to disable root login and password authentication.
- **Level 3 (Independent Analysis)**: Given a `ss -tulnpe` output and a `lynis` report, perform an attack surface analysis and remediate the top 3 findings without breaking active services.
- **Level 4 (Fault Diagnosis & Architecture)**: Diagnose why an SSH CA certificate fails authentication when `sshd -t` passes (e.g., `Match` precedence, expired `Valid` window, or SELinux context denial) using `sshd -T` and `journalctl`.
- **Level 5 (System Design)**: Architect a Zero Trust remote-access and secrets pipeline for a multi-tier Linux environment (Bastion + SSH CA + FIDO2 + KMS/Vault + eBPF/nftables microsegmentation) and justify every control against STRIDE threats.

---

## 16. References

1. **NIST SP 800-207**: *Zero Trust Architecture* (National Institute of Standards and Technology, 2020).
2. **NIST SP 800-123**: *Guide to General Server Security* (NIST).
3. **RFC 4251–4254**: *The Secure Shell (SSH) Protocol Architecture, Authentication, Transport, and Connection Protocols* (IETF, 2006).
4. **RFC 8446**: *The Transport Layer Security (TLS) Protocol Version 1.3* (IETF, 2018).
5. **RFC 5280**: *Internet X.509 Public Key Infrastructure Certificate and CRL Profile* (IETF, 2008).
6. **Linux Man-Pages**: `sshd_config(5)`, `ssh-keygen(1)`, `sysctl(8)`, `sysctl.conf(5)`, `ss(8)`, `pam(8)`, `selinux(8)`, `apparmor(7)`.
7. **Linux Kernel Documentation**: `Documentation/admin-guide/sysctl/net.rst` and `Documentation/admin-guide/sysctl/kernel.rst`.
8. **CIS Benchmarks**: *CIS Distribution Independent Linux Benchmark* & *CIS Ubuntu/Red Hat Enterprise Linux Benchmarks* (Center for Internet Security).
9. **OWASP**: *Transport Layer Security Cheat Sheet* & *Secrets Management Cheat Sheet* (OWASP Foundation).
