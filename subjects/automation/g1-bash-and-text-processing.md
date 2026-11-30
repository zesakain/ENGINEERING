---
title: "G1: Bash Scripting and Text Processing"
domain: "Domain G — Automation and Infrastructure as Code"
module_id: "G1"
status: "Complete"
prerequisites:
  - "Linux Process & Filesystem Fundamentals"
  - "POSIX Core Utilities & Permissions"
---

# G1: Bash Scripting and Text Processing

## 1. Introduction and Problem Definition

### What It Is
**Bash** (the *Bourne-Again SHell*) is a POSIX-compliant command language interpreter and scripting environment, paired with the Unix text-processing toolchain (`grep`, `sed`, `awk`, `find`, `xargs`, and modern structured-data processors like `jq`). Together, they form the universal control plane for automating operating system administration, build pipelines, log analysis, and glue logic across Linux and Unix-like systems.

### What Problem It Solves
Operating systems expose thousands of discrete, single-purpose utilities (`ip`, `systemctl`, `df`, `curl`, `openssl`) and unstructured or semi-structured text streams (`/proc`, `/var/log`, JSON APIs, CSV/TSV exports). Without a programmable shell and stream-processing pipeline:
- Administrative tasks require repetitive, error-prone manual interaction.
- Output from one tool cannot be filtered, transformed, and fed into another without writing compiled C/Go/Python programs for trivial glue tasks.
- Bootstrapping environments where higher-level runtimes (Python, Ansible, Go) are absent—such as initramfs, rescue shells, container entrypoints, and cloud-init user-data—would be impossible.

### Why That Problem Exists
The Unix philosophy ("write programs that do one thing and do it well; write programs to work together; write programs to handle text streams, because that is a universal interface") deliberately decouples tools. The shell is the *orchestrator* that connects these independent processes via file descriptors, pipes, signals, and exit codes.

### Alternatives and Engineering Trade-offs: Bash vs. Python vs. Ansible

Choosing the right automation tool is an architectural decision, not a matter of personal preference:

| Tool / Runtime | Strengths | Weaknesses | Best Use Case |
| :--- | :--- | :--- | :--- |
| **POSIX `sh` (`dash`)** | Minimal footprint, fast startup, universal across init/containers | No arrays, no `[[ ]]`, no process substitution, no `pipefail` | Boot scripts, `/bin/sh` portable scripts, minimal containers |
| **GNU `bash`** | Rich builtins, arrays, associative arrays, `[[ ]]`, `pipefail`, ubiquitous | Quoting pitfalls, slow for tight CPU loops, weak data structures | System administration, CI glue, wrappers, text-pipeline orchestration |
| **Python** | Strong typing/data structures, rich stdlib, exceptions, maintainable | Requires runtime, more verbose for simple process pipelines | Complex business logic, APIs, >150-line automation, YAML/JSON heavy tasks |
| **Ansible** | Idempotent desired-state convergence, inventory, SSH orchestration, Vault | Slower startup per task, requires Python on targets | Multi-host configuration management, repeatable OS/service provisioning |
| **Go / Rust** | Compiled single binary, high performance, concurrency, memory safety | Compile step required, overkill for ad-hoc OS glue | Production daemons, CLI tools, high-throughput text/log parsers |

**Decision Heuristic (When to Switch Away from Bash)**:
- **Bash → Python**: Switch as soon as your script needs nested data structures (JSON/YAML trees), HTTP API pagination/retries, floating-point math, or exceeds ~150 lines of non-trivial branching. In Bash, every string manipulation or arithmetic loop risks word-splitting bugs or `fork()` storms.
- **Bash → Ansible**: Switch as soon as you are configuring *remote* machines or mutating OS state repeatedly (`apt install`, editing `/etc/` files, restarting `systemd` units). A Bash script that runs `echo "line" >> /etc/foo.conf` is **imperative and non-idempotent** (running it twice corrupts the file); Ansible's `lineinfile` / `template` is **declarative and convergent**.
- **Bash remains king** for: container `ENTRYPOINT` wrappers, `systemd` `ExecStartPre` hooks, CI/CD step glue, and streaming Unix pipelines (`find | xargs | jq`).

---

## 2. History and Terminology

### Evolution
1. **Thompson Shell (1971)**: First Unix shell (`sh`) in V1 Unix; introduced `<`, `>`, and `|` redirection syntax.
2. **Bourne Shell (1977–1979)**: Written by Stephen Bourne at Bell Labs for V7 Unix; introduced control flow (`if`/`fi`, `case`/`esac`, `for`, `while`), command substitution, and environment variables.
3. **KornShell (`ksh`, 1983)**: David Korn added job control, arrays, `[[ ... ]]`, and arithmetic evaluation `(( ... ))`.
4. **POSIX.2 / POSIX.1-2001+**: Standardized the Shell Command Language (`sh`), `grep`, `sed`, and `awk` behavior across Unix vendors.
5. **GNU Bash (1989)**: Written by Brian Fox for the GNU Project (later maintained by Chet Ramey) as a free-software replacement for the Bourne shell, incorporating features from `ksh` and `csh`.

### Key Design Decisions
- **Everything is a string (by default)**: Variables hold byte strings; integer arithmetic or array indexing requires explicit syntactic context (`$(( ))`, `declare -a`).
- **Word splitting and pathname expansion (globbing)**: Unquoted expansions undergo `IFS` splitting and filename globbing—a historical interactive convenience that is the #1 source of scripting bugs.
- **Process-centric execution**: External commands spawn child processes via `fork()` + `execve()`, communicating via exit status (8-bit unsigned integer) and byte streams (FDs 0, 1, 2).

### Shell Mechanics and Execution Primitives
Understanding shell automation requires mastering how bash manipulates processes, memory, and streams at the OS boundary:
- **Builtin vs. External Command**: Commands like `cd`, `echo`, `printf`, `read`, `export`, `trap`, and `set` execute directly within the shell's memory without calling `fork()` or `execve()`. Running an external binary requires creating a child process and replacing its address space.
- **Subshell Execution**: Created explicitly via `(...)`, implicitly in pipelines (`cmd1 | cmd2`), or during command substitution (`$(...)`). A subshell inherits a copy of the parent's environment, but any variable modifications, directory changes, or file descriptor manipulations inside the subshell vanish upon its termination.
- **Exit Status Protocol**: Every completed process returns an 8-bit integer (`0`–`255`) via `exit(status)` collected by `waitpid()`. In Unix shell convention, `0` represents success, while any non-zero value indicates an error condition.
- **Kernel Signals**: Asynchronous OS notifications delivered to processes (`SIGINT`, `SIGTERM`, `SIGHUP`, `SIGPIPE`, `SIGCHLD`). Robust scripts use `trap` handlers to catch these signals and clean up temporary files or lockfiles safely.
- **Regular Expression Engines (`BRE` / `ERE` / `PCRE`)**: Text filters rely on distinct matching engines. Basic Regular Expressions (POSIX standard) treat meta-characters literally unless escaped; Extended Regular Expressions enable `+`, `?`, and `|` natively; Perl-Compatible Regular Expressions (`libpcre2` used by `grep -P`) provide lookahead assertions and non-greedy matching.
- **Internal Field Separator (`IFS`)**: A shell variable (defaulting to space, tab, and newline: `$' \t\n'`) that dictates how unquoted parameter expansions and the `read` builtin split byte streams into discrete words.
- **File Descriptors (`FD`)**: Integer handles managed by the kernel per process table (`0` for `stdin`, `1` for `stdout`, `2` for `stderr`). Shell redirection alters these descriptors via `dup2()` before executing target commands.

---

## 3. Fundamentals

### 3.1 Bash Execution Model and Expansion Order

