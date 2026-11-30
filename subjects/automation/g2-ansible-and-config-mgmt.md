---
title: "G2: Ansible and Configuration Management"
domain: "Domain G — Automation and Infrastructure as Code"
module_id: "G2"
status: "Complete"
prerequisites:
  - "G1: Bash Scripting and Text Processing"
  - "OpenSSH & Public Key Authentication"
  - "Linux Systemd & Package Management"
---

# G2: Ansible and Configuration Management

## 1. Introduction and Problem Definition

### What It Is
**Ansible** is an agentless, push-based **configuration management** and **orchestration** engine that converges managed Linux/Unix/Windows/network nodes toward a declared desired state over SSH (or WinRM/API) using Python modules and YAML/Jinja2 playbooks.

### What Problem It Solves
Managing fleet configuration via ad-hoc Bash scripts over SSH fails at scale due to:
- **Non-idempotency**: Running a script twice appends duplicate lines, restarts healthy services unnecessarily, or crashes on already-created users/files.
- **Configuration drift**: Manual edits or partial failures leave servers in inconsistent, undocumented states ("snowflake servers").
- **OS heterogeneity**: Debian/Ubuntu (`apt`, `/etc/netplan`) and RHEL-family (`dnf`, `/etc/NetworkManager`) diverge in package names, paths, and service names.
- **Lack of structured inventory, templating, and secrets encryption**: Hardcoding host lists and plaintext passwords in shell scripts is brittle and insecure.

### Alternatives and Engineering Trade-offs: Declarative vs. Imperative & Push vs. Pull
| Tool | Model | Agent Required | Language | Best Use Case |
| :--- | :--- | :--- | :--- | :--- |
| **Bash over SSH** | Imperative push | **No** (SSH only) | Bash | One-off ad-hoc commands, <20 lines, zero dependencies |
| **Ansible** | Declarative/convergent push over SSH | **No** (Python + SSH on target) | YAML + Jinja2 (Python modules) | Fleet config management, zero-day bootstrap, multi-tier orchestration |
| **Puppet / Chef** | Declarative pull (agent polls master ~30m) | **Yes** (Ruby agent daemon) | Puppet DSL / Ruby | Continuous drift enforcement on massive static fleets (10k+ nodes) |
| **SaltStack** | Event-driven ZeroMQ bus (push/pull + SSH) | Usually (`salt-minion`) | YAML + Jinja2 (Python) | High-speed reactive automation & remote execution at scale |
| **NixOS / Ignition** | Immutable declarative image/system generation | Built into OS / initramfs | Nix / JSON | Immutable infrastructure where runtime mutation is prohibited |

**Key Trade-offs**:
- **Bash vs. Ansible**: Bash is *imperative* ("run `apt install` then `echo >> file`")—it has no built-in state-checking, OS abstraction, or handler orchestration. Ansible is *convergent* ("ensure `nginx` is installed and `/etc/nginx/nginx.conf` matches this template; restart only if changed").
- **Push (Ansible) vs. Pull (Puppet/Chef)**: Push requires no target daemon and makes multi-node orchestration (e.g., drain LB → migrate DB → upgrade app) trivial, but scales linearly with control-node forks/SSH connections. Pull scales to 10,000+ nodes effortlessly and heals drift automatically every 30 minutes, at the cost of running an agent and PKI server.

---

## 2. History and Terminology

### Evolution
- **CFEngine (1993)** pioneered *promise theory* and convergent configuration management.
- **Puppet (2005)** and **Chef (2009)** popularized infrastructure automation but required persistent agents, PKI infrastructure, and custom DSLs/Ruby.
- **Ansible (2012)** was created by Michael DeHaan to eliminate agents by leveraging ubiquitous OpenSSH and Python, later acquired by Red Hat (2015) and split into `ansible-core` (engine + built-in modules) and community **Collections** (`ansible` meta-package, Ansible 2.10+).

### Configuration Management Architecture
Ansible structures fleet automation around declarative state declarations, agentless transport, and idempotent execution:
- **Control Node**: The administrative workstation, bastion, or CI runner executing `ansible` or `ansible-playbook`. It requires a Unix-like environment and Python, holding playbooks, vault secrets, and inventory definitions.
- **Managed Node**: Target instances managed over standard OpenSSH (or WinRM/PowerShell for Windows). Managed nodes require no persistent background daemon, agent process, or open listener ports beyond standard SSH.
- **Inventory Engine**: A structured representation of managed targets, host groupings, nested hierarchies, and scoping variables. Inventories can be static (`INI` or `YAML`) or dynamic scripts querying cloud APIs or directory services.
- **Module Subsystem**: Discrete units of execution pushed to target hosts as self-contained Python scripts (`ansible.builtin.copy`, `ansible.builtin.systemd`, `ansible.builtin.template`). Modules execute on the target, emit structured JSON to stdout, and delete their temporary code payloads.
- **Task**: An atomic invocation of a module with concrete parameters, optionally guarded by evaluation conditionals (`when`), iteration mechanisms (`loop`), or output variable binding (`register`).
- **Play and Playbook**: A **Play** maps a selected group of inventory hosts to specific task sequences, roles, and variable contexts. A **Playbook** is a YAML document containing an ordered series of one or more plays orchestrating multi-tier deployment workflows.
- **Reactive Handlers**: Conditional tasks triggered exclusively when a modifying task registers a state transition (`changed`). Handlers run once at the conclusion of a play, preventing redundant service reloads (e.g., notifying `Restart nginx` multiple times results in a single reload).
- **Facts Discovery**: Dynamic system state metadata (`ansible_os_family`, `ansible_facts['interfaces']`, architecture, disks) gathered by the `setup` module before task execution, enabling adaptive playbook behavior across heterogeneous operating systems.
- **Roles and Collections**: **Roles** encapsulate reusable task workflows, handlers, files, templates, and variable defaults into standardized directory trees. **Collections** represent modular, versioned distribution units (`namespace.collection`) packaging roles, plugins, and custom modules across organizations.
- **Mathematical Idempotency**: The formal principle $f(f(x)) = f(x)$. Applying a playbook repeatedly to an infrastructure fleet ensures the exact same terminal state without unintended side effects, returning `changed=0` on clean runs.

