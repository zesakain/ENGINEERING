# Milestone 14: Ansible Infrastructure Automation & Deep YAML Grammar

- **Control Node:** `int-mail.nusantara.id`
- **Managed Node:** `web-02.nusantara.id`
- **Primary Lab OS:** Debian 12 (Bookworm)
- **Workspace:** `/opt/ansible/`
- **Prerequisite Milestones:** M01–M13 (DNS resolution for `web-02.nusantara.id` and `ansible.nusantara.id`, SSH daemon running on `web-02`)

---

## A. Learning Objective

By the end of this milestone, you will establish **agentless configuration management** from control node `int-mail.nusantara.id` to managed node `web-02.nusantara.id` using **Ansible**. Specifically, you will:

1. Configure passwordless **SSH key authentication** (Ed25519) from `int-mail.nusantara.id` to `web-02.nusantara.id` and build an inventory at `/opt/ansible/inventory.ini`.
2. Master **YAML grammar** (indentation, mappings, sequences, scalars, quoting rules, and boolean pitfalls) to eliminate syntax and type-coercion bugs.
3. Author and run an idempotent playbook `/opt/ansible/01-users.yaml` that provisions `user1` through `user10` with home directories and the lab-only password `Skill39!` (SHA-512 crypt hash).
4. Author and run an idempotent playbook `/opt/ansible/02-web.yaml` that installs and enables **Nginx** on `web-02` and configures virtual host `ansible.nusantara.id` serving `"Hello from ansible.nusantara.id"`.
5. Prove **idempotency** (`changed=0` on second run) and validate outcomes via `ansible` ad-hoc commands and `curl`.

---

## B. Prerequisites & Lab Context

| Component | Expected State | Verification |
| :--- | :--- | :--- |
| **Control Node (`int-mail`)** | Debian 12 with `ansible` and `openssh-client` | `ansible --version` |
| **Managed Node (`web-02`)** | Debian 12 with `openssh-server` and `python3` | `ssh root@web-02.nusantara.id python3 --version` |
| **DNS / Hosts** | `web-02.nusantara.id` and `ansible.nusantara.id` resolve to `web-02`'s IP | `dig +short web-02.nusantara.id ansible.nusantara.id` |
| **Privilege Escalation** | `ansible_user` can run privileged tasks (e.g., `root` or sudo-enabled admin user) | `ssh root@web-02.nusantara.id id` |

---

## C. Core Concepts & Protocol Fundamentals

### 1. Agentless Push Architecture
Unlike Puppet or Chef (which require persistent agents on managed nodes), Ansible uses a **push model over SSH**:
- The **Control Node** (`int-mail`) compiles playbooks into Python module scripts, copies them over SFTP/SSH to `/tmp/.ansible/tmp/...` on the **Managed Node** (`web-02`), executes them with `python3`, parses JSON stdout, and cleans up temporary files.

### 2. Idempotency
An operation $f$ is **idempotent** if $f(f(x)) = f(x)$:
- Running `01-users.yaml` on a fresh `web-02` reports `changed=10` (or `changed>0`).
- Running `01-users.yaml` a **second time** with no configuration drift must report **`changed=0`**.
- **Hash Salt Pitfall:** If you compute `{{ 'Skill39!' | password_hash('sha512') }}` *without* a fixed salt, Ansible generates a random salt on every run. With `update_password: always` (the default), Ansible would overwrite `/etc/shadow` on every run (`changed=10` forever!). Setting **`update_password: on_create`** (or passing a deterministic salt) preserves true idempotency.

