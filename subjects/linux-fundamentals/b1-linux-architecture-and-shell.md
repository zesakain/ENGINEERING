# B1: Linux Architecture, Filesystem Hierarchy, and Shell Internals

**Domain:** B — Linux Fundamentals & Kernel Internals  
**Status:** Complete  
**Prerequisites:** Basic terminal navigation, file editing with nano/vim.

---

## 1. The Engineering Challenge: System Orchestration via Shell and Kernel Interface

In an infrastructure operations environment, engineers do not interact with servers through graphical desktop windows. Servers run headless in remote racks or cloud hypervisors. When a server boots, runs background services, processes requests, or suffers an outage, the system administrator interacts with the operating system kernel almost entirely through a **command shell** (`bash`) running inside a pseudo-terminal (`pty`) session over SSH.

Without understanding how the shell executes commands, how processes inherit environment variables, how input and output streams connect, and where files live according to the Filesystem Hierarchy Standard (FHS), an operator is completely blind. A stray unquoted variable can delete production databases, a missing search path in `$PATH` can cause automated services to fail, and an unhandled exit code in a deployment script can falsely mark broken systems as healthy.

Our operational mission in this lesson:
- Set up a standardized, deterministic shell environment on Debian 12 server `10.0.1.10`.
- Understand and configure the system-wide and user-specific shell initialization files (`/etc/profile`, `/etc/bash.bashrc`, `~/.bashrc`, and `~/.bash_profile`).
- Master Linux process execution: how `bash` parses input, expands variables, forks child processes, establishes redirection with file descriptors (`0`, `1`, `2`), and handles exit codes (`$?`).
- Inspect and navigate the Filesystem Hierarchy Standard (FHS) from kernel virtual filesystems (`/proc`, `/sys`, `/dev`) to configuration (`/etc`), runtime volatile states (`/run`), and persistent data (`/var`).
- Build and execute rigorous shell pipelines with strict error trapping (`set -euo pipefail`).
- Break shell configurations and scripts, diagnose standard stream and variable defects, and fix them.

---

## 2. Step 1: Inspect System Architecture and Essential Shell Utilities

Log in to the server `10.0.1.10` and verify the Linux kernel architecture, userspace shell binary, and core utility paths:

```bash
uname -a && which bash && echo $SHELL
```

### Understand the commands and flags

- `uname`: Queries the kernel via the `uname()` system call to report machine architecture and kernel version.
  - `-a` (`--all`): Prints all available kernel attributes in sequence: kernel name (`Linux`), network node hostname (`server`), kernel release version (e.g., `6.1.0-28-amd64`), build date, hardware architecture (`x86_64`), and operating system GNU/Linux.
- `&&`: Logical AND control operator. The subsequent command executes if and only if the preceding command returns an exit status of `0` (success).
- `which bash`: Searches the colon-separated directory list in the `$PATH` environment variable for an executable named `bash` and prints its absolute path (typically `/usr/bin/bash` or `/bin/bash`).
- `echo $SHELL`: Evaluates the `$SHELL` environment variable, which stores the user's default login shell specified in `/etc/passwd`.

Now install diagnostic utilities used to inspect process execution and terminal environments:

```bash
sudo apt-get update && sudo apt-get install -y procps file strace lsof tree
```

### Understand the packages installed

- `procps`: Provides essential system monitoring utilities including `ps`, `top`, `vmstat`, `w`, `kill`, and `sysctl`.
- `file`: Determines file types by inspecting magic numbers in file headers rather than relying on filename extensions.
- `strace`: Diagnostic tracer that intercepts and records system calls made by a process and signals received by it.
- `lsof`: Lists open file descriptors held by active processes across the entire VFS.
- `tree`: Displays directory trees in a visual depth-indented hierarchy.

---

## 3. Step 2: Configure the User Shell Environment (~/.bashrc)

When an interactive non-login shell starts (for example, opening a subshell or executing commands inside a terminal multiplexer like `tmux`), `bash` reads and executes commands from `~/.bashrc`.

Open `~/.bashrc` in your editor:

```bash
nano ~/.bashrc
```

Append this production configuration block to the end of the file:

```bash
# ==============================================================================
# Production Shell Safety and Environment Configuration
# ==============================================================================

# Prevent accidental overwrites of existing files when using stdout redirection (>)
set -o noclobber

# Set default file creation mask: user=rwx, group=r-x, other=---
umask 027

# Define standard terminal editor and pager
export EDITOR="nano"
export VISUAL="nano"
export PAGER="less"

# Configure command history limits and formatting
export HISTSIZE=10000
export HISTFILESIZE=20000
export HISTCONTROL=ignoredups:erasedups
export HISTTIMEFORMAT="%Y-%m-%d %H:%M:%S "

# Ensure standard local administrative paths are in PATH
export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"

# Standard informative shell prompt: [user@hostname:current_directory]$
export PS1='\[\e[01;32m\]\u@\h\[\e[00m\]:\[\e[01;34m\]\w\[\e[00m\]\$ '

# Aliases for safety and visibility
alias rm='rm -i'
alias cp='cp -i'
alias mv='mv -i'
alias ls='ls --color=auto -F'
alias ll='ls -la --color=auto -F'
```

### Understand what you just configured line by line

- `set -o noclobber`: A shell builtin option. When enabled, bash refuses to overwrite an existing regular file using the standard redirection operator `>`. To deliberately overwrite a file when noclobber is active, you must use the override syntax `>|`. This prevents fatal administrative typos like `cat output > /etc/resolv.conf` when intending to append.
- `umask 027`: Configures the process file mode creation mask. The mask specifies permissions that must **not** be granted when new files or directories are created.
  - Base permissions for new files are `0666` (`rw-rw-rw-`). Subtracting mask `0027` yields `0640` (`-rw-r-----`), meaning the owner has read/write, the primary group has read, and all other users have zero access.
  - Base permissions for new directories are `0777` (`rwxrwxrwx`). Subtracting mask `0027` yields `0750` (`drwxr-x---`), meaning others cannot read, write, or enter the directory.
- `export EDITOR="nano"` and `export VISUAL="nano"`: Sets standard environment variables inspected by utilities like `crontab -e`, `visudo`, and `git commit`. The `export` keyword marks the variable for export to the environment of all subsequent child processes spawned by the shell.
- `export PAGER="less"`: Tells programs displaying multi-page text (like `man` and `systemctl status`) to pipe output through `less` rather than `more` or raw output.
- `export HISTSIZE=10000`: Number of commands to remember in the running shell's memory buffer.
- `export HISTFILESIZE=20000`: Maximum number of command history lines maintained in the persistent disk file `~/.bash_history`.
- `export HISTCONTROL=ignoredups:erasedups`: Controls command history deduplication. `ignoredups` prevents lines matching the previous history entry from being saved. `erasedups` causes any previous lines matching the current line to be purged from the history list before saving.
- `export HISTTIMEFORMAT="%Y-%m-%d %H:%M:%S "`: Stamps each history entry with an ISO 8601 timestamp, essential for post-incident security auditing.
- `export PATH="..."`: Defines the colon-delimited list of directories the shell searches when executing a command without a slash `/`. Placing `/usr/local/sbin` and `/usr/sbin` explicitly guarantees administrative tools are discoverable.
- `export PS1='...'`: Configures the primary interactive prompt string.
  - `\[\e[01;32m\]`: Non-printing escape sequence starting bold green text. Non-printing characters must be enclosed in `\[` and `\]` so bash calculates line wrapping correctly.
  - `\u`: Current username.
  - `@`: Literal character `@`.
  - `\h`: Hostname up to the first dot.
  - `\[\e[00m\]`: Resets terminal color to default.
  - `\w`: Full current working directory (with `$HOME` abbreviated as `~`).
  - `\$`: Displays `#` if EUID is 0 (root), or `$` for normal unprivileged users.
- `alias rm='rm -i'`: Creates a command alias that forces interactive confirmation before deleting files.
- `alias ll='ls -la --color=auto -F'`: Lists files in long format (`-l`), including hidden dotfiles (`-a`), with ANSI color codes and file type indicators (`-F`: `/` for directory, `*` for executable, `@` for symlink).

---

## 4. Step 3: Configure System-Wide Shell Defaults (/etc/profile.d/sysops.sh)

Global shell settings applied to all users during login shells must reside in modular scripts inside `/etc/profile.d/`.

Create a new file `/etc/profile.d/sysops.sh`:

```bash
sudo nano /etc/profile.d/sysops.sh
```

Put this exact script into the file:

```bash
# /etc/profile.d/sysops.sh - System-wide operational defaults for login shells

# Set session inactivity timeout to 15 minutes (900 seconds)
readonly TMOUT=900
export TMOUT

# Ensure core dumps are disabled by default for unprivileged sessions
ulimit -S -c 0 > /dev/null 2>&1

# Record process command execution in audit log
export PROMPT_COMMAND='RETRN_VAL=$?; logger -p local6.notice -t "bash[$$]" "USER=$(whoami) PWD=$PWD CMD=$(history 1 | sed \"s/^[ ]*[0-9]*[ ]*//\") STATUS=$RETRN_VAL"'
```

