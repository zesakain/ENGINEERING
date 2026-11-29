# B3: Permissions, Capabilities, Identity, and Privilege Escalation

> **Module Status:** `Drafting` | **Domain:** B — Linux Fundamentals and Kernel Internals | **Prerequisites:** B1, B2

---

## 1. Introduction and Problem Definition

A multi-user operating system must answer two fundamental security questions on every operation: **Who is the actor?** (Identity & Authentication) and **What is that actor allowed to do?** (Authorization & Privilege). Classical Unix answered this with a coarse binary model: either a process was an unprivileged user (`UID != 0`) or omnipotent `root` (`UID == 0`), and file access was restricted to a single owner, a single group, and everyone else (`rwxrwxrwx`).

In modern production infrastructure, that coarse model breaks down:
1. A web server needing to bind TCP port 80/443 (`< 1024`) should **not** require full `root` privileges to read `/etc/shadow` or load kernel modules.
2. A shared project directory often requires granular access for three different teams without creating combinatorial Unix groups.
3. Authentication and identity resolution must work seamlessly across local `/etc/passwd`, enterprise LDAP/Active Directory, Kerberos, and MFA without recompiling `sshd` or `login`.

Linux solves these problems through a layered stack:
- **Discretionary Access Control (DAC):** Traditional `rwx` mode bits, `umask`, `SUID`/`SGID`/sticky bits, and **POSIX ACLs** (`getfacl`/`setfacl`).
- **Linux Capabilities:** Splitting `root` omnipotence into ~41 fine-grained kernel privileges (`CAP_NET_BIND_SERVICE`, `CAP_NET_ADMIN`, etc.).
- **NSS & PAM & SSSD:** Pluggable name resolution (`/etc/nsswitch.conf`), pluggable authentication (`/etc/pam.d/*`), and enterprise identity caching (`sssd`).
- **Controlled Privilege Delegation:** `sudo` (`/etc/sudoers`) with policy auditing and syntax-checked editing (`visudo`).

---

## 2. History and Terminology

### Historical Evolution

1. **1970s (Unix DAC & SUID):** Ken Thompson patented the `setuid` bit (1973/1979) so unprivileged users could run `passwd` to update `/etc/passwd` safely.
2. **1995 (PAM — Pluggable Authentication Modules):** Sun Microsystems introduced PAM for Solaris; Linux adopted `Linux-PAM`, decoupling applications (`sshd`, `sudo`, `login`) from authentication mechanisms.
3. **1997–1999 (POSIX.1e Draft & Linux Capabilities):** Although POSIX.1e was withdrawn before formal ratification, Linux implemented both **POSIX ACLs** (`ext2`/`ext3`/`ext4`/`xfs`) and **POSIX Capabilities** (kernel 2.2+, refined with file capabilities in 2.6.24).
4. **2009 (SSSD — System Security Services Daemon):** Red Hat introduced SSSD to replace fragile `nss_ldap`/`pam_ldap` setups with an offline-capable, Kerberos/LDAP/AD caching daemon.

### Canonical Vocabulary

| Term | Definition |
| :--- | :--- |
| **UID / EUID / SUID** | *Real UID* (who started the process), *Effective UID* (used by kernel for permission checks), *Saved Set-UID* (allows dropping/re-acquiring privilege). |
| **GID / Supplementary Groups** | Primary group (`GID` in `/etc/passwd`) plus up to 65,536 supplementary groups (`/etc/group`) checked during DAC evaluation. |
| **DAC** | *Discretionary Access Control* — access policy controlled by the resource owner (mode bits, POSIX ACLs). |
| **`umask`** | Per-process bitmask (e.g., `0022`) *subtracted* (bitwise `AND ~umask`) from default creation modes (`0666` files, `0777` dirs). |
| **POSIX ACL** | *Access Control List* stored in inode extended attributes (`system.posix_acl_access`), granting per-user and per-group `rwx` beyond the 3 classic classes. |
| **Capability** | A distinct kernel privilege bit (e.g., `CAP_NET_BIND_SERVICE`) tracked across five per-thread sets: Permitted, Effective, Inheritable, Bounding, Ambient. |
| **NSS** | *Name Service Switch* (`/etc/nsswitch.conf`) — `glibc` dispatcher routing `getpwnam()`, `getgrnam()`, and `getaddrinfo()` to `files`, `systemd`, `sss`, or `dns`. |
| **PAM** | *Pluggable Authentication Modules* — modular shared-library framework handling auth, account, password, and session management. |