---

## 3. Fundamentals

### 3.1 Data Serialization: YAML vs. JSON vs. TOML
- **Problem**: Automation tools exchange structured trees (lists, maps, booleans, integers) between humans and machines. Human-friendly formats risk type ambiguity; strict formats risk poor readability.
- **Mental Model**: Serialization formats represent the same abstract syntax tree (AST) of maps, sequences, and scalars, differing in how explicitly they delimit structure (`{}`/`[]` vs. indentation).

| Format | Syntax Characteristics | Comments | Typing & Pitfalls | Primary Role in Automation |
| :--- | :--- | :--- | :--- | :--- |
| **YAML 1.2** | Indentation-sensitive (spaces only, never tabs), `- ` lists, `key: value` maps | `#` | **YAML 1.1 "Norway problem"**: unquoted `NO`, `on`, `off` parsed as booleans in older parsers; `1.10` as float `1.1`—always quote strings | Ansible playbooks, inventory, `group_vars`, Kubernetes manifests |
| **JSON** (RFC 8259) | Explicit `{}` objects, `[]` arrays, double-quoted keys/strings, no trailing commas | **None** | Strict unambiguous types (string, number, bool, null, object, array) | Module stdout/stdin IPC, dynamic inventory output, APIs, `.tfstate` |
| **TOML v1.0.0** | INI-like `[tables]`, explicit `key = "val"`, native ISO-8601 dates | `#` | Unambiguous types, human-readable without indentation fragility | Tool configs (`pyproject.toml`, Rust `Cargo.toml`) |

- **Minimal Example & Failure Mode (The Norway Problem)**:
  ```yaml
  country_code: NO      # PyYAML (YAML 1.1) parses this as boolean False!
  country_safe: "NO"    # String "NO"
  file_mode: 0644       # Parsed as octal 420 -> decimal 420; use "0644" string!
  ```

### 3.2 Jinja2 Templating
- **Problem**: Static config files (`/etc/nginx/conf.d/app.conf`) cannot adapt across `dev`/`prod` ports, hostnames, or dynamic backend server lists.
- **Mental Model**: Jinja2 is a **text-generation preprocessor** executed on the control node *before* the resulting file is shipped to the managed node.
- **Minimal Example & Deconstruction**:
  ```jinja2
  {# Rendered on control node into /etc/haproxy/backends.cfg #}
  {% for host in groups['webservers'] %}
  server {{ host }} {{ hostvars[host]['ansible_host'] }}:{{ http_port | default(8080) }} check
  {% endfor %}
  ```
  - `{# ... #}` — Comment stripped completely from output.
  - `{% for ... %}` — Statement tag controlling iteration/conditionals (no output itself).
  - `{{ expr }}` — Expression tag evaluating variables and piping (`|`) through filters (`default(8080)`, `lower`).
- **Failure Mode**: Starting a YAML value with unquoted `{{`: `port: {{ app_port }}` causes a YAML syntax error because `{` starts a YAML inline mapping. Always quote: `port: "{{ app_port }}"`.

### 3.3 Idempotency Theory and Practice
- **Problem**: An imperative script `echo "PermitRootLogin no" >> /etc/ssh/sshd_config` appends a duplicate line on every run.
- **Mental Model**: Idempotency ($f(f(x)) = f(x)$) means **check first, mutate only on divergence**.
- **Minimal Example (Imperative Counterexample vs. Declarative Fix)**:
  ```yaml
  # BAD (non-idempotent): always reports 'changed' and mutates every run
  - name: Append SSH setting (anti-pattern)
    ansible.builtin.shell: echo "PermitRootLogin no" >> /etc/ssh/sshd_config

  # GOOD (idempotent): inspects line, modifies only if absent/different
  - name: Ensure root SSH login is disabled
    ansible.builtin.lineinfile:
      path: /etc/ssh/sshd_config
      regexp: '^#?PermitRootLogin\s+'
      line: 'PermitRootLogin no'
      validate: '/usr/sbin/sshd -t -f %s'
    notify: Restart sshd
  ```
- **Failure Mode**: Using `command:`/`shell:` for read-only probes without `changed_when: false` causes every playbook run to report `changed > 0`, breaking CI idempotency gates.

---

## 4. Architecture

