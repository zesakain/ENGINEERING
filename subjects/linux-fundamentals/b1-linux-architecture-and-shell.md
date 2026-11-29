# B1: Linux Architecture, Filesystem Hierarchy, and Shell Internals

> **Module Status:** `Published` | **Domain:** B — Linux Fundamentals and Kernel Internals | **Prerequisites:** Domain A (Computing & OS Foundations)

---

## 1. Introduction and Problem Definition

A modern general-purpose computer must multiplex finite physical hardware—CPUs, volatile RAM, block storage, and network interfaces—across hundreds of concurrent, mutually untrusting programs while providing a stable, portable programming and operator interface. Without an operating system kernel enforcing hardware-backed privilege boundaries, any application bug or malicious instruction could overwrite kernel memory, corrupt disk blocks, or monopolize CPU cores. Conversely, without a well-structured userspace environment and command interpreter, operators and automation pipelines would have no composable mechanism to inspect state, orchestrate processes, or manage configuration.

Linux solves this dual problem through a strict **monolithic-yet-modular kernel** paired with a **POSIX-compliant userspace** (primarily GNU Coreutils and the Bourne-Again Shell, `bash`). The kernel arbitrates all hardware access in privileged ring 0 (on x86_64) or EL1 (on ARM64), exposing a narrow **system call (syscall) ABI** to unprivileged userspace processes running in ring 3 / EL0. Userspace tools and shells translate human intent and automation scripts into sequences of `fork()`/`clone()`, `execve()`, `openat()`, `read()`, `write()`, and `wait4()` syscalls.

### Why This Problem Exists and Engineering Trade-offs

