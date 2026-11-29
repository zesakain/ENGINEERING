# Stage 3: Computational Thinking and Programming

> **Target Audience**: Absolute beginners who have completed Stages 0–2 (computer architecture basics, operating system concepts, and basic shell navigation) and are ready to learn how to think algorithmically, write Python 3 programs, automate tasks in Bash, process text, and interact with files and OS processes.
>
> **Domain Bridges**:
> - [Domain A3: C, Compilation & ELF](../subjects/computer-science/a3-c-and-elf.md) (compiled systems programming, memory layout, and binaries)
> - [Domain G1: Bash & Text Processing](../subjects/automation/g1-bash-and-text-processing.md) (production shell scripting, pipelines, `awk`/`sed`, and automation)

---

## How This Stage Works: The 14-Step Beginner Sequence

Programming is not about memorizing syntax—it is about **breaking ambiguous human problems into unambiguous, step-by-step instructions** that a machine can execute deterministically. This stage follows a 14-step progressive sequence:

1. **Step 1**: Why Programs Exist & Computational Thinking (Decomposition, Pattern Recognition, Abstraction)
2. **Step 2**: Algorithms, Flowcharts & Pseudocode
3. **Step 3**: Variables, Memory & Data Types
4. **Step 4**: Boolean Logic & Conditional Branching (`if` / `elif` / `else`)
5. **Step 5**: Iteration & Loops (`for`, `while`, `break`, `continue`)
6. **Step 6**: Functions, Scope & Modularity
7. **Step 7**: Core Data Structures (Lists, Tuples, Dictionaries, Sets)
8. **Step 8**: Error Handling, Exceptions & Defensive Thinking
9. **Step 9**: Python 3 in Practice (Writing, Running & Debugging Scripts)
10. **Step 10**: Bash Fundamentals (Variables, Quoting, Exit Codes & Control Flow)
11. **Step 11**: Pipes, Redirection & Text Processing (`grep`, `cut`, `sort`, `uniq`, `sed`, `awk`)
12. **Step 12**: Regular Expressions (Matching Patterns Safely & Precisely)
13. **Step 13**: Files, Streams & Process Interaction (Python + OS)
14. **Step 14**: Capstone Mini-Project & Verification Check

---

## Step 1: Why Programs Exist & Computational Thinking

### Plain-Language Intuition
A computer CPU is fast, obedient, and completely literal. It cannot "figure out what you meant." **Computational thinking** is the skill of translating a messy real-world task into exact rules a machine can follow without guessing.

### The Four Pillars of Computational Thinking
1. **Decomposition**: Breaking a large problem into small, manageable sub-problems.
   - *Example*: "Monitor a web server" decomposes into: (a) check if port 443 responds, (b) measure response time, (c) log the result with a timestamp, (d) alert if it fails 3 times in a row.
2. **Pattern Recognition**: Spotting similarities across sub-problems so you don't solve the same problem twice.
   - *Example*: Checking port 80, port 443, and port 22 all follow the same pattern: `connect(host, port) -> success/fail`.
3. **Abstraction**: Hiding irrelevant details so you can focus on what matters right now.
   - *Example*: When checking if a file exists, you don't need to think about SATA electrical signals or ext4 inode bitmaps; you ask the OS: `does_file_exist("/etc/hosts")`.
4. **Algorithmic Design**: Writing an explicit, ordered sequence of steps that terminates with the right answer.

---

## Step 2: Algorithms, Flowcharts & Pseudocode

An **algorithm** is a finite, unambiguous sequence of steps that transforms **input** into **output**.

### Visual Thinking with Flowcharts
Before typing code, engineers often sketch a flowchart to verify logic paths—especially edge cases:

```mermaid
flowchart TD
    A(["Start"]) --> B["Read disk_usage_percent"]
    B --> C{"disk_usage_percent >= 90?"}
    C -- "Yes" --> D["Print CRITICAL alert"]
    C -- "No" --> E{"disk_usage_percent >= 75?"}
    E -- "Yes" --> F["Print WARNING alert"]
    E -- "No" --> G["Print OK"]
    D --> H(["End"])
    F --> H
    G --> H
```

### Pseudocode: Thinking Without Syntax Noise
**Pseudocode** looks like structured English. There is no compiler for pseudocode; it exists for *humans* to verify logic:

```text
FUNCTION check_disk(usage_percent):
    IF usage_percent < 0 OR usage_percent > 100:
        RETURN "INVALID INPUT"
    IF usage_percent >= 90:
        RETURN "CRITICAL"
    ELSE IF usage_percent >= 75:
        RETURN "WARNING"
    ELSE:
        RETURN "OK"
```

