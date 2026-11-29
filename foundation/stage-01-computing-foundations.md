# Stage 1: Computing Foundations

**Prerequisites**: [Stage 0: Digital and Computer Literacy](stage-00-digital-computer-literacy.md)  
**Goal**: Understand the physical and logical machinery of computing: bits, bytes, binary arithmetic, CPU architecture, memory hierarchy, the boot sequence, and how instructions turn into execution.  
**Next Stage**: [Stage 2: OS & Linux Entry](stage-02-os-and-linux-entry.md) · **Reference**: [Progressive Technical Glossary](progressive-glossary.md)

---

## How to Approach This Stage

In Stage 0, you learned that computers execute software recipes using hardware kitchen tools. In this stage, you open the hood to see how electricity becomes logic, how memory stores state, and how a CPU executes millions of instructions per second without making mistakes.

Every unit uses the **14-Step Pedagogical Sequence** to build concrete mental models before formal engineering definitions.

---

## Unit 1.1: Bits, Bytes, and Binary Representation

### 1. Familiar Problem
Imagine you want to send a secret message to a friend across a dark street at night using only a flashlight. You can either turn the flashlight ON or turn it OFF. How can you communicate complex letters, numbers, or full sentences when your flashlight only has two states?

### 2. Why It Is Needed
Inside a computer chip, everything is made of billions of microscopic electronic switches called **transistors**. A transistor can only reliably detect two physical electrical states: high voltage (current flowing) or low voltage (no current flowing). Because we cannot build physical wires that reliably distinguish 10 different voltages without extreme noise, all modern computing is built on two states.

### 3. Plain Language
- A single switch is either ON or OFF. We call this single unit of information a **bit** (short for *binary digit*).
- We use the symbol **1** for ON and **0** for OFF.
- By grouping 8 bits together into a cluster called a **byte**, we get \(2^8 = 256\) different possible combinations of ON and OFF switches.
- If we agree on a standard code (such as ASCII), combination `01000001` means capital letter `A`, `01000010` means `B`, and so on.

### 4. Technical Term
- **Bit (\(b\))**: The smallest, indivisible unit of digital data, holding a value of either \(0\) or \(1\).
- **Byte (\(B\))**: A contiguous group of 8 bits, capable of representing \(2^8 = 256\) distinct bit patterns (states). When interpreted as an unsigned integer, these bit patterns represent values from \(0\) through \(255\).
- **Binary System (Base-2)**: A positional numeral system using only digits \(0\) and \(1\), where each position represents an increasing power of \(2\) (\(2^0, 2^1, 2^2, 2^3, \dots\)).

### 5. Relations to Existing Concepts
- In decimal (Base-10), you count \(0\) to \(9\). When you run out of digits, you carry over to the tens column (\(10\)).
- In binary (Base-2), you count \(0\) to \(1\). When you run out of digits, you carry over to the twos column (\(10_2 = 2_{10}\)).

### 6. Mechanistic Explanation
A byte consists of 8 bit positions, evaluated from right to left:

| Bit Position | 7 | 6 | 5 | 4 | 3 | 2 | 1 | 0 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Power of 2** | \(2^7\) | \(2^6\) | \(2^5\) | \(2^4\) | \(2^3\) | \(2^2\) | \(2^1\) | \(2^0\) |
| **Decimal Weight** | **128** | **64** | **32** | **16** | **8** | **4** | **2** | **1** |

To find the decimal value of any byte, simply add the weights of the columns containing a `1`.

### 7. Concrete Example
Let us convert the binary byte `10010110` to decimal:

\[\begin{aligned}
\text{Value} &= (1 \times 128) + (0 \times 64) + (0 \times 32) + (1 \times 16) + (0 \times 8) + (1 \times 4) + (1 \times 2) + (0 \times 1) \\
&= 128 + 0 + 0 + 16 + 0 + 4 + 2 + 0 \\
&= 150
\end{aligned}\]

### 8. Hands-On Demonstration
On any Linux system or Python shell, you can inspect binary numbers directly:

```bash
# Convert decimal 150 to binary representation
python3 -c 'print(bin(150))'
# Output: 0b10010110

# Convert binary string back to decimal
python3 -c 'print(int("10010110", 2))'
# Output: 150
```