---

## 3. Fundamentals

### 3.1 Unix Permissions, Octal Modes, and Special Bits

Each file/directory has a 12-bit permission mode (4 octal digits):

| Octal | Binary | Special Bit | Effect on Regular File | Effect on Directory |
| :--- | :--- | :--- | :--- | :--- |
| **`4000`** | `100` | **SUID** (`u+s`) | Process executes with **EUID = file owner** (ignored on interpreted `#!` scripts by Linux kernel!). | No standard effect on Linux. |
| **`2000`** | `010` | **SGID** (`g+s`) | Process executes with **EGID = file group**. | Newly created files/subdirs **inherit the directory's group** (and subdirs inherit SGID). |
| **`1000`** | `001` | **Sticky** (`+t`) | Legacy (ignored on modern Linux). | Only file owner, dir owner, or `root` can **unlink/rename** files inside (e.g., `/tmp` `1777`). |

- **Evaluation Order (Kernel `inode_permission()`):**
  1. If `EUID == 0` (or `CAP_DAC_OVERRIDE`), grant access (except execute requires at least one `x` bit).
  2. If `EUID == file.uid`, check **Owner** (`u`) bits **only** (even if `000` while group/other have `rwx`!).
  3. Else if `EGID` or any supplementary GID matches `file.gid` (or any ACL `user`/`group` entry), check **Group** (`g`) / ACL bits.
  4. Else check **Other** (`o`) bits.

### 3.2 POSIX ACLs (`getfacl` / `setfacl`)
When an extended ACL is present (`ls -l` shows a `+` suffix, e.g., `-rw-rwxr--+`), the classic **group** permission bits (`rwx` in `ls -l`) represent the **ACL `mask`**, which acts as an upper-bound ceiling on all named users, named groups, and owning group entries.

### 3.3 Linux Capabilities
Key capabilities every systems engineer must know:
- **`CAP_NET_BIND_SERVICE` (10):** Bind TCP/UDP ports `< 1024` (e.g., `nginx`, `haproxy`, `node_exporter`).
- **`CAP_NET_ADMIN` (12):** Configure interfaces, routing tables, `iptables`/`nftables`, network namespaces.
- **`CAP_NET_RAW` (13):** Open `SOCK_RAW` / `SOCK_PACKET` sockets (used by `ping`, `tcpdump`).
- **`CAP_SYS_ADMIN` (21):** Broad administrative privilege (mount, namespaces, `bpf`, `quotactl` — effectively near-root).
- **`CAP_DAC_OVERRIDE` / `CAP_DAC_READ_SEARCH`:** Bypass file `rwx` checks (used by backup agents).

---

## 4. Architecture

```mermaid
flowchart LR
    APP["Application (sshd / sudo / login)"] -->|"NSS calls: getpwnam()"| GLIBC["glibc NSS Dispatcher (/etc/nsswitch.conf)"]
    GLIBC -->|"files"| PASSWD["/etc/passwd, /etc/group"]
    GLIBC -->|"sss"| SSSD["sssd_nss (UNIX socket)"]
    SSSD -->|"Cached / Online"| AD["LDAP / FreeIPA / Active Directory"]

    APP -->|"PAM calls: pam_authenticate()"| LIBPAM["libpam (/etc/pam.d/sshd)"]
    LIBPAM -->|"pam_unix.so"| SHADOW["/etc/shadow"]
    LIBPAM -->|"pam_sss.so"| SSSD_PAM["sssd_pam"]
    LIBPAM -->|"pam_limits.so"| LIMITS["/etc/security/limits.conf"]
```

---

## 5. Internal Mechanisms