```mermaid
flowchart TB
    subgraph Control["Control Node (ansible-playbook)"]
        CLI["CLI & Playbook Parser (YAML/Jinja2)"]
        INV["Inventory & Variable Merger"]
        PLUG["Plugins (Connection, Lookup, Filter, Callback)"]
        ZIP["AnsiballZ Module Bundler (Python zipapp)"]
    end

    subgraph Transport["SSH Transport (ControlPersist / SFTP / Pipelining)"]
        SSH["OpenSSH Client -> sshd"]
    end

    subgraph Managed["Managed Node (Target Host)"]
        TMP["~/.ansible/tmp/ansible-tmp-*/AnsiballZ_module.py"]
        PY["Target Python Interpreter (/usr/bin/python3)"]
        OS["OS State (systemd, /etc, apt/dnf, kernel)"]
    end

    CLI --> INV
    INV --> PLUG
    PLUG --> ZIP
    ZIP -->|"SSH/SFTP or stdin pipe"| SSH
    SSH -->|"Executes module"| TMP
    TMP --> PY
    PY -->|"Mutates & gathers state"| OS
    PY -->|"JSON stdout {changed, failed, msg, ...}"| SSH
    SSH -->|"Callback renders output"| CLI
```

### Control Flow vs. Data Flow
1. Control node parses inventory and playbook, merges variables according to precedence, and forks up to `forks` (default `5`) worker processes.
2. For each task on each host, Ansible compiles the module + Python dependencies (`module_utils`) + task parameters into an **AnsiballZ** self-extracting Python script.
3. Without **SSH pipelining**, Ansible opens an SSH channel to `mkdir` a temp dir, SFTPs the AnsiballZ file, executes it via SSH, and deletes the temp dir (3–4 round-trips per task). With **pipelining**, Ansible pipes the script directly to `python3 -` over a single SSH `exec` channel.
4. The module emits a single JSON object on `stdout` (`{"changed": true, "rc": 0, ...}`) and exits.

---

## 5. Internal Mechanisms

### 5.1 Execution Lifecycle of a Play
1. **Inventory Resolution**: Static INI/YAML files + dynamic inventory scripts/plugins are merged; `host_vars/` and `group_vars/` are loaded.
2. **Fact Gathering (`setup` module)**: Unless `gather_facts: false`, Ansible runs `setup` first, populating `ansible_facts` (OS, kernel, memory, NICs, disks).
3. **Task Loop & Strategy**:
   - **`linear` (default)**: All hosts in the batch complete Task 1 before any host starts Task 2.
   - **`free`**: Each host runs through tasks as fast as possible without waiting for slower peers.
   - **`serial: N`**: Batches hosts (e.g., `serial: 2` or `serial: "20%"`) for rolling upgrades with zero downtime.
4. **Handlers**: Any task with `notify: Restart nginx` that returns `changed: true` flags `Restart nginx`. Handlers execute **once** in their definition order after all `tasks:` finish (or immediately if `meta: flush_handlers` is called). If a task fails, handlers are skipped unless `force_handlers: true`.
5. **Error Handling**:
   - `block:` / `rescue:` / `always:` mirrors `try`/`except`/`finally`.
   - `failed_when:` overrides failure criteria (e.g., `grep` returning `1` for "not found").
   - `changed_when:` controls `changed` status (e.g., `changed_when: false` for read-only `command` probes).

### 5.2 Ansible Vault Internals
`ansible-vault` encrypts files or inline strings (`!vault |`) using **AES-256-CTR** symmetric encryption with **PBKDF2-HMAC-SHA256** key derivation and **HMAC-SHA256** integrity verification. At runtime, the control node decrypts secrets in memory before rendering Jinja2 templates or assembling AnsiballZ payloads—never writing decrypted vault files to disk on the control node.

---

## 6. Dependencies

| Node | Requirement | Why Required |
| :--- | :--- | :--- |
| **Control Node** | Python 3.10+ (`ansible-core`), `openssh-client`, `sshpass` (if password auth) | Runs the Ansible engine, Jinja2, PyYAML, `cryptography` (Vault), and spawns SSH connections. |
| **Managed Node (Linux)** | `sshd` (OpenSSH server), Python 3.x (`/usr/bin/python3`) | Receives SSH connections and executes AnsiballZ Python modules (`raw` module is the only exception for Python-less bootstrap). |
| **Managed Node (Privilege)** | `sudo` (or `su`/`doas`/`pkexec`) | Required when `become: true` escalates from an unprivileged SSH user to `root`. |
| **Network** | TCP/22 (SSH) reachability from Control Node → Managed Nodes | Push-based control plane; managed nodes do not need outbound access to the control node. |

---

## 7. Command-Line Interface (13-Dimension Reference + 10-Part Pedagogy)

### 7.1 `ansible` (Ad-Hoc Runner) — 13-Dimension Quick Reference

