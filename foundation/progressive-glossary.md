# Progressive Technical Glossary

> **How to Use This Glossary**: Every term in this glossary is defined across **6 structured dimensions** so you never get stuck on abstract definitions. When you encounter an unfamiliar term anywhere in the academy, find it here to understand what it means in plain English, its formal technical definition, where it lives in real systems, and what common traps to avoid.

---

## 1. Hardware & Computing Foundations

### Bit
1. **Full Name**: Binary Digit.
2. **Plain Meaning**: The smallest piece of information a computer can hold, like a single light switch that is either ON (1) or OFF (0).
3. **Formal Technical Definition**: The basic unit of information in information theory and computing, representing a logical state with one of two possible values, typically $0$ or $1$.
4. **Real-World System Context**: Physical voltage levels on a circuit board trace or microscopic charge trapped in a NAND flash memory cell.
5. **Practical Example**: A binary flag: `0` (disabled) or `1` (enabled).
6. **Common Misconception**: Confusing bits ($b$) with Bytes ($B$). Network speeds are measured in bits per second (e.g., 100 Mbps), while file sizes are in Bytes (100 MB). Divide bits by 8 to get Bytes.

### Byte
1. **Full Name**: Byte (octet).
2. **Plain Meaning**: A cluster of 8 bits grouped together to represent a single letter, number symbol, or number from 0 to 255.
3. **Formal Technical Definition**: A sequence of 8 contiguous bits processed as an addressable unit of memory in most computer architectures.
4. **Real-World System Context**: The smallest unit of memory that the CPU can individually read from or write to using a memory address.
5. **Practical Example**: The ASCII letter `'A'` is stored in memory as binary `01000001` (hexadecimal `0x41`, decimal 65).
6. **Common Misconception**: Thinking 1 Kilobyte is 1,000 Bytes in computer memory. In binary computing, $1\text{ KiB} = 2^{10} = 1,024\text{ Bytes}$.

### CPU
1. **Full Name**: Central Processing Unit.
2. **Plain Meaning**: The primary "brain" and engine of the computer that fetches and executes instructions one by one.
3. **Formal Technical Definition**: The electronic circuitry within a computer that carries out the instructions of a computer program by performing basic arithmetic, logic, controlling, and input/output (I/O) operations.
4. **Real-World System Context**: The central silicon chip (e.g., Intel Xeon, AMD EPYC) mounted on the motherboard socket under a cooling heatsink.
5. **Practical Example**: Inspected in Linux via the `lscpu` command.
6. **Common Misconception**: Confusing the entire computer case (the tower) with the "CPU". The CPU is just the single silicon microchip inside.

### RAM
1. **Full Name**: Random Access Memory.
2. **Plain Meaning**: The fast, temporary workspace where the computer holds the programs and documents you are currently working on. When you turn off the power, everything in RAM vanishes.
3. **Formal Technical Definition**: Volatile semiconductor dynamic read-write memory that allows stored data to be accessed in directly arbitrary order with uniform low latency.
4. **Real-World System Context**: Memory DIMM sticks plugged into motherboard slots, providing 8 GB to 256 GB of operating capacity for running processes.
5. **Practical Example**: Checked in Linux using `free -h` or `vmstat`.
6. **Common Misconception**: Assuming having more RAM makes a computer faster automatically. Adding RAM only helps if your workloads were previously running out and swapping to disk.

### UEFI / BIOS
1. **Full Name**: Unified Extensible Firmware Interface / Basic Input/Output System.
2. **Plain Meaning**: The low-level startup program burned into a tiny chip on the motherboard that wakes up the hardware and starts Linux when you press the power button.
3. **Formal Technical Definition**: Non-volatile firmware interface specification that initializes system hardware during the booting process and provides runtime services for operating systems.
4. **Real-World System Context**: Resides in a flash EEPROM chip; executed by the CPU immediately upon power-on reset.
5. **Practical Example**: Configured via the hardware setup screen (pressed via Del or F2 during startup); logs boot details to `dmesg`.
6. **Common Misconception**: Thinking the operating system controls the initial power-on sequence. The UEFI firmware runs first, checks the hardware (POST), and then hands execution to the bootloader (GRUB).

---

## 2. Operating Systems & Linux Architecture

