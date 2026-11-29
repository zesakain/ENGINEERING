# B2: Kernel Interfaces, VFS, Processes, IPC, and Hardware Abstraction

> **Module Status:** `Drafting` | **Domain:** B — Linux Fundamentals and Kernel Internals | **Prerequisites:** B1 (Linux Architecture & Shell)

---

## 1. Introduction and Problem Definition

An operating system kernel must unify radically different storage media (NVMe SSDs, USB flash drives, network filesystems, in-memory RAM disks, and kernel telemetry) under a single coherent API, while simultaneously scheduling thousands of concurrent execution contexts (processes and threads) and allowing them to exchange data safely. Without a Virtual File System (VFS) abstraction, every application would need separate code paths for `ext4`, `xfs`, `nfs`, and hardware devices. Without structured process creation, signal delivery, and Inter-Process Communication (IPC), multi-service systems could not coordinate, reload configuration, or gracefully shut down.

Linux solves these problems through:
1. **The Virtual File System (VFS):** A kernel-level object-oriented abstraction (superblocks, inodes, dentries, file objects) that presents all filesystems, devices (`/dev`), and kernel state (`/proc`, `/sys`) as files and directories.
2. **Unified Task & Signal Model:** Processes and threads are represented uniformly as `task_struct` kernel objects created via `clone()`/`fork()`, replaced via `execve()`, and controlled asynchronously via POSIX signals.
3. **Dynamic Hardware & Module Subsystems:** `udev` + `sysfs` (`/sys`) + `devtmpfs` (`/dev`) dynamically manage device nodes and hotplug events, while Loadable Kernel Modules (LKMs) allow drivers and filesystems to be loaded into ring 0 on demand via `modprobe`.

---

## 2. History and Terminology

### Historical Evolution

1. **VFS (SunOS 2.0, 1985 → Linux 0.96, 1992):** Sun Microsystems introduced the VFS/vnode interface to support NFS alongside local UFS. Linux adopted a clean VFS layer early on, enabling support for 50+ filesystems (`ext4`, `xfs`, `btrfs`, `tmpfs`, `procfs`, `sysfs`).
2. **`clone()` and NPTL (Linux 2.6, 2003):** Early Linux threads (`LinuxThreads`) had POSIX compliance issues. Kernel 2.6 + the Native POSIX Thread Library (NPTL) introduced thread groups (`tgid`), `CLONE_THREAD`, and futexes (`futex(2)`), making thread creation O(1) and POSIX-compliant.
3. **`devfs` → `udev` → `devtmpfs` (2003–2010):** Static `/dev` directories with thousands of pre-created device nodes were replaced by userspace `udev` listening to kernel `uevent` netlink messages, later paired with kernel-managed `devtmpfs` for instant boot-time device availability.

### Canonical Vocabulary

| Term | Definition |
| :--- | :--- |
| **VFS** | *Virtual File System* — kernel abstraction layer providing uniform syscalls (`openat`, `read`, `write`, `statx`) across heterogeneous filesystems. |
| **Inode** | *Index Node* — on-disk/in-memory metadata structure storing file type, permissions, UID/GID, size, timestamps, link count, and data block pointers (does **not** store the filename). |
| **Dentry** | *Directory Entry* — in-memory VFS cache object mapping a human-readable filename to an inode. |
| **File Descriptor (FD)** | A per-process non-negative integer (`0`, `1`, `2`, ...) indexing into the process's `files_struct` table, pointing to an open file description in the kernel. |
| **Hard Link** | A directory entry pointing directly to an existing inode number on the same filesystem. |
| **Symbolic Link (Symlink)** | A special inode (`S_IFLNK`) whose data payload is a pathname string resolved at lookup time; can cross filesystems and point to directories. |
| **Process vs. Thread** | A process has an isolated virtual address space (`mm_struct`) and FD table (`files_struct`); threads within a process share `mm_struct` and `files_struct` (via `CLONE_VM | CLONE_FILES | CLONE_THREAD`) while having independent CPU registers, stack, and TID. |
| **Zombie (`Z`)** | A terminated process whose `task_struct` and exit status remain in the kernel process table until its parent calls `wait()`/`waitpid()`/`waitid()`. |
| **Orphan** | A running child process whose parent exited; immediately reparented by the kernel to PID 1 (`systemd`) or the nearest subreaper (`PR_SET_CHILD_SUBREAPER`). |
| **LKM** | *Loadable Kernel Module* (`.ko` or `.ko.zst`/`.ko.xz`) — ELF object dynamically linked into the running kernel's address space. |