> **Engineering Habit**: Always test your pseudocode mentally with **boundary values** (`-1`, `0`, `74`, `75`, `89`, `90`, `100`, `101`) before writing real code. Most production bugs live on boundaries (`>` vs `>=`).

---

## Step 3: Variables, Memory & Data Types

### What Is a Variable?
A **variable** is a named label attached to a value stored in memory (RAM). In Python, think of a variable as a sticky note attached to an object in memory.

### Fundamental Data Types
Every value has a **type**, which determines what operations are legal on it:

| Type | Python Name | Examples | What It Represents | Common Pitfall |
| :--- | :--- | :--- | :--- | :--- |
| **Integer** | `int` | `0`, `42`, `-7`, `65535` | Whole numbers (ports, PIDs, counts) | Dividing two ints with `/` produces a `float` in Python 3 (`5 / 2 == 2.5`) |
| **Floating-Point** | `float` | `3.14`, `0.01`, `-9.8` | Real numbers with decimals (CPU load, latency) | Binary rounding inaccuracy (`0.1 + 0.2 != 0.3` exactly) |
| **String** | `str` | `"eth0"`, `'192.168.1.1'` | Text (hostnames, file paths, log lines) | `"10" + "20"` is `"1020"` (concatenation), NOT `30` |
| **Boolean** | `bool` | `True`, `False` | Logical truth values | Case-sensitive in Python (`True`, not `true`) |
| **None** | `NoneType` | `None` | Explicit absence of a value | Calling methods on `None` raises `AttributeError` |

```python
hostname = "web-01"       # str
ssh_port = 22             # int
load_avg = 1.45           # float
is_healthy = True         # bool

# Type conversion (explicit casting)
port_text = str(ssh_port)       # "22"
user_port = int("8080")         # 8080
```

---

## Step 4: Boolean Logic & Conditional Branching

Programs make decisions using **Boolean expressions**—statements that evaluate to `True` or `False`.

### Comparison & Logical Operators
- **Comparisons**: `==` (equal), `!=` (not equal), `<`, `<=`, `>`, `>=`
  - *Warning*: `=` is **assignment** (`x = 5`); `==` is **comparison** (`x == 5`).
- **Logical combinators**:
  - `and`: `True` only if **both** sides are `True`
  - `or`: `True` if **at least one** side is `True`
  - `not`: Flips `True` to `False` and vice versa

### Branching in Python
Python uses **indentation (4 spaces)** to define which lines belong inside a branch:

```python
cpu_percent = 85
memory_percent = 92

if cpu_percent > 90 and memory_percent > 90:
    print("CRITICAL: Both CPU and RAM exhausted")
elif cpu_percent > 90 or memory_percent > 90:
    print("WARNING: One resource is critically high")
else:
    print("OK: Resources within normal bounds")
```

---

## Step 5: Iteration & Loops

Loops let a program repeat an action without duplicating code.

### `for` Loops (Known Sequence / Count)
Use `for` when iterating over a collection or a fixed range:

```python
servers = ["web-01", "web-02", "db-01"]
for server in servers:
    print(f"Checking health of {server}...")

# Counting 1 to 5 (range stops BEFORE the second argument)
for attempt in range(1, 6):
    print(f"Connection attempt {attempt}")
```

### `while` Loops (Condition-Driven)
Use `while` when you don't know ahead of time how many iterations are needed:

```python
retries = 0
connected = False

while not connected and retries < 3:
    retries += 1
    print(f"Retry #{retries}")
    # Simulate success on 2nd try
    if retries == 2:
        connected = True
```

### Loop Control: `break` and `continue`
- `break`: Immediately exits the loop.
- `continue`: Skips the rest of the current iteration and jumps to the next one.

> **Infinite Loop Danger**: Always ensure a `while` loop's condition can eventually become `False` (or has a `break` / max-retry guard).

---

## Step 6: Functions, Scope & Modularity

A **function** is a reusable, named block of code that takes **parameters** (inputs), performs work, and optionally returns a **result** (`return`).

```python
def is_valid_port(port):
    """Return True if port is in valid TCP/UDP range 1..65535."""
    return isinstance(port, int) and 1 <= port <= 65535

print(is_valid_port(443))    # True
print(is_valid_port(70000))  # False
```

### Variable Scope
- **Local scope**: Variables created inside a function exist *only* while that function runs. They vanish when the function returns.
- **Global scope**: Variables defined at the top level of a script. Relying on global variables inside functions makes code fragile and hard to test—prefer passing parameters and returning values.

---

## Step 7: Core Data Structures

Choosing the right data structure makes programs clean and fast:

| Structure | Syntax | Ordered? | Mutable? | Duplicates? | Best Use Case |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **List** | `["a", "b"]` | Yes | Yes | Yes | Ordered sequence of items (log lines, server list) |
| **Tuple** | `("10.0.0.1", 22)` | Yes | **No** | Yes | Fixed record that shouldn't change (host, port pair) |
| **Dictionary** | `{"eth0": "up"}` | Insertion-ordered | Yes | Keys: No | Key-value lookup (hostname -> IP, config settings) |
| **Set** | `{"22", "80", "443"}` | No | Yes | **No** | Unique membership & set math (unique IPs, open ports) |

```python
# Dictionary example: mapping service names to ports
service_ports = {
    "ssh": 22,
    "http": 80,
    "https": 443,
}

# Safe lookup with .get() avoids KeyError if key is missing
dns_port = service_ports.get("dns", 53)

# Set example: deduplicating IP addresses from a log
raw_ips = ["10.0.0.5", "10.0.0.8", "10.0.0.5", "10.0.0.9"]
unique_ips = set(raw_ips)  # {"10.0.0.5", "10.0.0.8", "10.0.0.9"}
```

---

## Step 8: Error Handling & Defensive Thinking

Real systems fail: files disappear, networks time out, users type `"abc"` instead of `"22"`. **Defensive programming** anticipates failure instead of crashing with an ugly traceback.

### `try` / `except` / `finally`
```python
raw_input_port = "not_a_number"

try:
    port = int(raw_input_port)
except ValueError as err:
    print(f"Invalid port number: {err}")
    port = 8080
finally:
    print(f"Using port: {port}")
```

**Golden Rules of Error Handling**:
1. Catch **specific** exceptions (`ValueError`, `FileNotFoundError`, `PermissionError`), never a bare `except:` that hides bugs like `KeyboardInterrupt` or typos.
2. Fail loudly with clear context (what failed, on which file/host, and why) rather than silently ignoring errors.

---

## Step 9: Python 3 in Practice (Writing, Running & Debugging)

### Running a Python Script
1. Create a file `check_ports.py`.
2. Optionally add a **shebang** on line 1 (`#!/usr/bin/env python3`) and make it executable (`chmod +x check_ports.py`).
3. Run it with `python3 check_ports.py`.

### Debugging Mindset
When a program misbehaves:
1. **Read the traceback from bottom to top**: The bottom line gives the exact exception type and message; the line above it shows the exact file and line number.
2. **Inspect state**: Print variables with `print(f"DEBUG var={var!r}")` (`!r` shows quotes around strings and reveals hidden spaces or newlines).
3. **Isolate**: Test small functions in the interactive Python REPL (`python3`) before wiring them together.

---

## Step 10: Bash Fundamentals

While Python is ideal for complex logic and data structures, **Bash** is the native glue language of Linux administration.

### Critical Bash Rules for Beginners
1. **Spaces around `=` are forbidden** in variable assignment:
   - Correct: `HOST="web-01"`
   - Broken: `HOST = "web-01"` (Bash tries to run a command named `HOST`!)
2. **Always double-quote variable expansions** (`"$VAR"`):
   - Unquoted `$FILE` breaks if a filename contains spaces (`my report.txt`).
3. **Exit codes (`$?`)**:
   - Every command returns an integer `0` (success) to `255` (failure).
   - `0` means **true/success** in Bash `if` statements!

```bash
#!/usr/bin/env bash
set -euo pipefail   # Exit on error, undefined var, or pipe failure

TARGET_DIR="/var/log"

if [[ -d "$TARGET_DIR" ]]; then
    echo "Directory exists: $TARGET_DIR"
else
    echo "ERROR: Missing $TARGET_DIR" >&2
    exit 1
fi
```

---

## Step 11: Pipes, Redirection & Text Processing

Unix tools follow a powerful philosophy: **write programs that do one thing well and work together via text streams**.

### Standard Streams
- `0` (`stdin`): Standard input (keyboard or piped input)
- `1` (`stdout`): Standard output (normal results)
- `2` (`stderr`): Standard error (error messages)

### Redirection & Pipes
- `cmd > file`: Overwrite `file` with `stdout`.
- `cmd >> file`: Append `stdout` to `file`.
- `cmd 2> err.log`: Redirect `stderr` to `err.log`.
- `cmd1 | cmd2`: Connect `stdout` of `cmd1` directly into `stdin` of `cmd2`.