| Dimension | Analysis |
| :--- | :--- |
| **1. Binary identity** | `/usr/bin/ansible` (or `~/.local/bin/ansible` via `pipx`); package `ansible-core` / `ansible`. |
| **2. Purpose & problem solved** | Executes a single module ad-hoc across an inventory pattern without writing a playbook. |
| **3. Syntax grammar** | `ansible <host-pattern> [options]` |
| **4. Options & modifiers** | `-i <inventory>`, `-m <module>` (default `command`), `-a "<args>"`, `-b` / `--become`, `-K` (ask become pass), `-k` (ask SSH pass), `-f <forks>`, `--check` (dry run), `-o` (one-line output). |
| **5. Input** | Inventory file/dir, `ansible.cfg`, CLI module args, SSH/Vault prompts. |
| **6. Output** | Per-host colorized status (`SUCCESS` green, `CHANGED` yellow, `FAILED` red, `UNREACHABLE` dark red) to `stdout`. |
| **7. Side effects** | Executes module on all matched managed nodes; mutates target state unless `--check`. |
| **8. Permissions** | Local user needs read access to inventory/keys; remote user needs SSH + `sudo` if `-b`. |
| **9. Exit status** | `0` all succeeded; `2` one or more hosts failed; `4` unreachable hosts; `1`/`5` CLI/parser error. |
| **10. Verification** | `ansible all -i inv.yml -m ping` proves SSH + Python interpreter health across the fleet. |
| **11. Error diagnosis** | `UNREACHABLE` → SSH/DNS/firewall; `MODULE FAILURE` → missing Python on target or `sudo` password prompt timeout. |
| **12. Discovery** | `ansible --help`, `man ansible`, `ansible-doc <module>` (e.g., `ansible-doc ansible.builtin.template`). |
| **13. Distribution notes** | Debian/Ubuntu `apt install ansible` often lags upstream; `pipx install ansible-core` or official PPA provides current releases. RHEL ships `ansible-core` in AppStream. |

### 7.2 `ansible-playbook`

#### 13-Dimension Quick Reference
| Dimension | Analysis |
| :--- | :--- |
| **1. Binary identity** | `/usr/bin/ansible-playbook`; package `ansible-core`. |
| **2. Purpose & problem solved** | Orchestrates multi-play, multi-host desired-state convergence from YAML playbook files. |
| **3. Syntax grammar** | `ansible-playbook [options] playbook.yml [playbook2.yml ...]` |
| **4. Options & modifiers** | `-i <inv>`, `--check` (`-C` dry run), `--diff` (`-D` unified diff for file/template changes), `--syntax-check`, `--list-tasks`, `--list-hosts`, `-l <limit>` (subset of hosts), `-t <tags>`, `--skip-tags <tags>`, `--start-at-task "<name>"`, `-e "k=v"` (extra vars), `--ask-vault-pass` / `--vault-password-file <file>`, `-v`/`-vvv`/`-vvvv` (SSH debug). |
| **5. Input** | Playbook YAML, roles, inventory, `group_vars`/`host_vars`, `ansible.cfg`, vault secrets. |
| **6. Output** | Play recap (`ok=N changed=N unreachable=N failed=N skipped=N rescued=N ignored=N`) to `stdout`; warnings/errors to `stderr`. |
| **7. Side effects** | Converges managed nodes; creates temporary files on targets during execution (cleaned up automatically). |
| **8. Permissions** | Control node reads playbooks/vaults; remote privilege controlled by `become` / `become_user`. |
| **9. Exit status** | `0` ok; `1` error; `2` host failed; `3` host unreachable; `4` parser error; `5` bad CLI options; `99` interrupted (`SIGINT`). |
| **10. Verification** | `ansible-playbook --syntax-check site.yml` → `ansible-playbook --check --diff site.yml` → run twice and assert `changed=0` on second run. |
| **11. Error diagnosis** | Run with `-vvv` to inspect exact SSH command and JSON module output; use `--step` to interactively step through tasks. |
| **12. Discovery** | `man ansible-playbook`, `ansible-playbook --help`, `ansible-config dump --only-changed`. |
| **13. Distribution notes** | `ansible-core` 2.16+ requires Python >= 3.10 on the control node; older managed nodes (e.g., RHEL 7 Python 2.7) require matching `ansible-core <= 2.16` for target support. |

#### 10-Part Command Pedagogy: `ansible-playbook`
- **A. Problem & Motivation**: Ad-hoc `ansible` runs one module at a time. Multi-tier deployments require ordered plays, conditional variables, Jinja2 templates, handlers, and safe dry-run diffs before mutating production.
- **B. Command Identity**: `/usr/bin/ansible-playbook` (Python entry point from `ansible-core`).
- **C. Syntax Grammar**: `ansible-playbook -i <inventory> [options] <playbook.yml>`
- **D. Token-by-Token Explanation**:
  ```bash
  ansible-playbook -i inventory/prod.yml -l webservers -t nginx --check --diff site.yml
  ```
  - `-i inventory/prod.yml` — Selects the production inventory (instead of default `/etc/ansible/hosts`).
  - `-l webservers` (`--limit`) — Restricts execution to hosts in the `webservers` group.
  - `-t nginx` (`--tags`) — Runs only tasks tagged `nginx` (and `always`).
  - `--check` — Dry-run mode: modules report what *would* change without mutating target state.
  - `--diff` — Prints unified line-by-line diffs for `template`/`copy`/`lineinfile` changes.
  - `site.yml` — Top-level YAML playbook file.
- **E. Engineering Decision Analysis**: Combining `--check --diff -l <one_canary_host>` lets you preview exact `/etc/` diffs on a single canary before rolling out to the fleet. Remember `-e` extra vars override everything if you need a one-time override.
- **F. Input/Output Semantics**: Reads YAML playbooks, `group_vars`/`host_vars`, and decrypted Vault secrets in memory; emits task status (`ok`/`changed`/`skipping`/`failed`) and `PLAY RECAP` to `stdout`.
- **G. Reproducible Execution & Observation**:
  ```bash
  ansible-playbook -i localhost, -c local site.yml --syntax-check
  ansible-playbook -i localhost, -c local site.yml --check --diff
  ```