| Architecture | Mechanism | Engineering Trade-off |
| :--- | :--- | :--- |
| **Linux (Monolithic + Loadable Modules)** | Kernel subsystems (VFS, scheduler, network stack, drivers) share ring 0 address space; drivers load dynamically as `.ko` modules. | **Pros:** Fast in-kernel data paths (zero IPC overhead between VFS and block drivers). **Cons:** A bug in a ring 0 driver can panic the entire kernel. |
| **Microkernels (MINIX 3, seL4, QNX)** | Only minimal IPC, scheduling, and address-space primitives run in ring 0; filesystems and drivers run as unprivileged userspace servers. | **Pros:** Tiny Trusted Computing Base (TCB); a driver crash does not crash the kernel. **Cons:** Frequent context switches and IPC marshaling overhead on I/O-heavy workloads. |
| **Unikernels / Bare-Metal Firmware** | Application and minimal library OS compile into a single ring 0 image. | **Pros:** Ultra-low latency and minimal attack surface. **Cons:** No multi-process isolation, no interactive shell, no dynamic runtime inspection. |
| **Windows NT / Proprietary Unix** | Hybrid kernel with Win32/NT native API, drive-letter namespaces (`C:\`), binary Registry, and object-pipeline shells (PowerShell). | **Pros:** Rich typed object pipelines. **Cons:** Less uniform across heterogeneous devices than POSIX byte streams and a single-rooted VFS tree. |

---

## 2. History and Technological Genealogy

### The Rebellion on the PDP-7: The Birth of Unix
In the mid-1960s, MIT, General Electric, and AT&T Bell Laboratories joined forces on an extraordinarily ambitious project called **Multics** (Multiplexed Information and Computing Service). Multics aimed to build a colossal public computing utility—a shared system that thousands of remote terminals could access like telephone service. But by 1969, Multics was collapsing under its own bureaucratic weight, massive complexity, and sluggish execution. Seeing the project stall, Bell Labs management pulled the plug.

Two computer scientists who had poured years into Multics—**Ken Thompson** and **Dennis Ritchie**—found themselves without an interactive development environment. Refusing to return to the dark ages of submitting physical punch cards to batch mainframes, Thompson found an abandoned Digital Equipment Corporation (DEC) PDP-7 minicomputer in a corner of Bell Labs. The PDP-7 was tiny: it had only 8 kilobytes of 18-bit magnetic core memory.

Where Multics had attempted to do everything inside one colossal, intricate monolith, Thompson and Ritchie chose the opposite path: simplicity, modularity, and elegance. They designed a compact operating system built around two radical ideas:
1. **Everything is a sequence of bytes**: Whether reading from a magnetic tape, a disk sector, a keyboard, or a teletype printer, the program uses the exact same I/O interface.
2. **Small, sharp tools**: Write individual programs that perform one task well, and let them talk to each other over byte streams.

Brian Kernighan jokingly dubbed their creation **UNICS** (Uniplexed Information and Computing Service)—a lighthearted pun on the emasculated simplicity of their one-user system compared to the bloated multiprocessor ambitions of Multics. Soon, the spelling settled into **UNIX**.

In 1972, to free Unix from the hardware constraints of the PDP-7, Dennis Ritchie created the **C programming language** on a newer PDP-11. In 1973, Thompson and Ritchie rewrote the Unix kernel in C. This was an unprecedented act of defiance against industry dogma: conventional wisdom dictated that operating systems had to be written in machine-specific assembly for performance. By writing the kernel in C, Unix became the world's first truly portable operating system.

### From Unix to GNU, POSIX, and Linux
As AT&T began aggressively commercializing Unix in the 1980s, two movements arose to preserve computing freedom and portability:
- In 1983, **Richard Stallman** founded the **GNU Project** to build a completely free, Unix-compatible operating system. Over the decade, GNU produced the foundational tools: the `gcc` compiler, the `glibc` C library, the `coreutils` suite, and in 1989, Brian Fox authored the Bourne-Again Shell (`bash`) as a free replacement for Stephen Bourne's classic `sh`.
- To prevent Unix vendors from fragmenting into incompatible dialects, the IEEE in 1988 established **POSIX** (Portable Operating System Interface, IEEE Std 1003.1). POSIX standardized the C library API, system calls, shell grammar, and core utility options so software could compile and run unmodified across any compliant system.
- In 1991, Finnish computer science student **Linus Torvalds** released a free monolithic kernel for the Intel 80386 processor. Combining Torvalds' kernel with the GNU userland created the complete operating system commonly known as GNU/Linux.

### The Architectural Grammar of the Operating System
From this rich lineage, modern Linux inherits an unambiguous operational vocabulary:
- **Kernel Space** vs. **Userspace**: Hardware-enforced privilege rings. The kernel operates in privileged Ring 0, controlling physical DRAM, page tables, and hardware interrupts. Applications execute in unprivileged Ring 3, isolated from physical hardware and from each other.
- **ABI** (Application Binary Interface): The low-level machine contract governing CPU registers, calling conventions, stack alignment, and syscall numbers that allows compiled binaries to talk directly to the Linux kernel.
- **GNU Coreutils**: The standard workhorse utility suite providing foundational commands: `ls`, `cp`, `mv`, `rm`, `stat`, `chmod`, `cat`.
- **FHS** (Filesystem Hierarchy Standard): The structural covenant standardizing top-level directories across distributions: `/etc`, `/var`, `/usr`, `/opt`, `/run`.
- **Builtin Commands vs. External Executables**: A critical architectural distinction in shell operations. An external executable (such as `/usr/bin/ls`) requires the shell to call `fork()` and `execve()`, spawning a new child process. A shell **Builtin** (such as `cd`, `export`, `echo`, `exec`, `exit`) executes directly inside the running shell process without creating a child. If `cd` were an external binary, its directory change would vanish the moment its child process exited!
- **Exit Status**: The fundamental communication currency of process completion. When a process terminates, it returns an 8-bit unsigned integer (`0` to `255`) to its parent via `wait4()` or `waitid()`. In the Unix tradition, `0` proclaims complete success, while any non-zero value (`1`–`255`) signals an error code or fatal termination.

---

## 3. Fundamentals

### 3.1 The Linux Philosophy (From Problem to Mechanism)

**Problem:** How do you let thousands of independent tools cooperate without writing custom integration code for every pair of programs?

**Mental Model:** Think of Linux programs as Unix plumbing fixtures connected by standardized pipes carrying raw byte streams, operating inside a single unified directory tree, and configured by plain text files.

1. **Single Rooted Namespace:** Unlike Windows drive letters (`C:\`, `D:\`), Linux mounts all local disks, network shares, and virtual kernel filesystems into a single tree rooted at `/`. An application opening `/var/log/app.log` does not care whether `/var/log` is on the root NVMe partition, a separate XFS volume, or an NFS mount.
2. **Text Streams as Universal Interface:** Every process starts with three standard file descriptors: `0` (`stdin`), `1` (`stdout`), and `2` (`stderr`). Utilities read bytes from `fd 0`, write results to `fd 1`, and emit diagnostics to `fd 2`. Because `stderr` is separate from `stdout`, you can pipe `cmd1 | cmd2` without error messages corrupting the data stream.
   - *Minimal example:* `cut -d: -f1 /etc/passwd | sort | head -n 5` composes three unrelated utilities into a query pipeline.
   - *Failure mode:* Parsing human-formatted output (like `ls -l`) in scripts breaks when filenames contain spaces or newlines. Prefer structured output (`stat -c`, `find -print0`) when automating.
3. **Configuration in Plain Text:** System state and policy reside in human-readable files under `/etc` rather than an opaque binary registry. Operators can diff, version-control (`git`), and template them with standard text tools.
4. **Separation of Mechanism and Policy:** The kernel provides **mechanisms** (syscalls, namespaces, permission bits); userspace distributions and administrators define **policy** (init units, shell profiles, package layout).

### 3.2 Kernel vs. Userspace Boundary

**Problem:** If a userspace program could directly read disk sectors or write to hardware registers, any bug would corrupt the entire machine. Yet programs constantly need to read files and allocate memory.

**Mechanism:** Every userspace program—from `bash` to `nginx`—links against the C standard library (`glibc` on Debian/RHEL, `musl` on Alpine). When a program calls `open("/etc/passwd", O_RDONLY)`:
1. `glibc` places the syscall number (`__NR_openat` on x86_64) into `rax` and arguments (`AT_FDCWD`, pointer to `"/etc/passwd"`, `O_RDONLY`, `0`) into `rdi`, `rsi`, `rdx`, `r10`.
2. The CPU executes the `syscall` instruction, which hardware-switches privilege from ring 3 to ring 0 and jumps to the kernel's `entry_SYSCALL_64` handler.
3. The kernel validates that the userspace pointer is actually in the process's virtual address space, checks DAC/MAC permissions, performs the VFS lookup, allocates a file descriptor in the process's `files_struct`, and returns the integer FD (or `-errno`, e.g., `-ENOENT` / `-EACCES`) via `sysretq`.

**Engineering Trade-off (Syscall Overhead & Buffering):** Crossing the ring 3 ↔ ring 0 boundary costs CPU cycles (especially with Spectre/Meltdown mitigations enabled). Calling `write(fd, &byte, 1)` one million times issues one million syscalls; `glibc`'s `stdio` (`fwrite`, `printf`) buffers 4 KiB–8 KiB in userspace before issuing a single `write()` syscall.

### 3.3 Filesystem Hierarchy Standard (FHS 3.0) and UsrMerge

**Problem:** Historically, UNIX systems split binaries between `/bin` (needed in single-user mode before `/usr` was mounted) and `/usr/bin` (the rest of userland). Today, the `initramfs` mounts both `/` and `/usr` before PID 1 starts, making that split obsolete and error-prone (scripts hardcoding `/bin/python` vs `/usr/bin/python`).

**Mechanism:** Modern distributions (Debian 12+, Ubuntu 22.04+, RHEL 8/9, Rocky/AlmaLinux 8/9) implement **UsrMerge**, where `/bin`, `/sbin`, `/lib`, and `/lib64` are symbolic links pointing into `/usr/bin`, `/usr/sbin`, `/usr/lib`, and `/usr/lib64`.

| Directory | Purpose & Lifecycle | Mount / Persistence Characteristics |
| :--- | :--- | :--- |
| **`/`** | Root of the VFS hierarchy; must contain everything needed to boot and mount other filesystems. | Persistent block/NVMe storage. |
| **`/etc`** | Host-specific static system configuration (plain text files, symlinks). No architecture-specific binaries. | Persistent; backed up and managed by configuration management. |
| **`/usr`** | Shareable, read-only-capable OS userland: binaries (`/usr/bin`), admin binaries (`/usr/sbin`), libraries (`/usr/lib`), docs (`/usr/share`), local builds (`/usr/local`). | Persistent; can be mounted read-only (`ro`) in hardened appliances. |
| **`/var`** | Variable data modified during normal operation: logs (`/var/log`), package caches (`/var/cache`), spools (`/var/spool`), databases (`/var/lib`). | Persistent; frequently placed on a separate partition/LV so runaway logs cannot fill `/`. |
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
| **Default `/bin/sh`** | **`dash`** (strictly POSIX, minimal memory, fast script startup). | **`bash`** (running in POSIX mode when invoked as `sh`). |
| **Mandatory Access Control** | **AppArmor** enabled by default (pathname-based). | **SELinux** in `enforcing` mode by default (inode-label-based). |
| **Admin Group (`sudo`)** | `sudo` group. | `wheel` group. |

**Engineering Trade-off (`/bin/sh`):** Debian chose `dash` for `/bin/sh` because boot scripts run ~2–3x faster than with `bash`. The trade-off is that scripts with `#!/bin/sh` using Bashisms (`[[ ... ]]`, `source`, arrays) succeed on RHEL and crash with syntax errors on Debian/Ubuntu.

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
        BASH -->|"fork + execve"| CORE
        BASH -->|"builtins / syscalls"| GLIBC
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

### Shell Execution Architecture: The Four Shell Modes

When you start `bash`, its behavior changes dramatically along two independent axes: **Interactive vs. Non-Interactive** and **Login vs. Non-Login**.

1. **Interactive vs. Non-Interactive:** An interactive shell reads from a terminal (`isatty(0) == 1` or `-i`), enables `readline` line editing, job control (`set -m`), and alias expansion. A non-interactive shell (e.g., `bash script.sh`) disables job control and aliases by default so scripts behave deterministically.
2. **Login vs. Non-Login:** A login shell is invoked with a leading hyphen in `argv[0]` (e.g., `-bash` in `ps -ef`, set by `sshd` or `login`) or with `--login` (`-l`). It initializes the session environment by reading `/etc/profile` and user login profiles. An interactive subshell spawned inside a terminal emulator or by typing `bash` is **interactive non-login** and reads `~/.bashrc` instead.

---

## 5. Internal Mechanisms

### 5.1 Bash Command-Line Parsing Order

**Problem:** Why does `N=3; echo {1..$N}` print `{1..3}` literally instead of `1 2 3`, while `f="my file.txt"; ls $f` fails looking for two separate files `my` and `file.txt`?

**Mental Model:** Bash does not evaluate a command line all at once. It pushes the raw text through a strict, one-way **12-stage assembly line**. Once a stage finishes, Bash never goes back to an earlier stage (unless you explicitly force re-evaluation with `eval`, which is dangerous).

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

#### Deconstruction of Two Classic Traps

1. **Trap 1 (`N=3; echo {1..$N}`):**
   - At **Step 3 (Brace Expansion)**, `$N` has *not* been expanded yet. Bash sees `{1..$N}`, which is not a valid integer range, so it leaves `{1..$N}` untouched.
   - At **Step 5 (Variable Expansion)**, `$N` expands to `3`, producing `{1..3}`. Bash does *not* loop back to Step 3!
   - *Fix:* Use `seq 1 "$N"` or a C-style loop `for ((i=1; i<=N; i++)); do ...`.
2. **Trap 2 (`f="my *.txt"; ls $f` vs `ls "$f"`):**
   - **Unquoted `$f`:** Step 5 replaces `$f` with `my *.txt`. Step 8 (Word Splitting) splits on space (`$IFS`) into two words: `my` and `*.txt`. Step 9 (Globbing) expands `*.txt` against the current directory!
   - **Double-quoted `"$f"`:** Step 5 replaces `$f` inside quotes. Steps 8 and 9 **skip** quoted strings. Step 10 removes the `"` delimiters. `ls` receives exactly one argument: `my *.txt`.

### 5.2 Environment Variables vs. Shell Variables

- **Shell variables** (`FOO=bar`) exist only in the current shell process's heap memory.
- **Exported environment variables** (`export FOO=bar`) are copied into the `char *envp[]` array passed to `execve(pathname, argv, envp)` whenever the shell forks and executes a child process.
- **Why `cd` and `export` must be builtins:** If `/usr/bin/cd` were an external binary, `bash` would `fork()` a child, the child would call `chdir("/tmp")` on *its own* `task_struct`, and then exit—leaving the parent shell's working directory completely unchanged.
- **Inspecting live process environment:** Every running process exposes its initial environment at `/proc/<PID>/environ` (null-byte `\0` delimited; inspect with `tr '\0' '\n' < /proc/<PID>/environ`).

### 5.3 Exit Codes and Signal Termination

When a process terminates via `exit(status)` or is killed by a signal, the kernel stores a 16-bit wait status in `task_struct` until the parent calls `wait4()`. Bash translates this into `$?` (`0`–`255`):

- **`0`**: Success.
- **`1`–`125`**: Command-specific failure (`1` general error, `2` misuse of shell builtins / CLI syntax error).
- **`126`**: Command found in `$PATH`, but not executable (`EACCES` or `ENOEXEC`).
- **`127`**: Command not found (`ENOENT`).
- **`128 + N`**: Process was terminated by signal `N` (e.g., `130` = `128 + 2` for `SIGINT`/Ctrl+C; `137` = `128 + 9` for `SIGKILL`; `143` = `128 + 15` for `SIGTERM`).

**Pipeline Exit Status:** By default, `cmd1 | cmd2` returns the exit code of `cmd2` only—masking a crash in `cmd1`. Enabling `set -o pipefail` makes the pipeline return the exit status of the rightmost failing command, and `${PIPESTATUS[@]}` preserves every stage's exit code as an array.

---

## 6. Dependencies

A functional Linux CLI and userspace environment depends on:
1. **Linux Kernel (`vmlinuz`)**: Provides `execve`, `fork`/`clone`, `pipe2`, `openat`, `statx`, and VFS mount namespace.
2. **Dynamic Linker & C Library (`ld-linux-x86-64.so.2`, `libc.so.6` from `glibc`)**: Dynamically linked binaries (`bash`, `ls`, `stat`) fail with `ENOENT` from `execve` if the ELF interpreter (`PT_INTERP`) is missing—even when the binary itself exists!
3. **GNU `coreutils` & `bash` packages**: Provide POSIX utilities and the default interactive/script interpreter.
4. **Terminal Database (`ncurses-base` / `terminfo`)**: Required for `TERM=xterm-256color` cursor control, `clear`, and `readline` line editing.
5. **Locale Data (`locales` / `glibc-langpack-en`)**: Governs sorting order (`LC_COLLATE`), character encoding (`UTF-8`), and error message translation.

---

## 7. Command-Line Interface

### 7.0 13-Dimension Quick-Reference Summary

| Dimension | `bash` | `ls` | `stat` |
| :--- | :--- | :--- | :--- |
| **1. Binary Identity** | `/usr/bin/bash` (`/bin/bash`); pkg `bash` | `/usr/bin/ls`; pkg `coreutils` | `/usr/bin/stat`; pkg `coreutils` |
| **2. Purpose** | POSIX-superset command interpreter & scripting | List directory entries & basic metadata | Display exact inode (`statx`) or FS (`statfs`) metadata |
| **3. Syntax** | `bash [options] [cmd_string \| file] [arg...]` | `ls [OPTION]... [FILE]...` | `stat [OPTION]... FILE...` |
| **4. Key Options** | `-c`, `-l`, `-i`, `-x`, `-e`, `-u`, `-o pipefail` | `-l`, `-a`/`-A`, `-i`, `-d`, `-h`, `-t`, `-Z` | `-L` (deref), `-f` (FS), `-c FORMAT`, `--printf` |
| **5. Input** | TTY, script file, `stdin`, env vars (`PATH`, `IFS`) | Path args (default `.`), `LS_COLORS` | Path args (no `stdin` without `xargs`) |
| **6. Output** | `stdout` (commands); `stderr` (errors, `-x` trace) | Formatted columns/lines to `stdout` | Multi-line metadata or formatted string to `stdout` |
| **7. Side Effects** | Forks children, mutates `cwd`/FDs, writes history | None (read-only) | None (read-only) |
| **8. Permissions** | Invoking UID/GID; ignores `BASH_ENV` if `euid != uid` | `r` on dir to list names; `x` on dir for `-l` | `x` on all ancestor dirs (`r` on target not needed) |
| **9. Exit Codes** | Last cmd status; `2` syntax; `126`/`127` exec fail | `0` OK; `1` minor; `2` serious | `0` OK; `1` error (`ENOENT`, `EACCES`) |
| **10. Verification** | `echo "$BASH_VERSION"`, `echo $-`, `type -a` | `stat <file>`, `find -maxdepth 1 -ls` | `ls -li --full-time` |
| **11. Error Diagnosis** | `127` missing; `126` no `+x`/`noexec`; `^M` CRLF | `?????????` = `r` without `x` on parent dir | `Permission denied` = missing `x` on ancestor dir |
| **12. Discovery** | `help <builtin>`, `man bash`, `type <cmd>` | `ls --help`, `man 1 ls` | `stat --help`, `man 1 stat`, `man 2 statx` |
| **13. Distro Notes** | `/bin/sh` is `dash` (Debian) vs `bash` (RHEL) | RHEL aliases `ls --color=auto` by default | GNU `-c` format vs BSD/macOS `-f` format |

---

### 7.1 Primary Command Pedagogy: `bash`

#### A. Problem & Motivation
Operators and automation pipelines need a deterministic interpreter to compose utilities, manage jobs, redirect file descriptors, and enforce fail-fast error handling—without writing and compiling C programs for every administrative task.

#### B. Command Identity
- **Binary:** `/usr/bin/bash` (symlinked from `/bin/bash` via UsrMerge); package `bash`.
- **Execution context:** Runs as a normal userspace process; implements ~60 builtins (`cd`, `export`, `set`, `declare`, `type`, `exec`) internally.

#### C. Syntax Grammar
```text
bash [GNU long options] [short options] [-c command_string [command_name [arg ...]] | script_file [arg ...]]
```

#### D. Token-by-Token Explanation of a Real Command
Consider this production-safe invocation:
```bash
bash -euo pipefail -c 'stat -- "$1"' _ "/var/log/syslog"
```
- `bash`: Invokes `/usr/bin/bash` via `$PATH` lookup.
- `-euo pipefail`: Combines three safety flags:
  - `-e` (`errexit`): Exit immediately if a simple command exits non-zero.
  - `-u` (`nounset`): Treat unset variables as an error instead of expanding to `""`.
  - `-o pipefail`: Make pipelines return the exit code of the rightmost failing command.
- `-c`: Instructs `bash` to read commands from the next string argument instead of `stdin` or a file.
- `'stat -- "$1"'`: Single-quoted command string so the *outer* shell does not expand `$1` prematurely. Inside the inner `bash`, `--` ends option parsing and `"$1"` safely quotes the first positional parameter.
- `_`: Assigned to `$0` (the script/command name used in error messages). *Trap:* If you omit `_`, `"/var/log/syslog"` becomes `$0` and `$1` is empty!
- `"/var/log/syslog"`: Assigned to `$1`.

#### E. Engineering Decision Analysis
- **When to use `bash` vs `/bin/sh` (`dash`):** Use `#!/usr/bin/env bash` when you need arrays, `[[ ... ]]`, `set -o pipefail`, or process substitution `<(...)`. Use `#!/bin/sh` only when strict POSIX portability (e.g., minimal Alpine/BusyBox containers without `bash`) is required.
- **Builtin vs External:** Always prefer Bash builtins (`[[ ]]`, `${var##*/}`) over external forks (`[`, `basename`) inside loops.

#### F. Input/Output Semantics
- **Input:** Reads commands from `script_file`, `-c string`, or `stdin` (interactive TTY or pipe). Behavior is modulated by `$PATH`, `$IFS`, `$BASH_ENV` (non-interactive), and `$PS4` (`set -x` prefix).
- **Output:** Command outputs go to `stdout` (`fd 1`); syntax errors, `set -x` traces, and job-control notices go to `stderr` (`fd 2`).

#### G. Reproducible Execution & Observation
```bash
$ bash -euo pipefail -c 'echo "shell=$0 arg1=$1"' my_runner "hello world"
shell=my_runner arg1=hello world
$ echo $?
0
```

#### H. Variations & Counterexamples
- **Debugging trace:** `PS4='+${LINENO}: ' bash -x ./deploy.sh` prints each command after expansion with its line number.
- **Counterexample (forgetting `$0` placeholder with `-c`):**
  ```bash
  $ bash -eu -c 'echo "$1"' "hello"
  bash: line 1: $1: unbound variable   # "hello" was assigned to $0, leaving $1 unset!
  ```

#### I. Verification & Troubleshooting
- Check active options: `echo $-` (e.g., `himBHs` means interactive, job control, brace expansion, hashall).
- Check command resolution order: `type -a ls` reveals if an alias or function is shadowing `/usr/bin/ls`.
- Syntax-check without executing: `bash -n script.sh`.

#### J. Discovery & Transfer
- `help set` (builtin docs—much faster than searching `man bash`), `man 1 bash`, `info bash`.

---

### 7.2 Primary Command Pedagogy: `stat`

#### A. Problem & Motivation
`ls -l` rounds file sizes, truncates timestamps, obscures symlink targets vs. target metadata, and mixes human-friendly formatting that breaks scripts. Engineers need a tool that exposes the kernel's exact `statx(2)` inode structure and `statfs(2)` filesystem metadata deterministically.

#### B. Command Identity
- **Binary:** `/usr/bin/stat`; package `coreutils` (GNU Coreutils).

#### C. Syntax Grammar
```text
stat [OPTION]... FILE...
```

#### D. Token-by-Token Explanation of a Real Command
```bash
stat -L -c '%a %U:%G %i %F %n' /bin/sh
```
- `stat`: Invokes `/usr/bin/stat`.
- `-L` (`--dereference`): Follows symbolic links and reports metadata of the *target* file rather than the symlink itself (without `-L`, `/bin/sh` reports `symbolic link`).
- `-c '%a %U:%G %i %F %n'`: Custom machine-parseable format string:
  - `%a`: Octal access rights (e.g., `755`).
  - `%U:%G`: Owner username and group name.
  - `%i`: Inode number.
  - `%F`: File type (`regular file`, `directory`, `symbolic link`).
  - `%n`: Filename.
- `/bin/sh`: Target path argument.

#### E. Engineering Decision Analysis
- **When to use `stat` vs `ls -l`:** Always use `stat -c` in scripts and incident forensics when you need exact octal modes, inode numbers, link counts (`%h`), or nanosecond timestamps (`%y`, `%z`). Use `stat -f` to inspect filesystem block size and free inodes (`%c`, `%d`) on a mountpoint.

#### F. Input/Output Semantics
- **Input:** One or more positional file/directory paths (does not read paths from `stdin` unless paired with `xargs`).
- **Output:** Without `-c`, prints a multi-line human report (`Size`, `Blocks`, `IO Block`, `Device`, `Inode`, `Links`, `Access`, `Uid`, `Gid`, `Access/Modify/Change/Birth` timestamps) to `stdout`. Errors go to `stderr`.

#### G. Reproducible Execution & Observation
```bash
$ stat -c '%a %U:%G %i %F %n' /bin/sh
777 root:root 12345 symbolic link /bin/sh
$ stat -L -c '%a %U:%G %i %F %n' /bin/sh
755 root:root 67890 regular file /bin/sh
```

#### H. Variations & Counterexamples
- **Filesystem inspection:** `stat -f -c '%T %b %f %c %d' /var` shows FS type (`ext2/ext3` for ext4), total blocks, free blocks, total inodes, and free inodes.
- **Counterexample (BSD/macOS trap):** On macOS/FreeBSD, `stat -f` sets the *format string* and `-c` does not exist. Portable cross-OS scripts must detect OS or avoid `stat -c`.

#### I. Verification & Troubleshooting
- `stat: cannot statx '/dir/file': Permission denied` → You have `r` or no permissions, but are missing `x` (traverse) on one of the ancestor directories. Verify with `namei -l /dir/file`.
- Compare `Modify` (`mtime` — file data changed) vs `Change` (`ctime` — inode metadata/permissions/links changed).

#### J. Discovery & Transfer
- `stat --help`, `man 1 stat`, `man 2 statx`, `info coreutils 'stat invocation'`.

---

## 8. Configuration Language: Shell Startup & Environment Files

### 8.1 Problem & Mental Model

When a user logs in over SSH, opens a GUI terminal, or runs a cron job, `bash` needs to know where to find binaries (`$PATH`), what prompt to display (`$PS1`), and what aliases or environment variables to set. Because different invocation contexts have different needs (e.g., a non-interactive `scp` session will break if a startup file prints `"Welcome!"` to `stdout`), Bash splits startup configuration across multiple files based on whether the shell is **login** or **interactive**.

### 8.2 Startup Precedence & Execution Flow

```mermaid
flowchart LR
    A["Login Shell (-bash / bash -l)"] --> B["/etc/profile"]
    B --> C["/etc/profile.d/*.sh"]
    C --> D{"First found in ~:"}
    D --> E["~/.bash_profile"]
    D --> F["~/.bash_login"]
    D --> G["~/.profile"]
    E -->|"usually sources"| H["~/.bashrc"]
    H -->|"usually sources"| I["/etc/bashrc or /etc/bash.bashrc"]

    J["Interactive Non-Login Shell (bash)"] --> H
```

- **Non-interactive shell** (`bash script.sh`): Reads **none** of the files above; only reads the file named in `$BASH_ENV` if set.
- **Precedence:** Files sourced later overwrite variables set earlier. User files (`~/.bashrc`) override system-wide files (`/etc/profile`).

### 8.3 Character-Level & Semantic-Level Grammar

#### 1. POSIX Shell Startup Files (`/etc/profile`, `/etc/profile.d/*.sh`, `~/.bashrc`, `~/.bash_profile`)
Parsed directly by `bash` (or `dash` for `/etc/profile` in some minimal login managers—so `/etc/profile.d/*.sh` should stick to POSIX syntax!).

```bash
# Character-level rules:
# 1. Comments: '#' starts a comment ONLY at the start of a word (after whitespace/newline).
# 2. Variable assignment: NAME=VALUE — NO spaces permitted around '='!
#    Wrong: PATH = "/opt/bin:$PATH"   -> Bash tries to run command 'PATH' with arg '='!
#    Right: export PATH="/opt/bin:${PATH}"
# 3. Quoting:
#    '...' -> literal (no $ expansion)
#    "..." -> expands $VAR and $(cmd), prevents word splitting
# 4. Idempotent PATH guard (prevents duplicate entries on nested login shells):
case ":${PATH}:" in
    *:"/opt/sea-tools/bin":*) ;;
    *) export PATH="/opt/sea-tools/bin:${PATH}" ;;
esac
```

- **Deconstruction of `case ":${PATH}:" in *:"/opt/sea-tools/bin":*)`:**
  - Wrapping `${PATH}` in colons (`:${PATH}:`) ensures that a directory at the very beginning or very end of `$PATH` still has colons on both sides, preventing false matches (e.g., `/opt/sea-tools/bin2` matching `/opt/sea-tools/bin`).
  - `;;` terminates the matching branch (no-op if already present).
  - `*)` is the wildcard fallback that prepends the directory and `export`s it.

#### 2. PAM Environment File (`/etc/environment`)
Parsed by `pam_env.so` during PAM session setup—**NOT** by `bash`.

```text
# Character-level rules for /etc/environment:
# - Strictly KEY=VALUE or KEY="VALUE" (one per line).
# - NO 'export' keyword.
# - NO variable expansion ($PATH is treated as literal characters '$PATH'!).
# - NO shell conditionals (if/case) or command substitution.
LANG="en_US.UTF-8"
HTTP_PROXY="http://proxy.internal:3128"
```

### 8.4 Validation, Alternatives, and Failure Modes

- **Validation:** Run `bash -n /etc/profile.d/sea-tools.sh` to check syntax without executing.
- **Alternatives:** For systemd user/system services, `/etc/profile` and `/etc/environment` are **not** read by system services—use `Environment=` or `EnvironmentFile=` in the systemd unit instead.
- **Failure Modes:**
  1. **Stray `exit 1` in `~/.bashrc`:** Terminates SSH login sessions immediately after authentication.
  2. **Printing to `stdout` in `~/.bashrc`:** Breaks `scp`, `sftp`, and `rsync` over SSH because they expect binary protocol frames on `stdout`, not `"Welcome to server!"`. Always guard interactive-only output with `[[ $- == *i* ]] || return`.

---

## 9. Installation and Implementation

On any minimal Linux system, `bash` and `coreutils` are part of the base OS image (`Essential: yes` on Debian; `@core` group on RHEL). Setting up a deterministic, FHS-compliant environment for a custom tool illustrates manual implementation:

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
   - **Task A (Expansion order):** Run `N=3; echo {1..$N}` vs `seq 1 "$N"`. Document why `{1..$N}` prints literally.
   - **Task B (Word splitting & quoting):** Create a file named `my report.txt` (`mkdir -p /tmp/sea-lab-b1 && touch "/tmp/sea-lab-b1/my report.txt"`). Run `f="/tmp/sea-lab-b1/my report.txt"; ls -l $f` vs `ls -l "$f"`.
   - **Task C (Inode & stat inspection):** Create `/tmp/sea-lab-b1/orig` and symlink `link -> orig`. Compare `stat link` vs `stat -L link`.
   - **Task D (Fault injection):** Create `/tmp/sea-lab-b1/broken.sh` with CRLF endings (`printf '#!/bin/bash\r\necho ok\r\n' > /tmp/sea-lab-b1/broken.sh && chmod +x /tmp/sea-lab-b1/broken.sh`) and execute `/tmp/sea-lab-b1/broken.sh`.
8. **Expected behavior:** Task A prints `{1..3}` literally on the first command. Task B fails on unquoted `$f` with two `No such file` errors. Task C shows `symbolic link` for `stat link` and `regular file` for `stat -L link`. Task D fails with `bad interpreter`.
9. **Verification commands & expected outputs:**
   - `stat -c '%F %i' /tmp/sea-lab-b1/link` -> `symbolic link <inode1>`
   - `stat -L -c '%F %i' /tmp/sea-lab-b1/link` -> `regular file <inode2>`
10. **Failure scenarios (Fault Injection):**
    - Fault 1: `chmod -x /tmp/sea-lab-b1/broken.sh` -> observe exit code `126`.
    - Fault 2: Run `(PATH="/nonexistent"; ls)` -> observe exit code `127`.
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
| **Level 5 (Synthesis)** | Design a shell startup and `/opt` deployment layout for a multi-tenant Debian + RHEL fleet that guarantees scripts work identically regardless of `/bin/sh` differences. | Explicit `#!/usr/bin/env bash` shebangs, `set -euo pipefail`, `/etc/profile.d/*.sh` drop-ins (POSIX-safe with idempotent `case` PATH guard, not editing `/etc/profile` directly), and `/opt/<app>` + `/etc/<app>` + `/var/log/<app>` FHS separation. |

---

## 16. References

1. **POSIX.1-2017 / IEEE Std 1003.1** — *Shell Command Language*: https://pubs.opengroup.org/onlinepubs/9699919799/utilities/V3_chap02.html
2. **GNU Bash Reference Manual** (Official Upstream): https://www.gnu.org/software/bash/manual/bash.html
3. **GNU Coreutils Manual** (`ls`, `stat`, `test`): https://www.gnu.org/software/coreutils/manual/coreutils.html
4. **Filesystem Hierarchy Standard (FHS) 3.0** (Linux Foundation): https://refspecs.linuxfoundation.org/FHS_3.0/fhs/index.html
5. **Linux `man-pages`**: `bash(1)`, `ls(1)`, `stat(1)`, `execve(2)`, `statx(2)`, `hier(7)`, `environ(7)`
6. **Debian Administrator's Handbook** & **Red Hat Enterprise Linux 9 Documentation** (Packaging & System Administration Guides)
