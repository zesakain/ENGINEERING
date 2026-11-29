# Lab 10: Idempotent Infrastructure Automation with Ansible (Inventory, Roles, Jinja2, Vault, and Handlers)

## 1. Objective

Build a modular, idempotent Ansible automation repository to provision and configure the multi-node web tier (`web01`, `web02`, `lb01` from Lab 09). Implement structured inventories (`group_vars`/`host_vars`), reusable roles, Jinja2 configuration templates, encrypted secrets via **Ansible Vault**, and event-driven **handlers**. Verify true idempotency (`changed=0, failed=0` on second run) and inject/diagnose non-idempotent `shell`/`command` tasks and broken handler notifications.

---

## 2. Required Knowledge

- **SSH & Privilege Escalation**: SSH key-based authentication, `sudoers` (`NOPASSWD` or `--ask-become-pass`), `ansible_become`.
- **YAML & Jinja2**: Data structures (dicts, lists), Jinja2 loops (`{% for %}`), conditionals (`{% if %}`), and filters.
- **Configuration Management Principles**: Desired-state convergence, idempotency (`changed=0` on steady state), check mode (`--check --diff`).

---

## 3. Prerequisites

- Control node (`ctrl01.sea.lab` or `app01.sea.lab`) with Python 3.10+ and `ansible-core` installed.
- Managed nodes (`web01.sea.lab`, `web02.sea.lab`, `lb01.sea.lab`) reachable via SSH key auth as user `ansible` with `sudo` privileges.

---

## 4. Environment

| Component | Specification |
| :--- | :--- |
| **Control Node** | Debian 12 / Ubuntu 24.04 with `ansible-core` 2.15+ |
| **Managed Nodes** | `web01.sea.lab`, `web02.sea.lab`, `lb01.sea.lab` (Debian 12 / Ubuntu 24.04) |
| **Python** | Python 3 on both control and managed nodes |

> [!NOTE]
> **Distribution Differences**: Ansible abstracts package managers via `ansible.builtin.package` and service managers via `ansible.builtin.service`, but service/package names still differ (`httpd` + `firewalld` on RHEL/Rocky vs `nginx` + `ufw`/`nftables` on Debian/Ubuntu). Use `ansible_os_family` conditionals or OS-specific `vars/` files in roles.

---

## 5. Network Topology

```mermaid
flowchart LR
    CTRL["ctrl01.sea.lab<br/>10.20.20.10<br/>Ansible Control Node"]
    W1["web01.sea.lab<br/>10.20.10.41"]
    W2["web02.sea.lab<br/>10.20.10.42"]
    LB["lb01.sea.lab<br/>10.20.10.40"]

    CTRL -->|"SSH :22 (Push / Python Modules)"| W1
    CTRL -->|"SSH :22 (Push / Python Modules)"| W2
    CTRL -->|"SSH :22 (Push / Python Modules)"| LB
```

```text
+-------------------+
|  ctrl01.sea.lab   |
|  10.20.20.10      |
|  Ansible + Vault  |
+----+----+----+----+
     |    |    |  SSH (TCP/22)
     v    v    v
  web01 web02 lb01
```

---

## 6. IP Addressing & Naming Plan

| Hostname (FQDN) | IPv4 Address | Inventory Group |
| :--- | :--- | :--- |
| `ctrl01.sea.lab` | `10.20.20.10/24` | Control Node (local) |
| `lb01.sea.lab` | `10.20.10.40/24` | `loadbalancers` |
| `web01.sea.lab` | `10.20.10.41/24` | `webservers` |
| `web02.sea.lab` | `10.20.10.42/24` | `webservers` |

---

## 7. Initial System State

- Control node has `ansible` installed (`pipx install ansible-core` or `apt install ansible`).
- SSH key `~/.ssh/id_ed25519` is authorized in `/home/ansible/.ssh/authorized_keys` on all managed nodes.
- `/home/lux/ansible-lab/` (or `~/ansible-lab/`) does not yet exist.

---

## 8. Implementation Tasks

### Task 1: Initialize Project Layout, `ansible.cfg`, and Inventory

Create the directory structure on `ctrl01.sea.lab`:
```bash
mkdir -p ~/ansible-lab/{inventories/prod/{group_vars,host_vars},roles/nginx_backend/{tasks,templates,handlers,defaults},roles/haproxy_lb/{tasks,templates,handlers,defaults}}
cd ~/ansible-lab
```

1. Create `ansible.cfg`:
   ```ini
   [defaults]
   inventory = inventories/prod/hosts.yml
   remote_user = ansible
   host_key_checking = False
   retry_files_enabled = False
   stdout_callback = yaml

   [privilege_escalation]
   become = True
   become_method = sudo
   ```
2. Create `inventories/prod/hosts.yml`:
   ```yaml
   all:
     children:
       webservers:
         hosts:
           web01.sea.lab:
             ansible_host: 10.20.10.41
             backend_weight: 100
           web02.sea.lab:
             ansible_host: 10.20.10.42
             backend_weight: 100
       loadbalancers:
         hosts:
           lb01.sea.lab:
             ansible_host: 10.20.10.40
   ```