- **H. Variations & Counterexamples**:
  - *Variation*: `--list-tasks --list-hosts` previews which hosts and tasks match `-l` and `-t` without connecting over SSH.
  - *Counterexample*: Running `--check` on a playbook where Task 2 depends on `register: out` from a `command` in Task 1 fails, because `command` is skipped in `--check` unless `check_mode: false` is set on the read-only probe.
- **I. Verification & Troubleshooting**: Escalate verbosity (`-v` → `-vvv` → `-vvvv`) to see module JSON return payloads and raw OpenSSH debug logs.
- **J. Discovery & Transfer**: `man ansible-playbook`, `ansible-doc <module>`.

### 7.3 `ansible-vault`

#### 13-Dimension Quick Reference
| Dimension | Analysis |
| :--- | :--- |
| **1. Binary identity** | `/usr/bin/ansible-vault`; package `ansible-core`. |
| **2. Purpose & problem solved** | Encrypts sensitive YAML files, variables, or arbitrary files at rest so secrets can be safely committed to Git. |
| **3. Syntax grammar** | `ansible-vault <create\|decrypt\|edit\|view\|encrypt\|encrypt_string\|rekey> [options] [file...]` |
| **4. Options & modifiers** | `--vault-id label@prompt` or `label@file`, `--vault-password-file <path>`, `--encrypt-vault-id <label>`, `--name <var>` (for `encrypt_string`), `--stdin-name <var>`. |
| **5. Input** | Plaintext/ciphertext files or `stdin` (`encrypt_string --stdin-name db_pass`), password prompt or password file/script. |
| **6. Output** | `$ANSIBLE_VAULT;1.1;AES256` ciphertext block (or `!vault |` YAML scalar for `encrypt_string`). |
| **7. Side effects** | `encrypt`, `decrypt`, `rekey` overwrite files in place; `edit` decrypts to a `mktemp` file in `$TMPDIR` with `0600` permissions and re-encrypts on editor exit. |
| **8. Permissions** | File read/write permissions on target files; vault password files should be `0600` and gitignored. |
| **9. Exit status** | `0` success; non-zero on wrong password, HMAC failure (tampered ciphertext), or file I/O error. |
| **10. Verification** | `head -n 1 secrets.yml` shows `$ANSIBLE_VAULT;1.1;AES256`; `ansible-vault view secrets.yml` decrypts to `stdout` without modifying disk. |
| **11. Error diagnosis** | `Decryption failed (no vault secrets were found that could decrypt)` → missing `--vault-password-file` or mismatched `--vault-id` label. |
| **12. Discovery** | `man ansible-vault`, `ansible-vault --help`. |
| **13. Distribution notes** | Identical across Debian/Ubuntu and RHEL-family; relies on Python `cryptography` library. |

#### 10-Part Command Pedagogy: `ansible-vault`
- **A. Problem & Motivation**: Committing plaintext API keys or DB passwords to Git exposes them to everyone with repo read access; keeping them outside Git breaks reproducibility. `ansible-vault` encrypts secrets at rest with AES-256-CTR + HMAC-SHA256.
- **B. Command Identity**: `/usr/bin/ansible-vault` (`ansible-core`).
- **C. Syntax Grammar**: `ansible-vault <subcommand> [--vault-id label@source] [options] [file]`
- **D. Token-by-Token Explanation**:
  ```bash
  ansible-vault encrypt_string --vault-id prod@~/.vault_prod --stdin-name 'db_password'
  ```
  - `encrypt_string` — Encrypts a single variable value (leaving YAML keys readable in Git diffs, unlike whole-file `encrypt`).
  - `--vault-id prod@~/.vault_prod` — Uses the password file `~/.vault_prod` and tags the ciphertext header with vault ID `prod` (`$ANSIBLE_VAULT;1.2;AES256;prod`).
  - `--stdin-name 'db_password'` — Reads the secret from `stdin` (so it never appears in shell history or `ps aux`) and outputs a YAML key `db_password: !vault | ...`.
- **E. Engineering Decision Analysis**: Prefer `encrypt_string` (inline `!vault |` inside `vars.yml`) over encrypting an entire `vault.yml` when you want `git diff` to show *which* variable changed without exposing *its value*.
- **F. Input/Output Semantics**: Reads secret from `stdin` (or TTY prompt); outputs `!vault |` YAML block to `stdout` without modifying files on disk.
- **G. Reproducible Execution & Observation**:
  ```bash
  printf 'supersecret' | ansible-vault encrypt_string --vault-password-file <(echo 'masterpass') --stdin-name 'api_key'
  # Output:
  # api_key: !vault |
  #           $ANSIBLE_VAULT;1.1;AES256
  #           313965...
  ```
- **H. Variations & Counterexamples**:
  - *Variation*: `ansible-vault rekey secrets.yml` rotates the encryption password without leaving plaintext on disk.
  - *Counterexample*: Passing `--vault-password-file` in `encrypt_string 'secret'` on the CLI leaks `'secret'` in `~/.bash_history` and `/proc/<pid>/cmdline`. Always use `--stdin-name`.
