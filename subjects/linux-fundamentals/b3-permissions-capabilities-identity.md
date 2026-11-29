# B3: Permissions, Capabilities, Identity, and Privilege Escalation

> **Module Status:** `Published` | **Domain:** B — Linux Fundamentals and Kernel Internals | **Prerequisites:** B1, B2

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

## 2. History and Evolution

### The Evolution of Privilege and Identity
1. **1970s (Unix DAC & SUID):** Ken Thompson patented the `setuid` bit (1973/1979) so unprivileged users could run `passwd` to update `/etc/passwd` safely without granting general administrative shell access.
2. **1995 (PAM — Pluggable Authentication Modules):** Sun Microsystems introduced PAM for Solaris; Linux adopted `Linux-PAM`, decoupling applications (`sshd`, `sudo`, `login`) from authentication mechanisms and password policies.
3. **1997–1999 (POSIX.1e Draft & Linux Capabilities):** Although POSIX.1e was withdrawn before formal ratification, Linux implemented both **POSIX ACLs** (`ext2`/`ext3`/`ext4`/`xfs`) and **POSIX Capabilities** (kernel 2.2+, refined with file capabilities in 2.6.24), enabling privilege separation without God-mode SUID binaries.
4. **2009 (SSSD — System Security Services Daemon):** Red Hat introduced SSSD to replace fragile `nss_ldap`/`pam_ldap` setups with an offline-capable, Kerberos/LDAP/AD caching daemon.

### The Mechanics of Access Control and Identity
Rather than viewing permissions as an abstract table, observe how the Linux kernel determines trust at every execution boundary:
- **Process Credentials (`UID`, `EUID`, `SUID`)**: The kernel tracks three user IDs for every task: the Real UID (who initiated the process), the Effective UID (the identity checked by the kernel during syscall permission checks), and the Saved Set-UID (allowing privileged programs to temporarily drop and regain privileges).
- **Group Hierarchy (`GID` & Supplementary Groups)**: A process holds a primary group ID plus up to 65,536 supplementary groups, all evaluated during Discretionary Access Control (`DAC`).
- **Creation Masks (`umask`)**: A per-process bitmask subtracted via bitwise `AND ~umask` from default creation permissions (`0666` for files, `0777` for directories).
- **POSIX Access Control Lists (`POSIX ACL`)**: Extended attributes (`system.posix_acl_access`) extending file permissions beyond the classical user-group-other triad to specific named users and groups.
- **Kernel Capabilities**: Discrete privilege flags (such as `CAP_NET_BIND_SERVICE` or `CAP_SYS_ADMIN`) tracked across five thread sets (Permitted, Effective, Inheritable, Bounding, Ambient), allowing programs to perform privileged tasks without full `root` status.
- **Name Service Switch (`NSS`)**: The system-wide dispatcher configured in `/etc/nsswitch.conf` determining whether identity lookups (`getpwnam`) query local `/etc/passwd`, LDAP/AD via `sssd`, or `systemd`.
- **Pluggable Authentication Modules (`PAM`)**: The modular framework intercepting authentication and session lifecycle checks across `/etc/pam.d/`.

---

## 3. Fundamentals

### 3.1 Unix Permissions, `umask`, Special Bits, and Kernel Evaluation

Each file/directory has a 12-bit permission mode (4 octal digits):

| Octal | Binary | Special Bit | Effect on Regular File | Effect on Directory |
| :--- | :--- | :--- | :--- | :--- |
| **`4000`** | `100` | **SUID** (`u+s`) | Process executes with **EUID = file owner** (ignored on interpreted `#!` scripts by Linux kernel!). | No standard effect on Linux. |
| **`2000`** | `010` | **SGID** (`g+s`) | Process executes with **EGID = file group**. | Newly created files/subdirs **inherit the directory's group** (and subdirs inherit SGID). |
| **`1000`** | `001` | **Sticky** (`+t`) | Legacy (ignored on modern Linux). | Only file owner, dir owner, or `root` can **unlink/rename** files inside (e.g., `/tmp` `1777`). |