### 5.1 PAM Stacks & Control Flags
PAM evaluates four independent management groups (module types):
1. **`auth`**: Verifies identity (password, key, TOTP) and sets credentials.
2. **`account`**: Checks non-authentication policy (account expiration, time-of-day, group membership).
3. **`password`**: Updates authentication tokens (`passwd`).
4. **`session`**: Sets up/tears down environment (`pam_limits.so`, `pam_mkhomedir.so`, `pam_systemd.so`).

Control flags determine stack flow:
- **`required`**: Must succeed; if it fails, **continue** evaluating remaining modules in the stack before returning failure (prevents revealing which check failed).
- **`requisite`**: Must succeed; if it fails, **abort immediately** and return failure.
- **`sufficient`**: If it succeeds (and no prior `required` failed), **immediately succeed** the stack; if it fails, ignore and continue.
- **`optional`**: Failure ignored unless it is the only module in the stack.

### 5.2 `sudo` Execution Flow
1. User runs `sudo <cmd>`. `/usr/bin/sudo` has mode `4755` (SUID `root`).
2. Kernel sets `EUID=0` upon `execve("/usr/bin/sudo")`.
3. `sudo` authenticates the invoking user via PAM (`/etc/pam.d/sudo`), unless `NOPASSWD:` applies.
4. `sudo` parses `/etc/sudoers` and `/etc/sudoers.d/*`, checks host/user/command/runas rules.
5. `sudo` sanitizes environment variables (`env_reset`), logs the event to `journald`/`/var/log/auth.log` (or `/var/log/secure`), calls `setresuid()`/`setresgid()` to the target user (default `root`), and `execve()`s `<cmd>`.

---

## 6. Dependencies

1. **Filesystem `acl` & `xattr` support:** `ext4` and `xfs` enable POSIX ACLs and `security.capability` extended attributes by default.
2. **Packages:** `acl` (`getfacl`, `setfacl`), `libcap2-bin` (Debian) / `libcap` (RHEL) (`getcap`, `setcap`), `sudo`, `libpam-runtime` / `pam`, `sssd` (for enterprise identity).
3. **Time Synchronization (`chrony`):** Mandatory if SSSD integrates with Kerberos/AD (5-minute max clock skew).

---

## 7. Command-Line Interface

### 7.1 `getfacl` (and `setfacl` / `getcap` / `setcap` context)

1. **Binary identity**: `/usr/bin/getfacl` (and `/usr/bin/setfacl`); package `acl`. (Capability tools: `/usr/sbin/getcap`, `/usr/sbin/setcap` from `libcap2-bin` / `libcap`).
2. **Purpose & problem solved**: Inspects (and `setfacl` modifies) POSIX Access Control Lists and default directory ACLs stored in inode extended attributes.
3. **Syntax grammar**: `getfacl [-aceEsRLPtpndvh] file ...`
4. **Options & modifiers**:
   - `-p` / `--absolute-names`: Do not strip leading `/`.
   - `-R`: Recursive traversal.
   - `-n`: Print numeric UIDs/GIDs.
   - `-c`: Omit the `# file:` / `# owner:` header comments.
   - Companion `setfacl`: `-m u:alice:rwX` (modify), `-x u:alice` (remove entry), `-b` (remove all extended ACLs), `-d` (set default ACL on directory for inheritance).
5. **Input**: File/directory paths (or `-` to read paths from `stdin`).
6. **Output**: Human-readable ACL stanza (`user::`, `user:alice:`, `group::`, `mask::`, `other::`) to `stdout`.
7. **Side effects**: `getfacl` is read-only; `setfacl` mutates inode `system.posix_acl_access` / `system.posix_acl_default` xattrs.
8. **Permissions**: `getfacl` requires `x` on parent directories; `setfacl` requires file ownership or `CAP_FOWNER`.
9. **Exit status**: `0` on success; `1` on error.
10. **Verification**: `ls -l <file>` shows `+` after mode bits; `getfacl <file>` shows exact effective permissions (`#effective:...`).
11. **Error diagnosis**: `Operation not supported` -> filesystem mounted with `noacl`. Effective permissions lower than expected -> `mask::` entry is restricting named users/groups (`setfacl -m m::rwx`).
12. **Discovery**: `man 1 getfacl`, `man 1 setfacl`, `man 5 acl`, `man 8 getcap`, `man 8 setcap`.
13. **Distribution/version notes**: On RHEL 8/9, `setcap`/`getcap` are in `/usr/sbin/` (not always in non-root `$PATH` on older setups); on Debian 12+, `/usr/sbin` is also outside default user `$PATH`.

