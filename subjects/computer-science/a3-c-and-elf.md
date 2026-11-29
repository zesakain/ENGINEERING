# A3: Systems Data Structures, C Programming, Compilation, and the ELF Binary Format

**Metadata**:
- **Domain**: A — Computer Science and Computer Systems
- **Module**: A3
- **Status**: Complete
- **Prerequisites**: A1 (Computer Architecture), A2 (Operating Systems)
- **Target Competency**: Levels 1–5 (Operator to Principal Systems Architect)

---

## 1. Introduction and Problem Definition

### What C, Systems Data Structures, and ELF Solve
High-level managed languages abstract away memory layout, pointer arithmetic, calling conventions, and binary loading. However, kernels, hypervisors, databases, network proxies, and dynamic linkers cannot rely on garbage collectors or opaque runtimes—they must directly control every byte of memory, every CPU cache line, and every system call.

This module bridges source code and live execution across three layers:
1. **Systems Data Structures**: Choosing structures (hash tables, B+ trees, ring buffers) that respect hardware realities—cache lines, page sizes, and lock-free concurrency—rather than purely asymptotic Big-O.
2. **C Programming & Memory**: Managing stack frames, heap allocations, struct alignment, and pointers safely without runtime bounds checking.
3. **Compilation, Linking, and ELF**: Understanding how human-readable C transforms into **Executable and Linkable Format (ELF)** binaries, how shared libraries resolve symbols via **GOT/PLT**, and how the kernel's `execve()` and `ld-linux.so` load them into memory.

### Alternatives and Design Trade-offs
- **C vs. Rust / C++**: C provides a minimal, transparent mapping to machine instructions and the **System V ABI**, making it the lingua franca of OS kernels and FFI boundaries, at the cost of manual memory safety. Rust enforces memory and thread safety at compile time via ownership/borrowing while compiling to the same ELF/ABI model.
- **ELF vs. PE / Mach-O**: Linux, BSD, and Solaris use **ELF**; Windows uses **PE/COFF**; macOS uses **Mach-O**. All solve the same problem: describing code/data regions, relocations, and dynamic library dependencies to the OS loader.

---

## 2. History and Terminology

### Evolution
- **1972**: Dennis Ritchie developed **C** at Bell Labs alongside Unix, replacing PDP-11 assembly for the Unix kernel.
- **1980s**: Unix System V used **COFF** (Common Object File Format), which lacked native support for position-independent shared libraries and clean extensibility.
- **1990s**: UNIX System V Release 4 (SVR4) introduced **ELF** (Executable and Linkable Format), separating link-time **sections** from load-time **segments** and enabling **PIC** (Position-Independent Code) shared objects.
- **1999 / 2011**: **C99** (`stdint.h`, `restrict`) and **C11** (`_Atomic`, `alignas`, threads) standardized portable systems primitives.

### Canonical Vocabulary
| Term / Abbreviation | Expansion | Definition |
| :--- | :--- | :--- |
| **ABI** | Application Binary Interface | Low-level binary contract: register usage, stack alignment, struct layout, and syscall numbers. |
| **ELF** | Executable and Linkable Format | Standard binary format for Linux executables, object files (`.o`), shared libraries (`.so`), and core dumps. |
| **PIC** | Position-Independent Code | Machine code using `RIP`-relative addressing so it can execute at any virtual address (required for `.so` and PIE). |
| **PIE** | Position-Independent Executable | An executable compiled as `ET_DYN` so the kernel can randomize its base address via **ASLR**. |
| **GOT** | Global Offset Table | Writable table of pointers holding resolved absolute addresses of external variables and functions. |
| **PLT** | Procedure Linkage Table | Read-only executable stubs that jump indirectly through the GOT to call external shared-library functions. |
| **RELRO** | Relocation Read-Only | Linker hardening marking `.got` read-only after relocation (`Partial` vs. `Full RELRO` with `BIND_NOW`). |
| **RPATH / RUNPATH** | Runtime Library Search Path | Directory paths embedded inside an ELF binary's `.dynamic` section (`DT_RPATH` / `DT_RUNPATH`) for `ld.so`. |
| **vDSO** | Virtual Dynamic Shared Object | Kernel-mapped shared page in every process accelerating read-only syscalls (`clock_gettime`) in Ring 3. |