### 9. Step-by-Step Command Anatomy
- `python3`: The Python runtime interpreter.
- `-c`: Option instructing Python to execute the quoted string as a command.
- `bin(150)`: Built-in function that formats an integer as a binary string prefixed with `0b`.
- `int("...", 2)`: Parses a string in base-2 and converts it into a base-10 integer.

### 10. Guided Experiment
Open your terminal and calculate your birth day or age in binary:
1. Run `python3 -c 'print(f"Age in binary: {bin(25)}")'` (replace 25 with your number).
2. Manually write down the powers of 2 (128, 64, 32, 16, 8, 4, 2, 1) and verify the 1s and 0s match your calculation.

### 11. Common Mistakes
- **Confusing bits (\(b\)) and Bytes (\(B\))**: Internet service providers advertise download speeds in Megabits per second (**Mbps** or \(\text{Mb/s}\)). File downloads in browsers show Megabytes per second (**MB/s**). A 100 Mbps line downloads at roughly \(100 \div 8 = 12.5\text{ MB/s}\).
- **Assuming binary is only for numbers**: Text (ASCII/UTF-8), images (RGB pixel values), sounds (audio samples), and machine code instructions are all just sequences of bytes given different meanings by software.

### 12. Verification & Evidence
```bash
# Inspect the raw hexadecimal and ASCII representation of a string
echo -n "HELLO" | xxd
```
Output:
```text
00000000: 4845 4c4c 4f                             HELLO
```
- `48` hex = `01001000` binary = 72 decimal = ASCII letter `H`.
- `45` hex = `01000101` binary = 69 decimal = ASCII letter `E`.

### 13. Practical Application
In systems engineering, binary arithmetic is the foundation of IP subnetting (`/24`, `/28`), Linux file permissions (`chmod 755`), network packet headers, and hardware performance tuning.

### 14. Mastery Check
1. What decimal value does binary `00101011` represent? *(Answer: \(32 + 8 + 2 + 1 = 43\))*
2. How many distinct values can be stored in 16 bits (2 bytes)? *(Answer: \(2^{16} = 65{,}536\))*

---

## Unit 1.2: CPU Architecture & The Instruction Cycle

### 1. Familiar Problem
Think of an executive chef in a fast-paced restaurant. The chef has a printed order ticket on a clip, a cutting board right in front of them, an ingredient shelf behind them, and a walk-in freezer down the hall. To prepare a dish, the chef repeatedly reads one line of the ticket, grabs the ingredient, chops or mixes it on the cutting board, and places it on the serving plate.

### 2. Why It Is Needed
Computers cannot understand whole paragraphs or complete applications at once. A video game, a web server, or an operating system consists of millions of microscopic, atomic tasks executed sequentially at staggering speed. We need a specialized chip designed to fetch and execute these microscopic tasks reliably.

