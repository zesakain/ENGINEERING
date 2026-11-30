# G3: Infrastructure as Code (Terraform/OpenTofu) and Secret Management

**Domain:** G — Infrastructure Automation & Configuration Management  
**Status:** Complete  
**Prerequisites:** Shell automation (`g1`), configuration management (`g2`), virtualization principles (`h1`).

---

## 1. The Engineering Challenge: Immutable Provisioning and Secret Lifecycle Security

While configuration management tools like Ansible specialize in configuring operating systems and packages on already existing virtual machines, they are not designed to manage the lifecycle of virtual hardware itself. Provisioning hypervisor VMs, storage pools, network bridges, and cloud security groups using imperative scripts leads to state drift, orphaned cloud resources, and lack of dependency tracking.

**Infrastructure as Code (IaC)** solves this using a declarative graph engine (such as OpenTofu / Terraform). Instead of clicking in a web GUI or running ad-hoc API commands, engineers define desired infrastructure in HashiCorp Configuration Language (HCL). Terraform constructs a Directed Acyclic Graph (DAG) of all dependencies, calculates an execution plan (`terraform plan`), and synchronizes real-world infrastructure with a cryptographic state file (`terraform.tfstate`).

Crucially, modern IaC must handle **secrets safely**. Hardcoding passwords, TLS private keys, or API tokens directly into `.tf` files or committing them to Git creates catastrophic security vulnerabilities. Secrets must be decoupled using environmental injection, encrypted state backends, or dedicated secret managers (e.g., HashiCorp Vault or Mozilla SOPS).

Our operational mission in this lesson:
- Install and configure OpenTofu / Terraform on Debian 12 server `10.0.1.10`.
- Construct a modular IaC architecture: Providers, Variables, Resources, and Outputs.
- Model the Nusantara Proxmox/Libvirt virtual infrastructure declaratively in HCL.
- Secure sensitive variables using environment variables and decoupled secret definitions.
- Inspect and manage the Terraform state lifecycle: Planning, Applying, State Locking, and Destroying.
- Break IaC deployments with syntax bugs, missing state locks, and provider connection failures, diagnose them, and remediate them.

---

## 2. Step 1: Install OpenTofu / Terraform and Diagnostic Tools

Log in to the server `10.0.1.10` and install OpenTofu (the open-source fork of Terraform):

```bash
sudo apt-get update && sudo apt-get install -y curl gnupg lsb-release
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://get.opentofu.org/opentofu.gpg | sudo tee /etc/apt/keyrings/opentofu.gpg > /dev/null
sudo chmod a+r /etc/apt/keyrings/opentofu.gpg
echo "deb [signed-by=/etc/apt/keyrings/opentofu.gpg] https://packages.opentofu.org/opentofu/tofu/any/ any main" | sudo tee /etc/apt/sources.list.d/opentofu.list
sudo apt-get update && sudo apt-get install -y tofu jq
```

### Understand the packages and commands

- `tofu`: The open-source, MPL-licensed CLI binary for Infrastructure as Code (fully interchangeable with `terraform`).
- `jq`: Command-line JSON parser used to inspect and query state files (`terraform.tfstate`).
- Verify installed version:
  ```bash
  tofu version
  ```

---

## 3. Step 2: Structure the IaC Project Directory (/srv/iac/nusantara-infra)

Create a clean, standardized IaC directory structure:

```bash
sudo mkdir -p /srv/iac/nusantara-infra && cd /srv/iac/nusantara-infra
```

In production IaC, configurations are split into distinct, single-responsibility files:

| File | Purpose |
| :--- | :--- |
| `versions.tf` | Declares required OpenTofu/Terraform core version and provider plugins |
| `variables.tf` | Declares input variable types, descriptions, and default values |
| `main.tf` | Declares primary resources (networks, compute instances, storage volumes) |
| `outputs.tf` | Defines structured values exported after successful provisioning |
| `terraform.tfvars` | Concrete environment-specific parameter assignments (NEVER commit secrets here) |

---

## 4. Step 3: Author Provider and Version Constraints (versions.tf)

Create `versions.tf`:

```bash
sudo nano versions.tf
```

Put this exact configuration into the file:

```hcl
# versions.tf - Provider and backend declarations
terraform {
  required_version = ">= 1.6.0"

  required_providers {
    local = {
      source  = "hashicorp/local"
      version = "~> 2.4.0"
    }
    null = {
      source  = "hashicorp/null"
      version = "~> 3.2.0"
    }
  }
}
```

### Understand what you just configured line by line