- **I. Verification & Troubleshooting**: Run `ansible-vault view file.yml` to verify decryption without touching mtime/ciphertext. On `HMAC` error, the file was truncated or corrupted in Git merge conflict resolution.
- **J. Discovery & Transfer**: `man ansible-vault`, `ansible-vault encrypt_string --help`.

---

## 8. Configuration Language

### 8.1 YAML + Jinja2 at Character and Semantic Levels

| Token / Construct | Character-Level Mechanics | Semantic Effect & Pitfalls |
| :--- | :--- | :--- |
| **Indentation (`  `)** | Leading **ASCII spaces (`0x20`)** only. A single **Tab (`0x09`)** anywhere in indentation is a fatal YAML syntax error. | Defines parent-child nesting. Sibling keys must align to the exact same column. Convention is 2 spaces. |
| **`- ` (Sequence item)** | Hyphen followed by **at least one space** (`- item`). | Creates a YAML list/sequence element (e.g., each `- name:` under `tasks:`). `-item` without space is parsed as a literal string! |
| **`: ` (Mapping separator)** | Colon followed by **space or newline** (`key: value`). | Separates mapping key from value. `url: http://a:80` works because `:` in `http:` is not followed by a space; `msg: "Error: failed"` requires quotes because `: ` inside an unquoted value is a syntax error! |
| **Norway Problem (`NO`/`on`/`off`/`yes`)** | Unquoted scalars matching YAML 1.1 boolean regex (`y\|Y\|yes\|Yes\|YES\|n\|N\|no\|No\|NO\|true\|false\|on\|off`). | PyYAML parses `country: NO` as boolean `False` and `port: 0800` as invalid octal/int! Always quote strings (`"NO"`, `"0644"`). |
| **`{{ expr }}` (Jinja2 expr)** | Double curly braces evaluated by Jinja2 *after* YAML parsing. | If a YAML value *starts* with `{{`, YAML sees `{` and tries to parse an inline JSON-style dict! **Always quote**: `port: "{{ app_port }}"`. |
| **`{% stmt %}` (Jinja2 stmt)** | Percent-brace control tags (`{% if %}`, `{% for %}`). | Used inside `.j2` templates or multi-line YAML block scalars (`\|` preserves newlines, `>` folds newlines into spaces). |

### 8.2 `ansible.cfg` (INI Format)
Parsed at startup in strict precedence order:
1. `$ANSIBLE_CONFIG` (environment variable)
2. `./ansible.cfg` (current working directory — **ignored** if directory is world-writable `0777` for security!)
3. `~/.ansible.cfg`
4. `/etc/ansible/ansible.cfg`

```ini
[defaults]
inventory = ./inventory/hosts.yml
remote_user = deploy
host_key_checking = True
forks = 20
retry_files_enabled = False
interpreter_python = auto_silent

[privilege_escalation]
become = True
become_method = sudo

[ssh_connection]
pipelining = True
ssh_args = -o ControlMaster=auto -o ControlPersist=60s
```

### 8.3 Inventory (INI vs. YAML) & `host_vars` / `group_vars`
YAML inventory is strongly preferred for complex structures (lists, booleans, dicts):
```yaml
all:
  children:
    webservers:
      hosts:
        web01.example.com:
          ansible_host: 10.10.1.11
        web02.example.com:
          ansible_host: 10.10.1.12
      vars:
        http_port: 8080
```
Ansible automatically loads `group_vars/<group_name>.yml` and `host_vars/<hostname>.yml` relative to the inventory directory or playbook directory.

### 8.4 Variable Precedence (Lowest to Highest — Key Tiers)
1. Role `defaults/main.yml` (lowest — meant to be overridden)
2. Inventory `group_vars/all` → `group_vars/<group>` → `host_vars/<host>`
3. Playbook `vars:` / `vars_files:`
4. Role `vars/main.yml` (high precedence — internal role constants)
5. Task `vars:` / `set_fact` / `register`
6. Extra vars `-e "key=val"` (**highest** — always wins)

### 8.5 Validation Tools
- `ansible-playbook --syntax-check site.yml`
- `ansible-inventory -i inventory/hosts.yml --list` (verifies merged inventory JSON)
- `ansible-lint` (enforces best practices, FQCNs like `ansible.builtin.copy`, no risky shell usage)

---

## 9. Installation and Implementation

### Control Node Setup (Manual & Transparent)
| Distribution | Recommended Method | OS Package Alternative |
| :--- | :--- | :--- |
| **Debian / Ubuntu** | `sudo apt install -y pipx && pipx install --include-deps ansible` | `sudo apt install -y ansible ansible-lint` |
| **RHEL / Rocky / Alma** | `sudo dnf install -y ansible-core` + `ansible-galaxy collection install ...` | `pipx install --include-deps ansible` |

### Managed Node Preparation (Manual Bootstrap)
```bash
# On managed node (as root): create dedicated automation user with key-only SSH and sudo
useradd -m -s /bin/bash ansible
install -d -m 0700 -o ansible -g ansible /home/ansible/.ssh
# Copy control node's public key into /home/ansible/.ssh/authorized_keys (mode 0600)
echo 'ansible ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/ansible
chmod 0440 /etc/sudoers.d/ansible
visudo -c -f /etc/sudoers.d/ansible
```

