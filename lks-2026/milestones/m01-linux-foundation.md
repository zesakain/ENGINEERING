# Milestone 01: Linux Foundation Across the 6-VM Fleet

## A. Learning Objective

By the end of this milestone, you will be able to:

1. Explain the Linux kernel/userspace boundary, system calls (`syscall` instruction), virtual filesystems (`/proc`, `/sys`, `/dev`), and the Filesystem Hierarchy Standard (FHS).
2. Manage processes, `systemd` units, service dependencies, and centralized `journald` logs across Debian 12 (Bookworm) systems.
3. Configure POSIX users, groups, file ownership (`chown`), and octal/symbolic permissions (`chmod`, `umask`, setuid/setgid/sticky bit) following least-privilege principles.
4. Administer Debian packages (`apt`, `dpkg`), Bash environment variables and quoting/parsing rules, OpenSSH key-based authentication, hostnames (`hostnamectl`), and `Asia/Jakarta` time synchronization (`timedatectl`) across all six VMs (`100`–`105`).

---

## B. Prerequisites

- Completion of **Milestone 00**: All 6 Debian 12 Bookworm VMs (`100`–`105`: `fw`, `int-mail`, `web-lb`, `web-01`, `web-02`, `client`) booted with `baseline-clean` snapshots and attached to `vmbr1` (`INT-MGMT`) on `ens18`.
- Proxmox console or temporary root access to each VM.
- Basic familiarity with navigating directories in a shell.

---

## C. Conceptual Foundation

### Kernel Space vs. Userspace

Modern x86_64 CPUs enforce hardware privilege rings:
- **Ring 0 (Kernel Space)**: Executes the Linux kernel (`vmlinuz`), device drivers, memory management, network stack, and scheduler with unrestricted hardware access.
- **Ring 3 (Userspace)**: Executes user programs (`bash`, `sshd`, `systemd`, `nginx`, `python3`) inside isolated virtual address spaces.

A userspace process **cannot** directly read a disk sector, send a network packet, or open a file. It must request the kernel to perform the action via a **System Call (syscall)** — e.g., `openat()`, `read()`, `write()`, `execve()`, `socket()`, `fork()`/`clone()`.

### The Filesystem Hierarchy Standard (FHS) on Debian 12

| Path | Purpose | Key Examples |
| :--- | :--- | :--- |
| `/` | Root of the unified VFS tree | Everything mounts beneath `/` |
| `/bin`, `/sbin` | Symlinks to `/usr/bin`, `/usr/sbin` (merged-usr in Debian 12) | Essential user & admin binaries (`ip`, `ls`, `systemctl`) |
| `/etc` | Host-specific static configuration files | `/etc/hostname`, `/etc/ssh/sshd_config`, `/etc/apt/sources.list` |
| `/var` | Variable runtime data (logs, caches, databases, spools) | `/var/log/journal/`, `/var/lib/apt/`, `/var/cache/` |
| `/proc` | `procfs` — virtual kernel/process state interface | `/proc/cpuinfo`, `/proc/sys/net/ipv4/ip_forward`, `/proc/<pid>/fd/` |
| `/sys` | `sysfs` — kernel device, driver, and network interface hierarchy | `/sys/class/net/ens18/address` |
| `/dev` | `devtmpfs` — device nodes for block/char hardware | `/dev/sda`, `/dev/null`, `/dev/urandom` |
| `/run` | `tmpfs` — volatile runtime PIDs, sockets, and lockfiles | `/run/sshd.pid`, `/run/systemd/journal/socket` |

### `systemd` (PID 1) & Process Lifecycle

When the kernel finishes booting, it executes `/sbin/init` (symlinked to `/lib/systemd/systemd`) as **PID 1**. `systemd` mounts virtual filesystems, starts targets (`multi-user.target`), manages service units (`ssh.service`, `systemd-journald.service`, `systemd-hostnamed.service`, `systemd-timedated.service`), restarts failed daemons, and reaps orphaned zombie processes.

---

## D. Internal Mechanism

### 1. How a Command Executes (`fork` + `execve` + `wait4`)

When you type `ls -la /etc` in Bash:
1. **Tokenization & Expansion**: Bash splits words on `IFS`, strips quotes, expands `$VAR` and globs (`*`), and sets up pipes/redirections.
2. **`clone()` / `fork()`**: Bash asks the kernel to create a child process with a copy-on-write (CoW) page table.
3. **`execve("/usr/bin/ls", ["ls", "-la", "/etc"], envp)`**: The child replaces its address space with the ELF binary `/usr/bin/ls` and dynamic linker `/lib64/ld-linux-x86-64.so.2`.
4. **Syscalls inside `ls`**: `openat("/etc")`, `getdents64()` (reads directory entries), `statx()` (reads inode metadata: UID, GID, mode, size), `write(1, ...)` (writes to file descriptor 1 / stdout), and `exit_group(0)`.
5. **`wait4()`**: Parent Bash receives `SIGCHLD`, collects exit status `0` into `$?`, and prints the next prompt.