---

## 3. Fundamentals

### 3.1 VFS, Inodes, and Links

A filename does **not** live inside an inode; it lives inside a directory's data blocks as a `(filename, inode_number)` pair.

| Property | Hard Link (`ln src dst`) | Symbolic Link (`ln -s target link`) |
| :--- | :--- | :--- |
| **Inode Number** | Identical to target (`stat` shows same `Inode:`). | Distinct inode of type `symbolic link`. |
| **Link Count (`nlink`)** | Increments target inode's link count (`+1`). | Does not affect target's link count. |
| **Deleting Original** | Data persists until **all** hard links are unlinked (`nlink == 0`) **and** no open FDs remain. | Link becomes a **dangling/broken symlink** (`ENOENT` on `open()`). |
| **Cross-Filesystem** | **Forbidden** (`EXDEV`) — inode numbers are only unique per filesystem. | **Allowed** — stores a path string. |
| **Directories** | **Forbidden** for non-root/hardlinks (prevents VFS cycles). | **Allowed**. |

### 3.2 File Descriptors, Redirection, and Pipes

Every process inherits three standard file descriptors by convention:
- **`0` (`stdin`)**: Standard input.
- **`1` (`stdout`)**: Standard output.
- **`2` (`stderr`)**: Standard error.

Open file descriptors for any process are exposed as symlinks under `/proc/<PID>/fd/`.
When `bash` executes `cmd > out.txt 2>&1`:
1. `bash` forks a child.
2. In the child, `open("out.txt", O_WRONLY|O_CREAT|O_TRUNC, 0666)` returns an FD (say `3`), and `dup2(3, 1)` replaces FD `1` (`stdout`) with `out.txt`.
3. `dup2(1, 2)` makes FD `2` (`stderr`) point to the **same** open file description as FD `1`.
*(Order matters: `2>&1 > out.txt` would point `stderr` to the old `stdout` TTY before redirecting `stdout` to `out.txt`!)*

### 3.3 Signals

| Signal | Number (x86_64/ARM64) | Default Action | Catchable / Blockable? | Engineering Purpose |
| :--- | :--- | :--- | :--- | :--- |
| **`SIGHUP`** | `1` | Terminate | Yes | Hangup; daemons (`nginx`, `sshd`, `rsyslogd`) conventionally reload configuration. |
| **`SIGINT`** | `2` | Terminate | Yes | Interactive interrupt (`Ctrl+C` from TTY driver). |
| **`SIGKILL`** | `9` | Terminate | **No** (kernel-enforced) | Immediate termination; process cannot clean up locks, temp files, or flush buffers. |
| **`SIGTERM`** | `15` | Terminate | Yes | Graceful shutdown request (default for `kill` and `systemd` stop). |
| **`SIGCHLD`** | `17` | Ignore | Yes | Sent by kernel to parent when a child stops or terminates; triggers `waitpid()`. |
| **`SIGSTOP` / `SIGCONT`** | `19` / `18` | Stop / Continue | `SIGSTOP`: **No** | Pause/resume execution (`Ctrl+Z` sends `SIGTSTP`, which *is* catchable). |

### 3.4 Inter-Process Communication (IPC)

| IPC Mechanism | Kernel Object / Path | Characteristics & Use Case |
| :--- | :--- | :--- |
| **Anonymous Pipe (`\|`)** | `pipe2()` ring buffer in kernel RAM (default 64 KiB) | Unidirectional byte stream between related processes (parent/child). |
| **Named Pipe (FIFO)** | `mkfifo` inode (`p` type) | Unidirectional byte stream between unrelated processes via filesystem path. |
| **UNIX Domain Socket** | `AF_UNIX` socket (`/run/*.sock` or abstract `@name`) | Bidirectional, supports `SOCK_STREAM` and `SOCK_DGRAM`, passes FDs (`SCM_RIGHTS`) and peer credentials (`SO_PEERCRED`); faster than TCP loopback. |
| **POSIX Shared Memory** | `shm_open()` -> `/dev/shm/*` (`tmpfs`) + `mmap()` | Zero-copy memory sharing between processes; requires synchronization (semaphores/futexes). |

---

## 4. Architecture