---

## 3. Fundamentals

### 3.1 Essential Systems Data Structures & Big-O
Asymptotic **Big-O** ($O(1)$, $O(\log n)$, $O(n)$) ignores constant factors—but in systems engineering, a cache miss (60–100 ns) is 100× slower than an L1 hit (1 ns), and an NVMe read (50 $\mu$s) is 50,000× slower.

| Data Structure | Average Lookup / Insert | Worst-Case | Hardware / Systems Strength | Canonical Systems Use |
| :--- | :--- | :--- | :--- | :--- |
| **Hash Table** | $O(1)$ / $O(1)$ | $O(n)$ (collisions) | Open addressing (linear/Robin Hood) packs keys into contiguous cache lines. | Kernel `dentry` cache, routing tables, symbol lookup (`.gnu.hash`). |
| **B+ Tree** | $O(\log_B n)$ | $O(\log_B n)$ | High branching factor $B$ matches 4 KB/16 KB disk/RAM pages; leaves are linked for fast range scans. | Filesystem extents (ext4, XFS, Btrfs), database indexes (PostgreSQL, InnoDB). |
| **Ring Buffer** | $O(1)$ enqueue/dequeue | $O(1)$ | Fixed contiguous array; zero allocations; lock-free SPSC with atomic `head`/`tail` indices. | NIC/NVMe DMA descriptor rings, kernel `dmesg` log, `io_uring` SQ/CQ. |

```text
Ring Buffer (Capacity N = 8, Power-of-2 Mask: idx & (N - 1)):
+----+----+----+----+----+----+----+----+
| D0 | D1 | D2 |    |    |    | D6 | D7 |
+----+----+----+----+----+----+----+----+
  0    1    2    3    4    5    6    7
                 ^              ^
               head           tail
            (producer)      (consumer)
Empty: head == tail | Full: (head - tail) == N
```

### 3.2 C Programming Fundamentals & Memory Layout
- **Pointers & Arithmetic**: A pointer `T *p` holds a virtual memory address. Adding `1` (`p + 1`) advances the address by `sizeof(T)` bytes.
- **Stack vs. Heap**:
  - **Stack**: LIFO frame per function call (`RSP` moves down on entry, up on return). Allocation is 1 CPU instruction, cache-hot, and automatically freed on `return`—but bounded (typically 8 MB via `ulimit -s`). Returning a pointer to a local stack variable creates a **dangling pointer**.
  - **Heap**: Dynamic memory via `malloc()`/`calloc()`/`realloc()`/`free()` (backed by `brk()` for small chunks or `mmap()` for large allocations $\ge$ 128 KB in glibc). Must be explicitly freed; forgetting causes **memory leaks**, freeing twice causes **double-free** heap corruption, and accessing freed memory causes **use-after-free (UAF)**.
- **Struct Padding & Alignment**: Compilers insert padding bytes so $k$-byte members sit at addresses divisible by $k$ (e.g., `int64_t` at 8-byte alignment). Ordering struct fields from largest to smallest eliminates wasted padding and shrinks cache-line footprint.

---

## 4. Architecture

### 4.1 The C Compilation and Linking Pipeline

```mermaid
flowchart LR
    Src["source.c + headers.h"] -->|"1. Preprocessor (cpp)"| PP["Expanded C (.i)"]
    PP -->|"2. Compiler (cc1)"| Asm["Assembly (.s)"]
    Asm -->|"3. Assembler (as)"| Obj["Relocatable Object (.o)<br/>ELF ET_REL"]
    Libs["Static (.a) / Shared (.so) / crt1.o"] --> Linker
    Obj -->|"4. Linker (ld)"| Linker["Symbol Resolution + Relocation"]
    Linker --> ELF["ELF Executable / Shared Object<br/>ET_EXEC or ET_DYN"]
```

