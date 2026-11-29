# B2: Kernel Interfaces, VFS, Processes, IPC, and Hardware Abstraction

> **Module Status:** `Published` | **Domain:** B — Linux Fundamentals and Kernel Internals | **Prerequisites:** B1 (Linux Architecture & Shell)

---

## 1. Introduction and Problem Definition

An operating system kernel must unify radically different storage media (NVMe SSDs, USB flash drives, network filesystems, in-memory RAM disks, and kernel telemetry) under a single coherent API, while simultaneously scheduling thousands of concurrent execution contexts (processes and threads) and allowing them to exchange data safely. Without a Virtual File System (VFS) abstraction, every application would need separate code paths for `ext4`, `xfs`, `nfs`, and hardware devices. Without structured process creation, signal delivery, and Inter-Process Communication (IPC), multi-service systems could not coordinate, reload configuration, or gracefully shut down.

Linux solves these problems through:
1. **The Virtual File System (VFS):** A kernel-level object-oriented abstraction (superblocks, inodes, dentries, file objects) that presents all filesystems, devices (`/dev`), and kernel state (`/proc`, `/sys`) as files and directories.
2. **Unified Task & Signal Model:** Processes and threads are represented uniformly as `task_struct` kernel objects created via `clone()`/`fork()`, replaced via `execve()`, and controlled asynchronously via POSIX signals.
3. **Dynamic Hardware & Module Subsystems:** `udev` + `sysfs` (`/sys`) + `devtmpfs` (`/dev`) dynamically manage device nodes and hotplug events, while Loadable Kernel Modules (LKMs) allow drivers and filesystems to be loaded into ring 0 on demand via `modprobe`.

---

## 2. History and Evolution

### The Genesis of Kernel Interfaces
1. **VFS (SunOS 2.0, 1985 → Linux 0.96, 1992):** Sun Microsystems introduced the VFS/vnode interface to support NFS alongside local UFS. Linux adopted a clean VFS layer early on, enabling support for 50+ filesystems (`ext4`, `xfs`, `btrfs`, `tmpfs`, `procfs`, `sysfs`).
2. **`clone()` and NPTL (Linux 2.6, 2003):** Early Linux threads (`LinuxThreads`) had POSIX compliance issues. Kernel 2.6 + the Native POSIX Thread Library (NPTL) introduced thread groups (`tgid`), `CLONE_THREAD`, and futexes (`futex(2)`), making thread creation O(1) and POSIX-compliant.
3. **`devfs` → `udev` → `devtmpfs` (2003–2010):** Static `/dev` directories with thousands of pre-created device nodes were replaced by userspace `udev` listening to kernel `uevent` netlink messages, later paired with kernel-managed `devtmpfs` for instant boot-time device availability.

### The Mechanics of Files, Links, and Processes
Rather than memorizing disconnected definitions, understand how these kernel structures cooperate in production:
- **The Virtual File System (`VFS`)**: The kernel abstraction layer routing generic syscalls (`openat`, `read`, `write`, `statx`) to filesystem-specific drivers without applications knowing the disk format.
- **Inodes (`struct inode`)**: The filesystem's fundamental metadata record storing file type, permissions, owner UID/GID, byte size, timestamps, link count, and storage block pointers. Crucially, the inode **does not store the filename**.
- **Directory Entries (`dentry`)**: An in-memory VFS cache object linking a human-readable path name to an underlying inode number, accelerating directory traversals.
- **File Descriptors (FD)**: Small non-negative integers (`0`, `1`, `2`, ...) indexing into a process's `files_struct` array, pointing to the kernel's open file descriptions.
- **Hard Links vs. Symbolic Links**: A hard link creates an additional directory entry pointing directly to an existing inode number on the same filesystem. A symbolic link (symlink) is a distinct inode (`S_IFLNK`) containing a pathname string that is dynamically resolved across filesystems.
- **Process and Thread Unity**: Both are represented by `struct task_struct`. Threads within a process share the same virtual memory space (`mm_struct`) and open files (`files_struct`) via `CLONE_VM` and `CLONE_FILES`, while maintaining independent CPU registers, user stacks, and thread IDs (TID).
- **Process Termination Lifecycle**: When a process terminates, its memory is released, but its entry in the kernel task table lingers as a **Zombie (`Z`)** until its parent collects its exit status via `waitpid()`. If the parent exits first, the child becomes an **Orphan** and is automatically reparented to PID 1 (`systemd`).
- **Loadable Kernel Modules (`LKM`)**: ELF binary objects (`.ko`) linked directly into the running kernel's ring 0 address space, extending hardware driver and filesystem support without rebooting.

