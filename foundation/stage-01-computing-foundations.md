# Stage 1: Computing Foundations

**Prerequisites**: [Stage 0: Digital and Computer Literacy](stage-00-digital-computer-literacy.md)  
**Goal**: Understand the physical and logical machinery of computing: bits, bytes, binary arithmetic, CPU architecture, memory hierarchy, the boot sequence, and how instructions turn into execution.  
**Next Stage**: [Stage 2: OS & Linux Entry](stage-02-os-and-linux-entry.md) · **Reference**: [Progressive Technical Glossary](progressive-glossary.md)

---

## How to Approach This Stage

In Stage 0, you learned that computers execute software recipes using hardware kitchen tools. In this stage, we open the hood together. We step into the engine room to discover how raw electricity becomes logic, how memory preserves state across time, and how a silicon chip executes billions of microscopic instructions every second without making a single calculation mistake.

As you study each unit, imagine yourself sitting beside an experienced systems engineer at a workbench. We do not memorize sterile definitions. Instead, we inspect physical realities, trace the historical origins of ideas, derive the mathematics from first principles, and verify every concept directly in our Linux terminal.

---

## Unit 1.1: Bits, Bytes, and Binary Representation

### 1. The Curiosity: Why Only Two Symbols?
Your computer stores a photograph, streams an orchestral symphony, remembers your passwords, and executes billions of instructions every second. Yet underneath this astonishing complexity, its most fundamental vocabulary consists of only two symbols: `0` and `1`.

Why two? Why not ten, matching the fingers on human hands? And how can two humble, flickering electrical states describe a high-resolution image, an encrypted database, or an entire operating system?

### 2. The Physical Constraint: From Physics to Logic
To build an electronic computer, engineers needed a physical material that could switch states at blistering speeds. They created the **transistor**—an electronic switch carved out of silicon. 

A wire inside a computer can carry voltage. In an ideal mathematical world, we could assign ten distinct voltage levels to represent digits 0 through 9:
- 0.0V = 0, 0.5V = 1, 1.0V = 2, ..., 4.5V = 9.

In the real physical world, however, wires experience electrical resistance, temperature swings, electromagnetic interference, and manufacturing imperfections. A voltage intended to be 2.5V might dip to 2.3V or spike to 2.7V. If your hardware relied on tiny fractional thresholds, your machine would misread calculations whenever someone turned on a vacuum cleaner nearby.

Engineers made a brilliant engineering compromise: **trade variety for extreme reliability**. Instead of distinguishing ten fragile voltage bands, a transistor only needs to distinguish two unmistakable extremes:
- **Low Voltage** (ground / near 0V): OFF, represented symbolically as `0`.
- **High Voltage** (supply / typically 1.2V to 3.3V): ON, represented symbolically as `1`.

Even if electrical noise causes a 1.8V signal to fluctuate between 1.6V and 2.0V, the receiver still knows beyond doubt: *the switch is ON*. By restricting ourselves to two physical states, digital computers achieved absolute deterministic reliability across billions of operations.

### 3. Etymology & Historical Origin: The Birth of "Bit" and "Byte"
- **Bit**: In 1946, the American mathematician and statistician **John Wilder Tukey** was working at Bell Laboratories. Writing notes on a memorandum, he noticed that repeatedly writing "binary digit" was cumbersome. He shortened it to **bit** (contracting **bi**nary digi**t**, playfully beating out clumsy alternatives like *bigit* and *binit*). Two years later, in 1948, **Claude Shannon** published his monumental paper *A Mathematical Theory of Communication*, adopting Tukey's word: *"The choice of a logarithmic base corresponds to the choice of a unit for measuring information. If the base 2 is used the resulting units may be called binary digits, or more briefly bits, a word suggested by J. W. Tukey."*
- **Byte**: Coined in June 1956 by computer scientist **Werner Buchholz** during the early design phase of the IBM 7030 Stretch supercomputer. Buchholz described it as a unit of digital data transmitted in parallel or processed as a single chunk—literally the amount of information the machine could "bite off" at once. He intentionally respelled it with a **'y'** instead of *bite* so that a hasty typographical error or dropped character would never accidentally mutate into *bit*. While early 1960s architectures experimented with 6-bit and 7-bit bytes to represent character sets, the launch of the **IBM System/360 in 1964** permanently cemented the worldwide standard: **1 byte = exactly 8 bits**.
- **Computer**: Originating in early 17th-century Latin (*computare*, "to reckon together"), for over three hundred years a "computer" was not an electronic machine—it was a **human profession**! Teams of human computers, often mathematically gifted women such as the Harvard Computers cataloging stellar spectra and NASA pioneers like Katherine Johnson, calculated complex ballistics trajectories and orbital mechanics by hand. When electronic digital processors were built in the 1940s, the machine inherited the title from the humans whose calculations it automated.