```mermaid
flowchart TB
    subgraph Userspace
        APP["Application (e.g., nginx / ps / udevd)"]
        FD["Process FD Table: 0, 1, 2, 3"]
        UDEV["systemd-udevd (Netlink Listener)"]
    end

    subgraph Kernel["Linux Kernel"]
        VFS["VFS Layer (struct file, dentry, inode, super_block)"]
        PROCFS["procfs (/proc)"]
        SYSFS["sysfs (/sys)"]
        DEVTMPFS["devtmpfs (/dev)"]
        EXT4["ext4 / xfs (Block FS)"]
        KOBJ["kobject / Driver Core & LKMs (.ko)"]
        NETLINK["kobject_uevent Netlink Socket"]
    end

    APP -->|"open/read/write/ioctl"| FD
    FD --> VFS
    VFS --> PROCFS
    VFS --> SYSFS
    VFS --> DEVTMPFS
    VFS --> EXT4
    KOBJ --> SYSFS
    KOBJ -->|"uevent"| NETLINK
    NETLINK --> UDEV
    UDEV -->|"chmod/chown/symlink"| DEVTMPFS
```

### Pseudo-Filesystems: `/proc`, `/sys`, `/dev`
- **`/proc` (`procfs`):** Process and kernel runtime telemetry (`/proc/<PID>/status`, `/proc/<PID>/fd/`, `/proc/meminfo`, `/proc/cpuinfo`, `/proc/sys/`).
- **`/sys` (`sysfs`):** Structured hierarchical representation of kernel `kobject`s—hardware buses (PCI, USB), block devices (`/sys/block/nvme0n1`), network interfaces (`/sys/class/net/eth0`), and cgroups (`/sys/fs/cgroup`).
- **`/dev` (`devtmpfs`):** Device nodes exposing character devices (`c`, unbuffered byte streams like `/dev/null`, `/dev/ttyS0`) and block devices (`b`, buffered random-access blocks like `/dev/nvme0n1`, `/dev/sda`).

---

## 5. Internal Mechanisms

### 5.1 Process Lifecycle: `fork()`, `clone()`, `execve()`, `wait4()`

```
Parent Process (PID 100)
  │
  ├──► clone(SIGCHLD, ...) [fork() wrapper in glibc]
  │      │  • Allocates new task_struct & PID 101
  │      │  • Marks page tables Copy-on-Write (COW) — no immediate RAM copy!
  │      │  • Shares open file descriptions (increments refcounts)
  │      │
  │      ▼
  │    Child Process (PID 101)
  │      │
  │      ├──► execve("/usr/bin/ls", argv, envp)
  │      │      • Replaces virtual address space (mm_struct) with new ELF binary
  │      │      • Closes FDs marked FD_CLOEXEC
  │      │      • Preserves PID 101, UID/GID (unless SUID), and open FDs 0/1/2
  │      │
  │      └──► _exit(0)
  │             • Frees mm_struct and files_struct
  │             • Enters Zombie state (EXIT_ZOMBIE), sends SIGCHLD to PID 100
  │
  └──► wait4(101, &status, ...)
         • Reaps exit status and frees PID 101's task_struct
```

### 5.2 Mounting & VFS Resolution
When `mount -t ext4 /dev/sdb1 /mnt/data` executes:
1. The kernel reads the superblock of `/dev/sdb1` and creates a `struct vfsmount` attached to the dentry of `/mnt/data` in the current mount namespace.
2. Any prior files inside `/mnt/data` are **masked** (not deleted) until `umount /mnt/data` detaches the mount.
3. Open file descriptors referencing files inside `/mnt/data` block `umount` with `EBUSY` ("target is busy").

### 5.3 Kernel Modules & `udev` Hotplugging
1. Hardware is detected (e.g., USB NIC plugged in). The kernel PCI/USB bus driver emits a `uevent` containing `MODALIAS=usb:v...` over Netlink.
2. `systemd-udevd` receives the `uevent`, evaluates `/usr/lib/udev/rules.d/*.rules` and `/etc/udev/rules.d/*.rules`, and invokes `modprobe` on the `MODALIAS` (or applies permissions/symlinks like `/dev/disk/by-uuid/...`).
3. `modprobe` resolves module dependencies from `/lib/modules/$(uname -r)/modules.dep.bin` and calls `finit_module(2)` to load the `.ko` into kernel memory.

---

## 6. Dependencies

