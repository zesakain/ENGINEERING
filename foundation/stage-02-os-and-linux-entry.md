# Stage 2: Operating Systems and Linux Entry

**Prerequisites**: [Stage 0: Digital Literacy](stage-00-digital-computer-literacy.md) · [Stage 1: Computing Foundations](stage-01-computing-foundations.md)  
**Goal**: Master what an operating system actually does, understand the Linux kernel vs. userspace boundary, navigate the unified filesystem hierarchy, decode permissions, demystify the terminal and command-line syntax, and manage packages and background services.  
**Next Stage**: [Stage 3: Computational Thinking & Programming](stage-03-computational-thinking-and-programming.md) · **Reference**: [Progressive Technical Glossary](progressive-glossary.md)

---

## Unit 2.1: What Is an Operating System? (The Resource Referee)

### 1. Familiar Problem
Imagine four people sharing a kitchen, all trying to use the stove, the refrigerator, the sink, and the spice rack at the same exact second. If there is no coordination, someone grabs the salt while someone else is measuring it, two pots collide on the same burner, and dirty water splashes into fresh food.

### 2. Why It Is Needed
A computer has physical hardware: one or two CPU chips, a block of RAM, one SSD, and network hardware. But you might have 50 different applications open at once (a web browser with 20 tabs, a music player, a code editor, background sync daemons). If each program talked directly to the SSD or wrote to random physical RAM pins, they would instantly overwrite each other's data, causing crashes or corruption.

### 3. Plain Language
The **Operating System (OS)** is the master manager and referee of the computer. It provides two vital services:
1. **Resource Manager**: Decides which program gets to use the CPU, how much memory each program receives, and who gets to send packets through the network card.
2. **Hardware Abstraction Layer**: Allows programs to say *"Save this file"* without needing to know whether the disk is a Samsung NVMe, a Western Digital spinning disk, or a USB thumb drive.

### 4. Technical Term
- **Operating System (OS)**: System software that manages computer hardware, software resources, and provides common services for computer programs.
- **Kernel**: The core program at the heart of the OS that remains permanently in memory and exercises complete control over everything in the system.
- **User Space**: The unprivileged area of memory where regular programs (browsers, shells, text editors) execute safely isolated from one another.

---

## Unit 2.2: Kernel vs. Userspace (Ring 0 vs. Ring 3 and System Calls)

### 1. The Protection Rings

```mermaid
flowchart TD
    subgraph Ring0["Ring 0: Kernel Space (Privileged)"]
        K["Linux Kernel<br/>Device Drivers • Memory Allocator • Scheduler • Network Stack"]
        HW["Direct Hardware Control<br/>CPU Registers • DRAM Chips • Disks • Physical NICs"]
        K --- HW
    end

    subgraph Ring3["Ring 3: User Space (Unprivileged)"]
        U1["Web Browser"]
        U2["Bash Terminal Shell"]
        U3["Python Application"]
        U4["Nginx Web Server"]
    end

    U1 -. "System Call (syscall: read/write/open/fork)" .-> K
    U2 -. "System Call (syscall: execve)" .-> K
    U3 -. "System Call (syscall: socket/connect)" .-> K
    U4 -. "System Call (syscall: epoll_wait)" .-> K

    style Ring0 fill:#11151B,stroke:#EF4444,stroke-width:2px,color:#E6EAF0
    style Ring3 fill:#171C24,stroke:#6366F1,stroke-width:2px,color:#E6EAF0
```

- **Ring 0 (Supervisor / Kernel Mode)**: The CPU permits execution of any machine instruction and direct access to any memory address or hardware I/O port.
- **Ring 3 (User Mode)**: The CPU forbids direct hardware access. If an application attempts to write directly to a physical disk or another program's memory, the CPU hardware raises a **General Protection Fault** and halts the misbehaving program with a `Segmentation fault`.
- **System Calls (`syscall`)**: The formal, secure gateway by which a user-mode program asks the kernel to perform hardware tasks (e.g., `open()` a file, `write()` to disk, `send()` across the network).

---

## Unit 2.3: The Linux Filesystem & Filesystem Hierarchy Standard (FHS)

### 1. The Core Unix Philosophy: "Everything Is a File"
In Linux, almost everything you interact with is represented as a file in a single unified tree:
- Regular text or binary documents are files.
- Directories (folders) are files containing lists of other files.
- Hardware devices (disks, keyboards, mice) appear as special device files under `/dev/`.
- Operating system runtime statistics and kernel tunables appear as virtual text files under `/proc/` and `/sys/`.

### 2. The FHS Directory Map

