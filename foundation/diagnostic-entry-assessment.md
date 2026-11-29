# Diagnostic Entry Assessment: Find Your Starting Stage

**Goal**: Determine exactly where you should enter the Systems Engineering Academy so you never feel overwhelmed by unexplained jargon nor waste time on concepts you already master.

---

## 1. How This Assessment Works

This assessment is divided into **5 Diagnostic Tiers** (Tiers 0 through 4), corresponding to Stages 0 through 4.

1. **Be honest with yourself**: If you have to guess an answer, treat it as an unmastered concept. There is zero shame in starting at Stage 0; in fact, experienced technicians often discover fundamental gaps in their mental models when revisiting Stage 0 and Stage 1.
2. **Answer sequentially**: Start at Tier 0. If you score 100% on Tier 0, move to Tier 1. Continue until you encounter a tier where you score below 80%.
3. **Route yourself**: Your recommended entry point is the lowest tier where your score was below 80%.

---

## 2. Tier 0: Digital and Computer Literacy (Stage 0 Entry Check)

### Question 0.1: Hardware vs. Software
What is the fundamental difference between hardware and software?
- [ ] A) Hardware runs in the cloud; software runs on your phone.
- [ ] B) Hardware is the physical machinery you can touch; software is the set of digital instructions that tells the hardware what to do.
- [ ] C) Hardware is written in Python; software is written in binary.
- [ ] D) Hardware never breaks; software breaks frequently.

??? success "Explanation for Q0.1"
    **Correct Answer: B**. Hardware consists of physical physical silicon, wires, circuit boards, displays, and keyboards. Software consists of sequences of coded instructions executed by that hardware.

### Question 0.2: Filesystem Hierarchy
When you save a text document on a computer, where does it live logically?
- [ ] A) Inside the CPU's registers permanently.
- [ ] B) Within a hierarchical tree structure of named folders/directories stored on persistent storage (SSD/HDD).
- [ ] C) In the computer's volatile RAM until you restart.
- [ ] D) In the monitor cable buffer.

??? success "Explanation for Q0.2"
    **Correct Answer: B**. Persistent data is organized logically into files located inside directories (folders), structured as a hierarchical tree on non-volatile secondary storage.

### Question 0.3: Text Files vs. Word Processor Documents
Why do systems engineers configure servers using plain text files (`.txt`, `.conf`, `.yaml`) rather than `.docx` files?
- [ ] A) Word processor files include binary formatting, fonts, and metadata that command-line tools and operating system parsers cannot process directly.
- [ ] B) Servers do not have enough disk space for `.docx` files.
- [ ] C) Microsoft owns Linux and charges licensing fees for Word files.
- [ ] D) Text files encrypt passwords automatically.

??? success "Explanation for Q0.3"
    **Correct Answer: A**. Plain text files contain only raw characters (ASCII/UTF-8) without binary formatting overhead. Operating system software, configuration daemons, and command-line utilities read raw character streams directly.

---

## 3. Tier 1: Computing Foundations (Stage 1 Entry Check)

### Question 1.1: Bits and Bytes
If a computer network transfers data at 80 Megabits per second (80 Mbps), what is the theoretical maximum transfer rate in Megabytes per second (MB/s)?
- [ ] A) 80 MB/s
- [ ] B) 10 MB/s
- [ ] C) 640 MB/s
- [ ] D) 1 MB/s

??? success "Explanation for Q1.1"
    **Correct Answer: B**. 1 Byte equals exactly 8 bits. Therefore, $80\text{ Mbps} \div 8 = 10\text{ MB/s}$. Networking speeds are conventionally stated in bits ($b$), whereas file storage is stated in Bytes ($B$).

### Question 1.2: Volatile vs. Non-Volatile Memory
What happens to the contents of RAM (Random Access Memory) when the computer loses electrical power?
- [ ] A) All contents remain saved permanently on the RAM chips.
- [ ] B) The contents are automatically written to the BIOS chip.
- [ ] C) The electrical charge dissipates and all data currently in RAM is instantly lost.
- [ ] D) The CPU caches the RAM contents onto the monitor.

??? success "Explanation for Q1.2"
    **Correct Answer: C**. RAM is volatile dynamic semiconductor memory; it requires continuous electrical power to maintain capacitive state. Non-volatile storage (NVMe SSDs, HDDs) retains data without electrical power.

### Question 1.3: CPU Instruction Execution Cycle
What are the fundamental steps the CPU carries out repeatedly for every instruction in a program?
- [ ] A) Connect, Authenticate, Encrypt, Terminate.
- [ ] B) Fetch, Decode, Execute, Writeback.
- [ ] C) Compile, Link, Package, Deploy.
- [ ] D) Boot, Mount, Format, Partition.

??? success "Explanation for Q1.3"
    **Correct Answer: B**. The classic von Neumann CPU cycle retrieves an instruction from memory (**Fetch**), determines what operation is requested (**Decode**), performs the calculation or logic (**Execute**), and stores the result back to registers or memory (**Writeback**).

---

## 4. Tier 2: Operating Systems & Linux Entry (Stage 2 Entry Check)

