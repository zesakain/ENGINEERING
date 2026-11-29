# B1: Linux Architecture, Filesystem Hierarchy, and Shell Internals

> **Module Status:** `Drafting` | **Domain:** B — Linux Fundamentals and Kernel Internals | **Prerequisites:** Domain A (Computing & OS Foundations)

---

## 1. Introduction and Problem Definition

A modern general-purpose computer must multiplex finite physical hardware—CPUs, volatile RAM, block storage, and network interfaces—across hundreds of concurrent, mutually untrusting programs while providing a stable, portable programming and operator interface. Without an operating system kernel enforcing hardware-backed privilege boundaries, any application bug or malicious instruction could overwrite kernel memory, corrupt disk blocks, or monopolize CPU cores. Conversely, without a well-structured userspace environment and command interpreter, operators and automation pipelines would have no composable mechanism to inspect state, orchestrate processes, or manage configuration.

Linux solves this dual problem through a strict **monolithic-yet-modular kernel** paired with a **POSIX-compliant userspace** (primarily GNU coreutils and the Bourne-Again Shell, `bash`). The kernel arbitrates all hardware access in privileged ring 0 (on x86_64) or EL1 (on ARM64), exposing a narrow **system call (syscall) ABI** to unprivileged userspace processes running in ring 3 / EL0. Userspace tools and shells translate human intent and automation scripts into sequences of `fork()`, `execve()`, `openat()`, `read()`, `write()`, and `wait4()` syscalls.

### Why This Problem Exists and Alternatives

- **Unikernels / Bare-metal embedded firmware:** Eliminate the kernel/userspace boundary for minimal latency, at the cost of losing multi-process isolation, dynamic tooling, and interactive administration.
- **Microkernels (e.g., MINIX 3, seL4, QNX):** Push device drivers and filesystems into unprivileged userspace servers communicating via IPC. This minimizes the trusted computing base (TCB) but introduces context-switch and IPC overhead compared to Linux's monolithic in-kernel VFS and driver model.
- **Proprietary Unix / Windows NT:** Solve the same multiplexing problem with different ABIs (e.g., Win32/NT native API), different filesystem semantics (drive letters and ACLs vs. single rooted VFS tree), and different administrative shells (PowerShell object pipelines vs. POSIX byte-stream pipelines).

---

## 2. History and Terminology

### Historical Evolution

1. **1969–1973 (UNIX at Bell Labs):** Ken Thompson and Dennis Ritchie developed UNIX in C, establishing foundational philosophies: *everything is a file* (uniform I/O abstraction), *small sharp tools* connected via byte streams, and hierarchical directories.
2. **1983 (GNU Project):** Richard Stallman launched the GNU ("GNU's Not Unix") Project to build a completely free Unix-like userspace—producing `gcc`, `glibc`, `coreutils`, and `bash` (written by Brian Fox in 1989 as a free replacement for the Bourne shell `sh`).
3. **1988–1990 (POSIX — IEEE Std 1003.1):** Standardized the C API, shell command language, and utility semantics so software could be portable across Unix variants.
4. **1991 (Linux Kernel 0.01):** Linus Torvalds released a free monolithic Unix-like kernel for Intel 80386, licensed under GPLv2, which combined with GNU userspace to form complete GNU/Linux operating systems.
5. **1993–1994 (Debian, Slackware, Red Hat, FHS):** Distributions emerged to package the kernel, GNU toolchain, and init systems into coherent, upgradeable OS releases. The Filesystem Hierarchy Standard (FHS, originally FSSTND in 1994) standardized directory layouts across distributions.

### Canonical Vocabulary

| Term | Expansion / Definition |
| :--- | :--- |
| **Kernel Space** | Privileged execution mode (CPU ring 0 / supervisor mode) where the kernel has unrestricted access to physical memory, MMU page tables, and hardware I/O. |
| **Userspace** | Unprivileged execution mode (CPU ring 3 / user mode) where processes run in isolated virtual address spaces and must invoke syscalls for OS services. |
| **ABI** | *Application Binary Interface* — machine-level contract (register usage, calling conventions, syscall numbers, struct layouts) between compiled userspace binaries and the kernel. |
| **POSIX** | *Portable Operating System Interface* (IEEE Std 1003.1) — standard defining OS APIs, shell grammar, and core utility behavior. |
| **GNU Coreutils** | *GNU Core Utilities* — canonical suite providing `ls`, `cp`, `mv`, `rm`, `stat`, `chmod`, `cat`, etc. |
| **FHS** | *Filesystem Hierarchy Standard* — specification (maintained by the Linux Foundation) defining `/etc`, `/var`, `/usr`, `/opt`, `/run`, and other top-level directories. |
| **Builtin** | A command implemented directly inside the shell binary (e.g., `cd`, `export`, `echo`, `exec`, `exit`) that executes without spawning a child process. |
| **Exit Status** | An 8-bit unsigned integer (`0`–`255`) returned by a terminating process to its parent via `wait4()`/`waitid()`. `0` denotes success; non-zero denotes failure. |