---

## 3. Fundamentals

### 3.1 VFS, Inodes, Open File Descriptions, and Links

**Problem:** How can two processes share a single file's read/write offset, and why does deleting a file while a daemon is writing to it not free disk space?

**Mental Model:** The kernel maintains three distinct layers between a process and disk blocks:
1. **Per-process FD table (`files_struct`):** Maps integers (`0`, `1`, `2`, `3`...) to an Open File Description.
2. **System-wide Open File Description (`struct file`):** Tracks the current byte offset (`f_pos`), access mode (`O_RDONLY`/`O_WRONLY`), and points to the inode.
3. **VFS Inode (`struct inode`):** Tracks two separate reference counts—the on-disk **hard link count (`nlink`)** and the in-memory **open reference count (`i_count`)**.

A filename does **not** live inside an inode; it lives inside a directory's data blocks as a `(filename, inode_number)` pair. When you run `rm app.log`, the kernel removes the directory entry and decrements `nlink` to `0`. However, as long as a daemon holds an open FD (`i_count > 0`), the kernel **cannot** reclaim the inode's data blocks until the daemon closes the FD or exits!

| Property | Hard Link (`ln src dst`) | Symbolic Link (`ln -s target link`) |
| :--- | :--- | :--- |
| **Inode Number** | Identical to target (`stat` shows same `Inode:`). | Distinct inode of type `symbolic link`. |
| **Link Count (`nlink`)** | Increments target inode's link count (`+1`). | Does not affect target's link count. |
| **Deleting Original** | Data persists until **all** hard links are unlinked (`nlink == 0`) **and** no open FDs remain. | Link becomes a **dangling/broken symlink** (`ENOENT` on `open()`). |
| **Cross-Filesystem** | **Forbidden** (`EXDEV`) — inode numbers are only unique per filesystem. | **Allowed** — stores a path string. |
| **Directories** | **Forbidden** (prevents VFS traversal cycles). | **Allowed**. |

### 3.2 File Descriptors, Redirection, and Order of Operations

Every process inherits three standard file descriptors by convention: `0` (`stdin`), `1` (`stdout`), and `2` (`stderr`). Open file descriptors for any process are exposed as symlinks under `/proc/<PID>/fd/`.

**Mechanism & Redirection Order Trap:** Bash processes redirections strictly **left to right**:
- **Correct (`cmd > out.txt 2>&1`):**
  1. `open("out.txt", O_WRONLY|O_CREAT|O_TRUNC, 0666)` returns FD `3`; `dup2(3, 1)` points `stdout` (`1`) to `out.txt`.
  2. `dup2(1, 2)` points `stderr` (`2`) to whatever `stdout` (`1`) currently points to (`out.txt`). Both streams go to `out.txt`.
- **Broken (`cmd 2>&1 > out.txt`):**
  1. `dup2(1, 2)` points `stderr` (`2`) to the *original* `stdout` (the terminal).
  2. `dup2(3, 1)` redirects `stdout` (`1`) to `out.txt`, leaving `stderr` still writing to the terminal!

### 3.3 Signals