### Kernel
1. **Full Name**: Operating System Kernel.
2. **Plain Meaning**: The core engine of the operating system that runs permanently in the computer's memory, acting as the supreme boss that controls the hardware and enforces rules between applications.
3. **Formal Technical Definition**: The central module of the operating system that resides permanently in memory with privileged CPU status (Ring 0), managing low-level hardware interactions, process lifecycles, memory allocation, filesystems, and device drivers.
4. **Real-World System Context**: The file `/boot/vmlinuz-*` loaded into RAM by GRUB at system startup.
5. **Practical Example**: Checked via `uname -r` (e.g., `Linux 6.1.0-28-amd64`).
6. **Common Misconception**: Thinking "Linux" is an entire operating system. Linux is technically only the kernel; the utilities, libraries, and desktop environment come from the GNU project and distribution maintainers (Debian, Ubuntu, Red Hat).

### Process
1. **Full Name**: Operating System Process.
2. **Plain Meaning**: A running instance of a program currently executing in memory.
3. **Formal Technical Definition**: An executing program instance comprising an address space, execution state (registers, program counter), and kernel-managed resource descriptors.
4. **Real-World System Context**: Every running service, script, or background daemon is tracked in the kernel process table and assigned a unique Process ID (**PID**).
5. **Practical Example**: Inspected with `ps aux` or `top`; monitored in `/proc/<PID>/`.
6. **Common Misconception**: Thinking a program file on disk and a process are the same thing. A program is an inert file sitting on your SSD; a process is that program brought to life in RAM with active CPU execution.

### System Call (Syscall)
1. **Full Name**: System Call.
2. **Plain Meaning**: The formal, secure request an application sends to the kernel asking it to perform hardware work (like writing a file to disk or sending a network packet).
3. **Formal Technical Definition**: The programmatic interface via which an unprivileged user-mode application requests a privileged service from the operating system kernel.
4. **Real-World System Context**: The boundary crossing between CPU Ring 3 (User Space) and Ring 0 (Kernel Space).
5. **Practical Example**: Common Linux syscalls include `read()`, `write()`, `open()`, `fork()`, `execve()`, and `socket()`. Inspected live with `strace ls`.
6. **Common Misconception**: Believing user applications can write directly to disk sectors. No user application can touch physical hardware directly without the kernel's permission via a system call.