### Understand what you just configured line by line

- `readonly TMOUT=900`: `TMOUT` is a built-in shell variable. If set to a value greater than zero, `bash` automatically terminates interactive login sessions after that many seconds of keyboard inactivity. Setting it as `readonly` prevents users from overriding or unsetting the variable in their own `~/.bashrc`.
- `ulimit -S -c 0 > /dev/null 2>&1`:
  - `ulimit`: Builtin command to control process resource limits enforced by the Linux kernel.
  - `-S`: Sets the **soft** limit (the current enforceable limit that can be raised up to the hard limit).
  - `-c 0`: Sets maximum core dump size to 0 bytes. This prevents memory dumps containing cleartext passwords or keys from being written to disk if a process crashes.
  - `> /dev/null 2>&1`: Redirects stdout (`1`) to the bit-bucket `/dev/null`, and redirects stderr (`2`) to the same destination descriptor (`&1`), silencing any errors.
- `export PROMPT_COMMAND='...'`: `PROMPT_COMMAND` contains bash code executed right before `bash` displays the primary prompt `PS1`.
  - `RETRN_VAL=$?`: Captures the exit status of the previously executed command before any other command overwrites it.
  - `logger`: Sends an operational syslog message to systemd-journald/rsyslog.
  - `-p local6.notice`: Assigns facility `local6` and severity `notice`.
  - `-t "bash[$$]"`: Tags the message with the current shell's Process ID (`$$`).
  - `CMD=$(history 1 | sed ...)`: Extracts the exact command line executed, enabling tamper-evident operational auditing.

---

## 5. Step 4: Validate and Reload Shell Configuration

Validate the syntax of `/etc/profile.d/sysops.sh` before reloading:

```bash
bash -n /etc/profile.d/sysops.sh
```

### Understand the validation command

- `bash -n`: Syntax check mode (`noexec`). The shell reads and parses the script, verifying matching quotes, braces, syntax tokens, and keywords without executing any commands or mutating system state. If clean, it exits with return code `0`.

Apply the user configuration immediately to your active shell session:

```bash
source ~/.bashrc
```

Verify that the aliases and environment variables took effect:

```bash
alias ll && echo "TMOUT=$TMOUT, HISTSIZE=$HISTSIZE, umask=$(umask)"
```

Expected output:
```
alias ll='ls -la --color=auto -F'
TMOUT=900, HISTSIZE=10000, umask=0027
```

---

## 6. Step 5: Understand Standard Streams and Redirection Mechanics

Every Linux process spawned by the kernel inherits an array of open file descriptors in its `struct task_struct -> struct files_struct`. By POSIX convention, the first three integer indices are reserved:

| File Descriptor (FD) | POSIX Name | Default Source/Sink | Purpose |
| :--- | :--- | :--- | :--- |
| `0` | `stdin` | Keyboard / Terminal input | Stream where the program reads input data |
| `1` | `stdout` | Terminal display | Stream where the program writes normal output |
| `2` | `stderr` | Terminal display | Stream where the program writes error diagnostics |

### Redirection Operators in Practice

Create a test script `stream_test.sh` to observe descriptor behavior:

```bash
cat << 'EOF' > stream_test.sh
#!/usr/bin/env bash
echo "This is normal informational output" >&1
echo "This is an error warning message" >&2
EOF
chmod +x stream_test.sh
```

Execute tests demonstrating standard stream redirection:

1. **Discard standard output, keep errors:**
   ```bash
   ./stream_test.sh 1> /dev/null
   ```
   *Result:* Only `This is an error warning message` appears on screen.

2. **Discard errors, keep standard output:**
   ```bash
   ./stream_test.sh 2> /dev/null
   ```
   *Result:* Only `This is normal informational output` appears on screen.

3. **Redirect both streams to a single logfile:**
   ```bash
   ./stream_test.sh > run.log 2>&1
   cat run.log
   ```
   *Result:* Both messages are written to `run.log`.
   *Explanation:* `> run.log` opens `run.log` and points FD 1 (`stdout`) to it. `2>&1` duplicates FD 1 onto FD 2 (`stderr`), causing both descriptors to write to the same kernel file table entry.
   *(In modern bash 4+, `&> run.log` is a shorthand for this operation).*

4. **Pipelines connect stdout of program A to stdin of program B:**
   ```bash
   cat /etc/passwd | cut -d: -f1,7 | grep "/bin/bash"
   ```
   *Mechanism:* The shell calls `pipe()` system call to create a unidirectional data channel in kernel RAM, then calls `fork()` twice, replacing `stdout` of `cut` with the pipe write-end, and replacing `stdin` of `grep` with the pipe read-end.