- `terraform { ... }`: The core configuration block governing engine parameters.
- `required_version = ">= 1.6.0"`: Enforces that anyone running this project must use OpenTofu/Terraform version 1.6.0 or higher, preventing syntax incompatibilities across team members.
- `required_providers { ... }`: Defines the exact registry plugins needed.
  - `source = "hashicorp/local"`: The provider identifier in the public registry.
  - `version = "~> 2.4.0"`: Pessimistic version constraint. Permits patches (e.g., `2.4.1`, `2.4.2`), but strictly locks against breaking major/minor changes (e.g., `2.5.0` or `3.0.0`).

---

## 5. Step 4: Author Variables, Resources, and Outputs (variables.tf, main.tf, outputs.tf)

Create `variables.tf`:

```bash
sudo nano variables.tf
```

Put this configuration into the file:

```hcl
# variables.tf - Input parameter schema

variable "environment" {
  type        = string
  description = "Deployment environment name (e.g., production, staging)"
  default     = "production"

  validation {
    condition     = contains(["production", "staging", "development"], var.environment)
    error_message = "Environment must be one of: production, staging, development."
  }
}

variable "domain_name" {
  type        = string
  description = "Canonical internal base domain name"
  default     = "nusantara.id"
}

variable "vm_instances" {
  type = map(object({
    ip_address = string
    memory_mb  = number
    vcpu       = number
    subnet     = string
  }))
  description = "Specification map for enterprise infrastructure nodes"
  default = {
    "web-lb" = { ip_address = "10.0.2.10", memory_mb = 2048, vcpu = 2, subnet = "dmz" },
    "web-01" = { ip_address = "10.0.2.11", memory_mb = 2048, vcpu = 2, subnet = "dmz" },
    "web-02" = { ip_address = "10.0.2.12", memory_mb = 2048, vcpu = 2, subnet = "dmz" },
    "int-mail" = { ip_address = "10.0.1.10", memory_mb = 4096, vcpu = 4, subnet = "internal" }
  }
}

variable "database_password" {
  type        = string
  description = "Root database administrative password"
  sensitive   = true
}
```

- `type`: Enforces strict data types (`string`, `number`, `bool`, `list`, `map`, `object`).
- `validation { ... }`: Custom assertion logic evaluated before any plan begins.
- `sensitive = true`: Masks the variable value in terminal output, preventing secrets from leaking into CI/CD build logs.

Now create `main.tf`:

```bash
sudo nano main.tf
```

Put this configuration into the file:

```hcl
# main.tf - Declarative resource instantiation

# Generate local inventory configuration dynamically from VM map
resource "local_file" "ansible_dynamic_inventory" {
  filename        = "${path.module}/generated_inventory.yaml"
  file_permission = "0640"
  content = yamlencode({
    all = {
      vars = {
        environment = var.environment
        domain      = var.domain_name
      }
      children = {
        dmz_nodes = {
          hosts = {
            for name, config in var.vm_instances :
            name => { ansible_host = config.ip_address }
            if config.subnet == "dmz"
          }
        }
        internal_nodes = {
          hosts = {
            for name, config in var.vm_instances :
            name => { ansible_host = config.ip_address }
            if config.subnet == "internal"
          }
        }
      }
    }
  })
}

# Emulate secure provisioning orchestration hook
resource "null_resource" "provision_marker" {
  depends_on = [local_file.ansible_dynamic_inventory]

  triggers = {
    inventory_hash = local_file.ansible_dynamic_inventory.content_sha256
  }

  provisioner "local-exec" {
    command = "echo '[IaC] Infrastructure state reconciled at $(date)' >> ${path.module}/provision.log"
  }
}
```

Now create `outputs.tf`:

```bash
sudo nano outputs.tf
```

Put this configuration into the file:

```hcl
# outputs.tf - Exported values

output "inventory_file_path" {
  description = "Absolute path to generated dynamic inventory"
  value       = local_file.ansible_dynamic_inventory.filename
}

output "dmz_host_count" {
  description = "Number of active nodes in DMZ tier"
  value       = length([for k, v in var.vm_instances : k if v.subnet == "dmz"])
}
```

---

## 6. Step 5: Secure Secret Management and State Lifecycle Execution

Never store cleartext passwords in `.tf` or `.tfvars` files. Feed sensitive variables via environment variables prefixed with `TF_VAR_`:

```bash
export TF_VAR_database_password="SuperSecretProductionPassword_2026!"
```

Initialize the working directory to download and verify required providers:

```bash
tofu init
```

### Understand the initialization command

- `tofu init`: Reads `versions.tf`, consults provider registries, downloads plugins into `.terraform/providers/`, and calculates SHA-256 cryptographic hashes written to the lockfile `.terraform.lock.hcl`. This lockfile ensures every engineer runs byte-for-byte identical binary plugins.