- **Problem**: Engineers often assume Bash evaluates a line left-to-right like Python or C—so `echo {1..$n}` or `files="a b.txt"; rm $files` surprises them by failing or deleting the wrong files.
- **Mental Model**: Bash is a **multi-pass macro preprocessor** first and a command runner second. Before any binary is executed via `execve()`, Bash transforms your raw text through a fixed 12-stage pipeline, turning one string into an `argv[]` array of discrete argument tokens.
- **Mechanism (Strict 12-Stage Sequence)**:
  1. **Tokenization & Quoting Recognition**: Splits input into words and operators (`|`, `&&`, `;`, `>`), tracking quote boundaries.
  2. **Alias Expansion** (interactive shells by default; disabled in scripts unless `shopt -s expand_aliases`).
  3. **Brace Expansion**: `{a,b,c}` or `{1..5}` (Bash extension—happens *before* parameter expansion).
  4. **Tilde Expansion**: `~`, `~user`.
  5. **Parameter and Variable Expansion**: `$var`, `${var:-default}`, `${#var}`, `${var//pat/rep}`.
  6. **Command Substitution**: `$(command)` (preferred, nestable) or `` `command` `` (legacy).
  7. **Arithmetic Expansion**: `$(( expression ))`.
  8. **Process Substitution**: `<(command)` and `>(command)` (Bash extension using `/dev/fd/N` or FIFOs).
  9. **Word Splitting**: Scans results of steps 5–7 (that were **not** inside double quotes) and splits on `$IFS`.
  10. **Pathname Expansion (Globbing)**: Expands unquoted `*`, `?`, `[...]` against the filesystem.
  11. **Quote Removal**: Strips unescaped `'`, `"`, and `\` from the final arguments.
  12. **Redirection & Execution**: Sets up FDs (`>`, `<`, `2>&1`, `<<EOF`), then resolves command type: Function → Builtin → `$PATH` binary (`execve`).

- **Minimal Example & Deconstruction**:
  ```bash
  n=3
  echo {1..$n}          # Output: {1..3}   (NOT 1 2 3!)
  file="my report.txt"
  ls $file              # Fails: ls tries to open 'my' and 'report.txt'
  ls "$file"            # Succeeds: 1 argument "my report.txt"
  ```
  - Why `{1..$n}` fails: Stage 3 (Brace Expansion) runs *before* Stage 5 (Variable Expansion). At Stage 3, `$n` is still literal `$n`, not an integer, so brace expansion does nothing.
  - Why `ls $file` fails: Stage 5 substitutes `my report.txt`; because `$file` is unquoted, Stage 9 (Word Splitting) splits on space (`$IFS`), turning one variable into two `argv` elements (`argv[1]="my"`, `argv[2]="report.txt"`).
- **Failure Mode (Globbing Injection)**: If `pattern="*.log"` is unquoted in `echo $pattern`, Stage 5 produces `*.log` and Stage 10 (Globbing) expands it against the current directory's filenames! Always double-quote variable expansions (`"$pattern"`).

### 3.2 Quoting Rules

| Syntax | Meaning |
| :--- | :--- |
| `'literal'` (Single quotes) | Preserves literal value of **every** character; cannot contain a single quote even if escaped. |
| `"$var"` (Double quotes) | Prevents word splitting and globbing; **allows** `$var`, `$(cmd)`, `$(( ))`, and `\` escapes (`\"`, `\\`, `\$`). |
| `$'...\n...'` (ANSI-C quoting) | Interprets backslash escapes (`\n`, `\t`, `\x1b`, `\0`, `\'`). |
| `\` (Backslash) | Escapes the single following character (outside single quotes). |

- **Mental Model**: Think of quotes as **shields** that disable specific stages of the 12-stage pipeline. Single quotes (`'...'`) disable *all* expansions (Stages 3–10). Double quotes (`"..."`) disable Brace Expansion (3), Tilde (4), Word Splitting (9), and Globbing (10), while still allowing Parameter (5), Command (6), and Arithmetic (7) expansion.

### 3.3 Regular Expressions: BRE vs. ERE vs. PCRE

- **Problem**: Writing `grep '(err|warn)+'` returns zero matches even when lines contain `err`, because `grep` defaults to **BRE** where `(`, `|`, and `+` are literal characters, not metacharacters.
- **Mental Model**: A regex engine is a state machine matching patterns in text. Different Unix tools historically implemented different dialects of metacharacters—what changes between BRE, ERE, and PCRE is **which characters require a backslash `\` to become special**.

| Feature | BRE (`grep`, `sed` default) | ERE (`grep -E`, `sed -E`, `awk`) | PCRE (`grep -P`, Perl, Python `re`) |
| :--- | :--- | :--- | :--- |
| **Grouping** | `\(abc\)` | `(abc)` | `(abc)` / non-capturing `(?:abc)` |
| **Alternation** | `\|` (GNU extension; not POSIX BRE) | `a|b` | `a|b` |
| **Quantifiers** | `\+`, `\?`, `\{m,n\}` | `+`, `?`, `{m,n}` | `+`, `?`, `{m,n}`, lazy `+?`, `*?` |
| **Character classes** | `[[:digit:]]`, `[[:alpha:]]` | `[[:digit:]]`, `[[:alpha:]]` | `\d`, `\w`, `\s`, `[[:digit:]]` |
| **Lookarounds** | Not supported | Not supported | `(?=...)`, `(?!...)`, `(?<=...)` |
| **Engine type** | NFA / DFA hybrid (GNU grep uses Boyer-Moore + DFA) | DFA / NFA | Backtracking NFA (vulnerable to ReDoS if untrusted) |

- **Minimal Example (Matching `ERROR` or `WARN` followed by 1+ digits)**:
  - BRE (`grep`): `grep '\(ERROR\|WARN\) [0-9]\+' app.log`
  - ERE (`grep -E`): `grep -E '(ERROR|WARN) [0-9]+' app.log`
  - PCRE (`grep -P`): `grep -P '(?:ERROR|WARN) \d+' app.log`
- **Failure Mode**: Running `grep -P` on Alpine Linux (`busybox grep`) or macOS fails because PCRE (`libpcre2`) is a GNU/optional extension, whereas `-E` (ERE) is POSIX-standard.

---

## 4. Architecture

### Shell Process, Pipeline, and File Descriptor Topology

```mermaid
flowchart LR
    subgraph Parent["Parent Bash Process (PID 1000)"]
        P_FD0["FD 0: /dev/pts/0"]
        P_FD1["FD 1: /dev/pts/0"]
        P_FD2["FD 2: /dev/pts/0"]
    end

    subgraph Pipe["Kernel Pipe Buffer (64 KiB default)"]
        R_END["Read End"]
        W_END["Write End"]
    end

    subgraph Sub1["Subshell 1: grep -E 'ERROR' /var/log/syslog (PID 1001)"]
        S1_FD0["FD 0: /var/log/syslog"]
        S1_FD1["FD 1 -> Pipe Write"]
        S1_FD2["FD 2 -> /dev/pts/0"]
    end

    subgraph Sub2["Subshell 2: jq -r '.msg' (PID 1002)"]
        S2_FD0["FD 0 <- Pipe Read"]
        S2_FD1["FD 1 -> out.txt (O_WRONLY|O_CREAT|O_TRUNC)"]
        S2_FD2["FD 2 -> /dev/pts/0"]
    end

    Parent -->|fork + pipe2| Sub1
    Parent -->|fork| Sub2
    S1_FD1 --> W_END
    W_END --> R_END
    R_END --> S2_FD0
```

### Key Architectural Boundaries
- **Interactive vs. Non-Interactive**: Interactive shells read from a TTY, enable job control (`set -m`), read `~/.bashrc`, and ignore `SIGTERM`/`SIGQUIT`. Non-interactive scripts disable job control, do not source `~/.bashrc`, and terminate on unhandled signals.
- **Control Flow vs. Data Flow**: Control flow is driven by exit codes (`$?`) and signals; data flow is driven by byte streams across file descriptors (`0`, `1`, `2`, and custom FDs `3`–`9`).
- **Subshell Isolation**: Every stage of a pipeline (`cmd1 | cmd2`) runs in a separate subshell (unless `shopt -s lastpipe` is set in non-interactive Bash). Consequently, `echo foo | read bar` sets `bar` in a dying subshell, leaving `bar` unset in the parent.

---

## 5. Internal Mechanisms

### 5.1 Process Lifecycle (`fork`, `execve`, `waitpid`)
1. When Bash executes an external binary (e.g., `/usr/bin/awk`), it calls `fork()` (or `clone()` on Linux) to duplicate its own address space using Copy-on-Write (CoW) pages.
2. In the child process, Bash applies redirections using `dup2()` (e.g., `dup2(pipe_write_fd, STDOUT_FILENO)`) and closes unused pipe descriptors.
3. The child calls `execve("/usr/bin/awk", argv, envp)`, replacing its memory image with the ELF binary.
4. The parent calls `waitpid()` to reap the child and extract its exit status (`WIFEXITED` → `WEXITSTATUS`, or `WIFSIGNALED` → `128 + WTERMSIG`).

### 5.2 Signal Handling and `trap`
- If a child is killed by `SIGTERM` (signal 15), Bash reports its exit status as `128 + 15 = 143`. If killed by `SIGKILL` (9), `128 + 9 = 137`.
- `trap 'cleanup' EXIT INT TERM` registers a handler in Bash's signal table.
  - **`EXIT`** (pseudo-signal 0): Runs whenever the shell exits normally or via `exit` (and on `set -e` failure).
  - **`ERR`** (pseudo-signal): Runs when a command exits non-zero (unless guarded by `if`, `while`, `||`, `&&`). Inherited by functions/subshells only when `set -E` (`errtrace`) is enabled.
  - **`RETURN`** (pseudo-signal): Runs when a function or sourced script returns (requires `set -T` / `functrace` for inheritance).
- **Critical kernel detail**: If Bash is waiting on a foreground external process (`sleep 60`), a trapped signal (`SIGTERM`) is **queued** until the foreground process exits! To make traps responsive during long waits, run the child in the background and `wait "$pid"` (since `wait` is interruptible by trapped signals).

### 5.3 Strict Mode: `set -euo pipefail` Internals
- **`set -e` (`errexit`)**: Aborts the script if a simple command exits non-zero, **except** when the command is part of an `if`/`elif`/`while`/`until` condition, part of an `&&`/`||` list (except the last command), negated with `!`, or inside a subshell whose exit status is tested. **Gotcha**: `local x=$(false)` returns `0` because `local` itself succeeds! Always separate declaration and assignment: `local x; x=$(false)`.
- **`set -u` (`nounset`)**: Treats expansion of unset variables/parameters as an error (exit status 1). Use `${VAR:-}` for optional variables. (In older Bash <4.4, empty arrays `"${arr[@]}"` triggered `nounset`; fixed in Bash 4.4+.)
- **`set -o pipefail`**: Changes a pipeline's exit status from the *last* command's status to the status of the *rightmost* command that exited non-zero (or `0` if all succeeded). **Gotcha**: `grep -q` or `head -n 1` closes the read end of a pipe early, causing the upstream writer (e.g., `yes` or `cat bigfile`) to receive `SIGPIPE` (exit 141), which `pipefail` treats as a failure!

### 5.4 Streams, `sed`, `awk`, and `jq` Execution Models
- **`grep`**: Scans input line-by-line (or NUL-delimited with `-z`), compiles regexes to DFA/NFA, and uses Boyer-Moore-Horspool fast-path substring skipping.
- **`sed`**: Stream editor operating on two buffers—**Pattern Space** (current line) and **Hold Space** (scratch buffer)—executing a cycle of read → execute script → print (unless `-n`) → clear pattern space.
- **`awk`**: Pattern-action language (`pattern { action }`). Reads records (`RS`, default `\n`), splits each record into fields (`$1..$NF`) using `FS` (default whitespace), executes `BEGIN { }` once before input, pattern-action blocks per record, and `END { }` after EOF.
- **`jq`**: Compiles filter expressions into bytecode executed by a stack-based VM over parsed JSON values (or streaming tokens with `--stream`), producing zero or more output values per input value.

---

## 6. Dependencies

| Dependency | Component / Package | Why Required |
| :--- | :--- | :--- |
| **Linux Kernel** | `fork`/`clone`, `execve`, `pipe2`, `dup2`, `wait4`, `rt_sigaction`, `/proc/self/fd` | Process creation, IPC pipes, FD redirection, signal delivery, and `/dev/fd` process substitution. |
| **GNU C Library (`glibc`)** | `libc.so.6`, `libdl`, `libtinfo`/`ncurses` (readline) | Syscall wrappers, locale (`LC_ALL`/`LANG` affecting regexes & sorting), interactive line editing. |
| **GNU Coreutils & Findutils** | `coreutils`, `findutils` (`find`, `xargs`) | File manipulation, `printf`, `env`, `mktemp`, `sort`, `cut`, `tr`, `find`, `xargs`. |
| **Text & JSON Processors** | `grep`, `sed`, `gawk`, `jq` | Pattern matching, stream editing, columnar/report processing, JSON parsing. |
| **Filesystem `/tmp` & `/dev/fd`** | `tmpfs` or writable `/tmp`, `procfs` | Here-documents (`<<EOF` in older Bash <5.1 used `/tmp/sh-thd.*` before switching to pipes for small heredocs) and `<(cmd)`. |

---

## 7. Command-Line Interface (13-Dimension Reference + 10-Part Pedagogy)

### 7.1 `bash`

#### 13-Dimension Quick Reference
| Dimension | Analysis |
| :--- | :--- |
| **1. Binary identity** | `/usr/bin/bash` (symlinked from `/bin/bash`); package `bash` (Debian/Ubuntu and RHEL-family). |
| **2. Purpose & problem solved** | Interactive command interpreter and programmable script executor orchestrating OS processes and pipelines. |
| **3. Syntax grammar** | `bash [GNU long options] [options] [command_string \| script_file [args...]]` |
| **4. Options & modifiers** | `-c "cmd"` (execute string), `-e` (`errexit`), `-u` (`nounset`), `-o pipefail`, `-x` (`xtrace` debug trace), `-n` (`noexec` syntax check only), `-l` (login shell), `-i` (interactive). |
| **5. Input** | Script file, `-c` string, or `stdin`; environment variables (`PATH`, `IFS`, `BASH_ENV`, `PS4`). |
| **6. Output** | `stdout` from executed commands; `stderr` for shell diagnostics and `xtrace` (`+ cmd` prefixed by `$PS4`). |
| **7. Side effects** | Spawns child processes, mutates filesystem via redirections/commands, modifies environment/working directory in current process. |
| **8. Permissions** | Executes as invoking UID/GID; setuid bits on `#!` scripts are ignored by the Linux kernel for security. |
| **9. Exit status** | Exit status of the last command executed; `126` (permission denied / not executable), `127` (command not found), `128+N` (killed by signal `N`), `2` (syntax/usage error). |
| **10. Verification** | `bash -n script.sh` (syntax check), `shellcheck script.sh` (static analysis), `PS4='+ ${BASH_SOURCE}:${LINENO}: ' bash -x script.sh`. |
| **11. Error diagnosis** | `syntax error near unexpected token` (unclosed quote or missing `fi`/`done`); `unbound variable` (`set -u` hit unset var); `bad interpreter: No such file or directory` (CRLF `\r\n` line endings in shebang). |
| **12. Discovery** | `man bash`, `help <builtin>` (e.g., `help set`, `help test`), `type -a <cmd>`, `apropos shell`. |
| **13. Distribution notes** | Debian/Ubuntu: `/bin/sh` is **`dash`** (strict POSIX, faster, no `[[ ]]` or arrays). RHEL/Rocky/Alma: `/bin/sh` is a symlink to **`bash`** (running in POSIX mode when invoked as `sh`). |

#### 10-Part Command Pedagogy: `bash`
- **A. Problem & Motivation**: Running a script via `./deploy.sh` hides intermediate failures (a failed `cd` or unset variable causes `rm -rf` to wipe the wrong directory) and gives no visibility into what expanded arguments were passed to commands during an incident.
- **B. Command Identity**: `/usr/bin/bash` (GNU Bourne-Again SHell, package `bash`), POSIX-superset command interpreter.
- **C. Syntax Grammar**: `bash [options] [-c command_string | script_file [arg1 ...]]`
- **D. Token-by-Token Explanation**:
  ```bash
  PS4='+ [${LINENO}] ' bash -Eeuo pipefail -x ./deploy.sh prod
  ```
  - `PS4='+ [${LINENO}] '` — Sets the `xtrace` prompt prefix environment variable for this single invocation (showing the line number before each traced command).
  - `bash` — Invokes the GNU Bash binary via `$PATH`.
  - `-E` (`errtrace`) — Propagates `ERR` traps into functions and subshells.
  - `-e` (`errexit`) — Exits immediately if an unguarded command returns non-zero.
  - `-u` (`nounset`) — Aborts with exit `1` if an unset variable is expanded.
  - `-o pipefail` — Sets pipeline exit status to the rightmost failing stage instead of the last stage.
  - `-x` (`xtrace`) — Prints every expanded command to `stderr` before executing it.
  - `./deploy.sh` — Script file read by Bash (`$0`).
  - `prod` — Positional argument passed to the script as `$1`.
- **E. Engineering Decision Analysis**: Invoking `bash -x` from the CLI avoids temporarily editing the script (and accidentally committing `set -x` to Git, which could leak secrets in CI logs). Using `bash -n` instead of `-x` parses the AST without executing side effects.
- **F. Input/Output Semantics**: Reads script bytes from `./deploy.sh`; writes traced commands prefixed by `$PS4` to `stderr` (FD 2) so `stdout` (FD 1) data pipelines remain uncorrupted.
- **G. Reproducible Execution & Observation**:
  ```bash
  printf '#!/usr/bin/env bash\nname="world"\necho "hello $name"\n' > /tmp/hi.sh
  PS4='+ [${LINENO}] ' bash -euo pipefail -x /tmp/hi.sh
  # stderr: + [2] name=world
  # stderr: + [3] echo 'hello world'
  # stdout: hello world
  ```
- **H. Variations & Counterexamples**:
  - *Variation*: `bash -n /tmp/hi.sh` → parses syntax only, prints nothing, exits `0`.
  - *Counterexample*: `sh /tmp/hi.sh` on Debian/Ubuntu invokes `dash`, which fails with `Illegal option -o pipefail` because `pipefail` is not in POSIX `sh` (until POSIX.1-2024).
- **I. Verification & Troubleshooting**: If `bash -x` prints nothing, check if the script was invoked via `sh` or if `exec 2>/dev/null` redirected `stderr`. Always run `shellcheck` alongside `bash -n`.
- **J. Discovery & Transfer**: `man bash` (section `SHELL BUILTIN COMMANDS` → `set`), `help set`. The `-e`/`-u`/`-x` flags transfer identically to POSIX `sh`, `dash`, and `zsh`.

### 7.2 `sed` (GNU `sed`)

#### 13-Dimension Quick Reference
| Dimension | Analysis |
| :--- | :--- |
| **1. Binary identity** | `/usr/bin/sed`; package `sed` (both Debian/Ubuntu and RHEL-family). |
| **2. Purpose & problem solved** | Non-interactive stream editor for filtering and transforming text line-by-line without loading entire files into memory. |
| **3. Syntax grammar** | `sed [OPTION]... {script-only-if-no-other-script} [input-file]...` |
| **4. Options & modifiers** | `-n` (suppress automatic pattern-space printing), `-E` / `-r` (use ERE instead of BRE), `-e 'script'` (add script), `-f file` (script from file), `-i[SUFFIX]` (in-place edit via temp file + atomic `rename()`), `-z` (NUL-separated lines). |
| **5. Input** | `stdin` or listed `input-file`s; `sed` editing commands (`s/re/rep/flags`, `d`, `p`, `a`, `i`, `c`, address ranges `1,10`, `/start/,/end/`). |
| **6. Output** | Transformed stream to `stdout` (or replaces target file when `-i` is used); errors to `stderr`. |
| **7. Side effects** | None in stream mode; `-i` creates a temporary file in the target directory and atomically renames it over the original (changes inode; breaks hardlinks unless `--follow-symlinks` / `--in-place` behavior is considered). |
| **8. Permissions** | Read permission on input files; write + directory write/execute permission on parent directory when using `-i`. |
| **9. Exit status** | `0` on success; `1` invalid command/syntax; `2` input file missing/unreadable; `4` I/O error. |
| **10. Verification** | Run without `-i` first and pipe to `diff -u original -` to preview exact line changes. |
| **11. Error diagnosis** | `unterminated 's' command` (unescaped delimiter `/` inside replacement—use alternate delimiter like `s|old|new|g`); `invalid reference \1` (missing capture group). |
| **12. Discovery** | `man sed`, `info sed`, `sed --help`. |
| **13. Distribution notes** | Linux uses GNU `sed` (`-i` takes no mandatory space: `-i.bak`). macOS/BSD `sed` requires `-i ''` and uses `-E` (not `-r`). |

#### 10-Part Command Pedagogy: `sed`
- **A. Problem & Motivation**: Extracting and reformatting matching lines from a multi-gigabyte log file using a text editor or Python DOM parser wastes gigabytes of RAM; `sed` transforms streams in O(1) memory per line.
- **B. Command Identity**: `/usr/bin/sed` (GNU Stream Editor, package `sed`).
- **C. Syntax Grammar**: `sed [-n] [-E] [-i[SUFFIX]] 'editing_script' [file...]`
- **D. Token-by-Token Explanation**:
  ```bash
  sed -nE 's|^([0-9]{4}-[0-9]{2}-[0-9]{2}) ERROR (.*)$|\1: \2|p' /var/log/app.log
  ```
  - `sed` — Invokes GNU `sed`.
  - `-n` — Suppresses `sed`'s default behavior of printing every line at the end of the cycle.
  - `-E` — Enables Extended Regular Expressions (so `(...)` and `{4}` work without backslashes).
  - `'...'` — Single quotes protect `\1`, `\2`, and `|` from Bash expansion.
  - `s|...|...|p` — Substitute command using `|` as delimiter (safer than `/` when paths/URLs appear).
  - `^([0-9]{4}-[0-9]{2}-[0-9]{2}) ERROR (.*)$` — Capture group 1 (`\1`) matches `YYYY-MM-DD`, literal ` ERROR `, capture group 2 (`\2`) matches the rest of the line.
  - `\1: \2` — Replacement string reconstructing `DATE: MESSAGE`.
  - `p` — Flag on `s`: print the pattern space **only** if the substitution matched.
  - `/var/log/app.log` — Input file streamed line-by-line.
- **E. Engineering Decision Analysis**: Combining `-n` with `s/.../.../p` replaces a `grep ... | sed ...` two-process pipeline with a single process. Using `|` instead of `/` avoids "leaning toothpick syndrome" (`\/`).
- **F. Input/Output Semantics**: Reads `/var/log/app.log` sequentially; outputs only matched & transformed lines to `stdout`; original file is untouched.
- **G. Reproducible Execution & Observation**:
  ```bash
  printf '2026-11-29 INFO ok\n2026-11-29 ERROR disk full\n' | \
    sed -nE 's|^([0-9]{4}-[0-9]{2}-[0-9]{2}) ERROR (.*)$|\1: \2|p'
  # Output: 2026-11-29: disk full
  ```
- **H. Variations & Counterexamples**:
  - *Variation*: `sed -i.bak 's/Listen 80/Listen 8080/' ports.conf` edits in-place while saving `ports.conf.bak`.
  - *Counterexample*: Forgetting `-n` prints *both* the unmatched `INFO` lines and the matched `ERROR` lines (twice!).
- **I. Verification & Troubleshooting**: Before running `sed -i` on `/etc/`, run `sed ... file | diff -u file -` to inspect exact unified diffs.
- **J. Discovery & Transfer**: `man sed`, `info sed`. `-n` and `-E` are portable across GNU and BSD/macOS `sed`.

### 7.3 `awk` (`gawk` / `mawk`)

#### 13-Dimension Quick Reference
| Dimension | Analysis |
| :--- | :--- |
| **1. Binary identity** | `/usr/bin/awk` (managed via `update-alternatives` on Debian/Ubuntu, symlink to `gawk` on RHEL); packages `gawk` or `mawk`. |
| **2. Purpose & problem solved** | Pattern-scanning and data-extraction language for structured text (columns, logs, reports, arithmetic aggregation). |
| **3. Syntax grammar** | `awk [options] 'program' [var=value] [file...]` or `awk [options] -f progfile [file...]` |
| **4. Options & modifiers** | `-F fs` (field separator, e.g., `-F:` or `-F','`), `-v var=val` (assign AWK variable before `BEGIN`), `-f file` (read program from file), `--lint` (`gawk` portability/bug warnings). |
| **5. Input** | `stdin` or file arguments; `ENVIRON` array exposes environment variables. |
| **6. Output** | `print` / `printf` to `stdout`; `> "/dev/stderr"` or `| "cat >&2"` for `stderr`. |
| **7. Side effects** | Pure stream filter unless AWK `print > "file"` or `system()` is invoked. |
| **8. Permissions** | Read access to input files; write access if redirecting inside AWK. |
| **9. Exit status** | `0` normal; `1` fatal syntax/runtime error; or explicit integer passed to `exit N`. |
| **10. Verification** | Test with `head -n 20 file | awk ...` or `gawk --lint`. |
| **11. Error diagnosis** | `syntax error` (often missing `{}` or unquoted string treated as unset variable); unexpected empty `$2` (default `FS` collapses whitespace, whereas `-F' '` splits on single spaces). |
| **12. Discovery** | `man awk`, `man gawk`, `info gawk`, `awk --help`. |
| **13. Distribution notes** | Debian/Ubuntu default `/usr/bin/awk` is **`mawk`** (very fast, but lacks `gawk` extensions like `asort()`, `strftime()`, `gensub()`, two-way `|&` coprocesses). RHEL-family ships **`gawk`** by default. |

#### 10-Part Command Pedagogy: `awk`
- **A. Problem & Motivation**: `cut` cannot split on variable whitespace or aggregate/sum columns, and Bash `while read` loops fork thousands of subshells for arithmetic. `awk` performs field splitting, filtering, and hash-table aggregation in a single fast process.
- **B. Command Identity**: `/usr/bin/awk` (symlinked to `mawk` or `gawk`).
- **C. Syntax Grammar**: `awk [-F fs] [-v var=val] 'BEGIN{...} pattern{action} END{...}' [file...]`
- **D. Token-by-Token Explanation**:
  ```bash
  awk -F',' -v min=500 'NR>1 && $3+0 >= min { sum[$2]+=$3; cnt[$2]++ } END { for (s in sum) printf "%s %.1f\n", s, sum[s]/cnt[s] }' metrics.csv
  ```
  - `-F','` — Sets Field Separator `FS` to `,` so `$1`, `$2`, `$3` map to CSV columns.
  - `-v min=500` — Safely injects shell/CLI parameter `min` into AWK before execution (avoiding fragile quote interpolation).
  - `'...'` — Single quotes protect `$2`, `$3`, and `{}` from Bash.
  - `NR>1 && $3+0 >= min` — Pattern: skip header row (`NR>1`) and coerce `$3` to numeric (`+0`) to compare against `min`.
  - `{ sum[$2]+=$3; cnt[$2]++ }` — Action: accumulate latency and count in associative arrays keyed by service name (`$2`).
  - `END { ... }` — Runs once after EOF, iterating over keys and printing formatted averages via `printf`.
- **E. Engineering Decision Analysis**: Using `-v min=500` is cleaner and safer than splicing `"$min"` into the AWK string. Note that `awk -F','` assumes simple CSV without quoted commas; for RFC 4180 CSV with embedded commas, use Python `csv` or `gawk --csv` (5.3+).
- **F. Input/Output Semantics**: Reads `metrics.csv` record-by-record in O(unique services) memory; outputs `service avg` lines to `stdout`.
- **G. Reproducible Execution & Observation**:
  ```bash
  printf 'ts,svc,ms\n1,auth,600\n2,auth,800\n3,db,120\n' | \
    awk -F',' -v min=500 'NR>1 && $3+0 >= min { sum[$2]+=$3; cnt[$2]++ } END { for (s in sum) printf "%s %.1f\n", s, sum[s]/cnt[s] }'
  # Output: auth 700.0
  ```
- **H. Variations & Counterexamples**:
  - *Variation*: `awk '{print $NF}'` prints the last field of every line regardless of column count.
  - *Counterexample*: `awk '{print $1}'` on a comma-separated file without `-F','` prints the entire line as `$1` because default `FS` is whitespace.
- **I. Verification & Troubleshooting**: Run `gawk --lint -f prog.awk` to catch uninitialized variables or `mawk`/`gawk` portability issues.
- **J. Discovery & Transfer**: `man awk`, `man gawk`. POSIX AWK syntax (`NR`, `NF`, `FS`, `BEGIN`, `END`, associative arrays) is identical across Linux, BSD, and macOS.

### 7.4 `jq`

#### 13-Dimension Quick Reference
| Dimension | Analysis |
| :--- | :--- |
| **1. Binary identity** | `/usr/bin/jq`; package `jq` (Debian/Ubuntu EPEL/AppStream on RHEL-family). |
| **2. Purpose & problem solved** | Lightweight, composable command-line JSON processor for querying, filtering, transforming, and constructing JSON safely. |
| **3. Syntax grammar** | `jq [options] <jq filter> [file...]` |
| **4. Options & modifiers** | `-r` / `--raw-output` (strip JSON quotes on string output), `-c` / `--compact-output` (single-line JSON), `-e` / `--exit-status` (exit non-zero if last output is `false`/`null`), `-n` / `--null-input` (construct JSON from scratch), `-s` / `--slurp` (read entire stream into one array), `--arg k v` (safe string variable binding), `--argjson k v` (JSON value binding), `-S` (sort keys). |
| **5. Input** | JSON stream from `stdin` or files; variables via `--arg`, `--argjson`, `--slurpfile`, `env`. |
| **6. Output** | Formatted/colorized JSON (or raw strings with `-r`) to `stdout`; parse/compile errors to `stderr`. |
| **7. Side effects** | Read-only filter; never modifies files in place (must redirect to temp file and `mv`). |
| **8. Permissions** | Read permission on input JSON files. |
| **9. Exit status** | `0` success; `1` (with `-e`) if last output is `false` or `null`; `2` usage/system error; `3` compile error; `4` no valid result; `5` (with `-e`) parse error. |
| **10. Verification** | `jq empty file.json` validates JSON syntax with zero output and exit `0` on valid JSON. |
| **11. Error diagnosis** | `parse error: Invalid numeric literal` (input is not JSON, e.g., HTML error page from `curl`—always check HTTP status first); `Cannot index array with string "foo"` (applied `.foo` to an array instead of `.[] | .foo`). |
| **12. Discovery** | `man jq`, `jq --help`, `jq -n 'builtins'`. |
| **13. Distribution notes** | `jq` 1.6 is standard on Ubuntu 22.04 / RHEL 9; `jq` 1.7+ (Ubuntu 24.04+) adds `pick`, `abs`, and improved streaming. |

#### 10-Part Command Pedagogy: `jq`
- **A. Problem & Motivation**: Parsing JSON with `grep`/`sed`/`awk` breaks as soon as keys reorder, strings contain escaped quotes/newlines, or pretty-printing changes to compact single-line JSON. `jq` parses the actual JSON grammar.
- **B. Command Identity**: `/usr/bin/jq` (C binary, package `jq`).
- **C. Syntax Grammar**: `jq [options] 'filter_pipeline' [file...]`
- **D. Token-by-Token Explanation**:
  ```bash
  jq -r --arg env "prod" '.services[] | select(.env == $env and .healthy == false) | "\(.name)\t\(.port)"' state.json
  ```
  - `-r` (`--raw-output`) — Prints final string values without surrounding JSON double quotes (`auth\t8080` instead of `"auth\t8080"`).
  - `--arg env "prod"` — Binds shell string `"prod"` to `jq` variable `$env` safely (no string interpolation injection).
  - `.services[]` — Unwraps the `services` array and emits each element into the stream.
  - `|` — Pipes each emitted object to the next filter stage.
  - `select(.env == $env and .healthy == false)` — Keeps only objects matching both predicates.
  - `"\(.name)\t\(.port)"` — String interpolation extracting `.name` and `.port` separated by a tab.
- **E. Engineering Decision Analysis**: Always pass shell variables via `--arg` / `--argjson` rather than `"... $SHELL_VAR ..."`; otherwise a shell variable containing `"` breaks `jq` syntax or injects arbitrary filters.
- **F. Input/Output Semantics**: Reads valid UTF-8 JSON from `state.json`; emits raw tab-separated lines to `stdout`, ready for `while IFS=$'\t' read -r name port`.
- **G. Reproducible Execution & Observation**:
  ```bash
  printf '{"services":[{"name":"api","env":"prod","port":8080,"healthy":false},{"name":"db","env":"dev","port":5432,"healthy":false}]}\n' | \
    jq -r --arg env "prod" '.services[] | select(.env == $env and .healthy == false) | "\(.name)\t\(.port)"'
  # Output: api	8080
  ```
- **H. Variations & Counterexamples**:
  - *Variation*: `jq -e '.ok == true' resp.json >/dev/null` uses `-e` so Bash `if` can test JSON booleans via exit code.
  - *Counterexample*: Omitting `-r` outputs `"api\t8080"` with literal quotes and `\t`, breaking downstream `read` or `curl` URLs.
- **I. Verification & Troubleshooting**: If `jq` fails with `parse error`, pipe the raw input to `head -c 200`—often an API returned an HTML `502 Bad Gateway` page instead of JSON.
- **J. Discovery & Transfer**: `man jq`, `jq -n 'builtins'`. `jq` filter syntax also powers `yq` (YAML processor).

### Supporting Toolchain Quick Reference (`grep`, `find`, `xargs`)
- **`grep -Enr 'pattern' dir/`**: `-E` (ERE), `-n` (line numbers), `-r` (recursive), `-F` (fixed literal strings—no regex overhead), `-q` (quiet, exit 0 on first match), `-Z` (NUL after filename), `-o` (only matching part).
- **`find /path -type f -name '*.log' -mtime +7 -print0`**: Evaluates predicates left-to-right (short-circuiting `-a` AND / `-o` OR). Always prefer `-print0` or `-exec ... +` over newline-delimited output.
- **`xargs -0 -r -n 100 -P 4 cmd`**: `-0` (read NUL-delimited input matching `find -print0`), `-r` / `--no-run-if-empty` (GNU extension: do not run `cmd` if `stdin` is empty), `-P N` (run up to `N` processes in parallel), `-I {}` (replace `{}` per item, implies `-n 1`).

---

## 8. Configuration Language

### 8.1 Bash Quoting & Expansion at Character and Semantic Levels

Bash is not parsed like C or JSON; every punctuation character alters the tokenizer's state machine:

| Construct | Character-Level Mechanics | Semantic Effect & Pitfalls |
| :--- | :--- | :--- |
| **`'...'` (Single Quotes)** | Starts at `'`, consumes **every byte literally** until the next `'`. Backslash `\` has **zero** special meaning inside `'...'`. | Cannot embed a single quote inside single quotes. To write `don't`, close the quote, escape `'`, and reopen: `'don'\''t'`. |
| **`"..."` (Double Quotes)** | Starts at `"`, disables word splitting (`IFS`) and globbing (`*`, `?`). Only 4 characters retain special meaning: `$` (expansion), `` ` `` (legacy cmd sub), `\` (escapes only `$`, `` ` ``, `"`, `\`, newline), and `!` (interactive history). | `"$var"` always produces **exactly one** `argv` token, even if `var` is empty (`""`) or contains spaces/newlines. Use `"${arr[@]}"` to expand an array into N tokens without splitting elements. |
| **`$(...)` (Command Sub)** | Tokenizer scans balanced parentheses (honoring nested quotes/subshells), forks a subshell, captures `stdout` via a pipe, and **strips all trailing `\n` bytes**. | Because trailing newlines are stripped, `x=$(printf 'a\n\n')` becomes `a`. Never store binary data or NUL bytes in Bash variables (C strings are NUL-terminated; Bash strips `\0`). |
| **`[[ ... ]]` (Extended Test)** | `[[` and `]]` are **shell keywords**, not commands. The parser switches into a special conditional grammar *before* word splitting or globbing runs on operands. | `[[ $x == *.log ]]` is safe even if `$x` is empty or has spaces; RHS `*.log` is a glob pattern **unless quoted** (`"$pat"` forces literal match). With `=~`, the regex on the RHS must be **unquoted** (`[[ $s =~ ^[0-9]+$ ]]`), populating `${BASH_REMATCH[0..N]}`. |

### 8.2 Startup File Precedence & Scope
| Invocation Mode | Files Read (in order) |
| :--- | :--- |
| **Interactive Login** (`ssh`, `su -`, `bash -l`) | 1. `/etc/profile` (sources `/etc/profile.d/*.sh`)<br>2. First found of: `~/.bash_profile`, `~/.bash_login`, `~/.profile` |
| **Interactive Non-Login** (GUI terminal, `bash`) | 1. `/etc/bash.bashrc` (Debian/Ubuntu) or `/etc/bashrc` (RHEL)<br>2. `~/.bashrc` |
| **Non-Interactive Script** (`./script.sh`) | None by default; reads `$BASH_ENV` if set |
| **Exit of Login Shell** | `~/.bash_logout`, `/etc/bash.bash_logout` |

### 8.3 `jq` Filter Language Grammar
- **Identity & Pipes**: `.` (identity), `|` (pipe output of left filter as input to right filter).
- **Object/Array Navigation**: `.key`, `.["key"]`, `.key?` (optional, suppresses error if not object), `.[0]`, `.[1:3]`, `.[]` (iterate elements/values).
- **Constructors**: `[ ... ]` (collect stream into array), `{ key: .val, shorthand }`.
- **Builtins**: `select(bool_expr)`, `map(expr)`, `keys`, `length`, `to_entries` / `from_entries`, `has("k")`, `empty`, `@csv`, `@tsv`, `@sh` (shell-safe quoting!).
- **Validation**: `bash -n script.sh` and `shellcheck` validate Bash; `jq -n 'filter'` compiles a `jq` filter without needing input data.

---

## 9. Installation and Implementation

### Manual Inspection & Minimal Setup
On almost all Linux distributions, `bash`, `grep`, `sed`, and `coreutils` are part of the base system (`Essential: yes` on Debian; `@core` on RHEL). To deploy a production-grade scripting and text-processing environment manually:

```bash
# 1. Verify active binaries and versions
command -v bash sed awk grep find xargs jq
bash --version | head -n 1
awk --version | head -n 1
```

#### Distribution Comparison: Debian/Ubuntu vs. RHEL-Family
| Component | Debian / Ubuntu (`apt`) | RHEL / Rocky / Alma (`dnf`) | Notes |
| :--- | :--- | :--- | :--- |
| **Bash** | `bash` (pre-installed) | `bash` (pre-installed) | `/bin/sh` is `dash` (Debian) vs `bash` (RHEL) |
| **AWK** | `mawk` (default) / `gawk` | `gawk` (default) | Install `gawk` on Debian if GNU AWK extensions are needed |
| **jq** | `sudo apt update && sudo apt install -y jq` | `sudo dnf install -y jq` | Included in AppStream on RHEL 8/9+ |
| **ShellCheck** | `sudo apt install -y shellcheck` | `sudo dnf install -y epel-release && sudo dnf install -y ShellCheck` | Static analyzer for `sh`/`bash` |

### Production Bash Script Template
Every production script should enforce strict mode, clean `PATH`, explicit argument validation, and signal-safe cleanup:

```bash
#!/usr/bin/env bash
set -Eeuo pipefail
IFS=$'\n\t'

readonly SCRIPT_NAME="${0##*/}"
TMP_DIR=""

