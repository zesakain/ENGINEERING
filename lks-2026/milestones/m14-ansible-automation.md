# Milestone 14: Ansible Infrastructure Automation & Deep YAML Grammar

- **Control Node:** `int-mail.nusantara.id` (`vmbr3=INT`)
- **Managed Node:** `web-02.nusantara.id` (`vmbr4=DMZ`)
- **Primary Lab OS:** Debian 12 (Bookworm)
- **Workspace:** `/opt/ansible/`
- **Prerequisite Milestones:** M01–M13 (DNS resolution for `web-02.nusantara.id` and `ansible.nusantara.id`, firewall allowing SSH `vmbr3=INT` $\rightarrow$ `vmbr4=DMZ`, SSH daemon running on `web-02`)

---

## A. Learning Objective

By the end of this milestone, you will establish **agentless configuration management** from control node `int-mail.nusantara.id` to managed node `web-02.nusantara.id` using **Ansible**. Specifically, you will:

1. Configure passwordless **SSH key authentication** (Ed25519) from `int-mail.nusantara.id` to `web-02.nusantara.id` and build an inventory at `/opt/ansible/inventory.ini`.
2. Master **YAML grammar** (indentation, mappings, sequences, scalars, quoting rules, and boolean pitfalls) to eliminate syntax and type-coercion bugs.
3. Author and run an idempotent playbook `/opt/ansible/01-users.yaml` that provisions `user1` through `user10` with home directories and the lab-only password `Skill39!` (SHA-512 crypt hash).
4. Author and run an idempotent playbook `/opt/ansible/02-web.yaml` that installs and enables **Nginx** on `web-02` and configures virtual host `ansible.nusantara.id` serving `"Hello from ansible.nusantara.id"`.
5. Prove **idempotency** (`changed=0` on second run) and validate outcomes via `ansible` ad-hoc commands, `ansible-playbook`, and `curl`.

---

## B. Prerequisites & Lab Context

| Component | Expected State | Verification |
| :--- | :--- | :--- |
| **Control Node (`int-mail`, `vmbr3=INT`)** | Debian 12 with `ansible` and `openssh-client` | `ansible --version` |
| **Managed Node (`web-02`, `vmbr4=DMZ`)** | Debian 12 with `openssh-server` and `python3` | `ssh root@web-02.nusantara.id python3 --version` |
| **DNS / Hosts** | `web-02.nusantara.id` and `ansible.nusantara.id` resolve to `web-02`'s IP | `dig +short web-02.nusantara.id ansible.nusantara.id` |
| **Privilege Escalation** | `ansible_user` can run privileged tasks (e.g., `root` or sudo-enabled admin user) | `ssh root@web-02.nusantara.id id` |

---

## C. Core Concepts & Protocol Fundamentals

### Progressive Mental Model: From Imperative Scripts to Declarative State
1. **Level 1 (Desired State vs. Imperative Steps):** An imperative Bash script says *"run `useradd user1`"*—which crashes with exit code `9` if `user1` already exists. A declarative Ansible task says *"ensure `user1` is `present` with shell `/bin/bash`"*—Ansible inspects current state first and acts **only** if drift exists.
2. **Level 2 (Agentless Push over SSH):** Unlike Puppet or Chef (which require persistent agents on managed nodes), Ansible compiles playbooks on `int-mail` (`vmbr3=INT`) into self-contained Python scripts, copies them over SFTP/SSH to `/tmp/.ansible/tmp/...` on `web-02` (`vmbr4=DMZ`), executes them with `python3`, parses JSON stdout, and deletes the temporary files.
3. **Level 3 (True Mathematical Idempotency):** An operation $f$ is **idempotent** if $f(f(x)) = f(x)$. Running `01-users.yaml` on a fresh `web-02` reports `changed=10`; running it a **second time** must report **`changed=0`**.
   - **Hash Salt Pitfall:** Computing `{{ 'Skill39!' | password_hash('sha512') }}` *without* a fixed salt generates a random salt every run. With `update_password: always` (default), Ansible overwrites `/etc/shadow` on every run (`changed=10` forever!). Using a deterministic salt (`'Lks2026Salt'`) **and** `update_password: on_create` guarantees `changed=0`.