### 2. POSIX Inodes, Ownership & Permission Bits

Every file is represented by an **inode** containing metadata (`uid`, `gid`, `mode`, timestamps, data block pointers) — *not* the filename (filenames live in directory entries). The 12-bit permission mode consists of:
- **Special bits (3 bits)**: `4` (setuid), `2` (setgid), `1` (sticky bit `/tmp` = `1777`).
- **Owner / Group / Others (9 bits)**: `r=4`, `w=2`, `x=1`. For directories, `x` means *traverse/search*, not execute.

### 3. `dpkg` vs. `apt`

- **`dpkg`** is the low-level package tool that unpacks `.deb` (`ar` archives containing `control.tar` and `data.tar`), runs `preinst`/`postinst` maintainer scripts, and updates `/var/lib/dpkg/status`. It does **not** resolve remote dependencies.
- **`apt`** (`apt-get` / `apt-cache`) fetches `Packages` index files from repositories, computes a dependency graph using a dependency solver, downloads `.deb` files to `/var/cache/apt/archives/`, and invokes `dpkg` in topological order.

---

## E. Architecture

```mermaid
flowchart TB
    subgraph US["Userspace (Ring 3)"]
        BASH["Bash Shell"]
        SSHD["sshd.service"]
        APT["apt / dpkg"]
        SYSD["systemd (PID 1)"]
        DBUS["D-Bus (hostnamed / timedated)"]
        JRNL["systemd-journald"]
    end

    subgraph SCI["System Call Interface (syscall)"]
        SC["openat() | read() | write() | execve() | clone() | sethostname() | clock_settime()"]
    end

    subgraph KS["Linux Kernel Space (Ring 0)"]
        VFS["VFS Layer (ext4, procfs, sysfs, tmpfs)"]
        SCHED["EEVDF / CFS Process Scheduler"]
        MM["Virtual Memory Manager (Page Tables)"]
        NET["Network Stack (TCP/IP, Netfilter)"]
    end

    BASH --> SC
    SSHD --> SC
    APT --> SC
    SYSD --> SC
    DBUS --> SC
    JRNL --> SC
    SC --> VFS
    SC --> SCHED
    SC --> MM
    SC --> NET
```

---

## F. Operating System and Process Primitives
Administering a production fleet requires understanding how the Linux kernel mediates userspace execution and hardware access:
- **System Call Gateway (`Syscall`)**: The hardware-enforced CPU trap transitioning code execution from unprivileged Ring 3 userspace to privileged Ring 0 supervisor mode. Every file access, process spawn, network socket operation, and memory mapping must pass through a syscall gate (`read`, `write`, `clone`, `execve`).
- **Init and Process Supervision (`PID 1`)**: The primordial userspace process spawned directly by the kernel after mounting root (`systemd`). PID 1 initializes system daemons, adopts and reaps orphaned processes to prevent zombie table exhaustion, and supervises crashed services.
- **Filesystem Inodes (`Inode`)**: The low-level metadata index structure on disk (`ext4`, `xfs`). Inodes store file type, ownership UIDs/GIDs, access permissions, timestamp triplets (`atime`, `mtime`, `ctime`), and data block extent pointers, strictly decoupled from human-readable directory filenames.
- **File Descriptors (`FD`)**: Monotonically allocated per-process integer handles maintained within the kernel process table (`0` for `stdin`, `1` for `stdout`, `2` for `stderr`). Descriptors index into open file representations, Unix domain sockets, pipes, and network TCP/UDP streams.
- **Declarative Units (`Unit File`)**: INI-style declarative configuration files located in `/lib/systemd/system/` (vendor defaults) and `/etc/systemd/system/` (admin overrides) defining daemon dependencies, cgroup limits, restart behaviors, and socket triggers.
- **Structured Binary Logging (`Journald`)**: The logging subsystem (`systemd-journald`) that intercepts stdout/stderr streams from managed units, kernel log rings, and syslog sockets, persisting them into tamper-evident indexed binary files in `/var/log/journal/`.
- **System Message Bus (`D-Bus`)**: An inter-process communication bus connecting administration tools (`hostnamectl`, `timedatectl`, `systemctl`) to privileged system daemons (`systemd-hostnamed`, `systemd-timedated`) over Unix domain sockets.

---

## G. Command Anatomy

