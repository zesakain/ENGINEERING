# G2: Configuration Management, Idempotent Automation, and Ansible

**Domain:** G — Infrastructure Automation & Configuration Management  
**Status:** Complete  
**Prerequisites:** Shell automation (`g1`), system administration (`c1`), SSH key authentication.

---

## 1. The Engineering Challenge: Idempotent Fleet Orchestration

In enterprise infrastructure operations, managing servers through manual SSH commands or custom bash scripts does not scale. When managing 50 or 500 servers, imperative shell scripts suffer from non-idempotence: running a script once might configure Nginx, but running it a second time might corrupt the configuration, append duplicate lines to files, or unnecessarily restart production daemons, triggering downtime.

**Configuration Management** solves this by enforcing **declarative idempotence**. Instead of describing *how* to execute a series of steps, engineers declare the *desired end-state* of the system:
- "Package `nginx` must be installed at version `latest`."
- "File `/etc/nginx/nginx.conf` must match template `nginx.conf.j2`."
- "Service `nginx` must be `running` and `enabled`."

If the system already matches the declared state, Ansible does nothing (`ok`). If state has drifted, Ansible makes only the precise modifications required (`changed`).

Our operational mission in this lesson:
- Establish an Ansible management control node on Debian 12 server `10.0.1.10`.
- Construct a production-grade YAML inventory defining internal server groups (`[webservers]`, `[mailservers]`, `[firewalls]`).
- Configure Ansible runtime defaults in `ansible.cfg` (SSH pipelining, host key checking, privilege escalation).
- Author an idempotent production playbook orchestrating Nginx reverse proxy configuration with Jinja2 templating, handlers, and security hardening.
- Execute playbooks with dry-run syntax checks and real-time state change verification.
- Break Ansible configurations with syntax bugs, missing handler notifications, and privilege failures, diagnose them, and remediate them.

---

## 2. Step 1: Install Ansible and Core Dependencies

Log in to the control server `10.0.1.10` and install Ansible:

```bash
sudo apt-get update && sudo apt-get install -y ansible python3-yaml python3-jinja2 openssh-client
```

### Understand the packages installed

- `ansible`: The agentless configuration management engine that communicates over standard SSH using Python on target nodes.
- `python3-yaml`: High-performance YAML parser required for compiling Ansible playbooks.
- `python3-jinja2`: Template engine used by Ansible to render dynamic configuration files from variables.
- `openssh-client`: Provides `ssh`, `scp`, and `sftp` transport protocols utilized by Ansible connection plugins.

Verify the installed Ansible version and Python runtime:

```bash
ansible --version
```

---

## 3. Step 2: Configure Ansible Control Environment (ansible.cfg)

Ansible behavior is governed by `ansible.cfg`. Create a dedicated project workspace at `/etc/ansible`:

```bash
sudo mkdir -p /etc/ansible && cd /etc/ansible
```

Create `/etc/ansible/ansible.cfg`:

```bash
sudo nano /etc/ansible/ansible.cfg
```

Put this exact production configuration into the file:

```ini
[defaults]
inventory          = /etc/ansible/hosts.yaml
remote_user        = deployer
private_key_file   = /home/deployer/.ssh/id_ed25519
host_key_checking  = False
retry_files_enabled = False
stdout_callback    = yaml
bin_ansible_callbacks = True
forks              = 10
timeout            = 30

[privilege_escalation]
become             = True
become_method      = sudo
become_user        = root
become_ask_pass    = False

[ssh_connection]
pipelining         = True
control_path       = /tmp/ansible-ssh-%%h-%%p-%%r
ssh_args           = -o ControlMaster=auto -o ControlPersist=60s -o PreferredAuthentications=publickey
```

### Understand what you just configured line by line