### Essential Text-Processing Pipeline Tools
| Tool | Purpose | Quick Example |
| :--- | :--- | :--- |
| `grep` | Filter lines matching a pattern | `grep -i "error" /var/log/syslog` |
| `cut` | Extract columns by delimiter | `cut -d: -f1 /etc/passwd` |
| `sort` | Sort lines alphabetically or numerically (`-n`) | `sort -n numbers.txt` |
| `uniq` | Collapse adjacent duplicate lines (`-c` counts) | `sort ips.txt \| uniq -c \| sort -nr` |
| `sed` | Stream editor (find/replace text) | `sed 's/http:/https:/g' urls.txt` |
| `awk` | Field-based pattern scanning & reporting | `awk '{print $1, $9}' access.log` |

> **Next Step**: Deepen your mastery of these tools in [Domain G1: Bash & Text Processing](../subjects/automation/g1-bash-and-text-processing.md).

---

## Step 12: Regular Expressions (Regex)

A **regular expression** is a compact mini-language for describing text patterns—indispensable for log analysis, input validation, and configuration parsing.

### Core Regex Building Blocks
| Token | Meaning | Example | Matches |
| :--- | :--- | :--- | :--- |
| `.` | Any single character (except newline) | `a.c` | `abc`, `a1c`, `a-c` |
| `^` / `$` | Start / End of line | `^ERROR` | Line beginning with `ERROR` |
| `*` | 0 or more of previous | `ab*c` | `ac`, `abc`, `abbc` |
| `+` | 1 or more of previous (extended regex) | `ab+c` | `abc`, `abbc` (not `ac`) |
| `?` | 0 or 1 of previous (optional) | `https?` | `http`, `https` |
| `[0-9]` | Character class (any digit) | `[0-9]+` | `42`, `2026` |
| `\` | Escape literal special char | `192\.168\.1\.1` | Exact IP (not `192x168y1z1`) |

```bash
# Extended regex (-E) in grep: find lines with IPv4-like patterns
grep -E '[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}' /var/log/auth.log
```

```python
import re

line = "Failed password for invalid user admin from 192.168.50.14 port 54322"
match = re.search(r"from (\d+\.\d+\.\d+\.\d+) port (\d+)", line)
if match:
    ip, port = match.group(1), match.group(2)
    print(f"Attacker IP={ip}, Source Port={port}")
```

---

## Step 13: Files, Streams & Process Interaction

Programs interact with the operating system by opening files and spawning child processes.

### Safe File Handling in Python (`with` Statement)
Always use a `with` block so the OS file descriptor is closed automatically—even if an error occurs:

```python
from pathlib import Path

log_path = Path("/var/log/syslog")
if log_path.exists():
    with log_path.open("r", encoding="utf-8", errors="replace") as f:
        for line_num, line in enumerate(f, start=1):
            if "CRITICAL" in line:
                print(f"Line {line_num}: {line.strip()}")
```

### Running External OS Commands Safely (`subprocess`)
In Python, use `subprocess.run()` with a **list of arguments** (never `shell=True` with untrusted input, which causes command injection):

```python
import subprocess

result = subprocess.run(
    ["uname", "-a"],
    capture_output=True,
    text=True,
    check=False,
)
print("Exit code:", result.returncode)
print("Output:", result.stdout.strip())
```

---

## Step 14: Capstone Mini-Project & Readiness Check

### Mini-Project: Log Summary Analyzer
Write a Python 3 script `log_summary.py` that:
1. Reads a sample web/auth log file line by line.
2. Uses a regular expression to extract IPv4 addresses.
3. Counts occurrences of each IP using a `dict`.
4. Prints the top 5 most frequent IPs sorted from highest to lowest count.
5. Handles `FileNotFoundError` cleanly with a non-zero exit code (`sys.exit(1)`).

### Stage 3 Exit Checklist
Before moving to Stage 4 or Domain A3/G1, confirm you can:
- [ ] Draw a flowchart and write pseudocode for a multi-branch decision problem.
- [ ] Explain the difference between `int`, `str`, `bool`, `list`, `dict`, and `set`.
- [ ] Write a Python 3 script using functions, loops, `try/except`, and `with open(...)`.
- [ ] Write a Bash script using `set -euo pipefail`, quoted variables, `if`, and exit codes.
- [ ] Chain `grep | awk | sort | uniq -c` to summarize structured log files.

---

## Where to Go Next
- **Systems Programming & Memory**: [Domain A3: C, Compilation & ELF](../subjects/computer-science/a3-c-and-elf.md)
- **Production Shell & Automation**: [Domain G1: Bash & Text Processing](../subjects/automation/g1-bash-and-text-processing.md)
- **Next Foundation Stage**: [Stage 4: Networking Foundations](stage-04-networking-foundations.md)