### 4.2 ELF Dual View: Linking View (Sections) vs. Execution View (Segments)
An ELF file has two structural tables serving two different consumers:
- **Section Header Table** (used by `ld`, `readelf -S`, `gdb`): Organizes code and data logically (`.text`, `.rodata`, `.data`, `.bss`, `.symtab`, `.rela.plt`). Stripped binaries may remove `.symtab`, and sections are not required at runtime.
- **Program Header Table** (used by the Linux kernel `execve()` and `ld-linux.so`): Groups sections with matching memory permissions into contiguous **Segments** (`PT_LOAD`):
  - `R-X` (`PF_R | PF_X`): `.text`, `.plt`, `.rodata` (or separate `R--` segment).
  - `RW-` (`PF_R | PF_W`): `.data`, `.bss`, `.got`.
  - `PT_INTERP`: Path to the dynamic linker (e.g., `/lib64/ld-linux-x86-64.so.2`).
  - `PT_GNU_STACK`: Marks the stack non-executable (`RW-`, preventing shellcode execution on stack).

---

## 5. Internal Mechanisms

### 5.1 Dynamic Linking: GOT, PLT, and Lazy Binding
Because shared libraries (`libc.so.6`) are loaded at randomized virtual addresses (ASLR) at runtime, `.text` in a binary cannot hardcode the address of `printf()`. Instead, `.text` calls `printf@plt`:

```mermaid
sequenceDiagram
    participant Code as .text (call printf@plt)
    participant PLT as .plt stub (R-X)
    participant GOT as .got.plt (RW-)
    participant LD as ld-linux.so (_dl_runtime_resolve)
    participant Libc as libc.so.6 (printf)

    Code->>PLT: 1. Jump to printf@plt
    PLT->>GOT: 2. Indirect jmp *GOT[printf]
    Note over GOT: First call: GOT points back to PLT+6!
    GOT->>LD: 3. Push reloc index -> call _dl_runtime_resolve
    LD->>GOT: 4. Patch GOT[printf] with real libc address
    LD->>Libc: 5. Jump to printf()
    Note over Code,Libc: Subsequent calls jump directly: PLT -> GOT -> printf()
```

When compiled with **Full RELRO** (`-Wl,-z,relro,-z,now`), `ld-linux.so` resolves *all* symbols at startup before `main()` runs and marks `.got` read-only (`mprotect`), eliminating GOT overwrite exploits.

### 5.2 Static vs. Dynamic Libraries & Search Order
- **Static Library (`libfoo.a`)**: An `ar` archive of `.o` files. `ld` copies used object code directly into the final executable. Zero runtime dependencies, larger binary, and security patches require recompiling every binary.
- **Shared Library (`libfoo.so`)**: Compiled with `-fPIC -shared`. Mapped once in physical RAM and shared across processes via the kernel Page Cache.
- **`ld-linux.so` Search Precedence**:
  1. `DT_RPATH` inside the ELF binary (deprecated; overrides `LD_LIBRARY_PATH`!).
  2. `LD_LIBRARY_PATH` environment variable (ignored for `setuid`/`setgid` binaries).
  3. `DT_RUNPATH` inside the ELF binary (modern replacement for `RPATH`).
  4. `/etc/ld.so.cache` (binary index built by `ldconfig` from `/etc/ld.so.conf.d/*.conf`).
  5. Default system paths (`/lib`, `/usr/lib`, `/lib64`, `/usr/lib64`).

### 5.3 System Call ABI (x86_64 System V AMD64)
- **User Function Call**: Arguments in `RDI`, `RSI`, `RDX`, `RCX`, `R8`, `R9`; return in `RAX`; stack 16-byte aligned before `CALL`.
- **Kernel `SYSCALL`**: Syscall number in `RAX` (e.g., `1` = `write`, `59` = `execve`); arguments in `RDI`, `RSI`, `RDX`, **`R10`** (replaces `RCX` because `SYSCALL` overwrites `RCX` with return `RIP` and `R11` with `RFLAGS`), `R8`, `R9`. Kernel returns result in `RAX` (negative `-4095..-1` indicates `-errno`, which glibc translates into `-1` and sets thread-local `errno`).

---

## 6. Dependencies

C development and ELF/syscall inspection require:
- **Packages**:
  - `gcc` / `clang` (compiler driver)
  - `binutils` (`ld`, `as`, `readelf`, `objdump`, `nm`, `strip`, `ar`, `strings`)
  - `glibc` (`libc6` / `libc-bin` on Debian; `glibc` / `glibc-common` on RHEL) providing `ld-linux-x86-64.so.2`, `ldd`, `ldconfig`
  - `strace` (`strace` package)