cleanup() {
    local exit_code=$?
    if [[ -n "${TMP_DIR}" && -d "${TMP_DIR}" ]]; then
        rm -rf -- "${TMP_DIR}"
    fi
    exit "${exit_code}"
}
trap cleanup EXIT INT TERM

err() {
    printf '[%s] ERROR: %s\n' "${SCRIPT_NAME}" "$*" >&2
}

main() {
    TMP_DIR="$(mktemp -d)"
    printf 'Working directory: %s\n' "${TMP_DIR}"
}

main "$@"
```

---

## 10. Verification and Validation

1. **Syntax & Static Analysis**:
   - `bash -n script.sh` → Exit `0` with no output confirms valid Bash grammar.
   - `shellcheck -S warning script.sh` → Detects unquoted variables (`SC2086`), useless `cat`, `local` masking exit codes (`SC2155`), and `dash`/`bash` mismatches.
2. **Execution Tracing**:
   - `PS4='+ [${BASH_SOURCE##*/}:${LINENO}:${FUNCNAME[0]:-main}] ' bash -x script.sh` prints every expanded command before execution.
3. **Stream & Pipeline Verification**:
   - Validate JSON before processing: `jq empty payload.json && echo "VALID JSON"`.
   - Test `sed`/`awk` transformations against sample data without `-i` and inspect with `diff -u`.
   - Verify NUL-delimited safety by creating a test file with spaces and newlines (`touch $'bad name\nfile.txt'`) and confirming `find ... -print0 | xargs -0` handles it without splitting.

---

## 11. Troubleshooting

### 10-Step Structured Engineering Diagnostic Method
1. **Reproduce & Isolate**: Run the failing command outside the pipeline or cron environment with minimal input.
2. **Check Exit Code & Signal**: Inspect `$?` (`PIPESTATUS[@]` for pipelines) to distinguish syntax (`2`), missing binary (`127`), permission (`126`), or signal (`128+N`).
3. **Check Shebang & Line Endings**: Run `head -n 1 script.sh | od -c` to catch `\r\n` (CRLF) or wrong interpreter (`/bin/sh` vs `/usr/bin/env bash`).
4. **Verify Execution Context**: Compare interactive shell vs `cron`/`systemd` (`env`, `PATH`, `LANG`/`LC_ALL`, `umask`, working directory).
5. **Trace Expansion**: Run with `bash -x` and custom `PS4` to see *exactly* what arguments were passed after quoting, word splitting, and globbing.
6. **Inspect File Descriptors**: Check whether errors are going to `stdout` vs `stderr`, or if a pipe closed early (`SIGPIPE` / `141`).
7. **Validate Input Format**: Confirm input encoding (UTF-8 vs BOM), delimiters (tabs vs spaces), and JSON validity (`jq empty`).
8. **Isolate Subshell Scope**: Verify variables aren't being set inside a pipeline subshell (`cmd | while read ...` instead of `while read ...; do ...; done < <(cmd)`).
9. **Check Resource Limits & Locking**: Inspect `ulimit -a` (max open FDs, `ARG_MAX` via `getconf ARG_MAX`) and `/tmp` disk space (`df -h /tmp`).
10. **Verify Permissions & MAC**: Check filesystem permissions, `noexec` mount flags (`mount | grep /tmp`), and SELinux/AppArmor denials.

### Common Failure Modes
| Symptom | Root Cause | Fix |
| :--- | :--- | :--- |
| `bash: ./script.sh: /usr/bin/env: bad interpreter: No such file or directory` | Script saved with Windows CRLF (`\r\n`) endings; kernel looks for `bash\r` | Strip CR: `sed -i 's/\r$//' script.sh` or `dos2unix script.sh` |
| `Argument list too long` (`E2BIG`) | Glob `*` or `$(find ...)` exceeded kernel `MAX_ARG_STRLEN` / `ARG_MAX` | Use `find ... -exec cmd {} +` or `find ... -print0 \| xargs -0 cmd` |
| Loop variable is empty after `cat file \| while read -r line` | Right side of `\|` runs in a subshell; assignments are lost on exit | Use redirection: `while IFS= read -r line; do ...; done < file` |
| `set -e` did not abort on `local out=$(failing_cmd)` | `local` is a builtin that returns `0`, masking `$(failing_cmd)`'s exit code | Declare first: `local out; out=$(failing_cmd)` |
| `pipefail` exits `141` on `zcat big.gz \| grep -q pattern` | `grep -q` exits immediately on match, closing pipe; `zcat` dies with `SIGPIPE` (141) | Disable `pipefail` for that block or avoid `grep -q` when upstream writes large streams |

---

## 12. Security

- **Command Injection via Unquoted Variables & `eval`**:
  - **Never** pass untrusted input to `eval`, `bash -c "$input"`, or unquoted `ssh host "$cmd"`.
  - Use arrays for dynamic command arguments: `args=(-n "$user_file"); grep "${args[@]}"`.
  - When generating shell commands from `jq`, use `@sh`: `jq -r '@sh "echo \(.msg)"'`.
- **Argument Injection (`--` End-of-Options)**:
  - A file named `-rf` or `--delete` expands from `*` into a flag! Always pass `--` before positional file arguments: `rm -f -- "$file"`, `grep -F -- "$pattern" "$file"`.
- **Safe Temporary Files**:
  - Never hardcode `/tmp/myscript.tmp` (vulnerable to symlink/TOCTOU attacks). Always use `mktemp` / `mktemp -d` with `trap cleanup EXIT`.
- **Secrets in Command-Line Arguments**:
  - Command arguments are visible to all local users via `ps aux` / `/proc/<pid>/cmdline`. Pass secrets via environment variables (to child processes only, or `read -r` from `stdin`/FD 3), never as `--password "$SECRET"`.
- **Globbing & `rm -rf` Safety**:
  - `rm -rf "${DIR:?}/"*` uses `:?` so if `DIR` is empty or unset, Bash aborts immediately instead of running `rm -rf /*`.
- **`PATH` Hijacking**:
  - In privileged or cron scripts, set `PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin` explicitly at the top.

---

## 13. Advanced Engineering

- **Process Substitution vs. Temporary Files**: `<(cmd)` creates an anonymous pipe exposed as `/dev/fd/63`, enabling multi-stream tools like `diff -u <(sort a.txt) <(sort b.txt)` without disk I/O or cleanup. (Note: `/dev/fd/N` is not seekable, so tools requiring `lseek()` cannot use it.)
- **Associative Arrays (`declare -A`)**: Enable O(1) in-memory key-value lookups in Bash 4.0+ (e.g., counting status codes or caching UIDs), avoiding repeated `grep`/`awk` forks inside loops.
- **Avoiding Fork Storms**: Spawning `sed`/`awk`/`jq` inside a `while read` loop of 50,000 lines performs 50,000 `fork()`+`execve()` calls (~30+ seconds). Replacing the loop with a single `awk` or `jq` stream invocation processes 50,000 lines in <50 milliseconds.
- **Named References (`declare -n`)**: Bash 4.3+ supports passing array/variable names to functions by reference (`local -n ref="$1"`), avoiding `eval`.
- **Streaming Large JSON (`jq --stream`)**: Standard `jq` loads the entire JSON document into memory as a DOM. For multi-gigabyte JSON files, `jq --stream` emits `[path, value]` pairs incrementally with constant memory footprint.

---

## 14. Practical Laboratories

### Lab G1.1: Log-Pipeline Engineering & Deliberate Fault Injection

1. **Learning Objective**: Build an idempotent, injection-safe Bash + `awk` + `jq` pipeline that parses structured/unstructured logs, and diagnose deliberate faults (`CRLF`, subshell variable loss, `SIGPIPE`, word splitting).
2. **Required Knowledge**: Bash execution model, `set -euo pipefail`, `awk`, `jq`, `find`/`xargs`.
3. **Required Environment**: Any Linux host or container with `bash >= 4.4`, `gawk` (or `mawk`), `jq`, `shellcheck`.
4. **System Topology**: Single-node pipeline reading synthetic JSON-lines (`/tmp/g1-lab/events.jsonl`) and filenames with spaces.
5. **Naming Plan**: Workspace `/tmp/g1-lab/`, script `/tmp/g1-lab/analyze.sh`.
6. **Initial Conditions**:
   ```bash
   mkdir -p /tmp/g1-lab/logs
   cat <<'EOF' > /tmp/g1-lab/logs/"app 01.jsonl"
   {"ts":"2026-11-29T10:00:01Z","level":"INFO","svc":"auth","latency_ms":12}
   {"ts":"2026-11-29T10:00:02Z","level":"ERROR","svc":"auth","latency_ms":450}
   {"ts":"2026-11-29T10:00:03Z","level":"ERROR","svc":"db","latency_ms":1200}
   EOF
   ```
7. **Tasks**:
   - Write `/tmp/g1-lab/analyze.sh` using `set -Eeuo pipefail`, `find ... -print0`, `jq -r`, and `awk` to compute the count and average `latency_ms` of `ERROR` events per service (`svc`).
   - Validate with `bash -n` and `shellcheck`.
8. **Expected Behavior**: Outputs `auth: count=1 avg_ms=450.0` and `db: count=1 avg_ms=1200.0` without failing on the space in `"app 01.jsonl"`.
9. **Verification Commands**:
   ```bash
   bash -n /tmp/g1-lab/analyze.sh && shellcheck /tmp/g1-lab/analyze.sh
   bash /tmp/g1-lab/analyze.sh /tmp/g1-lab/logs
   ```
10. **Failure Scenarios (Deliberate Fault Injection)**:
    - **Fault A**: Inject `cat file | while read -r line; do ((count++)); done` and observe `count` remaining `0` after the loop.
    - **Fault B**: Inject `zcat /dev/zero` or `yes | head -n 1` under `set -o pipefail` and observe exit code `141` (`SIGPIPE`).
    - **Fault C**: Convert script to CRLF (`sed -i 's/$/\r/' analyze.sh`) and observe the kernel shebang error.
11. **Systematic Troubleshooting Guide**: Apply Section 11's 10-step workflow (`od -c` for Fault C, `$?` + `PIPESTATUS` for Fault B, subshell scope isolation for Fault A).
12. **Cleanup and Recovery**: `rm -rf /tmp/g1-lab`.
13. **Further Experiments**: Replace `jq` + `awk` with a single `jq -s` aggregation filter and benchmark runtime on 100,000 generated JSON lines.

---

## 15. Assessment

| Level | Competency Question / Task | Expected Standard |
| :--- | :--- | :--- |
| **Level 1 (Foundational)** | Explain the difference between `'...'` and `"..."` in Bash and why `rm $file` is dangerous. | Correctly identifies literal vs. interpolated quoting, word splitting on `IFS`, and pathname expansion. |
| **Level 2 (Practitioner)** | Write a `find` + `xargs` command that safely deletes `.tmp` files older than 14 days, even if filenames contain spaces or newlines. | Uses `find /path -type f -name '*.tmp' -mtime +14 -print0 \| xargs -0 -r rm -f --`. |
| **Level 3 (Intermediate)** | Given a JSON array of servers, use `jq` to output `hostname:ip` only for servers where `.status == "active"`. | Uses `jq -r '.[] \| select(.status == "active") \| "\(.hostname):\(.ip)"'`. |
| **Level 4 (Advanced)** | Diagnose why `set -e` failed to catch an error in `local res=$(false)` and why a `trap` did not fire while `sleep 300` was running. | Explains `local` masking exit status (`SC2155`) and foreground wait blocking trap delivery until `wait` is used with backgrounding. |
| **Level 5 (Expert)** | Refactor a Bash script that forks `grep`/`sed`/`jq` inside a 100k-line `while read` loop into a streaming architecture and analyze its syscall reduction. | Eliminates per-line `fork()`+`execve()` calls in favor of single-process `awk` or `jq --stream`, reducing syscalls by ~4 orders of magnitude. |

---

## 16. References

1. **POSIX.1-2017 / IEEE Std 1003.1**: *Shell Command Language*, `grep`, `sed`, `awk`, `find`, `xargs` specifications — https://pubs.opengroup.org/onlinepubs/9699919799/
2. **GNU Bash Reference Manual** (Free Software Foundation) — https://www.gnu.org/software/bash/manual/bash.html
3. **GNU `sed` Manual** — https://www.gnu.org/software/sed/manual/sed.html
4. **GNU `gawk` User's Guide** — https://www.gnu.org/software/gawk/manual/gawk.html
5. **`jq` Official Manual** — https://jqlang.github.io/jq/manual/
6. **RFC 8259**: *The JavaScript Object Notation (JSON) Data Interchange Format* (IETF, 2017) — https://datatracker.ietf.org/doc/html/rfc8259
7. **Linux `man-pages`**: `execve(2)`, `fork(2)`, `pipe(2)`, `waitpid(2)`, `signal(7)`
8. **ShellCheck Wiki** (Static analysis rules for `sh`/`bash`) — https://www.shellcheck.net/wiki/