| Signal | Number (x86_64/ARM64) | Default Action | Catchable / Blockable? | Engineering Purpose |
| :--- | :--- | :--- | :--- | :--- |
| **`SIGHUP`** | `1` | Terminate | Yes | Hangup; daemons (`nginx`, `sshd`, `rsyslogd`) conventionally reload configuration. |
| **`SIGINT`** | `2` | Terminate | Yes | Interactive interrupt (`Ctrl+C` from TTY driver). |
| **`SIGKILL`** | `9` | Terminate | **No** (kernel-enforced) | Immediate termination; process cannot clean up locks, temp files, or flush buffers. |
| **`SIGTERM`** | `15` | Terminate | Yes | Graceful shutdown request (default for `kill` and `systemd` stop). |
| **`SIGCHLD`** | `17` | Ignore | Yes | Sent by kernel to parent when a child stops or terminates; triggers `waitpid()`. |
| **`SIGSTOP` / `SIGCONT`** | `19` / `18` | Stop / Continue | `SIGSTOP`: **No** | Pause/resume execution (`Ctrl+Z` sends `SIGTSTP`, which *is* catchable). |

**Engineering Trade-off (`SIGTERM` vs. `SIGKILL`):** Always send `SIGTERM` first so databases and workers can flush dirty pages to disk and remove `.pid`/`.lock` files. Reserve `SIGKILL` (`kill -9`) as a last resort; even `SIGKILL` cannot terminate a process stuck in `D` (uninterruptible sleep) waiting on hung NFS or disk I/O.

### 3.4 Inter-Process Communication (IPC)

| IPC Mechanism | Kernel Object / Path | Characteristics & Engineering Trade-off |
| :--- | :--- | :--- |
| **Anonymous Pipe (`\|`)** | `pipe2()` ring buffer in kernel RAM (default 64 KiB) | Unidirectional byte stream between related processes (parent/child). Zero filesystem footprint; blocks when buffer is full. |
| **Named Pipe (FIFO)** | `mkfifo` inode (`p` type) | Unidirectional byte stream between unrelated processes via filesystem path. |
| **UNIX Domain Socket** | `AF_UNIX` socket (`/run/*.sock` or abstract `@name`) | Bidirectional (`SOCK_STREAM`/`SOCK_DGRAM`), passes FDs (`SCM_RIGHTS`) and peer credentials (`SO_PEERCRED`). **Trade-off vs. TCP loopback (`127.0.0.1`):** ~2x lower latency (bypasses TCP/IP stack & checksums) and governed by VFS file permissions (`0660`), but cannot span hosts. |
| **POSIX Shared Memory** | `shm_open()` -> `/dev/shm/*` (`tmpfs`) + `mmap()` | Fastest zero-copy memory sharing between processes; requires explicit synchronization (semaphores/futexes) to avoid race conditions. |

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

### 7.0 13-Dimension Quick-Reference Summary