Every primary command in this milestone is analyzed using the **10-Part Command Pedagogy (A–J)**.

### Command 1: `hostnamectl` (Kernel & Static Hostname Management)

#### A. Problem & Motivation
Writing `/etc/hostname` manually only changes the on-disk file; the running Linux kernel (`utsname.nodename`), `systemd`, and `journald` continue reporting the old hostname until reboot or a manual `hostname` call. `hostnamectl` atomically updates both the kernel's live UTS namespace and persistent `/etc/hostname` (plus optional `/etc/machine-info`) through a single D-Bus transaction.

#### B. Command Identity
- **Binary**: `/usr/bin/hostnamectl` (part of `systemd` package on Debian 12 and RHEL 9).
- **Mechanism**: Communicates over the system D-Bus (`/run/dbus/system_bus_socket`) with `systemd-hostnamed.service`, which invokes the `sethostname(2)` syscall and updates `/etc/hostname`.
- **Privilege**: Read queries work as any user; mutations (`set-hostname`) require `root` (`sudo`) or Polkit authorization.

#### C. Syntax Grammar
```text
hostnamectl [OPTIONS...] [status]
hostnamectl [OPTIONS...] set-hostname <NAME> [--static|--transient|--pretty]
hostnamectl [OPTIONS...] hostname [NAME]
```

#### D. Token-by-Token Explanation
```bash
sudo hostnamectl set-hostname "fw.nusantara.id" && hostnamectl --static
```

| Token / Character | Category | Meaning & Shell / Kernel Effect |
| :--- | :--- | :--- |
| `sudo` | Privilege Wrapper | Elevates EUID to `0` (`root`) per `/etc/sudoers`. |
| `hostnamectl` | Binary | Invokes `/usr/bin/hostnamectl`. |
| `set-hostname` | Subcommand | Instructs `systemd-hostnamed` to set static, transient, and pretty hostnames. |
| `"fw.nusantara.id"` | Quoted String Arg | Double quotes (`"..."`) pass the literal FQDN string; dots (`.`) separate DNS labels (`fw` + `nusantara` + `id`). |
| `&&` | Shell Operator | Executes the verification read only if `set-hostname` exits `0`. |
| `--static` | Long Flag | Prints only the static hostname stored in `/etc/hostname` (useful in scripts). |

#### E. Engineering Decision Analysis
- **Why `hostnamectl` instead of `hostname <name>`?**: `hostname` only calls `sethostname(2)` in kernel memory—changes vanish on reboot. `hostnamectl` updates both kernel memory and `/etc/hostname` atomically.
- **Why FQDN (`fw.nusantara.id`) instead of short name (`fw`)?**: Services in later milestones (BIND9, OpenLDAP, Postfix, TLS certificates) require consistent FQDN resolution across `hostname -f` and logs.

#### F. I/O Semantics
- **Stdout**: `status` prints a multi-line summary (Static hostname, Icon name, Chassis, Machine ID, OS, Kernel); `--static` prints a single line (`fw.nusantara.id`).
- **Stderr**: D-Bus or Polkit authorization errors (`Access denied`).
- **Side Effects**: Writes `/etc/hostname` (mode `0644`), updates kernel `utsname` (`/proc/sys/kernel/hostname`), and notifies `systemd-journald`.
- **Exit Codes**: `0` on success; non-zero (`1`) on invalid characters or insufficient privilege.

#### G. Reproducible Execution & Observation
```bash
sudo hostnamectl set-hostname "fw.nusantara.id"
hostnamectl
cat /etc/hostname
```
Expected: `Static hostname: fw.nusantara.id` in `hostnamectl` output and `fw.nusantara.id` in `/etc/hostname`.

#### H. Variations & Counterexamples
- **Short vs. Pretty**: `hostnamectl set-hostname --pretty "Nusantara Edge Firewall"` updates `/etc/machine-info` without breaking DNS/POSIX hostname rules.
- **Counterexample**: Putting underscores (`fw_01.nusantara.id`) in a static hostname violates RFC 1123; `hostnamectl` strips or rejects invalid characters, and Postfix/TLS will later fail.

#### I. Verification & Troubleshooting
- Verify: `hostname -f` and `cat /proc/sys/kernel/hostname`.
- If `hostname -f` fails with `Name or service not known`: ensure `/etc/hosts` maps `127.0.1.1` or the host's IP to `fw.nusantara.id fw`.
- If `hostnamectl` hangs: check `systemctl status systemd-hostnamed dbus`.

#### J. Discovery & Transfer
- `man hostnamectl`, `hostnamectl --help`
- Identical across Debian 12, Ubuntu 22.04/24.04, and RHEL 9 / Rocky 9.