1. **Kernel Pseudo-Filesystems Mounted:** `/proc`, `/sys`, and `/dev` must be mounted by early init/initramfs for `ps`, `lsof`, `udev`, and `modprobe` to function.
2. **`kmod` package:** Provides `modprobe`, `insmod`, `rmmod`, `lsmod`, `depmod`.
3. **`procps` / `procps-ng` package:** Provides `ps`, `top`, `free`, `vmstat`, `sysctl`.
4. **`lsof` package:** Not always installed on minimal cloud images; must be installed via `apt` or `dnf`.
5. **`systemd-udev` (`udev` on Debian/Ubuntu):** Manages `/dev` nodes, persistent disk/NIC naming, and module autoloading.

---

## 7. Command-Line Interface

### 7.1 `ps` (Process Status)

1. **Binary identity**: `/usr/bin/ps`; package `procps` (Debian/Ubuntu) / `procps-ng` (RHEL-family).
2. **Purpose & problem solved**: Takes a point-in-time snapshot of active processes from `/proc`.
3. **Syntax grammar**: `ps [options]` (supports BSD style without `-`, UNIX/POSIX style with `-`, and GNU `--long`).
4. **Options & modifiers**:
   - `aux` (BSD): All users (`a`), user-oriented format (`u`), processes without a controlling TTY (`x`).
   - `-ef` (UNIX): Every process (`-e`), full-format listing (`-f`).
   - `-eLf` / `ps -T -p <PID>`: Show threads (LWPs / SPIDs).
   - `-o pid,ppid,stat,comm,args` / `--forest`: Custom columns / ASCII process tree.
5. **Input**: Reads `/proc/<PID>/stat`, `/proc/<PID>/status`, `/proc/<PID>/cmdline`.
6. **Output**: Tabular text to `stdout`; `stderr` for invalid options.
7. **Side effects**: None (read-only).
8. **Permissions**: Unprivileged users see all processes unless `/proc` is mounted with `hidepid=1` or `hidepid=2`.
9. **Exit status**: `0` on success (matching processes found); `1` if no processes matched or error.
10. **Verification**: Cross-check with `pgrep -a <name>` or `ls /proc/[0-9]*`.
11. **Error diagnosis**: `STAT` codes: `R` (running/runnable), `S` (interruptible sleep), `D` (uninterruptible I/O sleep—cannot be killed even with `SIGKILL` until I/O completes), `Z` (zombie), `T` (stopped).
12. **Discovery**: `man 1 ps`, `ps --help all`.
13. **Distribution/version notes**: `procps-ng` v4.x (Ubuntu 24.04 / Debian 12 / RHEL 9) has minor column-width differences from v3.x.

### 7.2 `kill` (Send Signal to Process)

1. **Binary identity**: Shell builtin in `bash` (`type kill`) **and** external binary `/usr/bin/kill` (`util-linux` on Debian/RHEL, or `procps-ng`).
2. **Purpose & problem solved**: Delivers an asynchronous POSIX signal (`kill(2)` syscall) to a PID, process group (`-PGID`), or all processes (`-1`).
3. **Syntax grammar**: `kill [-s sigspec | -n signum | -sigspec] pid | jobspec ...`
4. **Options & modifiers**:
   - `-15` / `-TERM` (default): Graceful termination.
   - `-9` / `-KILL`: Unconditional kernel termination.
   - `-1` / `-HUP`: Reload config.
   - `-0`: Null signal—performs permission and existence check without sending a signal.
   - `-l`: List all signal names and numbers.
5. **Input**: Signal specification and target PID(s) or jobspecs (`%1` in builtin).
6. **Output**: Silent on success; `stderr` on failure (`No such process`, `Operation not permitted`).
7. **Side effects**: Mutates target process state (terminates, stops, or triggers signal handler).
8. **Permissions**: Caller's UID/EUID must match target's UID/SUID, or caller must hold `CAP_KILL` (root).
9. **Exit status**: `0` if at least one signal succeeded; `1` on failure.
10. **Verification**: `kill -0 <PID> 2>/dev/null && echo "alive" || echo "gone"`.
11. **Error diagnosis**: `Operation not permitted` (`EPERM`) -> different UID; `No such process` (`ESRCH`) -> PID already exited.
12. **Discovery**: `help kill` (Bash builtin), `man 1 kill`, `man 2 kill`, `man 7 signal`.
13. **Distribution/version notes**: Bash builtin supports `%job` specs; external `/usr/bin/kill` does not.

### 7.3 `lsof` (List Open Files)