### Question 2.1: Kernel vs. User Space
Why does the Linux kernel run in a privileged processor mode (Ring 0) while regular programs run in unprivileged mode (Ring 3)?
- [ ] A) To prevent user applications from directly corrupting hardware, memory assigned to other processes, or system stability.
- [ ] B) Because Linux cannot run more than one program at a time without Ring 0.
- [ ] C) Ring 3 uses more battery power than Ring 0.
- [ ] D) User programs run faster in Ring 3 because error checking is disabled.

??? success "Explanation for Q2.1"
    **Correct Answer: A**. Hardware privilege rings enforce memory isolation and security boundaries. The kernel manages raw hardware resources; user applications must request kernel services via explicit system calls (`syscalls`).

### Question 2.2: Linux File Paths
What is the difference between `/var/log/syslog` and `var/log/syslog`?
- [ ] A) There is no difference; Linux treats leading slashes as optional.
- [ ] B) `/var/log/syslog` is an absolute path starting from the root directory; `var/log/syslog` is a relative path starting from the current working directory.
- [ ] C) `/var/log/syslog` is a file; `var/log/syslog` is a directory.
- [ ] D) The second path only works if you are logged in as root.

??? success "Explanation for Q2.2"
    **Correct Answer: B**. Any path beginning with `/` is absolute and evaluates from the root of the filesystem. A path lacking a leading `/` is relative to whichever directory the terminal shell is currently in (`pwd`).

### Question 2.3: UNIX Permissions
If a file has permissions `-rwxr-xr--`, who is permitted to write (modify) the file?
- [ ] A) Everyone on the system.
- [ ] B) Only members of the owning group.
- [ ] C) Only the file's owner.
- [ ] D) The owner and the group, but not other users.

??? success "Explanation for Q2.3"
    **Correct Answer: C**. The permission string breaks into 3 triads: Owner (`rwx`), Group (`r-x`), Other (`r--`). Only the owner triad contains the `w` (write) bit.

---

## 5. Tier 3: Computational Thinking & Programming (Stage 3 Entry Check)

### Question 3.1: Loops and Iteration
What is the primary purpose of a `for` loop in an infrastructure automation script?
- [ ] A) To test whether a server has crashed.
- [ ] B) To execute a block of commands repeatedly over a known sequence or collection of items (such as a list of IP addresses or file paths).
- [ ] C) To define a new user account.
- [ ] D) To permanently lock the terminal.

??? success "Explanation for Q3.1"
    **Correct Answer: B**. Loops provide deterministic iteration over arrays, lists, lines of text, or numeric ranges, eliminating manual code repetition.

### Question 3.2: Standard Streams and Pipelines
In the Bash command `cat /var/log/nginx/access.log | grep "404" | wc -l`, what does the pipe symbol (`|`) do?
- [ ] A) It runs all three commands simultaneously without sharing data.
- [ ] B) It connects the Standard Output (`stdout`) of the preceding command directly into the Standard Input (`stdin`) of the succeeding command.
- [ ] C) It saves the output to a hidden temporary file on the desktop.
- [ ] D) It checks whether the command failed and reverts changes if so.

??? success "Explanation for Q3.2"
    **Correct Answer: B**. A UNIX pipeline establishes an inter-process communication channel connecting the output stream of process $N$ to the input stream of process $N+1$ in kernel memory.

### Question 3.3: Exit Codes
In POSIX-compliant operating systems, what does an exit status code of `0` returned by a command indicate?
- [ ] A) Fatal crash with null pointer dereference.
- [ ] B) Successful execution without errors.
- [ ] C) The command produced zero bytes of output.
- [ ] D) The program is still running in the background.

??? success "Explanation for Q3.3"
    **Correct Answer: B**. By universal convention in UNIX and Linux systems, exit code `0` signals success. Any non-zero exit code (1–255) indicates a specific error or failure condition.

---

## 6. Tier 4: Networking Foundations (Stage 4 Entry Check)

### Question 4.1: MAC vs. IP Addresses
Why does a computer need both a MAC address and an IP address to communicate across the Internet?
- [ ] A) MAC addresses are used for encryption; IP addresses are used for compression.
- [ ] B) The MAC address identifies the physical network interface on the local Layer 2 link (Ethernet segment); the IP address provides hierarchical Layer 3 logical routing across interconnected networks worldwide.
- [ ] C) MAC addresses are only used on Apple Macintosh computers.
- [ ] D) IP addresses are permanent hardware numbers; MAC addresses change every day.

??? success "Explanation for Q4.1"
    **Correct Answer: B**. Layer 2 (Ethernet) uses flat hardware addresses (MACs) to deliver frames between neighbor devices on the same wire or switch. Layer 3 (IP) uses structured, routable addresses that allow routers to forward packets across millions of global networks.

### Question 4.2: Subnet Masks and CIDR
In the network prefix `192.168.1.0/24`, what does the `/24` signify?
- [ ] A) There are exactly 24 computers on the network.
- [ ] B) The network port number is 24.
- [ ] C) The first 24 bits of the 32-bit IPv4 address represent the network identifier, leaving 8 bits for host addresses.
- [ ] D) The connection speed is 24 Megabits per second.