| Dimension | `ps` | `kill` | `lsof` | `modprobe` |
| :--- | :--- | :--- | :--- | :--- |
| **1. Binary Identity** | `/usr/bin/ps`; `procps` / `procps-ng` | Bash builtin & `/usr/bin/kill` (`util-linux`) | `/usr/bin/lsof`; pkg `lsof` | `/usr/sbin/modprobe`; pkg `kmod` |
| **2. Purpose** | Point-in-time snapshot of processes from `/proc` | Deliver POSIX signal (`kill(2)`) to PID/PGID | Map open FDs, sockets, & maps to PIDs | Load/unload LKMs with dependency resolution |
| **3. Syntax** | `ps [options]` (BSD, UNIX `-`, GNU `--`) | `kill [-s sig \| -num] pid \| %job...` | `lsof [options] [names]` | `modprobe [options] modname [params...]` |
| **4. Key Options** | `aux`, `-ef`, `-eLf`, `-o`, `--forest` | `-15`/`-TERM`, `-9`/`-KILL`, `-1`/`-HUP`, `-0`, `-l` | `-p`, `-i`, `-n`, `-P`, `+D`, `+L1`, `-t` | `-r`, `-v`, `-n`, `--show-depends`, `-c` |
| **5. Input** | `/proc/<PID>/{stat,status,cmdline}` | Signal spec + PID(s) or `%job` | `/proc/<PID>/{fd,maps}` & `/proc/net/*` | Module name, `modules.dep.bin`, `modprobe.d` |
| **6. Output** | Tabular text to `stdout` | Silent on success; `stderr` on error | Tabular report (`-t` for PIDs only) | Silent unless `-v`/`-c`; errors to `stderr` |
| **7. Side Effects** | None (read-only) | Terminates, stops, or signals target process | None (read-only; slow without `-n -P`) | Inserts/removes ring 0 code; creates `/sys/module` |
| **8. Permissions** | All PIDs unless `/proc` `hidepid=1\|2` | Same UID/EUID or `CAP_KILL` | Own PIDs; `root` for other users' FDs | `root` / `CAP_SYS_MODULE` (Secure Boot signed) |
| **9. Exit Codes** | `0` match; `1` no match/error | `0` OK; `1` failure | `0` found; `1` none/error | `0` OK; `1` missing/in-use/rejected |
| **10. Verification** | `pgrep -a`, `ls /proc/[0-9]*` | `kill -0 <PID>` | `ls -l /proc/<PID>/fd`, `ss -tulpn` | `lsmod`, `modinfo`, `/sys/module/<mod>` |
| **11. Error Diagnosis** | `D` state = hung I/O; `Z` = zombie | `EPERM` diff UID; `ESRCH` exited | FUSE warning on other user's mount | `not found` = kernel upgraded without reboot |
| **12. Discovery** | `man 1 ps`, `ps --help all` | `help kill`, `man 1 kill`, `man 7 signal` | `man 8 lsof`, `lsof -h` | `man 8 modprobe`, `man 5 modprobe.d` |
| **13. Distro Notes** | `procps-ng` v4.x on Debian 12 / RHEL 9 | Builtin supports `%job`; external does not | Often absent on minimal cloud images | Persistent load: `/etc/modules-load.d/*.conf` |

---

### 7.1 Primary Command Pedagogy: `ps`

#### A. Problem & Motivation
When a server slows down or a service hangs, operators need an immediate, scriptable snapshot of running processes, their parent-child hierarchy, CPU/memory footprint, and exact kernel wait state—without the interactive terminal overhead of `top`/`htop`.

#### B. Command Identity
- **Binary:** `/usr/bin/ps`; package `procps` (Debian/Ubuntu) or `procps-ng` (RHEL-family).

#### C. Syntax Grammar
```text
ps [BSD_options | -UNIX_options | --GNU_long_options]
```
*(Note: `ps` famously accepts BSD options without a dash like `ps aux`, UNIX options with a dash like `ps -ef`, and GNU `--long` options—never mix `ps -aux` because `-u x` means "processes owned by user `x`" in UNIX mode!)*

#### D. Token-by-Token Explanation of a Real Command
```bash
ps -eo pid,ppid,stat,wchan:20,comm --forest
```
- `ps`: Invokes `/usr/bin/ps`.
- `-e`: UNIX-style flag selecting **every** process on the system (equivalent to `-A`).
- `-o pid,ppid,stat,wchan:20,comm`: Custom output column specification:
  - `pid`: Process ID.
  - `ppid`: Parent Process ID (traces who spawned whom).
  - `stat`: Multi-character process state (`R` running, `S` sleeping, `D` uninterruptible I/O sleep, `Z` zombie, `s` session leader, `+` foreground).
  - `wchan:20`: Kernel function name where a sleeping process is currently blocked (truncated/padded to 20 chars)—invaluable for diagnosing `D`-state hangs!
  - `comm`: Executable command name (15-char `task_struct->comm`; use `args` for full CLI).
- `--forest`: Draws an ASCII art parent-child process tree.

