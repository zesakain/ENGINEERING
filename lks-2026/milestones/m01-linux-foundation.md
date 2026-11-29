# Milestone 01: Linux Foundation Across the 6-VM Fleet

## A. Learning Objective

By the end of this milestone, you will be able to:

1. Explain the Linux kernel/userspace boundary, system calls (`syscall` instruction), virtual filesystems (`/proc`, `/sys`, `/dev`), and the Filesystem Hierarchy Standard (FHS).
2. Manage processes, `systemd` units, service dependencies, and centralized `journald` logs across Debian 12 (Bookworm) systems.
3. Configure POSIX users, groups, file ownership (`chown`), and octal/symbolic permissions (`chmod`, `umask`, setuid/setgid/sticky bit) following least-privilege principles.
4. Administer Debian packages (`apt`, `dpkg`), Bash environment variables and quoting/parsing rules, OpenSSH key-based authentication, hostnames (`*.nusantara.id`), and `Asia/Jakarta` time synchronization across all six VMs (`101`–`106`).

---

## B. Prerequisites

- Completion of **Milestone 00**: All 6 Debian 12 Bookworm VMs (`100`–`105`: `fw`, `int-mail`, `web-lb`, `web-01`, `web-02`, `client`) booted with `baseline-clean` snapshots.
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

When the kernel finishes booting, it executes `/sbin/init` (symlinked to `/lib/systemd/systemd`) as **PID 1**. `systemd` mounts virtual filesystems, starts targets (`multi-user.target`), manages service units (`ssh.service`, `systemd-journald.service`), restarts failed daemons, and reaps orphaned zombie processes.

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
- **`apt`** (`apt-get` / `apt-cache`) fetches `Packages` index files from repositories, computes a dependency graph using a SAT/dependency solver, downloads `.deb` files to `/var/cache/apt/archives/`, and invokes `dpkg` in topological order.

---

## E. Architecture

```mermaid
flowchart TB
    subgraph US["Userspace (Ring 3)"]
        BASH["Bash Shell (PID 1042)"]
        SSHD["sshd.service"]
        APT["apt / dpkg"]
        SYSD["systemd (PID 1)"]
        JRNL["systemd-journald"]
    end

    subgraph SCI["System Call Interface (syscall / int 0x80)"]
        SC["openat() | read() | write() | execve() | clone() | socket()"]
    end

    subgraph KS["Linux Kernel Space (Ring 0)"]
        VFS["VFS Layer (ext4, procfs, sysfs, tmpfs)"]
        SCHED["CFS / EEVDF Process Scheduler"]
        MM["Virtual Memory Manager (Page Tables)"]
        NET["Network Stack (TCP/IP, Netfilter)"]
    end

    BASH --> SC
    SSHD --> SC
    APT --> SC
    SYSD --> SC
    JRNL --> SC
    SC --> VFS
    SC --> SCHED
    SC --> MM
    SC --> NET
```

---

## F. Terminology

| Term | Definition |
| :--- | :--- |
| **Syscall** | Controlled trap from Ring 3 userspace into Ring 0 kernel space to perform privileged I/O, process, or network operations. |
| **PID 1** | The initial userspace process (`systemd`) responsible for system initialization, service supervision, and orphan reaping. |
| **Inode** | Filesystem metadata structure storing ownership, permissions, timestamps, and block pointers for a file or directory. |
| **File Descriptor (FD)** | Per-process integer handle (`0`=stdin, `1`=stdout, `2`=stderr) referencing an open kernel file/socket description. |
| **Unit File** | Declarative `systemd` INI-style configuration (`/lib/systemd/system/*.service` or `/etc/systemd/system/*.service`). |
| **Journald** | `systemd`'s binary structured logging daemon storing indexed logs in `/var/log/journal/` or `/run/log/journal/`. |

---

## G. Command Anatomy

### Command 1: Permissions, Ownership & Service Inspection

```bash
sudo install -d -m 0750 -o root -g adm /var/log/nusantara && ls -ld /var/log/nusantara
```

| Token / Character | Category | Meaning & Kernel/Shell Effect |
| :--- | :--- | :--- |
| `sudo` | Binary | Setuid-root binary (`/usr/bin/sudo`); elevates EUID to `0` after checking `/etc/sudoers`. |
| `install` | Binary | `/usr/bin/install` — atomically creates directories/copies files with explicit mode/owner in one step. |
| `-d` | Short Flag | Directory mode (`mkdir` behavior). |
| `-m 0750` | Flag + Octal | Leading `0` = no special bits; `7` (`rwx`) owner, `5` (`r-x`) group, `0` (`---`) others. |
| `-o root` | Flag + User | Calls `chown()` syscall setting inode UID to `0` (`root`). |
| `-g adm` | Flag + Group | Sets inode GID to `adm` (system log-reading group on Debian). |
| `/var/log/nusantara` | Path Arg | `/` separates directory levels from root `/`. |
| `&&` | Shell Operator | Runs `ls` only if `install` returns exit code `0`. |
| `ls -ld` | Binary + Flags | `-l` (long inode metadata), `-d` (list directory itself, not its contents). |