??? success "Explanation for Q4.2"
    **Correct Answer: C**. In CIDR notation, `/24` means the subnet mask has 24 leading ones (`255.255.255.0`). The remaining $32 - 24 = 8$ bits allow $2^8 - 2 = 254$ assignable host addresses.

### Question 4.3: TCP vs. UDP
Which transport protocol guarantees ordered, reliable, acknowledged delivery of data streams with retransmission of lost packets?
- [ ] A) UDP (User Datagram Protocol).
- [ ] B) TCP (Transmission Control Protocol).
- [ ] C) ICMP (Internet Control Message Protocol).
- [ ] D) ARP (Address Resolution Protocol).

??? success "Explanation for Q4.3"
    **Correct Answer: B**. TCP establishes a stateful three-way handshake (`SYN`, `SYN-ACK`, `ACK`), tracks sequence numbers, sends acknowledgments (`ACK`), and retransmits lost segments. UDP is connectionless and best-effort.

---

## 7. Diagnostic Scoring & Placement Matrix

Calculate your score for each tier (3 questions per tier = 0 to 3 points):

| Tier Tested | Score Needed to Clear | If You Scored < 3 | Your Recommended Entry Point |
| :--- | :---: | :---: | :--- |
| **Tier 0** | 3 / 3 (100%) | < 3 | **[Stage 0: Digital & Computer Literacy](stage-00-digital-computer-literacy.md)** |
| **Tier 1** | 3 / 3 (100%) | < 3 | **[Stage 1: Computing Foundations](stage-01-computing-foundations.md)** |
| **Tier 2** | 3 / 3 (100%) | < 3 | **[Stage 2: OS & Linux Entry](stage-02-os-and-linux-entry.md)** |
| **Tier 3** | 3 / 3 (100%) | < 3 | **[Stage 3: Computational Thinking & Programming](stage-03-computational-thinking-and-programming.md)** |
| **Tier 4** | 3 / 3 (100%) | < 3 | **[Stage 4: Networking Foundations](stage-04-networking-foundations.md)** |
| **Cleared All** | 15 / 15 (100%) | — | **[Stages 5–9 Bridge & Mastery](stage-05-to-09-bridge-and-mastery.md)** $\rightarrow$ **[Domain A: Computer Science](../subjects/computer-science/a1-computer-architecture.md)** |

---

## 8. Advice for Different Learner Profiles

```mermaid
flowchart TD
    Start["Take Diagnostic Assessment"] --> T0{"Score Tier 0 = 3/3?"}
    T0 -- No --> S0["Begin at Stage 0<br/>Digital & Computer Literacy"]
    T0 -- Yes --> T1{"Score Tier 1 = 3/3?"}
    T1 -- No --> S1["Begin at Stage 1<br/>Computing Foundations"]
    T1 -- Yes --> T2{"Score Tier 2 = 3/3?"}
    T2 -- No --> S2["Begin at Stage 2<br/>OS & Linux Entry"]
    T2 -- Yes --> T3{"Score Tier 3 = 3/3?"}
    T3 -- No --> S3["Begin at Stage 3<br/>Computational Thinking"]
    T3 -- Yes --> T4{"Score Tier 4 = 3/3?"}
    T4 -- No --> S4["Begin at Stage 4<br/>Networking Foundations"]
    T4 -- Yes --> Core["Enter Professional Core<br/>Stages 5–9 & Domains A–M"]

    style S0 fill:#171C24,stroke:#A1AAB8,stroke-width:2px,color:#E6EAF0
    style S1 fill:#171C24,stroke:#A1AAB8,stroke-width:2px,color:#E6EAF0
    style S2 fill:#171C24,stroke:#A1AAB8,stroke-width:2px,color:#E6EAF0
    style S3 fill:#171C24,stroke:#A1AAB8,stroke-width:2px,color:#E6EAF0
    style S4 fill:#171C24,stroke:#A1AAB8,stroke-width:2px,color:#E6EAF0
    style Core fill:#11151B,stroke:#6366F1,stroke-width:2px,color:#E6EAF0
```

### Absolute Beginner (Zero Tech Background)
- Start with **[Stage 0](stage-00-digital-computer-literacy.md)**.
- Do not skip the hands-on exercises in **[Progressive Labs Level 1](progressive-labs-levels-1-to-10.md#level-1-observing-your-workstation-zero-risk-read-only-lab)**.
- Use the **[Progressive Technical Glossary](progressive-glossary.md)** whenever you see a new term.

### Windows / Mac User Moving to Linux
- If you know what files and RAM are, but have never used the terminal, start at **[Stage 2](stage-02-os-and-linux-entry.md)**.
- Focus on understanding how the Linux directory tree (`/`) differs from Windows drive letters (`C:\`), and how shell commands execute.

### Junior Developer Moving to Systems Engineering
- You likely know loops and Git, but might not know how IP routing, DNS resolvers, or Linux systemd services operate under the hood.
- Review **[Stage 2](stage-02-os-and-linux-entry.md)** for Linux system administration fundamentals and jump into **[Stage 4](stage-04-networking-foundations.md)** before tackling the advanced Domains.