### 7.2 `visudo` (Safely Edit `/etc/sudoers`)

1. **Binary identity**: `/usr/sbin/visudo`; package `sudo`.
2. **Purpose & problem solved**: Acquires an exclusive lock on `/etc/sudoers` (or `-f /etc/sudoers.d/file`), launches `$EDITOR`, and **validates syntax before committing**, preventing a typo from locking all administrators out of `sudo`.
3. **Syntax grammar**: `visudo [-c] [-f sudoers] [-q] [-s] [-V]`
4. **Options & modifiers**:
   - `-c`: Check-only mode (validate existing `/etc/sudoers` and `#includedir /etc/sudoers.d` without editing).
   - `-f <file>`: Edit or check a specific drop-in file (e.g., `visudo -f /etc/sudoers.d/appops`).
   - `-s`: Strict mode (treats aliases used before definition as errors).
5. **Input**: Interactive editor buffer (`VISUAL` / `EDITOR` env var; defaults to `nano` on Debian, `vi` on RHEL).
6. **Output**: Syntax error line numbers and `What now? (e)dit, e(x)it without saving, (Q)uit and save` prompt on failure; `parsed OK` with `-c`.
7. **Side effects**: Atomically replaces target file via temp file (`sudoers.tmp`) upon valid save.
8. **Permissions**: Requires `root` (`EUID == 0`) to write `/etc/sudoers` (`0440`).
9. **Exit status**: `0` on valid save/check; `1` on lock contention, permission error, or syntax failure with `-c`.
10. **Verification**: `sudo visudo -c` and `sudo -l -U <username>` (lists effective privileges for a user).
11. **Error diagnosis**: `visudo: /etc/sudoers busy, try again later` -> another admin is editing; `>>> /etc/sudoers.d/foo: syntax error near line 3 <<<`.
12. **Discovery**: `man 8 visudo`, `man 5 sudoers`.
13. **Distribution/version notes**: Debian configures `/etc/sudoers` with `%sudo ALL=(ALL:ALL) ALL` and `editor=nano` via `update-alternatives`; RHEL configures `%wheel ALL=(ALL) ALL` and `vi`.

---

## 8. Configuration Language

### 8.1 PAM (`/etc/pam.d/*`)
- **Purpose & parser:** Read dynamically by `libpam` whenever a PAM-aware service authenticates a user.
- **Lexical & syntactic structure:** 4 whitespace-separated fields per line (`#` comments):
  `<module_type> <control_flag> <module_path> [module_arguments]`
- **Scope & inheritance:** Per-service files (`/etc/pam.d/sshd`, `/etc/pam.d/sudo`) include shared stacks via `include` or `substack`:
  - Debian/Ubuntu: `@include common-auth`, `@include common-account`, `@include common-session` (managed by `pam-auth-update`).
  - RHEL-family: `auth include system-auth` / `password-auth` (managed by `authselect`).
- **Validation:** No standalone offline linter; test cautiously while keeping an active root shell open, or inspect with `pamtester` if installed.
- **Error behavior:** **Fail-closed** — a missing module or syntax error denies authentication (`PAM_ABORT` / `PAM_AUTH_ERR`) and logs to `/var/log/auth.log` (Debian) or `/var/log/secure` (RHEL).

### 8.2 NSS (`/etc/nsswitch.conf`)
- **Purpose & parser:** Read by `glibc` on first name-service lookup per process.
- **Lexical & syntactic structure:** `<database>: <source1> [<action>] <source2> ...`
  Example: `passwd: files systemd sss`
  `hosts: files dns`
- **Data types & primitives:** Databases (`passwd`, `group`, `shadow`, `hosts`, `services`), sources (`files`, `sss`, `systemd`, `dns`, `myhostname`), status reactions (`[NOTFOUND=return]`, `[SUCCESS=return]`).
- **Validation:** `getent passwd <user>` and `getent hosts <host>` prove NSS resolution end-to-end.
- **Error behavior:** Unknown sources are skipped; unreachable `sss` falls through to next source if configured, or delays until timeout.