---

## 10. Verification and Validation

1. **Connectivity & Python Verification**: `ansible all -i inventory/hosts.yml -m ping`
2. **Syntax & Lint**: `ansible-playbook --syntax-check site.yml && ansible-lint site.yml`
3. **Dry-Run Diff**: `ansible-playbook -i inventory/hosts.yml site.yml --check --diff`
4. **Idempotency Proof**: Execute `ansible-playbook` twice consecutively; the second run's Play Recap **must** report `changed=0` and `failed=0`.
5. **Molecule Testing (Ephemeral Container/VM Validation)**:
   `molecule test` automates: `dependency` → `syntax` → `create` (Docker/Podman/libvirt) → `converge` → `idempotence` (auto-fails if second converge reports `changed > 0`) → `verify` (Ansible/Testinfra assertions) → `destroy`.

---

## 11. Troubleshooting

### 10-Step Structured Engineering Diagnostic Method
1. **Verify Control Node Config**: Run `ansible-config dump --only-changed` to confirm which `ansible.cfg` is active.
2. **Validate Inventory Graph**: Run `ansible-inventory --graph` and `ansible-inventory --host <name>` to verify host resolution and merged variables.
3. **Test Raw SSH**: Run `ssh -vvv -i <key> user@host` outside Ansible to isolate network, DNS, firewall, or key-permission issues.
4. **Check Host Key Verification**: Distinguish `Host key verification failed` (unknown/changed fingerprint) from auth failures.
5. **Verify Target Python**: Run `ansible <host> -m raw -a "which python3"` if modules fail with `/bin/sh: python: not found`.
6. **Isolate Privilege Escalation**: Test `ansible <host> -m command -a "id"` (without `-b`) vs with `-b` to isolate `sudo` / `NOPASSWD` / `requiretty` issues.
7. **Increase Verbosity**: Run `ansible-playbook -vvv` (module args & JSON return) or `-vvvv` (full SSH transport debug).
8. **Inspect Variable Precedence**: Add a temporary `ansible.builtin.debug: var=my_var` task to confirm the effective runtime value.
9. **Check Check-Mode Caveats**: A task registering a variable (`register: out`) skips execution in `--check` mode, causing subsequent `when: out.stdout == ...` tasks to fail unless `check_mode: false` is set on the read-only probe.
10. **Audit Target Logs**: Inspect `/var/log/auth.log` (Debian) or `/var/log/secure` (RHEL) and `journalctl -u sshd` on the managed node.

### Common Failure Modes
| Symptom | Root Cause | Fix |
| :--- | :--- | :--- |
| `Ansible ignores ./ansible.cfg` | Current directory is world-writable (`chmod 777` or `/tmp`), triggering CVE-2019-14846 protection | `chmod o-w .` or export `ANSIBLE_CONFIG=/path/to/ansible.cfg` |
| `Shared connection to X closed` + `sudo: a terminal is required` | `pipelining = True` is incompatible with `Defaults requiretty` in `/etc/sudoers` | Remove `requiretty` from `/etc/sudoers` or set `pipelining = False` |
| `The conditional check 'x.rc == 0' failed` in `--check` mode | `command` task was skipped in `--check`, so `x.rc` is undefined | Add `check_mode: false` on read-only discovery tasks, or guard with `x.rc is defined` |
| `changed` reported on every run for `shell`/`command` | Imperative module cannot know if state changed | Replace with native module, or add `creates:` / `changed_when:` |

---

## 12. Security

- **Protect Secrets in Output & Logs**: Set `no_log: true` on any task handling passwords, tokens, or private keys so Ansible redacts task arguments and stdout from terminal output, syslog, and callback plugins.
- **Avoid `host_key_checking = False` in Production**: Disabling SSH host key verification exposes the control plane to Man-in-the-Middle (MitM) attacks. Pre-populate `known_hosts` via `ssh-keyscan` or SSH Certificate Authorities (CA).
- **Least-Privilege `become`**: Prefer `become: true` at the *task* or *block* level rather than globally, and restrict `sudoers` commands where feasible.
- **Vault Discipline**: Never commit `.vault_pass` files to Git; use `chmod 0600` or CI/CD masked secret variables.
- **Template & `unsafe` Data**: Untrusted remote facts or user inputs passed into Jinja2 should be treated carefully; Ansible wraps module output in `AnsibleUnsafeText` to prevent recursive Jinja2 template injection.

---

## 13. Advanced Engineering

- **Performance Tuning**:
  - Enable `pipelining = True` and SSH `ControlPersist=60s` (cuts playbook runtime by 50–70%).
  - Tune `forks = 25..50` based on control node CPU/RAM.
  - Enable **Fact Caching** (`fact_caching = jsonfile` or `redis` with `fact_caching_timeout = 3600`) and set `gather_facts: smart` to avoid re-running `setup` across large fleets.
  - Consider **Mitogen** (where supported) to replace per-task Python process spawning with persistent forked Python workers over SSH.
- **Asynchronous Tasks (`async` & `poll`)**: For long-running operations (DB migrations, OS upgrades) that exceed SSH idle timeouts, run `async: 3600` and `poll: 15` (or `poll: 0` + `async_status` later).
- **Dynamic Inventory Plugins**: Replace static host files with cloud/CMDB plugins (`amazon.aws.aws_ec2`, `netbox.netbox.nb_inventory`) that query live infrastructure APIs and group hosts dynamically by tags/regions.