- **`umask` Calculation:** A process creating a file requests `0666` (or `0777` for directories), and the kernel computes `requested_mode & ~umask`. With `umask 0022`: `0666 & ~0022 = 0644` (`rw-r--r--`). Note that `umask` never *adds* bits (`0666` never becomes executable without explicit `chmod +x`).
- **Evaluation Order (Kernel `inode_permission()`):**
  1. If `EUID == 0` (or `CAP_DAC_OVERRIDE`), grant access (except execute requires at least one `x` bit).
  2. If `EUID == file.uid`, check **Owner** (`u`) bits **only** and **stop**—even if owner is `000` while group/other have `rwx`!
  3. Else if `EGID` or any supplementary GID matches `file.gid` (or any ACL `user`/`group` entry), check **Group** (`g`) / ACL bits.
  4. Else check **Other** (`o`) bits.

### 3.2 POSIX ACLs vs. Supplementary Groups vs. Capabilities (Trade-offs)

| Mechanism | Problem Solved | Engineering Trade-offs |
| :--- | :--- | :--- |
| **Supplementary Unix Groups** | Share directories across a team without `other` (`o+rwx`). | **Pros:** Zero xattr overhead, portable across all POSIX tools/backups. **Cons:** Group membership changes require re-login; creating combinatorial groups (`teamA_ro`, `teamA_rw`) scales poorly. |
| **POSIX ACLs (`setfacl`)** | Grant per-user or multi-group `rwx` on specific files/dirs with default inheritance (`-d`). | **Pros:** Fine-grained without new `/etc/group` entries. **Cons:** `chmod` mutates the ACL `mask::` (silently capping ACL users!); `tar`/`rsync` require `--acls` flag or ACLs are lost on restore. |
| **Linux Capabilities (`setcap`)** | Grant a binary one kernel privilege (e.g., bind port 80) without full SUID `root`. | **Pros:** Dramatically smaller blast radius than `UID 0`. **Cons:** Stored in `security.capability` xattr (lost on `cp` without `-a` or `nosuid` mounts); `CAP_SYS_ADMIN` is nearly equivalent to `root`. |

**The ACL `mask::` Mechanism:** When an extended ACL is present (`ls -l` shows `+`, e.g., `-rw-rwxr--+`), the classic **group** permission bits in `ls -l` actually display the **ACL `mask::`**. The `mask::` acts as an upper-bound ceiling on all named users, named groups, and owning group entries.

### 3.3 Linux Capabilities

Key capabilities every systems engineer must know:
- **`CAP_NET_BIND_SERVICE` (10):** Bind TCP/UDP ports `< 1024` (e.g., `nginx`, `haproxy`).
- **`CAP_NET_ADMIN` (12):** Configure interfaces, routing tables, `nftables`, network namespaces.
- **`CAP_NET_RAW` (13):** Open `SOCK_RAW` / `SOCK_PACKET` sockets (`ping`, `tcpdump`).
- **`CAP_SYS_ADMIN` (21):** Broad administrative privilege (mount, namespaces, `bpf`, `quotactl`—avoid unless strictly necessary).
- **`CAP_DAC_OVERRIDE` / `CAP_DAC_READ_SEARCH`:** Bypass file `rwx` checks (backup agents).

**Five Per-Thread Sets:** Each thread tracks **Permitted** (`CapPrm`, ceiling of capabilities it can activate), **Effective** (`CapEff`, currently active for kernel checks), **Inheritable** (`CapInh`, preserved across `execve`), **Bounding** (`CapBnd`, hard cap on what can ever be gained), and **Ambient** (`CapAmb`, capabilities automatically inherited by unprivileged non-SUID `execve` children).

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

### 7.0 13-Dimension Quick-Reference Summary