- **Exit Code**: `0` on success; `1` on permission denied (`EACCES`) or invalid user/group.
- **Verification**: `stat /var/log/nusantara` confirms `Access: (0750/drwxr-x---) Uid: ( 0/ root) Gid: ( 4/ adm)`.
- **Rollback**: `sudo rmdir /var/log/nusantara`.

### Command 2: Bash Quoting, Pipelines & Environment Variables

```bash
hostnamectl set-hostname "fw.nusantara.id" && timedatectl set-timezone Asia/Jakarta && echo "Host: $HOSTNAME | TZ: $(cat /etc/timezone)"
```

| Token / Character | Meaning & Shell Parsing |
| :--- | :--- |
| `"fw.nusantara.id"` | Double quotes (`"..."`) preserve literal spaces/characters while still allowing `$VAR` and `$(...)` expansion (whereas single quotes `'...'` disable all expansion). |
| `$HOSTNAME` | Parameter expansion: Bash looks up `HOSTNAME` in its shell/environment table and substitutes its value *before* passing the string to `echo`. |
| `$(cat /etc/timezone)` | Command substitution: Bash runs `cat /etc/timezone` in a subshell, captures stdout, strips trailing newlines, and interpolates it into the double-quoted string. |
| `\|` (inside quotes) | Inside `"..."`, `|` is a **literal pipe character**, NOT a shell pipeline operator! Outside quotes (`cmd1 | cmd2`), `|` creates an anonymous kernel `pipe()` connecting `cmd1` stdout (FD 1) to `cmd2` stdin (FD 0). |

### Command 3: `journalctl` & `strace` Syscall Inspection

```bash
journalctl -u ssh.service -n 20 --no-pager -p warning..emerg
```

| Token | Meaning & Effect |
| :--- | :--- |
| `journalctl` | Queries indexed binary logs via `libsystemd`. |
| `-u ssh.service` | Filters by `_SYSTEMD_UNIT=ssh.service` metadata field. |
| `-n 20` | Shows last 20 log entries. |
| `--no-pager` | Writes directly to stdout instead of spawning `less`. |
| `-p warning..emerg` | Priority range (`..` = inclusive range from severity 4 `warning` to 0 `emerg`). |

---

## H. Configuration Anatomy

### 1. OpenSSH Daemon: `/etc/ssh/sshd_config` (and `/etc/ssh/sshd_config.d/*.conf`)

- **Location**: `/etc/ssh/sshd_config` (Debian 12 includes `/etc/ssh/sshd_config.d/*.conf` at the **top** of the main file, meaning **first-match-wins** precedence!).
- **Hardening Drop-in** (`/etc/ssh/sshd_config.d/10-lks-hardening.conf`):

```text
PermitRootLogin no
PasswordAuthentication no
PubkeyAuthentication yes
AllowGroups adm sudo
MaxAuthTries 3
```

| Directive | Data Type | Semantics |
| :--- | :--- | :--- |
| `PermitRootLogin` | `yes\|no\|prohibit-password` | Blocks direct root SSH logins; forces named user + `sudo` audit trail. |
| `PasswordAuthentication` | `yes\|no` | Disables password brute-forcing; requires Ed25519/RSA public keys. |
| `AllowGroups` | Space-separated list | Whitelists only members of `adm` or `sudo` groups. |

- **Validation**: `sudo sshd -t` (parses config and exits `0` if valid, non-zero with line number on syntax error).
- **Reload**: `sudo systemctl reload ssh.service` (sends `SIGHUP` to master `sshd` without dropping active SSH sessions).

### 2. APT Sources: `/etc/apt/sources.list`

- **Format**: `<type> <uri> <suite> <components...>`
  ```text
  deb http://deb.debian.org/debian bookworm main non-free-firmware
  deb http://security.debian.org/debian-security bookworm-security main non-free-firmware
  ```
- **Validation & Refresh**: `sudo apt-get update` (downloads `InRelease` GPG-signed manifests and verifies signatures against `/etc/apt/trusted.gpg.d/`).

---

## I. Guided Implementation

Perform these lessons across **all 6 VMs (`100`–`105`)**:

### Lesson 1: Standardized Hostnames, Timezone & Essential Tooling

1. **Understand**: Distributed logs and TLS/Kerberos/DNSSEC fail when clocks drift or hostnames collide.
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
2. **Deploy SSH Keys**: From your workstation/Proxmox host, copy your Ed25519 public key (`ssh-keygen -t ed25519`) to `/home/lksadmin/.ssh/authorized_keys` (`0700` on `.ssh`, `0600` on `authorized_keys`, owned by `lksadmin:lksadmin`).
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

Write a POSIX-compliant Bash script `/usr/local/sbin/fleet-health.sh` (owned by `root:adm`, mode `0750`) that outputs:
- FQDN, kernel version (`uname -r`), timezone, uptime, root filesystem usage %, and active status of `ssh` and `systemd-journald`.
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
- Linux `man` pages: `syscalls(2)`, `systemd.unit(5)`, `sshd_config(5)`, `journalctl(1)`, `bash(1)`, `chmod(1)`
- Filesystem Hierarchy Standard (FHS 3.0): `https://refspecs.linuxfoundation.org/FHS_3.0/fhs/index.html`