---

## 14. Practical Laboratories

### Lab G2.1: Idempotent Nginx Role + Vault + Deliberate Fault Injection

1. **Learning Objective**: Author an idempotent Ansible playbook with `group_vars`, Jinja2 templates, handlers, and Ansible Vault, then diagnose deliberate faults.
2. **Required Knowledge**: YAML, Jinja2, SSH keys, systemd.
3. **Required Environment**: Control node with `ansible-core` + `ansible-lint`; 1–2 Ubuntu/Debian or Rocky Linux containers/VMs with `sshd` and `python3`.
4. **System Topology**:
   ```mermaid
   flowchart LR
       C["Control Node (ansible-playbook)"] -->|"SSH TCP/22 (key auth)"| N1["web01 (10.20.0.11)"]
       C -->|"SSH TCP/22 (key auth)"| N2["web02 (10.20.0.12)"]
   ```
5. **Addressing & Naming Plan**: Group `webservers` (`web01`, `web02`).
6. **Initial Conditions**: SSH key authentication works for user `ansible` with passwordless `sudo`.
7. **Tasks**:
   - Create `inventory/hosts.yml` and `group_vars/webservers/vars.yml` + `group_vars/webservers/vault.yml` (encrypted with `ansible-vault`).
   - Write a playbook that installs `nginx`, deploys `/etc/nginx/conf.d/app.conf` via `ansible.builtin.template`, notifies a `Restart nginx` handler, and verifies HTTP 200 via `ansible.builtin.uri`.
   - Run `ansible-lint` and `ansible-playbook --check --diff`.
8. **Expected Behavior**: First run converges (`changed > 0`); second run reports `changed=0`.
9. **Verification Commands**:
   ```bash
   ansible-lint site.yml
   ansible-playbook -i inventory/hosts.yml site.yml --vault-password-file ~/.vault_pass
   ansible-playbook -i inventory/hosts.yml site.yml --vault-password-file ~/.vault_pass | grep 'changed=0'
   ```
10. **Failure Scenarios (Deliberate Fault Injection)**:
    - **Fault A**: Add a `shell: echo "managed" >> /etc/motd` task without `changed_when` or `lineinfile` → observe broken idempotency (`changed=1` every run).
    - **Fault B**: Place an unquoted `{{ app_port }}` at the start of a YAML value → observe YAML syntax error.
    - **Fault C**: Inject invalid nginx syntax into the `.j2` template → observe handler failure; add `validate: 'nginx -t -c %s'` or `block/rescue` to prevent breaking live traffic.
11. **Systematic Troubleshooting Guide**: Use `ansible-playbook -vvv`, `ansible-inventory --host web01`, and `nginx -t` on target.
12. **Cleanup and Recovery**: `rm -f ~/.vault_pass` and destroy lab containers/VMs.
13. **Further Experiments**: Add `molecule init scenario` using the Docker/Podman driver to automate idempotency and verification testing.

---

## 15. Assessment

| Level | Competency Question / Task | Expected Standard |
| :--- | :--- | :--- |
| **Level 1 (Foundational)** | Explain why Ansible is "agentless" and what two components *must* still exist on a Linux managed node. | Explains push-over-SSH architecture; identifies `sshd` and Python 3 (except for `raw` module). |
| **Level 2 (Practitioner)** | Write a task that deploys a template and restarts `sshd` *only* when the file changes, validating syntax before overwriting. | Uses `ansible.builtin.template` with `validate: '/usr/sbin/sshd -t -f %s'` and `notify: Restart sshd`. |
| **Level 3 (Intermediate)** | Explain variable precedence between `roles/foo/defaults/main.yml`, `group_vars/web.yml`, `roles/foo/vars/main.yml`, and `-e`. | Correctly orders: `defaults` < `group_vars` < `role vars` < `-e` (extra vars). |
| **Level 4 (Advanced)** | Design a zero-downtime rolling update playbook for 10 web servers behind a load balancer using `serial`, `pre_tasks`, `post_tasks`, and `block/rescue`. | Uses `serial: 2`, `delegate_to: localhost` (or LB) to drain/re-enable, and `rescue` to roll back on healthcheck failure. |
| **Level 5 (Expert)** | Diagnose a playbook taking 12 minutes across 200 hosts and optimize it without changing desired state. | Enables SSH `pipelining = True`, `ControlPersist`, increases `forks`, enables fact caching, and replaces per-item module loops with bulk package lists. |

---

## 16. References

1. **Ansible Documentation (`ansible-core`)** — https://docs.ansible.com/ansible/latest/
2. **Ansible Variable Precedence & Playbook Keywords** — https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_variables.html
3. **Ansible Vault Documentation** — https://docs.ansible.com/ansible/latest/vault_guide/index.html
4. **Ansible Lint Documentation** — https://ansible.readthedocs.io/projects/lint/
5. **Molecule Testing Framework** — https://ansible.readthedocs.io/projects/molecule/
6. **YAML 1.2.2 Specification** — https://yaml.org/spec/1.2.2/
7. **Jinja2 Template Designer Documentation** — https://jinja.palletsprojects.com/
8. **TOML v1.0.0 Specification** — https://toml.io/en/v1.0.0
