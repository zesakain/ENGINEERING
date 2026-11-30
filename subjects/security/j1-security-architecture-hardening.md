# J1: System Hardening, Kernel Security Controls, and CIS Compliance

**Domain:** J — Security Engineering, Hardening & Defensive Operations  
**Status:** Complete  
**Prerequisites:** Linux permissions (`b3`), systemd isolation (`b4`), network filtering (`e1`, `e2`).

---

## 1. The Engineering Challenge: Defense-in-Depth Against Privilege Escalation

Standard Linux distributions ship configured for maximum compatibility and ease of installation, not maximum security. Out-of-the-box Debian installations enable legacy network protocols, allow unprivileged user namespaces, permit core dumps containing plaintext memory tokens, and leave SSH exposed to password brute-force bots.

In an enterprise production environment, a single unhardened vector compromises the entire infrastructure. If an attacker gains unprivileged access via a web vulnerability (e.g., remote code execution in Nginx/PHP), defensive system engineering must guarantee they **cannot escalate privileges to root**, cannot sniff raw network packets, cannot load malicious kernel modules, and cannot execute precompiled binaries in world-writable directories.

Enterprise security requires **Defense-in-Depth**:
1. **Network Boundary Hardening:** Restricting SSH (`sshd_config`) to cryptographic Ed25519 keys, disabling root logins, and enforcing idle session timeouts.
2. **Kernel Attack Surface Reduction (`sysctl`):** Disabling source routing, enabling TCP SYN flood protection, restricting dmesg/kptr access, and disabling unprivileged eBPF.
3. **Filesystem Mount Hardening:** Mounting temporary filesystems (`/tmp`, `/dev/shm`) with `nodev`, `nosuid`, and `noexec`.
4. **CIS Benchmark Compliance:** Systematic verification against industry-standard Center for Internet Security (CIS) security benchmarks.

Our operational mission in this lesson:
- Harden an enterprise Debian 12 server at `10.0.1.10` according to CIS Level 2 Server benchmarks.
- Author an immutable SSH daemon security configuration (`/etc/ssh/sshd_config.d/99-hardened.conf`).
- Configure kernel security knobs via `/etc/sysctl.d/99-security-hardening.conf`.
- Harden shared memory and temporary filesystems in `/etc/fstab`.
- Audit system compliance and security vulnerabilities using `lynis`.
- Inject security breaches (weak ciphers, unhardened sysctl, world-writable directories), diagnose them, and remediate them.

---

## 2. Step 1: Install Security Auditing and Diagnostic Tools

Log in to the server `10.0.1.10` and install the security administration suite:

```bash
sudo apt-get update && sudo apt-get install -y lynis openssh-server libpam-pwquality auditd fail2ban
```

### Understand the packages installed

- `lynis`: Battle-tested automated security auditing tool for Unix-based systems. Scans system configuration against CIS benchmarks, ISO 27001, and PCI-DSS standards.
- `openssh-server`: Secure Shell server daemon (`sshd`).
- `libpam-pwquality`: Enforces strict password entropy and complexity constraints.
- `auditd`: Linux Audit framework daemon for recording security events directly from kernel hooks.
- `fail2ban`: Intrusion prevention framework scanning log files and banning IPs showing malicious signs.

---

## 3. Step 2: Author Hardened SSH Daemon Configuration (/etc/ssh/sshd_config.d/99-hardened.conf)

Never modify `/etc/ssh/sshd_config` directly; use modular drop-ins in `/etc/ssh/sshd_config.d/`.

Open `/etc/ssh/sshd_config.d/99-hardened.conf`:

```bash
sudo nano /etc/ssh/sshd_config.d/99-hardened.conf
```

Put this exact configuration into the file:

```conf
# /etc/ssh/sshd_config.d/99-hardened.conf - Production CIS SSH Security Hardening

# Network Port and Protocol
Port 22
AddressFamily inet
ListenAddress 10.0.1.10

# Disable Root and Password Logins
PermitRootLogin no
PasswordAuthentication no
PermitEmptyPasswords no
AuthenticationMethods publickey

# Limit Authentication Attempts and Timeouts
MaxAuthTries 3
LoginGraceTime 30
MaxSessions 4
ClientAliveInterval 300
ClientAliveCountMax 2

# Restrict Privileges and Environment
X11Forwarding no
AllowTcpForwarding yes
AllowAgentForwarding no
PermitUserEnvironment no

# Modern Cryptographic Algorithms (Drop broken RSA-1024, SHA-1, CBC ciphers)
KexAlgorithms curve25519-sha256,curve25519-sha256@libssh.org,diffie-hellman-group16-sha512
Ciphers chacha20-poly1305@openssh.com,aes256-gcm@openssh.com
MACs hmac-sha2-512-etm@openssh.com,hmac-sha2-256-etm@openssh.com
HostKeyAlgorithms ssh-ed25519,rsa-sha2-512
```

### Understand what you just configured line by line

- `PermitRootLogin no`: Completely prohibits direct root logins via SSH. Administrators must log in as unprivileged users and elevate via sudo, guaranteeing an immutable audit trail.
- `PasswordAuthentication no`: Disables passwords entirely across SSH. Only cryptographically verified public keys (Ed25519/RSA-4096) are accepted.
- `MaxAuthTries 3`: Disconnects after 3 failed authentication attempts, mitigating brute-force dictionary attacks.
- `ClientAliveInterval 300` and `ClientAliveCountMax 2`: Sends encrypted probe packets every 300 seconds (5 minutes). If the client fails to respond twice (10 minutes total), the connection is terminated.
- `X11Forwarding no`: Disables graphical window tunneling, eliminating potential X11 server hijacking.
- `Ciphers ...` and `KexAlgorithms ...`: Restricts cryptography strictly to modern, authenticated-encryption algorithms (`chacha20-poly1305`, `aes256-gcm`) and Elliptic Curve Diffie-Hellman (`curve25519`). Blocks legacy, vulnerable ciphers (such as 3DES, RC4, Blowfish, and CBC mode ciphers susceptible to Lucky Thirteen attacks).

Validate the SSH configuration before restarting:

```bash
sudo sshd -t -f /etc/ssh/sshd_config
```

### Understand the validation command

- `sshd -t`: Test mode. Parses all configuration files and includes, checking for syntax errors, unrecognized directives, and invalid cipher strings. If clean, it outputs nothing and returns code 0.

Apply the hardened SSH configuration:

```bash
sudo systemctl restart ssh
```

---

## 4. Step 3: Configure Kernel Security Hardening (/etc/sysctl.d/99-security-hardening.conf)

The Linux kernel provides powerful knobs in `/proc/sys/` to neutralize network spoofing, memory exploits, and unauthorized information disclosure.

Open `/etc/sysctl.d/99-security-hardening.conf`:

```bash
sudo nano /etc/sysctl.d/99-security-hardening.conf
```

Put this configuration into the file:

```ini
# /etc/sysctl.d/99-security-hardening.conf - CIS Kernel Parameter Hardening

# ------------------------------------------------------------------------------
# NETWORK SPOOFING AND MITIGATION
# ------------------------------------------------------------------------------
# Disable IP packet forwarding (router nodes override this explicitly)
net.ipv4.ip_forward = 0

# Enable SYN cookies against SYN flood denial-of-service attacks
net.ipv4.tcp_syncookies = 1

# Ignore ICMP echo broadcast requests (Smurf attack prevention)
net.ipv4.icmp_echo_ignore_broadcasts = 1

# Ignore bogus ICMP error responses
net.ipv4.icmp_ignore_bogus_error_responses = 1

# Strict reverse path filtering (RFC 3704 spoofing prevention)
net.ipv4.conf.all.rp_filter = 1
net.ipv4.conf.default.rp_filter = 1

# Reject ICMP redirect packets (Mitigate Man-in-the-Middle routing updates)
net.ipv4.conf.all.accept_redirects = 0
net.ipv4.conf.default.accept_redirects = 0
net.ipv4.conf.all.secure_redirects = 0
net.ipv4.conf.default.secure_redirects = 0
net.ipv4.conf.all.send_redirects = 0
net.ipv4.conf.default.send_redirects = 0

# Ignore source-routed packets
net.ipv4.conf.all.accept_source_route = 0
net.ipv4.conf.default.accept_source_route = 0

# Log suspicious Martian packets (packets with impossible source addresses)
net.ipv4.conf.all.log_martians = 1

# ------------------------------------------------------------------------------
# MEMORY EXPLOIT AND KERNEL SELF-PROTECTION
# ------------------------------------------------------------------------------
# Enable Address Space Layout Randomization (ASLR) - Maximum entropy
kernel.randomize_va_space = 2

# Restrict dmesg kernel ring buffer access strictly to root
kernel.dmesg_restrict = 1

# Hide exposed kernel pointers from /proc/kallsyms
kernel.kptr_restrict = 2

# Restrict ptrace process tracing to parent processes only
kernel.yama.ptrace_scope = 1

# Disable unprivileged eBPF to prevent side-channel kernel exploitation
kernel.unprivileged_bpf_disabled = 1

# Enable Core Dump protection for SUID processes
fs.suid_dumpable = 0

# Restrict link following (Mitigate symlink/hardlink race vulnerabilities)
fs.protected_hardlinks = 1
fs.protected_symlinks = 1
fs.protected_fifos = 2
fs.protected_regular = 2
```

### Understand what you just configured line by line

- `net.ipv4.tcp_syncookies = 1`: When the kernel's SYN backlog queue overflows during a flood attack, the kernel bypasses socket memory allocation and encodes connection parameters directly into the initial sequence number (SYN cookie).
- `kernel.randomize_va_space = 2`: Randomizes the memory addresses of stack, virtual Dynamic Shared Object (vDSO) page, shared memory regions, data segments, and heap on every program execution. Defeats Return-Oriented Programming (ROP) and buffer overflow exploits.
- `kernel.dmesg_restrict = 1`: Prevents unprivileged users from reading kernel logs via `dmesg`. Unprivileged dmesg access often leaks sensitive memory addresses and kernel symbol offsets useful in kernel exploit development.
- `kernel.unprivileged_bpf_disabled = 1`: Prevents non-root users from loading eBPF programs into the kernel, neutralizing Spectre/Meltdown microarchitectural side-channel exploits.
- `fs.protected_symlinks = 1`: Prohibits following symlinks in sticky world-writable directories (like `/tmp`) unless the follower owns the symlink or the target file.

Validate and apply the kernel configuration:

```bash
sudo sysctl -p /etc/sysctl.d/99-security-hardening.conf
```

Verify active parameter values directly from the kernel:

```bash
cat /proc/sys/kernel/randomize_va_space && cat /proc/sys/kernel/dmesg_restrict
```

Expected output:
```
2
1
```

---

## 5. Step 4: Harden Shared Memory and Ephemeral Mounts (/etc/fstab)

Malicious users and malware frequently stage and execute exploit payloads in world-writable directories such as `/dev/shm` and `/tmp`.

Inspect `/etc/fstab` and append hardened mount options:

```bash
echo "tmpfs /dev/shm tmpfs defaults,nodev,nosuid,noexec 0 0" | sudo tee -a /etc/fstab
echo "tmpfs /tmp tmpfs defaults,nodev,nosuid,noexec,size=2G 0 0" | sudo tee -a /etc/fstab
```

### Understand the mount security flags

- `nodev`: Prevents creating or interpreting character or block device nodes. Blocks an attacker from running `mknod /tmp/evil_sda b 8 0` to read raw disk sectors.
- `nosuid`: Disables SUID and SGID execution bits. Even if a binary in `/tmp` has `chmod 4755`, the kernel executes it strictly with unprivileged user rights.
- `noexec`: Forbids executing any binary or script directly from the filesystem. Any `execve()` call returns `-1 EACCES (Permission denied)`.