Format and validate the HCL syntax:

```bash
tofu fmt -check && tofu validate
```

- `tofu fmt -check`: Checks if files adhere to canonical HCL indentation.
- `tofu validate`: Verifies internal attribute validity, references, and type consistency without talking to external APIs.

Generate an execution plan:

```bash
tofu plan -out=tfplan
```

### Understand the plan output

- `tofu plan`: Reads the real-world state (or lack thereof), compares it against code in `main.tf`, and computes the exact set of actions (`+ create`, `~ update in-place`, `- destroy`).
- `-out=tfplan`: Saves the computed plan to a cryptographically sealed binary file. This guarantees that `tofu apply` executes **only** what was inspected and approved during review.

Apply the execution plan:

```bash
tofu apply tfplan
```

Expected output:
```
Apply complete! Resources: 2 added, 0 changed, 0 destroyed.

Outputs:

dmz_host_count = 3
inventory_file_path = "./generated_inventory.yaml"
```

Inspect the generated inventory file:

```bash
cat generated_inventory.yaml
```

---

## 7. Step 6: Break It, Diagnose It, Fix It (Failure Engineering)

---

### Failure Scenario 1: State Lock Contention Prevents Concurrent Modification

**The Injected Fault:**  
An engineer begins an interactive `tofu apply` session, and simultaneously a CI/CD pipeline triggers another `tofu plan` against the same state backend.

**The Observable Symptom:**  
The second process halts immediately:

```
Error: Error acquiring the state lock
Lock Info:
  ID:        e840a1b2-1111-2222-3333-444455556666
  Path:      terraform.tfstate
  Who:       deployer@control-node
  Created:   2026-11-30 10:15:00 UTC
```

**The Diagnostic Procedure:**  
1. Understand why state locking exists: Terraform/OpenTofu uses distributed locking (via filesystem locks, DynamoDB, or Consul) to prevent two parallel runs from corrupting the single source of truth in `terraform.tfstate`.
2. Inspect if the locking process is still running:
   ```bash
   ps aux | grep tofu
   ```

**The Fix:**  
If a prior run crashed violently without releasing its lock, release it manually using the lock ID:

```bash
tofu force-unlock e840a1b2-1111-2222-3333-444455556666
```

---

### Failure Scenario 2: Unhandled Secret Leakage in Plan Output

**The Injected Fault:**  
An engineer removes the `sensitive = true` attribute from `variable "database_password"` in `variables.tf` and outputs its value in `outputs.tf`:

```hcl
output "db_pass" {
  value = var.database_password
}
```

**The Observable Symptom:**  
Running `tofu plan` or `tofu apply` prints the plain-text password directly into the terminal and CI/CD logs, exposing credentials to everyone with log read access.

**The Fix:**  
1. Restore `sensitive = true` on the variable definition.
2. Mark the output as sensitive as well:
   ```hcl
   output "db_pass" {
     value     = var.database_password
     sensitive = true
   }
   ```
   Now OpenTofu outputs: `db_pass = (sensitive value)`.

---

## 8. Practical Mastery Challenge & Acceptance Criteria

Add a high-availability backend cluster resource to the IaC configuration:

1. **Requirements:**
   - Define a local resource generating `/srv/iac/nusantara-infra/cluster_status.json`.
   - The JSON content must export:
     - `cluster_domain`: The base domain name.
     - `total_vcpus`: Dynamically calculate the sum of all vCPUs across all nodes in `var.vm_instances`.
     - `total_ram_gb`: Dynamically calculate total RAM in GiB (`sum(memory_mb) / 1024`).
   - Run `tofu plan -out=tfplan2` and `tofu apply tfplan2`.
   - Verify that `cluster_status.json` contains valid JSON using `jq . cluster_status.json`.

### Implementation

Append to `main.tf`:

```hcl
resource "local_file" "cluster_status" {
  filename        = "${path.module}/cluster_status.json"
  file_permission = "0644"
  content = jsonencode({
    cluster_domain = var.domain_name
    total_vcpus    = sum([for k, v in var.vm_instances : v.vcpu])
    total_ram_gb   = sum([for k, v in var.vm_instances : v.memory_mb]) / 1024
  })
}
```

Apply changes:

```bash
tofu plan -out=tfplan2 && tofu apply tfplan2
jq . cluster_status.json
```

Expected output:
```json
{
  "cluster_domain": "nusantara.id",
  "total_ram_gb": 10,
  "total_vcpus": 10
}
```
The infrastructure definition is fully validated, idempotent, and declarative.