1. **Binary identity**: `/usr/bin/lsof`; package `lsof`.
2. **Purpose & problem solved**: Maps open file descriptors, memory-mapped libraries, working directories, and network sockets back to owning PIDs by scanning `/proc/<PID>/fd/`, `/proc/<PID>/maps`, and `/proc/net/*`.
3. **Syntax grammar**: `lsof [options] [names]`
4. **Options & modifiers**:
   - `-p <PID>`: Files opened by specific PID.
   - `-i :80` / `-i TCP:22`: Processes listening on or connected to network ports (`-P` no port names, `-n` no DNS).
   - `+D /mnt/data`: All open files under a mountpoint (diagnosing `umount: target is busy`).
   - `+L1`: Open files with link count `< 1` (deleted files still consuming disk space!).
   - `-u <user>`: Files opened by user.
5. **Input**: `/proc` filesystem and optional path/filter flags.
6. **Output**: Tabular report (`COMMAND PID USER FD TYPE DEVICE SIZE/OFF NODE NAME`) to `stdout`; `-t` outputs terse PIDs only (ideal for piping to `kill`).
7. **Side effects**: None (read-only), though scanning thousands of processes with DNS resolution can be slow without `-n -P`.
8. **Permissions**: Non-root users can only inspect their own processes' FDs; `root` (or `CAP_DAC_READ_SEARCH` + `CAP_SYS_PTRACE`) is required to inspect other users' `/proc/<PID>/fd`.
9. **Exit status**: `0` if matching open files found; `1` if none found or error.
10. **Verification**: Cross-check with `ls -l /proc/<PID>/fd` or `ss -tulpn` (for sockets).
11. **Error diagnosis**: `lsof: WARNING: can't stat() fuse.gvfsd-fuse file system` -> FUSE mount owned by another user; harmless warning, suppress with `-e /run/user/...` or inspect target directly.
12. **Discovery**: `man 8 lsof`, `lsof -h`.
13. **Distribution/version notes**: Identical upstream tool on Debian and RHEL; not installed in minimal container images by default.

### 7.4 `modprobe` (Load/Unload Kernel Modules)

1. **Binary identity**: `/usr/sbin/modprobe`; package `kmod`.
2. **Purpose & problem solved**: Intelligently loads or removes kernel modules while automatically resolving dependency chains from `modules.dep.bin` and applying `/etc/modprobe.d/` options/blacklists (unlike raw `insmod`, which takes a `.ko` path and ignores dependencies).
3. **Syntax grammar**: `modprobe [options] modulename [module parameters...]`
4. **Options & modifiers**:
   - `-r` / `--remove`: Unload module and unused dependencies.
   - `-v` / `--verbose`: Print `insmod`/`rmmod` actions.
   - `-n` / `--dry-run`: Simulate without modifying kernel.
   - `--show-depends`: Print dependency tree for a module.
   - `-c`: Dump effective parsed configuration (options, aliases, blacklists).
5. **Input**: Module name (e.g., `br_netfilter`), `/lib/modules/$(uname -r)/modules.dep.bin`, `/etc/modprobe.d/*.conf`, `/proc/cmdline`.
6. **Output**: Silent on success unless `-v` or `-c`; diagnostics to `stderr`.
7. **Side effects**: Inserts/removes executable code in ring 0; creates `/sys/module/<name>/` and `/dev` nodes.
8. **Permissions**: Requires `root` / `CAP_SYS_MODULE` (blocked entirely if kernel lockdown or Secure Boot unsigned module enforcement rejects it).
9. **Exit status**: `0` on success; `1` on error (missing module, dependency failure, or module in use during `-r`).
10. **Verification**: `lsmod | grep <mod>`, `modinfo <mod>`, `cat /sys/module/<mod>/parameters/*`.
11. **Error diagnosis**:
    - `modprobe: FATAL: Module foo not found in directory /lib/modules/...` -> Kernel upgraded on disk without rebooting, or driver not compiled.
    - `Operation not permitted` / `Key was rejected by service` -> UEFI Secure Boot requires signed modules.
    - `modprobe: FATAL: Module foo is in use` -> Reference count > 0 in `lsmod`.
12. **Discovery**: `man 8 modprobe`, `man 5 modprobe.d`, `modinfo <module>`.
13. **Distribution/version notes**: Persistent module loading on boot: `/etc/modules-load.d/*.conf` (systemd standard on both Debian and RHEL; Debian also historically reads `/etc/modules`).

---

## 8. Configuration Language