3. Create `inventories/prod/group_vars/all.yml`:
   ```yaml
   app_domain: app.sea.lab
   lb_ip: 10.20.10.40
   ```

### Task 2: Encrypt Secrets with Ansible Vault

1. Create an encrypted variables file for sensitive values (e.g., stats password or TLS private key):
   ```bash
   ansible-vault create inventories/prod/group_vars/loadbalancers_vault.yml
   ```
   Add:
   ```yaml
   vault_haproxy_stats_user: admin
   vault_haproxy_stats_pass: "StrongLabPass2026!"
   ```
   *(Note: Put it inside `inventories/prod/group_vars/loadbalancers/vault.yml` so Ansible auto-loads all files in the `loadbalancers/` directory.)*
   ```bash
   mkdir -p inventories/prod/group_vars/loadbalancers
   mv inventories/prod/group_vars/loadbalancers_vault.yml inventories/prod/group_vars/loadbalancers/vault.yml
   ```

### Task 3: Build the `nginx_backend` Role

1. `roles/nginx_backend/defaults/main.yml`:
   ```yaml
   nginx_docroot: /var/www/app
   ```
2. `roles/nginx_backend/handlers/main.yml`:
   ```yaml
   - name: Reload nginx
     ansible.builtin.service:
       name: nginx
       state: reloaded
   ```
3. `roles/nginx_backend/templates/app.conf.j2`:
   ```nginx
   # Managed by Ansible - do not edit manually
   server {
       listen 80 default_server;
       server_name {{ app_domain }};
       root {{ nginx_docroot }};
       index index.html;

       set_real_ip_from {{ lb_ip }};
       real_ip_header X-Forwarded-For;

       location = /healthz {
           access_log off;
           return 200 "OK\n";
       }
   }
   ```
4. `roles/nginx_backend/tasks/main.yml`:
   ```yaml
   - name: Install Nginx
     ansible.builtin.package:
       name: nginx
       state: present

   - name: Ensure docroot exists
     ansible.builtin.file:
       path: "{{ nginx_docroot }}"
       state: directory
       owner: www-data
       group: www-data
       mode: "0755"

   - name: Deploy index.html
     ansible.builtin.copy:
       content: "<h1>Backend: {{ inventory_hostname }}</h1>\n"
       dest: "{{ nginx_docroot }}/index.html"
       owner: www-data
       group: www-data
       mode: "0644"

   - name: Deploy Nginx site config
     ansible.builtin.template:
       src: app.conf.j2
       dest: /etc/nginx/sites-available/app.conf
       mode: "0644"
     notify: Reload nginx

   - name: Enable app.conf symlink
     ansible.builtin.file:
       src: /etc/nginx/sites-available/app.conf
       dest: /etc/nginx/sites-enabled/app.conf
       state: link
     notify: Reload nginx

   - name: Remove default Nginx site
     ansible.builtin.file:
       path: /etc/nginx/sites-enabled/default
       state: absent
     notify: Reload nginx

   - name: Ensure Nginx is started and enabled
     ansible.builtin.service:
       name: nginx
       state: started
       enabled: true
   ```

### Task 4: Build the `haproxy_lb` Role

1. `roles/haproxy_lb/handlers/main.yml`:
   ```yaml
   - name: Reload haproxy
     ansible.builtin.service:
       name: haproxy
       state: reloaded
   ```
2. `roles/haproxy_lb/templates/haproxy.cfg.j2`:
   ```haproxy
   # Managed by Ansible
   global
       log /dev/log local0
       user haproxy
       group haproxy
       daemon

   defaults
       mode http
       timeout connect 5s
       timeout client 30s
       timeout server 30s

   frontend http_in
       bind *:80
       default_backend web_backends

   backend web_backends
       balance roundrobin
       option httpchk GET /healthz
   {% for host in groups['webservers'] %}
       server {{ host }} {{ hostvars[host]['ansible_host'] }}:80 weight {{ hostvars[host]['backend_weight'] | default(100) }} check
   {% endfor %}

   listen stats
       bind *:8404
       stats enable
       stats uri /stats
       stats auth {{ vault_haproxy_stats_user }}:{{ vault_haproxy_stats_pass }}
   ```
3. `roles/haproxy_lb/tasks/main.yml`:
   ```yaml
   - name: Install HAProxy
     ansible.builtin.package:
       name: haproxy
       state: present

   - name: Render haproxy.cfg with validation
     ansible.builtin.template:
       src: haproxy.cfg.j2
       dest: /etc/haproxy/haproxy.cfg
       mode: "0644"
       validate: "haproxy -c -f %s"
     notify: Reload haproxy

   - name: Ensure HAProxy is running
     ansible.builtin.service:
       name: haproxy
       state: started
       enabled: true
   ```

### Task 5: Write `site.yml` and Execute Convergence