### 4. Mathematical Literacy: Combinatorics from First Principles
Mathematics is not decorative notation; it is the language of structure. Let us derive how combinations emerge from binary choices.

A single bit has two possible states:
\[
0,\ 1
\]

When we place two independent bits side by side, each state of the first bit can pair with either state of the second bit:
\[
00,\ 01,\ 10,\ 11 \implies 2 \times 2 = 2^2 = 4 \text{ states}
\]

If we introduce a third independent bit, all 4 existing pairs can be preceded by either a `0` or a `1`:
\[
000,\ 001,\ 010,\ 011,\ 100,\ 101,\ 110,\ 111 \implies 2 \times 2 \times 2 = 2^3 = 8 \text{ states}
\]

Notice the fundamental rule: **every time you add a single bit, you double the total number of representable patterns**. For \(n\) independent bits, the total number of distinct permutations is:
\[
\underbrace{2 \times 2 \times \dots \times 2}_{n \text{ factors}} = 2^n
\]

Let us unpack the expression \(2^8 = 256\):
- **The Base (\(2\))**: The number of distinct states available at each individual position (our binary alphabet: \(0\) and \(1\)).
- **The Exponent (\(8\))**: The number of independent, sequential bit positions in the cluster.
- **The Total (\(256\))**: The number of unique permutations (bit patterns) that 8 switches can form.

#### Unsigned Integers vs. Bit Patterns
Silicon chips store electrical charges; they do not know what numbers are. A byte is simply 8 physical switches holding a pattern like `10010110`. 

When software decides to interpret these 8 bits as an **unsigned integer** (a non-negative whole number):
- The lowest possible pattern is `00000000`, which represents numerical value \(0\).
- Since there are \(256\) distinct patterns and we start counting from \(0\), the maximum value is:
\[
2^8 - 1 = 256 - 1 = 255 \quad (\text{represented as } 11111111_2)
\]
Therefore, an 8-bit unsigned integer spans the range \(0\) through \(255\).

What if software decides to interpret the exact same 8 bits as a **signed two's-complement integer**?
- The leftmost bit (Bit 7, called the Most Significant Bit or MSB) is assigned a negative weight of \(-2^7 = -128\).
- The remaining 7 bits retain positive weights.
- The 256 possible patterns now represent numerical values from \(-128\) through \(+127\).

The hardware does not change. The bit pattern does not change. **Meaning is an interpretation established by software.**

### 5. Relations to Existing Concepts: Positional Base-10 vs. Base-2
In elementary school, you learned positional decimal notation (Base-10):
- You count \(0, 1, 2, \ldots, 9\).
- When you run out of unique digit symbols, you roll the unit column back to \(0\) and carry a \(1\) into the tens column: \(10_{10}\).
- The number \(345\) means: \((3 \times 10^2) + (4 \times 10^1) + (5 \times 10^0) = 300 + 40 + 5\).

Binary (Base-2) works using the exact same positional logic, but with only two digit symbols:
- You count \(0, 1\).
- When you run out of symbols, you roll the column back to \(0\) and carry a \(1\) into the twos column: \(10_2 = 2_{10}\).
- Each step to the left represents an increasing power of \(2\): \(2^0, 2^1, 2^2, 2^3, \dots\)

### 6. Mechanistic Explanation: The 8-Bit Evaluation Table
An 8-bit byte evaluated from right to left (least significant bit to most significant bit):