| Dimension | `getfacl` / `setfacl` | `getcap` / `setcap` | `visudo` |
| :--- | :--- | :--- | :--- |
| **1. Binary Identity** | `/usr/bin/getfacl`, `/usr/bin/setfacl`; pkg `acl` | `/usr/sbin/getcap`, `/usr/sbin/setcap`; `libcap2-bin`/`libcap` | `/usr/sbin/visudo`; pkg `sudo` |
| **2. Purpose** | Inspect/modify POSIX ACLs & default dir ACLs | Inspect/set ELF file capabilities (`security.capability`) | Lock, edit, & syntax-validate `/etc/sudoers` |
| **3. Syntax** | `getfacl [-Rn] file...` / `setfacl [-Rdmxb] spec file` | `getcap [-r] file...` / `setcap 'cap=ep' file` | `visudo [-c] [-f sudoers] [-s]` |
| **4. Key Options** | `-m` (mod), `-x` (del), `-b` (strip), `-d` (default), `-R` | `-r` (recursive), `-v` (verify), `=ep` (eff+perm) | `-c` (check-only), `-f <file>`, `-s` (strict) |
| **5. Input** | File/dir paths (or `-` from `stdin` for `getfacl`) | File/dir paths | `$VISUAL`/`$EDITOR` interactive buffer |
| **6. Output** | ACL stanza (`user::`, `mask::`, `#effective:`) | `<path> cap_net_bind_service=ep` | `parsed OK` (`-c`) or error line + prompt |
| **7. Side Effects** | `setfacl` writes `system.posix_acl_*` xattrs | `setcap` writes `security.capability` xattr | Atomic replace via `sudoers.tmp` |
| **8. Permissions** | `getfacl`: `x` on parent; `setfacl`: owner or `CAP_FOWNER` | `getcap`: `x` on parent; `setcap`: `CAP_SETFCAP` (`root`) | `root` (`EUID == 0`) to write `0440` file |
| **9. Exit Codes** | `0` OK; `1` error | `0` OK; `1` error | `0` valid; `1` lock/perm/syntax error |
| **10. Verification** | `ls -l` (`+` suffix), `getfacl <file>` | `getcap <bin>`, `/proc/<PID>/status` `CapEff` | `sudo visudo -c`, `sudo -l -U <user>` |
| **11. Error Diagnosis** | `#effective:r--` = `mask::` lowered by `chmod` | Ignored on `nosuid` mount or `NoNewPrivileges=yes` | `syntax error near line N` |
| **12. Discovery** | `man 1 getfacl`, `man 1 setfacl`, `man 5 acl` | `man 8 getcap`, `man 8 setcap`, `man 7 capabilities` | `man 8 visudo`, `man 5 sudoers` |
| **13. Distro Notes** | Identical across Debian and RHEL | `/usr/sbin/` outside non-root `$PATH` on some distros | Debian: `%sudo`/`nano`; RHEL: `%wheel`/`vi` |

---

### 7.1 Primary Command Pedagogy: `getfacl` / `setfacl`

#### A. Problem & Motivation
Standard Unix permissions only allow one owner and one group per file. When two distinct teams (`webops` and `auditors`) need different access levels (`rw-` vs `r--`) on the same directory tree, `setfacl` and `getfacl` provide per-user and per-group ACLs plus automatic inheritance for newly created files.

#### B. Command Identity
- **Binaries:** `/usr/bin/getfacl` and `/usr/bin/setfacl`; package `acl`.

#### C. Syntax Grammar
```text
getfacl [-aceEsRLPtpndvh] file ...
setfacl [-bkndRLP] [{-m|-M|-x|-X} acl_spec] file ...
```

#### D. Token-by-Token Explanation of a Real Command
```bash
sudo setfacl -R -d -m g:webops:rwX /srv/web-config
```
- `sudo`: Elevates to `root` (`CAP_FOWNER` needed if not file owner).
- `setfacl`: Invokes `/usr/bin/setfacl`.
- `-R`: Applies recursively to existing subdirectories.
- `-d`: Sets the **default ACL** on directories (new files/subdirs created inside inherit this ACL automatically).
- `-m`: Modify/add ACL entry (as opposed to `-x` remove).
- `g:webops:rwX`: Grant group `webops` read (`r`), write (`w`), and **capital `X`** (execute/traverse *only* on directories or files that already have an `x` bit—prevents making regular text files executable!).
- `/srv/web-config`: Target directory.

#### E. Engineering Decision Analysis
- **Capital `X` vs lowercase `x`:** Always use `rwX` when applying recursive ACLs to a directory tree so regular config files don't accidentally become executable.
- **Note:** Setting `-d` alone only affects *future* files; run a second `setfacl -R -m g:webops:rwX /srv/web-config` (without `-d`) to update *existing* files.

#### F. Input/Output Semantics
- **Input:** Target file/directory paths.
- **Output:** `setfacl` is silent on success. `getfacl` outputs `# file:`, `# owner:`, `# group:`, `user::`, named `user:`/`group:`, `mask::`, `other::`, and `default:` stanzas to `stdout`.

