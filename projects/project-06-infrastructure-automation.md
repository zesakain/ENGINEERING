# Project 06: Infrastructure Automation

**Stage**: Stage 5 — Automation, Virtualization & Databases  
**Prerequisites**: `G1`, `G2`, `G3`, `H1`, Projects 01–05  
**Target Competency Levels**: Levels 3–4 (Idempotent Configuration Management, IaC, & GitOps)

---

## 1. Requirements

### 1.1 Functional Requirements
- **FR-1 (Defensive Bash Tooling)**:
  - Write a POSIX/Bash provisioning & preflight script (`scripts/preflight-check.sh`) using `set -euo pipefail`, `trap` cleanup handlers, `getopts` CLI flags, and structured JSON/text exit reporting to validate SSH reachability, Python availability, and disk/RAM baselines before automation runs.
- **FR-2 (Infrastructure as Code — OpenTofu / Terraform)**:
  - Provision the multi-node lab topology on KVM/libvirt (using `dmacvicar/libvirt` provider) or local VM hypervisor: `gw-edge-01`, `ns1`, `ldap`, `lb-01`, `web-01`, `web-02`.
  - Use modular `.tf` files (`main.tf`, `variables.tf`, `outputs.tf`), remote or locked local state, and auto-generate an Ansible inventory file (`inventory/hosts.yml`) from Terraform outputs.
- **FR-3 (Idempotent Ansible Roles)**:
  - Refactor the manual configurations from Projects 01–05 into reusable, OS-agnostic (Debian + RHEL-family) Ansible roles:
    - `roles/base_hardening` (users, `sudoers`, `sshd`, `chrony`, `journald`)
    - `roles/dns_bind9` (templates for `named.conf` + zone files with `validate: 'named-checkconf %s'`)
    - `roles/web_nginx` (Nginx + PHP-FPM + firewall rules)
    - `roles/lb_haproxy` (HAProxy + combined PEM deployment with `validate: 'haproxy -c -f %s'`)
  - Enforce **strict idempotency**: a second consecutive `ansible-playbook site.yml` run must report `changed=0` and `failed=0`.
- **FR-4 (Secrets Management — Ansible Vault / HashiCorp Vault)**:
  - Zero plaintext secrets, private keys, or LDAP admin passwords in Git. Store sensitive variables in `group_vars/all/vault.yml` encrypted with `ansible-vault` (or fetched dynamically from HashiCorp Vault).
- **FR-5 (GitOps CI Pipeline)**:
  - Implement a Git CI workflow (`.gitlab-ci.yml` or `.github/workflows/infra-ci.yml`) that runs on every pull request/push:
    1. `shellcheck` on all `.sh` scripts
    2. `tofu fmt -check` and `tofu validate`
    3. `yamllint` and `ansible-lint`
    4. `ansible-playbook --syntax-check` (and `--check --diff` against a staging inventory where available).

### 1.2 Non-Functional Requirements
- **NFR-1 (Idempotency)**: Running `ansible-playbook` twice in a row must yield `changed=0` on all tasks.
- **NFR-2 (Safety)**: Handlers (`restart nginx`, `reload named`) must only trigger when configuration validation (`validate:`) passes.

---

## 2. Constraints

- **No `shell` / `command` Abuse**: Using Ansible `shell:` or `command:` where an idempotent native module (`ansible.builtin.template`, `ansible.builtin.lineinfile`, `ansible.builtin.package`, `ansible.builtin.service`) exists is penalized unless wrapped with `creates:`/`changed_when: false`.
- **No Unencrypted Secrets**: Any committed private key or plaintext password fails the security criterion immediately.

---

## 3. Architecture

```mermaid
flowchart TB
    DEV["Engineer Workstation"] -->|git push| GIT["Git Repository<br/>(Code + Vaulted Secrets)"]
    GIT -->|Triggers| CI["CI Pipeline<br/>shellcheck + tofu validate + ansible-lint"]
    CI -->|Pass| DEPLOY["Control Node"]

    DEPLOY -->|1. tofu apply| KVM["KVM / libvirt Hypervisor<br/>Provisions VMs + Generates hosts.yml"]
    DEPLOY -->|2. ansible-playbook site.yml| VMs["Managed Fleet<br/>(ns1, ldap, lb-01, web-01, web-02)"]
```

---

## 4. Dependency Analysis

| Component | Upstream Dependencies | Downstream Dependents | Failure Impact |
| :--- | :--- | :--- | :--- |
| **OpenTofu (`tofu apply`)** | `libvirtd`, base cloud-init images | `inventory/hosts.yml`, VM IPs | Ansible has no target hosts to configure |
| **Ansible Vault Password** | Secure operator keyring / CI masked variable | `ansible-playbook` decryption of `vault.yml` | Playbook aborts before task execution |
| **Role Handlers & `validate:`** | Valid Jinja2 templates (`*.j2`) | Service reloads (`named`, `haproxy`, `nginx`) | Broken config never overwrites live daemon config (prevents fleet-wide outage) |

---

## 5. Implementation Guidelines

### 5.1 Defensive Bash Script (`scripts/preflight-check.sh`)
```bash
#!/usr/bin/env bash
set -euo pipefail

cleanup() { rm -f "${TMP_FILE:-}"; }
trap cleanup EXIT

INVENTORY=""
while getopts "i:h" opt; do
  case "$opt" in
    i) INVENTORY="$OPTARG" ;;
    h) echo "Usage: $0 -i <inventory>"; exit 0 ;;
    *) exit 2 ;;
  esac
done

[[ -n "$INVENTORY" && -f "$INVENTORY" ]] || { echo "Missing inventory" >&2; exit 2; }
ansible -i "$INVENTORY" all -m ping
```
Lint with `shellcheck scripts/preflight-check.sh`.