### 8.3 Sudoers (`/etc/sudoers` and `/etc/sudoers.d/*`)
- **Purpose & parser:** Parsed by `sudo` on every invocation.
- **Lexical & syntactic structure:**
  - `Defaults` directives (`Defaults env_reset`, `Defaults logfile="/var/log/sudo.log"`).
  - Aliases (`User_Alias`, `Runas_Alias`, `Host_Alias`, `Cmnd_Alias` — ALL CAPS).
  - User specification rule: `<who> <where>=(<as_whom>:<as_group>) [NOPASSWD:] <what_commands>`
  - Drop-ins: `@includedir /etc/sudoers.d` (modern syntax; `#includedir` is not a comment—it's a directive!). Files with `.` or `~` in the name are ignored by `@includedir`.
- **Scope & precedence:** **Last match wins** — if a user matches multiple rules, the last matching rule overrides earlier `NOPASSWD:` / command entries.
- **Validation:** `visudo -c` (mandatory!).
- **Error behavior:** **Fail-closed** — a syntax error in `/etc/sudoers` causes `sudo` to refuse all privilege escalations immediately.

---

## 9. Installation and Implementation

```bash
# 1. Grant a non-root binary capability to bind port 80/443 without SUID root
sudo setcap 'cap_net_bind_service=+ep' /opt/sea-tools/bin/webprobe
getcap /opt/sea-tools/bin/webprobe

# 2. Configure shared team directory with SGID + default POSIX ACL
sudo groupadd -f webops
sudo mkdir -p /srv/web-config
sudo chown root:webops /srv/web-config
sudo chmod 2770 /srv/web-config
sudo setfacl -d -m g:webops:rwX /srv/web-config

# 3. Delegate least-privilege sudo rule via drop-in
sudo tee /etc/sudoers.d/webops >/dev/null <<'EOF'
%webops ALL=(root) NOPASSWD: /usr/bin/systemctl reload nginx, /usr/sbin/nginx -t
EOF
sudo chmod 0440 /etc/sudoers.d/webops
sudo visudo -c -f /etc/sudoers.d/webops
```

**Distribution Differences:**
- **Debian/Ubuntu:** Logs auth/sudo events to `/var/log/auth.log` (if `rsyslog` installed) and `journald`; admin group is `sudo`.
- **RHEL/Rocky/AlmaLinux:** Logs auth/sudo events to `/var/log/secure` and `journald`; admin group is `wheel`.

---

## 10. Verification and Validation

```bash
# 1. Verify file capabilities
getcap /opt/sea-tools/bin/webprobe
# Expected: /opt/sea-tools/bin/webprobe cap_net_bind_service=ep

# 2. Verify POSIX ACLs and default inheritance
getfacl /srv/web-config

# 3. Verify NSS resolution
getent passwd root
getent group webops

# 4. Verify sudoers syntax and effective user privileges
sudo visudo -c
sudo -l -U alice
```

---

## 11. Troubleshooting

### 10-Step Diagnostic Workflow
1. Identify whether the denial is **VFS DAC/ACL**, **Capability**, **PAM auth/account**, **NSS lookup**, or **sudo policy**.
2. Check effective identity of the caller: `id` (UID, GID, supplementary groups).
3. Inspect full path permissions from `/` down to the target: `namei -l /path/to/file`.
4. Check for `+` (POSIX ACL) or `@` (xattr) in `ls -l`, and run `getfacl <file>` to inspect `mask::`.
5. Check capabilities on binary and running process: `getcap <bin>` and `grep Cap /proc/<PID>/status` (decode with `capsh --decode=<hex>`).
6. Test NSS resolution directly: `getent passwd <user>` and `getent group <group>`.
7. Inspect PAM and sudo logs: `journalctl -u sshd -u sudo -n 50` or `/var/log/auth.log` (`/var/log/secure`).
8. Validate `/etc/sudoers`: `sudo visudo -c` and `sudo -l`.
9. Check filesystem mount flags (`nosuid`, `noexec`, `noacl`): `findmnt -T <path>`.
10. Check SSSD status if enterprise auth is used: `sssctl domain-status <domain>` and `sssctl user-checks <user>`.

### Common Failure Modes

| Failure Mode | Root Cause | Fix |
| :--- | :--- | :--- |
| **`setfacl` granted `rw-`, but user still gets `Permission denied`** | ACL `mask::` is `r--` (often reset by a subsequent `chmod`). | `setfacl -m m::rwx <file>` or avoid `chmod` on ACL-managed files. |
| **SUID script (`chmod 4755 script.sh`) runs as caller, not root** | Linux kernel intentionally ignores SUID/SGID on `#!` interpreted scripts to prevent race conditions. | Use `sudo` with explicit command path or a compiled wrapper. |
| **`cap_net_bind_service` fails on `systemd` service** | `NoNewPrivileges=yes` or `CapabilityBoundingSet=` in unit file drops capabilities, or `nosuid` mount. | Inspect unit with `systemctl show <unit> -p CapabilityBoundingSet` and use `AmbientCapabilities=CAP_NET_BIND_SERVICE`. |
| **User added to `sudo`/`wheel` group still cannot `sudo`** | User hasn't started a new login session (`id` doesn't show the new group yet). | Re-login or run `newgrp <group>` (for primary group). |