#### G. Reproducible Execution & Observation
```bash
$ getfacl -c /srv/web-config
user::rwx
group::rwx
other::---
default:user::rwx
default:group::rwx
default:group:webops:rwx
default:mask::rwx
default:other::---
```

#### H. Variations & Counterexamples
- **Strip all extended ACLs:** `setfacl -b /srv/web-config/doc.txt`.
- **Counterexample (`chmod` after `setfacl`):** Running `chmod g-w doc.txt` on an ACL-enabled file does **not** just change the owning group—it lowers `mask::` to `r--`, silently stripping write access from every named ACL user and group (`#effective:r--`).

#### I. Verification & Troubleshooting
- `ls -l` shows a `+` after the mode string (`drwxrwx---+`).
- If `getfacl` shows `user:bob:rw- #effective:r--`, raise the mask with `setfacl -m m::rwx <file>`.

#### J. Discovery & Transfer
- `man 1 getfacl`, `man 1 setfacl`, `man 5 acl`.

---

### 7.2 Primary Command Pedagogy: `getcap` / `setcap`

#### A. Problem & Motivation
Marking a web server or network probe SUID `root` (`4755`) so it can bind port 80 gives an attacker full `root` control if the binary is compromised. `setcap` and `getcap` attach fine-grained kernel capabilities to an ELF binary's `security.capability` extended attribute.

#### B. Command Identity
- **Binaries:** `/usr/sbin/getcap` and `/usr/sbin/setcap`; package `libcap2-bin` (Debian/Ubuntu) or `libcap` (RHEL-family).

#### C. Syntax Grammar
```text
setcap [-q] [-v] [-n rootuid] {capabilities} filename
getcap [-h] [-n] [-r] [-v] filename ...
```

#### D. Token-by-Token Explanation of a Real Command
```bash
sudo setcap 'cap_net_bind_service=+ep' /opt/sea-tools/bin/webprobe
```
- `sudo`: Requires `CAP_SETFCAP` (`root`).
- `setcap`: Invokes `/usr/sbin/setcap`.
- `'cap_net_bind_service=+ep'`: Capability specification:
  - `cap_net_bind_service`: Capability name (bind ports `< 1024`).
  - `=`: Set (replaces any existing file capabilities; use `+` to add).
  - `ep`: Places the capability in both the file **Effective** (`e`, auto-activated on `execve`) and **Permitted** (`p`, allowed to be held by the process) sets.
- `/opt/sea-tools/bin/webprobe`: Target ELF binary (must be a regular file, **not** a symlink or `#!` script!).

#### E. Engineering Decision Analysis
- **File `setcap` vs `systemd` `AmbientCapabilities=`:** For services managed by `systemd`, prefer `AmbientCapabilities=CAP_NET_BIND_SERVICE` in the unit file over `setcap` on the binary. Why? `setcap` grants the capability to *any* local user who executes the binary, whereas `AmbientCapabilities=` grants it *only* to that specific `systemd` service instance!

#### F. Input/Output Semantics
- **Input:** Capability string + file path.
- **Output:** `setcap` is silent on success; `getcap` prints `<path> cap_net_bind_service=ep` to `stdout`.

#### G. Reproducible Execution & Observation
```bash
$ getcap /opt/sea-tools/bin/webprobe
/opt/sea-tools/bin/webprobe cap_net_bind_service=ep
```

#### H. Variations & Counterexamples
- **Remove all file capabilities:** `sudo setcap -r /opt/sea-tools/bin/webprobe`.
- **Counterexample (interpreted scripts):** `sudo setcap 'cap_net_bind_service=+ep' /usr/local/bin/myscript.py` either fails or is ignored at runtime—the kernel executes `/usr/bin/python3`, not `myscript.py`.

#### I. Verification & Troubleshooting
- Verify live process capabilities: `grep Cap /proc/<PID>/status` and decode the hex mask with `capsh --decode=0000000000000400`.
- If `setcap` is ignored at runtime, check `findmnt -T <bin>` for `nosuid`, or `systemctl show <unit> -p NoNewPrivileges`.

#### J. Discovery & Transfer
- `man 8 setcap`, `man 8 getcap`, `man 7 capabilities`, `capsh(1)`.

---

### 7.3 Primary Command Pedagogy: `visudo`