### FHS
1. **Full Name**: Filesystem Hierarchy Standard.
2. **Plain Meaning**: The standard rulebook that defines where specific files and directories must be located on every Linux system (like `/etc` for configuration and `/var/log` for logs).
3. **Formal Technical Definition**: A formal reference specification defining the directory structure and directory contents in Linux distributions.
4. **Real-World System Context**: Governs the root directory tree (`/bin`, `/etc`, `/home`, `/var`, `/tmp`, etc.).
5. **Practical Example**: System configurations are always placed in `/etc/` (e.g., `/etc/hosts`, `/etc/resolv.conf`).
6. **Common Misconception**: Thinking Linux has drive letters like `C:\` and `D:\`. Linux unites all physical disks and partitions into a single directory tree originating at `/`.

### systemd
1. **Full Name**: systemd (System Management Daemon).
2. **Plain Meaning**: The master background supervisor in modern Linux that boots the system, starts services in the correct order, and restarts them if they crash.
3. **Formal Technical Definition**: A system and service manager for Linux operating systems, acting as Process ID 1 (PID 1) and providing aggressive parallelization, socket/D-Bus activation, and process tracking via Linux cgroups.
4. **Real-World System Context**: The first user-space process started by the Linux kernel; controls all daemons via `systemctl`.
5. **Practical Example**: `sudo systemctl status nginx` or `journalctl -u nginx -f`.
6. **Common Misconception**: Confusing `systemctl` (the user CLI tool) with `systemd` (the background init daemon).

---

## 3. Command Line & Shell Fundamentals

### Shell
1. **Full Name**: Command Line Shell (e.g., Bash, Zsh).
2. **Plain Meaning**: The text-based interpreter program that reads what you type in the terminal, executes the commands, and shows you the output.
3. **Formal Technical Definition**: A command-line interpreter that provides a user interface for accessing operating system services and executing scripts.
4. **Real-World System Context**: Usually `/bin/bash` or `/usr/bin/zsh`, launched automatically when you open a terminal or connect via SSH.
5. **Practical Example**: Evaluates variables like `echo $USER` or executes pipelines like `cat file | grep text`.
6. **Common Misconception**: Confusing the terminal window (the GUI box) with the shell (the program inside reading commands).

### Pipe (`|`)
1. **Full Name**: Pipeline Operator.
2. **Plain Meaning**: A connector that takes the output of one command and feeds it directly as the input to the next command, like plumbing pipes connecting two water tanks.
3. **Formal Technical Definition**: An inter-process communication mechanism implemented as a unidirectional FIFO byte stream in kernel memory connecting stdout of process $A$ to stdin of process $B$.
4. **Real-World System Context**: Avoids creating temporary files on disk when filtering or transforming text data.
5. **Practical Example**: `dmesg | grep -i error | head -n 5`.
6. **Common Misconception**: Thinking the second command waits until the first command has completely finished before starting. Linux executes both commands concurrently in memory, streaming data as it is produced.

### Exit Code
1. **Full Name**: Process Exit Status Code.
2. **Plain Meaning**: A hidden number (from 0 to 255) returned by every command when it finishes to let the shell know if it succeeded or failed.
3. **Formal Technical Definition**: An integer value returned by a child process to its parent process upon termination via the `exit()` system call.
4. **Real-World System Context**: By universal UNIX standard, **`0` means success**; any non-zero value ($1$ to $255$) indicates an error.
5. **Practical Example**: Checked in Bash immediately after running a command using `echo $?`.
6. **Common Misconception**: Assuming `0` means "false" or "failed" because 0 is false in programming logic. In UNIX exit codes, 0 means zero errors occurred (success).

---

## 4. Networking & Protocols

### IP Address
1. **Full Name**: Internet Protocol Address.
2. **Plain Meaning**: The unique logical phone number or street address assigned to a computer network card so other computers can send messages to it.
3. **Formal Technical Definition**: A numerical label assigned to each device connected to a computer network that uses the Internet Protocol for communication (32-bit in IPv4, 128-bit in IPv6).
4. **Real-World System Context**: Layer 3 (Network Layer) logical address configured on network interfaces (e.g., `eth0: 10.0.1.10/24`).
5. **Practical Example**: Inspected with `ip a` or `ip route`.
6. **Common Misconception**: Thinking an IP address belongs to the computer case itself. IP addresses belong to specific network interface controllers (NICs). A server with 3 network ports has at least 3 distinct IP addresses.

### MAC Address
1. **Full Name**: Media Access Control Address.
2. **Plain Meaning**: The permanent physical serial number burned into a network card at the factory, used to identify devices on the same local wire or switch.
3. **Formal Technical Definition**: A unique 48-bit (6-byte) physical identifier assigned to a network interface controller for communications at the data link layer (Layer 2) of a network segment.
4. **Real-World System Context**: Evaluated by local Ethernet switches to forward frames between neighbor devices.
5. **Practical Example**: `52:54:00:12:34:56`. Viewed in `ip link` or switch MAC address tables.
6. **Common Misconception**: Thinking MAC addresses travel across the Internet to Google. MAC addresses are stripped and replaced at every router hop; they only exist on the local physical link.

### Subnet Mask & CIDR
1. **Full Name**: Subnetwork Mask / Classless Inter-Domain Routing.
2. **Plain Meaning**: A divider line that tells a computer which part of its IP address represents the neighborhood (network ID) and which part represents the individual house (host ID).
3. **Formal Technical Definition**: A 32-bit bitmask used in IPv4 to divide an IP address into network and host components, represented in CIDR as `/prefix_length` (the count of leading 1-bits).
4. **Real-World System Context**: Configured in routing tables and netplan/interfaces files (e.g., `/24` = `255.255.255.0`).
5. **Practical Example**: On `10.0.1.10/24`, any IP starting with `10.0.1.` is local. An IP starting with `10.0.2.` is remote and must be sent to the Default Gateway.
6. **Common Misconception**: Believing subnetting reduces the speed of network traffic. Subnetting limits broadcast domains and organizes routing tables, improving network efficiency and security.

### TCP vs. UDP
1. **Full Name**: Transmission Control Protocol vs. User Datagram Protocol.
2. **Plain Meaning**: TCP is a certified phone call where both sides confirm they hear each other and resend lost words. UDP is a megaphone announcement where words are shouted once; if someone misses a word, it is not repeated.
3. **Formal Technical Definition**: TCP is a connection-oriented, reliable, byte-stream Layer 4 protocol with flow control and retransmission. UDP is a connectionless, minimal, unreliable datagram protocol with minimal overhead.
4. **Real-World System Context**: TCP is used for Web (HTTP/HTTPS), SSH, Email (SMTP), and File Transfer. UDP is used for DNS queries, video streaming, VoIP, and gaming.
5. **Practical Example**: Inspected via `ss -tulpn` (`-t` = TCP, `-u` = UDP).
6. **Common Misconception**: Thinking UDP is "bad" because it is unreliable. UDP is intentionally lightweight; low latency is more critical for voice calls than retransmitting an audio packet 200 milliseconds too late.

### DNS
1. **Full Name**: Domain Name System.
2. **Plain Meaning**: The worldwide phonebook of the Internet that translates human-friendly website names (like `google.com` or `mail.corp.internal`) into machine-friendly IP addresses (like `142.250.190.46` or `10.0.1.10`).
3. **Formal Technical Definition**: A hierarchical, decentralized naming system for computers, services, or other resources connected to the Internet or a private network, operating primarily over UDP/TCP port 53.
4. **Real-World System Context**: Resolvers configured in `/etc/resolv.conf`; authoritative servers run daemons like BIND9 (`named`) or Unbound.
5. **Practical Example**: Tested with `dig @10.0.1.10 mail.corp.internal A`.
6. **Common Misconception**: Believing DNS is only for websites. DNS resolves mail servers (MX records), reverse IP lookups (PTR), service locations (SRV), and domain ownership keys (TXT/DKIM).

---

## 5. Security & Infrastructure Daemons

### Firewall (`nftables` / `iptables`)
1. **Full Name**: Network Packet Filter.
2. **Plain Meaning**: A security guard standing at the network door that inspects every arriving or departing packet and decides whether to allow it in, reject it, or drop it silently.
3. **Formal Technical Definition**: A stateful network security subsystem residing in the Linux kernel network stack (Netfilter) that monitors and controls incoming and outgoing network traffic based on predetermined security rules.
4. **Real-World System Context**: Configured via `/etc/nftables.conf` and managed using `nft list ruleset`.
5. **Practical Example**: `nft add rule inet filter input tcp dport 22 accept`.
6. **Common Misconception**: Thinking a firewall prevents compromised passwords or application-layer software bugs. A firewall only controls IP addresses and ports; it cannot tell if a valid HTTP packet contains an SQL injection attack.

### Reverse Proxy & Load Balancer
1. **Full Name**: Reverse Proxy / Load Balancer (e.g., Nginx, HAProxy).
2. **Plain Meaning**: A front-desk receptionist for a company. External visitors never talk directly to the back-office workers (application servers); the receptionist receives visitors, checks their credentials, and directs them to an available worker.
3. **Formal Technical Definition**: An intermediary server that retrieves resources on behalf of a client from one or more backend origin servers, providing SSL termination, caching, compression, and request distribution.
4. **Real-World System Context**: Nginx listening on public ports 80/443, proxying requests to private backend nodes (`10.0.2.11:8080`, `10.0.2.12:8080`).
5. **Practical Example**: `proxy_pass http://backend_cluster;` in `nginx.conf`.
6. **Common Misconception**: Confusing a forward proxy (used by employees to browse out to the web) with a reverse proxy (used by external clients to access internal web servers).

### LDAP
1. **Full Name**: Lightweight Directory Access Protocol.
2. **Plain Meaning**: A centralized corporate address book and login directory that lets an employee use one username and password across hundreds of different servers, mail systems, and web apps.
3. **Formal Technical Definition**: An open, vendor-neutral application protocol for accessing and maintaining distributed directory information services over an IP network, organized in a hierarchical tree (DIT).
4. **Real-World System Context**: OpenLDAP (`slapd`) listening on TCP port 389 (or 636 for LDAPS); queried by Postfix, Dovecot, Linux PAM, and Nginx.
5. **Practical Example**: Inspected with `ldapsearch -x -H ldap://10.0.1.10 -b "dc=corp,dc=internal"`.
6. **Common Misconception**: Thinking LDAP is a standard relational SQL database. LDAP is heavily optimized for high-speed read queries and hierarchical lookups, not frequent bulk transactional writes.