---

## 12. Security

- **Principle of Least Privilege:** Prefer `CAP_NET_BIND_SERVICE` (or systemd `AmbientCapabilities=`) over SUID `root`. Never grant `sudo` access to editors (`vim`, `less`, `nano`), interpreters (`python`, `bash`), or `tar`/`find` without `NOEXEC:`—they allow trivial shell escapes (`!bash`).
- **Always Use Full Paths & Argument Pinning in `sudoers`:** Writing `/usr/bin/systemctl reload nginx` prevents a user from running `systemctl edit` or `systemctl start` on arbitrary services.
- **PAM Safety:** Never edit `/etc/pam.d/system-auth` or `common-auth` without keeping an active `root` SSH/console session open to revert mistakes.
- **Wildcard Risks in `sudoers`:** `/bin/cat /var/log/*` allows `cat /var/log/messages /etc/shadow`! Avoid `*` in `sudoers` command arguments.

---

## 13. Advanced Engineering

- **SSSD Architecture:** SSSD (`sssd_be` backend + `sssd_nss` + `sssd_pam` + `sssd_ssh` responders) maintains an LDB local cache (`/var/lib/sss/db/`), allowing logins and `sudo` rules to continue functioning even when Active Directory / FreeIPA servers are temporarily unreachable.
- **Ambient Capabilities (`CAP_AMBIENT`):** File capabilities (`setcap`) are wiped across `execve()` for non-root users unless the capability is in the **Inheritable** + **Ambient** sets. `systemd` `AmbientCapabilities=` solves this cleanly without touching filesystem xattrs.

---

## 14. Practical Laboratories

### Lab B3.1: POSIX ACLs, Capabilities, and Sudoers Fault Injection

1. **Learning objective:** Configure SGID + POSIX ACL inheritance, apply `CAP_NET_BIND_SERVICE` to a binary, and diagnose ACL mask and `sudoers` faults.
2. **Required knowledge:** Sections 3, 5, 7, 8, and 11.
3. **Required environment:** Linux VM/container with `acl`, `libcap2-bin`/`libcap`, `sudo`, `python3`.
4. **System topology:** Single-host local userspace + kernel DAC/Capabilities.
5. **Naming plan:** `/tmp/sea-lab-b3/` and test user `sea_op` (or current user + test group).
6. **Initial conditions:** Root/sudo access available.
7. **Tasks:**
   - **Task A (POSIX ACL & Mask):** Create `/tmp/sea-lab-b3/shared/doc.txt`, grant `nobody` `rw-` via `setfacl -m u:nobody:rw`, then run `chmod g-w doc.txt` and inspect `getfacl doc.txt`.
   - **Task B (Capabilities):** Copy `/usr/bin/python3` (or `/usr/bin/nc` / `socat`) to `/tmp/sea-lab-b3/pycap` (note: only if not symlink; use `cp -L`), test binding port `88` as unprivileged user (fails), then apply `sudo setcap 'cap_net_bind_service=+ep' /tmp/sea-lab-b3/pycap` and re-test.
   - **Task C (Sudoers drop-in):** Create `/etc/sudoers.d/sea_test` with `visudo -f` and verify with `visudo -c`.