| Bit Position (\(i\)) | 7 | 6 | 5 | 4 | 3 | 2 | 1 | 0 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Power of 2 (\(2^i\))** | \(2^7\) | \(2^6\) | \(2^5\) | \(2^4\) | \(2^3\) | \(2^2\) | \(2^1\) | \(2^0\) |
| **Positional Weight** | **128** | **64** | **32** | **16** | **8** | **4** | **2** | **1** |

To compute the decimal value of any unsigned byte, add the positional weights of every column containing a `1`.

### 7. Concrete Worked Example
Let us convert the binary byte `10010110` to decimal:

\[\begin{aligned}
\text{Value} &= (1 \times 2^7) + (0 \times 2^6) + (0 \times 2^5) + (1 \times 2^4) + (0 \times 2^3) + (1 \times 2^2) + (1 \times 2^1) + (0 \times 2^0) \\
&= (1 \times 128) + (0 \times 64) + (0 \times 32) + (1 \times 16) + (0 \times 8) + (1 \times 4) + (1 \times 2) + (0 \times 1) \\
&= 128 + 0 + 0 + 16 + 0 + 4 + 2 + 0 \\
&= 150
\end{aligned}\]

### 8. Hands-On Demonstration: Investigating Binary in Python
Open your terminal. We can use the interactive Python interpreter as a quick mathematical workbench:

```bash
# Convert decimal 150 to binary representation
python3 -c 'print(bin(150))'
# Output: 0b10010110

# Convert binary string back to decimal
python3 -c 'print(int("10010110", 2))'
# Output: 150
```

### 9. Step-by-Step Command Anatomy
- `python3`: Invokes the Python runtime binary on your system.
- `-c`: Command-line flag instructing Python: *"Execute the following string directly as code, then exit."*
- `bin(150)`: Built-in Python function that formats an integer into a binary string prefixed with `0b` (the standard programming prefix denoting base-2).
- `int("...", 2)`: The `int()` constructor takes a string and a radix (base). Specifying `2` instructs the parser to interpret the string under base-2 positional arithmetic, returning the base-10 integer.

### 10. Guided Experiment
Calculate your age or a favorite number in binary:
1. Run `python3 -c 'print(f"Age in binary: {bin(25)}")'` (replace 25 with your number).
2. Write down the weights (128, 64, 32, 16, 8, 4, 2, 1) and confirm by hand that \(16 + 8 + 1 = 25\).

### 11. Common Traps & Subtleties
- **Confusing bits (\(b\)) and Bytes (\(B\))**: Internet service providers market network bandwidth in Megabits per second (**Mbps** or \(\text{Mb/s}\), lowercase \(b\)). File downloads in web browsers display transfer speeds in Megabytes per second (**MB/s**, uppercase \(B\)). Because \(1\text{ Byte} = 8\text{ bits}\), an advertised 100 Mbps broadband connection transfers files at an absolute theoretical maximum of:
\[
100 \div 8 = 12.5\text{ MB/s}
\]
- **Assuming binary is only for numbers**: Text (ASCII/UTF-8), pixel colors (RGB values), audio waveforms, and compiled machine code instructions are all sequences of bytes given distinct meaning by software.

### 12. Verification & Evidence
Let us inspect how the computer stores text in memory using standard Python 3 (available by default on modern Linux installations, without needing external tools or premature shell pipelines):

```bash
# Inspect the raw hexadecimal bytes representing each character of a string
python3 -c "print('HELLO'.encode('utf-8').hex(' '))"
```
Output:
```text
48 45 4c 4c 4f
```
- `48` hex = `01001000` binary = \(64 + 8 = 72\) decimal = ASCII letter `H`.
- `45` hex = `01000101` binary = \(64 + 4 + 1 = 69\) decimal = ASCII letter `E`.
- `4c` hex = `01001100` binary = \(64 + 8 + 4 = 76\) decimal = ASCII letter `L`.
- `4f` hex = `01001111` binary = \(64 + 8 + 4 + 2 + 1 = 79\) decimal = ASCII letter `O`.