```text
/ (Root Directory: the ancestor of all files and folders)
├── bin -> usr/bin        (Essential user command executables: ls, cp, bash)
├── boot                  (Static bootloader and kernel files: vmlinuz, grub)
├── dev                   (Device nodes representing hardware: sda, nvme0n1, urandom)
├── etc                   (Host-specific system configuration files in plain text)
├── home                  (User personal home directories: /home/lux, /home/alice)
│   └── lux
├── lib -> usr/lib        (Shared libraries required by binaries)
├── media / mnt           (Mount points for removable media and manual disk mounts)
├── opt                   (Optional add-on software packages)
├── proc                  (Virtual pseudo-filesystem representing running processes)
├── root                  (Home directory of the superuser/root administrator)
├── sbin -> usr/sbin      (System administration binaries: iptables, ip, fdisk)
├── sys                   (Kernel object and hardware subsystem device tree)
├── tmp                   (Temporary files, often cleared on reboot)
├── usr                   (Secondary hierarchy containing user utilities and data)
└── var                   (Variable data: logs in /var/log, web roots in /var/www)
```

### 3. Absolute vs. Relative Paths
- **Absolute Path**: Starts from the root directory (`/`). It always works regardless of where your terminal is currently situated:
  - Example: `/var/log/syslog`
- **Relative Path**: Starts from your **Current Working Directory (CWD)** where your shell is sitting right now:
  - Example: If you are already inside `/var`, typing `log/syslog` refers to the exact same file.
- **Path Symbols**:
  - `.` (single dot): The current directory.
  - `..` (double dot): The parent directory (one level up).
  - `~` (tilde): The current user's home directory (e.g., `/home/lux`).

---

## Unit 2.4: Absolute Beginner Command-Line Anatomy

Many beginners feel anxious looking at a black terminal screen with green or white text. Once you understand the three distinct components of the terminal experience, the fear vanishes.

### 1. The Three Layers
1. **The Terminal Emulator**: The graphical window on your desktop (e.g., GNOME Terminal, Alacritty, Kitty, Windows Terminal) that renders text and captures keystrokes.
2. **The Shell**: The text-based command interpreter program running inside the terminal (usually `bash` or `zsh`). It reads what you type, parses it, finds the appropriate program, and prints the result.
3. **The Executable Command**: The actual compiled binary or script file stored on disk (such as `/usr/bin/ls` or `/usr/bin/python3`) that does the work.

### 2. Decoding the Shell Prompt
```text
lux@workstation:~$ 
│   │           ││
│   │           │└─ Privilege indicator: $ = normal user, # = root administrator
│   │           └── Current working directory (~ means home directory)
│   └────────────── Hostname (computer's network name)
└────────────────── Current logged-in username
```

### 3. The Universal Command Syntax Formula

$$\text{command}\quad\text{[--options/flags]}\quad\text{[arguments]}$$

```text
ls  -l  -h  /var/log
│   └──┬──┘ └───┬───┘
│      │        └─ Argument: WHAT the command should act upon
│      └────────── Flags/Options: HOW the command should modify its behavior
└───────────────── Command: the program name to execute
```

---

## Unit 2.5: Standard Streams, Redirection, and Pipes

Every program launched by the Linux kernel is automatically provided with three standard I/O channels (represented as file descriptors 0, 1, and 2):

```mermaid
flowchart LR
    KB["Keyboard / Input"] -->|stdin (FD 0)| P["Running Program"]
    P -->|stdout (FD 1)| SCR["Screen / Display"]
    P -->|stderr (FD 2)| ERR["Screen / Error Log"]

    style P fill:#171C24,stroke:#6366F1,stroke-width:2px,color:#E6EAF0
```

### Redirection Operators
1. **Redirect stdout to file (overwrite)**: `>`
   - `echo "Hello World" > greetings.txt` (creates `greetings.txt` or overwrites it)
2. **Redirect stdout to file (append)**: `>>`
   - `echo "Second line" >> greetings.txt` (adds to the bottom without erasing)
3. **Redirect stderr to file**: `2>`
   - `ls /nonexistent 2> error.log`
4. **The Pipe Operator (`|`)**: Connects `stdout` of Command 1 directly into `stdin` of Command 2:
   - `cat /var/log/syslog | grep "error" | head -n 5`

---

## Unit 2.6: Linux File Permissions & Ownership

Every file and directory in Linux has an **Owner** user, an **Owning Group**, and a set of permission bits.

When you run `ls -l /etc/shadow`:
```text
-rw-r----- 1 root shadow 1240 Nov 29 10:00 /etc/shadow
┬───┬───┬───
│   │   │   └─ Other permissions: --- (no access for anyone else)
│   │   └───── Group permissions: r-- (members of 'shadow' group can only read)
│   └───────── Owner permissions: rw- (root user can read and write)
└───────────── File type: '-' is a regular file, 'd' is a directory
```