#### A. Problem & Motivation
`/etc/sudoers` is **fail-closed**: a single syntax typo in `/etc/sudoers` or `/etc/sudoers.d/*` causes `sudo` to reject *all* privilege escalations on the host, locking administrators out. `visudo` acquires an exclusive lock, edits a temporary copy, and validates syntax before committing.

#### B. Command Identity
- **Binary:** `/usr/sbin/visudo`; package `sudo`.

#### C. Syntax Grammar
```text
visudo [-c] [-f sudoers_file] [-q] [-s] [-V]
```

#### D. Token-by-Token Explanation of a Real Command
```bash
sudo visudo -c -f /etc/sudoers.d/webops
```
- `sudo`: Elevates to `root` to read `0440` sudoers files.
- `visudo`: Invokes `/usr/sbin/visudo`.
- `-c`: Check-only mode (validates syntax without opening an editor).
- `-f /etc/sudoers.d/webops`: Targets a specific drop-in file instead of `/etc/sudoers` (running `sudo visudo -c` without `-f` checks `/etc/sudoers` AND all `@includedir` files).

#### E. Engineering Decision Analysis
- **Drop-ins vs editing `/etc/sudoers`:** Never edit `/etc/sudoers` directly in automation. Deploy modular drop-ins to `/etc/sudoers.d/<team>` with mode `0440`, and validate with `visudo -c -f` before moving into `/etc/sudoers.d/`.

#### F. Input/Output Semantics
- **Input:** Interactive `$EDITOR` buffer (or existing file with `-c`).
- **Output:** `parsed OK` with `-c`; on syntax error during interactive edit, prints line number and prompts `What now? (e)dit, e(x)it without saving, (Q)uit and save`.

#### G. Reproducible Execution & Observation
```bash
$ sudo visudo -c -f /etc/sudoers.d/webops
/etc/sudoers.d/webops: parsed OK
```

#### H. Variations & Counterexamples
- **Strict alias checking:** `sudo visudo -c -s`.
- **Counterexample (bypassing `visudo` with `tee`):** Writing `broken line` directly to `/etc/sudoers.d/test` with `tee` immediately breaks `sudo` for all users (`>>> /etc/sudoers.d/test: syntax error near line 1 <<<`).

#### I. Verification & Troubleshooting
- Verify effective privileges for a user: `sudo -l -U alice`.
- Remember `@includedir /etc/sudoers.d` **silently ignores** filenames containing `.` (dots, like `app.conf`!) or ending in `~`. Name drop-ins `/etc/sudoers.d/webops`, not `webops.conf`.

#### J. Discovery & Transfer
- `man 8 visudo`, `man 5 sudoers`.

---

## 8. Configuration Language

### 8.1 PAM (`/etc/pam.d/*`)

**Character-Level & Semantic-Level Grammar:**
Each non-comment (`#`) line has **4 whitespace-separated fields**:

```text
<module_type>  <control_flag>                <module_path>      [module_arguments...]
auth           required                      pam_env.so
auth           [success=1 default=ignore]    pam_unix.so        nullok
-session       optional                      pam_systemd.so
```

- **Field 1 (`module_type`):** `auth`, `account`, `password`, or `session`. A leading hyphen (`-session`) tells `libpam` to silently ignore the line if the `.so` module is not installed.
- **Field 2 (`control_flag`):**
  - **Simple keywords:**
    - `required`: Must succeed; if it fails, **continue** evaluating remaining modules before returning failure (prevents leaking which check failed).
    - `requisite`: Must succeed; if it fails, **abort immediately** and return failure.
    - `sufficient`: If it succeeds (and no prior `required` failed), **immediately succeed** the stack; if it fails, ignore and continue.
    - `optional`: Failure ignored unless it is the only module in the stack.
  - **Bracketed jump syntax (`[status=action ...]`):** Gives exact control-flow jumping:
    - `[success=1 default=ignore]`: If the module returns `PAM_SUCCESS`, skip the next `1` module in the stack (`success=1`); for any other return code (`default`), ignore it and proceed to the next line.
    - `[success=done new_authtok_reqd=done default=die]`: `done` exits the stack with success; `die` aborts the stack with failure.
- **Scope & Inheritance:**
  - **Debian/Ubuntu:** `@include common-auth` (managed by `pam-auth-update`).
  - **RHEL-family:** `auth include system-auth` / `substack` (managed by `authselect`).