- **Kernel Subsystems**: `binfmt_elf` (kernel ELF loader), `ptrace` (used by `strace` and `gdb`), `vDSO`.
- **Permissions**: Inspecting own binaries is unprivileged; `strace -p <pid>` on another process requires same UID and `kernel.yama.ptrace_scope` compliance (or `root` / `CAP_SYS_PTRACE`).

---

## 7. Command-Line Interface

### 7.1 `readelf`
1. **Binary identity**: `/usr/bin/readelf` (package: `binutils`).
2. **Purpose & problem solved**: Parses and displays raw ELF structures without relying on `libbfd` (making it authoritative even for corrupted or non-native-endian ELF binaries).
3. **Syntax grammar**: `readelf [options] <elf-file>`
4. **Options & modifiers**:
   - `-h`: ELF header (`Type`, `Machine`, `Entry point`).
   - `-l`: Program headers (segments) and section-to-segment mapping.
   - `-S`: Section headers (`.text`, `.got`, `.bss`, etc.).
   - `-d`: `.dynamic` section (`NEEDED` shared libs, `RPATH`/`RUNPATH`, `BIND_NOW`).
   - `-s` / `--dyn-syms`: Symbol tables (`.symtab` / `.dynsym`).
   - `-r`: Relocation entries (`.rela.plt`, `.rela.dyn`).
   - `-W`: Wide output (prevents 80-column truncation).
5. **Input**: Path to ELF file (`.o`, `.so`, executable, or core dump).
6. **Output**: Structured text on `stdout`; format errors on `stderr`.
7. **Side effects**: Read-only.
8. **Permissions**: Read permission on target file.
9. **Exit status**: `0` on success; `1` if file is missing or not valid ELF.
10. **Verification**: `file <binary>` confirms ELF class (`ELF 64-bit LSB pie executable`) matching `readelf -h`.
11. **Error diagnosis**: `readelf: Error: Not an ELF file` (e.g., running on a shell script or `.a` archive without ELF magic `7f 45 4c 46`).
12. **Discovery**: `man 1 readelf`, `readelf --help`.
13. **Distribution/version notes**: Identical across Debian/Ubuntu and RHEL-family (`binutils`).

### 7.2 `objdump`
1. **Binary identity**: `/usr/bin/objdump` (package: `binutils`).
2. **Purpose & problem solved**: Disassembles machine code into assembly instructions and dumps section contents.
3. **Syntax grammar**: `objdump [options] <objfile>`
4. **Options & modifiers**:
   - `-d` / `-D`: Disassemble executable sections (`.text`, `.plt`) / all sections.
   - `-M intel`: Use Intel assembly syntax (`mov rax, rdi`) instead of default AT&T syntax (`mov %rdi, %rax`).
   - `-S`: Interleave C source code with assembly (when compiled with `-g`).
   - `-T`: Dump dynamic symbol table.
5. **Input**: Object file, shared library, or ELF executable.
6. **Output**: Disassembly listings with virtual addresses, raw hex opcodes, and mnemonics on `stdout`.
7. **Side effects**: Read-only.
8. **Permissions**: Read permission on target file.
9. **Exit status**: `0` on success; `1` on invalid file/architecture.
10. **Verification**: Cross-check function addresses against `nm -n <binary>` or `readelf -s`.
11. **Error diagnosis**: `File format not recognized` indicates stripped/non-ELF input or foreign architecture without `binutils-multiarch`.
12. **Discovery**: `man 1 objdump`, `objdump --help`.
13. **Distribution/version notes**: Identical flags across Debian/Ubuntu and RHEL-family.

### 7.3 `ldd`
1. **Binary identity**: `/usr/bin/ldd` (shell script wrapper invoking the dynamic linker; package: `libc-bin` on Debian/Ubuntu, `glibc-common` on RHEL).
2. **Purpose & problem solved**: Prints the shared object dependencies required by an executable or shared library and where `ld-linux.so` resolves them.
3. **Syntax grammar**: `ldd [options] <file>...`
4. **Options & modifiers**:
   - `-v`: Verbose (prints symbol version requirements).
   - `-u`: Print unused direct dependencies (candidates for `-Wl,--as-needed`).
   - `-r`: Perform relocations and report missing symbols.