8. **Expected behavior:** `chmod g-w` lowers the ACL `mask::` to `r--`, causing `getfacl` to display `#effective:r--` for `nobody`. `pycap` binds port `88` after `setcap`.
9. **Verification commands & expected outputs:**
   - `getfacl /tmp/sea-lab-b3/shared/doc.txt` -> shows `mask::r--` and `user:nobody:rw- #effective:r--`.
   - `getcap /tmp/sea-lab-b3/pycap` -> `cap_net_bind_service=ep`.
10. **Failure scenarios (Fault Injection):**
    - Fault 1: Write an invalid line (`broken syntax here`) into `/etc/sudoers.d/sea_bad` (directly via `tee`, bypassing `visudo`), run `sudo -l` -> observe `sudo` failing closed! Fix immediately with `rm` from your open root shell or `pkexec`.
    - Fault 2: Mount `/tmp/sea-lab-b3/nosuid_mnt` with `mount -t tmpfs -o nosuid tmpfs ...`, copy `pycap` into it, and observe `cap_net_bind_service` being ignored.
11. **Systematic troubleshooting guide:** Inspect `getfacl`, `getcap`, `findmnt -T`, and `visudo -c` in sequence.
12. **Cleanup and recovery:** `sudo rm -f /etc/sudoers.d/sea_test /etc/sudoers.d/sea_bad`, `sudo umount /tmp/sea-lab-b3/nosuid_mnt 2>/dev/null || true`, `rm -rf /tmp/sea-lab-b3`.
13. **Further experiments:** Inspect `/proc/$$/status` `CapEff` / `CapBnd` and decode with `capsh --decode=`.

---

## 15. Assessment

| Level | Competency Question / Task | Expected Answer / Verification Criteria |
| :--- | :--- | :--- |
| **Level 1 (Recall)** | What octal mode represents `rwxr-x---` with the SGID bit set? | `2750` |
| **Level 2 (Comprehension)** | Explain the difference between PAM's `required` and `requisite` control flags. | Both must succeed; `required` continues evaluating the rest of the stack before failing, whereas `requisite` aborts immediately upon failure. |
| **Level 3 (Application)** | Grant `nginx` binary the ability to bind ports `< 1024` without running as root, and verify it. | `sudo setcap 'cap_net_bind_service=+ep' /usr/sbin/nginx && getcap /usr/sbin/nginx` |
| **Level 4 (Analysis)** | A user is listed in `getfacl data.csv` with `user:bob:rw-`, yet Bob gets `Permission denied` when writing. `ls -l` shows `-rw-r--r--+`. Why? | The ACL `mask::` is `r--` (likely lowered by `chmod`), capping Bob's effective permission at `r--`. Fix with `setfacl -m m::rw data.csv`. |
| **Level 5 (Synthesis)** | Design an identity and privilege architecture for 200 Linux servers joined to Active Directory, requiring offline login caching, zero shared `root` passwords, and least-privilege `sudo` for DBAs. | Use `SSSD` (`nsswitch.conf`: `files sss`, PAM: `pam_sss.so`) for AD/Kerberos caching; disable root SSH login; map AD group `%db_admins` in `/etc/sudoers.d/dba` using `visudo -c` with exact binary paths and `NOEXEC:`. |

---

## 16. References

1. **Linux `man-pages`**: `credentials(7)`, `capabilities(7)`, `acl(5)`, `getfacl(1)`, `setfacl(1)`, `getcap(8)`, `setcap(8)`, `nsswitch.conf(5)`, `pam(8)`, `pam.conf(5)`, `sudoers(5)`, `visudo(8)`, `sssd(8)`
2. **Linux-PAM System Administrators' Guide**: http://www.linux-pam.org/Linux-PAM-html/Linux-PAM_SAG.html
3. **Sudo Project Documentation**: https://www.sudo.ws/docs/man/sudoers.man/
4. **SSSD Upstream Documentation**: https://sssd.io/docs/