*(Note: If the optional hex utility `xxd` is installed on your system via `sudo apt install xxd`, running `echo -n "HELLO" | xxd` displays a combined hexadecimal and ASCII column view. Using Python allows zero-dependency byte inspection anywhere.)*

### 13. Practical Engineering Application
In systems engineering, binary arithmetic is the foundation of IP subnetting (`/24`, `/28`), Linux file permissions (`chmod 755`), TCP packet flags (`SYN`, `ACK`, `FIN`), and hardware register configuration.

### 14. Mastery Check
1. What decimal value does binary `00101011` represent? *(Answer: \(32 + 8 + 2 + 1 = 43\))*
2. How many distinct values can be stored in 16 bits (2 bytes)? *(Answer: \(2^{16} = 65{,}536\))*

---

## Unit 1.2: CPU Architecture & The Instruction Cycle

### 1. The Workbench Model: The Chef at the Prep Table
Imagine an executive chef working at a culinary prep station in a high-speed restaurant:
- Right in front of the chef is a small **cutting board** with space for just two ingredients at a time.
- Next to the cutting board is a clipped **order ticket** listing instructions line by line.
- Behind the chef is a **spice and ingredient shelf**.
- Down the hallway is a **walk-in refrigerated storeroom**.

To prepare a meal, the chef does not run down the hallway to the walk-in cooler for every pinch of salt. The chef reads a line on the ticket (*Fetch*), understands the recipe (*Decode*), chops the two items on the cutting board (*Execute*), and plates the result (*Writeback*).

Inside your computer, the **Central Processing Unit (CPU)** is that executive chef:
- The **Registers** are the cutting board: tiny, ultra-fast internal storage slots etched directly into the silicon core.
- The **Control Unit (CU)** is the chef's eyes and hands, reading instructions and routing signals.
- The **Arithmetic Logic Unit (ALU)** is the chef's knife, performing addition, subtraction, bitwise comparisons, and logic.

### 2. Physical Reality: Why We Need Microscopic Atomic Steps
A computer cannot understand a complete program like a 3D video game or a web browser all at once. Any software program—no matter how elaborate—is broken down during compilation into millions of microscopic, atomic tasks executed sequentially at blinding speed (billions of cycles per second).

### 3. Etymology & Technical Components
- **Register**: From Medieval Latin *registrum* (a notebook or ledger kept at hand for immediate entry). In a processor, registers are the fastest memory locations in existence, accessible within a fraction of a clock cycle (< 0.5 nanoseconds).
- **ALU (Arithmetic Logic Unit)**: The digital circuit that executes integer arithmetic (\(+\), \(-\)) and logical boolean operations (`AND`, `OR`, `XOR`, `NOT`).
- **Clock Speed**: The rhythm of the CPU's internal quartz oscillator, measured in Gigahertz (GHz, billions of electrical tick cycles per second).
- **Program Counter (PC)**: A specialized register that stores the memory address of the next instruction waiting to be executed.

### 4. The 4-Phase Instruction Cycle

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

1. **Fetch**: The CPU reads the next instruction byte from memory at the address stored in the Program Counter (PC).
2. **Decode**: The Control Unit interprets the binary opcode, determining what arithmetic or memory movement is required.
3. **Execute**: The ALU executes the operation (e.g., adds two numbers, compares values, or branches to a new memory address).
4. **Writeback**: The calculation result is written into an internal CPU register or marked for memory write.

### 5. Hands-On Demonstration: Inspecting Your Processor on Linux
Let us interrogate our Linux system's CPU hardware directly using the `lscpu` utility:

```bash
# Display detailed hardware information about the CPU
lscpu
```
Key lines to observe in the output:
- `Model name`: The brand, microarchitecture, and generation of the processor.
- `CPU MHz` / `CPU max MHz`: The current and maximum operating clock frequency.
- `CPU(s)`: The total count of logical execution cores available to the Linux kernel.
- `L1d cache`, `L1i cache`, `L2 cache`, `L3 cache`: The hardware cache capacities built directly into the processor die.

---

## Unit 1.3: The Memory Hierarchy (Registers to Persistent Storage)