### 5.2 OpenTofu (`tofu`) Topology & Inventory Output
In `outputs.tf`, render `inventory/hosts.yml` using `local_file` and `templatefile()`:
```hcl
resource "local_file" "ansible_inventory" {
  content = templatefile("${path.module}/templates/hosts.yml.tftpl", {
    web_nodes = libvirt_domain.web[*].network_interface[0].addresses[0]
    lb_node   = libvirt_domain.lb.network_interface[0].addresses[0]
  })
  filename        = "${path.module}/../ansible/inventory/hosts.yml"
  file_permission = "0644"
}
```

### 5.3 Idempotent Ansible Role Pattern (`roles/lb_haproxy/tasks/main.yml`)
```yaml
- name: Deploy haproxy.cfg with syntax validation
  ansible.builtin.template:
    src: haproxy.cfg.j2
    dest: /etc/haproxy/haproxy.cfg
    owner: root
    group: root
    mode: "0644"
    validate: "haproxy -c -f %s"
  notify: Reload haproxy
```
Handle OS family differences cleanly using `ansible_facts['os_family']` (`Debian` vs `RedHat`) and `vars/{{ ansible_facts['os_family'] }}.yml` included via `include_vars`.

### 5.4 Secrets with `ansible-vault`
```bash
ansible-vault create group_vars/all/vault.yml
# Store: vault_ldap_bind_pw, vault_haproxy_tls_key, etc.
ansible-playbook -i inventory/hosts.yml site.yml --ask-vault-pass
```

---

## 6. Security Design

- **Secret Hygiene**: `.gitignore` excludes `*.tfstate`, `*.key`, `.vault_pass`, and `*.pem`. All secrets live in `vault.yml` (AES-256 encrypted).
- **Safe Rollouts**: `serial: 1` on `web_tier` playbooks ensures `web-01` finishes updating and passes `/healthz` before `web-02` is touched.
- **Pre-commit / CI Gates**: `shellcheck`, `ansible-lint`, and `tofu validate` block malformed code before it reaches production.

---

## 7. Verification Plan

| Test ID | Target | Command / Method | Expected Pass Criteria |
| :--- | :--- | :--- | :--- |
| **V-01** | Bash Lint | `shellcheck scripts/*.sh` | Exit 0, zero warnings |
| **V-02** | IaC Validation | `tofu fmt -check && tofu validate` | `Success! The configuration is valid.` |
| **V-03** | Ansible Lint | `ansible-lint site.yml roles/` | Exit 0, zero rule violations |
| **V-04** | Idempotency | Run `ansible-playbook site.yml` twice; inspect 2nd run recap | `changed=0 unreachable=0 failed=0` |
| **V-05** | Rolling Update | Run `ansible-playbook site.yml --limit web_tier` while polling `https://www.example.com` | Zero HTTP 5xx responses during rollout |

---

## 8. Failure Testing

### Fault 1: Invalid Jinja2 Template Variable
- **Injection**: Introduce a syntax error in `haproxy.cfg.j2` (e.g., invalid directive `bind_bad *:443`).
- **Diagnostic**: `ansible.builtin.template` `validate:` runs `haproxy -c -f /tmp/...`, fails *before* overwriting `/etc/haproxy/haproxy.cfg`, and aborts safely—live HAProxy remains running unaffected.

### Fault 2: Non-Idempotent `shell:` Task
- **Injection**: Add a `shell: echo "127.0.0.1 test" >> /etc/hosts` task.
- **Diagnostic**: Second playbook run reports `changed=1` and duplicates lines in `/etc/hosts` -> replace with `ansible.builtin.lineinfile`.

### Fault 3: State Drift Between Terraform and Libvirt
- **Injection**: Manually delete a VM via `virsh destroy && virsh undefine`.
- **Diagnostic**: `tofu plan` detects missing resource (`+ create`) -> `tofu apply` recreates the VM deterministically.

---

## 9. Documentation Requirements

1. **Repository Structure & README**: Clear tree diagram of `terraform/`, `ansible/`, `scripts/`, and `.gitlab-ci.yml` / `.github/workflows/`.
2. **Idempotency Proof**: Full `PLAY RECAP` output of Run 1 (`changed=N`) and Run 2 (`changed=0`).
3. **CI Pipeline Run Evidence**: Passing output of `shellcheck`, `tofu validate`, and `ansible-lint`.

---

## 10. Evaluation Criteria

| Criterion | Weight | Assessment Level | Pass Standard |
| :--- | :--- | :--- | :--- |
| OpenTofu VM Provisioning & Inventory Generation | 25% | Level 3–4 | Reproducible `tofu apply` creating functional VMs + `hosts.yml` |
| Idempotent, Multi-OS Ansible Roles & `validate:` | 35% | Level 3–4 | Second run achieves `changed=0`; supports Debian & RHEL |
| Vault Secrets & Defensive Bash | 20% | Level 3 | Zero plaintext secrets in Git; `shellcheck` clean |
| GitOps CI & Rolling Update Verification | 20% | Level 3–4 | Passing lint/validate CI; zero-downtime `serial: 1` rollout |