### 8.1 `udev` Rules (`/etc/udev/rules.d/*.rules`)
- **Purpose & parser:** Read by `systemd-udevd` at startup and dynamically via `inotify` when rules change.
- **Lexical & syntactic structure:** Line-oriented, comma-separated `KEY==VALUE` (match) and `KEY=VALUE` / `KEY+=VALUE` (assignment) pairs. Comments start with `#`.
  - Match operators: `==` (equal), `!=` (not equal).
  - Assignment operators: `=` (assign), `+=` (append), `:=` (assign final; cannot be overridden later).
- **Data types & primitives:** Strings (double-quoted `"..."`), shell-style globs (`*`, `?`, `[a-z]`), `ATTR{sysfs_file}`, `ENV{var}`, `KERNEL`, `SUBSYSTEM`.
- **Scope & precedence:** Evaluated in lexical filename order across `/etc/udev/rules.d/` (highest priority, overrides `/usr/lib/udev/rules.d/` of the same filename) and `/run/udev/rules.d/`.
- **Validation:** `udevadm test /sys/class/net/eth0` (dry-run rule evaluation); `udevadm verify` (in newer systemd v254+).
- **Error behavior:** Invalid rule lines are logged to `journald` and skipped (fail-open for remaining rules).

```udev
# Example: Give a specific NVMe/USB device a persistent symlink and group ownership
SUBSYSTEM=="block", ENV{ID_SERIAL_SHORT}=="S4ENNX0N123456", SYMLINK+="app_data", OWNER="root", GROUP="disk", MODE="0660"
```

### 8.2 `/etc/fstab` & `/etc/modprobe.d/*.conf`
- **`/etc/fstab`:** Parsed by `mount -a` and `systemd-fstab-generator` during boot. 6 whitespace-delimited fields: `<fs_spec> <mount_point> <type> <options> <dump> <pass>`. Validation: `findmnt --verify` (always run before rebooting!). Invalid non-`nofail` entries drop the system into `emergency.target`.
- **`/etc/modprobe.d/*.conf`:** Parsed by `modprobe`. Directives: `options <mod> <param=val>`, `blacklist <mod>` (prevents alias autoloading, though explicit `modprobe` still works), `install <mod> /bin/true` (hard-disables loading even via dependencies). Validation: `modprobe -c`.

---

## 9. Installation and Implementation

```bash
# 1. Install lsof and verify procps/kmod (Debian/Ubuntu vs RHEL)
# Debian/Ubuntu:
sudo apt-get update && sudo apt-get install -y lsof procps kmod udev
# RHEL / Rocky / AlmaLinux:
sudo dnf install -y lsof procps-ng kmod systemd-udev

# 2. Persist a kernel module load at boot (e.g., br_netfilter for bridge netfilter)
echo "br_netfilter" | sudo tee /etc/modules-load.d/br_netfilter.conf
sudo modprobe br_netfilter

# 3. Blacklist an unwanted kernel module (e.g., cramfs) cleanly
sudo tee /etc/modprobe.d/disable-cramfs.conf >/dev/null <<'EOF'
blacklist cramfs
install cramfs /bin/false
EOF
```

---

## 10. Verification and Validation

```bash
# 1. Verify kernel module state and parameters
lsmod | grep br_netfilter
modinfo br_netfilter | head -n 10

# 2. Verify /etc/fstab syntax before reboot
sudo findmnt --verify --verbose

# 3. Reload udev rules and trigger device event without reboot
sudo udevadm control --reload-rules
sudo udevadm trigger --subsystem-match=block

# 4. Inspect process FDs and open sockets
lsof -n -P -p $$ | head -n 15
```

---

## 11. Troubleshooting

### 10-Step Diagnostic Workflow
1. Identify whether the fault is **VFS/mount**, **process/signal**, **IPC/FD**, or **kernel module/udev**.
2. Check kernel ring buffer for hardware/driver/VFS errors: `dmesg -T -l err,warn | tail -n 30`.
3. Inspect process state (`ps -eo pid,ppid,stat,wchan:20,comm` — `wchan` shows the exact kernel function where a `D`-state process is blocked).
4. Inspect open FDs: `ls -l /proc/<PID>/fd` or `lsof -p <PID>`.
5. Check mount table and options: `findmnt -a`.
6. Check deleted-but-open files if disk is full: `lsof +L1`.
7. Check `udev` rule matching: `udevadm info -q all -n /dev/sda` and `udevadm test /sys/block/sda`.
8. Check module dependencies and blacklists: `modprobe -n -v <mod>` and `modprobe -c | grep <mod>`.
9. Trace syscalls on failing process: `strace -f -p <PID>` or `strace -e trace=file <cmd>`.
10. Verify `/etc/fstab` with `findmnt --verify` before any reboot.