---

### Command 2: `timedatectl` (System Clock, Timezone & NTP Control)

#### A. Problem & Motivation
Across a 6-VM distributed infrastructure, TLS certificate validation (`notBefore`/`notAfter`), Kerberos/LDAP replication, Postfix mail headers, and `journald` cross-host log correlation all break if clocks drift or VMs use mismatched timezones (`UTC` vs `WIB`). `timedatectl` provides unified control over timezone symlinks, RTC (hardware clock), and NTP synchronization.

#### B. Command Identity
- **Binary**: `/usr/bin/timedatectl` (part of `systemd` package).
- **Mechanism**: Talks via D-Bus to `systemd-timedated.service`, which manages `/etc/localtime` (symlink into `/usr/share/zoneinfo/`), `/etc/timezone` (Debian), and NTP client state (`systemd-timesyncd` or `chronyd`).
- **Privilege**: Status is unprivileged; `set-timezone`, `set-ntp`, and `set-time` require `root` (`sudo`).

#### C. Syntax Grammar
```text
timedatectl [OPTIONS...] [status]
timedatectl [OPTIONS...] set-timezone <TIMEZONE>
timedatectl [OPTIONS...] set-ntp <BOOL>
timedatectl [OPTIONS...] show [--property=PROP] [--value]
```

#### D. Token-by-Token Explanation
```bash
sudo timedatectl set-timezone Asia/Jakarta && timedatectl show --property=Timezone --value
```

| Token / Character | Category | Meaning & Shell / Kernel Effect |
| :--- | :--- | :--- |
| `sudo` | Privilege Wrapper | Elevates EUID to `0`. |
| `timedatectl` | Binary | Invokes `/usr/bin/timedatectl`. |
| `set-timezone` | Subcommand | Atomically repoints `/etc/localtime` to `/usr/share/zoneinfo/Asia/Jakarta`. |
| `Asia/Jakarta` | Olson TZ Identifier | `/` separates region (`Asia`) from city (`Jakarta`) in the IANA tzdata database (`WIB`, `UTC+0700`). |
| `&&` | Shell Operator | Runs verification only if `set-timezone` exits `0`. |
| `show` | Subcommand | Machine-readable `Key=Value` output (avoids fragile `grep`/`awk` on human tables). |
| `--property=Timezone` | Long Option + `=` | Filters output to the `Timezone` property. |
| `--value` | Long Flag | Strips `Timezone=` prefix, printing only `Asia/Jakarta`. |

#### E. Engineering Decision Analysis
- **Why `timedatectl set-timezone` instead of `ln -sf /usr/share/zoneinfo/... /etc/localtime`?**: On Debian 12, `timedatectl` updates both `/etc/localtime` and `/etc/timezone` consistently and validates that the target tzdata file actually exists.
- **Why keep hardware RTC in UTC?**: `timedatectl` keeps the kernel/RTC in UTC and applies `Asia/Jakarta` (`+0700`) only in userspace (`glibc` `localtime_r()`), avoiding DST/offset corruption.

#### F. I/O Semantics
- **Stdout**: `status` displays Local time, Universal time, RTC time, Time zone, System clock synchronized, and NTP service status.
- **Stderr**: `Invalid time zone '...'` if the tzdata entry does not exist.
- **Side Effects**: Updates `/etc/localtime` symlink and `/etc/timezone`.
- **Exit Codes**: `0` on success; `1` on invalid timezone or permission error.

#### G. Reproducible Execution & Observation
```bash
sudo timedatectl set-timezone Asia/Jakarta
timedatectl
date "+%Y-%m-%d %H:%M:%S %Z (%z)"
```
Expected: `Time zone: Asia/Jakarta (WIB, +0700)` and `date` ending in `WIB (+0700)`.

#### H. Variations & Counterexamples
- **List valid timezones**: `timedatectl list-timezones | grep Asia`
- **Enable NTP**: `sudo timedatectl set-ntp true`
- **Counterexample**: Running `sudo timedatectl set-time "2026-11-29 12:00:00"` while `NTP service: active` fails with `Failed to set time: Automatic time synchronization is enabled`.

#### I. Verification & Troubleshooting
- Verify symlink: `ls -l /etc/localtime` (must point to `/usr/share/zoneinfo/Asia/Jakarta`).
- Check NTP sync: `timedatectl timesync-status` (if `systemd-timesyncd` is installed) or `chronyc tracking`.

#### J. Discovery & Transfer
- `man timedatectl`, `timedatectl --help`
- Identical across Debian, Ubuntu, and RHEL 9 / Rocky 9 (note: RHEL 9 uses `chronyd` instead of `systemd-timesyncd` as the underlying NTP daemon).