---

## 7. Step 6: Explore the Filesystem Hierarchy Standard (FHS)

Linux organizes all persistent data, hardware device abstractions, kernel settings, and executables into a single unified directory hierarchy rooted at `/`.

Inspect the top-level root directory:

```bash
ls -ld /*
```

### Essential Root Subdirectories Explained

| Directory | Full Name / Standard | Purpose and Contents | Persistence |
| :--- | :--- | :--- | :--- |
| `/bin`, `/sbin` | Binaries | Symlinks to `/usr/bin` and `/usr/sbin` in modern systemd distributions (UsrMerge). Holds core system executables. | Persistent (Read-only root) |
| `/boot` | Bootloader Files | Linux kernel images (`vmlinuz-*`), initial RAM disks (`initrd.img-*`), and GRUB configuration (`/boot/grub/`). | Persistent |
| `/dev` | Device Nodes | Special character and block device files (`/dev/sda`, `/dev/null`, `/dev/urandom`) created dynamically by `udev`. | Non-persistent (devtmpfs in RAM) |
| `/etc` | Editable Text Configuration | Host-specific system-wide configuration files (`/etc/fstab`, `/etc/network/`, `/etc/bind/`). No binaries allowed. | Persistent |
| `/home` | User Home Directories | Personal storage for unprivileged users (`/home/lux/`). | Persistent |
| `/lib`, `/lib64` | Shared Libraries | Symlinks to `/usr/lib`. Holds shared object libraries (`.so`) needed by binaries in `/usr/bin`. | Persistent |
| `/mnt`, `/media` | Mount Points | Temporary mount directories for system administrators (`/mnt`) and removable media (`/media/cdrom`). | Persistent mount stubs |
| `/opt` | Optional Packages | Third-party or self-contained commercial software suites (e.g., `/opt/google`, `/opt/gitlab`). | Persistent |
| `/proc` | Process Virtual Filesystem | Kernel virtual pseudo-filesystem reporting process information and kernel data structures (`/proc/cpuinfo`, `/proc/sys/net/`). | Non-persistent (Virtual RAM) |
| `/root` | Root Home Directory | Home directory for the administrative superuser `root`. Not located in `/home` to ensure availability if `/home` is on a separate unmounted partition. | Persistent |
| `/run` | Runtime Volatile State | Process IDs (`/run/*.pid`), UNIX domain control sockets, and lockfiles. Recreated on every reboot. | Non-persistent (tmpfs in RAM) |
| `/sys` | System Virtual Filesystem | Kernel virtual pseudo-filesystem exposing hardware buses, drivers, block device parameters, and kernel tuning knobs. | Non-persistent (sysfs in RAM) |
| `/tmp` | Temporary Storage | Temporary files accessible by all users. Automatically wiped on reboot or by `systemd-tmpfiles-clean`. | Volatile / tmpfs |
| `/usr` | Unix System Resources | Secondary hierarchy containing the bulk of installed software, utilities, libraries, and documentation (`/usr/bin`, `/usr/lib`, `/usr/share`). | Persistent |
| `/var` | Variable Data | Dynamic spool files, databases, package caches (`/var/cache`), and system logfiles (`/var/log`). | Persistent |

Verify the virtual nature of `/proc` by reading kernel information:

```bash
cat /proc/version && cat /proc/uptime
```

The data is generated dynamically on-the-fly by kernel memory routines when the `read()` syscall occurs; it consumes zero bytes on storage disks.

---

## 8. Step 7: Break It, Diagnose It, Fix It (Failure Engineering)

Operational engineers must rapidly identify and resolve shell environment breakdowns.

---

### Failure Scenario 1: PATH Variable Destroyed (Command Not Found)

**The Injected Fault:**  
An engineer runs a flawed script that inadvertently overwrites the global `$PATH` environment variable:

```bash
export PATH="/custom/bin"
```

**The Observable Symptom:**  
Standard utilities immediately fail to execute:

```bash
ls -la
```

Output:
```
-bash: ls: No such file or directory
```

**The Diagnostic Procedure:**  
1. Confirm the contents of `$PATH`:
   ```bash
   echo $PATH
   ```
   Output: `/custom/bin`.
2. Notice that shell builtins (`echo`, `pwd`, `export`, `cd`, `type`) still work because they do not require disk executable lookups.
3. Test command resolution with the builtin `type`:
   ```bash
   type -a ls
   ```
   Output: `-bash: type: ls: not found`.

**The Fix:**  
Use absolute binary paths or builtins to restore the canonical system path:

```bash
/usr/bin/export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
```