### Common Failure Modes

| Failure Mode | Root Cause | Resolution |
| :--- | :--- | :--- |
| **`umount: /mnt: target is busy`** | A process has an open FD or `cwd` inside `/mnt`. | `lsof +D /mnt` or `fuser -vm /mnt`; stop process or `cd /` out of `/mnt`. |
| **Disk 100% full in `df -h`, but `du -sh` shows half used** | A running daemon deleted a large log file without closing its FD. | `lsof +L1`; reload daemon (`SIGHUP` or `systemctl reload`) or truncate via `/proc/<PID>/fd/<FD>` (`: > /proc/1234/fd/5`). |
| **Many `<defunct>` (`Z`) processes** | Parent process is alive but failing to call `wait()` on `SIGCHLD`. | Cannot `kill -9` a zombie (it is already dead). Signal `SIGCHLD` to parent or restart the buggy parent process. |
| **Process in `D` state ignores `kill -9`** | Process is in uninterruptible sleep waiting on hung NFS/disk I/O. | Fix underlying storage/NFS connectivity or reboot; `SIGKILL` is queued until kernel syscall returns. |

---

## 12. Security

- **Hardening Kernel Module Loading:** In high-security environments, disable runtime module loading after boot via `sysctl -w kernel.modules_disabled=1` (one-way latch until reboot), or require cryptographic signatures (`CONFIG_MODULE_SIG_FORCE=y` + UEFI Secure Boot).
- **Hiding `/proc` from Other Users:** Mount `/proc` with `hidepid=2` (and `gid=proc` if monitoring tools need access) so unprivileged users cannot read other users' `/proc/<PID>/cmdline` or `/proc/<PID>/environ`.
- **UNIX Socket Permissions:** Always set explicit `0660` permissions and group ownership on `/run/*.sock` files; `AF_UNIX` socket access is governed by VFS permissions on the socket file (unlike TCP loopback).
- **Race Conditions in `/tmp` & Symlink Attacks:** Never create predictable filenames in `/tmp`; use `mktemp`. Kernel `fs.protected_symlinks=1` and `fs.protected_hardlinks=1` (enabled by default on modern Debian/RHEL) prevent symlink/hardlink hijacking in world-writable sticky directories.

---

## 13. Advanced Engineering

- **Zero-Copy & `epoll` Scalability:** High-performance proxies (`nginx`, `haproxy`) avoid `read()`/`write()` user-kernel copies using `sendfile(2)` / `splice(2)` and monitor tens of thousands of FDs in O(1) via `epoll(7)` rather than O(N) `select()`/`poll()`.
- **Filesystem Mount Options for Performance:** Mounting high-churn filesystems with `noatime` or `relatime` avoids synchronous metadata writes on every `read()`.
- **FD Limits:** A single process defaults to `1024` soft / `1048576` hard open FDs (`ulimit -n`); high-concurrency servers require raising `LimitNOFILE=` in systemd units.

---

## 14. Practical Laboratories

### Lab B2.1: Inodes, Deleted-But-Open Files, Signals, and `lsof` Fault Injection

1. **Learning objective:** Observe inode persistence with open FDs, differentiate hard links vs. symlinks, and diagnose a simulated "full disk with missing files" and `umount` busy fault.
2. **Required knowledge:** Sections 3, 5, 7, and 11.
3. **Required environment:** Linux VM/container with `lsof`, `ps`, `kill`, `coreutils`.
4. **System topology:** Single-host Linux kernel VFS + userspace `bash`/`tail`.
5. **Naming plan:** `/tmp/sea-lab-b2/` workspace.
6. **Initial conditions:** Standard user with `sudo`.
7. **Tasks:**
   - **Task A (Links):** Create `/tmp/sea-lab-b2/a.txt`, create hard link `b.txt` and symlink `c.txt`. Compare `stat -c '%i %h %F' a.txt b.txt c.txt`. Delete `a.txt` and test `cat b.txt` vs `cat c.txt`.
   - **Task B (Deleted-but-open FD):** Start a background writer holding an FD open: `(while true; do echo "data"; sleep 1; done) > /tmp/sea-lab-b2/stream.log &`, record `$PID`, then `rm /tmp/sea-lab-b2/stream.log`.
   - **Task C (Recover via `/proc/PID/fd`):** Run `lsof +L1` to find the deleted file, inspect `/proc/$PID/fd/1`, and read the live stream from `/proc/$PID/fd/1`.
