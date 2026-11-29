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

### Alternatives and When to Use Them
| Tool / Runtime | Strengths | Weaknesses | Best Use Case |
| :--- | :--- | :--- | :--- |
| **POSIX `sh` (`dash`)** | Minimal footprint, fast startup, universal across init/containers | No arrays, no `[[ ]]`, no process substitution, no `pipefail` | Boot scripts, `/bin/sh` portable scripts, minimal containers |
| **GNU `bash`** | Rich builtins, arrays, associative arrays, `[[ ]]`, `pipefail`, ubiquitous | Quoting pitfalls, slow for tight CPU loops, weak data structures | System administration, CI glue, wrappers, text-pipeline orchestration |
| **Python** | Strong typing/data structures, rich stdlib, exceptions, maintainable | Requires runtime, more verbose for simple process pipelines | Complex business logic, APIs, >150-line automation, YAML/JSON heavy tasks |
| **Go / Rust** | Compiled single binary, high performance, concurrency, memory safety | Compile step required, overkill for ad-hoc OS glue | Production daemons, CLI tools, high-throughput text/log parsers |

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

### Canonical Vocabulary
| Term | Definition |
| :--- | :--- |
| **Builtin** | A command implemented inside the `bash` binary itself (`cd`, `echo`, `printf`, `read`, `export`, `trap`, `set`)—executes without `fork()`/`execve()`. |
| **Subshell** | A child shell process created via `(...)`, pipelines (`a | b`), or command substitution (`$(...)`) with a copy of the parent's environment; variable changes inside do not propagate back. |
| **Exit Status** | An 8-bit integer (`0`–`255`) returned by a command via `exit(status)` / `waitpid()`. `0` means success; non-zero means failure. |
| **Signal** | Asynchronous kernel notification delivered to a process (`SIGINT`, `SIGTERM`, `SIGHUP`, `SIGPIPE`, `SIGCHLD`). |
| **BRE / ERE / PCRE** | Basic Regular Expressions (POSIX), Extended Regular Expressions (POSIX), and Perl-Compatible Regular Expressions (`libpcre2`). |
| **IFS** | *Internal Field Separator* (`$' \t\n'` by default), governing how unquoted expansions and `read` split words. |
| **FD (File Descriptor)** | Per-process kernel integer handle to an open file/pipe/socket (`0` = `stdin`, `1` = `stdout`, `2` = `stderr`). |

---

## 3. Fundamentals