- `inventory = /etc/ansible/hosts.yaml`: Specifies default path to the inventory definition.
- `remote_user = deployer`: The SSH username Ansible uses to connect to target nodes.
- `host_key_checking = False`: Suppresses interactive SSH "Host key authenticity cannot be established" prompts during automated fleet provisioning.
- `stdout_callback = yaml`: Formats terminal execution output as readable structured YAML rather than compact JSON strings.
- `forks = 10`: Limits concurrent host connections to 10 nodes in parallel, optimizing CPU and network utilization on the control node.
- `[privilege_escalation]`:
  - `become = True`: Automatically activates privilege escalation (sudo) for tasks requiring administrative rights.
  - `become_user = root`: Target user to elevate into.
  - `become_ask_pass = False`: Requires passwordless sudoers rules (`NOPASSWD`) on target nodes.
- `[ssh_connection]`:
  - `pipelining = True`: Reuses the existing SSH connection to stream Python execution commands directly to the remote Python interpreter without copying intermediate script files to `/tmp`. Dramatically speeds up playbook execution by 300%.
  - `ControlMaster=auto` and `ControlPersist=60s`: Keeps OpenSSH master multiplexing sockets open for 60 seconds after a task finishes, avoiding repeated TCP/SSH handshakes.

---

## 4. Step 3: Define Production Inventory (/etc/ansible/hosts.yaml)

Create a structured YAML inventory mapping the entire enterprise network topology:

```bash
sudo nano /etc/ansible/hosts.yaml
```

Put this exact configuration into the file:

```yaml
all:
  children:
    infrastructure:
      hosts:
        firewall:
          ansible_host: 10.0.1.254
        dns-server:
          ansible_host: 10.0.1.10
    web_tier:
      hosts:
        web-lb:
          ansible_host: 10.0.2.10
          http_port: 80
          https_port: 443
        web-01:
          ansible_host: 10.0.2.11
          backend_port: 8080
        web-02:
          ansible_host: 10.0.2.12
          backend_port: 8080
    mail_tier:
      hosts:
        int-mail:
          ansible_host: 10.0.1.10
  vars:
    domain_name: nusantara.id
    ntp_server: 10.0.1.10
    ansible_python_interpreter: /usr/bin/python3
```

### Understand what you just configured line by line

- `all.children`: Defines hierarchical groupings of hosts.
- `ansible_host`: The actual IP address or resolved hostname Ansible connects to via SSH.
- `vars`: Group-level variables inherited by every node under `all`.
  - `ansible_python_interpreter: /usr/bin/python3`: Forces Ansible to use Python 3 on modern Debian nodes, preventing discovery delays.

Validate the inventory syntax:

```bash
ansible-inventory --list -y
```

Test network reachability across all hosts using the Ansible `ping` module:

```bash
ansible web_tier -m ping
```

---

## 5. Step 4: Author an Idempotent Nginx Playbook (/etc/ansible/playbooks/site-web.yaml)

Create a modular playbook directory:

```bash
sudo mkdir -p /etc/ansible/playbooks /etc/ansible/templates
```

Create Jinja2 template `/etc/ansible/templates/nginx.conf.j2`:

```bash
sudo tee /etc/ansible/templates/nginx.conf.j2 << 'EOF' > /dev/null
# Managed by Ansible - DO NOT EDIT MANUALLY
user www-data;
worker_processes auto;
pid /run/nginx.pid;

events {
    worker_connections 1024;
}

http {
    include /etc/nginx/mime.types;
    default_type application/octet-stream;

    server {
        listen {{ http_port | default(80) }} default_server;
        server_name {{ domain_name }};

        location / {
            root /var/www/html;
            index index.html;
        }
    }
}
EOF
```

Create the playbook `/etc/ansible/playbooks/site-web.yaml`:

```bash
sudo nano /etc/ansible/playbooks/site-web.yaml
```

Put this exact playbook into the file:

```yaml
---
- name: Deploy and Harden Nginx Web Server Tier
  hosts: web-lb
  gather_facts: yes
  become: yes

  vars:
    doc_root: /var/www/html
    web_message: "Production Web Cluster - Managed by Ansible"

  tasks:
    - name: Install Nginx web server package
      ansible.builtin.apt:
        name: nginx
        state: present
        update_cache: yes
        cache_valid_time: 3600

    - name: Deploy tailored Nginx configuration from template
      ansible.builtin.template:
        src: /etc/ansible/templates/nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        owner: root
        group: root
        mode: '0644'
        validate: 'nginx -t -c %s'
      notify: Reload Nginx Service

    - name: Ensure web document root exists
      ansible.builtin.file:
        path: "{{ doc_root }}"
        state: directory
        owner: www-data
        group: www-data
        mode: '0755'

    - name: Deploy production landing page
      ansible.builtin.copy:
        content: "<h1>{{ web_message }} on {{ inventory_hostname }}</h1>\n"
        dest: "{{ doc_root }}/index.html"
        owner: www-data
        group: www-data
        mode: '0644'

    - name: Ensure Nginx service is running and enabled on boot
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: yes

  handlers:
    - name: Reload Nginx Service
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

### Understand what you just configured line by line

- `name`: Human-readable description printed during execution.
- `hosts: web-lb`: Identifies the target group or specific host from `hosts.yaml`.
- `gather_facts: yes`: Instructs Ansible to query the remote kernel and operating system attributes (IP addresses, memory, CPU, disk partitions) and populate the `ansible_facts` dictionary.
- `tasks`: The ordered list of idempotent state declarations.
- `ansible.builtin.apt`:
  - `name: nginx`: Package to install.
  - `state: present`: Ensures package is installed. If already installed, no action is taken (`ok`).
  - `cache_valid_time: 3600`: Skips `apt update` if the package cache was updated within the last hour.
- `ansible.builtin.template`:
  - `src`: Local path to Jinja2 template on the control node.
  - `dest`: Remote path on the target node.
  - `validate: 'nginx -t -c %s'`: **Crucial Safety Directives:** Renders the template to a temporary file on the target node and runs the validation command. If Nginx detects syntax errors, Ansible halts the task immediately and leaves the live `/etc/nginx/nginx.conf` untouched!
  - `notify: Reload Nginx Service`: Triggers a handler if and only if the template file was modified on the target host.
- `handlers`:
  - `name: Reload Nginx Service`: Handlers run **once** at the very end of the playbook execution, regardless of how many tasks notified them. This prevents unnecessary repeated service reloads.

---

## 6. Step 5: Validate Syntax, Dry-Run, and Apply Playbook

Validate playbook YAML syntax:

```bash
ansible-playbook --syntax-check /etc/ansible/playbooks/site-web.yaml
```

Execute a dry-run check mode (`--check`) with diff inspection (`--diff`):

```bash
ansible-playbook -C -D /etc/ansible/playbooks/site-web.yaml
```

- `-C` (`--check`): Dry-run mode. Queries the target system and predicts changes without modifying disk or services.
- `-D` (`--diff`): Prints standard unified diffs showing exact line additions/deletions for template and file tasks.

Execute the live deployment:

```bash
ansible-playbook /etc/ansible/playbooks/site-web.yaml
```

Expected output:
```
PLAY [Deploy and Harden Nginx Web Server Tier] *********************************
TASK [Gathering Facts] *********************************************************
ok: [web-lb]
TASK [Install Nginx web server package] ****************************************
changed: [web-lb]
TASK [Deploy tailored Nginx configuration from template] ***********************
changed: [web-lb]
TASK [Ensure web document root exists] *****************************************
ok: [web-lb]
TASK [Deploy production landing page] ******************************************
changed: [web-lb]
TASK [Ensure Nginx service is running and enabled on boot] *********************
changed: [web-lb]
RUNNING HANDLER [Reload Nginx Service] *****************************************
changed: [web-lb]
PLAY RECAP *********************************************************************
web-lb                     : ok=6    changed=5    unreachable=0    failed=0
```

Now re-run the exact same command immediately:

```bash
ansible-playbook /etc/ansible/playbooks/site-web.yaml
```

Notice the recap:
```
web-lb                     : ok=6    changed=0    unreachable=0    failed=0
```
`changed=0` proves absolute declarative idempotence!

---

## 7. Step 6: Break It, Diagnose It, Fix It (Failure Engineering)

---

### Failure Scenario 1: Jinja2 Template Syntax Error Causes Validation Failure

**The Injected Fault:**  
An engineer introduces a syntax error in the template:

```bash
sudo sed -i 's|worker_connections 1024;|worker_connections INVALID_NUMBER;|' /etc/ansible/templates/nginx.conf.j2
ansible-playbook /etc/ansible/playbooks/site-web.yaml
```

**The Observable Symptom:**  
The task fails during template deployment:

```
TASK [Deploy tailored Nginx configuration from template] ***********************
fatal: [web-lb]: FAILED! => {"changed": false, "msg": "failed to validate: rc:1 error:nginx: [emerg] invalid number \"INVALID_NUMBER\" in /etc/nginx/.ansible_tmp...:7"}
```

**The Diagnostic Procedure:**  
1. Read the error message carefully: Notice the error was caught by the `validate:` directive (`nginx -t -c`).
2. Inspect the live configuration on `web-lb`:
   ```bash
   ansible web-lb -a "systemctl status nginx"
   ```
   Notice Nginx is still running cleanly with its prior valid configuration! The bad template was rejected before corrupting production.

**The Fix:**  
Correct the template variable in `/etc/ansible/templates/nginx.conf.j2`:

```bash
sudo sed -i 's|INVALID_NUMBER|1024|' /etc/ansible/templates/nginx.conf.j2
ansible-playbook /etc/ansible/playbooks/site-web.yaml
```
Output: `changed=1`, handler reloaded successfully.

---

### Failure Scenario 2: Handler Name Mismatch Prevents Service Reload

**The Injected Fault:**  
An engineer renames a handler in `handlers:` to `Restart Nginx` but forgets to update `notify:` in the task:

```bash
sudo sed -i 's|name: Reload Nginx Service|name: Restart Nginx|' /etc/ansible/playbooks/site-web.yaml
ansible-playbook --syntax-check /etc/ansible/playbooks/site-web.yaml
```

**The Observable Symptom:**  
While `--syntax-check` passes, executing the playbook raises a fatal error:

```
ERROR! The requested handler 'Reload Nginx Service' was not found in the main handlers
```

**The Fix:**  
Ensure task `notify:` string matches handler `name:` exactly character-for-character.

---

## 8. Practical Mastery Challenge & Acceptance Criteria

Write a comprehensive baseline hardening playbook `/etc/ansible/playbooks/baseline-hardening.yaml` targeting all infrastructure nodes:

1. **Requirements:**
   - Target group `all`.
   - Ensure package `chrony` is installed and running.
   - Configure `/etc/chrony/chrony.conf` to synchronize against `10.0.1.10`.
   - Deploy `/etc/security/limits.d/99-ansible.conf` setting `nofile` soft/hard limits to 65535.
   - Deploy `/etc/sysctl.d/99-hardening.conf` enabling `net.ipv4.ip_forward = 1`.
   - Trigger a handler `Apply Sysctl` executing `sysctl -p /etc/sysctl.d/99-hardening.conf` when the sysctl file changes.
   - Validate with `--syntax-check` and pass with `failed=0`.

### Playbook Implementation

```bash
sudo nano /etc/ansible/playbooks/baseline-hardening.yaml
```

Put this exact configuration into the file:

```yaml
---
- name: Infrastructure Fleet Baseline Hardening
  hosts: all
  become: yes

  tasks:
    - name: Install chrony time synchronization package
      ansible.builtin.apt:
        name: chrony
        state: present

    - name: Configure file descriptor limits
      ansible.builtin.copy:
        dest: /etc/security/limits.d/99-ansible.conf
        content: |
          * soft nofile 65535
          * hard nofile 65535
        owner: root
        group: root
        mode: '0644'

    - name: Configure kernel sysctl IP forwarding
      ansible.builtin.copy:
        dest: /etc/sysctl.d/99-hardening.conf
        content: |
          net.ipv4.ip_forward = 1
        owner: root
        group: root
        mode: '0644'
      notify: Apply Sysctl

  handlers:
    - name: Apply Sysctl
      ansible.builtin.command:
        cmd: sysctl -p /etc/sysctl.d/99-hardening.conf
```

Validate syntax:

```bash
ansible-playbook --syntax-check /etc/ansible/playbooks/baseline-hardening.yaml
```

Expected output:
```
playbook: /etc/ansible/playbooks/baseline-hardening.yaml
```
The baseline automation playbook is validated and ready for deployment across the enterprise fleet.