8. **Expected behavior:** `b.txt` remains readable after `a.txt` is deleted; `c.txt` breaks. `stream.log` disappears from `ls`, yet `lsof +L1` shows `(deleted)` and `/proc/$PID/fd/1` still receives data.
9. **Verification commands & expected outputs:**
   - `lsof +L1 | grep stream.log` -> shows `deleted` with `nlink=0`.
   - `kill -0 "$PID"` -> exits `0` while running; `kill -TERM "$PID"` terminates it and frees the inode.
10. **Failure scenarios (Fault Injection):**
    - Fault 1 (Busy mount): Mount a `tmpfs` at `/tmp/sea-lab-b2/mnt` (`sudo mount -t tmpfs tmpfs /tmp/sea-lab-b2/mnt`), open a shell or `sleep 300 < /tmp/sea-lab-b2/mnt/lock &` inside it, and run `sudo umount /tmp/sea-lab-b2/mnt` -> observe `target is busy`.
    - Fault 2 (Unresponsive signal): Trap `SIGTERM` in a subshell (`bash -c 'trap "" TERM; sleep 60' &`), send `kill -TERM`, observe it ignores `SIGTERM`, then terminate with `kill -KILL`.
11. **Systematic troubleshooting guide:** Use `lsof +D /tmp/sea-lab-b2/mnt` to identify the blocking PID, inspect `/proc/<PID>/fd`, and terminate cleanly.
12. **Cleanup and recovery:** Kill background jobs, `sudo umount /tmp/sea-lab-b2/mnt 2>/dev/null || true`, `rm -rf /tmp/sea-lab-b2`.
13. **Further experiments:** Create a named pipe (`mkfifo p`), write to it in one terminal, read in another, and inspect `ls -l p` and `/proc/<PID>/fd/`.

---

## 15. Assessment

| Level | Competency Question / Task | Expected Answer / Verification Criteria |
| :--- | :--- | :--- |
| **Level 1 (Recall)** | What are the three standard file descriptors and their numeric IDs? | `0` (`stdin`), `1` (`stdout`), `2` (`stderr`). |
| **Level 2 (Comprehension)** | Why can a hard link not span two different mounted filesystems, whereas a symlink can? | Hard links reference an inode number directly, which is only unique within a single filesystem; symlinks store a pathname string resolved by VFS. |
| **Level 3 (Application)** | Write a one-liner to find which process is listening on TCP port `8080` without DNS or port-name resolution. | `lsof -n -P -i TCP:8080` (or `ss -tulpn 'sport = :8080'`). |
| **Level 4 (Analysis)** | `df -h /var` shows 100% full, but `du -sh /var/*` totals only 40% of the disk. Explain the exact kernel mechanism and how to resolve it without rebooting. | A running process unlinked (`rm`) a file while still holding an open FD (`nlink == 0`, refcount > 0). Find it with `lsof +L1` and truncate `/proc/<PID>/fd/<FD>` or reload/restart the process. |
| **Level 5 (Synthesis)** | Design a udev + modprobe configuration that ensures a specific USB-to-serial adapter always appears at `/dev/ttyConsole` with group `dialout` (`0660`) and prevents the `usb_storage` module from ever loading. | `/etc/udev/rules.d/99-console.rules` matching `SUBSYSTEM=="tty", ATTRS{idVendor}=="...", SYMLINK+="ttyConsole", GROUP="dialout", MODE="0660"`; `/etc/modprobe.d/no-usb-storage.conf` with `blacklist usb_storage` and `install usb_storage /bin/false`. |

---

## 16. References

1. **Linux `man-pages`**: `proc(5)`, `sysfs(5)`, `inode(7)`, `signal(7)`, `unix(7)`, `epoll(7)`, `clone(2)`, `fork(2)`, `execve(2)`, `lsof(8)`, `ps(1)`, `kill(1)`, `modprobe(8)`, `udev(7)`, `fstab(5)`
2. **Linux Kernel Documentation**: *The Virtual Filesystem (VFS)* (`Documentation/filesystems/vfs.rst`) — https://docs.kernel.org/filesystems/vfs.html
3. **systemd / udev Upstream Documentation**: `udev(7)` and `systemd-udevd.service(8)` — https://www.freedesktop.org/software/systemd/man/udev.html
4. **POSIX.1-2017 / IEEE Std 1003.1**: *System Interfaces* (`fork`, `exec`, `pipe`, `kill`)