5. **Input**: Path to dynamically linked ELF binary or `.so`.
6. **Output**: `libname.so => /path/to/lib.so (0xaddr)` on `stdout`.
7. **Side effects**: Read-only on normal binaries; **security warning**: older/malformed binaries with custom `PT_INTERP` can execute code when inspected with `ldd`! For untrusted binaries, use `readelf -d <bin> | grep NEEDED` or `objdump -p <bin> | grep NEEDED` instead.
8. **Permissions**: Unprivileged.
9. **Exit status**: `0` on success; `1` if file is not a dynamic executable (e.g., static binary prints `not a dynamic executable`).
10. **Verification**: `readelf -d <bin> | grep -E "NEEDED|RUNPATH"`.
11. **Error diagnosis**: `libfoo.so => not found` means the library is missing, wrong architecture (32-bit vs. 64-bit), or its directory is absent from `RUNPATH`/`/etc/ld.so.cache`.
12. **Discovery**: `man 1 ldd`, `ldd --help`.
13. **Distribution/version notes**: Multiarch paths differ: Debian/Ubuntu uses `/lib/x86_64-linux-gnu/`; RHEL-family uses `/lib64/`.

### 7.4 `strace`
1. **Binary identity**: `/usr/bin/strace` (package: `strace`).
2. **Purpose & problem solved**: Intercepts and decodes every system call, argument, return value, `errno`, and signal between a process and the Linux kernel using `ptrace(2)`.
3. **Syntax grammar**: `strace [options] <command [args]> | -p <pid>`
4. **Options & modifiers**:
   - `-f`: Follow child processes and threads (`fork`/`clone`).
   - `-e trace=<set>`: Filter syscalls (e.g., `-e trace=file`, `-e trace=network`, `-e trace=openat,read,write`).
   - `-T`: Show time spent inside each syscall.
   - `-t` / `-tt`: Wall-clock timestamps (microsecond precision with `-tt`).
   - `-c`: Summary table of syscall counts, total time, and errors.
   - `-s <len>`: Increase string truncation limit (default 32 bytes; use `-s 256`).
5. **Input**: Target command or running PID.
6. **Output**: Syscall trace to `stderr` (use `-o trace.log` to separate from program output).
7. **Side effects**: Attaches via `ptrace`, stopping the target twice per syscall (entry and exit), which introduces **significant latency overhead**—never run unfiltered `strace` on high-throughput production databases.
8. **Permissions**: Launching a new process is unprivileged; attaching `-p <pid>` requires same UID and `ptrace_scope` permission (or `root`).
9. **Exit status**: Mirrors the traced command's exit status (or `1` on attach failure).
10. **Verification**: Match `openat(...) = -1 ENOENT` or `EACCES` directly to missing config files or permission errors.
11. **Error diagnosis**: `strace: attach: ptrace(PTRACE_SEIZE, ...): Operation not permitted` indicates `kernel.yama.ptrace_scope=1` blocking non-child attach; run as `root` or trace from launch.
12. **Discovery**: `man 1 strace`, `strace --help`.
13. **Distribution/version notes**: Identical across Debian/Ubuntu and RHEL-family.

---

## 8. Configuration Language (`ld.so.conf` and Linker Directives)

### 8.1 Dynamic Linker Configuration (`/etc/ld.so.conf` and `/etc/ld.so.conf.d/*.conf`)
- **Parser**: `ldconfig(8)` reads `/etc/ld.so.conf` and compiles `/etc/ld.so.cache`, which `ld-linux.so` mmaps at process startup.
- **Syntax**: One directory path per line (e.g., `/usr/local/lib64`). Comments start with `#`. Supports `include <glob>` (standard `/etc/ld.so.conf` contains `include /etc/ld.so.conf.d/*.conf`).
- **Scope & Precedence**: System-wide; `/etc/ld.so.conf.d/*.conf` files are processed in alphabetical order. Overridden at runtime by `DT_RPATH`, `LD_LIBRARY_PATH`, or `DT_RUNPATH`.
- **Validation & Reload**: Run `sudo ldconfig -v` to rebuild `/etc/ld.so.cache` and print discovered libraries; verify with `ldconfig -p | grep <libname>`.
- **Error Behavior**: Non-existent directories in `.conf` files are silently skipped by `ldconfig`.