Create `site.yml`:
```yaml
- name: Configure Web Backends
  hosts: webservers
  roles:
    - nginx_backend

- name: Configure HAProxy Load Balancer
  hosts: loadbalancers
  roles:
    - haproxy_lb
```
Run with `--ask-vault-pass`:
```bash
ansible-playbook site.yml --ask-vault-pass
```

---

## 9. Expected Behavior

- First run installs packages, renders Jinja2 templates, validates `haproxy.cfg`, triggers handlers once, and converges all hosts.
- Second run reports `changed=0` and `failed=0` for every host (`PLAY RECAP` shows purely `ok=... changed=0`).
- Running `--check --diff` after manual drift highlights the exact line-by-line diff before making changes.

---

## 10. Verification Procedure

1. **Idempotency Verification**:
   ```bash
   ansible-playbook site.yml --ask-vault-pass
   ```
   Expected `PLAY RECAP`:
   ```text
   lb01.sea.lab  : ok=4  changed=0  unreachable=0  failed=0
   web01.sea.lab : ok=8  changed=0  unreachable=0  failed=0
   web02.sea.lab : ok=8  changed=0  unreachable=0  failed=0
   ```
2. **Check Mode & Diff**:
   ```bash
   ansible-playbook site.yml --ask-vault-pass --check --diff
   ```
3. **Functional HTTP Verification**:
   ```bash
   curl -s http://10.20.10.40/
   # Alternates between <h1>Backend: web01.sea.lab</h1> and web02.sea.lab
   ```

---

## 11. Deliberate Failure Scenarios

### Failure 1: Non-Idempotent `shell` Task
- **Injection**: Add a task to `nginx_backend/tasks/main.yml`:
  ```yaml
  - name: Record deploy timestamp
    ansible.builtin.shell: "date >> /var/www/app/deploy.log"
  ```
- **Symptom**: Every subsequent `ansible-playbook site.yml` run reports `changed=1` on `web01` and `web02`, breaking idempotency and filling `/var/www/app/deploy.log`.
- **Diagnostic Workflow**:
  1. Run `ansible-playbook site.yml --ask-vault-pass` twice; observe `changed=1` on the same task every time.
  2. Replace imperative `shell` with declarative modules (`lineinfile`, `copy`, `template`) or add `creates:` / `changed_when: false` for read-only commands.

### Failure 2: Handler Never Triggered (Name Mismatch or Mid-Play Failure)
- **Injection**: Change `notify: Reload nginx` to `notify: reload nginx service` (mismatching handler name) OR introduce a failing task after `template` before handlers flush.
- **Symptom**: Ansible either fails immediately (`ERROR! The requested handler 'reload nginx service' was not found`) or updates `/etc/nginx/sites-available/app.conf` on disk without reloading Nginx, leaving stale config active in memory.
- **Diagnostic Workflow**:
  1. Inspect `PLAY RECAP` and `RUNNING HANDLER` output.
  2. Verify exact string match between `notify:` and handler `name:`.
  3. Use `meta: flush_handlers` when immediate reload is required before subsequent validation tasks, or `force_handlers: true` if handlers must still run on partial failure.

### Failure 3: Jinja2 Template Syntax Error Caught by `validate:`
- **Injection**: Omit `{% endfor %}` in `haproxy.cfg.j2` or inject an invalid directive `balnce roundrobin`.
- **Symptom**: `ansible-playbook` aborts cleanly during `Render haproxy.cfg with validation` with `haproxy -c -f` exit code 1, **without** overwriting `/etc/haproxy/haproxy.cfg` or crashing the running HAProxy process.
- **Diagnostic Workflow**:
  1. Read the `stderr` from `validate: "haproxy -c -f %s"` in Ansible output.
  2. Fix `haproxy.cfg.j2` and re-run with `--check --diff`.

---

## 12. Troubleshooting

1. **Connectivity & Inventory**: `ansible-inventory --graph`, `ansible all -m ping`.
2. **Verbose Execution**: `ansible-playbook site.yml -vvv` (inspects SSH commands, become escalation, and module args).
3. **Vault Errors**: `ansible-vault view inventories/prod/group_vars/loadbalancers/vault.yml` to verify decryption.
4. **Variable Precedence**: `ansible-inventory --host web01.sea.lab` to inspect resolved host variables.

---

## 13. Cleanup and Reset

```bash
rm -rf ~/ansible-lab
ansible all -m shell -a "apt-get purge -y nginx haproxy && rm -rf /var/www/app" --become
```

---

## 14. Extension Challenges

1. **Molecule Testing**: Add a `molecule/` scenario using Docker or `libvirt` to test `nginx_backend` and verify idempotency automatically (`molecule test`).
2. **Dynamic Inventory**: Replace static `hosts.yml` with a libvirt or cloud dynamic inventory plugin.
3. **Rolling Zero-Downtime Deploys**: Add `serial: 1` and `pre_tasks`/`post_tasks` using `community.general.haproxy` to drain `web01` in HAProxy before updating it, then re-enable it before moving to `web02`.