### 3. Deep YAML Grammar Lesson
YAML (*YAML Ain't Markup Language*) is whitespace-sensitive and type-inferring. Almost all beginner playbook failures stem from five grammar rules:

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
   - **Plain (unquoted):** `name: web-02` — convenient, **but dangerous** when values contain special characters:
     - `: ` (colon + space), `#` (comment), `{ }`, `[ ]`, `*`, `&`, `!` (YAML tag!), `@`, `%`, or leading `0` (octal risk in YAML 1.1 like `mode: 0644`!).
     - **Always quote file modes** (`mode: '0644'`) so YAML does not parse `0644` as an integer!
     - **Single quotes (`'...'`):** Literal string; no escape sequences (`\n` stays `\n`, `!` stays `!`). To include a literal `'`, double it (`''`).
     - **Double quotes (`"..."`):** Interprets escapes (`\n`, `\"`, `\\`). Required when embedding Jinja2 or escape sequences.
   - **Block Scalars (Multi-line strings):**
     - `|` (**Literal**): Preserves newlines verbatim (ideal for Nginx configs or scripts).
     - `>` (**Folded**): Folds single newlines into spaces (ideal for long single-line descriptions).
5. **Boolean Pitfalls (YAML 1.1 vs. YAML 1.2 — "The Norway Problem"):**
   - Ansible's PyYAML parser follows **YAML 1.1**, where **all** of these unquoted tokens become booleans:
     `yes`, `no`, `true`, `false`, `on`, `off`, `y`, `n`, `YES`, `NO`, `ON`, `OFF`.
   - Country code `NO` (Norway) or interface `on` becomes `False` / `True` unless quoted (`'NO'`)!
   - **Best Practice:** Always use lowercase `true` / `false` for booleans, and quote any string literal that could look like a boolean (`'yes'`, `'no'`).
6. **Document Markers & Comments:**
   - `---` marks the start of a YAML document; `...` optionally marks the end.
   - `#` starts a comment (must be preceded by whitespace if inline: `state: present # install`).

---

## D. Architecture & Data Flow

```mermaid
flowchart LR
    Control["int-mail.nusantara.id (Control Node)\n/opt/ansible/inventory.ini\n01-users.yaml, 02-web.yaml"] -->|"SSH + Ed25519 Key\n(Python3 JSON over SFTP/SSH)"| Managed["web-02.nusantara.id (Managed Node)\n/home/user1..10\nNginx :80 (ansible.nusantara.id)"]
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

## G. Command Anatomy (Token-by-Token)

### 1. `ssh-keygen` & `ssh-copy-id` — Establish Passwordless SSH
```bash
ssh-keygen -t ed25519 -N "" -f ~/.ssh/id_ed25519
ssh-copy-id -i ~/.ssh/id_ed25519.pub root@web-02.nusantara.id
```
| Token | Role | Explanation |
| :--- | :--- | :--- |
| `-t ed25519` | Key Type | Modern elliptic-curve key (shorter, faster, stronger than RSA-2048) |
| `-N ""` | Passphrase | Empty passphrase for unattended automation |
| `-f ~/.ssh/id_ed25519` | Output Path | Writes private key and `.pub` public key |
| `ssh-copy-id -i ...` | Key Installer | Appends `.pub` to `web-02:/root/.ssh/authorized_keys` with `0700`/`0600` permissions |

### 2. `ansible` — Ad-Hoc Connectivity Ping
```bash
ansible -i /opt/ansible/inventory.ini all -m ansible.builtin.ping
```
| Token | Role | Explanation |
| :--- | :--- | :--- |
| `ansible` | Binary | Ad-hoc task runner |
| `-i /opt/ansible/inventory.ini` | Inventory | Specifies target hosts and groups |
| `all` | Host Pattern | Targets every host in the inventory |
| `-m ansible.builtin.ping` | Module | Tests SSH + Python3 execution (not ICMP ping!) and expects `"ping": "pong"` |

### 3. `ansible-playbook` — Syntax Check, Dry-Run, and Execution
```bash
ansible-playbook -i /opt/ansible/inventory.ini --syntax-check /opt/ansible/01-users.yaml
ansible-playbook -i /opt/ansible/inventory.ini --check --diff /opt/ansible/01-users.yaml
ansible-playbook -i /opt/ansible/inventory.ini /opt/ansible/01-users.yaml
```
| Token | Role | Explanation |
| :--- | :--- | :--- |
| `--syntax-check` | Validator | Parses YAML and playbook keywords without connecting to `web-02` |
| `--check` | Dry Run | Simulates changes without modifying `web-02` |
| `--diff` | Diff Output | Shows line-by-line file changes before/after |

---

## H. Configuration Anatomy

### 1. `/opt/ansible/inventory.ini` (INI Grammar)
- `[group_name]` defines a host group.
- `[group_name:vars]` sets variables for all hosts in that group.
- `ansible_host`, `ansible_user`, `ansible_python_interpreter` control connection and Python path.

### 2. Playbook YAML Structure (`01-users.yaml`, `02-web.yaml`)
- Top-level is a **sequence** of plays (`- name: ...`, `hosts: web`, `become: true`, `tasks:`).
- Each task is a **mapping** with `name:`, FQCN module (`ansible.builtin.user`, `ansible.builtin.apt`), and module arguments.
- **`handlers:`** run **only** when notified (`notify: Reload nginx`) by a task whose state was `changed`.
- **Validation:** `ansible-playbook --syntax-check` (and `ansible-lint` if installed).

---

## I. Guided Implementation

### Lesson 1: SSH Key Setup & `/opt/ansible/inventory.ini`
On `int-mail.nusantara.id`:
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