---

## 9. Installation and Implementation

### Manual Toolchain Setup & Compiling with Hardening
Install the C/ELF toolchain:
- **Debian/Ubuntu**: `sudo apt-get install -y build-essential binutils strace gdb`
- **RHEL-family**: `sudo dnf install -y gcc make binutils strace gdb`

Compile a C program with full warnings, debugging symbols, and modern ELF hardening flags:
```bash
gcc -Wall -Wextra -O2 -g \
    -fPIE -pie \
    -fstack-protector-strong \
    -D_FORTIFY_SOURCE=2 \
    -Wl,-z,relro,-z,now \
    -o app app.c
```
Build and register a custom shared library manually:
```bash
gcc -fPIC -shared -Wall -O2 -o libcalc.so calc.c
sudo cp libcalc.so /usr/local/lib/
echo "/usr/local/lib" | sudo tee /etc/ld.so.conf.d/local.conf
sudo ldconfig
```

---

## 10. Verification and Validation

1. **Verify ELF Type & Security Mitigations**:
   ```bash
   readelf -h app | grep -E "Type:|Entry"
   readelf -l app | grep -E "INTERP|GNU_STACK|GNU_RELRO"
   readelf -d app | grep -E "NEEDED|BIND_NOW|RUNPATH"
   ```
   Expected: `Type: DYN (Position-Independent Executable file)`, `GNU_STACK` is `RW` (not `RWE`), and `BIND_NOW` is present (Full RELRO).
2. **Verify Shared Library Resolution**:
   `ldd ./app` -> Every `lib*.so` resolves to an existing path with zero `not found` lines.
3. **Verify Syscall Behavior**:
   `strace -e trace=file ./app` -> Confirms exact paths opened and clean `exit_group(0)`.

---

## 11. Troubleshooting

### 10-Step Structured Binary & Runtime Diagnostic Method
1. **Capture exact failure**: Compile-time error, link-time `undefined reference`, load-time `cannot open shared object`, or runtime `SIGSEGV`/`SIGABRT`.
2. **Verify file type & architecture**: `file <binary>` (check x86_64 vs. aarch64, static vs. dynamic).
3. **Check ELF interpreter (`PT_INTERP`)**: `readelf -l <bin> | grep interpreter` (missing `/lib64/ld-linux-x86-64.so.2` inside Alpine `musl` containers causes misleading `No such file or directory` on `execve`).
4. **Check shared library resolution**: `ldd <bin>` or `readelf -d <bin> | grep -E "NEEDED|RPATH|RUNPATH"`.
5. **Inspect `ldconfig` cache**: `ldconfig -p | grep <missing_lib>`.
6. **Check missing symbols**: `nm -D <lib.so>` vs. `readelf -s <bin> | grep UND` (detects ABI mismatches or C++ name mangling).
7. **Trace runtime syscalls**: `strace -f -e trace=file,memory ./<bin>` to see exact failing `openat()` or `mmap()`.
8. **Diagnose `SIGSEGV` / `SIGABRT`**: Compile with `-fsanitize=address,undefined -g` (ASan/UBSan) or inspect core dump with `gdb ./<bin> core` (`bt`).
9. **Check `ulimit` and stack**: `ulimit -s` (stack overflow from deep recursion or huge local arrays).
10. **Verify toolchain/linker flags**: Ensure `-l<lib>` appears *after* object files on the `gcc` command line (GNU `ld` resolves static archives left-to-right).

### Common Failure Modes
- **Alpine vs. glibc `No such file or directory`**: Executing a dynamically linked glibc binary inside an Alpine container fails with `exec: No such file or directory`—not because the binary is missing, but because `PT_INTERP` (`/lib64/ld-linux-x86-64.so.2`) does not exist in `musl` Alpine.
- **Link-Order `undefined reference`**: `gcc -lm main.o` fails on static/strict linkers because `ld` scans `libm` before seeing `main.o`'s unresolved `sin()` reference. Always place libraries *after* objects: `gcc main.o -lm`.
- **Use-After-Free / Buffer Overflow**: Corrupts `malloc` chunk metadata, causing delayed crashes inside `free()` (`double free or corruption`) far from the actual bug.

---

## 12. Security