### 1. Engineering Trade-Off: Declarative Ansible vs. Imperative Bash vs. Agent-Based (Puppet/Chef)
| Dimension | Imperative Bash Scripts | Declarative Ansible (**Chosen**) | Agent-Based (Puppet / Chef) |
| :--- | :--- | :--- | :--- |
| **Managed Node Requirement** | SSH + Bash | SSH + `python3` (zero daemon/agent) | Persistent agent daemon + PKI certs |
| **Idempotency** | Manual `if ! id user1; then ...` boilerplate | Built into modules (`state: present`) | Built into resource providers |
| **Change Auditing** | No native `--check --diff` | Native `--check --diff` dry-run | `--noop` dry-run |
| **Failure Mode** | Continues or aborts mid-script unpredictably | Stops per-host on first failed task (`failed=1`) | Eventual consistency on next agent poll |

### 2. Deep YAML Grammar Lesson
YAML (*YAML Ain't Markup Language*) is whitespace-sensitive and type-inferring. Almost all beginner playbook failures stem from six grammar rules:

1. **Indentation (Spaces Only, Never Tabs):**
   - Tabs (`\t`) are **illegal** for indentation in YAML and cause an immediate parser error.
   - Use **2 spaces** per nesting level consistently within a block.
2. **Mappings (Key-Value Pairs):**
   - Syntax: `key: value` — the colon **must** be followed by at least one space (or newline for a nested mapping).
   - `name:Create user` (no space) is parsed as a single string, **not** a key-value pair!
3. **Sequences (Lists):**
   - Block style uses `- ` (hyphen + space):
     ```yaml
     packages:
       - nginx
       - python3
     ```
   - Flow style (JSON-like): `packages: [nginx, python3]`.
4. **Scalars & Quoting Rules:**
   - **Plain (unquoted):** `name: web-02` — convenient, **but dangerous** when values contain `: ` (colon + space), `#`, `{ }`, `[ ]`, `*`, `&`, `!` (YAML tag!), `@`, `%`, or leading `0` (octal risk in YAML 1.1 like `mode: 0644`!).
   - **Always quote file modes** (`mode: '0644'`) so YAML does not parse `0644` as an integer!
   - **Single quotes (`'...'`):** Literal string; no escape sequences (`\n` stays `\n`, `!` stays `!`). To include a literal `'`, double it (`''`).
   - **Double quotes (`"..."`):** Interprets escapes (`\n`, `\"`, `\\`). Required when embedding Jinja2 or escape sequences.
   - **Block Scalars:** `|` (**Literal**) preserves newlines verbatim (ideal for Nginx configs); `>` (**Folded**) folds single newlines into spaces.
5. **Boolean Pitfalls (YAML 1.1 vs. YAML 1.2 — "The Norway Problem"):**
   - Ansible's PyYAML parser follows **YAML 1.1**, where **all** of these unquoted tokens become booleans: `yes`, `no`, `true`, `false`, `on`, `off`, `y`, `n`, `YES`, `NO`, `ON`, `OFF`.
   - Always use lowercase `true` / `false` for booleans, and quote any string literal that could look like a boolean (`'NO'`).
6. **Document Markers & Comments:**
   - `---` marks the start of a YAML document; `...` optionally marks the end.
   - `#` starts a comment (must be preceded by whitespace if inline: `state: present # install`).

---

## D. Architecture & Data Flow

```mermaid
flowchart LR
    Control["int-mail.nusantara.id (Control Node, vmbr3=INT)\n/opt/ansible/inventory.ini\n01-users.yaml, 02-web.yaml"] -->|"SSH + Ed25519 Key\n(Python3 JSON over SFTP/SSH)"| Managed["web-02.nusantara.id (Managed Node, vmbr4=DMZ)\n/home/user1..10\nNginx :80 (ansible.nusantara.id)"]
    Client["Test Client (curl)"] -->|"HTTP GET http://ansible.nusantara.id"| Managed
```

---

## E. Dependencies & Package Inventory

| Host | Package (Debian 12) | Purpose |
| :--- | :--- | :--- |
| `int-mail` (Control) | `ansible` (or `ansible-core`) | Ansible engine, CLI (`ansible`, `ansible-playbook`, `ansible-inventory`) |
| `int-mail` (Control) | `openssh-client` | `ssh`, `ssh-keygen`, `ssh-copy-id` |
| `int-mail` (Control) | `whois` (optional, provides `mkpasswd`) or `python3` | Generate SHA-512 password hashes (`$6$...`) |
| `web-02` (Managed) | `openssh-server` | Accepts SSH connections from `int-mail` |
| `web-02` (Managed) | `python3` | Executes Ansible Python modules on the target |
| `web-02` (Managed) | `nginx` (installed by `02-web.yaml`) | Serves `ansible.nusantara.id` |

---

## F. Filesystem Layout & Permissions

| Path (Control Node `int-mail`) | Owner : Group | Mode | Purpose |
| :--- | :--- | :--- | :--- |
| `/opt/ansible/` | `root:root` (or `lux:lux`) | `0755` | Project root for inventory and playbooks |
| `/opt/ansible/ansible.cfg` | `root:root` | `0644` | Sets default `inventory = /opt/ansible/inventory.ini` |
| `/opt/ansible/inventory.ini` | `root:root` | `0644` | Defines `[web]` group and `web-02.nusantara.id` |
| `/opt/ansible/01-users.yaml` | `root:root` | `0644` | Idempotent user provisioning playbook |
| `/opt/ansible/02-web.yaml` | `root:root` | `0644` | Idempotent Nginx vhost playbook |
| `~/.ssh/id_ed25519` | `<user>:<user>` | `0600` | Private SSH key on `int-mail` (never world/group readable!) |
| `~/.ssh/id_ed25519.pub` | `<user>:<user>` | `0644` | Public key copied to `web-02:~/.ssh/authorized_keys` |

---

## G. Command Anatomy

Primary commands `ansible` and `ansible-playbook` are analyzed below using the **10-part Command Pedagogy (A–J)**. (For SSH key setup, `ssh-keygen -t ed25519 -N "" -f ~/.ssh/id_ed25519` and `ssh-copy-id -i ~/.ssh/id_ed25519.pub root@web-02.nusantara.id` establish the underlying transport.)

### Command 1: `ansible` — Ad-Hoc Connectivity & Module Execution

#### A. Problem & Motivation
Before running a multi-task playbook, an engineer must verify that Ansible's inventory, SSH key authentication, `ansible_user`, and remote `python3` interpreter all work together. `ansible` executes a single module ad-hoc without writing a YAML file.

#### B. Command Identity
- **Binary:** `/usr/bin/ansible` (package `ansible-core` / `ansible`)
- **Role:** Ad-hoc single-task runner against inventory host patterns.

#### C. Syntax Grammar
```text
ansible [-i <inventory>] <host-pattern> -m <module-fqcn> [-a "<module-args>"] [-vvv]
```

#### D. Token-by-Token Explanation
```bash
ansible -i /opt/ansible/inventory.ini all -m ansible.builtin.ping
```
| Token | Role | Mechanism / Meaning |
| :--- | :--- | :--- |
| `ansible` | Binary | Invokes `/usr/bin/ansible`. |
| `-i /opt/ansible/inventory.ini` | Inventory Option | Explicitly selects the inventory file (overrides `ansible.cfg` if needed). |
| `all` | Host Pattern | Targets every host defined in the inventory (or use `web` to target only `[web]`). |
| `-m ansible.builtin.ping` | Module Flag | Runs Ansible's `ping` module (FQCN). **Not ICMP ping!** Connects over SSH, uploads a tiny Python script, executes it with `python3`, and expects `"ping": "pong"`. |

#### E. Engineering Decision Analysis
- **Why `ansible.builtin.ping` instead of `ping web-02`?** ICMP `ping` only tests Layer 3 reachability; `ansible.builtin.ping` proves Layer 7 SSH auth, SFTP file transfer, and remote `python3` execution in one shot.
- **Why FQCN (`ansible.builtin.ping`)?** Fully Qualified Collection Names prevent namespace collisions with third-party collections.

#### F. I/O Semantics
- **stdin:** Not read (unless `--ask-pass` / `--ask-become-pass` prompts).
- **stdout:** Prints color-coded JSON status per host (`web-02.nusantara.id | SUCCESS => { "changed": false, "ping": "pong" }`).
- **stderr:** Prints SSH or inventory parse warnings.
- **Exit Codes:** `0` = all hosts succeeded; `2` = one or more tasks failed; `4` = host unreachable over SSH.

#### G. Reproducible Execution & Observation
```bash
ansible -i /opt/ansible/inventory.ini all -m ansible.builtin.ping
```
Expected: `SUCCESS => { "changed": false, "ping": "pong" }`.

#### H. Variations & Counterexamples
- **Ad-hoc Verification Shell:** `ansible -i /opt/ansible/inventory.ini web -m ansible.builtin.shell -a "getent passwd user1 user10"`
- **Counterexample (`-a "rm ..."` without `-m`):** Omitting `-m` defaults to `ansible.builtin.command`, which does not interpret shell pipes `|` or `&&` (use `-m ansible.builtin.shell` when pipes are needed).

#### I. Verification & Troubleshooting
- Add `-vvv` to inspect the exact `ssh` command line, ControlPersist socket, and Python interpreter path if a host returns `UNREACHABLE!`.

#### J. Discovery & Transfer
- `man 1 ansible`, `ansible-doc ansible.builtin.ping`.

---

### Command 2: `ansible-playbook` — Validate, Dry-Run, and Execute Playbooks

#### A. Problem & Motivation
Running an untested playbook directly against production hosts risks partial failure or unintended file overwrites. `ansible-playbook` provides progressive safety gates: `--syntax-check` (offline YAML/keyword validation), `--check --diff` (remote dry-run with line diffs), and full idempotent execution.

#### B. Command Identity
- **Binary:** `/usr/bin/ansible-playbook` (package `ansible-core` / `ansible`)
- **Role:** Orchestrates ordered plays, tasks, loops, and notified handlers across inventory groups.

#### C. Syntax Grammar
```text
ansible-playbook [-i <inventory>] [--syntax-check] [--check] [--diff] [-v] <playbook.yaml>
```

#### D. Token-by-Token Explanation
```bash
ansible-playbook -i /opt/ansible/inventory.ini --check --diff /opt/ansible/02-web.yaml
```
| Token | Role | Mechanism / Meaning |
| :--- | :--- | :--- |
| `ansible-playbook` | Binary | Invokes `/usr/bin/ansible-playbook`. |
| `-i /opt/ansible/inventory.ini` | Inventory Option | Loads host groups and `[web:vars]`. |
| `--check` | Dry-Run Flag | Connects to `web-02` and evaluates modules in check mode without mutating disk/packages/services. |
| `--diff` | Diff Flag | Prints unified before/after diffs for file modules (`copy`, `template`). |
| `/opt/ansible/02-web.yaml` | Playbook Path | YAML file containing plays, tasks, and handlers. |

#### E. Engineering Decision Analysis
- **Three-Stage Workflow (`--syntax-check` $\rightarrow$ `--check --diff` $\rightarrow$ apply $\rightarrow$ re-apply):** Catches YAML typos locally before any SSH connection, previews changes before applying, and proves `changed=0` idempotency on the second run.

#### F. I/O Semantics
- **stdout:** Prints `PLAY [...]`, `TASK [...]` (`ok`, `changed`, `skipping`, `fatal`), `RUNNING HANDLER [...]`, and `PLAY RECAP` (`ok=N changed=M unreachable=0 failed=0`).
- **stderr:** Prints YAML parser tracebacks or deprecation warnings.
- **Exit Codes:** `0` = success (`failed=0`, `unreachable=0`); `1` = error; `2` = task failed; `4` = unreachable; `99` = interrupted.

#### G. Reproducible Execution & Observation
```bash
ansible-playbook -i /opt/ansible/inventory.ini --syntax-check /opt/ansible/01-users.yaml
ansible-playbook -i /opt/ansible/inventory.ini /opt/ansible/01-users.yaml
ansible-playbook -i /opt/ansible/inventory.ini /opt/ansible/01-users.yaml
```
Observe `changed=1` (or `changed=10` items) on the first run and `changed=0` on the second run.

#### H. Variations & Counterexamples
- **Limit to One Host:** `ansible-playbook -l web-02.nusantara.id 02-web.yaml`.
- **Counterexample (`--check` with un-created dependencies):** In `02-web.yaml`, `--check` on a brand-new host may fail on `service: name=nginx state=started` because `apt: name=nginx` was also simulated and did not actually install `/lib/systemd/system/nginx.service`.

#### I. Verification & Troubleshooting
- Run with `-v` or `-vv` when a task unexpectedly reports `changed` on the second run—it prints the exact attribute that drifted.

#### J. Discovery & Transfer
- `man 1 ansible-playbook`, `ansible-doc ansible.builtin.user`, `ansible-doc ansible.builtin.copy`.

---

## H. Configuration Anatomy

Ansible uses **INI** for `inventory.ini` / `ansible.cfg` and **YAML + Jinja2** for playbooks (`01-users.yaml`, `02-web.yaml`).

### 1. Character-Level Grammar

#### A. `/opt/ansible/inventory.ini` & `ansible.cfg` (INI Format)
| Character / Token | Syntax Role | Behavior & Common Pitfalls |
| :--- | :--- | :--- |
| `[group]` | Section Header | Defines a host group (`[web]`) or config section (`[defaults]`). |
| `[group:vars]` | Group Variables Header | `:vars` suffix attaches variables (`ansible_user=root`) to every host in `[group]`. |
| `=` | Key-Value Separator | Assigns INI variables (`ansible_user=root`). Spaces around `=` are allowed in `ansible.cfg`, **not** around inline host variables in `inventory.ini` (`web-02 ansible_host=10.0.2.12`). |
| `#` or `;` | Comment | Ignores rest of line. |

#### B. Playbook YAML (`01-users.yaml`, `02-web.yaml`)
| Character / Token | Syntax Role | Behavior & Common Pitfalls |
| :--- | :--- | :--- |
| `---` and `...` | Document Markers | `---` starts the YAML stream; `...` optionally ends it. |
| `  ` (2 spaces) | Indentation | Defines hierarchy. **Tabs (`\t`) are strictly illegal** and abort parsing immediately. |
| `:` + space | Mapping Separator | Separates key from value (`hosts: web`). Missing the trailing space (`hosts:web`) makes it a plain string! |
| `- ` | Sequence Item | Denotes a list element (each play in the file, each task in `tasks:`). |
| `\|` vs. `>` | Block Scalars | `\|` preserves every newline verbatim (mandatory for Nginx `server { ... }` blocks); `>` folds newlines into spaces. |
| `'...'` vs. `"..."` | String Quotes | `'Skill39!'` protects `!` and `$`; `'0644'` prevents YAML 1.1 from turning leading-zero octal into an integer! `"..."` is used around `"{{ ... }}"` Jinja2 expressions. |
| `{{ ... }}` | Jinja2 Expression | Evaluates variables/filters (`{{ 'Skill39!' | password_hash('sha512', 'Lks2026Salt') }}`). When a YAML value *starts* with `{{`, you **must** quote the entire string (`"{{ ... }}"`), otherwise YAML parses `{` as a flow mapping! |
| `#` | Inline Comment | Must be preceded by whitespace (`state: present # ok`; `state: present#notacomment` is a literal string!). |

### 2. Semantic Level: Parser Lifecycle, Scope, Precedence & Validation
1. **Three-Stage Parser Lifecycle:**
   - **Stage 1 (PyYAML):** Parses `01-users.yaml` into Python dicts/lists (where unquoted `0644` or `NO` gets coerced if unquoted).
   - **Stage 2 (Jinja2):** Lazy-evaluates `{{ ... }}` expressions per task/host just before module execution.
   - **Stage 3 (Module Execution):** Serializes task args to JSON, transfers to `web-02`, runs under `python3`, and returns JSON (`changed`, `failed`, `msg`).
2. **Variable Precedence (Simplified):** Extra vars (`-e`) > Task `vars:` > Play `vars:` > Inventory `[group:vars]` > Role defaults.
3. **Handlers Scope:** `handlers:` run **once at the end of a play**, and **only** if at least one task with a matching `notify: Reload nginx` string reported `changed`.
4. **Validation:** `ansible-playbook --syntax-check` validates Stage 1 (YAML + Ansible keywords) offline without touching `web-02`.

##### Directive-by-Directive Engineering Breakdown (Ansible Automation)

1. **`inventory.ini`: `[web]`, `web-02 ansible_host=10.0.2.12`, `[web:vars]`**
   - **What it controls:** Target host registry and connection parameters.
   - **Parameter breakdown:**
     - `[web]`: Group identifier aggregating backend web servers.
     - `ansible_host=10.0.2.12`: The destination IP address used by the SSH transport layer, decoupled from the logical inventory alias `web-02`.
     - `[web:vars]`: Variables inherited by all members of `[web]`. Setting `ansible_user=root` and `ansible_ssh_private_key_file=...` enforces non-interactive automated SSH key authentication.

2. **`ansible.cfg`: `host_key_checking = False`**
   - **What it controls:** SSH known-hosts verification.
   - **Operational meaning:** In competition environments where virtual machines are reprovisioned dynamically with new SSH host keys, setting `host_key_checking = False` prevents playbooks from hanging indefinitely awaiting interactive `(yes/no)` finger-print prompts.

3. **`ansible.builtin.user` (`01-users.yaml`)**
   - **Parameters:**
     - `name: lksuser`: Target UNIX user account.
     - `groups: sudo` & `append: yes`: The `append: yes` flag is **mandatory** for idempotency. Without `append: yes`, Ansible replaces the user's existing supplementary groups, inadvertently stripping required access!
     - `password: "{{ 'Skill39!' | password_hash('sha512', 'Lks2026Salt') }}"`: Passes an RFC 5114 salted SHA-512 crypt hash.
     - `update_password: on_create`: **THE IDEMPOTENCY KEYSTONE:** If left at the default `update_password: always`, Ansible re-computes the hash on every execution, compares it to the shadow database, and triggers `changed: true` every time! Setting `update_password: on_create` ensures that subsequent playbook runs report `changed: 0`, guaranteeing 100% idempotency grading scores.

4. **`ansible.builtin.apt` (`02-web.yaml`)**
   - **What it controls:** Debian package state enforcement.
   - **Parameters:**
     - `name: nginx`: Package identifier.
     - `state: present`: Installs Nginx if missing; if already installed at the current version, exits cleanly with `changed: false`.
     - `update_cache: yes`: Synchronizes APT repository lists prior to package verification.

5. **`ansible.builtin.copy` & `notify: Reload nginx`**
   - **What it controls:** Atomic file deployment and event signaling.
   - **Atomic transfer mechanics:** Writes to a temporary file on `web-02` first, computes MD5/SHA checksums, and replaces `/var/www/html/index.html` only if contents differ.
   - **Handler decoupling:** If the file is already up-to-date, `changed: false` is returned and the `Reload nginx` handler is never invoked, preventing unnecessary daemon disruptions.

6. **`handlers:` & `ansible.builtin.systemd`**
   - **What it controls:** Deferred post-execution service actions.
   - **Execution semantics:** Handlers run **once** at the very end of the play, regardless of how many individual tasks notified them. Using `state: reloaded` sends a `SIGHUP` signal to reload configuration without dropping in-flight TCP connections.

---

#### Meaningful Variations & Troubleshooting

- **Check Mode (`--check`):** Run `ansible-playbook -i inventory.ini playbook.yaml --check` to simulate changes without altering target filesystems.
- **Limiting Playbook Scope:** Target individual nodes with `--limit web-02`.

| Misconfiguration Pattern | Failure Type | Observable Error / Diagnostic Symptom | Root Cause & Exact Fix |
| :--- | :--- | :--- | :--- |
| Tab character in YAML file | YAML Parse Error | `yaml.scanner.ScannerError: while scanning for the next token found character '\t' that cannot start any token` | Tab key used for indentation. Fix: Replace all `\t` with exactly 2 or 4 spaces. |
| Omitted `update_password: on_create` | Idempotency Failure | Playbook reports `changed=1` on every run; 0 points awarded on automation idempotency check. | Default `always` re-hashes shadow password. Fix: Add `update_password: on_create` to `ansible.builtin.user`. |
| Unquoted Jinja2 starting bracket | Syntax Error | `yaml.parser.ParserError: while parsing a block mapping ... did not find expected key` | Value started with unquoted `{{`. Fix: Wrap the entire value in double quotes: `"{{ ... }}"`. |
| SSH Key permission too open | SSH Permission Refusal | `Load key "/opt/ansible/.ssh/id_rsa": bad permissions` | Private key file world-readable. Fix: `chmod 600 /opt/ansible/.ssh/id_rsa`. |

---

## I. Guided Implementation

### Lesson 1: SSH Key Setup & `/opt/ansible/inventory.ini`
On `int-mail.nusantara.id` (`vmbr3=INT`):
```bash
ssh-keygen -t ed25519 -N "" -f ~/.ssh/id_ed25519
ssh-copy-id -i ~/.ssh/id_ed25519.pub root@web-02.nusantara.id
```
Install Ansible and create `/opt/ansible/`:
```bash
sudo apt-get update && sudo apt-get install -y ansible whois
sudo mkdir -p /opt/ansible
sudo chown -R "$(id -u):$(id -g)" /opt/ansible
```
Create `/opt/ansible/inventory.ini`:
```ini
[web]
web-02.nusantara.id

[web:vars]
ansible_user=root
ansible_python_interpreter=/usr/bin/python3
```
Create `/opt/ansible/ansible.cfg`:
```ini
[defaults]
inventory = /opt/ansible/inventory.ini
host_key_checking = False
```
Test connectivity:
```bash
ansible -i /opt/ansible/inventory.ini web -m ansible.builtin.ping
```

### Lesson 2: Create `/opt/ansible/01-users.yaml` (`user1`..`user10`, `Skill39!`)
First, understand how the SHA-512 hash is generated for the lab-only password `Skill39!`:
```bash
python3 -c 'import crypt; print(crypt.crypt("Skill39!", crypt.mksalt(crypt.METHOD_SHA512)))'
```
Now write `/opt/ansible/01-users.yaml` using `ansible.builtin.user` with `loop: "{{ range(1, 11) | list }}"` and `update_password: on_create` for strict idempotency:
```yaml
---
- name: Provision lab users user1 through user10 on web-02
  hosts: web
  become: true
  vars:
    lab_password_hash: "{{ 'Skill39!' | password_hash('sha512', 'Lks2026Salt') }}"

  tasks:
    - name: Ensure user1..user10 exist with home directories and SHA-512 password
      ansible.builtin.user:
        name: "user{{ item }}"
        shell: /bin/bash
        create_home: true
        password: "{{ lab_password_hash }}"
        update_password: on_create
        state: present
      loop: "{{ range(1, 11) | list }}"
...
```
*(Notice `'Skill39!'` is single-quoted so `!` is never interpreted, and `Lks2026Salt` + `update_password: on_create` ensures `changed=0` on every subsequent run!)*

Run twice to verify idempotency:
```bash
ansible-playbook -i /opt/ansible/inventory.ini --syntax-check /opt/ansible/01-users.yaml
ansible-playbook -i /opt/ansible/inventory.ini /opt/ansible/01-users.yaml
ansible-playbook -i /opt/ansible/inventory.ini /opt/ansible/01-users.yaml
```

### Lesson 3: Create `/opt/ansible/02-web.yaml` (Nginx + `ansible.nusantara.id`)
Create `/opt/ansible/02-web.yaml`:
```yaml
---
- name: Install Nginx and configure ansible.nusantara.id vhost
  hosts: web
  become: true

  tasks:
    - name: Install nginx package
      ansible.builtin.apt:
        name: nginx
        state: present
        update_cache: true
        cache_valid_time: 3600

    - name: Ensure nginx service is enabled and running
      ansible.builtin.service:
        name: nginx
        enabled: true
        state: started

    - name: Create web root for ansible.nusantara.id
      ansible.builtin.file:
        path: /var/www/ansible.nusantara.id
        state: directory
        owner: www-data
        group: www-data
        mode: '0755'

    - name: Deploy index.html for ansible.nusantara.id
      ansible.builtin.copy:
        dest: /var/www/ansible.nusantara.id/index.html
        content: "Hello from ansible.nusantara.id\n"
        owner: www-data
        group: www-data
        mode: '0644'

    - name: Deploy Nginx virtual host configuration
      ansible.builtin.copy:
        dest: /etc/nginx/sites-available/ansible.nusantara.id.conf
        owner: root
        group: root
        mode: '0644'
        content: |
          server {
              listen 80;
              server_name ansible.nusantara.id;

              root /var/www/ansible.nusantara.id;
              index index.html;

              location / {
                  try_files $uri $uri/ =404;
              }
          }
      notify: Reload nginx

    - name: Enable ansible.nusantara.id virtual host
      ansible.builtin.file:
        src: /etc/nginx/sites-available/ansible.nusantara.id.conf
        dest: /etc/nginx/sites-enabled/ansible.nusantara.id.conf
        state: link
      notify: Reload nginx

  handlers:
    - name: Reload nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
...
```
Run twice to verify idempotency:
```bash
ansible-playbook -i /opt/ansible/inventory.ini --syntax-check /opt/ansible/02-web.yaml
ansible-playbook -i /opt/ansible/inventory.ini /opt/ansible/02-web.yaml
ansible-playbook -i /opt/ansible/inventory.ini /opt/ansible/02-web.yaml
```

---

## J. Verification & Validation

1. **Idempotency Proof:** Both playbooks report `changed=0 failed=0` on the second run.
2. **Verify `user1`..`user10` on `web-02`:**
   ```bash
   ansible -i /opt/ansible/inventory.ini web -m ansible.builtin.shell \
     -a "getent passwd user1 user5 user10 && ls -ld /home/user1 /home/user10"
   ```
   Test password login (`Skill39!`) for `user1` on `web-02` (e.g., `su - user1` or `ssh user1@web-02.nusantara.id`).
3. **Verify Nginx & Vhost Response:**
   ```bash
   curl -s http://ansible.nusantara.id/
   # Expected: Hello from ansible.nusantara.id
   ```
   *(If `ansible.nusantara.id` is not yet in DNS, test with `curl -H "Host: ansible.nusantara.id" http://web-02.nusantara.id/`.)*

---

## K. Failure Injection

1. **Fault 1 — YAML Tab Indentation Error:**
   Insert a literal tab before `state: present` in `01-users.yaml` and run `--syntax-check`. Observe `ERROR! We were unable to read either as JSON nor YAML ... found character '\t' that cannot start any token`. Fix with spaces.
2. **Fault 2 — Unquoted Octal Mode (`mode: 0644` vs `mode: '0644'`):**
   Note how YAML 1.1 converts unquoted `0644` to integer `420` (which happens to equal `0o644`, whereas `0755` becomes `493`, and `0800` fails). Always quote modes as `'0644'`.
3. **Fault 3 — Broken Nginx Syntax in `02-web.yaml`:**
   Omit a semicolon `;` in the Nginx `content: |` block and run the playbook. Observe `Reload nginx` handler failing with `nginx -t` error; fix the semicolon and re-run.

---

## L. Troubleshooting

### Structured 10-Step Engineering Diagnostic Method
1. **Define Symptom:** SSH auth failure, YAML syntax error, Python interpreter missing, or non-idempotent `changed` count.
2. **Test Raw SSH:** `ssh -v root@web-02.nusantara.id true`.
3. **Test Ansible Ping:** `ansible -i /opt/ansible/inventory.ini all -m ansible.builtin.ping -vvv`.
4. **Check YAML Syntax:** `ansible-playbook --syntax-check <playbook>.yaml`.
5. **Run Dry-Run Diff:** `ansible-playbook --check --diff <playbook>.yaml`.
6. **Check Python3 on Target:** `ssh root@web-02.nusantara.id which python3`.
7. **Inspect Idempotency:** Re-run with `-v` to see *which* task reported `changed`.
8. **Check Managed Service Logs:** `ssh root@web-02.nusantara.id journalctl -u nginx -n 30`.
9. **Verify Handler Execution:** Confirm `notify:` name matches `handlers: - name:` character-for-character.
10. **Verify DNS / Host Header:** `curl -i http://ansible.nusantara.id/`.

### Common Failure Modes
| Error | Root Cause | Resolution |
| :--- | :--- | :--- |
| `Permission denied (publickey,password)` | `ssh-copy-id` not run or wrong `ansible_user` | Run `ssh-copy-id` and verify `inventory.ini` |
| `ERROR! Syntax Error while loading YAML` | Tab indentation, missing space after `:`, or unquoted `:` / `!` | Fix spaces and quote strings |
| `01-users.yaml` reports `changed=10` every run | Random salt in `password_hash` with `update_password: always` | Use `update_password: on_create` and fixed salt |

---

## M. Knowledge Check

1. *(Level 1 — Recall)* Why does Ansible not require an agent daemon running on `web-02.nusantara.id`?
2. *(Level 2 — Comprehension)* Explain the difference between YAML block scalars `|` (literal) and `>` (folded), and why `|` is used for Nginx configuration blocks.
3. *(Level 3 — Application)* Write an idempotent `ansible.builtin.user` task snippet that creates `user1`..`user10` with `/bin/bash`, home directories, and a SHA-512 password hash.
4. *(Level 4 — Analysis)* A playbook sets `country: NO` (unquoted) and `mode: 0644` (unquoted). Explain what YAML 1.1 actually passes to Ansible for both values.
5. *(Level 5 — Synthesis)* Why did `01-users.yaml` report `changed=10` on every run before adding `update_password: on_create` or a fixed salt, and how does `update_password: on_create` change the behavior if a user already exists with a different password?

---

## N. Practical Challenge

Extend `/opt/ansible/02-web.yaml` (without breaking idempotency) to:
1. Validate Nginx configuration **before** reloading by running `nginx -t` or using `validate` / a `command` check.
2. Disable `/etc/nginx/sites-enabled/default` (`state: absent`, notifying `Reload nginx`).
3. Verify that running the updated playbook twice results in `changed=0` on the second run and `curl -s http://ansible.nusantara.id/` returns `"Hello from ansible.nusantara.id"`.

---

## O. Acceptance Criteria

- [ ] Passwordless SSH works from `int-mail.nusantara.id` to `web-02.nusantara.id` (`ansible all -m ansible.builtin.ping` returns `SUCCESS`).
- [ ] `/opt/ansible/inventory.ini` defines `web-02.nusantara.id`.
- [ ] `/opt/ansible/01-users.yaml` passes `--syntax-check`, creates `user1`..`user10` with home dirs and `Skill39!` hash, and reports `changed=0` on the second run.
- [ ] `/opt/ansible/02-web.yaml` passes `--syntax-check`, installs/enables Nginx on `web-02`, serves `"Hello from ansible.nusantara.id"` on `ansible.nusantara.id`, and reports `changed=0` on the second run.
- [ ] `curl -s http://ansible.nusantara.id/` returns `Hello from ansible.nusantara.id`.

---

## P. Further Reading

- **YAML 1.2 Specification:** [https://yaml.org/spec/1.2.2/](https://yaml.org/spec/1.2.2/)
- **Ansible Official Documentation:** *YAML Syntax, User Module, Apt Module, Service Module* — [https://docs.ansible.com/ansible/latest/](https://docs.ansible.com/ansible/latest/)
- **Debian 12 Man Pages:** `man 1 ssh-keygen`, `man 1 ssh-copy-id`, `man 1 ansible-playbook`