- **Validation & Error Behavior:** **Fail-closed**—a missing module (without `-`) or syntax error denies authentication and logs to `/var/log/auth.log` (Debian) or `/var/log/secure` (RHEL). Always keep an active `root` shell open when testing PAM edits!

### 8.2 NSS (`/etc/nsswitch.conf`)

**Character-Level & Semantic-Level Grammar:**
Each line maps a `<database>:` (colon-terminated) to an ordered list of `<source>` backends, optionally separated by `[STATUS=action]` reactions:

```text
passwd:     files systemd sss
group:      files systemd sss
hosts:      files dns myhostname
```

- **Status Reactions:** `[NOTFOUND=return]` stops searching if the preceding source authoritatively reported "not found" (instead of falling through to the next source). Valid statuses: `SUCCESS`, `NOTFOUND`, `UNAVAIL`, `TRYAGAIN`; actions: `return`, `continue`, `merge`.
- **Validation:** `getent passwd <user>` and `getent hosts <host>`.

### 8.3 Sudoers (`/etc/sudoers` and `/etc/sudoers.d/*`)

**Character-Level & Semantic-Level Grammar:**

```sudoers
# 1. Defaults (global or per-user/host)
Defaults env_reset, mail_badpass

# 2. Aliases (MUST be UPPERCASE)
User_Alias  WEB_ADMINS = alice, %webops
Cmnd_Alias  NGINX_CMDS = /usr/bin/systemctl reload nginx, /usr/sbin/nginx -t

# 3. User Specification Rule:
# <who>      <hosts>=(<runas_user>:<runas_group>) [TAG:]      <commands>
WEB_ADMINS   ALL=(root:root)                      NOPASSWD:   NGINX_CMDS
```

- **Prefix `%`:** `%webops` matches a Unix **group** (`webops`); without `%`, it matches a username.
- **Runas `(<user>:<group>)`:** `(ALL:ALL)` allows running as any user and any group; `(root)` allows running as `root` only.
- **Tags:** `NOPASSWD:` skips the password prompt; `NOEXEC:` blocks `execve()` from child processes (prevents `:!bash` shell escapes inside `less`/`vim`).
- **Precedence:** **Last match wins**—if a user matches multiple rules, the last matching rule overrides earlier tags (`NOPASSWD:` vs `PASSWD:`).
- **Drop-in directive:** `@includedir /etc/sudoers.d` (historically `#includedir`, which is **not** a comment!). Remember: files containing `.` or `~` are ignored.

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
5. **Naming plan:** `/tmp/sea-lab-b3/` and test user `nobody`.
6. **Initial conditions:** Root/sudo access available.
7. **Tasks:**
   - **Task A (POSIX ACL & Mask):** Create `/tmp/sea-lab-b3/shared/doc.txt`, grant `nobody` `rw-` via `setfacl -m u:nobody:rw`, then run `chmod g-w doc.txt` and inspect `getfacl doc.txt`.
   - **Task B (Capabilities):** Copy `/usr/bin/python3` to `/tmp/sea-lab-b3/pycap` (using `cp -L`), test binding port `88` as unprivileged user (fails), then apply `sudo setcap 'cap_net_bind_service=+ep' /tmp/sea-lab-b3/pycap` and re-test.
   - **Task C (Sudoers drop-in):** Create `/etc/sudoers.d/sea_test` with `visudo -f` and verify with `visudo -c`.
8. **Expected behavior:** `chmod g-w` lowers the ACL `mask::` to `r--`, causing `getfacl` to display `#effective:r--` for `nobody`. `pycap` binds port `88` after `setcap`.
9. **Verification commands & expected outputs:**
   - `getfacl /tmp/sea-lab-b3/shared/doc.txt` -> shows `mask::r--` and `user:nobody:rw- #effective:r--`.
   - `getcap /tmp/sea-lab-b3/pycap` -> `cap_net_bind_service=ep`.
10. **Failure scenarios (Fault Injection):**
    - Fault 1: Write an invalid line (`broken syntax here`) into `/etc/sudoers.d/sea_bad` (directly via `tee`, bypassing `visudo`), run `sudo -l` -> observe `sudo` failing closed! Fix immediately with `rm` from your open root shell.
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