- **Memory Corruption Mitigations**:
  - **ASLR + PIE (`-fPIE -pie`)**: Randomizes `.text`, `.got`, heap, and stack base addresses on every `execve()`.
  - **NX / `PT_GNU_STACK`**: Marks stack and heap non-executable (`W^X` — Write XOR Execute).
  - **Stack Canaries (`-fstack-protector-strong`)**: Places a random guard value (`%fs:0x28`) before the saved return address on the stack; checked before `RET`.
  - **Full RELRO (`-Wl,-z,relro,-z,now`)**: Resolves GOT at startup and marks it read-only, preventing GOT hijacking.
- **`LD_PRELOAD` & `LD_LIBRARY_PATH` Risks**: Allow injecting arbitrary shared objects into dynamically linked processes. Linux's `ld-linux.so` automatically strips `LD_PRELOAD` and `LD_LIBRARY_PATH` when executing `setuid`/`setgid` binaries (`AT_SECURE=1` in the auxiliary vector). Never embed relative paths (`.`) in `RPATH` or `/etc/ld.so.conf`.

---

## 13. Advanced Engineering

- **Cache-Line-Aware Data Structures & `struct` Packing**: Replacing a pointer-chasing linked list (`O(1)` insert, terrible cache locality) with an open-addressed hash table or flat ring buffer improves throughput by 5–20× on modern CPUs due to hardware sequential prefetching.
- **Zero-Copy & `vDSO`**: High-performance C systems avoid kernel-to-user copies using `mmap()`, `sendfile()`, `splice()`, and `io_uring` shared ring buffers, while `vDSO` allows `clock_gettime()` to read kernel-updated TSC time directly in Ring 3 (~15 ns vs. ~100+ ns for a full syscall).
- **Static vs. Dynamic Trade-offs in Containers**: Statically linking (`musl` or Go) produces self-contained `scratch` images with zero `ld.so` attack surface, while dynamic linking (`glibc`) enables central security patching and shared Page Cache footprint across dense multi-process hosts.

---

## 14. Practical Laboratories

### Lab A3-1: C Memory Layout, ELF GOT/PLT Inspection, and `strace`/`ldd` Fault Injection

1. **Learning Objective**: Compile C to ELF, inspect sections/segments/GOT/PLT with `readelf` and `objdump`, and diagnose missing shared-library and memory-fault scenarios.
2. **Required Knowledge**: Sections 3–8 of this module.
3. **Required Environment**: Linux VM with `gcc`, `binutils`, `strace`, and `libc-bin`/`glibc-common`.
4. **System Topology**:
   ```text
   [hello.c] --(gcc)--> [hello ELF] --(PT_INTERP: ld-linux.so)--> [libdemo.so + libc.so.6]
   ```
5. **Addressing & Naming Plan**: Working directory `~/lab-a3/`.
6. **Initial Conditions**: Clean directory `mkdir -p ~/lab-a3 && cd ~/lab-a3`.
7. **Tasks**:
   - **Task 1**: Create `libdemo.c` (`int add(int a, int b) { return a + b; }`) and `main.c` calling `add(2, 3)` and `printf()`. Compile `libdemo.so` (`gcc -fPIC -shared -o libdemo.so libdemo.c`) and `main` (`gcc -o main main.c -L. -ldemo -Wl,-rpath,'$ORIGIN'`).
   - **Task 2**: Inspect `readelf -h main`, `readelf -l main`, and `readelf -d main` (verify `NEEDED` and `RUNPATH`).
   - **Task 3**: Disassemble `main` and `.plt` with `objdump -d -M intel main | grep -A 20 "<main>:"`.
   - **Task 4**: Trace `main` with `strace -e trace=openat,mmap,write ./main` to observe `ld-linux.so` mapping `libdemo.so` and `libc.so.6` before `write(1, ...)`.
8. **Expected Behavior**: `./main` prints `5` and exits `0`; `readelf -d` shows `libdemo.so` and `$ORIGIN` in `RUNPATH`.
9. **Verification Commands & Expected Outputs**:
   - `ldd ./main` -> `libdemo.so => .../lab-a3/libdemo.so`.