#### E. Engineering Decision Analysis
- **When to use `ps -eo` vs `ps aux`:** Use `ps aux` for quick interactive glances. Use `ps -eo ... --no-headers` in automation scripts because custom columns guarantee stable field positions and expose `ppid` and `wchan`.
- **Threads:** Add `-L` (or `-T -p <PID>`) to inspect individual kernel threads (LWPs / SPIDs).

#### F. Input/Output Semantics
- **Input:** Reads `/proc/<PID>/stat`, `/proc/<PID>/status`, and `/proc/<PID>/cmdline`.
- **Output:** Tabular text to `stdout`; option/syntax errors to `stderr`.

#### G. Reproducible Execution & Observation
```bash
$ ps -eo pid,ppid,stat,wchan:16,comm --forest | head -n 6
    PID    PPID STAT WCHAN            COMMAND
      1       0 Ss   ep_poll          systemd
    512       1 Ss   ep_poll          systemd-journald
    740       1 Ss   ep_poll          sshd
   1024     740 Ss   -                \_ sshd
   1035    1024 Ss   wait             \_ bash
```

#### H. Variations & Counterexamples
- **Sort by memory or CPU:** `ps -eo pid,ppid,%mem,%cpu,comm --sort=-%mem | head -n 10`.
- **Counterexample (`ps aux | grep nginx`):** `grep nginx` often matches *itself* in the process list. Use `pgrep -a nginx` or `ps -C nginx -o pid,args`.

#### I. Verification & Troubleshooting
- If a process shows `STAT` = `D`, check `wchan` (e.g., `nfs_wait_bit_killable` points directly to a hung NFS mount).
- If `ps` omits other users' processes, `/proc` is mounted with `hidepid=1` or `hidepid=2` (`findmnt /proc`).

#### J. Discovery & Transfer
- `man 1 ps`, `ps --help all` (lists every valid `-o` format specifier), `ps L`.

---

### 7.2 Primary Command Pedagogy: `lsof`

#### A. Problem & Motivation
Three classic production incidents cannot be solved by `ps` or `df` alone: (1) `umount` fails with `target is busy`; (2) `df -h` shows 100% disk full while `du -sh` shows 40% used; (3) an unknown process is holding TCP port `8080`. `lsof` bridges the gap between the VFS/network stack and owning PIDs.

#### B. Command Identity
- **Binary:** `/usr/bin/lsof`; package `lsof`.

#### C. Syntax Grammar
```text
lsof [options] [names]
```

#### D. Token-by-Token Explanation of a Real Command
```bash
lsof -n -P -i TCP:8080
```
- `lsof`: Invokes `/usr/bin/lsof`.
- `-n`: Disables reverse DNS lookups on IP addresses (prevents multi-second hangs when DNS is slow/unreachable).
- `-P`: Disables `/etc/services` port-name translation (prints `8080` instead of `http-alt`).
- `-i TCP:8080`: Filters for Internet sockets using protocol `TCP` on port `8080`.

#### E. Engineering Decision Analysis
- **When to use `lsof` vs `ss`:** For network sockets alone, `ss -tulpn` is much faster (queries netlink directly without scanning every `/proc/<PID>/fd`). Use `lsof` when you need VFS files, deleted-but-open inodes (`+L1`), or busy mountpoints (`+D`).