---

## 3. Fundamentals

### 3.1 The Linux Philosophy

- **Single Rooted Namespace:** Unlike Windows drive letters (`C:\`, `D:\`), Linux mounts all local disks, network shares, and virtual kernel filesystems into a single tree rooted at `/`.
- **Text Streams as Universal Interface:** Utilities read from standard input (`fd 0`), write data to standard output (`fd 1`), and emit diagnostics to standard error (`fd 2`), enabling arbitrary composition via pipes (`|`).
- **Configuration in Plain Text:** System state and policy reside in human-readable, version-controllable files under `/etc` rather than an opaque binary registry.
- **Separation of Mechanism and Policy:** The kernel provides mechanisms (syscalls, namespaces, permissions); userspace distributions and administrators define policy (init units, shell profiles, package layout).

### 3.2 Kernel vs. Userspace Boundary

Every userspace program—from `bash` to `nginx`—links against the C standard library (`glibc` on Debian/RHEL, `musl` on Alpine). When a program calls `open("/etc/passwd", O_RDONLY)`, `glibc` places the syscall number (`__NR_openat` on x86_64) and arguments into CPU registers (`rax`, `rdi`, `rsi`, `rdx`, `r10`, `r8`, `r9`) and executes the `syscall` instruction. The CPU traps into kernel mode, executes `entry_SYSCALL_64`, validates pointers and permissions, performs the VFS lookup, and returns a file descriptor (or `-errno`) via `sysretq`.

### 3.3 Filesystem Hierarchy Standard (FHS 3.0)

Modern distributions (Debian 12+, Ubuntu 22.04+, RHEL 8/9, Rocky/AlmaLinux 8/9) implement **UsrMerge**, where `/bin`, `/sbin`, `/lib`, and `/lib64` are symbolic links into `/usr/bin`, `/usr/sbin`, `/usr/lib`, and `/usr/lib64`.

| Directory | Purpose & Lifecycle | Mount / Persistence Characteristics |
| :--- | :--- | :--- |
| **`/`** | Root of the VFS hierarchy; must contain everything needed to boot and mount other filesystems. | Persistent block/NVMe storage (or overlay/initramfs during early boot). |
| **`/etc`** | Host-specific static system configuration (plain text files, symlinks). No architecture-specific binaries. | Persistent; backed up and managed by configuration management. |
| **`/usr`** | Shareable, read-only-capable OS userland: binaries (`/usr/bin`), admin binaries (`/usr/sbin`), libraries (`/usr/lib`), docs (`/usr/share`), local builds (`/usr/local`). | Persistent; can be mounted read-only in hardened appliances. |
| **`/var`** | Variable data modified during normal operation: logs (`/var/log`), package caches (`/var/cache`), mail/print spools (`/var/spool`), databases (`/var/lib`). | Persistent; frequently placed on a separate partition/LV to prevent log floods from filling `/`. |
| **`/opt`** | Add-on third-party application packages installed outside distro package trees (e.g., `/opt/vendor/app`). | Persistent. |
| **`/run`** | Volatile runtime state since last boot: PID files, UNIX domain sockets, systemd runtime state, lock files. Replaces legacy `/var/run`. | **`tmpfs` (RAM-backed)**; cleared automatically on every reboot. |
| **`/tmp`** | Temporary files created by applications and users (sticky bit `1777`). | Disk-backed or `tmpfs` (default `tmpfs` on Fedora/RHEL 10/systemd-default; disk on Debian unless `tmp.mount` enabled). |
| **`/boot`** | Bootloader configs (`/boot/grub`), Linux kernel images (`vmlinuz-*`), `initramfs` images. | Persistent; often a separate `ext4`/`xfs` (and `/boot/efi` `vfat`) partition. |

### 3.4 Linux Distribution Families

| Dimension | Debian / Ubuntu (`dpkg` / `apt`) | RHEL / Rocky / AlmaLinux (`rpm` / `dnf`) |
| :--- | :--- | :--- |
| **Release Model** | Debian Stable (2-year cycle, conservative); Ubuntu LTS (2-year cycle, 5-year standard support). | RHEL / clones (3-year major cycle, 10-year lifecycle with ABI stability). |
| **Package Format & Manager** | `.deb` archives; low-level `dpkg`, high-level `apt` / `apt-get`. | `.rpm` archives; low-level `rpm`, high-level `dnf` (formerly `yum`). |
| **Service Activation on Install** | Packages typically **auto-enable and start** services immediately upon installation (`policy-rc.d` overrides). | Packages install unit files **disabled** by default; administrator must explicitly run `systemctl enable --now`. |
| **Mandatory Access Control** | **AppArmor** enabled by default. | **SELinux** in `enforcing` mode by default. |
| **Network Configuration** | `/etc/network/interfaces` (Debian) or **Netplan** (`/etc/netplan/*.yaml` on Ubuntu) -> `systemd-networkd` / `NetworkManager`. | **NetworkManager** (`/etc/NetworkManager/system-connections/*.nmconnection` keyfiles). |
| **Admin Group (`sudo`)** | `sudo` group. | `wheel` group. |

---

## 4. Architecture

```mermaid
flowchart TB
    subgraph Userspace["Userspace (Ring 3 / EL0)"]
        CLI["Interactive Terminal / Script"]
        BASH["GNU Bash (Parser, Expander, Job Control)"]
        CORE["GNU Coreutils (ls, stat, cp, ...)"]
        GLIBC["C Standard Library (glibc)"]
        CLI --> BASH
        BASH -->|fork + execve| CORE
        BASH -->|builtins / syscalls| GLIBC
        CORE --> GLIBC
    end

    subgraph Kernel["Linux Kernel (Ring 0 / EL1)"]
        SYSCALL["Syscall Dispatcher (entry_SYSCALL_64)"]
        VFS["Virtual File System (VFS)"]
        PROC["Process & Scheduler (CFS/EEVDF)"]
        MM["Memory Manager (Virtual Memory / Page Cache)"]
        DRV["Device Drivers & Block/Net Subsystems"]
        GLIBC -->|"syscall instruction"| SYSCALL
        SYSCALL --> VFS
        SYSCALL --> PROC
        SYSCALL --> MM
        VFS --> DRV
    end

    HW["Physical Hardware (CPU, RAM, NVMe, NIC)"]
    DRV --> HW
```

### Shell Execution Architecture

When you type a command into `bash`, the shell operates as a **Read-Eval-Print Loop (REPL)** combined with a POSIX job controller:
1. **Interactive vs. Non-Interactive:** An interactive shell reads from a TTY (`isatty(0) == 1`), enables line editing (`readline`), job control (`set -m`), and aliases. A non-interactive shell (running a script) disables job control and alias expansion by default.
2. **Login vs. Non-Login:** A login shell (invoked with `argv[0]` starting with `-`, e.g., `-bash`, or `--login`) initializes the session environment by reading `/etc/profile` and user login profiles before spawning subshells.

---

## 5. Internal Mechanisms

### 5.1 Bash Command-Line Parsing Order

Understanding the **exact order** in which `bash` parses and expands a command line is critical to preventing quoting bugs, command-injection vulnerabilities, and unexpected globbing. Bash processes every simple command in the following strict sequence:

```
Raw Input Line
  │
  ▼
1. Tokenization & Quoting Removal Planning
   - Splits input on metacharacters (space, tab, |, &, ;, (, ), <, >)
   - Identifies reserved words (if, while, case) and operators
   - Respects single quotes '...' (literal), double quotes "..." (allows $, `, \), and backslash \
  │
  ▼
2. Alias Expansion (interactive shells by default)
   - First word of simple command checked against alias table
  │
  ▼
3. Brace Expansion          {a,b} -> a b ; {1..3} -> 1 2 3
  │
  ▼
4. Tilde Expansion          ~ -> $HOME ; ~user -> /home/user
  │
  ▼
5. Parameter & Variable Expansion   $VAR, ${VAR:-default}
  │
  ▼
6. Command Substitution     $(cmd) or `cmd` (runs in subshell, strips trailing newlines)
  │
  ▼
7. Arithmetic Expansion     $((1 + 2))
  │
  ▼
8. Word Splitting           Splits unquoted results of steps 5, 6, 7 using $IFS
  │                         (Note: spaces inside "..." are NOT split!)
  ▼
9. Pathname Expansion (Globbing)    *, ?, [...] matched against filesystem
  │
  ▼
10. Quote Removal           Strips unescaped ', ", \ delimiters
  │
  ▼
11. Redirection Setup       Opens files/pipes for <, >, >>, 2>&1 (in child process)
  │
  ▼
12. Command Execution
    - Special builtin / Shell function / Regular builtin / Hash table / $PATH lookup
    - External binary: fork() -> dup2() redirections -> execve(path, argv, envp)
```

> [!IMPORTANT]
> Notice that **Brace Expansion** (step 3) happens *before* **Variable Expansion** (step 5), so `{1..$N}` does **not** work in Bash. Conversely, **Word Splitting** (step 8) and **Globbing** (step 9) happen *after* variable expansion, which is why unquoted `$var` containing spaces or `*` causes catastrophic bugs—always double-quote `"$var"`.

### 5.2 Environment Variables vs. Shell Variables

- **Shell variables** (`FOO=bar`) exist only in the current shell process's heap.
- **Exported environment variables** (`export FOO=bar`) are placed into the `char *envp[]` array passed to `execve(pathname, argv, envp)` whenever the shell forks and executes a child process.
- A child process **cannot** modify the parent shell's environment variables (this is why `cd` and `export` must be shell builtins rather than external `/usr/bin/cd` binaries).
- Inspecting another running process's initial environment: `/proc/<PID>/environ` (null-byte delimited; inspect with `tr '\0' '\n' < /proc/<PID>/environ`).

### 5.3 Exit Codes and Signal Termination

When a process terminates via `exit(status)` or `_exit(status)`, the kernel stores the exit code in the process's `task_struct` until the parent calls `wait4()`.
- **`0`**: Success.
- **`1`–`125`**: Command-specific failure (conventionally `1` general error, `2` misuse of shell builtins / CLI syntax error).
- **`126`**: Command found in `$PATH`, but not executable (`EACCES` or `ENOEXEC`).
- **`127`**: Command not found (`ENOENT`).
- **`128 + N`**: Process was terminated by signal `N` (e.g., `130` = `128 + 2` for `SIGINT`/Ctrl+C; `137` = `128 + 9` for `SIGKILL`; `143` = `128 + 15` for `SIGTERM`).

---

## 6. Dependencies

A functional Linux CLI and userspace environment depends on:
1. **Linux Kernel (`vmlinuz`)**: Provides `execve`, `fork`/`clone`, `pipe2`, `openat`, `statx`, and VFS mount namespace.
2. **Dynamic Linker & C Library (`ld-linux-x86-64.so.2`, `libc.so.6` from `glibc`)**: Dynamically linked binaries (`bash`, `ls`, `stat`) fail with `ENOENT` from `execve` if the ELF interpreter (`PT_INTERP`) is missing.
3. **GNU `coreutils` & `bash` packages**: Provide POSIX utilities and the default interactive/script interpreter (`/bin/sh` is `dash` on Debian/Ubuntu for faster script startup, and `bash` on RHEL-family).
4. **Terminal Database (`ncurses-base` / `terminfo`)**: Required for `TERM=xterm-256color` cursor control, `clear`, and `readline` line editing.
5. **Locale Data (`locales` / `glibc-langpack-en`)**: Governs sorting order (`LC_COLLATE`), character encoding (`UTF-8`), and error message translation.

---

## 7. Command-Line Interface

### 7.1 `bash` (GNU Bourne-Again Shell)

1. **Binary identity**: `/usr/bin/bash` (symlinked from `/bin/bash`); package `bash` (both Debian/Ubuntu and RHEL-family).
2. **Purpose & problem solved**: POSIX-superset command interpreter and scripting language for interactive administration and process orchestration.
3. **Syntax grammar**: `bash [GNU long options] [options] [command_string | file] [arg ...]`
4. **Options & modifiers**:
   - `-c string`: Execute commands from `string` (non-interactive).
   - `-l` / `--login`: Act as a login shell (sources `/etc/profile`).
   - `-i`: Force interactive mode.
   - `-x` (`set -x`): Xtrace; print each expanded command to `stderr` prefixed by `$PS4` before execution.
   - `-e` (`set -e`): Errexit; abort script on non-zero simple command status (with documented exceptions in `if`/`while`/`||`).
   - `-u` (`set -u`): Nounset; treat unset variables as errors.
   - `-o pipefail`: Pipeline returns the exit status of the rightmost failing command rather than the last command.
5. **Input**: Interactive TTY, script file path, `stdin` (when no file/`-c` given), and environment variables (`PATH`, `IFS`, `HOME`, `PS1`, `BASH_ENV`).
6. **Output**: `stdout` from builtins/subcommands; `stderr` for syntax errors, `set -x` traces, and job control messages.
7. **Side effects**: Spawns child processes, mutates working directory (`cd`), opens/truncates files via redirections, writes command history (`~/.bash_history` on exit).
8. **Permissions**: Runs as invoking user's UID/GID; refuses to source certain environment variables (`BASH_ENV`, `ENV`) when running with elevated effective UID (`euid != uid`).
9. **Exit status**: Returns exit status of the last command executed; `0` if no commands executed; `2` on syntax error; `126`/`127` on execution failure.
10. **Verification**: `echo "$BASH_VERSION"`, `echo $-` (active shell flags), `type -a <cmd>` (resolution order), `declare -p VAR`.
11. **Error diagnosis**:
    - `bash: foo: command not found` → `$PATH` missing directory or binary not installed (`exit 127`).
    - `bash: ./script.sh: Permission denied` → Missing `+x` bit or filesystem mounted `noexec` (`exit 126`).
    - `bash: ./script.sh: /bin/bash^M: bad interpreter: No such file or directory` → CRLF Windows line endings (`\r\n`) in shebang.
12. **Discovery**: `help <builtin>` (for builtins like `help set` or `help test`), `man bash`, `info bash`, `type <cmd>`.
13. **Distribution/version notes**: On Debian/Ubuntu, `/bin/sh` points to `dash` (strictly POSIX, faster, no `[[ ]]` or arrays). On RHEL/Rocky/AlmaLinux, `/bin/sh` is a symlink to `bash` (running in POSIX mode when invoked as `sh`).

### 7.2 `ls` (List Directory Contents)

1. **Binary identity**: `/usr/bin/ls`; package `coreutils` (GNU Coreutils).
2. **Purpose & problem solved**: Inspects directory entries (`getdents64`) and file metadata (`statx`) in human- or script-readable form.
3. **Syntax grammar**: `ls [OPTION]... [FILE]...`
4. **Options & modifiers**:
   - `-l`: Long listing (type, permissions, link count, owner, group, size, mtime, name).
   - `-a` / `-A`: Include dotfiles (`.`, `..` with `-a`; omit `.`, `..` with `-A`).
   - `-i`: Print inode number.
   - `-d`: List directory entry itself rather than its contents.
   - `-h`: Human-readable sizes (`1K`, `234M`, `2G`).
   - `-t` / `-S` / `-r`: Sort by mtime / size / reverse order.
   - `-Z`: Display SELinux security context (RHEL-family / SELinux-enabled kernels).
5. **Input**: Positional file/directory arguments (defaults to `.`), `LS_COLORS` / `TIME_STYLE` env vars.
6. **Output**: Formatted columns or long lines to `stdout`; `stderr` for inaccessible paths.
7. **Side effects**: None (read-only metadata inspection; may update `atime` on directory if not `relatime`/`noatime`).
8. **Permissions**: Requires `r` (read) on a directory to list filenames; requires `x` (execute/traverse) on a directory to `stat` inodes for `-l`.
9. **Exit status**: `0` if OK; `1` if minor problems (e.g., cannot access subdirectory); `2` if serious trouble (e.g., invalid option or inaccessible CLI argument).
10. **Verification**: Cross-check with `stat <file>` or `find <dir> -maxdepth 1 -ls`.
11. **Error diagnosis**: `ls: cannot access 'foo': No such file or directory` (broken symlink or missing path); `?????????` in `-l` output indicates `r` permission without `x` permission on the parent directory.
12. **Discovery**: `ls --help`, `man 1 ls`, `info coreutils 'ls invocation'`.
13. **Distribution/version notes**: Aliases differ—Debian often leaves `ls` unaliased or minimal in `/etc/skel/.bashrc`; RHEL aliases `ls='ls --color=auto'`.

### 7.3 `stat` (Display File or Filesystem Status)

1. **Binary identity**: `/usr/bin/stat`; package `coreutils` (GNU Coreutils).
2. **Purpose & problem solved**: Exposes exact kernel inode metadata (`statx()` syscall) or filesystem metadata (`statfs()` syscall) without the ambiguity of `ls` formatting.
3. **Syntax grammar**: `stat [OPTION]... FILE...`
4. **Options & modifiers**:
   - `-L` / `--dereference`: Follow symbolic links and report target metadata instead of the symlink itself.
   - `-f` / `--file-system`: Display filesystem status (`statfs`) instead of file status (block size, free blocks, inodes, FS type).
   - `-c FORMAT` / `--format=FORMAT`: Custom format string (e.g., `-c '%a %U:%G %i %n'` for octal mode, owner:group, inode, name).
   - `--printf=FORMAT`: Like `-c` but interprets `\n`, `\t` escapes and omits trailing newline.
5. **Input**: File/directory paths (cannot read paths from `stdin` without `xargs`).
6. **Output**: Multi-line metadata report (Size, Blocks, IO Block, Device, Inode, Links, Access/Uid/Gid, Context, Access/Modify/Change/Birth timestamps) to `stdout`.
7. **Side effects**: None (read-only).
8. **Permissions**: Requires `x` (search/traverse) permission on all parent directories leading to `FILE`; does **not** require `r` on `FILE` itself.
9. **Exit status**: `0` on success; `1` on any error (e.g., `ENOENT`, `EACCES`).
10. **Verification**: Compare inode and timestamps against `ls -li --full-time` or `debugfs` (for ext4).
11. **Error diagnosis**: `stat: cannot statx 'file': Permission denied` → Missing `x` bit on an ancestor directory.
12. **Discovery**: `stat --help`, `man 1 stat`, `man 2 statx`.
13. **Distribution/version notes**: Linux `stat` (GNU coreutils) uses `-c` for format; macOS/BSD `stat` uses `-f` for format (a classic cross-platform scripting trap).

---

## 8. Configuration Language: Shell Startup & Environment Files

### 8.1 Purpose & Parser
Read directly by `bash` (and `pam_env.so` for `/etc/environment`) during session initialization to set `PATH`, `UMASK`, `PS1`, aliases, and functions.

### 8.2 Lexical & Syntactic Structure
- **Line-oriented POSIX shell script** (`/etc/profile`, `/etc/profile.d/*.sh`, `~/.bash_profile`, `~/.bashrc`, `/etc/bash.bashrc` or `/etc/bashrc`):
  - Comments begin with `#` (outside quotes).
  - Assignments: `NAME=VALUE` (no spaces around `=`).
  - Conditionals: `if [ -d "$HOME/bin" ]; then ... fi`.
- **Key-value environment file** (`/etc/environment`, parsed by `pam_env.so`, **not** by `bash`):
  - Strictly `KEY=VALUE` or `KEY="VALUE"`; **no** variable expansion (`$PATH`), **no** `export` keyword, **no** shell conditionals.

### 8.3 Data Types & Primitives
All shell variables are strings by default (unless declared with `declare -i` for integer arithmetic or `declare -a` / `declare -A` for indexed/associative arrays). Colon-delimited lists (`PATH=/usr/local/bin:/usr/bin`) are standard for search paths.

### 8.4 Scope & Precedence (Startup Order)

```mermaid
flowchart LR
    A["Login Shell (-bash)"] --> B["/etc/profile"]
    B --> C["/etc/profile.d/*.sh"]
    C --> D{"First found in ~:"}
    D --> E["~/.bash_profile"]
    D --> F["~/.bash_login"]
    D --> G["~/.profile"]
    E -->|"usually sources"| H["~/.bashrc"]
    H -->|"usually sources"| I["/etc/bashrc or /etc/bash.bashrc"]

    J["Interactive Non-Login Shell (bash)"] --> H
```

- **Non-interactive shell** (e.g., `bash script.sh`): Reads **none** of the above; only reads the file specified in `$BASH_ENV` if set.
- **Precedence**: Later assignments overwrite earlier ones; user files (`~/.bashrc`) override system-wide files (`/etc/profile`).

### 8.5 Validation & Error Behavior
- Syntax validation: `bash -n /etc/profile` (parses without executing).
- **Error behavior**: A syntax error in `/etc/profile` or `~/.bashrc` prints to `stderr` and aborts sourcing that file, potentially leaving `PATH` incomplete, though the login shell still starts (fail-open for interactive recovery). A stray `exit 1` in `~/.bashrc` will immediately terminate SSH/login sessions!

---

## 9. Installation and Implementation

On any minimal Linux system, `bash` and `coreutils` are part of the base OS image (`Essential: yes` on Debian; `@core` group on RHEL). However, setting up a deterministic, FHS-compliant environment for a custom application or operator account illustrates manual implementation:

```bash
# 1. Create FHS-compliant directories for a custom tool
sudo mkdir -p /opt/sea-tools/bin /etc/sea-tools /var/log/sea-tools
sudo chown root:root /opt/sea-tools /etc/sea-tools
sudo chmod 0755 /opt/sea-tools /opt/sea-tools/bin /etc/sea-tools
sudo chmod 0750 /var/log/sea-tools

# 2. Deploy a system-wide PATH extension via /etc/profile.d/ (works on both Debian and RHEL)
sudo tee /etc/profile.d/sea-tools.sh >/dev/null <<'EOF'
# Add SEA custom tools to PATH if not already present
case ":${PATH}:" in
    *:"/opt/sea-tools/bin":*) ;;
    *) export PATH="/opt/sea-tools/bin:${PATH}" ;;
esac
EOF
sudo chmod 0644 /etc/profile.d/sea-tools.sh
```

**Distribution Differences:**
- **Debian/Ubuntu:** System-wide interactive bash defaults live in `/etc/bash.bashrc`. Package installation uses `apt-get update && apt-get install -y coreutils bash`.
- **RHEL/Rocky/AlmaLinux:** System-wide interactive bash defaults live in `/etc/bashrc`. Package installation uses `dnf install -y coreutils bash`.

---

## 10. Verification and Validation

Prove that the shell, FHS layout, and environment configuration work as expected:

```bash
# 1. Verify shell identity and POSIX/Bash mode
readlink -f /bin/sh          # /usr/bin/dash (Debian) or /usr/bin/bash (RHEL)
bash --version | head -n 1

# 2. Validate shell configuration syntax before sourcing
bash -n /etc/profile.d/sea-tools.sh

# 3. Verify login shell environment propagation
bash -l -c 'echo "$PATH" | tr ":" "\n" | grep -x "/opt/sea-tools/bin"'

# 4. Verify FHS /run is tmpfs-backed
findmnt -n -o FSTYPE,OPTIONS /run
# Expected: tmpfs rw,nosuid,nodev,noexec,...
```

---

## 11. Troubleshooting

### 10-Step Structured Engineering Diagnostic Method

1. **Define the exact symptom:** Distinguish "command not found" (`127`) from "permission denied" (`126`) or wrong behavior.
2. **Check the exit code:** Inspect `$?` immediately (`echo $?` or `PIPESTATUS[@]` for pipelines).
3. **Verify command resolution:** Run `type -a <cmd>` to see if an alias, function, builtin, or unexpected binary in `$PATH` is shadowing the expected executable.
4. **Inspect the environment:** Check `env`, `$PATH`, `$IFS`, and `$LANG`/`$LC_ALL`.
5. **Trace Bash expansion:** Re-run with `bash -x script.sh` (or `PS4='+${BASH_SOURCE}:${LINENO}: ' bash -x`) to observe post-expansion arguments.
6. **Verify file & directory metadata:** Use `stat <file>` and `namei -l <path>` to check permissions (`+x`), ownership, and symlink targets along the entire path.
7. **Check dynamic linker & ELF interpreter:** Run `ldd $(command -v <cmd>)` and `file $(command -v <cmd>)` to rule out missing shared libraries or wrong CPU architecture.
8. **Inspect mount options:** Run `findmnt -T <path>` to check for `noexec` or `ro` mount flags.
9. **Check `/etc/profile` and user rc files:** Test with a clean environment (`env -i PATH=/usr/bin:/bin bash --norc --noprofile`) to isolate broken startup scripts.
10. **Trace syscalls if still opaque:** Use `strace -f -e trace=execve,openat,statx <cmd>` to see the exact kernel error (`ENOENT`, `EACCES`, `ENOEXEC`).

### Common Failure Modes

| Symptom | Root Cause | Diagnostic & Fix |
| :--- | :--- | :--- |
| `bash: foo: command not found` | Binary missing or directory absent from `$PATH`. | `type -a foo`; add directory to `$PATH` or install package. |
| `bad interpreter: No such file or directory` on valid script | Script has Windows CRLF (`\r\n`) line endings; kernel looks for `/bin/bash\r`. | `file script.sh` shows `CRLF`; fix with `sed -i 's/\r$//' script.sh` or `dos2unix`. |
| Loop `for f in $(ls *.txt)` breaks on filenames with spaces | Word splitting (`$IFS`) splits on spaces after command substitution. | Never parse `ls`; use globbing directly: `for f in ./*.txt; do ... "$f" ...; done`. |
| `No space left on device` when `df -h` shows free space | Filesystem ran out of **inodes** (`df -i` at 100%) or deleted-but-open files. | Check `df -i` and `lsof +L1`. |

---

## 12. Security

- **Command Injection via Unquoted Variables & `eval`:** Unquoted `$input` undergoes word splitting and globbing; passing untrusted input to `eval`, `bash -c "$input"`, or unquoted `[ $a = $b ]` allows arbitrary code execution. Always use `"$var"` and `[[ ... ]]` in Bash.
- **Unsafe `$PATH` Entries:** Never include `.` (current directory) or world-writable directories (`/tmp`) in `$PATH`, especially for `root`. An attacker could drop a malicious `ls` binary in `/tmp`.
- **Shebang & Script Hardening:** Production Bash scripts must begin with `#!/usr/bin/env bash` (or `#!/bin/bash`) and `set -euo pipefail` (with `IFS=$'\n\t'` where appropriate), and use `--` before positional filename arguments (`rm -- "$file"`) so filenames starting with `-` are not parsed as options.
- **Secrets in Environment Variables & CLI Arguments:** Passing passwords via CLI flags (`curl -u user:pass`) exposes them in `ps aux` and `/proc/<PID>/cmdline` to any local user (unless `hidepid=2` is mounted on `/proc`). Exporting secrets to `env` exposes them in `/proc/<PID>/environ` to processes with the same UID. Prefer file descriptors or `0600` files.

---

## 13. Advanced Engineering

- **Zero-Fork Builtins & Performance:** In tight loops over millions of lines, spawning external binaries (`grep`, `sed`, `awk`, `basename`) per iteration incurs `fork()` + `execve()` overhead (~0.5–2 ms per spawn). Using Bash parameter expansion (`${path##*/}` instead of `basename`, `${var//old/new}` instead of `sed`) keeps execution inside the shell process.
- **Process Substitution (`<(cmd)`):** Uses `/dev/fd/N` (named pipes or anonymous pipes exposed via `/proc/self/fd/`) to pass the output of multiple commands as file arguments without temporary disk files: `diff -u <(sort a.txt) <(sort b.txt)`.
- **Read-Only `/usr` Appliances:** Designing systems where `/usr` is mounted `ro` (e.g., via `systemd` `ProtectSystem=strict`) enforces immutability of OS binaries while `/etc` and `/var` remain writable.

---

## 14. Practical Laboratories

### Lab B1.1: Bash Expansion Order, FHS Inspection, and Fault Injection

1. **Learning objective:** Observe Bash's exact parsing/expansion order, inspect FHS mount boundaries, and diagnose deliberately injected shell/PATH/CRLF faults.
2. **Required knowledge:** Sections 3, 5, 7, 8, and 11 of this module.
3. **Required environment:** Any Debian 12 / Ubuntu 24.04 or RHEL 9 / Rocky 9 VM or container with `bash`, `coreutils`, and `strace`.
4. **System topology:** Single-host Linux userspace (`bash` -> `glibc` -> Linux kernel VFS).
5. **Naming plan:** Working directory `/tmp/sea-lab-b1` (non-persistent scratch) and `/opt/sea-tools/bin` (from Section 9).
6. **Initial conditions:** Standard unprivileged user account with `sudo` access.
7. **Tasks:**
   - **Task A (Expansion order):** Run `N=3; echo {1..$N}` vs `eval echo {1..$N}` vs `seq 1 "$N"`. Document why `{1..$N}` prints literally.
   - **Task B (Word splitting & quoting):** Create a file named `my report.txt` (`touch "/tmp/sea-lab-b1/my report.txt"`). Run `f="my report.txt"; ls -l $f` vs `ls -l "$f"`.
   - **Task C (Inode & stat inspection):** Create `/tmp/sea-lab-b1/orig` and symlink `link -> orig`. Compare `stat link` vs `stat -L link`.
   - **Task D (Fault injection):** Create `/tmp/sea-lab-b1/broken.sh` with CRLF endings (`printf '#!/bin/bash\r\necho ok\r\n' > broken.sh && chmod +x broken.sh`) and execute `./broken.sh`.
8. **Expected behavior:** Task A prints `{1..3}` literally on the first command. Task B fails on unquoted `$f` with two `No such file` errors. Task C shows `symbolic link` for `stat link` and `regular file` for `stat -L link`. Task D fails with `bad interpreter`.
9. **Verification commands & expected outputs:**
   - `stat -c '%F %i' /tmp/sea-lab-b1/link` -> `symbolic link <inode1>`
   - `stat -L -c '%F %i' /tmp/sea-lab-b1/link` -> `regular file <inode2>`
10. **Failure scenarios (Fault Injection):**
    - Fault 1: `chmod -x /tmp/sea-lab-b1/broken.sh` -> observe exit code `126`.
    - Fault 2: Prefix `PATH="/nonexistent:$PATH"` or clear `PATH=""` and invoke `ls` -> observe exit code `127`.
    - Fault 3: Remove `x` bit from `/tmp/sea-lab-b1` (`chmod 644 /tmp/sea-lab-b1`) while keeping `r`, then run `ls -l /tmp/sea-lab-b1` -> observe `?????????` metadata failure.
11. **Systematic troubleshooting guide:** Apply the 10-step method (Section 11): check `$?`, run `file` / `od -c`, run `stat` on parent directory, inspect `$PATH`.
12. **Cleanup and recovery:** `chmod 755 /tmp/sea-lab-b1 && rm -rf /tmp/sea-lab-b1`.
13. **Further experiments:** Test `bash -x` with `PS4='+${LINENO}: '` on a pipeline with `set -o pipefail` enabled vs disabled.

---

## 15. Assessment

| Level | Competency Question / Task | Expected Answer / Verification Criteria |
| :--- | :--- | :--- |
| **Level 1 (Recall)** | Which FHS directory holds volatile runtime PID files and sockets, and what filesystem type backs it? | `/run`, backed by `tmpfs` (RAM-backed, cleared on reboot). |
| **Level 2 (Comprehension)** | Why must `cd` and `export` be implemented as shell builtins rather than external binaries in `/usr/bin`? | External binaries run in a forked child process; a child cannot mutate its parent shell's working directory or `environ`. |
| **Level 3 (Application)** | Write a safe Bash loop over all `.log` files in `/var/log` that handles filenames containing spaces and leading dashes. | `for f in /var/log/*.log; do [ -e "$f" ] || continue; stat -- "$f"; done` |
| **Level 4 (Analysis)** | A script fails with `126` when invoked as `./deploy.sh`, even though `ls -l` shows `-rwxr-xr-x`. What are two possible root causes? | (1) Filesystem is mounted `noexec` (`findmnt -T .`); (2) ELF interpreter or shebang target is inaccessible/corrupt, or CRLF endings. |
| **Level 5 (Synthesis)** | Design a shell startup and `/opt` deployment layout for a multi-tenant Debian + RHEL fleet that guarantees scripts work identically regardless of `/bin/sh` differences. | Explicit `#!/usr/bin/env bash` shebangs, `set -euo pipefail`, `/etc/profile.d/*.sh` drop-ins (not editing `/etc/profile` directly), and `/opt/<app>` + `/etc/<app>` + `/var/log/<app>` FHS separation. |

---

## 16. References

1. **POSIX.1-2017 / IEEE Std 1003.1** — *Shell Command Language*: https://pubs.opengroup.org/onlinepubs/9699919799/utilities/V3_chap02.html
2. **GNU Bash Reference Manual** (Official Upstream): https://www.gnu.org/software/bash/manual/bash.html
3. **GNU Coreutils Manual** (`ls`, `stat`, `test`): https://www.gnu.org/software/coreutils/manual/coreutils.html
4. **Filesystem Hierarchy Standard (FHS) 3.0** (Linux Foundation): https://refspecs.linuxfoundation.org/FHS_3.0/fhs/index.html
5. **Linux `man-pages`**: `bash(1)`, `ls(1)`, `stat(1)`, `execve(2)`, `statx(2)`, `hier(7)`, `environ(7)`
6. **Debian Administrator's Handbook** & **Red Hat Enterprise Linux 9 Documentation** (Packaging & System Administration Guides)