---

### Command 3: `install` & `journalctl` (Atomic Permissions & Structured Log Inspection)

#### A. Problem & Motivation
Creating directories with `mkdir` followed by `chmod` and `chown` leaves a race-condition window with overly permissive default permissions (`umask`). Meanwhile, reading plain-text `/var/log/syslog` makes it hard to filter by `systemd` unit, severity, or time range. `install` creates files/directories atomically with exact mode/owner, and `journalctl` queries `systemd-journald`'s indexed binary logs.

#### B. Command Identity
- `install`: `/usr/bin/install` (GNU `coreutils`).
- `journalctl`: `/usr/bin/journalctl` (`systemd`, reads `/var/log/journal/` or `/run/log/journal/` via `libsystemd`).

#### C. Syntax Grammar
```text
install -d -m <OCTAL_MODE> -o <USER> -g <GROUP> <DIRECTORY>...
journalctl [-u UNIT] [-n LINES] [-p PRIO_MIN..PRIO_MAX] [--no-pager] [-f]
```

#### D. Token-by-Token Explanation
```bash
sudo install -d -m 0750 -o root -g adm /var/log/nusantara && journalctl -u ssh.service -n 20 --no-pager -p warning..emerg
```

| Token / Character | Category | Meaning & Shell / Kernel Effect |
| :--- | :--- | :--- |
| `install -d` | Binary + Flag | Directory creation mode (`mkdir` + `chown` + `chmod` in one tool). |
| `-m 0750` | Flag + Octal | `0` (no special bits), `7` (`rwx` owner), `5` (`r-x` group), `0` (`---` others). |
| `-o root -g adm` | Owner + Group | Sets UID `0` (`root`) and GID `4` (`adm`, Debian's log-reading group). |
| `/var/log/nusantara` | Path Arg | `/` separates directory components from root `/`. |
| `&&` | Shell Operator | Runs `journalctl` only if `install` exits `0`. |
| `-u ssh.service` | Unit Filter | Filters journal entries where `_SYSTEMD_UNIT=ssh.service`. |
| `-n 20` | Line Limit | Shows the 20 most recent matching entries. |
| `--no-pager` | Output Flag | Writes directly to stdout instead of spawning `less`. |
| `-p warning..emerg` | Priority Range | `..` specifies an inclusive severity range from `4` (`warning`) to `0` (`emerg`). |

#### E. Engineering Decision Analysis
- **Why `adm` group?**: Allows non-root administrators in `adm` (like `lksadmin`) to inspect logs without full `sudo` root access.
- **Why `--no-pager` in pipelines/scripts?**: Prevents `journalctl` from blocking on interactive `less` input.

#### F. I/O Semantics
- `install`: Silent on success (exit `0`); prints `EACCES`/`ENOENT` to stderr on failure (exit `1`).
- `journalctl`: Writes formatted log lines to stdout; exit `0` even if 0 matching lines exist.

#### G. Reproducible Execution & Observation
```bash
stat /var/log/nusantara
journalctl -u ssh.service -n 5 --no-pager
```
Expected: `Access: (0750/drwxr-x---) Uid: ( 0/ root) Gid: ( 4/ adm)`.

#### H. Variations & Counterexamples
- **Follow live logs**: `journalctl -u ssh.service -f`
- **Counterexample**: Running `journalctl` as an unprivileged user not in `adm` or `systemd-journal` shows only that user's own session logs, silently hiding system daemon errors.

#### I. Verification & Troubleshooting
- Verify persistent journal: `journalctl --disk-usage` (must show `/var/log/journal/`, not `/run/log/journal/`).
- Verify permissions: `namei -l /var/log/nusantara`.

#### J. Discovery & Transfer
- `man install`, `man journalctl`, `man 7 systemd.journal-fields`

---

## H. Configuration Anatomy

### 1. OpenSSH Daemon: `/etc/ssh/sshd_config` & `/etc/ssh/sshd_config.d/*.conf`

#### Character-Level Anatomy
```text
# /etc/ssh/sshd_config.d/10-lks-hardening.conf
PermitRootLogin no
PasswordAuthentication no
PubkeyAuthentication yes
AllowGroups adm sudo
MaxAuthTries 3
```

| Character / Token | Lexical Role | Exact Rule & Pitfall |
| :--- | :--- | :--- |
| `#` | Comment | Must be the first non-whitespace character on a line; everything to `\n` is ignored. |
| Whitespace (` ` or `\t`) | Delimiter | Separates the directive keyword from its argument(s), and separates multiple values in list directives (`AllowGroups adm sudo`). |
| `=` (optional) | Alternate Separator | OpenSSH accepts `Key Value` or `Key=Value`, but space-separated `Key Value` is the canonical standard. |
| Case-Insensitive Keys | Keyword Rule | `PermitRootLogin` and `permitrootlogin` parse identically, though CamelCase is standard. |
| No `;` or `{}` | Line-Oriented Grammar | Each directive occupies a single line terminated by `\n`. |

#### Semantic-Level Anatomy
- **Parser Lifecycle**: `sshd` reads `/etc/ssh/sshd_config` top-to-bottom on startup and on `SIGHUP` (`systemctl reload ssh`).
- **Scope & Precedence (CRITICAL — First-Match-Wins)**: Unlike most Linux configs (where last-line-wins), `sshd_config` uses **first-match-wins**! Because Debian 12's `/etc/ssh/sshd_config` has `Include /etc/ssh/sshd_config.d/*.conf` at the **top** of the file, files in `sshd_config.d/` are evaluated lexicographically (`10-` before `50-`) *before* the main file.
- **Validation**: `sudo sshd -t` parses the entire config tree without starting a daemon (exit `0` = valid; non-zero with exact filename/line on error). `sudo sshd -T` dumps the **effective** resolved configuration after first-match-wins merging.
- **Runtime Effect**: `systemctl reload ssh.service` sends `SIGHUP` to the master listener PID so new connections use the hardened rules while existing admin SSH sessions stay alive.
- **Security**: Disabling `PermitRootLogin` and `PasswordAuthentication` eliminates password brute-forcing and forces an accountable `lksadmin` -> `sudo` audit trail.

##### Directive-by-Directive Engineering Breakdown (`10-lks-hardening.conf`)

1. **`PermitRootLogin no`**
   - **What it controls:** Prevents users from logging directly into the `root` administrative account over SSH.
   - **Accepted values:** `yes`, `prohibit-password` (or `without-password`), `forced-commands-only`, `no`.
   - **Why `no` is mandatory in competition:** Direct root logins destroy accountability—you cannot tell which engineer executed a command because the username is always `root`. Disabling root login forces engineers to log in with personal or dedicated admin accounts (e.g. `lksadmin`), generating an audit log in `/var/log/auth.log` before elevating privileges via `sudo`.

2. **`PasswordAuthentication no`**
   - **What it controls:** Disables cleartext password verification over the SSH channel.
   - **Accepted values:** `yes` or `no`.
   - **Default behavior:** `yes` on vanilla Debian installations.
   - **CRITICAL LOCKOUT WARNING:** Never set `PasswordAuthentication no` before verifying that your public key (`~/.ssh/authorized_keys`) is installed and functional! If you reload `sshd` with password authentication disabled and no SSH key in place, you will be permanently locked out over the network and forced to recover via the physical hypervisor console.

3. **`PubkeyAuthentication yes`**
   - **What it controls:** Enables asymmetric cryptographic key authentication (RSA, ECDSA, Ed25519).
   - **Accepted values:** `yes` or `no`.
   - **Default behavior:** `yes`.
   - **Security mechanism:** The client signs a session challenge using their private key; the server validates the signature against the public key in `~/.ssh/authorized_keys`. The private key never travels across the wire.

4. **`AllowGroups adm sudo`**
   - **What it controls:** Enforces a positive whitelist of UNIX groups permitted to initiate SSH sessions.
   - **Accepted values:** Space-separated list of group names or group patterns (`*`).
   - **Operational effect:** Any user whose primary or supplementary group list does not include `adm` or `sudo` is rejected immediately at the protocol handshake, even if they possess a valid cryptographic key or password.

5. **`MaxAuthTries 3`**
   - **What it controls:** Maximum number of failed authentication attempts allowed per SSH connection before `sshd` forcefully severs the TCP socket.
   - **Accepted values:** An integer (default is `6`).
   - **Security benefit:** Thwarts automated SSH dictionary scanners by disconnecting brute-force attacks after 3 attempts.

---

#### Meaningful Variations & Troubleshooting

- **Effective Configuration Audit:** Run `sudo sshd -T | grep -E '(permitrootlogin|passwordauthentication|pubkeyauthentication)'` to see what values `sshd` actually applies after processing all include files.
- **Syntax Validation:** Always test with `sudo sshd -t` before restarting `sshd`.

| Bad Configuration Snippet | Exact Type of Failure | Observable Error / Diagnostic Symptom | Root Cause & Exact Fix |
| :--- | :--- | :--- | :--- |
| `PasswordAuthentication no` before copying key | Total Administrative Lockout | `Permission denied (publickey)` upon SSH attempt. | Public key not deployed. Fix: Access via Proxmox console (`qm terminal <vmid>`), deploy key with `ssh-copy-id`, then re-enable. |
| `AllowGroups sudo` without adding `lksadmin` to group | Access Denied | `Permission denied` even with valid SSH key. | User is not a member of group `sudo`. Fix: Run `usermod -aG sudo lksadmin`. |
| Placing config at the bottom of `/etc/ssh/sshd_config` | Directive Silently Ignored | Config changes appear not to take effect. | `sshd_config` is **First-Match-Wins**. Fix: Place drop-in files in `/etc/ssh/sshd_config.d/10-*.conf`. |

### 2. APT Package Sources: `/etc/apt/sources.list`

#### Character-Level Anatomy
```text
deb http://deb.debian.org/debian bookworm main non-free-firmware
deb http://security.debian.org/debian-security bookworm-security main non-free-firmware
```

| Character / Token | Lexical Role | Meaning |
| :--- | :--- | :--- |
| `#` | Comment | Disables a repository line. |
| ` ` (space) | Field Separator | Separates `<type>` (`deb` binary vs `deb-src` source), `<uri>`, `<suite>`, and `<components...>`. |
| `/` in URI & suite | Path / Suite Separator | `bookworm-security` or `bookworm/updates` in security URIs. |

#### Semantic-Level Anatomy
- **Parser Lifecycle**: `apt-get update` reads `/etc/apt/sources.list` and `/etc/apt/sources.list.d/*.list` (or DEB822 `.sources` files on Debian 12), downloads `InRelease` manifests, and verifies GPG signatures against `/etc/apt/trusted.gpg.d/` and `/usr/share/keyrings/`.
- **Security**: Never add `trusted=yes` to bypass GPG signature verification; APT will refuse unsigned or tampered repositories by default.

---

## I. Guided Implementation

Perform these lessons across **all 6 VMs (`100`–`105`)** over `vmbr1` (`INT-MGMT`) or Proxmox console:

### Lesson 1: Standardized Hostnames, Timezone & Essential Tooling

1. **Understand**: Distributed logs and TLS/DNSSEC fail when clocks drift or hostnames collide.
2. **Implement** (substitute `<host>` with `fw`, `int-mail`, `web-lb`, `web-01`, `web-02`, `client` on each VM):
   ```bash
   sudo hostnamectl set-hostname <host>.nusantara.id
   sudo timedatectl set-timezone Asia/Jakarta
   sudo apt-get update && sudo apt-get install -y sudo vim curl tcpdump dnsutils iproute2 netcat-openbsd strace
   ```
3. **Observe & Verify**:
   ```bash
   hostnamectl --static
   date "+%Y-%m-%d %H:%M:%S %Z (%z)"
   ```
   Confirm `Asia/Jakarta` (`WIB (+0700)`).

### Lesson 2: Least-Privilege Admin User & SSH Key Auth

1. **Implement** on each VM:
   ```bash
   sudo adduser --gecos "" lksadmin
   sudo usermod -aG sudo,adm lksadmin
   ```
2. **Deploy SSH Keys**: From your workstation/Proxmox host (`172.20.0.1`), copy your Ed25519 public key (`ssh-keygen -t ed25519`) to `/home/lksadmin/.ssh/authorized_keys` (`0700` on `.ssh`, `0600` on `authorized_keys`, owned by `lksadmin:lksadmin`).
3. **Harden SSH**: Create `/etc/ssh/sshd_config.d/10-lks-hardening.conf` (Section H), validate with `sudo sshd -t`, and reload `sudo systemctl reload ssh`.
4. **Verify**: Open a *new* terminal and log in via `ssh lksadmin@<mgmt-ip>` before closing your console session.

### Lesson 3: Persistent `journald` Logging

1. **Implement**: Debian 12 defaults to persistent `/var/log/journal` if the directory exists:
   ```bash
   sudo mkdir -p /var/log/journal
   sudo systemd-tmpfiles --create --prefix /var/log/journal
   sudo systemctl restart systemd-journald
   ```
2. **Verify**: `journalctl --disk-usage` shows `/var/log/journal/` active.

---

## J. Verification

Run on each of the 6 VMs:

```bash
hostname -f
timedatectl show --property=Timezone --value
id lksadmin
sudo sshd -t && systemctl is-active ssh systemd-journald
```

**Expected**:
- FQDNs: `fw.nusantara.id`, `int-mail.nusantara.id`, `web-lb.nusantara.id`, `web-01.nusantara.id`, `web-02.nusantara.id`, `client.nusantara.id`.
- Timezone: `Asia/Jakarta`.
- `lksadmin` is in groups `sudo` and `adm`.
- `sshd -t` exits `0`; `ssh` and `systemd-journald` are `active`.

---

## K. Failure Injection

1. **Fault 1 (SSH Key Permissions)**: Run `chmod 0777 /home/lksadmin/.ssh` on one VM. Observe that `sshd` (`StrictModes yes`) silently rejects public key authentication and logs `Authentication refused: bad ownership or modes for directory` in `journalctl -u ssh`.
2. **Fault 2 (Broken `sshd_config` Drop-in)**: Add an invalid directive `InvalidOption yes` to `/etc/ssh/sshd_config.d/99-test.conf` and run `sshd -t` to observe pre-reload syntax catching.

---

## L. Troubleshooting

1. **Define symptom**: e.g., `Permission denied (publickey)` on SSH.
2. **Check service status**: `systemctl status ssh`.
3. **Inspect logs**: `journalctl -u ssh -n 50 --no-pager`.
4. **Verify config syntax**: `sshd -T | grep -E 'permitroot|passwordauth|allowgroups|pubkey'` (shows *effective* merged config).
5. **Check file/dir permissions**: `namei -l /home/lksadmin/.ssh/authorized_keys` (verifies every parent directory from `/` down!).
6. **Check user lock/group**: `passwd -S lksadmin` and `groups lksadmin`.
7. **Check disk space**: `df -h /var/log` (full `/var` breaks `journald` and `apt`).
8. **Check package integrity**: `dpkg --audit`.
9. **Test with verbose client**: `ssh -vvv lksadmin@<ip>`.
10. **Fix & verify**: Restore `chmod 0700 ~/.ssh && chmod 0600 ~/.ssh/authorized_keys`, re-test login.

---

## M. Knowledge Check

1. **Level 1**: What is PID 1 on Debian 12, and what happens if PID 1 exits?
   - *Answer*: `systemd`; if PID 1 exits, the Linux kernel triggers an immediate kernel panic (`Attempted to kill init!`).
2. **Level 2**: Why does `chmod 0644` on a directory prevent `cd` into it even though read (`r`) is enabled?
   - *Answer*: Traversing a directory to resolve inodes requires the execute/search (`x`) bit; `r` only allows listing filenames (`getdents64`).
3. **Level 3**: Why does `echo '$HOSTNAME'` print literal `$HOSTNAME` while `echo "$HOSTNAME"` prints `fw.nusantara.id`?
   - *Answer*: Single quotes suppress all shell expansions; double quotes allow `$` parameter expansion and `$(...)` command substitution.
4. **Level 4**: You added `PasswordAuthentication no` at the bottom of `/etc/ssh/sshd_config`, yet password login still works. Why?
   - *Answer*: `sshd_config` uses **first-match-wins** semantics, and Debian 12 places `Include /etc/ssh/sshd_config.d/*.conf` near the top; an earlier drop-in (e.g., cloud-init's `50-cloud-init.conf`) sets `PasswordAuthentication yes` first.
5. **Level 5**: How can you prove using `strace` which exact config file or library a failing binary is trying to open?
   - *Answer*: `strace -f -e trace=openat <command>` traces every `openat()` syscall and its return value (`ENOENT` or `EACCES`).

---

## N. Practical Challenge

Write a POSIX-compliant Bash script `/usr/local/sbin/fleet-health.sh` (owned by `root:adm`, mode `0750`, installed with `install`) that outputs:
- FQDN (`hostnamectl --static`), kernel version (`uname -r`), timezone (`timedatectl show --property=Timezone --value`), uptime, root filesystem usage %, and active status of `ssh` and `systemd-journald`.
Verify it runs cleanly without errors and take a Proxmox snapshot `m01-foundation` on all 6 VMs.

---

## O. Acceptance Criteria

- [ ] All 6 VMs have unique FQDNs (`fw`, `int-mail`, `web-lb`, `web-01`, `web-02`, `client` `.nusantara.id`) and `Asia/Jakarta` timezone.
- [ ] `lksadmin` exists on all 6 VMs with `sudo` + `adm` membership and Ed25519 key login verified.
- [ ] `PermitRootLogin no` and `PasswordAuthentication no` are active and verified via `sshd -T`.
- [ ] Persistent `/var/log/journal` is active on all 6 VMs.

---

## P. Further Reading

- Debian Administrator's Handbook — *The Debian Package Management System*: `https://debian-handbook.info/`
- Linux `man` pages: `syscalls(2)`, `systemd.unit(5)`, `sshd_config(5)`, `journalctl(1)`, `hostnamectl(1)`, `timedatectl(1)`, `bash(1)`, `chmod(1)`
- Filesystem Hierarchy Standard (FHS 3.0): `https://refspecs.linuxfoundation.org/FHS_3.0/fhs/index.html`