#### F. Input/Output Semantics
- **Input:** Scans `/proc/<PID>/fd/`, `/proc/<PID>/maps`, `/proc/<PID>/cwd`, and `/proc/net/*`.
- **Output:** Columns `COMMAND PID USER FD TYPE DEVICE SIZE/OFF NODE NAME` to `stdout`. Note `FD` suffixes: `cwd` (working dir), `txt` (executable), `mem` (mmap'd library), `3u` (FD 3 open read/write), `4r` (read), `5w` (write).

#### G. Reproducible Execution & Observation
```bash
$ sudo lsof +L1
COMMAND   PID USER   FD   TYPE DEVICE SIZE/OFF NLINK NODE NAME
python3  4120 root    1w   REG  259,1  1048576     0 9912 /var/log/app.log (deleted)
```

#### H. Variations & Counterexamples
- **Find what blocks `umount /mnt/data`:** `sudo lsof +D /mnt/data` (or `fuser -vm /mnt/data`).
- **Terse PID output for scripting:** `lsof -t -i TCP:8080` prints only PIDs.
- **Counterexample (forgetting `-n -P`):** Running `sudo lsof -i` on an air-gapped server with broken DNS can hang for 30+ seconds per socket waiting on PTR timeouts.

#### I. Verification & Troubleshooting
- `lsof: WARNING: can't stat() fuse.gvfsd-fuse`: Harmless warning when root scans a desktop user's FUSE mount; suppress with `-e /run/user/...`.
- Always run with `sudo` when investigating system daemons; unprivileged `lsof` silently skips other users' `/proc/<PID>/fd`.

#### J. Discovery & Transfer
- `man 8 lsof`, `lsof -h`, `ss(8)`, `fuser(1)`.

---

### 7.3 Primary Command Pedagogy: `modprobe`

#### A. Problem & Motivation
The Linux kernel supports thousands of drivers and subsystems as Loadable Kernel Modules (`.ko`). Loading a module with raw `insmod /path/to/foo.ko` fails if its prerequisite modules aren't loaded yet, ignores `/etc/modprobe.d/` blacklists, and requires knowing the exact filesystem path. `modprobe` automates dependency resolution, parameter injection, and blacklisting.

#### B. Command Identity
- **Binary:** `/usr/sbin/modprobe`; package `kmod`.

#### C. Syntax Grammar
```text
modprobe [options] modulename [module_parameters...]
```

#### D. Token-by-Token Explanation of a Real Command
```bash
sudo modprobe -v br_netfilter
```
- `sudo`: Elevates to `root` (`CAP_SYS_MODULE` is required to modify ring 0 kernel code).
- `modprobe`: Invokes `/usr/sbin/modprobe`.
- `-v` (`--verbose`): Prints the exact `insmod` commands executed in dependency order (e.g., loading `bridge` / `stp` / `llc` if needed before `br_netfilter`).
- `br_netfilter`: Logical module name (not a file path; `modprobe` resolves it via `/lib/modules/$(uname -r)/modules.dep.bin`).

#### E. Engineering Decision Analysis
- **`modprobe` vs `insmod`:** Always use `modprobe` in production. Use `insmod` only when testing an out-of-tree `.ko` file during kernel driver development before running `depmod -a`.

#### F. Input/Output Semantics
- **Input:** Module name, `/lib/modules/$(uname -r)/modules.dep.bin`, `/etc/modprobe.d/*.conf`, `/proc/cmdline`.
- **Output:** Silent on success unless `-v` or `-c` is passed; errors go to `stderr`.

#### G. Reproducible Execution & Observation
```bash
$ modprobe --show-depends br_netfilter
insmod /lib/modules/6.8.0-45-generic/kernel/net/llc/llc.ko.zst
insmod /lib/modules/6.8.0-45-generic/kernel/net/802/stp.ko.zst
insmod /lib/modules/6.8.0-45-generic/kernel/net/bridge/bridge.ko.zst
insmod /lib/modules/6.8.0-45-generic/kernel/net/bridge/br_netfilter.ko.zst
```

#### H. Variations & Counterexamples
- **Dry-run unload:** `sudo modprobe -r -n -v br_netfilter`.
- **Dump effective config:** `modprobe -c | grep -E 'blacklist|options'`.
- **Counterexample (kernel upgrade without reboot):** Running `modprobe` after `apt upgrade` / `dnf update` installed a new kernel fails with `Module foo not found in directory /lib/modules/<old-uname-r>` because the old module tree was removed while the old kernel is still running in RAM.

#### I. Verification & Troubleshooting
- Verify loaded modules: `lsmod | grep br_netfilter`.
- Inspect module metadata & parameters: `modinfo br_netfilter` and `cat /sys/module/<mod>/parameters/*`.
- `Key was rejected by service`: UEFI Secure Boot is enabled and the `.ko` is unsigned.

#### J. Discovery & Transfer
- `man 8 modprobe`, `man 5 modprobe.d`, `man 8 depmod`, `man 8 lsmod`.

---

## 8. Configuration Language

### 8.1 `udev` Rules (`/etc/udev/rules.d/*.rules`)

**Problem:** Kernel device names like `/dev/sda`, `/dev/sdb`, or `eth0` are assigned in non-deterministic probe order at boot. `udev` rules match hardware attributes from `sysfs` and apply deterministic symlinks, permissions, and module actions.

#### Character-Level & Semantic-Level Grammar
Each non-empty, non-comment (`#`) line is a **comma-separated** list of `KEY<operator>"VALUE"` tokens:

```udev
SUBSYSTEM=="block", ENV{ID_SERIAL_SHORT}=="S4ENNX0N123456", SYMLINK+="app_data", OWNER="root", GROUP="disk", MODE="0660"
```

- **Delimiters & Quoting:**
  - Tokens are separated by `,` (comma + optional whitespace).
  - Every `VALUE` **must** be enclosed in double quotes `"..."`.
  - Use `\` at end-of-line for multi-line rules.
- **Match Operators (evaluated as AND conditions):**
  - `==`: Equal (supports shell-style globs `*`, `?`, `[a-z]`).
  - `!=`: Not equal.
- **Assignment Operators (executed if all match conditions succeed):**
  - `=`: Assign (overwrites any previous value).
  - `+=`: Append to a list (critical for `SYMLINK+=` and `TAG+=` so you don't wipe out existing symlinks!).
  - `:=`: Assign **final** value (locks the key so later rules cannot override it).
- **`ATTR{}` vs `ATTRS{}` Trap:**
  - `ATTR{file}` reads a `sysfs` attribute on the **exact device** generating the event.
  - `ATTRS{file}` walks **up** the parent `sysfs` tree (e.g., USB hub/controller). **Rule:** All `ATTRS{}` keys in a single rule must match the *same* parent device—never mix `ATTRS{}` from two different ancestor levels in one line!
- **Scope & Precedence:** Evaluated in lexical filename order (`10-*.rules` before `99-*.rules`). `/etc/udev/rules.d/` (admin) overrides `/usr/lib/udev/rules.d/` (vendor) of the same filename; `/run/udev/rules.d/` holds runtime rules.
- **Validation & Error Behavior:** Test with `udevadm test /sys/class/net/eth0` (or `udevadm verify` in systemd v254+). Invalid lines are logged to `journald` and skipped (fail-open for remaining rules).

### 8.2 `/etc/fstab` & `/etc/modprobe.d/*.conf`

- **`/etc/fstab`:** Parsed by `mount -a` and `systemd-fstab-generator` during boot. Six whitespace-delimited fields:
  `<fs_spec> <mount_point> <type> <options> <dump> <pass>`
  - *Always* use `UUID=...` or `PARTUUID=...` instead of `/dev/sdb1`.
  - Add `nofail` for non-critical external/data mounts—an invalid non-`nofail` entry drops the server into `emergency.target` on reboot!
  - **Validation:** `sudo findmnt --verify --verbose` (mandatory before rebooting).
- **`/etc/modprobe.d/*.conf`:** Parsed by `modprobe`.
  - `options <mod> <param=val>`: Pass kernel module parameters.
  - `blacklist <mod>`: Prevents hardware-alias autoloading, **but** does *not* stop explicit `modprobe <mod>` or another module pulling it in as a dependency!
  - `install <mod> /bin/false`: Hard-disables loading even via dependencies (overrides the load command with `/bin/false`).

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

# 3. Hard-disable an unwanted kernel module (e.g., cramfs) cleanly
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