### 1. The Engineer's Dilemma: Speed vs. Cost vs. Physics
Why does a computer not simply use one giant, infinite-capacity, lightning-fast memory pool for everything? Why do we juggle registers, L1 cache, L2 cache, L3 cache, RAM, and SSDs?

The answer is governed by unyielding laws of semiconductor physics:
1. **The Speed of Light in Copper & Silicon**: Electrical signals travel through circuit traces at approximately \(20\text{ cm/ns}\) (roughly two-thirds the speed of light in a vacuum). At a CPU clock frequency of 4 GHz, a single clock cycle lasts only \(0.25\text{ nanoseconds}\). In that brief tick, electricity can only travel about 5 centimeters! Any memory located further away cannot physically respond in a single clock cycle.
2. **Transistor Complexity & Heat**: Ultra-fast memory (Static RAM or SRAM, used in caches) requires 6 transistors per single bit. It generates substantial heat and takes up precious square millimeters on the CPU silicon die. Cheap mass storage (DRAM and NAND Flash) uses 1 transistor or capacitor per bit, allowing massive density at low cost, but at the expense of speed.

### 2. The Human Scale Latency Analogy
Computer latencies are measured in nanoseconds—numbers so unimaginably small that human brains cannot intuitively grasp them. To bridge this gap, engineers scale 1 nanosecond (one CPU cycle) to **1 second of human time**:

| Level | Hardware Component | Actual Latency | Scaled Human Equivalent | Physical Analogy |
| :--- | :--- | :--- | :--- | :--- |
| **L0** | CPU Registers | ~0.5 ns | 0.5 seconds | Grabbing the pen already in your hand |
| **L1** | L1 Cache (Per Core) | ~1.0 ns | 1.0 second | Glancing at a notepad on your desk |
| **L2** | L2 Cache (Per Core) | ~3–4 ns | 3–4 seconds | Reaching for a book on the shelf behind you |
| **L3** | L3 Cache (Shared) | ~10–20 ns | 15 seconds | Walking to the library down the corridor |
| **Main**| RAM (DRAM) | ~60–80 ns | 1.5 minutes | Walking to the café down the street |
| **Storage** | NVMe SSD | ~10,000–50,000 ns (10–50 \(\mu\text{s}\)) | 4–14 hours | Driving to a distant city |
| **Storage** | Spinning HDD | ~5,000,000 ns (5 ms) | 2 months | Sailing across an ocean |

Notice the staggering chasm: when the CPU has to wait for data from an SSD, it experiences a delay equivalent to a human waiting half a day instead of glancing at a notepad!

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

### 3. Volatile vs. Non-Volatile State
- **Volatile Storage (Registers, Caches, RAM)**: Relies on continuous electrical power to maintain bit state. Turn off the wall switch, and the electrons dissipate; every bit disappears instantly.
- **Non-Volatile Storage (NVMe, SSD, Flash ROM, HDD)**: Uses physical floating-gate charge traps or magnetic domain orientations. Data remains recorded for years without any electrical power.

### 4. Hands-On Demonstration: Investigating System Memory with `free`
In Linux, inspect your operating system's live memory footprint:

```bash
# Display RAM and swap capacity in human-readable megabytes/gigabytes
free -h
```
Output breakdown:
- `total`: Total physical RAM detected by the Linux kernel.
- `used`: RAM actively occupied by running programs.
- `free`: Unallocated RAM that is completely untouched.
- `buff/cache`: RAM used intelligently by the Linux kernel to cache files from disk. A basic Linux engineering principle: *Unused RAM is wasted RAM*. If applications suddenly request more memory, the kernel evicts file caches instantaneously.
- `available`: The actual capacity available for starting new applications without forcing memory to swap to disk.

---

## Unit 1.4: Firmware, Booting, and How Programs Execute

### 1. The Bootstrapping Paradox
When you press the power button on your computer, physical RAM is completely blank. The CPU is hardwired to do only one thing: fetch instructions from memory and execute them. But if memory has no software in it, how does the machine start?

This paradox gave birth to the computing term **booting**, an abbreviation of the centuries-old idiom **"to pull oneself up by one's own bootstraps"**—an impossible task made possible through clever staging.