10. **Failure Scenarios (Deliberate Fault Injection)**:
    - *Scenario A (Broken Shared Library Path)*: Recompile `main` **without** `-Wl,-rpath,'$ORIGIN'` (`gcc -o main_broken main.c -L. -ldemo`). Run `./main_broken` and observe `error while loading shared libraries: libdemo.so: cannot open shared object file`.
    - *Scenario B (Stack/Heap Bug with ASan)*: Compile a 5-line C snippet with an out-of-bounds heap write using `gcc -fsanitize=address -g bug.c -o bug` and observe AddressSanitizer pinpointing the exact line and byte offset.
11. **Systematic Troubleshooting Guide**:
    - Run `ldd ./main_broken` -> confirms `libdemo.so => not found`.
    - Run `readelf -d ./main_broken | grep -E "NEEDED|RUNPATH"` -> confirms no `RUNPATH` is embedded.
    - Fix via `LD_LIBRARY_PATH=. ./main_broken`, recompile with `RUNPATH`, or install `libdemo.so` into `/usr/local/lib` + `sudo ldconfig`.
12. **Cleanup and Recovery**: `rm -rf ~/lab-a3`.
13. **Further Experiments**: Compare `readelf -r main` with and without `-Wl,-z,relro,-z,now` to observe `.rela.plt` moving into `.rela.dyn` under Full RELRO.

---

## 15. Assessment

| Level | Competency | Question / Practical Prompt | Expected Answer / Verification |
| :--- | :--- | :--- | :--- |
| **Level 1** | **Operator** | Which command lists shared library dependencies of an executable, and which command traces its system calls? | `ldd <binary>` (or `readelf -d <binary> \| grep NEEDED` for untrusted binaries); `strace <binary>`. |
| **Level 2** | **Administrator** | A binary fails with `libcustom.so: cannot open shared object file` even though `libcustom.so` exists in `/opt/app/lib/`. How do you register it system-wide? | Add `/opt/app/lib` to `/etc/ld.so.conf.d/app.conf` and run `sudo ldconfig`. |
| **Level 3** | **Engineer** | Explain the difference between `.text`, `.rodata`, `.data`, and `.bss` in an ELF file, and why `.bss` occupies 0 bytes on disk. | `.text`: executable code (`R-X`); `.rodata`: constants (`R--`); `.data`: initialized globals (`RW-`); `.bss`: zero-initialized globals (`RW-`), which only stores its size in metadata and is zero-allocated by the kernel at load time. |
| **Level 4** | **Senior Engineer** | Describe how `GOT` and `PLT` enable lazy binding in dynamically linked ELF binaries, and how Full RELRO changes this behavior. | On first call, `PLT` jumps via `GOT` back into `ld-linux.so` (`_dl_runtime_resolve`), which patches `GOT` with the real function address. Full RELRO (`-Wl,-z,relro,-z,now`) resolves all symbols at startup and marks `.got` read-only, preventing GOT overwrite attacks. |
| **Level 5** | **Architect** | Why do production filesystems and databases use B+ trees on disk and power-of-2 ring buffers for NIC/NVMe DMA, rather than Red-Black trees and linked-list queues? | B+ trees match high fan-out to 4 KB/16 KB pages, minimizing tree height (disk/cache-line hops) and supporting sequential leaf scans; power-of-2 ring buffers use contiguous memory with bitwise masking (`idx & (N-1)`), zero heap allocations, and lock-free SPSC atomic indices. |

---

## 16. References

1. **Tool Interface Standards (TIS) Committee**, *Executable and Linking Format (ELF) Specification* (Version 1.2).
2. **System V Application Binary Interface**, *AMD64 Architecture Processor Supplement* (Calling conventions, ELF x86_64 relocations, syscall ABI).
3. **ISO/IEC 9899**, *Programming Languages — C* (C11 / C17 Standard).
4. **Drepper, U.**, *How To Write Shared Libraries* (GOT, PLT, `ld.so`, symbol versioning).
5. **Linux `man-pages`**, `elf(5)`, `ld.so(8)`, `ldconfig(8)`, `ldd(1)`, `readelf(1)`, `objdump(1)`, `strace(1)`, `syscall(2)`, `vdso(7)`.
6. **Bryant, R. E., & O'Hallaron, D. R.**, *Computer Systems: A Programmer's Perspective (CS:APP)* (3rd ed., Pearson).