### 3.1 Bash Execution Model and Expansion Order
When Bash reads a command line, it processes tokens in a strict, deterministic sequence defined by POSIX and GNU Bash:
1. **Tokenization & Quoting Removal**: Splits input into words and operators (`|`, `&&`, `;`, `>`), honoring quoting rules.
2. **Alias Expansion** (interactive shells by default; disabled in non-interactive scripts unless `shopt -s expand_aliases`).
3. **Brace Expansion**: `{a,b,c}` or `{1..5}` (Bash extension, happens *before* parameter expansion).
4. **Tilde Expansion**: `~`, `~user`.
5. **Parameter and Variable Expansion**: `$var`, `${var:-default}`, `${#var}`, `${var//pat/rep}`.
6. **Command Substitution**: `$(command)` (preferred, nestable) or `` `command` `` (legacy).
7. **Arithmetic Expansion**: `$(( expression ))`.
8. **Process Substitution**: `<(command)` and `>(command)` (Bash extension using `/dev/fd/N` or FIFOs).
9. **Word Splitting**: Scans results of steps 5–7 (that were **not** inside double quotes) and splits on `$IFS`.
10. **Pathname Expansion (Globbing)**: Expands unquoted `*`, `?`, `[...]` against the filesystem.
11. **Quote Removal**: Strips unescaped `'`, `"`, and `\` from the final arguments.
12. **Redirection & Execution**: Sets up FDs (`>`, `<`, `2>&1`, `<<EOF`), then resolves command type: Function → Builtin → `$PATH` binary (`execve`).

### 3.2 Quoting Rules
| Syntax | Meaning |
| :--- | :--- |
| `'literal'` (Single quotes) | Preserves literal value of **every** character; cannot contain a single quote even if escaped. |
| `"$var"` (Double quotes) | Prevents word splitting and globbing; **allows** `$var`, `$(cmd)`, `$(( ))`, and `\` escapes (`\"`, `\\`, `\$`). |
| `$'...\n...'` (ANSI-C quoting) | Interprets backslash escapes (`\n`, `\t`, `\x1b`, `\0`, `\'`). |
| `\` (Backslash) | Escapes the single following character (outside single quotes). |

### 3.3 Regular Expressions: BRE vs. ERE vs. PCRE
Regular expressions are formal patterns describing regular languages (extended with backreferences in practical engines).

| Feature | BRE (`grep`, `sed` default) | ERE (`grep -E`, `sed -E`, `awk`) | PCRE (`grep -P`, Perl, Python `re`) |
| :--- | :--- | :--- | :--- |
| **Grouping** | `\(abc\)` | `(abc)` | `(abc)` / non-capturing `(?:abc)` |
| **Alternation** | `\|` (GNU extension; not POSIX BRE) | `a|b` | `a|b` |
| **Quantifiers** | `\+`, `\?`, `\{m,n\}` | `+`, `?`, `{m,n}` | `+`, `?`, `{m,n}`, lazy `+?`, `*?` |
| **Character classes** | `[[:digit:]]`, `[[:alpha:]]` | `[[:digit:]]`, `[[:alpha:]]` | `\d`, `\w`, `\s`, `[[:digit:]]` |
| **Lookarounds** | Not supported | Not supported | `(?=...)`, `(?!...)`, `(?<=...)` |
| **Engine type** | NFA / DFA hybrid (GNU grep uses Boyer-Moore + DFA) | DFA / NFA | Backtracking NFA (vulnerable to ReDoS if untrusted) |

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

## 7. Command-Line Interface (13-Dimension Analysis)

### 7.1 `bash`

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

### 7.2 `sed` (GNU `sed`)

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

### 7.3 `awk` (`gawk` / `mawk`)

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

### 7.4 `jq`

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

### Supporting Toolchain Quick Reference (`grep`, `find`, `xargs`)
- **`grep -Enr 'pattern' dir/`**: `-E` (ERE), `-n` (line numbers), `-r` (recursive), `-F` (fixed literal strings—no regex overhead), `-q` (quiet, exit 0 on first match), `-Z` (NUL after filename), `-o` (only matching part).
- **`find /path -type f -name '*.log' -mtime +7 -print0`**: Evaluates predicates left-to-right (short-circuiting `-a` AND / `-o` OR). Always prefer `-print0` or `-exec ... +` over newline-delimited output.
- **`xargs -0 -r -n 100 -P 4 cmd`**: `-0` (read NUL-delimited input matching `find -print0`), `-r` / `--no-run-if-empty` (GNU extension: do not run `cmd` if `stdin` is empty), `-P N` (run up to `N` processes in parallel), `-I {}` (replace `{}` per item, implies `-n 1`).

---

## 8. Configuration Language

### 8.1 Bash Script Grammar & Startup Files
Bash scripts are parsed as a context-free grammar of **lists** (`;` `&` `&&` `||`), **pipelines** (`|` `|&`), **compound commands** (`if`/`then`/`elif`/`else`/`fi`, `case`/`in`/`esac`, `for`/`in`/`do`/`done`, `while`/`until`, `{ ...; }`, `( ... )`, `[[ ... ]]`, `(( ... ))`), and **function definitions** (`name() { ...; }`).

#### Startup File Precedence & Scope
| Invocation Mode | Files Read (in order) |
| :--- | :--- |
| **Interactive Login** (`ssh`, `su -`, `bash -l`) | 1. `/etc/profile` (sources `/etc/profile.d/*.sh`)<br>2. First found of: `~/.bash_profile`, `~/.bash_login`, `~/.profile` |
| **Interactive Non-Login** (GUI terminal, `bash`) | 1. `/etc/bash.bashrc` (Debian/Ubuntu) or `/etc/bashrc` (RHEL)<br>2. `~/.bashrc` |
| **Non-Interactive Script** (`./script.sh`) | None by default; reads `$BASH_ENV` if set |
| **Exit of Login Shell** | `~/.bash_logout`, `/etc/bash.bash_logout` |

#### `[[ ... ]]` vs `[ ... ]` (`test`)
- `[ ... ]` (POSIX `test`): A regular builtin/command—arguments undergo word splitting and globbing; `<` and `>` are redirections unless escaped; `-a`/`-o` are ambiguous.
- `[[ ... ]]` (Bash keyword): Parsed specially—**no** word splitting or pathname expansion on variables inside, supports `&&`/`||`, pattern matching (`== *.log`), and ERE regex matching (`=~ ^[0-9]+$` where the regex must **not** be quoted).

### 8.2 `jq` Filter Language Grammar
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