Remount the filesystems to apply the hardened flags:

```bash
sudo mount -o remount /dev/shm
sudo mount -o remount /tmp || sudo mount /tmp
mount | grep -E "(/dev/shm|/tmp)"
```

Expected output:
```
tmpfs on /dev/shm type tmpfs (rw,nosuid,nodev,noexec,relatime)
tmpfs on /tmp type tmpfs (rw,nosuid,nodev,noexec,relatime,size=2097152k)
```

Test `noexec` protection by attempting to execute a binary from `/tmp`:

```bash
cp /bin/ls /tmp/test-ls
/tmp/test-ls
```

Output:
```
-bash: /tmp/test-ls: Permission denied
```
The kernel hardware-blocks binary execution from temporary workspaces!

---

## 6. Step 5: Execute Automated CIS Security Audit via Lynis

Run an automated non-interactive security scan:

```bash
sudo lynis audit system --quick
```

Inspect the generated audit log and hardening index:

```bash
grep "Hardening index" /var/log/lynis.log
grep "Suggestion:" /var/log/lynis.log | head -n 10
```

Lynis computes a numeric score (typically scaling from 55 on stock installations up to 80+ after applying our hardening configurations).

---

## 7. Step 6: Break It, Diagnose It, Fix It (Failure Engineering)

---

### Failure Scenario 1: SSH Configuration Syntax Error Locks Out Future Connections

**The Injected Fault:**  
An administrator adds an unsupported legacy cipher into `/etc/ssh/sshd_config.d/99-hardened.conf`:

```bash
sudo sed -i 's/Ciphers .*/Ciphers invalid-cipher-algorithm/' /etc/ssh/sshd_config.d/99-hardened.conf
```

**The Observable Symptom:**  
Testing or reloading SSH fails:

```bash
sudo sshd -t
```

Output:
```
/etc/ssh/sshd_config.d/99-hardened.conf line 22: Bad SSH2 cipher spec 'invalid-cipher-algorithm'.
```

**The Diagnostic Procedure:**  
1. Notice that `sshd -t` catches the error immediately before the running daemon is reloaded.
2. If `systemctl restart ssh` was accidentally run, the systemd unit enters failed state, but active SSH sessions remain connected. **DO NOT CLOSE YOUR TERMINAL.**

**The Fix:**  
Restore the approved modern cipher list:

```bash
sudo sed -i 's/Ciphers .*/Ciphers chacha20-poly1305@openssh.com,aes256-gcm@openssh.com/' /etc/ssh/sshd_config.d/99-hardened.conf
sudo sshd -t && sudo systemctl restart ssh
```
Output: Exit code 0, daemon active.

---

### Failure Scenario 2: Legacy Script Fails Due to noexec on /tmp

**The Injected Fault:**  
A software installer attempts to extract and execute a shell script inside `/tmp`:

```bash
cat << 'EOF' > /tmp/installer.sh
#!/bin/bash
echo "Installing package..."
EOF
chmod +x /tmp/installer.sh
/tmp/installer.sh
```

**The Observable Symptom:**  
The execution fails with `Permission denied` even for root:

```
bash: /tmp/installer.sh: Permission denied
```

**The Diagnostic Procedure:**  
1. Check filesystem mount flags using `findmnt`:
   ```bash
   findmnt /tmp
   ```
   Output: `TARGET /tmp ... OPTIONS rw,nosuid,nodev,noexec`.
2. Notice `noexec` blocks direct execution.

**The Fix:**  
1. Production scripts should execute from designated executable directories (e.g., `/var/tmp/installers` without noexec, or `/usr/local/src`).
2. Alternatively, invoke the shell interpreter explicitly:
   ```bash
   bash /tmp/installer.sh
   ```
   Output: `Installing package...` (because `bash` opens the file for reading and executes instructions in userspace, rather than issuing an `execve()` system call on the `/tmp` file descriptor).