### 2. The Solution: Firmware (BIOS / UEFI)
The motherboard contains a tiny, dedicated non-volatile flash chip (SPI Flash) containing permanent startup software called **firmware**:
- **Firmware**: A term coined in 1967 by computing pioneer **Ascher Opler** to designate software stored permanently in read-only hardware memory, sitting conceptually between hardware and operating system software.
- **BIOS** (Basic Input/Output System): The legacy standard created in 1975 for early microcomputers.
- **UEFI** (Unified Extensible Firmware Interface): The modern standard supporting 64-bit systems, large NVMe drives, cryptographic Secure Boot signatures, and modular drivers.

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
    Note over FW: POST checks RAM, CPU, video, and storage buses
    FW->>BL: Reads EFI System Partition (ESP) and hands control to GRUB
    Note over BL: Displays boot menu, loads vmlinuz and initramfs into RAM
    BL->>KERN: Jumps execution to Linux kernel entry point
    Note over KERN: Initializes drivers, mounts root filesystem (/)
    KERN->>INIT: Spawns PID 1 (/sbin/init -> systemd)
    Note over INIT: Starts network, SSH, display manager, and login shells
```

1. **Power Applied**: The power supply stabilizes voltage and issues a `Power Good` electrical signal to the motherboard. The CPU resets its Program Counter (PC) to a fixed hardware memory address mapped directly to the UEFI flash chip.
2. **POST (Power-On Self Test)**: Firmware tests basic hardware: verifies that the CPU functions, detects RAM modules, initializes video output, and queries storage buses.
3. **Bootloader Handoff**: UEFI searches storage drives for an EFI System Partition (ESP), loads the bootloader binary (such as GRUB, the Grand Unified Bootloader), and hands over execution.
4. **Kernel Initialization**: GRUB loads the compressed Linux kernel image (`vmlinuz`) and initial RAM disk (`initramfs`) into memory, then transfers execution directly to the kernel entry point.
5. **Userspace Emergence**: The kernel initializes hardware drivers, mounts the root filesystem (`/`), and launches the very first userspace process: **PID 1** (`/sbin/init`, typically `systemd`). All subsequent services, network daemons, and your terminal shell are children of PID 1!

### 4. How an Executable File Runs Under Linux
When you type `./myprogram` into your shell and press Enter:
1. The shell parses your text, identifies the executable path, and calls the `fork()` or `clone()` system call to create a child process.
2. The child process calls `execve("./myprogram", argv, envp)`.
3. The Linux kernel inspects the file header. If it begins with the magic bytes `\x7fELF`, it recognizes an **Executable and Linkable Format** binary; if it begins with `#!` (shebang), it invokes the specified script interpreter.
4. The kernel creates an isolated virtual address space, maps the code and data segments from disk into RAM, sets up a fresh stack and heap, and initializes CPU registers.
5. Finally, the kernel sets the CPU's instruction pointer register to the program's entry point (conventionally `_start`), switching the processor into unprivileged user mode (Ring 3). The CPU begins the Fetch-Decode-Execute cycle, and your code is alive!

---

## Unit 1.5: Stage 1 Synthesis & Next Steps

You have traversed the entire mechanical foundation of digital computing:
- **From Electricity to Logic**: How transistors trade continuous voltage for the noise-immune reliability of binary `0` and `1`.
- **The Combinatorics of Information**: Why \(n\) bits create \(2^n\) distinct patterns, why 8 bits produce 256 states, and how software grants semantic meaning to raw charge.
- **The Engine**: The CPU's Fetch-Decode-Execute loop, guided by the Program Counter and accelerated by silicon registers.
- **The Physics of Memory**: Why signal propagation limits cache size, and how the memory hierarchy bridges nanoseconds to milliseconds.
- **The Spark of Life**: The bootstrapping chain from cold silicon through UEFI POST, GRUB, and the Linux kernel to PID 1.

You now possess the foundational mental models required to understand operating systems.

Proceed to **[Stage 2: Operating Systems and Linux Entry](stage-02-os-and-linux-entry.md)**.