Verify standard commands execute normally:

```bash
ls -la /
```

---

### Failure Scenario 2: Unintentional File Truncation Blocked by Noclobber

**The Injected Fault:**  
An engineer attempts to redirect output to an existing vital configuration file:

```bash
echo "nameserver 10.0.1.10" > /tmp/resolv_test.conf
echo "nameserver 1.1.1.1" > /tmp/resolv_test.conf
```

**The Observable Symptom:**  
The second command fails:

```
-bash: /tmp/resolv_test.conf: cannot overwrite existing file
```

**The Diagnostic Procedure:**  
1. Inspect active shell options using `set -o`:
   ```bash
   set -o | grep noclobber
   ```
   Output: `noclobber on`.
2. Understand that `noclobber` protects production configuration from accidental destruction.

**The Fix:**  
If appending was intended, use the append operator `>>`:

```bash
echo "nameserver 1.1.1.1" >> /tmp/resolv_test.conf
```

If intentional overwrite is required, use the forced clobber operator `>|`:

```bash
echo "nameserver 10.0.1.10" >| /tmp/resolv_test.conf
```

Verify contents:

```bash
cat /tmp/resolv_test.conf
```

---

### Failure Scenario 3: Broken Terminal Prompt with Misplaced Escape Characters

**The Injected Fault:**  
An engineer customizes `PS1` but forgets the non-printing brackets `\[` and `\]` around ANSI color codes:

```bash
export PS1="\e[31m\u@\h:\w\$ \e[0m"
```

**The Observable Symptom:**  
The prompt displays with color, but as soon as the user enters a command longer than half the terminal width or presses the Up arrow for command history, the cursor jumps backwards and overwrites the prompt text, corrupting visual output.

**The Diagnostic Procedure:**  
1. Inspect the raw definition of `PS1`:
   ```bash
   echo -n "$PS1" | cat -v
   ```
   Output: `^[[31m\u@\h:\w\$ ^[[0m`
2. Notice the raw `\e[...` codes lack the surrounding `\[` and `\]`.
3. Understand that `readline` calculates terminal line length by counting characters. Without `\[...\]`, `readline` assumes the ANSI escape codes occupy 5 physical character columns on screen, miscalculating cursor position during redraws.

**The Fix:**  
Wrap all ANSI color sequences inside `\[` and `\]`:

```bash
export PS1='\[\e[31m\]\u@\h:\w\$ \[\e[0m\]'
```

---

## 9. Practical Mastery Challenge & Acceptance Criteria

Write a production-grade maintenance script `/usr/local/bin/sys-cleanup.sh` conforming to strict shell engineering standards:

1. **Safety Flags:** The script must begin with `set -euo pipefail`.
   - `-e`: Exit immediately if any command returns a non-zero exit status.
   - `-u`: Treat unset variables as an error and exit immediately.
   - `-o pipefail`: Return the exit status of the last command in the pipeline that failed, preventing masked errors.
2. **File Descriptor Logging:**
   - Write standard progress messages to `stdout`.
   - Write warnings and error conditions explicitly to `stderr` using `>&2`.
3. **Execution Requirements:**
   - Inspect disk utilization of `/var/log` using `du -sh /var/log`.
   - Find and delete `.tmp` files older than 7 days in `/tmp`.
   - Report elapsed execution time upon exit.

### Test Script Implementation

```bash
sudo nano /usr/local/bin/sys-cleanup.sh
```

Put this script into the file:

```bash
#!/usr/bin/env bash
set -euo pipefail

LOG_DIR="/var/log"
TMP_DIR="/tmp"

echo "[INFO] Starting system maintenance cleanup at $(date)"

if [ ! -d "$LOG_DIR" ]; then
    echo "[ERROR] Log directory $LOG_DIR does not exist!" >&2
    exit 1
fi

echo "[INFO] Current size of $LOG_DIR:"
du -sh "$LOG_DIR"

echo "[INFO] Purging old temporary files from $TMP_DIR..."
find "$TMP_DIR" -type f -name "*.tmp" -mtime +7 -delete

echo "[INFO] System maintenance cleanup completed successfully."
exit 0
```

Make the script executable:

```bash
sudo chmod 750 /usr/local/bin/sys-cleanup.sh
```

Execute and verify exit code:

```bash
sudo /usr/local/bin/sys-cleanup.sh && echo "Exit code: $?"
```

Expected output:
```
[INFO] Starting system maintenance cleanup at Mon Nov 30 ...
[INFO] Current size of /var/log:
...
[INFO] Purging old temporary files from /tmp...
[INFO] System maintenance cleanup completed successfully.
Exit code: 0
```