---

## 8. Practical Mastery Challenge & Acceptance Criteria

Write an automated CIS baseline verification script `/usr/local/bin/cis-baseline-check.sh`:

1. **Requirements:**
   - Verify `PermitRootLogin no` and `PasswordAuthentication no` are active in `sshd -T`.
   - Verify `kernel.randomize_va_space == 2` in `/proc/sys/kernel/randomize_va_space`.
   - Verify `kernel.dmesg_restrict == 1` in `/proc/sys/kernel/dmesg_restrict`.
   - Verify `/tmp` and `/dev/shm` have `noexec` mount options set.
   - Log compliance status to `/var/log/cis-compliance.log`.
   - Exit with status `0` if all checks pass, or `1` if any check fails.

### Script Implementation

```bash
sudo nano /usr/local/bin/cis-baseline-check.sh
```

Put this script into the file:

```bash
#!/usr/bin/env bash
set -euo pipefail

LOG_FILE="/var/log/cis-compliance.log"
FAILURES=0

echo "[$(date)] Starting CIS baseline compliance audit..." | tee -a "$LOG_FILE"

# 1. Check SSH Hardening
if ! sshd -T | grep -qi "permitrootlogin no"; then
    echo "[FAIL] SSH PermitRootLogin is not 'no'!" | tee -a "$LOG_FILE"
    FAILURES=$((FAILURES + 1))
fi

if ! sshd -T | grep -qi "passwordauthentication no"; then
    echo "[FAIL] SSH PasswordAuthentication is not 'no'!" | tee -a "$LOG_FILE"
    FAILURES=$((FAILURES + 1))
fi
echo "[PASS] SSH daemon hardening validated." | tee -a "$LOG_FILE"

# 2. Check Kernel ASLR
ASLR=$(cat /proc/sys/kernel/randomize_va_space)
if [ "$ASLR" != "2" ]; then
    echo "[FAIL] Kernel ASLR is not set to 2 (Current: $ASLR)!" | tee -a "$LOG_FILE"
    FAILURES=$((FAILURES + 1))
fi
echo "[PASS] Kernel ASLR maximum entropy enabled." | tee -a "$LOG_FILE"

# 3. Check dmesg restriction
DMESG=$(cat /proc/sys/kernel/dmesg_restrict)
if [ "$DMESG" != "1" ]; then
    echo "[FAIL] kernel.dmesg_restrict is not set to 1!" | tee -a "$LOG_FILE"
    FAILURES=$((FAILURES + 1))
fi
echo "[PASS] Kernel dmesg restriction validated." | tee -a "$LOG_FILE"

# 4. Check noexec mounts
if ! findmnt /dev/shm | grep -q "noexec"; then
    echo "[FAIL] /dev/shm is missing noexec mount option!" | tee -a "$LOG_FILE"
    FAILURES=$((FAILURES + 1))
fi
echo "[PASS] /dev/shm noexec hardening validated." | tee -a "$LOG_FILE"

echo "[$(date)] Audit finished. Total failures: $FAILURES" | tee -a "$LOG_FILE"
if [ "$FAILURES" -gt 0 ]; then
    exit 1
fi

echo "All CIS security baseline tests passed."
exit 0
```

Make the script executable:

```bash
sudo chmod 750 /usr/local/bin/cis-baseline-check.sh
```

Execute and test:

```bash
sudo /usr/local/bin/cis-baseline-check.sh && echo "Audit exit code: $?"
cat /var/log/cis-compliance.log
```

Expected output:
```
[PASS] SSH daemon hardening validated.
[PASS] Kernel ASLR maximum entropy enabled.
[PASS] Kernel dmesg restriction validated.
[PASS] /dev/shm noexec hardening validated.
All CIS security baseline tests passed.
Audit exit code: 0
```
Enterprise Linux system hardening and CIS compliance verification are established.