### Numeric (Octal) Permission Representation
Each triad is a 3-bit binary number where Read = 4 ($2^2$), Write = 2 ($2^1$), Execute = 1 ($2^0$):
- `rwx` = $4 + 2 + 1 = 7$ (Full read, write, and execute)
- `rw-` = $4 + 2 + 0 = 6$ (Read and write)
- `r-x` = $4 + 0 + 1 = 5$ (Read and execute / enter directory)
- `r--` = $4 + 0 + 0 = 4$ (Read only)
- `---` = $0 + 0 + 0 = 0$ (Zero permissions)

Therefore:
- `chmod 755 script.sh` $\rightarrow$ Owner: `rwx` (7), Group: `r-x` (5), Others: `r-x` (5).
- `chmod 644 config.txt` $\rightarrow$ Owner: `rw-` (6), Group: `r--` (4), Others: `r--` (4).
- `chmod 600 id_ed25519` $\rightarrow$ Owner: `rw-` (6), Group: `---` (0), Others: `---` (0).

---

## Unit 2.7: Essential Command Reference (The First 15 Commands)

| Command | Full Meaning | Purpose | Example |
| :--- | :--- | :--- | :--- |
| `pwd` | Print Working Directory | Shows where you currently are in the tree | `pwd` |
| `ls` | List | Lists files and subfolders in a folder | `ls -lah /var/log` |
| `cd` | Change Directory | Moves your terminal to a different folder | `cd /etc/nginx` |
| `mkdir` | Make Directory | Creates a new empty folder | `mkdir -p projects/lab1` |
| `touch` | Touch | Creates an empty file or updates timestamp | `touch notes.txt` |
| `cp` | Copy | Copies files or directories | `cp config.conf config.conf.bak` |
| `mv` | Move | Moves or renames files or directories | `mv old.txt new.txt` |
| `rm` | Remove | Deletes files permanently | `rm notes.txt` |
| `cat` | Concatenate | Prints entire file contents to screen | `cat /etc/hostname` |
| `less` | Less (pager) | Scrolls through long text files interactively | `less /var/log/syslog` |
| `head` | Head | Shows the first $N$ lines of a file | `head -n 10 /etc/passwd` |
| `tail` | Tail | Shows the last $N$ lines (live with `-f`) | `tail -f /var/log/auth.log` |
| `nano` | Nano editor | Simple command-line text editor | `nano /etc/hosts` |
| `grep` | Global Regular Expression Print | Searches text for matching patterns | `grep "Failed" /var/log/auth.log` |
| `sudo` | Superuser Do | Runs a command with administrator privileges | `sudo apt update` |

---

## Unit 2.8: Package Management (`apt`) and Service Management (`systemd`)

### 1. Package Management: The App Store of Linux
Rather than downloading `.exe` installers from random websites, Linux distributions use trusted cryptographic **repositories**:
- **Package (`.deb`)**: An archive containing the compiled application binary, default configuration files, and metadata listing dependencies.
- **Dependency**: Libraries or tools that the application requires to run. The package manager automatically resolves and installs them.

```bash
# 1. Update the local index of available packages from repositories
sudo apt update

# 2. Install a package and its dependencies
sudo apt install -y nginx curl htop

# 3. Check what package provides a specific file
dpkg -S /usr/bin/curl
```

### 2. Service Management with `systemd`
In server engineering, programs do not run in interactive windows; they run quietly in the background as **services** (or **daemons**):
- **PID 1**: When Linux boots, the kernel starts `systemd` as Process ID 1. `systemd` manages the lifecycle of all other services.

```bash
# Check status of a service (is it running, stopped, or crashed?)
systemctl status nginx

# Start, stop, or restart a service
sudo systemctl start nginx
sudo systemctl restart nginx
sudo systemctl stop nginx

# Enable service to start automatically on system boot
sudo systemctl enable nginx
```

---

## Unit 2.9: Stage 2 Synthesis & Next Steps

You now possess the foundational operating system vocabulary:
- You know how **Ring 0 (kernel)** protects the machine from unprivileged **Ring 3 (user space)** code.
- You can navigate the single unified **FHS root filesystem** (`/`).
- You understand how **terminal emulators**, **shells**, and **executables** interact.
- You know how to redirect streams with `>`, `>>`, and pipe data between tools with `|`.
- You understand numeric permissions (`chmod 755`, `644`, `600`).
- You can install software with `apt` and supervise daemons with `systemctl`.

Proceed to **[Stage 3: Computational Thinking and Programming](stage-03-computational-thinking-and-programming.md)** to learn algorithmic logic, Python, and Bash scripting.