### 3. Plain Language
The **Central Processing Unit (CPU)** is the primary computational engine of the computer. It executes instructions one after another. Inside the CPU:
- The **Control Unit (CU)** reads instructions and orchestrates the other components.
- The **Arithmetic Logic Unit (ALU)** performs mathematical calculations (addition, subtraction) and logical comparisons (is A equal to B?).
- The **Registers** are ultra-fast, tiny internal memory slots sitting directly inside the CPU silicon (like the chef's cutting board).

### 4. Technical Term
- **CPU (Central Processing Unit)**: The primary electronic circuit that executes instructions composing a computer program.
- **ALU (Arithmetic Logic Unit)**: Digital circuit within the CPU that carries out arithmetic and bitwise logic operations.
- **Registers**: Small, extremely fast storage locations integrated directly into the processor core, accessible within single clock cycles.
- **Clock Speed**: The frequency at which the CPU's internal oscillator ticks, measured in Gigahertz (GHz, billions of cycles per second).

### 5. Mechanistic Explanation: The 4-Phase Instruction Cycle

```mermaid
flowchart LR
    A["1. FETCH<br/>Load instruction from RAM/Cache into Instruction Register"] --> B["2. DECODE<br/>Control Unit breaks opcode into signals"]
    B --> C["3. EXECUTE<br/>ALU performs calculation or branch"]
    C --> D["4. WRITEBACK<br/>Store result into Register or Memory"]
    D --> A

    style A fill:#171C24,stroke:#6366F1,stroke-width:2px,color:#E6EAF0
    style B fill:#171C24,stroke:#6366F1,stroke-width:2px,color:#E6EAF0
    style C fill:#171C24,stroke:#10B981,stroke-width:2px,color:#E6EAF0
    style D fill:#171C24,stroke:#A1AAB8,stroke-width:2px,color:#E6EAF0
```

1. **Fetch**: The CPU reads the next instruction from memory at the address indicated by the **Program Counter (PC)** register.
2. **Decode**: The Control Unit decodes the instruction's binary pattern into internal control signals.
3. **Execute**: The ALU executes the operation (e.g., add two numbers, compare values, or jump to a new address).
4. **Writeback**: The outcome is written back into a register or flagged for memory write.

### 6. Hands-On Demonstration: Inspecting Your CPU on Linux
```bash
# Display detailed hardware information about the CPU
lscpu
```
Key lines to observe in the output:
- `Model name`: The brand, model, and family of the processor.
- `CPU MHz` / `CPU max MHz`: The current and maximum operating clock frequency.
- `CPU(s)`: The number of logical CPU cores available to the OS.
- `L1d cache`, `L1i cache`, `L2 cache`, `L3 cache`: Internal cache sizes.

---

## Unit 1.3: The Memory Hierarchy (Registers to Persistent Storage)

### 1. Familiar Problem
Why doesn't a computer just use one giant, super-fast storage type for everything? Why do we have registers, L1 cache, L2 cache, L3 cache, RAM, and SSDs?

### 2. Physical Reality: Speed vs. Cost vs. Capacity
The fundamental laws of semiconductor physics dictate that:
- **Faster memory requires more transistors, consumes more power, produces more heat, and costs vastly more money per gigabyte.**
- **Registers and caches must sit directly on the CPU die**, where physical real estate is constrained to millimeters.
- **Persistent storage (SSDs/HDDs) can be physically large and cheap**, but sits centimeters or cables away from the CPU, introducing thousands of cycles of delay (latency).

### 3. The Hierarchy Pyramid

| Level | Component | Typical Capacity | Access Latency (Approximate) | Relative Speed Analogy |
| :--- | :--- | :--- | :--- | :--- |
| **L0** | CPU Registers | ~1 KB to 2 KB | < 0.5 nanoseconds | Grabbing a pen in your hand |
| **L1** | L1 Cache (Per Core) | 32 KB – 64 KB | ~1 nanosecond | Picking a book from your desk |
| **L2** | L2 Cache (Per Core) | 512 KB – 1 MB | ~3–4 nanoseconds | Walking to the bookshelf in your room |
| **L3** | L3 Cache (Shared) | 16 MB – 64 MB | ~10–20 nanoseconds | Walking to the building lobby library |
| **Main**| RAM (DRAM) | 8 GB – 128 GB | ~60–80 nanoseconds | Walking to a store down the street |
| **Storage** | NVMe SSD | 500 GB – 4 TB | ~10,000–50,000 ns (10–50 \(\mu\text{s}\)) | Driving to the next city |
| **Storage** | Spinning HDD | 1 TB – 20 TB | ~5,000,000 ns (5 ms) | Flying across the country |

```mermaid
graph TD
    Reg["L0: Registers (Fastest, Smallest, ~1 KB)"] --> L1["L1 Cache (~64 KB)"]
    L1 --> L2["L2 Cache (~1 MB)"]
    L2 --> L3["L3 Cache (~32 MB)"]
    L3 --> RAM["Main RAM (DRAM, Volatile, 8-64 GB)"]
    RAM --> SSD["NVMe SSD (Persistent, 1-4 TB)"]
    SSD --> HDD["HDD / Cold Backup (Slowest, Largest, 10+ TB)"]

    style Reg fill:#171C24,stroke:#6366F1,stroke-width:2px,color:#E6EAF0
    style L1 fill:#171C24,stroke:#6366F1,stroke-width:1px,color:#E6EAF0
    style L2 fill:#171C24,stroke:#6366F1,stroke-width:1px,color:#E6EAF0
    style L3 fill:#171C24,stroke:#6366F1,stroke-width:1px,color:#E6EAF0
    style RAM fill:#171C24,stroke:#10B981,stroke-width:2px,color:#E6EAF0
    style SSD fill:#171C24,stroke:#F59E0B,stroke-width:2px,color:#E6EAF0
    style HDD fill:#171C24,stroke:#A1AAB8,stroke-width:1px,color:#E6EAF0
```

### 4. Volatile vs. Non-Volatile Storage
- **Volatile (RAM, Caches, Registers)**: Requires constant electrical power to maintain bit state. When the computer turns off, all data vanishes.
- **Non-Volatile (NVMe, SSD, Flash ROM, HDD)**: Uses physical charge traps or magnetic orientation that remains intact without electricity.

### 5. Hands-On Demonstration: Checking System Memory
```bash
# Display RAM and swap capacity in human-readable megabytes/gigabytes
free -h
```
Output explanation:
- `total`: Total physical RAM detected by the kernel.
- `used`: RAM currently occupied by active process data.
- `free`: Unallocated RAM completely untouched.
- `buff/cache`: RAM used by the Linux kernel to cache files from disk (making reads instantaneous). If applications need memory, the kernel releases this cache immediately.
- `available`: The actual amount of RAM available for new applications without swapping.

---

## Unit 1.4: Firmware, Booting, and How Programs Execute

### 1. The "Chicken-and-Egg" Problem of Booting
When a computer powers on, RAM is completely empty. The CPU only knows how to fetch instructions from memory addresses. But if RAM has no code in it, how does the computer start?

### 2. The Solution: Firmware (BIOS / UEFI)
The motherboard contains a tiny non-volatile memory chip (EEPROM or SPI Flash) pre-flashed at the factory with low-level startup software called **firmware**:
- Historically known as **BIOS** (Basic Input/Output System).
- Modern systems use **UEFI** (Unified Extensible Firmware Interface), supporting larger disks, secure boot signatures, and modular drivers.

### 3. The Complete Boot Sequence

```mermaid
sequenceDiagram
    autonumber
    participant PWR as Power Supply
    participant FW as Firmware (UEFI/BIOS)
    participant BL as Bootloader (GRUB)
    participant KERN as Linux Kernel
    participant INIT as Init Process (systemd)

    PWR->>FW: Power Good signal applied; CPU resets PC to firmware entry address
    Note over FW: POST (Power-On Self Test): Checks RAM, CPU, video, disks
    FW->>BL: Reads EFI System Partition (ESP) and hands control to GRUB
    Note over BL: Displays boot menu, loads vmlinuz & initramfs into RAM
    BL->>KERN: Jumps execution to Linux kernel entry point
    Note over KERN: Initializes drivers, mounts root filesystem (/)
    KERN->>INIT: Spawns PID 1 (/sbin/init -> systemd)
    Note over INIT: Starts network, SSH, display manager, login shell
```

### 4. How an Executable File Actually Runs
When you type `./myprogram` in the terminal:
1. The shell issues an `execve` system call asking the kernel to run the file.
2. The kernel verifies execute permissions (`+x`) and inspects the file header (e.g., ELF format or `#!/bin/bash` shebang).
3. The kernel allocates a new virtual address space and loads the program's code and data from disk into RAM.
4. The kernel sets the CPU's instruction pointer to the program's entry point (`_start`).
5. The CPU begins executing the program's instructions through the Fetch-Decode-Execute cycle.

---

## Unit 1.5: Stage 1 Synthesis & Next Steps

You now understand:
- How **transistors** create **bits**, clustered into **bytes**.
- How binary positional notation converts directly into numbers, letters, and instructions.
- The internal structure of the **CPU** (ALU, CU, Registers) and the **Fetch-Decode-Execute cycle**.
- The **memory hierarchy** and why RAM is volatile while SSDs are persistent.
- The journey from power-on (UEFI POST) through GRUB, kernel init, to user execution.

You are now prepared to understand how the operating system coordinates all of these hardware components.

Proceed to **[Stage 2: Operating Systems and Linux Entry](stage-02-os-and-linux-entry.md)**.
